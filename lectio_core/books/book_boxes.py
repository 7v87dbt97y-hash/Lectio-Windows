"""The boxes a book sets its definitions, rules, facts and tables in ("Ved ufuldkommen konkurrence forstås …").

20.12.2026, asked for: when the student asks Chat for a chapter's concepts, the book's own box stands in the answer,
word for word, with an explanation under it. A saved page has lost the box's look (VIEW_SCRIPT keeps bare markup only),
but the page's own data (/api/?id=N) says what each block is, with the same names in every publisher's books:
appearance.extendedcmsElementType "rule" with the subtype "definition", "facts", "overview" (with "key-terms"), and
the type "systime_cms_table" for a table. So a box is never guessed from its words.

The boxes are kept with the saved page (view['boxes']): written when the page is read, and fetched once for a page
that was saved before (GeneralChats, book_boxes in the main file). Only reading markup is kept.
"""
import re
from html import unescape
from urllib.parse import parse_qs, urlsplit

VERSION = 2  # raised when page_boxes reads a page better: the saved boxes are then read once more
MAX_BOXES = 60
MAX_HTML = 12_000
MAX_TEXT = 4_000
LABELS = {'definition': 'Definition', 'regel': 'Regel', 'fakta': 'Fakta', 'begreber': 'Begreber', 'overblik': 'Overblik', 'tabel': 'Tabel'}
_FIGURE_NAME = re.compile(r'(?i)^(?:tabel|figur|illustration|skema|model|oversigt)\s+\d')
_TASKS = re.compile(r'(?i)\b(?:facitliste\w*|facit|opgaver?|øvelser?|mindstekravsopgaver|exercises?|ejercicios?)\b')
_LOWERED = re.compile(r'\b([A-ZÆØÅ][A-Za-zÆØÅæøå]{0,4})_([A-Za-zæøå0-9]{1,6})\b')
_TAGS = {'p', 'strong', 'b', 'em', 'i', 'u', 'ul', 'ol', 'li', 'br', 'sub', 'sup', 'table', 'thead', 'tbody', 'tfoot', 'tr', 'th', 'td', 'blockquote'}


def data_address(url):
    """The address of the page's own data, or '' for an address that names no page."""
    parts = urlsplit(str(url or ''))
    ident = parse_qs(parts.query).get('id', [''])[0]
    return 'https://' + parts.netloc + '/api/?id=' + ident if parts.scheme == 'https' and parts.netloc and ident.isdigit() else ''


def page_rows(data):
    """The blocks of the page's data, or None when the book showed only the free beginning (no login), so a page is
    never kept as one with few boxes."""
    if not isinstance(data, dict) or str(data.get('status') or '') not in ('', '200'):
        return None
    content = data.get('content')
    rows = content.get('colPos0') if isinstance(content, dict) else None
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else None


def _kind(row):
    look = row.get('appearance') if isinstance(row.get('appearance'), dict) else {}
    kind, sub = look.get('extendedcmsElementType') or '', look.get('extendedcmsElementSubType') or ''
    if kind == 'rule':
        return 'definition' if sub == 'definition' else 'regel'
    if kind == 'facts':
        return 'fakta'
    if kind == 'overview':
        return 'begreber' if sub == 'key-terms' else 'overblik'
    return 'tabel' if not kind and row.get('type') == 'systime_cms_table' else ''


def formula_text(alt):
    """A formula picture's LaTeX in plain signs on one line, as clean_box writes it in a box."""
    from lectio_core.ai.chat_files import plain_math
    from lectio_core.books.book_excerpts import latex_text
    # Lines set under each other (\\begin{aligned} … & … \\\\) are one formula here.
    alt = re.sub(r'\\(?:begin|end)\s*\{[^{}]*\}|\\\\|(?:&amp;|&)+', ' ', str(alt or ''))
    return plain_math(latex_text(alt))


def formula_html(alt):
    """The same formula as it stands in a box's markup."""
    from html import escape
    return _LOWERED.sub(r'\1<sub>\2</sub>', escape(formula_text(alt), quote=False))


def with_formulas(box, pictures):
    """What a shown box carries of the book's own formula pictures (pictures: [(LaTeX, file)] of its page): formulas,
    [{html, file}], each for the words it stands in for; and formula, when the box is nothing but one formula."""
    formulas, rest = [], box['html']
    for latex, file in sorted(pictures, key=lambda row: -len(formula_html(row[0]))):
        said = formula_html(latex)
        if len(said) >= 3 and said in rest:
            rest = rest.replace(said, '')
            formulas.append(dict(html=said, file=file))
    alone = len(formulas) == 1 and not re.sub(r'<[^>]+>|\s', '', rest)
    return dict(**({'formulas': formulas} if formulas else {}), **({'formula': box['text']} if alone else {}))


def clean_box(markup):
    """(html, text) of a block's markup: plain reading markup without links, pictures or attributes; a formula drawn
    as a picture as its formula in plain signs."""
    from bs4 import BeautifulSoup, Comment
    from lectio_core.ai.chat_files import plain_math
    from lectio_core.books.book_excerpts import _LATEX
    soup = BeautifulSoup(str(markup or ''), 'html.parser')
    for node in soup.find_all(string=lambda value: isinstance(value, Comment)):
        node.extract()
    for tag in soup.find_all(['script', 'style', 'iframe', 'form', 'button', 'svg', 'template', 'noscript']):
        tag.decompose()
    for image in soup.find_all('img'):
        alt = str(image.get('alt') or '')
        image.replace_with(' ' + formula_text(alt) + ' ' if _LATEX.search(alt) else '')
    for tag in soup.find_all(True):
        if re.fullmatch(r'h[1-6]', tag.name):
            inner = soup.new_tag('strong')
            for child in list(tag.contents):
                inner.append(child.extract())
            tag.name = 'p'
            tag.append(inner)
        elif tag.name in ('div', 'section', 'article') and not tag.find(['p', 'div', 'ul', 'ol', 'table']):
            tag.name = 'p'
        if tag.name not in _TAGS:
            tag.unwrap()
            continue
        tag.attrs = {key: str(tag[key]) for key in ('rowspan', 'colspan') if tag.name in ('td', 'th') and re.fullmatch(r'\d{1,2}', str(tag.get(key, '')))}
    for tag in soup.find_all(['strong', 'b', 'em', 'i', 'u', 'p', 'li', 'ul', 'ol', 'tr']):
        if tag.parent is not None and not tag.get_text(strip=True) and not (tag.name == 'tr' and tag.find(['td', 'th'])):
            tag.decompose() if tag.name not in ('strong', 'b', 'em', 'i', 'u') else tag.replace_with(tag.get_text())
    for node in soup.find_all(string=True):
        said = plain_math(str(node).replace('\xa0', ' '))
        if said != str(node):
            node.replace_with(said)
    # A formula's C_pr is lowered as in the book; the plain text keeps the sign.
    return _LOWERED.sub(r'\1<sub>\2</sub>', str(soup).strip()), box_text(soup)


def box_text(soup):
    """A box as lines of plain text; a table's cells with | between them."""
    from bs4 import BeautifulSoup
    copy = BeautifulSoup(str(soup), 'html.parser')
    for cell in copy.find_all(['td', 'th']):
        if cell.find_next_sibling(['td', 'th']):
            cell.append(' | ')
    for tag in copy.find_all(['p', 'li', 'tr', 'br']):
        tag.append('\n') if tag.name != 'br' else tag.replace_with('\n')
    lines = (' '.join(line.split()) for line in copy.get_text().split('\n'))
    return '\n'.join(line for line in lines if line.strip(' |'))


def page_boxes(rows):
    """The boxes of the page's blocks (page_rows) in the book's order: [{kind, title, html, text}]. What is folded
    inside a box belongs to it; an exercise, an example and the book's own notes are no boxes."""
    boxes, index, name = [], 0, ''
    while index < len(rows):
        row = rows[index]
        content = row.get('content') if isinstance(row.get('content'), dict) else {}
        title, kind, parts = ' '.join(re.sub(r'<[^>]+>', ' ', str(content.get('header') or '')).split()), _kind(row), []
        opened = row.get('type') == 'extended_cms_group_open'
        outside = opened and not kind and (row.get('appearance') or {}).get('extendedcmsElementType')
        if opened and (kind or outside):
            depth, index = 1, index + 1
            while index < len(rows) and depth:
                inner = rows[index]
                depth += {'extended_cms_group_open': 1, 'extended_cms_group_close': -1}.get(inner.get('type'), 0)
                held = inner.get('content') if isinstance(inner.get('content'), dict) else {}
                if depth and held.get('header'):
                    parts.append('<h4>' + str(held['header']) + '</h4>')
                if depth:
                    parts.append(str(held.get('bodytext') or ''))
                index += 1
        else:
            parts.append(str(content.get('bodytext') or ''))
            index += 1
        if not kind or outside:
            # "Tabel 4.2 …" often stands as a heading of its own before the table it names.
            name = title if _FIGURE_NAME.match(title) and not ''.join(parts).strip() else ''
            continue
        html, text = clean_box(''.join(parts))
        if len(text) >= 12 and len(html) <= MAX_HTML and len(text) <= MAX_TEXT and not (kind == 'tabel' and html.count('<tr') < 2):
            boxes.append(dict(kind=kind, title=(title or (name if kind == 'tabel' else ''))[:160], html=html, text=text))
        name = ''
        if len(boxes) >= MAX_BOXES:
            break
    return boxes


def text_tables(view, boxes=()):
    """The tables a saved page has in its running text, as boxes: a book may set a table there instead of in a block of
    its own ("Epoker | Globaliseringsbølger"), and then no box has it. boxes: the page's own ones, which are not
    repeated. A table to fill in (many empty cells) or one of pictures is none. The heading above it is its title."""
    markup = str((view or {}).get('html') or '')
    if '<table' not in markup or _TASKS.search(str(view.get('title') or '')):
        return []
    known, found, heading = [_squeezed(box['text']) for box in boxes], [], ''
    for part in re.finditer(r'<h[1-6]\b[^>]*>(.*?)</h[1-6]>|<table\b(?:(?!<table\b).)*?</table>', markup, re.S):
        if part[1] is not None:
            heading = ' '.join(unescape(re.sub(r'<[^>]+>', ' ', part[1])).split())
            continue
        cells = re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]>', part[0], re.S)
        empty = sum(not re.sub(r'<[^>]+>|&nbsp;|\s', '', cell) for cell in cells)
        if _TASKS.match(heading) or '__IBOG_IMG_' in part[0] or part[0].count('<tr') < 2 or len(cells) < 4 or empty * 3 > len(cells):
            continue
        html, text = clean_box(part[0])
        said = _squeezed(text)
        if len(text) < 12 or len(html) > MAX_HTML or len(text) > MAX_TEXT or any(said in other or other in said for other in known if other):
            continue
        known.append(said)
        found.append(dict(kind='tabel', title=heading[:160], html=html, text=text))
    return found


def _squeezed(text):
    return re.sub(r'[\W_]+', '', str(text or '').casefold())


def kept_boxes(boxes):
    """A page's boxes as they are kept in its saved view."""
    return dict(version=VERSION, rows=boxes)


def is_current(view):
    return isinstance(view.get('boxes'), dict) and view['boxes'].get('version') == VERSION


def saved_boxes(view):
    """The boxes kept with a saved page; None when nobody has looked for them yet."""
    kept = view.get('boxes') if isinstance(view, dict) else None
    boxes = kept.get('rows') if isinstance(kept, dict) else None
    if not isinstance(boxes, list):
        return None
    return [box for box in boxes if isinstance(box, dict) and box.get('kind') in LABELS and isinstance(box.get('html'), str) and isinstance(box.get('text'), str)]
