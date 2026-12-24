// Rettelser ét trin ad gangen (8.12.2026, asked for: "Ret min besvarelse" in the same design as the feedback on a
// picture description; before, the correction stood all at once, as a chat answer). The tutor's correction (a reply's
// review: strengths, errors with their places) is gone through one step at a time on the reply's card: something good
// first, then the text from start to end, each step with the student's own sentence and only its own words marked. An
// error is tried by the student first and checked against the tutor's correction; a right fix is praised. At the end:
// everything good, and the way on to the practice, which is the reply's own text and exercise (hidden until then, see
// training-review-steps.css). "Hele rettelsen" shows the card as it was (trainingReviewHtml). Each correction keeps its
// place by its reply (trainingStepStates, kept in Træning's storage), and the card is painted again in place.
// What was good names the student's words in «» (TRAINING_PROMPT, review), so they are marked where they stand.
const TRS_KINDS={good:{label:'Det gjorde du godt',icon:'✓'},fix:{label:'Det kan du rette',icon:'!'},tip:{label:'Det mangler',icon:'+'}};
const TRS_PRAISE=['Rigtigt!','Præcis!','Flot, det er rigtigt!','Godt rettet!'];
const TRS_KEPT=40;
const trainingStepStates=new Map(Object.entries(typeof trainingStored==='function'?trainingStored('review-steps',{})||{}:{}));
function trsSave(){
 while(trainingStepStates.size>TRS_KEPT)trainingStepStates.delete(trainingStepStates.keys().next().value);
 if(typeof trainingStore==='function')trainingStore('review-steps',Object.fromEntries(trainingStepStates));
}
function trsQuote(text){const found=String(text||'').match(/«([^»]{1,240})»/);return found?found[1].trim():''}
function trsFind(text,words){
 if(!text||!words)return -1;
 const at=text.indexOf(words);if(at>=0)return at;
 const lower=text.toLowerCase().indexOf(words.toLowerCase());return lower>=0&&text.slice(lower,lower+words.length).toLowerCase()===words.toLowerCase()?lower:-1;
}
// The steps of a correction: the first good thing, then the errors' places and the other good things in the order they
// stand in the text. A place that is not found in the text (an answer sent as a file) keeps the tutor's order after
// them; a good thing that is not found is only in the list at the end.
function trsSteps(state){
 const text=String(state?.text||''),errors=Array.isArray(state?.errors)?state.errors:[],strengths=Array.isArray(state?.strengths)?state.strengths:[];
 const marks=typeof trainingErrorMarks==='function'?trainingErrorMarks(text,errors):[];
 const places=[];
 errors.forEach((error,index)=>(error.places||[]).forEach((place,at)=>{
  const mark=marks.find(item=>item.error===index&&item.place===at);
  places.push({kind:place.wrong?'fix':'tip',rule:String(error.rule||''),why:String(error.why||''),wrong:String(place.wrong||''),right:String(place.right||''),
   start:mark?mark.start:-1,end:mark?mark.end:-1,part:error.places.length>1?[at+1,error.places.length]:null});
 }));
 const goods=strengths.map(title=>{const quote=trsQuote(title),start=trsFind(text,quote);return {kind:'good',title:String(title),quote,start,end:start>=0?start+quote.length:-1}});
 const first=goods.shift(),rest=[...places,...goods.filter(good=>good.start>=0)];
 rest.sort((a,b)=>(a.start<0?Infinity:a.start)-(b.start<0?Infinity:b.start));
 return first?[first,...rest]:rest;
}
// A correction is gone through in steps in a conversation (not on a set's task, which has its own walk), when it has
// errors. Its state: {step, tries, done, whole}. A correction the conversation has gone on from starts as gone through.
function trsState(message){
 const id=String(message?.id||''),review=message?.reviewState;
 if(!id||review?.stage!=='review'||!Array.isArray(review.errors)||!review.errors.length||trainingState.active?.exam_task)return null;
 let state=trainingStepStates.get(id);
 if(!state){
  const messages=trainingState.active?.messages||[],at=messages.findIndex(item=>String(item?.id||'')===id);
  state={step:0,tries:{},done:at>=0&&messages.slice(at+1).some(item=>item?.role==='user'),whole:false};
  trainingStepStates.set(id,state);trsSave();
 }
 return state;
}
function trsMarked(text){return trainingInlineMarkup(String(text||'').replace(/[«»]/g,'\u0001')).replace(/\u0001([^\u0001]*)\u0001/g,'<mark class="trs-mark is-good">$1</mark>')}
// The sentence a step is about, with its words marked (after a right fix, the right words in their place).
function trsSentence(text,step,fixed){
 if(step.start<0){
  if(step.kind==='fix')return `<p class="trs-sentence"><span class="trs-said">Du skrev</span> <mark class="trs-mark is-${fixed?'fixed':'fix'}">${esc(fixed?step.right:step.wrong)}</mark></p>`;
  return '';
 }
 const stops=/[.!?\n]/;let from=step.start,to=step.end;
 while(from>0&&!stops.test(text[from-1]))from--;
 while(to<text.length&&!stops.test(text[to]))to++;if(to<text.length&&text[to]!=='\n')to++;
 let before=text.slice(from,step.start),after=text.slice(step.end,to);
 if(before.length>160)before='… '+before.slice(-150).replace(/^\S*\s/,'');
 if(after.length>160)after=after.slice(0,150).replace(/\s\S*$/,'')+' …';
 const words=fixed?step.right:text.slice(step.start,step.end);
 return `<p class="trs-sentence">${esc(before.replace(/^\s+/,''))}<mark class="trs-mark is-${fixed?'fixed':step.kind}">${esc(words)}</mark>${esc(after.replace(/\s+$/,''))}</p>`;
}
function trsNorm(text){return String(text??'').normalize('NFC').replace(/\s+/g,' ').trim().replace(/[.!?,;:]+$/,'')}
function trsFold(text){return trsNorm(text).normalize('NFD').replace(/\p{M}/gu,'').toLowerCase()}
// The student's fix against the tutor's: the words as written, the same words again, right, right but for accents or
// capitals, or wrong. When the correction itself is only accents or capitals, only the exact words are right.
function trsCheck(step,given){
 const value=trsNorm(given),was=trsNorm(step.wrong),right=trsNorm(step.right);if(!value)return {empty:true};
 if(value===was)return {result:'same'};
 if(value===right)return {result:'right'};
 if(trsFold(right)===trsFold(was)||trsFold(value)!==trsFold(right))return {result:'wrong'};
 return {result:'accent'};
}
// An explanation that holds the right words (and they are not in the student's own words already) would give the fix
// away over the field it is tried in: it comes when the student has tried, or the correction is shown.
function trsGives(step){
 const right=trsFold(step.right),why=trsFold(String(step.why||'').replace(/[*_`]/g,''));
 return step.kind==='fix'&&right.length>1&&why.includes(right)&&!trsFold(step.wrong).includes(right);
}
function trsFixRow(step){return `<p class="trs-fix"><del><span class="sr-only">Du skrev: </span>${esc(step.wrong)}</del><span aria-hidden="true">→</span><ins><span class="sr-only">Rigtigt: </span>${esc(step.right)}</ins></p>`}
function trsStepHtml(id,text,step,index,tried){
 const kind=TRS_KINDS[step.kind],fixed=tried.result==='right'||tried.result==='accent';
 const title=step.kind==='good'?trsMarked(step.title):esc(step.rule)+(step.part?` <small>${step.part[0]} af ${step.part[1]}</small>`:'');
 let body=trsSentence(text,step,fixed&&step.kind==='fix');
 if(step.kind!=='good'&&step.why)body+=!trsGives(step)||tried.result||tried.shown?`<div class="trs-explain">${trainingInlineMarkup(step.why)}</div>`:'<p class="trs-explain trs-later">Prøv først selv. Forklaringen kommer, når du har prøvet.</p>';
 if(step.kind==='fix'){
  if(fixed)body+=`<p class="trs-result is-right" role="status">${tried.result==='accent'?'<strong>Næsten rigtigt!</strong> Se lige accenterne og de store bogstaver:':`<strong>${TRS_PRAISE[index%TRS_PRAISE.length]}</strong>`}</p>${trsFixRow(step)}`;
  else if(tried.shown)body+=`<p class="trs-result" role="status">Sådan skal det være:</p>${trsFixRow(step)}`;
  else{
   const said=tried.result==='same'?'Det er de ord, du skrev. Ret dem i feltet, eller tryk Vis rettelsen.':tried.result==='wrong'?'Det er ikke den rettelse, jeg har. Prøv igen, eller tryk Vis rettelsen for at se den.':'';
   const value=tried.given??step.wrong,long=Math.max(step.wrong.length,step.right.length)>60;
   const field=long?`<textarea id="trsTry" data-trs-input rows="3" spellcheck="false" autocomplete="off">${esc(value)}</textarea>`:`<input id="trsTry" data-trs-input value="${esc(value)}" spellcheck="false" autocomplete="off">`;
   body+=`<form class="trs-try" data-trs-try="${esc(id)}"><label for="trsTry">Ret ordene</label><div class="trs-row">${field}<button type="submit" class="tk-primary">Tjek</button><button type="button" class="tk-plain" data-trs-show>Vis rettelsen</button></div>${said?`<p class="trs-result is-wrong" role="status">${said}</p>`:''}</form>`;
  }
 }
 if(step.kind==='tip'&&step.right)body+=tried.shown?`<p class="trs-fix"><span class="trs-said">Det mangler</span><ins>${esc(step.right)}</ins></p>`:`<p class="trs-tip-show"><button type="button" class="tk-plain" data-trs-show>Vis, hvad der mangler</button></p>`;
 return `<div class="trs-step is-${step.kind}"><p class="trs-kind"><span class="trs-icon" aria-hidden="true">${kind.icon}</span>${kind.label}</p><h4>${title}</h4>${body}</div>`;
}
function trsEndHtml(state,steps,strengths){
 const fixes=steps.filter(step=>step.kind==='fix'),own=fixes.filter(step=>{const tried=state.tries[steps.indexOf(step)]||{};return tried.result==='right'||tried.result==='accent'}).length;
 const good=strengths.length?`<h4>Det gjorde du godt</h4><ul class="trs-good">${strengths.map(item=>`<li>${trsMarked(item)}</li>`).join('')}</ul>`:'';
 const count=fixes.length?`<p class="trs-sum">${own===fixes.length?(fixes.length===1?'Du rettede fejlen selv.':`Du rettede alle ${fixes.length} fejl selv.`):`Du rettede ${own} af ${fixes.length} fejl selv.`} Nu øver vi fejlene, én ad gangen.</p>`:'';
 return `<div class="trs-step is-end"><p class="trs-kind"><span class="trs-icon" aria-hidden="true">✓</span>Til sidst</p>${good}${count}</div>`;
}
// The card of a reply's correction: the steps, or (gone through) one line with the way back to them; '' when the
// correction is not gone through in steps (the card stands as before).
function trainingReviewStepsHtml(message){
 const state=trsState(message);if(!state)return '';
 const id=String(message.id),review=message.reviewState,text=String(review.text||''),steps=trsSteps(review),strengths=review.strengths||[];
 const fixes=steps.filter(step=>step.kind==='fix').length;
 if(state.done){
  const line=`${strengths.length===1?'1 ting gjort godt':strengths.length+' ting gjort godt'} · ${review.errors.length===1?'1 fejl':review.errors.length+' fejl'}`;
  return `<section class="tr-steps is-done" data-tr-steps="${esc(id)}" aria-label="Rettelsen"><div class="trs-done"><p><span class="trs-icon" aria-hidden="true">✓</span><strong>Rettelsen er gennemgået</strong><small>${line}</small></p><div class="trs-done-actions"><button type="button" class="tk-plain" data-trs-again>Gå den igennem igen</button><button type="button" class="tk-plain" data-trs-whole aria-expanded="${!!state.whole}">${state.whole?'Skjul hele rettelsen':'Hele rettelsen'}</button></div></div>${state.whole&&typeof trainingReviewHtml==='function'?trainingReviewHtml(review):''}</section>`;
 }
 const at=Math.max(0,Math.min(steps.length,Number(state.step)|0)),end=at===steps.length;
 const dots=steps.map((step,index)=>`<i class="is-${step.kind}${index<at?' is-done':index===at?' is-now':''}"></i>`).join('');
 const count=end?'Til sidst':`Trin ${at+1} af ${steps.length}`;
 const card=end?trsEndHtml(state,steps,strengths):trsStepHtml(id,text,steps[at],at,state.tries[at]||{});
 const back=at?`<button type="button" class="tk-plain" data-trs-step="${at-1}">Forrige</button>`:'';
 const on=end?`<button type="button" class="tk-primary" data-trs-practice>${fixes?'Øv fejlene':'Videre'}</button>`:`<button type="button" class="tk-primary" data-trs-step="${at+1}">${at===steps.length-1?'Videre':'Næste'}</button>`;
 return `<section class="tr-steps is-open" data-tr-steps="${esc(id)}" aria-label="Rettelse af din tekst, ${esc(count)}"><header class="trs-head"><h3>Rettelse af din tekst</h3><span class="trs-count">${count}</span><button type="button" class="trs-link" data-trs-whole>Hele rettelsen</button></header><div class="trs-dots" aria-hidden="true">${dots}<i class="is-end${end?' is-now':''}"></i></div>${card}<div class="trs-nav">${back}${on}</div></section>`;
}
// The reply and its correction as the conversation paints them (the review state is worked out from the conversation).
function trsReply(id){
 const messages=trainingState.active?.messages||[],message=messages.find(item=>String(item?.id||'')===String(id));if(!message)return null;
 const review=trainingReviewState(trainingCorrections(messages).get(String(id)));return review?{...message,reviewState:review}:null;
}
// The card painted again where it stands; gone through, the reply's own text and exercise come in sight under it.
function trsPaint(id,focus=''){
 if(typeof document==='undefined')return;
 const reply=trsReply(id),html=reply?trainingReviewStepsHtml(reply):'';if(!html)return;
 const name=typeof CSS!=='undefined'&&CSS.escape?CSS.escape(String(id)):String(id).replace(/["\\]/g,'\\$&');
 for(const box of document.querySelectorAll(`[data-tr-steps="${name}"]`)){
  const holder=document.createElement('div');holder.innerHTML=html;const fresh=holder.firstElementChild;box.replaceWith(fresh);
  if(focus)fresh.querySelector(focus)?.focus?.({preventScroll:true});
  const top=fresh.getBoundingClientRect?.().top;if(Number.isFinite(top)&&top<60)fresh.scrollIntoView?.({block:'start',behavior:'smooth'});
 }
}
function trsStep(id){const state=trainingStepStates.get(String(id));return state?Math.max(0,Number(state.step)|0):0}
function trsTry(form){
 const id=form.dataset.trsTry,state=trainingStepStates.get(id),review=trsReply(id)?.reviewState;if(!state||!review)return;
 const at=trsStep(id),step=trsSteps(review)[at],field=form.querySelector('[data-trs-input]');if(!step||!field)return;
 const checked=trsCheck(step,field.value);if(checked.empty){field.focus?.();return}
 state.tries[at]={...(state.tries[at]||{}),given:field.value,result:checked.result};trsSave();
 trsPaint(id,checked.result==='right'||checked.result==='accent'?'[data-trs-step],[data-trs-practice]':'[data-trs-input]');
}
function trainingReviewStepsClick(event){
 const box=event.target?.closest?.('[data-tr-steps]');if(!box)return false;
 const id=box.dataset.trSteps,state=trainingStepStates.get(id);if(!state)return false;
 const hit=selector=>event.target.closest(selector);
 let focus='';
 if(hit('[data-trs-step]')){state.step=Number(hit('[data-trs-step]').dataset.trsStep)|0;focus='[data-trs-input],.trs-nav .tk-primary'}
 else if(hit('[data-trs-show]')){const at=trsStep(id);state.tries[at]={...(state.tries[at]||{}),shown:true};focus='.trs-nav .tk-primary'}
 else if(hit('[data-trs-practice]')){state.done=true;state.whole=false}
 else if(hit('[data-trs-whole]')){state.whole=state.done?!state.whole:true;state.done=true}
 else if(hit('[data-trs-again]')){state.done=false;state.whole=false;state.step=0}
 else return false;
 event.preventDefault?.();trsSave();trsPaint(id,focus);return true;
}
if(typeof document!=='undefined'&&document.addEventListener){
 document.addEventListener('click',event=>{trainingReviewStepsClick(event)});
 document.addEventListener('submit',event=>{const form=event.target?.closest?.('[data-trs-try]');if(!form)return;event.preventDefault();trsTry(form)},true);
 document.addEventListener('input',event=>{
  const field=event.target?.closest?.('[data-trs-input]'),form=field?.closest?.('[data-trs-try]');if(!form)return;
  const id=form.dataset.trsTry,state=trainingStepStates.get(id);if(!state)return;const at=trsStep(id);state.tries[at]={...(state.tries[at]||{}),given:field.value};
 });
}
