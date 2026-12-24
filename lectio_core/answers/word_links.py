"""Markdown never reaches the Word file as literal characters.

A link written "[Hamilton](https://…)" becomes a real Word hyperlink on its text; "**", "`" and a leading "#" are
markup, not words. add_word_inline (the writers) renders them so, and clean_literal_markdown (the final guard) mends a
paragraph where they were written literally all the same, in the body, the teacher's boxes and table cells.
"""
import copy
import re

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
LINK = re.compile(r'\[([^\[\]\n]+)\]\((https?://[^\s()]+(?:\([^\s()]*\))?[^\s()]*)\)')
_HYPERLINK_TYPE = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink'


def split_links(text):
    """[(text, url or None)]: the pieces of text, a link's own words with its address."""
    pieces, at = [], 0
    for match in LINK.finditer(text):
        if match.start() > at:
            pieces.append((text[at:match.start()], None))
        pieces.append((match[1], match[2]))
        at = match.end()
    if at < len(text):
        pieces.append((text[at:], None))
    return pieces


def _link_look(props):
    """A link reads as one: blue and underlined, in the run's own font and size."""
    from docx.oxml import OxmlElement
    for tag in ('color', 'u'):
        for node in props.findall(W + tag):
            props.remove(node)
    # Each in its place in w:rPr (colour before size, underline after highlight): appended last, after w:sz or
    # w:lang, they broke the order Word reads.
    if hasattr(props, 'get_or_add_color'):
        colour = props.get_or_add_color()
        underline = props.get_or_add_u()
    else:
        colour = OxmlElement('w:color');props.append(colour)
        underline = OxmlElement('w:u');props.append(underline)
    colour.set(W + 'val', '0563C1')
    underline.set(W + 'val', 'single')


def hyperlink(part, run, url):
    """The run (a w:r element) wrapped in a w:hyperlink to url, made in place. Returns the hyperlink element."""
    from docx.oxml import OxmlElement
    ident = part.relate_to(url, _HYPERLINK_TYPE, is_external=True)
    link = OxmlElement('w:hyperlink')
    link.set(R + 'id', ident)
    props = run.find(W + 'rPr')
    if props is None:
        props = OxmlElement('w:rPr')
        run.insert(0, props)
    _link_look(props)
    run.addprevious(link)
    link.append(run)
    return link


def add_link(paragraph, text, url):
    """A run with text as a hyperlink to url at the end of the paragraph; returns the python-docx Run to style."""
    run = paragraph.add_run(text)
    hyperlink(paragraph.part, run._r, url)
    return run


def _plain(text, first):
    text = text.replace('**', '').replace('`', '')
    return re.sub(r'^\s*#{1,6}\s+', '', text) if first else text


def clean_literal_markdown(document, keep=None):
    """Literal Markdown in the document's paragraphs mended: links become hyperlinks, "**", "`" and a leading "#"
    go. keep(paragraph element) -> True leaves a paragraph as it is (a line of the teacher's sheet). Returns how many
    paragraphs changed."""
    changed = 0
    for paragraph in list(document.element.body.iter(W + 'p')):
        text = ''.join(paragraph.xpath('.//w:t/text()'))
        if not text or not (LINK.search(text) or '**' in text or '`' in text or re.match(r'^\s*#{1,6}\s', text)):
            continue
        if keep is not None and keep(paragraph):
            continue
        runs = [run for run in paragraph.xpath('./w:r|./w:hyperlink/w:r') if run.find(W + 't') is not None]
        before = changed
        for index, run in enumerate(runs):
            texts = run.findall(W + 't')
            if len(texts) != 1:
                continue
            value = texts[0].text or ''
            pieces = split_links(value) if run.getparent().tag != W + 'hyperlink' else [(value, None)]
            if len(pieces) == 1 and pieces[0][1] is None:
                cleaned = _plain(value, index == 0)
                if cleaned != value:
                    texts[0].text = cleaned
                    texts[0].set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
                    changed = before + 1
                continue
            anchor = run
            for piece, url in pieces:
                new = copy.deepcopy(run)
                node = new.find(W + 't')
                node.text = piece if url else _plain(piece, index == 0 and anchor is run)
                node.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
                anchor.addnext(new)
                anchor = hyperlink(document.part, new, url) if url else new
            run.getparent().remove(run)
            changed = before + 1
    return changed


_FIELD = re.compile(r'(?i)^\s*(?:[-•*–]\s*)?(?:link|url|enlace|lien)\s*:\s*(https?://\S+?)[.,;)]?\s*$')


def link_fields(document):
    """A "Link:" field with its address written as text ("Link: https://…") gets that address as a real Word link on
    the address, wherever the line stands (body, box, list); the label keeps its look. A line already holding a
    link is left as it is. Returns how many became links."""
    import copy
    made = 0
    for node in list(document.element.body.iter(W + 'p')):
        if node.xpath('.//w:hyperlink'):
            continue
        match = _FIELD.match(''.join(node.xpath('.//w:t/text()')))
        if not match:
            continue
        url = match[1]
        for run in node.findall(W + 'r'):
            texts = run.findall(W + 't')
            value = ''.join(t.text or '' for t in texts)
            if url not in value:
                continue
            before, after = value.split(url, 1)
            # The address gets a run of its own, a copy of the run it stood in, and becomes the link.
            link_run = copy.deepcopy(run)
            for t in link_run.findall(W + 't'):
                link_run.remove(t)
            from docx.oxml import OxmlElement
            t = OxmlElement('w:t'); t.text = url
            link_run.append(t)
            for t in texts[1:]:
                run.remove(t)
            texts[0].text = before
            texts[0].set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
            run.addnext(link_run)
            props = link_run.find(W + 'rPr')
            if props is not None:
                for tag in ('b', 'bCs'):
                    for old in props.findall(W + tag):
                        props.remove(old)
            hyperlink(document.part, link_run, url)
            if after:
                tail = copy.deepcopy(run)
                tail.findall(W + 't')[0].text = after
                link_run.getparent().addnext(tail)
            made += 1
            break
    return made
