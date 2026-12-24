"""macOS's quarantine mark for a file from the internet that can carry code.

The app writes downloaded bytes itself (Lectio attachments, materials, exam files), so nothing marks them the way a
browser download is marked, and Gatekeeper and Office's protections for internet files never applied. The mark goes
only on archives and macro-enabled Office files (the owner's choice): an ordinary .docx/.xlsx/.pdf from the teacher
opens as before, without an extra warning. The app's own answer files are never marked (their macros must run).
"""
from __future__ import annotations

import ctypes
import errno
import logging
import os
import sys
import time
import uuid
from pathlib import Path

SUFFIXES = frozenset({
    # Archives and disk images: what they unpack is marked by macOS when they are marked.
    '.zip', '.7z', '.rar', '.tar', '.gz', '.tgz', '.bz2', '.xz', '.dmg', '.iso', '.pkg',
    # Office files that can hold macros (VBA) or are add-ins.
    '.docm', '.dotm', '.xlsm', '.xltm', '.xlsb', '.xlam', '.pptm', '.potm', '.ppsm', '.ppam', '.sldm',
})
_NAME = b'com.apple.quarantine'
_NOFOLLOW, _CREATE = 0x0001, 0x0002
_libc = None


def needs_mark(path) -> bool:
    return Path(str(path)).suffix.lower() in SUFFIXES


def _setxattr():
    global _libc
    if _libc is None:
        _libc = ctypes.CDLL(None, use_errno=True)
        _libc.setxattr.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_int]
        _libc.setxattr.restype = ctypes.c_int
    return _libc.setxattr


def mark_downloaded(path, agent: str = 'Lectio') -> bool:
    """True when path carries the quarantine mark afterwards. An existing mark is kept, a link is not followed, and a
    failure (a disk without extended attributes, a missing file) never stops the file from opening: it is logged."""
    if os.name == 'nt':
        if not Path(path).is_file() or Path(path).is_symlink():return False
        with open(str(path)+':Zone.Identifier','w',encoding='ascii') as zone:
            zone.write('[ZoneTransfer]\nZoneId=3\n')
        return True
    if sys.platform != 'darwin' or not needs_mark(path):
        return False
    value = f'0081;{int(time.time()):08x};{agent};{str(uuid.uuid4()).upper()}'.encode()
    try:
        if _setxattr()(os.fsencode(str(path)), _NAME, value, len(value), 0, _NOFOLLOW | _CREATE) == 0:
            return True
        code = ctypes.get_errno()
    except (OSError, AttributeError, ValueError) as exc:
        logging.getLogger(__name__).warning('Karantænemærket kunne ikke sættes på %s: %s', Path(str(path)).name, exc)
        return False
    if code == errno.EEXIST:
        return True
    logging.getLogger(__name__).warning('Karantænemærket kunne ikke sættes på %s: %s', Path(str(path)).name, os.strerror(code))
    return False
