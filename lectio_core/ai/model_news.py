"""Nye modeller (22.12.2026, bedt om): what has come since last, and newer versions of the models the student uses.

A chosen model never changes by itself. When a later version of it is on the connection (Opus 5.5 → 5.6), the settings
page offers it, and one press moves the default and the choices under Model pr. opgave. "Behold mine" is remembered for
that version only: the next one is offered again. A module's own choice and a training already begun keep their model.
"""
import hashlib
import json
import threading
from pathlib import Path

from lectio_core.ai.claude_catalog import family_version, newer, _padded

NEWS_FILE = 'ai-model-news.json'
LATEST = 6  # how many arrivals are remembered

_SOURCE = None


def _valid(value):
    return (isinstance(value, dict) and isinstance(value.get('seen', {}), dict) and all(isinstance(ids, list) for ids in value.get('seen', {}).values())
            and isinstance(value.get('kept', {}), dict) and isinstance(value.get('new', []), list))


class ModelNews:
    def __init__(self, directory, catalog, chats, tasks):
        from lectio_core.foundation.storage import load_json
        self.file, self.catalog, self.chats, self.tasks = Path(directory) / NEWS_FILE, catalog, chats, tasks
        self.lock = threading.Lock()
        try:self.value = load_json(self.file, {}, validator=_valid)
        except (OSError, ValueError):self.value = {}
        catalog.on_load = self.note

    def _save(self, value):
        from lectio_core.foundation.storage import atomic_json
        self.value = value
        try:atomic_json(self.file, value, validator=_valid)
        except (OSError, ValueError):pass

    def note(self, found):
        """A list has just been read: remember what is new. A provider's first list is all known, not all new."""
        from lectio_core.ai import claude_catalog
        with self.lock:
            seen = {provider: list(ids) for provider, ids in self.value.get('seen', {}).items()}
            new, before = list(self.value.get('new', [])), json.dumps(seen, sort_keys=True)
            for provider in ('codex', 'claude', 'gemini'):
                if provider == 'claude' and not claude_catalog.live():continue  # the fixed list says nothing about news
                shown = [model for model in found.get('models') or [] if model.get('provider') == provider]
                ids = [model['id'] for model in shown + [model for model in found.get('older') or [] if model.get('provider') == provider]]
                if not ids:continue
                if provider in seen:new += [dict(id=model['id'], name=model['name']) for model in shown if model['id'] not in seen[provider]]
                seen[provider] = list(dict.fromkeys(seen.get(provider, []) + ids))
            if json.dumps(seen, sort_keys=True) != before:self._save(dict(self.value, seen=seen, new=new[-LATEST:]))

    def _uses(self):
        """(where, what it is called, model, effort) for the choices a press on the button moves."""
        default = self.chats.model_defaults
        uses = [('', 'Standard for alle moduler', default['model'], default.get('reasoning_effort'))]
        value = self.tasks.snapshot()
        names = {task['id']: task['name'] for task in value['tasks']}
        return uses + [(task, names.get(task, task), choice['model'], choice.get('reasoning_effort')) for task, choice in value['chosen'].items()]

    def _models(self):
        with self.catalog.lock:cached = self.catalog.cached
        return (cached or {}).get('models') or [], (cached or {}).get('older') or []

    def offers(self):
        from lectio_core.ai.ai_providers import provider_for_model
        shown, older = self._models()
        names = {model['id']: model['name'] for model in shown + older}
        kept, found = self.value.get('kept', {}), {}
        for where, name, model, effort in self._uses():
            later = [item['id'] for item in shown if item.get('provider') == provider_for_model(model) and newer(item['id'], model)]
            if not later:continue
            best = max(later, key=lambda ident:_padded(family_version(ident)[1]))
            if kept.get(model) == best:continue
            offer = found.setdefault(model, {'from': model, 'to': best, 'from_name': names.get(model, model), 'to_name': names[best], 'uses': []})
            offer['uses'].append(name)
        return list(found.values())

    def status(self):
        shown, _ = self._models()
        if not shown:return {}
        revision = hashlib.sha256(json.dumps([[m['id'], m['name'], bool(m.get('fast')), [e['id'] for e in m['reasoning_efforts']]] for m in shown]).encode()).hexdigest()[:12]
        return dict(revision=revision, offers=self.offers(), new=list(self.value.get('new', [])))

    def switch(self):
        """The one button: every offered choice goes to the newer version, on its thinking level when that has it."""
        moves = {offer['from']: offer['to'] for offer in self.offers()}
        for where, _, model, effort in self._uses():
            if model not in moves:continue
            levels = [level['id'] for level in self.catalog.require(moves[model])['reasoning_efforts']]
            effort = effort if effort in levels else None
            if where:self.tasks.set(where, moves[model], effort)
            else:self.chats.configure_model_defaults(dict(model=moves[model], reasoning_effort=effort))
        return self.status()

    def keep(self):
        """"Behold mine": these versions are not offered again."""
        offers = self.offers()
        with self.lock:self._save(dict(self.value, kept=dict(self.value.get('kept', {}), **{offer['from']: offer['to'] for offer in offers})))
        return self.status()


def use_model_news(source):
    """Register the running app's ModelNews; None in tests."""
    global _SOURCE
    _SOURCE = source


def status():
    try:return _SOURCE.status() if _SOURCE is not None else {}
    except Exception:return {}
