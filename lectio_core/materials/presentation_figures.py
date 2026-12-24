"""Verified vector renditions of exact low-resolution source images, for display only.

Match the complete original image bytes. Never infer a replacement from a module,
filename, task number or an approximate visual match. Original downloads/AI inputs
are untouched; all occurrences in any presentation use the same verified asset.
"""
import hashlib
import json
import posixpath
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from lectio_core.foundation.archives import checked_office_zip


def _package_xml(root):
    # LibreOffice's OPC loader requires the package namespace to be the default.
    # Avoid ElementTree's global prefix registry, which other worker threads use.
    namespace = root.tag.split('}', 1)[0][1:]
    prefix = '{' + namespace + '}'
    for node in root.iter():
        if node.tag.startswith(prefix):node.tag = node.tag[len(prefix):]
    root.set('xmlns', namespace)
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)


def display_figures(data, root=None):
    if root is None:return data, b'', []
    root = Path(root).resolve()
    if not (root / 'index.json').is_file():return data, b'', []
    index = json.loads((root / 'index.json').read_text(encoding='utf-8'))
    replacements = {}; assets = {}; titles = []; signature = hashlib.sha256()
    with checked_office_zip(BytesIO(data)) as archive:
        for name in archive.namelist():
            if not name.startswith('ppt/media/'):continue
            digest = hashlib.sha256(archive.read(name)).hexdigest()
            entry = index.get(digest)
            if not entry:continue
            path = (root / entry['file']).resolve()
            if not path.is_relative_to(root) or path.suffix != '.svg':raise ValueError('Ugyldig figur i slideviseren.')
            svg = path.read_bytes()
            if ET.fromstring(svg).tag != '{http://www.w3.org/2000/svg}svg':raise ValueError('Slidefigurens SVG er ugyldig.')
            target = 'ppt/media/lectio-vector-' + digest + '.svg'
            replacements[name] = target; assets[target] = svg; titles.append(entry['title'])
            signature.update(digest.encode() + svg)
        if not replacements:return data, b'', []
        output = BytesIO()
        with ZipFile(output, 'w') as display:
            for info in archive.infolist():
                raw = archive.read(info.filename)
                if info.filename.endswith('.rels'):
                    relations = ET.fromstring(raw); changed = False
                    part_dir = posixpath.dirname(posixpath.dirname(info.filename))
                    for relation in relations:
                        target = relation.get('Target', '')
                        full = target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join(part_dir, target))
                        if relation.get('TargetMode') != 'External' and full in replacements:
                            relation.set('Target', posixpath.relpath(replacements[full], part_dir or '.')); changed = True
                    if changed:raw = _package_xml(relations)
                elif info.filename == '[Content_Types].xml':
                    types = ET.fromstring(raw)
                    if not any(node.get('Extension') == 'svg' for node in types):
                        ET.SubElement(types, '{http://schemas.openxmlformats.org/package/2006/content-types}Default',
                                      Extension='svg', ContentType='image/svg+xml')
                        raw = _package_xml(types)
                display.writestr(info, raw)
            for name, svg in assets.items():display.writestr(name, svg)
    return output.getvalue(), signature.digest(), sorted(set(titles))
