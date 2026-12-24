"""A teacher's ZIP attachment ("SO5-dokumenter.zip") is read as the documents it holds.

Each supported file inside is read with the ordinary material reader and kept under its own
heading, so assignments and texts in the archive are found by content like any attachment.
"""
from io import BytesIO
from pathlib import PurePosixPath
from zipfile import BadZipFile, ZipFile

READABLE = {'.docx', '.pptx', '.pdf', '.txt', '.ppt', '.doc', '.xls', '.xlsx', '.png', '.jpg', '.jpeg', '.webp', '.gif', '.tif', '.tiff'}
MEMBER_LIMIT = 25
MEMBER_SIZE = 50_000_000
TOTAL_SIZE = 150_000_000
CHUNK = 1 << 20


def archive_members(data):
    """(name, bytes) for every readable document in the archive, in archive order."""
    try:
        archive = ZipFile(BytesIO(data))
    except BadZipFile:
        raise ValueError('ZIP-filen kan ikke åbnes.') from None
    with archive:
        infos = [info for info in archive.infolist() if not info.is_dir()]
        if any(info.flag_bits & 1 for info in infos):
            raise ValueError('ZIP-filen er krypteret og kan ikke læses.')
        chosen = []
        for info in infos:
            path = PurePosixPath(info.filename.replace('\\', '/'))
            if path.is_absolute() or '..' in path.parts or any(part.startswith(('.', '__MACOSX')) for part in path.parts):
                continue
            if path.suffix.lower() in READABLE:
                chosen.append((info, path))
        if not chosen:
            raise ValueError('ZIP-filen indeholder ingen dokumenter, appen kan læse.')
        if len(chosen) > MEMBER_LIMIT or sum(info.file_size for info, _ in chosen) > TOTAL_SIZE or any(info.file_size > MEMBER_SIZE for info, _ in chosen):
            raise ValueError('ZIP-filen indeholder for mange eller for store filer. Del den op.')
        # zipfile returns at most the header's size, but archive.read() inflates a member in one call first, so a
        # header that understates it cost gigabytes of memory. Read in pieces, each inflated only that far.
        members = []
        for info, path in chosen:
            pieces = []
            try:
                with archive.open(info) as member:
                    while piece := member.read(CHUNK):
                        pieces.append(piece)
            except Exception:  # a bad CRC, broken deflate/bzip2/LZMA data or an unknown method: never English text
                raise ValueError('ZIP-filen er beskadiget eller pakket på en måde, appen ikke kan læse.') from None
            members.append((str(path), b''.join(pieces)))
        return members


def read_archive_material(data, read_file):
    """Merge read_file(bytes, extension) results for each document; unreadable members are named."""
    texts, images, notices, references, failed = [], [], [], [], []
    for name, content in archive_members(data):
        try:
            parsed = read_file(content, PurePosixPath(name).suffix.lower())
        except Exception as exc:
            failed.append(f'{name}: {str(exc).splitlines()[0] if str(exc) else "kan ikke læses"}')
            continue
        texts.append(f'=== {name} ===\n{parsed.get("text", "").strip()}')
        images.extend(dict(image, title=f'{name} · {image.get("title") or "Side"}') for image in parsed.get('images', []))
        if parsed.get('notice') and parsed['notice'] not in notices:
            notices.append(parsed['notice'])
        references.extend(parsed.get('embedded_references', []))
    if not texts:
        raise ValueError('Ingen af filerne i ZIP-filen kunne læses: ' + '; '.join(failed))
    if failed:
        notices.append('Ikke læst fra ZIP-filen: ' + '; '.join(failed))
    return dict(text='\n\n'.join(texts), images=images, notice=' '.join(notices), source_file='', embedded_references=references)
