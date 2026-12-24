"""Atomic JSON persistence, validated recovery and bounded content fingerprints.

Store classes still hold their own locks while changing records. This layer serializes
file replacement, uses unique temporary files, and keeps the last valid version.
"""
from __future__ import annotations
import copy
import hashlib
import json
import re
import os
import shutil
import tempfile
import threading
import time
from collections import OrderedDict
from pathlib import Path

_LOCKS = tuple(threading.RLock() for _ in range(64))

class StateRecoveryError(ValueError):
    pass

def _lock(path):
    key=hashlib.sha256(os.fsencode(Path(path).absolute())).digest()
    return _LOCKS[int.from_bytes(key[:2],'big') % len(_LOCKS)]

def _read(path,validator):
    value=json.loads(Path(path).read_text(encoding='utf-8'))
    if validator and not validator(value):raise ValueError('Ugyldig datastruktur')
    return value

def _replace(path,raw,durable):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(dir=path.parent,prefix='.'+path.name+'-',suffix='.tmp')
    try:
        with os.fdopen(fd,'wb') as out:
            out.write(raw)
            if durable:out.flush();os.fsync(out.fileno())
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)


def atomic_bytes(path,data,*,durable=True):
    """Write a file in one step: a stopped write leaves the old file or none, never half a file."""
    _replace(path,data,durable)


def atomic_write(path,write):
    """Let write(temporary path) make the file (a Word document's save, a copy) and put it in place in one step.

    The temporary file is hidden beside the target with a name of its own, so two saves of the same file never
    meet, a folder that is copied elsewhere never takes it along, and a failed save leaves the old file and no
    half file (remove_stale_temp_files also knows the name, should the app stop in the middle)."""
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    descriptor,name=tempfile.mkstemp(dir=path.parent,prefix='.'+path.name+'-',suffix='.tmp');os.close(descriptor)
    try:
        write(name)
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)


def atomic_copy(source,target):
    """Copy a file in one step, with its times and mode (shutil.copy2). The target is always a file of its own:
    a target that was a hard link to the source is replaced, not written through."""
    atomic_write(target,lambda name:shutil.copy2(source,name))

_LEFTOVER=re.compile(r'^\..+-[a-z0-9_]{8}\.tmp$')


def remove_stale_temp_files(directory,older_than=600):
    """Remove half-written save files (".answers.json-ab12cd34.tmp") left when the app stopped mid-save.

    Only the app's own temporary names, and only when untouched for ten minutes, so a save in progress
    is never removed. Returns (files removed, bytes freed).
    """
    removed=freed=0;limit=time.time()-older_than
    for root,_,names in os.walk(directory):
        for name in names:
            if not _LEFTOVER.match(name):continue
            path=os.path.join(root,name)
            try:
                stat=os.stat(path)
                if stat.st_mtime<limit:os.unlink(path);removed+=1;freed+=stat.st_size
            except OSError:continue
    return removed,freed


def trim_log(descriptor=1,limit=20_000_000,keep=5_000_000):
    """app.log, which the Mac program opens as this process's output, grew for as long as the app was used (46 MB in two
    months). Past `limit` only its last `keep` bytes stay. Any other output (a terminal, a test's file) is left alone.
    Returns the bytes removed."""
    if os.name == "nt":return 0
    import fcntl
    try:
        size=os.fstat(descriptor).st_size
        # Appending only: whoever else writes in the log goes on at its new end.
        if size<=limit or not fcntl.fcntl(descriptor,fcntl.F_GETFL)&os.O_APPEND:return 0
        path=os.fsdecode(fcntl.fcntl(descriptor,fcntl.F_GETPATH,bytes(1024)).split(b'\0',1)[0])
        if os.path.basename(path)!='app.log':return 0
        with open(path,'rb') as log:log.seek(-keep,os.SEEK_END);log.readline();tail=log.read()
        with os.fdopen(os.dup(descriptor),'wb') as log:os.ftruncate(descriptor,0);log.write(tail)
        return size-len(tail)
    except (OSError,AttributeError):return 0


# The exact file this process last wrote and validated, per path. A save holds Python's GIL, so re-parsing
# a 100 MB answers.json only to check our own previous write froze the whole app for ~0.3 s every time.
_WRITTEN={}

def atomic_json(path,value,*,validator=None,backup=True,durable=True,indent=None,ensure_ascii=False):
    path=Path(path)
    with _lock(path):
        if validator and not validator(value):raise ValueError('Ugyldige data til '+path.name)
        # ensure_ascii takes json's fast C path: the same data, about twice as fast for a large store.
        raw=json.dumps(value,ensure_ascii=ensure_ascii,allow_nan=False,indent=indent).encode('utf-8')
        key=str(path.absolute())
        old=path.read_bytes() if path.is_file() else None
        if old==raw:
            # Nothing changed: the disk is left alone (answers.json, 36 MB, and its copy were rewritten twice a minute).
            # The copy still catches up once, so it holds the newest version as it did after a second save.
            copy_path=path.with_suffix('.bak')
            if backup and not (copy_path.is_file() and copy_path.stat().st_size==len(raw) and copy_path.read_bytes()==raw):_replace(copy_path,raw,durable)
            if validator:_WRITTEN[key]=ContentFingerprints.stamp(path)
            return
        if backup and old is not None:
            try:
                # A file changed by anything else (a restore, another program) is still checked in full.
                if _WRITTEN.get(key)!=ContentFingerprints.stamp(path):
                    current=json.loads(old.decode('utf-8'))
                    if validator and not validator(current):raise ValueError('Ugyldig datastruktur')
            except (ValueError,UnicodeError):
                # Never replace a valid backup with an invalid primary file.
                preserved=path.with_name(path.name+'.beskadiget-'+str(time.time_ns()))
                shutil.copy2(path,preserved);preserved.chmod(0o600)
            else:_replace(path.with_suffix('.bak'),old,durable)
        _WRITTEN.pop(key,None)
        _replace(path,raw,durable)
        if validator:_WRITTEN[key]=ContentFingerprints.stamp(path)

def load_json(path,default,*,validator=None,recover=True):
    """Return a fresh default only for a missing store; damaged user data is preserved."""
    path=Path(path)
    with _lock(path):
        damaged=[]
        for candidate in [path,path.with_suffix('.bak')] if recover else [path]:
            try:
                value=_read(candidate,validator)
            except FileNotFoundError:continue
            except (OSError,ValueError,UnicodeError):
                damaged.append(candidate)
                if candidate.is_file():
                    preserved=candidate.with_name(candidate.name+'.beskadiget-'+str(time.time_ns()))
                    shutil.copy2(candidate,preserved);preserved.chmod(0o600)
                continue
            if candidate!=path:
                # The backup was read and is valid. Putting it back as the main file is tried apart: a full disk
                # there marked the good backup as damaged too, and the store could not be opened at all.
                try:atomic_json(path,value,validator=validator,backup=False)
                except (OSError,ValueError) as exc:print('Sikkerhedskopien af '+path.name+' bruges, men kunne ikke lægges tilbage:',type(exc).__name__,flush=True)
            return value
        if damaged:raise StateRecoveryError('Kunne ikke læse '+path.name+'. De beskadigede filer er bevaret. Gendan en gyldig sikkerhedskopi.')
        return copy.deepcopy(default)

def answer_state(value):
    if not isinstance(value,dict) or not isinstance(value.get('items'),dict) or not isinstance(value.get('seen'),dict):return False
    if not isinstance(value.get('auto_weeks',{}),dict):return False
    for item in value['items'].values():
        if not isinstance(item,dict) or not all(isinstance(item.get(k),str) for k in ('id','title','status')) or not isinstance(item.get('payload'),dict):return False
        if any(not isinstance(item.get(k,[]),list) for k in ('sources','task_sources','worksheet_files','excel_files','presentation_files','missing')):return False
        if any(not isinstance(s,dict) for k in ('sources','task_sources','worksheet_files','excel_files','presentation_files') for s in item.get(k,[])):return False
    return True

def chat_state(value):
    if not isinstance(value,dict) or not isinstance(value.get('chats'),dict):return False
    for key,c in value['chats'].items():
        if not isinstance(c,dict) or c.get('id')!=key or not isinstance(c.get('url'),str) or not isinstance(c.get('messages'),list):return False
        if not all(isinstance(m,dict) and isinstance(m.get('content'),str) for m in c['messages']):return False
        for field in ('workfiles','uploads'):
            files=c.get(field,[])
            if not isinstance(files,list) or not all(isinstance(f,dict) and isinstance(f.get('path'),str) for f in files):return False
        targets=c.get('live_targets',[])
        if not isinstance(targets,list) or not all(isinstance(t,dict) and t.get('app') in ('Word','Excel') and all(isinstance(t.get(k),str) for k in ('id','name','full_name')) for t in targets):return False
        states=c.get('file_states',{})
        if not isinstance(states,dict) or not all(isinstance(s,dict) and all(isinstance(s.get(k,''),str) for k in ('name','path','error','updated')) for s in states.values()):return False
        if any(k in c and not isinstance(c[k],str) for k in ('notes','draft','default_file')):return False
        if 'model' in c and (not isinstance(c['model'],str) or not 1<=len(c['model'])<=150):return False
        if c.get('reasoning_effort') is not None and c['reasoning_effort'] not in ('none','minimal','low','medium','high','xhigh','max','ultra'):return False
        if 'payload' in c and not isinstance(c['payload'],dict):return False
    return True

def assignment_state(value):
    return isinstance(value,dict) and all(isinstance(value.get(k,{}),dict) for k in ('lists','receipts','drafts','details'))

class PathResolver:
    """str(Path(path).resolve()) for many files in one pass: a folder's links are followed once, not once per file.
    Made anew for each pass, so a folder that is moved or linked elsewhere is seen by the next one."""
    def __init__(self):self.paths={'/':'/'}

    def __call__(self,path):
        path=str(path);known=self.paths.get(path)
        if known is None:
            folder,name=os.path.split(path)
            if not folder.startswith('/') or name in ('','.','..') or os.path.islink(path):known=str(Path(path).resolve())
            else:known=os.path.join(self(folder),name)
            self.paths[path]=known
        return known


class ContentFingerprints:
    """Avoid re-reading unchanged files. A replaced file or preserved mtime still invalidates."""
    def __init__(self,limit=256):
        self.limit=limit;self.entries=OrderedDict();self.lock=threading.RLock()

    @staticmethod
    def stamp(path):
        stat=path.stat()
        return (stat.st_dev,stat.st_ino,stat.st_mtime_ns,stat.st_ctime_ns,stat.st_size)

    def digest(self,path):
        path=Path(path).resolve()
        stamp=self.stamp(path)
        with self.lock:
            cached=self.entries.get(path)
            if cached and cached[0]==stamp:
                self.entries.move_to_end(path);return cached[1]
        # Hashed outside the lock: a 150 MB file took every other thread's kept fingerprint with it while it was read.
        h=hashlib.sha256()
        with path.open('rb') as source:
            for chunk in iter(lambda:source.read(1024*1024),b''):h.update(chunk)
        if self.stamp(path)!=stamp:raise ValueError('Filen blev ændret under læsningen. Prøv igen.')
        value=h.hexdigest()
        with self.lock:
            self.entries[path]=(stamp,value);self.entries.move_to_end(path)
            while len(self.entries)>self.limit:self.entries.popitem(last=False)
        return value
