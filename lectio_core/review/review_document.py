"""Conservative edits to an uploaded copy. No AI or application dependencies."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import os
import re
import tempfile

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

from lectio_core.answers.docx_elements import word_text
from lectio_core.answers.question_formatting import _heading, is_question_prompt
from lectio_core.materials.file_kind import plain_file_text

UNSUPPORTED = 'Rettelser kan lægges ind i Word, PowerPoint, Excel, PDF og tekstfiler (.docx, .pptx, .xlsx, .pdf, .txt). Gem opgaven i et af dem og ret den igen.'
# The files a correction can be written into. A PDF's corrected copy is a Word file; the others keep their own format.
EDITABLE = ('.docx', '.pptx', '.xlsx', '.pdf', '.txt', '.md')


def corrected_suffix(path):
    suffix = Path(path).suffix.lower()
    return suffix if suffix in ('.docx', '.pptx', '.xlsx') else '.docx'
PROTECTED = ('w:drawing', 'w:pict', 'm:oMath', 'm:oMathPara', 'w:fldChar', 'w:instrText', 'w:fldSimple', 'w:sdt')


def role(paragraph):
    node = paragraph._p
    if any(element.tag in {qn(tag) for tag in PROTECTED} for element in node.iter()) or any(
            ancestor.tag == qn('w:sdt') for ancestor in node.iterancestors()):
        return 'protected'
    text = paragraph.text.strip()
    if _heading(paragraph) or (text and len(text) < 240 and paragraph.runs and
                             all(run.bold for run in paragraph.runs if run.text.strip())):
        return 'heading'
    if is_question_prompt(text) or text.endswith('?') or re.match(r'^(?:\d+(?:\.\d+)*[.):]|[a-z][)])\s', text, re.I):
        return 'question'
    return 'table' if any(a.tag == qn('w:tc') for a in node.iterancestors()) else 'body'


def paragraphs(document):
    return [Paragraph(node, document._body) for node in document.element.body.iter(qn('w:p'))]


def extract(document):
    return [dict(id='P'+str(i), role=role(p), style=p.style.name if p.style else '', text=p.text)
            for i, p in enumerate(paragraphs(document), 1)]


def counts(document):
    return tuple(sum(1 for node in document.element.iter(qn(tag)))
                 for tag in ('w:drawing', 'w:pict', 'm:oMath', 'w:tbl'))


def snapshot(document, roles=None):
    found = paragraphs(document)
    roles = list(roles) if roles is not None else [role(p) for p in found]
    return [(p, p._p.xml) for p, kind in zip(found, roles) if kind in ('heading', 'question', 'protected')], counts(document)


def validate(document, before):
    locked, numbers = before
    if counts(document) != numbers or any(p._p.xml != xml for p, xml in locked):
        raise ValueError('Dokumentkontrollen fejlede: spørgsmål, overskrifter eller beskyttet indhold blev ændret. Ingen fil er gemt.')


def _span(text, old):
    if not isinstance(old, str) or not old:
        return None
    at = text.find(old)
    if at >= 0:
        return at, at+len(old)
    # Map comparable characters back to original offsets, retaining whitespace and run boundaries.
    from lectio_core.review.book_review import comparable
    normalized, positions = '', []
    for match in re.finditer(r'\s+|\S', text):
        value = ' ' if match[0].isspace() else comparable(match[0])
        if match[0] == '\u00ad':
            value = ''
        normalized += value
        positions.extend([(match.start(), match.end())] * len(value))
    needle = comparable(old)
    at = normalized.find(needle) if needle else -1
    if at < 0:
        return None
    return positions[at][0], positions[at+len(needle)-1][1]


def replace(paragraph, old, new):
    span = _span(paragraph.text, old)
    if span is None or ''.join(r.text for r in paragraph.runs) != paragraph.text:
        return None
    start, end = span
    offset, first = 0, True
    actual = paragraph.text[start:end]
    for run in paragraph.runs:
        value = run.text
        left, right = max(start-offset, 0), min(end-offset, len(value))
        if left < right:
            run.text = value[:left] + (new if first else '') + value[right:]
            first = False
        offset += len(value)
    return actual


def edit_docx(document, operations, roles=None):
    """roles: for a Word copy built from a PDF or text file, the roles load() gave its lines, which the AI was shown."""
    original = paragraphs(document)
    by_id = {'P'+str(i): p for i, p in enumerate(original, 1)}
    roles = dict(zip(by_id, roles)) if roles is not None else {key: role(p) for key, p in by_id.items()}
    before = snapshot(document, roles.values())
    changes, skipped, tails = [], 0, {}
    for op in operations:
        if not isinstance(op, dict):
            skipped += 1
            continue
        p = by_id.get(op.get('paragraph')) if isinstance(op.get('paragraph'), str) else None
        kind = op.get('kind')
        if p is None or roles[op['paragraph']] == 'protected':
            skipped += 1
            continue
        if kind == 'replace' and roles[op['paragraph']] in ('body', 'table') and isinstance(op.get('new'), str):
            old = replace(p, op.get('old'), op['new'])
            if old is not None and old != op['new']:
                changes.append(dict(kind=kind, before=old, after=op['new'], reason=str(op.get('reason') or ''), fixes=op.get('fixes', [])))
                continue
        elif kind == 'insert_after' and isinstance(op.get('text'), str) and op['text'].strip():
            # Under a question or heading, new text goes after the student's existing answer to it (the body
            # paragraphs that follow, up to the next question or heading), so it reads as part of that answer.
            index = original.index(p)
            # The place the named paragraph stands in: the body, or the table cell of a box the student writes in.
            # (The old check compared _parent, which is the same document body for every paragraph.)
            container = p._p.getparent()
            if roles[op['paragraph']] in ('heading', 'question'):
                while index + 1 < len(original) and roles['P'+str(index+2)] in ('body', 'table') \
                        and any(ancestor is container for ancestor in original[index+1]._p.iterancestors()):
                    index += 1
                p = original[index]
            # Never borrow a heading's formatting.
            donor = next((item for item in reversed(original[:index+1]) if role(item) == 'body'), None)
            node = OxmlElement('w:p')
            if donor is not None and donor._p.pPr is not None:
                node.append(deepcopy(donor._p.pPr))
            new_p = Paragraph(node, p._parent)
            run = new_p.add_run(op['text'])
            if donor is not None and donor.runs and donor.runs[0]._r.rPr is not None:
                run._r.insert(0, deepcopy(donor.runs[0]._r.rPr))
            # After the answer in the same place: a table the answer ends with is passed whole, not entered (the new
            # text went into its last cell). Two insertions at the same place keep their order.
            anchor = p._p
            while anchor.getparent() is not None and anchor.getparent() is not container:
                anchor = anchor.getparent()
            if anchor.getparent() is None:
                anchor = p._p
            tails.get(anchor, anchor).addnext(node)
            tails[anchor] = node
            changes.append(dict(kind=kind, before='', after=op['text'], reason=str(op.get('reason') or ''), fixes=op.get('fixes', [])))
            continue
        skipped += 1
    validate(document, before)
    return changes, skipped


def load(path):
    path = Path(path)
    if path.suffix.lower() == '.docx':
        from lectio_core.foundation.archives import checked_office_zip
        with checked_office_zip(path):pass  # the same checks as every Office file
        return extract(Document(path))
    if path.suffix.lower() in ('.pptx', '.xlsx', '.pdf'):
        from lectio_core.review import review_office
        return {'.pptx': review_office.load_pptx, '.xlsx': review_office.load_xlsx, '.pdf': review_office.load_pdf}[path.suffix.lower()](path)
    if path.suffix.lower() in ('.txt', '.md'):
        return [dict(id='P'+str(i), role=('heading' if re.match(r'^#{1,6}\s', line) else
                    'question' if is_question_prompt(line) or line.rstrip().endswith('?') else 'body'),
                     style='', text=word_text(line.rstrip('\r\n'))) for i, line in enumerate(plain_file_text(path.read_bytes()).splitlines(keepends=True), 1)]
    raise ValueError(UNSUPPORTED)


def apply(path, operations, *, check=None, destination=None):
    path = Path(path)
    # A text file corrected on its own stays text; the app asks for Word (corrected_suffix) when it shows the correction.
    destination = Path(destination) if destination else path.with_name(path.stem+' (rettet)'+(path.suffix.lower() if path.suffix.lower() in ('.txt', '.md') else corrected_suffix(path)))
    if destination.resolve() == path.resolve():
        raise ValueError('Originalfilen må ikke overskrives.')
    if not isinstance(operations, list):
        raise ValueError('Rettelserne kunne ikke læses.')
    skipped_extra = max(0, len(operations)-30)
    # One sign Word cannot hold in one correction stopped the whole file.
    operations = [dict(op, **{key: word_text(op[key]) for key in ('new', 'text') if isinstance(op.get(key), str)}) if isinstance(op, dict) else op
                  for op in operations[:30]]
    if path.suffix.lower() in ('.pptx', '.xlsx'):
        from lectio_core.review import review_office
        data, changes, skipped = (review_office.apply_pptx if path.suffix.lower() == '.pptx' else review_office.apply_xlsx)(path, operations, _span, check)
    elif path.suffix.lower() == '.docx' or (path.suffix.lower() in ('.txt', '.md', '.pdf') and destination.suffix.lower() == '.docx'):
        rows = None
        if path.suffix.lower() == '.docx':
            document = Document(path)
        else:
            document = Document()
            rows = load(path)
            for row in rows:
                document.add_paragraph(row['text'], style='Heading 1' if row['role'] == 'heading' else None)
        # role() takes a typed "1." or "a)" in a Word file for the teacher's numbering. A PDF's text has every list's
        # numbers typed, the student's own points too ("1. Virksomheden øger …"), so load() goes by the question's words
        # and "?" alone, and the AI was shown those roles: judged by role() here, its corrections to them were lost.
        changes, skipped = edit_docx(document, operations, [row['role'] for row in rows] if rows is not None else None)
        if check:
            check()
        stream = BytesIO()
        document.save(stream)
        data = stream.getvalue()
        reopened = Document(BytesIO(data))
        if counts(reopened) != counts(document) or [p.text for p in paragraphs(reopened)] != [p.text for p in paragraphs(document)]:
            raise ValueError('Den rettede fil kunne ikke kontrolleres. Ingen fil er gemt.')
    elif path.suffix.lower() in ('.txt', '.md'):
        rows = load(path)
        lines = plain_file_text(path.read_bytes()).splitlines(keepends=True)
        changes, skipped, inserts = [], 0, {}
        for op in operations:
            row = next((r for r in rows if isinstance(op, dict) and r['id'] == op.get('paragraph')), None)
            if row is None:
                skipped += 1
                continue
            index = rows.index(row)
            kind = op.get('kind')
            span = _span(lines[index], op.get('old')) if kind == 'replace' and row['role'] == 'body' else None
            if span and isinstance(op.get('new'), str):
                start, end = span
                old = lines[index][start:end]
                lines[index] = lines[index][:start]+op['new']+lines[index][end:]
                after = op['new']
            elif kind == 'insert_after' and isinstance(op.get('text'), str) and op['text'].strip():
                inserts.setdefault(index, []).append(op['text'])
                old, after = '', op['text']
            else:
                skipped += 1
                continue
            changes.append(dict(kind=kind, before=old, after=after, reason=str(op.get('reason') or ''), fixes=op.get('fixes', [])))
        data = ''.join(line + (('' if line.endswith(('\n', '\r')) else '\n')+'\n'.join(inserts[i])+'\n' if i in inserts else '')
                       for i, line in enumerate(lines)).encode('utf-8')
        if check:
            check()
    else:
        raise ValueError(UNSUPPORTED)
    if check:
        check()
    fd, temporary = tempfile.mkstemp(dir=destination.parent, prefix='.review-')
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(data)
        os.replace(temporary, destination)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return dict(path=destination, changes=changes, skipped=skipped+skipped_extra)
