// The study pages (lectio_core/study, /api/study), each on the page it belongs to (24.12.2026; before that they stood
// together on a page called Nyt): Skoledag, Dagens runde and Forklar dit svar open from Træning's start page, Eksamensplan
// is a tab in Eksamen, Lærernes rettelser one in Opgaveretter, Søg i alt is the search in the menu (palette.js), and what is
// new or answered before is shown in Opgaver and Lektier. No explanations on the pages. AI only starts when a button that
// says so is pressed; everything else is made from what the app has already saved.
const NYT_VIEWS={school:['Skoledag','clock','training'],today:['Dagens runde','spark','training'],defend:['Forklar dit svar','chat','training'],plan:['Eksamensplan','calendar','exams'],teacher:['Lærernes rettelser','check','opgaveretter']};
const NYT_LEVELS=[['hard','Svært'],['unsure','Usikker'],['good','Kan det']];
const nytClient='nyt-'+Math.random().toString(36).slice(2)+Date.now().toString(36);
// over: the page that stands in Træning's place now; next: the one that is about to.
const nyt={view:'',over:'',next:'',subject:'',teacher:'',data:{},error:'',round:null,answer:null,question:0,drafts:{},busy:{},check:{},ticket:0,open:new Set()};
const nytApi=(operation,body={},ms=60000)=>api('study',{operation,...body},ms);
// Questions from Træning have **bold**, *Spanish words* and ___ for the gap.
function nytText(text){return esc(String(text||'')).replace(/\*\*([^*\n]+)\*\*/g,'<strong>$1</strong>').replace(/\*([^*\n]+)\*/g,'<em>$1</em>').replace(/_{3,}/g,'<span class="nyt-gap" aria-label="tomt felt"></span>').replace(/\n/g,'<br>')}
function nytDate(iso,year=false){const [y,m,d]=String(iso||'').slice(0,10).split('-').map(Number);return y?`${d}. ${['jan.','feb.','mar.','apr.','maj','juni','juli','aug.','sep.','okt.','nov.','dec.'][m-1]}${year?' '+y:''}`:''}
const nytCount=(count,one,many)=>`${count} ${count===1?one:many}`;
// "to 3/12 1. modul - 3I Hi • jkan • 5.28": the part a student knows a lesson by.
function nytLesson(title){const parts=String(title||'').split(' - ');return parts.length>1?parts[0].replace(/\s*modul$/,' modul'):String(title||'')}
const nytRow=(attributes,title,meta='',more='')=>`<button type="button" class="nyt-row" ${attributes}><strong>${title}</strong>${meta?`<small>${meta}</small>`:''}${more}</button>`;
const nytPills=(name,rows,chosen)=>`<div class="nyt-pills" role="group">${rows.map(([id,label])=>`<button type="button" aria-pressed="${chosen===id}" data-nyt-${name}="${esc(id)}">${esc(label)}</button>`).join('')}</div>`;
const nytFold=(id,label,body)=>`<details data-nyt-fold="${esc(id)}" ${nyt.open.has(id)?'open':''}><summary>${label}</summary>${body}</details>`;

// The study pages are not laid out for the phone.
const nytOnPhone=()=>document.documentElement.dataset.device==='phone';
const nytHere=()=>!!document.querySelector('#nytBody');
// Opens one of the pages where it belongs.
function nytGo(view){
 const home=NYT_VIEWS[view][2];
 if(home==='exams')examState.section='plan';else if(home==='opgaveretter')bookReviewState.page='teacher';else nyt.next=view;
 navigate(home);
}
// From navigate(): what stood in Træning's place goes, and what was asked for comes. True when something stood there.
function nytTurn(p){const was=!!nyt.over;nyt.over=p==='training'?nyt.next:'';nyt.next='';return was}
// In Træning's place, with a way back. False: Træning itself is shown.
function nytOver(){
 if(!nyt.over)return false;
 // Træning's page has no margins of its own; this one is an ordinary page.
 document.body.dataset.page='study';
 if($('#content [data-nyt-over]')?.dataset.nytOver===nyt.over)return true;
 $('#content').innerHTML=`<section class="nyt" data-nyt-over="${nyt.over}" aria-label="${NYT_VIEWS[nyt.over][0]}"><div class="nyt-top"><button type="button" class="nyt-back" data-nyt-home aria-label="Tilbage">${ico('left')}</button><h2>${NYT_VIEWS[nyt.over][0]}</h2></div><div class="nyt-host"></div></section>`;
 $('[data-nyt-home]').onclick=()=>{
  if(nyt.view==='school'&&typeof schoolBack==='function'&&schoolBack())return;
  if(nyt.view==='defend'&&nyt.answer){nyt.answer=null;nytPaint();return}
  nyt.round=null;navigate('training');
 };
 nytMount($('#content .nyt-host'),nyt.over);return true;
}
function nytMount(host,view){nyt.view=view;nyt.error='';host.innerHTML='<div class="nyt-body" id="nytBody"></div>';nytPaint();nytLoad()}
async function nytLoad(){
 const view=nyt.view,ticket=++nyt.ticket;
 try{nyt.data[view]=await nytApi({today:'overview',defend:'answers',plan:'plan',teacher:'teacher',school:'school'}[view]);nyt.error='';if(view==='school')schoolTake(nyt.data.school)}
 catch(e){if(ticket===nyt.ticket)nyt.error=e.message||'Siden kunne ikke hentes.'}
 // An answer being written and a card being thought about are never painted over by what was fetched behind them.
 if(ticket===nyt.ticket&&nytHere()&&nyt.view===view&&!(view==='today'&&nyt.round)&&!(view==='defend'&&nyt.answer)&&document.activeElement?.id!=='schoolText')nytPaint();
}
function nytPaint(){
 const body=$('#nytBody');if(!body)return;
 const views={today:nytToday,defend:nytDefend,plan:nytPlan,teacher:nytTeacher,school:typeof nytSchool==='function'?nytSchool:()=>''},ready=nyt.data[nyt.view];
 body.innerHTML=(nyt.error?`<p class="nyt-error" role="alert">${esc(nyt.error)} <button type="button" class="nyt-link" data-nyt-retry>Prøv igen</button></p>`:'')+(ready?views[nyt.view]():nyt.error?'':'<p class="nyt-quiet" role="status">Henter …</p>');
 body.querySelector('[data-nyt-retry]')?.addEventListener('click',()=>{nyt.error='';nytPaint();nytLoad()});
 nytBind(body);if(nyt.view==='school'&&ready&&typeof nytSchoolBind==='function')nytSchoolBind(body);
}

// ---- On Træning's start page: three buttons over the subjects, each with the one thing worth knowing
function nytTiles(){
 if(nytOnPhone())return '';
 const daily=nyt.data.today?.daily,facts={school:nyt.data.school&&typeof schoolFact==='function'?schoolFact():'',today:!daily?'':daily.today&&!daily.due?'Færdig for i dag':daily.cards?`${Math.min(10,daily.cards)} spørgsmål`:'Ingen endnu'};
 return `<div class="tr-subject-grid tr-study">${Object.entries(NYT_VIEWS).filter(([,row])=>row[2]==='training').map(([id,[label,icon]])=>`<button type="button" class="tr-subject-choice" data-th-study="${id}"><span class="tr-study-icon" aria-hidden="true">${ico(icon)}</span><span><strong>${label}</strong>${facts[id]?`<small>${esc(facts[id])}</small>`:''}</span></button>`).join('')}</div>`;
}
function nytTilesLoad(){
 if(nytOnPhone())return;
 const shown=()=>{if(page==='training'&&!nyt.over)trainingPaintWelcome()};
 nytApi('overview').then(data=>{nyt.data.today=data;shown()}).catch(()=>{});
 nytApi('school',{light:true}).then(data=>{if(typeof schoolTake==='function')schoolTake(data);shown()}).catch(()=>{});
}

// ---- In Opgaver: what has turned up within the last week is marked
const nytNews={ids:new Set(),at:0};
const nytIsNew=id=>nytNews.ids.has(String(id));
function nytNewsLoad(){
 if(Date.now()-nytNews.at<60000)return;nytNews.at=Date.now();
 const since=new Date(Date.now()-7*864e5).toISOString();
 nytApi('news').then(({news})=>{const ids=new Set(news.filter(row=>row.found>=since).map(row=>String(row.id)));if([...ids].sort().join()===[...nytNews.ids].sort().join())return;nytNews.ids=ids;if(page==='assignments')paintAssignmentList()}).catch(()=>{});
}

// ---- In Lektier: a book exercise that stands in several lessons, one of them answered
function nytAgainLoad(){if(!nytOnPhone())nytApi('again').then(({again})=>{nyt.data.again=again;nytAgainPaint()}).catch(()=>{});nytAgainPaint()}
function nytAgainPaint(){
 const box=$('#homeworkAgain'),rows=nyt.data.again||[];if(!box)return;
 box.hidden=!rows.length;
 box.innerHTML=rows.length?`<div class="nyt-card nyt-folds">${nytFold('again',`Samme opgave i flere moduler (${rows.length})`,rows.map(row=>nytRow(`data-nyt-again="${esc(row.url)}" aria-expanded="${nyt.open.has(row.url)}"`,esc(row.title),esc(row.subject))+(nyt.open.has(row.url)?`<div class="nyt-part"><div class="nyt-part-text">${nyt.data['part-'+row.url]?nytText(nyt.data['part-'+row.url].replace(/^#{1,6}\s+(.+)$/gm,'**$1**')):'Henter …'}</div><div class="nyt-actions"><button type="button" class="btn" data-nyt-copy="${esc(row.url)}">Kopiér svaret</button><button type="button" class="btn" data-nyt-module="${esc(row.answered.url)}" data-title="${esc(row.answered.title)}">Åbn modulet</button></div></div>`:'')).join(''))}</div>`:'';
 nytBind(box);
}

// One small AI job from start to answer. what: which button is waiting, so it says so when the page is painted again.
async function nytJob(what,kind,body,done){
 if(nyt.busy[what])return;
 if(!snapshot.ai?.connected){toast('Forbind AI under Forbindelser først.');return}
 nyt.busy[what]=true;nytPaint();
 try{
  let job=await nytApi('start',{kind,client_id:nytClient,...body});
  while(['queued','running'].includes(job.status)){await new Promise(resolve=>setTimeout(resolve,700));job=await nytApi('status',{id:job.id,client_id:nytClient},20000)}
  if(job.status!=='done')throw Error(job.error||'Det blev afbrudt. Prøv igen.');
  done(job.result);
 }catch(e){toast(e.message||'Det lykkedes ikke. Prøv igen.')}
 finally{delete nyt.busy[what];nytPaint()}
}
function nytWait(what,label,busy,attributes,kind='primary'){return `<button type="button" class="btn ${kind}" ${attributes} ${nyt.busy[what]?'disabled aria-busy="true"':''}>${nyt.busy[what]?`<span class="nyt-dots" aria-hidden="true"><i></i><i></i><i></i></span>${busy}`:label}</button>`}

// ---- Dagens runde
function nytToday(){
 if(nyt.round)return nytRound();
 const {daily,course_subjects}=nyt.data.today,names=daily.subjects.map(row=>row.subject),chosen=names.includes(nyt.subject)?nyt.subject:'';
 const cards=chosen?daily.subjects.find(row=>row.subject===chosen).cards:daily.cards;
 if(!daily.cards)return '<p class="nyt-quiet">Der er ingen spørgsmål endnu.</p>';
 return `<section class="nyt-card">${nytPills('subject',[['','Alle fag'],...names.map(name=>[name,name])],chosen)}<div class="nyt-actions"><button type="button" class="btn primary nyt-big" data-nyt-round="${esc(chosen)}">Start ${nytCount(Math.min(10,cards),'spørgsmål','spørgsmål')}</button>${course_subjects.includes(chosen)?nytWait('cards-'+chosen,'Lav nye med AI','Laver spørgsmål …',`data-nyt-cards="${esc(chosen)}"`,''):''}</div></section>`;
}
async function nytStart(subject){
 try{
  const {cards}=await nytApi('round',{subject});
  if(!cards.length){toast('Der er ikke flere spørgsmål lige nu.');return}
  nyt.round={subject,cards,at:0,total:cards.length,first:{},missed:[],result:null,given:''};nytPaint();
 }catch(e){toast(e.message)}
}
function nytRound(){
 const round=nyt.round,card=round.cards[round.at];
 if(!card){
  const right=Object.values(round.first).filter(Boolean).length;
  return `<section class="nyt-card nyt-done"><p class="nyt-score"><strong>${right}</strong> af ${round.total}</p>${round.missed.length?nytFold('missed','Det kommer igen i morgen',`<ul class="nyt-missed">${round.missed.map(row=>`<li><strong>${nytText(row.answer)}</strong><span>${nytText(row.asked)}</span></li>`).join('')}</ul>`):''}<div class="nyt-actions"><button type="button" class="btn primary" data-nyt-round="${esc(round.subject)}">En runde mere</button><button type="button" class="btn" data-nyt-stop>Færdig</button></div></section>`;
 }
 const result=round.result,right=result&&result.verdict!=='wrong';
 const field=card.kind==='choice'?`<div class="nyt-options" role="group" aria-label="Svarmuligheder">${card.options.map((option,index)=>`<button type="button" class="nyt-option ${result?(option===result.answer?'is-right':option===round.given?'is-wrong':'is-rest'):''}" data-nyt-option="${index}" ${result?'aria-disabled="true"':''}><kbd>${index+1}</kbd><span>${nytText(option)}</span></button>`).join('')}</div>`:`<form class="nyt-write"><input type="text" id="nytWrite" autocomplete="off" autocapitalize="off" spellcheck="false" aria-label="Dit svar" value="${esc(round.given)}" ${result?'disabled':''}><button type="submit" class="btn primary" ${result?'hidden':''}>Svar</button></form>`;
 return `<section class="nyt-card nyt-round"><div class="nyt-progress"><span>${esc(card.subject)}${round.again?' · en gang til':''}</span><progress max="${round.cards.length}" value="${round.at+(result?1:0)}" aria-label="Runden"></progress><button type="button" class="nyt-link" data-nyt-stop>Stop</button></div>
 <h2>${nytText(card.prompt)}</h2>${card.sentence?`<p class="nyt-sentence">${nytText(card.sentence)}</p>`:''}${field}
 ${result?`<div class="nyt-result ${right?'is-right':'is-wrong'}" role="status"><strong>${result.verdict==='right'?'Rigtigt.':result.verdict==='near'?`Rigtigt, men husk accenten: ${nytText(result.answer)}`:`Det rigtige svar er ${nytText(result.answer)}.`}</strong>${result.why||(!right&&result.hint)?`<p>${nytText(result.why||result.hint)}</p>`:''}</div><div class="nyt-actions"><button type="button" class="btn primary" data-nyt-next>Næste</button>${result.url?`<button type="button" class="btn" data-nyt-book="${esc(result.url)}">Læs i bogen</button>`:''}</div>`:card.hint?`<div class="nyt-actions"><button type="button" class="nyt-link" data-nyt-hint>Hint</button></div><p class="nyt-hint" role="status"></p>`:''}</section>`;
}
async function nytGive(given){
 const round=nyt.round,card=round?.cards[round.at];if(!card||round.result||round.sending||!given.trim())return;
 round.sending=true;round.given=given;
 try{
  const result=await nytApi('answer',{card:card.id,given});if(nyt.round!==round)return;
  round.result=result;
  if(!(card.id in round.first)){
   round.first[card.id]=result.verdict!=='wrong';
   // A miss is asked once more at the end of the same round.
   if(result.verdict==='wrong'){round.missed.push({answer:result.answer,asked:card.sentence||card.prompt.trim().split(/\n\s*\n/).pop()});round.cards.push({...card,options:[...card.options].sort(()=>Math.random()-.5)})}
  }
  nytPaint();$('[data-nyt-next]')?.focus({preventScroll:true});
 }catch(e){toast(e.message)}finally{round.sending=false}
}
function nytNext(){const round=nyt.round;if(!round)return;round.at+=1;round.result=null;round.given='';round.again=round.at>=round.total;nytPaint();$('#nytWrite')?.focus({preventScroll:true})}
function nytStop(){nyt.round=null;nytPaint();nytLoad()}

// ---- Forstå dit svar
function nytDefend(){
 const {answers}=nyt.data.defend;
 if(nyt.answer){
  const row=nyt.answer,questions=row.questions||[],at=Math.min(nyt.question,Math.max(0,questions.length-1)),item=questions[at];
  if(!item)return `<section class="nyt-card"><h3>${esc(row.subject)}</h3><p class="nyt-quiet">${esc(nytLesson(row.title))}</p><div class="nyt-actions">${nytWait('ask','Stil mig tre spørgsmål','Læser besvarelsen …','data-nyt-ask')}<button type="button" class="btn" data-nyt-module="${esc(row.url)}" data-title="${esc(row.title)}">Se besvarelsen</button></div></section>`;
  const words={solid:'Det kan du stå inde for',partly:'Du er på vej',missing:'Læs det her sted igen'},what='judge-'+item.id;
  return `<section class="nyt-card nyt-question"><ol class="nyt-steps">${questions.map((each,index)=>`<li><button type="button" class="${index===at?'is-on':''} ${each.verdict?'is-'+each.verdict:''}" data-nyt-question="${index}" aria-label="Spørgsmål ${index+1}${each.verdict?': '+words[each.verdict]:''}" ${index===at?'aria-current="step"':''}>${index+1}</button></li>`).join('')}</ol>
  <h2>${nytText(item.question)}</h2>
  <textarea id="nytSaid" rows="4" aria-label="Dit svar" ${nyt.busy[what]?'disabled':''}>${esc(nyt.drafts[item.id]??item.said??'')}</textarea>
  <div class="nyt-actions">${nytWait(what,item.verdict?'Prøv igen':'Hør, om det holder','Lytter til dit svar …',`data-nyt-judge="${esc(item.id)}"`,item.verdict?'':'primary')}${item.verdict&&at<questions.length-1?`<button type="button" class="btn primary" data-nyt-question="${at+1}">Næste spørgsmål</button>`:''}${item.verdict&&at===questions.length-1?nytWait('ask','Tre nye spørgsmål','Læser besvarelsen …','data-nyt-ask',''):''}</div>
  ${item.verdict&&!nyt.busy[what]?`<div class="nyt-result is-${item.verdict}" role="status"><strong>${words[item.verdict]}</strong><p>${nytText(item.verdict==='solid'?item.good:item.missing||item.good)}</p>${item.verdict!=='solid'?nytFold('say-'+item.id,'Vis hjælp',`${item.good&&item.missing?`<p>${nytText(item.good)}</p>`:''}${item.place?`<blockquote>${nytText(item.place)}<cite>fra besvarelsen</cite></blockquote>`:''}${item.say?`<p>${nytText(item.say)}</p>`:''}`):''}</div>`:''}</section>`;
 }
 if(!answers.length)return '<p class="nyt-quiet">Der er ingen besvarelser endnu.</p>';
 const shown=nyt.open.has('answers')?answers:answers.slice(0,5);
 return `<section class="nyt-card nyt-list">${shown.map(row=>nytRow(`data-nyt-answer="${esc(row.id)}"`,esc(row.subject),esc(nytLesson(row.title)))).join('')}${answers.length>shown.length?'<button type="button" class="nyt-link" data-nyt-unfold="answers">Vis flere</button>':''}</section>`;
}
async function nytAnswer(id){
 const row=nyt.data.defend.answers.find(each=>each.id===id);if(!row)return;
 nyt.answer={...row,questions:[]};nytPaint();
 try{const {questions}=await nytApi('defended',{answer:id});if(nyt.answer?.id!==id)return;nyt.answer.questions=questions;const open=questions.findIndex(item=>!item.verdict);nyt.question=open<0?0:open;nytPaint()}catch(e){toast(e.message)}
}

// ---- Eksamensplan
function nytPlan(){
 const {exams,subjects,today}=nyt.data.plan;
 const form=`<form class="nyt-form" id="nytExam"><label>Fag<select name="subject" required>${subjects.map(name=>`<option>${esc(name)}</option>`).join('')}</select></label><label>Dato<input type="date" name="date" min="${today}" required></label><label>Prøve<select name="kind"><option value="mundtlig">Mundtlig</option><option value="skriftlig">Skriftlig</option></select></label><button type="submit" class="btn primary">Læg planen</button></form>`;
 if(!subjects.length)return '<p class="nyt-quiet">Dine fag er ikke læst fra skemaet endnu.</p>';
 return `${exams.map(exam=>{
  const topic=id=>exam.topics.find(each=>each.id===id)||{title:''},weeks=exam.weeks.filter(row=>row.items.length);
  const ticks=row=>row.items[0].kind==='all'?[[row.start+'|all','Gennemgå det hele']]:row.items.map(item=>[item.topic+'|'+item.kind,topic(item.topic).title+(item.kind==='again'?' (en gang til)':'')]);
  const boxes=row=>ticks(row).map(([mark,label])=>`<label><input type="checkbox" data-nyt-done="${esc(mark)}" ${exam.done.includes(mark)?'checked':''}><span>${esc(label)}</span></label>`).join('');
  // Only the week it has come to: this one, or the next with something left in it.
  const now=weeks.find(row=>row.end>=today&&ticks(row).some(([mark])=>!exam.done.includes(mark)));
  return `<section class="nyt-card" data-nyt-exam="${esc(exam.id)}"><div class="nyt-head"><h3>${esc(exam.subject)}, ${exam.kind}</h3><small>${exam.days===0?'i dag':exam.days===1?'i morgen':`om ${exam.days} dage`}</small></div>
  ${now?`<div class="nyt-now"><small>${now.start<=today?'Denne uge':'Fra '+nytDate(now.start)}</small>${boxes(now)}</div>`:exam.topics.length?'<p class="nyt-quiet">Du er nået det hele.</p>':'<p class="nyt-quiet">Appen har ingen forløb i faget endnu.</p>'}
  <div class="nyt-folds">${exam.topics.length?nytFold('weeks-'+exam.id,'Hele planen',`<ol class="nyt-weeks">${weeks.map(row=>`<li><small>${nytDate(row.start)}</small><div>${boxes(row)}</div></li>`).join('')}</ol>`)+nytFold('levels-'+exam.id,'Hvad er svært?',`<ul class="nyt-topics">${exam.topics.map(row=>`<li><span>${esc(row.title)}</span><div class="nyt-pick" role="group" aria-label="${esc(row.title)}">${NYT_LEVELS.map(([id,label])=>`<button type="button" class="is-${id}" aria-pressed="${exam.levels[row.id]===id}" data-nyt-level="${id}" data-topic="${esc(row.id)}">${label}</button>`).join('')}</div></li>`).join('')}</ul>`):''}</div><button type="button" class="nyt-link nyt-remove" data-nyt-exam-remove="${esc(exam.id)}" data-title="${esc(exam.subject)}">Slet planen</button></section>`;
 }).join('')}${exams.length&&!nyt.open.has('new-exam')?'<button type="button" class="nyt-link" data-nyt-unfold="new-exam">Tilføj en eksamen</button>':`<section class="nyt-card">${form}</section>`}`;
}

// ---- Lærernes rettelser
function nytTeacher(){
 const {subjects}=nyt.data.teacher;
 if(!subjects.length)return '<p class="nyt-quiet">Der er ingen kommentarer fra dine lærere endnu.</p>';
 const row=subjects.find(each=>each.subject===nyt.teacher)||subjects[0],what='patterns-'+row.subject,check='check-'+row.subject,items=nyt.check[row.subject];
 const status=(id,label)=>{const list=(items||[]).filter(item=>item.status===id);return list.length?`<h3>${label}</h3><ul class="nyt-points">${list.map(item=>`<li><strong>${nytText(item.point)}</strong><p>${nytText(item.why)}</p>${item.where?`<q>${nytText(item.where)}</q>`:''}</li>`).join('')}</ul>`:''};
 return `${nytPills('teacher',subjects.map(each=>[each.subject,each.subject]),row.subject)}<section class="nyt-card">
 ${row.patterns.length?`<div class="nyt-folds">${row.patterns.filter(point=>!point.good).concat(row.patterns.filter(point=>point.good)).map(point=>nytFold('point-'+row.subject+point.id,`${point.good?'<i class="nyt-good">Godt</i> ':''}${nytText(point.point)}`,`<p>${nytText(point.do)}</p>${point.quotes.map(quote=>`<q>${nytText(quote.quote)}</q>`).join('')}`)).join('')}</div>`:''}
 ${row.telling&&(!row.patterns.length||row.stale)?`<div class="nyt-actions">${nytWait(what,row.stale&&row.patterns.length?'Læs de nye kommentarer':'Find det, jeg skal øve','Læser kommentarerne …',`data-nyt-patterns="${esc(row.subject)}"`)}</div>`:''}
 <div class="nyt-folds">${row.patterns.length?nytFold(check,'Tjek en tekst, før du afleverer',`<textarea rows="6" data-nyt-text="${esc(row.subject)}" aria-label="Teksten, du vil aflevere">${esc(nyt.drafts[check]||'')}</textarea><div class="nyt-actions">${nytWait(check,'Tjek teksten','Læser din tekst …',`data-nyt-check="${esc(row.subject)}"`)}</div>${items?status('fix','Kig på det her')+status('self','Tjek selv')||'<p>Der er ikke noget at rette.</p>':''}`):''}${nytFold('all-'+row.subject,nytCount(row.comments.length,'kommentar','kommentarer'),nytComments(row.comments))}</div></section>`;
}
function nytComments(comments){return `<ul class="nyt-comments">${comments.map(comment=>`<li><button type="button" class="nyt-link" data-nyt-assignment="${esc(comment.assignment)}">${esc(comment.title)}</button><small>${nytDate(comment.date,true)}${comment.grade?' · karakter '+esc(comment.grade):''}</small><p>${nytText(comment.text)}</p></li>`).join('')}</ul>`}

// ---- Søg i alt
const NYT_KINDS={module:['Moduler','calendar'],answer:['Besvarelser','check'],assignment:['Afleveringer','file'],file:['Filer','folder'],chat:['Chat i moduler','chat'],training:['Træning','spark'],book:['Bøger','book'],message:['Beskeder','mail']};
// The messages the app has fetched are kept by the page itself, not on the server.
function nytMessages(text){
 const words=text.toLowerCase().split(/\s+/).filter(Boolean),found=[];
 for(const thread of (typeof messageData!=='undefined'&&messageData?.threads)||[]){
  const all=[thread.title,thread.sender,thread.preview].filter(Boolean).join(' ');
  if(words.length&&words.every(word=>all.toLowerCase().includes(word)))found.push({kind:'message',title:thread.title||'Besked',subject:thread.sender||'',date:'',text:thread.preview||'',target:{message:String(thread.id||'')}});
 }
 return found.slice(0,8);
}
// Søg i alt, for the palette: what the app has saved, and the messages the page has.
async function nytSearch(text,kind=''){
 const found=await nytApi('search',{text,kind}),messages=nytMessages(text);
 return {rows:kind==='message'?messages:[...found.rows,...(kind?[]:messages)],counts:{...found.counts,message:messages.length}};
}
function nytOpen(target){
 if(target.book)return nytApi('open-book',{url:target.book}).catch(e=>toast(e.message));
 if(target.assignment){navigate('assignments');return openAssignment(target.assignment)}
 if(target.session){navigate('training');return trainingOpen(target.session)}
 if(target.message)return navigate('messages');
 if(target.url)return openLectioModule({url:target.url,title:target.title||''},'',true);
}

// ---- everything that can be pressed
function nytBind(box){
 const each=(name,work)=>box.querySelectorAll(`[data-nyt-${name}]`).forEach(node=>{node.onclick=()=>work(node.getAttribute('data-nyt-'+name),node)});
 each('round',nytStart);each('stop',nytStop);each('next',nytNext);
 each('option',index=>nytGive(nyt.round.cards[nyt.round.at].options[Number(index)]));
 each('hint',async(_,node)=>{try{const {hint}=await nytApi('hint',{card:nyt.round.cards[nyt.round.at].id});node.hidden=true;box.querySelector('.nyt-hint').innerHTML=nytText(hint)}catch(e){toast(e.message)}});
 const write=box.querySelector('.nyt-write');if(write)write.onsubmit=event=>{event.preventDefault();nytGive($('#nytWrite').value)};
 each('cards',subject=>nytJob('cards-'+subject,'cards',{subject},result=>{toast(`${nytCount(result.made,'nyt spørgsmål','nye spørgsmål')} i ${subject}.`);nytLoad()}));
 each('book',url=>nytOpen({book:url}));each('assignment',assignment=>nytOpen({assignment}));
 each('module',(url,node)=>nytOpen({url,title:node.dataset.title}));
 each('again',async url=>{if(nyt.open.has(url)){nyt.open.delete(url);nytAgainPaint();return}nyt.open.add(url);nytAgainPaint();try{nyt.data['part-'+url]=(await nytApi('again',{url})).part||'Svaret kunne ikke findes.';nytAgainPaint()}catch(e){toast(e.message)}});
 each('copy',async url=>{try{await navigator.clipboard.writeText(nyt.data['part-'+url]||'');toast('Svaret er kopieret.')}catch{toast('Svaret kunne ikke kopieres. Markér det, og tryk ⌘C.')}});
 each('answer',nytAnswer);each('unfold',id=>{nyt.open.add(id);nytPaint()});
 each('subject',subject=>{nyt.subject=subject;nytPaint()});each('teacher',subject=>{nyt.teacher=subject;nytPaint()});
 each('question',index=>{nyt.question=Number(index);nytPaint();$('#nytSaid')?.focus({preventScroll:true})});
 each('ask',()=>{const id=nyt.answer.id;nytJob('ask','ask',{answer:id},result=>{if(nyt.answer?.id===id){nyt.answer.questions=result.questions;nyt.question=0}})});
 const said=box.querySelector('#nytSaid');if(said)said.oninput=()=>{nyt.drafts[nyt.answer.questions[Math.min(nyt.question,nyt.answer.questions.length-1)].id]=said.value};
 each('judge',question=>{const answer=nyt.answer,text=$('#nytSaid').value.trim();if(text.length<3){toast('Skriv dit svar først.');return}nytJob('judge-'+question,'judge',{answer:answer.id,question,said:text},result=>{const item=answer.questions.find(row=>row.id===question);if(item)Object.assign(item,result,{said:text})})});
 const exam=box.querySelector('#nytExam');if(exam)exam.onsubmit=async event=>{event.preventDefault();const form=exam.elements;try{nyt.data.plan=await nytApi('exam',{subject:form.subject.value,date:form.date.value,kind:form.kind.value});nyt.open.delete('new-exam');nytPaint()}catch(e){toast(e.message)}};
 const plan=async(operation,body)=>{try{nyt.data.plan=await nytApi(operation,body);nytPaint()}catch(e){toast(e.message)}},examOf=node=>node.closest('[data-nyt-exam]').dataset.nytExam;
 each('exam-remove',async(id,node)=>{if(await confirmDelete('Slet eksamensplanen',`Planen for ${node.dataset.title} bliver slettet.`))plan('exam_remove',{exam:id})});
 each('level',(level,node)=>{plan('level',{topic:node.dataset.topic,level:node.getAttribute('aria-pressed')==='true'?'':level})});
 each('done',(item,node)=>plan('done',{exam:examOf(node),item}));
 box.querySelectorAll('[data-nyt-fold]').forEach(node=>{node.ontoggle=()=>{nyt.open[node.open?'add':'delete'](node.dataset.nytFold)}});
 each('patterns',subject=>nytJob('patterns-'+subject,'patterns',{subject},result=>{const row=nyt.data.teacher.subjects.find(each=>each.subject===subject);if(row)Object.assign(row,{patterns:result.patterns,stale:false});delete nyt.check[subject]}));
 box.querySelectorAll('[data-nyt-text]').forEach(node=>{node.oninput=()=>{nyt.drafts['check-'+node.dataset.nytText]=node.value}});
 each('check',subject=>nytJob('check-'+subject,'check',{subject,text:nyt.drafts['check-'+subject]||''},result=>{nyt.check[subject]=result.items}));
}
// 1-4 chooses an answer; Enter on "Næste" is the button's own.
document.addEventListener('keydown',event=>{
 if(typeof page==='undefined'||!nytHere()||nyt.view!=='today'||!nyt.round||nyt.round.result||event.metaKey||event.ctrlKey||event.altKey||/^(?:INPUT|TEXTAREA|SELECT)$/.test(event.target?.tagName||'')||document.querySelector('dialog[open]'))return;
 const card=nyt.round.cards[nyt.round.at],index=Number(event.key)-1;
 if(card?.kind==='choice'&&index>=0&&index<card.options.length){event.preventDefault();nytGive(card.options[index])}
});
