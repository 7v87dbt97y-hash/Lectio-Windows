"""A task that asks the student to draw ("Tegn eller skitser PLC-kurven …") is answered with a real figure.

The model never makes the picture. It describes the figure as a small JSON block in its answer:

    ```lectio-figur
    {"title": "PLC-kurve", "x_label": "Tid", "y_label": "Salg",
     "phases": ["Introduktion", "Vækst", "Modning", "Nedgang"],
     "curves": [{"name": "PLC", "shape": "lifecycle", "start": 0, "peak": 70, "end": 100, "height": 85}],
     "marks": [{"label": "Canon EOS R8", "curve": "PLC", "x": 35}]}
    ```

The app validates it, draws it locally (SVG, turned into PNG by macOS' own `sips`) and puts the picture
in the Word answer where the block stood, with the figure title as caption. A block that does not
validate or cannot be drawn is dropped: the answer keeps its text and never breaks.
"""
import html
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

FENCE = 'lectio-figur'
LIMITS = dict(curves=6, marks=14, phases=6, points=40, text=70)
SIZE = (1600, 1000)  # pixels of the PNG; Word scales it to the page width (about 16 cm, so ~250 dpi)
COLOURS = ('#1F4E79', '#C55A11', '#2E7D32', '#7B1FA2', '#B71C1C', '#00838F')
DASHES = ('', '18 10', '4 8', '22 8 4 8', '10 6', '2 5')
FONT = "Helvetica Neue, Helvetica, Arial, sans-serif"

# --- Recognizing a drawing task --------------------------------------------------------------------------------

# An instruction starts a line, a sentence or a list item, or follows "og"/"eller"/"derefter":
# "Tegn eller skitser TLC og PLC kurven" and "a) Indtegn punktet" are instructions; "et tegn på krise" is not.
_LEAD = r'(?:^|(?<=[.!?:;])\s*|(?<=\n)|\b(?:og|eller|derefter|dernæst|så|nu|først|and|then)\s+|(?:\d+|[a-zA-Z])[.)]\s*|-\s+)'
_IMPERATIVE = re.compile(_LEAD + r'(?:tegn|skitsér|skitser|skitsèr|indtegn|draw|sketch)\b(?!\s+(?:på|conclusions?|on|upon|attention|parallels?|inspiration)\b)', re.I | re.M)
# "Du skal tegne …", "Prøv at skitsere …", "You must draw …".
_INFINITIVE = re.compile(r'\b(?:skal|skulle|kan|må|bedes|at|should|must|to)\s+(?:\w+\s+){0,2}?(?:tegne|skitsere|indtegne|draw|sketch)\b(?!\s+(?:på|conclusions?|on|upon|attention|parallels?|inspiration)\b)', re.I)
# "Illustrér" draws only with a figure word near it: "Illustrér udviklingen i en graf", not "illustrér med et eksempel".
_ILLUSTRATE = re.compile(_LEAD + r'(?:illustrér|illustrer|illustrate)\b[^.!?\n]{0,60}?\b(?:kurve\w*|graf\w*|diagram\w*|figur\w*|skitse\w*|tegning\w*|koordinatsystem\w*|akse\w*|curve\w*|graph\w*|chart\w*)', re.I | re.M)
_INFINITIVE_ILLUSTRATE = re.compile(r'\b(?:skal|bedes|should|must)\s+(?:\w+\s+){0,2}?(?:illustrere|illustrate)\b[^.!?\n]{0,60}?\b(?:kurve\w*|graf\w*|diagram\w*|figur\w*|curve\w*|graph\w*|chart\w*)', re.I)


# "Udarbejd et positioneringskort", "Lav en graf": making a figure is drawing it.
# Only figures the app can draw count: a map of two crossing axes, a coordinate system, a curve or a graph; "lav en
# kort tekst", "lav et postkort" and "lav et mindmap" are no drawing.
_MAKE = re.compile(_LEAD + r'(?:udarbejd|lav|opstil|konstruér|konstruer|make|create)\b[^.!?\n]{0,40}?\b(?:\w*(?:positionerings|perceptions)kort\w*|positioning\s+map|perceptual\s+map|koordinatsystem\w*|\w*kurve\w*|graf(?:er|en)?|graphs?)\b', re.I | re.M)


def is_drawing_task(text):
    """True when the task tells the student to draw, sketch or plot something.

    "Tegn eller skitser TLC og PLC kurven" → True; "Det er et tegn på krise", "satstegn", "Forklar figuren" → False.
    """
    text = str(text or '')
    return any(p.search(text) for p in (_IMPERATIVE, _INFINITIVE, _ILLUSTRATE, _INFINITIVE_ILLUSTRATE, _MAKE))


def drawing_tasks(sources):
    """The tasks (opgave/case sources) whose text asks for a drawing."""
    return [s for s in sources or () if s.get('source_kind') in ('opgave', 'case') and not s.get('error')
            and is_drawing_task(str(s.get('text') or '') or str(s.get('title') or ''))]


def drawing_instructions(sources):
    """The rule for the model when a task asks for a drawing; '' when none does."""
    tasks = drawing_tasks(sources)
    if not tasks:
        return ''
    names = '; '.join('"' + str(t.get('title') or 'Opgave')[:80] + '"' for t in tasks)
    return ('\n\nTEGNEOPGAVER: Opgaven ' + names + ' beder eleven tegne eller skitsere. Besvar den med en figur: '
            'skriv lige under det spørgsmål, der beder om tegningen (under opgavens overskrift kun når opgaven har ét spørgsmål), en kodeblok med sproget ' + FENCE + ', som indeholder én JSON-figurbeskrivelse, '
            'og skriv derefter en kort forklaring af figuren. Appen tegner figuren og sætter den ind i Word; tegn den aldrig selv som tekst, ASCII eller billede. '
            'Format (alle tal er en skitse på en skala 0-100 på begge akser): '
            '{"title": "kort figurtitel", "x_label": "Tid", "y_label": "Salg", '
            '"phases": ["Introduktion", "Vækst", "Modning", "Nedgang"] (valgfri inddeling af x-aksen i lige store faser; eller [{"name": "Vækst", "end": 45}, …] med fasernes slutpunkter), '
            '"curves": [{"name": "kurvens navn", "shape": "lifecycle", "start": 0, "peak": 60, "end": 100, "height": 80}] '
            '(shape "lifecycle" er en livscykluskurve: langsom start, vækst, top ved peak og nedgang til end; ellers {"name": …, "points": [[x, y], …]} med 2-40 punkter), '
            '"marks": [{"label": "navn", "curve": "kurvens navn", "x": 55}] (et mærket punkt på kurven ved x; uden curve angives også "y")}. '
            'Et positioneringskort eller en anden figur med to akser i kryds (som i bogen: akserne krydser i midten, og hver akse har et navn i begge ender) '
            'beskrives uden curves: {"title": "Positioneringskort", "x_ends": ["Lav pris", "Høj pris"], "y_ends": ["Lav kvalitet", "Høj kvalitet"], '
            '"marks": [{"label": "Mærke A", "x": 80, "y": 85}]}; hvert mærke er et navngivet punkt med x og y (50, 50 er krydset). '
            'Højst 6 kurver, 14 mærker og 6 faser; korte navne. Placér hvert nævnt produkt eller hver teknologi som et mærke det faglige rigtige sted i forløbet, '
            'og begrund placeringerne i forklaringen. Flere figurer er tilladt (én kodeblok pr. figur).')


# --- Validating a figure description ---------------------------------------------------------------------------

def _text(value, limit=LIMITS['text']):
    value = ' '.join(str(value if value is not None else '').split())
    return value[:limit]


def _number(value):
    """A finite number on the 0-100 scale, or None. "55" counts; True and NaN do not."""
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) and -1e-9 <= number <= 100 + 1e-9 else None


def _lifecycle(curve):
    start, peak, end, height = (_number(curve.get(k)) for k in ('start', 'peak', 'end', 'height'))
    start = 0.0 if start is None else start
    end = 100.0 if end is None else end
    height = 80.0 if height is None else height
    if peak is None:
        peak = start + (end - start) * 0.6
    if not (start < peak < end) or height <= 0:
        return None
    return dict(shape='lifecycle', start=start, peak=peak, end=end, height=height)


def validate_figure(data):
    """The normalized figure, or None when it cannot be drawn safely.

    Unknown keys are ignored; a curve or mark that is wrong in itself makes the whole figure invalid,
    because a figure missing one of the task's products would be a wrong answer drawn neatly.
    """
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except (ValueError, RecursionError):
            return None
    if not isinstance(data, dict):
        return None
    # Two axes crossing in the middle with a named end each ("Lav pris" … "Høj pris"), the book's positioning map:
    # its marks are points placed by x and y, and it needs no curve.
    ends = {axis: _ends(data.get(axis + '_ends', data.get(axis + '_axis'))) for axis in ('x', 'y')}
    if any(value is False for value in ends.values()):
        return None
    cross = bool(ends['x'] or ends['y'])
    curves_in = data.get('curves') or []
    if not isinstance(curves_in, list) or len(curves_in) > LIMITS['curves'] or not (curves_in or data.get('marks')):
        return None
    curves, names = [], set()
    for index, curve in enumerate(curves_in):
        if not isinstance(curve, dict):
            return None
        name = _text(curve.get('name')) or 'Kurve ' + str(index + 1)
        if name.casefold() in names:
            return None
        if isinstance(curve.get('points'), list):
            points = []
            for point in curve['points']:
                if not isinstance(point, (list, tuple)) or len(point) != 2:
                    return None
                x, y = _number(point[0]), _number(point[1])
                if x is None or y is None:
                    return None
                points.append((x, y))
            points.sort()
            if not 2 <= len(points) <= LIMITS['points'] or len({x for x, _ in points}) != len(points):
                return None
            shape = dict(shape='points', points=points)
        elif str(curve.get('shape') or 'lifecycle').casefold() in ('lifecycle', 'livscyklus', 'plc', 'tlc'):
            shape = _lifecycle(curve)
            if shape is None:
                return None
        else:
            return None
        names.add(name.casefold())
        curves.append(dict(shape, name=name))
    phases_in = data.get('phases') or []
    if not isinstance(phases_in, list) or len(phases_in) > LIMITS['phases']:
        return None
    phases, previous = [], 0.0
    for index, phase in enumerate(phases_in):
        if isinstance(phase, dict):
            name, end = _text(phase.get('name'), 30), phase.get('end')
            end = _number(end) if end is not None else None
        else:
            name, end = _text(phase, 30), None
        if not name:
            return None
        if end is None:
            end = 100.0 * (index + 1) / len(phases_in)
        if end <= previous:
            return None
        phases.append(dict(name=name, start=previous, end=end))
        previous = end
    marks_in = data.get('marks') or []
    if not isinstance(marks_in, list) or len(marks_in) > LIMITS['marks']:
        return None
    by_name = {c['name'].casefold(): c for c in curves}
    marks = []
    for mark in marks_in:
        if not isinstance(mark, dict) or not _text(mark.get('label'), 40):
            return None
        x = _number(mark.get('x'))
        curve = by_name.get(_text(mark.get('curve')).casefold()) if mark.get('curve') else None
        if x is None or (mark.get('curve') and curve is None):
            return None
        y = curve_y(curve, x) if curve else _number(mark.get('y'))
        if y is None:
            return None
        marks.append(dict(label=_text(mark['label'], 40), x=x, y=y, curve=curve['name'] if curve else ''))
    figure = dict(title=_text(data.get('title')) or 'Figur', x_label=_text(data.get('x_label'), 30),
                  y_label=_text(data.get('y_label'), 30), curves=curves, phases=phases, marks=marks)
    if cross:
        # Each axis has both its ends; one given end (or only the axis' name) is the high end.
        figure.update(cross=True, x_ends=ends['x'] or ['', figure['x_label']], y_ends=ends['y'] or ['', figure['y_label']], phases=[])
    return figure


def _ends(value):
    """An axis' two named ends [low, high] ("Lav pris", "Høj pris"); None when not given, False when not two texts."""
    if value is None or value == [] or value == '':
        return None
    if isinstance(value, dict):
        value = [value.get('low', value.get('min', value.get('from'))), value.get('high', value.get('max', value.get('to')))]
    if not isinstance(value, (list, tuple)) or len(value) != 2 or not all(isinstance(v, str) and _text(v, 30) for v in value):
        return False
    return [_text(v, 30) for v in value]


def curve_points(curve, samples=120):
    """The curve as (x, y) points on the 0-100 scale, smooth enough to draw as a polyline."""
    if curve['shape'] == 'lifecycle':
        start, peak, end, height = curve['start'], curve['peak'], curve['end'], curve['height']
        return [(x, curve_y(curve, x)) for x in (start + (end - start) * i / samples for i in range(samples + 1))]
    points = curve['points']
    if len(points) == 2:
        return list(points)
    # Monotone in x, smooth through every given point (Catmull-Rom, sampled).
    out = []
    padded = [points[0]] + points + [points[-1]]
    for i in range(1, len(padded) - 2):
        p0, p1, p2, p3 = padded[i - 1], padded[i], padded[i + 1], padded[i + 2]
        for step in range(12):
            t = step / 12
            x = p1[0] + (p2[0] - p1[0]) * t
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t * t
                       + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t ** 3)
            out.append((x, min(100, max(0, y))))
    out.append(points[-1])
    return out


def curve_y(curve, x):
    """The curve's height at x; outside a lifecycle curve it is 0 (the product is not on the market)."""
    if curve['shape'] == 'lifecycle':
        start, peak, end, height = curve['start'], curve['peak'], curve['end'], curve['height']
        if x <= start or x >= end:
            return 0.0
        if x <= peak:
            # Slow introduction, steep growth, flattening towards maturity.
            u = (x - start) / (peak - start)
            return height * (1 - math.cos(math.pi * u)) / 2
        v = (x - peak) / (end - peak)
        return height * (1 + math.cos(math.pi * v)) / 2
    samples = curve_points(curve)
    if x <= samples[0][0]:
        return samples[0][1]
    for (x0, y0), (x1, y1) in zip(samples, samples[1:]):
        if x0 <= x <= x1:
            return y0 if x1 == x0 else y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return samples[-1][1]


# --- Drawing ------------------------------------------------------------------------------------------------------

def _width(text, size):
    """Estimated width of Helvetica text; wide letters (m, w, Æ) count more than narrow ones (i, l, t)."""
    narrow, wide = set('iljtfrI.,:;!|\' ()-'), set('mwMWÆæ@%')
    units = sum(0.3 if c in narrow else 0.85 if c in wide else 0.62 if c.isupper() else 0.55 for c in str(text))
    return units * size


def _overlaps(a, b, gap=6):
    return not (a[2] + gap <= b[0] or b[2] + gap <= a[0] or a[3] + gap <= b[1] or b[3] + gap <= a[1])


def figure_svg(figure):
    """The figure as an SVG document in SIZE pixels, with nothing outside the frame."""
    if figure.get('cross'):
        return _cross_svg(figure)
    width, height = SIZE
    left, right, top, bottom = 150, width - 60, 120, height - 170
    sx = lambda x: left + (right - left) * x / 100
    sy = lambda y: bottom - (bottom - top) * y / 100
    esc = lambda s: html.escape(str(s), quote=True)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (width, height, width, height),
             '<rect x="0" y="0" width="%d" height="%d" fill="#FFFFFF"/>' % (width, height)]
    title_size = 46 if _width(figure['title'], 46) < width - 120 else 36
    parts.append('<text x="%d" y="72" font-family="%s" font-size="%d" font-weight="bold" fill="#1A1A1A" text-anchor="middle">%s</text>'
                 % (width // 2, FONT, title_size, esc(figure['title'])))
    # Phases: light alternating bands with a dashed border, names under the x-axis.
    for index, phase in enumerate(figure['phases']):
        x0, x1 = sx(phase['start']), sx(phase['end'])
        if index % 2:
            parts.append('<rect x="%.1f" y="%d" width="%.1f" height="%d" fill="#F2F5F9"/>' % (x0, top, x1 - x0, bottom - top))
        if index:
            parts.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="#9AA5B1" stroke-width="2" stroke-dasharray="8 8"/>' % (x0, top, x0, bottom))
        size = 32
        while size > 18 and _width(phase['name'], size) > (x1 - x0) - 10:
            size -= 2
        parts.append('<text x="%.1f" y="%d" font-family="%s" font-size="%d" fill="#333333" text-anchor="middle">%s</text>'
                     % ((x0 + x1) / 2, bottom + 46, FONT, size, esc(phase['name'])))
    # Axes with arrow heads (drawn as polygons: every SVG renderer draws those).
    parts.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#1A1A1A" stroke-width="4"/>' % (left, bottom, right, bottom))
    parts.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#1A1A1A" stroke-width="4"/>' % (left, bottom, left, top - 20))
    parts.append('<polygon points="%d,%d %d,%d %d,%d" fill="#1A1A1A"/>' % (right + 24, bottom, right, bottom - 12, right, bottom + 12))
    parts.append('<polygon points="%d,%d %d,%d %d,%d" fill="#1A1A1A"/>' % (left, top - 44, left - 12, top - 20, left + 12, top - 20))
    if figure['x_label']:
        parts.append('<text x="%d" y="%d" font-family="%s" font-size="34" font-weight="bold" fill="#1A1A1A" text-anchor="end">%s</text>'
                     % (right + 24, bottom + (100 if figure['phases'] else 50), FONT, esc(figure['x_label'])))
    if figure['y_label']:
        parts.append('<text x="0" y="0" transform="translate(%d %d) rotate(-90)" font-family="%s" font-size="34" font-weight="bold" fill="#1A1A1A" text-anchor="middle">%s</text>'
                     % (left - 40, (top + bottom) // 2, FONT, esc(figure['y_label'])))
    colour = {}
    for index, curve in enumerate(figure['curves']):
        colour[curve['name']] = COLOURS[index % len(COLOURS)]
        dash = DASHES[index % len(DASHES)]
        points = ' '.join('%.1f,%.1f' % (sx(x), sy(y)) for x, y in curve_points(curve))
        parts.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"%s/>'
                     % (points, colour[curve['name']], ' stroke-dasharray="%s"' % dash if dash else ''))
    # Legend in the top-right corner of the plot, one line per curve, with its own line style.
    legend_size = 28
    legend_width = max([_width(c['name'], legend_size) for c in figure['curves']] or [0]) + 110
    lx, ly = right - legend_width - 10, top + 10
    taken = [(lx - 10, ly - 10, right, ly + 20 + 42 * len(figure['curves']))] if figure['curves'] else []
    parts.append('' if not figure['curves'] else '<rect x="%.1f" y="%d" width="%.1f" height="%d" rx="8" fill="#FFFFFF" fill-opacity="0.92" stroke="#C9D1DA" stroke-width="2"/>'
                 % (lx - 10, ly - 10, legend_width + 10, 30 + 42 * len(figure['curves'])))
    for index, curve in enumerate(figure['curves']):
        y = ly + 22 + 42 * index
        dash = DASHES[index % len(DASHES)]
        parts.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="%s" stroke-width="6" stroke-linecap="round"%s/>'
                     % (lx + 8, y, lx + 78, y, colour[curve['name']], ' stroke-dasharray="%s"' % dash if dash else ''))
        parts.append('<text x="%.1f" y="%d" font-family="%s" font-size="%d" fill="#1A1A1A">%s</text>'
                     % (lx + 94, y + 10, FONT, legend_size, esc(curve['name'])))
    lines = [(sx(x), sy(y)) for curve in figure['curves'] for x, y in curve_points(curve, 240)]
    parts.extend(_marks_svg(figure, sx, sy, colour, taken, (left, top, right, bottom), lines))
    parts.append('</svg>')
    return '\n'.join(parts)


def _cross_svg(figure):
    """Two axes crossing in the middle, an arrow at each end with its name ("Lav pris" … "Høj pris", "Lav kvalitet" …
    "Høj kvalitet"), and the marks as named points: the positioning map as the book draws it."""
    width, height = SIZE
    left, right, top, bottom = 170, width - 170, 190, height - 110
    cx, cy = (left + right) / 2, (top + bottom) / 2
    sx = lambda x: left + (right - left) * x / 100
    sy = lambda y: bottom - (bottom - top) * y / 100
    esc = lambda s: html.escape(str(s), quote=True)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (width, height, width, height),
             '<rect x="0" y="0" width="%d" height="%d" fill="#FFFFFF"/>' % (width, height)]
    title_size = 46 if _width(figure['title'], 46) < width - 120 else 36
    parts.append('<text x="%d" y="72" font-family="%s" font-size="%d" font-weight="bold" fill="#1A1A1A" text-anchor="middle">%s</text>'
                 % (width // 2, FONT, title_size, esc(figure['title'])))
    parts.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#1A1A1A" stroke-width="4"/>' % (left, cy, right, cy))
    parts.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="#1A1A1A" stroke-width="4"/>' % (cx, top, cx, bottom))
    for tip, back, side in (((right + 24, cy), (right, cy), 'x'), ((left - 24, cy), (left, cy), 'x'),
                            ((cx, top - 24), (cx, top), 'y'), ((cx, bottom + 24), (cx, bottom), 'y')):
        a, b = ((back[0], back[1] - 12), (back[0], back[1] + 12)) if side == 'x' else ((back[0] - 12, back[1]), (back[0] + 12, back[1]))
        parts.append('<polygon points="%.1f,%.1f %.1f,%.1f %.1f,%.1f" fill="#1A1A1A"/>' % (tip + a + b))
    (x_low, x_high), (y_low, y_high) = figure['x_ends'], figure['y_ends']
    label = '<text x="%.1f" y="%.1f" font-family="%s" font-size="32" font-weight="bold" fill="#1A1A1A" text-anchor="%s">%s</text>'
    taken = []
    for text, x, y, anchor in ((x_low, left - 20, cy + 52, 'start'), (x_high, right + 20, cy + 52, 'end'),
                               (y_high, cx, top - 40, 'middle'), (y_low, cx, bottom + 66, 'middle')):
        if text:
            parts.append(label % (x, y, FONT, anchor, esc(text)))
            w = _width(text, 32)
            x0 = x if anchor == 'start' else x - w if anchor == 'end' else x - w / 2
            taken.append((x0 - 6, y - 34, x0 + w + 6, y + 8))
    axes = [(sx(i), cy) for i in range(0, 101, 2)] + [(cx, sy(i)) for i in range(0, 101, 2)]
    parts.extend(_marks_svg(figure, sx, sy, {'': COLOURS[0]}, taken, (left, top, right, bottom), axes))
    parts.append('</svg>')
    return '\n'.join(parts)


def _marks_svg(figure, sx, sy, colour, taken, frame, lines=()):
    """Dots with labels placed where they collide with no other label, dot, curve or the legend.

    Each label tries the spots around its dot, nearest first, then further out with a thin leader line.
    """
    left, top, right, bottom = frame
    size = 28
    dots = [(sx(m['x']), sy(m['y'])) for m in figure['marks']]
    boxes = list(taken) + [(x - 12, y - 12, x + 12, y + 12) for x, y in dots]
    out = []
    for mark, (x, y) in zip(figure['marks'], dots):
        w, h = _width(mark['label'], size) + 26, size + 14
        chosen = None
        for distance in (22, 60, 110, 170, 240):
            for dx, dy in ((0, -1), (1, -1), (-1, -1), (1, 0), (-1, 0), (0, 1), (1, 1), (-1, 1)):
                cx = x + dx * (distance + w / 2) if dx else x
                cy = y + dy * (distance + h / 2) if dy else y
                box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
                if box[0] < left + 6 or box[2] > right - 4 or box[1] < top - 30 or box[3] > bottom - 4:
                    continue
                if any(_overlaps(box, other) for other in boxes):
                    continue
                # A label lying on a curve hides it: "Stationær PC" goes beside the line, not across it.
                if any(box[0] - 4 <= px <= box[2] + 4 and box[1] - 4 <= py <= box[3] + 4 for px, py in lines):
                    continue
                chosen = (box, distance)
                break
            if chosen:
                break
        if chosen is None:
            # Nowhere free: keep it inside the frame above the dot; legibility over perfection.
            cx = min(max(x, left + w / 2 + 6), right - w / 2 - 4)
            cy = max(y - 30 - h / 2, top - 30 + h / 2)
            chosen = ((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), 0)
        box, distance = chosen
        boxes.append(box)
        fill = colour.get(mark['curve'], '#1A1A1A')
        # A leader line from the dot to the label's nearest edge whenever they do not touch.
        ex = min(max(x, box[0]), box[2])
        ey = min(max(y, box[1]), box[3])
        if math.hypot(ex - x, ey - y) > 18:
            out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#555555" stroke-width="2"/>' % (x, y, ex, ey))
        out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="6" fill="#FFFFFF" fill-opacity="0.95" stroke="%s" stroke-width="2"/>'
                   % (box[0], box[1], box[2] - box[0], box[3] - box[1], fill))
        out.append('<text x="%.1f" y="%.1f" font-family="%s" font-size="%d" fill="#1A1A1A" text-anchor="middle">%s</text>'
                   % ((box[0] + box[2]) / 2, box[3] - 13, FONT, size, html.escape(mark['label'])))
    for mark, (x, y) in zip(figure['marks'], dots):
        out.append('<circle cx="%.1f" cy="%.1f" r="11" fill="%s" stroke="#FFFFFF" stroke-width="3"/>' % (x, y, colour.get(mark['curve'], '#1A1A1A')))
    return out


def render_png(figure, path):
    """Draw the figure to a PNG at path with macOS' own SVG renderer (sips); returns the path or None.

    The bundled Python has neither matplotlib nor Pillow, and nothing may be installed, so the picture
    is drawn as SVG and rasterized by /usr/bin/sips, which every Mac has.
    """
    sips = shutil.which('sips') or ('/usr/bin/sips' if Path('/usr/bin/sips').exists() else None)
    if not sips:
        return None
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='lectio-figur-') as folder:
            svg = Path(folder) / 'figur.svg'
            svg.write_text(figure_svg(figure), encoding='utf-8')
            done = subprocess.run([sips, '-s', 'format', 'png', str(svg), '--out', str(path)],
                                  capture_output=True, timeout=30)
        data = path.read_bytes() if path.is_file() else b''
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode or not data.startswith(b'\x89PNG') or len(data) < 2000:
        path.unlink(missing_ok=True)
        return None
    return path


# --- From the answer to the document --------------------------------------------------------------------------

_BLOCK = re.compile(r'(?ms)^[ \t]*```[ \t]*(?:lectio[-_ ]?fig(?:ur|ure))[ \t]*\n(.*?)(?:^|(?<=\}))[ \t]*```[ \t]*$\n?')


def caption(figure, number=None):
    return 'Figur' + (' ' + str(number) if number else '') + ': ' + figure['title']


def take_drawn_figures(text, folder, gaps=None):
    """(figures, text): every lectio-figur block is drawn into folder and replaced by its caption line.

    A block that does not validate or cannot be drawn is removed and leaves no trace, so the
    explanation after it stands alone. figures: dict(caption, path, heading) in answer order.
    """
    text = str(text or '')
    if '```' not in text:
        return [], text
    drawn, out, cursor = [], [], 0
    matches = list(_BLOCK.finditer(text))
    valid = []
    for match in matches:
        try:
            figure = validate_figure(match[1])
        except Exception:
            figure = None
        valid.append(figure)
    # Each task counts its own figures: a module answer of several tasks is split into one file per task (a "# "
    # heading each), and the second task's drawings are its Figur 1, 2 …, never numbered on from the task before.
    task = [len(re.findall(r'(?m)^#[ \t]+\S', text[:match.start()])) for match in matches]
    count = {part: sum(1 for f, p in zip(valid, task) if f and p == part) for part in set(task)}
    numbers = {}
    for match, figure, part in zip(matches, valid, task):
        out.append(text[cursor:match.start()])
        cursor = match.end()
        try:
            path = render_png(figure, Path(folder) / ('tegnet-figur-' + str(len(drawn) + 1) + '.png')) if figure else None
        except Exception:
            path = None
        if not path:
            if gaps is not None:
                gaps.append(_not_drawn(text[:match.start()], figure or _planned(match[1])))
            continue
        numbers[part] = numbers.get(part, 0) + 1
        label = caption(figure, numbers[part] if count[part] > 1 else None)
        headings = re.findall(r'(?m)^#{1,6}\s+(.+?)\s*$', text[:match.start()])
        drawn.append(dict(caption=label, path=str(path), heading=headings[-1].replace('**', '').strip() if headings else ''))
        out.append('*' + label + '*\n')
    out.append(text[cursor:])
    return drawn, re.sub(r'\n{3,}', '\n\n', ''.join(out))


def _planned(block):
    """What a figure block that cannot be drawn was meant to show: its title, when the JSON can still be read."""
    try:
        data = json.loads(block)
    except (ValueError, RecursionError):
        return {}
    return dict(title=_text(data.get('title'))) if isinstance(data, dict) and _text(data.get('title')) else {}


def _not_drawn(before, figure):
    """The student's note on a figure that could not be drawn: the task it belongs to (its "# " heading, so the note
    stands under that task) and the figure by its title, and what to do, never how the app failed."""
    tasks = re.findall(r'(?m)^#[ \t]+(.+?)\s*$', before)
    head = tasks[-1].replace('**', '').strip() + ': ' if tasks else ''
    title = (figure or {}).get('title', '')
    what = 'figuren »' + title + '«' if title and title != 'Figur' else 'en figur, opgaven beder om,'
    return head + what + ' kunne ikke tegnes. Tegn den selv, eller lav opgaven igen.'


def _key(text):
    from lectio_core.answers.answer_figures import _key as figure_key
    return figure_key(text)


def add_drawn_figures(document, figures):
    """Put each drawn figure above its caption line; returns how many were added.

    The caption line is where the model placed the block (right under the task's heading). If a later
    step removed that line, the figure goes under the heading it stood under, else after the title.
    """
    from docx.shared import Cm, Pt
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph
    from lectio_core.answers.answer_figures import first_text_width
    if not figures:
        return 0
    width = first_text_width(document)
    added = 0
    for figure in figures:
        nodes = list(document.element.body.iter(qn('w:p')))
        # A caption that already has its picture above it is another task's figure of the same name.
        target = next((p for p in nodes if ''.join(p.xpath('.//w:t/text()')).strip() == figure['caption']
                       and not p.xpath('.//w:drawing') and not (p.getprevious() is not None and p.getprevious().xpath('.//w:drawing'))), None)
        if target is not None:
            caption_paragraph = Paragraph(target, document._body)
            for run in list(caption_paragraph.runs):
                run._r.getparent().remove(run._r)
        else:
            caption_paragraph = None
        if figure.get('template'):
            # The book's own template for a model, filled in (book_models): real Word tables above the caption line.
            fallback = bool(figure.get('path')) and os.path.isfile(figure['path'])
            placed = _add_template(document, figure, caption_paragraph, fallback=fallback)
            added += placed
            if placed or not fallback:
                continue
            # The template cannot stand in this document: the book's picture of the model takes its place.
        picture = document.add_paragraph()
        try:
            # A book figure saved as WebP is converted for Word (word_pictures); a drawn PNG goes in as it is.
            from lectio_core.answers.word_pictures import word_picture
            shape = picture.add_run().add_picture(word_picture(figure['path']) or figure['path'])
        except Exception:
            # An unreadable picture leaves the answer as text, never a broken document.
            picture._p.getparent().remove(picture._p)
            if caption_paragraph is not None:
                caption_paragraph._p.getparent().remove(caption_paragraph._p)
            continue
        ratio = min(1, width / shape.width, int(Cm(11)) / shape.height)
        shape.width, shape.height = int(shape.width * ratio), int(shape.height * ratio)
        picture.paragraph_format.keep_with_next = True
        if caption_paragraph is None:
            caption_paragraph = document.add_paragraph()
            anchor = _anchor(document, figure.get('heading', ''))
            if anchor is None:
                picture._p.getparent().remove(picture._p)
                caption_paragraph._p.getparent().remove(caption_paragraph._p)
                continue
            anchor.addnext(caption_paragraph._p)
        caption_paragraph._p.addprevious(picture._p)
        match=re.match(r'^(Figur(?:\s+\d+)?:)(.*)$',figure['caption'])
        for index,text in enumerate(match.groups() if match else (figure['caption'],)):
            run=caption_paragraph.add_run(text);run.bold=index==0;run.italic=True;run.font.size=Pt(9)
        caption_paragraph.paragraph_format.space_after = Pt(10)
        caption_paragraph.paragraph_format.keep_with_next = False
        added += 1
    return added


def _add_template(document, figure, caption_paragraph, fallback=False):
    """The filled-in template above its caption line (or under its heading); when it cannot stand in this document,
    the book's picture of the model takes its place, else the caption line goes too. Returns 1 when something stands."""
    from docx.shared import Pt
    from lectio_core.books.book_models import add_filled_template
    made = caption_paragraph is None
    if made:
        anchor = _anchor(document, figure.get('heading', ''))
        if anchor is None:
            return 0
        caption_paragraph = document.add_paragraph()
        anchor.addnext(caption_paragraph._p)
    try:
        placed = add_filled_template(document, figure, caption_paragraph._p)
    except Exception:
        placed = False
    if not placed:
        # With the book's picture to fall back on, a caption line the answer already had stays for it.
        if made or not fallback:caption_paragraph._p.getparent().remove(caption_paragraph._p)
        return 0
    run = caption_paragraph.add_run(figure['caption']);run.italic = True;run.font.size = Pt(9)
    caption_paragraph.paragraph_format.space_before = Pt(4)
    caption_paragraph.paragraph_format.space_after = Pt(10)
    return 1


def _anchor(document, heading):
    """The paragraph a figure without its caption line goes after: the end of the heading's own figures."""
    from docx.oxml.ns import qn
    paragraphs = document.paragraphs
    match = None
    if heading:
        match = next((p for p in paragraphs if p.style.name.startswith('Heading') and _key(p.text) == _key(heading)), None)
    if match is None:
        match = next((p for p in paragraphs if p.style.name == 'Title'), None)
    if match is None:
        return None
    node = match._p
    # Skip the task's own figures and their captions (add_task_figures), so the drawing follows them.
    while True:
        following = node.getnext()
        if following is None or following.tag != qn('w:p'):
            break
        if following.xpath('.//w:drawing'):
            node = following
            nxt = node.getnext()
            if nxt is not None and nxt.tag == qn('w:p') and not nxt.xpath('.//w:drawing') and nxt.xpath('.//w:i'):
                node = nxt
            continue
        break
    return node
