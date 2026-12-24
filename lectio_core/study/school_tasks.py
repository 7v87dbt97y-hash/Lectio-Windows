"""The book's own tasks, taken as they stand on its pages: heading, text, tables and pictures.

A book sets a task under a heading of its own ("Opgave 23.1: Nilens Jord", "Arbejdsspørgsmål 2.4", "Exercise: Poems") or
under a bold line ("Arbejdsspørgsmål:"). page_tasks finds them in a saved page's markup, cut_task gives the markup of one
so that it can be shown like the rest of the book, and listed_tasks reads the links of a chapter's list of tasks.
Some books fold their tasks: the saved markup then has the task without its name, which with_names puts back.
"""
import re
from html import escape, unescape

_WORD = (r'(?:\w*opgaver?|øvelser?|(?:arbejds|refleksions|diskussions|analyse|forståelses)?spørgsmål|exercises?|questions?|tasks?|assignments?|ejercicios?|actividad(?:es)?|tareas?|preguntas'
         r'|case)')
# "3.3 Comprehension questions", "4.3 Write a Summary": a section of its own that is a task. "¡Vamos a trabajar!": a Spanish book's.
_ALSO = r'\d{1,2}(?:\.\d{1,2})+\s+(?:(?:comprehension|discussion|reading)\s+questions?|pre-reading|write|evaluate|analy[sz]e|make|discuss|compare|describe|create)|¡?vamos\s+a\s+(?:trabajar|escribir)'
_NAME = re.compile(r'(?i)^(?:'+_WORD+'|'+_ALSO+r')\b')
# Done in the book itself, or no task to hand in: quizzes, answer keys, lists of tasks and exam rules.
_NOT_HERE = re.compile(r'(?i)^(?:interaktiv|tjekopgave|quiz|testopgaver\b|test\b)|facit|^spørgsmål og svar|opgaveformulering|opgavebesvarelse|opgavetype')
_HEADING = re.compile(r'(?is)<(h[1-6])\b[^>]*>(.*?)</\1>|<p\b[^>]*>\s*((?:<(?:strong|b|span|em)\b[^>]*>\s*)+[^<]{3,90}(?:</(?:strong|b|span|em)>[\s:.]*)+)</p>|<p\b[^>]*>([^<]{3,40})</p>')
# "Hvem har skrevet kilden?" cannot be answered without what stands above it.
_ABOVE = re.compile(r'(?i)\b(?:kilden|kildens|billedet|billedets|teksten|tekstens|figuren|tabellen|diagrammet|kortet|uddraget|digtet|reklamen|annoncen|citatet|illustrationen|karikaturen|plakaten|the (?:text|picture|poem|extract|figure)|el texto|la imagen)\b')
_BARE = re.compile(r'(?i)^(?:'+_WORD+r'(?:\s*\d{0,2}[a-z]?)?\s*[:.?]?|¡?vamos\s+a\s+\w+\s*!?)$')
_QUESTIONS = re.compile(r'(?i)^(?:arbejds)?spørgsmål(?:\s+til\s+(?:casen|opgaven|teksten))?\s*[:.]?$|^questions\s*:?$')
_ASKS = re.compile(r'(?i)^(?:\w*spørgsmål|(?:comprehension )?questions?|preguntas)\s*(?:\d{1,2}(?:\.\d{1,3})?)?\s*[:.?]?$')
_MANY = re.compile(r'(?i)^(?:\w*opgaver|øvelser|exercises)\b')
_ROW = re.compile(r'(?is)<(p|li)\b[^>]*>(.*?)</\1>')
_LISTED = re.compile(r'(?i)^(?:opgave|case|caseopgave|øvelse)\s+\d{1,2}\.\d{1,3}\b')
_LINK = re.compile(r'(?is)<a\b[^>]*\bhref="([^"]+)"')
_PICTURE = re.compile(r'__IBOG_IMG_(\d+)__')
MIN_TEXT, MAX_ABOVE = 60, 9000


def words(markup):
    """The text of a piece of markup, a line for each paragraph, row and point."""
    text = re.sub(r'(?i)<(?:br|/p|/li|/tr|/h[1-6]|/figcaption|/table)\b[^>]*>', '\n', str(markup or ''))
    text = re.sub(r'(?i)</t[dh]>', '\t', text)
    text = unescape(re.sub(r'<[^>]+>', '', text)).replace('\xa0', ' ')
    return '\n'.join(line for line in (re.sub(r' {2,}', ' ', line).strip() for line in text.splitlines()) if line)


def _line(markup):
    return ' '.join(unescape(re.sub(r'<[^>]+>', ' ', markup)).split())


def _headings(html):
    """[(place, end, level, title)]: a bold line only counts when it names a task; it stands under every heading."""
    found = []
    for match in _HEADING.finditer(html):
        title = _line(match[2] or match[3] or match[4] or '')
        if match[1]:
            if title:
                found.append((match.start(), match.end(), int(match[1][1]), title))
        elif len(title) <= 60 and (_BARE.match(title) if match[4] else _NAME.match(title)):
            found.append((match.start(), match.end(), 7, title))
    return found


_FOLDED = re.compile(r'(?i)^(?:opgave|caseopgave|case|øvelse|exercise|ejercicio|actividad)\s+\d[^\n]{0,110}$')
_CONTENTS = re.compile(r'<li>\s*<a [^>]*href="[^"]*#c\d+"[^>]*>\s*<div>[^<]*</div>\s*</a>\s*</li>')
_BETWEEN = r'(?:&#?\w+;|<[^>]*>|[^\w<&])*'
_OPENED = re.compile(r'(?:<(?!/|img|br|hr)[a-z][^>]*>\s*)+$')


def with_names(html, text):
    """The markup with a heading for each folded task: its name stands in the page's text right above its first words."""
    html, lines, contents = str(html or ''), [], False
    for line in map(str.strip, str(text or '').splitlines()):
        # The page's own list of contents names the tasks too.
        contents = contents and bool(line) and not line.casefold().startswith('vis alle') or line.casefold() == 'sidens indhold'
        if line and not contents:
            lines.append(line)
    key = lambda value: re.sub(r'\W', '', value).casefold()
    have, place = {key(row[3]) for row in _headings(html)}, max((row.end() for row in _CONTENTS.finditer(html)), default=0)
    for index, line in enumerate(lines[:-1]):
        body = lines[index+1]
        if not _FOLDED.match(line) or key(line) in have or _FOLDED.match(body):
            continue
        first = re.findall(r'\w+', body)[:7]
        # A single word can stand anywhere; the line after it then says where.
        if len(''.join(first)) < 8:
            first += re.findall(r'\w+', ' '.join(lines[index+2:index+4]))[:6]
        found = re.compile(_BETWEEN.join(map(re.escape, first))).finditer(html, place) if len(''.join(first)) >= 8 else ()
        # Not in a tag: a picture's description often has the same words as the line under it.
        at = next((match.start() for match in found if html.rfind('<', 0, match.start()) <= html.rfind('>', 0, match.start())), None)
        if at is None:
            continue
        # A task that begins with a picture: the first words are the line under it.
        figure = html.rfind('<figure', place, at)
        if figure >= 0 and '</figure>' not in html[figure:at]:
            at = figure
        opened = _OPENED.search(html, place, at)
        at = opened.start() if opened else at
        name = '<h4>'+escape(line, quote=False)+'</h4>'
        html, place = html[:at]+name+html[at:], at+len(name)
    return html


def _stop(headings, index, html):
    """Where the task under this heading ends: the next heading that is not below it. The questions to a case or a task
    often stand under a heading beside it ("Opgave 19.2: Bang & Olufsen", "Spørgsmål"): they are the task's own."""
    level, holds = headings[index][2], not _QUESTIONS.match(headings[index][3])
    stop = next((row[0] for row in headings[index+1:] if row[2] <= level and not (holds and row[2] == level and _QUESTIONS.match(row[3]))), len(html))
    if level < 7:
        return stop
    # Nothing on the page says that the book's text goes on after a task under a bold line: it ends with its own box.
    for match in re.compile('</div>').finditer(html, headings[index][1], stop):
        if len(words(html[headings[index][1]:match.start()])) >= MIN_TEXT:
            return match.start()
    return stop


def page_tasks(html, page_title=''):
    """[{title, part, above, beside, text, pictures}] in the page's order. part finds the task again (cut_task): the heading and
    which one of that name it is. above: it is taken with the section over it, which it asks about; beside: it can be, since
    it is questions to what stands there."""
    html, tasks, counts, inside = str(html or ''), [], {}, 0
    headings = _headings(html)
    for index, (at, end, level, title) in enumerate(headings):
        if not _NAME.match(title):
            continue
        counts[title] = counts.get(title, 0)+1
        if at < inside:
            continue
        stop = _stop(headings, index, html)
        within = [row for row in headings[index+1:] if row[0] < stop and _NAME.match(row[3])]
        # "Caseopgaver til kapitel 21" holds the tasks; a case holds its own questions.
        if _NOT_HERE.search(title) or _MANY.match(title) and len(within) > 1:
            continue
        text = words(html[end:stop])
        if len(text) < MIN_TEXT:
            continue
        start, about, beside = at, '', False
        above = next((row for row in reversed(headings[:index]) if row[2] < level and not _NAME.match(row[3])), None)
        if _BARE.match(title):
            about = above[3] if above and above[2] > 2 else page_title
        if _BARE.match(title) or _ASKS.match(title):
            near = headings[index-1] if index and not _NAME.match(headings[index-1][3]) else None
            beside = bool(near and len(words(html[near[0]:at])) <= MAX_ABOVE)
            if beside and _ABOVE.search(text):
                start = near[0]
                text = words(html[start:stop])
        inside, under = stop, above[3] if above and above[2] > 2 else ''
        name = re.sub(r'[\s:.]+$', '', title)
        tasks.append(dict(title=(name+': '+about if about and about.casefold() not in name.casefold() else name)[:140], part=[title, counts[title]], under=under, above=start != at, beside=beside, text=text,
                          pictures=[int(number) for number in dict.fromkeys(_PICTURE.findall(html[start:stop]))]))
    names = [task['title'].casefold() for task in tasks]
    for task in tasks:
        # "Opgave 4: Después de ver" twice on a page: told apart by what they stand under, else by their number.
        under, same = task.pop('under'), names.count(task['title'].casefold()) > 1
        if same and under and under.casefold() not in task['title'].casefold():
            task['title'] = f'{task["title"]} ({under})'[:140]
    names = {}
    for task in tasks:
        names[task['title'].casefold()] = count = names.get(task['title'].casefold(), 0)+1
        if count > 1:
            task['title'] += f' ({count})'
    return tasks


def cut_task(html, part, above=False):
    """The markup of one task out of a page, saved or made ready to read; '' when it is not there."""
    html, headings, seen = str(html or ''), _headings(str(html or '')), 0
    for index, (at, _, _, title) in enumerate(headings):
        if title != part[0]:
            continue
        seen += 1
        if seen != part[1]:
            continue
        stop = _stop(headings, index, html)
        from bs4 import BeautifulSoup
        return str(BeautifulSoup(html[headings[index-1][0] if above and index else at:stop], 'html.parser'))
    return ''


def listed_tasks(html):
    """[{title, url}] from a chapter's list of tasks ("Opgave 22.4: Salling Group", each a link to where it stands)."""
    found = {}
    for match in _ROW.finditer(str(html or '')):
        title, link = _line(match[2]), _LINK.search(match[2])
        if link and len(title) <= 160 and _LISTED.match(title):
            found.setdefault(title.casefold(), dict(title=title, url=unescape(link[1])))
    return list(found.values())
