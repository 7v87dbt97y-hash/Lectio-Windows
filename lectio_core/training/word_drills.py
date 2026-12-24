"""Indsæt ord i rigtig form in Spansk (22.12.2026, asked for): a row of the exam's own kind of task.

At the exam (delprøve 1) the student gets a short text with gaps and a bank of words in their base form: find the word
that fits, bend it, and put it in; every word is used once. The row trains exactly that, and not with verbs only: the
student picks the kinds of word, the tenses the verbs stand in, and how hard (assets/ui/training-words.js).

It is a grammar row (mode "grammar", exercise "fill") with drill.bend set. The guide below stands in place of the
grammar guide, so the tutor's turns and the exercises made in the background follow the same rules. A bank of base
forms is known by its key: a right answer that is no word of the bank (base_forms). The facit check and the judge of
typed words are told so, or they would answer with the bank's words as they stand.
"""
from lectio_core.training.training_quick import base_forms, blank_count  # base_forms is used by the check and the judge
from lectio_core.training.writing_drills import clean_tenses

SUBJECT = 'Spansk'
# What a row is called in the list of conversations, where only the first words are seen.
SHORT = 'Rigtig form'

# The kinds of word, by the page's names (a test keeps them equal): what stands in the bank, and how it is bent.
VERBS = 'Verber'
KINDS = {
    VERBS: 'infinitiv i banken (refleksive med -se: "llamarse"); i hullet bøjet i person, tal og tid, refleksive med stedordet foran ("se llama")',
    'Navneord': 'ental uden kendeord i banken ("ciudad"); i hullet ental eller flertal ("ciudades"), så kendeord, talord eller verbum viser, hvad der skal stå',
    'Tillægsord': 'hankøn ental i banken ("bonito", "feliz"); i hullet bøjet i køn og tal efter navneordet ("bonitas"), af og til kortformen ("buen", "gran")',
    'Kendeord': '"el" og "un" i banken; i hullet el, la, los, las, un, una, unos eller unas efter navneordet. Er de eneste ordtype, må de to stå flere gange i banken, én gang for hvert hul',
    'Ejestedord': 'mi, tu, su, nuestro, vuestro i banken; i hullet bøjet efter det, der ejes ("mis", "nuestra"). Teksten viser, hvem der ejer',
    'Påpegende stedord': 'este, ese, aquel i banken; i hullet bøjet efter navneordet ("estas", "aquella"). Et stedsord (aquí, ahí, allí) viser hvilket',
    'Personlige stedord': 'yo, tú, él, ella, nosotros, ellos i banken; i hullet den form, sætningen kræver ("me", "te", "lo", "la", "le", "nos", "mí", "conmigo")',
    'Mængdeord': 'mucho, poco, todo, otro, alguno, ninguno, tanto i banken; i hullet bøjet efter navneordet ("muchas", "ningún")',
    'Ordenstal': 'primero, segundo, tercero … i banken; i hullet bøjet efter navneordet ("primera", "tercer")',
    'Biord': 'tillægsordet i hankøn ental i banken ("rápido"); i hullet biordet ("rápidamente"), også de uregelmæssige ("bien", "mal")',
    'Forholdsord': 'a, en, de, con, por, para, desde, sin … i banken; de bøjes ikke, så her øves kun at finde det rigtige',
    'Bindeord': 'porque, pero, aunque, cuando, si, sin embargo … i banken; de bøjes ikke, så her øves kun at finde det rigtige',
}
UNBENT = ('Forholdsord', 'Bindeord')

GUIDE = '''Eleven øver én bestemt opgavetype fra den skriftlige eksamen i spansk (delprøve 1): find det ord i ordbanken, der
passer, bøj det, og sæt det ind i teksten. HVER øvelse er præcis den opgavetype og har altid exercise "fill". Brug aldrig
options, "match", "order" eller "write", og giv aldrig en almindelig øvelse med huller uden ordbank.

SÅDAN ER EN ØVELSE:
- left er en kort, sammenhængende tekst på spansk om ét konkret emne (en person, et sted, en virksomhed, en oplevelse), delt
  med én sætning pr. punkt, så punkterne læst i rækkefølge er teksten: samme person eller sted hele vejen, og hver sætning
  bygger på den før. Løse sætninger om hver sin ting er forkert, også i de øvelser, der laves på forhånd. ___ står på hvert hul, og der må gerne være to huller i
  en sætning. Skriv aldrig ordets grundform i parentes ved hullet: at finde ordet er halvdelen af opgaven.
- right er ordbanken: ordene i GRUNDFORM i blandet rækkefølge, aldrig i den bøjede form, og aldrig i tekstens rækkefølge. Hvert
  ord står der én gang og bruges kun én gang, så to huller aldrig skal have det samme ord. Der er mindst ét ord til hvert hul.
- solution er ét punkt pr. hul i rækkefølge: ordet, præcis som det skal stå i hullet, bøjet. Ved et refleksivt verbum hører
  stedordet med ("me siento"), og ved en sammensat tid hjælpeverbet ("ha vivido"). Skriv kun |, når det SAMME ord fra banken
  har to rigtige former netop dér. Et hul må ikke kunne udfyldes med et andet af bankens ord.
- answer er kun opgavens instruks med eksamens ord, og den navngiver de ordtyper og tider, øvelsen har. Kun verber: "Find et passende
  verbum (udsagnsord), og bøj det i nutid. Verberne må kun bruges én gang." Er der flere ordtyper: "Find det ord, der passer,
  og bøj det, så det passer i sætningen. Hvert ord må kun bruges én gang. Verberne skal stå i nutid." Er der ord i overskud,
  så sig hvor mange. Skriv intet andet i answer, når der ikke er et svar at rette.
- hint siger, hvad eleven skal kigge efter (hvem gør det, navneordets køn og tal, signalordet for tiden), uden at nævne
  bankens ord eller den bøjede form.

PRÆCIS ÉN RIGTIG LØSNING. Skriv først teksten færdig, tag så ordene ud, og prøv hvert ord fra banken i hvert hul. Kan to ord
bytte plads, eller passer et ord i overskud også et sted, så skriv sætningen om med en tydeligere sammenhæng, eller vælg et
andet ord. Hvert hul skal have noget i sin egen sætning, der afgør både ordet og formen: et grundled, et navneord med
tydeligt køn og tal, et fast udtryk ("tener ... años", "llamarse" og et navn) eller et signalord for tiden. Vælg ord med
klart forskellig betydning.
HVER SÆTNING VISER SELV, HVEM DEN HANDLER OM. Står der et bøjet verbum i hullet, har netop den sætning et synligt grundled
(et navn, "mi hermana", "los clientes", "yo", "ella") eller et andet ord, der kun passer til én person, også når sætningen
før handlede om den samme. "Hoy ___ muy contenta" er forkert, for både "estoy" og "está" passer; "Hoy Carmen ___ muy contenta"
er rigtig. Læs til sidst hver sætning alene, som om de andre ikke var der, og prøv formerne for yo, tú, él og ellos i hullet:
passer mere end én, så sæt grundleddet ind. Er tiden ikke givet i instruksen, prøver du tiderne på samme måde.
De fleste huller skal have en form, der ser anderledes ud end grundformen.

context.drill.topics er de ordtyper, eleven har valgt. Hvad der står i banken, og hvad der sker i hullet:
''' + '\n'.join('- %s: %s.' % pair for pair in KINDS.items()) + '''
Brug kun de valgte ordtyper. Er der valgt flere, så bland dem i samme tekst og samme ordbank, som de er flest af i almindelige
tekster, skift fra øvelse til øvelse, og lad ingen af dem blive glemt. Er ordbanken blandet, så siger instruksen ikke, hvilken
ordtype der hører til hvilket hul.

context.drill.tenses er de tider, eleven har valgt til verberne. Så står hvert verbum i et hul i en af dem og aldrig i en anden
tid. Er der valgt flere, bruger teksten flere af dem, med signalord eller en sammenhæng, der afgør tiden i hvert hul, og
instruksen nævner tiderne. Er tenses ikke med, følger tiderne niveauet: 1 og 2 kun nutid, 3 nutid eller én af datiderne, 4 og 5
flere tider i samme tekst, også konjunktiv. Er verber ikke valgt, er tiden ligegyldig.

context.drill.level i denne opgavetype:
- 1 (meget let): 3 huller, korte sætninger, almindelige ord, regelmæssige former.
- 2 (let): 4 huller, også de almindeligste uregelmæssige (ser, estar, tener, ir).
- 3 (mellem): 5 huller, uregelmæssige og refleksive verber og længere sætninger.
- 4 (svær): 6-7 huller og ét ord i overskud i banken.
- 5 (meget svær): 7-8 huller i en tekst som til eksamen, sjældnere ord og to ord i overskud.
Vælger eleven et nyt niveau, gælder det straks.

EN LILLE ØVELSE efter en fejl (context.queue.repair, context.queue.ahead og followups) er samme opgavetype i lille: én ny sætning
i left med ét hul og to eller tre ord i grundform i right, hvor det rigtige skal bøjes efter samme regel som i delen.

NÅR DU RETTER, så sig først, om det er selve ordet eller kun formen, der er forkert: "Ordet er rigtigt, men formen passer ikke",
eller "Ordet passer ikke her". Forklar så med sætningens egne ord, hvad der afgør det (hvem gør det, hvilket navneord hører
det til, hvilket signalord). Siger hullets egen sætning ikke selv, hvem der gør det, er enhver person rigtig, som sætningen er
rigtig med, også når teksten før handler om en anden: ret den ikke som en fejl. Nævn hverken den rigtige form eller, når ordet er forkert, det rigtige ord. Har eleven brugt et ord
to gange, så sig det. Verdict og de andre regler er som ellers.

sources, context.curriculum og materialet bestemmer kun, hvad teksterne handler om, og hvilke ord de bruger. Lav ikke bogens
andre opgavetyper, og spørg ikke til indholdet.'''


def clean_kinds(topics):
    """The kinds of word chosen, by the page's names and in its order; none is all of them."""
    chosen = [kind for kind in KINDS if kind in topics]
    return chosen or list(KINDS)


def clean_row(drill, value):
    """drill (as training.clean_drill made it) as a row of this kind when value asks for one, else as it is: its kinds of
    word, always blanks to fill in, and tenses only where there are verbs to put in them."""
    if value.get('bend') is not True:
        return drill
    kinds = clean_kinds(drill['topics'])
    row = {key: item for key, item in drill.items() if key not in ('compare', 'mistakes', 'tenses')}
    tenses = clean_tenses(value.get('tenses')) if VERBS in kinds else []
    return dict(row, topics=kinds, kind='form', form='fill', bend=True, **({'tenses': tenses} if tenses else {}))


def is_row(session):
    """True for a conversation that is such a row."""
    return isinstance(session, dict) and isinstance(session.get('drill'), dict) and session['drill'].get('bend') is True


def title(drill):
    """What the row is called in the list."""
    kinds = drill['topics']
    return SHORT + ': ' + ('alle ordtyper' if len(kinds) == len(KINDS) else ', '.join(kinds[:3]).lower() + (' og %d mere' % (len(kinds) - 3) if len(kinds) > 3 else ''))


def fits(message):
    """Whether an exercise made in the background is of this kind: blanks, and a bank with a word for each of them."""
    exercise = message.get('exercise') if isinstance(message, dict) else None
    return isinstance(exercise, dict) and exercise.get('kind') == 'fill' and 0 < blank_count(exercise) <= len(exercise.get('right') or [])


def is_small(message):
    """Whether an extra exercise after an error is the small one it is to be: one sentence, with one blank or two."""
    exercise = message.get('exercise') if isinstance(message, dict) else None
    return not isinstance(exercise, dict) or exercise.get('kind') != 'fill' or len(exercise.get('left') or []) == 1 and blank_count(exercise) <= 2
