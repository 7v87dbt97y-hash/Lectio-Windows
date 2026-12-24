"""A website's own logo for its link card, fetched once and kept on this Mac.

Only public https hosts are asked, only real raster images are kept, and the
page never loads anything from the site itself (the UI allows local images only).
"""
from __future__ import annotations

import hashlib
import http.client
import ipaddress
import json
import re
import socket
import threading
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from lectio_core.foundation.storage import atomic_bytes, atomic_json

_MIMES = ((b'\x89PNG\r\n\x1a\n', 'image/png'), (b'\xff\xd8\xff', 'image/jpeg'), (b'GIF87a', 'image/gif'),
          (b'GIF89a', 'image/gif'), (b'\x00\x00\x01\x00', 'image/x-icon'))
_AGENT = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15'


def icon_mime(raw):
    for magic, mime in _MIMES:
        if raw.startswith(magic):
            return mime
    if raw[:4] == b'RIFF' and raw[8:12] == b'WEBP':
        return 'image/webp'
    return ''


def public_host(url):
    """The host of a public https address, or '' (no local, numeric or odd hosts)."""
    try:
        parts = urlsplit(str(url))
    except ValueError:
        return ''
    host = (parts.hostname or '').lower().strip('.')
    if parts.scheme != 'https' or not host or '.' not in host or parts.username or parts.password:
        return ''
    try:
        ipaddress.ip_address(host)
        return ''
    except ValueError:
        pass
    if host.endswith(('.local', '.localhost', '.internal', '.lan')) or not re.fullmatch(r'[a-z0-9.-]+', host):
        return ''
    return host


class _IconLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag != 'link':
            return
        data = {k.lower(): (v or '') for k, v in attrs}
        rel = data.get('rel', '').lower()
        if 'icon' in rel and data.get('href'):
            size = max((int(n) for n in re.findall(r'(\d+)x\d+', data.get('sizes', ''))), default=0)
            # A touch icon is large and square; the plain icon is the fallback.
            self.links.append((('apple-touch-icon' in rel) * 1000 + size, data['href']))


def _global(infos):
    return bool(infos) and all(ipaddress.ip_address(info[4][0].split('%')[0]).is_global for info in infos)


def _public_addresses(host):
    """The name leads only to public addresses (not this Mac or the local network)."""
    try:
        infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    except OSError:
        return False
    return _global(infos)


class _PublicRedirects(urllib.request.HTTPRedirectHandler):
    """A redirect is followed only to another public https address: urlopen followed it first and checked after,
    so a site could send the request on to a service on this Mac or the local network."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = public_host(newurl)
        if not target or not _public_addresses(target):
            raise urllib.error.HTTPError(newurl, code, 'Videresendelse til en ikke-offentlig adresse', headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _NotPublic(OSError):
    """The name leads to this Mac or the local network."""


class _PinnedHTTPS(http.client.HTTPSConnection):
    """Connects to the address that was checked, not to the name: urllib looked the name up a second time to connect,
    so a name that answered public at the check and local right after (DNS rebinding) reached this Mac or the local
    network. The certificate and SNI are still checked for the name (self.host)."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = self._checked_connection

    def _checked_connection(self, address, *args, **kwargs):
        if self._tunnel_host:
            # Through the Mac's own proxy the proxy looks the name up and nothing can be pinned; the name is still checked.
            if not _public_addresses(self._tunnel_host):
                raise _NotPublic('Ikke en offentlig adresse')
            return socket.create_connection(address, *args, **kwargs)
        host, port = address
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)  # offline: raises, so nothing is remembered
        if not _global(infos):
            raise _NotPublic('Ikke en offentlig adresse')
        failure = None
        for info in infos:
            try:
                return socket.create_connection((info[4][0], port), *args, **kwargs)
            except OSError as exc:
                failure = exc
        raise failure


class _PinnedHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_PinnedHTTPS, req, context=self._context)


_OPENER = urllib.request.build_opener(_PinnedHTTPSHandler, _PublicRedirects)
MISSING_SECONDS = 7 * 86400


def _fetch(url, limit):
    """The body (b'' for an address that is not public). A name that cannot be looked up is no answer at all
    (offline): it raises, so the site is not remembered as one without an icon for a week."""
    if not public_host(url):
        return b''
    request = urllib.request.Request(url, headers={'User-Agent': _AGENT, 'Accept': 'text/html,image/*;q=0.9,*/*;q=0.5'})
    try:
        with _OPENER.open(request, timeout=6) as response:
            if not public_host(response.geturl()):
                return b''
            return response.read(limit + 1)
    except urllib.error.URLError as exc:
        # urllib hands a failed connection on as URLError; a name that is not public is an answer (no icon there).
        if isinstance(exc.reason, _NotPublic):
            return b''
        raise


class SiteIcons:
    def __init__(self, directory):
        self.root = Path(directory) / 'Webikoner'
        self.index_file = self.root / 'index.json'
        self.lock = threading.RLock()
        try:
            index = json.loads(self.index_file.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            index = {}
        # A damaged index (null, a list, an odd row) is a cache: what is not a host's row is fetched again.
        self.index = {host: row for host, row in index.items() if isinstance(host, str) and isinstance(row, dict)} if isinstance(index, dict) else {}

    def cached(self, host):
        with self.lock:
            row = self.index.get(host)
        if not row or not isinstance(row.get('file'), str) or not isinstance(row.get('mime'), str):
            return None
        path = self.root / row['file']
        return (row['mime'], path) if path.is_file() and path.parent == self.root else None

    def icon(self, url):
        """(mime, path) of the site's icon, fetching it once; None when the site has none we can use."""
        host = public_host(url)
        if not host:
            return None
        found = self.cached(host)
        with self.lock:
            row = self.index.get(host, {})
        # A site without a usable icon is asked again after a week (an older entry has no time: asked once more).
        checked = row.get('checked')
        if found or row.get('missing') and isinstance(checked, (int, float)) and time.time() - checked < MISSING_SECONDS:
            return found
        candidates = []
        answered = False
        try:
            page = _fetch('https://' + host + '/', 600_000).decode('utf-8', 'ignore')
            answered = True
            parser = _IconLinks()
            parser.feed(page[:400_000])
            candidates += [urljoin('https://' + host + '/', href) for _, href in sorted(parser.links, reverse=True)]
        except Exception:
            pass
        candidates.append('https://' + host + '/favicon.ico')
        for candidate in candidates[:5]:
            if not public_host(candidate):
                continue
            try:
                raw = _fetch(candidate, 400_000)
                answered = True
            except Exception:
                continue
            mime = icon_mime(raw)
            if not mime or len(raw) > 400_000:
                continue
            name = hashlib.sha256(host.encode()).hexdigest()[:24] + '.' + mime.split('/')[-1].replace('x-icon', 'ico')
            # In one step: two link cards for the same site fetch it at once, and the page's file server reads it
            # while it is written ("Filen blev ændret under læsningen").
            atomic_bytes(self.root / name, raw, durable=False)
            self._remember(host, dict(file=name, mime=mime))
            return mime, self.root / name
        # Offline nothing answered (no name could be looked up): nothing is kept, so the icon is fetched when the
        # connection is back.
        if answered:
            self._remember(host, dict(missing=True, checked=time.time()))
        return None

    def _remember(self, host, row):
        with self.lock:
            self.index[host] = row
            atomic_json(self.index_file, self.index, backup=False, durable=False)
