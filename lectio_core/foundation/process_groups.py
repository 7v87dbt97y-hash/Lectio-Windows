"""AI CLIs that run agent work, in a process group of their own, so the turn's end also ends what they started."""
import os
import signal
import subprocess


def start(command, **options):
    """subprocess.Popen in a new session: the CLI leads its own process group (its id is the CLI's pid)."""
    process = subprocess.Popen(command, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP, **options)
    process._lectio_own_group = False
    return process


def _running(process):
    poll = getattr(process, 'poll', None)
    return poll() is None if callable(poll) else getattr(process, 'returncode', 0) is None


def end(process):
    """End the CLI and every process still in its group (a command the agent left running), then reap the CLI.

    Only for a process start() made: any other process shares a group with the app, which is never signalled.
    Called as the turn ends, right after the CLI itself: a group id still in use is not handed to a new process."""
    if process is None:
        return
    pid = getattr(process, 'pid', None)
    if getattr(process, '_lectio_own_group', False) and type(pid) is int and pid > 0 and pid != os.getpgrp():
        try:
            os.killpg(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    elif _running(process):
        process.kill()  # Only the process itself, as before.
    if _running(process):
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
