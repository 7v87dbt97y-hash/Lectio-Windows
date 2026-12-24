"""Answers to a yes/no question about a lesson, kept between starts of the app.

Whether a lesson has work takes some forty rules over all its texts, and a start asks it of every saved lesson
several times: most of the two seconds the app took to open. The answer depends only on the lesson, the student's name
and the app's code, so it is kept under a fingerprint of exactly those. Any change gives another fingerprint, and the
rules are asked again."""
import hashlib
import json
import threading

from lectio_core.foundation.storage import atomic_json, load_json


class KeptAnswers:
    LIMIT = 20000

    def __init__(self):
        self.lock = threading.Lock(); self.file = None; self.revision = ''
        self.saved = {}; self.used = {}; self.changed = False

    def open(self, file, revision):
        """Take up the answers saved by the last run, when it ran the same code."""
        try: kept = load_json(file, {}, recover=False, validator=lambda value: isinstance(value, dict))
        except ValueError: kept = {}
        with self.lock:
            self.file, self.revision = file, revision
            answers = kept.get('answers') if kept.get('revision') == revision else None
            self.saved = {key: value for key, value in answers.items() if isinstance(value, bool)} if isinstance(answers, dict) else {}

    def ask(self, facts, rule):
        try: key = hashlib.sha256(json.dumps(facts, ensure_ascii=False).encode('utf-8', 'surrogatepass')).hexdigest()[:32]
        except (TypeError, ValueError): return rule()
        with self.lock: answer = self.used.get(key, self.saved.get(key))
        fresh = answer is None
        if fresh: answer = bool(rule())
        with self.lock:
            if len(self.used) >= self.LIMIT: self.used.clear()
            self.used[key] = answer; self.changed = self.changed or fresh
        return answer

    def save(self):
        """Only the answers this run has asked for are kept, so the file never grows with old lessons."""
        with self.lock:
            if not self.file or not self.changed: return
            self.changed = False; value = dict(revision=self.revision, answers=dict(self.used))
        try: atomic_json(self.file, value, backup=False, durable=False)
        except OSError: pass  # Only a faster start is lost.
