"""The answer is the student's own text: no remark to the student stands in it.

An open question about the student's view ("Can a company be considered socially responsible …? Why/why not?")
is answered as the student would write it, in the first person. That the answer rests on the student's own view
and should be read through belongs on the list of what to check, never in the text: "In my view (a suggestion you
can adapt), a company …", "Forslag: …", "Propuesta personal para adaptar: Me gusta …", "Tilpas selv." and the like,
in any language, are taken out here, and the line is reported on the list instead.

Only the remark goes; the sentence around it stays as written ("In my view (a suggestion you can adapt), a company
is …" → "In my view, a company is …").
"""
import re

# Words that make a parenthesis or a lead a remark to the student about adapting the answer.
_ADAPT = (r'(?:suggest\w*|proposal|forslag\w*|tilpas\w*|adapt\w*|sugerencia\w*|propuesta\w*|vorschlag\w*|anpass\w*|'
          r'proposition\w*|exemple\s+à\s+adapter|udskift\w*|replace\s+(?:it|this)?\s*with\s+your\s+own|'
          r'change\s+(?:it|this)\s+to\s+fit|ret\s+(?:det\s+)?til|skift\s+ud|personal\s+example|eksempel\s+til\s+dig|'
          r'ejemplo\s+(?:personal\s+)?para\s+adaptar|para\s+adaptar|edit\s+(?:it|this)|your\s+own\s+(?:view|opinion|words))')
# "(a suggestion you can adapt)", "[forslag – tilpas selv]", "(propuesta personal)".
_PAREN = re.compile(r'\s*[(\[]\s*[^()\[\]\n]{0,80}?\b' + _ADAPT + r'[^()\[\]\n]{0,80}?[)\]]', re.I)
# A lead before the answer: "Forslag:", "Forslag (tilpas selv):", "Propuesta personal para adaptar.", "Suggestion –",
# "Example you can adapt:", "Sugerencia:", "Ejemplo personal para adaptar:".
_LEAD = re.compile(
    r'^(?P<bullet>\s*(?:[-*•]\s+)?)(?:\*\*)?(?:'
    r'(?:forslag|sugerencia|suggestion|suggested\s+answer|propuesta|vorschlag|proposition|mit\s+forslag|my\s+suggestion)\b[^:.\n]{0,60}?'
    r'|(?:ejemplo|eksempel|example|beispiel|exemple|svar|answer|respuesta)\b[^:.\n]{0,40}?\b(?:personal|adaptar|tilpas\w*|adapt\w*|anpass\w*|forslag)\b[^:.\n]{0,20}?'
    r'|(?:una\s+opción|an\s+option|et\s+bud|one\s+option)\b[^:.\n]{0,40}?\b(?:adaptar|adapt|tilpasse)\b[^:.\n]{0,20}?\b(?:es|is|er)\b'
    r')\s*(?:\*\*)?\s*\)?\s*(?:[:.–—-]|(?=[«"“]))\s*(?:\*\*)?\s*', re.I)
# A sentence that only speaks to the student: "Tilpas selv svaret.", "You can adapt this to your own view.",
# "Puedes adaptarlo.", "Ret det til, så det passer til dig."
_SENTENCE = re.compile(
    r'(?:(?<=[.!?])|^)\s*\(?\s*(?:du\s+kan\s+(?:selv\s+)?|you\s+can\s+|you\s+may\s+(?:want\s+to\s+)?|puedes\s+|feel\s+free\s+to\s+|husk\s+at\s+)?'
    r'(?:(?:tilpas\w*|adapt\w*|change|edit|ret|udskift\w*|replace|cambia\w*|modifica\w*|adaptar\w*)\s+(?:\w+\s+){0,2}?'
    r'(?:svaret|teksten|forslaget|eksemplet|answer|text|suggestion|example|respuesta|texto|propuesta|ejemplo|it|this|det|lo|la)\b'
    r'|tilpas\s+(?:selv|gerne)\b|adaptarl[oa]\b|adapt\s+(?:it|this)\b)[^.!?\n]{0,80}?[.!]\s*\)?', re.I)
_CODE = re.compile(r'^\s*```')


def _tidy(text):
    text = re.sub(r'\s+([,.;:!?])', r'\1', text)
    text = re.sub(r'([,;:])\1+', r'\1', text)
    text = re.sub(r'^\s*[,;:]\s*', '', text)
    return re.sub(r'[ \t]{2,}', ' ', text).strip()


def _capital(text):
    for index, char in enumerate(text):
        if char.isalpha():
            return text[:index] + char.upper() + text[index + 1:]
        if char not in '"“«\'*([¿¡ ':
            break
    return text


def clean_line(line):
    """(the line without remarks to the student, True when one was taken out)."""
    original = str(line or '')
    text = original
    lead = _LEAD.match(text)
    if lead and text[lead.end():].strip():
        rest = text[lead.end():].strip()
        # "Una opción que puedes adaptar es «Me gusta …»": the quoted answer is the answer.
        quoted = re.fullmatch(r'[«"“](.+?)[»"”]\s*\.?', rest)
        text = lead['bullet'] + _capital((quoted[1].rstrip('.') + '.') if quoted else rest)
    text = _PAREN.sub('', text)
    text = _SENTENCE.sub(' ', text)
    if text == original:
        return original, False
    indent = re.match(r'^\s*(?:[-*•]\s+)?', original)[0]
    body = _tidy(text[len(indent):] if text.startswith(indent) else text)
    return (indent + body) if body else '', True


def clean_lines(lines):
    """The lines of one answer without remarks: (lines, True when one was taken out). A line that was only a
    remark is dropped."""
    out, changed = [], False
    for line in lines:
        text, found = clean_line(line)
        changed = changed or found
        if found and not text.strip():
            continue
        out.append(text)
    return out, changed


def without_meta_remarks(answer):
    """(the Markdown answer without remarks to the student, [(heading, line)] for each line that had one).

    Code blocks (```lectio-ark, ```lectio-figur …) are left alone; the teacher's sheet form is cleaned mark by mark."""
    lines, found, heading, fenced = str(answer or '').split('\n'), [], '', False
    for index, line in enumerate(lines):
        if _CODE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        title = re.match(r'^\s*#{1,6}\s+(.+?)\s*$', line) or re.match(r'^\s*\*\*([^*\n]+)\*\*\s*:?\s*$', line)
        if title:
            heading = title[1].strip()
            continue
        text, changed = clean_line(line)
        if changed:
            lines[index] = text
            found.append((heading, text.strip() or line.strip()))
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(lines)), found

