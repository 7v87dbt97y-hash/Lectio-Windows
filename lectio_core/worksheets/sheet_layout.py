"""How the filled teacher's sheet looks on the page: what the code decides, never the model.

1. A model's points ("Speaker: …", "Claim: …") stand one per paragraph, right after each other, with the label in
   bold and the rest plain. The label is the model's own term: "Warrant (implicit):" is written "Warrant:".
2. No empty paragraph is added for air: the answer's paragraphs carry the teacher's own spacing. The teacher's
   empty writing lines under a question are taken by the answer; one stays as the gap before the next task.
3. A task the student answers is one block: the teacher's line, the model's figure under it and the answer. The
   block is kept on one page (Word's "keep with next" and "keep lines together"), and the teacher's section box
   ("Analysis") is kept with its first block. A block taller than a page is left to break, its line still kept
   with the start of the answer.
4. A figure of the model the task names ("using the rhetorical pentagram") stands right under the line, centred,
   inside the text width.
"""
import copy
import math
import re
from lectio_core.answers.word_pictures import word_picture

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
WP = '{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}'
EMU_PER_TWIP = 635

# A task that names the model to use: "Analyze the article using the rhetorical pentagram", "… using Toulmin's model
# of argumentation", "Brug aktantmodellen", "Analysér ud fra kommunikationsmodellen", "Analiza … con el modelo …".
_MODEL_WORD = (r'(?:\w*model\w*|\w*modell\w*|modelo\w*|modèle\w*|\w*pentagram\w*|\w*trekant\w*|triangle|\w*pyramid\w*|'
               r'\w*pyramide\w*|\w*diagram\w*|matrix|matrice|\w*cirkel\w*|(?:positionerings|perceptions)kort|\w*kurve\w*|perceptual\s+map)')
_NAMED_MODEL = re.compile(
    r'(?i)\b(?:using|use|with|apply|according\s+to|by\s+means\s+of|brug\w*|anvend\w*|ved\s+hjælp\s+af|ud\s+fra|med|'
    r'usando|utilizando|aplicando|con|según|mit|anhand|nach|avec|selon|en\s+utilisant)\b[^.?!\n]{0,60}?\b' + _MODEL_WORD + r'(?!\w)')

# "Speaker: …", "**Claim:** …", "- Warrant (implicit): …": a point of a model, its label and its text.
_POINT = re.compile(r'^(?P<lead>\s*(?:[-*•]\s+)?)(?:\*\*)?(?P<label>[^\W\d_][^\W_]*(?:[ \'’/&-][^\W_]+){0,3}?)\s*'
                    r'(?P<extra>\([^()\n]{1,40}\))?\s*(?:\*\*)?\s*:\s*(?:\*\*)?\s+(?P<text>\S.*)$')
_NOT_LABEL = re.compile(r'(?i)^(?:https?|www|note|nb|obs|e\.g|i\.e|fx|ps)$')


def model_task(text):
    """True when the line tells the student to use a named model."""
    value=str(text or '')
    return bool(_NAMED_MODEL.search(value) or re.search(
        r'(?i)\b(?:tegn\w*|opstil\w*|lav\w*|draw|create|construct)\b[^.?!\n]{0,60}\b'
        r'(?:\w*model\w*|\w*diagram\w*|(?:positionerings|perceptions)kort|\w*kurve\w*|perceptual\s+map|matrix)\b',value))


def _point(line):
    match = _POINT.match(str(line or ''))
    if not match or _NOT_LABEL.match(match['label']) or len(match['label']) > 40:
        return None
    return match


def with_bold_labels(lines):
    """A model's points with their labels bold and without additions: lines become "**Label:** text".

    Only a list of points counts (two or more lines that each start with a short label and a colon); a single
    sentence with a colon in it is left as written."""
    points = [_point(line) for line in lines]
    if sum(1 for p in points if p) < 2:
        return list(lines)
    out = []
    for line, point in zip(lines, points):
        if point is None:
            out.append(line)
            continue
        out.append(point['lead'] + '**' + point['label'].strip() + ':** ' + point['text'].strip())
    return out


# ---------------------------------------------------------------- empty lines

def _text(element):
    return ''.join(element.itertext()) if element is not None else ''


def is_empty_paragraph(element):
    """An empty writing line of the teacher's: no text, no picture, no page or section break."""
    if element is None or element.tag != W + 'p' or ''.join(t.text or '' for t in element.iter(W + 't')).strip():
        return False
    if element.xpath('.//w:drawing|.//w:pict|.//w:object|.//m:oMath|./w:pPr/w:sectPr|./w:pPr/w:pageBreakBefore'):
        return False
    return not any(br.get(W + 'type') in ('page', 'column') for br in element.iter(W + 'br'))


def take_writing_lines(last):
    """The teacher's empty writing lines right after last (the answer's last paragraph) are taken by the answer.
    Several empty lines are writing room: they all go, and the gap before what follows is space, not an empty line
    (task_layout._take_room), so an answer never ends in a blank line. A single empty line is the teacher's own gap
    between tasks and stays. At the end of a box or the document nothing is needed. Returns how many went."""
    empties, following = [], last.getnext()
    while is_empty_paragraph(following):
        empties.append(following)
        following = following.getnext()
    if not empties:
        return 0
    ends = following is None or following.tag in (W + 'sectPr', W + 'tcPr')
    gone = empties if ends or len(empties) > 1 else []
    for element in gone:
        element.getparent().remove(element)
    return len(gone)


# ---------------------------------------------------------------- the model's figure

def text_width(document):
    """The page's text width in EMU (A4 with 2.5 cm margins when the file says nothing)."""
    section = document.sections[-1]
    try:
        return int(section.page_width - section.left_margin - section.right_margin)
    except TypeError:
        return 5760000


def figure_size(document, pixel_size, indent_twips=0):
    """(width, height) in EMU: at most 85 % of the text width, inside the text width after the indent, and at most
    9.5 cm tall (the user's own sheet: the pentagram 14.5 cm wide, Toulmin's model 11.9 cm)."""
    width_px, height_px = pixel_size
    if not width_px or not height_px:
        return None
    room = text_width(document)
    # A deep indent never leaves less than a quarter of the line: no picture with no or negative width.
    limit_w = max(int(room * 0.25), min(int(room * 0.85), room - int(indent_twips) * EMU_PER_TWIP))
    limit_h = 3420000  # 9.5 cm
    ratio = height_px / width_px
    width = min(limit_w, int(limit_h / ratio))
    return width, int(width * ratio)


def insert_figure(document, anchor, image_path):
    """The model's figure in a new paragraph right after anchor (the teacher's line): centred under the line's text,
    inside the text width, with nothing else in the paragraph. Returns the new paragraph element, or None when the
    picture cannot be read (the answer then stays without it)."""
    from docx.oxml import OxmlElement
    from docx.shared import Twips
    from docx.text.paragraph import Paragraph
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from lectio_core.worksheets.teacher_template import _indent
    element = OxmlElement('w:p')
    props = anchor._p.pPr
    if props is not None:
        own = copy.deepcopy(props)
        for tag in ('numPr', 'pageBreakBefore', 'sectPr', 'pPrChange', 'jc', 'ind', 'keepNext', 'keepLines'):
            for node in own.findall(W + tag):
                own.remove(node)
        mark = own.find(W + 'rPr')
        if mark is not None:
            own.remove(mark)
        element.append(own)
    anchor._p.addnext(element)
    paragraph = Paragraph(element, anchor._parent)
    left = _indent(anchor, document) if anchor._p.xpath('./w:pPr/w:numPr') else 0
    paragraph.paragraph_format.left_indent = Twips(left)
    paragraph.paragraph_format.first_line_indent = Twips(0)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    try:
        # A WebP figure is converted to PNG; an unreadable one fails here and is left out.
        shape = paragraph.add_run().add_picture(word_picture(image_path) or str(image_path))
    except Exception:
        element.getparent().remove(element)
        return None
    size = figure_size(document, (shape.width, shape.height), left)
    if size:
        shape.width, shape.height = size
    return element


# ---------------------------------------------------------------- blocks kept on one page

def _on(node):
    return node is not None and node.get(W + 'val', 'true').lower() not in ('0', 'false', 'off', 'none')


def _set(element, tag, value=True):
    """Set keepNext or keepLines on a paragraph, in the schema's place (after pStyle)."""
    from docx.oxml import OxmlElement
    props = element.find(W + 'pPr')
    if props is None:
        props = OxmlElement('w:pPr')
        element.insert(0, props)
    for node in props.findall(W + tag):
        props.remove(node)
    if not value:
        return
    node = OxmlElement('w:' + tag)
    order = ['pStyle', 'keepNext', 'keepLines', 'pageBreakBefore']
    before = [props.find(W + name) for name in order[:order.index(tag)]]
    before = [b for b in before if b is not None]
    if before:
        before[-1].addnext(node)
    else:
        props.insert(0, node)


def _size_twips(element, document):
    """The paragraph's font size in points (its first run, its mark, its style, the document's default)."""
    for path in ('./w:r/w:rPr/w:sz/@w:val', './w:pPr/w:rPr/w:sz/@w:val'):
        found = element.xpath(path)
        if found and str(found[0]).isdigit():
            return int(found[0]) / 2
    try:
        style = element.xpath('./w:pPr/w:pStyle/@w:val')
        styles = document.styles.element
        if style:
            found = styles.xpath(f'./w:style[@w:styleId="{style[0]}"]/w:rPr/w:sz/@w:val')
            if found:
                return int(found[0]) / 2
        found = styles.xpath('./w:docDefaults/w:rPrDefault/w:rPr/w:sz/@w:val')
        if found:
            return int(found[0]) / 2
    except Exception:
        pass
    return 11.0


def paragraph_height(element, document):
    """A rough height in points: lines of text by the width they have, pictures by their size, and the spacing."""
    size = _size_twips(element, document)
    width = text_width(document) / 12700  # points
    left = element.xpath('./w:pPr/w:ind/@w:left') or element.xpath('./w:pPr/w:ind/@w:start')
    if left and str(left[0]).lstrip('-').isdigit():
        width -= int(left[0]) / 20
    if element.xpath('./w:pPr/w:numPr'):
        width -= 36
    width = max(width, 72)
    spacing = element.find(W + 'pPr/' + W + 'spacing') if element.find(W + 'pPr') is not None else None
    before = int(spacing.get(W + 'before', 0)) / 20 if spacing is not None and str(spacing.get(W + 'before', '0')).isdigit() else 0
    after = int(spacing.get(W + 'after', 160)) / 20 if spacing is not None and str(spacing.get(W + 'after', '160')).isdigit() else 8
    line = size * 1.17
    if spacing is not None and str(spacing.get(W + 'line', '')).isdigit():
        rule = spacing.get(W + 'lineRule', 'auto')
        value = int(spacing.get(W + 'line'))
        line = value / 20 if rule in ('exact', 'atLeast') else size * 1.17 * value / 240
    pictures = sum(int(extent.get('cy', 0)) / 12700 for extent in element.iter(WP + 'extent'))
    characters = len(''.join(t.text or '' for t in element.iter(W + 't')))
    lines = max(1, math.ceil(characters * size * 0.5 / width)) if characters or not pictures else 0
    return before + after + lines * line + pictures


def page_room(document):
    """The height of the page's text area in points."""
    section = document.sections[-1]
    try:
        return (section.page_height - section.top_margin - section.bottom_margin) / 12700
    except TypeError:
        return 700.0


def keep_block(elements, document):
    """One task's block on one page: each paragraph kept with the next and its lines together. A block taller than
    the page keeps only its line, its figure and the first lines of its answer together; the rest may break."""
    if not elements:
        return
    fits = sum(paragraph_height(e, document) for e in elements) <= page_room(document) * 0.92
    kept = elements if fits else elements[:next((i for i, e in enumerate(elements) if not e.xpath('.//w:drawing')
                                                    and i > 0), len(elements) - 1) + 1]
    for index, element in enumerate(kept):
        _set(element, 'keepLines')
        if index < len(kept) - 1:
            _set(element, 'keepNext')


def keep_box_with_block(table):
    """The teacher's section box ("Analysis", a table with one cell of text) stays with the block under it."""
    for element in table.iter(W + 'p'):
        if _text(element).strip():
            _set(element, 'keepNext')
            _set(element, 'keepLines')
    rows = table.findall(W + 'tr')
    for row in rows:
        props = row.find(W + 'trPr')
        if props is None:
            from docx.oxml import OxmlElement
            props = OxmlElement('w:trPr')
            cell = row.find(W + 'tblPrEx')
            (cell.addnext(props) if cell is not None else row.insert(0, props))
        if props.find(W + 'cantSplit') is None:
            from docx.oxml import OxmlElement
            props.append(OxmlElement('w:cantSplit'))


def is_section_box(table):
    """A one-cell table with a short text and nothing to fill in: the teacher's heading bar ("Pre-reading")."""
    cells = table.xpath('./w:tr/w:tc')
    if len(cells) != 1:
        return False
    text = _box_text(table)
    # A short quote in a frame is the question's material (answer_look.frame_material), not a heading bar.
    from lectio_core.answers.task_layout import is_quote_frame
    return 0 < len(text) <= 80 and not cells[0].xpath('.//w:tbl|.//w:drawing') and not is_quote_frame(table)


def keep_blocks_together(document, blocks, instructions=()):
    """blocks: [[the line's paragraph, its figure, its answer paragraphs …]] in the body, in order; instructions: the
    teacher's instruction lines ("Oversæt til spansk") made bold.

    Each block is kept on one page; an instruction line right above a block, and a section box right above it (with
    at most a few empty lines between), are kept with it."""
    starts, boxes = {}, []
    for block in blocks:
        if block and block[0].getparent() is document.element.body:
            keep_block(block, document)
            starts[block[0]] = block
        elif block and block[0].getparent().tag == W + 'tc':
            # A question and its answer inside the teacher's box: kept together where the box runs over a page.
            # Word honours it; LibreOffice does not inside a table row, so the app's own view may still break there.
            keep_block(block, document)
    for first in starts:
        previous, empties = first.getprevious(), 0
        while is_empty_paragraph(previous) and empties < 3:
            previous, empties = previous.getprevious(), empties + 1
        if previous is None:
            continue
        if previous.tag == W + 'tbl' and is_section_box(previous) and not empties:
            keep_box_with_block(previous)
            boxes.append(previous)
        elif previous.tag == W + 'p' and previous not in starts and not empties and previous in instructions:
            _set(previous, 'keepNext')
            _set(previous, 'keepLines')
    document._lectio_kept_boxes = boxes
    return boxes


# ---------------------------------------------------------------- the pages as LibreOffice draws them

def converter():
    """LibreOffice's soffice, as the app finds it, or None."""
    import shutil
    from pathlib import Path
    from lectio_core.foundation.config import CODEX_DEPENDENCIES
    for candidate in (shutil.which('soffice'), str(CODEX_DEPENDENCIES / 'bin/override/soffice'),
                      '/Applications/LibreOffice.app/Contents/MacOS/soffice'):
        if candidate and Path(candidate).is_file():
            return candidate
    return None


def pdf_pages(document, soffice, folder):
    """The document drawn by LibreOffice: [[(baseline from the top, text) of each line in the text area]] per page."""
    import subprocess
    from pathlib import Path
    from pypdf import PdfReader
    from lectio_core.app.document_preview import _pdf_lines
    folder = Path(folder)
    source = folder / 'ark.docx'
    document.save(str(source))
    profile = folder / 'profil'
    from lectio_core.foundation import office_sandbox
    office_sandbox.run([str(soffice), '-env:UserInstallation=' + profile.as_uri(), '--headless', '--convert-to', 'pdf',
                        '--outdir', str(folder), str(source)], check=True, capture_output=True, timeout=180)
    bottom = (document.sections[-1].bottom_margin or 914400) / 12700
    pages = []
    for page in PdfReader(str(folder / 'ark.pdf')).pages:
        limit = float(page.mediabox.height) - bottom
        pages.append([(baseline, ' '.join(text.split())) for baseline, _, text in _pdf_lines(page) if baseline <= limit + 2])
    return pages


def _box_text(table):
    """The box's own words as a page shows them (a drawn text box's copy for older readers is not read twice)."""
    words = [''.join(t.text or '' for t in p.iter(W + 't')) for p in table.xpath('./w:tr/w:tc/w:p')]
    return ' '.join(' '.join(words).split())


def stranded_boxes(boxes, pages):
    """The kept section boxes LibreOffice left as the last line of a page, away from their block (LibreOffice does
    not keep a table with the paragraph after it, as Word does)."""
    texts = [_box_text(box) for box in boxes]
    seen, found = {}, []
    for number, lines in enumerate(pages):
        for index, (_, text) in enumerate(lines):
            if text not in texts:
                continue
            occurrence = seen.get(text, 0)
            seen[text] = occurrence + 1
            places = [box for box, own in zip(boxes, texts) if own == text]
            if occurrence < len(places) and index == len(lines) - 1 and number < len(pages) - 1:
                found.append(places[occurrence])
    return found


def settle_boxes(document, soffice=None, rounds=3):
    """Each kept section box that would end a page alone starts the next page with its block, also where the page
    is drawn by LibreOffice (the app's own view): its first paragraph gets "page break before", which Word and
    LibreOffice both honour. Word alone would keep it by "keep with next" already, so the result is the same in
    both. Nothing happens without LibreOffice or without a kept box. Returns the boxes moved."""
    import tempfile
    boxes = getattr(document, '_lectio_kept_boxes', None) or []
    soffice = soffice or (converter() if boxes else None)
    if not boxes or not soffice:
        return []
    moved = []
    try:
        for _ in range(rounds):
            with tempfile.TemporaryDirectory(prefix='lectio-ark-') as folder:
                pages = pdf_pages(document, soffice, folder)
            stranded = [box for box in stranded_boxes(boxes, pages) if box not in moved]
            if not stranded:
                break
            for box in stranded:
                first = next((p for p in box.iter(W + 'p') if _text(p).strip()), None)
                if first is not None:
                    _set(first, 'pageBreakBefore')
                    moved.append(box)
                    # Empty lines right before a box that now starts a page would be a blank page of their own.
                    before = box.getprevious()
                    while before is not None and before.tag == W + 'p' and not _text(before).strip() \
                            and not before.xpath('.//w:drawing|.//w:pict|.//w:br[@w:type="page"]|.//w:sectPr'):
                        earlier = before.getprevious()
                        before.getparent().remove(before)
                        before = earlier
    except Exception:
        return moved
    return moved
