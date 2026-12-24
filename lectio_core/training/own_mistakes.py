"""Øv dine fejl i Spansk (24.12.2026, asked for): the mistakes the student makes anywhere in Træning, gathered as they are made
and put in sections to practise.

No AI: what is kept is what the app has already judged. The sources are the exercises (from_session), the corrections of
the student's own texts and exam answers (from_session), and the feedback on sentences and picture descriptions
(from_steps). The sections are the kinds of mistake Dit niveau knows (spanish_level.KINDS). Only how the language is put
together and which word is used are practised, never spelling, accents, capitals or punctuation (asked for 16.12.2026).

A row made from a section carries its mistakes, and each new exercise says which of them it trains (training_quick:
MISTAKES_RULE, with_mistake). Right at the first try, that mistake is put right and leaves the list; made again, it is back.
The list is a file of its own (spansk-fejl.json), so it stays when conversations are deleted.
"""
import hashlib
import re
import unicodedata
from datetime import datetime
from pathlib import Path

from lectio_core.foundation.storage import atomic_json, load_json
from lectio_core.training import spanish_level
from lectio_core.training.training_quick import _BLANK, step_said, wrong_rows

SUBJECT = 'Spansk'
WORDS, OTHER, ORDER = 'Ord og udtryk', 'Andre fejl', 'Ordstilling'
SMALL = 'Accenter og stavning'
# The sections in the order they are shown when they hold equally many.
SECTIONS = tuple(dict.fromkeys(name for name, _, _ in spanish_level.KINDS if name not in (SMALL, 'Ordvalg'))) + (WORDS, OTHER)
# The topics of the exercise pages, where the words of their names do not say which section they belong to.
TOPICS = {
    'Refleksive verber': 'Stedord', 'Gradbøjning og sammenligning': 'Køn og tal', 'Spørgeord': WORDS, 'Nægtelser (no, nunca, nada, nadie)': ORDER,
    'Bindeord (porque, aunque, sin embargo)': WORDS, 'Ir a + infinitiv': 'Udsagnsordets form', 'Imperativ': 'Udsagnsordets form', 'Gerundium (estar + -ando)': 'Udsagnsordets form',
    # Indsæt ord i rigtig form (word_drills.KINDS)
    'Verber': 'Udsagnsordets form', 'Navneord': 'Køn og tal', 'Mængdeord': 'Køn og tal', 'Ordenstal': 'Køn og tal', 'Biord': WORDS, 'Bindeord': WORDS,
}
LIMITS = dict(rule=80, wrong=300, right=300, sentence=300, explain=300)
MAX_OPEN, MAX_DONE, MAX_SEEN, MAX_SHOWN = 400, 1500, 12000, 60


def _text(value, limit=300):
    return ' '.join(unicodedata.normalize('NFC', str(value or '')).split())[:limit].strip()


def _bare(text):
    """Letters and figures only, without accents: two texts alike here differ in spelling alone."""
    plain = unicodedata.normalize('NFD', str(text).lower().replace('ñ', '\x00')).replace('\x00', 'ñ')
    return ' '.join(re.sub(r'[^\w]+', ' ', ''.join(char for char in plain if not unicodedata.combining(char))).split())


def section_of(rule, fallback=''):
    """The section a rule or a topic belongs to; fallback when its words do not say."""
    rule = str(rule or '')
    found = TOPICS.get(rule) or spanish_level.kind_of(rule)
    return WORDS if found == 'Ordvalg' else found or fallback


def mistake(rule, wrong, right, sentence='', explain='', *, section='', at='', source=''):
    """One mistake as it is kept, or None when it is not one to practise."""
    made = {name: _text(value, LIMITS[name]) for name, value in dict(rule=rule, wrong=wrong, right=right, sentence=sentence, explain=explain).items()}
    section = section or section_of(made['rule'], OTHER)
    if not made['wrong'] or not made['right'] or section == SMALL or _bare(made['wrong']) == _bare(made['right']):
        return None
    return dict({name: value for name, value in made.items() if value}, rule=made['rule'] or section, section=section, at=at, source=source)


def key_of(entry):
    """The same wrong words for the same right ones are the same mistake, wherever they stood."""
    return hashlib.sha256('\n'.join((entry['section'], _bare(entry['wrong']), _bare(entry['right']))).encode()).hexdigest()[:20]


# ---- What a conversation holds ----
def _solution(asked):
    return [str(item) for item in asked.get('solution') or [] if str(item).strip()]


def _first(text):
    return str(text).split('|')[0].strip()


def _fill(exercise, solution, values, marks):
    """(wrong, right, sentence) for each sentence of a fill with a blank that was not right."""
    left = [str(text) for text in exercise.get('left') or []]
    counts = [len(_BLANK.findall(text)) for text in left]
    if len(solution) != sum(counts):
        return []
    found = []
    for row in wrong_rows(exercise, marks):
        start = sum(counts[:row])
        said = [str(value) for value in step_said(exercise, row, values).get('values') or []]
        if len(said) != counts[row] or not all(value.strip() for value in said):
            continue
        off = [at for at in range(counts[row]) if not marks[start + at]]
        pieces = _BLANK.split(left[row])
        sentence = ''.join(piece + (said[at] if at < len(said) else '') for at, piece in enumerate(pieces))
        found.append((' … '.join(said[at] for at in off), ' … '.join(_first(solution[start + at]) for at in off), sentence))
    return found


def _match(exercise, solution, values, marks):
    pairs = dict(tuple(part.strip() for part in re.split(r'\s*(?:→|->)\s*', line, maxsplit=1)) for line in solution if re.search(r'→|->', line))
    found = []
    for row in wrong_rows(exercise, marks):
        said = step_said(exercise, row, values)
        right = pairs.get(str(said.get('text') or '').strip())
        if said.get('value') and right:
            found.append((said['value'], _first(right), said['text']))
    return found


def _choice(asked, solution, chosen):
    options = [str(option) for option in asked.get('options') or []]
    if isinstance(chosen, str):
        said = chosen
    elif isinstance(chosen, int) and not isinstance(chosen, bool) and 0 <= chosen < len(options):
        said = options[chosen]
    else:
        return []
    lines = [re.sub(r'[*_`]{1,2}(?=\S)|(?<=\S)[*`]{1,2}', '', line).strip() if not _BLANK.search(line) else line.replace('**', '').strip() for line in str(asked.get('content') or '').split('\n') if line.strip()]
    gap = next((line for line in lines if _BLANK.search(line)), '')
    return [(said, _first(solution[0]), _BLANK.sub(lambda _: said, gap) if gap else lines[-1] if lines else '')]


def _order(exercise, solution, values):
    left = [str(item) for item in exercise.get('left') or []]
    if not isinstance(values, list) or sorted(value for value in values if isinstance(value, int)) != list(range(len(left))):
        return []
    said = ' '.join(left[value] for value in values)
    return [(said, ' '.join(_first(item) for item in solution), said)]


def _exercise(asked, answer, marks):
    """(wrong, right, sentence) of each part of an exercise that was not right."""
    solution, exercise = _solution(asked), asked.get('exercise') if isinstance(asked.get('exercise'), dict) else {}
    values, kind = answer.get('values'), exercise.get('kind') or 'choice'
    if not solution:
        return []
    if kind == 'choice':
        return _choice(asked, solution, values)
    if kind == 'order':
        return _order(exercise, solution, values)
    if kind not in ('fill', 'match') or not isinstance(values, list) or not isinstance(marks, list):
        return []
    return (_fill if kind == 'fill' else _match)(exercise, solution, values, marks)


def _line_with(text, words):
    """The line of the student's text the words stand in; for a choice pressed under a question, the question with it put in."""
    lines = [line.strip() for line in str(text or '').split('\n') if line.strip()]
    at = next((number for number, line in enumerate(lines) if words and words in line), None)
    if at is None:
        return ''
    if lines[at].startswith('Svar:'):
        return _BLANK.sub(lambda _: words, lines[at - 1]) if at and _BLANK.search(lines[at - 1]) else ''
    return re.sub(r'\[([^\]]*)\]', r'\1', lines[at])


# What an answer to a text or a picture is about is not Spanish to practise.
_CONTENT = re.compile(r'Svar: |→|^\(?[a-h1-9]\)\s|^\d+\.\s')


def _reviewed(said, reply):
    """The mistakes a correction found in the student's own text or exam answer."""
    text = str(said.get('own_text') or said.get('content') or '')
    for error in (reply.get('review') or {}).get('errors') or []:
        if not isinstance(error, dict):
            continue
        section = section_of(error.get('rule'))
        for place in error.get('places') or []:
            wrong, right = (str(place.get(name) or '').strip().strip('[]') for name in ('wrong', 'right')) if isinstance(place, dict) else ('', '')
            if _CONTENT.search(wrong) or _CONTENT.search(right):
                continue
            if ' | ' in wrong:
                # Words to put in order are a sentence; whole statements put in order are about the text.
                if max(len(piece.split()) for piece in wrong.split(' | ')) > 2:
                    continue
                wrong, right = wrong.replace(' | ', ' '), right.replace(' | ', ' ')
            # An answer to a set's question whose rule names no section is about its content.
            if section or not reply.get('verdict'):
                yield mistake(error.get('rule'), wrong, right, _line_with(text, wrong), error.get('why'), section=section or OTHER)


def _explained(asked, reply):
    """What was said about the wrong answer: the tutor's own words, or else the exercise's hint."""
    if not reply.get('local') and reply.get('content'):
        first = re.sub(r'\*\*[^*]{0,20}\*\*\s*', '', str(reply['content']).split('\n\n')[0])
        if 20 < len(first) <= LIMITS['explain']:
            return first
    return str(asked.get('hint') or '')


def from_session(session):
    """What a conversation says: [(event's key, 'made', mistake) or (event's key, 'right' or 'wrong', a mistake's id)]."""
    if not isinstance(session, dict) or session.get('subject') != SUBJECT:
        return []
    messages = [message for message in session.get('messages') or [] if isinstance(message, dict)]
    mode, drill = session.get('mode'), session.get('drill') if isinstance(session.get('drill'), dict) else {}
    topics = [str(topic) for topic in drill.get('topics') or []]
    events = []
    for index, said in enumerate(messages):
        asked = messages[index - 1] if index else {}
        reply = messages[index + 1] if index + 1 < len(messages) else {}
        if said.get('role') != 'user' or said.get('skip') or not said.get('id'):
            continue
        at, key = str(said.get('created') or ''), str(said['id'])
        if reply.get('role') == 'assistant':
            # Only the correction itself: the steps after it show the same mistakes again.
            if (reply.get('review') or {}).get('stage') == 'review':
                events += [(key + ':r%d' % number, 'made', dict(made, at=at, source='text')) for number, made in enumerate(_reviewed(said, reply)) if made]
        answer = said.get('answer') if isinstance(said.get('answer'), dict) else None
        if not answer or session.get('exam_set') or asked.get('role') != 'assistant' or asked.get('retry') or asked.get('focused') or asked.get('carried'):
            continue
        verdict = (said.get('checked') or {}).get('verdict') or reply.get('check')
        if verdict not in ('correct', 'partial', 'wrong'):
            continue
        if asked.get('mistake'):
            events.append((key, 'right' if verdict == 'correct' else 'wrong', str(asked['mistake'])))
            continue
        # A sentence written is gone through on its card: its mistakes come with the feedback (from_steps).
        if verdict == 'correct' or (asked.get('exercise') or {}).get('kind') == 'write' or mode not in ('grammar', 'vocab', 'writing'):
            continue
        # exact: which typed words are the key's own, where the tutor judged; one that is not may be right all the same.
        marks = (said.get('checked') or {}).get('marks') or (said.get('exact') if verdict == 'wrong' else None)
        explain = _explained(asked, reply)
        kinds = {section_of(topic, OTHER) for topic in topics} if mode == 'grammar' else set()
        section = WORDS if mode == 'vocab' else kinds.pop() if len(kinds) == 1 else section_of(explain) or section_of(asked.get('content'), OTHER)
        rule = topics[0] if mode == 'grammar' and len(topics) == 1 else section
        # The explanation of an ordinary exercise may speak of an accent: the answer's own letters say whether it was one.
        section = OTHER if section == SMALL else section
        for number, (wrong, right, sentence) in enumerate(_exercise(asked, answer, marks)):
            made = mistake(rule if rule != SMALL else section, wrong, right, sentence, explain, section=section, at=at, source='exercise')
            if made:
                events.append((key + ':%d' % number, 'made', made))
    return events


def from_steps(place, lines, steps, at, source):
    """The mistakes in a finished feedback (lines: [{text}]). place: the photo or conversation they were written for; the
    same words corrected there again the same day are the same mistake, not one more."""
    events = []
    for step in steps:
        # One said to be about the writing alone is not practised (the feedback's own word: grammar).
        if not isinstance(step, dict) or step.get('kind') != 'fix' or step.get('grammar') is False:
            continue
        text = next((str(line.get('text')) for line in lines if isinstance(line, dict) and str(step.get('quote')) in str(line.get('text'))), '')
        made = mistake(step.get('title'), step.get('quote'), step.get('right'), text, step.get('explain'), at=at, source=source)
        if made:
            events.append(('s' + hashlib.sha256('\n'.join((str(place), at[:10], key_of(made))).encode()).hexdigest()[:22], 'made', made))
    return events


def from_memory(pictures, now):
    """The mistakes Billedbeskrivelser kept on the page before this list was: [{at, mistakes: [{rule, wrong, right, sentence, explain}]}]."""
    events = []
    for entry in pictures[:200] if isinstance(pictures, list) else []:
        if not isinstance(entry, dict):
            continue
        stamp = entry.get('at')
        at = datetime.fromtimestamp(stamp / 1000).astimezone().isoformat() if isinstance(stamp, (int, float)) and 1.6e12 < stamp <= now.timestamp() * 1000 else now.isoformat()
        for item in (entry.get('mistakes') if isinstance(entry.get('mistakes'), list) else [])[:60]:
            if isinstance(item, dict):
                made = mistake(item.get('rule'), item.get('wrong'), item.get('right'), item.get('sentence'), item.get('explain'), at=at, source='picture')
                if made:
                    events.append(('m' + key_of(made), 'made', made))
    return events


def from_level(level_events):
    """The sentences Dit niveau kept with their rules, from before this list was: whole sentences, first and right."""
    events = []
    for key, event in level_events.items():
        if not isinstance(event, dict) or event.get('skill') not in ('own', 'writing'):
            continue
        if event.get('picture'):
            # Each with its own words, as the page's memory has them too: the same mistake is taken in once (from_memory's key).
            for rule, fix in zip(event.get('rules') or [], event.get('fixes') or []):
                made = None if spanish_level.small(rule) else mistake(rule, *fix[:2], event.get('first'), at=str(event.get('at') or ''), source='picture')
                if made:
                    events.append(('m' + key_of(made), 'made', made))
            continue
        if not event.get('right'):
            continue
        # The sentence stands for one mistake; with several rules nobody can say which words belong to which.
        rules = [rule for rule in event.get('rules') or [] if not spanish_level.small(rule)]
        made = mistake(rules[0], event.get('first'), event['right'], event.get('first'), at=str(event.get('at') or ''), source='sentence') if rules else None
        if made:
            events.append(('l' + str(key), 'made', made))
    return events


# ---- The store ----
def _valid(value):
    return isinstance(value, dict) and all(isinstance(value.get(name), dict) for name in ('open', 'done', 'seen'))


class OwnMistakes:
    """The caller holds the lock of the conversations (training.TrainingStore)."""

    def __init__(self, directory):
        self.path = Path(directory) / 'spansk-fejl.json'
        self.data = load_json(self.path, {'open': {}, 'done': {}, 'seen': {}}, validator=_valid)

    def _save(self):
        atomic_json(self.path, self.data, validator=_valid)

    def add(self, events):
        """Takes in what was not seen before, in the order it happened. True when the list changed."""
        still, done, seen = self.data['open'], self.data['done'], self.data['seen']
        before = len(seen)
        for key, what, value in events:
            if key in seen:
                continue
            seen[key] = 1
            if what == 'made':
                ident = key_of(value)
                # Put right (or taken off the list) after this was made: only a newer one brings it back.
                if done.get(ident, '') >= value['at'] and ident in done:
                    continue
                done.pop(ident, None)
                old = still.get(ident)
                still[ident] = dict(value, times=(old or {}).get('times', 0) + 1) if not old or value['at'] >= old['at'] else dict(old, times=old['times'] + 1)
            elif what == 'right' and value in still:
                del still[value]
                done[value] = datetime.now().astimezone().isoformat()
            elif what == 'wrong' and value in still:
                still[value]['times'] = still[value].get('times', 1) + 1
        if len(seen) == before:
            return False
        for box, limit in ((still, MAX_OPEN), (done, MAX_DONE)):
            for ident in sorted(box, key=lambda ident: box[ident]['at'] if box is still else box[ident])[:max(0, len(box) - limit)]:
                del box[ident]
        for key in list(seen)[:max(0, len(seen) - MAX_SEEN)]:
            del seen[key]
        self._save()
        return True

    def gather(self, sessions):
        self.add([event for session in sessions for event in from_session(session)])

    def remember(self, pictures, level_events):
        """What was kept before this list was, taken in once."""
        if self.data.get('before') or not isinstance(pictures, list):
            return
        self.data['before'] = 1
        if not self.add(from_memory(pictures, datetime.now().astimezone()) + from_level(level_events)):
            self._save()

    def remove(self, ident):
        """Taken off the list by the student."""
        if self.data['open'].pop(str(ident), None):
            self.data['done'][str(ident)] = datetime.now().astimezone().isoformat()
            self._save()

    def report(self):
        """What the page shows: the sections with most mistakes first, each with its newest."""
        found = {name: [] for name in SECTIONS}
        for ident, entry in self.data['open'].items():
            found.setdefault(entry['section'], []).append(dict({name: entry[name] for name in (*LIMITS, 'at') if entry.get(name)}, id=ident, times=entry.get('times', 1)))
        sections = [dict(title=name, count=len(items), mode='vocab' if name == WORDS else 'grammar', mistakes=sorted(items, key=lambda item: item['at'], reverse=True)[:MAX_SHOWN])
                    for name, items in found.items() if items]
        return dict(total=sum(section['count'] for section in sections), right=len(self.data['done']), before=bool(self.data.get('before')),
                    sections=sorted(sections, key=lambda section: (section['title'] == OTHER, -section['count'])))


def row_state(session):
    """How far a row on the student's own mistakes has come: {a mistake's id: True when its last first try was right}."""
    messages = [message for message in session.get('messages') or [] if isinstance(message, dict)]
    state = {}
    for asked, said, reply in zip(messages, messages[1:], messages[2:] + [{}]):
        if asked.get('mistake') and said.get('role') == 'user' and not said.get('skip'):
            verdict = (said.get('checked') or {}).get('verdict') or reply.get('check')
            if verdict:
                state[str(asked['mistake'])] = verdict == 'correct'
    return state


def numbered(session):
    """The mistakes of a row as the tutor reads them: numbered, and marked done when answered right or when an exercise on
    them is there already (the one on the page, those waiting behind it), so a batch takes the others."""
    state = row_state(session)
    ahead = [*(session.get('messages') or [])[-1:], *(session.get('queue') or [])]
    state.update({str(item['mistake']): True for item in ahead if item.get('mistake')})
    return [dict({name: value for name, value in item.items() if name != 'id'}, number=number, **({'done': True} if state.get(item.get('id')) else {}))
            for number, item in enumerate((session.get('drill') or {}).get('mistakes') or [], 1)]


def named(session, number):
    """The id of the mistake an exercise says it trains (its number in the row), or ''."""
    items = (session.get('drill') or {}).get('mistakes') or []
    return str(items[number - 1].get('id') or '') if isinstance(number, int) and not isinstance(number, bool) and 0 < number <= len(items) else ''
