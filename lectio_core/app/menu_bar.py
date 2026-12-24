"""Today's lessons for the Mac's menu bar.

The native app shows the next lesson beside the clock and the day's lessons under it (native/MenuBar.swift).
The server sends it the day from the timetable the app itself shows, over the app's own socket (the one
notifications use), and again only when something changed. Every text is made here; the native app checks
them, chooses by the clock and draws.

A day is counted as sent only when the app answered that it took it, so a start where the app's socket is not
up yet is tried again. An account that is not connected sends an empty day: one student's lessons never stay
in the menu bar for the next. Only reads; nothing goes to Lectio.
"""
from __future__ import annotations

import json
import re
import socket
import sys
from pathlib import Path

from lectio_core.foundation.config import NATIVE_UI_DIR
from lectio_core.lessons.lesson_changes import lesson_link

# The native app reads at most this much of one request (DocumentWorkspace.receive).
READ_CAP = 32_768
MAX_LESSONS = 24
DAYS = ('Mandag', 'Tirsdag', 'Onsdag', 'Torsdag', 'Fredag', 'Lørdag', 'Søndag')
MONTHS = ('januar', 'februar', 'marts', 'april', 'maj', 'juni', 'juli', 'august', 'september', 'oktober', 'november', 'december')
_CLOCK = re.compile(r'([01]?\d|2[0-3])[:.]([0-5]\d)')


def minutes(text):
    """Minutes after midnight for '8:10' or '08.10'; None for anything else (a lesson with no time)."""
    text = str(text or '').strip()
    if text == '24:00':
        return 1440
    match = _CLOCK.fullmatch(text)
    return int(match[1]) * 60 + int(match[2]) if match else None


def _clock(value):
    return '%02d:%02d' % divmod(value, 60)


def _cut(text, limit):
    text = ' '.join(str(text or '').split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + '…'


def _name(event):
    """The team as the timetable's card names it ("3I DA"); a lesson with no team is named by its title."""
    course = _cut(event.get('course'), 60)
    if course:
        return course
    title = str(event.get('title') or '')
    return _cut(re.split(r'\s+[•·]\s+|\s+-\s+', title)[0], 60) or 'Modul'


def _short(event, name):
    """What stands beside the clock: the subject's code ("DA"), else the start of the name. The menu bar is narrow."""
    code = ' '.join(str(event.get('subject') or '').split())
    return code if 0 < len(code) <= 5 else _cut(name, 12)


def lessons(events):
    """A day's lessons with a time, in the order of the day."""
    rows = []
    for event in events or ():
        if not isinstance(event, dict):
            continue
        start, end = minutes(event.get('start')), minutes(event.get('end'))
        if start is None or end is None or end <= start:
            continue
        name = _name(event)
        place = [_cut(event.get('room'), 30), _cut(event.get('teacher'), 30)]
        state = 'cancelled' if event.get('cancelled') else 'changed' if event.get('changed') else ''
        rows.append((start, end, dict(start=_clock(start), end=_clock(end), short=_short(event, name), name=name,
                                       detail=' · '.join(part for part in place if part), state=state,
                                       link=lesson_link(event.get('url'))[:600])))
    rows.sort(key=lambda row: (row[0], row[1]))
    return [row[2] for row in rows[:MAX_LESSONS]]


def day_label(day):
    return '%s %d. %s' % (DAYS[day.weekday()], day.day, MONTHS[day.month - 1])


def day_payload(schedules, now, connected=True):
    """What the menu bar shows for now's day: its lessons from the weeks the app holds, or an empty day.

    known says whether the timetable holds that day at all, so "no lessons today" is not said about a day that
    was never read.
    """
    today = now.date()
    key = today.isoformat()
    found = None
    if connected:
        for schedule in (schedules or {}).values():
            for day in (schedule or {}).get('days', []) if isinstance(schedule, dict) else ():
                if isinstance(day, dict) and day.get('date') == key:
                    found = day
                    break
            if found is not None:
                break
    return dict(version=1, operation='menu_bar', date=key, day=day_label(today), connected=bool(connected),
                known=found is not None, lessons=lessons(found.get('events')) if found else [])


def encode(payload):
    """The request as one line. A day that would not fit the app's reading loses its last lessons, not its form."""
    payload = dict(payload, lessons=list(payload.get('lessons') or []))
    while True:
        line = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode() + b'\n'
        if len(line) < READ_CAP or not payload['lessons']:
            return line
        payload['lessons'].pop()


def send(payload, directory=None):
    """One try at handing the day to the native app; True when it answered that it took it."""
    if sys.platform != 'darwin':
        return False
    address = str(Path(directory or NATIVE_UI_DIR) / 'document-workspace.sock')
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(2)
        try:
            connection.connect(address)
            connection.sendall(encode(payload))
            from lectio_core.app.document_workspace import accepted_reply
            return accepted_reply(connection)
        except OSError:
            return False


class MenuBarFeed:
    """Sends a day when it differs from the last one the app took."""

    def __init__(self, send=send):
        self.send = send
        self.accepted = None

    def update(self, payload):
        text = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        if text == self.accepted:
            return False
        if not self.send(payload):
            return False
        self.accepted = text
        return True
