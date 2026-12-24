"""One-off migration to "the newest version is the main file" for task files already on disk.

The old rule kept the FIRST file as the main file and put each newer one in Versioner/Version 2, 3 ...
Here, per file (a "chain": the main file plus its Versioner/Version N copies):
- old form (no Version 1 and no mark): the highest N becomes the main file and the present main becomes
  Version 1, or is dropped when byte-identical to an existing version (then that version keeps it);
- new form (a Version 1 exists, e.g. swapped by hand, or the mark from archive_main()): only a version
  byte-identical to the main file is dropped, so no duplicate is left.
Stored paths follow in each state folder's module-chats.json and in every SQLite table with a path column.

Never run automatically. Dry run (default) only reads; it plans on copies of the databases:
    python3 -m lectio_core.foundation.version_migration "<data root>"          # dry run
    python3 -m lectio_core.foundation.version_migration "<data root>" --run    # real run (the app must be quit)
A real run writes its plan to <state>/version-migration.json first and resumes from it after a crash.
"""
from __future__ import annotations

import filecmp
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

from lectio_core.foundation.storage import atomic_json
from lectio_core.answers.task_storage import (EXCEL_EXTENSIONS, VERSIONS, VERSION_SUFFIX, kept_versions, mark_newest_is_main,
                           newest_is_main, repoint_paths, same_version_chain, version_name)

JOURNAL='version-migration.json'
CHATS='module-chats.json'


def state_dirs(data_root,depth=3):
    """Every state folder (it holds subject-folders.json): <root>/ui and <root>/accounts/<id>/ui."""
    data_root=Path(data_root);found=[]
    for folder,dirs,files in os.walk(data_root):
        if 'subject-folders.json' in files:found.append(Path(folder))
        level=len(Path(folder).relative_to(data_root).parts)
        dirs[:]=[] if level>=depth else sorted(d for d in dirs if not d.startswith('.'))
    return found


def subject_roots(state):
    try:roots=json.loads((Path(state)/'subject-folders.json').read_text(encoding='utf-8'))
    except (OSError,ValueError):return []
    if not isinstance(roots,dict):return []
    return [Path(v)/'Emner' for v in dict.fromkeys(roots.values()) if isinstance(v,str) and (Path(v)/'Emner').is_dir()]


def chains(root):
    """Yield (main path, {N: version path}, present main or None) for every file with kept versions."""
    for folder,dirs,_ in os.walk(root):
        if VERSIONS not in dirs:continue
        dirs.remove(VERSIONS);base=Path(folder);seen={}
        for version in sorted((base/VERSIONS).glob('Version *')):
            if not version.is_dir() or not version.name[8:].isdigit():continue
            for path in sorted(version.iterdir()):
                if not path.is_file() or path.name.startswith(('.','~$')):continue
                key=unicodedata.normalize('NFC',VERSION_SUFFIX.sub('',path.stem) if path.suffix.lower() in EXCEL_EXTENSIONS else path.stem)+path.suffix.lower()
                seen.setdefault(key,path)
        for key,sample in sorted(seen.items()):
            plain=base/((VERSION_SUFFIX.sub('',sample.stem) if sample.suffix.lower() in EXCEL_EXTENSIONS else sample.stem)+sample.suffix)
            present=next((p for p in sorted(base.iterdir()) if p.is_file() and not p.name.startswith(('.','~$')) and same_version_chain(p,plain)),None)
            main=present or plain
            yield main,kept_versions(main),present


def plan_chain(main,versions,present):
    """Operations (in order) and path changes for one chain; ops are ('move'|'delete', path, other)."""
    ops=[];moved={}
    same=lambda a,b:filecmp.cmp(a,b,shallow=False)
    if 1 in versions or newest_is_main(main):
        if present:
            for number,path in versions.items():
                if same(present,path):ops.append(('delete',str(path),str(present)));moved[path]=present
        return ops,moved,'new'
    top_number=max(versions);top=versions[top_number]
    if present is None:
        ops.append(('move',str(top),str(main)));moved[top]=main
    elif same(present,top):
        ops.append(('delete',str(top),str(present)));moved[top]=present
    else:
        twin=next((path for number,path in versions.items() if number!=top_number and same(present,path)),None)
        if twin:ops.append(('delete',str(present),str(twin)));moved[present]=twin
        else:
            first=main.parent/VERSIONS/'Version 1'/version_name(main,1)
            if first.exists():return [],{},'conflict: '+str(first)+' findes allerede'
            ops.append(('move',str(present),str(first)));moved[present]=first
        ops.append(('move',str(top),str(main)));moved[top]=main
    return ops,moved,'old'


def sqlite_path_columns(db):
    tables=[r[0] for r in db.execute("select name from sqlite_master where type='table'")]
    for table in tables:
        try:columns=[r[1] for r in db.execute('pragma table_info("'+table.replace('"','""')+'")') if 'path' in r[1].lower() and r[2].upper() in ('TEXT','')]
        except sqlite3.DatabaseError:continue  # Virtual tables of a missing module cannot be read.
        for column in columns:yield table,column


def sqlite_changes(state,moved,apply,skip=(),finished=None):
    """Count (and on a real run update) rows whose path column names a moved file.

    `skip`: databases a run before a crash updated already; finished(database) after each one is committed."""
    results=[];pairs=[(str(old),str(new)) for old,new in moved.items()]
    for database in sorted(Path(state).glob('*.sqlite3')):
        if not database.is_file() or database.stat().st_size==0 or not pairs or str(database) in skip:continue
        with tempfile.TemporaryDirectory() as scratch:
            target=database
            if not apply:  # A dry run reads a copy, so not even the -shm/-wal files are touched.
                target=Path(scratch)/database.name
                for suffix in ('','-wal'):
                    if Path(str(database)+suffix).exists():shutil.copy2(str(database)+suffix,str(target)+suffix)
            db=sqlite3.connect(target)
            try:
                for table,column in list(sqlite_path_columns(db)):
                    quoted='"'+table.replace('"','""')+'"';col='"'+column.replace('"','""')+'"';count=0
                    for old,new in pairs:
                        count+=db.execute(f'select count(*) from {quoted} where {col}=?',(old,)).fetchone()[0]
                        if apply:db.execute(f'update {quoted} set {col}=? where {col}=?',(new,old))
                    if count:results.append((str(database),table,column,count))
                if apply:db.commit()
            finally:db.close()
        if apply and finished:finished(str(database))
    return results


def plan(state):
    state=Path(state);result=dict(state=str(state),chains=0,ops=[],moved={},marks=[],skipped=[],forms={})
    for root in subject_roots(state):
        for main,versions,present in chains(root):
            if not versions:continue
            result['chains']+=1
            ops,moved,form=plan_chain(main,versions,present)
            if form.startswith('conflict'):result['skipped'].append((str(main),form));continue
            result['forms'][form]=result['forms'].get(form,0)+1
            result['ops']+=ops;result['moved'].update({str(k):str(v) for k,v in moved.items()});result['marks'].append(str(main))
    return result


def record_changes(state,moved):
    chats=Path(state)/CHATS
    if not chats.is_file() or not moved:return None,[]
    value=json.loads(chats.read_text(encoding='utf-8'))
    return value,repoint_paths(value,moved)


def app_running():
    try:return bool(subprocess.run(['pgrep','-f','Lectio app samlet.py'],capture_output=True,text=True).stdout.strip())
    except OSError:return False


def run_ops(ops,done=0,progress=None):
    """Carry out ops from number `done` on; progress(count) after each one.

    The journal counts the ops finished before a crash: a later op can fill an earlier op's path again (the main
    -> Version 1, then the newest -> the main), so the files cannot tell those. They do tell for the one op that
    may have run before it was counted."""
    touched=set()
    for number,(kind,path,other) in enumerate(ops):
        path,other=Path(path),Path(other);touched.add(path.parent)
        if number<done:continue
        if kind=='move':
            if path.exists() or not other.exists():  # Else done before a crash.
                if other.exists():raise FileExistsError(str(other))
                other.parent.mkdir(parents=True,exist_ok=True);os.rename(path,other)
        elif path.exists():
            # Checked again at the moment of deletion: only a true duplicate is ever removed.
            if not other.is_file() or not filecmp.cmp(path,other,shallow=False):raise ValueError('Ikke ens: '+str(path))
            path.unlink()
        if progress:progress(number+1)
    for folder in touched:
        if folder.parent.name==VERSIONS:
            try:folder.rmdir()  # Only an emptied Version folder goes.
            except OSError:pass


def migrate_versions(data_root,*,dry_run=True):
    """Plan (dry run: nothing written) or carry out the migration for every state folder under data_root."""
    report=[]
    for state in state_dirs(data_root):
        journal=state/JOURNAL
        planned=json.loads(journal.read_text(encoding='utf-8')) if journal.is_file() else plan(state)
        # What a run before a crash finished, step by step. Repointing is never done twice: the old main's path is
        # also the newest version's new path, so a second pass would move the newest's records on to Version 1.
        done=planned.get('done',{})
        _,changes=(None,[]) if done.get('records') else record_changes(state,planned['moved'])
        planned['records']=[dict(file=str(state/CHATS),old=old,new=new) for old,new in changes]
        planned['sqlite']=sqlite_changes(state,planned['moved'],apply=False,skip=done.get('sqlite',[]))
        planned['resumed']=journal.is_file()
        if not dry_run and (planned['ops'] or planned['records'] or planned['marks']):
            kept={k:planned[k] for k in ('state','chains','ops','moved','marks','skipped','forms')}
            def step(**finished):
                done.update(finished);atomic_json(journal,dict(kept,done=done),backup=False)
            step()
            run_ops(planned['ops'],done.get('ops',0),lambda count:step(ops=count))
            for main in planned['marks']:
                if Path(main).exists():mark_newest_is_main(main)
            if not done.get('records'):
                value,changes=record_changes(state,planned['moved'])
                if changes:atomic_json(state/CHATS,value)  # The previous file is kept as module-chats.bak.
                step(records=True)
            sqlite_changes(state,planned['moved'],apply=True,skip=done.get('sqlite',[]),
                           finished=lambda database:step(sqlite=done.get('sqlite',[])+[database]))
            journal.rename(state/('version-migration-done-'+time.strftime('%Y%m%d-%H%M%S')+'.json'))
        report.append(planned)
    return report


def main(argv=None):
    args=list(sys.argv[1:] if argv is None else argv)
    real='--run' in args;args=[a for a in args if a!='--run']
    if len(args)!=1:print(__doc__);return 2
    if real and app_running():print('Luk Lectio først (processen "Lectio app samlet.py" kører).');return 1
    report=migrate_versions(Path(args[0]).expanduser(),dry_run=not real)
    for state in report:
        moves=[op for op in state['ops'] if op[0]=='move'];deletes=[op for op in state['ops'] if op[0]=='delete']
        print(f"{state['state']}: {state['chains']} filer med versioner ({state['forms']}), {len(moves)} flytninger, "
              f"{len(deletes)} dubletter fjernes, {len(state['records'])} gemte stier, SQLite {sum(r[3] for r in state['sqlite'])}, "
              f"sprunget over {len(state['skipped'])}"+(' (genoptaget)' if state['resumed'] else ''))
        for kind,path,other in state['ops']:print(('  FLYT  ' if kind=='move' else '  SLET  ')+path+'\n     -> '+other)
        for change in state['records']:print('  POST  '+change['old']+'\n     -> '+change['new'])
        for row in state['sqlite']:print('  SQL   '+' '.join(map(str,row)))
        for path,reason in state['skipped']:print('  OVER  '+path+': '+reason)
    print('Tørkørsel: intet er ændret.' if not real else 'Færdig.')
    return 0


if __name__=='__main__':sys.exit(main())
