"""The ministry's own web version of an exam set, shown in a window inside the app (Træning > Eksamen).

The original index.html with its stylesheet, script, pictures, PDF and films is copied once into
Eksamen/web/<set id>/ and served from there, so the text and tables are the real ones.
The page runs in a sandboxed frame without network access; it can only show the set.
Nothing is summarised, answered or sent anywhere.
"""
import argparse
import re
import shutil
import tempfile
from pathlib import Path

WEB_FOLDER = 'web'
# The sets' film player looks for its button icons here; downloaded copies often lack them.
PLAYER_FOLDER = Path('assets/videoplayer/images')
PLAYER_ICONS = Path(__file__).resolve().parents[2] / 'assets' / 'exam-player'
SET_ID = re.compile(r'^[0-9a-f]{16}$')
# Text types carry no charset: older sets are written in ISO-8859-1 and say so in their own <meta>.
WEB_TYPES = {
    '.html': 'text/html', '.htm': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.xml': 'application/xml',
    '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp',
    '.svg': 'image/svg+xml', '.mp4': 'video/mp4', '.m4v': 'video/mp4', '.mp3': 'audio/mpeg', '.m4a': 'audio/mp4',
    '.pdf': 'application/pdf', '.woff': 'font/woff', '.woff2': 'font/woff2', '.ttf': 'font/ttf', '.vtt': 'text/vtt',
    '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', '.xls': 'application/vnd.ms-excel',
    '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', '.doc': 'application/msword',
    '.xlsm': 'application/vnd.ms-excel.sheet.macroEnabled.12', '.csv': 'text/csv',
    '.pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation', '.ppt': 'application/vnd.ms-powerpoint',
    '.zip': 'application/zip',
}
# Files the frame cannot show (and links that would open a new window, which the sandbox blocks): the page asks
# the app, which saves a copy in Overførsler and opens it on the Mac, as a browser download would.
OPEN_TYPES = frozenset({'.xlsx', '.xls', '.xlsm', '.csv', '.docx', '.doc', '.pptx', '.ppt', '.pdf', '.zip'})
# The set's page may run its own script and show its own files, and nothing else: no requests out, no forms.
# Older sets read their own text (data/*.xml) with XMLHttpRequest, so the page may fetch from the app itself, never elsewhere.
# The oldest sets (2004-2010) are framesets: a page may hold the set's own pages in frames, and they stay in the same sandbox.
WEB_CSP = ("default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
           "media-src 'self'; font-src 'self' data:; connect-src 'self'; frame-src 'self'; frame-ancestors 'self'; base-uri 'none'; form-action 'none'")
def web_csp(origin, entry=True):
    """The policy for a set's page, with the app's own address written out beside 'self'.

    The page runs in a sandboxed frame and has no origin of its own. WebKit (the app's window) then matches 'self'
    against nothing, so an older set could not read its own data/*.xml; Chrome matches it against the page's address.
    With the address named, both allow the set's own files and still nothing else."""
    if not re.fullmatch(r'http://127\.0\.0\.1:\d{1,5}', str(origin)):
        return WEB_CSP
    policy = WEB_CSP.replace("'self'", "'self' " + origin)
    # The set's first page is only shown by the app itself. Its other pages are shown in frames by that page, which is
    # sandboxed and so has no origin any rule can name (WebKit turns down even "*"): they carry no rule about who may
    # frame them. Their address holds the exam-web token (it opens only the sets' files), so only a page the app itself
    # opened knows it.
    return policy if entry else policy.replace(" frame-ancestors 'self' " + origin + ';', '')


# Added to the set's pages when served. A file (from a link or from window.open, which newer sets use for their
# Word and Excel bilag) goes to the app. A link that would open a new window opens in its own frame instead, since
# the sandbox has no new windows. The oldest sets are framesets whose menus replace the whole page (target="_top")
# or another frame (target="main"): in the app's sandboxed frame no page can reach another, so the page asks the app,
# which shows the page in the frame; shown on its own (the prøvevindue) the browser does it as it always did.
# Links to other sites are left alone.
OPEN_SCRIPT = ("<script>(function(){var files=/\\.(xlsx|xls|xlsm|csv|docx|doc|pptx|ppt|pdf|zip)$/i,alone=false;"
               "try{alone=!!top.location.href}catch(e){}"
               "function file(p){var n=alone&&top!==window&&top.webkit&&top.webkit.messageHandlers&&top.webkit.messageHandlers.lectioExamFile;"
               "if(n){n.postMessage({path:p})}else if(alone){parent.postMessage({type:'lectio-exam-open',path:p},'*')}else{top.postMessage({type:'lectio-exam-open',path:p},'*')}}"
               "function named(w,t){try{if(w.name===t)return w;for(var i=0;i<w.length;i++){var f=named(w[i],t);if(f)return f}}catch(e){}return null}"
               "function go(h,target){if(!h||/^(#|javascript:|mailto:)/i.test(h))return false;var u=new URL(h,location.href);"
               "if(u.origin!==location.origin)return false;if(files.test(u.pathname)){file(u.pathname);return true}"
               "var t=String(target||'').toLowerCase(),whole=t==='_top'||t==='_parent',fresh=t==='_blank'||t==='_new',path=u.pathname+u.search+u.hash;"
               "if(!t||t==='_self')return false;"
               "if(alone){if(whole)return false;var f=fresh?null:named(top,String(target));(f||window).location.href=u.href;return true}"
               "if(fresh){location.href=u.href;return true}"
               "top.postMessage(whole?{type:'lectio-exam-go',path:path}:{type:'lectio-exam-frame',name:String(target),path:path},'*');return true}"
               "window.open=function(h){go(String(h||''),'_blank');return null};"
               "document.addEventListener('click',function(e){var a=e.target&&e.target.closest&&e.target.closest('a[href],area[href]');"
               "if(a&&go(a.getAttribute('href')||'',a.getAttribute('target')||''))e.preventDefault()},true);"
               # Træning shows the set beside one task: "#doc=d4" opens the set at that page of its menu.
               "var d=/[#&]doc=([^&]+)/.exec(location.hash);if(d){var k=decodeURIComponent(d[1]).replace(/[^\\w-]/g,''),l=document.querySelector('a[data-doc=\"'+k+'\"],a.web-document-link[data-document-id=\"'+k.replace(/^d/,'')+'\"]');if(l)l.click()}"
               "})()</script>")

# A set's page asked for as a whole window (the exam window, ExamWindow) would run as the app's own page, with the
# app's address and the key in its own address. It then gets this page instead, which holds the set in the same
# sandboxed frame as the app does (exams.js examOpenWebView) and does for it what the app does (examFrameAsks): a file
# goes to the app, a page aimed at the whole window or at one of the set's frames is shown there. The set's films may
# still go to full screen, as the window allows (allowfullscreen; the sandbox itself has no word for it).
SHELL_CSP = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-src 'self' {origin}; "
             "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
SHELL_SCRIPT = (
    "(function(){var frame=document.getElementById('set'),base=location.pathname.replace(/[^/]*$/,'');"
    "window.addEventListener('message',function(event){var from=event.source,inside=false;"
    "try{for(var i=0;from&&i<8;i++){if(from===frame.contentWindow){inside=true;break}if(from===from.parent)break;from=from.parent}}catch(e){}"
    "if(!inside)return;var data=event.data||{},path=String(data.path||'');"
    "if(data.type==='lectio-exam-open'){var n=window.webkit&&webkit.messageHandlers&&webkit.messageHandlers.lectioExamFile;if(n)n.postMessage({path:path});return}"
    "if(path.indexOf(base)!==0)return;"
    "if(data.type==='lectio-exam-go'){frame.src=path;return}"
    "if(data.type!=='lectio-exam-frame')return;"
    "var name=String(data.name||''),allowed=/^[A-Za-z][\\w-]{0,40}$/.test(name)&&['top','parent','self','window','opener','frames'].indexOf(name.toLowerCase())<0;"
    "function find(win,depth){try{var hit=win[name],i;for(i=0;depth<5&&i<win.length;i++)if(hit&&win[i]===hit)return hit;"
    "for(i=0;depth<5&&i<win.length;i++){var deeper=find(win[i],depth+1);if(deeper)return deeper}}catch(e){}return null}"
    "try{((allowed&&find(frame.contentWindow,0))||event.source).location.href=path}catch(e){frame.src=path}})})()")


def window_shell(name, origin):
    """The page that holds a set's page (name, relative to it) in the sandboxed frame, and its policy."""
    from html import escape
    if not re.fullmatch(r'http://127\.0\.0\.1:\d{1,5}', str(origin)):
        origin = ''
    page = ('<!doctype html><html lang="da"><head><meta charset="utf-8"><title>Eksamenssæt</title>'
            '<style>html,body{margin:0;height:100%;background:#fff}iframe{border:0;width:100%;height:100%;display:block}</style></head>'
            '<body><iframe id="set" sandbox="allow-scripts" allowfullscreen referrerpolicy="no-referrer" title="Eksamenssæt" src="' + escape(name, quote=True) + '"></iframe>'
            '<script>' + SHELL_SCRIPT + '</script></body></html>')
    return page.encode('utf-8'), SHELL_CSP.format(origin=origin).replace('  ', ' ')


def web_root(root, set_id):
    if not SET_ID.match(str(set_id)):
        raise ValueError('Ukendt eksamenssæt.')
    return Path(root) / WEB_FOLDER / set_id


def has_web_copy(root, set_id):
    try:
        return (web_root(root, set_id) / 'index.html').is_file()
    except ValueError:
        return False


def web_file(root, set_id, relative):
    """The stored file for a path asked for by the set's page. Only files inside the set's own folder,
    of a known kind, without hidden parts or steps out of the folder."""
    folder = web_root(root, set_id)
    parts = [part for part in str(relative).split('/') if part not in ('', '.')]
    if not parts or any(part == '..' or part.startswith('.') or '\\' in part or '\0' in part for part in parts):
        raise ValueError('Filen findes ikke.')
    path = folder.joinpath(*parts)
    kind = WEB_TYPES.get(path.suffix.lower())
    try:
        inside = path.resolve(strict=True).is_relative_to(folder.resolve(strict=True))
    except (OSError, RuntimeError):
        inside = False
    if not kind or not inside or not path.is_file():
        raise ValueError('Filen findes ikke.')
    return path, kind


def with_open_script(data):
    """The page as served: the small open script goes in before </body> (or at the end)."""
    lower = data.lower()
    marker = lower.rfind(b'</body>')
    script = OPEN_SCRIPT.encode()
    # A frameset page has no body of its own (the one inside <noframes> is never shown): there the script would not run,
    # and the page has no links to follow.
    if b'<frameset' in lower:
        return data
    return data[:marker] + script + data[marker:] if marker >= 0 else data + script


def open_file(root, set_id, page_path):
    """A file the set's page asks to open, given as the path it was served under."""
    prefix = '/api/exam-web/'
    parts = str(page_path).split('/', 5) if str(page_path).startswith(prefix) else []
    if len(parts) < 6 or parts[4] != set_id:
        raise ValueError('Filen findes ikke.')
    from urllib.parse import unquote
    path, _ = web_file(root, set_id, unquote(parts[5]))
    if path.suffix.lower() not in OPEN_TYPES:
        raise ValueError('Den slags fil åbnes i prøvevinduet.')
    return path


def download_copy(path, downloads):
    """A copy in Overførsler, so the student works in a file of their own and the set's original stays untouched.
    The same file asked for again reuses its earlier copy instead of making a new one."""
    downloads = Path(downloads)
    downloads.mkdir(parents=True, exist_ok=True)
    data = Path(path).read_bytes()
    stem, suffix = Path(path).stem, Path(path).suffix
    for number in range(1, 500):
        target = downloads / (f'{stem}{suffix}' if number == 1 else f'{stem} ({number}){suffix}')
        if target.exists():
            if target.is_file() and target.stat().st_size == len(data) and target.read_bytes() == data:
                return target
            continue
        partial = target.with_name('.' + target.name + '.del')
        partial.write_bytes(data)
        partial.replace(target)
        return target
    raise ValueError('Der er for mange kopier af filen i Overførsler.')


def install_web_copy(source, root, set_id):
    """Copies a downloaded web version (index.html and its assets folder) in under the set's id.
    Only files of known kinds are copied; the old copy is replaced in one step."""
    source = Path(source)
    if not (source / 'index.html').is_file():
        raise ValueError('Mappen har ingen index.html.')
    target = web_root(root, set_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='.ny-', dir=target.parent))
    try:
        copied = 0
        for path in sorted(source.rglob('*')):
            relative = path.relative_to(source)
            if not path.is_file() or path.is_symlink() or any(part.startswith('.') for part in relative.parts):
                continue
            # New sets keep their files in assets/; older ones in css/, js/, images/, files/ and data/.
            if path.suffix.lower() not in WEB_TYPES:
                continue
            destination = staging / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)
            copied += 1
        # The app's own simple icons stand in for missing player icons; the set's own are kept when it has them.
        for icon in sorted(PLAYER_ICONS.glob('new-player-*.png')):
            destination = staging / PLAYER_FOLDER / icon.name
            if not destination.exists():
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(icon, destination)
        old = target.with_name('.gammel-' + set_id)
        if target.exists():
            shutil.rmtree(old, ignore_errors=True)
            target.rename(old)
        staging.rename(target)
        shutil.rmtree(old, ignore_errors=True)
        return copied
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def main():
    from lectio_core.exams.exam_library import default_root
    parser = argparse.ArgumentParser(description='Læg en eksamenssæts webudgave ind i Eksamen.')
    parser.add_argument('source', help='Mappen med index.html og assets/')
    parser.add_argument('set_id', help='Sættets id i katalog.json')
    parser.add_argument('--root', default=str(default_root()))
    args = parser.parse_args()
    print(install_web_copy(args.source, args.root, args.set_id), 'filer lagt ind')


if __name__ == '__main__':
    main()
