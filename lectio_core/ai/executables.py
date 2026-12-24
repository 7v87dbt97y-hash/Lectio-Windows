"""The program that runs a given model, and where an AI CLI is found."""
import os
import shutil
import threading

_PINNED = {}
_PIN_LOCK = threading.Lock()


def executable_for(ai, model=None):
    """AIConnections picks the provider's program from the model; an older connection only knows one program.

    Without the model the default provider's program came back: with Claude as the default, work on a Codex model
    (Træning, the translator, word explanations) started Claude's program with Codex's arguments.
    """
    try:
        import inspect
        takes = 'model' in inspect.signature(ai.executable).parameters
    except (TypeError, ValueError):
        takes = False
    return ai.executable(model) if takes and model else ai.executable()


def _runnable(path):
    return bool(path) and os.path.isfile(path) and os.access(path, os.X_OK)


def on_path(name):
    """name on PATH, in its absolute folders only: an empty or relative entry would look in the current folder."""
    folders = [folder for folder in os.environ.get('PATH', '').split(os.pathsep) if os.path.isabs(folder)]
    return shutil.which(name, path=os.pathsep.join(folders)) if folders else None


def installed_program(key, name, fixed):
    """The CLI at the first of its fixed install places (fixed() lists them), else on PATH; the same for the session.

    PATH is inherited from whoever started the app, so it is only looked at after the fixed places. The program found
    is kept: neither a later PATH nor a program put in an earlier place changes it. It is looked up again once it is
    gone (Claude's bundled copy lives in a folder named for its version). A miss is not kept, so a CLI installed while
    the app runs is found."""
    with _PIN_LOCK:
        path = _PINNED.get(key)
        if _runnable(path):
            return path
        path = next((place for place in fixed() if _runnable(place)), None) or on_path(name)
        if path:
            _PINNED[key] = path
        else:
            _PINNED.pop(key, None)
        return path
