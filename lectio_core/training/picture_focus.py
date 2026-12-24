"""Billedbeskrivelser: what the student practises on a photo (21.12.2026, asked for: "vælge forskellige emner ... så det
ikke bliver så ensartet").

Every photo can be written about in more than one way: described as the sheets do it, what the people talk about, the
photo told in another tense, or described with other words than the usual ones. The student's text, words and feedback are
kept apart for each: a photo's id with the focus after it ("calle@samtale", "calle@tid.ind"). The id alone is the
photo's own task: "billede", or the focus an AI task was made for (its focus field).

The one place the focuses are defined: the page draws them from the listing (picture_library.listing, foci), and the AI
that gives feedback, words and help, or makes a new task, is told what they mean (rule, scene and glossary)."""
import re

from lectio_core.training import picture_tasks
from lectio_core.training.spanish_tenses import TENSES

HOME = 'billede'
_IDENT = re.compile(r'([a-z0-9][a-z0-9-]{1,60})(?:@([a-z]{2,20})(?:\.([a-z]{2,10}))?)?')
_SPANISH = dict(TENSES)


def _pairs(*rows):
    return [dict(es=es, da=da) for es, da in rows]


# The tenses to write in, with words that open a sentence in each. The ids are the Tider page's (training-tenses.js).
TENSE_CHOICES = (
    dict(id='ind', name='Afsluttet datid', does='Fortæl, hvad personerne gjorde. Det skete og er slut.',
         starts=_pairs(('Ayer', 'I går'), ('La semana pasada', 'Sidste uge'), ('Primero', 'Først'), ('Después', 'Bagefter'), ('Al final', 'Til sidst'))),
    dict(id='imp', name='Uafsluttet datid', does='Fortæl, hvordan det var, og hvad der var i gang.',
         starts=_pairs(('Antes', 'Før i tiden'), ('Todos los días', 'Hver dag'), ('Siempre', 'Altid'), ('Mientras', 'Imens'), ('En aquella época', 'Dengang'))),
    dict(id='perf', name='Førnutid', does='Fortæl, hvad personerne har gjort i dag.',
         starts=_pairs(('Hoy', 'I dag'), ('Esta mañana', 'I morges'), ('Esta semana', 'Denne uge'), ('Ya', 'Allerede'), ('Todavía no', 'Endnu ikke'))),
    dict(id='near', name='Ir a + infinitiv', does='Fortæl, hvad personerne skal til at gøre.',
         starts=_pairs(('Ahora', 'Nu'), ('Después', 'Bagefter'), ('Esta noche', 'I aften'), ('Mañana', 'I morgen'), ('El fin de semana', 'I weekenden'))),
    dict(id='fut', name='Fremtid', does='Fortæl, hvad der vil ske med personerne.',
         starts=_pairs(('La semana que viene', 'Næste uge'), ('El año que viene', 'Næste år'), ('Algún día', 'En dag'), ('En el futuro', 'I fremtiden'), ('Más tarde', 'Senere'))),
)

FOCI = (
    dict(id=HOME, name='Beskriv billedet'),
    dict(id='samtale', name='Hvad snakker de om?', instruction='Find selv på, hvad personerne snakker om. Det behøver ikke kunne ses på billedet.',
         ending='Hvad siger de til hinanden?', words_label='Brug ordene i bøjet form:',
         words=_pairs(('hablar de', 'tale om'), ('decir que', 'sige, at'), ('preguntar', 'spørge'), ('contestar', 'svare'), ('contar', 'fortælle'), ('opinar', 'mene')),
         starts=_pairs(('Están hablando de', 'De snakker om'), ('Creo que hablan de', 'Jeg tror, de snakker om'), ('Dice que', 'Han/hun siger, at'),
                       ('Le pregunta si', 'Han/hun spørger, om'), ('Contesta que', 'Han/hun svarer, at'), ('A lo mejor', 'Måske'))),
    dict(id='tid', name='Skriv i en anden tid', tenses=TENSE_CHOICES, words_label='Brug ordene i bøjet form:'),
    dict(id='ord', name='Brug andre ord', instruction='Brug andre ord, end du plejer, og begynd ikke to sætninger ens.',
         ending='Sig det på en ny måde', words_label='Prøv ordene her:',
         starts=_pairs(('Se puede ver', 'Man kan se'), ('Parece que', 'Det ser ud til, at'), ('Además', 'Desuden'), ('Sin embargo', 'Dog'), ('Por eso', 'Derfor'), ('Lo que más destaca es', 'Det, man mest lægger mærke til, er'))),
    # The exam sets' own picture tasks, with demands chosen on top (22.12.2026).
    *picture_tasks.rows(),
)
_BY_ID = {focus['id']: focus for focus in FOCI}
_TENSE = {tense['id']: tense for tense in TENSE_CHOICES}


def valid(focus):
    """"samtale", "tid.ind": a focus the app has, a tense named where it needs one."""
    name, _, tense = str(focus or '').partition('.')
    return name in _BY_ID and (tense in _TENSE if name == 'tid' else not tense)


def split(ident):
    """A photo's id as the page sends it: (the photo's own id, the focus or '')."""
    found = _IDENT.fullmatch(ident) if isinstance(ident, str) else None
    if not found:
        raise ValueError('Billedbeskrivelsen findes ikke.')
    focus = '.'.join(part for part in found.groups()[1:] if part)
    if focus and not valid(focus):
        raise ValueError('Emnet findes ikke i Billedbeskrivelser.')
    return found[1], focus


def shown(focus):
    """What a focus puts on the page: {name, instruction, ending, words_label, words, starts}."""
    name, _, tense = focus.partition('.')
    row = dict(_BY_ID[name])
    row.pop('tenses', None)
    if tense:
        choice = _TENSE[tense]
        row.update(name=choice['name'], instruction=choice['does'], starts=choice['starts'],
                   ending='Skriv med ' + choice['name'][:1].lower() + choice['name'][1:])
    return dict(row, id=focus)


def listing():
    """The focuses for the page; a tense is a focus of its own under "tid"."""
    return [dict(id=focus['id'], name=focus['name'], tenses=[shown('tid.' + tense['id']) for tense in focus['tenses']])
            if focus.get('tenses') else shown(focus['id']) for focus in FOCI]


def task_for(task, focus):
    """The photo's task in another focus than its own: no starters (they describe the photo in nutid), the focus's
    words, and in a tense the photo's own words too, which are the ones to tell about."""
    row = shown(focus)
    if focus == HOME:
        return dict(task, instruction='Beskriv billedet!', ending='Find selv på flere sætninger!', words_label=task.get('words_label') or 'Brug følgende ord!')
    keep = focus.startswith('tid.')
    return dict(instruction=row['instruction'], ending=row['ending'], words_label=row['words_label'], starters=[],
                verbs=list(task.get('verbs') or []) if keep else [], glossary=list(task.get('glossary') or []) if keep else list(row.get('words') or []))


TENSE_NAMES = {tense['id']: tense['name'] for tense in TENSE_CHOICES}


def composed(focus, wants, title):
    """A task with its demands (picture_tasks.py): {task, rule}, or None when the focus has none and nothing is demanded."""
    if not picture_tasks.is_form(focus) and focus != 'samtale':
        return None
    chosen = picture_tasks.clean(focus, wants)
    own = '' if picture_tasks.is_form(focus) else rule(focus)
    if own and not picture_tasks.any_wanted(chosen):
        return None
    task = picture_tasks.task_line(focus, chosen, TENSE_NAMES)
    if chosen['options']:
        task += '\n' + '\n'.join(f'{letter}) {option}' for letter, option in zip('abc', chosen['options']))
    return dict(task=task, rule=picture_tasks.rule(focus, chosen, title, rule('tid.' + chosen['tense']) if chosen['tense'] else '', rule('ord') if chosen['fresh'] else '', own))


def _tense_names(tense):
    name = _TENSE[tense]['name']
    name = name[:1].lower() + name[1:]
    return name, _SPANISH.get(name, '')


def rule(focus):
    """What the focus asks for, to the AI that reads the student's text. Empty at the ordinary description."""
    name, _, tense = str(focus or '').partition('.')
    if name == 'samtale':
        return ('Eleven finder på, hvad personerne på fotoet snakker om, siger, spørger om eller tænker. Det kan ikke ses på fotoet, så '
                'hverken en rettelse eller et tip må handle om, at samtalens indhold ikke passer til fotoet eller ikke kan ses der. '
                'Indirekte tale (dice que, pregunta si, contesta que) og direkte tale er begge i orden, og andre tider end nutid er '
                'i orden, når samtalen handler om noget før eller senere. Et tip kan foreslå, hvad de ellers kan sige, eller hvorfor de siger det.')
    if name == 'tid':
        danish, spanish = _tense_names(tense)
        return (f'Eleven skriver om fotoet i {danish}' + (f' (på spansk: {spanish})' if spanish else '') + ' og finder selv på, hvad der skete, sker eller kommer til at ske. '
                'Det kan ikke ses på fotoet, så hverken en rettelse eller et tip må handle om, at handlingen ikke passer til fotoet. '
                f'Et udsagnsord, der står rigtigt i {danish}, må aldrig rettes til nutid eller til estar + -ando/-iendo. En forkert bøjning '
                f'rettes til den rigtige form i {danish}. Står sætningens hovedudsagnsord i en anden tid, selv om det kunne stå i {danish}, er det en '
                f'fix: ret kun udsagnsordets tid, behold elevens udsagnsord, og skriv i explain, at opgaven er at bruge {danish}. Udsagnsord i '
                'ledsætninger og baggrund må gerne stå i en anden tid, når det er rigtig spansk.')
    if name == 'ord':
        return ('Eleven øver sig i at bruge andre ord end de sædvanlige og at begynde sætningerne forskelligt. Gentagelser og enkle ord er ikke fejl og '
                'rettes aldrig. Bruger eleven det samme ord flere gange (fx hay, está, gente), eller begynder flere sætninger ens, så lad ét tip handle om det: '
                'quote er ordet, og options bytter netop det ud med andre ord på elevens niveau. Ros et præcist eller nyt ord eller en varieret begyndelse, når der er en.')
    return ''


# For a new task: what the photo should show, and which words the task gives.
_SCENES = dict(samtale='Fotoet skal vise mindst to personer, der tydeligt snakker sammen (ved et bord, på et marked, på gaden, i skolen, på arbejde), så eleven kan finde på, hvad de siger.',
               tid='Fotoet skal vise personer midt i en handling, der har et før og et efter (en rejse, en fest, en kamp, madlavning, et arbejde), så eleven kan fortælle om det i en anden tid.',
               ord='Fotoet skal have mange forskellige ting, personer, farver og stemninger, så eleven kan bruge et bredt ordforråd.')
_WORDS = dict(samtale='glossary er 8-10 ord til det, personerne på netop dette foto kan snakke om: navneord til emnerne, udsagnsord i navnemåde til at sige noget med (fx quejarse, recomendar, preguntar) og et par følelser.',
              tid='glossary er 8-10 ord til at fortælle med: mindst 6 udsagnsord i navnemåde til det, personerne på fotoet gør, har gjort eller kommer til at gøre, og resten ting og steder på fotoet.',
              ord='glossary er 8-10 mere præcise eller mindre almindelige ord, end en elev plejer at vælge, til det, der er på fotoet: udsagnsord i navnemåde, tillægsord og navneord blandet (fx charlar i stedet for hablar, abarrotado i stedet for lleno).')


def scene(focus, wants=None):
    """What a new photo should show. A tense chosen on top of an exam task wants a photo with a before and an after."""
    name = str(focus or '').partition('.')[0]
    own = _SCENES.get(name) or picture_tasks.scene(name)
    chosen = picture_tasks.clean(name, wants) if own else {}
    return ' '.join(part for part in (own, _SCENES['tid'] if chosen.get('tense') else '') if part)


def words_wanted(focus, wants=None):
    name = str(focus or '').partition('.')[0]
    return _WORDS.get(name) or picture_tasks.words_wanted(name, picture_tasks.clean(name, wants))
