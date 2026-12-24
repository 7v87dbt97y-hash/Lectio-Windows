"""The Spanish tenses by their Danish names in Træning (10.12.2026, asked for: "førnutid", never "pretérito perfecto").

The grammar page, the conjugation schemes, the dictionary's table and every AI answer in Spansk name a tense in Danish.
The Spanish names are kept here only so the tutor understands a student, a book or an exam set that uses them, and so
the subject's books, whose chapters have the Spanish names, are still found for a topic picked by its Danish name."""
import re

# Danish name = Spanish name. The Danish names are those of the Danish tense system ("førnutid", "fortids fremtid"),
# the same as the dictionary's table (dictionary_lookup.SCHEME_BLOCKS).
TENSES = (
    ('nutid', 'presente'),
    ('førnutid', 'pretérito perfecto'),
    ('afsluttet datid', 'pretérito indefinido'),
    ('uafsluttet datid', 'pretérito imperfecto'),
    ('førdatid', 'pretérito pluscuamperfecto'),
    ('fremtid', 'futuro'),
    ('førfremtid', 'futuro perfecto'),
    ('fortids fremtid', 'condicional'),
    ('fortids førfremtid', 'condicional perfecto'),
    ('konjunktiv', 'subjuntivo'),
    ('konjunktiv i nutid', 'presente de subjuntivo'),
    ('konjunktiv i datid', 'imperfecto de subjuntivo'),
    ('konjunktiv i førnutid', 'pretérito perfecto de subjuntivo'),
    ('konjunktiv i førdatid', 'pluscuamperfecto de subjuntivo'),
    ('indikativ', 'indicativo'),
    ('imperativ', 'imperativo'),
    ('infinitiv', 'infinitivo'),
    ('gerundium', 'gerundio'),
    ('participium', 'participio'),
)

# The grammar page's topics that had Spanish names until 10.12.2026, by their new names. A conversation saved before
# gets the new names when the app starts (Training.__init__), its title too when the app made it.
RENAMED_TOPICS = {
    'Pretérito perfecto': 'Førnutid',
    'Pretérito indefinido': 'Afsluttet datid',
    'Imperfecto': 'Uafsluttet datid',
    'Indefinido eller imperfecto': 'Afsluttet eller uafsluttet datid',
    'Futuro': 'Fremtid',
    'Condicional': 'Fortids fremtid',
    'Subjuntivo': 'Konjunktiv',
}
# What the books are searched for when such a topic is picked: the Spanish name their chapters have.
BOOK_WORDS = {new: old for old, new in RENAMED_TOPICS.items()}
SUBJECT = 'Spansk'


# A short label the app keeps (a task's kind, "Omskriv til perfektum") with a tense by its Spanish or Latin name, and
# the Danish name it gets. The longest names first, so "pretérito perfecto" is not read as "perfecto".
LABEL_NAMES = (
    ('pretérito pluscuamperfecto', 'førdatid'), ('pluscuamperfecto', 'førdatid'), ('pluskvamperfektum', 'førdatid'),
    ('pretérito perfecto', 'førnutid'), ('pretérito indefinido', 'afsluttet datid'), ('pretérito imperfecto', 'uafsluttet datid'),
    ('condicional perfecto', 'fortids førfremtid'), ('futuro perfecto', 'førfremtid'),
    ('perfecto', 'førnutid'), ('perfektum', 'førnutid'), ('indefinido', 'afsluttet datid'), ('præteritum', 'afsluttet datid'),
    ('imperfecto', 'uafsluttet datid'), ('imperfektum', 'uafsluttet datid'), ('futuro', 'fremtid'), ('futurum', 'fremtid'),
    ('condicional', 'fortids fremtid'), ('konditionalis', 'fortids fremtid'), ('subjuntivo', 'konjunktiv'),
    ('presente', 'nutid'), ('præsens', 'nutid'),
)
_LABEL_NAME = re.compile(r'(?<!\w)(' + '|'.join(re.escape(name) for name, _ in LABEL_NAMES) + r')(?!\w)', re.IGNORECASE)
_LABEL_DANISH = {name: danish for name, danish in LABEL_NAMES}


def danish_label(subject, label):
    """A label the app made and keeps, with the tenses by their Danish names in Spansk ("Omskriv til førnutid")."""
    if subject != SUBJECT or not isinstance(label, str):
        return label
    named = _LABEL_NAME.sub(lambda found: _LABEL_DANISH[found.group(1).lower()], label)
    return named[:1].upper() + named[1:] if label[:1].isupper() else named


# The grammar page's topic that names two tenses at once ("Afsluttet eller uafsluttet datid") is searched for by both.
SEARCH_NAMES = TENSES + (('afsluttet eller uafsluttet datid', 'pretérito indefinido pretérito imperfecto'),)
_DANISH_NAME = re.compile(r'(?<!\w)(' + '|'.join(re.escape(danish) for danish, _ in sorted(SEARCH_NAMES, key=lambda pair: -len(pair[0])))
                          + r')(?!\w)', re.IGNORECASE)
_SPANISH_NAME = {danish: spanish for danish, spanish in SEARCH_NAMES}


def search_text(subject, text):
    """What the subject's material and books are searched for: in Spansk the Spanish name of every tense the text
    names in Danish, then the text, since the material and the books name the tenses in Spanish ("førnutid" finds
    "El pretérito perfecto"). Only for searching: the student's message and what the tutor reads stay as written."""
    if subject != SUBJECT or not isinstance(text, str):
        return text
    names = list(dict.fromkeys(_SPANISH_NAME[found.lower()] for found in _DANISH_NAME.findall(text)))
    return ' '.join(names + [text]) if names else text


def renamed_topics(topics):
    """A drill's topics by the names the grammar page has now."""
    return list(dict.fromkeys(RENAMED_TOPICS.get(topic, topic) for topic in topics))


def book_wish(subject, topic):
    """What the books are searched for when the student picked topic: in Spansk a tense by its Spanish name."""
    return BOOK_WORDS.get(topic, topic) if subject == SUBJECT else topic


TENSE_RULE = '''SPANSKE TIDER MED DANSKE NAVNE (fast regel i faget Spansk; i alle andre fag gælder den ikke):
Når du skriver på dansk om spansk grammatik, kalder du tiderne og verbalformerne ved de danske navne og aldrig ved de
spanske eller de latinske (præsens, perfektum, præteritum, imperfektum, pluskvamperfektum, futurum, konditionalis). Det
gælder alt, eleven ser: forklaringer, hints, rettelser, opgaveinstrukser, overskrifter, tabeller,
svarmuligheder og betegnelser. Skriv fx "førnutid", ikke "pretérito perfecto" eller "perfecto"; "afsluttet datid" og
"uafsluttet datid", ikke "indefinido" og "imperfecto"; "konjunktiv", ikke "subjuntivo". Navnene (dansk = spansk):
''' + '\n'.join('- %s = %s' % pair for pair in TENSES) + '''
De spanske navne er kun til, at du forstår, hvad der menes: skriver eleven, en bog eller et eksamenssæt et spansk navn,
ved du ud fra listen, hvilken tid det er, og du svarer med det danske. Gengiver du en opgave eller en kilde ordret,
ændrer du ikke dens ordlyd; står der et spansk navn på en tid, skriver du det danske i parentes efter, fx "pretérito
indefinido (afsluttet datid)". Reglen gælder kun dansk tekst: sætninger, eksempler og øvelser på spansk skrives som
altid.'''
