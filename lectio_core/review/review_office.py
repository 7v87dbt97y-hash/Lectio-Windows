"""Corrections in PowerPoint and Excel files, edited as their own XML so nothing but the student's text changes.

The same rules as Word (review_document): a copy is written, the original is never touched, titles and
protected content stay as they were, and the saved file is reopened and checked before it replaces anything.
A PDF cannot be edited in place; its text is read and the corrected copy is a Word file.
"""
from copy import deepcopy
from io import BytesIO
from pathlib import PurePosixPath
import re
import zipfile

from lxml import etree

from lectio_core.answers.docx_elements import word_text
from lectio_core.answers.question_formatting import is_question_prompt

A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
S = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PKG = 'http://schemas.openxmlformats.org/package/2006/relationships'
CT = 'http://schemas.openxmlformats.org/package/2006/content-types'


def _q(ns, tag):
    return '{%s}%s' % (ns, tag)


def _number(name):
    found = re.search(r'(\d+)\.xml$', name)
    return int(found[1]) if found else 0


def _parse(data):
    # lxml's own limits on huge trees stay on, and nothing is fetched from the network.
    return etree.fromstring(data, etree.XMLParser(resolve_entities=False, remove_blank_text=False, no_network=True))


def _xml(root):
    return etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)


def _question_role(text):
    return 'question' if is_question_prompt(text) or text.rstrip().endswith('?') else ''


class Package:
    """An Office file as its parts; changed parts are written back in their original order."""

    def __init__(self, path):
        from lectio_core.foundation.archives import checked_office_zip
        try:
            with checked_office_zip(path) as archive:
                self.infos = archive.infolist()
                self.parts = {info.filename: archive.read(info.filename) for info in self.infos}
        except (zipfile.BadZipFile, OSError) as exc:
            raise ValueError('Filen kunne ikke åbnes som ' + ('PowerPoint' if str(path).lower().endswith('.pptx') else 'Excel')
                             + '. Gem den igen i programmet og ret den igen.') from exc
        self.trees = {}

    def tree(self, name):
        if name not in self.trees:
            self.trees[name] = _parse(self.parts[name])
        return self.trees[name]

    def save(self):
        for name, root in self.trees.items():
            if name in self.parts:
                self.parts[name] = _xml(root)
        stream = BytesIO()
        with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as archive:
            for info in self.infos:
                if info.filename in self.parts:
                    archive.writestr(info, self.parts[info.filename])
        return stream.getvalue()


def check_package(data):
    """The saved file opens as a zip and every XML part parses, or nothing is saved."""
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            if archive.testzip() is not None:
                raise ValueError
            for name in archive.namelist():
                if name.endswith(('.xml', '.rels')):
                    _parse(archive.read(name))
    except Exception as exc:
        raise ValueError('Den rettede fil kunne ikke kontrolleres. Ingen fil er gemt.') from exc


def _replace_in_runs(runs, start, end, new):
    """Replace text[start:end] across text nodes, keeping each run's formatting (as review_document.replace)."""
    offset, first = 0, True
    for node in runs:
        value = node.text or ''
        left, right = max(start-offset, 0), min(end-offset, len(value))
        if left < right:
            node.text = value[:left] + (new if first else '') + value[right:]
            first = False
        offset += len(value)
    return not first


# ---------- PowerPoint ----------

def _slides(package):
    """The slides in the presentation's own order (sldIdLst), not by file number: moved slides kept their old number."""
    files = sorted((name for name in package.parts if re.match(r'ppt/slides/slide\d+\.xml$', name)), key=_number)
    try:
        import posixpath
        P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
        rels = {rel.get('Id'): rel.get('Target') for rel in package.tree('ppt/_rels/presentation.xml.rels')}
        order = []
        for node in package.tree('ppt/presentation.xml').iter('{'+P+'}sldId'):
            target = rels.get(node.get(_q(R, 'id')), '')
            name = target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join('ppt', target))
            if name in files and name not in order:order.append(name)
        return order + [name for name in files if name not in order]
    except Exception:
        return files


def _pptx_paragraphs(package):
    """Every text paragraph on every slide, in slide order: (slide number, paragraph element, role)."""
    found = []
    # The number is the slide's place in the show, as PowerPoint shows it, not the number in its file name.
    for number, name in enumerate(_slides(package), 1):
        root = package.tree(name)
        for paragraph in root.iter(_q(A, 'p')):
            shape = next((a for a in paragraph.iterancestors(_q(P, 'sp'))), None)
            placeholder = shape.find('.//' + _q(P, 'ph')) if shape is not None else None
            if any(a.tag == _q(A, 'tc') for a in paragraph.iterancestors()):
                kind = 'table'
            elif placeholder is not None and placeholder.get('type') in ('title', 'ctrTitle', 'subTitle'):
                kind = 'heading'
            else:
                kind = _question_role(_pptx_text(paragraph)) or 'body'
            if any(child.tag in (_q(A, 'fld'),) for child in paragraph):
                kind = 'protected'
            found.append((number, paragraph, kind))
    return found


def _pptx_runs(paragraph):
    return [run.find(_q(A, 't')) for run in paragraph.findall(_q(A, 'r')) if run.find(_q(A, 't')) is not None]


def _pptx_text(paragraph):
    return ''.join(node.text or '' for node in _pptx_runs(paragraph))


def load_pptx(path):
    package = Package(path)
    return [dict(id='P'+str(i), role=kind, style='Slide '+str(slide), text=_pptx_text(paragraph))
            for i, (slide, paragraph, kind) in enumerate(_pptx_paragraphs(package), 1)]


def apply_pptx(path, operations, span, check=None):
    package = Package(path)
    found = _pptx_paragraphs(package)
    by_id = {'P'+str(i): (paragraph, kind) for i, (_, paragraph, kind) in enumerate(found, 1)}
    locked = [(paragraph, etree.tostring(paragraph)) for _, paragraph, kind in found if kind in ('heading', 'question', 'protected')]
    changes, skipped, tails = [], 0, {}
    for op in operations:
        target = by_id.get(op.get('paragraph')) if isinstance(op, dict) and isinstance(op.get('paragraph'), str) else None
        if target is None or target[1] == 'protected':
            skipped += 1
            continue
        paragraph, kind = target
        if op.get('kind') == 'replace' and kind in ('body', 'table') and isinstance(op.get('new'), str):
            text = _pptx_text(paragraph)
            found_span = span(text, op.get('old'))
            if found_span and text[found_span[0]:found_span[1]] != op['new']:
                before = text[found_span[0]:found_span[1]]
                _replace_in_runs(_pptx_runs(paragraph), found_span[0], found_span[1], op['new'])
                changes.append(dict(kind='replace', before=before, after=op['new'], reason=str(op.get('reason') or ''), fixes=op.get('fixes', [])))
                continue
        elif op.get('kind') == 'insert_after' and isinstance(op.get('text'), str) and op['text'].strip() and kind != 'heading':
            # A new paragraph in the same text box, formatted like the paragraph it follows.
            node = etree.Element(_q(A, 'p'))
            if paragraph.find(_q(A, 'pPr')) is not None:
                node.append(deepcopy(paragraph.find(_q(A, 'pPr'))))
            run = etree.SubElement(node, _q(A, 'r'))
            first = paragraph.find(_q(A, 'r'))
            if first is not None and first.find(_q(A, 'rPr')) is not None:
                run.append(deepcopy(first.find(_q(A, 'rPr'))))
            etree.SubElement(run, _q(A, 't')).text = op['text']
            tails.get(op['paragraph'], paragraph).addnext(node)
            tails[op['paragraph']] = node
            changes.append(dict(kind='insert_after', before='', after=op['text'], reason=str(op.get('reason') or ''), fixes=op.get('fixes', [])))
            continue
        skipped += 1
    if any(etree.tostring(paragraph) != xml for paragraph, xml in locked):
        raise ValueError('Dokumentkontrollen fejlede: titler, spørgsmål eller beskyttet indhold blev ændret. Ingen fil er gemt.')
    if check:
        check()
    data = package.save()
    check_package(data)
    return data, changes, skipped


# ---------- Excel ----------

def _column(reference):
    found = re.match(r'[A-Za-z]+', str(reference or ''))
    if not found:return 0  # a cell without its reference
    letters = found[0].upper()
    value = 0
    for letter in letters:
        value = value*26 + ord(letter) - 64
    return value


def _letters(number):
    out = ''
    while number:
        number, rest = divmod(number-1, 26)
        out = chr(65+rest) + out
    return out


def _sheets(package):
    """(sheet name, part name) in the workbook's order."""
    workbook = package.tree('xl/workbook.xml')
    rels = package.tree('xl/_rels/workbook.xml.rels')
    targets = {rel.get('Id'): rel.get('Target') for rel in rels}
    result = []
    for sheet in workbook.iter(_q(S, 'sheet')):
        target = targets.get(sheet.get(_q(R, 'id')), '')
        import posixpath
        part = target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join('xl', target))
        if part in package.parts:
            result.append((sheet.get('name'), part))
    return result


def _shared(package):
    if 'xl/sharedStrings.xml' not in package.parts:
        return []
    return [''.join(node.text or '' for node in item.iter(_q(S, 't'))) for item in package.tree('xl/sharedStrings.xml').iter(_q(S, 'si'))]


def _cell_text(cell, shared):
    kind = cell.get('t')
    formula = cell.find(_q(S, 'f'))
    if formula is not None and (formula.text or '').strip():
        return '=' + formula.text
    if kind == 'inlineStr':
        return ''.join(node.text or '' for node in cell.iter(_q(S, 't')))
    value = cell.find(_q(S, 'v'))
    if value is None or value.text is None:
        return ''
    if kind == 's':
        # An index that is no number points at no text, like one past the end (int() raised in English).
        index = int(value.text) if value.text.strip().isdecimal() else -1
        return shared[index] if 0 <= index < len(shared) else ''
    return value.text


def _place(reference):
    """(column, row) of a reference such as "B3", or None for a cell without one ("r" may be left out of the file)."""
    found = re.fullmatch(r'([A-Za-z]{1,3})([1-9]\d*)', str(reference or ''))
    return (_column(found[1]), int(found[2])) if found else None


def _area(ref):
    """(first column, first row, last column, last row) of "C1:C3" or "C1", or None."""
    first, _, last = str(ref or '').replace('$', '').partition(':')
    start, end = _place(first), _place(last or first)
    return start + end if start and end else None


def _xlsx_cells(package):
    shared = _shared(package)
    found = []
    for name, part in _sheets(package):
        root = package.tree(part)
        # A formula over several cells (shared, array, data table) is one thing in the file. Changing one of its cells
        # broke the rest: the followers of a rewritten shared master pointed at a formula no longer there, and Excel
        # called the file damaged. Neither the formula nor the cells it fills are ours to change.
        areas = [_area(f.get('ref')) for f in root.iter(_q(S, 'f')) if f.get('t') in ('array', 'dataTable')]
        for cell in root.iter(_q(S, 'c')):
            text = _cell_text(cell, shared)
            if text.strip():
                formula, place = cell.find(_q(S, 'f')), _place(cell.get('r'))
                grouped = formula is not None and (formula.get('t') in ('shared', 'array', 'dataTable') or formula.get('ref') or formula.get('si'))
                inside = place and any(area and area[0] <= place[0] <= area[2] and area[1] <= place[1] <= area[3] for area in areas)
                kind = 'protected' if grouped or inside else (_question_role(text) or 'table')
                found.append((name, part, cell, text, kind))
    return found


def load_xlsx(path):
    package = Package(path)
    return [dict(id='P'+str(i), role=kind, style=name+'!'+cell.get('r', ''), text=text)
            for i, (name, _, cell, text, kind) in enumerate(_xlsx_cells(package), 1)]


def _as_in_the_file(value):
    """A Danish number or formula as an Excel file holds it: "13,5" is 13.5, and "=SUM(A1;B1)*0,25" is "=SUM(A1,B1)*0.25".
    As text the number was left out of every sum, and the formula made Excel call the workbook damaged. "1,250" can be
    either notation and is left as it was written."""
    text = value.strip()
    if re.fullmatch(r'-?(?:\d{1,3}(?:\.\d{3})+|\d+),\d+', text) and not re.fullmatch(r'-?[1-9]\d{0,2},\d{3}', text):
        return text.replace('.', '').replace(',', '.')
    if not text.startswith('=') or '{' in text:
        return value
    # Words in "…" and a sheet's name in '…' stay. ";" parts the arguments only in Danish notation, where every "," in a
    # number is its decimal sign; without it a "," is one only outside a function's own parentheses.
    parts = re.split(r'("(?:[^"]|"")*"|\'(?:[^\']|\'\')*\')', text)
    danish, calls = any(';' in part for part in parts[::2]), []

    def sign(found):
        token = found[0]
        if token.endswith('('):
            calls.append(len(token) > 1)
        elif token == ')':
            calls[-1:] = []
        elif token == ';':
            return ','
        elif danish or not (calls and calls[-1]):
            return token.replace(',', '.')
        return token
    return ''.join(part if index % 2 else re.sub(r'[\w.]*\(|\)|;|(?<![\w.$])\d+,\d+', sign, part) for index, part in enumerate(parts))


def _set_cell(cell, value):
    """A number stays a number, "=…" becomes a formula Excel recalculates, anything else is text in the cell."""
    if cell.get('t') not in ('s', 'inlineStr') or value.strip().startswith('='):
        value = _as_in_the_file(value)
    for child in list(cell):
        if child.tag in (_q(S, 'v'), _q(S, 'f'), _q(S, 'is')):
            cell.remove(child)
    cell.attrib.pop('t', None)
    stripped = value.strip()
    if stripped.startswith('=') and len(stripped) > 1:
        etree.SubElement(cell, _q(S, 'f')).text = stripped[1:]
    elif re.fullmatch(r'-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?', stripped):
        etree.SubElement(cell, _q(S, 'v')).text = stripped
    else:
        cell.set('t', 'inlineStr')
        text = etree.SubElement(etree.SubElement(cell, _q(S, 'is')), _q(S, 't'))
        text.text = value
        if value != value.strip():
            text.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')


def _formula_allowed(value):
    """A formula is held to the app's own rule for formulas (validate_formula): no web call, link, DDE or other workbook.
    The AI's text comes from the student's file and the teacher's, which are not to be trusted."""
    from lectio_core.office.formulas import validate_formula
    stripped = value.strip()
    if not stripped.startswith('=') or len(stripped) < 2:
        return True
    try:
        validate_formula(stripped)
    except ValueError:
        return False
    # A formula that does not add up makes Excel call the whole workbook damaged.
    code = re.sub(r'"(?:[^"]|"")*"|\'(?:[^\']|\'\')*\'', '', stripped)
    return '"' not in code and code.count('(') == code.count(')')


def _empty_cell_right(cell):
    """The first empty cell to the right in the same row, created in column order when it does not exist.

    None when no cell can be placed there: a row whose cells have no reference (they stand by their order, which a new
    cell would shift) or Excel's last column (XFD, 16.384) reached."""
    row = cell.getparent()
    if _place(cell.get('r')) is None or any(_place(c.get('r')) is None for c in row.findall(_q(S, 'c'))):
        return None
    number = str(_place(cell.get('r'))[1])
    column = _column(cell.get('r')) + 1
    cells = {c.get('r'): c for c in row.findall(_q(S, 'c'))}
    while True:
        if column > 16384:
            return None
        name = _letters(column) + number
        existing = cells.get(name)
        if existing is None:
            new = etree.Element(_q(S, 'c'), r=name)
            if cell.get('s'):
                new.set('s', cell.get('s'))
            later = [c for c in row.findall(_q(S, 'c')) if _column(c.get('r', 'A1')) > column]
            if later:
                later[0].addprevious(new)
            else:
                row.append(new)
            spans = row.get('spans')
            if spans and ':' in spans:
                # Excel writes several ranges ("1:5 8:10") when columns are empty between: only the last one grows.
                ranges = spans.split();low, _, high = ranges[-1].partition(':')
                if high.isdigit():
                    ranges[-1] = low+':'+str(max(int(high), column));row.set('spans', ' '.join(ranges))
            return new
        if not any(child.tag in (_q(S, 'v'), _q(S, 'f'), _q(S, 'is')) for child in existing):
            return existing
        column += 1


def _recalculate_on_open(package):
    """Changed numbers and formulas must not show Excel's old cached results: recalculate on open, drop the calc chain."""
    workbook = package.tree('xl/workbook.xml')
    calc = workbook.find(_q(S, 'calcPr'))
    if calc is None:
        calc = etree.SubElement(workbook, _q(S, 'calcPr'))
    calc.set('fullCalcOnLoad', '1')
    if 'xl/calcChain.xml' in package.parts:
        del package.parts['xl/calcChain.xml']
        rels = package.tree('xl/_rels/workbook.xml.rels')
        for rel in list(rels):
            if (rel.get('Target') or '').endswith('calcChain.xml'):
                rels.remove(rel)
        types = package.tree('[Content_Types].xml')
        for item in list(types):
            if (item.get('PartName') or '').endswith('/calcChain.xml'):
                types.remove(item)


def apply_xlsx(path, operations, span, check=None):
    package = Package(path)
    found = _xlsx_cells(package)
    by_id = {'P'+str(i): (cell, text, kind) for i, (_, _, cell, text, kind) in enumerate(found, 1)}
    locked = [(cell, etree.tostring(cell)) for _, _, cell, _, kind in found if kind in ('question', 'protected')]
    changes, skipped, tails = [], 0, {}
    for op in operations:
        target = by_id.get(op.get('paragraph')) if isinstance(op, dict) and isinstance(op.get('paragraph'), str) else None
        # A question cell is the teacher's: an answer may go beside it, never into it.
        if target is None or target[2] == 'protected':
            skipped += 1
            continue
        cell, text, kind = target
        if op.get('kind') == 'replace' and kind != 'question' and isinstance(op.get('new'), str):
            found_span = span(text, op.get('old'))
            new = _as_in_the_file(op['new']) if text.startswith('=') and ',' not in str(op.get('old')) else op['new']
            value = text[:found_span[0]] + new + text[found_span[1]:] if found_span else ''
            # A refused formula skips this one correction before the cell is touched; the others are still written.
            if found_span and text[found_span[0]:found_span[1]] != op['new'] and _formula_allowed(value):
                before = text[found_span[0]:found_span[1]]
                _set_cell(cell, value)
                by_id[op['paragraph']] = (cell, value, kind)
                changes.append(dict(kind='replace', before=before, after=op['new'], reason=str(op.get('reason') or ''),
                                    fixes=op.get('fixes', []), where=cell.get('r', '')))
                continue
        elif op.get('kind') == 'insert_after' and isinstance(op.get('text'), str) and op['text'].strip() and _formula_allowed(op['text']):
            new = _empty_cell_right(tails.get(op['paragraph'], cell))
            if new is not None:
                _set_cell(new, op['text'])
                tails[op['paragraph']] = new
                changes.append(dict(kind='insert_after', before='', after=op['text'], reason=str(op.get('reason') or ''),
                                    fixes=op.get('fixes', []), where=new.get('r', '')))
                continue
        skipped += 1
    if any(etree.tostring(cell) != xml for cell, xml in locked):
        raise ValueError('Dokumentkontrollen fejlede: spørgsmål eller beskyttede celler blev ændret. Ingen fil er gemt.')
    if changes:
        _recalculate_on_open(package)
    if check:
        check()
    data = package.save()
    check_package(data)
    return data, changes, skipped


# ---------- PDF ----------

def load_pdf(path):
    """The PDF's text, one row per line, with its page; a scanned PDF without text gives no rows."""
    from pypdf import PdfReader
    try:
        pages = list(PdfReader(str(path)).pages)
    except Exception as exc:
        raise ValueError('PDF-filen kunne ikke læses, så rettelserne kan ikke lægges ind. Gem opgaven som Word og ret den igen.') from exc
    rows = []
    for page_number, page in enumerate(pages, 1):
        try:
            text = page.extract_text() or ''
        except Exception:
            text = ''
        for line in text.splitlines():
            # A sign the PDF's font has no letter for ("fi" as one sign) comes out as a control character, which Word cannot
            # hold: inside a word it shows as "\ufffd", so the student sees that something is missing there.
            line = word_text(re.sub('(?<=\\w)[\x00-\x08\x0e-\x1f\ud800-\udfff]+(?=\\w)', '\ufffd', re.sub(r'[ \t]+', ' ', line))).strip()
            if line:
                rows.append(dict(id='P'+str(len(rows)+1), role=_question_role(line) or 'body', style='Side '+str(page_number), text=line))
    if not rows:
        raise ValueError('Der kunne ikke læses tekst i PDF-filen, så rettelserne kan ikke lægges ind. Gem opgaven som Word og ret den igen.')
    return rows
