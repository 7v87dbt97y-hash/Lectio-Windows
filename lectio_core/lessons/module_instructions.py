"""Separate lesson agendas, concrete questions and material labels before task discovery."""
import copy
import re
import unicodedata
from lectio_core.lessons.module_groups import parse_module_groups
from lectio_core.tasks.bare_exercise_numbers import name_bare_exercises

MODULE_INSTRUCTION_VERSION=1
TASK_QUESTION_FIELDS=('question_scope','instruction_heading','question_heading','question_title_aliases','legacy_question_title')
MODULE_INSTRUCTION_RULE=(
    'Plan for modulet, dagsorden og program er undervisningskontekst, ikke spørgsmål. '
    'Besvar kun de konkrete tildelte opgaver. Nummerering under en plan gør ikke '
    'punkterne til opgaver. Brug afsnittet Opgaver/Spørgsmål og spørgsmålenes ordlyd; '
    'opfind ikke kildeanalyser eller andre leverancer ud fra planlagte aktiviteter. '
    'Undtagelse: et punkt i planen, der selv beder eleven undersøge noget eller stiller eleven et spørgsmål '
    '(fx »lille research om Tove Ditlevsen – hvad kan du finde ud af om hende?«), er en opgave og besvares. '
    'Gruppeinddelinger og elevnavne er organisering, ikke spørgsmål eller opgaver. '
    'Et punkt, der kun beder eleven høre, se eller læse noget (fx »Hør sangen "Hala Madrid"«), er en aktivitet, '
    'ikke en opgave: det får ingen overskrift og intet svar.')
_NUMBER=re.compile(r'^(\s*)(?:\d+[.)]|[a-zæøå][.)])\s+(.+)',re.I)
_PLAN=re.compile(r'^(?:modulplan|dagens\s+(?:plan|program)|plan(?:en)?(?:\s+for\s+(?:modul(?:et|er|erne)?|lektionen|timen|i dag))?|dagsorden|(?:program|progoram)(?:\s+for\s+\w+)?|agenda|lesson\s+(?:plan|agenda)|plan\s+(?:for\s+the\s+lesson|de\s+clase|del\s+módulo)|programa\s+de\s+la\s+clase)\s*:?$',re.I)
_TASKS=re.compile(r'^(?:(?:dagens|konkrete|følgende)\s+)?(?:(?:kilde|case|gruppe)?opgaver?(?:\s+til\s+.+)?|(?:arbejds|læse|del)?spørgsmål(?:\s+til\s+.+)?|øvelser|tasks?|exercises?|(?:comprehension\s+)?questions?|assignments?|preguntas|ejercicios)\s*:?$',re.I)
# "Opgave historiesyn" / "Opgave: Emnekort": a teacher's named task heading over its unnumbered prompts.
_NAMED_TASK=re.compile(r'^(?:opgave|øvelse|assignment|task|tarea)\s*[:–-]?\s+(?!(?:vedhæftet|vedlagt|attached|er|i|til|fra|på|findes|ligger|aflyst)\b)[a-zæøåéáíóúñ][\wæøåéáíóúñ-]*(?:\s+[\wæøåéáíóúñ-]+){0,2}\s*:?$',re.I)
_READING_HEADING=re.compile(r'^(?:lektier|læsning|forberedelse|homework|reading|lectura)\s*:?$',re.I)
_MATERIALS=re.compile(r'^(?:materialer|links|litteratur|materials|resources|materiales)\s*:?$',re.I)
_READING=re.compile(r'^(?:læse(?:r)?|læs|read|reading|leer|lee)\b',re.I)
# "What is a Mockumentary? (7 sider)" with its link on the next line: the title of a text to read, however it is worded.
_ASKING_TITLE=re.compile(r'^(?:hvad|hvem|hvor\w*|hvilk\w*|what|why|how|who|when|where|which|is|are|do|does|can)\b.*\(\s*(?:ca\.?\s*)?\d+\s*(?:sider?|pages?|s\.)\s*\)\s*[.:]?$',re.I)
_LINK_LINE=re.compile(r'^\s*(?:link\s*:?\s*)?\[?\s*https?://',re.I)
_DELIVERABLE=re.compile(r'\b(?:besvar|forklar|nævn|beskriv|noter\s+(?:mindst|ned|\d+|stikord)|analys[eé]r|diskut[eé]r|vurd[eé]r|beregn|oversæt|skriv|answer|explain|analyse|analyze|discuss|calculate|translate|write|complete|responde|explica|traduce|escribe)\b',re.I)
_ACTIVITY=re.compile(r'^(?:opsamling|introduktion|intro|pause|frikvarter|fremlæggelser|gennemgang|fælles\s+gennemgang|arbejde\s+med|recap|warm[ -]?up|break|introduction|review|repaso)\b',re.I)
_PROMPT=re.compile(r'^(?:find|beskriv|forklar|beregn|udregn|analys[eé]r|diskut[eé]r|tegn|overvej|vurd[eé]r|redegør|undersøg|sammenlign|skriv|besvar|angiv|bestem|opstil|udarbejd|oversæt|begrund|udfyld|hvad|hvor\w*|hvilk\w*|kan\b|på hvilken|explain|describe|calculate|analyse|analyze|discuss|draw|consider|compare|write|answer|what|why|how|where|when|which|who|complete|translate|identify|evaluate|explica|describe|calcula|compara|escribe|responde|contesta|traduce|completa|qué|cómo|cuál|por qué|dónde|quién)\b',re.I)
# "3) Hør sangen "Hala Madrid"" / "Se interviewet med Sergio": something to hear or watch, with nothing to write.
_LISTEN=re.compile(r'^(?:hør|lyt\s+til|listen\s+to|escucha(?:d|r|mos)?|oye|écoute[zr]?|hör\w*\s)\b',re.I)
_WATCH=re.compile(r'^(?:se|gense|watch|mira(?:d|r|mos)?|ve(?:d|r|mos)?|regarde[zr]?)\b(?=.{0,60}\b(?:video|vídeo|film|klip|clip|interview|entrevista|dokumentar|documental|documentary|udsendelse|afsnit|episode|trailer|reklame|película|youtube|tv)\w*)',re.I)
_MEDIA_PRODUCT=re.compile(r'\b(?:svar\w*|noter\w*|notér|notes?|opg\w*|spørgsmål\w*|øvelse\w*|exercises?|tasks?|questions?|preguntas|ejercicios|find|udfyld\w*|lav|resum\w*|referat\w*|summar\w*)\b',re.I)
_BOOK_REFERENCE=re.compile(r'\b(?:opg(?:ave(?:r)?)?\.?|case|exercise|task|ejercicio)\s+\d+(?:\.\d+)+',re.I)
# A plan item that is itself the student's task: "lille research om Tove Ditlevsen - hvad kan du finde ud af om hende?".
_PLAN_RESEARCH=re.compile(r'(?i)\b(?:research\w*|undersøg\w*|find\s+(?:ud\s+af|information|oplysninger)|søg\s+(?:efter|på|information)|investigat\w*|find\s+out)\b')
_ADDRESSED=re.compile(r'\b(?:du|dig|I|jer|you)\b')
_GENERIC_TITLE=re.compile(r'(?:modulets|lærerens|lektier)\s*[–-]?\s*spørgsmål|teacher.?s questions|module questions',re.I)


def plain(text):
    value=unicodedata.normalize('NFC',str(text or '')).strip().replace('**','')
    value=re.sub(r'^#{1,6}\s+','',value)
    match=_NUMBER.match(value)
    return ' '.join((match[2] if match else value).split()).casefold()


def is_material_label(text):
    return bool(_MATERIALS.fullmatch(text.strip()) or re.match(r'^.{3,180}\s+\|\s+.{3,100}$',text.strip())
                or re.fullmatch(r'(?i).{1,240}\.(?:docx?|pptx?|pdf|xlsx?|txt)',text.strip()))


def classify_module_text(value):
    """Keep exact lines and numbering; a section boundary resets the list's role."""
    role='unknown';rows=[];group_lines=set(parse_module_groups(value)['line_indexes'])
    raws=str(value or '').split('\n')
    for index,raw in enumerate(raws):
        if index in group_lines:
            role='unknown';rows.append(dict(text=raw,role='group',heading=True));continue
        text=unicodedata.normalize('NFC',raw.strip()).replace('**','')
        heading=re.sub(r'^#{1,6}\s+','',text)
        if _PLAN.fullmatch(heading):role='plan';rows.append(dict(text=raw,role=role,heading=True));continue
        if _TASKS.fullmatch(heading):role='tasks';rows.append(dict(text=raw,role=role,heading=True));continue
        if _NAMED_TASK.fullmatch(heading) and not re.search(r'\d',heading):role='tasks';rows.append(dict(text=raw,role=role,heading=True,named=True));continue
        if _READING_HEADING.fullmatch(heading):role='reading';rows.append(dict(text=raw,role=role,heading=True));continue
        match=_NUMBER.match(raw);bullet=re.match(r'^\s*[•●▪*-]\s+(.+)',raw)
        # "4. Vurdér hvilket historiesyn, der kommer til udtryk i udsendelsen Historiesyn | DEN LILLE HJÆLPER":
        # a point in the teacher's list that names a link is still that point, not the heading of a new material.
        linked_point=bool((match or bullet) and (role=='tasks' or _DELIVERABLE.search(match[2] if match else bullet[1])))
        if is_material_label(heading) and not linked_point:
            rows.append(dict(text=raw,role='material',heading=True));continue
        body=match[2] if match else bullet[1] if bullet else text
        practical=bool(re.match(r'(?i)^(?:medbring\w*|husk\s+(?:at\s+)?(?:medbringe|din|jeres)|(?:remember\s+to\s+)?bring\s+(?:your|the|a))\b',body)
                       and not _BOOK_REFERENCE.search(body) and not re.search(r'(?i)\b(?:besvar|løs|beregn|undersøg|analys[eé]r|oversæt|answer|solve|calculate|translate)\b',body))
        reading=bool(_READING.match(body) and not _DELIVERABLE.search(body) and '?' not in body)
        reading=reading or bool(_ASKING_TITLE.match(body) and _LINK_LINE.match(next((line for line in raws[index+1:] if line.strip()),'')))
        activity=bool(_ACTIVITY.match(body))
        # Hearing a song or watching a clip is done by the student; it is no question and gets no written answer.
        media=bool((_LISTEN.match(body) or _WATCH.match(body)) and '?' not in body and not _DELIVERABLE.search(body)
                   and not _MEDIA_PRODUCT.search(body) and not _BOOK_REFERENCE.search(body))
        # "2. Lav en poster med relevant information": a numbered product to make, unless it names a book exercise.
        prompt=bool(_PROMPT.match(body.lstrip('¿')) or ('?' in body and not reading)
                    or re.match(r'(?i)^lav(?:e)?\b',body) and not _BOOK_REFERENCE.search(body) and not re.search(r'(?i)\bopg(?:ave)?\.?\s*\d',body))
        # "1. lille research om Tove Ditlevsen - hvad kan du finde ud af om hende?" under Plan asks the student
        # to find something out: a task. "Læs digtet 2 og 2" and "fælles opsamling" stay the lesson's plan.
        plan_task=role=='plan' and not practical and not reading and not activity and not _BOOK_REFERENCE.search(body) and bool(
            _PLAN_RESEARCH.search(body) or ('?' in body and _ADDRESSED.search(body)))
        if plan_task:kind='question'
        elif role=='plan' or practical:kind='plan'
        elif reading:kind='reading'
        elif activity:kind='plan'
        elif media:kind='media'
        elif (prompt and (match or bullet or role=='tasks')) or (match and role=='tasks') or (match and re.search(r'_{2,}|\.{3,}',body)):kind='question'
        else:kind='context'
        rows.append(dict(text=raw,role=kind,heading=False,numbered=bool(match)))
    return rows


def names_a_page(line):
    """"1. Hvorfor brød krigen ud?" that is only a link is the title of a page to read; "3. Besvar spørgsmålene til kilde 31" still asks."""
    return '?' in line and not _DELIVERABLE.search(line)


def module_question_sections(value,titles=()):
    """Keep each teacher heading with its own questions, including restarted lists.

    titles: the lines that are only a link's title (module_text.link_title_lines)."""
    rows=classify_module_text(value);sections=[];topic='';heading='';lines=[];active=False
    def flush():
        nonlocal lines,active
        if lines:
            sections.append(dict(title=topic.split('|',1)[0].strip(),instruction_heading=topic,
                                 question_heading=heading,question_scope=plain(topic) if topic else '',
                                 text='\n'.join(lines).strip()))
        lines=[];active=False
    for index,row in enumerate(rows):
        role=row['role'];text=row['text'];clean=text.strip().replace('**','')
        if row.get('heading'):
            flush()
            if role=='material':topic=clean if '|' in clean else '';heading=''
            elif role=='tasks':
                heading=clean
                if row.get('named'):topic=clean.rstrip(':').strip()
            else:topic='';heading=''
            continue
        following=next((next_row for next_row in rows[index+1:] if next_row['text'].strip()),None)
        if role=='context' and clean and not row.get('numbered') and len(clean)<=180 and following and following.get('heading') and following['role']=='tasks':
            flush();topic=re.sub(r'^#{1,6}\s+','',clean);heading='';continue
        if role=='question' and text in titles and names_a_page(text):continue
        if role=='question':lines.append(text.rstrip());active=True
        elif role=='context' and active and clean:lines.append(text.rstrip())
        elif role in {'plan','reading','material','group'}:flush()
    flush()
    return sections


def heading_title(heading):
    """A task heading that says what the tasks are about names them: "Opgaver til udsendelsen:" → "Opgaver til udsendelsen".

    A bare "Opgaver:" or "Dagens spørgsmål:" says nothing more than the app's own label and gives ''.
    """
    text=re.sub(r'^#{1,6}\s+','',str(heading or '').replace('**','')).strip().rstrip(':').strip()
    if not text or len(text)>80 or re.fullmatch(r'(?i)(?:(?:dagens|konkrete|følgende)\s+)?[\wæøå-]+',text):return ''
    return text


def module_questions_text(value):
    return '\n'.join(section['text'] for section in module_question_sections(value))


# A plan item that only says the lesson's tasks are done ("- Opgaver", "Opgaverne"): the tasks are in the material.
_PLAN_TASKS=re.compile(r'^\s*(?:[•●▪*-]\s*|\d+[.)]\s*)?(?:opgaver(?:ne)?|øvelser(?:ne)?|arbejdsopgaver(?:ne)?|exercises|tasks|ejercicios|actividades)\s*:?\s*$',re.I)


def actionable_module_text(value):
    """Plans can name real book exercises or point at the material's tasks, but cannot become inline questions."""
    return '\n'.join(row['text'] for row in classify_module_text(value)
                     if row['role']!='group' and (row['role']!='plan' or _BOOK_REFERENCE.search(row['text']) or _PLAN_TASKS.match(row['text'])))


def actionable_payload(item):
    # "28.15 – sammen (TDC)" is read as "opgave 28.15 – sammen (TDC)" when the book lookup found it as an exercise.
    from lectio_core.tasks.numbers_in_book import with_book_numbers
    result=dict(with_book_numbers(item))
    for field in ('note','homework_text','other_text'):
        # "Vi retter 21.5 (Rema)" is read as "Vi retter opgave 21.5 (Rema)", so the line counts as naming a book exercise.
        if field in result:result[field]=actionable_module_text(name_bare_exercises(result[field]))
    return result


def inline_question_task(task):
    return not (task.get('source_file') or task.get('file')) and (task.get('task_kind')=='module_questions' or bool(_GENERIC_TITLE.search(task.get('title',''))))


def normalized_inline_task(task):
    if not inline_question_task(task) or not task.get('text'):return copy.deepcopy(task)
    rows=classify_module_text(task['text'])
    if not any(row['role'] in {'plan','group'} or (row.get('heading') and row['role']=='tasks') for row in rows):return copy.deepcopy(task)
    result=copy.deepcopy(task);result['text']=module_questions_text(task['text'])
    return result


def strip_module_plan_document(document,sections,question_texts,*,answer=False):
    """Repair old generated copies while retaining the complete originals in backup."""
    from docx.text.paragraph import Paragraph
    from docx.oxml.ns import qn
    from lectio_core.answers.question_formatting import question_key
    plan={plain(row['text']) for rows in sections for row in rows if row['role'] in {'plan','reading'} and row['text'].strip()}
    materials={plain(row['text']) for rows in sections for row in rows if row['role']=='material'}
    known={question_key(text) for text in question_texts};body=document.element.body;changed=0;had_plan=False
    def level(node):
        if node.tag!=qn('w:p'):return None
        match=re.fullmatch(r'Heading ([1-9])',Paragraph(node,document).style.name)
        return int(match[1]) if match else None
    remove_section=False;depth=1
    # The heading at the top is what the task is called ("Opgaver til udsendelsen", heading_title), not a label over the questions.
    title=next((p._p for p in document.paragraphs if p.text.strip()),None)
    for node in list(body):
        if node.tag==qn('w:sectPr'):continue
        paragraph=Paragraph(node,document) if node.tag==qn('w:p') else None
        text=paragraph.text if paragraph is not None else '';heading=level(node)
        if remove_section and heading is not None and heading<=depth:remove_section=False
        if text.strip() and plain(text) in plan:
            had_plan=True
            if answer and heading is not None:remove_section=True;depth=heading
            body.remove(node);changed+=1;continue
        if remove_section:body.remove(node);changed+=1
        elif not answer and (plain(text) in materials or _TASKS.fullmatch(text.strip()) and not (node is title and heading is not None)):
            body.remove(node);changed+=1
    if not had_plan:return changed
    if not answer:
        # Remove empty answer areas belonging to the discarded agenda, up to
        # the first retained real question, without removing learner text.
        for paragraph in list(document.paragraphs):
            if question_key(paragraph.text) in known:break
            if not paragraph.text.strip() and not paragraph._p.xpath('.//w:drawing|.//m:oMath'):
                body.remove(paragraph._p);changed+=1
    else:
        nodes=list(body)
        found=[(i,level(node)) for i,node in enumerate(nodes) if node.tag==qn('w:p')
               and question_key(Paragraph(node,document).text) in known]
        # Only scope a legacy answer when all current questions have exact
        # heading matches. Other generated sections remain in the backup.
        matched={question_key(Paragraph(nodes[i],document).text) for i,_ in found}
        if known and matched==known and all(depth is not None for _,depth in found):
            last,question_level=found[-1]
            end=next((i for i in range(last+1,len(nodes)) if level(nodes[i]) is not None and level(nodes[i])<question_level),None)
            if end is not None:
                for node in nodes[end:]:
                    if node.tag!=qn('w:sectPr'):body.remove(node);changed+=1
    return changed
