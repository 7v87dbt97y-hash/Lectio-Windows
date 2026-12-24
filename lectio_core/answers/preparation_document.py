"""The Word file of a presentation's preparation (tasks/presentation_prep.py).

Elev (22.12.2026) about PBL 27.1: "strukturer det bedre når den giver mig noget tingene står meget spredt". The
preparation went through the writer made for questions and answers. That writer sets every line that is not a question
in plain type, so the preparation lost its bold terms and sub-headings; each "Brug det på" became a paragraph of its
own, and a page-wide figure stood between every two terms.

A preparation has no questions to answer, so it has a layout of its own here: real headings on two levels, tables with
the first column in bold, and the pictures of a group side by side under that group. The file carries PREP_MARK, and
the passes that set questions and answers (question_formatting, task_layout) leave a file with it as it is.
"""
import re
from pathlib import Path

PREP_MARK = 'lectio-forberedelse-v1'
WIDTH = 16.6          # the text's width on the page, cm
WIDE = 2.4            # a figure this many times wider than high gets the page's width to itself
MAX_HEIGHT = 5.6      # cm, for a picture beside another
HEADER_FILL = 'EDF3FA'
_CAPTION = re.compile(r'^\*((?:Model|Figur(?:\s+\d+(?:\.\d+)*)?|Billede):[^\n]*)\*$')
_BULLET = re.compile(r'^\s*(?:[-*•]|\d{1,2}[.)])\s+(.+)')


def is_preparation(document):
    return document.core_properties.keywords == PREP_MARK


def _key(text):
    return ' '.join(re.sub(r'[\W_]+', ' ', str(text)).split()).casefold()


def _sections(blocks, title):
    """The answer as groups: [dict(level, heading, body, pictures)]. The task's own title stands over the file already."""
    groups = [dict(level=0, heading='', body=[], pictures=[])]
    for kind, content in blocks:
        if kind == 'table':
            groups[-1]['body'].append((kind, content))
            continue
        line = content.rstrip()
        if not line.strip():
            continue
        heading = re.match(r'^(#{1,6})\s+(.+)', line)
        # A line that is bold all through is a sub-heading, as the writer sometimes sets it.
        bold = re.fullmatch(r'\*\*([^*\n]{2,90})\*\*:?', line.strip())
        caption = _CAPTION.match(line.strip())
        if heading or bold:
            name = (heading[2] if heading else bold[1]).replace('**', '').strip().rstrip(':')
            if heading and len(groups) == 1 and not groups[0]['body'] and len(heading[1]) <= 2 and _same_task(name, title):
                continue
            groups.append(dict(level=1 if heading and len(heading[1]) <= 2 else 2, heading=name, body=[], pictures=[]))
        elif caption:
            groups[-1]['pictures'].append(caption[1])
        else:
            groups[-1]['body'].append(('text', line))
    return groups


def _same_task(name, title):
    a, b = _key(name), _key(title)
    number = re.match(r'(?i)^\D{0,24}\d+(?: \d+)*', a)
    # "Opgave 4.2: …; Opgave 4.4: …" stands over a file with several tasks: there each keeps its own heading.
    return a == b or ';' not in title and bool(number and re.search(r'\d', number[0]) and b.startswith(number[0].strip() + ' '))


def _text(group):
    return _key(' '.join([group['heading']] + [content if kind == 'text' else ' '.join(' '.join(row) for row in content)
                                                for kind, content in group['body']]))


def _settle_pictures(groups):
    """A figure stands with the group that speaks of it. One the writer left out is put under the section's heading by
    the app (book_models), far from its term: it moves to the first group in the section that names it."""
    for index, group in enumerate(groups):
        for caption in list(group['pictures']):
            name = _key(re.sub(r'^[^:]*:\s*', '', caption))
            if caption.startswith('Billede') or not name or name in _text(group):
                continue
            section = max((i for i in range(index + 1) if groups[i]['level'] <= 1), default=0)
            end = next((i for i in range(section + 1, len(groups)) if groups[i]['level'] <= 1), len(groups))
            home = next((g for g in groups[section:end] if name in _text(g)), None)
            if home is not None:
                group['pictures'].remove(caption)
                home['pictures'].append(caption)


def _weights(rows):
    """Column widths after what they hold: a time or a number is narrow, a sentence wide."""
    weights = []
    for index in range(len(rows[0])):
        longest = max(len(row[index].replace('**', '')) for row in rows)
        word = max((len(part) for row in rows for part in row[index].replace('**', '').split()), default=1)
        weights.append(max(min(longest, 60) ** 0.75, word * 0.9, 5))
    total = sum(weights)
    return [WIDTH * weight / total for weight in weights]


def _table(document, rows, add_inline, pictures=False):
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor
    table = document.add_table(rows=0, cols=len(rows[0]))
    table.style, table.autofit, table.alignment = 'Table Grid', False, WD_TABLE_ALIGNMENT.LEFT
    borders = OxmlElement('w:tblBorders')
    for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        line = OxmlElement('w:' + side)
        for name, value in (('val', 'single'), ('sz', '4'), ('space', '0'), ('color', 'C9D3DF')):
            line.set(qn('w:' + name), value)
        borders.append(line)
    # The schema's order: the borders stand before the layout and the look.
    props = table._tbl.tblPr
    later = next((node for node in props if node.tag in (qn('w:shd'), qn('w:tblLayout'), qn('w:tblCellMar'), qn('w:tblLook'))), None)
    later.addprevious(borders) if later is not None else props.append(borders)
    widths = _weights(rows)
    # A short table is not divided over two pages, and its pictures (pictures: some follow) go with it.
    whole = len(rows) <= 8 and sum(len(value) for row in rows for value in row) <= 1200
    for column, width in zip(table.columns, widths):
        column.width = Cm(width)
    for index, values in enumerate(rows):
        row = table.add_row()
        props = row._tr.get_or_add_trPr()
        props.append(OxmlElement('w:cantSplit'))
        if index == 0:
            props.append(OxmlElement('w:tblHeader'))
        for place, (cell, value, width) in enumerate(zip(row.cells, values, widths)):
            cell.width = Cm(width)
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_before = paragraph.paragraph_format.space_after = Pt(3)
            paragraph.paragraph_format.keep_with_next = index == 0 or whole and (pictures or index < len(rows) - 1)
            add_inline(paragraph, value, bold=index == 0)
            for run in paragraph.runs:
                run.font.size = Pt(10)
            if place == 0 and index and '**' not in value and len(value) <= 60:
                for run in paragraph.runs:
                    run.bold = True
            if index == 0:
                shade = OxmlElement('w:shd')
                shade.set(qn('w:val'), 'clear')
                shade.set(qn('w:fill'), HEADER_FILL)
                cell._tc.get_or_add_tcPr().append(shade)
                for run in paragraph.runs:
                    run.font.color.rgb = RGBColor(0, 0, 0)


def _ratio(path):
    from docx.image.image import Image
    from lectio_core.answers.word_pictures import word_picture
    picture = word_picture(path)
    if picture is None:
        return None, 0
    image = Image.from_file(picture)
    if hasattr(picture, 'seek'):
        picture.seek(0)
    return picture, image.px_width / max(1, image.px_height)


def _caption(paragraph, caption):
    from docx.shared import Pt
    label, _, rest = caption.partition(':')
    # "Billede" and "Model" say nothing the picture does not: the caption is what it shows.
    parts = [(label + ':', True), (rest, False)] if label.startswith('Figur ') else [(rest.strip(), False)]
    for text, bold in parts:
        run = paragraph.add_run(text)
        run.bold, run.italic, run.font.size = bold, True, Pt(9)
    paragraph.paragraph_format.space_after = Pt(8)


def _pictures(document, captions, figures):
    """The group's pictures: two in a row, a wide one alone. Returns the captions whose picture could not be placed."""
    from docx.oxml import OxmlElement
    from docx.shared import Cm, Pt
    rows, lost = [], []
    # Three pictures from a video stand in one row, so the third is not left alone on a line, or on the next page.
    across = 3 if len(captions) == 3 and all(caption.startswith('Billede') for caption in captions) else 2
    for caption in captions:
        figure = figures.get(caption)
        picture, ratio = None, 0
        if figure and figure.get('path') and Path(figure['path']).is_file():
            try:
                picture, ratio = _ratio(figure['path'])
            except Exception:
                picture = None
        if not picture or not ratio:
            lost.append(caption)
            continue
        entry = (caption, picture, ratio)
        if ratio < WIDE and rows and len(rows[-1]) < across and rows[-1][0][2] < WIDE:
            rows[-1].append(entry)
        else:
            rows.append([entry])
    if not rows:
        return lost
    for entries in rows:
        lead = document.add_paragraph()
        lead.paragraph_format.space_after = Pt(0)
        lead.paragraph_format.keep_with_next = True
        lead.paragraph_format.line_spacing = Pt(6)
        table = document.add_table(rows=1, cols=len(entries))
        table.autofit = False
        table.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        room = WIDTH / len(entries)
        for cell, (caption, picture, ratio) in zip(table.rows[0].cells, entries):
            cell.width = Cm(room)
            wide = ratio >= WIDE
            # One alone may be a little larger than one of two: its words are to be read.
            limit = WIDTH - 2.6 if wide else 8.0 if len(entries) == 2 or caption.startswith('Billede') else 11.0
            width = min(room - 0.4, limit, limit if wide else MAX_HEIGHT * ratio)
            holder = cell.paragraphs[0]
            holder.paragraph_format.space_after = Pt(2)
            holder.paragraph_format.keep_with_next = True
            shape = holder.add_run().add_picture(picture, width=Cm(width))
            shape._inline.docPr.set('descr', caption)
            _caption(cell.add_paragraph(), caption)
    return lost


def _visible_bullets(document):
    """The list's mark as a letter of the text's own font; python-docx' template has it in Symbol."""
    from docx.oxml.ns import qn
    for level in document.part.numbering_part.element.iter(qn('w:lvl')):
        form, mark = level.find(qn('w:numFmt')), level.find(qn('w:lvlText'))
        if form is None or form.get(qn('w:val')) != 'bullet' or mark is None:
            continue
        mark.set(qn('w:val'), '•')
        for fonts in level.iter(qn('w:rFonts')):
            fonts.attrib.clear()
            for side in ('ascii', 'hAnsi'):
                fonts.set(qn('w:' + side), 'Calibri')


def build_preparation(title, blocks, figures, add_inline):
    """The finished document. blocks: the answer as (kind, content) pairs, a table or a line (answer_blocks of the app)."""
    from docx import Document
    from docx.shared import Cm, Pt, RGBColor
    document = Document()
    for section in document.sections:
        section.page_width, section.page_height = Cm(21), Cm(29.7)
        section.top_margin = section.bottom_margin = Cm(2)
        section.left_margin = section.right_margin = Cm(2.2)
    normal = document.styles['Normal']
    normal.font.name, normal.font.size = 'Calibri', Pt(11)
    normal.paragraph_format.space_after = Pt(5)
    for name, size, before, after in (('Title', 22, 0, 6), ('Heading 1', 16, 18, 4), ('Heading 2', 12, 12, 4)):
        style = document.styles[name]
        style.font.color.rgb, style.font.size, style.font.bold = RGBColor(0, 0, 0), Pt(size), True
        style.paragraph_format.space_before, style.paragraph_format.space_after = Pt(before), Pt(after)
        style.paragraph_format.keep_with_next = True
    for border in document.styles.element.xpath('.//w:pBdr'):
        border.getparent().remove(border)
    _visible_bullets(document)
    document.styles['List Bullet'].paragraph_format.space_after = Pt(3)
    for node in document.styles['List Bullet'].element.xpath('.//w:contextualSpacing'):
        node.getparent().remove(node)
    document.add_paragraph(title, 'Title')
    placed = {figure['caption']: figure for figure in figures or ()}
    groups = _sections(blocks, title)
    _settle_pictures(groups)
    for group in groups:
        if group['heading']:
            document.add_heading(group['heading'], level=group['level'] or 1)
        previous = ''
        for index, (kind, content) in enumerate(group['body']):
            if kind == 'table':
                if previous == 'table':
                    document.add_paragraph().paragraph_format.space_after = Pt(0)
                _table(document, content, add_inline, bool(group['pictures']) and index == len(group['body']) - 1)
                previous = 'table'
                continue
            bullet = _BULLET.match(content)
            paragraph = document.add_paragraph(style='List Bullet' if bullet else 'Normal')
            if previous == 'table':
                paragraph.paragraph_format.space_before = Pt(8)
            if not bullet and previous == 'bullet' and re.match(r'^\s+\S', content):
                # A continuation line belongs to its bullet: it stands under the bullet's words.
                paragraph.paragraph_format.left_indent = Cm(0.635)
            if not bullet and content.rstrip().endswith(':'):
                paragraph.paragraph_format.keep_with_next = True
            add_inline(paragraph, bullet[1] if bullet else content.strip())
            previous = 'bullet' if bullet or previous == 'bullet' and re.match(r'^\s+\S', content) else 'text'
        plain = [caption for caption in group['pictures'] if not (placed.get(caption) or {}).get('template')]
        _pictures(document, plain, placed)
        filled = [placed[caption] for caption in group['pictures'] if caption not in plain]
        if filled:
            # The book's own template, filled in: real Word tables, set by the writer the other answers use.
            from lectio_core.answers.drawn_figures import add_drawn_figures
            for figure in filled:
                document.add_paragraph(figure['caption'])
            add_drawn_figures(document, filled)
    if document.element.body.xpath('./*[last()-1][self::w:tbl]'):
        document.add_paragraph().paragraph_format.space_after = Pt(0)  # Word wants a paragraph after a last table
    document.core_properties.title = title[:255]
    document.core_properties.keywords = PREP_MARK
    from lectio_core.answers.task_documents import modern_word_document
    modern_word_document(document)
    return document


def write_preparations(files, tasks, figures, *, key, blocks, add_inline):
    """Each presented task's own file is written in the preparation's layout, at the path it already has. Returns how
    many. A file that cannot be written this way keeps the ordinary layout it came with."""
    from lectio_core.foundation.storage import atomic_write
    wanted = {key(task) for task in tasks if task.get('presentation_prep')}
    count = 0
    for file in files:
        if key(file) not in wanted or not str(file.get('answer') or '').strip():
            continue
        try:
            document = build_preparation(file['document_title'], list(blocks(file['answer'])), figures, add_inline)
            atomic_write(Path(file['path']), document.save)
            count += 1
        except Exception as exc:
            print('Forberedelsen fik den almindelige opsætning:', type(exc).__name__, str(exc)[:200], flush=True)
    return count
