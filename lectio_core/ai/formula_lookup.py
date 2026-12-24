"""Find original formula images and related book sections for a whole list of terms."""
import html
import re
import subprocess

from lectio_core.books.book_hosts import is_book_url
from lectio_core.books.chat_books import book_root

# One word for a formula and its name: "overskudsgradsformel", "dækningsgrad-formlen" (21.12.2026: such a word was no
# formula request, and the answer came from a page with a worked example only).
_COMPOUND = r'\b([a-zæøå]{4,}?)s?-?form(?:el|ler|len|lerne)\b'
COMPOUND = re.compile('(?i)' + _COMPOUND)
REQUEST = re.compile(r'(?i)\b(?:form(?:el|le[nr])\w*|nøgle\s*tal\w*|indekstal\w*)\b|' + _COMPOUND)
_NAMED = re.compile(r'(?i)\bform(?:el|ler|len|lerne)\s+(?:for|til|på|bag|af)\s+([^.?!:;\n]{4,120})')
_STOP = {'og', 'i', 'fra', 'samt', 'som', 'der', 'med', 'når', 'hvor', 'hvis', 'eller', 'ud', 'så', 'kapitel', 'kapitlet', 'afsnit', 'afsnittet',
         'hele', 'alle', 'alt', 'dem', 'denne', 'dette', 'disse', 'opgaven', 'opgave', 'eksamen', 'bogen', 'faget', 'virksomheden'}
_FILLER = {'beregning', 'beregningen', 'beregne', 'beregner', 'udregning', 'udregne', 'regne', 'finde', 'begrebet', 'nøgletallet', 'nøgletal'}
OCR = r'''ObjC.import('Vision')
function run(paths) {
 const request = $.VNRecognizeTextRequest.alloc.init
 request.recognitionLanguages = ['da-DK','en-US']
 const handler = $.VNImageRequestHandler.alloc.initWithURLOptions($.NSURL.fileURLWithPath(paths[0]), $.NSDictionary.dictionary)
 const requests = $.NSMutableArray.alloc.init
 requests.addObject(request)
 if (!handler.performRequestsError(requests, null)) return ''
 return ObjC.unwrap(request.results).map(row => ObjC.unwrap(row.topCandidates(1).firstObject.string)).join('\n')
}'''
RULES = """
Ved formelopslag gælder følgende i stedet for grænsen på tre figurer og reglen om at omskrive formler.
Læs hele elevens tabel i billedet. Brug genkendt_tekst som søgehjælp, aldrig som faglig kilde.
Følg alle overskrifter og rækker i elevens rækkefølge, også gentagelser og umarkerede rækker.
Brug korte mellemoverskrifter. Vis bogens originale formelbillede på en selvstændig linje [F…] under
det relevante navn. Når bogen har både en enkel formel og en uddybende figur, vis begge samlet ved
nøgletallet, medmindre eleven beder om andet. Skeln mellem beregning og sammenhæng.
En sammenhæng skrevet som en lighed kan også bruges til at beregne venstresiden, når man kender
højresiden. Påstå ikke, at man ikke kan regne med den.
Står formlen i en af bogens bokse (bokse), så vis boksen [B…] i stedet for [F…]: den viser bogens egen
formel med brøkstreg og bjælke. Begynd med den, når eleven spørger efter én formel, og skriv ikke selv formlen
en gang til med tegn; forklar den kort under boksen.
Gengiv aldrig LaTeX som tekst. Brug kun en formel, der er belæg for i kilderne. Skeln mellem en
generel formel og et taleksempel. Deles en beregningsregel af flere rækker, så vis reglen og nævn
hver post i rækkefølge. Markér en anvendelse af bogens regel som sådan. Mangler en formel, markér
det ved den konkrete række og fortsæt med resten i samme svar. Bed ikke om ét kapitel ad gangen.
"""


def read_labels(images, stop):
    labels = []
    for image in images[:3]:
        if stop.is_set():
            break
        try:
            result = subprocess.run(['/usr/bin/osascript', '-l', 'JavaScript', '-', image['image_path']],
                                    input=OCR, capture_output=True, text=True, timeout=12, check=True)
        except (OSError, subprocess.SubprocessError):
            continue
        labels.extend(line for line in result.stdout.splitlines() if re.search(r'[^\W\d_]{3}', line))
    return '\n'.join(labels)[:4000]


def formula_alts(view):
    return [html.unescape(label) for label in re.findall(r'<img\b[^>]*\balt="([^"]*)"', view.get('html') or '')
            if '\\' in label]


def without_compounds(text):
    """The text with the name of a formula alone: "find overskudsgradsformel" asks for "find overskudsgrad"."""
    return COMPOUND.sub(lambda match: match[1], str(text or ''))


def stem(word):
    return re.sub(r'(?:erne|ens|en|ets|et)$', '', word) if len(word) >= 9 else word


def named(query):
    """The formulas a message names, each as the stems of its words: "formlen for aktivernes omsætningshastighed og
    overskudsgradsformlen" is [["aktivernes", "omsætningshastighed"], ["overskudsgrad"]]."""
    query, found = str(query or ''), []
    for match in _NAMED.finditer(COMPOUND.sub(';', query)):
        for part in re.split(r'(?i),|\bog\b|\bsamt\b', match[1]):
            words = []
            for word in re.findall(r'[a-zæøå0-9]+', part.casefold()):
                if word in _STOP or len(words) == 4:
                    break
                if len(word) >= 5 and word not in _FILLER:
                    words.append(stem(word))
            if words:
                found.append(words)
    found += [[match[1].casefold()] for match in COMPOUND.finditer(query)]
    return [words for number, words in enumerate(found) if words not in found[:number]][:6]


def defines(formula, words):
    """Whether a formula (its LaTeX or plain text) says what the named words are: they stand before its =."""
    left, equals, _ = re.sub(r'\\[a-zA-Z]+', ' ', str(formula or '')).casefold().partition('=')
    return bool(equals and words) and all(word in left for word in words)


def said(formula, query):
    """Whether the message has the formula's own name word for word, also a short one ("DB pr.stk.", "chi i
    anden-bidrag"): how long the name is, 0 when it is not there."""
    left, equals, _ = html.unescape(re.sub(r'\\[a-zA-Z]+', ' ', str(formula or ''))).casefold().partition('=')
    words = re.findall(r'[a-zæøå0-9]+', left)
    if not equals or sum(map(len, words)) < 5 or len(words) > 7:
        return 0
    return len(''.join(words)) if re.search(r'(?<![a-zæøå0-9])' + r'[^a-zæøå0-9]*'.join(map(re.escape, words)) + r'(?![a-zæøå0-9])', str(query or '').casefold()) else 0


def with_named_formulas(answer, query, table, marker):
    """The answer with the book's own formula first for each formula the message names, when the AI left it out though
    it was read: the student asked for the formula itself, not for a description of it."""
    shown = [table[ident] for ident in marker.findall(answer) if ident in table]
    # The chapters stand in the order they answer the message: the formula of the first one, by its plainest name.
    chapters = list(dict.fromkeys(row.get('url') for row in table.values()))
    missing = []
    for words in named(query):
        if any(defines(row.get('formula'), words) for row in shown):
            continue
        found = [row for row in table.values() if defines(row.get('formula'), words)]
        if found:
            best = min(found, key=lambda row: (chapters.index(row.get('url')), len(row['formula'].partition('=')[0])))
            shown.append(best)
            missing.append('[' + best['id'] + ']')
    if not shown:
        best = max(table.values(), key=lambda row: said(row.get('formula'), query), default=None)
        if best and said(best.get('formula'), query):
            missing.append('[' + best['id'] + ']')
    return '\n\n'.join(missing + [answer])


def in_boxes(answer, table, marker):
    """A formula that stands in one of the book's boxes is shown as that box, whichever of the two the AI chose."""
    boxes = {}
    for ident, row in table.items():
        if row.get('html') and row.get('formula'):
            boxes.setdefault(row['formulas'][0]['file'], ident)
    return marker.sub(lambda match: '[' + boxes.get((table.get(match[1]) or {}).get('file'), match[1]) + ']', answer)


def terms(text):
    text = without_compounds(text)
    return set(re.findall(r'[a-zæøå]{5,}', text.casefold())) - {
        'formel', 'formler', 'formlen', 'formlerne', 'bogen', 'gerne', 'finde', 'samme', 'rækkefølge',
        'nøgle', 'nøgletal', 'disse', 'billede', 'billedet', 'tabellen', 'tabel', 'præsentere', 'gange'}


def missing_labels(query, sources):
    definitions = ' '.join(formula.split('=', 1)[0].casefold() for source in sources
                           for formula in source.get('formler', []) if '=' in formula)
    labels = re.findall(r'(?im)^([a-zæøå][a-zæøå -]{3,60}),\s*(?:%|gange)\s*$', query)
    labels = [label for label in labels if label.casefold() not in definitions]
    labels += [' '.join(words) for words in named(query)
               if not any(defines(formula, words) for source in sources for formula in source.get('formler', []))]
    return list(dict.fromkeys(labels))[:3]


def pair_originals(answer, sources, marker):
    pairs = {}
    for source in sources:
        figures = source.get('figurer', [])
        for simple, diagram in zip(figures, figures[1:]):
            expression = simple['billedtekst']
            caption = diagram['billedtekst'].casefold()
            if '=' not in expression or 'bestanddele' not in caption:
                continue
            names = terms(re.sub(r'\\[a-zA-Z]+', '', expression.split('=', 1)[0]))
            if names and all(name in caption for name in names):
                pair = (simple['id'], diagram['id'])
                pairs.update(dict.fromkeys(pair, pair))
                factors = terms(re.sub(r'\\[a-zA-Z]+', '', expression.split('=', 1)[1]))
                for related in figures:
                    label = related['billedtekst'].casefold()
                    if factors and 'sammenhæng' in label and all(word in label for word in names | factors):
                        pairs[related['id']] = (*pair, related['id'])
                for chapter in sources:
                    if chapter['book'] != source['book']:
                        continue
                    for other in chapter.get('figurer', []):
                        left, equals, right = other['billedtekst'].partition('=')
                        if equals and r'\frac' in right and all(name in left.casefold() for name in names):
                            pairs[other['id']] = (other['id'], *pair)
    emitted = set()

    def together(match):
        pair = pairs.get(match[1])
        if not pair:
            return match[0]
        originals = [ident for ident in pair if ident not in emitted]
        emitted.update(pair)
        return '\n\n'.join('[' + ident + ']' for ident in originals)

    return marker.sub(together, answer)


def figure_priority(figure, wanted):
    caption = figure['caption'].casefold()
    return ('bestanddele' not in caption and 'beregning' not in caption,
            -sum(word in caption for word in wanted), len(caption))


def chapters(query, library, books, saved):
    roots = {book_root(book['url']) for book in library}
    wanted, asked = terms(query), named(query)
    pages = {}
    for book in books:
        root = book_root(book.get('url'))
        if root not in roots:
            continue
        for entry in book.get('entries') or []:
            url = entry.get('url')
            if is_book_url(url) and book_root(url) == root and entry.get('title'):
                pages[url] = (book.get('title', ''), entry['title'], [], [])
    for page in saved:
        if book_root(page['url']) in roots:
            pages[page['url']] = (page['book'], page['title'], page['formulas'], page['captions'])
    ranked = []
    for url, (book, title, formulas, captions) in pages.items():
        def hits(text):
            lower = text.casefold()
            return {word for word in wanted if word in lower}
        names = hits(title)
        definitions = set()
        for formula in formulas:
            if '=' in formula:
                definitions.update(hits(formula.split('=', 1)[0]))
        figures = hits(' '.join(captions))
        related = hits(' '.join(formulas))
        # The page that has the very formula asked for by name comes first, whatever words the others share with it.
        exact = sum(any(defines(formula, words) for formula in formulas) for words in asked) or int(any(said(formula, query) for formula in formulas))
        if not (exact or definitions or names or figures or related):
            continue
        score = 60 * exact + 20 * len(definitions) + 4 * len(names) + 3 * len(figures) + len(related)
        if re.match(r'(?i)^(opgave|case|øvelse)', title):
            continue
        if names and 'beregning' in title.casefold():
            score += 18 if 'indekstal' in names else 4
        ranked.append((score, url, book, title, definitions | names))
    ranked.sort(key=lambda row: (-row[0], row[1]))
    covered, first, rest = set(), [], []
    for score, url, book, title, matches in ranked:
        target = first if matches - covered or score >= 20 else rest
        covered.update(matches)
        target.append((dict(title=book), dict(title=title, url=url)))
    return (first + rest)[:12]

