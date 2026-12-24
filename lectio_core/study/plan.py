"""Eksamensplan: the topics of a subject laid out on the weeks until the exam, the weakest first. No AI, no guesses about
the exam: the student writes the date and says how each topic goes; the last week is for going over it all."""
from datetime import timedelta

from lectio_core.study.daily import parsed

LEVELS = {'hard': 0, 'unsure': 1, '': 2, 'good': 3}
MAX_WEEKS = 40


def monday(day):
    return day-timedelta(days=day.weekday())


def ordered(topics, levels):
    return sorted(topics, key=lambda topic: (LEVELS.get(levels.get(topic['id'], ''), 2), topic.get('start') or '9'))


def lay_out(exam, topics, levels, now):
    """[{start, end, items: [{topic, kind}]}] from this week to the week of the exam. kind: 'read' or 'again'."""
    end = parsed(exam.get('date'))
    if not end or end < now or not topics:
        return []
    first, last = monday(now), monday(end)
    weeks = [first+timedelta(days=7*index) for index in range(min((last-first).days//7+1, MAX_WEEKS))]
    rows = [dict(start=week.isoformat(), end=(min(week+timedelta(days=6), end)).isoformat(), items=[]) for week in weeks]
    order = ordered(topics, levels)
    if len(rows) == 1:
        rows[0]['items'] = [dict(topic=topic['id'], kind='read') for topic in order]
        return rows
    room = rows[:-1]
    # The hard ones are met twice, the second time as late as possible before the last week.
    twice = [topic for topic in order if levels.get(topic['id']) == 'hard'] if len(room) > 2 else []
    jobs = [(topic, 'read') for topic in order]+[(topic, 'again') for topic in twice]
    for index, (topic, kind) in enumerate(jobs):
        room[index*len(room)//len(jobs) if len(jobs) >= len(room) else round(index*(len(room)-1)/max(1, len(jobs)-1))]['items'].append(dict(topic=topic['id'], kind=kind))
    rows[-1]['items'] = [dict(topic=topic['id'], kind='all') for topic in order]
    return rows
