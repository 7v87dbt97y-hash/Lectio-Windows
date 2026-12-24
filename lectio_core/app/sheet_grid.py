"""A workbook's sheets as cell grids for the in-app spreadsheet view.

Read straight from the .xlsx (cached values, styles, column widths, merges), so the
view looks like the sheet in Excel: column letters, row numbers and gridlines.
Values are shown as Excel shows them, with Danish number formatting.
"""
import base64
import colorsys
import datetime
import posixpath
import re
from decimal import ROUND_HALF_UP, Context, Decimal
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from lectio_core.foundation.archives import checked_office_zip

S = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
MAX_ROWS, MAX_COLUMNS = 400, 52
# Built-in number formats Excel does not write into styles.xml.
BUILTIN = {1: '0', 2: '0.00', 3: '#,##0', 4: '#,##0.00', 9: '0%', 10: '0.00%', 11: '0.00E+00',
           14: 'dd-mm-yyyy', 15: 'd-mmm-yy', 16: 'd-mmm', 17: 'mmm-yy', 20: 'h:mm', 21: 'h:mm:ss', 22: 'dd-mm-yyyy h:mm',
           37: '#,##0;-#,##0', 38: '#,##0;-#,##0', 39: '#,##0.00;-#,##0.00', 40: '#,##0.00;-#,##0.00', 49: '@'}
MONTHS = ('januar', 'februar', 'marts', 'april', 'maj', 'juni', 'juli', 'august', 'september', 'oktober', 'november', 'december')


def column_index(reference):
    letters = re.match(r'[A-Z]+', reference)
    # A cell reference starts with its column letters (A1, AB12); anything else is a damaged sheet.
    if not letters:raise ValueError('Regnearket har en ugyldig cellehenvisning.')
    value = 0
    for letter in letters[0]:value = value*26 + ord(letter)-64
    return value-1


def column_letter(index):
    letters = ''
    index += 1
    while index:index, rest = divmod(index-1, 26);letters = chr(65+rest)+letters
    return letters


def _danish(number, decimals, thousands):
    text = f'{abs(number):,.{decimals}f}' if thousands else f'{abs(number):.{decimals}f}'
    text = text.replace(',', '\x00').replace('.', ',').replace('\x00', '.')
    return ('-' if number < 0 and float(text.replace('.', '').replace(',', '.') or 0) else '')+text


def format_number(value, code):
    """Excel's displayed text for a number under its format code (common formats)."""
    # A Danish Excel writes the minus of its own amounts as "\-" (#,##0.00\ "kr.";\-#,##0.00\ "kr."): it is shown, like "-".
    code = re.sub(r'\\([-()])', r'\1', code or 'General').split(';')
    section = code[1] if value < 0 and len(code) > 1 and code[1].strip() else code[0]
    if value < 0 and len(code) > 1 and code[1].strip():value = -value if '-' in section or '(' in section else value
    plain = re.sub(r'"[^"]*"|\\.|\[[^\]]*\]|_.|\*.', '', section)
    if re.search(r'[dmyhs]', plain, re.I) and not re.search(r'[0#]', plain):
        try:
            moment = datetime.datetime(1899, 12, 30)+datetime.timedelta(days=value)
        except (OverflowError, ValueError):return str(value)
        if re.search(r'[dy]', plain, re.I):return moment.strftime('%d-%m-%Y')+(moment.strftime(' %H:%M') if 'h' in plain.lower() else '')
        if 'mmm' in plain.lower():return MONTHS[moment.month-1][:None if 'mmmm' in plain.lower() else 3]
        return moment.strftime('%H:%M')
    if plain.strip() in ('', 'General', '@'):
        if float(value).is_integer() and abs(value) < 1e15:return _danish(value, 0, False)
        text = f'{value:.10g}'
        return text.replace('.', ',') if 'e' not in text else text
    percent = '%' in plain
    match = re.search(r'[0#,]+(?:\.([0#]+))?', plain)
    decimals = len(match[1]) if match and match[1] else 0
    if re.search(r'E[+-]', plain):return f'{value:.{decimals}E}'.replace('.', ',')
    thousands = bool(match and ',' in match[0].split('.')[0])
    # Excel rounds the written number, and a half up: 12,5% is 13%. Python's round gives 12, and 1,00 for 1,005.
    value = (Decimal(repr(float(value)))*(100 if percent else 1)).quantize(Decimal(1).scaleb(-decimals), ROUND_HALF_UP, Context(400))
    text = _danish(value, decimals, thousands)
    prefix = re.match(r'^[^0#,.%]*', plain)[0].strip()
    suffix = re.sub(r'^.*[0#]', '', plain).replace('%', '').strip()
    literal = ''.join(re.findall(r'"([^"]*)"', section))
    return (prefix+text+('%' if percent else '')+(suffix if suffix == ')' else ' '+suffix if suffix else '')+('' if not literal or literal in prefix+suffix else ' '+literal.strip())).strip()


A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
X = '{http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing}'
P = '{http://schemas.openxmlformats.org/package/2006/relationships}'
# The order Excel numbers the theme's colours in (theme="0" is the light background), not the order in theme1.xml.
THEME_ORDER = ('lt1', 'dk1', 'lt2', 'dk2', 'accent1', 'accent2', 'accent3', 'accent4', 'accent5', 'accent6', 'hlink', 'folHlink')
OFFICE_THEME = dict(zip(THEME_ORDER, ('FFFFFF', '000000', 'E7E6E6', '44546A', '4472C4', 'ED7D31', 'A5A5A5', 'FFC000', '5B9BD5', '70AD47', '0563C1', '954F72')))
SCHEME_NAMES = dict(bg1='lt1', tx1='dk1', bg2='lt2', tx2='dk2')
INDEXED = ('000000 FFFFFF FF0000 00FF00 0000FF FFFF00 FF00FF 00FFFF 000000 FFFFFF FF0000 00FF00 0000FF FFFF00 FF00FF 00FFFF '
           '800000 008000 000080 808000 800080 008080 C0C0C0 808080 9999FF 993366 FFFFCC CCFFFF 660066 FF8080 0066CC CCCCFF '
           '000080 FF00FF FFFF00 00FFFF 800080 800000 008080 0000FF 00CCFF CCFFFF CCFFCC FFFF99 99CCFF FF99CC CC99FF FFCC99 '
           '3366FF 33CCCC 99CC00 FFCC00 FF9900 FF6600 666699 969696 003366 339966 003300 333300 993300 993366 333399 333333').split()
BORDER_STYLES = frozenset({'hair', 'thin', 'dotted', 'dashed', 'dashDot', 'dashDotDot', 'medium', 'mediumDashed', 'mediumDashDot',
                           'mediumDashDotDot', 'slantDashDot', 'thick', 'double'})
SERIF_FONTS = re.compile(r'(?i)times|cambria|georgia|garamond|palatino|book antiqua|century|constantia|serif')
MAX_BOXES, MAX_BOX_TEXT, MAX_PICTURE_BYTES = 40, 20_000, 3_000_000
PICTURE_TYPES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif'}


def _number(value, default=0.0):
    try:return float(value)
    except (TypeError, ValueError):return default


def _tinted(colour, tint):
    """Excel's lighter (tint > 0) or darker (tint < 0) shade of a colour: only its lightness moves."""
    if not tint:return colour
    hue, light, saturation = colorsys.rgb_to_hls(*(int(colour[i:i+2], 16)/255 for i in (0, 2, 4)))
    light = light*(1+tint) if tint < 0 else light*(1-tint)+tint
    return ''.join(f'{round(max(0, min(1, part))*255):02X}' for part in colorsys.hls_to_rgb(hue, max(0, min(1, light)), saturation))


def _theme(archive):
    """The workbook's theme colours by name (lt1, dk1, accent1 …); Office's own when the file has no theme."""
    colours = dict(OFFICE_THEME)
    try:root = ET.fromstring(archive.read('xl/theme/theme1.xml'))
    except (KeyError, ET.ParseError):return colours
    scheme = root.find(A+'themeElements/'+A+'clrScheme')
    for node in scheme if scheme is not None else ():
        value = next((child.get('lastClr') or child.get('val') for child in node if child.tag in (A+'sysClr', A+'srgbClr')), '')
        if re.fullmatch(r'[0-9A-Fa-f]{6}', value or ''):colours[node.tag.replace(A, '')] = value.upper()
    return colours


def _color(node, theme=None):
    """A cell colour as #RRGGBB: written out, from the theme (with its tint) or from Excel's old palette. '' is automatic."""
    if node is None:return ''
    rgb, colour = node.get('rgb', ''), ''
    # The value goes into the page's style: only hex digits (a workbook could put a quote there).
    if re.fullmatch(r'[0-9A-Fa-f]{8}', rgb):colour = rgb[2:].upper()
    elif re.fullmatch(r'[0-9A-Fa-f]{6}', rgb):colour = rgb.upper()
    elif node.get('theme') is not None:
        index = int(_number(node.get('theme'), -1))
        if 0 <= index < len(THEME_ORDER):colour = (theme or OFFICE_THEME)[THEME_ORDER[index]]
    elif node.get('indexed') is not None:
        index = int(_number(node.get('indexed'), -1))
        if 0 <= index < len(INDEXED):colour = INDEXED[index]
    if not colour:return ''
    return '#'+_tinted(colour, max(-1, min(1, _number(node.get('tint')))))


def _font_name(name):
    # The name goes into the page's style as a font family: letters, digits, spaces and hyphens only.
    name = re.sub(r'[^0-9A-Za-zÀ-ÿ \-]', '', str(name or '')).strip()[:60]
    return name


def _font(node, theme=None):
    """One <font> or a text run's <rPr> as the keys a cell carries: b, i, u, strike, color, f (name), s (points)."""
    if node is None:return {}
    on = lambda tag:node.find(S+tag) is not None and node.find(S+tag).get('val', '1') not in ('0', 'false', 'none')
    font = {key: True for key, tag in (('b', 'b'), ('i', 'i'), ('u', 'u'), ('strike', 'strike')) if on(tag)}
    colour = _color(node.find(S+'color'), theme)
    if colour and colour != '#000000':font['color'] = colour
    name = node.find(S+'name') if node.find(S+'name') is not None else node.find(S+'rFont')
    if name is not None and _font_name(name.get('val')):font['f'] = _font_name(name.get('val'))
    size = _number(node.find(S+'sz').get('val')) if node.find(S+'sz') is not None else 0
    if 1 <= size <= 409:font['s'] = round(size, 1)
    return font


def _border(node, theme=None):
    """A <border> as {l, r, t, b}: 'thin', 'medium #C00000' …; a side without a line is left out."""
    sides = {}
    for key, tags in (('l', ('left', 'start')), ('r', ('right', 'end')), ('t', ('top',)), ('b', ('bottom',))):
        side = next((node.find(S+tag) for tag in tags if node.find(S+tag) is not None), None)
        if side is None or side.get('style') not in BORDER_STYLES:continue
        colour = _color(side.find(S+'color'), theme)
        sides[key] = side.get('style')+(' '+colour if colour and colour != '#000000' else '')
    return sides


class _Styles:
    def __init__(self, archive, theme=None):
        self.formats, self.styles, self.font = {}, [], {}
        try:root = ET.fromstring(archive.read('xl/styles.xml'))
        except KeyError:return
        for node in root.findall(S+'numFmts/'+S+'numFmt'):self.formats[int(node.get('numFmtId', -1))] = node.get('formatCode', '')
        fonts = [_font(f, theme) for f in root.findall(S+'fonts/'+S+'font')]
        # The workbook's first font is the one empty cells and the row heights are made for.
        self.font = {key: fonts[0][key] for key in ('f', 's') if fonts and key in fonts[0]}
        fills = []
        for fill in root.findall(S+'fills/'+S+'fill'):
            pattern = fill.find(S+'patternFill')
            fills.append(_color(pattern.find(S+'fgColor'), theme) if pattern is not None and pattern.get('patternType') == 'solid' else '')
        borders = [_border(border, theme) for border in root.findall(S+'borders/'+S+'border')]
        for xf in root.findall(S+'cellXfs/'+S+'xf'):
            # An index from the file is used only inside its list: a negative one would take the last font or fill.
            pick = lambda items, key, empty:items[int(xf.get(key, 0))] if 0 <= int(xf.get(key, 0)) < len(items) else empty
            align = xf.find(S+'alignment')
            number = int(xf.get('numFmtId', 0))
            style = dict(pick(fonts, 'fontId', {}), fill=pick(fills, 'fillId', ''), bd=pick(borders, 'borderId', {}),
                         code=self.formats.get(number, BUILTIN.get(number, 'General')),
                         align=(align.get('horizontal', '') if align is not None else ''),
                         valign=(align.get('vertical', '') if align is not None else ''),
                         indent=int(_number(align.get('indent'))) if align is not None else 0,
                         wrap=align is not None and align.get('wrapText') in ('1', 'true'))
            self.styles.append(style)

    def get(self, index):
        return self.styles[index] if 0 <= index < len(self.styles) else {}

    def look(self, style):
        """The keys an empty or filled cell carries for its looks, beyond its text."""
        entry = {}
        for key in ('b', 'i', 'u', 'strike', 'wrap'):
            if style.get(key):entry[key] = True
        for key in ('color', 'fill'):
            if style.get(key):entry[key] = style[key]
        for key in ('f', 's'):
            if style.get(key) and style[key] != self.font.get(key):entry[key] = style[key]
        if style.get('bd'):entry['bd'] = style['bd']
        if style.get('valign') in ('top', 'center'):entry['va'] = style['valign']
        if 0 < style.get('indent', 0) <= 60:entry['in'] = style['indent']
        return entry


def _rich(node, theme, default):
    """A string item's text and, when parts of it are styled on their own, its runs."""
    if node is None:return '', None
    runs, styled = [], False
    for child in node:
        if child.tag == S+'t':runs.append(dict(t=child.text or ''))
        elif child.tag == S+'r':
            font = _font(child.find(S+'rPr'), theme)
            for key in ('f', 's'):
                if font.get(key) == default.get(key):font.pop(key, None)
            styled = styled or bool(font)
            runs.append(dict(font, t=''.join(t.text or '' for t in child.findall(S+'t'))))
    return ''.join(run['t'] for run in runs), ([run for run in runs if run['t']] if styled else None)


def _scheme_colour(node, theme):
    """A DrawingML fill's colour (srgbClr, schemeClr, sysClr) as #RRGGBB, with its lumMod/lumOff."""
    if node is None:return ''
    colour, child = '', None
    for child in node:
        if child.tag == A+'srgbClr':colour = child.get('val', '')
        elif child.tag == A+'sysClr':colour = child.get('lastClr', '')
        elif child.tag == A+'schemeClr':colour = theme.get(SCHEME_NAMES.get(child.get('val'), child.get('val')), '')
        if colour:break
    if not re.fullmatch(r'[0-9A-Fa-f]{6}', colour or ''):return ''
    colour = colour.upper()
    modulate, offset = child.find(A+'lumMod'), child.find(A+'lumOff')
    if modulate is not None or offset is not None:
        hue, light, saturation = colorsys.rgb_to_hls(*(int(colour[i:i+2], 16)/255 for i in (0, 2, 4)))
        light = light*(_number(modulate.get('val'), 100000)/100000 if modulate is not None else 1)+(_number(offset.get('val'))/100000 if offset is not None else 0)
        colour = ''.join(f'{round(max(0, min(1, part))*255):02X}' for part in colorsys.hls_to_rgb(hue, max(0, min(1, light)), saturation))
    return '#'+colour


def _relations(archive, part):
    """The parts another part points at, by relationship id (paths inside the archive)."""
    folder, name = posixpath.split(part)
    try:root = ET.fromstring(archive.read(posixpath.join(folder, '_rels', name+'.rels')))
    except (KeyError, ET.ParseError):return {}
    result = {}
    for relation in root:
        target = relation.get('Target') or ''
        if relation.get('TargetMode') == 'External' or not target:continue
        result[relation.get('Id')] = target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join(folder, target))
    return result


def _pixels(node, tag):
    return round(_number(node.findtext(X+tag) if node is not None else 0)/9525)


M = '{http://schemas.openxmlformats.org/officeDocument/2006/math}'
A14_MATH = '{http://schemas.microsoft.com/office/drawing/2010/main}m'
MC = '{http://schemas.openxmlformats.org/markup-compatibility/2006}'
MAX_MATH_PARTS = 400


def _math(node, budget, depth=0):
    """A formula as Office saves it (OMML), as a small tree the page draws: ['r', text, upright], ['f', over, under],
    ['sup', base, raised], ['sub', base, lowered], ['subsup', base, lowered, raised], ['rad', degree, inside],
    ['d', opening, closing, [parts]], ['nary', sign, lower, upper, inside], ['over', inside, mark], ['under', inside, mark],
    ['rows', [[cell]]]. Everything else is read through to what it holds. budget: [parts left]."""
    def inside(name):
        found = node.find(M+name)
        return _math(found, budget, depth+1) if found is not None else []
    def setting(holder, name, default):
        found = node.find(M+holder+'/'+M+name)
        return default if found is None else (found.get(M+'val') or '')[:4]
    parts = []
    if depth > 12:return parts
    for child in node:
        if budget[0] <= 0:break
        name = child.tag[len(M):] if child.tag.startswith(M) else ''
        if not name:
            # A formula a newer Office wrote for older ones: the first choice is the formula itself.
            if child.tag == MC+'AlternateContent' and child.find(MC+'Choice') is not None:parts += _math(child.find(MC+'Choice'), budget, depth+1)
            continue
        if name.endswith('Pr') or name == 'ctrlPr':continue
        budget[0] -= 1
        node_before, node = node, child
        if name == 'r':
            text = ''.join(piece.text or '' for piece in child.findall(M+'t'))[:400]
            style = child.find(M+'rPr/'+M+'sty')
            upright = child.find(M+'rPr/'+M+'nor') is not None or (style is not None and style.get(M+'val') in ('p', 'b'))
            if text:parts.append(['r', text, upright])
        elif name == 'f':parts.append(['f', inside('num'), inside('den')])
        elif name == 'sSup':parts.append(['sup', inside('e'), inside('sup')])
        elif name == 'sSub':parts.append(['sub', inside('e'), inside('sub')])
        elif name == 'sSubSup':parts.append(['subsup', inside('e'), inside('sub'), inside('sup')])
        elif name == 'sPre':parts.append(['subsup', [], inside('sub'), inside('sup')]);parts += inside('e')
        elif name == 'rad':
            hidden = child.find(M+'radPr/'+M+'degHide')
            parts.append(['rad', [] if hidden is not None and hidden.get(M+'val') not in ('0', 'false', 'off') else inside('deg'), inside('e')])
        elif name == 'd':
            parts.append(['d', setting('dPr', 'begChr', '('), setting('dPr', 'endChr', ')'), [_math(entry, budget, depth+1) for entry in child.findall(M+'e')][:20]])
        elif name == 'nary':parts.append(['nary', setting('naryPr', 'chr', '\u222b'), inside('sub'), inside('sup'), inside('e')])
        elif name == 'func':parts += inside('fName');parts += inside('e')
        elif name == 'bar':
            place = child.find(M+'barPr/'+M+'pos')
            parts.append(['under' if place is not None and place.get(M+'val') == 'bot' else 'over', inside('e'), '\u00af'])
        elif name == 'acc':parts.append(['over', inside('e'), setting('accPr', 'chr', '\u0302')])
        elif name == 'groupChr':
            place = child.find(M+'groupChrPr/'+M+'pos')
            parts.append(['over' if place is not None and place.get(M+'val') == 'top' else 'under', inside('e'), setting('groupChrPr', 'chr', '\u23df')])
        elif name == 'limLow':parts.append(['under', inside('e'), inside('lim')])
        elif name == 'limUpp':parts.append(['over', inside('e'), inside('lim')])
        elif name == 'm':parts.append(['rows', [[_math(cell, budget, depth+1) for cell in row.findall(M+'e')][:20] for row in child.findall(M+'mr')][:40]])
        elif name == 'eqArr':parts.append(['rows', [[_math(row, budget, depth+1)] for row in child.findall(M+'e')][:40]])
        else:parts += _math(child, budget, depth+1)
        node = node_before
    return parts


def _run_look(look, theme):
    """A run's own size, weight, colour and font in a text box."""
    run = {}
    if look is None:return run
    size = _number(look.get('sz'))
    if 100 <= size <= 40000:run['s'] = round(size/100, 1)
    for key, name in (('b', 'b'), ('i', 'i')):
        if look.get(name) in ('1', 'true'):run[key] = True
    if look.get('u') not in (None, 'none'):run['u'] = True
    colour = _scheme_colour(look.find(A+'solidFill'), theme)
    if colour:run['color'] = colour
    face = look.find(A+'latin')
    if face is not None and _font_name(face.get('typeface')) and not (face.get('typeface') or '').startswith('+'):run['f'] = _font_name(face.get('typeface'))
    return run


def _box_text(shape, theme):
    """A text box's paragraphs: alignment, spacing and runs with their own font, size and colour."""
    paragraphs, length, math_budget = [], 0, [MAX_MATH_PARTS*10]
    for paragraph in shape.findall(X+'txBody/'+A+'p'):
        properties = paragraph.find(A+'pPr')
        entry, runs = {}, []
        if properties is not None:
            if properties.get('algn') in ('ctr', 'r', 'just'):entry['a'] = {'ctr': 'center', 'r': 'right', 'just': 'justify'}[properties.get('algn')]
            for key, tag in (('after', 'spcAft'), ('before', 'spcBef')):
                points = properties.find(A+tag+'/'+A+'spcPts')
                if points is not None and 0 < _number(points.get('val')) <= 20000:entry[key] = round(_number(points.get('val'))/100, 1)
            spacing = properties.find(A+'lnSpc/'+A+'spcPct')
            if spacing is not None and 50000 <= _number(spacing.get('val')) <= 400000:entry['lh'] = round(_number(spacing.get('val'))/100000, 2)
        children = []
        for child in paragraph:
            # Excel wraps a formula for older versions: the first choice holds the formula itself.
            choice = child.find(MC+'Choice') if child.tag == MC+'AlternateContent' else None
            children += list(choice) if choice is not None else [child]
        for child in children:
            if child.tag == A+'br':runs.append(dict(t='\n'));continue
            if child.tag == A14_MATH:
                # A formula: its tree, with the size and colour of its first piece of text. The font is the page's own
                # formula font, as Excel uses its own.
                tree = _math(child, math_budget)
                first = next((piece for piece in child.iter(A+'rPr')), None)
                look = _run_look(first, theme)
                if tree:runs.append(dict({key: look[key] for key in ('s', 'color') if key in look}, m=tree))
                continue
            if child.tag not in (A+'r', A+'fld', A+'endParaRPr'):continue
            run = _run_look(child if child.tag == A+'endParaRPr' else child.find(A+'rPr'), theme)
            if child.tag == A+'endParaRPr':
                # An empty paragraph is as tall as the font its end mark carries.
                if not runs and run.get('s'):entry['s'] = run['s']
                continue
            run['t'] = (child.findtext(A+'t') or '')[:MAX_BOX_TEXT-length]
            length += len(run['t'])
            if run['t']:runs.append(run)
        paragraphs.append(dict(entry, runs=runs))
    return paragraphs


def _boxes(archive, sheet_path, root, theme):
    """What floats over the cells: text boxes and pictures at their anchors; a chart is named, not drawn."""
    drawing = root.find(S+'drawing')
    if drawing is None:return []
    part = _relations(archive, sheet_path).get(drawing.get(R+'id'))
    if not part:return []
    drawing_root, pictures, boxes, budget = ET.fromstring(archive.read(part)), _relations(archive, part), [], MAX_PICTURE_BYTES*3
    for anchor in drawing_root:
        if len(boxes) >= MAX_BOXES:break
        start, end, size = anchor.find(X+'from'), anchor.find(X+'to'), anchor.find(X+'ext')
        if anchor.tag == X+'absoluteAnchor':
            position = anchor.find(X+'pos')
            box = dict(c=0, r=0, x=round(_number(position.get('x') if position is not None else 0)/9525), y=round(_number(position.get('y') if position is not None else 0)/9525))
        elif start is not None:
            box = dict(c=max(0, int(_number(start.findtext(X+'col')))), r=max(0, int(_number(start.findtext(X+'row')))), x=_pixels(start, 'colOff'), y=_pixels(start, 'rowOff'))
        else:continue
        if anchor.tag == X+'twoCellAnchor' and end is not None:
            box.update(c2=max(0, int(_number(end.findtext(X+'col')))), r2=max(0, int(_number(end.findtext(X+'row')))), x2=_pixels(end, 'colOff'), y2=_pixels(end, 'rowOff'))
        elif size is not None:box.update(w=round(_number(size.get('cx'))/9525), h=round(_number(size.get('cy'))/9525))
        else:continue
        shape, picture, frame = anchor.find(X+'sp'), anchor.find(X+'pic'), anchor.find(X+'graphicFrame')
        if shape is not None:
            properties, body = shape.find(X+'spPr'), shape.find(X+'txBody/'+A+'bodyPr')
            if properties is not None:
                fill = _scheme_colour(properties.find(A+'solidFill'), theme)
                if fill:box['fill'] = fill
                line = properties.find(A+'ln')
                if line is not None and line.find(A+'noFill') is None:
                    colour = _scheme_colour(line.find(A+'solidFill'), theme)
                    if colour:box.update(line=colour, lw=max(1, min(8, round(_number(line.get('w'), 9525)/9525))))
            paragraphs = _box_text(shape, theme)
            if not any(paragraph['runs'] for paragraph in paragraphs) and not box.get('fill') and not box.get('line'):continue
            box.update(kind='text', paras=paragraphs)
            if body is not None:
                box['pad'] = [round(_number(body.get(key), default)/9525) for key, default in (('lIns', 91440), ('tIns', 45720), ('rIns', 91440), ('bIns', 45720))]
                if body.get('anchor') in ('ctr', 'b'):box['va'] = 'center' if body.get('anchor') == 'ctr' else 'bottom'
                # A box that fits itself to its text is as tall as the text, whatever height the file was saved with.
                if body.find(A+'spAutoFit') is not None:box['auto'] = True
        elif picture is not None:
            blip = picture.find(X+'blipFill/'+A+'blip')
            name = pictures.get(blip.get(R+'embed')) if blip is not None else None
            kind = PICTURE_TYPES.get(posixpath.splitext(name or '')[1].lower())
            if not kind:continue
            try:size_in_file = archive.getinfo(name).file_size
            except KeyError:continue
            if size_in_file > min(MAX_PICTURE_BYTES, budget):continue
            budget -= size_in_file
            box.update(kind='img', src='data:'+kind+';base64,'+base64.b64encode(archive.read(name)).decode())
        elif frame is not None:box.update(kind='chart')
        else:continue
        boxes.append(box)
    return boxes


def _sheet_paths(archive):
    workbook = ET.fromstring(archive.read('xl/workbook.xml'))
    relations = ET.fromstring(archive.read('xl/_rels/workbook.xml.rels'))
    targets = {r.get('Id'): r.get('Target') for r in relations}
    result = []
    for sheet in workbook.findall(S+'sheets/'+S+'sheet'):
        # A relationship without a Target names no part ("xl"), which callers find missing from the archive.
        target = targets.get(sheet.get(R+'id')) or ''
        path = target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join('xl', target))
        result.append((sheet.get('name', ''), sheet.get('state', 'visible') != 'visible', path))
    return result


def workbook_grid(filename):
    """Visible sheets as {name, columns, rows, merges, truncated}; raises ValueError when unreadable."""
    try:return _grid(filename)
    except (KeyError, ET.ParseError, BadZipFile):
        # A missing part (the sheet list's relationships, a sheet) or broken XML: said in Danish, like every other case.
        raise ValueError('Regnearket kunne ikke læses. Filen kan være beskadiget.') from None


def _grid(filename):
    path = Path(filename)
    if path.suffix.lower() != '.xlsx':raise ValueError('Kun .xlsx kan vises som gitter.')
    if path.stat().st_size > 50_000_000:raise ValueError('Regnearket er større end 50 MB.')
    with checked_office_zip(BytesIO(path.read_bytes())) as archive:
        theme = _theme(archive)
        styles = _Styles(archive, theme)
        try:shared_root = ET.fromstring(archive.read('xl/sharedStrings.xml'))
        except KeyError:shared_root = None
        shared = [_rich(item, theme, styles.font) for item in shared_root.findall(S+'si')] if shared_root is not None else []
        sheets = []
        for name, hidden, sheet_path in _sheet_paths(archive):
            if hidden:continue
            root = ET.fromstring(archive.read(sheet_path))
            layout, view = root.find(S+'sheetFormatPr'), root.find(S+'sheetViews/'+S+'sheetView')
            # Excel saves a column's width in characters of the standard font with its padding: 7 pixels each.
            default_width = round(_number(layout.get('defaultColWidth'))*7) if layout is not None and _number(layout.get('defaultColWidth')) > 0 else 64
            default_height = round(_number(layout.get('defaultRowHeight'))*4/3) if layout is not None and 1 <= _number(layout.get('defaultRowHeight')) <= 409 else 20
            widths, column_looks = {}, {}
            for column in root.findall(S+'cols/'+S+'col'):
                look = styles.look(styles.get(int(_number(column.get('style')))))
                look = {key: look[key] for key in ('fill', 'bd') if key in look}
                for index in range(max(0, int(_number(column.get('min'), 1))-1), min(int(_number(column.get('max'), 1)), MAX_COLUMNS)):
                    widths[index] = 0 if column.get('hidden') in ('1', 'true') else round(_number(column.get('width'), default_width/7)*7)
                    if look:column_looks[index] = look
            rows, last_column, truncated = [], -1, False
            for row in root.findall(S+'sheetData/'+S+'row'):
                number = int(row.get('r', len(rows)+1))
                if number > MAX_ROWS:truncated = True;break
                cells = []
                for cell in row.findall(S+'c'):
                    reference = cell.get('r', '')
                    if not reference:continue
                    index = column_index(reference)
                    if index >= MAX_COLUMNS:truncated = True;continue
                    style = styles.get(int(cell.get('s', 0)))
                    kind, raw = cell.get('t', 'n'), cell.find(S+'v')
                    text, numeric, runs = '', False, None
                    if kind == 's' and raw is not None:
                        # An empty <v/> is an empty cell, and -1 is no string (it would read the last one).
                        position = int(raw.text) if (raw.text or '').strip() else -1
                        text, runs = shared[position] if 0 <= position < len(shared) else ('', None)
                    elif kind == 'inlineStr':text, runs = _rich(cell.find(S+'is'), theme, styles.font)
                    elif kind == 'b' and raw is not None:text = 'SAND' if raw.text == '1' else 'FALSK'
                    elif kind in ('str', 'e') and raw is not None:text = raw.text or ''
                    elif raw is not None and raw.text not in (None, ''):
                        try:text, numeric = format_number(float(raw.text), style.get('code')), True
                        except ValueError:text = raw.text
                    entry = dict(c=index, t=text, **styles.look(style))
                    if runs:entry['runs'] = runs
                    align = style.get('align') or ('right' if numeric else 'center' if kind in ('b', 'e') and text else '')
                    if align in ('right', 'center', 'centerContinuous', 'left'):entry['a'] = 'center' if align.startswith('center') else align
                    # A cell without text is still drawn when it is shaded or framed: an empty answer box is part of the sheet.
                    if text or entry.get('fill') or entry.get('bd'):cells.append(entry);last_column = max(last_column, index)
                height = _number(row.get('ht'))
                entry = dict(n=number, cells=cells)
                if 0 < height <= 409:entry['h'] = round(height*4/3)
                if row.get('hidden') in ('1', 'true'):entry['hidden'] = True
                rows.append(entry)
            while rows and not rows[-1]['cells']:rows.pop()  # Empty formatted rows at the end are not content.
            merges = []
            for merge in root.findall(S+'mergeCells/'+S+'mergeCell'):
                first, _, last = merge.get('ref', '').partition(':')
                if not last:continue
                start, end = re.match(r'([A-Z]+)(\d+)', first), re.match(r'([A-Z]+)(\d+)', last)
                if start and end:merges.append(dict(c=column_index(start[1]), r=int(start[2]), cols=column_index(end[1])-column_index(start[1])+1, rows=int(end[2])-int(start[2])+1))
            try:boxes = _boxes(archive, sheet_path, root, theme)
            except (KeyError, ET.ParseError, ValueError):boxes = []  # A drawing that cannot be read leaves the cells readable.
            count = max(last_column+2, 6)
            for box in boxes:
                # The columns reach past whatever floats over them, so a text box beside the table is inside the sheet.
                reach, room = box.get('c2', box['c']), box.get('w', 0)+box['x'] if 'c2' not in box else 0
                while room > 0 and reach < MAX_COLUMNS:room -= widths.get(reach, default_width);reach += 1
                count = max(count, reach+2)
            count = min(MAX_COLUMNS, count)
            sheet = dict(name=name, columns=[dict(letter=column_letter(i), width=widths.get(i, default_width), **({'d': column_looks[i]} if i in column_looks else {})) for i in range(count)],
                         rows=rows, merges=merges, truncated=truncated)
            if styles.font:sheet['font'] = styles.font
            if default_height != 20:sheet['rowHeight'] = default_height
            if default_width != 64:sheet['colWidth'] = default_width
            if view is not None and view.get('showGridLines') in ('0', 'false'):sheet['grid'] = False
            if boxes:sheet['boxes'] = boxes
            sheets.append(sheet)
    if not sheets:raise ValueError('Regnearket indeholder ingen synlige ark.')
    return sheets
