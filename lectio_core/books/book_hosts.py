"""Publisher aliases for the same licensed iBook platform.

The one table of publisher hosts. assets/ui/app.js keeps a copy in BOOK_HOST,
which tests/test_book_hosts.py checks against this file.
"""
from urllib.parse import urlparse

SYSTIME='systime.dk'
# Books live at <book>.ibog.<publisher>.
IBOG_PUBLISHERS=('forlagetplenum.dk','forlagetcolumbus.dk','dansklf.dk','organdonor.dk')
# Login and front pages of the platform: online, but never a book of their own.
PORTAL_HOSTS=frozenset({'ibog.dk','www.ibog.dk','systime.dk','www.systime.dk'})
# Columbus books moved to Plenum.
RENAMED_PUBLISHERS={'forlagetcolumbus.dk':'forlagetplenum.dk'}


def _host(url):
    try:return (urlparse(str(url or '')).hostname or '').lower()
    except ValueError:return ''


def is_book_host(host):
    host=str(host or '').lower()
    return (host==SYSTIME or host.endswith('.'+SYSTIME) or host in PORTAL_HOSTS
            or any(host.endswith('.ibog.'+publisher) for publisher in IBOG_PUBLISHERS))


def is_book_url(url):
    """A book's address: https on a book host. Plain http, or any other scheme with a book host, is not the book."""
    try:parts=urlparse(str(url or ''))
    except ValueError:return False
    return parts.scheme=='https' and is_book_host((parts.hostname or '').lower())


def is_portal_url(url):
    return _host(url) in PORTAL_HOSTS


def canonical_book_host(host):
    """The current host of a book whose publisher was renamed.

    Plenum spells æ/ø/å as ae/oe/aa, so a Columbus punycode label is decoded:
    xn--denlillehjlpertilhistorie-cgc (hjælper) is denlillehjaelpertilhistorie.
    """
    host=str(host or '').lower()
    for old,new in RENAMED_PUBLISHERS.items():
        if not host.endswith('.ibog.'+old):continue
        label,rest=host.split('.',1)
        if label.startswith('xn--'):
            try:label=label[4:].encode('ascii').decode('punycode')
            except (UnicodeError,ValueError):pass
        label=label.replace('æ','ae').replace('ø','oe').replace('å','aa')
        return label+'.'+rest.removesuffix('ibog.'+old)+'ibog.'+new
    return host
