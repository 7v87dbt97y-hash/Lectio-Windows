"""En AI-forbindelse, der er røget (22.12.2026, bedt om).

A login was only looked at when the app started. One that ended later (signed out, revoked, the program removed) still
stood as "Forbundet" until an answer failed, and then another AI might answer without the student being told.

Three things find it out: the turn that is refused (note_lost), the quiet look twice an hour (check), and the start,
when an AI that was connected last time no longer is (note_missing). It is held until a login is confirmed or a turn
is answered. A busy service, no internet or a reached usage limit is not a lost connection.
"""
import threading
from pathlib import Path

CODEX, CLAUDE, GEMINI = 'codex', 'claude', 'gemini'
NAMES = {CODEX: 'ChatGPT', CLAUDE: 'Claude', GEMINI: 'Gemini'}
BUTTONS = {CODEX: 'Forbind AI', CLAUDE: 'Forbind Claude', GEMINI: 'Forbind Gemini'}
PROGRAMS = {CODEX: 'Codex', CLAUDE: 'Claude Code', GEMINI: 'Googles Antigravity-CLI'}
KNOWN_FILE = 'ai-connections.json'

_lock = threading.Lock()
_saving = threading.Lock()  # one at a time to the file: the last one written holds them all
_file = None
_known = {}  # the providers that have been connected, kept on the Mac: only one of those can be lost
_lost = {}   # provider -> (message, which login it was)


def _valid(value):
    return isinstance(value, dict) and all(isinstance(item, bool) for item in value.values())


def activate(directory):
    """The running app keeps which AIs have been connected; None forgets everything (tests)."""
    global _file
    from lectio_core.foundation.storage import load_json
    known = {}
    if directory is not None:
        try:known = load_json(Path(directory) / KNOWN_FILE, {}, validator=_valid)
        except (OSError, ValueError):known = {}
    with _lock:
        _file = Path(directory) / KNOWN_FILE if directory is not None else None
        _known.clear();_known.update(known);_lost.clear()


def signed_out_text(provider):
    return NAMES[provider] + ' er logget ud. Tryk ' + BUTTONS[provider] + ', og log ind igen.'


def missing_program_text(provider):
    return PROGRAMS[provider] + ' findes ikke længere på denne Mac. Installér programmet igen, og tryk ' + BUTTONS[provider] + '.'


def _stamp(provider):
    if provider != CLAUDE:return None
    from lectio_core.ai.ai_providers import claude_login_stamp
    try:return claude_login_stamp()
    except Exception:return None  # Which login it was is a help only; it never stands in the way of telling.


def note_connected(provider):
    """A login is confirmed, or a turn was answered."""
    from lectio_core.foundation.storage import atomic_json
    if _file is None:return
    with _lock:
        back = _lost.pop(provider, None)
        if _known.get(provider) and back is None:return
        _known[provider] = True
    if back is not None:print('AI-forbindelse: ' + NAMES[provider] + ' er forbundet igen.', flush=True)
    with _saving:
        with _lock:target, value = _file, dict(_known)
        if target is None:return
        try:atomic_json(target, value, validator=_valid)
        except (OSError, ValueError):pass


def note_lost(provider, message=''):
    if _file is None:return  # Only the running app remembers (activate), as with the usage limits.
    stamp = _stamp(provider)
    with _lock:
        first = provider not in _lost
        _lost[provider] = (message or signed_out_text(provider), stamp)
    if first:print('AI-forbindelse: ' + NAMES[provider] + ' er røget.', flush=True)


def note_missing(provider, message=''):
    """The start's quiet check found no login. Only an AI that has been connected before is lost by that."""
    with _lock:known = _known.get(provider) is True
    if known:note_lost(provider, message)


def lost(provider):
    """What the student is told, or None while nothing is known to be wrong."""
    if provider == CODEX:
        # A revoked ChatGPT login has its own memory, which ends by itself with a new login file.
        from lectio_core.ai import chatgpt_login
        if chatgpt_login.login_expired():return chatgpt_login.MESSAGE
    with _lock:found = _lost.get(provider)
    return found[0] if found else None


def same_login_lost(provider):
    """Whether the login there is now is the very one that was refused: "logged in" then means nothing."""
    with _lock:found = _lost.get(provider)
    return found is not None and found[1] is not None and found[1] == _stamp(provider)


def overlay(provider, status):
    """The provider's status as the pages get it: a lost connection is not connected, and says why."""
    message = None if status.get('busy') else lost(provider)
    return dict(status, connected=False, lost=True, message=message) if message else status


def _login_there(provider, connection, executable, again=False):
    """True or False, or None when it cannot be told now (no internet, a program that did not answer).
    again: the second look asks the program itself, not what it said to the model list."""
    from lectio_core.ai import ai_providers, claude_catalog
    if provider == CODEX:return connection.chatgpt_login(executable)
    if provider == CLAUDE:
        if again and _file is not None:claude_catalog.refresh(executable, _file.parent, force=True)
        if not ai_providers.claude_login_saved() or claude_catalog.signed_out():return False
        return None if same_login_lost(CLAUDE) else True
    # Asked for with the model list, just before this look.
    if again:connection.logged_in(executable)
    return ai_providers.gemini_signed_in()


def check(ai):
    """A quiet look at every AI that has been connected. It opens no login page and runs no turn."""
    for provider in (CODEX, CLAUDE, GEMINI):
        with _lock:known = _known.get(provider) is True
        connection = ai.provider(provider)
        if not known or connection.status().get('busy'):continue
        try:
            executable = connection.executable()
            there = _login_there(provider, connection, executable) if executable else False
            # One "no" may be a program that was busy: only a second one is believed.
            if there is False and executable:there = _login_there(provider, connection, executable, again=True)
        except Exception:
            continue
        if there:
            # Not confirmed at the start (no internet, or a login made in the Terminal since): the same quiet look as
            # the start's makes it connected now. A login the student stopped is left alone.
            stopped = getattr(connection, 'cancelled', None)
            if not connection.status().get('connected') and not (stopped and stopped.is_set()):connection.connect(interactive=False)
            elif lost(provider):note_connected(provider)
        elif there is False and not (provider == CODEX and lost(CODEX)):
            note_lost(provider, '' if executable else missing_program_text(provider))


def follow(ai, catalog, stop, every=1800):
    """While the app runs: the models and the logins are looked at twice an hour, so AI-indstillinger is right without
    being opened or refreshed. The caller has just read the model list."""
    check(ai)
    while not stop.wait(every):
        try:catalog.snapshot(force=True)
        except Exception:pass  # No list now (no internet): the last one stands, and the logins are still looked at.
        check(ai)
