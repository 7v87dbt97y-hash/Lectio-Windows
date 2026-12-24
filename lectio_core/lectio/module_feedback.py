"""Elevfeedback on a module, as on Lectio's own "Elevfeedback" tab: read only.

The app reads what the student has written and attached. It has no way to write to Lectio: the tab's form and
its actions are never passed on, and a draft in the app stays on this Mac.
"""
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_FRAME = {'skemaaktivitet', 'lærer', 'teacher'}
_HINT = 'her kan elever f.eks. skrive noter eller besvare arbejdsspørgsmål fra læreren.'


def feedback_url(module_url):
    """Lectio's Elevfeedback tab of a module, or '' for anything that is not a module page."""
    parts = urlsplit(str(module_url or ''))
    if '/aktivitet/aktivitetforside2.aspx' not in parts.path.lower():
        return ''
    query = [(key, value) for key, value in parse_qsl(parts.query) if key.lower() != 'lectab']
    if not any(key.lower() in {'absid', 'id'} for key, _ in query):
        return ''
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query + [('lectab', 'elevindhold')]), ''))


def _lines(section):
    text = section.get('text')
    text = '\n'.join(text) if isinstance(text, list) else str(text or '')
    return [line.strip() for line in text.splitlines() if line.strip()]


def _without_repeats(lines):
    """Lectio writes a paragraph block both joined up and line by line; the lines are kept, once."""
    kept = []
    for index, line in enumerate(lines):
        if kept and kept[-1] == line:
            continue
        joined = ''
        for following in lines[index + 1:]:
            joined += following
            if len(joined) >= len(line):
                break
        if joined == line:
            continue
        kept.append(line)
    return kept


def feedback_view(data, tab_url=''):
    """Only what the student wrote and attached; form tokens, fields and Lectio's own actions stay behind."""
    # Lectio offers "Rediger" only for something the student has saved; with only "Nyt" the tab is empty,
    # whatever text the page holds around its editor.
    written = any(re.sub(r'\s', '', str(action.get('label') or '')).casefold() == 'rediger' for action in data.get('actions', []))
    if not written:
        return dict(lines=[], files=[], url=tab_url, updated=data.get('updated', ''), cached=bool(data.get('cached')))
    lines = [line for section in data.get('sections', []) for line in _lines(section)]
    lines = [line for line in lines if line.casefold() not in _FRAME and line.casefold() != _HINT]
    # The student's name comes first, written twice, before the text itself.
    if len(lines) >= 2 and lines[0] == lines[1]:
        lines = lines[2:]
    files = []
    for section in data.get('sections', []):
        for link in section.get('links', []):
            if link.get('kind') == 'file' and link.get('url'):
                files.append(dict(label=str(link.get('label') or link.get('title') or 'Fil'), url=link['url']))
    return dict(lines=_without_repeats(lines), files=files, url=tab_url, updated=data.get('updated', ''), cached=bool(data.get('cached')))
