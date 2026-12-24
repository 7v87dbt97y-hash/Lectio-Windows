"""A heading in a Word file is never left alone at the foot of a page, away from what it introduces.

Teachers often make their section headings by hand ("Sammenlignende spørgsmål:" in bold and large, or with an
outline level) instead of with Word's heading styles, so the heading does not carry "keep with next" and
Word and LibreOffice alike may end a page with it. Such a paragraph is given "keep with next", and so are
the few empty lines between it and its first text. Only that page-flow property is set: the text and its
look are left exactly as the teacher made them.
"""
from __future__ import annotations

import re

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
_HEADING_STYLE = re.compile(r'^(?:heading|overskrift|title|titel|subtitle|undertitel)', re.I)
_MAX_HEADING = 150
_MAX_EMPTY_BETWEEN = 3


def _w(name):
    return '{%s}%s' % (W, name)


def _on(element):
    return element is not None and element.get(_w('val'), 'true').lower() not in ('0', 'false', 'off', 'none')


def _text(paragraph):
    return re.sub(r'\s+', ' ', ''.join(node.text or '' for node in paragraph.iter(_w('t')))).strip()


def _breaks_page(paragraph):
    properties = paragraph.find(_w('pPr'))
    return any(br.get(_w('type')) == 'page' for br in paragraph.iter(_w('br'))) or (
        properties is not None and (_on(properties.find(_w('pageBreakBefore'))) or properties.find(_w('sectPr')) is not None))


def _bold_throughout(paragraph):
    runs = [run for run in paragraph.iter(_w('r')) if ''.join(node.text or '' for node in run.iter(_w('t'))).strip()]
    return bool(runs) and all(_on(run.find(_w('rPr')).find(_w('b')) if run.find(_w('rPr')) is not None else None)
                              for run in runs)


def is_section_bar(paragraph):
    """The teacher's section bar: a short line on a coloured background of its own ("A) Comprehension Questions",
    "C) Setting"), not a numbered item and not a sentence. It introduces what follows; nobody answers it."""
    text = _text(paragraph)
    properties = paragraph.find(_w('pPr'))
    if not text or len(text) > _MAX_HEADING or properties is None or properties.find(_w('numPr')) is not None:
        return False
    shading = properties.find(_w('shd'))
    if shading is None:
        return False
    fill = (shading.get(_w('fill')) or '').lower()
    pattern = (shading.get(_w('val')) or 'clear').lower()
    coloured = fill not in ('', 'auto', 'ffffff') or pattern not in ('clear', 'nil')
    return coloured and not re.search(r'[.!?]["”’»)\]]*$', text)


HEADING_MARK = '_LectioRubrik'  # a hidden bookmark (Word hides names that start with "_") on a hand-made heading


def marked_heading(paragraph):
    """A hand-made heading whose bold the task setup took (question_formatting.mark_heading): still a heading."""
    return any((node.get(_w('name')) or '').startswith(HEADING_MARK) for node in paragraph.findall(_w('bookmarkStart')))


def is_heading(paragraph):
    """A heading by Word's styles, by an outline level, a section bar, or a short line that is bold all the way
    through (or was, before the task setup took its bold: marked_heading)."""
    text = _text(paragraph)
    if not text or len(text) > _MAX_HEADING:
        return False
    if marked_heading(paragraph):
        return True
    properties = paragraph.find(_w('pPr'))
    style = properties.find(_w('pStyle')) if properties is not None else None
    if style is not None and _HEADING_STYLE.match(style.get(_w('val'), '')):
        return True
    level = properties.find(_w('outlineLvl')) if properties is not None else None
    if level is not None and level.get(_w('val'), '9').isdigit() and int(level.get(_w('val'))) < 9:
        return True
    if is_section_bar(paragraph):
        return True
    # A bold sentence that ends in a full stop is a statement, not a heading.
    return _bold_throughout(paragraph) and not re.search(r'[.!]$', text)


def _keep(paragraph):
    from lxml import etree
    properties = paragraph.find(_w('pPr'))
    if properties is None:
        properties = etree.Element(_w('pPr'))
        paragraph.insert(0, properties)
    for old in properties.findall(_w('keepNext')):
        if _on(old):
            return False
        properties.remove(old)
    keep = etree.Element(_w('keepNext'))
    # Word's schema order: pStyle comes first, keepNext straight after it.
    style = properties.find(_w('pStyle'))
    if style is not None:
        style.addnext(keep)
    else:
        properties.insert(0, keep)
    return True


def keep_headings_with_text(root):
    """Give every heading in the XML tree (a body, a document or a table cell) "keep with next". Returns how many."""
    return sum(keep_heading_with_text(paragraph) for paragraph in list(root.iter(_w('p'))) if is_heading(paragraph))


def keep_heading_with_text(paragraph):
    """Keep one heading paragraph, and the few empty lines under it, with the first text under it. Returns how many
    paragraphs were changed (0 when nothing follows, a page break comes first, or it is already kept)."""
    if _breaks_page(paragraph):
        return 0
    between, following = [], paragraph.getnext()
    while following is not None and following.tag == _w('p') and not _text(following) \
            and not following.findall('.//' + _w('drawing')) and not _breaks_page(following) \
            and len(between) < _MAX_EMPTY_BETWEEN:
        between.append(following)
        following = following.getnext()
    if following is None or following.tag != _w('p') or not _text(following) or _breaks_page(following):
        return 0
    changed = 0
    for kept in [paragraph, *between]:
        if kept is not paragraph and _switched_off(kept):
            # The last writing line under a question is written "not kept" (question_formatting): the
            # question's block ends there and is not tied to the next task.
            break
        changed += _keep(kept)
    return changed


def _switched_off(paragraph):
    """keepNext written and switched off (w:val="0") on the paragraph itself."""
    properties = paragraph.find(_w('pPr'))
    node = properties.find(_w('keepNext')) if properties is not None else None
    return node is not None and not _on(node)
