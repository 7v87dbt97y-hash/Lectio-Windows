"""The answer document's title is written once."""
import re
import unicodedata


def _plain(text):
    return ' '.join(unicodedata.normalize('NFC',str(text or '')).replace('**','').split()).casefold().rstrip(':')


def without_repeated_title(body,title):
    """Drop the answer's own first heading when it only repeats the document's title.

    A lesson with one task gives a document named after the task; the task's heading under it said the same again.
    With several tasks every heading is needed and nothing is removed.
    """
    lines=str(body or '').split('\n')
    headings=[index for index,line in enumerate(lines) if re.match(r'^##\s+\S',line)]
    first=next((index for index,line in enumerate(lines) if line.strip()),None)
    if first is None or len(headings)!=1 or first!=headings[0] or _plain(lines[first][2:])!=_plain(title):return body
    rest=lines[first+1:]
    while rest and not rest[0].strip():rest.pop(0)
    return '\n'.join(rest)


def drop_repeated_title(document):
    """The same in a Word document: a heading right under the title that only repeats it is removed. Returns 0 or 1."""
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph
    first=[]
    for node in document.element.body:
        if node.tag!=qn('w:p'):
            if first:break
            continue
        paragraph=Paragraph(node,document)
        if not paragraph.text.strip():continue
        first.append(paragraph)
        if len(first)==2:break
    if len(first)<2:return 0
    title,heading=first
    named=lambda paragraph:bool(re.match(r'(?i)^(?:title|titel|heading|overskrift)',paragraph.style.name or ''))
    if not (named(title) and named(heading)) or _plain(title.text)!=_plain(heading.text):return 0
    heading._element.getparent().remove(heading._element)
    return 1
