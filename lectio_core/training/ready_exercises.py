"""The first exercise of a training made beforehand (24.12.2026, asked for): a row of exercises opens with one that is there
already, on every level, so the student does not wait for it.

What is made is kept in the account's own folder (training-ready.json) until it is used. An exercise that was opened but
never answered is given again the next time; once it is answered a new one is made in its place, in the background.

Two ways of making them, both with the prompts and the checks Træning has already:
- a batch: one AI call (the model Træning starts on; the background's small one checks the keys. Measured 24.12.2026 on five
  levels: Sonnet 5.6 12-36 s and natural sentences, Haiku 5.5 20-82 s and stiff ones) makes one exercise for each level of ONE topic (the exercises the app checks itself). A row on several
  topics takes its first exercise from one of them and the next ones from others, so any choice of topics is covered.
- an opening: the tutor's own first turn, played in a store of its own in a temporary folder. For what a batch does not make:
  writing, tests, a quiz, a case and the other cards on the start page.

The work never stands in the way of the student: one call at a time, only while nothing else in Træning asks the AI, at most
MAX_DAY a day, and what this student trains comes first. A row on the student's own mistakes, a forløb, an exam set and a spoken
exam are not made beforehand: they hang on what was just written or said, or have their tasks already.
"""
import copy
import hashlib
import json
import random
import secrets
import tempfile
import threading
import time
from datetime import date, datetime, timedelta

from lectio_core.foundation.storage import atomic_json, load_json
from lectio_core.training import spanish_tenses, training_books, word_drills, word_store

FILE = 'training-ready.json'
LEVELS = (1, 2, 3, 4, 5)
BATCH_MODES = ('grammar', 'vocab', 'calc', 'concepts')
BATCH_FORMS = ('', 'fill', 'choice', 'match', 'order')
OPEN_MODES = ('quiz', 'practice', 'models', 'discuss', 'bilag', 'text', 'writing', 'calc', 'concepts')
MAX_DAY = 40             # AI calls for exercises a day; one replaced after use counts too
MAX_STARTS = 40          # of the student's latest choices that are remembered
DEEP = 2                 # exercises kept for what the student has chosen before; one for everything else
FOLLOWERS = 2            # exercises of the other topics picked that wait behind the first
MAX_USED = 12            # used exercises of a topic that a new one must differ from
SCHOOL_DAYS = 14         # days an opening on what the class works with stays fresh
MAX_TRIES = 3            # of one that does not succeed, a day
IDLE_WAIT = 4
OPEN_WAIT = 60           # seconds after the app has opened, so its start is not slowed down
MAX_WAIT = 900           # seconds the background waits for Træning to be quiet before it gives up until next time
MAX_SOURCE = 2500
MAX_WORD_LINES = 12     # sentences whose words are explained in one call
MAX_CALL_WORDS = 60
MAX_DAY_WORDS = 60       # calls for words a day, beside MAX_DAY
MAX_COMMON = 1600        # of the subject material's own common words
LIST = 40                # of them in one call

RULE = '''FØRSTE ØVELSE PÅ HVERT NIVEAU: context.queue.levels findes. Øvelserne er ikke en række, men hver sin trænings første
øvelse, som gemmes, til eleven vælger niveauet. Lav præcis én øvelse for hvert punkt i levels, i listens rækkefølge: øvelse
nummer n er på niveauet i punkt n, og forskellen på niveauerne skal kunne mærkes. Der er ingen tidligere svar at bygge på.
Hver øvelse handler om emnet i context.drill.topics, har sin egen situation og sit eget ordforråd, og må ikke ligne de andre
eller dem i context.queue.avoid. Er context.drill.kind "mixed", så skift også mellem slags øvelser.'''


def short(item):
    exercise = item.get('exercise') if isinstance(item.get('exercise'), dict) else {}
    return ' '.join([str(item.get('content') or '')[:160]] + [str(line) for line in exercise.get('left') or []] + [str(option) for option in item.get('options') or []])[:300]


def card_form(item):
    """The kind of exercise an item is, by the names of a row kept to one form."""
    return str((item.get('exercise') or {}).get('kind') or '') or 'choice'


def bare(drill):
    """A choice without its level: what the exercises on every level have in common."""
    return {key: copy.deepcopy(value) for key, value in (drill or {}).items() if key not in ('level', 'mistakes')}


def together(drill):
    """True for a row whose topics belong in one exercise: kinds of word in one text, tenses told apart."""
    return bool(drill.get('bend') or drill.get('compare'))


def batched(mode, drill):
    """Whether a batch makes this row's exercises: those the app checks itself."""
    return (isinstance(drill, dict) and mode in BATCH_MODES and drill.get('kind') != 'test' and drill.get('form', '') in BATCH_FORMS
            and not drill.get('mistakes') and bool(drill.get('topics')))


def key_of(subject, mode, drill, topic, level):
    """One place in the store: a topic (or the topics together) of a skill on a level, as it was chosen."""
    return json.dumps([subject, mode, topic, level, {key: value for key, value in sorted(bare(drill).items()) if key != 'topics' and value}], ensure_ascii=False, sort_keys=True)


def topics_of(drill):
    return [' + '.join(drill['topics'])] if together(drill) else list(drill['topics'])


def opening_key(subject, mode, drill, message):
    return json.dumps([subject, mode, '=', (dict(bare(drill), level=drill.get('level')) if drill else message)], ensure_ascii=False, sort_keys=True)


def alone(mode, drill):
    """The drills an opening is made for: a writing row on several topics takes its first exercise from one of them."""
    if mode == 'writing' and drill.get('kind') != 'test' and not together(drill):
        return [dict(drill, topics=[topic]) for topic in drill['topics']]
    return [drill]


def valid(value):
    return isinstance(value, dict) and all(isinstance(value.get(name), dict) for name in ('items', 'used', 'out', 'catalogue')) and isinstance(value.get('starts'), list)


class ReadyExercises:
    def __init__(self, store, directory, *, start=None, idle_wait=IDLE_WAIT, today=None):
        self.store = store
        self.path = directory / FILE
        self.start = start or (lambda target: threading.Thread(target=target, daemon=True, name='training-ready').start())
        self.idle_wait = idle_wait
        self.today = today or (lambda: date.today().isoformat())
        self.running = False
        self.awake = False   # nothing is made before the page has told what there is to train
        self.job = None
        self.failed = {}
        self._common = None
        # Told before (another day): the app goes on by itself a little after it has opened.
        self.data = load_json(self.path, dict(items={}, used={}, out={}, catalogue={}, starts=[], day='', made=0), validator=valid)
        if self.data['catalogue'].get('subjects'):
            timer = threading.Timer(OPEN_WAIT, self._wake)
            timer.daemon = True
            timer.start()

    def _wake(self):
        self.awake = True
        self.kick()

    # What the student chooses -----------------------------------------------------------------------------------------
    def open(self, session, message, page_line):
        """The first exercise for a conversation that opens: (message fields, the exercises behind it, what the conversation
        keeps), or None when none is made. Called with the store's lock held."""
        subject, mode, drill = session.get('subject'), session.get('mode'), session.get('drill')
        if session.get('exam_set') or session.get('topic') or session.get('similar') or session.get('picture') or (drill or {}).get('mistakes'):
            return None
        if not drill and (not page_line or mode not in OPEN_MODES):
            return None
        self._remember(subject, mode, drill, message)
        self._settle()
        if batched(mode, drill):
            keys = [key_of(subject, mode, drill, topic, drill['level']) for topic in topics_of(drill)]
            # Kept to one kind of exercise: those made for a mixed row that are of that kind will do too.
            mixed = [key_of(subject, mode, dict(drill, kind='mixed', form=''), topic, drill['level']) for topic in topics_of(drill)] if drill.get('form') and not together(drill) else []
            random.shuffle(keys)
            taken = self._take(session['id'], keys, 1 + FOLLOWERS) or self._take(session['id'], mixed, 1, lambda item: card_form(item) == drill['form'])
        else:
            keys = [opening_key(subject, mode, one, message) for one in alone(mode, drill)] if drill else [opening_key(subject, mode, None, message)]
            random.shuffle(keys)
            taken = self._take(session['id'], keys, 1)
        if not taken:
            return None
        self._save()
        return taken[0]['item'], [entry['item'] for entry in taken[1:]], taken[0].get('keeps') or {}

    def answered(self, session):
        """The conversation goes on: its first exercise is used, and a new one is made in its place. Called with the store's
        lock held, when a conversation gets its second message from the student."""
        first = next((message for message in session.get('messages') or [] if message.get('role') == 'assistant'), None)
        if not first or not first.get('ready'):
            return
        # Opened in two conversations, it and those behind it wait in the row again: they are gone from there too.
        seen = {short(item) for item in [first] + list(session.get('queue') or [])}
        for key, row in self.data['items'].items():
            if any(short(entry['item']) in seen for entry in row):
                self.data['items'][key] = [entry for entry in row if short(entry['item']) not in seen]
        self.data['out'].pop(session.get('id'), None)
        self._save()
        self.kick()

    def _take(self, ident, keys, count, fits=lambda item: True):
        taken = []
        # The exercise that was opened and never answered comes again first.
        for key in keys + keys:
            if len(taken) >= count:
                break
            row = self.data['items'].get(key) or []
            stamp = self._stamp(key)
            at = next((n for n, entry in enumerate(row) if entry.get('stamp') == stamp and fits(entry['item']) and not self._old(entry)), None)
            if at is None:
                continue
            entry = row.pop(at)
            taken.append(dict(entry, key=key))
            used = self.data['used'].setdefault(key, [])
            if short(entry['item']) not in used:
                used.append(short(entry['item']))
            del used[:-MAX_USED]
        if taken:
            self.data['out'][ident] = copy.deepcopy(taken)
        return copy.deepcopy(taken)

    def _settle(self):
        """Exercises given to a conversation that was never answered go back, first in their row."""
        for ident, taken in list(self.data['out'].items()):
            session = self.store.data['sessions'].get(ident)
            if session and sum(1 for message in session.get('messages') or [] if message.get('role') == 'user') > 1:
                self.data['out'].pop(ident)
                continue
            self.data['out'].pop(ident)
            for entry in reversed(taken):
                key = entry.pop('key')
                self.data['items'].setdefault(key, []).insert(0, entry)

    def _old(self, entry):
        return bool(entry.get('until')) and entry['until'] < self.today()

    def _remember(self, subject, mode, drill, message):
        row = dict(subject=subject, mode=mode, drill=copy.deepcopy(drill) if drill else None, message='' if drill else message)
        if self.data['starts'][:1] != [row]:
            self.data['starts'] = [row] + [item for item in self.data['starts'] if item != row][:MAX_STARTS - 1]
            self._save()

    def _known(self):
        """The choices in the conversations from before this was made, the first time."""
        for session in sorted(self.store.data['sessions'].values(), key=lambda session: str(session.get('created') or '')):
            first = next(iter(session.get('messages') or []), None)
            drill = session.get('drill')
            if first is None or any(session.get(name) for name in ('exam_set', 'topic', 'similar', 'picture')) or (drill or {}).get('mistakes') or first.get('voice'):
                continue
            if drill or first.get('page_line') and session.get('mode') in OPEN_MODES:
                row = dict(subject=session['subject'], mode=session['mode'], drill=copy.deepcopy(drill) if drill else None, message='' if drill else first['content'])
                self.data['starts'] = [row] + [item for item in self.data['starts'] if item != row][:MAX_STARTS - 1]

    def catalogue(self, body):
        """The page's own lists: the subjects in the student's order, their topics for each skill, and the start cards' lines."""
        def text(value, limit=200):
            return ' '.join(value.split())[:limit] if isinstance(value, str) else ''
        found = []
        for row in (body.get('subjects') if isinstance(body.get('subjects'), list) else [])[:30]:
            if not isinstance(row, dict) or row.get('subject') not in self.store.subjects:
                continue
            topics = {mode: list(dict.fromkeys(filter(None, (text(topic, 80) for topic in names[:80])))) for mode, names in (row.get('topics') or {}).items()
                      if mode in BATCH_MODES + ('writing',) and isinstance(names, list)} if isinstance(row.get('topics'), dict) else {}
            lines = {mode: text(line) for mode, line in row['lines'].items() if mode in OPEN_MODES and text(line)} if isinstance(row.get('lines'), dict) else {}
            found.append(dict(subject=row['subject'], topics=topics, lines=lines))
        with self.store.lock:
            self.awake = True
            if not self.data['starts']:
                self._known()
            if found and self.data['catalogue'].get('subjects') != found:
                self.data['catalogue'] = dict(subjects=found)
                self._save()
        self.kick()
        return dict(ok=True, ready=sum(len(row) for row in self.data['items'].values()), made_today=self._made())

    # What is to be made ----------------------------------------------------------------------------------------------
    def _wanted(self):
        """The choices to be ready for, the student's own first: (subject, mode, drill or None, message, deep)."""
        for row in self.data['starts']:
            yield row['subject'], row['mode'], row['drill'], row['message'], True
        themes = {}
        for row in self.data['starts']:
            if row['drill']:
                themes.setdefault((row['subject'], row['mode']), row['drill'].get('theme') or '')
        subjects = self.data['catalogue'].get('subjects') or []
        trained = [row['subject'] for row in self.data['starts']]
        for row in sorted(subjects, key=lambda row: -trained.count(row['subject'])):
            for mode, line in row['lines'].items():
                yield row['subject'], mode, None, line, False
            for mode, topics in row['topics'].items():
                theme = themes.get((row['subject'], mode), '')
                for topic in topics:
                    yield row['subject'], mode, dict(topics=[topic], kind='mixed', form='', **(dict(theme='free') if theme == 'free' else {})), '', False

    def next(self):
        """The next thing to make, or None. Called with the store's lock held."""
        if self._made() >= MAX_DAY:
            return None
        # The student's own choices on the level they had, then those on every level and the rest of the lists, and last a
        # second exercise of what the student chooses.
        for turn in range(3):
            deep = turn == 2
            for subject, mode, drill, message, own in self._wanted():
                if subject not in self.store.subjects or turn != 1 and not own or (drill or {}).get('mistakes'):
                    continue
                need = DEEP if deep else 1
                if batched(mode, drill):
                    # The level last chosen first, then the others.
                    for topic in topics_of(drill):
                        levels = [level for level in LEVELS if self._short(key_of(subject, mode, drill, topic, level), need)]
                        if levels:
                            return dict(kind='batch', subject=subject, mode=mode, topic=topic, levels=levels, drill=dict(bare(drill), topics=list(drill['topics']) if together(drill) else [topic]))
                elif drill:
                    for level in sorted(LEVELS, key=lambda level: abs(level - (drill.get('level') or 3)))[:1 if turn == 0 else 5]:
                        for chosen in [] if deep else alone(mode, dict(copy.deepcopy(drill), level=level)):
                            if self._short(opening_key(subject, mode, chosen, ''), 1):
                                return dict(kind='opening', subject=subject, mode=mode, drill=chosen, message='Giv mig den første øvelse.', key=opening_key(subject, mode, chosen, ''))
                elif message and not deep and self._short(opening_key(subject, mode, None, message), 1):
                    return dict(kind='opening', subject=subject, mode=mode, drill=None, message=message, key=opening_key(subject, mode, None, message))
        return None

    def next_words(self):
        with self.store.translator.lock:
            return self._next_words()

    def _next_words(self):
        """Sentences whose words are not explained yet: (subject, lines), or None. First the exercises that wait in the
        conversation open now, then the first exercises, and then the common words of the subject's own material."""
        from lectio_core.training.training_translate import subject_language
        store, known = self.store, self.store.translator.words
        if known is None or self._made('words') >= MAX_DAY_WORDS:
            return None
        chosen = store.data['sessions'].get(store.data.get('selected_session') or '')
        def waiting():
            if chosen:
                for item in chosen.get('queue') or []:
                    yield chosen['subject'], item
            for key, row in self.data['items'].items():
                for entry in row:
                    yield json.loads(key)[0], entry['item']
        wanted, subject, words = [], None, 0
        # (The translator's lock is taken inside the store's, never the other way round.)
        for of, item in waiting():
            if subject and of != subject or not subject_language(of):
                continue
            for line in word_store.lines_of(item):
                missing = known.missing(of, line)
                if not missing or line in wanted or self.failed.get(('words', of, line), 0) >= 2:
                    continue
                if wanted and (words + len(missing) > MAX_CALL_WORDS or len(wanted) >= MAX_WORD_LINES):
                    return subject, wanted
                subject, words = of, words + len(missing)
                wanted.append(line)
        if wanted:
            return subject, wanted
        if 'Spansk' in store.subjects:
            left = [word for word in self._common or [] if not known.alone('Spansk', [word]) and self.failed.get(('words', word), 0) < 2][:LIST]
            if left:
                return 'Spansk', [' / '.join(left)]
        return None

    def _short(self, key, need):
        stamp = self._stamp(key)
        row = [entry for entry in self.data['items'].get(key) or [] if entry.get('stamp') == stamp and not self._old(entry)]
        out = sum(1 for taken in self.data['out'].values() for entry in taken if entry.get('key') == key)
        return len(row) + out < need and self.failed.get(key, 0) < MAX_TRIES

    def _made(self, what='made'):
        return self.data.get(what, 0) if self.data.get('day') == self.today() else 0

    def _count(self, what='made'):
        if self.data.get('day') != self.today():
            self.failed.clear()
        self.data.update({name: self._made(name) + (name == what) for name in ('made', 'words')}, day=self.today())

    def _stamp(self, key):
        """The rules an exercise was made by: made by others, it is not given any longer."""
        from lectio_core.training.training import TRAINING_PROMPT, mode_guide
        from lectio_core.training.training_quick import QUEUE_PROMPT
        parts = json.loads(key)
        subject, mode = parts[:2]
        drill = dict(parts[4], topics=[parts[2]]) if len(parts) > 4 else parts[3] if isinstance(parts[3], dict) else None
        made = (QUEUE_PROMPT + RULE) if len(parts) > 4 else TRAINING_PROMPT
        name = (len(parts) > 4, mode, json.dumps(drill, sort_keys=True))
        kept = self.__dict__.setdefault('_stamps', {})
        if name not in kept:
            kept[name] = hashlib.sha256((made + str(mode_guide(dict(subject=subject, mode=mode, drill=drill), mode) or '')).encode()).hexdigest()[:12]
        return kept[name]

    # The background --------------------------------------------------------------------------------------------------
    def kick(self):
        with self.store.lock:
            if self.running or not self.awake or self.store.closed:
                return
            self.running = True
        try:
            self.start(self._work)
        except Exception:
            self.running = False

    def _quiet(self):
        """Whether nothing else in Træning asks the AI. Called with the lock held."""
        store = self.store
        beside = (store.queue_jobs, store.repair_jobs, store.followup_jobs, store.why_jobs, store.aside_jobs)
        return not any(session.get('busy') for session in store.data['sessions'].values()) and not any(job.get('status') == 'working' for jobs in beside for job in jobs.values())

    def _usable(self):
        from lectio_core.ai.model_fallback import any_usable
        try:
            return bool(self.store.ai.status().get('connected')) and bool(any_usable())
        except Exception:
            return False

    def _work(self):
        if self._common is None and 'Spansk' in self.store.subjects:
            try:
                self._common = word_store.common_words(word_store.material_texts(self.store.directory), 2)[:MAX_COMMON]
            except Exception:
                self._common = []
        waited, turn = 0, True
        try:
            while not self.store.closed and self._usable():
                with self.store.lock:
                    self._settle_answered()
                    quiet = self._quiet()
                    plan, words = None, None
                    if quiet:
                        # The exercises first, and the words of those made after every one of them.
                        turn = not turn
                        words = self.next_words() if turn else None
                        plan = None if words else self.next()
                        words = words or (None if plan else self.next_words())
                    if plan or words:
                        self._count('made' if plan else 'words')
                        self.job = dict(stop=threading.Event(), process=None, status='working')
                if not quiet:
                    if waited >= MAX_WAIT:
                        return
                    waited += max(1, self.idle_wait)
                    time.sleep(self.idle_wait)
                    continue
                if not plan and not words:
                    return
                waited = 0
                if plan:
                    self._make(plan)
                else:
                    self._explain(*words)
        finally:
            self.job = None
            self.running = False

    def _settle_answered(self):
        for ident in list(self.data['out']):
            session = self.store.data['sessions'].get(ident)
            if session and sum(1 for message in session.get('messages') or [] if message.get('role') == 'user') > 1:
                self.data['out'].pop(ident)

    def _make(self, plan):
        began = time.monotonic()
        try:
            made = self._batch(plan) if plan['kind'] == 'batch' else self._opening(plan)
        except Exception as exc:
            made = {}
            if not self.job['stop'].is_set():
                print('Træning: opgaver på forhånd kunne ikke laves: ' + ((str(exc).splitlines() or [type(exc).__name__])[0])[:200], flush=True)
        with self.store.lock:
            if self.store.closed or self.job['stop'].is_set():
                return
            keys = [key_of(plan['subject'], plan['mode'], plan['drill'], plan['topic'], level) for level in plan['levels']] if plan['kind'] == 'batch' else [plan['key']]
            for key in keys:
                if made.get(key):
                    self.failed.pop(key, None)
                    row = [entry for entry in self.data['items'].get(key) or [] if entry.get('stamp') == self._stamp(key) and not self._old(entry)]
                    self.data['items'][key] = row + [dict(made[key], stamp=self._stamp(key))]
                else:
                    self.failed[key] = self.failed.get(key, 0) + 1
            self._save()
        print('Træning: %d af %d første øvelser lavet på forhånd på %d s (%s, %s).' % (len(made), len(keys), time.monotonic() - began, plan['subject'], plan.get('topic') or plan['mode']), flush=True)

    def _explain(self, subject, lines):
        came = False
        try:
            came = self.store.translator.prepare_words(subject, lines, self.job, lambda process: self.store._hold(self.job, process))
        except Exception as exc:
            if not self.job['stop'].is_set():
                print('Træning: ord på forhånd kunne ikke laves: ' + ((str(exc).splitlines() or [type(exc).__name__])[0])[:200], flush=True)
        if not came:
            for line in lines:
                for name in [('words', subject, line)] + [('words', word) for word in line.split(' / ')]:
                    self.failed[name] = self.failed.get(name, 0) + 1
        with self.store.lock:
            self._save()

    def _material(self, session):
        """(sources, what the conversation keeps) as the opening turn finds them (TrainingStore.work); none for frie emner."""
        from lectio_core.training.training import free_theme
        store = self.store
        if free_theme(session):
            return [], {}
        subject, drill = session['subject'], session['drill']
        topics = [] if word_drills.is_row(session) else [spanish_tenses.book_wish(subject, topic) for topic in drill['topics']]
        found, warnings = [], []
        try:
            found = list(store.sources.context(subject, spanish_tenses.search_text(subject, ', '.join(drill['topics'])), history=[], mode=session['mode'], module_date='').get('sources') or [])
        except Exception as exc:
            print('Træning: materialet til opgaver på forhånd kunne ikke læses: ' + str(exc)[:160], flush=True)
        plan = store._curriculum(session) if not topics else []
        books, _, kept = store._book_part(session, topics, warnings, first=True, outline=False, chapters=plan[:training_books.CURRICULUM_FIRST])
        sources, left = [], 30000
        for source in books + found:
            text = str(source.get('text') or '')[:min(9000, left)]
            if source.get('error') or not text.strip():
                continue
            left -= len(text)
            sources.append(dict(source, id='K' + str(len(sources) + 1), text=text))
        return sources, dict(**({'books': kept} if kept else {}), **({'curriculum': dict(rows=plan, next=min(training_books.CURRICULUM_FIRST, len(plan)))} if plan else {}))

    def _batch(self, plan):
        from lectio_core.ai.executables import executable_for
        from lectio_core.training import training as T
        store, job = self.store, self.job
        session = dict(id='', subject=plan['subject'], mode=plan['mode'], drill=dict(plan['drill'], level=3), messages=[], module_date='')
        sources, keeps = self._material(session)
        keys = {level: key_of(plan['subject'], plan['mode'], plan['drill'], plan['topic'], level) for level in plan['levels']}
        with store.lock:
            avoid = [text for key in keys.values() for text in list(self.data['used'].get(key) or []) + [short(entry['item']) for entry in self.data['items'].get(key) or []]][-30:]
        drill = {key: value for key, value in T.drill_context(session['drill']).items() if key not in ('level', 'level_name')}
        guide = T.mode_guide(session, plan['mode'])
        context = dict(subject=plan['subject'], mode=plan['mode'], history=[], sources=sources, drill=drill, **({'mode_guide': guide} if guide else {}),
                       queue=dict(count=len(plan['levels']), avoid=avoid, levels=[dict(level=level, level_name=T.DRILL_LEVELS[level]) for level in plan['levels']]),
                       **dict(zip(('_model', '_reasoning_effort'), (T.training_defaults()[0], 'low'))))
        if keeps.get('curriculum'):
            context['curriculum'] = dict(chapters=[row['title'] for row in keeps['curriculum']['rows']])
        result = store.runner(executable_for(store.ai, context['_model']), context, job['stop'], lambda process: store._hold(job, process), agent=False, live=False,
                              system_prompt=T.QUEUE_PROMPT + '\n\n' + RULE, output_schema=T.REPAIR_SCHEMA)
        items, level_of = [], {}
        # One by one, so one that is left out does not move the others to a wrong level.
        for level, raw in zip(plan['levels'], (result or {}).get('exercises') or []):
            for item in T.queue_items(dict(exercises=[raw]), reply_choices=T.reply_choices, reply_exercise=T.reply_exercise, clean_solution=T.clean_solution, answer_leaks=T.answer_leaks,
                                      without_source_codes=T.tutor_text, followups=False, subject=plan['subject'])[:1]:
                form = plan['drill'].get('form')
                if plan['drill'].get('bend') and not word_drills.fits(item) or form and card_form(item) != form:
                    continue
                items.append(item)
                level_of[id(item)] = level
        kept = store._checked_items(items, context, job) if items else []
        shown = [dict({name: value for name, value in source.items() if name != 'source_token'}, text=source['text'][:MAX_SOURCE]) for source in sources[:2]]
        # A key that could not be checked is not kept for later: another is made instead.
        return {keys[level_of[id(item)]]: dict(item=dict(item, **({'sources': shown} if shown else {})), keeps=keeps) for item in kept if not item.get('unchecked')}

    def _opening(self, plan):
        """The tutor's own first turn, in a store of its own, so nothing of it is seen in the student's conversations."""
        from lectio_core.training.training import TrainingStore
        store, pending = self.store, []
        with store.lock:
            near = [copy.deepcopy(session) for session in store.data['sessions'].values() if session.get('subject') == plan['subject'] and session.get('mode') == plan['mode'] and not session.get('busy')]
        with tempfile.TemporaryDirectory(prefix='lectio-ready-') as folder:
            room = TrainingStore(folder, store.ai, store.sources, store.runner, subjects=store.subjects, model_catalog=store.model_catalog, worker_start=lambda target, args: pending.append((target, args)),
                                 books=store.books, read_chapters=store.read_chapters, lessons=store.lessons, book_search=store.book_search, ready=False)
            # The latest rows like it go along: the tutor begins differently, and what went wrong in them comes again.
            for session in sorted(near, key=lambda session: str(session.get('created') or ''))[-6:]:
                room.data['sessions'][session['id']] = session
            ident = room.create(dict(subject=plan['subject'], mode=plan['mode'], **({'drill': plan['drill']} if plan['drill'] else {})))['id']
            room.send(dict(session_id=ident, message=plan['message'], request_id=secrets.token_hex(12), page_line=True))
            target, args = pending.pop(0)
            args[2]['stop'] = self.job['stop']
            held = args[2]
            self.job['inner'] = held
            target(*args)
            session = room.data['sessions'][ident]
            last = session['messages'][-1]
        if last.get('role') != 'assistant' or last.get('incomplete') or session.get('error') or last.get('unchecked') or not str(last.get('content') or '').strip():
            raise ValueError('Den første øvelse kom ikke. ' + str(session.get('error') or '')[:160])
        item = {name: value for name, value in last.items() if name not in ('id', 'created', 'request_id', 'role')}
        item['sources'] = [dict({name: value for name, value in source.items() if name != 'source_token'}, text=str(source.get('text') or '')[:MAX_SOURCE]) for source in item.get('sources') or []]
        school = (plan['drill'] or {}).get('theme') != 'free'
        until = (datetime.fromisoformat(self.today()) + timedelta(days=SCHOOL_DAYS)).date().isoformat()
        return {plan['key']: dict(item=item, keeps={name: session[name] for name in ('books', 'curriculum') if session.get(name)}, **({'until': until} if school else {}))}

    def close(self):
        job = self.job
        if job:
            self.store._halt(job)
            if job.get('inner'):
                self.store._halt(job['inner'])

    def _save(self):
        try:
            atomic_json(self.path, self.data, validator=valid)
        except OSError as exc:
            print('Træning: opgaverne på forhånd kunne ikke gemmes: ' + str(exc)[:160], flush=True)
