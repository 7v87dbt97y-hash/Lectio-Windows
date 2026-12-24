"""Account-specific application paths; Chromium binaries remain shared."""
import os
import sys
import tempfile
from pathlib import Path
from lectio_core.foundation.account_profiles import AccountProfiles

# The test suite must never read or change the student's real profile: its settings
# (e.g. iBog instead of local books) would otherwise decide which tests pass.
if 'unittest' in str(sys.argv[0]) and not os.environ.get('LECTIO_DATA_DIR'):
    os.environ['LECTIO_DATA_DIR'] = tempfile.mkdtemp(prefix='lectio-test-')

APP_ROOT = Path(__file__).resolve().parents[2]
DATA_ROOT = Path(os.environ['LOCALAPPDATA']) / 'LectioWindows'
ACCOUNT_PROFILES = AccountProfiles(DATA_ROOT,os.environ.get('LECTIO_ACCOUNT_ROOT'))
EXPLICIT_DATA_DIR = bool(os.environ.get('LECTIO_DATA_DIR'))
if EXPLICIT_DATA_DIR:
    UI_DATA_DIR = Path(os.environ['LECTIO_DATA_DIR']).expanduser().resolve()
    ACTIVE_ACCOUNT = dict(key='isolated',school=os.environ.get('LECTIO_SCHOOL_NUMBER','577'),legacy=False,pending=False,data_dir=UI_DATA_DIR,browser_dir=UI_DATA_DIR/'browser-profile')
else:
    ACTIVE_ACCOUNT = ACCOUNT_PROFILES.active()
    UI_DATA_DIR = ACTIVE_ACCOUNT['data_dir']
ISOLATED = EXPLICIT_DATA_DIR or not ACTIVE_ACCOUNT['legacy']
# The Mac launcher's folder for its document-workspace socket (native/Backend.swift LectioPaths.ui): LECTIO_DATA_DIR
# when set, otherwise DATA_ROOT/ui for every profile, not the active account's own folder (accounts/<key>/ui).
NATIVE_UI_DIR = UI_DATA_DIR if EXPLICIT_DATA_DIR else DATA_ROOT/'ui'
# The original install keeps answers and books beside the code. A packaged app
# cannot write inside itself, so the launcher passes that folder when it exists.
LEGACY_ROOT = Path(os.environ['LECTIO_LEGACY_ROOT']).expanduser() if os.environ.get('LECTIO_LEGACY_ROOT') else APP_ROOT
# The original install is the folder on the Desktop, or the code itself run from there. A Besvarelser folder that
# appears beside the app anywhere else (the launcher passes the folder around the app; beside /Applications/Lectio.app
# any admin process can make one) is not it.
ORIGINAL_FOLDER = Path.home()/'Desktop/lectio app'


def _original_place(folder):
    try:return any(folder.samefile(place) for place in (ORIGINAL_FOLDER, APP_ROOT) if place.exists())
    except OSError:return False


ORIGINAL_INSTALL = False
BROWSER_PROFILE_DIR = ACTIVE_ACCOUNT['browser_dir']
ANSWER_OUTPUT_DIR = LEGACY_ROOT/'Besvarelser' if ORIGINAL_INSTALL else UI_DATA_DIR/'Besvarelser'
CHAT_WORK_DIR = UI_DATA_DIR/'Opgaver'
# The project folder holds the app, its source, the book library and earlier answers
# ("Lectio app – ny version"): the folder around the .app bundle, or around Kildekode.
PROJECT_DIR = next((parent.parent for parent in APP_ROOT.parents if parent.suffix=='.app'), APP_ROOT.parent)
# Answers written by the original desktop install stay readable, now kept in the project folder.
# They are the original owner's (the legacy profile): another student's profile never reads or trashes them.
LEGACY_ANSWER_DIRS = []
# The removed local book library. Nothing is read from it; saved lessons can still hold text read from
# it earlier, and this path is how that text is recognised and left out (book text comes from iBog).
BOOKS_ROOT = LEGACY_ROOT/'Bøger' if ORIGINAL_INSTALL else PROJECT_DIR/'Bøger'
SCHOOL_NUMBER = ACTIVE_ACCOUNT['school']
# Excel/PowerPoint writers and the file agent use the tools Codex installs; they are not ours to bundle.
CODEX_DEPENDENCIES = Path(os.environ['LECTIO_CODEX_RUNTIME']).expanduser() if os.environ.get('LECTIO_CODEX_RUNTIME') else Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies'
CODEX_TOOLS_MISSING = 'kræver de værktøjer, som Codex installerer. Åbn Codex-appen én gang, og prøv igen.'
SUBJECT_LABELS = {
    'AF':'Afsætning', 'VØ':'Virksomhedsøkonomi', 'DA':'Dansk', 'EN':'Engelsk',
    'SP':'Spansk', 'MA':'Matematik', 'HI':'Historie', 'SA':'Samfundsfag',
    'ID':'Idræt', 'SO':'Studieområdet', 'MU':'Musik', 'IO':'International økonomi',
    # Lectio writes the team as "2I Iø"; IO stays the code used in folder names.
    'IØ':'International økonomi', 'IN':'Innovation',
    'IF':'Informatik', 'AP':'Almen sprogforståelse', 'ØG':'Økonomisk grundforløb',
    'ER':'Erhvervsret', 'EC':'Erhvervscase',
}
