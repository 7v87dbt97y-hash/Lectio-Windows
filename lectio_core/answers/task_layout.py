"""The task-layout rule, checked last on every finished answer document, whichever path wrote it.

The sheet (the teacher's own Word file or the app's task setup) is the template, and the answer document is that
sheet with the answers written in. Whatever the model returned and whichever path ran (several tasks at once, one
task, "Lav igen", a file opened or published later), ensure_task_layout leaves the document so:

1. the sheet's own lines stay: title, order, numbering, boxes and their styles. Nothing of the sheet is removed
   but empty writing room an answer has taken and the title written a second time right under itself;
2. a line the student answers is bold and its answer stands right under it, plain (bold_questions, sure_question);
   an instruction line that sets the task for the lines under it is bold and gets no answer;
3. case text, sources, quotes, figures and lyrics are never made bold, and no line the teacher made bold loses it;
4. the empty writing room under a question is gone once the answer stands there, and between an answer and the next
   task there is always the same visible gap: the teacher's one empty line, or space after the answer (_take_room);
5. a task is never split over two pages: its line, its material and its answer are one block, held by Word's "keep
   with next", "keep lines together" and "row cannot break", set and cleared so no chain runs beyond a block
   (task_blocks), never by empty lines; an answer stands after the material right under its question (a quote it
   asks about), before the next question;
6. the instruction lines are decided by code from the sheet (question_formatting.is_instruction), the same in every
   run, whatever the model returned; also in the teacher's boxes;
7. Markdown never stands in the file as text: a link is a Word hyperlink on its words (word_links); a source
   reference the model added is removed whole, or kept as "(Kilde: …)" when the sheet asks for sources
   (answer_references);
8. a document the app built itself (no Word sheet) shows its questions bold in the body font, never as a coloured
   heading, with no empty paragraphs for spacing (model_built_look).
9. empty paragraphs at the very end carry nothing and never make a page of their own (without_trailing_room); an
   empty table of the teacher's stays, but is no part of a task's block and ties nothing to a page (task_blocks).
"""
from lxml import etree

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def sheet_paths(sources=(), worksheets=()):
    """The unanswered sheets a module's answers are built on: each task's teacher file and its marked sheet, and the
    app's task setups (opgaveopsætninger) given as worksheets (paths or file records)."""
    from pathlib import Path
    from lectio_core.worksheets.teacher_template import teacher_file
    tasks = [s for s in sources or [] if s.get('source_kind') in ('opgave', 'case') and not s.get('error')]
    found = []
    for task in tasks:
        found.append(teacher_file(task, sources))
        found.append(str((task.get('teacher_sheet') or {}).get('path') or ''))
    for sheet in worksheets or []:
        found.append(str(sheet.get('path') or '') if isinstance(sheet, dict) else str(sheet or ''))
    return [path for path in dict.fromkeys(found) if path and path.lower().endswith('.docx') and Path(path).is_file()]


def sheet_keys(document, sheets):
    """The line keys of the sheets (paths, documents or sets of keys) that the document is built on, joined; None
    when it is built on none of them. A module's other sheets do not count against this one."""
    from lectio_core.answers.question_formatting import sheet_lines
    if isinstance(sheets, (set, frozenset)):
        sheets = [sheets]
    found = set()
    for sheet in sheets or ():
        keys = built_on(document, sheet if isinstance(sheet, (set, frozenset)) else sheet_lines(sheet))
        if keys:
            found |= keys
    return (found | split_sheet_lines(document, found)) if found else None


def split_sheet_lines(document, keys):
    """The document's lines that are pieces of one sheet line divided in the answer: a paragraph of sentences put
    one per line, each with its analysis under it (setup_answers.split_sentence_blocks), or a paragraph of lines
    split at its line breaks (worksheet_rules.separate_subquestions). The pieces, in order and with answer lines
    between them, say that sheet line word for word; they stay the sheet's own words in every later pass."""
    have = _line_keys(document)
    present = set(have)
    return {piece for key in keys if key not in present for piece in _pieces(key, have)}


def _line_keys(document):
    from lectio_core.answers.question_formatting import line_key
    return [line_key(''.join(node.xpath('.//w:t/text()'))) for node in document.element.body.iter(W + 'p')]


def _pieces(key, have):
    """The lines of have (in order, others between) that together say key; () when they do not."""
    if len(key) < 20:
        return ()
    rest, taken = key, []
    for line in have:
        if len(line) >= 3 and (rest == line or rest.startswith(line + ' ')):
            taken.append(line)
            rest = rest[len(line):].lstrip()
            if not rest:
                return taken if len(taken) >= 2 else ()
    return ()


def built_on(document, keys):
    """The keys of the sheet when the document holds most of the sheet's lines (a copy of it), else None.

    A document of other tasks, or one that only shares a title with the sheet, is judged without it."""
    from lectio_core.answers.question_formatting import line_key
    if not keys:
        return None
    ordered = _line_keys(document)
    have = set(ordered)
    have.discard('')
    lines = [key for key in keys if len(key) > 3]
    # A sheet line the answer divided into its sentences or lines is still held (split_sheet_lines).
    return keys if lines and sum(key in have or bool(_pieces(key, ordered)) for key in lines) * 2 > len(lines) else None


def without_repeated_title(document):
    """The title stands once: a plain line right under the title (only empty lines or a picture between) that says
    the same, whatever its case or punctuation ("Opgave 21.7: LEGO samarbejder i Kina" under "Opgave 21.7: Lego
    samarbejder i Kina"), is the title written twice and goes. Returns how many went."""
    from docx.text.paragraph import Paragraph
    from lectio_core.answers.question_formatting import _heading
    from lectio_core.answers.repeated_headings import same_heading
    body = document.element.body
    nodes = [node for node in body if node.tag in (W + 'p', W + 'tbl')]
    title = next((node for node in nodes if node.tag == W + 'p' and ''.join(node.xpath('.//w:t/text()')).strip()), None)
    if title is None or not _heading(Paragraph(title, document)):
        return 0
    text = ''.join(title.xpath('.//w:t/text()'))
    following = title.getnext()
    while following is not None and following.tag == W + 'p' and not ''.join(following.xpath('.//w:t/text()')).strip():
        following = following.getnext()
    if following is None or following.tag != W + 'p' or following.xpath('.//w:drawing|.//w:pict|.//w:object'):
        return 0
    if _heading(Paragraph(following, document)) or not same_heading(''.join(following.xpath('.//w:t/text()')), text):
        return 0
    body.remove(following)
    return 1


def _effective_bold(run, paragraph):
    """Bold the run shows: its own setting, else its character style's, else the paragraph style's (and their bases)."""
    if run.bold is not None:
        return run.bold
    style = run.style
    seen = set()
    while style is not None and style.style_id not in seen:
        seen.add(style.style_id)
        if style.font.bold is not None and style.name != 'Default Paragraph Font':
            return style.font.bold
        style = style.base_style
    style = paragraph.style
    while style is not None and style.style_id not in seen:
        seen.add(style.style_id)
        if style.font.bold is not None:
            return style.font.bold
        style = style.base_style
    return False


def _plain_answer(paragraph):
    """An answer reads plain: bold it only inherits (from the line's style) goes, and so does bold over a whole
    sentence. The answer's own short labels and sub-headings ("**Claim:** …", "Konklusion") keep theirs."""
    import re
    runs = [run for run in paragraph.runs if run.text.strip()]
    if not runs:
        return 0
    changed = 0
    for run in runs:
        if run.bold is None and _effective_bold(run, paragraph):
            run.bold = False
            changed += 1
    text = paragraph.text.strip()
    if all(run.bold for run in runs) and len(text.split()) >= 8 and re.search(r'[.!?]["”’»)]*$', text):
        for run in runs:
            run.bold = False
        changed += 1
    return changed


def _taken_apart(node):
    """A line of the answer that the next line takes apart word by word ("Jeg kommer lidt senere i dag." over "Jeg (X)
    kommer (O) lidt senere (ADV, time) i dag (ADV, time).") is the item the analysis answers, not answer prose: it keeps
    the bold its writer gave it, also as a whole sentence."""
    import re
    following = node.getnext()
    while following is not None and following.tag == W + 'p' and not ''.join(following.xpath('.//w:t/text()')).strip():
        following = following.getnext()
    if following is None or following.tag != W + 'p':
        return False
    words = lambda text: re.findall(r'[^\W_]+', text.casefold())
    own = words(''.join(node.xpath('.//w:t/text()')))
    parts = words(re.sub(r'\([^()]*\)', ' ', ''.join(following.xpath('.//w:t/text()'))))
    return len(own) >= 3 and parts[:len(own)] == own and len(parts) <= len(own) + 3


def _space_before(element, document=None):
    """The paragraph's space before in twips: its own, else its style's (and the style's bases); "auto" counts as 14 pt."""
    props = element.find(W + 'pPr')
    spacing = props.find(W + 'spacing') if props is not None else None
    if spacing is not None and spacing.get(W + 'beforeAutospacing') in ('1', 'true', 'on'):
        return 280
    if spacing is not None and str(spacing.get(W + 'before', '')).isdigit():
        return int(spacing.get(W + 'before'))
    if document is None:
        return 0
    style, seen = element.xpath('./w:pPr/w:pStyle/@w:val'), set()
    ident = style[0] if style else None
    if ident is None:
        found = document.styles.element.xpath('./w:style[@w:type="paragraph"][@w:default="1"]/@w:styleId')
        ident = found[0] if found else None
    while ident and ident not in seen:
        seen.add(ident)
        node = document.styles.element.xpath(f'./w:style[@w:styleId="{ident}"]')
        if not node:
            break
        value = node[0].xpath('./w:pPr/w:spacing/@w:before')
        if value and str(value[0]).isdigit():
            return int(value[0])
        base = node[0].xpath('./w:basedOn/@w:val')
        ident = base[0] if base else None
    return 0


# The visible gap between an answer and the next task (twips): the teacher's one empty line, or this much space.
GAP = 240


def _take_room(last, document=None):
    """The writing room after an answer goes (sheet_layout.take_writing_lines). Between the answer and the next task
    there is then always one visible gap, the same everywhere: the teacher's one empty line where the sheet has one
    (it goes only when the next line has a space before of its own), else GAP of space after the answer's last line.
    Never none, never several empty lines; at the end of a box or the document none is needed."""
    from docx.oxml import OxmlElement
    from lectio_core.worksheets.sheet_layout import is_empty_paragraph, take_writing_lines
    gone = take_writing_lines(last)
    gap = last.getnext()
    if is_empty_paragraph(gap):
        following = gap.getnext()
        if following is not None and following.tag == W + 'p' and _space_before(following, document) >= 200:
            gap.getparent().remove(gap)
            gone += 1
        return gone
    following = gap
    if following is None or following.tag not in (W + 'p', W + 'tbl') or (following.tag == W + 'p' and _space_before(following, document) >= 200):
        return gone
    if last.tag == W + 'tbl':
        if following.tag == W + 'p':
            _spacing(following, before=GAP)
        return gone
    _spacing(last, after=GAP)
    # "Don't add space between paragraphs of the same style" would swallow it when the next task has the answer's style.
    props = last.find(W + 'pPr')
    for node in props.findall(W + 'contextualSpacing'):
        props.remove(node)
    off = OxmlElement('w:contextualSpacing')
    off.set(W + 'val', '0')
    earlier = [props.find(W + tag) for tag in ('spacing', 'ind')]
    earlier = [node for node in earlier if node is not None]
    earlier[-1].addnext(off)  # the schema's place: after spacing and ind
    return gone


def without_trailing_room(document):
    """Empty paragraphs at the very end of the document carry nothing (no text, picture, break or section) and must
    not make a page of their own when the answers have filled the page before: they go, as writing room goes. After
    a closing table Word needs one paragraph; that one stays, at the least height (1 pt, no spacing), so it never
    starts a page either. A table of the teacher's, also an empty one, is the sheet's and stays. Returns how many
    paragraphs went."""
    from docx.oxml import OxmlElement
    from lectio_core.answers.task_blocks import is_empty
    body = document.element.body
    nodes = [node for node in body if node.tag in (W + 'p', W + 'tbl')]
    trailing = []
    for node in reversed(nodes):
        if node.tag != W + 'p' or not is_empty(node) or node.xpath('.//w:bookmarkStart|.//w:fldChar|.//w:footnoteReference'):
            break
        trailing.insert(0, node)
    if not trailing:
        return 0
    last = nodes[-len(trailing) - 1] if len(nodes) > len(trailing) else None
    keep = trailing[-1] if last is not None and last.tag == W + 'tbl' else None
    for node in trailing:
        if node is not keep:
            body.remove(node)
    if keep is not None:
        props = keep.find(W + 'pPr')
        if props is None:
            props = OxmlElement('w:pPr')
            keep.insert(0, props)
        for tag in ('keepNext', 'keepLines', 'pageBreakBefore'):
            for old in props.findall(W + tag):
                props.remove(old)
        _spacing(keep, before=0, after=0)
        spacing = props.find(W + 'spacing')
        spacing.set(W + 'line', '20')
        spacing.set(W + 'lineRule', 'exact')
        for flag in ('beforeAutospacing', 'afterAutospacing'):
            spacing.attrib.pop(W + flag, None)
        mark = props.find(W + 'rPr')
        if mark is None:
            mark = OxmlElement('w:rPr')
            props.append(mark)
        later = ('highlight', 'u', 'effect', 'bdr', 'shd', 'fitText', 'vertAlign', 'rtl', 'cs', 'em', 'lang',
                 'eastAsianLayout', 'specVanish', 'oMath')
        for tag in ('szCs', 'sz'):
            for old in mark.findall(W + tag):
                mark.remove(old)
            size = OxmlElement('w:' + tag)
            size.set(W + 'val', '2')
            after = next((child for child in mark if child.tag.split('}')[1] in later + ('szCs',)), None)
            (after.addprevious(size) if after is not None else mark.append(size))  # the schema's place
    return len(trailing) - (keep is not None)


def _spacing(element, before=None, after=None):
    """Space before/after on a paragraph, keeping its other spacing; w:spacing in the schema's place."""
    from docx.oxml import OxmlElement
    props = element.find(W + 'pPr')
    if props is None:
        props = OxmlElement('w:pPr')
        element.insert(0, props)
    spacing = props.find(W + 'spacing')
    if spacing is None:
        spacing = OxmlElement('w:spacing')
        later = [props.find(W + tag) for tag in ('ind', 'contextualSpacing', 'mirrorIndents', 'suppressOverlap', 'jc',
                                                  'textDirection', 'textAlignment', 'textboxTightWrap', 'outlineLvl',
                                                  'divId', 'cnfStyle', 'rPr', 'sectPr', 'pPrChange')]
        later = [node for node in later if node is not None]
        (later[0].addprevious(spacing) if later else props.append(spacing))
    if before is not None:
        spacing.set(W + 'before', str(before))
        spacing.attrib.pop(W + 'beforeAutospacing', None)
    if after is not None:
        spacing.set(W + 'after', str(after))
        spacing.attrib.pop(W + 'afterAutospacing', None)


# Material that belongs to the question right above it: a quote it asks about, a figure, a table of text.
_QUOTE = __import__('re').compile(r'^\s*[«»"“”„‘’\'‹›]')


def is_quote_frame(node):
    """The frame around the quotes a question asks about (answer_look.frame_material): a one-cell table whose every
    line is a quote."""
    if node is None or node.tag != W + 'tbl' or len(node.xpath('./w:tr/w:tc')) != 1:
        return False
    texts = [''.join(line.xpath('.//w:t/text()')) for line in node.iter(W + 'p')]
    texts = [text for text in texts if text.strip()]
    return bool(texts) and all(_QUOTE.match(text) for text in texts)


def is_material(node):
    """A quote, a figure or a table with text: what a question right above it asks about."""
    from lectio_core.worksheets.sheet_layout import is_empty_paragraph
    if node is None:
        return False
    if node.tag == W + 'tbl':
        # A table of text with several cells; a one-cell box (the teacher's section bar or writing box) is not,
        # except the frame around the question's quotes.
        return is_quote_frame(node) or (bool(''.join(node.xpath('.//w:t/text()')).strip()) and len(node.xpath('./w:tr/w:tc')) > 1)
    if node.tag != W + 'p' or is_empty_paragraph(node):
        return False
    text = ''.join(node.xpath('.//w:t/text()'))
    return bool(_QUOTE.match(text)) or (not text.strip() and bool(node.xpath('.//w:drawing|.//w:pict')))


def material_end(node):
    """The last piece of material standing right under the line (no empty line between), else the line itself: the
    answer goes after it, before the next question."""
    end, following = node, node.getnext()
    while is_material(following):
        end, following = following, following.getnext()
    return end


def _answer_after_material(document, lines, sheet):
    """An answer written between its question and the material right under the question (the quote it asks about)
    moves after that material. Returns how many answers moved."""
    if sheet is None:
        return 0
    roles = dict(lines)
    from lectio_core.answers.task_blocks import is_math
    from lectio_core.answers.question_formatting import line_key
    moved = 0
    for node, role in lines:
        if role != 'question':
            continue
        answer, following = [], node.getnext()
        while following is not None and (roles.get(following) == 'answer' or is_math(following)
                                         or (following.tag == W + 'tbl' and not _sheet_table(following, sheet))):
            answer.append(following)
            following = following.getnext()
        # A picture with the answer's own caption under it ("Figur 1: …", not a line of the sheet) is the answer's
        # drawn figure, not the question's material: the answer that stands before it stays before it.
        caption = following.getnext() if following is not None else None
        if caption is not None and _figure_caption(caption) and line_key(''.join(caption.xpath('.//w:t/text()'))) not in sheet:
            continue
        if not answer or not is_material(following) or (following.tag == W + 'p' and roles.get(following) not in ('text', None)) \
                or (following.tag == W + 'tbl' and not _sheet_table(following, sheet)):
            continue
        end = material_end(answer[-1])
        for element in reversed(answer):
            end.addnext(element)
        moved += 1
    return moved


def _model_built(document, sheet):
    """The app built the document itself (no Word sheet of the teacher's to fill in)."""
    from lectio_core.answers.document_presentation import TEACHER_SHEET
    from lectio_core.worksheets.sheet_fill import FILLED_MARK
    properties = document.core_properties
    return sheet is None and properties.category != TEACHER_SHEET and properties.keywords != FILLED_MARK \
        and properties.comments != 'lectio-paired-source-v1'


def is_model_built(document):
    """The document still has the look the app's own writer gives its questions: a heading style ("#### a. Forklar …"
    as Heading 4, blue and italic in Word). An answer written into its task setup, or one model_built_look has
    been over, has none."""
    import re
    from docx.text.paragraph import Paragraph
    from lectio_core.answers.preparation_document import is_preparation
    from lectio_core.answers.question_formatting import has_label, is_question_prompt
    if is_preparation(document):
        return False
    for node in document.element.body.findall(W + 'p'):
        if not node.xpath('./w:pPr/w:pStyle/@w:val'):
            continue
        text = ''.join(node.xpath('.//w:t/text()')).strip()
        if text and re.match(r'^Heading ([3-9])$', Paragraph(node, document).style.name or '') and (has_label(text) or is_question_prompt(text)):
            return True
    return False


def model_built_look(document):
    """A document the app built has one look for its questions: bold in the body font, black, upright, never a
    coloured or italic heading style ("#### A. Beregn …" as Heading 4); the task titles keep their headings. No empty
    paragraph stands as spacing (after a table, between an answer and the next question): the next paragraph gets
    space before instead. Between two tables one stays, or Word would join them. Returns how many lines changed."""
    import re
    from docx.text.paragraph import Paragraph
    from lectio_core.answers.question_formatting import has_label, is_question_prompt, _set_bold
    from lectio_core.worksheets.sheet_layout import is_empty_paragraph
    changed = 0
    body = document.element.body
    for node in list(body.findall(W + 'p')):
        style = node.xpath('./w:pPr/w:pStyle/@w:val')
        name = Paragraph(node, document).style.name if style else ''
        text = ''.join(node.xpath('.//w:t/text()')).strip()
        level = re.match(r'^Heading ([3-9])$', name or '')
        if level and text and (has_label(text) or is_question_prompt(text)):
            props = node.find(W + 'pPr')
            for old in props.findall(W + 'pStyle'):
                props.remove(old)
            for run in node.iter(W + 'r'):
                rpr = run.find(W + 'rPr')
                if rpr is not None:
                    for tag in ('i', 'iCs', 'color', 'rStyle'):
                        for old in rpr.findall(W + tag):
                            rpr.remove(old)
            _set_bold(Paragraph(node, document), True)
            if _space_before(node) < 160:
                _spacing(node, before=200)
            changed += 1
    for node in list(body.findall(W + 'p')):
        if not is_empty_paragraph(node):
            continue
        previous, following = node.getprevious(), node.getnext()
        if previous is None or following is None or following.tag == W + 'sectPr':
            continue
        if previous.tag == W + 'tbl' and following.tag == W + 'tbl':
            continue
        if following.tag == W + 'p' and not is_empty_paragraph(following) and _space_before(following) < 160:
            _spacing(following, before=160)
        body.remove(node)
        changed += 1
    return changed


def ensure_task_layout(document, question_texts=(), sheets=(), label=None, keep_urls=()):
    """The task-layout rule (this module's docstring) made true in the finished answer document; the safety net
    after every path that writes one. sheets: the unanswered sheets it may be built on (paths, documents or sets of
    line keys from question_formatting.sheet_lines), also a module's other sheets; question_texts: the task's questions;
    label: answer_references.source_label of the task (None: read from the sheet's own lines in the document);
    keep_urls: the teacher's links. Returns True when the document changed."""
    from docx.text.paragraph import Paragraph
    from lectio_core.answers.preparation_document import is_preparation
    if is_preparation(document):  # a presentation's preparation: a layout of its own, no questions
        return False
    from lectio_core.answers.question_formatting import bold_questions, line_key, question_key
    from lectio_core.answers.task_blocks import keep_tasks_together, keep_boxes_together, is_math
    from lectio_core.answers.word_links import clean_literal_markdown
    body = document.element.body
    before = etree.tostring(body)
    sheet = sheet_keys(document, sheets)
    from lectio_core.worksheets.worksheet_rules import separate_subquestions, separate_sentence_analysis, grammar_roles, normalize_answers, left_margin, keep_data_together
    separate_sentence_analysis(document, sheet)
    separate_subquestions(document, sheet)
    from lectio_core.worksheets.worksheet_rules import without_loose_urls, without_placeholder_lines
    without_loose_urls(document, keep_urls)
    without_placeholder_lines(document, sheet)
    without_repeated_title(document)
    # Markdown written as text ("[Kilde](https://…)", "**") is mended in what was written in, never in the sheet's lines.
    clean_literal_markdown(document, keep=(lambda node: line_key(''.join(node.xpath('.//w:t/text()'))) in sheet) if sheet else None)
    # A "Link:" field asks for a link: its address written as text becomes a real link (word_links.link_fields).
    from lectio_core.answers.word_links import link_fields
    link_fields(document)
    if sheet:
        _settle_references(document, sheet, question_texts, label, keep_urls)
    else:
        from lectio_core.answers.answer_references import settle_document_references
        from lectio_core.answers.question_formatting import is_question_prompt, is_instruction
        known={question_key(t) for t in question_texts}
        def task_line(node):
            # Without the sheet its task lines are told by their words, as in strip_document_references: their
            # links are the teacher's ("Analyze the article using …: https://…") and stay links.
            text=''.join(node.xpath('.//w:t/text()'))
            return question_key(text) in known or is_question_prompt(text) or is_instruction(text)
        settle_document_references(document, label or '', keep_urls, skip=task_line)
    from lectio_core.worksheets.worksheet_rules import settle_figures
    settle_figures(document, sheet)
    from lectio_core.answers.section_headings import section_headings
    # Original sheet lines keep their styles; only app-authored text is eligible.
    if sheet or _model_built(document, sheet):
        section_headings(document, protected=sheet, question_texts=question_texts)
    if _model_built(document, sheet):
        model_built_look(document)
    _, lines = bold_questions(document, question_texts, sheet)
    lines = grammar_roles(document, lines, sheet)
    from lectio_core.worksheets.worksheet_rules import without_source_fragments
    without_source_fragments(document, lines)
    keep_data_together(document, lines, sheet)
    normalize_answers(document, lines, sheet)
    # New label paragraphs must participate in the same page block on the first pass as on a later pass.
    _, lines=bold_questions(document, question_texts, sheet)
    lines=grammar_roles(document, lines, sheet)
    # Questions and answers start at the text margin; numbering itself is kept on the teacher's questions.
    for node, role in lines:
        if role in ('question', 'instruction'):left_margin(Paragraph(node, document))
    if _answer_after_material(document, lines, sheet):
        _, lines = bold_questions(document, question_texts, sheet)
    # The look of the answered sheet (answer_look): the section headings at the text margin, the question's quote in
    # a frame, a rewritten list in pairs. The last two move lines, so the roles are read again: every step below
    # then sees what a later pass sees.
    from lectio_core.answers.answer_look import air_between, frame_material, headings_at_margin, pair_rewrites
    headings_at_margin(document, lines)
    if sheet is not None and frame_material(document, lines, sheet) + pair_rewrites(document, lines, sheet):
        _, lines = bold_questions(document, question_texts, sheet)
    roles = dict(lines)
    blocks, current = [], None
    for node in [n for n in body if n.tag in (W + 'p', W + 'tbl')]:
        role = roles.get(node)
        if role in ('question', 'instruction'):
            current = [node] if role == 'question' else None
            if current:
                blocks.append(current)
            continue
        if current is not None and (role == 'answer' or is_math(node) or _figure_caption(node)):
            # Only what stands under a question is its answer; a line added before the sheet's tasks is not one.
            # Without the sheet a line in a Word list of its own (number or bullet) may be the sheet's task line
            # taken for an answer ("• Investigate why …" under "2. Detective mode!"): its bold is not guessed away.
            if role == 'answer' and not (sheet is None and node.xpath('./w:pPr/w:numPr/w:numId[@w:val!="0"]')) and not _taken_apart(node):
                _plain_answer(Paragraph(node, document))
            current.append(node)
            continue
        if role is None and (node.tag == W + 'tbl' or not ''.join(node.xpath('.//w:t/text()')).strip()):
            continue
        current = None
    # An instruction over items answered one by one ("Find verballed … i følgende sætninger:" over each sentence and
    # its analysis) needs no writing room of its own: the room under it goes, as under an answer, when the first
    # line after the room is such an answered item. An item is unnumbered: a numbered question after an unanswered
    # one is the next task, and the unanswered one keeps its room.
    import re
    from lectio_core.answers.question_formatting import is_instruction
    from lectio_core.worksheets.sheet_layout import is_empty_paragraph, take_writing_lines
    starts = {block[0] for block in blocks if len(block) >= 2}
    for node, role in lines:
        text = ''.join(node.xpath('.//w:t/text()')).strip()
        if node in starts or role not in ('instruction', 'question') or not (role == 'instruction' or text.endswith(':') or is_instruction(text)):
            continue
        following = node.getnext()
        if not is_empty_paragraph(following):
            continue
        while is_empty_paragraph(following):
            following = following.getnext()
        item = ''.join(following.xpath('.//w:t/text()')).strip() if following is not None else ''
        if following in starts and not following.xpath('./w:pPr/w:numPr/w:numId[@w:val!="0"]') \
                and not re.match(r'^\s*(?:\d+(?:\.\d+)*|[a-zA-Z])[.)]\s', item):
            take_writing_lines(node)
    for block in blocks:
        if len(block) < 2:
            continue
        # The answer may end with a table of its own: the room after the table goes.
        last = block[-1]
        while last.getnext() is not None and last.getnext().tag == W + 'tbl' and (sheet is None or not _sheet_table(last.getnext(), sheet)):
            last = last.getnext()
        _take_room(last, document)
        air_between(block, roles)
    # The teacher's boxes and cells: their task lines bold too, decided the same way.
    if sheet is not None:
        for cell in body.iter(W + 'tc'):
            _, cell_lines=bold_questions(document, question_texts, sheet, cell)
            normalize_answers(document, cell_lines, sheet)
            for node,role in cell_lines:
                if role in ('question','instruction'):left_margin(Paragraph(node, document))
    without_trailing_room(document)
    keep_tasks_together(document, roles, sheet)
    keep_boxes_together(document, question_texts, sheet)
    # The last step of every answer: a section (a heading with its questions and their answers) that fits on one
    # page is not divided over two (section_pages). The tasks' own blocks are set first; a section that fits joins
    # them, one that is too tall keeps the blocks as they are.
    from lectio_core.answers.section_pages import keep_sections_whole
    keep_sections_whole(document, [node for node, role in roles.items() if role in ('question', 'instruction')],
                        [node for node, role in roles.items() if role == 'heading'],
                        [node for node, role in roles.items() if role == 'answer'])
    return etree.tostring(body) != before


def _figure_caption(node):
    """A figure's caption line right under its picture ("Figur 1: Mælk: prisdannelse"): part of the answer the figure
    belongs to, so the writing room after that answer goes too."""
    import re
    previous = node.getprevious()
    return node.tag == W + 'p' and previous is not None and bool(previous.xpath('.//w:drawing|.//w:pict')) \
        and bool(re.match(r'(?i)^(?:figur|figure)(?:\s+\d+)?\s*:', ''.join(node.xpath('.//w:t/text()')).strip()))


def _settle_references(document, sheet, question_texts, label, keep_urls):
    """Rule 7's sources (answer_references): in what was written into the sheet, a reference is removed whole, or kept
    as "(Kilde: …)" when the sheet asks for source references; the sheet's own lines and links are left as they are.
    The writer of a teacher's sheet runs no other source pass, so this is where every path gets the same result."""
    from lectio_core.answers.answer_references import settle_document_references, source_label, _url_key
    from lectio_core.answers.question_formatting import line_key, question_key
    lines = {node for node in document.element.body.iter(W + 'p') if line_key(''.join(node.xpath('.//w:t/text()'))) in sheet}
    known = {question_key(text) for text in question_texts}
    if label is None:
        label = source_label('\n'.join(''.join(node.xpath('.//w:t/text()')) for node in lines), *question_texts)
    teacher = set(keep_urls or ())
    for node in lines:
        for link in node.iter(W + 'hyperlink'):
            relation = document.part.rels.get(link.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id') or '')
            if relation is not None and relation.is_external:
                teacher.add(_url_key(relation.target_ref))
    return settle_document_references(document, label, teacher, skip=lambda node: node in lines or (
        known and question_key(''.join(node.xpath('.//w:t/text()'))) in known))


def _sheet_table(table, keys):
    from lectio_core.answers.question_formatting import line_key
    return line_key(''.join(table.xpath('.//w:t/text()'))) in keys


def ensure_task_layout_file(path, question_texts=(), sheets=(), label=None):
    """ensure_task_layout on a saved answer file, written back only when something changed. True when it did."""
    from pathlib import Path
    from docx import Document
    path = Path(path)
    if path.suffix.lower() != '.docx' or not path.is_file():
        return False
    document = Document(str(path))
    if not ensure_task_layout(document, question_texts, sheets, label):
        return False
    import os
    import tempfile
    # A file of its own: two exports of the same answer at once shared ".layout.tmp".
    descriptor, temporary = tempfile.mkstemp(prefix='.' + path.stem[:40] + '-', suffix='.docx', dir=path.parent)
    os.close(descriptor)
    try:
        document.save(temporary)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return True
