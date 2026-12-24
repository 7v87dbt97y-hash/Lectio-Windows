"""LibreOffice converts Office files from teachers, publishers and the web. Such a file can point outside itself: a
linked picture or OLE object, an INCLUDEPICTURE or LINK field, a linked section, a workbook link, a WEBSERVICE
formula. Nothing in the app removes those first, so LibreOffice runs confined (confined): no network and no files
from the home folder but its own profile, the file it converts, its output folder and the fonts; and its profile
starts with links and macros turned off (BlockUntrustedRefererLinks, link updates never, no macros).
"""
import os
import subprocess
import threading
from pathlib import Path
from urllib.parse import unquote, urlparse

SANDBOX = '/usr/bin/sandbox-exec'

# Calc: Content/Update/Link 1 = never (ScLkUpdMode). Writer: Content/Update/Link 2 = never (Always/On request/Never).
SETTINGS = '''<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="BlockUntrustedRefererLinks" oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="DisableMacrosExecution" oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item>
<item oor:path="/org.openoffice.Office.Calc/Content/Update"><prop oor:name="Link" oor:op="fuse"><value>1</value></prop></item>
<item oor:path="/org.openoffice.Office.Writer/Content/Update"><prop oor:name="Link" oor:op="fuse"><value>2</value></prop></item>
</oor:items>
'''


def _sb(path):
    return '"' + str(path).replace('\\', '\\\\').replace('"', '\\"') + '"'


def _real(path):
    return os.path.realpath(os.fspath(path))


def policy(*, reads, writes, home=None):
    """The sandbox rules: no IP network and no name lookups; in the home folder only the given paths."""
    home = _real(home or Path.home())
    rules = ['(version 1)', '(allow default)',
             '(deny network-outbound (remote ip))',
             '(deny network-outbound (literal "/private/var/run/mDNSResponder"))',
             '(deny file-read-data (subpath ' + _sb(home) + '))',
             '(deny file-write* (subpath ' + _sb(home) + '))']
    rules += ['(allow file-read-data (subpath ' + _sb(_real(path)) + '))' for path in reads if path]
    rules += ['(allow file-read-data file-write* (subpath ' + _sb(_real(path)) + '))' for path in writes if path]
    return '\n'.join(rules)


def _profile(command):
    for part in command:
        if part.startswith('-env:UserInstallation='):
            return Path(unquote(urlparse(part.split('=', 1)[1]).path))
    raise ValueError('LibreOffice skal have sin egen profil.')


def _converter_root(converter):
    """The installation a converter belongs to; the Codex runtime's wrapper starts the app three folders up."""
    path = Path(_real(converter))
    for parent in path.parents:
        if parent.suffix == '.app':
            return parent
    return path.parents[min(2, len(path.parents) - 1)]


_WORKS = None
_LOCK = threading.Lock()


def sandbox_works():
    """Whether sandbox-exec can confine a process here. Inside another sandbox (a test runner) it cannot; then
    LibreOffice runs with the seeded profile alone, which already refuses linked files and pictures."""
    global _WORKS
    with _LOCK:
        if _WORKS is None:
            try:
                _WORKS = os.path.exists(SANDBOX) and subprocess.run([SANDBOX, '-p', '(version 1)(allow default)', '/usr/bin/true'],
                                                                    capture_output=True, timeout=10).returncode == 0
            except (OSError, subprocess.SubprocessError):
                _WORKS = False
        return _WORKS


def seed_profile(profile):
    """A fresh profile starts with links and macros off; an existing one keeps what LibreOffice wrote."""
    settings = Path(profile) / 'user' / 'registrymodifications.xcu'
    if not settings.exists():
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_text(SETTINGS, encoding='utf-8')


def confined(command, *, reads=(), writes=()):
    """The LibreOffice command, run inside the sandbox (macOS sandbox-exec) with a seeded profile."""
    command = [str(part) for part in command]
    profile = _profile(command)
    seed_profile(profile)
    output = command[command.index('--outdir') + 1] if '--outdir' in command else None
    source = command[-1]
    if not sandbox_works():
        return command
    home = Path.home()
    allowed_reads = [_converter_root(command[0]), source, home / 'Library/Fonts', *reads]
    allowed_writes = [profile, output, home / '.cache/fontconfig', *writes]
    # LibreOffice reads the folder it starts in, which may be in the home folder: it starts in its output folder.
    start = output or str(profile)
    return [SANDBOX, '-p', policy(reads=allowed_reads, writes=allowed_writes, home=home),
            '/bin/sh', '-c', 'cd -- "$0" && exec "$@"', start, *command]


_KEPT = ('HOME', 'TMPDIR', 'USER', 'LOGNAME', 'LANG', 'LC_ALL', 'LC_CTYPE', '__CF_USER_TEXT_ENCODING')


def environment(given=None):
    """The environment of a conversion: the little LibreOffice needs from the app's own (no API keys, no DYLD_ or
    PYTHON settings, a fixed PATH), plus what the caller set itself (FONTCONFIG_FILE)."""
    kept = {key: os.environ[key] for key in _KEPT if key in os.environ}
    kept['PATH'] = '/usr/bin:/bin:/usr/sbin:/sbin'
    for key, value in (given or {}).items():
        if os.environ.get(key) != value and not key.startswith(('DYLD_', 'LD_', 'PYTHON')):
            kept[key] = value
    return kept


_ZIP, _OLE, _RTF = b'PK\x03\x04', b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1', b'{\\rtf'
# LibreOffice picks its import filter from a file's content: a ".doc" holding another format (HTML, say) opened with
# that format's filter. A file is opened only with one of its own program's Office filters, the one its first bytes
# are: a .docx renamed .doc (or an old .doc renamed .docx) still opens as Word, and nothing else does.
_WORD = ((_ZIP, 'MS Word 2007 XML'), (_OLE, 'MS Word 97'), (_RTF, 'Rich Text Format'))
_EXCEL = ((_ZIP, 'Calc MS Excel 2007 XML'), (_OLE, 'MS Excel 97'))
_POWERPOINT = ((_ZIP, 'Impress MS PowerPoint 2007 XML'), (_OLE, 'MS PowerPoint 97'))
FILTERS = {'.docx': ('Word', _WORD), '.doc': ('Word', _WORD), '.xlsx': ('Excel', _EXCEL), '.xls': ('Excel', _EXCEL),
           '.pptx': ('PowerPoint', _POWERPOINT), '.ppt': ('PowerPoint', _POWERPOINT)}


def with_input_filter(command):
    """The command with --infilter for its file (the last part): the Office filter of the file's program that its first
    bytes are. A file of a known kind whose bytes are none of them raises ValueError before LibreOffice starts; a file
    that cannot be read, or of another kind (the app's own .csv), is left to LibreOffice as before."""
    command = [str(part) for part in command]
    extension = Path(command[-1]).suffix.lower()
    if extension not in FILTERS or any(part.startswith('--infilter') for part in command):
        return command
    try:
        with open(command[-1], 'rb') as source:
            head = source.read(8)
    except OSError:
        return command
    program, kinds = FILTERS[extension]
    name = next((name for magic, name in kinds if head.startswith(magic)), None)
    if name is None:
        raise ValueError(f'Filen hedder {extension}, men er ikke en {program}-fil, så den åbnes ikke. Gem den igen fra {program}, og prøv igen.')
    return command[:-1] + ['--infilter=' + name, command[-1]]


def run(command, *, reads=(), writes=(), **options):
    """subprocess.run of a LibreOffice conversion, confined. A LibreOffice that fails confined (another installation
    than the one this was tried with) is run once more with the seeded profile alone, which still keeps linked
    files, pictures and macros out, so a document never stops opening because of the sandbox."""
    command = with_input_filter(command)
    options['env'] = environment(options.get('env'))
    wrapped = confined(command, reads=reads, writes=writes)
    try:
        return subprocess.run(wrapped, **options)
    except subprocess.CalledProcessError:
        if wrapped[0] != SANDBOX:
            raise
        return subprocess.run([str(part) for part in command], **options)
