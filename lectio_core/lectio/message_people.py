"""Profile photos for the people in Beskeder.

Read only: Lectio's own contact lists turn a sender name into a person id, and
the person's contact card links the photo. Nothing here can write to Lectio.
Photos and "no photo" answers are cached on disk for a week.
"""
from __future__ import annotations

import asyncio
import base64
import os
import json
import re
import time
from pathlib import Path
from urllib.parse import urljoin

from lectio_core.foundation.storage import atomic_bytes, atomic_json

PERSON_ID = re.compile(r'[STU]\d{4,15}')
PHOTO_TTL = 7 * 86400
MISSING_TTL = 86400
DIRECTORY_TTL = 7 * 86400
MAX_PHOTO_BYTES = 600_000
MAX_PEOPLE = 60
PARALLEL = 4
# Bump when the face crop changes, so cached photos are cut again.
FACE_VERSION = 1
LARGE_VERSION = 1
FACE_CROP = Path(__file__).resolve().parents[2] / 'assets' / 'face-crop'


def person_key(name):
    """'Mille Bert (3C 12)' from the contact list and 'Mille Bert (3C)' in the message list are one person."""
    text = ' '.join(str(name or '').split())
    match = re.fullmatch(r'(.*?)\s*\(([^()]*)\)', text)
    if not match:
        return text.casefold()
    inner = match[2].split()
    if len(inner) > 1 and inner[-1].isdigit():
        inner = inner[:-1]
    return f"{match[1]} ({' '.join(inner)})".casefold()


def directory_from_rows(rows):
    """Lectio's DropDown rows are [name, id, ...]. Names that two people share are left out."""
    found, shared = {}, set()
    for row in rows or []:
        if not isinstance(row, list) or len(row) < 2:
            continue
        name, ident = str(row[0]), str(row[1])
        if name.startswith('<') or not PERSON_ID.fullmatch(ident):
            continue
        key = person_key(name)
        if key in found and found[key] != ident:
            shared.add(key)
        found[key] = ident
    for key in shared:
        found.pop(key, None)
    return found


def directory_names(rows):
    """{id: 'Name (3I 12)'} as Lectio writes the name, for the Elever/Lærere list."""
    return {str(row[1]): ' '.join(str(row[0]).split()) for row in rows or []
            if isinstance(row, list) and len(row) > 1 and not str(row[0]).startswith('<') and PERSON_ID.fullmatch(str(row[1]))}


def card_photo(html, base):
    """The photo on a contact card; Lectio's grey placeholder counts as no photo."""
    match = re.search(r'''src=["']([^"']*GetImage\.aspx\?[^"']*pictureid=\d+[^"']*)["']''', str(html or ''))
    if not match:
        return ''
    url = urljoin(base, match[1].replace('&amp;', '&'))
    return url if 'fullsize=' in url else url + '&fullsize=1'


def directory_urls(html):
    return [url for name, url in re.findall(r"Autocomplete.registerDataSetUrl\('([^']+)',\s*'([^']+)'\)", str(html or ''))
            if name.startswith(('bcteacher_', 'bcstudent_'))]


class MessagePeople:
    def __init__(self, folder, base, safe_url, face_crop=FACE_CROP):
        self.folder = Path(folder)
        self.face_crop = Path(face_crop)
        self.base = base
        self.safe_url = safe_url
        # Held by the app around a whole request (Elever/Lærere, the photos): one loads the contact list at a time.
        self.lock = asyncio.Lock()
        self.index_file = self.folder / 'index.json'
        self.directory_file = self.folder / 'directory.json'
        self.index = self._load(self.index_file)
        self.directory = self._load(self.directory_file)

    @staticmethod
    def _load(path):
        try:
            data = json.loads(Path(path).read_text())
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save(self, path, data):
        atomic_json(path, data, backup=False, durable=False)  # a cache: no ".bak", a temporary file of its own

    def directory_fresh(self, now=None):
        return bool(self.directory.get('people')) and (now or time.time()) - float(self.directory.get('updated', 0)) < DIRECTORY_TTL

    def remember_urls(self, html):
        """Any compose page carries the contact-list addresses; keep them for later."""
        urls = [url for url in (self.safe_url(urljoin(self.base, u)) for u in directory_urls(html)) if url]
        if urls:
            self.directory['urls'] = urls

    async def load_directory(self, request, compose_html):
        """compose_html is an async function returning a compose page, used only when no address is known."""
        if not self.directory.get('urls'):
            self.remember_urls(await compose_html())
        people, names = {}, {}
        for url in self.directory.get('urls', []):
            response = await request.get(url + '&reduced=0', timeout=25000)
            try:
                if not response.ok:
                    raise ValueError('Lectios kontaktliste kunne ikke hentes.')
                rows = (await response.json()).get('items', [])
                people.update(directory_from_rows(rows))
                names.update(directory_names(rows))
            finally:
                await response.dispose()
        if people:
            self.directory.update(people=people, names=names, updated=time.time())
            self._save(self.directory_file, self.directory)

    def resolve(self, people):
        """[{name, id}] -> {name: id}; an id from the thread itself wins over the contact list."""
        names = self.directory.get('people', {})
        result = {}
        for person in people[:MAX_PEOPLE]:
            name = ' '.join(str(person.get('name', '')).split())
            ident = str(person.get('id', ''))
            if not PERSON_ID.fullmatch(ident):
                ident = names.get(person_key(name), '')
            if name and ident:
                result[name] = ident
        return result

    def cached(self, ident, now=None):
        entry = self.index.get(ident)
        if not isinstance(entry, dict):
            return None
        age = (now or time.time()) - float(entry.get('checked', 0))
        if entry.get('file'):
            path = self.folder / entry['file']
            if age < PHOTO_TTL and path.is_file():
                return path
            return None
        return False if age < MISSING_TTL else None

    def stored(self, ident):
        """The photo file on disk, also one older than a week: it is shown while it is fetched again."""
        entry = self.index.get(ident)
        path = self.folder / entry['file'] if isinstance(entry, dict) and entry.get('file') else None
        return path if path and path.is_file() else None

    def missing(self, people):
        """Names known to have no photo: Lectio's card shows none, or no contact list knows the name.
        The page stops asking for them; anyone else it could not get is asked again later."""
        resolved, known = self.resolve(people), self.directory_fresh()
        return [name for name in self._names(people)
                if (self.cached(resolved[name]) is False if name in resolved else known)]

    @staticmethod
    def _names(people):
        return list(dict.fromkeys(name for name in (' '.join(str(person.get('name', '')).split()) for person in people[:MAX_PEOPLE]) if name))

    async def from_disk(self, people):
        """What is answered without Lectio or the browser: photos already fetched and "no photo" answers.
        ({name: photo}, [names with no photo], [{name, id} still to fetch]). A photo older than a week
        is shown and also fetched again. A refresh, a slow page or a lost connection cannot hold these back."""
        resolved, missing = self.resolve(people), self.missing(people)
        photos, pending, gate = {}, [], asyncio.Semaphore(PARALLEL)

        async def one(name, ident):
            hit = self.cached(ident)
            path = hit or self.stored(ident)
            if path:
                async with gate:
                    photos[name] = await self._data_url(ident, path)
            if not hit:
                pending.append({'name': name, 'id': ident})

        await asyncio.gather(*(one(name, ident) for name, ident in resolved.items() if name not in missing))
        pending += [{'name': name, 'id': ''} for name in self._names(people) if name not in resolved and name not in missing]
        order = {name: place for place, name in enumerate(self._names(people))}
        return photos, missing, sorted(pending, key=lambda person: order.get(person['name'], 0))

    async def _data_url(self, ident, path):
        path = await self.facing(ident, path)
        kind = 'image/png' if path.suffix == '.png' else 'image/jpeg'
        return f'data:{kind};base64,' + base64.b64encode(path.read_bytes()).decode()

    async def photo(self, request, ident):
        """Path to the person's photo, or None when Lectio has none. Only a contact card that loaded
        and shows no photo is remembered as "no photo"; a failed or refused request is asked again."""
        hit = self.cached(ident)
        if hit is not None:
            return hit or None
        # One download per person at a time: the message list and the hover view asked for the same photo at once.
        async with self._person_lock('photo', ident):
            hit = self.cached(ident)
            if hit is not None:
                return hit or None
            return await self._download(request, ident)

    async def _download(self, request, ident):
        file = ''
        try:
            card = await request.get(self.base + 'contextcard/contextcard.aspx?lectiocontextcard=' + ident, timeout=15000)
            try:
                if not card.ok:
                    return None
                html = await card.text()
            finally:
                await card.dispose()
            if not any(mark in html.casefold() for mark in ('getimage.aspx', 'defaultfoto', 'imagectrl')):
                return None  # A login or error page, not a contact card.
            url = self.safe_url(card_photo(html, self.base))
            if url:
                image = await request.get(url, timeout=15000)
                try:
                    body = await image.body() if image.ok else b''
                    kind = image.headers.get('content-type', '')
                finally:
                    await image.dispose()
                if not kind.startswith('image/') or not 0 < len(body) <= MAX_PHOTO_BYTES:
                    return None
                file = ident + ('.png' if 'png' in kind else '.jpg')
                # In one step: the face crop and the hover view read this file, never half of it.
                atomic_bytes(self.folder / file, body, durable=False)
        except Exception:
            return None
        self.index[ident] = {'file': file, 'checked': time.time()}  # A new download is cut again.
        self._save(self.index_file, self.index)
        return self.folder / file if file else None

    async def facing(self, ident, path):
        """The photo cut square around the face and levelled; the original when no face is found."""
        entry = self.index.get(ident)
        if not isinstance(entry, dict):
            return path
        if entry.get('face_version') == FACE_VERSION and entry.get('face_source') == path.name:
            face = self.folder / entry.get('face', '')
            return face if entry.get('face') and face.is_file() else path
        face = path.with_name(path.stem + '.face.jpg')
        if not os.access(self.face_crop, os.X_OK):
            return path  # Not built here; try again next time instead of remembering "no face".
        async with self._person_lock('face', ident):
            # The person's record as it is now: a new download meanwhile replaced it (and is to be cut again).
            entry = self.index.get(ident)
            if not isinstance(entry, dict):
                return path
            if entry.get('face_version') == FACE_VERSION and entry.get('face_source') == path.name:
                done = self.folder / entry.get('face', '')
                return done if entry.get('face') and done.is_file() else path
            try:
                made = await self._crop(path, face, timeout=15) == 0 and face.is_file()
            except (OSError, asyncio.TimeoutError):
                made = False
            # Kept only in the record it was cut for: one replaced during the crop was the old photo's.
            if self.index.get(ident) is entry:
                entry.update(face=face.name if made else '', face_version=FACE_VERSION, face_source=path.name)
                self._save(self.index_file, self.index)
        return face if made else path

    def _person_lock(self, kind, ident):
        """Two calls for the same person (photos and large, two windows) wrote the same picture file at once."""
        locks = self.__dict__.setdefault('_crop_locks', {})
        return locks.setdefault((kind, ident), asyncio.Lock())

    async def _crop(self, *arguments, timeout):
        process = await asyncio.create_subprocess_exec(
            str(self.face_crop), *map(str, arguments),
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        try:
            return await asyncio.wait_for(process.wait(), timeout)
        except asyncio.TimeoutError:
            # A crop that hangs is stopped; it was left running.
            process.kill()
            await process.wait()
            raise

    async def large(self, request, person):
        """The whole photo enlarged 4× on this Mac (Lectio only has 180×240), for the hover view.
        Made once per downloaded photo and kept beside it."""
        resolved = self.resolve([person])
        if not resolved:
            return ''
        ident = next(iter(resolved.values()))
        path = await self.photo(request, ident)
        if not path:
            return ''
        return await self._enlarge(ident, path)

    async def large_from_disk(self, person):
        """The enlargement without Lectio or the browser when the photo is on disk (also one past its week).
        '' when there is none to show; None when Lectio must be asked first."""
        resolved = self.resolve([person])
        if not resolved:
            return ''
        ident = next(iter(resolved.values()))
        hit = self.cached(ident)
        if hit is False:
            return ''
        path = hit or self.stored(ident)
        return await self._enlarge(ident, path) if path else None

    async def _enlarge(self, ident, path):
        target = path.with_name(path.stem + '.large.jpg')
        if not os.access(self.face_crop, os.X_OK) and not target.is_file():
            return ''
        async with self._person_lock('large', ident):
            # The record as it is now (a new download replaces it), and the result kept only in that same record.
            entry = self.index.get(ident)
            entry = entry if isinstance(entry, dict) else {}
            if not (entry.get('large_version') == LARGE_VERSION and entry.get('large_source') == path.name and target.is_file()):
                if not os.access(self.face_crop, os.X_OK):
                    return ''
                try:
                    if await self._crop('--large', path, target, timeout=20) != 0 or not target.is_file():
                        return ''
                except (OSError, asyncio.TimeoutError):
                    return ''
                if self.index.get(ident) is entry:
                    entry.update(large_version=LARGE_VERSION, large_source=path.name)
                    self._save(self.index_file, self.index)
        return 'data:image/jpeg;base64,' + base64.b64encode(target.read_bytes()).decode()

    async def photos(self, request, people):
        """A few contact cards at a time, so a page of search results fills in quickly without
        flooding Lectio."""
        resolved = self.resolve(people)
        result = {}
        gate = asyncio.Semaphore(PARALLEL)

        async def one(name, ident):
            async with gate:
                path = await self.photo(request, ident)
                if path:
                    result[name] = await self._data_url(ident, path)

        await asyncio.gather(*(one(name, ident) for name, ident in resolved.items()))
        return result
