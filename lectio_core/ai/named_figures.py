"""Which of the book's figures a message names: "sor modellen", "forklar porters five forces", "vis figur 13.5".

The words of the message are compared with the words of the book's captions, whatever way the student writes them: with
or without a hyphen, as one word or two, in the definite form or not. The figure is found before the AI answers, so Chat
shows it first and the explanation comes under it (24.12.2026).
"""
import functools
import re

LABEL = re.compile(r'(?i)^\s*(illustration|figur|figure|fig\.|tabel|table|model|diagram|graf)\s*(\d+(?:\.\d+)*)?\s*[:.–—-]*\s*')
ASKED = re.compile(r'(?i)\b(illustration|figur|figure|tabel|table|model)(?:en)?\s+(\d+(?:\.\d+)*)')
# The ways a student writes a figure's number: "fig. 5.3", "figur nr. 5.3", "illustration 5,3".
_WRITTEN = re.compile(r'(?i)\b(fig\.|fig|illustration|figur|figure|tabel|table|model)(l?en|l?er|l?erne|s)?\s*(?:nr\.?|nummer|no\.?)?\s*(\d+(?:[.,]\d+)*)(?![\w%])')
# More numbers after the first: "figur 23.3 og 23.1", "figurerne 5.1, 5.2 og 5.3".
_AND_MORE = re.compile(r'(?i)\b((illustration|figur|figure|tabel|table|model) \d+(?:\.\d+)+)(\s*,\s*(?:og\s+)?|\s+(?:og|eller|samt|med|mod|and|vs\.?|versus)\s+|\s*[/&+]\s*)(?=\d{1,2}[.,]\d{1,2}(?:[.,]\d+)*(?![\w%])(?!\s*(?:%|=|kr\b|kroner|procent|pct|mio|mia|euro|dollar|år\b|timer|cm\b|km\b|kg\b|m\b)))(\d+(?:[.,]\d+)*)')
_SECTION = re.compile(r'(?i)\b(?:afsnit|underafsnit|kapitel|kap\.?|section|sektion)(?:tet)?\s*(?:nr\.?|nummer)?\s*(\d{1,2}(?:\.\d{1,2}){1,3})(?![\w%])')
# A number alone is a section only in a short wish, and never a sum of money, a share or a part of a calculation.
_BARE = re.compile(r'(?i)(?<![\w.,=+*/·<>-])(?<![=+*/·<>-]\s)(\d{1,2}(?:\.\d{1,2}){1,3})(?![\w%])(?!\.\d)(?!\s*(?:%|=|[+*/·<>-]|kr\b|kroner|procent|pct|mio|mia|euro|dollar|år\b|timer|cm\b|km\b|kg\b|m\b))')


def plain_numbers(message):
    """The message with its figure numbers written the way the books write them ("fig. 5,3" is "figur 5.3")."""
    text = _WRITTEN.sub(lambda found: ('figur' if found[1].lower().startswith('fig') and found[1].lower() != 'figure' else found[1])
                        + ' ' + found[3].replace(',', '.'), str(message or ''))
    while True:
        more = _AND_MORE.sub(lambda found: found[1] + found[3] + found[2] + ' ' + found[4].replace(',', '.'), text, count=1)
        if more == text:
            return text
        text = more


def section_numbers(message):
    """The sections a message asks for by number: "resumé af 27.3.3" is ["27.3.3"]. A figure's number is not one."""
    text = ASKED.sub(' ', plain_numbers(message))
    found = _SECTION.findall(text)
    if not found and len(text.split()) <= 12:
        found = _BARE.findall(text)
    return list(dict.fromkeys(found))[:3]


SHOW = re.compile(r'(?i)\b(?:vis|vise|find|hent|indsæt|show|muestra)\b')
# A test must not have its answer shown above it, and a student who wants no picture gets none.
NO_FIGURE = re.compile(r'(?i)\b(?:uden|ingen|ikke)\b[^.?!\n]{0,25}\b(?:billed|figur|illustration)\w*|\b(?:test|quiz|forhør|udspørg|overhør)\b|\b(?:prøv|hør|spørg|udfordr|afhør)\s+mig\b|\bstil\b[^.?!\n]{0,20}\bspørgsmål\b|\b(?:tjek|se|check)\s+om\s+jeg\s+(?:kan|har|forstår|husker)\b'
                       r'|\b(?:testspørgsmål|øveopgave|quizspørgsmål)\w*|\b(?:lav|giv)\b[^.?!\n]{0,30}\b(?:opgaver|øvelser|spørgsmål)\b')
# What makes a word the name of a figure, in its plain form; the weak ones are also everyday words for work to do.
_STRONG = ('model', 'matrix', 'pyramide', 'canvas', 'cirkel', 'hjul', 'kurve', 'tragt', 'trappe', 'diagram', 'kredsløb', 'livscyklus', 'forces', 'kompas', 'trekant')
_WEAK = ('analyse', 'kæde', 'proces', 'strategi', 'skema', 'oversigt')
_FORMS = [(re.compile('(?:' + form + ')s?$'), plain) for form, plain in (
    (r'modell(?:en|er|erne|ens|s)', 'model'), (r'matri(?:cen|cer|cerne|xen|ce)', 'matrix'), (r'pyramide[nrs]+e?', 'pyramide'), (r'cirkle(?:n|r|rne)|circle', 'cirkel'),
    (r'hjulet', 'hjul'), (r'kurve(?:n|r|rne)', 'kurve'), (r'tragte?(?:n|r|rne)', 'tragt'), (r'trappe(?:n|r)', 'trappe'), (r'diagramm(?:et|er|erne)', 'diagram'),
    (r'kredsløbet', 'kredsløb'), (r'cyklussen', 'cyklus'), (r'analyse(?:n|r|rne)', 'analyse'), (r'kæde(?:n|r|rne)', 'kæde'), (r'process(?:en|er|erne)', 'proces'),
    (r'strategi(?:en|er|erne)', 'strategi'), (r'skema(?:et|er)', 'skema'), (r'oversigten', 'oversigt'), (r'trekanten', 'trekant'), (r'kompasset', 'kompas'))]
_SMALL = set('''en et den det de denne dette disse der som at og eller i på af til for fra med om ved hos over under efter mellem mod uden er var bliver har kan skal vil må
    du jeg mig min mit mine din dit os vi man hvad hvordan hvorfor hvor hvem hvilken hvilke hvilket hvornår vis vise find finde hent indsæt tegn se forklar forklare forklaring
    beskriv gennemgå fortæl brug lav giv gerne lige tak please bogens bogen bog kapitel kapitlet afsnit fagets faget her så nu også bare kort grundigt igen ud ser fungerer
    betyder går the a an of and in to is are what how show explain me el la los las un una de del y en que es qué cómo figur figuren illustration illustrationen billede billedet
    figur tabel tabellen eksempel eksempler samt når noter noterne notat resumé resume forstå forstår hjælp hjælpe'''.split())


@functools.lru_cache(maxsize=20_000)
def plain(word):
    """A word in the form it is compared in: "modellen" is "model", "virksomhedens" "virksomhed", "porters" "porter"."""
    for form, base in _FORMS:
        if form.search(word):
            return form.sub(base, word)
    if word.endswith(_STRONG + _WEAK):
        return word
    return re.sub(r'(?:ernes|erne|ede|ens|ets|en|et|er|es|e|s)$', '', word) if len(word) >= 6 else word


@functools.lru_cache(maxsize=60_000)
def tokens(text):
    return tuple(plain(word) for word in re.findall(r'[^\W_]+', str(text or '').casefold()))


def name(caption):
    """A caption without its number: "Illustration 6.1: SOR-modellen" is "SOR-modellen"."""
    text = str(caption or '')
    found = LABEL.match(text)
    return text[found.end():] if found and found[2] else text


def _content(words):
    return [word for word in words if word not in _SMALL]


@functools.lru_cache(maxsize=8_000)
def _runs(words):
    """{the words of a run written together: (start, end)}: "stage-gate modellen" and "Stage-gatemodellen" are the same."""
    runs = {}
    for start in range(len(words)):
        joined = ''
        for end in range(start, min(len(words), start + 9)):
            joined += words[end]
            runs.setdefault(joined, (start, end + 1))
    return runs


@functools.lru_cache(maxsize=8_000)
def _caption(text):
    words = tokens(name(text))
    return words, _runs(words)


def _names_model(run):
    """How plainly a run of words is a model's name: 2 for "sor model" and "konkurrencetragtmodel", 1 for one that is
    also an everyday word ("markedsanalyse"), 0 for none; "modellen" alone names nothing."""
    content = _content(run)
    for rank, ends in ((2, _STRONG), (1, _WEAK)):
        if any(word.endswith(ends) and (len(content) > 1 or word not in ends) for word in content):
            return rank
    return 0


def score(message, caption, showing=False):
    """How well a caption is what the message (its tokens) names, as a sorting key (the best is the highest) with the
    message's words it used; None when the message does not name it."""
    words, runs = _caption(caption)
    content = _content(words)
    if not content:
        return None
    best, asked = None, _content(message)
    for joined, (start, end) in _runs(message).items():
        if joined not in runs:
            continue
        run = message[start:end]
        there = runs[joined]
        size = sum(map(len, _content(run)))
        if size and (best is None or size > best[0]):
            best = (size, run, words[there[0]:there[1]], (start, end))
    shared = [word for word in dict.fromkeys(asked) if word in content]
    # The book's one word for two of the message's, and the other way round, counts as shared too.
    extra = len(content) - len(_content(best[2])) if best else len(content)
    if best:
        shared = list(dict.fromkeys(shared + _content(best[1])))
    rank = _names_model(best[1]) if best else 0
    said = ''.join(words) in _runs(message)  # word for word, the small words too
    whole = said and len(words) > 1 or best and extra == 0 and (len(_content(best[1])) > 1 or rank)  # the whole caption stands in the message
    all_asked = best and len(_content(best[1])) == len(asked) and (len(asked) > 1 or rank)  # the caption has all that was asked
    # "porters værdikæde" is a name also beside other words ("lav noter til …"); "analyse" alone is not.
    if not (rank == 2 or rank == 1 and len(_content(best[1])) > 1 or whole or all_asked or showing and asked and all(word in content for word in asked)):
        topics = [word for word in asked if word not in _STRONG]
        if showing and topics and all(any(there == word or len(word) >= 5 and there.startswith(word) for there in content) for word in topics):
            # "vis modellen for segmentering" is the figure "Segmenteringsmodellen".
            return (1, len(topics), sum(map(len, topics)), -len(content)), (0, len(message))
        return _by_name(message, words, content)
    return (2, len(shared), best[0] if best else 0, -(len(content) - len([word for word in shared if word in content])), said, len(set(words) & set(message))), best[3] if best else (0, len(message))


def _by_name(message, words, content):
    """"maslows model" for "Maslows behovspyramide", "aida modellen" for "AIDAE-modellen": the word before the model word."""
    for at, word in enumerate(message):
        end = next((end for end in _STRONG[:3] + ('kurve', 'diagram') if word.endswith(end)), None)
        if end is None:
            continue
        said = word[:-len(end)].removesuffix('s') or (message[at - 1] if at and message[at - 1] not in _SMALL else '')
        start = at if word != end else at - 1
        if len(said) < 3:
            continue
        for other in content:
            if other == said or len(said) >= 4 and other.startswith(said) and (len(other) - len(said) <= 2 or other[len(said):].endswith(_STRONG) and len(other) - len(said) <= 10):
                return (1, 1, len(said), -len(content)), (start, at + 1)
    return None


def number(row):
    found = LABEL.match(str(row.get('caption') or row.get('title') or ''))
    return (found[2] or '') if found else ''


# "muligheds- og trusselsmatrix" names two models: the mulighedsmatrix and the trusselsmatrix.
_SHARED_END = re.compile(r'(?i)\b([^\W\d_]{3,})-\s+(og|eller)\s+([^\W\d_]{3,}?)((?:model|matri|pyramide|kurve|tragt|diagram|cirk|hjul|trappe)[^\W\d_]*)')


def named_figures(message, rows, limit=3):
    """The rows ({'caption'} of figures, {'title'} of the book's tables) that the message names, in the order it names
    them; each only once, and the best one for each name."""
    message = str(message or '')
    if NO_FIGURE.search(message):
        return []
    rows, asked = list(rows), list(dict.fromkeys((kind.lower().replace('figure', 'figur').replace('table', 'tabel'), figure) for kind, figure in ASKED.findall(message)))
    if asked:
        # Named by number there is only one right figure, a picture or a table: no other is put in for it. Two books
        # can both have a 5.3: the one that is called what the message calls it ("illustration") comes first.
        found = []
        for kind, figure in asked[:limit]:
            same = [row for row in rows if number(row) == figure]
            said = _runs(tokens(message))
            same.sort(key=lambda row: (''.join(_caption(str(row.get('caption') or row.get('title')))[0]) not in said, not str(row.get('caption') or row.get('title')).casefold().startswith(kind)))
            found += same[:1]
        return found
    message = _SHARED_END.sub(r'\1\4 \2 \3\4', message)
    left, found, places, showing = tokens(message[:600]), [], [], bool(SHOW.search(message))
    pictures = [row for row in rows if row.get('file') and not row.get('formula') and str(row.get('caption') or '').strip()
                and not str(row['caption']).startswith('Figur uden billedtekst')]  # chat_books' own words for a picture without a name
    topics = [word for word in _content(left) if word not in _STRONG]
    if showing and not _names_model(left) and any(row.get('html') and all(word in tokens(row.get('text')) for word in topics) for row in rows):
        # "vis overskudsgrad": the book has a box of its own about it, and the AI chooses between that and a figure that
        # is about more ("Beregning af overskudsgrad"); one called just that is still what was asked for.
        pictures = [row for row in pictures if set(_content(_caption(row['caption'])[0])) == set(topics)]
    while len(found) < limit:
        scored = []
        for place, row in enumerate(pictures):
            value = score(left, row['caption'], showing and not found)
            if not value and row.get('under') and not _content(_caption(row['caption'])[0]):
                value = score(left, row['under'], showing and not found)  # "Figur 12.11" under "AIDA-modellen"
            # A photo's text may mention a model ("Elever arbejder med berettermodellen som led i …"): it is not the model.
            if value and row not in found and (number(row) or value[0][3] >= -3):
                scored.append(((value[0], bool(number(row)), -place), value[1], row))
        if not scored:
            break
        _, (start, end), row = max(scored, key=lambda item: item[0])
        found.append(row)
        places.append(start)
        left = left[:start] + ('|',) * (end - start) + left[end:]
        if not _content(left):
            break
    return [row for _, row in sorted(zip(places, found), key=lambda pair: pair[0])] or _alone(message, pictures)


def _alone(message, pictures):
    """The figure of a message that is only a model's short name or its maker's ("swot", "maslow"): the numbered one
    whose caption begins with it, written as such a name ("SWOT-opsamling …", "Maslows behovspyramide")."""
    words = re.findall(r'[^\W_]+', message)
    if len(words) != 1 or len(words[0]) < 3:
        return []
    said, rows = words[0].casefold(), []
    for row in pictures:
        first = re.match(r'[^\W_]+', name(row['caption']).strip())
        first = first[0] if first and number(row) else ''
        if first.isupper() and len(first) > 2 and _begins([first.casefold()], [said]) or first[:1].isupper() and first.casefold() == said + 's':
            rows.append(row)
    return sorted(rows, key=lambda row: len(_content(_caption(row['caption'])[0])))[:1]


_LEAD_IN = r"^(?:(?:og|så|nu|okay|ok|vis|vise|hvad|med|kan|du|mig|må|jeg|se|gerne|lige|også|prøv|at)\s+)*"
_A_FIGURE = r"(?:\s+(?:figur|model|illustration|billede|tegning)(?:en|len|et)?)?"
_NEXT = re.compile(r'(?i)' + _LEAD_IN + r'(?:den\s+)?(næste|efterfølgende|forrige)' + _A_FIGURE + r'\s*[?.!]*$')
_AGAIN = re.compile(r'(?i)' + _LEAD_IN + r'(?:(dem|begge(?:\s+to)?)|(?:den|det|modellen|figuren|billedet|illustrationen)(?:\s+(første|sidste))?' + _A_FIGURE + r')(\s+(?:igen|en\s+gang\s+til))?\s*[?.!]*$')
_WHAT_OF = re.compile(r'(?i)^(?:og\s+|så\s+)?(?:hvad\s+(?:så\s+)?med\s+|og\s+)(?:den\s+|det\s+)?(.{3,40}?)\s*[?.!]*$|^og\s+(.{3,40}?)\s*[?.!]*$')


def _begins(words, asked):
    """Whether a caption's words begin with the asked ones; the last may be a letter or two longer ("aida", AIDAE)."""
    return words[:len(asked)] == asked or (words[:len(asked) - 1] == asked[:-1] and len(words) >= len(asked) and len(asked[-1]) >= 4
                                           and words[len(asked) - 1].startswith(asked[-1]) and len(words[len(asked) - 1]) - len(asked[-1]) <= 2)


def follow_up(message, shown, rows):
    """The figures a short follow-up is about, as their captions: "vis den igen" and "og den næste" after a figure, and
    "hvad med pull?" after the Push-konceptet. shown: the conversation's figures, the oldest first; rows: the books'
    figures ({'caption', 'book'}) in their order. [] when the message says itself what it is about."""
    message = ' '.join(str(message or '').split())
    shown = [row for row in shown if row.get('file') and number(row)]
    if not shown or len(message) > 80 or NO_FIGURE.search(message) or ASKED.search(message):
        return []
    last = shown[-1]
    found = _NEXT.match(message)
    if found:
        before = [row for row in shown if row['caption'] != last['caption']]
        if found[1].lower() == 'forrige' and before:
            return [before[-1]['caption']]
        *chapter, at = number(last).split('.')
        wanted = '.'.join([*chapter, str(int(at) + (-1 if found[1].lower() == 'forrige' else 1))])
        kind = LABEL.match(last['caption'])[1].casefold()
        return [row['caption'] for row in rows if number(row) == wanted and row.get('book') == last.get('book') and row['caption'].casefold().startswith(kind)][:1]
    found = _AGAIN.match(message)
    if found and (found[2] or found[3] or SHOW.search(message)):
        each = list(dict.fromkeys(row['caption'] for row in shown))
        return each[-2:] if found[1] else each[:1] if (found[2] or '').lower() == 'første' else [last['caption']]
    found = _WHAT_OF.match(message)
    asked = _content(tokens(found[1] or found[2])) if found else []
    if not 0 < len(asked) <= 3:
        return []
    kin, best = _content(_caption(last['caption'])[0])[-1:], []
    for place, row in enumerate(rows):
        words = _content(_caption(row['caption'])[0])
        if number(row) and _begins(words, asked) and len(words) - len(asked) <= 2 and row['caption'] != last['caption']:
            alike = bool(kin and words and (words[-1] == kin[0] or any(words[-1].endswith(end) and kin[0].endswith(end) for end in _STRONG)))
            best.append((not alike, row.get('book') != last.get('book'), len(words), place, row['caption']))
    return [min(best)[-1]] if best else []


def _title(text):
    return re.sub(r'^\s*\d+(?:\.\d+)*\.?\s*', '', str(text or ''))


def about(message, rows, limit=3):
    """The pages ({'title', 'terms', 'bold'}: its title, the words its boxes define and those it sets in bold) that are about just what the message asks:
    "hvad er garanti?" is the page "16.10 Garanti", and "hvad er en målgruppe?" the one whose box defines målgruppe. A
    long message is not about every page it has the word of."""
    words = tokens(str(message or '')[:600])
    runs, asked = _runs(words), sum(map(len, _content(words)))
    found = []
    for place, row in enumerate(rows):
        for rank, text in [(1, _title(row['title']))] + [(0, term) for term in row.get('terms') or ()] + [(2, term) for term in row.get('bold') or ()]:
            said = tokens(text)
            size = sum(map(len, _content(said)))
            if size and ''.join(said) in runs and (size * 2 >= asked or len(_content(said)) > 1):
                found.append((-size, rank, -str(row.get('text') or '').casefold().count(str(text).casefold()) if rank == 2 else 0, place, row))
    return list({id(row): row for *_, row in sorted(found, key=lambda item: item[:4])}.values())[:limit]


_WORD = re.compile(r'[^\W\d_]{4,}')


def words_of(text):
    return set(_WORD.findall(str(text or '').casefold()))


def _apart(one, other, most):
    """How many letters are wrong between two words (missing, added, changed, or two swapped), or most + 1."""
    if abs(len(one) - len(other)) > most:
        return most + 1
    before, line = None, list(range(len(other) + 1))
    for i, letter in enumerate(one, 1):
        now = [i]
        for j, there in enumerate(other, 1):
            cost = min(line[j] + 1, now[j - 1] + 1, line[j - 1] + (letter != there))
            if before is not None and j > 1 and i > 1 and letter == other[j - 2] and one[i - 2] == there:
                cost = min(cost, before[j - 2] + 1)
            now.append(cost)
        if min(now) > most:
            return most + 1
        before, line = line, now
    return line[-1]


_LETTERS = 'abcdefghijklmnopqrstuvwxyzæøåéüñóíáú'


def _one_off(word):
    """Every spelling one slip away from a word."""
    parts = [(word[:at], word[at:]) for at in range(len(word) + 1)]
    return ({a + b[1:] for a, b in parts if b} | {a + b[1] + b[0] + b[2:] for a, b in parts if len(b) > 1}
            | {a + letter + b[1:] for a, b in parts if b for letter in _LETTERS} | {a + letter + b for a, b in parts for letter in _LETTERS}) - {word}


def spelled(message, names, known, used=None):
    """The message with its slips put right by the book's own words, for looking things up only (the AI gets what the
    student wrote): "sor-modllen" is "sor-modellen", "kredsloeb" is "kredsløb". names: the words of the captions and
    titles; known: every word the books have, which is no slip; used: {word: how often} in the subject's own books, for a
    word that only stands in their text. A word that could be two different ones is left alone."""
    def right(match):
        word = match[0].casefold()
        if word in known or word in names or word in _SMALL:
            return match[0]
        for danish in (word.replace('ae', 'æ').replace('oe', 'ø').replace('aa', 'å'),):
            if danish != word and (danish in names or danish in known):
                return danish
        most = 1 if len(word) < 10 else 2
        if len(word) < 5:
            return match[0]
        near = {}
        for name_ in names:
            if abs(len(name_) - len(word)) <= most:
                wrong = _apart(word, name_, most)
                if wrong <= most:
                    near.setdefault(wrong, set()).add(name_)
        best = near.get(min(near)) if near else None
        if best:
            return min(best) if len({plain(name_) for name_ in best}) == 1 else max(best, key=lambda name_: (used or {}).get(name_, 0)) if used else match[0]
        # The commonest of the books' words one slip away, when no other is nearly as common.
        counts = sorted(((used[other], other) for other in _one_off(word) if other in used), reverse=True) if used else []
        return counts[0][1] if counts and (len(counts) == 1 or counts[0][0] >= 2 * counts[1][0] or plain(counts[0][1]) == plain(counts[1][1])) else match[0]
    return _WORD.sub(right, str(message or ''))
