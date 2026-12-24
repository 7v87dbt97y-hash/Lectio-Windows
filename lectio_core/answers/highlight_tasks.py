"""A task that asks the student to highlight in a text ("Highlight information about the main characters …
use the highlight function and the different colours") is answered with real highlighting in the Word answer.

The AI marks the words with ==text== (yellow) or =={colour}text==; the Word writer turns that into
Word's own highlight colours, and the app shows them as coloured marks.
"""
import re

# Imperatives only: "the highlighted words" or "de fremhævede led" describe the teacher's own marks.
_ASKS = re.compile(
    r"(?i)(?<!\w)(?:highlight(?:ing)?(?!ed)(?!\w)|use\s+(?:the\s+)?highlight|(?:in|with|using)\s+(?:\w+\s+)?different\s+colou?rs?"
    r"|colou?r[- ]?cod(?:e|ing)(?!\w)|fremhæv(?:e)?(?!\w)|understreg(?:e)?(?!\w)|farvekod\w*"
    r"|mark(?:ér|er|ere)\s+(?:\w+\s+){0,4}(?:med|i)\s+(?:forskellige\s+)?farver?)")

# Colour names the AI may use, in Danish and English, to Word's highlight colour names.
COLOURS = {
    'gul': 'YELLOW', 'yellow': 'YELLOW', 'grøn': 'BRIGHT_GREEN', 'green': 'BRIGHT_GREEN',
    'blå': 'TURQUOISE', 'blue': 'TURQUOISE', 'turkis': 'TURQUOISE', 'turquoise': 'TURQUOISE',
    'lyserød': 'PINK', 'pink': 'PINK', 'rød': 'PINK', 'red': 'PINK', 'grå': 'GRAY_25', 'grey': 'GRAY_25', 'gray': 'GRAY_25',
    # "Understreg vigtige sætninger" is answered with real underlining, not a colour: =={understreg}sætning==.
    'understreg': 'UNDERLINE', 'understregning': 'UNDERLINE', 'underline': 'UNDERLINE',
}
UNDERLINE = 'UNDERLINE'
_UNDERLINE_ASK = re.compile(r'(?i)(?<!\w)(?:understreg(?:e)?|underline)(?!\w)')
MARK = re.compile(r'==(?:\{([a-zæøå]+)\})?(?=\S)(.+?)(?<=\S)==', re.I)

GUIDANCE = """En del af opgaven eller materialet beder eleven om at fremhæve eller markere noget i en tekst (fx "highlight … with different colours").
Fremhæv KUN i den del, der selv beder om det. Alle andre opgaver og spørgsmål besvares som normalt: uden fremhævning og uden farvenøgle.
Gør fremhævningen i selve besvarelsen, så den kan afleveres som et besvarelsesdokument:
- Gengiv de relevante tekststykker ordret fra kilden (korte, sammenhængende citater med kapitel/afsnit eller side), og fremhæv de vigtige ord eller sætninger i citaterne.
- Fremhæv med ==tekst== for gul eller =={farve}tekst== for en anden farve. Farver: gul, grøn, blå, lyserød, grå. Ingen andre tegn mellem {} og teksten.
- Brug én farve pr. kategori (fx én pr. hovedperson eller pr. type information), og start med en kort farvenøgle, fx: Farvenøgle: =={gul}Napoleon== · =={grøn}Snowball==.
- Gennemgå HELE den tildelte tekst, også slutningen. Markér alle væsentlige steder i hver kategori, normalt mange markeringer i et kapitel, med korte præcise led frem for hele afsnit.
- Fremhæv kun ord, der faktisk står i kilden. Skriv kort under hvert citat, hvad fremhævningen viser."""

TEACHER_GUIDANCE = """MARKERINGER I LÆRERENS WORD-FIL:
Når den tekst, der skal markeres, findes i lærerens vedhæftede Word-fil, bliver besvarelsen en kopi af denne fil.
Appen lægger dine ==tekst== / =={farve}tekst== direkte på de tilsvarende ord i lærerens tekst og sætter farvenøglen lige under instruktionen.
Giv en samlet markeringsdel med overskriften '### Markeringer', en enkelt linje 'Farvenøgle: =={gul}kategori== · =={grøn}kategori==',
og derefter alle ordrette, korte tekstled med farvemarkering og gerne afsnitsnummer. Gennemgå hele teksten og alle instruktionens kategorier.
Undlad forklaringer under citaterne i denne del. Brug forskellige farver til forskellige kategorier.
Besvar også de øvrige spørgsmål i samme fil, fx pre-reading, under overskrifter med spørgsmålenes ordrette tekst, før markeringsdelen.
Lærerens tekst skal ikke genfortælles eller erstattes med et separat citatdokument."""


UNDERLINE_GUIDANCE = """En del af opgaven beder eleven om at understrege noget i en tekst (fx "Læs om Herman Bang herunder og understreg vigtige sætninger").
Understreg KUN i den del, der selv beder om det, og kun i den tekst, den del henviser til. Alle andre opgaver besvares som normalt.
- Skriv hver sætning, der skal understreges, ordret fra kilden som =={understreg}sætning==, én pr. linje. Ingen farvenøgle og ingen farver.
- Vælg de sætninger, opgaven spørger efter (fx de vigtigste), fordelt over hele teksten. Gengiv kun ord, der faktisk står i kilden, med samme stavning og tegnsætning."""

TEACHER_UNDERLINE_GUIDANCE = """UNDERSTREGNING I LÆRERENS WORD-FIL:
Når teksten, der skal understreges, står i lærerens vedhæftede Word-fil, bliver besvarelsen en kopi af denne fil, og appen markerer dine =={understreg}sætning== direkte i lærerens tekst med gul overstregning.
Skriv dem under en overskrift med instruktionens ordrette tekst (fx '### Læs om Herman Bang herunder og understreg vigtige sætninger.'), uden forklaringer, før de øvrige opgaver.
Besvar derefter de øvrige opgaver i samme fil under deres egne overskrifter. Lærerens tekst skal ikke genfortælles."""


def asks_for_highlighting(*texts):
    return any(_ASKS.search(str(text or '')) for text in texts)


def asks_for_underlining(*texts):
    return any(_UNDERLINE_ASK.search(str(text or '')) for text in texts)


def asks_for_colours(*texts):
    """Highlighting other than underlining: "Markér personerne med forskellige farver", "highlight the verbs"."""
    return asks_for_highlighting(*(_UNDERLINE_ASK.sub(' ', str(text or '')) for text in texts))


def highlight_material_scope(tasks, sources):
    """The materials whose "highlight …" may decide this answer.

    A worksheet or numbered exercise is highlighted only when its own text asks (the task text is in the
    instruction already). A whole lesson answered at once follows the reading material.
    """
    return list(sources) if not tasks else []


def with_highlight_instruction(instruction, sources=(), teacher_sources=()):
    """Add the highlighting guidance when the teacher's text or an assigned material asks for highlighting."""
    if 'Fremhæv med ==tekst==' in instruction or '=={understreg}' in instruction:
        return instruction
    texts = [instruction, *(source.get('text', '') for source in sources if isinstance(source, dict))]
    if not asks_for_highlighting(*texts):
        return instruction
    from lectio_core.worksheets.teacher_template import teacher_file
    word = any(teacher_file(source, list(teacher_sources) or list(sources)) for source in (list(teacher_sources) or list(sources)))
    if not asks_for_colours(*texts):
        # "Understreg vigtige sætninger" asks for underlining only: no colours, no colour key.
        return (instruction + '\n\n' + UNDERLINE_GUIDANCE + ('\n\n' + TEACHER_UNDERLINE_GUIDANCE if word else '')).strip()
    guidance = GUIDANCE
    if asks_for_underlining(*texts):
        guidance += '\n- Beder en del om at understrege, skrives netop de sætninger som =={understreg}sætning== (rigtig understregning, ingen farve).'
    if word:
        guidance = guidance.replace('Gør fremhævningen i selve besvarelsen, så den kan afleveres som et besvarelsesdokument:', 'Brug følgende markeringsnotation:')
        guidance = '\n'.join(line for line in guidance.splitlines() if 'Gengiv de relevante tekststykker' not in line and 'Skriv kort under hvert citat' not in line)
        guidance += '\n\n' + TEACHER_GUIDANCE
        # Extracted "while-reading" tasks may omit pre-reading from their text. These questions
        # still belong to the same teacher file and must be answered in the resulting copy.
        from docx import Document
        paths = {teacher_file(source, list(teacher_sources) or list(sources)) for source in (list(teacher_sources) or list(sources))
                 if asks_for_highlighting(source.get('text', ''))}
        for path in sorted(paths - {''}):
            questions = []
            for paragraph in Document(path).paragraphs:
                if asks_for_highlighting(paragraph.text):
                    break
                if paragraph.text.strip() and (paragraph.text.rstrip().endswith('?') or paragraph._p.xpath('./w:pPr/w:numPr')):
                    questions.append(paragraph.text)
            if questions:
                guidance += '\n\nØvrige spørgsmål i samme lærerfil (' + path.rsplit('/', 1)[-1] + '), som også skal besvares:\n' + '\n'.join(questions)
    return (instruction + '\n\n' + guidance).strip()


def highlight_parts(text):
    """Split answer text into (fragment, Word colour name or None) pieces."""
    parts, last = [], 0
    for match in MARK.finditer(text):
        if match.start() > last:
            parts.append((text[last:match.start()], None))
        parts.append((match[2], COLOURS.get((match[1] or 'gul').casefold(), 'YELLOW')))
        last = match.end()
    if last < len(text):
        parts.append((text[last:], None))
    return parts
