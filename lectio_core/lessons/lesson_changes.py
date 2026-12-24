"""Teachers often change a lesson right before or during it. Notice it, say so, and say when it is done.

A change is new or edited teacher text or a new or removed file or link on a lesson from today
or the coming week that the app had already seen. The first notice quotes what changed; a second
says whether the automatic answer was updated, needs attention, or that there was nothing new
to answer.

The timetable itself is watched too (a lesson cancelled, moved, given another room or teacher, added
or removed), and so is the inbox: a new unread message is announced once. A notice carries a
lectio-app:// link, so pressing it opens the lesson or the messages.
"""
import difflib
import hashlib
import json
import re
import threading
from datetime import date, datetime, timedelta
from urllib.parse import quote

FOCUS_BEFORE = timedelta(minutes=5)
FOCUS_AFTER = timedelta(minutes=10)
FOCUS_SECONDS = 20
FOLLOW_UP = timedelta(minutes=90)
WEEKDAYS = ('ma', 'ti', 'on', 'to', 'fr', 'lø', 'sø')
MESSAGES_LINK = 'lectio-app://open?page=messages'


def lesson_link(url):
    """The link that opens a lesson when its notice is pressed; '' for anything that is not a lesson."""
    url = str(url or '')
    return 'lectio-app://module?url=' + quote(url, safe='') if '/aktivitet/' in url else ''


def _links(module):
    # Only what the teacher put there: a book section the app found itself comes and goes with the book site's search,
    # and so does the app's own card for a book reference it could not find ("iBog-henvisning", without a link) and the
    # background it attaches: the hand-in the lesson prepares and the student's own earlier work.
    return {(str(l.get('title') or '').strip(), str(l.get('url') or '')) for l in module.get('links', [])
            if not l.get('generated_book_source') and not l.get('ibog_discovered_link') and not _from_book_page(l)
            and l.get('reference_role') not in ('handin', 'earlier_work')
            and not (l.get('title') == 'iBog-henvisning' and not l.get('url'))}


def _from_book_page(link):
    """A link the app found inside a book page (a video the page links to) is the publisher's, never the teacher's change."""
    from lectio_core.books.book_hosts import is_book_url
    origins = link.get('origin_materials') or []
    return bool(origins) and not link.get('direct_module_link') and all(is_book_url(str(o.get('url') or '')) for o in origins)


def _teacher_text(module, key):
    """The teacher's text; a lesson's timetable topic copied into its homework by the app is not a change."""
    text = ' '.join(str(module.get(key) or '').split())
    if key == 'homework_text' and text:
        title = str(module.get('title') or '')
        topic = ' '.join(str(module.get('topic') or (title.rsplit(' - ', 1)[-1] if title.count(' - ') >= 1 else '')).split())
        if text.casefold() == topic.casefold():
            return ''
    return text


def content_signature(module):
    texts = [_teacher_text(module, k) for k in ('note', 'homework_text', 'other_text')]
    return hashlib.sha256(json.dumps([texts, sorted(_links(module))], ensure_ascii=False).encode()).hexdigest()


def describe_change(old, new):
    """Short Danish description of what the teacher changed, or '' when nothing did."""
    if not old or old.get('error') or new.get('error') or content_signature(old) == content_signature(new):
        return ''
    parts = []
    added = sorted(title for title, url in _links(new) - _links(old) if title)
    removed = sorted(title for title, url in _links(old) - _links(new) if title)
    if added:
        parts.append(('Nyt materiale: ' if len(added) == 1 else 'Nye materialer: ') + ', '.join(added[:3]) + (' …' if len(added) > 3 else ''))
    if removed:
        parts.append('Fjernet: ' + ', '.join(removed[:3]) + (' …' if len(removed) > 3 else ''))
    labels = {'note': 'Lærerens besked', 'homework_text': 'Lektien', 'other_text': 'Øvrigt indhold'}
    for key, label in labels.items():
        before, after = _teacher_text(old, key), _teacher_text(new, key)
        if before != after:
            parts.append(label + ': ' + text_change(before, after))
    return '\n'.join(part if part.endswith(('.', '!', '?', '»', '…')) else part + '.' for part in parts)


def _quote(words, limit):
    text = ' '.join(words)
    return '«' + (text if len(text) <= limit else text[:limit].rsplit(' ', 1)[0] + ' …') + '»'


def text_pieces(before, after):
    """How a teacher text changed: kind 'new', 'emptied', 'rewritten' or 'edited', with the words added, removed and
    swapped (old, new). text is the new text. The notice's sentence and the change description are both made from it."""
    old, new = before.split(), after.split()
    pieces = dict(kind='edited', text=' '.join(new), added=[], removed=[], swaps=[])
    if not old:
        return dict(pieces, kind='new')
    if not new:
        return dict(pieces, kind='emptied')
    # Compare words without case and punctuation, so "4-8." and "4-8" are the same word.
    plain = lambda words: [w.strip('.,;:!?()«»"\'').casefold() for w in words]
    matcher = difflib.SequenceMatcher(None, plain(old), plain(new), autojunk=False)
    if matcher.ratio() < 0.4:
        return dict(pieces, kind='rewritten')  # Rewritten: the new text itself says the most.
    for op, i1, i2, j1, j2 in matcher.get_opcodes():
        if op == 'insert':
            pieces['added'].append(' '.join(new[j1:j2]))
        elif op == 'delete':
            pieces['removed'].append(' '.join(old[i1:i2]))
        elif op == 'replace':
            # A short edit like a date or room reads best as old → new, with the word before it.
            if i2 - i1 <= 4 and j2 - j1 <= 4:
                lead = 1 if i1 and j1 else 0
                pieces['swaps'].append((' '.join(old[i1 - lead:i2]), ' '.join(new[j1 - lead:j2])))
            else:
                pieces['added'].append(' '.join(new[j1:j2]))
    return pieces


def text_change(before, after, limit=150):
    """The words the teacher added or changed, quoted; removed words only when nothing was added."""
    found = text_pieces(before, after)
    if found['kind'] in ('new', 'rewritten'):
        return _quote(after.split(), limit)
    if found['kind'] == 'emptied':
        return 'teksten er fjernet'
    swaps = [_quote(old.split(), 60) + ' → ' + _quote(new.split(), 60) for old, new in found['swaps']]
    pieces = swaps + [('nyt: ' if swaps else '') + _quote(words.split(), limit) for words in found['added']]
    if pieces:
        return ' · '.join(pieces[:2]) + (' (+ flere ændringer)' if len(pieces) > 2 else '')
    return 'fjernet ' + ' · '.join(_quote(words.split(), limit) for words in found['removed'][:2])


def change_notice(old, new, today):
    """The notification for a changed lesson: (title, body) in plain words (lectio_core/app/notice_text.py)."""
    from lectio_core.app import notice_text
    added = sorted(title for title, url in _links(new) - _links(old) if title)
    removed = sorted(title for title, url in _links(old) - _links(new) if title)
    texts = [(key, text_pieces(_teacher_text(old, key), _teacher_text(new, key))) for key in ('note', 'homework_text', 'other_text')
             if _teacher_text(old, key) != _teacher_text(new, key)]
    return notice_text.lesson_changed(new, added, removed, texts, today)


def relevant_day(module, today):
    """Only lessons from today and the coming week; edits to old lessons are not news."""
    try:
        day = date.fromisoformat(str(module.get('module_date') or ''))
    except ValueError:
        return False
    return today <= day <= today + timedelta(days=7)


def focus_lessons(days, now):
    """(url, title, date) for lessons starting within five minutes or started under ten minutes ago."""
    result = []
    for day in days:
        for event in day.get('events', []):
            url = str(event.get('url') or '')
            if event.get('cancelled') or '/aktivitet/' not in url:
                continue
            try:
                start = datetime.fromisoformat(str(event.get('actual_start') or f"{day.get('date')}T{event.get('start')}:00"))
            except ValueError:
                continue
            if start - FOCUS_BEFORE <= now <= start + FOCUS_AFTER:
                result.append((url, str(event.get('title') or 'Modul'), str(day.get('date'))))
    return result


class LessonChanges:
    """Pending changes until their answer settles; notify(title, body, identifier, link) delivers a notice."""

    def __init__(self, notify):
        self.notify = notify
        self.pending = {}
        self.versions = {}
        self.lock = threading.Lock()

    def seen(self, old, new, today, queued):
        """Call with the saved and the freshly read lesson. Returns the description when it changed."""
        change = describe_change(old, new)
        if not change or not relevant_day(new, today):
            return ''
        # A version seen before is the page flipping back and forth, not a new change from the teacher.
        with self.lock:
            versions = self.versions.setdefault(str(new.get('url')), [])
            before, after = content_signature(old), content_signature(new)
            repeated = after in versions
            for version in (before, after):
                if version not in versions:
                    versions.append(version)
            del versions[:-8]
        if repeated:
            return ''
        # Simple: which lesson, and what changed in one plain sentence; the rest is in the module.
        title, shown = change_notice(old, new, today)
        self.notify(title, shown, 'lesson-change-' + str(new.get('url')), lesson_link(new.get('url')))
        if queued:
            with self.lock:
                self.pending[str(new.get('url'))] = (title, datetime.now())
        return change

    def settle(self, answers, now):
        """answers: url -> (status, updated ISO time). Sends the 'done' notice once per change."""
        with self.lock:
            pending = dict(self.pending)
        for url, (title, changed) in pending.items():
            status, updated = answers.get(url, ('', ''))
            try:
                fresh = _local_naive(datetime.fromisoformat(updated)) >= _local_naive(changed) if updated else False
            except ValueError:
                fresh = False
            message = None
            if fresh and status in ('done', 'missing', 'error', 'attention'):
                # The finished answer sends its own short notice; no second one here.
                with self.lock:
                    self.pending.pop(url, None)
                continue
            elif fresh and status == 'skipped':
                message = (title, 'Ændringen gav ingen nye opgaver.')
            elif _local_naive(now) - _local_naive(changed) > FOLLOW_UP:
                message = None
                with self.lock:
                    self.pending.pop(url, None)
                continue
            if message:
                self.notify(message[0], message[1], 'lesson-change-' + url, lesson_link(url))
                with self.lock:
                    self.pending.pop(url, None)


def _timetable(schedules):
    """url -> (date, event) for every lesson with its own page in the given week schedules."""
    rows = {}
    for schedule in schedules:
        for day in (schedule or {}).get('days', []):
            for event in day.get('events', []):
                url = str(event.get('url') or '')
                if url and not event.get('continues_before'):
                    rows.setdefault(url, (str(day.get('date') or ''), event))
    return rows


def _local_naive(moment):
    """A time as this Mac's own clock shows it, without a zone: a zoned time is turned into local time first."""
    return moment.astimezone().replace(tzinfo=None) if moment.tzinfo else moment


def _upcoming(day, event, now):
    now = _local_naive(now)
    """From now until a week ahead; a lesson that is over is not news."""
    try:
        parsed = date.fromisoformat(day)
        end = datetime.fromisoformat(f"{day}T{event.get('end') or '23:59'}:00")
    except ValueError:
        return False
    return now.date() <= parsed <= now.date() + timedelta(days=7) and end > now


def timetable_changes(old, new, now):
    """Notices (title, body, identifier, link) for what changed between two readings of the same weeks.

    old and new are lists of week schedules. A lesson that left these weeks may have been moved further
    ahead, so it is said to be removed or moved.
    """
    from lectio_core.app import notice_text
    before, after, notices = _timetable(old), _timetable(new), []
    today = now.date()
    for url, (day, event) in after.items():
        if not _upcoming(day, event, now):
            continue
        if url not in before:
            if not event.get('cancelled'):
                notices.append((*notice_text.timetable_new(event, day, today), 'timetable-' + url, lesson_link(url)))
            continue
        old_day, was = before[url]
        if event.get('cancelled'):
            # A cancelled lesson's room and time no longer matter.
            if not was.get('cancelled'):
                notices.append((*notice_text.timetable_cancelled(event, day, today), 'timetable-' + url, lesson_link(url)))
            continue
        changed = notice_text.timetable_changed(event, day, was, old_day, today)
        if changed:
            notices.append((*changed, 'timetable-' + url, lesson_link(url)))
    for url, (day, event) in before.items():
        if url not in after and not event.get('cancelled') and _upcoming(day, event, now):
            notices.append((*notice_text.timetable_removed(event, day, today), 'timetable-' + url, ''))
    return notices


def content_hints(old, new, now):
    """Lessons whose homework or note mark changed in the timetable: their pages are worth reading at once."""
    before = _timetable(old)
    return [url for url, (day, event) in _timetable(new).items()
            if url in before and not event.get('cancelled') and _upcoming(day, event, now)
            and (bool(event.get('homework')), bool(event.get('note'))) != (bool(before[url][1].get('homework')), bool(before[url][1].get('note')))]


NOTICE_SECONDS = 8
NOTICE_QUIET_SECONDS = 60
NEXT_WEEK_SECONDS = 60


def notice_pause(now):
    """Seconds between two looks for timetable changes and new messages: teachers change lessons and write on
    school days (06:30-18:00, Monday to Friday); at night and in weekends a minute is soon enough."""
    school_day = now.weekday() < 5 and (6, 30) <= (now.hour, now.minute) < (18, 0)
    return NOTICE_SECONDS if school_day else NOTICE_QUIET_SECONDS


class TimetableWatch:
    """Remembers each week's timetable and announces what changed since the last reading."""
    MANY = 4

    def __init__(self, notify, weeks=None):
        self.notify = notify
        self.weeks = dict(weeks or {})

    def seen(self, schedules, now):
        """schedules: week -> fresh schedule. Returns (number of changes, lesson urls to read again)."""
        # Only weeks read before, in the same format, can be compared.
        known = [week for week in schedules if week in self.weeks
                 and self.weeks[week].get('format_version') == schedules[week].get('format_version')]
        old, new = [self.weeks[week] for week in known], [schedules[week] for week in known]
        notices, hints = timetable_changes(old, new, now), content_hints(old, new, now)
        self.weeks.update(schedules)
        # Weeks that are over are forgotten. Never by counting from the last one: the app has saved every week the student
        # looked ahead to, and six of those pushed this week out, so nothing in it was ever a change.
        for week in [week for week in self.weeks if week < min(schedules, default='')]:
            del self.weeks[week]
        if len(notices) > self.MANY:
            # A reworked timetable is one notice, not a pile of them.
            from lectio_core.app import notice_text
            self.notify(*notice_text.timetable_many([title for title, *_ in notices]), 'timetable', 'lectio-app://open?page=overview')
        else:
            for notice in notices:
                self.notify(*notice)
        return len(notices), hints


class MessageWatch:
    """Announces a message once, when it turns up unread. known: the ids that were unread at the last reading
    (None the very first time, when what is already there is not news)."""
    MANY = 3

    def __init__(self, notify, known=None):
        self.notify = notify
        self.known = None if known is None else {str(item) for item in known}

    def seen(self, threads):
        """threads: the inbox rows (id, title, sender, unread). True when the set of unread messages changed."""
        unread = {str(thread.get('id')): thread for thread in threads if thread.get('unread') and thread.get('id')}
        new = [] if self.known is None else [thread for ident, thread in unread.items() if ident not in self.known]
        changed = self.known != set(unread)
        self.known = set(unread)
        from lectio_core.app import notice_text
        if len(new) > self.MANY:
            self.notify(*notice_text.messages_many(len(new), [thread.get('sender') for thread in new]), 'messages', MESSAGES_LINK)
        else:
            for thread in new:
                self.notify(*notice_text.message_new(thread.get('sender'), thread.get('title')), 'message-' + str(thread.get('id')), MESSAGES_LINK)
        return changed
