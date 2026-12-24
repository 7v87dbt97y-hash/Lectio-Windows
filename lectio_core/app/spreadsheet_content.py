"""Read-only whole-sheet previews, rendered from the downloaded workbook."""
import hashlib
import json
import subprocess
import tempfile
import threading
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET

from lectio_core.foundation.archives import checked_office_zip
from lectio_core.materials.presentations import png_size
from lectio_core.foundation.storage import atomic_json

VERSION = b'whole-sheet-preview-v1'
LOCKS = tuple(threading.Lock() for _ in range(16))
PDF_EXPORT = 'pdf:calc_pdf_Export:' + json.dumps({
    'SinglePageSheets': {'type': 'boolean', 'value': 'true'},
    'UseLosslessCompression': {'type': 'boolean', 'value': 'true'},
    'ReduceImageResolution': {'type': 'boolean', 'value': 'false'},
}, separators=(',', ':'))


def workbook_sheets(data):
    with checked_office_zip(BytesIO(data)) as archive:
        root = ET.fromstring(archive.read('xl/workbook.xml'))
        ns = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
        sheets = [dict(name=s.get('name', ''), hidden=s.get('state', 'visible') != 'visible')
                  for s in root.findall(ns+'sheets/'+ns+'sheet')]
    if not 1 <= len(sheets) <= 80:
        raise ValueError('Regnearket skal indeholde mellem 1 og 80 ark.')
    return sheets


def valid_cache(result, folder):
    try:
        sheets = result['sheets']
        if not isinstance(sheets, list) or not 1 <= len(sheets) <= 80:return False
        for sheet in sheets:
            path = Path(sheet['image_path'])
            if path.resolve() != (folder/'pages'/f"slide-{sheet['page']}.png").resolve():return False
            if png_size(path) != (sheet['width'], sheet['height']):return False
        return True
    except (OSError, ValueError, KeyError, TypeError):return False


def render_spreadsheet(filename, cache_root, converter, renderer):
    path = Path(filename)
    extension = path.suffix.lower()
    if extension not in {'.xlsx', '.xls'} or not path.is_file():
        raise ValueError('Den originale Excel-fil findes ikke. Opdatér modulet og prøv igen.')
    if path.stat().st_size > 50_000_000:raise ValueError('Regnearket er større end 50 MB.')
    data = path.read_bytes()
    key = hashlib.sha256(VERSION + extension.encode() + data).hexdigest()
    folder = Path(cache_root)/key
    with LOCKS[int(key[:4], 16) % len(LOCKS)]:
        saved = folder/'sheets.json'
        try:
            result = json.loads(saved.read_text())
            if valid_cache(result, folder):return result
        except (OSError, ValueError):pass
        if not converter or not Path(renderer).is_file():
            raise ValueError('Den lokale Excel-viser kræver LibreOffice (gratis fra libreoffice.org). Brug Åbn for at se originalfilen.')
        folder.mkdir(parents=True, exist_ok=True)
        source = folder/('original'+extension)
        source.write_bytes(data)
        try:
            with tempfile.TemporaryDirectory(prefix='lectio-sheet-') as profile:
                command = [str(converter), '-env:UserInstallation='+Path(profile).as_uri(), '--headless']
                from lectio_core.foundation import office_sandbox
                if extension == '.xls':
                    office_sandbox.run(command+['--convert-to', 'xlsx', '--outdir', str(folder), str(source)],
                                       check=True, capture_output=True, timeout=90)
                    source = folder/'original.xlsx'
                sheets = workbook_sheets(source.read_bytes())
                office_sandbox.run(command+['--convert-to', PDF_EXPORT, '--outdir', str(folder), str(source)],
                                   check=True, capture_output=True, timeout=90)
            pdf = folder/'original.pdf'
            # Whole-sheet PDF export deliberately ignores print areas and page
            # breaks, so a wide worksheet is never split across separate pages.
            from pypdf import PdfReader
            pages = PdfReader(pdf).pages
            if len(pages) != len(sheets):
                raise ValueError('Ikke alle ark kunne vises samlet. Brug Åbn for at se originalfilen.')
            rendered = subprocess.run([str(renderer), str(pdf), str(folder/'pages')],
                                      check=True, capture_output=True, text=True, timeout=180)
            images = json.loads(rendered.stdout)['slides']
            if len(images) != len(sheets):raise ValueError('Visningen mangler et ark.')
            visible = []
            for sheet, page, image in zip(sheets, pages, images):
                if sheet['hidden']:continue
                visible.append(dict(image, name=sheet['name'],
                                    display_width=round(float(page.mediabox.width)*96/72)))
            result = dict(sheets=visible)
            if not valid_cache(result, folder):raise ValueError('Regnearket kunne ikke vises i fuld kvalitet.')
            atomic_json(saved, result, backup=False, durable=False)
            return result
        except (subprocess.SubprocessError, OSError) as exc:
            raise ValueError('Regnearket kunne ikke vises. Prøv igen eller brug Åbn.') from exc
