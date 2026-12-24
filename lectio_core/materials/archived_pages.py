"""A web page the teacher links that its site has taken down, and the pictures a task asks the student to look at.

"Look at a few of the cartoon strips to be found in the British National Archives" linked a blog post the archive has
since removed (410 Gone). The Internet Archive kept the page. The app reads that copy, says so in the material's
notice, and takes the article's own pictures along, since the text alone does not show a cartoon strip.
"""
import asyncio
import hashlib
import re
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

GONE = frozenset({404, 410})
LOOKUP = 'https://archive.org/wayback/available?url='
_COPY = re.compile(r'^https?://web\.archive\.org/web/(\d{14})(?:[a-z]{2}_)?/(https?://.+)$', re.I)

# Words that say the student is to look at something, not only read about it.
_VISUAL = re.compile(
    r'(?i)\b(?:cartoons?|comics?|comic\s+strips?|strips?|pictures?|photos?|photographs?|images?|posters?|paintings?|drawings?|illustrations?|'
    r'tegneserie\w*|tegning\w*|billede\w*|foto\w*|plakat\w*|maleri\w*|illustration\w*|vi[ñn]etas?|c[óo]mics?|im[áa]gen(?:es)?|fotos?|cuadros?|carteles?)\b')

RETRY_SECONDS = 2
PICTURES = 6
_SMALLEST = 250          # pixels on each side: smaller ones are icons, portraits and logos
_LARGEST = 8_000_000     # bytes
_KINDS = ((b'\x89PNG\r\n\x1a\n', '.png'), (b'\xff\xd8\xff', '.jpg'))

# The article's own pictures in page order; the page's menus, comments and related stories are not the article.
_FIND = """size=>{const roots=[...document.querySelectorAll("article,main,[role='main']")];
 const root=roots.find(r=>r.matches('article')&&r.querySelector('img'))||roots.find(r=>r.querySelector('img'));
 if(!root)return [];
 return [...root.querySelectorAll('img')].filter(i=>!i.closest("nav,aside,footer,[class*='comment'],[id*='comment'],[class*='related'],[class*='share']")).map(i=>{
  const figure=i.closest('figure'),caption=figure&&figure.querySelector('figcaption');
  return {url:i.currentSrc||i.src||'',width:i.naturalWidth||+i.getAttribute('width')||0,height:i.naturalHeight||+i.getAttribute('height')||0,
   title:((caption&&caption.innerText)||i.alt||'').trim().replace(/\\s+/g,' ').slice(0,200)}})
  .filter(i=>/^https?:/.test(i.url)&&(!i.width||i.width>=size)&&(!i.height||i.height>=size))}"""


def asks_to_look(*texts):
    """The instruction around a link is about something to see (a cartoon strip, a poster, a photo)."""
    return any(_VISUAL.search(str(text or '')) for text in texts)


# Documents shared by a link: the address itself is the key to them (docs.google.com/document/d/<key>, 1drv.ms/w/s!<key>).
_SHARED = re.compile(r'(?i)(?:^|\.)(?:docs\.google\.com|drive\.google\.com|forms\.gle|1drv\.ms|onedrive\.live\.com|sharepoint\.com|dropbox\.com|padlet\.com|notion\.(?:so|site)|icloud\.com)$')


def _key_like(part):
    """A piece of an address that is a key and no words: fifteen characters or more of capitals, small letters and
    figures all mixed. A readable address has its figures in one place ("World_War_2_in_Europe", "SalesReport2019Final")."""
    return any(re.search('[a-z]', run) and re.search('[A-Z]', run) and len(re.findall('[0-9]+', run)) > 1 for run in re.findall('[A-Za-z0-9]{15,}', part))


def archivable(url):
    """An ordinary public page. An address with a long key in it may be somebody's private link and is never passed on."""
    try:
        parts = urlsplit(str(url or ''))
        host = parts.hostname or ''
    except ValueError:
        return False
    if parts.scheme not in ('http', 'https') or not host or parts.username or parts.password or host.endswith('archive.org'):
        return False
    if _SHARED.search(host) or _key_like(parts.path):
        return False
    return not re.search(r'(?i)(?:token|key|sig|auth|session|password|code)=|[^&=]{25,}', parts.query)


async def archived_copy(request, url):
    """(address, 'YYYY-MM-DD') of the Internet Archive's copy of a page that is gone, or None."""
    if not archivable(url):
        return None
    from lectio_core.lectio.reading_policy import guarded_get
    try:
        response = await guarded_get(request, LOOKUP + quote(url, safe=''), timeout=10000)
        try:
            found = (await response.json()) if response.ok else {}
        finally:
            await response.dispose()
        closest = (found.get('archived_snapshots') or {}).get('closest') or {}
        match = _COPY.match(str(closest.get('url') or ''))
    except Exception:
        return None
    if not match or not closest.get('available') or str(closest.get('status')) != '200':
        return None
    # The copy of the very page that was asked for, never of another address.
    same = lambda value: re.sub(r'^https?://(?:www\.)?', '', unquote(value.split('#')[0])).replace(':80/', '/').rstrip('/').casefold()
    if same(match[2]) != same(url):
        return None
    stamp = match[1]
    # "if_": the page as it was, without the archive's own toolbar in its text.
    return 'https://web.archive.org/web/' + stamp + 'if_/' + match[2], stamp[:4] + '-' + stamp[4:6] + '-' + stamp[6:8]


async def archived_html(request, address):
    """The copy's own HTML without scripts and style sheets: they too came slowly through the archive, and the page
    waited for every one of them (over 20 seconds) before its text could be read."""
    from lectio_core.lectio.reading_policy import guarded_get
    problem = ''
    for attempt in range(2):  # The archive now and then answers one request badly and the next one well.
        if attempt:
            await asyncio.sleep(RETRY_SECONDS)
        try:
            response = await guarded_get(request, address, timeout=12000)
        except Exception as exc:
            problem = (str(exc).splitlines() or ['intet svar'])[0][:120]
            continue
        try:
            if response.ok and 'html' in response.headers.get('content-type', ''):
                text = await response.text()
                break
            problem = 'svar ' + str(response.status)
        finally:
            await response.dispose()
    else:
        raise ValueError('Webarkivets kopi er ikke en læsbar side (' + problem + ').')
    return re.sub(r'(?is)<script\b.*?</script\s*>|<link\b[^>]*>|<style\b.*?</style\s*>|<iframe\b.*?</iframe\s*>', '', text)


def picture_addresses(url):
    """Where a picture is fetched: the site's own file first (quick, often still there), then the archive's copy."""
    match = _COPY.match(url)
    return [match[2], url] if match else [url]


async def _picture(request, url, folder):
    from lectio_core.lectio.reading_policy import guarded_get
    for address in picture_addresses(url):
        try:
            response = await guarded_get(request, address, timeout=15000)
            try:
                data = await response.body() if response.ok else b''
            finally:
                await response.dispose()
        except Exception:
            continue
        kind = next((suffix for start, suffix in _KINDS if data.startswith(start)), '')
        if not kind and data[:4] == b'RIFF' and data[8:12] == b'WEBP':
            kind = '.webp'
        if not kind or len(data) > _LARGEST:
            continue
        path = Path(folder) / (hashlib.sha256(data).hexdigest() + kind)
        if not path.is_file():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        return str(path)
    return ''


async def article_pictures(page, request, folder, *, seconds=20):
    """The pictures in the page's article, saved on this Mac: [{'title','image_path','priority'}]. Never stops the reading."""
    try:
        found = await page.evaluate(_FIND, _SMALLEST)
    except Exception:
        return []
    unique = list({entry['url']: entry for entry in found}.values())[:PICTURES]
    if not unique:
        return []
    tasks = [asyncio.ensure_future(_picture(request, entry['url'], folder)) for entry in unique]
    _, late = await asyncio.wait(tasks, timeout=seconds)
    for task in late:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    result = []
    for number, (entry, task) in enumerate(zip(unique, tasks), 1):
        path = '' if task.cancelled() or task.exception() else task.result()
        if path and path not in {picture['image_path'] for picture in result}:
            result.append(dict(title='Billede ' + str(number) + (': ' + entry['title'] if entry['title'] else ''), image_path=path, priority=True))
    return result
