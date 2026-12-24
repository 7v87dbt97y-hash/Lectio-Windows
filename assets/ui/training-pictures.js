// Billedopgaverne i eksamenssættene som i Billedbeskrivelser (22.12.2026, asked for: the same layout and the same way of
// working). A question of a set in Spansk that has a picture to write about (give it a title, describe it, finish the
// sentences, tell its story, write what they say) stands in the page of Billedbeskrivelser itself, put into the task's page:
// the picture, the words and the checks on the left; the sentences one at a time, Tjek sætningen, Få feedback, Ordbogen, Hjælp
// and the sheets on the right. Before, the picture and one long field stood under each other in half the page, beside the
// reading text, and the field sprang to its top while it was written in.
// The page is picture-descriptions.js's own (#pdWork, pdTaskHtml …); this file makes the question into an item it can show
// (trainingPictureItem, id "ex:set:task"), puts the page in and takes it out again, and keeps the set's own record: the
// text is the task's draft as before, and an answer whose whole feedback has nothing left to put right is kept as right.
// The server knows the same id (lectio_core/training/exam_pictures.py), so the feedback sees the set's picture and its task.
const TRAINING_PICTURE_LONG=/\be?-?mail(?:en|s)?\b|artikel|blog|\bbrev(?:et)?\b|essay|\b\d{2,}\s+ord\b/i,TRAINING_PICTURE_NUMBERS={en:1,'én':1,to:2,tre:3,fire:4,fem:5,seks:6,syv:7,'otte':8},TRAINING_PICTURE_MOST=9;
const trainingPicture={items:new Map(),item:null,size:null};
function trainingPictureId(set,task){return 'ex:'+set+':'+task}
function trainingPictureFind(id){return trainingPicture.items.get(String(id||''))}
// How many sentences (or lines of a dialogue) the task asks for: {least, most}; null when it does not say.
function trainingPictureCount(text){
 const one='(\\d{1,2}|'+Object.keys(TRAINING_PICTURE_NUMBERS).join('|')+')',found=new RegExp(`(?:^|[^\\p{L}\\d])${one}(?:\\s*(?:[-–]|til)\\s*${one})?\\s+(?:\\p{L}+\\s+){0,2}(?:sætninger|sætning|replikker|linjer)`,'iu').exec(String(text||''));if(!found)return null;
 const number=word=>Number(word)||TRAINING_PICTURE_NUMBERS[String(word||'').toLowerCase()]||0,least=number(found[1]),most=number(found[2])||least;
 return least>0?{least:Math.min(least,TRAINING_PICTURE_MOST),most:Math.min(Math.max(least,most),TRAINING_PICTURE_MOST)}:null;
}
// The beginnings to finish ("1. La familia va", "b) | Vemos que"), when the task is that; else none.
function trainingPictureStarters(text){
 if(!/færdig|fuldfør/i.test(text))return [];
 return String(text).split('\n').map(line=>/^\s*(?:[a-h]\s*[).]|\d{1,2}\s*[).])\s*\|?\s*(\p{L}.*)$/iu.exec(line)?.[1].replace(/[\s.…_|]+$/,'').trim()).filter(Boolean);
}
// The question as Billedbeskrivelser's page has a photo, or null when it is not one to write about a picture.
function trainingPictureItem(set,task,subject,kind=''){
 const text=String(task?.text||'').trim(),pictures=(Array.isArray(task?.images)?task.images:[]).map(image=>trainingTaskPictureUrl(set,image)).filter(Boolean);
 if(subject!=='Spansk'||!pictures.length||!/billede|foto/i.test(text)||TRAINING_PICTURE_LONG.test(text))return null;
 const starters=trainingPictureStarters(text);if(starters.length<2&&trainingTaskClickable(task))return null;
 const id=trainingPictureId(set,task.id),group=task.group||{},key=JSON.stringify([text,pictures,task.label,group.title,group.subtitle,kind]),kept=trainingPicture.items.get(id);if(kept?.key===key)return kept;
 const finish=starters.length>1,titled=!finish&&/\btitel\b/i.test(text),dialogue=!finish&&/dialog|replik/i.test(text),count=finish?null:trainingPictureCount(text);
 const item={id,key,exam:{set,task:task.id},title:String(task.label||'Opgaven'),place:[group.title,group.subtitle||kind].filter(Boolean).join(' · '),figures:pictures,images:[],
  // One box for each sentence asked for; a task that does not say how many has the page's own 5.
  free:finish?0:count?.most||5,least:finish?starters.length:count?.least||0,kind:finish?'finish':dialogue?'dialogue':titled?'title':'describe',
  task:{instruction:finish?text.split('\n').filter(line=>!starters.some(starter=>line.includes(starter))).join('\n').trim():text,starters:finish?starters:titled?['Título:']:[],labels:titled?['Titel']:[],
   ending:titled?'Begrund dit valg, én sætning ad gangen':dialogue?'Skriv dialogen, én replik ad gangen':/histori/i.test(text)?'Fortæl historien, én sætning ad gangen':'Beskriv billedet, én sætning ad gangen',verbs:[],glossary:[]}};
 trainingPicture.items.set(id,item);return item;
}
// The question that is open, when it is one of these. Without the sheets (the material is not put in, or could not be read)
// the task stands as the set's other questions do.
function trainingPictureOf(active,task){
 if(!active?.exam_set||!task||typeof pdTaskHtml!=='function'||pdState.data?!pdState.data?.installed:pdState.error)return null;
 return trainingPictureItem(active.exam_set,task,active.subject,trainingTaskKind(active.exam_set,task.id));
}
function trainingPictureShown(){
 return !!trainingPicture.item&&page==='training'&&trainingState.view==='task'&&trainingTaskKey()==='task:'+trainingPicture.item.exam.set+':'+trainingPicture.item.exam.task&&trainingState.root?.isConnected!==false&&!!trainingState.root?.querySelector?.('#pdRoot');
}
const TRAINING_PICTURE_SHELL='<div class="pd-page is-exam" id="pdPage"><div class="pd-work" id="pdWork"><div class="pd-library" id="pdRoot"></div></div></div>';

// Put in and taken out ---------------------------------------------------------------------------------------------------
function trainingPicturePaint(item){
 const work=trainingState.root?.querySelector?.('#pdWork');if(!work)return;
 if(work._item===item&&trainingPicture.item===item&&pdState.picture===item.id){trainingPictureFoot();return}
 pdIdeasStop();pdDictForget();
 // A question to Hjælp ended when the task was left: it says so, instead of thinking for ever, and can be asked again.
 if(pdAsk.picture!==item.id)pdAskReset(item.id);else if(!work._item&&pdAsk.status==='working')pdAskStop();
 trainingPicture.item=item;work._item=item;
 Object.assign(pdState,{tab:'pictures',picture:item.id,focus:null,wording:null,adding:null});
 trainingPictureSeed(item);if(!work._bound){work._bound=true;pdBind(work)}
 // The fields are fitted to their lines when the column gets another width (the set beside the task, a pane).
 trainingPicture.size?.disconnect?.();
 if(typeof ResizeObserver!=='undefined'){let wide=work.clientWidth;trainingPicture.size=new ResizeObserver(()=>{if(work.clientWidth!==wide){wide=work.clientWidth;if(trainingPictureShown())pdFitAll()}});trainingPicture.size.observe(work)}
 if(!pdState.data)pdLoad();
 pdPaint();
}
// Billedbeskrivelser gets its own place back: the tab and the photo that were open there.
function trainingPictureLeave(){
 if(!trainingPicture.item)return;
 trainingPicture.item=null;trainingPicture.size?.disconnect?.();trainingPicture.size=null;pdIdeasStop();pdRecall();Object.assign(pdState,{focus:null,wording:null,adding:null});
}

// The text ----------------------------------------------------------------------------------------------------------------
function trainingPictureText(item,draft=pdDraft(item.id)){return pdDraftText(item,draft)}
// Written in the boxes, the text is the task's draft too, as one text: what the tutor is asked about and what is handed in.
function trainingPictureKeep(id,draft){
 const item=trainingPictureFind(id);if(!item)return;
 trainingState.drafts['task:'+item.exam.set+':'+item.exam.task]=trainingPictureText(item,draft);trainingStore('drafts',trainingState.drafts);
}
// What was written to the question before it stood like this (the draft, else the last answer) is put in the boxes, once.
function trainingPictureSeed(item){
 const kept=(pdMemory().exams||{})[item.id];if(kept&&!kept.plain)return;
 const active=trainingState.active,said=(active?.messages||[]).filter(message=>message.role==='user').pop(),draft=String(trainingState.drafts['task:'+item.exam.set+':'+item.exam.task]||'').trim();
 // Only once the conversation is here: its last answer is what there is to put in.
 if(trainingState.opening)return;
 const text=draft||(trainingTaskVerdict(active)||said?.answer?String(trainingTaskStage(active).answer?.content||''):'');
 if(text.trim()&&(kept?.plain||!(pdMemory().drafts||{})[item.id]))pdSaveDraft(item.id,trainingPictureSplit(item,text));
 pdRemember({exams:{...(pdMemory().exams||{}),[item.id]:{...(pdMemory().exams||{})[item.id],seeded:true,plain:undefined}}});
}
// Written in the one field instead (the sheets could not be read): that is the newer text, and it goes into the boxes when
// the question stands there again.
function trainingPicturePlain(active=trainingState.active,task=trainingActiveTask(active)){
 const item=task&&trainingPictureItem(active.exam_set,task,active.subject,trainingTaskKind(active.exam_set,task.id)),exams=item&&pdMemory().exams||{};
 if(item&&exams[item.id]&&!exams[item.id].plain)pdRemember({exams:{...exams,[item.id]:{...exams[item.id],plain:true}}});
}
// One text into the boxes: its lines, and the sentences in them. What is more than there are boxes stays in the last one.
function trainingPictureSplit(item,text){
 const parts=String(text).split('\n').flatMap(line=>line.split(/(?<=[.!?…])\s+(?=[\p{Lu}¿¡])/u)).map(part=>part.trim()).filter(Boolean),starters=item.task.starters,lines=[],more=[];
 if(item.kind==='title'&&parts.length)lines.push(parts.shift().replace(/^(?:t[íi]tulo|titel)\s*:\s*/i,''));
 else if(item.kind==='finish'){
  const rest=[];
  for(const part of parts){const bare=part.replace(/^\s*(?:[a-h]\s*[).]|\d{1,2}\s*[).])\s*/i,''),at=starters.findIndex((starter,index)=>lines[index]===undefined&&pdFold(bare).startsWith(pdFold(starter)));if(at>=0)lines[at]=bare;else rest.push(bare)}
  for(const part of rest){const at=starters.findIndex((_,index)=>lines[index]===undefined);if(at>=0)lines[at]=part;else lines[starters.length-1]+=' '+part}
  return {lines:starters.map((_,index)=>lines[index]||''),more:[],done:[],approved:{}};
 }
 while(parts.length)more.push(more.length===item.free-1?parts.splice(0).join(' '):parts.shift());
 return {lines,more,done:[],approved:{}};
}
// What the task itself asks for, over the sheet's own checks. A dialogue and beginnings to finish are not descriptions.
function trainingPictureChecks(item,draft=pdDraft(item.id)){
 const written=(item.free?draft.more:draft.lines).filter(line=>String(line).trim()).length,name=item.kind==='dialogue'?'replikker':'sætninger';
 const first=[...(item.kind==='title'?[['En titel','',!!String(draft.lines[0]||'').trim()]]:[]),...(item.least?[[`${item.least}${item.free>item.least?'-'+item.free:''} ${name}`,`${Math.min(written,item.least)}/${item.least}`,written>=item.least]]:[])];
 return {first,sheet:item.kind==='describe'||item.kind==='title'};
}

// The answer kept in the set ------------------------------------------------------------------------------------------------
// The feedback on the whole text has nothing left: every line stands as the feedback has it right, and the server says that
// the text does what the task asks (solves). Then it is right in the set too; the tutor is not asked for a second opinion.
function trainingPictureSettle(review){
 const item=trainingPictureFind(review?.picture);if(!item||review.scope||review.status!=='done'||review.solves!==true)return;
 const {lines,fields}=pdReviewLines(item,pdDraft(item.id));
 if(!lines.length||fields.length!==review.fields.length||!fields.every((field,index)=>String(field)===String(review.fields[index])&&lines[index].approved))return;
 pdRemember({exams:{...(pdMemory().exams||{}),[item.id]:{seeded:true,right:trainingPictureText(item)}}});
 trainingPictureSave(item);
}
// What is left when every sentence written is right and there are as many as the task asks for: the title, or the last look
// at the whole answer. null while something is still to be written or checked, and when the answer is right in the set.
function trainingPictureFinish(item,draft=pdDraft(item.id)){
 const written=draft.more.filter(line=>String(line).trim()).length;
 if(trainingPictureApproved(item)||item.free&&written<Math.max(1,item.least)||draft.more.some((line,index)=>String(line).trim()&&!pdFreeDone(draft,index)))return null;
 const open=item.task.starters.findIndex((_,index)=>{const text=pdReviewText(draft.lines[index]);return !text||draft.approved?.[index]!==text}),button=(attributes,label)=>quiet=>`<button type="button" class="pd-button${quiet?' is-quiet':''}" ${attributes}>${label}</button>`;
 if(open<0){
  // The whole answer was read as it stands, and something was missing: that is said, not that only the last look is left.
  const read=(pdMemory().reviews||{})[item.id],now=pdReviewLines(item,draft).lines,same=read?.solves===false&&read.lines?.length===now.length&&now.every((line,index)=>line.text===read.lines[index]),tip=same&&read.steps.find(step=>step.kind==='tip');
  return {ready:true,text:tip?`Det mangler: ${esc(tip.title)}.`:'Nu mangler kun det sidste tjek.',html:button('data-pd-feedback',tip?'Tjek hele svaret igen':'Gør opgaven færdig →')};
 }
 if(item.kind!=='title')return null;
 return {ready:false,text:String(draft.lines[open]||'').trim()?'Titlen er ikke tjekket endnu.':'Skriv også en titel.',html:button(`data-pd-line-feedback="${open}"`,'Tjek titlen')};
}
function trainingPictureApproved(item){const right=(pdMemory().exams||{})[item.id]?.right;return !!right&&right===trainingPictureText(item)}
function trainingPictureBusy(active=trainingState.active){return !!active?.busy||trainingState.sendLocks.has(active?.id||trainingDraftKey(active))}
async function trainingPictureSave(item=trainingPicture.item){
 const active=trainingState.active;if(!item||trainingPicture.item!==item||!trainingPictureShown()||!trainingPictureApproved(item)||trainingTaskVerdict(active)==='correct'||trainingPictureBusy(active))return;
 trainingState.taskRetry='';await trainingSend(trainingPictureText(item),{kind:'picture'});trainingPictureFoot();
}
// Under the writing: past the question, or that it is right and on to the next one.
function trainingPictureFootHtml(item){
 const active=trainingState.active,{onward,html}=trainingTaskOnward(active),busy=trainingPictureBusy(active),talk=active?.id&&active.messages?.length?`<button type="button" class="pd-link" data-tk-chat>Se samtalen om opgaven</button>`:'';
 if(trainingTaskVerdict(active)==='correct')return `<div class="tk-picture-right" role="status"><span class="tk-verdict-mark" aria-hidden="true">${trainingHubIcon(trainingVerdicts.correct.icon)}</span><div><strong>Opgaven er løst</strong><small>Du kan stadig skrive videre på teksten.</small></div>${html}</div>${talk}`;
 if(trainingPictureApproved(item)){
  const error=trainingState.clientErrors.get(active?.id||trainingDraftKey(active))||active?.error||'';
  return `<div class="tk-picture-right" role="status"><div><strong>Dit svar er rigtigt</strong><small>${esc(busy?'Gemmer det i sættet …':error||'Det er ikke gemt i sættet endnu.')}</small></div><button type="button" class="tk-primary" data-tk-picture-save${busy?' disabled':''}>Gem svaret</button></div>${talk}`;
 }
 return `<button type="button" class="pd-button is-quiet" data-tk-skip>${trainingPictureFinish(item)?.ready?onward?'Gå videre':'Afslut':onward?'Spring over':'Spring over og afslut'}</button>${talk}`;
}
function trainingPictureFoot(){
 const box=trainingState.root?.querySelector?.('#trainingPictureFoot'),item=trainingPicture.item;if(!box||!item)return;
 const html=trainingPictureFootHtml(item);if(box._html!==html){box.innerHTML=html;box._html=html}
}
