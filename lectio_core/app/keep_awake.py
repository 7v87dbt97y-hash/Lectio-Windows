"""Keep the Mac from idle-sleeping while the answer queue is working.

Uses macOS's own `caffeinate -i` (prevent idle system sleep only). The display may
still sleep, and closing the lid still sleeps the Mac. `-w` ties the assertion to
this server, so it ends by itself if the server stops.
"""
import os
import subprocess
import sys
import time

CAFFEINATE = '/usr/bin/caffeinate'


class KeepAwake:
    def __init__(self, grace=90, clock=time.monotonic, spawn=None):
        self.grace = grace; self.clock = clock; self.process = None; self.idle_since = None
        self.spawn = spawn or (lambda: subprocess.Popen([CAFFEINATE, '-i', '-w', str(os.getpid())],
                                                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))

    @staticmethod
    def available():
        return sys.platform == 'darwin' and os.path.exists(CAFFEINATE)

    def update(self, busy):
        """Hold the assertion while busy; release it after `grace` seconds without work."""
        if busy:
            self.idle_since = None
            if self.process is None or self.process.poll() is not None:
                try:self.process = self.spawn()
                except OSError:self.process = None
            return
        if self.process is None:return
        if self.idle_since is None:self.idle_since = self.clock();return
        if self.clock() - self.idle_since >= self.grace:self.release()

    def release(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:self.process.kill()
        self.process = None; self.idle_since = None
