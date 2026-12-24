"""Section labels in app-authored text use Word headings; teacher styles are immutable."""
import re


def section_label(paragraph, document, colon=False):
    """colon: a source line of one to three words ending in a lone colon ("Pararbejde:" over the task line) may be a
    label too; in written answers a colon line is an answer's own label ("Claim:") and never one."""
    from lectio_core.answers.question_formatting import has_label, is_question_prompt, is_instruction
    from lectio_core.worksheets.worksheet_rules import listed, is_caption
    text=paragraph.text.strip()
    if colon and re.fullmatch(r'[^\W\d_][\w -]{0,40}:',text) and len(text.split())<=3:text=text[:-1].rstrip()
    if not text or not text[0].isupper() or len(text.split())>6 or len(text)>70:return False
    if re.search(r'[.:;?!="“”\d\n]',text) or listed(paragraph) or has_label(text):return False
    if is_question_prompt(text) or is_instruction(text) or is_caption(paragraph,document):return False
    # Short sentences and replies are not section labels. Ambiguous prose needs explicit model markup.
    if re.search(r'(?i)\b(?:er|var|har|havde|skal|kan|vil|blev|bliver|is|are|was|were|has|have|can|will)\b',text):return False
    if re.match(r'(?i)^(?:jeg|du|han|hun|vi|de|det|den|the (?:answer|result)|yes|no|ja|nej)\b',text):return False
    return True


_QUOTE_END=re.compile(r'["“”»«’‘\']$')


def section_headings(document, protected=(), candidates=None, question_texts=()):
    """Infer only at section boundaries; explicit headings and source styles survive repeated passes."""
    from lectio_core.answers.question_formatting import line_key, question_key, is_question_prompt, is_instruction, _heading
    paragraphs=list(document.paragraphs)
    allowed=None if candidates is None else set(candidates)
    known={question_key(t) for t in question_texts}
    level=1
    keys=[line_key(q.text) for q in paragraphs]
    for index,p in enumerate(paragraphs):
        style=p.style.name
        match=re.fullmatch(r'Heading ([1-9])',style)
        if match:
            # Only task-level headings establish the parent; sibling labels never deepen themselves.
            if int(match[1])==1:level=2
            continue
        if style=='Title':level=1;continue
        if line_key(p.text) in (protected or ()) or allowed is not None and p._p not in allowed:continue
        if question_key(p.text) in known or not section_label(p,document,colon=allowed is not None):continue
        following=next((q for q in paragraphs[index+1:] if q.text.strip()),None)
        if following is None:continue
        # A line that stands several times ("Tonny Nielsen Bruun" under each quote) is a name or a source line.
        if keys.count(line_key(p.text))>1:continue
        previous=next((q for q in reversed(paragraphs[:index]) if q.text.strip()),None)
        separated=index>0 and not paragraphs[index-1].text.strip()
        task=lambda q:is_question_prompt(q.text) or is_instruction(q.text)
        # Source-only setup paragraphs contain no answers; inserted replies need a section boundary.
        if previous is not None and not separated and task(previous):
            if allowed is None or previous.text.rstrip().endswith('?'):continue
        # A section label opens a part of the task: a task line stands right before or right after it. A short line
        # inside reading or case text (after its prose or a quote, before more prose) is the text's own and keeps
        # its look: the name under a quote, the text's own sub-heading.
        if previous is not None and _QUOTE_END.search(previous.text.strip()):continue
        if previous is None or _heading(previous):
            if not task(following):continue
        elif not task(previous) and not (separated and task(following)):continue
        # A teacher's file may have no heading styles (Word writes only those in use): the line keeps its own look,
        # as in subheadings_as_headings, rather than the sheet getting a heading style it never had.
        try:p.style=document.styles['Heading '+str(level)]
        except KeyError:continue
        for run in p.runs:
            run.bold=None
        # A heading carries no colon of its own ("Pararbejde:" is the heading "Pararbejde").
        if p.text.rstrip().endswith(':'):
            last=[run for run in p.runs if run.text.strip()][-1]
            last.text=last.text.rstrip()[:-1].rstrip()
        p.paragraph_format.keep_with_next=True
