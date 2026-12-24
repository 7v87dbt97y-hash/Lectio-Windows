"""A book's own search, asked directly instead of through its page.

The page of a book ("Søg i denne iBog") loads some fifty files and then sends one small question to the publisher's
search. That question is sent here with the book's own access for the signed-in student, as the page itself does: 0.1-0.2 s
instead of 1-5 s, and none of the page's own notes in the student's account (latest searches, book last used).

The same settings hold the book's whole table of contents, so a chapter whose title names the words is found on this
computer. A book that gives no access here (not signed in at that publisher yet) is searched through its page as before:
the page signs the student in, and from then on the book answers directly.

The access lives in memory only and is never written or logged.
"""
import asyncio
import base64
import json
import re
import time
from urllib.parse import urlsplit

SETTINGS = 'api/?type=834'  # what the book's own pages read first: access, search page, table of contents
SEARCH = 'https://solr-proxy.eu-west-1.systime.dk/api/v2/books/%s/search'
SETTINGS_SECONDS, ANSWER_SECONDS = 8, 6
ACCESS_SECONDS = 3600     # without a time of its own
NO_ACCESS_SECONDS = 600   # a book without access is looked at again this soon
AT_ONCE = 8
_MARK = re.compile(r'</?mark>', re.I)


class NoDirectSearch(Exception):
    """The book does not answer here; its page is searched instead."""


def access_until(token, now):
    """When the access runs out, read from itself, with some minutes to spare."""
    try:
        part = token.split('.')[1]
        ends = float(json.loads(base64.urlsafe_b64decode(part + '=' * (-len(part) % 4)))['exp'])
        return ends - 300
    except (IndexError, KeyError, ValueError, TypeError):
        return now + ACCESS_SECONDS


def access(settings):
    """The student's access in a book's settings, '' when the book has not signed them in."""
    place = settings
    for key in ('site', 'environment', 'endpoints', 'common'):
        place = place.get(key) if isinstance(place, dict) else None  # an empty one is a list there
    return str((place or {}).get('service_jwt') or '') if isinstance(place, dict) else ''


def language(settings):
    """The language the book is written in, as its own page asks in: an English book asked in Danish finds other pages."""
    place = settings
    for key in ('site', 'metadata', 'localization', 'siteLanguage'):
        place = place.get(key) if isinstance(place, dict) else None
    code = str(place.get('twoLetterIsoCode') or '').lower() if isinstance(place, dict) else ''
    return code if re.fullmatch('[a-z]{2}', code) else 'da'


def contents(settings, root):
    """[(title, address)] of the book's pages, in its own order."""
    found, seen = [], set()

    def walk(rows):
        for row in rows if isinstance(rows, list) else []:
            if not isinstance(row, dict):
                continue
            title, link = ' '.join(str(row.get('title') or '').split()), str(row.get('link') or '')
            match = re.fullmatch(r'/?\?id=(\d+)', link) or (re.fullmatch(r'(\d+)', str(row.get('uid') or '')) if not link else None)
            if title and match and match[1] not in seen and not row.get('nav_hide'):
                seen.add(match[1])
                found.append((title, root + '?id=' + match[1]))
            for value in row.values():
                if isinstance(value, list):
                    walk(value)
    walk(settings.get('navigation') if isinstance(settings, dict) else None)
    return found[1:] if found else []  # the first is the book's front page


def above(hit, root):
    """The chapters a found page lies under, as its page shows them, without the front page and the book's own menu."""
    path = [row for row in hit.get('breadcrumb') or [] if isinstance(row, dict)][1:-2]  # nearest first: page, chapters, menu, front
    return [(' '.join(str(row.get('title') or '').split()), root + '?id=' + str(row.get('uid'))) for row in reversed(path)
            if row.get('title') and str(row.get('uid') or '').isdigit()]


def hit_rows(answer, root):
    """The answer as the links its page shows: the heading inside a page that was found, the
    chapters above it and the page itself."""
    host, rows = urlsplit(root).hostname, []
    for hit in (answer or {}).get('hits') or []:
        url, page = str(hit.get('url') or ''), ' '.join(str(hit.get('page_title') or '').split())
        if urlsplit(url).hostname != host or not page:
            continue
        inside = ' '.join(_MARK.sub('', str(hit.get('title') or '')).split())
        if inside and inside != page:
            rows.append(dict(title=inside, url=url))
        rows += [dict(title=title, url=address) for title, address in above(hit, root)]
        rows.append(dict(title=page, url=url.split('#', 1)[0]))
    return rows


def titled_rows(query, pages):
    words = str(query).casefold().split()
    return [dict(title=title, url=url) for title, url in pages if words and all(word in title.casefold() for word in words)]


class DirectSearch:
    def __init__(self, clock=time.time):
        self.clock, self.books, self.asking = clock, {}, {}
        self.slots = None

    def clear(self):
        """Signed out: another account's access is never used."""
        self.books.clear()

    def forget(self, root):
        self.books.pop(root, None)

    async def book(self, request, root):
        """{token, until, pages, language} of a book, read once for as long as its access lasts."""
        kept = self.books.get(root)
        if kept and kept['until'] > self.clock():
            return kept
        if root in self.asking:
            return await asyncio.shield(self.asking[root])
        future = self.asking[root] = asyncio.get_running_loop().create_future()
        future.add_done_callback(lambda done: done.cancelled() or done.exception())
        try:
            response = await request.get(root + SETTINGS, timeout=SETTINGS_SECONDS * 1000)
            if not response.ok:
                raise NoDirectSearch('bogen svarede ' + str(getattr(response, 'status', '')))
            settings = await response.json()
            token, now = access(settings), self.clock()
            found = dict(token=token, until=access_until(token, now) if token else now + NO_ACCESS_SECONDS, pages=contents(settings, root),
                         language=language(settings))
            self.books[root] = found
            future.set_result(found)
            return found
        except BaseException as exc:
            future.set_exception(exc if isinstance(exc, Exception) else NoDirectSearch('afbrudt'))
            raise
        finally:
            self.asking.pop(root, None)

    async def ask(self, request, root, query):
        """The book's rows for the words, or NoDirectSearch."""
        if not callable(getattr(request, 'post', None)):
            raise NoDirectSearch('ingen direkte adgang')
        if self.slots is None:
            self.slots = asyncio.Semaphore(AT_ONCE)
        async with self.slots:
            for again in (False, True):
                book = await self.book(request, root)
                if not book['token']:
                    raise NoDirectSearch('bogen er ikke logget ind endnu')
                body = dict(q=str(query), mode='hybrid', language=book['language'], types=['content', 'image'], page=1, size=10, correct='suggest',
                            rerank=True, snippets=dict(count=1, length=200, context=True))  # word for word the page's own question
                response = await request.post(SEARCH % urlsplit(root).hostname, data=json.dumps(body), timeout=ANSWER_SECONDS * 1000,
                                              headers={'authorization': 'Bearer ' + book['token'], 'content-type': 'application/json', 'referer': root})
                if response.ok:
                    return titled_rows(query, book['pages']) + hit_rows(await response.json(), root)
                self.forget(root)
                if again or response.status not in (401, 403):
                    raise NoDirectSearch('søgningen svarede ' + str(response.status))
