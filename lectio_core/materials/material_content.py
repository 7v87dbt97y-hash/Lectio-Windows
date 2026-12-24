"""Readable Word excerpts using the source's headings and inline emphasis."""
from functools import lru_cache
from html import escape
from io import BytesIO
from pathlib import Path
import re
from urllib.parse import urlparse
from xml.etree import ElementTree as ET

from lectio_core.foundation.archives import checked_office_zip

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'


def word_content_html(data):
    with checked_office_zip(BytesIO(data)) as archive:
        body = ET.fromstring(archive.read('word/document.xml')).find(W+'body')
        styles = {}
        if 'word/styles.xml' in archive.namelist():
            styles = {s.get(W+'styleId'): s for s in ET.fromstring(archive.read('word/styles.xml')).findall(W+'style')}
        links = {}
        if 'word/_rels/document.xml.rels' in archive.namelist():
            for rel in ET.fromstring(archive.read('word/_rels/document.xml.rels')):
                target = rel.get('Target', '')
                parsed = urlparse(target)
                if parsed.scheme == 'https' and parsed.hostname and not parsed.username and not parsed.password:
                    links[rel.get('Id')] = target
        numbering, abstracts = {}, {}
        if 'word/numbering.xml' in archive.namelist():
            nums = ET.fromstring(archive.read('word/numbering.xml'))
            abstracts = {n.get(W+'abstractNumId'): n for n in nums.findall(W+'abstractNum')}
            numbering = {n.get(W+'numId'): n for n in nums.findall(W+'num')}

    def value(node, path, default=None):
        found = node.find(path) if node is not None else None
        return found.get(W+'val', default) if found is not None else default

    def chain(style_id):
        found, seen = [], set()
        while style_id in styles and style_id not in seen:
            seen.add(style_id)
            style = styles[style_id]
            found.insert(0, style)
            style_id = value(style, W+'basedOn')
        return found

    def properties(paragraph):
        own = paragraph.find(W+'pPr')
        inherited = chain(value(own, W+'pStyle'))
        return inherited, [s.find(W+'pPr') for s in inherited]+[own]

    def setting(nodes, name, default=False):
        result = default
        for node in nodes:
            found = node.find(W+name) if node is not None else None
            if found is not None:
                result = str(found.get(W+'val', '1')).lower() not in {'0', 'false', 'off'}
        return result

    def runs(paragraph, inherited):
        base = [s.find(W+'rPr') for s in inherited]
        result = []
        def walk(node, href=''):
            if node.tag == W+'hyperlink':
                href = links.get(node.get(R+'id'), '')
            if node.tag == W+'r':
                own = node.find(W+'rPr')
                props = base+[s.find(W+'rPr') for s in chain(value(own, W+'rStyle'))]+[own]
                if setting(props, 'vanish'):
                    return
                text = ''.join((n.text or '') if n.tag == W+'t' else '\n' if n.tag in {W+'br', W+'cr'} else '\t' if n.tag == W+'tab' else '‑' if n.tag == W+'noBreakHyphen' else '' for n in node.iter())
                if text:
                    result.append(dict(text=text, bold=setting(props, 'b'), italic=setting(props, 'i'), href=href))
                return
            if node.tag not in {W+'del', W+'pPr'}:
                for child in node:
                    walk(child, href)
        walk(paragraph)
        return result

    def inline(parts):
        result = []
        for part in parts:
            text = escape(part['text']).replace('\n', '<br>')
            if part['bold']: text = '<strong>'+text+'</strong>'
            if part['italic']: text = '<em>'+text+'</em>'
            if part['href']: text = '<a href="'+escape(part['href'], quote=True)+'" target="_blank" rel="noopener noreferrer">'+text+'</a>'
            result.append(text)
        return ''.join(result)

    counters = {}
    def paragraph(node):
        inherited, props = properties(node)
        parts = runs(node, inherited)
        # Empty runs and line breaks at the edges (a bold break before a large initial) add no content.
        while parts and not parts[0]['text'].strip(): parts.pop(0)
        while parts and not parts[-1]['text'].strip(): parts.pop()
        if parts: parts[0] = dict(parts[0], text=parts[0]['text'].lstrip('\n'))
        text = ''.join(p['text'] for p in parts).strip()
        if not text: return ''
        # A line of only dashes or underscores ("------") is the author's divider, not a heading.
        if re.fullmatch(r'[-_=*–—~·.\s]{3,}', text) and len(re.sub(r'\s', '', text)) >= 3: return '<hr class="module-document-rule">'
        html = inline(parts)
        num_id, depth = None, '0'
        for prop in props:
            num_id = value(prop, W+'numPr/'+W+'numId', num_id)
            depth = value(prop, W+'numPr/'+W+'ilvl', depth)
        if not str(depth).isdigit(): depth = '0'
        outline = None
        for prop in props:
            outline = value(prop, W+'outlineLvl', outline)
        style_name = next((value(s, W+'name', '') for s in reversed(inherited)), '')
        match = re.match(r'(?:heading|overskrift)\s*([1-6])$', style_name, re.I)
        if outline is not None and str(outline).isdigit() and int(outline) < 6:
            level = min(6, int(outline)+2)
        elif match:
            level = min(6, int(match[1])+1)
        elif style_name.casefold() in {'title', 'titel'}:
            level = 2
        elif len(text) <= 140 and all(p['bold'] for p in parts if p['text'].strip()) and re.search(r'\w\w', text):
            level = 3
        else:
            level = None
        if level and (not num_id or num_id == '0'):
            return f'<h{level} class="module-document-heading">{html}</h{level}>'
        if num_id and num_id != '0':
            num = numbering.get(num_id)
            abstract = abstracts.get(value(num, W+'abstractNumId'))
            lvl = next((n for n in abstract.findall(W+'lvl') if n.get(W+'ilvl') == depth), None) if abstract is not None else None
            fmt = value(lvl, W+'numFmt', 'decimal')
            try: start = int(value(lvl, W+'start', '1'))
            except (ValueError, TypeError): start = 1
            override = next((n for n in num.findall(W+'lvlOverride') if n.get(W+'ilvl') == depth), None) if num is not None else None
            try: start = int(value(override, W+'startOverride', str(start)))
            except (ValueError, TypeError): pass
            key = (num_id, depth); number = counters.get(key, start-1)+1; counters[key] = number
            for key in list(counters):
                if key[0] == num_id and int(key[1]) > int(depth): del counters[key]
            tag = 'ul' if fmt == 'bullet' else 'ol'
            list_type = {'lowerLetter':'a', 'upperLetter':'A', 'lowerRoman':'i', 'upperRoman':'I'}.get(fmt)
            attrs = (f' start="{number}"'+(f' type="{list_type}"' if list_type else '')) if tag == 'ol' else ''
            return f'<{tag} class="module-document-list module-document-depth-{min(5, max(0, int(depth)))}"{attrs}><li>{html}</li></{tag}>'

        # A bold name/term followed by an explanation becomes its own readable entry.
        split = next((i for i, p in enumerate(parts) if p['text'].strip() and not p['bold']), len(parts))
        lead = ''.join(p['text'] for p in parts[:split]).strip()
        # A bold first letter ("H" + "ermed …") is a decorated initial: the term must end at a word boundary.
        joined = ''.join(p['text'] for p in parts[:split]), ''.join(p['text'] for p in parts[split:])
        within_word = bool(joined[0] and joined[1] and joined[0][-1].isalnum() and joined[1][0].isalnum())
        if within_word and len(lead) <= 2:return '<p>'+inline([dict(p, bold=False) for p in parts[:split]]+parts[split:])+'</p>'
        if lead and len(lead) <= 100 and len(lead.split()) <= 12 and split < len(parts) and not within_word:
            return '<section class="module-document-entry"><h5>'+inline(parts[:split])+'</h5><p>'+inline(parts[split:])+'</p></section>'
        return '<p>'+html+'</p>'

    def blocks(parent):
        result = []
        for child in parent:
            if child.tag == W+'p': result.append(paragraph(child))
            elif child.tag == W+'tbl':
                rows = []
                for row in child.findall(W+'tr'):
                    cells = []
                    for cell in row.findall(W+'tc'):
                        span = value(cell, W+'tcPr/'+W+'gridSpan', '1')
                        colspan = f' colspan="{int(span)}"' if str(span).isdigit() and 1 < int(span) <= 50 else ''
                        cells.append('<td'+colspan+'>'+blocks(cell)+'</td>')
                    rows.append('<tr>'+''.join(cells)+'</tr>')
                result.append('<div class="module-document-table"><table><tbody>'+''.join(rows)+'</tbody></table></div>')
            elif child.tag in {W+'sdt', W+'sdtContent', W+'ins'}:
                result.append(blocks(child))
        return ''.join(result)

    return '<div class="module-excerpt-document">'+blocks(body)+'</div>' if body is not None else ''


@lru_cache(maxsize=48)
def _cached_word_content(filename, modified, size):
    return word_content_html(Path(filename).read_bytes())


def local_word_content(filename):
    path = Path(filename)
    if path.suffix.lower() != '.docx' or not path.is_file(): return ''
    stamp = path.stat()
    if stamp.st_size > 50_000_000: raise ValueError('Dokumentet er større end 50 MB.')
    return _cached_word_content(str(path.resolve()), stamp.st_mtime_ns, stamp.st_size)
