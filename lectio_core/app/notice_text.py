"""The words of every macOS notification the app sends, in one place.

A notice is read at a glance by a student, so it is written the way a classmate would say it:

* the title says which lesson: "Dansk i dag", "Engelsk i morgen", "Historie på mandag",
* the body is one plain sentence about what happened,
* no course codes ("3I DA"), no date shorthand ("fr 27/11"), no file endings (".pptx"), no arrows, guillemets or
  middle dots, no "(+2 mere)", times as people write them ("kl. 9.30"), and never a raw error text.

Each function returns (title, body). Which notice is sent, when, and what it opens is decided by its caller.
"""
import re
import unicodedata
from datetime import date, datetime

from lectio_core.foundation.config import SUBJECT_LABELS

WEEKDAYS = ('mandag', 'tirsdag', 'onsdag', 'torsdag', 'fredag', 'lørdag', 'søndag')
MONTHS = ('januar', 'februar', 'marts', 'april', 'maj', 'juni', 'juli', 'august', 'september', 'oktober', 'november', 'december')
_TEAM_SUBJECT = re.compile(r'\b\d+(?:\.\d+)?[A-ZÆØÅa-zæøå]*\s+(' + '|'.join(sorted(SUBJECT_LABELS, key=len, reverse=True)) + r')\b', re.I)
_FILE_ENDING = re.compile(r'(?i)\.(?:pptx?|ppsx?|key|odp|docx?|odt|rtf|txt|pdf|xlsx?|csv|png|jpe?g|mp[34]|mov|zip)$')
BODY_LIMIT = 150


def _day(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value or '')[:10])
    except ValueError:
        return None


def day_words(day, today, bare=False):
    """'i dag', 'i morgen', 'på fredag', 'fredag d. 4. december' ('' when the day is not known).
    bare: 'fredag' without 'på', for "flyttet til fredag"."""
    day, today = _day(day), _day(today)
    if day is None or today is None:
        return ''
    distance = (day - today).days
    if distance == 0:
        return 'i dag'
    if distance == 1:
        return 'i morgen'
    if distance == -1:
        return 'i går'
    if 2 <= distance <= 6:
        return ('' if bare else 'på ') + WEEKDAYS[day.weekday()]
    return f'{WEEKDAYS[day.weekday()]} d. {day.day}. {MONTHS[day.month - 1]}'


def clock(text):
    """'09:30' -> '9.30', as a time is written in Danish; anything else is left as it is."""
    found = re.fullmatch(r'\s*(\d{1,2})[:.](\d{2})\s*', str(text or ''))
    return f'{int(found[1])}.{found[2]}' if found else str(text or '').strip()


def subject_name(title='', subject='', course='', topic=''):
    """What the student calls the lesson: 'Dansk' for '… - 3I DA • anor • 5.28'.

    A lesson without a known subject is called by its own topic ("Julehygge"), else by its team as Lectio writes it."""
    explicit = str(subject or '').strip()
    if explicit.upper() in SUBJECT_LABELS:
        return SUBJECT_LABELS[explicit.upper()]
    if explicit.casefold() in {label.casefold() for label in SUBJECT_LABELS.values()}:
        return next(label for label in SUBJECT_LABELS.values() if label.casefold() == explicit.casefold())
    for text in (course, title):
        found = _TEAM_SUBJECT.search(str(text or ''))
        if found:
            return SUBJECT_LABELS[found[1].upper()]
    title = str(title or '')
    # "fr 27/11 3. modul - 3I div • cabc • 5.28 - Julehygge": the part after the team is the lesson's topic.
    head, _, rest = title.partition(' - ') if re.match(r'^\w{2}\s+\d+/\d+', title) else ('', '', title)
    own_topic = str(topic or '').strip() or (rest.rsplit(' - ', 1)[1].strip() if ' - ' in rest else '')
    if own_topic:
        return own_topic
    team = str(course or '').strip() or rest.split('•')[0].strip()
    return team or explicit or 'Modulet'


def lesson_title(title='', subject='', day=None, today=None, course='', topic=''):
    """The notice's title: which lesson it is about ("Dansk i dag")."""
    name = subject_name(title, subject, course, topic)
    when = day_words(day, today or date.today())
    return (name + ' ' + when).strip()


def material_name(title):
    """A material as it is spoken of: "Billedanalyse" for "Billedanalyse.pptx", the first part of a long book link."""
    text = ' '.join(unicodedata.normalize('NFC', str(title or '')).split())
    if re.match(r'(?i)^https?://', text):
        return 'et link'
    text = text.split(' | ')[0].strip()
    text = _FILE_ENDING.sub('', text).replace('_', ' ').strip(' .:–-') or 'et materiale'
    return text if len(text) <= 48 else text[:47].rsplit(' ', 1)[0] + '…'


def listed(names):
    """'A', 'A og B', 'A, B og C'."""
    names = [name for name in names if name]
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' og ' + names[-1] if names else ''


def sentence(text, limit=BODY_LIMIT):
    """One short line that ends like a sentence."""
    text = ' '.join(str(text or '').split())
    if len(text) > limit:
        text = text[:limit - 1].rsplit(' ', 1)[0].rstrip(' ,;:–-') + '…'
    return text if not text or text.endswith(('.', '!', '?', '…')) else text + '.'


def _quote(text, limit=90):
    text = ' '.join(str(text or '').split())
    return text if len(text) <= limit else text[:limit - 1].rsplit(' ', 1)[0] + '…'


_TEXT_NAMES = {'note': ('Ny besked fra læreren', 'sin besked', 'Læreren har slettet sin besked'),
               'homework_text': ('Ny lektie', 'lektien', 'Lektien er fjernet'),
               'other_text': ('Nyt på modulet', 'teksten på modulet', 'Teksten på modulet er slettet')}


def text_changed(key, pieces):
    """One sentence about a changed teacher text. pieces: lesson_changes.text_pieces(before, after)."""
    fresh, name, gone = _TEXT_NAMES[key]
    kind = pieces['kind']
    if kind in ('new', 'rewritten'):
        return sentence(fresh + ': ' + _quote(pieces['text']))
    if kind == 'emptied':
        return gone + '.'
    if pieces['swaps']:
        old, new = pieces['swaps'][0]
        return sentence(f'Læreren har rettet "{_quote(old, 40)}" til "{_quote(new, 40)}" i {name}')
    if pieces['added']:
        return sentence(f'Læreren har tilføjet i {name}: ' + _quote(pieces['added'][0]))
    return f'Læreren har slettet noget i {name}.'


def lesson_changed(new, added, removed, texts, today):
    """A teacher changed a lesson. added/removed: material titles; texts: [(key, text_pieces)] in page order."""
    parts = []
    added, removed = [material_name(title) for title in added], [material_name(title) for title in removed]
    put = 'Læreren har lagt ' + (listed(added) if len(added) <= 3 else f'{len(added)} nye materialer') + ' på modulet' if added else ''
    took = (listed(removed) if len(removed) <= 3 else f'{len(removed)} materialer') if removed else ''
    if put and took:
        parts.append(put + ' og fjernet ' + took)
    elif put:
        parts.append(put)
    elif took:
        parts.append('Læreren har fjernet ' + took)
    parts += [text_changed(key, pieces) for key, pieces in texts]
    body = sentence(parts[0]) if parts else 'Læreren har ændret modulet.'
    if len(parts) > 1 and len(body) < BODY_LIMIT - 40:
        body += ' Der er også ændret andet.'
    return lesson_title(new.get('title'), new.get('subject'), new.get('module_date'), today), body


def nothing_new(title, subject, day, today):
    return lesson_title(title, subject, day, today), 'Ændringen gav ingen nye opgaver.'


def answer_ready(title, subject, day, today, status, tasks=0, error=''):
    """A finished or stopped answer. What is missing, or why it stopped, is shown in the lesson itself."""
    where = lesson_title(title, subject, day, today)
    if status == 'done':
        return where, 'Din besvarelse er færdig.' if tasks <= 1 else f'Dine {tasks} besvarelser er færdige.'
    if status == 'missing' and not error:
        return where, 'Besvarelsen er lavet, men noget mangler. Åbn modulet for at se hvad.'
    return where, 'Besvarelsen blev ikke færdig. Åbn modulet for at se hvorfor.'


def deck_ready(title, subject, day, today):
    return lesson_title(title, subject, day, today), 'Din PowerPoint er klar.'


def tasks_removed(title, subject, day, today, materials, count, replaced=False):
    """Tasks left the lesson because the teacher took their material off it, or changed it."""
    names = listed([material_name(name) for name in dict.fromkeys(materials)][:3]) or 'et materiale'
    one = count == 1
    if replaced:
        body = f'Læreren har ændret {names}, og {"opgaven" if one else "opgaverne"} står der ikke mere. {"Den" if one else "De"} er taget ud.'
    else:
        body = f'Læreren har fjernet {names}, så {"opgaven" if one else f"de {count} opgaver"} derfra er taget ud.'
    return lesson_title(title, subject, day, today), sentence(body, 170)


def tasks_returned(title, subject, day, today, count):
    body = 'Opgaven er tilbage, og din besvarelse er sat ind igen.' if count == 1 else f'De {count} opgaver er tilbage, og dine besvarelser er sat ind igen.'
    return lesson_title(title, subject, day, today), body


def _event_title(event, day, today):
    return lesson_title(event.get('title'), event.get('subject'), day, today, course=event.get('course'), topic=event.get('topic'))


def _hours(event):
    start, end = clock(event.get('start')), clock(event.get('end'))
    return 'kl. ' + (start or '?') + ('–' + end if end else '')


def _start(event):
    return 'kl. ' + (clock(event.get('start')) or '?')


def timetable_new(event, day, today):
    room = str(event.get('room') or '').strip()
    return _event_title(event, day, today), f'Nyt modul {_hours(event)}' + (f' i lokale {room}' if room else '') + '.'


def timetable_cancelled(event, day, today):
    return _event_title(event, day, today), f'Modulet {_start(event)} er aflyst.'


def timetable_removed(event, day, today):
    return _event_title(event, day, today), f'Modulet {_start(event)} står ikke længere i skemaet.'


def timetable_changed(event, day, was, old_day, today):
    """A lesson that is held, with what is different about it now: back on, moved, another room, another teacher."""
    parts = []
    if was.get('cancelled') and not event.get('cancelled'):
        parts.append(f'Modulet {_start(event)} holdes alligevel')
    if (old_day, was.get('start'), was.get('end')) != (day, event.get('start'), event.get('end')):
        before = (day_words(old_day, today, bare=True) + ' ' if old_day != day else '') + _start(was)
        after = (day_words(day, today, bare=True) + ' ' if old_day != day else '') + _hours(event)
        parts.append(('Det' if parts else 'Modulet') + f' er flyttet fra {before} til {after}')
    room, old_room = str(event.get('room') or '').strip(), str(was.get('room') or '').strip()
    if room != old_room:
        parts.append((f'Modulet {_start(event)} er flyttet til lokale {room}' if room else f'Modulet {_start(event)} har ikke noget lokale endnu') if not parts
                     else (f'Det er i lokale {room}' if room else 'Det har ikke noget lokale endnu'))
    teacher, old_teacher = str(event.get('teacher') or '').strip(), str(was.get('teacher') or '').strip()
    if teacher != old_teacher:
        parts.append((f'Modulet {_start(event)} har fået ny lærer' if not parts else 'Der er ny lærer') + (f': {teacher}' if teacher else ''))
    return (_event_title(event, day, today), sentence('. '.join(parts), 170)) if parts else None


def timetable_many(titles):
    """Many changes at once are one notice. titles: the lesson titles of the changes ("Dansk i dag")."""
    names = list(dict.fromkeys(title for title in titles if title))
    shown = listed(names[:2])
    return 'Skemaet er ændret', sentence(f'Der er {len(titles)} ændringer' + (f', blandt andet i {shown}' if shown else ''), 170)


def assignment_new(title, subject, deadline):
    return 'Ny aflevering' + (f' i {subject}' if subject else ''), sentence(_quote(title or 'Uden titel', 100) + (f' skal afleveres {deadline}' if deadline else ''), 170)


def assignments_many(count):
    return 'Nye afleveringer', f'Der er lagt {count} nye afleveringer i Lectio.'


def message_new(sender, subject):
    # A message's subject is the sender's own words: shown as written, shortened only.
    return 'Besked fra ' + _quote(sender or 'Lectio', 60), _quote(subject or 'Ny besked', 140)


def messages_many(count, senders):
    people = list(dict.fromkeys(_quote(sender or 'Lectio', 40) for sender in senders))
    return f'{count} nye beskeder', sentence('Fra ' + (', '.join(people[:3]) + ' og flere' if len(people) > 3 else listed(people)), 160)
