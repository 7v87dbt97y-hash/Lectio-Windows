"""Pictures the student pastes into the module chat (⌘V): a screenshot of a slide, a photo of a page.

The page sends each picture as base64. Only real picture files are kept (PNG, JPEG, GIF, WebP, known by their first
bytes, not by the name the page gives), each in the chat's own folder under a name made from its content.
"""
import base64
import hashlib
from pathlib import Path

MAX_PICTURES = 6
MAX_BYTES = 10_000_000
_KINDS = (
    (b'\x89PNG\r\n\x1a\n', '.png', 'image/png'),
    (b'\xff\xd8\xff', '.jpg', 'image/jpeg'),
    (b'GIF87a', '.gif', 'image/gif'),
    (b'GIF89a', '.gif', 'image/gif'),
)


def picture_kind(raw):
    """(suffix, mime) of a picture file, or None for anything else."""
    for start, suffix, mime in _KINDS:
        if raw.startswith(start):
            return suffix, mime
    if raw[:4] == b'RIFF' and raw[8:12] == b'WEBP':
        return '.webp', 'image/webp'
    return None


def mime_of(path):
    return {'.png': 'image/png', '.jpg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp'}.get(Path(path).suffix.lower(), '')


def decode_pictures(values):
    """The pasted pictures as (raw, suffix), checked. Raises ValueError with a message for the student."""
    if values in (None, []):
        return []
    if not isinstance(values, list):
        raise ValueError('Billederne kunne ikke læses.')
    if len(values) > MAX_PICTURES:
        raise ValueError(f'Sæt højst {MAX_PICTURES} billeder ind i én besked.')
    result = []
    for value in values:
        encoded = value.get('data') if isinstance(value, dict) else None
        if not isinstance(encoded, str) or len(encoded) > MAX_BYTES * 4 // 3 + 8:
            raise ValueError('Et billede må højst fylde 10 MB.')
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, TypeError):
            raise ValueError('Et af billederne kunne ikke læses.') from None
        kind = picture_kind(raw)
        if not raw or len(raw) > MAX_BYTES or kind is None:
            raise ValueError('Kun billeder (PNG, JPEG, GIF eller WebP) kan sættes ind i chatten.')
        result.append((raw, kind[0]))
    return result


def save_pictures(folder, pictures):
    """Each picture written once in the folder (the same screenshot pasted twice is one file). Returns their records."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    records = []
    for number, (raw, suffix) in enumerate(pictures, 1):
        path = folder / (hashlib.sha256(raw).hexdigest()[:24] + suffix)
        if not path.is_file():
            from lectio_core.foundation.storage import atomic_write
            atomic_write(path, lambda temporary, raw=raw: Path(temporary).write_bytes(raw))
        records.append(dict(name=f'Billede {number}', path=str(path)))
    return records
