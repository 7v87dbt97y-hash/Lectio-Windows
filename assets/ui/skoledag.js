// Skoledag (from Træning's start page, see nyt.js): a school day on the student's own pensum. A timetable with lessons, breaks and a test; in a lesson
// one thing at a time: from memory, the book, the book's tasks handed in and marked, and questions without the book.
// The server side is lectio_core/study/school.py. No explanations on the page. Only the book's own quizzes have answers to
// choose between; they are shown and marked as the book does it (school_quiz.py).
const SCHOOL_WHEN=[['now','Nu'],['back','Tilbage'],['ahead','Forud']];
const SCHOOL_WORDS={right:'Rigtigt',partly:'Næsten',wrong:'Forkert',missing:'Mangler'};
const SCHOOL_KINDS={concept:'Begreb',method:'Metode',calculation:'Regnefejl',reading:'Læst forkert',depth:'Mangler begrundelse',language:'Sprog'};
const school={view:'plan',set:{subjects:null,when:'now',modules:3,minutes:45},pick:'',pickSubject:'',item:0,part:0,page:0,drafts:{},pages:{},skew:0,failed:{},saving:{},wrote:{},whole:{},quiz:{},said:{},label:{}};
const schoolDay=()=>nyt.data.school?.day||null;
const schoolBlock=()=>schoolDay()?.blocks.find(block=>block.started&&!block.ended)||null;
const schoolStep=block=>block?.steps?.[block.at]||null;
const schoolBusy=what=>!!nyt.busy['school-'+what];
function schoolTake(data){
 if(!data)return;
 nyt.data.school={...(nyt.data.school||{}),...data,subjects:data.subjects||nyt.data.school?.subjects||null};
 if(data.now)school.skew=data.now-Date.now()/1000;
}
async function schoolDo(operation,body={},ms=60000){
 try{schoolTake(await nytApi(operation,body,ms));return true}
 catch(e){toast(e.message||'Det lykkedes ikke. Prøv igen.');return false}
}
const schoolShown=()=>nytHere()&&nyt.view==='school';
// From a lesson back to the timetable, and only from there back to Træning.
function schoolBack(){const block=schoolBlock();if(school.view!=='lesson'||!block||block.kind==='break')return false;school.view='plan';schoolRedraw();return true}
function schoolRedraw(){if(schoolShown())nytPaint()}

// ---- time
const schoolNow=()=>Date.now()/1000+school.skew;
const schoolTime=seconds=>new Date(seconds*1000).toLocaleTimeString('da-DK',{hour:'2-digit',minute:'2-digit'}).replace('.',':');
// When each part begins: what has been is kept as it was, the rest follows after it.
function schoolTimes(day){
 let at=0;
 return day.blocks.map(block=>{
  const from=block.started||(block.ended?block.ended:Math.max(at||schoolNow(),at?0:schoolNow())),to=block.ended||Math.max(from+block.minutes*60,block.started?schoolNow():0);
  at=to;return [from,to];
 });
}
function schoolLeft(block){return Math.round(block.started+block.minutes*60-schoolNow())}
function schoolClock(block){const left=schoolLeft(block);return left>=0?`${Math.floor(left/60)}:${String(left%60).padStart(2,'0')}`:'Tiden er gået'}
// Only the clock itself changes every second; what is being written is never touched.
setInterval(()=>{
 const node=document.querySelector('[data-school-clock]');if(!node||typeof page==='undefined'||!schoolShown())return;
 const block=schoolBlock();if(!block)return;
 const text=schoolClock(block);if(node.textContent!==text){node.textContent=text;node.classList.toggle('is-over',schoolLeft(block)<0)}
},1000);

// ---- which page
function nytSchool(){
 const day=schoolDay(),block=schoolBlock();
 if(!day)return schoolSetup();
 if(school.view==='lesson'&&block&&block.kind!=='break'){const step=schoolStep(block);if(step)return schoolLesson(block,step)}
 return schoolPlan(day);
}
function schoolFact(){
 const day=schoolDay();if(!day)return '';
 const block=schoolBlock();
 return day.done?'Færdig':block?(block.kind==='break'?'Pause':block.kind==='test'?'Prøve':block.subject):'Klar';
}

// ---- the day is laid out
function schoolSetup(){
 const subjects=nyt.data.school.subjects,set=school.set;
 if(!subjects)return '<p class="nyt-quiet" role="status">Henter …</p>';
 if(!subjects.length)return '<p class="nyt-quiet">Appen har ikke læst noget pensum endnu.</p>';
 if(!set.subjects)set.subjects=subjects.slice(0,3).map(row=>row.subject);
 const pills=(name,label,rows,on)=>`<div class="school-choice"><small>${label}</small><div class="nyt-pills" role="group" aria-label="${label}">${rows.map(([id,text])=>`<button type="button" aria-pressed="${on(id)}" data-school-${name}="${esc(String(id))}">${esc(String(text))}</button>`).join('')}</div></div>`;
 return `<section class="nyt-card school-setup">${pills('subject','Fag',subjects.map(row=>[row.subject,row.subject]),id=>set.subjects.includes(id))}${pills('when','Pensum',SCHOOL_WHEN,id=>set.when===id)}<div class="nyt-folds">${nytFold('school-time',`${set.modules} timer på ${set.minutes} min.`,`<div class="school-two">${pills('modules','Timer',[1,2,3,4,5,6].map(count=>[count,count]),id=>set.modules===id)}${pills('minutes','Minutter',[30,45,60].map(count=>[count,count]),id=>set.minutes===id)}</div>`)}</div><div class="nyt-actions"><button type="button" class="btn primary nyt-big" data-school-make ${set.subjects.length&&!schoolBusy('make')?'':'disabled'}>Læg skemaet</button></div></section>`;
}

// ---- the timetable
function schoolPlan(day){
 const times=schoolTimes(day),now=schoolBlock(),next=day.blocks.find(block=>!block.started&&!block.ended&&block.kind!=='break');
 const line=(block,index)=>{
  const [from]=times[index],on=block===now,over=!!block.ended;
  const name=block.kind==='break'?'Pause':block.kind==='test'?'Prøve':esc(block.subject),about=block.kind==='module'?esc(block.title):'';
  const act=on?(block.kind==='break'?`<span class="school-clock" data-school-clock>${schoolClock(block)}</span>`:`<button type="button" class="btn primary" data-school-open>Fortsæt</button>`)
   :block===next?`<button type="button" class="btn ${now&&now.kind!=='break'?'':'primary'}" data-school-begin="${esc(block.id)}" ${schoolBusy('begin')||now&&now.kind!=='break'?'disabled':''}>${schoolBusy('begin')?'Åbner …':'Start'}</button>`:'';
  const change=block.kind==='module'&&!block.started&&!over?`<button type="button" class="nyt-link" data-school-pick="${esc(block.id)}" aria-expanded="${school.pick===block.id}">Skift emne</button>`:'';
  return `<li class="is-${block.kind} ${on?'is-on':''} ${over?'is-over':''}" ${on?'aria-current="step"':''}><time>${schoolTime(from)}</time><div><strong>${name}</strong>${about?`<small>${about}</small>`:''}${change}</div>${act}${school.pick===block.id?schoolPicker(block):''}</li>`;
 };
 return `${day.done?schoolSummary(day):''}<section class="nyt-card"><ol class="school-day">${day.blocks.map(line).join('')}</ol></section><button type="button" class="nyt-link" data-school-drop>${day.done?'Nyt skema':'Læg et andet skema'}</button>`;
}
function schoolPicker(block){
 const subjects=nyt.data.school.subjects||[],row=subjects.find(each=>each.subject===(school.pickSubject||block.subject))||subjects[0];if(!row)return '';
 return `<div class="school-picker">${`<div class="nyt-pills" role="group" aria-label="Fag">${subjects.map(each=>`<button type="button" aria-pressed="${each===row}" data-school-pick-subject="${esc(each.subject)}">${esc(each.subject)}</button>`).join('')}</div>`}${SCHOOL_WHEN.map(([when,label])=>{const units=row.units.filter(unit=>unit.when===when),all=nyt.open.has('school-all'),shown=all?units:units.slice(0,5);return units.length?`<div><small>${label}</small>${shown.map(unit=>nytRow(`data-school-unit="${esc(unit.key)}" ${unit.key===block.unit?'aria-current="true"':''}`,esc(unit.title),unit.tasks?`${unit.done} af ${nytCount(unit.tasks,'opgave','opgaver')}`:'')).join('')}${units.length>shown.length?'<button type="button" class="nyt-link" data-nyt-unfold="school-all">Vis flere</button>':''}</div>`:''}).join('')}</div>`;
}
function schoolSummary(day){
 const marks=day.blocks.filter(block=>block.kind==='test').flatMap(block=>block.steps.flatMap(step=>step.items.map(item=>[item,step.marks[item.id]]))).filter(([,mark])=>mark);
 const missed=marks.filter(([,mark])=>mark.verdict!=='right'),tasks=day.blocks.flatMap(block=>block.kind==='module'?block.steps.filter(step=>step.kind==='task'&&step.result).map(step=>[block,step]):[]);
 return `<section class="nyt-card nyt-done"><p class="nyt-score"><strong>${marks.filter(([,mark])=>mark.verdict==='right').length}</strong> af ${marks.length}</p><div class="nyt-folds">${missed.length?nytFold('school-missed','Det kommer igen i morgen',`<ul class="nyt-points">${missed.map(([item,mark])=>`<li><strong>${nytText(item.question)}</strong><p>${nytText(mark.answer)}</p></li>`).join('')}</ul>`):''}${tasks.length?nytFold('school-solutions','Løsninger',tasks.map(([block,step])=>`<div class="school-solved"><strong>${esc(step.title)}</strong>${step.solution?`<div class="nyt-part-text">${nytText(step.solution)}</div>`:`<button type="button" class="nyt-link" data-school-solution="${esc(step.id)}" data-block="${esc(block.id)}">Vis løsningen</button>`}</div>`).join('')):''}</div></section>`;
}

// ---- a lesson
function schoolLesson(block,step){
 const name=block.kind==='test'?'Prøve':`${esc(block.subject)} · ${esc(block.title)}`;
 const dots=block.steps.length>1?`<ol class="school-steps">${block.steps.map((row,index)=>`<li><button type="button" class="${row.done?'is-done':''} ${index===block.at?'is-on':''}" data-school-go="${index}" ${index>block.at&&!row.done&&!block.steps[index-1]?.done?'disabled':''} ${index===block.at?'aria-current="step"':''}>${esc(row.label)}</button></li>`).join('')}</ol>`:'';
 const body=step.kind==='ask'?schoolAsk(block,step):step.kind==='quiz'?schoolQuiz(block,step):step.kind==='read'?schoolRead(block,step):schoolTask(block,step);
 return `<div class="school-head"><strong>${name}</strong><span class="school-clock ${schoolLeft(block)<0?'is-over':''}" data-school-clock>${schoolClock(block)}</span></div>${dots}${body}`;
}
const schoolLast=block=>block.at>=block.steps.length-1;
const schoolOn=(block,kind='primary',label='')=>`<button type="button" class="btn ${kind}" data-school-on>${label||(schoolLast(block)?(block.kind==='test'?'Færdig':'Til pause'):'Videre')}</button>`;
function schoolWaiting(step,what,text){
 const failed=school.failed[step.id];
 return `<section class="nyt-card">${failed?`<p class="nyt-error" role="alert">${esc(failed)}</p><div class="nyt-actions"><button type="button" class="btn primary" data-school-retry="${what}">Prøv igen</button><button type="button" class="btn" data-school-on>Spring over</button></div>`:`<p class="nyt-quiet" role="status"><span class="nyt-dots" aria-hidden="true"><i></i><i></i><i></i></span>${text}</p>`}</section>`;
}

// Questions answered from memory, one at a time, and marked together
function schoolAsk(block,step){
 if(!step.items.length||step.want==='before'&&!step.items.some(item=>!item.again))return schoolWaiting(step,'questions','Laver spørgsmål …');
 const at=Math.min(school.item,step.items.length-1),item=step.items[at],mark=step.marks[item.id],marked=!!Object.keys(step.marks).length,last=at===step.items.length-1;
 const text=school.drafts[step.id+item.id]??step.answers[item.id]??'';
 const nav=step.items.length>1?`<ol class="nyt-steps">${step.items.map((row,index)=>`<li><button type="button" class="${index===at?'is-on':''} ${marked?{right:'is-solid',partly:'is-partly',wrong:'is-missing'}[step.marks[row.id]?.verdict]||'':''}" data-school-item="${index}" aria-label="Spørgsmål ${index+1}${marked?': '+(SCHOOL_WORDS[step.marks[row.id]?.verdict]||''):''}" ${index===at?'aria-current="step"':''}>${index+1}</button></li>`).join('')}</ol>`:'';
 const answer=marked?`${text?`<blockquote>${nytText(text)}</blockquote>`:''}<div class="nyt-result is-${mark.verdict}" role="status"><strong>${step.want==='before'&&mark.verdict!=='right'?'Læg mærke til det, når du læser':SCHOOL_WORDS[mark.verdict]}</strong>${mark.good?`<p>${nytText(mark.good)}</p>`:''}${mark.missing?`<p>${nytText(mark.missing)}</p>`:''}</div>${mark.answer&&mark.verdict!=='right'?`<div class="nyt-folds">${nytFold('school-answer-'+item.id,'Sådan kan det siges',`<p>${nytText(mark.answer)}</p>`)}</div>`:''}`
  :`<textarea id="schoolText" rows="7" data-item="${esc(item.id)}" aria-label="Dit svar" ${schoolBusy('mark')?'disabled':''}>${esc(text)}</textarea>`;
 const act=marked?(last?schoolOn(block):`<button type="button" class="btn primary" data-school-item="${at+1}">Næste</button>`)
  :last?nytWait('school-mark',block.kind==='test'?'Aflevér prøven':'Ret mine svar','Retter …','data-school-mark'):`<button type="button" class="btn primary" data-school-item="${at+1}">Næste</button>`;
 return `<section class="nyt-card nyt-question">${nav}<h2>${nytText(item.question)}</h2>${answer}<div class="nyt-actions">${act}</div></section>`;
}

// The book
function schoolRead(block,step){
 const at=Math.min(school.page,step.pages.length-1),more=at<step.pages.length-1;
 return `<section class="nyt-card school-book">${step.pages.length>1?`<div class="nyt-pills" role="group" aria-label="Afsnit">${step.pages.map((row,index)=>`<button type="button" aria-pressed="${index===at}" data-school-page="${index}">${esc(row.title)}</button>`).join('')}</div>`:''}<div class="school-reader" data-school-reader="${at}" data-url="${esc(step.pages[at].url)}" data-title="${esc(step.pages[at].title)}"><p class="nyt-quiet" role="status">Henter …</p></div><div class="nyt-actions">${more?`<button type="button" class="btn primary" data-school-page="${at+1}">Næste afsnit</button>`:schoolOn(block,'primary','Luk bogen')}</div></section>`;
}
function schoolFill(node,data){
 if(!node.isConnected)return;
 if(!data.items){node.innerHTML=`<div class="school-text">${nytText(data.text||'')}</div>`;return}
 node.innerHTML=`<div class="module-inline-reading">${ibogBar(data)}<div class="module-theory-scroll" tabindex="0" role="region" aria-label="${esc('Bogindhold: '+node.dataset.title)}">${data.items.map(item=>`<article class="book-reading-section">${String(item.html).replace(/<img /g,'<img loading="lazy" decoding="async" ')}</article>`).join('')}</div></div>`;
 const region=node.firstElementChild,reader=region.querySelector('.module-theory-scroll');
 paintBookColor(region,data.cover);
 reader.querySelectorAll('img').forEach(img=>{img.tabIndex=0;img.setAttribute('role','button');img.setAttribute('aria-label','Se figur i stor størrelse');img.onclick=()=>showImageViewer(img);img.onkeydown=event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();showImageViewer(img)}}});
 bindBookLinks(reader,node.dataset.url);
}
const schoolPageKey=(step,index,whole)=>step.id+'|'+index+'|'+(step.title||'')+(whole?'|hele':'');
async function schoolReader(node){
 const block=schoolBlock(),step=schoolStep(block);if(!step)return;
 const index=Number(node.dataset.schoolReader)||0,whole=!!school.whole[step.id],key=schoolPageKey(step,index,whole);
 if(school.pages[key]){schoolFill(node,school.pages[key]);return schoolWhole(node,step)}
 try{const data=await nytApi('school_page',{block:block.id,step:step.id,page:index,whole},100000);if(data.swapped){schoolTake(data);schoolRedraw();return schoolPrepare()}school.pages[key]=data;schoolFill(node,data);schoolWhole(node,step)}
 catch(e){if(node.isConnected)node.innerHTML=`<p class="nyt-error" role="alert">${esc(e.message)}</p>`}
}

// A task cut out of a page that has not been read in the lesson: the page it stands on is one click away
function schoolWhole(node,step){
 const link=node.closest('.school-book')?.querySelector('[data-school-whole]');if(!link)return;
 const cut=school.pages[schoolPageKey(step,0,false)];link.hidden=!cut?.more;
 link.textContent=school.whole[step.id]?'Kun opgaven':'Se hele siden';link.onclick=()=>{school.whole[step.id]=!school.whole[step.id];schoolRedraw()};
}
// A task: the book's own wording, a place to hand in, and the marking one error at a time
function schoolTask(block,step){
 if(step.made&&!step.body)return schoolWaiting(step,'task','Laver en opgave …');
 const busy=schoolBusy('grade'),text=school.drafts[step.id]??step.text??'';
 const files=step.files.map(file=>`<li><span>${esc(file.name)}</span>${busy?'':`<button type="button" class="nyt-link" data-school-unfile="${esc(file.file)}" aria-label="Fjern ${esc(file.name)}">Fjern</button>`}</li>`).join('');
 const wrong=(step.result?.parts||[]).filter(part=>part.verdict!=='right'),done=step.result&&!wrong.length;
 const hand=done||step.open?'':`<section class="nyt-card school-hand"><textarea id="schoolText" rows="9" aria-label="Din besvarelse" ${busy?'disabled':''}>${esc(text)}</textarea>${files?`<ul class="school-files">${files}</ul>`:''}<div class="nyt-actions">${nytWait('school-grade',step.tries?'Aflevér igen':'Aflevér','Retter …','data-school-grade')}<button type="button" class="btn" data-school-add ${busy?'disabled':''}>Læg fil ind</button>${step.tries?schoolOn(block,''):''}<input type="file" id="schoolFile" hidden multiple accept=".docx,.xlsx,.pptx,.pdf,.txt,.csv,.png,.jpg,.jpeg,.webp"></div></section>`;
 return `<section class="nyt-card school-book"><div class="nyt-head">${step.body?`<h3>${esc(step.title)}</h3>`:''}${step.made?'<small>Lavet af AI</small>':''}<button type="button" class="nyt-link" data-school-whole hidden>Se hele siden</button>${step.tries||busy?'':'<button type="button" class="nyt-link" data-school-swap>En anden opgave</button>'}</div><div class="school-reader" data-school-reader="0" data-url="${esc(step.url)}" data-title="${esc(step.title)}"><p class="nyt-quiet" role="status">Henter …</p></div></section>${step.result&&!busy?schoolResult(block,step,wrong):''}${hand}`;
}
function schoolResult(block,step,wrong){
 const {parts,good}=step.result,at=Math.min(school.part,parts.length-1),part=parts[at],next=parts.findIndex((row,index)=>index>at&&row.verdict!=='right');
 const status={right:'is-solid',partly:'is-partly',wrong:'is-missing',missing:'is-missing'};
 return `<section class="nyt-card nyt-question school-result"><div class="nyt-head"><p class="nyt-score"><strong>${parts.length-wrong.length}</strong> af ${parts.length}</p></div>${good?`<p><i class="nyt-good">Godt</i> ${nytText(good)}</p>`:''}<ol class="nyt-steps">${parts.map((row,index)=>`<li><button type="button" class="${status[row.verdict]} ${index===at?'is-on':''}" data-school-part="${index}" aria-label="${esc(row.part)}: ${SCHOOL_WORDS[row.verdict]}" ${index===at?'aria-current="step"':''}>${index+1}</button></li>`).join('')}</ol>
 <div class="nyt-result ${status[part.verdict]}"><strong>${SCHOOL_WORDS[part.verdict]}${SCHOOL_KINDS[part.kind]&&part.verdict!=='right'?` · ${SCHOOL_KINDS[part.kind]}`:''}</strong><small>${esc(part.part)}</small>${part.quote?`<q>${nytText(part.quote)}</q>`:''}<p>${nytText(part.why)}</p></div>
 ${part.hint&&!step.open?`<div class="nyt-folds">${nytFold('school-hint-'+step.id+step.tries+at,'Hint',`<p>${nytText(part.hint)}</p>`)}</div>`:''}
 ${step.solution?`<div class="nyt-part-text">${nytText(step.solution)}</div>`:''}
 <div class="nyt-actions">${next>0?`<button type="button" class="btn" data-school-part="${next}">Næste fejl</button>`:''}${!wrong.length||step.open?schoolOn(block):''}${step.can_open&&!step.open?`<button type="button" class="nyt-link" data-school-solution="${esc(step.id)}" data-block="${esc(block.id)}">Vis løsningen</button>`:''}</div></section>`;
}

// A quiz from the book, one question at a time. What is right stays; the rest can be tried again.
const schoolSaid=(step,question)=>school.said[step.id+question.id]??={...(step.answers[question.id]||{})};
const schoolSettled=result=>!!result&&(result.verdict==='right'||!!result.open);
function schoolQuiz(block,step){
 const quiz=school.quiz[step.id];if(!quiz)return schoolWaiting(step,'quiz','Henter quizzen …');
 const all=quiz.questions,at=Math.min(school.item,all.length-1),question=all[at],result=step.results[question.id],settled=schoolSettled(result),last=at===all.length-1;
 const dots=all.length>1?`<ol class="nyt-steps">${all.map((row,index)=>{const mark=step.results[row.id];return `<li><button type="button" class="${index===at?'is-on':''} ${mark?{right:'is-solid',partly:'is-partly',wrong:'is-missing'}[mark.verdict]:''}" data-school-item="${index}" aria-label="Spørgsmål ${index+1}${mark?': '+SCHOOL_WORDS[mark.verdict]:''}" ${index===at?'aria-current="step"':''}>${index+1}</button></li>`}).join('')}</ol>`:'';
 const next=last?schoolOn(block,settled?'primary':''):`<button type="button" class="btn ${settled?'primary':''}" data-school-item="${at+1}">Næste</button>`;
 return `<section class="nyt-card nyt-question school-quiz"><div class="nyt-head"><h3>${esc(step.title)}</h3><button type="button" class="nyt-link" data-school-beside aria-expanded="${!!school.whole[step.id]}">${school.whole[step.id]?'Skjul siden':'Se siden'}</button>${Object.keys(step.results).length?'':'<button type="button" class="nyt-link" data-school-swap>En anden opgave</button>'}</div>${quiz.about&&at===0?`<p>${nytText(quiz.about)}</p>`:''}${dots}${question.says?`<div class="school-says">${nytText(question.says)}</div>`:''}${(question.pictures||[]).map(src=>`<img class="school-picture" src="${esc(src)}" alt="Billede til spørgsmålet">`).join('')}<div class="school-form is-${question.form}" data-school-form="${esc(question.id)}">${SCHOOL_FORMS[question.form](question,schoolGiven(step,question,result),result,settled)}</div>${result?schoolQuizMark(question,result):''}<div class="nyt-actions">${settled?'':`<button type="button" class="btn primary" data-school-try>${result?'Ret igen':'Ret'}</button>`}${result?next:''}${result&&!settled&&result.tries>1?'<button type="button" class="nyt-link" data-school-key>Vis svaret</button>':''}</div>${last&&quiz.left?`<small class="nyt-quiet">${nytCount(quiz.left,'spørgsmål','spørgsmål')} findes kun i bogen.</small>`:''}</section>${school.whole[step.id]?`<section class="nyt-card school-book"><div class="school-reader" data-school-reader="0" data-url="${esc(step.url)}" data-title="${esc(step.title)}"><p class="nyt-quiet" role="status">Henter …</p></div></section>`:''}`;
}
// What stands in the fields: the right answers once they are shown, else what the student has answered.
const schoolGiven=(step,question,result)=>result?.open?result.solution||{}:schoolSaid(step,question);
function schoolQuizMark(question,result){
 const total=Object.keys(result.fields).length,good=Object.values(result.fields).filter(Boolean).length;
 const more=result.verdict==='right'||result.open?'':question.form==='edit'?nytCount(result.missing,'sted at rette','steder at rette'):(question.form==='choice'&&question.many||question.form==='words')?[good?nytCount(good,'rigtig','rigtige'):'',total-good?nytCount(total-good,'forkert','forkerte'):'',result.missing?result.missing+' mangler':''].filter(Boolean).join(' · '):total>1?`${good} af ${total}`:'';
 return `<div class="nyt-result is-${result.verdict}" role="status"><strong>${result.open?'Det rigtige svar':SCHOOL_WORDS[result.verdict]}</strong>${more?`<p>${more}</p>`:''}</div>`;
}
const schoolHas=(value,id)=>Array.isArray(value)?value.includes(id):value===id;
// "is-right" or "is-wrong" for a field that has been marked, and whether it is locked
function schoolField(id,result,settled){
 const mark=result?.fields?.[id];
 return {tone:result?.open?(mark===true?'is-right':'is-key'):mark===true?'is-right':mark===false?'is-wrong':'',off:settled||mark===true?'disabled':'',say:result?.open?'':mark===true?', rigtigt':mark===false?', forkert':''};
}
function schoolGap(field,said,result,settled,number){
 const {tone,off,say}=schoolField(field.id,result,settled),value=said[field.id]||'',name=`aria-label="Felt ${number}${say}" data-school-field="${esc(field.id)}" class="school-gap" ${off}`;
 return `<span class="school-field ${tone}">${field.options?`<select ${name}><option value=""></option>${field.options.map(text=>`<option value="${esc(text)}" ${text===value?'selected':''}>${esc(text)}</option>`).join('')}</select>`
  :`<input type="text" ${name} value="${esc(value)}" style="width:${Math.max(9,Math.min(34,value.length+3))}ch" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false">`}</span>`;
}
const SCHOOL_FORMS={
 choice:(question,said,result,settled)=>question.options.map(option=>{
  const on=schoolHas(said.choice,option.id),{tone}=on?schoolField(option.id,result,settled):{tone:''};
  return `<label class="school-option ${result?.open&&on?'is-key':tone}"><input type="${question.many?'checkbox':'radio'}" name="schoolChoice" value="${esc(option.id)}" ${on?'checked':''} ${settled?'disabled':''}>${option.picture?`<img src="${esc(option.picture)}" alt="${esc(option.text||'Billede')}">`:''}<span>${option.picture&&option.text?'':nytText(option.text)}</span></label>`}).join(''),
 gaps(question,said,result,settled){
  let number=0;const line=parts=>parts.map(part=>typeof part==='string'?nytText(part):schoolGap(part,said,result,settled,++number)).join('');
  return question.table?`<div class="school-scroll"><table>${question.table.map(row=>`<tr>${row.map(cell=>`<td>${line(cell)}</td>`).join('')}</tr>`).join('')}</table></div>`:`<div class="school-flow">${line(question.parts)}</div>`;
 },
 grid:(question,said,result,settled)=>{
  const short=question.many||question.columns.length<5&&question.columns.every(column=>column.text.length<34);
  return question.rows.map(row=>{const {tone,off,say}=schoolField(row.id,result,settled),label=esc(row.text||'Billede')+say;
   return `<div class="school-line ${tone}">${row.picture?`<img src="${esc(row.picture)}" alt="${esc(row.text||'Billede')}">`:''}<span>${nytText(row.text)}</span>${short?`<div class="school-picks" role="group" aria-label="${label}">${[...question.columns,...(question.loose&&!question.many?[{id:'',text:'Ingen'}]:[])].map(column=>`<label><input type="${question.many?'checkbox':'radio'}" name="school-${esc(row.id)}" data-school-pickfield="${esc(row.id)}" value="${esc(column.id)}" ${(column.id?schoolHas(said[row.id],column.id):result?.open&&!said[row.id]?.length||schoolHas(said[row.id],''))?'checked':''} ${off}><span>${nytText(column.text)}</span></label>`).join('')}</div>`
    :`<select class="school-gap" aria-label="${label}" data-school-field="${esc(row.id)}" ${off}><option value=""></option>${question.columns.map(column=>`<option value="${esc(column.id)}" ${schoolHas(said[row.id],column.id)?'selected':''}>${esc(column.text)}</option>`).join('')}</select>`}</div>`}).join('');
 },
 words(question,said,result,settled){
  const chosen=schoolLabel(question),name=id=>question.labels.find(label=>label.id===id)?.text||id;
  return `${question.labels.length>1&&!settled?`<div class="nyt-pills" role="group" aria-label="Marker som">${question.labels.map(label=>`<button type="button" aria-pressed="${label.id===chosen}" data-school-label="${esc(label.id)}">${esc(label.text)}</button>`).join('')}</div>`:''}<div class="school-flow is-words">${question.parts.map(part=>{
   if(typeof part==='string')return nytText(part);
   const {tone,off,say}=schoolField(part.id,result,settled),value=said[part.id]||'';
   return `<button type="button" class="school-word ${value?'is-marked':''} ${value||tone==='is-right'?tone:''}" data-school-word="${esc(part.id)}" aria-pressed="${!!value}" ${off} ${say?`aria-label="${esc(part.word)}${say}"`:''}>${esc(part.word)}${value&&question.labels.length>1?`<small>${esc(name(value))}</small>`:''}</button>`}).join('')}</div>`;
 },
 order(question,said,result,settled){
  const items=said.order?.length?said.order:question.items;
  return `<ol class="school-order">${items.map((text,index)=>{const mark=result?.fields?.[index];
   return `<li class="${result?.open?'is-key':mark===true?'is-right':mark===false?'is-wrong':''}"><span>${nytText(text)}</span>${settled?'':`<button type="button" class="nyt-link" data-school-move="${index},-1" aria-label="Flyt op" ${index?'':'disabled'}>↑</button><button type="button" class="nyt-link" data-school-move="${index},1" aria-label="Flyt ned" ${index<items.length-1?'':'disabled'}>↓</button>`}</li>`}).join('')}</ol>`;
 },
 edit:(question,said,result,settled)=>`<textarea rows="${Math.min(14,Math.max(4,Math.ceil(question.text.length/70)+1))}" data-school-field="text" aria-label="Ret teksten" spellcheck="false" ${settled?'disabled':''}>${esc(said.text??question.text)}</textarea>`
};
const schoolLabel=question=>question.labels.some(label=>label.id===school.label[question.id])?school.label[question.id]:question.labels[0].id;
// Another task has taken this one's place: what was kept for the old one is not the new one's.
function schoolForget(id){delete school.failed[id];delete school.quiz[id];delete school.whole[id];for(const key of Object.keys(school.said))if(key.startsWith(id)){clearTimeout(school.saving[key]);delete school.said[key]}school.item=0}
async function schoolFetchQuiz(block,step){
 const key='school-make-'+step.id;if(school.quiz[step.id]||nyt.busy[key])return;
 nyt.busy[key]=true;delete school.failed[step.id];
 try{const data=await nytApi('school_quiz',{block:block.id,step:step.id},130000);if(data.swapped){schoolForget(step.id);schoolTake(data)}else school.quiz[step.id]=data}
 catch(e){school.failed[step.id]=e.message||'Quizzen kunne ikke hentes.'}
 finally{delete nyt.busy[key];if(schoolShown()&&school.view==='lesson'&&schoolStep(schoolBlock())?.id===step.id)schoolRedraw()}
}
function schoolBindQuiz(box,block,step){
 const quiz=school.quiz[step.id];if(!quiz){if(!school.failed[step.id])schoolFetchQuiz(block,step);return}
 const question=quiz.questions[Math.min(school.item,quiz.questions.length-1)],said=schoolSaid(step,question),form=box.querySelector('[data-school-form]'),key=step.id+question.id;
 const keep=()=>{clearTimeout(school.saving[key]);school.saving[key]=setTimeout(()=>{nytApi('school_write',{block:block.id,step:step.id,item:question.id,said}).catch(()=>{})},700)};
 const fresh=node=>{const tone=node.closest('.is-wrong');tone?.classList.remove('is-wrong')};
 const again=selector=>{keep();schoolRedraw();document.querySelector(selector)?.focus({preventScroll:true})};
 form.querySelectorAll('[data-school-field]').forEach(node=>{node.oninput=()=>{said[node.dataset.schoolField]=node.value;if(node.matches('input'))node.style.width=Math.max(9,Math.min(34,node.value.length+3))+'ch';fresh(node);keep()}});
 form.querySelectorAll('[name=schoolChoice]').forEach(node=>{node.onchange=()=>{said.choice=[...form.querySelectorAll('[name=schoolChoice]:checked')].map(row=>row.value);form.querySelectorAll('.is-wrong').forEach(row=>row.classList.remove('is-wrong'));keep()}});
 form.querySelectorAll('[data-school-pickfield]').forEach(node=>{node.onchange=()=>{const id=node.dataset.schoolPickfield;said[id]=[...form.querySelectorAll('[data-school-pickfield]:checked')].filter(row=>row.dataset.schoolPickfield===id).map(row=>row.value);fresh(node);keep()}});
 form.querySelectorAll('[data-school-label]').forEach(node=>{node.onclick=()=>{school.label[question.id]=node.dataset.schoolLabel;schoolRedraw()}});
 form.querySelectorAll('[data-school-word]').forEach(node=>{node.onclick=()=>{const id=node.dataset.schoolWord,label=schoolLabel(question);if(step.results[question.id]?.fields&&said[id])delete step.results[question.id].fields[id];said[id]=said[id]===label?'':label;again(`[data-school-word="${id}"]`)}});
 form.querySelectorAll('[data-school-move]').forEach(node=>{node.onclick=()=>{
  const [index,by]=node.dataset.schoolMove.split(',').map(Number),items=[...(said.order?.length?said.order:question.items)];
  [items[index],items[index+by]]=[items[index+by],items[index]];said.order=items;if(step.results[question.id])step.results[question.id].fields={};again(`[data-school-move="${index+by},${by}"]`);
 }});
 const attempt=async()=>{
  if(question.form==='order'&&!said.order)said.order=[...question.items];if(question.form==='edit'&&said.text===undefined)said.text=question.text;
  if(!Object.values(said).some(value=>value?.length)){toast('Svar på spørgsmålet først.');return}
  clearTimeout(school.saving[key]);if(schoolBusy('try'))return;nyt.busy['school-try']=true;
  await schoolDo('school_try',{block:block.id,step:step.id,question:question.id,said});delete nyt.busy['school-try'];schoolRedraw();
  document.querySelector('.school-quiz .nyt-actions .primary')?.focus({preventScroll:true});
 };
 form.onkeydown=event=>{if(event.key==='Enter'&&!event.isComposing&&event.target.matches('input')){event.preventDefault();attempt()}};
 box.querySelector('[data-school-beside]')?.addEventListener('click',()=>{school.whole[step.id]=!school.whole[step.id];schoolRedraw()});
 box.querySelector('[data-school-try]')?.addEventListener('click',attempt);
 box.querySelector('[data-school-key]')?.addEventListener('click',async()=>{await schoolDo('school_key',{block:block.id,step:step.id,question:question.id});schoolRedraw()});
 box.querySelectorAll('.school-quiz img').forEach(img=>{img.onclick=event=>{event.preventDefault();showImageViewer(img)}});
}

// ---- what happens
// What the lesson needs from the AI is made while the student writes and reads: questions and, where the book has none, a task.
async function schoolPrepare(){
 const block=schoolBlock();if(!block||block.kind==='break')return;
 for(const step of block.steps){
  const what=step.kind==='ask'&&step.want&&!step.items.some(item=>!item.again)?'questions':step.kind==='task'&&step.made&&!step.body?'task':'';
  if(what&&!school.failed[step.id])await schoolMake(block,step,what);
  if(step.kind==='quiz'&&!school.failed[step.id])await schoolFetchQuiz(block,step);
  // The book's tasks are fetched while the student writes from memory, so they stand ready with their pictures.
  const key=schoolPageKey(step,0,false);
  if(step.kind==='task'&&!step.made&&!step.body&&!school.pages[key])await nytApi('school_page',{block:block.id,step:step.id},100000).then(data=>{if(data.swapped)schoolTake(data);else school.pages[key]=data}).catch(()=>{});
 }
}
async function schoolMake(block,step,what){
 const key='school-make-'+step.id;if(nyt.busy[key])return;
 nyt.busy[key]=true;delete school.failed[step.id];
 try{schoolTake(await schoolRun('school-'+what,{block:block.id,step:step.id}))}
 catch(e){school.failed[step.id]=e.message||'Det lykkedes ikke.'}
 // Only repainted when it is what the student is waiting for: nothing written is disturbed.
 finally{delete nyt.busy[key];if(schoolShown()&&school.view==='lesson'&&schoolStep(schoolBlock())?.id===step.id)schoolRedraw()}
}
async function schoolRun(kind,body){
 if(!snapshot.ai?.connected)throw Error('Forbind AI under Forbindelser først.');
 let job=await nytApi('start',{kind,client_id:nytClient,...body},180000);
 while(['queued','running'].includes(job.status)){await new Promise(resolve=>setTimeout(resolve,900));job=await nytApi('status',{id:job.id,client_id:nytClient},20000)}
 if(job.status!=='done')throw Error(job.error||'Det blev afbrudt. Prøv igen.');
 return job.result;
}
async function schoolHand(what,kind,body,done){
 if(schoolBusy(what))return;nyt.busy['school-'+what]=true;schoolRedraw();
 try{schoolTake(await schoolRun(kind,body));done?.()}
 catch(e){toast(e.message||'Det lykkedes ikke. Prøv igen.')}
 finally{delete nyt.busy['school-'+what];schoolRedraw()}
}
function schoolSave(block,step,item,text){
 const key=step.id+(item||'');school.drafts[key]=text;clearTimeout(school.saving[key]);
 school.saving[key]=setTimeout(()=>{nytApi('school_write',{block:block.id,step:step.id,item,text}).catch(()=>{})},700);
}
async function schoolFiles(block,step,files){
 for(const file of files){
  if(file.size>25_000_000){toast(file.name+' er for stor. En fil må højst fylde 25 MB.');continue}
  const data=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]||'');reader.onerror=()=>reject(Error('Filen kunne ikke læses.'));reader.readAsDataURL(file)}).catch(e=>{toast(e.message);return ''});
  if(data)await schoolDo('school_file',{block:block.id,step:step.id,name:file.name||'billede.png',data},120000);
 }
 schoolRedraw();
}
async function schoolOnward(){
 const block=schoolBlock();if(!block)return;
 school.item=0;school.part=0;school.page=0;
 if(schoolLast(block)){if(await schoolDo('school_end',{block:block.id}))school.view='plan'}
 else await schoolDo('school_go',{block:block.id,at:block.at+1});
 schoolRedraw();$('#content')?.scrollIntoView?.({block:'start'});
}
function nytSchoolBind(box){
 const each=(name,work)=>box.querySelectorAll(`[data-school-${name}]`).forEach(node=>{node.onclick=()=>work(node.getAttribute('data-school-'+name),node)});
 const set=school.set,redraw=schoolRedraw,block=schoolBlock(),step=schoolStep(block);
 each('subject',name=>{set.subjects=set.subjects.includes(name)?set.subjects.filter(row=>row!==name):[...set.subjects,name];if(set.subjects.length)set.modules=Math.min(6,Math.max(1,set.subjects.length));redraw()});
 each('when',when=>{set.when=when;redraw()});each('modules',count=>{set.modules=Number(count);redraw()});each('minutes',count=>{set.minutes=Number(count);redraw()});
 each('make',async()=>{nyt.busy['school-make']=true;redraw();await schoolDo('school_make',set);delete nyt.busy['school-make'];school.view='plan';redraw()});
 each('drop',async()=>{const day=schoolDay();if(!day.done&&day.blocks.some(row=>row.started)&&!await confirmDelete('Læg et andet skema','Dagens skema og svarene i det bliver slettet.'))return;await schoolDo('school_drop');school.drafts={};school.pages={};school.failed={};school.quiz={};school.said={};redraw()});
 each('pick',id=>{school.pick=school.pick===id?'':id;school.pickSubject='';nyt.open.delete('school-all');redraw()});each('pick-subject',name=>{school.pickSubject=name;redraw()});
 each('unit',async unit=>{await schoolDo('school_unit',{block:school.pick,unit});school.pick='';redraw()});
 each('begin',async id=>{nyt.busy['school-begin']=true;redraw();const ok=await schoolDo('school_begin',{block:id},170000);delete nyt.busy['school-begin'];if(ok){school.view='lesson';school.item=0;school.part=0;school.page=0;school.failed={}}redraw();schoolPrepare()});
 each('open',()=>{school.view='lesson';school.item=0;redraw();schoolPrepare()});
 each('go',async at=>{school.item=0;school.part=0;school.page=0;await schoolDo('school_go',{block:block.id,at:Number(at)});redraw()});
 each('on',schoolOnward);each('item',index=>{school.item=Number(index);redraw();$('#schoolText')?.focus({preventScroll:true})});each('page',index=>{school.page=Number(index);redraw()});each('part',index=>{school.part=Number(index);redraw()});
 each('retry',async what=>{delete school.failed[step.id];redraw();if(what==='quiz')await schoolFetchQuiz(block,step);else await schoolMake(block,step,what)});
 if(step?.kind==='quiz'&&box.querySelector('.school-quiz,.nyt-quiet')&&school.view==='lesson')schoolBindQuiz(box,block,step);
 const text=box.querySelector('#schoolText');if(text&&step)text.oninput=()=>schoolSave(block,step,text.dataset.item||'',text.value);
 each('mark',()=>{const answers={};step.items.forEach(item=>{answers[item.id]=school.drafts[step.id+item.id]??step.answers[item.id]??''});if(!Object.values(answers).some(value=>value.trim())){toast('Skriv dit bud først.');return}schoolHand('mark','school-mark',{block:block.id,step:step.id,answers},()=>{school.item=0})});
 each('grade',()=>{const written=text?.value.trim()||'';if(written.length<3&&!step.files.length){toast('Skriv din besvarelse, eller læg en fil ind.');return}schoolHand('grade','school-grade',{block:block.id,step:step.id,text:written},()=>{const parts=schoolStep(schoolBlock())?.result?.parts||[];school.part=Math.max(0,parts.findIndex(part=>part.verdict!=='right'))})});
 each('swap',async(_,node)=>{node.disabled=true;await schoolDo('school_swap',{block:block.id,step:step.id},150000);schoolForget(step.id);redraw();schoolPrepare()});
 each('unfile',async file=>{await schoolDo('school_unfile',{block:block.id,step:step.id,file});redraw()});
 each('solution',async(id,node)=>{await schoolDo('school_solution',{block:node.dataset.block,step:id});redraw()});
 const file=box.querySelector('#schoolFile');each('add',()=>file?.click());if(file)file.onchange=()=>schoolFiles(block,step,[...file.files]);
 const hand=box.querySelector('.school-hand');
 if(hand){
  hand.ondragover=event=>{if([...event.dataTransfer.types].includes('Files')){event.preventDefault();hand.classList.add('is-drop')}};
  hand.ondragleave=()=>hand.classList.remove('is-drop');
  hand.ondrop=event=>{hand.classList.remove('is-drop');if(event.dataTransfer.files.length){event.preventDefault();schoolFiles(block,step,[...event.dataTransfer.files])}};
  hand.onpaste=event=>{const files=[...event.clipboardData?.files||[]];if(files.length){event.preventDefault();schoolFiles(block,step,files)}};
 }
 box.querySelectorAll('[data-school-reader]').forEach(schoolReader);
}
