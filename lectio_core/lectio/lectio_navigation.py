"""Normalize the authenticated mobile menu without hard-coding a school's pages."""
from __future__ import annotations

import hashlib
import re
from urllib.parse import parse_qsl, unquote, urljoin, urlsplit, urlunsplit


def safe_navigation_url(value, school):
    """Return a canonical same-school Lectio URL, or None for unsafe navigation.

    Authentication callbacks, credentials and other schools must never reach
    the menu or native-page bridge. Menu reads do not perform login/logout.
    """
    school = str(school)
    if not re.fullmatch(r'[1-9][0-9]{0,8}', school):
        raise ValueError('Vælg en gyldig skole.')
    if not isinstance(value, str) or not value or len(value) > 8192:
        return None
    if value != value.strip() or re.search(r'[\x00-\x20\\]', value):
        return None
    try:
        parsed = urlsplit(urljoin(f'https://www.lectio.dk/lectio/{school}/', value))
        if (parsed.scheme != 'https' or parsed.hostname not in {'www.lectio.dk', 'lectio.dk'}
                or parsed.username is not None or parsed.password is not None
                or parsed.port not in (None, 443)):
            return None
        path = unquote(parsed.path)
        if (not path.startswith(f'/lectio/{school}/') or '\\' in path or '%' in path
                or any(part in {'.', '..'} for part in path.split('/'))
                or re.search(r'[\x00-\x20]', path)):
            return None
        if re.search(r'(?:login|logout|autologin|completeLogin)', path, re.I):
            return None
        query = parse_qsl(parsed.query, keep_blank_values=True, max_num_fields=100)
        if any(re.search(r'(?:session|autologin|password|credential|token)', key, re.I)
               for key, _ in query):
            return None
        return urlunsplit(('https', 'www.lectio.dk', parsed.path, parsed.query, parsed.fragment))
    except (ValueError, TypeError):
        return None


def normalize_navigation(data, school):
    """Expose server-provided Tabs and MoreItems, preserving their order.

    TidsregTimer is a native action, so retain it with an empty URL rather
    than inventing an address. Separators and missing/unsafe links are omitted.
    """
    if not isinstance(data, dict):
        raise ValueError('Lectio returnerede en ugyldig menu.')
    items, seen = [], set()
    for key, group in (('Tabs', 'tabs'), ('MoreItems', 'more')):
        records = data.get(key, [])
        if not isinstance(records, list):
            raise ValueError('Lectio returnerede en ugyldig menu.')
        for record in records:
            if not isinstance(record, dict):
                continue
            title = record.get('Title')
            if not isinstance(title, str):
                continue
            title = ' '.join(title.split())[:200]
            if not title:
                continue
            kind = record.get('Kind', 'OpenUrl')
            if not isinstance(kind, str):
                continue
            if kind in {'SignOut', 'Login', 'Logout'}:
                continue
            url = safe_navigation_url(record.get('Url'), school)
            if kind == 'TidsregTimer':
                url = url or ''
            elif not url:
                continue
            else:
                kind = 'OpenUrl'
            identity = (kind, url, title)
            if identity in seen:
                continue
            seen.add(identity)
            ident = hashlib.sha256('\n'.join(identity).encode()).hexdigest()[:20]
            items.append(dict(id=ident, title=title, url=url, group=group, kind=kind,
                              notification_dot=record.get('ShowNotificationDot') is True))
    return items
