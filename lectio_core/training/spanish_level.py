"""Dit niveau i Spansk (24.12.2026, asked for): how far the student has come, worked out from what they answer in Træning.

No AI: every answer the app already has judged counts by its first try, against how hard the exercise was. A right answer
to a hard exercise lifts most, a wrong answer to an easy one lowers most. The levels are the European ones (CEFR), and
they are an estimate: how hard an exercise is on that scale is set here (HARD, from writing_drills.LEVELS and
training_quick.LEVEL_SCALE), and nothing in Træning is harder than about B2, so no higher level is ever shown.

What was answered is kept in a file of its own (spansk-niveau.json), so the level stays when conversations are deleted.
"""
import difflib
import hashlib
import math
import re
from datetime import datetime, timedelta
from pathlib import Path

from lectio_core.foundation.storage import atomic_json, load_json
from lectio_core.training import writing_drills

SUBJECT = 'Spansk'
# The scale: 1 is where A1 begins, 2 A2, 3 B1, 4 B2; it ends where B2 does.
NAMES = ('A1', 'A2', 'B1', 'B2')
LOW, HIGH, START = 1.0, 4.99, 2.0
PLUS = .6  # the upper part of a level has a plus, as in the CEFR (A2+); there is no minus there

# skill: (name, answers needed before a level is shown, how much it counts in the whole)
SKILLS = {
    'own': ('Selvstændig skrivning', 8, .3),
    'writing': ('Skriftlig fremstilling', 8, .3),
    'grammar': ('Grammatik', 20, .25),
    'reading': ('Læseforståelse', 8, .1),
    'vocab': ('Ordforråd', 20, .05),
}
WRITTEN = ('own', 'writing')
# How hard the page's levels 1-5 are on the scale: where a student at that point has about 7 of 10 right.
HARD = {
    'writing': {1: 1.3, 2: 1.9, 3: 2.5, 4: 3.2, 5: 4.0},
    'grammar': {1: 1.2, 2: 1.8, 3: 2.4, 4: 3.0, 5: 3.6},
}
HARD['own'], HARD['vocab'], HARD['reading'] = HARD['writing'], HARD['grammar'], HARD['grammar']
# A tense chosen for a row makes also its easiest sentences harder than their level says.
TENSES = {'Førnutid': 2.1, 'Afsluttet datid': 2.1, 'Uafsluttet datid': 2.3, 'Fremtid': 2.3, 'Førdatid': 2.9, 'Fortids fremtid': 3.0, 'Konjunktiv': 3.2,
          'Førfremtid': 3.3, 'Fortids førfremtid': 3.4}
EXAM = 3.2        # a question of an exam set
PICTURE = 2.5     # a description of a photo, a sentence at a time
STEEP, AT_LEVEL = 1.6, .85  # .85: 70 % right is being at the level
FIRST, LEAST, SETTLES = .4, .07, 10  # how far one answer moves the level: much at first, less as it is known
BY_FORM = {'choice': .7, 'match': .7, 'order': .9, 'fill': 1, 'write': 1.6}  # a choice says less than words written
MISS = 2          # one mistake in this many words of a sentence is none of it right
SMALL = .3        # an accent, a capital letter or a spelling mistake beside a mistake of grammar
MAX_EVENTS, MAX_TEXT, TREND_DAYS = 6000, 300, 14

_SMALL = re.compile(r'accent|stort bogstav|store bogstav|lille bogstav|punktum|komma|tegnsætning|stavning|stavefejl|stavemåde|staves|slåfejl', re.I)
# What a mistake is about, by the words of its rule: (name, topics of the grammar page that train it).
KINDS = (
    ('Ser, estar og hay', r'\bser\b|\bestar\b|\bhay\b', ('Ser og estar', 'Hay og estar')),
    ('Udsagnsordets form', r'infinitiv|navneform', ('Regelmæssige verber i nutid', 'Uregelmæssige verber i nutid')),
    ('Forholdsord', r'forholdsord|præposition|trækkes sammen|sammentræk|\bdel\b|\bal\b|por og para|\bhacia\b|\bdetrás\b|personligt a', ('Forholdsord (a, en, de, con)', 'Por og para')),
    ('Kendeord', r'kendeord|artikel', ('Bestemt og ubestemt kendeord',)),
    ('Datid', r'datid|førnutid|participi', ('Afsluttet datid', 'Uafsluttet datid', 'Førnutid')),
    ('Stedord', r'stedord|ejeord|refleksiv|gustar|\bse\b', ('Ejestedord', 'Personlige stedord (lo, la, le, se)')),
    ('Køn og tal', r'\bkøn|hankøn|hunkøn|flertal|ental\b(?!.*person)|tillægsord|adjektiv|bøjes efter|mængdeord|mucho|\bmuy\b', ('Tillægsord: bøjning og plads', 'Køn og tal')),
    ('Udsagnsordets form', r'verb|udsagnsord|nutid|infinitiv|navneform|gerundi|bøjning|bøj |person\b|konjunktiv|fremtid', ('Regelmæssige verber i nutid', 'Uregelmæssige verber i nutid')),
    ('Ordstilling', r'ordstilling|rækkefølge|plads|foran', ('Ordstilling',)),
    ('Accenter og stavning', _SMALL.pattern, ()),
    ('Ordvalg', r'ordvalg|ord for|ordet for|navneord|betyder|på spansk', ()),
)
_KINDS = [(name, re.compile(pattern, re.I), topics) for name, pattern, topics in KINDS]


def kind_of(rule):
    """What a rule is about; '' when its words do not say."""
    if _SMALL.search(rule) and not re.search(r'datid|verb', rule, re.I):
        return 'Accenter og stavning'
    return next((name for name, pattern, _ in _KINDS if pattern.search(rule)), '')


def small(rule):
    return bool(_SMALL.search(rule))


def sentence_score(text, rules):
    """0-1 for a sentence as first written: its mistakes against its length, an accent or a capital counting less."""
    words = max(3, len(re.findall(r'\w+', str(text))))
    return max(0.0, 1 - MISS * sum(SMALL if small(rule) else 1 for rule in rules) / words)


def _short(text, limit=MAX_TEXT):
    return ' '.join(str(text or '').split())[:limit]


# ---- What a conversation holds ----
_GUIDED = re.compile(r'\boversæt|sæt de to|sammen til én|find og ret|ret de \d|skriv (?:hele )?sætningen om|skriv .{0,40}\bom (?:til|i)\b|med andre ord', re.I)
_CHOICE_VALUE = {'correct': 1.0, 'partial': .5, 'wrong': 0.0}


def from_session(session):
    """The events of a conversation: {id: event}. The first try at each exercise, never one asked again."""
    if not isinstance(session, dict) or session.get('subject') != SUBJECT:
        return {}
    messages = [message for message in session.get('messages') or [] if isinstance(message, dict)]
    if session.get('exam_set'):
        return _from_exam(session, messages)
    mode, drill = session.get('mode'), session.get('drill') if isinstance(session.get('drill'), dict) else {}
    if mode not in ('grammar', 'vocab', 'writing', 'explain'):
        return {}
    level = drill.get('level') if drill.get('level') in HARD['grammar'] else 3
    topics = [str(topic) for topic in drill.get('topics') or []]
    tenses = [TENSES.get(tense, 0) for tense in drill.get('tenses') or [] if isinstance(tense, str)]
    raised = min(tenses) if tenses else 0
    found = {}
    for index, said in enumerate(messages):
        if said.get('role') != 'user' or not index or said.get('skip'):
            continue
        asked = messages[index - 1]
        reply = messages[index + 1] if index + 1 < len(messages) else {}
        if asked.get('role') != 'assistant' or asked.get('retry') or asked.get('focused') or asked.get('repair'):
            continue
        answer = said.get('answer') if isinstance(said.get('answer'), dict) else {}
        verdict = (said.get('checked') or {}).get('verdict') or (reply.get('check') if answer else '')
        if verdict not in _CHOICE_VALUE or not said.get('id'):
            continue
        event = dict(at=str(said.get('created') or ''), level=level)
        if (asked.get('exercise') or {}).get('kind') == 'write':
            own = writing_drills.written(said) or {}
            rules = [_short(rule, 90) for rule in own.get('rules') or [] if isinstance(rule, str)]
            first = _short(own.get('first') or own.get('text') or said.get('content'))
            # Not gone through on the card (rows from before it was): the tutor's own word for how it stood.
            score = sentence_score(first, rules) if own else _CHOICE_VALUE[verdict]
            point = HARD['writing'][level]
            event.update(skill='writing' if _GUIDED.search(str(asked.get('content') or '')) else 'own', form='write', score=score, first=first, **({'hard': raised} if raised > point else {}),
                         right=_short(own.get('text') or ''), rules=rules)
        else:
            form = answer.get('kind') if answer.get('kind') in BY_FORM else 'choice'
            options = len(asked.get('options') or [])
            event.update(skill='vocab' if mode == 'vocab' else 'grammar', form=form, score=_CHOICE_VALUE[verdict],
                         **({'options': options} if form == 'choice' and options > 1 else {}), **({'topic': topics[0]} if len(topics) == 1 else {}))
        found[str(said['id'])] = event
    return found


_READING = re.compile(r'genre|tema\b|formål|kronologisk|tekst|ifølge|según|sandt|falsk|spørgsmålene sammen|passer|korrekte', re.I)
_WORDS = re.compile(r'antonym|synonym|forklaring|ordene fra teksten|betyder', re.I)
_GRAMMAR = re.compile(r'___|bøj|omskriv|verbum|udsagnsord|præsens|rækkefølge', re.I)


def _from_exam(session, messages):
    """A question of an exam set counts once, by its first judgement."""
    for index, reply in enumerate(messages):
        if reply.get('role') != 'assistant' or reply.get('verdict') not in _CHOICE_VALUE or not index:
            continue
        said = messages[index - 1]
        # A picture question comes here when the page has gone through it: its sentences are counted as they were checked.
        if said.get('role') != 'user' or (said.get('answer') or {}).get('kind') == 'picture':
            return {}
        text = str(said.get('content') or '')
        errors = [_short(error.get('rule'), 90) for error in (reply.get('review') or {}).get('errors') or [] if isinstance(error, dict) and error.get('rule')]
        free = not re.search(r'Svar: |→|Min rækkefølge|___|\[', text) and len(text.split()) > 12
        event = dict(at=str(said.get('created') or ''), hard=EXAM, score=_CHOICE_VALUE[reply['verdict']])
        if free:
            event.update(skill='own', form='write', first=_short(text), right='', rules=errors, score=max(event['score'] * .6, sentence_score(text, errors)))
        else:
            kronologi = re.search(r'kronologisk', text, re.I)
            skill = 'vocab' if _WORDS.search(text) else 'grammar' if _GRAMMAR.search(text) and not kronologi or 'udsagnsord' in text else 'reading' if _READING.search(text) or 'Svar:' in text else 'grammar'
            event.update(skill=skill, form='choice' if 'Svar:' in text else 'match', **({'rules': errors} if skill == 'grammar' else {}))
        return {str(session.get('id')): event}
    return {}


def from_memory(pictures, now):
    """The descriptions checked before this was kept (24.12.2026), as the page remembers them, once: [{id, at, sentences,
    mistakes: [{rule, wrong, right, sentence}]}]. A sentence with mistakes counts as it was first written. The page forgets the
    mistakes of older photos, so one without any says nothing about the first try."""
    found = {}
    for entry in pictures[:200] if isinstance(pictures, list) else []:
        if not isinstance(entry, dict) or not isinstance(entry.get('id'), str) or not entry['id'] or not entry.get('mistakes'):
            continue
        stamp = entry.get('at')
        at = datetime.fromtimestamp(stamp / 1000).astimezone().isoformat() if isinstance(stamp, (int, float)) and 1.6e12 < stamp <= now.timestamp() * 1000 else now.isoformat()
        wrong = {}
        for item in (entry.get('mistakes') if isinstance(entry.get('mistakes'), list) else [])[:60]:
            if isinstance(item, dict) and _short(item.get('sentence')):
                wrong.setdefault(_short(item['sentence']), []).append(dict(kind='fix', line=1, title=item.get('rule'), quote=item.get('wrong'), right=item.get('right')))
        lines = list(wrong.items()) + [(_short(text), []) for text in (entry.get('sentences') if isinstance(entry.get('sentences'), list) else [])[:10] if isinstance(text, str)]
        for text, steps in lines:
            found.update(from_feedback(entry['id'][:200], [dict(text=text)], steps, at))
    return found


def from_feedback(picture, lines, steps, at):
    """The events of a feedback on a picture description: one for each sentence not read before (lines: [{text, approved}])."""
    found = {}
    for number, line in enumerate(lines, 1):
        text = _short(line.get('text'))
        if line.get('approved') or len(text.split()) < 3:
            continue
        fixes = [step for step in steps if isinstance(step, dict) and step.get('kind') == 'fix' and step.get('line') in (number, 0 if len(lines) == 1 else number)]
        rules = [_short(step.get('title'), 90) or 'Ret ordene' for step in fixes]
        found['p' + hashlib.sha256((picture + '\n' + text).encode()).hexdigest()[:22]] = dict(
            at=at, skill='own', form='write', hard=PICTURE, score=sentence_score(text, rules), first=text, right='', rules=rules, picture=picture,
            fixes=[[_short(step.get('quote'), 120), _short(step.get('right'), 120)] for step in fixes])
    return found


# ---- From the events to a level ----
def hard(event):
    if isinstance(event.get('hard'), (int, float)):
        return float(event['hard'])
    return HARD[event['skill']].get(event.get('level'), HARD[event['skill']][3])


def expected(level, event):
    """How much of the exercise a student at that level has right, with what can be guessed."""
    guess = 1 / event['options'] if event.get('options') else .15 if event['form'] == 'match' else 0
    return guess + (1 - guess) / (1 + math.exp(-(STEEP * (level - hard(event)) + AT_LEVEL)))


def walk(events):
    """The level after each answer in turn: [(at, level)]."""
    level, seen, steps = START, 0.0, []
    for event in events:
        weight = BY_FORM.get(event['form'], 1)
        level += (LEAST + (FIRST - LEAST) / (1 + seen / SETTLES)) * weight * (event['score'] - expected(level, event))
        # Right answers to easy exercises never show a level far over the exercises themselves, nor wrong ones to hard far under.
        level = min(max(level, LOW), HIGH)
        seen += weight
        steps.append((event['at'], level))
    return steps


def name(level):
    whole = min(max(int(level), 1), len(NAMES))
    return NAMES[whole - 1] + ('+' if level - whole >= PLUS else '')


def _trend(steps, since):
    """+1, -1 or 0: how the level stands against what it was before the last days (or half the answers, when all are newer)."""
    before = [level for at, level in steps if at < since] or [level for _, level in steps[:max(1, len(steps) // 2)]]
    change = steps[-1][1] - before[-1]
    return 1 if change >= .1 else -1 if change <= -.1 else 0


def _suited(skill, level):
    """The page's level (1-5) to train at: the hardest the student is about ready for."""
    return max([number for number, point in HARD[skill].items() if point <= level + .25] or [1])


def report(events, now=None):
    """What the page shows. events: the stored ones, {id: event}."""
    now = now or datetime.now().astimezone()
    ordered = sorted(events.values(), key=lambda event: event['at'])
    since = (now - timedelta(days=TREND_DAYS)).isoformat()
    skills, walks = [], {}
    for key, (title, needed, _) in SKILLS.items():
        mine = [event for event in ordered if event['skill'] == key]
        entry = dict(id=key, title=title, count=len(mine), needed=needed, ready=len(mine) >= needed)
        if entry['ready']:
            steps = walks[key] = walk(mine)
            level = steps[-1][1]
            entry.update(value=round(level, 2), level=name(level), trend=_trend(steps, since), suited=_suited(key, level),
                         right=round(100 * sum(event['score'] for event in mine[-20:]) / len(mine[-20:])))
        skills.append(entry)
    return dict(skills=skills, total=_total(skills, walks), history=_history(walks), work=_work(ordered), answers=len(ordered), since=ordered[0]['at'][:10] if ordered else '')


def _mean(levels):
    share = sum(SKILLS[key][2] for key in levels)
    return sum(level * SKILLS[key][2] for key, level in levels.items()) / share


def _total(skills, walks):
    """The whole: only with something written and something more, or it would be the level of one skill."""
    if len(walks) < 2 or not any(key in walks for key in WRITTEN):
        return None
    level = _mean({key: steps[-1][1] for key, steps in walks.items()})
    return dict(value=round(level, 2), level=name(level), next=NAMES[int(level)] if int(level) < len(NAMES) else '', way=round(100 * (level - int(level))),
                ready=len(walks), of=len(skills))


def _history(walks):
    """The whole at the end of each day something was answered, from when there is one: [{day, value, level}]."""
    if len(walks) < 2 or not any(key in walks for key in WRITTEN):
        return []
    days = sorted({at[:10] for steps in walks.values() for at, _ in steps})
    rows = []
    for day in days:
        there = {key: [level for at, level in steps if at[:10] <= day] for key, steps in walks.items()}
        # A skill counts from the day its level is known; before that the line would show a guess.
        known = {key: levels[-1] for key, levels in there.items() if len(levels) >= SKILLS[key][1]}
        if len(known) == len(walks) or len(known) > 1 and any(key in known for key in WRITTEN):
            level = _mean(known)
            rows.append(dict(day=day, value=round(level, 2), level=name(level)))
    return rows


def _work(ordered, limit=3, latest=60):
    """The kinds of mistakes made most in what was written lately, the newest example of each with it."""
    written = [event for event in ordered if event.get('rules') is not None][-latest:]
    counts = {}
    for event in written:
        for kind in dict.fromkeys(filter(None, map(kind_of, event['rules']))):
            entry = counts.setdefault(kind, dict(title=kind, count=0, rule='', first='', right='', topics=list(next(topics for name_, _, topics in _KINDS if name_ == kind))))
            entry['count'] += 1
            at = next(index for index, rule in enumerate(event['rules']) if kind_of(rule) == kind)
            fix = event['fixes'][at] if at < len(event.get('fixes') or []) else [event.get('first', ''), event.get('right', '')]
            if all(fix):
                entry.update(rule=event['rules'][at], first=fix[0], right=fix[1])
    return sorted((entry for entry in counts.values() if entry['count'] > 1), key=lambda entry: -entry['count'])[:limit]


# ---- The store ----
def _valid(value):
    return isinstance(value, dict) and isinstance(value.get('events'), dict)


def _sound(event):
    return (isinstance(event, dict) and event.get('skill') in SKILLS and event.get('form') in BY_FORM and isinstance(event.get('score'), (int, float))
            and isinstance(event.get('at'), str) and re.match(r'\d{4}-\d{2}-\d{2}T', event['at']) is not None)


class SpanishLevel:
    """The answers kept for the level. The caller holds the lock of the conversations (training.TrainingStore)."""

    def __init__(self, directory):
        self.path = Path(directory) / 'spansk-niveau.json'
        self.data = load_json(self.path, {'events': {}}, validator=_valid)

    def add(self, found):
        """Keeps what was not there. An answer counts once, as it stood when it was first kept."""
        events = self.data['events']
        count = len(events)
        for key, event in found.items():
            if key not in events and _sound(event) and not self._again(event):
                events[key] = event
        new = len(events) - count
        if not new:
            return 0
        for key in sorted(events, key=lambda key: events[key]['at'])[:max(0, len(events) - MAX_EVENTS)]:
            del events[key]
        atomic_json(self.path, self.data, validator=_valid)
        return new

    def _again(self, event):
        """The same sentence on a photo, read again after its mistakes were put right: only the first reading counts."""
        if not event.get('picture'):
            return False
        text = event['first'].lower()
        return any(old.get('picture') == event['picture'] and difflib.SequenceMatcher(None, old['first'].lower(), text, autojunk=False).ratio() >= .6
                   for old in self.data['events'].values())

    def gather(self, sessions):
        found = {}
        for session in sessions:
            found.update(from_session(session))
        return self.add(found)

    def remember(self, pictures):
        """What the page remembers from before, taken in once."""
        if self.data.get('pictures') or not isinstance(pictures, list):
            return
        self.data['pictures'] = 1
        if not self.add(from_memory(pictures, datetime.now().astimezone())):
            atomic_json(self.path, self.data, validator=_valid)

    def report(self):
        return dict(report(self.data['events']), pictures=bool(self.data.get('pictures')))
