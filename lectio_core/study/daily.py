"""Dagens 10 minutter: cards from the student's own mistakes in Træning and the terms the app has already explained.

Nothing here uses AI. A question missed in Træning keeps its own choices, answer and hint; a term from a summary is asked
by its explanation with the term taken out. A right answer comes again after 1, 3, 7, 16 and 35 days, a wrong one
tomorrow (and once more in the same round, which the page sees to).
"""
import hashlib
import random
import re
import unicodedata
from datetime import date, timedelta

INTERVALS = (1, 3, 7, 16, 35)
ROUND = 10
NEW_A_ROUND = 6
TERM_CHOICES = 4
_VERDICT = re.compile(r'^\W*(?:det (?:er|var)|ikke helt|næsten|stadig|prøv|forkert|rigtigt?|korrekt|præcis|flot|godt|ja|nej|super|perfekt)\b', re.I)


def _key(*parts):
    return hashlib.sha256('\x1f'.join(' '.join(str(part).casefold().split()) for part in parts).encode()).hexdigest()[:16]


def _question(text):
    """The question itself: a message may begin with a word on the answer before."""
    text = str(text or '').strip()
    if not _VERDICT.match(text):
        return text
    parts = [part.strip() for part in re.split(r'\n\s*\n', text) if part.strip()][1:]
    while parts and _VERDICT.match(parts[0]):
        parts.pop(0)
    return re.sub(r'^\d+\.\s+', '', '\n\n'.join(parts))


def mistakes(sessions):
    """{id: card} for the questions answered wrong in Træning, counted once per question."""
    cards = {}

    def add(subject, prompt, sentence, answer, options, hint, when):
        answer = str(answer or '').strip()
        options = [str(option).strip() for option in options if str(option).strip()]
        if not subject or not answer or not (prompt or sentence) or len(answer) > 160 or len(sentence) > 600 or len(prompt) > 900:
            return
        if options and (answer not in options or len(set(options)) != len(options) or len(options) < 2):
            return
        if not options and (len(answer.split()) > 6 or '___' not in sentence + prompt):
            return  # something to write freely cannot be judged without AI
        ident = _key(subject, sentence or prompt, answer)
        card = cards.setdefault(ident, dict(id=ident, subject=subject, kind='choice' if options else 'write', prompt=prompt, sentence=sentence,
                                            options=options, answer=answer, hint=str(hint or '').strip()[:500], source='Din fejl i Træning', misses=0, when=''))
        card['misses'] += 1
        card['when'] = max(card['when'], str(when or ''))
    for session in (sessions or {}).values():
        asked = None
        for message in session.get('messages') or []:
            if message.get('role') == 'assistant':
                if message.get('solution'):
                    asked = message
                continue
            checked = message.get('checked') or {}
            if not asked or checked.get('verdict') not in ('wrong', 'partial', 'partly'):
                continue
            solution, exercise = list(asked.get('solution') or []), asked.get('exercise') or {}
            prompt, hint, when = _question(asked.get('content')), asked.get('hint'), message.get('created')
            left, marks = list(exercise.get('left') or []), list(checked.get('marks') or [])
            if exercise.get('kind') == 'fill' and left and len(left) == len(solution):
                for at, (row, answer) in enumerate(zip(left, solution)):
                    if at < len(marks) and marks[at]:
                        continue
                    add(session.get('subject'), prompt if len(prompt) < 200 else 'Udfyld hullet.', str(row), answer,
                        list(dict.fromkeys(exercise.get('right') or [])), hint, when)
            elif not exercise and asked.get('options') and len(solution) == 1:
                add(session.get('subject'), prompt, '', solution[0], asked['options'], hint, when)
    return cards


def masked(term, explanation):
    """The explanation without the term itself, or '' when what is left would give nothing to go on."""
    stem = term.casefold()
    stem = stem[:max(5, len(stem)-3)] if len(stem) > 5 else stem
    text = re.sub(re.escape(term), '___', explanation, flags=re.I)
    text = re.sub(r'\b' + re.escape(stem) + r'\w*', '___', text, flags=re.I)
    return text if len(text.replace('___', '').split()) >= 5 else ''


def terms(summaries, place):
    """{id: card} for the key terms of the app's summaries. place(key, terms) → {subject, url, title} or None: a summary
    whose book page is not found has no known subject and is left out."""
    found, by_subject = [], {}
    for key, summary in (summaries or {}).items():
        rows = [(str(row.get('term') or '').strip(), str(row.get('explanation') or '').strip()) for row in summary.get('key_terms') or []]
        where = place(key, [term for term, _ in rows]) if rows else None
        if not where:
            continue
        for term, explanation in rows:
            if term and explanation and len(term) <= 60 and len(explanation) <= 500:
                found.append((term, explanation, where))
                by_subject.setdefault(where['subject'], {}).setdefault(term.casefold(), (term, where['url']))
    cards = {}
    for term, explanation, where in found:
        text = masked(term, explanation)
        others = [(name, url) for low, (name, url) in by_subject[where['subject']].items()
                  if low != term.casefold() and low not in term.casefold() and term.casefold() not in low and low not in explanation.casefold()]
        if not text or len(others) < TERM_CHOICES-1:
            continue
        ident = _key(where['subject'], term)
        pick = random.Random(ident)
        near = [name for name, url in others if url == where['url']]
        far = [name for name, url in others if url != where['url']]
        pick.shuffle(near), pick.shuffle(far)
        cards.setdefault(ident, dict(id=ident, subject=where['subject'], kind='choice', prompt='Hvilket begreb er det?', sentence=text, answer=term,
                                     options=[term, *(near+far)[:TERM_CHOICES-1]], hint='', source=where.get('title') or '', url=where['url'], misses=0, when=''))
    return cards


def same_answer(card, given):
    """'right', 'near' (only an accent or a capital letter is missing) or 'wrong'."""
    tidy = lambda text: ' '.join(unicodedata.normalize('NFC', str(text)).strip().strip('.!?').split())
    bare = lambda text: ''.join(char for char in unicodedata.normalize('NFD', tidy(text).casefold()) if unicodedata.category(char) != 'Mn')
    if tidy(given).casefold() == tidy(card['answer']).casefold():
        return 'right'
    # ñ and æøå are letters of their own; only the choices are ever this close otherwise.
    return 'near' if card['kind'] == 'write' and bare(given) == bare(card['answer']) and 'ñ' not in card['answer'] and not re.search('[æøå]', card['answer'], re.I) else 'wrong'


def step(state, right, now):
    """The card's next state: when it comes again."""
    state = dict(dict(box=0, right=0, wrong=0), **(state or {}))
    if right:
        if state.get('last') == now.isoformat() and state.get('missed') == now.isoformat():
            return dict(state, right=state['right']+1)  # said right after a miss the same day: still tomorrow
        days = INTERVALS[min(state['box'], len(INTERVALS)-1)]
        return dict(state, box=min(state['box']+1, len(INTERVALS)), right=state['right']+1, due=(now+timedelta(days=days)).isoformat(), last=now.isoformat())
    return dict(state, box=0, wrong=state['wrong']+1, due=(now+timedelta(days=1)).isoformat(), last=now.isoformat(), missed=now.isoformat())


def pick(cards, states, now, subject='', size=ROUND, current=()):
    """The round: what is due first (longest overdue, most missed), then new cards, the subjects in turn. New cards are
    from the subjects the student has now (`current`), unless one subject was asked for."""
    pool = [card for card in cards.values() if not subject or card['subject'] == subject]
    due = [card for card in pool if card['id'] in states and str(states[card['id']].get('due') or '') <= now.isoformat()]
    due.sort(key=lambda card: (states[card['id']].get('due') or '', -card['misses']))
    fresh = [card for card in pool if card['id'] not in states and (subject or not current or card['subject'] in current)]
    fresh.sort(key=lambda card: (bool(card['misses']), card['when'], card['misses'], card['id']), reverse=True)
    lanes = {}
    for card in fresh:
        lanes.setdefault(card['subject'], []).append(card)
    turn, order = [], sorted(lanes, key=lambda name: _key(now.isoformat(), name))
    while any(lanes.values()):
        turn += [lanes[name].pop(0) for name in order if lanes[name]]
    room = size-min(len(due), size)
    # With too little due to fill the round it is filled with new cards; else a few new ones are kept back for tomorrow.
    chosen = due[:size]+turn[:room if len(due) < size-NEW_A_ROUND else min(room, NEW_A_ROUND)]
    mix = random.Random(now.isoformat()+subject+str(len(states)))
    mix.shuffle(chosen)
    return chosen


def shown(card):
    """As the page gets it: the choices in another order, and never the answer."""
    options = list(card.get('options') or [])
    random.shuffle(options)
    return dict(id=card['id'], subject=card['subject'], kind=card['kind'], prompt=card['prompt'], sentence=card['sentence'], options=options,
                source=card.get('source', ''), hint=bool(card.get('hint')))


def waiting(cards, states, now):
    return sum(1 for ident, state in states.items() if ident in cards and str(state.get('due') or '') <= now.isoformat())


def subjects(cards, states, now):
    """[{subject, cards, due, seen, wrong}] for the page's list and the exam plan's weakest first."""
    rows = {}
    for card in cards.values():
        row = rows.setdefault(card['subject'], dict(subject=card['subject'], cards=0, due=0, seen=0, right=0, wrong=0))
        row['cards'] += 1
        state = states.get(card['id'])
        if state:
            row['seen'] += 1
            row['right'] += state.get('right', 0)
            row['wrong'] += state.get('wrong', 0)
            row['due'] += str(state.get('due') or '') <= now.isoformat()
    return sorted(rows.values(), key=lambda row: (-row['due'], row['subject']))


def week(days, now):
    return [dict(date=(now-timedelta(days=back)).isoformat(), count=int(days.get((now-timedelta(days=back)).isoformat(), 0))) for back in range(6, -1, -1)]


def parsed(value):
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None
