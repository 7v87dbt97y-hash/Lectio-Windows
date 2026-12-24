
// Øvelserne i Spansk som i Billedbeskrivelser (19.12.2026, asked for: the same format and structure, and the errors
// corrected the same way; before, a row of exercises was a conversation that grew downwards, and a wrong sentence got a
// paragraph of prose). One exercise stands on the page: what to do on the left, the field to work in on the right, and
// the exercises so far as small numbered steps over them. A sentence is checked with "Tjek sætningen" and gone through
// one thing at a time, under the field: what is right, each error tried by the student first, and what is missing. That
// walk is Billedbeskrivelser's own (pdReview*, pdDeep* in picture-descriptions.js), reached through pdGuest; only the
// field, the exercise and where it is kept are this file's. The server side is lectio_core/training/sentence_feedback.py.
// The conversation underneath is the same as before: "Vis alle opgaverne" unfolds it. Only Spansk, and not an exam set.
const TRAINING_DESK_MODES=['practice','topic','quiz'],TRAINING_DESK_STEPS=8;
// sessions: {id: {last (the newest exercise seen), held (an answered one that stays until "Næste"), look (an earlier one
// opened from the steps), past (the one gone on from while the next is made), open (the one waiting for its answer here)}}.
// auto: the timer on to the next exercise ({id, session, timer}). written: {message id: the sentence's state}.
const trainingDeskKept={sessions:new Map(),written:new Map(),shown:new Set(),whys:new Map(),answers:new Map(),client:'trd'+Date.now().toString(36)+Math.random().toString(36).slice(2,12)};
function trainingDeskOn(active=trainingState.active){
 return !!active&&active.subject==='Spansk'&&!active.exam_set&&!active.exam_task&&(!!active.drill||!!active.similar?.task||TRAINING_DESK_MODES.includes(active.mode));
}
function trainingDeskShown(active=trainingState.active){return trainingDeskOn(active)&&trainingState.view==='chat'}
function trainingDeskSession(active=trainingState.active){
 const id=String(active?.id||'');let state=trainingDeskKept.sessions.get(id);if(!state){state={last:null,held:null,look:null,past:null};trainingDeskKept.sessions.set(id,state)}return state;
}
function trainingDeskCard(message){return message?.role==='assistant'&&!message.streaming&&(!!message.exercise&&typeof message.exercise==='object'||Array.isArray(message.options)&&message.options.length>0)}
// The exercises of a conversation, each from its first card to the next one's: a card asked again after a wrong answer (or
// kept under a question), and the next of its errors to put right, is the same exercise. at is the card to show: the newest one of it.
function trainingDeskGroups(messages){
 const groups=[];
 (messages||[]).forEach((message,index)=>{
  if(!trainingDeskCard(message))return;
  const group=groups[groups.length-1];
  if(group&&(message.retry||message.carried||Number(message.steps?.at)>1&&!messages[group.at].repair)){group.at=index;group.tries+=message.carried?0:1;return}
  if(group)group.to=index;
  groups.push({id:String(message.id||''),from:index,at:index,to:messages.length,tries:0,result:''});
 });
 for(const [number,group] of groups.entries()){
  const said=messages[group.at+1],next=groups[number+1];if(said?.role!=='user')continue;
  if(said.skip){group.result='skipped';continue}
  const reply=messages[group.at+2],verdict=said.checked?.verdict||(reply?.role==='assistant'?reply.check:'')||'';
  group.result=verdict||(next?'done':'');
 }
 return groups;
}
// Which exercise is on the page. One just answered right stays, with what was right about it, until the row goes on
// (trainingDeskAuto, or "Næste"); an old conversation opened again begins at its newest exercise. Choosing the
// tense is only the first half of a translation: its sentence comes at once.
function trainingDeskView(active,messages){
 const groups=trainingDeskGroups(messages),state=trainingDeskSession(active),now=groups[groups.length-1]||null;
 if(now&&state.last!==now.id){
  const before=groups.find(group=>group.id===state.last);
  const half=before&&active.mode==='writing'&&!messages[before.at]?.exercise&&messages[now.at]?.exercise?.kind==='write';
  state.held=before&&(before.result==='correct'||before.result==='skipped')&&!half&&state.past!==before.id&&active.drill?.kind!=='test'?before.id:null;
  state.last=now.id;state.past=null;
 }
 const find=id=>id?groups.find(group=>group.id===id)||null:null,look=find(state.look),held=find(state.held);
 // Nothing stands on the page only while the next one is made: did none come, the last one stands with what was said.
 const coming=!!active.busy||!!trainingState.sendLocks?.has?.(active.id||'');
 // Gone on from, and then the answer was taken back (Stop): the exercise waits again, and its next answer is seen as the first was.
 // (A sentence sent only now has no result yet, and is not taken back: left is set once the result was seen.)
 if(now&&state.past===now.id){if(now.result)state.left=now.id;else if(state.left===now.id&&!coming)state.past=state.left=null}
 const gone=!look&&!held&&now&&state.past===now.id&&coming;
 return {groups,now,look,held,gone,shown:gone?null:look||held||now};
}
function trainingDeskFocus(log,active,messages){
 const root=trainingState.root,on=trainingDeskShown(active);if(on&&page==='training'&&typeof pdReviewTurn==='function')pdReviewTurn(true);
 const all=on&&!!trainingState.similarAll?.has(active.id||'');
 const view=on?trainingDeskView(active,messages):null,shown=on&&!all?view.shown:null,paged=on&&!all&&!!view.now;
 if(log.dataset){log.dataset.similar=paged?'page':'';log.dataset.desk=on?'on':''}
 const mine=new Set(shown?messages.slice(shown.at,shown.to).filter(message=>!message.skip).map(message=>String(message.id||'')):[]);
 // (An attribute and not a class: a message's class is written again when its text has been written out.)
 for(const node of log.children||[])if(node.dataset)node.dataset.deskPast=paged&&!mine.has(node.dataset.trainingMessage)?'1':'';
 // While an answered exercise stands on the page the next one is made quietly: the thinking shows once it is waited for.
 if(root?.dataset)root.dataset.desk=!on?'':paged&&shown&&(shown.result==='correct'||shown.result==='skipped'||view.look)?'held':'on';
 if(active.similar?.task)trainingPaintSimilarTop(active,messages);else trainingDeskTop(active,messages,view,all);
 trainingDeskNav(view,paged);if(paged)trainingState.landOn=null;
 // Each exercise is read from its top; an answer asked again shows what was wrong.
 const scroll=root?.querySelector?.('#trainingScroll'),key=paged&&shown?shown.id:'',card=key+'|'+(shown?.at??'');
 if(scroll&&log.trainingDeskCard!==card){
  const same=String(log.trainingDeskCard||'').startsWith(key+'|');log.trainingDeskCard=card;
  if(paged&&!same)scroll.scrollTop=0;else if(paged)log.querySelector?.('[data-desk-past=""] .tr-desk-miss')?.scrollIntoView?.({block:'nearest'});
 }
}
// The answer to an exercise is judged on its card: the card stays while the tutor reads it, and the correction or the next
// exercise comes whole, never as prose being written. What is asked in the chat field is still answered as it is written.
function trainingDeskQuiet(active,earlier){
 const last=earlier[earlier.length-1];return trainingDeskOn(active)&&last?.role==='user'&&!!(last.answer||last.skip||last.page_line&&earlier.length===1);
}
// What to do, on a card that goes through the errors: the exercise's own words, not the explanation (it is on the card).
// An extra exercise between two errors has its own words, not those of the exercise it came from.
function trainingDeskTask(message,text){
 if(!message.steps?.said&&!message.missed)return text;
 const messages=trainingState.active?.messages||[],at=messages.findIndex(item=>String(item.id||'')===String(message.id||''));
 for(let index=at-1;index>=0;index--){const item=messages[index];if(item.role==='assistant'&&trainingDeskCard(item)&&!item.steps&&!item.missed&&!item.retry&&!!item.repair===!!message.repair)return trainingReplyExercise(item)?.text??trainingReplyChoices(item).text??text}
 return text;
}
// The page does not follow its end, as a conversation does.
function trainingDeskPaged(){const log=trainingState.root?.querySelector?.('#trainingMessages');const active=trainingState.active;return log?.dataset?.desk==='on'&&log.dataset.similar==='page'&&!active?.error&&!trainingState.clientErrors?.has?.(active?.id)}
function trainingDeskRepaint(){
 const active=trainingState.active,log=trainingState.root?.querySelector?.('#trainingMessages');if(!log||!active)return;
 const live=active.busy&&active.stream?.content&&!trainingQuietReply(active)?active.stream:null;
 trainingDeskFocus(log,active,live?[...(active.messages||[]),live]:active.messages||[]);
}
// The head: how many are right, and the exercises as numbered steps, the right ones ticked, as the sentences there.
function trainingDeskTop(active,messages,view,all){
 const box=trainingState.root?.querySelector?.('#trainingSimilarTop');if(!box)return;
 const on=!!view?.now;box.hidden=!on;
 if(!on){if(box._html){box.innerHTML='';box._html=''}return}
 const {groups,shown,now}=view,tense=group=>active.mode==='writing'&&!messages[group.at]?.exercise;
 const word={correct:'rigtig',wrong:'ikke rigtig',partial:'næsten rigtig',skipped:'sprunget over',done:'svaret'},from=Math.max(0,groups.length-TRAINING_DESK_STEPS);
 const steps=groups.slice(from).map((group,index)=>{
  const number=from+index+1,here=group===shown,done=group.result==='correct';
  return `<button type="button" class="pd-free-step${here?' is-now':''}${done?' is-done':group.result&&group!==now?' is-over':''}" data-tr-desk-go="${esc(group.id)}"${here?' aria-current="step"':''} title="Opgave ${number}${group.result?', '+word[group.result]:''}" aria-label="Opgave ${number}${group.result?', '+word[group.result]:''}">${done&&!here?'✓':number}</button>`;
 }).join('');
 const answered=groups.filter(group=>group.result&&group.result!=='skipped'&&!tense(group)).length,rights=groups.filter(group=>group.result==='correct'&&!tense(group)).length;
 const html=`<header class="tr-desk-head"><div class="pd-free-steps" role="group" aria-label="Opgaverne i rækken">${from?'<span class="tr-desk-more" aria-hidden="true">…</span>':''}${steps}</div>${answered?`<span class="pd-free-count" title="Rigtige ud af dem, du har svaret på">${rights}/${answered} rigtige</span>`:''}${typeof trainingMistakesChipHtml==='function'?trainingMistakesChipHtml(active):''}${groups.length>1?`<button type="button" class="pd-link" data-th-similar-all aria-pressed="${all}">${all?'Vis kun opgaven nu':'Vis alle opgaverne'}</button>`:''}</header>`;
 if(box._html!==html){box.innerHTML=html;box._html=html}
}
// Under the exercise: on to the next one, or back from an earlier one. A sentence's walk has its own button at its end.
function trainingDeskNav(view,paged){
 const log=trainingState.root?.querySelector?.('#trainingMessages');if(!log?.parentNode||typeof document==='undefined'||!document.createElement)return;
 let box=trainingState.root.querySelector('#trainingDeskNav');
 if(!box){box=document.createElement('div');box.id='trainingDeskNav';box.className='tr-desk-nav tr-desk';log.parentNode.insertBefore(box,log.nextSibling)}
 const shown=view?.shown,message=shown?trainingState.active?.messages?.[shown.at]:null,review=message&&typeof pdState!=='undefined'?pdState.review:null;
 const walking=!!(review&&review.picture==='tr:'+message.id&&review.open&&!review.miss&&shown.result!=='skipped');
 const html=!paged?'':view.look?'<button type="button" class="pd-button" data-tr-desk-back>Tilbage til opgaven nu</button>':(shown?.result==='correct'||shown?.result==='skipped')&&!walking&&!(shown===view.now&&trainingDeskSession().past===shown.id)?'<button type="button" class="pd-button" data-tr-desk-next>Næste opgave →</button>':'';
 if(box._html!==html){box.innerHTML=html;box._html=html}box.hidden=!html;
 trainingDeskAuto(view,paged);
}
// Answered right, the row goes on by itself (21.12.2026, asked for), after a moment to see that it was right, when
// "Gå selv videre" is on in Værktøjer (24.12.2026, asked for: off from the start). Only an
// exercise answered here and now: not one passed by (its answer is to be read), one looked back at, or an old
// conversation opened again. A press or something written on the page in the meantime ("Hvorfor?", a word, the dictionary,
// the chat field) means there is more to read: then it stays until "Næste opgave" is pressed.
const TRAINING_DESK_AUTO=1800;
function trainingDeskAutoStop(){const auto=trainingDeskKept.auto;if(!auto)return;clearTimeout(auto.timer);trainingDeskKept.auto=null}
function trainingDeskAuto(view,paged){
 const active=trainingState.active,shown=paged&&!view.look?view.shown:null,auto=trainingDeskKept.auto;
 if(auto&&(auto.id!==shown?.id||auto.session!==String(active?.id||'')))trainingDeskAutoStop();
 if(!shown||active.drill?.kind==='test')return;
 const state=trainingDeskSession(active);
 if(shown.result!=='correct'){state.open=shown===view.now&&shown.result!=='skipped'?shown.id:null;return}
 if(state.open!==shown.id)return;
 // A sentence still gone through: its corrections and tips first. With only praise left there is nothing to wait for.
 const review=trainingDeskReview(String(active.messages?.[shown.at]?.id||''));
 if(review&&(review.status!=='done'||review.steps.slice(review.step).some(step=>step.kind!=='good')))return;
 state.open=null;
 if(!trainingState.autoNext)return;
 // One corrected shows how all of it stands: that is read before the row goes on, with "Næste opgave".
 if(trainingDeskWhole(active.messages?.[shown.at],active.messages))return;
 const id=shown.id,session=String(active.id||'');
 trainingDeskKept.auto={id,session,timer:setTimeout(()=>{
  trainingDeskKept.auto=null;const now=trainingState.active;
  if(page!=='training'||!trainingDeskShown(now)||String(now.id||'')!==session||trainingState.similarAll?.has(session))return;
  if(trainingState.root?.querySelector?.('#trainingMessages [data-desk-past=""] [data-training-right][aria-expanded="true"]'))return;
  const view=trainingDeskView(now,now.messages||[]);if(!view.look&&view.shown?.id===id)trainingDeskNext();
 },TRAINING_DESK_AUTO)};
}
function trainingDeskNext(){
 trainingDeskAutoStop();
 const state=trainingDeskSession(),messages=trainingState.active?.messages||[],view=trainingDeskView(trainingState.active,messages),shown=view.shown;
 const message=shown?messages[shown.at]:null,entry=message?trainingDeskKept.written.get(String(message.id)):null;
 // The sentence never reached the app (the connection was gone when it was right): it is sent now.
 if(entry&&!entry.sent&&!shown.result&&trainingDeskDone(entry)){trainingDeskSend(String(message.id));if(!entry.sent)return}
 if(typeof pdState!=='undefined'&&String(pdState.review?.picture||'').startsWith('tr:')){pdDeepStop();pdState.review=null}
 state.look=null;state.held=null;if(shown&&shown===view.now)state.past=shown.id;
 trainingDeskRepaint();trainingPaintControls();
 const scroll=trainingState.root?.querySelector?.('#trainingScroll');if(scroll)scroll.scrollTop=0;
 trainingFocusWrite();
}
// What the student wrote on a writing exercise ------------------------------------------------------------------------
// entry: {id, task, model, first (as it was first checked), missed (something was wrong with it then), rules (what was
// corrected), done, approved, sure (as a picture's draft keeps them), sent, waits (it was not taken: sent when the student
// goes on)}. The text itself is the exercise's own draft.
function trainingDeskEntry(message){
 const id=String(message?.id||'');let entry=trainingDeskKept.written.get(id);
 if(!entry){
  entry={id,session:String(trainingState.active?.id||''),task:'',model:'',first:'',missed:false,rules:[],done:'',approved:'',sure:'',sent:false};
  trainingDeskKept.written.set(id,entry);while(trainingDeskKept.written.size>60)trainingDeskKept.written.delete(trainingDeskKept.written.keys().next().value);
 }
 entry.task=String(trainingReplyExercise(message)?.text||message.content||'');entry.model=(message.solution||[]).filter(item=>typeof item==='string').join(' / ');
 return entry;
}
// A sentence is gone through on the page when the exercise asks for Spanish. Not in a test (it ends with its result), not
// while the tutor corrects a longer text of the student's own, and not when the answer is to be in Danish.
function trainingDeskWrites(message){
 const active=trainingState.active;
 return trainingDeskShown(active)&&message?.exercise?.kind==='write'&&active.drill?.kind!=='test'&&!message.reviewState&&!message.exerciseState?.own&&typeof pdReviewHtml==='function'
  &&(active.mode==='writing'||(message.solution||[]).length>0&&!message.solution.some(item=>trainingDanishLine(String(item),'Spansk')));
}
function trainingDeskGuest(key){
 const id=String(key).slice(3),entry=trainingDeskKept.written.get(id);if(!entry)return null;
 return {
  item:{id:'tr:'+id,title:'',task:{}},next:'Næste opgave →',right:/[.!?…]\s+\S/.test(trainingExerciseDraft(id).text.trim())?'Teksten er rigtig':'Sætningen er rigtig',
  draft:()=>({lines:[],more:pdFreeLines([trainingExerciseDraft(id).text]),done:pdFreeLines([entry.done]),approved:entry.approved?{more0:entry.approved}:{},sure:entry.sure?{more0:entry.sure}:{}}),
  save(draft){trainingExerciseDraft(id).text=String(draft.more?.[0]??'');trainingKeepAnswer(id);entry.done=String(draft.done?.[0]??'');entry.approved=String(draft.approved?.more0||'');entry.sure=String(draft.sure?.more0||'')},
  shown:()=>page==='training'&&trainingState.view==='chat'&&String(trainingState.active?.id||'')===entry.session,
  paint:()=>trainingDeskPaintWritten(id),
  about:()=>({subject:'Spansk',session_id:entry.session,task:entry.task}),
 };
}
function trainingDeskDone(entry){const text=trainingExerciseDraft(entry.id).text;return !!text.trim()&&entry.done===text}
function trainingDeskReview(id){const review=typeof pdState!=='undefined'?pdState.review:null;return review&&review.picture==='tr:'+id&&review.open&&review.scope?review:null}
function trainingDeskWalkHtml(entry){
 const review=trainingDeskReview(entry.id);if(review)return pdReviewHtml({id:'tr:'+entry.id,task:{}});
 const help=entry.help||'';
 if(entry.sent||trainingDeskDone(entry))return `<div class="pd-free-actions"><p class="pd-feedback is-right" role="status"><strong>Rigtigt!</strong></p>${pdDanishHtml(pdReviewText(trainingExerciseDraft(entry.id).text))}${entry.sent?'':'<button type="button" class="pd-button" data-tr-desk-next>Næste opgave →</button>'}</div>`;
 return `<div class="pd-free-actions"><div class="pd-free-buttons">${help}<button type="button" class="pd-button" data-tr-desk-check="${esc(entry.id)}">Tjek sætningen</button></div></div>`;
}
// The card's work side: the field and, under it, the check or the walk. null: the exercise is drawn as it always was.
function trainingDeskWriteHtml(message,help={button:'',box:''}){
 if(!trainingDeskWrites(message))return null;
 const id=String(message.id||''),open=!!message.exerciseState?.open,kept=message.exerciseState?.answered?.values;
 if(!open&&!kept&&!trainingDeskKept.written.get(id)?.sent)return null;
 const entry=trainingDeskEntry(message),draft=trainingExerciseDraft(id);entry.help=help.button||'';
 if(open){
  // Open again after it was sent: the answer was taken back (Stop), or never got there.
  if(entry.sent&&!trainingState.active?.busy){entry.sent=false;entry.waits=true}
  if(message.exerciseState?.previous)trainingPrefill(message.exercise,draft,message.exerciseState.previous);
 }else if(kept&&typeof kept==='object'&&!Array.isArray(kept)){
  entry.sent=true;if(!draft.text)draft.text=String(kept.text||'');
  if(!trainingDeskReview(id)){
   const fixed=kept.first?`<p class="pd-review-fix"><del lang="es"><span class="sr-only">Du skrev først: </span>${esc(kept.first)}</del></p>`:'',rules=Array.isArray(kept.rules)&&kept.rules.length?`<h4 class="tr-desk-rules">Det rettede du</h4><ul class="pd-review-good">${kept.rules.map(rule=>`<li>${esc(rule)}</li>`).join('')}</ul>`:'';
   return `<div class="training-exercise tr-desk-write is-sent" data-training-exercise="${esc(id)}"><p class="pd-review-sentence" lang="es">${esc(kept.text||'')}</p><p class="pd-feedback is-right"><strong>Rigtigt!</strong></p>${pdDanishHtml(pdReviewText(kept.text))}${fixed}${rules}</div>`;
  }
 }
 return `<div class="training-exercise tr-desk-write${entry.sent?' is-sent':''}" data-training-exercise="${esc(id)}"><label class="pd-starter" for="trainingWrite-${esc(id)}">Skriv på spansk</label><textarea class="tr-desk-field" id="trainingWrite-${esc(id)}" data-training-write="${esc(id)}" data-tr-desk-write="${esc(id)}" rows="3" spellcheck="true" lang="es" enterkeyhint="done" data-no-word-help${entry.sent?' readonly':''}>${esc(draft.text)}</textarea><div class="tr-desk-walk" data-tr-desk-walk="${esc(id)}">${trainingDeskWalkHtml(entry)}</div>${help.box||''}</div>`;
}
// Only the field's words and what is under it are drawn again, so the page stands still.
function trainingDeskPaintWritten(id){
 const entry=trainingDeskKept.written.get(id);if(!entry||typeof document==='undefined')return;
 trainingDeskSettle(id);
 const slot=trainingState.root?.querySelector?.(`[data-tr-desk-walk="${id}"]`),field=trainingState.root?.querySelector?.(`textarea[data-tr-desk-write="${id}"]`);
 if(field){const text=trainingExerciseDraft(id).text;if(field.value!==text)field.value=text;field.readOnly=entry.sent;field.closest?.('.tr-desk-write')?.classList?.toggle('is-sent',entry.sent);pdFit(field)}
 if(slot)slot.innerHTML=trainingDeskWalkHtml(entry);
 trainingDeskRepaint();
}
// Right, and gone through: it is sent on as it stands now, with the first attempt and the rules of what was corrected, so
// the same forms come again later in the row. One with nothing to correct goes at once; the next exercise is then often
// ready when the praise has been read.
function trainingDeskSettle(id){
 const entry=trainingDeskKept.written.get(id),review=trainingDeskReview(id);if(!entry||entry.sent||review?.status!=='done')return;
 const fixes=review.steps.filter(step=>step.kind==='fix');
 for(const step of fixes)if(step.title&&!entry.rules.includes(step.title))entry.rules.push(step.title);
 if(fixes.length||Array.isArray(review.settled)&&review.settled[0]!==true)entry.missed=true;
 if(!entry.waits&&trainingDeskDone(entry)&&(!fixes.length||review.step>=review.steps.length))trainingDeskSend(id);
}
function trainingDeskSend(id){
 const entry=trainingDeskKept.written.get(id),active=trainingState.active,text=pdReviewText(trainingExerciseDraft(id).text);
 // Only the exercise that waits can be answered: not one passed by while its sentence was being read.
 const waits=(active?.messages||[]).filter(message=>['user','assistant'].includes(message.role)).pop();if(String(waits?.id||'')!==id)return;
 if(!entry||entry.sent||!text||active?.busy||String(active?.id||'')!==entry.session||!trainingOnline())return;
 entry.sent=true;entry.waits=false;
 // The send paints the page at once; the walk this comes from is drawn first.
 Promise.resolve().then(()=>trainingSend(text,{message_id:id,kind:'write',values:{text,...(entry.missed&&entry.first&&entry.first!==text?{first:entry.first}:{}),rules:entry.rules.slice(0,16)}})).then(()=>{
  const messages=trainingState.active?.messages||[],at=messages.findIndex(message=>String(message.id||'')===id);
  // Not taken: the error stands in the conversation, and the sentence waits for "Næste opgave". Sent again by itself, it
  // was sent without end for as long as the app did not take it.
  if(at>=0&&messages[at+1]?.role!=='user'){entry.sent=false;entry.waits=true;trainingDeskPaintWritten(id)}
 });
}
async function trainingDeskCheck(id){
 const message=trainingState.active?.messages?.find(item=>String(item.id||'')===id);if(!message||typeof pdReviewRun!=='function')return false;
 const entry=trainingDeskEntry(message),text=pdReviewText(trainingExerciseDraft(id).text),running=trainingDeskReview(id);
 if(entry.sent||trainingDeskDone(entry)||running?.status==='working')return true;
 if(!text){toast('Skriv sætningen først.');return true}
 if(!trainingOnline()){toast('Forbind AI for at få sætningen tjekket.');return true}
 pdReviewTurn(true);pdReviewStop();pdDeepStop();if(!entry.first)entry.first=text;entry.waits=false;
 const before=entry.sure||entry.approved,line={text,...(before?before===text?{approved:true}:{before}:{})};
 const review={picture:'tr:'+id,scope:'sentence',field:'more0',status:'working',job:'',error:'',summary:'',steps:[],settled:null,lines:[text],fields:['more0'],step:0,tries:{},open:true};
 await pdReviewRun(review,()=>api('training-translate',{action:'written-feedback',client_id:pdReviewClient,subject:'Spansk',session_id:entry.session,task:entry.task,model:entry.model,lines:[line]},30000));
 return true;
}
// A wrong answer pressed or filled in -----------------------------------------------------------------------------------
// The same card as an error in a sentence has: what it is, the sentence with the wrong word marked, why, and "Forklar fejlen
// grundigt". The fields to try again in stand under it. (Several wrong parts come one at a time: message.steps.)
function trainingDeskMiss(message,text,options){
 const active=trainingState.active,id=String(message?.id||''),open=!!(message?.exerciseState?.open||message?.choiceState?.open);
 if(!open||!trainingDeskShown(active)||message.exercise?.kind==='write')return null;
 const said=message.steps?.said||message.missed,solution=(message.solution||[]).filter(item=>typeof item==='string');
 if(!said&&!(message.local&&message.retry&&message.check==='wrong'))return null;
 let line='',at=0,wrong='';
 if(said){
  if(Array.isArray(said.values)){trainingFillParts(said.text||'').forEach((part,index,all)=>{line+=part.replace(/\*\*/g,'');if(index<all.length-1){const value=String(said.values[index]||'');if(!wrong&&!said.right?.[index]&&value){at=line.length;wrong=value}line+=value||'___'}})}
  else{line=String(said.text||'')+' → ';at=line.length;wrong=String(said.value||'');line+=wrong}
 }else if(Number.isInteger(message.choiceState?.wrong)){
  wrong=String(options[message.choiceState.wrong]||'').replace(/[*_`]/g,'');
  const asked=String(text||'').split('\n').reverse().find(row=>/_{2,}/.test(row))||'',body=asked.replace(/^[^:]*:\s*(?=\S.*_{2,})/,'').replace(/[*`]/g,''),gap=/_{2,}/.exec(body);
  if(gap){line=body.slice(0,gap.index)+wrong+body.slice(gap.index+gap[0].length);at=gap.index}else{line=wrong;at=0}
 }
 const steps=message.steps,total=Math.max(1,Number(steps?.total)||1),number=Math.min(total,Math.max(1,Number(steps?.at)||1));
 return {key:'tr:'+id,line,wrong,total,number,review:{picture:'tr:'+id,miss:true,field:'more0',status:'done',steps:[{kind:'fix',line:1,at,quote:wrong,right:solution.join(' / '),accept:[],title:wrong?`«${wrong}» passer ikke her`:'Ikke rigtigt endnu',explain:String(message.hint||'')}],settled:null,lines:[line],fields:['more0'],step:0,tries:{},open:true}};
}
function trainingDeskMissHtml(message,text,options){
 const miss=trainingDeskMiss(message,text,options);if(!miss||typeof pdDeepInner!=='function')return '';
 const id=String(message.id||''),steps=message.steps;
 // One review at a time is under way on the page: this card's, so "Forklar fejlen grundigt" knows what it is about.
 let review=miss.review;
 if(page==='training'){pdReviewTurn(true);if(pdState.review?.picture===miss.key)review=pdState.review;else{if(pdState.review)pdReviewStop();pdState.review=review}}
 trainingDeskEntry(message);
 const step=review.steps[0],
  // The reply's own words are the explanation where nothing else is: one wrong word, or the same part wrong once more.
  own=!message.local&&(message.missed||steps&&!steps.why)?trainingInlineMarkup(String(text||'').replace(/^\s*\*\*Hul \d+:\*\*\s*/,'')):'',
  why=own||(steps?trainingStepWhyHtml(message,steps):message.hint?trainingInlineMarkup(message.hint):'');
 if(steps&&!steps.why&&message.local&&!trainingMisses.has(id)&&trainingOnline())setTimeout(()=>trainingMissAsk(message),0);
 const dots=miss.total>1?`<div class="pd-review-head"><h3>Dine rettelser</h3><span class="pd-review-count">${miss.number} af ${miss.total}</span></div><div class="pd-review-dots" aria-hidden="true">${Array.from({length:miss.total},(_,index)=>`<i class="is-fix${index<miss.number-1?' is-done':index===miss.number-1?' is-now':''}"></i>`).join('')}</div>`:'';
 return `<section class="pd-review is-sentence tr-desk-miss" aria-label="Det kan du rette">${dots}<article class="pd-review-step is-fix"><p class="pd-review-kind"><span class="pd-review-icon" aria-hidden="true">!</span><span>Det kan du rette</span></p><h4>${esc(step.title)}</h4>${miss.line&&miss.line!==miss.wrong?pdReviewSentence(review,step):''}<p class="pd-review-explain"${steps?` data-training-miss="${esc(id)}"`:''}${why?'':' hidden'}>${why}</p><div class="tr-desk-ask">${miss.line?`<div class="pd-deep" id="pdDeep" aria-live="polite">${pdDeepInner(review,0)}</div>`:''}${trainingDeskShowButton(message)}</div></article></section>`;
}
// "Vis svaret" (24.12.2026, asked for): on an exercise answered wrong. It stands in the correction, or over the fields where
// there is none. Pressed, the right answer takes the place of the fields, and the one way on passes the exercise by as
// "Spring over" does, so an answer that was shown never counts as one the student gave. The key came with the exercise.
function trainingDeskKey(message){return (message?.solution||[]).filter(item=>typeof item==='string'&&item.trim())}
function trainingDeskCanShow(message){
 return trainingDeskShown()&&!!(message?.exerciseState?.open||message?.choiceState?.open)&&!!message.retry&&message.exercise?.kind!=='write'&&trainingDeskKey(message).length>0;
}
function trainingDeskShowButton(message){
 const id=String(message?.id||'');return trainingDeskCanShow(message)&&!trainingDeskKept.shown.has(id)?`<button type="button" class="pd-button is-quiet" data-tr-desk-show="${esc(id)}">Vis svaret</button>`:'';
}
function trainingDeskAnswerHtml(message){
 const id=String(message?.id||'');if(!trainingDeskCanShow(message)||!trainingDeskKept.shown.has(id))return '';
 const key=trainingDeskKey(message),fill=message.exercise?.kind==='fill'?message.exercise:null;let blank=0;
 const lines=fill&&trainingFillKeys(fill).length===key.length?fill.left.map(text=>trainingFillParts(text).map((part,index,all)=>esc(part.replace(/\*\*/g,''))+(index<all.length-1?`<span class="tr-desk-word is-right">${esc(key[blank++])}</span>`:'')).join('')):key.map(item=>esc(item));
 return `<div class="pd-feedback is-own tr-desk-right" role="status"><strong>Det rigtige svar</strong>${lines.length>1?`<ul>${lines.map(line=>`<li lang="es">${line}</li>`).join('')}</ul>`:`<p lang="es">${lines[0]}</p>`}${trainingDeskWhyHtml(message)}</div><button type="button" class="pd-button tr-desk-on" data-tr-desk-on="${esc(id)}">Videre →</button>`;
}
// "Forklar, hvorfor det er rigtigt" (24.12.2026, asked for): under the right answer, where it is shown. The same thorough
// explanation as an error has (picture-descriptions.js, pdDeepCard), of the right words: why they are right here, and why
// not the student's. Kept while the app is open: trainingDeskKept.whys {message id: {status, job, model, error, kept, open}}.
function trainingDeskWhyAbout(message){
 const key=trainingDeskKey(message),plain=text=>String(text||'').replace(/[*`]/g,''),fill=message.exercise?.kind==='fill'?message.exercise:null;let blank=0,text=key.join('\n');
 const miss=trainingDeskMiss(message,String(message.content||''),message.options||[]);
 if(fill&&trainingFillKeys(fill).length===key.length)text=fill.left.map(line=>trainingFillParts(line).map((part,index,all)=>plain(part)+(index<all.length-1?key[blank++].split('|')[0].trim():'')).join('')).join('\n');
 else if(!message.exercise&&key.length===1){const asked=plain(message.content).split('\n').reverse().find(line=>/_{2,}/.test(line));if(asked)text=asked.replace(/^[^:]*:\s*(?=\S.*_{2,})/,'').replace(/_{2,}/,key[0])}
 return {text,quote:key.join(', '),was:String(miss?.wrong||'')};
}
function trainingDeskWhyInner(id){
 const why=trainingDeskKept.whys.get(id)||{};
 if(why.status==='working')return `<p class="pd-ideas-wait" role="status"><span class="pd-ideas-think">${pdThink(why.model)}</span><span>Skriver en forklaring …</span><button type="button" class="pd-link" data-tr-desk-why-stop="${esc(id)}">Stop</button></p>`;
 return `<button type="button" class="pd-button is-quiet" data-tr-desk-why="${esc(id)}"${why.kept?` aria-expanded="${!!why.open}"`:''}>${why.kept&&why.open?'Skjul forklaringen':PD_DEEP_LABELS.good}</button>${why.status==='error'?`<p class="pd-feedback is-wrong" role="alert">${esc(why.error)}</p>`:''}${why.kept&&why.open?pdDeepCard(why.kept,'good'):''}`;
}
function trainingDeskWhyHtml(message){
 const id=String(message?.id||'');if(!id||typeof pdDeepCard!=='function'||!trainingDeskKey(message).length)return '';
 // What was wrong stands only on the card as it is drawn, not in the conversation's own message: it is read here.
 const shown=trainingDeskKept.answers;shown.set(id,trainingDeskWhyAbout(message));while(shown.size>60)shown.delete(shown.keys().next().value);
 return `<div class="tr-desk-why" data-tr-desk-why-slot="${esc(id)}" aria-live="polite">${trainingDeskWhyInner(id)}</div>`;
}
function trainingDeskWhyPaint(id){for(const slot of trainingState.root?.querySelectorAll?.('[data-tr-desk-why-slot]')||[])if(slot.dataset.trDeskWhySlot===id)slot.innerHTML=trainingDeskWhyInner(id)}
function trainingDeskWhyStop(id){
 const why=trainingDeskKept.whys.get(id);if(why?.status!=='working')return;
 if(why.job)api('training-translate',{action:'cancel',client_id:trainingDeskKept.client,id:why.job}).catch(()=>{});
 trainingDeskKept.whys.delete(id);trainingDeskWhyPaint(id);
}
async function trainingDeskWhyAsk(id){
 const active=trainingState.active,message=(active?.messages||[]).find(item=>String(item.id||'')===id),whys=trainingDeskKept.whys,before=whys.get(id);if(!message||before?.status==='working')return;
 // It is being read: the row does not go on by itself.
 trainingDeskAutoStop();
 if(before?.kept){before.open=!before.open;trainingDeskWhyPaint(id);return}
 if(!trainingOnline()){toast('Forbind AI for at få en forklaring.');return}
 for(const other of [...whys.keys()])trainingDeskWhyStop(other);
 const why={status:'working',job:'',model:'',error:'',kept:null,open:true},about=trainingDeskKept.answers.get(id)||trainingDeskWhyAbout(message),here=()=>whys.get(id)===why,client=trainingDeskKept.client,failed='Forklaringen kunne ikke laves. Prøv igen.';
 whys.set(id,why);while(whys.size>60)whys.delete(whys.keys().next().value);trainingDeskWhyPaint(id);
 try{
  let job=await api('training-translate',{action:'written-ask',client_id:client,subject:'Spansk',session_id:String(active.id||''),task:String(trainingReplyExercise(message)?.text||message.content||''),
   step:{kind:'good',title:'Det rigtige svar',quote:about.quote,text:about.text,was:about.was,answer:true,explain:'',starter:''}},30000);
  while(job&&['queued','running'].includes(job.status)){
   if(!here()){api('training-translate',{action:'cancel',client_id:client,id:job.id}).catch(()=>{});return}
   why.job=job.id;if(job.model&&job.model!==why.model){why.model=job.model;trainingDeskWhyPaint(id)}
   await new Promise(resolve=>setTimeout(resolve,200));
   if(here())job=await api('training-translate',{action:'status',client_id:client,id:job.id},15000);
  }
  if(!here())return;
  if(job?.status!=='done'||!job.why)throw new Error(String(job?.error||failed));
  Object.assign(why,{status:'done',job:'',kept:{why:String(job.why),rule:String(job.help||''),examples:Array.isArray(job.examples)?job.examples:[],remember:String(job.remember||'')}});
 }catch(error){if(!here())return;Object.assign(why,{status:'error',job:'',error:error.message||failed})}
 trainingDeskWhyPaint(id);
}
function trainingDeskShow(id){
 trainingDeskKept.shown.add(id);while(trainingDeskKept.shown.size>60)trainingDeskKept.shown.delete(trainingDeskKept.shown.values().next().value);
 // A card is only drawn again when its message is another one: this one is asked for by itself.
 const log=trainingState.root?.querySelector?.('#trainingMessages'),node=[...(log?.children||[])].find(item=>item.dataset?.trainingMessage===id);
 if(node){node.trainingMessageSignature='';log.trainingMessagesVersion='';trainingPaintMessages();trainingDeskRepaint()}
 trainingState.root?.querySelector?.(`[data-tr-desk-on="${id}"]`)?.focus?.({preventScroll:true});
}
// On from a shown answer: it has been read, so the exercise does not stand there once more with "Næste opgave".
async function trainingDeskPass(id){
 if(!trainingOnline()){toast('Forbind AI for at gå videre.');return}
 const active=trainingState.active;if(!active||active.busy)return;
 trainingDeskWhyStop(id);
 const state=trainingDeskSession(active),now=trainingDeskView(active,active.messages||[]).now;
 state.look=null;state.held=null;state.past=now?.id||null;
 await trainingSend('Spring over',{message_id:id,kind:'skip'});
 if(state.past===now?.id)state.past=null;
 if(trainingState.active?.id===active.id)trainingDeskRepaint();
}
// An exercise passed by says what a right answer is, on its own card; the next one then comes without it.
function trainingDeskSkipped(message){
 const right=(message.solution||[]).filter(item=>typeof item==='string'&&item.trim());
 return right.length?`<div class="pd-feedback is-own tr-desk-right"><strong>${message.exercise?.kind==='write'?'Sådan kan den løses':'Det rigtige svar'}</strong>${right.length>1?`<ul>${right.map(item=>`<li lang="es">${esc(item)}</li>`).join('')}</ul>`:`<p lang="es">${esc(right[0])}</p>`}${trainingDeskWhyHtml(message)}</div>`:'';
}
// The whole answer (22.12.2026, asked for): of an exercise with several sentences only the wrong ones are asked again, and
// nothing said how the others stood before the row went on. Every sentence (or pair) as the student has it now, read from
// the conversation: the exercise as it was first given, its answer, and each correction since. An extra exercise between
// two corrections is not a part of it. state: right, wrong, skipped, or '' where it is not known. null when the card is not
// one asked again with only some of its parts.
function trainingDeskWhole(message,messages=trainingState.active?.messages||[]){
 const mine=message?.exercise,kinds=['fill','match'];if(!kinds.includes(mine?.kind)||message.repair||!Array.isArray(mine.numbers))return null;
 const here=messages.findIndex(item=>String(item.id||'')===String(message.id||''));let from=here;
 while(from>=0&&!(trainingDeskCard(messages[from])&&messages[from].exercise?.kind===mine.kind&&!messages[from].repair&&!Array.isArray(messages[from].exercise.numbers)))from--;
 const whole=messages[from]?.exercise,left=whole?.left||[];if(here<0||left.length<2)return null;
 const part=card=>card?.exercise?.kind===mine.kind&&!card.repair&&Array.isArray(card.exercise.numbers)&&card.exercise.numbers.length===card.exercise.left?.length&&card.exercise.numbers.every((number,index)=>left[number-1]===card.exercise.left[index]);
 if(!part(messages[here]))return null;
 const size=text=>mine.kind==='fill'?trainingFillParts(text).length-1:1,rows=left.map((text,index)=>({number:index+1,text,values:[],marks:[],state:''}));
 for(let at=from;at<=here;at++){
  const card=messages[at],said=messages[at+1],reply=messages[at+2];if(at!==from&&!part(card)||said?.role!=='user')continue;
  const numbers=at===from?rows.map(row=>row.number):card.exercise.numbers;
  if(said.skip){for(const number of numbers)rows[number-1].state='skipped';continue}
  const values=said.answer?.kind===mine.kind&&Array.isArray(said.answer.values)?said.answer.values:null;if(!values)continue;
  const right=said.checked?.verdict==='correct'||reply?.check==='correct',marks=Array.isArray(said.checked?.marks)&&said.checked.marks.length===values.length?said.checked.marks:null;
  // What is asked again is what was wrong: a typed word the tutor accepted is marked wrong by the key alone.
  const again=reply?.role==='assistant'&&part(reply)?new Set(Array.isArray(reply.steps?.rows)?reply.steps.rows.map(row=>row+1):reply.exercise.numbers):null;
  let blank=0;
  for(const number of numbers){
   const row=rows[number-1],count=size(row.text),own=marks?marks.slice(blank,blank+count):null;
   row.values=values.slice(blank,blank+count).map(value=>mine.kind==='match'?String(card.exercise.right?.[value]??''):String(value??''));blank+=count;
   row.state=right?'right':again?again.has(number)?'wrong':'right':own?own.every(mark=>mark===true)?'right':'wrong':'';
   row.marks=row.values.map((value,index)=>row.state==='right'||row.state==='wrong'&&count>1&&own?.[index]===true);
  }
 }
 return rows.some(row=>row.values.length)?rows:null;
}
const TRAINING_DESK_STATES={right:['✓','Rigtigt'],now:['!','Den retter du nu'],wrong:['✗','Forkert, den kommer bagefter'],skipped:['–','Sprunget over'],'':['·','Ikke vurderet']};
function trainingDeskWholeHtml(message){
 const rows=trainingDeskWhole(message);if(!rows)return '';
 const open=!!message.exerciseState?.open,now=new Set(open?message.exercise.numbers:[]),rights=rows.filter(row=>row.state==='right').length;
 const word=(row,index)=>{const value=row.values[index];return value?`<span class="tr-desk-word${row.state==='skipped'||!row.state?'':row.marks[index]?' is-right':' is-wrong'}">${esc(value)}</span>`:'___'};
 return `<section class="tr-desk-whole" aria-label="Hele opgaven"><header><h3>Hele opgaven</h3><span>${rights} af ${rows.length} rigtige</span></header><ol>${rows.map(row=>{
  const state=now.has(row.number)&&row.state!=='right'?'now':row.state,[sign,label]=TRAINING_DESK_STATES[state],parts=message.exercise.kind==='fill'?trainingFillParts(row.text):null;
  return `<li class="is-${state||'open'}"><span class="tr-desk-sign" aria-hidden="true">${sign}</span><span><span class="tr-desk-line" lang="es">${parts?parts.map((part,index)=>esc(part)+(index<parts.length-1?word(row,index):'')).join(''):`${esc(row.text)} → ${word(row,0)}`}</span>${state==='right'?`<span class="sr-only">${label}</span>`:`<small>${label}</small>`}</span></li>`;
 }).join('')}</ol></section>`;
}
// An exercise's card in two parts: what to do, and where it is done. The pieces are made by trainingMessageHtml.
function trainingDeskCardHtml({cls,task,miss,work,whole='',message=null}){
 const shown=trainingDeskAnswerHtml(message),show=miss?'':trainingDeskShowButton(message);
 return `<div class="${cls} tr-desk"><div class="tr-desk-task">${task}</div><div class="tr-desk-work">${miss}${shown||(show?`<div class="tr-desk-ask">${show}</div>`:'')+work}</div>${whole}</div>`;
}

// Presses and writing -----------------------------------------------------------------------------------------------------
function trainingDeskClick(event){
 const root=trainingState.root,find=selector=>event.target.closest?.(selector);if(page!=='training'||!root?.contains?.(event.target)||!find('.tr-desk,.tr-desk-head'))return false;
 let node;
 if((node=find('[data-tr-desk-go]'))){const state=trainingDeskSession(),view=trainingDeskView(trainingState.active,trainingState.active?.messages||[]),id=node.dataset.trDeskGo;state.look=id===(view.held||view.now)?.id?null:id;trainingDeskRepaint();return true}
 if(find('[data-tr-desk-back]')){trainingDeskSession().look=null;trainingDeskRepaint();trainingFocusWrite();return true}
 if(find('[data-tr-desk-next]')||find('[data-pd-free-go]')){trainingDeskNext();return true}
 if((node=find('[data-tr-desk-show]'))){trainingDeskShow(node.dataset.trDeskShow);return true}
 if((node=find('[data-tr-desk-why]'))){trainingDeskWhyAsk(node.dataset.trDeskWhy);return true}
 if((node=find('[data-tr-desk-why-stop]'))){trainingDeskWhyStop(node.dataset.trDeskWhyStop);return true}
 if((node=find('[data-tr-desk-on]'))){trainingDeskPass(node.dataset.trDeskOn);return true}
 if((node=find('[data-tr-desk-check]'))){trainingDeskCheck(node.dataset.trDeskCheck);return true}
 const id=String(pdState.review?.picture||'').replace(/^tr:/,'');
 if(find('[data-pd-line-feedback]')){trainingDeskCheck(id);return true}
 if(find('[data-pd-review-close],[data-pd-review-stop]')){pdReviewStop();trainingDeskPaintWritten(id);trainingDeskCaret(id);return true}
 if(find('[data-pd-review-self]')){pdReviewStop();trainingDeskPaintWritten(id);trainingDeskCaret(id);return true}
 if((node=find('[data-pd-danish-again]'))){const text=node.closest('[data-pd-danish]')?.dataset?.pdDanish||'';pdDanishFetch(text,{again:true});pdDanishPaint(text);return true}
 if(find('button[data-pd-review-step],button[data-pd-review-show],button[data-pd-review-apply],button[data-pd-review-own],button[data-pd-review-mine],button[data-pd-review-way],button[data-pd-deep],button[data-pd-deep-stop]')){pdClick(event);trainingDeskOnward();return true}
 return false;
}
// The way on takes the keyboard when it comes, so Enter goes through the steps as a press does.
function trainingDeskOnward(){
 const walk=trainingState.root?.querySelector?.('.tr-desk-walk .pd-review');if(!walk||walk.contains(document.activeElement))return;
 (walk.querySelector('#pdReviewTry')||walk.querySelector('.pd-review-nav .pd-button:not(.is-quiet)'))?.focus?.({preventScroll:true});
}
function trainingDeskCaret(id){const field=trainingState.root?.querySelector?.(`textarea[data-tr-desk-write="${id}"]`);if(!field||field.readOnly)return;field.focus({preventScroll:true});field.setSelectionRange?.(field.value.length,field.value.length)}
if(typeof document!=='undefined'&&document.addEventListener){
 document.addEventListener('click',event=>{trainingDeskClick(event)});
 for(const kind of ['pointerdown','input'])document.addEventListener(kind,event=>{if(trainingState.root?.contains?.(event.target))trainingDeskAutoStop()},true);
 document.addEventListener('submit',event=>{if(event.target?.closest?.('.tr-desk-walk'))Promise.resolve().then(trainingDeskOnward)});
 document.addEventListener('input',event=>{
  const field=event.target;if(page!=='training'||!field?.closest)return;
  if(field.id==='pdReviewTry'&&field.closest('.tr-desk-walk')){pdInput(event);return}
  const id=field.dataset?.trDeskWrite;if(!id)return;
  trainingExerciseDraft(id).text=field.value;trainingKeepAnswer(id);pdFit(field);
  // Written on in a sentence whose feedback is open: the marks are no longer about what stands there.
  const entry=trainingDeskKept.written.get(id),review=trainingDeskReview(id);
  if(review&&review.status==='done'&&entry&&!entry.sent&&pdReviewText(field.value)!==pdReviewText(review.lines[0])){pdReviewStop();const slot=trainingState.root.querySelector(`[data-tr-desk-walk="${id}"]`);if(slot)slot.innerHTML=trainingDeskWalkHtml(entry)}
 });
}
