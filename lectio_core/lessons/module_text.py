"""The teacher's own words in a lesson, without link titles and without Lectio's own system text.

A lesson's saved texts (note, homework_text, other_text) keep what the page showed, because the module's revision,
receipts and task discovery are built from them. What the student reads in the app, and what the model is given as
the teacher's text, is this cleaned version:

* A line that is only a link's title ("Reklamer.pptx", "Håndbog til dansk, afsnit 5.6: "Reklamer" 8,3 ns") is not
  something the teacher wrote; the material is in the material list. The reader of the activity page records these
  lines from the page's markup (``link_lines``, see ``fragment_link_lines``). Lessons saved before that fall back to
  the titles of the lesson's links and Lectio's size note ("8,3 ns") that only stands after a material.
* Lectio's placeholders for material it cannot show ("Materialet er tilgængeligt digitalt i Lectio, men kræver at man
  er logget ind …") say nothing about the subject, and a label left with nothing under it ("Præsentation:") goes too.
  Material that only such a placeholder stands for is a gap of the lesson (``placeholder_gaps``), never text.
"""
import re
import unicodedata

# Lectio's own texts for something it does not show. Patterns, not single sentences: Lectio words them a little
# differently for documents, presentations and restricted resources.
PLACEHOLDERS = tuple(re.compile(pattern, re.I) for pattern in (
    r'^materialet er tilgængeligt digitalt i lectio\b',
    r'\bkræver,? at man er logget ind\b',
    r'\bkræver,? at du er logget ind\b',
    r'\b(?:man|du) har (?:ikke )?rettigheder? til at (?:tilgå|se|åbne) (?:det|den|materialet|indholdet)\b',
    r'^(?:indholdet|materialet|dokumentet|præsentationen|ressourcen) (?:kan ikke vises|er ikke tilgængelig\w*)\b',
    r'^du har ikke adgang til (?:dette|denne|det|den|materialet|indholdet|ressourcen)\b',
    r'^(?:\(ingen\)|ingen)$',
))
# Lectio's size note after a material in its list: "8,3 ns" (normalsider), "2 sider", "120 KB".
SIZE_NOTE = r'\d+(?:[.,]\d+)?\s*(?:ns|normalsider|sider|s\.|kb|mb|gb)'
_SIZE_AFTER_TITLE = re.compile(r'\S\s+' + SIZE_NOTE + r'\s*$', re.I)
_ONLY_SIZE = re.compile(r'[\s\W]*(?:' + SIZE_NOTE + r'[\s\W]*)?', re.I)
_BLOCKS = ('p', 'div', 'li', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'td', 'th', 'section', 'article', 'dd', 'dt', 'figcaption')
_LABEL = re.compile(r'^[^\n:]{1,40}:$')
_PRESENTATION = re.compile(r'(?i)^(?:præsentation|presentation)$')


def _plain(line):
    """A line as compared: no bullet or list number in front, no case, no extra spaces."""
    line = unicodedata.normalize('NFC', str(line or ''))
    line = re.sub(r'^\s*(?:[•●▪-]|\d+[.)])\s+', '', line)
    return ' '.join(line.split()).casefold()


def is_placeholder(line):
    text = ' '.join(str(line or '').split())
    return bool(text) and any(pattern.search(text) for pattern in PLACEHOLDERS)


def fragment_link_lines(fragment):
    """Lines of a page fragment that are only link text: a paragraph, list item or heading whose words all stand in
    links (Lectio's size note beside them allowed). A link inside the teacher's sentence ("Læs <a>kapitel 3</a> til
    i morgen") is part of the sentence and stays. Call it after list numbers are written into the fragment."""
    found = []
    for anchor in fragment.find_all('a', href=True):
        block = anchor
        while block is not fragment and block.parent is not None and block.name not in _BLOCKS:block = block.parent
        if block.name not in _BLOCKS and block is not fragment:continue
        if any(b is block for b, _ in found):continue
        text = ' '.join(block.get_text(' ').split())
        rest = text
        for link in block.find_all('a', href=True):rest = rest.replace(' '.join(link.get_text(' ').split()), ' ', 1)
        if text and _ONLY_SIZE.fullmatch(rest):found.append((block, text))
    return [text for _, text in found]


def _link_titles(payload):
    titles = set()
    for link in payload.get('links') or []:
        if isinstance(link, dict) and link.get('title'):
            title = str(link['title'])
            titles.add(_plain(title))
            titles.add(_plain(re.sub(r'\s*:?\s*https?://\S+$', '', title)))
            # An embedded presentation shows the file's name without its extension ("Reklamer" for "Reklamer.pptx").
            titles.add(_plain(re.sub(r'(?i)\.(?:pptx?|ppsx?|key|odp|docx?|odt|pdf|xlsx?)$', '', title)))
    titles.discard('')
    return titles


def _link_labels(payload):
    # None: saved before the reader recorded these lines. A lesson read since may simply have none.
    lines = payload.get('link_lines')
    return (None if lines is None else {_plain(line) for line in lines}), _link_titles(payload)


def _cleaned_lines(labels, text):
    """[(line, kept)] for one text, plus the placeholders found with the label they stood under."""
    if not text:return [], []
    recorded, titles = labels
    lines = str(text or '').split('\n')
    rows, placeholders, label = [], [], ''
    for line in lines:
        plain = _plain(line)
        if _LABEL.match(line.strip()):label = line.strip()[:-1].strip()
        if is_placeholder(line):
            placeholders.append(label)
            rows.append((line, False))
        elif plain and (plain in (recorded or ()) or plain in titles or (recorded is None and _SIZE_AFTER_TITLE.search(line))):
            rows.append((line, False))
        else:rows.append((line, True))
    # A label whose whole section was removed ("Præsentation:" over a placeholder) says nothing on its own.
    for index, (line, kept) in enumerate(rows):
        if not kept or not _LABEL.match(line.strip()):continue
        following = []
        for other, other_kept in rows[index + 1:]:
            if other_kept and _LABEL.match(other.strip()):break
            if other.strip():following.append(other_kept)
        if following and not any(following):rows[index] = (line, False)
    return rows, placeholders


def cleaned_text(payload, text):
    """Any text built from the lesson's texts, without the lesson's link titles and Lectio placeholders."""
    return _cleaned_text(_link_labels(payload), text) if text else ''


def _cleaned_text(labels, text):
    rows, _ = _cleaned_lines(labels, text)
    return '\n'.join(line for line, kept in rows if kept).strip('\n')


def link_title_lines(payload, text):
    """The lines of one of the lesson's texts that the reader recorded as only a link's title, as they stand there."""
    recorded = {_plain(line) for line in payload.get('link_lines') or []}
    return {line for line in str(text or '').split('\n') if _plain(line) in recorded}


def teacher_text(payload, field):
    """One of the lesson's texts as the teacher wrote it: no link titles, no Lectio placeholders."""
    return cleaned_text(payload, payload.get(field))


def teacher_texts(payload):
    labels = _link_labels(payload)
    return {field: _cleaned_text(labels, payload.get(field)) for field in ('note', 'homework_text', 'other_text')}


def placeholder_gaps(payload):
    """What Lectio only showed a placeholder for, as gaps of the lesson: "Præsentationen kunne ikke hentes".

    A material counts as fetched when the lesson has a readable link with the placeholder's label as its title."""
    readable = {_plain(link.get('title')) for link in payload.get('links') or []
                if isinstance(link, dict) and str(link.get('text') or '').strip() and not link.get('error')}
    gaps = []
    labels = _link_labels(payload)
    for field in ('note', 'homework_text', 'other_text'):
        for label in _cleaned_lines(labels, payload.get(field))[1]:
            if label and _plain(label) in readable:continue
            gap = ('Præsentationen' if _PRESENTATION.match(label) else
                   'Materialet under »' + label + '«' if label else 'Et materiale i Lectio') + ' kunne ikke hentes'
            if gap not in gaps:gaps.append(gap)
    return gaps
