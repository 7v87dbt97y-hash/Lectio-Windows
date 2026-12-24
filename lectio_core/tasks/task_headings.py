"""A short heading for a task card, chosen from the task's own context.

The full title is often the teacher's whole assignment sentence ("Gruppearbejde: Find henholdsvis en afsender-, …
Præsentér det for klassen."). It stays the task's identity: file and folder names, answer headings and receipts are
built from it, so nothing on disk moves. Only the card shows this heading, with the full text below it.

The heading is, in this order: the task's own label ("Opgave 18.4", "Øvelse 1", "Assignment 2.a", with a short topic
when there is one), a short label the teacher put in front ("Gruppearbejde"), the first complete phrase of the title,
the sheet's or slide show's own title, and last the kind of task. A heading is never a cut-off sentence.
"""
import re
import unicodedata
from urllib.parse import unquote, urlparse

MAX_WORDS, MAX_CHARS = 7, 55          # a heading the eye takes in at once
NUMBERED_CHARS = 60                   # "Opgave 19.1: Prisfastsættelse på BtC- og BtB-markedet" is kept whole
TOPIC_WORDS, TOPIC_CHARS = 5, 40      # the topic after a label: "Opgave 18.4 – Mælkeforbruget i en familie"

_UNIT = (r'(?:opgave|opg\.|øvelse|case|assignment|exercise|task|question|spørgsmål|ejercicio|actividad|aufgabe|übung'
         r'|kilde|tekst|text|aktivitet|activity)')
# The task's own label: a unit word and its number, "Opgave 18.4", "Assignment 2.a", "KILDE 20".
_DESIGNATION = re.compile(r'(?i)^(' + _UNIT + r')\s+(\d+(?:[.,]\d+)*(?:\.?[a-zæøå](?![\wæøå]))?)(?![\d\wæøå])\s*[:.)–—-]?\s*')
# "Opgave – Øvelse 1: …": the app's own prefix for a task found on a slide or a sheet says nothing.
_GENERIC_PREFIX = re.compile(r'(?i)^(?:opgave|task|assignment)\s+[–—-]\s+(?=\S)')
# Labels that say only that something is to be done, never what.
_GENERIC_LABELS = {'opgave', 'opgaver', 'opg', 'task', 'tasks', 'assignment', 'homework', 'lektie', 'lektier', 'note',
                   'husk', 'info', 'besked', 'til i dag', 'i dag', 'today', 'nb'}
# Words that open an instruction rather than name a topic.
_INSTRUCTION = re.compile(r'(?i)^(?:i dag skal (?:vi|i|du)|vi skal|i skal|du skal|today we will|today you will|we will|you will)\s+')
# A phrase that ends in one of these words is unfinished ("Answer Work sheet on").
_DANGLING = set('''og eller men at som der af i på til for med om fra ved under over efter mod hos samt en et den det de
    and or but the a an of on in to for with about from by at as into than its is are
    y o el la los las de del en con por para un una que'''.split())
# Nouns for a kind of sheet: "Questions for More Amazon and gig workers …" is "Questions" when nothing shorter is found.
_SHEET_NOUN = re.compile(r'(?i)^((?:arbejds)?spørgsmål|questions|opgaver|worksheet|work sheet|arbejdsark|læsespørgsmål|preguntas|ejercicios|tasks|exercises)'
                         r'\s+(?:for|til|on|om|about|of|to|på|para|sobre)\b')
_KIND_LABEL = {'module_questions': 'Modulets spørgsmål', 'module_presentation': 'Fremlæggelse', 'project_formulation': 'Problemformulering'}


def _clean(value):
    text = ' '.join(unicodedata.normalize('NFC', str(value or '')).split())
    # "Find led!Brug evt. …": sentences pasted without a space are two sentences.
    return re.sub(r'([!?])(?=[A-ZÆØÅ])', r'\1 ', text)


def _fits(text, words=MAX_WORDS, chars=MAX_CHARS):
    # Only words count: "Animal Farm - Chapter 4 + Worksheet" has six, not eight.
    return bool(text) and len(text) <= chars and len(re.findall(r'[\wæøåÆØÅ]+', text)) <= words


def _tidy(text):
    text = re.sub(r'\s*\([^()]*\)', '', text)               # "(1945)", "(including ethos, pathos, logos)"
    text = text.strip(' \t:;,.–—-"\'“”»«')
    return text[:1].upper() + text[1:] if text else ''


def _complete(text):
    words = re.findall(r'[\wæøåÆØÅ]+', text.casefold())
    return bool(words) and words[-1] not in _DANGLING and any(len(word) >= 3 for word in words)


def _without_lead(text):
    """A phrase without its list number ("4. ") and without the words that open an instruction."""
    text = re.sub(r'^\d+[.)]\s+(?=\D)', '', text)
    return _INSTRUCTION.sub('', text)


def _short_topic(text):
    """The first sentence when it is short: "Find led! Brug evt. …" → "Find led"; the part after a colon when only
    that is short: "George Orwell: Animal Farm (1945), Chapter 1" → "Animal Farm, Chapter 1"."""
    sentence = _tidy(re.split(r'(?<=[.!?])\s+', text.strip(), maxsplit=1)[0])
    if _fits(sentence, TOPIC_WORDS, TOPIC_CHARS) and _complete(sentence):return sentence
    if ':' in sentence:
        after = _tidy(sentence.rsplit(':', 1)[1])
        if _fits(after, TOPIC_WORDS, TOPIC_CHARS) and _complete(after):return after
    return ''


def _context_titles(task):
    """Titles of what the task belongs to: the questions' own heading, the slide show, the teacher's file."""
    names = [task.get('question_heading'), task.get('slide_source_title')]
    for address in (task.get('assignment_material_url'), task.get('url')):
        if address:names.append(unquote(urlparse(str(address)).path.rsplit('/', 1)[-1]))
    result = []
    for name in names:
        name = _clean(name)
        # A picture's file name ("image.png") is the camera's or the editor's, never a title.
        if re.search(r'(?i)\.(?:png|jpe?g|gif|webp|heic|bmp|tiff?)$', name):continue
        name = re.sub(r'(?i)\.(?:pptx?|docx?|pdf|xlsx?|odt|txt|key|pages)$', '', name)
        name = _tidy(name)
        if _fits(name) and _complete(name) and name.casefold() not in _GENERIC_LABELS:result.append(name)
    return result


def _designation(match):
    unit = match[1].rstrip('.')
    unit = 'Opgave' if unit.casefold() == 'opg' else unit[:1].upper() + unit[1:].lower()
    return unit + ' ' + match[2].replace(' ', '')


def task_heading(task):
    """The card heading for one task (a dict as the app keeps it), from its own words and its context."""
    title = _clean(task.get('display_title') or task.get('title') or task.get('task_title'))
    title = _GENERIC_PREFIX.sub('', title)
    if not title:return _KIND_LABEL.get(task.get('task_kind'), 'Opgave')
    # A title that is already short is the heading as the teacher wrote it.
    if _fits(title) and _complete(title):return title
    # "Spansk - I byen på spansk - Opgaver til gustar" names the way to the sheet; its last step is the sheet.
    steps = re.split(r'\s+[–—-]\s+', title)
    if len(steps) >= 3 and _fits(_tidy(steps[-1])) and _complete(steps[-1]):return _tidy(steps[-1])
    for _ in range(2):  # a second pass after a label that says nothing ("Homework: …")
        match = _DESIGNATION.match(title)
        if match:
            if _fits(title, MAX_WORDS + 2, NUMBERED_CHARS) and '. ' not in title.rstrip('.'):return title.rstrip(' :')
            topic = _short_topic(title[match.end():])
            return _designation(match) + (' – ' + topic if topic else '')
        tidy = _tidy(title)
        if _fits(tidy) and _complete(tidy):return tidy
        label = re.match(r'^([^:–—]{2,30}?)\s*(?::\s+|\s+[–—-]\s+)(.+)$', title)
        if label and 1 <= len(label[1].split()) <= 3 and _complete(label[1]):
            name, rest = _tidy(label[1]), label[2]
            if name.casefold() in _GENERIC_LABELS:
                title = rest
                continue
            topic = _short_topic(rest) or next(iter(_context_titles(task)), '')
            if topic and topic.casefold() != name.casefold() and _fits(name + ' – ' + topic):return name + ' – ' + topic
            return name
        break
    # The first complete phrase of the title: "Arbejdsspørgsmål og cases i fogedret og inkasso, 11.maj 2026".
    plain = _without_lead(re.sub(r'\s*\([^()]*\)', '', title))
    phrases = [_tidy(part) for part in re.split(r'\s+[–—-]\s+|[:;]\s+|,\s+|(?<=[.!?])\s+', plain)]
    for phrase in phrases:
        if _fits(phrase) and _complete(phrase) and phrase.casefold() not in _GENERIC_LABELS:return phrase
    context = _context_titles(task)
    if context:return context[0]
    # A long name after a dash or colon is a title, and its first member is a complete name:
    # "The Treaty of Waitangi and the Treaty Principles Bill" → "The Treaty of Waitangi".
    for phrase in [_tidy(part) for part in re.split(r'\s+[–—-]\s+|:\s+', plain)][1:]:
        first = re.split(r'\s+(?:and|og|y|und|&)\s+', phrase, maxsplit=1)[0]
        if first != phrase and _fits(first) and _complete(first) and len(first.split()) >= 2:return first
    noun = _SHEET_NOUN.match(_without_lead(title))
    if noun:return _tidy(noun[1])
    return _KIND_LABEL.get(task.get('task_kind'), 'Opgave')
