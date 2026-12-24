"""Lossless, high-resolution slides for display, independent of AI/OCR rendering."""
from __future__ import annotations

import hashlib
import json
import struct
import subprocess
import tempfile
import threading
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree

from lectio_core.foundation.archives import checked_office_zip
from lectio_core.foundation.storage import atomic_json
from lectio_core.materials.presentation_figures import display_figures

SLIDE_PIXELS = 5120
RENDER_VERSION = b'slide-display-lossless-5120-v3'
TEXT_LAYER_VERSION = 1
PDF_EXPORT = 'pdf:impress_pdf_Export:' + json.dumps({
    'UseLosslessCompression': {'type': 'boolean', 'value': 'true'},
    'ReduceImageResolution': {'type': 'boolean', 'value': 'false'},
    'ExportHiddenSlides': {'type': 'boolean', 'value': 'true'},
}, separators=(',', ':'))
_LOCKS = tuple(threading.Lock() for _ in range(32))


def png_size(path):
    """Reject incomplete derived files before publishing a cached slide."""
    with Path(path).open('rb') as source:
        header = source.read(24)
        source.seek(-12, 2)
        end = source.read()
    if (len(header) != 24 or header[:16] != b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'
            or end != b'\x00\x00\x00\x00IEND\xaeB`\x82'):
        raise ValueError('Slidens billede er ufuldstændigt.')
    return struct.unpack('>II', header[16:24])


def _valid_slides(result, folder, expected_pages):
    if not isinstance(result, dict):return False
    count, slides = result.get('page_count'), result.get('slides')
    if type(count) is not int or not 1 <= count <= 80 or not isinstance(slides, list) or len(slides) != count:return False
    if expected_pages is not None and count != expected_pages:return False
    try:
        for page, slide in enumerate(slides, 1):
            path = folder / 'slides' / f'slide-{page}.png'
            if slide['page'] != page or Path(slide['image_path']).resolve() != path.resolve():return False
            size = png_size(path)
            if size != (slide['width'], slide['height']) or min(size) < 1 or max(size) != SLIDE_PIXELS:return False
        return True
    except (OSError, ValueError, KeyError, TypeError):
        return False


def _valid_text_layers(result):
    for slide in result.get('slides',[]):
        layer=slide.get('text_layer')
        if not isinstance(layer,dict) or layer.get('source') not in {'pdf','ocr'} or not isinstance(layer.get('lines'),list):return False
        for line in layer['lines']:
            if not isinstance(line,dict) or not isinstance(line.get('words'),list):return False
            for word in line['words']:
                if not isinstance(word,dict) or not isinstance(word.get('text'),str) or len(word['text'])>5000:return False
                box=word.get('box')
                if not isinstance(box,list) or len(box)!=4 or any(type(n) not in (float,int) or not 0<=n<=1 for n in box):return False
                if box[2]<=0 or box[3]<=0 or box[0]+box[2]>1.001 or box[1]+box[3]>1.001:return False
    return True


def render_presentation(data, extension, cache_root, converter, renderer, figure_root=None):
    extension = extension.lower()
    if extension not in ('.pptx', '.ppt'):raise ValueError('Bilaget er ikke en PowerPoint-præsentation.')
    if len(data) > 50_000_000:raise ValueError('Præsentationen er større end 50 MB.')
    expected_pages = None
    if extension == '.pptx':
        with checked_office_zip(BytesIO(data)) as archive:
            root = ElementTree.fromstring(archive.read('ppt/presentation.xml'))
            ns = {'p': 'http://schemas.openxmlformats.org/presentationml/2006/main'}
            expected_pages = len(root.findall('p:sldIdLst/p:sldId', ns))
            if not 1 <= expected_pages <= 80:raise ValueError('Præsentationen skal indeholde mellem 1 og 80 slides.')
    display, figure_version, restored = display_figures(data, figure_root) if extension == '.pptx' else (data, b'', [])
    key = hashlib.sha256(data + RENDER_VERSION + extension.encode() + figure_version).hexdigest()
    folder = Path(cache_root) / key
    with _LOCKS[int(key[:4], 16) % len(_LOCKS)]:
        saved = folder / 'slides.json'
        try:
            result = json.loads(saved.read_text(encoding='utf-8'))
            if _valid_slides(result, folder, expected_pages):
                if result.get('text_layer_version')==TEXT_LAYER_VERSION and _valid_text_layers(result):return result
                # Existing 5K pixels stay untouched. Add selectable text using
                # their already-converted PDF instead of exporting Office again.
                pdf=next((p for p in (folder/'visning.pdf',folder/'original.pdf') if p.is_file()),None)
                if pdf is not None and Path(renderer).is_file():
                    output=subprocess.run([str(renderer),str(pdf),str(folder/'slides'),'--text-only'],check=True,capture_output=True,text=True,timeout=180)
                    upgraded=json.loads(output.stdout)
                    if _valid_slides(upgraded,folder,expected_pages) and _valid_text_layers(upgraded):
                        result.update(slides=upgraded['slides'],text_layer_version=TEXT_LAYER_VERSION)
                        atomic_json(saved,result,backup=False,durable=False);return result
        except (OSError, ValueError, subprocess.SubprocessError):pass  # Derived cache; rebuild from the original file.
        if not converter:raise ValueError('Slidevisning kræver LibreOffice (gratis fra libreoffice.org).')
        if not Path(renderer).is_file():raise ValueError('Den lokale slideviser mangler i appens assets-mappe.')
        folder.mkdir(parents=True, exist_ok=True)
        original = folder / ('original' + extension); original.write_bytes(data)
        source = folder / ('visning' + extension) if restored else original
        if restored:source.write_bytes(display)
        pdf = source.with_suffix('.pdf')
        try:
            # Dedicated export: no JPEG compression, no image downsampling and no OCR.
            with tempfile.TemporaryDirectory(prefix='lectio-slides-') as profile:
                from lectio_core.foundation import office_sandbox
                office_sandbox.run([str(converter), '-env:UserInstallation=' + Path(profile).as_uri(),
                                    '--headless', '--convert-to', PDF_EXPORT, '--outdir', str(folder), str(source)],
                                   check=True, capture_output=True, timeout=90)
            if not pdf.is_file():raise ValueError('Præsentationen kunne ikke konverteres til slides.')
            output = subprocess.run([str(renderer), str(pdf), str(folder / 'slides'), '--text'],
                                    check=True, capture_output=True, text=True, timeout=180)
        except subprocess.CalledProcessError as exc:
            raise ValueError('Præsentationen kunne ikke vises. Prøv igen eller åbn originalfilen.') from exc
        except subprocess.TimeoutExpired as exc:
            raise ValueError('Præsentationen tog for lang tid at vise. Prøv igen eller åbn originalfilen.') from exc
        result = json.loads(output.stdout)
        if not _valid_slides(result, folder, expected_pages) or not _valid_text_layers(result):
            raise ValueError('Ikke alle slides kunne gengives i fuld kvalitet. Prøv igen.')
        result['restored_figures'] = restored
        result['text_layer_version'] = TEXT_LAYER_VERSION
        atomic_json(saved, result, backup=False, durable=False)
        return result
