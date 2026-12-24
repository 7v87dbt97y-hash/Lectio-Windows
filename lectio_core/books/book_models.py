"""The book's own template for a model the task asks for, filled in and put into the answer.

A book page offers its models as Word files ("Hent skabelon, kommunikationsmodel", "Skabelon: SWOT-opstilling").
When a task names such a model ("Opgave 22.1: Den forenklede kommunikationsmodel i praksis"), the answer shows the
model first and the written analysis under it, in this order of preference:

1. the editable template: the file is fetched, shown to the model with the sheet marks of sheet_fill (L1, T1.3 …),
   filled in from the model's ```lectio-skabelon``` block and put into the answer as real Word tables and shapes;
2. the book's picture of the model (the page's own illustration), when there is no template that can be filled in,
   or the block for it did not pass the check.

A model the book has no template for is still shown (found 14/12: "Argumentér for, hvilke forhold i den udvidede
kommunikationsmodel …" was answered without the model): the book's own figure of it ("Illustration 23.2: Den udvidede kommunikationsmodel")
is found by its caption on the pages read for the lesson, the sections looked up for the task and the other saved
pages of the same book (model_figures). A task can name several models; each stands under the question that names it.

Both ride on the drawn figures' way into the document (drawn_figures.add_drawn_figures): the block is replaced by a
caption line, and the model stands above that line in every file the answer is written to.
"""
import copy
import hashlib
import html as html_text
import json
import os
import re
import threading
import unicodedata
import zipfile
from pathlib import Path

FENCE = 'lectio-skabelon'
MAX_BYTES = 5_000_000
_BLOCK = re.compile(r'```[ \t]*' + FENCE + r'[^\n]*\n(.*?)(?:\n[ \t]*```|(?<=\})[ \t]*```(?=\s|\Z)|\Z)', re.S)  # the end mark on a line of its own, or right after the last "}"
_LINK = re.compile(r'<a\b[^>]*\bhref="([^"]+)"[^>]*>(.*?)</a>', re.S | re.I)
_TAG = re.compile(r'<[^>]+>')
# Words that say "this is a template" or shape a model's name, not which model it is.
_GENERIC = {'skabelon', 'skabeloner', 'skabelonen', 'hent', 'til', 'af', 'for', 'en', 'et', 'den', 'det', 'at', 'i', 'og',
            'word', 'format', 'wordformat', 'model', 'modellen', 'analyse', 'analysen', 'opstilling', 'excelfil',
            'interaktiv', 'the', 'of', 'template', 'elementer'}
_SUFFIX = re.compile(r'(?:modellen|modeller|model|analysen|analyse|opstillingen|opstilling)$')
R_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
W_NS = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'


def _plain(text):
    text = unicodedata.normalize('NFC', html_text.unescape(_TAG.sub(' ', str(text or ''))))
    return ' '.join(text.split())


def _fold(text):
    return re.sub(r'[^0-9a-zæøåáéíóúñü]+', ' ', _plain(text).casefold()).strip()


def model_keys(name):
    """The words that say which model a template is: "Skabelon: SWOT-opstilling" -> ['swot'],
    "kommunikationsmodel" -> ['kommunikations'], "Porters 5 Forces" -> ['porters', 'forces']."""
    keys = []
    for word in _fold(name).split():
        if word in _GENERIC or word.isdigit():
            continue
        stem = _SUFFIX.sub('', word)
        word = stem if len(stem) >= 4 else word
        if len(word) >= 4 and word not in _GENERIC and word not in keys:
            keys.append(word)
    return keys


def page_templates(page_html):
    """[dict(name, url)] for the Word templates a read book page links to.

    A link is a template when its file is a .docx and "skabelon" stands in the link, right before it
    ("Hent skabelon, <a>kommunikationsmodel</a>") or in the file's address (…/skabeloner/…)."""
    found, seen = [], set()
    text = str(page_html or '')
    for match in _LINK.finditer(text):
        url = html_text.unescape(match[1]).strip()
        if not re.search(r'(?i)\.docx(?:$|[?#])', url) or url in seen:
            continue
        label = _plain(match[2])
        before = _plain(text[max(0, match.start() - 160):match.start()])[-60:]
        if not re.search(r'(?i)skabelon', label + ' ' + before + ' ' + url):
            continue
        name = re.sub(r'(?i)^\s*(?:hent\s+)?skabelon(?:en)?\s*(?:til|:|,)?\s*', '', label).strip() or label
        name = re.sub(r'(?i)\s*\((?:word|excel)[- ]?format\)\s*$', '', name).strip()
        if not model_keys(name):
            continue
        seen.add(url)
        found.append(dict(name=name[:1].upper() + name[1:], url=url))
    return found


def lesson_templates(sources, views):
    """The templates on the book pages read for this lesson (each source's saved page view), in reading order."""
    found, seen = [], set()
    for source in sources or []:
        view = str(source.get('book_view') or '')
        if not re.fullmatch(r'[0-9a-f]{16,64}', view) or view in seen:
            continue
        seen.add(view)
        try:
            page = json.loads((Path(views) / (view + '.json')).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        for template in page_templates(page.get('html')):
            if template['url'] not in {t['url'] for t in found}:
                found.append(dict(template, page=str(page.get('title') or source.get('title') or '')))
    return found


def template_for_task(task, templates):
    """The template whose model the task names in its title or text, or None. Every word of the model's name must
    stand in the task; of several, the one with the longest name wins ("Værdikæde for en servicevirksomhed")."""
    said = _fold(str(task.get('title') or '') + ' ' + str(task.get('text') or ''))
    best, weight = None, 0
    for template in templates or []:
        keys = model_keys(template['name'])
        if keys and all(key in said for key in keys) and sum(map(len, keys)) > weight:
            best, weight = template, sum(map(len, keys))
    return best


def fetch_template(url, folder, opener=None):
    """The template file saved in folder (named by its address), or None. Only a book host over https is asked,
    without cookies; what comes back must be a Word file of a sane size."""
    from lectio_core.books.book_hosts import is_book_url
    if not str(url).startswith('https://') or not is_book_url(url):
        return None
    folder = Path(folder)
    path = folder / (hashlib.sha256(str(url).encode()).hexdigest()[:24] + '.docx')
    if path.is_file() and path.stat().st_size:
        return path
    try:
        if opener is None:
            import urllib.error
            import urllib.request

            class BookRedirects(urllib.request.HTTPRedirectHandler):
                # A redirect is followed only to another book host over https (urlopen followed any).
                def redirect_request(self, req, fp, code, msg, headers, newurl):
                    if not str(newurl).startswith('https://') or not is_book_url(newurl):
                        raise urllib.error.HTTPError(newurl, code, 'not a book host', headers, fp)
                    return super().redirect_request(req, fp, code, msg, headers, newurl)
            request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.build_opener(BookRedirects).open(request, timeout=30) as reply:
                data = reply.read(MAX_BYTES + 1)
        else:
            data = opener(url)
        if not data or len(data) > MAX_BYTES or not data.startswith(b'PK'):
            return None
        import os
        import tempfile
        from lectio_core.foundation.archives import checked_office_zip
        folder.mkdir(parents=True, exist_ok=True)
        # A file of its own (two lessons can fetch the same template at once), checked like every Office file.
        descriptor, temporary = tempfile.mkstemp(dir=folder, suffix='.tmp')
        try:
            with os.fdopen(descriptor, 'wb') as handle:
                handle.write(data)
            with checked_office_zip(temporary) as archive:
                if 'word/document.xml' not in archive.namelist():
                    raise ValueError('not a Word file')
            os.replace(temporary, path)
        finally:
            Path(temporary).unlink(missing_ok=True)
        return path
    except Exception:
        return None  # the temporary file of its own is removed above, whatever failed


def _fields(slots):
    """The marks a student writes at: the table's cells, empty or labelled. A sheet without a table has none."""
    return [slot for slot in slots if slot.get('place') and (slot['kind'] == 'celle' or len(slot.get('text', '').split()) <= 6)]


def _figure_source(keys, sources):
    """The read figure that shows the model: its title names it ("Illustration 22.1: Forenklet kommunikationsmodel")."""
    for source in sources or []:
        path = str(source.get('figure_path') or '')
        if path and Path(path).is_file() and all(key in _fold(source.get('title')) for key in keys):
            return source
    return None


# A figure the book has numbered and named: "Illustration 23.2: Den udvidede kommunikationsmodel", "Figur 21.10 Porters …".
_NUMBERED = re.compile(r'(?i)^(?:illustration|figur|figure|model)\s+\d+(?:[.,]\d+)*[a-z]?\s*[:.–—-]?\s*(.*)$')
# Names of things one analyses with: a figure called so is a model, found by its key words alone.
_MODEL_WORD = r'(?:model|analyse|matri[xc]|opsamling|opstilling|tragt|kurve|trappe|pyramide|kæde|strategi|cirkel|hjul|diagram|kompas|forces|mix)'
_LATEX = re.compile(r'^\s*\\|\\(?:frac|displaystyle|text|cdot|sqrt)\b')
MAX_TASK_FIGURES = 8
_SAVED = {}  # {folder: {page file: (its time and size, its figures)}}
_SAVED_LOCK = threading.Lock()


def page_models(view, folder):
    """[dict(name, caption, path, page, url)] for the numbered, named figures of a saved book page whose picture file
    is there. A photo ("Et stort billboard i New York"), a formula set as a picture and a figure without a name
    ("Figur 6.4") are none."""
    found = []
    if not isinstance(view, dict):
        return found
    for image in view.get('images') or []:
        if not isinstance(image, dict) or not re.fullmatch(r'[0-9a-f]{64}\.(?:png|jpe?g|gif|webp)', str(image.get('path') or '')):
            continue
        caption = _plain(image.get('caption'))
        match = _NUMBERED.match(caption)
        name = match[1].strip(' .:') if match else ''
        if not name or _LATEX.search(name) or not figure_keys(name):
            continue
        found.append(dict(name=name, caption=caption, path=str(Path(folder) / image['path']),
                          page=str(view.get('title') or ''), url=str(view.get('url') or '')))
    from lectio_core.books.model_tables import table_models
    return found + table_models(view, folder)


def _host(url):
    from urllib.parse import urlsplit
    return urlsplit(str(url or '')).netloc.casefold()


def saved_models(views):
    """The numbered figures of every saved book page. A page is read again only when its own file has changed: all of
    them were, for each new page, which took the server 2 to 7 seconds every time an answer was made."""
    views, files = Path(views), {}
    try:
        for entry in os.scandir(views):
            if entry.name.endswith('.json') and entry.is_file():
                files[entry.name] = (entry.stat().st_mtime_ns, entry.stat().st_size)
    except OSError:
        if not files:
            return []  # no book page saved yet
    with _SAVED_LOCK:
        known, pages = _SAVED.get(str(views)) or {}, {}
        for name in sorted(files):
            page = known.get(name)
            if page is None or page[0] != files[name]:
                try:
                    page = (files[name], page_models(json.loads((views / name).read_text(encoding='utf-8')), views))
                except (OSError, ValueError):
                    continue
            pages[name] = page
        _SAVED.clear()
        _SAVED[str(views)] = pages
    return [row for _, rows in pages.values() for row in rows]


def lesson_models(sources, views):
    """(near, far): the figures on the pages read for this lesson, its looked-up book sections included, in reading
    order, and the figures on the other saved pages of the same books."""
    urls = [str(s.get('url') or '') for s in sources or [] if s.get('url') and not s.get('error')]
    from lectio_core.books.book_hosts import is_book_url
    hosts = {_host(url) for url in urls if is_book_url(url)} - {''}
    rows = [row for row in saved_models(views) if _host(row['url']) in hosts]
    place = {url: index for index, url in reversed(list(enumerate(urls)))}
    near = sorted((row for row in rows if row['url'] in place), key=lambda row: place[row['url']])
    return near, [row for row in rows if row['url'] not in place]


def _acronyms(name):
    """The model's short name in capitals, which model_keys leaves out when it is short: "PLC-kurven" -> ['plc']."""
    return [word.casefold() for word in re.findall(r'[A-ZÆØÅ]{3,}(?![a-zæøå])', _plain(name))]


def figure_keys(name):
    """The words a figure's model is known by: its acronyms and model_keys' words."""
    return list(dict.fromkeys(_acronyms(name) + model_keys(name)))


def _names_model(name, said, near):
    """True when the task's text (folded) names the figure. A model ("SWOT-analyse", "Omverdensmodellen") is named by
    its key words; another figure only by its whole name, and only from a page read for the lesson."""
    folded = _fold(name)
    keys = figure_keys(name)
    if not keys:
        return False
    if not re.search(_MODEL_WORD, folded):
        phrase = re.sub(r'^(?:den|det|de|en|et)\s+', '', folded)
        return bool(near and len(phrase) >= 6 and ' ' + phrase in ' ' + said)
    short = set(_acronyms(name))
    # An acronym stands as a word of its own (SWOT, AIDA, PLC); "plc" inside another word is not it.
    whole = lambda key: bool(re.search(r'(?<![a-zæøå0-9])' + re.escape(key) + r'(?![a-zæøå0-9])', said))
    if short:
        return all(whole(key) if key in short else key in said for key in keys)
    if len(keys) > 1:
        return all(key in said for key in keys)
    key = keys[0]
    if key in folded.split() and re.search(_MODEL_WORD, key):
        # The whole word is the model's name ("Konverteringstragten"): with or without its ending.
        return (re.sub(r'(?:en|et|n)$', '', key) if len(key) >= 8 else key) in said
    # "Omverdensmodellen" -> "omverdens", "Den interne analyse" -> "interne": the word has to go on as the model
    # ("omverdensmodel", "interne analyse"); "kommunikationsbarrierer" and "interne forhold" name no model.
    return bool(re.search(re.escape(key) + r'[a-zæøå]*[ -]?' + _MODEL_WORD, said))


def figures_for_task(task, near, far=(), limit=MAX_TASK_FIGURES):
    """The book figures of the models the task names in its title or text, the lesson's own pages first. Of two
    figures of one model the one with the fullest name the task says wins ("… med kommunikationskanaler")."""
    said = _fold(str(task.get('title') or '') + ' ' + str(task.get('text') or '') + ' ' + str(task.get('selected_model_text') or ''))
    hits = []
    for close, rows in ((True, near), (False, far)):
        for row in rows or []:
            keys = frozenset(figure_keys(row['name']))
            if any(keys == other for other, _ in hits) or not _names_model(row['name'], said, close):
                continue
            hits.append((keys, row))
    kept = [row for keys, row in hits if not any(keys < other for other, _ in hits)]
    return kept[:limit]


def attach_model_figures(sources, views):
    """Each task gets model_figures: the book's figures of the models it names (id M1 …, name, caption, path, page),
    without the model its template or first figure already shows. A task with the teacher's own sheet is left alone.
    Returns the figures, so their pictures can be shown to the model too."""
    near, far = lesson_models(sources, views)
    previous = {(id(task), figure['path']): figure['id'] for task in sources or [] for figure in task.get('model_figures') or []}
    given, number = [], max((int(mark[1:]) for mark in previous.values() if re.fullmatch(r'M\d+', mark)), default=0)
    for task in [s for s in sources or [] if s.get('source_kind') in ('opgave', 'case') and not s.get('error')]:
        task.pop('model_figures', None)
        if task.get('teacher_sheet') or not (near or far):
            continue
        shown = task.get('model_template') or task.get('model_figure')
        covered = set(figure_keys(shown['name'])) if shown else None
        figures = []
        for row in figures_for_task(task, near, far):
            if covered is not None and (set(figure_keys(row['name'])) <= covered or covered <= set(figure_keys(row['name']))):
                continue
            if not Path(row['path']).is_file():
                from lectio_core.books.model_tables import render_table
                try:
                    ready = render_table(row)
                except Exception:
                    ready = False
                if not ready:
                    continue
            mark = previous.get((id(task), row['path']))
            if not mark:
                number += 1
                mark = 'M' + str(number)
            figures.append(dict(id=mark, name=row['name'], caption=row['caption'], path=row['path'], page=row['page']))
        if figures:
            task['model_figures'] = figures
            given += figures
    return given


def attach_model_templates(sources, views, cache, fetch=fetch_template):
    """Each task that names a model the lesson's book pages have a template for gets model_template: its mark (S1 …),
    name, file and, when the book's picture of the model was read, that figure as the second choice. A task with
    only the picture gets model_figure. Returns the tasks that got either. A task with the teacher's own sheet is
    left alone: the teacher's document decides there."""
    from lectio_core.worksheets.sheet_fill import sheet_slots, file_digest
    templates = lesson_templates(sources, views)
    tasks, number = [], 0
    for task in [s for s in sources or [] if s.get('source_kind') in ('opgave', 'case') and not s.get('error')]:
        if task.get('teacher_sheet') or task.get('model_template') or task.get('model_figure'):
            continue
        template = template_for_task(task, templates)
        if not template:
            continue
        keys = model_keys(template['name'])
        figure = _figure_source(keys, sources)
        picture = dict(id=str(figure.get('id') or ''), path=str(figure['figure_path']), title=str(figure.get('title') or '')) if figure else None
        path = fetch(template['url'], cache)
        slots = []
        if path:
            try:
                slots = sheet_slots(path)
            except Exception:
                slots = []
        number += 1
        if path and _fields(slots) and embeddable(path):
            task['model_template'] = dict(id='S' + str(number), name=template['name'], url=template['url'], file=Path(path).name,
                                          path=str(path), digest=file_digest(path), figure=picture)
        elif picture:
            task['model_figure'] = dict(id='S' + str(number), name=template['name'], **{'figure': picture})
        else:
            number -= 1
            continue
        tasks.append(task)
    return tasks


RULE = '''BOGENS MODEL I SVARET (fast regel, går forud for andre regler om tabeller, figurer og længde):
Opgaven nedenfor beder om en model, som bogen selv har en skabelon eller figur til. Opgavens egne spørgsmålslinjer bevares præcis som ellers, hver linje ordret som overskrift med sit svar under sig, og opgavens titel skrives kun én gang. Blokken står som det første i svaret under den spørgsmålslinje, der beder om modellen (den linje, der nævner den); har opgaven ingen spørgsmålslinjer, står den først under opgavens overskrift. Den skriftlige forklaring eller analyse ud fra modellen følger lige under blokken, under samme linje. Appen sætter selv bogens redigerbare skabelon ind, udfyldt med blokkens indhold, eller bogens figur.
- Skabelon: blokken nævner kun de felter, der skal udfyldes. L-mærker er felter med en betegnelse ({"svar": "…"} skrives under betegnelsen), T-mærker er tomme celler ({"celle": "…"}). Titel og faste tekster udelades. Hvert felt får korte stikord om netop denne opgaves case (højst ca. 25 ord; flere linjer adskilles med \\n), ikke hele forklaringen: den står i teksten under modellen. Hvert mærke står højst én gang.
- Figur: blokken er kun {"figur": "<id>"}. Forklar og argumentér ud fra figurens egne dele (dens felter og begreber, med bogens ord for dem), så svaret tydeligt bygger på modellen, som den ser ud i bogen.
- Nævner opgaven flere modeller, får hver model sin egen blok under den spørgsmålslinje, der nævner den. Hver model sættes kun ind én gang i opgaven.
- Gentag ikke modellen som tabel eller punktliste i teksten, og skriv ikke modellens navn som ekstra overskrift. Blokken tæller ikke med i svarets længde og skal være gyldig JSON.'''


def model_instructions(sources):
    """The rule and each task's template with its marks (or its figure), for the prompt; '' when no task has one."""
    from lectio_core.worksheets.sheet_fill import sheet_slots, sheet_view
    parts = []
    for task in sources or []:
        template, figure = task.get('model_template'), task.get('model_figure')
        title = str(task.get('title') or '')
        if template:
            try:
                slots = sheet_slots(template['path'])
            except Exception:
                continue
            example = {'skabelon': template['id']}
            for slot in _fields(slots)[:2]:
                example[slot['id']] = {'celle': '…'} if slot['kind'] == 'celle' else {'svar': '…'}
            parts.append('SKABELON ' + template['id'] + ' – modellen »' + template['name'] + '« til opgaven "' + title + '":\n'
                         + sheet_view(slots) + '\nBlokkens form:\n```' + FENCE + '\n' + json.dumps(example, ensure_ascii=False) + '\n```')
        elif figure:
            parts.append('FIGUR – modellen »' + figure['name'] + '« til opgaven "' + title + '" (' + figure['figure']['title'] + '):\n```'
                         + FENCE + '\n' + json.dumps({'figur': figure['figure']['id']}, ensure_ascii=False) + '\n```')
        for extra in task.get('model_figures') or []:
            parts.append('FIGUR ' + extra['id'] + ' – modellen »' + extra['name'] + '« til opgaven "' + title + '" (bogens ' + extra['caption']
                         + (', vedhæftet som billede' if extra.get('seen') else '') + '):\n```' + FENCE + '\n' + json.dumps({'figur': extra['id']}, ensure_ascii=False) + '\n```')
    return ('\n\n' + RULE + '\n\n' + '\n\n'.join(parts) + '\n') if parts else ''


def _caption(name):
    return 'Model: ' + str(name).strip()


def _figure_caption(name):
    """A model is called a model; another named figure of the book ("Fem forskellige markedsindtrængningsformer") a figure."""
    return ('Model: ' if re.search(_MODEL_WORD, _fold(name)) else 'Figur: ') + str(name).strip()


def _naming_heading(text, name, fallback):
    """The answer's heading that names the model (the question line that asks for it), else fallback."""
    keys = figure_keys(name)
    for heading in re.findall(r'(?m)^#{1,6}\s+(.+?)\s*$', text):
        heading = heading.replace('**', '').strip()
        if keys and all(key in _fold(heading) for key in keys) and _fold(heading) != _fold(fallback):
            return heading
    # An open question does not name the chosen model; its answer paragraph does.
    sections = list(re.finditer(r'(?m)^#{1,6}\s+(.+?)\s*$', text))
    for index, section in enumerate(sections):
        body = text[section.end():sections[index + 1].start() if index + 1 < len(sections) else len(text)]
        if _names_model(name, _fold(body), True):
            return section[1].replace('**', '').strip()
    return fallback


def _heading(text):
    headings = re.findall(r'(?m)^#{1,6}\s+(.+?)\s*$', text)
    return headings[-1].replace('**', '').strip() if headings else ''


def _owner(data, tasks):
    mark = str(data.get('skabelon') or data.get('ark') or '') if isinstance(data, dict) else ''
    named = [t for t in tasks if (t.get('model_template') or t.get('model_figure') or {}).get('id') == mark]
    if not named and isinstance(data, dict) and data.get('figur'):
        # A figure block carries the figure's own id: the task whose model that figure shows.
        shows = lambda t: ((t.get('model_figure') or {}).get('figure') or (t.get('model_template') or {}).get('figure') or {}).get('id')
        named = [t for t in tasks if shows(t) == str(data['figur'])]
    return named[0] if named else (tasks[0] if len(tasks) == 1 else None)


def take_model_templates(text, sources, gaps=None):
    """(models, text): every lectio-skabelon block is replaced by its caption line ("Model: Kommunikationsmodel").

    models go with the drawn figures (drawn_figures.add_drawn_figures): dict(caption, heading, path) for the book's
    picture, and with template=dict(path, actions) for the filled-in template. A block that does not pass falls
    back to the picture; without one it leaves no trace but a note in gaps. A task whose block the model left out
    still gets its picture, under the task's heading."""
    from lectio_core.worksheets.sheet_fill import sheet_slots, parse_block, check_fill, file_digest
    text = str(text or '')
    tasks = [s for s in sources or [] if s.get('model_template') or s.get('model_figure')]
    extra = {figure['id']: (figure, task) for task in sources or [] for figure in task.get('model_figures') or []}
    if not tasks and not extra:
        return [], text
    models, out, cursor, done, placed = [], [], 0, set(), set()
    for match in _BLOCK.finditer(text):
        out.append(text[cursor:match.start()])
        cursor = match.end()
        data, _ = parse_block(match[1])
        mark = str(data.get('figur') or '') if isinstance(data, dict) else ''
        if mark in extra:
            # One of the book's figures of a model the task names: it stands where its block stood, once.
            figure = extra[mark][0]
            if mark not in placed and Path(figure['path']).is_file():
                placed.add(mark)
                models.append(dict(caption=_figure_caption(figure['name']), path=figure['path'], heading=_heading(text[:match.start()])))
                out.append('*' + models[-1]['caption'] + '*\n')
            continue
        task = _owner(data, tasks)
        if task is None or id(task) in done:
            continue
        done.add(id(task))
        template, figure = task.get('model_template'), (task.get('model_figure') or {}).get('figure')
        name = (template or task.get('model_figure'))['name']
        entry = None
        figure = figure or (template or {}).get('figure')
        picture = figure['path'] if figure and Path(figure['path']).is_file() else ''
        if template and isinstance(data, dict) and 'figur' not in data:
            try:
                slots = sheet_slots(template['path']) if file_digest(template['path']) == template['digest'] else None
            except Exception:
                slots = None
            if slots:
                marks = {slot['id'] for slot in slots}
                fill = {key: value for key, value in data.items() if key in marks}
                # Only the fields are named in the block: every other mark stands untouched.
                actions, _, _ = check_fill(slots, dict({mark: '-' for mark in marks if mark not in fill}, **fill), name)
                actions = {mark: action for mark, action in actions.items() if action[0] in ('svar', 'celle')}
                if actions:
                    # The book's picture goes along: it stands in when the template cannot (drawn_figures._add_template).
                    entry = dict(caption=_caption(name), path=picture, heading=_heading(text[:match.start()]),
                                 template=dict(path=template['path'], actions=actions))
        if entry is None and figure and Path(figure['path']).is_file():
            entry = dict(caption=_caption(name), path=figure['path'], heading=_heading(text[:match.start()]))
        if entry is None:
            if gaps is not None:
                gaps.append(str(task.get('title') or 'Opgaven').strip() + ': modellen »' + name + '« kunne ikke sættes ind i besvarelsen. Udfyld bogens skabelon selv.')
            continue
        models.append(entry)
        out.append('*' + entry['caption'] + '*\n')
    out.append(text[cursor:])
    text = re.sub(r'\n{3,}', '\n\n', ''.join(out))
    for task in tasks:
        # The model left the block out: the book's picture still stands under the task's heading.
        figure = (task.get('model_figure') or {}).get('figure') or (task.get('model_template') or {}).get('figure')
        if id(task) not in done and figure and Path(figure['path']).is_file():
            name = (task.get('model_template') or task.get('model_figure'))['name']
            models.append(dict(caption=_caption(name), path=figure['path'], heading=str(task.get('title') or '')))
    for mark, (figure, task) in extra.items():
        # Left out by the model: the figure stands under the question that names it, else under the task's heading.
        # A presentation's preparation is no answer to a question: only the figures the writer chose belong in it
        # ("Strategi er / er ikke" stood over the terms of PBL 27.1, 22.12.2026).
        if not task.get('presentation_prep') and mark not in placed and Path(figure['path']).is_file():
            caption, title = _figure_caption(figure['name']), str(task.get('title') or '')
            heading = _naming_heading(text, figure['name'], title)
            models.append(dict(caption=caption, path=figure['path'], heading=heading))
            # Its caption line is written under that question, so the figure stands there in every file the answer
            # is written to (the task's own sheet too), as when the model places the block itself.
            line = re.search(r'(?m)^#{1,6}[ \t]+(?:\*\*)?' + re.escape(heading) + r'(?:\*\*)?[ \t]*$', text) if heading != title else None
            if line:
                text = text[:line.end()] + '\n\n*' + caption + '*\n' + text[line.end():]
    return models, text


def _body_parts(document):
    """The template's own content: its table(s) and shapes, without the title lines above them, empty lines around
    them and the page setup."""
    from docx.oxml.ns import qn
    parts = [child for child in document.element.body if child.tag != qn('w:sectPr')]
    holds = lambda node: node.tag == qn('w:tbl') or bool(node.xpath('.//w:drawing|.//w:pict'))
    first = next((index for index, node in enumerate(parts) if holds(node)), None)
    if first is None:
        return []
    last = max(index for index, node in enumerate(parts) if holds(node) or ''.join(node.xpath('.//w:t/text()')).strip())
    return parts[first:last + 1]


def embeddable(path):
    """True when the template's content can stand in another document: it has a table or shape, and nothing in it
    points to a file of its own (a picture, a link)."""
    try:
        from docx import Document
        parts = _body_parts(Document(str(path)))
    except Exception:
        return False
    return bool(parts) and not any(key.startswith('{' + R_NS + '}') for part in parts for node in part.iter() for key in node.attrib)


def _carry_table_styles(source, target, parts):
    """A table keeps its look: the table style it names is copied into the answer document when that has none of the name."""
    from docx.oxml.ns import qn
    have = {style.get(qn('w:styleId')) for style in target.styles.element.findall(qn('w:style'))}
    for part in parts:
        for node in part.iter(qn('w:tblStyle')):
            name = node.get(qn('w:val'))
            if name in have:
                continue
            style = next((s for s in source.styles.element.findall(qn('w:style')) if s.get(qn('w:styleId')) == name), None)
            if style is None:
                node.getparent().remove(node)
                continue
            clone = copy.deepcopy(style)
            for based in clone.findall(qn('w:basedOn')):
                if based.get(qn('w:val')) not in have:
                    clone.remove(based)
            target.styles.element.append(clone)
            have.add(name)


def add_filled_template(document, model, anchor, add_inline=None):
    """Put the filled-in template before anchor (a paragraph element of document); True when it stands there.

    The template is filled by sheet_fill.fill_document, then its tables and shapes are copied as they are: real,
    editable Word content. Paragraph styles the answer document does not have fall back to its normal text."""
    from docx.oxml.ns import qn
    from lectio_core.worksheets.sheet_fill import fill_document
    template = model['template']
    write = add_inline or (lambda paragraph, text: paragraph.add_run(text))
    filled = fill_document(template['path'], template['actions'], write)
    parts = [copy.deepcopy(part) for part in _body_parts(filled)]
    if not parts or any(key.startswith('{' + R_NS + '}') for part in parts for node in part.iter() for key in node.attrib):
        return False
    _carry_table_styles(filled, document, parts)
    names = {style.get(qn('w:styleId')) for style in document.styles.element.findall(qn('w:style'))}
    for part in parts:
        for node in list(part.iter(qn('w:pStyle'), qn('w:rStyle'))):
            if node.get(qn('w:val')) not in names:
                node.getparent().remove(node)
        anchor.addprevious(part)
    # Every drawing in a document has its own number: the copied shapes are numbered after the ones already there.
    used = [int(value) for value in document.element.body.xpath('.//wp:docPr/@id') if str(value).isdigit()]
    seen, following = set(), max(used, default=0)
    for node in document.element.body.xpath('.//wp:docPr'):
        if node.get('id') in seen:
            following += 1
            node.set('id', str(following))
        seen.add(node.get('id'))
    return True
