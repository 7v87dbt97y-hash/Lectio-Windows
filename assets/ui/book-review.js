// Upload an assignment and optional teacher requirements. Book lookup is automatic.
const bookReviewState={reviews:null,jobs:[],job:null,shown:''};
const BOOK_REVIEW_HEADINGS=[['improvements','Næste skridt'],['correct','Det er godt']];
// The catalog is loaded on demand; a remembered choice is validated before use.
function bookReviewModelState(){
 if(!bookReviewState.modelPicker){
  let selected={};try{selected=JSON.parse(localStorage.getItem('book-review-model')||'{}')||{}}catch{}
  bookReviewState.modelPicker={selected,models:null,settings:{},pending:null,error:''};
 }
 return bookReviewState.modelPicker;
}
function bookReviewSaveModel(selected){
 bookReviewModelState().selected=selected;
 try{localStorage.setItem('book-review-model',JSON.stringify(selected))}catch{}
}
function bookReviewValidateModel(){
 const state=bookReviewModelState(),choice=state.models?.find(model=>model.id===state.selected.model);
 if(!choice){bookReviewSaveModel({});return}
 const effort=state.selected.reasoning_effort;
 if(!choice.reasoning_efforts.some(level=>level.id===effort))bookReviewSaveModel({model:choice.id,reasoning_effort:choice.reasoning_effort});
}
async function bookReviewLoadModels(force=false){
 const state=bookReviewModelState();
 if(state.pending)return state.pending;
 if(state.models&&!force)return;
 state.error='';
 state.pending=api('book-review',{action:'models',refresh:force},30000).then(data=>{
  state.models=[...(data.models||[])].sort((a,b)=>String(a.provider||'codex').localeCompare(String(b.provider||'codex')));
  state.settings=data;bookReviewValidateModel();
 }).catch(error=>{state.error=error.message;throw error}).finally(()=>{state.pending=null;state.paint?.()});
 return state.pending;
}
async function bookReviewModelPayload(){
 const state=bookReviewModelState();
 if(!state.selected.model)return {};
 await bookReviewLoadModels();bookReviewValidateModel();
 return {...state.selected};
}
function bookReviewModelLabel(){
 const state=bookReviewModelState(),selected=state.selected;
 if(!selected.model)return 'Model: Standard';
 const choice=state.models?.find(model=>model.id===selected.model);
 return (choice?.name||selected.model)+' · '+reasoningLabel(selected.reasoning_effort);
}
function bookReviewBindModel(form){
 const control=form.querySelector('[data-book-review-model]');if(!control)return;
 const button=control.querySelector('[data-book-review-model-toggle]'),panel=control.querySelector('[data-book-review-model-panel]');
 const state=bookReviewModelState();
 function position(){
  if(typeof window==='undefined'||typeof control.getBoundingClientRect!=='function'||panel.hidden||control.isConnected===false)return;
  // Fixed to the window, under the button: the upload card clips anything that hangs out of it.
  const anchor=control.getBoundingClientRect();panel.style.position='fixed';
  const width=panel.getBoundingClientRect().width;
  panel.style.top=(anchor.bottom+8)+'px';
  panel.style.left=Math.max(16,Math.min(anchor.left,window.innerWidth-16-width))+'px';
  panel.style.maxHeight=Math.max(160,Math.min(window.innerHeight*.7,window.innerHeight-anchor.bottom-24))+'px';
 }
 const toggle=open=>{panel.hidden=!open;button.setAttribute('aria-expanded',String(open));if(open)position()};
 // One pair of listeners, replaced when the page is opened again: they used to pile up, one pair per redraw.
 if(typeof window!=='undefined'){
  if(bookReviewBindModel.position){window.removeEventListener('resize',bookReviewBindModel.position);document.removeEventListener('scroll',bookReviewBindModel.position,true)}
  bookReviewBindModel.position=position;window.addEventListener('resize',position);document.addEventListener('scroll',position,true);
 }
 function paint(){
  button.textContent=bookReviewModelLabel()+' ›';
  const models=state.models||[],selected=state.selected,choice=models.find(model=>model.id===selected.model);
  // Keep the standard action available even when discovery failed or its model is unavailable.
  const defaults={...state.settings,default_model:state.settings.default_model||'standard',uses_default:!selected.model};
  const defaultModels=models.some(model=>model.id===defaults.default_model)?models:[...models,{id:defaults.default_model,name:state.settings.default_model||'Standard'}];
  panel.innerHTML=moduleModelDefaultOption(defaultModels,defaults,!!state.pending)+moduleChatModelMenuHtml(models,selected.model,{loading:!!state.pending,error:state.error})+moduleChatEffortChipsHtml(choice,selected.reasoning_effort,!!state.pending);
  position();
 }
 state.paint=paint;
 async function load(force=false){const request=bookReviewLoadModels(force);paint();try{await request}catch{}paint()}
 button.onclick=()=>{toggle(panel.hidden);if(!panel.hidden){if(!state.models)load();else paint()}};
 panel.onclick=event=>{
  const standard=event.target.closest('[data-chat-use-default]'),model=event.target.closest('[data-chat-model-choice]'),effort=event.target.closest('[data-chat-effort-choice]');
  if(state.pending)return;
  if(standard){bookReviewSaveModel({});paint();toggle(false)}
  else if(model){const choice=state.models.find(item=>item.id===model.dataset.chatModelChoice);if(choice){bookReviewSaveModel({model:choice.id,reasoning_effort:choice.reasoning_effort});paint()}}
  else if(effort){bookReviewSaveModel({...state.selected,reasoning_effort:effort.dataset.chatEffortChoice});paint()}
  else if(event.target.closest('[data-chat-model-refresh]'))load(true);
 };
 // One document listener, replaced when the page is reopened.
 if(bookReviewBindModel.outside)document.removeEventListener('pointerdown',bookReviewBindModel.outside);
 bookReviewBindModel.outside=event=>{if(!control.contains(event.target))toggle(false)};
 document.addEventListener('pointerdown',bookReviewBindModel.outside);
 control.onkeydown=event=>{if(event.key==='Escape'&&!panel.hidden){event.preventDefault();event.stopPropagation();toggle(false);button.focus()}};
 paint();
}
function bookReviewDate(value){const date=new Date(value);return isNaN(date)?'':date.toLocaleString('da-DK',{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'})}
function bookReviewTitle(item){return item.title||item.module_title||(item.query?'Afsnit: '+item.query:'Rettelse')}
function bookReviewFileIcon(name){return typeof fileNameIcon==='function'?fileNameIcon(name):bookReviewDocIcon()}
function bookReviewOverview(item){
 const requirements=item.requirements||[],counts=status=>requirements.filter(row=>row.status===status).length;
 const problems=[...(item.missing||[]),...(item.errors||[])];
 if(problems.some(row=>row.severity))return ['stor','middel','lille'].map(level=>{
  const count=problems.filter(row=>(['stor','middel','lille'].includes(row.severity)?row.severity:'middel')===level).length;
  return `${count} ${level==='stor'&&count!==1?'store':level}`;
 }).join(' · ');
 return `${(item.missing||[]).length} mangler · ${(item.errors||[]).length} fejl`+(requirements.length?` · ${requirements.length} krav: ${counts('mangler')} ✗ ${counts('delvist')} ◐ ${counts('opfyldt')} ✓`:'');
}
// The file's own program logo (Word, PowerPoint, PDF …) from the original file name.
function bookReviewTypeIcon(name){return `<span class="book-review-type-icon" aria-hidden="true">${bookReviewFileIcon(name||'.docx')}</span>`}
function bookReviewOriginalName(item){return String(item.document||item.source||'').split('/').pop()}
function bookReviewTime(value){const date=new Date(value);return isNaN(date)?'':date.toLocaleString('da-DK',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})}
function bookReviewStatusPill(status){return `<span class="book-review-pill ${status.done?'is-done':'is-open'}">${status.done?'✓ ':''}${esc(status.text)}</span>`}
function bookReviewCounts(item){
 const requirements=item.requirements||[],met=requirements.filter(row=>row.status==='opfyldt').length;
 return {missing:(item.missing||[]).length,errors:(item.errors||[]).length,requirements:requirements.length,met};
}
function bookReviewCountPills(item){
 const c=bookReviewCounts(item);
 if(item.quick)return (item.grade?`<span class="book-review-pill is-grade">Karakter ${esc(item.grade.grade)}</span>`:'')+'<span class="book-review-pill is-neutral">Kun karakter</span>';
 return [item.grade?`<span class="book-review-pill is-grade">Karakter ${esc(item.grade.grade)}</span>`:'',c.errors?`<span class="book-review-pill is-error">${c.errors} fejl</span>`:'',c.missing?`<span class="book-review-pill is-missing">${c.missing} mangler</span>`:'',
  c.requirements?`<span class="book-review-pill ${c.met===c.requirements?'is-done':'is-neutral'}">${c.met}/${c.requirements} krav</span>`:'',
  !c.errors&&!c.missing?'<span class="book-review-pill is-done">✓ Ingen mangler</span>':''].join('');
}
// An empty upload zone shows an upload arrow; a chosen file shows its own program logo.
function bookReviewUploadIcon(){return '<svg class="book-review-upload-icon" viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 15V4m0 0-4 4m4-4 4 4"/><path d="M4 14v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/></svg>'}
// Two ways to have a paper looked at: the full correction, or only a grade with a short message and remarks in the text.
const BOOK_REVIEW_MODES=[['full','Fuld rettelse','Ret opgaven'],['grade','Kun karakter','Giv karakter']];
function bookReviewMode(){
 if(!bookReviewState.mode){try{bookReviewState.mode=localStorage.getItem('book-review-mode')==='grade'?'grade':'full'}catch{bookReviewState.mode='full'}}
 return bookReviewState.mode;
}
function bookReviewFormHtml(){
 const accept='.docx,.doc,.pdf,.txt,.md,.pptx,.ppt,.xlsx,.xls,.png,.jpg,.jpeg,.gif,.webp,.tif,.tiff';
 const field=(name,title,optional)=>`<div class="book-review-field"><span id="book-review-${name}-label">${title}</span><div class="book-review-drop" data-book-review-drop="${name}"><input type="file" name="${name}" accept="${accept}" ${optional?'':'required '}aria-labelledby="book-review-${name}-label" hidden><button type="button" class="book-review-file" data-book-review-choose="${name}" aria-label="Vælg ${optional?'lærerens krav':'din opgave'}"><span class="instruction-reference-icon" data-book-review-icon="${name}" aria-hidden="true">${bookReviewUploadIcon()}</span><span class="book-review-file-text"><strong data-book-review-file="${name}"></strong><small data-book-review-file-help="${name}"></small></span></button><button type="button" class="book-review-remove book-review-x" data-book-review-remove="${name}" aria-label="Fjern filen" title="Fjern filen" hidden>×</button></div></div>`;
 // The teacher's requirements may be several files; each new one is added to the list, never replacing the others.
 // Beside the upload: exam sets from the app's own Eksamen archive, picked in a window.
 const many=(name,title)=>`<div class="book-review-field"><span id="book-review-${name}-label">${title}</span><div class="book-review-drop book-review-drop-many" data-book-review-drop="${name}"><input type="file" name="${name}" accept="${accept}" multiple aria-labelledby="book-review-${name}-label" hidden><ul class="book-review-file-list" data-book-review-list="${name}" hidden></ul><p class="book-review-exam-note" data-book-review-exam-note role="status" hidden></p><div class="book-review-add"><button type="button" class="book-review-file" data-book-review-choose="${name}" aria-label="Tilføj lærerens krav"><span class="instruction-reference-icon" data-book-review-icon="${name}" aria-hidden="true">${bookReviewUploadIcon()}</span><span class="book-review-file-text"><strong data-book-review-file="${name}"></strong></span></button><button type="button" class="book-review-file book-review-archive" data-book-review-archive aria-haspopup="dialog"><span class="instruction-reference-icon" aria-hidden="true">${ico('book')}</span><span class="book-review-file-text"><strong>Vælg fra Eksamen</strong></span></button></div></div></div>`;
 return `<form class="book-review-form" data-book-review-form novalidate>
  <div class="book-review-uploads">${field('file','Din opgave',false)}${many('requirements_file','Lærerens krav (valgfrit)')}</div>
  <div class="book-review-mode-row"><div class="assignment-tabs book-review-mode" role="group" aria-label="Hvad vil du have?">${BOOK_REVIEW_MODES.map(([id,label])=>`<button type="button" data-book-review-mode="${id}" aria-pressed="${bookReviewMode()===id}" class="${bookReviewMode()===id?'selected':''}">${label}</button>`).join('')}</div></div>
  <div class="book-review-actions"><button type="submit" class="btn primary">${BOOK_REVIEW_MODES.find(([id])=>id===bookReviewMode())[2]}</button><div class="module-generation-model-control book-review-model-control" data-book-review-model><button type="button" class="btn module-generation-model-button" data-book-review-model-toggle aria-label="Vælg model og tænkeniveau" aria-haspopup="dialog" aria-expanded="false">${esc(bookReviewModelLabel())} ›</button><div class="module-generation-model-panel module-toolbar-panel" data-book-review-model-panel role="dialog" aria-label="Model til rettelsen" hidden></div></div><span class="book-review-status" role="status" aria-live="polite"></span></div>
 </form>`;
}
function bookReviewCorrectedName(item){return String(item.corrected?.path||'').split('/').pop()||'Rettet dokument'}
function bookReviewChangesText(item){const n=(item.corrected?.changes||[]).length;return n===1?'1 ændring':n+' ændringer'}
function bookReviewDay(value){const date=new Date(value);return isNaN(date)?'':date.toLocaleDateString('da-DK',{day:'numeric',month:'short'})}
function bookReviewDocIcon(){return '<span class="book-review-doc-icon" aria-hidden="true"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h6"/></svg></span>'}
function bookReviewListHtml(){
 // Not fetched is not the same as none: shown empty, it looked as if every correction was gone.
 if(!bookReviewState.reviews)return bookReviewState.listError?`<p class="book-review-none" role="alert">Dine rettelser kunne ikke hentes. ${esc(bookReviewState.listError)} <button type="button" class="btn" data-book-review-reload>Prøv igen</button></p>`:'<p class="book-review-none">Henter dine rettelser …</p>';
 const running=bookReviewState.jobs?.length||['queued','running'].includes(bookReviewState.job?.status);
 const view=bookReviewState.view,all=bookReviewState.reviews,withCorrection=all.filter(bookReviewHasCorrection);
 const tabs=`<div class="assignment-tabs book-review-tabs" role="group" aria-label="Dine rettelser">${BOOK_REVIEW_VIEWS.map(([id,label])=>`<button type="button" data-book-review-tab="${id}" aria-pressed="${view===id}" class="${view===id?'selected':''}">${label}<span>${id==='corrected'?withCorrection.length:all.length}</span></button>`).join('')}</div>`;
 // Dine opgaver: what the original holds of errors and omissions. Rettelser: the corrected copy and its changes.
 const pills=item=>view==='corrected'?(item.corrected?.open_path?bookReviewStatusPill({done:true,text:'Rettet · '+bookReviewChangesText(item)}):item.corrected_error?'<span class="book-review-pill is-error">Kunne ikke rettes</span>':'<span class="book-review-pill is-neutral">Retter …</span>')
  :bookReviewCountPills(item)+(item.corrected?.open_path?bookReviewStatusPill({done:true,text:'Rettet'}):'');
 const icon=item=>bookReviewTypeIcon(view==='corrected'&&item.corrected?.open_path?bookReviewCorrectedName(item):bookReviewOriginalName(item));
 const rows=(view==='corrected'?withCorrection:all).map(item=>`<div class="book-review-row-wrap"><button type="button" class="book-review-row" data-book-review-open="${esc(item.id)}" aria-pressed="${bookReviewState.shown===item.id}">${icon(item)}<span class="book-review-row-text"><strong>${esc(bookReviewTitle(item))}</strong><small>${esc([item.subject,bookReviewTime(view==='corrected'&&item.corrected?.created||item.created)].filter(Boolean).join(' · '))}</small><span class="book-review-pills">${pills(item)}</span></span></button><button type="button" class="book-review-row-x" data-book-review-delete="${esc(item.id)}" aria-label="Slet ${esc(bookReviewTitle(item))}" title="Slet rettelsen">×</button></div>`).join('');
 // An empty list says nothing; only Rettelser explains itself, when there are papers but none of them is corrected yet.
 const none=view==='corrected'&&all.length?'Ingen rettelser endnu. Åbn en opgave under Dine opgaver, og tryk Ret dokumentet.':'';
 return tabs+(rows?`<div class="book-review-rows">${rows}</div>`:none?`<p class="book-review-none">${none}</p>`:'');
}
function bookReviewRemark(item,row,type=''){
 const section=item.book_used===false||row.unchecked?null:(item.sections||[]).find(entry=>entry.id===row.section);
 const bookQuote=row.quote||(!row.evidence_unchecked&&row.evidence_kind==='bog'?row.evidence:'');
 const labels={krav:'Lærerens krav',opgave:'Opgaven'};
 // One labelled line per part: where, why, the source that documents it, and what to do.
 const line=(label,body,cls='')=>body?`<div class="book-review-line ${cls}"><dt>${label}</dt><dd>${body}</dd></div>`:'';
 let source='';
 if(section&&bookQuote)source=`<q>${esc(bookQuote)}</q><cite>${esc(section.title)}${section.book?' · '+esc(section.book):''}</cite>`;
 else if(!row.evidence_unchecked&&row.evidence&&Object.hasOwn(labels,row.evidence_kind))source=`<q>${esc(row.evidence)}</q><cite>${labels[row.evidence_kind]}</cite>`;
 else if(row.evidence_kind==='faglig'&&row.evidence)source=`${esc(row.evidence)}<cite>Faglig begrundelse</cite>`;
 if(row.requirement){
  const status=['opfyldt','delvist','mangler'].includes(row.status)?row.status:'mangler',marks={opfyldt:'✓',delvist:'◐',mangler:'✗'},names={opfyldt:'Opfyldt',delvist:'Delvist',mangler:'Mangler'};
  return `<li class="book-review-check is-${status}"><span class="book-review-check-mark" aria-label="${names[status]}">${marks[status]}</span><div><p class="book-review-check-title">${esc(row.requirement)}</p>${row.argument?`<p class="book-review-check-why">${esc(row.argument)}</p>`:''}${source?`<p class="book-review-check-source">${source}</p>`:''}</div></li>`;
 }
 const severity={stor:'Stor',middel:'Middel',lille:'Lille'},level=Object.hasOwn(severity,row.severity)?row.severity:'';
 const kind=type==='Fejl'?'is-error':type==='Mangler'?'is-missing':'is-step';
 const chips=type&&type!=='Næste skridt'?`<div class="book-review-chips"><span class="book-review-chip ${kind}">${esc(type)}</span>${level?`<span class="book-review-chip is-${level}">${severity[level]}</span>`:''}</div>`:'';
 const unchecked=item.book_used!==false&&(item.sections||[]).length&&row.unchecked?'<p class="book-review-unchecked">Henvisningen kunne ikke genfindes ordret i bogen</p>':'';
 return `<li class="book-review-card-item ${kind}${level?' sev-'+level:''}">${chips}<p class="book-review-item-title">${esc(row.text)}</p><dl class="book-review-lines">${line('I din tekst',row.where&&!row.where_unchecked?`<q>${esc(row.where)}</q>`:'')}${line('Hvorfor',row.argument?esc(row.argument):'')}${line('Kilde',source,'is-source')}${line('Sådan gør du',row.fix?esc(row.fix):'','is-fix')}</dl>${unchecked}</li>`;
}
// "Fra iBogen: Marketing – en grundbog i afsætning" or "Uden iBogen", written from the sections, not the long basis.
function bookReviewBasis(item,hasBook){
 if(!hasBook)return 'Uden iBogen';
 const books=[...new Set((item.sections||[]).map(section=>section.book).filter(Boolean))];
 return 'Fra iBogen'+(books.length?': '+books.join(', '):'');
}
function bookReviewProblems(item){
 // A requirement the original already met is nothing to fix; it stays out but keeps its number (K2 is the second requirement).
 // What the grade itself held against the paper follows as G1, G2 …, numbered as the app numbers it: the steps not reached, then the goals not met.
 return [['errors','E'],['missing','M'],['requirements','K'],['improvements','N']].flatMap(([key,prefix])=>(item[key]||[]).map((row,i)=>key==='requirements'&&row.status==='opfyldt'?null:({id:prefix+(i+1),text:row.text||row.requirement||'',before:key==='requirements'?({opfyldt:'✓ Opfyldt',delvist:'◐ Delvist',mangler:'✗ Mangler'}[row.status]||'✗ Mangler'):'✗'})).filter(Boolean)).concat([...(item.grade?.ladder||[]).filter(row=>row.reached===false&&row.why).map(row=>'Det holder besvarelsen fra '+row.grade+': '+row.why),...(item.grade?.goals||[]).filter(row=>['delvist','mangler'].includes(row.status)&&row.goal).map(row=>'Fagligt mål, der ikke er opfyldt: '+row.goal)].map((text,i)=>({id:'G'+(i+1),text,before:'✗'})));
}
// What the corrected document fixes, one line per point with how it was fixed. A correction made before the app
// recorded which change fixes which problem shows the changes themselves; it never claims "not fixed" without cause.
function bookReviewFixedList(item){
 const corrected=item.corrected||{},resolution=Array.isArray(corrected.resolution)?corrected.resolution:[];
 const problems=bookReviewProblems(item),title=id=>problems.find(row=>row.id===id)?.text||'';
 let rows=[],open=[];
 if(resolution.length){
  rows=resolution.filter(entry=>['rettet','delvist'].includes(entry.status)&&title(entry.id)).map(entry=>({mark:entry.status==='rettet'?'✓':'◐',part:entry.status==='delvist',title:title(entry.id),why:entry.why||''}));
  open=resolution.filter(entry=>entry.status==='ikke rettet'&&title(entry.id)).map(entry=>title(entry.id));
 }else rows=(corrected.changes||[]).map(change=>({mark:'✓',part:false,title:change.reason||'Rettet i teksten',why:'',before:change.before,after:change.after}));
 if(!rows.length&&!open.length)return '';
 const list=rows.map(row=>`<li class="${row.part?'is-part':''}"><span class="book-review-fixed-mark" aria-hidden="true">${row.mark}</span><div><p class="book-review-fixed-title">${esc(row.title)}</p>${row.why?`<p class="book-review-fixed-why">${esc(row.why)}</p>`:''}${row.after!==undefined?`<p class="book-review-fixed-change">${row.before?`<del>${esc(row.before)}</del> → `:''}<ins>${esc(row.after)}</ins></p>`:''}</div></li>`).join('');
 return `${rows.length?`<h5 class="book-review-fixed-heading">Det er rettet <span class="book-review-count-badge">${rows.length}</span></h5><ul class="book-review-fixed">${list}</ul>`:''}${open.length?`<h5 class="book-review-fixed-heading">Mangler stadig <span class="book-review-count-badge">${open.length}</span></h5><ul class="book-review-still">${open.map(text=>`<li>${esc(text)}</li>`).join('')}</ul>`:''}`;
}
// "Dine rettelser" has two sections: Dine opgaver (the original as uploaded, with every error and omission marked)
// and Rettelser (the corrected copy, every change marked with why the new text is right).
const BOOK_REVIEW_VIEWS=[['original','Dine opgaver'],['corrected','Rettelser']];
bookReviewState.view=(()=>{try{return localStorage.getItem('book-review-view')==='corrected'?'corrected':'original'}catch{return 'original'}})();
function bookReviewSetView(view){
 bookReviewState.view=view==='corrected'?'corrected':'original';
 try{localStorage.setItem('book-review-view',bookReviewState.view)}catch{}
}
// Word, PowerPoint, Excel, PDF and text can be corrected; a PDF's corrected copy is a Word file.
const BOOK_REVIEW_EDITABLE=/\.(docx|pptx|xlsx|pdf|txt|md)$/i;
function bookReviewHasCorrection(item){return !!(item.corrected?.open_path||item.corrected_error||(bookReviewState.jobs||[]).some(job=>job.review_id===item.id))}
// The document text, fetched once per file version and kept while the app is open.
const bookReviewDocuments=new Map();
function bookReviewDocument(item,which){
 const key=[item.id,which,which==='corrected'?item.corrected?.created||'':item.created].join(' ');
 if(!bookReviewDocuments.has(key))bookReviewDocuments.set(key,api('book-review',{action:'document',id:item.id,which},30000).catch(error=>{bookReviewDocuments.delete(key);throw error}));
 return bookReviewDocuments.get(key);
}
// Where a quote sits in a paragraph, compared as the server compares (quotes, dashes, spaces and case alike).
function bookReviewFind(text,quote){
 const needle=bookReviewComparable(String(quote||'')).norm.trim();if(needle.length<3)return null;
 const hay=bookReviewComparable(String(text||'')),at=hay.norm.indexOf(needle);if(at<0)return null;
 return [hay.map[at],hay.map[at+needle.length-1]+1];
}
// marks: [{quote,kind,label,note}] — each found quote is highlighted with its number, and its note follows the paragraph.
function bookReviewDocumentHtml(result,marks,looseTitle='Ikke knyttet til et sted i teksten'){
 const rows=result.rows||[],placed=new Set(),byRow=new Map();
 marks.forEach((mark,index)=>{
  for(const row of rows){const span=bookReviewFind(row.text,mark.quote);if(!span)continue;
   const list=byRow.get(row.id)||[];if(list.some(other=>span[0]<other.span[1]&&other.span[0]<span[1]))continue;
   list.push({...mark,index,span});byRow.set(row.id,list);placed.add(index);break}
 });
 let group='';
 const body=rows.map(row=>{
  const found=(byRow.get(row.id)||[]).sort((a,b)=>a.span[0]-b.span[0]);
  let html='',at=0;
  for(const mark of found){html+=esc(row.text.slice(at,mark.span[0]))+`<mark class="review-doc-mark ${mark.kind}" id="review-mark-${mark.index}">${esc(row.text.slice(mark.span[0],mark.span[1]))}<sup>${esc(mark.label)}</sup></mark>`;at=mark.span[1]}
  html+=esc(row.text.slice(at));
  // Slides and PDF pages get a divider; a spreadsheet cell shows where it is.
  const page=/^(Slide|Side) \d+$/.test(row.style||'')?row.style.replace(/^Slide/,'Dias'):'';
  const divider=page&&page!==group?`<p class="review-doc-page">${esc(page)}</p>`:'';if(page)group=page;
  const cell=/!/.test(row.style||'')?`<span class="review-doc-cell">${esc(row.style.split('!').pop())}</span>`:'';
  const tag=row.role==='heading'?'h5':'p',cls=row.role==='question'?' is-question':row.role==='table'&&!cell?' is-table':'';
  const notes=found.map(mark=>`<li class="review-doc-note ${mark.kind}"><span class="review-doc-note-label">${esc(mark.label)}</span><div>${mark.note}</div></li>`).join('');
  return `${divider}<${tag} class="review-doc-row${cls}">${cell}${html||'&nbsp;'}</${tag}>${notes?`<ul class="review-doc-notes">${notes}</ul>`:''}`;
 }).join('');
 const loose=marks.map((mark,index)=>placed.has(index)?'':`<li class="review-doc-note ${mark.kind}"><span class="review-doc-note-label">${esc(mark.label)}</span><div>${mark.note}</div></li>`).join('');
 return `${result.note?`<p class="book-review-small">${esc(result.note)}</p>`:''}${rows.length?`<div class="review-doc-page-body" tabindex="0" role="region" aria-label="${esc(result.name||'Dokumentet')}">${body}</div>`:''}${loose?`<h5 class="book-review-fixed-heading">${esc(looseTitle)}</h5><ul class="review-doc-notes is-loose">${loose}</ul>`:''}`;
}
// The original: errors (F1 …) and omissions (M1 …) at the words they are about, each with why and how to fix it.
const BOOK_REVIEW_VERDICTS={'Meget godt':'is-great','Godt':'is-good','Fint':'is-fine','Ikke så godt':'is-weak'};
// "Kun karakter": the teacher's short remarks (K1 …), each at the words it is about, with its verdict and one line of reason.
function bookReviewRemarkNote(row){return `<p class="review-doc-note-title"><span class="book-review-chip ${BOOK_REVIEW_VERDICTS[row.verdict]||'is-fine'}">${esc(row.verdict)}</span> ${esc(row.comment)}</p>`}
function bookReviewOriginalMarks(item){
 if(item.quick)return (item.remarks||[]).map((row,i)=>({quote:row.where,kind:BOOK_REVIEW_VERDICTS[row.verdict]||'is-fine',label:'K'+(i+1),group:row.verdict,note:bookReviewRemarkNote(row)}));
 const line=(label,text)=>text?`<p><strong>${label}:</strong> ${esc(text)}</p>`:'';
 const rows=[...(item.errors||[]).map((row,i)=>({row,kind:'is-error',label:'F'+(i+1),type:'Fejl'})),...(item.missing||[]).map((row,i)=>({row,kind:'is-missing',label:'M'+(i+1),type:'Mangler'}))];
 const marks=rows.map(({row,kind,label,type})=>({quote:row.where&&!row.where_unchecked?row.where:'',kind,label,group:type,
  note:`<p class="review-doc-note-title"><span class="book-review-chip ${kind}">${type}</span> ${esc(row.text)}</p>${line('Hvorfor',row.argument)}${line('Sådan gør du',row.fix)}`}));
 return marks;
}
// The corrected copy: each change where its new text now stands, with the old text, why it is right and what it fixes.
function bookReviewCorrectedMarks(item){
 const problems=bookReviewProblems(item),resolution=Array.isArray(item.corrected?.resolution)?item.corrected.resolution:[];
 return (item.corrected?.changes||[]).map((change,i)=>{
  const fixes=(change.fixes||[]).map(id=>problems.find(row=>row.id===id)).filter(Boolean);
  const why=[change.reason,...(change.fixes||[]).map(id=>resolution.find(entry=>entry.id===id)?.why)].filter((text,j,all)=>text&&all.indexOf(text)===j);
  return {quote:change.after,kind:change.kind==='insert_after'?'is-added':'is-changed',label:'R'+(i+1),group:change.kind==='insert_after'?'Tilføjet':'Ændret',
   note:`<p class="review-doc-note-title">${change.before?`<del>${esc(change.before)}</del> → `:'<span class="book-review-chip is-step">Tilføjet</span> '}<ins>${esc(change.after)}</ins>${change.where?` <span class="review-doc-cell">${esc(change.where)}</span>`:''}</p>${why.length?`<p><strong>Derfor er det rigtigt:</strong> ${why.map(text=>esc(/[.!?]$/.test(text.trim())?text.trim():text.trim()+'.')).join(' ')}</p>`:''}${fixes.length?`<p class="book-review-small">Retter ${fixes.map(row=>esc(row.text)).join(' · ')}</p>`:''}`};
 });
}
// Word and PDF files are shown as their own pages, exactly as Word draws them (appendices, figures and formulas),
// with each remark laid over the words it is about. Other files, and a Mac that cannot draw the pages, get the text view.
const BOOK_REVIEW_PAGED=/\.(docx|doc|pdf)$/i;
const bookReviewPageSets=new Map();
function bookReviewPageSet(item,which){
 const key=[item.id,which,which==='corrected'?item.corrected?.created||'':item.created].join(' ');
 if(!bookReviewPageSets.has(key))bookReviewPageSets.set(key,api('book-review',{action:'pages',id:item.id,which},240000).catch(error=>{bookReviewPageSets.delete(key);throw error}));
 return bookReviewPageSets.get(key);
}
// Every word of the pages in reading order, compared as the server compares, each character knowing its page, line and word.
function bookReviewPageText(pages){
 let text='';const at=[];
 pages.forEach((page,p)=>(page.runs||[]).forEach((run,r)=>{
  (run.w||[]).forEach((piece,k)=>{for(const char of String(piece[0])){text+=char;at.push([p,r,k])}});
  text+=' ';at.push(null);
 }));
 return {...bookReviewComparable(text),at};
}
// Where a quote stands: one box per line it covers, in fractions of its page. A long quote that is not found word
// for word (a formula or a line break in the middle) is looked for by its first words.
function bookReviewLocate(pages,index,quote){
 const words=bookReviewComparable(String(quote||'')).norm.trim().split(' ').filter(Boolean);
 if(words.length<2)return null;
 let found=-1,length=0;
 for(const count of [words.length,8,5,3]){
  if(count>words.length||(count<words.length&&words.length<=count))continue;
  const needle=words.slice(0,count).join(' ');
  if(needle.length<8&&count<words.length)continue;
  found=index.norm.indexOf(needle);length=needle.length;
  if(found>=0)break;
 }
 if(found<0)return null;
 const lines=new Map();
 for(let i=index.map[found];i<=index.map[found+length-1];i++){
  const ref=index.at[i];if(!ref)continue;
  const key=ref[0]+' '+ref[1],run=pages[ref[0]].runs[ref[1]],piece=run.w[ref[2]];
  const line=lines.get(key)||{page:ref[0],left:1,right:0,run};
  line.left=Math.min(line.left,piece[1]);line.right=Math.max(line.right,piece[1]+piece[2]);lines.set(key,line);
 }
 const boxes=[...lines.values()].map(line=>({page:line.page,x:line.run.b[0]+line.left*line.run.b[2],y:line.run.b[1],w:(line.right-line.left)*line.run.b[2],h:line.run.b[3]}));
 return boxes.length?boxes:null;
}
// The remarks in the order they are met in the document; those that stand nowhere (something is missing) come last.
function bookReviewPlaced(pages,marks){
 const index=bookReviewPageText(pages);
 const placed=marks.map((mark,i)=>({...mark,i,boxes:mark.quote?bookReviewLocate(pages,index,mark.quote):null}));
 const where=mark=>mark.boxes?[mark.boxes[0].page,mark.boxes[0].y,mark.boxes[0].x]:[Infinity,mark.i,0];
 return placed.sort((a,b)=>{const x=where(a),y=where(b);return x[0]-y[0]||x[1]-y[1]||x[2]-y[2]});
}
function bookReviewPagedHtml(pages,placed){
 const groups=[...new Set(placed.map(mark=>mark.group))];
 const chips=placed.length?`<button type="button" class="book-review-chip is-all" data-review-filter="" aria-pressed="true">Alle ${placed.length}</button>`+groups.map(group=>{const some=placed.filter(mark=>mark.group===group);return `<button type="button" class="book-review-chip ${some[0].kind}" data-review-filter="${esc(group)}" aria-pressed="false">${some.length} × ${esc(group.toLowerCase())}</button>`}).join(''):'';
 const percent=value=>(value*100).toFixed(3)+'%';
 const sheets=pages.map((page,p)=>{
  const hits=placed.flatMap(mark=>(mark.boxes||[]).filter(box=>box.page===p).map((box,n)=>`<button type="button" class="review-hit ${mark.kind}" data-review-hit="${mark.i}" style="left:${percent(box.x)};top:${percent(box.y)};width:${percent(box.w)};height:${percent(box.h)}" aria-label="${esc(mark.label+' '+mark.group)}">${box===mark.boxes[0]?`<sup>${esc(mark.label)}</sup>`:''}</button>`)).join('');
  return `<figure class="review-page" style="--ratio:${page.width}/${page.height}"><div class="review-sheet"><img src="${esc(page.vector||page.image)}"${page.vector?` data-fallback="${esc(page.image)}"`:''} alt="Side ${page.page}" decoding="async" loading="${p>1?'lazy':'eager'}">${hits}</div><figcaption>Side ${page.page} af ${pages.length}</figcaption></figure>`;
 }).join('');
 const nav=placed.length?`<div class="review-nav"><div class="review-nav-filters" role="group" aria-label="Vis kun">${chips}</div><div class="review-nav-row"><div class="review-nav-current" data-review-current aria-live="polite"></div><div class="review-nav-step"><button type="button" class="review-nav-arrow" data-review-step="-1" aria-label="Forrige kommentar">‹</button><span data-review-count></span><button type="button" class="review-nav-arrow" data-review-step="1" aria-label="Næste kommentar">›</button></div></div></div>`:'';
 return `<div class="review-paged">${nav}<div class="review-pages" tabindex="0" role="region" aria-label="Dokumentet">${sheets}</div></div>`;
}
// The chips choose which remarks are stepped through and jump to the first; the arrows go to the next and the one before.
function bookReviewBindPaged(holder,placed){
 const root=holder.querySelector('.review-paged'),pages=root.querySelector('.review-pages');
 root.querySelectorAll('img[data-fallback]').forEach(img=>{img.onerror=()=>{img.onerror=null;img.src=img.dataset.fallback}});
 if(!placed.length)return;
 const state={filter:'',at:0};
 const shown=()=>placed.filter(mark=>!state.filter||mark.group===state.filter);
 const paint=scroll=>{
  const list=shown(),mark=list[Math.min(state.at,list.length-1)];
  root.querySelectorAll('[data-review-filter]').forEach(chip=>chip.setAttribute('aria-pressed',String(chip.dataset.reviewFilter===state.filter)));
  root.querySelectorAll('.review-hit').forEach(hit=>{const on=Number(hit.dataset.reviewHit)===mark.i;hit.classList.toggle('is-current',on);hit.classList.toggle('is-dim',!!state.filter&&!list.some(one=>one.i===Number(hit.dataset.reviewHit)))});
  root.querySelector('[data-review-current]').innerHTML=`<span class="review-doc-note-label">${esc(mark.label)}</span><div>${mark.note}${mark.boxes?'':'<p class="book-review-small">Står ikke et bestemt sted i teksten.</p>'}</div>`;
  root.querySelector('[data-review-count]').textContent=(Math.min(state.at,list.length-1)+1)+' / '+list.length;
  const hit=root.querySelector(`.review-hit[data-review-hit="${mark.i}"]`);
  if(scroll&&hit){const top=hit.getBoundingClientRect().top-pages.getBoundingClientRect().top+pages.scrollTop-pages.clientHeight*.3;pages.scrollTo({top:Math.max(0,top),behavior:'smooth'})}
 };
 root.onclick=event=>{
  const chip=event.target.closest('[data-review-filter]'),step=event.target.closest('[data-review-step]'),hit=event.target.closest('.review-hit');
  if(chip){state.filter=chip.dataset.reviewFilter;state.at=0;paint(true)}
  else if(step){const count=shown().length;state.at=(Math.min(state.at,count-1)+Number(step.dataset.reviewStep)+count)%count;paint(true)}
  else if(hit){const i=Number(hit.dataset.reviewHit);if(!shown().some(mark=>mark.i===i))state.filter='';state.at=shown().findIndex(mark=>mark.i===i);paint(false)}
 };
 pages.onkeydown=event=>{if(event.key==='ArrowRight'||event.key==='ArrowLeft'){event.preventDefault();root.querySelector(`[data-review-step="${event.key==='ArrowRight'?1:-1}"]`).click()}};
 paint(false);
}
function bookReviewPaintDocuments(view){
 view?.querySelectorAll('[data-review-document]').forEach(holder=>{
  const item=(bookReviewState.reviews||[]).find(entry=>entry.id===view.dataset.bookReviewView),which=holder.dataset.reviewDocument;if(!item)return;
  holder.innerHTML='<p class="book-review-small">Henter dokumentet …</p>';
  const marks=which==='corrected'?bookReviewCorrectedMarks(item):bookReviewOriginalMarks(item);
  const asText=()=>bookReviewDocument(item,which).then(result=>{if(holder.isConnected)holder.innerHTML=which==='corrected'?bookReviewDocumentHtml(result,bookReviewCorrectedMarks(item),'Ændringer, der ikke kunne vises i teksten'):bookReviewDocumentHtml(result,bookReviewOriginalMarks(item),item.quick?'Kommentarer til helheden':undefined)})
   .catch(error=>{if(holder.isConnected)holder.innerHTML=`<p class="notice">${esc(error.message)}</p>`});
  if(!BOOK_REVIEW_PAGED.test(which==='corrected'?bookReviewCorrectedName(item):bookReviewOriginalName(item))){asText();return}
  bookReviewPageSet(item,which).then(result=>{
   if(!holder.isConnected)return;
   const placed=bookReviewPlaced(result.pages,marks);
   holder.innerHTML=bookReviewPagedHtml(result.pages,placed);bookReviewBindPaged(holder,placed);
  }).catch(()=>{if(holder.isConnected)asText()});
 });
}
// Karaktergiveren: the grade the AI lands on, why, the walk through the subject's goals, and what it was measured against
// (the ministry's læreplan and vejledning for the subject). A paper on an exam set is marked as that exam.
function bookReviewGradeHtml(item){
 const grade=item.grade,exam=item.exam||null,basis=exam||item.grading||{};if(!grade)return '';
 const marks={opfyldt:'✓',delvist:'◐',mangler:'✗'},names={opfyldt:'Opfyldt',delvist:'Delvist',mangler:'Mangler'};
 const goals=(grade.goals||[]).map(row=>`<li class="book-review-check is-${esc(row.status)}"><span class="book-review-check-mark" aria-label="${names[row.status]||''}">${marks[row.status]||''}</span><div><p class="book-review-check-title">${esc(row.goal)}</p>${row.argument?`<p class="book-review-check-why">${esc(row.argument)}</p>`:''}</div></li>`).join('');
 // The steps the grade was reached by: each grade above it with what keeps the paper from it, and the grade itself with what carries it.
 const ladder=(grade.ladder||[]).map(row=>`<li class="book-review-check is-${row.reached?'opfyldt':'mangler'}"><span class="book-review-check-mark" aria-label="${row.reached?'Nået':'Ikke nået'}">${row.reached?'✓':'✗'}</span><div><p class="book-review-check-title">${row.reached?'Derfor '+esc(row.grade):'Derfor ikke '+esc(row.grade)}</p>${row.why?`<p class="book-review-check-why">${esc(row.why)}</p>`:''}</div></li>`).join('');
 // Only an https address becomes a link (app.js's safeUrl); any other source is named as plain text.
 const sources=(basis.criteria||[]).map(source=>{const url=safeUrl(source.url);return url==='#'?esc(source.title):`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(source.title)}</a>`}).join(' · ');
 const against=[exam?'eksamenssættet'+((exam.sets||[]).length?' '+exam.sets.join(', '):''):(item.requirements||[]).length?'opgaven og lærerens krav':'opgaven',sources?'Undervisningsministeriets bedømmelseskriterier':'7-trinsskalaen',item.book_used!==false&&(item.sections||[]).length?'bogen':''].filter(Boolean);
 return `<section class="book-review-grade" aria-label="Karakterbud"><div class="book-review-grade-top"><div class="book-review-grade-mark"><strong>${esc(grade.grade)}</strong><span>Karakterbud</span></div><div class="book-review-grade-text"><h4>${exam?'Skriftlig eksamen'+(exam.subject?' i '+esc(exam.subject):''):'Karakter'+(basis.subject?' efter '+esc(basis.subject):'')}</h4>${grade.reason?`<p>${esc(grade.reason)}</p>`:''}</div></div>
  ${ladder?`<details class="book-review-grade-goals" open><summary>Hvorfor ${esc(grade.grade)}</summary><ul class="book-review-checklist">${ladder}</ul></details>`:''}
  ${goals?`<details class="book-review-grade-goals" open><summary>Karaktergennemgang efter de faglige mål <span class="book-review-count-badge">${grade.goals.length}</span></summary><ul class="book-review-checklist">${goals}</ul></details>`:''}
  ${grade.next_step?`<div class="book-review-grade-next"><strong>Det skal der til for næste karakter</strong><p>${esc(grade.next_step)}</p></div>`:''}
  <p class="book-review-small">Målt mod ${esc(against.join(', ').replace(/, ([^,]*)$/,' og $1'))}.${sources?' Kilder: '+sources+'.':''} ${esc(basis.certainty||'')}</p></section>`;
}
function bookReviewHtml(item){
 const hasBook=item.book_used!==false&&(item.sections||[]).length>0;
 const counts=bookReviewCounts(item);
 const rank=row=>({stor:0,middel:1,lille:2}[row.severity]??1);
 const problems=[...(item.errors||[]).map(row=>({row,type:'Fejl'})),...(item.missing||[]).map(row=>({row,type:'Mangler'}))].sort((a,b)=>rank(a.row)-rank(b.row));
 const priorities=Array.isArray(item.priorities)?item.priorities.filter(text=>typeof text==='string'&&text.trim()).slice(0,3):[];
 const section=(cls,title,count,body)=>body?`<section class="book-review-block ${cls}"><h4>${title}${count!==''?`<span class="book-review-count-badge">${count}</span>`:''}</h4>${body}</section>`:'';
 // At a glance: errors, omissions and requirements met, each as a tile.
 // At a glance: errors, omissions and requirements met, each a tile that folds its own list out below and in again.
 const open=kind=>bookReviewFolds.has(item.id+':'+kind);
 const byRank=rows=>[...rows].sort((a,b)=>rank(a)-rank(b));
 const folds=[['errors','is-error',counts.errors,'Fejl',`<ul class="book-review-cards">${byRank(item.errors||[]).map(row=>bookReviewRemark(item,row,'Fejl')).join('')}</ul>`],
  ['missing','is-missing',counts.missing,'Mangler',`<ul class="book-review-cards">${byRank(item.missing||[]).map(row=>bookReviewRemark(item,row,'Mangler')).join('')}</ul>`],
  ...(counts.requirements?[['requirements',counts.met===counts.requirements?'is-done':'is-neutral',`${counts.met}/${counts.requirements}`,'Krav opfyldt',`<ul class="book-review-checklist">${(item.requirements||[]).map(row=>bookReviewRemark(item,row)).join('')}</ul>`]]:[])];
 const empty=value=>value===0;
 const tiles=`<div class="book-review-tiles">${folds.map(([kind,cls,value,label])=>`<button type="button" class="book-review-tile ${cls}" data-review-fold="${kind}" aria-expanded="${open(kind)}" aria-controls="review-fold-${esc(item.id)}-${kind}" ${empty(value)?'disabled':''}><strong>${value}</strong><span>${label}</span>${empty(value)?'':`<span class="book-review-tile-arrow" aria-hidden="true">${ico('arrow')}</span>`}</button>`).join('')}</div>${folds.map(([kind,,value,label,body])=>empty(value)?'':`<section class="book-review-fold" id="review-fold-${esc(item.id)}-${kind}" data-review-fold-panel="${kind}" aria-label="${label}" ${open(kind)?'':'hidden'}>${body}</section>`).join('')}`;
 const model=item.model?bookReviewModelState().models?.find(entry=>entry.id===item.model)?.name||'':'';
 const meta=[item.subject,bookReviewTime(item.created),bookReviewBasis(item,hasBook),model].filter(Boolean).map(text=>`<span>${esc(text)}</span>`).join('');
 const hero=`<header class="book-review-hero">${bookReviewTypeIcon(bookReviewOriginalName(item))}<div class="book-review-hero-text"><h3>${esc(bookReviewTitle(item))}</h3><p class="book-review-meta">${meta}</p></div></header>`;
 if(item.quick){
  // Only the grade: the mark with the teacher's message, then the remarks where they belong in the paper.
  const remarks=item.remarks||[],tally=Object.keys(BOOK_REVIEW_VERDICTS).map(verdict=>{const n=remarks.filter(row=>row.verdict===verdict).length;return n?`<span class="book-review-chip ${BOOK_REVIEW_VERDICTS[verdict]}">${n} × ${esc(verdict.toLowerCase())}</span>`:''}).join('');
  const list=`<ul class="review-doc-notes is-loose">${bookReviewOriginalMarks(item).map(mark=>`<li class="review-doc-note ${mark.kind}"><span class="review-doc-note-label">${esc(mark.label)}</span><div>${mark.note}</div></li>`).join('')}</ul>`;
  return `<article class="book-review-view is-quick" data-book-review-view="${esc(item.id)}">${hero}${bookReviewGradeHtml(item)}${(item.notes||[]).map(note=>`<p class="notice">${esc(note)}</p>`).join('')}${section('is-remarks','Lærerens kommentarer',remarks.length,item.original_open_path?'<div class="review-doc" data-review-document="original"></div>':`<div class="book-review-chips">${tally}</div>`+list)}
  <div class="book-review-footer">${item.document?`<button type="button" class="btn" data-book-review-again="${esc(item.id)}">Ret igen</button>`:''}<button type="button" class="btn text book-review-delete" data-book-review-delete="${esc(item.id)}">Slet rettelsen</button></div></article>`;
 }
 const header=`${hero}${bookReviewGradeHtml(item)}${tiles}${item.summary?`<div class="book-review-summary"><strong>Samlet vurdering</strong><p>${esc(item.summary)}</p></div>`:''}`;
 const editable=BOOK_REVIEW_EDITABLE.test(item.document||''),view=bookReviewState.view;
 const corrected=item.corrected;
 const activeJob=(bookReviewState.jobs||[]).find(job=>job.review_id===item.id)||(['queued','running'].includes(bookReviewState.job?.status)&&bookReviewState.job.review_id===item.id?bookReviewState.job:null);
 const card=(original)=>`<button type="button" class="book-review-corrected-card" data-book-review-${original?'original':'corrected'}="${esc(item.id)}">${bookReviewTypeIcon(original?bookReviewOriginalName(item):bookReviewCorrectedName(item))}<span class="book-review-corrected-text"><strong>${esc(original?bookReviewOriginalName(item):bookReviewCorrectedName(item))}</strong></span><span class="btn primary">Åbn ${original?'original':'rettet'}</span></button>`;
 const problemsById=bookReviewProblems(item);
 const pending=activeJob?'<p class="book-review-apply-status" role="status">Skriver rettelserne ind …</p>':`${item.corrected_error?`<p class="notice">${esc(item.corrected_error)}</p>`:''}${editable&&(!corrected?.open_path||item.corrected_error)?`<button type="button" class="btn primary" data-book-review-apply="${esc(item.id)}">${item.corrected_error||/\.(docx|txt|md)$/i.test(item.document||'')?'Prøv igen':'Ret dokumentet'}</button>`:!editable?'<p class="book-review-small">Kun Word, PowerPoint, Excel, PDF og tekstfiler kan rettes automatisk.</p>':''}<p class="book-review-apply-status" role="status" aria-live="polite"></p>`;
 const changes=(corrected?.changes||[]).length;
 const correctedNotes=(corrected?.notes||[]).map(note=>`<p class="notice">${esc(note)}</p>`).join('');
 const goto=(target,label)=>`<button type="button" class="btn" data-book-review-goto="${target}" data-book-review-goto-id="${esc(item.id)}">${label}</button>`;
 // Rettelser: the corrected copy with each change and why it is right; then what is fixed and what is still open.
 const documentHtml=section('book-review-document is-corrected','Rettelsen',corrected?.open_path?changes:'',`${corrected?.open_path?card(false)+'<div class="review-doc" data-review-document="corrected"></div>'+bookReviewFixedList(item)+correctedNotes:''}${pending}`);
 // Dine opgaver: the original as uploaded, every error and omission marked where it is.
 const originalDocument=item.original_open_path?'<div class="review-doc" data-review-document="original"></div>':'';
 const toCorrection=corrected?.open_path?`<div class="book-review-goto">${goto('corrected','Se rettelsen ('+bookReviewChangesText(item)+')')}</div>`:`<div class="book-review-document">${pending}</div>`;
 const priorityHtml=section('is-priorities','Det vigtigste at rette','',priorities.length?`<ol class="book-review-priorities">${priorities.map(text=>`<li>${esc(text)}</li>`).join('')}</ol>`:'');
 // The errors, omissions and requirements fold out from their tiles at the top; here only when there is nothing to fix.
 const problemHtml=problems.length||(item.requirements||[]).some(row=>['mangler','delvist'].includes(row.status))?'':section('is-clear','Det skal du rette','','<p class="book-review-all-clear">✓ Ingen fejl eller mangler fundet</p>');
 const requirements='';
 const steps=(item.improvements||[]).length?section('is-steps','Næste skridt',item.improvements.length,`<ul class="book-review-cards">${item.improvements.map(row=>bookReviewRemark(item,row,'Næste skridt')).join('')}</ul>`):'';
 const good=(item.correct||[]).length?section('is-good','Det er godt','',`<ul class="book-review-good">${item.correct.map(row=>`<li><span aria-hidden="true">✓</span><div><p>${esc(row.text)}</p>${row.argument?`<small>${esc(row.argument)}</small>`:''}</div></li>`).join('')}</ul>`):'';
 const notes=(item.notes||[]).map(note=>`<p class="notice">${esc(note)}</p>`).join('');
 const outside=hasBook&&/[\p{L}\p{N}]{3}/u.test(item.outside_book||'')?section('is-outside','Står ikke i de afsnit, der er læst','',`<p>${esc(item.outside_book)}</p>`):'';
 // Only the sections the correction used, each a book card as in the timetable: cover, title and an arrow; the page folds out below.
 const usedSections=(hasBook?item.sections:[]).filter(entry=>entry.cited&&entry.url);
 const sections=usedSections.map(entry=>`<li class="book-review-section module-resource module-book-resource" data-review-section="${esc(entry.id)}"><div class="module-book-summary module-book-heading-toggle"><span class="module-book-icon">${moduleBookLogo({})}</span><div class="module-book-summary-content"><span class="book-review-id">${esc(entry.id)}</span><h4 class="module-book-title"><button type="button" class="module-book-reading-toggle" data-review-read="${esc(entry.url)}" aria-expanded="false" aria-label="Vis bogindhold: ${esc(entry.title)}"><span>${esc(entry.title)}</span>${ico('arrow')}</button></h4><p class="module-source-from">Fra ${esc(entry.book||'bogen')}</p></div></div><div class="book-review-reading" hidden></div></li>`).join('');
 const unread=(item.unread||[]).length?`<details class="book-review-block"><summary>Ikke læst (${item.unread.length})</summary><ul>${item.unread.map(row=>`<li>${esc(row.title)} (${esc(row.reason)})</li>`).join('')}</ul></details>`:'';
 return `<article class="book-review-view" data-book-review-view="${esc(item.id)}">${view==='corrected'?`${hero}${documentHtml}<div class="book-review-goto">${goto('original','Se din opgave med fejl og mangler')}</div>`:`${header}${notes}${section('is-original','Din opgave','',(item.original_open_path?card(true):'')+originalDocument+priorityHtml+problemHtml+requirements)}${toCorrection}${steps}${good}${outside}`}
  ${usedSections.length?`<details class="book-review-block book-review-book-details"><summary>Afsnit fra iBogen, der er brugt (${usedSections.length})</summary><ol class="book-review-sections module-resources">${sections}</ol></details>`:''}${hasBook?unread:''}
  <div class="book-review-footer">${item.document?`<button type="button" class="btn" data-book-review-again="${esc(item.id)}">Ret igen</button>`:''}<button type="button" class="btn text book-review-delete" data-book-review-delete="${esc(item.id)}">Slet rettelsen</button></div></article>`;
}
// Which tiles are folded out, per correction, while the app is open.
const bookReviewFolds=new Set();
function bookReviewToggleFold(button){
 const view=button.closest('[data-book-review-view]'),kind=button.dataset.reviewFold,panel=view?.querySelector(`[data-review-fold-panel="${kind}"]`);if(!panel)return;
 const open=panel.hidden;panel.hidden=!open;button.setAttribute('aria-expanded',String(open));
 const key=view.dataset.bookReviewView+':'+kind;open?bookReviewFolds.add(key):bookReviewFolds.delete(key);
}
function bookReviewPage(){
 // The app redraws the open page whenever Lectio data changes. The upload form is then left alone: rebuilding it
 // threw the chosen files away and made the page stutter. Only the list, the shown correction and Retter nu follow.
 const shown=$('#content .book-review-page');
 if(shown?.isConnected){bookReviewShowPage();bookReviewPaintList();bookReviewPaintShown();bookReviewPaintProgress();return}
 $('#content').innerHTML=`${typeof nytMount==='function'?`<nav class="exam-sections" aria-label="Opgaveretter">${[['review','Ret en opgave'],['teacher','Lærernes rettelser']].map(([id,label])=>`<button type="button" class="exam-section" data-book-review-page="${id}">${label}</button>`).join('')}</nav><section class="nyt" id="bookReviewTeacher" aria-label="Lærernes rettelser" hidden></section>`:''}<div class="book-review-page"><section class="module-panel book-review-card" aria-label="Ret en opgave"><header class="module-panel-heading"><h3>Ret en opgave</h3></header><div class="book-review-panel-body">${bookReviewFormHtml()}</div></section><section class="module-panel book-review-card book-review-progress" aria-label="Retter nu" data-book-review-progress hidden><header class="module-panel-heading"><h3>Retter nu</h3></header><div class="book-review-panel-body"></div></section><section class="module-panel book-review-card book-review-history" aria-label="Dine rettelser"><header class="module-panel-heading"><h3>Dine rettelser</h3></header><div class="book-review-panel-body"><div class="book-review-list" data-book-review-list>${bookReviewListHtml()}</div><div data-book-review-shown></div></div></section></div>`;
 document.querySelectorAll('[data-book-review-page]').forEach(button=>{button.onclick=()=>{bookReviewState.page=button.dataset.bookReviewPage;bookReviewShowPage()}});
 bookReviewShowPage();bookReviewGuardDrops();
 bookReviewBind($('#content'));bookReviewPaintShown();bookReviewPaintProgress();
 bookReviewLoad();
}
// The two tabs. The form is hidden, never removed, so chosen files stay in it.
function bookReviewShowPage(){
 const teacher=$('#bookReviewTeacher');if(!teacher)return;
 const on=bookReviewState.page==='teacher';teacher.hidden=!on;$('#content .book-review-page').hidden=on;
 document.querySelectorAll('[data-book-review-page]').forEach(button=>button.setAttribute('aria-pressed',String((button.dataset.bookReviewPage==='teacher')===on)));
 if(on&&!teacher.firstChild)nytMount(teacher,'teacher');
}
function bookReviewOnPage(){return typeof page!=='undefined'&&page==='opgaveretter'&&!!document.querySelector('.book-review-page')}
// The form's list of requirement files carries data-book-review-list too, and comes first on the page: ask for the history's own list.
function bookReviewPaintList(){const node=document.querySelector('.book-review-list[data-book-review-list]');if(node)node.innerHTML=bookReviewListHtml()}
function bookReviewPaintShown(){
 const node=document.querySelector('[data-book-review-shown]');if(!node)return;
 const item=(bookReviewState.reviews||[]).find(entry=>entry.id===bookReviewState.shown);
 const key=item?JSON.stringify([item.id,bookReviewState.view,item.corrected,item.corrected_error,bookReviewState.job?.status]):'';
 if(node.dataset.reviewShowing===key)return;
 node.dataset.reviewShowing=key;node.innerHTML=item?bookReviewHtml(item):'';
 const view=node.querySelector('[data-book-review-view]');
 bookReviewPrepareSections(view);bookReviewPaintDocuments(view);
}
function bookReviewLoad(){
 bookReviewState.listError='';
 return api('book-review',{action:'list'},30000).then(list=>{bookReviewState.reviews=list.reviews||[];bookReviewState.jobs=list.jobs||[];if(bookReviewState.jobs.length&&!['queued','running'].includes(bookReviewState.job?.status))bookReviewFollow(bookReviewState.jobs[0]);if(bookReviewOnPage()){bookReviewPaintList();bookReviewPaintShown()}return list}).catch(error=>{bookReviewState.listError=error.message||'Prøv igen om lidt.';if(bookReviewOnPage())bookReviewPaintList()});
}
// "Retter nu": the section above Dine rettelser while a correction is under way. It names the file, how long it has
// taken, where in the work the app is (the stages), and each thing it has done with the time it began.
const BOOK_REVIEW_STAGES=['Læser opgaven','Finder emnet','Slår op i bogen','Retter besvarelsen','Skriver rettelserne ind'];
const BOOK_REVIEW_APPLY_STAGES=['Skriver rettelserne ind','Tjekker dokumentet'];
const BOOK_REVIEW_GRADE_STAGES=['Læser opgaven','Finder faget','Giver karakter'];
function bookReviewStage(job){
 const steps=[...(job.steps||[]).map(step=>step.text),job.step||''];
 if(job.kind==='apply')return steps.some(text=>/^Tjekker dokumentet/.test(text))?1:0;
 if(job.mode==='grade')return steps.some(text=>/^Giver karakter/.test(text))?2:steps.some(text=>/^Finder opgavens emne/.test(text))?1:0;
 let stage=0;
 for(const text of steps){
  const at=/^Finder opgavens emne/.test(text)?1:/^(Finder og læser afsnittene|Søger i iBogen)/.test(text)?2:/^Retter din besvarelse op mod/.test(text)?3:/^(Skriver rettelserne ind|Tjekker dokumentet)/.test(text)?4
   // "Retter din opgave" is both the first thing said and, without a book, the correction itself.
   :/^Retter din opgave/.test(text)&&stage>=1?3:0;
  stage=Math.max(stage,at);
 }
 return stage;
}
function bookReviewElapsed(started,now=Date.now()){
 const seconds=Math.max(0,Math.round((now-new Date(started).getTime())/1000));
 if(!Number.isFinite(seconds))return '';
 return seconds<60?seconds+' sek.':Math.floor(seconds/60)+' min. '+String(seconds%60).padStart(2,'0')+' sek.';
}
function bookReviewProgressHtml(job){
 if(!job||!(['queued','running'].includes(job.status)||job.status==='error'))return '';
 const failed=job.status==='error',apply=job.kind==='apply',stages=apply?BOOK_REVIEW_APPLY_STAGES:job.mode==='grade'?BOOK_REVIEW_GRADE_STAGES:BOOK_REVIEW_STAGES,at=bookReviewStage(job);
 const clock=value=>{const date=new Date(value);return isNaN(date)?'':date.toLocaleTimeString('da-DK',{hour:'2-digit',minute:'2-digit',second:'2-digit'})};
 const track=stages.map((name,i)=>`<li class="${i<at?'is-done':i===at?(failed?'is-failed':'is-active'):''}"${i===at?' aria-current="step"':''}><span class="book-review-stage-dot" aria-hidden="true">${i<at?'✓':i+1}</span><span>${name}</span></li>`).join('');
 const steps=job.steps||[],log=steps.map((step,i)=>`<li class="${i===steps.length-1&&!failed?'is-now':''}"><time>${esc(clock(step.at))}</time><span>${esc(step.text)}</span></li>`).join('');
 const head=[apply?'Retter dokumentet':job.mode==='grade'?'Kun karakter':'',!apply&&job.exam?'Eksamen i '+esc(job.exam):'',job.started?`<span data-book-review-elapsed="${esc(job.started)}">${esc(bookReviewElapsed(job.started))}</span>`:''].filter(Boolean).join(' · ');
 return `<div class="book-review-progress-top">${bookReviewTypeIcon(job.name||'.docx')}<div class="book-review-progress-text"><strong>${esc(job.name||'Din opgave')}</strong><small>${head}</small></div><span class="book-review-progress-state ${failed?'is-failed':'is-running'}">${failed?'Stoppet':'<i aria-hidden="true"></i>I gang'}</span></div>
  <ol class="book-review-stages" aria-label="Hvor langt appen er">${track}</ol>
  <p class="book-review-progress-now" role="status" aria-live="polite">${failed?esc(job.error||'Rettelsen kunne ikke laves. Prøv igen.'):esc(job.step||'Venter')+' …'}</p>
  ${log?`<details class="book-review-progress-log"${steps.length>1?' open':''}><summary>Det har appen gjort (${steps.length})</summary><ol>${log}</ol></details>`:''}`;
}
function bookReviewPaintProgress(){
 const section=document.querySelector('[data-book-review-progress]');if(!section)return;
 const html=bookReviewProgressHtml(bookReviewState.job);
 section.hidden=!html;
 const body=section.querySelector('.book-review-panel-body');
 // The log may be folded in by the reader: keep it as it is while the rest is redrawn.
 const log=body.querySelector('.book-review-progress-log'),folded=log&&!log.open;
 body.innerHTML=html;
 if(folded)body.querySelector('.book-review-progress-log')?.removeAttribute('open');
 clearInterval(bookReviewPaintProgress.timer);
 if(html&&bookReviewState.job.status!=='error')bookReviewPaintProgress.timer=setInterval(()=>{
  const node=document.querySelector('[data-book-review-elapsed]');
  if(!node){clearInterval(bookReviewPaintProgress.timer);return}
  node.textContent=bookReviewElapsed(node.dataset.bookReviewElapsed);
 },1000);
}
function bookReviewFollow(job,status){
 bookReviewState.job=job;bookReviewPaintList();bookReviewPaintProgress();
 // One follow at a time: a second one started (a new correction) ends the first, which overwrote the job.
 const epoch=bookReviewFollow.epoch=(bookReviewFollow.epoch||0)+1;
 // A status call the app did not answer (a timeout, the app busy for a moment) does not end the correction, which goes
 // on on the server: three in a row are waited out. An answer from the server (the correction is gone) ends it at once.
 let missed=0;
 const tick=async()=>{
  if(epoch!==bookReviewFollow.epoch)return;
  let state;try{state=await api('book-review',{action:'status',id:job.id},30000);missed=0}
  catch(error){if(error.status===undefined&&++missed<4){setTimeout(tick,2500);return}state={...job,status:'error',error:error.message}}
  if(epoch!==bookReviewFollow.epoch)return;
  bookReviewState.job=state;
  const live=status?.isConnected?status:document.querySelector('.book-review-apply-status')||document.querySelector('.book-review-status');
  // What is going on is shown in the section "Retter nu"; the line by the button stays empty unless something went wrong.
  // Without that section (a correction started from elsewhere) the line itself says the step.
  if(live)live.textContent=state.status==='error'?state.error:['queued','running'].includes(state.status)&&!document.querySelector('[data-book-review-progress]')?(state.step||'Retter')+' …':'';
  bookReviewPaintProgress();
  if(['queued','running'].includes(state.status)){setTimeout(tick,2500);return}
  if(state.review_id)bookReviewState.shown=state.review_id;
  // A finished correction of the document is shown under Rettelser, with its changes.
  if(state.status==='done'&&state.kind==='apply')bookReviewSetView('corrected');
  // A grade alone has no corrected copy: it is shown under Dine opgaver.
  if(state.status==='done'&&state.mode==='grade')bookReviewSetView('original');
  await bookReviewLoad();
  const button=document.querySelector('[data-book-review-form] [type=submit]');if(button)button.disabled=false;
  document.querySelectorAll('[data-book-review-apply]').forEach(button=>button.disabled=false);
  if(state.status==='done'){
   if(bookReviewOnPage()){if(live)live.textContent='';document.querySelector('.book-review-view')?.scrollIntoView?.({block:'start',behavior:'smooth'})}
   else toast('Din besvarelse er rettet. Åbn Opgaveretter for at se rettelsen.');
  }
 };
 setTimeout(tick,1500);
}
const bookReviewSections=new Map();
function bookReviewSection(reviewId,url){
 const key=reviewId+' '+url;
 if(!bookReviewSections.has(key))bookReviewSections.set(key,api('book-review',{action:'section',id:reviewId,url},30000).catch(error=>{bookReviewSections.delete(key);throw error}));
 return bookReviewSections.get(key);
}
// The cards' covers come with their pages, fetched as soon as the correction is shown.
function bookReviewPrepareSections(view){
 view?.querySelectorAll('.book-review-section [data-review-read]').forEach(button=>bookReviewSection(view.dataset.bookReviewView,button.dataset.reviewRead).then(result=>{
  const icon=button.closest('.book-review-section')?.querySelector('.module-book-icon');
  if(icon&&result.cover&&icon.isConnected)icon.innerHTML=`<img class="module-book-logo module-book-cover" src="${esc(result.cover)}" alt="${esc(result.book||'Bogforside')}">`;
 }).catch(()=>{}));
}
async function bookReviewShowSection(button){
 const card=button.closest('.book-review-section'),holder=card?.querySelector('.book-review-reading'),view=button.closest('[data-book-review-view]');if(!holder||!view)return;
 const open=button.getAttribute('aria-expanded')!=='true';
 button.setAttribute('aria-expanded',String(open));button.setAttribute('aria-label',(open?'Skjul':'Vis')+' bogindhold: '+(button.textContent||'').trim());
 holder.hidden=!open;
 if(!open||holder.dataset.loaded)return;
 holder.innerHTML='<p class="book-review-small">Henter afsnittet …</p>';
 try{
  const result=await bookReviewSection(view.dataset.bookReviewView,button.dataset.reviewRead);
  holder.dataset.loaded='1';
  // The book page arrives cleaned by the app (clean_reading_html) and is shown as a lesson shows a book page.
  holder.innerHTML=`<div class="module-inline-reading book-review-book">${result.source_mode==='ibog'&&typeof ibogBar==='function'?ibogBar(result):''}<div class="module-theory-scroll" tabindex="0" role="region" aria-label="Bogindhold: ${esc(result.title||'')}">${(result.items||[]).map(item=>`<article class="book-reading-section">${String(item.html).replace(/<img /g,'<img loading="lazy" decoding="async" ')}</article>`).join('')}</div></div>`;
  // Shown as the timetable shows a book page: the book's colour, figures that open large, "Sidens indhold" and full screen.
  const region=holder.querySelector('.book-review-book'),reader=region.querySelector('.module-theory-scroll');
  if(result.source_mode==='ibog'&&typeof paintBookColor==='function')paintBookColor(region,result.cover);
  reader.querySelectorAll('img').forEach(img=>{img.tabIndex=0;img.setAttribute('role','button');img.setAttribute('aria-label','Se figur i stor størrelse');img.onclick=()=>showImageViewer(img)});
  if(typeof bindBookLinks==='function')bindBookLinks(reader,button.dataset.reviewRead);
  if(typeof makeFullscreenable==='function')makeFullscreenable(region);
  const item=(bookReviewState.reviews||[]).find(entry=>entry.id===view.dataset.bookReviewView);
  bookReviewMarkUsed(reader,item?bookReviewUsedQuotes(item,card.dataset.reviewSection):[]);
  holder.scrollIntoView?.({block:'nearest',behavior:'smooth'});
 }catch(error){holder.innerHTML=`<p class="notice">${esc(error.message)}</p>`}
}
// What the correction used from one book section: each remark's verified quote (errors, omissions, requirements, next steps, what is good).
function bookReviewUsedQuotes(item,sectionId){
 if(!item||!sectionId||item.book_used===false)return [];
 const groups=[['errors','Fejl'],['missing','Mangler'],['requirements','Lærerens krav'],['improvements','Næste skridt'],['correct','Det er godt']];
 const seen=new Set();
 return groups.flatMap(([key,label])=>(item[key]||[]).filter(row=>row.section===sectionId&&row.quote&&!row.unchecked).map(row=>({quote:row.quote,label,text:row.requirement||row.text||''})))
  .filter(entry=>!seen.has(entry.quote)&&seen.add(entry.quote));
}
// The book text compared as the server checks a quote (book_review.comparable): the same letters whatever quotes,
// dashes, spaces and case. `map` gives each compared character's place in the original text.
function bookReviewComparable(text){
 let norm='',map=[],space=false;
 for(let i=0;i<text.length;i++){
  let c=text[i];
  if(c==='\u00ad')continue;
  if(/\s/.test(c)){if(norm&&!space){norm+=' ';map.push(i);space=true}continue}
  c=c.normalize('NFKC').toLowerCase().replace(/[‘’‚‛′`´]/g,"'").replace(/[“”„‟«»″]/g,'"').replace(/[‐-―−]/g,'-');
  for(const part of c){norm+=part;map.push(i)}space=false;
 }
 return {norm,map};
}
// Marks each used quote in yellow in the book page and puts "Brugt i rettelsen" beside "Sidens indhold": its
// entries, in bold yellow, jump to their marks the way the page's contents jump to its headings.
function bookReviewMarkUsed(reader,quotes){
 if(!reader||!quotes.length||typeof highlightTextNodes!=='function'||typeof highlightWrap!=='function')return;
 const found=[];
 quotes.forEach((entry,index)=>{
  const {text}=highlightTextNodes(reader),{norm,map}=bookReviewComparable(text);
  const parts=entry.quote.split(/\s*(?:…|\.\.\.|\[…\])\s*/).map(part=>bookReviewComparable(part.replace(/^[\s"'“”„«»‘’]+|[\s"'“”„«»‘’]+$/g,'')).norm).filter(Boolean);
  let from=0;const ranges=[];
  for(const part of parts){const at=norm.indexOf(part,from);if(at<0)return;ranges.push([map[at],map[at+part.length-1]+1]);from=at+part.length}
  const id='review-used-'+index;
  // Wrapped from the end, so the earlier ranges keep their places in the text.
  ranges.reverse().forEach(([start,end])=>highlightWrap(reader,start,end,'yellow',id));
  reader.querySelectorAll(`mark[data-highlight="${id}"]`).forEach(mark=>{mark.className='review-used';delete mark.dataset.highlight;mark.dataset.reviewUsed=String(index)});
  found.push({...entry,index});
 });
 if(!found.length)return;
 const menu=document.createElement('details');menu.className='ibog-toc review-used-toc';
 menu.innerHTML=`<summary class="ibog-toc-label"><span>Brugt i rettelsen</span><span class="ibog-toc-count">${found.length}</span></summary><ol>${found.map(entry=>`<li data-review-used-jump="${entry.index}" tabindex="0" role="link"><span><strong>${esc(entry.quote)}</strong><small>${esc(entry.label)}${entry.text?' · '+esc(entry.text):''}</small></span></li>`).join('')}</ol>`;
 const head=reader.querySelector('.ibog-head'),contents=head?.querySelector(':scope > .ibog-toc');
 if(head)head.insertBefore(menu,contents||null);
 else{const row=document.createElement('div');row.className='ibog-head review-used-head';row.appendChild(menu);reader.prepend(row)}
 menu.querySelectorAll('[data-review-used-jump]').forEach(row=>{
  row.onclick=()=>{const mark=reader.querySelector(`mark[data-review-used="${row.dataset.reviewUsedJump}"]`);if(mark)scrollToBookSection(mark);menu.removeAttribute('open')};
  row.onkeydown=event=>{if(event.key==='Enter'){event.preventDefault();row.click()}};
 });
 // Closes when the reader clicks elsewhere, like "Sidens indhold".
 const closing=new AbortController();
 document.addEventListener('pointerdown',event=>{if(!menu.isConnected){closing.abort();return}if(menu.open&&!menu.contains(event.target))menu.removeAttribute('open')},{signal:closing.signal});
}
function bookReviewFileError(file){
 if(!/\.(docx|doc|pdf|txt|md|pptx|ppt|xlsx|xls|png|jpe?g|gif|webp|tiff?)$/i.test(file.name))return 'Filtypen kan ikke læses. Brug Word, PDF, PowerPoint, Excel, tekst eller et billede.';
 return file.size>15*1024*1024?'Hver fil må højst være 15 MB.':'';
}
function bookReviewGuardDrops(){
 if(bookReviewGuardDrops.bound)return;
 bookReviewGuardDrops.bound=true;
 for(const type of ['dragover','drop'])document.addEventListener(type,event=>{if(bookReviewOnPage())event.preventDefault()});
}
function bookReviewBind(root){
 const form=root.querySelector('[data-book-review-form]');
 if(form&&!form.dataset.reviewBound){
  form.dataset.reviewBound='1';
  bookReviewBindModel(form);
  const status=form.querySelector('.book-review-status'),button=form.querySelector('[type=submit]');
  if(['queued','running'].includes(bookReviewState.job?.status))button.disabled=true;
  // Keep actual File objects for both input and drop; WebKit need not allow assigning input.files.
  // One assignment file; the teacher's requirements are a growing list, so adding files never drops earlier ones.
  // The chosen files are kept with the page's state, so they are still there when the page is opened again.
  const selected=bookReviewState.selected||(bookReviewState.selected={file:null,requirements:[]});
  const same=(a,b)=>a.name===b.name&&a.size===b.size&&a.lastModified===b.lastModified;
  const setFiles=(files,target)=>{
   if(!files.length)return;
   if(target==='file'&&files.length>1){status.textContent='Vælg én fil til din opgave. Læg lærerens krav i feltet ved siden af.';return}
   const error=files.map(bookReviewFileError).find(Boolean);
   if(error){status.textContent=error;return}
   let rest=files;
   // Dropped on the card: the first file is the assignment while none is chosen; everything else is requirements.
   if(target==='file'||(!target&&!selected.file)){setFile(rest[0]);rest=rest.slice(1)}
   const added=rest.filter(file=>!selected.requirements.some(old=>same(old,file)));
   if(selected.requirements.length+added.length>BOOK_REVIEW_REQUIREMENTS){status.textContent='Højst 10 filer med lærerens krav.';return}
   if(added.length){selected.requirements=[...selected.requirements,...added];paintRequirements()}
   status.textContent='';
  };
  const setFile=file=>{
   selected.file=file;
   form.elements.file.value='';
   form.querySelector('[data-book-review-file="file"]').textContent=file?.name||'';
   form.querySelector('[data-book-review-drop="file"]')?.classList?.toggle?.('has-file',!!file);
   form.querySelector('[data-book-review-icon="file"]').innerHTML=file?bookReviewFileIcon(file.name):bookReviewUploadIcon();
   form.querySelector('[data-book-review-file-help="file"]').textContent='';
   form.querySelector('[data-book-review-remove="file"]').hidden=!file;
  };
  const paintRequirements=()=>{
   const files=selected.requirements,list=form.querySelector('[data-book-review-list="requirements_file"]');
   form.elements.requirements_file.value='';
   list.hidden=!files.length;
   list.innerHTML=files.map((file,i)=>file.exam?`<li class="book-review-file-row is-exam">${file.icon}<span class="book-review-file-name">${esc(file.name)}<small>${esc(file.detail)}</small></span><button type="button" class="book-review-remove book-review-x" data-book-review-remove-requirement="${i}" aria-label="Fjern ${esc(file.name)}" title="Fjern">×</button></li>`
    :`<li class="book-review-file-row"><span class="instruction-reference-icon" aria-hidden="true">${bookReviewFileIcon(file.name)}</span><span class="book-review-file-name">${esc(file.name)}</span><button type="button" class="book-review-remove book-review-x" data-book-review-remove-requirement="${i}" aria-label="Fjern ${esc(file.name)}" title="Fjern">×</button></li>`).join('');
   form.querySelector('[data-book-review-drop="requirements_file"]')?.classList?.toggle?.('has-file',!!files.length);
   form.querySelector('[data-book-review-file="requirements_file"]').textContent=files.length?'Tilføj flere filer':'';
   const note=form.querySelector('[data-book-review-exam-note]'),exams=files.filter(one=>one.exam);
   if(note){note.hidden=!exams.length;note.innerHTML=bookReviewExamNote(exams)}
  };
  form.querySelector('[data-book-review-list="requirements_file"]').onclick=event=>{
   const remove=event.target.closest?.('[data-book-review-remove-requirement]');if(!remove)return;
   selected.requirements=selected.requirements.filter((_,i)=>i!==Number(remove.dataset.bookReviewRemoveRequirement));
   paintRequirements();status.textContent='';
  };
  form.querySelector('[data-book-review-remove="file"]').onclick=()=>{setFile(null);status.textContent=''};
  form.onclick=event=>{
   const choice=event.target.closest?.('[data-book-review-mode]');if(!choice)return;
   const mode=BOOK_REVIEW_MODES.find(([id])=>id===choice.dataset.bookReviewMode)||BOOK_REVIEW_MODES[0];
   bookReviewState.mode=mode[0];try{localStorage.setItem('book-review-mode',mode[0])}catch{}
   form.querySelectorAll?.('[data-book-review-mode]').forEach(one=>{const on=one.dataset.bookReviewMode===mode[0];one.setAttribute('aria-pressed',String(on));one.classList.toggle('selected',on)});
   button.textContent=mode[2];
  };
  // The window opens with the sets already chosen marked; what it returns replaces them, the uploaded files stay.
  const archive=form.querySelector('[data-book-review-archive]');
  if(archive)archive.onclick=async()=>{
   const uploads=selected.requirements.filter(one=>!one.exam);
   const chosen=await bookReviewPickExams(selected.requirements.filter(one=>one.exam),BOOK_REVIEW_REQUIREMENTS-uploads.length);
   if(!chosen)return;
   selected.requirements=[...uploads,...chosen];paintRequirements();status.textContent='';
  };
  for(const name of ['file','requirements_file']){
   const input=form.elements[name],zone=form.querySelector(`[data-book-review-drop="${name}"]`),target=name==='file'?'file':'requirements';
   input.onchange=()=>setFiles(Array.from(input.files||[]),target);
   form.querySelector(`[data-book-review-choose="${name}"]`).onclick=()=>input.click();
   zone.ondragover=event=>{event.preventDefault();event.stopPropagation();zone.classList.add('is-dragging')};
   zone.ondragleave=event=>{if(!zone.contains(event.relatedTarget))zone.classList.remove('is-dragging')};
   zone.ondrop=event=>{event.preventDefault();event.stopPropagation();zone.classList.remove('is-dragging');form.classList.remove('is-dragging');setFiles(Array.from(event.dataTransfer?.files||[]),target)};
  }
  if(selected.file)setFile(selected.file);
  if(selected.requirements.length)paintRequirements();
  const dropCard=form.closest('.book-review-card')||form;
  dropCard.ondragover=event=>{event.preventDefault();form.classList.add('is-dragging')};
  dropCard.ondragleave=event=>{if(!dropCard.contains(event.relatedTarget))form.classList.remove('is-dragging')};
  dropCard.ondrop=event=>{event.preventDefault();form.classList.remove('is-dragging');setFiles(Array.from(event.dataTransfer?.files||[]))};
  form.onsubmit=async event=>{
   event.preventDefault();
   // Uploaded files are sent with their content; an exam set only by its id, and the app reads its file itself.
   const sent=selected.requirements,file=selected.file,requirements=sent.filter(one=>!one.exam),exam_sets=sent.filter(one=>one.exam).map(one=>one.exam);
   if(!file){status.textContent='Upload din opgave som fil.';return}
   const error=[file,...requirements].map(bookReviewFileError).find(Boolean);if(error){status.textContent=error;return}
   if([file,...requirements].reduce((sum,one)=>sum+one.size,0)>25*1024*1024){status.textContent='Filerne må tilsammen højst være 25 MB.';return}
   button.disabled=true;status.textContent='Læser filerne …';
   try{
    const read=file=>new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]||'');reader.onerror=()=>reject(Error('Filen kunne ikke læses.'));reader.readAsDataURL(file)});
    const [data,...requirements_data]=await Promise.all([file,...requirements].map(read));
    const requirements_files=requirements.map((one,i)=>({name:one.name,data:requirements_data[i]}));
    const job=await api('book-review',{action:'start',name:file.name,data,requirements_files,...(exam_sets.length?{exam_sets}:{}),...(bookReviewMode()==='grade'?{mode:'grade'}:{}),...await bookReviewModelPayload()},120000);
    // The paper is now being corrected in Retter nu below: the upload is empty again, ready for the next one. One chosen
    // while this was sent stays.
    selected.requirements=selected.requirements.filter(one=>!sent.includes(one));setFile(selected.file===file?null:selected.file);paintRequirements();
    bookReviewFollow(job,status);
   }catch(error){status.textContent=error.message;button.disabled=false}
  };
 }
 const history=root.querySelector('.book-review-page');
 if(history&&!history.dataset.reviewBound){
  history.dataset.reviewBound='1';
  history.addEventListener('click',async event=>{
   if(event.target.closest('[data-book-review-reload]')){bookReviewLoad();bookReviewPaintList();return}
   const tab=event.target.closest('[data-book-review-tab]');
   if(tab){bookReviewSetView(tab.dataset.bookReviewTab);bookReviewPaintList();bookReviewPaintShown();return}
   const goto=event.target.closest('[data-book-review-goto]');
   if(goto){bookReviewSetView(goto.dataset.bookReviewGoto);bookReviewState.shown=goto.dataset.bookReviewGotoId;bookReviewPaintList();bookReviewPaintShown();document.querySelector('.book-review-view')?.scrollIntoView?.({block:'start',behavior:'smooth'});return}
   const open=event.target.closest('[data-book-review-open]');
   if(open){bookReviewState.shown=bookReviewState.shown===open.dataset.bookReviewOpen?'':open.dataset.bookReviewOpen;bookReviewPaintList();bookReviewPaintShown();return}
   const apply=event.target.closest('[data-book-review-apply]');
   if(apply){
    const status=apply.closest('.book-review-document').querySelector('.book-review-apply-status');
    apply.disabled=true;
    try{const job=await api('book-review',{action:'apply',id:apply.dataset.bookReviewApply,...await bookReviewModelPayload()},30000);bookReviewFollow(job,status)}
    catch(error){status.textContent=error.message;apply.disabled=false}
    return;
   }
   // Ret igen: the same paper marked once more, as the marking is today; it is followed in "Retter nu" like a new upload.
   const again=event.target.closest('[data-book-review-again]');
   if(again){
    again.disabled=true;
    try{const job=await api('book-review',{action:'again',id:again.dataset.bookReviewAgain,...await bookReviewModelPayload()},120000);bookReviewFollow(job,null)}
    catch(error){toast(error.message);again.disabled=false}
    return;
   }
   const original=event.target.closest('[data-book-review-original]');
   if(original){const item=(bookReviewState.reviews||[]).find(entry=>entry.id===original.dataset.bookReviewOriginal);if(item?.original_open_path)openLocalDocument(item.original_open_path,bookReviewOriginalName(item));return}
   const corrected=event.target.closest('[data-book-review-corrected]');
   if(corrected){bookReviewOpenCorrected(corrected.dataset.bookReviewCorrected);return}
   const fold=event.target.closest('[data-review-fold]');if(fold){bookReviewToggleFold(fold);return}
   const read=event.target.closest('[data-review-read]')||(!event.target.closest('button,a,details,summary,input')&&event.target.closest('.book-review-section .module-book-summary')?.querySelector('[data-review-read]'));
   if(read){bookReviewShowSection(read);return}
   const remove=event.target.closest('[data-book-review-delete]');
   if(remove){
    if(!await bookReviewConfirmDelete(remove.dataset.bookReviewDelete))return;
    try{
     await api('book-review',{action:'delete',id:remove.dataset.bookReviewDelete},30000);
     bookReviewState.reviews=(bookReviewState.reviews||[]).filter(entry=>entry.id!==remove.dataset.bookReviewDelete);
     // Only the correction deleted closes; one being read below stays open.
     if(bookReviewState.shown===remove.dataset.bookReviewDelete)bookReviewState.shown='';bookReviewPaintList();bookReviewPaintShown();
    }catch(error){toast(error.message)}
   }
  });
 }

}
// The most files and exam sets the teacher's requirements may hold together.
const BOOK_REVIEW_REQUIREMENTS=10;
// One exam set as a row in the teacher's requirements: its company's logo, its name, and where it is from.
function bookReviewExamEntry(set,subject,showSubject=true){
 const parts=examTileParts(set);
 return {exam:set.id,subject:subject.name,criteria:!!subject.criteria,name:parts.name||set.title,detail:[showSubject?subject.name:'',parts.mock?'Terminsprøve':'',...parts.variants,set.year].filter(Boolean).join(' · '),icon:examAvatar(set,parts.name||set.title)};
}
// What choosing an exam set means, said under the list: which subject's exam the paper is marked as, and against what.
function bookReviewExamNote(exams){
 if(!exams.length)return '';
 const first=exams[0],others=[...new Set(exams.map(one=>one.subject))].filter(name=>name!==first.subject);
 // Only the subject, and what is out of the ordinary: no criteria for the subject, or sets from another subject.
 return `<strong>Eksamen i ${esc(first.subject)}</strong>`+(first.criteria?'':' · uden ministeriets kriterier')+(others.length?` · ${esc(others.join(' og '))} kun som krav`:'');
}
// Eksamen's own archive in a window: search or pick a subject, tick one or more sets, and add them.
// Resolves with the chosen sets, or null when the window is closed without adding.
async function bookReviewPickExams(current,limit){
 showDialog('Vælg fra Eksamen','<div class="review-exam-picker"><p class="book-review-small" role="status">Henter eksamenssættene …</p></div>');
 const dialog=$('#detail'),sequence=dialogSequence,box=$('#detailBody').querySelector('.review-exam-picker');
 dialog.classList.add('review-exam-dialog');
 return new Promise(resolve=>{
  let settled=false;
  const finish=value=>{if(settled)return;settled=true;dialog.removeEventListener('close',cancel);dialog.classList.remove('review-exam-dialog');resolve(value);if(dialog.open&&sequence===dialogSequence)dialog.close()};
  const cancel=()=>finish(null);
  dialog.addEventListener('close',cancel,{once:true});
  // Another window opened on top takes the dialog over: this choice is then given up.
  dialog._lectioTransientCleanup=cancel;
  (async()=>{
   let data=examState.data;
   try{if(!data){data=await api('exams',{action:'list'},30000);examState.data=data}}
   catch(error){if(!settled)box.innerHTML=`<p class="notice">${esc(error.message)}</p>`;return}
   if(settled)return;
   const subjects=(data.subjects||[]).map(subject=>({name:subject.name,criteria:subject.criteria,sets:subject.sets.filter(set=>set.requirement)})).filter(subject=>subject.sets.length);
   if(!subjects.length){box.innerHTML='<p class="book-review-none">Der er ingen eksamenssæt på denne Mac. Læg dem ind under Eksamen først.</p>';return}
   const picked=new Map(current.map(entry=>[entry.exam,entry]));
   const state={subject:subjects[0].name,query:''};
   box.innerHTML=`<input type="search" class="review-exam-search" placeholder="Søg efter et eksamenssæt" aria-label="Søg efter et eksamenssæt" autocomplete="off"><div class="review-exam-body"></div><footer class="review-exam-footer"><span class="review-exam-count" role="status"></span><button type="button" class="btn" data-review-exam-cancel>Annuller</button><button type="button" class="btn primary" data-review-exam-add>Tilføj</button></footer>`;
   const body=box.querySelector('.review-exam-body'),count=box.querySelector('.review-exam-count'),search=box.querySelector('.review-exam-search');
   const tile=(set,subject,withSubject)=>{
    const entry=bookReviewExamEntry(set,subject,withSubject),on=picked.has(set.id);
    return `<button type="button" class="exam-tile review-exam-tile" data-review-exam="${esc(set.id)}" data-review-exam-subject="${esc(subject.name)}" aria-pressed="${on}" title="${esc([set.title,set.date,set.label].filter(Boolean).join(' · '))}">${entry.icon}<span class="exam-tile-text"><span class="exam-tile-name" lang="da">${esc(entry.name)}</span>${entry.detail?`<span class="exam-tile-line">${esc(entry.detail)}</span>`:''}</span><span class="review-exam-check" aria-hidden="true">✓</span></button>`;
   };
   const paintCount=(note='')=>{count.textContent=note||(picked.size===1?'1 eksamenssæt valgt':picked.size+' eksamenssæt valgt')};
   const paint=()=>{
    const words=state.query.toLowerCase().split(/\s+/).filter(Boolean);
    // A search looks through every subject; without one, the chosen subject's sets are shown.
    const found=words.length?subjects.flatMap(subject=>subject.sets.filter(set=>words.every(word=>[subject.name,set.title,set.tile?.name,set.year,set.label].join(' ').toLowerCase().includes(word))).map(set=>tile(set,subject,true)))
     :subjects.filter(subject=>subject.name===state.subject).flatMap(subject=>subject.sets.map(set=>tile(set,subject,false)));
    const chips=words.length?'':`<nav class="exam-subjects" aria-label="Fag">${subjects.map(subject=>{const n=subject.sets.filter(set=>picked.has(set.id)).length;return `<button type="button" class="exam-subject" data-review-exam-pick-subject="${esc(subject.name)}" aria-pressed="${subject.name===state.subject}">${esc(subject.name)}${n?` <small>${n} valgt</small>`:''}</button>`}).join('')}</nav>`;
    body.innerHTML=chips+(found.length?`<div class="exam-tiles review-exam-tiles">${found.join('')}</div>`:'<p class="book-review-none">Ingen eksamenssæt passer til søgningen.</p>');
   };
   search.oninput=()=>{state.query=search.value.trim();paint();body.scrollTop=0};
   box.onclick=event=>{
    const subject=event.target.closest('[data-review-exam-pick-subject]');
    if(subject){state.subject=subject.dataset.reviewExamPickSubject;paint();body.scrollTop=0;return}
    const chosen=event.target.closest('[data-review-exam]');
    if(chosen){
     const id=chosen.dataset.reviewExam,name=chosen.dataset.reviewExamSubject;
     if(picked.has(id))picked.delete(id);
     else if(picked.size>=limit){paintCount(limit>0?`Højst ${limit} eksamenssæt her – lærerens krav kan højst være ${BOOK_REVIEW_REQUIREMENTS} filer.`:`Lærerens krav har allerede ${BOOK_REVIEW_REQUIREMENTS} filer.`);return}
     else{const subject=subjects.find(item=>item.name===name);picked.set(id,bookReviewExamEntry(subject.sets.find(set=>set.id===id),subject))}
     chosen.setAttribute('aria-pressed',String(picked.has(id)));paintCount();
     // The subject's own count follows without redrawing the tiles under the pointer.
     if(!state.query){const at=body.scrollTop;paint();body.scrollTop=at}
     return;
    }
    if(event.target.closest('[data-review-exam-cancel]')){cancel();return}
    if(event.target.closest('[data-review-exam-add]'))finish([...picked.values()]);
   };
   paint();paintCount();search.focus();
  })();
 });
}
function bookReviewOpenCorrected(id){
 const item=(bookReviewState.reviews||[]).find(entry=>entry.id===id);
 if(item?.corrected?.open_path)openLocalDocument(item.corrected.open_path,bookReviewCorrectedName(item));
 else toast('Det rettede dokument blev ikke fundet.');
}

function bookReviewConfirmDelete(id){
 const item=(bookReviewState.reviews||[]).find(entry=>entry.id===id);
 showDialog('Slet rettelsen?',`<p>${esc(item?bookReviewTitle(item):'Rettelsen')}</p><div class="delete-answer-actions"><button type="button" class="btn" id="bookReviewCancelDelete">Annuller</button><button type="button" class="btn answer-delete" id="bookReviewConfirmDelete">Slet rettelsen</button></div>`);
 const dialog=$('#detail'),sequence=dialogSequence;dialog.classList.add('delete-confirm-dialog');
 return new Promise(resolve=>{
  let settled=false;
  // Closes only its own window: one opened on top since (a new dialogSequence) is left open.
  const cancel=()=>finish(false),finish=confirmed=>{if(settled)return;settled=true;dialog.removeEventListener('close',cancel);dialog.classList.remove('delete-confirm-dialog');resolve(confirmed);if(dialog.open&&sequence===dialogSequence)dialog.close()};
  dialog.addEventListener('close',cancel,{once:true});
  // Another window opened on top takes the dialog over: the deletion is then not confirmed, at once.
  dialog._lectioTransientCleanup=cancel;
  $('#bookReviewCancelDelete').onclick=cancel;
  $('#bookReviewConfirmDelete').onclick=()=>finish(true);
  $('#bookReviewCancelDelete').focus();
 });
}
