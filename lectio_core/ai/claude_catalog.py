"""Claude's models as Claude Code itself lists them (22.12.2026, bedt om).

ChatGPT's and Gemini's models have always come from the connection; Claude's were written in the code, so Opus 5.6 was
missing until somebody added it. Claude Code answers its "initialize" request with the models of the signed-in account,
their thinking levels and which of them have fast mode. No turn is run, so it costs nothing of the subscription.

A question that fails never empties the list: the last good answer is kept on the Mac (ai-models.json), and before
there is one, the fixed list in ai_providers stands. Only the running app asks (activate() at start); a test never
starts the Mac's real Claude Code. What the reply says about the account is used for one thing, whether anybody is
signed in, and is neither kept nor logged.
"""
import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path

MODELS_FILE = 'ai-models.json'
ASK_AGAIN = 3600  # seconds; a new Claude Code is asked at once, since new models come with it
ASK_SECONDS = 12  # it answers in 1-2 s; AI-indstillinger waits 30 s for the lists of all three programs together
SHOWN_PER_FAMILY = 2  # the newest and the one before it; the rest only when the student has chosen one
_FIELDS = ('value', 'resolvedModel', 'displayName', 'description', 'supportedEffortLevels', 'supportsFastMode')
EFFORT_TEXT = {'low': 'Hurtigst, til enkle opgaver', 'medium': 'God balance mellem tid og grundighed', 'high': 'Grundigere ræsonnement',
               'xhigh': 'Meget grundigt', 'max': 'Mest grundigt, langsomst'}
FAMILY_TEXT = {'opus': 'Til krævende opgaver og hverdagsbrug', 'fable': 'Til de allersværeste opgaver',
               'sonnet': 'Hurtig og stærk til de fleste opgaver', 'haiku': 'Hurtigst, til korte svar'}

_lock = threading.Lock()
_asking = threading.Lock()
_file = None
_rows = []
_asked = None  # (which Claude Code, when) of the last good answer
_signed_in = None
_keep = None


def family_version(ident):
    """('claude-opus', (5, 6)) for claude-opus-5-6, ('gpt-sol', (6, 1)) for gpt-6.1-sol: what a newer version of the
    same model is told by. A date at the end (claude-haiku-4-5-20251001) is no version."""
    words, numbers = [], []
    for part in str(ident or '').split('-'):
        if re.fullmatch(r'\d{6,}', part):continue
        if re.fullmatch(r'\d+(?:\.\d+)*', part):numbers += [int(n) for n in part.split('.')]
        else:words.append(part)
    return '-'.join(words), tuple(numbers)


def _padded(version):
    return (tuple(version) + (0, 0, 0, 0))[:4]


def newer(ident, than):
    """Whether ident is a later version of the same model as than."""
    family, version = family_version(ident)
    other, old = family_version(than)
    return bool(version and old) and family == other and _padded(version) > _padded(old)


def valid_rows(value):
    return isinstance(value, list) and all(isinstance(row, dict) and isinstance(row.get('resolvedModel'), str) for row in value)


def _clean(row):
    """The row's own fields, with the levels as a list of names or not at all: a Claude Code that answers in another
    shape must not take every provider's models away."""
    kept = {key: row[key] for key in _FIELDS if key in row}
    levels = kept.get('supportedEffortLevels')
    if 'supportedEffortLevels' in kept:kept['supportedEffortLevels'] = [level for level in levels if isinstance(level, str)] if isinstance(levels, list) else []
    return kept


def _valid_file(value):
    return isinstance(value, dict) and valid_rows(value.get('claude', []))


def activate(directory):
    """The running app: read the last good list, and ask Claude Code from now on. None turns it off (tests)."""
    global _file, _rows, _asked, _signed_in
    from lectio_core.foundation.storage import load_json
    rows = []
    if directory is not None:
        try:rows = [_clean(row) for row in load_json(Path(directory) / MODELS_FILE, {}, validator=_valid_file).get('claude', [])]
        except (OSError, ValueError):rows = []
    with _lock:
        _file = Path(directory) / MODELS_FILE if directory is not None else None
        _rows, _asked, _signed_in = rows, None, None


def keep_models(source):
    """Register which models the student has chosen somewhere; source() -> ids. They stay on the list, however old."""
    global _keep
    _keep = source


def ask(executable, directory, timeout=ASK_SECONDS):
    """Claude Code's own (models, signed in) for this account, or None when it gave no answer. Signed in is None when
    the reply does not say."""
    from lectio_core.ai.ai_providers import claude_environment
    command = [executable, '-p', '--input-format', 'stream-json', '--output-format', 'stream-json', '--verbose',
               '--no-session-persistence', '--strict-mcp-config', '--restricted', '--tools', '']
    request = json.dumps(dict(type='control_request', request_id='models', request=dict(subtype='initialize'))) + '\n'
    try:
        done = subprocess.run(command, input=request, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, cwd=directory, env=claude_environment())
    except (OSError, subprocess.SubprocessError):
        return None
    for line in done.stdout.splitlines():
        try:value = json.loads(line)
        except ValueError:continue
        if not isinstance(value, dict) or value.get('type') != 'control_response':continue
        outer = value.get('response')
        reply = outer.get('response') if isinstance(outer, dict) else None
        if not isinstance(reply, dict) or not isinstance(reply.get('models'), list):return None
        account = reply.get('account') if isinstance(reply.get('account'), dict) else {}
        signed_in = True if account.get('email') or account.get('subscriptionType') else False if account.get('tokenSource') == 'none' else None
        rows = [_clean(row) for row in reply['models']
                if isinstance(row, dict) and re.fullmatch(r'claude-[a-z0-9.-]{1,100}', str(row.get('resolvedModel') or ''))]
        return rows, signed_in
    return None


def _program(executable):
    try:
        path = os.path.realpath(executable)
        return path, os.stat(path).st_mtime_ns
    except OSError:
        return executable, 0


def refresh(executable, directory, force=False):
    """Ask Claude Code again when its list has grown old, when it is a new Claude Code, or with force."""
    global _rows, _asked, _signed_in
    if _file is None or not executable:return
    from lectio_core.ai.ai_providers import claude_login_saved
    # Nobody signed in: there is no list to get, and Claude Code is not started for nothing (see claude_login_saved).
    if not claude_login_saved():return
    with _asking:
        program = _program(executable)
        with _lock:fresh = _asked is not None and _asked[0] == program and time.monotonic() - _asked[1] < ASK_AGAIN
        if fresh and not force:return
        found = ask(executable, directory)
        if found is None:
            with _lock:_signed_in = None
            print('Claudes modelliste kunne ikke hentes; den seneste liste bruges.', flush=True)
            return
        rows, signed_in = found
        with _lock:
            _signed_in = signed_in
            # Signed out, Claude Code lists what anybody could get, not what this account has.
            if signed_in is False or not rows:_asked = None;return
            changed, _rows, _asked = rows != _rows, rows, (program, time.monotonic())
            target = _file
        if changed and target is not None:
            from lectio_core.foundation.storage import atomic_json
            try:atomic_json(target, {'claude': rows}, validator=_valid_file)
            except (OSError, ValueError):pass


def signed_out():
    """True only when Claude Code's last reply said that nobody is signed in."""
    with _lock:return _signed_in is False


def live():
    with _lock:return bool(_rows)


def fast(model):
    """Whether this model has fast mode according to Claude Code, or None when its list does not say."""
    with _lock:rows = list(_rows)
    found = [row for row in rows if row['resolvedModel'] == model]
    return any(row.get('supportsFastMode') is True for row in found) if found else None


def models():
    """The list in the app's catalog shape, newest first in each family; [] before Claude Code has answered. The
    models a student has no use for (older than the last two of their kind, and not chosen) are marked older."""
    with _lock:rows = list(_rows)
    default = next((row['resolvedModel'] for row in rows if row.get('value') == 'default'), None)
    try:chosen = set(_keep() or ()) if _keep else set()
    except Exception:chosen = set()
    found, families = {}, []
    for row in rows:
        ident = row['resolvedModel']
        if row.get('value') == 'default' or ident in found:continue
        family = family_version(ident)[0]
        if family not in families:families.append(family)
        found[ident] = row
    result = []
    for family in families:
        own = sorted((ident for ident in found if family_version(ident)[0] == family), key=lambda ident:_padded(family_version(ident)[1]), reverse=True)
        for place, ident in enumerate(own):
            row = found[ident]
            name = str(row.get('displayName') or ident)
            text = FAMILY_TEXT.get(family.removeprefix('claude-')) or str(row.get('description') or '')
            levels = [level for level in row.get('supportedEffortLevels') or [] if isinstance(level, str)]
            result.append(dict(model=ident, displayName=name if name.startswith('Claude') else 'Claude ' + name,
                               description=('Forrige udgave. ' if place == 1 else 'Ældre udgave. ' if place else '') + text,
                               isDefault=ident == default, inputModalities=['text', 'image'], provider='claude',
                               supportedReasoningEfforts=[dict(reasoningEffort=level, description=EFFORT_TEXT.get(level, '')) for level in levels],
                               defaultReasoningEffort='medium' if 'medium' in levels else levels[0] if levels else None,
                               older=place >= SHOWN_PER_FAMILY and ident not in chosen))
    return result
