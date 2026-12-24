// Billedbeskrivelser: its own page in the side menu, under Træning, Eksamen and Opgaveretter. The sheets on how a
// picture description starts (La amarilla), the placements and the adjectives, laid out as the sheets are, with the
// underlined words kept; drills against the sheets' own answers (checked here, no AI); and the photos to describe, with
// the sheets beside the writing. "Få feedback" goes through the AI's feedback on the description right here, one thing
// at a time (pdFeedback; 8.12.2026: before, it opened a chat in Træning); the button beside each field does the same
// for what is written there alone, shown under that field (10.12.2026).
// The material is copied into the app's data folder by lectio_core.training.picture_library; nothing comes from Lectio.
// "Lav en ny opgave" has the AI find a free photo on Wikimedia Commons and write a task for it (pdMakeStart).
paths.image='<rect x="3.5" y="5" width="17" height="14" rx="2.5"/><circle cx="9" cy="10" r="1.7"/><path d="m4.5 17.5 5-5 3.5 3.5 2.5-2.5 4 4"/>';
const pdState={freeAt:{},data:null,promise:null,error:'',tab:'guide',sheet:'start',hideEs:false,adjFilter:'',helper:'places',helperFilter:'',adding:null,wording:null,phrase:{es:'',da:''},drill:null,picture:'',focus:null,showDanish:false,review:null};
// Words on the adjective sheet that are counted, not described with: "mucha gente" is not an adjective in use.
const PD_NOT_ADJECTIVES=new Set(['todo','todos','toda','todas','mucho','muchos','mucha','muchas','poco','pocos','poca','pocas','varios','varias','ambos','ambas','mismo','misma','mismos','mismas','primero','primera','ultimo','ultima','igual','unico','unica','llamado','llamada','propio','propia','simple']);
const PD_TABS=[['guide','Den gode billedbeskrivelse'],['sheets','Skemaer'],['practice','Øv'],['pictures','Billeder']];
// A drawing asks for the memory 40 to 75 times, and reading it was most of the time a press took: within one drawing it is
// read once, and what is remembered under way is read anew. Outside a drawing nothing is kept (the page may be open twice).
const pdMemoryDrawn={depth:0,value:null};
function pdMemory(){
 if(pdMemoryDrawn.value)return pdMemoryDrawn.value;
 const value=pageMemory.load('billedbeskrivelser')||{};if(pdMemoryDrawn.depth)pdMemoryDrawn.value=value;
 return value;
}
function pdRemember(patch){pdMemoryDrawn.value=null;pageMemory.save('billedbeskrivelser',pdMemoryFit({...pdMemory(),...patch}));pdMemoryDrawn.value=null}
function pdDrawing(draw){pdMemoryDrawn.depth++;try{return draw()}finally{if(!--pdMemoryDrawn.depth)pdMemoryDrawn.value=null}}
// pageMemory (app.js) throws away a page's whole memory over 600,000 letters, and with it everything the student has written.
// What the AI can make again goes before that: the thorough explanations and practice sentences of all but the ten newest
// feedbacks, then the oldest feedbacks, then the translations. The student's own texts, words, groups and mistakes are never taken.
const PD_MEMORY_MOST=500000;
function pdMemoryFit(memory){
 let over=JSON.stringify(memory).length-PD_MEMORY_MOST;if(over<=0)return memory;
 const size=value=>JSON.stringify(value).length,reviews={...(memory.reviews||{})},ids=Object.keys(reviews);
 for(const id of ids.slice(0,-10)){if(over<=0)break;const {deep,similar,...rest}=reviews[id]||{};over-=size(reviews[id])-size(rest);reviews[id]=rest}
 for(const id of ids){if(over<=0)break;over-=size(reviews[id])+id.length+4;delete reviews[id]}
 return {...memory,reviews,...(over>0?{danish:{}}:{})};
}
// The sheets' marks: <u> for the underlined words, <b> and <i> as on the sheet. Everything else is text.
function pdRich(text){return esc(text).replace(/&lt;(\/?)(u|b|i)&gt;/g,'<$1$2>')}
function pdPlain(text){return String(text??'').replace(/<\/?(?:u|b|i)>/g,'')}
function pdFold(text){return String(text??'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase()}
// An answer as it is compared: case, spacing, the dots after it and the marks around it do not count.
function pdNorm(text){return String(text??'').normalize('NFC').toLowerCase().replace(/[.…]+$/g,'').replace(/\s+/g,' ').trim().replace(/^[¡¿"'«(]+|[!?"'»):;,]+$/g,'').trim()}
function pdCheck(given,answers){
 const value=pdNorm(given);if(!value)return {ok:false,empty:true};
 const right=answers.map(pdNorm);
 if(right.includes(value))return {ok:true};
 const folded=right.findIndex(answer=>pdFold(answer)===pdFold(value));
 if(folded>=0)return {ok:true,accent:answers[folded]};
 return {ok:false};
}
// "Bueno – (sano)", "Guapo, lindo, majo", "Capaz (incapaz)": each word or phrase is an answer; a word in brackets too.
function pdAlternatives(text){
 const result=new Set();
 for(const part of String(text||'').split(/\s*(?:,|\/|\s[-–]\s|\s[-–]$)\s*/)){
  const bare=part.replace(/\([^)]*\)/g,' ').replace(/[-–]+$/,'').replace(/\s+/g,' ').trim();if(bare)result.add(bare);
  for(const match of part.matchAll(/\(([^)\s]+)\)/g))result.add(match[1]);
 }
 return [...result];
}
function pdApi(body){return api('picture-descriptions',body,60000)}
function pdLoad(force=false){
 if(pdState.promise)return pdState.promise;
 if(pdState.data&&!force)return Promise.resolve(pdState.data);
 pdState.error='';
 pdState.promise=pdApi({action:'list'}).then(data=>{pdState.data=data}).catch(error=>{pdState.error=error.message||'Billedbeskrivelserne kunne ikke hentes.'}).finally(()=>{pdState.promise=null;if(page==='billedbeskrivelser')pdPaint();else if(pdInExam()){if(pdState.data?.installed)pdPaint();else trainingPaintTask()}});
 return pdState.promise;
}
function pdImage(name){return `/api/picture-file/${encodeURIComponent(token)}/${encodeURIComponent(name)}`}
function pdSheet(id){return (pdState.data?.sheets||[]).find(sheet=>sheet.id===id)}
function pdPicture(id){
 const guest=pdGuest(id)?.item;if(guest)return guest;
 if(pdExam(id))return typeof trainingPictureFind==='function'?trainingPictureFind(id):undefined;
 const [base,focus='']=String(id||'').split('@'),item=(pdState.data?.pictures||[]).find(entry=>entry.id===base);
 const found=item&&focus?pdFocused(item,focus):item;
 // One of the exam's tasks, or one with demands on it (picture-tasks.js).
 return found&&typeof pdTaskItem==='function'?pdTaskItem(found):found;
}
// What is practised on a photo (21.12.2026, asked for: other things than the description, so it is not the same each time):
// what the people talk about, the photo told in another tense, or other words. The focuses and their words come from the
// server (picture_focus.py, data.foci), which also tells the AI what each asks for. A photo in another focus than its own is
// an item of its own, its id "photo@focus": so its 5 sentences, words, feedback and mistakes are kept apart by themselves.
function pdBase(id){return String(id||'').split('@')[0]}
function pdFoci(){return Array.isArray(pdState.data?.foci)?pdState.data.foci:[]}
function pdFocus(id){return pdFoci().flatMap(focus=>focus.tenses||[focus]).find(focus=>focus.id===id)||null}
function pdFocusOf(item){return item?.focus||'billede'}
function pdFocused(item,id){
 const focus=pdFocus(id);if(!focus)return undefined;
 if(id===pdFocusOf(item))return item;
 if(focus.form)return {...item,id:item.id+'@'+id,focus:id,own:item.task||{}};
 const own=item.task||{},tense=id.startsWith('tid.'),home=id==='billede';
 const task=home?{...own,instruction:'Beskriv billedet!',ending:'Find selv på flere sætninger!',starts:[]}
  :{instruction:focus.instruction,ending:focus.ending,words_label:focus.words_label,starts:focus.starts||[],starters:[],verbs:tense?own.verbs||[]:[],glossary:tense?own.glossary||[]:focus.words||[]};
 return {...item,id:item.id+'@'+id,focus:id,task};
}
// Words to begin with: a focused photo's own come with it, an AI task made for a focus gets its focus's.
function pdStarts(item){return item.task?.starts||pdFocus(item.focus)?.starts||[]}
function pdFocusRowHtml(current,attribute){
 const foci=pdFoci();if(!foci.length)return '';
 const pill=(focus,on,small='')=>`<button type="button" class="pd-pill${small}" ${attribute}="${esc(focus.tenses?focus.tenses[0].id:focus.id)}" aria-pressed="${on}">${esc(focus.name)}</button>`;
 const open=foci.find(focus=>focus.tenses?.some(tense=>tense.id===current));
 return `<div class="pd-focus" role="group" aria-label="Emne"><div class="pd-pills">${foci.map(focus=>pill(focus,focus===open||focus.id===current)).join('')}</div>${open?`<div class="pd-pills is-tenses" role="group" aria-label="Tid">${open.tenses.map(tense=>pill(tense,tense.id===current,' is-small')).join('')}</div>`:''}</div>`;
}
// The photo is opened in the focus it was last written in (pdMemory().focusOf).
function pdPictureOpen(id){
 const base=pdBase(id),kept=(pdMemory().focusOf||{})[base],item=kept&&pdPicture(base+'@'+kept);
 pdState.tab='pictures';pdState.picture=item?item.id:base;pdState.focus=null;pdState.wording=null;pdRemember({tab:'pictures',picture:pdState.picture});
 pdPaint();pdScroller($('#pdRoot')).scrollTop=0;pdFreshFirst();
}
function pdFocusGo(id){
 const base=pdBase(pdState.picture),item=pdPicture(base+'@'+id);if(!item||item.id===pdState.picture)return;
 if(pdState.review&&pdState.review.picture===pdState.picture)pdReviewStop();
 pdIdeasStop();pdState.picture=item.id;pdState.focus=null;pdState.wording=null;
 pdRemember({picture:item.id,focusOf:{...(pdMemory().focusOf||{}),[base]:id}});pdPaint();pdFreshFirst();
}
// "Brug andre ord": the AI finds words for the photo that the student has not used on it or in the latest descriptions. They
// become the photo's own words in that focus, so they can be taken away, are ticked when used, and go with the feedback.
function pdFreshOn(item){return (pdFocusOf(item)==='ord'||!!item.wants?.fresh)&&!(item.task?.glossary||[]).length}
function pdUsedWords(){
 const counts=new Map(),common=new Set('para pero como este esta estan estas estos esos esas tiene porque cuando donde desde hasta entre sobre muy mas con los las una unos unas'.split(' '));
 for(const draft of Object.values(pdMemory().drafts||{}))for(const word of pdWords([...(draft?.lines||[]),...pdFreeLines(draft?.more)].join(' ')))if(word.length>3&&!common.has(word))counts.set(word,(counts.get(word)||0)+1);
 return [...counts].sort((one,other)=>other[1]-one[1]).slice(0,30).map(([word])=>word);
}
function pdFreshFirst(){const item=pdPicture(pdState.picture);if(item&&pdFreshOn(item)&&!pdOwnWords(item.id).length&&typeof trainingOnline==='function'&&trainingOnline())pdFreshWords()}
function pdFreshWords(){
 const item=pdPicture(pdState.picture);if(!item)return;
 const base=pdPicture(pdBase(item.id)),before=pdOwnWords(item.id),seen=pdState.fresh?.[item.id]||[],have=[...new Set([...before,...seen,...pdWordIdeasKnown(base),...pdUsedWords()])].slice(0,60);
 pdIdeasAsk('fresh',item.id,{have},options=>{
  const words=options.map(option=>pdReviewText(option.words).slice(0,60)).filter(Boolean),danish={...(pdMemory().wordsDanish||{})},text=pdDraftText(item,pdDraft(item.id)),used=before.filter(word=>pdWordFound(word,pdWords(text)));
  options.forEach(option=>{if(option.danish)danish[pdReviewText(option.words).slice(0,60)]=option.danish});
  pdState.fresh={...(pdState.fresh||{}),[item.id]:[...new Set([...seen,...before,...words])].slice(-40)};
  // A word already used in the text stays; the others make room for the new ones.
  pdOwnWordsSave(item.id,[...new Set([...used,...words])].slice(0,PD_OWN_WORDS));pdRemember({wordsDanish:danish});
  // Only the words are drawn again: the student may be writing meanwhile.
  const slot=$('#pdRoot')?.querySelector('.pd-words');if(slot&&pdState.picture===item.id){slot.outerHTML=pdWordsHtml(item);pdPaintChecks()}
 });
}
// A sentence written for an exercise in Træning (Spansk) goes through this same feedback (19.12.2026, asked for:
// training-desk.js). Its id begins with "tr:" and its guest stands in for the photo: {item, next (the button's words),
// draft(), save(draft), paint(), shown(), about() (what a job on it needs to know)}. Everything else is one code.
function pdGuest(id){return String(id||'').startsWith('tr:')&&typeof trainingDeskGuest==='function'?trainingDeskGuest(id):null}
// One feedback is open at a time on each of the two pages: the other page's is laid aside (parked) and stands as it was
// when the student comes back, also one still being made.
function pdReviewTurn(guests){
 const ours=review=>!!review&&String(review.picture||'').startsWith('tr:')===guests,review=pdState.review||null,other=pdState.parked||null;
 if(review?!ours(review):ours(other)){pdState.review=ours(other)?other:null;pdState.parked=review}
}
function pdReviewHere(review){const guest=pdGuest(review?.picture);return guest?guest.shown():pdHere()}
// A picture question of an exam set (training-pictures.js, 22.12.2026) stands in this same page, put into the task's page in
// Træning: its id begins with "ex:". pdHere: the page is shown, here or there; pdInExam: there.
function pdExam(id){return String(id||'').startsWith('ex:')}
function pdInExam(){return page!=='billedbeskrivelser'&&typeof trainingPictureShown==='function'&&trainingPictureShown()}
function pdHere(){return page==='billedbeskrivelser'||pdInExam()}
// The page scrolls with the window (or the nearest scrolling box), not inside the library.
function pdScroller(node){for(let el=node;el&&el!==document.body;el=el.parentElement){const style=getComputedStyle(el);if(/(auto|scroll)/.test(style.overflowY)&&el.scrollHeight>el.clientHeight)return el}return document.scrollingElement||document.documentElement}
// The page is opened from Træning: a card under "Træn" for Spansk, after the subject's own ways to train (training.js).
function pdTrainingTileHtml(subject){
 if(!/spansk/i.test(String(subject||'')))return '';
 return `<button type="button" class="tr-skill" style="--th-hue:225" data-pd-training><span class="tr-skill-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${paths.image}</svg></span><span class="tr-skill-text"><strong>Billedbeskrivelser</strong><small>Skemaer og fotos</small></span></button>`;
}
function pdOpenPdf(id,title){showDocumentPreview('','',title,{preview:['picture-descriptions',{action:'preview',id}],open:['picture-descriptions',{action:'open',id}],format:'PDF'})}

function pictureDescriptionsPage(){
 if(typeof trainingPictureLeave==='function')trainingPictureLeave();
 const memory=pdMemory();
 // Arriving on the page, not drawn again while it is shown (render() does that on a refresh, mid-lookup): Ordbogen
 // starts empty, nothing looked up or written before is kept (11.12.2026).
 if(!$('#pdRoot')){pdDictForget();pdAskReset()}
 if(!pdState.data&&!pdState.promise)pdRecall(memory);
 if(pdWindow.out){pdWindowPlaceholder();return}
 // Shown already (back in the app from another one): the same page, where it was scrolled to and with the caret in its field.
 if($('#pdBar')&&$('#pdWork')?._bound){pdPaintOver();pdLoad();return}
 $('#content').innerHTML=`<div class="pd-page" id="pdPage"><header class="pd-bar" id="pdBar"></header><div class="pd-work" id="pdWork"><div class="pd-library" id="pdRoot"></div>${pdPanesShell()}</div></div>`;
 // The tools beside the task (pdPanes) are pressed and written in as the page itself is.
 const root=$('#pdWork');$('#pdBar').onclick=pdClick;root.onpointerdown=pdPull;pdBind(root);root._bound=true;
 pdPaint();pdLoad();
}
function pdBind(root){
 root.onclick=pdClick;root.oninput=pdInput;root.onkeydown=pdKey;root.addEventListener('focusin',event=>{if(event.target.matches?.('textarea[data-pd-line]'))pdState.focus=event.target.dataset.pdLine});
 root.addEventListener('mouseup',pdAskMark);root.addEventListener('keyup',pdAskMark);root.addEventListener('select',pdAskMark);
}
function pdPaint(){pdDrawing(()=>{const guest=pdGuest(pdState.review?.picture);if(guest?.shown()){guest.paint();return}pdPaintPage();pdPanesPaint()})}
// Drawn again because something came, not because the student pressed anything: the field being written in keeps the caret.
function pdPaintOver(){
 const held=typeof document!=='undefined'?document.activeElement:null,find=!held?.closest?.('#pdWork')?'':held.id&&/^(?:INPUT|TEXTAREA)$/.test(held.tagName)?'#'+held.id:held.dataset?.pdFilter?`[data-pd-filter="${held.dataset.pdFilter}"]`:'',from=find?held.selectionStart:0,to=find?held.selectionEnd:0;
 pdPaint();
 const field=find&&held.isConnected===false?$('#pdWork')?.querySelector(find):null;if(!field)return;
 field.focus({preventScroll:true});field.setSelectionRange?.(from,to);
}
function pdPaintPage(){
 const root=$('#pdRoot');if(!root)return;
 if(typeof pdReviewTurn==='function')pdReviewTurn(false);
 const data=pdState.data,bar=$('#pdBar');if(bar)bar.innerHTML=pdBarHtml();
 if(!data){root.innerHTML=pdState.error?`<div class="pd-empty"><h3>Billedbeskrivelserne kunne ikke hentes</h3><p>${esc(pdState.error)}</p><button type="button" class="pd-button" data-pd-reload>Prøv igen</button></div>`:'<div class="pd-empty"><p>Henter billedbeskrivelserne …</p></div>';return}
 // Not installed: a way back to Træning, and words a student can use, not the command that installs it (13.12.2026).
 if(!data.installed){root.innerHTML=`<div class="pd-width"><div class="pd-empty"><h3>Materialet er ikke lagt ind endnu</h3><p>Skemaerne og fotoene er ophavsretligt materiale, så de følger ikke med appen. Spørg den, der har sat appen op, om at lægge materialet ind.</p><button type="button" class="pd-button" data-pd-reload>Hent igen</button></div></div>`;return}
 const body={guide:pdGuideHtml,sheets:pdSheetsHtml,practice:pdPracticeHtml,pictures:pdPicturesHtml}[pdState.tab]();
 const scroller=pdScroller(root),scroll=scroller.scrollTop;root.innerHTML=`<div class="pd-width${pdState.tab==='pictures'&&pdPicture(pdState.picture)?' is-wide':''}">${body}</div>`;
 // The fields take their height before the page goes back to where it stood: while they were still low, the page was
 // shorter, and it landed far too low when they grew (16.12.2026: every Enter in a correction sprang to the bottom).
 if(pdState.tab==='pictures'){pdPaintChecks();pdFitAll(root)}
 scroller.scrollTop=scroll;
 // WebKit selects a field's text when it is focused from code; the caret goes to the end instead, so nothing is marked.
 if(pdState.tab==='practice'){const input=root.querySelector('#pdAnswer');if(input){input.focus({preventScroll:true});input.setSelectionRange?.(input.value.length,input.value.length)}}
}
// What was open last: the tab, the sheet and the photo.
function pdRecall(memory=pdMemory()){pdState.tab=PD_TABS.some(([id])=>id===memory.tab)?memory.tab:'guide';pdState.sheet=memory.sheet||'start';pdState.picture=memory.picture||''}

// The head of the page (16.12.2026, asked for: it stood as two links over each other with the tabs between them): one way
// back on the left (from a photo to all the photos, else to Træning), the tabs in the middle, and on the right the page's
// own window. It stays while what is under it scrolls.
function pdWindowBridge(){try{return globalThis.webkit?.messageHandlers?.lectioOwnWindow||null}catch{return null}}
function pdOwnWindow(){return typeof PAGE_WINDOW!=='undefined'&&PAGE_WINDOW==='billedbeskrivelser'}
function pdBarHtml(){
 const ready=!!pdState.data?.installed,inside=ready&&pdState.tab==='pictures'&&!!pdPicture(pdState.picture),to=inside?'Alle billeder':'Træning';
 const back=`<button type="button" class="pd-bar-back" ${inside?'data-pd-close-picture':'data-pd-training-back'} aria-label="Tilbage til ${to}" title="Tilbage til ${to}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m14.5 5.5-6.5 6.5 6.5 6.5"/></svg><span>${to}</span></button>`;
 const tabs=ready?`<nav class="pd-tabs" aria-label="Billedbeskrivelser">${PD_TABS.map(([id,label])=>`<button type="button" class="pd-tab" data-pd-tab="${id}" aria-pressed="${pdState.tab===id}">${label}</button>`).join('')}</nav>`:'';
 const out=pdWindowBridge()&&!pdOwnWindow()?`<button type="button" class="pd-bar-button" data-pd-window title="Åbn i eget vindue" aria-label="Åbn i eget vindue"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="7" width="13" height="12" rx="2.5"/><path d="M8 7V6a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-3"/></svg></button>`:'';
 return `<div class="pd-bar-side">${back}</div>${tabs}<div class="pd-bar-side is-right">${inside?pdToolsButton():''}${out}</div>`;
}

// The tools beside the task (16.12.2026, asked for: "the toolbox from Grammatik", and that a scheme can be taken out and put
// where the student wants it). Værktøjer in the head is the menu of a grammar conversation: Bøjningsskema (up to three),
// and the page's own boxes, the sheets, Ordbogen and Hjælp. Those three stand in the task as before; taken out (from the
// menu, or pulled by the mark in the box's corner) they are panes beside it, and closed they are back in the task. The
// panes are Træning's own (training-panes.js): taken by the head, let go at any side of another, the lines between them
// dragged. Where there is no room for two beside each other everything stands in the task, the schemes too.
// pdMemory().tools: {out: the boxes taken out, schemes: the open schemes, topics: each scheme's topic}; .panes: the layout.
const PD_TOOLS={phrases:{name:'Placeringer og adjektiver',icon:'list'},dict:{name:'Ordbogen',icon:'dictionary'},ask:{name:'Hjælp',icon:'ask'}},PD_SCHEMES=['scheme','scheme2','scheme3'],PD_SCHEME_FIRST='Regelmæssige verber i nutid';
const PD_PANES={all:['stage',...PD_SCHEMES,...Object.keys(PD_TOOLS)],nodes:{stage:'#pdRoot',...Object.fromEntries([...PD_SCHEMES,...Object.keys(PD_TOOLS)].map(id=>[id,'#pdPane-'+id]))},
 least:{stage:340,scheme:260,scheme2:260,scheme3:260,phrases:260,dict:260,ask:260},low:{stage:240,scheme:150,scheme2:150,scheme3:150,phrases:140,dict:120,ask:140},
 share:{stage:1,scheme:.5,scheme2:.5,scheme3:.5,phrases:.5,dict:.5,ask:.5},good:{stage:400},gap:10,edge:10,room:630,heads:'.pd-pane-head',still:'.pd-pane-tool'};
// From the start one column of tools beside the task; from there the student arranges them.
const PD_PANES_FIRST=[['stage'],[...PD_SCHEMES,...Object.keys(PD_TOOLS)]];
const pdPanesDesk={set:PD_PANES,layout:null,root:()=>$('#pdPage'),work:()=>$('#pdWork'),
 state(){
  if(this.layout)return this.layout;
  const kept=trainingPanesClean(pdMemory().panes,PD_PANES.all),lost=PD_PANES.all.filter(id=>!kept.cols.flat().includes(id));
  return this.layout={...kept,cols:lost.length===PD_PANES.all.length?PD_PANES_FIRST.map(col=>[...col]):[...kept.cols,...lost.map(id=>[id])]};
 },
 keep(){const {cols,w,h}=this.state();pdRemember({panes:{cols,w,h}})},fits:()=>pdPaint()};
function pdPanesFit(){return !pdInExam()&&typeof trainingPanesFit==='function'&&trainingPanesFit(pdPanesDesk)}
function pdTools(){
 const kept=pdMemory().tools,list=(value,all)=>all.filter(id=>Array.isArray(value)&&value.includes(id)),topics=kept?.topics;
 return {out:list(kept?.out,Object.keys(PD_TOOLS)),schemes:list(kept?.schemes,PD_SCHEMES),topics:topics&&typeof topics==='object'&&!Array.isArray(topics)?topics:{}};
}
function pdToolsSet(patch){pdRemember({tools:{...pdTools(),...patch}})}
function pdTaskOpen(){return !!pdState.data?.installed&&pdState.tab==='pictures'&&!!pdPicture(pdState.picture)}
// Whether a box stands beside the task instead of in it.
function pdToolOut(id){return pdTools().out.includes(id)&&pdPanesFit()}
function pdSchemesThere(){return typeof trainingSchemeBook==='function'&&!!trainingSchemeBook('Spansk')}
function pdToolToggle(id,on=!pdTools().out.includes(id)){
 pdToolsSet({out:Object.keys(PD_TOOLS).filter(name=>name===id?on:pdTools().out.includes(name))});pdPaint();
}
function pdSchemeToggle(id,on){
 const open=pdTools().schemes;pdToolsSet({schemes:PD_SCHEMES.filter(name=>name===id?on:open.includes(name))});pdPaint();
}
// The first scheme begins with the tense a picture is described in; the others with the list to choose from.
function pdSchemeTopic(id){
 const book=trainingSchemeBook('Spansk'),picked=pdTools().topics[id];
 return trainingSchemeHas(book,picked)?picked:id===PD_SCHEMES[0]&&trainingSchemeHas(book,PD_SCHEME_FIRST)?PD_SCHEME_FIRST:'';
}
function pdIcon(name){return typeof trainingHubIcon==='function'?trainingHubIcon(name):''}
function pdPanesShell(){return [...PD_SCHEMES,...Object.keys(PD_TOOLS)].map(id=>`<aside class="pd-pane tr-dict-host${id==='dict'?' pd-dict-box':''}" id="pdPane-${id}" data-pd-pane="${id}" aria-label="${PD_TOOLS[id]?.name||'Bøjningsskema'}" hidden></aside>`).join('')}
function pdPaneHtml(id,name,body,more=''){
 return `<header class="pd-pane-head">${typeof trainingPaneGrip==='function'?trainingPaneGrip(name):''}<h3>${esc(name)}</h3>${more}<button type="button" class="pd-pane-tool" data-pd-pane-close="${id}" aria-label="${PD_TOOLS[id]?`Sæt ${esc(name)} tilbage i opgaven`:'Luk skemaet'}" title="${PD_TOOLS[id]?'Sæt tilbage i opgaven':'Luk'}">${pdIcon('close')}</button></header><div class="pd-pane-body">${body}</div>`;
}
function pdSchemePaneHtml(id,beside=true){
 const topic=pdSchemeTopic(id),more=beside&&pdTools().schemes.length<PD_SCHEMES.length?`<button type="button" class="pd-pane-tool" data-pd-scheme-more aria-label="Åbn et skema mere" title="Åbn et skema mere">${pdIcon('plus')}</button>`:'';
 return pdPaneHtml(id,topic||'Bøjningsskema',trainingSchemeBodyHtml('Spansk',topic),more);
}
// Drawn after the page. A pane whose content is as it was is left alone, so what is scrolled to or written in it stays;
// Ordbogen and Hjælp draw their own answers.
function pdPanesPaint(){
 const work=$('#pdWork');if(!work||pdInExam()||typeof trainingPanesPaint!=='function')return;
 const item=pdPicture(pdState.picture),beside=pdTaskOpen()&&pdPanesFit(),{out,schemes}=pdTools();
 for(const id of PD_PANES.all.slice(1)){
  const node=$(PD_PANES.nodes[id]);if(!node)continue;
  const scheme=PD_SCHEMES.includes(id),on=beside&&(scheme?schemes.includes(id)&&pdSchemesThere():out.includes(id));
  if(node.hidden===on)node.hidden=!on;if(!on){if(node._html){node.innerHTML='';node._html=''}continue}
  const key=id==='dict'?'dict':id==='ask'?'ask '+item.id:'',html=scheme?pdSchemePaneHtml(id):pdPaneHtml(id,PD_TOOLS[id].name,id==='dict'?pdDictHtml():id==='ask'?pdAskInnerHtml(item):pdHelperInnerHtml());
  if(node._html===(key||html)){if(id==='dict')pdPaintDict();if(id==='ask')pdAskPaint();continue}
  // The same box drawn again keeps its place; another scheme or group begins at its top.
  const shown=scheme?pdSchemeTopic(id):id==='phrases'?pdState.helper:id,body=node.querySelector('.pd-pane-body'),scroll=node._shown===shown&&body?body.scrollTop:0,list=node.querySelector('.pd-insert-list')?.scrollTop||0;
  node.innerHTML=html;node._html=key||html;const same=node._shown===shown;node._shown=shown;
  if(same){node.querySelector('.pd-pane-body').scrollTop=scroll;const now=node.querySelector('.pd-insert-list');if(now)now.scrollTop=list}
 }
 trainingPanesPaint(pdPanesDesk);
 // Beside a pane the task is narrower: its fields are fitted to the lines as they wrap now.
 const root=$('#pdRoot');if(!root)return;if(!root._fit&&typeof ResizeObserver!=='undefined'){let wide=root.clientWidth;root._fit=new ResizeObserver(()=>{if(root.clientWidth!==wide){wide=root.clientWidth;if(pdState.tab==='pictures')pdFitAll(root)}});root._fit.observe(root)}
 if(pdTaskOpen())pdFitAll(root);
}
// The mark in the corner of a box in the task: pressed, the box is put beside the task; pulled, where it is let go.
function pdPullHtml(id){return pdPanesFit()?`<button type="button" class="pd-pull" data-pd-pull="${id}" aria-label="Træk ${PD_TOOLS[id].name} ud i sin egen rude" title="Træk ud i sin egen rude">${pdIcon('window')}</button>`:''}
function pdPull(event){
 // Taken by the mark or by the name over the box.
 const held=event.target.closest?.('[data-pd-pull],#pdRoot .pd-helper>.pd-subhead'),button=held?.closest('.pd-helper')?.querySelector('[data-pd-pull]'),work=$('#pdWork');if(event.button||!button||!work?._panes)return;
 const id=button.dataset.pdPull,ghost=document.createElement('div');ghost.className='pd-pull-ghost';ghost.textContent=PD_TOOLS[id].name;
 ghost.style.left=event.clientX+12+'px';ghost.style.top=event.clientY-18+'px';
 trainingPanesHold(work,id,ghost,held,event,pdPanesDesk,next=>{pdPanesDesk.state().cols=next;pdPanesDesk.keep();pdToolToggle(id,true)},()=>document.body.append(ghost));
}
function pdToolsButton(){
 return `<div class="pd-tools"><button type="button" class="pd-tools-button" data-pd-tools aria-haspopup="menu" aria-expanded="false" title="Bøjningsskema, placeringer, ordbog og hjælp ved siden af opgaven">${pdIcon('tools')}<span>Værktøjer</span>${pdIcon('chevron')}</button><div class="pd-menu" id="pdMenu" role="menu" hidden></div></div>`;
}
function pdMenuHtml(){
 const {out,schemes}=pdTools(),row=(on,rest,name,mark,title)=>`<button type="button" role="menuitemcheckbox" aria-checked="${!!on}" ${rest} title="${title}">${pdIcon(mark)}<span>${name}</span>${pdIcon('check')}</button>`;
 return (pdSchemesThere()?row(schemes.length,'data-pd-tool="scheme"','Bøjningsskema','table','Vis bøjningsskemaet sammen med opgaven'):'')
  +(pdPanesFit()?Object.entries(PD_TOOLS).map(([id,tool])=>row(out.includes(id),`data-pd-tool="${id}"`,tool.name,tool.icon,out.includes(id)?'Sæt tilbage i opgaven':'Vis i sin egen rude ved siden af opgaven')).join(''):'');
}
function pdMenu(open){
 const menu=$('#pdMenu'),button=menu?.parentElement.querySelector('[data-pd-tools]');if(!menu||menu.hidden===!open)return;
 menu.innerHTML=open?pdMenuHtml():'';menu.hidden=!open;button.setAttribute('aria-expanded',String(open));if(open)menu.querySelector('button')?.focus({preventScroll:true});
}
document.addEventListener('pointerdown',event=>{if(!event.target?.closest?.('.pd-tools'))pdMenu(false)});
document.addEventListener('keydown',event=>{
 const menu=$('#pdMenu');if(!menu||menu.hidden)return;
 if(event.key==='Escape'){event.preventDefault();pdMenu(false);menu.parentElement.querySelector('[data-pd-tools]').focus();return}
 const step={ArrowDown:1,ArrowUp:-1}[event.key],rows=[...menu.querySelectorAll('button')];if(!step||!rows.length)return;
 event.preventDefault();rows[(rows.indexOf(document.activeElement)+step+rows.length)%rows.length].focus();
});
// A press in the menu or on a pane's head; true when it was one.
function pdToolClick(find){
 let node;
 if(find('[data-pd-tools]')){pdMenu($('#pdMenu').hidden);return true}
 if((node=find('[data-pd-tool]'))){
  const id=node.dataset.pdTool;pdMenu(false);
  if(PD_TOOLS[id])pdToolToggle(id);else{pdToolsSet({schemes:pdTools().schemes.length?[]:[PD_SCHEMES[0]]});pdPaint();if(!pdPanesFit()&&pdTools().schemes.length)$('#pdRoot .pd-scheme-box')?.scrollIntoView({block:'nearest'})}
  return true;
 }
 if((node=find('[data-pd-pull]'))){pdToolToggle(node.dataset.pdPull,true);return true}
 if((node=find('[data-pd-pane-close]'))){const id=node.dataset.pdPaneClose;if(PD_TOOLS[id])pdToolToggle(id,false);else pdSchemeToggle(id,false);return true}
 if(find('[data-pd-scheme-more]')){const next=PD_SCHEMES.find(id=>!pdTools().schemes.includes(id));if(next)pdSchemeToggle(next,true);return true}
 if((node=find('[data-tr-scheme-topic]'))){const id=node.closest('[data-pd-pane],[data-pd-scheme]');if(id){pdToolsSet({topics:{...pdTools().topics,[id.dataset.pdPane||id.dataset.pdScheme]:node.dataset.trSchemeTopic}});pdPaint()}return true}
 return false;
}
// Without room beside the task the scheme stands in it, first among the tools.
function pdSchemeBoxHtml(){
 const id=pdTools().schemes[0];return id&&!pdInExam()&&pdSchemesThere()&&typeof document!=='undefined'&&$('#pdWork')&&!pdPanesFit()?`<section class="pd-helper pd-scheme-box tr-dict-host" data-pd-scheme="${id}">${pdSchemePaneHtml(id,false)}</section>`:'';
}

// Its own window (16.12.2026, asked for; native/PageWindow.swift): the same page alone in a window of the Mac's, which can
// be moved and sized as any other. While it is out, the app's own page only says so, so the same text is never written
// in two places. What is written is kept on the Mac as it is written, so both find it. The Mac tells the app's page
// when the window opens and closes (lectioPageWindow), and hands it what is pressed there but belongs to the app
// (lectioPageShow).
const pdWindow={out:false};
function pdWindowOpen(){const bridge=pdWindowBridge();if(!bridge)return;pdReviewStop();bridge.postMessage({action:'open',page:'billedbeskrivelser'})}
function pdWindowPlaceholder(){
 const box=$('#content');
 box.innerHTML='<div class="pd-page"><div class="pd-library"><div class="pd-empty"><h3>Billedbeskrivelser er åben i sit eget vindue</h3><div class="pd-actions"><button type="button" class="pd-button" data-pd-window-show>Vis vinduet</button><button type="button" class="pd-button is-quiet" data-pd-window-back>Hent tilbage</button></div></div></div></div>';
 box.querySelector('[data-pd-window-show]').onclick=()=>pdWindowBridge()?.postMessage({action:'open',page:'billedbeskrivelser'});
 box.querySelector('[data-pd-window-back]').onclick=()=>pdWindowBridge()?.postMessage({action:'close',page:'billedbeskrivelser'});
}
globalThis.lectioPageWindow=(name,open)=>{
 if(name!=='billedbeskrivelser'||pdWindow.out===!!open)return;
 pdWindow.out=!!open;pdPanesDesk.layout=null;pdState.review=null;pdState.freeAt={};pdState.focus=null;pdState.drill=null;pdRecall();
 if(page==='billedbeskrivelser')render();
 // Photos made in the window are in the list too.
 if(!open&&pdState.data)pdRefresh().catch(()=>{});
};
globalThis.lectioPageShow=(name,what='')=>{if(what==='mistakes'&&typeof trainingOpenMistakes==='function'){navigate('training');trainingOpenMistakes()}else navigate(name)};

// The sheets ----------------------------------------------------------------------------------------------------------
function pdStartRow(row,{hide=false}={}){
 const es=text=>hide?`<button type="button" class="pd-hidden" data-pd-reveal aria-label="Vis det spanske">Vis</button><span class="pd-es" hidden>${pdRich(text)}</span>`:`<span class="pd-es">${pdRich(text)}</span>`;
 const more=(row.more||[]).map(item=>`<tr class="pd-more"><td></td><td>${pdRich(item.da)}</td><td>${es(item.es)}</td></tr>`).join('');
 const note=row.note?`<tr class="pd-more"><td></td><td></td><td class="pd-note">${pdRich(row.note)}</td></tr>`:'';
 const mark=row.mark?`<tr class="pd-more"><td></td><td></td><td class="pd-mark">${esc(row.mark)}</td></tr>`:'';
 return `<tr><th scope="row"><span class="pd-letter">${esc(row.letter)}</span></th><td>${pdRich(row.da)}</td><td>${es(row.es)}</td></tr>${more}${note}${mark}`;
}
function pdStartTable(sheet,letters=null,options={}){
 const rows=(sheet?.rows||[]).filter(row=>!letters||letters.includes(row.letter));
 return `<table class="pd-table"><thead><tr><th scope="col"><span class="sr-only">Linje</span></th><th scope="col">Dansk</th><th scope="col">Spansk</th></tr></thead><tbody>${rows.map(row=>pdStartRow(row,options)).join('')}</tbody></table>`;
}
function pdPlacesHtml(sheet,hide){
 const es=text=>hide?`<button type="button" class="pd-hidden" data-pd-reveal aria-label="Vis det spanske">Vis</button><span class="pd-es" hidden>${pdRich(text)}</span>`:`<span class="pd-es">${pdRich(text)}</span>`;
 const line=row=>`<tr><th scope="row">${row.letter?`<span class="pd-letter">${esc(row.letter)}</span>`:''}</th><td>${pdRich(row.da)}</td><td>${es(row.es)}</td><td>${pdRich(row.da2||'')}</td><td>${row.es2?es(row.es2):''}</td></tr>`;
 const rows=(sheet.rows||[]).map(row=>line(row)+(row.more||[]).map(item=>line({...item,letter:''})).join('')+(row.note?`<tr class="pd-more"><td></td><td colspan="4" class="pd-note">${pdRich(row.note)}</td></tr>`:'')).join('');
 const example=sheet.example?`<div class="pd-box"><span class="pd-letter">${esc(sheet.example.letter)}</span><div>${(sheet.example.rows||[]).map(row=>`<p><span class="pd-es">${pdRich(row.es)}</span><span class="pd-da">${pdRich(row.da)}</span></p>`).join('')}</div></div>`:'';
 const other=sheet.other?`<h4 class="pd-subhead"><span class="pd-letter">${esc(sheet.other.letter)}</span>${esc(sheet.other.title)}</h4><div class="pd-pairs">${sheet.other.rows.map(row=>`<div class="pd-pair"><span>${pdRich(row.da)}</span>${es(row.es)}${row.ex?`<small>${pdRich(row.ex)}</small>`:''}</div>`).join('')}</div>`:'';
 const time=sheet.time?`<h4 class="pd-subhead"><span class="pd-letter">${esc(sheet.time.letter)}</span>${esc(sheet.time.title)}</h4><table class="pd-table pd-table-places"><tbody>${sheet.time.rows.map(row=>line({...row,letter:''})).join('')}</tbody></table>`:'';
 return `<table class="pd-table pd-table-places"><thead><tr><th scope="col"><span class="sr-only">Linje</span></th><th scope="col">Dansk</th><th scope="col">Spansk</th><th scope="col">… noget</th><th scope="col">Spansk</th></tr></thead><tbody>${rows}</tbody></table>${example}${other}${time}`;
}
function pdAdjectivesHtml(sheet,hide,filter){
 return `<label class="pd-search"><span class="sr-only">Søg i adjektiverne</span><input type="search" data-pd-filter="adjectives" value="${esc(filter)}" placeholder="Søg på dansk eller spansk" autocomplete="off" spellcheck="false"></label>${pdAdjectiveWordsHtml(sheet,hide,filter)}`;
}
function pdAdjectiveWordsHtml(sheet,hide,filter){
 const words=pdFold(filter).trim();
 const pairs=(sheet.pairs||[]).filter(([da,es])=>!words||pdFold(da+' '+es).includes(words));
 const es=text=>hide?`<button type="button" class="pd-hidden" data-pd-reveal aria-label="Vis det spanske">Vis</button><span class="pd-es" hidden>${esc(text)}</span>`:`<span class="pd-es">${esc(text)}</span>`;
 return `<div class="pd-adjectives">${pairs.map(([da,word])=>`<div class="pd-pair"><span>${esc(da)}</span>${es(word)}</div>`).join('')||'<p class="pd-muted">Ingen adjektiver passer til søgningen.</p>'}</div>`;
}
function pdSheetsHtml(){
 const sheets=pdState.data.sheets||[],sheet=pdSheet(pdState.sheet)||sheets[0];if(!sheet)return '<p class="pd-muted">Der er ingen skemaer.</p>';
 const pills=`<div class="pd-pills">${sheets.map(item=>`<button type="button" class="pd-pill" data-pd-sheet="${esc(item.id)}" aria-pressed="${item.id===sheet.id}">${esc(item.title)}</button>`).join('')}</div>`;
 const body=sheet.kind==='start'?pdStartTable(sheet,null,{hide:pdState.hideEs}):sheet.kind==='places'?pdPlacesHtml(sheet,pdState.hideEs):pdAdjectivesHtml(sheet,pdState.hideEs,pdState.adjFilter);
 return `${pills}<section class="pd-card"><header class="pd-card-head"><div><h3>${esc(sheet.subtitle||sheet.title)}</h3><p class="pd-credit">${esc(sheet.credit||'')}</p></div><div class="pd-card-tools"><button type="button" class="pd-pill is-small" data-pd-hide aria-pressed="${pdState.hideEs}">Skjul spansk</button>${sheet.pdf?`<button type="button" class="pd-button is-quiet" data-pd-pdf="${esc(sheet.id)}" data-pd-pdf-title="${esc(sheet.title)}">Se arket</button>`:''}</div></header>${body}</section>`;
}

// Den gode billedbeskrivelse: the start sheet's lines in the order a description is written ---------------------------
function pdGuideHtml(){
 const start=pdSheet('start'),places=pdSheet('placeringer');
 const steps=(pdState.data.guide||[]).map((step,index)=>{
  const placeRows=(step.places||[]).map(letter=>letter==='Q'?(places?.other?.rows||[]).filter(row=>/fondo|primer plano/i.test(row.es)):(places?.rows||[]).filter(row=>row.letter===letter)).flat();
  const chips=placeRows.length?`<div class="pd-chips">${placeRows.map(row=>`<span class="pd-chip"><span class="pd-es">${pdRich(row.es2||row.es)}</span><small>${pdRich(row.da2||row.da)}</small></span>`).join('')}</div>`:'';
  const adjectives=step.adjectives?`<p class="pd-muted">Find ordene under <button type="button" class="pd-link" data-pd-goto-sheet="adjektiver">Skemaer → Adjektiver</button>.</p>`:'';
  return `<li class="pd-step"><span class="pd-step-number" aria-hidden="true">${index+1}</span><div class="pd-step-body"><h3>${esc(step.title)}</h3>${start&&step.rows?.length?pdStartTable(start,step.rows):''}${chips}${adjectives}${step.tip?`<p class="pd-tip">${pdRich(step.tip)}</p>`:''}</div></li>`;
 }).join('');
 const example=pdState.data.example,picture=example&&pdPicture(example.picture);
 const exampleHtml=example?`<section class="pd-card pd-example"><header class="pd-card-head"><div><h3>${esc(example.title)}</h3><p class="pd-credit">${esc(example.note||'')}</p></div><div class="pd-card-tools"><button type="button" class="pd-pill is-small" data-pd-danish aria-pressed="${pdState.showDanish}">Vis dansk</button></div></header><div class="pd-example-body">${picture?`<button type="button" class="pd-example-picture" data-pd-open-picture="${esc(picture.id)}" title="Øv på billedet">${pdFigureHtml(picture)}</button>`:''}<ol class="pd-sentences">${(example.sentences||[]).map(sentence=>`<li><span class="pd-es">${esc(sentence.es)}</span>${(sentence.refs||[]).map(ref=>`<span class="pd-ref">${esc(ref)}</span>`).join('')}${pdState.showDanish?`<span class="pd-da">${esc(sentence.da)}</span>`:''}</li>`).join('')}</ol></div></section>`:'';
 return `<section class="pd-card"><header class="pd-card-head"><div><h3>Sådan bygger du din billedbeskrivelse</h3><p class="pd-credit">Linjerne er fra skemaet ${esc(start?.credit||'')}. Bogstaverne er skemaets.</p></div>${start?.pdf?`<div class="pd-card-tools"><button type="button" class="pd-button is-quiet" data-pd-pdf="start" data-pd-pdf-title="${esc(start.title)}">Se arket</button></div>`:''}</header><ol class="pd-steps">${steps}</ol></section>${exampleHtml}`;
}

// Øv: drills against the sheets' own answers ----------------------------------------------------------------------------
function pdShuffle(items){const list=[...items];for(let i=list.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[list[i],list[j]]=[list[j],list[i]]}return list}
function pdAdjectiveItems(direction){
 const seen=new Set(),items=[];
 for(const [da,es] of pdSheet('adjektiver')?.pairs||[]){
  if(/\(ikke\)/.test(da)||seen.has(da))continue;seen.add(da);
  items.push(direction==='es'?{da,a:pdAlternatives(es),key:es,ref:'Adjektiver'}:{da:es,a:pdAlternatives(da),key:da,ref:'Adjektiver',reverse:true});
 }
 return items;
}
const PD_DRILLS=[
 {id:'start',title:'Sætningsstartere',items:()=>pdState.data.drills?.start?.items||[],hint:()=>pdState.data.drills?.start?.hint||'',size:99},
 {id:'places',title:'Placeringer',items:()=>pdState.data.drills?.places?.items||[],hint:()=>pdState.data.drills?.places?.hint||'',size:12},
 {id:'adj-es',title:'Adjektiver: dansk → spansk',items:()=>pdAdjectiveItems('es'),hint:()=>'Skriv adjektivet på spansk.',size:12},
 {id:'adj-da',title:'Adjektiver: spansk → dansk',items:()=>pdAdjectiveItems('da'),hint:()=>'Skriv adjektivet på dansk.',size:12},
];
// The student's own groups of phrases (pdGroups) are drilled as the sheets are.
function pdDrills(){return [...PD_DRILLS,...pdGroups().filter(group=>group.items.length).map(group=>({id:group.id,title:group.name,items:()=>group.items.map(item=>({da:item.da,a:pdAlternatives(item.es),key:item.es})),hint:()=>'Skriv det på spansk.',size:12}))]}
function pdStartDrill(id,items=null){
 const drill=pdDrills().find(item=>item.id===id);if(!drill)return;
 const all=items||pdShuffle(drill.items()).slice(0,drill.size);
 pdState.drill={id,title:drill.title,hint:drill.hint(),items:all,index:0,right:0,wrong:[],result:null,given:''};pdPaint();
}
function pdPracticeHtml(){
 const drill=pdState.drill;
 if(!drill)return `<div class="pd-drills">${pdDrills().map(item=>`<button type="button" class="pd-drill-card" data-pd-drill="${item.id}"><strong>${esc(item.title)}</strong><span>${item.items().length} ${item.id==='start'?'sætninger':'ord og udtryk'}</span></button>`).join('')}</div><p class="pd-muted">Svarene tjekkes mod skemaerne med det samme. En manglende accent tæller som rigtig, men du får den at se.</p>`;
 if(drill.index>=drill.items.length){
  const total=drill.items.length;
  return `<section class="pd-card pd-drill"><h3>${esc(drill.title)}</h3><p class="pd-score">${drill.right} af ${total} rigtige</p>${drill.wrong.length?`<h4 class="pd-subhead">Dem du skal øve igen</h4><ul class="pd-wrong">${drill.wrong.map(item=>`<li><span>${esc(item.da)}${item.es?` · <span class="pd-es">${esc(item.es)}</span>`:''}</span><strong class="pd-es">${esc(item.key||item.a[0])}</strong></li>`).join('')}</ul>`:'<p>Alle rigtige.</p>'}<div class="pd-actions">${drill.wrong.length?'<button type="button" class="pd-button" data-pd-drill-again="wrong">Øv fejlene igen</button>':''}<button type="button" class="pd-button${drill.wrong.length?' is-quiet':''}" data-pd-drill-again="new">Ny runde</button><button type="button" class="pd-button is-quiet" data-pd-drill-stop>Vælg en anden øvelse</button></div></section>`;
 }
 const item=drill.items[drill.index],result=drill.result;
 const prompt=item.es?`<p class="pd-prompt-da">${esc(item.da)}</p><p class="pd-prompt-es">${esc(item.es).replace('___','<span class="pd-blank">___</span>')}</p>`:`<p class="pd-prompt-es">${esc(item.da)}</p>`;
 const feedback=result?`<div class="pd-feedback ${result.ok?'is-right':'is-wrong'}" role="status">${result.ok?(result.accent?`Rigtigt – husk accenten: <strong>${esc(result.accent)}</strong>`:'Rigtigt!'):result.shown?`Svaret er <strong>${esc(item.key||item.a.join(' / '))}</strong>`:`Ikke helt. Svaret er <strong>${esc(item.key||item.a.join(' / '))}</strong>`}${item.ref?`<span class="pd-ref">${esc(item.ref==='Adjektiver'?'Adjektiver':(drill.id==='places'?'Placeringer ':'Skema ')+item.ref)}</span>`:''}</div>`:'';
 return `<section class="pd-card pd-drill"><header class="pd-drill-head"><h3>${esc(drill.title)}</h3><span class="pd-progress">${drill.index+1} / ${drill.items.length}</span><button type="button" class="pd-link" data-pd-drill-stop>Stop</button></header><p class="pd-muted">${esc(drill.hint)}</p>${prompt}<form class="pd-answer" data-pd-answer-form data-no-word-help><label class="sr-only" for="pdAnswer">Dit svar</label><input id="pdAnswer" type="text" autocomplete="off" spellcheck="false" autocapitalize="off" value="${esc(drill.given)}" ${result?'readonly':''}><button type="submit" class="pd-button">${result?'Næste':'Tjek'}</button>${result?'':'<button type="button" class="pd-button is-quiet" data-pd-show>Vis svar</button>'}</form>${feedback}</section>`;
}
function pdAnswer(show=false){
 const drill=pdState.drill;if(!drill)return;
 if(drill.result){drill.index++;drill.result=null;drill.given='';pdPaint();return}
 const item=drill.items[drill.index],given=$('#pdAnswer')?.value||'';
 const result=show?{ok:false,shown:true}:pdCheck(given,item.a);
 if(result.empty){toast('Skriv dit svar, eller tryk Vis svar.');return}
 drill.given=given;drill.result=result;if(result.ok)drill.right++;else drill.wrong.push(item);pdPaint();
}

// Billeder: the photos, the task and the writing, with the sheets beside it ------------------------------------------
function pdFigureHtml(item,{large=false}={}){
 return `<span class="pd-figure${large?' is-large':''}">${(item.figures||(item.images||[]).map(pdImage)).map(src=>`<img src="${esc(src)}" alt="" decoding="async" loading="lazy">`).join('')}</span>`;
}
function pdKind(item){return pdFocusOf(item)!=='billede'&&pdFocus(item.focus)?.name||(item.kind==='starters'?'Fuldfør sætningerne':item.kind==='glossary'?'Beskriv med ordene':'Fri beskrivelse')}
function pdPicturesHtml(){
 const item=pdPicture(pdState.picture);if(item)return pdTaskHtml(item);
 return (typeof pdTaskDrawHtml==='function'?pdTaskDrawHtml():'')+pdMakeHtml()+pdListHtml();
}
function pdListHtml(){
 const groups=new Map();for(const picture of pdState.data.pictures||[]){if(!groups.has(picture.group))groups.set(picture.group,[]);groups.get(picture.group).push(picture)}
 // What the student has made can be deleted here too: an AI task with its text, on the sheets' own photos the text alone.
 return [...groups].map(([group,items])=>`<section class="pd-group"><h3 class="pd-group-title">${esc(group)}</h3><div class="pd-grid">${items.map(picture=>{const begun=pdBegun(picture);return `<div class="pd-tile-box"><button type="button" class="pd-tile" data-pd-open-picture="${esc(picture.id)}">${pdFigureHtml(picture)}<span class="pd-tile-text"><strong>${esc(picture.title)}</strong><span>${esc([picture.place,pdKind(picture)].filter(Boolean).join(' · '))}</span>${begun?'<span class="pd-tile-draft">Påbegyndt</span>':''}</span></button>${picture.ai||begun?`<button type="button" class="pd-tile-delete" data-pd-tile-delete="${esc(picture.id)}" title="${picture.ai?'Slet opgaven':'Slet din tekst'}" aria-label="${picture.ai?'Slet opgaven':'Slet din tekst til'} ${esc(picture.title)}">×</button>`:''}</div>`}).join('')}</div></section>`).join('');
}
// The ids a photo's texts are kept under, one for each focus it has been written in.
function pdIdsOf(base){
 const memory=pdMemory(),ids=['drafts','reviews','mistakes','words','wants','pairs'].flatMap(part=>Object.keys(memory[part]||{})).filter(id=>pdBase(id)===base);
 return [...new Set([base,...ids])];
}
function pdBegun(picture){const drafts=pdMemory().drafts||{};return pdIdsOf(picture.id).some(id=>drafts[id]&&pdDraftText(pdPicture(id)||picture,drafts[id]).trim())}
// The free part is 5 sentences, written one at a time in one box with "1/5" over it (11.12.2026, asked for): the student
// writes a sentence, checks it, goes through the feedback, and when it is right goes on to the next, and can go back to
// see the ones before. Their keys are more0 … more4, apart from the starters' numbers.
const PD_FREE=5;
function pdFreeKey(index){return 'more'+index}
function pdFreeIndex(key){const match=/^more(\d)$/.exec(String(key));return match?Number(match[1]):-1}
// A draft from before kept the free part as one text: each of its lines goes into a box of its own, and what is past
// the fifth goes into the last box, so nothing written is lost.
function pdFreeCount(id){return pdGuest(id)?PD_FREE:pdPicture(id)?.free??PD_FREE}
function pdFreeLines(value,count=PD_FREE){
 if(Array.isArray(value))return Array.from({length:count},(_,index)=>String(value[index]??''));
 const parts=String(value||'').split('\n').filter(line=>line.trim()),boxes=parts.slice(0,Math.max(0,count-1));
 if(count&&parts.length>=count)boxes.push(parts.slice(count-1).map(line=>line.trim()).join(' '));
 while(boxes.length<count)boxes.push('');
 return boxes;
}
// done holds each sentence as it stood when its check came out right; changed since, it is not done. approved holds each
// field's sentence as it stood when the student had put in every fix of a feedback that left the whole sentence right
// (13.12.2026): it goes to the next feedback as approved, and the AI does not correct it again. sure holds each field's
// sentence as the last feedback has it right (16.12.2026): when the student has changed something since, it goes along as
// before, and the words kept from it are not corrected again.
function pdDraft(id){
 const guest=pdGuest(id);if(guest)return guest.draft();
 const count=pdFreeCount(id),draft=(pdMemory().drafts||{})[id],kept=part=>Object.fromEntries(Object.entries(part&&typeof part==='object'?part:{}).filter(([,value])=>typeof value==='string'&&value)),approved=kept(draft?.approved),sure=kept(draft?.sure);
 return {lines:Array.isArray(draft?.lines)?draft.lines.map(String):[],more:pdFreeLines(draft?.more,count),done:pdFreeLines(Array.isArray(draft?.done)?draft.done:[],count),approved,...(Object.keys(sure).length?{sure}:{})};
}
function pdFreeDone(draft,index){const line=String(draft.more[index]??'');return !!line.trim()&&draft.done[index]===line}
// How far the student may go: every sentence written, and the one after a right one.
function pdFreeReach(draft){
 let reach=0;draft.more.forEach((line,index)=>{if(line.trim())reach=Math.max(reach,index);if(pdFreeDone(draft,index))reach=Math.max(reach,index+1)});
 return Math.min(draft.more.length-1,reach);
}
// The sentence shown: the one chosen, else the first that is not right yet.
function pdFreeAt(item,draft){
 const chosen=pdState.freeAt[item.id],reach=pdFreeReach(draft);
 if(Number.isInteger(chosen))return Math.max(0,Math.min(chosen,reach));
 const open=draft.more.findIndex((_,index)=>!pdFreeDone(draft,index));
 return Math.min(open<0?draft.more.length-1:open,reach);
}
function pdSaveDraft(id,draft){const guest=pdGuest(id);if(guest){guest.save(draft);return}const drafts={...(pdMemory().drafts||{})};if(draft.lines.some(line=>line.trim())||draft.more.some(line=>String(line).trim()))drafts[id]=draft;else delete drafts[id];pdRemember({drafts});if(pdExam(id)&&typeof trainingPictureKeep==='function')trainingPictureKeep(id,draft);if(typeof pdWantsKeep==='function')pdWantsKeep(id)}
// What one field holds, a starter's (its number) or a free box's (more0 … more4), and writing it.
function pdFieldValue(draft,key){const free=pdFreeIndex(key);return free>=0?String(draft.more[free]??''):String(draft.lines[Number(key)]??'')}
function pdFieldSet(draft,key,value){
 const free=pdFreeIndex(key);if(free>=0){draft.more[free]=value;return}
 const index=Number(key);while(draft.lines.length<=index)draft.lines.push('');draft.lines[index]=value;
}
// A starter and what the student wrote after it make one sentence; a line that already begins with the starter keeps it.
function pdSentence(starter,text){const value=String(text||'').trim();if(!value)return '';return pdFold(value).startsWith(pdFold(starter))?value:starter+' '+value}
function pdDraftText(item,draft){
 draft=draft||{lines:[],more:[]};const starters=item.task?.starters||[];
 const lines=starters.map((starter,index)=>pdSentence(starter,draft.lines?.[index])).filter(Boolean);
 for(const line of Array.isArray(draft.more)?draft.more.map(String):pdFreeLines(draft.more))if(line.trim())lines.push(line.trim());
 return lines.join('\n');
}
// The feedback on one field's sentence (the button beside it) is shown under that field, not instead of the text.
function pdLineReview(item){const review=pdState.review;return review&&item&&review.picture===item.id&&review.open&&review.scope==='sentence'?review.field:null}
function pdFieldHtml(item,key,starter,value,rows,open){
 return `<div class="pd-line"><div class="pd-line-head"><label class="pd-starter" for="pdLine-${key}">${starter}</label><button type="button" class="pd-line-check" data-pd-line-feedback="${key}" title="Få feedback på kun det, du har skrevet her">Tjek sætningen</button></div><textarea id="pdLine-${key}" rows="${rows}" data-pd-line="${key}" spellcheck="true" lang="es" placeholder="${starter}">${esc(value)}</textarea>${open===String(key)?pdReviewHtml(item):''}</div>`;
}
// The free part as one card: the sentence's number of 5 over it, the 5 as small steps (right ones ticked, the ones not
// reached yet closed), the box, and under it Tjek sætningen, or Næste sætning when it is right. The feedback on the
// sentence opens in the card, under the box.
function pdFreeStepsHtml(draft,at){
 const reach=pdFreeReach(draft);
 return `<div class="pd-free-steps" id="pdFreeSteps">${draft.more.map((_,index)=>{const done=pdFreeDone(draft,index);return `<button type="button" class="pd-free-step${index===at?' is-now':''}${done?' is-done':''}" data-pd-free-go="${index}"${index>reach?' disabled':''}${index===at?' aria-current="step"':''} aria-label="Sætning ${index+1}${done?', rigtig':''}">${done?'✓':index+1}</button>`}).join('')}</div>`;
}
// An exam question is kept as right only when its title is right too and the whole answer has been read (24.12.2026: all 5
// sentences were right, and nothing said what was still missing). What is left is then a button of its own.
function pdFinish(id,draft=pdDraft(id)){const item=pdExam(id)&&typeof trainingPictureFinish==='function'?pdPicture(id):null;return item?trainingPictureFinish(item,draft):null}
function pdFreeActionsHtml(draft,at){
 const done=pdFreeDone(draft,at),last=at>=draft.more.length-1,all=draft.more.every((_,index)=>pdFreeDone(draft,index));
 const back=at>0?`<button type="button" class="pd-button is-quiet" data-pd-free-go="${at-1}">← Forrige</button>`:'';
 const go=done?(last?'':`<button type="button" class="pd-button" data-pd-free-go="${at+1}">Næste sætning →</button>`):`<button type="button" class="pd-button" data-pd-line-feedback="${pdFreeKey(at)}">Tjek sætningen</button>`;
 const finish=pdFinish(pdState.picture,draft),mistakes=all?pdMistakesButton(pdState.picture):'',practise=finish?mistakes.replace('"pd-button"','"pd-button is-quiet"'):mistakes;
 const said=done?`<p class="pd-feedback is-right" role="status"><strong>Rigtigt!</strong> ${all&&finish?`Alle ${draft.more.length} sætninger er rigtige. ${finish.text}`:all?`Alle ${draft.more.length} sætninger er rigtige. ${practise?'Øv de fejl, du lavede undervejs, eller få':'Få'} feedback på hele ${pdExam(pdState.picture)?'svaret':'beskrivelsen'} nedenfor.`:last?'':'Skriv den næste sætning.'}</p>${pdDanishHtml(pdReviewText(draft.more[at]))}`:'';
 return `<div class="pd-free-actions" id="pdFreeActions">${said}<div class="pd-free-buttons">${back}${practise}${all||!finish?'':finish.html(true)}${go}${all&&finish?finish.html():''}</div></div>`;
}
function pdFreeHtml(item,draft,open){
 const at=pdFreeAt(item,draft),key=pdFreeKey(at),reviewing=open===key;
 return `<section class="pd-free" aria-label="Dine egne sætninger"><header class="pd-free-head"><p class="pd-starter">${esc(item.task?.ending||'Find selv på mere at fortælle!')}</p><span class="pd-free-count">${at+1}/${draft.more.length}</span></header>${pdFreeStepsHtml(draft,at)}<textarea id="pdLine-${key}" rows="2" data-pd-line="${key}" spellcheck="true" lang="es" aria-label="Sætning ${at+1} af ${draft.more.length}">${esc(draft.more[at])}</textarea>${reviewing?pdReviewHtml(item):pdFreeActionsHtml(draft,at)}</section>`;
}
// A sentence's check is right when every fix in it is in the text (or there was none): it is kept as done, so the next
// one opens.
// A feedback's settled (from the server) says for each line whether its fixes, all put in, make the whole sentence right;
// without it (a feedback kept from before), every fix put in is enough.
function pdFreeSettle(review){
 pdReviewApprove(review);
 if(pdExam(review?.picture)&&typeof trainingPictureSettle==='function')trainingPictureSettle(review);
 if(typeof pdTaskSettle==='function')pdTaskSettle(review);
 const free=review?.scope?pdFreeIndex(review.field):-1,item=pdPicture(review?.picture);if(free<0||!item||review.status!=='done')return;
 if(!review.steps.every((step,at)=>step.kind!=='fix'||review.tries[at]?.applied&&!review.tries[at]?.own))return;
 if(Array.isArray(review.settled)&&review.settled[0]!==true)return;
 const draft=pdDraft(item.id);if(!draft.more[free].trim())return;
 // Only the sentence that was read is right: what the student wrote while it was checked, or beside its fixes, is not.
 if(Array.isArray(review.settled)&&pdReviewText(draft.more[free])!==pdReviewText(review.lines[0]))return;
 draft.done[free]=draft.more[free];pdSaveDraft(item.id,draft);
}
function pdFreeGo(index){
 const item=pdPicture(pdState.picture);if(!item)return;
 if(pdState.review?.scope)pdReviewStop();
 pdState.freeAt[item.id]=Math.max(0,Math.min(pdFreeCount(item.id)-1,index));pdState.focus=pdFreeKey(pdState.freeAt[item.id]);pdPaint();
 const field=$('#pdRoot')?.querySelector(`textarea[data-pd-line="${pdState.focus}"]`);if(field){field.focus?.();field.selectionStart=field.selectionEnd=field.value.length}
}
// The sheet's own checks: what the description already uses of the sheets, and which of the task's words.
function pdWords(text){return (pdFold(text).match(/[a-zñ]+/g)||[])}
// A regular verb is found by its stem and one of its endings (habl-a, com-iendo), so "habla" is not haber.
const PD_VERB_ENDINGS=new Set(['o','as','a','amos','ais','an','e','es','emos','eis','en','imos','is','ando','iendo','yendo','ado','ada','ados','adas','ido','ida','idos','idas','aba','abas','abamos','aban','ia','ias','iamos','ian','io','aron','ieron','ar','er','ir','arse','erse','irse','aste','iste','ara','iera']);
// The forms no ending gives, for a verb the student adds (the sheets' own verbs come with theirs in verb_forms).
const PD_IRREGULAR=Object.fromEntries(Object.entries({ser:'soy eres es somos sois son era eras eramos eran fue fueron sido siendo sea sean',ir:'voy vas va vamos vais van iba ibas ibamos iban fue fueron yendo vaya',estar:'estuvo estuvieron',haber:'hay ha han habia hubo',tener:'tengo tuvo tuvieron',hacer:'hago hizo hicieron hecho',decir:'digo dijo dijeron dicho',venir:'vengo vino vinieron viniendo',poder:'pudo pudieron pudiendo',poner:'pongo puso pusieron puesto',ver:'veo ves ve vemos ven vio vieron visto viendo veia',dar:'doy das da damos dan dio dieron dado dando daba',salir:'salgo',traer:'traigo trajo trajeron',caer:'caigo cayo cayeron',conocer:'conozco',saber:'se supo',escribir:'escrito',abrir:'abierto',romper:'roto',leer:'leyo leyeron'}).map(([verb,forms])=>[verb,forms.split(' ')]));
function pdVerbFound(verb,words){
 const bare=pdFold(verb).replace(/se$/,''),stem=bare.replace(/(ar|er|ir)$/,'');
 const forms=new Set((pdState.data.verb_forms?.[verb]||PD_IRREGULAR[bare]||[]).map(pdFold));
 // The stem's vowel may change (pensar: piensa, dormir: duerme, sonreír: sonríe, pedir: pide).
 const stems=stem.length>=2?[stem,...[['e','ie'],['e','i'],['o','ue'],['o','u'],...(bare==='jugar'?[['u','ue']]:[])].map(([from,to])=>{const at=stem.lastIndexOf(from);return at<0?'':stem.slice(0,at)+to+stem.slice(at+1)}).filter(Boolean)]:[];
 return words.some(word=>forms.has(word)||word===bare||stems.some(stem=>word.startsWith(stem)&&PD_VERB_ENDINGS.has(word.slice(stem.length))));
}
// A word to use is found as the student would write it (14.12.2026, asked for): "policía (m/f)" by "policías" (the
// gender in brackets is a note, not a word), "chaleco reflectante" by "chalecos reflectantes" or "chaleco amarillo
// reflectante", "el pasillo" by "un pasillo", over a line break too. Only the number may differ, never the spelling:
// a chip turned green on a misspelt word would say it is right.
const PD_WORD_NOTE=/\(\s*(?:m|f|pl|sg|sing)\.?(?:\s*[\/,]\s*(?:m|f|pl|sg|sing)\.?)*\s*\)/gi,PD_ARTICLES=new Set(['el','la','los','las','un','una','unos','unas']);
function pdNounSame(want,word){
 if(word===want||word===want+'s'||word===want+'es'||want===word+'s'||(want===word+'es'&&word.length>2))return true;
 return (want.endsWith('z')&&word===want.slice(0,-1)+'ces')||(want.endsWith('ces')&&word===want.slice(0,-3)+'z');
}
function pdPhraseFound(parts,words){
 return words.some((word,at)=>{
  if(!pdNounSame(parts[0],word))return false;
  let last=at;
  for(const part of parts.slice(1)){
   let next=-1;for(let index=last+1;index<=last+3&&index<words.length;index++)if(pdNounSame(part,words[index])){next=index;break}
   if(next<0)return false;last=next;
  }
  return true;
 });
}
function pdWordFound(entry,words){
 return pdAlternatives(String(entry||'').replace(PD_WORD_NOTE,' ')).some(alternative=>{
  const parts=pdWords(alternative);if(parts.length>1&&PD_ARTICLES.has(parts[0]))parts.shift();
  if(!parts.length)return false;
  if(parts.length===1&&/(ar|er|ir)(se)?$/.test(parts[0])&&pdVerbFound(alternative.trim(),words))return true;
  return pdPhraseFound(parts,words);
 });
}
function pdAdjectiveForms(){
 if(pdAdjectiveForms.cache)return pdAdjectiveForms.cache;
 const forms=new Set();
 for(const [,es] of pdSheet('adjektiver')?.pairs||[])for(const alternative of pdAlternatives(es)){
  const word=pdFold(alternative).trim();if(!word||word.includes(' ')||PD_NOT_ADJECTIVES.has(word))continue;
  forms.add(word);
  if(word.endsWith('o')){const stem=word.slice(0,-1);['a','os','as'].forEach(end=>forms.add(stem+end))}
  else if(/[aeiou]$/.test(word))forms.add(word+'s');else forms.add(word+'es');
 }
 return pdAdjectiveForms.cache=forms;
}
function pdChecks(item,text){
 const words=pdWords(text),folded=pdFold(text);
 const places=(pdSheet('placeringer')?.rows||[]).flatMap(row=>[row,...(row.more||[])]).flatMap(row=>[pdPlain(row.es),...pdPlain(row.es2).split('/')]).map(value=>pdFold(value).replace(/\.+\*?$/,'').replace(/ (la mesa|la cama)$/,'').trim()).filter(value=>value.length>3);
 const placeFound=[...places,'en el fondo','al fondo','en el primer plano','en el centro','en medio de'].some(value=>new RegExp(`(^|[^a-z])${value.replace(/ /g,'\\s+')}($|[^a-z])`).test(folded));
 const adjectives=pdAdjectiveForms();
 const exam=item.exam?trainingPictureChecks(item):null;
 let checks=pdFocusChecks(item,text)||[
  ['Der er: hay','A, E, F',/\bhay\b/.test(folded)||/\brepresenta\b/.test(folded)],
  ['En placering','Placeringer',placeFound],
  ['Som: que','G, H, U',/\bque\b/.test(folded)],
  ['Er i gang med: estar + -ando/-iendo','R, S',/\best(a|an|oy|amos|aba|aban)\s+[a-zñ]+(ando|iendo|yendo)\b/.test(folded)],
  ['Et adjektiv','T, U',words.some(word=>adjectives.has(word))],
  ['Din mening','P',/\b(creo|pienso|me parece) que\b/.test(folded)],
 ];
 if(exam)checks=exam.sheet?[...exam.first,...checks]:exam.first;
 if(item.practice)checks=pdTaskChecks(item,checks);
 const task=item.task||{},own=item.id?pdOwnWords(item.id):[];
 const taskWords=[...(task.verbs||[]).map(verb=>({label:verb,found:verb.split('/').some(part=>pdVerbFound(part.trim(),words))})),...(task.glossary||[]).map(word=>({label:word.es,found:pdWordFound(word.es,words)})),...own.map(word=>({label:word,found:pdWordFound(word,words)}))];
 return {checks,taskWords};
}
// What the other focuses look for. The tenses are known by their endings and the common irregular forms: a hint while
// writing, never a judgement; the feedback is what reads the sentences.
const PD_TENSE_FORMS={
 ind:word=>/^(fui|fue|fuimos|fueron|hice|hizo|hicieron|estuv\S+|tuv\S+|vin(?:e|o|ieron)|dij(?:e|o|eron)|pus(?:e|o|ieron)|quis(?:e|o|ieron)|pud(?:e|o|ieron)|hubo|vio|vi|dio|di|traj(?:e|o|eron))$/.test(word)||/(?:é|ó|aste|iste|aron|ieron|eron)$/.test(word)&&!/^(café|bebé|té|qué|sé|porqué|puré|jersé|chalé|este|existe|insiste|triste|chiste)$/.test(word),
 imp:word=>/^(era|eras|éramos|eran|iba|ibas|íbamos|iban|veía|veían|quería|querían|quería)$/.test(word)||/(?:aba|abas|ábamos|aban|ía|ías|íamos|ían)$/.test(word)&&!/ería$/.test(word)&&!/^(día|días|tía|tías|todavía|policía|policías|compañía|guía|guías|energía|alegría|fotografía|fotografías|mayoría|vía|sangría|geografía|economía)$/.test(word),
 fut:word=>/(?:ré|rás|rá|remos|réis|rán)$/.test(word)&&!/^(detrás|atrás|además)$/.test(word)};
function pdTenseCount(tense,text){
 const words=String(text||'').normalize('NFC').toLowerCase().match(/[\p{L}]+/gu)||[],joined=words.join(' ');
 if(tense==='perf')return (joined.match(/(?:^| )(?:he|has|ha|hemos|habéis|han) (?:(?:ya|no|se|me|le|lo|la|les|nos|siempre|nunca) )?\p{L}+(?:ado|ido|ído|to|cho)(?= |$)/gu)||[]).length;
 if(tense==='near')return (joined.match(/(?:^| )(?:voy|vas|va|vamos|vais|van) a \p{L}+(?:ar|er|ir|ír)(?:se|me|te|lo|la|le|los|las|les)?(?= |$)/gu)||[]).length;
 return words.filter(PD_TENSE_FORMS[tense]||(()=>false)).length;
}
function pdRepeated(text){
 const counts=new Map(),common=new Set('para pero como este esta porque cuando donde desde hasta entre sobre tambien'.split(' '));
 for(const word of pdWords(text))if(word==='hay'||word.length>3&&!common.has(word))counts.set(word,(counts.get(word)||0)+1);
 return [...counts].filter(([,count])=>count>1).map(([word])=>word).slice(0,4);
}
function pdFocusChecks(item,text){
 const focus=pdFocusOf(item),folded=pdFold(text),lines=pdFreeLines(pdDraft(item.id).more).map(line=>pdWords(line)).filter(words=>words.length);
 if(focus==='samtale')return [
  ['Hvad de snakker om','hablar de',/\b(habl|charl|convers|discut)[a-z]*\s+(de|del|sobre)\b/.test(folded)],
  ['Hvad en af dem siger','dice que',/\b(dic|dij|cuent|contest|respond|opin|piens|explic)[a-z]*\s+que\b/.test(folded)],
  ['Et spørgsmål','pregunta si',/\bpregunt[a-z]*\s+(si|que|por|cuando|donde|como|quien|cuanto|a)\b/.test(folded)||/[¿?]/.test(text)],
  ['Hvorfor eller men','porque, pero',/\b(porque|pero|por eso|sin embargo)\b/.test(folded)],
  ['Din mening','creo que',/\b(creo|pienso|me parece) que\b/.test(folded)]];
 if(focus.startsWith('tid.')){
  const tense=focus.slice(4),name=pdFocus(focus)?.name||'',count=pdTenseCount(tense,text),starts=pdStarts(item).map(start=>pdFold(start.es));
  return [
   [`Et udsagnsord i ${name.charAt(0).toLowerCase()+name.slice(1)}`,'',count>0],
   ['Mindst tre udsagnsord i tiden',`${Math.min(count,3)}/3`,count>=3],
   ['Et tidsord',pdStarts(item)[0]?.es||'',starts.some(start=>new RegExp(`(^|[^a-z])${start.replace(/ /g,'\\s+')}($|[^a-z])`).test(folded))],
   ['Sætninger, der hænger sammen','porque, luego',/\b(porque|luego|despues|entonces|mientras|cuando|pero|por eso|al final)\b/.test(folded)]];
 }
 if(focus==='ord'){
  const again=pdRepeated(text),firsts=lines.map(words=>words[0]),several=lines.length>1;
  return [
   ['Sætningerne begynder forskelligt','',several&&new Set(firsts).size===firsts.length],
   [again.length?`Gentaget: ${again.join(', ')}`:'Ingen ord gentaget','',several&&!again.length],
   ['Et bindeord','además, por eso',/\b(ademas|sin embargo|por eso|mientras|aunque|por lo tanto|en cambio)\b/.test(folded)],
   ['Et præcist tillægsord','',pdWords(text).some(word=>pdAdjectiveForms().has(word))]];
 }
 return null;
}
function pdPaintChecks(){
 const item=pdPicture(pdState.picture),list=$('#pdChecks');if(!item||!list)return;
 const text=pdDraftText(item,pdDraft(item.id)),{checks,taskWords}=pdChecks(item,text);
 list.innerHTML=checks.map(([label,ref,found])=>`<li class="${found?'is-found':''}"><span class="pd-check-mark" aria-hidden="true">${found?'✓':'○'}</span><span>${esc(label)}</span>${ref?`<span class="pd-ref">${esc(ref)}</span>`:''}<span class="sr-only">${found?'brugt':'ikke brugt endnu'}</span></li>`).join('');
 const found=new Map(taskWords.map(word=>[word.label,word.found]));
 document.querySelectorAll('#pdRoot [data-pd-word]').forEach(chip=>{const yes=!!found.get(chip.dataset.pdWord);chip.classList.toggle('is-found',yes);chip.title=yes?'Fundet i din tekst':'Ikke brugt endnu'});
}
// The student's own words to use (16.12.2026, asked for): "+" after the task's words adds one to this photo. It counts as
// the task's own do: green when the text uses it, and the feedback looks for it. pdMemory().words: {photo: [word]}.
const PD_OWN_WORDS=20;
function pdOwnWords(id){const words=(pdMemory().words||{})[id];return Array.isArray(words)?words.filter(word=>typeof word==='string'&&word).slice(0,PD_OWN_WORDS):[]}
function pdOwnWordsSave(id,list){const words={...(pdMemory().words||{})};if(list.length)words[id]=list;else delete words[id];pdRemember({words})}
function pdWordAdd(){
 const item=pdPicture(pdState.picture),word=pdReviewText(pdState.wording).slice(0,60);if(!item)return;
 if(!pdWords(word).length){toast('Skriv et ord på spansk.');$('#pdWordNew')?.focus?.();return}
 const own=pdOwnWords(item.id),there=[...(item.task?.verbs||[]),...(item.task?.glossary||[]).map(entry=>entry.es),...own];
 if(there.some(entry=>pdFold(entry)===pdFold(word))){toast('Det ord er der allerede.');return}
 if(own.length>=PD_OWN_WORDS){toast(`Du kan tilføje ${PD_OWN_WORDS} ord til et billede.`);return}
 pdOwnWordsSave(item.id,[...own,word]);pdState.wording='';pdPaint();$('#pdWordNew')?.focus?.({preventScroll:true});
}
function pdWordRemove(word){const item=pdPicture(pdState.picture);if(!item)return;pdOwnWordsSave(item.id,pdOwnWords(item.id).filter(entry=>entry!==word));pdPaint()}
function pdWordsHtml(item){
 const task=item.task||{},own=pdOwnWords(item.id),adding=pdState.wording!==null,danish=pdMemory().wordsDanish||{},set=[...(task.verbs||[]).map(es=>({es})),...(task.glossary||[])];
 const chips=set.map(word=>`<span class="pd-chip is-word" data-pd-word="${esc(word.es)}"><span class="pd-es">${esc(word.es)}</span>${word.da?`<small>${esc(word.da)}</small>`:''}</span>`).join('')
  +own.map(word=>`<span class="pd-chip is-word is-own" data-pd-word="${esc(word)}"><span class="pd-es" lang="es">${esc(word)}</span><button type="button" class="pd-own-remove" data-pd-word-remove="${esc(word)}" title="Fjern" aria-label="Fjern ${esc(word)}">×</button>${danish[word]?`<small>${esc(danish[word])}</small>`:''}</span>`).join('');
 return `<section class="pd-words"><p class="pd-label">${esc(set.length&&task.words_label||'Brug ordene:')}</p><div class="pd-chips">${chips}<button type="button" class="pd-chip pd-word-new" data-pd-word-new aria-expanded="${adding}" title="Få forslag til ord, eller skriv dit eget" aria-label="Få forslag til ord">+</button>${pdFreshOn(item)?'<button type="button" class="pd-link" data-pd-fresh>Find andre ord</button>':''}</div>${pdFreshOn(item)?`<div class="pd-ideas" id="pdFreshState" aria-live="polite">${pdIdeasStateHtml('fresh',item.id)}</div>`:''}${adding?`<form class="pd-own-form pd-word-form" data-pd-word-form data-no-word-help><input id="pdWordNew" lang="es" maxlength="60" autocomplete="off" spellcheck="false" aria-label="Nyt ord på spansk" value="${esc(pdState.wording)}"><button type="submit" class="pd-button">Tilføj</button></form><div class="pd-ideas" id="pdWordIdeas" aria-live="polite">${pdWordIdeasInner(item)}</div>`:''}${pdStartsHtml(item)}</section>`;
}
// A start pressed goes into the sentence being written.
function pdStartsHtml(item){
 const starts=pdStarts(item);if(!starts.length)return '';
 return `<p class="pd-label">Sådan kan du begynde:</p><div class="pd-insert-list">${starts.map(start=>`<button type="button" class="pd-insert" data-pd-insert="${esc(start.es)}"><span class="pd-es" lang="es">${esc(start.es)}</span><small>${esc(start.da)}</small></button>`).join('')}</div>`;
}
// The photo, its title, the words to use and the sheet's checks stand beside the writing. Not "Beskriv billedet!" (removed
// 16.12.2026; an instruction that says more, "Fuldfør sætningerne!", stays). Who took the photo is shown when it is made
// large: the free licences ask for it.
function pdTaskHtml(item){
 if(item.shape==='pair')return pdPairHtml(item);
 const task=item.task||{},draft=pdDraft(item.id),open=pdLineReview(item);
 const instruction=/^beskriv billedet[.!]?$/i.test(String(task.instruction||'').trim())?'':String(task.instruction||'');
 const lines=(task.starters||[]).map((starter,index)=>pdFieldHtml(item,String(index),task.labels?.[index]?esc(task.labels[index]):`${esc(starter)} …`,draft.lines[index]||'',2,open)).join('');
 const more=item.free===0?'':pdFreeHtml(item,draft,open);
 const reviewing=pdReviewShown(item)&&open===null,saved=!reviewing&&pdReviewSaved(item.id);
 const writing=`<div class="pd-writing">${item.practice?pdTaskOptionsHtml(item):''}${lines}${more}</div>
   <div class="pd-actions">${item.pdf?`<button type="button" class="pd-button is-quiet" data-pd-pdf="${esc(pdBase(item.id))}" data-pd-pdf-title="${esc(item.title)}">Se arket</button>`:''}${item.shape==='finish'?'<button type="button" class="pd-button is-quiet" data-pd-beginnings>Andre begyndelser</button>':''}<button type="button" class="pd-button is-quiet" data-pd-clear>Ryd</button>${item.ai?'<button type="button" class="pd-button is-quiet" data-pd-delete>Slet opgaven</button>':''}${saved?'<button type="button" class="pd-button is-quiet" data-pd-review-open>Se feedbacken igen</button>':''}<button type="button" class="pd-button" data-pd-feedback>Få feedback</button></div>`;
 return `<div class="pd-task">
  <div class="pd-task-left">
   <button type="button" class="pd-zoom" data-pd-zoom title="Vis billedet stort">${pdFigureHtml(item,{large:true})}</button>
   <header class="pd-task-head">${item.hides?'':`<h3>${esc(item.title)}</h3>`}<p class="pd-credit is-photo">${esc([item.place,item.credit].filter(Boolean).join(' · '))}${/^https:\/\/commons\.wikimedia\.org\//.test(item.source_url||'')?` · <a href="${esc(item.source_url)}" target="_blank" rel="noopener noreferrer">Se fotoet</a>`:''}</p></header>
   ${instruction?`<p class="pd-instruction">${esc(instruction)}</p>`:''}
   ${pdWordsHtml(item)}
   ${task.own?'<p class="pd-muted">Begyndelserne er forslag ud fra skemaerne; tegningen har ikke sit eget ark.</p>':''}
   <section class="pd-checks" aria-live="polite"><h4 class="pd-subhead">${item.exam?'Tjek dit svar':pdFocusOf(item)==='billede'?'Tjek med skemaet':'Tjek din tekst'}</h4><ul id="pdChecks"></ul></section>
  </div>
  <div class="pd-task-right">
   ${item.exam?'':typeof pdTaskRowHtml==='function'&&pdDemands()?pdTaskRowHtml(item):pdFocusRowHtml(pdFocusOf(item),'data-pd-focus')}
   ${reviewing?pdReviewHtml(item):writing}
   ${item.exam?`<div class="tk-picture-foot" id="trainingPictureFoot">${trainingPictureFootHtml(item)}</div>`:''}
   ${pdSchemeBoxHtml()}
   ${pdSideHtml(item)}
   ${reviewing||pdToolOut('phrases')?'':pdHelperHtml()}
  </div>
 </div>`;
}
// Ordbogen and Hjælp stand beside each other (19.12.2026, asked for), also in a narrow column: the one with an answer in it
// gets more of the width. One of them taken out as a pane leaves the whole width to the other.
function pdSideHtml(item){
 const boxes=[pdToolOut('dict')?'':pdDictBoxHtml(),pdToolOut('ask')?'':pdAskBoxHtml(item)].filter(Boolean);
 return boxes.length?`<div class="pd-side${boxes.length===1?' is-one':''}">${boxes.join('')}</div>`:'';
}
// The sheets beside the writing: a placement or an adjective pressed goes into the line being written. Ordbogen has its
// own box above them (pdDictBoxHtml), always open.
// The student's own groups beside the sheets (16.12.2026, asked for): "+" makes one, phrases are put in it with their Danish,
// pressed into the text as the sheets' are, and drilled under Øv. pdMemory().groups: [{id, name, items:[{es, da}]}].
const PD_GROUPS=12,PD_PHRASES=80;
function pdGroups(){const groups=pdMemory().groups;return Array.isArray(groups)?groups.filter(group=>group&&typeof group.id==='string'&&Array.isArray(group.items)):[]}
function pdGroupAdd(){
 const name=pdReviewText(pdState.adding).slice(0,40),groups=pdGroups();if(!name){toast('Skriv et navn til gruppen.');return}
 const same=groups.find(group=>pdFold(group.name)===pdFold(name));
 if(!same&&groups.length>=PD_GROUPS){toast(`Du kan have ${PD_GROUPS} grupper. Slet en først.`);return}
 const group=same||{id:'own-'+Date.now().toString(36),name,items:[]};
 if(!same)pdRemember({groups:[...groups,group]});
 pdState.adding=null;pdState.phrase={es:'',da:''};pdState.helper=group.id;pdPaint();$('#pdPhraseEs')?.focus?.({preventScroll:true});
}
function pdPhraseAdd(){
 const es=pdReviewText(pdState.phrase.es).slice(0,160),da=pdReviewText(pdState.phrase.da).slice(0,160),group=pdGroups().find(item=>item.id===pdState.helper);if(!group)return;
 if(!es||!da){toast('Skriv vendingen på både spansk og dansk.');$(es?'#pdPhraseDa':'#pdPhraseEs')?.focus?.();return}
 if(group.items.length>=PD_PHRASES){toast(`Der kan være ${PD_PHRASES} vendinger i en gruppe.`);return}
 const items=[...group.items.filter(item=>pdNorm(item.es)!==pdNorm(es)),{es,da}];
 pdRemember({groups:pdGroups().map(item=>item.id===group.id?{...item,items}:item)});
 pdState.phrase={es:'',da:''};pdPaint();$('#pdPhraseEs')?.focus?.({preventScroll:true});
}
function pdPhraseRemove(index){
 pdRemember({groups:pdGroups().map(group=>group.id===pdState.helper?{...group,items:group.items.filter((_,at)=>at!==index)}:group)});pdPaint();
}
async function pdGroupDelete(){
 const group=pdGroups().find(item=>item.id===pdState.helper);if(!group)return;
 if(group.items.length&&!await confirmDelete('Slet gruppen?',`„${group.name}“ og vendingerne i den bliver slettet.`,'Slet gruppen'))return;
 pdRemember({groups:pdGroups().filter(item=>item.id!==group.id)});if(pdState.drill?.id===group.id)pdState.drill=null;pdState.helper='places';pdPaint();
}
function pdGroupHtml(group){
 const rows=group.items.map((item,index)=>`<span class="pd-own"><button type="button" class="pd-insert" data-pd-insert="${esc(item.es)}"><span class="pd-es" lang="es">${esc(item.es)}</span><small>${esc(item.da)}</small></button><button type="button" class="pd-own-remove" data-pd-phrase-remove="${index}" title="Fjern" aria-label="Fjern ${esc(item.es)}">×</button></span>`).join('');
 return `${rows?`<div class="pd-insert-list">${rows}</div>`:''}<form class="pd-own-form" data-pd-phrase-form data-no-word-help><input id="pdPhraseEs" data-pd-phrase="es" lang="es" maxlength="160" autocomplete="off" spellcheck="false" aria-label="Spansk" placeholder="Spansk" value="${esc(pdState.phrase.es)}"><input id="pdPhraseDa" data-pd-phrase="da" lang="da" maxlength="160" autocomplete="off" aria-label="Dansk" placeholder="Dansk" value="${esc(pdState.phrase.da)}"><button type="submit" class="pd-button">Tilføj</button></form><div class="pd-own-tools">${group.items.length?`<button type="button" class="pd-link" data-pd-group-practise>Øv</button>`:''}<button type="button" class="pd-link" data-pd-group-delete>Slet gruppen</button></div>`;
}
function pdHelperHtml(){return `<section class="pd-helper${pdPanesFit()?' has-pull':''}">${pdPullHtml('phrases')}${pdHelperInnerHtml()}</section>`}
function pdHelperWordsHtml(adjectives){
 const words=pdFold(pdState.helperFilter).trim(),pairs=(adjectives?.pairs||[]).filter(([da,es])=>!words||pdFold(da+' '+es).includes(words));
 return `<div class="pd-insert-list">${pairs.map(([da,es])=>`<button type="button" class="pd-insert" data-pd-insert="${esc(pdAlternatives(es)[0]||es)}"><span class="pd-es">${esc(es)}</span><small>${esc(da)}</small></button>`).join('')}</div>`;
}
function pdHelperInnerHtml(){
 const places=pdSheet('placeringer'),start=pdSheet('start'),adjectives=pdSheet('adjektiver');
 const groups=pdGroups(),own=groups.find(group=>group.id===pdState.helper),tabs=[['places','Placeringer'],['start','Sådan starter du'],['adjectives','Adjektiver'],...groups.map(group=>[group.id,group.name])];
 if(pdState.helper.startsWith('own-')&&!own)pdState.helper='places';
 let body='';
 if(own)body=pdGroupHtml(own);
 else if(pdState.helper==='places'&&places){
  const rows=[...(places.rows||[]).flatMap(row=>[row,...(row.more||[])]).map(row=>({es:pdPlain(row.es2).split(/\s*\/\s*/)[0].replace(/\.+\*?$/,''),da:row.da2})),...(places.other?.rows||[]).filter(row=>!row.ex).map(row=>({es:pdPlain(row.es).split(/\s+[-–]\s+/)[0],da:row.da}))];
  body=`<div class="pd-insert-list">${rows.map(row=>`<button type="button" class="pd-insert" data-pd-insert="${esc(row.es.trim())}"><span class="pd-es">${esc(row.es.trim())}</span><small>${esc(row.da)}</small></button>`).join('')}</div>`;
 }else if(pdState.helper==='start'&&start){
  body=pdStartTable(start);
 }else if(adjectives){
  body=`<label class="pd-search"><span class="sr-only">Søg i adjektiverne</span><input type="search" data-pd-filter="helper" value="${esc(pdState.helperFilter)}" placeholder="Søg på dansk eller spansk" autocomplete="off" spellcheck="false"></label>${pdHelperWordsHtml(adjectives)}`;
 }
 return `<div class="pd-pills">${tabs.map(([id,label])=>`<button type="button" class="pd-pill" data-pd-helper="${id}" aria-pressed="${pdState.adding===null&&pdState.helper===id}">${esc(label)}</button>`).join('')}<button type="button" class="pd-pill is-plus" data-pd-group-new aria-expanded="${pdState.adding!==null}" title="Ny gruppe" aria-label="Ny gruppe">+</button></div>${pdState.adding!==null?`<form class="pd-own-form" data-pd-group-form data-no-word-help><input id="pdGroupName" maxlength="40" autocomplete="off" aria-label="Gruppens navn" placeholder="Gruppens navn" value="${esc(pdState.adding)}"><button type="submit" class="pd-button">Opret</button></form>`:body}`;
}
// Ordbogen beside the writing (5.12.2026): the same dictionary as in Træning (training.js, trainingTranslate). A word is
// looked up in Ordbogen.com with the student's own login, a sentence translated by the AI. Its own box under the
// buttons, always open (8.12.2026: as the fourth pill among the sheets it was not found), and below the writing, so an
// answer that arrives does not push the lines being written. Always in Spansk and outside
// any conversation (whatever is open in Træning): the answers are kept on the page's own desk, and only their list is
// drawn again when one arrives, so the description being written keeps its caret. open: the page is still shown; a
// translation or a login window waited on stops when it is left.
const pdDict={items:[],client:'pd'+Date.now().toString(36)+Math.random().toString(36).slice(2,12),text:'',get open(){return pdHere()}};
const pdDesk={state:pdDict,subject:'Spansk',session:'',paint:()=>pdPaintDict()};
function pdDictHtml(){
 return `<div class="pd-dict tr-dict-host" data-no-word-help><form class="pd-dict-form" data-pd-dict-form><label class="sr-only" for="pdDictInput">Ord</label><input type="search" id="pdDictInput" value="${esc(pdDict.text)}" maxlength="600" autocomplete="off" spellcheck="false" enterkeyhint="search"><button type="submit" class="pd-button">Slå op</button></form><div class="pd-dict-list" id="pdDictList" aria-live="polite">${pdDictItemsHtml()}</div></div>`;
}
function pdDictBoxHtml(){
 return `<section class="pd-helper pd-dict-box" aria-labelledby="pdDictTitle"><h4 class="pd-subhead" id="pdDictTitle">Ordbogen</h4>${pdPullHtml('dict')}${pdDictHtml()}</section>`;
}
function pdDictItemsHtml(){
 if(typeof trainingTranslateItemHtml!=='function')return '';
 const language=typeof trainingLanguage==='function'&&trainingLanguage('Spansk')||{name:'spansk',lang:'es'};
 return pdDict.items.map(item=>trainingTranslateItemHtml(item,language)).join('');
}
function pdPaintDict(){
 const list=$('#pdDictList');if(!list)return;
 const html=pdDictItemsHtml();if(list._html!==html){list.innerHTML=html;list._html=html}
}
// Ordbogen keeps nothing (11.12.2026): a click anywhere outside its box clears what was written and what was looked up.
// An answer still on its way stops (trainingTranslate sees it is gone). Caught before the click is handled, so a press
// inside the box that draws its list again (Vis mere) is still known to be inside.
function pdDictForget(){
 pdDict.items=[];pdDict.text='';
 const input=$('#pdDictInput');if(input)input.value='';
 pdPaintDict();
}
document.addEventListener('click',event=>{
 if(!pdHere()||!pdDict.items.length&&!pdDict.text.trim()&&!$('#pdDictInput')?.value)return;
 if(!event.target?.closest?.('.pd-dict-box'))pdDictForget();
},true);
// Hjælp beside the writing (14.12.2026, asked for): the student asks about their own description in their own words, a
// longer sentence to translate, a part of what they wrote explained, how to say a sentence so it fits the rest. The
// photo, the task, every field as it stands (the one written in last as current), what is marked in a field, the latest
// feedback's steps and the question before go along (training_translate.py, ASK_PROMPT). One question and its answer
// are shown, not a conversation; only the answer's own node is drawn again when it comes, so the writing keeps its caret.
// Kept while the photo is open, also through a click elsewhere (the answer is used while writing); another photo or
// leaving the page ends it.
const pdAsk={client:'pda'+Date.now().toString(36)+Math.random().toString(36).slice(2,12),picture:'',text:'',marked:'',turn:0,question:'',about:'',earlier:null,status:'',job:'',answer:'',error:''};
function pdAskReset(picture=''){
 if(pdAsk.status==='working'&&pdAsk.job)api('training-translate',{action:'cancel',client_id:pdAsk.client,id:pdAsk.job}).catch(()=>{});
 Object.assign(pdAsk,{picture,text:'',marked:'',turn:pdAsk.turn+1,question:'',about:'',earlier:null,status:'',job:'',answer:'',error:''});
}
function pdAskBoxHtml(item){return `<section class="pd-helper pd-ask-box" aria-labelledby="pdAskTitle"><h4 class="pd-subhead" id="pdAskTitle">Hjælp</h4>${pdPullHtml('ask')}${pdAskInnerHtml(item)}</section>`}
function pdAskInnerHtml(item){
 if(pdAsk.picture!==item.id)pdAskReset(item.id);
 return `<form class="pd-ask-form" data-pd-ask-form data-no-word-help><label class="sr-only" for="pdAskInput">Dit spørgsmål</label><textarea id="pdAskInput" rows="2" maxlength="2000" spellcheck="true" lang="da">${esc(pdAsk.text)}</textarea><button type="submit" class="pd-button">Spørg</button></form>${pdAskMarkedHtml()}<div class="pd-ask-answer" id="pdAskAnswer" aria-live="polite">${pdAskAnswerHtml()}</div>`;
}
function pdAskMarkedHtml(){return `<p class="pd-ask-marked" id="pdAskMarked"${pdAsk.marked?'':' hidden'}>Markeret: <span lang="es">${esc(pdAsk.marked)}</span></p>`}
function pdAskAnswerHtml(){
 if(!pdAsk.status)return '';
 const question=`<p class="pd-ask-question">${esc(pdAsk.question)}${pdAsk.about?` <span class="pd-ask-about" lang="es">om «${esc(pdAsk.about)}»</span>`:''}</p>`;
 if(pdAsk.status==='working')return `${question}<p class="pd-ask-text is-waiting">${pdThink(pdAsk.model)}<span>Tænker …</span></p><div class="pd-ask-tools"><button type="button" class="pd-link" data-pd-ask-stop>Stop</button></div>`;
 if(pdAsk.status==='error')return `${question}<p class="pd-ask-error" role="status">${esc(pdAsk.error)}</p><div class="pd-ask-tools"><button type="button" class="pd-link" data-pd-ask-again>Prøv igen</button><button type="button" class="pd-link" data-pd-ask-clear>Ryd</button></div>`;
 const text=typeof trainingMarkup==='function'?trainingMarkup(pdAsk.answer):`<p>${esc(pdAsk.answer)}</p>`;
 return `${question}<div class="pd-ask-text">${text}</div><div class="pd-ask-tools"><button type="button" class="pd-link" data-pd-ask-clear>Ryd</button></div>`;
}
function pdAskPaint(){
 const answer=$('#pdAskAnswer');if(answer){const html=pdAskAnswerHtml();if(answer._html!==html){answer.innerHTML=html;answer._html=html}}
 const marked=$('#pdAskMarked');if(marked)marked.outerHTML=pdAskMarkedHtml();
}
// What is marked in a field of the description goes along with the next question; a click that marks nothing ends it.
function pdAskMark(event){
 const field=event?.target;if(!field?.matches?.('textarea[data-pd-line]'))return;
 const start=field.selectionStart??0,end=field.selectionEnd??start,text=pdReviewText(String(field.value||'').slice(start,end)).slice(0,1500);
 if(text===pdAsk.marked)return;pdAsk.marked=text;pdAskPaint();
}
// A field's name as the page shows it: a starter's line by its number and start, a free sentence by its number of 5.
function pdAskLabel(item,field){
 const free=pdFreeIndex(field);if(free>=0)return `Egen sætning ${free+1} af ${pdFreeCount(item?.id)}`;
 const index=Number(field);return `Sætning ${index+1}: ${(item.task?.starters||[])[index]||''} …`;
}
async function pdAskSubmit(again=false){
 const item=pdPicture(pdState.picture);if(!item)return;
 const input=$('#pdAskInput'),question=again?pdAsk.question:String(input?input.value:pdAsk.text).trim();
 if(!question){toast('Skriv dit spørgsmål først.');return}
 const about=again?pdAsk.about:pdAsk.marked;
 const draft=pdDraft(item.id),{lines,fields}=pdReviewLines(item,draft),current=String(pdState.focus??pdFreeKey(pdFreeAt(item,draft)));
 const asked=lines.map((line,index)=>({label:pdAskLabel(item,fields[index]),starter:line.starter,text:line.text,...(String(fields[index])===current?{current:true}:{})}));
 const review=pdState.review?.picture===item.id&&pdState.review.status==='done'?pdState.review:pdReviewSaved(item.id);
 const walking=review&&review===pdState.review&&review.open?review.step:-1;
 const feedback=(review?.steps||[]).map((step,at)=>({kind:step.kind,title:step.title,quote:step.quote,explain:step.explain,...(at===walking?{open:true}:{})}));
 const earlier=!again&&pdAsk.status==='done'&&pdAsk.answer?{question:pdAsk.question,answer:pdAsk.answer}:(again?pdAsk.earlier:null)||null;
 if(pdAsk.status==='working'&&pdAsk.job)api('training-translate',{action:'cancel',client_id:pdAsk.client,id:pdAsk.job}).catch(()=>{});
 const turn=pdAsk.turn+1;
 Object.assign(pdAsk,{turn,question,about,earlier,status:'working',job:'',answer:'',error:'',text:again?pdAsk.text:'',marked:again?pdAsk.marked:''});
 if(input&&!again)input.value='';
 pdAskPaint();
 const stopped=()=>pdAsk.turn!==turn||pdAsk.picture!==item.id||!pdHere();
 try{
  let job=await api('training-translate',{action:'picture-ask',client_id:pdAsk.client,subject:'Spansk',picture:item.id,...(typeof pdTaskSent==='function'?pdTaskSent(item):{}),words:pdOwnWords(item.id),question,lines:asked,marked:about,feedback,...(earlier?{earlier}:{})},30000);
  while(job&&['queued','running'].includes(job.status)){
   pdAsk.job=job.id;if(job.model&&pdAsk.model!==job.model){pdAsk.model=job.model;pdAskPaint()}
   if(!stopped())await new Promise(resolve=>setTimeout(resolve,200));
   if(stopped()){api('training-translate',{action:'cancel',client_id:pdAsk.client,id:job.id}).catch(()=>{});return}
   job=await api('training-translate',{action:'status',client_id:pdAsk.client,id:job.id},15000);
  }
  if(stopped())return;
  if(job?.status==='done'&&job.help)Object.assign(pdAsk,{status:'done',answer:String(job.help),job:''});
  else Object.assign(pdAsk,{status:'error',job:'',error:job?.status==='cancelled'?'Hjælpen blev stoppet.':String(job?.error||'Hjælpen kunne ikke laves. Prøv igen.')});
 }catch(error){
  if(stopped())return;
  Object.assign(pdAsk,{status:'error',job:'',error:error.message||'Hjælpen kunne ikke laves. Prøv igen.'});
 }
 pdAskPaint();
}
function pdAskStop(){
 if(pdAsk.status==='working'&&pdAsk.job)api('training-translate',{action:'cancel',client_id:pdAsk.client,id:pdAsk.job}).catch(()=>{});
 Object.assign(pdAsk,{turn:pdAsk.turn+1,status:'error',job:'',error:'Hjælpen blev stoppet.'});pdAskPaint();
}
function pdAskClear(){Object.assign(pdAsk,{turn:pdAsk.turn+1,question:'',about:'',earlier:null,status:'',job:'',answer:'',error:''});pdAskPaint()}
function pdDictSubmit(){
 const input=$('#pdDictInput'),text=String(input?input.value:pdDict.text).trim();if(!text||typeof trainingTranslate!=='function'||typeof trainingTranslateTakes==='function'&&!trainingTranslateTakes(text,pdDesk))return;
 pdDict.text='';if(input)input.value='';
 trainingTranslate(text,null,{desk:pdDesk});
}
// A field to write in grows with what is written, so all of it can be seen (6.12.2026: the text in "Find selv på mere at
// fortælle!" went out of sight at the top while the student wrote on). It is never lower than its rows. A field that is
// not drawn yet (no height to measure) keeps its rows.
function pdFit(field){
 if(!field?.style)return;
 field.style.height='auto';if(!field.scrollHeight){field.style.height='';return}
 field.style.height=field.scrollHeight+Math.max(0,(field.offsetHeight||0)-(field.clientHeight||0))+'px';
}
function pdFitAll(root=$('#pdRoot')){for(const field of root?.querySelectorAll?.('textarea[data-pd-line],#pdSimilarAnswer')||[])pdFit(field)}
// A narrower or wider window wraps the lines anew.
if(typeof window!=='undefined')window.addEventListener?.('resize',()=>{if(pdState.tab==='pictures')pdFitAll()});
function pdInsert(text){
 const item=pdPicture(pdState.picture),shown=item?pdFreeAt(item,pdDraft(item.id)):0,root=$('#pdRoot');
 const field=root?.querySelector(`textarea[data-pd-line="${pdState.focus??pdFreeKey(shown)}"]`)||root?.querySelector(`textarea[data-pd-line="${pdFreeKey(shown)}"]`)||root?.querySelector('textarea[data-pd-line]')||root?.querySelector('#pdReviewTry');if(!field){toast('Gå tilbage til teksten for at sætte ordet ind.');return}
 const start=field.selectionStart??field.value.length,end=field.selectionEnd??start,before=field.value.slice(0,start),after=field.value.slice(end);
 const piece=(before&&!/\s$/.test(before)?' ':'')+text+(after&&/^\s/.test(after)?'':' ');
 field.value=before+piece+after;field.focus();field.selectionStart=field.selectionEnd=(before+piece).length;pdInput({target:field});
}

// Få feedback (8.12.2026, asked for: no chat in Træning, one thing at a time, and praise that says exactly what was
// good). The AI reads the description with the photo (training_translate.py, FEEDBACK_PROMPT), and the page goes
// through its steps one by one in place of the writing: something good first, then the text from start to end, each
// step with the student's own sentence and only its own words marked. Nothing is shown all at once. A fix is tried by
// the student first, checked here against the correction and the other right ways the AI gave; when it is right, it is
// put into the text. The feedback is kept per photo (pdMemory().reviews), so it can be seen again.
// pdState.review: {picture, status (working, done, error), job, error, summary, steps, lines, fields, step, tries, open}.
// lines are the lines as the AI read them, fields the draft's field of each (a starter's number, or "more"), tries what
// the student did at each fix: {given, result (right, accent, wrong), answer, shown, applied}.
const PD_REVIEW_KINDS={good:{label:'Det gjorde du godt',icon:'✓'},fix:{label:'Det kan du rette',icon:'!'},tip:{label:'Det kan du tilføje',icon:'<svg viewBox="0 0 12 12" width="10" height="10" aria-hidden="true"><path d="M6 2v8M2 6h8" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>'}};
const PD_REVIEW_PRAISE=['Rigtigt!','Præcis!','Flot, det er rigtigt!','Godt rettet!'];
const pdReviewClient='pdr'+Date.now().toString(36)+Math.random().toString(36).slice(2,12);
function pdReviewSaved(id){const saved=(pdMemory().reviews||{})[id];return saved&&Array.isArray(saved.steps)&&saved.steps.length&&Array.isArray(saved.lines)&&Array.isArray(saved.fields)?saved:null}
function pdReviewSave(review){
 if(review?.status!=='done'||review.scope||review.miss)return;
 const reviews={...(pdMemory().reviews||{})};delete reviews[review.picture]; // the newest last: the oldest go first (pdMemoryFit)
 reviews[review.picture]={summary:review.summary,steps:review.steps,settled:review.settled,...(typeof review.solves==='boolean'?{solves:review.solves}:{}),lines:review.lines,fields:review.fields,step:review.step,tries:review.tries,...(review.deep?{deep:review.deep}:{}),...(review.similar?{similar:review.similar}:{})};
 pdRemember({reviews});
}
function pdReviewShown(item){const review=pdState.review;return !!(review&&item&&review.picture===item.id&&review.open)}
// The lines as the AI reads them: each line's suggested start and what the student wrote in its field, on one line
// (as the server cleans them, so the places it gives back fit); empty fields are left out.
function pdReviewText(value){return String(value??'').normalize('NFC').replace(/\s+/g,' ').trim()}
// A line the student put right after an earlier feedback, unchanged since, goes as approved (see pdReviewApprove).
function pdReviewLines(item,draft){
 const lines=[],fields=[];
 const line=(field,starter,text,done=false)=>{const before=pdReviewText(draft.sure?.[field]||draft.approved?.[field]);lines.push({starter,text,...(done||draft.approved?.[field]===text?{approved:true}:before?{before}:{})});fields.push(field)};
 (item.task?.starters||[]).forEach((starter,index)=>{const text=pdReviewText(draft.lines[index]);if(text)line(index,starter,text)});
 draft.more.forEach((value,index)=>{const text=pdReviewText(value);if(text)line(pdFreeKey(index),'',text,pdFreeDone(draft,index))});
 return {lines,fields};
}
// Each line the feedback left settled, with every fix in it put in and the field as the feedback has it now, is kept as
// approved for its field. A fix the student wrote in their own words (tried.own) is not checked yet: its line is not.
function pdReviewApprove(review){
 const item=pdPicture(review?.picture);if(!item||review.status!=='done'||!Array.isArray(review.settled))return;
 const draft=pdDraft(item.id);let changed=false;
 review.fields.forEach((field,index)=>{
  if(review.settled[index]!==true||!review.steps.every((step,at)=>step.kind!=='fix'||step.line!==index+1||review.tries[at]?.applied&&!review.tries[at]?.own))return;
  const text=pdReviewText(pdFieldValue(draft,field));
  if(text&&text===pdReviewText(review.lines[index])&&(draft.approved[field]!==text||draft.sure&&draft.sure[field]!==text)){draft.approved[field]=text;pdSureSet(draft,field,text);changed=true}
 });
 if(changed)pdSaveDraft(item.id,draft);
}
function pdSureSet(draft,field,text){if(text)draft.sure={...(draft.sure||{}),[field]:text}}
// The sentences as a new feedback has them right are kept from now on, also before the fixes are put in.
function pdReviewSure(review){
 const item=pdPicture(review?.picture);if(!item||!Array.isArray(review.sure)||!review.sure.some(Boolean))return;
 const draft=pdDraft(item.id);review.fields.forEach((field,index)=>pdSureSet(draft,field,pdReviewText(review.sure[index])));pdSaveDraft(item.id,draft);
}
// Another of the AI's ways taken instead of its first: the sentence it has right follows.
function pdReviewWaySure(review,step,from,to){
 const item=pdPicture(review.picture),field=review.fields[step.line-1];if(!item||field===undefined||from===to)return;
 const draft=pdDraft(item.id),sure=draft.sure?.[field];if(!sure||!from)return;
 const at=sure.indexOf(from);if(at<0||sure.indexOf(from,at+1)>=0)return;
 pdSureSet(draft,field,sure.slice(0,at)+to+sure.slice(at+from.length));pdSaveDraft(item.id,draft);
}
// The thinking mark of the model at work: the job's own, until it is known the default from AI-indstillinger.
function pdThink(model=''){return typeof thinkDots==='function'?thinkDots(model||(typeof snapshot!=='undefined'?snapshot?.ai_model:'')||''):''}
const PD_LINE_MOST=1500;
async function pdFeedback(field=null){
 const item=pdPicture(pdState.picture);if(!item)return;
 const one=field!==null,scope=one?{scope:'sentence'}:{};
 if(pdState.review?.status==='working'&&pdState.review.picture===item.id&&(pdState.review.field??null)===field){pdState.review.open=true;pdPaint();return}
 let {lines,fields}=pdReviewLines(item,pdDraft(item.id));
 if(one){const at=fields.findIndex(value=>String(value)===field);lines=at<0?[]:[lines[at]];fields=at<0?[]:[fields[at]]}
 if(!lines.length){toast(one?'Skriv sætningen først.':'Skriv din beskrivelse først.');return}
 // The server reads so much of one field (MAX_FEEDBACK_LINE); more would be called right without having been read.
 if(lines.some(line=>line.text.length>PD_LINE_MOST)){toast('Der står for meget i ét felt til, at det hele kan blive læst. Del teksten op i flere sætninger.');return}
 pdReviewStop();
 // The sentence checked stays the one shown while its feedback is gone through, also when it is right at once.
 if(pdFreeIndex(field)>=0)pdState.freeAt[item.id]=pdFreeIndex(field);
 const review={picture:item.id,...scope,field,status:'working',job:'',error:'',summary:'',steps:[],settled:null,lines:lines.map(line=>line.text),fields,step:0,tries:{},open:true};
 await pdReviewRun(review,()=>api('training-translate',{action:'picture-feedback',client_id:pdReviewClient,subject:'Spansk',picture:item.id,...(typeof pdTaskSent==='function'?pdTaskSent(item):{}),words:pdOwnWords(item.id),lines,...scope},30000));
}
// A feedback asked for and waited for, whatever it is on: start() begins its job.
async function pdReviewRun(review,start){
 pdState.review=review;pdPaint();pdReviewScroll();
 // Asked after until it is done; a new feedback, Stop or going back to the text ends the wait, and the job with it.
 const stopped=()=>pdState.review!==review&&pdState.parked!==review||!review.open;
 try{
  let job=await start();
  while(job&&['queued','running'].includes(job.status)){
   review.job=job.id;if(job.model&&review.model!==job.model){review.model=job.model;const mark=$('#pdReview')?.querySelector?.('.pd-review-think');if(mark)mark.innerHTML=pdThink(review.model)}
   if(!stopped())await new Promise(resolve=>setTimeout(resolve,200));
   if(stopped()){api('training-translate',{action:'cancel',client_id:pdReviewClient,id:job.id}).catch(()=>{});return}
   job=await api('training-translate',{action:'status',client_id:pdReviewClient,id:job.id},15000);
  }
  if(stopped())return;
  if(job?.status==='done'&&Array.isArray(job.steps)&&job.steps.length){
   Object.assign(review,{status:'done',summary:String(job.summary||''),steps:job.steps,settled:Array.isArray(job.settled)?job.settled:null,...(typeof job.solves==='boolean'?{solves:job.solves}:{}),sure:Array.isArray(job.sure)?job.sure:null});
   pdReviewSure(review);if(!pdGuest(review.picture))pdMistakesKeep(review); // before the student puts a fix in: that changes the step's words and the line
  }else Object.assign(review,{status:'error',error:job?.status==='cancelled'?'Feedbacken blev stoppet.':String(job?.error||'Feedbacken kunne ikke laves. Prøv igen.')});
 }catch(error){
  if(stopped())return;
  Object.assign(review,{status:'error',error:error.message||'Feedbacken kunne ikke laves. Prøv igen.'});
 }
 pdReviewSave(review);pdFreeSettle(review);
 // Another photo, or another page of this one, has nothing of it to show, and there the student may be writing.
 if(pdReviewHere(review)&&(pdGuest(review.picture)||pdState.tab==='pictures'&&pdState.picture===review.picture))pdPaintOver();
}
// A feedback on its way is stopped (Stop, or back to the text before it came); one that came is only put away.
function pdReviewStop(){
 const review=pdState.review;if(!review)return;
 if(review.status==='working'){if(review.job)api('training-translate',{action:'cancel',client_id:pdReviewClient,id:review.job}).catch(()=>{});pdState.review=null}
 else review.open=false;
}
// Skriv det selv under "Det kan du tilføje" (14.12.2026, asked for): to the sentence's own field with the caret after the last
// word, so the student writes it there. The feedback of the whole text is put away first; it can be seen again.
function pdReviewAdd(){
 const review=pdState.review,item=pdPicture(pdState.picture),step=review?.steps?.[review.step];if(review?.status!=='done'||!item||!step)return;
 let key=review.scope?review.field:review.fields?.[step.line-1];
 if(key==='more'||key==null)key=pdFreeKey(pdFreeAt(item,pdDraft(item.id)));
 const free=pdFreeIndex(key);if(free>=0)pdState.freeAt[item.id]=free;
 pdState.focus=String(key);
 if(!review.scope){review.open=false;pdPaint()}
 const root=$('#pdRoot'),field=root?.querySelector(`textarea[data-pd-line="${pdState.focus}"]`)||root?.querySelector('textarea[data-pd-line]');if(!field)return;
 if(field.value&&!/\s$/.test(field.value)){field.value+=' ';pdInput({target:field})}
 field.focus({preventScroll:true});field.setSelectionRange(field.value.length,field.value.length);field.scrollIntoView({block:'center',behavior:'smooth'});
}
// The plus (16.12.2026, asked for: the AI writes the words, not only the student). At a tip it shows ready additions: the
// ones the feedback came with at once (each read in the whole sentence, step.options), then new ones from the AI. One
// pressed goes into the sentence, which is still right and needs no new check. At the task's words it has the AI suggest
// more words for the photo. One job at a time (training_translate.py, IDEAS_PROMPT); only its own slot is drawn again.
const pdIdeas={client:'pdi'+Date.now().toString(36)+Math.random().toString(36).slice(2,12),run:0,status:'',target:'',key:'',job:'',model:'',error:'',words:{picture:'',options:[]}};
function pdIdeasStop(){
 if(pdIdeas.status==='working'&&pdIdeas.job)api('training-translate',{action:'cancel',client_id:pdIdeas.client,id:pdIdeas.job}).catch(()=>{});
 Object.assign(pdIdeas,{run:pdIdeas.run+1,status:'',job:'',error:''});
}
async function pdIdeasAsk(target,key,body,done){
 pdIdeasStop();const run=pdIdeas.run,item=pdPicture(pdState.picture);if(!item)return;
 Object.assign(pdIdeas,{status:'working',target,key,model:''});pdIdeasPaint();
 const stopped=()=>pdIdeas.run!==run,gone=()=>!pdHere()||pdState.picture!==item.id;
 const {lines,fields}=pdReviewLines(item,pdDraft(item.id)),asked=lines.map((line,index)=>({label:pdAskLabel(item,fields[index]),starter:line.starter,text:line.text}));
 try{
  let job=await api('training-translate',{action:'picture-ideas',client_id:pdIdeas.client,picture:item.id,...(typeof pdTaskSent==='function'?pdTaskSent(item):{}),words:pdOwnWords(item.id),lines:asked,target,...body},30000);
  while(job&&['queued','running'].includes(job.status)){
   if(stopped()||gone()){api('training-translate',{action:'cancel',client_id:pdIdeas.client,id:job.id}).catch(()=>{});if(!stopped())pdIdeasStop();return}
   pdIdeas.job=job.id;if(job.model&&job.model!==pdIdeas.model){pdIdeas.model=job.model;pdIdeasPaint()}
   await new Promise(resolve=>setTimeout(resolve,200));
   if(!stopped())job=await api('training-translate',{action:'status',client_id:pdIdeas.client,id:job.id},15000);
  }
  if(stopped())return;
  if(job?.status==='done'&&Array.isArray(job.options)&&job.options.length){Object.assign(pdIdeas,{status:'',job:''});done(job.options)}
  else Object.assign(pdIdeas,{status:'error',job:'',error:String(job?.error||'Forslagene kunne ikke laves. Prøv igen.')});
 }catch(error){if(stopped())return;Object.assign(pdIdeas,{status:'error',job:'',error:error.message||'Forslagene kunne ikke laves. Prøv igen.'})}
 pdIdeasPaint();
}
function pdIdeasStateHtml(target,key){
 if(pdIdeas.target!==target||pdIdeas.key!==key)return '';
 if(pdIdeas.status==='working')return `<p class="pd-ideas-wait" role="status"><span class="pd-ideas-think">${pdThink(pdIdeas.model)}</span><span>Finder på forslag …</span><button type="button" class="pd-link" data-pd-ideas-stop>Stop</button></p>`;
 return pdIdeas.status==='error'?`<p class="pd-feedback is-wrong" role="alert">${esc(pdIdeas.error)}</p>`:'';
}
function pdIdeasPaint(){
 const words=$('#pdWordIdeas'),item=pdPicture(pdState.picture);if(words&&item)words.innerHTML=pdWordIdeasInner(item);
 const fresh=$('#pdFreshState');if(fresh&&item)fresh.innerHTML=pdIdeasStateHtml('fresh',item.id);
 const tip=$('#pdTipIdeas'),review=pdState.review,step=review?.steps?.[review.step];if(tip&&step?.kind==='tip')tip.innerHTML=pdTipIdeasInner(review,review.step);
}
function pdIdeaButton(option,attribute,index){return `<button type="button" class="pd-insert" ${attribute}="${index}">${option.old?`<del lang="es"><span class="sr-only">I stedet for: </span>${esc(option.old)}</del>`:''}<span class="pd-es" lang="es">${esc(option.old?option.new:option.words)}</span>${option.danish?`<small>${esc(option.danish)}</small>`:''}</button>`}
// Words for the photo, under the field the plus after the task's words opens.
function pdWordIdeasKnown(item){return [...(item.task?.verbs||[]),...(item.task?.glossary||[]).map(entry=>entry.es),...pdOwnWords(item.id)]}
function pdWordIdeasOpen(){
 const item=pdPicture(pdState.picture);if(!item)return;
 if(pdIdeas.words.picture!==item.id)pdIdeas.words={picture:item.id,options:[]};
 const known=new Set(pdWordIdeasKnown(item).map(pdFold));
 if(!pdIdeas.words.options.some(option=>!known.has(pdFold(option.words)))&&!(pdIdeas.status==='working'&&pdIdeas.key===item.id))pdWordIdeasMore();
}
function pdWordIdeasMore(){
 const item=pdPicture(pdState.picture);if(!item)return;
 const shown=pdIdeas.words.picture===item.id?pdIdeas.words.options.map(option=>option.words):[];
 pdIdeasAsk('words',item.id,{have:[...pdWordIdeasKnown(item),...shown]},options=>{pdIdeas.words={picture:item.id,options}});
}
function pdWordIdeasInner(item){
 const state=pdIdeasStateHtml('words',item.id),known=new Set(pdWordIdeasKnown(item).map(pdFold)),options=pdIdeas.words.picture===item.id?pdIdeas.words.options:[];
 const list=options.map((option,index)=>known.has(pdFold(option.words))?'':pdIdeaButton(option,'data-pd-word-idea',index)).join(''),working=pdIdeas.status==='working'&&pdIdeas.key===item.id;
 return `${list?`<div class="pd-insert-list">${list}</div>`:''}${state}${working?'':'<button type="button" class="pd-link" data-pd-word-ideas>Flere forslag</button>'}`;
}
function pdWordIdeaAdd(index){
 const item=pdPicture(pdState.picture),option=pdIdeas.words.options[index];if(!item||!option)return;
 const own=pdOwnWords(item.id),word=pdReviewText(option.words).slice(0,60);if(own.length>=PD_OWN_WORDS){toast(`Du kan tilføje ${PD_OWN_WORDS} ord til et billede.`);return}
 pdOwnWordsSave(item.id,[...own,word]);if(option.danish)pdRemember({wordsDanish:{...(pdMemory().wordsDanish||{}),[word]:option.danish}});pdPaint();
}
// A tip's additions; one that takes the place of words the student wrote shows them struck out. tries[step]: {open, options (asked for since), applied, answer}.
function pdTipOptions(review,index){return review.tries[index]?.options||review.steps[index]?.options||[]}
function pdTipKey(review,index){return review.picture+':'+(review.field??'')+':'+index}
function pdTipLine(review,step){return step.line||review.steps[review.step]?.options?.[0]?.line||review.lines.length}
function pdTipOpen(){
 const review=pdState.review,index=Number(review?.step)|0,step=review?.steps?.[index];if(review?.status!=='done'||step?.kind!=='tip')return;
 const tried=review.tries[index]||(review.tries[index]={});tried.open=true;pdReviewSave(review);pdPaint();
 if(tried.applied||!pdTipOptions(review,index).length)pdTipMore();
}
function pdTipMore(){
 const review=pdState.review,index=Number(review?.step)|0,step=review?.steps?.[index];if(review?.status!=='done'||step?.kind!=='tip')return;
 const line=pdTipLine(review,step),text=String(review.lines[line-1]||''),tried=review.tries[index]||(review.tries[index]={});tried.seen=[...(tried.seen||[]),...pdTipOptions(review,index).map(option=>option.words)].slice(-30);
 pdIdeasAsk('tip',pdTipKey(review,index),{text,tip:{title:step.title,quote:step.was??step.quote,explain:step.explain},have:tried.seen},options=>{
  Object.assign(tried,{options:options.map(option=>({...option,line})),applied:false});pdReviewSave(review);
 });
}
function pdTipIdeasInner(review,index){
 const tried=review.tries[index]||{},key=pdTipKey(review,index),working=pdIdeas.status==='working'&&pdIdeas.key===key;
 if(!tried.open)return `<div class="pd-actions"><button type="button" class="pd-button" data-pd-review-add>+ Vis forslag</button><button type="button" class="pd-button is-quiet" data-pd-review-self>Skriv det selv</button></div>`;
 const said=tried.applied?`<p class="pd-feedback is-right" role="status"><strong lang="es">${esc(tried.answer)}</strong> står nu i din tekst.</p>`:'';
 const list=tried.applied||working?'':pdTipOptions(review,index).map((option,at)=>pdIdeaButton(option,'data-pd-tip-idea',at)).join('');
 return `${said}${list?`<div class="pd-insert-list">${list}</div>`:''}${pdIdeasStateHtml('tip',key)}${working?'':'<div class="pd-actions"><button type="button" class="pd-link" data-pd-tip-more>Flere forslag</button><button type="button" class="pd-link" data-pd-review-self>Skriv det selv</button></div>'}`;
}
// The sentence with an addition in: where the words before it (or after it) stand, so it also fits before every fix is
// put in. {text, at} or null when the place is not there any more.
function pdIdeaPlace(text,option){
 const words=value=>String(value||'').split(' ').filter(Boolean),old=String(option.old||'');
 const edge=at=>at<=0||at>=text.length||!/[\p{L}\p{N}]/u.test(text[at-1])||!/[\p{L}\p{N}]/u.test(text[at]);
 const only=part=>{const at=text.indexOf(part);return at>=0&&text.indexOf(part,at+1)<0&&edge(at)&&edge(at+part.length)?at:-1};
 const put=(from,to)=>{const left=text.slice(0,from).trimEnd(),rest=text.slice(to).trimStart(),start=left?left.length+1:0;return {text:(left?left+' ':'')+option.new+(rest&&!/^[.,;:!?…]/.test(rest)?' ':'')+rest,at:start}};
 const before=words(option.before),after=words(option.after);
 for(let size=before.length;size>0;size--){
  const part=before.slice(-size).join(' '),at=only(old?part+' '+old:part);if(at<0)continue;
  return old?put(at+part.length+1,at+part.length+1+old.length):put(at+part.length,at+part.length);
 }
 for(let size=after.length;size>0;size--){
  const part=after.slice(0,size).join(' '),at=only(old?old+' '+part:part);if(at<0)continue;
  return put(at,at+old.length);
 }
 const at=old?only(old):-1;return at<0?null:put(at,at+old.length);
}
function pdTipPick(at){
 const review=pdState.review,index=Number(review?.step)|0,step=review?.steps?.[index],option=step?.kind==='tip'?pdTipOptions(review,index)[at]:null,item=pdPicture(review?.picture);if(!option||!item)return;
 const line=option.line||pdTipLine(review,step),field=review.fields[line-1],draft=pdDraft(item.id);if(field===undefined||field==='more')return;
 const text=pdReviewText(pdFieldValue(draft,field)),placed=pdIdeaPlace(text,option);
 if(!placed){toast('Sætningen er ændret siden. Tryk Flere forslag.');return}
 const right=draft.approved[field]===text||pdReviewText(draft.sure?.[field])===text,sure=right?placed:pdIdeaPlace(pdReviewText(draft.sure?.[field]),option);
 pdFieldSet(draft,field,placed.text);
 // The addition was read in the whole sentence: one that was right is right with it in, and is not checked again.
 if(sure)pdSureSet(draft,field,sure.text);if(right)draft.approved[field]=placed.text;
 const free=pdFreeIndex(field);if(right&&free>=0)draft.done[free]=placed.text;
 pdSaveDraft(item.id,draft);
 const delta=placed.text.length-text.length;review.lines[line-1]=placed.text;
 review.steps.forEach((other,number)=>{if(number!==index&&other.line===line&&other.at>=placed.at)other.at+=delta});
 step.was=step.was??step.quote;Object.assign(step,{line,at:placed.at,quote:option.new});
 const tried=review.tries[index]||{};
 review.tries[index]={...tried,open:true,applied:true,answer:option.words,seen:[...(tried.seen||[]),...pdTipOptions(review,index).map(one=>one.words)].slice(-30),options:[]};
 pdReviewSave(review);pdFreeSettle(review);pdPaint();
}
function pdReviewOpen(item){
 const saved=pdReviewSaved(item.id);if(!saved)return;
 pdState.review={picture:item.id,status:'done',job:'',error:'',summary:String(saved.summary||''),steps:saved.steps,settled:Array.isArray(saved.settled)?saved.settled:null,...(typeof saved.solves==='boolean'?{solves:saved.solves}:{}),lines:saved.lines,fields:saved.fields,step:Math.max(0,Math.min(saved.steps.length,Number(saved.step)|0)),tries:saved.tries&&typeof saved.tries==='object'?saved.tries:{},deep:saved.deep&&typeof saved.deep==='object'?saved.deep:{},similar:saved.similar&&typeof saved.similar==='object'?saved.similar:{},open:true};
}
// The feedback in sight when it opens or goes on a step, with the least movement (16.12.2026: the page must not spring
// about). Low on the page it comes up only so far that the sentence it is about still stands over it; out at the top,
// its beginning comes back. Else nothing moves.
function pdReviewScroll(){
 const node=$('#pdReview');if(!node?.getBoundingClientRect)return;
 const top=node.getBoundingClientRect().top,height=typeof window!=='undefined'&&window.innerHeight||800;
 const move=top<0?null:top>height*.6?top-height*.45:0;if(move===null)node.scrollIntoView?.({block:'start',behavior:'smooth'});else if(move)pdScroller(node).scrollBy?.({top:move,behavior:'smooth'});
}
function pdReviewInline(text){return typeof trainingInlineMarkup==='function'?trainingInlineMarkup(text):esc(text)}
// Where in the description a step is: under which start, or which of the free sentences ("more" is the free part as one
// text, in a feedback kept from before the boxes).
function pdReviewWhere(item,field){
 const free=pdFreeIndex(field);if(free>=0)return `Din egen sætning ${free+1}`;
 if(field==='more')return item.task?.ending?pdPlain(item.task.ending).replace(/[!.:]+$/,''):'Din egen del';
 if(item.task?.labels?.[field])return item.task.labels[field];
 const starter=item.task?.starters?.[field];return starter?`${starter} …`:'';
}
// In a sentence, keep earlier green spans visible. Skipped fixes and unchecked rewrites stay separate.
function pdReviewSentence(review,step){
 const text=String(review.lines[step.line-1]||'');if(!text)return '';
 const quote=String(step.quote||''),at=quote?(text.slice(step.at,step.at+quote.length)===quote?step.at:text.indexOf(quote)):-1;
 if(at<0)return `<p class="pd-review-sentence" lang="es">${esc(text)}</p>`;
 const index=review.steps.indexOf(step);
 let cursor=0,html='';
 function mark(start,words,kind){
  html+=esc(text.slice(cursor,start))+'<mark class="pd-review-mark is-'+esc(kind)+'">'+esc(words)+'</mark>';
  cursor=start+words.length;
 }
 if(review.scope)review.steps.slice(0,index).forEach((prev,i)=>{
  if(prev.line!==step.line||!prev.quote||prev.at<cursor||prev.at+prev.quote.length>at||!text.startsWith(prev.quote,prev.at))return;
  if(prev.kind==='good')mark(prev.at,prev.quote,'good');
  else if(prev.kind==='tip'&&review.tries[i]?.applied)mark(prev.at,prev.quote,'fixed');
  else if(prev.kind==='fix'&&review.tries[i]?.applied)mark(prev.at,prev.quote,review.tries[i].own?'own':'fixed');
 });
 const tried=step.kind==='good'?null:review.tries[index];
 mark(at,quote,tried?.applied?(tried.own?'own':'fixed'):step.kind);
 return `<p class="pd-review-sentence" lang="es">${html}${esc(text.slice(cursor))}</p>`;
}
// A try at a fix: right when it is the correction or one of the other right ways (capitals, the dots after it and the
// marks around it do not count); right but for an accent counts too, with the accent shown. The answer is the AI's own
// form of what the student wrote, so it can go into the text as it should stand. The field begins with the student's
// own words: those unchanged are never right ("same"), and a correction of only a capital, an accent or the marks
// around the words (en el Centro → en el centro) must be written exactly. Anything else is not the correction the
// page has ("wrong"), which may still be right in another way: the page says so, not that it is wrong.
function pdReviewCheck(step,given){
 const value=pdNorm(given),original=String(step.was||step.quote||'');if(!value)return {empty:true};
 if(String(given).trim()===original.trim())return {result:'same'};
 const answers=[step.right,...(step.accept||[])].filter(Boolean);
 if(answers.some(answer=>pdFold(pdNorm(answer))===pdFold(pdNorm(original)))){
  const exact=answers.find(answer=>answer.trim()===String(given).trim());return exact?{result:'right',answer:exact}:{result:'wrong'};
 }
 const exact=answers.find(answer=>pdNorm(answer)===value);if(exact)return {result:'right',answer:exact};
 const folded=answers.find(answer=>pdFold(pdNorm(answer))===pdFold(value));if(folded)return {result:'accent',answer:folded};
 return {result:'wrong'};
}
// The fix put into the draft where the words stand; false when the field no longer has them in one place. The
// feedback's own copy of the line follows, so the marks after it in the line stay on their words. A feedback kept from
// before the free part was 5 boxes names it "more": the fix goes into the one box that has the words.
function pdReviewApply(review,index,words){
 const step=review.steps[index],item=pdPicture(review.picture);if(!item||!step?.quote||!words)return false;
 let field=review.fields[step.line-1];if(field===undefined)return false;
 const draft=pdDraft(item.id),line=String(review.lines[step.line-1]||'');
 if(field==='more'){const boxes=draft.more.flatMap((value,box)=>value.includes(step.quote)?[box]:[]);if(boxes.length!==1)return false;field=pdFreeKey(boxes[0])}
 const value=pdFieldValue(draft,field);
 const lead=value.length-value.trimStart().length;
 let at=pdReviewText(value)===line&&value.slice(lead+step.at,lead+step.at+step.quote.length)===step.quote?lead+step.at:-1;
 if(at<0){const found=value.indexOf(step.quote);if(found<0||value.indexOf(step.quote,found+1)>=0)return false;at=found}
 const next=value.slice(0,at)+words+value.slice(at+step.quote.length);
 pdFieldSet(draft,field,next);
 pdSaveDraft(item.id,draft);
 const inLine=line.slice(step.at,step.at+step.quote.length)===step.quote?step.at:line.indexOf(step.quote);
 if(inLine>=0){
  const delta=words.length-step.quote.length;review.lines[step.line-1]=line.slice(0,inLine)+words+line.slice(inLine+step.quote.length);
  review.steps.forEach((other,number)=>{if(number!==index&&other.line===step.line&&other.at>inLine)other.at+=delta});step.at=inLine;
 }
 step.was=step.was||step.quote;step.quote=words;
 return true;
}
function pdReviewAgain(review,label){return review.scope?`<button type="button" class="pd-button" data-pd-line-feedback="${esc(review.field)}">${label==='Prøv igen'?label:'Tjek igen'}</button>`:`<button type="button" class="pd-button" data-pd-feedback>${label}</button>`}
function pdReviewHtml(item){
 const review=pdState.review,one=!!review.scope,guest=pdGuest(review.picture),close=`<button type="button" class="pd-link" data-pd-review-close>${one?'Luk':'← Tilbage til teksten'}</button>`;
 const head=extra=>`<header class="pd-review-head"><h3>${one?'Feedback på sætningen':'Feedback'}</h3>${extra||''}${close}</header>`,cls=`pd-review${one?' is-sentence':''}`;
 if(review.status==='working')return `<section class="${cls}" id="pdReview" aria-busy="true">${head()}<div class="pd-review-wait" role="status"><span class="pd-review-think">${pdThink(review.model)}</span><div><p><strong>${guest?'Læser det, du har skrevet …':one?'Læser sætningen og ser på billedet …':'Læser din beskrivelse og ser på billedet …'}</strong></p><p class="pd-muted">Du får det, du gjorde godt, og det, du kan rette, én ting ad gangen.</p></div></div><div class="pd-review-nav"><button type="button" class="pd-button is-quiet" data-pd-review-stop>Stop</button></div></section>`;
 if(review.status==='error')return `<section class="${cls}" id="pdReview">${head()}<p class="pd-feedback is-wrong" role="alert">${esc(review.error)}</p><div class="pd-review-nav">${pdReviewAgain(review,'Prøv igen')}</div></section>`;
 const steps=review.steps,index=Math.max(0,Math.min(steps.length,Number(review.step)|0)),end=index>=steps.length;
 const dots=`<div class="pd-review-dots" aria-hidden="true">${steps.map((step,at)=>`<i class="is-${esc(step.kind)}${at===index?' is-now':at<index?' is-done':''}"></i>`).join('')}</div>`;
 const count=`<span class="pd-review-count">${end?'Færdig':`${index+1} af ${steps.length}`}</span>`;
 return `<section class="${cls}" id="pdReview" aria-label="Feedback">${head(count)}${dots}${index===0&&review.summary?`<p class="pd-review-summary">${esc(review.summary)}</p>`:''}${end?pdReviewEndHtml(review,index):pdReviewStepHtml(item,review,index)}</section>`;
}
function pdReviewNav(index,last,extra=''){
 return `<div class="pd-review-nav">${index>0?`<button type="button" class="pd-button is-quiet" data-pd-review-step="${index-1}">Forrige</button>`:''}${extra}<button type="button" class="pd-button" data-pd-review-step="${index+1}">${last?'Videre':'Næste'}</button></div>`;
}
function pdReviewStepHtml(item,review,index){
 const step=review.steps[index],kind=PD_REVIEW_KINDS[step.kind]||PD_REVIEW_KINDS.tip,tried=review.tries[index]||{};
 const where=step.line&&!review.scope?pdReviewWhere(item,review.fields[step.line-1]):'';
 let work='';
 if(step.kind==='fix'){
  const fix=`<p class="pd-review-fix"><del><span class="sr-only">Du skrev: </span>${esc(step.was||step.quote)}</del><span aria-hidden="true">→</span><ins><span class="sr-only">Rigtigt: </span>${esc(tried.answer||step.right)}</ins></p>`;
  const done=tried.applied?'<span>Det står nu i din tekst.</span>':'<span>Ret det selv i teksten: ordene står ikke længere sådan der.</span>';
  // The student need not take the AI's words (13.12.2026, asked for): from any state of a fix they can write it their
  // own way instead, and their words go into the text as they are, to be checked with the sentence the next time.
  const mine='<div class="pd-actions"><button type="button" class="pd-link" data-pd-review-mine>Skriv det på din egen måde</button></div>';
  // The other right ways came with the feedback and fit the whole sentence: one pressed stands in the text at once.
  const now=tried.answer||step.right,others=[step.right,...(step.accept||[])].filter((way,at,all)=>way&&way!==now&&all.indexOf(way)===at);
  const ways=others.length?`<div class="pd-review-ways"><span>Du kan også skrive:</span>${others.map(way=>`<button type="button" class="pd-chip" lang="es" data-pd-review-way="${esc(way)}">${esc(way)}</button>`).join('')}</div>`:'';
  if(tried.result==='right'||tried.result==='accent'){
   const praise=PD_REVIEW_PRAISE[review.steps.slice(0,index).filter((other,at)=>other.kind==='fix'&&['right','accent'].includes(review.tries[at]?.result)).length%PD_REVIEW_PRAISE.length];
   work=`${fix}<p class="pd-feedback is-right" role="status"><strong>${praise}</strong> ${tried.result==='accent'?`Husk accenten: <strong lang="es">${esc(tried.answer)}</strong>. `:''}${done}</p>${ways}${mine}`;
  }else if(tried.own){
   const later=review.scope?'Tjek sætningen igen, når du er igennem, så ser jeg på dem.':'Få ny feedback, når du er igennem, så ser jeg på dem.';
   work=`<p class="pd-review-fix"><del><span class="sr-only">Du skrev: </span>${esc(step.was||step.quote)}</del><span aria-hidden="true">→</span><ins class="is-own"><span class="sr-only">Dine ord: </span>${esc(tried.answer)}</ins></p><p class="pd-feedback is-own" role="status">${tried.applied?`<span>Dine egne ord står nu i din tekst. ${later}</span>`:done}</p>${mine}`;
  }else if(tried.shown){
   work=`${fix}${ways}${tried.applied?`<p class="pd-feedback is-right" role="status">${done}</p>${mine}`:'<div class="pd-actions"><button type="button" class="pd-button is-quiet" data-pd-review-apply>Ret det i min tekst</button><button type="button" class="pd-button is-quiet" data-pd-review-mine>Skriv det på din egen måde</button></div>'}`;
  }else{
   work=`<form class="pd-review-try" data-pd-review-try data-no-word-help><label for="pdReviewTry">${tried.mine?'Skriv det på din egen måde':'Prøv selv: skriv ordene rigtigt'}</label><div class="pd-review-row"><input id="pdReviewTry" type="text" lang="es" value="${esc(tried.given??step.quote)}" autocomplete="off" spellcheck="false" autocapitalize="off"><button type="submit" class="pd-button">Tjek</button><button type="button" class="pd-button is-quiet" data-pd-review-own>Brug mine ord</button><button type="button" class="pd-button is-quiet" data-pd-review-show>Vis rettelsen</button></div>${tried.result==='same'?'<p class="pd-feedback is-wrong" role="status">Det er de ord, du skrev. Ret dem i feltet, eller tryk Vis rettelsen.</p>':tried.result==='wrong'?'<p class="pd-feedback is-wrong" role="status">Det er ikke den rettelse, jeg har. Prøv igen, eller tryk Vis rettelsen for at se den. Vil du sige det på din egen måde, så tryk Brug mine ord.</p>':''}</form>`;
  }
 }
 if(step.kind==='tip'&&pdGuest(review.picture))work='<div class="pd-actions"><button type="button" class="pd-button" data-pd-review-self>Skriv det selv</button></div>';
 else if(step.kind==='tip')work=`<div class="pd-ideas" id="pdTipIdeas">${pdTipIdeasInner(review,index)}</div>`;
 return `<article class="pd-review-step is-${esc(step.kind)}"><p class="pd-review-kind">${step.kind==='tip'&&!pdGuest(review.picture)?`<button type="button" class="pd-review-icon" data-pd-review-add title="Få forslag" aria-label="Få forslag">${kind.icon}</button>`:`<span class="pd-review-icon" aria-hidden="true">${kind.icon}</span>`}<span>${step.unclear?'Det er ikke klart endnu':kind.label}</span>${where?`<small>${esc(where)}</small>`:''}</p><h4>${esc(step.title)}</h4>${pdReviewSentence(review,step)}${step.explain?`<p class="pd-review-explain">${pdReviewInline(step.explain)}</p>`:''}<div class="pd-deep" id="pdDeep" aria-live="polite">${pdDeepInner(review,index)}</div>${work}<div class="pd-similar" id="pdSimilar">${pdSimilarInner(review,index)}</div></article>${pdReviewNav(index,index===review.steps.length-1)}`;
}
// Forklar fejlen grundigt (19.12.2026, asked for): under a step's short explanation a button has the AI explain that one
// place thoroughly: why the words are wrong (or right), the rule behind it, examples and what to remember
// (training_translate.py, DEEP_PROMPT). In the step itself, not a chat. A fix the student has not tried yet (seen false)
// is explained without writing the corrected words. One job at a time; another step or closing the feedback stops it.
// Only its own slot is drawn when it comes. Kept with the feedback: review.deep {step: {why, rule, examples, remember, open}}.
const PD_DEEP_LABELS={good:'Forklar, hvorfor det er rigtigt',fix:'Forklar fejlen grundigt',tip:'Forklar det grundigt'};
const pdDeep={client:'pde'+Date.now().toString(36)+Math.random().toString(36).slice(2,12),run:0,status:'',key:'',job:'',model:'',error:''};
function pdDeepStop(){
 if(pdDeep.status==='working'&&pdDeep.job)api('training-translate',{action:'cancel',client_id:pdDeep.client,id:pdDeep.job}).catch(()=>{});
 Object.assign(pdDeep,{run:pdDeep.run+1,status:'',key:'',job:'',error:''});
}
// The line as the student wrote it, also after this step's fix was put in: what is explained is what they wrote.
function pdDeepLine(review,step){
 const text=String(review.lines[step.line-1]||''),quote=String(step.quote||'');
 return step.was&&quote&&text.slice(step.at,step.at+quote.length)===quote?text.slice(0,step.at)+step.was+text.slice(step.at+quote.length):text;
}
async function pdDeepAsk(){
 const review=pdState.review,index=Number(review?.step)|0,step=review?.steps?.[index],item=pdPicture(review?.picture);if(review?.status!=='done'||!step||!item)return;
 const deep=review.deep||(review.deep={}),kept=deep[index];
 if(kept){kept.open=!kept.open;pdReviewSave(review);pdDeepPaint();return}
 pdDeepStop();const run=pdDeep.run,key=pdTipKey(review,index),tried=review.tries[index]||{};
 Object.assign(pdDeep,{status:'working',key,model:''});pdDeepPaint();
 const field=review.fields[step.line-1],starter=field===undefined||field==='more'||pdFreeIndex(field)>=0?'':item.task?.starters?.[Number(field)]||'';
 const stopped=()=>pdDeep.run!==run,gone=()=>!pdReviewHere(review)||pdState.review!==review||!review.open||(Number(review.step)|0)!==index,guest=pdGuest(review.picture);
 try{
  let job=await api('training-translate',{...(guest?{action:'written-ask',client_id:pdDeep.client,...guest.about()}:{action:'picture-ask',client_id:pdDeep.client,picture:item.id,...(typeof pdTaskSent==='function'?pdTaskSent(item):{}),words:pdOwnWords(item.id)}),
   step:{kind:step.kind,title:step.title,quote:step.was||step.quote||'',right:step.kind==='fix'?tried.answer&&!tried.own?tried.answer:step.right:'',explain:step.explain,starter,text:pdDeepLine(review,step),
    seen:step.kind!=='fix'||['right','accent'].includes(tried.result)||!!tried.shown}},30000);
  while(job&&['queued','running'].includes(job.status)){
   if(stopped()||gone()){api('training-translate',{action:'cancel',client_id:pdDeep.client,id:job.id}).catch(()=>{});if(!stopped())pdDeepStop();return}
   pdDeep.job=job.id;if(job.model&&job.model!==pdDeep.model){pdDeep.model=job.model;pdDeepPaint()}
   await new Promise(resolve=>setTimeout(resolve,200));
   if(!stopped())job=await api('training-translate',{action:'status',client_id:pdDeep.client,id:job.id},15000);
  }
  if(stopped())return;
  if(job?.status==='done'&&job.why){
   deep[index]={why:String(job.why),rule:String(job.help||''),examples:Array.isArray(job.examples)?job.examples:[],remember:String(job.remember||''),open:true};
   Object.assign(pdDeep,{status:'',key:'',job:''});pdReviewSave(review);
  }else Object.assign(pdDeep,{status:'error',job:'',error:String(job?.error||'Forklaringen kunne ikke laves. Prøv igen.')});
 }catch(error){if(stopped())return;Object.assign(pdDeep,{status:'error',job:'',error:error.message||'Forklaringen kunne ikke laves. Prøv igen.'})}
 pdDeepPaint();
}
function pdDeepInner(review,index){
 const step=review.steps[index],kept=review.deep?.[index],mine=pdDeep.key===pdTipKey(review,index),label=PD_DEEP_LABELS[step.kind]||PD_DEEP_LABELS.tip;
 if(!kept&&mine&&pdDeep.status==='working')return `<p class="pd-ideas-wait" role="status"><span class="pd-ideas-think">${pdThink(pdDeep.model)}</span><span>Skriver en grundig forklaring …</span><button type="button" class="pd-link" data-pd-deep-stop>Stop</button></p>`;
 const button=`<button type="button" class="pd-button is-quiet pd-deep-button" data-pd-deep${kept?` aria-expanded="${!!kept.open}"`:''}>${kept?.open?'Skjul forklaringen':label}</button>`;
 if(!kept)return button+(mine&&pdDeep.status==='error'?`<p class="pd-feedback is-wrong" role="alert">${esc(pdDeep.error)}</p>`:'');
 return kept.open?button+pdDeepCard(kept,step.kind):button;
}
// The parts of a thorough explanation, under a step and under the answer to a similar sentence.
function pdDeepCard(kept,kind){
 const copy=text=>typeof trainingMarkup==='function'?trainingMarkup(text):`<p>${esc(text)}</p>`,part=(title,body)=>body?`<section><h5>${title}</h5>${body}</section>`:'';
 const examples=(kept.examples||[]).map(one=>`<li><span class="pd-es" lang="es">${pdReviewInline(one.foreign)}</span><span class="pd-da">${esc(one.danish)}</span></li>`).join('');
 return `<div class="pd-deep-card">${part(kind==='good'?'Derfor er det rigtigt':kind==='fix'?'Derfor er det forkert':'Det mangler',copy(kept.why))}${part('Reglen',kept.rule?copy(kept.rule):'')}${part('Eksempler',examples?`<ul class="pd-deep-examples">${examples}</ul>`:'')}${kept.remember?`<p class="pd-deep-remember"><strong>Husk:</strong> ${pdReviewInline(kept.remember)}</p>`:''}</div>`;
}
function pdDeepPaint(){const slot=$('#pdDeep'),review=pdState.review,index=Number(review?.step)|0;if(slot&&review?.status==='done'&&review.steps[index])slot.innerHTML=pdDeepInner(review,index)}
// Prøv en lignende sætning (22.12.2026, asked for): at a step whose words now stand right in the text, a new Danish
// sentence with the same grammar to put into Spanish, made from that step (similar_sentence.py). It has its own field in
// the step, so the description is never touched. A try that is not right gets a hint and nothing else; from the second
// one the hint is more concrete and Vis svar is there. The right sentence and the explanation are drawn only when it has
// been pressed. Kept with the feedback: review.similar {step: {pattern, danish, solution, given (the field), answer (the
// last one checked), wrong (how many were not right), hint, right, praise, note, corrected, shown: {solution, answer,
// hint}, deep, seen (the sentences given before)}}. One job at a time; another step or closing the feedback stops it.
const pdSimilar={client:'pds'+Date.now().toString(36)+Math.random().toString(36).slice(2,12),run:0,status:'',doing:'',key:'',job:'',model:'',error:''};
const PD_SIMILAR_WAITS={make:'Finder på en sætning …',check:'Læser dit svar …',explain:'Skriver forklaringen …'};
function pdSimilarStop(){
 if(pdSimilar.status==='working'&&pdSimilar.job)api('training-translate',{action:'cancel',client_id:pdSimilar.client,id:pdSimilar.job}).catch(()=>{});
 Object.assign(pdSimilar,{run:pdSimilar.run+1,status:'',doing:'',key:'',job:'',error:''});
}
// The step's words are right in the text: its fix is put in, or it is something good in a line with no fix left. Words
// the student wrote their own way are not checked yet. Only on the photos, not in Træning's own exercises.
function pdSimilarReady(review,index){
 const step=review.steps[index],put=at=>!!review.tries[at]?.applied&&!review.tries[at]?.own;if(!step?.line||pdGuest(review.picture))return false;
 return step.kind==='fix'?put(index):step.kind==='good'&&review.steps.every((other,at)=>other.kind!=='fix'||other.line!==step.line||put(at));
}
// Waiting for something on this step that must come first; an explanation on its way may be put aside for a new try.
function pdSimilarBusy({review,index}){return pdSimilar.status==='working'&&pdSimilar.doing!=='explain'&&pdSimilar.key===pdTipKey(review,index)}
function pdSimilarNow(){
 const review=pdState.review,index=Number(review?.step)|0;if(review?.status!=='done'||!review.steps[index]||!pdSimilarReady(review,index))return null;
 return {review,index,step:review.steps[index],kept:review.similar?.[index]||null};
}
async function pdSimilarJob({review,index},doing,body,done){
 pdSimilarStop();const run=pdSimilar.run;Object.assign(pdSimilar,{status:'working',doing,key:pdTipKey(review,index),model:''});pdSimilarPaint();
 const stopped=()=>pdSimilar.run!==run,gone=()=>!pdReviewHere(review)||pdState.review!==review||!review.open||(Number(review.step)|0)!==index,failed='Det lykkedes ikke. Prøv igen.';
 try{
  let job=await api('training-translate',{client_id:pdSimilar.client,...body},30000);
  while(job&&['queued','running'].includes(job.status)){
   if(stopped()||gone()){api('training-translate',{action:'cancel',client_id:pdSimilar.client,id:job.id}).catch(()=>{});if(!stopped())pdSimilarStop();return}
   pdSimilar.job=job.id;if(job.model&&job.model!==pdSimilar.model){pdSimilar.model=job.model;const mark=$('#pdSimilar')?.querySelector?.('.pd-ideas-think');if(mark)mark.innerHTML=pdThink(job.model)}
   await new Promise(resolve=>setTimeout(resolve,200));
   if(!stopped())job=await api('training-translate',{action:'status',client_id:pdSimilar.client,id:job.id},15000);
  }
  if(stopped())return;
  if(job?.status!=='done')throw new Error(String(job?.error||failed));
  Object.assign(pdSimilar,{status:'',doing:'',key:'',job:''});done(job);pdReviewSave(review);
 }catch(error){if(stopped())return;Object.assign(pdSimilar,{status:'error',job:'',error:error.message||failed})}
 if(!gone())pdSimilarPaint(doing!=='explain');
}
function pdSimilarMake(){
 const now=pdSimilarNow();if(!now||pdSimilarBusy(now))return;
 const {review,index,step,kept}=now,item=pdPicture(review.picture),field=review.fields[step.line-1],line=String(review.lines[step.line-1]||'');if(!item)return;
 const starter=field==='more'||pdFreeIndex(field)>=0?'':item.task?.starters?.[Number(field)]||'',seen=[...(kept?.seen||[]),...(kept?[kept.danish]:[])].slice(-12);
 pdSimilarJob(now,'make',{action:'picture-similar',sentence:starter?pdSentence(starter,line):line,avoid:seen,
  step:{kind:step.kind,title:step.title,explain:step.explain,words:step.quote,...(step.kind==='fix'?{was:step.was||step.quote}:{})}},
  job=>{(review.similar||(review.similar={}))[index]={pattern:String(job.pattern||''),danish:String(job.danish),solution:String(job.solution),given:'',answer:'',wrong:0,hint:'',seen}});
}
function pdSimilarCheck(){
 const now=pdSimilarNow(),kept=now?.kept;if(!kept||kept.right||pdSimilarBusy(now))return;
 const text=pdReviewText($('#pdSimilarAnswer')?.value??kept.given);if(!text){toast('Skriv sætningen på spansk først.');return}
 kept.given=text;
 pdSimilarJob(now,'check',{action:'picture-similar-check',pattern:kept.pattern,danish:kept.danish,solution:kept.solution,text,attempt:kept.wrong+1,...(kept.wrong?{earlier:{text:kept.answer,hint:kept.hint}}:{})},job=>{
  kept.answer=text;
  if(job.right===true)Object.assign(kept,{right:true,hint:'',praise:String(job.praise||''),note:String(job.note||'')});
  else Object.assign(kept,{wrong:kept.wrong+1,hint:String(job.hint||''),corrected:String(job.corrected||'')});
 });
}
// Vis svar: the right sentence closest to what the student wrote, at once, and the explanation when it is written.
function pdSimilarShow(){
 const now=pdSimilarNow(),kept=now?.kept;if(!kept||kept.right||kept.wrong<2||pdSimilarBusy(now))return;
 if(!kept.shown){kept.shown={solution:kept.corrected||kept.solution,answer:kept.answer,hint:kept.hint};pdReviewSave(now.review)}
 if(!kept.deep)pdSimilarJob(now,'explain',{action:'written-ask',subject:'Spansk',session_id:'',task:`Oversæt til spansk: ${kept.danish} Mønstret, der øves: ${kept.pattern}`,
  step:{kind:'fix',title:now.step.title,quote:kept.shown.answer,right:kept.shown.solution,explain:kept.shown.hint,starter:'',text:kept.shown.answer,seen:true}},
  job=>{kept.deep={why:String(job.why||''),rule:String(job.help||''),examples:Array.isArray(job.examples)?job.examples:[],remember:String(job.remember||'')}});
}
function pdSimilarInner(review,index){
 if(!pdSimilarReady(review,index))return '';
 const kept=review.similar?.[index],mine=pdSimilar.key===pdTipKey(review,index),doing=mine&&pdSimilar.status==='working'?pdSimilar.doing:'',failed=mine&&pdSimilar.status==='error'?pdSimilar.doing:'';
 const wait=doing?`<p class="pd-ideas-wait" role="status"><span class="pd-ideas-think">${pdThink(pdSimilar.model)}</span><span>${PD_SIMILAR_WAITS[doing]}</span><button type="button" class="pd-link" data-pd-similar-stop>Stop</button></p>`:'';
 const error=failed?`<p class="pd-feedback is-wrong" role="alert">${esc(pdSimilar.error)}</p>`:'';
 if(!kept)return wait||`<button type="button" class="pd-button is-quiet" data-pd-similar>Prøv en lignende sætning</button>${error}`;
 const said=kept.right?`<p class="pd-feedback is-right" role="status"><strong>Rigtigt!</strong> ${pdReviewInline(kept.praise||'')}${kept.note?` Husk skrivemåden: <strong lang="es">${esc(kept.note)}</strong>.`:''}</p>`
  :kept.hint&&doing!=='check'?`<p class="pd-feedback is-hint" role="status"><strong>Hint:</strong> ${pdReviewInline(kept.hint)}</p>`:'';
 const answer=kept.shown?`<div class="pd-similar-answer"><h5>Løsningsforslag</h5><p class="pd-similar-solution" lang="es">${esc(kept.shown.solution)}</p>${kept.deep?pdDeepCard(kept.deep,'fix'):doing==='explain'?wait:doing?'':'<button type="button" class="pd-link" data-pd-similar-show>Hent forklaringen</button>'}</div>`:'';
 const fresh='<button type="button" class="pd-button is-quiet" data-pd-similar>Prøv en ny sætning</button>';
 const buttons=doing&&doing!=='explain'?wait:`<div class="pd-actions">${kept.right?'':`<button type="submit" class="pd-button">${kept.wrong?'Tjek igen':'Tjek'}</button>${kept.wrong>=2&&!kept.shown?'<button type="button" class="pd-button is-quiet" data-pd-similar-show>Vis svar</button>':''}`}${kept.right||kept.shown?fresh:''}</div>`;
 return `<form class="pd-similar-card" data-pd-similar-form data-no-word-help><label for="pdSimilarAnswer"><span>Oversæt til spansk</span><strong lang="da">${esc(kept.danish)}</strong></label><textarea id="pdSimilarAnswer" rows="1" lang="es" spellcheck="false" autocapitalize="off"${kept.right||doing==='check'||doing==='make'?' readonly':''}>${esc(kept.given)}</textarea>${said}${error}${buttons}${answer}</form>`;
}
// Only the step's own slot is drawn again. The caret goes to the end of the student's answer, with nothing marked, unless
// the student has gone on to write somewhere else meanwhile.
function pdSimilarPaint(focus=false){
 const slot=$('#pdSimilar'),review=pdState.review,index=Number(review?.step)|0;if(!slot||review?.status!=='done'||!review.steps[index])return;
 const active=typeof document!=='undefined'?document.activeElement:null,free=!active||active===document.body||slot.contains?.(active);
 slot.innerHTML=pdSimilarInner(review,index);
 const field=$('#pdSimilarAnswer');if(!field)return;pdFit(field);
 if(focus&&free){if(!field.readOnly){field.focus?.({preventScroll:true});field.setSelectionRange?.(field.value.length,field.value.length)}slot.scrollIntoView?.({block:'nearest',behavior:'smooth'})}
}
function pdReviewEndHtml(review,index){
 const free=review.scope?pdFreeIndex(review.field):-1,item=pdPicture(review.picture);
 if(free>=0&&item&&pdFreeDone(pdDraft(item.id),free)){
  const good=review.steps.filter(step=>step.kind==='good'),done=pdDraft(item.id),practise=done.more.every((_,at)=>pdFreeDone(done,at))?pdMistakesButton(item.id):'',finish=pdFinish(item.id,done);
  return `<article class="pd-review-step is-end"><p class="pd-review-kind"><span class="pd-review-icon" aria-hidden="true">✓</span><span>${esc(pdGuest(review.picture)?.right||'Sætningen er rigtig')}</span></p>${pdDanishHtml(pdReviewFieldSentence(item,review.field))}${good.length?`<h4>Det gjorde du godt</h4><ul class="pd-review-good">${good.map(step=>`<li>${esc(step.title)}</li>`).join('')}</ul>`:''}</article><div class="pd-review-nav">${index>0?`<button type="button" class="pd-button is-quiet" data-pd-review-step="${index-1}">Forrige</button>`:''}${free<pdFreeCount(item.id)-1?`<button type="button" class="pd-button" data-pd-free-go="${free+1}">${esc(pdGuest(review.picture)?.next||'Næste sætning →')}</button>`:finish?'':`<button type="button" class="pd-button${practise?' is-quiet':''}" data-pd-review-close>Færdig</button>`}${finish?practise.replace('"pd-button"','"pd-button is-quiet"')+finish.html(free<pdFreeCount(item.id)-1):practise}</div>`;
 }
 const good=review.steps.filter(step=>step.kind==='good'),fixes=review.steps.map((step,at)=>[step,review.tries[at]||{}]).filter(([step])=>step.kind==='fix');
 const own=fixes.filter(([,tried])=>['right','accent'].includes(tried.result)).length,mine=fixes.filter(([,tried])=>tried.own&&tried.applied).length;
 const tally=fixes.length?`<p class="pd-review-explain">${own?`Du rettede selv ${own} af ${fixes.length} fejl.`:`Der var ${fixes.length} ting at rette.`}${mine?` ${mine===1?'Ét sted':`${mine} steder`} skrev du det på din egen måde: det er ikke tjekket endnu.`:''} ${review.scope?'Læs sætningen igen, og tjek den, når du har rettet den.':'Læs din tekst igen, og få ny feedback, når du har rettet den.'}</p>`:'';
 // The whole answer to an exam question that is right as it stands: nothing more to ask for (training-pictures.js).
 const right=!review.scope&&(!!item?.exam&&trainingPictureApproved(item)||!!item?.practice&&pdTaskDone(item.id));
 const danish=review.scope&&item?pdDanishHtml(pdReviewFieldSentence(item,review.field)):'';
 // The task is not solved yet: the end says what is missing, and each is a press away (24.12.2026: only praise stood here).
 const tips=!right&&!review.scope&&item?.exam&&review.solves===false?review.steps.map((step,at)=>[step,at]).filter(([step])=>step.kind==='tip'):[];
 const missing=tips.length?`<h4>Det mangler, før opgaven er løst</h4><ul class="pd-review-missing">${tips.map(([step,at])=>`<li><button type="button" class="pd-link" data-pd-review-step="${at}">${esc(step.title)}</button></li>`).join('')}</ul>`:'';
 return `<article class="pd-review-step is-end"><p class="pd-review-kind"><span class="pd-review-icon" aria-hidden="true">✓</span><span>${right?'Dit svar er rigtigt':'Du er igennem feedbacken'}</span></p>${danish}${missing}${good.length?`<h4>Det gjorde du godt</h4><ul class="pd-review-good">${good.map(step=>`<li>${esc(step.title)}</li>`).join('')}</ul>`:''}${right?'':tally}</article><div class="pd-review-nav"><button type="button" class="pd-button is-quiet" data-pd-review-step="${index-1}">Forrige</button><button type="button" class="pd-button is-quiet" data-pd-review-close>${review.scope?'Luk':'Tilbage til teksten'}</button>${right?'':review.scope&&pdFinish(review.picture)?.ready?pdFinish(review.picture).html():pdReviewAgain(review,'Få ny feedback')}</div>`;
}
function pdReviewTry(){
 const review=pdState.review;if(review?.status!=='done')return;
 const index=Number(review.step)|0,step=review.steps[index];if(step?.kind!=='fix')return;
 const tried=review.tries[index]||(review.tries[index]={}),given=$('#pdReviewTry')?.value??tried.given??'';
 tried.given=given;const check=pdReviewCheck(step,given);
 if(check.empty){toast('Skriv ordene rigtigt, eller tryk Vis rettelsen.');return}
 tried.result=check.result;
 if(check.result==='right'||check.result==='accent'){tried.answer=check.answer;tried.own=false;tried.applied=pdReviewApply(review,index,check.answer);if(tried.applied)pdReviewWaySure(review,step,step.right,check.answer)}
 pdReviewSave(review);pdFreeSettle(review);pdPaint();
 if(check.result==='wrong'||check.result==='same'){const input=$('#pdReviewTry');input?.focus?.({preventScroll:true});input?.select?.()}
}
function pdReviewWay(way){
 const review=pdState.review,index=Number(review?.step)|0,step=review?.steps?.[index];if(review?.status!=='done'||step?.kind!=='fix'||![step.right,...(step.accept||[])].includes(way))return;
 const tried=review.tries[index]||(review.tries[index]={}),from=tried.answer||step.right;
 if(!pdReviewApply(review,index,way)){toast('Ordene står ikke længere sådan i din tekst. Ret det selv.');return}
 pdReviewWaySure(review,step,from,way);Object.assign(tried,{answer:way,applied:true,own:false,shown:true});
 pdReviewSave(review);pdFreeSettle(review);pdPaint();
}
// Brug mine ord: what the student wrote goes into the text as it is. The correction or another right way counts as a
// try; the words as first written are not new words. Anything else is the student's own (tried.own): put in, but not
// checked, so the sentence is not right or approved until it is checked again.
function pdReviewOwn(){
 const review=pdState.review;if(review?.status!=='done')return;
 const index=Number(review.step)|0,step=review.steps[index];if(step?.kind!=='fix')return;
 const tried=review.tries[index]||(review.tries[index]={}),given=String($('#pdReviewTry')?.value??tried.given??'');
 tried.given=given;const check=pdReviewCheck(step,given);
 if(check.empty){toast('Skriv dine egne ord i feltet.');return}
 if(check.result!=='wrong'){pdReviewTry();return}
 const words=given.trim().replace(/\s+/g,' ');
 Object.assign(tried,{result:'own',own:true,answer:words,shown:false});tried.applied=pdReviewApply(review,index,words);
 pdReviewSave(review);pdFreeSettle(review);pdPaint();
}
// Skriv det på din egen måde: the fix's field opens again with the words as they now stand in the text.
function pdReviewMine(){
 const review=pdState.review;if(review?.status!=='done')return;
 const index=Number(review.step)|0,step=review.steps[index];if(step?.kind!=='fix')return;
 review.tries[index]={given:step.quote,mine:true};pdReviewSave(review);pdPaint();
 const input=$('#pdReviewTry');if(input){input.focus?.({preventScroll:true});if(input.setSelectionRange)input.setSelectionRange(input.value.length,input.value.length)}
}

// The student's own mistakes (16.12.2026, asked for): every grammar fix a feedback finds is kept for its photo, as it was before
// it was corrected. When all 5 sentences are right, "Øv dine fejl" opens the page in Træning where the server gathers the
// mistakes from everything the student does (24.12.2026, training-mistakes.js, own_mistakes.py).
// pdMemory().mistakes: {photo's id: {at, items:[{rule, wrong, right, sentence, explain}]}}: whether this photo had any.
const PD_MISTAKES=40,PD_MISTAKE_PICTURES=8;
// Only grammar and how words are put together are practised (16.12.2026, asked for): not spelling, accents, capitals or a
// full stop. The feedback says which a fix is (grammar); one kept from before it did is known by its rule's name.
function pdMistakeGrammar(item){
 const bare=text=>pdReviewText(text).toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim();
 if(bare(item.wrong)===bare(item.right))return false;
 if(typeof item.grammar==='boolean')return item.grammar;
 return pdFold(bare(item.wrong))!==pdFold(bare(item.right))&&!/stavning|stavefejl|stavemåde|staves|bogstav|punktum|komma|tegnsætning|accent|slåfejl/i.test(item.rule);
}
function pdMistakes(id){const items=(pdMemory().mistakes||{})[id]?.items;return Array.isArray(items)?items.filter(pdMistakeGrammar):[]}
function pdMistakesSave(id,items){
 const all={...(pdMemory().mistakes||{})};if(items.length)all[id]={at:Date.now(),items};else delete all[id];
 pdRemember({mistakes:Object.fromEntries(Object.entries(all).sort(([,one],[,other])=>(Number(other?.at)||0)-(Number(one?.at)||0)).slice(0,PD_MISTAKE_PICTURES))});
}
function pdMistakesKeep(review){
 const item=pdPicture(review.picture);if(!item)return;
 const items=[...pdMistakes(item.id)];let found=false;
 for(const step of review.steps){
  if(step.kind!=='fix'||!step.quote||!step.right||!pdMistakeGrammar({rule:step.title||'',wrong:step.quote,right:step.right,grammar:step.grammar})||items.some(old=>old.wrong===step.quote&&old.right===step.right))continue;
  const field=review.fields[step.line-1],text=String(review.lines[step.line-1]||''),starter=pdFreeIndex(field)>=0?'':item.task?.starters?.[Number(field)]||'';
  // A rule named before, with other capitals or another end, is the same rule.
  const name=(pdReviewText(step.title).replace(/[.:!]+$/,'')||'Ret ordene').slice(0,80).trim(),rule=items.find(old=>pdFold(old.rule)===pdFold(name))?.rule||name;
  items.push({rule,wrong:step.quote,right:step.right,sentence:(starter?pdSentence(starter,text):text).slice(0,300),explain:String(step.explain||'').slice(0,300),...(typeof step.grammar==='boolean'?{grammar:step.grammar}:{})});found=true;
 }
 if(found)pdMistakesSave(item.id,items.slice(-PD_MISTAKES));
}
function pdMistakesButton(id){return pdMistakes(id).length?'<button type="button" class="pd-button" data-pd-mistakes>Øv dine fejl →</button>':''}
function pdMistakesPractise(){
 if(typeof trainingOpenMistakes!=='function')return;
 if(pdOwnWindow()){pdWindowBridge()?.postMessage({action:'show',page:'training',what:'mistakes'});return}navigate('training');trainingOpenMistakes();
}

// The Danish of a finished sentence (13.12.2026, asked for): when a sentence is right, or its feedback is gone through,
// it is put into Danish by itself (the job Træning uses after a right answer, SENTENCES_PROMPT) and shown under it, so
// the student sees that it says what they meant. Kept by the sentence's exact text (pdMemory().danish, the newest few
// hundred); a sentence changed is another text. One job at a time: a new sentences job of the same client stops the
// last. Only its own slots are drawn again when it comes, so the field being written in keeps its caret.
const pdDanish={client:'pdd'+Date.now().toString(36)+Math.random().toString(36).slice(2,12),items:new Map(),queue:Promise.resolve()};
function pdReviewFieldSentence(item,field){
 const draft=pdDraft(item.id),value=pdReviewText(pdFieldValue(draft,field));if(!value)return '';
 return pdFreeIndex(field)>=0?value:pdReviewText(pdSentence(item.task?.starters?.[Number(field)]||'',value));
}
function pdDanishOf(text){
 const kept=(pdMemory().danish||{})[text];if(typeof kept==='string')return {status:'done',danish:kept};
 return pdDanish.items.get(text)||null;
}
function pdDanishKeep(text,danish){
 const all={...(pdMemory().danish||{})};delete all[text];all[text]=danish;
 const keys=Object.keys(all);for(const key of keys.slice(0,Math.max(0,keys.length-300)))delete all[key];
 pdRemember({danish:all});
}
function pdDanishFetch(text,{again=false}={}){
 const entry=pdDanishOf(text);if(!text||entry&&!(again&&entry.status==='error'))return;
 if(typeof trainingOnline!=='function'||!trainingOnline()){if(again)toast('Forbind AI for at oversætte.');return}
 pdDanish.items.set(text,{status:'working'});
 pdDanish.queue=pdDanish.queue.catch(()=>{}).then(async()=>{
  try{
   let job=await api('training-translate',{action:'sentences',client_id:pdDanish.client,session_id:'',subject:'Spansk',lines:[text]},30000);
   for(let tries=0;job&&['queued','running'].includes(job.status);tries++){
    if(tries>=300){job=null;break}
    if(job.model&&pdDanish.items.get(text)?.model!==job.model){pdDanish.items.set(text,{status:'working',model:job.model});pdDanishPaint(text)}
    await new Promise(resolve=>setTimeout(resolve,500));
    job=await api('training-translate',{action:'status',client_id:pdDanish.client,id:job.id},15000);
   }
   if(job?.status==='done'&&Array.isArray(job.sentences)){pdDanish.items.delete(text);pdDanishKeep(text,String(job.sentences[0]?.danish||''))}
   else pdDanish.items.set(text,{status:'error'});
  }catch{pdDanish.items.set(text,{status:'error'})}
  pdDanishPaint(text);
 });
}
function pdDanishInner(text){
 const entry=pdDanishOf(text);
 if(entry?.status==='working')return `<span class="pd-danish-label">På dansk</span><p class="pd-danish-text is-waiting">${pdThink(entry.model)}<span>Oversætter …</span></p>`;
 if(entry?.status==='done')return entry.danish?`<span class="pd-danish-label">På dansk</span><p class="pd-danish-text" lang="da">${esc(entry.danish)}</p>`:'';
 return '<button type="button" class="pd-link" data-pd-danish-again>Oversæt til dansk</button>';
}
// The slot under a sentence: asked for when it is first drawn.
function pdDanishHtml(text){
 if(!text)return '';pdDanishFetch(text);
 const inner=pdDanishInner(text);
 return `<div class="pd-danish" data-pd-danish="${esc(text)}"${inner?'':' hidden'}>${inner}</div>`;
}
function pdDanishPaint(text){
 if(typeof document==='undefined')return;
 for(const slot of document.querySelectorAll('#pdRoot [data-pd-danish],.tr-desk [data-pd-danish]')){if(slot.dataset?.pdDanish!==text)continue;const inner=pdDanishInner(text);slot.innerHTML=inner;slot.hidden=!inner}
}

// New tasks from the AI ------------------------------------------------------------------------------------------------
// A free photo from Wikimedia Commons and a task for it in the sheets' style, made on the server (picture_maker.py) and
// kept on its own shelf. The job's state is here, not in the page, so a repaint or a visit elsewhere does not lose it;
// the list is fetched again when it is done, without drawing an open task again (its fields would lose the caret).
// One button and no choices (11.12.2026, asked for): the task is always "Beskriv billedet!" with words to use, which
// fits the free part's 5 sentences. Since 21.12.2026 (asked for) with what to practise chosen above the button: the photo
// and the words are then found for it. The ordinary description is the choice until another is made.
const pdMake={client:'pdm'+Date.now().toString(36)+Math.random().toString(36).slice(2,12),kind:'glossary',status:'',phase:'',error:'',job:'',run:null};
function pdMakeFocus(){if(typeof pdTaskMakeFocus==='function'&&pdDemands())return pdTaskMakeFocus();const kept=pdMemory().makeFocus;return pdFocus(kept)?kept:'billede'}
function pdMakeHtml(){
 const make=pdMake;
 if(make.status==='working')return `<section class="pd-make" aria-busy="true"><div class="pd-review-wait" role="status"><span class="pd-review-think">${pdThink(make.model)}</span><div><p><strong>${make.phase==='task'?'Ser på fotoene og skriver opgaven …':'Finder et foto på Wikimedia Commons …'}</strong></p><p class="pd-muted">Det tager typisk et minut eller to. Du kan godt øve imens.</p></div></div><div class="pd-actions"><button type="button" class="pd-button is-quiet" data-pd-make-stop>Stop</button></div></section>`;
 return `<section class="pd-make"><h3>Lav en ny opgave</h3><p class="pd-muted">AI finder et frit foto på Wikimedia Commons, der passer til den opgave, du vælger.</p>${typeof pdTaskMakeHtml==='function'&&pdDemands()?pdTaskMakeHtml():pdFocusRowHtml(pdMakeFocus(),'data-pd-make-focus')}<form class="pd-make-form" data-pd-make-form><button type="submit" class="pd-button">Lav billedbeskrivelsesopgave</button></form>${make.status==='error'?`<p class="pd-feedback is-wrong" role="alert">${esc(make.error)}</p>`:''}</section>`;
}
function pdMakeShown(){return page==='billedbeskrivelser'&&pdState.tab==='pictures'&&!pdPicture(pdState.picture)}
function pdRefresh(){return pdApi({action:'list'}).then(data=>{pdState.data=data;if(pdMakeShown())pdPaint();return data})}
async function pdMakeStart(){
 if(pdMake.status==='working')return;
 const wants=typeof pdTaskMakeWants==='function'&&pdDemands()?pdTaskMakeWants():null;
 const run=pdMake.run={};Object.assign(pdMake,{status:'working',phase:'search',error:'',job:''});pdPaint();
 const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
 try{
  let job=await api('training-translate',{action:'picture-make',client_id:pdMake.client,kind:pdMake.kind,topic:'',focus:pdMakeFocus(),...(wants?{wants}:{})},30000);
  // Stopped before the job had a number to stop: it is stopped now.
  if(pdMake.run!==run){if(job?.status==='running')api('training-translate',{action:'picture-make-cancel',client_id:pdMake.client,id:job.id}).catch(()=>{});return}
  while(job&&job.status==='running'){
   pdMake.job=job.id;if(pdMake.phase!==job.phase||job.model&&pdMake.model!==job.model){pdMake.phase=job.phase;pdMake.model=job.model||'';if(pdMakeShown())pdPaint()}
   await wait(1500);if(pdMake.run!==run)return;
   job=await api('training-translate',{action:'picture-make-status',client_id:pdMake.client,id:job.id},15000);
   if(pdMake.run!==run)return;
  }
  if(job?.status==='done'&&job.picture){
   Object.assign(pdMake,{status:'',job:'',run:null});if(wants)pdRemember({wants:{...(pdMemory().wants||{}),[job.picture]:wants}});
   const list=pdMakeShown();await pdRefresh();
   if(list&&pdMakeShown()&&pdPicture(job.picture)){pdState.picture=job.picture;pdState.focus=null;pdRemember({tab:'pictures',picture:job.picture});pdPaint();pdScroller($('#pdRoot')).scrollTop=0}
   else toast('Den nye opgave er klar under Billeder.');
   return;
  }
  Object.assign(pdMake,job?.status==='cancelled'?{status:''}:{status:'error',error:String(job?.error||'Opgaven kunne ikke laves. Prøv igen.')});
 }catch(error){
  if(pdMake.run!==run)return;
  Object.assign(pdMake,{status:'error',error:error.message||'Opgaven kunne ikke laves. Prøv igen.'});
 }
 pdMake.run=null;if(pdMakeShown())pdPaint();
}
function pdMakeStop(){
 if(pdMake.job)api('training-translate',{action:'picture-make-cancel',client_id:pdMake.client,id:pdMake.job}).catch(()=>{});
 Object.assign(pdMake,{status:'',job:'',run:null});pdPaint();
}
// Deleting, in the list or in the open task: an AI task goes with its photo and everything written to it. The sheets' own
// photos stay; there it is what the student has written that goes. In every focus, so nothing is left behind.
async function pdDelete(id=pdState.picture){
 const base=pdBase(id),item=pdPicture(base);if(!item)return;
 if(!await (item.ai?confirmDelete('Slet opgaven?',`„${item.title}“ og det, du har skrevet til den, bliver slettet.`,'Slet opgaven'):confirmDelete('Slet din tekst?',`Det, du har skrevet til „${item.title}“, og de fejl, der er gemt fra det, bliver slettet.`,'Slet teksten')))return;
 try{if(item.ai)await pdApi({action:'delete',id:base})}catch(error){toast(error.message||'Opgaven kunne ikke slettes.');return}
 pdForget(base,{words:!!item.ai});
 if(item.ai){if(pdBase(pdState.picture)===base){pdState.picture='';pdRemember({picture:''})}await pdRefresh().catch(()=>{})}
 pdPaint();
}
function pdForget(base,{words=true}={}){
 const memory=pdMemory(),ids=pdIdsOf(base),without=part=>Object.fromEntries(Object.entries(memory[part]||{}).filter(([id])=>!ids.includes(id)));
 if(pdBase(pdState.review?.picture)===base){pdReviewStop();pdState.review=null}
 for(const id of ids)delete pdState.freeAt[id];
 pdRemember({drafts:without('drafts'),reviews:without('reviews'),mistakes:without('mistakes'),wants:without('wants'),pairs:without('pairs'),solved:without('solved'),focusOf:Object.fromEntries(Object.entries(memory.focusOf||{}).filter(([id])=>id!==base)),...(words?{words:without('words')}:{})});
}

// Events ---------------------------------------------------------------------------------------------------------------
function pdClick(event){
 const find=selector=>event.target.closest?.(selector);let node;
 if(pdToolClick(find))return;
 if(typeof pdTaskClick==='function'&&pdTaskClick(find))return;
 if(find('[data-pd-reload]')){pdLoad(true);pdPaint();return}
 // Back to Spansk's page in Træning, where the card is (a visit to Træning otherwise begins on the list of subjects).
 if(find('[data-pd-training-back]')){navigate('training');if(typeof trainingGoHome==='function'&&!trainingState.active?.id)trainingGoHome({subject:'Spansk'});return}
 if(find('[data-pd-hide]')){pdState.hideEs=!pdState.hideEs;pdPaint();return}
 if(find('[data-pd-danish]')){pdState.showDanish=!pdState.showDanish;pdPaint();return}
 if(find('[data-pd-window]')){pdWindowOpen();return}
 if((node=find('[data-pd-tab]'))){pdState.tab=node.dataset.pdTab;pdRemember({tab:pdState.tab});pdPaint();return}
 if((node=find('[data-pd-sheet]'))){pdState.sheet=node.dataset.pdSheet;pdRemember({sheet:pdState.sheet});pdPaint();return}
 if((node=find('[data-pd-goto-sheet]'))){pdState.tab='sheets';pdState.sheet=node.dataset.pdGotoSheet;pdRemember({tab:'sheets',sheet:pdState.sheet});pdPaint();return}
 if((node=find('[data-pd-reveal]'))){node.hidden=true;node.nextElementSibling.hidden=false;return}
 if((node=find('[data-pd-pdf]'))){pdOpenPdf(node.dataset.pdPdf,node.dataset.pdPdfTitle||'Arket');return}
 if((node=find('[data-pd-drill]'))){pdStartDrill(node.dataset.pdDrill);return}
 if((node=find('[data-pd-drill-again]'))){const drill=pdState.drill;if(drill)pdStartDrill(drill.id,node.dataset.pdDrillAgain==='wrong'?pdShuffle(drill.wrong):null);return}
 if(find('[data-pd-drill-stop]')){pdState.drill=null;pdPaint();return}
 if(find('[data-pd-show]')){pdAnswer(true);return}
 if((node=find('[data-pd-open-picture]'))){pdPictureOpen(node.dataset.pdOpenPicture);return}
 if(find('[data-pd-close-picture]')){pdState.picture='';pdState.wording=null;pdRemember({picture:''});pdPaint();pdScroller($('#pdRoot')).scrollTop=0;return}
 if((node=find('[data-pd-zoom]'))){node.querySelector('.pd-figure')?.classList.toggle('is-zoomed');node.classList.toggle('is-zoomed');return}
 if((node=find('[data-pd-helper]'))){if(pdState.helper!==node.dataset.pdHelper)pdState.phrase={es:'',da:''};pdState.helper=node.dataset.pdHelper;pdState.adding=null;pdPaint();return}
 if(find('[data-pd-word-new]')){pdState.wording=pdState.wording===null?'':null;if(pdState.wording===null){if(pdIdeas.target==='words')pdIdeasStop()}else pdWordIdeasOpen();pdPaint();$('#pdWordNew')?.focus?.({preventScroll:true});return}
 if(find('[data-pd-ideas-stop]')){pdIdeasStop();pdIdeasPaint();return}
 if(find('[data-pd-word-ideas]')){pdWordIdeasMore();return}
 if((node=find('[data-pd-word-idea]'))){pdWordIdeaAdd(Number(node.dataset.pdWordIdea));return}
 if((node=find('[data-pd-tip-idea]'))){pdTipPick(Number(node.dataset.pdTipIdea));return}
 if(find('[data-pd-tip-more]')){pdTipMore();return}
 if((node=find('[data-pd-review-way]'))){pdReviewWay(String(node.dataset.pdReviewWay));return}
 if((node=find('[data-pd-word-remove]'))){pdWordRemove(node.dataset.pdWordRemove);return}
 if(find('[data-pd-group-new]')){pdState.adding=pdState.adding===null?'':null;pdPaint();$('#pdGroupName')?.focus?.({preventScroll:true});return}
 if(find('[data-pd-group-delete]')){pdGroupDelete();return}
 if((node=find('[data-pd-phrase-remove]'))){pdPhraseRemove(Number(node.dataset.pdPhraseRemove));return}
 if(find('[data-pd-group-practise]')){
  // From an exam set the exercise opens on its own page: in the task it took the task's place, with no way back.
  pdRemember({tab:'practice'});if(pdInExam())navigate('billedbeskrivelser');pdState.tab='practice';pdStartDrill(pdState.helper);pdScroller($('#pdRoot')).scrollTop=0;return}
 if(find('.pd-dict')&&typeof trainingDictionaryClick==='function'&&trainingDictionaryClick(find,pdDesk))return;
 if(find('[data-pd-ask-stop]')){pdAskStop();return}
 if(find('[data-pd-ask-again]')){pdAskSubmit(true);return}
 if(find('[data-pd-ask-clear]')){pdAskClear();return}
 if((node=find('[data-pd-insert]'))){pdInsert(node.dataset.pdInsert);return}
 if(find('[data-pd-clear]')){const item=pdPicture(pdState.picture);if(item)confirmDelete('Slet din tekst?','Det, du har skrevet til dette billede, bliver slettet. Dine fejl bliver under Øv dine fejl.','Slet teksten').then(yes=>{if(yes){pdMistakesSave(item.id,[]);pdSaveDraft(item.id,{lines:[],more:[],done:[]});pdState.freeAt[item.id]=0;pdPaint()}});return}
 if(find('[data-pd-mistakes]')){pdMistakesPractise();return}
 if((node=find('[data-pd-free-go]'))){if(!node.disabled)pdFreeGo(Number(node.dataset.pdFreeGo)|0);return}
 if((node=find('[data-pd-line-feedback]'))){pdFeedback(String(node.dataset.pdLineFeedback));return}
 if(find('[data-pd-feedback]')){pdFeedback();return}
 if((node=find('[data-pd-make-focus]'))){pdRemember({makeFocus:node.dataset.pdMakeFocus});pdPaint();return}
 if((node=find('[data-pd-focus]'))){pdFocusGo(node.dataset.pdFocus);return}
 if(find('[data-pd-fresh]')){pdFreshWords();return}
 if((node=find('[data-pd-tile-delete]'))){pdDelete(node.dataset.pdTileDelete);return}
 if(find('[data-pd-make-stop]')){pdMakeStop();return}
 if(find('[data-pd-delete]')){pdDelete();return}
 if(find('[data-pd-review-stop]')||find('[data-pd-review-close]')){pdReviewStop();pdPaint();return}
 if(find('[data-pd-review-open]')){const item=pdPicture(pdState.picture);if(item){pdReviewOpen(item);pdPaint();pdReviewScroll()}return}
 if((node=find('[data-pd-review-step]'))){const review=pdState.review;if(review?.status==='done'){review.step=Math.max(0,Math.min(review.steps.length,Number(node.dataset.pdReviewStep)|0));pdReviewSave(review);pdPaint();pdReviewScroll()}return}
 if(find('[data-pd-deep-stop]')){pdDeepStop();pdDeepPaint();return}
 if(find('[data-pd-deep]')){pdDeepAsk();return}
 if(find('[data-pd-similar-stop]')){pdSimilarStop();pdSimilarPaint();return}
 if(find('[data-pd-similar-show]')){pdSimilarShow();return}
 if(find('[data-pd-similar]')){pdSimilarMake();return}
 if(find('[data-pd-review-self]')){pdReviewAdd();return}
 if(find('[data-pd-review-add]')){pdTipOpen();return}
 if(find('[data-pd-review-own]')){pdReviewOwn();return}
 if(find('[data-pd-review-mine]')){pdReviewMine();return}
 if((node=find('[data-pd-danish-again]'))){const text=node.closest('[data-pd-danish]')?.dataset?.pdDanish||'';pdDanishFetch(text,{again:true});pdDanishPaint(text);return}
 if(find('[data-pd-review-show]')){const review=pdState.review;if(review?.status==='done'){const tried=review.tries[review.step]||(review.tries[review.step]={});tried.given=$('#pdReviewTry')?.value??tried.given;tried.shown=true;pdReviewSave(review);pdPaint()}return}
 if(find('[data-pd-review-apply]')){
  const review=pdState.review,step=review?.steps?.[review.step];if(review?.status!=='done'||step?.kind!=='fix')return;
  const tried=review.tries[review.step]||(review.tries[review.step]={});tried.applied=pdReviewApply(review,review.step,step.right);
  if(!tried.applied)toast('Ordene står ikke længere sådan i din tekst. Ret det selv.');
  pdReviewSave(review);pdFreeSettle(review);pdPaint();return;
 }
}
function pdInput(event){
 const target=event.target;
 if(target.id==='pdDictInput'){pdDict.text=target.value;return}
 if(target.id==='pdAskInput'){pdAsk.text=target.value;return}
 if(target.id==='pdWordNew'){pdState.wording=target.value;return}
 if(target.id==='pdGroupName'){pdState.adding=target.value;return}
 // An answer in Øv is kept as it is typed: the page is drawn again when the student comes back to the app.
 if(target.id==='pdAnswer'){if(pdState.drill&&!pdState.drill.result)pdState.drill.given=target.value;return}
 if(target.dataset?.pdPhrase){pdState.phrase[target.dataset.pdPhrase]=target.value;return}
 if(target.id==='pdSimilarAnswer'){const kept=pdSimilarNow()?.kept;if(kept)kept.given=target.value;pdFit(target);return}
 // What is typed in a try is kept, so the page can be drawn again meanwhile without losing it.
 if(target.id==='pdReviewTry'){const review=pdState.review;if(review?.status==='done')(review.tries[review.step]||(review.tries[review.step]={})).given=target.value;return}
 if(target.matches?.('[data-pd-filter]')){
  const helper=target.dataset.pdFilter==='helper';if(helper)pdState.helperFilter=target.value;else pdState.adjFilter=target.value;
  // Only the words under the field are drawn, so the field is the same one all the way: undo and an accent on its way hold.
  const words=target.closest('.pd-search')?.nextElementSibling;if(words)words.outerHTML=helper?pdHelperWordsHtml(pdSheet('adjektiver')):pdAdjectiveWordsHtml(pdSheet(pdState.sheet)||pdState.data.sheets?.[0]||{},pdState.hideEs,pdState.adjFilter);
  // In a pane of its own the next drawing of the page finds it as it is, and leaves it alone (pdPanesPaint).
  const pane=helper?target.closest(PD_PANES.nodes.phrases):null;if(pane)pane._html=pdPaneHtml('phrases',PD_TOOLS.phrases.name,pdHelperInnerHtml());
  return;
 }
 if(target.matches?.('textarea[data-pd-line]')){
  const item=pdPicture(pdState.picture);if(!item)return;
  const draft=pdDraft(item.id),free=pdFreeIndex(target.dataset.pdLine),was=free>=0&&pdFreeDone(draft,free),reach=pdFreeReach(draft);
  pdFieldSet(draft,target.dataset.pdLine,target.value);
  pdSaveDraft(item.id,draft);pdPaintChecks();pdFit(target);
  if(free>=0&&(was!==pdFreeDone(draft,free)||reach!==pdFreeReach(draft))){
   const root=$('#pdRoot'),steps=root?.querySelector?.('#pdFreeSteps'),actions=root?.querySelector?.('#pdFreeActions');
   if(steps)steps.outerHTML=pdFreeStepsHtml(draft,free);if(actions)actions.outerHTML=pdFreeActionsHtml(draft,free);
  }
 }
}
function pdKey(event){
 if(event.target?.id==='pdWordNew'&&event.key==='Escape'){event.preventDefault();pdState.wording=null;pdPaint();return}
 if(event.target?.id==='pdAnswer'&&event.key==='Enter'&&!event.isComposing){event.preventDefault();pdAnswer()}
 // Enter asks Hjælp; Shift+Enter is a new line in the question.
 if(event.target?.id==='pdAskInput'&&event.key==='Enter'&&!event.shiftKey&&!event.isComposing){event.preventDefault();pdAskSubmit();return}
 // The answer to a similar sentence is one sentence too: Enter checks it.
 if(event.target?.id==='pdSimilarAnswer'&&event.key==='Enter'&&!event.shiftKey&&!event.isComposing){event.preventDefault();pdSimilarCheck();return}
 // Enter in a free sentence checks it, or goes on to the next when it is right: the box holds one sentence.
 const free=pdFreeIndex(event.target?.dataset?.pdLine);
 if(free>=0&&event.key==='Enter'&&!event.shiftKey&&!event.isComposing){
  event.preventDefault();const item=pdPicture(pdState.picture);if(!item)return;
  const draft=pdDraft(item.id);if(pdFreeDone(draft,free)){if(free<draft.more.length-1)pdFreeGo(free+1)}else if(draft.more[free].trim())pdFeedback(pdFreeKey(free));
 }
}
document.addEventListener('submit',event=>{if(event.target?.matches?.('[data-pd-answer-form]')){event.preventDefault();pdAnswer()}else if(event.target?.matches?.('[data-pd-dict-form]')){event.preventDefault();pdDictSubmit()}else if(event.target?.matches?.('[data-pd-ask-form]')){event.preventDefault();pdAskSubmit()}else if(event.target?.matches?.('[data-pd-review-try]')){event.preventDefault();pdReviewTry()}else if(event.target?.matches?.('[data-pd-similar-form]')){event.preventDefault();pdSimilarCheck()}else if(event.target?.matches?.('[data-pd-make-form]')){event.preventDefault();pdMakeStart()}else if(event.target?.matches?.('[data-pd-group-form]')){event.preventDefault();pdGroupAdd()}else if(event.target?.matches?.('[data-pd-word-form]')){event.preventDefault();pdWordAdd()}else if(event.target?.matches?.('[data-pd-phrase-form]')){event.preventDefault();pdPhraseAdd()}});
// The card in Træning (pdTrainingTileHtml) opens the page.
document.addEventListener('click',event=>{if(event.target?.closest?.('[data-pd-training]'))navigate('billedbeskrivelser')});
