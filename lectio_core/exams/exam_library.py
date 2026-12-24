"""The exam archive shown under Træning: old exam sets by subject and set, with their files.

The files are copyrighted and about 8 GB, so they stay out of Git and the installer. They are copied once
into the app's shared data folder ("Lectio AI/Eksamen"), where they survive new builds and belong to every
account on the Mac. Afterwards nothing depends on the folder they came from:

    build/python/bin/python3 -m lectio_core.exams.exam_library "<Spansk A>" "<Andre fag>" "<Dansk A>" --catalog "<catalog.json>" --answers "<AnswerArchive>"

The import can be run again: finished files are kept, and only what is missing is copied or converted.
Name every source each time: a subject left out is removed from the shelf.
Flash and Windows Media films cannot be played on a Mac, so they are converted to MP4 while importing.
"""
import argparse
import copy
import hashlib
import re
import shutil
import subprocess
import threading
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

from lectio_core.foundation.storage import atomic_json, load_json
from lectio_core.exams.exam_web_view import has_web_copy, web_root
from lectio_core.exams.exam_brands import logos, tile
from lectio_core.exams import exam_criteria

CATALOG = 'katalog.json'
FILES = 'filer'
ORIGINAL = 'Original'
ORIGINAL_TITLE = 'Original'  # the 12-tals answer as handed in
CORRECTED = 'Rettet og kommenteret'
ANSWERS = '12-tals besvarelser'
ANSWER_TYPES = ('Besvarelser', 'Analyser og noter', 'Vejledninger', 'Faktakontrol', 'Bilag')
# Not shown as a subject of its own; an appendix in it still opens from the answer it belongs to.
HIDDEN_ANSWER_SUBJECTS = {'Kontrol og bilag'}
LEGACY_VIDEO = {'.flv', '.asf', '.wmv'}
KINDS = {'.pdf': 'pdf', '.docx': 'word', '.doc': 'word', '.xlsx': 'excel', '.xls': 'excel',
         '.mp4': 'video', '.m4v': 'video', '.mov': 'video', '.mp3': 'audio', '.m4a': 'audio',
         '.png': 'image', '.jpg': 'image', '.jpeg': 'image', '.gif': 'image'}
CONTENT_TYPES = {'.mp4': 'video/mp4', '.m4v': 'video/mp4', '.mov': 'video/quicktime', '.mp3': 'audio/mpeg',
                 '.m4a': 'audio/mp4', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
                 '.gif': 'image/gif', '.pdf': 'application/pdf'}
# Folders are shown in the order a student needs them; the pictures are last, as most are in the PDF as well.
GROUPS = ('Opgavesæt', 'Bilag', 'Videoer', 'Lyd', 'Billeder')
_SET_NAME = re.compile(r'^(\d{4}) - (.+)$')


def _nfc(text):
    return unicodedata.normalize('NFC', str(text))


def default_root():
    """Shared by all accounts: the sets are the same for everyone. A test instance keeps its own."""
    from lectio_core.foundation.config import DATA_ROOT, EXPLICIT_DATA_DIR, UI_DATA_DIR
    return (UI_DATA_DIR if EXPLICIT_DATA_DIR else DATA_ROOT) / 'Eksamen'


def find_ffmpeg():
    """The ffmpeg in the app's video tools (it has the H.264 encoder), otherwise one on the PATH."""
    from lectio_core.foundation.config import DATA_ROOT
    tools = sorted((DATA_ROOT / 'ui/VideoTools').glob('lib/python3*/site-packages/imageio_ffmpeg/binaries/ffmpeg-*'))
    return str(tools[-1]) if tools else shutil.which('ffmpeg')


def _subjects(source):
    """A source is one subject (its folders are sets) or a folder of subjects."""
    folders = sorted(path for path in Path(source).iterdir() if path.is_dir())
    if folders and all(_SET_NAME.match(_nfc(path.name)) for path in folders):
        return [Path(source)]
    return folders


def _wanted(path):
    return path.is_file() and not path.name.startswith(('.', '~$')) and (path.suffix.lower() in KINDS or path.suffix.lower() in LEGACY_VIDEO)


def _file_name(title):
    """A text's title as a file name. Colons and slashes are not allowed in names on a Mac."""
    name = re.sub(r'\s*[:/\\]\s*', ' - ', title).replace('"', '')
    return ' '.join(name.split())[:120].strip(' .')


def _plan_set(folder, subject, details):
    """One set's files: where each comes from, and what it is called in the app and on disk."""
    name = _nfc(folder.name)
    match = _SET_NAME.match(name)
    year, title = match.groups() if match else ('', name)
    files, pictures = [], 0
    attachments = details.get('attachments', {})
    for path in sorted((path for path in folder.rglob('*') if _wanted(path)), key=lambda path: _nfc(path).casefold()):
        parts = path.relative_to(folder).parts
        # "Original" is a saved web page: its logos and player buttons are no use, only the texts it links to.
        attached = attachments.get(_nfc('/'.join(parts))) if parts[0] == ORIGINAL else None
        if parts[0] == ORIGINAL and not attached:
            continue
        group = _nfc(parts[0]) if len(parts) > 1 else 'Opgavesæt'
        suffix = path.suffix.lower()
        legacy = suffix in LEGACY_VIDEO
        kind = 'video' if legacy else KINDS[suffix]
        stem = _nfc(path.stem).strip()
        # The sets call their files "2019.pdf". Two of those cannot be open in Word at once, and it says nothing.
        generic = stem == year or stem.isdigit()
        if len(parts) == 1:
            label, stored = {'pdf': 'PDF', 'word': 'Word'}.get(kind, stem), name
        elif generic:
            label, stored = {'excel': 'Excel-ark'}.get(kind, stem), name + ' - ' + group.lower()
        else:
            label, stored = stem, stem
        if kind == 'image' and not attached:
            pictures += 1
            label = f'Billede {pictures}'
        relative = (Path(FILES) / subject / name).joinpath(*[_nfc(part) for part in parts[:-1]]) / (stored + ('.mp4' if legacy else suffix))
        order = 0
        if attached:
            order, label = attached
            group = 'Videoer' if kind == 'video' else 'Bilag'
            relative = Path(FILES) / subject / name / group / (_file_name(label) + ('.mp4' if legacy else suffix))
        files.append(dict(source=path, path=relative.as_posix(), title=label, kind=kind, group=group, convert=legacy, order=order))
    # Tekst 2 before Tekst 10: the file names in a saved page do not sort in the order the set uses.
    files.sort(key=lambda item: (GROUPS.index(item['group']) if item['group'] in GROUPS else len(GROUPS), item['order']))
    return dict(id=hashlib.sha256(f'{subject}/{name}'.encode()).hexdigest()[:16], title=title, year=year,
                date=details.get('date', ''), label=details.get('label', ''), code=details.get('code', ''),
                notes=details.get('notes', []), files=files)


def _plan_answers(archive):
    """The 12-tals archive by subject. A corrected version shares a card with its original, and a card its appendix.

    Returns the subjects for the catalogue and every file to store, once each, as an appendix is on several cards."""
    archive = Path(archive)
    documents = load_json(archive / 'manifest.json', {}).get('documents', [])
    by_id = {document['id']: document for document in documents}
    stored = {}
    def entry(document, title):
        parts = [_nfc(part) for part in Path(document['file']).parts[1:]]
        relative = (Path(FILES) / ANSWERS).joinpath(*parts).as_posix()
        stored[relative] = dict(source=archive / document['file'], path=relative, title=title, kind='word',
                                group='Dokumenter', convert=False, order=0)
        return dict(stored[relative])
    subjects = {}
    for document in documents:
        if document.get('original_id') or _nfc(document['subject']) in HIDDEN_ANSWER_SUBJECTS:
            continue
        # Only the student's own original is shown; the corrected and commented copy is left out of the app.
        files = [entry(document, ORIGINAL_TITLE)]
        appendix = by_id.get(document.get('appendix_id'))
        if appendix:
            files.append(entry(appendix, _nfc(appendix['title'])))
        grade, year, pages = document.get('grade'), document.get('year'), document.get('pages')
        label = [f'Karakter {grade}' if grade else '', str(year or ''), f'{pages} sider' if pages else '']
        subjects.setdefault(_nfc(document['subject']), []).append(dict(
            id=hashlib.sha256(f"{ANSWERS}/{document['id']}".encode()).hexdigest()[:16], title=_nfc(document['title']),
            year=str(year or ''), heading=_nfc(document['type']), date='', label=' · '.join(filter(None, label)), code='',
            notes=[], files=files))
    def order(item):
        kind = item['heading']
        return (ANSWER_TYPES.index(kind) if kind in ANSWER_TYPES else len(ANSWER_TYPES), item['title'].casefold())
    return [dict(name=name, sets=sorted(subjects[name], key=order)) for name in sorted(subjects, key=str.casefold)], list(stored.values())


def _catalog_details(path):
    """What the earlier library knew about each set: its date, what kind of material it is, what is missing."""
    if not path:
        return {}
    details = {}
    for exam in load_json(Path(path), {}).get('exams', []):
        source = exam.get('source') or {}
        folder = _nfc(exam.get('relativeFolder', ''))
        attachments = {}
        for index, item in enumerate(exam.get('attachments') or []):
            library = _nfc(item.get('libraryPath') or '')
            if library.startswith(folder + '/') and item.get('title'):
                title = ' '.join(_nfc(item['title']).replace('_', ' ').split()).replace(' :', ':')
                attachments[library[len(folder) + 1:]] = (index, title)
        details[folder] = dict(
            date=exam.get('dateText', ''), label=exam.get('materialLabel', ''), code=source.get('code', ''),
            notes=[str(note) for note in source.get('issues') or []], attachments=attachments)
    return details


def _convert(ffmpeg, source, target):
    """H.264 and AAC in an MP4 play in the app's own player and in QuickTime. Odd sizes are not allowed in H.264."""
    temporary = target.with_name(target.stem + '.tmp.mp4')
    try:
        subprocess.run([ffmpeg, '-y', '-loglevel', 'error', '-i', str(source), '-map', '0:v:0', '-map', '0:a:0?',
                        '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23',
                        '-pix_fmt', 'yuv420p', '-threads', '3', '-c:a', 'aac', '-movflags', '+faststart', str(temporary)],
                       check=True, capture_output=True, timeout=3600)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def _store(item, root, ffmpeg):
    """Returns an error text for a file that could not be stored. Stored files are read-only: Word cannot save over them."""
    target = root / item['path']
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        if item['convert']:
            if not target.is_file():
                if not ffmpeg:
                    return f"{item['source']}: ingen ffmpeg til at konvertere videoen"
                _convert(ffmpeg, item['source'], target)
        elif not target.is_file() or target.stat().st_size != item['source'].stat().st_size:
            target.unlink(missing_ok=True)
            shutil.copyfile(item['source'], target)
        target.chmod(0o444)
    except (OSError, subprocess.SubprocessError) as exc:
        return f"{item['source']}: {exc}"
    return ''


def import_archive(sources, root, catalog=None, ffmpeg=None, workers=3, progress=None, answers=None):
    """Copies the sets into root and writes the catalogue last, so an interrupted import shows nothing half done."""
    root = Path(root)
    details = _catalog_details(catalog)
    subjects, plain, films = [], [], []
    for source in sources:
        for folder in _subjects(source):
            subject = _nfc(folder.name)
            sets = [_plan_set(path, subject, details.get(f'{subject}/{_nfc(path.name)}', {}))
                    for path in sorted(folder.iterdir()) if path.is_dir()]
            sets = [item for item in sets if item['files']]
            sets.sort(key=lambda item: item['title'].casefold())
            sets.sort(key=lambda item: item['year'], reverse=True)
            subjects.append(dict(name=subject, sets=sets))
            for item in sets:
                for file in item['files']:
                    (films if file['convert'] else plain).append(file)
    subjects.sort(key=lambda subject: subject['name'].casefold())
    answer_subjects, answer_files = _plan_answers(answers) if answers else ([], [])
    plain += answer_files
    paths = [file['path'] for file in plain + films]
    if len(set(paths)) != len(paths):
        raise ValueError('To filer ville få samme navn: ' + next(path for path in paths if paths.count(path) > 1))
    errors = {}
    def store(file):
        error = _store(file, root, ffmpeg)
        if error:
            errors[file['path']] = error
        if progress:
            progress(file['path'], error)
    # The copies are quick one by one; each film takes a while and uses several cores.
    for file in plain:
        store(file)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(store, films))
    keep = {root / path for path in paths}
    for path in sorted((root / FILES).rglob('*')) if (root / FILES).is_dir() else []:
        if path.is_file() and path not in keep:
            path.unlink()
    for subject in subjects + answer_subjects:
        for item in subject['sets']:
            item['files'] = [dict(id=hashlib.sha256(file['path'].encode()).hexdigest()[:16], title=file['title'], kind=file['kind'],
                                  group=file['group'], path=file['path'], size=(root / file['path']).stat().st_size)
                             for file in item['files'] if file['path'] not in errors]
    atomic_json(root / CATALOG, dict(version=1, imported=date.today().isoformat(), subjects=subjects, answers=answer_subjects))
    return dict(subjects=len(subjects), sets=sum(len(subject['sets']) for subject in subjects),
                answers=sum(len(subject['sets']) for subject in answer_subjects),
                files=len(paths) - len(errors), errors=sorted(errors.values()))


EXTRA_SETS = 'web/ekstra.json'
_SET_ID = re.compile(r'^[0-9a-f]{16}$')
# A set used as the teacher's requirements in Opgaveretter: its own task file, at most as large as an upload may be.
REQUIREMENT_LIMIT = 15 * 1024 * 1024
_BLOCK_TAGS = frozenset({'p', 'div', 'br', 'li', 'tr', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'section', 'article', 'table', 'ul', 'ol'})


class _PageText(HTMLParser):
    """The words of a set's web page, one line per block, without its script and styling."""

    def __init__(self):
        super().__init__()
        self.parts, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.skip += 1
        elif tag in _BLOCK_TAGS:
            self.parts.append('\n')

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.skip = max(0, self.skip - 1)
        elif tag in _BLOCK_TAGS:
            self.parts.append('\n')

    def handle_data(self, data):
        if not self.skip:
            # A line break inside a paragraph is only how the page's source is written.
            self.parts.append(re.sub(r'\s+', ' ', data))


def page_text(markup):
    reader = _PageText()
    reader.feed(markup)
    lines = (' '.join(line.split()) for line in ''.join(reader.parts).splitlines())
    return '\n'.join(line for line in lines if line)


def _with_extra_sets(catalog, extra):
    """Sets added by hand (a school's terminsprøve shown in its web version) go first under their subject.
    They live in their own file, so a new import of the catalogue never removes them."""
    known = {item['id'] for subject in catalog.get('subjects', []) for item in subject.get('sets', [])}
    for entry in extra if isinstance(extra, list) else []:
        item = entry.get('set') if isinstance(entry, dict) else None
        name = entry.get('subject') if isinstance(entry, dict) else None
        if not isinstance(item, dict) or not isinstance(name, str) or not _SET_ID.match(str(item.get('id', ''))) or item['id'] in known:
            continue
        card = {'id': item['id'], 'title': str(item.get('title', '')), 'year': str(item.get('year', '')), 'date': str(item.get('date', '')),
                'label': str(item.get('label', '')), 'code': str(item.get('code', '')), 'notes': [], 'files': []}
        subject = next((s for s in catalog.setdefault('subjects', []) if s.get('name') == name), None)
        if subject is None:
            subject = {'name': name, 'sets': []}
            catalog['subjects'].append(subject)
        subject['sets'].insert(0, card)
        known.add(card['id'])
    return catalog


def _originals_only(catalog):
    """Catalogues imported before the change still list the corrected copy of a 12-tals answer: keep only the original.

    The review notes ("Kopikontrol gennemført ...", "Rettelser ... står forrest") are left out too."""
    for subject in catalog.get('answers', []):
        for card in subject.get('sets', []):
            files = card.get('files', [])
            card['notes'] = []
            card['files'] = [dict(file, title=ORIGINAL_TITLE) if file.get('title') == 'Word' else file
                             for file in files if file.get('title') != CORRECTED]
    return catalog


class ExamLibrary:
    """Reads the catalogue the import wrote. A Mac without the import simply has an empty shelf."""

    def __init__(self, root):
        self.root = Path(root)
        self._stamp = None
        self._catalog = {}
        self._files = {}
        self._lock = threading.Lock()

    def _load(self):
        path, extra = self.root / CATALOG, self.root / EXTRA_SETS
        stamp = tuple(p.stat().st_mtime_ns if p.is_file() else None for p in (path, extra))
        with self._lock:
            if stamp != self._stamp:
                # Built aside and put in place together: a page asking while the catalogue was read again saw the new
                # catalogue with the old files, or the hidden answer subjects before they were taken out.
                catalog = _originals_only(load_json(path, {}) if stamp[0] else {})
                catalog = _with_extra_sets(catalog, load_json(extra, []) if stamp[1] else [])
                files = {file['id']: file for subject in catalog.get('subjects', []) + catalog.get('answers', [])
                         for item in subject['sets'] for file in item['files']}
                # Catalogues imported before still have the subject: its files stay reachable from the cards that use them.
                catalog['answers'] = [subject for subject in catalog.get('answers', [])
                                      if subject.get('name') not in HIDDEN_ANSWER_SUBJECTS]
                self._catalog, self._files, self._stamp = catalog, files, stamp
            return self._catalog

    def listing(self):
        catalog = self._load()
        available = logos(self.root)
        # A subject the app has the ministry's marking criteria for: a paper on one of its sets also gets a grade.
        with_criteria = set(exam_criteria.subjects())
        def shelf(subjects):
            # "tile" is what a prøve's tile shows: the company's own name and its logo, when the picture is on this Mac.
            return [dict(name=subject['name'], criteria=subject['name'] in with_criteria, sets=[dict(item, web_view=has_web_copy(self.root, item['id']), tile=tile(item['title'], available),
                                                          requirement=self._task_source(item) is not None,
                                                          # "sheet": a workbook the app can show as its sheet (.xlsx; an old .xls opens in Excel).
                                                          files=[dict({key: value for key, value in file.items() if key != 'path'},
                                                                      **({'sheet': True} if str(file['path']).lower().endswith('.xlsx') else {}))
                                                                 for file in item['files']]) for item in subject['sets']])
                    for subject in subjects]
        subjects, answers = shelf(catalog.get('subjects', [])), shelf(catalog.get('answers', []))
        return dict(available=bool(subjects or answers), imported=catalog.get('imported', ''), subjects=subjects, answers=answers)

    def _with_paths(self, item):
        return dict(copy.deepcopy(item), files=[dict(file, path=str(self.root / file['path'])) for file in item['files']])

    def find_set(self, set_id):
        """One exam set with its subject and the stored path of each file, for the app's own use."""
        for subject in self._load().get('subjects', []):
            for item in subject['sets']:
                if item['id'] == set_id:
                    return dict(subject=subject['name'], set=self._with_paths(item))
        raise ValueError('Eksamenssættet findes ikke.')

    def _task_source(self, item):
        """The file that holds a set's tasks: the Word file, else the PDF, else the set's web page. One that is no longer
        on this Mac is only named when there is no other."""
        missing = None
        for kind in ('word', 'pdf'):
            for file in item['files']:
                if file.get('group') == 'Opgavesæt' and file.get('kind') == kind and file.get('size', 0) <= REQUIREMENT_LIMIT:
                    path = self.root / file['path']
                    if path.resolve().is_relative_to(self.root.resolve()):
                        if path.is_file():return path
                        missing = missing or path
        return web_root(self.root, item['id']) / 'index.html' if has_web_copy(self.root, item['id']) else missing

    def requirement(self, set_id):
        """An exam set as the teacher's requirements in Opgaveretter: a file name and its content.
        The page gives only the set's id; the app finds the file itself."""
        found = self.find_set(str(set_id))
        item, path = found['set'], self._task_source(found['set'])
        if path is None:
            raise ValueError('Eksamenssættet har ingen opgavefil, der kan læses.')
        if not path.is_file():
            raise ValueError('Filen mangler i appens data. Læg eksamensfilerne ind igen.')
        title = _file_name(' '.join(part for part in (found['subject'], item['title'], item.get('year', '')) if part))
        if path.suffix.lower() == '.html':
            name, data = title + '.txt', page_text(path.read_text(encoding='utf-8', errors='replace')).encode('utf-8')
        else:
            name, data = title + path.suffix.lower(), path.read_bytes()
        # The subject and the set's title say which exam the paper answers: Opgaveretter marks it as that exam.
        return dict(name=name, data=data, subject=found['subject'], title=item['title'])

    def answer_subjects(self):
        """The 12-tals answers by subject, with stored paths."""
        return [dict(name=subject['name'], sets=[self._with_paths(item) for item in subject['sets']])
                for subject in self._load().get('answers', [])]

    def file(self, file_id):
        """The stored file for an id from the catalogue. The app never takes a path from the page."""
        self._load()
        entry = self._files.get(str(file_id))
        if not entry:
            raise ValueError('Filen findes ikke i Eksamen.')
        path = self.root / entry['path']
        # A path from the catalogue stays in the exam folder (as logo_file and web_file check).
        if not path.resolve().is_relative_to(self.root.resolve()):
            raise ValueError('Filen findes ikke i Eksamen.')
        if not path.is_file():
            raise ValueError('Filen mangler i appens data. Læg eksamensfilerne ind igen.')
        return dict(entry, path=path)


def byte_range(header, size):
    """The part of a file asked for in a Range header, as (first, last). None means the whole file.

    A film only plays in WebKit when the server can send parts of it. ValueError means the part is outside the file."""
    match = re.fullmatch(r'bytes=(\d*)-(\d*)', str(header or '').strip())
    if not match or not (match[1] or match[2]):
        return None
    if match[1]:
        first, last = int(match[1]), min(int(match[2]), size - 1) if match[2] else size - 1
    else:
        first, last = max(size - int(match[2]), 0), size - 1
    if first >= size or first > last:
        raise ValueError('Uden for filen')
    return first, last


def main():
    parser = argparse.ArgumentParser(description='Læg eksamenssættene ind i appens data.')
    parser.add_argument('sources', nargs='+', help='En fagmappe (fx "Spansk A") eller en mappe med fag (fx "Andre fag")')
    parser.add_argument('--catalog', help='catalog.json fra Eksamensbibliotek: datoer, materialetype og kendte mangler')
    parser.add_argument('--answers', help='AnswerArchive fra Eksamensbibliotek: mappen med manifest.json og 12-tals besvarelserne')
    parser.add_argument('--root', help='Hvor filerne lægges. Standard: appens fælles datamappe')
    args = parser.parse_args()
    root = Path(args.root) if args.root else default_root()
    ffmpeg = find_ffmpeg()
    def progress(path, error):
        if error:
            print('FEJL', error, flush=True)
        elif path.endswith('.mp4'):
            print('OK', path, flush=True)
    result = import_archive(args.sources, root, args.catalog, ffmpeg, progress=progress, answers=args.answers)
    print(f"{result['subjects']} fag, {result['sets']} sæt, {result['answers']} besvarelser, {result['files']} filer i {root}")
    for error in result['errors']:
        print('Ikke med:', error)
    return 1 if result['errors'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
