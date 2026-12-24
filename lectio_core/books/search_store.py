"""What the books' own sites answered, kept on this computer for the account.

The automatic reading looks the same topics, names and numbers up for every lesson, again and again. Remembered in
memory only, all of it was asked again after every start: some twenty minutes in which the hidden browser used two to
three processor cores. An answer is kept per book and question, so a book that is new to a subject is the only one asked.

Two kinds are kept. A page's own answer (the links on a search page) is what the book said, whatever the app makes of
it. What the app worked out itself (a chapter's pages, a reference that is not in the book) is only as good as the code
that did it, so it is dropped when that code has changed.
"""
import copy
import json
import time
import zlib
from contextvars import ContextVar
from pathlib import Path
from urllib.parse import urlsplit

from lectio_core.foundation.storage import atomic_json

DAY = 24 * 3600
ANSWER_SECONDS = 14 * DAY  # a published book's own text rarely changes
WORKED_SECONDS = 3 * DAY  # "opgave 19.6 is not in the book": the teacher's number may be right in the next edition
ENTRIES = 400  # kept per book; the oldest leave first
VERSION = 1

# "Opdatér helt" in a module: only answers from this time (time.time()) on are used, everything older is asked again.
FRESH_SINCE = ContextVar('lectio_fresh_book_answers', default=0)


class SearchStore:
    """{book: {question: (answered at, good until, answer)}}, one small file per book. Used on the app's loop only."""

    def __init__(self, folder, code=''):
        self.folder, self.code, self.books = Path(folder), str(code), {}

    def _path(self, book):
        host = (urlsplit(str(book or '')).hostname or '').lower()
        return self.folder / (host + '.json') if host and '/' not in host and not host.startswith('.') else None

    def _entries(self, book):
        path = self._path(book)
        if path is None:
            return {}
        if path not in self.books:
            try:
                saved = json.loads(path.read_text(encoding='utf-8'))
                rows = saved['answers'] if saved.get('version') == VERSION else {}
                same_code = saved.get('code') == self.code
                self.books[path] = {question: tuple(row) for question, row in rows.items()
                                    if len(row) == 4 and float(row[0]) and float(row[1]) and (row[3] or same_code)}
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                self.books[path] = {}  # no file yet, or a damaged one: the books are simply asked again
        return self.books[path]

    def get(self, book, question):
        """The answer kept for that question, or None when it is to be asked (again)."""
        entry = self._entries(book).get(question)
        now = time.time()
        # A clock that was set back leaves answers "from the future": they are not trusted for ever.
        if not entry or now >= entry[1] or entry[0] > now + 60 or entry[0] < FRESH_SINCE.get():
            return None
        return copy.deepcopy(entry[2])

    def put(self, book, question, answer, seconds=ANSWER_SECONDS, own=True):
        """own: the book's own answer. False for what the app worked out from it."""
        path = self._path(book)
        if path is None:
            return
        entries, now = self._entries(book), time.time()
        # What one start asked must not run out in the same minute again: each question has its own share of the time.
        share = 0.75 + zlib.crc32((path.name + question).encode('utf-8')) % 500 / 1000
        entries[question] = (now, now + seconds * share, copy.deepcopy(answer), bool(own))
        for old in [name for name, row in entries.items() if row[1] <= now]:
            del entries[old]
        for old in sorted(entries, key=lambda name: entries[name][0])[:max(0, len(entries) - ENTRIES)]:
            del entries[old]
        self._write(path, entries)

    def forget(self, book, question):
        entries = self._entries(book)
        if entries.pop(question, None) is not None:
            self._write(self._path(book), entries)

    def clear(self):
        """Signed out: the next account's books answer for themselves."""
        self.books.clear()
        for path in self.folder.glob('*.json') if self.folder.is_dir() else []:
            path.unlink(missing_ok=True)

    def _write(self, path, entries):
        try:
            self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
            atomic_json(path, dict(version=VERSION, code=self.code, answers={name: list(row) for name, row in entries.items()}),
                        backup=False, durable=False)
            path.chmod(0o600)
        except (OSError, ValueError, TypeError) as exc:  # a full disk: the answer is still remembered until the app closes
            print('Bogens svar kunne ikke gemmes:', path.name, type(exc).__name__, flush=True)
