// Notch embed (?notch=1#<module url>): the notch app shows one module as the module window shows it, read-only.
// Only saved content is shown: no presence, automation, Lectio reads or task lookups start from here. Anything that
// would open something is handed to the notch app, which opens the module in Lectio-appen instead.
function notchApiAllowed(path,body){
 const name=String(path||'').split('?')[0];
 if(/^(?:state|module-task-files|library-reading|lectio-book-reading|book-reading|site-icon)$/.test(name))return true;
 // A summary is shown only if it is saved: asking for one never starts AI work from the notch.
 if(name==='book-summary'||name==='presentation-summary')return body?.action==='status'||body?.saved_only===true;
 if(name==='lectio-schedule-module')return !!body&&!body.refresh&&!body.prepare&&!body.week_view&&!body.fetch;
 if(name==='lectio-module-chapter')return body?.operation==='all';
 return false;
}
const notchState={url:'',sequence:0,ready:null};
function notchAbsid(url){const found=/[?&]absid=(\d+)/i.exec(String(url||''));return found?found[1]:''}
function notchSameModule(a,b){const id=notchAbsid(a);return id?id===notchAbsid(b):!!a&&a===b}
function notchOpenInApp(){
 if(!notchState.url)return;
 try{window.webkit?.messageHandlers?.notch?.postMessage({open:notchState.url})}catch{}
}
// The saved lessons and answers, as the app's own refresh receives them (only what changed after the first time).
async function notchLoadState(again=true){
 const delta=await api('state?patch=1&versions='+encodeURIComponent(JSON.stringify(stateVersions)));
 const versions=delta.versions||{};delete delta.versions;
 const incomplete=applyStatePatches(delta,versions);
 stateVersions={...stateVersions,...versions};snapshot={...snapshot,...delta};
 const changed=Object.keys(delta);
 return incomplete&&again?[...changed,...await notchLoadState(false)]:changed;
}
function notchSavedModule(url){
 const modules=snapshot.data?.modules||[];
 return modules.find(m=>notchSameModule(url,m.url))||null;
}
function notchClear(){
 openModuleView=null;
 const dialog=$('#detail');if(dialog.open)dialog.close();
 $('#detailBody').replaceChildren();$('#detailTitle').textContent='';
}
async function notchShow(url){
 url=String(url||'').trim();
 const sequence=++notchState.sequence;notchState.url=url;
 if(!url){notchClear();return}
 if(notchState.ready)await notchState.ready;
 if(sequence!==notchState.sequence)return;
 const saved=notchSavedModule(url),module=saved?{...saved}:{url,title:''};
 let detail=null;
 try{detail=await scheduleModuleDetail(module)}catch{detail=saved}
 if(sequence!==notchState.sequence)return;
 if(!detail){notchClear();return}
 if(!module.title)module.title=detail.title||'';
 const current=openModuleView&&$('#detail').open&&notchSameModule(openModuleView.module.url,module.url)?openModuleView:null;
 const view=current||{module,meta:'',homework:false,signature:'',lastAttempt:0,pending:false};
 if(!current){$('#detail').scrollTop=0;moduleSectionsOpen.open(module.url);showDialog(module.title,'');openModuleView=view}
 paintOpenModule(view,detail);
}
// What the module window binds, without the controls that write or start work. The saved task list is shown as it is.
function notchModulePainted(view,detail){
 const body=$('#detailBody');
 if(typeof bindModuleChapter==='function')bindModuleChapter(body);
 if(moduleShowsTasks(detail))savedModuleFiles(view.module.url).catch(()=>{}).finally(()=>paintModuleTasks());
}
// A light check once a minute repaints the module when its saved content or answers have changed.
async function notchRefresh(){
 if(document.hidden||!notchState.url)return;
 try{
  const changed=await notchLoadState();
  if(!changed.some(key=>['data','answers','library','book_source'].includes(key)))return;
  for(const key of [...scheduleModuleCache.keys()])if(notchSameModule(notchState.url,key))scheduleModuleCache.delete(key);
  await notchShow(notchState.url);
 }catch{}
}
const NOTCH_IN_PLACE='summary,.module-collapse-button,[data-reading-toggle],[data-show-own-group]';
const NOTCH_ACTIVE='a,button,[role="button"],[role="radio"],[role="link"],label,input,select,textarea,img,video,audio,[data-video-url]';
function notchClick(event){
 const target=event.target;if(!target?.closest)return;
 if(target.closest(NOTCH_IN_PLACE)&&!target.closest('a[href]'))return;
 let active=target.closest(NOTCH_ACTIVE);
 if(!active){
  if(target.closest('.module-collapse-heading,.module-book-heading-toggle'))return;
  for(let el=target;el&&el!==document.body;el=el.parentElement)if(typeof el.onclick==='function'){active=el;break}
 }
 if(!active)return;
 event.preventDefault();event.stopImmediatePropagation();notchOpenInApp();
}
function notchStart(){
 document.documentElement.classList.add('notch-embed');
 if(typeof hideBootScreen==='function')hideBootScreen(true);
 document.getElementById('bootScreen')?.remove();
 window.notchShowModule=url=>{notchShow(url).catch(()=>{})};
 window.open=()=>{notchOpenInApp();return null};
 window.addEventListener('click',notchClick,true);
 window.addEventListener('auxclick',notchClick,true);
 window.addEventListener('submit',event=>{event.preventDefault();event.stopImmediatePropagation();notchOpenInApp()},true);
 // Word help and highlighting are tools of the app's own window.
 for(const name of ['dblclick','mouseup'])window.addEventListener(name,event=>event.stopImmediatePropagation(),true);
 for(const name of ['dragover','drop'])window.addEventListener(name,event=>event.preventDefault(),true);
 $('#detail').addEventListener('cancel',event=>event.preventDefault());
 window.addEventListener('hashchange',()=>{let url='';try{url=decodeURIComponent(location.hash.slice(1))}catch{}if(!notchSameModule(url,notchState.url))notchShow(url).catch(()=>{})});
 notchState.ready=notchLoadState().catch(()=>{});
 let first='';try{first=decodeURIComponent(location.hash.slice(1))}catch{}
 if(!notchState.sequence)notchShow(first).catch(()=>{});
 setInterval(notchRefresh,60000);
}
