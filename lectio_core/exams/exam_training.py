"""A whole exam set for Træning: its tasks, its reading texts and bilag, and its pictures.

A set's task file is often only the sheet the answers are written in ("Åbn læseteksterne i PDF"): the texts
the tasks are about stand in the set's web version or in its bilag, and the pictures only on the web pages.
The tutor gets all of it from the first message, so no task is asked about a text it cannot see.
"""
import hashlib
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

from lectio_core.exams.exam_web_view import has_web_copy, web_root

# One bilag may not crowd out the rest of the set.
PART_CHARS = 40000
PICTURES = 16
PICTURE_BYTES = 6_000_000
# A logo or a player button is small; a picture a task is about is not.
PICTURE_MIN_BYTES = 4000
PICTURE_TYPES = frozenset({'.png', '.jpg', '.jpeg', '.webp'})
# A PDF page with this little text is a picture (a painting, an advertisement): it is sent as one.
PICTURE_PAGE_CHARS = 200
TASK_CHARS = 200
READ_KINDS = frozenset({'pdf', 'word', 'excel'})
# Files a set's pages link to: older sets keep their reading texts there (a Word file, a saved web page).
LINKED_TYPES = frozenset({'.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.htm', '.html'})
LINKED_FILES = 12
LINKED_BYTES = 15 * 1024 * 1024
_BLOCKS = frozenset({'p', 'div', 'br', 'li', 'tr', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'section', 'article', 'table', 'ul', 'ol',
                     'blockquote', 'figure', 'figcaption', 'pre', 'dt', 'dd'})
_SKIPPED = frozenset({'script', 'style', 'nav', 'noscript', 'template'})
_VOID = frozenset({'br', 'img', 'hr', 'input', 'meta', 'link', 'source', 'area', 'col', 'embed', 'wbr'})
MARK = '\x00{}\x00'


class _SetPage(HTMLParser):
    """The words of a set's web page in reading order, with a mark where each picture stands."""

    def __init__(self):
        super().__init__()
        self.parts, self.pictures, self.links, self.skip, self.link = [], [], [], 0, None

    def handle_starttag(self, tag, attrs):
        if tag in _SKIPPED:
            self.skip += 1
        elif self.skip:
            return
        elif tag in ('img', 'image'):
            values = dict(attrs)
            kinds = str(values.get('class') or '').lower()
            # A drawing with text laid over it holds its picture as <image xlink:href>.
            source = values.get('src') if tag == 'img' else values.get('href') or values.get('xlink:href')
            # The frame's logo and the pictures of a PDF's pages (the PDF itself is read as text) are no task pictures.
            if source and not ('logo' in kinds or 'side' in kinds.split()):
                self.parts.append('\n' + MARK.format(len(self.pictures)) + '\n')
                self.pictures.append(dict(src=source, alt=' '.join(str(values.get('alt') or '').split())))
        elif tag == 'a':
            self.link = dict(href=str(dict(attrs).get('href') or ''), words=[])
        elif tag in _BLOCKS:
            self.parts.append('\n')
        elif tag in ('td', 'th'):
            self.parts.append(' | ')

    def handle_startendtag(self, tag, attrs):
        if tag not in _SKIPPED:
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag in _SKIPPED:
            self.skip = max(0, self.skip - 1)
        elif self.skip:
            return
        elif tag == 'a' and self.link:
            self.links.append((self.link['href'], ' '.join(''.join(self.link['words']).split())))
            self.link = None
        elif tag in _BLOCKS:
            self.parts.append('\n')

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(re.sub(r'\s+', ' ', data))
            if self.link:
                self.link['words'].append(data)


def _lines(text):
    lines = (' '.join(line.split()).strip('| ').strip() if '|' in line else ' '.join(line.split()) for line in str(text).splitlines())
    return [line for line in lines if line]


def _inside(folder, address):
    """The file in the set's folder an address on its page points to, or None."""
    address = str(address).split('?')[0].split('#')[0]
    if not address or re.match(r'(?i)[a-z][a-z0-9+.-]*:|//|/', address):
        return None
    path = (folder / unquote(address)).resolve()
    return path if path.is_relative_to(folder) and path.is_file() else None


def page_words(path):
    """A saved page's own words."""
    reader = _SetPage()
    reader.feed(Path(path).read_text(encoding='utf-8', errors='replace'))
    return '\n'.join(_lines(''.join(reader.parts).replace('\x00', '')))


def web_page(folder, name='index.html'):
    """A web version's text, the pictures in it and the files it links to:
    (text with marks, [dict(path, alt)], [dict(path, title)]). Marks of pictures that cannot be sent
    (a logo, a missing file) are taken out again."""
    folder = Path(folder).resolve()
    reader = _SetPage()
    reader.feed((folder / name).read_text(encoding='utf-8', errors='replace'))
    text = '\n'.join(_lines(''.join(reader.parts)))
    pictures = []
    for index, picture in enumerate(reader.pictures):
        mark = MARK.format(index)
        path = _inside(folder, picture['src'])
        fits = path is not None and path.suffix.lower() in PICTURE_TYPES and PICTURE_MIN_BYTES <= path.stat().st_size <= PICTURE_BYTES
        if not fits:
            text = text.replace(mark, '')
        elif path in [found['path'] for found in pictures]:
            text = text.replace(mark, MARK.format('p%d' % [found['path'] for found in pictures].index(path)))
        else:
            text = text.replace(mark, MARK.format('p%d' % len(pictures)))
            pictures.append(dict(path=path, alt=picture['alt']))
    linked = {}
    for address, title in reader.links:
        path = _inside(folder, address)
        # The print version is the whole set once more.
        if path is None or path.suffix.lower() not in LINKED_TYPES or path.name == name or 'print' in path.stem.lower() \
                or path.stat().st_size > LINKED_BYTES:
            continue
        # "pdf", "(Se som PDF)" and "her" say nothing: the file's own name does.
        if not title or re.fullmatch(r'(?i)\W*(se\s+som\s+)?(pdf|ppt|powerpoint|word|excel|her|here|link)\W*', title):
            title = ' '.join(re.sub(r'[_-]+', ' ', path.stem).split())
        linked.setdefault(path, title)
    # A guide is linked both as PowerPoint and as PDF: the PDF is read.
    linked = [dict(path=path, title=title) for path, title in linked.items()
              if not (path.suffix.lower() in ('.ppt', '.pptx') and any(other.stem == path.stem and other.suffix.lower() == '.pdf' for other in linked))]
    return '\n'.join(_lines(text)), pictures, linked[:LINKED_FILES]


def _new_lines(text, seen):
    """The text without the longer lines an earlier part already has: the web version repeats the task sheet's guide."""
    kept = []
    for line in _lines(text):
        key = re.sub(r'\W+', '', line).casefold()
        if len(key) >= 40:
            if key in seen:
                continue
            seen.add(key)
        kept.append(line)
    return '\n'.join(kept)


def whole_set(library, set_id, read_file):
    """dict(title, subject, text, images, films) for one set in Eksamen.

    read_file(data, extension) is the app's own file reader: dict(text, images) for Word, PDF and Excel.
    images are dict(image_path, title); the same title stands in the text where the picture belongs."""
    found = library.find_set(str(set_id))
    item = found['set']
    task = library.requirement(set_id)
    web = web_root(library.root, item['id']) if has_web_copy(library.root, item['id']) else None
    parts, images, seen, unread, read_files = [], [], set(), [], set()

    def picture(path, about):
        if len(images) >= PICTURES:
            return ''
        title = 'Billede %d' % (len(images) + 1)
        images.append(dict(image_path=str(path), title=title + (' – ' + about[:160] if about else '')))
        return '[' + title + (': ' + about[:160] if about else '') + ']'

    def read(name, data, label):
        """A file's text; a page that is a picture is sent as a picture."""
        suffix = Path(name).suffix.lower()
        if suffix == '.txt':
            return data.decode('utf-8', errors='replace')
        # The same file is often both in the set's folder and linked from its pages.
        stamp = hashlib.sha256(data).hexdigest()
        if stamp in read_files:
            return ''
        read_files.add(stamp)
        try:
            result = read_file(data, suffix) or {}
        except Exception:
            unread.append(label)
            return ''
        text = str(result.get('text') or '')
        if suffix == '.pdf':
            for page in result.get('images') or []:
                if isinstance(page, dict) and page.get('image_path') and len(str(page.get('text') or '').strip()) < PICTURE_PAGE_CHARS \
                        and Path(page['image_path']).is_file():
                    text += '\n' + picture(page['image_path'], label + ', ' + str(page.get('title') or 'side').lower())
        return text

    def add(heading, text):
        text = _new_lines(text, seen)[:PART_CHARS]
        if text.strip():
            parts.append('=== ' + heading + ' ===\n' + text)

    from_web = task['name'].endswith('.txt')
    if not from_web:
        sheet = read(task['name'], task['data'], 'Opgavesættet')
        # A task file made of pictures reads as a letter or two; the set's pages then hold the tasks.
        if web is None or len(sheet.strip()) >= TASK_CHARS:
            add('Opgaver', sheet)
    linked = []
    if web is not None:
        text, pictures, linked = web_page(web)
        for index, entry in enumerate(pictures):
            text = text.replace(MARK.format('p%d' % index), picture(entry['path'], entry['alt']))
        add('Sættets sider: opgaver, læsetekster og bilag' if from_web else 'Sættets sider: læsetekster og bilag', text.replace('\x00', ''))
    films = []
    for file in item['files']:
        kind, group, path = file.get('kind'), file.get('group'), Path(file['path'])
        if kind in ('video', 'audio'):
            films.append(str(file.get('title') or path.stem))
        elif kind == 'image':
            # Only when the pages show no pictures: the web version has the same ones where they belong.
            if web is None and path.suffix.lower() in PICTURE_TYPES and path.is_file() and path.stat().st_size <= PICTURE_BYTES:
                mark = picture(path, str(file.get('title') or ''))
                if mark:
                    parts.append(mark)
        elif kind in READ_KINDS and path.is_file():
            # The set's PDF is the task sheet once more; it is only read when nothing else holds the texts.
            if group == 'Opgavesæt' and (web is not None or from_web or path.suffix.lower() == Path(task['name']).suffix.lower()):
                if path.stat().st_size <= LINKED_BYTES:
                    read_files.add(hashlib.sha256(path.read_bytes()).hexdigest())
                continue
            label = str(file.get('title') or path.stem)
            if path.stat().st_size > 4 * LINKED_BYTES:continue  # never a file of hundreds of MB read whole into memory
            add(('Opgavesættet som ' + label) if group == 'Opgavesæt' else 'Bilag: ' + label, read(path.name, path.read_bytes(), label))
    for entry in linked if web is not None else []:
        path = entry['path']
        if path.suffix.lower() in ('.htm', '.html'):
            add('Side i sættet: ' + entry['title'], page_words(path))
        else:
            add('Bilag: ' + entry['title'], read(path.name, path.read_bytes(), entry['title']))
    if films:
        parts.append('=== Film og lyd i sættet (kan ikke medsendes; eleven ser dem i sættet under Eksamen) ===\n' + '\n'.join(films))
    if unread:
        parts.append('=== Kunne ikke læses ===\n' + '\n'.join(unread))
    return dict(title=task['title'], subject=task['subject'], text='\n\n'.join(parts), images=images, films=films)
