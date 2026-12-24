"""Where the app's own reading browser may go: public internet addresses, and Lectio except its log-out and
automatic-login pages.

The reading browser carries the student's Lectio and material sessions and opens addresses that teachers,
publishers, documents and AI answers choose, by itself during the automatic refresh. It must therefore never send a
request to this Mac or the local network (the app's own server, a router, a printer), and never open Lectio's
log-out or automatic-login pages, which act on the student's session. A redirect is checked like the first address.
"""
from __future__ import annotations

import asyncio
import html
import inspect
import ipaddress
import re
import socket
import time
from urllib.parse import unquote, urljoin, urlsplit

REFUSED = 'Adressen peger på denne Mac, det lokale netværk eller Lectios log ud-side, så appen åbner den ikke.'
LOCAL_SUFFIXES = ('.localhost', '.local', '.internal', '.lan', '.home.arpa')
_AUTH_PATH = re.compile(r'(?:logout|autologin|completelogin)', re.I)
_LOOKUPS: dict[str, tuple[bool, float]] = {}
_LOOKUP_SECONDS = 60


def lectio_auth_action(url) -> bool:
    """A Lectio page that logs the student out or in (logout.aspx, AutoLogin, GetCompleteLogin): never opened by itself."""
    try:
        parts = urlsplit(str(url))
    except ValueError:
        return False
    host = (parts.hostname or '').lower().rstrip('.')
    if host != 'lectio.dk' and not host.endswith('.lectio.dk'):
        return False
    return bool(_AUTH_PATH.search(unquote(parts.path)))


def _literal(host):
    """The address a numeric host names, also the short forms a browser accepts (127.1, 2130706433, 0x7f.0.0.1)."""
    try:
        return ipaddress.ip_address(host)
    except ValueError:
        pass
    if re.fullmatch(r'[0-9a-fx.]+', host):
        try:
            return ipaddress.ip_address(socket.inet_aton(host))
        except OSError:
            pass
    return None


def _global(address) -> bool:
    mapped = getattr(address, 'ipv4_mapped', None)
    return (mapped or address).is_global


def _resolves_public(host) -> bool:
    now = time.monotonic()
    known = _LOOKUPS.get(host)
    if known and now - known[1] < _LOOKUP_SECONDS:
        return known[0]
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except OSError:
        # Offline or an unknown name: the browser cannot reach it either, and shows its own error.
        public = True
    else:
        public = bool(infos) and all(_global(ipaddress.ip_address(info[4][0].split('%')[0])) for info in infos)
    _LOOKUPS[host] = (public, now)
    return public


def refused(url, *, resolve=True) -> str:
    """Why the reading browser may not request url, or '' when it may. resolve=False checks the address alone."""
    try:
        parts = urlsplit(str(url))
        host = (parts.hostname or '').lower().rstrip('.')
    except ValueError:
        return REFUSED
    scheme = parts.scheme.lower()
    if scheme in ('data', 'blob', 'about'):
        return ''
    if scheme not in ('http', 'https', 'ws', 'wss') or not host:
        return REFUSED
    if lectio_auth_action(url):
        return REFUSED
    literal = _literal(host)
    if literal is not None:
        return '' if _global(literal) else REFUSED
    if host == 'localhost' or host.endswith(LOCAL_SUFFIXES) or '.' not in host:
        return REFUSED
    if resolve and not _resolves_public(host):
        return REFUSED
    return ''


async def refused_async(url) -> str:
    return await asyncio.to_thread(refused, url)


async def guarded_get(request, url, *, max_redirects=5, **options):
    """request.get, but every address is checked before it is requested: redirects are followed one hop at a time."""
    for _ in range(max_redirects + 1):
        reason = await refused_async(url)
        if reason:
            raise ValueError(reason)
        response = await request.get(url, max_redirects=0, **options)
        status = getattr(response, 'status', 200)
        headers = getattr(response, 'headers', None)
        redirect = isinstance(status, int) and 300 <= status < 400 and status != 304 and isinstance(headers, dict)
        location = headers.get('location', '') if redirect else ''
        if not location:
            return response
        dispose = getattr(response, 'dispose', None)
        if dispose is not None:
            await dispose()
        url = urljoin(url, location)
    raise ValueError('Adressen sender videre for mange gange.')


_HOPS = 10


def _navigation(request) -> bool:
    try:
        return bool(request.is_navigation_request())
    except Exception:
        return False


def _whole_page(request) -> bool:
    try:
        return request.frame.parent_frame is None
    except Exception:
        return False


async def _navigate(route, state):
    """A page or frame navigation, fetched by the guard itself without following a redirect. Playwright never shows
    a redirect hop to the route (the browser follows it by itself), so a link that redirected to Lectio's log-out page
    or to this Mac was opened. The next address is checked first; the browser cannot be handed a redirect (WebKit
    refuses one), so it gets a page that moves on at once, and that next hop is a navigation of its own."""
    request = route.request
    ours = _whole_page(request) and state.get('expect')
    if _whole_page(request):
        state['expect'] = False
    try:
        response = await route.fetch(max_redirects=0)
    except Exception:
        await route.abort('failed')
        return
    status = getattr(response, 'status', 200)
    headers = getattr(response, 'headers', None) or {}
    location = headers.get('location', '') if isinstance(status, int) and 300 <= status < 400 and status != 304 else ''
    if not location:
        await route.fulfill(response=response)
        return
    target = urljoin(request.url, location)
    if await refused_async(target):
        await route.abort('blockedbyclient')
        return
    if ours:
        # The app's own goto follows the hop itself and gets the last page's answer (see goto).
        state['next'] = target
        body = '<!doctype html><meta charset="utf-8"><title></title>'
    else:
        body = ('<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url='
                + html.escape(target, quote=True) + '"><title></title>')
    await route.fulfill(status=200, headers={'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store'}, body=body)


async def guard_page(page):
    """Every request the page makes itself (frames, scripts, pictures, script navigations) is checked first, and a
    navigation's redirects one hop at a time (_navigate)."""
    state = {'expect': False, 'next': ''}
    async def check(route):
        address = route.request.url
        if address.startswith(('http://', 'https://')):
            if await refused_async(address):
                await route.abort('blockedbyclient')
                return
            if _navigation(route.request):
                await _navigate(route, state)
                return
        await route.fallback()
    try:
        page._lectio_reading_guard = state
    except Exception:
        pass
    installed = page.route('**/*', check)
    if inspect.isawaitable(installed):
        await installed


async def goto(page, url, **options):
    """page.goto in a guarded page: each redirect hop is checked by the guard and followed here, and the answer is the
    last page's, as page.goto would give after following the redirects itself."""
    state = getattr(page, '_lectio_reading_guard', None)
    if not isinstance(state, dict):
        return await page.goto(url, **options)
    for _ in range(_HOPS):
        state.update(expect=True, next='')
        response = await page.goto(url, **options)
        target = state.get('next')
        state.update(expect=False, next='')
        if not target:
            return response
        url = target
    raise ValueError('Adressen sender videre for mange gange.')


async def check_page(page):
    """The address a page ended on after redirects: its content is never read from a refused address."""
    address = getattr(page, 'url', '')
    reason = await refused_async(address) if isinstance(address, str) and address else ''
    if reason:
        raise ValueError(reason)
