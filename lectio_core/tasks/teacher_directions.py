"""What the teacher adds to a task is part of the task: "Løs opgaven 17.1 BOLD Drinks → brug evt ill. 17.3 til at strukturere!".

The slide (or the lesson's text) names a book exercise and says how to go about it. The exercise itself is read
from the book, so that line would otherwise only stand somewhere in the slide text. Here it is tied to its task,
the model is told to follow it, and an answer that leaves out the figure the teacher named is sent back.
"""
import re

# The arrow of a PowerPoint list (""), other arrows and bullets, and line breaks part the pieces of a slide.
_PARTS = re.compile(r'[\n\r→➔➜⇒•▪◦]+|\s-{1,2}>\s|\s=>\s')
_EXERCISE = re.compile(r'(?i)\b(?:opg(?:ave(?:n|r|rne)?)?\.?|cases?n?)\s*:?\s*\d+\.\d+')
# How to do the task: "brug evt ill. 17.3", "husk at inddrage SWOT", "tag udgangspunkt i figur 4.2", "use model 3.1".
_DIRECTION = re.compile(r'(?i)^\W*(?:(?:husk|og|men|evt\.?|eventuelt|gerne)\s+(?:at\s+)?)*'
                        r'(?:brug|anvend|benyt|inddrag|medtag|tag\s+udgangspunkt\s+i|se|husk|strukturér|strukturer|begrund|use|apply|include|refer\s+to|remember)\b')
# What the teacher points at by number: "ill. 17.3", "illustration 17.3", "figur 4.2", "tabel 3.1", "model 2.4".
NAMED = re.compile(r'(?i)\b(ill(?:ustration(?:en)?)?\.?|fig(?:ur(?:en)?|ure)?\.?|tabel(?:len)?|table|model(?:len)?|skema(?:et)?|oversigt(?:en)?)\s*(\d+(?:\.\d+)+)')


def _number(value):
    return '.'.join(str(int(part)) for part in value.split('.'))


def task_directions(queries, tasks):
    """[{task, origin, text}] for every direction a teacher gave with a named exercise that is among the tasks.

    queries are the lesson's task evidence ({text, refs, origin}); tasks the lesson's task sources.
    A direction is a short piece beside the reference, not the reference itself and not the slide's picture text.
    """
    found, seen = [], set()
    for query in queries or ():
        refs = [(kind, _number(number)) for kind, number in query.get('refs') or ()]
        if not refs:
            continue
        text = str(query.get('text') or '').split('Billedtekst fra samme slide (OCR):', 1)[0]
        pieces = [' '.join(piece.split()) for piece in _PARTS.split(text)]
        pieces = [piece for piece in pieces if piece]
        named = next((piece for piece in pieces if _EXERCISE.search(piece)), '')
        directions = [piece for piece in pieces if piece is not named and len(piece) <= 220 and _DIRECTION.match(piece) and not _EXERCISE.search(piece)]
        if not directions:
            continue
        for kind, number in refs:
            task = _task_for(number, named, tasks)
            if task is None:
                continue
            for direction in directions:
                key = (task.get('title'), direction.casefold())
                if key not in seen:
                    seen.add(key)
                    found.append(dict(task=str(task.get('title') or 'Opgaven'), origin=str(query.get('origin') or ''), text=direction))
    return found


def _task_for(number, named, tasks):
    """The task a reference means: the one with that number, or the one the book numbers differently but names the same."""
    numbered = [t for t in tasks if re.match(r'(?i)^\s*(?:opgave|case)\s+' + re.escape(number) + r'(?!\d)(?!\.\d)', str(t.get('title') or ''))]
    if len(numbered) == 1:
        return numbered[0]
    words = {w for w in re.findall(r'[^\W\d_]{4,}', named.casefold())} - {'opgave', 'opgaven', 'case', 'casen', 'løs', 'lav', 'besvar'}
    same = [t for t in tasks if words and words & set(re.findall(r'[^\W\d_]{4,}', str(t.get('title') or '').split(':', 1)[-1].casefold()))]
    return same[0] if len(same) == 1 else None


def direction_instructions(directions, word_limit=0):
    """The rule for the model; '' when the teacher gave no direction.

    word_limit: the chosen writing style's limit under one question (0 when there is none). A figure with four
    parts tempts the answer to a paragraph for each; the limit is stated in words so the parts stay short.
    """
    if not directions:
        return ''
    length = (' Skrivestilens grænse gælder HELE svaret under et spørgsmål, også når det følger en figur: højst ' + str(word_limit)
              + ' ord i alt. Tæl ordene. Giv hver del af figuren én kort sætning (omkring ' + str(max(12, word_limit // 7))
              + ' ord) og slut med én kort konklusion; hellere færre ord pr. del end et svar over grænsen.') if word_limit else ''
    lines = '; '.join('til "' + d['task'][:80] + '"' + (' (' + d['origin'] + ')' if d['origin'] else '') + ': »' + d['text'] + '«' for d in directions[:12])
    return ('\n\nLÆRERENS ANVISNINGER TIL OPGAVERNE: Læreren har skrevet, hvordan disse opgaver skal gribes an: ' + lines + '. '
            'Følg anvisningen, også når der står "evt.": den er lærerens ønske til besvarelsen. Nævner læreren en illustration, figur, model eller tabel '
            'med nummer (fx "ill. 17.3"), så find den i modulets materiale, byg besvarelsens struktur op efter dens dele (ét afsnit pr. del, i figurens rækkefølge), '
            'brug dens begreber, og skriv dens nummer og navn i besvarelsen, så det ses, at den er brugt. Skrivestilens længdegrænser gælder stadig: '
            'hold hver del kort (en eller to sætninger pr. del), så svaret under spørgsmålet ikke bliver længere, end skrivestilen tillader. '
            'Findes den ikke i materialet, så skriv det i missing med figurens nummer i stedet for at gætte dens indhold.' + length)


def direction_problems(answer, directions):
    """A figure the teacher named with the task has to be used by name in the answer; one line for each that is not."""
    text = str(answer or '')
    if not text.strip():
        return []
    problems = []
    for direction in directions or ():
        for match in NAMED.finditer(direction['text']):
            number = match[2]
            # The figure is named as a figure ("illustration 17.3", "ill. 17.3", "figur 17.3"): "kap. 17.3" is not it.
            if not re.search(r'(?i)\b(?:ill(?:ustration(?:en)?)?|fig(?:ur(?:en)?|ure)?|tabel(?:len)?|table|model(?:len)?|skema(?:et)?|oversigt(?:en)?)\.?\s*' + re.escape(number) + r'(?![\d.]?\d)', text):
                problems.append(direction['task'] + ': læreren skriver »' + direction['text'] + '«, men besvarelsen bruger ikke ' + match[0]
                                + '. Find den i modulets materiale, strukturér besvarelsen efter dens dele, og nævn den med nummer og navn.')
    return list(dict.fromkeys(problems))
