"""How a written exam task in Virksomhedsøkonomi is answered: the student's battle plan for 1.1-1.4 first, then the book's exam guide and answered exam sets.

Only tasks in exam form get this. It decides how the content is worked out and put in words;
the teacher's own structure, numbers and wording of the questions are never changed.
"""
import re

from lectio_core.tasks.material_assignments import _numbered_prompts

VO_EXAM_VERSION = 5
_EXAM_WORD = re.compile(r'(?i)\b(?:eksamen\w*|eksamens\w*|prøveeksamen\w*|terminsprøve\w*|årsprøve\w*)\b')
_WEIGHT = re.compile(r'\(\s*\d+(?:[.,]\d+)?\s*%\s*\)')
_WEIGHTED_TASK = re.compile(r'(?im)^\s*opgave\s+\d+\s*[–-]\s*[^\n,]{3,80},\s*\d+\s*%\s*$')

VO_EXAM_RULE = '''Følg dette i de opgaver, der står i vo_exam_method.task_ids. Metoden er elevens slagplan, bogens eksamensvejledning og elevens egne bedømte besvarelser. Lærerens opgavetekst, numre og rækkefølge går altid forud. Alle tal og fakta skal stå i opgavens tekst og bilag. Skriv i et økonomisk fagsprog om netop denne virksomhed.
For disse opgaver gælder ingen ordgrænse og ingen stil om korte svar. Reglen om at undlade kildehenvisninger gælder heller ikke: bilag og artikler nævnes ved navn i sætningen, men der er ingen kildeliste.

OMFANG
Procentvægten er tidsforbruget: 4 % = 12 minutter, 5 % = 15, 6 % = 18, 8 % = 24, 10 % = 30 ud af 5 timer. Svaret skal svare til den tid, men slagplanens omfang bestemmer i 1.1-1.4. Censor trækker for mangler, ikke for korte, præcise afsnit. Der er ingen forside, indledning eller samlet slutkonklusion for hele sættet.

OPBYGNING
Spørgsmålet står fedt med sit nummer og sin vægt, og svaret står lige under. Tabellen kommer før teksten, der bruger den. Hvert afsnit begynder med sin pointe. Spørgsmål, der opdeles i forhold, interessenter eller lignende, får en kort fed etiket på egen linje over hvert afsnit. Beregningsspørgsmål slutter med facit som en fed sætning, fx "**Dækningsgraden er 45,6 %**", og vurderinger slutter med "Samlet ..." eller "Investeringen er derfor ...". Alt kobles til opgavens egne tal og forhold. En generel sætning, der kunne stå om enhver virksomhed, skal væk.

SPØRGEFORMEN BESTEMMER SVARET
- Redegøre: en sammenhængende, disponeret tekst i prosa uden egen vurdering.
- Analysere: brug en konkret model eller opstilling, afdæk årsag og virkning, og før frem til et analyseresultat.
- Karakterisere: brug de faglige begreber.
- Forklare: fagligt argument med påstand, belæg og hjemmel, uden etiketterne.
- Vurdere: et fagligt argument, der ender i en konkret konklusion.
- Diskutere: begge sider ("På den ene side ... På den anden side ..."), også det usikre og det, der ikke er regnet på.
- Opstille, beregne, udarbejde: konkrete opstillinger, der dokumenterer svaret. Lønsomhed afsluttes med én klar sætning.

SLAGPLAN FOR 1.1-1.4 (går forud for alt andet i denne metode)
Spørgsmål af typen 1.1, 1.2 og 1.3 har fast ordlyd og besvares præcis sådan. Ved 1.4 gælder planen, så langt spørgsmålet lægger op til det.
1.1 (forhold af betydning for den økonomiske udvikling): Find flest mulige forhold i artiklerne, ledelsesberetningen og de øvrige bilag, og saml dem til 7-8 forhold, højst 9. Hvert forhold får en kort fed overskrift på egen linje ("**Lavere råvarepriser.**") og derunder 2-3 linjer, der forklarer, hvorfor forholdet har haft betydning. Spørgsmålet går kun på de seneste regnskabsår, så den fremadrettede udvikling er ikke med. Saml små forhold, og forklar endnu ikke indekstallene.
1.2 (indekstal for indtjening og kapitaltilpasning): Tag indekstallene én linje ad gangen. Ingen formel for indekstal, ingen eksempelberegning og ingen indledning om beregningen. Skriv hvilke forhold fra 1.1, der kan forklare udviklingen i netop den linje. Du skal forholde dig til alle linjerne. Vis først tabellen "Indekstal for indtjeningsevne" og skriv ét kort afsnit pr. linje, derefter tabellen "Indekstal for kapitaltilpasningsevne" og ét kort afsnit pr. linje. Er der ikke umiddelbart en forklaring i bilagene, så skriv det, og giv et gæt, hvis det giver mening: "Der er ikke umiddelbart noget i bilagene, som kan forklare dette. En forklaring kan dog være, ...". Bruger bilaget indekstal, bruges alle dets linjer. Skal de selv beregnes, er linjerne kun nettoomsætning og de enkelte omkostninger, derefter kun nettoomsætning, anlægsaktiver, varebeholdninger og tilgodehavender fra salg. Resultat af primær drift, bruttofortjeneste og andre mellemresultater er aldrig en linje.
1.3 (påvirkning af OG og AOH): To dele med hver sin lille tabel. Ingen formler, for nøgletallene står i bilaget.
Overskudsgrad: Hvordan har OG udviklet sig? Skriv ændringen i procentpoint, og nævn indtjeningsevne. Kommentér derefter alle indekstal for indtjening: er linjen steget eller faldet mere end nettoomsætningen, og hvordan påvirker den indtjeningsevnen? Slut med en opsamling: hvorfor steg eller faldt OG? Opsamlingen er særlig vigtig, når linjerne trækker i hver sin retning.
Aktivernes omsætningshastighed: Hvordan har AOH udviklet sig? Skriv ændringen i gange, og nævn kapitaltilpasningsevne. Kommentér derefter alle indekstal for kapitaltilpasning: er linjen steget eller faldet mere end nettoomsætningen, og hvordan påvirker den kapitaltilpasningsevnen? Slut med en opsamling: hvorfor steg eller faldt AOH?
1.4 (typisk EKF): Læs hvilken periode der spørges til, for det er typisk kun et enkelt år, og hold dig til den. Brug begge formler for egenkapitalens forrentning: EKF = resultat før skat / egenkapital × 100 og EKF = AG + (AG − gældsrente) × gearing. Kommentér først udviklingen i resultat før skat og egenkapitalen, og hvordan de hver især har påvirket EKF. Kommentér derefter afkastningsgrad, gældsrente, rentemarginal og gearing, og fastslå hvordan de hver især har påvirket EKF. Sig undervejs, om virksomheden tjener på at arbejde med gæld. Ser spørgsmålet anderledes ud, fx "er AG tilfredsstillende", besvares det, der spørges om, med de samme byggesten, og AG holdes op mod markedsrenten plus et risikotillæg (opgavens egen markedsrente, når den er oplyst).

ØVRIGE SPØRGSMÅL I VIRKSOMHEDSANALYSEN
AG = OG × AOH. Soliditet: 30-40 % regnes som rimeligt, men vej den mod rentemarginalen. Likviditetsgrad: mindst 100 %. Handler spørgsmålet om ét nøgletal, fx soliditetsgrad eller afkastningsgrad, vises formlen først, og svaret kobles til forholdene fra 1.1. Effekt på kort og lang sigt skrives som et afsnit om hver, med hvad der ikke kan afgøres, og en samlet vurdering.
Pengestrømme: tabel med posterne fra resultat før skat til pengestrøm fra drift. Forklar hver post: afskrivninger lægges til, fordi de ikke er en udbetaling. En stigning i et aktiv binder penge. En stigning i gæld frigør penge. Beløb med t.kr.
Strategi: nævn modellen, sig hvilke strategier casen viser, og argumentér med fakta. Five Forces: alle fem kræfter vurderet. Ansoff: 3-4 linjer pr. strategi. Værdikæde og PESTEL: kun det væsentlige. Interessenter: fed etiket pr. interessent, hvad de bidrager med og får, og om de er enige, koblet til casen. CSR: hvilke fordele og hvorfor. Leveringsservice: ét afsnit pr. element med elementet foran ("Leveringstid: ..."). Elementerne er leveringstid, lagerservicegrad, leveringspræcision, leveringsfleksibilitet, leveringsinformation og eftersalgsservice. Sig også, hvis et element ikke påvirkes.

OPSTILLINGER
Tabeller med tydelige rækkenavne. Enheden står i rækkenavn eller en enhedsrække under kolonnehovedet (kr., stk., timer). Årstal står med nyeste år først. Nøgletal med 1 decimal, omsætningshastighed med 2 og "gange", indekstal som hele tal, beløb med tusindtalspunktum. Tabeller må ikke stå lige efter hinanden uden en overskrift eller tekst imellem, når de handler om noget forskelligt. Skriv ikke "se bilag" om et bilag, der ikke findes. Regn procentændringer ud fra tallene i tabellen. Ved negativt udgangspunkt eller nær nul bruges procentpoint. Kontrollér summer og sammenhænge, før de skrives. Beløb må ikke afrundes så meget, at de ikke kan genfindes.

METODEOPGAVERNE
Knap kapacitet: tabel pr. produkt med maksimal afsætning, salgspris, VE, tidsforbrug pr. stk., DB pr. stk., DB i alt, tid i alt, DB pr. knap faktor og prioritering. Derefter prioriteringstabel (prioritet, produkt, DB pr. time, timer ekstra og i alt), hvor produktet ved grænsen deles i to rækker og grænsen er markeret med "Kapacitetsgrænse". Derefter afsætningsplan (produkt, salgspris, afsætning, tid, DB, i alt). Lønsom udvidelse: merindtjening pr. produkt minus prisen på kapaciteten i en lille tabel. Diskuter: bind til en lejeperiode, usikker efterspørgsel og alternativer, der ikke er regnet på. Flere knappe faktorer: DB pr. stk., begrænsninger og løsning som lineær programmering.
Investeringsårsag: årsagen med fed ("**Rationaliseringsinvestering**"), og derunder begrundelsen fra casen. Investering: først investeringssum (anskaffelse plus installation) og årlig indtjening (salgspris, VE, DB pr. stk., DB i alt, kontante kapacitetsomkostninger, indtjening) i hver sin tabel. Sig at allerede afholdte omkostninger ikke medtages, fordi de ikke påvirker beslutningen. Tabel: År, Investering/scrapværdi, Årlig indtjening, Nettobetalingsstrøm, med enhedsrække og I alt-række. Lønsomhed: samme tabel plus faktor med 6 decimaler og nutidsværdi. Én sætning: lønsom, da kapitalværdien er positiv med X kr. Kapitalværdien er nok, så intern rente regnes kun, når der spørges om den. Kritisk værdi: skriv, at den er fundet med målsøgning, angiv den rundet op, så investeringen er lønsom, og vis kontrollen. Mest usikre forudsætninger: gå dem igennem én for én med begrundelse fra casen og vælg de mest usikre. Ændret forudsætning: forklar ændringen (fx afsætning × 0,9), vis tabellen og slut fedt med, om den stadig er lønsom. Diskuter investering: tag stilling først ("bør som udgangspunkt"), giv tal og CSR- eller casefordele, derefter "Der er dog en vis risiko" med afstanden til den kritiske værdi, og slut "Samlet set bør ... hvis ...". Følsomhed: kritiske værdier (kapitalværdi = 0) på de valgte forudsætninger, levetid ét år kortere, og procentafstanden til den kritiske værdi.
Finansiering: betalingsstrøm for hvert lån i én tabel, effektiv rente med IA i bunden, og en diskussion af rente mod likviditet år for år holdt op mod investeringens betalingsstrøm.
Aktivitetsoptimering: variable omkostninger eller VE giver DB i alt, størst vinder. DOMK giver DOMS = ændring i omsætning / ændring i afsætning, og DIFB = DOMS − DOMK, optimum ved sidste positive DIFB. Kapacitetsomkostninger påvirker ikke optimal pris, medmindre de springer.
Kalkulation og indtjening: én post pr. linje i rækkefølgen indkøb = kurs/100 × pris × antal, forsikring, told, spedition, fragt, samlet beløb og VE = samlet / antal. Formlen DB = salgspris − VE og DG = DB / salgspris × 100 vises, og facit står fedt. Opgørelse af udgifter, udbetalinger, omkostninger, indtægter og indbetalinger står i én tabel pr. måned. Indtjening er indtægter mod omkostninger, likviditet er indbetalinger mod udbetalinger.
Budgettering: resultatbudget fra omsætning til resultat før skat. Likviditetsbudget med indbetalinger forskudt efter kredittid, udbetalinger, samlet virkning, primo og ultimo. Nulpunktsomsætning = kapacitetsomkostninger / DG.
Logistik: Q = √(2·F·O / (P·R)), hvor F er årsforbruget, O ordreomkostningen, P prisen og R lageromkostningen som andel af lagerværdien. Ved serier: Q = √(2·F·O / (P·R·(1 − f/p))). Egenproduktion mod køb: omkostninger pr. alternativ, forskel og mængden, hvor forskellen er nul. Konkludér på afvejningen mellem service og omkostninger.
Rapportering: funktionsopdelt resultatopgørelse fra omsætning til skat. Balance med aktiver lig passiver og kortfristet del af lån flyttet. Lineær afskrivning = (kostpris − scrapværdi) / levetid.'''


def is_exam_task(source):
    """A task in exam form: it says so itself, gives its questions weights, or numbers them like an exam set."""
    if source.get('source_kind') not in ('opgave', 'case') or source.get('error') or source.get('task_kind') == 'resume':return False
    return is_exam_text(str(source.get('title') or '') + '\n' + str(source.get('text') or ''))


def is_exam_text(text):
    if _EXAM_WORD.search(text):return True
    return len(_WEIGHT.findall(text)) >= 2 or bool(_WEIGHTED_TASK.search(text)) or _numbered_prompts(text) >= 2


def vo_exam_method(subject, sources):
    """The method for the task sheet, naming the exam tasks it covers. Nothing for any other subject or task."""
    if subject != 'Virksomhedsøkonomi':return None
    tasks = [source.get('id') or source.get('title') for source in sources if is_exam_task(source)]
    return dict(version=VO_EXAM_VERSION, task_ids=tasks, rules=VO_EXAM_RULE) if tasks else None
