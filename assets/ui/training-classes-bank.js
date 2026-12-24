// Ordklasser og fagord i Spansk (20.12.2026, asked for): the exercises of the page in training-classes.js. Every sentence,
// question and answer is written for the app; the areas are the ones a basic Spanish grammar goes through (sounds, the
// word classes, the verb's tenses and moods) and the grammar's own words, Latin and Danish side by side.
// The tenses have their Danish names with the Latin one beside it, since the Latin names are what is practised here.

// The headings and their areas. tip: what is said when an answer is wrong, a rule to think with, never the answer.
const TRAINING_CLASS_GROUPS=[
 {id:'ord',title:'Ordklasser',areas:['lyd','sub','adj','art','adv','tal']},
 {id:'smaa',title:'Stedord og småord',areas:['det','pers','rel','sp','prae','bind']},
 {id:'nu',title:'Verber i nutid',areas:['nutid','modal','serestar','hay','refl','gustar','peri']},
 {id:'tid',title:'Tider og måder',areas:['perf','plusk','dat','fut','imp','konj']},
 {id:'fag',title:'Fagord',areas:['fag','led']}];
const TRAINING_CLASS_AREAS=[
 {id:'lyd',title:'Alfabet og udtale',tip:'Tænk på, hvilket bogstav der kommer efter, og på hvor trykket ligger: ord på vokal, *n* eller *s* har tryk på næstsidste stavelse, andre på sidste.'},
 {id:'sub',title:'Substantiver (navneord)',tip:'Se på ordets endelse: den viser ofte kønnet, og den afgør, om flertal får *-s* eller *-es*.'},
 {id:'adj',title:'Adjektiver (tillægsord)',tip:'Adjektivet retter sig efter substantivet i køn og tal. Find substantivet først.'},
 {id:'art',title:'Artikler (kendeord)',tip:'Find substantivets køn og tal, og tænk over, om der tales om noget bestemt eller ubestemt.'},
 {id:'adv',title:'Adverbier (biord)',tip:'Et adverbium bøjes ikke. Mange laves af adjektivets hunkønsform + *-mente*.'},
 {id:'tal',title:'Numeralier (talord)',tip:'Tallene op til 30 skrives i ét ord. Fra 31 bindes tiere og enere sammen med *y*.'},
 {id:'det',title:'Determinanter (bestemmelsesord)',tip:'Ordet retter sig efter det substantiv, det står ved: køn og tal. Tænk også på afstanden: her, der eller derovre.'},
 {id:'pers',title:'Personlige pronominer (stedord)',tip:'Spørg, hvilket led pronomenet er: subjekt, direkte objekt, indirekte objekt, eller står det efter en præposition?'},
 {id:'rel',title:'Relative pronominer (henførende stedord)',tip:'Find det ord, pronomenet viser tilbage til: er det en ting, en person, et sted eller en hel tanke?'},
 {id:'sp',title:'Interrogative ord (spørgeord)',tip:'Hvad spørges der om: en person, en ting, et sted, et tidspunkt, en måde, en mængde eller en grund?'},
 {id:'prae',title:'Præpositioner (forholdsord)',tip:'Tænk på, om det handler om retning, sted, oprindelse, formål eller årsag. Mange verber har deres egen faste præposition.'},
 {id:'bind',title:'Konjunktioner (bindeord)',tip:'Hvordan hænger de to dele sammen: tilføjelse, modsætning, årsag, betingelse eller tid?'},
 {id:'nutid',title:'Nutid (præsens)',tip:'Find personen, og tag den rigtige endelse. Husk, at nogle verber skifter vokal i stammen eller er uregelmæssige i 1. person.'},
 {id:'modal',title:'Modalverber (mådesverber)',tip:'Modalverbet bøjes, og verbet efter det står i infinitiv.'},
 {id:'serestar',title:'Ser og estar',tip:'*ser*: hvad noget er (identitet, egenskab, tid). *estar*: hvor noget er, og hvordan det har det lige nu.'},
 {id:'hay',title:'Hay (der er)',tip:'*hay* fortæller, at noget findes (ubestemt). *estar* fortæller, hvor noget bestemt er.'},
 {id:'refl',title:'Refleksive verber',tip:'Pronomenet følger personen: *me, te, se, nos, os, se*. Det står foran det bøjede verbum.'},
 {id:'gustar',title:'Gustar og lignende verber',tip:'Det, man kan lide, er subjektet og bestemmer verbets form. Personen står som indirekte objekt: *me, te, le, nos, os, les*.'},
 {id:'peri',title:'Perifraser (verbale omskrivninger)',tip:'To verber, der hører sammen: det første bøjes, og det andet står i infinitiv eller gerundium.'},
 {id:'perf',title:'Førnutid (perfektum)',tip:'*haber* i nutid + participium: *he, has, ha, hemos, habéis, han*. Participiet ender på *-ado* eller *-ido* og bøjes ikke.'},
 {id:'plusk',title:'Førdatid (pluskvamperfektum)',tip:'*haber* i uafsluttet datid + participium: *había, habías, había, habíamos, habíais, habían*.'},
 {id:'dat',title:'Datiderne (præteritum og imperfektum)',tip:'Afsluttet datid: noget skete og er slut (*ayer*). Uafsluttet datid: beskrivelse, vane eller noget, der var i gang.'},
 {id:'fut',title:'Fremtid og fortids fremtid (futurum og konditionalis)',tip:'Endelserne sættes på hele infinitiven. Nogle få verber har en uregelmæssig stamme: *tendr-, har-, podr-, dir-, saldr-, vendr-*.'},
 {id:'imp',title:'Imperativ (bydemåde)',tip:'Bekræftende til *tú*: som 3. person ental i nutid. Otte korte former er uregelmæssige. Nægtende: konjunktiv.'},
 {id:'konj',title:'Konjunktiv (ønskemåde)',tip:'Tag 1. person ental i nutid, fjern *-o*, og brug den «modsatte» vokal: *-ar* får *e*, *-er* og *-ir* får *a*.'},
 {id:'fag',title:'Latinske og danske betegnelser',tip:'Tænk på et eksempel på ordet, og prøv at sætte det danske navn på.'},
 {id:'led',title:'Find ordklassen, leddet og formen',tip:'Spørg til ordet: Hvad gør det i sætningen? Hvem gør noget, hvad bliver der gjort, og hvornår?'}];

// kind c: a question, the right answer, the wrong ones, and why. kind f: a line with one ___ to write in, the answer
// (others that are right too after |), and why.
const TRAINING_CLASS_BANK=[];
(()=>{
 const add=item=>TRAINING_CLASS_BANK.push({id:TRAINING_CLASS_BANK.length,...item});
 const c=(area,q,right,wrong,why)=>add({kind:'c',area,q,right,wrong,why});
 const f=(area,q,a,why)=>add({kind:'f',area,q,a,why});
 const NONE='(ingenting)';

 // ---- Alfabet og udtale ----
 c('lyd','Hvordan udtales *h* i *hola*?','Det er stumt',['Som dansk h','Som en hæs j-lyd','Som k'],'*h* udtales aldrig på spansk.');
 c('lyd','Hvilket ord har samme c-lyd som *cine*?','cena',['casa','como','cuatro'],'Foran *e* og *i* er *c* blødt (læspelyd i Spanien, s i Latinamerika). Foran *a, o, u* udtales det som k.');
 c('lyd','Hvilken lyd har *c* i *casa*?','k',['s','læspelyd','tj'],'Foran *a, o* og *u* udtales *c* som k.');
 c('lyd','I hvilket ord udtales *g* som den hæse lyd i *jamón*?','gente',['gato','gota','guerra'],'Foran *e* og *i* er *g* hæst som *j*. Ellers er det et almindeligt g.');
 c('lyd','Hvordan udtales *j* i *jugar*?','Som en hæs lyd bagest i munden',['Som dansk j','Som dj','Som sj'],'Spansk *j* er altid den hæse lyd, aldrig dansk j.');
 c('lyd','Hvordan udtales *ll* i *llamar*?','Omtrent som dansk j',['Som et langt l','Som dansk sj','Det er stumt'],'*ll* udtales de fleste steder som j: *llamar* lyder som «jamar».');
 c('lyd','Hvordan udtales *ñ* i *España*?','Som nj',['Som n','Som ng','Som m'],'*ñ* er sit eget bogstav og udtales nj.');
 c('lyd','Hvordan udtales *qu* i *queso*?','Som k',['Som kv','Som g','Som ku'],'Efter *q* høres *u* ikke: *que* og *qui* udtales «ke» og «ki».');
 c('lyd','I hvilket ord høres *u* efter *g*?','pingüino',['guitarra','guerra','águila'],'De to prikker (trema) viser, at *u* skal udtales. I *gue* og *gui* er det ellers stumt.');
 c('lyd','Hvordan udtales *v* i *vino*?','Som b',['Som dansk v','Som f','Som w'],'*b* og *v* udtales ens på spansk.');
 c('lyd','Hvordan udtales *z* i *zapato* i Latinamerika?','Som s',['Som ts','Som k','Det er stumt'],'I Latinamerika udtales *z* som s. I det meste af Spanien er det en læspelyd.');
 c('lyd','Hvilken stavelse har trykket i *casa*?','ca',['sa'],'Ord, der ender på vokal, *n* eller *s*, har tryk på næstsidste stavelse.');
 c('lyd','Hvilken stavelse har trykket i *hablar*?','blar',['ha'],'Ord, der ender på en anden konsonant end *n* og *s*, har tryk på sidste stavelse.');
 c('lyd','Hvorfor har *café* accent?','Trykket ligger på sidste stavelse, selv om ordet ender på vokal',['é er en lang vokal','Ordet er hankøn','Alle ord på -e har accent'],'Accenten viser, at trykket ikke følger hovedreglen.');
 c('lyd','Hvilket af ordene mangler en accent?','telefono',['mesa','hablar','ciudad'],'Ord med tryk på tredjesidste stavelse har altid accent: *teléfono*.');
 c('lyd','Hvad viser accenten i *qué* i forhold til *que*?','At det er et spørgeord',['At det er flertal','At e udtales langt','At det er hunkøn'],'Spørgeord har accent: *qué, cómo, dónde*. Uden accent er *que* et bindeord eller relativt pronomen.');
 c('lyd','Hvilke tegn begynder et spørgsmål og et udråb på spansk?','¿ og ¡',['? og !','« og »','Der er ingen'],'Spansk har et omvendt tegn i begyndelsen: *¿Cómo estás?* og *¡Hola!*');
 f('lyd','Skriv ordet med accent: *arbol* (træ) → ___','árbol','Ordet ender på *l*, så trykket skulle ligge på sidste stavelse. Det ligger på første, og det viser accenten.');
 f('lyd','Skriv ordet med accent: *musica* → ___','música','Trykket ligger på tredjesidste stavelse, og så skal der altid accent på.');
 f('lyd','Skriv flertal, og tænk over accenten: *la canción* → las ___','canciones','I flertal ligger trykket på næstsidste stavelse efter hovedreglen, så accenten forsvinder.');

 // ---- Substantiver ----
 c('sub','Hvilket køn har *la mano*?','Hunkøn (femininum)',['Hankøn (maskulinum)','Intetkøn (neutrum)'],'*mano* er en undtagelse: det ender på *-o*, men er hunkøn.');
 c('sub','Hvilket køn har *el problema*?','Hankøn (maskulinum)',['Hunkøn (femininum)','Intetkøn (neutrum)'],'Mange ord på *-ma* er hankøn: *el problema, el tema, el sistema*.');
 c('sub','Hvilket køn har ord på *-ción* som *estación*?','Hunkøn (femininum)',['Hankøn (maskulinum)','Intetkøn (neutrum)'],'Ord på *-ción* og *-sión* er hunkøn: *la estación, la televisión*.');
 c('sub','Hvilket køn har *día*?','Hankøn (maskulinum)',['Hunkøn (femininum)','Intetkøn (neutrum)'],'*el día* er en undtagelse: det ender på *-a*, men er hankøn.');
 c('sub','Hvilket køn har ord på *-dad* som *ciudad*?','Hunkøn (femininum)',['Hankøn (maskulinum)','Intetkøn (neutrum)'],'Ord på *-dad* og *-tad* er hunkøn: *la ciudad, la libertad*.');
 c('sub','Hvilket ord er hankøn?','mapa',['casa','foto','mano'],'*el mapa* er hankøn. *la foto* og *la mano* er hunkøn, selv om de ender på *-o*.');
 c('sub','Hvordan danner man flertal af et substantiv, der ender på konsonant?','Man tilføjer -es',['Man tilføjer -s','Man tilføjer -as','Ordet ændres ikke'],'*ciudad → ciudades*, *profesor → profesores*.');
 c('sub','Hvad kan *los padres* betyde?','Fædrene eller forældrene',['Kun fædrene','Kun mødrene'],'Hankøn flertal bruges også om en blandet gruppe: *los padres* er forældrene, *los hermanos* er søskende.');
 c('sub','Hvilken artikel har *agua* i ental?','el',['la','lo','los'],'*agua* er hunkøn, men ord, der begynder med trykstærkt *a*, får *el* i ental: *el agua fría*.');
 f('sub','Sæt i flertal: *el libro* → los ___','libros','Ord på vokal får *-s*.');
 f('sub','Sæt i flertal: *la ciudad* → las ___','ciudades','Ord på konsonant får *-es*.');
 f('sub','Sæt i flertal: *el lápiz* → los ___','lápices','*z* bliver til *c* foran *-es*.');
 f('sub','Sæt i flertal: *el país* → los ___','países','Ordet får *-es*. Accenten bliver, så *i* stadig udtales for sig.');
 f('sub','Sæt i flertal: *el lunes* → los ___','lunes','Ord, der ender på tryksvag vokal + *s*, er ens i ental og flertal.');
 f('sub','Sæt i flertal: *el joven* → los ___','jóvenes','Ordet får *-es* og en accent, så trykket bliver på *jo*.');
 f('sub','Sæt i flertal: *la flor* → las ___','flores','Ord på konsonant får *-es*.');
 f('sub','Sæt i hunkøn: *el profesor* → la ___','profesora','Ord på *-or* får *-a* i hunkøn.');
 f('sub','Sæt i hunkøn: *el estudiante* → la ___','estudiante','Ord på *-ante* og *-ista* har samme form i begge køn. Kun artiklen skifter.');

 // ---- Adjektiver ----
 f('adj','*una casa ___* (blanco)','blanca','*casa* er hunkøn ental, så adjektivet ender på *-a*.');
 f('adj','*unos coches ___* (rojo)','rojos','*coches* er hankøn flertal.');
 f('adj','*las chicas ___* (inteligente)','inteligentes','Adjektiver på *-e* er ens i hankøn og hunkøn og får *-s* i flertal.');
 f('adj','*una profesora ___* (español)','española','Nationalitetsadjektiver på konsonant får *-a* i hunkøn.');
 f('adj','*unas preguntas ___* (difícil)','difíciles','Adjektiver på konsonant får *-es* i flertal.');
 f('adj','*los niños están ___* (feliz)','felices','*z* bliver til *c* foran *-es*.');
 f('adj','*una chica ___* (trabajador)','trabajadora','Adjektiver på *-dor* får *-a* i hunkøn.');
 f('adj','*un ___ día* (bueno)','buen','*bueno* mister *-o* foran et substantiv i hankøn ental.');
 f('adj','*un ___ hombre* (grande, foran substantivet)','gran','*grande* forkortes til *gran* foran et substantiv i ental.');
 f('adj','*el ___ piso* (primero)','primer','*primero* og *tercero* mister *-o* foran et substantiv i hankøn ental.');
 f('adj','*Es la ciudad ___ grande del país.* (den største)','más','Superlativ: bestemt artikel + *más* + adjektiv.');
 c('adj','Hvor står adjektivet normalt på spansk?','Efter substantivet',['Foran substantivet','Sidst i sætningen'],'*un coche rojo*: adjektivet kommer efter det ord, det beskriver.');
 c('adj','Hvad retter adjektivet sig efter?','Substantivets køn og tal',['Verbets person','Kun substantivets tal','Det bøjes ikke'],'Det kaldes kongruens: *las casas blancas*.');
 c('adj','*María es ___ alta que Ana.*','más',['muy','mucho','tan'],'Komparativ: *más … que* (mere … end).');
 c('adj','*Pedro es tan alto ___ Juan.*','como',['que','de','más'],'Lighed: *tan … como* (lige så … som).');
 c('adj','Hvad er komparativ af *bueno*?','mejor',['buenísimo','peor','mayor'],'*bueno → mejor*, *malo → peor*: de to er uregelmæssige.');
 c('adj','Hvad er komparativ af *malo*?','peor',['mejor','mayor','malísimo'],'*malo → peor* (værre).');
 c('adj','Hvad betyder *carísimo*?','Meget dyr',['Dyrere','Lidt dyr','Billig'],'Endelsen *-ísimo* forstærker adjektivet: meget, meget dyr.');
 c('adj','*Es el chico más alto ___ la clase.*','de',['en','que','a'],'Efter en superlativ hedder «i» *de*: den højeste i klassen.');
 c('adj','Hvad er forskellen på *un hombre pobre* og *un pobre hombre*?','Den første er fattig, den anden er der synd for',['Der er ingen forskel','Den første er der synd for, den anden er fattig'],'Nogle få adjektiver skifter betydning, når de står foran substantivet.');

 // ---- Artikler ----
 c('art','*___ casa* (bestemt)','la',['el','los','las'],'*casa* er hunkøn ental.');
 c('art','*___ libros* (bestemt)','los',['las','el','la'],'*libros* er hankøn flertal.');
 c('art','*___ mesa* (ubestemt)','una',['un','unos','unas'],'*mesa* er hunkøn ental.');
 c('art','Hvad betyder *unos libros*?','nogle bøger',['bøgerne','en bog','ingen bøger'],'Den ubestemte artikel i flertal betyder «nogle».');
 c('art','*Soy ___ profesor.* (Jeg er lærer)',NONE,['un','el','uno'],'Ved erhverv efter *ser* er der ingen artikel, når der ikke står et adjektiv til.');
 c('art','*Me gusta ___ café.* (Jeg kan lide kaffe)','el',[NONE,'un','lo'],'Når man taler om noget helt generelt, bruger spansk den bestemte artikel.');
 c('art','*___ lunes tengo clase de español.* (hver mandag)','Los',['En los','En','A los'],'Ugedage har artikel og ingen præposition: *el lunes* er på mandag, *los lunes* er om mandagen.');
 c('art','*___ señor García no está.*','El',[NONE,'Un','Lo'],'Når man taler om en person med titel, står der bestemt artikel. Taler man til personen, er der ingen.');
 c('art','*Lo importante es participar.* Hvad er *lo* her?','Den neutrale artikel: det vigtige',['Et personligt pronomen: ham','Den bestemte artikel i hankøn','Et adverbium'],'*lo* + adjektiv laver et begreb: *lo bueno* er det gode.');
 c('art','*___ agua está fría.*','El',['La','Lo','Los'],'Foran trykstærkt *a-* bruges *el* i ental, selv om ordet er hunkøn. Derfor hedder det stadig *fría*.');
 c('art','*Son ___ tres.* (Klokken er tre)','las',['los','la','el'],'Klokkeslæt har hunkønsartikel, fordi *horas* er underforstået.');
 c('art','*Me duele ___ cabeza.*','la',['mi','una','el'],'Ved kropsdele bruger spansk den bestemte artikel, ikke ejestedord.');
 c('art','Hvad er *un* og *una*?','Ubestemte artikler',['Bestemte artikler','Pronominer','Præpositioner'],'*un, una, unos, unas* er de ubestemte artikler.');
 c('art','Hvad er *el, la, los, las*?','Bestemte artikler',['Ubestemte artikler','Personlige pronominer','Adjektiver'],'De svarer til dansk -en, -et og -ne.');
 f('art','*a + el cine*: Voy ___ cine.','al','*a + el* trækkes sammen til *al*.');
 f('art','*de + el trabajo*: Vengo ___ trabajo.','del','*de + el* trækkes sammen til *del*.');
 f('art','*Es ___ una.* (Klokken er et)','la','Klokken et er ental: *Es la una*.');

 // ---- Adverbier ----
 f('adv','Lav adverbiet: *rápido* → ___','rápidamente','Hunkønsformen *rápida* + *-mente*. Accenten bliver.');
 f('adv','Lav adverbiet: *fácil* → ___','fácilmente','*fácil* er ens i begge køn, så *-mente* sættes direkte på.');
 f('adv','Lav adverbiet: *lento* → ___','lentamente','Hunkønsformen *lenta* + *-mente*.');
 f('adv','Lav adverbiet: *feliz* → ___','felizmente','*feliz* er ens i begge køn.');
 f('adv','*No veo ___.* (Jeg ser ikke noget)','nada','Spansk har dobbelt nægtelse: *no* foran verbet og *nada* efter.');
 c('adv','Hvad er adverbiet til *bueno*?','bien',['buen','mejor','buena'],'*bueno* er adjektivet (god), *bien* er adverbiet (godt).');
 c('adv','Hvad er adverbiet til *malo*?','mal',['peor','mala','malo'],'*malo* er adjektivet (dårlig), *mal* er adverbiet (dårligt).');
 c('adv','*Ella habla ___ bien.* (meget godt)','muy',['mucho','mucha','muchos'],'*muy* står foran adjektiver og adverbier.');
 c('adv','*Trabajo ___.* (Jeg arbejder meget)','mucho',['muy','mucha','muchos'],'*mucho* lægger sig til verbet og bøjes ikke.');
 c('adv','*Tengo ___ amigas.*','muchas',['muy','mucho','muchos'],'Foran et substantiv bøjes *mucho* i køn og tal.');
 c('adv','Hvad lægger et adverbium sig til?','Et verbum, et adjektiv eller et andet adverbium',['Kun et substantiv','Kun en artikel','Et pronomen'],'*Habla bien*, *muy grande*, *muy bien*.');
 c('adv','Hvilken form af adjektivet sætter man *-mente* på?','Hunkøn ental',['Hankøn ental','Flertal','Infinitiv'],'*claro → clara → claramente*.');
 c('adv','Hvad betyder *nunca*?','aldrig',['altid','ofte','allerede'],'*nunca* er aldrig, *siempre* er altid.');
 c('adv','Hvad betyder *todavía no*?','endnu ikke',['allerede','aldrig','heller ikke'],'*Todavía no he comido*: Jeg har ikke spist endnu.');
 c('adv','*Yo ___ quiero ir.* (Jeg vil heller ikke med)','tampoco',['también','nunca','ya'],'*también* er også, *tampoco* er heller ikke.');
 c('adv','Hvad fortæller *aquí, ahí* og *allí* om?','Sted',['Tid','Måde','Mængde'],'Her, der og derovre.');
 c('adv','Hvor står *no* i sætningen?','Foran verbet',['Efter verbet','Sidst i sætningen','Efter objektet'],'*No hablo francés.* Er der et pronomen foran verbet, står *no* foran det: *No lo sé*.');

 // ---- Talord ----
 f('tal','Skriv tallet: 15 → ___','quince','');
 f('tal','Skriv tallet: 16 → ___','dieciséis','16 til 29 skrives i ét ord. *dieciséis* har accent.');
 f('tal','Skriv tallet: 21 → ___','veintiuno','21 til 29 skrives i ét ord med *veinti-*.');
 f('tal','Skriv tallet: 22 → ___','veintidós','I ét ord og med accent.');
 f('tal','Skriv tallet: 30 → ___','treinta','');
 f('tal','Skriv tallet: 45 → ___','cuarenta y cinco','Fra 31 skrives tiere og enere hver for sig med *y* imellem.');
 f('tal','Skriv tallet: 100 → ___','cien','Præcis 100 hedder *cien*. Fra 101 hedder det *ciento*.');
 f('tal','Skriv tallet: 101 → ___','ciento uno','Der er ikke noget *y* mellem hundreder og enere.');
 f('tal','Skriv tallet: 500 → ___','quinientos','Uregelmæssigt: ikke «cincocientos».');
 f('tal','Skriv tallet: 700 → ___','setecientos','Uregelmæssigt: *sete-*, ikke «siete-».');
 f('tal','Skriv tallet: 900 → ___','novecientos','Uregelmæssigt: *nove-*, ikke «nueve-».');
 f('tal','Skriv tallet: 1000 → ___','mil','Uden *un* foran.');
 c('tal','*Tengo ___ libro.* (en)','un',['uno','una','unos'],'*uno* forkortes til *un* foran et substantiv i hankøn.');
 c('tal','Hvorfor hedder det *veintiún años*?','*uno* forkortes foran et substantiv i hankøn',['Fordi años er flertal','Fordi tallet er over 20','Det er en stavefejl'],'Det samme sker i *un año* og *treinta y un años*.');
 c('tal','*___ personas* (200)','doscientas',['doscientos','doscienta','dosciento'],'Hundrederne fra 200 bøjes i køn: *personas* er hunkøn.');
 c('tal','*el ___ piso* (3.)','tercer',['tercero','tres','tercera'],'*tercero* mister *-o* foran et substantiv i hankøn ental.');
 c('tal','Hvad er *primero, segundo* og *tercero*?','Ordenstal (ordinaltal)',['Mængdetal (kardinaltal)','Brøker','Adverbier'],'Ordenstal viser pladsen i en rækkefølge.');
 c('tal','Hvordan siger man årstallet 1992?','mil novecientos noventa y dos',['diecinueve noventa y dos','mil nuevecientos noventa y dos','un mil novecientos noventa dos'],'Årstal læses som almindelige tal, ikke i to dele som på dansk.');
 c('tal','*un millón ___ habitantes*','de',[NONE,'los','que'],'Efter *millón* og *millones* står *de* foran substantivet.');
 c('tal','Hvordan siger man «den 2. maj»?','el dos de mayo',['el segundo de mayo','el dos mayo','dos del mayo'],'Datoer har mængdetal og *de* foran måneden. Kun den første kan også hedde *el primero de mayo*.');

 // ---- Determinanter ----
 c('det','*___ libro* (her hos mig)','este',['ese','aquel','esto'],'*este* er det, der er tæt på den, der taler.');
 c('det','*___ casa* (der hos dig)','esa',['esta','aquella','eso'],'*ese/esa* er det, der er tæt på den, man taler til.');
 c('det','*___ montañas* (derovre, langt væk)','aquellas',['estas','esas','aquellos'],'*aquel* er det, der er langt fra begge. *montañas* er hunkøn flertal.');
 c('det','*¿Qué es ___?* (Hvad er det her?)','esto',['este','esta','estos'],'Den neutrale form *esto* bruges, når man ikke ved, hvad noget er.');
 c('det','*El libro es ___.* (min)','mío',['mi','me','yo'],'Efter *ser* og efter substantivet bruges den lange form: *mío, tuyo, suyo*.');
 c('det','*una amiga ___* (en veninde af mig)','mía',['mi','mío','mis'],'Den lange form står efter substantivet og bøjes efter det.');
 c('det','Hvad kan *su casa* betyde?','Hans, hendes, deres eller Deres hus',['Kun hans hus','Kun deres hus','Vores hus'],'*su* dækker hele 3. person og den høflige tiltale.');
 c('det','*No hay ___ problema.*','ningún',['ninguno','ninguna','nada'],'*ninguno* forkortes til *ningún* foran et substantiv i hankøn ental.');
 c('det','*¿Tienes ___ pregunta?*','alguna',['algún','alguno','algo'],'*pregunta* er hunkøn ental.');
 c('det','*___ los días* (alle dage)','todos',['todo','cada','todas'],'*todos los días*: *todo* bøjes efter *días*, som er hankøn flertal.');
 c('det','*___ día* (hver dag)','cada',['todos','algún','ningún'],'*cada* bøjes ikke og står foran ental.');
 c('det','*¿Hay ___ en casa?* (nogen)','alguien',['algo','nadie','nada'],'*alguien* er nogen, *algo* er noget.');
 c('det','*No hay ___ en casa.* (ingen)','nadie',['alguien','algo','ningún'],'*nadie* er ingen (om personer), *nada* er ingenting.');
 c('det','Hvordan siger man «en anden bog»?','otro libro',['un otro libro','otra libro','uno otro libro'],'Der står aldrig *un* foran *otro*.');
 c('det','Hvad kalder man *este, ese* og *aquel*?','Demonstrative pronominer (påpegende stedord)',['Possessive pronominer (ejestedord)','Relative pronominer (henførende stedord)','Indefinitte pronominer (ubestemte stedord)'],'De peger på noget: denne, den der, den derovre.');
 c('det','Hvad kalder man *mi, tu, su* og *nuestro*?','Possessive pronominer (ejestedord)',['Demonstrative pronominer (påpegende stedord)','Personlige pronominer (personlige stedord)','Indefinitte pronominer (ubestemte stedord)'],'De viser, hvem der ejer noget.');
 c('det','Hvad kalder man *algo, alguien, nada* og *nadie*?','Indefinitte pronominer (ubestemte stedord)',['Possessive pronominer (ejestedord)','Demonstrative pronominer (påpegende stedord)','Relative pronominer (henførende stedord)'],'De siger ikke præcist, hvem eller hvad der er tale om.');
 f('det','*___ hermanos* (mine)','mis','Ejestedordet retter sig efter det ejede: *hermanos* er flertal.');
 f('det','*___ casa* (vores)','nuestra','*nuestro* bøjes også i køn: *casa* er hunkøn.');
 f('det','*___ padres* (hans)','sus','Det er det ejede, der bestemmer formen: *padres* er flertal.');
 f('det','*___ amigo* (din)','tu','Uden accent. *tú* med accent betyder «du».');

 // ---- Personlige pronominer ----
 c('pers','Hvilket pronomen er subjekt for *hablamos*?','nosotros',['vosotros','ellos','yo'],'Endelsen *-mos* er 1. person flertal.');
 c('pers','Hvilken person bøjes verbet i ved *usted*?','3. person ental',['2. person ental','2. person flertal','1. person ental'],'*usted* er høflig tiltale, men verbet står i 3. person: *¿Cómo está usted?*');
 c('pers','*Veo a María.* → *___ veo.*','La',['Le','Lo','Se'],'María er direkte objekt, hunkøn ental.');
 c('pers','*Compro los libros.* → *___ compro.*','Los',['Les','Las','Lo'],'*los libros* er direkte objekt, hankøn flertal.');
 c('pers','*Doy un regalo a Juan.* → *___ doy un regalo.*','Le',['Lo','La','Les'],'Juan er modtageren, altså indirekte objekt i ental.');
 c('pers','*Le doy el libro.* Hvordan hedder det med to pronominer?','Se lo doy.',['Le lo doy.','Lo le doy.','Lo se doy.'],'*le* og *les* bliver til *se* foran *lo, la, los, las*. Det indirekte står først.');
 c('pers','*Quiero comprarlo* kan også hedde:','Lo quiero comprar.',['Quiero lo comprar.','Quiero comprar lo.','Quierolo comprar.'],'Pronomenet står enten foran det bøjede verbum eller hængt på infinitiven.');
 c('pers','*¿Vienes ___?* (med mig)','conmigo',['con mí','con yo','con me'],'*con + mí* bliver til *conmigo*, og *con + ti* til *contigo*.');
 c('pers','*Este regalo es para ___.* (til dig)','ti',['tú','te','tu'],'Efter en præposition hedder det *mí* og *ti*.');
 c('pers','*¿___ llamas mañana?* (Ringer du til mig i morgen?)','Me',['Mi','Yo','Mí'],'*me* er objektformen og står foran verbet.');
 c('pers','*___ vemos el sábado.* (Vi ses på lørdag)','Nos',['Nosotros','Nuestro','Se'],'*nos* betyder her «hinanden»: vi ser hinanden.');
 c('pers','Hvilket led er *lo* i *Lo veo*?','Direkte objekt (akkusativ)',['Indirekte objekt (dativ)','Subjekt (nominativ)','Adverbialled'],'*lo, la, los, las* er direkte objekt.');
 c('pers','Hvilket led er *le* i *Le escribo una carta*?','Indirekte objekt (dativ)',['Direkte objekt (akkusativ)','Subjekt (nominativ)','Adverbialled'],'*le* og *les* er modtageren.');
 c('pers','Hvorfor udelader man ofte *yo* i *Hablo español*?','Verbets endelse viser personen',['Fordi yo er uhøfligt','Fordi sætningen er kort','Fordi hablar er uregelmæssigt'],'Subjektspronomenet bruges mest til at fremhæve eller undgå tvivl.');
 c('pers','Hvor står pronomenet ved et bøjet verbum?','Foran verbet',['Efter verbet','Sidst i sætningen','Efter subjektet og verbet'],'*Lo compro*, *Me llama*.');
 f('pers','*¿Dónde están las llaves? No ___ encuentro.*','las','*las llaves* er direkte objekt, hunkøn flertal.');
 f('pers','*A mis padres ___ escribo una carta.*','les','*mis padres* er modtagerne: indirekte objekt i flertal.');
 f('pers','*¿El café? ___ tomo sin azúcar.*','lo','*el café* er direkte objekt, hankøn ental.');
 f('pers','*¿La película? Ya ___ he visto.*','la','*la película* er direkte objekt, hunkøn ental.');

 // ---- Relative pronominer ----
 c('rel','*La chica ___ vive aquí es mi prima.*','que',['cuya','donde','lo que'],'*que* bruges om både personer og ting.');
 c('rel','*El libro ___ leo es interesante.*','que',['qué','quien','cuyo'],'Det relative *que* har ingen accent.');
 c('rel','*La ciudad ___ vivo es pequeña.*','donde',['que','quien','cuya'],'*donde* viser tilbage til et sted.');
 c('rel','*El amigo con ___ viajo es de Chile.*','quien',['donde','cuyo','qué'],'Efter en præposition bruges *quien* om personer.');
 c('rel','*___ quiero es descansar.* (Det, jeg vil, er …)','Lo que',['Que','Quien','Donde'],'*lo que* betyder «det, som» og viser ikke tilbage til et bestemt ord.');
 c('rel','*La casa en ___ vivimos es vieja.*','la que',['el que','quien','lo que'],'Efter en præposition retter artiklen sig efter det ord, der vises tilbage til: *la casa*.');
 c('rel','*El chico ___ madre es médica vive aquí.*','cuya',['cuyo','que','quien'],'*cuyo* betyder «hvis» og retter sig efter det ejede: *madre* er hunkøn.');
 c('rel','*Las personas ___ conocí ayer son simpáticas.*','que',['cuyas','donde','lo que'],'*que* kan også være objekt i ledsætningen.');
 c('rel','Hvad gør et relativt pronomen?','Det viser tilbage til et ord og indleder en ledsætning',['Det stiller et spørgsmål','Det erstatter verbet','Det viser, hvem der ejer noget'],'*el libro que leo*: *que* viser tilbage til *el libro*.');
 c('rel','På dansk kan man sige «bogen, jeg læser». Hvad gælder på spansk?','*que* kan aldrig udelades',['*que* udelades i talesprog','*que* udelades i flertal','*que* udelades efter hankønsord'],'*el libro que leo*: det relative pronomen skal altid stå der.');
 c('rel','Skriver man det relative *que* med accent?','Nej, kun spørgeordet *qué* har accent',['Ja, altid','Kun i flertal'],'*¿Qué lees?* men *el libro que lees*.');
 c('rel','Hvad kalder man det ord, et relativt pronomen viser tilbage til?','Korrelat',['Prædikat','Objekt','Adverbial'],'I *la chica que vive aquí* er *la chica* korrelatet.');
 f('rel','*Tengo un amigo ___ habla cinco idiomas.*','que','*que* viser tilbage til *un amigo*.');
 f('rel','*Es el pueblo ___ nació mi abuelo.*','donde|en el que|en que|en donde|en el cual','*donde* viser tilbage til stedet.');

 // ---- Spørgeord ----
 c('sp','*¿___ te llamas?*','Cómo',['Qué','Cuál','Quién'],'*cómo* spørger om måden: «Hvordan hedder du?»');
 c('sp','*¿___ vives?*','Dónde',['Cuándo','Cuál','Quién'],'*dónde* spørger om stedet.');
 c('sp','*¿___ eres?* (Hvor kommer du fra?)','De dónde',['Dónde','Adónde','Cuándo'],'Præpositionen står foran spørgeordet: *¿De dónde eres?*');
 c('sp','*¿___ años tienes?*','Cuántos',['Cuántas','Cuánto','Cuál'],'*cuánto* bøjes efter substantivet: *años* er hankøn flertal.');
 c('sp','*¿___ cuesta?*','Cuánto',['Cuántos','Cuál','Quién'],'Foran et verbum bøjes *cuánto* ikke.');
 c('sp','*¿___ es tu número de teléfono?*','Cuál',['Qué','Cómo','Quién'],'Foran *ser* spørger *cuál* efter én bestemt blandt flere. *qué* ville spørge efter en definition.');
 c('sp','*¿___ es esto?* (Hvad er det?)','Qué',['Cuál','Quién','Cómo'],'*qué* spørger, hvad noget er.');
 c('sp','*¿___ no vienes?* – *Porque estoy enfermo.*','Por qué',['Porque','Cuándo','Cómo'],'Spørgeordet er i to ord og med accent. Svaret *porque* er i ét ord.');
 c('sp','*¿___ son esos chicos?* (Hvem er de drenge?)','Quiénes',['Quién','Cuánto','Dónde'],'*quién* har en flertalsform: *quiénes*.');
 c('sp','*¿___ es tu cumpleaños?*','Cuándo',['Cuánto','Cuántos','Quién'],'*cuándo* spørger om tidspunktet.');
 c('sp','*¿Con ___ vives?* (Hvem bor du sammen med?)','quién',['qué','cuál','dónde'],'Præpositionen står foran spørgeordet, ikke sidst som på dansk.');
 c('sp','*¿___ de los dos libros prefieres?*','Cuál',['Qué','Cómo','Cuánto'],'*cuál* vælger mellem flere, man kender.');
 c('sp','*No voy ___ estoy cansado.*','porque',['por qué','cuando qué','por cuál'],'*porque* i ét ord og uden accent betyder «fordi».');
 c('sp','Hvad har alle spørgeord på spansk?','Accent',['Stort begyndelsesbogstav','Endelsen -s','En artikel foran'],'*qué, quién, cómo, dónde, cuándo, cuánto, cuál*.');
 c('sp','Hvad kaldes spørgeord med det latinske fagord?','Interrogative ord',['Relative ord','Demonstrative ord','Possessive ord'],'*interrogare* betyder at spørge.');
 f('sp','*¿___ hora es?*','Qué','*¿Qué hora es?*: Hvad er klokken?');
 f('sp','*¿___ hermanos tienes?* (Hvor mange)','Cuántos','*hermanos* er hankøn flertal.');
 f('sp','*¿___ está el baño?* (Hvor)','Dónde','*dónde* spørger om stedet.');

 // ---- Præpositioner ----
 c('prae','*Vivo ___ Madrid.*','en',['a','de','por'],'*en* fortæller, hvor noget er.');
 c('prae','*Voy ___ Madrid.*','a',['en','con','sobre'],'*a* viser retningen hen mod noget.');
 c('prae','*Soy ___ Dinamarca.*','de',['en','a','por'],'*de* viser oprindelse.');
 c('prae','*Veo ___ María.*','a',[NONE,'de','para'],'En bestemt person som direkte objekt får *a* foran sig.');
 c('prae','*Este regalo es ___ ti.*','para',['por','a','en'],'*para* viser modtageren.');
 c('prae','*Gracias ___ tu ayuda.*','por',['para','de','a'],'*por* viser årsagen: tak for.');
 c('prae','*Viajo ___ tren.*','en',['con','a','de'],'Transportmidler har *en*: *en tren, en coche, en avión*.');
 c('prae','*Estudio español ___ trabajar en España.* (for at)','para',['por','a','de'],'*para* + infinitiv viser formålet.');
 c('prae','*Paseamos ___ el parque.* (rundt i)','por',['para','a','de'],'*por* viser bevægelse gennem eller rundt i et sted.');
 c('prae','*Trabajo ___ las ocho ___ las cuatro.*','de … a',['a … de','en … a','por … para'],'Fra … til: *de … a* eller *desde … hasta*.');
 c('prae','*El libro está ___ la mesa.* (på)','sobre',['bajo','entre','sin'],'*sobre* er på eller over, *bajo* er under, *entre* er mellem.');
 c('prae','*café ___ leche* (med mælk)','con',['sin','de','a'],'*con* er med, *sin* er uden.');
 c('prae','*Sueño ___ viajar a Perú.*','con',['de','por','a'],'Verbet har sin egen faste præposition: *soñar con*.');
 c('prae','*Empiezo ___ trabajar a las ocho.*','a',['de','en','con'],'*empezar a* + infinitiv.');
 c('prae','*Acabo ___ llegar.*','de',['a','en','con'],'*acabar de* + infinitiv: lige at have gjort noget.');
 c('prae','*Lo hago ___ ti.* (for din skyld)','por',['para','a','en'],'*por* viser grunden til, at man gør noget.');
 c('prae','*Son las ocho ___ la mañana.*','de',['por','en','a'],'Efter et klokkeslæt hedder det *de la mañana*. Uden klokkeslæt: *por la mañana*.');
 c('prae','*Estoy ___ casa.*','en',['a','por','con'],'*en casa*: hjemme.');
 c('prae','Hvilken form har verbet efter en præposition?','Infinitiv',['Gerundium','Participium','Konjunktiv'],'*antes de comer, sin hablar, para aprender*.');
 c('prae','Hvad står en præposition foran?','Et substantiv, et pronomen eller en infinitiv',['Et bøjet verbum','En konjunktion','En hel hovedsætning'],'Præpositionen og det ord, den styrer, danner et led: *en casa, con ella*.');
 f('prae','*Antes de ___ (salir, jeg), cierro la ventana.*','salir','Efter en præposition står verbet i infinitiv.');

 // ---- Konjunktioner ----
 c('bind','*Quiero ir, ___ no tengo tiempo.*','pero',['porque','o','si'],'*pero* viser en modsætning: men.');
 c('bind','*No es español, ___ mexicano.*','sino',['pero','y','o'],'Efter en nægtelse, der rettes, hedder «men» *sino*.');
 c('bind','*padre ___ hijo* (og)','e',['y','o','u'],'*y* bliver til *e* foran et ord, der begynder med *i-* eller *hi-*.');
 c('bind','*siete ___ ocho* (eller)','u',['o','e','y'],'*o* bliver til *u* foran et ord, der begynder med *o-* eller *ho-*.');
 c('bind','*No voy ___ estoy enfermo.*','porque',['pero','aunque','sino'],'*porque* viser årsagen.');
 c('bind','*___ llueve, salimos.* (Selvom)','Aunque',['Porque','Sino','Pero'],'*aunque* betyder selvom.');
 c('bind','*___ tengo tiempo, voy al cine.* (Hvis)','Si',['Sí','Que','Pero'],'*si* uden accent er «hvis». *sí* med accent er «ja».');
 c('bind','*Creo ___ tiene razón.*','que',['qué','de','como'],'*que* indleder ledsætningen (at) og kan ikke udelades.');
 c('bind','*___ era pequeño, vivía en Aarhus.* (Da)','Cuando',['Cuándo','Sino','Pero'],'Bindeordet *cuando* har ingen accent. Spørgeordet *cuándo* har.');
 c('bind','*Estudia mucho; ___, saca buenas notas.* (derfor)','por eso',['sin embargo','porque','aunque'],'*por eso* viser følgen.');
 c('bind','*Es caro; ___, lo compro.* (alligevel)','sin embargo',['por eso','porque','así que'],'*sin embargo* viser en modsætning.');
 c('bind','Hvad betyder *ni … ni*?','hverken … eller',['både … og','enten … eller','ikke kun … men også'],'*No tengo ni tiempo ni dinero.*');
 c('bind','Hvad betyder *mientras*?','mens',['fordi','selvom','hvis'],'*Mientras ceno, veo la tele.*');
 c('bind','Hvilken konjunktion er sideordnende?','y',['porque','aunque','si'],'Sideordnende konjunktioner binder to ligestillede led sammen: *y, o, pero*.');
 c('bind','Hvilken konjunktion er underordnende?','porque',['y','o','pero'],'Underordnende konjunktioner indleder en ledsætning: *porque, que, si, cuando, aunque*.');
 c('bind','*Te llamo ___ puedas venir.* (for at du kan)','para que',['para','porque','por'],'*para que* + konjunktiv, når de to sætninger har hvert sit subjekt.');
 c('bind','*___ no tenía dinero, me quedé en casa.* (Eftersom)','Como',['Sino','Pero','Que'],'Først i sætningen viser *como* årsagen.');
 f('bind','*Hablo inglés ___ español.* (og)','y','');
 f('bind','*geografía ___ historia* (og)','e','*y* bliver til *e* foran *hi-*.');

 // ---- Nutid ----
 f('nutid','*Yo ___ español.* (hablar)','hablo','1. person ental ender på *-o*.');
 f('nutid','*Nosotros ___ en Vejle.* (vivir)','vivimos','*-ir*-verber har *-imos* i 1. person flertal.');
 f('nutid','*Ellos ___ paella.* (comer)','comen','*-er*-verber har *-en* i 3. person flertal.');
 f('nutid','*Tú ___ mucho.* (trabajar)','trabajas','*-ar*-verber har *-as* i 2. person ental.');
 f('nutid','*Vosotros ___ cartas.* (escribir)','escribís','*-ir*-verber har *-ís* i 2. person flertal.');
 f('nutid','*Usted ___ muy bien.* (cocinar)','cocina','*usted* har verbet i 3. person ental.');
 f('nutid','*Yo ___ dos hermanos.* (tener)','tengo','*tener* er uregelmæssigt i 1. person: *tengo*.');
 f('nutid','*Ella ___ ir al cine.* (querer)','quiere','*e* bliver til *ie* i stammen.');
 f('nutid','*Yo no ___ ir.* (poder)','puedo','*o* bliver til *ue* i stammen.');
 f('nutid','*Nosotros ___ al fútbol.* (jugar)','jugamos','I *nosotros* og *vosotros* skifter stammen ikke.');
 f('nutid','*Tú ___ un café.* (pedir)','pides','*e* bliver til *i* i stammen.');
 f('nutid','*Yo ___ a la escuela.* (ir)','voy','*ir* er helt uregelmæssigt: *voy, vas, va, vamos, vais, van*.');
 f('nutid','*Yo ___ la tarea.* (hacer)','hago','*hacer* er uregelmæssigt i 1. person: *hago*.');
 f('nutid','*Yo no ___ la respuesta.* (saber)','sé','*saber* er uregelmæssigt i 1. person: *sé*, med accent.');
 f('nutid','*Yo ___ a Marta.* (conocer)','conozco','Verber på vokal + *-cer*, som *conocer* og *parecer*, får *-zco* i 1. person.');
 f('nutid','*Ellos ___ a las once.* (dormir)','duermen','*o* bliver til *ue* i stammen.');
 f('nutid','*Yo ___ de casa a las siete.* (salir)','salgo','*salir* er uregelmæssigt i 1. person: *salgo*.');
 f('nutid','*¿Qué ___ tú?* (decir)','dices','*e* bliver til *i*: *digo, dices, dice*.');
 c('nutid','I hvilke personer skifter stammen IKKE i *querer*?','nosotros og vosotros',['yo og tú','él og ellos','Den skifter i alle'],'*queremos* og *queréis* har trykket på endelsen, så stammen bliver, som den er.');
 c('nutid','Hvad sker der med verber som *pensar (pienso)* og *volver (vuelvo)*?','Vokalen i stammen skifter, når trykket ligger på den',['De får et refleksivt pronomen','De får en ekstra endelse','De bøjes kun i ental'],'*e → ie* og *o → ue*. Det kaldes diftongering.');
 c('nutid','Hvilken endelse har 1. person ental i nutid af regelmæssige verber?','-o',['-a','-e','-as'],'*hablo, como, vivo*.');
 c('nutid','Hvad er infinitiv af *hablamos*?','hablar',['hablo','hablando','hablado'],'Infinitiven er verbets grundform og ender på *-ar, -er* eller *-ir*.');

 // ---- Modalverber ----
 c('modal','*Puedo ___.*','nadar',['nado','nadando','nadado'],'Efter et modalverbum står verbet i infinitiv.');
 c('modal','*___ estudiar más.* (Jeg er nødt til at)','Tengo que',['Tengo','Hay','Debo que'],'*tener que* + infinitiv: at være nødt til.');
 c('modal','*___ que reciclar.* (Man skal)','Hay',['Tiene','Debe','Es'],'*hay que* + infinitiv er upersonligt: man skal.');
 c('modal','*¿___ nadar?* (Har du lært at svømme?)','Sabes',['Puedes','Conoces','Tienes'],'*saber* + infinitiv er at kunne noget, man har lært.');
 c('modal','*No ___ salir hoy; estoy enfermo.*','puedo',['sé','hay','debo que'],'*poder* er at kunne, fordi det er muligt eller tilladt.');
 c('modal','*___ ayudar a tus padres.* (Du bør)','Debes',['Debes que','Tienes','Hay'],'*deber* + infinitiv, uden *que*.');
 c('modal','*Quiero ___ agua.*','beber',['bebo','bebiendo','que beber'],'*querer* + infinitiv, når det er den samme person, der vil og gør.');
 c('modal','Hvad betyder *soler* + infinitiv, som i *Suelo levantarme a las siete*?','At pleje at',['At skulle','At ville','At kunne'],'*Suelo levantarme a las siete*: Jeg plejer at stå op klokken syv.');
 c('modal','Hvad er et modalverbum?','Et verbum om nødvendighed, mulighed, vilje eller evne, som følges af en infinitiv',['Et verbum, der altid har et refleksivt pronomen','Et verbum uden subjekt','Et verbum, der kun findes i datid'],'*poder, querer, deber, saber, tener que*.');
 c('modal','Hvad er forskellen på *Tengo que estudiar* og *Hay que estudiar*?','*Tengo que* gælder en bestemt person, *hay que* gælder alle',['Der er ingen forskel','*Hay que* er datid','*Tengo que* er mere høfligt'],'*hay que* har intet subjekt.');
 f('modal','*Nosotros ___ que trabajar mañana.* (tener)','tenemos','*tener que* bøjes som *tener*.');
 f('modal','*Ellos no ___ venir.* (poder)','pueden','*o* bliver til *ue*.');
 f('modal','*¿___ (tú) ir al cine?* (querer)','Quieres','*e* bliver til *ie*.');
 f('modal','*Usted ___ descansar.* (deber)','debe','*usted* har verbet i 3. person ental.');
 f('modal','*Yo ___ hablar tres idiomas.* (saber)','sé','1. person af *saber* er *sé*.');

 // ---- Ser og estar ----
 c('serestar','*Madrid ___ en España.*','está',['es','hay','son'],'Sted: *estar*.');
 c('serestar','*Yo ___ danés.*','soy',['estoy','es','hay'],'Nationalitet: *ser*.');
 c('serestar','*Hoy ___ cansada.* (jeg)','estoy',['soy','es','tengo'],'En tilstand lige nu: *estar*.');
 c('serestar','*Mi madre ___ médica.*','es',['está','hay','tiene'],'Erhverv: *ser*.');
 c('serestar','*La sopa ___ fría.* (lige nu)','está',['es','hay','tiene'],'Sådan er den lige nu: *estar*.');
 c('serestar','*___ las tres.*','Son',['Están','Es','Hay'],'Klokkeslæt: *ser*, i flertal fra klokken to.');
 c('serestar','*La mesa ___ de madera.*','es',['está','hay','tiene'],'Materiale: *ser de*.');
 c('serestar','*___ estudiando.* (Jeg er ved at læse)','Estoy',['Soy','Hay','He'],'*estar* + gerundium: at være i gang med.');
 c('serestar','*La fiesta ___ en mi casa.*','es',['está','están','hay'],'Når noget finder sted (en begivenhed), bruges *ser*.');
 c('serestar','*¿Cómo ___?* (Hvordan har du det?)','estás',['eres','es','hay'],'Hvordan man har det: *estar*.');
 c('serestar','Hvad betyder *Ana es aburrida*?','Ana er kedelig',['Ana keder sig','Ana er træt'],'*ser aburrido* er at være kedelig, *estar aburrido* er at kede sig.');
 c('serestar','Hvad er forskellen på *es listo* og *está listo*?','*es listo*: er klog. *está listo*: er klar',['*es listo*: er klar. *está listo*: er klog','Begge betyder klog'],'Nogle adjektiver skifter betydning med *ser* og *estar*.');
 c('serestar','Hvornår bruger man *ser*?','Identitet, nationalitet, erhverv, faste egenskaber og klokken',['Sted og midlertidig tilstand','Kun i datid','Sammen med gerundium'],'*ser* siger, hvad noget er.');
 c('serestar','Hvornår bruger man *estar*?','Sted, midlertidig tilstand og sammen med gerundium',['Identitet og erhverv','Klokken og datoen','Materiale og oprindelse'],'*estar* siger, hvor noget er, og hvordan det har det.');
 f('serestar','*Nosotros ___ de Dinamarca.* (ser)','somos','*soy, eres, es, somos, sois, son*.');
 f('serestar','*¿Dónde ___ (tú)?* (estar)','estás','*estoy, estás, está, estamos, estáis, están*.');
 f('serestar','*Ellos ___ contentos hoy.* (estar)','están','3. person flertal af *estar*, med accent.');
 f('serestar','*Vosotros ___ estudiantes.* (ser)','sois','2. person flertal af *ser*.');

 // ---- Hay ----
 c('hay','*___ un banco en la plaza.*','Hay',['Está','Es','Están'],'Noget ubestemt findes: *hay*.');
 c('hay','*El banco ___ en la plaza.*','está',['hay','es','son'],'Noget bestemt (*el banco*) er et sted: *estar*.');
 c('hay','*___ muchos turistas en verano.*','Hay',['Están','Son','Han'],'*hay* er den samme form i ental og flertal.');
 c('hay','*Mis libros ___ en la mochila.*','están',['hay','son','es'],'Med ejestedord er det noget bestemt: *estar*.');
 c('hay','*¿___ una farmacia cerca?*','Hay',['Está','Es','Son'],'Man spørger, om der findes en: *hay*.');
 c('hay','*¿Dónde ___ la farmacia?*','está',['hay','es','son'],'Med bestemt artikel spørger man, hvor den er: *estar*.');
 c('hay','*No ___ leche en la nevera.*','hay',['está','es','son'],'Uden artikel: der er ikke noget mælk.');
 c('hay','Hvordan bøjes *hay* i flertal i nutid?','Det bøjes ikke: *hay*',['han','hayan','están'],'*Hay un libro* og *Hay dos libros*.');
 c('hay','Hvad står der typisk efter *hay*?','Ubestemt artikel, talord eller ingen artikel',['Bestemt artikel','Ejestedord','Et egennavn'],'*hay un …, hay tres …, hay leche*.');
 c('hay','Hvad hedder «der var» i uafsluttet datid?','había',['habían','hay','ha'],'Også i datid er formen den samme i ental og flertal.');
 c('hay','Hvad betyder *hay que* + infinitiv?','Man skal',['Der er','Jeg har','Der var'],'*Hay que estudiar*: Man skal læse.');
 c('hay','Hvilket verbum er *hay* en form af?','haber',['hacer','estar','tener'],'*hay* er en særlig form af *haber*.');
 f('hay','*En mi ciudad ___ dos cines.*','hay','Der findes to: *hay*.');
 f('hay','*El cine Rex ___ en el centro.* (estar)','está','En bestemt biograf er et sted: *estar*.');

 // ---- Refleksive verber ----
 f('refl','*Yo ___ levanto a las siete.*','me','1. person ental: *me*.');
 f('refl','*Tú ___ duchas por la mañana.*','te','2. person ental: *te*.');
 f('refl','*Ella ___ llama Carmen.*','se','3. person: *se*.');
 f('refl','*Nosotros ___ acostamos tarde.*','nos','1. person flertal: *nos*.');
 f('refl','*Vosotros ___ laváis las manos.*','os','2. person flertal: *os*.');
 f('refl','*Ellos ___ despiertan temprano.*','se','3. person flertal: *se*.');
 f('refl','*Yo ___ (levantarse) temprano.*','me levanto','Pronomenet står foran det bøjede verbum.');
 f('refl','*Ellos ___ (llamarse) Pablo y Luis.*','se llaman','3. person flertal: *se* + *llaman*.');
 f('refl','*Nosotros ___ (ducharse) después del partido.*','nos duchamos','1. person flertal: *nos* + *duchamos*.');
 c('refl','Hvor står det refleksive pronomen ved et bøjet verbum?','Foran verbet',['Efter verbet','Sidst i sætningen','Hængt på verbet'],'*Me levanto*. Kun ved infinitiv, gerundium og bekræftende imperativ hænges det på.');
 c('refl','*Voy a duchar___.* (jeg)','me',['se','te','mi'],'Pronomenet følger subjektet, også når det hænger på infinitiven.');
 c('refl','*Quiero levantarme* kan også hedde:','Me quiero levantar.',['Quiero me levantar.','Quiero levantar me.','Se quiero levantar.'],'Foran det bøjede verbum eller hængt på infinitiven.');
 c('refl','Hvad er forskellen på *lavar* og *lavarse*?','*lavar*: vaske noget. *lavarse*: vaske sig',['Der er ingen forskel','*lavarse* er datid','*lavarse* er flertal'],'Det refleksive pronomen viser tilbage til subjektet.');
 c('refl','Hvad betyder *Me voy*?','Jeg går min vej',['Jeg går en tur','Jeg skal til','Jeg kommer'],'*ir* er at tage hen, *irse* er at tage af sted.');
 c('refl','Hvad kaldes *me, te, se, nos, os, se* her?','Refleksive pronominer',['Possessive pronominer','Demonstrative pronominer','Relative pronominer'],'Refleksiv betyder tilbagevisende.');
 c('refl','*Me lavo ___ manos.*','las',['mis','mi','los'],'Ved kropsdele bruges den bestemte artikel. *mano* er hunkøn.');

 // ---- Gustar ----
 c('gustar','*Me ___ el chocolate.*','gusta',['gusto','gustan','gustas'],'Det, man kan lide, er ental: *gusta*.');
 c('gustar','*Me ___ los perros.*','gustan',['gusta','gusto','gustamos'],'Det, man kan lide, er flertal: *gustan*.');
 c('gustar','*Nos ___ bailar y cantar.*','gusta',['gustan','gustamos','gustáis'],'Foran infinitiver står *gustar* i ental, også når der er flere.');
 c('gustar','*A María ___ gusta leer.*','le',['la','se','me'],'3. person ental som indirekte objekt: *le*.');
 c('gustar','*A mis amigos ___ encanta el fútbol.*','les',['le','los','se'],'3. person flertal som indirekte objekt: *les*.');
 c('gustar','*A ___ me gusta el cine.*','mí',['yo','me','mi'],'Efter præpositionen *a* hedder det *mí*, med accent.');
 c('gustar','*¿___ gusta la música?* (du)','Te',['Tú','Ti','Tu'],'2. person ental som indirekte objekt: *te*.');
 c('gustar','Hvad er subjektet i *Me gustan las películas*?','las películas',['me','yo','Der er intet subjekt'],'Ordret: Filmene behager mig. Derfor står verbet i flertal.');
 c('gustar','Hvilket led er *me* i *Me gusta el café*?','Indirekte objekt (dativ)',['Subjekt (nominativ)','Direkte objekt (akkusativ)','Adverbialled'],'*me* er den, noget behager.');
 c('gustar','*Me ___ los pies.* (doler)','duelen',['duele','duelo','dolemos'],'*los pies* er subjekt og flertal. *doler* bøjes som *gustar*.');
 c('gustar','*Me ___ la cabeza.* (doler)','duele',['duelen','duelo','dueles'],'*la cabeza* er subjekt og ental.');
 c('gustar','*¿Te ___ la historia?* (interesar)','interesa',['interesas','interesan','intereso'],'*la historia* er subjekt og ental.');
 c('gustar','*A nosotros ___ parece buena idea.*','nos',['nosotros','les','os'],'1. person flertal som indirekte objekt: *nos*.');
 c('gustar','Hvordan siger man «Jeg kan godt lide dig»?','Me gustas.',['Te gusto.','Me gusta tú.','Yo gusto ti.'],'Du er subjektet, så verbet står i 2. person: *gustas*.');
 f('gustar','*Me ___ (encantar) las vacaciones.*','encantan','*las vacaciones* er subjekt og flertal.');
 f('gustar','*A Juan no ___ gusta el pescado.*','le','3. person ental: *le*.');
 f('gustar','*Nos ___ (faltar) dos sillas.*','faltan','*dos sillas* er subjekt og flertal.');

 // ---- Perifraser ----
 c('peri','*Voy ___ estudiar esta tarde.*','a',['de','que','en'],'*ir a* + infinitiv: nær fremtid.');
 c('peri','Hvad betyder *Acabo de comer*?','Jeg har lige spist',['Jeg holder op med at spise','Jeg skal til at spise','Jeg spiser op'],'*acabar de* + infinitiv: lige at have gjort noget.');
 c('peri','Hvad betyder *Estoy leyendo*?','Jeg er ved at læse',['Jeg har læst','Jeg skal læse','Jeg plejer at læse'],'*estar* + gerundium: noget er i gang.');
 c('peri','Hvad betyder *Vamos a cenar*?','Vi skal spise aftensmad',['Vi har spist aftensmad','Vi spiste aftensmad','Vi er ved at spise aftensmad'],'*ir a* + infinitiv: det, der skal ske.');
 c('peri','Hvad betyder *Vuelvo a llamar*?','Jeg ringer igen',['Jeg har lige ringet','Jeg holder op med at ringe','Jeg er ved at ringe'],'*volver a* + infinitiv: at gøre noget igen.');
 c('peri','Hvad betyder *Dejo de fumar*?','Jeg holder op med at ryge',['Jeg begynder at ryge','Jeg ryger igen','Jeg har lige røget'],'*dejar de* + infinitiv: at holde op med.');
 c('peri','Hvad betyder *Empieza a llover*?','Det begynder at regne',['Det holder op med at regne','Det regner igen','Det har lige regnet'],'*empezar a* + infinitiv: at begynde at.');
 c('peri','Hvad betyder *Sigo estudiando*?','Jeg bliver ved med at læse',['Jeg holder op med at læse','Jeg begynder at læse','Jeg har lige læst'],'*seguir* + gerundium: at blive ved med.');
 c('peri','Hvad betyder *Llevo dos años estudiando español*?','Jeg har læst spansk i to år',['Jeg skal læse spansk i to år','Jeg læste spansk for to år siden','Jeg tager til Spanien i to år'],'*llevar* + tid + gerundium: hvor længe noget har stået på.');
 c('peri','Hvad er en perifrase?','To verber, der tilsammen har én betydning: et bøjet verbum + infinitiv, gerundium eller participium',['Et verbum med refleksivt pronomen','En sætning uden verbum','Et verbum i konjunktiv'],'*voy a comer, estoy comiendo, acabo de comer*.');
 f('peri','Gerundium: *hablar* → ___','hablando','*-ar*-verber får *-ando*.');
 f('peri','Gerundium: *comer* → ___','comiendo','*-er*-verber får *-iendo*.');
 f('peri','Gerundium: *vivir* → ___','viviendo','*-ir*-verber får *-iendo*.');
 f('peri','Gerundium: *leer* → ___','leyendo','Mellem to vokaler bliver *i* til *y*.');
 f('peri','Gerundium: *dormir* → ___','durmiendo','*o* bliver til *u* i stammen.');
 f('peri','Gerundium: *decir* → ___','diciendo','*e* bliver til *i* i stammen.');
 f('peri','*Nosotros ___ a viajar a Perú.* (ir)','vamos','*ir a* + infinitiv: *voy, vas, va, vamos, vais, van*.');
 f('peri','*Ella ___ trabajando.* (estar)','está','*estar* + gerundium.');

 // ---- Førnutid ----
 f('perf','*Yo ___ comido.* (haber)','he','*he, has, ha, hemos, habéis, han*.');
 f('perf','*Tú ___ hablado.* (haber)','has','2. person ental af *haber*.');
 f('perf','*Ella ___ vivido en Chile.* (haber)','ha','3. person ental af *haber*.');
 f('perf','*Nosotros ___ trabajado mucho.* (haber)','hemos','1. person flertal af *haber*.');
 f('perf','*Vosotros ___ llegado tarde.* (haber)','habéis','2. person flertal af *haber*.');
 f('perf','*Ellos ___ salido.* (haber)','han','3. person flertal af *haber*.');
 f('perf','Participium: *hablar* → ___','hablado','*-ar*-verber får *-ado*.');
 f('perf','Participium: *comer* → ___','comido','*-er*-verber får *-ido*.');
 f('perf','Participium: *vivir* → ___','vivido','*-ir*-verber får *-ido*.');
 f('perf','Participium: *hacer* → ___','hecho','Uregelmæssigt.');
 f('perf','Participium: *ver* → ___','visto','Uregelmæssigt.');
 f('perf','Participium: *escribir* → ___','escrito','Uregelmæssigt.');
 f('perf','Participium: *decir* → ___','dicho','Uregelmæssigt.');
 f('perf','Participium: *poner* → ___','puesto','Uregelmæssigt.');
 f('perf','Participium: *volver* → ___','vuelto','Uregelmæssigt.');
 f('perf','Participium: *abrir* → ___','abierto','Uregelmæssigt.');
 f('perf','Participium: *romper* → ___','roto','Uregelmæssigt.');
 c('perf','*Ellas han ___.*','llegado',['llegadas','llegada','llegados'],'Efter *haber* bøjes participiet aldrig.');
 c('perf','Hvor står pronomenet i førnutid?','Lo he visto.',['He lo visto.','He visto lo.','He vistolo.'],'Pronomenet står foran *haber*. Intet kan stå mellem *haber* og participiet.');
 c('perf','Hvilket tidsudtryk passer typisk til førnutid?','esta semana',['ayer','el año pasado','en 2010'],'Førnutid bruges om en periode, der ikke er slut endnu: *hoy, esta semana, este año*.');
 c('perf','*Todavía no ___ terminado.* (jeg)','he',['ha','estoy','soy'],'Førnutid dannes altid med *haber*.');
 c('perf','Hvordan dannes førnutid (perfektum)?','*haber* i nutid + participium',['*ser* i nutid + participium','*estar* + gerundium','*tener* + infinitiv'],'*he hablado, has comido*.');

 // ---- Førdatid ----
 f('plusk','*Yo ya ___ comido cuando llegaste.* (haber, førdatid)','había','*había, habías, había, habíamos, habíais, habían*.');
 f('plusk','*Nosotros ___ visto la película antes.* (haber, førdatid)','habíamos','1. person flertal.');
 f('plusk','*Ellos ___ salido cuando llamé.* (haber, førdatid)','habían','3. person flertal.');
 f('plusk','*Tú ___ estado allí antes.* (haber, førdatid)','habías','2. person ental.');
 f('plusk','*Vosotros ya ___ terminado.* (haber, førdatid)','habíais','2. person flertal.');
 f('plusk','*María ___ la carta.* (escribir, førdatid)','había escrito','*había* + det uregelmæssige participium *escrito*.');
 f('plusk','*Los niños ___ los deberes.* (hacer, førdatid)','habían hecho','*habían* + det uregelmæssige participium *hecho*.');
 c('plusk','Hvordan dannes førdatid (pluskvamperfektum)?','*haber* i uafsluttet datid + participium',['*haber* i nutid + participium','*ser* i datid + gerundium','*ir a* + infinitiv'],'*había hablado*.');
 c('plusk','Hvad udtrykker førdatid?','Noget, der var sket før noget andet i fortiden',['Noget, der sker lige nu','Noget, der vil ske','En vane i fortiden'],'Fortiden før fortiden.');
 c('plusk','*Cuando llegué, el tren ya ___.*','había salido',['ha salido','saldrá','sale'],'Toget var kørt, før jeg kom: førdatid.');
 c('plusk','Hvad betyder *había comido*?','havde spist',['har spist','spiste','ville spise'],'Dansk førdatid: havde + kort tillægsform.');
 c('plusk','*Nunca ___ visto algo así antes de ese día.*','había',['he','hay','habiendo'],'Før et tidspunkt i fortiden: førdatid.');

 // ---- Datiderne ----
 f('dat','*Ayer yo ___ con Ana.* (hablar)','hablé','Afsluttet datid, *-ar*: *-é, -aste, -ó, -amos, -asteis, -aron*.');
 f('dat','*Ayer tú ___ paella.* (comer)','comiste','Afsluttet datid, *-er/-ir*: *-í, -iste, -ió, -imos, -isteis, -ieron*.');
 f('dat','*Ella ___ en Lima dos años.* (vivir, afsluttet datid)','vivió','En afgrænset periode, der er slut: afsluttet datid.');
 f('dat','*Anoche nosotros ___ a casa a las diez.* (llegar)','llegamos','I *nosotros* er formen den samme som i nutid for *-ar*-verber.');
 f('dat','*El lunes pasado ellos ___ una carta.* (escribir)','escribieron','3. person flertal i afsluttet datid: *-ieron*.');
 f('dat','*Yo ___ al cine el sábado pasado.* (ir)','fui','*ir* og *ser* har de samme former: *fui, fuiste, fue*.');
 f('dat','*Él ___ los deberes anoche.* (hacer)','hizo','Uregelmæssigt: *hice, hiciste, hizo*.');
 f('dat','*Yo ___ un examen la semana pasada.* (tener)','tuve','Uregelmæssigt: *tuve, tuviste, tuvo*.');
 f('dat','*Ayer ellos ___ en casa tres horas.* (estar)','estuvieron','Uregelmæssigt: *estuve … estuvieron*.');
 f('dat','*¿Qué ___ tú ayer?* (decir)','dijiste','Uregelmæssigt: *dije, dijiste, dijo*.');
 f('dat','*Ayer yo ___ a las seis.* (llegar)','llegué','*g* bliver til *gu* foran *-é*, så lyden bliver den samme.');
 f('dat','*Anoche él ___ ocho horas.* (dormir)','durmió','*o* bliver til *u* i 3. person.');
 f('dat','*De niño, yo ___ al fútbol todos los días.* (jugar)','jugaba','En vane i fortiden: uafsluttet datid, *-aba*.');
 f('dat','*Antes nosotros ___ en Odense.* (vivir)','vivíamos','Sådan var det dengang: uafsluttet datid, *-ía*.');
 f('dat','*Cuando era joven, ella ___ mucho.* (leer)','leía','En vane i fortiden: uafsluttet datid.');
 f('dat','*Mi abuelo ___ médico.* (ser, uafsluttet datid)','era','*ser* er uregelmæssigt: *era, eras, era*.');
 f('dat','*De niños, nosotros ___ a la playa todos los veranos.* (ir)','íbamos','*ir* er uregelmæssigt i uafsluttet datid: *iba … íbamos*.');
 f('dat','*Antes, desde mi ventana, yo ___ el mar cada mañana.* (ver)','veía','*ver* beholder *e*: *veía*.');
 c('dat','*Cuando ___ pequeño, vivía en Aarhus.* (jeg)','era',['fui','soy','seré'],'En beskrivelse af, hvordan det var: uafsluttet datid.');
 c('dat','*Ayer ___ a las siete.* (jeg stod op)','me levanté',['me levantaba','me levanto','me levantaré'],'Én afsluttet handling i går: afsluttet datid.');
 c('dat','*Mientras yo ___, sonó el teléfono.*','cenaba',['cené','ceno','cenaré'],'Det, der var i gang, står i uafsluttet datid.');
 c('dat','*Leía un libro cuando ___ Marta.*','llegó',['llegaba','llega','llegará'],'Det, der pludselig sker, står i afsluttet datid.');
 c('dat','*De pequeña, todos los días ___ al colegio en bici.* (hun)','iba',['fue','va','irá'],'En vane i fortiden: uafsluttet datid.');
 c('dat','*El año pasado ___ a México.* (vi)','fuimos',['íbamos','vamos','iremos'],'Én afsluttet rejse: afsluttet datid.');
 c('dat','*Hacía sol y los pájaros ___.*','cantaban',['cantaron','cantan','cantarán'],'Baggrund og beskrivelse: uafsluttet datid.');
 c('dat','Hvilken datid bruger man om en afsluttet handling på et bestemt tidspunkt?','Afsluttet datid (præteritum)',['Uafsluttet datid (imperfektum)','Førnutid (perfektum)','Førdatid (pluskvamperfektum)'],'*Ayer compré un libro.*');
 c('dat','Hvilken datid bruger man til beskrivelser og vaner i fortiden?','Uafsluttet datid (imperfektum)',['Afsluttet datid (præteritum)','Førnutid (perfektum)','Førdatid (pluskvamperfektum)'],'*Cuando era niño, jugaba mucho.*');
 c('dat','Hvilke tre verber er uregelmæssige i uafsluttet datid?','ser, ir og ver',['tener, estar og hacer','ser, estar og haber','ir, venir og salir'],'*era, iba, veía*. Alle andre er regelmæssige.');
 c('dat','Hvad gælder for *ser* og *ir* i afsluttet datid?','De har de samme former: *fui, fuiste, fue …*',['*ser* hedder *era*, og *ir* hedder *iba*','De findes ikke i afsluttet datid','*ser* hedder *fui*, og *ir* hedder *iba*'],'Sammenhængen viser, hvilket af de to det er.');

 // ---- Fremtid og fortids fremtid ----
 f('fut','*Mañana yo ___ con él.* (hablar, fremtid)','hablaré','Infinitiv + *-é*.');
 f('fut','*Tú ___ en España.* (vivir, fremtid)','vivirás','Infinitiv + *-ás*.');
 f('fut','*Ella ___ a las ocho.* (llegar, fremtid)','llegará','Infinitiv + *-á*.');
 f('fut','*Nosotros ___ más.* (estudiar, fremtid)','estudiaremos','Infinitiv + *-emos*, den eneste form uden accent.');
 f('fut','*Ellos ___ mañana.* (venir, fremtid)','vendrán','Uregelmæssig stamme: *vendr-*.');
 f('fut','*Yo ___ tiempo.* (tener, fremtid)','tendré','Uregelmæssig stamme: *tendr-*.');
 f('fut','*¿Qué ___ (tú)?* (hacer, fremtid)','harás','Uregelmæssig stamme: *har-*.');
 f('fut','*Él no ___ venir.* (poder, fremtid)','podrá','Uregelmæssig stamme: *podr-*.');
 f('fut','*Nosotros ___ a las seis.* (salir, fremtid)','saldremos','Uregelmæssig stamme: *saldr-*.');
 f('fut','*Yo te lo ___.* (decir, fremtid)','diré','Uregelmæssig stamme: *dir-*.');
 f('fut','*Yo ___ un coche.* (comprar, fortids fremtid)','compraría','Infinitiv + *-ía*.');
 f('fut','*Nosotros ___ en la playa.* (vivir, fortids fremtid)','viviríamos','Infinitiv + *-íamos*.');
 f('fut','*¿Qué ___ tú?* (hacer, fortids fremtid)','harías','Samme uregelmæssige stamme som i fremtid: *har-*.');
 f('fut','*Me ___ viajar más.* (gustar, fortids fremtid)','gustaría','*Me gustaría*: Jeg ville gerne.');
 f('fut','*¿___ usted ayudarme?* (poder, fortids fremtid)','Podría','En høflig bøn. Stammen er *podr-*.');
 f('fut','*Ellos ___ frío.* (tener, fortids fremtid)','tendrían','Stammen er *tendr-*.');
 c('fut','Hvad sætter man endelserne på i fremtid (futurum)?','Hele infinitiven',['Stammen uden -ar, -er, -ir','Participiet','Gerundiet'],'*hablar + é → hablaré*.');
 c('fut','Hvilke endelser har fremtid?','-é, -ás, -á, -emos, -éis, -án',['-ía, -ías, -ía, -íamos, -íais, -ían','-o, -as, -a, -amos, -áis, -an','-é, -aste, -ó, -amos, -asteis, -aron'],'De er ens for alle tre bøjninger.');
 c('fut','Hvilke endelser har fortids fremtid (konditionalis)?','-ía, -ías, -ía, -íamos, -íais, -ían',['-é, -ás, -á, -emos, -éis, -án','-aba, -abas, -aba, -ábamos, -abais, -aban','-o, -as, -a, -amos, -áis, -an'],'De sættes på infinitiven, ligesom i fremtid.');
 c('fut','Hvad bruger man fortids fremtid (konditionalis) til?','Høflige ønsker og det, der ville ske under en betingelse',['Vaner i fortiden','Noget, der lige er sket','Ordrer'],'*Me gustaría un café. Yo no lo haría.*');
 c('fut','Hvad udtrykker fremtid i *Serán las diez*?','En formodning: klokken er nok ti',['En ordre','En vane','Noget, der skete i går'],'Fremtid bruges også til at gætte om nutiden.');
 c('fut','*Si tengo tiempo, te ___.*','llamaré',['llamaría','llamé','llamaba'],'En betingelse, der godt kan ske: *si* + nutid, så fremtid.');

 // ---- Imperativ ----
 f('imp','*¡___ más despacio!* (hablar, tú)','Habla','Som 3. person ental i nutid.');
 f('imp','*¡___ la sopa!* (comer, tú)','Come','Som 3. person ental i nutid.');
 f('imp','*¡___ la ventana!* (abrir, tú)','Abre','Som 3. person ental i nutid.');
 f('imp','*¡___ aquí!* (venir, tú)','Ven','Uregelmæssig kort form.');
 f('imp','*¡___ la verdad!* (decir, tú)','Di','Uregelmæssig kort form.');
 f('imp','*¡___ los deberes!* (hacer, tú)','Haz','Uregelmæssig kort form.');
 f('imp','*¡___ la mesa!* (poner, tú)','Pon','Uregelmæssig kort form.');
 f('imp','*¡___ de aquí!* (salir, tú)','Sal','Uregelmæssig kort form.');
 f('imp','*¡___ cuidado!* (tener, tú)','Ten','Uregelmæssig kort form.');
 f('imp','*¡___ a casa!* (ir, tú)','Ve','Uregelmæssig kort form.');
 f('imp','*¡___ bueno!* (ser, tú)','Sé','Uregelmæssig kort form, med accent.');
 f('imp','*¡___, por favor!* (pasar, usted)','Pase','Til *usted* bruges konjunktiv: *-ar* får *-e*.');
 f('imp','*¡No ___ tan rápido!* (hablar, tú)','hables','Nægtende imperativ er konjunktiv: *-ar* får *-es*.');
 f('imp','*¡No ___ eso!* (comer, tú)','comas','Nægtende imperativ er konjunktiv: *-er* får *-as*.');
 f('imp','*¡___ más alto!* (hablar, vosotros)','Hablad','Til *vosotros*: infinitivens *-r* bliver til *-d*.');
 c('imp','Hvilken form ligner bekræftende imperativ til *tú* af regelmæssige verber?','3. person ental i nutid',['2. person ental i nutid','Infinitiv','1. person ental i nutid'],'*habla, come, escribe*.');
 c('imp','Hvilken form bruger man i en nægtende imperativ?','Konjunktiv i nutid',['Infinitiv','Indikativ i nutid','Gerundium'],'*¡No hables! ¡No comas!*');
 c('imp','Hvor står pronomenet ved bekræftende imperativ?','Hængt på verbet: *¡Cómpralo!*',['Foran verbet: *¡Lo compra!*','For sig selv efter verbet: *¡Compra lo!*'],'Og så får verbet ofte en accent, så trykket bliver, hvor det var.');
 c('imp','Hvor står pronomenet ved nægtende imperativ?','Foran verbet: *¡No lo compres!*',['Hængt på verbet: *¡No cómpreslo!*','Sidst: *¡No compres lo!*'],'Ved nægtelse står pronomenet som ved et almindeligt bøjet verbum.');
 c('imp','*¡Levánta___!* (til tú: rejs dig)','te',['se','me','tu'],'Det refleksive pronomen følger personen og hænges på.');
 c('imp','Hvad udtrykker imperativ (bydemåde)?','En opfordring eller en ordre',['Et ønske eller en tvivl','En afsluttet handling','En formodning'],'*¡Ven! ¡Escucha!*');

 // ---- Konjunktiv ----
 f('konj','*Quiero que tú ___ conmigo.* (hablar)','hables','*-ar*-verber får *e*: *hable, hables, hable*.');
 f('konj','*Espero que ella ___ bien.* (comer)','coma','*-er*-verber får *a*: *coma, comas, coma*.');
 f('konj','*Es importante que nosotros ___ aquí.* (vivir)','vivamos','*-ir*-verber får *a*: *vivamos*.');
 f('konj','*Quiero que ___ (tú) feliz.* (ser)','seas','Uregelmæssigt: *sea, seas, sea*.');
 f('konj','*Espero que ___ (ustedes) bien.* (estar)','estén','Uregelmæssigt, med accent: *esté, estés, esté … estén*.');
 f('konj','*Ojalá ___ sol mañana.* (hacer)','haga|hiciera','Fra *hago*: *haga*.');
 f('konj','*No creo que él ___ tiempo.* (tener)','tenga','Fra *tengo*: *tenga*.');
 f('konj','*Quiero que ___ (tú) a mi fiesta.* (venir)','vengas','Fra *vengo*: *venga, vengas*.');
 f('konj','*Es posible que ellos ___ mañana.* (ir)','vayan','Uregelmæssigt: *vaya, vayas, vaya … vayan*.');
 f('konj','*Dudo que ella lo ___.* (saber)','sepa','Uregelmæssigt: *sepa, sepas, sepa*.');
 f('konj','*Cuando ___ (yo) tiempo, te llamaré.* (tener)','tenga','Efter *cuando* om fremtiden står der konjunktiv.');
 f('konj','*Te lo digo para que lo ___ (tú).* (saber)','sepas','Efter *para que* står der altid konjunktiv.');
 f('konj','*Me alegro de que ___ (vosotros) aquí.* (estar)','estéis','Efter en følelse står der konjunktiv.');
 c('konj','*Creo que ___ razón.* (han)','tiene',['tenga','tener','tuviera'],'Efter *creo que* står der indikativ: man fremstiller det som sandt.');
 c('konj','*No creo que ___ razón.* (han)','tenga',['tiene','tener','tendrá'],'Efter *no creo que* står der konjunktiv: man tvivler.');
 c('konj','*Quiero ___ a España.* (jeg vil selv rejse)','viajar',['que viaje','que viajo','viaje'],'Når det er samme subjekt, bruges infinitiv. Konjunktiv kræver et nyt subjekt efter *que*.');
 c('konj','Hvordan danner man konjunktiv i nutid af regelmæssige verber?','Fra 1. person ental i nutid, med «modsat» vokal: -ar får e, -er og -ir får a',['Infinitiv + -é, -ás, -á','Stammen + -aba eller -ía','*haber* + participium'],'*hablo → hable*, *como → coma*, *vivo → viva*.');
 c('konj','Hvad udtrykker konjunktiv typisk?','Ønske, vilje, følelse, tvivl og usikkerhed',['Kendsgerninger','Afsluttede handlinger','Noget, der er i gang'],'Det, der ikke fremstilles som en kendsgerning.');
 c('konj','Efter hvilket udtryk står der konjunktiv?','Es necesario que …',['Es verdad que …','Creo que …','Sé que …'],'Nødvendighed, ønske og vurdering giver konjunktiv. Det, man ved eller tror, giver indikativ.');
 c('konj','Hvad følger der altid efter *ojalá*?','Konjunktiv',['Indikativ','Infinitiv','Imperativ'],'*Ojalá* udtrykker et ønske: gid.');
 c('konj','Hvad kaldes den almindelige måde, som konjunktiv står over for?','Indikativ',['Imperativ','Infinitiv','Participium'],'Indikativ fremstiller noget som en kendsgerning.');
 c('konj','*Busco un piso que ___ balcón.* (jeg ved ikke, om den findes)','tenga',['tiene','tener','tuvo'],'Når det, man leder efter, er ukendt, står der konjunktiv i relativsætningen.');

 // ---- Find ordklassen, leddet og formen ----
 const classes=['Substantiv (navneord)','Adjektiv (tillægsord)','Verbum (udsagnsord)','Adverbium (biord)','Præposition (forholdsord)','Konjunktion (bindeord)','Pronomen (stedord)','Artikel (kendeord)','Numerale (talord)'];
 const klass=(word,right,why)=>{const at=classes.indexOf(right);c('led',`Hvilken ordklasse er ${word}?`,right,[1,3,5].map(step=>classes[(at+step)%classes.length]),why)};
 klass('*rápidamente*','Adverbium (biord)','Det fortæller, hvordan noget sker, og ender på *-mente*.');
 klass('*casa*','Substantiv (navneord)','Det er navnet på en ting og kan få artikel: *la casa*.');
 klass('*bonito*','Adjektiv (tillægsord)','Det beskriver et substantiv: *un pueblo bonito*.');
 klass('*con*','Præposition (forholdsord)','Det står foran et substantiv eller pronomen: *con María*.');
 klass('*porque*','Konjunktion (bindeord)','Det binder to sætninger sammen.');
 klass('*ellos*','Pronomen (stedord)','Det står i stedet for et substantiv eller et navn.');
 klass('*comer*','Verbum (udsagnsord)','Det fortæller, hvad nogen gør, og kan bøjes i tid og person.');
 klass('*las* i *las casas*','Artikel (kendeord)','Det står foran substantivet og viser, at det er bestemt.');
 klass('*tres*','Numerale (talord)','Det er et tal.');
 klass('*muy*','Adverbium (biord)','Det forstærker et adjektiv eller et adverbium: *muy grande*.');
 klass('*pero*','Konjunktion (bindeord)','Det binder to led eller sætninger sammen.');
 klass('*nuestro*','Pronomen (stedord)','Det er et possessivt pronomen (ejestedord).');
 c('led','Hvad er subjektet i *María compra un libro*?','María',['compra','un libro'],'Subjektet er den, der udfører handlingen.');
 c('led','Hvad er verballedet i *María compra un libro*?','compra',['María','un libro'],'Verballedet er det bøjede verbum.');
 c('led','Hvad er det direkte objekt i *María compra un libro*?','un libro',['María','compra'],'Det direkte objekt er det, handlingen går ud over: Hvad køber hun?');
 c('led','Hvad er det indirekte objekt i *Pedro da flores a su madre*?','a su madre',['Pedro','flores','da'],'Det indirekte objekt er modtageren: Hvem giver han blomster til?');
 c('led','Hvad er *grande* i *La casa es grande*?','Subjektsprædikat (omsagnsled til grundled)',['Direkte objekt (genstandsled)','Adverbialled (biled)','Subjekt (grundled)'],'Det står efter *ser* og beskriver subjektet.');
 c('led','Hvad er *hoy* og *en casa* i *Hoy trabajo en casa*?','Adverbialled (biled)',['Direkte objekter (genstandsled)','Subjekter (grundled)','Subjektsprædikater (omsagnsled)'],'De fortæller hvornår og hvor.');
 c('led','Hvor er subjektet i *Hablamos español*?','Det ligger i verbets endelse: vi',['español','Der er intet subjekt','Hablamos er subjekt og objekt'],'På spansk viser endelsen personen, så subjektet behøver ikke stå som et ord.');
 const tenses=['Præsens (nutid)','Perfektum (førnutid)','Præteritum (afsluttet datid)','Imperfektum (uafsluttet datid)','Pluskvamperfektum (førdatid)','Futurum (fremtid)','Konditionalis (fortids fremtid)'];
 const tense=(form,right)=>{const at=tenses.indexOf(right);c('led',`Hvilken tid er *${form}*?`,right,[1,2,4].map(step=>tenses[(at+step)%tenses.length]),`*${form}* er ${right.toLowerCase()}.`)};
 tense('como','Præsens (nutid)');tense('he comido','Perfektum (førnutid)');tense('comí','Præteritum (afsluttet datid)');tense('comía','Imperfektum (uafsluttet datid)');
 tense('había comido','Pluskvamperfektum (førdatid)');tense('comeré','Futurum (fremtid)');tense('comería','Konditionalis (fortids fremtid)');
 const forms=['Infinitiv (navnemåde)','Gerundium','Participium (kort tillægsform)','Imperativ (bydemåde)'];
 const form=(word,right,why)=>c('led',`Hvilken form er ${word}?`,right,forms.filter(one=>one!==right),why);
 form('*comiendo*','Gerundium','Endelsen *-ando* eller *-iendo*: at være i gang med.');
 form('*comido*','Participium (kort tillægsform)','Endelsen *-ado* eller *-ido*: bruges efter *haber*.');
 form('*comer*','Infinitiv (navnemåde)','Grundformen, som står i ordbogen.');
 form('*¡Come!*','Imperativ (bydemåde)','En opfordring til *tú*.');
 c('led','Hvilken person og hvilket tal er *hablamos*?','1. person pluralis (flertal)',['1. person singularis (ental)','3. person pluralis (flertal)','2. person pluralis (flertal)'],'*-mos* er altid «vi».');
 c('led','Hvilken person og hvilket tal er *hablas*?','2. person singularis (ental)',['3. person singularis (ental)','2. person pluralis (flertal)','1. person singularis (ental)'],'*-as* (og *-es*) er «du».');
 c('led','Hvilken person og hvilket tal er *hablan*?','3. person pluralis (flertal)',['3. person singularis (ental)','1. person pluralis (flertal)','2. person pluralis (flertal)'],'*-n* er «de» (og *ustedes*).');
 c('led','Hvilket køn og tal har *las mesas*?','Femininum pluralis (hunkøn flertal)',['Maskulinum pluralis (hankøn flertal)','Femininum singularis (hunkøn ental)','Maskulinum singularis (hankøn ental)'],'*las* og *-as* viser hunkøn flertal.');
 c('led','Hvilket køn og tal har *el coche*?','Maskulinum singularis (hankøn ental)',['Femininum singularis (hunkøn ental)','Maskulinum pluralis (hankøn flertal)','Femininum pluralis (hunkøn flertal)'],'*el* viser hankøn ental.');
 c('led','Hvilken måde står verbet i i *Espero que vengas*?','Konjunktiv (ønskemåde)',['Indikativ (fortællemåde)','Imperativ (bydemåde)','Infinitiv (navnemåde)'],'*vengas* er konjunktiv efter et ønske.');

 // ---- Latinske og danske betegnelser: each term is asked three ways ----
 const TERMS=[
  ['ord','substantiv','navneord','Et ord for en ting, et levende væsen eller et begreb.','casa, perro, amor'],
  ['ord','adjektiv','tillægsord','Et ord, der beskriver et substantiv.','grande, rojo'],
  ['ord','artikel','kendeord','Et lille ord foran substantivet, der viser, om det er bestemt eller ubestemt.','el, la, un, una'],
  ['ord','pronomen','stedord','Et ord, der står i stedet for et substantiv eller et navn.','yo, lo, este'],
  ['ord','verbum','udsagnsord','Et ord, der fortæller, hvad nogen gør, eller hvad der sker.','hablar, comer'],
  ['ord','adverbium','biord','Et ord, der lægger sig til et verbum, et adjektiv eller et andet ord af samme slags.','bien, muy, aquí'],
  ['ord','præposition','forholdsord','Et lille ord, der viser forholdet mellem to led, for eksempel sted, tid eller retning.','en, de, con'],
  ['ord','konjunktion','bindeord','Et ord, der binder ord eller sætninger sammen.','y, pero, porque'],
  ['ord','numerale','talord','Et ord for et antal eller en plads i en rækkefølge.','tres, primero'],
  ['ord','interjektion','udråbsord','Et ord, man udbryder, og som står uden for sætningens led.','¡ay!, ¡hola!'],
  ['boj','singularis','ental','Den form, der bruges om én.','libro'],
  ['boj','pluralis','flertal','Den form, der bruges om flere.','libros'],
  ['boj','maskulinum','hankøn','Det ene af de to køn på spansk. Mange af ordene ender på -o.','el libro'],
  ['boj','femininum','hunkøn','Det ene af de to køn på spansk. Mange af ordene ender på -a.','la casa'],
  ['boj','genus','køn','Den egenskab ved et substantiv, der bestemmer, om det får el eller la.','el / la'],
  ['boj','numerus','tal','Om et ord står i ental eller flertal.','casa / casas'],
  ['boj','kongruens','overensstemmelse','Når ord retter sig efter hinanden i køn, tal eller person.','las casas blancas'],
  ['boj','positiv','grundform (1. grad)','Adjektivets form, når der ikke sammenlignes.','alto'],
  ['boj','komparativ','højere grad (2. grad)','Den form, man sammenligner to med.','más alto'],
  ['boj','superlativ','højeste grad (3. grad)','Den form, der viser, at noget har mest af en egenskab.','el más alto'],
  ['boj','konjugation','verbets bøjning','Verbets bøjning i person, tal, tid og måde.','hablo, hablas, habla'],
  ['tid','infinitiv','navnemåde','Verbets grundform, som står i ordbogen.','hablar'],
  ['tid','præsens','nutid','Tiden for det, der sker nu eller plejer at ske.','hablo'],
  ['tid','perfektum','førnutid','Tiden for noget, der er sket, og som hænger sammen med nu. Den dannes med haber i nutid.','he hablado'],
  ['tid','præteritum','afsluttet datid','Datiden for en handling, der skete og blev afsluttet på et bestemt tidspunkt.','hablé'],
  ['tid','imperfektum','uafsluttet datid','Datiden for beskrivelser, vaner og det, der var i gang.','hablaba'],
  ['tid','pluskvamperfektum','førdatid','Tiden for noget, der var sket før noget andet i fortiden.','había hablado'],
  ['tid','futurum','fremtid','Tiden for det, der vil ske.','hablaré'],
  ['tid','konditionalis','fortids fremtid','Formen for det, der ville ske, og for høflige ønsker.','hablaría'],
  ['tid','imperativ','bydemåde','Den måde, man giver en ordre eller en opfordring i.','¡habla!'],
  ['tid','konjunktiv','ønskemåde','Den måde, der bruges om ønske, tvivl og følelse efter que.','que hable'],
  ['tid','indikativ','fortællemåde','Den almindelige måde, der fremstiller noget som en kendsgerning.','habla'],
  ['tid','participium','kort tillægsform','Den form af verbet, der står efter haber. Den ender på -ado eller -ido.','hablado'],
  ['tid','gerundium','lang tillægsform (-ende)','Den form af verbet, der står efter estar, når noget er i gang. Den ender på -ando eller -iendo.','hablando'],
  ['tid','modus','måde','Fællesnavnet for indikativ, konjunktiv og imperativ.','habla / hable / ¡habla!'],
  ['tid','tempus','tid','Fællesnavnet for nutid, datid og fremtid.','hablo / hablé / hablaré'],
  ['tid','aktiv','handleform','Den form, hvor subjektet selv udfører handlingen.','Ana vende la casa'],
  ['tid','passiv','lideform','Den form, hvor subjektet er den, handlingen går ud over.','La casa es vendida'],
  ['tid','modalverbum','mådesverbum','Et verbum om nødvendighed, mulighed, vilje eller evne, som følges af en infinitiv.','poder, deber, querer'],
  ['tid','perifrase','verbal omskrivning','Et bøjet verbum + infinitiv eller gerundium, der tilsammen har én betydning.','voy a comer'],
  ['led','subjekt','grundled','Det led, der udfører handlingen, og som verbet retter sig efter.','María compra un libro'],
  ['led','verbal','udsagnsled','Det bøjede verbum i sætningen.','María compra un libro'],
  ['led','direkte objekt','genstandsled','Det led, handlingen går direkte ud over.','Compro un libro'],
  ['led','indirekte objekt','hensynsled','Det led, der er modtageren af noget.','Le doy un libro a Juan'],
  ['led','subjektsprædikat','omsagnsled til grundled','Det led, der står efter ser eller estar og beskriver subjektet.','La casa es grande'],
  ['led','adverbial','biled','Et led, der fortæller hvor, hvornår eller hvordan.','Hoy trabajo en casa'],
  ['kas','nominativ','nævnefald','Den form, et pronomen har som subjekt.','yo, tú, él'],
  ['kas','akkusativ','genstandsfald','Den form, et pronomen har som direkte objekt.','me, te, lo, la'],
  ['kas','dativ','hensynsfald','Den form, et pronomen har som indirekte objekt.','me, te, le'],
  ['kas','genitiv','ejefald','Den form, der viser ejerskab. På spansk bruger man de i stedet.','el libro de Ana'],
  ['pro','personligt pronomen','personligt stedord','Et pronomen for den, der taler, den, man taler til, eller den, man taler om.','yo, tú, ella, lo, le'],
  ['pro','possessivt pronomen','ejestedord','Et pronomen, der viser, hvem der ejer noget.','mi, tu, su, nuestro'],
  ['pro','demonstrativt pronomen','påpegende stedord','Et pronomen, der peger på noget tæt på eller langt væk.','este, ese, aquel'],
  ['pro','relativt pronomen','henførende stedord','Et pronomen, der viser tilbage til et ord og indleder en ledsætning.','que, quien, donde'],
  ['pro','interrogativt pronomen','spørgende stedord','Et pronomen, man spørger med.','qué, quién, cuál'],
  ['pro','indefinit pronomen','ubestemt stedord','Et pronomen, der ikke siger præcist, hvem eller hvad der er tale om.','algo, alguien, nadie'],
  ['pro','refleksivt pronomen','tilbagevisende stedord','Et pronomen, der viser tilbage til subjektet i samme sætning.','me, te, se'],
  ['ord','determinant','bestemmelsesord','Fællesnavnet for de ord, der står foran et substantiv og bestemmer det: artikler, påpegende ord og ejestedord.','este libro, mi casa'],
  ['lyd','vokal','selvlyd','En lyd, der kan danne en stavelse alene.','a, e, i, o, u'],
  ['lyd','konsonant','medlyd','En lyd, der skal have en vokal ved siden af sig i en stavelse.','b, d, l, r'],
  ['lyd','diftong','tvelyd','To vokaler, der udtales i samme stavelse.','ue i puedo, ie i tiene'],
  ['lyd','fonetik','lydlære','Læren om, hvordan sprogets lyde udtales.','udtalen af c, g og j'],
  ['lyd','accent','tryktegn','Det tegn over en vokal, der viser, hvor trykket ligger.','café, música'],
  ['lyd','kardinaltal','mængdetal','Et tal, der siger hvor mange.','uno, dos, tres'],
  ['lyd','ordinaltal','ordenstal','Et tal, der viser pladsen i en rækkefølge.','primero, segundo'],
  ['lyd','alfabet','bogstavrække','Sprogets bogstaver i deres faste rækkefølge. Det spanske har 27 med ñ.','a, b, c … ñ … z']];
 // Three wrong answers from the same family of terms, turned by the term's place so each has its own.
 const others=(term,at)=>{const kin=TERMS.filter(one=>one[0]===term[0]&&one!==term),start=TERMS.indexOf(term)%kin.length;return [0,1,2].map(step=>kin[(start+step)%kin.length][at])};
 for(const term of TERMS){
  const [,latin,danish,means,example]=term,why=`**${latin}** = ${danish}. ${means} Fx *${example}*.`;
  c('fag',`Hvad er det danske navn for **${latin}**?`,danish,others(term,2),why);
  c('fag',`Hvad hedder **${danish}** med det latinske fagord?`,latin,others(term,1),why);
  c('fag',`Hvilket fagord er det? ${means}`,latin,others(term,1),why);
 }
})();
