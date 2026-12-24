"""Skoledag: a school day on the student's own pensum, with lessons, breaks and a test at the end.

How a lesson is put together follows what is known to make learning last, also where it is harder: what is due from
earlier days and the topic itself are written from memory first, then the book is read, then the book's own tasks are
handed in and marked, and it ends with new questions without the book. Subjects alternate, and what was wrong comes
again in the day's test and on later days (daily.step). A topic the class has not had begins with questions before the
reading. What the app asks itself never has answers to choose between; a quiz from the book is done as the book has it
(school_quiz), marked by the book's own key without AI, and takes at most one place among the lesson's tasks as long as
there are tasks to hand in.

The day is kept in study.json under "school"; files the student hands in lie in Skoledag/<day>/.
"""
import random
import re
import secrets
import threading
import time
from pathlib import Path

from lectio_core.study import daily, school_quiz, school_tasks, school_units

LENGTHS, PAUSE, LONG_PAUSE = (30, 45, 60), 10, 20
MAX_MODULES, TEST_MINUTES = 6, 30
PAGE_CHARS, BOOK_CHARS, ANSWER_CHARS = 9000, 32000, 24000
MAX_FILES, MAX_POINTS, MAX_DUE = 5, 400, 3
EMPTY = dict(day=None, points={}, units={}, history=[], kinds={}, lists={})
ASK_AGAIN = 600  # seconds before a book that did not answer is asked for the same chapter again
_BOOK = threading.Lock()  # one chapter is looked up at a time


def _plain(text):
    return ' '.join(str(text or '').casefold().split())


def _clean(text):
    """A model sometimes writes its quotation marks as \\" inside the text."""
    return str(text or '').replace('\\"', '"').strip()


class SchoolDay:
    """Mixed into StudyPages: uses its store, read, clock and jobs."""

    @property
    def school(self):
        kept = self.store.data['school']
        for key, value in EMPTY.items():
            kept.setdefault(key, type(value)() if value is not None else None)
        return kept

    @property
    def pensum(self):
        return school_units.Pensum(self.read['modules'], self.read['shelf'], self.read['book_pages'], self.read['courses'], self.clock, self.read.get('tasks_on'), self.school['lists'], self.read.get('quizzes_on'))

    # ---- what there is to learn
    def _subjects(self):
        now, points, days = self.clock().isoformat(), self.school['points'], self.school['history']
        rows = []
        for subject in self.read['subjects']():
            units = self.pensum.units(subject)
            if units:
                last = max((day['date'] for day in days if any(row['subject'] == subject for row in day['modules'])), default='')
                rows.append(dict(subject=subject, units=units, due=sum(1 for point in points.values() if point['subject'] == subject and point['due'] <= now),
                                 trained=last, taught=max((unit['last'] for unit in units), default='')))
        # What is due first, then what has waited longest, then what the class has had last.
        rows.sort(key=lambda row: row['taught'], reverse=True)
        rows.sort(key=lambda row: (-min(row['due'], 6), row['trained']))
        return rows

    def _unit(self, key):
        for subject in self.read['subjects']():
            for unit in self.pensum.units(subject):
                if unit['key'] == key:
                    return unit
        raise ValueError('Emnet findes ikke længere. Vælg et andet.')

    def op_school(self, body):
        day = self.school['day']
        shown = [dict(subject=row['subject'], due=row['due'], units=[dict(key=unit['key'], title=unit['title'], when=unit['when'], tasks=len(unit['tasks']),
                                                                           done=len(self.school['units'].get(unit['key'], {}).get('tasks', []))) for unit in row['units']])
                 for row in self._subjects()] if body.get('light') is not True else None
        return dict(day=self._shown(day), subjects=shown, now=time.time(), last=(self.school['history'] or [None])[-1], kinds=self.school['kinds'])

    def _answer_day(self):
        return dict(day=self._shown(self.school['day']), now=time.time())

    @staticmethod
    def _shown(day):
        """The day as the page may see it: never what an answer should hold, and a solution only when it has been tried."""
        if not day:
            return None
        def step(row):
            row = {key: value for key, value in row.items() if key not in ('expects', 'solution')} | (dict(solution=row['solution']) if row.get('solution') and row.get('open') else {})
            if 'items' in row:
                row['items'] = [{key: value for key, value in item.items() if key in ('id', 'question', 'subject', 'again')} for item in row['items']]
            if row.get('pages'):
                row['pages'] = [{key: value for key, value in page.items() if key != 'text'} for page in row['pages']]
            return dict(row, can_open=bool(row.get('result')) and (row['tries'] > 1 or all(part['verdict'] == 'right' for part in row['result']['parts']) or bool(day['done'])))
        return dict(day, blocks=[dict(block, steps=[step(row) for row in block.get('steps', [])]) for block in day['blocks']])

    # ---- the timetable
    def op_school_make(self, body):
        rows = self._subjects()
        names = [name for name in body.get('subjects') or [] if any(row['subject'] == name for row in rows)]
        minutes, way = int(body.get('minutes') or 45), body.get('when') or 'now'
        count = max(1, min(MAX_MODULES, int(body.get('modules') or 3)))
        if minutes not in LENGTHS or way not in ('now', 'back', 'ahead'):
            raise ValueError('Ukendt valg.')
        chosen = sorted((row for row in rows if row['subject'] in names), key=lambda row: names.index(row['subject'])) or rows[:count]
        if not chosen:
            raise ValueError('Appen har ikke læst noget pensum endnu.')
        used, blocks = set(), []
        for index in range(count):
            row = chosen[index % len(chosen)]
            unit = self._next_unit(row['units'], way, used)
            used.add(unit['key'])
            blocks.append(self._module(unit, minutes))
        whole = []
        for index, block in enumerate(blocks):
            whole.append(block)
            # A long break after every second lesson.
            whole.append(dict(id=secrets.token_hex(5), kind='break', minutes=LONG_PAUSE if index % 2 and index < count-1 else PAUSE, started=0, ended=0))
        whole.append(dict(id=secrets.token_hex(5), kind='test', minutes=TEST_MINUTES if count > 1 else TEST_MINUTES//2, started=0, ended=0, steps=[]))
        day = dict(id=secrets.token_hex(6), date=self.clock().isoformat(), made=time.time(), minutes=minutes, done=0, blocks=whole)
        self.store.change(lambda data: self.school.update(day=day))
        self._look_ahead([block['unit'] for block in blocks])
        return self._answer_day()

    def _next_unit(self, units, way, used):
        """The subject's topic: the one asked for, else what comes closest. Going back takes the topic trained longest ago."""
        kept = self.school['units']
        pool = [unit for unit in units if unit['when'] == way and unit['key'] not in used] or [unit for unit in units if unit['key'] not in used] or units
        if way == 'back':
            # The five latest ones: the eldest of a class's books are other years' subjects.
            return min(pool[:5], key=lambda unit: kept.get(unit['key'], {}).get('last', ''))
        return pool[0]

    @staticmethod
    def _module(unit, minutes):
        return dict(id=secrets.token_hex(5), kind='module', subject=unit['subject'], unit=unit['key'], title=unit['title'], when=unit['when'], minutes=minutes, started=0, ended=0, at=0, steps=[])

    def _block(self, body, started=None):
        day = self.school['day'] or {}
        block = next((block for block in day.get('blocks', []) if block['id'] == body.get('block')), None)
        if not block:
            raise ValueError('Skemaet er lavet om. Åbn det igen.')
        if started is not None and bool(block['started']) != started:
            raise ValueError('Timen er allerede begyndt.' if block['started'] else 'Timen er ikke begyndt.')
        return block

    def _step(self, body):
        block = self._block(body, started=True)
        step = next((step for step in block['steps'] if step['id'] == body.get('step')), None)
        if not step:
            raise ValueError('Opgaven findes ikke længere.')
        return block, step

    def op_school_unit(self, body):
        """Another topic for a lesson that has not begun: any subject, back or ahead."""
        block, unit = self._block(body, started=False), self._unit(str(body.get('unit') or ''))
        if block['kind'] != 'module':
            raise ValueError('Kun en time har et emne.')
        self.store.change(lambda data: block.update(subject=unit['subject'], unit=unit['key'], title=unit['title'], when=unit['when']))
        self._look_ahead([unit['key']])
        return self._answer_day()

    def op_school_drop(self, body):
        self.store.change(lambda data: self.school.update(day=None))
        return self.op_school({})

    # ---- the book's own tasks
    def _readable(self, unit):
        return [task for task in unit['tasks'] if task.get('text') or self._saved_text(task['url'])]

    def _look_ahead(self, keys):
        """While the timetable is looked at, the chapters the app has not read yet are found in the book."""
        def run():
            for key in dict.fromkeys(keys):
                try:
                    self._looked(self._unit(key))
                except Exception as error:
                    print('Skoledag: kapitlet kunne ikke slås op:', type(error).__name__, flush=True)
        if self.read.get('chapter'):
            threading.Thread(target=run, daemon=True, name='study-school-books').start()

    def _looked(self, unit):
        """The topic with the tasks its book has. A chapter with hardly any saved is asked for in the book: its pages, then
        its list of tasks. What was found is kept, so it happens once."""
        if not self.read.get('chapter') or not unit.get('listed') or len(unit['tasks']) >= 3 and self._readable(unit):
            return unit
        with _BOOK:
            unit, tried = self._unit(unit['key']), self.__dict__.setdefault('_asked_books', {})
            if len(unit['tasks']) >= 3 or time.time()-tried.get(unit['key'], 0) < ASK_AGAIN:
                return unit
            tried[unit['key']] = time.time()
            if unit['start'] and unit['listed'] not in self.school['lists']:
                try:
                    rows = self.read['chapter'](unit['start'], unit['title'])
                except Exception:
                    rows = []
                if rows:
                    self.store.change(lambda data: self.school['lists'].update({unit['listed']: [dict(title=str(row['title'])[:200], url=row['url']) for row in rows[:60]]}))
                    unit = self._unit(unit['key'])
            for page in unit['overviews'][:2]:
                if not self._saved_text(page['url']):
                    try:
                        self.read['reading'](page)
                    except Exception:
                        continue
            return self._unit(unit['key'])

    # ---- a lesson
    def op_school_begin(self, body):
        block = self._block(body)
        if block['started']:
            return self._answer_day()
        steps = self._lesson(block) if block['kind'] == 'module' else self._test(block) if block['kind'] == 'test' else []

        def work(data):
            now = time.time()
            for other in self.school['day']['blocks']:
                if other is block:
                    break
                # What comes before is over, also a break that was cut short or a lesson that was left out.
                if not other['ended']:
                    other['ended'] = now
            block.update(started=now, at=0, steps=steps)
        self.store.change(work)
        return self._answer_day()

    @staticmethod
    def _ask(label, items, **more):
        return dict(id=secrets.token_hex(5), kind='ask', label=label, items=items, answers={}, marks={}, done=False, **more)

    def _lesson(self, block):
        unit, kept, now = self._looked(self._unit(block['unit'])), self.school['units'].get(block['unit'], {}), self.clock().isoformat()
        pages = school_units.choose_pages(unit, kept.get('read', []), block['minutes'])
        count = {30: 1, 45: 2, 60: 3}[block['minutes']]
        quizzes = school_units.choose_quizzes(unit, pages, kept.get('quizzes', []), count, self._quiz_fits)
        tasks = school_units.choose_tasks(unit, pages, kept.get('tasks', []), max(1, count-1) if quizzes else count, self._saved_text)
        # One quiz to begin with; more only where the book has too few tasks to hand in.
        quizzes = quizzes[:max(1, count-len(tasks))]
        due = sorted((point for point in self.school['points'].values() if point['subject'] == unit['subject'] and point['due'] <= now), key=lambda point: point['due'])[:MAX_DUE]
        items = [dict(id=point['id'], point=point['id'], question=point['question'], expects=point['expects'], unit=point['unit'], subject=point['subject'], again=True) for point in due]
        ahead = block['when'] == 'ahead'
        if not ahead:
            items.append(dict(id='recall', question=f'Skriv alt, du husker om {unit["title"]}. Forklar begreberne, som om du skulle lære en anden det.', expects=[], unit=unit['key'], subject=unit['subject']))
        steps = [self._ask('Dit bud' if ahead else 'Husk', items, **(dict(want='before', count=2) if ahead else {})),
                 dict(id=secrets.token_hex(5), kind='read', label='Læs', pages=[dict({key: page[key] for key in ('title', 'url')}, **(dict(text=page['text'], file=page['file']) if 'text' in page else {}))
                                                                               for page in pages], done=False)]
        # Without a task of the book's own the AI makes one from what was read.
        for task in [*quizzes, *tasks] or [None]:
            steps.append(self._task_step(task))
        steps.append(self._ask('Uden bogen', [], want='after', count=2))
        return steps

    @staticmethod
    def _task_step(task):
        if task and 'quiz' in task:
            return dict(id=secrets.token_hex(5), kind='quiz', label='Quiz', title=task['title'], url=task['url'], quiz=task['quiz'], answers={}, results={}, done=False)
        return dict(id=secrets.token_hex(5), kind='task', label='Opgave', title=task['title'] if task else '', url=task['url'] if task else '', body=(task.get('text') or '') if task and not task.get('part') else '',
                    part=task.get('part') if task else None, above=bool(task and task.get('above')), beside=bool(task and task.get('beside')), made=not task, text='', files=[], tries=0, result=None, solution='', open=False, done=False)

    def _test(self, block):
        units = list(dict.fromkeys(other['unit'] for other in self.school['day']['blocks'] if other['kind'] == 'module' and other['started']))
        if not units:
            raise ValueError('Tag mindst én time først. Prøven bygger på dem.')
        return [self._ask('Prøve', [], want='test', count=max(2, min(4, 8//len(units))), units=units)]

    def op_school_swap(self, body):
        """Another of the book's tasks in this one's place, before anything is handed in."""
        block, step = self._step(body)
        if step['kind'] not in ('task', 'quiz') or step.get('tries') or step.get('results'):
            raise ValueError('Opgaven er allerede afleveret.')
        self._swap(block, step)
        return self._answer_day()

    def _swap(self, block, step, saved=False):
        """saved: only a task whose wording the app has, else one the AI makes."""
        unit = self._looked(self._unit(block['unit']))
        if saved:
            unit = dict(unit, tasks=self._readable(unit))
        read, was = next(other['pages'] for other in block['steps'] if other['kind'] == 'read'), step['kind']
        used = {other['title'] for other in block['steps'] if other['kind'] == 'quiz'} | set(self.school['units'].get(block['unit'], {}).get('quizzes', [])) | set(step.get('seen', []))
        # Without the book only a quiz that is known to work can take its place.
        quizzes = lambda: school_units.choose_quizzes(unit, read, used, 1, lambda quiz: bool(self._quiz_fits(quiz)) if saved else self._quiz_fits(quiz))
        taken = {other['title'] for other in block['steps'] if other['kind'] == 'task'} | set(self.school['units'].get(block['unit'], {}).get('tasks', [])) | set(step.get('seen', []))
        tasks = lambda: school_units.choose_tasks(unit, read, taken, 1, self._saved_text)
        left = quizzes() or tasks() if was == 'quiz' else tasks() or quizzes()
        seen = [*step.get('seen', []), *([step['title']] if not step.get('made') else [])]
        if not left and seen:
            # All have been looked at: round again, from the first one.
            handed = {other['title'] for other in block['steps'] if other['kind'] == 'task' and other is not step} | set(self.school['units'].get(block['unit'], {}).get('tasks', []))
            left = [task for title in seen for task in unit['tasks'] if task['title'] == title and title not in handed and title != step['title']][:1]
            seen = [step['title']] if left else seen
        fresh = {key: value for key, value in self._task_step(left[0] if left else None).items() if key != 'id'}

        def work(data):
            ident = step['id']
            step.clear()
            step.update(id=ident, **fresh, seen=seen)
        self.store.change(work)

    def op_school_write(self, body):
        """What is being written, kept as it is written: a lesson can be left and taken up again."""
        _, step = self._step(body)
        text = str(body.get('text') or '')[:ANSWER_CHARS]

        def work(data):
            if step['kind'] == 'quiz':
                if re.fullmatch(r'q\d{1,3}', str(body.get('item') or '')) and isinstance(body.get('said'), dict):
                    step['answers'][body['item']] = self._said(body['said'])
            elif step['kind'] == 'task':
                step['text'] = text
            elif any(item['id'] == body.get('item') for item in step['items']):
                step['answers'][body['item']] = text
        self.store.change(work)
        return dict(ok=True)

    # ---- the book's quizzes
    def _quiz_fits(self, quiz):
        """Whether the app can show it: None when it has not been fetched yet."""
        try:
            found = self.read['quiz'](quiz['url'], quiz['quiz'])
        except Exception:
            return None
        return None if found is None else bool(found['questions'])

    @staticmethod
    def _said(said):
        """What was answered, no longer than an answer can be."""
        small = lambda value: str(value)[:4000]
        return {small(name)[:20]: [small(row) for row in value[:80]] if isinstance(value, list) else small(value) for name, value in list(said.items())[:600]}

    def op_school_quiz(self, body):
        """The questions of a quiz, without their keys. One that cannot be fetched or shown gives its place to another task."""
        block, step = self._step(body)
        if step['kind'] != 'quiz':
            raise ValueError('Her er ingen quiz.')
        try:
            found = self.read['quiz'](step['url'], step['quiz'], True)
            if not found['questions']:
                raise ValueError('Quizzen kan ikke vises i appen.')
        except Exception as error:
            if step['results']:
                raise
            print('Skoledag: quizzen kunne ikke bruges:', type(error).__name__, str(error)[:120], flush=True)
            self._swap(block, step, saved=True)
            return dict(self._answer_day(), swapped=True)
        return dict(questions=[school_quiz.shown(question) for question in found['questions']], left=found['left'], about=found['about'])

    def _quiz_question(self, body):
        block, step = self._step(body)
        found = self.read['quiz'](step['url'], step['quiz'], True) if step['kind'] == 'quiz' else None
        question = next((row for row in (found or {}).get('questions', []) if row['id'] == body.get('question')), None)
        if not question:
            raise ValueError('Spørgsmålet findes ikke længere.')
        return block, step, question, found['questions']

    def op_school_try(self, body):
        """One question marked at once by the book's key."""
        block, step, question, every = self._quiz_question(body)
        before, said = step['results'].get(question['id'], {}), self._said(body['said'] if isinstance(body.get('said'), dict) else {})
        if before.get('open') or before.get('verdict') == 'right':
            raise ValueError('Spørgsmålet er allerede rettet.')
        if not any(said.values()):
            raise ValueError('Svar på spørgsmålet først.')

        def work(data):
            step['answers'][question['id']] = said
            step['results'][question['id']] = dict(school_quiz.mark(question, said), tries=before.get('tries', 0)+1)
            if len(step['results']) == len(every):
                kept = self.school['units'].setdefault(block['unit'], dict(read=[], tasks=[], last=''))
                if step['title'] not in kept.setdefault('quizzes', []):
                    kept['quizzes'] = [*kept['quizzes'], step['title']][-200:]
        self.store.change(work)
        return self._answer_day()

    def op_school_key(self, body):
        """The right answer to a question that has been tried twice."""
        _, step, question, _ = self._quiz_question(body)
        result = step['results'].get(question['id'])
        if not result or result['tries'] < 2:
            raise ValueError('Prøv en gang til først.')
        self.store.change(lambda data: result.update(open=True, solution=school_quiz.solution(question)))
        return self._answer_day()

    def op_school_go(self, body):
        """To a step of the lesson; done marks the one that is left as finished."""
        block = self._block(body, started=True)
        at = max(0, min(len(block['steps'])-1, int(body.get('at') or 0)))

        def work(data):
            left = block['steps'][block['at']] if block['steps'] else None
            if left and at > block['at']:
                left['done'] = True
                if left['kind'] == 'read':
                    kept = self.school['units'].setdefault(block['unit'], dict(read=[], tasks=[], last=''))
                    kept['read'] = [*kept['read'], *(page['url'] for page in left['pages'] if page['url'] not in kept['read'])][-80:]
            block['at'] = at
        self.store.change(work)
        return self._answer_day()

    def op_school_end(self, body):
        """The bell: the lesson, break or test is over."""
        block, day = self._block(body, started=True), self.school['day']

        def work(data):
            now = time.time()
            block['ended'] = block['ended'] or now
            if block['kind'] == 'module':
                self.school['units'].setdefault(block['unit'], dict(read=[], tasks=[], last=''))['last'] = self.clock().isoformat()
            after = day['blocks'][day['blocks'].index(block)+1:]
            if after and after[0]['kind'] == 'break' and not after[0]['started']:
                after[0]['started'] = now
            if block['kind'] == 'test' and not day['done']:
                day['done'] = now
                self.school['history'] = [*self.school['history'], self._summary(day)][-60:]
        self.store.change(work)
        return self._answer_day()

    @staticmethod
    def _summary(day):
        marks = [mark['verdict'] for block in day['blocks'] if block['kind'] == 'test' for step in block['steps'] for mark in step['marks'].values()]
        return dict(date=day['date'], modules=[dict(subject=block['subject'], title=block['title']) for block in day['blocks'] if block['kind'] == 'module' and block['started']],
                    right=marks.count('right'), partly=marks.count('partly'), total=len(marks))

    # ---- the book and the files
    def _saved_text(self, url):
        return self.read['page_text'](url)

    def _page_text(self, page):
        """A page's text; one the app has not saved yet is read from the book first."""
        if page.get('text'):
            return page['text']
        text = self._saved_text(page['url'])
        if not text and page['url']:
            try:
                self.read['reading'](page)
            except Exception:
                return ''
            text = self._saved_text(page['url'])
        return text

    def _book(self, pages):
        found, room = [], BOOK_CHARS
        for page in pages:
            text = self._page_text(page)[:min(PAGE_CHARS, room)]
            if text and all(text != row['text'] for row in found):
                found.append(dict(title=page['title'], text=text))
                room -= len(text)
            if room < 500:
                break
        return found

    def _pages_of(self, key):
        """What the lesson on this topic read, else the topic's first pages."""
        for block in self.school['day']['blocks']:
            if block.get('unit') == key:
                pages = [page for step in block.get('steps', []) if step['kind'] == 'read' for page in step['pages']]
                if pages:
                    return pages
        try:
            return self._unit(key)['pages'][:3]
        except ValueError:
            return []

    def op_school_page(self, body):
        """A page or task of the day as the book shows it. Only what the day holds can be asked for."""
        block, step = self._step(body)
        if step['kind'] == 'quiz':
            # The text or video the quiz asks about.
            return self.read['reading'](dict(title=step['title'], url=step['url']))
        if step['kind'] == 'task':
            if step['body']:
                return dict(text=step['body'])
            try:
                return self._shown_task(block, step, body.get('whole') is True)
            except Exception:
                if step['tries']:
                    raise
                # The book does not answer (signed out, no net): a task that can be read takes its place.
                self._swap(block, step, saved=True)
                return dict(self._answer_day(), swapped=True)
        page = step['pages'][int(body.get('page') or 0)] if 0 <= int(body.get('page') or 0) < len(step.get('pages', [])) else None
        if not page:
            raise ValueError('Siden findes ikke.')
        if page.get('file') or not page['url']:
            return dict(text=page.get('text', ''))
        try:
            return self.read['reading'](page)
        except Exception:
            if page.get('text'):
                return dict(text=page['text'])
            raise

    def _shown_task(self, block, step, whole):
        """The task as the book has it. One that stands on a page of theory is cut out of the page; whole gives all of the page."""
        page, found = dict(title=step['title'], url=step['url']), []
        if not step.get('part') or whole:
            return dict(self.read['reading'](page), whole=whole)

        read = any(row['url'] == step['url'] for other in block['steps'] if other['kind'] == 'read' for row in other['pages'])

        def cut(view):
            found.append(school_tasks.cut_task(school_tasks.with_names(view.get('html'), view.get('text')), step['part'], step.get('above') or step.get('beside') and not read))
            return found[0]
        shown = self.read['reading'](page, cut)
        return dict(shown, more=bool(found and found[0]) and not read)

    def _own_words(self, step):
        """(wording, numbers of its pictures on the page or None for all of them) of a book task."""
        if step.get('part'):
            row = next((row for row in self.read['tasks_on'](step['url'])[0] if row['part'] == step['part']), None)
            if row:
                return row['text'], row['pictures']
        return step['body'] or self._page_text(dict(title=step['title'], url=step['url'])), None

    def _folder(self):
        ident = self.school['day']['id']
        if not re.fullmatch('[0-9a-f]{12}', ident):
            raise ValueError('Skemaet kunne ikke læses.')
        return self.read['folder']()/ident

    def op_school_file(self, body):
        from lectio_core.ai.chat_attachments import decode_files, file_name, save_files
        from lectio_core.media.pasted_pictures import decode_pictures, save_pictures
        _, step = self._step(body)
        if step['kind'] != 'task':
            raise ValueError('Her afleveres ingen filer.')
        if len(step['files']) >= MAX_FILES:
            raise ValueError(f'Læg højst {MAX_FILES} filer ind.')
        name = file_name(body.get('name'))
        if re.search(r'(?i)\.(?:png|jpe?g|gif|webp)$', name):
            saved, = save_pictures(self._folder(), decode_pictures([dict(data=body.get('data'))]))
            record = dict(name=name, file=Path(saved['path']).name, kind='Billede', picture=True)
        else:
            record = save_files(self._folder(), decode_files([dict(name=name, data=body.get('data'))]))[0]
        self.store.change(lambda data: step.update(files=[file for file in step['files'] if file['file'] != record['file']]+[record]))
        return self._answer_day()

    def op_school_unfile(self, body):
        _, step = self._step(body)
        self.store.change(lambda data: step.update(files=[file for file in step.get('files', []) if file['file'] != body.get('file')]))
        return self._answer_day()

    def op_school_solution(self, body):
        _, step = self._step(body)
        result = step.get('result')
        if not result or step['tries'] < 2 and not self.school['day']['done'] and any(part['verdict'] != 'right' for part in result['parts']):
            raise ValueError('Ret din besvarelse, og aflevér igen først.')
        self.store.change(lambda data: step.update(open=True))
        return self._answer_day()

    # ---- the AI's part
    def _start_school_questions(self, body):
        block, step = self._step(body)
        if step['kind'] != 'ask' or step['items'] and step['want'] != 'before':
            raise ValueError('Spørgsmålene er allerede lavet.')
        keys = step.get('units') or [block['unit']]
        named = {other['unit']: other for other in self.school['day']['blocks'] if other['kind'] == 'module'}
        units = [dict(key=key, subject=named[key]['subject'], topic=named[key]['title'], count=step['count'], texts=[dict(row, text=row['text'][:BOOK_CHARS//len(keys)//2]) for row in self._book(self._pages_of(key))])
                 for key in keys]
        units = [unit for unit in units if unit['texts']]
        if not units:
            raise ValueError('Bogens tekst kunne ikke læses. Log ind på iBog under Forbindelser.')
        before = [dict(question=item['question']) for other in self.school['day']['blocks'] for row in other.get('steps', []) if row['kind'] == 'ask' for item in row['items'] if item['id'] != 'recall']
        missed = [dict(unit=point['unit'], question=point['question'], expects=point['expects']) for point in self.school['points'].values()
                  if point['unit'] in keys and point.get('missed') == self.clock().isoformat()][-6:] if step['want'] == 'test' else []

        def finish(answer):
            items = [dict(id=secrets.token_hex(4), question=_clean(item['question']), expects=[str(row) for row in item['expects']][:4],
                          unit=item['unit'] if item['unit'] in named else keys[0]) for item in answer['questions'] if item['question'].strip()]
            # No topic gets more than its share, however many came.
            items = [dict(item, subject=named[key]['subject']) for key in keys for item in [item for item in items if item['unit'] == key][:step['count']]]
            if not items:
                raise ValueError('Der kom ingen spørgsmål. Prøv igen.')
            if len(keys) > 1:
                items = self._mixed(items)
            self.store.change(lambda data: step.update(items=[*step['items'], *items]))
            return self._answer_day()
        return dict(purpose=step['want'], units=units, have=before[-20:], missed=missed), finish

    @staticmethod
    def _mixed(items):
        """The subjects in turn, so each question also asks which knowledge is needed."""
        lanes = {}
        for item in random.sample(items, len(items)):
            lanes.setdefault(item['unit'], []).append(item)
        found = []
        while any(lanes.values()):
            found += [lane.pop() for lane in lanes.values() if lane]
        return found

    def _start_school_task(self, body):
        block, step = self._step(body)
        if step['kind'] != 'task' or not step['made'] or step['body']:
            raise ValueError('Opgaven er allerede lavet.')
        texts = self._book(next(other['pages'] for other in block['steps'] if other['kind'] == 'read'))
        if not texts:
            raise ValueError('Bogens tekst kunne ikke læses. Log ind på iBog under Forbindelser.')

        def finish(answer):
            if len(answer['text'].strip()) < 80:
                raise ValueError('Der kom ingen brugbar opgave. Prøv igen.')
            self.store.change(lambda data: step.update(title=answer['title'].strip(), body=answer['text'].strip()))
            return self._answer_day()
        examples = [task for unit in self.pensum.units(block['subject']) for task in self._readable(unit)]
        examples = [dict(title=task['title'], text=text[:1800]) for task in examples[:40] if 200 <= len(text := task.get('text') or self._saved_text(task['url'])) <= 4000][:3]
        return dict(subject=block['subject'], topic=block['title'], minutes=round(block['minutes']*.45), texts=texts, examples=examples), finish

    def _start_school_mark(self, body):
        """All of a step's answers at once. What is not right is asked again on later days."""
        block, step = self._step(body)
        if step['kind'] != 'ask' or not step['items'] or step['marks']:
            raise ValueError('Svarene er allerede rettet.')
        for key, text in (body.get('answers') or {}).items():
            if any(item['id'] == key for item in step['items']):
                step['answers'][key] = str(text)[:ANSWER_CHARS]
        if not any(text.strip() for text in step['answers'].values()):
            raise ValueError('Skriv dit bud først.')
        keys = list(dict.fromkeys(item['unit'] for item in step['items']))
        pages = [page for key in keys for page in self._pages_of(key)]
        questions = [dict(id=item['id'], subject=item['subject'], question=item['question'], expects=item['expects'], student_says=step['answers'].get(item['id'], '')) for item in step['items']]

        def finish(answer):
            marks = {row['id']: {key: _clean(row[key]) for key in ('verdict', 'good', 'missing', 'answer')} for row in answer['marks'] if any(item['id'] == row['id'] for item in step['items'])}
            if len(marks) < len(step['items']):
                raise ValueError('Ikke alle svar blev rettet. Prøv igen.')

            def work(data):
                step['marks'] = marks
                for item in step['items']:
                    right = marks[item['id']]['verdict'] == 'right'
                    # A guess before the reading is no miss: it is there to make the reading stick.
                    if item['id'] != 'recall' and (item.get('point') or step.get('want') != 'before' and (not right or step.get('want') == 'test')):
                        self._point(item, right, block)
            self.store.change(work)
            return self._answer_day()
        return dict(questions=questions, book=self._book(pages)), finish

    def _point(self, item, right, block):
        points = self.school['points']
        ident = item.get('point') or daily._key(item['unit'], item['question'])
        old = points.get(ident)
        points[ident] = dict(old or dict(id=ident, subject=item['subject'], unit=item['unit'], question=item['question'], expects=item['expects']), **{
            key: value for key, value in daily.step(old, right, self.clock()).items() if key in ('box', 'right', 'wrong', 'due', 'last', 'missed')})
        while len(points) > MAX_POINTS:
            points.pop(max(points, key=lambda key: points[key]['due']))

    def _start_school_grade(self, body):
        block, step = self._step(body)
        if step['kind'] != 'task':
            raise ValueError('Her er ingen opgave at rette.')
        text = str(body['text'])[:ANSWER_CHARS].strip() if isinstance(body.get('text'), str) else step['text'].strip()
        if len(text) < 3 and not step['files']:
            raise ValueError('Skriv din besvarelse, eller læg en fil ind.')
        if step['open']:
            raise ValueError('Du har set løsningen til opgaven.')
        folder, files, images = self._folder(), [], []
        for file in step['files']:
            if file.get('picture'):
                images.append(dict(role='elevens arbejde: '+file['name'], image_path=str(folder/file['file'])))
                continue
            try:
                read = str(self.read['file_text'](folder/file['file']) or '')
            except Exception:
                read = ''
            if not read.strip():
                raise ValueError(f'{file["name"]} kunne ikke læses. Prøv at gemme den igen, eller skriv svaret i feltet.')
            files.append(dict(name=file['name'], text=read[:ANSWER_CHARS]))
        wording, pictures = self._own_words(step)
        if not wording:
            raise ValueError('Opgavens tekst kunne ikke læses. Log ind på iBog under Forbindelser.')
        images = [dict(role='figur i opgaven', image_path=path) for path in self.read['figures'](step['url'], pictures)[:6] if not step['made']]+images
        unit = self._unit(block['unit'])
        number = re.search(r'(\d{1,2}\.\d{1,3})', step['title'])
        sections = unit['map'].get(number[1], []) if number else []
        # The theory the task belongs to by the book's own list first, then what was read in the lesson, then the rest of the chapter.
        own = [page for page in unit['pages'] if any(re.match(re.escape(section)+r'(?!\d)', page['title']) for section in sections)]
        read = [page for other in block['steps'] if other['kind'] == 'read' for page in other['pages']]
        rest = [page for page in unit['pages'] if self._saved_text(page['url'])]
        here = [dict(title='Siden, opgaven står på', url=step['url'])] if step.get('part') else []
        pages = list({page['url'] or page['title']: page for page in [*here, *own, *read, *rest]}.values())
        before = step['result']
        handed = _plain(text+' '+' '.join(file['text'] for file in files))

        def finish(answer):
            parts = []
            for part in answer['parts'][:20]:
                row = {key: _clean(part[key]) for key in ('part', 'verdict', 'kind', 'quote', 'why', 'hint')}
                # A place in the answer is only pointed at when it is really there.
                row['quote'] = row['quote'].strip('"”“»« ') if _plain(row['quote'].strip('"”“»« ')) in handed else ''
                parts.append(row)
            if not parts:
                raise ValueError('Rettelsen kunne ikke læses. Prøv igen.')

            def work(data):
                step.update(text=text, tries=step['tries']+1, result=dict(parts=parts, good=_clean(answer['good'])), solution=_clean(answer['solution']))
                kept = self.school['units'].setdefault(block['unit'], dict(read=[], tasks=[], last=''))
                if not step['made'] and step['title'] not in kept['tasks']:
                    kept['tasks'] = [*kept['tasks'], step['title']][-200:]
                if step['tries'] == 1:
                    for row, part in zip(parts, answer['parts']):
                        if row['verdict'] == 'right':
                            continue
                        if row['kind'] != 'none':
                            self.school['kinds'][row['kind']] = self.school['kinds'].get(row['kind'], 0)+1
                        if part['again'].strip():
                            self._point(dict(unit=block['unit'], subject=block['subject'], question=part['again'].strip(), expects=[str(point) for point in part['again_expects']][:4]), False, block)
            self.store.change(work)
            return self._answer_day()
        return dict(subject=block['subject'], task=dict(title=step['title'], text=wording[:14000]), book=self._book(pages), hand_in=text, files=files, images=images,
                    earlier=[{key: part[key] for key in ('part', 'verdict', 'why')} for part in before['parts']] if before else []), finish
