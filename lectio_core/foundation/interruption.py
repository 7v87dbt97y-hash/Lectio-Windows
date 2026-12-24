"""Stopping the app interrupts running work; that is never an ordinary failure."""
import threading


class WorkInterrupted(RuntimeError):
    """Raised when the queue stops mid-task. Repair steps re-raise it so the task is requeued."""

    def __init__(self, message='Arbejdet blev afbrudt.'):
        super().__init__(message)


def unless_stopped(stop, call, *args):
    """call(*args), given up the moment stop is set. A page of Lectio or of a book can take minutes to be read, and a
    chat the student had stopped stood locked until then. What was begun ends by itself on its own thread and is not
    used: only for calls that read, and that need no lock the caller holds."""
    if stop.is_set():  # What comes after a reading that was given up is not begun either.
        raise WorkInterrupted('Arbejdet blev stoppet.')
    box = {}

    def run():
        try:
            box['value'] = call(*args)
        except BaseException as exc:
            box['error'] = exc
    reader = threading.Thread(target=run, daemon=True, name='chat-reading')
    reader.start()
    while reader.is_alive():
        if stop.is_set():
            raise WorkInterrupted('Arbejdet blev stoppet.')
        reader.join(.1)
    if 'error' in box:
        raise box['error']
    return box['value']
