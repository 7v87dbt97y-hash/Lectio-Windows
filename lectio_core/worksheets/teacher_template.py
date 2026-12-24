"""Answer a teacher's own worksheet in a copy of that document.

The teacher's layout is the template: title, coloured section bars, numbering, bold questions and order stay
exactly as handed out, and each answer is written directly under the question it answers.
"""
import hashlib
import re
import unicodedata
from collections import Counter
from pathlib import Path

from lectio_core.answers.question_formatting import _heading, _set_bold, _task_instruction, is_question_prompt, sure_question

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def _nfc(text):
    # A sheet saved in NFD ("Cua\u0301ntas") and an NFC answer ("Cuántas") are the same line; only keys use this.
    return unicodedata.normalize('NFC', str(text or ''))


def _key(text):
    text = _nfc(text)
    first = text.strip().splitlines()[0] if text.strip() else ''
    first = re.sub(r'^\s*#{1,6}\s*', '', first).replace('**', '').replace('__', '')
    first = re.sub(r'^\s*(?:[-•*]\s+)?(?:\(?(?:\d+|[a-zA-Z])[.)]\s+)?', '', first)
    return ' '.join(re.sub(r'[^\w]+', ' ', first.casefold()).split())


def _same(a, b):
    if not a or not b:
        return False
    # Also one heading for two sheet lines: "1. Preguntas: a. ¿Cuántas veces …?" is "a. ¿Cuántas veces …?" too.
    return a == b or (min(len(a), len(b)) >= 25 and (a.startswith(b) or b.startswith(a) or a.endswith(b) or b.endswith(a)))


def writing_box(element):
    """The cell of an empty one-cell table right under a question: the teacher's box to write the answer in."""
    sibling = element.getnext()
    while sibling is not None and sibling.tag == W + 'p' and not ''.join(sibling.itertext()).strip() \
            and not sibling.xpath('.//w:drawing|.//m:oMath'):
        sibling = sibling.getnext()
    if sibling is None or sibling.tag != W + 'tbl':
        return None
    cells = sibling.findall('./' + W + 'tr/' + W + 'tc')
    if len(cells) != 1 or ''.join(cells[0].itertext()).strip() or cells[0].xpath('.//w:drawing|.//m:oMath'):
        return None
    return cells[0]


def writing_text_boxes(element):
    """The teacher's empty text box (Word "Tekstfelt") right under an instruction: where its answer is written.

    Word stores one text box twice (a modern shape and a fallback for old readers); both contents are returned.
    """
    sibling = element.getnext()
    while sibling is not None and sibling.tag == W + 'p' and not ''.join(sibling.xpath('.//w:t/text()')).strip():
        boxes = sibling.xpath('.//w:txbxContent')
        if boxes:
            # A text box's content may be a plain XML element (inside mc:AlternateContent): ask it with fixed prefixes.
            from lxml import etree
            from docx.oxml.ns import nsmap
            texts, inner = etree.XPath('.//w:t/text()', namespaces=nsmap), etree.XPath('.//w:drawing|.//m:oMath|.//w:tbl', namespaces=nsmap)
            if any(''.join(texts(box)).strip() or inner(box) for box in boxes):
                return None
            return boxes
        if sibling.xpath('.//w:drawing|.//m:oMath'):
            return None
        sibling = sibling.getnext()
    return None


def _writing_area(element):
    return writing_box(element) is not None or writing_text_boxes(element) is not None


def empty_writing_box(cell):
    """Remove the box's blank lines, keeping its cell properties (borders, width)."""
    for child in list(cell):
        if child.tag != W + 'tcPr':
            cell.remove(child)


def _numbered(paragraph):
    return bool(paragraph._p.xpath('./w:pPr/w:numPr'))


# A number typed by hand: "1. Hvad …", "2) …", "1.2 Redegør …", "a) …" (never "l. 8-55", a line reference).
_TYPED_NUMBER = re.compile(r'^\s*(?:\d+(?:\.\d+)*[.)]|\d+(?:\.\d+)+|[a-zæøå]\))\s')


def _listed(paragraph):
    """A line of the task's numbered list, numbered by Word or by hand."""
    return _numbered(paragraph) or bool(_TYPED_NUMBER.match(paragraph.text))


def _leads(paragraphs, index):
    """A line that only leads to the numbered questions under it ("Svar på disse:" over "1. Hvornår levede han?")."""
    if not paragraphs[index].text.strip().endswith(':') or index + 1 >= len(paragraphs):
        return False
    following = paragraphs[index + 1]
    if not _listed(following):
        return False
    level = lambda paragraph: int((paragraph._p.xpath('./w:pPr/w:numPr/w:ilvl/@w:val') or ['0'])[0])
    return not _listed(paragraphs[index]) or level(following) > level(paragraphs[index])


def sure_questions(paragraphs, answered=(), box=False):
    """The positions of paragraphs that are surely questions (sure_question), the only lines made bold.

    answered holds the positions with the answer written under them. In a task box a line that asks in words
    counts with the box's other questions ("Notér 2-3 detaljer … af personerne:" beside "… af rummene:"), so the
    box's questions look the same whatever the answer skipped."""
    def sure(index, among=False):
        paragraph = paragraphs[index]
        # A heading is never made bold, also a numbered one that asks ("2. Find adjektiver (tillægsord)").
        return not _heading(paragraph) and sure_question(paragraph.text, listed=_listed(paragraph), answered=index in answered,
                             among_questions=among, leads=_leads(paragraphs, index))
    found = {index for index in range(len(paragraphs)) if sure(index)}
    if box and found:
        found |= {index for index in range(len(paragraphs)) if found - {index} and sure(index, True)}
    return found


def _indent(paragraph, document):
    """Where the question's text starts, so its answer lines up under it (in twips)."""
    own = paragraph._p.xpath('./w:pPr/w:ind/@w:left') or paragraph._p.xpath('./w:pPr/w:ind/@w:start')
    if own and str(own[0]).lstrip('-').isdigit():
        return int(own[0])
    num = paragraph._p.xpath('./w:pPr/w:numPr/w:numId/@w:val')
    level = (paragraph._p.xpath('./w:pPr/w:numPr/w:ilvl/@w:val') or ['0'])[0]
    try:
        numbering = document.part.numbering_part.element
        abstract = numbering.xpath(f'./w:num[@w:numId="{num[0]}"]/w:abstractNumId/@w:val')[0] if num else None
        found = numbering.xpath(f'./w:abstractNum[@w:abstractNumId="{abstract}"]/w:lvl[@w:ilvl="{level}"]/w:pPr/w:ind/@w:left') if abstract else []
        if found:
            return int(found[0])
    except (AttributeError, IndexError, KeyError, NotImplementedError, ValueError):
        pass
    return 720 if num else 0


FILL_IN_INSTRUCTION = '''LÆRERENS SKEMA ELLER TABEL, DER SKAL UDFYLDES:
Består en opgave af lærerens tabel eller skema med tomme felter (fx udsagn, der skal placeres med kryds under
fagene), er svaret den samme tabel udfyldt: gengiv tabellen som én markdown-tabel med præcis lærerens kolonner,
kolonneoverskrifter, rækker og rækkefølge, og skriv kun i de tomme felter (fx X). Del aldrig tabellen op, og
tilføj ingen kolonner, forklaringer, tegnforklaring eller begrundelse, medmindre arket selv beder om det.
Beder arket om en begrundelse eller forklaring, står den under tabellen.

HULLER, DER SKAL UDFYLDES:
Har en opgave linjer med et hul til svaret (fx "1. A mí ______ gustan las tapas." eller en linje, der ender med en pil:
"Sí, me gusta el vino. →"), er svaret den samme linje med ordene skrevet ind i hullet eller efter pilen og kun dem med fed:
"1. A mí **me** gustan las tapas." Gengiv linjens tekst og nummer
ordret, skriv ingen understregning, og tilføj ingen forklaring eller ekstra linje, medmindre opgaven beder om det.'''

_ASKS_FOR_TEXT = re.compile(r'(?i)\b(?:begrund\w*|forklar\w*|argumenter\w*|uddyb\w*|kommenter\w*|explain\w*|justify\w*)\b')


def _cell_key(text):
    return re.sub(r'[^\w]+', '', _nfc(text).casefold())


def _blank_cell(cell):
    """Nothing in the cell yet. A picture or an equation of the teacher's is content too, also with no text beside it."""
    return not cell.text.strip() and not cell._tc.xpath('.//w:drawing|.//w:pict|.//w:object|.//m:oMath')


def markdown_tables(body):
    """The markdown tables in an answer as lists of rows (cells as text), separator rows left out."""
    return [[cells for _, cells in table] for table in _numbered_tables(body)]


def _row_cells(line):
    """A table row's cells. Only the outermost bars are its edges: "||5|7|" has an empty first cell, and without it every value stood one column off."""
    return [cell.strip() for cell in re.sub(r'^\||\|$', '', line).split('|')]


def _numbered_tables(body):
    """markdown_tables with each row as (its line in the answer, its cells)."""
    tables, current = [], []
    for number, line in enumerate(str(body or '').splitlines()):
        stripped = line.strip()
        if stripped.startswith('|') and stripped.count('|') >= 2:
            cells = _row_cells(stripped)
            if not all(re.fullmatch(r':?-{2,}:?', c) or not c for c in cells) or not any(cells):
                current.append((number, cells))
            elif len(current) >= 2:
                # A separator under a later row: that row heads a new table, also with no blank line before it.
                tables.append(current[:-1])
                current = current[-1:]
            continue
        if current:
            tables.append(current)
            current = []
    if current:
        tables.append(current)
    return tables


def _filled_in(rows, answer):
    """The answer is the teacher's own table with its empty cells written in (FILL_IN_INSTRUCTION): the same rows and
    columns, and every text of the teacher's in its own place. A merged cell is written once."""
    if [len(cells) for cells in rows] != [len(row) for row in answer]:
        return False
    seen = set()
    for cells, row in zip(rows, answer):
        for cell, value in zip(cells, row):
            own = _cell_key(cell.text)
            if own and id(cell._tc) not in seen and own != _cell_key(re.sub(r'<br\s*/?>', ' ', value)):
                return False
            seen.add(id(cell._tc))
    return True


def fill_teacher_tables(document, body, add_inline, written=None):
    """Write the answer table's values into the empty cells of the teacher's own tables; the number of rows filled.

    An answer that is the teacher's table filled in is taken cell by cell. Else rows are paired by their own text
    (the statement or its number), columns by their headings, so the teacher's layout, columns and order stay
    exactly as handed out. written (a set) gets the numbers of the answer's tables that now stand in the document;
    rows the teacher's table had no room for follow it under the same headings.
    """
    answers = markdown_tables(body)
    if not answers or not document.tables:
        return 0
    filled, done, placed = 0, set(), {}
    for table in document.tables:
        rows = [[cell for cell in row.cells] for row in table.rows]
        if len(rows) < 2:
            continue
        header = [_cell_key(cell.text) for cell in rows[0]]
        blank = {index for cells in rows for index, cell in enumerate(cells) if _blank_cell(cell)}
        whole = {id(answer) for answer in answers if _filled_in(rows, answer)}
        before = filled
        # Each teacher table takes the first answer table that fills it. One already written into an earlier table
        # comes last: a second table with the same columns and blank rows has its own answer table, while one answer
        # table may still fill two tables when nothing else does.
        for answer in sorted(answers, key=lambda other: (id(other) in done, id(other) not in whole)):
            columns = {}
            answer_header = [_cell_key(c) for c in answer[0]]
            for index, key in enumerate(header):
                # Two pairs side by side ("Engelsk | Dansk | Engelsk | Dansk"): the second heading is the second column.
                places = [i for i, other in enumerate(answer_header) if key and other == key][header[:index].count(key):]
                if places:
                    columns[index] = places[0]
            # A table without a heading row (fx city | blank) is paired by position, its first row included.
            if id(answer) in whole or not any(header[i] or i in columns for i in blank):
                columns = {}
            by_position = not columns and len(answer[0]) == len(header)
            if by_position:
                columns = {i: i for i in range(len(header))}
            if not columns:
                continue
            # The answer names the teacher's columns in the language of the task ("Adjetivo | Antónimo" for the
            # teacher's "Adjektiv | Antonym"): a filled heading row over rows with empty cells is still the heading,
            # and the rows under it take the answer's rows.
            if by_position and id(answer) not in whole and len(rows) > 1 and all(cell.text.strip() for cell in rows[0]) \
                    and any(not cell.text.strip() for cells in rows[1:] for cell in cells) \
                    and not any(_cell_key(c) in {_cell_key(x.text) for cells in rows[1:] for x in cells if x.text.strip()} for c in answer[0] if _cell_key(c)):
                by_position = False
            # The teacher's answer row has nothing of its own to be known by (a blank row, or only the label
            # that a merged cell shares with the heading row: "Svar | 1 | 2 | …" over empty cells). Such rows
            # take the answer's rows in order.
            data = answer if by_position else answer[1:]
            by_text = {}
            for column in range(max(map(len, answer))):  # The rows' names stand to the left of their values.
                for row in data:
                    if column < len(row) and _cell_key(row[column]):
                        by_text.setdefault(_cell_key(row[column]), []).append(row)
            used = set()
            for number, cells in enumerate(rows if by_position else rows[1:]):
                own = [_cell_key(c.text) for c in cells if c.text.strip()]
                # The row's words in their own column: "gammel" is also the answer in the row "ung". Rows that begin
                # alike ("yo" under each verb) take theirs in order, and no row is written twice.
                left = [row for row in data if id(row) not in used]
                named = [(columns[i], _cell_key(c.text)) for i, c in enumerate(cells) if i in columns and _cell_key(c.text)]
                in_place = lambda row: sum(i < len(row) and _cell_key(row[i]) == key for i, key in named)
                match = data[number] if id(answer) in whole else max(left, key=in_place, default=None)
                if match is not None and id(answer) not in whole and not in_place(match):
                    # In any cell of the answer only what stands in a column the answer has under no such heading.
                    elsewhere = [_cell_key(c.text) for i, c in enumerate(cells) if i not in columns and c.text.strip()]
                    match = next((row for k in sorted(elsewhere, key=len, reverse=True) for row in by_text.get(k, []) if id(row) not in used), None)
                if match is None and not by_position and all(k in header for k in own):
                    match = next(iter(left), None)
                if match is None:
                    continue
                used.add(id(match))
                wrote = False
                seen = set()
                for index, cell in enumerate(cells):
                    if id(cell._tc) in seen or not _blank_cell(cell) or index not in columns:
                        seen.add(id(cell._tc))
                        continue
                    seen.add(id(cell._tc))
                    value = match[columns[index]].strip() if columns[index] < len(match) else ''
                    if value:
                        for run in list(cell.paragraphs[0].runs):
                            run._r.getparent().remove(run._r)  # A blank cell may hold a space; the answer replaces it.
                        add_inline(cell.paragraphs[0], value)
                        wrote = True
                filled += wrote
            # Counted for this table: with the running total, a second table stopped at the first answer table
            # whose columns fit it, filled or not.
            if filled > before:
                done.add(id(answer))
                # What the answer has in a column of its own ("Begrundelse") stands nowhere yet: it keeps that table.
                there = {_cell_key(cell.text) for cells in rows for cell in cells} | {''}
                if all(_cell_key(value) in there for row in data for i, value in enumerate(row) if i not in columns.values()):
                    placed[id(answer)] = (table, placed.get(id(answer), (table, set()))[1] | used)
                break
        if written is not None:
            # The teacher's table word for word once more says nothing new.
            written.update(number for number, answer in enumerate(answers) if id(answer) not in done and _filled_in(rows, answer)
                           and not any(value and not cell.text.strip() for cells, row in zip(rows, answer) for cell, value in zip(cells, row)))
    for number, answer in enumerate(answers):
        if written is None or id(answer) not in placed:
            continue
        table, used = placed[id(answer)]
        left = [row for row in answer[1:] if id(row) not in used and any(row)]
        if left:
            built = _word_table(document, ([] if id(answer[0]) in used else [answer[0]]) + left, add_inline)
            gap = document.add_paragraph()._p  # Word shows two tables with nothing between them as one.
            table._tbl.addnext(gap)
            gap.addnext(built._tbl)
        written.add(number)
    return filled


_HEADING_LINE = re.compile(r'^\s*(?:#{1,6}\s+.+|\*\*[^*].*\*\*:?|.+\?\s*(?:\*\*)?)\s*$')


def fill_question_cells(document, body, add_inline):
    """Write each answer into the empty cell beside its question in the teacher's table; the number of rows filled.

    A sheet like "1. Hvad handler digtet om? | (blank)" asks for the answers in its own cells. The answer
    gives them under question headings ("### 1. Hvad handler digtet om?"), so each section goes in the blank
    cell of the row whose question it names. Used only when every such row gets its answer, so the
    teacher's sheet is never handed in half filled.
    """
    rows = []
    from lectio_core.books.answer_files import is_form
    for table in document.tables:
        if is_form(table._tbl):
            continue  # The book's skema for the answer (answer_files): its row labels ("TEXAS A/S") are no questions.
        for row in table.rows:
            cells, seen = [], set()
            for cell in row.cells:
                if id(cell._tc) not in seen:
                    seen.add(id(cell._tc));cells.append(cell)
            asked = [c for c in cells if c.text.strip()]
            blank = [c for c in cells if _blank_cell(c)]
            if len(asked) == 1 and blank and _key(asked[0].text):
                rows.append((_key(asked[0].text), blank[0], asked[0]))
    if not rows:
        return 0
    sections, current = {}, None
    for line in str(body or '').splitlines():
        if not line.strip():
            continue
        if _HEADING_LINE.match(line):
            key = _key(line)
            match = next((i for i, (own, _, _) in enumerate(rows) if _same(key, own) and i not in sections), None)
            if match is not None:
                current = match
                sections[current] = []
                continue
            if re.match(r'^\s*#{1,6}\s', line):
                current = None  # Another heading (the sheet's title, a closing section) is no answer to a row.
                continue
        if current is not None:
            sections[current].append(line)
    answered = [i for i, lines in sections.items() if any(l.strip() for l in lines)]
    if len(answered) < len(rows):
        return 0
    for index in answered:
        cell = rows[index][1]
        # The fixed rule: a question stands out in bold from its answer, also in the teacher's table; a note
        # beside it in the same cell keeps the teacher's look.
        asked = [p for p in rows[index][2].paragraphs if p.text.strip()]
        for position in sure_questions(asked, answered=range(len(asked))):
            _set_bold(asked[position], True)
        for run in list(cell.paragraphs[0].runs):
            run._r.getparent().remove(run._r)  # A blank cell may hold a space; the answer replaces it.
        paragraph = cell.paragraphs[0]
        for number, line in enumerate(l for l in sections[index] if l.strip() and not re.match(r'^\s*(?:-{3,}|\|[\s:|-]*\|)\s*$', l)):
            text = line.strip()
            bullet = re.match(r'^[-*•]\s+(.+)', text)
            if number:
                paragraph = cell.add_paragraph()
            add_inline(paragraph, ('• ' + bullet[1]) if bullet else re.sub(r'^#{1,6}\s+', '', text))
    return len(answered)


_PAIR = re.compile(r'^\s*(?:[-*•]\s*)?\(?(\w{1,3})\)?\s*(?:[-–—:=.)]|→|->)?\s*(\S(?:.{0,40}\S)?)\s*$')


def _label_row_tables(document):
    """The teacher's answer strips: a row of short labels ("Svar | 1 | 2 | … | 8") over one row of empty cells.

    Returns (label -> empty cell) for each such table, in the document's order.
    """
    found = []
    for table in document.tables:
        if len(table.rows) != 2:
            continue
        top, under = list(table.rows[0].cells), list(table.rows[1].cells)
        if len(top) != len(under) or len(top) < 3:
            continue
        cells = {}
        for label, cell in zip(top, under):
            key = _cell_key(label.text)
            # A merged "Svar" cell shows its text in both rows; it is the strip's name, not a place to answer.
            # Neither is a picture under its number.
            if not key or len(key) > 3 or cell._tc is label._tc or key in cells or not (cell.text.strip() or _blank_cell(cell)):
                continue
            cells[key] = cell
        if len(cells) >= 3 and len(cells) >= len(top) - 1:
            found.append(cells)
    return found


def fill_label_rows(document, body, add_inline):
    """Pairs in the answer ("1 – f", "1-f, 2-h", a table row "1 Deporte | f") written into the teacher's own answer strip.

    The lines that only give those pairs leave the answer: what stands in the strip is not repeated under it,
    also when the strip was filled from the answer's own copy of it. Returns (body, strips answered).
    """
    strips = _label_row_tables(document)
    if not strips:
        return body, 0
    lines = str(body or '').splitlines()
    answered = 0
    for cells in strips:
        labels = set(cells)
        # Candidate groups of lines: a run of pair lines, or one markdown table.
        groups, current, kind = [], [], ''
        def close():
            nonlocal current, kind
            if current:
                groups.append((kind, current))
            current, kind = [], ''
        for index, line in enumerate(lines):
            text = line.strip()
            if not text:
                continue
            if text.startswith('|'):
                if kind != 'table':
                    close()
                kind = 'table'
                current.append(index)
                continue
            parts = [part for part in re.split(r'\s*[,;]\s*', text) if part]
            pairs = [_PAIR.match(part) for part in parts]
            if parts and all(pairs) and all(_cell_key(m[1]) in labels for m in pairs):
                if kind != 'pairs':
                    close()
                kind = 'pairs'
                current.append(index)
            else:
                close()
        close()
        def values(kind, indexes):
            got = {}
            for index in indexes:
                text = lines[index].strip()
                if kind == 'pairs':
                    for part in re.split(r'\s*[,;]\s*', text):
                        m = _PAIR.match(part) if part else None
                        if m:
                            got.setdefault(_cell_key(m[1]), m[2].strip())
                else:
                    row = _row_cells(text)
                    if all(re.fullmatch(r':?-{2,}:?', c) or not c for c in row):
                        continue
                    # "1 Deporte | f" or "1 | Deporte | f": the label starts the row, the answer ends it.
                    m = re.match(r'^\(?(\w{1,3})\)?(?:[.):]|\b)', row[0]) if row and row[0] else None
                    if m and len(row) >= 2 and _cell_key(m[1]) in labels and row[-1]:
                        got.setdefault(_cell_key(m[1]), row[-1])
            return got
        written = {key: _cell_key(cell.text) for key, cell in cells.items() if cell.text.strip()}
        drop = set()
        for kind, indexes in groups:
            got = values(kind, indexes)
            if len(got) < max(3, len(labels) - 1):
                continue
            if not written:
                for key, value in got.items():
                    cell = cells[key]
                    for run in list(cell.paragraphs[0].runs):
                        run._r.getparent().remove(run._r)
                    add_inline(cell.paragraphs[0], value)
                written = {key: _cell_key(value) for key, value in got.items()}
                drop.update(indexes)
            elif all(written.get(key) == _cell_key(value) for key, value in got.items()):
                drop.update(indexes)  # The same answers once more: they already stand in the strip.
        if written:
            answered += 1
        lines = [line for index, line in enumerate(lines) if index not in drop]
    return '\n'.join(lines), answered


def answer_text_outside_tables(body, written):
    """The answer without the tables that now stand in the teacher's own (fill_teacher_tables' written); a table that
    answers another question stays."""
    gone = {line for number, table in enumerate(_numbered_tables(body)) if number in written for line in range(table[0][0], table[-1][0] + 1)}
    return '\n'.join(line for number, line in enumerate(str(body or '').splitlines()) if number not in gone)


def _without_copied_tables(document, body):
    """The answer without a table that stands in the sheet with the same words in every cell: nothing is filled in there."""
    tables = _numbered_tables(body)
    if not tables:
        return body
    plain = lambda text: ' '.join(re.sub(r'[^\w]+', ' ', _nfc(text).casefold()).split())
    own = [[[plain(cell.text) for cell in row.cells] for row in table.rows] for table in document.tables]
    gone = {line for table in tables if [[plain(cell) for cell in cells] for _, cells in table] in own
            for line in range(table[0][0], table[-1][0] + 1)}
    return '\n'.join(line for number, line in enumerate(str(body or '').splitlines()) if number not in gone) if gone else body


def _save_whole(document, target):
    """Saved through a file of its own and put in place whole (a fixed .tmp name was shared by two exports)."""
    import os
    import tempfile
    descriptor, temporary = tempfile.mkstemp(prefix='.' + target.stem[:40] + '-', suffix=target.suffix or '.docx', dir=target.parent)
    os.close(descriptor)
    try:
        document.save(temporary)
        os.replace(temporary, target)
    finally:
        Path(temporary).unlink(missing_ok=True)


def teacher_file(task, sources):
    """The teacher's Word file for a task: its own file, or the attachment it was read from
    ("1. Animal Farm - worksheet" is the attachment "1. Animal Farm - worksheet.docx")."""
    def usable(path):
        return bool(path) and Path(path).suffix.lower() == '.docx' and Path(path).is_file()
    for field in ('source_file', 'file', 'worksheet_source_file'):
        own = str(task.get(field) or '')
        if usable(own):
            return own
    title = ' '.join(_nfc(task.get('title')).split()).casefold()
    url = str(task.get('assignment_material_url') or '')
    for source in sources:
        path = str(source.get('source_file') or source.get('file') or '')
        if source is task or source.get('error') or not usable(path):
            continue
        name = ' '.join(re.sub(r'(?i)\.docx?$', '', _nfc(source.get('title'))).split()).casefold()
        if (title and name == title) or (url and source.get('url') == url):
            return path
    return ''


def _task_name_keys(task):
    from lectio_core.tasks.material_references import link_label
    names = {str(task.get('title') or ''), link_label(task.get('title') or ''), str(task.get('display_title') or '')}
    return {_key(name) for name in names if _key(name)}


def _is_teacher_copy(path):
    """The file is already a copy of the teacher's sheet (the combined writer paired it)."""
    try:
        from docx import Document
        from lectio_core.answers.document_presentation import TEACHER_SHEET
        return Document(path).core_properties.category == TEACHER_SHEET
    except Exception:
        return False


def answers_on_worksheets(files, body, tasks, worksheets, add_inline, key, sheet_fills=None, question_texts=(), figures=()):
    """Write each finished Word answer into a copy of its task's setup. A file without a setup stays as it is.

    sheet_fills: the checked marked answers per task key (sheet_fill); such a task's file is its sheet filled in.
    figures: the drawn figures (drawn_figures.take_drawn_figures); each goes above its caption line in the file that
    has it. Every file ends with the task-layout rule (task_layout.ensure_task_layout) against its task's sheets, also
    a file that keeps the combined writer's pairing."""
    from lectio_core.answers.task_layout import ensure_task_layout_file, sheet_paths
    sections = task_sections(body, tasks) if len(tasks) > 1 else {}
    for file in files:
        index = next((i for i, task in enumerate(tasks) if key(task) == key(file)), None)
        if index is None and len(tasks) == 1:
            index = 0
        if index is None:
            continue
        split = _answer_on_its_sheet(file, body, tasks, index, sections, worksheets, add_inline, key, sheet_fills, figures)
        own = [w for w in worksheets if key(w) == key(tasks[index])]
        # A setup paragraph split into its sentences (setup_answers.split_sentence_blocks) is still the setup's text.
        ensure_task_layout_file(file['path'], question_texts, sheet_paths([tasks[index]], own) + ([split] if split else []))


def _answer_on_its_sheet(file, body, tasks, index, sections, worksheets, add_inline, key, sheet_fills, figures=()):
    """answers_on_worksheets for one file: the task's sheet with its answer written in, saved over the file."""
    fill = (sheet_fills or {}).get(key(tasks[index]))
    if fill:
        from lectio_core.worksheets.sheet_fill import filled_document
        document = filled_document(fill, add_inline)
        _save_whole(document, Path(file['path']))
        return
    teacher = teacher_file(tasks[index], tasks)
    from lectio_core.answers.highlight_tasks import MARK
    # Other teacher answers were already paired by the combined writer. Only highlighting
    # needs per-task pairing when the lesson contains several different Word templates,
    # and a task file the combined writer could not pair (two teacher sheets in one lesson) is paired here.
    if teacher and not MARK.search(body) and (len(tasks) == 1 or _is_teacher_copy(file['path'])):
        return
    sheet = next((str(w.get('path')) for w in worksheets if key(w) == key(tasks[index]) and str(w.get('path') or '').lower().endswith('.docx') and Path(w['path']).is_file()), '')
    text = body if len(tasks) == 1 else '\n'.join(sections.get(index, []))
    split = set()
    if teacher and text.strip():
        document = _answer_sheet(teacher, text, add_inline)
        if document is None and tasks[index].get('teacher_sheet') and not _is_teacher_copy(file['path']):
            # The teacher's sheet is never replaced by a document built from scratch: the answer follows it.
            from lectio_core.worksheets.sheet_fill import sheet_with_answer_after
            document = sheet_with_answer_after(teacher, text, add_inline)
    else:
        document = answer_on_worksheet(sheet, text, add_inline) if sheet and text.strip() else None
        if document is None and sheet and text.strip():
            # The setup's lines never give way to a document written from scratch: what fits goes under its
            # question, an unanswered question keeps its room, and the rest follows the setup, reported as unplaced.
            document = answer_on_worksheet(sheet, text, add_inline, lenient=True)
        if document is not None and figures:
            # A drawn figure goes above its caption line; only the figures whose caption this file has.
            from lectio_core.answers.drawn_figures import add_drawn_figures
            have = {p.text.strip() for p in document.paragraphs}
            add_drawn_figures(document, [figure for figure in figures if figure.get('caption') in have])
        if document is not None and getattr(document, '_lectio_caption_answers', None):
            file['caption_answers'] = document._lectio_caption_answers
            file['caption_fill_ins'] = getattr(document, '_lectio_caption_fill_ins', [])
        split = set(getattr(document, '_lectio_split_lines', ()) or ())
    if document is not None:
        # An answer that follows the sheet because it has no place in it is reported with the file.
        gaps = getattr(document, '_lectio_box_gaps', None)
        if gaps and (gaps.get('unanswered') or gaps.get('unplaced')):
            file['box_gaps'] = gaps
        if teacher:
            from lectio_core.answers.document_presentation import TEACHER_SHEET
            document.core_properties.category = TEACHER_SHEET
            document.core_properties.comments = 'lectio-paired-source-v1'
            checks = getattr(document, '_lectio_highlight_checks', None)
            if checks is not None:
                file['highlight_checks'] = checks
        _save_whole(document, Path(file['path']))
        return split if not teacher else None


def task_sections(body, tasks):
    """The answer split at each task's own heading: {task index: lines}. Lines before the first heading are left out."""
    keys = [_task_name_keys(task) for task in tasks]
    sections, current = {}, None
    for line in str(body or '').splitlines():
        heading = re.match(r'^\s*#{1,3}\s+(.+)', line)
        if heading:
            key = _key(heading[1])
            # Its own title word for word first: "Besvar spørgsmålene til teksten om Matas" begins like another task's.
            match = next((i for i, own in enumerate(keys) if key in own),
                         next((i for i, own in enumerate(keys) if any(_same(key, k) for k in own)), None))
            if match is not None:
                current = match
                sections.setdefault(current, [])
                continue
        if current is not None:
            sections[current].append(line)
    return sections


def add_paragraph_border(paragraph, border):
    """A paragraph border in the place Word's schema requires, also when spacing or indent is already set."""
    paragraph._p.get_or_add_pPr().insert_element_before(border, *('w:' + name for name in (
        'shd', 'tabs', 'suppressAutoHyphens', 'kinsoku', 'wordWrap', 'overflowPunct', 'topLinePunct', 'autoSpaceDE', 'autoSpaceDN',
        'bidi', 'adjustRightInd', 'snapToGrid', 'spacing', 'ind', 'contextualSpacing', 'mirrorIndents', 'suppressOverlap', 'jc',
        'textDirection', 'textAlignment', 'textboxTightWrap', 'outlineLvl', 'divId', 'cnfStyle', 'rPr', 'sectPr', 'pPrChange')))


def _word_table(document, rows, add_inline, left=0):
    """A real, editable Word table (still at the end of the document) from an answer's markdown table."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt, Twips

    width = max(len(row) for row in rows)
    table = document.add_table(rows=len(rows), cols=width)
    properties = table._tbl.tblPr
    # The teacher's file may lack Word's "Table Grid", so the borders are set on the table itself.
    borders = OxmlElement('w:tblBorders')
    for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        edge = OxmlElement('w:' + side)
        for name, value in (('val', 'single'), ('sz', '4'), ('space', '0'), ('color', 'A6B4C6')):
            edge.set(qn('w:' + name), value)
        borders.append(edge)
    properties.append(borders)
    for old in properties.findall(qn('w:tblW')):
        properties.remove(old)
    full = OxmlElement('w:tblW')
    full.set(qn('w:w'), '5000')
    full.set(qn('w:type'), 'pct')
    properties.append(full)
    if left:
        indent = OxmlElement('w:tblInd')
        indent.set(qn('w:w'), str(left))
        indent.set(qn('w:type'), 'dxa')
        properties.append(indent)
    # Word follows the schema's order of these settings.
    order = ['tblStyle', 'tblpPr', 'tblOverlap', 'bidiVisual', 'tblStyleRowBandSize', 'tblStyleColBandSize', 'tblW', 'jc',
             'tblCellSpacing', 'tblInd', 'tblBorders', 'shd', 'tblLayout', 'tblCellMar', 'tblLook']
    ranked = sorted(properties, key=lambda node: order.index(node.tag.split('}')[1]) if node.tag.split('}')[1] in order else len(order))
    for node in ranked:
        properties.remove(node)
    properties.extend(ranked)
    # A column is as wide as its text needs, so "Aktivernes omsætningshastighed" does not break inside the word.
    # The page's text width as sheet_layout reads it (a file without margins has none), never below a narrow column.
    from lectio_core.worksheets.sheet_layout import text_width
    available = max(2000, text_width(document) // 635 - left)
    weights = [min(40, max((len(str(row[column])) for row in rows if column < len(row)), default=1)) + 4 for column in range(width)]
    widths = [available * weight // sum(weights) for weight in weights]
    for column, value in zip(table.columns, widths):
        column.width = Twips(value)
    keep = len(rows) <= 12
    for index, row in enumerate(rows):
        # A row is never split over two pages, and a short table stays on one page.
        table.rows[index]._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        for column in range(width):
            cell = table.cell(index, column)
            cell.width = Twips(widths[column])
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_before = paragraph.paragraph_format.space_after = Pt(3)
            paragraph.paragraph_format.keep_with_next = keep and index < len(rows) - 1
            value = row[column] if column < len(row) else ''
            add_inline(paragraph, value, bold=True) if index == 0 else add_inline(paragraph, value)
            if index == 0:
                shade = OxmlElement('w:shd')
                shade.set(qn('w:val'), 'clear')
                shade.set(qn('w:color'), 'auto')
                shade.set(qn('w:fill'), 'EDF3FA')
                cell._tc.get_or_add_tcPr().append(shade)
    return table


def _answer_blocks(lines):
    """An answer's lines with each table as one block; separator rows and "---" rules never reach the document."""
    blocks, table = [], []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith('|') and stripped.count('|') >= 2:
            table.append(stripped)
            continue
        if table:
            blocks.extend(('table', rows) for rows in markdown_tables('\n'.join(table)))
            table = []
        if not re.fullmatch(r'[-*_]{3,}', stripped):
            blocks.append(('text', line))
    if table:
        blocks.extend(('table', rows) for rows in markdown_tables('\n'.join(table)))
    return blocks


TASK_MARK_PREFIX = 'lectio_task_'


def appended_task_mark(key):
    """The hidden Word bookmark on the heading of a task that follows the teacher's sheet."""
    return TASK_MARK_PREFIX + hashlib.sha256(str(key).encode()).hexdigest()[:20]


def _mark_paragraph(paragraph, name, number):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    start = OxmlElement('w:bookmarkStart')
    start.set(qn('w:id'), str(number))
    start.set(qn('w:name'), name)
    end = OxmlElement('w:bookmarkEnd')
    end.set(qn('w:id'), str(number))
    paragraph._p.append(start)
    paragraph._p.append(end)


def _append_markdown(document, heading, lines, add_inline, mark=None, mark_number=88000):
    """A task that has no place in the teacher's sheet follows it under its own heading, as written.

    The mark tells where this task starts, also when the file has no heading styles to tell it by.
    """
    styles = {style.name for style in document.styles}

    def heading_paragraph(text, level):
        # The teacher's file may lack Word's built-in heading styles; then the heading is bold text.
        name = f'Heading {level}'
        if name in styles:
            return document.add_paragraph(text, style=name)
        paragraph = document.add_paragraph()
        paragraph.add_run(text).bold = True
        return paragraph

    first = heading_paragraph(heading, 1)
    if mark:
        _mark_paragraph(first, mark, mark_number)
    for kind, line in _answer_blocks(lines):
        if kind == 'table':
            _word_table(document, line, add_inline)
            document.add_paragraph()
            continue
        text = line.strip()
        if not text:
            continue
        sub = re.match(r'^(#{2,6})\s+(.+)', text)
        if sub:
            heading_paragraph(sub[2].replace('**', ''), min(3, len(sub[1])))
            continue
        bullet = re.match(r'^[-*•]\s+(.+)', text)
        paragraph = document.add_paragraph()
        add_inline(paragraph, ('• ' + bullet[1]) if bullet else text)


def answer_in_teacher_document(body, sources, add_inline):
    """A copy of the teacher's worksheet with each answer under its question, or None when it does not fit.

    When the lesson has other tasks too (fx book exercises beside the teacher's sheet), the sheet holds only
    its own task's answer and the others follow under their own headings, so each can be told apart.
    """
    tasks = [task for task in sources if task.get('source_kind') in {'opgave', 'case'} and not task.get('error')]
    owners = {}
    for index, task in enumerate(tasks):
        path = teacher_file(task, sources)
        if path:
            owners.setdefault(path, []).append(index)
    if len(owners) != 1:
        return None
    path, own = next(iter(owners.items()))
    others = [i for i in range(len(tasks)) if i not in own]
    if not others:
        return _answer_sheet(path, body, add_inline)
    sections = task_sections(body, tasks)
    if any(i not in sections for i in others) or not any(i in sections for i in own):
        return None
    document = _answer_sheet(path, '\n'.join(line for i in own for line in sections.get(i, [])), add_inline)
    if document is None:
        return None
    from lectio_core.tasks.material_references import link_label
    from lectio_core.tasks.processed_tasks import task_key
    for index in others:
        _append_markdown(document, link_label(tasks[index].get('title') or 'Opgave'), sections[index], add_inline,
                         appended_task_mark(task_key(tasks[index])), 88000 + index)
    return document


def _title_and_lines(paragraphs):
    """The setup's title and what follows it. A setup that begins with its first question ("1. Hvilke årsager …?") has no
    title: taken for one, it stood without its answer, which came under question 2."""
    first = paragraphs[0] if paragraphs else None
    if first is not None and _TYPED_NUMBER.match(first.text) and not _heading_style(first) and getattr(first.style, 'name', '') != 'Title':
        return '', paragraphs
    return first.text if first is not None else '', paragraphs[1:]


def answer_on_worksheet(path, body, add_inline, lenient=False):
    """The student's own task setup (opgaveopsætning) with each answer under its question, or None when it does not fit.

    The setup's questions are plain text ("1. Gå ind på …"), so they are known by the answer's own question headings.
    What the answer shows is then exactly the setup: its heading, picture and text, in its order. The answer is first
    fitted to the setup (setup_answers): items answered on their own line, sentences split, captions left unanswered,
    figures moved to their question. lenient: what still has no place follows the setup instead of giving None, so
    the setup's lines never give way to a document written from scratch.
    """
    # An answer marked only by the setup's marks ("a. Dos veces al año.", "**2.**") gets the setup's question back.
    from docx import Document
    from lectio_core.worksheets.sheet_labels import with_sheet_questions
    from lectio_core.worksheets import setup_answers
    document = Document(path)
    try:
        body = with_sheet_questions(body, [p.text for p in _title_and_lines(document.paragraphs)[1]])
    except Exception:
        pass
    captions = setup_answers.captions(document)
    caption_keys = {_key(p.text) for p in captions}
    keys = Counter(key for key in (_key(p.text) for p in _title_and_lines(document.paragraphs)[1] if p.text.strip()) if key not in caption_keys)
    body = setup_answers.split_inline_items(setup_answers.flat_bold_items(body, keys), keys)
    from lectio_core.answers.question_formatting import line_key
    before = {line_key(p.text) for p in document.paragraphs}
    if setup_answers.split_sentence_blocks(document, body):
        document._lectio_split_lines = {line_key(p.text) for p in document.paragraphs} - before
    brackets = lambda text: set(re.findall(r'\[[^\[\]\n]+\]', str(text or '')))
    held = brackets(body)
    body, unanswered_captions = setup_answers.without_caption_answers(body, caption_keys)
    # The fill-in lines that went with a caption's answer, so only their notes go (setup_answers.without_gone_fill_ins).
    caption_fill_ins = sorted(held - brackets(body))
    title, lines = _title_and_lines(document.paragraphs)
    questions = [p.text for p in lines if p.text.strip() and _key(p.text) not in caption_keys]
    body = setup_answers.place_leading_lines(body, questions, title)
    # The answer marks the setup's lines as headings or bold lines ("**a. ¿Cuántas veces …?**" under "#### 1. Preguntas:").
    headings =[_key(match[1] or match[2]) for match in re.finditer(r'(?m)^\s*(?:#{2,6}\s+(.+)|\*\*([^*\n]+)\*\*\s*:?\s*)$', str(body or ''))]
    document = _answer_sheet(document, body, add_inline, question_keys_from=headings, lenient=lenient, skip=caption_keys)
    if document is not None and unanswered_captions:
        document._lectio_caption_answers = unanswered_captions
        document._lectio_caption_fill_ins = caption_fill_ins
    if document is None:
        return None
    # In the app's own setup the answer's sub-headings become real headings under the title, as the setup's own section
    # lines ("Pararbejde") are; on the teacher's own Word sheet (_answer_sheet without this step) they stay bold labels.
    subheadings_as_headings(document)
    from lectio_core.answers.document_presentation import is_answer_label
    for paragraph in list(document.paragraphs):
        if is_answer_label(paragraph.text):  # "Spørgsmål" belongs to the sheet, never to an answer.
            paragraph._p.getparent().remove(paragraph._p)
    return document


def subheadings_as_headings(document):
    """The answer's own Markdown sub-headings ("##### Eksempeltekst", "###### Fictional SMS") written into the app's
    setup get a Word heading style, as the setup's own section labels have ("Pararbejde"): the answer's highest level is
    Heading 2, each level deeper one more (the user's own file: Eksempeltekst Heading 2, Fictional SMS under it Heading 3).
    Only a short label, never a question, a sentence or a label with a colon, so a heading never takes an answer; the
    line under it keeps its own look. A document without the style keeps the bold line. The teacher's own Word sheet
    never gets this step: there rule 1 holds, no new headings, and the sub-heading stays a bold label."""
    from docx.text.paragraph import Paragraph
    found = [(node, level) for node, level in getattr(document, '_lectio_subheadings', ()) if node.getparent() is not None]
    if not found:
        return 0
    top, changed = min(level for _, level in found), 0
    for node, level in found:
        paragraph = Paragraph(node, document._body)
        text = paragraph.text.strip()
        if not text or len(text.split()) > 8 or re.search(r'[.?!:;]$', text) or _TYPED_NUMBER.match(text) or node.getparent().tag != W + 'body':
            continue
        try:
            paragraph.style = document.styles['Heading ' + str(min(4, 2 + level - top))]
        except KeyError:
            continue
        for run in paragraph.runs:
            run.bold = None
        changed += 1
    return changed


_GAP = re.compile(r'_{3,}')
_OPEN_ARROW = re.compile(r'(?:→|->|=>)\s*$')
_ANSWER_MARK = re.compile(r'^\s*(?:#{1,6}\s+)?(?:(?:\d+|[a-zæøå])[.)]\s+|[-*•]\s+)?', re.I)


def _gap_parts(text):
    """The line's text around its gaps. A line that ends in an arrow ("Sí, me gusta el vino. →") has its gap after the arrow."""
    parts = _GAP.split(text)
    if len(parts) < 2 and _OPEN_ARROW.search(text):
        return [text.rstrip() + ' ', '']
    return parts


def _gap_words(part):
    """The teacher's words between two gaps as a pattern: whole words when the teacher has a space between them and the
    gap. The "y" of "Los niños ____ y ____ mucho." is not the one in "leyeron"; the "ing" of "walk____ing" is no word."""
    words = r'\s*'.join(re.escape(piece) for piece in part.split())
    if not words:
        return ''
    return (r'(?<!\w)' if re.match(r'\s+\w', part) else '') + words + (r'(?!\w)' if re.search(r'\w\s+$', part) else '')


def _gap_pattern(text):
    """The teacher's line as a pattern, with each gap as what is written in it. None when it is nothing but gaps.

    A gap ends the first time the words after it stand in the line, and that place is never tried again (the atomic
    groups): four gaps against a long line of the answer's stopped the whole app. Gaps side by side get a word each."""
    parts = _gap_parts(_nfc(text).strip())
    if len(parts) < 2 or len(re.findall(r'[^\W\d_]', ''.join(parts))) < 3:
        return None
    flexible = [_gap_words(part) for part in parts]
    return re.compile('^' + flexible[0] + ''.join(r'(?>\s*(\S.*?)' + (r'\s*' + piece if piece else r'\s+') + ')' for piece in flexible[1:-1])
                      + r'\s*(\S.*?)\s*' + flexible[-1] + '$', re.I)


def _write_in_gaps(paragraph, fills):
    """The answer in the teacher's own line: the line's own look, and only what was written in bold. A gap without a
    word stays a gap, so the student sees that it is open."""
    import copy
    pieces, gaps = _gap_parts(paragraph.text), _GAP.findall(paragraph.text)
    first = next((run for run in paragraph.runs if run.text.strip()), None)
    look = copy.deepcopy(first._r.rPr) if first is not None and first._r.rPr is not None else None
    for run in list(paragraph.runs):
        run._r.getparent().remove(run._r)
    for index, piece in enumerate(pieces):
        word = fills[index] if index < min(len(fills), len(pieces) - 1) else ''
        for text, bold in ((piece, False), (word, True) if word else (gaps[index] if index < len(gaps) else '', False)):
            if not text:
                continue
            run = paragraph.add_run(text)
            if look is not None:
                run._r.insert(0, copy.deepcopy(look))
            run.bold = bold
            # Marks the line as filled in, so the later typography pass leaves its bold word alone. Invisible to the reader.
            run.font.no_proof = bold or None


def fill_teacher_gaps(document, body):
    """Lines with a gap answered in the gap. Returns what is left of the answer and the lines that were filled."""
    from docx.text.paragraph import Paragraph
    lines = body.splitlines()
    used, filled = set(), []
    for node in document.element.body.xpath('.//w:p'):
        paragraph = Paragraph(node, document)
        pattern = _gap_pattern(_ANSWER_MARK.sub('', _nfc(paragraph.text)))  # without its own typed number, as the answer's line
        if pattern is None:
            continue
        for index, line in enumerate(lines):
            clean = _ANSWER_MARK.sub('', _nfc(line)).replace('**', '').strip()
            match = pattern.match(clean) if index not in used else None
            # A heading that repeats the sheet's line, gaps and all, answers nothing.
            if match and not any('_' in group for group in match.groups()):
                used.add(index)
                _write_in_gaps(paragraph, list(match.groups()))
                filled.append(paragraph)
                break
    return '\n'.join(line for index, line in enumerate(lines) if index not in used), filled


def bold_teacher_questions(path):
    """The student's copy of a teacher's sheet: each question stands out in bold, up to the sheet's first appendix."""
    from docx import Document

    document = Document(path)
    changed = False
    from lectio_core.tasks.lyrics import lyric_lines
    lyric = lyric_lines([p.text.strip() for p in document.paragraphs])
    for paragraph, in_lyrics in zip(document.paragraphs, lyric):
        text = paragraph.text.strip()
        if re.match(r'(?i)^(?:bilag|appendix|attachment)\s+\d+\b', text):
            break
        # Only a sure question: "1.1 (10 %) Redegør …" or "Hvad …?"; the case text and its headings keep their look.
        if text and not in_lyrics and not _heading(paragraph) and sure_question(text, listed=_listed(paragraph)):
            changed = _set_bold(paragraph, True) or changed
    if changed:
        _save_whole(document, Path(path))


def _use_font(paragraphs, font):
    """An answer in the sheet's own typeface, so question and answer read as one document."""
    if font:
        for paragraph in paragraphs:
            for run in paragraph.runs:
                run.font.name = font


def _write_answer(document, anchor, lines, add_inline):
    """The answer lines written under a question: in the teacher's empty box under it when there is one."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt, Twips
    from docx.text.paragraph import Paragraph
    font = next((run.font.name for run in anchor.runs if run.text.strip() and run.font.name), None)
    left = _indent(anchor, document)
    after = anchor._p
    # The teacher's empty box under the question is where the answer goes.
    box = writing_box(anchor._p)
    copies = []
    if box is None:
        text_boxes = writing_text_boxes(anchor._p)
        if text_boxes:
            box, copies = text_boxes[0], text_boxes[1:]
    if box is not None:
        empty_writing_box(box)
        after = OxmlElement('w:p')
        box.append(after)
        left = 0
    placeholder = after if box is not None else None
    blocks = _answer_blocks(lines)
    for position, (kind, line) in enumerate(blocks):
        if kind == 'table':
            if position and blocks[position - 1][0] == 'table':
                # Word shows two tables with nothing between them as one.
                element = OxmlElement('w:p')
                after.addnext(element)
                after = element
            built = _word_table(document, line, add_inline, left)
            _use_font([cell_paragraph for row in built.rows for cell in row.cells for cell_paragraph in cell.paragraphs], font)
            table = built._tbl
            table.getparent().remove(table)
            after.addnext(table)
            after = table
            continue
        element = OxmlElement('w:p')
        after.addnext(element)
        after = element
        paragraph = Paragraph(element, anchor._parent)
        text = line.strip()
        bullet = re.match(r'^[-*•]\s+(.+)', text)
        quote = re.match(r'^>\s?(.*)', text)
        # An answer's own sub-heading reads as one: bold, and never left alone at the foot of a page.
        subheading = bool(re.match(r'^#{1,6}\s+', text))
        text = re.sub(r'^#{1,6}\s+', '', text)
        if subheading and not text.startswith('**'):
            text = '**' + text + '**'
        fmt = paragraph.paragraph_format
        fmt.keep_with_next = subheading or bool(re.fullmatch(r'\*\*[^*]+\*\*', text))
        fmt.left_indent = Twips(left + (340 if bullet or quote else 0))
        fmt.space_after = Pt(10 if position == len(blocks) - 1 else 3)
        if position and blocks[position - 1][0] == 'table':
            fmt.space_before = Pt(8)
        if bullet:
            fmt.first_line_indent = Twips(-200)
            add_inline(paragraph, '• ' + bullet[1])
        elif quote:
            borders = OxmlElement('w:pBdr')
            rule = OxmlElement('w:left')
            for name, value in (('val', 'single'), ('sz', '12'), ('space', '8'), ('color', 'A6B4C6')):
                rule.set(qn('w:' + name), value)
            borders.append(rule)
            add_paragraph_border(paragraph, borders)
            add_inline(paragraph, quote[1])
        else:
            add_inline(paragraph, text)
        if subheading:
            # Remembered with its Markdown level: in the app's own setup it becomes a real heading (subheadings_as_headings).
            document._lectio_subheadings = getattr(document, '_lectio_subheadings', []) + [(paragraph._p, len(re.match(r'^#+', line.strip())[0]))]
        _use_font([paragraph], font)
    if placeholder is not None:
        box.remove(placeholder)
        # A table cell must end with a paragraph, also when the answer ends with a table.
        if box[-1].tag != W + 'p':
            box.append(OxmlElement('w:p'))
        # The text box's fallback copy shows the same answer in readers without modern shapes.
        import copy as _copy
        for other in copies:
            for child in list(other):
                other.remove(child)
            for child in box:
                other.append(_copy.deepcopy(child))


def _shared_start(a, b):
    """How many leading characters two keys have in common."""
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def _needs_answer(box, index):
    """A line of a task box that must have an answer under it: each question, except a first line that only leads
    to numbered sub-questions ("Hvad ved I om Hamilton?" over "1. Hvornår levede han?")."""
    if not _box_question(box, index):
        return False
    return index > 0 or not any(_numbered(paragraph) for paragraph in box[1:])


def fill_task_boxes(document, body, add_inline, strict=True):
    """Answers written into the teacher's task boxes: one-cell tables that each hold one task ("I skal arbejde med
    sangen Yorktown …" with its numbered sub-questions). Each answer section goes into the box it belongs to, under
    the sub-question it answers, or under the box's own instruction. False when the answer does not fit the boxes.

    strict=False (the teacher's own sheet): a box the answer skips stays empty, and a section that fits no line of
    the sheet follows it under its own heading, so no answer is lost. document._lectio_box_gaps tells both, for the
    check that asks the model to put them right: {'unanswered': [questions], 'unplaced': [headings]}."""
    from docx.shared import Pt
    boxes = []
    for table in document.tables:
        cells = table._tbl.findall('./' + W + 'tr/' + W + 'tc')
        if len(cells) != 1:
            continue
        cell = table.cell(0, 0)
        paragraphs = [p for p in cell.paragraphs if p.text.strip()]
        if paragraphs and len(' '.join(p.text for p in paragraphs)) >= 20:
            boxes.append(paragraphs)
    if not boxes:
        return False
    title = _key(next((p.text for p in document.paragraphs if p.text.strip()), ''))
    # The sheet's own lines outside the boxes (its title, "Læs om Herman Bang herunder og understreg …"): an empty
    # heading that repeats one has nothing to put in a box.
    outside = {_key(p.text) for p in document.paragraphs if p.text.strip()}
    sections, current = [], None
    for line in str(body or '').splitlines():
        if re.match(r'^\s*#{1,6}\s+', line):
            current = [_key(line), [], re.sub(r'^\s*#{1,6}\s+', '', line).replace('**', '').strip()]
            sections.append(current)
        elif current is not None and line.strip():
            current[1].append(line)
    sections = [section for section in sections if not ((section[0] == title or section[0] in outside) and not section[1])]
    # Each section belongs to the box whose first line it repeats (the AI may join the box's first two lines).
    owner, used, placed, unplaced = [], set(), [], []
    for section in sections:
        key, lines = section[0], section[1]
        best = max(((index, _shared_start(key, _key(box[0].text))) for index, box in enumerate(boxes) if index not in used),
                   key=lambda pair: pair[1], default=(None, 0))
        if best[0] is None or best[1] < 30:
            if strict:
                return False
            if not lines:
                continue  # "## Arbejdsark til Fattigliv" over the whole answer: an empty heading puts nothing anywhere.
            if any(_same(key, other) for other in outside):
                return False  # It answers a line of the sheet outside the boxes: the sheet's own questions take it.
            unplaced.append(section)
            continue
        placed.append(section)
        owner.append(best[0])
        used.add(best[0])
    if not placed or (strict and len(used) != len(boxes)):
        return False
    sections = placed
    written = {}
    unanswered = {index: [i for i in range(len(box)) if _needs_answer(box, i)] for index, box in enumerate(boxes)
                  if index in used or _box_question(box, 0)}
    for (_, lines, _), index in zip(sections, owner):
        box = boxes[index]
        keys = [_key(p.text) for p in box]
        whole = ' '.join(keys)
        named = {i for line in lines for i, other in enumerate(keys) if i and (_key(line) == other or _same(_key(line), other))}
        answers, pending, current_anchor = {}, [], 0
        for line in lines:
            key = _key(line)
            match = next((i for i, other in enumerate(keys) if i and key == other),
                         next((i for i, other in enumerate(keys) if i and _same(key, other)), None))
            if match is not None:
                if pending:
                    _answers_before(answers, pending, box, named, match)
                    pending = []
                current_anchor = match
                answers.setdefault(match, [])
                pending = None
                continue
            if re.fullmatch(r'\s*\*\*[^*]+\*\*\s*', line) and key and key in whole:
                continue  # The question repeated in bold: it is already in the box.
            if pending is None:
                answers[current_anchor].append(line)
            else:
                pending.append(line)
        if pending:
            _answers_before(answers, pending, box, named, len(box))
        for position, answer in sorted(answers.items(), key=lambda pair: -pair[0]):
            if not answer:
                continue
            anchor = box[position]
            anchor.paragraph_format.keep_with_next = True
            _write_answer(document, anchor, answer, add_inline)
        written[index] = {i for i, answer in answers.items() if answer}
        unanswered[index] = [i for i in unanswered.get(index, []) if not answers.get(i)]
    for index, box in enumerate(boxes):
        # The fixed rule: every sure question in the sheet stands out in bold, the box's first line as well as the
        # ones under it, answered or not. The teacher's headings, instructions and notes keep their look.
        for position in sure_questions(box, written.get(index, ()), box=True):
            _set_bold(box[position], True)
            if position:
                box[position].paragraph_format.space_before = Pt(10)
    for _, lines, heading in unplaced:
        _append_markdown(document, heading, lines, add_inline)
    document._lectio_box_gaps = {
        'unanswered': [' '.join(boxes[index][i].text.split()) for index in sorted(unanswered) for i in unanswered[index]],
        'unplaced': [heading for _, _, heading in unplaced]}
    return True


def _answers_before(answers, pending, box, named, match):
    """The answer lines that come before the box's next named question (match), each under the line it answers.

    They answer the line above that question, unless that line is itself a question the answer gave no heading:
    then they answer the line before it ("### Notér … af rummene:" with "Noter … af personerne:" left out).
    A line that opens with a word only one such question has ("Personerne: børnene er …") answers that question.
    At the box's end the same holds: "### Hvad er Bangs opfordring til læserne?" with its answer and "Hvilket
    problem …?" left out puts the answer under the opfordring, never under the question the model skipped.
    """
    target = max(0, match - 1)
    while target and target not in named and _box_question(box, target):
        target -= 1
    first = max((i + 1 for i in named if i < match), default=0)
    open_lines = [i for i in range(first, match) if i not in named]
    keys = {i: _key(box[i].text) for i in open_lines}
    for line in pending:
        label = re.match(r'^\s*(?:[-*•]\s+)?(?:\*\*)?([^\W\d_][^:*\n]{1,40}?)(?:\*\*)?\s*:', line)
        word = _key(label[1]) if label else ''
        hits = [i for i in open_lines if word and re.search(r'(?<!\w)' + re.escape(word) + r'(?!\w)', keys[i])]
        if len(hits) == 1:
            target = hits[0]
        answers.setdefault(target, []).append(line)


def _marks_choice(line):
    """Bold on a part of the line, with plain text beside it: a choice marked among the teacher's options."""
    text = re.sub(r'^\s*(?:#{1,6}\s+|[-•*]\s+)', '', str(line)).strip()
    return bool(re.search(r'\*\*[^*\n]+\*\*', text)) and bool(re.search(r'\w', re.sub(r'\*\*[^*\n]+\*\*', ' ', text).split(':', 1)[-1]))


def _append_left(document, body, add_inline):
    """What is left of the answer once its gaps are written into the sheet follows the sheet under its own heading
    ("**Øvelse 1**" over "- mano: Correcto" when only øvelse 3 has gaps), so no answer is lost. A line the sheet
    already has word for word is left out, and so is a heading with nothing left under it (øvelse 3, all in its
    gaps). document._lectio_box_gaps names the headings as unplaced, for the check."""
    def plain(text):
        # "- historia: Correcto" and the sheet's NFD "historia: Correcto." are one line, whatever the marks around it.
        text = re.sub(r'^\s*(?:#{1,6}\s+|[-•*]\s+)', '', _nfc(text)).replace('**', '')
        return ' '.join(re.sub(r'[^\w]+', ' ', text.casefold()).split())
    from lectio_core.answers.missing_notes import placeholder_line
    cells = [c for t in document.tables for r in t.rows for c in r.cells]
    texts = [[text for text in (plain(p.text) for p in part.paragraphs) if text] for part in (document, *cells)]
    sheet = {text for part in texts for text in part} | {plain(c.text) for c in cells}

    def written_off(text):
        """Several lines of the sheet in a row, written on one ("Romanen er bygget op i fire dele: - Barndom … - Læreår …")."""
        for part in texts:
            for start, first in enumerate(part):
                if text.startswith(first + ' '):
                    joined = first
                    for following in part[start + 1:]:
                        joined += ' ' + following
                        if len(joined) >= len(text):
                            break
                    if joined == text:
                        return True
        return False
    sections = [['Svar', []]]
    for line in str(body or '').splitlines():
        heading = re.match(r'^\s*(?:#{1,6}\s+(.+?)|\*\*([^*\n]+)\*\*\s*:?)\s*$', line)
        if heading:
            sections.append([(heading[1] or heading[2]).replace('**', '').strip(), []])
        # "Historia: **Substantiv** / Verbum / Ikke i sangen" is the sheet's own line with one choice marked: an answer.
        # A place the student fills in ("Samarbejde: [skriv navne]") is told on the list of gaps, not written here.
        elif line.strip() and not placeholder_line(line) and (_marks_choice(line) or not (plain(line) in sheet or written_off(plain(line)))):
            sections[-1][1].append(line)
    sections = [section for section in sections if section[1]]
    for heading, lines in sections:
        _append_markdown(document, heading, lines, add_inline)
    if sections:
        gaps = getattr(document, '_lectio_box_gaps', None) or {}
        document._lectio_box_gaps = {'unanswered': list(gaps.get('unanswered', [])),
                                     'unplaced': list(gaps.get('unplaced', [])) + [heading for heading, _ in sections]}
    return document


def _without_copied_lyrics(body, lyrics):
    """The answer without its copy of the lyrics that stand in the sheet: they are no answer, and a speaker tag names no
    question ("[HAMILTON]" is not the sheet's "Hamilton"). Only the whole song written off; a passage quoted as the
    answer stays."""
    from lectio_core.tasks.lyrics import lyric_lines
    plain = lambda text: ' '.join(_nfc(text).split())
    lyrics = {plain(text) for text in lyrics}
    if not lyrics:
        return body
    lines, part, copied = str(body or '').splitlines(), [], set()
    for number, line in enumerate([*lines, '#']):
        if not re.match(r'\s*(?:#|\*\*)', line):
            part.append(number)
            continue
        same = [i for i, sung in zip(part, lyric_lines([lines[i] for i in part])) if sung and plain(lines[i]) in lyrics]
        if len({plain(lines[i]) for i in same}) > 0.75 * len(lyrics):
            copied.update(same)
        part = []
    return '\n'.join(line for number, line in enumerate(lines) if number not in copied) if copied else body


def _answer_sheet(path, body, add_inline, question_keys_from=None, lenient=False, skip=()):
    """The teacher's sheet at path (or an opened document) with the answer written into it, or None when the answer
    does not fit it. skip: line keys that are never questions (the setup's captions). lenient (with
    question_keys_from): an unanswered question keeps its room and what found no place follows the sheet."""
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt, Twips
    from docx.text.paragraph import Paragraph

    document = path if hasattr(path, 'paragraphs') else Document(path)
    data_labels = set()
    from lectio_core.answers.highlight_document import highlight_teacher_document
    body, highlighting = highlight_teacher_document(document, body)
    if highlighting is not None and not highlighting['found']:
        # The Word attachment may only contain the instructions for a text on a website.
        # Keep the quotation answer when none of its text is present in this template.
        return None
    body, gaps = fill_teacher_gaps(document, body)
    answered_gaps = {paragraph._p for paragraph in gaps}
    # Each task stands in its own box (a one-cell table): its answers go into that box. Also after the marks of a
    # task done in the sheet's own text ("understreg vigtige sætninger"): the boxes below it still get their answers.
    if not gaps and fill_task_boxes(document, body, add_inline, strict=question_keys_from is not None):
        return document
    from lectio_core.tasks.lyrics import is_speaker_tag, lyric_lines
    # Lyrics pasted into the sheet ("[HAMILTON] / What?") are the text studied, never its questions.
    in_lyrics = lyric_lines([p.text.strip() for p in document.paragraphs])
    paragraphs = [p for p, sung in zip(document.paragraphs, in_lyrics) if p.text.strip() and not sung]
    body = _without_copied_lyrics(body, [p.text for p, sung in zip(document.paragraphs, in_lyrics) if p.text.strip() and sung])
    # The questions stand in the sheet's own table with a blank cell beside each: the answers go in those cells.
    loose = [p for p in paragraphs if p._p not in answered_gaps and (_numbered(p) or p.text.strip().endswith('?'))]
    if document.tables and not loose and not markdown_tables(body) and fill_question_cells(document, body, add_inline):
        return document
    if question_keys_from is None:
        questions = [p for p in paragraphs if p._p not in answered_gaps and (_numbered(p) or p.text.strip().endswith('?'))]
    else:
        # The sheet's first line is its title, even when the answer has the same heading, and so is the title written
        # once more under it ("Opgave 21.7: LEGO …" under "Opgave 21.7: Lego …"): nothing to answer, never a question.
        from lectio_core.answers.repeated_headings import same_heading
        title, after_title = _title_and_lines(paragraphs)
        # A label of the task's own data ("• Mælk:" over "• Før: pris = 10 kr./liter …") names data, not a question:
        # the answer's line with that label stays the answer's own label over its calculation, after the data.
        data_labels = {_key(p.text) for p, following in zip(paragraphs, paragraphs[1:])
                       if re.fullmatch(r'(?:[-•*–]\s*)?[^:\d]{1,40}:', p.text.strip()) and len(p.text.split()) <= 4 and re.search(r'\d', following.text)}
        questions = [p for p in after_title if p._p not in answered_gaps and not same_heading(p.text, title)
                     and _key(p.text) not in skip and _key(p.text) not in data_labels and any(_same(_key(p.text), key) for key in question_keys_from)]
        if not questions:
            if not (gaps or lenient):
                return None
            # One text for the whole task, under no heading but the task's own title: it stands under the setup's
            # last line. The title is not written a second time, and the setup's lines are not left empty above it.
            whole = [line for line in str(body or '').splitlines()
                     if not (re.match(r'^\s*#{1,6}\s+', line) and same_heading(re.sub(r'^\s*#{1,6}\s+', '', line).replace('**', ''), title))]
            if lenient and not gaps and len(paragraphs) > 1 and any(line.strip() for line in whole) \
                    and not any(re.match(r'^\s*#{1,6}\s+', line) for line in whole):
                while whole and not whole[0].strip():
                    whole.pop(0)
                for line in paragraphs[1:]:
                    _set_bold(line, True)
                _write_answer(document, paragraphs[-1], whole, add_inline)
                return document
            document = _append_left(document, body, add_inline)
            if not gaps and getattr(document, '_lectio_box_gaps', None):
                # No question of the setup is named at all: the answer follows the setup whole, as it was written.
                # That is the answer's own form, not a part that failed to find its place (placement_notes).
                document._lectio_box_gaps['whole'] = True
            return document
    # A sheet to fill in (a table with empty cells) is answered in its own cells.
    written = set()
    filled = fill_teacher_tables(document, body, add_inline, written)
    if filled:
        body = answer_text_outside_tables(body, written)
    body = _without_copied_tables(document, body)
    # "1 – f, 2 – h …" under a matching task is the content of the teacher's "Svar | 1 | 2 | …" strip.
    body, strips = fill_label_rows(document, body, add_inline)
    filled = filled or strips
    filled = filled or bool(gaps) or bool(highlighting)
    few = len(questions) < 2
    # A section of the sheet that the answer repeats as its own heading ("Summary" with "Write a short summary …"
    # under it) is answered there too, even though it is neither numbered nor a question.
    heading_keys = [_key(m[1] or m[2]) for m in re.finditer(r'(?m)^\s*(?:#{1,6}\s+(.+)|\*\*([^*\n]+)\*\*\s*:?\s*)$', body)]
    sections = set()
    if question_keys_from is None:
        known = {p._p for p in questions}
        for p in paragraphs[1:]:
            if p._p in known or p._p in answered_gaps or not _key(p.text):
                continue
            if any(_same(_key(p.text), key) for key in heading_keys):
                questions.append(p)
                sections.add(p._p)
        order = {p._p: i for i, p in enumerate(paragraphs)}
        questions.sort(key=lambda p: order[p._p])
    # Beside a filled table the answer's own headings tell which of the sheet's lines are questions too ("1: Karakteriser …").
    if few and question_keys_from is None and not highlighting and not (filled and sections):
        if not filled:
            return None
        sheet = '\n'.join([p.text for p in paragraphs] + [c.text for t in document.tables for r in t.rows for c in r.cells])
        # The sheet asks for a reason too: the written part follows the table, nothing else is added but a table of the
        # answer's that has no place in the teacher's own.
        asked, heading_keys = bool(_ASKS_FOR_TEXT.search(sheet)), {_key(p.text) for p in paragraphs}
        for kind, line in _answer_blocks(body.splitlines()):
            if kind == 'table':
                document.add_paragraph()
                _word_table(document, line, add_inline)
            elif asked:
                text = line.strip()
                if not text or _key(text) in heading_keys or re.match(r'^#{1,2}\s', text):
                    continue
                paragraph = document.add_paragraph()
                add_inline(paragraph, re.sub(r'^#{1,6}\s+', '', re.sub(r'^[-*•]\s+', '• ', text)))
        return document
    question_keys = [_key(p.text) for p in questions]
    # One of several lines in one paragraph ("b. Billie Holiday / - Who was … / - What was …"), written on one line in the answer.
    whole_keys = [_key(' '.join(p.text.split())) for p in questions]
    # The answer may leave out the address a line of the sheet ends with ("… og tal om forskellen: https://…").
    sheet_keys = [{_key(p.text), _key(re.sub(r'\s*https?://\S+\s*$', '', p.text)) or _key(p.text)} for p in paragraphs]
    other_keys = {key for p, keys in zip(paragraphs, sheet_keys) if p not in questions for key in keys}
    answers = {index: [] for index in range(len(questions))}
    current = None
    place = {p._p: i for i, p in enumerate(paragraphs)}
    joined, dropped = set(), []
    lines = [line for line in body.splitlines() if line.strip()]
    # The answer's own table keeps every row, also one with a number from the task ("| Afskrivninger | 1.200 |").
    own_rows, table = set(), []
    for index, line in enumerate([*lines, '']):
        if line.strip().startswith('|'):
            table.append(index)
            continue
        if any(_key(lines[i]) and _key(lines[i]) not in other_keys for i in table):
            own_rows.update(table)
        table = []
    # The sheet's lines written once more under the question: (index in its answer, their places in the sheet), and by
    # index those that stand above the question.
    again, above = [], {}

    def settle(following):
        """They are in the document already when they stand between this question and the next one the answer names.
        The same words from elsewhere on the sheet are the answer ("Hunden er stor." made of "stor – er – hunden")."""
        if current is None:
            return  # The answer names none of the questions.
        gone = {index for index, places in again if any(i < following for i in places)}
        # The text over the question written off before the answer begins: lines in the sheet's order, a real sentence
        # among them. A single line may be a quotation, short ones the numbers of a budget, and both are the answer.
        copied, at = [], -1
        for index, line in enumerate(answers[current]):
            if index not in gone:
                at = next((i for i in above.get(index, ()) if i > at), None)
                if at is None:
                    break
                copied.append(line)
        else:
            copied = []  # Nothing else is written there.
        if len(copied) > 1 and any(len(line.split()) >= 10 for line in copied):
            gone.update(range(index))
        # Under a heading that asks nothing (the sheet's title) lines from over it are the head of the sheet, no answer.
        if questions[current]._p in sections and all(index in gone or index in above for index in range(len(answers[current]))):
            gone.update(above)
        answers[current] = [line for index, line in enumerate(answers[current]) if index not in gone]
        again.clear()
        above.clear()

    for number, line in enumerate(lines):
        if is_speaker_tag(line):
            # "[HAMILTON]" in a song the answer repeats names who sings; it is never the sheet's own line "Hamilton".
            (dropped if current is None else answers[current]).append(line)
            continue
        key = _key(line)
        # A sheet can repeat the same question in each section ("Argumentér for jeres valg …" under every
        # piece of music): each repeat answers the next occurrence, in the teacher's order.
        heading_line = bool(re.match(r'^\s*(?:#{1,6}\s|\*\*[^*]+\*\*\s*:?\s*$)', line))
        # A section bar is only taken as the answer's place when the answer names it as a heading.
        candidates = [i for i, q in enumerate(question_keys) if (_same(key, q) or key == whole_keys[i]) and (heading_line or questions[i]._p not in sections)]
        # The question itself word for word, before one that only begins or ends like it ("… i omsætningen for Matas?").
        candidates = [i for i in candidates if key in (question_keys[i], whole_keys[i])] or candidates
        if question_keys_from is not None and not heading_line and current is not None:
            # The model's own order and question marks come before likeness: a plain line under the question the
            # model wrote it under ("Valgt hændelse: en offentlig kampagne …" under 3.) stays there, even when its
            # words end like another line of the setup. Only the setup's line itself, word for word and further on,
            # opens that question.
            candidates = [i for i in candidates if key == question_keys[i] and i > current]
            if not candidates and (key == question_keys[current] or key in question_keys and is_question_prompt(line)):
                continue  # The setup's line repeated word for word stands in the document already.
        match = next((i for i in candidates if current is None or i > current), candidates[0] if candidates else None)
        if match is not None:
            # One heading for two sheet lines in a row ("5. ¿Qué deportes …? ¿Qué deportes te gustan …?"): the
            # answer follows the last of them, so neither stands empty above it.
            while heading_line and match + 1 in candidates and place[questions[match + 1]._p] == place[questions[match]._p] + 1:
                joined.add(match)
                match += 1
            if current is not None:
                settle(place[questions[match]._p] if match > current else len(paragraphs))
            current = match
            continue
        if number not in own_rows and key in other_keys and not (heading_line and key in data_labels and current is not None):
            if current is None or heading_line or not key or key in skip:
                continue  # The teacher's own title, section bars, intro lines and captions are already in the document.
            # "1. Faktura:" with the answer's own number, where the sheet's line has none, is a list the student sorts.
            sorted_here = bool(_TYPED_NUMBER.match(line))
            places = [i for i, p in enumerate(paragraphs) if i > place[questions[current]._p] and key in sheet_keys[i]
                      and not (sorted_here and not _TYPED_NUMBER.match(p.text) and not _numbered(p))]
            if places:
                again.append((len(answers[current]), places))
            else:
                above[len(answers[current])] = [i for i in range(place[questions[current]._p]) if key in sheet_keys[i]]
        if current is not None:
            answers[current].append(line)
        else:
            dropped.append(line)
    settle(len(paragraphs))
    answered = [i for i, lines in answers.items() if lines]
    # The fixed rule: a question stands out in bold from the answer under it, also in the teacher's own sheet, and
    # only a sure question (sure_question): "B. Besvar spørgsmålene til teksten." and a section bar keep their look.
    # With gaps or marks answered in place, only the questions that get an answer here are known to be questions.
    order = {p._p: i for i, p in enumerate(paragraphs)}
    known = {order[q._p] for i, q in enumerate(questions) if q._p not in sections and (i in answered or not (gaps or highlighting))}
    with_answer = {order[questions[i]._p] for i in answered}
    for position in sure_questions(paragraphs, with_answer) & known:
        if not (_numbered(paragraphs[position]) and _task_instruction(document, paragraphs[position])):
            _set_bold(paragraphs[position], True)
    if question_keys_from is not None:
        # A setup is only used when every question has its answer; otherwise nothing may go missing.
        # A line that only leads to the questions under it ("1. Preguntas:") has nothing of its own to answer.
        leads = {i for i in range(len(questions) - 1) if not answers[i] and questions[i].text.strip().endswith(':')
                 and place[questions[i + 1]._p] == place[questions[i]._p] + 1}
        if len(set(answered) | joined | leads) < len(questions) and not lenient:
            # Only the gaps found their place ("**Øvelse 3**" all in the sheet's gaps): the rest follows the sheet.
            return _append_left(document, body, add_inline) if gaps else None
        # An answer line before the first of the setup's questions would be lost: the setup does not fit, or, lenient,
        # it follows the setup under its own heading and is reported as unplaced.
        dropped = [line for line in dropped if line.strip() and not re.match(r'^\s*(?:#{1,6}\s|\*\*[^*]+\*\*\s*:?\s*$)', line)]
        if dropped and not lenient:
            return None
        if lenient and dropped and not answered and questions:
            # The answer names none of the setup's lines: it is one text for the whole task. It stands under the
            # task's last line, never after the setup under a second heading with the lines above left empty.
            last = len(questions) - 1
            answers[last] = dropped
            answered = [last]
            joined |= set(range(last))
            dropped = []
        # Lenient, a question the model named but that got no answer under it keeps its room; it is told with the
        # file (box_gaps, setup_answers.placement_notes), so the student sees it on the list of what is missing.
        # A line that only sets the task for the items answered right under it ("Afgør om de fremhævede led er …"
        # over its sentences) is no question of its own; a numbered line or one that asks ("3. Vælg …") is.
        sets_task = {i for i in range(len(questions) - 1) if place[questions[i + 1]._p] == place[questions[i]._p] + 1
                     and answers[i + 1] and not _numbered(questions[i]) and not _TYPED_NUMBER.match(questions[i].text)
                     and not questions[i].text.strip().endswith('?')}
        # "Læs om …, og understreg vigtige sætninger." is answered by the marks in the text itself.
        from lectio_core.answers.highlight_tasks import asks_for_highlighting
        marked = {i for i in range(len(questions)) if highlighting and asks_for_highlighting(questions[i].text)}
        unanswered = [' '.join(questions[i].text.split()) for i in range(len(questions))
                      if not answers[i] and i not in joined | leads | sets_task | marked] if lenient else []
        if dropped:
            _append_markdown(document, 'Svar', dropped, add_inline)
        if dropped or unanswered:
            document._lectio_box_gaps = {'unanswered': unanswered, 'unplaced': ['Svar'] if dropped else []}
        # The setup's own line that the answer names as its bold item and answers right under it (a sentence to
        # analyse, an event to assess) is a question of the setup and bold, whatever its words; captions never are.
        for index in answered:
            line = questions[index]
            if not _heading(line) and not (_numbered(line) and _task_instruction(document, line)):
                _set_bold(line, True)
    elif len(answered) < (1 if highlighting else max(2, len(questions) // 2)) and not (filled and answered):
        if highlighting:
            # The marks are in the teacher's text, but the other answers found no question here: they follow the
            # sheet as written, never dropped, and the check sends them back to be put under the sheet's questions.
            left = [line for line in body.splitlines() if line.strip() and _key(line) not in other_keys]
            # The sheet's instructions to mark the text are no answer either ("**Focus on Old Major's speech …**").
            if any(not re.match(r'^\s*#{1,6}\s+', line) and _key(line) not in question_keys for line in left):
                _append_markdown(document, 'Svar', left, add_inline)
                headings = [re.sub(r'^\s*#{1,6}\s+', '', line).replace('**', '').strip() for line in left if re.match(r'^\s*#{1,6}\s+', line)]
                document._lectio_box_gaps = {'unanswered': [], 'unplaced': headings or ['Svar']}
        elif filled:
            return _append_left(document, body, add_inline)  # Only the gaps or a table found a place: the rest follows the sheet.
        return document if filled else None

    for index in answered:
        anchor = questions[index]
        section = anchor._p in sections
        if not section:
            anchor = _instruction_under(anchor, paragraphs, questions)
        else:
            anchor = _instruction_under(anchor, paragraphs, questions, always=True)
        if section or anchor._p is not questions[index]._p:
            # The teacher's own section bar and instruction keep their look; the answer follows the instruction.
            _write_answer(document, anchor, answers[index], add_inline)
            continue
        # The question stands clear of the answer above it and stays with its own answer.
        if not highlighting:
            anchor.paragraph_format.space_before = Pt(16)
            anchor.paragraph_format.space_after = Pt(6)
            anchor.paragraph_format.keep_with_next = True
        _write_answer(document, anchor, answers[index], add_inline)
    if question_keys_from is None and dropped:
        return _append_left(document, '\n'.join(dropped), add_inline)  # An answer under a heading the sheet does not have is told, never lost.
    return document


def _heading_style(paragraph):
    try:
        name = paragraph.style.name or ''
    except (AttributeError, KeyError):
        return False
    return bool(re.match(r'(?i)(?:heading|overskrift|rubrik)\s*\d', name))


def _after_task_material(anchor, questions):
    """The place of the answer to a task heading: after what the teacher put under it, never before it.

    Under a heading (Word heading style) the teacher's instruction and material (a table to read, a text) come
    first. The answer goes in the teacher's own empty box or text field when one stands there, and otherwise
    after the last of that material. None when the heading has nothing of its own under it.
    """
    from docx.oxml import OxmlElement
    from docx.text.paragraph import Paragraph
    if not _heading_style(anchor):
        return None
    known = {q._p for q in questions}
    text = lambda node: ''.join(node.xpath('.//w:t/text()')).strip()
    own, sibling = [], anchor._p.getnext()
    while sibling is not None and sibling.tag in (W + 'p', W + 'tbl'):
        if sibling.tag == W + 'p':
            if sibling in known:
                break
            if text(sibling) and _heading_style(Paragraph(sibling, anchor._parent)):
                break
        own.append(sibling)
        sibling = sibling.getnext()
    holds = lambda node: node.tag == W + 'tbl' or bool(text(node)) or bool(node.xpath('.//w:drawing|.//m:oMath|.//w:txbxContent'))
    while own and not holds(own[-1]):
        own.pop()
    if not own:
        return None
    # The teacher's empty answer box or text field: the line it stands under leads to it.
    for node in [anchor._p] + [n for n in own if n.tag == W + 'p']:
        if _writing_area(node):
            return Paragraph(node, anchor._parent)
    last = own[-1]
    if last.tag == W + 'p' and text(last):
        return Paragraph(last, anchor._parent)
    # The material ends with a table or a picture: the answer starts on the line after it.
    following = last.getnext()
    if following is None or following.tag != W + 'p' or holds(following):
        following = OxmlElement('w:p')
        last.addnext(following)
    return Paragraph(following, anchor._parent)


def _instruction_under(anchor, paragraphs, questions, always=False):
    """Where the answer to a short heading goes: after the teacher's instruction under it, when that instruction
    leads to the writing space (it ends with ':' or an empty box follows). Otherwise directly under the heading."""
    # A task's own heading ("2. Gennemsigtige ord.") keeps the teacher's order: heading, instruction, material, answer.
    placed = _after_task_material(anchor, questions)
    if placed is not None:
        return placed
    if not always and (_numbered(anchor) or anchor.text.strip().endswith('?')):
        return anchor
    position = next((i for i, p in enumerate(paragraphs) if p._p is anchor._p), None)
    if position is None or position + 1 >= len(paragraphs):
        return anchor
    following = paragraphs[position + 1]
    if any(following._p is q._p for q in questions):
        return anchor
    # Only the very next element may be the instruction: nothing of the teacher's in between is skipped.
    sibling = anchor._p.getnext()
    while sibling is not None and sibling.tag == W + 'p' and not ''.join(sibling.itertext()).strip() \
            and not sibling.xpath('.//w:drawing|.//m:oMath|.//w:txbxContent'):
        sibling = sibling.getnext()
    if sibling is not following._p:
        return anchor
    if following.text.strip().endswith(':') or _writing_area(following._p):
        return following
    return anchor


_ASKING_LINE = re.compile(r'(?i)^\s*(?:find|forklar|beskriv|sammenlign|undersøg|vurd[eé]r|analys[eé]r|diskut[eé]r|redegør|giv|lav|skriv|not[eé]r|nævn|hvad|hvem|hvordan|hvorfor|hvilke?|hvor|hvornår)\b')


def _box_question(paragraphs, index):
    """A line in a teacher's task box that asks something, and so stands out in bold like every other question.

    "Hvilken genre er det? Er genren fakta eller fiktion?" and "Notér 2-3 detaljer … af rummene:" ask, also as the
    box's first line. A line ending in ":" that leads to numbered items under it ("Svar på disse:") is the box's
    instruction, and so is a note ("Jeg har sat en hjælp ind").
    """
    paragraph = paragraphs[index]
    text = ' '.join(paragraph.text.split())
    if _numbered(paragraph):
        return True
    if text.endswith(':') and index + 1 < len(paragraphs) and _numbered(paragraphs[index + 1]):
        return False
    return '?' in text or bool(_ASKING_LINE.match(text))


def teacher_outline(path):
    """The teacher's own setup as the exact headings an answer must use, or [] when the sheet has no clear setup.

    A sheet with task boxes (one-cell tables, like "Opgave om sangen Yorktown") gives each box's first line as a
    heading and its sub-questions as bold lines under it; a sheet with Word-numbered questions gives each question
    as a heading. These are exactly the lines the answer is written under in the teacher's own document.
    """
    try:
        from docx import Document
        document = Document(path)
    except Exception:
        return []
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    from lectio_core.answers.highlight_tasks import asks_for_highlighting
    lines, boxed = [], False
    for node in document.element.body:
        if node.tag == W + 'p':
            # A task done in the sheet's own text ("Læs om Herman Bang herunder og understreg vigtige sætninger.")
            # has its own heading, so its marks have a place in the answer, in the teacher's order.
            text = ' '.join(Paragraph(node, document).text.split())
            if text and asks_for_highlighting(text):
                lines.append('### ' + text)
            continue
        if node.tag != W + 'tbl':
            continue
        table = Table(node, document)
        if len(table._tbl.findall('./' + W + 'tr/' + W + 'tc')) != 1:
            continue
        paragraphs = [p for p in table.cell(0, 0).paragraphs if p.text.strip()]
        if not paragraphs or len(' '.join(p.text for p in paragraphs)) < 20:
            continue
        boxed = True
        lines.append('### ' + ' '.join(paragraphs[0].text.split()))
        for index in range(1, len(paragraphs)):
            # Each question in the box, also "Noter 2-3 detaljer … af personerne:" under "… af rummene:".
            if _box_question(paragraphs, index):
                lines.append('**' + ' '.join(paragraphs[index].text.split()) + '**')
    if boxed:
        return lines
    numbered = [' '.join(p.text.split()) for p in document.paragraphs if p.text.strip() and _numbered(p)]
    return ['### ' + text for text in numbered] if len(numbered) >= 2 else []


def unmarked_text_tasks(answer, outline):
    """What to tell the AI about the sheet's tasks done in its own text that the answer has no marks for.

    "### Læs om Herman Bang herunder og understreg vigtige sætninger." in the setup asks for underlined sentences
    (=={understreg}…==) in the teacher's text; an answer without any mark leaves that task undone. [] when done.
    """
    from lectio_core.answers.highlight_tasks import MARK, asks_for_colours, asks_for_highlighting
    asks = [re.sub(r'^\s*#{1,6}\s+', '', line) for line in outline or [] if line.startswith('###') and asks_for_highlighting(line)]
    if not asks or MARK.search(str(answer or '')):
        return []
    notation = '==tekst== eller =={farve}tekst==' if asks_for_colours(*asks) else '=={understreg}sætning=='
    return ['Opgaven "' + text + '" er ikke løst: skriv under overskriften "### ' + text + '" de ordrette sætninger fra lærerens tekst som '
            + notation + ', én pr. linje, så appen kan markere dem i selve teksten.' for text in asks]


def outline_gaps(answer, outline):
    """The teacher's setup lines that the answer does not have word for word, in the teacher's order."""
    have = []
    for line in str(answer or '').splitlines():
        if re.match(r'^\s*(?:#{1,6}\s+|\*\*)', line):
            have.append(_key(line))
    gaps, position = [], 0
    for line in outline:
        key = _key(line)
        # The AI may join a box's first two lines into one heading, as the boxes allow (fill_task_boxes).
        found = next((i for i in range(position, len(have)) if have[i] == key or _same(have[i], key) or _shared_start(have[i], key) >= 30), None)
        if found is None:
            gaps.append(line)
        else:
            position = found + 1
    return gaps
