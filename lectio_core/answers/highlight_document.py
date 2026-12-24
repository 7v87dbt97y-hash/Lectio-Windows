"""Place verbatim AI marks in the teacher's text without rebuilding its runs."""
import copy
import re
import unicodedata

from lectio_core.answers.highlight_tasks import MARK, COLOURS, UNDERLINE, asks_for_colours, asks_for_highlighting, asks_for_underlining


def _normal(text):
    chars, offsets = [], []
    for index, char in enumerate(text):
        char = unicodedata.normalize('NFKC', char).translate(str.maketrans({'’': "'", '‘': "'", '“': '"', '”': '"'}))
        for value in char:
            value = ' ' if value.isspace() else value
            if value == ' ' and chars and chars[-1] == ' ':
                offsets[-1] = (offsets[-1][0], index + 1)
            else:
                chars.append(value); offsets.append((index, index + 1))
    return ''.join(chars), offsets


def _colour_span(paragraph, start, end, colour):
    from docx.enum.text import WD_COLOR_INDEX
    from docx.text.run import Run
    offset = 0
    for run in [Run(node, paragraph) for node in paragraph._p.xpath('./w:r|./w:hyperlink/w:r')]:
        text = run.text
        left, right = max(0, start - offset), min(len(text), end - offset)
        offset += len(text)
        if left >= right:
            continue
        # Distribute the original XML children rather than assigning Run.text: that setter
        # discards hidden page-break markers, fields, drawings and other inline content.
        groups = [[], [], []]
        position = 0
        for child in run._r:
            tag = child.tag.rsplit('}', 1)[-1]
            if tag == 'rPr':
                continue
            value = str(child) if tag in {'t', 'br', 'cr', 'noBreakHyphen', 'ptab', 'tab'} else ''
            if tag == 't':
                for low, high, group in ((0, left, 0), (left, right, 1), (right, len(text), 2)):
                    begin, finish = max(position, low), min(position + len(value), high)
                    if begin < finish:
                        node = copy.deepcopy(child)
                        node.text = value[begin-position:finish-position]
                        node.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
                        groups[group].append(node)
            else:
                group = 0 if position < left else (1 if position < right else 2)
                groups[group].append(copy.deepcopy(child))
            position += len(value)
        after = run._r
        for group, children in enumerate(groups):
            if not children:
                continue
            node = copy.deepcopy(run._r)
            for child in list(node):
                if child.tag.rsplit('}', 1)[-1] != 'rPr':
                    node.remove(child)
            node.extend(children)
            after.addnext(node); after = node
            if group == 1 and colour == UNDERLINE:
                Run(node, paragraph).font.underline = True  # "Understreg vigtige sætninger": real underlining.
            elif group == 1:
                Run(node, paragraph).font.highlight_color = getattr(WD_COLOR_INDEX, colour)
        run._r.getparent().remove(run._r)


_ASKS_SENTENCES = re.compile(r'(?i)\b(?:sætning(?:er|erne|en)?|sentences?|frases?|oraci[oó]n(?:es)?|sätze?)\b')
# A sentence ends at its mark before a new sentence (a capital, a digit, a quote) or the paragraph's end:
# the dot of "f.eks. i skildringen" is followed by a small letter and ends nothing.
_SENTENCE_END = re.compile(r'[.!?…]+["”»’\')\]]*(?=\s+[^a-zæøåäöüéèáíóúñ\s]|\s*$)')


def _sentence_bounds(text, start, end):
    """The whole sentence(s) around text[start:end]: from after the sentence end before it to its own sentence end.

    "… de fattige, de forældreløse." marked inside "Bang skrev om samfundets tabere: de gale, de fattige, de
    forældreløse." gives the whole sentence. An abbreviation's dot ("f.eks. ") can end it early; never past the paragraph.
    """
    before = [m.end() for m in _SENTENCE_END.finditer(text, 0, start)]
    first = before[-1] if before else 0
    while first < start and text[first].isspace():
        first += 1
    # The marked text may itself end the sentence ("… forældreløse."): then it stops there.
    closing = _SENTENCE_END.search(text, max(start, end - 1))
    last = closing.end() if closing else len(text.rstrip())
    return first, max(last, end)


def apply_highlights(document, marks, key, after_paragraph):
    """Highlight every literal occurrence after the instruction; count missing requested fragments.

    marks is an iterable of (text, Word colour name). Original text and run properties survive.
    """
    from docx.text.paragraph import Paragraph
    from docx.enum.text import WD_COLOR_INDEX
    from lectio_core.answers.highlight_tasks import highlight_parts
    paragraphs = [Paragraph(node, document) for node in document.element.body.xpath('.//w:p')]
    start = next(i for i, p in enumerate(paragraphs) if p._p is after_paragraph._p) + 1
    found = missing = 0
    # "Understreg vigtige sætninger": the task asks for sentences, so a marked part of one marks the whole sentence.
    whole_sentences = bool(_ASKS_SENTENCES.search(after_paragraph.text))
    for text, colour in dict.fromkeys(marks):
        needle, _ = _normal(text)
        matched = False
        if needle.strip():
            for paragraph in paragraphs[start:]:
                normalized, offsets = _normal(paragraph.text)
                spans = list(re.finditer(re.escape(needle), normalized))
                for span in reversed(spans):
                    first, last = span.start(), span.end()
                    if whole_sentences:
                        first, last = _sentence_bounds(normalized, first, last)
                    _colour_span(paragraph, offsets[first][0], offsets[last-1][1], colour)
                    found += 1; matched = True
        missing += not matched
    if key:
        from docx.oxml import OxmlElement
        node = OxmlElement('w:p'); after_paragraph._p.addnext(node)
        paragraph = Paragraph(node, after_paragraph._parent)
        for text, colour in highlight_parts(key):
            run = paragraph.add_run(text)
            if colour == UNDERLINE:
                run.font.underline = True
            elif colour:
                run.font.highlight_color = getattr(WD_COLOR_INDEX, colour)
    return {'found': found, 'missing': missing}


def _sheet_colour(name):
    colour = COLOURS.get(name.casefold(), 'YELLOW')
    return 'YELLOW' if colour == UNDERLINE else colour


# The line that explains the colours. "Legend" is that only as a label: "The legend says …" is an answer.
_COLOUR_KEY = re.compile(r'(?i)farvenøgle|colou?r key|^\W*legend\b\W*(?::|$)')


def highlight_teacher_document(document, body):
    """Return ordinary answers and stats, extracting the key and marking section from markdown."""
    from docx.text.paragraph import Paragraph
    paragraphs = [Paragraph(node, document) for node in document.element.body.xpath('.//w:p')]
    instructions = [paragraph for paragraph in paragraphs if asks_for_highlighting(paragraph.text)]
    if not instructions or not MARK.search(body):
        return body, None
    # The sheet's next question ends the marks, also written in bold ("**Hvilken genre er det?**") and not with "#".
    from lectio_core.worksheets.teacher_template import _key
    sheet_lines = {_key(paragraph.text) for paragraph in paragraphs} - {''}
    # In the teacher's own sheet a mark is the yellow highlighter, also for "understreg vigtige sætninger" (the
    # user's fixed rule, 15/11): "==…==" and "=={understreg}…==" are yellow there; named colours keep their colour.
    unnamed = 'YELLOW'
    asked = [paragraph.text for paragraph in instructions]
    key_lines, marks, ordinary = [], [], []
    marking = False
    key_mode = False
    for line in body.splitlines():
        if _COLOUR_KEY.search(line):
            key_lines.append(re.sub(r'^\s*#{1,6}\s*', '', line).replace('**', ''))
            key_mode = not bool(MARK.search(line)); marking = True
            continue
        heading = re.match(r'^\s*#{1,6}\s+(.+)', line)
        if heading or re.fullmatch(r'\s*\*\*[^*\n]+\*\*\s*:?\s*', line) and _key(line) in sheet_lines:
            key_mode = False
            marking = asks_for_highlighting(line) or bool(re.search(r'(?i)while[- ]reading|markering|fremhæv', line))
            if not marking:
                ordinary.append(line)
            continue
        matches = list(MARK.finditer(line))
        if key_mode and matches and re.match(r'^\s*[-*•]', line):
            key_lines.append(line.strip().lstrip('-*• ')); continue
        if matches:
            key_mode = False; marking = True
            marks.extend((m[2].replace('**', ''), _sheet_colour(m[1]) if m[1] else unnamed) for m in matches)
        elif not marking:
            ordinary.append(line)
    if not marks:
        return body, None
    key = ' '.join(key_lines)
    colours = [colour for colour in dict.fromkeys(c for _, c in marks) if colour != UNDERLINE]
    if not key and colours and asks_for_colours(*asked):
        # A task that only asks to underline needs no key, also now its marks are yellow: only colours asked for are explained.
        key = 'Farvenøgle: ' + ' · '.join('=={' + next(k for k,v in COLOURS.items() if v == colour) + '}' + colour + '==' for colour in colours)
    stats = apply_highlights(document, marks, key, instructions[0])
    document._lectio_highlight_checks = stats
    return '\n'.join(ordinary), stats
