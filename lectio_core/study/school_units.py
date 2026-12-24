"""Skoledagens pensum: what each subject has now, has had and comes to, made from what the app has saved. No AI.

A unit is one topic: a chapter of the subject's book, or a forløb from the study plan. A book chapter gets its place in
time from the lessons that linked it, not from its number (the class can take chapter 32 before 24). What comes is what
later lessons already link, then the chapters of the same book the class has not had. Its tasks are the book's own: those
with a number and a place of their own, those the chapter's list of tasks links to, and those that stand on its pages; and the quizzes on its pages.
"""
import hashlib
import re
from datetime import date

from lectio_core.books.book_hosts import is_book_url
from lectio_core.books.ibog_discovery import book_root
from lectio_core.training.training_topics import book_tasks

AHEAD = 5
SAME_COURSE = 30  # days: a numbered book used longer ago than this is not the one the class is working through
_NUMBER = re.compile(r'^(\d{1,2})\.')
_SECTION = re.compile(r'^(\d{1,2}(?:\.\d{1,2}){1,2})\b')
_TASK = re.compile(r'^(?:Opgave|Øvelse|Case|Caseopgave)\s+(\d{1,2})\.(\d{1,3})\b', re.I)
# Pages of a chapter that are not theory: lists of tasks, answer keys, quizzes and downloads.
_NOT_THEORY = re.compile(r'(?i)^(?:\d[\d.]*\s*)?(?:opgave|øvelse|case|træning til|oversigt over|facit|opsamling|quiz|interaktiv|tjekspørgsmål|tjek|emneopgaver|pbl|ud af boksen|print|kopi|videoer?\b|begreber\b|billede$|kilder?$|litteratur)')
_RANGE = re.compile(r'(\d{1,2})\.(\d{1,3})(?:\s*[-–]\s*(?:\d{1,2}\.)?(\d{1,3}))?')
_NO_TOPIC = re.compile(r'(?i)^(?:\d+\.\s*)?(?:pbl\b|\S*opgaver\b|facit\b|quiz)')  # a chapter that only holds tasks
_OVERVIEW = re.compile(r'(?i)^opgaver til (?:kap|hele)')
_HARD = re.compile(r'(?i)\b(?:vurdér|vurder|diskut[eé]r|begrund|beregn|sammenlign|argument[eé]r|analys[eé]r|udarbejd|forklar)\b')
_GROUP = re.compile(r'(?i)\b(?:gruppearbejde|gruppeopgave|hver gruppe|pararbejde|i grupper|i par|en grupos|en parejas|in pairs|in groups|på klassen|sidemand)\b')
_FILM = re.compile(r'(?i)\b(?:se (?:videoen|filmen|klippet)|hør (?:lydfilen|podcasten)|youtube)\b')


def _key(*parts):
    return hashlib.sha256('\x1f'.join(str(part) for part in parts).encode()).hexdigest()[:14]


def _lines(text, count=4):
    return [line.strip() for line in str(text)[:600].splitlines() if line.strip()][:count]


def plain(title):
    """"24. Logistik (A)" → "Logistik": the level letter and the number say nothing in a timetable."""
    return re.sub(r'\s*\([A-C](?:-[A-C])?\)$', '', re.sub(r'^\d{1,2}\.\s+', '', str(title).split(' | ')[0])).strip()


def chapter_of(title, text, book):
    """(number, chapter title) of a book page, by its own title or the path at the top of it; ('', '') when it says neither."""
    title = str(title).split(' | ')[0].strip()
    task = _TASK.match(title)
    if task:
        return task[1], ''
    lines = _lines(text)
    crumb = lines[1] if len(lines) > 1 and book and lines[0].casefold() == book.casefold() else ''
    number = _NUMBER.match(title) or _NUMBER.match(crumb)
    if number:
        whole = next((value for value in (crumb, title) if re.match(r'^\d{1,2}\.\s', value)), '')
        return number[1], whole
    return '', crumb if 2 < len(crumb) <= 90 and not crumb.endswith('.') and crumb.casefold() != 'sidens indhold' else ''


def _place(row):
    """A page's place in its chapter: "24.6.2", else "Chapter 3", else the order the book's pages were made in."""
    section, part, page = _SECTION.match(row['title']), re.match(r'(?i)(?:chapter|kapitel|capítulo|del|part)\s+(\d+)', row['title']), re.search(r'id=\D?(\d+)', row['url'])
    return ([int(number) for number in section[1].split('.')] if section else [998, int(part[1])] if part else [999], int(page[1]) if page else 0)


class Pensum:
    """modules() → lessons, books() → the shelf with entries, pages() → saved book pages, courses() → read forløb,
    tasks_on(url) → (tasks that stand on a page, tasks it lists), lists → {root|chapter: the pages the book has under it},
    quizzes_on(url) → the names of a page's quizzes."""

    def __init__(self, modules, books, pages, courses, today, tasks_on=None, lists=None, quizzes_on=None):
        self.modules, self.books, self.pages, self.courses, self.today = modules, books, pages, courses, today
        self.tasks_on, self.lists = tasks_on or (lambda url: ([], [])), lists or {}
        self.quizzes_on = quizzes_on or (lambda url: [])

    def _shelf(self, subject):
        found = {}
        for book in self.books():
            if book.get('url'):
                row = found.setdefault(book_root(book['url']), dict(title=book.get('title', ''), entries={}, own=False))
                if book.get('subject') == subject:
                    row['own'] = True
                for entry in book.get('entries') or []:
                    if entry.get('url') and entry.get('title'):
                        row['entries'].setdefault(entry['url'], str(entry['title']).split(' | ')[0].strip())
        return found

    def units(self, subject):
        """[{key, title, when, first, last, pages, tasks, map}], when: now, back or ahead; the order a student picks from."""
        now, shelf = self.today().isoformat(), self._shelf(subject)
        saved, by_root = {}, {}
        for page in self.pages():
            saved[page['url']] = page
            by_root.setdefault(book_root(page['url']), []).append(page)
        dates = {}
        for module in self.modules():
            day = str(module.get('module_date') or '')[:10]
            if module.get('subject') != subject or not day or module.get('cancelled'):
                continue
            for link in module.get('links') or []:
                url = str(link.get('url') or '')
                if not is_book_url(url) or link.get('generated_book_source'):
                    continue
                root, page = book_root(url), saved.get(url) or saved.get(url.split('#')[0]) or {}
                book = shelf.get(root) or {}
                number, chapter = chapter_of(link.get('title') or page.get('title') or '', page.get('text', ''), page.get('book') or book.get('title', ''))
                if number or chapter:
                    dates.setdefault((root, number or chapter), []).append(day)
        units = []
        for (root, mark), days in dates.items():
            unit = self._chapter(subject, root, mark, shelf.get(root), by_root.get(root, []), saved)
            if unit and not _NO_TOPIC.match(unit['title']):
                units.append(dict(unit, first=min(days), last=max(day for day in days if day <= now) if min(days) <= now else ''))
        for course in self.courses():
            if course.get('subject') == subject and course.get('sources'):
                unit = self._course(course)
                if unit['pages']:
                    units.append(dict(unit, last=min(unit['last'] or now, now) if unit['first'] <= now else ''))
        taught = sorted((unit for unit in units if unit['last']), key=lambda unit: (unit['last'], unit['first']), reverse=True)
        for unit in units:
            unit['title'] = unit['title'].capitalize() if unit['title'].isupper() else unit['title']
            unit['when'] = 'ahead' if not unit['last'] else 'now' if unit is taught[0] else 'back'
        ahead = sorted((unit for unit in units if unit['when'] == 'ahead'), key=lambda unit: unit['first'])
        current = next((unit for unit in taught if unit.get('number')), None)
        if current and (date.fromisoformat(taught[0]['last'])-date.fromisoformat(current['last'])).days <= SAME_COURSE:
            ahead += self._following(subject, current, units, shelf, by_root, saved)
        return taught+ahead[:AHEAD]

    def _following(self, subject, current, units, shelf, by_root, saved):
        """The chapters of the class's own book after the one it has now, without those it has had."""
        have = {unit['number'] for unit in units if unit.get('root') == current['root']}
        numbers = sorted({int(match[1]) for title in shelf.get(current['root'], {}).get('entries', {}).values() if (match := re.match(r'^(\d{1,2})\.\s', title))})
        found = []
        for number in numbers:
            if number > int(current['number']) and str(number) not in have:
                unit = self._chapter(subject, current['root'], str(number), shelf.get(current['root']), by_root.get(current['root'], []), saved)
                if unit and not _NO_TOPIC.match(unit['title']):
                    found.append(dict(unit, first='', last='', when='ahead'))
        return found

    def _chapter(self, subject, root, mark, book, pages, saved):
        entries = (book or {}).get('entries', {})
        name = (book or {}).get('title') or next((page['book'] for page in pages if page['book']), '')
        number = mark if mark.isdigit() else ''
        rows, tasks, title, start, mapped = {}, {}, '' if number else mark, '', {}
        under, hosts, overviews = {row['url']: row['title'] for row in self.lists.get(f'{root}|{mark}', [])}, {}, {}
        for url, label in [(page['url'], page['title'].split(' | ')[0].strip()) for page in pages]+list(entries.items())+list(under.items()):
            page = saved.get(url) or {}
            of, chapter = chapter_of(label, page.get('text', ''), name)
            if (of or chapter) != mark and url not in under:
                continue
            if '#' not in url and not _TASK.match(label):
                hosts.setdefault(url, label)
                if re.search(r'(?i)opgaver|øvelser', label):
                    overviews.setdefault(url, label)
            task = _TASK.match(label)
            if task:
                tasks.setdefault((int(task[1]), int(task[2]), label[:4].casefold()), dict(title=label, url=url))
            elif re.match(r'^\d{1,2}\.\s', label) and number or label == mark:
                title, start = title if not number else label, url
            elif not _NOT_THEORY.match(label) and '#' not in url:
                rows.setdefault(label, dict(title=label, url=url, chars=len(page.get('text', ''))))
            if _OVERVIEW.match(label) and page.get('text'):
                mapped.update(self._map(page['text']))
            elif (match := re.match(r'(?i)^opgaver? til (\d[\d.\s,og–-]*)\s*\((?:opg\.?\s*)?([\d.\s–-]+)\)', label)):
                mapped.update(self._map(match[1].strip()+'\t'+match[2].strip()))
        if number and not title:
            title = next((page['text'].splitlines()[1].strip() for page in pages if chapter_of(page['title'], page['text'], name)[0] == number and len(_lines(page['text'])) > 1
                          and re.match(rf'^{number}\.\s', _lines(page['text'])[1])), '')
        theory = sorted(rows.values(), key=_place)
        if not theory and start:
            theory = [dict(title=title, url=start, chars=len((saved.get(start) or {}).get('text', '')))]
        if not theory or not title:
            return None
        quizzes = self._quizzes([*sorted(hosts, key=lambda url: _place(dict(url=url, title=hosts[url]))), *(row['url'] for row in tasks.values())])
        found = self._tasks(tasks, hosts, saved)
        if not found:
            found = [dict(title=task['label'], url=page['url'], text=task['text']) for page in theory for task in
                     book_tasks(dict(url=page['url'], title=page['title'], text=(saved.get(page['url']) or {}).get('text', '')))]
        return dict(key=_key(subject, root, mark), subject=subject, title=plain(title), number=number, root=root, book=name, pages=theory, tasks=self._without(found, quizzes), quizzes=quizzes, map=mapped,
                    start=start, listed=f'{root}|{mark}', overviews=[dict(title=label, url=url) for url, label in overviews.items()])

    def _tasks(self, tasks, hosts, saved):
        """The numbered tasks, then the others in the order of the pages. A numbered one whose own place is not saved is
        taken from the page it stands on, when that is saved: then it can be shown without asking the book."""
        loose = []
        for url, label in sorted(hosts.items(), key=lambda row: _place(dict(url=row[0], title=row[1]))):
            here, listed = self.tasks_on(url)
            for row in listed:
                match = _TASK.match(row['title'])
                if match:
                    tasks.setdefault((int(match[1]), int(match[2]), row['title'][:4].casefold()), dict(title=row['title'], url=row['url']))
            for row in here:
                match, task = _TASK.match(row['title']), dict(title=row['title'], url=url, part=row['part'], above=row['above'], beside=row['beside'], text=row['text'])
                key = (int(match[1]), int(match[2]), row['title'][:4].casefold()) if match else None
                if not key:
                    loose.append(task)
                elif key not in tasks or not (saved.get(tasks[key]['url']) or {}).get('text'):
                    tasks[key] = task
        names, unique = set(), []
        for task in [tasks[key] for key in sorted(tasks)]+loose:
            if task['title'].casefold() not in names and not task['title'].casefold().startswith('interaktiv'):
                names.add(task['title'].casefold())
                unique.append(task)
        return unique

    def _quizzes(self, urls):
        """[{title, url, quiz}]: quiz is its place among the page's quizzes. One saved under two addresses comes once."""
        found = {}
        for url in dict.fromkeys(urls):
            for index, title in enumerate(self.quizzes_on(url)):
                found.setdefault(title.casefold(), dict(title=title, url=url, quiz=index))
        return list(found.values())

    @staticmethod
    def _without(tasks, quizzes):
        """A task that is a quiz ("Opgave 27.1") is done as the quiz."""
        same = {(quiz['url'].split('#')[0], quiz['title'].casefold()) for quiz in quizzes}
        return [task for task in tasks if (task['url'].split('#')[0], task['title'].casefold()) not in same]

    @staticmethod
    def _map(text):
        """The book's own table "Teoriafsnit – Opgaver": {task number: [sections]}."""
        found = {}
        for line in str(text).splitlines():
            cells = [cell.strip() for cell in line.split('\t')]
            sections = re.findall(r'\d{1,2}\.\d{1,2}', cells[0]) if len(cells) == 2 else []
            if len(sections) == 2 and re.search(r'[-–]', cells[0]):
                chapter, first, last = sections[0].split('.')[0], int(sections[0].split('.')[1]), int(sections[1].split('.')[1])
                sections = [f'{chapter}.{part}' for part in range(first, last+1)]
            for match in _RANGE.finditer(cells[1]) if sections else []:
                for part in range(int(match[2]), min(int(match[3] or match[2]), int(match[2])+60)+1):
                    found[f'{match[1]}.{part}'] = sections
        return found

    def _course(self, course):
        pages = [dict(title=str(source.get('title') or 'Materiale'), url=str(source.get('url') or ''), chars=len(source['text']), text=source['text'], file=source.get('kind') != 'book')
                 for source in course['sources'] if len(str(source.get('text') or '')) >= 400]
        tasks = [dict(title=row['title'], url=page['url'], part=row['part'], above=row['above'], beside=row['beside'], text=row['text']) for page in pages+[dict(url=url) for url in dict.fromkeys(str(task.get('source') or '') for task in course.get('tasks') or [])]
                 if page['url'] for row in self.tasks_on(page['url'])[0]]
        shown = {task['url'] for task in tasks}
        tasks += [dict(title=task['label'], url=task.get('source', ''), text=task['text']) for task in course.get('tasks') or [] if task.get('source', '') not in shown]
        quizzes = self._quizzes(page['url'] for page in pages if page['url'])
        return dict(key=_key(course.get('subject'), course.get('key')), subject=course['subject'], title=str(course.get('title') or ''), number='', root='', book='', pages=pages,
                    tasks=self._without(list({task['title'].casefold(): task for task in reversed(tasks)}.values())[::-1], quizzes), quizzes=quizzes, map={}, start='', listed='', overviews=[],
                    first=str(course.get('start') or ''), last=str(course.get('end') or ''))


def choose_pages(unit, read, minutes):
    """The next theory of the unit, a quarter of the lesson's time at about 900 characters a minute; the first again when all is read."""
    left = [page for page in unit['pages'] if page['url'] not in read] or unit['pages']
    chosen, room = [], minutes*.25*900
    for page in left:
        if chosen and (room < (page['chars'] or 3000)*.6 or len(chosen) == 3):
            break
        chosen.append(page)
        room -= page['chars'] or 3000
    return chosen


def choose_tasks(unit, pages, done, count, text_of):
    """The book's own tasks to what is read: one to begin with, then the ones that ask for most. Hard words in the wording
    (vurder, beregn, diskuter) weigh, a film that has to be seen counts against. Never one already handed in."""
    left = [task for task in unit['tasks'] if task['title'] not in done and not task['title'].casefold().startswith('interaktiv')]
    sections = {'.'.join(match[1].split('.')[:2]) for page in pages if (match := _SECTION.match(page['title']))}

    def fits(task):
        number = _TASK.match(task['title'])
        return bool(number and sections & set(unit['map'].get(f'{number[1]}.{number[2]}', ()))) or any(task['url'].split('#')[0] == page['url'] for page in pages)

    def weight(task):
        text = task.get('text') or text_of(task['url'])
        return (len(set(word.casefold() for word in _HARD.findall(text)))+min(len(text), 2400)/1200-(3 if _FILM.search(text) else 0)) if text else .5
    order = [task for task in left if fits(task)]+[task for task in left if not fits(task)]
    if len(order) <= count:
        return order
    alone = [task for task in order if not _GROUP.search(task.get('text') or text_of(task['url']))]
    if len(alone) >= count:  # what is made for a group or the class comes last
        order = alone
    elif alone:
        return (alone+[task for task in order if task not in alone])[:count]
    near = [task for task in order if fits(task)] or order[:8]
    if len(near) < count:
        near = order[:count+2]
    best = sorted(near, key=weight, reverse=True)[:count]
    return sorted(best, key=weight)


def choose_quizzes(unit, pages, done, count, fit):
    """The topic's quizzes in the book's order, those on the pages just read first. fit(quiz) is False for one that is known not to
    work in the app."""
    here = {page['url'].split('#')[0] for page in pages}
    left = [quiz for quiz in unit.get('quizzes', []) if quiz['title'] not in done and fit(quiz) is not False] if count > 0 else []
    return sorted(left, key=lambda quiz: quiz['url'].split('#')[0] not in here)[:count]
