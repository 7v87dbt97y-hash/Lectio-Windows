"""What the side menu's Chat takes and gives besides text (11.12.2026: "alle de funktioner en normal chatbot har:
video, billeder, links"): pictures and files the student puts in a message, the links an answer gives, and YouTube
videos, in a message or found on the web.

Pictures are checked by lectio_core.media.pasted_pictures. Files are kept only when their first bytes are what their
name says (a PDF, an Office file, plain text), each in the conversation's own folder under a name made from its
content, so nothing the page sends can name a path. Links are https only. A video is a YouTube id of 11 characters,
shown in the app's own player frame (youtubeFrameUrl); an id the AI gives is shown only when YouTube knows it.
"""
import base64
import hashlib
import re
from pathlib import Path
from urllib.parse import urlsplit

MAX_FILES = 5
MAX_FILE_BYTES = 50_000_000  # 18.12.2026: a presentation of 25.7 MB (slides full of pictures) must be readable
MAX_MESSAGE_BYTES = 60_000_000  # all of one message's pictures and files; the page counts the same (GC_MAX_BYTES)
BODY_LIMIT = MAX_MESSAGE_BYTES * 4 // 3 + 2_000_000  # the request that carries them as base64, and the text beside
FILE_TEXT = 30_000  # one file's text sent to the AI
FILES_TEXT = 80_000  # all files' text in one turn, the newest first
CUT_NOTE = '\n[Appen har kun læst filen hertil. Resten er ikke læst: sig det, hvis svaret kan stå dér.]'  # to the AI, never as if the file ended
MAX_LINKS = 8
MAX_VIDEOS = 3
DOCUMENTS = {'.pdf': 'PDF', '.docx': 'Word', '.pptx': 'PowerPoint', '.xlsx': 'Excel', '.txt': 'Tekst', '.md': 'Tekst', '.csv': 'CSV'}
_OFFICE = {'.docx', '.pptx', '.xlsx'}
_PLAIN = {'.txt', '.md', '.csv'}
_URL = re.compile(r'https?://[^\s<>"\'\]\[)(]+', re.I)
_YOUTUBE_ID = re.compile(r'[A-Za-z0-9_-]{11}')


def file_name(value):
    """The name the page gives a file, kept only for showing: its last part, without control characters."""
    name = re.split(r'[\\/]', str(value or ''))[-1]
    name = ''.join(ch for ch in name if ch.isprintable()).strip()[:120]
    return name or 'Fil'


def decode_files(values):
    """The attached files as [(name, raw, suffix)], checked. Raises ValueError with a message for the student."""
    if values in (None, []):
        return []
    if not isinstance(values, list):
        raise ValueError('Filerne kunne ikke læses.')
    if len(values) > MAX_FILES:
        raise ValueError(f'Vedhæft højst {MAX_FILES} filer i én besked.')
    result = []
    for value in values:
        if not isinstance(value, dict):
            raise ValueError('Filerne kunne ikke læses.')
        name = file_name(value.get('name'))
        suffix = Path(name).suffix.lower()
        if suffix not in DOCUMENTS:
            raise ValueError(name + ' kan ikke læses af chatten. Vedhæft PDF, Word, PowerPoint, Excel eller tekst.')
        encoded = value.get('data')
        too_large = name + f' er for stor. En fil må højst fylde {MAX_FILE_BYTES // 1_000_000} MB.'
        if not isinstance(encoded, str) or len(encoded) > MAX_FILE_BYTES * 4 // 3 + 8:
            raise ValueError(too_large)
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, TypeError):
            raise ValueError(name + ' kunne ikke læses.') from None
        if len(raw) > MAX_FILE_BYTES:
            raise ValueError(too_large)
        if not raw:
            raise ValueError(name + ' er tom.')
        if suffix == '.pdf' and not raw.lstrip()[:5] == b'%PDF-':
            raise ValueError(name + ' er ikke en rigtig PDF.')
        if suffix in _OFFICE and not raw.startswith(b'PK\x03\x04'):
            raise ValueError(name + ' er ikke en rigtig ' + DOCUMENTS[suffix] + '-fil.')
        if suffix in _PLAIN and b'\x00' in raw[:4096]:
            raise ValueError(name + ' er ikke en tekstfil.')
        result.append((name, raw, suffix))
    if sum(len(raw) for _, raw, _ in result) > MAX_MESSAGE_BYTES:
        raise ValueError(f'Filerne i én besked må tilsammen højst fylde {MAX_MESSAGE_BYTES // 1_000_000} MB.')
    return result


def save_files(folder, files):
    """Each file written once in the folder, named by its content. Returns their records for the message."""
    from lectio_core.foundation.storage import atomic_write
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    records = []
    for name, raw, suffix in files:
        path = folder / (hashlib.sha256(raw).hexdigest()[:24] + suffix)
        if not path.is_file():
            atomic_write(path, lambda temporary, raw=raw: Path(temporary).write_bytes(raw))
        records.append(dict(name=name, file=path.name, kind=DOCUMENTS[suffix], size=len(raw)))
    return records


def stored_name(value, suffixes):
    """A file name the app made itself (24 hex characters and a known suffix), else ''."""
    value = str(value or '')
    match = re.fullmatch(r'[0-9a-f]{24}(\.[a-z]{2,4})', value)
    return value if match and match[1] in suffixes else ''


def https_url(value):
    """A link the page may show: https, a host, no login in it; else ''."""
    value = str(value or '').strip()
    if len(value) > 2000 or any(ch.isspace() for ch in value):
        return ''
    try:
        parts = urlsplit(value)
    except ValueError:
        return ''
    if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password or '.' not in parts.hostname:
        return ''
    return value


def urls_in(text):
    """The web addresses in a text, in order, once each (a trailing full stop or comma is not part of one)."""
    found = []
    for match in _URL.finditer(str(text or '')):
        url = match[0].rstrip('.,;:!?')
        if url not in found:
            found.append(url)
    return found


def clean_links(values, limit=MAX_LINKS):
    """The links an answer gives ({title, url}), https only, once each."""
    links, seen = [], set()
    for value in values if isinstance(values, list) else []:
        if not isinstance(value, dict):
            continue
        url = https_url(value.get('url'))
        if not url or url in seen:
            continue
        seen.add(url)
        title = ' '.join(str(value.get('title') or '').split())[:200] or (urlsplit(url).hostname or url)
        links.append({'title': title, 'url': url})
        if len(links) >= limit:
            break
    return links


def youtube_id(url):
    """The video id of a YouTube address (watch, youtu.be, shorts, embed, live), else ''."""
    try:
        parts = urlsplit(str(url or ''))
    except ValueError:
        return ''
    host = (parts.hostname or '').lower()
    if host.startswith('www.') or host.startswith('m.'):
        host = host.split('.', 1)[1]
    value = ''
    if host == 'youtu.be':
        value = parts.path.strip('/').split('/')[0]
    elif host in {'youtube.com', 'youtube-nocookie.com', 'music.youtube.com'}:
        if parts.path == '/watch':
            value = next((item[2:] for item in parts.query.split('&') if item.startswith('v=')), '')
        else:
            bits = parts.path.strip('/').split('/')
            if len(bits) >= 2 and bits[0] in {'shorts', 'embed', 'live', 'v'}:
                value = bits[1]
    return value if _YOUTUBE_ID.fullmatch(value) else ''


def videos_from(urls, known, limit=MAX_VIDEOS):
    """[{id, title, url}] for the YouTube addresses among urls that known(id) knows (its title, or None)."""
    videos, seen = [], set()
    for url in urls:
        ident = youtube_id(url)
        if not ident or ident in seen:
            continue
        seen.add(ident)
        title = known(ident) if known is not None else None
        if title is None:
            continue
        videos.append({'id': ident, 'title': str(title)[:200], 'url': 'https://www.youtube.com/watch?v=' + ident})
        if len(videos) >= limit:
            break
    return videos


def attachment_note(message):
    """What a message had along, for the conversation the AI reads: "[Vedhæftet: Billede 1, rapport.pdf]"."""
    names = [item.get('name', '') for item in message.get('pictures') or ()] + [item.get('name', '') for item in message.get('files') or ()]
    names = [name for name in names if name]
    return ('\n[Vedhæftet: ' + ', '.join(names) + ']') if names else ''
