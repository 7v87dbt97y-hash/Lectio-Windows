"""The quizzes a book page holds ("Interaktiv opgave 27.1 … Start quiz"), kept so they can be done in the app.

A saved page names its quizzes in its text (quiz_names). Their questions live in the publisher's quiz service and are read
with the student's own login the way a student opens them (book_page_data.quiz_payloads); nothing is ever handed in there.
They hold the answer key, so they are kept in files of their own (iBog/quizzer) and never in the saved page, which Chat,
search and the AI read.
"""
import asyncio
import hashlib
import re
from pathlib import Path
from urllib.parse import urlsplit

from lectio_core.books.book_page_data import QUIZ_HOST, quiz_payloads, section_data
from lectio_core.foundation.storage import atomic_bytes, atomic_json, load_json

VERSION = 1
MAX_PICTURES, MAX_PICTURE = 40, 4_000_000
_START = re.compile(r'(?i)^(?:start|fortsæt|genoptag) quiz$')
_NAMED = re.compile(r'(?i)^(?:interakti\w+|opgave|øvelse|quiz|exercise|ejercicio|test)\b.*[^.]$')
_PICTURES = {'image/png': '.png', 'image/jpeg': '.jpg', 'image/webp': '.webp', 'image/gif': '.gif'}
_DONE = ('chosenAnswer', 'answerChecked', 'scores')  # what the student has answered in the book


def clean_name(name):
    """"Opgave 3.4.2.3 (Interaktiv)", "Interaktiv opgave 27.1" → without the word: here it is done in the app."""
    name = re.sub(r'(?i)\s*\(interaktiv\)$|^interaktive?\s+(?=opgave|øvelse)', '', ' '.join(str(name or '').split())).strip()[:110]
    return name[:1].upper()+name[1:]


def quiz_names(text, title=''):
    """The name of each quiz on a saved page, in the page's order: the line above its "Start quiz"."""
    lines, names = [line.strip() for line in str(text or '').splitlines() if line.strip()], []
    for index, line in enumerate(lines):
        if not _START.match(line):
            continue
        name = lines[index-1] if index and not _START.match(lines[index-1]) else 'Quiz'
        # "Øvelse 2", "Lyt til sangen igen og markér …", "Start quiz": the instruction is not the name.
        if index and (name.endswith('.') or len(name) > 60):
            above = lines[max(0, index-6):index-1][::-1]
            above = above[:next((at for at, row in enumerate(above) if _START.match(row)), len(above))]
            name = next((row for row in above if len(row) <= 90 and _NAMED.match(row)), name)
        name = clean_name(name)
        if re.fullmatch(r'(?i)(?:opgave|øvelse|quiz)\s*[\dA-Z]{0,2}', name) and title:
            name += ': '+title
        names.append(name)
    return [name if names.index(name) == index else f'{name} ({names[:index+1].count(name)})' for index, name in enumerate(names)]


def _without_answers(value):
    if isinstance(value, dict):
        return {key: _without_answers(row) for key, row in value.items() if not str(key).startswith(_DONE)}
    return [_without_answers(row) for row in value] if isinstance(value, list) else value


def _pictures(value):
    """Every picture named in a quiz, by the address the service gives it."""
    if isinstance(value, dict):
        if value.get('identifier') and re.fullmatch(r'(?i)png|jpe?g|webp|gif', str(value.get('extension') or '').lstrip('.')):
            yield str(value['identifier'])
        for row in value.values():
            yield from _pictures(row)
    elif isinstance(value, list):
        for row in value:
            yield from _pictures(row)


def picture_address(identifier):
    """The https address of a quiz picture; '' when it does not lie with the publisher."""
    from lectio_core.books.online_book_view import image_url_allowed
    url = 'https://'+QUIZ_HOST+identifier if identifier.startswith('/') and not identifier.startswith('//') else identifier
    host = (urlsplit(url).hostname or '').lower()
    return url if image_url_allowed(url) or url.startswith('https://') and (host == 'iquiz.dk' or host.endswith('.iquiz.dk')) and '@' not in url.split('/')[2] else ''


class _QuizPictures:
    """The reading browser's request, held to the publisher's addresses at every redirect."""
    def __init__(self, request):
        self.request = request

    async def get(self, url, **options):
        if not picture_address(url):
            raise ValueError('Billedet ligger uden for bogens adresser.')
        return await self.request.get(url, **options)


class BookQuizzes:
    def __init__(self, root):
        self.root = Path(root)

    def _file(self, url):
        return self.root/(hashlib.sha256(str(url).encode()).hexdigest()+'.json')

    def get(self, url):
        """[{title, quiz}] of a page in its order (quiz None: it could not be read), or None when it has not been fetched."""
        kept = load_json(self._file(url), {})
        return kept['quizzes'] if isinstance(kept, dict) and kept.get('version') == VERSION and kept.get('url') == url and isinstance(kept.get('quizzes'), list) else None

    def picture(self, identifier):
        """(mime, file) of a fetched picture, else None."""
        name = hashlib.sha256(str(identifier).encode()).hexdigest()
        for mime, extension in _PICTURES.items():
            if (self.root/(name+extension)).is_file():
                return mime, self.root/(name+extension)
        return None

    async def fetch(self, context, url):
        """Read the page's quizzes with the book browser's login and keep them."""
        address, _, fragment = url.partition('#')
        page = await context.new_page()
        try:
            await page.goto(address, wait_until='domcontentloaded', timeout=30000)
            await page.get_by_role('button', name=re.compile(r'Min profil', re.I)).first.wait_for(state='visible', timeout=15000)
            rows = (await section_data(page, fragment))['quizzes']
            found = await quiz_payloads(page, rows, 20)
        finally:
            await page.close()
        if not found:
            raise ValueError('Quizzen kunne ikke hentes fra bogen.')
        quizzes = [dict(title=title, quiz=_without_answers(found.get(number))) for title, number in rows]
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        wanted = [name for name in dict.fromkeys(_pictures(quizzes)) if picture_address(name) and not self.picture(name)][:MAX_PICTURES]
        slots = asyncio.Semaphore(4)

        async def one(name):
            from lectio_core.lectio.reading_policy import guarded_get
            async with slots:
                response = await guarded_get(_QuizPictures(context.request), picture_address(name), timeout=6000, max_redirects=3)
                try:
                    mime = response.headers.get('content-type', '').split(';')[0]
                    raw = await response.body() if response.ok and mime in _PICTURES else b''
                    if raw and len(raw) <= MAX_PICTURE:
                        atomic_bytes(self.root/(hashlib.sha256(name.encode()).hexdigest()+_PICTURES[mime]), raw, durable=False)
                finally:
                    await response.dispose()
        try:
            await asyncio.wait_for(asyncio.gather(*(one(name) for name in wanted), return_exceptions=True), timeout=15)
        except asyncio.TimeoutError:
            pass  # A question whose picture did not come is left out.
        atomic_json(self._file(url), dict(version=VERSION, url=url, quizzes=quizzes), backup=False)
        return quizzes
