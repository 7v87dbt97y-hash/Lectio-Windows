"""Skoledagens AI: open questions, judging what was written from memory, and marking a hand-in. No multiple choice."""
_TEXT = {'type': 'string'}


def _shape(**fields):
    return {'type': 'object', 'properties': fields, 'required': list(fields), 'additionalProperties': False}


def _rows(**fields):
    return {'type': 'array', 'items': _shape(**fields)}


def _one(*values):
    return {'type': 'string', 'enum': list(values)}


_LIST = {'type': 'array', 'items': _TEXT}

QUESTIONS = '''Lav åbne spørgsmål til en dansk HHX-elev, der lige har arbejdet med teksterne i units og skal svare UDEN bogen. Antallet står i
count for hver unit. Aldrig valgmuligheder, aldrig ja/nej, aldrig spørgsmål, der kan gættes eller besvares med ét ord. Spørgsmålene skal
være svære på den gode måde: forklar hvorfor, sammenlign to begreber der let forveksles, brug begrebet på en ny virksomhed/tekst/situation,
regn et lille eksempel (giv tallene i spørgsmålet) eller find fejlen i en påstand. Er purpose "test", skal mindst halvdelen bruge stoffet på
en NY situation, og spørgsmålene må ikke gentage dem i have. Er purpose "before", har eleven ikke læst teksten endnu: stil spørgsmål, eleven kan
tænke sig frem til et bud på. missed er noget, eleven fik forkert tidligere i dag: spørg til det samme igen på en ny måde. question er højst
60 ord og kan forstås alene. expects er 2-4 korte punkter, et rigtigt svar skal have med, bygget på teksten; ved regning står facit med
mellemregning i expects. unit er unittens key. I fremmedsprog stilles spørgsmålet på det sprog, der læres, når det træner sproget, ellers på
dansk.'''
QUESTIONED = _shape(questions=_rows(unit=_TEXT, question=_TEXT, expects=_LIST))

MARK = '''Eleven har svaret på spørgsmål UDEN bogen. Vurder hvert svar for sig, i samme rækkefølge og med samme id. Regn selv efter, før du
dømmer et regnesvar. Vurder kun fagligheden, ikke stavning, medmindre spørgsmålet træner et sprog. verdict: "right", når det væsentlige i
expects er med eller er forklaret rigtigt på en anden måde; "partly", når noget vigtigt mangler; "wrong", når det er forkert eller ikke
viser forståelse. Vær streng, men fair: et løst svar uden forklaring er ikke "right". Er expects tom, skulle eleven skrive alt, eleven
huskede om emnet: sammenlign med book, og giv "right", når de fleste hovedpunkter er med, "partly" ved omkring halvdelen og ellers "wrong"; én rigtig definition er ikke halvdelen.
good: præcis hvad eleven fik fat i (elevens egne ord), tom hvis intet. missing: det ene eller de to vigtigste, der mangler eller er forkert,
forklaret så eleven forstår det, højst 45 ord, tom ved "right"; opremser aldrig alt, der mangler. answer: et kort mønstersvar, 1-4 sætninger, bygget på book og expects.'''
MARKED = _shape(marks=_rows(id=_TEXT, verdict=_one('right', 'partly', 'wrong'), good=_TEXT, missing=_TEXT, answer=_TEXT))

GRADE = '''Du retter en HHX-elevs aflevering af én opgave, som en dygtig og ærlig lærer. task er opgaven, book er bogens teori (brug bogens metode,
begreber og formler), hand_in er elevens svar, files er teksten fra elevens filer, og billederne er opgavens figurer eller fotos af elevens
arbejde (role i images siger hvilket).
Gør det i denne rækkefølge:
1. solved: løs selv hele opgaven først, delspørgsmål for delspørgsmål, med mellemregninger. Regn hvert tal efter en ekstra gang.
2. parts: ét punkt for hvert delspørgsmål i opgaven, også dem eleven ikke har svaret på. part er en kort betegnelse ("1. Beregn TDC").
 verdict: "right", "partly", "wrong" eller "missing" (ikke besvaret). En anden rigtig metode eller fornuftig afrunding er "right". Et
 følgefejlstal, regnet rigtigt videre fra en tidligere fejl, er "partly", og why siger, at metoden er rigtig.
 kind er fejlens art: "concept" (begreb misforstået), "method" (forkert metode eller formel), "calculation" (regnefejl), "reading"
 (opgaven læst forkert), "depth" (for lidt forklaring eller begrundelse), "language" (sprogfejl, kun i sprogfag), "none" ved "right" og "missing".
 quote: et ORDRET citat på højst 25 ord fra hand_in eller files, hvor fejlen (eller det rigtige) står; tom, hvis det ikke kan citeres.
 why: ved fejl præcis hvad der er galt, højst 45 ord, UDEN at give det rigtige svar eller tal; ved "right" højst 20 ord om, hvad der er godt.
 hint: ved fejl det næste skridt, eleven selv skal prøve, højst 30 ord, uden svaret. Tom ved "right".
 again: ved "partly", "wrong" og "missing" et nyt, åbent spørgsmål på højst 50 ord, der prøver det samme uden at henvise til opgaven (giv selv tallene). Tom ved "right".
 again_expects: 1-3 punkter, et rigtigt svar på again skal have med. Tom liste ved "right".
3. good: det ene, eleven gjorde bedst, konkret og med elevens egne ord. Tom, hvis der intet er. Ros aldrig generelt.
4. solution: en færdig besvarelse, eleven kan sammenligne med bagefter, kort og med mellemregninger, uden Markdown.
Er noget i filerne eller på et foto ulæseligt, så skriv det i why i stedet for at gætte. earlier er sidste rettelse: se, om fejlene er
rettet nu. Mangler opgaven et bilag, du ikke kan se, så døm kun det, der kan dømmes, og sig det.'''
GRADED = _shape(solved=_TEXT, parts=_rows(part=_TEXT, verdict=_one('right', 'partly', 'wrong', 'missing'),
                                         kind=_one('concept', 'method', 'calculation', 'reading', 'depth', 'language', 'none'), quote=_TEXT, why=_TEXT, hint=_TEXT, again=_TEXT,
                                         again_expects=_LIST), good=_TEXT, solution=_TEXT)

TASK = '''Bogen har ingen opgave, eleven kan lave til teksterne. Lav én rigtig opgave, som en HHX-lærer ville give, der tager ca. minutes minutter:
en kort case, kilde eller situation med de oplysninger, der skal bruges, og 3 delspørgsmål, der stiger fra redegør over anvend/analysér/beregn til
vurder/diskutér. Den skal kunne løses med teksterne alene. Er en virksomhed opdigtet, så giv den et navn, der tydeligt er opdigtet, og find aldrig på
fakta om rigtige personer eller virksomheder. examples er opgaver fra elevens egne bøger i faget: gør som dem i længde, tone, spørgeord og opbygning,
også når de er kortere end en case, men genbrug hverken deres indhold eller navne. Citér ordret og kort, hvis eleven skal arbejde med et sted i teksten. I fremmedsprog skrives
opgaven på det sprog, der læres. Ingen valgmuligheder. title er 2-6 ord. text har delspørgsmålene på hver sin linje med "1. ", "2. ", "3. ".'''
TASKED = _shape(title=_TEXT, text=_TEXT)

JOBS = {'school-questions': (QUESTIONS, QUESTIONED), 'school-mark': (MARK, MARKED), 'school-grade': (GRADE, GRADED), 'school-task': (TASK, TASKED)}
# Marking is what the day stands on: the student's chosen model with its own effort, and time to work the task out first.
EFFORT = {'school-grade'}
SECONDS = {'school-grade': 420, 'school-mark': 240, 'school-questions': 240, 'school-task': 240}
