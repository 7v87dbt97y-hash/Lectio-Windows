"""Model pr. opgave (AI-indstillinger): which model does which of the app's small AI jobs.

Each job has a row on the settings page. "Automatisk" (nothing saved) is exactly what the app did before: the
quickest model for translations, the default model for summaries, and so on. A chosen model is tried first, and
the job's usual models still stand behind it, so a model that cannot answer does not leave the student without one.
Opgaveretter is the exception: there the choice is the default of its own model picker, and an error is shown.

The besvarelser and the module chat are not here: they follow the default model or the module's own choice, and a
changed model for a besvarelse would make the finished ones outdated. Træning is the model a new training starts on.
"""
import json
import threading
from pathlib import Path

from lectio_core.ai.chat_models import DEFAULT_REASONING_EFFORT, REASONING_EFFORTS

TASK_FILE = 'ai-task-models.json'
# id, the name on the page, what the job is, and what "Automatisk" does.
TASKS = (
    ('training', 'Træning', 'Øvelser og samtaler i en ny træning. En træning, der er i gang, beholder sin model.', 'Din standardmodel.'),
    ('translate', 'Oversættelse', 'Oversættelser af sætninger og forklaringer af fagord i Træning.',
     'Den hurtigste forbundne model (Claude Haiku, ellers GPT-6-Luna).'),
    ('words', 'Ord i en øvelse', 'De enkelte ord i en linje, du peger på i en øvelse.',
     'Claude Sonnet, når Claude er forbundet, ellers den hurtigste model.'),
    ('word_help', 'Ordforklaringer', 'Forklaringen, når du markerer et ord eller en sætning i en tekst.',
     'Den hurtige model hos din standardudbyder.'),
    ('summary', 'Resuméer', 'Resuméer af bogafsnit og præsentationer.', 'Din standardmodel.'),
    ('book_excerpt', 'Formler og forklaringer fra bøger', 'Udvælgelsen af bogens formler, modeller og forklaringer til et emne.',
     'Din standardmodel på lavt tænkeniveau.'),
    ('exam_feedback', 'Eksamensfeedback', 'Feedback på din besvarelse af et eksamenssæt.', 'Din standardmodel.'),
    ('review', 'Opgaveretter', 'Retning af din egen opgave, når du ikke vælger en model i Opgaveretter.', 'Din standardmodel.'),
)
TASK_IDS = tuple(task[0] for task in TASKS)
# The student waits for these: a newly chosen model starts on the low thinking level when it has one.
QUICK_TASKS = ('translate', 'words', 'word_help', 'book_excerpt')

_SOURCE = None


def valid_task_models(value):
    return isinstance(value, dict) and all(
        task in TASK_IDS and isinstance(choice, dict) and set(choice) == {'model', 'reasoning_effort'}
        and isinstance(choice['model'], str) and 1 <= len(choice['model']) <= 150
        and (choice['reasoning_effort'] is None or choice['reasoning_effort'] in REASONING_EFFORTS)
        for task, choice in value.items())


class TaskModelSettings:
    """The chosen models, kept in the account's own folder (ai-task-models.json)."""

    def __init__(self, directory, catalog=None):
        from lectio_core.foundation.storage import load_json
        self.file = Path(directory) / TASK_FILE
        self.catalog = catalog
        self.lock = threading.Lock()
        try:self.value = load_json(self.file, {}, validator=valid_task_models)
        except (OSError, ValueError):self.value = self._readable()

    def _readable(self):
        """The choices that can be read in a file from another version of the app: one job it does not know (or one
        damaged choice) must not put all the others back on Automatisk."""
        try:value = json.loads(self.file.read_text(encoding='utf-8'))
        except (OSError, ValueError):return {}
        return {task: choice for task, choice in value.items() if valid_task_models({task: choice})} if isinstance(value, dict) else {}

    def snapshot(self):
        with self.lock:chosen = {task: dict(choice) for task, choice in self.value.items()}
        return dict(tasks=[dict(id=ident, name=name, text=text, automatic=automatic) for ident, name, text, automatic in TASKS], chosen=chosen)

    def set(self, task, model=None, reasoning_effort=None):
        """Save the model for one job; no model means Automatisk again."""
        from lectio_core.foundation.storage import atomic_json
        if task not in TASK_IDS:raise ValueError('Den opgave findes ikke i AI-indstillingerne.')
        choice = None
        if model:
            if self.catalog is None:raise ValueError('Modellerne kunne ikke hentes. Prøv igen.')
            if reasoning_effort is None and task in QUICK_TASKS and any(level.get('id') == 'low' for level in self.catalog.require(model).get('reasoning_efforts') or []):
                reasoning_effort = 'low'
            found = self.catalog.selection(model, reasoning_effort)
            choice = dict(model=found['id'], reasoning_effort=found['reasoning_effort'])
        with self.lock:
            value = {key: item for key, item in self.value.items() if key != task}
            if choice:value[task] = choice
            atomic_json(self.file, value, validator=valid_task_models)
            self.value = value
        return self.snapshot()

    def _known(self, model):
        """False only when the model list already read no longer has the model. The list is never fetched here:
        that takes seconds, and this is asked on the way to every small answer."""
        catalog = self.catalog
        if catalog is None:return True
        try:
            with catalog.lock:cached = catalog.cached
            if not cached:return True
            return any(item.get('id') == model for item in (cached.get('models') or []) + (cached.get('older') or []))
        except Exception:return True

    def choice(self, task):
        """(model, effort) chosen for the job, or None for Automatisk and for a model the connection no longer has."""
        with self.lock:found = self.value.get(task)
        if not found or not self._known(found['model']):return None
        return found['model'], found.get('reasoning_effort') or DEFAULT_REASONING_EFFORT


def use_task_models(source):
    """Register where the choices are read; source(task) -> (model, effort) or None."""
    global _SOURCE
    _SOURCE = source


def task_model(task):
    """The student's own model for this job, or None when the job is on Automatisk."""
    try:value = _SOURCE(task) if _SOURCE else None
    except Exception:value = None
    if isinstance(value, (tuple, list)) and len(value) == 2 and isinstance(value[0], str) and value[0]:
        return value[0], value[1] or DEFAULT_REASONING_EFFORT
    return None
