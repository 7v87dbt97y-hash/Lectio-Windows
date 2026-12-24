"""What the study pages read from the app: saved lessons, answers, chats, hand-ins, Træning and the books' saved pages.

Only reads. `app` holds the app's own objects as functions, since the account can change them while it runs:
data() → {'modules': …}, answers() → [item], chats() → [chat], sessions() → {id: session}, assignments() → dict,
books() → [{subject, url, title}], subject(text) → the subject's name, own_subjects() → [name].
"""
import hashlib
import json
import re
from pathlib import Path

from lectio_core.foundation.storage import load_json

_FILE = re.compile(r'(?i)\.(?:pptx?|ppsx?|docx?|pdf|xlsx?|txt|odt|key|pages|rtf|csv)(?:$|[?#])')
MEDIA = re.compile(r'(?i)\.(?:mp4|mov|mp3|m4a|png|jpe?g|gif|webp)(?:$|[?#])')


def stamp(path):
    try:
        found = Path(path).stat()
        return [found.st_mtime_ns, found.st_size]
    except OSError:
        return []


def lesson_text(module):
    return '\n'.join(str(module.get(key) or '') for key in ('note', 'homework_text', 'other_text') if module.get(key))


class StudySources:
    def __init__(self, directory, app):
        self.directory, self.app, self.pages, self.pages_mark = Path(directory), app, [], None
        self.page_tasks = {}

    # ---- the books' saved pages, read once and again when more are saved
    def book_pages(self):
        folder = self.directory/'iBog/visninger'
        mark = stamp(folder)
        if mark != self.pages_mark:
            from lectio_core.books.ibog_discovery import book_root
            subjects = {}
            for book in self.app['books']():
                if book.get('subject') and book.get('url'):
                    subjects.setdefault(book_root(book['url']), []).append(book['subject'])
            pages = []
            for path in folder.glob('*.json'):
                try:
                    page = json.loads(path.read_bytes())
                except (OSError, ValueError):
                    continue
                text = str(page.get('text') or '')
                if text.strip() and page.get('url'):
                    names = subjects.get(book_root(page['url']), [])
                    # A guide shared by many subjects says nothing about which one a page belongs to.
                    pages.append(dict(url=page['url'], title=str(page.get('title') or ''), book=str(page.get('book') or ''), text=text, low=text.casefold(),
                                      subject=names[0] if len(names) == 1 else self._main(names, page)))
            self.pages, self.pages_mark = pages, mark
        return self.pages

    @staticmethod
    def _main(names, page):
        """A book on several shelves: the subject its own title names, else none."""
        title = str(page.get('book') or '').casefold()
        return next((name for name in names if name.casefold()[:6] in title), '')

    def open_book(self, url):
        """Only a page the app has saved is opened, never an address the page makes up."""
        if not any(page['url'] == url for page in self.book_pages()):
            raise ValueError('Siden findes ikke blandt de gemte bogsider.')
        self.app['open_book'](url)

    def term_page(self, names):
        """The saved book page these terms are from: at least two of them and most of them stand on it."""
        words = [name.casefold() for name in names if len(name) > 2]
        best, score = None, 0
        for page in self.book_pages() if len(words) >= 2 else []:
            hits = sum(word in page['low'] for word in words) if page['subject'] else 0
            if hits > score:
                best, score = page, hits
        return dict(subject=best['subject'], url=best['url'], title=best['title']) if best and score >= max(2, len(words)*.6) else None

    # ---- the daily round
    def summaries(self):
        found = {}
        for name in ('book-summaries.json', 'presentation-summaries.json'):
            for key, value in load_json(self.directory/name, {}).items():
                if isinstance(value, dict):
                    found[key] = dict(key_terms=value.get('key_terms') or value.get('glossary') or [])
        return {key: value for key, value in found.items() if all(isinstance(row, dict) for row in value['key_terms'])}

    def course_texts(self, subject):
        """The read sources of the subject's newest course: books' pages and the teacher's files."""
        rows = [course for course in self._courses() if course.get('subject') == subject and course.get('sources')]
        rows.sort(key=lambda course: str(course.get('start') or ''), reverse=True)
        return [dict(title=str(source.get('title') or ''), text=str(source['text'])) for source in (rows[0]['sources'] if rows else []) if len(str(source.get('text') or '')) > 300]

    def course_subjects(self):
        return sorted({course['subject'] for course in self._courses() if course.get('subject') and self.course_texts(course['subject'])})

    def _courses(self):
        saved = load_json(self.directory/'training-topics.json', {})
        return [course for course in (saved.get('courses') or {}).values() if isinstance(course, dict)]

    # ---- Skoledag
    def page_text(self, url):
        page = next((page for page in self.book_pages() if page['url'] == url), None) if url else None
        return page['text'] if page else ''

    def tasks_on(self, url):
        """(the tasks that stand on a saved book page, the tasks it lists with links); read again when the page is saved again."""
        from lectio_core.study.school_tasks import listed_tasks, page_tasks, with_names
        path = self.directory/'iBog/visninger'/(hashlib.sha256(str(url).encode()).hexdigest()+'.json')
        try:
            mark = path.stat().st_mtime_ns
        except OSError:
            return [], []
        kept = self.page_tasks.get(url)
        if not kept or kept[0] != mark:
            view = load_json(path, {})
            kept = self.page_tasks[url] = (mark, page_tasks(with_names(view.get('html'), view.get('text')), str(view.get('title') or '').split(' | ')[0]), listed_tasks(view.get('html')))
        return kept[1], kept[2]

    def quizzes_on(self, url):
        """The names of a saved book page's quizzes, in its order."""
        from lectio_core.books.book_quizzes import quiz_names
        page = next((page for page in self.book_pages() if page['url'] == url), None) if url else None
        return quiz_names(page['text'], page['title'].split(' | ')[0].strip()) if page and ' quiz' in page['low'] else []

    def quiz(self, url, number, fetch=False):
        """{questions, left, about} of one quiz on a page, with the keys; None when it has not been fetched and fetch is off."""
        from lectio_core.books.book_quizzes import clean_name
        from lectio_core.study import school_quiz
        rows, names = self.app['quizzes'](url, fetch), self.quizzes_on(url)
        title = next((page['title'].split(' | ')[0].strip() for page in self.book_pages() if page['url'] == url), '')
        if rows is None:
            return None
        # The page's own order when it can be trusted, else the name (a long page is only read in part).
        row = rows[number] if number < len(rows) and (len(rows) == len(names) or len(rows) == 12) else None
        if not row and names[number:]:
            same = [row for row in rows if (name := clean_name(row['title']).casefold()) and re.sub(r' \(\d+\)$', '', names[number]).casefold() in (name, name+': '+title.casefold())]
            row = same[0] if len(same) == 1 else None
        made, left = school_quiz.questions(row['quiz'], self.app['quiz_picture']) if row else ([], 0)
        return dict(questions=made, left=left, about=school_quiz.about(row['quiz']) if row else '')

    # ---- answers and lessons
    def answers(self):
        rows = []
        for item in self.app['answers']():
            text = str(item.get('answer') or '')
            if item.get('status') != 'deleted' and len(text) > 200:
                rows.append(dict(id=item['id'], title=str(item.get('title') or ''), subject=str(item.get('subject') or ''), updated=str(item.get('updated') or ''),
                                 url=str((item.get('payload') or {}).get('url') or ''), answer=text))
        return sorted(rows, key=lambda row: row['updated'], reverse=True)

    def modules(self):
        return self.app['data']().get('modules', [])

    # ---- the exam plan
    def topics(self, subject):
        """The courses the subject's teams have had: Lectio's saved study plans for every year and the courses read for Træning."""
        rows = {}
        for path in sorted((self.directory/'Studieplan-år').glob('*.json')):
            for section in load_json(path, {}).get('sections') or []:
                if self.app['subject'](str(section.get('title') or '')) != subject:
                    continue
                for table in section.get('tables') or []:
                    for row in table.get('rows') or []:
                        cells = row.get('cells') or []
                        link = next((link for cell in cells for link in cell.get('links') or []), {})
                        phase = re.search(r'phaseid=(\d+)', str(link.get('url') or ''))
                        title = str(cells[0].get('text') or '').strip() if cells else ''
                        if phase and title:
                            dates = re.findall(r'(\d{1,2})/(\d{1,2})-(\d{2,4})', str(cells[-1].get('text') or ''))
                            days = [f'{int(year)+2000 if len(year) == 2 else year}-{int(month):02d}-{int(day):02d}' for day, month, year in dates]
                            rows['phase-'+phase[1]] = dict(id='phase-'+phase[1], title=title, start=days[0] if days else '', end=days[-1] if days else '')
        for course in self._courses():
            if course.get('subject') == subject and course.get('title'):
                rows[course['key']] = dict(id=course['key'], title=course['title'], start=str(course.get('start') or ''), end=str(course.get('end') or ''))
        return sorted(rows.values(), key=lambda row: row['start'])

    # ---- search in everything
    def groups(self):
        subject = self.app['subject']
        named = lambda module: str(module.get('subject') or '') or subject(str(module.get('title') or ''))

        def lessons():
            seen = set()
            for module in self.modules():
                url, title = str(module.get('url') or ''), str(module.get('title') or '')
                if not url or url in seen:
                    continue
                seen.add(url)
                day = str(module.get('module_date') or '')
                links = [link for link in module.get('links') or [] if link.get('title')]
                yield 'module', title, named(module), day, lesson_text(module)+'\n'+'\n'.join(str(link['title']) for link in links), dict(url=url, title=title)
                for link in links:
                    address = str(link.get('url') or '')
                    if link.get('text') and not MEDIA.search(address) and (link.get('source_file') or _FILE.search(address)):
                        yield 'file', str(link['title']), named(module), day, link['text'], dict(url=url, title=title, file=str(link['title']))

        def answers():
            for row in self.answers():
                yield 'answer', row['title'], row['subject'], row['updated'][:10], row['answer'], dict(url=row['url'], title=row['title'], answer=row['id'])

        def chats():
            for chat in self.app['chats']():
                for message in chat.get('messages') or []:
                    text = str(message.get('content') or '')
                    if text.strip():
                        yield ('chat', str(chat.get('title') or ''), subject(str(chat.get('title') or '')), str(message.get('created') or '')[:10],
                               text, dict(url=str(chat.get('url') or ''), title=str(chat.get('title') or '')))

        def training():
            for session in list(self.app['sessions']().values()):
                text = '\n'.join(str(message.get('content') or '') for message in session.get('messages') or [])
                if text.strip():
                    yield 'training', str(session.get('title') or ''), str(session.get('subject') or ''), str(session.get('updated') or '')[:10], text, dict(session=session['id'])

        def assignments():
            data, seen = self.app['assignments'](), set()
            for listing in (data.get('lists') or {}).values():
                for item in listing.get('items') or []:
                    if item.get('id') in seen:
                        continue
                    seen.add(item.get('id'))
                    text = '\n'.join(str(item.get(key) or '') for key in ('note', 'student_note'))
                    yield 'assignment', str(item.get('title') or ''), subject(str(item.get('subject') or '')), str(item.get('deadline_iso') or '')[:10], text, dict(assignment=str(item.get('id')))

        def books():
            seen = set()  # one page can be saved under two addresses
            for page in self.book_pages():
                key = (page['title'], page['book'], hash(page['text']))
                if key in seen:
                    continue
                seen.add(key)
                yield 'book', page['title'], page['book'], '', page['text'], dict(book=page['url'])
        at = lambda name: lambda: stamp(self.directory/name)
        return {'modul': (at('data.json'), lessons), 'svar': (at('answers.json'), answers), 'chat': (at('module-chats.json'), chats),
                'traening': (at('training.json'), training), 'aflevering': (at('opgaver/oversigt.json'), assignments), 'bog': (at('iBog/visninger'), books)}

    def reader(self):
        return dict(subject=self.app['subject'], training=self.app['sessions'], training_mark=lambda: stamp(self.directory/'training.json'),
                    summaries=self.summaries, summaries_mark=lambda: [stamp(self.directory/name) for name in ('book-summaries.json', 'presentation-summaries.json', 'iBog/visninger')],
                    term_page=self.term_page, page_count=lambda: len(self.book_pages()), answers=self.answers, modules=self.modules, assignments=self.app['assignments'], topics=self.topics,
                    subjects=self.app['own_subjects'], course_texts=self.course_texts, course_subjects=self.course_subjects, open_book=self.open_book,
                    shelf=self.app['books'], book_pages=self.book_pages, courses=self._courses, page_text=self.page_text, tasks_on=self.tasks_on, quizzes_on=self.quizzes_on, quiz=self.quiz, folder=lambda: self.directory/'Skoledag',
                    **{name: self.app[name] for name in ('reading', 'figures', 'file_text', 'chapter') if name in self.app})
