"""A section that can stand on one page is never divided over two.

A section is a heading with everything under it until the next heading ("Comprehension questions" with its four
questions and their writing lines, "1. Jarlen af Cromer …" with the source text under it), or, where the sheet has
no heading there, a run of questions that stand right after each other. When a section starts low on a page and
would run over to the next, it moves to the next page as a whole.

Only Word's own page-flow properties are set ("keep with next" and "keep lines together"), never a page break or
an empty line, so the section flows back up by itself when the text above it gets shorter. A section too tall
for one page is left exactly as it was: it has to break somewhere, and it breaks where it did before.
"""
from __future__ import annotations

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
# The heights are estimates (sheet_layout.paragraph_height, _table_height): a section is only kept whole when it fits with room to
# spare. One that turns out taller than the page breaks as text does; nothing is lost, the page above it is only
# left shorter.
FITS = 0.85


def _text(element):
    return ''.join(node.text or '' for node in element.iter(W + 't')).strip()


def _breaks_before(element):
    properties = element.find(W + 'pPr')
    before = properties.find(W + 'pageBreakBefore') if properties is not None else None
    return before is not None and before.get(W + 'val', 'true').lower() not in ('0', 'false', 'off', 'none')


def _breaks_after(element):
    properties = element.find(W + 'pPr')
    return any(br.get(W + 'type') == 'page' for br in element.iter(W + 'br')) or (
        properties is not None and properties.find(W + 'sectPr') is not None)


def _until_break(members):
    """The section up to the page or section break the teacher has set in it: what stands after the break is on
    another page already."""
    for index, member in enumerate(members):
        if index and _breaks_before(member):
            return members[:index]
        if _breaks_after(member):
            return members[:index + 1]
    return members


def _is_heading(element, document):
    from docx.text.paragraph import Paragraph
    from lectio_core.answers.keep_headings import is_heading
    from lectio_core.answers.question_formatting import _heading
    return bool(_text(element)) and (is_heading(element) or _heading(Paragraph(element, document)))


def sections(document, questions=(), headings=(), answers=()):
    """The sections of the body, in order: lists of the body's own paragraphs.

    questions: the paragraphs the student answers (each followed by its writing lines, or in an answer document by
    the paragraphs of its answer, given in answers); headings: hand-made
    headings found before their bold was taken. A table is part of its section like a paragraph. A section ends at
    a page or section break the teacher has set in it."""
    body = document.element.body
    children = [child for child in body if child.tag in (W + 'p', W + 'tbl')]
    asked, marked, answered = set(questions), set(headings), set(answers)
    heading = [child.tag == W + 'p' and (child in marked or _is_heading(child, document)) and child not in asked
               for child in children]
    blank = [child.tag == W + 'p' and not _text(child) and not child.findall('.//' + W + 'drawing')
             for child in children]
    # What each line belongs to: a question and the empty lines under it are 'question'.
    kind, current = [], None
    for index, child in enumerate(children):
        if heading[index]:
            current = 'heading'
        elif child in asked:
            current = 'question'
        elif not (current == 'question' and (blank[index] or child in answered or child.tag == W + 'tbl')):
            # (A table in a run of questions is the answer's own table or the box to answer in: it stays in the run.)
            current = 'text'
        kind.append(current)
    starts, ends = set(), set()
    for index in range(len(children)):
        previous = kind[index - 1] if index else None
        if kind[index] == 'heading' and previous != 'heading':
            starts.add(index)
        elif kind[index] == 'question' and previous not in ('question', 'heading'):
            # A run of questions without a heading: the short lines kept with its first question lead into it.
            first = index
            while first and kind[first - 1] == 'text' and _kept_with_next(children[first - 1]):
                first -= 1
            if not any(start >= first for start in starts if start <= index) and not _under_heading(kind, first):
                starts.add(first)
        elif kind[index] == 'text' and previous == 'question' and not _under_heading(kind, index):
            ends.add(index)
    found, bounds = [], sorted(starts | ends | {len(children)})
    for start, end in zip(bounds, bounds[1:]):
        if start not in starts:
            continue
        members = _until_break(children[start:end])
        while members and members[-1].tag == W + 'p' and not _text(members[-1]) and kind[start + len(members) - 1] != 'question':
            members.pop()
        if len(members) < 2:
            continue
        found.append(members)
    return found


def _under_heading(kind, index):
    """The nearest section opener above the line is a heading (the line is part of that heading's section)."""
    for before in range(index - 1, -1, -1):
        if kind[before] == 'heading':
            return True
        if kind[before] == 'text' and before and kind[before - 1] == 'question':
            return False
    return False


def _kept_with_next(element):
    properties = element.find(W + 'pPr')
    node = properties.find(W + 'keepNext') if properties is not None else None
    return node is not None and node.get(W + 'val', 'true').lower() not in ('0', 'false', 'off', 'none')


def _table_height(table, document):
    """A rough height in points of a table: each row as tall as its tallest cell (its text in the cell's own width)."""
    import math
    from lectio_core.worksheets.sheet_layout import _size_twips, text_width
    rows, total = table.findall(W + 'tr'), 0.0
    full = text_width(document) / 12700
    for row in rows:
        cells = row.findall(W + 'tc')
        tallest = 0.0
        for cell in cells:
            wide = cell.find(W + 'tcPr/' + W + 'tcW')
            width = int(wide.get(W + 'w')) / 20 if wide is not None and str(wide.get(W + 'w', '')).isdigit() and wide.get(W + 'type', 'dxa') == 'dxa' else full / max(1, len(cells))
            width = max(width - 11, 36)  # the cell's own margins
            height = 0.0
            for paragraph in cell.iter(W + 'p'):
                size = _size_twips(paragraph, document)
                characters = len(_text(paragraph))
                pictures = sum(int(extent.get('cy', 0)) / 12700 for extent in paragraph.iter(
                    '{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}extent'))
                height += max(1, math.ceil(characters * size * 0.5 / width)) * size * 1.25 + pictures + 4
            tallest = max(tallest, height)
        set_height = row.find(W + 'trPr/' + W + 'trHeight')
        if set_height is not None and str(set_height.get(W + 'val', '')).isdigit():
            tallest = max(tallest, int(set_height.get(W + 'val')) / 20)
        total += tallest + 6
    return total + 12


def _height(member, document):
    from lectio_core.worksheets.sheet_layout import paragraph_height
    return paragraph_height(member, document) if member.tag == W + 'p' else _table_height(member, document)


def _keep_table(table, last):
    """A table stays with the section: no row is divided, and every row is kept with the next (Word reads that from
    the paragraphs of the row). The last row of the section's last table is not kept with what follows."""
    from docx.oxml import OxmlElement
    from lectio_core.answers.question_formatting import _keep_property
    changed = 0
    rows = table.findall(W + 'tr')
    for number, row in enumerate(rows):
        properties = row.find(W + 'trPr')
        if properties is None:
            properties = OxmlElement('w:trPr')
            before = row.find(W + 'tblPrEx')
            before.addnext(properties) if before is not None else row.insert(0, properties)
        if properties.find(W + 'cantSplit') is None:
            properties.append(OxmlElement('w:cantSplit'))
            changed += 1
        if last and number == len(rows) - 1:
            continue
        for paragraph in row.iter(W + 'p'):
            changed += _keep_property(paragraph, 'keepNext')
    return changed


def keep_sections_whole(document, questions=(), headings=(), answers=()):
    """Keep each section that fits on one page on one page. Returns how many paragraphs were changed."""
    from lectio_core.answers.question_formatting import _keep_property
    from lectio_core.worksheets.sheet_layout import page_room
    room = page_room(document) * FITS
    changed = 0
    for members in sections(document, [getattr(q, '_p', q) for q in questions], headings, answers):
        if sum(_height(member, document) for member in members) > room:
            continue
        for index, member in enumerate(members):
            if member.tag != W + 'p':
                changed += _keep_table(member, index == len(members) - 1)
                continue
            changed += _keep_property(member, 'keepLines')
            # The last line is left as it is: the section is not tied to the one after it.
            if index < len(members) - 1:
                changed += _keep_property(member, 'keepNext')
    return changed
