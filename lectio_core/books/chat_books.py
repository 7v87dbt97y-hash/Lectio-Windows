"""The module chat's books: the subject's iBooks with their chapters, and the chapter the student asks about.

The chat already reads the lesson's own book pages. This adds the rest of the subject's shelf, so the
assistant knows which chapters exist, and reads a chapter when the student names it ("kapitel 8",
"Revolutionernes epoke") or when the assistant itself asks for it by its title on the shelf. The shelf follows
the student's own iBog folders (Mapper), one folder per subject, where they exist. Only reads; nothing is
guessed when a chapter cannot be read.
"""
import re
from html import unescape
from urllib.parse import urlsplit

from lectio_core.books.book_hosts import canonical_book_host
from lectio_core.books.ibog_connection import normalized, requested_sections

MAX_BOOKS = 20
MAX_CHAPTERS = 60
MAX_SECTION_TEXT = 18000
MAX_SECTIONS = 8
MAX_ASKED = 12
MAX_CHOSEN = 4
CHAPTER_INTRO_CHARS = 3000  # a chapter page shorter than this is taken as the chapter's introduction
MAX_CHAPTER_PAGES = 6  # pages read under one chapter
MAX_EXTRA_PAGES = 10  # and under all the chapters of one answer
WHOLE_CHAPTER_PAGES = 14  # when one chapter is asked for with everything in it (Chat)
SECTION_SUBPAGES = 18  # subsections read under all the numbered sections of one answer's lookup (kapitel 27 has 27.3.1 … 27.5.x)


def book_root(url):
    """Which book an address belongs to. A teacher's old link to a renamed publisher (Columbus) is the same book as the app's own (Plenum)."""
    parts = urlsplit(str(url or ''))
    return canonical_book_host(parts.netloc)


def folder_records(folders, known, indexed):
    """The student's own iBog folders (Mapper) as shelf books: one record per book in a folder named after a subject.

    A folder book takes its chapters from the app's own index of the book (indexed), else from any subject's record of it.
    """
    chapters = {}
    for book in known or ():
        chapters.setdefault(book_root(book.get('url')), []).extend(book.get('entries') or [])
    index = {book_root(book.get('url')): book for book in indexed or ()}
    rows = []
    for folder in folders or ():
        for book in folder.get('books') or ():
            root = book_root(book.get('url'))
            if not root:
                continue
            own = index.get(root) or {}
            rows.append(dict(title=str(own.get('title') or book.get('title') or ''), url=book['url'], subject=str(folder.get('name') or ''),
                             entries=list(own.get('entries') or []) + chapters.get(root, []), folder=True))
    return rows


def subject_library(books, subject, links=(), *, chapter_limit=MAX_CHAPTERS):
    """The subject's books with their chapter titles; the books the lesson links to come first.

    When the student keeps an iBog folder for the subject, the folder decides the shelf: its books and the books
    this lesson links to. Without a folder the shelf is every book the app knows for the subject.
    """
    want = normalized(subject)
    if not want:
        return []
    linked = [book_root(link.get('url')) for link in links if book_root(link.get('url'))]
    own = [book for book in books or () if normalized(book.get('subject', '')) == want and book.get('url')]
    kept = {book_root(book['url']) for book in own if book.get('folder')}
    shelf = {}
    for book in sorted(own, key=lambda b: not b.get('folder')):
        root = book_root(book['url'])
        if kept and root not in kept and root not in linked:
            continue
        entry = shelf.setdefault(root, dict(title=str(book.get('title') or ''), url=book['url'], chapters=[]))
        known = {c['url'] for c in entry['chapters']}
        for chapter in book.get('entries', []):
            title = ' '.join(str(chapter.get('title') or '').split())
            if title and chapter.get('url') and chapter['url'] not in known:
                entry['chapters'].append(dict(title=title, url=chapter['url']))
                known.add(chapter['url'])
    order = sorted(shelf.values(), key=lambda b: (book_root(b['url']) not in linked, linked.index(book_root(b['url'])) if book_root(b['url']) in linked else 0, b['title']))
    for book in order:
        book['chapters'] = book['chapters'][:chapter_limit]
        book['linked'] = book_root(book['url']) in linked
    return order[:MAX_BOOKS]


def _label(title):
    return normalized(re.sub(r'^\s*\d+(?:\.\d+)*\.?\s*', '', title))


def requested_chapters(message, library):
    """The chapters a chat message names, as (book, chapter) pairs from the library.

    "kapitel 8" or "8.2" matches by number, "Revolutionernes epoke" by the chapter's own title.
    Numbers prefer the books the lesson links to, so "kapitel 8" is not read from every book on the shelf.
    """
    text = normalized(message)
    try:
        numbers = [number for kind, number in requested_sections(str(message or '')) if kind == 'chapter']
    except ValueError:
        numbers = []
    found = []
    for book in library:
        for chapter in book['chapters']:
            label = _label(chapter['title'])
            if len(label) >= 5 and re.search(r'(?:^|\s)' + re.escape(label) + r'(?=\s|$)', text):
                found.append((book, chapter))
    if numbers:
        linked = [b for b in library if b.get('linked')] or library[:1]
        for number in numbers:
            for book in linked:
                for chapter in book['chapters']:
                    head = re.match(r'^\s*(\d+(?:\.\d+)*)\.?\s', chapter['title'])
                    if head and head[1] == number:
                        found.append((book, chapter))
    seen = set()
    unique = []
    for book, chapter in found:
        if chapter['url'] not in seen:
            seen.add(chapter['url'])
            unique.append((book, chapter))
    return unique[:MAX_SECTIONS]


def chosen_chapters(names, library, read=()):
    """The chapters the chat model asks to read, as (book, chapter) pairs: only titles that stand on the shelf.

    A title is matched whole, with or without its number and with or without the book's title in front
    ("Marketing: 22. Segmentering"). A title that several books share is read from the lesson's own book.
    Chapters already read (read holds their addresses) are left out.
    """
    done = set(read)
    found = []
    for name in list(names or ())[:MAX_ASKED]:
        text = normalized(name)
        if not text:
            continue
        hits = []
        for book in library:
            title = normalized(book['title'])
            rest = text[len(title):].strip() if title and text.startswith(title + ' ') else ''
            for chapter in book['chapters']:
                whole, label = normalized(chapter['title']), _label(chapter['title'])
                if text == whole or rest == whole or (len(label) >= 5 and label in (text, rest)):
                    hits.append((bool(rest), book, chapter))
        if any(named for named, _, _ in hits):
            hits = [hit for hit in hits if hit[0]]
        if len({book['url'] for _, book, _ in hits}) > 1:
            hits = [hit for hit in hits if hit[1].get('linked')] or hits[:1]
        for _, book, chapter in hits:
            if chapter['url'] not in done:
                done.add(chapter['url'])
                found.append((book, chapter))
    return found[:MAX_CHOSEN]


def has_pages_under(title):
    """A chapter that can hold pages of its own ("11. Segmentering", "Eksamen"), not a section or an exercise
    ("11.2 Målgruppevalg", "Opgave 11.12: …", "Case 18.2")."""
    text = ' '.join(str(title or '').split())
    return bool(text) and not re.match(r'(?i)^(?:\d+\.\d|(?:opgaver?|case|øvelse|exercise|task)\b)', text)


def subsections(title, pages, only=()):
    """The pages that are numbered under a section: 27.3 has 27.3.1 and 27.3.2, never 27.4 or "Opgaver til 27.3".

    The reader's contents answer with the pages after a section that has none of its own, so the number decides.
    only: the subsections asked for by number ("27.3.1"); with none of them there, all are given."""
    number = re.match(r'\s*(\d+(?:\.\d+)+)', str(title or ''))
    if not number:
        return []
    under = [(found[1], page) for page in pages or () if (found := re.match(r'\s*(\d+(?:\.\d+)+)', str(page.get('title') or '')))
             and found[1].startswith(number[1] + '.')]
    asked = [page for own, page in under if own in set(only or ())]
    return asked or [page for _, page in under]


def book_sources(sections, sources):
    """Sections read for the chat, added as sources after the lesson's own (same page only once)."""
    known = {s.get('url') for s in sources if s.get('url')}
    added = []
    for section in sections:
        url = section.get('url', '')
        if not url or url in known:
            continue
        known.add(url)
        text = str(section.get('text') or '')
        cut = len(text) > MAX_SECTION_TEXT
        notice = 'Bogkapitel læst til chatten' + (' · ' + section['origin'] if section.get('origin') else '') + (' · teksten er afkortet' if cut else '')
        added.append(dict(id='K' + str(len(sources) + len(added) + 1), title=section.get('title') or 'Bogafsnit',
                          book_title=section.get('book', ''), text=text[:MAX_SECTION_TEXT], url=url, file='', pages='',
                          notice=notice, source_kind='teori', section='', error=section.get('error', '')))
    return sources + added


def library_outline(library):
    """What the chat model sees of the shelf: book titles and their chapter titles, no page text."""
    return [dict(book=b['title'], lesson_links_here=b.get('linked', False), chapters=[c['title'] for c in b['chapters']]) for b in library]


def lesson_book_pages(links):
    """The lesson's own book pages, for the chat's chapter suggestions."""
    from lectio_core.books.book_hosts import is_book_url
    pages = []
    seen = set()
    for link in links or ():
        url = str(link.get('url') or '')
        title = ' '.join(str(link.get('title') or '').split())
        if not is_book_url(url) or link.get('error') or not title or url in seen or link.get('test') or link.get('exam'):
            continue
        if not str(link.get('text') or '').strip():
            continue
        seen.add(url)
        pages.append(dict(title=title, book=str(link.get('book_title') or ''), url=url))
    return pages[:4]


def chat_suggestions(pages, library):
    """Short starting prompts built on the lesson's book sections (at most three).

    Each has a short label for the chip and the full prompt that is put in the message field.
    Without book pages the chat offers the general starters.
    """
    if not pages:
        rows = [dict(label='Forklar dagens teori', prompt='Forklar dagens teori ud fra modulets materiale.'),
                dict(label='Hjælp mig med en opgave', prompt='Hjælp mig i gang med en af modulets opgaver.')]
        if library:
            rows.append(dict(label='Hvilke kapitler passer til modulet?', prompt='Hvilke kapitler i fagets bøger hænger sammen med dette modul? Peg på de vigtigste, og forklar kort hvorfor.'))
        return rows
    first = pages[0]
    source = '«' + first['title'] + '»' + (' fra ' + first['book'] if first.get('book') else '')
    rows = [dict(label='Forklar ' + first['title'], prompt='Forklar bogafsnittet ' + source + ' med dine egne ord, og fremhæv de vigtigste begreber.'),
            dict(label='Stil mig spørgsmål', prompt='Stil mig fem spørgsmål til bogafsnittet ' + source + ', ét ad gangen, og giv mig feedback på hvert svar.')]
    if len(pages) > 1:
        rows.append(dict(label='Sammenlign afsnittene', prompt='Hvordan hænger ' + ' og '.join('«' + p['title'] + '»' for p in pages[:3]) + ' sammen? Brug bogens tekst.'))
    elif library:
        rows.append(dict(label='Relevante kapitler', prompt='Hvilke kapitler i fagets bøger hænger sammen med ' + source + ' og dette modul? Forklar kort hvorfor.'))
    return rows[:3]


# --- The book page's own pictures, files and setup -------------------------------------------------------------
# A read book page is kept with its pictures (files) and its markup. The chat got only the text, so it could
# explain "Illustration 22.2: AIDAE-modellen" but neither show it nor put it into a document. These give every
# book source its figures (caption, credit, file), the files the page offers (templates) and the page's setup.

MAX_OUTLINE = 90       # lines of one page's setup
MAX_FIGURES = 24       # figures listed for one page
MAX_SEEN = 8           # book figures attached for the model to look at in one answer, beside the lesson's own
MAX_PICTURES = 24      # pictures attached in all (the same room as context_images.select_context_images)
MAX_HANDED = 40        # picture files handed to the agent that edits a file
MAX_HANDED_BYTES = 40_000_000
_SLOT = re.compile(r'__IBOG_IMG_(\d+)__')
_MODEL_CAPTION = re.compile(r'(?i)^\s*(?:illustration|figur|figure|fig\.|model|tabel|table|kort|graf|diagram)\b')
_CREDIT = re.compile(r'(?i)^\s*(?:foto|kilde|source|photo|gengivet|illustration af|tegning)\b')
_NUMBER = re.compile(r'(?i)\b(?:illustration|figur|figure|tabel|model)\s+(\d+(?:\.\d+)*)')


def _clean(text, limit=220):
    return ' '.join(str(text or '').split())[:limit]


def is_math(alt):
    """Whether a picture is a formula or a symbol of one, by the text the book gives it: its LaTeX ("\\sigma^2", "f(x)")."""
    alt = unescape(str(alt or '')).strip()
    return bool(re.search(r'\\[a-zA-Z{,;]|[=^]', alt) or re.fullmatch(r'(?![^\W\d_]{2,}$)\S{1,6}', alt))


def _walk(html):
    """The page's markup as events in reading order: ('h', level, text), ('img', slot, alt, the text right before it), ('caption', [lines]),
    ('table', rows, columns, first row), ('link', address, text) and ('figure',) where one begins."""
    from html.parser import HTMLParser

    events = []

    class Reader(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.heading = None      # [level, parts]
            self.caption = None      # lines of the figcaption being read
            self.line = []
            self.tables = []         # [rows, widest row, first row's cells, cells of the row being read]
            self.cell = None
            self.link = None         # [address, parts]
            self.before = ''         # the last of the running text, for a picture without a name

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if re.fullmatch(r'h[1-6]', tag):
                self.heading = [int(tag[1]), []]
            elif tag == 'img':
                slot = _SLOT.search(attrs.get('src') or '')
                if slot:
                    events.append(('img', int(slot[1]), _clean(attrs.get('alt')), _clean(self.before[-400:])[-140:]))
            elif tag == 'figure':
                events.append(('figure',))
            elif tag == 'figcaption':
                self.caption, self.line = [], []
            elif tag == 'table':
                self.tables.append([0, 0, None, None])
            elif tag == 'tr' and self.tables:
                self.tables[-1][3] = []
            elif tag in ('td', 'th') and self.tables and self.tables[-1][3] is not None:
                self.cell = []
            elif tag == 'a' and attrs.get('href'):
                self.link = [attrs['href'], []]
            elif tag in ('p', 'div', 'br', 'li') and self.caption is not None:
                self._line()

        def _line(self):
            text = _clean(''.join(self.line))
            self.line = []
            if text and self.caption is not None and text not in self.caption:
                self.caption.append(text)

        def handle_endtag(self, tag):
            if re.fullmatch(r'h[1-6]', tag) and self.heading:
                text = _clean(''.join(self.heading[1]))
                if text:
                    events.append(('h', self.heading[0], text))
                self.heading = None
            elif tag == 'figcaption' and self.caption is not None:
                self._line()
                events.append(('caption', self.caption))
                self.caption = None
            elif tag in ('td', 'th') and self.cell is not None and self.tables:
                self.tables[-1][3].append(_clean(''.join(self.cell), 60))
                self.cell = None
            elif tag == 'tr' and self.tables and self.tables[-1][3] is not None:
                table = self.tables[-1]
                table[0] += 1
                table[1] = max(table[1], len(table[3]))
                table[2] = table[2] if table[2] is not None else table[3]
                table[3] = None
            elif tag == 'table' and self.tables:
                rows, columns, first, _ = self.tables.pop()
                if rows and not self.tables:
                    events.append(('table', rows, columns, [cell for cell in first or [] if cell][:6]))
            elif tag == 'a' and self.link:
                events.append(('link', self.link[0], _clean(''.join(self.link[1]))))
                self.link = None
            elif tag in ('p', 'div', 'li') and self.caption is not None:
                self._line()

        def handle_data(self, data):
            if self.caption is None and data.strip():
                self.before = (self.before + ' ' + data)[-600:]
            if self.heading:
                self.heading[1].append(data)
            if self.caption is not None:
                self.line.append(data)
            if self.cell is not None:
                self.cell.append(data)
            if self.link:
                self.link[1].append(data)

    reader = Reader()
    try:
        reader.feed(str(html or ''))
        reader.close()
    except Exception:
        pass
    return events


_LABEL = re.compile(r'(?i)^(?:illustration|figur|figure|tabel|table|model|diagram|graf)\s+\d')
_NUMBERED = re.compile(r'(?i)\b(?:illustration|figur|figure|tabel|table|model)(?:en)?\s+(\d+(?:\.\d+)*)')


def figure_numbers(text):
    """The figures a text names by number: "vis figur 13.5" is ["13.5"]."""
    return list(dict.fromkeys(_NUMBERED.findall(str(text or ''))))


def page_numbers(view):
    """The numbers of the figures that stand on a page, also the ones the book sets as tables."""
    names = [_clean(unescape(re.sub(r'<[^>]+>', ' ', found))) for found in re.findall(r'<(?:h[3-6]|figcaption)>(.*?)</(?:h[3-6]|figcaption)>', str((view or {}).get('html') or ''), re.S)]
    names += [str((image or {}).get('caption') or '') for image in (view or {}).get('images') or []]
    return {number for name in names if _LABEL.match(name) for number in figure_numbers(name)[:1]}


_IMAGE_TAG = re.compile(r'<img\b[^>]*__IBOG_IMG_(\d+)__[^>]*>')


def misnamed(view):
    """The numbers of the page's pictures that got a name that is not theirs. The page is read with the rule that a label
    ("Illustration 11.4: Sociodemografiske variable") names the next picture, but the book sets many figures as tables:
    then a photo or a formula further down took the table's name (21.12.2026)."""
    view = view or {}
    images, html = view.get('images') or [], str(view.get('html') or '')
    if not any(image and _LABEL.match(str(image.get('caption') or '')) for image in images):
        return set()
    wrong = set()
    for tag in _IMAGE_TAG.finditer(html):
        slot = int(tag[1])
        name = _clean((images[slot] or {}).get('caption')) if slot < len(images) else ''
        if not _LABEL.match(name):
            continue
        alt = re.search(r'\balt="([^"]*)"', tag[0])
        if alt and is_math(alt[1]):
            wrong.add(slot)  # A formula says itself what it is.
            continue
        heading = None
        for found in re.finditer(r'<h([3-6])>(.*?)</h\1>', html[:tag.start()], re.S):
            if _clean(unescape(re.sub(r'<[^>]+>', '', found[2]))).startswith(name[:25]):
                heading = found
        between = html[heading.end():tag.start()] if heading else ''
        # A figure the book sets as a table or a list of points: the name is that one's, not the photo's after it.
        points = [re.sub(r'<[^>]+>', ' ', found[0]) for found in re.finditer(r'<(ul|ol)>.*?</\1>', between, re.S) if '<img' not in found[0] and found[0].count('<li') > 1]
        if any(len(' '.join(text.split())) > 60 for text in points) or any('<img' not in table for table in re.findall(r'<table>.*?</table>', between, re.S)):
            wrong.add(slot)
    return wrong


def page_figures(view):
    """The pictures of a saved book page, in the page's order: [{caption, credit, file}].

    caption is the figure's own name ("Illustration 22.2: AIDAE-modellen", else the text under the picture, else
    what the picture shows); credit is the source line under it ("Kilde: …", "Foto: …"); file is the picture's
    file among the saved pages. A picture that could not be fetched from the book stands without a file and says
    so (missing), so the chat can tell the student instead of saying that the book has no such figure.
    """
    records = list((view or {}).get('images') or [])
    under, alts, last, heading, place = {}, {}, None, '', {}
    for event in _walk((view or {}).get('html')):
        if event[0] == 'h':
            heading = event[2]
        elif event[0] == 'figure':
            last = None  # The text under a figure is never an earlier picture's, also when its own could not be saved.
        elif event[0] == 'img':
            alts[event[1]] = event[2]
            place.setdefault(event[1], (heading, event[3]))
            last = None if is_math(event[2]) else event[1]
        elif event[0] == 'caption' and last is not None:
            under.setdefault(last, event[1])
            last = None
    figures, wrong = [], misnamed(view)
    for slot, record in enumerate(records):
        if (not record or not record.get('path')) and slot not in alts:
            continue
        record = dict(record or {}, **({'caption': ''} if slot in wrong else {}))
        lines = under.get(slot, [])
        credit = next((line for line in lines if _CREDIT.match(line)), '')
        said = next((line for line in lines if line != credit), '')
        caption = _clean(record.get('caption')) or said or _clean(record.get('alt')) or alts.get(slot)
        figure = dict(caption=caption, file=str(record['path'])) if record.get('path') else dict(caption=caption, missing='Billedet kunne ikke hentes fra bogen')
        if not caption:
            # The book gave it no name: it is called by where it stands, and carries the text right before it.
            under_heading, before = place.get(slot, ('', ''))
            figure['caption'] = 'Figur uden billedtekst' + (' under «' + under_heading + '»' if under_heading else ' ' + str(slot + 1))
            if before and before != under_heading:
                figure['stands_after'] = before
        if credit and credit != caption:
            figure['credit'] = credit
        shows = _clean(record.get('alt')) or alts.get(slot, '')
        if shows and shows != caption:
            figure['shows'] = shows
        figures.append(figure)
    return figures[:MAX_FIGURES]


_MODEL_HEADING = re.compile(r'(?i)(?:model(?:len|ler)?|matri(?:x|cen)|pyramiden?|canvas|cirklen|cirkel|hjulet|kurven?|tragten?|trappen?|kompas(?:set)?|faser|forces|kredsløb(?:et)?|livscyklus|trekanten?)\b')


def figure_headings(view):
    """{caption: heading} of the numbered figures the book gives no name ("Figur 12.11"), when the heading they stand
    first under names a model ("12.5 AIDA-modellen"): so the figure can be found by the name everybody uses."""
    if not re.search(r'(?i)>\s*(?:illustration|figur|figure|tabel|model|diagram|graf)\s+[\d.]+\s*[:.]?\s*<', str((view or {}).get('html') or '')):
        return {}
    found, used, heading = {}, set(), ''
    images = list((view or {}).get('images') or [])
    names = {str(figure.get('file')): figure['caption'] for figure in page_figures(view) if figure.get('file')}
    for event in _walk((view or {}).get('html')):
        if event[0] == 'h':
            heading = '' if _LABEL.match(event[2]) else re.sub(r'^\s*\d+(?:\.\d+)*\.?\s*', '', event[2])
        elif event[0] == 'img' and heading and heading not in used:
            record = images[event[1]] if event[1] < len(images) else None
            caption = names.get(str((record or {}).get('path') or ''), '')
            if re.fullmatch(_LABEL.pattern + r'[\d.]*\s*[:.]?\s*', caption) and _MODEL_HEADING.search(heading) and not re.match(r'(?i)(?:øvelse|opgave|eksempel|interaktiv)', heading):
                used.add(heading)
                found[caption] = heading
    return found


def page_files(view):
    """The files a saved book page offers for download (its Word templates): [{name, url}]."""
    from lectio_core.books.book_models import page_templates
    try:
        return [dict(name=row['name'], url=row['url']) for row in page_templates((view or {}).get('html'))][:8]
    except Exception:
        return []


def page_outline(view):
    """A saved book page's setup as lines in reading order: its headings by level ("## AIDAE-modellen"), and
    where its figures, tables and template files stand among them."""
    figures = {figure['file']: figure for figure in page_figures(view) if figure.get('file')}
    records = list((view or {}).get('images') or [])
    files = {row['url']: row['name'] for row in page_files(view)}
    lines, seen = [], set()
    for event in _walk((view or {}).get('html')):
        if event[0] == 'h':
            line = '#' * event[1] + ' ' + event[2]
            if lines and lines[-1] == line:
                continue
        elif event[0] == 'img':
            record = records[event[1]] if event[1] < len(records) else None
            figure = figures.get(str((record or {}).get('path') or ''))
            if not figure or figure['file'] in seen:
                continue
            seen.add(figure['file'])
            line = '[figur] ' + figure['caption'] + (' · ' + figure['credit'] if figure.get('credit') else '')
        elif event[0] == 'table':
            line = '[tabel] ' + str(event[1]) + ' rækker × ' + str(event[2]) + ' kolonner' + (': ' + ' | '.join(event[3]) if event[3] else '')
        elif event[0] == 'link' and event[1] in files:
            line = '[skabelon til download] ' + files.pop(event[1])
        else:
            continue
        lines.append(line[:240])
    return lines[:MAX_OUTLINE]


def book_page(view):
    """What a book source carries of its page beside the text: dict(structure, figures, files), empty parts left out."""
    if not view:
        return {}
    headings = figure_headings(view)
    figures = [dict(figure, under=headings[figure['caption']]) if figure['caption'] in headings else figure for figure in page_figures(view)]
    page = dict(structure=page_outline(view), figures=figures, files=page_files(view))
    # A page of text only under one heading has no setup worth the room.
    if len(page['structure']) < 2:
        page['structure'] = []
    return {key: value for key, value in page.items() if value}


def with_book_pages(sources, page):
    """Every book source gets its page's figures, files and setup. page(url) gives book_page() of the saved page, or
    nothing when the page is not saved. Returns how many sources got something."""
    given = 0
    for source in sources or []:
        url = str(source.get('url') or '')
        if not url or source.get('error') or 'figures' in source or 'structure' in source or 'files' in source:
            continue
        try:
            found = page(url) or {}
        except Exception:
            found = {}
        if found:
            source.update(found)
            given += 1
    return given


def figures_to_see(sources, wish, attached=(), limit=MAX_SEEN, room=MAX_PICTURES):
    """The book figures the model gets to look at in this answer: [{title, file}], the ones the student names first.

    The lesson's own pictures are attached already (attached holds their file names). Of the rest, a figure the
    message names by number or by its caption comes first, then the book's models and diagrams ("Illustration
    11.3 …"); a photo is only listed, never attached, unless it is named. Never more than there is room for.
    """
    said = normalized(wish)
    numbers = set(_NUMBER.findall(str(wish or '')))
    have = {str(name) for name in attached}
    rows = []
    for source in sources or []:
        for order, figure in enumerate(source.get('figures') or []):
            name = str(figure.get('file') or '')
            if not name or name in have:
                continue
            caption = str(figure.get('caption') or '')
            number = _NUMBER.search(caption)
            label = normalized(re.sub(r'^[^:]{0,24}:\s*', '', caption))
            named = bool(number and number[1] in numbers) or (len(label) >= 6 and label in said)
            model = bool(_MODEL_CAPTION.match(caption))
            if not named and not model:
                continue
            have.add(name)
            rows.append((not named, len(rows), dict(title=caption + ' i ' + str(source.get('title') or 'bogen'), file=name)))
    rows.sort(key=lambda row: row[:2])
    return [row[2] for row in rows][:max(0, min(limit, room - len(list(attached))))]


def handed_files(sources, limit=MAX_HANDED):
    """The picture files the editing agent is handed, by file name, in the sources' order: the named book models
    first, then the other pictures."""
    names = []
    for models in (True, False):
        for source in sources or []:
            for figure in source.get('figures') or []:
                name = str(figure.get('file') or '')
                if name and name not in names and bool(_MODEL_CAPTION.match(str(figure.get('caption') or ''))) == models:
                    names.append(name)
    return names[:limit]
