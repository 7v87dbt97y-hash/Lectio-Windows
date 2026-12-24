"""Every answer is checked against its own tasks before it is saved.

Concrete, verifiable flaws only: a numbered sub-question with no answer, a task whose answer is
empty, a leftover placeholder ("[indsæt …]") or a note about material that could not be opened. The intended fill-in lines for the student's
own details ("[skriv navn]", "[udfyldes under parøvelsen …]") are not flaws.
"""
import re

# Uppercase TODO only: "todo" is an ordinary Spanish word.
_PLACEHOLDER = re.compile(r'(?i:\[(?:indsæt|indsat|tilføj|udfyld her|todo|xxx|navn på|eksempel her)\b[^\]\n]{0,120}\]|\blorem ipsum\b)|\bTODO\b')


# A note about material the AI could not open ("Videoklippet kunne ikke åbnes, så …") belongs in the
# report of what is missing, never in the student's answer.
_MATERIAL_NOTE = re.compile(r'(?i)[^.!?\n]*\b(?:video\w*|klip\w*|youtube\w*|fil(?:en|er|erne)?|markering\w*|billede\w*|link\w*|dokument\w*|materiale\w*|opgaveark\w*)\b[^.!?\n]{0,80}?\b(?:kunne|kan)\s+ikke\s+(?:\w+\s+)?(?:åbnes|ses|læses|afspilles|hentes|findes|tilgås)\b[^.!?\n]*[.!?]?')
_HEADING = re.compile(r'^\s*#{1,6}\s+(.+?)\s*$')
_BOLD_LINE = re.compile(r'^\s*\*\*([^*\n].*?)\*\*\s*:?\s*$')


def structure_marks(answer):
    """The answer's headings and bold question lines, in order: the teacher's template as written."""
    marks = []
    for line in str(answer or '').splitlines():
        match = _HEADING.match(line) or _BOLD_LINE.match(line)
        if match:
            text = _words(match[1].replace('**', ''))
            if text:
                marks.append(text)
    return marks


def keeps_structure(before, after):
    """A correction may change the text, never drop a heading or question line the answer had."""
    kept = set(structure_marks(after))
    return all(mark in kept for mark in structure_marks(before))


def _plain(text):
    return ' '.join(re.sub(r'[*_`#>|]', ' ', str(text or '')).casefold().split())


def _labelled(question, body):
    label = str(question.get('label') or '').strip()
    return bool(label) and bool(re.search(r'(?mi)^\W{0,10}' + re.escape(label) + r'\s*[.):]', body))


def _words(text):
    return ' '.join(re.findall(r'[0-9a-zæøåáéíóúñü]+', str(text or '').casefold()))


_ASKS = re.compile(r'(?i)^\W*(?:analys[eé]r|beregn|beskriv|bestem|diskut[eé]r|forklar|find|giv|gør|lav|opstil|redegør|sammenlign|skriv|tegn|undersøg|udarbejd|vurd[eé]r|vis|angiv|argumentér|karakteris[eé]r|calculate|describe|discuss|explain|analy[sz]e|compare|write|answer|give|identify|explica|describe|escribe|contesta|responde)\b')


def _asks(question):
    """A sub-question reads as a question or an instruction, not as a numbered data line of the case."""
    text = ' '.join(str(question.get('question') or '').split())
    return text.endswith('?') or '?' in text[:200] or bool(_ASKS.match(text))


def _answered(question, body):
    if _labelled(question, body):
        return True
    start = _words(str(question.get('question') or '').splitlines()[0])[:40]
    return bool(start) and start in _words(body)


def answer_problems(answer, tasks, sections, questions_of, *, key=lambda task: task.get('title'), skip=()):
    """Danish descriptions of the flaws found; empty when the answer covers its tasks."""
    problems = []
    for task in tasks:
        title = str(task.get('title') or 'Opgaven')
        if task.get('task_kind') == 'resume' or key(task) in skip:
            continue
        body = sections.get(key(task))
        if body is None:
            continue
        # Empty means no text at all beyond the heading; a short answer ("42 kr.") can be complete.
        if not re.search(r'\w', _plain(re.sub(r'(?m)^\s*#{1,6}[^\n]*$', '', body))):
            problems.append(title + ': svaret er tomt.')
            continue
        try:
            questions = questions_of(task)
        except (ValueError, KeyError, TypeError):
            questions = []
        from lectio_core.worksheets.worksheet_rules import FAQ
        for question in questions:
            if not FAQ.search(str(question.get('question',''))):continue
            wanted=_words(question['question'])
            lines=str(body).splitlines()
            at=next((i for i,line in enumerate(lines) if wanted and wanted in _words(line)),None)
            after=[]
            if at is not None:
                starts={_words(q.get('question','')) for q in questions if q is not question}
                for line in lines[at+1:]:
                    if _HEADING.match(line) or any(start and _words(line).endswith(start) for start in starts):break
                    if line.strip():after.append(line)
            if not after:problems.append(title+': det citerede FAQ-spørgsmål mangler sit eget svar.')
        # Only numbered sub-questions are checked, and only when the answer itself follows the
        # task's numbering; an unnumbered teaser or an answer in another layout is not judged.
        # On the teacher's own sheet the questions are the answer's headings. An answer that names
        # none of them (fx a few loose paragraphs) has lost the teacher's template.
        asking = [q for q in questions if _asks(q)]
        if task.get('task_kind') == 'material_assignment' and len(asking) >= 3 and not any(_answered(q, body) for q in asking):
            problems.append(title + ': besvarelsen følger ikke lærerens opgaveark. Skriv lærerens spørgsmål som overskrifter i '
                            'samme rækkefølge som i arket, med svaret under hvert af dem.')
            continue
        numbered = [q for q in questions if str(q.get('label') or '').strip() and _asks(q)]
        if not numbered or not any(_labelled(q, body) for q in numbered):
            continue
        answered = [_answered(q, body) for q in numbered]
        for index, question in enumerate(numbered):
            # Only a gap between answered questions counts: skipping the first or last ones
            # can be the teacher's assigned scope ("lav spørgsmål 3 og 4").
            if not answered[index] and any(answered[:index]) and any(answered[index + 1:]):
                label = str(question.get('label') or '').strip()
                text = ' '.join(str(question.get('question') or '').split())[:90]
                problems.append(title + ': spørgsmål ' + (label + ' ' if label else '') + '»' + text + '« er ikke besvaret.')
    for match in list(_MATERIAL_NOTE.finditer(str(answer or '')))[:3]:
        note = ' '.join(match[0].split())[:120]
        problems.append('Svaret skriver om materiale, der ikke kunne åbnes: »' + note + '«. Den slags hører kun under mangler; '
                        'skriv svaret ud fra det materiale, der findes, uden bemærkninger om det, der mangler.')
    for match in list(_PLACEHOLDER.finditer(str(answer or '')))[:5]:
        problems.append('Pladsholderen »' + match[0][:80] + '« står stadig i svaret.')
    return problems
