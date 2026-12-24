"""A lesson that only points back at earlier work ("Arbejde med kildesæt") is linked to it.

The teacher hands out a source set, worksheet or project in one lesson and later writes only
"Arbejde med kildesæt", "Kildesæt" or "Projekt fortsat". The latest earlier lesson of the same
class (within three weeks) whose documents carry the named words is the work meant. Nothing is
guessed: the lesson must have no material of its own, and every named word must be in one
document title of that earlier lesson.
"""
import re
import unicodedata
from datetime import date

WINDOW_DAYS = 21
# A bare line ("Kildesæt") only refers back when it names a kind of handed-out material.
_MATERIAL = re.compile(r'(?i)\b(?:kildesæt\w*|kilder|kilde\w*|arbejdsark\w*|opgaveark\w*|arbejdsspørgsmål\w*|cases?|projekt\w*|synopsis\w*|rapport\w*|bilag\w*|tekst(?:en|er|erne)?|novelle\w*|artikel\w*|opgave(?:n|r|rne)?)\b')
_PATTERNS = (
    re.compile(r'(?i)^(?:vi\s+)?(?:arbejde[rt]?|arbejd)\s+(?:videre\s+)?(?:med|på)\s+(?:(?:jeres|vores|det|den|de|dit|din|sidste\s+gangs)\s+)?(?P<x>.+?)$'),
    re.compile(r'(?i)^(?:fortsat|fortsætter|fortsættelse\s+af|videre\s+med|færdiggørelse\s+af)\s+(?:(?:jeres|vores|det|den|de)\s+)?(?P<x>.+?)$'),
    re.compile(r'(?i)^(?P<x>.+?)\s*(?:\(fortsat\)|[-–:]\s*fortsat|fortsat|fortsættes|forts\.)$'),
)
# "Lav grammatikopgaven fra sidste gang (kongruens) færdig": explicitly the work from an earlier lesson.
_PREVIOUS = re.compile(r'(?i)\bfra\s+(?:sidst(?:e)?(?:\s+(?:gang|modul|time|uge))?|forrige\s+(?:gang|modul|time))\b')
_FINISH = re.compile(r'(?i)\b(?:lav\w*|færdig\w*|løs\w*|gør\w*|besvar\w*|afslut\w*|finish|complete)\b')
_STOP = {'med', 'og', 'til', 'fra', 'det', 'den', 'de', 'om', 'af', 'på', 'i', 'jeres', 'vores', 'sidst', 'sidste', 'gang', 'videre', 'færdig', 'tage', 'time', 'modul', 'forrige', 'denne', 'gennemgår', 'svarene', 'lave'}
_COURSE = re.compile(r'\b\d+[A-ZÆØÅa-zæøå]*\s+[A-ZÆØÅa-zæøå]+\s*[•]')


def _plain(value):
    value = unicodedata.normalize('NFC', str(value or '')).casefold()
    return re.findall(r'[a-zæøåéü0-9]+', value)


def referenced_phrase(item):
    """The teacher's words for the earlier work, or '' when the lesson names none."""
    for key in ('note', 'homework_text', 'other_text'):
        for raw in str(item.get(key) or '').splitlines():
            line = ' '.join(raw.split()).strip(' .!•-')
            if not 4 <= len(line) <= 80:
                continue
            for pattern in _PATTERNS:
                match = pattern.match(line)
                if match and match['x'].strip(' .'):
                    return match['x'].strip(' .')
            if len(line.split()) <= 4 and _MATERIAL.fullmatch(line):
                return line
    return ''


def previous_lesson_words(item):
    """(words, finish) when a line names work "fra sidste gang"; ([], False) otherwise."""
    for key in ('note', 'homework_text', 'other_text'):
        for raw in str(item.get(key) or '').splitlines():
            line = ' '.join(raw.split())
            if not _PREVIOUS.search(line):
                continue
            rest = _PREVIOUS.sub(' ', line)
            words = [w for w in _plain(rest) if len(w) >= 4 and w not in _STOP and not _FINISH.fullmatch(w)]
            if words:
                return words, bool(_FINISH.search(line))
    return [], False


def _fits(words, title):
    """Every named word is in the title: "kildesæt" fits "kildesættet" and "Den amerikanske revolution kildesæt.pdf"."""
    title_words = _plain(title)
    def one(word):
        stem = word[:6] if len(word) >= 6 else word
        return any(t == word or (len(word) >= 6 and t.startswith(stem)) for t in title_words)
    return bool(words) and all(one(word) for word in words)


def _has_own_material(item):
    return any(str(link.get('text') or '').strip() and not link.get('error') and not link.get('generated_book_source')
               for link in item.get('links', []))


def earlier_reference(item, modules):
    """{'phrase', 'module': {title, url, module_date}, 'links': [...]} for the earlier lesson meant, or None."""
    phrase = referenced_phrase(item)
    previous, finish = previous_lesson_words(item)
    course = _COURSE.search(str(item.get('title', '')))
    try:
        anchor = date.fromisoformat(str(item.get('module_date') or ''))
    except ValueError:
        return None
    if not course:
        return None
    if not (phrase or previous) or _has_own_material(item):
        return quoted_earlier_document(item, modules, course[0], anchor)
    words = previous or [w for w in _plain(phrase) if len(w) >= 4 and w not in _STOP]
    if not words:
        return None
    found = []
    for module in modules:
        if course[0] not in str(module.get('title', '')) or module.get('url') == item.get('url'):
            continue
        try:
            day = date.fromisoformat(str(module.get('module_date') or ''))
        except ValueError:
            continue
        if not 0 < (anchor - day).days <= WINDOW_DAYS:
            continue
        documents = [link for link in module.get('links', []) if not link.get('error') and not link.get('generated_book_source')
                     and str(link.get('text') or '').strip()]
        if previous:
            # "fra sidste gang" names the lesson; one named word in its text or files is enough.
            said = ' '.join(str(module.get(k) or '') for k in ('title', 'note', 'homework_text', 'other_text'))
            named = any(_fits([w], said) or any(_fits([w], l.get('title', '')) for l in documents) for w in words)
            matched = documents if named else []
            if matched:found.append((day, str(module.get('title', '')), module, matched))
            continue
        matched = [link for link in documents if _fits(words, link.get('title', ''))]
        if matched:
            # The named material first, then the rest of that lesson's documents (a guide, a method sheet).
            rest = [link for link in documents if link not in matched]
            found.append((day, str(module.get('title', '')), module, matched + rest))
    if not found:
        return None
    day, _, module, links = max(found, key=lambda row: (row[0], row[1]))
    if previous:
        phrase = ' '.join(previous)
    return dict(phrase=phrase, finish=bool(previous and finish), module=dict(title=module.get('title', ''), url=module.get('url', ''), module_date=day.isoformat()),
                links=links)


def quoted_earlier_document(item, modules, course, anchor):
    """A text the teacher quotes by name ("kommentaren fra Politiken »Nej, lad hjernen tale«") that this
    lesson does not attach: the class's own earlier document named after it, within three weeks."""
    own = ' '.join(str(link.get('title', '')) for link in item.get('links', []))
    instruction = '\n'.join(str(item.get(k) or '') for k in ('note', 'homework_text', 'other_text'))
    quotes = [q for q in re.findall(r'["“”«»]([^"“”«»\n]{4,80})["“”«»]', instruction)
              if len([w for w in _plain(q) if len(w) >= 4]) >= 2 and not _fits([w for w in _plain(q) if len(w) >= 4], own)]
    found = []
    for quote in quotes:
        words = [w for w in _plain(quote) if len(w) >= 4 and w not in _STOP]
        for module in modules:
            if course not in str(module.get('title', '')) or module.get('url') == item.get('url'):
                continue
            try:
                day = date.fromisoformat(str(module.get('module_date') or ''))
            except ValueError:
                continue
            if not 0 < (anchor - day).days <= WINDOW_DAYS:
                continue
            matched = [link for link in module.get('links', []) if not link.get('error') and not link.get('generated_book_source')
                       and str(link.get('text') or '').strip() and _fits(words, re.sub(r'[_]+', ' ', str(link.get('title', ''))))]
            if matched:
                found.append((day, quote, module, matched))
    if not found:
        return None
    day, quote, module, links = max(found, key=lambda row: row[0])
    return dict(phrase=quote, finish=False, module=dict(title=module.get('title', ''), url=module.get('url', ''), module_date=day.isoformat()), links=links)


# "Så læser vi kapitel 3" with no book: the class's own earlier lessons say which book's chapter 3.
# A novel or a textbook is read over many weeks, so the window is longer than for handed-out work.
BOOK_WINDOW_DAYS = 70
_BOOK_REFERENCE = re.compile(r'^(chapter|exercise)\s+(\d+(?:\.\d+)*)$')
_WEEKDAY_DATE = re.compile(r'^\s*([a-zæøå]{2})\s+(\d{1,2})/(\d{1,2})\b', re.I)


def _lesson_day(item, today=None):
    """The lesson's date: its saved module_date, or "ma 9/11" in its title in the school year around today."""
    try:
        return date.fromisoformat(str(item.get('module_date') or ''))
    except ValueError:
        pass
    match = _WEEKDAY_DATE.match(str(item.get('title') or ''))
    if not match:
        return None
    today = today or date.today()
    days = []
    for year in (today.year - 1, today.year, today.year + 1):
        try:
            days.append(date(year, int(match[3]), int(match[2])))
        except ValueError:
            continue
    return min(days, key=lambda day: abs((day - today).days)) if days else None


def lesson_label(module):
    """"fr 6/11" for the earlier lesson, as Lectio names it."""
    match = _WEEKDAY_DATE.match(str(module.get('title') or ''))
    if match:
        return f'{match[1].lower()} {int(match[2])}/{int(match[3])}'
    day = str(module.get('module_date') or '')
    return f'{int(day[8:10])}/{int(day[5:7])}' if len(day) >= 10 and day[4] == '-' else 'et tidligere modul'


def book_reference_origin(reference, class_book=False):
    """"Fra modulet fr 6/11: Animal Farm, kapitel 3": where a bare chapter number was found.

    class_book: the earlier lesson named only the book the class reads in, and the chapter was found in it."""
    word = 'kapitel' if reference['kind'] == 'chapter' else 'opgave'
    book = reference.get('book_title') or 'bogen'
    if class_book:
        return f'Holdets bog fra modulet {lesson_label(reference["module"])}: {book}, {word} {reference["number"]}'
    return f'Fra modulet {lesson_label(reference["module"])}: {book}, {word} {reference["number"]}'


def earlier_book_references(item, modules, today=None):
    """Book chapters and exercises this class used in its earlier lessons, newest lesson first.

    Each is {'kind', 'number', 'url', 'title', 'book_id', 'book_title', 'module': {title, url, module_date}}.
    Only the saved lessons are read: nothing is fetched from Lectio or the publishers.
    """
    course = _COURSE.search(str(item.get('title', '')))
    anchor = _lesson_day(item, today)
    if not course or not anchor:
        return []
    found = []
    for module in modules:
        if course[0] not in str(module.get('title', '')) or module.get('url') == item.get('url') or module.get('error'):
            continue
        day = _lesson_day(module, today)
        if not day or not 0 < (anchor - day).days <= BOOK_WINDOW_DAYS:
            continue
        for link in module.get('links', []):
            match = _BOOK_REFERENCE.match(str(link.get('matched_book_reference') or '').strip())
            if not match or link.get('error') or link.get('generated_book_source') or not link.get('url'):
                continue
            found.append((day, str(module.get('title', '')), dict(
                kind=match[1], number=match[2], url=str(link['url']), title=str(link.get('title') or ''),
                book_id=str(link.get('book_id') or ''), book_title=str(link.get('book_title') or ''),
                module=dict(title=str(module.get('title', '')), url=str(module.get('url', '')), module_date=day.isoformat()))))
    found.sort(key=lambda row: (row[0], row[1]), reverse=True)
    result, seen = [], set()
    for _, _, reference in found:
        key = (reference['kind'], reference['number'], reference['url'].split('#', 1)[0])
        if key not in seen:
            seen.add(key)
            result.append(reference)
    return result
