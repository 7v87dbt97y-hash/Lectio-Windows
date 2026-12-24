"""Recordings of a lesson made with Wispr Flow, laid in as material for the lesson they were made in.

Wispr Flow keeps its recordings on this Mac (flow.sqlite and a folder per recording). The app only reads them,
never writes to Wispr Flow. A recording belongs to the lesson in the week schedule it overlaps most; it is laid
into Eget materiale for that lesson's subject, linked to the lesson, so its answer uses what was said in class.

It is off until the student turns it on (Forbindelser), and it is kept per Lectio profile. A recording is laid in
once: one the student deletes from Eget materiale is not laid in again. Nothing here starts an answer.

Each module also has its own Wispr Flow control (6.12.2026). "Optag timen" arms the module: the next recording made
in Wispr Flow belongs to it whatever the schedule says (a lesson moved, a recording at home, a short one). A
recording already made can be attached to the module the same way. Wispr Flow has no open way to start a recording
from outside (its link for that only answers its own Logitech plug-in), so the app opens Wispr Flow's Notetaker and
the student starts it there or with their own shortcut.

Automatic recording (6.12.2026, off until turned on in Forbindelser): while a lesson of the schedule is under way and
nothing is being recorded, the app presses the student's own Wispr Flow shortcut for them, gives the new recording
to the lesson, and runs the lesson's "Opdatér helt" once. When the lesson ends it stops the recording it started.
Wispr Flow has no way to stop a recording from outside either: the app presses Wispr Flow's own stop button through
macOS' Accessibility, and when that does not end the recording it quits Wispr Flow and opens it again. Every step
is checked against Wispr Flow's database (a new row, a row that got its end), never taken on trust.
"""
import json
import re
import sqlite3
import subprocess
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

from lectio_core.foundation.storage import atomic_json, load_json

APP = 'Wispr Flow'
FLOW_DIR = Path.home() / 'Library' / 'Application Support' / 'Wispr Flow'
# A recording shorter than this is a voice note, not a lesson.
MIN_MINUTES = 5
# The recording must cover this much of the lesson, or this share of the recording must lie in the lesson.
MIN_OVERLAP_MINUTES = 10
MIN_OVERLAP_SHARE = .5
# Wispr Flow refines the transcript and writes the summary after the recording ends; wait for both, but not forever.
READY_WAIT = timedelta(minutes=30)
# A recording whose lesson is not in the saved schedules is tried again while it is this new.
RETRY_DAYS = 14
# The text is kept under the size an answer takes whole (own_materials.BACKGROUND_TEXT), so the end of the
# lesson, where the homework is often given, is never cut away.
TEXT_LIMIT = 55_000
# The previous lesson's recording, as background for the next lesson in the subject: summary and the lesson's end.
BACKGROUND_TAIL = 12_000
# A module waits this long for the recording started from it; an arm forgotten in the evening never takes the
# next morning's lesson.
ARM_HOURS = 3
# A row without an end is a recording under way while it is this new (Wispr Flow's longest recording is 2 hours).
RUNNING_HOURS = 4
# What the Mac itself heard is told to the chat this much at most. A sentence it heard is passed on until Wispr Flow
# has written past it (or this many seconds: an answer may be a while in the making); the words still being said
# only for a shorter while, for they are replaced the moment the page tells again.
HEARD_KEPT = 180
HEARD_FRESH = 45
HEARD_LIMIT = 3000
# A recording bound to a module by the student is laid in this soon after it ended, summary or not.
BOUND_WAIT = timedelta(minutes=5)
# Automatic recording: a lesson is started in until this long before it ends; a press is given this long to show as
# a recording before it is pressed once more, and a stop this long before the next way is tried.
AUTO_LATEST_START = timedelta(minutes=5)
AUTO_PRESS_WAIT = timedelta(seconds=45)
AUTO_STOP_WAIT = timedelta(seconds=25)
# A stop button that was pressed gets this long: Wispr Flow may be finishing a whole lesson, and is not quit meanwhile.
AUTO_CLICK_WAIT = timedelta(minutes=2)
# "Opdatér helt" is only pressed at the lesson's start, never in a lesson the app first saw late: it deletes the
# answers and chat made so far.
AUTO_UPDATE_WINDOW = timedelta(minutes=10)
AUTO_KEPT_DAYS = 3
# A recording bound to a lesson whose files stood still this long was cut off (Wispr Flow was quit): it has ended.
STALE_RUNNING = timedelta(minutes=10)
BUNDLE = 'com.electron.wispr-flow'
LECTIO_BUNDLE = 'dk.lectioapp.app'
# Wispr Flow's own names for the button that ends a recording, as macOS' Accessibility reads them.
STOP_BUTTONS = ('stop notetaker', 'end recording', 'stop recording', 'end meeting', 'stop')
# Wispr Flow's own start button, pressed when its shortcut only opened the recorder.
START_BUTTONS = ('start notetaker', 'start recording', 'start note', 'start notes', 'start new note')
OPEN_NOTETAKER = 'wispr-flow://open/notetaker'
TRANSCRIPT_MARK = '\n\nTransskription'
NOTICE = ('Det er en optagelse af selve timen, lavet med Wispr Flow: det, læreren og klassen sagde. '
          'Transskriptionen kan have fejl i navne og fagord og skelner ikke altid mellem lærer og elever. '
          'Den er ikke en opgave: brug den til at forstå, hvad læreren forklarede, lagde vægt på og bad om.')


def _local(moment):
    """A moment as local time without zone, as the week schedules give lessons."""
    return moment.astimezone().replace(tzinfo=None)


def _from_utc_text(value):
    """Wispr Flow's '2026-12-04 08:59:23.089 +00:00'."""
    text = str(value or '').strip()
    if not text:
        return None
    text = re.sub(r'\s*([+-]\d\d:\d\d)$', r'\1', text.replace(' ', 'T', 1))
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return None
    return _local(moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc))


def _from_epoch_ms(value):
    try:
        return _local(datetime.fromtimestamp(int(value) / 1000, timezone.utc))
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def installed(flow_dir=FLOW_DIR):
    return (Path(flow_dir) / 'flow.sqlite').is_file()


def read_recordings(flow_dir=FLOW_DIR, running=False):
    """The finished recordings Wispr Flow keeps on this Mac, newest first. Read-only; a missing or busy database
    gives an error the caller shows, never a change to Wispr Flow. With running, a recording under way is there
    too, with end None."""
    path = Path(flow_dir) / 'flow.sqlite'
    if not path.is_file():
        raise FileNotFoundError('Wispr Flow er ikke installeret på denne Mac.')
    connection = sqlite3.connect('file:' + quote(str(path)) + '?mode=ro', uri=True, timeout=5)
    try:
        connection.row_factory = sqlite3.Row
        columns = {row[1] for row in connection.execute('PRAGMA table_info(Meetings)')}
        if not {'id', 'title', 'createdAt', 'endedAt'} <= columns:
            raise ValueError('Wispr Flows optagelser kunne ikke læses: databasen har en ny form.')
        optional = [name for name in ('summary', 'notes', 'recordedMs', 'isDeleted', 'isTourDemo', 'transcriptReady', 'summaryReady')
                    if name in columns]
        rows = connection.execute('SELECT id, title, createdAt, endedAt' + ''.join(', ' + name for name in optional)
                                  + ' FROM Meetings ORDER BY createdAt DESC').fetchall()
    finally:
        connection.close()
    result = []
    for row in rows:
        row = dict(row)
        if row.get('isDeleted') or row.get('isTourDemo'):
            continue
        start, end = _from_utc_text(row.get('createdAt')), _from_epoch_ms(row.get('endedAt'))
        if not start:
            continue
        if not end or end <= start:
            if not running:
                continue  # Still recording, or a recording without times.
            end = None
        result.append(dict(id=str(row['id']), title=str(row.get('title') or '').strip(), start=start, end=end,
                           summary=str(row.get('summary') or '').strip(), notes=str(row.get('notes') or '').strip(),
                           transcript_ready=bool(row.get('transcriptReady')), summary_ready=bool(row.get('summaryReady')),
                           folder=Path(flow_dir) / 'meetings' / str(row['id'])))
    return result


_KEYS = {0: 'A', 1: 'S', 2: 'D', 3: 'F', 4: 'H', 5: 'G', 6: 'Z', 7: 'X', 8: 'C', 9: 'V', 11: 'B', 12: 'Q', 13: 'W', 14: 'E', 15: 'R',
         16: 'Y', 17: 'T', 31: 'O', 32: 'U', 34: 'I', 35: 'P', 37: 'L', 38: 'J', 40: 'K', 45: 'N', 46: 'M', 18: '1', 19: '2', 20: '3',
         21: '4', 23: '5', 22: '6', 26: '7', 28: '8', 25: '9', 29: '0', 49: 'Mellemrum'}
_MODIFIERS = {59: '⌃', 62: '⌃', 58: '⌥', 61: '⌥', 56: '⇧', 60: '⇧', 55: '⌘', 54: '⌘', 63: 'fn '}


# Wispr Flow's config.json can be changed by any program of this Mac user, and the shortcut in it is posted into the
# Mac's key stream under Lectio's Accessibility permission. When Wispr Flow does not take it, the program in front gets
# it (also while an automatic recording starts with the student in Word). So only ⌥ with one letter, digit or space is
# pressed, ⌃ and ⇧ allowed with it: never ⌘ (a menu command: ⌘Q, ⌘W, ⌥⇧⌘Q logs out) and never ⌃ without ⌥ (a text
# command: ⌃K deletes the rest of the line); at most a special character is typed. Keys posted to Wispr Flow's process
# alone (CGEventPostToPid) would be safer, but its listener (the Companion app) reads the shortcut with an event tap,
# which such keys never pass.
_OPTION = {58, 61}
_ALLOWED_MODIFIERS = {59: 'control', 62: 'control', 58: 'option', 61: 'option', 56: 'shift', 60: 'shift'}
SHORTCUT_ADVICE = ('Giv optagelsen en genvej i Wispr Flow (Settings → Shortcuts) med ⌥ og ét bogstav, ét tal eller mellemrum, fx ⌥M '
                   '(⌃ og ⇧ må være med, ⌘ og fn ikke). Den bruger appen til at starte optagelsen.')


def safe_chord(codes):
    """(key, modifiers) of a recorder shortcut the app may press (see above), else None."""
    keys = [code for code in codes if code not in _MODIFIERS]
    modifiers = [code for code in codes if code in _MODIFIERS]
    kinds = [_ALLOWED_MODIFIERS.get(code) for code in modifiers]
    if len(keys) != 1 or keys[0] not in _KEYS or None in kinds or len(set(kinds)) != len(kinds) or not _OPTION & set(modifiers):
        return None
    return keys[0], modifiers


def _shortcut_codes(flow_dir=FLOW_DIR):
    try:
        shortcuts = json.loads((Path(flow_dir) / 'config.json').read_text(encoding='utf-8'))['prefs']['user']['shortcuts']
        return next([int(code) for code in keys.split('+')] for keys, action in shortcuts.items() if action == 'open_meeting_recorder')
    except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration):
        return []


class FlowRemote:
    """The few things the app does to Wispr Flow from outside, each through macOS itself: open it, press the
    student's own shortcut for a recording, press its stop button, quit it. None of them touches its files."""
    _DOWN = {59: 'control down', 62: 'control down', 58: 'option down', 61: 'option down', 56: 'shift down', 60: 'shift down',
             55: 'command down', 54: 'command down'}

    def __init__(self, flow_dir=FLOW_DIR):
        self.flow_dir = Path(flow_dir)

    @staticmethod
    def _script(source, timeout=40):
        done = subprocess.run(['/usr/bin/osascript', '-e', source], capture_output=True, text=True, timeout=timeout)
        if done.returncode:
            problem = (done.stderr or '').strip()
            print('Wispr Flow: macOS afviste en handling:', problem[:400], flush=True)  # What macOS itself said, for the log.
            if '1002' in problem or '-25211' in problem or 'not allowed' in problem or 'assistive' in problem:
                raise PermissionError('Lectio har ikke lov til at styre Wispr Flow. Slå Lectio til under Systemindstillinger → Anonymitet & sikkerhed → Tilgængelighed.')
            if '-1743' in problem:
                raise PermissionError('Lectio har ikke lov til at bruge System Events. Slå det til under Systemindstillinger → Anonymitet & sikkerhed → Automatisering.')
            raise RuntimeError(problem.splitlines()[-1] if problem else 'macOS afviste handlingen.')
        return (done.stdout or '').strip()

    def running(self):
        return subprocess.run(['/usr/bin/pgrep', '-f', 'Wispr Flow.app/Contents/MacOS/'], capture_output=True, timeout=10).returncode == 0

    def launch(self):
        """Wispr Flow is opened in the background when it is not running; True when it had to be."""
        if self.running():
            return False
        subprocess.run(['/usr/bin/open', '-g', '-j', '-b', BUNDLE], capture_output=True, timeout=20)  # -j: opened hidden
        return True

    def start(self):
        """The student's own shortcut for a recording is pressed, when it is one the app may press (safe_chord) and Wispr
        Flow runs: otherwise the program in front would get it."""
        chord = safe_chord(_shortcut_codes(self.flow_dir))
        if not chord:
            raise ValueError(SHORTCUT_ADVICE)
        key, modifiers = chord
        if not self._listening():
            raise RuntimeError('Wispr Flow kører ikke, så genvejen er ikke trykket: programmet foran ville ellers få den. Åbn Wispr Flow, og prøv igen.')
        down = [self._DOWN[code] for code in modifiers]
        # Pressed by the app itself first (7.12.2026): macOS refused osascript's keystrokes ("osascript må ikke sende
        # tastetryk", 1002) even with Lectio allowed under Tilgængelighed, for it asks about osascript there.
        if self._press_keys(key, modifiers):
            return
        self._script(f'tell application "System Events" to key code {key} using {{' + ', '.join(down) + '}')

    def _listening(self, patience=10):
        """Wispr Flow runs, so its listener for the shortcut does: looked at for a few seconds, as it may just have opened."""
        for _ in range(patience):
            if self.running():
                return True
            time.sleep(1)
        return self.running()

    _FLAGS = {59: 0x40000, 62: 0x40000, 58: 0x80000, 61: 0x80000, 56: 0x20000, 60: 0x20000, 55: 0x100000, 54: 0x100000}

    @classmethod
    def _press_keys(cls, key, modifiers):
        """The key is pressed through macOS' own event tap, as Lectio itself; False when macOS does not let it. Only a
        chord safe_chord allows: no event is made for any other."""
        if safe_chord([key, *modifiers]) != (key, list(modifiers)):
            return False
        try:
            import ctypes
            services = ctypes.CDLL('/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices')
            services.AXIsProcessTrusted.restype = ctypes.c_bool
            trusted = bool(services.AXIsProcessTrusted())
            print('Wispr Flow: Lectio må sende tastetryk:', trusted, flush=True)
            if not trusted:
                return False
            services.CGEventCreateKeyboardEvent.restype = ctypes.c_void_p
            services.CGEventCreateKeyboardEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint16, ctypes.c_bool]
            services.CGEventSetFlags.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
            services.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
            services.CFRelease.argtypes = [ctypes.c_void_p]
            # As a hand does it: the modifier keys go down one by one, then the key, and all are let go again. Wispr
            # Flow knows its shortcut by the modifier keys themselves, not only by the key's flags.
            flags = 0

            def post(code, down):
                event = services.CGEventCreateKeyboardEvent(None, code, down)
                if not event:
                    raise ValueError('no event')
                services.CGEventSetFlags(event, flags)
                services.CGEventPost(0, event)
                services.CFRelease(event)
                time.sleep(.05)
            for code in modifiers:
                flags |= cls._FLAGS.get(code, 0)
                post(code, True)
            post(key, True)
            time.sleep(.08)
            post(key, False)
            for code in reversed(modifiers):
                flags &= ~cls._FLAGS.get(code, 0)
                post(code, False)
            return True
        except (OSError, AttributeError, ValueError):
            return False

    def stop(self):
        """Wispr Flow's own stop button is pressed; True when one was found."""
        return self._click(STOP_BUTTONS)

    def press_start(self):
        """Wispr Flow's own start button is pressed; True when one was found."""
        return self._click(START_BUTTONS)

    def _click(self, labels):
        names = '{' + ', '.join('"' + name + '"' for name in labels) + '}'
        found = self._script(f'''
tell application "System Events"
 set flow to first application process whose bundle identifier is "{BUNDLE}"
 try
  set value of attribute "AXManualAccessibility" of flow to true
 end try
 delay 0.6
 repeat with w in windows of flow
  try
   repeat with e in (entire contents of w)
    try
     if class of e is button then
      set label to ""
      try
       set label to (name of e) as text
      end try
      if label is "" then
       try
        set label to (description of e) as text
       end try
      end if
      ignoring case
       if label is in {names} then
        click e
        return label
       end if
      end ignoring
     end if
    end try
   end repeat
  end try
 end repeat
 return ""
end tell''', timeout=90)
        return bool(found)

    def quit(self):
        self._script(f'tell application id "{BUNDLE}" to quit', timeout=30)

    def tuck_away(self, back_to=''):
        """Wispr Flow's own window, which it opens when a recording starts, is hidden again (7.12.2026, "den popper
        også op når man trykker"); with back_to, that app is brought to the front again. The recording goes on."""
        if not self.hide():
            try:
                self._script(f'tell application "System Events" to set visible of (first application process whose bundle identifier is "{BUNDLE}") to false', timeout=10)
            except (PermissionError, RuntimeError, OSError, subprocess.SubprocessError):
                pass
        if back_to:
            subprocess.run(['/usr/bin/open', '-b', back_to], capture_output=True, timeout=10)

    @staticmethod
    def _pids():
        try:
            found = subprocess.run(['/usr/bin/pgrep', '-f', 'Wispr Flow.app/Contents/MacOS/Wispr Flow'], capture_output=True, text=True, timeout=5).stdout.split()
        except (OSError, subprocess.SubprocessError):
            return []
        return [int(pid) for pid in found[:3] if pid.isdigit()]

    @classmethod
    def hide(cls, pids=None):
        """Wispr Flow is hidden (as ⌘H does) by Lectio itself, in under a millisecond; True when macOS did it."""
        try:
            import ctypes
            pids = cls._pids() if pids is None else pids
            if not pids:
                return False
            services = ctypes.CDLL('/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices')
            core = ctypes.CDLL('/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation')
            services.AXUIElementCreateApplication.restype = ctypes.c_void_p
            services.AXUIElementCreateApplication.argtypes = [ctypes.c_int]
            services.AXUIElementSetAttributeValue.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
            core.CFStringCreateWithCString.restype = ctypes.c_void_p
            core.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
            core.CFRelease.argtypes = [ctypes.c_void_p]
            name = core.CFStringCreateWithCString(None, b'AXHidden', 0x08000100)
            yes = ctypes.c_void_p.in_dll(core, 'kCFBooleanTrue')
            done = False
            for pid in pids:
                element = services.AXUIElementCreateApplication(pid)
                if element:
                    done = services.AXUIElementSetAttributeValue(element, name, yes) == 0 or done
                    core.CFRelease(element)
            core.CFRelease(name)
            return done
        except (OSError, AttributeError, ValueError):
            return False

    def keep_hidden(self, seconds=6):
        """From the moment the shortcut is pressed: Wispr Flow opens its own window for the recording, and it is
        hidden again 200 times a second for a few seconds. Measured 7.12.2026: at 30 times a second the window
        was on the screen for 0.09 s as it opened; this often, it is hidden before it has faded in."""
        def run():
            until, pids, looked, done, tries = time.monotonic() + seconds, [], 0.0, 0, 0
            while time.monotonic() < until:
                if not pids or time.monotonic() - looked > .4:
                    pids, looked = self._pids(), time.monotonic()  # Wispr Flow may only just have opened.
                tries += 1
                done += bool(pids) and self.hide(pids)
                time.sleep(.005)
            print(f'Wispr Flow: vinduet blev skjult {done} af {tries} gange', flush=True)
        threading.Thread(target=run, name='wispr-flow-hide', daemon=True).start()

    @staticmethod
    def trusted():
        """Whether macOS lets Lectio press keys and buttons in other apps (Tilgængelighed); None when it cannot be seen."""
        try:
            import ctypes
            services = ctypes.CDLL('/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices')
            services.AXIsProcessTrusted.restype = ctypes.c_bool
            return bool(services.AXIsProcessTrusted())
        except (OSError, AttributeError):
            return None


def quit_and_reopen(remote, wait=time.sleep):
    """Wispr Flow is quit, which ends what it records, and opened again once it has closed. True when it closed."""
    remote.quit()
    for _ in range(15):
        wait(1)
        if not remote.running():
            break
    closed = not remote.running()
    if closed:
        wait(1)
        remote.launch()
        # Wispr Flow shows its window as it opens: hidden again at once, for as long as it takes to start.
        keep = getattr(remote, 'keep_hidden', None)
        if keep:
            keep(12)
    return closed


def recorder_shortcut(flow_dir=FLOW_DIR):
    """The student's own shortcut for starting a recording in Wispr Flow, as '⌥M'; '' when there is none or it is
    one the app would not press (safe_chord)."""
    codes = _shortcut_codes(flow_dir)
    chord = safe_chord(codes)
    if not chord:
        return ''  # Not named: the app would not press it (safe_chord).
    keys = [chord[0]]
    marks = dict.fromkeys(_MODIFIERS[code] for code in sorted(codes, key=lambda code: list(_MODIFIERS).index(code) if code in _MODIFIERS else 99)
                          if code in _MODIFIERS)
    return ''.join(marks) + _KEYS[keys[0]]


def _clock(value):
    """'00:15', '0:07' or '1:02:03' as m:ss or h:mm:ss."""
    parts = [int(p) for p in re.findall(r'\d+', str(value or ''))][-3:]
    if not parts:
        return ''
    seconds = 0
    for part in parts:
        seconds = seconds * 60 + part
    hours, rest = divmod(seconds, 3600)
    return (f'{hours}:{rest // 60:02d}:{rest % 60:02d}' if hours else f'{rest // 60}:{rest % 60:02d}')


_LINES = {}  # {file: ((mtime, size), lines)}
_UNTIL = {}  # {folder: when the last line written out was said, in ms since 1970}


def transcript_lines(folder):
    """The recording's transcript as lines '[m:ss] Taler 1: …': the refined one when it is there, else the live one."""
    folder = Path(folder)
    for name in ('refined.ndjson', 'live.ndjson'):
        try:
            # Asked for twice a second while a lesson is recorded: the file is read again only when it has changed.
            stat = (folder / name).stat()
            key, mark = str(folder / name), (stat.st_mtime_ns, stat.st_size)
            kept = _LINES.get(key)
            if kept and kept[0] == mark:
                return list(kept[1])
            raw = (folder / name).read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        lines, speakers, until = [], set(), 0
        for line in raw.splitlines():
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            text = ' '.join(str(entry.get('text') or '').split()) if isinstance(entry, dict) else ''
            if not text:
                continue
            speaker = entry.get('speaker') if isinstance(entry.get('speaker'), dict) else {}
            who = str(speaker.get('name') or (f"Taler {speaker['id']}" if speaker.get('id') is not None else '')).strip()
            speakers.add(who)
            lines.append((_clock(entry.get('timestamp')), who, text))
            if isinstance(entry.get('endEpochMs'), (int, float)):
                until = max(until, int(entry['endEpochMs']))
        if lines:
            # With one voice only, "Taler 1" before every line says nothing.
            named = len(speakers - {''}) > 1
            made = [('[' + clock + '] ' if clock else '') + (who + ': ' if named and who else '') + text for clock, who, text in lines]
            if len(_LINES) > 8:
                _LINES.clear()
                _UNTIL.clear()  # Together: a kept transcript always has its end beside it.
            _LINES[key] = (mark, made)
            _UNTIL[str(folder)] = until
            return list(made)
    return []


def _overlap(start, end, lesson_start, lesson_end):
    return max(timedelta(0), min(end, lesson_end) - max(start, lesson_start))


def schedule_lessons(week_schedules):
    """The lessons in the saved week schedules, with their times: [{start, end, url, title, subject, date, number}]."""
    result = []
    for schedule in list((week_schedules or {}).values()):
        for day in (schedule or {}).get('days', []) or []:
            for event in day.get('events', []) or []:
                if not isinstance(event, dict) or event.get('cancelled') in (True, 'True') or not event.get('url'):
                    continue
                try:
                    start = datetime.fromisoformat(event.get('actual_start') or f"{day.get('date')}T{event.get('start')}:00")
                    end = datetime.fromisoformat(event.get('actual_end') or f"{day.get('date')}T{event.get('end')}:00")
                except (TypeError, ValueError):
                    continue
                start = _local(start) if start.tzinfo else start
                end = _local(end) if end.tzinfo else end
                if end > start:
                    result.append(dict(event, start=start, end=end, date=str(day.get('date') or start.date().isoformat())))
    return result


def match_lesson(recording, lessons):
    """The lesson a recording was made in: the one it overlaps most, when the overlap is a real part of a lesson."""
    start, end = recording['start'], recording['end']
    if end - start < timedelta(minutes=MIN_MINUTES):
        return None
    best, best_overlap = None, timedelta(0)
    for lesson in lessons:
        overlap = _overlap(start, end, lesson['start'], lesson['end'])
        if overlap > best_overlap:
            best, best_overlap = lesson, overlap
    if not best:
        return None
    enough = best_overlap >= timedelta(minutes=MIN_OVERLAP_MINUTES) or best_overlap >= (end - start) * MIN_OVERLAP_SHARE
    return best if enough else None


def recording_text(recording, lesson_title, transcript):
    """The material's text: what it is, Wispr Flow's summary and notes, then the transcript, trimmed in the middle
    so the lesson's beginning and end are both kept."""
    head = [f"Optagelse af timen med Wispr Flow: {lesson_title}",
            f"Optaget {recording['start']:%d.%m.%Y} kl. {recording['start']:%H.%M}–{recording['end']:%H.%M}"
            + (f" · Wispr Flows titel: {recording['title']}" if recording.get('title') else '')]
    if recording.get('summary'):
        head += ['', 'Resumé fra Wispr Flow:', recording['summary']]
    if recording.get('notes'):
        head += ['', 'Noter i Wispr Flow:', recording['notes']]
    text = '\n'.join(head)
    if not transcript:
        return text
    body = '\n'.join(transcript)
    room = TEXT_LIMIT - len(text) - 200
    if len(body) > room > 2000:
        first, last = body[:room // 3], body[-(room - room // 3):]
        first, last = first[:first.rfind('\n')] if '\n' in first else first, last[last.find('\n') + 1:] if '\n' in last else last
        body = first + '\n[… midten af timen er udeladt, fordi optagelsen er lang …]\n' + last
    return text + TRANSCRIPT_MARK + ':\n' + body


def background_text(text):
    """The previous lesson's recording for the next lesson: everything before the transcript and the lesson's end."""
    head, mark, transcript = str(text or '').partition(TRANSCRIPT_MARK)
    if not mark or len(transcript) <= BACKGROUND_TAIL:
        return text
    tail = transcript[-BACKGROUND_TAIL:]
    return head + TRANSCRIPT_MARK + ' (kun slutningen af timen):\n' + tail[tail.find('\n') + 1:]


class LessonRecordings:
    """The bridge's switch and memory for one Lectio profile, kept in wispr-flow.json."""

    def __init__(self, data_dir, flow_dir=FLOW_DIR):
        self.path = Path(data_dir) / 'wispr-flow.json'
        self.flow_dir = Path(flow_dir)
        self.lock = threading.Lock()
        self.busy = threading.Lock()
        self.wake = threading.Event()
        self.heard_now = {}  # {module url: (when told, [(end in ms, text)], the words being said)}: never saved.

    def _state(self):
        state = load_json(self.path, {}, validator=lambda value: isinstance(value, dict))
        state.setdefault('enabled', False)
        state['imported'] = state.get('imported') if isinstance(state.get('imported'), dict) else {}
        # bound: recordings the student gave a module ({meeting: module}); armed: the module waiting for the next one.
        state['bound'] = {key: row for key, row in (state.get('bound') if isinstance(state.get('bound'), dict) else {}).items()
                          if isinstance(row, dict) and row.get('url')}
        if not (isinstance(state.get('armed'), dict) and state['armed'].get('url') and state['armed'].get('since')):
            state.pop('armed', None)
        # auto: the lessons recorded by the app itself ({lesson: what was done}), so nothing is done twice.
        state['auto_done'] = {key: row for key, row in (state.get('auto_done') if isinstance(state.get('auto_done'), dict) else {}).items()
                              if isinstance(row, dict)}
        # ended: recordings the app ended by quitting Wispr Flow, whose own rows have no end ({meeting: when}).
        state['ended'] = {key: when for key, when in (state.get('ended') if isinstance(state.get('ended'), dict) else {}).items()
                          if isinstance(when, str)}
        return state

    def _recordings(self):
        """Wispr Flow's recordings, one under way with end None. One the app ended by quitting Wispr Flow can be left
        without an end there: it is not under way, and the next lesson must not get it for its own."""
        rows, ended = read_recordings(self.flow_dir, running=True), self._state()['ended']
        for row in rows:
            if row['end'] is None and row['id'] in ended:
                row['end'] = max(datetime.fromisoformat(ended[row['id']]), row['start'] + timedelta(seconds=1))
        return rows

    def _remember_end(self, meetings, now):
        with self.lock:
            state = self._state()
            for meeting in meetings:
                state['ended'][meeting] = now.isoformat(timespec='seconds')
            state['ended'] = dict(list(state['ended'].items())[-20:])
            self._save(state)

    @staticmethod
    def _module(module):
        row = {key: ' '.join(str((module or {}).get(key) or '').split())[:300 if key != 'url' else 2000] for key in ('url', 'title', 'subject', 'date')}
        if not row['url']:
            raise ValueError('Modulet mangler.')
        if not row['subject']:
            raise ValueError('Appen kender ikke modulets fag, så optagelsen kan ikke lægges ind til det.')
        return row

    def _need_on(self, state):
        if not state.get('enabled'):
            raise ValueError('Slå optagelser fra Wispr Flow til først.')

    def arm(self, module, now=None):
        """The student records this module now: the next recording made in Wispr Flow belongs to it."""
        module = self._module(module)
        with self.lock:
            state = self._state()
            self._need_on(state)
            state['armed'] = dict(module, since=(now or datetime.now()).isoformat(timespec='seconds'))
            self._save(state)
        self.wake.set()

    def disarm(self, url):
        """The module no longer waits for a recording; one already under way for it is let go too."""
        with self.lock:
            state = self._state()
            if (state.get('armed') or {}).get('url') == url:
                state.pop('armed')
            state['bound'] = {key: row for key, row in state['bound'].items() if row.get('url') != url}
            self._save(state)

    def attach(self, meeting, module):
        """A recording already made is given to this module."""
        module = self._module(module)
        with self.lock:
            state = self._state()
            self._need_on(state)
            state['bound'][str(meeting)] = module
            self._save(state)
        self.wake.set()

    # The module's red dot (6.12.2026, "knappen skal rent faktisk kunne snakke sammen med wispr-flow"): one press starts
    # Wispr Flow's recording for this module, the next one ends it.
    def _under_way(self, now):
        """The recordings Wispr Flow is making right now (one cut off when Wispr Flow was quit is not one)."""
        stopped = {row.get('meeting') for row in self._state()['auto_done'].values() if row.get('stopped') and row.get('stop_method') != 'failed'}
        return [row for row in self._recordings()
                if row['end'] is None and row['id'] not in stopped and now - row['start'] < timedelta(hours=RUNNING_HOURS) and not _cut_off(row, now)]

    def record(self, module, remote, now=None, wait=time.sleep):
        """Wispr Flow records this module from now. A recording already under way is given to the module instead: a
        second press of the shortcut would end it. dict(started, already)."""
        clock = (lambda: now) if now else datetime.now
        module = self._module(module)
        self._need_on(self._state())
        running = self._under_way(clock())
        if running:
            self.attach(max(running, key=lambda row: row['start'])['id'], module)
            return dict(started=True, already=True)
        problems = []
        pressed = self._press(remote, module, clock(), problems.append, wait)
        keep = getattr(remote, 'keep_hidden', None)
        if keep and not pressed.get('gave_up'):
            keep()
        if pressed.get('gave_up'):
            raise ValueError(problems[0] if problems else 'Optagelsen kunne ikke startes.')
        # The shortcut may only have opened Wispr Flow's recorder: when no recording shows itself, its own start
        # button is pressed once.
        for attempt in range(2):
            for _ in range(20):
                wait(.25)
                if self._under_way(clock()):
                    # The module takes it at once, so its dot shows the recording from the first look.
                    self._claim(self._recordings(), clock())
                    # Wispr Flow's own window is being kept hidden since the press (keep_hidden). Lectio is not brought to
                    # the front: that pulled the student out of whatever was on the screen (seen 7.12.2026).
                    return dict(started=True, already=False)
            if attempt:
                break
            try:
                if not remote.press_start():
                    break
            except (PermissionError, RuntimeError, ValueError, OSError, subprocess.SubprocessError):
                break
        return dict(started=False, already=False)

    def stop_recording(self, url, remote, now=None, wait=time.sleep):
        """The module's recording is ended: Wispr Flow's stop button, else Wispr Flow is quit and opened again (which
        ends what it records). A module that only waited for a recording stops waiting. True when one was ended."""
        clock = (lambda: now) if now else datetime.now
        state = self._state()
        mine = {meeting for meeting, target in state['bound'].items() if target.get('url') == url}
        running = [row for row in self._under_way(clock()) if row['id'] in mine]
        with self.lock:
            state = self._state()
            if (state.get('armed') or {}).get('url') == url:
                state.pop('armed')
                self._save(state)
        if not running:
            return False
        # Wispr Flow is quit, which ends and saves what it records, and opened again hidden (7.12.2026). Its stop
        # button is only there to press while its window is shown, and looking for it was slow and brought the window
        # up; quitting is the same every time. The button is the way left when Wispr Flow will not close.
        def ended():
            return not any(row['id'] in mine for row in self._under_way(clock()))
        closed = False
        try:
            closed = quit_and_reopen(remote, wait)
        except (PermissionError, RuntimeError, OSError, subprocess.SubprocessError):
            closed = False
        if not closed:
            try:
                clicked = remote.stop()
            except (PermissionError, RuntimeError, OSError, subprocess.SubprocessError):
                clicked = False
            if not clicked:
                raise RuntimeError('Optagelsen kunne ikke stoppes. Stop den selv i Wispr Flow.')
        # The recording has its end a moment after: waited for, so the module is told what is true.
        for _ in range(40):
            if ended():
                break
            wait(.3)
        else:
            if closed:  # Wispr Flow was quit and left the row without an end.
                self._remember_end([row['id'] for row in running], clock())
        self.wake.set()
        return True

    def remove(self, ident, store):
        """A recording laid in to a module is deleted from the app (7.12.2026). It stays in Wispr Flow, which the app
        never changes, and is not laid in again: the app remembers it has had it."""
        item = store.get(str(ident))
        if not item or (item.get('origin') or {}).get('app') != APP:
            raise ValueError('Optagelsen findes ikke længere.')
        store.remove(item['id'])

    def discard(self, meeting, url, now=None):
        """A recording still being written out for a module is deleted before it is laid in (7.12.2026): the module
        lets go of it, and the app remembers not to lay it in. It stays in Wispr Flow."""
        now = now or datetime.now()
        with self.lock:
            state = self._state()
            if (state['bound'].get(str(meeting)) or {}).get('url') != url:
                raise ValueError('Optagelsen findes ikke længere.')
            state['bound'].pop(str(meeting))
            state['imported'][str(meeting)] = dict(final=True, removed=True, at=now.isoformat(timespec='seconds'))
            self._save(state)
        self.heard_now.pop(url, None)

    def heard(self, url, rows, partial, at=None):
        """What the Mac itself has heard of the lesson that Wispr Flow has not written out yet, told by the module's
        page as it is said. Kept in memory only, for the module's chat."""
        kept = []
        for row in rows if isinstance(rows, list) else []:
            if isinstance(row, dict) and isinstance(row.get('end'), (int, float)) and str(row.get('text') or '').strip():
                kept.append((int(row['end']), ' '.join(str(row['text']).split())[:1000]))
        if len(self.heard_now) > 8:
            self.heard_now.clear()
        self.heard_now[str(url)] = (time.time() if at is None else at, kept[-60:], ' '.join(str(partial or '').split())[:1000])

    def _heard_after(self, url, until, at=None):
        told = self.heard_now.get(url)
        age = (time.time() if at is None else at) - told[0] if told else HEARD_KEPT + 1
        if age > HEARD_KEPT:
            return ''
        return ' '.join([text for end, text in told[1] if end > until] + ([told[2]] if told[2] and age <= HEARD_FRESH else []))[-HEARD_LIMIT:].strip()

    def transcript_of(self, ident, store):
        """A recording laid in to a module, as text to read and copy: dict(title, text)."""
        item = store.get(str(ident))
        if not item or (item.get('origin') or {}).get('app') != APP:
            raise ValueError('Optagelsen findes ikke længere.')
        text = str(item.get('text') or '')
        # The material is trimmed in the middle for the AI; here the student reads all of it, from Wispr Flow's own files.
        try:
            lines = transcript_lines(self.flow_dir / 'meetings' / str(item['origin'].get('meeting') or '-'))
        except (OSError, ValueError):
            lines = []
        if lines:
            text = text.split(TRANSCRIPT_MARK)[0] + TRANSCRIPT_MARK + ':\n' + '\n'.join(lines)
        return dict(title=item.get('title', ''), text=text)

    def _save(self, state):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic_json(self.path, state)

    def enabled(self):
        return bool(self._state().get('enabled'))

    def set_enabled(self, value):
        with self.lock:
            state = self._state()
            state['enabled'] = bool(value)
            if not value:
                state.pop('error', None)
                state.pop('auto_problem', None)
                state['auto'] = False  # Off is off: turning Wispr Flow on again does not start recording lessons.
            self._save(state)
        self.wake.set()  # Off as well: a recording the app started is stopped now.
        return self.snapshot()

    def set_auto(self, value):
        with self.lock:
            state = self._state()
            if value:
                self._need_on(state)
            state['auto'] = bool(value)
            self._save(state)
        self.wake.set()
        return self.snapshot()

    def auto(self):
        state = self._state()
        return bool(state.get('enabled') and state.get('auto'))

    def snapshot(self):
        state = self._state()
        laid_in = [dict(meeting=key, **{k: row.get(k) for k in ('title', 'lesson', 'lesson_date', 'at')})
                   for key, row in state['imported'].items() if isinstance(row, dict) and row.get('material')]
        laid_in.sort(key=lambda row: str(row.get('at') or ''), reverse=True)
        return dict(installed=installed(self.flow_dir), enabled=bool(state.get('enabled')), checked=state.get('checked', ''),
                    error=state.get('error', ''), count=len(laid_in), recent=laid_in[:5], busy=self.busy.locked(),
                    auto=bool(state.get('auto')), auto_problem=str(state.get('auto_problem') or ''), shortcut=recorder_shortcut(self.flow_dir),
                    # "Opdatér helt" started by the app itself at a lesson's start: the page follows each job once.
                    full_updates=[dict(url=key, job=row['update_job']) for key, row in state['auto_done'].items() if row.get('update_job')])

    def sync(self, store, lessons, subject_of, now=None):
        """Lay in every finished recording not laid in before. Returns the materials laid in this time."""
        if not self.busy.acquire(blocking=False):
            return []
        try:
            return self._sync(store, lessons, subject_of, now or datetime.now())
        finally:
            self.busy.release()

    def _sync(self, store, lessons, subject_of, now):
        with self.lock:
            state = self._state()
            if not state.get('enabled'):
                return []
        added, error = [], ''
        try:
            recordings = self._recordings()
        except (OSError, sqlite3.Error, ValueError) as exc:
            recordings, error = [], (str(exc) if isinstance(exc, (FileNotFoundError, ValueError)) else 'Wispr Flows optagelser kunne ikke læses lige nu.')
        done = state['imported']
        bound = {} if error else self._claim(recordings, now)  # Unread: nothing is claimed and nothing let go.
        for recording in recordings:
            target = bound.get(recording['id'])
            if recording['end'] is None and target:
                recording['end'] = _cut_off(recording, now)
            if recording['end'] is None:
                continue  # Under way.
            if target:
                # The student gave it to this module: no schedule, no shortest length, and no long wait for the summary.
                if any(target['url'] in row.get('modules', []) for row in _materials_of(store, recording['id'])):
                    self._unbind(recording['id'])
                    continue
                ready = recording['transcript_ready'] and recording['summary_ready'] or now - recording['end'] >= BOUND_WAIT
                url, subject, title, date = target['url'], target['subject'], target.get('title') or 'Timen', target.get('date') or f"{recording['start']:%Y-%m-%d}"
            else:
                if isinstance(done.get(recording['id']), dict) and done[recording['id']].get('final'):
                    continue
                if now - recording['end'] > timedelta(days=RETRY_DAYS):
                    continue
                ready = recording['transcript_ready'] and recording['summary_ready'] or now - recording['end'] >= READY_WAIT
                lesson = match_lesson(recording, lessons) if ready else None
                if lesson is None:
                    continue  # Its week is not in the schedules yet, or it was no lesson: tried again while it is new.
                url, subject, title, date = lesson['url'], subject_of(lesson), lesson.get('module_title') or lesson.get('title') or 'Timen', lesson.get('date', '')
            if not ready or not subject:
                continue
            transcript = transcript_lines(recording['folder'])
            if not (transcript or recording.get('summary') or recording.get('notes')):
                continue  # Nothing to read yet (Wispr Flow is still fetching it): tried again, never laid in empty.
            with self.lock:
                if (self._state()['imported'].get(recording['id']) or {}).get('removed'):
                    continue  # Deleted by the student while it was being written out.
            text = recording_text(recording, title, transcript)
            name = re.sub(r'[^\w .()–-]', '_', f"Optagelse {recording['start']:%Y-%m-%d %H.%M} {subject}.txt")
            try:
                item = store.add(subject, f"Optagelse af timen {recording['start']:%d.%m} – {recording.get('title') or title}",
                                 name=name, data=text.encode('utf-8'), modules=[url], notice=NOTICE,
                                 origin=dict(app=APP, meeting=recording['id'], lesson=title, lesson_url=url,
                                             lesson_date=date, start=recording['start'].isoformat(timespec='minutes'),
                                             end=recording['end'].isoformat(timespec='minutes'), transcript=bool(transcript)))
            except ValueError as exc:
                error = str(exc)
                break
            added.append(item)
            with self.lock:
                fresh = self._state()
                fresh['imported'][recording['id']] = dict(final=True, material=item['id'], title=item['title'], lesson=title,
                                                          lesson_date=date, at=now.isoformat(timespec='seconds'))
                fresh['bound'].pop(recording['id'], None)
                self._save(fresh)
        with self.lock:
            fresh = self._state()
            fresh.update(checked=now.isoformat(timespec='seconds'), error=error)
            self._save(fresh)
        return added

    def pending(self):
        """A module waits for a recording, or one is being written out for a module: looked at often."""
        state = self._state()
        return bool(state.get('armed') or state['bound'])

    def _unbind(self, meeting):
        with self.lock:
            state = self._state()
            if state['bound'].pop(meeting, None):
                self._save(state)

    def _claim(self, recordings, now):
        """The armed module takes the first recording made since it was armed (one under way then counts). Returns
        what is bound: {meeting: module}."""
        with self.lock:
            state = self._state()
            armed, bound = state.get('armed'), state['bound']
            # A bound recording Wispr Flow no longer has (the student, or Wispr Flow itself, deleted it as started by
            # mistake) is let go, so the module does not wait for it for ever.
            known = {row['id'] for row in recordings}
            gone = [key for key in bound if key not in known]
            for key in gone:
                bound.pop(key)
            if gone:
                self._save(state)
            if armed:
                try:
                    since = datetime.fromisoformat(armed['since'])
                except ValueError:
                    since = None
                new = [row for row in recordings if since and row['id'] not in bound and row['id'] not in state['imported']
                       and (row['end'] or _cut_off(row, now) or now) > since and row['start'] > since - timedelta(hours=RUNNING_HOURS)]
                if new:
                    first = min(new, key=lambda row: row['start'])
                    bound[first['id']] = {key: armed.get(key, '') for key in ('url', 'title', 'subject', 'date')}
                if new or not since or now - since > timedelta(hours=ARM_HOURS):
                    state.pop('armed')
                    self._save(state)
            return dict(bound)

    def module_status(self, url, store, now=None):
        """What the module's own Wispr Flow control shows: whether it waits for a recording, one under way or being
        written out for it, the recordings it has, and the newest ones that could be attached."""
        now = now or datetime.now()
        state = self._state()
        result = dict(installed=installed(self.flow_dir), enabled=bool(state.get('enabled')), error='', armed=False, armed_elsewhere='',
                      shortcut=recorder_shortcut(self.flow_dir), recording=None, waiting=[], here=[], recent=[],
                      may_press=FlowRemote.trusted() is not False)
        if not result['installed'] or not result['enabled']:
            return result
        armed = state.get('armed') or {}
        result['armed'] = armed.get('url') == url
        result['armed_elsewhere'] = '' if result['armed'] else str(armed.get('title') or '')
        mine = [row for row in store.public() if (row.get('origin') or {}).get('app') == APP]
        result['here'] = [dict(id=row['id'], title=row['title'], start=row['origin'].get('start', ''), end=row['origin'].get('end', ''))
                          for row in mine if url in row.get('modules', [])]
        here = {row['origin'].get('meeting') for row in mine if url in row.get('modules', [])}
        elsewhere = {row['origin'].get('meeting'): row['origin'].get('lesson', '') for row in mine if url not in row.get('modules', [])}
        try:
            recordings = self._recordings()
        except (OSError, sqlite3.Error, ValueError) as exc:
            result['error'] = str(exc) if isinstance(exc, (FileNotFoundError, ValueError)) else 'Wispr Flows optagelser kunne ikke læses lige nu.'
            return result
        for recording in recordings:
            row = dict(id=recording['id'], title=recording['title'] or 'Uden titel', start=recording['start'].isoformat(timespec='minutes'),
                       minutes=round(((recording['end'] or now) - recording['start']).total_seconds() / 60))
            target = state['bound'].get(recording['id']) or {}
            if recording['end'] is None:
                # One cut off when Wispr Flow was quit is no longer recording, as start and stop see it too.
                if target.get('url') == url and now - recording['start'] < timedelta(hours=RUNNING_HOURS) and not _cut_off(recording, now):
                    result['recording'] = row
            elif recording['id'] in here:
                continue
            elif target.get('url') == url:
                result['waiting'].append(row)
            elif len(result['recent']) < 8:
                result['recent'].append(dict(row, lesson=elsewhere.get(recording['id'], '')))
        return result

    def auto_tick(self, lessons, subject_of, remote, now=None, update=None, notify=None, wait=time.sleep):
        """Automatic recording, looked at every few seconds: start the lesson under way, stop the one that ended.
        update(module) runs the lesson's "Opdatér helt"; notify(title, text) tells the student what went wrong."""
        now = now or datetime.now()
        # Turned off in the middle of a lesson: nothing new is started, but what the app itself started is stopped at
        # once, so the microphone never runs on after "off".
        auto = self.auto()
        if not auto and not self.owes_stop(now):
            return
        try:
            recordings = self._recordings()
        except (OSError, sqlite3.Error, ValueError):
            return
        by_id = {row['id']: row for row in recordings}
        if not auto:
            self._claim(recordings, now)  # With Wispr Flow off nothing else gives a press its recording.
        with self.lock:
            state = self._state()
            done, bound = dict(state['auto_done']), dict(state['bound'])
        # Under way and the student's own: never one the app started or one already given to a lesson (a recording
        # Wispr Flow was quit in the middle of keeps a row without an end).
        known = self._known(state)
        under_way = [row for row in recordings if row['end'] is None and now - row['start'] < timedelta(hours=RUNNING_HOURS) and row['id'] not in known
                     and not _cut_off(row, now)]
        changed, problem = {}, None

        def said(text):
            nonlocal problem
            problem = text
            if notify:
                try:
                    notify('Wispr Flow', text)
                except Exception:
                    pass

        # A press whose recording has shown itself since: that recording is the lesson's, and the app's to stop.
        for key, row in list(done.items()):
            mine = next((meeting for meeting, target in bound.items() if target.get('url') == key and meeting in by_id), '')
            if row.get('pressed') and not row.get('meeting') and mine:
                done[key] = changed[key] = dict(row, meeting=mine, owned=True)
        # The lessons that ended: the recording the app started for them is stopped, one way at a time.
        for key, row in done.items():
            if not row.get('meeting') or row.get('stopped') or not row.get('owned') or (auto and str(row.get('end') or '9') > now.isoformat()):
                continue
            recording = by_id.get(row['meeting'])
            step, since = int(row.get('stop_step') or 0), row.get('stop_at')
            if recording is None or recording['end'] is not None:
                changed[key] = dict(row, stopped=now.isoformat(timespec='seconds'), stop_method=('none', 'button', 'quit', 'quit')[min(step, 3)])
                continue
            # Off, and the row is an old one whose recording was cut off (Wispr Flow was quit) and so keeps no end:
            # nothing runs for it, and a stop now would end whatever the student records at the moment.
            if not auto and (_cut_off(recording, now) or now - recording['start'] >= timedelta(hours=RUNNING_HOURS)):
                changed[key] = dict(row, stopped=now.isoformat(timespec='seconds'), stop_method='none')
                continue
            if since and now - datetime.fromisoformat(since) < (AUTO_CLICK_WAIT if step == 1 and row.get('clicked') else AUTO_STOP_WAIT):
                continue
            try:
                if step == 0:
                    if remote.stop():
                        changed[key] = dict(row, stop_step=1, stop_at=now.isoformat(timespec='seconds'), clicked=True)
                        continue
                    step = 1  # No stop button to press: straight on to the next way.
                if step == 1:
                    if quit_and_reopen(remote, wait):
                        # Wispr Flow has closed, so nothing is recorded any more, whatever its row says.
                        changed[key] = dict(row, stopped=now.isoformat(timespec='seconds'), stop_method='quit')
                        continue
                elif step >= 2:
                    said(f"Optagelsen af {row.get('title') or 'timen'} kunne ikke stoppes. Stop den selv i Wispr Flow.")
                    changed[key] = dict(row, stopped=now.isoformat(timespec='seconds'), stop_method='failed')
                    continue
            except (PermissionError, RuntimeError, ValueError, OSError, subprocess.SubprocessError) as exc:
                if step >= 1:
                    said(f"Optagelsen af {row.get('title') or 'timen'} kunne ikke stoppes: {exc}")
                    changed[key] = dict(row, stopped=now.isoformat(timespec='seconds'), stop_method='failed')
                    continue
            changed[key] = dict(row, stop_step=step + 1, stop_at=now.isoformat(timespec='seconds'))
        # The lesson under way: recorded from the moment the app sees it, also when the Mac was opened late.
        current = [lesson for lesson in lessons if real_lesson(lesson) and lesson['start'] <= now < lesson['end'] - AUTO_LATEST_START]
        lesson = max(current, key=lambda row: row['start']) if current else None
        subject = subject_of(lesson) if lesson else ''
        if auto and lesson and subject:
            key = lesson['url']
            row = dict(changed.get(key) or done.get(key) or {})
            module = dict(url=lesson['url'], title=lesson.get('module_title') or lesson.get('title') or 'Timen', subject=subject, date=lesson.get('date', ''))
            # The lesson before is still being stopped (the Mac woke in this one): its recording is not this lesson's,
            # and a press now would only end it. This lesson is started at the next look.
            closing = {item.get('meeting') for other, item in {**done, **changed}.items()
                       if other != key and item.get('owned') and not item.get('stopped') and str(item.get('end') or '9') <= now.isoformat()}
            if not row and any(item['id'] in closing and item['end'] is None and not _cut_off(item, now) for item in recordings):
                pass
            elif not row:
                row = dict(title=module['title'], end=lesson['end'].isoformat(timespec='seconds'), at=now.isoformat(timespec='seconds'))
                ended = {item.get('meeting') for item in list(done.values()) + list(changed.values()) if item.get('stopped')}
                given = next((item for item in recordings if item['end'] is None and item['id'] in bound and item['id'] not in ended
                              and not _cut_off(item, now) and now - item['start'] < timedelta(hours=RUNNING_HOURS)), None)
                if given:
                    # A recording started from a module's red dot is running: the shortcut is not pressed (it would end
                    # it), and it stays with the module the student gave it to.
                    row.update(meeting=given['id'], owned=False)
                elif under_way:
                    # The student is already recording: that recording is the lesson's, and it is theirs to stop.
                    self.attach(under_way[0]['id'], module)
                    row.update(meeting=under_way[0]['id'], owned=False)
                else:
                    row.update(self._press(remote, module, now, said, wait))
                changed[key] = row
                if update and now - lesson['start'] <= AUTO_UPDATE_WINDOW:
                    # After the recording is on its way, so a Lectio that asks for login never costs the recording.
                    try:
                        started = update(module)
                        changed[key]['updated'] = True
                        # The job's name, so a page that has the module open lets go of what it shows of it (snapshot).
                        if isinstance(started, dict) and started.get('job'):
                            changed[key]['update_job'] = str(started['job'])[:100]
                    except Exception as exc:
                        changed[key]['update_error'] = str(exc)[:200]
            elif not row.get('meeting') and row.get('pressed'):
                if not under_way and now - datetime.fromisoformat(row['pressed']) >= AUTO_PRESS_WAIT:
                    if int(row.get('presses') or 1) < 2:
                        changed[key] = dict(row, **self._press(remote, module, now, said, wait), presses=2)
                    elif not row.get('gave_up'):
                        said(f"Wispr Flow startede ikke optagelsen af {module['title']}. Start den selv" + (f" med {recorder_shortcut(self.flow_dir)}." if recorder_shortcut(self.flow_dir) else '.'))
                        changed[key] = dict(row, gave_up=True)
        if changed or problem is not None:
            with self.lock:
                state = self._state()
                state['auto_done'].update(changed)
                oldest = (now - timedelta(days=AUTO_KEPT_DAYS)).isoformat()
                state['auto_done'] = {key: row for key, row in state['auto_done'].items() if str(row.get('at') or '') >= oldest}
                if problem is not None:
                    state['auto_problem'] = problem
                elif any(row.get('meeting') for row in changed.values()):
                    state.pop('auto_problem', None)
                self._save(state)
            self.wake.set()

    def owes_stop(self, now=None):
        """The app started a recording it has not stopped yet, or pressed the shortcut a moment ago and has not seen
        the recording: looked at also when automatic recording is off."""
        now = now or datetime.now()
        for row in self._state()['auto_done'].values():
            if row.get('stopped'):
                continue
            if row.get('meeting') and row.get('owned'):
                return True
            try:
                if row.get('pressed') and not row.get('meeting') and now - datetime.fromisoformat(row['pressed']) < AUTO_CLICK_WAIT:
                    return True
            except ValueError:
                pass
        return False

    @staticmethod
    def _known(state):
        """The recordings the app started itself or has given to a lesson."""
        known = set(state['bound']) | {row.get('meeting') for row in state['auto_done'].values()}
        return known | {(state.get('auto_trial') or {}).get('meeting')}

    def _press(self, remote, module, now, said, wait=time.sleep):
        """The module is armed and Wispr Flow's shortcut pressed; what to remember of it."""
        try:
            self.arm(module, now=now)
            if remote.launch():
                wait(8)  # Wispr Flow listens for its shortcut a moment after it opens.
            remote.start()
        except (PermissionError, RuntimeError, ValueError, OSError, subprocess.SubprocessError) as exc:
            # Only the arm just set is undone: a recording the module already has, still being written out, stays its.
            with self.lock:
                state = self._state()
                if (state.get('armed') or {}).get('url') == module['url']:
                    state.pop('armed')
                    self._save(state)
            said(f"Optagelsen af {module['title']} kunne ikke startes: {exc}")
            return dict(gave_up=True)
        return dict(pressed=now.isoformat(timespec='seconds'))

    def try_now(self, remote, seconds=20, wait=time.sleep, clock=datetime.now):
        """"Prøv nu" in Forbindelser: start a recording, let it run a moment, stop it. Says what worked."""
        with self.lock:
            self._need_on(self._state())

        def rows():
            return {row['id']: row for row in self._recordings()}

        before, known = rows(), self._known(self._state())
        if any(row['end'] is None and ident not in known and clock() - row['start'] < timedelta(hours=RUNNING_HOURS) for ident, row in before.items()):
            raise ValueError('Wispr Flow optager allerede. Stop den optagelse først.')
        # One the app knows (a module's, or a lesson's own) counts too: the shortcut press would end it.
        # (Not one the app itself ended by quitting Wispr Flow: its row keeps no end.)
        state = self._state()
        over = {(state.get('auto_trial') or {}).get('meeting')} | {row.get('meeting') for row in state['auto_done'].values() if row.get('stopped')}
        if any(row['id'] not in over for row in self._under_way(clock())):
            raise ValueError('Wispr Flow optager allerede. Stop den optagelse først.')
        if remote.launch():
            wait(8)
        remote.start()
        new = None
        for _ in range(15):
            wait(2)
            new = next((ident for ident, row in rows().items() if ident not in before and row['end'] is None), None)
            if new:
                break
        if not new:
            return dict(started=False, stopped=False, text='Genvejen blev trykket, men Wispr Flow startede ingen optagelse. Tjek, at Lectio er slået til under Systemindstillinger → Anonymitet & sikkerhed → Tilgængelighed.')
        wait(seconds)
        method = ''
        for name, act in (('button', remote.stop), ('quit', lambda: quit_and_reopen(remote, wait))):
            try:
                result = act()
            except (PermissionError, RuntimeError, OSError, subprocess.SubprocessError):
                continue
            if result is False:
                continue
            if name == 'quit':
                method = name  # Wispr Flow closed: the recording has stopped, whatever its row says.
                self._remember_end([new], clock())
                break
            for _ in range(12):
                wait(2)
                row = rows().get(new)
                if row is None or row['end'] is not None:
                    method = name
                    break
            if method:
                break
        with self.lock:
            state = self._state()
            state['auto_trial'] = dict(at=clock().isoformat(timespec='seconds'), meeting=new, stop_method=method or 'failed')
            self._save(state)
        if not method:
            return dict(started=True, stopped=False, text='Optagelsen startede, men kunne ikke stoppes udefra. Stop den selv i Wispr Flow. Automatikken kan starte timerne, men ikke slutte dem.')
        return dict(started=True, stopped=True, text='Optagelsen startede og blev stoppet igen' + (' med Wispr Flows stopknap.' if method == 'button' else ' ved at lukke og åbne Wispr Flow.') + ' Prøveoptagelsen ligger i Wispr Flow og kan slettes dér.')

    def live(self, url, now=None):
        """The module's recording that is not laid in yet (under way, or ended and being written out), with what
        Wispr Flow has written of it so far: dict(meeting, title, start, running, lines), or None."""
        now = now or datetime.now()
        state = self._state()
        mine = {meeting for meeting, target in state['bound'].items() if target.get('url') == url}
        if not state.get('enabled') or not mine:
            return None
        try:
            recordings = [row for row in self._recordings() if row['id'] in mine]
        except (OSError, sqlite3.Error, ValueError):
            return None
        recordings = [row for row in recordings if row['end'] is not None or now - row['start'] < timedelta(hours=RUNNING_HOURS)]
        if not recordings:
            return None
        recording = max(recordings, key=lambda row: row['start'])
        lines = transcript_lines(recording['folder'])
        # until: when the last line written out was said. The page shows what the Mac itself heard after that.
        return dict(meeting=recording['id'], title=recording['title'], start=recording['start'], running=recording['end'] is None,
                    lines=lines, until=_UNTIL.get(str(Path(recording['folder'])), 0) if lines else 0)

    def live_lines(self, url, meeting='', after=0, now=None):
        """For the module's panel, asked for every few seconds: only the lines after those it already shows."""
        live = self.live(url, now)
        if not live:
            return None
        try:
            after = max(0, int(after)) if meeting == live['meeting'] else 0
        except (TypeError, ValueError):
            after = 0
        if after > len(live['lines']):
            after = 0  # The refined transcript took the live one's place and is shorter: shown from the top.
        return dict(meeting=live['meeting'], running=live['running'], total=len(live['lines']), after=after, lines=live['lines'][after:],
                    until=live.get('until', 0))

    def live_source(self, url, now=None, at=None):
        """The same for the module's chat: what has been said in the lesson so far, as a source. The newest is kept
        when the lesson is long, for the chat is asked about what was just said."""
        live = self.live(url, now)
        # The newest words: what the Mac itself heard after Wispr Flow's last line, while the recording runs.
        newest = self._heard_after(url, live['until'], at) if live and live['running'] else ''
        if not live or not (live['lines'] or newest):
            return None
        body = '\n'.join(live['lines'])
        if len(body) > TEXT_LIMIT:
            body = body[-TEXT_LIMIT:]
            body = '[… timens begyndelse er udeladt …]\n' + body[body.find('\n') + 1:]
        if newest:
            body += ('\n' if body else '') + '[Sagt lige nu, hørt af Macen og endnu ikke skrevet ud af Wispr Flow – kan have småfejl] ' + newest
        head = f"Live-transskription af timen med Wispr Flow, optaget fra kl. {live['start']:%H.%M}" + (' (optagelsen er i gang)' if live['running'] else ' (timen er slut)')
        return dict(title='Live-transskription af timen', url='wispr-flow-live:' + live['meeting'], text=head + ':\n' + body, file='', pages='', section='', error='',
                    source_kind='tekst', notice=('Det er, hvad der er sagt i timen indtil nu, skrevet ud af Wispr Flow mens timen er i gang. ' if live['running'] else '') + NOTICE)

    def stamp(self):
        """What changes when Wispr Flow saves something: the database and its write-ahead log."""
        stamps = []
        for name in ('flow.sqlite', 'flow.sqlite-wal'):
            try:
                stat = (self.flow_dir / name).stat()
                stamps.append((stat.st_mtime_ns, stat.st_size))
            except OSError:
                stamps.append(None)
        return tuple(stamps)

    def run(self, store_of, lessons_of, subject_of, stop, interval=120, tick=None):
        """Look for new recordings now and then while the app runs, and at once when the bridge is turned on.
        A finished recording waits for Wispr Flow's summary, so it is looked at again even when nothing changed."""
        last, waited = None, 0
        while not stop.is_set():
            woken = self.wake.is_set()
            self.wake.clear()
            stamp = self.stamp()
            if self.enabled() and (woken or stamp != last or waited >= 15 * 60 or self.pending()):
                try:
                    self.sync(store_of(), lessons_of(), subject_of)
                except Exception as exc:  # The bridge never stops the app; the reason is shown in Forbindelser.
                    print('Wispr Flow-optagelser kunne ikke lægges ind:', exc, flush=True)
                last, waited = stamp, 0
            # Automatic recording looks at the clock every few seconds; the rest keeps its own pace.
            ticking = bool(tick) and (self.auto() or self.owes_stop())
            pace = 15 if ticking else interval
            if ticking and tick is not None:
                try:
                    tick()
                except Exception as exc:
                    print('Automatisk optagelse med Wispr Flow fejlede:', exc, flush=True)
            self.wake.wait(pace)
            waited += pace


def _cut_off(recording, now):
    """When a recording without an end was cut off (Wispr Flow was quit while it ran): the last time its files
    changed, once they have stood still a while. None while it may still be running."""
    try:
        last = max(path.stat().st_mtime for path in Path(recording['folder']).iterdir())
    except (OSError, ValueError):
        return None
    last = datetime.fromtimestamp(last)
    return last if now - last >= STALE_RUNNING and last > recording['start'] else None


def real_lesson(lesson):
    return '/aktivitet/' in str(lesson.get('url') or '') and lesson.get('activity_type') != 'Eksamen'


def _materials_of(store, meeting):
    return [row for row in store.public() if (row.get('origin') or {}).get('app') == APP and row['origin'].get('meeting') == meeting]


def lessons_with_titles(week_schedules, modules, identity):
    """The schedule's lessons, each with the title the app shows for it (from the saved lessons)."""
    titles = {identity(module): module for module in modules or [] if isinstance(module, dict) and module.get('url')}
    result = []
    for lesson in schedule_lessons(week_schedules):
        module = titles.get(identity(lesson))
        result.append(dict(lesson, module_title=(module or {}).get('title') or lesson.get('title', ''),
                           module_subject=(module or {}).get('subject', '')))
    return result
