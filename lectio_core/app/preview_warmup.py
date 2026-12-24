"""The documents of the lessons that are about to begin, drawn before they are clicked.

Showing a Word file or a PDF in the app means converting it and drawing its pages, which takes seconds the first
time and nothing after that (document_preview keeps the pages per file content). While the app is on, this makes
that first time happen in the background, in the order the clock gives:

1. the lesson that is going on, or begins within five minutes (LEAD),
2. then the day's following lessons in the order they begin,
3. then the next day that has lessons.

A lesson that comes within the five minutes always goes before the rest, and is looked at again every round, so a
document made just before the lesson is ready too. Only files already on this Mac are drawn: nothing is fetched
from Lectio, no AI is asked and no program is opened. One document at a time, so the app stays quick meanwhile.
"""
from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta

LEAD = 300        # seconds before a lesson begins that its documents go first
ROUND = 30        # seconds between two looks at the clock
RECHECK = 600     # seconds before a lesson that is not near is looked through again
DAYS_AHEAD = 7    # how far ahead "the next day with lessons" is looked for


def _time(text):
    try:
        return datetime.fromisoformat(str(text))
    except (TypeError, ValueError):
        return None


def lesson_order(schedules, now, lead=LEAD):
    """The lessons whose documents are made ready, most pressing first: [{url, start, end, urgent}].

    schedules: the week timetables ({week: {days: [{date, events: [...]}]}}). A cancelled lesson, one without an
    address and one that has ended are left out. A lesson shown in several weeks' copies counts once.
    """
    seen, lessons = set(), []
    for schedule in list((schedules or {}).values()):
        for day in (schedule or {}).get('days') or []:
            for event in (day or {}).get('events') or []:
                url, start, end = event.get('url'), _time(event.get('actual_start')), _time(event.get('actual_end'))
                if not url or not start or event.get('cancelled') or url in seen:
                    continue
                end = end if end and end > start else start + timedelta(minutes=70)
                if end <= now or start.date() > now.date() + timedelta(days=DAYS_AHEAD):
                    continue
                seen.add(url)
                lessons.append(dict(url=url, start=start, end=end, urgent=start - now <= timedelta(seconds=lead)))
    lessons.sort(key=lambda lesson: (not lesson['urgent'], lesson['start']))
    # After today's lessons: the next day that has any (tomorrow, or Monday on a Friday afternoon).
    later = sorted({lesson['start'].date() for lesson in lessons if lesson['start'].date() > now.date()})
    kept = {now.date(), *later[:1]}
    return [lesson for lesson in lessons if lesson['urgent'] or lesson['start'].date() in kept]


class PreviewWarmup:
    """Draws the coming lessons' documents in the background, one at a time.

    documents(url) gives a lesson's documents as [(key, draw)]: key changes when the file does, and draw() makes
    its pages (and may return the key the file has afterwards, when drawing it changed the file). A document is
    drawn once per key; one that fails is tried again when its lesson is looked through the next time.
    """

    def __init__(self, schedules, documents, clock=datetime.now, lead=LEAD, recheck=RECHECK, ready=lambda: True):
        self.schedules, self.documents, self.clock, self.lead, self.recheck, self.ready = schedules, documents, clock, lead, recheck, ready
        self.done = set()       # keys of documents already drawn
        self.checked = {}       # url -> when the lesson was last looked through (monotonic seconds)
        self.stop = threading.Event()
        self.thread = None

    def order(self):
        try:
            return lesson_order(self.schedules(), self.clock(), self.lead)
        except Exception:
            return []

    def next_lesson(self, moment=None):
        """The most pressing lesson that is due for a look, or None when all are done for now."""
        moment = time.monotonic() if moment is None else moment
        for lesson in self.order():
            last = self.checked.get(lesson['url'])
            # A lesson that is near is looked at every round; the others once in a while.
            if last is None or (lesson['urgent'] and moment - last >= ROUND) or moment - last >= self.recheck:
                return lesson
        return None

    def warm(self, lesson, moment=None):
        """Draw the lesson's documents that are not drawn yet; returns how many were drawn.

        Stops between two documents when a lesson has come within the five minutes meanwhile, so that one goes first.
        """
        self.checked[lesson['url']] = time.monotonic() if moment is None else moment
        try:
            documents = list(self.documents(lesson['url']) or [])
        except Exception:
            return 0
        drawn = 0
        for key, draw in documents:
            if self.stop.is_set():
                break
            if key in self.done:
                continue
            if not lesson['urgent'] and drawn:
                pressing = self.next_lesson()
                if pressing and pressing['urgent'] and pressing['url'] != lesson['url']:
                    self.checked.pop(lesson['url'], None)  # Not finished: it is taken up again after the pressing one.
                    break
            try:
                after = draw()
            except Exception:
                continue  # A file that cannot be drawn now (open in Word, half written) is tried again next time.
            self.done.add(key)
            if after:
                self.done.add(after)
            drawn += 1
        if len(self.done) > 4000:
            self.done.clear()
        return drawn

    def step(self):
        """One round: the most pressing lesson due is made ready. True when a lesson was looked through."""
        if not self.ready():
            return False
        lesson = self.next_lesson()
        if lesson is None:
            return False
        self.warm(lesson)
        return True

    def run(self, wait=ROUND):
        while not self.stop.is_set():
            try:
                worked = self.step()
            except Exception:
                worked = False
            # More lessons are waiting: on to the next after a short breath; otherwise until the clock has moved.
            self.stop.wait(1 if worked else wait)

    def start(self):
        if self.thread is None:
            self.thread = threading.Thread(target=self.run, name='preview-warmup', daemon=True)
            self.thread.start()
        return self

    def close(self):
        self.stop.set()
