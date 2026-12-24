"""A task on a PowerPoint slide stands in Word as it stands on the slide (the user's rule of 26/11 2026).

The sheet's lines are still the task's kept text: that text is what the model answers, what an answer is paired
with line by line, and the task's identity, so it is never changed here. The PowerPoint file is read for three
things about those lines, each taken from the file as evidence and never guessed from how a line looks:

1. rests: lines of the kept text that are not the slide's own words. The slide's number (its number field), a date
   or footer placeholder, the notes page's own number, the notes marker over a notes page with no words, and text
   that stands on the slide's layout or master and was read off the picture of the slide (a footer on every
   slide). Notes with words, a "Fra sliden før …" block and text read from a picture on the slide are the
   task's and stay;
2. looks: a short bold line standing over plain text (alone in its box over the next box, or first in its box) is
   a heading on the slide and a heading in Word; words that are bold, italic or underlined on the slide are so
   in Word, and what is plain on the slide stays plain: an instruction line ("Lav 3 slides:") is not made bold
   for being one. Only a line the student answers is made bold, with its answer under it, as in every task;
3. air: where the slide has an empty line inside a text box, or a new box begins after text that is not its
   heading, the line has space before it (never an empty paragraph, which is writing room in the app's sheets).

When the slide's paragraphs do not stand in the kept text one for one (the file was replaced, the slide is a
picture, the task's first line was rewritten), nothing is said about the task and its sheet is built as before.
What is not carried over: a bullet or an automatic number the slide draws itself (the kept text has no sign for
it), colours and sizes, and a table's grid (its cells are lines, as before).
"""
import difflib
import hashlib
import posixpath
import re
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree

from lectio_core.foundation.archives import checked_office_zip

A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
P = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
NOTES = re.compile(r'Noter til slide (\d+)')
BEFORE = 'Fra sliden før, som opgaven henviser til:'
# Placeholders that are the deck's furniture, not the slide's words.
FURNITURE = {'sldNum': 'number', 'dt': 'date', 'ftr': 'footer', 'hdr': 'footer'}
FIELDS = {'slidenum': 'number', 'datetime': 'date'}


def _flat(text):
    return ' '.join(str(text or '').split())


def _words(text):
    return re.findall(r'\w+', str(text or '').casefold())


def _target(base, name):
    return name.lstrip('/') if name.startswith('/') else posixpath.normpath(posixpath.join(base, name))


def _relations(archive, name):
    """{relation type's last word: [target part]} of one part; {} when it has none."""
    path = posixpath.join(posixpath.dirname(name), '_rels', posixpath.basename(name) + '.rels')
    if path not in archive.namelist():
        return {}
    found = {}
    for relation in ElementTree.fromstring(archive.read(path)):
        if relation.get('TargetMode') == 'External':
            continue
        found.setdefault(relation.get('Type', '').rsplit('/', 1)[-1], []).append(_target(posixpath.dirname(name), relation.get('Target', '')))
    return found


def _paragraphs(root):
    """Every paragraph of a part in the file's own order, as the app's reader takes them (text_from_office_file):
    [dict(text, kind, box, runs)]. kind: 'text', or what makes the paragraph furniture ('number', 'date', 'footer')."""
    parents = {child: parent for parent in root.iter() for child in parent}
    result = []
    for paragraph in root.iter(A + 'p'):
        box = paragraph
        while box in parents and box.tag not in (P + 'sp', P + 'graphicFrame'):
            box = parents[box]
        holder = box.find(P + 'nvSpPr/' + P + 'nvPr/' + P + 'ph') if box.tag == P + 'sp' else None
        kind = FURNITURE.get(holder.get('type', ''), 'text') if holder is not None else 'text'
        runs = []; fields = []
        for part in paragraph:
            if part.tag not in (A + 'r', A + 'fld'):
                continue
            words = ''.join(node.text or '' for node in part.iter(A + 't'))
            if not words:
                continue
            look = part.find(A + 'rPr')
            look = look if look is not None else {}
            runs.append(dict(text=words, bold=look.get('b') in ('1', 'true'), italic=look.get('i') in ('1', 'true'),
                             underline=look.get('u', 'none') != 'none'))
            fields.append(FIELDS.get(part.get('type', ''), '') if part.tag == A + 'fld' else '')
        # A paragraph that is nothing but the number or date field is that field, wherever it stands.
        if kind == 'text' and fields and all(fields) and len(set(fields)) == 1:
            kind = fields[0]
        result.append(dict(text=''.join(node.text or '' for node in paragraph.iter(A + 't')), kind=kind, box=id(box),
                           table=box.tag == P + 'graphicFrame', title=holder is not None and holder.get('type') in ('title', 'ctrTitle'), runs=runs))
    return result


def read_slide(data, page):
    """What the PowerPoint file says about one slide, or None when the file or the slide cannot be read.

    dict(paragraphs, notes, furniture): the slide's and its notes page's paragraphs (see _paragraphs), and the
    texts that stand on the slide's layout and master.
    """
    try:
        with checked_office_zip(BytesIO(data)) as archive:
            relations = {r.get('Id'): r.get('Target') for r in ElementTree.fromstring(archive.read('ppt/_rels/presentation.xml.rels'))}
            slides = ElementTree.fromstring(archive.read('ppt/presentation.xml')).findall(P + 'sldIdLst/' + P + 'sldId')
            if type(page) is not int or not 1 <= page <= len(slides):
                return None
            name = _target('ppt', relations[slides[page - 1].get(R + 'id')])
            linked = _relations(archive, name)
            notes = [p for part in linked.get('notesSlide', [])[:1] for p in _paragraphs(ElementTree.fromstring(archive.read(part)))]
            furniture = []
            for layout in linked.get('slideLayout', [])[:1]:
                for part in [layout, *_relations(archive, layout).get('slideMaster', [])[:1]]:
                    furniture += [_flat(p['text']) for p in _paragraphs(ElementTree.fromstring(archive.read(part))) if p['kind'] == 'text' and _words(p['text'])]
            return dict(paragraphs=_paragraphs(ElementTree.fromstring(archive.read(name))), notes=notes, furniture=furniture)
    except Exception:
        # A file that cannot be read says nothing about the task; the sheet is then built from the kept text alone.
        return None


def _is_furniture(line, furniture, numbers):
    """The line is the layout's or master's text read off the picture of the slide, with or without the slide's
    number after it ("Roland Barthes • kontekst • billedsprog 19"). A sign read a little wrong still counts."""
    words = [word for word in _words(line) if word not in numbers]
    if not words:
        return False
    said = ' '.join(words)
    return any(difflib.SequenceMatcher(None, said, ' '.join(_words(text))).ratio() >= 0.88 for text in furniture)


def _heading(paragraphs, index):
    """A short bold line standing over plain text: alone in its box over the next box, or first in its box."""
    paragraph = paragraphs[index]; text = _flat(paragraph['text'])
    if paragraph['title']:
        return True
    # A table's cells are one box here: its bold first cell is a column's name, never a heading over the slide's text.
    if paragraph['table']:
        return False
    if not paragraph['runs'] or not all(run['bold'] for run in paragraph['runs'] if run['text'].strip()):
        return False
    if len(text) > 70 or len(text.split()) > 8 or re.search(r'[.?!:;]$', text) or re.match(r'(?:\d+|[a-zæøå])[.)]\s', text, re.I):
        return False
    # First words in its box, and the next words of the slide are not bold.
    if any(_flat(other['text']) for other in paragraphs[:index] if other['box'] == paragraph['box']):
        return False
    following = next((other for other in paragraphs[index + 1:] if other['kind'] == 'text' and _flat(other['text'])), None)
    return following is not None and not all(run['bold'] for run in following['runs'] if run['text'].strip())


def slide_lines(text, slide, page):
    """The kept text's lines with what the slide says about each, or None when the slide does not stand in the text.

    [dict(text, rest, heading, runs, air)] for every non-empty line of text, in order. rest: the line is not the
    slide's own (the module's rule 1). heading, runs (the slide's words with bold/italic/underline, or None) and
    air are set only for lines of the slide itself.
    """
    if not slide or not _flat(text):
        return None
    kept = [line for line in str(text).split('\n') if _flat(line)]
    own = [(index, p) for index, p in enumerate(slide['paragraphs']) if _flat(p['text'])]
    def same(n, paragraph):
        # The task's first line is its heading, and the app writes a slide's bare "2.b" as "Assignment 2.b"
        # (slide_assignments.series_part): the slide's own first words then end the kept line.
        if _flat(kept[n]) == _flat(paragraph['text']):
            return True
        return n == 0 and _flat(kept[0]).casefold().endswith(' ' + _flat(paragraph['text']).casefold())
    if not own or len(kept) < len(own) or not all(same(n, p) for n, (_, p) in enumerate(own)):
        return None
    paragraphs = slide['paragraphs']; lines = []; last = None
    for n, (index, paragraph) in enumerate(own):
        entry = dict(text=kept[n], rest=paragraph['kind'] != 'text', heading=False, runs=None, air=False, own=paragraph['kind'] == 'text')
        if not entry['rest']:
            entry['heading'] = _heading(paragraphs, index)
            marked = [run for run in paragraph['runs'] if run['bold'] or run['italic'] or run['underline']]
            if marked and ''.join(run['text'] for run in paragraph['runs']) == kept[n]:
                entry['runs'] = [dict(run) for run in paragraph['runs']]
            if last is not None:
                before = paragraphs[last[0]]
                gap = any(not _flat(p['text']) and p['box'] == paragraph['box'] for p in paragraphs[last[0] + 1:index])
                # A new box is a new block, except the box right under its own heading.
                entry['air'] = gap if before['box'] == paragraph['box'] else not last[1]
            # The slide's first line is its title, whatever it looks like: the box under it follows it without air.
            last = (index, entry['heading'] or last is None)
        lines.append(entry)
    numbers = {word for p in [*paragraphs, *slide['notes']] if p['kind'] == 'number' for word in _words(p['text'])} | {str(page)}
    tail = kept[len(own):]; position = 0
    marker = NOTES.fullmatch(_flat(tail[0])) if tail else None
    if marker and int(marker[1]) == page:
        notes = [p for p in slide['notes'] if _flat(p['text'])]
        told = tail[1:1 + len(notes)]
        if len(told) == len(notes) and all(_flat(a) == _flat(p['text']) for a, p in zip(told, notes)):
            wordless = all(p['kind'] != 'text' for p in notes)
            lines.append(dict(text=tail[0], rest=wordless, heading=False, runs=None, air=False))
            lines += [dict(text=line, rest=p['kind'] != 'text', heading=False, runs=None, air=False) for line, p in zip(told, notes)]
            position = 1 + len(notes)
    kept_from_here = False
    for line in tail[position:]:
        kept_from_here = kept_from_here or _flat(line) == BEFORE
        rest = not kept_from_here and _is_furniture(line, slide['furniture'], numbers)
        lines.append(dict(text=line, rest=rest, heading=False, runs=None, air=False))
    return lines


def task_slide_lines(source, links, material_root):
    """slide_lines for a task found on a slide, read from the lesson's own copy of the PowerPoint file; else None.

    The file is the one the task was read from: the lesson's only link with the deck's title, a .pptx inside the
    app's material folder, unchanged since it was read (its digest, when the link has one).
    """
    if source.get('task_kind') != 'slide_assignment' or type(source.get('slide_page')) is not int or not source.get('slide_source_title'):
        return None
    found = [link for link in links or () if isinstance(link, dict) and link.get('title') == source['slide_source_title']
             and not link.get('error') and link.get('source_file')]
    # The same file linked twice in a lesson is one file; two different files with one title name no file.
    if not found or len({(link.get('content_digest') or '', link['source_file']) for link in found}) != 1 and (
            not all(link.get('content_digest') for link in found) or len({link['content_digest'] for link in found}) != 1):
        return None
    try:
        path = Path(found[0]['source_file']).resolve(); root = Path(material_root).resolve()
        if path.suffix.lower() != '.pptx' or not path.is_relative_to(root) or not path.is_file():
            return None
        data = path.read_bytes()
    except OSError:
        return None
    stamp = found[0].get('content_digest')
    if stamp and hashlib.sha256(data).hexdigest() != stamp:
        return None
    return slide_lines(source.get('text', ''), read_slide(data, source['slide_page']), source['slide_page'])


# An empty line of the slide is this much space before the line in the sheet. It is never an empty paragraph: in
# the app's sheets an empty paragraph is writing room, which an answer takes.
AIR_POINTS = 14


def _source_style(document, name):
    """One of the two character styles that say a word stands as the task's own source has it (question_formatting:
    SOURCE_BOLD and SOURCE_PLAIN); made the first time it is needed."""
    from docx.enum.style import WD_STYLE_TYPE
    from lectio_core.answers.question_formatting import SOURCE_BOLD
    for style in document.styles:
        if style.type == WD_STYLE_TYPE.CHARACTER and style.style_id == name:
            return style
    style = document.styles.add_style(name, WD_STYLE_TYPE.CHARACTER)
    if name == SOURCE_BOLD:
        style.font.bold = True
    return style


def write_line(document, text, look=None):
    """One line of the task in the sheet, with the slide's look when the slide said something about it.

    A heading of the slide is a Word heading under the task's own (level 2); marked words keep their bold, italic
    and underline; an empty line of the slide is space before the line. A line of the slide's own text boxes says so
    in its words' styles, so the passes that give questions their look know it stands as the teacher set it.
    Returns the paragraph.
    """
    from docx.shared import Pt
    text = text.strip()
    if look and look.get('heading'):
        return document.add_paragraph(text, style='Heading 2')
    if not (look or {}).get('own'):
        # Not a line of the slide's own text boxes (notes, text read from a picture, another task): as before.
        paragraph = document.add_paragraph(text)
    else:
        from lectio_core.answers.question_formatting import SOURCE_BOLD, SOURCE_PLAIN
        runs = look.get('runs')
        words = [dict(run) for run in runs] if runs and ''.join(run['text'] for run in runs).strip() == text else [
            dict(text=text, bold=False, italic=False, underline=False)]
        words[0]['text'] = words[0]['text'].lstrip(); words[-1]['text'] = words[-1]['text'].rstrip()
        paragraph = document.add_paragraph()
        for run in words:
            if not run['text']:
                continue
            # Each word says whether the teacher set it in bold: no later pass takes that bold, and an instruction
            # line is not made bold for being one (question_formatting: SOURCE_BOLD, SOURCE_PLAIN, source_line).
            written = paragraph.add_run(run['text'])
            written.style = _source_style(document, SOURCE_BOLD if run['bold'] else SOURCE_PLAIN)
            if run['bold']: written.bold = True
            if run['italic']: written.italic = True
            if run['underline']: written.underline = True
    if look and look.get('air'):
        paragraph.paragraph_format.space_before = Pt(AIR_POINTS)
    return paragraph

