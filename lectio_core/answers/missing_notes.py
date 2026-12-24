"""The list of what the student must do or check, each gap once.

Two lists of the same gaps, worded a little differently, must never reach the student as one. Only a note that
plainly repeats another about the same exercise is left out ("Opgave 1g: videoen siger ikke, hvorfor …" twice), or
one that only sums up others ("Hala Madrid, øvelse 1-3: …" beside øvelse 1, 2 and 3 each). Two different gaps in
the same exercise stay; when in doubt a note stays.
"""
import re
import unicodedata

_UNITS = {'opgave': 'opgave', 'opgaverne': 'opgave', 'task': 'opgave', 'exercise': 'opgave', 'øvelse': 'øvelse',
          'øvelserne': 'øvelse', 'ejercicio': 'øvelse', 'spørgsmål': 'spørgsmål', 'spørgsmålene': 'spørgsmål'}
_NUMBER = r'\d+[a-zæøå]?\b'
_REFERENCE = re.compile(r'(?i)\b(' + '|'.join(_UNITS) + r')\s+((?:' + _NUMBER + r')(?:\s*(?:,|og|-|–|til)\s*(?:' + _NUMBER + r'))*)')
_COMMON = set('''og eller til fra med for som der det den de en et at er har kan skal ikke selv står kunne
var være blev bliver også men hvis når om på af i ud efter over under igen eleven elevens du dine din dit dig jeg
mig man sig sin sit sine han hun hvad hvor hvorfor hvordan alle andre samt fx the and opgave opgaver opgaverne øvelse
øvelser øvelserne spørgsmål spørgsmålene del sidste første svar svaret svarene'''.split())


def _words(text):
    return re.findall(r'[^\W_]+(?:\.[^\W_]+)*', unicodedata.normalize('NFC', str(text)).casefold())


def _references(text):
    """{(unit, number)} named in the note: "øvelse 1-3" is øvelse 1, 2 and 3; "opgave 2 og 3" is opgave 2 and 3."""
    found = set()
    for unit, numbers in _REFERENCE.findall(str(text)):
        unit = _UNITS[unit.casefold()]
        previous = None
        for number, dash in re.findall(r'(' + _NUMBER + r')\s*([-–]|til)?', numbers.casefold()):
            if previous and previous[1] and previous[0].isdigit() and number.isdigit():
                # A range is a few tasks: "opgave 1 – 2026" (a year) made two thousand of them, or millions.
                low, high = int(previous[0]), int(number)
                if 0 < high - low <= 50:
                    found.update((unit, str(n)) for n in range(low + 1, high))
            found.add((unit, number))
            previous = (number, dash)
    return found


def _note(text):
    """A note's exercises, the task it names before its colon ("Hala Madrid, øvelse 1:"), and its own words."""
    text = ' '.join(str(text).split())
    head = text.split(':', 1)[0] if ':' in text[:120] else ''
    label = {w[:5] for w in _words(_REFERENCE.sub(' ', head)) if len(w) >= 3 and w not in _COMMON and not w.isdigit()}
    words = [w for w in _words(_REFERENCE.sub(' ', text)) if len(w) >= 4 and w not in _COMMON and not w.isdigit()]
    return dict(text=text, refs=_references(head) or _references(text), label=label, all=set(words),
                words={w[:5] for w in words} - label)


def _same_task(a, b):
    # "Hala Madrid, øvelse 1" and "Øvelse 1 og 2 om sangen …" can be one exercise; "(9.C)" and "(Hala Madrid)" cannot.
    if not a['label'] or not b['label'] or a['label'] & b['label']:
        return True
    return all(any(w.startswith(s) for w in b['all']) for s in a['label']) or all(any(w.startswith(s) for w in a['all']) for s in b['label'])


def _shared(words, other):
    """Words of one note found in the other, also inside a compound ("sportsgrene" in "yndlingssportsgrene")."""
    return {w for w in words if any(w in o for o in other['all']) or w in other['words']}


def _alike(a, b):
    """The same thing said twice: most of the shorter note's own words stand in the other one too."""
    small, large = sorted((a, b), key=lambda n: len(n['words']))
    count = len(_shared(small['words'], large))
    return len(small['words']) >= 3 and count >= max(3, 0.5 * len(small['words'])) and _same_task(a, b)


def distinct_missing(missing):
    """Each gap once, in the order first given, worded as its fullest note."""
    texts = list(dict.fromkeys(' '.join(m.split()) for m in missing if isinstance(m, str) and m.strip()))
    kept = []
    for note in map(_note, texts):
        twin = next((k for k in kept if note['refs'] and k['refs'] == note['refs'] and _alike(k, note)), None)
        if twin is None:
            kept.append(note)
        elif len(note['text']) > len(twin['text']):
            kept[kept.index(twin)] = note
    # A note on several exercises that only repeats the notes on each of them: "øvelse 1-3" beside 1, 2 and 3.
    for note in list(kept):
        parts = [k for k in kept if k is not note and k['refs'] and k['refs'] < note['refs'] and _same_task(k, note)]
        if len(note['refs']) < 2 or not parts or set().union(*(k['refs'] for k in parts)) != note['refs']:
            continue
        joined = dict(note, words=set().union(*(k['words'] for k in parts)), all=set().union(*(k['all'] for k in parts)))
        if len(note['words']) >= 3 and len(_shared(note['words'], joined)) >= max(3, 0.5 * len(note['words'])):
            kept.remove(note)
    return [note['text'] for note in kept]


def replaced_missing(earlier, latest):
    """The gaps after a correction that wrote the whole answer again: its own list replaces the earlier one, which
    would otherwise stand twice. An earlier note the new list says nothing like (a source the app could not read,
    an exercise it left out) is kept, so no gap is lost; an empty new list keeps the earlier one."""
    if not latest:
        return distinct_missing(earlier)
    new = [_note(text) for text in latest if isinstance(text, str) and text.strip()]
    kept = [text for text in earlier if isinstance(text, str) and text.strip() and not any(
        _alike(_note(text), other) or (_note(text)['refs'] and _note(text)['refs'] <= other['refs']) for other in new)]
    return distinct_missing(list(latest) + kept)


# What the student must fill in, found in the finished answer itself, whatever the model put in its list.
# "[skriv, hvad dine klip viser]", "[Añade el enlace a tu clip]", "[Links]" ask the student; "[1]", "[…]", "[sic]",
# "[0, 1]" and "[tekst](url)" do not.
_ASK = re.compile(r'(?i)^\s*(?:skriv|indsæt|tilføj|udfyld|angiv|beskriv|vælg|find|escribe|inserta|añade|describe|pon|'
                  r'completa|rellena|elige|write|insert|add|fill|enter|choose|enlaces?|links?|klip|navn|titel)\b'
                  r'|\b(?:dit|din|dine|tu|tus|your)\b')
_BRACKET = re.compile(r'(?<![!\]\w])\[([^\[\]\n]{2,240})\](?!\(|:)')
_GAP = re.compile(r'_{3,}')
# "Forslag, tilpas selv: Me gusta …", "(Sugerencia): …", "Ejemplo personal para adaptar: …": an answer to adapt.
# Also "Propuesta: …", "Propuesta personal para adaptar. Me gusta …" and "Una opción que puedes adaptar es «…»".
_PROPOSAL = re.compile(r'(?i)^\W*(?:(?:forslag|sugerencia|suggestion|propuesta|vorschlag|proposition)\b[^:.\n]{0,60}[:).]'
                       r'|(?:ejemplo|eksempel|example|beispiel|exemple)\b[^:\n]{0,40}\b(?:personal|adaptar|tilpas\w*|adapt\w*|anpass\w*)\b[^:\n]{0,20}[:).]'
                       r'|[^:\n]{0,60}\b(?:(?:que\s+)?(?:puedes|puede|podrías)\s+adaptar|(?:du\s+)?kan\s+(?:selv\s+)?tilpasse'
                       r'|you\s+can\s+adapt|tilpas\s+(?:selv|gerne)|du\s+kannst\s+\w+\s+anpassen|tu\s+peux\s+adapter)\b)')
_HEADING = re.compile(r'^\s*(?:(#{1,6})\s+(.+?)|\*\*([^*\n]+)\*\*\s*:?)\s*$')
_LABEL = re.compile(r'(?i)^\W*(?:(opgave|øvelse|ejercicio|exercise|task|spørgsmål)\s+)?(\d+)\s*([a-zæøå]?)(?:[.):](?=\s|$)|\s*$|\s)|^\W*([a-zæøå])[.)]\s')
_INNER = re.compile(r'(?i)\b(opgave|øvelse|ejercicio|exercise|task)\s+(\d+)([a-zæøå]?)\b')


def placeholder_line(text):
    """The whole line is a place for the student to fill in: "[skriv navne]", "Samarbejde: [skriv navne]",
    "- [Indsæt link]". Such a line is told on the list of gaps (with_open_lines) and never stands in the document."""
    plain = unicodedata.normalize('NFC', str(text or '')).replace('**', '').strip()
    match = re.fullmatch(r'(?:[-•*]\s*|\d+[.)]\s*)?(?:[^\[\]:]{1,40}:\s*)?\[([^\[\]\n]{2,240})\]\.?', plain)
    return bool(match) and _asks(match[1])


_OWN_VERB = re.compile(r'(?i)^(skriv|indsæt|tilføj|udfyld|angiv|beskriv|vælg|find|sæt)\b(\s*,)?[:\s]*(.*)$')


def own_entry(line):
    """What the student writes in for a placeholder line, said in plain words. The line itself is taken out of the
    document (worksheet_rules.without_placeholder_lines), so the note tells what to write, never "»[skriv navne]«":
    "Samarbejde: [skriv navne]" → "skriv selv navne (Samarbejde)", "[Links]" → "skriv selv links"."""
    plain = unicodedata.normalize('NFC', str(line or '')).replace('**', '').strip()
    match = re.fullmatch(r'(?:[-•*]\s*|\d+[.)]\s*)?(?:([^\[\]:]{1,40}):\s*)?\[([^\[\]\n]{2,240})\]\.?', plain)
    prefix, ask = ((match[1] or '').strip(), match[2]) if match else ('', plain.strip('[]'))
    ask = ' '.join(ask.split()).rstrip('. ')
    ask = ask.lower() if ask.isupper() else ask  # "[DATO]" → "skriv selv dato"
    verb = _OWN_VERB.match(ask)
    if verb and verb[3]:
        say = verb[1].lower() + ' selv' + (', ' if verb[2] else ' ') + verb[3]  # "[skriv, hvad …]" → "skriv selv, hvad …"
    elif re.fullmatch(r'[^\W\d_]{3,}(?: [^\W\d_]{2,}){0,2}', ask):
        say = 'skriv selv ' + ask[0].lower() + ask[1:]
    else:
        say = 'skriv selv det, der bedes om: »' + ask + '«'  # a placeholder in the task's own language
    return say + (' (' + prefix + ')' if prefix else '')


def _asks(text):
    text = ' '.join(text.split())
    if _ASK.search(text):
        return True
    # A short placeholder standing alone on its line ("[Links]", "[Klip]"), never a reference or a mark.
    return bool(re.fullmatch(r'[^\W\d_]{3,}(?: [^\W\d_]{2,}){0,2}', text)) and text.casefold() not in {'sic', 'red', 'anm'}


def open_lines(answer):
    """[(label, kind, text)] in one task's answer: a line the student must fill in ("fill"), an empty gap ("gap"),
    an answer that is only a proposal ("proposal") and a question with nothing under it ("empty"). The label is the
    exercise it stands in ("opgave 3", "øvelse 1", "opgave 1g"), or "" when the answer has no numbered part."""
    found, number, unit, letter, pending = [], '', 'opgave', '', None
    lines = unicodedata.normalize('NFC', str(answer or '')).splitlines()
    label = lambda: (unit + ' ' + number + letter) if number else ''

    def numbered(text):
        nonlocal number, unit, letter
        part = _LABEL.match(text) or _INNER.search(text)
        if part and part.re is _INNER:
            part = (None, part[1], part[2], part[3], None)
        if part and part[2]:
            unit = {'øvelse': 'øvelse', 'ejercicio': 'øvelse', 'exercise': 'øvelse'}.get((part[1] or '').casefold(), 'opgave')
            number, letter = part[2], part[3]
        elif part and part[4]:
            letter = part[4]
        return bool(part)
    # Without numbered headings the answer numbers its lines: "2. [Añade enlaces a tus clips …]" is opgave 2.
    by_lines = not any(_HEADING.match(line) and (_LABEL.match((_HEADING.match(line)[2] or _HEADING.match(line)[3]).replace('**', '').strip())
                                                 or _INNER.search(line)) for line in lines)
    headings = [(at, match) for at, match in ((i, _HEADING.match(line)) for i, line in enumerate(lines) if line.strip()) if match]
    names = set()  # "**Hamilton**" with text under it: who or what the next lines are about, no question and no number.
    for at, match in headings:
        name = (match[2] or match[3]).replace('**', '').strip()
        under = next((line for line in lines[at + 1:] if line.strip()), '# ')
        if len(name.split()) <= 4 and not name.endswith('?') and not _LABEL.match(name) and not _INNER.search(name) and not _HEADING.match(under):
            names.add(at)
    # Two in a row right under a question are its answer, person by person.
    by_name = {at for (at, _), (following, _) in zip(headings, headings[1:]) if at in names and following in names}
    # Who sings the next lines of a pasted song ("[COMPANY]") is no line to fill in.
    from lectio_core.tasks.lyrics import speaker_lines
    sings = speaker_lines(['# ' + line if _HEADING.match(line) else line for line in lines])
    for at, (line, singer) in enumerate(zip(lines + ['# end'], sings + [False])):
        if singer:
            pending = None
            continue
        heading = _HEADING.match(line)
        if heading:
            depth = len(heading[1]) if heading[1] else 7
            label_text = (heading[2] or heading[3]).replace('**', '').strip()
            if heading[3] and (label_text.endswith(':') or line.rstrip().endswith(':')) and not (_LABEL.match(label_text) or _INNER.search(label_text)):
                # A bold label in the answer ("**Formel:**", "**Resultat:**" over a formula) is part of the answer
                # under the question above it, not the next question: what follows it answers that question.
                pending = None
                continue
            sub = re.match(r'(?i)^\W*[a-zæøå][.)]\s', (heading[2] or heading[3]).replace('**', ''))
            if pending and depth <= pending[0] and at not in by_name and not (sub and pending[1][1] == 'empty' and not pending[1][2].endswith('?')):
                found.append(pending[1])  # "**b. ¿Qué representa …?**" right before the next question: no answer.
            pending = None
            text = (heading[2] or heading[3]).replace('**', '').strip()
            # A question, or a numbered part that is not only a lead ("1. Preguntas:"), with nothing under it.
            if (numbered(text) and not text.endswith(':')) or text.endswith('?'):
                pending = (depth, (label(), 'empty', text))
            continue
        if not line.strip():
            continue
        pending = None
        plain = line.replace('**', '').strip()
        if by_lines and re.match(r'(?i)^(?:\d+|[a-zæøå])[.)]\s', plain):
            numbered(plain)
        asks = [m for m in _BRACKET.findall(plain) if _asks(m) and (_ASK.search(m) or plain.strip(' -•*.:') == '[' + m + ']'
                or re.fullmatch(r'(?:[-•*]\s*|\d+[.)]\s*)?(?:[^\[\]:]{1,40}:\s*)?\[' + re.escape(m) + r'\]\.?', plain))]
        if asks and placeholder_line(plain):
            found.append((label(), 'own', plain))  # taken out of the document (worksheet_rules.without_placeholder_lines)
        elif asks:
            found.append((label(), 'fill', '[' + asks[0] + ']'))
        elif _GAP.search(plain) and not re.search(r'_{3,}.*(?:→|->|=>|=)\s*\S', plain):  # "Yo ____ (ser) → soy" is answered
            found.append((label(), 'gap', plain))
        elif _PROPOSAL.match(plain):
            found.append((label(), 'proposal', plain))
    return found


def _title_words(tasks):
    """Each task's own words, those no other task of the module has: "sergi", "hala", "madri", "9.c"."""
    words = {title: {w[:5] for w in _words(title) if (len(w) >= 4 or '.' in w) and w not in _COMMON and not w.isdigit()} for title in tasks}
    return {title: own - set().union(*(o for t, o in words.items() if t != title)) for title, own in words.items()}


def _covers(note, title, label, own, others):
    """An earlier note that names this exercise of this task: "Opgave 2 og 3 (9.C …)" covers opgave 3 of 9.C."""
    # The task a note names stands before its colon ("Hala Madrid, øvelse 1: …"). Without a colon only all of a
    # task's words name it: "klip om fankultur hos Real Madrid" is no note on "Opgaver til Hala Madrid".
    head = ':' in note['text'][:120]

    def names(words, strong):
        if head:
            return any(s in note['label'] for s in words)
        found = [s for s in words if any(w.startswith(s) for w in note['all'])]
        return bool(found) and (len(found) == len(words) or not strong)
    named, elsewhere = names(own, False), any(names(o, True) for o in others)
    if title and _starts_with_title(note['text'], title):
        # "Øvelse 3: Find selv og analysér!: …" names its task by the whole title, also when the title has a colon of
        # its own and no word that only this task has (its sister task is "Øvelse 3: Analyser tekststykke").
        named, elsewhere = True, False
    if not named and elsewhere:
        return False
    if not label:
        return named or (not title and not elsewhere)  # a whole task is only covered by a note that names it
    unit, number = label.split(' ', 1)
    base = re.match(r'\d+', number)[0]
    refs = {r for r in note['refs'] | _references(note['text']) if r[1] in (number, base)}
    return bool(refs) and (named or any(r[0] == unit for r in refs))


def _starts_with_title(text, title):
    """The note begins with the task's whole title, with or without its leading "Opgave"."""
    words, full = _words(text), _words(title)
    short = full[1:] if len(full) > 2 and full[0] in ('opgave', 'opgaver') else full
    return any(len(own) >= 2 and words[:len(own)] == own for own in (full, short))


_POINTS = re.compile(r'(?i)\b(?:opgave\w*|øvelse\w*|exercises?|tasks?|ejercicios?|tareas?|aufgaben?|übung\w*|exercices?)\b')


def _only_points_on(task, others):
    """A task whose own text only sends the student on to the module's other tasks ("2. Lav opgaverne 1-5. Del dine
    svar …", "4. Lav opgaverne til Hala Madrid"): its answers stand under those tasks, so it has no gap of its own."""
    lines = [line.strip() for line in str(task.get('text') or '').splitlines() if line.strip()]
    if not lines or not others:
        return False

    def points(line):
        if line.endswith('?'):
            return False
        words = _words(line)
        return bool(_POINTS.search(line)) or any(all(any(w.startswith(s) for w in words) for s in own) for own in others if own)
    return all(points(line) for line in lines)


_SAYS = {'fill': 'der står en linje, du selv skal udfylde: »{}«', 'gap': 'der står huller (____), du selv skal udfylde: »{}«',
         'proposal': 'svaret er et forslag, som du selv skal tilpasse: »{}«', 'empty': 'der står intet svar under »{}«'}


def _own_title(heading, title):
    """Whether a heading is the task's own title, as the lesson names it or as the book does with the same number
    ("PBL-opgave 27.1: Produktion i bilbranchen" for "PBL-opgave 27.1 med arbejdsspørgsmål"). A question never is."""
    if _words(heading) == _words(title):
        return True
    number = re.compile(r'(?i)^\W*((?:[a-zæøå]+-)?(?:opgave|øvelse|case)\s+\d+(?:\.\d+)+)(?![\w.]*\d)')
    own, said = number.match(str(title)), number.match(str(heading))
    return bool(own and said and '?' not in heading and own[1].casefold().split() == said[1].casefold().split())


def with_open_lines(answer, missing, tasks):
    """The list of gaps with each open line of the answer in it: a line the student fills in, an empty gap, a
    proposal to adapt or a question without an answer that no note names yet gets one short note of its own
    ("9.C Sergio habla del Clásico, opgave 3: der står en linje, du selv skal udfylde: »[skriv, hvad dine klip viser]«.").
    A task without any answer at all gets one too. Notes already given are kept as they are."""
    from lectio_core.tasks.processed_tasks import task_key
    from lectio_core.answers.task_answers import task_answer_sections
    tasks = [t for t in tasks if t.get('title')]
    try:
        sections = task_answer_sections(str(answer or ''), tasks) if tasks else {}
    except ValueError:
        sections = {}
    parts = [(t['title'], sections.get(task_key(t), '')) for t in tasks] if sections else [('', str(answer or ''))]
    words = _title_words([title for title, _ in parts if title])
    notes = [_note(m) for m in missing if isinstance(m, str) and m.strip()]
    added = []
    for title, text in parts:
        body = re.sub(r'^\s*#\s+[^\n]*\n?', '', text, count=1) if title else text
        # The task's own title as a smaller heading ("## PBL-opgave 27.1 …" with "## Opgaven kort" next) is no question.
        opening = _HEADING.match(body.lstrip().split('\n', 1)[0]) if title else None
        if opening and _own_title(opening[2] or opening[3], title):
            body = body.lstrip().partition('\n')[2]
        if title and not any(line.strip() and not _HEADING.match(line) for line in body.splitlines()):
            # Only a pointer to the other tasks, which all have their answers: nothing is missing here.
            rest = [(t, x) for t, x in parts if t != title]
            answered = rest and all(any(l.strip() and not _HEADING.match(l) for l in x.splitlines()[1:]) for _, x in rest)
            task = next((t for t in tasks if t['title'] == title), {})
            items = [] if answered and _only_points_on(task, [w for t, w in words.items() if t != title]) else [('', 'none', '')]
        else:
            items = open_lines(body)
        own, others = words.get(title, set()), [w for t, w in words.items() if t != title]
        for label, kind, line in items:
            if any(_covers(note, title, label, own, others) for note in notes):
                continue
            head = ', '.join(x for x in (title, label) if x) or 'Besvarelsen'
            # The quote ends without its own full stop: the note's full stop follows it (»… priselasticitet«.).
            quote = (line if len(line) <= 90 else line[:88].rsplit(' ', 1)[0].rstrip(' ,;:') + ' …').rstrip('.')
            if kind == 'own':
                text_ = head + ': ' + own_entry(line) + ', og sæt det ind i besvarelsen.'
            else:
                text_ = head + ': ' + ('der står intet svar under opgaven; skriv det selv, eller tjek, at det står under en anden opgave'
                                       if kind == 'none' else _SAYS[kind].format(quote)) + '.'
            added.append(text_)
            notes.append(_note(text_))
    return list(missing) + added


# What is no gap, whatever the model reported. A question about "your" view is answered with the app's own stand, and
# a broadcast read from its subtitles is read: neither is something the student must do or check.
_STAND = re.compile(r'(?i)\b(?:holdning|mening|vurdering|stillingtagen|synspunkt|skøn|oplevelse|interesse|forventning)\w*'
                    r'|\b(?:opinion|view|opinión)\b')
_ADAPT_IT = re.compile(r'(?i)\bbygger\s+på\b|\btilpas\w*|\blæs\s+(?:det|dem|den|svar\w*)\s+igennem')
_PICTURES = re.compile(r'(?i)\b(?:billedside\w*|billeder\w*|visuel\w*)\b[^.!?]*\bikke\s+(?:blevet\s+)?(?:læst|analyseret|set)\b'
                       r'|\bbygger\s+(?:kun\s+|alene\s+)?på\b[^.!?]*\b(?:undertekst\w*|transskription\w*|transskript\w*)')
# The sentence tells a real gap after all: a question that could not be answered, or something the student writes in.
_REAL = re.compile(r'(?i)\bkræver\b|\bkan\s+ikke\b|\bkunne\s+ikke\b|\bikke\s+(?:besvar\w*|løst|muligt)|\bskriv\s+selv\b|\budfyld\w*'
                   r'|\bindsæt\w*|\bmangler\b|\bopfind\w*|\btjek\b|\bse\s+selv\b|\[[^\]]+\]|_{3,}')


def without_non_gaps(missing):
    """The list without what is no gap: "Opgave 3, 4 og 5: svarene bygger på en vurdering og en stillingtagen; læs dem
    igennem og tilpas dem, så de passer til din egen holdning." and "Udsendelsens billedside er ikke læst; svarene
    bygger på udsendelsens danske undertekster." What else such a note says (a page that could not be opened, a
    question that needs the pictures and is not answered) stays."""
    kept = []
    for note in missing or []:
        if not isinstance(note, str):
            kept.append(note)
            continue
        sentences = re.split(r'(?<=[.!?])\s+(?=[A-ZÆØÅ])', ' '.join(note.split()))
        rest, dropped = [], False
        for sentence in sentences:
            no_gap = not _REAL.search(sentence) and (bool(_PICTURES.search(sentence))
                                                    or bool(_STAND.search(sentence) and _ADAPT_IT.search(sentence)))
            # "Læs dem igennem og tilpas dem." belongs to the sentence before it, and goes with it.
            follows = bool(dropped and re.match(r'(?i)^(?:læs|tilpas)\b', sentence) and not _REAL.search(sentence))
            if no_gap or follows:
                dropped = True
            else:
                rest.append(sentence)
        if not dropped:
            kept.append(note)
        elif len(re.findall(r'\w', ' '.join(rest))) >= 25:
            kept.append(' '.join(rest))
    return kept


_OWN_VIEW = re.compile(r'(?i)egen\w*\s+(?:holdning|mening|oplevelse|interesse)|own\s+(?:opinion|view)|propia\s+opinión|tilpas')


def own_view_once(missing, sheet_notes):
    """The gaps with each "bygger på din egen holdning" said once. The app's own notes name the question
    ("…: svaret under »Should gig workers …?« bygger på din egen holdning; …"), so a note of the model's that only
    says the same about those answers ("Opgave 7 og 8 bygger på din egen holdning. Læs dem igennem og tilpas dem.",
    "L11 og L12 (Discussion): …") is left out. What else such a note says (a page that could not be opened) stays."""
    notes = [n for n in sheet_notes if isinstance(n, str) and n.strip()]
    if not any('egen holdning' in n for n in notes):
        return list(dict.fromkeys(list(missing or []) + notes))
    kept = []
    for note in missing or []:
        if not isinstance(note, str) or not _OWN_VIEW.search(note) or note in notes:
            kept.append(note)
            continue
        sentences = re.split(r'(?<=[.!?])\s+(?=[A-ZÆØÅ])', ' '.join(note.split()))
        # "Læs dem igennem og tilpas dem." belongs to the sentence before it, and goes with it.
        rest = [x for x in sentences if not _OWN_VIEW.search(x) and not re.match(r'(?i)^læs\b', x)]
        if len(re.findall(r'\w', ' '.join(rest))) >= 25:
            kept.append(' '.join(rest))
    return list(dict.fromkeys(kept + notes))
