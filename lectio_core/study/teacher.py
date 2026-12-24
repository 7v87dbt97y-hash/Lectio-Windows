"""Lærerens rettelser: what the teachers have written on the student's hand-ins, gathered per subject, and what comes again."""
import re

SHORT = re.compile(r'^\W*(?:set|godkendt|middel|fint?|ok|flot|godt|afleveret|for sent|video|og|\W|\d)+\W*$', re.I)


def _day(text):
    match = re.search(r'(\d{1,2})/(\d{1,2})-(\d{4})', str(text or ''))
    return f'{match[3]}-{int(match[2]):02d}-{int(match[1]):02d}' if match else ''


def comments(data, subject_of):
    """[{id, assignment, title, subject, date, grade, text, telling}] newest first. The list's own `note` is the
    assignment's text and never a comment; an entry counts only when a teacher sent it."""
    rows, seen = [], set()

    def add(item, text, grade=''):
        text = str(text or '').strip()
        subject = subject_of(str(item.get('subject') or ''))
        # The same comment stands in the list and on the assignment's page.
        key = (str(item.get('id')), ' '.join(text.casefold().split()))
        if not text or not subject or key in seen:
            return
        seen.add(key)
        rows.append(dict(id=str(len(rows)+1), assignment=str(item.get('id')), title=str(item.get('title') or ''), subject=subject,
                         date=_day(item.get('deadline')), grade=str(grade or ''), text=text, telling=len(text) > 25 and not SHORT.match(text)))
    details = data.get('details') or {}
    grades = {str(ident): next((str(row.get('grade') or '') for row in detail.get('students') or [] if row.get('grade')), '') for ident, detail in details.items()}
    for listing in (data.get('lists') or {}).values():
        for item in listing.get('items') or []:
            add(item, item.get('student_note'), item.get('grade') or grades.get(str(item.get('id'))))
    for ident, detail in details.items():
        for row in detail.get('students') or []:
            add(detail, row.get('note'), row.get('grade'))
            add(detail, row.get('grade_note'), row.get('grade'))
        for entry in detail.get('entries') or []:
            if str(entry.get('sender_id') or '').startswith('T'):
                add(detail, entry.get('comment'), grades.get(str(ident)))
    return sorted(rows, key=lambda row: row['date'], reverse=True)


def coming(data, subject_of, now):
    """The assignments still to be handed in, soonest first, once each."""
    rows = {}
    for listing in (data.get('lists') or {}).values():
        for item in listing.get('items') or []:
            if item.get('status_kind') != 'submitted' and str(item.get('deadline_iso') or '')[:10] >= now.isoformat():
                rows[str(item['id'])] = dict(id=str(item['id']), title=str(item.get('title') or ''), subject=subject_of(str(item.get('subject') or '')),
                                             deadline=str(item.get('deadline') or ''), deadline_iso=str(item['deadline_iso']))
    return sorted(rows.values(), key=lambda row: row['deadline_iso'])


def proven(patterns, rows):
    """The AI's patterns with only the quotes that really stand in the comments; `times` is counted here, not by the AI."""
    texts, kept = {row['id']: row for row in rows}, []
    plain = lambda text: ' '.join(re.sub(r'[“”"»«…]', '', str(text)).casefold().split())
    for pattern in patterns:
        quotes = []
        for quote in pattern.get('quotes') or []:
            row = texts.get(str(quote.get('id')))
            if row and plain(quote.get('quote')) and plain(quote.get('quote')) in plain(row['text']):
                quotes.append(dict(quote=str(quote['quote']).strip(), assignment=row['assignment'], title=row['title'], date=row['date']))
        if quotes and str(pattern.get('point') or '').strip():
            kept.append(dict(point=pattern['point'].strip(), do=str(pattern.get('do') or '').strip(), good=bool(pattern.get('good')), quotes=quotes,
                             times=len({quote['assignment'] for quote in quotes})))
    return sorted(kept, key=lambda row: (row['good'], -row['times']))
