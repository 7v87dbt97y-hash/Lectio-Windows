"""Et ChatGPT-login, der er tilbagekaldt eller udløbet (19.12.2026, bedt om).

`codex login status` only says that a login is saved. One that OpenAI has revoked still counts as "Logged in", so the
app showed ChatGPT as connected, every turn failed with "prøv igen", and Forbind AI never opened a new sign-in. The
turn itself is the only one that learns of it: it calls expired_error(), and the login then counts as missing until
Codex' login file has changed (a new sign-in, from the app or from the Terminal). The file is never read, only its time.
"""
import os
import threading
from pathlib import Path

MESSAGE = 'ChatGPT-login er udløbet. Tryk Forbind AI under Forbindelser, og log ind igen.'
_SIGNS = ('refresh token was revoked', 'token could not be refreshed', 'log out and sign in again', 'token_revoked',
          '"codexerrorinfo": "unauthorized"')

_LOCK = threading.Lock()
_EXPIRED = None  # the login file's stamp when a turn was told that its login is gone


def _stamp():
    """Which login file there is now, or None without one."""
    try:
        info = (Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')/'auth.json').stat()
    except OSError:
        return None
    return info.st_mtime_ns, info.st_size, info.st_ino


def says_expired(error):
    """Whether a turn's own error (the app-server's, as text) says that the login is gone."""
    text = str(error or '').casefold()
    return any(sign in text for sign in _SIGNS)


def output_says_expired(output):
    """The same for what `codex exec` printed. It prints the whole prompt too: only its own ERROR: lines count."""
    return any(says_expired(line) for line in str(output or '').casefold().splitlines() if line.startswith('error:'))


def expired_error():
    """Remember that the saved login is gone, and give the error the student sees."""
    global _EXPIRED
    with _LOCK:
        _EXPIRED = _stamp()
    print('ChatGPT-login er tilbagekaldt eller udløbet; der skal logges ind igen.', flush=True)
    return RuntimeError(MESSAGE)


def login_expired():
    """True from a turn was told so and until the login file has changed."""
    with _LOCK:
        return _EXPIRED is not None and _EXPIRED == _stamp()


def forget():
    """Nothing is known about the login (tests)."""
    global _EXPIRED
    with _LOCK:
        _EXPIRED = None
