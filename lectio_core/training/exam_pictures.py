"""A picture question of an exam set, written and corrected as a photo in Billedbeskrivelser is (22.12.2026, asked for).

The page (assets/ui/training-pictures.js) puts the question into Billedbeskrivelser's own page and sends its id,
"ex:<set>:<task>", where a photo's id stands. Here that id becomes a picture as picture_library gives one: the set's own
picture files, the task as the student saw it, and a rule that the exam's task goes before the sheet for descriptions. The
feedback on the whole text also says whether it does what the task asks (solves): only then is the answer kept as right.
"""
import re

from lectio_core.training import sentence_feedback

PREFIX = 'ex:'
_ID = re.compile(r'ex:([A-Za-z0-9_-]{4,80}):([A-Za-z0-9_.-]{1,80})')

# What the photo can say against a sentence (24.12.2026, asked for: "Creo que la mujer camina lentamente porque ella parece
# anciana" was told that the woman stands still in the photo). Used by every feedback on a photo (FEEDBACK_PROMPT too).
GUESS = '''Et gæt eller en mening passer til fotoet, når det er rimeligt ud fra det, man ser. Et foto er ét øjeblik: det kan ikke vise, hvordan
nogen går, tænker, føler, plejer at gøre eller er som person, så det, eleven tror eller synes om det, er ikke forkert, fordi man
ikke kan se det. "Creo que el hombre trabaja mucho porque parece cansado" er en god sætning, også når manden sidder ned på fotoet. Sådan
en sætning får ingen tip om fotoet, og du beder ikke eleven vise tydeligere, at det er et gæt: ros i stedet meningen eller
begrundelsen. Læs sætningen, som eleven mener den, og lad tvivlen komme eleven til gode. Kun når eleven fortæller som en
kendsgerning noget, som fotoet tydeligt modsiger (et forkert antal, en forkert farve, en ting, der ikke er der), passer det ikke
til fotoet. Spansken rettes som ellers, også i et gæt.'''

# What a task written as the exam's asks of the feedback; the student's own photos have such tasks too (picture_tasks.py).
DEMANDS = '''picture.task er opgaven, som eleven så den, og den går forud for skemaet til
billedbeskrivelser: kræv det, opgaven beder om (fx en titel, et antal sætninger, adverbier, forholdsord, replikker i en dialog
eller begyndelser, der skal gøres færdige), og ikke andet. hay, placeringer og estar + -ando/-iendo er gode at bruge, men ikke
et krav. Det, eleven skriver, skal stadig passe til fotoet. Har en linje starteren "Título:", er linjen elevens titel på
billedet: den må gerne være nogle få ord uden udsagnsord, og et manglende punktum er ikke en fejl. De andre linjer er
sætningerne i svaret i den rækkefølge, de skal læses; i en dialog er hver linje én replik. Er kun én linje med, er det den, der
tjekkes, og det er ikke en mangel, at resten af svaret ikke er med.''' + '\n' + GUESS
RULE = 'Fotoet og opgaven kommer fra et eksamenssæt. ' + DEMANDS

SOLVES = '''Her er lines hele svaret på eksamensopgaven i picture.task. solves er true, når svaret med dine rettelser i corrected gør alt
det, opgaven beder om (titel, antal sætninger, de ordklasser, den nævner, og at det handler om billedet), og false, når eleven
selv skal skrive noget mere. Tæl efter i lines: der må ikke være færre sætninger, end opgaven beder om. Er der flere (6, hvor den
siger 3-5, eller to sætninger i samme linje), er svaret stadig løst: det gør aldrig solves false og er højst et tip. Er solves false, er der et tip, der siger præcis, hvad der mangler. Noget, der kun
ville gøre et færdigt svar bedre, gør ikke solves false. Returnér også solves.'''

TIP = dict(title='Opgaven er ikke løst helt endnu', explain='Læs opgaven igen, og se, hvad den beder om, som ikke står i dit svar endnu.')


def is_exam(ident):
    return isinstance(ident, str) and ident.startswith(PREFIX)


def split(ident):
    """(set, task) of a question's id."""
    found = _ID.fullmatch(ident) if isinstance(ident, str) else None
    if not found:
        raise ValueError('Opgaven findes ikke i sættet.')
    return found.group(1), found.group(2)


def picture(ident, group, task, images):
    """The question as a photo for the jobs on a picture description: title, place, task, files and the exam's own rule."""
    if not images:
        raise ValueError('Billedet til opgaven kunne ikke læses. Åbn sættet igen.')
    return dict(id=ident, title=str(task.get('label') or 'Opgave'), place='', task=str(task.get('text') or ''),
                images=[dict(image) for image in images], exam=True, focus=dict(name='Opgave fra et eksamenssæt', rule=RULE))


def clean(result, lines, clean_feedback):
    """A picture's feedback with solves. An answer that lacks something always says what."""
    if not isinstance(result, dict) or not isinstance(result.get('steps'), list):
        raise ValueError('Feedbacken kunne ikke laves. Prøv igen.')
    solves = result.get('solves') is True
    if not solves and not any(isinstance(step, dict) and step.get('kind') == 'tip' for step in result['steps']):
        result = dict(result, steps=result['steps'] + [dict(kind='tip', line=0, quote='', right='', accept=[], options=[], grammar=False, unclear=False, **TIP)])
    made = clean_feedback(result, lines)
    return dict(made, solves=solves and not any(step.get('unclear') for step in made['steps']))


schema = sentence_feedback.schema


def reply():
    """What the conversation about the task says of an answer the page has gone through with the student until it was right."""
    return 'Dit svar er gennemgået sætning for sætning på opgavens side, og det er rigtigt.'
