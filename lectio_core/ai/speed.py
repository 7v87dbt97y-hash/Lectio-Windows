"""Hurtig tilstand (AI-indstillinger): the same model answering faster, one switch per provider.

ChatGPT: Codex' "Fast" service tier ("priority"), which the ChatGPT login offers per model ("2x speed, increased
usage"). It uses more of the ChatGPT subscription, not money. Sent only for a model whose own entry in the
connected Codex' model list names that tier: a model without it is asked the ordinary way.

Claude: Claude Code's fast mode (`--settings {"fastMode": true}`). It is paid from the account's usage credits,
outside the subscription, and only some models have it. With usage credits off, Claude Code answers the ordinary
way and says why (fast_mode_disabled_reason); the settings page shows what Claude last said.

Gemini (Antigravity) has no such mode. Both switches are off until the student turns them on, and they change
only how fast the answer comes, never which model writes it: no finished answer becomes outdated by them.
"""
import threading
from pathlib import Path

CODEX_FAST_TIER = 'priority'
# Models Claude Code documents fast mode for (code.claude.com/docs/en/fast-mode); others stay at ordinary speed.
# Used until Claude Code has listed its models: from then on its own list says which have it (claude_catalog).
CLAUDE_FAST_MODELS = ('claude-opus-5-5', 'claude-fable-5-2', 'claude-opus-5')
SPEED_PROVIDERS = ('codex', 'claude')
SPEED_FILE = 'ai-speed.json'

_LOCK = threading.Lock()
_SOURCE = None
_CODEX_TIERS = {}  # model id -> its fast tier's description ('' when it has none), from the last model list
_CLAUDE_STATE = {}


def valid_speed_settings(value):
    return isinstance(value, dict) and set(value) <= set(SPEED_PROVIDERS) and all(isinstance(item, bool) for item in value.values())


class SpeedSettings:
    """The two switches, kept in the account's own folder (ai-speed.json)."""

    def __init__(self, directory):
        from lectio_core.foundation.storage import load_json
        self.file = Path(directory) / SPEED_FILE
        self.lock = threading.Lock()
        # An entry this version does not know turned both switches off: only what it knows is read.
        try:saved = load_json(self.file, {}, validator=lambda value: isinstance(value, dict))
        except (OSError, ValueError):saved = {}
        self.value = {provider: on for provider, on in saved.items() if provider in SPEED_PROVIDERS and isinstance(on, bool)}

    def snapshot(self):
        with self.lock:return {provider: self.value.get(provider) is True for provider in SPEED_PROVIDERS}

    def set(self, provider, on):
        from lectio_core.foundation.storage import atomic_json
        if provider not in SPEED_PROVIDERS or not isinstance(on, bool):raise ValueError('Hurtig tilstand findes ikke for den AI-udbyder.')
        with self.lock:
            value = dict(self.value, **{provider: on})
            atomic_json(self.file, value, validator=valid_speed_settings)
            self.value = value
        return self.snapshot()


def use_speed_settings(source):
    """Register where the switches are read; source() -> {'codex': bool, 'claude': bool}."""
    global _SOURCE
    _SOURCE = source


def fast_on(provider):
    try:value = _SOURCE() if _SOURCE else None
    except Exception:value = None
    return isinstance(value, dict) and value.get(provider) is True


def note_codex_models(models):
    """Remember which Codex models have the fast tier, from the connected Codex' own model list."""
    tiers = {}
    for item in models or []:
        ident = item.get('model') or item.get('id') if isinstance(item, dict) else None
        if not isinstance(ident, str) or not ident:continue
        found = next((tier for tier in item.get('serviceTiers') or [] if isinstance(tier, dict) and tier.get('id') == CODEX_FAST_TIER), None)
        tiers[ident] = str(found.get('description') or 'Fast')[:200] if found else ''
    with _LOCK:
        _CODEX_TIERS.clear()
        _CODEX_TIERS.update(tiers)


def codex_fast_description(model):
    """The fast tier's own description for this model ('2x speed, increased usage'), or None without one."""
    with _LOCK:
        value = _CODEX_TIERS.get(model)
    return value or None


def codex_service_tier(model):
    """'priority' when the ChatGPT switch is on and this model has the tier, else None (ordinary speed)."""
    if not fast_on('codex') or not codex_fast_description(model):return None
    return CODEX_FAST_TIER


_LOGGED = set()


def codex_speed_args(model):
    """The `codex exec` options for the fast tier: none at all when it is off, so the command is as before."""
    tier = codex_service_tier(model)
    if tier and model not in _LOGGED:
        _LOGGED.add(model)
        print('Hurtig tilstand: ChatGPT-turen med', model, 'bruger', tier, flush=True)
    return ['-c', 'service_tier="' + tier + '"'] if tier else []


def claude_fast_model(model):
    from lectio_core.ai import claude_catalog
    listed = claude_catalog.fast(model)
    return model in CLAUDE_FAST_MODELS if listed is None else listed


def claude_fast(model):
    """Whether this Claude turn asks for fast mode: the Claude switch is on and the model has it."""
    return claude_fast_model(model) and fast_on('claude')


def note_claude_turn(envelope, asked):
    """What Claude Code said about fast mode on a turn that asked for it ('on', or off and why)."""
    if not asked or not isinstance(envelope, dict) or 'fast_mode_state' not in envelope:return
    state = dict(state=str(envelope.get('fast_mode_state') or '')[:40], reason=str(envelope.get('fast_mode_disabled_reason') or '')[:80])
    with _LOCK:
        changed = _CLAUDE_STATE != state
        _CLAUDE_STATE.clear()
        _CLAUDE_STATE.update(state)
    if changed:
        print('Hurtig tilstand hos Claude:', state['state'] or 'ukendt', '(' + state['reason'] + ')' if state['reason'] else '', flush=True)


def claude_fast_status():
    with _LOCK:return dict(_CLAUDE_STATE)


def speed_status(settings):
    """The settings page's view: both switches, and what Claude last said about fast mode."""
    return dict(settings, claude_state=claude_fast_status(), claude_models=list(CLAUDE_FAST_MODELS))
