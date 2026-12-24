"""Keep timetable metadata and processing labels out of coursework documents."""
import re
import unicodedata

DOCUMENT_PRESENTATION_VERSION = 2
TEACHER_SHEET = 'lectio-teacher-sheet'
DOCUMENT_PRESENTATION_RULE = (
    'Dokumenter skal kun vise relevante opgavetitler, spørgsmål og fagligt indhold. '
    'Medtag aldrig modulnummer, skematid, hold, lærerinitialer eller lokale. '
    'Undlad standardtekster som Besvarelse og forklaringer, Opgavetekst og '
    'opdeling skal kontrolleres. Indsæt ikke hele opgaven som en ekstra blok før svaret. '
    'Skriv aldrig etiketter som Svar, Spørgsmål, Besvarelse, Answer eller Respuesta: spørgsmålet står med fed, og svaret står direkte under det.')

# A line that only says what the next text is. The student never wants these in an answer, in any of the app's languages.
_ANSWER_LABEL = r'(?:svar(?:et)?|besvarelse(?:n)?|spørgsmål(?:et|ene)?|answers?|questions?|respuestas?|preguntas?)'
_LABEL_LINE = re.compile(r'(?i)^\s*(?:#{1,6}\s+)?[*_]*\s*' + _ANSWER_LABEL + r'\s*:?\s*[*_]*\s*:?\s*$')
_LABEL_PREFIX = re.compile(r'(?i)^(\s*)(?:[*_]{2})?(?:svar(?:et)?|answer|respuesta)\s*:\s*(?:[*_]{2})?\s*(?=\S)')


def is_answer_label(text):
    return bool(_LABEL_LINE.match(str(text or '')))


def without_answer_labels(text):
    """An answer's text without "Svar", "Spørgsmål" and the like; "Svar: Prisen stiger." keeps its sentence."""
    lines = [_LABEL_PREFIX.sub(r'\1', line) for line in str(text or '').splitlines() if not _LABEL_LINE.match(line)]
    cleaned = re.sub(r'\n{3,}', '\n\n', '\n'.join(lines)).strip()
    return cleaned or str(text or '')

_TASK_TITLE = re.compile(r'^(?:opgave|case|task|exercise|ejercicio)\s+\d',re.I)
# The timetable's name of a module ("on 28/10 2. modul - 3I AF • lrab • 5.13 - …") or its bare number, never an answer that
# begins so: a time plan ("Modul 1: Vælg emne", "28/10 2. modul: Find kilder") or a sentence ("Modul 2 deles, så …").
_MODULE = re.compile(
    r'^(?:(?:(?:ma|ti|on|to|fr|lø|sø|man|tirs|ons|tors|fre|lør|søn)(?:dag)?\.?\s+)?'
    r'\d{1,2}[/.]\d{1,2}(?:[/.]\d{2,4})?\s+\d+\.?\s*modul(?=\s*$|\s*•|\s+[-–—]\s+(?:\d|\.\.\.))|'
    r'(?:modul|module)\s*(?:nr\.?\s*)?\d+(?=\s*$|\s*•))',re.I)
# The bare number is only the lesson's own at the top; further down it heads a part of a plan ("Modul 1", "Modul 2").
_MODULE_NUMBER = re.compile(r'\w+\s*(?:nr\.?\s*)?\d+\s*',re.I)


def _key(text):
    return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFC',str(text or '')).casefold()))


_LABELS={_key(text) for text in (
    'Besvarelse og forklaringer','Resumé og forklaringer',
    'Delvis besvarelse med manglende materiale','Opgavetekst',
    'Supplerende opgavetekst','Besvarelse – opdeling skal kontrolleres')}
_FALLBACK_START=_key('Opgavetekst')
_FALLBACK_END=_key('Besvarelse – opdeling skal kontrolleres')


def _module_aliases(titles):
    aliases=set()
    for title in titles:
        if not title:continue
        aliases.add(_key(title))
        if _MODULE.match(str(title).strip()):
            parts=re.split(r'\s+[–—-]\s+',str(title))
            if len(parts)>2:aliases.add(_key(parts[-1]))
    return aliases


def without_document_boilerplate(value,*,module_titles=()):
    lines=str(value or '').splitlines();aliases=_module_aliases(module_titles)
    plain=lambda line:re.sub(r'^\s*(?:#{1,6}\s+|[-*]\s+)','',line).replace('**','').strip()
    removed=set()
    for start,line in enumerate(lines):
        if _key(plain(line))!=_FALLBACK_START:continue
        end=next((i for i in range(start+1,len(lines)) if _key(plain(lines[i]))==_FALLBACK_END),None)
        if end is not None:removed.update(range(start,end+1))
    kept=[]
    for i,line in enumerate(lines):
        text=plain(line);key=_key(text)
        if i in removed or key in _LABELS:continue
        if _MODULE.match(text) and not (_MODULE_NUMBER.fullmatch(text) and any(line.strip() for line in kept)):continue
        if key in aliases and not _TASK_TITLE.match(text):continue
        kept.append(line)
    return '\n'.join(kept).strip()


def strip_document_boilerplate(document,*,module_titles=(),document_title=None,answer=False):
    """Remove exact generated blocks while retaining learner text, tables and numbering."""
    from docx.text.paragraph import Paragraph
    from docx.oxml.ns import qn
    body=document.element.body;changed=0;aliases=_module_aliases(module_titles)
    if answer:
        nodes=list(body);remove=set()
        for i,node in enumerate(nodes):
            if node.tag!=qn('w:p') or _key(Paragraph(node,document).text)!=_FALLBACK_START:continue
            end=next((j for j in range(i+1,len(nodes)) if nodes[j].tag==qn('w:p')
                      and _key(Paragraph(nodes[j],document).text)==_FALLBACK_END),None)
            if end is not None:remove.update(range(i,end+1))
        for i in sorted(remove,reverse=True):body.remove(nodes[i]);changed+=1
    # The labels go, except on a teacher's own sheet, whose headings are the teacher's.
    if answer and document.core_properties.category!=TEACHER_SHEET:
        for paragraph in list(document.paragraphs):
            if is_answer_label(paragraph.text) and not paragraph._p.xpath('.//w:drawing|.//m:oMath'):
                paragraph._p.getparent().remove(paragraph._p);changed+=1
    paragraphs=list(document.paragraphs)
    task_heading=next((p for p in paragraphs if p.style.name.startswith(('Heading','Title'))
                       and _TASK_TITLE.match(p.text.strip())),None)
    proper=str(document_title or '').strip()
    if not proper or _MODULE.match(proper) or (_key(proper) in aliases and not _TASK_TITLE.match(proper)):
        proper=task_heading.text.strip() if task_heading is not None else ''
    title=next((p for p in paragraphs if p.style.name=='Title'),None)
    if title is not None and proper and _key(title.text)!=_key(proper):
        if _key(title.text) in aliases or _MODULE.match(title.text.strip()):
            title.text=proper;document.core_properties.title=proper[:255];changed+=1
    leading=True
    for paragraph in list(document.paragraphs):
        text=paragraph.text.strip();key=_key(text);style=paragraph.style.name
        if key in _LABELS or _MODULE.match(text) and (leading or not _MODULE_NUMBER.fullmatch(text)) or (leading and style!='Title' and key in aliases and not _TASK_TITLE.match(text)):
            paragraph._p.getparent().remove(paragraph._p);changed+=1;continue
        if title is not None and paragraph is not title and style.startswith('Heading') and proper and key==_key(proper) and leading:
            paragraph._p.getparent().remove(paragraph._p);changed+=1;continue
        if text and style!='Title':leading=False
    return changed
