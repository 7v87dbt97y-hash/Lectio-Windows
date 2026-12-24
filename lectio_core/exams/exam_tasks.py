"""The tasks of an exam set, one by one, read from the set's own pages without any AI.

Træning shows a set as a row of tasks to press. The set's web version already has them apart: its menu names the
pages ("Opgave 1", "Spørgsmål 1.1 - 1.7", "Assignment 4A"), and inside a page each question stands under its own
heading ("1.3 (5 %)", "Opgave 2"). Only those strict headings split a page; a set whose pages say nothing of the
kind has no task list and is trained as before.

A picture in a page goes with the task (or the reading text) it stands in: "Giv billedet en titel" is no task
without its picture. Pictures never change a task's text, name or id.

A reading text and a task's wording also go along as blocks (8.12.2026: the page showed them as flat lines, with no
headings, bold questions, underlined glossed words, framed intro, captions or glossary tables). The blocks hold the same
words and pictures as intro/text and images, set out as the set's page sets them out, as plain data the page escapes:
group['intro_blocks'] and task['blocks'] are lists of dict(t=…): {"t":"h","r":RUNS} a heading, {"t":"p","r":RUNS} a
paragraph, {"t":"note","r":RUNS} words in a framed box, {"t":"img","src":…} a picture (the src as in images),
{"t":"cap","r":RUNS} a picture's caption, {"t":"table","rows":[[RUNS, …], …]} a table, {"t":"li","m":"a)","r":RUNS} an
item with its mark. RUNS is [[words, flags], …], flags made of "b" bold, "i" italic, "u" underlined and "s" small; a run
of only "\n" is a line break inside the block ("\n\n" a new paragraph inside a framed box). Reading them never changes a
line, a task or a picture: a page whose layout cannot be read gets no blocks, and the page shows the lines as before.
"""
import re
from html import escape
from html.parser import HTMLParser
from pathlib import Path

from lectio_core.exams.exam_web_view import has_web_copy, web_file, web_root

TASK_CHARS = 6000
INTRO_CHARS = 12000
TITLE_CHARS = 110
MAX_TASKS = 80
# Pictures shown with one task or one reading text; a smaller file is an icon (a pointing finger, a film symbol).
MAX_PICTURES = 12
PICTURE_TYPES = frozenset({'.png', '.jpg', '.jpeg', '.gif', '.webp'})
PICTURE_MIN_BYTES = 3000
PICTURE_BYTES = 12_000_000
# A page that holds tasks, by its name in the menu.
_TASK_PAGE = re.compile(r'(?i)^(opgaver?|assignments?|delprøve|delopgave|spørgsmål|questions?|tasks?|tarea|aufgabe|grammar and language)\b'
                        r'|^[A-C]\d?(:|\s)\s*\S')
_QUESTION_PAGE = re.compile(r'(?i)^(spørgsmål|questions?)\s+(\d+)\.')
_NUMBERED_PAGE = re.compile(r'(?i)^(opgave|assignment)\s+(\d+)$')
# A heading inside a page that begins a task of its own.
_NAMED_HEAD = re.compile(r'(?i)^(opgave|assignment|delopgave|question|spørgsmål|task)\s+(\d+[a-z]?(\.\d+)?|[a-d])\b[\s:.–-]*(.{0,70})$')
_NUMBER_HEAD = re.compile(r'^(\d+\.\d+)\.?\s*(?:\(\s*(\d+)\s*%\s*\))?$')
_WEIGHT = re.compile(r'\(\s*(\d+)\s*%\s*\)')
_BLOCKS = frozenset({'p', 'div', 'br', 'li', 'tr', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'section', 'table', 'ul', 'ol', 'blockquote',
                     'figure', 'figcaption', 'pre', 'dt', 'dd'})
_HEADS = frozenset({'h1', 'h2', 'h3', 'h4', 'strong', 'b'})
_SKIPPED = frozenset({'script', 'style', 'noscript', 'template', 'svg', 'canvas'})
_cache = {}
# The flags a tag, a class or a style gives the words in it (the sets' own style sheet: .lille is small print,
# .image-title a task's bold heading, .image-text a caption in italics).
_FLAG_TAGS = {'b': 'b', 'strong': 'b', 'th': 'b', 'i': 'i', 'em': 'i', 'cite': 'i', 'dfn': 'i', 'var': 'i', 'u': 'u', 'ins': 'u',
              'small': 's', 'sub': 's', 'sup': 's', 'h5': 's', 'h6': 's'}
_FLAG_CLASSES = {'lille': 's', 'image-title': 'b', 'image-text': 'i', 'opgave-italic': 'i', 'inspiration-italic': 'i', 'opgave-underline': 'u'}
# Tags whose end closes what was left open inside them; the inline ones are followed even without flags, so their end
# finds them.
_STYLED = frozenset({'b', 'strong', 'i', 'em', 'cite', 'dfn', 'var', 'u', 'ins', 'small', 'sub', 'sup', 'span', 'font', 'a', 'mark', 'label',
                     'td', 'th', 'li', 'div', 'p', 'h5', 'h6', 'figcaption', 'center', 'blockquote'})
_BOXES = frozenset({'table', 'div', 'ul', 'ol', 'li', 'h1', 'h2', 'h3', 'h4', 'figcaption'})
_BOLD = re.compile(r'font-weight\s*:\s*(bold|bolder|[6-9]00)\b', re.I)
_UNBOLD = re.compile(r'font-weight\s*:\s*(normal|lighter|[1-4]00)\b', re.I)
_ITALIC = re.compile(r'font-style\s*:\s*(italic|oblique)', re.I)
_UNITALIC = re.compile(r'font-style\s*:\s*normal', re.I)
_UNDERLINE = re.compile(r'text-decoration(-line)?\s*:[^;]*underline', re.I)
# A frame all round: "border: black 1px solid", "border-style: dotted"; not "border: 0" nor "border-collapse".
_FRAME = re.compile(r'(?:^|;)\s*border\s*:\s*(?!0(?:px)?\s*(?:;|$)|none|hidden)[^;]*\S|border-style\s*:\s*(solid|dotted|dashed|double)', re.I)
# A table's first column that only marks its rows ("a)", "1.", "b") makes the table a list of items.
_MARK = re.compile(r'^(?:\(?[a-zA-Z]\)|\(?\d{1,2}[.)]|[a-zA-Z]\.?|\d{1,2}|[•·–-])$')
CAPTION_CHARS = 300
HEADING_CHARS = 160


class _Picture(str):
    """A picture's address, standing among a page's lines where the picture stands in the page."""


class _Line(str):
    """A line of a page's text that also knows how the page sets it out (8.12.2026), for the blocks: cells, its runs of
    words per table cell ([[cell, RUNS]]; cell -1 when it stands in no table cell), boxes, what it stands in from the
    outermost (tables, framed boxes, lists, items, headings, captions; shared dicts that know their whole box once the
    page is read), row, its row in the innermost table, and soft, whether a single <br> parts it from the line before
    (the same paragraph). It is the line's own text in every way the tasks are read by."""
    cells, boxes, row, soft = (), (), -1, False


def _tidy(runs, ends=' '):
    """Runs as the line's text has its words: whitespace collapsed to one space and none at either end (nor the chars in
    ends), the spaces at a run's edges without its flags (no underlined gap), and runs alike in flags joined."""
    out = []
    for text, flags in runs:
        text = re.sub(r'\s+', ' ', text)
        core = text.strip(' ')
        for piece, kind in [(' ', '')] * text.startswith(' ') + [(core, flags)] * bool(core) + [(' ', '')] * (bool(core) and text.endswith(' ')):
            if piece == ' ' and (not out or out[-1][0].endswith(' ')):
                continue
            if out and out[-1][1] == kind:
                out[-1][0] += piece
            else:
                out.append([piece, kind])
    while out and not out[0][0].lstrip(ends):
        out.pop(0)
    while out and not out[-1][0].rstrip(ends):
        out.pop()
    if out:
        out[0][0] = out[0][0].lstrip(ends)
        out[-1][0] = out[-1][0].rstrip(ends)
    return out


def _rest(line, rest):
    """The line from where rest begins (a question's number taken off its first words) as a line that still knows how
    the page sets it out. rest itself when that cannot be told."""
    if not isinstance(line, _Line):
        return rest
    try:
        found, drop = _Line(rest), len(line) - len(rest)
        found.__dict__.update(line.__dict__)
        cells = [[index, [list(run) for run in runs]] for index, runs in line.cells]
        for cell in cells:
            if cell[1]:
                kept = []
                for text, flags in cell[1]:
                    if drop >= len(text):
                        drop -= len(text)
                        continue
                    kept.append([text[drop:], flags])
                    drop = 0
                cell[1] = _tidy(kept)
                break
        found.cells = cells
        return found
    except Exception:
        return rest


class _Pages(HTMLParser):
    """The menu's entries and every page's lines. A line is (text, heading): heading when all of it stood in a
    heading or in bold. A picture is a line of its own, (_Picture(address), False)."""

    def __init__(self):
        super().__init__()
        self.menu, self.pages = [], {}
        self.in_menu, self.depth, self.entry = False, 0, None
        self.page, self.skip, self.head = None, 0, 0
        self.words, self.plain, self.waiting = [], False, []
        self.drawing, self.titles = 0, []
        # How the page sets its words out, for the blocks (8.12.2026): the line's runs of words with their flags (and where
        # each table cell begins), the open tags that give flags, the boxes open around the line, the table cell the line
        # began in, how many <br> since the last line and whether a block began or ended since. rich goes off for the rest of
        # the page when any of it fails: the lines never depend on it.
        self.runs, self.style, self.boxes, self.cell = [], [], [], -1
        self.breaks, self.parted, self.rich = 0, True, True

    def _end_line(self, block=True):
        text = ' '.join(''.join(self.words).split()).strip('| ').strip()
        if text and self.page is not None:
            self.pages[self.page].append((self._line(text), not self.plain))
        if self.page is not None:
            self.pages[self.page].extend(self.waiting)
        self.words, self.plain, self.waiting = [], False, []
        self.runs, self.cell = [], self._table()[1]
        self.parted = self.parted or block

    def _break(self):
        """A <br>: it ends the line; one alone keeps the next line in the same paragraph, two begin a new one."""
        self._end_line(block=False)
        self.breaks += 1

    def _table(self):
        """(the innermost open table's box, the cell it is in) or (None, -1)."""
        table = next((box for box in reversed(self.boxes) if box['kind'] == 'table'), None)
        return table, table['cell'] if table else -1

    def _line(self, text):
        """The line as a _Line that knows how the page sets it out; the plain text when that could not be read."""
        try:
            if not self.rich:
                return text
            table = self._table()[0]
            cells, current = [], [self.cell, []]
            for words, flags in self.runs:
                if words is None:
                    cells.append(current)
                    current = [flags, []]
                else:
                    current[1].append((words, flags))
            cells.append(current)
            cells = [[index, _tidy(runs, ' ' if table else '| ')] for index, runs in cells]
            if len(cells) > 1 and not cells[0][1]:
                cells = cells[1:]
            line = _Line(text)
            line.cells, line.boxes, line.row, line.soft = cells, tuple(self.boxes), table['row'] if table else -1, self.breaks == 1 and not self.parted
            return line
        except Exception:
            self.rich = False
            return text
        finally:
            self.breaks, self.parted = 0, False

    def _open(self, tag, values):
        """Follows a tag's flags, a table's rows and cells, and the boxes a line can stand in."""
        try:
            kinds, style = str(values.get('class') or '').lower().split(), str(values.get('style') or '')
            add = _FLAG_TAGS.get(tag, '') + ''.join(_FLAG_CLASSES.get(kind, '') for kind in kinds) \
                + ('b' if _BOLD.search(style) else '') + ('i' if _ITALIC.search(style) else '') + ('u' if _UNDERLINE.search(style) else '')
            drop = ('b' if _UNBOLD.search(style) else '') + ('i' if _UNITALIC.search(style) else '')
            table, _ = self._table()
            level = sum(box['kind'] == 'table' for box in self.boxes)
            if tag in ('td', 'th', 'tr'):
                # A cell left open ends where the next one (or the next row) of its table begins.
                for number in range(len(self.style) - 1, -1, -1):
                    if self.style[number][0] in ('td', 'th') and self.style[number][3] == level:
                        del self.style[number:]
                        break
            if tag in _STYLED or add or drop:
                self.style.append((tag, add, drop, level))
            if table and tag == 'tr':
                table['row'] += 1
                table['cell'] = -1
            elif table and tag in ('td', 'th'):
                table['cell'] += 1
                table['border'] = table['border'] or bool(_FRAME.search(style))
                self.runs.append((None, table['cell']))
            if tag not in _BOXES:
                return
            if tag == 'li':
                if self.boxes and self.boxes[-1]['kind'] == 'li':
                    self.boxes.pop()
                listed = next((box for box in reversed(self.boxes) if box['kind'] == 'list'), None)
                mark = '•'
                if listed and listed['ordered']:
                    listed['count'] += 1
                    number = listed['count'] + listed['start'] - 1
                    mark = (chr(96 + number) if listed['type'] == 'a' and number <= 26 else chr(64 + number) if listed['type'] == 'A' and number <= 26 else str(number)) + '.'
                box = dict(kind='li', mark=mark)
            elif tag == 'table':
                border = str(values.get('border') or '').strip() not in ('', '0') or 'border' in kinds or bool(_FRAME.search(style))
                box = dict(kind='table', border=border, words={}, row=-1, cell=-1)
            elif tag in ('ul', 'ol'):
                start = str(values.get('start') or '1')
                box = dict(kind='list', ordered=tag == 'ol', count=0, start=int(start) if start.isdigit() else 1, type=str(values.get('type') or '1'))
            elif tag == 'div':
                box = dict(kind='fig' if 'image-text' in kinds else 'box' if 'note' in kinds or _FRAME.search(style) else 'div')
            else:
                box = dict(kind='fig' if tag == 'figcaption' else 'head')
            box['tag'] = tag
            # A table, a framed box, a list or a heading inside a table or a framed box makes it no simple table or box:
            # its words are set out as they come.
            if box['kind'] in ('table', 'box', 'list', 'head'):
                for outer in self.boxes:
                    if outer['kind'] in ('table', 'box'):
                        outer['solid'] = True
            self.boxes.append(box)
        except Exception:
            self.rich = False

    def _close(self, tag):
        """A tag's end: its flags end, and so does its box (with whatever was left open inside it)."""
        try:
            for number in range(len(self.style) - 1, -1, -1):
                if self.style[number][0] == tag:
                    del self.style[number:]
                    break
            if tag in _BOXES:
                for number in range(len(self.boxes) - 1, -1, -1):
                    if self.boxes[number]['tag'] == tag:
                        del self.boxes[number:]
                        break
        except Exception:
            self.rich = False

    def _flags(self):
        found = set()
        for _, add, drop, _ in self.style:
            found = (found | set(add)) - set(drop)
        return ''.join(flag for flag in 'bius' if flag in found)

    def _picture(self, tag, values):
        """A picture in the page. One in the middle of a line comes after that line: the line is not cut in two.
        A drawing with text laid over it (newer sets) holds its picture as <image xlink:href>; the drawing's own
        words are still not read."""
        kinds = str(values.get('class') or '').lower()
        source = str((values.get('src') if tag == 'img' else values.get('href') or values.get('xlink:href')) or '').strip()
        # The frame's logo and the pictures of a PDF's pages are no task pictures.
        if self.page is None or (self.skip if tag == 'img' else self.skip != self.drawing or not self.drawing) \
                or not source or 'logo' in kinds or 'side' in kinds.split():
            return
        line = (_Picture(source), False)
        # A picture in a table or a framed box makes it no simple table or box (8.12.2026): the picture stands as itself.
        for box in self.boxes:
            if box['kind'] in ('table', 'box'):
                box['solid'] = True
        if ''.join(self.words).strip('| \t\r\n\f\v'):
            self.waiting.append(line)
        else:
            self.pages[self.page].append(line)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == 'nav' and 'menu' in str(values.get('class') or '').split():
            self.in_menu = True
        elif self.in_menu:
            if tag == 'ul':
                self.depth += 1
            elif tag == 'a' and values.get('data-doc'):
                self.entry = dict(doc=values['data-doc'], title='', depth=self.depth)
        elif tag == 'section' and 'doc' in str(values.get('class') or '').split() and values.get('id'):
            self._end_line()
            self.page = values['id']
            self.pages.setdefault(self.page, [])
            self.sections = 0
            self.style, self.boxes, self.rich = [], [], True
        elif self.page is None:
            return
        elif tag in _SKIPPED:
            self.skip += 1
            self.drawing += tag == 'svg'
        elif tag in ('img', 'image'):
            self._picture(tag, values)
        elif self.skip:
            return
        elif tag == 'section':
            self.sections = getattr(self, 'sections', 0) + 1  # a section inside the page (an appendix box)
            self._end_line()
        elif tag == 'br':
            self._break()
        elif tag in _HEADS:
            if tag != 'strong' and tag != 'b':
                self._end_line()
            self.head += 1
        elif tag in _BLOCKS:
            self._end_line()
        elif tag in ('td', 'th'):
            self.words.append(' | ')
        elif tag == 'span':
            # A picture's own heading ("13. Giv billedet en titel …") is a line of its own: three picture questions in
            # a row, each a span and a picture with nothing between them, were read as one.
            title = 'image-title' in str(values.get('class') or '').split()
            if title:
                self._end_line()
            self.titles.append(title)
        if self.page is not None and not self.skip and not self.in_menu and self.rich:
            self._open(tag, values)

    def handle_startendtag(self, tag, attrs):
        if tag == 'br':
            self._break()
        elif tag in ('img', 'image') and not self.in_menu:
            self._picture(tag, dict(attrs))

    def handle_endtag(self, tag):
        if tag == 'nav' and self.in_menu:
            self.in_menu = False
        elif self.in_menu:
            if tag == 'ul':
                self.depth -= 1
            elif tag == 'a' and self.entry:
                self.entry['title'] = ' '.join(self.entry['title'].split())
                self.menu.append(self.entry)
                self.entry = None
        elif self.page is None:
            return
        elif tag in _SKIPPED:
            self.skip = max(0, self.skip - 1)
            if tag == 'svg':
                self.drawing = max(0, self.drawing - 1)
        elif self.skip:
            return
        elif tag == 'section':
            # Only the page's own end closes it: an inner </section> took every task after it along.
            self._end_line()
            if getattr(self, 'sections', 0):
                self.sections -= 1
            else:
                self.page = None
        elif tag in _HEADS:
            self.head = max(0, self.head - 1)
            if tag not in ('strong', 'b'):
                self._end_line()
        elif tag in _BLOCKS:
            self._end_line()
        elif tag == 'span' and self.titles and self.titles.pop():
            self._end_line()
        if self.page is not None and not self.skip and not self.in_menu and self.rich:
            self._close(tag)

    def handle_data(self, data):
        if self.entry is not None:
            self.entry['title'] += data
        elif self.page is not None and not self.skip:
            self.words.append(data)
            if data.strip() and not self.head:
                self.plain = True
            if self.rich:
                self.runs.append((data, self._flags()))
                table, cell = self._table()
                if table and cell >= 0 and data.strip():
                    table['words'].setdefault(table['row'], set()).add(cell)


def _head(line):
    """(label, rest of the heading, weight) when a line begins a task of its own, else None."""
    text, heading = line
    if isinstance(text, _Picture):
        return None
    found = _NUMBER_HEAD.match(text)
    # "1.3 (5 %)" is a heading wherever it stands; a bare "1.3" only when the page sets it as one.
    if found and (found[2] or heading):
        return found[1], '', found[2] or ''
    found = _NAMED_HEAD.match(text) if heading else None
    if found:
        rest = found[4].strip()
        weight = _WEIGHT.search(rest)
        name = found[1].capitalize() + ' ' + (found[2].upper() if len(found[2]) == 1 and found[2].isalpha() else found[2])
        return name, _WEIGHT.sub('', rest).strip(' :.–-'), weight[1] if weight else ''
    return None


def _words(lines):
    """The lines without the pictures among them."""
    return [line for line in lines if not isinstance(line[0], _Picture)]


def _pictures(lines):
    """[dict(src, after)] of the pictures among some lines: after is how many lines of text stand before it."""
    found, after = [], 0
    for text, _ in lines:
        if not isinstance(text, _Picture):
            after += 1
        elif len(found) < MAX_PICTURES and not any(item['src'] == text for item in found):
            found.append(dict(src=str(text), after=after))
    return found


def _untitled(lines, title=None, always=False):
    """A page's lines without its own title, which is its first line of text: when that line is a heading (and begins
    as title does, where one is given), or whatever it is (always)."""
    for index, (text, heading) in enumerate(lines):
        if isinstance(text, _Picture):
            continue
        if always or heading and (title is None or text.lower().startswith(title.lower()[:12])):
            return lines[:index] + lines[index + 1:]
        break
    return lines


def _first_words(lines):
    """What a tile says under the task's number: the first line that says something."""
    for text, heading in _words(lines):
        if len(text) >= 12:
            cut = str(text) if len(text) <= TITLE_CHARS else text[:TITLE_CHARS].rsplit(' ', 1)[0] + ' …'
            return cut
    return ''


def _text(lines, limit):
    return '\n'.join(text for text, _ in _words(lines))[:limit].strip()


def _split(lines):
    """(lines before the first task heading, [(label, heading's own words, weight, lines)]). Headings that come
    twice (a page that lists its tasks and then gives them) keep the one with the most under it."""
    intro, parts = [], []
    for line in lines:
        head = _head(line)
        if head:
            parts.append([head[0], head[1], head[2], []])
        elif parts:
            parts[-1][3].append(line)
        else:
            intro.append(line)
    best = {}
    for part in parts:
        size = sum(len(text) for text, _ in _words(part[3]))
        if part[0] not in best or size > best[part[0]][0]:
            best[part[0]] = (size, part)
    kept = [part for part in parts if best[part[0]][1] is part]
    return intro, [part for part in kept if _words(part[3]) or part[1]]


_ITEM = re.compile(r'^(\d{1,2})\.\s+(\S.*)$')
_POINTS = re.compile(r'\s*\(?\d+(?:[/,]\d+)?\s*point\)?\.?\s*$', re.I)
MIN_ITEMS = 3


def _numbered(lines):
    """(lines before question 1, [(label, the question, weight, lines)]) of a page whose questions are numbered
    "1. …", "2. …" in a row after a reading text. Only the next number in the row begins a question, so a list
    inside a question ("1. | importa California") begins none. Nor does a numbered row of a table ("6. | Eloi tiene
    quince años"), whatever its number: question 5's own rows 6, 7 and 8 took the place of questions 6, 7 and 8.
    Fewer than three is no row."""
    intro, parts = [], []
    # A row of a table with one cell has no "|" to tell it ("8. Las personas están sentadas", the last statement of
    # question 7's table, 8.12.2026, right before "8. Vælg det rigtige af de fremhævede ord."): of two numbered lines in a
    # row with the same number, the second begins the question. By the lines' words alone, the same with and without the
    # page's blocks.
    def item(line):
        found = None if isinstance(line[0], _Picture) else _ITEM.match(line[0])
        return found if found and not found[2].startswith('|') else None
    numbers = [int(found[1]) if found else None for found in map(item, lines)]
    following = [None] * len(lines)
    for index in range(len(lines) - 2, -1, -1):
        following[index] = numbers[index + 1] if numbers[index + 1] is not None else following[index + 1]
    for index, line in enumerate(lines):
        found = item(line)
        if found and following[index] == int(found[1]):
            found = None
        if found and int(found[1]) == len(parts) + 1:
            parts.append(['Spørgsmål ' + found[1], _POINTS.sub('', found[2]).strip()[:TITLE_CHARS], '', [(_rest(line[0], found[2]), False)]])
        elif parts:
            parts[-1][3].append(line)
        else:
            intro.append(line)
    return (intro, parts) if len(parts) >= MIN_ITEMS else (lines, [])


def _kind(line):
    """(kind of block, the box it is in) of one line, by the innermost box that sets it apart: 'row' of a table, 'note'
    (a framed box with only words in it), 'li', 'h' or 'cap'; else 'p'. A table is a table when a row of it has words in
    two cells; with words in one cell a row it is a framed box when it has a frame, else a layout (the old sets lay out
    their whole page in a table of empty cells round one with the words). A table that holds a picture, a heading, a
    list or another table is set out as it comes."""
    for box in reversed(line.boxes):
        kind = box['kind']
        if kind == 'table':
            spread = max(map(len, box['words'].values()), default=0)
            if box.get('solid') or spread < 2 and not box['border']:
                continue
            if spread < 2:
                return 'note', box
            if line.row >= 0 and any(index >= 0 for index, _ in line.cells):
                return 'row', box
        elif kind == 'box' and not box.get('solid'):
            return 'note', box
        elif kind in ('li', 'head', 'fig'):
            return {'li': 'li', 'head': 'h', 'fig': 'cap'}[kind], box
    return 'p', None


def _caption_like(runs):
    """A short line all in italics or all in small print: under a picture it is the picture's caption."""
    words = [flags for text, flags in runs if text.strip()]
    return bool(words) and sum(len(text) for text, _ in runs) <= CAPTION_CHARS and (all('i' in flags for flags in words) or all('s' in flags for flags in words))


def _place(out, line, cells, picture):
    """Lays one line into the blocks: a row joins its table, a line of the same box joins its block, and a line that only
    one <br> parts from a paragraph joins the paragraph."""
    kind, box = _kind(line)
    last = out[-1] if out else {}
    same = box is not None and last.get('_box') is box
    if kind == 'row':
        if last.get('t') == 'table' and same and last['_row'] == line.row:
            row = last['rows'][-1]
        elif last.get('t') == 'table' and same:
            row = []
            last['rows'].append(row)
            last['_row'] = line.row
        else:
            row = []
            out.append(dict(t='table', rows=[row], _box=box, _row=line.row))
        # Each cell in its column: a cell the line began in the middle of goes on, a cell with nothing read stays empty.
        for index, runs in cells:
            if index < 0:
                continue
            if row and row[-1][0] == index:
                row[-1][1] += [['\n', '']] + [list(run) for run in runs]
                continue
            while len(row) < index:
                row.append([len(row), []])
            row.append([index, [list(run) for run in runs]])
        return
    parts = [[list(run) for run in runs] for _, runs in cells if runs]
    runs = [run for number, part in enumerate(parts) for run in ([[' ', '']] if number else []) + part]
    if kind == 'p' and _caption_like(runs) and (picture or last.get('t') == 'cap' and last.get('_box') is None and line.soft):
        kind = 'cap'
    if kind != 'p' and last.get('t') == kind and (same or kind == 'cap' and box is None and last.get('_box') is None):
        last['r'] += [['\n\n' if kind == 'note' and not line.soft else '\n', '']] + runs
    elif kind == 'p' and len(parts) > 1 and any(index >= 0 for index, _ in cells):
        # A row of a layout table: each cell with words is a paragraph of its own.
        out.extend(dict(t='p', r=part, _cells=True) for part in parts)
    elif kind == 'p' and line.soft and last.get('t') == 'p' and not last.get('_cells'):
        last['r'] += [['\n', '']] + runs
    else:
        out.append(dict(t=kind, r=runs, _box=box, **({'m': box['mark']} if kind == 'li' else {})))


def _clean(runs, heading=False):
    """Runs without empty ones, without line breaks at either end or two in a row, alike runs joined. A heading's runs
    lose their bold (the heading is bold)."""
    out = []
    for text, flags in runs:
        flags = flags.replace('b', '') if heading else flags
        if not text:
            continue
        if not text.strip('\n'):
            if out and not out[-1][0].strip('\n'):
                out[-1][0] = max(out[-1][0], text, key=len)
            elif out:
                out.append([text, ''])
        elif out and out[-1][1] == flags and out[-1][0].strip('\n'):
            out[-1][0] += text
        else:
            out.append([text, flags])
    while out and not out[-1][0].strip('\n'):
        out.pop()
    return out


def _blocks(lines, limit):
    """The blocks of some lines of a page (see the module's doc): the same words as _text(lines, limit) and the same
    pictures as _pictures(lines), set out as the page sets them out. [] when the layout cannot be read."""
    try:
        out, seen, used, picture = [], [], 0, False
        for text, _ in lines:
            if isinstance(text, _Picture):
                if str(text) not in seen and len(seen) < MAX_PICTURES:
                    seen.append(str(text))
                    out.append(dict(t='img', src=str(text)))
                picture = True
                continue
            if used >= limit:
                continue
            line = text if isinstance(text, _Line) else _Line(text)
            cells = line.cells or [[-1, [[str(text), '']]]]
            if used + len(text) > limit:
                room, cut = limit - used, []
                for index, runs in cells:
                    kept = []
                    for words, flags in runs:
                        if room > 0:
                            kept.append([words[:room], flags])
                        room -= len(words)
                    cut.append([index, kept])
                    room -= 3
                cells = cut
            used += len(text) + 1
            _place(out, line, cells, picture)
            picture = False
        done = []
        for block in out:
            if block['t'] == 'img':
                done.append(dict(t='img', src=block['src']))
            elif block['t'] == 'table':
                rows = [row for row in ([_clean(runs) for _, runs in row] for row in block['rows']) if any(row)]
                # A column empty in every row only spaced the table out.
                filled = {index for row in rows for index, cell in enumerate(row) if cell}
                rows = [[cell for index, cell in enumerate(row) if index in filled] for row in rows]
                items = [row for row in ([cell for cell in row if cell] for row in rows) if len(row) == 2 and _MARK.match(''.join(text for text, _ in row[0]))]
                if rows and len(items) == len(rows):
                    # "a) | un anuncio": a list of choices set as a table.
                    done.extend(dict(t='li', m=''.join(text for text, _ in row[0]), r=row[1]) for row in items)
                elif rows:
                    done.append(dict(t='table', rows=rows))
            else:
                runs = _clean(block['r'], block['t'] == 'h')
                if block['t'] == 'h' and len(''.join(text for text, _ in runs)) > HEADING_CHARS:
                    # A paragraph the page sets as a heading (an article's lead in <h2>) is a paragraph in bold.
                    block, runs = dict(block, t='p'), [[text, flags if not text.strip() else ''.join(sorted(set(flags + 'b'), key='bius'.index))] for text, flags in runs]
                if runs or block['t'] == 'li' and block['m']:
                    done.append(dict(t=block['t'], r=runs, **({'m': block['m']} if block['t'] == 'li' else {})))
        return done
    except Exception:
        return []


def _readings(entries, pages, doc, taken):
    """The lines of the pages listed under a part's page in the menu that are no tasks: the texts its tasks are written
    from ("Texto B", "Texto C", "Texto D" under "Delprøve 2"). A page with nothing but its title (a film) is left out."""
    found, depth = [], None
    for entry in entries:
        if depth is None:
            depth = entry['depth'] if entry['doc'] == doc else None
            continue
        if entry['depth'] <= depth:
            break
        lines = pages[entry['doc']]
        if entry['doc'] not in taken and not _TASK_PAGE.match(entry['title']) and (len(_words(lines)) > 1 or _words(lines) and _pictures(lines)):
            found.extend(lines)
    return found


def parse(markup):
    """dict(groups=[dict(title, subtitle, intro, doc, images, intro_blocks, tasks=[dict(id, label, title, weight, text, doc,
    images, blocks)])]) of one set's page. images are the pictures in a task (in a group: in its intro), dict(src, after):
    the address as the page writes it, and how many of the text's lines stand before the picture. intro_blocks and blocks
    are the same set out as the page sets them out (see the module's doc). No tasks found is groups=[]."""
    reader = _Pages()
    reader.feed(markup)
    reader.close()
    groups, used, given = [], set(), set()

    def ident(label):
        base = re.sub(r'[^a-z0-9]+', '-', label.lower().replace('ø', 'o').replace('å', 'a').replace('æ', 'ae')).strip('-') or 'opgave'
        name, number = base, 2
        while name in used:
            name, number = '%s-%d' % (base, number), number + 1
        used.add(name)
        # Cut to 60, two long names alike in their first 60 letters got the same id: the later one gets a number that
        # fits. An id that was not shared stays as it was (saved conversations and forms name their task by it).
        found, number = name[:60], 2
        while found in given:
            suffix = '-%d' % number
            found, number = base[:60 - len(suffix)] + suffix, number + 1
        given.add(found)
        return found

    def task(label, title, weight, lines, doc):
        return dict(id=ident(label), label=label, title=title or _first_words(lines), weight=weight, text=_text(lines, TASK_CHARS), doc=doc,
                    images=_pictures(lines), blocks=_blocks(lines, TASK_CHARS))

    entries = [entry for entry in reader.menu if entry['doc'] in reader.pages]
    index = 0
    while index < len(entries):
        entry = entries[index]
        index += 1
        if not _TASK_PAGE.match(entry['title']):
            continue
        lines = reader.pages[entry['doc']]
        # The page's own title is its first line.
        body = _untitled(lines, entry['title'])
        # "Opgave 1" followed by "Spørgsmål 1.1 - 1.7": the first page is the case, the second its questions.
        follower = entries[index] if index < len(entries) else None
        numbered = _NUMBERED_PAGE.match(entry['title'])
        asked = _QUESTION_PAGE.match(follower['title']) if follower else None
        if numbered and asked and asked[2] == numbered[2]:
            index += 1
            intro, parts = _split(_untitled(reader.pages[follower['doc']], always=True))
            subtitle = next((str(text) for text, heading in _words(body)[:3] if heading and len(text) <= 90), '')
            tasks = [task(label, title, weight, part, follower['doc']) for label, title, weight, part in parts]
            if tasks:
                groups.append(dict(title=entry['title'], subtitle=subtitle, intro=_text(body, INTRO_CHARS), doc=entry['doc'], images=_pictures(body), tasks=tasks, lines=body))
                continue
            body = body + _untitled(reader.pages[follower['doc']], always=True)
        # The pages listed under this one in the menu, or named after it ("Assignment 4" before "Assignment 4A").
        children = []
        while index < len(entries) and _TASK_PAGE.match(entries[index]['title']) and (
                entries[index]['depth'] > entry['depth']
                or entries[index]['title'].lower().startswith(entry['title'].lower()) and len(entries[index]['title']) <= len(entry['title']) + 2):
            children.append(entries[index])
            index += 1
        if children:
            tasks = []
            for child in children:
                inner = _untitled(reader.pages[child['doc']])
                if _words(inner):
                    tasks.append(task(child['title'], '', '', inner, child['doc']))
            if tasks:
                groups.append(dict(title=entry['title'], subtitle='', intro=_text(body, INTRO_CHARS), doc=entry['doc'], images=_pictures(body), tasks=tasks, lines=body))
                continue
        intro, parts = _split(body)
        if len(parts) < 2 and entry['title'].lower().startswith('delprøve'):
            numbered = _numbered(body)
            if numbered[1]:
                intro, parts = numbered
        if len(parts) >= 2 or parts and not _words(intro):
            tasks = [task(label, title, weight, part, entry['doc']) for label, title, weight, part in parts]
            groups.append(dict(title=entry['title'], subtitle='', intro=_text(intro, INTRO_CHARS), doc=entry['doc'], images=_pictures(intro), tasks=tasks, lines=intro))
        elif _words(body):
            # A page that is one task. Pages of that kind in a row ("Assignment 1", "Assignment 2") stand together.
            single = task(entry['title'], '', '', body, entry['doc'])
            if groups and groups[-1].get('loose'):
                groups[-1]['tasks'].append(single)
            else:
                groups.append(dict(title='', subtitle='', intro='', doc=entry['doc'], images=[], tasks=[single], loose=True))
    taken = {item['doc'] for group in groups for item in [group] + group['tasks']}
    for group in groups:
        lines = group.pop('lines', [])
        # The texts listed under a part in the menu that are no tasks go with its reading text (8.12.2026): "Texto B", "C"
        # and "D" under "Delprøve 2", whose tasks are written from them, were in no part, and the task's page never showed
        # their words or pictures. intro and the pictures before stay as they were; theirs come after, after all of intro.
        more = [] if group.get('loose') else _readings(entries, reader.pages, group['doc'], taken)
        group['intro_blocks'] = _blocks(lines + more, INTRO_CHARS)
        if more:
            group['images'] = group['images'] + [dict(image, after=len(_words(lines))) for image in _pictures(lines + more)[len(group['images']):]]
        group.pop('loose', None)
    count = sum(len(group['tasks']) for group in groups)
    return dict(groups=groups if 0 < count <= MAX_TASKS else [])


def _framed(markup):
    """A 2026 edition's own page set in the frame parse reads. The restyling leaves those pages as the ministry made them
    (exam_web_restyle), with a menu of a.web-document-link and a div.web-document for each page, so the newest sets had
    no tasks at all in Træning (22.12.2026: Podimo and Bauhaus Danmark). Any other page comes back as it is."""
    if 'web-document-link' not in markup or '<section class="doc' in markup:
        return markup
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(markup, 'html.parser')
    menu, pages, seen = [], [], set()
    for link in soup.select('a.web-document-link[data-document-id]'):
        ident = str(link['data-document-id'])
        page = soup.find(id='web-document-' + ident)
        if page is None or ident in seen:
            continue
        seen.add(ident)
        entry = '<li><a data-doc="d%s">%s</a></li>' % (escape(ident), escape(' '.join(link.get_text(' ').split())))
        menu.append('<ul>' + entry + '</ul>' if link.get('data-parent-document-id') else entry)
        pages.append('<section class="doc" id="d%s">%s</section>' % (escape(ident), page.decode_contents()))
    return '<nav class="menu"><ul>' + ''.join(menu) + '</ul></nav>' + ''.join(pages) if pages else markup


def _shown(root, set_id, images):
    """The pictures the task's page can show: files of the set itself that are pictures and no icons."""
    kept = []
    for image in images:
        try:
            path, _ = web_file(root, set_id, image['src'].split('#')[0].split('?')[0])
            if path.suffix.lower() in PICTURE_TYPES and PICTURE_MIN_BYTES <= path.stat().st_size <= PICTURE_BYTES:
                kept.append(image)
        except (ValueError, OSError):
            continue
    return kept


def _shown_blocks(blocks, images):
    """The blocks with only the pictures images keeps, each once (8.12.2026): an icon or a missing file is left out, and
    a caption that is under no picture any more stands as an ordinary line."""
    out, kept, allowed, under = [], set(), {image['src'] for image in images}, False
    for block in blocks or []:
        if block['t'] == 'img':
            under = block['src'] in allowed and block['src'] not in kept
            if under:
                kept.add(block['src'])
                out.append(block)
            continue
        if block['t'] == 'cap' and not under:
            block = dict(t='p', r=block['r'])
        under = under and block['t'] == 'cap'
        out.append(block)
    return out


def set_tasks(root, set_id):
    """The tasks of one set in Eksamen. Read once per edition of the set's page."""
    if not re.fullmatch(r'[0-9a-f]{16}', str(set_id)) or not has_web_copy(root, set_id):
        return dict(groups=[])
    path = Path(web_root(root, set_id)) / 'index.html'
    try:
        stamp = path.stat().st_mtime_ns
    except OSError:
        return dict(groups=[])
    found = _cache.get(str(path))
    if not found or found[0] != stamp:
        try:
            tasks = parse(_framed(path.read_text(encoding='utf-8', errors='replace')))
            for group in tasks['groups']:
                for item in [group] + group['tasks']:
                    item['images'] = _shown(root, set_id, item['images'])
                    key = 'intro_blocks' if item is group else 'blocks'
                    item[key] = _shown_blocks(item.get(key), item['images'])
            found = (stamp, tasks)
        except Exception:
            found = (stamp, dict(groups=[]))
        _cache[str(path)] = found
    return found[1]


def find_task(tasks, task_id):
    """(group, task) of a task id in a set's tasks, or None."""
    for group in tasks.get('groups', []):
        for item in group['tasks']:
            if item['id'] == task_id:
                return group, item
    return None
