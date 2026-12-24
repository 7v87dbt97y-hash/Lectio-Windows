"""The oldest web versions (2004-2010) read as pages for the new design.

They are framesets: a menu in one frame and the page in another, and every menu entry is a frameset of its own
with the same menu. Here the menu is read once, and each entry's page is taken from the frame it was shown in.
"""
import posixpath
import re
from pathlib import Path
from urllib.parse import unquote

from bs4 import BeautifulSoup

_WRITE = re.compile(r'''document\.write(?:ln)?\(\s*(["'])(.*?)\1\s*\)''', re.S)
_INCLUDE = re.compile(r'''<script\b[^>]*\bsrc\s*=\s*["']?([^"'\s>]+\.js)["']?[^>]*>\s*</script>''', re.I)


def _read(folder, relative):
    """A page's markup, with the words its small scripts wrote into it (the 2004-2005 menus are named that way)."""
    from lectio_core.exams.exam_web_restyle import BACKUP, _text
    path = folder / relative
    # The set's first page as it was: the new one stands in its place.
    if relative == 'index.html' and (folder / BACKUP / 'index.html').is_file():
        path = folder / BACKUP / 'index.html'
    try:
        if not path.resolve().is_relative_to(folder.resolve()) or not path.is_file():
            return ''
    except OSError:
        return ''
    markup = _text(path.read_bytes())

    def written(match):
        script = (path.parent / unquote(match[1])).resolve()
        try:
            if script.is_relative_to(folder.resolve()) and script.is_file() and script.stat().st_size < 4000:
                code = _text(script.read_bytes())
                # Only a script that does nothing but write words; one that builds its words while running is left out.
                if not re.search(r'\b(var|function|if|for|new)\b|\+', code):
                    return ''.join(said[2].replace('\\' + said[1], said[1]) for said in _WRITE.finditer(code))
        except OSError:
            pass
        return ''
    return _INCLUDE.sub(written, markup)


def _join(page, address):
    """An address in a page, as a path from the set's own folder; '' when it leaves the set or is another site."""
    address = unquote(str(address or '').split('#')[0].split('?')[0]).replace('\\', '/').strip()
    if not address or re.match(r'^[a-z][a-z0-9+.-]*:|^//', address, re.I):
        return ''
    path = posixpath.normpath(posixpath.join(posixpath.dirname(page), address))
    return '' if path.startswith('..') or path.startswith('/') else path


def _frames(folder, page):
    soup = BeautifulSoup(_read(folder, page), 'html.parser')
    return [((frame.get('name') or '').lower(), _join(page, frame.get('src'))) for frame in soup.find_all('frame') if frame.get('src')]


def _parts(folder, page, depth=0):
    """A frameset's menu page and the page it shows; a frameset that only holds another one is followed into it."""
    frames = [(name, src) for name, src in _frames(folder, page) if src]
    if not frames:
        return None, page
    if len(frames) == 1 and depth < 3:
        return _parts(folder, frames[0][1], depth + 1)
    menu = next((src for name, src in frames if 'menu' in name or 'navigation' in name or re.search(r'menu|navigation', posixpath.basename(src), re.I)), None)
    shown = [src for name, src in frames if src != menu and not re.search(r'buffer|bund', name + ' ' + posixpath.basename(src), re.I)]
    return menu, (shown[-1] if shown else None)


def _body(folder, page, kit, pages):
    markup = _read(folder, page)
    soup = BeautifulSoup(markup, 'html.parser')
    body = soup.find('body')
    # The spacer pictures that held the old layout in place say nothing.
    for picture in (body or soup).find_all('img'):
        if re.search(r'spacer|blank|pixel', picture.get('src', ''), re.I):
            picture.decompose()
    return kit.clean((body or soup).decode_contents(), base=posixpath.dirname(page), pages=pages)


def _entries(folder, menu):
    """A menu's entries in its own order: where each goes and what it is called."""
    soup = BeautifulSoup(_read(folder, menu), 'html.parser')
    entries, seen = [], set()
    for link in soup.find_all('a', href=True):
        target = _join(menu, link['href'])
        title = ' '.join(link.get_text(' ').split()).lstrip('> ').strip()
        if not target or not title or target in seen or not re.search(r'\.html?$', target, re.I):
            continue
        seen.add(target)
        entries.append((target, title))
    return entries


def frame_pages(folder, kit):
    """The set's pages in the menu's order: the first page, then one for each entry of the menu. An entry that opens
    a menu of its own (the 2004 sets hold two projects) has that menu's entries under it."""
    folder = Path(folder)
    menu, first = _parts(folder, 'index.html')
    if not menu:
        return []
    top = _entries(folder, menu)
    known = {target for target, _ in top} | {'index.html'}
    listed = []  # (target, page shown, title, parent's target)
    for target, title in top:
        own, shown = _parts(folder, target)
        if not shown:
            continue
        listed.append((target, shown, title, ''))
        for inner, name in _entries(folder, own) if own and own != menu else []:
            _, page = _parts(folder, inner)
            if inner not in known and page and page != shown:
                known.add(inner)
                listed.append((inner, page, name, target))
    # Every address a page may use for another of the set's pages: the frameset of the entry and the page it shows.
    pages, idents = {}, {}
    for number, (target, shown, _, _) in enumerate(listed, 1):
        idents[target] = f'd{number}'
        pages.setdefault(target, f'd{number}')
        pages.setdefault(shown, f'd{number}')
    rows = []
    front = first if first and first not in pages else None
    if front:
        pages[front] = 'forside'
        pages['index.html'] = 'forside'
        rows.append(dict(id='forside', title='Forside', parent='', html=_body(folder, front, kit, pages), front=True))
    for number, (target, shown, title, parent) in enumerate(listed, 1):
        rows.append(dict(id=f'd{number}', title=title, parent=idents.get(parent, ''), html=_body(folder, shown, kit, pages),
                         front=not front and number == 1 and shown == first))
    return rows
