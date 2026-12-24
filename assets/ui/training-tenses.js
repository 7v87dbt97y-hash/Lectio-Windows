// Tider i Spansk (19.12.2026, asked for): a page of its own in Træning where every tense of one verb stands side by side in the
// chosen person, in two groups, Fortid and Fremtid, with nutid over them; and Øv dig, where the student picks tenses to train. The student picks 1., 2. or 3. person, ental
// or flertal, and the verb, and sees what changes: each form in its parts, how it is built, when it is used, and the
// same sentence in every tense. Made in the app itself, without AI. The tenses have their Danish names
// (spanish_tenses.py). Konjunktiv and imperativ are left out: they are moods, not a past or a future.

// ---- The verbs and the tenses: plain data and functions with no page in them (tests/test_training_tenses.js) ----
const TRAINING_TENSE_PERSONS=[
 {person:1,number:'s',es:'yo',da:'jeg',subject:'jeg'},{person:2,number:'s',es:'tú',da:'du',subject:'du'},{person:3,number:'s',es:'él, ella, usted',da:'han, hun, De',subject:'han'},
 {person:1,number:'p',es:'nosotros, nosotras',da:'vi',subject:'vi'},{person:2,number:'p',es:'vosotros, vosotras',da:'I',subject:'I'},{person:3,number:'p',es:'ellos, ellas, ustedes',da:'de, De',subject:'de'}];
const TRAINING_TENSE_HABER={pres:['he','has','ha','hemos','habéis','han'],imp:['había','habías','había','habíamos','habíais','habían'],fut:['habré','habrás','habrá','habremos','habréis','habrán'],cond:['habría','habrías','habría','habríamos','habríais','habrían']};
const TRAINING_TENSE_IR=['voy','vas','va','vamos','vais','van'];
// when: what the tense says. line: its place on the line of time (trainingTenseLine).
const TRAINING_TENSES=[
 {id:'pres',group:'now',name:'Nutid',when:'Det sker nu, eller det er altid sådan.'},
 {id:'ind',group:'past',name:'Afsluttet datid',when:'Det skete og sluttede på et bestemt tidspunkt.'},
 {id:'imp',group:'past',name:'Uafsluttet datid',when:'Det var i gang, en vane eller baggrunden.'},
 {id:'perf',group:'past',name:'Førnutid',when:'Det er sket i en tid, der ikke er slut endnu.',haber:'pres'},
 {id:'plu',group:'past',name:'Førdatid',when:'Det var sket før noget andet i fortiden.',haber:'imp'},
 {id:'near',group:'future',name:'Ir a + infinitiv',when:'En plan, eller noget der sker snart.'},
 {id:'fut',group:'future',name:'Fremtid',when:'Det vil ske, ofte længere ude.'},
 {id:'cond',group:'future',name:'Fortids fremtid',when:'Det ville ske, hvis noget var anderledes.'},
 {id:'futp',group:'future',name:'Førfremtid',when:'Det vil være sket før noget andet i fremtiden.',haber:'fut'},
 {id:'condp',group:'future',name:'Fortids førfremtid',when:'Det ville være sket, men det skete ikke.',haber:'cond'}];
// The words that open the sentence in each tense. Two sets, so the same sentence is true to life in every tense: what
// is done in a day, and what takes years (to live somewhere, to have a dog).
const TRAINING_TENSE_WORDS={
 day:{pres:['Ahora','Nu'],ind:['Ayer','I går'],imp:['Antes','Før i tiden'],perf:['Hoy','I dag'],plu:['Antes de eso','Inden da'],near:['Mañana','I morgen'],fut:['La semana que viene','Næste uge'],cond:['Con más tiempo','Med mere tid'],futp:['Para entonces','Til den tid'],condp:['Con más tiempo','Med mere tid']},
 year:{pres:['Ahora','Nu'],ind:['En 2019','I 2019'],imp:['Antes','Før i tiden'],perf:['Este año','I år'],plu:['Antes de eso','Inden da'],near:['El año que viene','Næste år'],fut:['Algún día','En dag'],cond:['Con más dinero','Med flere penge'],futp:['Para entonces','Til den tid'],condp:['Con más dinero','Med flere penge']}};
// es and da: the rest of the sentence (ental, flertal where they differ). danish: infinitive, nutid, datid, participle;
// be: the Danish verb takes "er" (er rejst). A form is written stem|ending; one without the mark is learnt whole.
// What is not written follows the rule: the stem and its endings, the whole infinitive in the future, -ado/-ido.
const TRAINING_TENSE_VERBS=[
 {id:'hablar',es:['con Ana'],da:['med Ana'],danish:['tale','taler','talte','talt'],regular:true},
 {id:'comer',es:['paella'],da:['paella'],danish:['spise','spiser','spiste','spist'],regular:true},
 {id:'vivir',es:['en Madrid'],da:['i Madrid'],danish:['bo','bor','boede','boet'],regular:true,words:'year'},
 {id:'ser',es:['feliz','felices'],da:['lykkelig','lykkelige'],danish:['være','er','var','været'],near:'vil',say:{fut:['Algún día','En dag'],cond:['Con menos estrés','Med mindre stress'],condp:['Con menos estrés','Med mindre stress']},
  pres:'soy eres es somos sois son',ind:'fui fuiste fue fuimos fuisteis fueron',imp:'era eras era éramos erais eran'},
 {id:'estar',es:['en casa'],da:['hjemme'],danish:['være','er','var','været'],say:{cond:['Con menos trabajo','Med mindre arbejde'],condp:['Con menos trabajo','Med mindre arbejde']},
  pres:'est|oy est|ás est|á est|amos est|áis est|án',ind:'estuv|e estuv|iste estuv|o estuv|imos estuv|isteis estuv|ieron'},
 {id:'ir',es:['a España'],da:['til Spanien'],danish:['rejse','rejser','rejste','rejst'],be:true,words:'year',
  pres:'voy vas va vamos vais van',ind:'fui fuiste fue fuimos fuisteis fueron',imp:'iba ibas iba íbamos ibais iban'},
 {id:'tener',es:['un perro'],da:['en hund'],danish:['have','har','havde','haft'],words:'year',future:'tendr',
  pres:'teng|o tien|es tien|e ten|emos ten|éis tien|en',ind:'tuv|e tuv|iste tuv|o tuv|imos tuv|isteis tuv|ieron'},
 {id:'hacer',es:['los deberes'],da:['lektier'],danish:['lave','laver','lavede','lavet'],future:'har',participle:'hecho',
  pres:'hag|o hac|es hac|e hac|emos hac|éis hac|en',ind:'hic|e hic|iste hiz|o hic|imos hic|isteis hic|ieron'},
 {id:'poder',es:['dormir'],da:['sove'],danish:['kunne','kan','kunne','kunnet'],near:'vil',future:'podr',say:{cond:['Con más calma','Med mere ro'],condp:['Con más calma','Med mere ro']},
  pres:'pued|o pued|es pued|e pod|emos pod|éis pued|en',ind:'pud|e pud|iste pud|o pud|imos pud|isteis pud|ieron'},
 {id:'decir',es:['la verdad'],da:['sandheden'],danish:['sige','siger','sagde','sagt'],future:'dir',participle:'dicho',say:{cond:['Con más valor','Med mere mod'],condp:['Con más valor','Med mere mod']},
  pres:'dig|o dic|es dic|e dec|imos dec|ís dic|en',ind:'dij|e dij|iste dij|o dij|imos dij|isteis dij|eron'},
 {id:'ver',es:['una película'],da:['en film'],danish:['se','ser','så','set'],participle:'visto',
  pres:'ve|o v|es v|e v|emos v|eis v|en',ind:'v|i v|iste v|io v|imos v|isteis v|ieron',imp:'ve|ía ve|ías ve|ía ve|íamos ve|íais ve|ían'},
 {id:'salir',es:['con amigos'],da:['ud med venner'],danish:['gå','går','gik','gået'],be:true,future:'saldr',
  pres:'salg|o sal|es sal|e sal|imos sal|ís sal|en'},
 {id:'poner',es:['la mesa'],da:['bord'],danish:['dække','dækker','dækkede','dækket'],future:'pondr',participle:'puesto',
  pres:'pong|o pon|es pon|e pon|emos pon|éis pon|en',ind:'pus|e pus|iste pus|o pus|imos pus|isteis pus|ieron'},
 {id:'pedir',es:['un café'],da:['en kaffe'],danish:['bestille','bestiller','bestilte','bestilt'],say:{cond:['Con más dinero','Med flere penge'],condp:['Con más dinero','Med flere penge']},
  pres:'pid|o pid|es pid|e ped|imos ped|ís pid|en',ind:'ped|í ped|iste pid|ió ped|imos ped|isteis pid|ieron'}];
function trainingTense(id){return TRAINING_TENSES.find(tense=>tense.id===id)}
function trainingTenseVerb(id){return TRAINING_TENSE_VERBS.find(verb=>verb.id===id)}
// A person's place in a row of six forms.
function trainingTenseAt(person,number){return person-1+(number==='p'?3:0)}
function trainingTenseEndings(verb,tense){
 const kind=verb.id.slice(-2);
 return TS_ENDINGS[{pres:{ar:'presAr',er:'presEr',ir:'presIr'}[kind],ind:kind==='ar'?'indAr':'indErIr',imp:kind==='ar'?'impAr':'impErIr',fut:'fut',cond:'cond'}[tense]];
}
function trainingTenseParticiple(verb){return verb.participle||verb.id.slice(0,-2)+(verb.id.endsWith('ar')?'ado':'ido')}
// A form in its parts. shows: the part that says the person (the ending, haber, ir). odd: it does not follow the rule.
function trainingTenseParts(verb,tense,at){
 const {haber}=trainingTense(tense);
 if(haber)return [{text:TRAINING_TENSE_HABER[haber][at],shows:true},{text:trainingTenseParticiple(verb),space:true,odd:!!verb.participle}];
 if(tense==='near')return [{text:TRAINING_TENSE_IR[at],shows:true},{text:'a',space:true},{text:verb.id,space:true}];
 const ending=trainingTenseEndings(verb,tense)[at],whole=tense==='fut'||tense==='cond',stem=whole?verb.id:verb.id.slice(0,-2);
 const written=whole?`${verb.future||verb.id}|${ending}`:verb[tense]?verb[tense].split(' ')[at]:`${stem}|${ending}`;
 if(!written.includes('|'))return [{text:written,shows:true,odd:true}];
 const [first,last]=written.split('|');
 return [{text:first,odd:first!==stem},{text:last,shows:true,odd:last!==ending}];
}
function trainingTenseForm(verb,tense,at){return trainingTenseParts(verb,tense,at).map(part=>(part.space?' ':'')+part.text).join('')}
// How the form is made, said with its own parts.
function trainingTenseBuild(verb,tense,at){
 const {haber}=trainingTense(tense),parts=trainingTenseParts(verb,tense,at);
 if(haber)return `haber i ${trainingTense(haber).name.toLowerCase()} + participium${verb.participle?' (uregelmæssigt)':''}`;
 if(tense==='near')return 'ir i nutid + a + infinitiv';
 if(parts.length===1)return 'helt uregelmæssig: lær formen udenad';
 const [stem,ending]=parts,whole=tense==='fut'||tense==='cond';
 return `${stem.odd?'uregelmæssig stamme':whole?'hele infinitivet':'stammen'} *${stem.text}${whole&&!stem.odd?'':'-'}* + ${ending.odd?'uregelmæssig endelse ':''}**-${ending.text}**`;
}
function trainingTenseOpening(verb,tense){return verb.say?.[tense]||TRAINING_TENSE_WORDS[verb.words||'day'][tense]}
// The same sentence in every tense: the words before the form, the form, and the rest; and the whole in Danish.
function trainingTenseSentence(verb,tense,at){
 const [es,da]=trainingTenseOpening(verb,tense),plural=at>2,pick=list=>list[plural&&list.length>1?1:0],{subject}=TRAINING_TENSE_PERSONS[at];
 const [inf,now,past,done]=verb.danish,has=verb.be?['er','var','være']:['har','havde','have'],near=verb.near||'skal';
 const said={pres:`${now} ${subject}`,ind:`${past} ${subject}`,imp:`${past} ${subject}`,perf:`${has[0]} ${subject} ${done}`,plu:`${has[1]} ${subject} ${done}`,near:`${near} ${subject} ${inf}`,
  fut:`vil ${subject} ${inf}`,cond:`ville ${subject} ${inf}`,futp:`vil ${subject} ${has[2]} ${done}`,condp:`ville ${subject} ${has[2]} ${done}`}[tense];
 return {before:es,form:trainingTenseForm(verb,tense,at),after:pick(verb.es),da:`${da} ${said} ${pick(verb.da)}.`};
}
// What ties the tenses of a group together, with the chosen verb's own forms.
function trainingTenseTies(verb,group,at){
 const form=tense=>`*${trainingTenseForm(verb,tense,at)}*`,haber=tense=>`*${TRAINING_TENSE_HABER[tense][at]}*`,done=`*${trainingTenseParticiple(verb)}*`;
 if(group==='past')return [`**Ét ord:** ${form('ind')} og ${form('imp')}. Verbet selv bøjes, og de to tider har hver sine endelser.`,
  `**To ord:** ${form('perf')} og ${form('plu')}. Participiet ${done} er det samme, kun haber skifter: ${haber('pres')} → ${haber('imp')}.`];
 const stem=(verb.future||verb.id)+(verb.future?'-':''),comer=trainingTenseVerb('comer');
 return [`**Samme stamme:** ${form('fut')} og ${form('cond')} er begge bygget på *${stem}*. Kun endelsen skifter.`,
  `**To ord:** ${form('futp')} og ${form('condp')}. Participiet ${done} er det samme som i fortid, og haber står i de samme to tider: ${haber('fut')} → ${haber('cond')}.`,
  `**Broen til fortid:** endelserne i fortids fremtid er dem, *-er* og *-ir* har i uafsluttet datid: *${trainingTenseForm(comer,'imp',at)}* → *${trainingTenseForm(comer,'cond',at)}*.`];
}

// ---- Øv dig (20.12.2026, asked for): the grammar page's own choices, kept to the tenses ----
// The rounds the app made itself (19.12) are gone. The student picks the tenses (one, several, or none: all of them), how
// hard, what the sentences are about and what kind of exercises, as on the grammar page, and the tutor makes the row as
// a grammar row whose topics are the tenses (drill). With two or more tenses the row can be about telling them apart
// (compare; training.py says to the tutor what that is).
const TRAINING_TENSE_WAYS=[{id:'each',title:'Hver for sig',line:'Øvelserne skifter mellem de valgte tider',icon:'list'},{id:'compare',title:'Sammenlign tiderne',line:'Vælg den rigtige tid, og se, hvad der skiller dem',icon:'practice'}];
// The tenses chosen, in the page's own order whatever order they were pressed in.
function trainingTenseChosen(ids){return TRAINING_TENSES.filter(tense=>Array.isArray(ids)&&ids.includes(tense.id))}
// The choice as the app keeps it with the row. None chosen is all the tenses; comparing takes at least two chosen.
function trainingTenseDrill({tenses,level,kind,form,theme,compare}){
 const chosen=trainingTenseChosen(tenses);
 return {topics:(chosen.length?chosen:TRAINING_TENSES).map(tense=>tense.name),level,kind,form:kind==='form'?form:'',...(theme==='free'?{theme:'free'}:{}),...(compare&&chosen.length>1?{compare:true}:{})};
}
// The choice as the student's first line (the grammar page's own, and what comparing asks for).
function trainingTenseAsk(drill){
 const line=trainingDrillLine(drill,'grammar');
 return drill.compare?line.replace(' Sværhedsgrad:',' Jeg vil se forskellen på tiderne: hvornår bruger man den ene og ikke den anden? Sværhedsgrad:'):line;
}
// ---- The page (view "tenses") and its tile on the subject's page ----
// mode: see (the tenses side by side) or drill (Øv dig). tenses: the tenses picked, for both (none is all of them); compare:
// a row that tells them apart; level: how hard, chosen anew each time the page opens. shown: the tenses uncovered one by
// one while the forms are hidden (hide).
const trainingTenses={...{mode:'see',person:1,number:'s',verb:'hablar',hide:false,tenses:[],compare:false},...trainingStored('tenses',{}),shown:[],level:0};
function trainingTensesStore(){const {mode,person,number,verb,hide,tenses,compare}=trainingTenses;trainingStore('tenses',{mode,person,number,verb,hide,tenses,compare})}
function trainingTensesPicked(){return trainingTenseChosen(trainingTenses.tenses)}
function trainingTensesFits(subject){return /^spansk\b/i.test(String(subject||'').trim())}
function trainingTenseIcon(){return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 4v16M3 12h5M3 12l2.500-2.500M3 12l2.500 2.500M21 12h-5M21 12l-2.500-2.500M21 12l-2.500 2.500"/></svg>'}
function trainingTensesTileHtml(subject){
 if(!trainingTensesFits(subject))return '';
 return `<button type="button" class="tr-skill" style="--th-hue:26" data-te-open><span class="tr-skill-icon" aria-hidden="true">${trainingTenseIcon()}</span><span class="tr-skill-text"><strong>Tider</strong><small>Sammenlign og øv fortid og fremtid</small></span></button>`;
}
function trainingTensesOpen(){
 const state=trainingTenses;
 if(!trainingTenseVerb(state.verb))state.verb='hablar';if(![1,2,3].includes(state.person))state.person=1;if(!['s','p'].includes(state.number))state.number='s';
 if(!['see','drill'].includes(state.mode))state.mode='see';state.tenses=trainingTensesPicked().map(tense=>tense.id);state.compare=state.compare===true;delete state.drill;
 state.shown=[];state.level=0;trainingCloseMenu();trainingCloseOverlay();trainingSetView('tenses');trainingPaintSessionBar();
}
// Where the tense lies: the tick is now, the dot what happens, the ring what it happens before; dashed is only thought.
function trainingTenseLine(id){
 const dot=x=>`<circle class="te-dot" cx="${x}" cy="12" r="5"/>`,ring=x=>`<circle class="te-ring" cx="${x}" cy="12" r="4.500"/>`,thought=x=>`<circle class="te-thought" cx="${x}" cy="12" r="5"/>`,span=(from,to)=>`<path class="te-span" d="M${from} 12H${to}"/>`;
 const marks={pres:dot(60),ind:dot(28),imp:span(14,44),perf:span(38,60)+dot(38),plu:dot(16)+ring(38),near:span(60,76)+dot(76),fut:dot(100),cond:thought(94),futp:dot(82)+ring(104),condp:thought(26)}[id];
 return `<svg class="te-line" viewBox="0 0 120 24" aria-hidden="true"><path class="te-axis" d="M3 12H117"/><path class="te-now" d="M60 4V20"/>${marks}</svg>`;
}
function trainingTenseFormHtml(verb,tense,at){
 return trainingTenseParts(verb,tense,at).map(part=>{
  const cls=[part.shows?'is-person':'',part.odd?'is-odd':''].filter(Boolean).join(' ');
  return (part.space?' ':'')+(cls?`<span class="${cls}">${esc(part.text)}</span>`:esc(part.text));
 }).join('');
}
function trainingTenseCopy(text){return typeof trainingInlineMarkup==='function'?trainingInlineMarkup(text):esc(text)}
function trainingTenseRowHtml(verb,tense,at){
 const state=trainingTenses,covered=state.hide&&!state.shown.includes(tense.id),said=trainingTenseSentence(verb,tense.id,at);
 const form=covered?`<button type="button" class="te-cover" data-te-show="${tense.id}" aria-label="Vis formen i ${esc(tense.name.toLowerCase())}">Vis formen</button>`
  :`<strong class="te-form" lang="es">${trainingTenseFormHtml(verb,tense.id,at)}</strong><small class="te-build">${trainingTenseCopy(trainingTenseBuild(verb,tense.id,at))}</small>`;
 return `<li class="te-row is-${tense.group}"><div class="te-name"><h3>${esc(tense.name)}</h3>${trainingTenseLine(tense.id)}</div><div class="te-made">${form}</div><div class="te-use"><p class="te-es" lang="es">${esc(said.before)} ${covered?'<span class="te-gap" role="img" aria-label="(hul)"></span>':`<strong>${esc(said.form)}</strong>`} ${esc(said.after)}.</p><p class="te-da">${esc(said.da)}</p><p class="te-when">${esc(tense.when)}</p></div></li>`;
}
function trainingTensesGroupHtml(verb,group,title,at){
 const rows=TRAINING_TENSES.filter(tense=>tense.group===group).map(tense=>trainingTenseRowHtml(verb,tense,at)).join('');
 // The ties name the forms, so they wait while the forms are hidden.
 const ties=group==='now'||trainingTenses.hide?'':`<div class="te-ties"><h3>Sådan hænger de sammen</h3><ul>${trainingTenseTies(verb,group,at).map(tie=>`<li>${trainingTenseCopy(tie)}</li>`).join('')}</ul></div>`;
 return `<section class="te-group is-${group}" aria-labelledby="teGroup-${group}"><h2 id="teGroup-${group}">${title}</h2><ul class="te-rows">${rows}</ul>${ties}</section>`;
}
// The tenses to press on and off, as the topics of the grammar page. none: what it means that none is.
function trainingTensesChipsHtml(none){
 const chosen=trainingTensesPicked();
 return `<section class="gr-section" aria-labelledby="teTensesTitle"><div class="gr-section-head"><h3 id="teTensesTitle">Tider</h3><span class="gr-note">${chosen.length?(chosen.length===1?'1 valgt':chosen.length+' valgt'):none}</span>${chosen.length?'<button type="button" class="gr-group-all" data-te-clear>Fravælg alle</button>':''}</div><div class="gr-topics" role="group" aria-labelledby="teTensesTitle">${TRAINING_TENSES.map(tense=>{const on=chosen.includes(tense);return `<button type="button" class="gr-topic${on?' is-on':''}" data-te-tense="${tense.id}" aria-pressed="${on}">${on?trainingHubIcon('check'):''}<span>${esc(tense.name)}</span></button>`}).join('')}</div></section>`;
}
// Only the chosen tenses, right under each other, so what differs is seen: each in its group's colour, and what ties a
// group together when the whole group is there.
function trainingTensesChosenHtml(verb,chosen,at){
 const ties=trainingTenses.hide?'':['past','future'].filter(group=>TRAINING_TENSES.every(tense=>tense.group!==group||chosen.includes(tense))).map(group=>`<div class="te-ties is-${group}"><h3>Sådan hænger de sammen</h3><ul>${trainingTenseTies(verb,group,at).map(tie=>`<li>${trainingTenseCopy(tie)}</li>`).join('')}</ul></div>`).join('');
 return `<section class="te-group" aria-labelledby="teGroup-chosen"><h2 id="teGroup-chosen">${chosen.length===1?'Den valgte tid':'De valgte tider side om side'}</h2><ul class="te-rows">${chosen.map(tense=>trainingTenseRowHtml(verb,tense,at)).join('')}</ul>${ties}</section>`;
}
function trainingTensesPageHtml(){
 const state=trainingTenses,verb=trainingTenseVerb(state.verb),at=trainingTenseAt(state.person,state.number),who=TRAINING_TENSE_PERSONS[at];
 const persons=[1,2,3].map(person=>{const one=TRAINING_TENSE_PERSONS[trainingTenseAt(person,state.number)],on=person===state.person;return `<button type="button" class="te-pick${on?' is-on':''}" data-te-person="${person}" aria-pressed="${on}"><strong>${person}. person</strong><small lang="es">${esc(one.es.split(',')[0])}</small></button>`}).join('');
 const numbers=[['s','Ental'],['p','Flertal']].map(([id,label])=>`<button type="button" class="te-pick${id===state.number?' is-on':''}" data-te-number="${id}" aria-pressed="${id===state.number}"><strong>${label}</strong></button>`).join('');
 const verbs=regular=>TRAINING_TENSE_VERBS.filter(one=>!!one.regular===regular).map(one=>`<button type="button" class="gr-topic${one===verb?' is-on':''}" data-te-verb="${one.id}" aria-pressed="${one===verb}"><span lang="es">${one.id}</span></button>`).join('');
 const drill=state.mode==='drill',modes=[['see','Sammenlign'],['drill','Øv dig']].map(([id,label])=>`<button type="button" class="te-pick${id===state.mode?' is-on':''}" data-te-mode="${id}" aria-pressed="${id===state.mode}"><strong>${label}</strong></button>`).join('');
 const head=`<div class="gr te-page" data-no-word-help><header class="gr-head is-back"><button type="button" class="tr-link tr-back" data-te-back aria-label="Tilbage til Spansk">${trainingHubIcon('chevron')}<span>Spansk</span></button><h1>Tider</h1><p class="gr-lead">${drill?'Vælg de tider, du vil øve, og hvor svært det skal være. Vælger du flere, kan du øve forskellen på dem.':'Vælg person og verbum, og se, hvad der skifter fra tid til tid. Vælg tider for kun at se dem.'}</p></header>
<div class="te-picks te-modes" role="group" aria-label="Visning">${modes}</div>`;
 if(drill)return head+trainingTensesDrillHtml()+'</div>';
 const chosen=trainingTensesPicked();
 return head+trainingTensesChipsHtml('Ingen valgt: alle tider vises')+`<div class="te-verbs"><div role="group" aria-label="Regelmæssige verber"><span>Regelmæssige</span><div>${verbs(true)}</div></div><div role="group" aria-label="Uregelmæssige verber"><span>Uregelmæssige</span><div>${verbs(false)}</div></div></div>
<div class="te-bar"><div class="te-picks is-persons" role="group" aria-label="Person">${persons}</div><div class="te-picks" role="group" aria-label="Tal">${numbers}</div><button type="button" class="te-hide${state.hide?' is-on':''}" data-te-hide aria-pressed="${state.hide}" title="Sig eller skriv formen selv, før du ser den">Skjul formerne</button></div>
<p class="te-who" role="status"><strong lang="es">${esc(who.es)}</strong> (${esc(who.da)}) · <span lang="es">${verb.id} ${esc(verb.es[0])}</span>: ${esc(verb.danish[0]+' '+verb.da[0])}</p>
${chosen.length?trainingTensesChosenHtml(verb,chosen,at):trainingTensesGroupHtml(verb,'now','Udgangspunktet',at)+trainingTensesGroupHtml(verb,'past','Fortid',at)+trainingTensesGroupHtml(verb,'future','Fremtid',at)}
<p class="te-key"><span><b class="is-person">Farvet</b> viser personen</span><span><b class="is-odd">Understreget</b> er uregelmæssigt</span><span><svg viewBox="0 0 14 14" aria-hidden="true"><circle class="te-dot" cx="7" cy="7" r="5"/></svg>handlingen</span><span><svg viewBox="0 0 14 14" aria-hidden="true"><circle class="te-ring" cx="7" cy="7" r="4.500"/></svg>det, den sker før</span><span><svg viewBox="0 0 14 14" aria-hidden="true"><circle class="te-thought" cx="7" cy="7" r="5"/></svg>noget tænkt</span></p></div>`;
}
function trainingPaintTenses(){
 const box=trainingState.root?.querySelector?.('#trainingTenses');if(!box)return;
 const on=trainingState.view==='tenses';if(box.hidden===on)box.hidden=!on;if(!on)return;
 const html=trainingTensesPageHtml();if(box._html===html)return;
 // Drawn again, the button pressed keeps the keyboard; a form just shown gives it to the next hidden one. (A button
 // pressed with the mouse has no focus in the app's window.)
 const held=box.contains?.(document.activeElement)?[...document.activeElement.attributes].find(one=>one.name.startsWith('data-te-')):null;
 box.innerHTML=html;box._html=html;
 if(!held)return;
 const order=TRAINING_TENSES.map(tense=>tense.id),hidden=[...box.querySelectorAll('[data-te-show]')],after=held.name==='data-te-show'?hidden.find(one=>order.indexOf(one.dataset.teShow)>order.indexOf(held.value)):null;
 (box.querySelector(`[${held.name}="${held.value}"]`)||after||hidden[0]||box.querySelector('[data-te-hide],[data-te-tense]'))?.focus?.({preventScroll:true});
}
function trainingTensesClick(find){
 if(find('[data-te-open]')){trainingTensesOpen();return true}
 if(trainingState.view!=='tenses')return false;
 const state=trainingTenses;let node;
 if(find('[data-te-back]')){trainingSetView('home');return true}
 if((node=find('[data-te-mode]'))){state.mode=node.dataset.teMode;state.shown=[];trainingTensesStore();trainingPaintTenses();return true}
 // The tenses are pressed on and off in both views, and the choice goes along from one to the other.
 if((node=find('[data-te-tense]'))||find('[data-te-clear]')){
  const id=node?.dataset.teTense,on=trainingTensesPicked().map(tense=>tense.id);
  state.tenses=trainingTenseChosen(!node?[]:on.includes(id)?on.filter(one=>one!==id):[...on,id]).map(tense=>tense.id);state.shown=[];trainingTensesStore();trainingPaintTenses();return true;
 }
 if(state.mode==='drill')return trainingTensesDrillClick(find);
 if((node=find('[data-te-show]'))){state.shown=[...state.shown,node.dataset.teShow];trainingPaintTenses();return true}
 if((node=find('[data-te-person]')))state.person=Number(node.dataset.tePerson);
 else if((node=find('[data-te-number]')))state.number=node.dataset.teNumber;
 else if((node=find('[data-te-verb]')))state.verb=node.dataset.teVerb;
 else if(find('[data-te-hide]'))state.hide=!state.hide;
 else return false;
 state.shown=[];trainingTensesStore();trainingPaintTenses();return true;
}
function trainingTensesCrumbs(next){return `<button type="button" class="tr-crumb" data-te-back>${esc(trainingState.active?.subject||'Spansk')}</button>${next}<span class="tr-crumb is-here">Tider</span>`}

// ---- Øv dig on the page: the sections of the grammar page (gr-*), and Start ----
// What kind of exercises and what they are about are the grammar page's own choice (trainingDrillDraft), remembered there.
function trainingTensesDraft(){return trainingDrillDraft(trainingState.active?.subject||'Spansk','grammar')}
function trainingTensesChoice(){
 const state=trainingTenses,draft=trainingTensesDraft();
 return trainingTenseDrill({tenses:state.tenses,level:state.level,kind:draft.kind,form:draft.form,theme:draft.theme,compare:state.compare});
}
function trainingTensesSummary(){
 const state=trainingTenses,draft=trainingTensesDraft(),chosen=trainingTensesPicked();if(!state.level)return 'Vælg en sværhedsgrad for at starte';
 const tenses=!chosen.length?'Alle tider blandet':chosen.length>2?chosen.length+' tider':chosen.map(tense=>tense.name).join(' og ');
 const kind=draft.kind==='form'?'Fast form: '+(TRAINING_DRILL_FORM_NAMES[draft.form]||''):(TRAINING_DRILL_KINDS.find(item=>item.id===draft.kind)||{}).title||'';
 return [tenses,state.compare&&chosen.length>1?'Sammenlignes':'',draft.theme==='free'?'Frie emner':'',trainingDrillLevelName(state.level),kind].filter(Boolean).join(' · ');
}
function trainingTensesDrillHtml(){
 const state=trainingTenses,draft=trainingTensesDraft(),icon=trainingHubIcon,chosen=trainingTensesPicked(),online=trainingOnline();
 const cards=(list,now,name)=>list.map(item=>`<button type="button" class="gr-kind${item.id===now?' is-on':''}" role="radio" aria-checked="${item.id===now}" data-te-${name}="${item.id}"><span class="gr-kind-icon">${icon(item.icon)}</span><span class="gr-kind-text"><strong>${item.title}</strong><small>${item.line}</small></span></button>`).join('');
 const levels=TRAINING_DRILL_LEVELS.map(item=>`<button type="button" class="gr-level${item.id===state.level?' is-on':''}" role="radio" aria-checked="${item.id===state.level}" data-te-level="${item.id}">${trainingLevelBars(item.id)}<span>${item.label}</span></button>`).join('');
 // Only with two or more tenses is there anything to tell apart.
 const ways=chosen.length>1?`<section class="gr-section" aria-labelledby="teWayTitle"><div class="gr-section-head"><h3 id="teWayTitle">Flere tider</h3><button type="button" class="gr-group-all" data-te-mode="see">Se dem side om side</button></div><div class="gr-kinds" role="radiogroup" aria-labelledby="teWayTitle">${cards(TRAINING_TENSE_WAYS,state.compare?'compare':'each','way')}</div></section>`:'';
 const forms=draft.kind==='form'?`<div class="gr-forms" role="radiogroup" aria-label="Hvilken slags øvelse">${trainingDrillForms('grammar').map(form=>`<button type="button" class="gr-form${form.id===draft.form?' is-on':''}" role="radio" aria-checked="${form.id===draft.form}" data-te-form="${form.id}">${esc(form.label)}</button>`).join('')}</div>`:'';
 return `${trainingTensesChipsHtml('Ingen valgt: alle tider blandes')}
${ways}<section class="gr-section" aria-labelledby="teLevelTitle"><div class="gr-section-head"><h3 id="teLevelTitle">Sværhedsgrad</h3></div><div class="gr-levels" role="radiogroup" aria-labelledby="teLevelTitle">${levels}</div></section>
<section class="gr-section" aria-labelledby="teThemeTitle"><div class="gr-section-head"><h3 id="teThemeTitle">Det handler øvelserne om</h3></div><div class="gr-kinds" role="radiogroup" aria-labelledby="teThemeTitle">${cards(TRAINING_DRILL_THEMES,draft.theme||'school','theme')}</div></section>
<section class="gr-section" aria-labelledby="teKindTitle"><div class="gr-section-head"><h3 id="teKindTitle">Opgavetype</h3></div><div class="gr-kinds" role="radiogroup" aria-labelledby="teKindTitle">${cards(TRAINING_DRILL_KINDS,draft.kind,'kind')}</div>${forms}</section>
<footer class="gr-foot"><span class="gr-summary">${esc(trainingTensesSummary())}</span>${online?'':'<button type="button" class="tk-link" data-training-connect>Forbind AI for at træne</button>'}<button type="button" class="gr-start" data-te-start ${online&&state.level?'':'disabled'}><span>Start øvelserne</span>${icon('arrow')}</button></footer>`;
}
function trainingTensesDrillClick(find){
 const state=trainingTenses,draft=trainingTensesDraft();let node;
 if(find('[data-te-start]')){
  if(!state.level||!trainingOnline())return true;
  const drill=trainingTensesChoice();trainingStart({subject:trainingState.active?.subject||'Spansk',mode:'grammar',message:trainingTenseAsk(drill),drill});return true;
 }
 if((node=find('[data-te-level]'))){const id=Number(node.dataset.teLevel);if(TRAINING_DRILL_LEVELS.some(item=>item.id===id))state.level=id}
 else if((node=find('[data-te-way]')))state.compare=node.dataset.teWay==='compare';
 else if((node=find('[data-te-theme]'))){if(node.dataset.teTheme==='free')draft.theme='free';else delete draft.theme}
 else if((node=find('[data-te-kind]'))){if(TRAINING_DRILL_KINDS.some(item=>item.id===node.dataset.teKind))draft.kind=node.dataset.teKind}
 else if((node=find('[data-te-form]'))){if(trainingDrillForms('grammar').some(item=>item.id===node.dataset.teForm))draft.form=node.dataset.teForm}
 else return false;
 trainingDrillStore();trainingTensesStore();trainingPaintTenses();return true;
}
