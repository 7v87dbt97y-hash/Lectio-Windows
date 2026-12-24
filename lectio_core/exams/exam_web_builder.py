"""A prøvevisning for an exam set the ministry has no web version of (Dansk, Historie, Musik).

The ministry's own web versions (Afsætning, Virksomhedsøkonomi, Engelsk, Spansk) are shown as they are. A set that
only exists as Word, PDF and loose files gets a page built here in the same shape as the 2026 editions: the menu to
the left, the front page, the tasks as text, and each text, film and picture as its own page. Nothing is rewritten:
the tasks are the words of the set's own Word file, and a PDF is shown page by page as it is.

The page is put in Eksamen/web/<set id>/ like a web version from the ministry, so the app shows it the same way.
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from lectio_core.exams.exam_web_view import web_root

# Written in the page, so a built page can be told from the ministry's own and built again.
GENERATOR = 'lectio-proevevisning'
RENDERER = Path(__file__).resolve().parents[2] / 'assets' / 'slide-renderer'
PAGE_LONG_EDGE = 1700
# Lines the Word copy adds for working in Word; they say nothing about the set.
WORKSHEET_LINE = re.compile(r'^(åbn\b.*\bpdf|skriv dine svar i felterne.*|din besvarelse)\.?$', re.I)
TRACKS = {'hhx': ('HHX', 'Merkantil studentereksamen'), 'stx': ('STX', 'Almen studentereksamen'),
          'htx': ('HTX', 'Teknisk studentereksamen'), 'hf': ('HF', 'Højere forberedelseseksamen')}
STYLE = '''
*{box-sizing:border-box}
html,body{margin:0}
body{background:#e6e6e6;color:#111;font:17px/1.5 -apple-system,BlinkMacSystemFont,"Helvetica Neue",Arial,sans-serif;-webkit-font-smoothing:antialiased}
@font-face{font-family:"Bebas Neue";src:url(assets/fonts/BebasNeue-Regular.ttf) format("truetype");font-display:swap}
.skabelon{display:flex;align-items:stretch;max-width:1140px;min-height:100vh;margin:22px auto;background:#fff}
.menu{flex:0 0 224px;background:#187dab url(assets/images/background_pattern.svg);color:#fff;padding-bottom:60px}
.institution{display:block;padding:30px 23px 0;font:85px/1 "Bebas Neue","Arial Narrow",Impact,sans-serif;letter-spacing:.5px}
.designation{display:block;padding:14px 23px 40px;font:27px/30px "Bebas Neue","Arial Narrow",Impact,sans-serif}
.menu ul{list-style:none;margin:0;padding:0}
.menu>ul{background:#187dab}
.menu a{display:block;padding:18px 23px;border-top:1px solid #ffffff40;color:#fff;text-decoration:none;font-size:16px;line-height:1.15}
.menu a:hover{background:#136f9a}
.menu a.active{background:#0f6c98;font-weight:700}
.menu ul ul a{padding:11px 23px 11px 38px;font-size:14.5px;border-top-color:#ffffff26}
.menu li ul{display:none}
.menu li.open ul{display:block}
.indhold{flex:1 1 auto;min-width:0;padding:34px 40px 70px}
.logo{display:block;width:218px;height:auto;margin:0 -24px 34px auto}
.doc[hidden]{display:none}
.doc h1{margin:96px 0 30px;color:#187dab;font:92px/1 "Bebas Neue","Arial Narrow",Impact,sans-serif;font-weight:400;letter-spacing:.5px;overflow-wrap:anywhere}
.doc h2{margin:6px 0 16px;font-size:22px;line-height:1.25}
.doc h3{margin:30px 0 8px;font-size:19px}
.doc h4{margin:20px 0 4px;font-size:17px}
.doc p{margin:0 0 14px}
.doc.forside{padding-left:60px}
.doc.forside p{margin:0 0 22px;font-size:18px}
.note{background:#d0e5f0;padding:15px;margin:26px 0 0}
.note p:last-child{margin:0}
table{border-collapse:collapse;margin:0 0 18px;max-width:100%}
td,th{border:1px solid #9aa7b0;padding:6px 9px;vertical-align:top;text-align:left}
.side{display:block;width:100%;height:auto;margin:0 0 14px;border:1px solid #d5d9dd;background:#fff}
video{display:block;width:100%;max-height:70vh;background:#000;margin:0 0 14px}
figure{margin:0 0 18px}
figure img{display:block;max-width:100%;height:auto}
.pdf{display:inline-block;margin:0 0 16px;color:#187dab;font-size:15px}
@media(max-width:820px){.skabelon{display:block;margin:0}.institution{font-size:56px}.designation{padding-bottom:18px}.indhold{padding:22px 18px 50px}.doc h1{margin-top:40px;font-size:64px}.doc.forside{padding-left:0}}
'''
# The type of the ministry's 2026 edition, measured on its own stylesheet: the system font at 16/24, black headings
# (28 and 22), the front page's title in Bebas Neue at 90 with 18/28 text, and the menu's and tables' spacing.
STYLE += '''
body{color:#000;font:16px/24px -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Oxygen,Ubuntu,Cantarell,"Open Sans","Helvetica Neue",sans-serif}
.menu a{padding:20px 23px;font-size:16px;line-height:normal}
.menu ul ul a{padding:11px 5px 11px 37px;font-size:16px;border-top:0}
.menu ul ul a.active:before{content:"\\2013  "}
.indhold{padding:50px 40px 100px}
.menu{background-size:800px}
.designation{padding-bottom:53px}
.logo{margin:-15px -24px 113px auto}
.doc h1{margin:0 0 19px;color:#000;font-family:inherit;font-size:28px;font-weight:700;line-height:1.25;letter-spacing:0;text-transform:none}
.doc h2{margin:18px 0 12px;color:#000;font-size:22px;line-height:1.3}
.doc h3{margin:18px 0 10px;color:#000;font-size:18.72px}
.doc h4{margin:16px 0 6px;color:#000;font-size:16px}
.doc p{margin:0 0 16px;font-size:16px;line-height:24px}
.doc ul,.doc ol{line-height:24px}
.doc li{margin-bottom:5px}
.doc th,.doc td{padding:7px;line-height:22px}
.pdf{font-size:16px}
.doc.forside{padding:0 140px 0 60px}
.doc.forside h1{margin:25px 0 28px;overflow-wrap:normal;color:#177EAB;font:300 90px/1 "Bebas Neue","Arial Narrow",Impact,sans-serif;letter-spacing:0;text-transform:uppercase}
.doc.forside p{margin:0 0 22px;font-size:18px;line-height:28px}
@media(max-width:820px){.indhold{padding:22px 18px 50px}.doc.forside{padding:0}.doc.forside h1{margin-top:30px;font-size:64px}}
'''
SCRIPT = '''
(function(){
 function show(id){
  var docs=document.querySelectorAll('.doc'),links=document.querySelectorAll('.menu a'),i;
  for(i=0;i<docs.length;i++)docs[i].hidden=docs[i].id!==id;
  for(i=0;i<links.length;i++)links[i].classList.toggle('active',links[i].getAttribute('data-doc')===id);
  // A group's own pages are only listed while the group or one of them is shown, as in the ministry's editions.
  var groups=document.querySelectorAll('.menu>ul>li');
  for(i=0;i<groups.length;i++)groups[i].classList.toggle('open',!!groups[i].querySelector('a.active'));
  var films=document.querySelectorAll('video');for(i=0;i<films.length;i++)films[i].pause();
  window.scrollTo(0,0);
 }
 document.addEventListener('click',function(event){
  var link=event.target.closest&&event.target.closest('a[data-doc]');if(!link)return;
  event.preventDefault();show(link.getAttribute('data-doc'));
 });
})();
'''


def _slug(text, taken):
    """A short file-safe name; a name used before gets a number."""
    base = re.sub(r'[^a-z0-9]+', '-', str(text).lower().replace('æ', 'ae').replace('ø', 'oe').replace('å', 'aa')).strip('-')[:40] or 'fil'
    name, number = base, 2
    while name in taken:
        name, number = f'{base}-{number}', number + 1
    taken.add(name)
    return name


def _runs_html(paragraph):
    parts = []
    # A title that is a link in the Word file ("Tekst 1: Liv Duvå: Ned fra himlen") is text here too.
    runs = [run for item in paragraph.iter_inner_content() for run in (item.runs if hasattr(item, 'runs') else [item])]
    for run in runs:
        text = html.escape(run.text.replace('\t', ' '))
        if not text:
            continue
        if run.italic:
            text = f'<em>{text}</em>'
        if run.bold:
            text = f'<strong>{text}</strong>'
        parts.append(text)
    return ''.join(parts) or html.escape(paragraph.text.replace('\t', ' '))


def docx_html(path):
    """The set's Word file as plain HTML: headings, paragraphs and tables in their order.
    The title lines (they are on the front page) and the worksheet's own lines are left out."""
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    from lectio_core.foundation.archives import checked_office_zip
    with checked_office_zip(path):pass  # the same checks as every Office file
    document = docx.Document(str(path))
    parts = []
    for child in document.element.body.iterchildren():
        tag = child.tag.rsplit('}', 1)[-1]
        if tag == 'p':
            paragraph = Paragraph(child, document)
            text, style = paragraph.text.strip(), (paragraph.style.name if paragraph.style is not None else '')
            if not text or style in ('Title', 'Subtitle') or WORKSHEET_LINE.match(text):
                continue
            if style.startswith('Heading'):
                level = 'h3' if style.endswith('1') else 'h4'
                parts.append(f'<{level}>{html.escape(text)}</{level}>')
            else:
                parts.append(f'<p>{_runs_html(paragraph)}</p>')
        elif tag == 'tbl':
            table = Table(child, document)
            rows = [[html.escape(cell.text.strip()).replace('\n', '<br>') for cell in row.cells] for row in table.rows]
            # An answer field is an empty table: it belongs to the worksheet, not to the set.
            if any(cell for row in rows for cell in row):
                parts.append('<table>' + ''.join('<tr>' + ''.join(f'<td>{cell}</td>' for cell in row) + '</tr>' for row in rows) + '</table>')
    return ''.join(parts)


def render_pages(pdf, folder, renderer=RENDERER):
    """The PDF's pages as pictures in the folder, in page order (their file names)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    result = subprocess.run([str(renderer), str(pdf), str(folder), f'--long-edge={PAGE_LONG_EDGE}'],
                            check=True, capture_output=True, text=True, timeout=300)
    pages = sorted(json.loads(result.stdout)['slides'], key=lambda page: page['page'])
    return [Path(page['image_path']).name for page in pages]


def _track(exam_set, subject):
    text = ' '.join([str(exam_set.get('code', '')), str(exam_set.get('label', '')), subject]).lower()
    for key, names in TRACKS.items():
        if re.search(rf'\b{key}', text):
            return names
    return TRACKS['hhx']


def _link(source, target):
    """A film is not copied: the page's file is the same file on the disk as the set's own."""
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)


LOGO = 'uvm_logo_stuk.svg'


def template_assets(root):
    """The font, the menu's pattern and the ministry's logo, from a 2026 edition already on this Mac.
    Without one the page uses its fallbacks and has no logo."""
    for font in sorted(Path(root, 'web').glob('*/assets/fonts/BebasNeue-Regular.ttf')):
        assets = font.parents[1]
        # A page built here is no source: it only has what an earlier build could borrow.
        if is_built(root, assets.parent.name):
            continue
        return [path for path in (font, assets / 'images' / 'background_pattern.svg', assets / 'images' / LOGO) if path.is_file()]
    return []


def build_web_copy(root, subject, exam_set, renderer=RENDERER, render=render_pages):
    """Builds the prøvevisning of one set and puts it in Eksamen/web/<set id>/. Returns the number of pages in its menu."""
    root = Path(root)
    target = web_root(root, exam_set['id'])
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='.ny-', dir=target.parent))
    taken, esc = set(), html.escape
    try:
        assets = template_assets(root)
        for asset in assets:
            destination = staging / 'assets' / asset.parent.name / asset.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(asset, destination)
        files = [dict(item, source=root / item['path']) for item in exam_set.get('files', []) if (root / item['path']).is_file()]
        main = [item for item in files if item.get('group') == 'Opgavesæt']
        word = next((item for item in main if item['kind'] == 'word'), None)
        pdf = next((item for item in main if item['kind'] == 'pdf'), None)
        extras = [item for item in files if item not in main]

        def pages_html(item):
            name = _slug(item['title'], taken)
            images = render(item['source'], staging / 'sider' / name, renderer)
            copy = staging / 'filer' / (name + '.pdf')
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item['source'], copy)
            link = f'<a class="pdf" href="filer/{name}.pdf">Åbn som PDF</a>'
            return link + ''.join(f'<img class="side" src="sider/{name}/{image}" alt="Side {number}" loading="lazy">'
                                  for number, image in enumerate(images, 1))

        def extra_html(item):
            if item['kind'] == 'pdf':
                return pages_html(item)
            name = _slug(item['title'], taken) + item['source'].suffix.lower()
            _link(item['source'], staging / 'filer' / name)
            if item['kind'] == 'video':
                return f'<video controls preload="metadata" src="filer/{name}"></video>'
            if item['kind'] == 'audio':
                return f'<audio controls src="filer/{name}"></audio>'
            if item['kind'] == 'image':
                return f'<figure><img src="filer/{name}" alt="{esc(item["title"])}"></figure>'
            return f'<a class="pdf" href="filer/{name}">Åbn {esc(item["title"])}</a>'

        documents = []  # (id, menu title, parent id, html)
        institution, designation = _track(exam_set, subject)
        named = exam_set['title'] if not re.match(r'^(skriftlig|mundtlig) eksamen$', exam_set['title'], re.I) else ''
        front = [f'<h1>{esc(subject)}</h1>', f'<p>{esc(exam_set.get("date", ""))}</p>' if exam_set.get('date') else '',
                 f'<p>EMNE: {esc(named)}</p>' if named else '', f'<p>{esc(exam_set.get("label", ""))}</p>' if exam_set.get('label') else '']
        notes = ''.join(f'<p>{esc(note)}</p>' for note in exam_set.get('notes') or [])
        documents.append(('forside', 'Forside', '', ''.join(front) + (f'<div class="note">{notes}</div>' if notes else '')))
        tasks = docx_html(word['source']) if word else ''
        if tasks:
            documents.append(('opgaver', 'Opgaver', '', '<h2>Opgaver</h2>' + tasks))
        groups = {}
        for item in extras:
            groups.setdefault(item.get('group') or 'Bilag', []).append(item)
        # "Tekst 2" is a film and "Tekst 3" a PDF: the texts stand together in their own order, whatever kind they are.
        texts = sorted((item for item in extras if re.match(r'^tekst\s+\d+', item['title'], re.I)),
                       key=lambda item: int(re.match(r'^tekst\s+(\d+)', item['title'], re.I)[1]))
        if texts:
            groups = {'Tekster': texts, **{name: [item for item in items if item not in texts] for name, items in groups.items()}}
        for group, items in groups.items():
            if not items:
                continue
            parent = _slug(group, taken)
            documents.append((parent, group, '', f'<h2>{esc(group)}</h2>' + ''.join(f'<p><a href="#" data-doc="{parent}-{index}">{esc(item["title"])}</a></p>'
                                                                               for index, item in enumerate(items))))
            for index, item in enumerate(items):
                documents.append((f'{parent}-{index}', item['title'], parent, f'<h2>{esc(item["title"])}</h2>' + extra_html(item)))
        if pdf:
            title = 'Hele sættet' if tasks else 'Dokument'
            documents.append(('saet', title, '', f'<h2>{esc(title)}</h2>' + pages_html(pdf)))

        menu, index = [], 0
        while index < len(documents):
            ident, title, parent, _ = documents[index]
            children = [item for item in documents if item[2] == ident]
            inner = ''.join(f'<li><a href="#" data-doc="{child[0]}">{esc(child[1])}</a></li>' for child in children)
            menu.append(f'<li><a href="#" data-doc="{ident}"{" class=\"active\"" if ident == "forside" else ""}>{esc(title)}</a>'
                        + (f'<ul>{inner}</ul>' if inner else '') + '</li>')
            index += 1 + len(children)
        body = ''.join(f'<section class="doc{" forside" if ident == "forside" else ""}" id="{ident}"{"" if ident == "forside" else " hidden"}>{content}</section>'
                       for ident, _, _, content in documents)
        # The set is the ministry's, so its logo stands where the 2026 editions have it.
        logo = f'<img class="logo" src="assets/images/{LOGO}" alt="">' if any(asset.name == LOGO for asset in assets) else ''
        page = (f'<!DOCTYPE html><html lang="da"><head><meta charset="utf-8"><meta name="generator" content="{GENERATOR}">'
                f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(exam_set.get("code") or exam_set["title"])}</title>'
                f'<style>{STYLE}</style></head><body><div class="skabelon"><nav class="menu"><span class="institution">{esc(institution)}</span>'
                f'<span class="designation">{esc(designation)}</span><ul>{"".join(menu)}</ul></nav><main class="indhold">{logo}{body}</main></div>'
                f'<script>{SCRIPT}</script></body></html>')
        (staging / 'index.html').write_text(page, encoding='utf-8')
        old = target.with_name('.gammel-' + exam_set['id'])
        if target.exists():
            shutil.rmtree(old, ignore_errors=True)
            target.rename(old)
        staging.rename(target)
        shutil.rmtree(old, ignore_errors=True)
        return len(documents)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def is_built(root, set_id):
    """Whether the set's web version is one built here (and not the ministry's own)."""
    try:
        with (web_root(root, set_id) / 'index.html').open(encoding='utf-8', errors='replace') as page:
            return f'content="{GENERATOR}"' in page.read(600)
    except (OSError, ValueError):
        return False


def build_missing(root, renderer=RENDERER, progress=print):
    """Builds a prøvevisning for every exam set without the ministry's web version; a page built earlier is built again."""
    root = Path(root)
    catalogue = json.loads((root / 'katalog.json').read_text(encoding='utf-8'))
    built = []
    for subject in catalogue.get('subjects', []):
        for exam_set in subject.get('sets', []):
            page = web_root(root, exam_set['id']) / 'index.html'
            if page.is_file() and not is_built(root, exam_set['id']):
                continue
            try:
                count = build_web_copy(root, subject['name'], exam_set, renderer)
                built.append(exam_set['id'])
                progress(f"{subject['name']} · {exam_set['title']} ({exam_set.get('year', '')}): {count} sider i menuen")
            except Exception as error:
                progress(f"{subject['name']} · {exam_set['title']}: kunne ikke bygges ({error})")
    return built


def main():
    from lectio_core.exams.exam_library import default_root
    parser = argparse.ArgumentParser(description='Byg en prøvevisning til de eksamenssæt, der ikke har ministeriets webudgave.')
    parser.add_argument('--root', default=str(default_root()))
    args = parser.parse_args()
    print(len(build_missing(args.root)), 'sæt bygget')


if __name__ == '__main__':
    main()
