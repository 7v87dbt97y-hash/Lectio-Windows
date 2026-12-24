"""A wider look in the books when the exact words find nothing: "Hook og gimmick" is the section "2.2 Hooks og gimmicks".

Each word is searched alone too. A section is taken when its title holds every word in any inflection. When the
student searches, the book's own full-text results count as well: the words are found in their context.
"""
import re
import unicodedata

_STOP = {'og', 'i', 'om', 'af', 'på', 'til', 'for', 'med', 'en', 'et', 'den', 'det', 'de', 'der', 'som', 'ved', 'fra',
         'and', 'the', 'of', 'in', 'on', 'to', 'an', 'a', 'y', 'el', 'la', 'los', 'las', 'del'}
_ENDINGS = ('erne', 'ene', 'ers', 'ere', 'er', 'en', 'et', 'es', 'e', 's')
_NUMBERED = re.compile(r'^\d+(?:\.\d+)*\.?\s')
MAX_QUERIES = 4


def _tokens(value):
    return re.findall(r'[^\W\d_]+|\d+', unicodedata.normalize('NFC', str(value or '')).casefold())


def content_words(name):
    return [word for word in dict.fromkeys(_tokens(name)) if word not in _STOP and len(word) >= 3]


# Words a student adds to the name of the thing ("SMOK model", "aida modellen", "formlen for overskudsgrad") that
# say what kind of thing it is, not which one: a heading with only that word ("Sarasvathys effectuation model") is
# no find for it.
_KIND_WORDS = {'model', 'modellen', 'modeller', 'modellerne', 'modellens', 'teori', 'teorien', 'teorier', 'begreb',
               'begrebet', 'begreber', 'begreberne', 'formel', 'formlen', 'formler', 'formlerne', 'skabelon', 'skabelonen',
               'definition', 'definitionen', 'forklaring', 'forklaringen', 'beregning', 'beregningen', 'metode', 'metoden',
               'figur', 'figuren', 'diagram', 'diagrammet', 'models', 'theory', 'concept', 'formula'}


def key_words(name):
    """The words that say which thing is searched for: the content words without the kind words, unless there are
    only kind words ("modeller")."""
    words = content_words(name)
    return [word for word in words if word not in _KIND_WORDS] or words


def _stem(word):
    for ending in _ENDINGS:
        if word.endswith(ending) and len(word) - len(ending) >= 4:
            return word[:-len(ending)]
    return word


def same_word(one, other):
    """The same word in another form: hook/hooks, investering/investeringer, indtjening/indtjeningsevne, but not hook/hoved."""
    if one == other or _stem(one) == _stem(other):
        return True
    short, long = sorted((one, other), key=len)
    return len(short) >= 4 and long.startswith(short) and len(long) - len(short) <= 4


def compound_part(word, part):
    """part is the word a compound is built on: promotionsmodellen/promotion, regnskabsanalyse/regnskab. Only a part
    of some length counts, at the compound's start, so "model" and "analyse" alone say nothing."""
    return len(part) >= 6 and len(word) - len(part) >= 4 and word.startswith(part)


def title_holds_all(name, title):
    words, have = content_words(name), _tokens(title)
    return bool(words) and all(any(same_word(word, part) for part in have) for word in words)


def wide_queries(name):
    """Searches to try: the words without the small ones, then each word alone, the rarest-looking (longest) first."""
    words = content_words(name)
    together = ' '.join(words)
    alone = sorted(words, key=len, reverse=True) if len(words) > 1 else []
    return list(dict.fromkeys([together, *alone]))[:MAX_QUERIES] if words else []


def _depth(hit):
    number = str(hit.get('title') or '').split()[0].strip('.')
    return (number.count('.'), len(str(hit.get('title') or '')))


def _page(row):
    return str(row.get('url') or '').split('#', 1)[0]


def best_hit(name, results, loose=False, menu=()):
    """The section to show from {query: rows}, or None. loose: the student asked, so the search's first page will do for one word.

    A search page also holds the book's own menu, whatever was searched for: menu is the pages seen when
    searching for nonsense, and they say nothing about the words except by their title.
    """
    words = content_words(name)
    rows = [row for hits in results.values() for row in hits if _NUMBERED.match(str(row.get('title') or ''))]
    named = [row for row in rows if title_holds_all(name, row['title'])]
    if named:
        # The same order as everywhere a book is searched (heading_order): the general before what elaborates on it.
        return dict(min(named, key=lambda row: heading_order(name, row['title'])[:1] + _depth(row)), match='title')
    menu = set(menu)
    results = {query: [row for row in hits if _page(row) not in menu] for query, hits in results.items()}
    # Beyond a fitting title only when the student asked: on its own, the app must not read a chapter into a lesson on a guess.
    if not loose:
        return None
    rows = [row for hits in results.values() for row in hits if _NUMBERED.match(str(row.get('title') or ''))]
    # The same page for every word on its own: it is about all of them.
    per_word = [{_page(row) for row in results.get(word, []) if _NUMBERED.match(str(row.get('title') or ''))} for word in words]
    if len(words) > 1 and all(word in results for word in words):
        shared = set.intersection(*per_word)
        if shared:
            return dict(next(row for row in rows if _page(row) in shared), match='context')
    # One word: the book's own best page. Several words must meet on one page, or the search is about something else.
    if rows and len(words) == 1:
        return dict(rows[0], match='context')
    return None


def _title(row):
    return ' '.join(str(row.get('title') or '').split('|', 1)[0].split())


# What a heading is, for the order of the finds: the model, the template or the section itself is general and comes
# first; an example, a calculation, a figure or a summary elaborates on it and follows; an exercise, a training page
# or a tool to work with (the book's "AI-sparringspartner") explains nothing and comes last.
# The words are the books' own, in the languages the subjects are taught in (Danish, English, Spanish, German, French).
_ELABORATES = re.compile(r'(?i)^(?:eksemp\w*|illustration\w*|figur\w*|tabel\w*|billede\w*|resum\w*|centrale\s+begreber|beregning\w*|'
                         r'definition\w*|opsamling\w*|video\w*|krav\s+til|fokuspunkt\w*|faktaboks\w*|kilde\s+\d|tekst\s+\d|'
                         r'examples?|figures?|tables?|summary|key\s+(?:terms|concepts)|fact\s+box|'
                         r'ejemplos?|figuras?|tablas?|resumen|beispiele?|abbildung\w*|tabelle\w*|zusammenfassung|exemples?|tableau\w*)(?!\w)')
_PRACTICE = re.compile(r'(?i)^(?:opgaver?|øvelser?|cases?|pbl|træning\w*|din\s+ai|test|quiz\w*|svar|løsning\w*|her\s+kan\s+du|'
                       r'interaktiv\w*|arbejdsspørgsmål|spørgsmål|aktivitet\w*|eksamens\w*|'
                       r'exercises?|tasks?|activit(?:y|ies)|practice|questions?|assignments?|while[- ]reading|pre[- ]reading|post[- ]reading|'
                       r'ejercicios?|actividad(?:es)?|tareas?|preguntas?|práctica|übung\w*|aufgaben?|fragen|exercices?|activités?)(?!\w)'
                       r'|\bai-sparringspartner\b')


def acronym_words(word, parts):
    """The words in parts whose first letters spell word: "bmc" in ["business", "model", "canvas"] gives those three.
    Only a short word of letters can be an abbreviation, and the words must stand side by side."""
    if not 3 <= len(word) <= 5 or not word.isalpha():
        return []
    names = [part for part in parts if part.isalpha() and part not in _STOP]
    for start in range(len(names) - len(word) + 1):
        run = names[start:start + len(word)]
        if all(len(part) >= 3 for part in run) and ''.join(part[0] for part in run) == word:
            return run
    return []


# Words in a heading that say nothing more than the searched words do: "AIDAE-modellen", "Skabelon: SWOT-opstilling",
# "Interaktiv Boston-model", "14. Marketingmix (B)".
_NEUTRAL = {'model', 'modellen', 'modeller', 'modellerne', 'skabelon', 'skabeloner', 'skabelonen', 'opstilling', 'interaktiv',
            'begrebet', 'gf', 'analyse', 'analysen'}


def heading_order(name, title):
    """Where a heading that names the words stands among the finds: (elaborates, other words, depth).

    General first: "6.1 SOR-modellen" and "Skabelon: SWOT-opstilling" (0 other words) before "15.2 Afkastningsgrad,
    overskudsgrad og aktivernes omsætningshastighed", a chapter before its sections ("14. Marketingmix" before
    "14.1 …"), a numbered section before a heading inside a page, and all of them before "13.2 Eksempel på beregning af
    overskudsgrad", "Illustration 8.8: Ansoffs vækstmatrix" and "Opgave 8.10: Vækststrategier i Coop".
    """
    words = content_words(name)
    plain = _NUMBERED.sub('', str(title or '')).strip()
    spelled = {part for word in words for part in acronym_words(word, _tokens(plain))}
    others = [part for part in _tokens(plain) if len(part) >= 2 and not part.isdigit() and part not in _STOP and part not in _NEUTRAL
              and part not in spelled and not any(same_word(word, part) or compound_part(word, part) for word in words)]
    number = _NUMBERED.match(str(title or ''))
    depth = number[0].strip().strip('.').count('.') if number else 5
    return (2 if _PRACTICE.search(plain) else 1 if _ELABORATES.match(plain) else 0, len(others), depth)


def ranked_pages(name, rows, menu=(), limit=3):
    """The pages to show for words the student searched for, best first: the book's own full-text hits.

    A search page lists the pages where the words stand, and also the book's own menu. menu is the pages a search
    for nonsense shows: they are dropped unless their title names the words. A title that holds every word comes
    first ("12.5 AIDA-modellen"), then titles with some of them or with the word a compound is built on ("Promotion"
    for "promotionsmodellen"), then the rest in the book's own order: a model that is only named inside a page
    ("Gallups kompasmodel" on the page "Modtager") is found by that. Among the titles that name the words, the
    general comes first and what elaborates on it after (heading_order): the model, template or section itself,
    then examples, calculations, figures and exercises. A page listed under several headings counts once, by the
    heading that names the words. Books without numbered sections count like the others.
    """
    # "SMOK model": only "smok" says which model, so a heading with only "model" in it is no find (key_words).
    words, menu, best = key_words(name), set(menu), {}
    for order, row in enumerate(rows):
        title, page = _title(row), _page(row)
        if len(title) < 3 or len(title) > 160 or not page:
            continue
        have = _tokens(title)
        # An abbreviation is the heading that spells it out: "BMC" is "2.4 Business Model Canvas".
        hits = sum(any(same_word(word, part) for part in have) or bool(acronym_words(word, have)) for word in words)
        # "promotionsmodellen" has no heading of its own: the heading of the word it is built on ("Promotion") is next best.
        parts = 0 if hits else sum(any(compound_part(word, part) for part in have) for word in words)
        if page in menu and not (words and hits == len(words)):
            continue
        rank = 0 if words and hits == len(words) else 1 if hits or parts else 2
        # The word itself, in any inflection, before a word that only begins like it: "14. Marketingmix" before
        # "Marketing" for "marketingmix", and "9 Betalingsbalance …" as good as "… betalingsbalancen".
        exact = sum(any(word == part or _stem(word) == _stem(part) for part in have) or bool(acronym_words(word, have)) for word in words)
        # A heading inside the page that names the words ("AIDAE-modellen" far down "22.2 Promotionbudskab …") is
        # where the page is opened (section), so what was searched for is the first thing shown; the whole page is
        # still read, since the model's figure and explanation stand in the blocks after its heading.
        section = title if rank == 0 and '#' in str(row.get('url') or '') else ''
        # A page whose own title names the words is more general than a heading inside a page: "15.6 Produktets
        # livscyklus (PLC)" speaks for its page, not the "Skriveguide til PLC" further down it.
        kind, others, depth = heading_order(name, title) if rank < 2 else (0, 0, 0)
        inner = 1 if '#' in str(row.get('url') or '') else 0
        key = (rank, -(hits or parts), -exact, kind, others, inner, depth)
        choice = (rank, -(hits or parts), -exact, inner, kind, others, depth)
        item = (key, order, bool(parts), dict(row, title=title, url=page, section=section), choice)
        # One page is listed under several of its headings: the one that names the words speaks for the page, its
        # own title before a heading inside it.
        if page not in best or choice < best[page][4]:
            best[page] = item
    kept = sorted(best.values(), key=lambda item: item[:2])
    # A heading names the words exactly ("AIDAE-modellen"): pages that only mention them somewhere are left out, and
    # so are the headings that only begin like them or are built on a part of them.
    if kept and kept[0][0][0] == 0:
        kept = [item for item in kept if item[0][0] == 0 or (item[0][0] == 1 and not item[2])]
    return [dict(row, match='title' if key[0] == 0 else 'context') for key, _, _, row, _ in kept[:limit]]


# Pages the book excerpts may come from that only mention the words: kept after the titled pages, at least this many.
CONTEXT_PAGES = 3


def candidate_pages(name, rows, menu=(), limit=6):
    """The pages a formula, a model or an explanation of the words may stand on, for the book excerpts.

    ranked_pages leaves out the pages that only mention the words once a heading names them; here they count too,
    since the book often defines a word on a page whose title does not name it: "Overskudsgraden" is defined in
    "13.1 Indholdet af en analyse af indtjeningsevnen", while "15.2 Afkastningsgrad, overskudsgrad og …" names it.
    The titled pages come first, then the pages the book's search lists most often (a page is listed once for each
    place the words stand), in the search's own order; exercise pages last. Menu pages never count.
    """
    menu = set(menu)
    titled = ranked_pages(name, rows, menu, limit)
    shown = {row['url'] for row in titled}
    counts, first, titles = {}, {}, {}
    for order, row in enumerate(rows):
        title, page = _title(row), _page(row)
        if len(title) < 3 or len(title) > 160 or not page or page in menu or page in shown:
            continue
        counts[page] = counts.get(page, 0) + 1
        first.setdefault(page, order)
        # The page's own title ("13.1 Indholdet af …") speaks for it, not a box inside it ("Figur 13.5 …").
        if page not in titles or ('#' not in str(row.get('url') or '') and titles[page][1]):
            titles[page] = (title, '#' in str(row.get('url') or ''))
    context = sorted(counts, key=lambda page: (bool(_PRACTICE.search(_NUMBERED.sub('', titles[page][0]))), -counts[page], first[page]))
    context = [dict(title=titles[page][0], url=page, section='', match='context') for page in context]
    room = max(1, limit - min(CONTEXT_PAGES, len(context)))
    chosen = titled[:room]
    return chosen + context[:limit - len(chosen)]


def shared_pages(results):
    """Rows of the pages every word's own search found: {word: rows} → rows, in the first word's order."""
    pages = [{_page(row) for row in rows} for rows in results.values()]
    if not pages or not all(pages):
        return []
    shared = set.intersection(*pages)
    return [row for row in next(iter(results.values())) if _page(row) in shared]
