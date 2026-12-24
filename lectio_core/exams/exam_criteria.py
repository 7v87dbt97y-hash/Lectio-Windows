"""The ministry's rules for marking a subject: the goals a paper is marked against and the grade descriptions.

The texts are taken word for word from Børne- og Undervisningsministeriet's læreplan and vejledning for each subject
and level (assets/exam-criteria, one file each, with the sources in oversigt.json). Opgaveretter gives them to the AI
with every paper, so the grade is argued from the official criteria and not from a guess.

A subject can also have the ministry's guide to its written exam set (Lærerens hæfte: what each part of the set asks
for and how it is marked). It only says something about an exam set, so it follows the criteria only when an exam set
is corrected ("exam_guide" in oversigt.json), not with every homework paper.
"""
import json
import re
import unicodedata
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[2] / 'assets' / 'exam-criteria'
# How a grade is set, said to the AI with every grading. The 7-trinsskala measures how far the paper meets the goals:
# what the paper does well counts in full, only substantial shortcomings move the grade, and 12 is no flawless paper.
GRADING_STANCE = '''
SÅDAN SÆTTES KARAKTEREN
- Karakteren viser, i hvilken grad besvarelsen opfylder fagets mål. Den er ikke 12 minus antallet af fejl. Begynd med det,
  besvarelsen kan: find først alt det, der er rigtigt, selvstændigt og fagligt stærkt, og lad det tælle med fuld vægt.
- Vej derefter manglerne efter deres betydning. Uvæsentlige mangler trækker ikke ned: småfejl, slåfejl, sprogfejl der ikke
  forstyrrer forståelsen, en detalje der kunne uddybes, eller en anden opstilling end den, du selv ville vælge. Kun væsentlige
  mangler flytter karakteren: en opgave der ikke er besvaret, en faglig misforståelse, materiale der ikke er brugt, eller
  påstande uden begrundelse.
- 7-trinsskalaen: 12 er den fremragende præstation med ingen eller få uvæsentlige mangler. 10 er den fortrinlige med nogle
  mindre væsentlige mangler. 7 er den gode med en del mangler. 4 er den jævne med adskillige væsentlige mangler.
  02 er den tilstrækkelige, minimalt acceptable. 12 kræver ikke en fejlfri eller perfekt besvarelse, og heller ikke at den
  ligner en bestemt 12-tals-besvarelse.
- Kan du ikke pege på en væsentlig mangel, er karakteren 12. Giver du en karakter under 12, skal begrundelsen nævne de
  væsentlige mangler, der holder den nede, og hvor de står. Kan du ikke det, går du et trin op.
- Find ikke på mangler for at have noget at skrive. Forslag, der går ud over det, opgaven kræver, er ikke mangler og må ikke
  trække ned. Er besvarelsen til 12, så sig det, og lad listerne over mangler og forbedringer være tomme eller korte.
- Bedøm besvarelsen, som den ligger nu. En besvarelse, hvor tidligere mangler er rettet, bedømmes som enhver anden og får 12,
  når den opfylder målene. Vær lige så grundig med det gode som med manglerne.
- Bedømmelsen er absolut, som karakterbekendtgørelsen kræver: hver besvarelse måles mod målene, ikke mod andre besvarelser,
  og der må ikke tilstræbes en bestemt fordeling af karakterer. Brug hele skalaen. 4 og 7 er ikke sikre valg, når du er i
  tvivl: en besvarelse, der opfylder målene omfattende, skal have 10 eller 12, og en, der kun lige er acceptabel, 02.
- Ministeriet beder censor være elevens advokat: hav en positiv holdning, og se efter det, eleven faktisk mestrer. Er du i
  tvivl mellem to trin, og kan du ikke nævne en væsentlig mangel, der afgør det, vælger du det højeste.

KARAKTERTRAPPEN
- ladder står ved siden af grade og udfyldes, FØR du vælger grade. Prøv trinene oppefra i rækkefølgen 12, 10, 7, 4, 02 med
  bekendtgørelsens ord: 12 udtømmende opfyldelse af målene med ingen eller få uvæsentlige mangler, 10 omfattende opfyldelse
  med nogle mindre væsentlige mangler, 7 opfyldelse med en del mangler, 4 en mindre grad af opfyldelse med adskillige
  væsentlige mangler, 02 den minimalt acceptable grad af opfyldelse.
- Hvert trin er en række med grade, reached og why. reached er true, når besvarelsen opfylder trinets beskrivelse.
  Er reached false, nævner why præcis de mangler, der gør, at besvarelsen ikke når trinet, og hvor de står (opgavens nummer
  eller et kort citat). Er reached true, siger why, hvad i besvarelsen der bærer trinet, og hvorfor den ikke hører til på
  trinet under.
- Stop ved det første trin med reached true. Det trin er karakteren, og grade skal være netop det. Når besvarelsen ikke
  engang 02, er alle fem rækker false, og grade er 00 eller -3.
- Et trin må kun afvises med mangler, der faktisk findes i besvarelsen. "Kunne uddybes" eller "kunne være mere nuanceret"
  afviser ikke 12 eller 10, medmindre du peger på noget, opgaven kræver, som ikke er der. En mangel, du bruger til at afvise
  et trin, skal også stå i din gennemgang af besvarelsen.
'''
LADDER_GRADES = ('12', '10', '7', '4', '02')
LADDER_SCHEMA = {'type': 'array', 'items': {'type': 'object', 'properties': {
    'grade': {'type': 'string', 'enum': list(LADDER_GRADES)}, 'reached': {'type': 'boolean'}, 'why': {'type': 'string'}},
    'required': ['grade', 'reached', 'why'], 'additionalProperties': False}}


def settle(grade, ladder):
    """The grade the steps themselves arrive at, and the steps as they are shown: 12 downward to the first one reached.

    The AI argues each step before it names a grade, so the steps decide when the two disagree: a paper whose first
    reached step is 10 is a 10, whatever number was written afterwards."""
    rows, seen = [], set()
    for row in ladder if isinstance(ladder, list) else []:
        step = row.get('grade') if isinstance(row, dict) else None
        if step not in LADDER_GRADES or step in seen or not isinstance(row.get('reached'), bool):
            continue
        seen.add(step)
        rows.append(dict(grade=step, reached=row['reached'], why=str(row.get('why') or '').strip()[:1200]))
    rows.sort(key=lambda row: LADDER_GRADES.index(row['grade']))
    reached = next((index for index, row in enumerate(rows) if row['reached']), None)
    if reached is None:
        # Every step turned down is a grade under 02; with a grade on the steps the two contradict, and the grade stands alone.
        return grade, (rows if grade in ('00', '-3') and len(rows) == len(LADDER_GRADES) else [])
    # A step is only reached when every step above it was tried and turned down.
    if [row['grade'] for row in rows[:reached + 1]] != list(LADDER_GRADES[:reached + 1]):
        return grade, []
    return rows[reached]['grade'], rows[:reached + 1]

MISSING = 'Ministeriets bedømmelseskriterier for {subject} følger ikke med appen, så karakteren bygger kun på 7-trinsskalaen.'


def _key(text):
    key = ' '.join(unicodedata.normalize('NFC', str(text or '')).casefold().split())
    # The app calls the subject Erhvervsret; the ministry's criteria are filed as Erhvervsjura ("Erhvervsret B" is B).
    return re.sub(r'(?<!\w)erhvervsret(?!\w)', 'erhvervsjura', key)


def _index(folder):
    try:
        rows = json.loads((Path(folder) / 'oversigt.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def subjects(folder=FOLDER):
    """The subjects the app has the ministry's criteria for, as the exam archive names them ("Afsætning A")."""
    return [str(row.get('subject') or '') for row in _index(folder)]


def criteria(subject, folder=FOLDER):
    """The criteria for an exam subject: its name, the text and where it is from. None when the app has none."""
    for row in _index(folder):
        if _key(row.get('subject')) != _key(subject):
            continue
        try:
            text = (Path(folder) / Path(str(row.get('file') or '')).name).read_text(encoding='utf-8').strip()
        except OSError:
            return None
        sources = [dict(title=str(source.get('title') or ''), url=str(source.get('url') or ''))
                   for source in row.get('sources') or [] if isinstance(source, dict)]
        return dict(subject=str(row['subject']), text=text, sources=sources, exam_guide=_guide(row, folder)) if text else None
    return None


def _guide(row, folder):
    """The guide to the subject's written exam set: its text and where it is from. None when the subject has none."""
    guide = row.get('exam_guide')
    if not isinstance(guide, dict):
        return None
    try:
        text = (Path(folder) / Path(str(guide.get('file') or '')).name).read_text(encoding='utf-8').strip()
    except OSError:
        return None
    return dict(text=text, title=str(guide.get('title') or ''), url=str(guide.get('url') or '')) if text else None


def _base(text):
    """A subject without its level: "Virksomhedsøkonomi A" and the lessons' "Virksomhedsøkonomi" are the same subject."""
    return re.sub(r'\s+[abc]$', '', _key(text))


def find(subject, hint='', folder=FOLDER):
    """The criteria for a subject as the lessons name it ("Matematik"), where the level is not said.

    A level written in the paper or its file name ("Matematik A") decides; otherwise the level most hhx students have
    (marked "default" in oversigt.json). A subject given with its level is taken at its word.
    """
    exact = criteria(subject, folder)
    if exact:
        return exact
    rows = [row for row in _index(folder) if _key(row.get('base')) == _base(subject) and _base(subject)]
    if not rows:
        return None
    said = _key(hint)
    chosen = next((row for row in rows if re.search(r'(?<!\w)' + re.escape(_key(row.get('subject'))) + r'(?!\w)', said)), None) \
        or next((row for row in rows if row.get('default')), rows[0])
    return criteria(chosen.get('subject'), folder)
