"""Keep internal retrieval IDs out of prose, without losing source bindings or maths.

The browser uses the same rules in withoutSourceCodes; the shared fixture tests
both implementations. Source IDs stay in citations metadata, never in answer text.
"""
import re

SOURCE_LABEL_INSTRUCTION = '''Kilde-ID'er som K1, K7, K26 og W1 er kun interne nøgler.
Skriv dem aldrig i answer, overskrifter, tabeller eller forklaringer, heller ikke i
parenteser, intervaller eller lister. Undlad kildehenvisninger og beskrivelser af,
hvor oplysningerne blev hentet, i dokumenterne. Returnér fortsat de brugte kilde-ID'er i
det særskilte citations-felt, så appen kan åbne de rigtige kilder.'''

_LABEL = r'[KW](?:\d+|\(\s*\d+\s*\))(?:[ \t]*[-–—][ \t]*(?:[KW])?\d+)?'
_SEPARATOR = r'[ \t]*(?:[,;]|\bog\b|\band\b|&)[ \t]*'
_SEQUENCE = _LABEL + r'(?:' + _SEPARATOR + _LABEL + r')*'
_ONLY_LABELS = re.compile(r'\s*' + _LABEL + r'(?:' + _SEPARATOR + r'(?:' + _LABEL + r'|\d+))*\s*', re.I)
_TOKEN = re.compile(r'(?<![\w$])' + _LABEL + r'(?!\w)', re.I)
_CELL_CONTEXT = re.compile(r'(?:celler?|cellen|cells?|området?|range)\s+(?:(?:\$?[A-Z]{1,3}\$?\d+)\s*(?:[:,;]|og|and|til|[-–—])\s*)*$', re.I)
_DATA_LABEL = r'(?:varen(?:ummer|r\.?)|artikel(?:nummer|nr\.?)|produkt(?:kode|nummer)|konto(?:nummer|nr\.?)?|ordre(?:nummer|nr\.?)|SKU|vitamin)'


def without_source_codes(value, known=None):
    """Remove retrieval labels only; keep real numbers, code, links and Excel cells.

    known: the source IDs the writer actually received. A bare token outside them
    (fx the product "W25") is data, not a source label.
    """
    text = str(value or '')
    if not _TOKEN.search(text):
        return text
    saved = []

    def protect(match):
        saved.append(match.group(0))
        return '\ue100' + str(len(saved) - 1) + '\ue101'

    # A lone backticked source label is still a source label, not a code sample.
    text = re.sub(r'`([^`\n]+)`', lambda m: m.group(1) if _ONLY_LABELS.fullmatch(m.group(1)) else m.group(0), text)
    text = re.sub(r'```[^\n]*\n[\s\S]*?(?:```|\Z)|`[^`\n]+`|https?://[^\s<>]+', protect, text)

    def preserve_cell(match):
        before, after = text[:match.start()], text[match.end():]
        bare = not re.search(r'[(\[][^()\[\]\n]*$', before)
        token = match.group(0).upper()
        # Source IDs are numbered from 1 and stay below 100: a bare W100 or K113 outside
        # a citation bracket is a product, room or account name (fx »W100 giver 1.800 kr.«).
        if bare and (re.fullmatch(r'[KW]\d{3,}', token)
                     or (known is not None and re.fullmatch(r'[KW]\d+', token) and token not in known)):
            return protect(match)
        lines=before.split('\n');table=[]
        for line in reversed(lines):
            if not line.lstrip().startswith('|'):break
            table.append(line)
        # K113 can be a product number, and K7 can be an actual Excel cell.
        if (before.endswith('!') or _CELL_CONTEXT.search(before[-120:])
                or re.search(_DATA_LABEL+r'\s*[:=]?\s*$',before[-80:],re.I)
                or (table and re.search(_DATA_LABEL,'\n'.join(table),re.I))
                or re.search(r'[=+*/×÷^][ \t]*$', before)
                or re.match(r'[ \t]*(?:[=+*/×÷^]|:\$?[A-Z]{1,3}\$?\d+)', after, re.I)
                or (before.endswith(':') and re.search(r'[A-Z]\d+:$', before, re.I))):
            return protect(match)
        return match.group(0)

    text = _TOKEN.sub(preserve_cell, text)
    if not _TOKEN.search(text):
        return str(value or '')
    # Remove code-only citation groups, including shorthand lists such as [K1, 2, 3].
    text = re.sub(r'(\*\*|__|\*|_)(?:\(|\[)?(' + _SEQUENCE + r')(?:\)|\])?\1', '', text, flags=re.I)
    text = re.sub(r'(?:\(([^()\n]*)\)|\[([^\[\]\n]*)\])(?:[ \t]*[,;][ \t]*)?',
                  lambda m: '' if _ONLY_LABELS.fullmatch(m.group(1) or m.group(2) or '') else m.group(0), text)
    text = re.sub(r'(?<!\w)(kildehenvisning(?:en)?|henvisning(?:en)?)[ \t]+til[ \t]+' + _SEQUENCE + r'(?!\w)', r'\1', text, flags=re.I)
    text = re.sub(r'(\*\*|__|\*|_)(' + _SEQUENCE + r')\1', '', text, flags=re.I)
    text = re.sub(r'(?<![\w$])' + _SEQUENCE + r'(?!\w)(?:[ \t]*[,;][ \t]*)?', '', text, flags=re.I)
    # Mixed references keep the human source names and page numbers.
    for _ in range(3):
        text = re.sub(r'([\[(])[ \t]*[,;]?[ \t]*', r'\1', text)
        text = re.sub(r'[ \t]*[,;]?[ \t]*([\])])', r'\1', text)
        text = re.sub(r'\([ \t]*\)|\[[ \t]*\]', '', text)
    text = re.sub(r'(?m)^[ \t]*(?:#{1,6}[ \t]*)?(?:Kilder?|Sources?)[ \t]*:[ \t]*$', '', text, flags=re.I)
    text = re.sub(r'(?<=\S)[ \t]{2,}', ' ', text)
    text = re.sub(r'[ \t]+([.,;:!?])', r'\1', text)
    text = re.sub(r'(?<!\.)\.[ \t]*\.(?!\.)', '.', text)
    text = re.sub(r'[ \t]+(?=\n|$)', '', text)
    text = text.strip()
    return re.sub(r'\ue100(\d+)\ue101', lambda m: saved[int(m.group(1))], text)


def outside_code_fences(text, rule):
    """Apply a prose rule only outside ``` fenced blocks; diagrams and code keep their spacing."""
    parts = re.split(r'(```[^\n]*\n[\s\S]*?(?:```|\Z))', str(text or ''))
    return ''.join(part if index % 2 else rule(part) for index, part in enumerate(parts))


_NAME = r"[A-Z][\w&.'’-]*(?:[ \t]+(?:of|for|the|and|[A-Z][\w&.'’-]*)){0,4}"
_CITATION_TAIL = re.compile(r'(?m)(\S+)([.!?])([ \t]+)(' + _NAME + r'(?:[ \t]*,[ \t]*' + _NAME + r')*)[ \t]*$')
# The same citation written as markdown links ("… in 1945. [The Orwell Foundation](https://…)").
# Later link cleanup would turn it into a bare name, so it is dropped here as well.
_LINK = r'\[[^\]\n]+\]\(https?://[^\s)]+\)'
_LINK_TAIL = re.compile(r'(?m)(\S+)([.!?])([ \t]+)(' + _LINK + r'(?:[ \t]*,[ \t]*' + _LINK + r')*)[ \t]*$')
_ABBREVIATIONS = {'mr', 'mrs', 'ms', 'dr', 'st', 'vs', 'prof', 'gen', 'no', 'fig', 'ca', 'fx', 'mfl', 'osv'}


def without_trailing_source_names(text):
    """Drop a bare source name the writer appended after a sentence ("… on TikTok. Spectrum News").

    Only a short run of capitalised names with no punctuation of its own, at the end of a
    line after a finished sentence (not "U.S. Army" or "Mr. Smith"), counts. Used for
    answers that searched the web.
    """
    def drop(match):
        word = match.group(1).strip('*_"”’)').rstrip('.')
        sentence_end = re.search(r"[a-zæøå0-9\"”’)]$", match.group(1)) and word.casefold() not in _ABBREVIATIONS
        return match.group(1) + match.group(2) if sentence_end else match.group(0)
    return outside_code_fences(text, lambda part: _CITATION_TAIL.sub(drop, _LINK_TAIL.sub(drop, part)))


def clean_assistant_messages(messages):
    """Migrate saved assistant prose only; user text and source metadata stay exact."""
    changed = False
    for message in messages:
        if message.get('role') != 'assistant':
            continue
        for field in ('content', 'text'):
            if isinstance(message.get(field), str):
                original = message[field]
                cleaned = without_source_codes(original)
                if original != cleaned:
                    message[field] = cleaned
                    changed = True
    return changed
