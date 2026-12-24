"""Billedbeskrivelser: the sheets on how a picture description starts (placements, adjectives) and the photos to
describe, shown on their own page and practised there.

The sheets and the photos are copyrighted (La amarilla, e-Studiar / Anny Holmgaard), so they stay out of Git and the
installer, as the exam sets do. They are copied once into the app's shared data folder ("Lectio AI/Billedbeskrivelser"),
where they survive new builds and belong to every account on the Mac:

    build/python/bin/python3 -m lectio_core.training.picture_library "<mappen med materialet>"

The folder holds the original PDFs and pictures and a catalog, lectio-indhold.json, that says what is on the sheets
(typed in from the sheets, with the underlined words kept) and which file each task's photo comes from. A photo inside
a worksheet PDF is taken out as the JPEG it is stored as, so nothing is lost; a photo stored in strips keeps its strips,
top to bottom, and the page stacks them. The import can be run again: it writes the shelf anew from the catalog.

New tasks made by the AI (picture_maker.py: a free photo from Wikimedia Commons and a task written for it in the same
style) are kept on a shelf of their own beside it ("Billedbeskrivelser fra AI"), which an import leaves alone, and
are listed first with the others.
"""
import argparse
import copy
import re
import shutil
import threading
from pathlib import Path

from lectio_core.foundation.storage import atomic_json, load_json
from lectio_core.training import picture_focus, picture_tasks

SOURCE_CATALOG = 'lectio-indhold.json'
CATALOG = 'indhold.json'
IMAGES = 'billeder'
PDFS = 'pdf'
AI_CATALOG = 'ai-opgaver.json'
AI_IMAGES = 'ai'
AI_GROUP = 'Nye opgaver fra AI'
CONTENT_TYPES = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp',
                 '.gif': 'image/gif', '.pdf': 'application/pdf'}
PICTURE_SUFFIXES = {'.jpg', '.jpeg', '.png', '.webp', '.gif'}
_ID = re.compile(r'[a-z0-9][a-z0-9-]{1,60}')
_FILE = re.compile(r'(?:billeder|pdf|ai)/[A-Za-z0-9][A-Za-z0-9._-]{0,120}')
# The image's own file can be a picture served to the page and sent to the model, nothing else.
MAX_PICTURE_BYTES = 25_000_000


def default_root():
    """Shared by all accounts: the material is the same for everyone. A test instance keeps its own."""
    from lectio_core.foundation.config import DATA_ROOT, EXPLICIT_DATA_DIR, UI_DATA_DIR
    return (UI_DATA_DIR if EXPLICIT_DATA_DIR else DATA_ROOT) / 'Billedbeskrivelser'


def ai_root_for(root):
    """The AI's own shelf beside the material's: an import writes the material's folder anew and must not take it."""
    root = Path(root)
    return root.with_name(root.name + ' fra AI')


def _ai_catalog_valid(value):
    return (isinstance(value, dict) and isinstance(value.get('pictures'), list)
            and all(isinstance(item, dict) and isinstance(item.get('id'), str) and _ID.fullmatch(item['id']) and item['id'].startswith('ai-')
                    and all(isinstance(name, str) and name.startswith(AI_IMAGES + '/') and _FILE.fullmatch(name) for name in item.get('images') or [])
                    for item in value['pictures']))


def _catalog_valid(value):
    return (isinstance(value, dict) and isinstance(value.get('pictures'), list) and isinstance(value.get('sheets'), list)
            and all(isinstance(item, dict) and isinstance(item.get('id'), str) and _ID.fullmatch(item['id']) for item in value['pictures'] + value['sheets']))


class PictureLibrary:
    """The installed shelf: its catalog, its files and the photo of one task for Træning."""

    def __init__(self, root, ai_root=None):
        self.root = Path(root)
        self.ai_root = Path(ai_root) if ai_root else ai_root_for(self.root)
        self.lock = threading.Lock()
        self._loaded = (None, None)

    def catalog(self):
        """The material's catalog with the AI's tasks first among the pictures. Read again when either file changes."""
        path = self.root / CATALOG
        try:
            stamp = path.stat().st_mtime_ns
        except OSError:
            return None
        try:
            ai_stamp = (self.ai_root / AI_CATALOG).stat().st_mtime_ns
        except OSError:
            ai_stamp = None
        with self.lock:
            if self._loaded[0] == (stamp, ai_stamp):
                return self._loaded[1]
            value = load_json(path, None, validator=_catalog_valid)
            if value:
                made = self._ai_pictures()
                if made:
                    value['pictures'] = made + [item for item in value['pictures'] if not item['id'].startswith('ai-')]
                    forms = dict(value.get('verb_forms') or {})
                    for item in made:
                        for verb, words in (item.get('verb_forms') or {}).items():
                            forms.setdefault(verb, words)
                    value['verb_forms'] = forms
            self._loaded = ((stamp, ai_stamp), value)
            return value

    def _ai_pictures(self):
        value = load_json(self.ai_root / AI_CATALOG, None, validator=_ai_catalog_valid)
        return [dict(item, group=AI_GROUP, ai=True) for item in reversed((value or {}).get('pictures') or [])]

    def add_ai_picture(self, item, data):
        """A task the AI made, with its photo (JPEG bytes). The id and the file name are the app's own."""
        import secrets
        ident = 'ai-' + secrets.token_hex(6)
        name = f'{AI_IMAGES}/{ident}.jpg'
        with self.lock:
            (self.ai_root / AI_IMAGES).mkdir(parents=True, exist_ok=True)
            (self.ai_root / name).write_bytes(data)
            value = load_json(self.ai_root / AI_CATALOG, None, validator=_ai_catalog_valid) or dict(pictures=[])
            value['pictures'].append(dict(copy.deepcopy(item), id=ident, images=[name]))
            atomic_json(self.ai_root / AI_CATALOG, value, validator=_ai_catalog_valid)
            self._loaded = (None, None)
        return ident

    def remove_ai_picture(self, ident):
        """Only the AI's own tasks can be deleted, with their photo."""
        if not isinstance(ident, str) or not ident.startswith('ai-') or not _ID.fullmatch(ident):
            raise ValueError('Kun opgaver, AI har lavet, kan slettes.')
        with self.lock:
            value = load_json(self.ai_root / AI_CATALOG, None, validator=_ai_catalog_valid) or dict(pictures=[])
            item = next((item for item in value['pictures'] if item['id'] == ident), None)
            if not item:
                raise ValueError('Opgaven findes ikke.')
            value['pictures'] = [other for other in value['pictures'] if other['id'] != ident]
            atomic_json(self.ai_root / AI_CATALOG, value, validator=_ai_catalog_valid)
            for name in item.get('images') or []:
                path = (self.ai_root / name).resolve()
                if path.is_relative_to(self.ai_root.resolve()):
                    path.unlink(missing_ok=True)
            self._loaded = (None, None)
        return dict(ok=True)

    def used_sources(self):
        """The Commons pages the AI's tasks already use, so a new task gets another photo."""
        value = load_json(self.ai_root / AI_CATALOG, None, validator=_ai_catalog_valid) or dict(pictures=[])
        return {str(item.get('source_url') or '') for item in value['pictures']} - {''}

    def listing(self):
        """What the page shows. Without an import the page says how the material is put in."""
        value = self.catalog()
        if not value:
            return dict(installed=False, title='Billedbeskrivelser', sheets=[], pictures=[], guide=[], drills={}, verb_forms={})
        result = copy.deepcopy(value)
        result['installed'] = True
        result['foci'] = picture_focus.listing()
        result['demands'] = picture_tasks.listing()
        for item in result['pictures'] + result['sheets']:
            item.pop('source', None)
            item.pop('verb_forms', None)
        return result

    def _files(self, value):
        names = set()
        for item in value['pictures']:
            names.update(name for name in item.get('images') or [] if isinstance(name, str))
            if isinstance(item.get('pdf'), str):
                names.add(item['pdf'])
        for sheet in value['sheets']:
            if isinstance(sheet.get('pdf'), str):
                names.add(sheet['pdf'])
        return {name for name in names if _FILE.fullmatch(name)}

    def file(self, name):
        """One of the shelf's own pictures or PDFs, by the name the catalog gives it."""
        value = self.catalog()
        if not value or not isinstance(name, str) or name not in self._files(value):
            raise ValueError('Filen findes ikke i Billedbeskrivelser.')
        shelf = self.ai_root if name.startswith(AI_IMAGES + '/') else self.root
        path = (shelf / name).resolve()
        if not path.is_relative_to(shelf.resolve()) or not path.is_file():
            raise ValueError('Filen findes ikke i Billedbeskrivelser. Læg materialet ind igen.')
        return path, CONTENT_TYPES.get(path.suffix.lower(), 'application/octet-stream')

    def _item(self, ident):
        value = self.catalog()
        if not value or not isinstance(ident, str) or not _ID.fullmatch(ident):
            raise ValueError('Billedbeskrivelsen findes ikke.')
        for item in value['pictures'] + value['sheets']:
            if item['id'] == ident:
                return item
        raise ValueError('Billedbeskrivelsen findes ikke.')

    def pdf(self, ident):
        """The original sheet or worksheet as a PDF, for the app's own viewer."""
        item = self._item(ident)
        if not isinstance(item.get('pdf'), str):
            raise ValueError('Der er ingen PDF til den her.')
        return self.file(item['pdf'])[0]

    def picture(self, ident, wants=None):
        """A task's photo for a conversation in Træning: its title, its task and the picture files, top to bottom. An id
        with a focus after it (picture_focus) is the same photo with that focus's task; focus tells the AI what it asks for.
        wants is what the student demands of the text in an exam's task (picture_tasks); such a task is judged as a whole too."""
        base, focus = picture_focus.split(ident)
        item = self._item(base)
        if 'images' not in item:
            raise ValueError('Billedbeskrivelsen findes ikke.')
        names = [name for name in item.get('images') or [] if isinstance(name, str)]
        paths = [self.file(name)[0] for name in names]
        if not paths:
            raise ValueError('Billedet findes ikke. Læg materialet ind igen.')
        title = str(item.get('title') or 'Billede')
        parts = len(paths)
        images = [dict(image_path=str(path), title=title if parts == 1 else f'{title} (del {number} af {parts}, oppefra)')
                  for number, path in enumerate(paths, 1)]
        task = item.get('task') if isinstance(item.get('task'), dict) else {}
        own = item['focus'] if picture_focus.valid(item.get('focus')) else picture_focus.HOME
        if focus and focus != own:
            task = picture_focus.task_for(task, focus)
        focus = focus or own
        exam = picture_focus.composed(focus, wants, title)
        if exam:
            return dict(id=ident, title='' if picture_focus.shown(focus).get('hides') else title, place=str(item.get('place') or ''), images=images, task=exam['task'], whole=True,
                        focus=dict(name=picture_focus.shown(focus)['name'], rule=exam['rule']))
        told = picture_focus.rule(focus)
        return dict(id=ident, title=title, place=str(item.get('place') or ''), images=images, task=task_text(task),
                    **(dict(focus=dict(name=picture_focus.shown(focus)['name'], rule=told)) if told else {}))


def task_text(task):
    """The task as one short text, as it stands on the worksheet."""
    lines = [str(task.get('instruction') or '').strip()]
    if task.get('verbs'):
        lines.append(f"{task.get('words_label') or 'Inddrag flg. ord:'} {' – '.join(map(str, task['verbs']))}")
    if task.get('glossary'):
        lines.append(f"{task.get('words_label') or 'Brug følgende ord:'} " + '; '.join(f"{item.get('da')}: {item.get('es')}" for item in task['glossary'] if isinstance(item, dict)))
    if task.get('starters'):
        lines.append(('Forslag til begyndelser: ' if task.get('own') else 'Sætningerne: ') + ' / '.join(f'{starter} …' for starter in task['starters']))
    if task.get('ending'):
        lines.append(str(task['ending']))
    return '\n'.join(line for line in lines if line)


_LIBRARIES = {}
_LIBRARIES_LOCK = threading.Lock()


def library(root=None):
    """One shelf object per folder, so the catalog is read once and again only when it changes."""
    folder = Path(root or default_root())
    with _LIBRARIES_LOCK:
        if folder not in _LIBRARIES:
            _LIBRARIES[folder] = PictureLibrary(folder)
        return _LIBRARIES[folder]


# Import -------------------------------------------------------------------------------------------------------------

def _multiply(first, second):
    a, b, c, d, e, f = first
    A, B, C, D, E, F = second
    return [a * A + b * C, a * B + b * D, c * A + d * C, c * B + d * D, e * A + f * C + E, e * B + f * D + F]


def pdf_photos(path):
    """The JPEG pictures drawn on a PDF's first page, top to bottom, as bytes. Only pictures stored as JPEG are taken,
    so they come out exactly as they are stored."""
    import pypdf
    from pypdf.generic import ContentStream
    reader = pypdf.PdfReader(str(path))
    page = reader.pages[0]
    xobjects = (page.get('/Resources') or {}).get('/XObject') or {}
    stack, matrix, drawn = [], [1, 0, 0, 1, 0, 0], []
    for operands, operator in ContentStream(page.get_contents(), reader).operations:
        if operator == b'q':
            stack.append(list(matrix))
        elif operator == b'Q':
            matrix = stack.pop() if stack else [1, 0, 0, 1, 0, 0]
        elif operator == b'cm':
            matrix = _multiply([float(number) for number in operands], matrix)
        elif operator == b'Do':
            name = str(operands[0])
            if name in xobjects and xobjects[name].get_object().get('/Subtype') == '/Image':
                drawn.append((matrix[5] + matrix[3], name))
    photos = []
    for _, name in sorted(drawn, key=lambda item: -item[0]):
        image = xobjects[name].get_object()
        filters = image.get('/Filter')
        filters = list(filters) if isinstance(filters, list) else [filters]
        if filters != ['/DCTDecode']:
            raise ValueError(f'{Path(path).name}: billedet er ikke gemt som JPEG ({filters}).')
        if image.get('/ColorSpace') not in ('/DeviceRGB', '/DeviceGray'):
            raise ValueError(f'{Path(path).name}: billedet har farverummet {image.get("/ColorSpace")}, som appen ikke viser sikkert.')
        data = image._data
        if not data.startswith(b'\xff\xd8'):
            raise ValueError(f'{Path(path).name}: billedet kunne ikke læses som JPEG.')
        photos.append(bytes(data))
    if not photos:
        raise ValueError(f'{Path(path).name}: der er ikke noget billede på første side.')
    return photos


def _source_file(source, relative):
    if not isinstance(relative, str) or not relative or relative.startswith('/') or '..' in Path(relative).parts:
        raise ValueError(f'Ugyldig sti i kataloget: {relative!r}')
    path = (Path(source) / relative).resolve()
    if not path.is_relative_to(Path(source).resolve()) or not path.is_file():
        raise ValueError(f'Filen findes ikke i materialet: {relative}')
    return path


def _safe_name(name):
    stem = re.sub(r'[^A-Za-z0-9._-]+', '-', Path(name).stem).strip('-.') or 'fil'
    return stem[:100] + Path(name).suffix.lower()


def install(source, root=None):
    """Copy the material into the shelf and write the catalog the page reads."""
    source = Path(source).expanduser()
    catalog = load_json(source / SOURCE_CATALOG, None, validator=_catalog_valid)
    if not catalog:
        raise ValueError(f'{SOURCE_CATALOG} mangler eller kan ikke læses i {source}.')
    root = Path(root or default_root())
    staging = root.with_name(root.name + '.ny')
    shutil.rmtree(staging, ignore_errors=True)
    (staging / IMAGES).mkdir(parents=True)
    (staging / PDFS).mkdir()
    result = copy.deepcopy(catalog)
    seen = set()

    def copy_pdf(relative):
        original = _source_file(source, relative)
        if original.suffix.lower() != '.pdf':
            raise ValueError(f'Ikke en PDF: {relative}')
        name = f'{PDFS}/{_safe_name(original.name)}'
        if name in seen and not (staging / name).read_bytes() == original.read_bytes():
            raise ValueError(f'To forskellige PDF-filer hedder {original.name}.')
        shutil.copyfile(original, staging / name)
        seen.add(name)
        return name

    try:
        for item in result['pictures'] + result['sheets']:
            if item['id'] in seen:
                raise ValueError(f'Id bruges to gange: {item["id"]}')
            seen.add(item['id'])
        for sheet in result['sheets']:
            if sheet.get('pdf'):
                sheet['pdf'] = copy_pdf(sheet['pdf'])
        for item in result['pictures']:
            origin = item.pop('source', None) or {}
            images = []
            if origin.get('pdf'):
                item['pdf'] = copy_pdf(origin['pdf'])
                photos = pdf_photos(_source_file(source, origin['pdf']))
                for number, data in enumerate(photos, 1):
                    name = f"{IMAGES}/{item['id']}{'' if len(photos) == 1 else '-' + str(number)}.jpg"
                    (staging / name).write_bytes(data)
                    images.append(name)
            elif origin.get('image'):
                original = _source_file(source, origin['image'])
                if original.suffix.lower() not in PICTURE_SUFFIXES or original.stat().st_size > MAX_PICTURE_BYTES:
                    raise ValueError(f'Ikke et billede, appen kan vise: {origin["image"]}')
                name = f"{IMAGES}/{item['id']}{original.suffix.lower()}"
                shutil.copyfile(original, staging / name)
                images.append(name)
            else:
                raise ValueError(f'{item["id"]}: kataloget siger ikke, hvor billedet kommer fra.')
            item['images'] = images
        atomic_json(staging / CATALOG, result, validator=_catalog_valid)
        old = root.with_name(root.name + '.gammel')
        shutil.rmtree(old, ignore_errors=True)
        if root.exists():
            root.rename(old)
        staging.rename(root)
        shutil.rmtree(old, ignore_errors=True)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return dict(root=str(root), sheets=len(result['sheets']), pictures=len(result['pictures']),
                images=sum(len(item['images']) for item in result['pictures']))


def main(argv=None):
    parser = argparse.ArgumentParser(description='Læg materialet til Billedbeskrivelser ind i appens datamappe.')
    parser.add_argument('source', help=f'mappen med materialet og {SOURCE_CATALOG}')
    parser.add_argument('--root', help='en anden datamappe (til test)')
    args = parser.parse_args(argv)
    done = install(args.source, args.root)
    print(f"Lagt ind i {done['root']}: {done['sheets']} skemaer, {done['pictures']} billedopgaver, {done['images']} billedfiler.")


if __name__ == '__main__':
    main()
