"""Drafts for Elevfeedback, kept on this Mac only. Nothing in this module talks to Lectio."""
import base64
import binascii
import hashlib
import json
import re
import secrets
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from lectio_core.foundation.storage import atomic_json

MAX_HTML = 34_000_000
MAX_FILE = 25_000_000


def _module_key(url):
    query = {key.lower(): value for key, value in parse_qsl(urlsplit(str(url or '')).query)}
    ident = query.get('absid') or query.get('id') or ''
    if not re.fullmatch(r'\d+', ident):
        raise ValueError('Elevfeedback findes kun på et modul.')
    return ident


def _safe_name(name):
    clean = re.sub(r'[\x00-\x1f/\\:]+', ' ', str(name or '')).strip().lstrip('.')
    return clean[:160] or 'Fil'


class FeedbackDrafts:
    def __init__(self, directory):
        self.root = Path(directory)

    def _folder(self, url):
        return self.root / hashlib.sha256(_module_key(url).encode()).hexdigest()[:32]

    def load(self, url):
        path = self._folder(url) / 'kladde.json'
        try:
            value = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return dict(html='', updated='')
        return dict(html=str(value.get('html', '')), updated=str(value.get('updated', '')))

    def save(self, url, html, updated=''):
        if not isinstance(html, str):
            raise ValueError('Kladden kunne ikke læses.')
        if len(html) > MAX_HTML:
            raise ValueError('Kladden er for stor. Fjern en video eller et billede.')
        folder = self._folder(url)
        folder.mkdir(parents=True, exist_ok=True)
        atomic_json(folder / 'kladde.json', dict(html=html, updated=str(updated)[:40]))
        return dict(updated=str(updated)[:40])

    def attach(self, url, name, data):
        try:
            raw = base64.b64decode(str(data or ''), validate=True)
        except (binascii.Error, ValueError):
            raise ValueError('Filen kunne ikke læses.') from None
        if not raw or len(raw) > MAX_FILE:
            raise ValueError('Vælg en fil på højst 25 MB.')
        ident = secrets.token_hex(8)
        folder = self._folder(url) / 'filer' / ident
        folder.mkdir(parents=True, exist_ok=True)
        clean = _safe_name(name)
        (folder / clean).write_bytes(raw)
        return dict(id=ident, name=clean)

    def file_path(self, url, ident):
        if not re.fullmatch(r'[0-9a-f]{16}', str(ident or '')):
            raise ValueError('Filen findes ikke længere.')
        files = [path for path in (self._folder(url) / 'filer' / ident).glob('*') if path.is_file()]
        if not files:
            raise ValueError('Filen findes ikke længere.')
        return files[0]
