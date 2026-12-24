"""Shared typography for question prompts, separate from their answers and context."""
from __future__ import annotations

from io import BytesIO
import hashlib
import os
from pathlib import Path
import re
import stat
import tempfile
import unicodedata
import zipfile

from lectio_core.foundation.archives import checked_office_zip

QUESTION_FORMAT_VERSION = 11
QUESTION_FORMAT_RULE = (
    'Skriv selve spørgsmålene og delspørgsmålenes overskrifter med fed skrift. '
    'Svar, forklaringer og den øvrige opgavetekst skrives med normal skrift. '
    'Bevar spørgsmålenes ordlyd og nummerering i alle fag.')

# "1.", "a)", "Spørgsmål 2:" and the exam set's "1.1 (10 %)" or "1.1".
_LABEL = re.compile(r'^(?:(?:spørgsmål|question|pregunta)\s+)?(?:\d+\.\d+(?:\.\d+)*\s*(?:\(\s*\d+(?:[.,]\d+)?\s*%\s*\)\s*)?|(?:\d+(?:\.\d+)*|[a-zæøå])[.):]\s*)', re.I)
_PROMPT = re.compile(
    r'^(?:beregn|udregn|aflæs|forklar|redegør|analys[eé]r|diskut[eé]r|vurd[eé]r|'
    r'sammenlign|begrund|opstil|udarbejd|beskriv|find|bestem|tegn|vis|løs|besvar|'
    r'undersøg|oversæt|angiv|læs|genlæs|skriv|udfyld|giv|karakteris[eé]r|nævn|fortæl|perspektiv[eé]r|tolk|argument[eé]r|dokument[eé]r|kommenter|overvej|opsummer|definer|hvilke[nt]?|hvad|hvorfor|hvordan|hvor|'
    r'hvornår|hvem|explain|analyse|analyze|discuss|describe|compare|calculate|'
    r'translate|identify|evaluate|determine|write|answer|complete|read|give|what|why|'
    r'how|where|when|who|which|explica|describe|traduce|compara|calcula|escribe|'
    r'contesta|responde|completa|lee|qué|por qué|cómo|cuál(?:es)?|dónde|quién(?:es)?|'
    r'cuándo|cuánt[oa]s?|da\s+dos\s+ejemplos)\b', re.I)
# The heading over a list of questions, also with the book's own number: "Arbejdsspørgsmål 1.2", "Spørgsmål 3:".
_SECTION = re.compile(r'^(?:spørgsmål|arbejdsspørgsmål|delspørgsmål|opgaver|questions|'
                      r'comprehension questions|tasks|exercises|preguntas|ejercicios)(?:\s+\d+(?:\.\d+)*)?\s*:?$', re.I)


def question_key(text):
    value=unicodedata.normalize('NFC',str(text or '')).strip()
    value=re.sub(r'^#{1,6}\s+', '', value).replace('**','')
    value=_LABEL.sub('',value).lstrip('¿¡')
    return ' '.join(value.split()).casefold()


def is_question_prompt(text):
    if _PROMPT.match(question_key(text)):return True
    # A line framed by Spanish question marks ("¿Cuánto cuesta …?", "¿Crees que …?") is a question
    # whatever word it opens with; a word list cannot know every verb.
    value=_LABEL.sub('',re.sub(r'^#{1,6}\s+','',unicodedata.normalize('NFC',str(text or '')).strip()).replace('**',''))
    return value.startswith('¿') and value.rstrip().endswith('?') and len(value)<=300


# Words that ask the student for something ("Hvad …", "Notér …", "Giv et eksempel …", "Beregn …", "Explica …"),
# never the words of an instruction about the sheet ("Læs …", "Besvar spørgsmålene …", "Udfyld …").
_ASKS = re.compile(
    r'^(?:find|forklar|beskriv|sammenlign|undersøg|vurd[eé]r|analys[eé]r|diskut[eé]r|redegør|giv|lav|skriv|not[eé]r|'
    r'nævn|hvad|hvem|hvordan|hvorfor|hvilke[nt]?|hvor|hvornår|beregn|udregn|aflæs|begrund|opstil|udarbejd|bestem|angiv|'
    r'karakteris[eé]r|fortæl|perspektiv[eé]r|tolk|argument[eé]r|kommenter|kommentér|overvej|opsummer|definer|'
    r'gør\s+rede|udred|uddyb|diskuter|vis|tegn|opstil|'
    r'explain|describe|compare|identify|discuss|analy[sz]e|evaluate|assess|outline|account\s+for|summari[sz]e|'
    r'calculate|justify|what|why|how|where|when|who|which|'
    r'explica|compara|escribe|describe|analiza|comenta|justifica|calcula|'
    r'qué|por qué|cómo|cuál(?:es)?|dónde|quién(?:es)?|cuándo|cuánt[oa]s?|da\s+(?:\w+\s+)?ejemplos?|'
    r'erkläre|erklären\s+sie|beschreibe|vergleiche|analysiere|diskutiere|begründe|was|warum|wie|welche[rsnm]?|wer|wo|wann|'
    r'explique[zr]?|décri[st]|décrivez|analyse[zr]?|compare[zr]?|pourquoi|comment|quel(?:le)?s?)\b', re.I)
# What a question is not, however it ends: the case text, a quote, a source line or a table of figures.
# "I 2020 blev samarbejdet udvidet …" (a long paragraph that may hold a "?"), "»Hvad gør vi nu?« spurgte han.",
# "Finans.dk: Eksperter: Lego er nødt til at tæmme den kinesiske drage. 17.01.2018", "2019 | 2020 | 2021".
_QUOTE_START = re.compile(r'^[«»"“”„‘’\'‹›]')
_SOURCE_LINE = re.compile(r'(?i)(?:^[\w.-]+\.(?:dk|com|org|net|no|se|de|es|fr|uk|eu|io)\b|(?:^|\s)(?:kilde|source|fuente|quelle)\s*:|'
                          r'\b\d{1,2}[./-]\d{1,2}[./-](?:\d{2}|\d{4})\s*$|\bhttps?://)')
_SENTENCE_END = re.compile(r'[.!?]["”’»)\]]*\s+(?=[A-ZÆØÅ¿¡"“„«])')


# "Opgave 2:", "Task 3.", "Ejercicio 4" before the question; the task's own title ("Opgave 21.7: Lego …") has no sign.
_TASK_LABEL = re.compile(r'(?i)^(?:opgave|delopgave|øvelse|task|exercise|ejercicio|aufgabe|exercice)\s+\d+[a-z]?(?:\.\d+)*\s*[.):]?\s+')
# A typed label: "1.", "2)", "1.2", "a)" (never "l. 8-55", a line reference, or "1994 var …", a year).
# A textbook's capital letter counts too ("A. Beregn …", "D. Forklar …"), never a capital that opens a name ("A.P. Møller").
_TYPED_LABEL = re.compile(r'^\s*(?:\d{1,2}(?:\.\d+)*[.)]|\d+(?:\.\d+)+|[a-zæøå][.)]|[A-ZÆØÅ][.)](?![A-ZÆØÅ]\.))\s')


def has_label(text):
    """The line carries a number or letter of its own: "1. …", "a) …", "Opgave 2: …", "Spørgsmål 3: …"."""
    value=' '.join(unicodedata.normalize('NFC',str(text or '')).split()).replace('**','')
    return bool(_TYPED_LABEL.match(value) or _TASK_LABEL.match(value) or re.match(r'(?i)^(?:spørgsmål|question|pregunta)\s+\d',value))


def _source_text(value, plain, labelled):
    """The line is material to read, not a question to the student (see _QUOTE_START, _SOURCE_LINE)."""
    if _WEIGHTED.match(value):return False
    words=len(plain.split())
    # A case paragraph: several sentences of prose. A listed question is short, a stray "?" in prose is no sign.
    if words>60 and len(_SENTENCE_END.findall(plain))>=2:return True
    if words>90:return True
    if not labelled and (_QUOTE_START.match(plain) or _SOURCE_LINE.search(plain)):return True
    letters=sum(ch.isalpha() for ch in plain);figures=sum(ch.isdigit() for ch in plain)
    return figures>=4 and figures>letters
# "?" at the end, also before a closing quote or bracket: 'Hvad menes med ”sultens tilberedningssted”?'.
_ENDS_ASKING = re.compile(r'\?[\s"”“’‘\'»«)\]]*$')
# An exam question with its weight: "1.1 (10 %) Redegør for udviklingen."
_WEIGHTED = re.compile(r'^\d+(?:\.\d+)+\s*\(\s*\d+(?:[.,]\d+)?\s*%\s*\)')
# A line about how to work with the sheet: "Besvar spørgsmålene til teksten." is always one; "Læs teksten" is one
# unless the answer is written under it.
_SHEET_INSTRUCTION = re.compile(r'^(?:besvar|udfyld|answer\s+the|complete\s+the|contesta|responde)\b', re.I)
_READING_INSTRUCTION = re.compile(r'^(?:læs|genlæs|lyt|se|kig|husk|brug|read|listen|watch|look|lee|escucha|mira)\b', re.I)


def sure_question(text, *, listed=False, answered=False, among_questions=False, leads=False, in_question_list=False):
    """The one rule for bold on a teacher's sheet: a line is set in bold only when it surely is a question to the
    student. Headings, instructions, descriptions and notes keep the teacher's own look, and so does any line the
    rule is unsure of ("Tænk over forskellen på rig og fattig" with no answer under it).

    Sure is a line that
    - ends with "?" ("Hvilken genre er det? Er genren fakta eller fiktion?"), also before a closing quote or bracket;
    - is an exam question with its weight ("1.1 (10 %) Redegør for udviklingen.");
    - asks the student in words ("Notér 2-3 detaljer i Bangs beskrivelse af rummene:", "Giv et eksempel …") and is
      one of the task's listed questions (numbered), has the answer written under it, or stands in a task box
      among other sure questions, so the box's questions look the same;
    - is a numbered question of the task with the answer written under it ("2. Tegn forsyningskæden for Fregat.");
    - is an item of the teacher's numbered list whose other items are sure questions (in_question_list): the items of
      one list are the same kind of thing, so "3) Google the word “comrades” and find out …" between "2) What things
      does Major say …?" and "4) Discuss with a partner …" is a task like them, whatever word it opens with.
    Never an instruction about the sheet ("Læs om Herman Bang herunder og understreg vigtige sætninger.",
    "Besvar spørgsmålene til teksten.") or a line that only leads to the numbered questions under it ("Svar på disse:").
    Never the material either, whatever its signs (_source_text): a case paragraph of several sentences that holds a
    "?", a quote, a source line ("Finans.dk: … 17.01.2018"), a row of figures. A year or a number that opens a sentence
    ("I 2020 blev …", "1994 var …") is no label, and a label alone ("1. august 1994 …") is no sign of a question.

    The signs are scored together: a question mark, a question word ("Hvilken …", "What …", "¿Qué …", "Warum …") or a
    task verb ("Redegør …", "Explain …", "Explica …") at the start, a label ("1.", "a)", "Opgave 2"), the answer
    under it and the line's numbered siblings. listed says the line is one of the task's listed lines (a label typed
    or Word's own numbering).
    """
    from lectio_core.answers.highlight_tasks import asks_for_highlighting
    value=' '.join(unicodedata.normalize('NFC',str(text or '')).split()).replace('**','')
    if not value:return False
    from lectio_core.worksheets.worksheet_rules import FAQ, is_intro
    if is_intro(value):return False
    if FAQ.search(value):return True
    plain=_LABEL.sub('',_TASK_LABEL.sub('',value)).lstrip('¿¡ ')
    if _source_text(value,plain,listed or has_label(value)):return False
    if _ENDS_ASKING.search(value) or _WEIGHTED.match(value):return True
    if leads or asks_for_highlighting(value) or _SHEET_INSTRUCTION.match(plain):return False
    if _READING_INSTRUCTION.match(plain) and not answered:return False
    if _ASKS.match(plain) and (listed or answered or among_questions):return True
    if listed and in_question_list:return True
    return listed and answered


def struck_through(paragraph):
    """Every word of the line struck through (single or double): the teacher has cancelled it."""
    from docx.oxml.ns import qn
    runs=[run for run in paragraph._p.xpath('.//w:r') if ''.join(run.xpath('./w:t/text()')).strip()]
    def on(run):
        for tag in ('w:strike','w:dstrike'):
            node=run.find(qn('w:rPr')+'/'+qn(tag)) if run.find(qn('w:rPr')) is not None else None
            if node is not None and node.get(qn('w:val'),'true').lower() not in ('0','false','off','none'):return True
        return False
    return bool(runs) and all(on(run) for run in runs)


# A line answered in place, not under it: a gap to fill ("A mí _____ gustan las tapas.", "Hun elsker tapas → ____")
# or a line to rewrite after an arrow ("No, no nos gusta el pulpo. →"). It is never given writing space.
_FILL_IN = re.compile(r'_{3,}|\.{5,}|…{2,}|(?:→|->|=>)')


_WRITTEN_NUMBER=re.compile(r'^\s*(\d{1,2})[.)]\s+\S')


def numbered_companions(document, nodes, questions=()):
    """In an answer document: the lines of a list numbered in its own words ("1. …", "2. …", as a task from a slide
    has them) that came in bold, when at least one line of the list is a question the rule knows.

    A list numbered by hand is one thing: its lines are tasks together. The rule knows a question by its first word
    ("Find …", "Undersøg …") or by the task's own text; where the task's text was not at hand (an answer not yet
    written), the lines with another first word ("Notér …", "Vælg …", "Formulér …") lost their bold beside the two
    that kept it. A word list cannot know every verb, so the list decides.

    Only bold the document already has is kept, and only in such a list: a numbered list an answer wrote itself in
    plain text is never made bold. A list is the lines numbered 1, 2, 3 … in order outside tables, whatever stands
    between them (their answers). Returns the set of paragraph elements."""
    from docx.text.paragraph import Paragraph
    known={question_key(text) for text in questions if str(text).strip()}
    lists=[];current=[]
    for node in nodes:
        if node.xpath('ancestor::w:tc'):continue
        paragraph=Paragraph(node,document);found=_WRITTEN_NUMBER.match(paragraph.text)
        if not found:continue
        number=int(found[1])
        if current and number==current[-1][0]+1:current.append((number,node,paragraph));continue
        if len(current)>1:lists.append(current)
        current=[(number,node,paragraph)] if number==1 else []
    if len(current)>1:lists.append(current)
    kept=set()
    for members in lists:
        if any(question_key(paragraph.text) in known or is_question_prompt(paragraph.text.strip()) for _,_,paragraph in members):
            kept.update(node for _,node,paragraph in members if _written_bold(paragraph))
    return kept


_TYPED_NUMBER=re.compile(r'^\d{1,2}[.)]\s+\S')
# A date at the start of a line: "1. januar 2024 …", "15. sept. …", "3. März …" (Danish, German and English months).
_TYPED_DATE=re.compile(r'^\d{1,2}\.\s+(?:jan(?:uar|uary)?|feb(?:ruar|ruary)?|mar(?:ts|ch)?|märz|apr(?:il)?|ma[ji]|may|jun[ei]?|jul[iy]?|aug(?:ust)?|sep(?:t|tember)?|o[ck]t(?:ober)?|nov(?:ember)?|de[cz](?:ember)?)\b\.?',re.I)


def question_lists(document, nodes, questions=()):
    """The items of the teacher's numbered lists (outside tables) that are tasks: every item of a list in which at
    least one item is a sure question (sure_question with listed=True, or a line the task text names).

    Not counted, neither as a task nor as a witness that the list is one of questions: an item the teacher struck
    through (cancelled), an item answered in place (a gap or an arrow, _FILL_IN), an instruction about the sheet or
    the reading ("Read the text first.", "Watch the commercial again.", "Underline the verbs."), a line leading to
    a box of questions, and a section bar. An item that is not itself a sure question and is followed by material
    of its own (sentences, a quote, a table) before the list goes on only introduces that material ("Vælg den
    korrekte betydning af de spanske sætninger"): it keeps its look.

    A list is the teacher's numbering (numId) at its first level; a bullet list is never one. Returns the set of
    paragraph elements."""
    from docx.text.paragraph import Paragraph
    from docx.oxml.ns import qn
    from lectio_core.answers.keep_headings import is_heading, is_section_bar
    known={question_key(text) for text in questions if str(text).strip()}
    groups={};part=0;last=0
    for node in nodes:
        if node.xpath('ancestor::w:tc'):continue
        paragraph=Paragraph(node,document);text=paragraph.text.strip()
        if not text:continue
        if _heading(paragraph) or is_section_bar(node):part+=1;last=0;continue
        # A number the teacher typed ("1. Der var flere teorier …, kan du forklare hvad der ligger i det?") makes a
        # list as Word's own numbering does (3.12.2026: in such a sheet only the items opening with a question word
        # became bold). The typed numbers start a new list under each heading and where they start over ("1." after
        # "3."): a case's numbered lines and the questions after them are two lists, not one (5.12.2026).
        # A numbered heading in bold ("1. Baggrund") is no item of it; a question already made bold still is.
        # A date that opens a sentence ("1. januar 2024 købte …") is no number of a list; a question that opens with a
        # word like a month ("1. May the company deduct the VAT?") still is.
        typed=(not _teacher_numbered(document,paragraph) and bool(_TYPED_NUMBER.match(text)) and (not is_heading(node) or sure_question(text,listed=True))
               and not (_TYPED_DATE.match(text) and not sure_question(text,listed=True)))
        # A line in bold between the items ("Svar 1", "Spørgsmål") does not end the list: questions with an answer label
        # between them go on counting ("1. …", "Svar 1", "2. …"), and a case's own numbers start over before its questions.
        if not typed and not _teacher_numbered(document,paragraph):continue
        if typed:
            number=int(_WRITTEN_NUMBER.match(text)[1])
            if last and number<=last:part+=1
            last=number
        if struck_through(paragraph) or _FILL_IN.search(text):continue
        if typed:groups.setdefault(('typed',part),[]).append((node,paragraph,text));continue
        ident=node.find(qn('w:pPr')).find(qn('w:numPr')).find(qn('w:numId')).get(qn('w:val'))
        groups.setdefault(ident,[]).append((node,paragraph,text))

    def introduces_material(node, own):
        sibling=node.getnext()
        while sibling is not None:
            if sibling.tag==qn('w:tbl'):
                # An empty table is the teacher's box to write the answer in: the item is a task. A table with text is
                # material (or a table to fill in) the item introduces.
                return bool(''.join(sibling.xpath('.//w:t/text()')).strip())
            if sibling.tag==qn('w:p') and ''.join(sibling.xpath('.//w:t/text()')).strip():
                if sibling in own or is_heading(sibling) or is_section_bar(sibling) or _heading(Paragraph(sibling,document)):return False
                return True
            if sibling.tag==qn('w:sectPr'):return False
            sibling=sibling.getnext()
        return False

    found=set()
    for items in groups.values():
        sure={node for node,_,text in items if question_key(text) in known or sure_question(text,listed=True)}
        if not sure:continue
        own={node for node,_,_ in items}
        for node,paragraph,text in items:
            if _task_instruction(document,paragraph):continue
            if node in sure or (sure_question(text,listed=True,in_question_list=True) and not introduces_material(node,own)):
                found.add(node)
    return found


def _heading(paragraph):
    from docx.oxml.ns import qn
    style=paragraph.style;seen=set()
    if style is not None and style.name in {'Title','Subtitle'}:return True
    props=paragraph._p.pPr
    outline=props.find(qn('w:outlineLvl')) if props is not None else None
    if outline is not None and int(outline.get(qn('w:val'),'9'))<9:return True
    while style is not None and style.style_id not in seen:
        seen.add(style.style_id)
        if re.match(r'^Heading [1-9]$',style.name):return True
        outline=style.element.find('./'+qn('w:pPr')+'/'+qn('w:outlineLvl'))
        if outline is not None and int(outline.get(qn('w:val'),'9'))<9:return True
        style=style.base_style
    return False


def _list_level(paragraph):
    from docx.oxml.ns import qn
    props=paragraph._p.pPr
    num=props.find(qn('w:numPr')) if props is not None else None
    style=paragraph.style;seen=set()
    while num is None and style is not None and style.style_id not in seen:
        seen.add(style.style_id)
        num=style.element.find('./'+qn('w:pPr')+'/'+qn('w:numPr'))
        style=style.base_style
    if num is None:return None
    ident=num.find(qn('w:numId'))
    if ident is not None and ident.get(qn('w:val'))=='0':return None
    level=num.find(qn('w:ilvl'))
    return int(level.get(qn('w:val'),'0')) if level is not None else 0


# Words the teacher set in bold in the task's own source (a PowerPoint slide) stand in the sheet in this character
# style (slide_layout.write_line). They are the source's emphasis, like the bold in a teacher's own Word file: a pass
# that makes a line plain leaves them, in the sheet and in every later pass over it.
SOURCE_BOLD='Kildefed'
# The plain words of such a line carry this style. A line whose every word carries one of the two stands as its
# source has it (source_line): it gets bold when the student answers it, and not for being an instruction.
SOURCE_PLAIN='Kildetekst'


def source_line(paragraph):
    """Every word of the line carries one of the source's two styles: the line stands as the slide has it."""
    from docx.oxml.ns import qn
    marks=[]
    for run in paragraph._p.xpath('.//w:r'):
        if not ''.join(run.xpath('.//w:t/text()')).strip():continue
        props=run.find(qn('w:rPr'));style=props.find(qn('w:rStyle')) if props is not None else None
        marks.append(style.get(qn('w:val')) if style is not None else '')
    return bool(marks) and all(mark in (SOURCE_BOLD,SOURCE_PLAIN) for mark in marks)


def _set_bold(paragraph, bold):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from lxml import etree
    before=etree.tostring(paragraph._p)
    # The paragraph mark also controls automatic list numbers and new typing.
    props=paragraph._p.get_or_add_pPr()
    mark=props.find(qn('w:rPr'))
    if mark is None:mark=OxmlElement('w:rPr');props.append(mark)
    targets=[mark]
    # Include hyperlink runs, but leave equations and image metadata untouched.
    for run in paragraph._p.xpath('.//w:r'):
        props=run.find(qn('w:rPr'))
        if props is None:props=OxmlElement('w:rPr');run.insert(0,props)
        style=props.find(qn('w:rStyle'))
        if not bold and style is not None and style.get(qn('w:val'))==SOURCE_BOLD:continue
        targets.append(props)
    for props in targets:
        # Word follows the schema's order and ignores a <w:b> placed after size or colour, so it goes right
        # after the font. Quick Look and python-docx accept either, which hid this.
        at=max((list(props).index(node)+1 for node in props if node.tag in (qn('w:rStyle'),qn('w:rFonts'))),default=0)
        for tag in ('w:b','w:bCs'):
            node=props.find(qn(tag))
            if node is None:node=OxmlElement(tag)
            else:
                if list(props).index(node)<at:at-=1
                props.remove(node)
            node.set(qn('w:val'),'1' if bold else '0')
            props.insert(at,node);at+=1
    return before!=etree.tostring(paragraph._p)


def _bold_runs(runs):
    """Bold on the given run elements only (Word's schema place, as _set_bold). Returns 1 if anything changed."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from lxml import etree
    changed=0
    for run in runs:
        before=etree.tostring(run)
        props=run.find(qn('w:rPr'))
        if props is None:props=OxmlElement('w:rPr');run.insert(0,props)
        at=max((list(props).index(node)+1 for node in props if node.tag in (qn('w:rStyle'),qn('w:rFonts'))),default=0)
        for tag in ('w:b','w:bCs'):
            node=props.find(qn(tag))
            if node is None:node=OxmlElement(tag)
            else:
                if list(props).index(node)<at:at-=1
                props.remove(node)
            node.set(qn('w:val'),'1')
            props.insert(at,node);at+=1
        changed|=before!=etree.tostring(run)
    return int(changed)


def _teacher_numbered(document, paragraph):
    """A paragraph with its own number in the teacher's numbered list; a bullet list is not a question."""
    from docx.oxml.ns import qn
    props=paragraph._p.pPr
    num=props.find(qn('w:numPr')) if props is not None else None
    if num is None:return False
    level=num.find(qn('w:ilvl'));ident=num.find(qn('w:numId'))
    if ident is not None and ident.get(qn('w:val'))=='0':return False  # Word's explicit "no numbering" override
    if ident is None or (level is not None and level.get(qn('w:val'),'0')!='0'):return False
    try:root=document.part.numbering_part.element
    except (KeyError,NotImplementedError,AttributeError):return True
    instance=next((n for n in root.findall(qn('w:num')) if n.get(qn('w:numId'))==ident.get(qn('w:val'))),None)
    if instance is None:return True
    base=instance.find(qn('w:abstractNumId')).get(qn('w:val'))
    formats=root.xpath(f'./w:abstractNum[@w:abstractNumId="{base}"]/w:lvl[@w:ilvl="0"]/w:numFmt/@w:val')
    return not formats or formats[0]!='bullet'


def _task_instruction(document, paragraph):
    """A numbered line of the teacher's that sets a task instead of asking a question, and so keeps its look:
    "A. Læs om Herman Bang herunder og understreg vigtige sætninger." (done in the text itself) or
    "B. Besvar spørgsmålene til teksten." with its questions in the teacher's boxes (one-cell tables) under it."""
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph
    from lectio_core.answers.highlight_tasks import asks_for_highlighting
    if asks_for_highlighting(paragraph.text):return True
    sibling=paragraph._p.getnext()
    while sibling is not None:
        # The next line of the same list ("2. Hvad …?") comes first: this line is a question of its own.
        if sibling.tag==qn('w:p') and ''.join(sibling.xpath('.//w:t/text()')).strip() and _list_level(Paragraph(sibling,paragraph._parent)) is not None:
            return False
        if sibling.tag==qn('w:tbl') and len(sibling.findall('./'+qn('w:tr')+'/'+qn('w:tc')))==1 and ''.join(sibling.xpath('.//w:t/text()')).strip():
            return True
        sibling=sibling.getnext()
    return False


def _written_bold(paragraph):
    """A line the answer itself set in bold, such as the heading of a point or a result; a reference's style is not that."""
    runs=[run for run in paragraph.runs if run.text.strip()]
    return bool(runs) and all(run.bold is True for run in runs)


def _gap_answer(paragraph,gap_lines):
    written=[run.bold for run in paragraph.runs if run.text.strip()]
    if not (True in written and not all(written)):return False
    if any(run.font.no_proof for run in paragraph.runs):return True
    text=re.sub(r'^\s*(?:\d+|[a-zæøå])[.)]\s+','',paragraph.text.strip(),flags=re.I)
    return any(pattern.match(text) for pattern in gap_lines)


def _text_indent(document, paragraph):
    """Where a list item's text starts (twips), so the answer space lines up under the question's words."""
    from docx.oxml.ns import qn
    props=paragraph._p.pPr
    ind=props.find(qn('w:ind')) if props is not None else None
    if ind is not None and ind.get(qn('w:left')) is not None:return ind.get(qn('w:left'))
    num=props.find(qn('w:numPr')) if props is not None else None
    if num is None:return None
    level=num.find(qn('w:ilvl'));ident=num.find(qn('w:numId'))
    if ident is None:return None
    try:root=document.part.numbering_part.element
    except (KeyError,NotImplementedError,AttributeError):return None
    instance=next((n for n in root.findall(qn('w:num')) if n.get(qn('w:numId'))==ident.get(qn('w:val'))),None)
    if instance is None:return None
    base=instance.find(qn('w:abstractNumId')).get(qn('w:val'))
    lvl=level.get(qn('w:val'),'0') if level is not None else '0'
    values=root.xpath(f'./w:abstractNum[@w:abstractNumId="{base}"]/w:lvl[@w:ilvl="{lvl}"]/w:pPr/w:ind/@w:left')
    return values[0] if values else None


def _blank(node):
    from docx.oxml.ns import qn
    return node.tag==qn('w:p') and not ''.join(node.xpath('.//w:t/text()')).strip() and not node.xpath('.//w:drawing|.//w:pict|.//w:object')


def add_question_writing_space(document, questions, count=3):
    """Room to answer under each question on a worksheet, typed in plain (not bold) text.

    Only blank lines are added, never moved or removed, and lines already there count, so a sheet
    that has its room keeps it unchanged. A question that opens its own sub-list ("…:" followed by
    a, b, c) gets its room after the sub-list's items instead, as part of those items.
    """
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph
    from lectio_core.worksheets.teacher_template import _writing_area
    from lectio_core.books.answer_files import answered_in_form
    added=0
    for paragraph in questions:
        node=paragraph._p
        if paragraph.text.rstrip().endswith(':') or node.xpath('ancestor::w:tc'):continue
        # The book's skema for the answer stands after the task's questions: the answer is written there (answer_files).
        if answered_in_form(node):continue
        if _writing_area(node):
            # The teacher's own box to write in (an empty table or text box) is the writing space: no lines are
            # added, and the question is kept with the box.
            between=[];probe=node.getnext()
            while probe is not None and _blank(probe):between.append(probe);probe=probe.getnext()
            changed=_keep_property(node,'keepLines')
            for element in [node,*between]:changed|=_keep_property(element,'keepNext')
            added+=int(changed);continue
        following=node.getnext()
        if following is not None and following.tag==qn('w:p') and not _blank(following):
            level,next_level=_list_level(paragraph),_list_level(Paragraph(following,paragraph._parent))
            if next_level is not None and (level is None or next_level>level):continue
        existing=0;last=node;probe=following;room=[]
        while probe is not None and _blank(probe) and existing<count:existing+=1;last=probe;room.append(probe);probe=probe.getnext()
        indent=_text_indent(document,paragraph)
        for _ in range(count-existing):
            blank=OxmlElement('w:p');props=OxmlElement('w:pPr')
            spacing=OxmlElement('w:spacing');spacing.set(qn('w:before'),'0');spacing.set(qn('w:after'),'0');props.append(spacing)
            if indent is not None:
                ind=OxmlElement('w:ind');ind.set(qn('w:left'),str(indent));props.append(ind)
            mark=OxmlElement('w:rPr')
            for tag in ('w:b','w:bCs'):
                bold=OxmlElement(tag);bold.set(qn('w:val'),'0');mark.append(bold)
            props.append(mark);blank.append(props)
            last.addnext(blank);last=blank;room.append(blank);added+=1
        added+=keep_with_writing_space(node,room)
    return added


def _keep_property(element, tag, on=True):
    """Set keepNext/keepLines on a paragraph (on=False writes it switched off), in the schema's place. True if changed."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from lxml import etree
    props=element.find(qn('w:pPr'))
    if props is None:props=OxmlElement('w:pPr');element.insert(0,props)
    before=etree.tostring(props)
    for old in props.findall(qn('w:'+tag)):props.remove(old)
    node=OxmlElement('w:'+tag)
    if not on:node.set(qn('w:val'),'0')
    order=['pStyle','keepNext','keepLines']
    earlier=[props.find(qn('w:'+name)) for name in order[:order.index(tag)]]
    earlier=[e for e in earlier if e is not None]
    if earlier:earlier[-1].addnext(node)
    else:props.insert(0,node)
    return before!=etree.tostring(props)


def keep_with_writing_space(question, room):
    """A question and its writing space stay on one page (Word's and LibreOffice's own "keep with next" and "keep
    lines together", never extra empty lines): the question and every writing line but the last are kept with the
    next line. The last line is written "not kept" so the block does not tie itself to the next task, and the
    page view's heading rule (keep_headings) leaves it so. Returns 1 if anything changed."""
    changed=_keep_property(question,'keepLines')
    for element in [question,*room[:-1]]:changed|=_keep_property(element,'keepNext')
    if room:changed|=_keep_property(room[-1],'keepNext',False)
    return int(changed)


def mark_heading(document, node):
    """A hand-made heading ("Summary" in bold) is known by its bold (keep_headings.is_heading), and the setup takes
    that bold. A hidden bookmark keeps it known (keep_headings.marked_heading), so a later pass over the same setup
    (opening it, after the setup made when it was built) finds the same headings, lists and sections and changes
    nothing. Returns 1 if the mark was set."""
    from lectio_core.answers.keep_headings import HEADING_MARK, marked_heading
    if marked_heading(node):
        return 0
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    used = [int(value) for value in document.element.body.xpath('.//w:bookmarkStart/@w:id') if str(value).lstrip('-').isdigit()]
    number = max([65999, *used]) + 1
    start, end = OxmlElement('w:bookmarkStart'), OxmlElement('w:bookmarkEnd')
    start.set(qn('w:id'), str(number))
    start.set(qn('w:name'), HEADING_MARK + str(number))
    end.set(qn('w:id'), str(number))
    properties = node.find(qn('w:pPr'))
    if properties is not None:
        properties.addnext(start)
    else:
        node.insert(0, start)
    start.addnext(end)
    return 1


def keep_sections_with_questions(document, asked, headings=()):
    """The teacher's headings and section bars ("C) Setting") are kept with their first text, and a short line that
    leads into a question ("Look at the description of the setting …") with that question, so neither ends a page
    alone. headings: the hand-made headings found before the questions were set (a bold heading's bold is taken
    then, so it is no longer seen as one). Only keep-with-next is set. Returns how many were changed."""
    from docx.oxml.ns import qn
    from lectio_core.answers.keep_headings import keep_headings_with_text,keep_heading_with_text,is_heading
    changed=keep_headings_with_text(document.element.body)+sum(keep_heading_with_text(node) for node in headings)
    questions={paragraph._p for paragraph in asked}
    for node in document.element.body.findall(qn('w:p')):
        following=node.getnext()
        text=''.join(node.xpath('.//w:t/text()')).strip()
        if following is None or following not in questions or node in questions or not text or len(text)>300:continue
        if node.xpath('./w:pPr/w:numPr|./w:pPr/w:keepNext|./w:pPr/w:pageBreakBefore|./w:pPr/w:sectPr|.//w:br[@w:type="page"]') or is_heading(node) or node in headings:continue
        changed+=_keep_property(node,'keepNext')
    return changed


# Task text that stands between two questions ("Det forudsættes nu, at …") is neither a question nor the student's
# answer. In a setup it carries this paragraph style, a little smaller and grey, and keeps it when the answer is
# written into the setup.
BETWEEN_STYLE='Mellemtekst'
BETWEEN_COLOUR='6B7280'


def mark_between_text(document, paragraph):
    """Give a line of task text between two questions the quiet look (BETWEEN_STYLE). Only a line in the document's
    ordinary text style is changed; a list item, a caption or a line in a style of its own keeps it. Returns 1 if the
    line changed."""
    from docx.enum.style import WD_STYLE_TYPE
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor
    styles=document.styles;current=paragraph.style
    if current is not None and current.style_id==BETWEEN_STYLE:return 0
    if current is not None and current.name!='Normal':return 0
    style=next((style for style in styles if style.style_id==BETWEEN_STYLE),None)
    if style is None:
        style=styles.add_style(BETWEEN_STYLE,WD_STYLE_TYPE.PARAGRAPH);style.base_style=styles['Normal']
        size=styles['Normal'].font.size
        default=styles.element.xpath('./w:docDefaults/w:rPrDefault/w:rPr/w:sz/@w:val')
        points=size.pt if size is not None else int(default[0])/2 if default and str(default[0]).isdigit() else 11
        style.font.size=Pt(max(8,points-1.5));style.font.color.rgb=RGBColor.from_string(BETWEEN_COLOUR)
    paragraph.style=style
    return 1


def format_document_questions(document, question_texts=(), *, answer=False, keep_written_bold=False, writing_space=0, sheet=None, teacher=False):
    """Change typography only; answer prose never becomes a question by keywords.

    In a teacher's own sheet answered in place, a question of the teacher's numbered list or of the task text is
    bold when sure_question says it surely is one ("Giv en karakteristik …"), and nothing on the sheet loses its bold:
    a line the rule is unsure of ("Fortælleren er …") keeps the look it was given when the answer was written in.
    sheet: the line keys of the sheet an answer document is built on (sheet_lines); none of its lines loses its bold.
    teacher: the setup of the teacher's own sheet. A question there that the teacher has made bold in part ("**What is
    the purpose of the text?** Is it to advise …") keeps the teacher's bold as it is, as the answer on the sheet does
    (sheet_fill._bold); it is still a question and gets its writing lines.
    """
    from docx.text.paragraph import Paragraph
    # A teacher's sheet filled in from its marked answer already has the fixed look (sheet_fill): bold lines,
    # plain answers and highlighted words; nothing is changed afterwards.
    from lectio_core.worksheets.sheet_fill import FILLED_MARK
    if answer and document.core_properties.keywords==FILLED_MARK:return 0
    known={question_key(text) for text in question_texts if str(text).strip()}
    from lectio_core.worksheets.teacher_template import _gap_pattern
    gap_lines=[pattern for pattern in map(_gap_pattern,(re.sub(r'^\s*(?:\d+|[a-zæøå])[.)]\s+','',str(text),flags=re.I) for text in question_texts)) if pattern]
    changed=0;question_section=False;asked=[]
    def plain(paragraph):
        # The teacher's own sheet is kept as the teacher made it: a line the teacher set in bold all through (a
        # heading, a title, an instruction) keeps its bold in the setup; only the questions are made bold.
        if teacher and not answer and _written_bold(paragraph):return 0
        return _set_bold(paragraph,False)
    teacher_sheet=answer and document.core_properties.comments=='lectio-paired-source-v1'
    nodes=document.element.body.xpath('.//w:p')
    from lectio_core.tasks.lyrics import lyric_lines
    # Lyrics or a script pasted into the sheet ("[HAMILTON] / How you say, no sweat") are never questions.
    lyric=lyric_lines(['' if node.xpath('ancestor::w:tc') else Paragraph(node,document).text.strip() for node in nodes])
    from lectio_core.answers.keep_headings import is_heading as hand_heading, is_section_bar
    # A worksheet made from the teacher's file: the items of a numbered list of questions are all tasks (see
    # question_lists); a section bar is never a question, and the teacher's headings are kept with their text.
    listed_tasks=set() if answer or teacher_sheet else question_lists(document,nodes,question_texts)
    # In an answer a list numbered in its own words stands together: its bold lines keep their bold when one of them
    # is a question the rule knows (numbered_companions).
    companions=numbered_companions(document,nodes,question_texts) if answer and not teacher_sheet else set()
    headings_found=[];between=[];waiting=[];after_colon=False
    for position,node in enumerate(nodes):
        paragraph=Paragraph(node,document);text=paragraph.text.strip()
        from lectio_core.worksheets.worksheet_rules import is_caption, is_intro
        if is_caption(paragraph,document) or is_intro(text):
            # Bold over part of the line ("Speaker: …") is a label the writer set, and it stays.
            if not _partly_bold(paragraph):changed+=plain(paragraph)
            continue
        if lyric[position] and not node.xpath('ancestor::w:tc'):
            # Undo the bold an earlier formatting gave a lyric line it took for a question.
            if (question_key(text) in known or is_question_prompt(text)) and not _teacher_numbered(document,paragraph):changed+=plain(paragraph)
            continue
        # A line with an answer written into its gap ("A mí **me** gustan las tapas.") keeps its one bold word.
        if answer and _gap_answer(paragraph,gap_lines):continue
        in_table=bool(node.xpath('ancestor::w:tc'))
        heading=_heading(paragraph)
        section=bool(_SECTION.fullmatch(text))
        if not in_table and (heading or section):question_section=section
        exact=bool(text and question_key(text) in known)
        if teacher_sheet:
            # The teacher's own sheet: only a sure question of the task becomes bold, a line the task text names
            # or a line of the teacher's numbered list; headings, instructions and the answers keep their look.
            listed=exact or (not in_table and _teacher_numbered(document,paragraph))
            if listed and not heading and not section and sure_question(text,listed=True) \
                    and not (not in_table and _list_level(paragraph) is not None and _task_instruction(document,paragraph)):
                changed+=_set_bold(paragraph,True)
            continue
        prompt=is_question_prompt(text)
        question=exact or (prompt and (not answer or heading or _list_level(paragraph)==0 or _LABEL.match(text)))
        if not answer and question_section and text and not heading and not in_table:
            question=question or _list_level(paragraph)==0 or bool(_LABEL.match(text))
        if not answer and not in_table:
            question=question or node in listed_tasks
            # "A) Comprehension Questions", "C) Setting": the teacher's section bar introduces the questions under
            # it and is never answered. A line the teacher struck through is a cancelled task. Neither gets bold or
            # writing space.
            if is_section_bar(node) or struck_through(paragraph):question=False
            # Read before its bold is taken: a hand-made heading ("Summary" in bold) is kept with its text below. It
            # keeps a hidden mark, so the next pass over the setup knows it too (mark_heading).
            if not question and hand_heading(node):
                headings_found.append(node)
                if not heading and not section and not is_section_bar(node):changed+=mark_heading(document,node)
        if question:
            if not (teacher and not answer and _partly_bold(paragraph)):changed+=_set_bold(paragraph,True)
            if not heading and not in_table:asked.append(paragraph)
        # Bold over part of a line in a setup is the source's own marking of words ("Han **kan spille** håndbold" under
        # "Oversæt det markerede"): it is what the task points to, never a question's look, and it stays.
        elif not in_table and not heading and not section and not is_section_bar(node) and not ((keep_written_bold or answer and sheet) and _written_bold(paragraph)) and not ((not answer or sheet) and _partly_bold(paragraph)) \
                and not (answer and sheet and line_key(text) in sheet) and node not in companions:
            # An answer written into its setup keeps the bold its writer set (a label "Mælk" over its calculation, a
            # sub-heading, an item under analysis): the task-layout rule run right after (task_layout._plain_answer)
            # decides on it the same way in every pass, so a later pass never undoes the writer's look.
            # Preserve real section/table headings, while body and empty answer
            # areas explicitly override any bold inherited from a reference.
            changed+=plain(paragraph)
        # A short heading the writer made by hand ("En uundgåelig krig" in bold) in the middle of the questions divides
        # them; it is not a question and not the sheet's title. Once a later question shows that it stands between
        # questions it gets the quiet look too, on the teacher's own sheet as well (3.12.2026); the first heading of
        # the sheet, over the first question, stays as it is.
        if not answer and not question and asked and text and not in_table and not heading and not section \
                and not is_section_bar(node) and hand_heading(node) and _list_level(paragraph) is None and not _LABEL.match(text):
            waiting.append(paragraph)
        if not answer and teacher and question and not heading and not in_table:
            between.extend(waiting);waiting=[]
        if not answer and not teacher:
            # Text between two questions is the task's, not a question and not the answer: it gets the quiet look
            # (mark_between_text) once a later question shows that it stands between them. A colon-ended question's
            # own points, a list, a heading and a source line are not such text.
            if question and not heading and not in_table:
                between.extend(waiting);waiting=[];after_colon=text.rstrip().endswith(':')
            elif not question and asked and len(text)>=20 and not in_table and not heading and not section and not after_colon \
                    and not is_section_bar(node) and not hand_heading(node) and _list_level(paragraph) is None \
                    and not _LABEL.match(text) and not _SOURCE_LINE.search(text) and not re.match(r'^[•–*-]\s',text):
                waiting.append(paragraph)
    for paragraph in between:changed+=mark_between_text(document,paragraph)
    # A worksheet gets room to answer under each question; an answer document already has its answers there.
    if writing_space and not answer:
        # The last writing line of a question is written "not kept" and a section kept whole switches it on again:
        # the steps are counted by what they changed together, so a sheet already set is left untouched.
        from lxml import etree
        from lectio_core.answers.section_pages import keep_sections_whole
        body=document.element.body;before=etree.tostring(body)
        add_question_writing_space(document,asked,writing_space)
        keep_sections_with_questions(document,asked,headings_found)
        # A section that fits on one page is not divided over two (section_pages).
        keep_sections_whole(document,asked,headings_found)
        changed+=int(etree.tostring(body)!=before)
    return changed


def line_key(text):
    """A line as the sheet and its answered copy both have it: same words, whatever case, spaces or Unicode form."""
    return ' '.join(unicodedata.normalize('NFC',str(text or '')).replace('**','').split()).casefold()


def sheet_lines(*sheets):
    """The line keys (line_key) of the unanswered sheets (paths or documents): every paragraph with text, also in
    tables and boxes, and each table's whole text. A line of the answered copy that is not among them was written in."""
    from docx import Document
    keys=set()
    for sheet in sheets:
        try:document=sheet if hasattr(sheet,'element') else Document(str(sheet))
        except Exception:continue
        body=document.element.body
        keys|={line_key(''.join(node.xpath('.//w:t/text()'))) for node in body.iter('{%s}p'%_W)}
        keys|={line_key(''.join(node.xpath('.//w:t/text()'))) for node in body.iter('{%s}tbl'%_W)}
    keys.discard('')
    return keys


_W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
# A line that sets the task for the lines under it ("Oversæt til spansk", "Translate into Spanish:", "Traduce …").
_SETS_TASK=re.compile(r'(?i)^(?:oversæt|translate|traduce|traduzca|übersetze|traduis|ordne|ordna|ordena|bøj|conjuga|conjugate|'
                      r'omskriv|rewrite|reescribe|forbind|match|relaciona|une)\b')


def _in_place(paragraph):
    """A line answered in its own words: marked with the highlighter or written into its gaps. Its look is the answer."""
    return any(run.font.highlight_color is not None or (run.bold and run.font.no_proof) for run in paragraph.runs if run.text.strip())


# A line that tells the student what to do: an imperative ("Forklar kort …", "Hør sangen igen …", "Look at …",
# "Lee …"), "I skal …"/"Du skal …", or "I denne opgave/øvelse skal/kan du …". Oral tasks ("… explain them to a
# partner") are task lines too.
_INSTRUCTS = re.compile(
    r'(?i)^(?:(?:i|du|vi)\s+skal\b|i\s+denne\s+(?:opgave|øvelse|del)\b|you\s+(?:will|must|should|are\s+going\s+to)\b|'
    r'in\s+this\s+(?:task|exercise)\b|en\s+(?:esta|este)\s+(?:tarea|ejercicio|actividad)\b|'
    r'oversæt|understreg|skriv|vælg|sæt|find|markér|marker|besvar|udfyld|forklar|beskriv|læs|genlæs|lyt|hør|se|kig|tegn|lav|'
    r'brug|svar|bøj|indsæt|ret|omskriv|forbind|placér|placer|giv|nævn|sammenlign|diskutér|diskuter|tænk|præsentér|'
    r'præsenter|fortæl|tal|gå|arbejd|øv|undersøg|lav|noter|notér|google|søg|afgør|analys[eé]r|'
    r'translate|underline|write|choose|select|fill|complete|answer|read|listen|watch|look|match|mark|highlight|circle|'
    r'put|describe|explain|use|rewrite|correct|tick|present|tell|talk|discuss|work|think|find|google|search|practi[cs]e|'
    r'traduce|traduzca|subraya|escribe|elige|escoge|completa|rellena|contesta|responde|lee|escucha|mira|marca|une|'
    r'relaciona|ordena|busca|explica|conjuga|presenta|cuenta|habla|comenta|practica|'
    r'übersetze|unterstreiche|schreibe|wähle|ergänze|beantworte|lies|markiere|ordne|höre|'
    r'traduis|souligne|écris|choisis|complète|réponds|lis|coche|relie|écoute)(?!\w)')


def is_instruction(text):
    """The line sets a task for the student (_INSTRUCTS) and is no material: not a quote, not a source line, not a
    case paragraph, not a question (that is sure_question's), and short enough to be one task line."""
    value=' '.join(unicodedata.normalize('NFC',str(text or '')).split()).replace('**','')
    from lectio_core.worksheets.worksheet_rules import is_intro
    if is_intro(value):return False
    plain=_LABEL.sub('',_TASK_LABEL.sub('',value)).lstrip('¿¡ ')
    # One word ("Svar", "Answer") is a label, not a task.
    if not plain or len(value)>300 or not 2<=len(plain.split())<=50 or _ENDS_ASKING.search(value):return False
    if _QUOTE_START.match(plain) or re.match(r'(?i)^(?:kilde|source|fuente|quelle)\s*:',plain):return False
    return bool(_INSTRUCTS.match(plain))


def _continues(text, following):
    """The next paragraph goes on with the same sentence: this one ends without a stop and that one opens in lower case
    ("… Gå derefter sammen" / "med en klassekammerat …")."""
    return bool(text) and bool(following) and not re.search(r'[.!?:;]["”’»)\]]*$',text.rstrip()) and following[:1].islower()


def heading_segment(paragraph):
    """A line that opens with the task's own label and goes on after a line break with its instruction ("Opgave 1:
    Practica palabras⏎I denne øvelse skal du …"): the runs after the first break, else None."""
    from docx.oxml.ns import qn
    text=paragraph.text
    if '\n' not in text:return None
    head,rest=text.split('\n',1)
    if not (_TASK_LABEL.match(head.strip()+' ') or len(head.strip())<=60) or not is_instruction(rest.strip()):return None
    runs=paragraph._p.xpath('./w:r|./w:hyperlink/w:r');after=[]
    seen=False
    for run in runs:
        if seen:after.append(run)
        elif run.find(qn('w:br')) is not None:seen=True
    return after or None


def task_lines(document, question_texts=(), sheet=None, container=None):
    """Each line of the answer document's body (not inside tables) with its part in the task: [(element, role)].

    role is 'question' (the student answers it), 'instruction' (it sets the task for the lines under it and gets no
    answer), 'answer' (written in under a line of the sheet), 'heading' (a Word heading, the title) or 'text' (the
    sheet's other lines: case text, sources, quotes, figures, lyrics, notes). Tables and empty lines are left out.

    sheet: the line keys of the unanswered sheet (sheet_lines), or None when the document is not known to be built
    on one. With a sheet a line is the sheet's when the sheet has it, and an answer when it was written in. Without
    one only a line the task names (question_texts) or a listed line with a sign of a question (sure_question) is
    taken for a question, and what follows it up to the next one for its answer.

    An instruction line is decided here from the sheet's own words, never from what the model returned: a line of the
    sheet that sets a task (is_instruction: "Forklar kort …", "Hør sangen igen …", "I skal …", "Look at … and explain
    them to a partner") and has no answer under it. One sentence that runs over several paragraphs gets one decision.
    container: a table cell to read instead of the body (the teacher's box)."""
    from docx.text.paragraph import Paragraph
    from lectio_core.answers.keep_headings import is_section_bar
    from lectio_core.tasks.lyrics import lyric_lines
    known={question_key(text) for text in question_texts if str(text).strip()}
    filled=document.core_properties.keywords=='lectio-sheet-fill-v1'
    body=document.element.body if container is None else container
    nodes=[node for node in body if node.tag in ('{%s}p'%_W,'{%s}tbl'%_W)]
    items=[(node,None,'') if node.tag!='{%s}p'%_W else (node,Paragraph(node,document),Paragraph(node,document).text.strip()) for node in nodes]
    lyric=lyric_lines([text for _,_,text in items])
    # The sheet's keys are made from the words of each line (sheet_lines); a line break or tab inside a line is no space there.
    raw={node:''.join(node.xpath('.//w:t/text()')) for node,paragraph,_ in items if paragraph is not None}
    own=lambda text,node=None:sheet is None or line_key(raw[node] if node is not None else text) in sheet or line_key(text) in sheet
    roles={}
    # First pass: what each sheet line is without its siblings, and whether an answer stands under it.
    first=[]
    from lectio_core.worksheets.worksheet_rules import is_caption, is_intro, colon_lead, BULLET, FAQ
    for index,(node,paragraph,text) in enumerate(items):
        if paragraph is None or not text:continue
        if is_caption(paragraph,document) or is_intro(text):roles[node]='text';continue
        if node in getattr(document,'_lectio_subquestions',()):roles[node]='question';continue
        if not own(text,node):roles[node]='heading' if _heading(paragraph) else 'answer';continue
        if _heading(paragraph) or is_section_bar(node):roles[node]='heading';continue
        # A line marked all through is the teacher's own emphasis when it sets a task ("I skal kildehenvise …" in
        # yellow): it is a task line still. Marked words inside a line are the answer done in place.
        whole=_in_place(paragraph) and all(run.font.highlight_color is not None for run in paragraph.runs if run.text.strip()) and is_instruction(text)
        if lyric[index] or struck_through(paragraph) or (_in_place(paragraph) and not whole):roles[node]='text';continue
        following=next(((n,t) for n,p,t in items[index+1:] if p is None or t or n.xpath('.//w:drawing') or _math(n)),(None,''))
        if sheet is not None and following[0] is not None:
            # The answer stands after the material right under its question (the quote it asks about): look past it.
            from lectio_core.answers.task_layout import is_material,is_quote_frame
            at=next(i for i,(n,_,_) in enumerate(items) if n is following[0])
            # The quotes may stand in their frame (answer_look.frame_material): the answer is looked for after it too.
            while following[0] is not None and is_material(following[0]) and (is_quote_frame(following[0]) or following[0].tag=='{%s}p'%_W and own(following[1],following[0])) \
                    and following[0].getprevious() is not None and (following[0].getprevious() is node or is_material(following[0].getprevious())):
                at+=1
                following=(items[at][0],items[at][2]) if at<len(items) else (None,'')
        if sheet is not None:
            # A calculation written as an equation has no plain text, and the sheet never has it: it is an answer.
            answered=following[0] is not None and (following[0].tag=='{%s}tbl'%_W and line_key(''.join(following[0].xpath('.//w:t/text()'))) not in sheet
                                                    or following[0].tag=='{%s}p'%_W and (bool(following[1]) and not own(following[1],following[0]) or not following[1] and _math(following[0])))
        else:answered=False
        listed=has_label(text) or _teacher_numbered(document,paragraph)
        next_own=next((p for n,p,t in items[index+1:] if p is not None and t and own(t,n)),None)
        leads=colon_lead(paragraph,next_own) and not listed
        exact=question_key(text) in known
        sure=exact or sure_question(text,listed=listed,answered=answered,leads=leads)
        if sheet is None and not exact and not listed and not FAQ.search(text):sure=False  # without the sheet a loose line may be prose
        # The checked fill already set every line it answered; a line that asks with "?" is a question in every run.
        if filled and not answered and not (sure and _ENDS_ASKING.search(text)):sure=False
        first.append(dict(node=node,paragraph=paragraph,text=text,listed=listed,answered=answered,leads=leads,sure=sure,index=index))
    # Second pass: a listed line among listed questions of the same kind ("1." … "3." or "a)" … "c)") is one of them.
    kind=lambda text:'letter' if re.match(r'^\s*[a-zæøå][.)]',text,re.I) else 'number'
    run=[]
    def close():
        if any(line['sure'] for line in run):
            for line in run:
                if not line['sure'] and not (filled and not line['answered']):
                    line['sure']=sure_question(line['text'],listed=True,answered=line['answered'],leads=line['leads'],in_question_list=True)
        run.clear()
    for line in first:
        if line['listed'] and (not run or kind(run[-1]['text'])==kind(line['text'])):run.append(line)
        elif line['listed']:close();run.append(line)
        elif not line['answered'] and not line['sure']:close()
    close()
    for position,line in enumerate(first):
        node=line['node']
        if line['sure']:roles[node]='question';continue
        if line['leads']:roles[node]='instruction';continue
        if sheet is not None and line['answered'] and _written_bold(line['paragraph']) and not _QUOTE_START.match(line['text']) \
                and len(line['text'])<=600:
            # The sheet's line with the answer written right under it, set bold when it was answered: the task line of
            # that answer ("Til slut skal I se på billedet … Hvilke ligheder er der …").
            roles[node]='question';continue
        # "Oversæt til spansk" over the sentences answered one by one: the line sets the task, bold, no answer.
        after=first[position+1] if position+1<len(first) else None
        sets=bool(_SETS_TASK.match(_LABEL.sub('',line['text'])) or (_ASKS.match(_LABEL.sub('',line['text'])) and not line['answered']))
        if sets and not line['answered'] and after is not None and after['sure'] and len(line['text'])<=200 and not filled \
                and not _task_instruction(document,line['paragraph']):
            from lectio_core.answers.highlight_tasks import asks_for_highlighting
            if not asks_for_highlighting(line['text']) and not _SHEET_INSTRUCTION.match(line['text']) and not _READING_INSTRUCTION.match(line['text']):
                roles[node]='instruction';continue
        if sheet is not None or line['listed']:
            # The sheet's own task line, decided by its words: an instruction is bold and has no answer; a task line
            # with the answer under it is a question. "Opgave 1: Practica palabras⏎I denne øvelse skal du …" sets the
            # task after its label (heading_segment).
            caption=position>0 and items[line['index']-1][0].xpath('.//w:drawing') if line['index'] else False
            if not caption and (is_instruction(line['text']) or heading_segment(line['paragraph'])):
                roles[node]='question' if line['answered'] and not heading_segment(line['paragraph']) else 'instruction';continue
        roles[node]='text'
    # One sentence over several paragraphs ("Forklar kort … Gå derefter sammen" / "med en klassekammerat …" /
    # "hvilken glose …") is one line of the task: every part gets the decision of its strongest part.
    rank={'question':2,'instruction':1}
    group=[]
    def settle():
        best=max((roles.get(line['node']) for line in group),key=lambda role:rank.get(role,0),default=None)
        if best in rank:
            for line in group:
                if roles.get(line['node']) not in ('heading',):roles[line['node']]=best
        group.clear()
    for line in first:
        if group and line['index']==group[-1]['index']+1 and _continues(group[-1]['text'],line['text']):group.append(line)
        else:settle();group.append(line)
    settle()
    # On a known sheet, bullets under a request are the student's subquestions, never a single joint answer.
    if sheet is not None:
        parent=None
        for node,paragraph,text in items:
            if paragraph is None:parent=None;continue
            if not text or not own(text,node):continue
            role=roles.get(node)
            if role in ('question','instruction'):
                parent=text if text.endswith(':') and not re.search(r'(?i)\b(?:data|oplysninger|tal|produkter|products)\b',text) else None
            elif parent and BULLET.match(text):roles[node]='question'
            elif parent:parent=None
    if sheet is None:
        # Without a sheet an answer is what follows a question, up to the next line of the task.
        current=None
        for node,paragraph,text in items:
            if paragraph is None or not text:continue
            role=roles.get(node)
            if role in ('question','instruction','heading'):current=role if role!='heading' else None;continue
            if is_caption(paragraph,document) or is_intro(text):current=None;continue
            if current=='question' and _written_bold(paragraph) and (is_question_prompt(text) or is_instruction(text)):
                # A task line set bold all through ("Skriv en sætning, hvor du …" under "b) Find og skriv …") is the
                # next question of the task, never the answer of the one above it.
                roles[node]='question';continue
            roles[node]='answer' if current=='question' else 'text'
        _sub_questions(items,roles)
    return [(node,roles[node]) for node,paragraph,text in items if paragraph is not None and text and roles.get(node)]


def _math(node):
    return node.tag=='{%s}p'%_W and node.find('.//{http://schemas.openxmlformats.org/officeDocument/2006/math}oMath') is not None


def _sub_questions(items, roles):
    """Without a sheet: a question that ends in ":" and is followed by labelled items, each with its own answer under
    it ("D. Forklar …, hvilken indflydelse … vil få på:" / "1. Det optimale antal indkøb pr. år" / its answer / "2. …"),
    has those items as its sub-questions. An answer that is itself a numbered list (no answer under each item) is not."""
    texts=[(node,text) for node,paragraph,text in items if paragraph is not None and text]
    for position,(node,text) in enumerate(texts):
        if roles.get(node)!='question' or not text.rstrip().endswith(':'):continue
        following=[]
        for other,value in texts[position+1:]:
            if roles.get(other)!='answer':break
            following.append((other,value))
        labelled=[i for i,(_,value) in enumerate(following) if has_label(value) and len(value)<=150]
        if len(labelled)<2 or labelled[0]!=0:continue
        # Each item has at least one plain line under it before the next item.
        if all(b-a>=2 for a,b in zip(labelled,labelled[1:]+[len(following)+1])) and labelled[-1]<len(following)-1:
            for i in labelled:roles[following[i][0]]='question'


def _partly_bold(paragraph):
    """Some of the line's words are bold and some are not: a label or a marked word, never bold to take away. The
    words of a link count too ("**1. Barokken: Vivaldi** VIVALDI Four Seasons" with the plain part a link)."""
    from docx.text.run import Run
    looks={bool(run.bold) for run in (Run(node,paragraph) for node in paragraph._p.xpath('./w:r|./w:hyperlink/w:r')) if run.text.strip()}
    return looks=={True,False}


def bold_questions(document, question_texts=(), sheet=None, container=None):
    """The one rule that every question and task line of a finished document is bold (see sure_question and
    task_lines): a line the student answers and an instruction line that sets the task for the lines under it.

    Only bold is added, never taken: case text, sources, quotes, figures and lyrics keep their look, and so does every
    line the teacher made bold. A line that holds the teacher's bold on part of it (the words to translate) and a line
    answered in place (marked words, filled gaps) keep that marking. A Word heading keeps its style.
    container: a table cell (the teacher's box) to read instead of the body. Returns (how many lines changed, task_lines)."""
    from docx.text.paragraph import Paragraph
    lines=task_lines(document,question_texts,sheet,container)
    changed=0
    for node,role in lines:
        from lectio_core.worksheets.worksheet_rules import is_caption, is_intro
        if role=='text' and (is_caption(Paragraph(node,document),document) or is_intro(Paragraph(node,document).text)) \
                and not _partly_bold(Paragraph(node,document)):
            changed+=_set_bold(Paragraph(node,document),False)
        if role not in ('question','instruction'):continue
        paragraph=Paragraph(node,document)
        # A task from a PowerPoint slide stands as on the slide (slide_layout): its instruction lines keep the look
        # the teacher gave them, and only a line the student answers is made bold.
        if role=='instruction' and source_line(paragraph):continue
        segment=heading_segment(paragraph) if role=='instruction' else None
        if segment:
            # The label keeps its own look; the instruction after the line break is bold.
            changed+=_bold_runs(segment);continue
        looks={bool(run.bold) for run in paragraph.runs if run.text.strip()}
        if looks=={True,False}:continue  # the teacher's own bold on part of the line is the task
        changed+=_set_bold(paragraph,True)
    return changed,lines


def worksheet_question_texts(path):
    """Recover prompts from the paired worksheet when saved receipts omit text."""
    from docx import Document
    from docx.text.paragraph import Paragraph
    with checked_office_zip(path):pass
    document=Document(path)
    format_document_questions(document)
    return [Paragraph(node,document).text for node in document.element.body.xpath('.//w:p')
            if node.xpath('./w:pPr/w:rPr/w:b[@w:val="1"]')]


def format_question_file(path, question_texts=(), *, answer=False, backup_dir,module_titles=(),document_title=None,instruction_sections=(),keep_written_bold=False,keep_urls=(),writing_space=0,sheets=(),label=None,link_labels=(),prepare=None,teacher=False):
    """Patch a closed app-owned copy, retaining every unrelated ZIP part verbatim.

    An answer document ends with the task-layout rule (task_layout.ensure_task_layout) against the unanswered sheets
    it may be built on (sheets: paths), so a later pass never undoes what the writer set.
    The caller must check the live Office inventory before using this function.
    prepare(document): a step of the caller's run on the open document before the questions are set (a task setup
    made before a rule existed gets what the rule adds, fx the book's skema for the answer); true when it changed it.
    teacher: the file is the teacher's own sheet. The steps that take out or rewrite the app's own text (a link's long
    label, a repeated title, the module's plan, boilerplate, references the AI added) have nothing of the app's to take
    in it, so they are left out: no line of the teacher's is removed or reworded.
    backup_dir: where the file is kept as it was before it changed; None for a copy the app has just made itself.
    """
    from docx import Document
    path=Path(path)
    if path.suffix.casefold()!='.docx':return False
    with checked_office_zip(path):pass
    original=path.read_bytes();stamp=path.stat()
    document=Document(BytesIO(original))
    # A presentation's preparation has a layout of its own and no questions to set (preparation_document).
    from lectio_core.answers.preparation_document import is_preparation
    if is_preparation(document):return False
    # Steps can add a style, a list or the title too: those parts are written back when they changed (only
    # document.xml and its relationships were, and a new heading style was lost).
    watched=('word/styles.xml','word/numbering.xml','docProps/core.xml')
    def parts():
        return {str(part.partname).lstrip('/'):part.blob for part in document.part.package.iter_parts() if str(part.partname).lstrip('/') in watched}
    before=parts()
    from lectio_core.answers.answer_references import strip_document_references
    from lectio_core.answers.document_presentation import strip_document_boilerplate
    from lectio_core.lessons.module_instructions import strip_module_plan_document
    # "… i udsendelsen Historiesyn | DEN LILLE HJÆLPER TIL HISTORIE )" reads "… i udsendelsen (Historiesyn)" (link_labels).
    from lectio_core.answers.link_labels import shorten_document,shorten_text
    changed=shorten_document(document,link_labels) if not teacher else 0
    from lectio_core.answers.answer_title import drop_repeated_title
    changed+=drop_repeated_title(document) if not teacher else 0
    question_texts=[shorten_text(text,link_labels) for text in question_texts]
    changed+=strip_module_plan_document(document,instruction_sections,question_texts,answer=answer) if instruction_sections and not teacher else 0
    changed+=strip_document_boilerplate(document,module_titles=module_titles,document_title=document_title,answer=answer) if not teacher else 0
    from lectio_core.answers.task_layout import sheet_keys,ensure_task_layout
    keys=sheet_keys(document,[sheet_lines(sheet) for sheet in sheets]) if answer and sheets else None
    if label is None:
        # Whether the task asks for source references, read from the sheet's own lines (answer_references).
        from lectio_core.answers.answer_references import source_label
        from docx.oxml.ns import qn
        label=source_label(*[''.join(n.xpath('.//w:t/text()')) for n in document.element.body.iter(qn('w:p'))
                             if keys and line_key(''.join(n.xpath('.//w:t/text()'))) in keys],*question_texts)
    changed+=strip_document_references(document,question_texts,answer=answer,keep_urls=keep_urls,label=label,sheet=keys or ()) if not teacher else 0
    if prepare is not None:changed+=int(bool(prepare(document)))
    changed+=format_document_questions(document,question_texts,answer=answer,keep_written_bold=keep_written_bold,writing_space=writing_space,sheet=keys,teacher=teacher)
    if answer:changed+=ensure_task_layout(document,question_texts,[keys] if keys else (),label,keep_urls)
    if not changed:return False
    replacement=document.part.blob
    # The relationships go with it: a link taken out leaves no relationship behind (answer_references).
    relations=document.part.rels.xml
    updated={name:blob for name,blob in parts().items() if before.get(name)!=blob}
    if backup_dir is not None:
        backup_dir=Path(backup_dir)/hashlib.sha256(str(path.resolve()).encode()+original).hexdigest()
        backup_dir.mkdir(parents=True,exist_ok=True)
        backup=backup_dir/path.name
        if not backup.exists():backup.write_bytes(original)
    fd,temporary=tempfile.mkstemp(prefix='.'+path.stem+'-',suffix='.docx',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as stream:
            os.fchmod(stream.fileno(),stat.S_IMODE(stamp.st_mode))
            with zipfile.ZipFile(BytesIO(original)) as source,zipfile.ZipFile(stream,'w') as target:
                target.comment=source.comment
                names={info.filename for info in source.infolist()}
                for info in source.infolist():
                    target.writestr(info,replacement if info.filename=='word/document.xml' else relations if info.filename=='word/_rels/document.xml.rels'
                                    else updated[info.filename] if info.filename in updated else source.read(info))
                # A link made in a file that had no relationships yet needs them as a part of their own.
                if 'word/_rels/document.xml.rels' not in names and document.part.rels:target.writestr('word/_rels/document.xml.rels',relations)
            stream.flush();os.fsync(stream.fileno())
        if path.read_bytes()!=original:
            raise ValueError('Dokumentet blev ændret under formateringen. Luk filen og åbn den igen.')
        os.replace(temporary,path)
    finally:Path(temporary).unlink(missing_ok=True)
    return True
