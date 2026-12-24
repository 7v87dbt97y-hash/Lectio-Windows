"""The task's own figures go into the Word answer, under the heading of the task they belong to.

Only figures the task needs are used: images marked required (a figure the task refers to, a
marked slide) and images that came from the task's own material. Optional teaching images and
book pages read for background stay out of the answer.
"""
import re
from pathlib import Path
from lectio_core.answers.word_pictures import word_picture

LIMIT = 8


def _key(title):
    match = re.match(r'(?i)^\W*(opgave|case)\s+(\d+(?:[.,]\d+)*[a-z]?)', ' '.join(str(title or '').split()))
    return (match[1].casefold() + ' ' + match[2].replace(',', '.')) if match else ' '.join(str(title or '').split()).casefold()


def page_snapshot(image):
    """A picture of a whole material page ("Side 1"), made to read its text. Its text is already in the document."""
    import re
    title = str(image.get('title') or '').split(' · ')[0].strip()
    path = str(image.get('image_path') or '').replace('\\', '/')
    return bool(re.fullmatch(r'(?i)(?:side|page|slide|dias)\s*\d+', title) or re.search(r'/sider/side-\d+\.\w+$', path))


def task_figures(images, sources):
    """(task title or '', image) for every figure that belongs in the answer, in task order."""
    tasks = [s for s in sources if s.get('source_kind') in ('opgave', 'case') and not s.get('error')]
    by_title = {}
    for task in tasks:
        for name in [task.get('title'), *task.get('section_titles', [])]:
            if str(name or '').strip():
                by_title.setdefault(_key(name), task['title'])
    chosen, seen = [], set()
    for image in images:
        path = str(image.get('image_path') or '')
        if not path or path in seen or not Path(path).is_file() or page_snapshot(image):
            continue
        owner = by_title.get(_key(str(image.get('title') or '').split(' · ')[0]), '')
        if not (owner or image.get('required')):
            continue
        seen.add(path)
        chosen.append((owner, image))
    return chosen[:LIMIT]


def first_text_width(document):
    """The first section's text width in EMU, which figures are scaled to. A file without page size or margins
    (python-docx reads None) gets sheet_layout's text width, which has a default for it."""
    section = document.sections[0]
    try:
        return int(section.page_width - section.left_margin - section.right_margin)
    except TypeError:
        from lectio_core.worksheets.sheet_layout import text_width
        return text_width(document)


def add_task_figures(document, images, sources):
    """Insert the task's figures after its heading (or after the title); returns how many were added."""
    from docx.shared import Cm, Pt
    figures = task_figures(images, sources)
    if not figures:
        return 0
    paragraphs = document.paragraphs
    headings = {}
    for paragraph in paragraphs:
        if paragraph.style.name.startswith('Heading') and paragraph.text.strip():
            headings.setdefault(_key(paragraph.text), paragraph)
    title = next((p for p in paragraphs if p.style.name == 'Title'), None)
    anchors = {}
    width = first_text_width(document)
    added = 0
    for owner, image in figures:
        heading = headings.get(_key(owner)) if owner else None
        anchor = anchors.get(id(heading)) or heading or anchors.get('title') or title
        if anchor is None:
            continue
        picture = document.add_paragraph()
        try:
            # A WebP figure is converted to PNG; an unreadable one fails here and is left out.
            shape = picture.add_run().add_picture(word_picture(image['image_path']) or image['image_path'])
        except Exception:
            # An unreadable image file leaves the answer as text, never a broken document.
            picture._p.getparent().remove(picture._p)
            continue
        ratio = min(1, width / shape.width, int(Cm(9)) / shape.height)
        shape.width, shape.height = int(shape.width * ratio), int(shape.height * ratio)
        picture.paragraph_format.keep_with_next = True
        caption = document.add_paragraph()
        run = caption.add_run(str(image.get('title') or 'Figur fra opgaven').split(' · ')[-1])
        run.italic = True
        run.font.size = Pt(9)
        caption.paragraph_format.space_after = Pt(10)
        anchor._p.addnext(picture._p)
        picture._p.addnext(caption._p)
        anchors[id(heading) if heading is not None else 'title'] = caption
        added += 1
    return added
