"""The student's own answers gathered in one place: "Mine dokumenter" with a folder for each subject.

Only answers go there, never the task setup or what the teacher handed out. An answer is
copied in when it is written; a later version of the same answer replaces the copy, and work
done in the app's file afterwards follows along. A copy the student has changed or removed
in the folder is theirs and is left alone.
"""
from __future__ import annotations

import errno
import hashlib
import os
import tempfile
import threading
import unicodedata
from pathlib import Path

from lectio_core.foundation.config import SUBJECT_LABELS, ISOLATED
from lectio_core.foundation.storage import atomic_copy, atomic_json, load_json
from lectio_core.answers.task_storage import component

# The app calls the view "Mine dokumenter"; the folder behind it is the student's own "skole materiale" on the Desktop.
# This is the one place the folder is named. LECTIO_OWN_DOCUMENTS points the app at another folder.
FOLDER = 'skole materiale'
# What the student sorted out with the delete button waits here, out of sight, until it is removed for good.
DISCARDED = '.Frasorteret'
ANSWER_ROLES = frozenset({'Besvarelse', 'Excel-svar'})
ANSWER_TYPES = frozenset({'.docx', '.doc', '.xlsx', '.xls', '.xlsm', '.pptx', '.pdf'})
SUBJECTS = frozenset(SUBJECT_LABELS.values())
# The files lying directly in the root, outside every folder, are one group of their own. The page names that group
# by this key: no folder can be called "/", so the group is never mixed up with a folder of any name ("Andet" too).
LOOSE = '/'


def _hidden(name):
    """What Finder does not show: dot files (".DS_Store", the app's ".modtager-…"), Office's lock files and the folder icon."""
    return name.startswith(('.', '~$')) or name == 'Icon\r'


def _mark(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _stamp(path):
    stat = Path(path).stat()
    return [stat.st_mtime_ns, stat.st_size]


class OwnDocuments:
    def __init__(self, directory, root=None):
        self.directory = Path(directory)
        default = Path(os.environ['LECTIO_OWN_DOCUMENTS']) if os.environ.get('LECTIO_OWN_DOCUMENTS') else Path.home()/'Desktop'/FOLDER if not ISOLATED else self.directory/FOLDER
        self.root = Path(root) if root is not None else default
        self.file = self.directory/'own-documents.json'
        self.lock = threading.RLock()
        self.entries = load_json(self.file, {}, validator=lambda d: isinstance(d, dict) and all(isinstance(v, dict) and isinstance(v.get('path'), str) for v in d.values()))

    def save(self):
        atomic_json(self.file, self.entries)

    def _shown(self, name):
        """A folder the view shows: every subject, and any other folder the student keeps in the root.

        The app mirrors what Finder shows in the folder, so a folder that is no subject ("Eksamen", "Gamle noter")
        is listed, opened and tidied like the subject folders. Hidden folders (".Frasorteret") are not.
        """
        name = unicodedata.normalize('NFC', str(name or ''))
        if not name or name.startswith('.') or '/' in name or name in ('..',):
            return False
        if name in SUBJECTS:
            return True
        return self.root.is_dir() and any(child.is_dir() and unicodedata.normalize('NFC', child.name) == name for child in self.root.iterdir())

    def ensure(self, subjects):
        """A folder for each of the given subjects; names that are not subjects are ignored."""
        made = []
        for subject in dict.fromkeys(subjects or ()):
            if subject in SUBJECTS:
                (self.root/subject).mkdir(parents=True, exist_ok=True)
                made.append(subject)
        return made

    def _free(self, subject, title, context, suffix, key):
        folder = self.root/subject
        taken = {unicodedata.normalize('NFC', Path(entry['path']).name).casefold() for other, entry in self.entries.items() if other != key and Path(entry['path']).parent == folder}
        base = component(str(title or 'Besvarelse').replace(':', ' – '), fallback='Besvarelse', limit=150)
        names = [base] + ([base+' – '+component(context, limit=40)] if context else [])
        free = lambda target: not target.exists() and unicodedata.normalize('NFC', target.name).casefold() not in taken
        for name in names:
            if free(folder/(name+suffix)):
                return folder/(name+suffix)
        number = 2
        while not free(folder/(names[-1]+' '+str(number)+suffix)):
            number += 1
        return folder/(names[-1]+' '+str(number)+suffix)

    @staticmethod
    def _write(target, raw):
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix='.'+target.stem[:40]+'-', suffix=target.suffix, dir=target.parent)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(raw)
            os.replace(name, target)
        finally:
            Path(name).unlink(missing_ok=True)

    def keep(self, key, source, subject, title, context=''):
        """A newly written answer is copied into its subject's folder at once."""
        source = Path(source)
        if subject not in SUBJECTS or source.suffix.lower() not in ANSWER_TYPES or not source.is_file():
            return None
        raw = source.read_bytes()
        mark = hashlib.sha256(raw).hexdigest()
        with self.lock:
            entry = self.entries.get(key)
            target = Path(entry['path']) if entry else None
            # The earlier copy is replaced only while it is still the app's own; one the student changed stays.
            if target is not None and (target.suffix.lower() != source.suffix.lower() or target.parent != self.root/subject or target.is_file() and _mark(target) != entry.get('digest')):
                target = None
            if target is None:
                target = self._free(subject, title, context, source.suffix.lower(), key)
            self._write(target, raw)
            self.entries[key] = dict(path=str(target), digest=mark, source=str(source), stamp=_stamp(source))
            self.save()
            return target

    def follow(self, key, source):
        """The app moved its file; the copy keeps following the same answer."""
        with self.lock:
            entry = self.entries.get(key)
            if entry and entry.get('source') != str(source):
                entry.update(source=str(source), stamp=None)
                self.save()

    def refresh(self):
        """Work done in the app's file since the copy was made is carried over."""
        with self.lock:
            changed = False
            for entry in self.entries.values():
                try:
                    source, target = Path(entry.get('source', '')), Path(entry['path'])
                    if not source.is_file() or not target.is_file():
                        continue
                    stamp = _stamp(source)
                    if entry.get('stamp') == stamp:
                        continue
                    raw = source.read_bytes()
                    mark = hashlib.sha256(raw).hexdigest()
                    if mark != entry.get('digest') and _mark(target) == entry.get('digest'):
                        self._write(target, raw)
                        entry['digest'] = mark
                    entry['stamp'] = stamp
                    changed = True
                except OSError:
                    continue
            if changed:
                self.save()

    @staticmethod
    def _id(subject, name):
        return hashlib.sha256((subject+'/'+unicodedata.normalize('NFC', name)).encode()).hexdigest()[:24]

    def _files(self, subject):
        """Every file in the subject's folder, also those in folders under it; newest first."""
        folder = self.root/subject
        files = []
        for directory, folders, names in os.walk(folder) if folder.is_dir() else ():
            folders[:] = [name for name in folders if not name.startswith('.')]
            for name in names:
                if _hidden(name):
                    continue
                path = Path(directory)/name
                if path.is_symlink():
                    continue  # as for loose files: a link could point out of the documents folder
                try:
                    stat = path.stat()
                except OSError:
                    continue
                inside = unicodedata.normalize('NFC', str(path.parent.relative_to(folder))) if path.parent != folder else ''
                files.append(dict(id=self._id(subject, str(path.relative_to(folder))), name=unicodedata.normalize('NFC', name), folder=inside, modified=stat.st_mtime, size=stat.st_size, path=path))
        return sorted(files, key=lambda file: -file['modified'])

    def _loose(self):
        """The files directly in the root, newest first. A link is not followed: no id may reach a file outside the root."""
        files = []
        for path in self.root.iterdir() if self.root.is_dir() else ():
            if _hidden(path.name) or path.is_symlink() or not path.is_file():
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            files.append(dict(id=self._id(LOOSE, path.name), name=unicodedata.normalize('NFC', path.name), folder='', modified=stat.st_mtime, size=stat.st_size, path=path))
        return sorted(files, key=lambda file: -file['modified'])

    def discard(self, file_id):
        """The delete button: the file leaves its folder at once, without a question."""
        with self.lock:
            path = self.path(file_id)
            relative = path.relative_to(self.root)
            target = self.root/DISCARDED/relative
            number = 1
            while target.exists():
                number += 1
                target = self.root/DISCARDED/relative.with_name(relative.stem+' '+str(number)+relative.suffix)
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(path, target)
            # Folders left empty go with their last file.
            parent = path.parent
            while parent != self.root and parent.parent != self.root and not any(name for name in os.listdir(parent) if name != '.DS_Store'):
                (parent/'.DS_Store').unlink(missing_ok=True)
                parent.rmdir()
                parent = parent.parent
            return target

    def listing(self, subjects=()):
        """The subject folders with their files, newest first.

        The given (current) subjects are always listed, also before they have a folder: no folder is made
        for them here. A subject gets its folder on the Mac when the first file is put in it.
        """
        self.refresh()
        found = [path.name for path in self.root.iterdir() if path.is_dir() and not path.name.startswith('.')] if self.root.is_dir() else []
        have = {unicodedata.normalize('NFC', name) for name in found}
        current = [subject for subject in dict.fromkeys(str(subject) for subject in subjects or ()) if subject in SUBJECTS and subject not in have]
        names = sorted(found+current, key=lambda name: unicodedata.normalize('NFC', name).casefold())
        shown = lambda files: [{k: v for k, v in file.items() if k != 'path'} for file in files]
        return dict(subjects=[dict(name=unicodedata.normalize('NFC', name), files=shown(self._files(name))) for name in names], loose=shown(self._loose()))

    def discard_folder(self, subject, folder):
        """The delete button on a folder: the folder and everything in it leaves at once."""
        subject = unicodedata.normalize('NFC', str(subject or ''))
        if not self._shown(subject):
            raise ValueError('Mappen findes ikke længere.')
        with self.lock:
            base = (self.root/subject).resolve()
            wanted = unicodedata.normalize('NFC', str(folder or '')).strip('/')
            # The page names the folder in NFC; on the disk it may be spelled in the other form. A link is not followed,
            # as for the files (_files, _loose): "link/sub" moved a folder from outside the documents into .Frasorteret.
            source = base
            for part in wanted.split('/'):
                match = next((child for child in source.iterdir() if child.is_dir() and not child.is_symlink() and not child.name.startswith('.') and unicodedata.normalize('NFC', child.name) == part), None) if part and source.is_dir() else None
                if match is None or not match.resolve().is_relative_to(base):
                    raise ValueError('Mappen findes ikke længere.')
                source = match
            # Counted from the subject: its own folder may be a link, which the listing and discard() follow (relative to
            # the root, such a folder raised an English error).
            relative = Path(subject)/source.relative_to(base)
            target = self.root/DISCARDED/relative
            number = 1
            while target.exists():
                number += 1
                target = self.root/DISCARDED/relative.with_name(relative.name+' '+str(number))
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(source, target)
            return target

    def add_file(self, subject, inside, name, source):
        """A file dragged onto a subject (or a folder in it) in the app is put in that folder on the Mac.

        Dragged onto the loose files (LOOSE), it is put directly in the root, next to them.
        """
        subject = unicodedata.normalize('NFC', str(subject or ''))
        loose = subject == LOOSE
        if not loose and not self._shown(subject):
            raise ValueError('Vælg et fag at lægge filen i.')
        raw = unicodedata.normalize('NFC', str(name or '')).replace('\\', '/').split('/')[-1]
        suffix = Path(raw).suffix[:12] if Path(raw).stem else ''
        stem = component(raw[:len(raw)-len(suffix)] if suffix else raw, fallback='Fil', limit=180)
        if stem.startswith('.'):
            stem = stem.lstrip('.') or 'Fil'
        with self.lock:
            folder = self.folder('' if loose else subject, '' if loose else inside)
            target = folder/(stem+suffix)
            number = 1
            while target.exists():
                number += 1
                target = folder/(stem+' '+str(number)+suffix)
            try:
                os.replace(source, target)
            except OSError as exc:
                # The file is received in the root; a subject folder that is a link to another disk cannot take it by a
                # rename (EXDEV), so it is copied there whole and the received file removed.
                if exc.errno != errno.EXDEV:
                    raise
                atomic_copy(source, target)
                Path(source).unlink(missing_ok=True)
            return target

    def path(self, file_id):
        for file in self._loose():
            if file['id'] == file_id:
                return file['path']
        if self.root.is_dir():
            for folder in self.root.iterdir():
                if folder.is_dir() and not folder.name.startswith('.'):
                    for file in self._files(folder.name):
                        if file['id'] == file_id:
                            return file['path']
        raise ValueError('Filen findes ikke længere i mappen.')

    def folder(self, subject='', inside=''):
        subject = unicodedata.normalize('NFC', str(subject or ''))
        shown = self._shown(subject)
        target = self.root/subject if shown else self.root
        target.mkdir(parents=True, exist_ok=True)
        deeper = (target/str(inside or '')).resolve()
        return deeper if inside and shown and deeper.is_dir() and deeper.is_relative_to(target.resolve()) else target
