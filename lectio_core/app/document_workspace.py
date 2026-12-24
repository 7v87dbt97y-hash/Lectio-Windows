"""Open authorized documents directly through macOS LaunchServices.

Document opening must never depend on Accessibility, Mission Control or a native
window-placement queue accepting a request without actually opening the file.
"""
from __future__ import annotations

import json
import logging
import os
import queue
import threading
import time
from pathlib import Path
import socket
import subprocess
import sys

from lectio_core.foundation.config import NATIVE_UI_DIR

WORD_EXTENSIONS = frozenset({'.docx', '.doc', '.docm', '.dotx', '.dotm', '.rtf'})
WORKSPACE_EXTENSIONS = WORD_EXTENSIONS | frozenset({'.xlsx', '.xls', '.xlsm', '.xlsb', '.pptx', '.ppt', '.pptm', '.pdf'})
_notifications = queue.Queue(maxsize=32)
_notification_lock = threading.Lock()
_notification_worker_started = False


def is_word_document(path):
    return Path(path).suffix.casefold() in WORD_EXTENSIONS


def request_word_workspace(path, directory=None):
    """Notify the native app about an ALREADY opened file; never opens files."""
    if sys.platform != 'darwin':
        return False
    address = str(Path(directory or NATIVE_UI_DIR) / 'document-workspace.sock')
    request = json.dumps({'version': 1, 'operation': 'prepare_opened_word',
                          'path': str(Path(path).resolve())}, ensure_ascii=False).encode() + b'\n'
    if len(request) > 32_768:
        raise ValueError('Filens placering er for lang.')
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(2)
        try:
            connection.connect(address)
        except (FileNotFoundError, ConnectionRefusedError):
            return False
        try:
            connection.sendall(request)
            response = bytearray()
            while b'\n' not in response and len(response) <= 4096:
                chunk = connection.recv(4096)
                if not chunk:
                    break
                response.extend(chunk)
            result = json.loads(bytes(response).split(b'\n', 1)[0])
        except (OSError, ValueError) as exc:
            raise RuntimeError('Vinduesvisningen kunne ikke bekræftes; dokumentet er allerede åbnet.') from exc
        if not isinstance(result, dict) or not result.get('accepted'):
            raise RuntimeError('Vinduesvisningen kunne ikke sættes i kø.')
    return True


def post_notification(title, body, identifier='', directory=None, link='', attempts=3, pause=1.5):
    """Show a macOS notification through the native app; False when the app is not listening.

    link is a lectio-app:// address the app opens when the notification is pressed. The app's socket
    may not be up yet right after start, so a notice is tried a few times before it is given up.
    """
    if sys.platform != 'darwin':
        return False
    address = str(Path(directory or NATIVE_UI_DIR) / 'document-workspace.sock')
    request = json.dumps({'version': 1, 'operation': 'notify', 'title': str(title)[:120], 'body': str(body)[:400],
                          'identifier': str(identifier)[:200], 'link': str(link)[:2048]}, ensure_ascii=False).encode() + b'\n'
    for attempt in range(max(1, attempts)):
        if attempt:
            time.sleep(pause)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(2)
            try:
                connection.connect(address)
                connection.sendall(request)
                return accepted_reply(connection)
            except OSError:
                continue
    return False


def accepted_reply(connection):
    """True when the Mac app answered {"accepted": true}; "accepted" anywhere in the answer is not enough."""
    raw = bytearray()
    while b'\n' not in raw and len(raw) <= 4096:
        chunk = connection.recv(4096)
        if not chunk:
            break
        raw.extend(chunk)
    try:
        result = json.loads(bytes(raw).split(b'\n', 1)[0])
    except ValueError:
        return False
    return isinstance(result, dict) and result.get('accepted') is True


class NoticeSender:
    """Every notice reaches the native app in the order it was made, or the log says why it did not.

    post_notification gives up after a few seconds without a word, and each notice used to be sent from a thread
    of its own, so two notices could arrive in the wrong order and nothing showed whether one was sent at all.
    (At a normal start the native app's socket is up before the server answers, measured 27 Nov 2026; the retry is
    for the times it is not: the window restarting, or busy.)

    One thread sends them in order and keeps trying the first one until the app takes it, for up to max_age
    seconds. A newer notice with the same identifier takes the waiting one's place. Each outcome is one log line."""

    def __init__(self, deliver=None, log=print, max_age=180, clock=time.monotonic):
        self.deliver = deliver or (lambda notice: post_notification(notice['title'], notice['body'], notice['identifier'], link=notice['link'], attempts=1))
        self.log, self.max_age, self.clock = log, max_age, clock
        self.waiting = []
        self.tries = 0
        self.condition = threading.Condition()
        self.thread = None

    def send(self, title, body, identifier='', link='', start=True):
        notice = dict(title=str(title), body=str(body), identifier=str(identifier), link=str(link), made=self.clock())
        with self.condition:
            place = next((index for index, waiting in enumerate(self.waiting) if notice['identifier'] and waiting['identifier'] == notice['identifier']), None)
            if place is None:
                self.waiting.append(notice)
            else:
                self.waiting[place] = notice  # The newest words about the same thing, at the same place in line.
            if start and (self.thread is None or not self.thread.is_alive()):
                self.thread = threading.Thread(target=self._run, name='lectio-notices', daemon=True)
                self.thread.start()
            self.condition.notify()

    def step(self):
        """Try the first waiting notice once. Returns the seconds to wait before the next try, 0 to go on at once."""
        with self.condition:
            if not self.waiting:
                return 0
            notice = self.waiting[0]
        try:
            taken = bool(self.deliver(notice))
        except Exception:
            taken = False
        with self.condition:
            if taken or self.clock() - notice['made'] >= self.max_age:
                # A newer notice that took this one's place while it was sent is still in line.
                self.waiting = [waiting for waiting in self.waiting if waiting is not notice]
                tries, self.tries = self.tries + 1, 0
                self.log(('Notifikation sendt: ' + notice['title'] + ' – ' + notice['body']) if taken
                         else f'Notifikation opgivet efter {tries} forsøg, appens vindue tog den ikke: ' + notice['title'])
                return 0
            self.tries += 1
            if self.tries == 1:
                self.log('Notifikation venter på appens vindue: ' + notice['title'])
            return min(8, 2 ** (self.tries - 1))  # 1, 2, 4, 8, 8 … seconds

    def _run(self):
        while True:
            with self.condition:
                while not self.waiting:
                    self.condition.wait()
            pause = self.step()
            if pause:
                with self.condition:
                    self.condition.wait(pause)


def _notification_worker():
    while True:
        path, directory = _notifications.get()
        try:
            request_word_workspace(path, directory)
        except Exception:
            # Optional fullscreen preparation cannot turn a successful open into
            # a user-visible file error, or cause a second launch of the file.
            logging.getLogger(__name__).warning('Dokumentet er åbnet; vinduesvisning blev ikke bekræftet.')
        finally:
            _notifications.task_done()


def _schedule_document_workspace(path, directory=None):
    global _notification_worker_started
    if sys.platform != 'darwin' or Path(path).suffix.casefold() not in WORKSPACE_EXTENSIONS:
        return
    with _notification_lock:
        if not _notification_worker_started:
            threading.Thread(target=_notification_worker, name='lectio-document-windows', daemon=True).start()
            _notification_worker_started = True
    try:
        _notifications.put_nowait((str(path), directory))
    except queue.Full:
        pass  # Opening has succeeded, even when optional preparation is busy.


def open_local_document(path, application=None, *, directory=None):
    """Open the actual file directly, without optional window automation."""
    path = str(path)
    if not os.path.isabs(path):
        # open reads "-a …" or a relative name as something else than this file.
        raise ValueError('Filen kunne ikke åbnes. Prøv igen.')
    if is_word_document(path) and application in (None, 'Microsoft Word'):
        application = 'Microsoft Word'
    if os.name == 'nt':
        if Path(path).suffix.lower() not in {'.pdf','.docx','.xlsx','.pptx','.txt','.png','.jpg','.jpeg','.csv','.odt','.ods','.odp'}:
            raise ValueError('Åbn denne filtype manuelt i Stifinder.')
        os.startfile(path)
        return
    command = ['/usr/bin/open']
    if application:
        command += ['-a', application]
    command.append(path)
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError('Filen kunne ikke åbnes. Prøv igen.') from exc
    if result.returncode:
        # What open itself said goes to the log: the message alone did not tell a lost file from a missing program.
        logging.getLogger(__name__).warning('open kunne ikke åbne %s: %s', Path(path).name, str(getattr(result, 'stderr', '') or '').strip()[:300])
        if not Path(path).is_file():
            raise ValueError('Filen ' + Path(path).name + ' findes ikke længere. Bed modulchatten om at lave den igen.')
        destination = ' i ' + application if application else ''
        raise ValueError('Kunne ikke åbne filen' + destination + '. Kontrollér, at filen og programmet findes.')
    try:
        _schedule_document_workspace(path, directory)
    except Exception:
        logging.getLogger(__name__).warning('Dokumentet er åbnet; fuldskærmsvisning kunne ikke forberedes.')
