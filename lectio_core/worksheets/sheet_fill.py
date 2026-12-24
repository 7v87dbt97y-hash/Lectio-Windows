"""The teacher's own Word sheet filled in by the app, never rebuilt.

The code reads the sheet and gives every place in it a fixed mark: L1, L2 … for its lines (each paragraph with text,
in the teacher's order) and T1.1, T1.2 … for its table cells (table 1, cells counted row by row). The model sees the
sheet with these marks and answers in one narrow, checkable form, a ```lectio-ark``` block of JSON that says for
each mark what to do: nothing, bold instruction, an answer under the line, words to mark in the line, words for its
gaps, or text for an empty cell. The code checks the block against the sheet and writes it into a copy of the file:

1. the teacher's document is the template: every line, number, style, box and table stays, in its place;
2. a line the student answers is bold, and the answer stands in a new paragraph right under it, plain, in the
   line's own style and indent;
3. an instruction line is bold and gets nothing under it;
4. "understreg / markér / sæt ring om" and 5. "vælg den rigtige" are done in the teacher's own line: exactly the words
   given are marked with Word's yellow highlight, nothing else in the line changes and no line is added; marks in
   more than one colour get a colour key right under the instruction that says what each colour shows;
6. an answer for the teacher's empty box or cell is written in it;
7. what cannot be answered surely stays untouched and is reported as missing.

The answer's Markdown (stored, previewed, split per task) is made from the same block, so it says what the file says.
"""
import copy
import hashlib
import json
import re
import unicodedata
from pathlib import Path

FENCE = 'lectio-ark'
FILLED_MARK = 'lectio-sheet-fill-v1'
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
_BLOCK = re.compile(r'```[ \t]*' + FENCE + r'[^\n]*\n(.*?)(?:\n[ \t]*```|(?<=\})[ \t]*```(?=\s|\Z)|\Z)', re.S)  # the end mark on a line of its own, or right after the last "}"
# Sheets larger than this (an exam set, a whole short story) are left to the older placement.
MAX_MARKS = 600

# A line that sets a task ("Oversæt til spansk", "5. Translate …", "Subraya …"), in the sheets' languages.
_IMPERATIVE = re.compile(
    r'(?i)^\s*(?:(?:\d+(?:\.\d+)*|[a-zæøå])\s*[.):]\s*)?(?:'
    r'oversæt|understreg|skriv|vælg|sæt|find|markér|marker|besvar|udfyld|forklar|beskriv|læs|lyt|tegn|lav|brug|svar|bøj|'
    r'indsæt|ret|omskriv|forbind|placér|placer|giv|nævn|sammenlign|diskutér|diskuter|tænk|kig|se på|præsentér|præsenter|fortæl|tal|'
    r'translate|underline|write|choose|select|fill|complete|answer|read|match|mark|highlight|circle|put|describe|'
    r'explain|use|rewrite|correct|tick|present|tell|talk|discuss|'
    r'traduce|traduzca|subraya|escribe|elige|escoge|completa|rellena|contesta|responde|lee|marca|une|relaciona|ordena|'
    r'busca|explica|conjuga|presenta|cuenta|habla|comenta|'
    r'übersetze|unterstreiche|schreibe|wähle|ergänze|beantworte|lies|markiere|ordne|'
    r'traduis|souligne|écris|choisis|complète|réponds|lis|coche|relie)(?!\w)')
# The task is done in the teacher's own line: the words are marked there, nothing is written under it.
# Only the imperative: "Oversæt det markerede", "the highlighted words" and "las palabras subrayadas" describe the teacher's marks.
_MARK_TASK = re.compile(
    r'(?i)(?<!\w)(?:understreg(?:e)?|markér|marker(?:e)?|sæt (?:en )?ring|fremhæv(?:e)?|highlight|underline|circle|'
    r'subraya(?:r)?|marca(?:r)?|rodea(?:r)?|unterstreiche(?:n)?|markiere(?:n)?|souligne(?:z|r)?|entoure(?:z|r)?)(?!\w)')
_CHOOSE_TASK = re.compile(
    r'(?i)(?<!\w)(?:vælg|sæt kryds|choose|select|tick|elige|escoge|selecciona|wähle|kreuze|choisis|coche)(?!\w)')
_ASKS_FOR_TEXT = re.compile(r'(?i)\b(?:begrund\w*|forklar\w*|argumenter\w*|uddyb\w*|explain\w*|justify\w*|explica\w*|justifica\w*)\b')

SHEET_RULE = '''LÆRERENS ARK MED MÆRKER (fast regel, går forud for andre regler om overskrifter, ==markering== og lærerens opsætning):
Har en opgave teacher_sheet, skriver appen svaret ind i en kopi af lærerens eget Word-ark. Arket er vist nedenfor linje for linje med faste mærker:
L1, L2 … er arkets linjer og T1.1, T1.2 … er tabelceller (T<tabel>.<celle>, talt række for række). **fed** og ==gul== viser lærerens egen formatering.
Opgavens svar (i answer eller i opgavens word_answers-post) er KUN én blok af denne form, uden overskrifter og uden lærerens tekst:

```lectio-ark
{"ark": "A1",
 "L1-L3": "-",
 "L4": "instruktion",
 "L5": {"svar": "El futbolista quiere jugar un partido."},
 "L7": {"svar": "Speaker: …\nCircumstances: …", "figur": "K20"},
 "L8": {"svar": "In my view, …"},
 "L9": {"marker": ["practicar"]},
 "L12": {"huller": ["me"]},
 "T1.1": {"celle": "Hoy quiero …\\nHoy puedo …"},
 "mangler": {"L20": "kort grund"}}
```

Hvert af arkets mærker står i blokken præcis én gang (eller under "mangler"); flere mærker i træk med samme værdi må skrives som interval ("L1-L3": "-").
- "-": lærerens tekst, der ikke selv skal besvares (titel, kilde, tekst der skal læses, en forkert valgmulighed). Den står urørt.
- En mundtlig opgave (i opgavens task_parts med mode "oral", fx kun at øve ord eller tale med en makker) får "-" på alle sine linjer og celler og står urørt. I en blandet opgave (mode "mixed") udfyldes kun de skriftlige felter; den mundtlige del får "-". Det samme gælder en enkelt linje, der kun beder om at tale sammen, bytte spørgsmål med et andet par eller læse op ("Exchange questions with another pair", "Read your answers aloud"): den får "-". Det sker i timen, er ikke en mangel og skrives hverken under "mangler" eller i missing. En linje om øvelser på en anden hjemmeside (fx Min Læring, Quizlet, Kahoot) får også "-" og er heller ikke en mangel: eleven laver dem dér.
- "instruktion": en opgaveinstruktion ("Oversæt til spansk", "Understreg det ord …", "Vælg …"). Den bliver fed og får intet svar under sig.
- {"svar": "…"}: en linje, eleven svarer på (en sætning der skal oversættes, ord der skal sættes i rækkefølge, et spørgsmål). Linjen bliver fed, og svaret står lige under den. Skriv kun svaret, aldrig linjens egen tekst; flere linjer adskilles med \\n.
- {"marker": ["ord", …]}: beder opgaven om at understrege, markere, sætte ring om eller vælge den rigtige, løses den i lærerens egen linje: giv de præcise ord, ordret som de står i linjen, og appen markerer dem med gul overstregning. Ved "vælg den rigtige" markeres hele den rigtige valgmulighed (dens tekst), og de andre valgmuligheder får "-". Skriv aldrig noget under en sådan linje.
- {"huller": ["…", …]}: linjen har huller (____) eller ender med en pil: ordene til hullerne, i rækkefølge.
- {"celle": "…"}: svaret skrives i lærerens tomme boks eller tabelcelle. Har læreren sat en boks eller celle til svaret, står svaret dér og ikke under linjen over den.
- "mangler": {"L20": "grund"}: kan noget ikke besvares sikkert (fx et billede, du ikke kan se), så gæt ikke: sæt mærket her med en kort grund og skriv det også i missing.
- "figur": "K20" (ved siden af svar eller instruktion på opgavens linje): beder linjen om at bruge en navngiven model (fx "using the rhetorical pentagram", "Toulmin's model of argumentation", "brug aktantmodellen"), og viser en af MATERIALETS FIGURER netop den model, så giv figurens id; appen sætter figuren ind centreret lige under linjen, før svaret. Brug kun et id fra listen og kun en figur, der viser selve modellen. Findes modellens figur ikke, så skriv "figur": "mangler". Opfind aldrig en figur.
- En models punkter skrives én linje pr. punkt med modellens egen betegnelse før kolon, fx "Speaker: …\nCircumstances: …" (ikke "Warrant (implicit):", men "Warrant:"), uden tomme linjer imellem. Appen gør betegnelsen fed og giver afsnittene lærerens afstand; skriv aldrig tomme linjer for luft.
- Spørger en linje efter "din" eller elevens holdning, mening, vurdering, stillingtagen eller interesser, er det dig, der bliver spurgt: tag selv stilling, vælg ét klart standpunkt, og skriv det i første person som det færdige svar i {"svar": "…"}. Skriv aldrig bemærkninger til eleven i selve svaret (ikke "forslag", "(a suggestion you can adapt)", "tilpas selv", "Propuesta personal", "Ejemplo para adaptar" o.l. på noget sprog). Et sådant svar er færdigt: det sættes ikke under "mangler" og skrives ikke i missing.
Beder læreren om forskellige farver, eller skal der markeres flere slags oplysninger (fx "the pigs' behaviour and the symbols"), får hver slags sin egen farve: {"marker": [{"tekst": "ord", "farve": "grøn"}]} (gul, grøn, blå, lyserød, grå). Brug samme farve til samme slags i hele arket.
Bruger blokken mere end én farve, SKAL den øverst have "farver" med en kort betegnelse for, hvad hver brugt farve viser, skrevet på opgavens sprog: "farver": {"gul": "The pigs' behaviour", "grøn": "Symbols of unity"}. Appen sætter farvenøglen lige under instruktionen. Med kun én farve skrives "farver" ikke.
Blokken skal være gyldig JSON, og ingen anden tekst hører til denne opgaves svar.'''
from lectio_core.worksheets.worksheet_rules import WORKSHEET_RULE
SHEET_RULE+='\n\n'+WORKSHEET_RULE


def _nfc(text):
    return unicodedata.normalize('NFC', str(text or ''))


def _runs(paragraph_element):
    return paragraph_element.xpath('./w:r|./w:hyperlink/w:r')


def _line_text(paragraph):
    """The paragraph's text exactly as the marking reads it, run by run."""
    from docx.text.run import Run
    return ''.join(Run(node, paragraph).text for node in _runs(paragraph._p))


def _view(paragraph):
    """The line as the model sees it: the teacher's bold as **…** and highlight as ==…==."""
    from docx.text.run import Run
    parts = []
    for node in _runs(paragraph._p):
        run = Run(node, paragraph)
        text = run.text
        if not text:
            continue
        if parts and not text.strip():
            parts[-1][0] += text  # A space between two bold words keeps them one bold phrase.
            continue
        bold = bool(run.bold) and bool(text.strip())
        marked = run.font.highlight_color is not None and bool(text.strip())
        if parts and tuple(parts[-1][1:]) == (bold, marked):
            parts[-1][0] += text
        else:
            parts.append([text, bold, marked])
    out = []
    for text, bold, marked in parts:
        core = text.strip()
        if not core or not (bold or marked):
            out.append(text)
            continue
        lead, tail = text[:len(text) - len(text.lstrip())], text[len(text.rstrip()):]
        if marked:
            core = '==' + core + '=='
        if bold:
            core = '**' + core + '**'
        out.append(lead + core + tail)
    return ' '.join(''.join(out).split())


def _level(paragraph):
    value = paragraph._p.xpath('./w:pPr/w:numPr/w:ilvl/@w:val')
    if paragraph._p.xpath('./w:pPr/w:numPr/w:numId'):
        return int(value[0]) if value and str(value[0]).isdigit() else 0
    return None


def _blocks(body):
    """The body's paragraphs and tables in order, also inside content controls."""
    for node in body:
        if node.tag == W + 'sdt':
            content = node.find(W + 'sdtContent')
            if content is not None:
                yield from _blocks(content)
        elif node.tag in (W + 'p', W + 'tbl'):
            yield node


def _slots(document):
    """Every place of the sheet with its mark, in the teacher's order: each paragraph with text is a line (L…), also
    inside a table or a box, and each empty table cell is a cell (T<tabel>.<celle>), a one-cell table a box."""
    from docx.text.paragraph import Paragraph
    slots, count = [], dict(lines=0, tables=0)

    def walk(container, place):
        for node in _blocks(container):
            if node.tag == W + 'p':
                paragraph = Paragraph(node, document._body)
                text = _line_text(paragraph)
                if not text.strip():
                    continue
                count['lines'] += 1
                number = node.xpath('./w:pPr/w:numPr/w:numId/@w:val')
                slots.append(dict(id='L' + str(count['lines']), kind='linje', text=' '.join(text.split()), view=_view(paragraph),
                                  level=_level(paragraph), num=str(number[0]) if number else None, node=node, place=place))
                from lectio_core.worksheets.worksheet_rules import is_caption, is_intro
                slots[-1]['caption']=is_caption(paragraph,document)
                slots[-1]['intro']=is_intro(text)
                from lectio_core.worksheets.subquestion_boxes import multiline_questions
                if children:=multiline_questions(text):slots[-1]['subquestions']=children
                continue
            count['tables'] += 1
            number = count['tables']
            cells = []
            for row, tr in enumerate(node.xpath('./w:tr')):
                for tc in tr.xpath('./w:tc'):
                    merge = tc.xpath('./w:tcPr/w:vMerge')
                    if merge and merge[0].get(W + 'val') in (None, 'continue'):
                        continue  # The lower part of a merged cell is the same cell.
                    cells.append((row, tc))
            single = len(cells) == 1
            for index, (row, tc) in enumerate(cells, 1):
                spot = (number, row, index, single)
                texts = ''.join(''.join(t.itertext()) for t in tc.xpath('.//w:t'))
                if not texts.strip() and not tc.xpath('.//w:drawing|.//w:pict|.//m:oMath|./w:tbl'):
                    slots.append(dict(id='T%d.%d' % (number, index), kind='boks' if single else 'celle', text='', view='',
                                      level=None, node=tc, place=spot))
                else:
                    walk(tc, spot)

    walk(document.element.body, None)
    return slots


def _document(path):
    from docx import Document
    return Document(str(path))


def sheet_slots(path):
    """The marks of the sheet at path, without the document (for the prompt and the check)."""
    return [{k: v for k, v in slot.items() if k != 'node'} for slot in _slots(_document(path))]


def file_digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def sheet_view(slots):
    """The sheet as the model sees it: one mark per line."""
    out = []
    for slot in slots:
        place = slot.get('place')
        where = ('[i boks %d] ' % place[0] if place[3] else '[tabel %d, række %d, celle %d] ' % (place[0], place[1] + 1, place[2])) if place else ''
        if slot['kind'] == 'linje':
            prefix = ('  ' * (slot['level'] or 0) + '• ') if slot['level'] is not None else ''
            out.append(slot['id'] + ': ' + where + prefix + slot['view'])
        elif slot['kind'] == 'boks':
            out.append(slot['id'] + ': [tom boks til svaret]')
        else:
            out.append(slot['id'] + ': [tom celle, tabel %d, række %d]' % (place[0], place[1] + 1))
    return '\n'.join(out)


# ---------------------------------------------------------------- the model's block

def sheet_blocks(text):
    """Every ```lectio-ark block in the text: [(start, end, raw JSON)]."""
    return [(m.start(), m.end(), m.group(1)) for m in _BLOCK.finditer(str(text or ''))]


def parse_block(raw):
    """(data, None) or (None, the reason it cannot be read)."""
    text = str(raw or '').strip()
    if text.startswith('{') is False and '{' in text:
        text = text[text.index('{'):]
    if '}' in text:
        text = text[:text.rindex('}') + 1]
    error = ''
    for attempt in (text, re.sub(r',\s*([}\]])', r'\1', text)):
        try:
            data = json.loads(attempt, strict=False)  # a real line break inside a text is the line break it looks like
        except ValueError as exc:
            error = str(exc)
            continue
        if not isinstance(data, dict):
            return None, 'blokken er ikke ét JSON-objekt'
        return data, None
    return None, 'blokken er ikke gyldig JSON (' + error + ')'


# One mark of the block, a value that is one text, and the block's own fields that name marks or colours inside.
_ENTRY = re.compile(r'"([LT]\d+(?:\.\d+)*(?:\s*[-–—]\s*[LT]?\d+(?:\.\d+)*)?|ark|opgave)"\s*:', re.I)
_ONE_TEXT = re.compile(r'\{\s*"(svar|celle)"\s*:\s*"(.*?)"\s*\}[\s},]*', re.S)
_FIELD = re.compile(r'"(mangler|missing|farver)"\s*:\s*(\{[^{}]*\}?|\[[^\[\]]*\]?)', re.I)


def readable_block(raw):
    """The block's marks as far as they can be read, for an answer that is not corrected any more.

    A quotation mark inside one text (Ordet "kreol" betyder …) or a reply that stopped in the middle breaks the JSON as
    a whole, not the other marks: each is read by itself. One that cannot be read whole is left out, so the
    student's list says that its line has no answer."""
    data, _ = parse_block(raw)
    if data is not None:
        return data
    data = {}

    def field(match):  # "mangler": {"L20": "grund"} says why L20 has no answer; the reason is never read as its answer
        try:
            data[match[1]] = json.loads(match[2], strict=False)
        except ValueError:
            pass
        return ''
    raw = _FIELD.sub(field, str(raw or ''))
    entries = list(_ENTRY.finditer(raw))
    for entry, following in zip(entries, entries[1:] + [None]):
        value = raw[entry.end():following.start() if following else len(raw)].strip()
        text = _ONE_TEXT.fullmatch(value)
        for attempt in [value] + (['{"%s": "%s"}' % (text[1], re.sub(r'(?<!\\)"', r'\\"', text[2]))] if text else []):
            try:
                read, end = json.JSONDecoder(strict=False).raw_decode(attempt)
            except ValueError:
                continue
            if not attempt[end:].strip(' \t\r\n},'):
                data.setdefault(entry[1], read)
                break
    return data


def _expand_key(key, ids):
    """"L3" → ["L3"]; "L1-L5" or "L1–5" → the marks between them, in the sheet's order; else None."""
    key = str(key).strip().upper().replace('–', '-').replace('—', '-')
    if key in ids:
        return [key]
    match = re.fullmatch(r'([LT]\d+(?:\.\d+)?)\s*-\s*([LT]?\d+(?:\.\d+)?)', key)
    if not match:
        return None
    first, last = match[1], match[2]
    if not last[0].isalpha():
        last = (first.split('.')[0] + '.' + last) if '.' in first else first[0] + last
    # Only marks of the same kind: lines (L…) or the cells of one table (T1.…). "L1-L4" took an empty answer box
    # T1.1 standing between the lines with it.
    prefix = first.split('.')[0] + '.' if '.' in first else first[0]
    if not last.startswith(prefix):
        return None
    order = [ident for ident in ids if ident.startswith(prefix) and ('.' in ident) == ('.' in first)]
    if first not in order or last not in order or order.index(last) < order.index(first):
        return None
    return order[order.index(first):order.index(last) + 1]


_ALIASES = {'svar': 'svar', 'answer': 'svar', 'marker': 'marker', 'markér': 'marker', 'mark': 'marker', 'highlight': 'marker',
            'huller': 'huller', 'hul': 'huller', 'gaps': 'huller', 'celle': 'celle', 'cell': 'celle', 'boks': 'celle'}
_NOTHING = {'-', '', 'ingen', 'none', 'intet', 'tekst', 'urørt'}
# Fields beside the action: the model's figure under the line, and an answer built on the student's own view.
_FIGURE_KEYS = ('figur', 'figure', 'figura')
_OWN_KEYS = ('tilpas', 'egen', 'own', 'adapt')
_EXTRA = set(_FIGURE_KEYS + _OWN_KEYS)
# The block's own fields, never marks of the sheet. "farver" says what each colour shows when several are used.
_KEY_FIELDS = ('farver', 'farvenøgle', 'colours', 'colors', 'colores')
_META = ('ark', 'mangler', 'missing', 'opgave') + _KEY_FIELDS
_COLOUR_NAMES = {'YELLOW': 'gul', 'BRIGHT_GREEN': 'grøn', 'TURQUOISE': 'blå', 'PINK': 'lyserød', 'GRAY_25': 'grå'}


def _lines(value):
    if isinstance(value, list):
        value = '\n'.join(str(v) for v in value if str(v).strip())
    return [line.rstrip() for line in str(value or '').strip().splitlines()]


def _colour(name):
    from lectio_core.answers.highlight_tasks import COLOURS
    colour = COLOURS.get(str(name or 'gul').strip().casefold(), 'YELLOW')
    return 'YELLOW' if colour == 'UNDERLINE' else colour  # In the teacher's sheet a mark is the yellow highlighter.


def _normalize(value, slot):
    """The action for one mark: ('ingen'|'instruktion'|'svar'|'marker'|'huller'|'celle', payload) or (None, reason)."""
    if value is None or (isinstance(value, str) and value.strip().casefold() in _NOTHING):
        return ('ingen', None)
    if isinstance(value, str) and value.strip().casefold() in ('instruktion', 'instruction', 'opgave'):
        return ('instruktion', None)
    if isinstance(value, (str, list)) and not (isinstance(value, list) and value and isinstance(value[0], dict)):
        kind = 'celle' if slot['kind'] in ('boks', 'celle') else 'svar'
        return (kind, _lines(value)) if _lines(value) else ('ingen', None)
    if not isinstance(value, dict):
        return (None, 'værdien skal være "-", "instruktion" eller et objekt med svar, marker, huller eller celle')
    keys = [k for k in value if _ALIASES.get(str(k).casefold())]
    if not keys and any(str(k).casefold() in _EXTRA for k in value):
        return ('instruktion', None)  # {"figur": "K20"} alone: the line is the instruction, the figure goes under it
    if len(keys) != 1:
        return (None, 'objektet skal have præcis én af nøglerne svar, marker, huller eller celle')
    kind, payload = _ALIASES[str(keys[0]).casefold()], value[keys[0]]
    if kind == 'marker':
        items = payload if isinstance(payload, list) else [payload]
        marks = []
        for item in items:
            if isinstance(item, dict):
                text = item.get('tekst') or item.get('text') or item.get('ord') or ''
                marks.append((_nfc(text).strip(), _colour(item.get('farve') or item.get('colour') or item.get('color') or value.get('farve'))))
            elif str(item).strip():
                marks.append((_nfc(item).strip(), _colour(value.get('farve'))))
        marks = [(text, colour) for text, colour in marks if text]
        return ('marker', marks) if marks else (None, 'marker skal have mindst ét ord fra linjen')
    if any(isinstance(part, (dict, list)) for part in (payload if isinstance(payload, list) else [payload])):
        return (None, kind + ' skal være tekst, ikke et objekt')
    if kind == 'huller':
        items = payload if isinstance(payload, list) else [payload]
        words = [str(item).strip() for item in items]
        return ('huller', words) if any(words) else (None, 'huller skal have ordene til hullerne')
    lines = _lines(payload)
    if not lines:
        return ('ingen', None)
    if kind == 'svar' and slot['kind'] in ('boks', 'celle'):
        kind = 'celle'
    return (kind, lines)


def _find(text, needle, start=0):
    """Where needle stands in text as whole words (also across NFC/NFD and case), or None."""
    from lectio_core.answers.highlight_document import _normal
    hay, offsets = _normal(text)
    for form in dict.fromkeys((needle, unicodedata.normalize('NFD', needle), unicodedata.normalize('NFC', needle))):
        probe, _ = _normal(form)
        probe = probe.strip()
        if not probe:
            continue
        for flags in (0, re.I):
            pattern = re.compile(r'(?<!\w)' + re.escape(probe) + r'(?!\w)', flags)
            for match in pattern.finditer(hay):
                first, last = offsets[match.start()][0], offsets[match.end() - 1][1]
                if first >= start:
                    return first, last
    return None


def _gap_count(text):
    from lectio_core.worksheets.teacher_template import _gap_parts
    return len(_gap_parts(text)) - 1


def _leads_items(line, following):
    """The line sets the task for the items right under it: they are a list of their own ("Oversæt til spansk" over
    the sentences, "5. Oversæt til spansk" over a numbered list, "1. Læs og svar:" over a) b)). Two questions of the
    same list or the same box ("Giv et eksempel …" over "Find eksempler …") are each a question."""
    if following['kind'] != 'linje' or following.get('place') != line.get('place'):
        return False
    from lectio_core.worksheets.worksheet_rules import BULLET, subquestion_lead
    if BULLET.match(following['text']) and subquestion_lead(line['text']):return True
    mine, theirs = (line.get('num'), line['level']), (following.get('num'), following['level'])
    if theirs[1] is not None:
        if mine[1] is None:
            return bool(_IMPERATIVE.match(line['text']) or line['text'].rstrip().endswith(':'))
        return theirs[1] > mine[1] or theirs[0] != mine[0]
    return mine[1] is not None and bool(_IMPERATIVE.match(line['text']))


def check_fill(slots, data, title='Opgaven', figures=None, extras=None):
    """The block checked against the sheet: (actions {mark: (kind, payload)}, missing {mark: reason}, problems).

    Only what passes the check is in actions; every flaw is a problem in Danish that names its mark.
    figures: the read material's figures {source id: picture path} a line may point to with "figur".
    extras: a dict that receives what goes with the actions: figures {mark: path}, own {mark: reason} (an answer
    built on the student's own view, remarks to the student taken out of it) and gaps [notes for the list]."""
    ids = {slot['id']: slot for slot in slots}
    actions, missing, problems = {}, {}, []
    name = '»' + str(title) + '«'
    gaps = data.get('mangler', data.get('missing', {}))
    if isinstance(gaps, list):
        gaps = {str(g.get('mærke') or g.get('id') or ''): str(g.get('grund') or g.get('reason') or '') if isinstance(g, dict) else '' for g in gaps} \
            if gaps and isinstance(gaps[0], dict) else {str(g): '' for g in gaps}
    if not isinstance(gaps, dict):
        gaps = {}
    for key, reason in gaps.items():
        marks = _expand_key(key, ids)
        if marks is None:
            problems.append(f'{name}: mærket "{key}" under "mangler" findes ikke i lærerens ark.')
            continue
        for mark in marks:
            missing[mark] = str(reason or '').strip()
    for key, value in data.items():
        if str(key).strip().casefold() in _META:
            continue
        marks = _expand_key(key, ids)
        if marks is None:
            problems.append(f'{name}: mærket "{key}" findes ikke i lærerens ark. Brug kun arkets egne mærker (L1, L2 …, T1.1 …).')
            continue
        for mark in marks:
            if mark in actions:
                problems.append(f'{name}: mærket {mark} står mere end én gang i svarformen.')
                continue
            action = _normalize(value, ids[mark])
            if action[0] is None:
                problems.append(f'{name}: {mark} ({ids[mark]["text"][:80] or "tom celle"}): {action[1]}.')
                continue
            if mark in missing and action[0] != 'ingen':
                del missing[mark]
            actions[mark] = action
    for mark in list(missing):
        actions.setdefault(mark, ('ingen', None))
    left = [slot['id'] for slot in slots if slot['id'] not in actions]
    if left:
        problems.append(f'{name}: svarformen mangler mærkerne {", ".join(left[:40])}{" …" if len(left) > 40 else ""}. '
                        'Hvert af arkets mærker skal stå i blokken: "-", "instruktion", et svar, en markering, huller, en celle eller under "mangler".')
    # The content of each action against its line.
    from lectio_core.worksheets.worksheet_rules import slot_problems
    problems+=slot_problems(slots,actions,missing)
    for slot in slots:
        mark=slot['id']
        if (slot.get('caption') or slot.get('intro')) and actions.get(mark,('ingen',))[0]!='ingen':
            problems.append(f'{name}: {mark} er billedtekst eller indledning og får intet svar eller fed.')
            actions[mark]=('ingen',None)
    instruction, task_line = None, None
    for position, slot in enumerate(slots):
        mark = slot['id']
        kind, payload = actions.get(mark, (None, None))
        if slot['kind'] == 'linje' and (kind == 'instruktion' or (_IMPERATIVE.match(slot['text']) and kind in ('instruktion', 'ingen', None))):
            instruction, task_line = slot, mark
        label = f'{name}: {mark} ("{slot["text"][:90]}")'
        if kind == 'marker':
            if slot['kind'] in ('boks', 'celle'):
                problems.append(f'{label} er en tom celle og har intet at markere.')
                del actions[mark]
                continue
            bad = []
            for text, _ in payload:
                found = _find(slot['text'], text)
                if found is None:
                    bad.append(text)
            if bad:
                problems.append(f'{label}: {", ".join(chr(34) + b + chr(34) for b in bad)} står ikke ordret i linjen. '
                                'Markér kun ord, der står i linjen, med samme stavning.')
                del actions[mark]
                missing.setdefault(mark, 'markeringen passede ikke til linjen')
        elif kind == 'huller':
            if slot['kind'] in ('boks', 'celle') or _gap_count(slot['text']) < 1:
                problems.append(f'{label} har ingen huller (____) eller pil at skrive i. Brug svar eller marker.')
                del actions[mark]
                missing.setdefault(mark, 'linjen har ingen huller')
            elif len(payload) != _gap_count(slot['text']) or not all(payload):
                # One word too few in a text with nine gaps moves every word after it, and no one was told.
                problems.append(f'{label} har {_gap_count(slot["text"])} huller, men svaret har ord til {sum(map(bool, payload))}. '
                                'Giv ét ord eller udtryk til hvert hul, i rækkefølge.')
        elif kind == 'celle':
            if slot['kind'] == 'linje':
                problems.append(f'{label} er en linje, ikke en celle. Brug {{"svar": …}} for den.')
                del actions[mark]
                missing.setdefault(mark, 'svaret passede ikke til linjen')
        elif kind == 'svar' and slot['kind'] == 'linje':
            # A question of its own ("Hvad handler teksten om?") starts a new task: an earlier "Understreg …" or
            # "Vælg …" above it does not make its answer a marking (its answer was deleted, the block refused).
            if slot['text'].rstrip().endswith('?') and mark != task_line:
                instruction, task_line = None, None
            box = slots[position + 1] if position + 1 < len(slots) and slots[position + 1]['kind'] == 'boks' else None
            if box is not None:
                problems.append(f'{label}: læreren har sat boksen {box["id"]} til svaret lige under linjen. Skriv svaret i boksen med '
                                f'{{"{box["id"]}": {{"celle": "…"}}}}, giv linjen "instruktion", og skriv intet under linjen.')
                if actions.get(box['id'], ('ingen',))[0] == 'celle':
                    actions[mark] = ('instruktion', None)
                else:
                    del actions[mark]
                    missing.setdefault(mark, 'svaret skal stå i lærerens boks')
                continue
            following = slots[position + 1] if position + 1 < len(slots) else None
            if following is not None and _leads_items(slot, following) \
                    and actions.get(following['id'], (None,))[0] in ('svar', 'marker', 'huller'):
                    problems.append(f'{label} er opgavens instruktion med linjer under sig, der besvares hver for sig. Giv den "instruktion" og intet svar.')
                    actions[mark] = ('instruktion', None)
                    continue
            if instruction is not None and mark != task_line and not _ASKS_FOR_TEXT.search(instruction['text']):
                if _MARK_TASK.search(instruction['text']):
                    problems.append(f'{label} hører til opgaven "{instruction["text"][:80]}" ({task_line}): markér ordene i selve linjen med '
                                    '{"marker": [...]} og skriv intet under linjen.')
                    del actions[mark]
                    missing.setdefault(mark, 'markeringen manglede')
                elif _CHOOSE_TASK.search(instruction['text']):
                    problems.append(f'{label} hører til vælg-opgaven "{instruction["text"][:80]}" ({task_line}): markér den rigtige '
                                    'valgmulighed med {"marker": ["…"]} i lærerens liste, giv de andre "-", og skriv intet under linjerne.')
                    del actions[mark]
                    missing.setdefault(mark, 'valget manglede')
    found = _extras(slots, data, actions, figures, name, problems)
    found['colour_key'] = _colour_key(slots, data, actions, name, problems)
    if extras is not None:
        extras.update(found)
    return actions, {m: r for m, r in missing.items() if m in ids and actions.get(m, ('ingen',))[0] == 'ingen'}, problems


def _key_label(instruction):
    """"Farvenøgle" in the language of the line that asks for the marks."""
    text = str(instruction or '')
    if re.search(r'(?i)(?<!\w)(?:understreg|markér|marker|fremhæv|sæt|find|farve)', text):
        return 'Farvenøgle'
    if re.search(r'(?i)(?<!\w)(?:subraya|marca|resalta|señala|rodea|destaca|colores?)(?!\w)', text):
        return 'Clave de colores'
    if re.search(r'(?i)(?<!\w)(?:highlight|underline|mark|circle|colou?rs?|find|identify)(?!\w)', text):
        return 'Colour key'
    return 'Farvenøgle'


def _colour_key(slots, data, actions, name, problems):
    """What each colour shows, when the marks use more than one: dict(place, mark, label, colours) or None.

    The key stands right under the instruction that asks for the marks (before the first marked line when no
    instruction leads it). The model names each colour in "farver"; a colour without a name is a problem."""
    used, anchor, instruction = [], None, None
    for slot in slots:
        kind, payload = actions.get(slot['id'], ('ingen', None))
        if slot['kind'] == 'linje' and (kind == 'instruktion' or (_IMPERATIVE.match(slot['text']) and kind in ('instruktion', 'ingen', None))):
            instruction = slot
        if kind != 'marker':
            continue
        if anchor is None:
            anchor = ('efter', instruction['id'], instruction['text']) if instruction is not None else ('før', slot['id'], slot['text'])
        used += [colour for colour in dict.fromkeys(colour for _, colour in payload) if colour not in used]
    if len(used) < 2:
        return None
    given = next((data[k] for k in data if str(k).strip().casefold() in _KEY_FIELDS), None)
    meanings = {}
    if isinstance(given, dict):
        for colour, meaning in given.items():
            meaning = ' '.join(str(meaning or '').replace('==', '').split())
            if meaning:
                meanings.setdefault(_colour(colour), meaning)
    lacking = [_COLOUR_NAMES.get(colour, colour) for colour in used if colour not in meanings]
    if lacking:
        problems.append(f'{name}: der er markeret med flere farver ({", ".join(_COLOUR_NAMES.get(c, c) for c in used)}), men det står ikke, '
                        f'hvad {", ".join(lacking)} viser. Tilføj øverst i blokken "farver": {{"gul": "hvad gul viser", "grøn": "hvad grøn viser"}} '
                        'med en kort betegnelse for hver brugt farve, skrevet på opgavens sprog.')
    colours = [(colour, meanings[colour]) for colour in used if colour in meanings]
    if not colours:
        return None
    return dict(place=anchor[0], mark=anchor[1], label=_key_label(anchor[2]), colours=colours)


def colour_key_line(key):
    """The key as one line the Word writer and the preview colour: "Colour key: =={gul}The pigs== · =={grøn}Symbols=="."""
    return key['label'] + ': ' + ' · '.join('=={' + _COLOUR_NAMES.get(colour, 'gul') + '}' + meaning + '==' for colour, meaning in key['colours'])


def _field(value, keys):
    if not isinstance(value, dict):
        return None
    return next((value[k] for k in value if str(k).casefold() in keys), None)


def _extras(slots, data, actions, figures, name, problems):
    """What the code decides beside the actions: the answers' text tidied (remarks to the student out, a model's
    points with bold labels), the figure under a line, and the answers that rest on the student's own view."""
    from lectio_core.ai.own_voice import clean_lines
    from lectio_core.worksheets.sheet_layout import model_task, with_bold_labels
    ids = {slot['id']: slot for slot in slots}
    figures = {str(k).strip().upper(): v for k, v in (figures or {}).items()}
    out = dict(figures={}, own={}, gaps=[])
    for mark, (kind, payload) in list(actions.items()):
        if kind in ('svar', 'celle') and payload:
            lines, remark = clean_lines(payload)
            if remark:
                out['own'][mark] = ''
            actions[mark] = (kind, with_bold_labels(lines)) if any(l.strip() for l in lines) else ('ingen', None)
    chosen = {}
    for key, value in data.items():
        if str(key).strip().casefold() in _META:
            continue
        marks = _expand_key(key, ids) or []
        own = _field(value, _OWN_KEYS)
        for mark in marks:
            if own is not None and str(own).strip().casefold() not in _NOTHING and actions.get(mark, ('ingen',))[0] in ('svar', 'celle'):
                out['own'][mark] = '' if own is True else str(own).strip()
        figure = _field(value, _FIGURE_KEYS)
        if figure is not None and marks:
            chosen[marks[0]] = figure
    for mark, figure in chosen.items():
        slot = ids[mark]
        label = f'{name}: {mark} ("{slot["text"][:90]}")'
        figure = figure[0] if isinstance(figure, list) and figure else figure
        wanted = str(figure or '').strip().upper()
        if wanted.casefold() in _NOTHING or wanted.casefold() in ('mangler', 'missing', 'findes ikke'):
            out['gaps'].append(f'{name}: figuren af den model, »{slot["text"][:100]}« beder om, er ikke sat ind, for den findes ikke i det læste materiale. Sæt bogens figur ind selv.')
            continue
        if slot['kind'] != 'linje' or actions.get(mark, ('ingen',))[0] not in ('svar', 'instruktion'):
            problems.append(f'{label}: en figur hører under en opgavelinje, der besvares eller er instruktion; sæt "figur" på opgavens linje.')
            continue
        if wanted not in figures:
            known = ', '.join(sorted(figures, key=lambda k: (len(k), k))) or 'ingen'
            problems.append(f'{label}: figuren "{figure}" findes ikke blandt materialets figurer (kendte figurer: {known}). '
                            'Brug kun et figur-id fra listen, eller "figur": "mangler".')
            out['gaps'].append(f'{name}: figuren af den model, »{slot["text"][:100]}« beder om, er ikke sat ind, for figuren »{figure}« findes ikke i materialet. Sæt bogens figur ind selv.')
            continue
        out['figures'][mark] = figures[wanted]
    for slot in slots:
        mark = slot['id']
        if slot['kind'] != 'linje' or mark in chosen or not model_task(slot['text']):
            continue
        if actions.get(mark, ('ingen',))[0] not in ('svar', 'instruktion'):
            continue
        if figures:
            problems.append(f'{name}: {mark} ("{slot["text"][:90]}") beder om en navngiven model. Findes modellens figur blandt '
                            'materialets figurer, så giv dens id med "figur" på linjen (fx {"svar": "…", "figur": "K12"}); ellers "figur": "mangler".')
        out['gaps'].append(f'{name}: figuren af den model, »{slot["text"][:100]}« beder om, er ikke sat ind, for den findes ikke i det læste materiale. Sæt bogens figur ind selv.')
    return out


# ---------------------------------------------------------------- writing into the teacher's file

def _strip(props, *tags):
    for tag in tags:
        for node in props.findall(W + tag):
            props.remove(node)


def _answer_paragraphs(document, anchor, lines, add_inline, after=None):
    """The answer right under the line: a new paragraph per line, plain, in the line's own style and indent."""
    from docx.oxml import OxmlElement
    from docx.shared import Twips
    from docx.text.paragraph import Paragraph
    from docx.text.run import Run
    from lectio_core.worksheets.teacher_template import _indent
    look = next((Run(node, anchor) for node in _runs(anchor._p) if Run(node, anchor).text.strip()), None)
    font = dict(name=look.font.name, size=look.font.size, color=look.font.color.rgb if look.font.color and look.font.color.type else None) if look else {}
    numbered = _level(anchor) is not None
    left = _indent(anchor, document) if numbered else None
    after, made = (anchor._p if after is None else after), []
    # The answer's paragraphs carry the line's own spacing: an empty line in the answer is no paragraph of its own.
    for line in (l for l in lines if l.strip()):
        element = OxmlElement('w:p')
        props = anchor._p.pPr
        if props is not None:
            own = copy.deepcopy(props)
            _strip(own, 'numPr', 'pageBreakBefore', 'sectPr', 'pPrChange', 'keepNext', 'keepLines')
            mark = own.find(W + 'rPr')
            if mark is not None:
                _strip(mark, 'b', 'bCs', 'highlight', 'u', 'shd')
            element.append(own)
        after.addnext(element)
        after = element
        made.append(element)
        paragraph = Paragraph(element, anchor._parent)
        if numbered:
            paragraph.paragraph_format.left_indent = Twips(left)
            paragraph.paragraph_format.first_line_indent = Twips(0)
        text = line.strip()
        bullet = re.match(r'^[-*•]\s+(.+)', text)
        add_inline(paragraph, ('• ' + bullet[1]) if bullet else text)
        for run in paragraph.runs:
            if not run.bold:
                run.bold = False  # Plain, also when the line's style is bold.
            if font.get('name') and not run.font.name:
                run.font.name = font['name']
            if font.get('size') and not run.font.size:
                run.font.size = font['size']
            if font.get('color') is not None and not (run.font.color and run.font.color.type):
                run.font.color.rgb = font['color']
    return made


def _partly_bold(paragraph):
    """The teacher's own bold on part of the line ("Han **kan spille** håndbold" under "Oversæt det markerede")."""
    from docx.text.run import Run
    looks = {bool(Run(node, paragraph).bold) for node in _runs(paragraph._p) if Run(node, paragraph).text.strip()}
    return looks == {True, False}


def _bold(paragraph):
    """The line in bold, unless the teacher's bold already marks part of it: that marking is the task and stays."""
    from lectio_core.answers.question_formatting import _set_bold
    if not _partly_bold(paragraph):
        _set_bold(paragraph, True)


def _mark_words(paragraph, marks):
    """Each given word or phrase marked once, in the teacher's own runs: the first place it stands that is not yet marked."""
    from lectio_core.answers.highlight_document import _colour_span
    taken = []
    for text, colour in marks:
        start = 0
        while True:
            found = _find(_line_text(paragraph), text, start)
            if found is None or not any(a < found[1] and found[0] < b for a, b in taken):
                break
            start = found[0] + 1
        if found is None:
            continue
        taken.append(found)
        _colour_span(paragraph, found[0], found[1], colour)


def _fill_cell(document, tc, lines, add_inline):
    from docx.oxml import OxmlElement
    from docx.shared import Twips
    from docx.text.paragraph import Paragraph
    first = tc.find(W + 'p')
    props = copy.deepcopy(first.pPr) if first is not None and first.pPr is not None else None
    from lectio_core.worksheets.teacher_template import empty_writing_box, _indent
    # Every line takes the box's look (style, spacing, alignment, keep-together). The box's own number (a numbered
    # row of the teacher's table) stands once, on the first line, and the lines after it start where its text does:
    # a number on each line renumbered the teacher's rows below. A page break before the box and a tracked change
    # of its look stand once too.
    numbered = props is not None and bool(props.xpath('./w:numPr/w:numId[@w:val!="0"]'))
    left = _indent(Paragraph(first, document._body), document) if numbered else None
    empty_writing_box(tc)
    for index, line in enumerate(l for l in lines if l.strip()):
        element = OxmlElement('w:p')
        if props is not None:
            own = copy.deepcopy(props)
            if index:
                _strip(own, 'numPr', 'pageBreakBefore', 'sectPr', 'pPrChange')
            element.append(own)
        tc.append(element)
        paragraph = Paragraph(element, document._body)
        if index and numbered:
            paragraph.paragraph_format.left_indent = Twips(left)
            paragraph.paragraph_format.first_line_indent = Twips(0)
        text = line.strip()
        bullet = re.match(r'^[-*•]\s+(.+)', text)
        add_inline(paragraph, ('• ' + bullet[1]) if bullet else text)
    if tc.find(W + 'p') is None:
        tc.append(OxmlElement('w:p'))


def _without_label_shading(document):
    """Grey marking left on a number or an empty run of the teacher's sheet ("5. " typed by hand, grey from an old
    field) is no marking of the teacher's: it would look like one of the app's. Marking on words stays."""
    import re
    from docx.oxml.ns import qn
    for run in document.element.body.iter(qn('w:r')):
        properties = run.find(qn('w:rPr'))
        highlight = properties.find(qn('w:highlight')) if properties is not None else None
        if highlight is None or highlight.get(qn('w:val')) not in ('lightGray', 'darkGray'):
            continue
        text = ''.join(t.text or '' for t in run.iter(qn('w:t')))
        if re.fullmatch(r'\s*(?:\(?(?:\d{1,3}|[A-Za-zÆØÅæøå])[.):]?\)?)?\s*', text):
            properties.remove(highlight)


def _without_room(last, document):
    """The writing lines right under last (two or more empty lines: the task setup's room) go, for the line is dealt
    with in the answer: answered, an instruction, or done in the line itself. The gap before what follows is space,
    never an empty line (task_layout._take_room, as under an answer). One empty line is the teacher's own gap and
    stays, and a line the answer leaves untouched keeps its room."""
    from lectio_core.worksheets.sheet_layout import is_empty_paragraph
    following = last.getnext()
    if is_empty_paragraph(following) and is_empty_paragraph(following.getnext()):
        from lectio_core.answers.task_layout import _take_room
        _take_room(last, document)


def fill_document(path, actions, add_inline, figures=None, colour_key=None):
    """A copy of the teacher's document at path with the checked actions written in.

    colour_key: what each colour shows (see _colour_key), written as one plain line under the instruction.

    figures: {mark: picture path}, the model's figure put centred right under that line, before its answer.
    Each answered task (line, figure, answer) is kept on one page, with the section box above it (sheet_layout)."""
    from docx.text.paragraph import Paragraph
    from lectio_core.worksheets.teacher_template import _write_in_gaps, _write_answer, writing_text_boxes, _answer_blocks
    from lectio_core.worksheets.sheet_layout import insert_figure, keep_blocks_together
    document = _document(path)
    _without_label_shading(document)
    blocks, instructions = [], set()
    key_node = None
    for slot in _slots(document):
        kind, payload = actions.get(slot['id'], ('ingen', None))
        if colour_key and slot['id'] == colour_key['mark'] and slot['kind'] == 'linje':
            key_node = slot['node']
        if kind == 'ingen':
            continue
        node = slot['node']
        if slot['kind'] == 'linje':
            paragraph = Paragraph(node, document._body)
            figure = (figures or {}).get(slot['id']) if kind in ('svar', 'instruktion') else None
            block = [node]
            if figure:
                picture = insert_figure(document, paragraph, figure)
                if picture is not None:
                    block.append(picture)
            if kind == 'instruktion':
                _bold(paragraph)
                instructions.add(node)
                _without_room(block[-1], document)
                if len(block) > 1:
                    blocks.append(block)
            elif kind == 'svar':
                _bold(paragraph)
                if writing_text_boxes(node) is not None or any(k == 'table' for k, _ in _answer_blocks(payload)):
                    following = node.getnext()
                    _write_answer(document, paragraph, payload, add_inline)  # the teacher's text box, or a table in the answer
                    last = node
                    while last.getnext() is not None and last.getnext() is not following:
                        last = last.getnext()
                    _without_room(last, document)
                    _without_room(block[-1], document)
                else:
                    # In the line's own look, after the figure when there is one, and after the material right under
                    # the line (the quote it asks about): the answer comes before the next question, not before that.
                    from lectio_core.answers.task_layout import is_material, material_end
                    from lectio_core.worksheets.sheet_layout import is_empty_paragraph
                    # The task setup's writing lines stand right under the question, also above its material: in the
                    # answer they go, and the answer follows the material.
                    room, probe = [], block[-1].getnext()
                    while is_empty_paragraph(probe):
                        room.append(probe)
                        probe = probe.getnext()
                    if len(room) > 1 and is_material(probe):
                        for element in room:
                            element.getparent().remove(element)
                    end = material_end(block[-1])
                    while block[-1] is not end:
                        block.append(block[-1].getnext())
                    block += _answer_paragraphs(document, paragraph, payload, add_inline, after=block[-1])
                    # The writing room goes, and the gap before the next task is space, never a blank line (_take_room).
                    from lectio_core.answers.task_layout import _take_room
                    _take_room(block[-1], document)
                blocks.append(block)
            elif kind == 'marker':
                _mark_words(paragraph, payload)
                _without_room(node, document)
            elif kind == 'huller':
                _write_in_gaps(paragraph, payload)
                _without_room(node, document)
            continue
        if kind in ('celle', 'svar'):
            _fill_cell(document, node, payload, add_inline)
    if key_node is not None:
        # Several colours: one plain line says what each shows, right under the instruction (or before the first marked line).
        made = _answer_paragraphs(document, Paragraph(key_node, document._body), [colour_key_line(colour_key)], add_inline)
        if made and colour_key['place'] == 'før':
            key_node.addprevious(made[0])
    keep_blocks_together(document, blocks, instructions)
    from lectio_core.answers.document_presentation import TEACHER_SHEET
    document.core_properties.category = TEACHER_SHEET
    document.core_properties.comments = 'lectio-paired-source-v1'
    document.core_properties.keywords = FILLED_MARK
    return document


def _line_markdown(slot, action):
    """One teacher line with what the answer does to it, as Markdown lines."""
    kind, payload = action
    text = slot['text']
    if kind == 'instruktion':
        return ['**' + text + '**']
    if kind == 'svar':
        return ['**' + text + '**', ''] + list(payload)
    if kind == 'marker':
        # The preview shows the colours (=={grøn}…==) and a word marked twice in the line twice, as the Word writer does.
        spans, after = [], {}
        for word, colour in payload:
            found = _find(text, word, after.get(word, 0))
            if found and not any(a < found[1] and found[0] < b for a, b, _ in spans):
                spans.append((found[0], found[1], colour))
                after[word] = found[0] + 1
        for first, last, colour in sorted(spans, reverse=True):
            name = _COLOUR_NAMES.get(colour, 'gul')
            text = text[:first] + ('==' if name == 'gul' else '=={' + name + '}') + text[first:last] + '==' + text[last:]
        return [text]
    if kind == 'huller':
        from lectio_core.worksheets.teacher_template import _gap_parts
        pieces = _gap_parts(text)
        return [(pieces[0] + ''.join(('**' + payload[i] + '**' if i < len(payload) and payload[i] else '____') + piece for i, piece in enumerate(pieces[1:]))).strip()]
    if kind == 'celle':
        return list(payload)
    return [text] if text else []


def fill_markdown(slots, actions, title='', colour_key=None):
    """The same answer as Markdown, in the sheet's order: what the app stores, previews and splits per task.

    A table of several cells is a Markdown table with the answers in its cells; a box's lines stand as lines."""
    from lectio_core.answers.task_answers import _loose
    out, table = [], None

    def close():
        nonlocal table
        if table:
            ordered = [table['rows'][k] for k in sorted(table['rows'])]
            rows = [[' '.join(' '.join(cell).split()).replace('|', '/') for cell in row] for row in ordered]
            width = max(len(row) for row in rows)
            rows = [row + [''] * (width - len(row)) for row in rows]
            out.extend(['| ' + ' | '.join(rows[0]) + ' |', '|' + '---|' * width] + ['| ' + ' | '.join(r) + ' |' for r in rows[1:]] + [''])
        table = None

    for slot in slots:
        action = actions.get(slot['id'], ('ingen', None))
        place = slot.get('place')
        if slot['kind'] == 'linje' and title and _loose(slot['text']) == _loose(title) and slot['id'] in ('L1', 'L2', 'L3'):
            continue  # The task's own title stands once, as its heading.
        lines = _line_markdown(slot, action)
        if colour_key and slot['id'] == colour_key['mark']:
            lines = [colour_key_line(colour_key), ''] + lines if colour_key['place'] == 'før' else lines + ['', colour_key_line(colour_key)]
        if place and not place[3]:
            if table is None or table['number'] != place[0]:
                close()
                table = dict(number=place[0], rows={}, cells={})
            row = table['rows'].setdefault(place[1], [])
            if (place[1], place[2]) not in table['cells']:
                table['cells'][(place[1], place[2])] = len(row)
                row.append([])
            row[table['cells'][(place[1], place[2])]].extend(line for line in lines if line.strip())
            continue
        close()
        out.extend(line for part in lines for line in (part.split('\n') if '\n' in part else [part]))
        out.append('')
    close()
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(out)).strip()


# ---------------------------------------------------------------- the app's hooks

def material_figures(sources):
    """The read material's figures a line may point to: {source id: picture path}, only pictures that are there."""
    return {str(s['id']): s['figure_path'] for s in sources or [] if s.get('id') and s.get('figure_path')
            and Path(str(s['figure_path'])).is_file()}


def figures_view(sources):
    """The figures for the prompt, one per line: "K20: 6.2 Non-fiction Text · Figur 2 …"."""
    found = material_figures(sources)
    return '\n'.join(str(s['id']) + ': ' + str(s.get('title') or '')[:160] for s in sources or [] if str(s.get('id')) in found)


def _tasks(sources):
    return [s for s in sources or [] if s.get('source_kind') in ('opgave', 'case') and not s.get('error')]


def with_teacher_sheets(sources, teacher_file=None, finished=None):
    """Each task with the teacher's own Word sheet gets teacher_sheet: its mark (A1, A2 …), file and fingerprint.

    finished(task, path): the finished task setup made of the teacher's file at path, as a fixed copy of its own
    (the app's finished_teacher_sheet), or None. The answer starts from exactly that setup: its marks are read from the
    copy, the model is shown the copy, and the answer is written into the copy, so the marks never move. A task whose
    setup is not the teacher's file keeps the file itself. "file" stays the teacher's file name.

    Returns the tasks that got one. A task that already has one keeps it."""
    if teacher_file is None:
        from lectio_core.worksheets.teacher_template import teacher_file
    tasks, number = [], 0
    # A file two tasks were read from cannot hold two separate answers: it keeps the older placement.
    owners = {}
    for task in _tasks(sources):
        if not task.get('teacher_sheet'):
            owners.setdefault(teacher_file(task, sources), []).append(task)
    for task in _tasks(sources):
        if task.get('teacher_sheet'):
            number += 1
            tasks.append(task)
            continue
        path = teacher_file(task, sources)
        if not path or len(owners.get(path, [])) > 1:
            continue
        try:
            sheet = (finished(task, path) if finished is not None else None) or path
            slots = sheet_slots(sheet)
        except Exception:
            continue
        if not slots or len(slots) > MAX_MARKS:
            continue
        number += 1
        task['teacher_sheet'] = dict(id='A' + str(number), file=Path(path).name, path=str(sheet), digest=file_digest(sheet),
                                     marks=len(slots), **({'setup': True} if str(sheet) != str(path) else {}))
        tasks.append(task)
    return tasks


def sheet_instructions(sources):
    """The rule and each marked sheet, for the prompt; '' when no task has a teacher_sheet."""
    parts = []
    for task in _tasks(sources):
        sheet = task.get('teacher_sheet')
        if not sheet:
            continue
        try:
            view = sheet_view(sheet_slots(sheet['path']))
        except Exception:
            continue
        parts.append('LÆRERENS ARK ' + sheet['id'] + ' – opgaven "' + str(task.get('title') or '') + '" (fil: ' + sheet['file'] + '):\n' + view)
        if sheet.get('answer_file'):
            # The task setup with the book's own skema for the answer (answer_files): the answers go in its cells.
            from lectio_core.books.answer_files import form_note
            parts[-1] += '\n' + form_note(sheet['id'], str(task.get('title') or ''))
    if not parts:
        return ''
    figures = figures_view(sources)
    figures = ('\n\nMATERIALETS FIGURER (id til "figur"; kun disse findes):\n' + figures) if figures else \
        '\n\nMATERIALETS FIGURER: ingen. Beder en linje om en navngiven model, så skriv "figur": "mangler" på linjen.'
    return '\n\n' + SHEET_RULE + '\n\n' + '\n\n'.join(parts) + figures + '\n'


def _task_blocks(answer, sources):
    """{task id: [(start, end, raw)]}: each block given to the sheet it names ("ark": "A1"), or to the only sheet."""
    sheets = [t for t in _tasks(sources) if t.get('teacher_sheet')]
    found = {}
    for start, end, raw in sheet_blocks(answer):
        data = readable_block(raw)
        named = str(data.get('ark') or '').strip().upper()
        task = next((t for t in sheets if t['teacher_sheet']['id'] == named), None)
        if task is None:
            title = str(data.get('opgave') or '').strip().casefold()
            task = next((t for t in sheets if title and str(t.get('title') or '').strip().casefold() == title), None)
        if task is None and len(sheets) == 1:
            task = sheets[0]
        if task is not None:
            found.setdefault(id(task), []).append((start, end, raw))
    return sheets, found


def _sheet_state(task):
    sheet = task['teacher_sheet']
    path = sheet.get('path')
    if not path or not Path(path).is_file():
        return None
    if sheet.get('digest') and file_digest(path) != sheet['digest']:
        return None  # The file changed after the model saw its marks.
    return sheet_slots(path)


SHEET_PROBLEM = 'svarformen for lærerens ark'


def sheet_problems(answer, sources):
    """What is wrong with the answer's blocks, in Danish: one problem per sheet with flaws, each naming its marks.

    A sheet with no block at all counts twice, so a correction that brings the form, even with a flaw left, is kept."""
    sheets, found = _task_blocks(answer, sources)
    problems = []
    for task in sheets:
        title = str(task.get('title') or 'Opgaven')
        sheet = task['teacher_sheet']
        head = f'»{title}« ({SHEET_PROBLEM} {sheet["id"]}): '
        blocks = found.get(id(task), [])
        if not blocks:
            problems.append(head + f'svaret står ikke i svarformen. Giv hele svaret på arket som én ```{FENCE}```-blok med "ark": "{sheet["id"]}" '
                            'og hvert af arkets mærker (se reglen LÆRERENS ARK MED MÆRKER).')
            problems.append(head + 'skriv ikke lærerens linjer som overskrifter og ingen fri tekst til arket; appen sætter selv svarene ind i lærerens ark.')
            continue
        flaws = []
        if len(blocks) > 1:
            flaws.append(f'der er {len(blocks)} blokke til arket; giv én samlet blok.')
        data, error = parse_block(blocks[0][2])
        if data is None:
            flaws.append(f'blokken kunne ikke læses: {error}. Giv den igen som gyldig JSON.')
        else:
            slots = _sheet_state(task)
            if slots is not None:
                flaws += [re.sub(r'^»[^«]*«:\s*', '', flaw) for flaw in check_fill(slots, data, title, material_figures(sources))[2]]
        if flaws:
            problems.append(head + ' | '.join(flaws))
    return problems


_MARK = re.compile(r'\b[LT]\d+(?:\.\d+)*\b')


def _quoted(line, limit=100):
    line = ' '.join(str(line).split()).rstrip('.')
    return line if len(line) <= limit else line[:limit - 2].rsplit(' ', 1)[0].rstrip(' ,;:') + ' …'


def student_problems(problems, texts, title):
    """The check's problems with a block (written to the model: "L13: underspørgsmålet skal have …", "Brug {"svar": …}")
    as the student's notes: the sheet's line by its own words, what happened and what to do, never a mark like "L13"
    or the app's words for its form. One note per line of the sheet; a problem that names no line is one general note."""
    notes = []
    for problem in problems:
        marks = [mark for mark in dict.fromkeys(_MARK.findall(str(problem))) if (texts.get(mark) or '').strip()]
        for note in ([f'{title}: svaret til »{_quoted(texts[mark])}« kunne ikke sættes rigtigt ind i lærerens ark. Skriv eller ret det selv dér.'
                      for mark in marks] or [f'{title}: en del af svaret kunne ikke sættes ind i lærerens ark. Se arket igennem, og skriv det, der mangler.']):
            if note not in notes:
                notes.append(note)
    return notes


def _words(data):
    """The answers of a block by themselves, when the sheet its marks belong to is no longer there."""
    rows = [_normalize(value, {'kind': 'linje'}) for key, value in data.items() if str(key).strip().casefold() not in _META]
    return '\n\n'.join('\n'.join(line if isinstance(line, str) else line[0] for line in payload) for kind, payload in rows
                       if kind in ('svar', 'marker', 'huller', 'celle'))


def take_sheet_fills(answer, sources, key):
    """(fills {task key: fill}, answer with each block replaced by its Markdown, missing lines for the report).

    Only checked actions are kept; a mark that did not pass stays untouched in the sheet and is reported missing.
    The block itself is never left in the answer: it is the app's form, not a text for the student."""
    sheets, found = _task_blocks(answer, sources)
    fills, gaps, replaced = {}, [], []
    for task in sheets:
        blocks = found.get(id(task), [])
        if not blocks:
            continue
        data = readable_block(blocks[0][2])
        slots = _sheet_state(task)
        title = str(task.get('title') or 'Opgaven')
        if slots is None:
            gaps.append(f'{title}: lærerens ark blev ændret, mens svaret blev skrevet, så svarene står samlet uden arkets linjer. Lav besvarelsen igen.')
            replaced += [(start, end, _words(data) if index == 0 else '') for index, (start, end, _) in enumerate(blocks)]
            continue
        extras = {}
        actions, missing, problems = check_fill(slots, data, title, material_figures(sources), extras)
        texts = {slot['id']: slot['text'] for slot in slots}
        # A rejected action is never silently presented as complete after the bounded model review: it goes on the
        # student's list, in the student's words (student_problems), never as the check's note to the model.
        # A mark the block left out has its own note below: there is no answer to put in.
        gaps += student_problems([p for p in problems if ': svarformen mangler mærkerne ' not in p], texts, title)
        # An answer to a question about "your" view is the app's own stand and is finished: extras['own'] is no gap.
        gaps += extras.get('gaps', [])
        for mark, reason in missing.items():
            gaps.append(title + ': »' + (texts.get(mark) or mark)[:120] + '« er ikke besvaret' + (' (' + reason + ')' if reason else '') + '.')
        unanswered = [s['id'] for s in slots if s['id'] not in actions and s['id'] not in missing]
        lines = [_quoted(texts.get(mark) or '') for mark in unanswered if (texts.get(mark) or '').strip()]
        if len(lines) <= 3:
            gaps += [f'{title}: der står intet svar under »{line}«.' for line in lines]
        else:
            gaps.append(f'{title}: {len(lines)} linjer i lærerens ark har intet svar, bl.a. »{lines[0]}«, »{lines[1]}« og »{lines[2]}«.')
        fills[key(task)] = dict(path=task['teacher_sheet']['path'], actions=actions, title=title, figures=extras.get('figures', {}),
                               colour_key=extras.get('colour_key'))
        markdown = fill_markdown(slots, actions, title, extras.get('colour_key'))
        replaced += [(start, end, markdown if index == 0 else '') for index, (start, end, _) in enumerate(blocks)]
    taken = {start for start, _, _ in replaced}
    for start, end, raw in sheet_blocks(answer):
        if start not in taken:  # It names none of the answer's sheets: only its words are kept, where it stood.
            replaced.append((start, end, _words(readable_block(raw))))
            gaps.append('En del af svaret kunne ikke sættes ind i lærerens ark og står for sig selv i besvarelsen. Se den igennem.')
    text = str(answer or '')
    for start, end, markdown in sorted(replaced, reverse=True):
        text = text[:start] + markdown + text[end:]
    return fills, re.sub(r'\n{3,}', '\n\n', text), gaps


def expanded_answer(answer, sources):
    """The answer as the other checks read it: each block replaced by its Markdown."""
    if FENCE not in str(answer or ''):
        return answer
    try:
        return take_sheet_fills(answer, sources, key=lambda task: id(task))[1]
    except Exception:
        return answer


def filled_document(fill, add_inline, settle=True):
    """The sheet filled in for the app: also a section box LibreOffice would leave at the foot of a page starts the
    next page with its block (sheet_layout.settle_boxes), so the app's own page view shows what Word shows."""
    document = fill_document(fill['path'], fill['actions'], add_inline, fill.get('figures'), fill.get('colour_key'))
    if settle:
        from lectio_core.worksheets.sheet_layout import settle_boxes
        settle_boxes(document)
    return document


def sheet_answer_document(fills, body, sources, add_inline, key):
    """The combined answer document when a task was answered in its sheet's form: that sheet filled in, and each
    other task after it under its own heading and mark, as the older placement does. None when it cannot be told apart."""
    from lectio_core.worksheets.teacher_template import _append_markdown, appended_task_mark, task_sections
    tasks = _tasks(sources)
    first = next((i for i, task in enumerate(tasks) if key(task) in fills), None)
    if first is None:
        return None
    document = filled_document(fills[key(tasks[first])], add_inline)
    others = [i for i in range(len(tasks)) if i != first]
    if not others:
        return document
    sections = task_sections(body, tasks)
    if any(i not in sections for i in others):
        return None
    from lectio_core.tasks.material_references import link_label
    for index in others:
        _append_markdown(document, link_label(tasks[index].get('title') or 'Opgave'), sections[index], add_inline,
                         appended_task_mark(key(tasks[index])), 88000 + index)
    return document


def sheet_with_answer_after(path, body, add_inline):
    """The last resort when the answer fits no place in the teacher's sheet: the sheet untouched, the answer after it.

    The teacher's sheet is never replaced by a document built from scratch."""
    from lectio_core.worksheets.teacher_template import _append_markdown
    document = _document(path)
    lines = [line for line in str(body or '').splitlines() if not re.match(r'^\s*#\s+', line)]
    _append_markdown(document, 'Svar', lines, add_inline)
    from lectio_core.answers.document_presentation import TEACHER_SHEET
    document.core_properties.category = TEACHER_SHEET
    document.core_properties.comments = 'lectio-paired-source-v1'
    document._lectio_box_gaps = {'unanswered': [], 'unplaced': ['Svar']}
    return document
