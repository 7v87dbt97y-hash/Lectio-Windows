"""Films in the old web versions of exam sets (2004-2014), made playable in the app's prøvevindue.

The ministry's old editions play their films with Flash (.flv) or Windows Media (.asf, .wmv), which no browser on a
Mac can show. The import already converted those films to MP4 (Eksamen/filer/<fag>/<sæt>/Videoer). Here the pages
of the web version are pointed at the MP4: a film link opens a player right under the link, and a Flash player is
replaced by an ordinary one. Nothing else in the pages is changed, and the pages as they were are kept in the
set's hidden folder ".før-film". A film the import never had stays as it was and is reported.

    python3 -m lectio_core.exams.exam_web_films
"""
import argparse
import json
import os
import re
import shutil
from pathlib import Path
from urllib.parse import quote, unquote

from lectio_core.exams.exam_web_view import web_root

OLD = r'(?:asf|flv|wmv)'
BACKUP = '.før-film'
PAGES = {'.html', '.htm', '.xml'}
# The player a film link opens under itself; a second click closes it. No single quotes: it stands in either kind of attribute.
TOGGLE = ('var a=this,v=a.nextSibling;if(v&amp;&amp;v.tagName==&quot;VIDEO&quot;){v.parentNode.removeChild(v)}else{v=document.createElement(&quot;video&quot;);'
          'v.controls=true;v.autoplay=true;v.src=&quot;%s&quot;;v.style.cssText=&quot;display:block;max-width:100%%;margin:8px 0;background:#000&quot;;'
          'a.parentNode.insertBefore(v,a.nextSibling)};return false')
LINK = re.compile(r'''href\s*=\s*(["'])([^"'<>]*?\.''' + OLD + r''')\1''', re.I)
FLASH_CALL = re.compile(r'''<a\b[^<>]*?UVM\.view\.funcLoadFlashPlayer\(\s*(?:&quot;|")([^"&<>]+?\.''' + OLD + r''')(?:&quot;|")[^<>]*>''', re.I)
FLASH_OBJECT = re.compile(r'<object\b(?:(?!</object>).)*?flvPath=([^&"\'<>]+?\.' + OLD + r')(?:(?!</object>).)*?</object>', re.I | re.S)


def _key(name):
    """A film as both its old and its new file name it: "121970_Ask_Obama_live.flv" and "ask obama live.mp4"."""
    stem = Path(unquote(str(name)).replace('\\', '/')).stem
    return re.sub(r'[^a-z0-9]', '', re.sub(r'^\d+_', '', stem.lower()))


def restore_films(root, subject, exam_set):
    """Points one set's web pages at its converted films. Returns (films now playable, films there is no copy of)."""
    root = Path(root)
    folder = web_root(root, exam_set['id'])
    if not (folder / 'index.html').is_file():
        return [], []
    films = {_key(path.name): path for path in sorted(folder.rglob('*.mp4')) if BACKUP not in path.parts}
    for file in exam_set.get('files', []):
        if file.get('kind') == 'video' and (root / file['path']).is_file():
            films.setdefault(_key(file['path']), root / file['path'])
    restored, missing = set(), set()

    def target(page, reference, base):
        """The MP4 for an old film as the page should name it, put beside the old one when it is not in the web version yet."""
        film = films.get(_key(reference))
        if film is None:
            missing.add(Path(unquote(reference).replace('\\', '/')).name)
            return None
        if not film.is_relative_to(folder):
            copy = (base / unquote(reference).replace('\\', '/')).with_suffix('.mp4')
            if not copy.resolve().is_relative_to(folder.resolve()):
                return None
            copy.parent.mkdir(parents=True, exist_ok=True)
            if not copy.exists():
                try:
                    os.link(film, copy)  # the same film on the disk, not a second copy
                except OSError:
                    shutil.copy2(film, copy)
            film = films[_key(reference)] = copy
        restored.add(film.name)
        return quote(os.path.relpath(film, base).replace(os.sep, '/'))

    for page in sorted(path for path in folder.rglob('*') if path.is_file() and path.suffix.lower() in PAGES and BACKUP not in path.parts):
        raw = page.read_bytes()
        text = raw.decode('latin-1')  # byte for byte, whatever encoding the page says it is
        if not re.search(r'\.' + OLD + r'\b', text, re.I):
            continue
        # A page read from data/*.xml is shown inside index.html: its films are named from the set's files folder.
        base = folder / 'files' if page.suffix.lower() == '.xml' else page.parent

        def link(match):
            name = target(page, match[2], page.parent)
            return f'href={match[1]}{name}{match[1]} onclick="{TOGGLE % name}"' if name else match[0]

        def call(match):
            name = target(page, match[1], base)
            if not name:
                return match[0]
            shown = 'files/' + name if page.suffix.lower() == '.xml' else name
            return f'<a href="{shown}" onclick="{TOGGLE % shown}">'

        def flash(match):
            name = target(page, match[1], page.parent)
            return f'<video controls src="{name}" width="400" height="300" style="background:#000"></video>' if name else match[0]

        changed = FLASH_OBJECT.sub(flash, FLASH_CALL.sub(call, LINK.sub(link, text)))
        if changed != text:
            kept = folder / BACKUP / page.relative_to(folder)
            if not kept.exists():
                kept.parent.mkdir(parents=True, exist_ok=True)
                kept.write_bytes(raw)
            page.write_bytes(changed.encode('latin-1'))
    return sorted(restored), sorted(missing)


def restore_all(root, progress=print):
    root = Path(root)
    catalogue = json.loads((root / 'katalog.json').read_text(encoding='utf-8'))
    result = {}
    for subject in catalogue.get('subjects', []):
        for exam_set in subject.get('sets', []):
            restored, missing = restore_films(root, subject['name'], exam_set)
            if restored or missing:
                result[exam_set['id']] = (restored, missing)
                progress(f"{subject['name']} · {exam_set['title']} ({exam_set.get('year', '')}): {len(restored)} film kan afspilles"
                         + (f", {len(missing)} findes ikke: {', '.join(missing)}" if missing else ''))
    return result


def main():
    from lectio_core.exams.exam_library import default_root
    parser = argparse.ArgumentParser(description='Gør filmene i de gamle webudgaver af eksamenssættene afspillelige.')
    parser.add_argument('--root', default=str(default_root()))
    restore_all(parser.parse_args().root)


if __name__ == '__main__':
    main()
