"""Who is on the other end of a connection to the app's loopback server.

127.0.0.1 is reachable by every user on the Mac, not only the student whose app this is. A page that carries the
API's credential (the app page with TOKEN) is therefore given only to a client that is a process of this Mac user.
An unprivileged lsof lists only the user's own processes, so a client run by another user, or by a system
service, is not found and is refused; the app's own window (WebKit's networking process) and a tool the user
runs are found.
"""
import os
import subprocess
import sys

LSOF = '/usr/sbin/lsof'
# Seconds it may take each time it is asked. It answers in 0.03 s, but a Mac that has just woken up or is very busy can
# take over three: the app's own window was then refused and stood with the error text instead of the page.
PATIENCE = (3, 6, 12)


def same_user_client(address, *, run=subprocess.run):
    """Whether the TCP client at address (host, port) on 127.0.0.1 is a process of this Mac user."""
    try:
        host, port = address[0], int(address[1])
    except (TypeError, ValueError, IndexError):
        return False
    if host != '127.0.0.1' or not 0 < port < 65536:
        return False
    if run is subprocess.run and (sys.platform != 'darwin' or not os.path.exists(LSOF)):
        return True  # Only macOS runs the app; elsewhere (tests on another system) there is no lsof to ask.
    for seconds in PATIENCE:
        try:
            listed = run([LSOF, '-nP', '-a', '-iTCP@127.0.0.1:' + str(port), '-sTCP:ESTABLISHED', '-t'],
                         capture_output=True, text=True, timeout=seconds).stdout
        except subprocess.TimeoutExpired:
            continue
        except (OSError, subprocess.SubprocessError):
            return False
        # Our own accepted socket has the client's port as its far end: only another process counts.
        return any(pid.strip().isdigit() and int(pid) != os.getpid() for pid in str(listed or '').split())
    print('Siden blev ikke vist: macOS svarede ikke på, hvilket program der bad om den.', flush=True)
    return False
