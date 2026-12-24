"""Material an answer reports as missing is first looked for in the team's own Lectio documents.

A lesson can name a guide or handout ("Skriveguide 1.1-1.3") that the teacher keeps in the
team's folders ("Hold / 3I VØ / Diverse") instead of attaching it to the lesson. Only files
whose names share a distinctive word with what is missing are used, never a guess.
"""
import re

_GENERIC = set('''aflevering afleveringen annoncerede bilag bilaget casen casetekst dokument dokumentet eller
filen findes fremgår følgende indeholder ikke konkrete læreren mangler manglende materiale materialet
modulet nødvendig nødvendige oplysninger opgave opgaven opgaver opgaveark opgavearket opgaveformulering
spørgsmål svarfelter tilgængelig tilgængeligt tilhørende trykte udleverede uden vedlagt vedlagte
derfor heller hvilke hvilket kunne kræver kopi originale selve tekst teksten vises''' .split())
_FILE_SUFFIX = re.compile(r'\.(?:docx?|pdf|pptx?|xlsx?|txt)$', re.I)


def team_code(title):
    """The Lectio team in a lesson title ("… - 3I VØ • thma • …" → "3I VØ")."""
    match = re.search(r'-\s*(\d+[A-ZÆØÅ]+\s+[A-ZÆØÅa-zæøå]{2,4})\s*•', str(title or ''))
    return match[1] if match else ''


def _tokens(text):
    return {w for w in re.findall(r'[a-zæøå]{5,}', str(text or '').casefold()) if w not in _GENERIC}


def matching_documents(missing, files, *, lesson='', limit=4):
    """Team files whose names share a distinctive word with a missing item.

    A word is distinctive when it names few of the team's files (fx "skriveguide" in two
    of forty); a word found in many file names says nothing about which file is meant.
    With `lesson` (the lesson's own text) the word must also be one the teacher wrote: the
    answer's explanation of what is missing ("nøgletal for rentabilitet") names topics,
    and a theory file on that topic is not the missing case or guide.
    """
    named = [(f, _tokens(_FILE_SUFFIX.sub('', f.get('label', '')))) for f in files if f.get('url')]
    if not named:
        return []
    counts = {}
    for _, words in named:
        for word in words:
            counts[word] = counts.get(word, 0) + 1
    rare = {word for word, count in counts.items() if count <= max(2, len(named) // 10)}
    wanted = set().union(*(_tokens(entry) for entry in missing)) & rare
    if lesson:
        wanted &= _tokens(lesson)
    chosen = []
    for file, words in named:
        if words & wanted and file['url'] not in {c['url'] for c in chosen}:
            chosen.append(file)
    return chosen[:limit]


_NAMED = re.compile(r'[«»"“”]\s*([^«»"“”\n]{3,60}?)\s*[«»"“”]')


def lesson_text(lesson):
    """What the teacher wrote on the lesson: its title and notes and the titles of its materials, not their contents
    (a linked page or a document found earlier can say anything)."""
    rows = lambda key: [row for row in lesson.get(key) or [] if isinstance(row, dict)]
    return '\n'.join([str(lesson.get(key) or '') for key in ('title', 'note', 'homework_text', 'other_text')]
                     + [str(row.get('title') or '') for row in rows('material_delivery') + rows('links')])


def _given_in(name, lesson):
    """The name's words, whole and in order, are in the lesson's text ("Ringen" is not in "Ringenes Herre")."""
    words = re.findall(r'\w+', name.casefold())
    return bool(words) and re.search(r'(?<!\w)' + r'\W+'.join(map(re.escape, words)) + r'(?!\w)', str(lesson or '').casefold()) is not None


def named_texts(missing, lesson):
    """Text titles a missing item names in quotes ("novellen »Ringen«" → "Ringen") that the lesson's own text
    (lesson_text) names too. The missing items are the answer's words, and a title is searched for in the student's
    iBog session, so the answer alone never decides what is searched."""
    names = []
    for entry in missing:
        for match in _NAMED.finditer(str(entry)):
            name = ' '.join(match[1].split())
            if (len(name.split()) <= 8 and not re.match(r'(?i)^(?:case|opgave|bilag)\b', name) and name not in names
                    and _given_in(name, lesson)):
                names.append(name)
    return names[:3]


def title_matches(name, title):
    """A search hit is the named text when its title contains every word of the name."""
    words = re.findall(r'\w+', name.casefold())
    have = set(re.findall(r'\w+', str(title).casefold()))
    return bool(words) and all(w in have for w in words)
