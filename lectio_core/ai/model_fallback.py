"""Skift af model, når en AI-forbindelse har nået sin forbrugsgrænse (10.12.2026, bedt om).

When Claude says the 5-hour limit is reached, the same turn is run again on ChatGPT, then on Gemini, in that order,
with a model that fits the work: light work (Træning, its background work, the facit check, translations, word help,
summaries) goes to the fast models, larger work (the module chat, answers, file edits) to the stronger ones.

A provider that has reached its limit is remembered until the time it names ("resets 11:10am"), or for COOLDOWN
seconds when it names none. Until then no turn is started on it: on 10.12.2026 Træning's background work started
167 turns that each failed against the reached limit. Only when every provider is limited does the work stop, at
once and without starting a process.

The switch never writes the other model back into the student's choice: after the reset the chosen model is used again.
"""
import datetime
import re
import threading
import time

CLAUDE, CODEX, GEMINI = 'claude', 'codex', 'gemini'
ORDER = (CLAUDE, CODEX, GEMINI)
NAMES = {CLAUDE: 'Claude', CODEX: 'ChatGPT', GEMINI: 'Gemini'}

# The model each provider switches to, by the size of the work. Gemini has one model; its thinking is the difference.
TIERS = {
    'light': {CLAUDE: ('claude-haiku-5-5', 'low'), CODEX: ('gpt-6-luna', 'low'), GEMINI: ('gemini-4-hydrogen', 'low')},
    'heavy': {CLAUDE: ('claude-opus-5-5', 'medium'), CODEX: ('gpt-6.2-sol', 'medium'), GEMINI: ('gemini-4-hydrogen', 'high')},
}
# Træning's work made ahead and its facit check (asked for 10.12.2026): always the light Claude model first.
BACKGROUND_MODEL = TIERS['light'][CLAUDE]

COOLDOWN = 15 * 60          # seconds a provider rests after a limit that names no time
LONGEST_REST = 8 * 24 * 3600  # a named reset further away than this is not believed

_LIGHT_MODELS = ('claude-haiku', 'claude-sonnet', '-luna', '-terra')
_LIMIT_TEXTS = ('forbrug er midlertidigt begrænset', 'forbruget er opbrugt')

_lock = threading.Lock()
_until = {}
_local = threading.local()
# Only the running app switches and remembers (activate() at start). In a test process a turn runs as it always did:
# one test's limit would otherwise leave every later test seeing all providers resting, and a switch would start the
# Mac's real AI programs.
_active = False


def activate(on=True):
    """Turn switching and the memory of reached limits on (the app at start) or off; off also forgets the limits."""
    global _active
    with _lock:
        _active = bool(on)
        if not on:
            _until.clear()


def active():
    return _active


def provider_of(model):
    model = str(model or '')
    if model.startswith('claude-'):
        return CLAUDE
    if model.startswith('gemini-'):
        return GEMINI
    return CODEX


def tier_of(model):
    """The size of work a model chosen for it suggests, when the caller does not say."""
    model = str(model or '').casefold()
    return 'light' if any(part in model for part in _LIGHT_MODELS) else 'heavy'


def is_limit(error):
    """A failure that says the provider's usage limit is reached (the providers' own Danish messages)."""
    if getattr(error, 'limit', False):
        return True
    text = str(error or '').casefold()
    return any(part in text for part in _LIMIT_TEXTS)


_RESET = re.compile(r'resets?\s+(?:at\s+)?(?:(mon|tue|wed|thu|fri|sat|sun)[a-z]*,?\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?', re.I)
_DAYS = ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')


def reset_time(text, now=None):
    """The epoch second a limit message says it ends ("resets 11:10am", "resets Fri 3pm"), in the Mac's own time, or None."""
    found = _RESET.search(str(text or ''))
    if not found:
        return None
    day, hour, minute, half = found.group(1), int(found.group(2)), int(found.group(3) or 0), (found.group(4) or '').lower()
    if half == 'pm' and hour < 12:
        hour += 12
    elif half == 'am' and hour == 12:
        hour = 0
    if hour > 23 or minute > 59:
        return None
    current = datetime.datetime.fromtimestamp(time.time() if now is None else now)
    moment = current.replace(hour=hour, minute=minute, second=0, microsecond=0)
    # A time just passed is the reset that has not quite happened yet (a retry at 11:10:20 told "resets 11:10am"),
    # not the same time tomorrow: the short rest then applies.
    if not day and moment <= current < moment + datetime.timedelta(minutes=30):
        return None
    if day:
        moment += datetime.timedelta(days=(_DAYS.index(day.lower()) - moment.weekday()) % 7)
    while moment <= current:
        moment += datetime.timedelta(days=7 if day else 1)
    value = moment.timestamp()
    return value if value - current.timestamp() <= LONGEST_REST else None


def mark_limited(provider, detail='', now=None):
    """Remember that provider has reached its limit, until the time detail names (or COOLDOWN)."""
    now = time.time() if now is None else now
    until = reset_time(detail, now) or now + COOLDOWN
    with _lock:
        if not _active:
            return until
        if _until.get(provider, 0) < until:
            _until[provider] = until
    print('AI-forbrug: ' + NAMES.get(provider, provider) + ' har nået sin grænse; bruges igen fra '
          + datetime.datetime.fromtimestamp(until).strftime('%d/%m %H:%M') + '.', flush=True)
    return until


def limited_until(provider, now=None):
    now = time.time() if now is None else now
    with _lock:
        until = _until.get(provider, 0)
        if until and until <= now:
            _until.pop(provider, None)
            return None
        return until or None


def any_usable(now=None):
    """False only while every provider is resting after its limit: then work made ahead is not started at all."""
    return any(limited_until(provider, now) is None for provider in ORDER)


def clear():
    """Forget every limit (tests)."""
    with _lock:
        _until.clear()


def candidates(model, effort, tier=None, ready=None, now=None):
    """The (model, effort) pairs to try, in order: the chosen model, then the tier's model at each other provider
    (Claude, ChatGPT, Gemini). A provider resting after its limit, or one that is not ready (ready(model) gives a
    reason), is left out. The chosen model is kept even when it is not ready: its own error then says why."""
    tier = tier if tier in TIERS else tier_of(model)
    first = provider_of(model)
    found = []
    if model and limited_until(first, now) is None:
        found.append((model, effort))
    for provider in ORDER:
        if provider == first or limited_until(provider, now) is not None:
            continue
        other = tier_model(tier, provider)
        if ready is not None:
            try:
                if ready(other[0]):
                    continue
            except Exception:
                continue
        found.append(other)
    return found


def tier_model(tier, provider):
    """The tier's (model, effort) at provider. Google renames its models, so Gemini's is the account's own when the
    fixed id is not among those it lists: a quick one for light work, the strongest for larger work."""
    model, effort = TIERS[tier][provider]
    if provider == GEMINI:
        try:
            from lectio_core.ai.ai_providers import gemini_default_model, gemini_quick_model
            model = gemini_quick_model(model) if tier == 'light' else (gemini_quick_model(model, gemini_default_model()) if gemini_default_model() else model)
        except Exception:
            pass
    return model, effort


def all_limited_error():
    """The error when every provider rests: it says when the first one is back."""
    times = [until for until in (limited_until(provider) for provider in ORDER) if until]
    when = datetime.datetime.fromtimestamp(min(times)).strftime('%H:%M') if times else ''
    error = RuntimeError('Dit AI-forbrug er midlertidigt begrænset hos både Claude, ChatGPT og Gemini.'
                         + (' Prøv igen efter kl. ' + when + '.' if when else ' Prøv igen senere.'))
    error.limit = True
    return error


def run(turn, context, *, ready=None, interrupted=lambda: False, may_switch=lambda: True, label=''):
    """turn(context) for the chosen model, and again for the next model when a provider's limit stops it.

    context: the turn's context with _model and _reasoning_effort, and _tier ('light' or 'heavy') when the caller
    knows the size of the work (it is taken out; the turn never sees it). interrupted(): the work was stopped.
    may_switch(): nothing of the turn has been shown or written, so running it again elsewhere is safe.
    """
    context = dict(context)
    tier = context.pop('_tier', None)
    model, effort = context.get('_model'), context.get('_reasoning_effort')
    _local.switch = None
    if not _active:
        return turn(context)
    # Whether another provider is ready is asked only when it is needed: asking costs a login check.
    tried = candidates(model, effort, tier)
    if not tried:
        raise all_limited_error()
    last = None
    for name, level in tried:
        # A substitute may stand first: the chosen provider was already resting when the turn began.
        switched = name != model
        asked = dict(context, _model=name, _reasoning_effort=level) if switched else context
        if switched and ready is not None:
            try:
                if ready(name):
                    continue
            except Exception:
                continue
        if switched:
            print('AI-forbrug: ' + (label + ': ' if label else '') + 'skifter fra ' + str(model) + ' til ' + name
                  + ' (' + str(level) + ').', flush=True)
            _local.switch = dict(model=name, reasoning_effort=level, provider=NAMES[provider_of(name)], instead_of=model)
        try:
            return turn(asked)
        except Exception as exc:
            if not is_limit(exc) or interrupted():
                raise
            if limited_until(provider_of(name)) is None:
                mark_limited(provider_of(name), str(exc) + ' ' + str(getattr(exc, 'detail', '') or ''))
            if not may_switch():
                raise
            last = exc
    if not any_usable():
        raise all_limited_error()
    if last is not None:
        raise last
    # The chosen provider rests after its limit and no other one is ready (not logged in, not installed).
    error = RuntimeError('Dit ' + NAMES[provider_of(model)] + '-forbrug er midlertidigt begrænset, og ingen anden AI-forbindelse er klar. '
                         'Forbind ChatGPT eller Gemini under Forbindelser, eller prøv igen senere.')
    error.limit = True
    raise error


def last_switch():
    """The model the last run() in this thread switched to ({model, reasoning_effort, provider, instead_of}), or None."""
    return getattr(_local, 'switch', None)


def forget_switch():
    _local.switch = None
