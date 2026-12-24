"""What the study pages (service.py) remember: cards and when they come again, exams, questions to answers. One small file."""
import copy
import threading
from datetime import date
from pathlib import Path

from lectio_core.foundation.storage import atomic_json, load_json

EMPTY = dict(version=1, cards={}, made=[], days={}, exams=[], topics={}, done={}, defended={}, patterns={}, terms={}, assignments=None,
             notices=True, school={})


class StudyStore:
    def __init__(self, directory):
        self.path, self.lock = Path(directory)/'study.json', threading.RLock()
        saved = load_json(self.path, {}, validator=lambda value: isinstance(value, dict))
        self.data = {key: copy.deepcopy(saved.get(key, value)) if value is None or isinstance(saved.get(key), type(value)) else copy.deepcopy(value)
                     for key, value in EMPTY.items()}

    def save(self):
        with self.lock:
            atomic_json(self.path, self.data)

    def change(self, work):
        """work(data) under the lock, then saved. Returns what work returns."""
        with self.lock:
            result = work(self.data)
            self.save()
            return result


def today():
    return date.today()
