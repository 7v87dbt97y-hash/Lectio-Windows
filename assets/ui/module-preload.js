// An open module makes its documents and slides ready in the background, so a click shows them at once.
// Only what already exists is read and drawn (the same endpoints and caches a click uses): nothing is made,
// nothing is sent to Lectio, no program or window opens, and a failure is silent (the click then works as before).
const documentPreviews=new Map();  // key -> {promise,pending,time,valid}: a background preview a click may take over.
const DOCUMENT_PREVIEW_KEEP=90000,MODULE_PRELOAD_SLOTS=2,MODULE_PRELOAD_MOST=16,MODULE_PRELOAD_DELAY=700;
const modulePreload={view:null,generation:0,queue:[],seen:new Set(),running:0,started:0,timer:null};
function documentPreviewKey(action,body){const {warm,...rest}=body||{};return JSON.stringify([action,rest])}
function pruneDocumentPreviews(){const now=Date.now();for(const [key,entry] of documentPreviews)if(!entry.pending&&now-entry.time>=DOCUMENT_PREVIEW_KEEP)documentPreviews.delete(key)}
// The click's way to a document's pages: a background preview of the same document under way is waited for,
// a finished one is used once; otherwise (or when it did not draw the document) the document is asked for as before.
async function documentPreviewFetch(action,body){
 const key=documentPreviewKey(action,body),entry=documentPreviews.get(key);
 if(entry&&(entry.pending||Date.now()-entry.time<DOCUMENT_PREVIEW_KEEP)){
  documentPreviews.delete(key);
  try{const result=await entry.promise;if(result?.pages&&entry.valid())return result}catch{}
 }
 return api(action,body,180000);
}
// The first pages' pictures are fetched too: the app serves them as unchanging, so the viewer gets them from the cache.
function warmPictures(urls){for(const url of urls.filter(Boolean).slice(0,2)){try{const image=new Image();image.decoding='async';image.src=url}catch{}}}
function warmDocumentPreview(action,body,moduleUrl=''){
 const key=documentPreviewKey(action,body),known=documentPreviews.get(key);
 if(known&&(known.pending||Date.now()-known.time<DOCUMENT_PREVIEW_KEEP))return known.promise;
 const version=()=>moduleUrl&&typeof moduleAnswerItem==='function'?moduleAnswerItem(moduleUrl)?.updated||'':'',made=version();
 const entry={pending:true,time:Date.now(),valid:()=>version()===made};
 entry.promise=api(action,{...body,warm:true},180000).then(result=>{
  entry.pending=false;entry.time=Date.now();
  if(result?.pages)warmPictures(result.pages.slice(0,2).map(page=>page.vector||page.image));else documentPreviews.delete(key);
  return result;
 },error=>{if(documentPreviews.get(key)===entry)documentPreviews.delete(key);throw error});
 documentPreviews.set(key,entry);return entry.promise;
}
function warmSlides(moduleUrl,url){
 return preparedMaterial('lectio-material-slides',moduleUrl,url).then(result=>{warmPictures([result?.slides?.[0]?.image]);return result});
}
// What the module shows, in the order a student most likely opens it: the task cards (task sheet, answer), the
// PowerPoints, the lesson's Word and PDF files, book files, and last the formatted text under "Indhold".
// Deliberately left out: anything that makes or remakes (Lav svar, Lav igen, Lav PowerPoint, summaries), the
// task sheet buttons that create files and open Word, files that open in another program, and websites (read
// in the Lectio browser).
function modulePreloadTasks(root,view){
 const tasks=[],moduleUrl=view.module.url;
 const add=(priority,key,run)=>tasks.push({priority,key,run,order:tasks.length});
 root.querySelectorAll('[data-module-saved-file]').forEach(button=>{
  const {moduleSavedFile:file,moduleFileUrl:url,moduleFileFormat:format,moduleFileName:name}=button.dataset;
  if(!file||!url||!(format==='Word'||/\.docx?$/i.test(name||'')))return;
  add(0,'file|'+url+'|'+file,()=>warmDocumentPreview('module-file-preview',{url,file_id:file},url));
 });
 root.querySelectorAll('[data-module-answer-open]').forEach(button=>{
  const url=button.dataset.moduleAnswerOpen,task=button.dataset.moduleTask||'',item=typeof moduleAnswerItem==='function'?moduleAnswerItem(url):null;
  // Only a finished answer is shown; one not made yet is never started from here.
  if(!item?.id||item.status!=='done'||typeof moduleAnswerPlanReady!=='function'||!moduleAnswerPlanReady(item,url))return;
  const body={id:item.id,...(task?{task}:{})};
  add(0,'answer|'+JSON.stringify(body),()=>warmDocumentPreview('module-answer-preview',body,url));
 });
 root.querySelectorAll('[data-answer-word]').forEach(button=>{
  const id=button.dataset.answerWord;if(id)add(0,'answer-word|'+id,()=>warmDocumentPreview('answer-preview',{id},moduleUrl));
 });
 if(snapshot?.state?.connected!==false)root.querySelectorAll('[data-material-slides]').forEach(button=>{
  const {moduleUrl:module,materialUrl:url}=button.dataset;
  if(module&&url)add(1,'slides|'+module+'|'+url,()=>warmSlides(module,url));
 });
 root.querySelectorAll('[data-material-document]').forEach(button=>{
  const module=button.dataset.moduleUrl,url=button.dataset.materialDocument;
  if(module&&url)add(2,'material|'+module+'|'+url,()=>warmDocumentPreview('lectio-material-preview',{module_url:module,url}));
 });
 root.querySelectorAll('[data-book]').forEach(button=>{
  const path=button.dataset.book;
  if(path&&typeof isPreviewFile==='function'&&isPreviewFile(path))add(3,'book|'+path,()=>warmDocumentPreview('file-preview',{path}));
 });
 root.querySelectorAll('details[data-formatted-content]').forEach((details,index)=>{
  if(typeof mountMaterialContent==='function')add(4,'content|'+(details.dataset.contentUrl||index),()=>mountMaterialContent(details));
 });
 return tasks.sort((a,b)=>a.priority-b.priority||a.order-b.order);
}
function modulePreloadActive(view){
 return modulePreload.view===view&&typeof openModuleView!=='undefined'&&openModuleView===view&&!!$('#detail')?.open;
}
function pumpModulePreload(){
 const generation=modulePreload.generation,view=modulePreload.view;
 if(!modulePreloadActive(view)){modulePreload.queue=[];return}
 while(modulePreload.running<MODULE_PRELOAD_SLOTS&&modulePreload.queue.length&&modulePreload.started<MODULE_PRELOAD_MOST){
  const task=modulePreload.queue.shift();modulePreload.running++;modulePreload.started++;
  let work;try{work=Promise.resolve(task.run())}catch(error){work=Promise.reject(error)}
  work.catch(()=>{}).finally(()=>{if(modulePreload.generation!==generation)return;modulePreload.running--;pumpModulePreload()});
 }
}
function scanModulePreload(view){
 if(modulePreload.view!==view)return;  // A scan due for a module since left.
 modulePreload.timer=null;
 if(!modulePreloadActive(view))return;
 const root=$('#detailBody');if(!root?.querySelectorAll)return;
 for(const task of modulePreloadTasks(root,view)){
  if(modulePreload.seen.has(task.key))continue;
  modulePreload.seen.add(task.key);modulePreload.queue.push(task);
 }
 modulePreload.queue.sort((a,b)=>a.priority-b.priority||a.order-b.order);
 pumpModulePreload();
}
// Called when the module is shown and when its task cards are painted again (new cards are added to the queue).
// Another module drops the old queue at once; what is already under way only finishes into the shared caches.
function preloadOpenModule(view){
 if(!view?.module?.url||typeof demo!=='undefined'&&demo||typeof NOTCH_EMBED!=='undefined'&&NOTCH_EMBED)return;
 if(modulePreload.view!==view){
  if(modulePreload.timer)clearTimeout(modulePreload.timer);
  Object.assign(modulePreload,{view,generation:modulePreload.generation+1,queue:[],seen:new Set(),running:0,started:0,timer:null});
  pruneDocumentPreviews();
 }
 if(modulePreload.timer)return;  // A scan is already due; repaints in between do not push it back.
 // After the module is on screen, and when the page is idle, so opening it never waits for this.
 modulePreload.timer=setTimeout(()=>{
  if(typeof requestIdleCallback==='function')requestIdleCallback(()=>scanModulePreload(view),{timeout:1500});
  else scanModulePreload(view);
 },MODULE_PRELOAD_DELAY);
}
