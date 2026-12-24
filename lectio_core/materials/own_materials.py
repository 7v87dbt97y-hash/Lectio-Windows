"""The student's own material (notes, a printed book, a film, a link) shelved by subject like the books.

Each file is read when it is added, so an unreadable file is refused at once. A film takes long to read
and is read in the background. A material named in a module, or added to it, is a source for that
module; the rest of the subject's material is only background.
"""
import copy
import hashlib
import re
import shutil
import threading
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

from lectio_core.foundation.storage import atomic_json, load_json

ALLOWED = {'.docx', '.pdf', '.pptx', '.xlsx', '.txt', '.png', '.jpg', '.jpeg'}
MEDIA = {'.mp4', '.mov', '.m4v', '.mp3', '.m4a', '.wav'}
FILE_LIMIT = 200_000_000
MEDIA_LIMIT = 6_000_000_000
COUNT_LIMIT = 300
# Recordings of lessons (lesson_recordings.py) are laid in by the app, one per lesson: a shelf of their own,
# so they never fill the places for the student's own files.
RECORDING_LIMIT = 400
# The previous lesson's recording is background for the next lesson in the subject while it is this new.
RECORDING_BACKGROUND_DAYS = 14
BACKGROUND_TEXT = 60_000
SOURCE_TEXT = 200_000
SOURCE_IMAGES = 12
# "Dit materiale" and "Noter" name nothing; only a title that says something can be recognised in a module.
_GENERIC = re.compile(r'(?i)^(?:noter?|materiale|bog|film|video|tekst|opgaver?|ark|scan|img[ _-]?\d*)\b')


def _words(value):
    return ' '.join(re.findall(r'\w+', str(value or '').casefold()))


def _named_in(title, text):
    return bool(title) and (' ' + title + ' ') in (' ' + _words(text) + ' ')


def belongs_to(item, module):
    """Whether a module builds on this material: it was added to the module, or the module names it."""
    if module.get('url') and module['url'] in item.get('modules', []):
        return True
    if item.get('origin'):
        return False  # A recording belongs to the lesson it was made in, never to one that happens to name it.
    title = _words(item.get('title'))
    if len(title) < 4 or _GENERIC.match(title):
        return False
    links = module.get('links') or []
    named = '\n'.join([str(module.get(key) or '') for key in ('title', 'note', 'homework_text', 'other_text')]
                      + [str(link.get('title') or '') for link in links])
    if _named_in(title, named):
        return True
    # One common word ("Flugt") in a long text says little. A whole title ("España en la calle") says it.
    return ' ' in title and any(_named_in(title, link.get('text')) for link in links)


def pages_asked_for(module, title=''):
    """The page numbers in the teacher's words ("s. 6-11"), for a book too long to send whole."""
    from lectio_core.books.printed_books import page_references
    lines = [str(module.get(key) or '') for key in ('note', 'homework_text', 'other_text')]
    # On a teacher's sheet only the lines about this very book count: the sheet has its own page numbers too.
    for link in module.get('links') or []:
        lines += [line for line in str(link.get('text') or '').splitlines() if _named_in(_words(title), line)]
    try:
        return {page for pages, _ in page_references('\n'.join(lines)) for page in pages}
    except ValueError:
        return set()


def _room(items, recording):
    """The student's own files and the app's recordings each have their own number of places."""
    if recording:
        if sum(1 for item in items if item.get('origin')) >= RECORDING_LIMIT:
            raise ValueError('Der er allerede gemt ' + str(RECORDING_LIMIT) + ' optagelser af timer. Slet nogle under Eget materiale først.')
    elif sum(1 for item in items if not item.get('origin')) >= COUNT_LIMIT:
        raise ValueError('Der er allerede gemt ' + str(COUNT_LIMIT) + ' materialer. Slet nogle først.')


def _format(name):
    suffix = Path(name).suffix.lower()
    return {'.docx': 'Word', '.pdf': 'PDF', '.pptx': 'PowerPoint', '.xlsx': 'Excel', '.txt': 'Tekst'}.get(suffix, 'Billede' if suffix in {'.png', '.jpg', '.jpeg'} else 'Video' if suffix in {'.mp4', '.mov', '.m4v'} else 'Lyd' if suffix in MEDIA else 'Fil')


class OwnMaterials:
    def __init__(self, root, read_file):
        """read_file(bytes, extension) -> {'text', ...}; raises when the file cannot be read."""
        self.root = Path(root)
        self.index = self.root / 'materialer.json'
        self.read_file = read_file
        self.lock = threading.Lock()
        # Only for reading the index into the cache: two threads that found it changed read 60 MB each. A lock of
        # its own, as items() is also called while self.lock is held.
        self._reading = threading.Lock()

    def items(self):
        # The index holds every material's text (up to 60 MB): it is read again only when the file has changed.
        with self._reading:
            try:
                stat = self.index.stat();stamp = (stat.st_mtime_ns, stat.st_size, stat.st_ino)
            except OSError:
                return []
            cached = self.__dict__.get('_items')
            if cached is None or cached[0] != stamp:
                # An index that is not a list of materials is damaged: the backup is used, or the damage is told.
                value = load_json(self.index, {'items': []}, validator=lambda v: isinstance(v, dict) and isinstance(v.get('items', []), list))
                cached = self._items = (stamp, [item for item in value.get('items', []) if isinstance(item, dict) and item.get('id')])
        return copy.deepcopy(cached[1])

    def check_room(self, recording=False):
        """Refuse a new material before its file is received or written, when the shelf is already full."""
        _room(self.items(), recording)

    def _store_in(self, item, folder):
        """Store the material whose file is in folder; a material that is not stored leaves no file behind
        (it could not be seen or deleted in the app, and a film is up to 6 GB)."""
        try:
            return self._store(item)
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise

    def public(self):
        return [{k: v for k, v in item.items() if k not in ('text', 'images')} for item in self.items()]

    def _save(self, items):
        self.root.mkdir(parents=True, exist_ok=True)
        atomic_json(self.index, {'version': 1, 'items': items})

    def _clean_name(self, name):
        return re.sub(r'[^\w .()–-]', '_', Path(str(name or '')).name).strip(' .')[:160]

    def _store(self, item):
        with self.lock:
            items = self.items()
            _room(items, bool(item.get('origin')))
            self._save(items + [item])
        return {k: v for k, v in item.items() if k not in ('text', 'images')}

    def _start(self, subject, modules):
        subject = ' '.join(str(subject or '').split())[:80]
        if not subject:
            raise ValueError('Vælg et fag til materialet.')
        return dict(id=uuid.uuid4().hex[:16], subject=subject, added=datetime.now().isoformat(timespec='seconds'),
                    modules=[str(url) for url in modules or [] if url][:20])

    def add(self, subject, title, *, name='', data=b'', url='', modules=(), notice='', origin=None):
        """notice and origin are for material the app lays in itself (a recording of a lesson): origin says where
        it came from, notice what the answer is told about it."""
        title = ' '.join(str(title or '').split())[:160]
        item = self._start(subject, modules)
        if origin:
            item.update(origin=dict(origin), notice=str(notice or '')[:400])
        if bool(data) == bool(url):
            raise ValueError('Vælg en fil eller skriv et link.')
        if url:
            parsed = urlparse(str(url).strip())
            if parsed.scheme not in ('http', 'https') or not parsed.hostname:
                raise ValueError('Skriv et gyldigt link, der begynder med https://')
            item.update(kind='link', url=parsed.geturl(), title=title or parsed.hostname, format='Link', text='')
        else:
            name = self._clean_name(name)
            suffix = Path(name).suffix.lower()
            if suffix not in ALLOWED:
                raise ValueError('Filtypen kan ikke bruges. Vælg Word, PDF, PowerPoint, Excel, tekst, et billede eller en video.')
            if len(data) > FILE_LIMIT:
                raise ValueError('Filen må højst være 200 MB.')
            self.check_room(bool(origin))
            try:
                parsed = self.read_file(data, suffix)
            except Exception as exc:
                raise ValueError('Filen kunne ikke læses: ' + (str(exc).splitlines()[0] if str(exc) else 'ukendt fejl')) from None
            folder = self.root / item['id']
            try:
                folder.mkdir(parents=True, exist_ok=True)
                (folder / name).write_bytes(data)
            except BaseException:
                shutil.rmtree(folder, ignore_errors=True)
                raise
            item.update(kind='file', name=name, path=str(folder / name), title=title or Path(name).stem, format='Optagelse' if origin else _format(name), status='ready',
                        digest=hashlib.sha256(data).hexdigest(), text=str(parsed.get('text') or '')[:SOURCE_TEXT],
                        images=[dict(title=str(image.get('title') or ''), image_path=str(image['image_path']), page=image.get('page'))
                                for image in parsed.get('images') or [] if image.get('image_path')])
            return self._store_in(item, folder)
        return self._store(item)

    def add_upload(self, subject, title, name, path, modules=()):
        """A file sent to the app piece by piece. A film becomes 'reading'; the caller then reads it."""
        name = self._clean_name(name)
        suffix = Path(name).suffix.lower()
        path = Path(path)
        if suffix in MEDIA:
            if path.stat().st_size > MEDIA_LIMIT:
                raise ValueError('Videoen må højst være 6 GB.')
            item = self._start(subject, modules)
            self.check_room()
            folder = self.root / item['id']
            target = folder / name
            try:
                folder.mkdir(parents=True, exist_ok=True)
                shutil.move(str(path), target)
            except BaseException:
                shutil.rmtree(folder, ignore_errors=True)
                raise
            item.update(kind='file', name=name, path=str(target), title=' '.join(str(title or '').split())[:160] or Path(name).stem,
                        format=_format(name), status='reading', text='', images=[])
            return self._store_in(item, folder)
        if path.stat().st_size > FILE_LIMIT:
            raise ValueError('Filen må højst være 200 MB.')
        return self.add(subject, title, name=name, data=path.read_bytes(), modules=modules)

    def finish_reading(self, ident, *, text='', images=(), notice='', error=''):
        """Save what was heard and seen in a film, or why it could not be read."""
        with self.lock:
            items = self.items()
            item = next((row for row in items if row['id'] == ident), None)
            if not item:
                return
            item.update(status='error' if error else 'ready', error=str(error)[:300], notice=str(notice)[:400],
                        text=str(text)[:SOURCE_TEXT], images=[dict(title=str(row.get('title') or ''), image_path=str(row['image_path'])) for row in images])
            self._save(items)

    def unfinished(self):
        return [item for item in self.items() if item.get('status') == 'reading']

    def remove(self, ident):
        with self.lock:
            items = self.items()
            item = next((i for i in items if i['id'] == ident), None)
            if not item:
                raise ValueError('Materialet findes ikke længere.')
            self._save([i for i in items if i['id'] != ident])
        folder = (self.root / ident).resolve()
        if folder.parent == self.root.resolve() and folder.is_dir():
            shutil.rmtree(folder)
        return True

    def get(self, ident):
        return next((i for i in self.items() if i['id'] == ident), None)

    def _source(self, item, module):
        """A material the module builds on: a source for its tasks, trimmed to the pages asked for when it is long."""
        text = item.get('text', '')
        images = item.get('images') or []
        notice = 'Dit eget materiale, som du selv har lagt ind, fordi modulet bygger på det. Brug det som kilde til opgaven.'
        if item.get('origin'):
            notice = 'Optagelse af timen i dette modul. ' + item.get('notice', '')
        elif item.get('notice'):
            notice += ' ' + item['notice']
        if len(text) > BACKGROUND_TEXT or len(images) > SOURCE_IMAGES:
            pages = pages_asked_for(module, item.get('title'))
            sections = re.split(r'(?m)(?=^Side \d+\n)', text)
            chosen = [section for section in sections if (found := re.match(r'Side (\d+)\n', section)) and int(found[1]) in pages]
            if chosen:
                text = '\n\n'.join(chosen)
                images = [image for image in images if image.get('page') in pages] or images
                notice += ' Kun filens side ' + ', '.join(map(str, sorted(pages))) + ' er med. Bogens egne sidetal kan afvige fra filens.'
            else:
                notice += ' Filen er lang, så kun dens begyndelse er med.'
        return dict(title='Eget materiale: ' + item['title'], url='own-material:' + item['id'], text=text[:BACKGROUND_TEXT], images=images[:SOURCE_IMAGES],
                    source_file=item['path'], content_digest=item.get('digest', ''), error='', continuation_supporting=True, own_material=True, notice=notice)

    def background(self, subject, limit=3, module=None):
        """The subject's files for an answer: those the module builds on first, as sources, then the newest as background."""
        rows = [i for i in self.items() if i.get('subject') == subject and i.get('kind') == 'file'
                and i.get('status', 'ready') == 'ready' and (i.get('text', '').strip() or i.get('images'))]
        rows.sort(key=lambda i: i.get('added', ''), reverse=True)
        sources = [i for i in rows if belongs_to(i, module)] if module else []
        rest = [i for i in rows if i not in sources and i.get('text', '').strip() and not i.get('origin')]
        return [self._source(i, module) for i in sources[:20]] + [
            dict(title='Eget materiale: ' + i['title'], url='own-material:' + i['id'], text=i['text'][:BACKGROUND_TEXT], source_file=i['path'],
                 content_digest=i.get('digest', ''), error='', continuation_supporting=True, own_material=True,
                 notice='Dit eget materiale til faget. Brug det som baggrund, ikke som en tildelt opgave.')
            for i in rest[:limit]] + self._previous_recording(rows, sources, module)

    def _previous_recording(self, rows, sources, module):
        """The recording of the subject's previous lesson, as background: what the teacher said there about this
        lesson's homework. Only its summary and the lesson's end, and only when that lesson is recent."""
        from lectio_core.materials.lesson_recordings import background_text
        try:
            day = datetime.fromisoformat(str((module or {}).get('module_date') or '')[:10])
        except ValueError:
            return []
        earlier = [i for i in rows if i.get('origin') and i not in sources and i.get('text', '').strip()
                   and str(day.date() - timedelta(days=RECORDING_BACKGROUND_DAYS)) <= str(i['origin'].get('lesson_date') or '') < str(day.date())]
        if not earlier:
            return []
        item = max(earlier, key=lambda i: (str(i['origin'].get('lesson_date') or ''), str(i['origin'].get('start') or '')))
        return [dict(title='Eget materiale: ' + item['title'], url='own-material:' + item['id'], text=background_text(item['text'])[:BACKGROUND_TEXT],
                     source_file=item['path'], content_digest=item.get('digest', ''), error='', continuation_supporting=True, own_material=True,
                     notice='Optagelse af faget forrige time (' + str(item['origin'].get('lesson') or item['origin'].get('lesson_date')) + '). '
                            + item.get('notice', '') + ' Brug den som baggrund, fx til hvad læreren sagde om lektien til i dag.')]

    def waiting_modules(self, ident, answers, subject_of):
        """The modules that lack something this material can give: same subject, still missing something,
        last answered before the material came, and either named in the material's module list or naming it."""
        item = self.get(ident)
        if not item or item.get('kind') != 'file' or item.get('status', 'ready') != 'ready':
            return []
        title = _words(item.get('title'))
        usable = len(title) >= 4 and not _GENERIC.match(title)
        result = {}
        for answer in answers:
            module = answer.get('payload') or {}
            url = module.get('url')
            if not url or subject_of(module) != item.get('subject') or str(answer.get('updated') or answer.get('created') or '') >= item.get('added', ''):
                continue
            gaps = '\n'.join(map(str, answer.get('missing') or []))
            if gaps and (belongs_to(item, module) or usable and _named_in(title, gaps)):
                result[url] = dict(url=url, title=answer.get('title') or module.get('title') or '')
        return list(result.values())
