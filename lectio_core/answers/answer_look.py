"""The look of an answered sheet, beyond where each answer stands (task_layout).

Four rules, each made true by ensure_task_layout and each the same on a later pass:

1. A quote the question asks about stands in a frame under the question, at the text margin, with air around it.
2. A list of the sheet's that the answer rewrites line by line ("Re-write the commandments …" over the answer's
   seven lines, the seven original lines further down) is shown in pairs: the sheet's line in bold, a little larger,
   and its rewritten line indented under it. The list's own heading, left over an empty list, goes.
3. A section heading starts at the text margin, like the answers, not at a list's indent.
4. Two paragraphs of one answer have a line of air between them; short lines of a list stay close.
"""
import re
from difflib import SequenceMatcher

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
# A paragraph of an answer, not a line of a list: this long or longer (characters).
PROSE = 80
# An original line stands this much larger than the text around it.
ORIGINAL_SCALE = 1.25
# The style of a rewritten line under its original: indented; the answer margin rule leaves it there.
REWRITE_STYLE = 'Omskrevet'
REWRITE_INDENT = 360


def _text(node):
    return ''.join(node.xpath('.//w:t/text()')).strip()


def _empty(node):
    return node is not None and node.tag == W + 'p' and not _text(node) and not node.xpath('.//w:drawing|.//w:pict|.//w:br[@w:type="page"]')


def _props(node):
    from docx.oxml import OxmlElement
    props = node.find(W + 'pPr')
    if props is None:
        props = OxmlElement('w:pPr')
        node.insert(0, props)
    return props


def no_contextual_spacing(node):
    """"Don't add space between paragraphs of the same style" off, so the paragraph's own spacing shows."""
    from docx.oxml import OxmlElement
    props = _props(node)
    for old in props.findall(W + 'contextualSpacing'):
        props.remove(old)
    off = OxmlElement('w:contextualSpacing')
    off.set(W + 'val', '0')
    earlier = [props.find(W + tag) for tag in ('pStyle', 'keepNext', 'keepLines', 'pageBreakBefore', 'widowControl', 'numPr', 'pBdr', 'shd', 'tabs', 'spacing', 'ind')]
    earlier = [found for found in earlier if found is not None]
    (earlier[-1].addnext(off) if earlier else props.insert(0, off))  # the schema's place: after spacing and ind


def _space(node, before=None, after=None):
    from lectio_core.answers.task_layout import _spacing
    _spacing(node, before=before, after=after)
    no_contextual_spacing(node)


def _indent(node, document, left):
    from docx.shared import Twips
    from docx.text.paragraph import Paragraph
    form = Paragraph(node, document).paragraph_format
    form.left_indent = Twips(left)
    form.first_line_indent = Twips(0)


def _keep_next(node, on=True):
    from docx.oxml import OxmlElement
    props = _props(node)
    for old in props.findall(W + 'keepNext'):
        props.remove(old)
    if on:
        keep = OxmlElement('w:keepNext')
        style = props.find(W + 'pStyle')
        (style.addnext(keep) if style is not None else props.insert(0, keep))


# ---------------------------------------------------------------------------------------------------------------
# 1. The quote in a frame

def _text_width(document):
    section = document.sections[0]
    return int((section.page_width - section.left_margin - section.right_margin) / 635)


def frame_material(document, lines, sheet=None):
    """Rule 1. The quotes right under a question (the sheet's own lines) go into one framed box. Returns how many
    boxes were made. A quote already in a box is not under the question as a paragraph, so a later pass makes none."""
    from docx.oxml import parse_xml
    from lectio_core.answers.task_layout import _QUOTE, GAP
    from lectio_core.answers.question_formatting import line_key
    roles = dict(lines)
    made = 0
    for node, role in lines:
        if role != 'question' or node.getparent() is not document.element.body:
            continue
        quotes, following = [], node.getnext()
        while following is not None and following.tag == W + 'p' and roles.get(following) in ('text', None) \
                and _QUOTE.match(_text(following)) and (sheet is None or line_key(_text(following)) in sheet):
            quotes.append(following)
            following = following.getnext()
        if not quotes:
            continue
        width = _text_width(document)
        edges = ''.join(f'<w:{side} w:val="single" w:sz="8" w:space="0" w:color="000000"/>' for side in ('top', 'left', 'bottom', 'right'))
        table = parse_xml(
            f'<w:tbl xmlns:w="{W[1:-1]}"><w:tblPr><w:tblW w:w="{width}" w:type="dxa"/><w:tblInd w:w="0" w:type="dxa"/>'
            f'<w:tblBorders>{edges}</w:tblBorders><w:tblLayout w:type="fixed"/>'
            '<w:tblCellMar><w:top w:w="80" w:type="dxa"/><w:left w:w="120" w:type="dxa"/><w:bottom w:w="80" w:type="dxa"/><w:right w:w="120" w:type="dxa"/></w:tblCellMar>'
            f'</w:tblPr><w:tblGrid><w:gridCol w:w="{width}"/></w:tblGrid><w:tr><w:trPr><w:cantSplit/></w:trPr><w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/></w:tcPr></w:tc></w:tr></w:tbl>')
        node.addnext(table)
        cell = table.find(W + 'tr').find(W + 'tc')
        for quote in quotes:
            cell.append(quote)
            _indent(quote, document, 0)
            # The question, its quote and its answer are one block: the frame's row stays with what follows it.
            _keep_next(quote)
        # Air on both sides: after the question, and before what follows the box.
        _space(node, after=GAP)
        after = table.getnext()
        if after is not None and after.tag == W + 'p' and not _empty(after):
            _space(after, before=GAP)
        made += 1
    return made


# ---------------------------------------------------------------------------------------------------------------
# 2. The sheet's line and its rewritten line, in pairs

def _words(text):
    return re.findall(r'\w+', text.casefold())


def rewrites(original, answer):
    """The answer line is the original line written again: most of its words, in its order."""
    return _likeness(original, answer) > 0


def _all_bold(node):
    runs = [run for run in node.iter(W + 'r') if ''.join(run.xpath('./w:t/text()')).strip()]
    def bold(run):
        found = run.xpath('./w:rPr/w:b')
        return bool(found) and found[0].get(W + 'val') not in ('0', 'false')
    return bool(runs) and all(bold(run) for run in runs)


def _size(node, document):
    """The paragraph's font size in half-points: its runs', else its styles', else the document's."""
    own = [int(value) for value in node.xpath('.//w:r/w:rPr/w:sz/@w:val') if str(value).isdigit()]
    if own:
        return max(own)
    styles = document.styles.element
    ident = (node.xpath('./w:pPr/w:pStyle/@w:val') or styles.xpath('./w:style[@w:type="paragraph"][@w:default="1"]/@w:styleId') or [None])[0]
    seen = set()
    while ident and ident not in seen:
        seen.add(ident)
        style = styles.xpath(f'./w:style[@w:styleId="{ident}"]')
        if not style:
            break
        value = style[0].xpath('./w:rPr/w:sz/@w:val')
        if value:
            return int(value[0])
        ident = (style[0].xpath('./w:basedOn/@w:val') or [None])[0]
    value = styles.xpath('./w:docDefaults/w:rPrDefault/w:rPr/w:sz/@w:val')
    return int(value[0]) if value else 20


def is_rewrite(paragraph):
    """The paragraph is a rewritten line under its original (pair_rewrites): it keeps its indent."""
    style = paragraph.style
    return style is not None and style.name == REWRITE_STYLE


def _rewrite_style(document, paragraph):
    from docx.enum.style import WD_STYLE_TYPE
    from docx.shared import Twips
    style = next((found for found in document.styles if found.type == WD_STYLE_TYPE.PARAGRAPH and found.name == REWRITE_STYLE), None)
    if style is None:
        style = document.styles.add_style(REWRITE_STYLE, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = paragraph.style
        style.paragraph_format.left_indent = Twips(REWRITE_INDENT)
        style.paragraph_format.first_line_indent = Twips(0)
    return style


def _likeness(original, answer):
    """How much of the original line the answer line holds, in its order (0-1); 0 when it is not a rewrite of it."""
    first, second = _words(original), _words(answer)
    if len(first) < 2 or len(second) < 2:
        return 0.0
    same = sum(block.size for block in SequenceMatcher(None, first, second, autojunk=False).get_matching_blocks())
    # The rewritten line may be much longer than the original ("…, but the pigs are the brains of the farm").
    return same / len(first) if same / len(first) >= 0.7 and same / len(second) >= 0.2 else 0.0


def _heading_like(node):
    return _all_bold(node) or not re.search(r'[.!?:;,]$', _text(node))


def _match(answers, originals):
    """The leading answer lines paired with the originals they rewrite, in the list's order: {original index: answer
    index}. An answer line that rewrites none ends the pairing (what follows is the answer's comment)."""
    pairs, at = {}, 0
    for index, answer in enumerate(answers):
        scores = [(_likeness(_text(original), _text(answer)), -place) for place, original in enumerate(originals[at:], at)]
        best = max(scores, default=(0.0, 0))
        if best[0] <= 0:
            break
        pairs[-best[1]] = index
        at = -best[1] + 1
    return pairs


def _rewritten_list(run, roles, keys):
    """The sheet's list that the first lines of run rewrite: (originals, heading, pairs), or None.

    A list is a row of the sheet's own text lines right under each other, after the answer. The answer may leave out
    a line it keeps as it is (the writer drops a line that only repeats the sheet), but it rewrites at least two
    lines and at least half of the list, in the list's order, and changes at least one of them."""
    groups, group = [], []
    for index, (node, key) in enumerate(run):
        listed = key in keys and roles.get(node) in ('text', None)
        if listed and group and run[group[-1]][0].getnext() is node:
            group.append(index)
            continue
        if len(group) >= 2:
            groups.append(group)
        group = [index] if listed else []
    if len(group) >= 2:
        groups.append(group)
    best = None
    for group in sorted(groups, key=len, reverse=True):
        # The row may begin with answer lines that say a sheet line unchanged, and with the list's own heading:
        # the list is the part of the row that the answer fits best.
        choices = []
        for cut in range(len(group) - 1):
            heading = group[cut - 1] if cut and _heading_like(run[group[cut - 1]][0]) else None
            choices.append((group[cut:], heading))
        for members, heading in choices:
            answers = [node for node, _ in run[:(heading if heading is not None else members[0])]]
            originals = [run[index][0] for index in members]
            pairs = _match(answers, originals)
            if len(pairs) < 2 or len(pairs) * 2 < len(originals):
                continue
            if not any(_text(originals[place]) != _text(answers[index]) for place, index in pairs.items()):
                continue
            # The list ends where the sheet's next section begins: a heading under lines that all end as sentences, and
            # nothing from there on is rewritten.
            if not any(_heading_like(originals[place]) for place in pairs):
                originals = originals[:next((place for place in range(max(pairs) + 1, len(originals)) if _heading_like(originals[place])), None)]
            found = (len(originals) - len(pairs), -len(pairs), originals, run[heading][0] if heading is not None else None, pairs, answers)
            if best is None or found[:2] < best[:2]:
                best = found
        if best is not None:
            break
    return best[2:] if best else None


def pair_rewrites(document, lines, sheet):
    """Rule 2. Returns how many lists were put in pairs. A list already in pairs has its rewritten lines in
    REWRITE_STYLE and is left as it is."""
    import copy
    from docx.shared import Pt
    from docx.text.paragraph import Paragraph
    from lectio_core.answers.task_layout import GAP
    from lectio_core.answers.question_formatting import line_key
    from lectio_core.worksheets.worksheet_rules import left_margin
    if not sheet:
        return 0
    body = document.element.body
    roles = dict(lines)
    paired = 0
    for node, role in lines:
        if role != 'question' or node.getparent() is not body:
            continue
        run, following = [], node.getnext()
        while following is not None and following.tag == W + 'p' and roles.get(following) in ('answer', 'text', None):
            if not _empty(following):
                run.append((following, line_key(_text(following))))
            following = following.getnext()
        if len(run) < 4 or any(is_rewrite(Paragraph(item, document)) for item, _ in run):
            continue
        found = _rewritten_list(run, roles, sheet)
        if not found:
            continue
        originals, heading, pairs, answers = found
        # What the answer says after its lines (a closing comment) follows the pairs; a line of the sheet stays.
        comment = [item for item in answers[max(pairs.values()) + 1:] if line_key(_text(item)) not in sheet]
        # The list's own heading (the sheet's line right over the list) has no list left under it.
        if heading is not None:
            body.remove(heading)
        size = round(_size(originals[0], document) * ORIGINAL_SCALE)
        last = node
        for place, original in enumerate(originals):
            # A line the answer keeps as it is stands under its original too: the same words.
            answer = answers[pairs[place]] if place in pairs else copy.deepcopy(original)
            last.addnext(original)
            original.addnext(answer)
            last = answer
            paragraph = Paragraph(original, document)
            for piece in paragraph.runs:
                piece.font.bold = True
                piece.font.size = Pt(size / 2)
            left_margin(paragraph)
            _space(original, before=120 if place == 0 else 200, after=0)
            _keep_next(original)
            written = Paragraph(answer, document)
            written.style = _rewrite_style(document, written)
            for old in answer.xpath('./w:pPr/w:ind|./w:pPr/w:numPr'):
                old.getparent().remove(old)
            for piece in written.runs:
                piece.font.bold = None
            _space(answer, before=40, after=0)
            _keep_next(answer, False)
        for item in comment:
            last.addnext(item)
            _indent(item, document, 0)
            _space(item, before=160, after=0)
            last = item
        ends = last.getnext()
        if ends is not None and ends.tag in (W + 'p', W + 'tbl') and not _empty(ends):
            _space(last, after=GAP)
        paired += 1
    return paired


# ---------------------------------------------------------------------------------------------------------------
# 3. Section headings at the text margin

def headings_at_margin(document, lines):
    """Rule 3. Returns how many headings moved. A numbered or centred heading is left as it is."""
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.text.paragraph import Paragraph
    moved = 0
    for node, role in lines:
        if role != 'heading' or node.tag != W + 'p' or node.xpath('./w:pPr/w:numPr/w:numId[@w:val!="0"]'):
            continue
        paragraph = Paragraph(node, document)
        style, left, centred = paragraph.style, paragraph.paragraph_format.left_indent, paragraph.alignment
        while style is not None and (left is None or centred is None):
            left = style.paragraph_format.left_indent if left is None else left
            centred = style.paragraph_format.alignment if centred is None else centred
            style = style.base_style
        if not left or left <= 0 or centred in (WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.RIGHT):
            continue
        _indent(node, document, 0)
        moved += 1
    return moved


# ---------------------------------------------------------------------------------------------------------------
# 4. Air between the paragraphs of one answer

def air_between(block, roles):
    """Rule 4 for one block (a question and its answer lines). Returns how many paragraphs got air after them."""
    from lectio_core.answers.task_layout import GAP
    aired = 0
    for node in block[1:]:
        following = node.getnext()
        if roles.get(node) != 'answer' or node.tag != W + 'p' or following is None or roles.get(following) != 'answer' or following.tag != W + 'p':
            continue
        if len(_text(node)) < PROSE or node.xpath('./w:pPr/w:numPr/w:numId[@w:val!="0"]'):
            continue
        spacing = node.xpath('./w:pPr/w:spacing/@w:after')
        if spacing and str(spacing[0]).isdigit() and int(spacing[0]) >= GAP and node.xpath('./w:pPr/w:contextualSpacing[@w:val="0"]'):
            continue
        _space(node, after=GAP)
        aired += 1
    return aired
