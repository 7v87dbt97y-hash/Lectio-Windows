"""A check report for every generated Word and Excel file, read from the saved file itself.

The report says what the file really contains (text, figures, tables, formulas), whether it
opens, and the concrete flaws found: leftover placeholders, cells with Excel errors, unanswered
numbered questions and material the answer had to do without.
"""
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from lectio_core.answers.answer_review import _PLACEHOLDER

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
S = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
EXCEL_ERRORS = ('#REF!', '#DIV/0!', '#VALUE!', '#NAME?', '#NUM!', '#N/A', '#NULL!', '#SPILL!', '#CALC!')


def check(state, label, detail=''):
    return dict(state=state, label=label, detail=detail)


def _plural(count, one, many):
    return f'{count} {one if count == 1 else many}'


def word_facts(path):
    """Words, paragraphs, headings, figures, tables and placeholders in a .docx file."""
    from lectio_core.foundation.archives import checked_office_zip
    with checked_office_zip(path) as archive:
        root = ElementTree.fromstring(archive.read('word/document.xml'))
    body = root.find(W + 'body')
    paragraphs = [p for p in root.iter(W + 'p')]
    texts = [''.join(t.text or '' for t in p.iter(W + 't')) for p in paragraphs]
    headings = 0
    for p in paragraphs:
        style = p.find(f'{W}pPr/{W}pStyle')
        if style is not None and re.match(r'(?i)(heading|overskrift|title|titel)', style.get(W + 'val', '')):
            headings += 1
    text = '\n'.join(texts)
    figures = sum(1 for e in root.iter() if e.tag.endswith('}blip')) + sum(1 for e in root.iter() if e.tag.endswith('}imagedata'))
    return dict(words=len(re.findall(r'\w+', text)), paragraphs=sum(1 for t in texts if t.strip()), headings=headings,
                figures=figures, tables=len(list(body.iter(W + 'tbl'))) if body is not None else 0,
                placeholders=[m[0][:80] for m in _PLACEHOLDER.finditer(text)][:5])


def _sheet_names(archive):
    try:
        book = ElementTree.fromstring(archive.read('xl/workbook.xml'))
    except KeyError:
        return []
    return [sheet.get('name', '') for sheet in book.iter(S + 'sheet')]


def excel_facts(path):
    """Sheets, filled cells, formulas and cells whose saved value is an Excel error."""
    from lectio_core.foundation.archives import checked_office_zip
    with checked_office_zip(path) as archive:
        names = _sheet_names(archive)
        shared = []
        if 'xl/sharedStrings.xml' in archive.namelist():
            strings = ElementTree.fromstring(archive.read('xl/sharedStrings.xml'))
            shared = [''.join(t.text or '' for t in item.iter(S + 't')) for item in strings.iter(S + 'si')]
        # The sheets in the workbook's own order with their names (workbook.xml and its relationships): sheet1.xml is
        # not the first tab once tabs were moved, and an error was reported under the wrong sheet's name.
        try:
            from lectio_core.app.sheet_grid import _sheet_paths
            located = [(label, sheet) for label, _hidden, sheet in _sheet_paths(archive) if sheet in archive.namelist()]
        except (KeyError, ElementTree.ParseError):
            located = []
        if not located:
            files = sorted((n for n in archive.namelist() if re.match(r'xl/worksheets/sheet\d+\.xml$', n)),
                           key=lambda n: int(re.search(r'(\d+)\.xml$', n)[1]))
            located = [(names[index] if index < len(names) else f'Ark {index + 1}', name) for index, name in enumerate(files)]
        filled = formulas = 0
        errors = []
        for label, name in located:
            for cell in ElementTree.fromstring(archive.read(name)).iter(S + 'c'):
                value = cell.find(S + 'v')
                inline = cell.find(f'{S}is')
                raw = value.text if value is not None and value.text is not None else ''
                if cell.get('t') == 's' and raw.isdigit() and int(raw) < len(shared):
                    raw = shared[int(raw)]
                elif inline is not None:
                    raw = ''.join(t.text or '' for t in inline.iter(S + 't'))
                if cell.find(S + 'f') is not None:
                    formulas += 1
                if raw.strip():
                    filled += 1
                if cell.get('t') == 'e' or raw in EXCEL_ERRORS:
                    errors.append(f'{label}!{cell.get("r", "")} {raw}'.strip())
    # A workbook without sheet names in workbook.xml is named by the sheets that were read ("Ark 1" …).
    return dict(sheets=names or [label for label, _ in located], filled=filled, formulas=formulas, errors=errors[:8],
                error_count=len(errors))


def overall(checks):
    states = {c['state'] for c in checks}
    return 'fail' if 'fail' in states else 'warn' if 'warn' in states else 'ok'


def file_report(path, format, *, task_title='', problems=(), missing=(), sources=()):
    """The check report for one saved answer file."""
    checks = []
    name = Path(path).name if path else ''
    if not path or not Path(path).is_file():
        checks.append(check('fail', 'Filen findes ikke', 'Den gemte fil er flyttet eller slettet. Lav svaret igen.'))
        return dict(title=task_title, format=format, name=name, path=path or '', state='fail', checks=checks)
    try:
        facts = word_facts(path) if format == 'Word' else excel_facts(path)
    except ValueError as exc:
        # The Office check's own Danish reason (too large, unsafe XML, encrypted); one file never stops the whole list.
        checks.append(check('fail', 'Filen kan ikke åbnes', str(exc) + ' Lav svaret igen.'))
        return dict(title=task_title, format=format, name=name, path=str(path), state='fail', checks=checks)
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError, OSError):
        checks.append(check('fail', 'Filen kan ikke åbnes', f'{format}-filen er beskadiget. Lav svaret igen.'))
        return dict(title=task_title, format=format, name=name, path=str(path), state='fail', checks=checks)
    checks.append(check('ok', 'Filen kan åbnes', f'Gemt som {name}.'))
    if format == 'Word':
        content = [_plural(facts['words'], 'ord', 'ord'), _plural(facts['paragraphs'], 'afsnit', 'afsnit')]
        if facts['headings']:
            content.append(_plural(facts['headings'], 'overskrift', 'overskrifter'))
        checks.append(check('ok' if facts['words'] >= 20 else 'fail', 'Indhold', ', '.join(content) + '.'
                            if facts['words'] >= 20 else 'Dokumentet er næsten tomt (' + ', '.join(content) + ').'))
        extras = [_plural(facts['figures'], 'billede', 'billeder'), _plural(facts['tables'], 'tabel', 'tabeller')]
        checks.append(check('ok', 'Billeder og tabeller', ', '.join(extras) + '.'))
        if facts['placeholders']:
            checks.append(check('fail', 'Pladsholdere', 'Står stadig i dokumentet: ' + '; '.join(facts['placeholders']) + '.'))
        else:
            checks.append(check('ok', 'Pladsholdere', 'Ingen pladsholdere som »[indsæt …]« i dokumentet.'))
    else:
        checks.append(check('ok', 'Ark', ', '.join(facts['sheets']) + '.'))
        checks.append(check('ok' if facts['filled'] else 'fail', 'Indhold',
                            f"{_plural(facts['filled'], 'udfyldt celle', 'udfyldte celler')}, {_plural(facts['formulas'], 'formel', 'formler')}."
                            if facts['filled'] else 'Regnearket er tomt.'))
        if facts['errors']:
            more = facts['error_count'] - len(facts['errors'])
            checks.append(check('fail', 'Fejl i celler', ', '.join(facts['errors']) + (f' og {more} flere' if more > 0 else '') + '.'))
        else:
            checks.append(check('ok', 'Fejl i celler', 'Ingen celler viser Excel-fejl som #REF! eller #DIV/0!.'))
    if format == 'Word':
        if problems:
            checks.append(check('fail', 'Spørgsmål besvaret', ' '.join(problems)))
        else:
            checks.append(check('ok', 'Spørgsmål besvaret', 'Alle nummererede spørgsmål i opgaven har et svar.'))
    if missing:
        checks.append(check('warn', 'Manglende materiale', ' '.join(str(m) for m in missing)))
    titles = list(dict.fromkeys(str(s.get('title') or '').strip() for s in sources if str(s.get('title') or '').strip()))
    if titles:
        shown = ', '.join(titles[:5]) + (f' og {len(titles) - 5} flere' if len(titles) > 5 else '')
        checks.append(check('ok', 'Kilder brugt', f'{_plural(len(titles), "kilde", "kilder")}: {shown}.'))
    else:
        checks.append(check('warn', 'Kilder brugt', 'Svaret har ingen registrerede kilder.'))
    return dict(title=task_title, format=format, name=name, path=str(path), state=overall(checks), checks=checks)
