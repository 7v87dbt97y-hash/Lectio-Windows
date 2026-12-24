"""A task the student presents is prepared, not made: the book's terms, what the sources show, and ideas.

"PBL-opgave 27.1: Produktion i bilbranchen" was answered with a finished PowerPoint. Elev (22.12.2026): for a
presentation the app should not make the PowerPoint, but find enough information and context to give the terms,
facts and ideas the group needs to make it themselves, working strictly within the book; and the same for every
subject where the class presents. So a presentation task (a PBL task, a task presented to the class, a task whose
product is a PowerPoint for a talk) gets a preparation in Word:
  the task in short, the book's terms (with the section they stand in), what the read sources show (videos with
  times and pictures cut out of them, media/video_stills), ideas for angles, work questions and the build-up, and
  what the group still has to find. The file has a layout of its own (answers/preparation_document).
Theory comes only from the book's read sections; facts only from the task's own sources (its text, its videos,
the student's material). Nothing is looked up on the web.

The student's explicit choice of PowerPoint for a task presented to the class (presentation_format=powerpoint,
the format buttons) still makes the deck: the preparation is the default, not a lock.
"""
import re

from lectio_core.tasks.class_presentations import _PRESENTING, _WRITTEN, is_class_presentation
from lectio_core.tasks.problem_based_tasks import is_problem_based

# The book sections a preparation may ask for at once (read_sections): the task's own chapter with its subsections
# and the chapters it draws on. An ordinary answer asks for four (task_book_lookup.MAX_ASKED).
PREP_SECTIONS = 10

# A deck that is for a talk, not a hand-in: "PowerPoint til en fremlæggelse", "præsenter … i en PowerPoint".
_TALK = re.compile(r'(?i)\b(?:fremlæg\w*|præsent\w*|oplæg\w*|presentation\w*|present\w*|talk|exposici\w*|expon\w*)\b')
_DECK = re.compile(r'(?i)\b(?:power\s*point|pptx?|slides?|diasshow)\b')
# PowerPoint as something the student looks back on or practises, not something to make: "At anvende PowerPoint som et
# præsentationsværktøj" among a sheet's aims, "Hvordan forløb præsentationen af dit PowerPoint?" in a reflection.
_DECK_AS_AIM = re.compile(r'(?i)\bat\s+(?:kunne\s+)?(?:anvende|bruge|benytte|beherske)\b[^.!?\n]{0,40}\b(?:power\s*point|pptx?|slides?)\b|\bpræsentationsværktøj')
# Work of its own in a task that is only gone through or shown in class afterwards ("Sæt jer ind i teorien" is none).
_OWN_WORK = re.compile(r'(?i)\?|\b(?:læs|bestem|besvar|svar|beregn|udregn|løs|oversæt|udfyld|indsæt|marker|markér|understreg|bøj|sæt(?!\s+(?:jer|dig|sammen)\b)|ret|read|answer|calculate|translate|fill\s+in|underline|'
                       r'lee|contesta|responde|traduce|completa|rellena)\b')

# Telling the class something, and what only leads up to it: reading, and a question to look into.
_TELLING = re.compile(r'(?i)\b(?:forklar\w*|fortæl\w*|explain|tell)\b')
_ONLY_LEADS_UP = re.compile(r'(?i)\?|\b(?:læs|read|lee)\b')


def _sentences(text):
    return re.findall(r'[^.!?\n]+[.!?]*', text)


def _asks_for_a_deck(text):
    return any(_DECK.search(sentence) and not sentence.rstrip().endswith('?') and not _DECK_AS_AIM.search(sentence) for sentence in _sentences(text))


def _only_gone_through(text):
    """An exercise whose answers are gone through or shown in class ("Læs sætningerne … Gennemgå på klassen!"): it asks
    for its own answers, and nothing in it is a presentation. "Forklar modellen for klassen" is one, also when there is
    something to read or a question to look into first."""
    if _PRESENTING.search(' '.join(text.split())):
        return False
    told = any(_TELLING.search(sentence) and is_class_presentation(sentence) for sentence in _sentences(text))
    return any(_OWN_WORK.search(_ONLY_LEADS_UP.sub(' ', sentence) if told else sentence) and not is_class_presentation(sentence) for sentence in _sentences(text))


def is_presentation_prep(task):
    """True for a task the student presents, unless the student chose the PowerPoint itself."""
    if not isinstance(task, dict) or task.get('source_kind') not in ('opgave', 'case') or task.get('error'):
        return False
    if task.get('presentation_format') == 'powerpoint':
        return False
    text = str(task.get('text') or '')
    if task.get('class_presentation') or is_class_presentation(text):
        # "Besvar spørgsmålene skriftligt, og fremlæg …", "aflever …": the written answer is still made (22.12.2026,
        # replayed over the saved tasks: a case or a worksheet with a line about presenting is no presentation).
        return not _WRITTEN.search(text) and not _only_gone_through(text)
    # "Saml dine resultater i en PowerPoint, som kan danne grundlag for en præsentation" (PBL 27.1); a deck only
    # to hand in ("Lav en PowerPoint om … og aflever den") is still made.
    return bool(_TALK.search(text) and (_asks_for_a_deck(text) or is_problem_based(task)))


def mark_presentation_prep(sources):
    """The sources with presentation_prep=True on each task that is prepared instead of made. Always decided anew:
    a saved task keeps its old mark, and the student may have chosen PowerPoint since."""
    marked = []
    for source in sources:
        if isinstance(source, dict) and 'presentation_prep' in source:
            source = {k: v for k, v in source.items() if k != 'presentation_prep'}
        marked.append(dict(source, presentation_prep=True) if is_presentation_prep(source) else source)
    return marked


def has_presentation_prep(sources):
    return any(isinstance(source, dict) and source.get('presentation_prep') for source in sources or ())


PREP_RULE = '''FORBEREDELSE TIL EN FREMLÆGGELSE (gælder opgaver med presentation_prep=true, og den går forud for
reglerne om PBL, FREMLÆGGELSE FOR KLASSEN og POWERPOINT SOM FAKTISK FIL for de opgaver):
Eleven skal selv lave og holde fremlæggelsen. Du laver IKKE PowerPointen, slides, manuskript eller talepapir, og du
besvarer ikke opgaven færdig. Du laver elevens forberedelse: den viden, de fagbegreber og de idéer, eleven skal bruge
for selv at lave fremlæggelsen. presentations er [] for disse opgaver.

ARBEJD STRENGT INDEN FOR BOGEN:
- Al teori, alle fagbegreber, modeller og definitioner kommer fra bogens læste afsnit i sources. Brug bogens egne
  betegnelser og bogens forklaring, og skriv afsnittets nummer og titel ved hvert begreb (fx »24.6 Logistiske
  filosofier«). Et begreb, du ikke har læst i bogen, er ikke med, heller ikke når du kender det.
- Bed i read_sections om de afsnit, forberedelsen bygger på (højst ti): underafsnittene i opgavens eget kapitel
  (fx 27.3.1), som rummer de enkelte begreber, og afsnit fra andre kapitler, opgaven trækker på (fx logistik,
  strategi, økonomiske nøgletal, analysemodeller). Et afsnit, der står i book_library, er aldrig noget, eleven selv
  skal finde: bed om det.
- Oplysninger om virksomheder, personer, værker og begivenheder kommer kun fra opgavens egen tekst, de læste
  videoer og elevens materiale i sources. Brug ikke din egen viden om dem, og søg ikke på nettet.
- En læst video er en kilde: skriv tidsmærket ved hver iagttagelse (fx 6:40), så eleven kan finde stedet.

BILLEDER FRA VIDEOERNE:
Under »Videoer med billeder« nederst står de videoer, appen har som film. Appen klipper selv billederne ud af dem, så
bed aldrig eleven om at tage skærmbilleder af dem. Du beder om et billede med denne blok, på sin egen linje efter
tabellen i det emne, billedet hører til:
```lectio-billede
{"kilde": "K3", "tid": "6:24", "tekst": "Bilerne står i en åben hal"}
```
- »kilde« er videoens id, »tid« er ét tidspunkt (ikke et spænd), hvor det, du beskriver, kan ses ifølge videoens
  beskrivelse eller de vedhæftede billeder. »tekst« er højst ti ord om det, der ses, uden tolkning.
- Vælg fire til otte billeder i alt: dem, der bedst viser forskelle, begreber eller argumenter, eleven kan bruge på et
  slide. Spred dem over emnerne, og vælg ikke to, der viser det samme, eller titelskærme, logoer og sorte billeder.
- Står en video ikke på listen, har appen ingen billeder fra den: lav ingen blok, og skriv under »Det skal I selv
  finde«, hvilke tidspunkter der er værd at tage et billede af.

FORBEREDELSEN har altid disse afsnit som markdown-overskrifter i denne rækkefølge, under opgavens egen overskrift.
Emnerne inde i et afsnit er overskrifter med ### (aldrig en fed linje). Det, der hører sammen, står i én tabel, og en
celle er kort: højst ca. 35 ord, ingen lister i cellen. Skriv hver oplysning ét sted, og gentag den ikke i et andet afsnit.
## Opgaven kort
To til fire sætninger: problemet med opgavens egne ord, hvad fremlæggelsen skal svare på, og hvad gruppen selv
vælger (fx afgrænsning eller arbejdsspørgsmål). Ingen svar på problemet.
## Fagbegreber fra bogen
Seks til tolv begreber, der skal i spil, samlet i to til fire emner i den rækkefølge, de bruges (fx »### Strategi«,
»### Produktionsform og layout«, »### Styring og spild«). Hvert emne er en tabel med netop disse kolonner:
| Begreb | Bogens forklaring | Brug det på |
Begrebet står som **Begrebet** (afsnittets nummer, fx 27.3.1), forklaringen er én til to sætninger med bogens ord, og
»Brug det på« er én sætning om, hvor i opgavens sag begrebet kan bruges. Har bogen en model, en tabel eller en figur,
der kan vises på et slide, så nævn den ved navn og nummer i forklaringen. Bogens figurer, du kan indsætte, sættes efter
tabellen i det emne, hvor begrebet står: højst to pr. emne og kun dem, der forklarer noget, tabellen ikke gør.
## Det viser kilderne
De konkrete iagttagelser og fakta fra opgavens tekst og de læste videoer. Et emne for hver virksomhed, person, sted
eller side af sagen, højst seks i alt. Videoens navn skrives kun i emnets overskrift, fx »### Toyota: Crown-linjen
(Toyota production in Japan)«. Hvert emne er en tabel med netop disse kolonner:
| Sted | Det viser kilden |
»Sted« er kun tidsmærket (fx 6:24 eller 4:35-5:45) eller »Opgaven«; rækkerne står i tidsorden, højst seks i hvert emne,
og det vigtigste vælges. Kun det, der står eller ses i kilderne; ingen tolkning her. Billederne sættes efter tabellen.
Skal opgaven sammenligne to eller flere, så slut med »### Side om side«: en tabel med emnet i første kolonne og
en kolonne til hver af dem, fire til syv rækker, kun med fakta fra kilderne. Mangler den ene, står der »Ikke i kilderne«.
## Idéer til fremlæggelsen
### Mulige vinkler
To til tre punkter: **Vinklen:** det, der taler for den.
### Mulige arbejdsspørgsmål
Fire til seks spørgsmål i en tabel: | Niveau | Spørgsmål | Begreber |, hvor niveauet er Redegørende, Analyserende eller
Diskuterende.
### En mulig opbygning
En tabel med højst ti rækker: | Slide | Det kan vise | Fra bogen | Fra kilderne |. Hvert slide kobler et begreb eller en
figur fra bogen til en iagttagelse eller et billede fra kilderne. Kun idéer i stikord, ingen færdige slidetekster.
### Til diskussion
Tre til fem punkter: **Emnet:** argumentet for og imod, bygget på et begreb og en iagttagelse, i højst to sætninger.
## Det skal I selv finde
Højst seks punkter: **Hvad der mangler:** hvor det kan findes (et bogafsnit, et sted i en video, et materiale fra
læreren). Står en video eller udsendelse i opgaven uden at være læst, så skriv her, hvad gruppen selv skal se efter i den.

Beder opgaven også om noget, der ikke er selve fremlæggelsen (fx et skriftligt svar, en analyse, stikord eller en
beregning), så lav den del som ellers under »## Skriftlige dele« efter forberedelsen: den mistes ikke.

Skriv kort og overskueligt: tabeller, punkter og korte sætninger, ikke lange afsnit. Skrivestilens længdegrænser gælder ikke
forberedelsen. Er faget et sprogfag, skrives forberedelsen på dansk, men fagord og brugbare vendinger står også på
fagets sprog. Det, der ikke kan læses, skrives én gang i missing som ellers.'''


def prep_instructions(sources, videos=()):
    """The writer's rule for the lesson's presentation tasks; '' when there are none.
    videos: the videos the app can cut pictures out of (media/video_stills.still_videos)."""
    tasks = [task for task in sources or () if isinstance(task, dict) and task.get('presentation_prep')]
    if not tasks:
        return ''
    names = ', '.join(str(task.get('id') or task.get('title') or 'opgaven') for task in tasks)
    from lectio_core.media.video_viewing import clock
    films = '; '.join(f"{video['id']} »{video['title']}« (0:00-{clock(video['duration'])})" for video in videos)
    return '\n\n' + PREP_RULE + '\nOpgaver med presentation_prep=true: ' + names + '.\nVideoer med billeder: ' + (films or 'ingen') + '.'
