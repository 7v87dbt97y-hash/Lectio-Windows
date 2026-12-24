"""Tasks the student presents orally to the class, made as Word or PowerPoint by the student's choice.

The teacher's wording varies ("Fremlægges på klassen", "præsenter for holdet", "hold et kort oplæg",
"fortæl de andre", "present it to the class"), so the meaning is recognised, not one phrase:
a presenting word on its own, or a telling/showing word aimed at the class.
"""
import re
import threading
from pathlib import Path

from lectio_core.foundation.storage import atomic_json, load_json

FORMATS = ('word', 'powerpoint')

# Words that by themselves mean an oral presentation.
_PRESENTING = re.compile(
    r'(?i)\b(?:fremlæg\w*|fremlægning\w*|mundtlig\w*\s+(?:fremlæggelse|præsentation|oplæg|gennemgang)\w*|'
    r'(?:hold|holde|lav|forbered\w*|giv)\s+(?:et\s+)?(?:kort\s+|lille\s+|mundtligt\s+)?oplæg|oplæg\s+(?:for|på|til)\b|'
    r'pr(?:æ|ae|e)sent\w*\s+(?:\w+\s+){0,3}(?:for|på|til)\s+(?:klassen|holdet|de\s+andre|resten)|'
    r'presentation\s+(?:to|for)\s+the\s+class|present\w*\s+(?:\w+\s+){0,3}to\s+(?:the\s+)?(?:class|others|rest)|'
    r'present\w*\s+(?:\w+\s+){0,3}(?:a|en)\s+(?:la\s+)?clase|expon\w*\s+(?:\w+\s+){0,3}(?:en|a)\s+(?:la\s+)?clase|'
    r'(?:fortæl\w*|tell)\s+(?:de\s+andre|klassen|holdet|the\s+class|the\s+others))\b')
# Telling, showing or going through something for an audience in the room.
_TO_CLASS = re.compile(
    r'(?i)\b(?:fortæl\w*|forklar\w*|vis\w*|gennemgå\w*|del\w*|tell|explain|show|share|go\s+through)\b[^.!?\n]{0,60}'
    r'\b(?:for|til|med|på|to|with)\s+(?:klassen|holdet|de\s+andre|resten\s+af\s+(?:klassen|holdet)|hinanden\s+i\s+plenum|the\s+class|the\s+others|the\s+rest)\b'
    r'|\b(?:i\s+plenum|på\s+klassen|for\s+klassen|in\s+class\s+discussion)\b[^.!?\n]{0,40}\b(?:fremlæg\w*|præsent\w*|gennemgå\w*|fortæl\w*)')

ORAL_INSTRUCTION = '''FREMLÆGGELSE FOR KLASSEN:
En opgave med class_presentation=true skal fremlægges mundtligt. Det gælder også, når konteksten
ellers tydeligt viser, at eleven skal fremlægge, præsentere eller holde oplæg for klassen, uanset
ordlyden. Skriv den som en mundtlig forklaring, eleven kan sige højt, altid med samme faste struktur:
1. En kort indledning på én til to sætninger.
2. Hvert punkt, læreren beder eleven forklare, som sin egen store overskrift i markdown ("## Punktet")
   i lærerens egen rækkefølge og med punktets egne ord; forklaringen står under overskriften:
   to til fire korte talesætninger og et konkret eksempel.
3. "## Afrunding" med én til to sætninger.
Simpelt, klart sprog og tydelig struktur går forud for længde; ingen lange afsnit.
presentation_format=powerpoint er elevens udtrykkelige krav om PowerPoint: presentations SKAL da
indeholde en færdig plan med opgavens source_id (ready=true): ét slide pr. punkt med punktet som
overskrift, korte stikord i body og den mundtlige forklaring i talernoterne, plus et titelslide og
et afrundingsslide. Ellers er svaret et Word-talepapir med samme struktur.
Findes presentation_only i konteksten, er elevens svar allerede gemt: lav kun planen ud fra previous_answer.'''


def is_class_presentation(text):
    """True when the task, in any wording, is presented orally to the class."""
    text = ' '.join(str(text or '').split())
    return bool(_PRESENTING.search(text) or _TO_CLASS.search(text))


# A sheet that only frames a presentation ("Fremlæggelse: En spansk virksomhed", 14.12.2026): it names what the
# presentation may cover ("I kan fx komme ind på: …"), how to present and the rules, but asks no question to write an
# answer to. Its points are the points the group goes through, not tasks: no task setup, nothing written by itself.
_BRIEF_HEADING = re.compile(r'(?i)^\s*(?:(?:mundtlig\s+)?(?:fremlæggelse|fremlæggelser|præsentation|oplæg|presentation|presentación|exposición)\b'
                            r'|(?:gruppe)?fremlæggelse\b)')
_BRIEF_FRAME = re.compile(r'(?i)\bvarer\s+(?:ca\.?\s*|cirka\s+|omkring\s+)?\d+(?:\s*[-–]\s*\d+)?\s*min|\b\d+(?:\s*[-–]\s*\d+)?\s*min(?:utter|\.)?\s+(?:pr\.?|per)\s+(?:gruppe|elev|person)'
                          r'|^\s*sådan\s+(?:præsenterer|fremlægger)\s+(?:i|du)\b|\bkomme\s+ind\s+på\s*:', re.M)
# Points to go through: "I kan fx komme ind på:", "Fremlæggelsen skal indeholde:", "I skal fortælle om:".
_POINTS_INTRO = re.compile(r'(?i)(?:\bkomme?\s+ind\s+på|\bskal\s+(?:indeholde|handle\s+om|have\s+med|fortælle\s+om|svare\s+på)|\bfortæl\w*\s+(?:fx\s+)?om'
                           r'|\bpunkter\b|\bthe\s+presentation\s+(?:should|must)\s+(?:include|cover)|\bshould\s+include)\b[^:\n]{0,40}:\s*$')
_EXTRA = re.compile(r'(?i)^\s*(?:ekstra(?:\s*[-–]?\s*udfordring|opgave)?|udfordring|for\s+(?:de|jer),?\s+der\s+vil|bonus|extra\s+challenge)\b')
# The sheet's other parts are its frame, never points: aim, how to present, AI rules, assessment, glossary.
_FRAME_HEADING = re.compile(r'(?i)^\s*(?:formål|mål(?:et)?|opgaven|sådan\s+\w+\s+(?:i|du)\b|brug\s+af\s+(?:ai|kunstig)|ai\b|gloser|ordliste|vendinger|'
                            r'bedømmelse|vurdering|kriterier|evaluering|tidsplan|praktisk|aflevering|om\s+virksomheden|produkter\s+og|markedsføring\s+og|'
                            r'\|?\s*under\s+middel|forløb\s*:)')
# Work to write down keeps a sheet a task: blanks to fill in, an answer to hand in, or questions to answer in writing.
_WRITTEN = re.compile(r'(?i)_{3,}|\.{6,}|…{2,}|\b(?:besvar\w*|aflever\w*|upload\w*|skriftlig\w*|udfyld\w*|skriv\s+(?:et|en|jeres|dine|dit)\s+(?:svar|tekst|essay|analyse|rapport))\b')
_LABEL_ONLY = re.compile(r'(?i)^(?:opgave|øvelse|del|task|exercise|tarea|ejercicio)\s*\d+[a-z]?\s*[:.]?$')
_BULLET = re.compile(r'^\s*(?:[•●▪◦‣\-–*]|\d+[.)])\s*')


def _brief_lines(text):
    return [_BULLET.sub('', line).strip() for line in str(text or '').replace('\r', '').splitlines()]


def presentation_brief(text):
    """The points of a sheet that only frames a presentation for the class, else None.

    {'title', 'points', 'extra': {'title', 'text', 'points'} or None}. It is a brief when it is presented to the class,
    names itself or its frame as a presentation (a heading, a time per group, "Sådan præsenterer I", "komme ind på:"),
    lists the points to go through, and asks for nothing written. A worksheet whose answers are presented keeps its
    questions as tasks."""
    text = str(text or '')
    if not is_class_presentation(text) or _WRITTEN.search(text):
        return None
    lines = _brief_lines(text)
    heading = next((line for line in lines[:8] if _BRIEF_HEADING.match(line) and len(line) <= 120), '')
    if not heading and not _BRIEF_FRAME.search(text):
        return None
    points, extra, current = [], None, None
    for line in lines:
        if not line or _LABEL_ONLY.match(line):
            continue  # "Opgave 2" alone is a number a reading gave the part, not a point
        if _EXTRA.match(line) and len(line) <= 120:
            extra = dict(title=line.rstrip(':'), text='', points=[])
            current = 'extra'
            continue
        if _FRAME_HEADING.match(line) and len(line) <= 120 and not line.endswith('?'):
            current = None
            continue
        if _POINTS_INTRO.search(line):
            current = 'points'
            continue
        if line.endswith(':') and current == 'points':
            current = None  # "Derudover er det krav at:": the sheet's rules start, the points end
            continue
        if current == 'points' and len(line) <= 200:
            points.append(line)
        elif current == 'extra' and len(line) <= 300:
            if not extra['text'] and not line.endswith('?') and len(line) > 60:
                extra['text'] = line.rstrip(':')
            else:
                extra['points'].append(line)
    if len(points) < 2:
        return None
    if extra and not (extra['text'] or extra['points']):
        extra = None
    heading = heading.rstrip(':').strip()
    topic = re.sub(r'(?i)^\s*(?:fremlæggelser?|præsentation|oplæg)\s*[:–-]\s*', '', heading).strip() if heading else ''
    return dict(title=heading or 'Fremlæggelse', topic=topic if topic != heading else '', points=points[:20], extra=extra)


def brief_text(brief):
    """The brief as plain text with its points, for a place that shows or reads one text (Træning's own tasks)."""
    text = ('Fremlæggelse for klassen. Der skal ikke skrives et svar.\n'
            'Det skal I komme igennem:\n' + '\n'.join('- ' + point for point in brief['points']))
    extra = brief.get('extra')
    if extra:
        text += '\n\n' + extra['title'] + ' (valgfri):' + ('\n' + extra['text'] if extra['text'] else '') + ''.join('\n- ' + point for point in extra['points'])
    return text


class PresentationFormats:
    """The student's chosen format per lesson task, Word unless PowerPoint was chosen; both files are kept."""

    def __init__(self, directory):
        self.file = Path(directory) / 'presentation-formats.json'
        self.lock = threading.Lock()
        self.data = load_json(self.file, {}, validator=lambda d: isinstance(d, dict) and all(v in FORMATS for v in d.values()))

    @staticmethod
    def key(module_key, task_key):
        return str(module_key) + '|' + str(task_key)

    def get(self, module_key, task_key):
        with self.lock:
            return self.data.get(self.key(module_key, task_key), 'word')

    def set(self, module_key, task_key, value):
        if value not in FORMATS:
            raise ValueError('Vælg Word eller PowerPoint.')
        with self.lock:
            self.data[self.key(module_key, task_key)] = value
            atomic_json(self.file, self.data)
        return value


def answer_sections(text):
    """(heading, explanation) for each "## " point of a written oral presentation."""
    sections=[]
    for block in re.split(r'(?m)^#{1,3}\s+', str(text or '')):
        lines=block.strip().splitlines()
        if not lines:
            continue
        heading=lines[0].strip().strip('*').strip()
        body=' '.join(' '.join(lines[1:]).split())
        if heading and body:
            sections.append((heading, body))
    return sections


def _short(text, limit):
    text=' '.join(str(text or '').split())
    return text if len(text)<=limit else text[:limit-1].rsplit(' ',1)[0].rstrip(',;:')+'…'


def _points(body, count=3, limit=110):
    sentences=[s.strip() for s in re.split(r'(?<=[.!?])\s+', body) if s.strip()]
    return [_short(s.rstrip('.'), limit) for s in sentences[:count]] or [_short(body, limit)]


def plan_from_answer(task, text):
    """A PowerPoint plan built from the written oral explanation, when the AI gave none.

    The talepapir's own structure carries over: a title slide, one slide per "## " point with
    short notes on it and the full explanation as speaker notes, and the closing words.
    """
    sections=answer_sections(text)
    if not sections:
        return None
    title=_short(task.get('display_title') or task.get('title') or 'Fremlæggelse', 90)
    intro=str(text).split('##',1)[0].strip()
    slides=[dict(title=title, body=_points(intro, 2) if intro else [], notes=intro[:5000], quote='', image_attachments=[], video_source_id='')]
    for heading, body in sections[:22]:
        slides.append(dict(title=_short(heading, 90), body=_points(body), notes=body[:5000], quote='', image_attachments=[], video_source_id=''))
    return dict(source_id=task.get('id'), ready=True, title=title, slides=slides)


def fit_plan(plan):
    """Keep a class-presentation plan inside the slide limits instead of failing: long lines are
    shortened (the full words stay in the speaker notes) and extra points go to a next slide."""
    if not isinstance(plan, dict) or not isinstance(plan.get('slides'), list):
        return plan
    slides=[]
    for slide in plan['slides']:
        if not isinstance(slide, dict):
            continue
        body=[str(p) for p in slide.get('body') or [] if str(p).strip()]
        title=_short(slide.get('title') or plan.get('title') or 'Fremlæggelse', 90)
        notes=str(slide.get('notes') or '')
        overflow=[p for p in body if len(p)>150]
        if overflow:
            notes=(notes+'\n\n'+'\n'.join(overflow)).strip()
        body=[_short(p, 150) for p in body]
        chunks=[body[i:i+4] for i in range(0, len(body), 4)] or [[]]
        for index, chunk in enumerate(chunks):
            while sum(map(len, chunk))>520:
                chunk=[_short(p, max(40, len(p)-40)) for p in chunk]
            slides.append(dict(slide, title=title if not index else _short(title+' (fortsat)', 90), body=chunk,
                               notes=notes[:5000] if not index else '', quote=slide.get('quote','') if not index else '',
                               image_attachments=slide.get('image_attachments',[]) if not index else [], video_source_id=slide.get('video_source_id','') if not index else ''))
    return dict(plan, slides=slides[:24])
