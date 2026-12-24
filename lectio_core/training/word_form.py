"""What a word pointed at in an exercise is (24.12.2026, asked for): its class, and the gender, number, person and tense it
really has, so the student learns them while reading. The model writes them as one short line ("udsagnsord, 1. person, ental,
nutid"), beside the word's meaning in training_translate.WORDS_PROMPT; here the line is read into its parts, and what that
kind of word cannot have is left out: a noun has no tense, a preposition has nothing but its class.
"""
import re
import unicodedata

NOUN, VERB, ADJECTIVE, ARTICLE, PRONOUN, NUMERAL = 'navneord', 'udsagnsord', 'tillægsord', 'kendeord', 'stedord', 'talord'
OWNING, POINTING = 'ejestedord', 'påpegende stedord'
CLASSES = (NOUN, VERB, ADJECTIVE, ARTICLE, PRONOUN, OWNING, POINTING, NUMERAL, 'biord', 'forholdsord', 'bindeord', 'udråbsord', 'egennavn', 'forholdsord med kendeord')
GENDERS = ('hankøn', 'hunkøn', 'intetkøn', 'fælleskøn')
NUMBERS = ('ental', 'flertal')
PERSONS = ('1. person', '2. person', '3. person', '1. eller 3. person')
# What each kind of word can have; the kinds not here have their class alone.
CAN = {NOUN: ('gender', 'number'), ADJECTIVE: ('gender', 'number'), ARTICLE: ('gender', 'number'), NUMERAL: ('gender', 'number'),
       POINTING: ('gender', 'number'), OWNING: ('person', 'gender', 'number'), PRONOUN: ('person', 'gender', 'number'), VERB: ('person', 'gender', 'number', 'tense')}
# The Danish names of what a verb can stand in, in Spansk and the other languages; any other word is no tense.
_TENSE = re.compile(r'^(?:(?:før)?nutid|(?:afsluttet |uafsluttet |før)?datid|(?:før)?fremtid|fortids (?:før)?fremtid|nær fremtid'
                    r'|(?:konjunktiv|indikativ)(?: i (?:før)?(?:nutid|datid))?|imperativ|infinitiv|gerundium|ing-form|participium|(?:kort |lang )?tillægsform|(?:nutids|datids|førnutids) tillægsform)$')
_SAME = {'bydeform': 'imperativ', 'navneform': 'infinitiv', 'navnemåde': 'infinitiv', 'verbum': VERB, 'substantiv': NOUN, 'adjektiv': ADJECTIVE,
         'pronomen': PRONOUN, 'adverbium': 'biord', 'præposition': 'forholdsord', 'konjunktion': 'bindeord', 'artikel': ARTICLE, 'proprium': 'egennavn'}
_NO_PERSON = ('infinitiv', 'gerundium', 'ing-form', 'participium')

GUIDE = '''- form: hvad ordet er, og hvilken form det står i, som én linje med komma imellem og altid i denne rækkefølge: ordklasse,
  person, køn, tal, tid. Skriv kun det, ordet selv viser eller har lige her, og spring resten over uden at nævne det.
  Ordklassen er en af: ''' + ', '.join(CLASSES) + '''.
  Person ("1. person", "2. person", "3. person") kun ved et bøjet udsagnsord og ved stedord, der har en. Køn ("hankøn", "hunkøn",
  i tysk også "intetkøn") kun, når sproget har køn og ordet har eller viser et: et navneord har sit køn, "bonita" viser
  hunkøn, men "feliz", "grande", "su" og "me" viser intet, så der står det ikke. Tal ("ental", "flertal") kun, når ordet viser det.
  Tid kun ved udsagnsord: tidens danske navn, og ellers "infinitiv", "imperativ", "gerundium", "konjunktiv i nutid" eller
  "participium" (det sidste med køn og tal, når det er bøjet). Et udsagnsord som "llevaba", der er ens i to personer, får den person,
  sætningen viser, og "1. eller 3. person", når den ikke viser det. Biord, forholdsord, bindeord, udråbsord og egennavne har kun
  deres ordklasse; "del" og "al" er "forholdsord med kendeord" uden mere. "mi", "tu" og "su" er ejestedord med ejerens person,
  "este" og "aquella" påpegende stedord. Et hjælpeudsagnsord har sin egen form: "han" i "han llegado" står i nutid.
  Eksempler: "vendemos": udsagnsord, 1. person, flertal, nutid. "ciudades": navneord, hunkøn, flertal. "vivir": udsagnsord,
  infinitiv. "feliz": tillægsord, ental. "me": stedord, 1. person, ental. "siempre": biord.
  Afhænger formen af det, der skal stå i et hul, så skriv kun ordklassen.'''


def clean(value):
    """The line as dict(kind, person, gender, number, tense) with only the parts it has, or {} without a class."""
    parts = [' '.join(part.split()).strip(' .').lower() for part in unicodedata.normalize('NFC', value).split(',')] if isinstance(value, str) else []
    parts = [_SAME.get(part, part) for part in parts if part]
    kind = next((part for part in parts if part in CLASSES), '')
    if not kind:
        return {}
    found = {}
    for name, fits in (('person', PERSONS.__contains__), ('gender', GENDERS.__contains__), ('number', NUMBERS.__contains__), ('tense', _TENSE.match)):
        said = next((part for part in parts if fits(part)), '') if name in CAN.get(kind, ()) else ''
        if said:
            found[name] = said
    if found.get('tense') in _NO_PERSON:
        found.pop('person', None)
        if found['tense'] != 'participium':
            found.pop('number', None)
    # Only a participle has a gender among the verbs' forms.
    if kind == VERB and 'participium' not in found.get('tense', '') and 'tillægsform' not in found.get('tense', ''):
        found.pop('gender', None)
    return dict(kind=kind, **found)
