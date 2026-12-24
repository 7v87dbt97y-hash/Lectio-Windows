"""The book's own Word file for answering a task, put into the task setup as its skema.

A book exercise can say "Hent Word-fil til besvarelse af opgave 27.11." and link a Word file that holds the skema the
answer is written in (fx the three companies in its rows and "Valgt layout | Fordele | Ulemper" as its columns).
Using that skema is far easier than the bare sentence, so the task setup (opgaveopsætning) gets it:

1. the link is found in the saved book page (iBog/visninger/<id>.json), in the task's own block, so nothing is read
   from Lectio or iBog again; only the file itself is fetched once from the book host (book_models.fetch_template);
2. the file's skema(s), its tables, are copied in after the task's last question as real, editable Word tables. The
   file's own title line ("Opgave 27.11") and bare labels ("a.") stay out, except the label in front of each of
   several skemas, which tells them apart;
3. the line that only says to fetch the file goes, and only when the skema stands in the setup; a file that cannot be
   fetched or copied leaves the setup as it was;
4. the questions above the skema get no writing lines: the answer is written in the skema. Every table copied in is
   marked (a hidden bookmark), so the rule also holds when the setup is formatted again on opening
   (question_formatting.add_question_writing_space asks answered_in_form).

The answer: the setup with its skema is the sheet the model answers in its marked form (sheet_fill: T1.1 … for the
skema's empty cells), so each answer stands in the skema's own cells (attach_form_sheets).
"""
import copy
import hashlib
import json
import re
import shutil
import time
import unicodedata
from pathlib import Path

from lectio_core.books.book_models import _LINK, _plain, fetch_template

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
MARK = '_LectioSkema'  # a hidden bookmark (Word hides names that start with "_") in each skema copied in
_TASK_HEAD = re.compile(r'(?i)^\s*(?:opgave|case|øvelse|exercise|task)\s+(\d+(?:\.\d+)*)')
_HEAD = re.compile(r'<h([1-6])\b[^>]*>(.*?)</h\1>', re.S | re.I)
# The sentence around the link says the file is for answering the task: "til besvarelse af opgave 27.11", "Hent skema",
# "svarark", "Udfyld skemaet". A Word file with a text to read is no skema.
_CUE = re.compile(r'(?i)(?<!\w)(?:besvar\w*|svar(?:ark|skema|fil)\w*|skema\w*|udfyld\w*)')
# A line of the file that only repeats a label: "a.", "b)", "1.", "(c)".
_LABEL = re.compile(r'^\(?(?:[a-zæøå]|\d{1,2})[.)]?\)?$', re.I)
_LABEL_LEAD = re.compile(r'^\(?(?:[a-zæøå]|\d{1,2})[.)]\s', re.I)
# "Hent Word-fil til besvarelse af opgave 27.11.", "Download skemaet": one sentence that only says to fetch the file.
_DOWNLOAD_ONLY = re.compile(r'(?i)^\s*(?:hent|download(?:er)?)\b(?![^.!?]*[,;:])(?![^.!?]*\s(?:og|and|men)\s)[^.!?]{0,160}[.!]?\s*$')
_RETRY_AFTER = 600
_FAILED = {}  # url -> when it last could not be fetched; a hanging host is not asked again on every export


def _key(text):
    text = unicodedata.normalize('NFC', str(text or '')).casefold()
    return ' '.join(text.split()).rstrip(' .:;!')


def _number(title):
    match = _TASK_HEAD.match(_plain(title))
    return match[1] if match else ''


def saved_view(views, url, view_id=''):
    """The saved book page of url (iBog/visninger/<id>.json): the link's own book_view, else the id the reader saves
    it under (sha256 of the address). None when there is none or it was saved for another address."""
    url = str(url or '')
    names = [name for name in (str(view_id or ''), hashlib.sha256(url.encode()).hexdigest()) if re.fullmatch(r'[0-9a-f]{16,64}', name)]
    for name in dict.fromkeys(names):
        try:
            view = json.loads((Path(views) / (name + '.json')).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if isinstance(view, dict) and str(view.get('url') or '') == url:
            return view
    return None


def task_block(page_html, title):
    """The part of a saved book page that is the task's own: from its heading to the next task's heading. A page
    without any task heading is returned whole (answer_file_links then asks the link to name the task); None when
    the task cannot be told apart on the page."""
    html = str(page_html or '')
    heads = [(m.start(), _plain(m[2])) for m in _HEAD.finditer(html)]
    tasks = [(start, text) for start, text in heads if _TASK_HEAD.match(text)]
    if not tasks:
        return html
    number = _number(title)
    own = [start for start, text in tasks if (number and _number(text) == number) or _key(text) == _key(title)]
    if len(own) != 1:
        return None
    later = [start for start, _ in tasks if start > own[0]]
    return html[own[0]:later[0] if later else len(html)]


def _sentence(html, start, end):
    """The text of the paragraph (or list item) the link stands in."""
    before = max((html.rfind(tag, 0, start) for tag in ('<p', '<li', '<div', '<td')), default=-1)
    after = [position for position in (html.find(tag, end) for tag in ('</p>', '</li>', '</div>', '</td>')) if position >= 0]
    return _plain(html[before if before >= 0 else max(0, start - 300):min(after) if after else end + 300])


def answer_file_links(page_html, title=''):
    """[dict(url, label, sentence)] for the Word files the task's block offers for its answer, in the page's order.

    A link counts when it is a .docx file, the sentence around it says it is for answering ("Hent Word-fil til
    besvarelse af opgave 27.11.", "Hent skema", "svarark"), a task number it names is the task's own, and it is no
    template for a model ("skabelon": that is book_models' rule). The file must be for the whole task: the block is
    the task's own (under its heading), or the sentence names the task's number. A file for one exercise on a page
    of several ("Hent øvelsen … i Word-format") is left out: its skema would take the room of all the page's questions."""
    block = task_block(page_html, title)
    if block is None:
        return []
    found, number = [], _number(title)
    own = any(_TASK_HEAD.match(_plain(m[2])) for m in _HEAD.finditer(block))
    for match in _LINK.finditer(block):
        url = _plain(match[1])
        if not re.search(r'(?i)\.docx(?:$|[?#])', url) or url in {f['url'] for f in found}:
            continue
        label, sentence = _plain(match[2]), _sentence(block, match.start(), match.end())
        if re.search(r'(?i)skabelon', label + ' ' + sentence + ' ' + url) or not _CUE.search(label + ' ' + sentence):
            continue
        named = re.findall(r'(?i)\bopgave\s+(\d+(?:\.\d+)+)', sentence)
        if (named and number and number not in named) or not (own or (number and number in named)):
            continue
        found.append(dict(url=url, label=label, sentence=sentence))
    return found


def _text(node):
    return ''.join(node.xpath('.//w:t/text()')).strip()


def form_tables(document):
    """[(label, table)] of the file's skemas, in its order: each table, with the label line right before it ("a.")
    when the file has several tables. The file's title line, its instructions and its empty lines stay out."""
    body = [node for node in document.element.body if node.tag != W + 'sectPr']
    tables = [index for index, node in enumerate(body) if node.tag == W + 'tbl']
    found, previous = [], -1
    for index in tables:
        lines = [_text(node) for node in body[previous + 1:index] if node.tag == W + 'p' and _text(node)]
        label = lines[-1] if lines and (_LABEL.match(lines[-1]) or (_LABEL_LEAD.match(lines[-1]) and len(lines[-1].split()) <= 12)) else ''
        found.append((label, body[index]))
        previous = index
    return found if len(found) > 1 else [('', table) for _, table in found]


def _bookmark_ids(document):
    return [int(value) for value in document.element.body.xpath('.//w:bookmarkStart/@w:id') if str(value).lstrip('-').isdigit()]


def _mark(table, name, number):
    """The hidden bookmark that says this table is the book's skema, in the first paragraph of its first cell."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    paragraph = next(iter(table.iter(W + 'p')), None)
    if paragraph is None:
        return
    start, end = OxmlElement('w:bookmarkStart'), OxmlElement('w:bookmarkEnd')
    start.set(qn('w:id'), str(number))
    start.set(qn('w:name'), name)
    end.set(qn('w:id'), str(number))
    properties = paragraph.find(W + 'pPr')
    if properties is not None:
        properties.addnext(start)
    else:
        paragraph.insert(0, start)
    start.addnext(end)


def is_form(node):
    """The table is a skema the app copied in from the book's answer file."""
    return node.tag == W + 'tbl' and bool(node.xpath('.//w:bookmarkStart[starts-with(@w:name,"' + MARK + '")]'))


def has_form(document):
    return any(is_form(node) for node in document.element.body.iter(W + 'tbl'))


def _ends_block(node):
    """A task's own heading (Heading 1, the title), a page break or the end of the document ends a task's block."""
    if node.tag == W + 'sectPr':
        return True
    if node.tag != W + 'p':
        return False
    if node.xpath('./w:pPr/w:sectPr|./w:pPr/w:pageBreakBefore|.//w:br[@w:type="page"]|./w:pPr/w:outlineLvl[@w:val="0"]'):
        return True
    style = (node.xpath('./w:pPr/w:pStyle/@w:val') or [''])[0]
    return bool(re.fullmatch(r'(?i)(?:heading|overskrift|rubrik)\s*1|title|titel', style))


def answered_in_form(node):
    """The question at node is answered in the book's skema: the skema stands after it in the same task, before the
    next task's heading or a page break. Such a question gets no writing lines."""
    probe = node.getnext()
    while probe is not None and not _ends_block(probe):
        if is_form(probe):
            return True
        probe = probe.getnext()
    return False


def drop_repeated_rows(document):
    """The page's own table, read as lines ("| Vare eller serviceydelse", "1. | Mobiltelefoner"), goes when the book's
    skema under it holds the same rows: the list stands once, in the skema. A line is such a row when it has a "|"
    and each of its cells stands in a cell of the skema. Returns how many lines were removed."""
    removed = 0
    for table in [node for node in document.element.body.iter(W + 'tbl') if is_form(node)]:
        if table.getparent() is not document.element.body:
            continue
        cells = {_key(_text(cell)) for cell in table.iter(W + 'tc')} - {''}
        probe = table.getprevious()
        while probe is not None:
            before = probe.getprevious()
            if probe.tag == W + 'tbl':
                break
            ends = _ends_block(probe)
            text = _text(probe) if probe.tag == W + 'p' else ''
            parts = [_key(part) for part in text.split('|') if part.strip()]
            if '|' in text and parts and all(part in cells for part in parts) and not ends:
                probe.getparent().remove(probe)
                removed += 1
            if ends:
                break
            probe = before
    return removed


def _blank(node):
    return node.tag == W + 'p' and not _text(node) and not node.xpath(
        './/w:drawing|.//w:pict|.//w:object|.//m:oMath|.//w:bookmarkStart|./w:pPr/w:sectPr|.//w:br[@w:type="page"]')


def _block(document, title, taken):
    """The body elements of the task headed title in the setup: its heading and what follows up to the next task."""
    from lectio_core.answers.repeated_headings import same_heading
    body = list(document.element.body)
    for index, node in enumerate(body):
        if node in taken or node.tag != W + 'p' or not _ends_block(node) or node.xpath('.//w:br[@w:type="page"]'):
            continue
        if _text(node) == str(title).strip() or same_heading(_text(node), title):
            end = index + 1
            while end < len(body) and not _ends_block(body[end]):
                end += 1
            return body[index:end]
    return None


def _plain_runs(nodes):
    """The skema takes the setup's text: the book file's fonts and sizes go, bold and italic stay."""
    for node in nodes:
        for properties in node.iter(W + 'rPr'):
            for tag in ('rFonts', 'sz', 'szCs', 'lang'):
                for child in properties.findall(W + tag):
                    properties.remove(child)


def _fit_width(document, table):
    """A table wider than the setup's text is narrowed in proportion: its columns and its cells."""
    from lectio_core.worksheets.sheet_layout import text_width
    available = text_width(document) // 635
    columns = table.xpath('./w:tblGrid/w:gridCol')
    widths = [int(column.get(W + 'w')) for column in columns if str(column.get(W + 'w') or '').isdigit()]
    if not widths or len(widths) != len(columns) or sum(widths) <= available:
        return
    ratio = available / sum(widths)
    for column, width in zip(columns, widths):
        column.set(W + 'w', str(int(width * ratio)))
    for cell in table.xpath('.//w:tcW[@w:type="dxa"]'):
        if str(cell.get(W + 'w') or '').isdigit():
            cell.set(W + 'w', str(int(int(cell.get(W + 'w')) * ratio)))


def _label_paragraph(text):
    from docx.oxml import OxmlElement
    paragraph, properties = OxmlElement('w:p'), OxmlElement('w:pPr')
    properties.append(OxmlElement('w:keepNext'))
    paragraph.append(properties)
    run, run_properties, written = OxmlElement('w:r'), OxmlElement('w:rPr'), OxmlElement('w:t')
    run_properties.append(OxmlElement('w:b'))
    written.text = text
    run.append(run_properties)
    run.append(written)
    paragraph.append(run)
    return paragraph


def _copied_tables(source, document, forms):
    """The skemas as elements of document, or None when one of them points to something that cannot come along."""
    from docx.oxml.ns import qn
    from lectio_core.answers.docx_copy import import_numbering, reconnect
    from lectio_core.books.book_models import _carry_table_styles
    tables = [(label, copy.deepcopy(table)) for label, table in forms]
    numbers = import_numbering(source, document) if any(table.xpath('.//w:numPr') for _, table in tables) else {}
    for _, table in tables:
        if reconnect(table, source, document, numbers):
            return None  # an embedded object of its own (not a picture or a link): the setup stays as it was
    _carry_table_styles(source, document, [table for _, table in tables])
    names = {style.get(qn('w:styleId')) for style in document.styles.element.findall(qn('w:style'))}
    for _, table in tables:
        for node in list(table.iter(qn('w:pStyle'), qn('w:rStyle'))):
            if node.get(qn('w:val')) not in names:
                node.getparent().remove(node)
        _plain_runs([table])
        _fit_width(document, table)
        rows = table.xpath('./w:tr')
        if len(rows) <= 12:
            # A short skema stays on one page, as the setup's other tables do.
            from docx.text.paragraph import Paragraph
            paragraphs = table.xpath('.//w:p')
            for node in paragraphs[:-1]:
                Paragraph(node, document._body).paragraph_format.keep_with_next = True
    return tables


def _fetch(url, folder):
    """fetch_template, without asking a host again for a while after it failed."""
    if time.time() - _FAILED.get(url, 0) < _RETRY_AFTER:
        return None
    path = fetch_template(url, folder)
    if path is None:
        _FAILED[url] = time.time()
    return path


def add_answer_files(document, sources, links=(), ibog=None, fetch=None):
    """Each book task whose saved page offers a Word file for its answer gets that file's skema(s) in the setup,
    after its last question. Returns the titles of the tasks that got one; a task without, or whose file cannot be
    fetched or copied, stays as it was.

    document: the setup as export_test_worksheet has built it (each task under its own Heading 1, writing lines
    added). links: the lesson's links (their book_view names the saved page). ibog: the iBog folder (its visninger
    and skabeloner). fetch(url, folder) -> path or None, for the tests."""
    from docx import Document
    from lectio_core.books.book_hosts import is_book_url
    if ibog is None:
        return []
    fetch = fetch or _fetch
    views = {str(link.get('url') or ''): str(link.get('book_view') or '') for link in links or [] if isinstance(link, dict)}
    done, taken = [], set()
    for source in sources or []:
        url = str(source.get('url') or '')
        if source.get('source_kind') not in ('opgave', 'case') or source.get('error') or source.get('source_file') or not is_book_url(url):
            continue
        view = saved_view(Path(ibog) / 'visninger', url, views.get(url, ''))
        files = answer_file_links((view or {}).get('html'), source.get('title') or (view or {}).get('title') or '')
        if not files:
            continue
        block = _block(document, source.get('title') or '', taken)
        if not block:
            continue
        for file in files:
            path = fetch(file['url'], Path(ibog) / 'skabeloner')
            try:
                answer = Document(str(path)) if path else None
            except Exception:
                answer = None
            forms = form_tables(answer) if answer is not None else []
            tables = _copied_tables(answer, document, forms) if forms else None
            if tables:
                break
        else:
            continue
        taken.add(block[0])
        # The skema stands after the task's last line, and the questions above it have no writing lines.
        last = next(node for node in reversed(block) if not _blank(node))
        for node in block[1:]:
            if _blank(node):
                node.getparent().remove(node)
        number = max([88999, *_bookmark_ids(document)]) + 1
        anchor = last
        for index, (label, table) in enumerate(tables):
            if label:
                paragraph = _label_paragraph(label)
                anchor.addnext(paragraph)
                anchor = paragraph
            elif anchor.tag == W + 'tbl':
                # Two tables in a row are kept apart, or Word joins them into one.
                from docx.oxml import OxmlElement
                gap = OxmlElement('w:p')
                anchor.addnext(gap)
                anchor = gap
            _mark(table, MARK + str(number + index), number + index)
            anchor.addnext(table)
            anchor = table
        following = anchor.getnext()
        if following is None or following.tag in (W + 'sectPr', W + 'tbl'):
            from docx.oxml import OxmlElement
            anchor.addnext(OxmlElement('w:p'))  # a document never ends on a table
        # The line that only says to fetch the file goes, now that its skema is here; a line that says more stays.
        said = _key(file['sentence'])
        if _DOWNLOAD_ONLY.match(re.sub(r'(?<=\d)\.(?=\d)', '', file['sentence'])):  # "27.11" is no sentence end
            for node in block[1:]:
                if node.getparent() is not None and node.tag == W + 'p' and _key(_text(node)) == said:
                    node.getparent().remove(node)
        done.append(str(source.get('title') or ''))
    if done:
        drop_repeated_rows(document)
        # Every drawing has its own number: the copied ones are numbered after those already there.
        used = [int(value) for value in document.element.body.xpath('.//wp:docPr/@id') if str(value).isdigit()]
        seen, following = set(), max(used, default=0)
        for node in document.element.body.xpath('.//wp:docPr'):
            if node.get('id') in seen:
                following += 1
                node.set('id', str(following))
            seen.add(node.get('id'))
    return done


FORM_NOTE = ('BOGENS SKEMA TIL BESVARELSEN (gælder kun arket {sheet} til opgaven "{title}"): arket er opgavens opsætning, og '
             'efter opgavens spørgsmål står bogens eget skema til besvarelsen. Svarene skrives i skemaets tomme celler med '
             '{{"celle": "…"}}, kort og præcist i hver celle. Et spørgsmål, som skemaet besvarer, får "instruktion" og intet svar '
             'under sig; kun et spørgsmål, som skemaet ikke har plads til, får {{"svar": "…"}}. Opgavens tekst, titel og skemaets '
             'overskrifter får "-".')


def form_note(sheet, title):
    """The note for the prompt that goes with an answer-file sheet (sheet_fill.sheet_instructions)."""
    return FORM_NOTE.format(sheet=sheet, title=title)


def attach_form_sheets(sources, worksheets, folder):
    """Each task whose own setup has the book's skema gets that setup as the sheet its answer fills (teacher_sheet,
    marked answer_file): the model answers in the marked form of sheet_fill, and the answer is the setup with the
    skema filled in. Returns the tasks that got one.

    The setup must be the task's own (a page of several tasks is left alone), and it is copied to folder under its
    fingerprint first, so opening the setup while the answer is written cannot change the sheet the marks belong to.
    A task with a teacher's sheet or a book model of its own is left alone."""
    from docx import Document
    from lectio_core.tasks.processed_tasks import task_key
    from lectio_core.worksheets.sheet_fill import MAX_MARKS, file_digest, sheet_slots
    tasks = [s for s in sources or [] if s.get('source_kind') in ('opgave', 'case') and not s.get('error')]
    number = sum(1 for task in tasks if task.get('teacher_sheet'))
    # Each answer run has its own copy; one older than a month belongs to no answer being written.
    for old in (Path(folder) / 'ark').glob('*.docx'):
        try:
            if time.time() - old.stat().st_mtime > 30 * 86400:
                old.unlink()
        except OSError:
            pass
    shared = {}
    for sheet in worksheets or []:
        shared[str(sheet.get('path') or '')] = shared.get(str(sheet.get('path') or ''), 0) + 1
    attached = []
    for task in tasks:
        if task.get('teacher_sheet') or task.get('model_template') or task.get('model_figure'):
            continue
        own = [sheet for sheet in worksheets or [] if task_key(sheet) == task_key(task)
               and str(sheet.get('path') or '').lower().endswith('.docx') and Path(sheet['path']).is_file()]
        if len(own) != 1 or shared.get(str(own[0]['path']), 0) > 1:
            continue
        try:
            if not has_form(Document(own[0]['path'])):
                continue
            target = Path(folder) / 'ark' / (file_digest(own[0]['path']) + '.docx')
            if not target.is_file():
                from lectio_core.foundation.storage import atomic_write
                atomic_write(target, lambda name: shutil.copyfile(own[0]['path'], name))  # a copy of its own, in one step
            slots = sheet_slots(target)
        except Exception:
            continue
        if not slots or len(slots) > MAX_MARKS or not any(slot['kind'] in ('celle', 'boks') for slot in slots):
            continue
        number += 1
        task['teacher_sheet'] = dict(id='A' + str(number), file=Path(own[0]['path']).name, path=str(target),
                                     digest=file_digest(target), marks=len(slots), answer_file=True)
        attached.append(task)
    return attached
