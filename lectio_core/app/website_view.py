"""An article or website shown inside the app exactly as it looks on the site.

The app's own browser opens the page in an empty context of its own (no Lectio or material login), answers a
cookie banner with "only necessary", lets lazy images load and photographs the whole page. The picture is cut into
page-sized pieces for the app's document viewer. A page is kept for a day, so opening it again is instant.
"""
import hashlib
import json
import re
import time
from pathlib import Path
from urllib.parse import urlsplit

from lectio_core.foundation.browser_runtime import CAPTURE_SCALE

WIDTH = 1280
PIECE = 1700
MAX_HEIGHT = 30000
KEEP_SECONDS = 24 * 3600

# Buttons that close a cookie banner with the least consent, in the languages sites use here.
# The pattern also runs in the page as a JavaScript RegExp (DECLINE_SCRIPT), so it holds no Python-only syntax:
# the flag is given apart. Python's "(?i)" inside it made every RegExp fail, and no banner was ever declined.
DECLINE = re.compile(r'^\s*(?:afvis(?:\s+alle)?|kun\s+nødvendige(?:\s+cookies)?|tillad\s+kun\s+nødvendige|accepter\s+kun\s+nødvendige|'
                     r'brug\s+kun\s+nødvendige(?:\s+cookies)?|nej\s+tak|reject(?:\s+all)?|decline(?:\s+all)?|only\s+necessary(?:\s+cookies)?|'
                     r'necessary\s+only|use\s+necessary\s+cookies\s+only|rechazar(?:\s+todo)?)\s*$', re.IGNORECASE)

DECLINE_SCRIPT = r'''(pattern) => {
  const decline = new RegExp(pattern, 'i');
  const roots = [document, ...[...document.querySelectorAll('*')].map(e => e.shadowRoot).filter(Boolean)];
  for (const root of roots) {
    for (const el of root.querySelectorAll('button,[role="button"],a')) {
      // A link to another page ("Nej tak" to a newsletter's own page) is not a banner's button.
      const href = el.tagName === 'A' ? (el.getAttribute('href') || '').trim() : '';
      if (href && !href.startsWith('#') && !/^javascript:/i.test(href)) continue;
      const text = (el.innerText || el.textContent || el.getAttribute('aria-label') || '').trim();
      if (text.length < 60 && decline.test(text)) { el.click(); return text; }
    }
  }
  return '';
}'''

# Consent managers that draw their banner in a frame on their own domain (Sourcepoint, TrustArc). Well-known hosts, not
# taken from traffic: a banner in another site's frame is otherwise left alone (SETTLE_SCRIPT still hides a tall one).
CONSENT_FRAMES = ('privacy-mgmt.com', 'trustarc.com')
LECTIO = ('lectio.dk',)


def _host(url):
    try:
        return (urlsplit(str(url or '')).hostname or '').lower().rstrip('.')
    except ValueError:
        return ''


def _on(host, names):
    return bool(host) and any(host == name or host.endswith('.' + name) for name in names)


def _site(host):
    """A host's site by its last two labels (as material_login._site); a numeric address is its own site."""
    return host if host.rsplit('.', 1)[-1].isdigit() or ':' in host else '.'.join(host.split('.')[-2:])


def may_click(url, site, *, frame=False):
    """Whether DECLINE_SCRIPT may click in the document at url, which clicks buttons and javascript: links: only on the
    requested page's own site or, in a frame, a consent manager's; never an advert's or another site's frame, and
    never Lectio, where a click acts on the student's account."""
    host = _host(url)
    if _on(host, LECTIO):
        return False
    return _on(host, (site,)) or frame and _on(host, CONSENT_FRAMES)


def _not_lectio(url):
    if _on(_host(url), LECTIO):
        raise ValueError('Lectios egne sider vises ikke som hjemmeside her.')


SETTLE_SCRIPT = r'''async () => {
  const step = Math.max(400, innerHeight - 100);
  for (let y = 0; y < Math.min(document.documentElement.scrollHeight, 30000); y += step) {
    scrollTo(0, y); await new Promise(r => setTimeout(r, 120));
  }
  scrollTo(0, 0);
  document.querySelectorAll('img[loading="lazy"]').forEach(img => img.loading = 'eager');
  await Promise.race([Promise.all([...document.images].filter(i => !i.complete).map(i => new Promise(r => { i.onload = i.onerror = r; }))),
                      new Promise(r => setTimeout(r, 2500))]);
  // A banner that stays fixed over the text (a cookie wall or newsletter box) is not part of the article;
  // smaller sticky bars (a menu, share buttons) keep their own place once instead of following every piece.
  for (const el of document.querySelectorAll('body *')) {
    const style = getComputedStyle(el);
    if (style.position !== 'fixed' && style.position !== 'sticky') continue;
    if (el.getBoundingClientRect().height > innerHeight * 0.35) el.style.setProperty('display', 'none', 'important');
    else el.style.setProperty('position', style.position === 'fixed' ? 'absolute' : 'relative', 'important');
  }
  return Math.min(document.documentElement.scrollHeight, 30000);
}'''


def folder_for(root, url):
    return Path(root) / hashlib.sha256(url.encode()).hexdigest()[:24]


def pieces(height, piece=PIECE):
    """The (top, height) of each page-sized piece of a page this tall; a short last bit joins the piece before."""
    height = max(1, min(int(height), MAX_HEIGHT))
    tops = list(range(0, height, piece))
    result = [(top, min(piece, height - top)) for top in tops]
    if len(result) > 1 and result[-1][1] < piece // 4:
        top, size = result.pop()
        last_top, last_size = result.pop()
        result.append((last_top, last_size + size))
    return result


def saved(root, url, now=None):
    folder = folder_for(root, url)
    try:
        meta = json.loads((folder / 'side.json').read_text())
    except (OSError, ValueError):
        return None
    # A damaged description (not an object, no pieces, a piece without its file) means the page is taken again.
    pages = meta.get('pages') if isinstance(meta, dict) else None
    if not pages or not isinstance(pages, list) or not all(isinstance(page, dict) and isinstance(page.get('file'), str) for page in pages):
        return None
    try:
        if (now or time.time()) - float(meta.get('saved', 0)) > KEEP_SECONDS or meta.get('scale') != CAPTURE_SCALE:
            return None
    except (TypeError, ValueError):
        return None
    if not all((folder / page['file']).is_file() for page in pages):
        return None
    return dict(meta, folder=str(folder))


async def _empty_context(context):
    """(a context without cookies or storage in the reading browser's engine, a browser to close with it or None).

    The address comes from a teacher's link or an AI answer, and the page's scripts run, and its buttons are clicked,
    while it is photographed. The reading browser's own context carries the student's Lectio and material logins, so
    the page is never opened there."""
    browser = getattr(context, 'browser', None)
    if browser is None:
        raise ValueError('Hjemmesiden kan ikke vises: appens browser kunne ikke åbne et tomt vindue til den.')
    try:
        return await browser.new_context(device_scale_factor=CAPTURE_SCALE), None
    except Exception:
        # An engine that refuses a second context next to the persistent profile: a short-lived browser of its own.
        from lectio_core.foundation.browser_runtime import launch_options
        own = await browser.browser_type.launch(**launch_options(True))
        try:
            return await own.new_context(device_scale_factor=CAPTURE_SCALE), own
        except BaseException:
            await own.close()
            raise


async def _close(*things):
    for thing in things:
        if thing is not None:
            try:
                await thing.close()
            except Exception:
                pass  # Already gone with the browser.


async def capture(context, url, root):
    """Photograph the page at url in an empty context of the app's browser; the saved description of its pieces."""
    folder = folder_for(root, url)
    folder.mkdir(parents=True, exist_ok=True)
    from lectio_core.lectio.reading_policy import check_page, goto, guard_page, refused_async
    reason = await refused_async(url)
    if reason:
        raise ValueError(reason)  # Never this Mac or the local network: the address may come from an AI answer.
    _not_lectio(url)
    site = _site(_host(url))
    empty, launched = await _empty_context(context)
    try:
        page = await empty.new_page()
    except BaseException:
        await _close(empty, launched)
        raise
    try:
        await guard_page(page)
        await page.set_viewport_size({'width': WIDTH, 'height': 900})
        await goto(page, url, wait_until='domcontentloaded', timeout=30000)
        await check_page(page)
        _not_lectio(page.url)  # a redirect that ended on Lectio
        try:
            await page.wait_for_load_state('networkidle', timeout=8000)
        except Exception:
            pass  # Sites with endless trackers never go quiet; what has loaded is shown.
        start = page.url
        for _ in range(2):
            declined = False
            if may_click(page.url, site):  # where the page is now, which a redirect or script may have changed
                try:
                    declined = await page.evaluate(DECLINE_SCRIPT, DECLINE.pattern)
                except Exception:
                    declined = False
            if not declined:
                for frame in page.frames[1:]:
                    if not may_click(getattr(frame, 'url', ''), site, frame=True):
                        continue
                    # An advert or sandboxed frame that fails must not stop the next one (often the cookie banner).
                    try:
                        if await frame.evaluate(DECLINE_SCRIPT, DECLINE.pattern):
                            break
                    except Exception:
                        continue
            await page.wait_for_timeout(600)
        if page.url != start:
            # The click led away after all: the page itself is taken (the choice is kept in the cookies).
            await goto(page, url, wait_until='domcontentloaded', timeout=30000)
            await check_page(page)
            _not_lectio(page.url)
            await page.wait_for_timeout(600)
        height = await page.evaluate(SETTLE_SCRIPT)
        title = (await page.title() or '').strip()
        pages = []
        for number, (top, size) in enumerate(pieces(height), 1):
            name = f'side-{number}.png'
            await page.screenshot(path=str(folder / name), full_page=True, clip={'x': 0, 'y': top, 'width': WIDTH, 'height': size}, type='png')
            pages.append(dict(page=number, width=WIDTH, height=size, file=name))
        meta = dict(url=url, title=title, saved=time.time(), scale=CAPTURE_SCALE, pages=pages)
        from lectio_core.foundation.storage import atomic_json
        atomic_json(folder / 'side.json', meta, backup=False, durable=False)
        return dict(meta, folder=str(folder))
    finally:
        await _close(page, empty, launched)  # the context goes with everything the site stored in it
