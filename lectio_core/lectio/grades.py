"""Read Lectio's own grade report and keep a normalized, private local cache.

No averages or grades are inferred here. Empty cells, grade types, periods and
notes retain the source's wording. Hidden form fields never enter the cache.
"""
from __future__ import annotations

import copy
import hashlib
import asyncio
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from lectio_core.foundation.storage import StateRecoveryError, atomic_json, load_json
from lectio_core.foundation.public_errors import first_error_line


def text(node):
    return ' '.join(node.get_text(' ', strip=True).replace('\xad', '').split()) if node else ''


def direct_rows(table):
    return [row for row in table.find_all('tr') if row.find_parent('table') is table] if table else []


def desktop_cells(row):
    return [cell for cell in row.find_all(['td', 'th'], recursive=False)
            if not set(cell.get('class', [])).intersection({'OnlyMobile', 'nodisplay'})]


def _table_section(table, ident, title, scope):
    rows = direct_rows(table)
    headers = next((desktop_cells(row) for row in rows if any(cell.name == 'th' for cell in desktop_cells(row))), [])
    columns = [{'key': str(i), 'label': text(cell),
                'grade': bool(re.search(r'karakter|standpunkt', text(cell), re.I)) and not re.search(r'type|note', text(cell), re.I)}
               for i, cell in enumerate(headers)]
    result = {'id': ident, 'title': title, 'scope': scope, 'columns': columns, 'rows': [], 'empty_message': ''}
    for row in rows:
        cells = desktop_cells(row)
        if not cells or any(cell.name == 'th' for cell in cells):
            continue
        if len(cells) == 1 and (int(cells[0].get('colspan', '1')) > 1 or not columns):
            result['empty_message'] = text(cells[0])
            continue
        if not columns or len(cells) != len(columns):
            raise ValueError('Lectios karaktertabel har ændret opbygning. Åbn originalen i Lectio.')
        values = [text(cell) for cell in cells]
        if not any(values):
            continue
        hints = ['\n'.join(dict.fromkeys(node['title'].strip() for node in cell.select('[title]')))
                 for cell in cells]
        subject_index = next((i for i, column in enumerate(columns) if column['label'].lower() in {'fag', 'xprs fag'}), 0)
        subject = values[subject_index]
        result['rows'].append({'id': hashlib.sha256((ident + '\x1f' + '\x1f'.join(values)).encode()).hexdigest()[:20],
                               'subject': subject, 'values': values, 'hints': hints})
    return result


def _final_sections(soup):
    sections = []
    for area in soup.select('[id$=printareaDiplomaLines]'):
        table = area.find('table')
        rows = direct_rows(table)
        if not rows:
            continue
        first = [text(cell) for cell in desktop_cells(rows[0])]
        if first != ['Fag', 'Årskarakter', 'Eksamenskarakter']:
            raise ValueError('Lectios bevisoversigt har ændret opbygning. Åbn originalen i Lectio.')
        columns = [{'key': '0', 'label': 'Fag', 'grade': False}]
        if len(rows) < 2:
            raise ValueError('Lectios bevisoversigt kunne ikke læses fuldt ud.')
        sublabels = [text(cell) for cell in desktop_cells(rows[1])]
        for i, label in enumerate(sublabels):
            parent = first[1 + (i // 3)] if i < 6 else ''
            columns.append({'key': str(i + 1), 'label': parent + ' · ' + label, 'grade': label == 'Karakter'})
        section = {'id': 'final' if not sections else 'final-' + str(len(sections)), 'title': 'Linjer på bevis',
                   'scope': 'all', 'columns': columns, 'rows': [], 'empty_message': ''}
        for row in rows[2:]:
            cells = desktop_cells(row)
            if not cells or any(cell.name == 'th' for cell in cells):
                continue
            if len(cells) != len(columns):
                raise ValueError('Lectios bevisoversigt kunne ikke læses fuldt ud.')
            values = [text(cell) for cell in cells]
            section['rows'].append({'id': hashlib.sha256(('final\x1f' + '\x1f'.join(values)).encode()).hexdigest()[:20],
                                    'subject': values[0], 'values': values, 'hints': [''] * len(values)})
        sections.append(section)
    return sections


def term_selector(soup):
    return soup.select_one('select[name$="$ChooseTerm$term"],select[id$="ChooseTerm_term"]')


def parse_grades(html, source_url, updated=None):
    soup = BeautifulSoup(html, 'html.parser') if isinstance(html, str) else html
    selector = term_selector(soup)
    grade_table = soup.select_one('table[id$="_KarakterGV"]')
    protocol = soup.select_one('table[id$="_ProtokolLinierGrid"]')
    if not selector or not (grade_table or protocol):
        raise ValueError('Lectios karakteroversigt kunne ikke genkendes. Åbn originalen i Lectio.')
    options = selector.select('option')
    selected = selector.select_one('option[selected]') or (options[0] if options else None)
    terms = [{'value': option.get('value', ''), 'label': text(option)} for option in options]
    sections = []
    for suffix, ident, title in [('_KarakterGV', 'standpoints', 'Karakterer'),
                                ('_KarakterNoterGrid', 'notes', 'Karakternoter'),
                                ('_remarks_grid', 'remarks', 'Bemærkninger')]:
        table = soup.select_one('table[id$="' + suffix + '"]')
        if table:
            sections.append(_table_section(table, ident, title, 'term'))
    sections.extend(_final_sections(soup))
    if protocol:
        sections.append(_table_section(protocol, 'protocol', 'Karakterprotokol', 'all'))
    return {'status': 'ready', 'source_url': source_url, 'updated': updated or datetime.now().isoformat(timespec='seconds'),
            'term': selected.get('value', '') if selected else '', 'term_label': text(selected), 'terms': terms,
            'sections': sections, 'cached': False, 'error': ''}


def valid_store(value):
    if not isinstance(value, dict) or not isinstance(value.get('reports'), dict):
        return False
    for key, report in value['reports'].items():
        if not isinstance(key, str) or not isinstance(report, dict) or report.get('term') != key:
            return False
        if not isinstance(report.get('sections'), list) or not isinstance(report.get('terms'), list):
            return False
        for section in report['sections']:
            if not isinstance(section, dict) or not isinstance(section.get('columns'), list) or not isinstance(section.get('rows'), list):
                return False
            if any(not isinstance(row, dict) or not isinstance(row.get('values'), list) for row in section['rows']):
                return False
    return True


class GradeStore:
    def __init__(self, directory):
        self.path = Path(directory) / 'lectio-grades.json'
        self.error = ''
        try:
            self.data = load_json(self.path, {'reports': {}, 'default_term': '', 'source_url': ''}, validator=valid_store)
        except StateRecoveryError as exc:
            self.data = {'reports': {}, 'default_term': '', 'source_url': ''}
            self.error = str(exc)

    def get(self, term=''):
        known = [option.get('value', '') for report in self.data['reports'].values() for option in report.get('terms', [])
                 if re.fullmatch(r'\d{4}', option.get('value', ''))]
        key = term or max(known, default=self.data.get('default_term', ''))
        report = self.data['reports'].get(key)
        return copy.deepcopy(report) if report else None

    def put(self, report, default_term):
        data = copy.deepcopy(self.data)
        data.update(default_term=default_term, source_url=report['source_url'])
        data['reports'][report['term']] = copy.deepcopy(report)
        atomic_json(self.path, data, validator=valid_store)
        self.data = data
        self.error = ''


class LectioGrades:
    def __init__(self, services, directory, base):
        self.services = services
        self.base = base
        self.store = GradeStore(directory)
        self.source_url = self.store.data.get('source_url', '')

    def safe_source(self, href):
        url = urljoin(self.base, href)
        parsed, school = urlparse(url), urlparse(self.base)
        return url if parsed.scheme == 'https' and parsed.hostname == school.hostname and parsed.path == school.path + 'grades/grade_report.aspx' else ''

    async def discover(self):
        soup = await self.services.fetch(self.base + 'forside.aspx', headers={'Cache-Control': 'no-cache', 'Pragma': 'no-cache'})
        for anchor in soup.select('a[href]'):
            source = self.safe_source(anchor['href'])
            if source:
                self.source_url = source
                return source
        raise ValueError('Lectio viser ikke et link til din karakteroversigt. Åbn Lectio og kontrollér adgangen.')

    async def load(self, body):
        term = str(body.get('term') or '')
        refresh = body.get('refresh', False)
        if term and not re.fullmatch(r'\d{4}', term):
            raise ValueError('Ugyldigt skoleår.')
        if not isinstance(refresh, bool):
            raise ValueError('Ugyldig opdatering.')
        saved = self.store.get(term)
        if saved and not refresh:
            return dict(saved, cached=True)
        try:
            async with self.services.browser.lock:
                await self.services.browser.ready()
                url = await self.discover()
                soup = await self.services.fetch(url, headers={'Cache-Control': 'no-cache', 'Pragma': 'no-cache'})
                selector = term_selector(soup)
                if not selector:
                    raise ValueError('Lectios skoleårsvalg kunne ikke læses. Åbn originalen i Lectio.')
                choices = {option.get('value', '') for option in selector.select('option')}
                selected = selector.select_one('option[selected]') or selector.select_one('option')
                source_term = selected.get('value', '') if selected else ''
                # First opening starts with the newest actual source year, even
                # when Lectio remembers an earlier session's year selection.
                default_term = max((value for value in choices if re.fullmatch(r'\d{4}', value)), default=source_term)
                if term and term not in choices:
                    raise ValueError('Skoleåret findes ikke i din Lectio-oversigt.')
                requested_term = term or default_term
                # Lectio remembers ChooseTerm for the whole session. A year other than the session's own (the newest,
                # or one chosen in Hovedmenu) is chosen only for this read: the other pages and the background reading
                # wait meanwhile (as for the study plan's years), and the session is set back to its own year after.
                other_year = requested_term != source_term
                features = getattr(self.services, 'features', None)
                pause = getattr(features, 'year_free', None) if other_year else None
                if pause is not None:
                    pause.clear()
                    for _ in range(200):
                        if not getattr(features, 'reading', 0):break
                        await asyncio.sleep(.1)
                try:
                    if other_year:
                        await self.services.post(soup, url, selector['name'], updates={selector['name']: requested_term})
                        # A fresh GET also rebinds notes, which may retain old viewstate on the postback.
                        soup = await self.services.fetch(url, headers={'Cache-Control': 'no-cache', 'Pragma': 'no-cache'})
                    report = parse_grades(soup, url)
                    if report['term'] != requested_term:
                        raise ValueError('Lectio bekræftede ikke det valgte skoleår. Prøv igen.')
                finally:
                    try:
                        if other_year:
                            back = await self.services.fetch(url, headers={'Cache-Control': 'no-cache', 'Pragma': 'no-cache'})
                            choice = term_selector(back)
                            if choice:await self.services.post(back, url, choice['name'], updates={choice['name']: source_term})
                    except Exception as exc:
                        print('Lectio blev stående på et andet skoleår efter Karakterer:', first_error_line(exc), flush=True)
                    finally:
                        if pause is not None:pause.set()
                self.store.put(report, default_term)
                return report
        except Exception as exc:
            # Only the exact requested school year may be used as a fallback.
            message = first_error_line(exc,'Karaktererne kunne ikke hentes fra Lectio.')
            if saved:
                return dict(saved, cached=True, error=message)
            return {'status': 'error', 'term': term, 'term_label': '', 'terms': [], 'sections': [], 'updated': '',
                    'source_url': self.safe_source(self.source_url), 'cached': False, 'error': message}
