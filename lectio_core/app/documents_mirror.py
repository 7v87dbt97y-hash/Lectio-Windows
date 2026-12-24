"""A copy of everything the app makes, kept in the student's Documents folder (Dokumenter/Lectio).

The app keeps working in its own folders. The newest Word, Excel, PowerPoint and PDF file of each task is copied
to Dokumenter/Lectio/<fag>/<emne>/Opgaver/<opgave>/, laid out like the app's own subject folders. The copy is the
student's: a file the student has changed there is never overwritten or removed, and only copies this module
wrote itself are removed when the app's own file is gone.

Each account on the Mac has its own copy. The first account to copy owns Dokumenter/Lectio; another account gets a
folder beside it with its name ("Lectio – Anna Jensen"), so one student's copy never removes or replaces another's.
"""
import json
import os
import re
import shutil
import threading
from pathlib import Path

from lectio_core.foundation.storage import atomic_copy, atomic_json

KINDS={'.docx','.xlsx','.pptx','.pdf'}
MANIFEST='.lectio-kopi.json'
OWNER='.lectio-konto'


def default_target():
    return Path(os.environ['LECTIO_DOCUMENTS_COPY']) if os.environ.get('LECTIO_DOCUMENTS_COPY') else Path.home()/'Documents'/'Lectio'


def _files(root):
    """The app's finished files under one subject folder, with the path each gets in the copy."""
    root=Path(root)
    if not root.is_dir():return
    for folder,names,files in os.walk(root):
        names[:]=[name for name in names if not name.startswith('.')]
        for name in files:
            path=Path(folder)/name
            # "~$…" is Word's own lock file beside an open document.
            if name.startswith(('.','~$')) or path.suffix.lower() not in KINDS:continue
            parts=path.relative_to(root).parts
            # "Emner" is only the app's own level above the topics.
            yield path,Path(*(parts[1:] if parts[0]=='Emner' and len(parts)>1 else parts))


def _wanted(roots):
    """The path each finished file gets in the copy → the app's own file."""
    wanted={}
    for subject,root in sorted(roots.items()):
        for source,relative in _files(root) or ():
            wanted[str(Path(subject)/relative)]=source
    return wanted


def _known(target):
    try:known=json.loads((Path(target)/MANIFEST).read_text(encoding='utf-8'))
    except (OSError,ValueError):known={}
    return known if isinstance(known,dict) else {}


def account_target(base,account,label,wanted):
    """The folder this account's copy lives in: the shared one when it is this account's, else one of its own beside it.

    A folder written before accounts were told apart has no owner. It belongs to this account when the files listed
    in it are this account's own; otherwise another student made it, and it is left alone.
    """
    base=Path(base)
    if not account:return base
    try:owner=(base/OWNER).read_text(encoding='utf-8').strip()
    except OSError:owner=''
    known=_known(base)
    if owner==account or not owner and (not known or any(name in wanted for name in known)):return base
    name=re.sub(r'[/\\:\x00-\x1f]+',' ',str(label or account)).strip(' .')[:80] or account
    return base.with_name(base.name+' – '+name)


def mirror(roots,target,owner='',wanted=None):
    """Bring the copy up to date. roots: subject → the app's folder for it. Returns what was done.

    owner: the account the copy belongs to; written in the folder the first time, so no other account uses it.
    """
    target=Path(target);manifest=target/MANIFEST
    known=_known(target)
    wanted=_wanted(roots) if wanted is None else wanted;done=dict(copied=0,removed=0,kept=0)
    if not wanted and not known:return done
    target.mkdir(parents=True,exist_ok=True)
    if owner and not (target/OWNER).exists():
        try:(target/OWNER).write_text(owner,encoding='utf-8')
        except OSError:pass
    inside=target.resolve()
    def ours(copy):
        # Only a path inside the copy: the list of copies is a file in Documents that anything can change, and a
        # name like "../…" or a folder that is a link must not lead the copy or a removal anywhere else.
        try:return copy.resolve().is_relative_to(inside) and not copy.is_symlink()
        except (OSError,RuntimeError):return False
    for name,source in wanted.items():
        copy=target/name
        if not ours(copy):continue
        try:
            stamp=source.stat();record=known.get(name)
            if copy.exists():
                mine=isinstance(record,dict) and copy.stat().st_mtime_ns==record.get('copy')
                if not mine:
                    # The student has changed (or made) this file in Documents: it is theirs and stays as it is.
                    done['kept']+=1;continue
                if record.get('source')==[stamp.st_mtime_ns,stamp.st_size]:continue
            # In one step, with a hidden temporary file that is removed when the copy fails (a full disk): a
            # half-written ".…kopi" was left in the student's folder.
            atomic_copy(source,copy)
            known[name]=dict(source=[stamp.st_mtime_ns,stamp.st_size],copy=copy.stat().st_mtime_ns);done['copied']+=1
        except OSError:continue
    for name in [name for name in known if name not in wanted]:
        # The app's own file is gone (renamed or deleted): its copy goes too, unless the student changed it.
        copy=target/name;record=known.pop(name)
        if not ours(copy):continue
        try:
            if isinstance(record,dict) and copy.is_file() and copy.stat().st_mtime_ns==record.get('copy'):
                copy.unlink();done['removed']+=1
                folder=copy.parent
                while folder!=target and not any(folder.iterdir()):folder.rmdir();folder=folder.parent
        except OSError:pass
    if done['copied'] or done['removed'] or not manifest.exists():
        atomic_json(manifest,known,backup=False,durable=False)  # no ".bak" beside it in Documents
    return done


def start(roots,target=None,pause=60,report=print,account='',label=''):
    """Keep the copy up to date in the background for as long as the app runs. roots() → subject → folder.

    account, label: the account signed in and the student's name; see account_target.
    """
    base=Path(target) if target else default_target()
    def work():
        said=''
        while True:
            try:
                now=roots();wanted=_wanted(now);folder=account_target(base,account,label,wanted)
                done=mirror(now,folder,owner=account,wanted=wanted);problem=''
                if done['copied'] or done['removed']:report('Dokumenter/'+folder.name+':',done['copied'],'kopieret,',done['removed'],'fjernet',flush=True)
            except Exception as exc:problem=str(exc)
            # Without access to Documents (macOS asks once) it simply tries again later; said once, not every minute.
            if problem and problem!=said:report('Kopien i Dokumenter kunne ikke opdateres:',problem,flush=True)
            said=problem
            threading.Event().wait(pause)
    thread=threading.Thread(target=work,daemon=True,name='documents-mirror');thread.start()
    return thread
