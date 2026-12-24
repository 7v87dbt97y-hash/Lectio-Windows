"""Behind /api/study: one door to the daily round, the questions, the exam plan, the comments and the search."""
import copy
import hashlib
import json
import re
import secrets
import threading
from collections import OrderedDict

from lectio_core.study import daily, news, plan, teacher
from lectio_core.study.ai_jobs import StudyJobs
from lectio_core.study.school import SchoolDay
from lectio_core.study.store import StudyStore, today

SOURCE_CHARS = 16000
ANSWER_CHARS = 24000


class StudyPages(SchoolDay):
    """Reads the app's data through `read`, a dict of functions, and never writes to any of it."""

    def __init__(self, directory, ai, runner, read, search, notify, clock=today):
        self.store, self.read, self.search_index, self.clock = StudyStore(directory), read, search, clock
        self.jobs = StudyJobs(ai, runner)
        self.news = news.AssignmentNews(self.store, notify, read['subject'])
        self.lock, self.kept = threading.RLock(), OrderedDict()

    def close(self):
        self.jobs.close()
        self.search_index.close()

    # ---- the daily round
    def cards(self):
        """All cards, made again only when what they are made from has changed."""
        mark = json.dumps([self.read['training_mark'](), self.read['summaries_mark'](), len(self.store.data['made'])])
        with self.lock:
            if self.kept.get('mark') != mark:
                cards = daily.terms(self.read['summaries'](), self._place)
                cards.update({card['id']: card for card in copy.deepcopy(self.store.data['made'])})
                cards.update(daily.mistakes(self.read['training']()))
                self.kept.update(mark=mark, cards=cards)
                if self.kept.pop('places', False):
                    self.store.save()
            return self.kept['cards']

    def _place(self, key, names):
        """The book page a summary is of: found once by its terms and remembered. One that was not found is looked for
        again when a good many more book pages have been saved."""
        known, pages = self.store.data['terms'], self.read['page_count']()
        if key not in known or ('pages' in known[key] and pages >= known[key]['pages']+40):
            known[key] = self.read['term_page'](names) or dict(pages=pages)
            self.kept['places'] = True
        return known[key] if known[key].get('subject') else None

    def _daily(self):
        cards, states, now = self.cards(), self.store.data['cards'], self.clock()
        return dict(due=daily.waiting(cards, states, now), cards=len(cards), today=int(self.store.data['days'].get(now.isoformat(), 0)),
                    week=daily.week(self.store.data['days'], now), subjects=[row for row in daily.subjects(cards, states, now) if row['seen'] or row['subject'] in self.read['subjects']()])

    def op_round(self, body):
        chosen = daily.pick(self.cards(), self.store.data['cards'], self.clock(), str(body.get('subject') or ''), current=self.read['subjects']())
        return dict(cards=[daily.shown(card) for card in chosen])

    def _card(self, body):
        card = self.cards().get(str(body.get('card') or ''))
        if not card:
            raise ValueError('Spørgsmålet findes ikke længere.')
        return card

    def op_hint(self, body):
        return dict(hint=self._card(body).get('hint', ''))

    def op_answer(self, body):
        card, now = self._card(body), self.clock()
        given = body.get('given')
        if not isinstance(given, str) or not given.strip() or len(given) > 400:
            raise ValueError('Skriv eller vælg et svar.')
        verdict = daily.same_answer(card, given)

        def work(data):
            state = data['cards'][card['id']] = daily.step(data['cards'].get(card['id']), verdict != 'wrong', now)
            data['days'][now.isoformat()] = int(data['days'].get(now.isoformat(), 0))+1
            for day in sorted(data['days'])[:-400]:
                data['days'].pop(day)
            return state
        state = self.store.change(work)
        return dict(verdict=verdict, answer=card['answer'], hint=card.get('hint', ''), why=card.get('why', ''), days=(daily.parsed(state['due'])-now).days, url=card.get('url', ''))

    # ---- questions to an answer
    def op_answers(self, body):
        kept = self.store.data['defended']
        return dict(answers=[dict({key: row[key] for key in ('id', 'title', 'subject', 'updated', 'url')},
                                  said=sum(1 for item in (kept.get(row['id']) or {}).get('questions', []) if item.get('verdict'))) for row in self.read['answers']()])

    def _answer(self, ident):
        row = next((row for row in self.read['answers']() if row['id'] == ident), None)
        if not row:
            raise ValueError('Besvarelsen findes ikke længere.')
        return row

    def op_defended(self, body):
        """The questions asked, unless the answer has been written again since."""
        row = self._answer(str(body.get('answer') or ''))
        kept = self.store.data['defended'].get(row['id'])
        return dict(questions=self._questions(kept) if kept and kept['mark'] == self._mark(row['answer']) else [])

    @staticmethod
    def _mark(text):
        return hashlib.sha256(text.encode()).hexdigest()[:16]

    @staticmethod
    def _questions(kept):
        return [{key: item.get(key, '') for key in ('id', 'question', 'place', 'said', 'verdict', 'good', 'missing', 'say')} for item in kept['questions']]

    def _start_ask(self, body):
        row = self._answer(str(body.get('answer') or ''))
        plain = lambda text: ' '.join(str(text).split())

        def finish(answer):
            questions = [dict(id=secrets.token_hex(6), question=item['question'].strip(), place=item['place'].strip() if plain(item['place']) in plain(row['answer']) else '',
                              expects=[str(point) for point in item['expects']][:4]) for item in answer['questions'] if item['question'].strip()][:3]
            if not questions:
                raise ValueError('Der kom ingen spørgsmål. Prøv igen.')
            kept = dict(mark=self._mark(row['answer']), questions=questions)

            def work(data):
                data['defended'].pop(row['id'], None)
                data['defended'][row['id']] = kept
                while len(data['defended']) > 60:
                    data['defended'].pop(next(iter(data['defended'])))
            self.store.change(work)
            return dict(questions=self._questions(kept))
        return dict(subject=row['subject'], title=row['title'], answer=row['answer'][:ANSWER_CHARS]), finish

    def _start_judge(self, body):
        ident, wanted, said = str(body.get('answer') or ''), str(body.get('question') or ''), str(body.get('said') or '').strip()
        row, kept = self._answer(ident), self.store.data['defended'].get(ident) or {}
        item = next((item for item in kept.get('questions', []) if item['id'] == wanted), None)
        if not item:
            raise ValueError('Spørgsmålet findes ikke længere. Få nye spørgsmål.')
        if not 3 <= len(said) <= 4000:
            raise ValueError('Skriv eller sig dit svar først.')

        def finish(answer):
            result = {key: str(answer[key]).strip() for key in ('verdict', 'good', 'missing', 'say')}

            def work(data):
                for each in (data['defended'].get(ident) or {}).get('questions', []):
                    if each['id'] == wanted:
                        each.update(result, said=said)
            self.store.change(work)
            return dict(result, question=wanted)
        return dict(subject=row['subject'], question=item['question'], expects=item['expects'], place=item['place'], answer=row['answer'][:ANSWER_CHARS], student_says=said), finish

    # ---- the exam plan
    def op_plan(self, body):
        data, now = self.store.data, self.clock()
        strength = {row['subject']: row for row in daily.subjects(self.cards(), data['cards'], now)}
        exams = []
        for exam in sorted(data['exams'], key=lambda exam: exam['date']):
            topics = self.read['topics'](exam['subject'])
            levels = {topic['id']: data['topics'].get(topic['id'], '') for topic in topics}
            cards = strength.get(exam['subject'], {})
            exams.append(dict(exam, topics=topics, levels=levels, weeks=plan.lay_out(exam, topics, levels, now), days=(daily.parsed(exam['date'])-now).days,
                              done=data['done'].get(exam['id'], []), cards=cards.get('cards', 0), due=cards.get('due', 0)))
        return dict(exams=exams, subjects=self.read['subjects'](), today=now.isoformat())

    def op_exam(self, body):
        subject, when, kind = str(body.get('subject') or ''), daily.parsed(body.get('date')), str(body.get('kind') or '')
        if subject not in self.read['subjects']():
            raise ValueError('Vælg et fag.')
        if not when or when < self.clock():
            raise ValueError('Vælg en dato, der ikke er gået.')
        if kind not in ('mundtlig', 'skriftlig'):
            raise ValueError('Vælg mundtlig eller skriftlig.')
        self.store.change(lambda data: data['exams'].append(dict(id=secrets.token_hex(6), subject=subject, date=when.isoformat(), kind=kind)))
        return self.op_plan(body)

    def op_exam_remove(self, body):
        def work(data):
            data['exams'] = [exam for exam in data['exams'] if exam['id'] != body.get('exam')]
            data['done'].pop(str(body.get('exam')), None)
        self.store.change(work)
        return self.op_plan(body)

    def op_level(self, body):
        if body.get('level') not in ('', 'hard', 'unsure', 'good'):
            raise ValueError('Ukendt valg.')
        self.store.change(lambda data: data['topics'].update({str(body.get('topic'))[:80]: body['level']}))
        return self.op_plan(body)

    def op_done(self, body):
        mark = str(body.get('item') or '')[:120]

        def work(data):
            done = data['done'].setdefault(str(body.get('exam'))[:40], [])
            done.remove(mark) if mark in done else done.append(mark)
        self.store.change(work)
        return self.op_plan(body)

    # ---- the teachers' comments
    def _comments(self, subject=''):
        return [row for row in teacher.comments(self.read['assignments'](), self.read['subject']) if not subject or row['subject'] == subject]

    @staticmethod
    def _comment_mark(rows):
        return hashlib.sha256(json.dumps([[row['assignment'], row['text']] for row in rows]).encode()).hexdigest()[:16]

    def op_teacher(self, body):
        rows, coming, by = self._comments(), teacher.coming(self.read['assignments'](), self.read['subject'], self.clock()), OrderedDict()
        for row in rows:
            by.setdefault(row['subject'], []).append(row)
        subjects = []
        for name, own in by.items():
            kept = self.store.data['patterns'].get(name) or {}
            subjects.append(dict(subject=name, comments=own, telling=sum(row['telling'] for row in own), next=next((row for row in coming if row['subject'] == name), None),
                                 patterns=kept.get('patterns', []), stale=bool(kept) and kept.get('mark') != self._comment_mark(own)))
        subjects.sort(key=lambda row: (row['next'] is None, (row['next'] or {}).get('deadline_iso', ''), -row['telling']))
        return dict(subjects=subjects, coming=coming[:8])

    def _start_patterns(self, body):
        subject = str(body.get('subject') or '')
        rows, own = [row for row in self._comments(subject) if row['telling']], self._comments(subject)
        if not subject or not rows:
            raise ValueError('Der er ingen kommentarer med indhold i faget endnu.')

        def finish(answer):
            patterns = [dict(pattern, id=str(index+1)) for index, pattern in enumerate(teacher.proven(answer['patterns'], rows)[:6])]
            if not patterns:
                raise ValueError('Der kunne ikke findes noget sikkert i kommentarerne. Prøv igen.')
            self.store.change(lambda data: data['patterns'].update({subject: dict(mark=self._comment_mark(own), patterns=patterns)}))
            return dict(patterns=patterns)
        return dict(subject=subject, comments=[{key: row[key] for key in ('id', 'title', 'date', 'text')} for row in rows[:30]]), finish

    def _start_check(self, body):
        subject, text = str(body.get('subject') or ''), str(body.get('text') or '').strip()
        points = [pattern for pattern in (self.store.data['patterns'].get(subject) or {}).get('patterns', [])]
        if not points:
            raise ValueError('Find først det, der går igen.')
        if not 80 <= len(text) <= 60000:
            raise ValueError('Sæt den tekst ind, du vil aflevere (mindst et par sætninger).')
        plain = lambda value: ' '.join(str(value).casefold().split())

        def finish(answer):
            by = {str(item['id']): item for item in answer['items']}
            rows = [dict(point=point['point'], status=by[point['id']]['status'], why=by[point['id']]['why'].strip(),
                         where=by[point['id']]['where'].strip() if plain(by[point['id']]['where']) in plain(text) else '') for point in points if point['id'] in by]
            if not rows:
                raise ValueError('Tjekket kunne ikke læses. Prøv igen.')
            return dict(items=rows)
        return dict(subject=subject, points=[{key: point[key] for key in ('id', 'point', 'do', 'good')} for point in points], text=text[:60000]), finish

    # ---- new cards from the current course
    def _start_cards(self, body):
        subject = str(body.get('subject') or '')
        sources, room = [], SOURCE_CHARS
        for source in self.read['course_texts'](subject):
            if room <= 400:
                break
            sources.append(dict(title=source['title'], text=source['text'][:min(room, 5000)]))
            room -= len(sources[-1]['text'])
        if not sources:
            raise ValueError('Der er ingen læst tekst til det aktuelle forløb i faget endnu.')
        titles = {source['title'] for source in sources}

        def finish(answer):
            made = []
            for item in answer['cards']:
                options = list(dict.fromkeys(option.strip() for option in item['options'] if option.strip()))
                if len(options) == 4 and item['answer'].strip() in options and item['question'].strip():
                    made.append(dict(id=daily._key(subject, item['question']), subject=subject, kind='choice', prompt=item['question'].strip(), sentence='', options=options,
                                     answer=item['answer'].strip(), hint='', why=item['why'].strip(), source=item['source'] if item['source'] in titles else '', misses=0,
                                     when=self.clock().isoformat()))
            if not made:
                raise ValueError('Der kom ingen brugbare spørgsmål. Prøv igen.')
            ids = {card['id'] for card in made}
            self.store.change(lambda data: data.update(made=([card for card in data['made'] if card['id'] not in ids]+made)[-600:]))
            with self.lock:
                self.kept.pop('mark', None)
            return dict(made=len(made))
        return dict(subject=subject, sources=sources, have=[card['prompt'] for card in self.store.data['made'] if card['subject'] == subject][-40:]), finish

    # ---- the rest
    def op_overview(self, body):
        return dict(daily=self._daily(), course_subjects=self.read['course_subjects']())

    def op_news(self, body):
        """The hand-ins that have turned up and are not due yet (Opgaver marks the latest of them)."""
        now = self.clock().isoformat()
        return dict(news=[row for row in (self.store.data['assignments'] or {}).get('news', []) if row['deadline_iso'][:10] >= now])

    def _again(self):
        rows = news.answered_before(self.read['answers'](), self.read['modules']())
        with self.lock:
            self.kept['again'] = {row['url']: row['part'] for row in rows}
        return [{key: value for key, value in row.items() if key != 'part'} for row in rows]

    def op_again(self, body):
        """The exercises that stand in several lessons (Lektier), or with an address the answer already written to one."""
        if not body.get('url'):
            return dict(again=self._again())
        if 'again' not in self.kept:
            self._again()
        return dict(part=self.kept['again'].get(str(body.get('url') or ''), ''))

    def op_notices(self, body):
        if 'on' in body:
            self.store.change(lambda data: data.update(notices=body['on'] is True))
        return dict(notices=bool(self.store.data['notices']))

    def op_search(self, body):
        text, kind = str(body.get('text') or '')[:200], str(body.get('kind') or '')
        self.search_index.refresh()
        return self.search_index.search(text, kind if re.fullmatch('[a-z]{0,20}', kind) else '')

    def op_open_book(self, body):
        self.read['open_book'](str(body.get('url') or ''))
        return dict(ok=True)

    def op_status(self, body):
        return self.jobs.snapshot(body)

    def op_cancel(self, body):
        return self.jobs.cancel(body)

    def op_start(self, body):
        work = {'ask': self._start_ask, 'judge': self._start_judge, 'patterns': self._start_patterns, 'check': self._start_check, 'cards': self._start_cards,
                'school-questions': self._start_school_questions, 'school-mark': self._start_school_mark, 'school-grade': self._start_school_grade,
                'school-task': self._start_school_task}.get(str(body.get('kind')))
        if not work:
            raise ValueError('Ukendt arbejde.')
        context, finish = work(body)
        return self.jobs.start(body.get('client_id'), body['kind'], context, finish)

    def handle(self, body):
        work = getattr(self, 'op_'+str(body.get('operation') or 'overview').replace('-', '_'), None)
        if not work:
            raise ValueError('Ukendt handling.')
        return work(body)
