"""Word and PDF files shown inside the app as their pages, laid out like Word and a PDF viewer.

A Word file is converted to PDF with Word's own fonts (Aptos, Calibri …); a PDF is used as it is.
The app's page renderer turns each page into an image. The original is never changed; the pages
are kept per file content, so they are made only once. A PDF's own table of contents (its
bookmarks) is returned as sections, so the viewer can jump to them like a PDF viewer. Each page also
carries its text as runs laid over the picture, so text is marked and copied as text, not read out of a picture.

Each page is also kept as its own small PDF, which the viewer shows: the Mac's web engine draws a PDF in an <img>
at exactly the screen's pixels at any zoom. A page picture of a fixed size is resampled to fit, which puts grey
edges on the letters. The picture remains for a PDF that cannot be split.

The kept pages are tidied when the app starts (prune_previews): pages no document has been shown from for a week
are removed, and the rest is held under a size. A removed document is simply drawn again the next time it is shown.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

PREVIEW_VERSION = b'document-preview-v4'  # v3: hand-made headings kept with their text; v4: the list marks are seen
FONT_DIRS = ('/Applications/Microsoft Word.app/Contents/Resources/DFonts', '/System/Library/Fonts',
             '/System/Library/Fonts/Supplemental', '/Library/Fonts', str(Path.home() / 'Library/Fonts'))
# Sharp on a Retina screen up to about 120 % zoom. A page is 22 MB in memory here, against 74 MB at the slides' size.
PAGE_LONG_EDGE = 2800
# One lock per document (by content): the same file is made once, and a click waits for a background
# warm-up of that very file; another document is drawn alongside instead of queueing behind it.
_LOCKS = tuple(threading.Lock() for _ in range(8))
KEEP_DAYS = 7              # pages not shown for this long are removed
KEEP_BYTES = 300_000_000   # and the pages that are left are held under this, the longest unused going first
FRESH_SECONDS = 86_400     # pages shown within the last day are never removed (they may be on the screen)
_KEY = re.compile(r'[0-9a-f]{64}')
_LIST_START = re.compile(r'^(?:[•·▪‣◦*–—-]\s|\d{1,3}[.)]\s)')


def _usable_words(line):
    words = []
    for word in line.get('words') or []:
        text, box = str(word.get('text') or '').replace('\ufffc', ''), word.get('box')
        if text.strip() and isinstance(box, list) and len(box) == 4:
            words.append(dict(text=text, box=box))
    return words


def _run(words, width, height):
    left, top = min(w['box'][0] for w in words), min(w['box'][1] for w in words)
    right, bottom = max(w['box'][0] + w['box'][2] for w in words), max(w['box'][1] + w['box'][3] for w in words)
    span = max(right - left, 1e-6)
    pieces = []
    for word, following in zip(words, [*words[1:], None]):
        text = word['text']
        if following and not text[-1].isspace():
            gap = (following['box'][0] - word['box'][0] - word['box'][2]) * width
            if gap > .15 * word['box'][3] * height:
                text += ' '
        # Each word's own place in the line: the letters of the app's font differ from the document's, and without
        # this the marking drifts away from the printed text towards the middle of a long line. A word reaches to
        # where the next one begins, so a marking has no seams at the spaces.
        end = following['box'][0] if following and following['box'][0] > word['box'][0] else word['box'][0] + word['box'][2]
        pieces.append([text, round((word['box'][0] - left) / span, 4), round((end - word['box'][0]) / span, 4)])
    pieces[-1][0] = pieces[-1][0].rstrip()
    return dict(t=''.join(piece[0] for piece in pieces).strip(), b=[round(left, 5), round(top, 5), round(span, 5), round(bottom - top, 5)], w=pieces)


def _after(run, following, right_margin):
    """What stands between this run and the next when copied: t a column, s a wrapped line, n a new paragraph."""
    x, y, w, h = run['b']
    ended_early = x + w < right_margin - .1
    if following is None:
        return 'n' if ended_early else 's'
    next_x, next_y = following['b'][:2]
    if abs(next_y - y) < .6 * h and next_x > x:
        return 't'
    gap = next_y - y - h
    new_block = gap > .9 * h or gap < -h or abs(next_x - x) > .015 or _LIST_START.match(following['t'])
    return 'n' if ended_early or new_block else 's'


def text_runs(layer, width, height):
    """A page's lines as pieces of text to lay over its picture: [{t, b: [x, y, w, h], w: [[word, left, width]], a}], in reading order.

    Line by line, split where a wide gap shows a new column or table cell. That is far fewer elements than one per
    word, and a line can be marked in one sweep without the selection jumping between words.
    """
    runs = []
    for line in (layer or {}).get('lines') or []:
        words = _usable_words(line)
        if not words:
            continue
        current = [words[0]]
        for word in words[1:]:
            gap = (word['box'][0] - current[-1]['box'][0] - current[-1]['box'][2]) * width
            if gap > 1.5 * current[-1]['box'][3] * height:
                runs.append(_run(current, width, height))
                current = [word]
            else:
                current.append(word)
        runs.append(_run(current, width, height))
    right_margin = max((run['b'][0] + run['b'][2] for run in runs), default=1)
    for run, following in zip(runs, [*runs[1:], None]):
        run['a'] = _after(run, following, right_margin)
    return runs


def fonts_config(cache_root):
    """A font setup that lets the converter use Word's fonts and the Mac's own."""
    root = Path(cache_root)
    root.mkdir(parents=True, exist_ok=True)
    config = root / 'fonts.conf'
    from xml.sax.saxutils import escape
    from lectio_core.foundation.storage import atomic_bytes
    dirs = ''.join(f'<dir>{escape(str(d))}</dir>' for d in FONT_DIRS if Path(d).is_dir())
    text = ('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig>'
            f'{dirs}<cachedir>{escape(str(root / "fontcache"))}</cachedir></fontconfig>')
    # Two documents converted at once share the file: it is replaced whole, never read half written.
    if not config.is_file() or config.read_text(encoding='utf-8') != text:
        atomic_bytes(config, text.encode('utf-8'), durable=False)
    return config


def add_page_pdfs(pdf, folder, pages):
    """Give each page a vector: the path of a PDF of that page alone, or '' when the picture has to do."""
    target = Path(folder) / 'vektor'
    try:
        from pypdf import PdfReader, PdfWriter
        # A file whose pages all carry the same big resources would be copied once per page: pictures are cheaper then.
        budget = max(3_000_000 * len(pages), 2 * Path(pdf).stat().st_size)
        reader = PdfReader(str(pdf))
        if reader.is_encrypted:
            raise ValueError('Krypteret PDF')
        target.mkdir(parents=True, exist_ok=True)
        for page in pages:
            source = reader.pages[page['page'] - 1]
            # The picture and the text's places are measured on the media box; the engine draws the crop box.
            source.cropbox = source.mediabox
            writer = PdfWriter()
            writer.add_page(source)
            path = target / f"side-{page['page']}.pdf"
            writer.write(path)
            budget -= path.stat().st_size
            if budget < 0:
                raise ValueError('For store sider')
            page['vector'] = str(path)
    except Exception:
        shutil.rmtree(target, ignore_errors=True)
        for page in pages:
            page['vector'] = ''
    return pages


def _vectors_ready(pages):
    return all('vector' in page and (not page['vector'] or Path(page['vector']).is_file()) for page in pages)


_W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'


def _w(name):
    return '{%s}%s' % (_W, name)


def _on(properties, name):
    """Whether a paragraph property like keepNext is switched on (present, and not val="0"/"false")."""
    element = properties.find(_w(name)) if properties is not None else None
    return element is not None and element.get(_w('val'), 'true').lower() not in ('0', 'false', 'off')


def _plain(text):
    return re.sub(r'\s+', ' ', str(text or '')).strip()


def _paragraph_text(paragraph):
    return _plain(''.join(node.text or '' for node in paragraph.iter(_w('t'))))


def _cell_headings(root):
    """Headings inside table cells that should stay with the paragraph under them, in document order."""
    found = []
    for paragraph in root.iter(_w('p')):
        cell = paragraph.getparent()
        following = paragraph.getnext()
        if cell is None or cell.tag != _w('tc') or following is None or following.tag != _w('p'):
            continue
        if _on(paragraph.find(_w('pPr')), 'keepNext') and _paragraph_text(paragraph) and _paragraph_text(following):
            found.append(paragraph)
    return found


def _pdf_lines(page):
    """A PDF page's lines of text: [(baseline from the top in points, font size, text)], top to bottom."""
    height = float(page.mediabox.height)
    parts = []

    def visit(text, cm, tm, _font, size):
        if text.strip():
            y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            parts.append((round(height - y, 1), abs(size * (tm[3] or 1) * (cm[3] or 1)), text))
    page.extract_text(visitor_text=visit)
    lines = {}
    for baseline, size, text in parts:
        key = next((known for known in lines if abs(known - baseline) < 1.5), baseline)
        line = lines.setdefault(key, [size, []])
        line[0] = max(line[0], size)
        line[1].append(text)
    return [(baseline, size, _plain(' '.join(texts))) for baseline, (size, texts) in sorted(lines.items())]


_NUMBER = re.compile(r'^(?:[•·▪‣◦*–—-]|\(?[0-9a-zA-Z]{1,3}[.)])\s*')


def with_kept_headings(data):
    """The Word file again with hand-made headings kept with their text (see keep_headings); as it was if none."""
    import io
    import zipfile
    from lxml import etree
    from lectio_core.answers.keep_headings import keep_headings_with_text
    from lectio_core.foundation.archives import checked_office_zip, safe_xml
    try:
        # Sizes, part names and no DOCTYPE checked before lxml reads the XML; a file that fails is drawn as it is.
        with checked_office_zip(io.BytesIO(data)):pass
        source = zipfile.ZipFile(io.BytesIO(data))
        root = safe_xml(source.read('word/document.xml'))
        if not keep_headings_with_text(root):
            return data
        output = io.BytesIO()
        with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as target:
            for item in source.infolist():
                content = etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True) \
                    if item.filename == 'word/document.xml' else source.read(item.filename)
                target.writestr(item, content)
        return output.getvalue()
    except Exception:
        return data


# Word's list marks in its Symbol and Wingdings fonts, as letters every font has.
_LIST_MARKS = {'Symbol': {'\uf0b7': '•', '\uf02d': '–', '\uf0a7': '♣', '\uf0de': '⇒'},
               'Wingdings': {'\uf0a7': '▪', '\uf0d8': '➢', '\uf0fc': '✓', '\uf076': '❖', '\uf0a8': '◻', '\uf0e0': '→', '\uf06c': '●', '\uf06e': '■', '\uf071': '❑'}}


def with_list_marks(data):
    """The Word file again with its list marks as ordinary letters; as it was if it has none.

    Word's own bullet is a private letter in the Symbol font. The converter found no letter for it with the Mac's Symbol,
    so every bulleted list was shown without its marks. Only the drawn copy is changed, never the student's file."""
    import io
    import zipfile
    from lxml import etree
    from lectio_core.foundation.archives import checked_office_zip, safe_xml
    try:
        with checked_office_zip(io.BytesIO(data)):pass
        source = zipfile.ZipFile(io.BytesIO(data))
        if 'word/numbering.xml' not in source.namelist():
            return data
        root = safe_xml(source.read('word/numbering.xml'))
        changed = 0
        for level in root.iter(_w('lvl')):
            mark, fonts = level.find(_w('lvlText')), next(level.iter(_w('rFonts')), None)
            if mark is None or fonts is None:
                continue
            letter = _LIST_MARKS.get(fonts.get(_w('ascii')) or '', {}).get(mark.get(_w('val')))
            if not letter:
                continue
            mark.set(_w('val'), letter)
            fonts.attrib.clear()
            for side in ('ascii', 'hAnsi', 'cs', 'eastAsia'):
                fonts.set(_w(side), 'Arial Unicode MS' if letter not in '•–' else 'Arial')
            changed += 1
        if not changed:
            return data
        output = io.BytesIO()
        with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as target:
            for item in source.infolist():
                target.writestr(item, etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)
                                if item.filename == 'word/numbering.xml' else source.read(item.filename))
        return output.getvalue()
    except Exception:
        return data


def heading_spacers(data, pdf):
    """The Word file again, with each heading that a table cell left alone at the foot of a page pushed to the next.

    Word keeps a "keep with next" paragraph on the page of the paragraph under it also inside a table cell;
    LibreOffice, which draws the pages shown in the app, ignores it there (and ignores widow/orphan control),
    so "2. La Fayette" could end a page with all its text on the next. The drawn pages are read: a cell
    heading that is the last line above the page's bottom margin gets an invisible spacer just before it,
    as tall as the room left on the page. The heading then starts the next page together with its text,
    as in Word. Only the copy that is drawn is changed. None when no heading was left alone.
    """
    import io
    import zipfile
    from lxml import etree
    from pypdf import PdfReader
    from lectio_core.foundation.archives import checked_office_zip, safe_xml
    try:
        with checked_office_zip(io.BytesIO(data)):pass  # As in with_kept_headings: checked before lxml reads it.
        source = zipfile.ZipFile(io.BytesIO(data))
        root = safe_xml(source.read('word/document.xml'))
        headings = _cell_headings(root)
        if not headings:
            return None
        margins = [float(margin.get(_w('bottom'), 1440)) / 20 for margin in root.iter(_w('pgMar'))]
        bottom_margin = min(margins) if margins else 72.0
        pages = PdfReader(str(pdf)).pages
    except Exception:
        return None
    texts = [_paragraph_text(heading) for heading in headings]
    seen = {}
    spacers = []
    for number, page in enumerate(pages):
        try:
            lines = _pdf_lines(page)
        except Exception:
            return None
        limit = float(page.mediabox.height) - bottom_margin
        body = [line for line in lines if line[0] <= limit + 2]
        for index, (baseline, size, text) in enumerate(lines):
            bare = _NUMBER.sub('', text)
            if bare not in texts:
                continue
            # The n-th time a heading's words are seen is its n-th place in the file.
            occurrence = seen.get(bare, 0)
            seen[bare] = occurrence + 1
            places = [heading for heading, own in zip(headings, texts) if own == bare]
            if occurrence >= len(places) or number == len(pages) - 1 or not body or body[-1][0] != baseline:
                continue
            # Room from the top of the heading's line to the margin, less half a line: the spacer fits on this
            # page, and the heading no longer does.
            top = baseline - 0.8 * size
            room = limit - top - 0.6 * size
            if room > 2:
                spacers.append((places[occurrence], room))
    if not spacers:
        return None
    for heading, room in spacers:
        spacer = etree.Element(_w('p'))
        properties = etree.SubElement(spacer, _w('pPr'))
        spacing = etree.SubElement(properties, _w('spacing'))
        for name, value in (('before', '0'), ('after', '0'), ('line', str(int(room * 20))), ('lineRule', 'exact')):
            spacing.set(_w(name), value)
        size = etree.SubElement(etree.SubElement(properties, _w('rPr')), _w('sz'))
        size.set(_w('val'), '2')
        heading.addprevious(spacer)
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            content = etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True) \
                if item.filename == 'word/document.xml' else source.read(item.filename)
            target.writestr(item, content)
    return output.getvalue()


def page_links(pdf):
    """The links of each page of a drawn document: [[dict(url, b=[x, y, w, h])]], the box as parts of the page from
    its top left corner. Only web addresses (https, http); a link the page cannot place is left out."""
    from pypdf import PdfReader
    result = []
    try:
        pages = PdfReader(str(pdf)).pages
    except Exception:
        return result
    for page in pages:
        links = []
        try:
            box = page.cropbox
            left, bottom, width, height = float(box.left), float(box.bottom), float(box.width), float(box.height)
            for reference in page.get('/Annots') or []:
                note = reference.get_object()
                action = note.get('/A')
                action = action.get_object() if action is not None else {}
                url = str(action.get('/URI') or '')
                if note.get('/Subtype') != '/Link' or not re.match(r'(?i)^https?://[^\s<>"]+$', url) or not width or not height:
                    continue
                x1, y1, x2, y2 = (float(value) for value in note['/Rect'])
                x, w = (min(x1, x2) - left) / width, abs(x2 - x1) / width
                y, h = 1 - (max(y1, y2) - bottom) / height, abs(y2 - y1) / height
                if w > 0 and h > 0 and -0.01 <= x <= 1 and -0.01 <= y <= 1:
                    links.append(dict(url=url[:2000], b=[round(max(0, x), 5), round(max(0, y), 5), round(min(w, 1), 5), round(min(h, 1), 5)]))
        except Exception:
            links = []
        result.append(links)
    return result


def add_page_links(pdf, pages):
    """Each page gets links: where its web links stand, so they can be pressed in the app's page view."""
    found = page_links(pdf)
    for page in pages:
        index = int(page.get('page', 0)) - 1
        page['links'] = found[index] if 0 <= index < len(found) else []


SPACER_SIZE_LIMIT = 25_000_000  # as the warm-up's limit for materials
SPACER_SECONDS = 180


def _own_file(folder, value):
    try:
        path = Path(str(value)).resolve()
        return path.is_relative_to(Path(folder).resolve()) and path.is_file()
    except (OSError, ValueError, TypeError):
        return False


def render_document(path, cache_root, converter, renderer):
    """The pages of a Word file: [{page, width, height, image_path, vector, runs}]."""
    source = Path(path)
    suffix = source.suffix.lower()
    if suffix not in ('.docx', '.doc', '.pdf') or not source.is_file():
        raise ValueError('Filen er ikke et Word- eller PDF-dokument.')
    if source.stat().st_size > 60_000_000:
        raise ValueError('Dokumentet er for stort til at blive vist i appen.')
    data = source.read_bytes()
    if len(data) > 60_000_000:
        raise ValueError('Dokumentet er for stort til at blive vist i appen.')
    if not converter and suffix != '.pdf':
        raise ValueError('Visning i appen kræver LibreOffice. Åbn filen i Word i stedet.')
    if not Path(renderer).is_file():
        raise ValueError('Sidevisningen mangler i appen.')
    key = hashlib.sha256(PREVIEW_VERSION + data).hexdigest()
    folder = Path(cache_root) / key
    saved = folder / 'pages.json'
    with _LOCKS[int(key[:4], 16) % len(_LOCKS)]:
        try:
            pages = json.loads(saved.read_text(encoding='utf-8'))
            # A page's files are trusted only in its own folder (as read_material_file and the slide caches do).
            if pages and all('runs' in page and all('w' in run for run in page['runs']) and _own_file(folder, page['image_path'])
                             and (not page.get('vector') or _own_file(folder, page['vector'])) for page in pages):
                if not _vectors_ready(pages):
                    # Pages from before there were vectors: nothing but the split has to be made.
                    add_page_pdfs(folder / 'dokument.pdf', folder, pages)
                    saved.write_text(json.dumps(pages), encoding='utf-8')
                if not all('links' in page for page in pages):
                    # Pages from before links could be pressed: only where the links stand has to be read.
                    add_page_links(folder / 'dokument.pdf', pages)
                    saved.write_text(json.dumps(pages), encoding='utf-8')
                try:
                    os.utime(saved)  # Shown now: prune_previews keeps what has been shown lately.
                except OSError:
                    pass
                return pages
        except (OSError, ValueError, KeyError, TypeError):
            pass
        document = folder / ('dokument' + suffix)
        # A document seen before already has its PDF: only pages and text are made again, without converting it anew.
        converted = document.with_suffix('.pdf').is_file() and document.is_file()
        if not converted:
            shutil.rmtree(folder, ignore_errors=True)
            folder.mkdir(parents=True, exist_ok=True)
            # Answers saved before headings were kept with their text are shown as they now are made.
            document.write_bytes(with_list_marks(with_kept_headings(data)) if suffix == '.docx' else data)
        environment = dict(os.environ, FONTCONFIG_FILE=str(fonts_config(cache_root)))
        try:
            if suffix != '.pdf' and not converted:
                def convert():
                    with tempfile.TemporaryDirectory(prefix='lectio-document-') as profile:
                        from lectio_core.foundation import office_sandbox
                        office_sandbox.run([str(converter), '-env:UserInstallation=' + Path(profile).as_uri(), '--headless',
                                            '--convert-to', 'pdf', '--outdir', str(folder), str(document)],
                                           reads=[cache_root], writes=[Path(cache_root) / 'fontcache'],
                                           check=True, capture_output=True, timeout=120, env=environment)
                convert()
                # A heading in a table cell is never left alone at the foot of a page: the drawn copy is
                # moved on and drawn again (a push can move later pages, so a few rounds). Each round is a whole
                # conversion: a very large document gets none, and the rounds stop when their time is spent.
                began = time.monotonic()
                for _ in range(4 if suffix == '.docx' and len(data) <= SPACER_SIZE_LIMIT else 0):
                    if time.monotonic() - began > SPACER_SECONDS:
                        break
                    pushed = heading_spacers(document.read_bytes(), document.with_suffix('.pdf'))
                    if pushed is None:
                        break
                    document.write_bytes(pushed)
                    convert()
            pdf = document.with_suffix('.pdf')
            if not pdf.is_file():
                raise ValueError('Dokumentet kunne ikke vises. Åbn det i Word i stedet.')
            output = subprocess.run([str(renderer), str(pdf), str(folder / 'pages'), '--text', f'--long-edge={PAGE_LONG_EDGE}'],
                                    check=True, capture_output=True, text=True, timeout=180)
        except subprocess.CalledProcessError as exc:
            shutil.rmtree(folder, ignore_errors=True)
            raise ValueError('Dokumentet kunne ikke vises. Åbn det i Word i stedet.') from exc
        except subprocess.TimeoutExpired as exc:
            # A conversion stopped half way can leave a half-written PDF that the next opening would trust.
            shutil.rmtree(folder, ignore_errors=True)
            raise ValueError('Dokumentet tog for lang tid at vise. Åbn det i Word i stedet.') from exc
        result = json.loads(output.stdout)
        pages = [dict(page=slide['page'], width=slide['width'], height=slide['height'], image_path=slide['image_path'],
                      runs=text_runs(slide.get('text_layer'), slide['width'], slide['height']))
                 for slide in result.get('slides', []) if Path(slide.get('image_path', '')).is_file()]
        if not pages:
            raise ValueError('Dokumentet indeholder ingen sider, der kan vises.')
        add_page_pdfs(pdf, folder, pages)
        add_page_links(pdf, pages)
        saved.write_text(json.dumps(pages), encoding='utf-8')
        return pages


def _used(folder):
    """When a document's pages were last shown (or made): seconds since 1970."""
    try:
        return (folder / 'pages.json').stat().st_mtime
    except OSError:
        # Half made, or left by a drawing that failed: as old as the folder itself.
        return folder.stat().st_mtime


def _size(folder):
    total = 0
    for root, _dirs, files in os.walk(folder):
        for name in files:
            try:
                total += os.lstat(os.path.join(root, name)).st_size
            except OSError:
                pass
    return total


def prune_previews(cache_root, keep_days=KEEP_DAYS, keep_bytes=KEEP_BYTES, fresh=FRESH_SECONDS, now=None):
    """Tidy the kept pages: {removed, freed, kept, size} (documents and bytes).

    Pages not shown for keep_days are removed; if what is left is over keep_bytes, the longest unused go until it
    fits. Pages shown within fresh seconds always stay. Only a document's own folder (named by its content) is
    touched: the fonts' folder and file beside them are left alone. Nothing but pages the app can draw again from
    the file is kept here, so removing them costs a second or two the next time that document is shown.

    Meant to be run when the app starts, before any page is on the screen: a page that is being looked at is
    read from here.
    """
    root = Path(cache_root)
    now = time.time() if now is None else now
    entries = []
    try:
        children = list(root.iterdir())
    except OSError:
        children = []
    for folder in children:
        try:
            if _KEY.fullmatch(folder.name) and folder.is_dir() and not folder.is_symlink():
                entries.append([folder, _used(folder), _size(folder)])
        except OSError:
            pass
    entries.sort(key=lambda entry: entry[1])  # The longest unused first.
    total = sum(entry[2] for entry in entries)
    removed = freed = 0
    for folder, used, size in entries:
        if now - used < fresh or (now - used < keep_days * 86_400 and total <= keep_bytes):
            continue
        with _LOCKS[int(folder.name[:4], 16) % len(_LOCKS)]:
            try:
                # Looked at again under the lock: a document shown (or being drawn) meanwhile stays.
                if _used(folder) > used:
                    continue
            except OSError:
                continue
            shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            removed, freed, total = removed + 1, freed + size, total - size
    return dict(removed=removed, freed=freed, kept=len(entries) - removed, size=total)


def document_sections(path, limit=200):
    """A PDF's own table of contents: [{title, page, level}] (empty for a PDF without bookmarks or a Word file)."""
    source = Path(path)
    if source.suffix.lower() != '.pdf':
        return []
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(source))
        if reader.is_encrypted:
            return []
        sections = []

        def walk(items, level):
            for item in items:
                if isinstance(item, list):
                    walk(item, level + 1)
                    continue
                try:
                    number = reader.get_destination_page_number(item)
                except Exception:
                    continue
                if number is None:
                    continue
                page = number + 1
                title = ' '.join(str(getattr(item, 'title', '') or '').split())
                if title and len(sections) < limit:
                    sections.append(dict(title=title[:140], page=page, level=min(level, 3)))
        walk(reader.outline, 0)
        return sections
    except Exception:
        return []
