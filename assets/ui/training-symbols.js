// Subjekt, direkte objekt og indirekte objekt med ○ △ □ i Spansk (19.12.2026, asked for, after the student's own sheet): a page
// under Grammatik where the student puts the symbols on a sentence's parts, always in the same order, and then picks the
// pronouns (lo, la, le … and le/les → se). Made in the app itself, without AI: the sentences and their answers are
// written here, the pronoun is worked out from gender and number, and an answer is checked at once.
// Left out on purpose: verbs whose person is argued about (gustar, preguntar, llamar, escuchar, escribir a without an object).

// ---- The sentences: plain data and functions with no page in them (tests/test_training_symbols.js) ----
const TRAINING_SYMBOLS=[
 {id:'s',name:'Subjekt',step:'Find subjektet',ask:'Hvem udfører handlingen?',means:'Den person eller ting, der udfører handlingen.',pronouns:'yo, tú, él, ella, nosotros …'},
 {id:'d',name:'Direkte objekt',step:'Find det direkte objekt',ask:'Hvem eller hvad er selve genstanden for handlingen?',means:'Den eller det, man gør noget ved.',pronouns:'me, te, lo, la, nos, os, los, las'},
 {id:'i',name:'Indirekte objekt',step:'Find det indirekte objekt',ask:'Til hvem eller for hvem sker handlingen?',means:'Modtageren: den, handlingen sker til eller for.',pronouns:'me, te, le, nos, os, les'}];
const TRAINING_SYMBOL_LEVELS=[
 {id:'1',name:'Noget til nogen'},{id:'2',name:'a + person'},{id:'3',name:'Skjult subjekt'},{id:'4',name:'me, te, nos, os'},{id:'all',name:'Blandet'}];
const TRAINING_SYMBOL_KINDS=[
 {id:'all',title:'Begge dele',lead:'Sæt først symbolerne på sætningen, og vælg så pronomenet. Et led, der ikke står i sætningen, får intet symbol.'},
 {id:'mark',title:'Sæt ○ △ □',lead:'Sæt symbolerne på sætningen, altid i samme rækkefølge. Et led, der ikke står i sætningen, får intet symbol.'},
 {id:'pronoun',title:'Vælg pronomen',lead:'Symbolerne er sat. Vælg det pronomen, der kan stå i stedet.'},
 {id:'steps',title:'Trin for trin',lead:'Find leddene, bøj verbet, vælg pronomener og byg sætningen. Ord i [klammer] er danske ledetråde.'}];
// level, the sentence in its parts (part=role; v the verb, nothing a time or a place), the Danish, and for each symbol its own
// question and the answer in Danish. Third in d: gender and number (ms, fs, mp, fp); in i: s or p. Where the symbol is a
// pronoun already (me, te, nos, os) there is none. A hidden subject is {hidden: the pronoun} as its third.
const TRAINING_SYMBOL_BANK=[
 // 1: something is given, shown or told to somebody, or there is only a thing.
 ['1','Pedro=s/da=v/un libro=d/a María=i','Pedro giver en bog til María.',['Hvem giver?','Pedro'],['Hvad giver Pedro?','en bog','ms'],['Til hvem giver Pedro bogen?','til María','s']],
 ['1','Ana=s/escribe=v/una carta=d/a su abuela=i','Ana skriver et brev til sin bedstemor.',['Hvem skriver?','Ana'],['Hvad skriver Ana?','et brev','fs'],['Til hvem skriver Ana brevet?','til sin bedstemor','s']],
 ['1','El profesor=s/explica=v/la gramática=d/a los alumnos=i','Læreren forklarer grammatikken for eleverne.',['Hvem forklarer?','læreren'],['Hvad forklarer læreren?','grammatikken','fs'],['For hvem forklarer læreren grammatikken?','for eleverne','p']],
 ['1','Mi hermano=s/come=v/una manzana=d','Min bror spiser et æble.',['Hvem spiser?','min bror'],['Hvad spiser min bror?','et æble','fs'],null],
 ['1','Lucía=s/compra=v/unos zapatos=d','Lucía køber et par sko.',['Hvem køber?','Lucía'],['Hvad køber Lucía?','et par sko','mp'],null],
 ['1','El camarero=s/sirve=v/el café=d/a los clientes=i','Tjeneren serverer kaffen for gæsterne.',['Hvem serverer?','tjeneren'],['Hvad serverer tjeneren?','kaffen','ms'],['For hvem serverer tjeneren kaffen?','for gæsterne','p']],
 ['1','Carlos=s/manda=v/un mensaje=d/a Elena=i','Carlos sender en besked til Elena.',['Hvem sender?','Carlos'],['Hvad sender Carlos?','en besked','ms'],['Til hvem sender Carlos beskeden?','til Elena','s']],
 ['1','Los niños=s/leen=v/un cuento=d/por la noche=','Børnene læser et eventyr om aftenen.',['Hvem læser?','børnene'],['Hvad læser børnene?','et eventyr','ms'],null],
 ['1','La empresa=s/envía=v/las facturas=d/a los clientes=i','Virksomheden sender fakturaerne til kunderne.',['Hvem sender?','virksomheden'],['Hvad sender virksomheden?','fakturaerne','fp'],['Til hvem sender virksomheden fakturaerne?','til kunderne','p']],
 ['1','Marta=s/enseña=v/las fotos=d/a sus amigos=i','Marta viser billederne til sine venner.',['Hvem viser?','Marta'],['Hvad viser Marta?','billederne','fp'],['Til hvem viser Marta billederne?','til sine venner','p']],
 ['1','Mi padre=s/cuenta=v/una historia=d/a mi hermana=i','Min far fortæller en historie til min søster.',['Hvem fortæller?','min far'],['Hvad fortæller min far?','en historie','fs'],['Til hvem fortæller min far historien?','til min søster','s']],
 ['1','Sara=s/bebe=v/un vaso de agua=d','Sara drikker et glas vand.',['Hvem drikker?','Sara'],['Hvad drikker Sara?','et glas vand','ms'],null],
 ['1','Los abuelos=s/regalan=v/una bicicleta=d/a Pablo=i','Bedsteforældrene forærer en cykel til Pablo.',['Hvem forærer?','bedsteforældrene'],['Hvad forærer bedsteforældrene?','en cykel','fs'],['Til hvem forærer bedsteforældrene cyklen?','til Pablo','s']],
 ['1','El vendedor=s/enseña=v/los coches=d/a la señora=i','Sælgeren viser bilerne til damen.',['Hvem viser?','sælgeren'],['Hvad viser sælgeren?','bilerne','mp'],['Til hvem viser sælgeren bilerne?','til damen','s']],
 ['1','Javier=s/vende=v/la moto=d/a un amigo=i','Javier sælger motorcyklen til en ven.',['Hvem sælger?','Javier'],['Hvad sælger Javier?','motorcyklen','fs'],['Til hvem sælger Javier motorcyklen?','til en ven','s']],
 ['1','La médica=s/escribe=v/la receta=d','Lægen skriver recepten.',['Hvem skriver?','lægen'],['Hvad skriver lægen?','recepten','fs'],null],
 ['1','Los alumnos=s/hacen=v/los deberes=d/en casa=','Eleverne laver lektierne derhjemme.',['Hvem laver noget?','eleverne'],['Hvad laver eleverne?','lektierne','mp'],null],
 ['1','Laura=s/presta=v/los apuntes=d/a Diego=i','Laura låner noterne ud til Diego.',['Hvem låner noget ud?','Laura'],['Hvad låner Laura ud?','noterne','mp'],['Til hvem låner Laura noterne ud?','til Diego','s']],
 // 2: a person after a. Nothing is given to them: △. Something is: □.
 ['2','Sofía=s/ayuda=v/a Nicolás=d','Sofía hjælper Nicolás.',['Hvem hjælper?','Sofía'],['Hvem hjælper Sofía?','Nicolás','ms'],null],
 ['2','Pablo=s/ve=v/a María=d/en el autobús=','Pablo ser María i bussen.',['Hvem ser?','Pablo'],['Hvem ser Pablo?','María','fs'],null],
 ['2','La profesora=s/saluda=v/a los alumnos=d','Læreren hilser på eleverne.',['Hvem hilser?','læreren'],['Hvem hilser læreren på?','eleverne','mp'],null],
 ['2','Mi madre=s/lleva=v/a mi hermana=d/al colegio=','Min mor følger min søster i skole.',['Hvem følger nogen i skole?','min mor'],['Hvem følger min mor i skole?','min søster','fs'],null],
 ['2','Andrés=s/visita=v/a sus abuelos=d','Andrés besøger sine bedsteforældre.',['Hvem besøger?','Andrés'],['Hvem besøger Andrés?','sine bedsteforældre','mp'],null],
 ['2','El médico=s/examina=v/a la paciente=d','Lægen undersøger patienten.',['Hvem undersøger?','lægen'],['Hvem undersøger lægen?','patienten','fs'],null],
 ['2','Julia=s/conoce=v/a mis primas=d','Julia kender mine kusiner.',['Hvem kender?','Julia'],['Hvem kender Julia?','mine kusiner','fp'],null],
 ['2','El entrenador=s/felicita=v/a las jugadoras=d','Træneren lykønsker spillerne.',['Hvem lykønsker?','træneren'],['Hvem lykønsker træneren?','spillerne','fp'],null],
 ['2','Daniel=s/busca=v/a su hijo=d/en el parque=','Daniel leder efter sin søn i parken.',['Hvem leder?','Daniel'],['Hvem leder Daniel efter?','sin søn','ms'],null],
 ['2','Miguel=s/invita=v/a Clara=d/a la fiesta=','Miguel inviterer Clara til festen.',['Hvem inviterer?','Miguel'],['Hvem inviterer Miguel?','Clara','fs'],null],
 ['2','La policía=s/detiene=v/al ladrón=d','Politiet anholder tyven.',['Hvem anholder?','politiet'],['Hvem anholder politiet?','tyven','ms'],null],
 ['2','Los padres=s/esperan=v/a los niños=d/en la estación=','Forældrene venter på børnene på stationen.',['Hvem venter?','forældrene'],['Hvem venter forældrene på?','børnene','mp'],null],
 ['2','Carmen=s/da=v/las llaves=d/a Luis=i','Carmen giver nøglerne til Luis.',['Hvem giver?','Carmen'],['Hvad giver Carmen?','nøglerne','fp'],['Til hvem giver Carmen nøglerne?','til Luis','s']],
 ['2','La guía=s/muestra=v/el museo=d/a los turistas=i','Guiden viser museet til turisterne.',['Hvem viser?','guiden'],['Hvad viser guiden?','museet','ms'],['Til hvem viser guiden museet?','til turisterne','p']],
 ['2','Raquel=s/lee=v/un cuento=d/a su hija=i','Raquel læser et eventyr for sin datter.',['Hvem læser?','Raquel'],['Hvad læser Raquel?','et eventyr','ms'],['For hvem læser Raquel eventyret?','for sin datter','s']],
 ['2','El jefe=s/envía=v/el contrato=d/a la empleada=i','Chefen sender kontrakten til medarbejderen.',['Hvem sender?','chefen'],['Hvad sender chefen?','kontrakten','ms'],['Til hvem sender chefen kontrakten?','til medarbejderen','s']],
 ['2','La abuela=s/compra=v/unos helados=d/a los nietos=i','Bedstemoren køber nogle is til børnebørnene.',['Hvem køber?','bedstemoren'],['Hvad køber bedstemoren?','nogle is','mp'],['Til hvem køber bedstemoren isene?','til børnebørnene','p']],
 ['2','El alumno=s/devuelve=v/la calculadora=d/a la profesora=i','Eleven afleverer lommeregneren til læreren.',['Hvem afleverer?','eleven'],['Hvad afleverer eleven?','lommeregneren','fs'],['Til hvem afleverer eleven lommeregneren?','til læreren','s']],
 // 3: the subject is only in the verb's ending.
 ['3','Veo=v/a María=d/en la calle=','Jeg ser María på gaden.',['Hvem ser?','jeg',{hidden:'yo'}],['Hvem ser jeg?','María','fs'],null],
 ['3','Doy=v/un libro=d/a María=i','Jeg giver en bog til María.',['Hvem giver?','jeg',{hidden:'yo'}],['Hvad giver jeg?','en bog','ms'],['Til hvem giver jeg bogen?','til María','s']],
 ['3','Compramos=v/el pan=d/en el mercado=','Vi køber brødet på markedet.',['Hvem køber?','vi',{hidden:'nosotros'}],['Hvad køber vi?','brødet','ms'],null],
 ['3','Esperamos=v/a nuestros amigos=d','Vi venter på vores venner.',['Hvem venter?','vi',{hidden:'nosotros'}],['Hvem venter vi på?','vores venner','mp'],null],
 ['3','Escribo=v/un correo=d/a mi profesora=i','Jeg skriver en mail til min lærer.',['Hvem skriver?','jeg',{hidden:'yo'}],['Hvad skriver jeg?','en mail','ms'],['Til hvem skriver jeg mailen?','til min lærer','s']],
 ['3','Comen=v/unas naranjas=d/en la cocina=','De spiser nogle appelsiner i køkkenet.',['Hvem spiser?','de',{hidden:'ellos'}],['Hvad spiser de?','nogle appelsiner','fp'],null],
 ['3','Ayudas=v/a tu madre=d/en casa=','Du hjælper din mor derhjemme.',['Hvem hjælper?','du',{hidden:'tú'}],['Hvem hjælper du?','din mor','fs'],null],
 ['3','Mandamos=v/las fotos=d/a Carla=i','Vi sender billederne til Carla.',['Hvem sender?','vi',{hidden:'nosotros'}],['Hvad sender vi?','billederne','fp'],['Til hvem sender vi billederne?','til Carla','s']],
 ['3','Abro=v/la ventana=d','Jeg åbner vinduet.',['Hvem åbner?','jeg',{hidden:'yo'}],['Hvad åbner jeg?','vinduet','fs'],null],
 ['3','Hoy=/visito=v/a mis amigas=d','I dag besøger jeg mine veninder.',['Hvem besøger?','jeg',{hidden:'yo'}],['Hvem besøger jeg?','mine veninder','fp'],null],
 ['3','Explicáis=v/el problema=d/a los vecinos=i','I forklarer problemet for naboerne.',['Hvem forklarer?','I',{hidden:'vosotros'}],['Hvad forklarer I?','problemet','ms'],['For hvem forklarer I problemet?','for naboerne','p']],
 ['3','Por la noche=/veo=v/una película=d','Om aftenen ser jeg en film.',['Hvem ser?','jeg',{hidden:'yo'}],['Hvad ser jeg?','en film','fs'],null],
 ['3','Prestan=v/el coche=d/a su hijo=i','De låner bilen ud til deres søn.',['Hvem låner noget ud?','de',{hidden:'ellos'}],['Hvad låner de ud?','bilen','ms'],['Til hvem låner de bilen ud?','til deres søn','s']],
 ['3','En verano=/vendemos=v/los helados=d/a los turistas=i','Om sommeren sælger vi isene til turisterne.',['Hvem sælger?','vi',{hidden:'nosotros'}],['Hvad sælger vi?','isene','mp'],['Til hvem sælger vi isene?','til turisterne','p']],
 ['3','Saludo=v/al vecino=d/todos los días=','Jeg hilser på naboen hver dag.',['Hvem hilser?','jeg',{hidden:'yo'}],['Hvem hilser jeg på?','naboen','ms'],null],
 ['3','Siempre=/dices=v/la verdad=d/a tus padres=i','Du siger altid sandheden til dine forældre.',['Hvem siger noget?','du',{hidden:'tú'}],['Hvad siger du?','sandheden','fs'],['Til hvem siger du sandheden?','til dine forældre','p']],
 // 4: the object is a pronoun already: me, te, nos, os are the same word as △ and as □.
 ['4','Pedro=s/me=i/da=v/un libro=d','Pedro giver mig en bog.',['Hvem giver?','Pedro'],['Hvad giver Pedro?','en bog','ms'],['Til hvem giver Pedro bogen?','til mig']],
 ['4','Mi madre=s/me=d/ayuda=v','Min mor hjælper mig.',['Hvem hjælper?','min mor'],['Hvem hjælper min mor?','mig'],null],
 ['4','Ana=s/te=d/espera=v/en el café=','Ana venter på dig på caféen.',['Hvem venter?','Ana'],['Hvem venter Ana på?','dig'],null],
 ['4','El profesor=s/nos=i/explica=v/el tema=d','Læreren forklarer emnet for os.',['Hvem forklarer?','læreren'],['Hvad forklarer læreren?','emnet','ms'],['For hvem forklarer læreren emnet?','for os']],
 ['4','Mis amigos=s/me=d/invitan=v/a la fiesta=','Mine venner inviterer mig til festen.',['Hvem inviterer?','mine venner'],['Hvem inviterer mine venner?','mig'],null],
 ['4','Laura=s/te=i/manda=v/una postal=d','Laura sender et postkort til dig.',['Hvem sender?','Laura'],['Hvad sender Laura?','et postkort','fs'],['Til hvem sender Laura postkortet?','til dig']],
 ['4','Los vecinos=s/nos=d/saludan=v','Naboerne hilser på os.',['Hvem hilser?','naboerne'],['Hvem hilser naboerne på?','os'],null],
 ['4','Mi abuela=s/nos=i/cuenta=v/una historia=d','Min bedstemor fortæller en historie til os.',['Hvem fortæller?','min bedstemor'],['Hvad fortæller min bedstemor?','en historie','fs'],['Til hvem fortæller min bedstemor historien?','til os']],
 ['4','Carlos=s/te=d/ve=v/en la escuela=','Carlos ser dig på skolen.',['Hvem ser?','Carlos'],['Hvem ser Carlos?','dig'],null],
 ['4','El camarero=s/os=i/trae=v/la cuenta=d','Tjeneren kommer med regningen til jer.',['Hvem kommer med noget?','tjeneren'],['Hvad kommer tjeneren med?','regningen','fs'],['Til hvem kommer tjeneren med regningen?','til jer']],
 ['4','Mi tío=s/me=i/regala=v/unos libros=d','Min onkel forærer nogle bøger til mig.',['Hvem forærer?','min onkel'],['Hvad forærer min onkel?','nogle bøger','mp'],['Til hvem forærer min onkel bøgerne?','til mig']],
 ['4','La profesora=s/os=d/busca=v','Læreren leder efter jer.',['Hvem leder?','læreren'],['Hvem leder læreren efter?','jer'],null],
 ['4','Mis padres=s/nos=i/compran=v/las entradas=d','Mine forældre køber billetterne til os.',['Hvem køber?','mine forældre'],['Hvad køber mine forældre?','billetterne','fp'],['Til hvem køber mine forældre billetterne?','til os']],
 ['4','Luis=s/te=i/presta=v/la chaqueta=d','Luis låner jakken ud til dig.',['Hvem låner noget ud?','Luis'],['Hvad låner Luis ud?','jakken','fs'],['Til hvem låner Luis jakken ud?','til dig']],
 ['4','El perro=s/me=d/sigue=v/por la calle=','Hunden følger efter mig på gaden.',['Hvem følger efter nogen?','hunden'],['Hvem følger hunden efter?','mig'],null],
 ['4','Mi hermana=s/te=i/enseña=v/los vídeos=d','Min søster viser videoerne til dig.',['Hvem viser?','min søster'],['Hvad viser min søster?','videoerne','mp'],['Til hvem viser min søster videoerne?','til dig']],
 ['4','Los abuelos=s/nos=d/visitan=v/en Navidad=','Bedsteforældrene besøger os til jul.',['Hvem besøger?','bedsteforældrene'],['Hvem besøger bedsteforældrene?','os'],null]
].map(([level,parts,da,s,d,i],index)=>{
 const chunks=parts.split('/').map(part=>{const at=part.lastIndexOf('=');return {text:part.slice(0,at),role:part.slice(at+1)}});
 return {id:index,level,chunks,da,s,d,i,hidden:s[2]?.hidden||''};
});
const TRAINING_SYMBOL_DIRECT={ms:'lo',fs:'la',mp:'los',fp:'las'},TRAINING_SYMBOL_INDIRECT={s:'le',p:'les'},TRAINING_SYMBOL_FORMS={ms:'hankøn, ental',fs:'hunkøn, ental',mp:'hankøn, flertal',fp:'hunkøn, flertal'};
// The step course has its own IDs so the original rounds and their history stay unchanged.
// Danish hints in brackets replace clitics that would otherwise give away step 3.
const SY_LEVELS=[{id:'one',name:'Ét objekt'},{id:'two',name:'To objekter'},{id:'mix',name:'Blandet'}];
const SY_FORMS={
 ver:'veo ves ve vemos veis ven',enseñar:'enseño enseñas enseña enseñamos enseñáis enseñan',
 escribir:'escribo escribes escribe escribimos escribís escriben',dar:'doy das da damos dais dan'
};
const SY_PEOPLE=['yo','tú','él','ella','nosotros','vosotros','ellos','ellas'];
const SY_HINTS={me:'mig',te:'dig',nos:'os',os:'jer'};
const SY_MARTA=TRAINING_SYMBOL_BANK.find(row=>trainingSymbolSentence(row)==='Marta enseña las fotos a sus amigos.');
function syTask(level,subject,person,inf,da,d,dCode,i,iCode){
 const forms=SY_FORMS[inf].split(' '),verb=forms[[0,1,2,2,3,4,5,5][SY_PEOPLE.indexOf(person)]];
 const chunks=[];
 if(subject)chunks.push({role:'s',text:subject});
 for(const [role,code] of [['i',iCode],['d',dCode]])if(SY_HINTS[code])chunks.push({role,text:'['+SY_HINTS[code]+']'});
 chunks.push({role:'v',text:chunks.length?verb:verb[0].toUpperCase()+verb.slice(1)});
 if(d)chunks.push({role:'d',text:d});
 if(i)chunks.push({role:'i',text:i});
 return {level,person,inf,forms,verb,chunks,da,hidden:subject?'':person,
  d:dCode?['Hvem eller hvad retter handlingen sig mod?',d||SY_HINTS[dCode],dCode]:null,
  i:iCode?['Hvem er modtageren?',i||SY_HINTS[iCode],iCode]:null};
}
const SY_TASKS=[
 syTask('one','Marta','ella','ver','Marta ser billedet.','la foto','fs'),
 syTask('one','Marta','ella','ver','Marta ser billederne.','las fotos','fp'),
 syTask('one','Marta y Ana','ellas','ver','Marta og Ana ser billederne.','las fotos','fp'),
 syTask('one','','yo','ver','Jeg ser Marta.','a Marta','fs'),
 syTask('one','','tú','ver','Du ser Marta.','a Marta','fs'),
 syTask('one','Ana','ella','escribir','Ana skriver til Pablo.',null,null,'a Pablo','s'),
 syTask('two','Marta','ella','enseñar',SY_MARTA.da,trainingSymbolText(SY_MARTA,'d'),SY_MARTA.d[2],trainingSymbolText(SY_MARTA,'i'),SY_MARTA.i[2]),
 syTask('two','Marta y Ana','ellas','enseñar','Marta og Ana viser billederne til deres venner.','las fotos','fp','a sus amigos','p'),
 syTask('two','Marta y Ana','ellas','enseñar','Marta og Ana viser bogen til deres venner.','el libro','ms','a sus amigos','p'),
 syTask('two','Nosotros','nosotros','dar','Vi giver brevene til Ana.','las cartas','fp','a Ana','s'),
 syTask('two','Vosotros','vosotros','dar','I giver brevene til Ana.','las cartas','fp','a Ana','s'),
 syTask('two','Vosotros','vosotros','dar','I giver bøgerne til Ana.','los libros','mp','a Ana','s'),
 syTask('mix','Pablo','él','ver','Pablo ser mig.',null,'me'),
 syTask('mix','Ana','ella','dar','Ana giver jer bogen.','el libro','ms',null,'os'),
 syTask('mix','Mis amigos','ellos','ver','Mine venner ser dig.',null,'te'),
 syTask('mix','','yo','enseñar','Jeg viser dig billederne.','las fotos','fp',null,'te'),
 syTask('mix','Marta','ella','ver','Marta ser os.',null,'nos'),
 syTask('mix','','tú','dar','Du giver mig brevet.','la carta','fs',null,'me'),
 syTask('mix','Ana y Pablo','ellos','ver','Ana og Pablo ser jer.',null,'os'),
 syTask('mix','Luis','él','enseñar','Luis viser os bøgerne.','los libros','mp',null,'nos'),
 syTask('mix','','yo','escribir','Jeg skriver til mine venner.',null,null,'a mis amigos','p'),
 syTask('mix','Ana','ella','dar','Ana giver gaven til Luis.','el regalo','ms','a Luis','s')
].map((task,id)=>({...task,id}));
function syShuffle(words){
 const out=[...new Set(words)];
 for(let n=out.length-1;n>0;n--){const j=Math.floor(Math.random()*(n+1));[out[n],out[j]]=[out[j],out[n]]}
 return out;
}
function sySteps(row){
 const subject=trainingSymbolText(row,'s'),d=trainingSymbolPronoun(row,'d'),i=trainingSymbolPronoun(row,'i');
 const steps=[];
 if(row.hidden)steps.push({title:'1. Hvem er det skjulte subjekt?',answer:row.person,options:SY_PEOPLE,why:'Se på den danske sætning. '+row.da.split(' ')[0]+' svarer til '+row.person+'.'});
 steps.push({title:'2. Bøj '+row.inf+' i nutid',answer:row.verb,options:syShuffle(row.forms),
  why:(subject&&subject.toLowerCase()!==row.person?subject+' svarer til '+row.person:row.person)+' → '+row.verb+'. Det er subjektet, der styrer verbets form.'});
 for(const role of ['d','i']){
  if(!row[role])continue;
  const code=row[role][2],part=trainingSymbolText(row,role),direct=role==='d',answer=direct?d:i;
  const why=SY_HINTS[code]?part+' svarer til '+answer:direct?part+' er '+TRAINING_SYMBOL_FORMS[code]+', så du skal bruge '+answer:part+' er '+(code==='p'?'flertal':'ental')+', så du skal bruge '+answer;
  steps.push({title:'3. Vælg '+(direct?'direkte △':'indirekte □')+' pronomen for '+part,answer,options:direct?['me','te','lo','la','nos','os','los','las']:['me','te','le','nos','os','les'],why:why+'.'});
 }
 const answer=[...trainingSymbolPair(row),row.verb];
 steps.push({title:'4. Byg sætningen',answer,options:syShuffle([...answer,i,d,'se',d&&d==='la'?'lo':'la',i==='le'?'les':'le',...syShuffle(row.forms.filter(v=>v!==row.verb)).slice(0,2)].filter(Boolean))});
 return steps;
}
function syStepPick(value){
 const state=trainingSymbols,row=trainingSymbolNow(),step=state.steps[state.question];
 if(state.solved||!step.options.includes(value))return;
 const build=Array.isArray(step.answer),expected=build?step.answer[state.parts.length]:step.answer;
 state.hint='';
 if(value!==expected){
  state.clean=false;
  if(!build)state.hint=step.why;
  else if(state.parts.length===step.answer.length-1)state.hint=row.person+' → '+row.verb+'.';
  else if(row.forms.includes(value))state.hint='Sæt pronomenerne før verbet.';
  else if(expected==='se'&&value===trainingSymbolPronoun(row,'i'))state.hint=value+' bliver til se foran '+step.answer[1]+'.';
  else if(row.i&&row.d&&!state.parts.length&&value===trainingSymbolPronoun(row,'d'))state.hint='Sæt □ før △.';
  else state.hint='Her skal du bruge '+expected+'.'+(expected==='se'?' Le og les bliver til se foran lo, la, los og las.':'');
  return;
 }
 if(build)state.parts.push(value);
 state.solved=!build||state.parts.length===step.answer.length;
}
function syMasked(row){
 return {...row,chunks:row.chunks.map(chunk=>chunk.role==='v'?{...chunk,text:'____'}:chunk)};
}
function syStepHtml(row){
 const state=trainingSymbols,step=state.steps[state.question],build=Array.isArray(step.answer);
 const context=build?'<div class="sy-result"><span>Vælg ordene i rækkefølge</span><strong lang="es">'+
  esc(state.solved?trainingSymbolResult(row):[trainingSymbolText(row,'s'),...state.parts,...Array(step.answer.length-state.parts.length).fill('____')].filter(Boolean).join(' '))+'</strong></div>':
  trainingSymbolsSentenceHtml(step.answer===row.person||step.answer===row.verb&&!state.solved?syMasked(row):row);
 const options=step.options.map(word=>{
  const selected=build?state.parts.includes(word):state.solved&&word===step.answer;
  return `<button type="button" class="sy-option${selected?' is-right':''}" lang="es" data-sy-step="${word}" ${selected||state.solved?'disabled':''}>${word}</button>`;
 }).join('');
 const note=state.solved?trainingSymbolsGood(build?'Rigtigt!':step.why):state.hint?`<div class="sy-note is-wrong" role="status"><p>${trainingSymbolCopy(state.hint)} Prøv igen.</p></div>`:'';
 return `<div class="sy-ask"><h2>${trainingSymbolCopy(step.title)}</h2></div>${context}${trainingSymbolsDanishHtml(row)}<div class="sy-options sy-step">${options}</div>${note}${state.solved?trainingSymbolsNextHtml(build?trainingSymbolsOnward():'Videre'):''}`;
}

function trainingSymbol(id){return TRAINING_SYMBOLS.find(symbol=>symbol.id===id)}
function trainingSymbolPlace(sentence,role){return sentence.chunks.findIndex(chunk=>chunk.role===role)}
function trainingSymbolText(sentence,role){return sentence.chunks[trainingSymbolPlace(sentence,role)]?.text||''}
// The pronoun for △ or □; '' where there is none to pick (no such part, or it is a pronoun already).
function trainingSymbolPronoun(sentence,role){if(SY_HINTS[sentence[role]?.[2]])return sentence[role][2];return role==='d'?TRAINING_SYMBOL_DIRECT[sentence.d?.[2]]||'':TRAINING_SYMBOL_INDIRECT[sentence.i?.[2]]||''}
function trainingSymbolSentence(sentence){return sentence.chunks.map(chunk=>chunk.text).join(' ')+'.'}
// The pronouns as they stand before the verb: □ first, and le/les as se before lo, la, los, las.
function trainingSymbolPair(sentence){const d=trainingSymbolPronoun(sentence,'d'),i=trainingSymbolPronoun(sentence,'i');return [/^les?$/.test(i)&&/^l[oa]s?$/.test(d)?'se':i,d].filter(Boolean)}
// The sentence with the pronouns in. A verb that began it gets a small letter.
function trainingSymbolResult(sentence){
 const words=[],first=sentence.chunks[0];
 for(const chunk of sentence.chunks){
  if(['d','i'].includes(chunk.role)&&trainingSymbolPronoun(sentence,chunk.role))continue;
  if(chunk.role==='v')words.push(...trainingSymbolPair(sentence));
  words.push(chunk===first&&chunk.role==='v'?chunk.text.charAt(0).toLowerCase()+chunk.text.slice(1):chunk.text);
 }
 const text=words.join(' ');return text.charAt(0).toUpperCase()+text.slice(1)+'.';
}
// What is asked after the symbols: the pronoun for △, for □, and both together.
function trainingSymbolQuestions(sentence){
 const d=trainingSymbolPronoun(sentence,'d'),i=trainingSymbolPronoun(sentence,'i'),list=['lo','la','los','las','le','les'],asked=[];
 if(d)asked.push({kind:'d',right:d,options:list});
 if(i)asked.push({kind:'i',right:i,options:list});
 // Turned by the sentence's number, so the right pair has no fixed place and still stands still while the page is drawn anew.
 if(d&&i){const pairs=[`${i} ${d}`,`se ${d}`,`${d} ${i}`,`${d} se`],turn=sentence.id*3%4;asked.push({kind:'both',right:'se '+d,options:[...pairs.slice(turn),...pairs.slice(0,turn)]})}
 return asked;
}
// Whether a symbol is right: on its part, or said not to be there. A hidden subject may also be put on the verb, which has it.
function trainingSymbolRight(sentence,role,mark){
 const place=trainingSymbolPlace(sentence,role),verb=trainingSymbolPlace(sentence,'v');
 return place>=0?mark===place:mark==='none'||role==='s'&&mark===verb;
}
// The first wrong symbol in the order they are found, and why: one thing at a time, never the answer itself.
function trainingSymbolError(sentence,marks){
 let symbol=TRAINING_SYMBOLS.find(one=>!trainingSymbolRight(sentence,one.id,marks[one.id]));if(!symbol)return null;
 // △ said not to be there while □ stands on it: that □ is the mistake to talk about (a + person, and me, te, nos, os).
 if(symbol.id==='d'&&marks.d==='none'&&typeof marks.i==='number'&&marks.i===trainingSymbolPlace(sentence,'d'))symbol=trainingSymbol('i');
 const role=symbol.id,mark=marks[role],there=trainingSymbolPlace(sentence,role)>=0,question=sentence[role]?.[0]||'';
 const chunk=typeof mark==='number'?sentence.chunks[mark]:null,words=chunk?`*${chunk.text}*`:'',ask=there&&question?` Spørg: **${question}**`:'';
 let text='';
 if(!chunk)text=`Der er et ${symbol.name.toLowerCase()} i sætningen.${ask}`;
 else if(role==='s'&&!there)text=`${words} udfører ikke handlingen. Subjektet står ikke som et ord her: se på verbets endelse, *${trainingSymbolText(sentence,'v')}*.`;
 else if(chunk.role==='v')text=`${words} er selve handlingen.${ask||' Verbet får intet symbol.'}`;
 else if(!chunk.role)text=`${words} fortæller hvor eller hvornår. Det er ikke et af de tre led.${ask}`;
 else if(chunk.role==='s')text=`${words} er den, der udfører handlingen.${ask}`;
 else if(role==='s')text=`${words} udfører ikke handlingen.${ask}`;
 else if(role==='d')text=`${words} er modtageren, ikke selve genstanden.${ask}`;
 else if(/^(me|te|nos|os)$/.test(chunk.text))text=`${words} kan være både △ og □. Her bliver der ikke givet, sagt eller vist noget til nogen. Spørg i stedet: **${sentence.d[0]}**`;
 else if(/^al? /.test(chunk.text))text=`**a + person** er ikke altid □. Her bliver der ikke givet, sagt eller vist noget til personen: ${words} er selv den, handlingen går ud over.`;
 else text=there?`${words} er det, der bliver givet, sagt eller vist. Det er ikke modtageren.${ask}`:`${words} er ikke en modtager. Det er selve genstanden for handlingen: **${question||sentence.d[0]}**`;
 return {role,mark,text};
}
// Why a pronoun is wrong, without saying which is right.
function trainingSymbolPronounWhy(sentence,question,picked){
 if(question.kind==='both'){
  const [first]=picked.split(' ');
  return /^les?$/.test(first)?`*${first}* kan ikke stå foran *${trainingSymbolPronoun(sentence,'d')}*. Hvad bliver le og les til foran lo, la, los og las?`:'Rækkefølgen er omvendt: □ står altid før △.';
 }
 const part=`*${trainingSymbolText(sentence,question.kind)}*`;
 if(question.kind==='d'){
  if(picked==='le'&&sentence.d[2]==='ms'&&/^al? /.test(trainingSymbolText(sentence,'d')))return `I Spanien siger mange *le* om en mand, men i skemaet er △ hankøn ental en anden form. Vælg mellem lo, la, los og las.`;
  return /^les?$/.test(picked)?`*${picked}* er til □, modtageren. ${part} er △: vælg mellem lo, la, los og las.`:`${part} er ${TRAINING_SYMBOL_FORMS[sentence.d[2]]}. *${picked}* passer ikke til det.`;
 }
 return /^l[oa]s?$/.test(picked)?`*${picked}* er til △. ${part} er □, modtageren: vælg mellem le og les.`:`${part} er ${sentence.i[2]==='s'?'én person':'flere personer'}. *${picked}* passer ikke til det.`;
}
function trainingSymbolPronounSaid(sentence,question){
 if(question.kind==='both')return `**${question.right}**: □ står før △, og *${trainingSymbolPronoun(sentence,'i')}* bliver til *se* foran *${trainingSymbolPronoun(sentence,'d')}*.`;
 const part=`*${trainingSymbolText(sentence,question.kind)}*`;
 return question.kind==='d'?`**${question.right}**: ${part} er △, ${TRAINING_SYMBOL_FORMS[sentence.d[2]]}.`:`**${question.right}**: ${part} er □, ${sentence.i[2]==='s'?'én person':'flere personer'}.`;
}
// A round's sentences: those not seen for longest first, in a mixed order.
const TRAINING_SYMBOL_ROUND=8;
function trainingSymbolPool(kind,level){return TRAINING_SYMBOL_BANK.filter(sentence=>(level==='all'||sentence.level===level)&&(kind!=='pronoun'||trainingSymbolQuestions(sentence).length))}
function trainingSymbolRound(kind,level,seen=[],random=Math.random){
 const shuffled=trainingSymbolPool(kind,level).map(sentence=>[random(),sentence]).sort((one,other)=>one[0]-other[0]).map(([,sentence])=>sentence);
 return shuffled.sort((one,other)=>seen.indexOf(one.id)-seen.indexOf(other.id)).slice(0,TRAINING_SYMBOL_ROUND).map(sentence=>sentence.id);
}

// ---- The page (view "symbols") and its card on the grammar page ----
// marks: each symbol's part (its number), 'none' (not in the sentence) or null (not put yet). phase: mark, marked, pronoun, done, end.
const trainingSymbols={...{kind:'all',level:'1',sheet:false,seen:[]},...trainingStored('symbols',{}),course:'one',round:null,at:0,right:0,missed:[]};
function trainingSymbolsStore(){const {kind,level,sheet,seen}=trainingSymbols;trainingStore('symbols',{kind,level,sheet,seen})}
function trainingSymbolsFits(subject){return /^spansk\b/i.test(String(subject||'').trim())}
function trainingSymbolSvg(id){return `<svg class="sy-mark" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linejoin="round" aria-hidden="true">${{s:'<circle cx="12" cy="12" r="8.500"/>',d:'<path d="M12 3.800 21 20H3z"/>',i:'<rect x="4" y="4" width="16" height="16" rx="1"/>'}[id]}</svg>`}
// The symbols in a text as drawings, so they look the same everywhere; *words* and **words** as elsewhere in Træning.
function trainingSymbolCopy(text){
 const html=typeof trainingInlineMarkup==='function'?trainingInlineMarkup(text):esc(text);
 return html.replace(/[○△□]/g,sign=>`<span class="sy-sign is-${{'○':'s','△':'d','□':'i'}[sign]}">${trainingSymbolSvg({'○':'s','△':'d','□':'i'}[sign])}</span>`);
}
function trainingSymbolsCardHtml(subject,skill){
 if(skill!=='grammar'||!trainingSymbolsFits(subject))return '';
 return `<button type="button" class="gr-group-card sy-card-open" data-sy-open><span class="gr-group-card-icon">${trainingSymbolSvg('d')}</span><span class="gr-group-card-body"><span class="gr-group-card-head"><strong class="gr-group-card-text">Subjekt og objekter</strong><span class="gr-group-card-count sy-signs">${TRAINING_SYMBOLS.map(symbol=>`<span class="sy-sign is-${symbol.id}">${trainingSymbolSvg(symbol.id)}</span>`).join('')}</span></span><small class="gr-group-card-line">Sæt cirkel, trekant og firkant på sætningen, og vælg lo, la, le eller se</small></span>${trainingHubIcon('chevron')}</button>`;
}
function trainingSymbolNow(){const state=trainingSymbols,id=state.round?.[state.at];return id===undefined?null:(state.kind==='steps'?SY_TASKS:TRAINING_SYMBOL_BANK)[id]}
function trainingSymbolsBegin(){
 const state=trainingSymbols,sentence=trainingSymbolNow();
 Object.assign(state,{marks:{s:null,d:null,i:null},active:'s',error:null,checked:false,danish:false,question:0,picked:'',wrong:[],clean:true});
 state.phase=!sentence?'end':state.kind==='pronoun'?'pronoun':'mark';
 if(sentence&&state.kind==='steps'){
  Object.assign(state,{steps:sySteps(sentence),parts:[],solved:false,hint:'',danish:true});
  trainingSymbolsStore();
 }else if(sentence){state.seen=[...state.seen.filter(id=>id!==sentence.id),sentence.id];trainingSymbolsStore()}
}
function trainingSymbolsRound(ids=null){
 const state=trainingSymbols;if(state.kind==='steps'){
  const pool=SY_TASKS.filter(row=>row.level===state.course).map(row=>row.id);
  state.round=ids||(state.course==='mix'?syShuffle(pool):pool);
 }else state.round=ids||trainingSymbolRound(state.kind,state.level,state.seen);
 state.at=0;state.right=0;state.missed=[];trainingSymbolsBegin();
}
function trainingSymbolsOpen(){
 const state=trainingSymbols;
 if(!TRAINING_SYMBOL_KINDS.some(kind=>kind.id===state.kind))state.kind='all';if(!TRAINING_SYMBOL_LEVELS.some(level=>level.id===state.level))state.level='1';
 if(!Array.isArray(state.seen))state.seen=[];
 trainingSymbolsRound();trainingCloseMenu();trainingCloseOverlay();trainingSetView('symbols');trainingPaintSessionBar();
}
// A symbol put on a part, or said not to be there; then the next one not put yet. Pressed again the symbol is taken away.
function trainingSymbolsPut(place){
 const state=trainingSymbols,marks=state.marks,role=state.active;if(state.phase!=='mark')return;
 state.error=null;state.checked=false;
 if(marks[role]===place){marks[role]=null;return}
 if(typeof place==='number')for(const other of Object.keys(marks))if(marks[other]===place)marks[other]=null;
 marks[role]=place;
 const next=TRAINING_SYMBOLS.find(symbol=>marks[symbol.id]===null);if(next)state.active=next.id;
}
// A symbol the sentence has no part for is left unput (20.12.2026, asked for: all three had to be put or said not to be
// there before the check, and most sentences have only two of them). One put is enough to check.
function trainingSymbolsReady(){return Object.values(trainingSymbols.marks||{}).some(mark=>mark!==null)}
function trainingSymbolsGiven(){return Object.fromEntries(Object.entries(trainingSymbols.marks).map(([role,mark])=>[role,mark===null?'none':mark]))}
function trainingSymbolsCheck(){
 const state=trainingSymbols,sentence=trainingSymbolNow();if(state.phase!=='mark'||!sentence||!trainingSymbolsReady())return;
 if(state.kind==='steps'&&Object.values(state.marks).includes(null))return;
 if(state.kind==='steps'&&sentence.hidden&&typeof state.marks.s==='number'){
  state.error={role:'s',mark:state.marks.s,text:'Subjektet er skjult. Vælg “Står der ikke” og find personen ud fra dansk bagefter.'};
 }else if(state.kind==='steps'){
  const role=['s','d','i'].find(id=>!trainingSymbolRight(sentence,id,state.marks[id]));
  const mark=state.marks[role],chunk=sentence.chunks[mark];
  const text=chunk?.role==='v'?'Det tomme felt er verbet. Vælg et andet led.':
   role==='s'?'Se på den danske sætning. Hvem udfører handlingen?':
   role==='i'&&chunk?.role==='d'&&chunk.text.startsWith('a ')?'Spørg, hvem der bliver set. Her markerer a en person, der er direkte objekt.':
   role==='d'?'Hvem eller hvad retter handlingen sig mod? Lad modtageren stå for sig.':
   'Hvem modtager noget? Hvis der ikke er en modtager, vælg “Står der ikke”.';
  state.error=role?{role,mark,text}:null;
 }else state.error=trainingSymbolError(sentence,trainingSymbolsGiven());
 state.checked=true;
 if(state.error){state.clean=false;state.active=state.error.role}else state.phase=state.kind==='steps'?'step':'marked';
}
function trainingSymbolsShow(){
 const state=trainingSymbols,sentence=trainingSymbolNow();if(!sentence)return;state.clean=false;
 if(state.phase==='mark'){for(const symbol of TRAINING_SYMBOLS){const place=trainingSymbolPlace(sentence,symbol.id);state.marks[symbol.id]=place>=0?place:'none'}state.error=null;state.phase='marked'}
 else if(state.phase==='pronoun')state.picked=trainingSymbolQuestions(sentence)[state.question].right;
}
function trainingSymbolsPick(value){
 const state=trainingSymbols,question=trainingSymbolNow()&&trainingSymbolQuestions(trainingSymbolNow())[state.question];
 if(state.phase!=='pronoun'||!question||state.picked===question.right||!question.options.includes(value))return;
 state.picked=value;if(value!==question.right){state.clean=false;state.wrong=[...state.wrong,value]}
}
// On: from the symbols to the pronouns, from one pronoun to the next, and to the next sentence.
function trainingSymbolsNext(){
 const state=trainingSymbols,sentence=trainingSymbolNow(),questions=sentence&&state.kind!=='steps'?trainingSymbolQuestions(sentence):[];if(!sentence)return;
 if(state.phase==='step'){
  if(!state.solved)return;
  if(state.question+1<state.steps.length){state.question++;state.solved=false;state.hint='';return}
 }else if(state.phase==='marked'&&state.kind==='all'&&questions.length){Object.assign(state,{phase:'pronoun',question:0,picked:'',wrong:[]});return}
 else if(state.phase==='pronoun'){
  if(state.picked!==questions[state.question]?.right)return;
  if(state.question<questions.length-1){Object.assign(state,{question:state.question+1,picked:'',wrong:[]});return}
 }else if(state.phase!=='marked')return;
 if(state.clean)state.right++;else state.missed.push(sentence.id);
 state.at++;trainingSymbolsBegin();
}
function trainingSymbolsTable(sentence){
 const rows=TRAINING_SYMBOLS.map(symbol=>{
  const part=sentence[symbol.id];if(!part)return '';
  const hidden=symbol.id==='s'&&sentence.hidden,words=hidden?`(${sentence.hidden})`:trainingSymbolText(sentence,symbol.id);
  return `<tr><th scope="row"><span class="sy-sign is-${symbol.id}">${trainingSymbolSvg(symbol.id)}</span><span lang="es">${esc(words)}</span></th><td>${symbol.name}</td><td>${esc(part[0])} → <strong>${esc(part[1])}</strong>${hidden?`<small>Det står i verbet: <i lang="es">${esc(trainingSymbolText(sentence,'v').toLowerCase())}</i></small>`:''}</td></tr>`;
 }).join('');
 return `<table class="sy-table">${rows}</table>`;
}
function trainingSymbolsSheetHtml(){
 const sign=id=>`<span class="sy-sign is-${id}">${trainingSymbolSvg(id)}</span>`;
 const pronouns=[['mig','me','me'],['dig','te','te'],['ham / den','lo','le'],['hende / den','la','le'],['os','nos','nos'],['jer','os','os'],['dem','los / las','les']];
 return `<div class="sy-sheet" id="sySheet"><section><h3>Altid i denne rækkefølge</h3><div class="sy-scroll"><table class="sy-table"><thead><tr><th scope="col">Sætningsled</th><th scope="col">Spørg</th><th scope="col">Hvad betyder det?</th><th scope="col">Pronominer</th></tr></thead><tbody>${TRAINING_SYMBOLS.map((symbol,index)=>`<tr><th scope="row">${index+1}. ${sign(symbol.id)}${symbol.name}</th><td>${symbol.ask}</td><td>${symbol.means}</td><td lang="es">${symbol.pronouns}</td></tr>`).join('')}</tbody></table></div></section>
<section><h3>Vælg pronomen</h3><div class="sy-scroll"><table class="sy-table is-pronouns"><thead><tr><th scope="col">Person</th><th scope="col">${sign('d')}Direkte</th><th scope="col">${sign('i')}Indirekte</th></tr></thead><tbody>${pronouns.map(([who,d,i])=>`<tr><th scope="row">${who}</th><td lang="es">${d}</td><td lang="es">${i}</td></tr>`).join('')}</tbody></table></div></section>
<section><h3>Husk</h3><ul><li>${trainingSymbolCopy('**a + person** er ikke altid □. *Veo a María* → *La veo*: María er △. *Doy un libro a María* → *Le doy un libro*: María er □, for hun får bogen.')}</li><li>${trainingSymbolCopy('*le* og *les* bliver til *se* foran *lo, la, los, las*: *Le doy el libro* → *Se lo doy*.')}</li><li>${trainingSymbolCopy('Pronomenerne står lige foran det bøjede verbum, □ før △: *Me lo da*.')}</li><li>${trainingSymbolCopy('I daglig tale siger man ofte □ to gange: *Pedro **le** da un libro a María*.')}</li></ul></section></div>`;
}
function trainingSymbolsSentenceHtml(sentence){
 const state=trainingSymbols,marking=state.phase==='mark',shown=marking?state.marks:null;
 const role=index=>marking?Object.keys(shown).find(id=>shown[id]===index)||'':['s','d','i'].includes(sentence.chunks[index].role)?sentence.chunks[index].role:'';
 const asked=state.phase==='pronoun'?trainingSymbolQuestions(sentence)[state.question]?.kind:'';
 return `<div class="sy-sentence" lang="es" role="group" aria-label="Sætningen">${sentence.chunks.map((chunk,index)=>{
  const id=role(index),wrong=marking&&state.error&&state.error.mark===index,text=esc(chunk.text)+(index===sentence.chunks.length-1?'.':''),top=`<span class="sy-top" aria-hidden="true">${id?trainingSymbolSvg(id):''}</span>`,said=id?`<span class="sr-only" lang="da"> (${trainingSymbol(id).name.toLowerCase()})</span>`:'';
  const cls=`sy-chunk${id?' is-'+id:''}${wrong?' is-wrong':''}${asked&&(asked==='both'&&id&&id!=='s'||asked===id)?' is-asked':''}`;
  return marking?`<button type="button" class="${cls}" data-sy-put="${index}" aria-pressed="${!!id}">${top}<span>${text}</span>${said}</button>`:`<span class="${cls}">${top}<span>${text}</span>${said}</span>`;
 }).join('')}</div>`;
}
function trainingSymbolsDanishHtml(sentence){const open=trainingSymbols.danish||trainingSymbols.phase!=='mark';return open?`<p class="sy-danish" lang="da">${esc(sentence.da)}</p>`:'<button type="button" class="tr-link sy-link" data-sy-danish>Vis på dansk</button>'}
function trainingSymbolsMarkHtml(sentence){
 const state=trainingSymbols,now=trainingSymbol(state.active),number=TRAINING_SYMBOLS.indexOf(now)+1;
 const palette=TRAINING_SYMBOLS.map(symbol=>{const mark=state.marks[symbol.id];return `<button type="button" class="sy-tool is-${symbol.id}${symbol.id===state.active?' is-on':''}" data-sy-symbol="${symbol.id}" aria-pressed="${symbol.id===state.active}">${trainingSymbolSvg(symbol.id)}<span><strong>${symbol.name}</strong><small>${mark===null?'Ikke sat':mark==='none'?'Står der ikke':esc(sentence.chunks[mark].text)}</small></span></button>`}).join('');
 const error=state.error?`<div class="sy-note is-wrong" role="status"><span class="sy-sign is-${state.error.role}">${trainingSymbolSvg(state.error.role)}</span><p>${trainingSymbolCopy(state.error.text)}</p></div>`:'';
 const guided=state.kind==='steps';
 if(guided)sentence=syMasked(sentence);
 return `${guided?'<div class="sy-ask"><h2>1. Find sætningsleddene</h2><p>____ er verbet '+sentence.inf+'. Vælg “Står der ikke” for skjulte eller manglende led.</p></div>':''}<div class="sy-tools" role="group" aria-label="Symboler">${palette}</div><div class="sy-ask"><h2>${guided?'':number+'. '}${now.step}</h2><p>${now.ask}</p></div>${trainingSymbolsSentenceHtml(sentence)}${trainingSymbolsDanishHtml(sentence)}${error}
<div class="sy-foot">${guided?'<button type="button" class="sy-quiet" data-sy-absent>Står der ikke</button>':state.error?'<button type="button" class="sy-quiet" data-sy-show>Vis svaret</button>':''}<button type="button" class="gr-start" data-sy-check ${(guided?Object.values(state.marks).every(mark=>mark!==null):trainingSymbolsReady())&&!state.error?'':'disabled'}><span>Tjek</span></button></div>`;
}
function trainingSymbolsGood(text){return `<div class="sy-note is-right" role="status">${trainingHubIcon('check')}<p>${trainingSymbolCopy(text)}</p></div>`}
function trainingSymbolsNextHtml(label){return `<div class="sy-foot"><button type="button" class="gr-start" data-sy-next><span>${label}</span>${trainingHubIcon('arrow')}</button></div>`}
function trainingSymbolsOnward(){return trainingSymbols.at<trainingSymbols.round.length-1?'Næste sætning':'Se, hvordan det gik'}
function trainingSymbolsMarkedHtml(sentence){
 const state=trainingSymbols,more=state.kind==='all'&&trainingSymbolQuestions(sentence).length;
 return `${trainingSymbolsSentenceHtml(sentence)}${trainingSymbolsDanishHtml(sentence)}${trainingSymbolsGood(state.clean?'**Rigtigt.** Alle symbolerne sidder, hvor de skal.':state.checked?'**Nu sidder symbolerne rigtigt.**':'Sådan skal symbolerne sidde.')}${trainingSymbolsTable(sentence)}${trainingSymbolsNextHtml(more?'Vælg pronomen':trainingSymbolsOnward())}`;
}
function trainingSymbolsPronounHtml(sentence){
 const state=trainingSymbols,questions=trainingSymbolQuestions(sentence),question=questions[state.question],right=state.picked===question.right,last=state.question===questions.length-1;
 const part=role=>`**${trainingSymbolText(sentence,role)}**`;
 const ask=question.kind==='both'?'Hvordan står de to pronominer sammen foran verbet?':`Hvilket pronomen kan stå i stedet for ${question.kind==='d'?'△':'□'} ${part(question.kind)}?`;
 const options=question.options.map(option=>`<button type="button" class="sy-option${right&&option===question.right?' is-right':state.wrong.includes(option)?' is-wrong':''}" lang="es" data-sy-pick="${option}" ${right||state.wrong.includes(option)?'disabled':''}>${option}</button>`).join('');
 const note=right?trainingSymbolsGood(trainingSymbolPronounSaid(sentence,question)):state.picked?`<div class="sy-note is-wrong" role="status">${trainingHubIcon('close')}<p>${trainingSymbolCopy(trainingSymbolPronounWhy(sentence,question,state.picked))}</p></div>`:'';
 const result=right&&last?`<div class="sy-result"><span>Med pronomen</span><strong lang="es">${esc(trainingSymbolResult(sentence))}</strong></div>`:'';
 return `<div class="sy-ask"><h2>${trainingSymbolCopy(ask)}</h2></div>${trainingSymbolsSentenceHtml(sentence)}${trainingSymbolsDanishHtml(sentence)}<div class="sy-options${question.kind==='both'?' is-pairs':''}" role="group" aria-label="Pronominer">${options}</div>${note}${result}${right?trainingSymbolsNextHtml(last?trainingSymbolsOnward():'Videre'):state.picked?'<div class="sy-foot"><button type="button" class="sy-quiet" data-sy-show>Vis svaret</button></div>':''}`;
}
function trainingSymbolsEndHtml(){
 const state=trainingSymbols,total=state.round.length,missed=state.missed;
 return `<div class="sy-ask"><h2>${state.right} af ${total} rigtige i første forsøg</h2>${missed.length?'<p>De her drillede:</p>':'<p>Prøv et sværere niveau, eller tag en runde mere.</p>'}</div>${missed.length?`<ul class="sy-missed">${missed.map(id=>{const sentence=(state.kind==='steps'?SY_TASKS:TRAINING_SYMBOL_BANK)[id],pronouns=state.kind==='steps'||trainingSymbolQuestions(sentence).length&&state.kind!=='mark';return `<li><strong lang="es">${esc(trainingSymbolSentence(sentence))}</strong>${pronouns?`<span lang="es">${esc(trainingSymbolResult(sentence))}</span>`:''}</li>`}).join('')}</ul>`:''}
<div class="sy-foot">${state.kind==='steps'&&state.course!=='mix'?'<button type="button" class="gr-start" data-sy-course="'+(state.course==='one'?'two':'mix')+'">Næste niveau</button>':''}${missed.length?'<button type="button" class="sy-quiet" data-sy-round>Ny runde</button><button type="button" class="gr-start" data-sy-again><span>Øv dem igen</span></button>':'<button type="button" class="gr-start" data-sy-round><span>Ny runde</span></button>'}</div>`;
}
function trainingSymbolsPageHtml(){
 const state=trainingSymbols,sentence=trainingSymbolNow(),kind=TRAINING_SYMBOL_KINDS.find(one=>one.id===state.kind);
 const tabs=TRAINING_SYMBOL_KINDS.map(one=>`<button type="button" class="ts-group${one.id===state.kind?' is-on':''}" data-sy-kind="${one.id}" aria-pressed="${one.id===state.kind}">${trainingSymbolCopy(one.title)}</button>`).join('');
 const guided=state.kind==='steps',selected=guided?state.course:state.level;
 const levels=(guided?SY_LEVELS:TRAINING_SYMBOL_LEVELS).map(level=>`<button type="button" class="gr-topic${level.id===selected?' is-on':''}" data-sy-${guided?'course':'level'}="${level.id}" aria-pressed="${level.id===selected}"><span>${guided||level.id==='all'?'':level.id+'. '}${esc(level.name)}</span></button>`).join('');
 const body=state.phase==='end'||!sentence?trainingSymbolsEndHtml():state.phase==='step'?syStepHtml(sentence):state.phase==='mark'?trainingSymbolsMarkHtml(sentence):state.phase==='marked'?trainingSymbolsMarkedHtml(sentence):trainingSymbolsPronounHtml(sentence);
 const total=state.round.length,count=sentence?`<div class="sy-count"><span>Sætning ${state.at+1} af ${total}</span><span class="sy-bar" aria-hidden="true"><i style="width:${Math.round(state.at/total*100)}%"></i></span></div>`:'';
 return `<div class="gr sy-page" data-no-word-help><header class="gr-head is-back"><button type="button" class="tr-link tr-back" data-sy-back aria-label="Tilbage til Grammatik">${trainingHubIcon('chevron')}<span>Grammatik</span></button><h1>Subjekt og objekter</h1><p class="gr-lead">${trainingSymbolCopy(kind.lead)}</p></header>
<nav class="ts-groups" aria-label="Øvelse">${tabs}</nav><div class="gr-topics" role="group" aria-label="Niveau">${levels}</div>
<section class="sy-card" aria-label="Øvelse">${count}${body}</section>
<button type="button" class="sy-sheet-toggle" data-sy-sheet aria-expanded="${!!state.sheet}" aria-controls="sySheet">${trainingHubIcon('book')}<span>Huskeskema</span>${trainingHubIcon('chevron')}</button>${state.sheet?trainingSymbolsSheetHtml():''}</div>`;
}
function trainingPaintSymbols(){
 const box=trainingState.root?.querySelector?.('#trainingSymbols');if(!box)return;
 const on=trainingState.view==='symbols';if(box.hidden===on)box.hidden=!on;if(!on)return;
 if(!trainingSymbols.round)trainingSymbolsRound();
 const html=trainingSymbolsPageHtml();if(box._html===html)return;
 // Drawn again, the button pressed keeps the keyboard; when it is gone, the one that goes on has it.
 const held=box.contains?.(document.activeElement)?[...document.activeElement.attributes].find(one=>one.name.startsWith('data-sy-')):null;
 box.innerHTML=html;box._html=html;
 if(held){const same=box.querySelector(`[${held.name}="${held.value}"]:not(:disabled)`)||box.querySelector('[data-sy-next],[data-sy-check]:not(:disabled),.sy-options button:not(:disabled),.sy-sentence button');same?.focus?.({preventScroll:true})}
}
function trainingSymbolsClick(find){
 if(find('[data-sy-open]')){trainingSymbolsOpen();return true}
 if(trainingState.view!=='symbols')return false;
 const state=trainingSymbols;let node;
 if(find('[data-sy-back]')){trainingOpenSetup('grammar');return true}
 if((node=find('[data-sy-kind]'))){if(state.kind!==node.dataset.syKind){state.kind=node.dataset.syKind;trainingSymbolsRound()}}
 else if((node=find('[data-sy-course]'))){state.course=node.dataset.syCourse;trainingSymbolsRound()}
 else if(find('[data-sy-absent]'))trainingSymbolsPut('none');
 else if((node=find('[data-sy-step]')))syStepPick(node.dataset.syStep);
 else if((node=find('[data-sy-level]'))){if(state.level!==node.dataset.syLevel){state.level=node.dataset.syLevel;trainingSymbolsRound()}}
 else if((node=find('[data-sy-symbol]')))state.active=node.dataset.sySymbol;
 else if((node=find('[data-sy-put]')))trainingSymbolsPut(Number(node.dataset.syPut));
 else if(find('[data-sy-check]'))trainingSymbolsCheck();
 else if(find('[data-sy-show]'))trainingSymbolsShow();
 else if((node=find('[data-sy-pick]')))trainingSymbolsPick(node.dataset.syPick);
 else if(find('[data-sy-next]'))trainingSymbolsNext();
 else if(find('[data-sy-danish]'))state.danish=true;
 else if(find('[data-sy-round]'))trainingSymbolsRound();
 else if(find('[data-sy-again]'))trainingSymbolsRound([...state.missed]);
 else if(find('[data-sy-sheet]')){state.sheet=!state.sheet;trainingSymbolsStore()}
 else return false;
 trainingPaintSymbols();return true;
}
function trainingSymbolsCrumbs(next){return `<span class="tr-crumb">${esc(trainingState.active?.subject||'Spansk')}</span>${next}<button type="button" class="tr-crumb" data-sy-back>Grammatik</button>${next}<span class="tr-crumb is-here">Subjekt og objekter</span>`}
