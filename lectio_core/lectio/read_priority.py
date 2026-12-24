"""Lectio reads in priority order: the open lesson, then the one now or next, then today, then the week.

The app reads a whole week of lessons at once through a few shared slots. Without an order the
lesson the student is looking at could wait behind twenty others. A read's priority travels in a
context variable, so every page and file the lesson reads inherits it.
"""
import asyncio
import heapq
import itertools
from contextvars import ContextVar
from datetime import datetime, timedelta

OPEN, NOW, TODAY, LATER = 0, 1, 2, 3
PRIORITY = ContextVar('lectio_read_priority', default=LATER)


class PrioritySlots:
    """A semaphore whose free slot goes to the waiting read with the highest priority (lowest number)."""

    def __init__(self, size):
        self.free = size
        self.waiting = []
        self.order = itertools.count()

    async def __aenter__(self):
        if self.free > 0 and not self.waiting:
            self.free -= 1
            return self
        future = asyncio.get_running_loop().create_future()
        entry = [PRIORITY.get(), next(self.order), future]
        heapq.heappush(self.waiting, entry)
        try:
            await future
        except BaseException:
            if future.done() and not future.cancelled():
                self._release()  # The slot was handed over just as the read was cancelled.
            else:
                entry[2] = None
            raise
        return self

    async def __aexit__(self, *_):
        self._release()

    def _release(self):
        while self.waiting:
            _, _, future = heapq.heappop(self.waiting)
            if future is not None and not future.done():
                future.set_result(None)
                return
        self.free += 1


def _start_end(day, event):
    start = datetime.fromisoformat(str(event.get('actual_start') or f"{day.get('date')}T{event.get('start')}:00"))
    try:
        end = datetime.fromisoformat(f"{day.get('date')}T{event.get('end')}:00")
    except ValueError:
        end = start + timedelta(minutes=70)
    return start, max(end, start)


def current_lessons(days, now, *, ahead=None, after=timedelta(minutes=90)):
    """(url, title, date, phase) for the lessons that matter now: the one going on, the one before and the next one today.

    phase is 'start' from five minutes before to ten after the start (teachers change lessons then),
    'running' during the lesson, 'previous' for today's last ended lesson up to `after` after its end
    (material is often put out after class) and 'next' for today's next lesson (within `ahead`, if given).
    """
    running, ended, upcoming = [], [], []
    for day in days:
        for event in day.get('events', []):
            url = str(event.get('url') or '')
            if event.get('cancelled') or '/aktivitet/' not in url:
                continue
            try:
                start, end = _start_end(day, event)
            except ValueError:
                continue
            row = (url, str(event.get('title') or 'Modul'), str(day.get('date')))
            if start - timedelta(minutes=5) <= now <= start + timedelta(minutes=10):
                running.append(row + ('start',))
            elif start <= now <= end:
                running.append(row + ('running',))
            elif end < now <= end + after and start.date() == now.date():
                ended.append((end, row + ('previous',)))
            elif now < start and start.date() == now.date() and (ahead is None or start <= now + ahead):
                upcoming.append((start, row + ('next',)))
    shown = {row[0] for row in running}
    latest = max((end for end, row in ended if row[0] not in shown), default=None)
    nearest = min((start for start, row in upcoming if row[0] not in shown), default=None)
    return (running + [row for end, row in ended if end == latest and row[0] not in shown]
            + [row for start, row in upcoming if start == nearest and row[0] not in shown])


def lesson_priority(url, open_url, days, now):
    """How soon a lesson is needed: open, now/next, later today, or later."""
    if url and url == open_url:
        return OPEN
    if any(row[0] == url for row in current_lessons(days, now)):
        return NOW
    today = now.date().isoformat()
    if any(day.get('date') == today and any(e.get('url') == url for e in day.get('events', [])) for day in days):
        return TODAY
    return LATER
