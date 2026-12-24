// One shared selection handler for reading text throughout the app.
const wordHelpState={client:crypto.randomUUID(),epoch:0,popup:null,range:null,request:null,job:null,timer:null,observer:null,busy:false,flow:null,action:null,actionSelection:null,selectionTimer:null,selecting:false,mode:'explain',translateAction:null,markedFields:[],markedBox:null,history:[],opened:null,place:null};

// Spanish and English (1 Dec 2026): a double click on a word offers both a translation and an explanation, and the
// words of the answer can be marked again for their own answer. Other subjects keep the plain explanation.
const WORD_HELP_LANGUAGES=[[/^\s*spansk/i,'Spansk'],[/^\s*engelsk/i,'Engelsk']];
function wordHelpLanguage(subject){const found=WORD_HELP_LANGUAGES.find(([pattern])=>pattern.test(String(subject||'')));return found?found[1]:''}
// A marking inside an open answer in Spanish or English: the answer's own text, start and end in the same popup.
function wordHelpNested(element,end){
 const popup=element?.closest?.('.word-help'),text='[data-word-answer],[data-word-example]';
 return popup&&popup.dataset.nested==='1'&&popup.contains(end)&&element.closest(text)&&end.closest(text)?popup:null;
}

function wordHelpInputSelection(){
 const element=document.activeElement,tag=element?.tagName?.toLowerCase();
 if(!element?.isConnected||!['input','textarea'].includes(tag)||element.closest('[data-no-word-help],.word-help,.word-help-action'))return null;
 if(tag==='input'&&!['text','search'].includes(element.type||'text'))return null;
 const start=element.selectionStart,end=element.selectionEnd;
 if(typeof start!=='number'||typeof end!=='number'||start===end)return null;
 const word=element.value.slice(start,end).trim();
 if(!word||word.length>2500||!/[\p{L}]|\d\s*[=+×÷√∑-]/u.test(word))return null;
 return {word,context:element.value.slice(Math.max(0,start-650),end+1000).trim().slice(0,4000),element,input:true,
  range:{startContainer:element,getBoundingClientRect:()=>element.getBoundingClientRect()}};
}

// The blanks of an exercise sentence a selection runs over: a marking goes on through them. Only the exercise's own
// blanks (Træning): any other field (a search box, a form) is left as it is.
const WORD_HELP_BLANK='input[data-training-blank]';
function wordHelpFields(range){
 const common=range?.commonAncestorContainer,element=common?.nodeType===1?common:common?.parentElement;
 if(!element?.querySelectorAll||typeof range.intersectsNode!=='function')return [];
 return [...element.querySelectorAll(WORD_HELP_BLANK)].filter(field=>{try{return range.intersectsNode(field)}catch{return false}});
}

// Text as the student sees it: what stands in a blank is part of it, and an empty blank is ___, as the exercise
// writes it. root is an element or the copied contents of a range.
function wordHelpFieldText(root){
 if(!root)return '';
 if(typeof document==='undefined'||typeof document.createTreeWalker!=='function')return root.textContent||'';
 let text='';const walker=document.createTreeWalker(root,5);
 for(let node=walker.nextNode();node;node=walker.nextNode()){
  if(node.nodeType===3)text+=node.data;
  else if(node.matches?.(WORD_HELP_BLANK))text+=String(node.value||'').trim()||'___';
 }
 return text;
}

function wordHelpSelection(selection=window.getSelection()){
 if(['input','textarea'].includes(document.activeElement?.tagName?.toLowerCase()))return wordHelpInputSelection();
 if(!selection||selection.isCollapsed||selection.rangeCount!==1)return null;
 const range=selection.getRangeAt(0).cloneRange(),element=range.startContainer.nodeType===1?range.startContainer:range.startContainer.parentElement;
 if(!element||!element.isConnected||element.isContentEditable)return null;
 const end=range.endContainer.nodeType===1?range.endContainer:range.endContainer.parentElement;
 if(!end||end.isContentEditable)return null;
 const nested=wordHelpNested(element,end);
 if(!nested&&(element.closest('input,textarea,select,[data-no-word-help],.word-help,.word-help-action')||end.closest('input,textarea,select,[data-no-word-help],.word-help,.word-help-action')))return null;
 const scope=element.closest('dialog[open]')||document.body;if(!scope.contains(end))return null;
 // A sentence marked across its blanks is explained (or translated) with the words written in them.
 const fields=typeof range.cloneContents==='function'?wordHelpFields(range):[];
 const word=(fields.length?wordHelpFieldText(range.cloneContents()):range.toString()).trim();
 if(!word||word.length>2500||!/[\p{L}]|\d\s*[=+×÷√∑-]/u.test(word))return null;
 const common=range.commonAncestorContainer||range.startContainer,commonElement=common.nodeType===1?common:common.parentElement;
 const paragraph=commonElement.closest('p,li,dd,dt,td,th,blockquote,h1,h2,h3,h4,h5,h6,.readtext,.training-message-copy,.module-chat-message,.document-text-layer')||commonElement;
 const withFields=!!paragraph.querySelector?.(WORD_HELP_BLANK);
 const full=withFields?wordHelpFieldText(paragraph):paragraph.textContent||'';
 let offset=full.indexOf(word);
 try{const before=range.cloneRange();before.selectNodeContents(paragraph);before.setEnd(range.startContainer,range.startOffset);offset=(withFields?wordHelpFieldText(before.cloneContents()):before.toString()).length}catch{}
 const context=full.slice(Math.max(0,offset-650),Math.max(0,offset)+word.length+1000).trim().slice(0,4000);
 return {word,context,range,element,...(nested?{nested:true,subject:nested.dataset.subject||''}:{})};
}

function wordHelpSubject(element){
 const help=element.closest('.word-help');if(help?.dataset.subject)return help.dataset.subject;
 const reading=element.closest('[data-reading-subject]');if(reading?.dataset.readingSubject)return reading.dataset.readingSubject;
 if(typeof openModuleView!=='undefined'&&openModuleView&&element.closest('#detail,#presentationViewer,.module-chat-panel')){
  const code=subject(openModuleView.module);return subjectName(code);
 }
 if(typeof page!=='undefined'&&page==='training'&&typeof trainingState!=='undefined')return trainingState.active?.subject||trainingState.preferences.subject||'';
 return '';
}

// The fields inside the selection are marked with it, and the text around them takes the same colour, so a sentence
// marked across its blanks is one marking without gaps (word-help.css). It follows the selection, which stays while
// the marking is explained or translated; when the selection goes, the fields are no longer marked either.
function wordHelpMarkFields(){
 const state=wordHelpState,typing=['input','textarea'].includes(document.activeElement?.tagName?.toLowerCase());
 const selection=typeof window.getSelection==='function'?window.getSelection():null;
 const range=!typing&&selection&&!selection.isCollapsed&&selection.rangeCount===1?selection.getRangeAt(0):null;
 const fields=range?wordHelpFields(range):[],common=range?.commonAncestorContainer,box=fields.length?(common?.nodeType===1?common:common?.parentElement):null;
 for(const field of state.markedFields||[])if(!fields.includes(field))field.classList.remove('word-help-field');
 for(const field of fields)field.classList.add('word-help-field');
 if(state.markedBox&&state.markedBox!==box)state.markedBox.classList.remove('word-help-fields');
 box?.classList.add('word-help-fields');
 state.markedFields=fields;state.markedBox=box;
}

// Translation beside the explanation: in Spanish and English anywhere in the app, and in Træning in any subject that is
// a language. The translator takes at most 600 characters.
function wordHelpTranslatable(selected){
 if(!selected?.element||selected.word.replace(/\s+/g,' ').length>600)return false;
 const subject=selected.subject||wordHelpSubject(selected.element);if(wordHelpLanguage(subject))return true;
 if(typeof page==='undefined'||page!=='training'||typeof trainingLanguage!=='function'||!selected.element.closest?.('.training-shell'))return false;
 return !!trainingLanguage(subject);
}
// Where a double click offers the choice instead of explaining at once: Spanish and English.
function wordHelpChoice(selected){return !!selected&&!!wordHelpLanguage(selected.subject||wordHelpSubject(selected.element))&&wordHelpTranslatable(selected)}

function wordHelpActionButton(label,icon,aria,title,open){
 const button=document.createElement('button');button.type='button';button.className='word-help-action';button.dataset.noWordHelp='';
 button.innerHTML=icon+'<span>'+label+'</span>';button.setAttribute('aria-label',aria);button.title=title;
 button.onpointerdown=button.onmousedown=event=>event.preventDefault();button.onclick=open;
 return button;
}

function wordHelpShowAction(button,selected){
 (selected.element.closest('dialog[open]')||document.body).appendChild(button);
 if(typeof button.showPopover==='function'){button.setAttribute('popover','manual');try{button.showPopover()}catch{button.removeAttribute('popover')}}
}

function wordHelpClearAction(){
 wordHelpState.action?.remove();wordHelpState.action=null;wordHelpState.actionSelection=null;
 wordHelpState.translateAction?.remove();wordHelpState.translateAction=null;
 if(!wordHelpState.popup){wordHelpState.observer?.disconnect();wordHelpState.observer=null}
}

function wordHelpOffer(selected=wordHelpSelection()){
 const state=wordHelpState;if(state.selecting)return;
 if(!selected){wordHelpClearAction();return}
 // A marking inside the open answer is offered beside it; the answer stays until one of the buttons is pressed.
 if(state.popup&&!selected.nested){
  if(state.request?.word===selected.word)return;
  wordHelpClose();
 }
 if(selected.nested&&state.actionSelection?.nested&&state.actionSelection.word===selected.word&&state.action)return;
 wordHelpClearAction();
 const button=wordHelpActionButton('Forklar',ico('spark'),'Forklar markering','Forklar den markerede tekst · ⌥ Enter',()=>wordHelpOpen(selected));
 wordHelpShowAction(button,selected);state.action=button;state.actionSelection=selected;
 if(wordHelpTranslatable(selected)){
  const icon=typeof trainingHubIcon==='function'?trainingHubIcon('translate'):ico('spark');
  const translate=wordHelpActionButton('Oversæt',icon,'Oversæt markering','Oversæt den markerede tekst',()=>wordHelpOpen(selected,'translate'));
  translate.className+=' is-translate';wordHelpShowAction(translate,selected);state.translateAction=translate;
 }
 if(selected.nested){wordHelpPosition();return}
 state.observer?.disconnect();
 if(typeof MutationObserver!=='undefined'){
  // The popup's own text being written out changes nothing outside it.
  state.observer=new MutationObserver(records=>{if(records.every(record=>state.popup?.contains(record.target)))return;if(!selected.range.startContainer.isConnected)wordHelpClose()});
  state.observer.observe(document.body,{subtree:true,childList:true});
 }
 wordHelpPosition();
}

function wordHelpScheduleOffer(){
 clearTimeout(wordHelpState.selectionTimer);wordHelpState.selectionTimer=setTimeout(wordHelpOffer,100);
}

function wordHelpPlacement(rect,width,height,viewportWidth,viewportHeight,above=false){
 const gap=10,margin=12;
 const left=Math.max(margin,Math.min(rect.left,viewportWidth-width-margin));
 // The small "Forklar" stands above the marked words: reading goes on below them. The explanation opens below.
 let top=above&&rect.top-height-gap>=margin?rect.top-height-gap:rect.bottom+gap;
 if(top+height>viewportHeight-margin&&rect.top-height-gap>=margin)top=rect.top-height-gap;
 return {left,top:Math.max(margin,Math.min(top,viewportHeight-height-margin))};
}

function wordHelpOffscreen(rect){return rect.bottom<0||rect.top>window.innerHeight||rect.right<0||rect.left>window.innerWidth}
// "Oversæt" stands right of "Forklar": the two are placed as one.
function wordHelpPlace(element,rect,above,beside=null){
 const size=element.getBoundingClientRect(),box=beside?beside.getBoundingClientRect():null,gap=6;
 const position=wordHelpPlacement(rect,size.width+(box?gap+box.width:0),size.height,window.innerWidth,window.innerHeight,above);
 element.style.left=position.left+'px';element.style.top=position.top+'px';
 if(beside){beside.style.left=(position.left+size.width+gap)+'px';beside.style.top=position.top+'px'}
}

function wordHelpPosition(){
 const state=wordHelpState;
 // The buttons for words marked inside an open answer stand by those words; the answer keeps its own place.
 if(state.popup&&state.action&&state.actionSelection?.nested){
  const marked=state.actionSelection.range,rect=marked.startContainer.isConnected?marked.getBoundingClientRect():null;
  if(!rect||wordHelpOffscreen(rect))wordHelpClearAction();else wordHelpPlace(state.action,rect,true,state.translateAction);
 }
 const popup=state.popup||state.action,range=state.range||state.actionSelection?.range;if(!popup||!range)return;
 let rect;
 if(!range.startContainer.isConnected){
  // A periodic Lectio refresh can remount the source while its explanation is
  // streaming. Keep that read-only snapshot in the same open module, but close
  // it when the user actually leaves the module or its dialog.
  if(!state.popup?.isConnected||!state.sourceModule||typeof openModuleView==='undefined'||openModuleView?.module?.url!==state.sourceModule||!state.sourceDialog?.isConnected||!state.sourceDialog.open){wordHelpClose();return}
  rect=state.anchorRect;
 }else rect=range.getBoundingClientRect();
 if(!rect){wordHelpClose();return}state.anchorRect=rect;
 if(wordHelpOffscreen(rect)){wordHelpClose();return}
 wordHelpPlace(popup,rect,!state.popup,!state.popup?state.translateAction:null);
}

function wordHelpClose(){
 const state=wordHelpState;state.epoch++;clearTimeout(state.timer);state.timer=null;
 clearTimeout(state.selectionTimer);state.selectionTimer=null;wordHelpClearAction();
 state.flow?.dispose();state.flow=null;
 state.observer?.disconnect();state.observer=null;
 if(state.job&&state.busy)api(wordHelpEndpoint(),{action:'cancel',client_id:state.client,id:state.job},10000).catch(()=>{});
 state.popup?.remove();state.popup=null;state.range=null;state.job=null;state.busy=false;state.request=null;state.mode='explain';state.history=[];state.opened=null;state.place=null;
 state.sourceModule='';state.sourceDialog=null;state.anchorRect=null;
 if(typeof CSS!=='undefined'&&CSS.highlights)CSS.highlights.delete('lectio-word');
 wordHelpMarkFields();
}

// A translation is made by Træning's translator (in the meaning the words have in the conversation); an explanation here.
function wordHelpEndpoint(){return wordHelpState.mode==='translate'?'training-translate':'word-explanation'}
function wordHelpValue(value){
 if(wordHelpState.mode!=='translate'||!value)return value;
 const note=String(value.context_note||'').trim(),examples=(Array.isArray(value.examples)?value.examples:[]).filter(item=>item?.foreign&&item?.danish).map(item=>item.foreign+' = '+item.danish);
 return {...value,answer:value.translation||'',example:[note,...examples].filter(Boolean).join('\n')};
}

function wordHelpPaint(value){
 const state=wordHelpState,popup=state.popup;if(!popup)return;
 const answer=popup.querySelector('[data-word-answer]'),example=popup.querySelector('[data-word-example]'),retry=popup.querySelector('[data-word-retry]');
 state.busy=['queued','running'].includes(value.status);popup.setAttribute('aria-busy',String(state.busy));
 popup.dataset.state=value.status;
 state.pendingValue=value;
 const finish=()=>{example.textContent=value.status==='done'?value.example||'':'';example.hidden=!example.textContent;wordHelpPosition()};
 if(value.status==='error'||!value.answer||typeof SmoothText==='undefined'){
  state.flow?.dispose();state.flow=null;
  const translating=state.mode==='translate';
  answer.textContent=value.status==='error'?(value.error||(translating?'Kunne ikke oversætte teksten. Prøv igen.':'Kunne ikke forklare teksten. Prøv igen.')):(value.answer||(translating?'Oversætter markeringen …':'Forklarer markeringen …'));finish();
 }else{
  if(!state.flow){
   answer.textContent='';
   const flow=new SmoothText(text=>{
    if(state.popup!==popup)return;smoothPlainText(answer,text);wordHelpPosition();
   },{active:()=>state.popup===popup&&popup.isConnected,gone:()=>!popup.isConnected,abandoned:()=>{if(state.flow===flow)state.flow=null},interval:16,complete:()=>{
    if(state.flow!==flow||state.popup!==popup)return;
    const current=state.pendingValue;example.textContent=current.example||'';example.hidden=!example.textContent;
    flow.dispose();state.flow=null;popup.setAttribute('aria-busy','false');wordHelpPosition();
   }});state.flow=flow;
  }
  popup.setAttribute('aria-busy','true');state.flow.set(value.answer,{final:value.status==='done',immediate:value.cached===true});
 }
 retry.hidden=value.status!=='error';wordHelpPosition();
}

async function wordHelpPoll(epoch){
 const state=wordHelpState;if(epoch!==state.epoch||!state.popup||!state.job)return;
 try{
  const value=wordHelpValue(await api(wordHelpEndpoint(),{action:'status',client_id:state.client,id:state.job},15000));
  if(epoch!==state.epoch||!state.popup)return;
  wordHelpPaint(value);
  if(state.busy)state.timer=setTimeout(()=>wordHelpPoll(epoch),300);
 }catch(e){if(epoch===state.epoch)wordHelpPaint({status:'error',error:e.message})}
}

async function wordHelpRequest(epoch){
 const state=wordHelpState;if(epoch!==state.epoch||!state.request)return;
 state.busy=true;wordHelpPaint({status:'running'});
 try{
  const endpoint=wordHelpEndpoint(),request=state.mode==='translate'?{text:state.request.word,subject:state.request.subject,session_id:state.request.session_id}:state.request;
  const value=wordHelpValue(await api(endpoint,{action:'start',client_id:state.client,...request},15000));
  if(epoch!==state.epoch||!state.popup){if(['queued','running'].includes(value.status))api(endpoint,{action:'cancel',client_id:state.client,id:value.id},10000).catch(()=>{});return}
  state.job=value.id;wordHelpPaint(value);if(state.busy)state.timer=setTimeout(()=>wordHelpPoll(epoch),200);
 }catch(e){if(epoch===state.epoch)wordHelpPaint({status:'error',error:e.message})}
}

// mode: "explain" (Kort forklaring) or "translate" (Oversættelse). A word marked inside an open answer (Spanish and
// English) opens its own answer in the same place, and the arrow in its head goes back to the answer it came from.
// history, value and place reopen such an answer: the way back, the answer already made, and the words it stands by.
function wordHelpOpen(selected=wordHelpSelection(),mode='explain',{history=null,value=null,place=null}={}){
 const state=wordHelpState;if(!selected)return;
 if(!history&&selected.nested&&state.popup&&state.opened&&state.place){history=[...state.history,{selected:state.opened,mode:state.mode,value:state.pendingValue}];place=state.place}
 place=place||{range:selected.range,element:selected.element,input:!!selected.input};
 if(!place.element?.isConnected)return;
 wordHelpClose();
 const epoch=state.epoch,element=place.element,translate=mode==='translate',subject=selected.subject||wordHelpSubject(selected.element?.isConnected?selected.element:element);
 const language=wordHelpLanguage(subject),training=typeof trainingState!=='undefined'&&!!element.closest?.('.training-shell');
 state.mode=translate?'translate':'explain';state.history=history||[];state.opened=selected;state.place=place;
 state.sourceModule=typeof openModuleView!=='undefined'?openModuleView?.module?.url||'':'';
 state.sourceDialog=element.closest('dialog[open]');
 // The translator knows the conversation only in Træning; elsewhere the subject says the language.
 state.range=place.range;state.request=translate?{word:selected.word,subject:language||subject,session_id:training?trainingState.active?.id||'':''}:{word:selected.word,context:selected.context,subject,
  title:(element.closest('dialog[open]')?.querySelector('h2,h3')?.textContent||document.querySelector('#heading')?.textContent||'').trim().slice(0,180)};
 const back=state.history.at(-1)?.selected?.word||'';
 const popup=document.createElement('section');popup.className='word-help'+(translate?' is-translate':'');popup.setAttribute('role','dialog');popup.setAttribute('aria-label',translate?'Oversættelse af markeret tekst':'Forklaring af markeret tekst');popup.dataset.noWordHelp='';
 popup.dataset.subject=subject;if(language)popup.dataset.nested='1';
 popup.innerHTML='<header class="word-help-header">'+(back?'<button type="button" class="word-help-back" data-word-back>'+ico('left')+'</button>':'')+'<div class="word-help-heading"><span class="word-help-label">'+(translate?'Oversættelse':'Kort forklaring')+'</span><h3 data-word-title></h3></div><button type="button" class="word-help-close" aria-label="'+(translate?'Luk oversættelse':'Luk forklaring')+'">'+ico('close')+'</button></header><div class="word-help-body"><p data-word-answer role="status" aria-live="polite"></p><p data-word-example hidden></p><button type="button" class="word-help-retry" data-word-retry hidden>Prøv igen</button></div>';
 popup.querySelector('[data-word-title]').textContent=selected.word;popup.querySelector('[data-word-title]').title=selected.word;
 if(back){const button=popup.querySelector('[data-word-back]');button.setAttribute('aria-label','Tilbage til '+back);button.title='Tilbage til «'+back+'»';button.onclick=wordHelpBack}
 popup.querySelector('.word-help-close').onclick=wordHelpClose;
 popup.querySelector('[data-word-retry]').onclick=()=>{clearTimeout(state.timer);wordHelpRequest(epoch)};
 (element.closest('dialog[open]')||document.body).appendChild(popup);state.popup=popup;
 if(typeof popup.showPopover==='function'){
  popup.setAttribute('popover','manual');try{popup.showPopover()}catch{popup.removeAttribute('popover')}
 }
 if(!place.input&&typeof Highlight!=='undefined'&&typeof CSS!=='undefined'&&CSS.highlights)CSS.highlights.set('lectio-word',new Highlight(place.range));
 wordHelpMarkFields();
 if(typeof MutationObserver!=='undefined'){
  state.observer=new MutationObserver(()=>{if(!place.range.startContainer.isConnected)wordHelpPosition()});
  state.observer.observe(document.body,{subtree:true,childList:true});
 }
 wordHelpPosition();
 // Back to an answer already made: it stands at once, without asking again.
 if(value?.status==='done')wordHelpPaint({...value,cached:true});else wordHelpRequest(epoch);
}

// The answer the open one was reached from (a word of it marked again).
function wordHelpBack(){
 const state=wordHelpState,history=[...state.history],last=history.pop();if(!last)return;
 wordHelpOpen(last.selected,last.mode,{history,value:last.value,place:state.place});
}

// A double click in a document marks a word to copy. "Forklar" still appears beside the marking. Elsewhere it explains
// the word at once; in Spanish and English it offers "Forklar" and "Oversæt" to choose between, also on a word of an
// open answer.
document.addEventListener('dblclick',event=>{
 if(event.target.closest?.('input,textarea,.word-help-action,.document-text-layer'))return;
 const selected=wordHelpSelection();
 if(wordHelpChoice(selected)){clearTimeout(wordHelpState.selectionTimer);wordHelpOffer(selected);return}
 if(!event.target.closest?.('.word-help'))wordHelpOpen(selected||undefined);
});
document.addEventListener('pointerdown',event=>{
 if(wordHelpState.action?.contains(event.target)||wordHelpState.translateAction?.contains(event.target)||wordHelpState.popup?.contains(event.target))return;
 wordHelpState.selecting=true;wordHelpClose();
},true);
document.addEventListener('pointerup',()=>{wordHelpState.selecting=false;wordHelpScheduleOffer()},true);
// The fields in a marking follow it at once, also while the mouse is still marking.
document.addEventListener('selectionchange',()=>{wordHelpMarkFields();wordHelpScheduleOffer()});
document.addEventListener('keyup',event=>{if(event.key!=='Escape')wordHelpScheduleOffer()});
document.addEventListener('keydown',event=>{
 if(event.key==='Escape'&&(wordHelpState.popup||wordHelpState.action)){event.preventDefault();event.stopImmediatePropagation();wordHelpClose()}
 else if(event.key==='Enter'&&event.altKey){const selected=wordHelpSelection();if(selected){event.preventDefault();wordHelpOpen(selected)}}
},true);
document.addEventListener('cancel',event=>{if(wordHelpState.popup||wordHelpState.action){event.preventDefault();event.stopImmediatePropagation();wordHelpClose()}},true);
let wordHelpScrollFrame=0;
document.addEventListener('scroll',event=>{
 if(wordHelpScrollFrame||(!wordHelpState.popup&&!wordHelpState.action)||wordHelpState.popup?.contains(event.target))return;
 wordHelpScrollFrame=requestAnimationFrame(()=>{wordHelpScrollFrame=0;wordHelpPosition()});
},{capture:true,passive:true});
window.addEventListener('resize',wordHelpPosition);
window.addEventListener('pagehide',wordHelpClose);
