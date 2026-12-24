"""A task is never split over two pages: its line, its material (quote, figure, table) and its answer stand together.

Word's own page-flow properties do it, never empty lines (the user's rule of 16/11: "ikke fordelt på siderne men stå
samlet"). keep_tasks_together sets them, and clears them where they do not belong, so every block is a real block:

1. a block is a task line (question or instruction) with what belongs to it: the material right under it, the answer's
   paragraphs, calculations and tables; several instruction lines in a row are one block; an empty table after the
   answer (leftover writing room, an empty grid) is no part of it and ties nothing to a page;
2. inside a block every paragraph keeps its lines together and is kept with the next, except the block's last line,
   which is never kept with the next: the block does not tie itself to the next task, and no chain of "keep with next"
   is longer than one block (Word gives up on a chain longer than a page, so a document of one chain protects nothing);
3. an instruction that only leads into the next block (no answer of its own) is kept with it, and a heading or section
   bar with its first text (keep_headings): a task's heading and lead-in stay with its first answerable part while
   the whole fits a page (the full page, not room()'s margin);
4. a table that fits on a page is never split: its rows cannot break and are kept with each other; a table longer than
   a page may split between rows, and then repeats its header row;
5. a block taller than a page keeps its line, its material and the start of the answer together, then each
   calculation (formula, numbers, result) and each table by itself; it may break between them;
6. in the teacher's box (a one-row table) each question and its answer are a block too; the box row does not break
   when it fits on a page, and when it is longer it breaks between items, not inside one (Word; LibreOffice does not
   honour "keep with next" inside a table row).
"""
import re

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
M = '{http://schemas.openxmlformats.org/officeDocument/2006/math}'
WP = '{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}'
# A line of a calculation written as text: "Lageromkostninger = 15.000 × 0,80 × 0,15", "= 1.800 kr. pr. år."
_CALCULATION = re.compile(r'=\s*\S|^\s*[\d.,]+\s*[×x*/+−-]\s*[\d.,]+')


def _text(node):
    return ''.join(node.xpath('.//w:t/text()'))


def _on(node):
    return node is not None and node.get(W + 'val', 'true').lower() not in ('0', 'false', 'off', 'none')


def is_math(node):
    return node.tag == W + 'p' and node.find('.//' + M + 'oMath') is not None


def has_picture(node):
    return bool(node.xpath('.//w:drawing|.//w:pict|.//w:object'))


def breaks_page(node):
    if node.tag != W + 'p':
        return False
    props = node.find(W + 'pPr')
    return any(br.get(W + 'type') == 'page' for br in node.iter(W + 'br')) or (
        props is not None and (props.find(W + 'sectPr') is not None or _on(props.find(W + 'pageBreakBefore'))))


def is_empty(node):
    return node.tag == W + 'p' and not _text(node).strip() and not is_math(node) and not has_picture(node) and not breaks_page(node)


def _style_keeps(node, document):
    """keepNext the paragraph has from its style chain (a heading style), without its own setting."""
    style = node.xpath('./w:pPr/w:pStyle/@w:val')
    try:
        styles = document.styles.element
    except Exception:
        return False
    seen = set()
    ident = style[0] if style else None
    while ident and ident not in seen:
        seen.add(ident)
        found = styles.xpath(f'./w:style[@w:styleId="{ident}"]')
        if not found:
            return False
        keep = found[0].find(W + 'pPr/' + W + 'keepNext') if found[0].find(W + 'pPr') is not None else None
        if keep is not None:
            return _on(keep)
        base = found[0].xpath('./w:basedOn/@w:val')
        ident = base[0] if base else None
    return False


def keeps(node, document=None):
    """The paragraph is kept with the next: its own keepNext, else its style's."""
    own = node.find(W + 'pPr/' + W + 'keepNext') if node.find(W + 'pPr') is not None else None
    if own is not None:
        return _on(own)
    return bool(document is not None and _style_keeps(node, document))


def _keep(node, on=True, document=None):
    """keepNext on (with keepLines) or off. Off removes the paragraph's own setting, and writes it switched off when
    the style would keep it. Returns True when the paragraph changed."""
    from lxml import etree
    from lectio_core.worksheets.sheet_layout import _set
    props = node.find(W + 'pPr')
    before = etree.tostring(props) if props is not None else b''
    if on:
        _set(node, 'keepNext')
        _set(node, 'keepLines')
    else:
        if props is None or props.find(W + 'keepNext') is None:
            if not (document is not None and _style_keeps(node, document)):
                return False
        _set(node, 'keepNext', False)
        if document is not None and _style_keeps(node, document):
            from docx.oxml import OxmlElement
            off = OxmlElement('w:keepNext')
            off.set(W + 'val', '0')
            props = node.find(W + 'pPr')
            style = props.find(W + 'pStyle')
            (style.addnext(off) if style is not None else props.insert(0, off))
    props = node.find(W + 'pPr')
    return before != (etree.tostring(props) if props is not None else b'')


def _lines_together(node):
    from lectio_core.worksheets.sheet_layout import _set
    _set(node, 'keepLines')


# ---------------------------------------------------------------- heights

def _cell_width(table, document):
    from lectio_core.worksheets.sheet_layout import text_width
    widths = [int(w) for w in table.xpath('./w:tblGrid/w:gridCol/@w:w') if str(w).isdigit()]
    room = text_width(document) / 12700
    if not widths:
        return [room]
    total = sum(widths) / 20
    scale = min(1.0, room / total) if total else 1.0
    return [w / 20 * scale for w in widths]


def height(node, document, width=None):
    """A rough height in points of a paragraph or a table, as sheet_layout.paragraph_height measures paragraphs."""
    from lectio_core.worksheets.sheet_layout import paragraph_height, text_width
    if node.tag == W + 'tbl':
        return sum(_row_height(row, node, document) for row in node.findall(W + 'tr'))
    value = paragraph_height(node, document)
    if width is not None:
        # In a cell the text has the cell's width, not the page's.
        full = text_width(document) / 12700
        characters = len(_text(node))
        size = 11.0
        lines = max(1, -(-int(characters * size * 0.5) // max(int(width) - 10, 30)))
        base = max(1, -(-int(characters * size * 0.5) // max(int(full), 72)))
        value += (lines - base) * size * 1.17
    if is_math(node):
        # A fraction or a root stands about twice as high as a line of text.
        value += 14 if node.find('.//' + M + 'f') is not None or node.find('.//' + M + 'rad') is not None else 2
    return value


def _row_height(row, table, document):
    widths = _cell_width(table, document)
    tallest, column = 0.0, 0
    for cell in row.findall(W + 'tc'):
        span = cell.xpath('./w:tcPr/w:gridSpan/@w:val')
        span = int(span[0]) if span and str(span[0]).isdigit() else 1
        width = sum(widths[column:column + span]) or widths[-1]
        column += span
        inner = sum(height(child, document, width) if child.tag == W + 'p' else height(child, document)
                    for child in cell if child.tag in (W + 'p', W + 'tbl'))
        tallest = max(tallest, inner)
    exact = row.xpath('./w:trPr/w:trHeight/@w:val')
    if exact and str(exact[0]).isdigit():
        tallest = max(tallest, int(exact[0]) / 20)
    return tallest + 4


def room(document):
    from lectio_core.worksheets.sheet_layout import page_room
    return page_room(document) * 0.9


# ---------------------------------------------------------------- tables

def _row_props(row):
    from docx.oxml import OxmlElement
    props = row.find(W + 'trPr')
    if props is None:
        props = OxmlElement('w:trPr')
        before = row.find(W + 'tblPrEx')
        (before.addnext(props) if before is not None else row.insert(0, props))
    return props


def _row_flag(row, tag, on=True):
    from docx.oxml import OxmlElement
    props = _row_props(row)
    for node in props.findall(W + tag):
        props.remove(node)
    if on:
        props.append(OxmlElement('w:' + tag))


def keep_table(table, document, with_next):
    """A table that fits on a page stands whole on one page: no row breaks, and each row is kept with the next (and
    the last with what follows when with_next). A longer table may break between rows; its first row is repeated as
    the header on the next page, and is kept with the first row under it."""
    rows = table.findall(W + 'tr')
    if not rows:
        return
    fits = height(table, document) <= room(document)
    for index, row in enumerate(rows):
        if _row_height(row, table, document) <= room(document):
            _row_flag(row, 'cantSplit')
        last = index == len(rows) - 1
        on = (not last or with_next) if fits else index == 0 and len(rows) > 1
        for paragraph in row.iter(W + 'p'):
            if paragraph.getparent().getparent() is not row:
                continue  # a nested table keeps its own
            _keep(paragraph, on, document)
            _lines_together(paragraph)
    if not fits and len(rows) > 1:
        _row_flag(rows[0], 'tblHeader')


# ---------------------------------------------------------------- blocks

def is_section_box(table):
    from lectio_core.worksheets.sheet_layout import is_section_box as box
    return box(table)


def blocks(nodes, roles, sheet=None):
    """The blocks of one container's children (body or cell), in order: [dict(items=[…], lead=bool)].

    roles: {paragraph: role} from question_formatting.task_lines. A block runs from a task line over its material and
    its answer, up to the next task line, a heading, a page break, or the first line of the sheet's text after the
    answer (that belongs to what follows). Text right under a task line with no answer after it is no part of it."""
    found, current = [], None

    def close():
        if current is None:
            return
        items = current['items']
        while items and (is_empty(items[-1]) or (not current['answered'] and items[-1].tag == W + 'p'
                                                 and roles.get(items[-1]) == 'text')):
            items.pop()
        current['lead'] = bool(items) and all(roles.get(item) == 'instruction' for item in items)
        found.append(current)

    for node in nodes:
        role = roles.get(node)
        if node.tag == W + 'p' and role in ('question', 'instruction'):
            if current is not None and current['items'] and current['items'][-1] is node.getprevious() \
                    and all(roles.get(item) in ('question', 'instruction') for item in current['items']):
                # Task lines right under each other with nothing between (one sentence over several lines, an
                # instruction over its first question) are one block.
                current['items'].append(node)
                continue
            close()
            current = dict(items=[node], answered=False)
            continue
        if current is None:
            continue
        if node.tag == W + 'p' and (role == 'heading' or breaks_page(node)):
            close()
            current = None
            continue
        if node.tag == W + 'tbl' and is_section_box(node):
            # The teacher's section box ("Analysis") is a heading of what follows, kept with its first block.
            close()
            current = None
            continue
        if node.tag == W + 'tbl':
            # The teacher's own table after an answer belongs to what follows; so does an empty one (writing room
            # left over, an empty grid): it is no part of the task, and kept in the block it would make the block
            # too tall for a page, so its heading and lead-in lose their keep and stand alone at a page foot.
            if current['answered'] and not _text(node).strip() and not has_picture(node):
                close()
                current = None
                continue
            if current['answered'] and sheet is not None and _text(node).strip() and _key(_text(node)) in sheet:
                close()
                current = None
                continue
            current['items'].append(node)
            current['answered'] = True
            continue
        if is_empty(node):
            current['items'].append(node)
            continue
        if role == 'answer' or is_math(node):
            current['items'].append(node)
            current['answered'] = True
            continue
        if has_picture(node) and not _text(node).strip():
            current['items'].append(node)
            continue
        # The sheet's own text: material of the task when no answer has come yet, else the start of what follows.
        if current['answered']:
            close()
            current = None
            continue
        current['items'].append(node)
    close()
    return [block for block in found if block['items']]


def _key(text):
    from lectio_core.answers.question_formatting import line_key
    return line_key(text)


def _calculation(node):
    return is_math(node) or (node.tag == W + 'p' and bool(_CALCULATION.search(_text(node))))


def _chain(items, document, close_last=True):
    """Each item kept with the next; the last one not, when close_last. Returns the paragraphs set."""
    touched = set()
    for index, item in enumerate(items):
        last = index == len(items) - 1
        with_next = not (last and close_last)
        if item.tag == W + 'tbl':
            keep_table(item, document, with_next)
            touched.update(p for p in item.iter(W + 'p'))
            continue
        _keep(item, with_next, document)
        _lines_together(item)
        touched.add(item)
    return touched


def _kept_before(first, document, roles):
    """The height of what is kept with the block from above: its heading, a leading instruction and the empty lines
    between. The whole chain must fit on a page, or Word and LibreOffice break it anywhere."""
    from lectio_core.answers.keep_headings import is_heading, is_section_bar
    total, node, count = 0.0, first.getprevious(), 0
    while node is not None and node.tag == W + 'p' and count < 8:
        if not (is_empty(node) or roles.get(node) == 'instruction' or roles.get(node) == 'heading'
                or (_text(node).strip() and (is_heading(node) or is_section_bar(node)) and roles.get(node) != 'answer')):
            break
        total += height(node, document)
        node, count = node.getprevious(), count + 1
    return total


def keep_block(block, document, above=0.0):
    """One block on one page (the module's rules 2, 4 and 5); above: the height kept with it from above. Returns the
    paragraphs it set."""
    items = block['items']
    total = sum(height(item, document) for item in items) + above
    if total <= room(document):
        block['kept'] = total - above
        return _chain(items, document)
    # Too tall for a page: the line, its material and the first piece of the answer stay together.
    head = []
    for index, item in enumerate(items):
        head.append(item)
        if index and (item.tag == W + 'tbl' or (item.tag == W + 'p' and not is_empty(item)
                                                and block_role(block, item) == 'answer')):
            break
    rest = items[len(head):]
    block['kept'] = sum(height(item, document) for item in head)
    if head and head[-1].tag == W + 'tbl' and height(head[-1], document) > room(document):
        touched = _chain(head, document, close_last=True)
    else:
        touched = _chain(head, document, close_last=not rest)
    pieces, piece = [], []
    for item in rest:
        if _calculation(item) or (piece and is_empty(item) and _calculation(piece[-1])):
            piece.append(item)
            continue
        if piece:
            pieces.append(piece)
            piece = []
        pieces.append([item])
    if piece:
        pieces.append(piece)
    for index, piece in enumerate(pieces):
        # A short lead-in to a table ("For de to første varer:") stays with it.
        following = pieces[index + 1][0] if index + 1 < len(pieces) else None
        lead_in = len(piece) == 1 and piece[0].tag == W + 'p' and _text(piece[0]).rstrip().endswith(':') and following is not None \
            and following.tag == W + 'tbl'
        touched |= _chain(piece, document, close_last=not lead_in)
    return touched


def block_role(block, item):
    return block.get('roles', {}).get(item)


def keep_tasks_together(document, roles, sheet=None, container=None):
    """The module's rules made true in the body (or one container: a cell). roles: {paragraph: role} of task_lines.
    Returns the blocks."""
    from lectio_core.answers.keep_headings import is_heading, is_section_bar
    root = document.element.body if container is None else container
    nodes = [node for node in root if node.tag in (W + 'p', W + 'tbl')]
    found = blocks(nodes, roles, sheet)
    touched = set()
    for block in found:
        block['roles'] = roles
        if block['lead']:
            continue
        touched |= keep_block(block, document, _kept_before(block['items'][0], document, roles))
    # An instruction that only leads into what follows is kept with it (and with the empty lines between).
    for block in found:
        if not block['lead']:
            continue
        for item in block['items']:
            _keep(item, True, document)
            touched.add(item)
        following, empties = block['items'][-1].getnext(), []
        while following is not None and is_empty(following) and len(empties) < 3:
            empties.append(following)
            following = following.getnext()
        after = next((other for other in found if other['items'][0] is following), None)
        lead = sum(height(item, document) for item in block['items'] + empties)
        # The heading, the lead-in and what follows are one block while the whole fits a page. Measured against the
        # full page, not room()'s safety margin: a lead-in cut loose stands alone at the foot of a page, while a chain
        # a little too long only breaks where the page ends.
        from lectio_core.worksheets.sheet_layout import page_room
        if after is not None and lead + after.get('kept', 0) + _kept_before(block['items'][0], document, roles) > page_room(document):
            # The instruction and the start of the next block do not fit on one page together: a chain that long would
            # be broken anywhere, so the instruction ends its own chain.
            _keep(block['items'][-1], False, document)
        elif following is not None and following.tag in (W + 'p', W + 'tbl'):
            for empty in empties:
                _keep(empty, True, document)
                touched.add(empty)
        else:
            _keep(block['items'][-1], False, document)
    # Everything else is not kept with the next, so no chain runs on beyond a block: a heading or a section bar keeps
    # its keep (with the empty lines under it), and so does a picture, which stays with its caption.
    protected = set()
    for node in nodes:
        if node.tag != W + 'p' or node in touched:
            continue
        if roles.get(node) == 'heading' or (roles.get(node) in (None, 'text') and _text(node).strip() and (is_heading(node) or is_section_bar(node))) \
                or has_picture(node):
            protected.add(node)
            following, count = node.getnext(), 0
            while following is not None and is_empty(following) and count < 3:
                protected.add(following)
                following, count = following.getnext(), count + 1
    for node in nodes:
        if node.tag == W + 'p' and node not in touched and node not in protected and keeps(node):
            _keep(node, False, document)
    # An empty table outside every block (an empty grid of the teacher's) ties nothing together: its rows keep no
    # "keep with next", so it is never pushed whole onto a page of its own where part of it would fit.
    inside = {id(item) for block in found for item in block['items']}
    for node in nodes:
        if node.tag == W + 'tbl' and id(node) not in inside and not _text(node).strip() and not has_picture(node):
            for paragraph in node.iter(W + 'p'):
                if keeps(paragraph):
                    _keep(paragraph, False, document)
    return found


def keep_boxes_together(document, question_texts=(), sheet=None):
    """Rule 6: in each one-row table of the teacher's (a box) that holds task lines, each question and its answer are
    a block, and the row does not break when the box fits on a page."""
    from lectio_core.answers.question_formatting import task_lines
    for table in document.element.body.iter(W + 'tbl'):
        rows = table.findall(W + 'tr')
        if len(rows) != 1:
            continue  # a table of several rows is kept by its rows (keep_table)
        for row in rows:
            cells = row.findall(W + 'tc')
            for cell in cells:
                lines = task_lines(document, question_texts, sheet, cell)
                roles = dict(lines)
                if not any(role in ('question', 'instruction') for role in roles.values()):
                    continue
                keep_tasks_together(document, roles, sheet, cell)
                if _row_height(row, table, document) <= room(document):
                    _row_flag(row, 'cantSplit')
