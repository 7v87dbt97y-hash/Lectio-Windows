"""Content-based discovery of teacher assignments, guides and supporting material."""
import hashlib
import re
import unicodedata
from functools import lru_cache
from lectio_core.lessons.module_instructions import module_question_sections
from lectio_core.tasks.problem_formulations import PROBLEM_SETUP_FIELDS,PROBLEM_SETUP_RULE,problem_setup_spec

MATERIAL_INSTRUCTION_VERSION=5
TASK_MATERIAL_FIELDS=('material_role','material_instruction_version','instruction_fingerprint','material_content_fingerprint','assignment_material_url','answer_heading_aliases','verified_excel_file','verified_excel_sheets','section_start','section_end','section_heading','section_titles','source_text_only','whole_document','slide_source_title','slide_page','task_parts',*PROBLEM_SETUP_FIELDS)
MATERIAL_INSTRUCTION_RULE=(
    'Læs de vedhæftede dokumenters opgaveformuleringer før arbejdet planlægges. '
    'Skeln mellem selve opgaven, metodevejledning og bilagsmateriale. '
    'En metodeguides generelle refleksionsspørgsmål er støtte til arbejdet, ikke en ekstra tildelt opgave. '
    'Filnavne alene er aldrig en opgaveformulering eller et færdigt opgaveark. '+PROBLEM_SETUP_RULE)
_PAGE=re.compile(r'^(?:side|page|página)\s+\d+\s*$',re.I)
_BOUNDARY=re.compile(r'^(?:materiale(?:r)?|bilagsmateriale|bilagsoversigt|litteratur|materials?|resources?|appendices|attachments?)\s*:?$|^(?:bilag|appendix|attachment|kilde|source)\s+\d+\b',re.I)
_DIRECTIVE=re.compile(r'\b(?:skal\s+(?:du|I)|(?:du|I)\s+skal)\s+(?:[\w-]+\s+){0,3}(?:opstille|formulere|udarbejde|udforme|udfylde|skrive|besvare|analysere|undersøge|sammenligne|beregne|præsentere|lave|løse)\b|\b(?:your\s+task\s+is\s+to|you\s+(?:must|are\s+asked\s+to|will))\s+(?:write|prepare|formulate|develop|complete|answer|analyse|analyze|investigate|compare|calculate|present)\b|\b(?:debes|tenéis\s+que)\s+(?:escribir|responder|analizar|comparar|formular|preparar)\b',re.I)
# "Din opgave er at …", "dit job er at finde …", "your job is to find …", "tu tarea es …": the teacher states the work.
_ASSIGNMENT_STATEMENT=re.compile(r"\b(?:jeres|din|dit|jer(?:es)?|your|the\s+students?'?s?)\s+(?:opgave|job|mission|task|assignment|challenge|udfordring)"
                                r"\s+(?:er|bliver|is|will\s+be)\s+(?:nu\s+|now\s+|simply\s+)?(?:at|to)\s+[a-zæøå]{2,}|\b(?:tu|vuestra)\s+(?:tarea|misión)\s+es\b",re.I)
_DELIVERABLE=re.compile(r'\b(?:make|create|prepare|design|produce)\s+(?:(?:a|an|the|your)\s+)?(?:power\s*point|presentation|advertisement|poster|report|essay)\b',re.I)
_BRIEF_PRODUCT=re.compile(r'(?im)^\s*(?:product|deliverable|output)\s*:\s*[^\n]{0,100}\b(?:advertisement|presentation|poster|report|essay|video|podcast)\b')
_BRIEF_ACTION=re.compile(r'(?im)^\s*(?:decide\s+on|choose\b|fill\s+in\b|have\s+a\s+clear\b|use\s+(?:ethos|pathos|logos)\b)')
# A fill-in worksheet: answer blanks ("Formopbygning: _____") under imperative lines
# ("Notér ...", "Argumentér ...") assigns work even without question marks.
_ANSWER_BLANK=re.compile(r'_{3,}|\.{6,}|…{2,}')
_IMPERATIVE_LINE=re.compile(r'(?im)^\s*(?:[-•*]\s*|\d+[.)]\s*)?(?:lyt|notér|noter|argumentér|argumenter|beskriv|forklar|udfyld|skriv|besvar|analysér|analyser|markér|marker|vælg|find|listen|note|describe|explain|fill|write|answer|complete|escucha|escribe|completa|responde)\b')
_GUIDE=re.compile(r'\b(?:liste\s+med\s+(?:nyttige\s+)?overvejelser|nyttige\s+(?:overvejelser|fagbegreber)|metodevejledning|tjekliste|skriveguide|writing\s+guide|reference\s+guide|analysis\s+guide|checklist|rubric|guía\s+(?:de|para))\b|\b(?:vejledning|guide|metode)\b.{0,100}\b(?:bruges|bruge|hjælp|støtte|use|help|support)\b',re.I|re.S)
# A document that calls itself a sheet to look things up in ("Opslagsark til Excel-opgaver om … TDC") is support for
# the lesson's exercises, not an exercise: its numbered steps ("3. Angiv celle: …") are a procedure, not questions.
_LOOKUP_SHEET=re.compile(r'(?i)\b(?:opslags?ark|opslagsværk|formel(?:samling|ark|oversigt)|huskeark|begrebsark|begrebsoversigt|cheat\s*sheet|reference\s+sheet|formula\s+sheet)\b')
# A document headed as a guide to writing a genre ("Guide til at skrive Synopsis i IØ")
# is method guidance even when it addresses the student ("Du skal lave en pæn struktur").
_WRITING_GUIDE=re.compile(r'^(?:guide|vejledning|skabelon)\s+(?:til|i|om)\s+(?:at\s+)?(?:skrive|lave|udarbejde|opbygge)\b|^skriveguide\b|^sådan\s+(?:skriver|laver|opbygger)\s+(?:du|i|man)\b|^how\s+to\s+write\b|^(?:a\s+)?guide\s+to\s+writing\b',re.I)
# "While reading" before a chapter: the lines under it are the student's task while reading the text that follows.
_READING_TASK_HEADING=re.compile(r'^(?:while|before|pre|after|post)[- ]?reading(?:\s+(?:tasks?|activities|exercises?|questions?))?\s*:?$|^reading\s+(?:tasks?|focus|questions?|activities)\s*:?$|^(?:mens|før|efter)\s+(?:du|i)\s+(?:læser|har\s+læst)\s*:?$|^(?:opgaver|øvelser)\s+(?:før|under|efter)\s+læsning(?:en)?\s*:?$|^læseopgaver?\s*:?$|^(?:mientras|antes\s+de|después\s+de)\s+leer\s*:?$',re.I)
_READING_ACTION=re.compile(r'^\s*(?:[-•*]\s*|\d+[.)]\s*)?(?:highlight|underline|mark|focus\s+on|note(?:\s+down)?|take\s+notes|make\s+notes|write\s+down|find|look\s+for|pay\s+attention|identify|list|answer|consider|think\s+about|keep\s+track|understreg|markér|marker|fokusér|fokuser|notér|noter|find|læg\s+mærke|skriv|besvar|subraya|marca|anota|fíjate|busca)\b',re.I)
# A prompt the student pastes into an AI tutor ("Du skal nu fungere som min … tutor … Din opgave er at
# guide mig"): it gives the AI its job, so its "Din opgave er …" and task numbers are not the student's assignment.
_AI_PROMPT=re.compile(r'^(?:du\s+(?:skal\s+(?:nu\s+)?)?(?:fungere|agere|optræde)\s+som\b'
                      r'|du\s+er\s+(?:nu\s+)?(?:en|min|vores)\b[^.\n]{0,80}\b(?:tutor|vejleder|assistent|chatbot|sparringspartner)\b'
                      r'|(?:please\s+)?act\s+as\b|you\s+are\s+(?:now\s+)?(?:a|an|my)\b[^.\n]{0,80}\b(?:tutor|assistant|chatbot|coach)\b)',re.I)
# Exam-style numbering: "1.1 (10 %) Redegør for …." or "2.3 Hvad er …?". A whole sentence, unlike a chapter heading such as "1.1 Analyser af markedet".
_NUMBERED_PROMPT=re.compile(r'(?im)^\s*\d+\.\d+\s*(?:(?P<weight>\(\s*\d+(?:[.,]\d+)?\s*%\s*\))\s*)?(?P<body>[^\n]{10,}[.?!])\s*$')
_PROMPT_START=re.compile(r'(?i)^(?:redegør|analys[eé]r|vurd[eé]r|diskut[eé]r|beregn|udregn|forklar|beskriv|undersøg|sammenlign|opstil|udarbejd|bestem|find|argumentér|argumenter|perspektivér|perspektiver|karakterisér|karakteriser|gør\s+rede|describe|analy[sz]e|discuss|explain|calculate|compare|assess|evaluate)\b')
_READING_TEXT_START=re.compile(r'^(?:chapter|kapitel|capítulo|part|del)\s+\w+|^\d{1,3}$',re.I)
_FILE=re.compile(r'^.{1,240}\.(?:docx?|pdf|pptx?|xlsx?|xlsm|txt|rtf|odt|csv|png|jpe?g|gif|webp)(?:\s*[·–—-]\s*[^\n]*)?$',re.I)
_INSTRUCTION_LABEL=re.compile(r'\b(?:læs\w*|besvar\w*|lav\w*|løs\w*|skriv\w*|beregn\w*|analys[eé]r\w*|undersøg\w*|forklar\w*|opg(?:ave[ rn]*)?\.?\s*\d+|case\s+\d+|read|write|answer|solve|calculate|analy[sz]e|explain|complete|lee|responde|escribe)\b',re.I)


def plain(value):
    return ' '.join(unicodedata.normalize('NFC',str(value or '')).split()).casefold()


def material_labels(item):
    return {plain(link.get('title')) for link in item.get('links',[]) if link.get('title')}


def filename_only_text(text,labels=()):
    lines=[line.strip().lstrip('•- ').strip() for line in str(text or '').splitlines() if line.strip()]
    return bool(lines) and all(_FILE.fullmatch(line) or re.fullmatch(r'https?://\S+',line)
                             or plain(line) in labels and not _INSTRUCTION_LABEL.search(line) for line in lines)


def module_instruction_text(item):
    """Remove attachment labels while preserving real teacher wording verbatim."""
    labels=material_labels(item)
    return '\n'.join(line for field in ('note','homework_text','other_text') for line in str(item.get(field) or '').splitlines()
                     if not filename_only_text(line,labels)).strip()


def book_reference_text(item,*,include_title=False,attachment_readings=False):
    """Printed page ranges in attachment citations are not local book assignments.

    With attachment_readings, a worksheet line that tells the student to read
    pages ("Læs … i »España en la calle« s. 6-11") counts as the teacher's own.
    """
    labels=material_labels(item);lines=[]
    if attachment_readings:
        for link in item.get('links',[]):
            if link.get('generated_book_source') or link.get('ibog_discovered_link'):continue
            for line in str(link.get('text') or '').splitlines():
                if re.match(r'(?i)^\s*(?:læs|genlæs|read|re-read)\b',line) and re.search(r'(?i)\b(?:s\.|side[rn]?|sider|pages?|p\.)\s*\d+',line):lines.append(line.strip())
    fields=('title','note','homework_text','other_text') if include_title else ('note','homework_text','other_text')
    for field in fields:
        for line in str(item.get(field) or '').splitlines():
            # "TIL OPGAVE 3: EMAIL" labels supporting links for an existing
            # assignment; it does not assign exercise 3 in every book below it.
            if re.match(r'(?i)^\s*(?:til\s+opgave|for\s+(?:assignment|task))\s+\d+(?:[.,][a-z0-9]+)*\s*(?::|$)',line):continue
            if filename_only_text(line,labels):
                # Retain a direct reading instruction that names a file, but
                # discard the teacher's actual attachment label itself.
                if plain(line) in labels or not re.match(r'(?i)^\s*(?:læs|besvar|read|answer)\b',line):continue
            lines.append(line)
    return '\n'.join(lines)


# A guide to a whole course: what the student reads and does over many lessons, not in this one.
_COURSE_GUIDE_NAME=re.compile(r'(?i)\b(?:elev|forløbs|kursus)vejledning\w*|\bforløbs(?:plan|beskrivelse|oversigt)\w*|'
    r'\b(?:undervisnings|studie|års|semester|læse|lektie|kursus)plan\w*|\bvejledning\s+til\s+(?:forløbet|grundforløbet|emnet)\b')
_PLAN_LINE=re.compile(r'(?im)^\s*(?:modul|moduler|lektion|uge|time|gang)\s*\d+(?:\s*(?:\+|og|-|–)\s*\d+)?\s*[:.)–-]')


# A file the teacher names as a task ("Opgave 1.1.docx", "Øvelse 3.pdf", "Arbejdsark – kap 2.docx") is the task itself,
# also when it holds only a table or questions to fill in and no "besvar"-sentence.
_TASK_NAME=re.compile(r'(?i)^(?:opgave(?:ark|sæt)?|opg|case|øvelse|exercise|task|worksheet|arbejdsark|aflevering)\b')


def named_task_file(title):
    name=re.sub(r'[_]+',' ',re.sub(r'(?i)\.(?:docx?|pdf|txt)$','',str(title or ''))).strip()
    return bool(_TASK_NAME.match(name))


def is_course_guide(title,text=''):
    """An elevvejledning, forløbsplan or the like: it is shown as a document, never read as this lesson's work.

    Known by its name, or by its content: a plan that lists what happens lesson by lesson
    ("Modul 1 + 2: …", "Uge 34: …").
    """
    lines=[line for line in str(text or '').splitlines() if line.strip()]
    if _COURSE_GUIDE_NAME.search(str(title or '')+'\n'+'\n'.join(lines[:6])):return True
    return len({m.group(0).strip().casefold() for m in _PLAN_LINE.finditer(str(text or ''))})>=4


@lru_cache(maxsize=1024)
def _document_plan(title,text):
    lines=[line.strip() for line in unicodedata.normalize('NFC',text).splitlines() if line.strip() and not _PAGE.fullmatch(line.strip())]
    boundary=next((index for index,line in enumerate(lines) if _BOUNDARY.match(line)),len(lines))
    preface='\n'.join(lines[:boundary])[:6000]
    flat=' '.join(preface.split());directive=_DIRECTIVE.search(flat) or _ASSIGNMENT_STATEMENT.search(flat) or _DELIVERABLE.search(flat)
    guide=_GUIDE.search(' '.join(lines[:12])[:2400])
    # Creative briefs often specify the product and several learner actions
    # without saying "your task is to". Neither a product label nor questions
    # in an ordinary marketing handout are enough on their own.
    brief=_BRIEF_PRODUCT.search(preface) if not guide and len(_BRIEF_ACTION.findall(preface))>=2 else None
    directive=directive or brief
    if any(_WRITING_GUIDE.match(re.sub(r'[_]+',' ',line)) for line in (title,*lines[:1])):return dict(role='guide')
    if any(_AI_PROMPT.match(line) for line in lines[:2]):return dict(role='material')
    if is_course_guide(title,text):return dict(role='guide')
    if directive and guide and re.search(r'\b(?:når|hvis|when|if)\s*$',flat[max(0,directive.start()-20):directive.start()],re.I):return dict(role='guide')
    # A lookup sheet with nothing to answer in it (no question, no blank to fill, no order to hand something in) is material.
    if (not directive and _LOOKUP_SHEET.search(title+'\n'+'\n'.join(lines[:3]))
            and not any(line.endswith('?') or _ANSWER_BLANK.search(line) for line in lines)):return dict(role='material')
    questions=module_question_sections(preface) if not directive and not guide else []
    reflection_label=re.compile(r'(?i)\b(?:refleksions(?:ark|skema)|reflection\s+(?:sheet|worksheet|form))\b')
    reflection=bool(not guide and reflection_label.search(title+'\n'+'\n'.join(lines[:6]))
                    and sum('?' in line for line in lines)>=2 and any('|' in line for line in lines))
    fill_in=not guide and sum(1 for line in lines if _ANSWER_BLANK.search(line))>=2 and bool(_IMPERATIVE_LINE.search('\n'.join(lines[:boundary])))
    numbered=not guide and _numbered_prompts(preface)>=2
    labelled=not guide and _labelled_tasks(text.splitlines(),lines[:boundary])
    worksheet=reflection or fill_in or numbered or labelled or bool(questions and (any(section['question_heading'] for section in questions)
                                 or sum(len(re.findall(r'^\s*(?:\d+|[a-zæøå])[.)]\s+',section['text'],re.M|re.I)) for section in questions)>=2))
    named=named_task_file(title) and not worksheet and not directive
    worksheet=worksheet or named
    reading=None if directive or worksheet or guide else _reading_task(title,lines)
    if reading:return reading
    if directive or worksheet:
        first=lines[0] if lines else '';wordless=not re.search(r'[^\W\d_]{2}',first)  # A stray "." or a line number "1." is no name.
        heading=first if not wordless and len(first)<=160 and not _DIRECTIVE.search(first) else re.sub(r'\.(?:docx?|pdf|txt)$','',title,flags=re.I)
        if brief or named and ('|' in first or len(first)>80):heading=re.sub(r'\.(?:docx?|pdf|txt)$','',title,flags=re.I)
        if reflection:heading=next((line for line in lines[:6] if reflection_label.search(line)),re.sub(r'\.(?:docx?|pdf|txt)$','',title,flags=re.I))
        instructions=('\n'.join(lines[:boundary]) if boundary<len(lines) else text) if worksheet else ('\n'.join(lines[1:boundary]) if heading==first or wordless else preface)
        setup=problem_setup_spec(dict(text=instructions))
        policy='\n'+repr(sorted(setup.items())) if setup else ''
        return dict(role='assignment',title=heading,text=instructions.strip(),has_supporting_material=boundary<len(lines),
                    fingerprint=hashlib.sha256((str(MATERIAL_INSTRUCTION_VERSION)+'\n'+instructions.strip()+policy).encode()).hexdigest(),**setup)
    if guide:return dict(role='guide')
    return dict(role='material')


# A labelled task ("Opgave 1: De store blokdannelser") with an order right under it ("Definer følgende begreber").
_TASK_LABEL=re.compile(r'(?i)^(?:opgave|øvelse|delopgave|task|exercise|activity|tarea|actividad|ejercicio)\s*\d+[a-z]?\s*(?:[:.)–—-]|$)')
# Orders not already in _IMPERATIVE_LINE or _PROMPT_START.
_TASK_ORDER=re.compile(r'(?i)^(?:[-•*]\s*|\d+[.)]\s*)?(?:defin[eé]r|define|nævn|giv|lav|læs|investigate|list|read|lee|busca)\b')
_EMPTY_CELLS=re.compile(r'^[\s|]+$')


def _labelled_tasks(raw_lines,lines):
    """Labelled tasks with an order under them; a worksheet when there are two, or one with cells left empty to fill in."""
    order=lambda line:bool(_TASK_ORDER.match(line) or _IMPERATIVE_LINE.match(line) or _PROMPT_START.match(line))
    count=0
    for index,line in enumerate(lines):
        label=_TASK_LABEL.match(line)
        if label and any(order(candidate) for candidate in [line[label.end():].strip(),*lines[index+1:index+4]]):
            count+=1
            if count>=2:return True
    return count==1 and sum(1 for line in raw_lines if '|' in line and _EMPTY_CELLS.match(line))>=2


# A shared heading over a document's tasks ("Opgaver" after the text the tasks belong to).
_TASKS_HEADING=re.compile(r'(?i)^(?:opgaver|øvelser|arbejdsopgaver|exercises|tasks|activities|ejercicios|actividades|tareas)\s*:?$')
# The teacher points at tasks without numbers ("- Opgaver", "Lav opgaverne"); "Opgaver 3.2-3.4" names book exercises instead.
_GENERIC_TASKS=re.compile(r'(?i)\b(?:opgaver(?:ne)?|øvelser(?:ne)?|arbejdsopgaver(?:ne)?|exercises|tasks|ejercicios|actividades)\b(?!\s*(?:nr\.?\s*)?\d)')
# Work done by talking or practising: reading aloud to a partner, guessing in turns, practising words.
_ORAL_WORK=re.compile(r'(?i)\b(?:mundtlig\w*|højt|op\s+på\s+skift|på\s+skift|læs\w*\s+(?:\w+\s+){0,4}op\b|tal(?:e|er)?\s+(?:med|om|sammen)|snak\w*|'
                      r'gå\s+sammen|sidemakker\w*|makker\w*|klassekammerat\w*|parvis|to\s+og\s+to|gæt\w*|øv(?:e|er|es|ede|et)?\b|'
                      r'aloud|out\s+loud|talk\w*|speak\w*|orally|in\s+pairs|partner|classmates?|practi[cs]e\w*|'
                      r'practica\w*|habla\w*|en\s+parejas?|compañer[oa]s?|oralmente|en\s+voz\s+alta)')
# Said in so many words: the work is spoken, not written.
_SAID_ORAL=re.compile(r'(?i)\b(?:mundtlig\w*|højt|aloud|out\s+loud|orally|oralmente|en\s+voz\s+alta)\b')
# Orders that ask for something written (or matched, filled in, translated) on the sheet.
_WRITTEN_WORK=re.compile(r'(?i)\b(?:skriv\w*|noter\w*|notér|besvar\w*|udfyld\w*|forbind\w*|oversæt\w*|beregn\w*|redegør\w*|analys[eé]r\w*|forklar\w*|'
                         r'beskriv\w*|indsæt\w*|markér|marker|understreg\w*|omskriv\w*|bøj\w*|udarbejd\w*|opstil\w*|definer\w*|definér|'
                         r'write|answer|fill\s+in|complete|translate|match|explain|describe|define|'
                         r'escrib\w*|complet[ae]\w*|respond\w*|contest[ae]\w*|traduc\w*|relaciona\w*|explica\w*|describ\w*)\b')
_STRICTLY_WRITTEN=re.compile(r'(?i)\b(?:skriv\w*|noter\w*|notér|udfyld\w*|write|fill\s+in|escrib\w*)\b')
# Room left for an answer: a table row that is empty or ends in an empty cell.
_ANSWER_ROOM=re.compile(r'^[\s|]*\|[\s|]*$|^[^|\n]+(?:\|[^|\n]*)*\|\s*$')
# "Opgave 1: Practica palabrasI denne øvelse skal du …": a label line run together with the instruction under it.
_RUN_IN=re.compile(r'(?<=[a-zæøåáéíóúñ])(?=[A-ZÆØÅ][a-zæøå]*\s(?:\S+\s+){3})')


def task_part_mode(lines):
    """'oral' for a task that is only spoken or practised, 'mixed' for one with a spoken part too, else 'written'.

    A task is oral only when it asks for nothing written and leaves no room to write in: "Gå sammen to og to
    og besvar spørgsmålene" or a table with empty cells to fill in keeps it written.
    """
    lines=[line.strip() for line in lines if line.strip()]
    if not lines:return 'written'
    room=any(('|' in line and _ANSWER_ROOM.match(line)) or _ANSWER_BLANK.search(line) for line in lines)
    # Orders stand in sentences; a word list's short entries ("relaciones familiares", "describir") are not orders.
    label=_TASK_LABEL.match(lines[0])
    prose=[lines[0][label.end():] if label else lines[0]]+[line for line in lines[1:] if '|' not in line and len(line.split())>=4]
    words='\n'.join(prose)
    oral=bool(_ORAL_WORK.search(words))
    if _SAID_ORAL.search(words) and not room and not _STRICTLY_WRITTEN.search(words):return 'oral'
    written=room or bool(_WRITTEN_WORK.search(words))
    if oral and not written:return 'oral'
    return 'mixed' if oral else 'written'


def _label_lines(lines):
    return [index for index,line in enumerate(lines) if '|' not in line and _TASK_LABEL.match(line.strip())
            and len(_RUN_IN.split(line.strip(),maxsplit=1)[0])<=160]


def task_parts(text):
    """The labelled tasks of a sheet ("Opgave 1: Practica palabras", "Opgave 2", …), each with how it is done.

    [{'title','mode'}] in the sheet's order, or [] when the text has fewer than two labelled tasks.
    """
    lines=unicodedata.normalize('NFC',str(text or '')).splitlines()
    starts=_label_lines(lines)
    if len(starts)<2:return []
    parts=[]
    for position,start in enumerate(starts):
        end=starts[position+1] if position+1<len(starts) else len(lines)
        head=_RUN_IN.split(lines[start].strip(),maxsplit=1)
        body=[*head,*lines[start+1:end]]
        parts.append(dict(title=head[0].strip(),mode=task_part_mode(body)))
    return parts


def task_section(text):
    """A document's own task section after its text: the "Opgaver" heading (or the first "Opgave 1") to the end.

    {'heading','text'} with the section's original lines, or None. It needs a shared heading over at least
    one labelled task, or at least two labelled tasks; "Opgave 1 for de allierede var …" in a sentence is no task.
    """
    lines=unicodedata.normalize('NFC',str(text or '')).splitlines()
    labels=_label_lines(lines)
    if not labels:return None
    first=labels[0]
    before=next((index for index in range(first-1,-1,-1) if lines[index].strip()),None)
    heading=before if before is not None and _TASKS_HEADING.match(lines[before].strip()) else None
    if heading is None and len(labels)<2:return None
    start=first if heading is None else heading
    end=next((index for index in range(first+1,len(lines)) if _BOUNDARY.match(lines[index].strip())),len(lines))
    section='\n'.join(lines[start:end]).strip()
    return dict(heading=lines[heading].strip() if heading is not None else '',text=section) if section else None


def generic_task_reference(text):
    """True when the teacher's text points at tasks without numbers ("- Opgaver", "Lav opgaverne")."""
    return bool(_GENERIC_TASKS.search(str(text or '')))


def oral_task_rule(parts):
    """How the answer treats a sheet's spoken tasks, or '' when every task is written."""
    oral=[part['title'] for part in parts if part.get('mode')=='oral']
    mixed=[part['title'] for part in parts if part.get('mode')=='mixed']
    rules=[]
    if oral:
        rules.append('Mundtlige opgaver ('+', '.join(oral)+') øves eller tales kun: skriv intet svar og ingen overskrift til dem, og lad dem stå urørt i arket.')
    if mixed:
        rules.append('I '+', '.join(mixed)+' besvares kun den skriftlige del i lærerens egne felter; den del, der foregår mundtligt (fx læse op for en makker, tale eller gætte på skift), besvares ikke.')
    return ('Sådan besvares opgaverne: '+' '.join(rules)) if rules else ''


def _numbered_prompts(text):
    return sum(1 for match in _NUMBERED_PROMPT.finditer(text) if match['weight'] or match['body'].endswith('?') or _PROMPT_START.match(match['body']))


def _reading_task(title,lines):
    """A reading exercise placed above the text it belongs to ("While reading" + Highlight/Focus on …)."""
    start=next((index for index,line in enumerate(lines[:8]) if _READING_TASK_HEADING.match(line)),None)
    if start is None:return None
    body=[]
    for line in lines[start+1:start+16]:
        if _READING_TASK_HEADING.match(line):body.append(line);continue
        if _READING_TEXT_START.match(line) or len(line)>320:break
        body.append(line)
    if not any(_READING_ACTION.match(line) for line in body):return None
    document=re.sub(r'\.(?:docx?|pdf|txt)$','',title,flags=re.I).strip()
    source=lines[0] if start>0 and len(lines[0])<=160 else document
    instructions='\n'.join([lines[start],*body])
    text=instructions+('\n\nTeksten, opgaven hører til ('+source+'), står i samme dokument lige efter.' if len(lines)>start+1+len(body) else '')
    return dict(role='assignment',title=lines[start]+(' – '+source if source else ''),text=text,has_supporting_material=len(lines)>start+1+len(body),
                fingerprint=hashlib.sha256((str(MATERIAL_INSTRUCTION_VERSION)+'\n'+text).encode()).hexdigest(),reading_task=True)


# What a slide or picture says when it gives work: the same words as in a lesson's own text.
_IMAGE_COMMAND=re.compile(r'(?i)^(?:answer|analy[sz]e|discuss|account\s+for|explain|describe|compare|comment\s+on|write|complete|translate|solve|calculate'
                          r'|besvar|analys[eé]r|diskut[eé]r|redegør|forklar|beskriv|vurd[eé]r|sammenlign|kommenter|skriv|udfyld|oversæt|løs|beregn|udarbejd|opstil'
                          r'|responde|contesta|analiza|explica|describe|compara|escribe|completa|traduce)\b')
_IMAGE_BULLET=re.compile(r'^\s*(?:[-•●▪*·]\s*|(?:\d+|[a-zæøå])[.)]\s+)',re.I)


def image_task(text):
    """The work a picture gives, read from its own words: {'title','questions'}, or None for a group list, a timetable or a title slide."""
    from lectio_core.lessons.module_instructions import _PLAN,_READING
    from lectio_core.answers.question_formatting import is_question_prompt
    lines=[line.strip() for line in unicodedata.normalize('NFC',str(text or '')).splitlines() if line.strip() and not _PAGE.fullmatch(line.strip())]
    if not lines or any(_PLAN.fullmatch(line.rstrip(':')) for line in lines):return None
    rows=[]
    for line in lines:
        clean=_IMAGE_BULLET.sub('',line).strip()
        starts=bool(_IMAGE_BULLET.match(line) or _IMAGE_COMMAND.match(clean) or is_question_prompt(clean))
        # The text recognition breaks a long sentence over lines: a line in the middle of a sentence belongs to the one above.
        if rows and not starts and rows[-1][-1] not in '.?!:':rows[-1]+=' '+clean
        else:rows.append(clean)
    prompts=[row for row in rows if not _READING.match(row) and (row.endswith('?') or _IMAGE_COMMAND.match(row) or is_question_prompt(row))]
    if not prompts:return None
    commands=[row for row in prompts if _IMAGE_COMMAND.match(row) and len(row.split())>=3]
    if len(prompts)<2 and not commands:return None
    first=commands[0] if commands else prompts[0]
    title=first.rstrip(':. ')
    if title.isupper():title=title.capitalize()
    return dict(title=title,questions=rows)


def document_assignment_plan(link):
    if link.get('preview_image') and not link.get('error'):
        task=image_task(link.get('text'))
        if task:
            text='\n'.join(task['questions'])
            return dict(role='assignment',title=task['title'],text=text,has_supporting_material=False,from_image=True,
                        fingerprint=hashlib.sha256((str(MATERIAL_INSTRUCTION_VERSION)+'\n'+text).encode()).hexdigest())
    if not link.get('preview_image') and not re.search(r'\.(?:docx?|pdf|txt)(?:$|[?\s])',str(link.get('title',''))+' '+str(link.get('url','')),re.I):return dict(role='material')
    if link.get('error') or not str(link.get('text','')).strip():return dict(role='unreadable')
    return dict(_document_plan(str(link.get('title','')),str(link['text'])))


# A Word reading lesson: a text the student reads (a short story, an article, a chapter), not a worksheet or a guide.
# It gets a short "Opsummering" under its card, like a lesson PDF.
READING_SUMMARY_MIN_WORDS=120


# A file named as work or help for work is not a text to read, even when its wording looks like ordinary prose.
_NOT_READING_TITLE=re.compile(r'spørgsmål|question|work\s*sheet|arbejdsark|opgave|øvelse|aflevering|rettevejledning|løsning|skema|forside'
                              r'|eksemp|gruppearbejde|answer|procesark|refleksion|prompt|promt|oversigt|logbog|udsagn|fremlæggelse|projekt'
                              r'|assignment|exercise|tasks?\b|quiz|\btest|vejledning|guide|mindstekrav|repetition|hjælpemidler',re.I)


# "Lektie: Læs "Fattigliv" færdig - vi arbejder med …": what the teacher asks to be read, up to the next clause.
_READ_INSTRUCTION=re.compile(r'(?i)^\s*(?:lektie\s*:\s*)?læs\b(.*?)(?:\s[-–—]\s|[.;!?]\s|$)')


def _reading_name(link):
    """The document's own name for the title rule, not the teacher's free link title.

    "Lektie: Læs "Fattigliv" af Herman Bang færdig - vi arbejder med arbejdsspørgsmålene på klassen" links
    ".../Fattigliv%20af%20Herman%20Bang%201880.docx": the questions are the lesson's work, the file is the text.
    Without a file name in the link, only the part after "Læs" names the document.
    """
    from urllib.parse import unquote,urlparse
    title=str(link.get('title') or '')
    if re.search(r'\.docx?$',title,re.I):return title
    served=unquote(urlparse(str(link.get('url') or '')).path).rsplit('/',1)[-1]
    if re.search(r'\.docx?$',served,re.I):return served
    asked=_READ_INSTRUCTION.match(title)
    return asked.group(1) if asked else title


@lru_cache(maxsize=1024)
def _is_reading_text(title,text,name=None):
    words=len(text.split())
    if words<READING_SUMMARY_MIN_WORDS or _NOT_READING_TITLE.search(unicodedata.normalize('NFC',title if name is None else name)):return False
    # A page of questions is a worksheet, whatever it is called. A story's lines of dialogue ("– Hvad vil du?") do not count.
    questions=[line for line in map(str.strip,text.splitlines()) if line.endswith('?') and not re.match(r'[–—\-»«“”"\']',line)]
    if len(questions)>=3 and sum(len(line.split()) for line in questions)>=words*0.3:return False
    plan=_document_plan(title,text)
    # "While reading: highlight …" above the text it belongs to is still a text to read.
    return plan['role']=='material' or bool(plan.get('reading_task') and plan['has_supporting_material'])


def is_word_reading(link):
    """True for a downloaded Word document that is a text to read in the lesson."""
    if not isinstance(link,dict) or link.get('error') or link.get('test') or link.get('exam') or link.get('preview_image') or link.get('generated_book_source'):return False
    if not any(re.search(r'\.docx?$',str(link.get(key) or ''),re.I) for key in ('source_file','title')):return False
    # The same text key as document_assignment_plan, so both share _document_plan's cache.
    text=str(link.get('text') or '')
    return bool(text.strip()) and _is_reading_text(str(link.get('title') or ''),text,_reading_name(link))
