// Bøjningsskemaer i Træning (5.12.2026): hvert grammatikemne på grammatiksiden i Spansk og Engelsk har sit eget faste skema
// (bøjningsskema, bøjningstabel eller oversigt). Skemaet kan stå fast til højre for samtalen, så eleven ikke skal trykke
// på Hjælp ved hver øvelse. Skemaerne står her i koden og laves ikke af en model: de er der med det samme, koster
// intet og er ens hver gang. Hjælp under en øvelse laver stadig sit eget skema til netop den øvelse.
// Nøglerne er emnernes navne præcis som i TRAINING_GRAMMAR i training.js (testen holder dem ens).
// De spanske tider hedder deres danske navne (førnutid, afsluttet datid, konjunktiv …), som i spanish_tenses.py (10.12.2026).
const TS_PERSONS=['yo','tú','él/ella/Ud.','nosotros','vosotros','ellos/-as/Uds.'];
const TS_EN_PERSONS=['I','you','he/she/it','we','you','they'];
// A Markdown table from its head and its columns (each a list of cells), read row by row.
function tsTable(head,...columns){
 const rows=columns[0].map((_,row)=>columns.map(column=>column[row]??''));
 return [head,head.map(()=>'---'),...rows].map(cells=>'| '+cells.join(' | ')+' |').join('\n');
}
// A verb's six forms: the stem, and the endings in bold, since the endings are what is learnt.
function tsForms(stem,endings){return endings.map(ending=>stem+'**'+ending+'**')}
const TS_ENDINGS={
 presAr:['o','as','a','amos','áis','an'],presEr:['o','es','e','emos','éis','en'],presIr:['o','es','e','imos','ís','en'],
 indAr:['é','aste','ó','amos','asteis','aron'],indErIr:['í','iste','ió','imos','isteis','ieron'],
 impAr:['aba','abas','aba','ábamos','abais','aban'],impErIr:['ía','ías','ía','íamos','íais','ían'],
 fut:['é','ás','á','emos','éis','án'],cond:['ía','ías','ía','íamos','íais','ían'],
 subAr:['e','es','e','emos','éis','en'],subErIr:['a','as','a','amos','áis','an'],
 impSub:['ra','ras','ra','ramos','rais','ran']};
const TRAINING_SCHEMES={Spansk:{
'Ser og estar':`${tsTable(['','ser','estar'],TS_PERSONS,['soy','eres','es','somos','sois','son'],['estoy','estás','está','estamos','estáis','están'])}

**Ser:** hvem eller hvad noget er: navn, nationalitet, erhverv, faste egenskaber, klokkeslæt og dato, materiale. *Soy danés. Es médica. Son las tres.*
**Estar:** hvor noget er, og hvordan det har det lige nu: sted, tilstand, humør. *Estoy en casa. Está cansada.*
Hvor en begivenhed finder sted, siges med ser: *La fiesta es en mi casa.*
### Samme ord, ny betydning
| ser | estar |
|---|---|
| ser aburrido (kedelig) | estar aburrido (keder sig) |
| ser listo (klog) | estar listo (klar) |
| ser rico (rig) | estar rico (smager godt) |
| ser malo (ond, dårlig) | estar malo (syg) |`,

'Hay og estar':`| hay | estar |
|---|---|
| der er, der findes | er, befinder sig |
| ubestemt: *un, una, unos, muchos, dos*, intet kendeord | bestemt: *el, la, mi, este*, et navn |
| *Hay un banco en la plaza.* | *El banco está en la plaza.* |
| *Hay muchos parques.* | *Los parques están cerca.* |

hay bøjes ikke i person: *Hay un libro. Hay dos libros.* Det skifter kun tid:
${tsTable(['Tid','hay'],['Nutid','Førnutid','Afsluttet datid','Uafsluttet datid','Fremtid','Fortids fremtid','Konjunktiv'],['hay','ha habido','hubo','había','habrá','habría','haya'])}

estar i nutid: estoy, estás, está, estamos, estáis, están.
**hay que** + infinitiv = man skal: *Hay que estudiar.*`,

'Regelmæssige verber i nutid':`${tsTable(['','hablar','comer','vivir'],TS_PERSONS,tsForms('habl',TS_ENDINGS.presAr),tsForms('com',TS_ENDINGS.presEr),tsForms('viv',TS_ENDINGS.presIr))}

Fjern -ar, -er eller -ir, og sæt endelsen på stammen.
-er og -ir har de samme endelser undtagen i nosotros og vosotros.
Subjektet kan udelades, for endelsen viser personen: *Hablo español.*
Nægtet: no lige foran verbet: *No como carne.*`,

'Uregelmæssige verber i nutid':`### Vokalskift i stammen
Skiftet sker i alle personer undtagen nosotros og vosotros.
${tsTable(['','querer (e→ie)','poder (o→ue)','pedir (e→i)'],TS_PERSONS,['qu**ie**ro','qu**ie**res','qu**ie**re','queremos','queréis','qu**ie**ren'],['p**ue**do','p**ue**des','p**ue**de','podemos','podéis','p**ue**den'],['p**i**do','p**i**des','p**i**de','pedimos','pedís','p**i**den'])}

Ligesom querer: empezar, pensar, preferir, entender, cerrar.
Ligesom poder: dormir, volver, encontrar, costar, jugar (u→ue).
Ligesom pedir: servir, repetir, seguir, vestir.
### Uregelmæssig i yo
${tsTable(['Verbum','yo','Resten'],['hacer','poner','salir','traer','saber','dar','ver','conocer'],['hago','pongo','salgo','traigo','sé','doy','veo','conozco'],['haces, hace …','pones, pone …','sales, sale …','traes, trae …','sabes, sabe …','das, da …','ves, ve …','conoces, conoce …'])}
### Helt uregelmæssige
${tsTable(['','ir','tener','decir'],TS_PERSONS,['voy','vas','va','vamos','vais','van'],['tengo','tienes','tiene','tenemos','tenéis','tienen'],['digo','dices','dice','decimos','decís','dicen'])}

venir bøjes som tener: vengo, vienes, viene, venimos, venís, vienen.
oír: oigo, oyes, oye, oímos, oís, oyen. Ser og estar har deres eget skema.`,

'Refleksive verber':`${tsTable(['','levantarse','vestirse (e→i)'],TS_PERSONS,['**me** levanto','**te** levantas','**se** levanta','**nos** levantamos','**os** levantáis','**se** levantan'],['**me** visto','**te** vistes','**se** viste','**nos** vestimos','**os** vestís','**se** visten'])}

### Pronomenets plads
- Foran det bøjede verbum: *Me levanto a las siete. No se ducha.*
- Hæftet på infinitiv og gerundium, eller foran det hele: *Voy a levantarme / Me voy a levantar.*
- Hæftet på bekræftende imperativ: *¡Levántate!* men *¡No te levantes!*
- I førnutid foran haber: *Me he levantado tarde.*
### Almindelige refleksive verber
llamarse, ducharse, lavarse, acostarse (o→ue), despertarse (e→ie), sentarse (e→ie), divertirse (e→ie), sentirse (e→ie), irse, quedarse.
Nogle skifter betydning: *llamar* (ringe) → *llamarse* (hedde), *ir* (gå) → *irse* (tage af sted), *quedar* (mødes) → *quedarse* (blive).`,

'Gustar og lignende verber':`${tsTable(['Hvem','+ ental eller infinitiv','+ flertal'],['(a mí)','(a ti)','(a él/ella/Ud.)','(a nosotros)','(a vosotros)','(a ellos/-as/Uds.)'],['**me** gusta','**te** gusta','**le** gusta','**nos** gusta','**os** gusta','**les** gusta'],['**me** gustan','**te** gustan','**le** gustan','**nos** gustan','**os** gustan','**les** gustan'])}

Verbet bøjes efter det, man kan lide, ikke efter personen: *Me gusta el fútbol. Me gustan los perros. Nos gusta bailar.*
a + navn eller stedord gør det tydeligt eller fremhæver: *A Ana le gusta leer. A mí me gusta, ¿y a ti?*
Svar: *A mí también. / A mí tampoco.*
Nægtet: *No me gusta el café.*
Fortid: *Me gustó la película. Me gustaron las fotos.*
### Bøjes på samme måde
encantar (elske), interesar, importar, molestar (genere), doler (gøre ondt: *Me duele la cabeza*), parecer (synes: *Me parece bien*), faltar (mangle), quedar (have tilbage), apetecer (have lyst til).`,

'Førnutid':`${tsTable(['','haber','+ participium'],TS_PERSONS,['he','has','ha','hemos','habéis','han'],['hablado','comido','vivido','hablado','comido','vivido'])}

Participium: -ar → ‑**ado** (*hablado*), -er og -ir → ‑**ido** (*comido, vivido*).
Participiet bøjes ikke: *Ellas han llegado.*
haber og participiet står altid sammen; pronomener står foran: *Lo he visto. No me he duchado.*
### Uregelmæssige participier
${tsTable(['Infinitiv','Participium'],['abrir','decir','escribir','hacer','morir','poner','romper','ver','volver','descubrir','resolver'],['abierto','dicho','escrito','hecho','muerto','puesto','roto','visto','vuelto','descubierto','resuelto'])}

Med accent: leer → leído, traer → traído, oír → oído.
### Brug
Noget, der er sket i en tid, som ikke er slut endnu, eller som har betydning nu.
Signalord: hoy, esta mañana, esta semana, este año, ya, todavía no, nunca, alguna vez.
*Hoy he comido paella. ¿Has estado alguna vez en México?*`,

'Afsluttet datid':`${tsTable(['','hablar','comer','vivir'],TS_PERSONS,tsForms('habl',TS_ENDINGS.indAr),tsForms('com',TS_ENDINGS.indErIr),tsForms('viv',TS_ENDINGS.indErIr))}

-er og -ir har de samme endelser. nosotros i -ar og -ir er som i nutid (*hablamos, vivimos*).
### Uregelmæssige
${tsTable(['','ser / ir','tener','hacer'],TS_PERSONS,['fui','fuiste','fue','fuimos','fuisteis','fueron'],['tuve','tuviste','tuvo','tuvimos','tuvisteis','tuvieron'],['hice','hiciste','hizo','hicimos','hicisteis','hicieron'])}

Stærke stammer får endelserne -e, -iste, -o, -imos, -isteis, -ieron uden accent:
${tsTable(['Infinitiv','Stamme','yo'],['estar','poder','poner','querer','saber','venir','decir','traer'],['estuv-','pud-','pus-','quis-','sup-','vin-','dij-','traj-'],['estuve','pude','puse','quise','supe','vine','dije (ellos dijeron)','traje (ellos trajeron)'])}

dar: di, diste, dio, dimos, disteis, dieron. ver: vi, viste, vio, vimos, visteis, vieron.
Stavning i yo: buscar → bus**qué**, llegar → lle**gué**, empezar → empe**cé**. leer → leyó, leyeron.
-ir med vokalskift skifter i 3. person: pedir → pidió, pidieron; dormir → durmió, durmieron.
### Brug
En afsluttet handling på et bestemt tidspunkt i fortiden.
Signalord: ayer, anoche, el año pasado, en 2019, hace dos días, el lunes pasado.
*Ayer fui al cine.*`,

'Uafsluttet datid':`${tsTable(['','hablar','comer','vivir'],TS_PERSONS,tsForms('habl',TS_ENDINGS.impAr),tsForms('com',TS_ENDINGS.impErIr),tsForms('viv',TS_ENDINGS.impErIr))}

### Kun tre uregelmæssige
${tsTable(['','ser','ir','ver'],TS_PERSONS,['era','eras','era','éramos','erais','eran'],['iba','ibas','iba','íbamos','ibais','iban'],['veía','veías','veía','veíamos','veíais','veían'])}

hay → había.
### Brug
Vaner og gentagelser, beskrivelse og baggrund, noget der var i gang, alder og klokkeslæt i fortiden.
Signalord: siempre, todos los días, a menudo, normalmente, antes, de niño, mientras.
*De niño jugaba al fútbol. Eran las ocho y llovía.*`,

'Afsluttet eller uafsluttet datid':`| Afsluttet datid | Uafsluttet datid |
|---|---|
| Afsluttet handling | Baggrund og beskrivelse |
| Én gang eller et bestemt antal gange | Vane og gentagelse |
| Det, der sker | Det, der var i gang |
| *ayer, de repente, el lunes, en 2019* | *siempre, mientras, cada día, de niño* |
| *Ayer comí paella.* | *Siempre comía paella.* |

Afbrydelse: det, der var i gang, står i uafsluttet datid; det, der afbryder, i afsluttet datid. *Cuando leía, sonó el teléfono.*
### Samme verbum i begge tider
${tsTable(['','Afsluttet datid','Uafsluttet datid'],TS_PERSONS,['tuve','tuviste','tuvo','tuvimos','tuvisteis','tuvieron'],['tenía','tenías','tenía','teníamos','teníais','tenían'])}
### Skifter betydning
| Afsluttet datid | Uafsluttet datid |
|---|---|
| conocí (mødte første gang) | conocía (kendte) |
| supe (fik at vide) | sabía (vidste) |`,

'Ir a + infinitiv':`${tsTable(['','ir','+ a + infinitiv'],TS_PERSONS,['voy','vas','va','vamos','vais','van'],['a estudiar','a comer','a salir','a viajar','a ver','a llegar'])}

Kun ir bøjes; infinitivet står uændret.
### Brug
Planer og det, der skal ske snart: *Mañana voy a estudiar. Va a llover.*
Signalord: mañana, esta tarde, la semana que viene, el próximo año, pronto.
Pronomenet hæftes på infinitivet eller står foran ir: *Voy a llamarte / Te voy a llamar.*
I fortiden betyder **iba a** + infinitiv "skulle til at": *Iba a salir cuando llamaste.*
Fremtid bruges mere om forudsigelser og det, der ligger længere ude: *Algún día viajaré a Perú.*`,

'Fremtid':`${tsTable(['','hablar','comer','vivir'],TS_PERSONS,tsForms('hablar',TS_ENDINGS.fut),tsForms('comer',TS_ENDINGS.fut),tsForms('vivir',TS_ENDINGS.fut))}

Endelserne sættes på hele infinitivet og er ens for -ar, -er og -ir.
### Uregelmæssige stammer
${tsTable(['Infinitiv','Stamme','yo'],['tener','poner','salir','venir','poder','saber','haber','querer','hacer','decir'],['tendr-','pondr-','saldr-','vendr-','podr-','sabr-','habr-','querr-','har-','dir-'],['tendré','pondré','saldré','vendré','podré','sabré','habré (hay → habrá)','querré','haré','diré'])}
### Brug
Det, der vil ske, forudsigelser og løfter: *El año que viene terminaré el colegio.*
Formodning om nu: *¿Dónde está Ana? Estará en casa.* (Hun er nok hjemme.)
Signalord: mañana, el año que viene, en el futuro, algún día, dentro de dos años.`,

'Fortids fremtid':`${tsTable(['','hablar','comer','vivir'],TS_PERSONS,tsForms('hablar',TS_ENDINGS.cond),tsForms('comer',TS_ENDINGS.cond),tsForms('vivir',TS_ENDINGS.cond))}

Endelserne sættes på hele infinitivet. På dansk: "ville" + verbum.
Samme uregelmæssige stammer som fremtid: tendría, pondría, saldría, vendría, podría, sabría, habría, querría, haría, diría.
### Brug
- Høflighed: *¿Podrías ayudarme?*
- Ønsker: *Me gustaría viajar a Chile.*
- Råd: *Yo que tú, hablaría con ella. Deberías descansar.*
- Det tænkte, med si + konjunktiv i datid: *Si tuviera dinero, compraría una casa.*
- Fremtid set fra fortiden: *Dijo que vendría.*`,

'Konjunktiv':`### Konjunktiv i nutid
Tag yo-formen i nutid, fjern -o, og byt vokal: -ar får e-endelser, -er og -ir får a-endelser.
${tsTable(['','hablar','comer','vivir'],TS_PERSONS,tsForms('habl',TS_ENDINGS.subAr),tsForms('com',TS_ENDINGS.subErIr),tsForms('viv',TS_ENDINGS.subErIr))}

Uregelmæssig yo-form går igen: tengo → tenga, hago → haga, digo → diga, salgo → salga, pongo → ponga, vengo → venga, conozco → conozca.
Vokalskift som i nutid: quiera … queramos, queráis, quieran; pueda … podamos. -ir skifter også i nosotros og vosotros: pida … pidamos, duerma … durmamos.
Stavning: buscar → busque, llegar → llegue, empezar → empiece.
### Helt uregelmæssige
${tsTable(['','ser','ir','estar'],TS_PERSONS,['sea','seas','sea','seamos','seáis','sean'],['vaya','vayas','vaya','vayamos','vayáis','vayan'],['esté','estés','esté','estemos','estéis','estén'])}

Også: haber → haya, saber → sepa, dar → dé, des, dé, demos, deis, den.
### Hvornår?
Efter que, når den første del udtrykker noget af dette, og efter nogle bindeord:
- ønske eller vilje: *Quiero que vengas. Espero que… Ojalá llueva.*
- følelse: *Me alegro de que estés aquí.*
- tvivl eller nægtet mening: *No creo que sea verdad. Dudo que…*
- et upersonligt udtryk: *Es importante que… Es posible que…*
- formål: *para que* (for at): *Te lo explico para que lo entiendas.*
- fremtid efter cuando: *Cuando llegues, llámame.*
- råd og opfordring: *Te recomiendo que…*

Samme subjekt → infinitiv: *Quiero comer.* Nyt subjekt → que + konjunktiv: *Quiero que comas.*
*Creo que es verdad* (indikativ), men *No creo que sea verdad* (konjunktiv).
### Konjunktiv i datid
Fra 3. person flertal i afsluttet datid: -ron → -ra (*hablaron → hablara, tuvieron → tuviera, fueron → fuera*).
${tsTable(['','hablar','tener'],TS_PERSONS,tsForms('habla',TS_ENDINGS.impSub).map((form,i)=>i===3?'hablá**ramos**':form),tsForms('tuvie',TS_ENDINGS.impSub).map((form,i)=>i===3?'tuvié**ramos**':form))}

Bruges efter de samme udtryk i fortiden (*Quería que vinieras*) og i si-sætninger: *Si tuviera tiempo, viajaría.*`,

'Imperativ':`### Bekræftende
${tsTable(['','hablar','comer','vivir'],['tú','usted','nosotros','vosotros','ustedes'],['habla','hable','hablemos','hablad','hablen'],['come','coma','comamos','comed','coman'],['vive','viva','vivamos','vivid','vivan'])}

- tú = 3. person ental i nutid: *habla*.
- vosotros = infinitivet med -d i stedet for -r: *hablad*.
- usted, ustedes og nosotros = konjunktiv.
### Nægtet: no + konjunktiv
${tsTable(['','hablar','comer','vivir'],['tú','usted','nosotros','vosotros','ustedes'],['no hables','no hable','no hablemos','no habléis','no hablen'],['no comas','no coma','no comamos','no comáis','no coman'],['no vivas','no viva','no vivamos','no viváis','no vivan'])}
### Uregelmæssig tú
${tsTable(['Infinitiv','tú','Nægtet'],['decir','hacer','ir','poner','salir','ser','tener','venir'],['di','haz','ve','pon','sal','sé','ten','ven'],['no digas','no hagas','no vayas','no pongas','no salgas','no seas','no tengas','no vengas'])}
### Pronomener
Hæftes på bekræftende imperativ: *¡Dímelo! ¡Siéntate!* Står foran nægtet: *¡No me lo digas! ¡No te sientes!*
vosotros + os mister -d: *¡Sentaos!* nosotros + nos mister -s: *¡Sentémonos!*`,

'Gerundium (estar + -ando)':`${tsTable(['','estar','+ gerundium'],TS_PERSONS,['estoy','estás','está','estamos','estáis','están'],['hablando','comiendo','viviendo','hablando','comiendo','viviendo'])}

Gerundium: -ar → ‑**ando** (*hablando*), -er og -ir → ‑**iendo** (*comiendo, viviendo*). Gerundiet bøjes ikke.
### Uregelmæssige
${tsTable(['Infinitiv','Gerundium'],['leer','oír','ir','traer','pedir','decir','venir','dormir','sentir','seguir'],['leyendo','oyendo','yendo','trayendo','pidiendo','diciendo','viniendo','durmiendo','sintiendo','siguiendo'])}
### Brug
Noget, der foregår lige nu: *Estoy leyendo.* (Jeg sidder og læser.)
I fortiden: *Estaba comiendo cuando llamaste.*
Pronomenet står foran estar eller hæftes på gerundiet med accent: *Me estoy duchando / Estoy duchándome.*
seguir + gerundium = blive ved med: *Sigue lloviendo.*
llevar + tid + gerundium: *Llevo dos años estudiando español.*
Dansk "at" + verbum er infinitiv, ikke gerundium: *Me gusta leer.*`,

'Køn og tal':`### Køn
| Endelse | Køn | Eksempel |
|---|---|---|
| -o | hankøn | el libro, el chico |
| -a | hunkøn | la casa, la chica |
| -ción, -sión | hunkøn | la canción, la televisión |
| -dad, -tad | hunkøn | la ciudad, la libertad |
| -or | hankøn (oftest) | el color, el amor (men la flor) |
| -ma | hankøn (græske ord) | el problema, el tema, el idioma |

Undtagelser: el día, el mapa, el planeta, el sofá; la mano, la foto, la moto, la radio.
Personer: el/la estudiante, el/la turista (kendeordet viser kønnet); el profesor → la profesora.
### Flertal
| Ental slutter på | Flertal | Eksempel |
|---|---|---|
| vokal | + -s | libro → libros, casa → casas |
| konsonant | + -es | ciudad → ciudades, papel → papeles |
| -z | -ces | lápiz → lápices, vez → veces |
| -ión | -iones | canción → canciones (uden accent) |
| -s, ubetonet | uændret | el lunes → los lunes, la crisis → las crisis |

Blandet køn står i hankøn flertal: *los padres* (forældre), *los hermanos* (søskende).
Kendeord og tillægsord følger navneordet: *las casas blancas*.`,

'Bestemt og ubestemt kendeord':`| | Hankøn | Hunkøn |
|---|---|---|
| Bestemt ental | el | la |
| Bestemt flertal | los | las |
| Ubestemt ental | un | una |
| Ubestemt flertal | unos | unas |

Sammentrækning: a + el = **al** (*Voy al cine*), de + el = **del** (*la casa del profesor*).
Hunkønsord med betonet a- får el i ental: *el agua, el aula*, men *las aguas*.
### Bestemt kendeord, hvor dansk ikke har det
- Generelle udsagn: *Me gusta el café. Los perros son leales.*
- Klokkeslæt: *Son las tres. A las cinco.*
- Ugedage (= på): *El lunes voy al médico. Los sábados juego al fútbol.*
- Titel + navn, når man taler om nogen: *El señor García no está.* (men *Buenos días, señor García*)
- Kropsdele og tøj: *Me duele la cabeza. Me lavo las manos.*
### Intet ubestemt kendeord
- Erhverv og nationalitet efter ser: *Soy estudiante. Es danesa.*
- Foran otro, medio, cien, mil: *otro libro, medio kilo, mil euros.*
- unos/unas = nogle eller cirka: *unos amigos, unos veinte euros.*`,

'Tillægsord: bøjning og plads':`${tsTable(['Grundform','Hunkøn','Flertal'],['alto','grande','azul','feliz','español','trabajador'],['alta','grande','azul','feliz','española','trabajadora'],['altos / altas','grandes','azules','felices','españoles / españolas','trabajadores / trabajadoras'])}

Tillægsordet bøjes i køn og tal efter navneordet.
-e og de fleste på konsonant er ens i begge køn. Nationalitet og -or får -a i hunkøn.
Blandet køn står i hankøn flertal: *El chico y la chica son altos.*
### Plads
- Normalt efter navneordet: *una casa blanca, un libro interesante.*
- Foran: mængde og rækkefølge: *mucho tiempo, poca gente, otro día, el primer día.*
- Forkortes foran hankøn ental: bueno → buen, malo → mal, primero → primer, tercero → tercer, alguno → algún, ninguno → ningún. grande → gran foran begge køn.
### Betydningen kan skifte
| Foran | Efter |
|---|---|
| un gran hombre (betydningsfuld) | un hombre grande (stor af størrelse) |
| un viejo amigo (gammel ven) | un amigo viejo (ældre ven) |
| un pobre chico (stakkels) | un chico pobre (fattig) |`,

'Gradbøjning og sammenligning':`| Betydning | Mønster | Eksempel |
|---|---|---|
| mere … end | más + tillægsord + que | *Ana es más alta que Juan.* |
| mindre … end | menos + tillægsord + que | *Es menos caro que el otro.* |
| lige så … som | tan + tillægsord + como | *Es tan alto como su padre.* |
| lige så meget/mange som | tanto/-a/-os/-as + navneord + como | *Tengo tantos libros como tú.* |
| mest | el/la/los/las + más + tillægsord + de | *Es la ciudad más grande de España.* |

Efter superlativ står de (ikke en): *el mejor de la clase*. Med tal: más de: *más de diez personas*.
Med verber: *Trabaja más que yo. Estudia tanto como tú.*
### Uregelmæssige
${tsTable(['Grundform','Komparativ','Superlativ'],['bueno','malo','grande (alder)','pequeño (alder)'],['mejor','peor','mayor','menor'],['el/la mejor','el/la peor','el/la mayor','el/la menor'])}

Biord: bien → mejor, mal → peor: *Canta mejor que yo.*
Om størrelse siges *más grande* og *más pequeño*.
### -ísimo (meget)
Fjern en slutvokal, og sæt -ísimo/-a/-os/-as på: alto → altísimo, guapa → guapísima. Ender ordet på konsonant, sættes det bare på: fácil → facilísimo.
Stavning: rico → riquísimo, largo → larguísimo, feliz → felicísimo.`,

'Por og para':`| Por | Para |
|---|---|
| Årsag: *Lo hago por ti.* | Formål: *Estudio para aprender.* |
| Gennem, rundt i: *Paseo por el parque.* | Retning, mål: *Salgo para Madrid.* |
| Tidsrum: *por la mañana* | Frist: *para el lunes* |
| Pris, bytte: *Lo compré por diez euros.* | Modtager: *Es para ti.* |
| Middel: *por teléfono, por correo* | Mening: *Para mí, es fácil.* |
| Passiv: *escrito por Cervantes* | Sammenligning: *Habla bien para su edad.* |
| Pr.: *cien kilómetros por hora* | Brug: *una taza para café* |

Tommelfingerregel: por ser tilbage (årsag, vej), para peger frem (mål, formål).
### Faste udtryk med por
por favor, por eso (derfor), por fin (endelig), por ejemplo, por supuesto (selvfølgelig), por lo menos (i det mindste), por primera vez, por ciento.`,

'Forholdsord (a, en, de, con)':`| Ord | Brug | Eksempel |
|---|---|---|
| a | retning, til | *Voy a Madrid.* |
| a | klokkeslæt | *a las tres* |
| a | en person som objekt | *Veo a María.* |
| a | modtager | *Doy el libro a Juan.* |
| en | sted: i, på | *Estoy en casa.* |
| en | transport | *en tren, en coche* (men *a pie*) |
| en | måned, år, årstid | *en mayo, en 2025, en verano* |
| de | fra, oprindelse | *Soy de Dinamarca.* |
| de | ejer | *el libro de Ana* |
| de | materiale, slags | *una mesa de madera, un libro de historia* |
| de … a | fra … til | *de nueve a cinco* |
| con | sammen med, med | *con mis amigos, con un cuchillo* |

Sammentrækning: a + el = al, de + el = del.
con + mí/ti = conmigo, contigo.
Ugedage og datoer står uden forholdsord: *el lunes, el 5 de mayo*.
Verber med fast forholdsord: empezar a, aprender a, pensar en, depender de, acordarse de, soñar con, casarse con.`,

'Ejestedord':`### Foran navneordet
${tsTable(['','Ental','Flertal'],TS_PERSONS,['mi','tu','su','nuestro/-a','vuestro/-a','su'],['mis','tus','sus','nuestros/-as','vuestros/-as','sus'])}

Ejestedordet bøjes efter det, der ejes, ikke efter ejeren: *nuestra casa, nuestros amigos, sus libros*.
su/sus kan betyde hans, hendes, dens, deres og Deres. Gør det tydeligt med de: *el coche de él, el coche de ella*.
### Efter navneordet eller alene
${tsTable(['','Hankøn','Hunkøn'],TS_PERSONS,['mío/-os','tuyo/-os','suyo/-os','nuestro/-os','vuestro/-os','suyo/-os'],['mía/-as','tuya/-as','suya/-as','nuestra/-as','vuestra/-as','suya/-as'])}

*un amigo mío* (en af mine venner), *Es mío.* (Den er min.), *Tu casa es grande; la mía es pequeña.*
Accent: tu (din), tú (du); mi (min), mí (mig efter forholdsord).`,

'Personlige stedord (lo, la, le, se)':`${tsTable(['Subjekt','Direkte objekt','Indirekte objekt'],['yo','tú','él','ella','usted','nosotros','vosotros','ellos','ellas','ustedes'],['me','te','lo','la','lo / la','nos','os','los','las','los / las'],['me','te','le','le','le','nos','os','les','les','les'])}

- Direkte objekt, hvem eller hvad: *Veo el libro → Lo veo. Llamo a Ana → La llamo.*
- Indirekte objekt, til eller for hvem: *Doy un regalo a Ana → Le doy un regalo.*
### Plads
- Foran det bøjede verbum: *Lo compro. No la conozco.*
- Hæftet på infinitiv, gerundium og bekræftende imperativ: *Quiero verlo. Estoy leyéndolo. ¡Cómpralo!*
- Indirekte før direkte: *Me lo das.* (Du giver mig den.)
- le og les bliver til **se** foran lo, la, los, las: *Le doy el libro → Se lo doy.*
### se
- refleksivt: *Se lava.* (vasker sig)
- i stedet for le/les: *Se lo explico.*
- man: *Aquí se habla español. Se venden pisos.*

Efter forholdsord: mí, ti, él, ella, usted, nosotros …: *para mí, con él*. Med con: conmigo, contigo.
I Spanien siges ofte le om en mand som direkte objekt: *Le veo.*`,

'Spørgeord':`| Spansk | Dansk | Eksempel |
|---|---|---|
| ¿qué? | hvad, hvilken | *¿Qué haces? ¿Qué libro?* |
| ¿quién?, ¿quiénes? | hvem | *¿Quién es?* |
| ¿cuál?, ¿cuáles? | hvilken (af flere) | *¿Cuál prefieres?* |
| ¿dónde? | hvor | *¿Dónde vives?* |
| ¿adónde? | hvorhen | *¿Adónde vas?* |
| ¿de dónde? | hvorfra | *¿De dónde eres?* |
| ¿cuándo? | hvornår | *¿Cuándo llegas?* |
| ¿cómo? | hvordan | *¿Cómo estás?* |
| ¿cuánto/-a? | hvor meget | *¿Cuánto cuesta?* |
| ¿cuántos/-as? | hvor mange | *¿Cuántas hermanas tienes?* |
| ¿por qué? | hvorfor | *¿Por qué no vienes?* |
| ¿para qué? | hvad … til | *¿Para qué sirve?* |

- Spørgeord har altid accent, også i indirekte spørgsmål: *No sé dónde vive.*
- Et spørgsmål begynder med ¿ og slutter med ?.
- Forholdsordet står foran spørgeordet: *¿Con quién hablas? ¿De qué hablas?*
- ¿Qué es…? spørger efter en forklaring, ¿Cuál es…? efter én af flere: *¿Cuál es tu número?*
- Verbet står før subjektet efter et spørgeord: *¿Dónde trabaja tu madre?*
- porque (fordi) er ét ord uden accent; por qué (hvorfor) er to ord med accent.`,

'Nægtelser (no, nunca, nada, nadie)':`| Bekræftende | Nægtende | Dansk |
|---|---|---|
| algo | nada | noget / ingenting |
| alguien | nadie | nogen / ingen (person) |
| alguno (algún) | ninguno (ningún) | nogen / ingen af dem |
| siempre | nunca, jamás | altid / aldrig |
| también | tampoco | også / heller ikke |
| o … o | ni … ni | enten … eller / hverken … eller |
| ya | todavía no | allerede / endnu ikke |
| todavía | ya no | stadig / ikke længere |

- no står lige foran verbet og foran objektpronomener: *No hablo francés. No lo sé.*
- Dobbelt nægtelse er korrekt: *No veo a nadie. No hago nada. No viene nunca.*
- Står nægtelsesordet foran verbet, falder no bort: *Nadie viene. Nunca como carne.*
- ninguno står i ental og bøjes i køn: *No tengo ningún libro. Ninguna amiga vino.*
- nadie og alguien som objekt får a: *No conozco a nadie.*
- Svar: *No me gusta. A mí tampoco.*`,

'Ordstilling':`| Sætning | Mønster | Eksempel |
|---|---|---|
| Fortællende | (subjekt) + verbum + objekt | *(Yo) compro pan.* |
| Nægtet | no + (pronomen) + verbum | *No lo compro.* |
| Ja/nej-spørgsmål | som fortællende, eller verbum før subjekt | *¿Ana compra pan? ¿Compra Ana pan?* |
| Med spørgeord | spørgeord + verbum + subjekt | *¿Qué compra Ana?* |
| Med pronomener | pronomen + bøjet verbum | *Te lo doy mañana.* |
| Navneord og tillægsord | navneord + tillægsord | *una casa grande* |

- Subjektet kan udelades, når verbets endelse viser personen: *Vivo en Aarhus.*
- Ingen omvendt ordstilling efter tid eller sted som på dansk: *Mañana voy a Madrid.* (I morgen tager jeg til Madrid.)
- Biord står ofte efter verbet: *Hablas muy bien español.* De kan stå først, uden at verbet flytter: *Siempre llega tarde.*
- haber og participiet står sammen: *Ya he comido.*
- Ledsætninger har samme orden: *Creo que Ana viene mañana.*`,

'Bindeord (porque, aunque, sin embargo)':`| Spansk | Dansk | Bemærk |
|---|---|---|
| y (e) | og | e foran i- og hi-: *padre e hijo* |
| o (u) | eller | u foran o- og ho-: *siete u ocho* |
| pero | men | |
| sino | men derimod | efter nægtelse: *No es rojo sino azul.* |
| porque | fordi | svar på *¿Por qué?* |
| como | da, fordi | først i sætningen: *Como llueve, me quedo.* |
| aunque | selvom | + indikativ om fakta, + konjunktiv om det mulige |
| sin embargo | dog, alligevel | ny sætning: *…; sin embargo, …* |
| además | desuden | |
| por eso | derfor | *Llovía; por eso me quedé.* |
| así que | så (derfor) | |
| mientras | mens | |
| cuando | når, da | + konjunktiv om fremtid |
| si | hvis, om | aldrig med konjunktiv i nutid |
| para que | for at | + konjunktiv |
| es decir | det vil sige | |
| en cambio | derimod | |
| por lo tanto | derfor, altså | formelt |

Til tekster: primero, luego, después, al final, por un lado … por otro lado, en conclusión.`,

'Relative stedord (que, quien, donde)':`| Ord | Bruges om | Eksempel |
|---|---|---|
| que | personer og ting (mest brugt) | *El libro que leo. La chica que vive aquí.* |
| quien, quienes | personer efter forholdsord | *La mujer con quien hablé.* |
| el/la/los/las que | efter forholdsord | *La casa en la que vivo.* |
| lo que | det, som; hvad | *Lo que dices es verdad.* |
| donde | sted | *La ciudad donde nací.* |
| cuyo/-a/-os/-as | hvis (bøjes efter det ejede) | *El chico cuya madre es médica.* |

- que kan aldrig udelades, som "som" kan på dansk: *el libro que compré* (bogen, jeg købte).
- Forholdsordet står foran det relative stedord: *el chico con el que salgo* (drengen, jeg kommer sammen med).
- Relative stedord har ingen accent (que, donde, cuando); spørgeord har (qué, dónde, cuándo).
- Om noget ukendt står den relative sætning i konjunktiv: *Busco un piso que tenga balcón.*`},
Engelsk:{
'Present simple og present continuous':`${tsTable(['','Present simple','Present continuous'],TS_EN_PERSONS,['work','work','work**s**','work','work','work'],['am working','are working','is working','are working','are working','are working'])}

**Present simple:** vaner, faste forhold og fakta. *She works in a bank. Water boils at 100 degrees.*
Signalord: always, usually, often, sometimes, never, every day.
**Present continuous:** noget, der sker lige nu eller i en periode omkring nu, og aftaler. *I am reading. We are meeting at six.*
Signalord: now, right now, at the moment, today, this week.
### Nægtelse og spørgsmål
| | Present simple | Present continuous |
|---|---|---|
| Nægtet | *She doesn't work.* | *She isn't working.* |
| Spørgsmål | *Does she work?* | *Is she working?* |

Stavning: -es efter s, sh, ch, x, o (*watches, goes*); konsonant + y → -ies (*studies*). -ing: *make → making, sit → sitting, lie → lying*.
Står næsten aldrig i -ing: know, like, love, want, need, believe, understand, belong. *I know* (ikke *I am knowing*).`,

'Past simple og present perfect':`${tsTable(['','Past simple','Present perfect'],TS_EN_PERSONS,['worked','worked','worked','worked','worked','worked'],['have worked','have worked','**has** worked','have worked','have worked','have worked'])}

**Past simple:** afsluttet på et bestemt tidspunkt i fortiden. *I saw the film yesterday.*
Signalord: yesterday, last week, in 2019, two days ago.
**Present perfect:** forbindelse til nu, når tidspunktet ikke nævnes, erfaringer, og noget der stadig varer. *I have seen the film. She has lived here since 2020.*
Signalord: ever, never, already, yet, just, so far, since, for.
Aldrig present perfect med et tidspunkt i fortiden: *I saw him yesterday* (ikke *have seen*).
**since** + tidspunkt (*since Monday*), **for** + tidsrum (*for three years*). "Har boet her i tre år" = *have lived here for three years*.
### Nægtelse og spørgsmål
| | Past simple | Present perfect |
|---|---|---|
| Nægtet | *I didn't work.* | *I haven't worked.* |
| Spørgsmål | *Did you work?* | *Have you worked?* |

Efter didn't og did står grundformen: *I didn't go* (ikke *didn't went*). Uregelmæssige former: se skemaet Uregelmæssige verber.`,

'Uregelmæssige verber':`${tsTable(['Grundform','Past simple','Past participle'],
['be','become','begin','break','bring','buy','choose','come','do','drink','drive','eat','fall','feel','find','fly','forget','get','give','go','have','hear','keep','know','leave','lose','make','meet','pay','put','read','run','say','see','sell','send','sit','speak','spend','stand','take','teach','tell','think','understand','win','write'],
['was / were','became','began','broke','brought','bought','chose','came','did','drank','drove','ate','fell','felt','found','flew','forgot','got','gave','went','had','heard','kept','knew','left','lost','made','met','paid','put','read','ran','said','saw','sold','sent','sat','spoke','spent','stood','took','taught','told','thought','understood','won','wrote'],
['been','become','begun','broken','brought','bought','chosen','come','done','drunk','driven','eaten','fallen','felt','found','flown','forgotten','got','given','gone','had','heard','kept','known','left','lost','made','met','paid','put','read','run','said','seen','sold','sent','sat','spoken','spent','stood','taken','taught','told','thought','understood','won','written'])}

Past simple bruges alene: *I went home.*
Past participle bruges i present perfect (*I have gone*), past perfect (*I had gone*) og passiv (*It was written*).
Ens i alle tre former: cut, hit, hurt, let, put, set, cost, shut.
read udtales "red" i past simple og past participle. got hedder ofte gotten på amerikansk.`,

'Fremtid (will, going to)':`${tsTable(['','will','be going to'],TS_EN_PERSONS,['will work','will work','will work','will work','will work','will work'],['am going to work','are going to work','is going to work','are going to work','are going to work','are going to work'])}

| Form | Brug | Eksempel |
|---|---|---|
| will + grundform | forudsigelse, beslutning lige nu, løfte, tilbud | *It will rain tomorrow. I'll help you.* |
| be going to + grundform | plan, noget man kan se komme | *I'm going to study law. Look at the clouds, it's going to rain.* |
| present continuous | aftale med tid og sted | *We're meeting at six.* |
| present simple | køreplaner og skemaer | *The train leaves at 8.15.* |

Nægtet: won't (= will not) og *I'm not going to*.
Efter when, if, as soon as, before, after og until står present simple, ikke will: *When I get home, I'll call you.*
shall bruges i spørgsmål med I og we: *Shall we go?*`,

'Passiv':`be + past participle. Tiden ses på be.
| Tid | Aktiv | Passiv |
|---|---|---|
| Present simple | *They build houses.* | *Houses are built.* |
| Present continuous | *They are building a house.* | *A house is being built.* |
| Past simple | *They built the house.* | *The house was built.* |
| Present perfect | *They have built a house.* | *A house has been built.* |
| will | *They will build a house.* | *A house will be built.* |
| Modalverbum | *They can build a house.* | *A house can be built.* |

Den, der gør det, står efter by: *The book was written by George Orwell.*
Passiv bruges, når handlingen er vigtigere end hvem der gør den, og i formelle tekster og rapporter.
Dansk "bygges" eller "bliver bygget" = *is built*; "blev bygget" = *was built*.
I talesprog også get: *He got arrested.*`,

'Modalverber':`| Modalverbum | Betydning | Eksempel |
|---|---|---|
| can | kan: evne, mulighed, lov | *I can swim. Can I go?* |
| could | kunne: fortid, høflighed, mulighed | *I could swim at five. Could you help me?* |
| may | må gerne; kan måske | *May I come in? It may rain.* |
| might | kan måske (mindre sikkert) | *It might rain later.* |
| must | skal (man selv mener det); må (logisk) | *I must go. She must be tired.* |
| have to | skal (det bestemmes udefra) | *I have to wear a uniform.* |
| should, ought to | bør | *You should rest.* |
| would | ville: høflighed, det tænkte | *Would you like some tea?* |
| will | vil: fremtid, vilje | *I will help you.* |
| shall | skal: forslag med I og we | *Shall we go?* |

- Grundform uden to efter modalverbet: *She can swim* (ikke *can to swim*).
- Intet -s i 3. person: *He must go.*
- Nægtelse og spørgsmål uden do: *I can't. Can you?*
- mustn't = må ikke; don't have to = behøver ikke: *You mustn't smoke here. You don't have to come.*
- I andre tider bruges en erstatning: can → was able to / will be able to, must → had to: *I had to leave early.*`,

'If-sætninger':`| Type | Mønster | Eksempel |
|---|---|---|
| 0: altid sandt | if + present, present | *If you heat ice, it melts.* |
| 1: muligt | if + present, will + grundform | *If it rains, I will stay at home.* |
| 2: tænkt, nu | if + past, would + grundform | *If I had money, I would travel.* |
| 3: tænkt, fortid | if + past perfect, would have + past participle | *If I had studied, I would have passed.* |

- Normalt aldrig will eller would i selve if-sætningen: *If it rains…* (ikke *If it will rain*). Undtagelse: høflige anmodninger som *If you would wait a moment…*
- I type 2 bruges were ofte i alle personer: *If I were you, I would ask her.*
- Komma, når if-sætningen står først: *If it rains, we'll stay.* Men *We'll stay if it rains.*
- unless = medmindre (= if not): *Unless you hurry, you'll be late.*
- Past perfect er had + past participle: *had studied, had gone*.`,

'Indirekte tale':`Står det indledende verbum i fortid (said, told, asked), rykker tiden et skridt tilbage.
| Direkte tale | Indirekte tale |
|---|---|
| *"I work here."* | *She said (that) she worked there.* |
| *"I am working."* | *She said she was working.* |
| *"I worked." / "I have worked."* | *She said she had worked.* |
| *"I will come."* | *She said she would come.* |
| *"I can come."* | *She said she could come.* |
| *"I must go."* | *She said she had to go.* |
### Ord, der skifter
${tsTable(['Direkte','Indirekte'],['now','today','yesterday','tomorrow','here','this','ago'],['then','that day','the day before','the next day','there','that','before'])}
### Spørgsmål og ordrer
- Spørgsmål får almindelig ordstilling og intet do: *"Where do you live?" → He asked where I lived.*
- Ja/nej-spørgsmål med if eller whether: *She asked if I was tired.*
- Ordrer med told/asked + to + grundform: *"Close the door." → He told me to close the door.*
- say + det sagte, tell + en person: *She said that… / She told me that…*`,

'Ental og flertal':`| Ental | Flertal | Regel |
|---|---|---|
| book | books | + -s |
| bus, box, church, wish | buses, boxes, churches, wishes | + -es efter s, x, ch, sh |
| potato, tomato | potatoes, tomatoes | + -es efter nogle på -o (men photos, pianos) |
| city, baby | cities, babies | konsonant + y → -ies |
| day, boy | days, boys | vokal + y → -s |
| knife, wife, leaf | knives, wives, leaves | -f og -fe → -ves (nogle ord) |
### Uregelmæssige
${tsTable(['Ental','Flertal'],['man','woman','child','person','foot','tooth','mouse','sheep, fish, deer'],['men','women','children','people','feet','teeth','mice','sheep, fish, deer'])}
### Utællelige
Intet flertal og intet a: information, advice, news, furniture, money, homework, luggage, knowledge, research, equipment.
*The news is good. She gave me some advice.* Et enkelt: *a piece of advice*.
På dansk siger man "informationer, råd, nyheder" i flertal; på engelsk er de utællelige.
### Altid flertal
trousers, jeans, scissors, glasses, people, the police: *My jeans are new. The police are coming.*`,

'Kendeord (a, an, the)':`| Kendeord | Brug | Eksempel |
|---|---|---|
| a | foran konsonantlyd | *a book, a university, a European* |
| an | foran vokallyd | *an apple, an hour, an MP* |
| the | bestemt: kendt eller nævnt før | *the book I bought* |

Det er lyden, der bestemmer, ikke bogstavet: *an hour* (stumt h), *a university* (udtales "ju").
### a, hvor dansk ikke har noget
- Erhverv: *She is a doctor.* (Hun er læge.)
- *What a nice day! half an hour, twice a week.*
### Intet kendeord, hvor dansk har det
- Generelt om flertal og utællelige: *Dogs are loyal. Life is short. I like music.*
- Steder som institution: *go to school, at work, go to bed.*
- Måltider, sprog og fag: *have breakfast, speak English, study history.*
- De fleste lande og byer: *Denmark, London* (men *the USA, the UK, the Netherlands*).
### the
- Noget, der kun findes én af: *the sun, the internet.*
- the + tillægsord om en gruppe: *the rich, the elderly.*
- Verdenshave og floder: *the Atlantic, the Thames.*`,

'Tillægsord og biord (-ly)':`| Tillægsord | Biord | Regel |
|---|---|---|
| quick | quickly | + -ly |
| careful | carefully | + -ly |
| easy | easily | -y → -ily |
| possible | possibly | -le → -ly |
| basic | basically | -ic → -ically |
| good | well | uregelmæssig |
| fast, hard, late, early | fast, hard, late, early | samme form |

- Tillægsord beskriver et navneord: *a careful driver.* De står også efter be, seem, look, feel, sound, taste, smell og become: *She looks happy. The soup tastes good.*
- Biord beskriver et verbum, et tillægsord eller et andet biord: *She drives carefully. It's really good. He speaks very quickly.*
- På dansk er formen ofte den samme (hun kører forsigtigt); på engelsk skal biordet have -ly.
- hardly = næsten ikke; lately = for nylig.
- friendly, lovely, lonely og silly er tillægsord: *in a friendly way.*
- Tillægsord bøjes ikke: *a big house, big houses.*
- always, often og never står før hovedverbet, men efter be: *She always arrives late. She is always late.*`,

'Gradbøjning og sammenligning':`${tsTable(['Grundform','Komparativ','Superlativ'],['cheap','big','happy','nice','expensive'],['cheaper','bigger','happier','nicer','more expensive'],['the cheapest','the biggest','the happiest','the nicest','the most expensive'])}

- Korte ord får -er og -est. Kort vokal + én konsonant fordobler konsonanten: *big → bigger*.
- -y → -ier, -iest. -e → -r, -st.
- Lange ord og de fleste ord på to stavelser får more og most: *more modern, the most important.*
- To stavelser på -y, -er, -ow og -le får oftest -er: *happier, cleverer, narrower, simpler.*
### Uregelmæssige
${tsTable(['Grundform','Komparativ','Superlativ'],['good','bad','far','much, many','little'],['better','worse','further / farther','more','less'],['the best','the worst','the furthest / farthest','the most','the least'])}
### Sammenligning
- than (end): *She is taller than me.* Ikke then.
- as … as (lige så … som): *He is as tall as his father.* Nægtet: *not as expensive as.*
- the + superlativ + in/of: *the tallest in the class, the best of all.*
- the more…, the more…: *The more you read, the better you write.*`,

"Genitiv ('s og of)":`| Ejer | Form | Eksempel |
|---|---|---|
| ental | + 's | *my sister's car, James's book* |
| flertal på -s | + ' | *my parents' house, the students' work* |
| uregelmæssigt flertal | + 's | *children's books, women's rights* |
| ting og abstrakte begreber | the … of | *the end of the film, the roof of the house* |

- 's bruges mest om personer, dyr, lande, organisationer og tid: *Denmark's capital, today's news, a week's holiday.*
- of bruges oftest om ting: *the price of the car.*
- Intet kendeord foran ejeren: *Peter's bike* (ikke *the Peter's bike*).
- To, der ejer noget sammen: *Tom and Anna's house.*
- Om butik eller hjem: *at the doctor's, at my aunt's.*
- it's = it is; its = dens/dets: *The dog wagged its tail.*
- *a friend of mine, a friend of Peter's* (en af mine/Peters venner).`,

'Forholdsord (in, on, at)':`| | Tid | Sted |
|---|---|---|
| at | klokkeslæt og bestemte tidspunkter: *at six o'clock, at night, at the weekend, at Christmas* | et punkt: *at the bus stop, at school, at home, at work* |
| on | dage og datoer: *on Monday, on 5 May, on my birthday* | en flade: *on the table, on the wall, on page 4, on the bus* |
| in | måneder, år, årstider, dele af dagen: *in May, in 2025, in summer, in the morning* | inde i et område: *in the box, in a car, in London, in Denmark* |

- Intet forholdsord foran next, last, this og every: *next week, last Monday, every day.*
- by bus, by car, by train, men *on foot*.
- arrive in (by, land), arrive at (et sted): *arrive in Paris, arrive at the station.*
- for (i et tidsrum), since (siden et tidspunkt): *for two hours, since 2020.*
- during + navneord, while + sætning: *during the film, while I was waiting.*
- Faste forbindelser: depend on, listen to, wait for, look at, interested in, good at, afraid of.`,

'Some, any, much og many':`| | Tællelig (flertal) | Utællelig |
|---|---|---|
| mange / meget | many | much |
| nogle få / lidt | a few | a little |
| få / næsten intet | few | little |
| mange / meget (bekræftende) | a lot of, lots of | a lot of, lots of |
| nogle, noget | some / any | some / any |

- some i bekræftende sætninger og i tilbud og anmodninger: *I have some friends. Would you like some tea?*
- any i nægtelser og spørgsmål: *I don't have any money. Have you got any questions?*
- any i bekræftende sætninger = hvilken som helst: *Take any seat.*
- much og many mest i nægtelser og spørgsmål: *How much does it cost? There aren't many people.* Bekræftende: *There are a lot of people.*
- a few og a little er positive (lidt, nogle få); few og little er negative (næsten ingen): *I have a few friends. Few people came.*
- no = ingen: *There is no milk.* = *There isn't any milk.*
- somebody, something, somewhere; anybody, anything, anywhere; nobody, nothing, nowhere.`,

'Relative stedord (who, which, that)':`| Ord | Bruges om | Eksempel |
|---|---|---|
| who | personer | *the girl who lives next door* |
| which | ting og dyr | *the book which I bought* |
| that | personer og ting | *the car that he drives* |
| whose | hvis (ejer) | *the man whose car was stolen* |
| where | sted | *the town where I grew up* |
| when | tid | *the day when we met* |
| what | det, som | *What you said is true.* |

- Nødvendig relativsætning, uden kommaer: who, which eller that: *The film that we saw was long.*
- Ekstra oplysning, med kommaer: kun who eller which, aldrig that: *My brother, who lives in Aarhus, is a teacher.*
- Som objekt kan stedordet udelades: *the book (that) I bought.* Som subjekt kan det ikke: *the girl who lives next door.*
- Forholdsordet står oftest sidst: *the man (who) I talked to.* Formelt: *the man to whom I talked.*
- which kan pege på hele sætningen: *He passed, which surprised everyone.*`,

'Ordstilling og do-omskrivning':`| Sætning | Mønster | Eksempel |
|---|---|---|
| Fortællende | subjekt + verbum + objekt + sted + tid | *I met Tom in town yesterday.* |
| Med tid først | tid + subjekt + verbum | *Yesterday I met Tom.* |
| Spørgsmål | (spørgeord) + do/does/did + subjekt + grundform | *Where do you live?* |
| Nægtelse | subjekt + don't/doesn't/didn't + grundform | *She doesn't eat meat.* |
| Med hjælpeverbum | hjælpeverbet flytter selv | *Can you swim? I can't swim.* |

- Subjektet står før verbet i fortællende sætninger, også når et andet led står først. I almindelige sætninger ingen omvendt ordstilling som på dansk: *Today we have English.* (I dag har vi engelsk.)
- do bruges i spørgsmål og nægtelser, når der ikke er et andet hjælpeverbum (be, have, can, will …).
- Efter do, does og did står grundformen: *Does she like it? He didn't go.*
- be får ikke do i spørgsmål og nægtelser: *Is she happy? She isn't happy.* Kun i bydeform: *Don't be silly.*
- Intet do, når spørgeordet selv er subjekt: *Who called you?*
- Objektet står lige efter verbet: *She speaks English well* (ikke *speaks well English*).
- always, often og never står før hovedverbet: *I often go there.*`,

'Spørgsmål og nægtelse':`| | Spørgsmål | Nægtelse |
|---|---|---|
| be | *Are you tired?* | *I'm not tired.* |
| present simple | *Do you work? Does she work?* | *I don't work. She doesn't work.* |
| past simple | *Did you work?* | *I didn't work.* |
| present perfect | *Have you finished?* | *I haven't finished.* |
| modalverbum | *Can you help?* | *I can't help.* |
| will | *Will you come?* | *I won't come.* |
### Spørgeord
${tsTable(['Engelsk','Dansk'],['what','who','which','where','when','why','how','how much / how many','whose'],['hvad','hvem','hvilken (af flere)','hvor','hvornår','hvorfor','hvordan','hvor meget / hvor mange','hvis'])}
### Korte svar og haleforespørgsler
- Korte svar gentager hjælpeverbet: *Yes, I do. No, she isn't. Yes, I have.*
- Bekræftende sætning får nægtende hale, og omvendt: *It's cold, isn't it? You aren't tired, are you?*
- Kun én nægtelse: *I didn't see anybody* eller *I saw nobody* (ikke *didn't see nobody*).`,

'Kongruens (he/she/it + s)':`${tsTable(['','be','have','work'],TS_EN_PERSONS,['am','are','**is**','are','are','are'],['have','have','**has**','have','have','have'],['work','work','work**s**','work','work','work'])}

- I present simple får verbet -s i 3. person ental (he, she, it eller ét navneord): *She works. The dog barks. My brother lives in Aarhus.*
- -es efter s, sh, ch, x og o: *watches, goes, does.* Konsonant + y → -ies: *studies.*
- Intet -s efter modalverber og efter does: *She can swim. Does she swim?*
- Ental: everybody, nobody, each, every, the news: *Everybody knows. The news is bad.*
- Flertal: people, the police: *People are friendly. The police are here.*
- To subjekter med and er flertal: *Tom and Anna live in Odense.*
- there is + ental, there are + flertal: *There is a cat. There are two cats.*
- I past simple er formen ens for alle, undtagen be: *I was, you were, he was, we were.*`}};

// What is kept: whether the scheme stands beside the exercises (for good, also in a new conversation and after a
// restart), and which topic each conversation shows (only while the page is open; it starts at the first chosen topic).
// slots: which of the three panes hold a scheme (16.12.2026, asked for: several at once).
// on: the panel beside grammar conversations. picked: a topic picked in the panel, per conversation. page: the topic last
// shown on the schemes' own page, per subject (kept).
function trainingSchemeState(){
 if(trainingState.scheme)return trainingState.scheme;
 const page=trainingStored('scheme-page',null);
 const kept=trainingStored('scheme',null),slots=[1,2,3].filter(slot=>Array.isArray(kept?.slots)&&kept.slots.includes(slot));
 return trainingState.scheme={on:kept?.on===true,slots:slots.length?slots:[1],picked:new Map(),page:page&&typeof page==='object'&&!Array.isArray(page)?page:{}};
}
function trainingSchemeBook(subject){const name=String(subject||'').trim();return Object.prototype.hasOwnProperty.call(TRAINING_SCHEMES,name)?TRAINING_SCHEMES[name]:null}
function trainingSchemeHas(book,topic){return !!book&&Object.prototype.hasOwnProperty.call(book,topic)}
// Every conversation in a subject with schemes has the scheme (6.12.2026: it was missing under Billedbeskrivelse, where
// the student writes Spanish and needs the tables just as much). Outside grammar no topic is chosen, so the list opens.
function trainingSchemeFits(active){return !!(active&&trainingSchemeBook(active.subject))}
function trainingSchemeShown(active=trainingState.active){return trainingSchemeState().on&&trainingSchemeFits(active)&&['chat','task'].includes(trainingState.view)}
// The topics chosen on the grammar page that have a scheme, in the page's order (none chosen: all topics are mixed).
function trainingSchemeTopics(active){const book=trainingSchemeBook(active?.subject);return (Array.isArray(active?.drill?.topics)?active.drill.topics:[]).filter(topic=>trainingSchemeHas(book,topic))}
function trainingSchemeKey(active,slot=1){return (active?.subject||'')+'\n'+(active?.id||'')+(slot>1?'\n'+slot:'')}
// The second and third scheme begin at the next chosen topic, else with the list to choose from.
function trainingSchemeTopic(active,slot=1){
 const book=trainingSchemeBook(active?.subject),picked=trainingSchemeState().picked.get(trainingSchemeKey(active,slot));
 return trainingSchemeHas(book,picked)?picked:trainingSchemeTopics(active)[slot-1]||'';
}
function trainingSchemeIcon(){return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/><path d="M3.5 9.5h17M3.5 14.5h17M9.5 9.5v10"/></svg>'}
function trainingSchemeChip(name,topic){return `<button type="button" class="tr-scheme-chip${name===topic?' is-on':''}" data-tr-scheme-topic="${esc(name)}" aria-pressed="${name===topic}">${esc(name)}</button>`}
// The grammar page's groups, with the topics that have a scheme.
function trainingSchemeGroups(subject){
 const book=trainingSchemeBook(subject);if(!book)return [];
 return (trainingGrammarTopics(subject)||[]).map(group=>({group:group.group,topics:group.topics.filter(name=>trainingSchemeHas(book,name))})).filter(group=>group.topics.length);
}
// Under a scheme's head: the chosen topics, the list of all the topics, and the table. Also in Billedbeskrivelser.
function trainingSchemeBodyHtml(subject,topic,topics=[]){
 const book=trainingSchemeBook(subject);
 // Several chosen topics: one button each. Every other topic is under "Andre emner", grouped as on the grammar page.
 const chips=topics.length>1?`<div class="tr-scheme-chips" role="group" aria-label="Dine valgte emner">${topics.map(name=>trainingSchemeChip(name,topic)).join('')}</div>`:'';
 const groups=trainingSchemeGroups(subject);
 const all=`<details class="tr-scheme-all"${topic?'':' open'}><summary>${trainingHubIcon('list')}<span>${topic?'Andre emner':'Vælg et emne'}</span>${trainingHubIcon('chevron')}</summary>${groups.map(group=>`<p class="tr-scheme-group">${esc(group.group)}</p><div class="tr-scheme-list">${group.topics.map(name=>trainingSchemeChip(name,topic)).join('')}</div>`).join('')}</details>`;
 const body=topic?`<article class="tr-scheme-copy training-message-copy" aria-label="Bøjningsskema: ${esc(topic)}">${trainingMarkup(book[topic])}</article>`:'<p class="tr-scheme-empty">Vælg et emne, så står skemaet her, mens du laver øvelserne.</p>';
 return chips+all+body;
}
function trainingSchemeHtml(active,slot=1){
 const topics=trainingSchemeTopics(active),topic=trainingSchemeTopic(active,slot),more=trainingSchemeBeside()&&trainingSchemeState().slots.length<3;
 return `<header class="tr-scheme-head">${typeof trainingPaneHead==='function'?trainingPaneHead('skemaet'):''}<span class="tr-aside-mark" aria-hidden="true">${trainingSchemeIcon()}</span><h3>${esc(topic||'Bøjningsskema')}</h3>${more?`<button type="button" class="tr-icon" data-tr-scheme-more aria-label="Åbn et skema mere" title="Åbn et skema mere">${trainingHubIcon('plus')}</button>`:''}<button type="button" class="tr-icon" data-tr-scheme-close aria-label="Skjul bøjningsskemaet" title="Skjul">${trainingHubIcon('close')}</button></header><div class="tr-scheme-scroll">${trainingSchemeBodyHtml(active.subject,topic,topics)}</div>`;
}
// Where Træning is too narrow for the conversation and the scheme side by side (the column would be under about 360
// px), the scheme lies over the conversation at the right, as Spørg does. Measured on Træning's own width, not the
// window's: the app's menu takes a varying part of the window (the window can be 760 px wide).
const TRAINING_SCHEME_ROOM=typeof TRAINING_PANES==='undefined'?700:TRAINING_PANES.room;
// Whether there is room for the schemes beside each other and beside Spørg (training-panes.js).
function trainingSchemeBeside(){return typeof trainingPanesFit==='function'&&trainingPanesFit()}
function trainingSchemeMeasure(panel){
 const work=panel?.parentElement;if(!work)return;
 const fit=()=>panel.classList?.toggle?.('is-over',(work.clientWidth||0)<TRAINING_SCHEME_ROOM);fit();
 if(!panel._watch&&typeof ResizeObserver!=='undefined'){panel._watch=new ResizeObserver(fit);panel._watch.observe(work)}
}
function trainingPaintScheme(){
 trainingPaintSchemePage();
 const root=trainingState.root,panel=root?.querySelector?.('#trainingScheme'),active=trainingState.active;if(!panel)return;
 const on=trainingSchemeShown(active),beside=trainingSchemeBeside(),slots=trainingSchemeState().slots;root.classList?.toggle?.('has-scheme',on);
 for(const slot of [1,2,3]){
  // Without room for several, the first of them stands in the one place there is.
  const node=slot===1?panel:root.querySelector('#trainingScheme'+slot),shown=on&&(beside?slots.includes(slot):slot===1);if(!node)continue;
  if(node.hidden===shown)node.hidden=!shown;if(!shown)continue;
  if(slot===1)trainingSchemeMeasure(node);
  const html=trainingSchemeHtml(active,beside?slot:slots[0]);
  if(node._html!==html){node.innerHTML=html;node._html=html}
 }
 if(typeof trainingPanesPaint==='function')trainingPanesPaint();
}
// On and off, from the bar, the panel's own close or the Hjælp box: the choice is kept until it is turned off again.
function trainingSchemeSet(on){
 const state=trainingSchemeState();state.on=!!on;trainingStore('scheme',{on:state.on,...(state.slots.length>1||state.slots[0]!==1?{slots:state.slots}:{})});
 trainingPaintScheme();trainingPaintSessionBar();
 for(const key of trainingHelps.keys())trainingPaintHelp(key);
}
// Over a grammar conversation, beside Spørg.
function trainingSchemeTool(active){
 if(!trainingSchemeFits(active))return '';const on=trainingSchemeState().on;
 return `<button type="button" class="tr-tool${on?' is-on':''}" data-tr-scheme aria-pressed="${on}" title="${on?'Skjul bøjningsskemaet':'Vis bøjningsskemaet fast til højre for øvelserne'}">${trainingSchemeIcon()}<span>Skema</span></button>`;
}
// Under the help of an exercise, while the scheme is not already standing to the right.
function trainingSchemePinHtml(){
 if(!trainingSchemeFits(trainingState.active)||trainingSchemeState().on)return '';
 return `<button type="button" class="training-help-pin" data-tr-scheme-pin>${trainingSchemeIcon()}<span>Vis bøjningsskemaet fast til højre</span></button>`;
}
function trainingSchemeClick(find){
 // Where Spørg and the scheme cannot both stand, the scheme is aside while Spørg is open: Skema (or the button under Hjælp) closes Spørg and shows it.
 const asking=!!trainingState.aside?.open&&typeof trainingAsideOpen==='function'&&!trainingSchemeBeside(),slot=node=>Number(node?.closest?.('[data-scheme-slot]')?.dataset.schemeSlot)||1,state=trainingSchemeState();
 if(find('[data-tr-scheme]')){if(asking&&trainingSchemeState().on)trainingAsideOpen(false);else{if(asking)trainingAsideOpen(false);trainingSchemeSet(!trainingSchemeState().on)}return true}
 const close=find('[data-tr-scheme-close]');
 if(close){if(trainingSchemeBeside()&&state.slots.length>1){state.slots=state.slots.filter(open=>open!==slot(close));trainingSchemeSet(true)}else trainingSchemeSet(false);return true}
 if(find('[data-tr-scheme-more]')){const next=[1,2,3].find(open=>!state.slots.includes(open));if(next){state.slots=[...state.slots,next].sort();trainingSchemeSet(true)}return true}
 if(find('[data-tr-scheme-pin]')){if(asking)trainingAsideOpen(false);trainingSchemeSet(true);return true}
 const pick=find('[data-tr-scheme-topic]');
 if(pick){const active=trainingState.active;if(active){state.picked.set(trainingSchemeKey(active,trainingSchemeBeside()?slot(pick):state.slots[0]),pick.dataset.trSchemeTopic);trainingPaintScheme()}return true}
 // The section on the subject's page and the schemes' own page.
 const subject=trainingState.active?.subject||'',group=find('[data-ts-group]');
 if(group){const chosen=trainingSchemeGroups(subject)[Number(group.dataset.tsGroup)];if(chosen){const kept=trainingSchemePageTopic(subject);trainingSchemeOpenPage(subject,chosen.topics.includes(kept)?kept:chosen.topics[0])}return true}
 const open=find('[data-ts-open]');if(open){trainingSchemeOpenPage(subject,open.dataset.tsOpen||'');return true}
 if(find('[data-ts-back]')){trainingSetView('home');return true}
 return false;
}
// The schemes as a section of their own on the subject's page in Træning (in the subjects that have them): a tile for
// each group of the grammar page, and a page with the tables. They are written into the app, so they open without AI.
function trainingSchemeSectionHtml(subject){
 const groups=trainingSchemeGroups(subject);if(!groups.length)return '';
 const hue=typeof trainingSkills!=='undefined'&&trainingSkills.grammar?.hue||150;
 const tiles=groups.map((group,index)=>`<button type="button" class="tr-skill ts-tile" style="--th-hue:${hue}" data-ts-group="${index}"><span class="tr-skill-icon" aria-hidden="true">${trainingSchemeIcon()}</span><span class="tr-skill-text"><strong>${esc(group.group)}</strong><small>${esc(group.topics.join(' · '))}</small></span></button>`).join('');
 return `<section class="tr-section" aria-labelledby="tsSectionTitle"><header><h2 id="tsSectionTitle">Bøjningsskemaer</h2><button type="button" class="tr-link" data-ts-open>Alle skemaer${trainingHubIcon('chevron')}</button></header><div class="tr-skills ts-tiles" role="group" aria-label="Bøjningsskemaer i ${esc(subject)}">${tiles}</div></section>`;
}
function trainingSchemePageTopic(subject){
 const kept=trainingSchemeState().page[subject];
 return trainingSchemeHas(trainingSchemeBook(subject),kept)?kept:trainingSchemeGroups(subject)[0]?.topics[0]||'';
}
// The page: the groups, the topics of the shown topic's group, and the table, at full width.
function trainingSchemePageHtml(subject){
 const book=trainingSchemeBook(subject),groups=trainingSchemeGroups(subject),topic=trainingSchemePageTopic(subject);if(!topic)return '';
 const current=Math.max(0,groups.findIndex(group=>group.topics.includes(topic)));
 const tabs=groups.map((group,index)=>`<button type="button" class="ts-group${index===current?' is-on':''}" data-ts-group="${index}" aria-pressed="${index===current}">${esc(group.group)}</button>`).join('');
 const chips=groups[current].topics.map(name=>`<button type="button" class="gr-topic${name===topic?' is-on':''}" data-ts-open="${esc(name)}" aria-pressed="${name===topic}"><span>${esc(name)}</span></button>`).join('');
 return `<div class="gr ts-page"><header class="gr-head"><button type="button" class="tr-icon" data-ts-back aria-label="Tilbage" title="Tilbage">${trainingHubIcon('close')}</button><div><p class="gr-kicker">${esc(subject)}</p><h1>Bøjningsskemaer</h1><p class="gr-lead">Et skema til hvert emne på grammatiksiden. Skemaerne virker også uden AI.</p></div></header>
<nav class="ts-groups" aria-label="Grupper af emner">${tabs}</nav><div class="gr-topics" role="group" aria-label="Emner i ${esc(groups[current].group)}">${chips}</div>
<article class="tr-scheme-copy training-message-copy ts-copy" aria-labelledby="tsTopicTitle"><h2 id="tsTopicTitle">${esc(topic)}</h2>${trainingMarkup(book[topic])}</article></div>`;
}
function trainingPaintSchemePage(){
 const box=trainingState.root?.querySelector?.('#trainingSchemePage');if(!box)return;
 const on=trainingState.view==='schemes';if(box.hidden===on)box.hidden=!on;if(!on)return;
 const html=trainingSchemePageHtml(trainingState.active?.subject||'');
 if(box._html!==html){box.innerHTML=html;box._html=html}
}
function trainingSchemeOpenPage(subject,topic){
 const state=trainingSchemeState();
 if(trainingSchemeHas(trainingSchemeBook(subject),topic)){state.page={...state.page,[subject]:topic};trainingStore('scheme-page',state.page)}
 if(trainingState.view==='schemes'){trainingPaintSchemePage();return}
 trainingCloseMenu();trainingCloseOverlay();trainingSetView('schemes');trainingPaintSessionBar();
}
// Over the page, as over the grammar page: the subject, then where you are.
function trainingSchemeCrumbs(next){return `<span class="tr-crumb">${esc(trainingState.active?.subject||'')}</span>${next}<span class="tr-crumb is-here">Bøjningsskemaer</span>`}
