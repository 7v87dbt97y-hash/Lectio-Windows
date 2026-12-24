"""The answers' own look in the subject's books.

A task is answered with the book pages the lesson points at. Often the task itself leans on the book without the
teacher linking it: "brug begrebsapparatet fra kapitel 27", "Opgave 27.6" (which belongs to section 27.2), or a
question whose concept stands in another chapter of the same book. This gives the answer what the module chat
already has: the sections the task names are read before the answer is written, the model sees the book's table of
contents and may ask once for more sections (from any chapter), and the book's own terms and conditions come first.

Only reads, only from the subject's shelf (the student's iBog folder for the subject and the books the lesson
links to). A section that cannot be read is said, never guessed.
"""
import re

from lectio_core.books.chat_books import book_root
from lectio_core.books.ibog_connection import exercise_range_holds, normalized, requested_sections

MAX_NAMED = 6            # sections read because the task names them (a whole chapter is often five)
MAX_NEAR = 3             # sections of an exercise's chapter chosen by their titles
MAX_ASKED = 4            # sections the model may ask for, once
MAX_SECTION_TEXT = 18000
MAX_OUTLINE_BOOKS = 3
MAX_OUTLINE_LINES = 260  # per book
NOTICE = 'Slået op i bogen til opgaven'
CHECKED_SUBJECTS = ('virksomhedsøkonomi', 'afsætning')

_NUMBERED = re.compile(r'^\s*(\d+(?:\.\d+)*)\.?\s+\S')
_NOT_THEORY = re.compile(r'(?i)^\s*(?:(?:interaktiv\s+)?(?:pbl[- ]?)?opgaver?\b|cases?\b|øvelser?\b|exercises?\b|tasks?\b|ud af boksen\b|oversigt over\b|'
                         r'(?:word|excel|pdf|powerpoint)[- ]?(?:fil|ark|skabelon)\b|facit\b|løsning\w*\b|quiz\w*\b|test\b|video\w*\b)')
_FIGURE = re.compile(r'(?i)\b(?:figur|fig\.|illustration|ill\.|tabel|model)\s*(\d+)\.\d+')
_TASK_NUMBER = re.compile(r'(?i)^\s*(?:pbl[- ]?opgave|opgave|opg\.?|case|øvelse)\s+(\d+\.\d+)')
_WORD = re.compile(r'[a-zæøåéíóúñü]{4,}', re.I)


def _number(title):
    match = _NUMBERED.match(str(title or ''))
    return match[1] if match else ''


def is_theory(title):
    """A page of the book's own text ("27.3 Design af produktionsfunktionen"), not an exercise, a file or a quiz."""
    title = ' '.join(str(title or '').split())
    return bool(title) and not _NOT_THEORY.match(title)


def book_shelf(books, subject, links=()):
    """The subject's books with every indexed page title: [{title, url, linked, pages: [{title, url}]}].

    The student's iBog folder for the subject decides the shelf where there is one; the books the lesson links to
    are always on it and come first. Unlike the chat's shelf no page is cut off: section 27.3 must be findable.
    """
    want = normalized(subject)
    linked = []
    for link in links or ():
        root = book_root(link.get('url'))
        if root and root not in linked:
            linked.append(root)
    own = [book for book in books or () if book.get('url') and (normalized(book.get('subject', '')) == want and want or book_root(book['url']) in linked)]
    kept = {book_root(book['url']) for book in own if book.get('folder')}
    shelf = {}
    for book in sorted(own, key=lambda b: not b.get('folder')):
        root = book_root(book['url'])
        if kept and root not in kept and root not in linked:
            continue
        entry = shelf.setdefault(root, dict(title=str(book.get('title') or ''), url=book['url'], pages=[]))
        entry['title'] = entry['title'] or str(book.get('title') or '')
        known = {page['url'] for page in entry['pages']}
        for page in book.get('entries') or ():
            title = ' '.join(str(page.get('title') or '').split())
            if title and page.get('url') and page['url'] not in known:
                entry['pages'].append(dict(title=title, url=page['url']))
                known.add(page['url'])
    order = sorted(shelf.values(), key=lambda b: (book_root(b['url']) not in linked, linked.index(book_root(b['url'])) if book_root(b['url']) in linked else 0, b['title']))
    for book in order:
        book['linked'] = book_root(book['url']) in linked
    return order


def _tasks(sources):
    return [s for s in sources or () if s.get('source_kind') in ('opgave', 'case') and not s.get('error') and s.get('task_kind') != 'summary']


def _stems(text):
    return {word.casefold()[:7] for word in _WORD.findall(str(text or ''))}


def _book_for(task, shelf):
    root = book_root(task.get('url'))
    own = next((book for book in shelf if book_root(book['url']) == root), None) if root else None
    if own:
        return own
    title = normalized(task.get('book_title') or '')
    named = next((book for book in shelf if title and normalized(book['title']) == title), None)
    return named or next((book for book in shelf if book.get('linked')), None) or (shelf[0] if len(shelf) == 1 else None)


def _sections_of(book, chapter):
    """The theory pages right under a chapter number: 27 gives 27.1 … 27.5, in the book's order."""
    return [page for page in book['pages'] if is_theory(page['title']) and re.fullmatch(re.escape(chapter) + r'\.\d+', _number(page['title']))]


def _page(book, number):
    return next((page for page in book['pages'] if is_theory(page['title']) and _number(page['title']) == number), None)


def named_sections(sources, shelf, limit=MAX_NAMED):
    """The book pages the tasks themselves lean on, as [{title, url, book, why}], pages already among the sources left out.

    - a chapter or section the task's text names ("kapitel 27", "afsnit 27.3", "figur 17.3" gives chapter 17),
    - the section a numbered exercise belongs to ("Opgave 27.6" stands under "Opgaver til 27.2 (Opg. 27.3 - 27.8)"),
      else its chapter.
    A whole chapter is read as its sections; with more sections than there is room for, those whose titles share
    most words with the task come first. The order is the book's own.
    """
    read = {s.get('url') for s in sources or () if s.get('url') and str(s.get('text') or '').strip()}
    # The chapters the lesson already has theory from (its own readings).
    have = {_number(s.get('title')).split('.')[0] for s in sources or () if s.get('source_kind') not in ('opgave', 'case')
            and _number(s.get('title')) and is_theory(s.get('title')) and str(s.get('text') or '').strip()}
    wanted, order, titles = {}, [], set()

    def add(book, page, why, weight):
        if page['url'] in read or (page['url'] not in wanted and (book['url'], page['title']) in titles):
            return
        titles.add((book['url'], page['title']))
        row = wanted.get(page['url'])
        if row is None:
            wanted[page['url']] = dict(title=page['title'], url=page['url'], book=book['title'], why=why, weight=weight,
                                       place=next(i for i, p in enumerate(book['pages']) if p['url'] == page['url']))
            order.append(page['url'])
        else:
            row['weight'] = max(row['weight'], weight)

    for task in _tasks(sources):
        book = _book_for(task, shelf)
        if not book:
            continue
        text = str(task.get('title') or '') + '\n' + str(task.get('text') or '')
        words = _stems(text)
        try:
            refs = [number for kind, number in requested_sections(text) if kind == 'chapter']
        except ValueError:
            refs = []
        refs += [chapter for chapter in _FIGURE.findall(text) if chapter not in refs]
        own = _TASK_NUMBER.match(str(task.get('title') or ''))
        on_book_page = book_root(task.get('url')) == book_root(book['url']) or bool(task.get('book_title'))
        if own and on_book_page:
            number = own[1]
            chapter = number.split('.')[0]
            holder = next((page for page in book['pages'] if exercise_range_holds(page['title'], number)), None)
            section = re.search(r'(?i)\btil\s+(\d+\.\d+)(?!\s*[-–]\s*\d+\.\d+\s*\()', holder['title']) if holder else None
            if section and _page(book, section[1]):
                if section[1] not in refs:
                    refs.append(section[1])
            elif chapter not in refs and not any(ref.startswith(chapter + '.') for ref in refs) and chapter not in have:
                # The book does not say which section the exercise belongs to: the sections of its chapter whose
                # titles share words with the exercise, at most three. With the chapter's theory already among the
                # lesson's readings nothing is added (the model may still ask for a section).
                near = sorted(((len(words & _stems(re.sub(r'^[\d. ]+', '', page['title']))), page) for page in _sections_of(book, chapter)), key=lambda row: -row[0])
                for shared, page in [row for row in near if row[0]][:MAX_NEAR]:
                    add(book, page, 'Opgaven hører til kapitel ' + chapter, 5 + shared)
        for number in refs:
            page = _page(book, number)
            sections = _sections_of(book, number) if '.' not in number else []
            if sections:
                for section in sections:
                    add(book, section, 'Opgaven bygger på kapitel ' + number, 10 + len(words & _stems(section['title'])))
            elif page:
                add(book, page, 'Opgaven bygger på ' + ('afsnit ' if '.' in number else 'kapitel ') + number, 30)
    rows = sorted((wanted[url] for url in order), key=lambda row: -row['weight'])[:limit]
    rows.sort(key=lambda row: row['place'])
    return [{k: row[k] for k in ('title', 'url', 'book', 'why')} for row in rows]


def book_sources(sections, sources):
    """Read sections added as theory sources after the lesson's own (the same page only once)."""
    known = {s.get('url') for s in sources if s.get('url')}
    taken = {str(s.get('id') or '') for s in sources}
    added = []
    count = len(sources)
    for section in sections:
        url = section.get('url', '')
        if not url or url in known:
            continue
        known.add(url)
        count += 1
        while 'K' + str(count) in taken:
            count += 1
        taken.add('K' + str(count))
        text = str(section.get('text') or '')
        cut = len(text) > MAX_SECTION_TEXT
        notice = NOTICE + (' · ' + section['why'] if section.get('why') else '') + (' · teksten er afkortet' if cut else '')
        added.append(dict(id='K' + str(count), title=section.get('title') or 'Bogafsnit', book_title=section.get('book', ''),
                          text=text[:MAX_SECTION_TEXT], url=url, file='', pages='', notice=notice, source_kind='teori', section='',
                          error=section.get('error', ''), book_lookup=True))
    return sources + added


def shelve(shelf, sections):
    """Pages found while reading (27.3.1 under 27.3) put on this answer's shelf, so its table of contents shows them."""
    for section in sections:
        for book in shelf:
            if section.get('title') and book_root(book['url']) == book_root(section.get('url')) and all(page['url'] != section['url'] for page in book['pages']):
                book['pages'].append(dict(title=section['title'], url=section['url']))


def read_gaps(sections):
    """One line per named section that could not be read."""
    return ['«' + str(s.get('title') or 'Bogafsnittet') + '»' + (' i ' + s['book'] if s.get('book') else '') + ' kunne ikke læses i bogen: '
            + str(s.get('error') or 'siden var tom') for s in sections if s.get('error') or not str(s.get('text') or '').strip()]


def shelf_outline(shelf, sources=()):
    """What the model sees of the shelf: each book's theory pages by title. The tasks' own book comes first."""
    roots = [book_root(book['url']) for book in (_book_for(task, shelf) for task in _tasks(sources)) if book]
    books = sorted(shelf, key=lambda b: (book_root(b['url']) not in roots, not b.get('linked')))[:MAX_OUTLINE_BOOKS]
    read = {s.get('url') for s in sources or () if s.get('url') and str(s.get('text') or '').strip()}
    outline = []
    for book in books:
        theory = [page for page in book['pages'] if is_theory(page['title'])]
        numbered = [page for page in theory if _number(page['title'])]
        if len(numbered) >= 10:
            # A numbered book is shown by its numbers, in the book's order; loose headings inside pages are left out.
            theory = sorted(numbered, key=lambda page: [int(part) for part in _number(page['title']).split('.')])
        pages = [page['title'] + (' (læst: står i sources)' if page['url'] in read else '') for page in theory]
        if pages:
            outline.append(dict(book=book['title'], sections=pages[:MAX_OUTLINE_LINES]))
    return outline


def asked_sections(names, shelf, read=(), limit=MAX_ASKED):
    """The pages the model asks to read, as [{title, url, book, why}]: only theory titles that stand on the shelf.

    A title is matched whole, with or without its number and with or without the book's title in front
    ("Virksomhedsøkonomi: 27.4 Produktionsstyringssystemer"); a bare number ("27.4") is that section.
    Pages already read are left out. A subsection the shelf does not know ("27.3.1 Produktionsformer") gives the section
    it stands under, with its number in only: the reader's contents show it there.
    """
    done = set(read)
    found = []
    under = {}
    for name in list(names or ())[:12]:
        text = normalized(name)
        if not text:
            continue
        hits = []
        for book in shelf:
            title = normalized(book['title'])
            rest = text[len(title):].strip() if title and text.startswith(title + ' ') else ''
            for page in book['pages']:
                if not is_theory(page['title']):
                    continue
                whole = normalized(page['title'])
                label = normalized(re.sub(r'^\s*\d+(?:\.\d+)*\.?\s*', '', page['title']))
                number = _number(page['title'])
                bare = str(name).strip().rstrip('.')
                if text == whole or rest == whole or (len(label) >= 5 and label in (text, rest)) or (number and bare == number):
                    hits.append((bool(rest), book, page))
        deep = re.search(r'(?<![\d.])(\d+(?:\.\d+)+)\.(\d+)(?![\d.]*\d)', str(name)) if not hits else None
        if deep:
            parents = [(book, page) for book in shelf if (page := _page(book, deep[1]))]
            parents = [row for row in parents if row[0].get('linked')] or parents[:1]
            for book, page in parents[:1]:
                row = under.get(page['url']) or next((r for r in found if r['url'] == page['url']), None)
                if row is None:
                    row = dict(title=page['title'], url=page['url'], book=book['title'], why='Slået op, fordi svaret havde brug for afsnittet')
                    found.append(row)
                under[page['url']] = row
                row.setdefault('only', []).append(deep[1] + '.' + deep[2])
            continue
        if any(named for named, _, _ in hits):
            hits = [hit for hit in hits if hit[0]]
        if len({book['url'] for _, book, _ in hits}) > 1:
            hits = [hit for hit in hits if hit[1].get('linked')] or hits[:1]
        for _, book, page in hits:
            if page['url'] not in done:
                done.add(page['url'])
                found.append(dict(title=page['title'], url=page['url'], book=book['title'], why='Slået op, fordi svaret havde brug for afsnittet'))
    return found[:limit]


def lookup_instructions(context):
    """The prompt's rules for the book: how its text is used, and how more of it is asked for."""
    looked = [s for s in context.get('sources', []) if s.get('book_lookup') and not s.get('error')]
    outline = context.get('book_library')
    lines = []
    if looked or outline or any(s.get('source_kind') == 'teori' and s.get('book_title') for s in context.get('sources', [])):
        lines.append(
            'BOGEN SOM GRUNDLAG: Fagets bog er grundlaget for teori og metode. Brug bogens egne begreber og betegnelser præcis som de står i de læste '
            'bogafsnit i sources (hedder det «produktlayout» i bogen, hedder det sådan i svaret), også når du kender et andet ord for det samme. '
            'Følg bogens betingelser: en model har de led, bogen giver den, og de står i bogens rækkefølge; en beregning stilles op som i bogens '
            'eksempel med bogens formler og mellemregninger; en definition gengives med bogens indhold. Står noget i bogen anderledes, end du husker det, '
            'gælder bogen. Bogen leverer teori og metode; oplysninger om virksomheder, tal og begivenheder kommer fra opgaven og dens materiale. '
            'Skriv ikke, hvad der står i et bogafsnit, du ikke har fået: det, du ikke har læst, må du ikke tillægge bogen.')
    if looked:
        lines.append('Disse bogafsnit er slået op til opgaven og står i sources: ' + '; '.join('«' + str(s.get('title')) + '» (' + str(s.get('id')) + ')' for s in looked)
                     + '. De er grundlag, ikke lektie: de skal ikke refereres, kun bruges.')
    if outline and not context.get('book_lookup'):
        from lectio_core.books.selected_models import RULE
        lines.append(RULE)
        lines.append(
            'OPSLAG I BOGEN: book_library viser bogens afsnit. Mangler du et begreb, en model, en formel eller en fremgangsmåde for at kunne besvare '
            'opgaven fagligt korrekt, og står den ikke i sources, så skriv afsnittenes titler præcis som i book_library i read_sections (højst fire, '
            'gerne fra andre kapitler end opgavens eget). Appen læser dem og spørger dig igen, én gang. Bed kun om afsnit, du reelt mangler: '
            'er teorien i sources nok, er read_sections en tom liste. Besvar under alle omstændigheder opgaven fuldt ud i dette svar.')
    elif context.get('book_lookup'):
        lines.append('OPSLAG I BOGEN: ' + str(context['book_lookup']) + ' Opslaget er brugt: read_sections er en tom liste.')
    else:
        lines.append('read_sections er en tom liste.')
    if context.get('book_term_check'):
        lines.append(str(context['book_term_check']))
    if context.get('selected_model_check'):
        lines.append(str(context['selected_model_check']))
    return '\n\n' + '\n\n'.join(lines)


# --- The check afterwards ---------------------------------------------------------------------------------------

def _answer_text(result):
    parts = [str(result.get('answer') or '')]
    for entry in result.get('word_answers') or ():
        if isinstance(entry, dict):
            parts.append(str(entry.get('answer') or ''))

    def walk(value):
        if isinstance(value, str):
            parts.append(value)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
    walk(result.get('presentations') or [])
    walk(result.get('excel_workbooks') or [])
    return '\n'.join(parts)


def _base(word):
    """A word without its Danish ending: "funktionslayoutet" and "funktionslayout" are one term, "produktion" is not "produktlayout"."""
    word = word.casefold()
    for ending in ('ernes', 'erne', 'enes', 'ene', 'ens', 'ets', 'ers', 'en', 'et', 'er', 'es', 'e', 's'):
        if word.endswith(ending) and len(word) - len(ending) >= 4:
            return word[:-len(ending)]
    return word


def _bases(text):
    return {_base(word) for word in _WORD.findall(str(text or ''))}


def _holds(text_bases, term):
    return all(_base(word) in text_bases for word in _WORD.findall(term))


def missing_book_terms(subject, context, result, headings, limit=8):
    """The book's terms the task asks for that the answer never uses: [term].

    headings maps a read book page's address to its setup lines ("## Produktlayout"). A term counts when the task's
    own text uses it and it is a heading in a read section of the book (so it is the book's name for the thing).
    Only for the subjects where the book's terms decide the mark (CHECKED_SUBJECTS), and never for a task where the
    student chooses what to cover.
    """
    if normalized(subject) not in CHECKED_SUBJECTS:
        return []
    from lectio_core.tasks.problem_based_tasks import is_problem_based
    tasks = [task for task in _tasks(context.get('sources')) if not is_problem_based(task)]
    if not tasks:
        return []
    asked = _bases('\n'.join(str(t.get('text') or '') for t in tasks))
    said = _bases(_answer_text(result))
    terms = []
    for source in context.get('sources', []):
        if source.get('source_kind') != 'teori' or source.get('error') or not source.get('book_title'):
            continue
        for line in headings.get(source.get('url')) or ():
            heading = re.sub(r'^#+\s*(?:\d+(?:\.\d+)*\.?\s*)?', '', str(line)) if str(line).startswith('#') else ''
            words = _WORD.findall(heading)
            if not heading or not 1 <= len(words) <= 3 or len(heading) > 45:
                continue
            if _holds(asked, heading) and not _holds(said, heading) and heading not in terms:
                terms.append(heading)
    return terms[:limit]


def term_instruction(terms):
    return ('Bogens begreber mangler i svaret: opgaven spørger til ' + ', '.join('«' + term + '»' for term in terms)
            + ', som er bogens egne betegnelser i de læste afsnit, men svaret bruger dem ikke. Ret svaret, så de steder, der handler om det, '
              'bruger bogens betegnelse og bogens indhold. Ændr ikke andet.')
