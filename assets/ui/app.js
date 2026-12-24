const token=document.querySelector('meta[name="lectio-token"]').content;
// The exam set's web pages get only this token in their address: it opens exam-web files, never the API (H082).
const examWebToken=document.querySelector('meta[name="lectio-exam-token"]')?.content||'';
// ?notch=1#<module url>: the notch app shows one saved module read-only (notch-embed.js); nothing runs in the background.
const NOTCH_EMBED=(()=>{try{return new URLSearchParams(location.search).has('notch')}catch{return false}})();
// ?window=billedbeskrivelser: that page alone in a window of its own (native/PageWindow.swift). It starts no background work
// and asks for no state: the app's own window does that. Read once, because navigate() clears the address.
const PAGE_WINDOW=(()=>{try{const name=new URLSearchParams(location.search).get('window');return name==='billedbeskrivelser'?name:''}catch{return ''}})();
if(PAGE_WINDOW)document.documentElement.classList.add('page-window');
const subjectLabels=__SUBJECT_LABELS__;
const accountKey=__ACCOUNT_KEY__,legacyAccount=__LEGACY_ACCOUNT__;
function scopedAccountStorage(storage){const prefix='lectio-account:'+accountKey+':';let closed=false;return {
 getItem(key){return storage.getItem(prefix+key)??(legacyAccount?storage.getItem(key):null)},
 setItem(key,value){if(!closed)storage.setItem(prefix+key,value)},
 removeItem(key){storage.removeItem(prefix+key);if(legacyAccount)storage.removeItem(key)},
 // Log ud: every key of this account goes but those in keep, and nothing is written for it afterwards, so a save still
 // under way while the page waits for the next profile does not bring a key back.
 forget(keep){closed=true;const keys=[];for(let i=0;i<storage.length;i++){const key=storage.key(i);if(key&&key.startsWith(prefix)&&!keep.includes(key.slice(prefix.length)))keys.push(key)}keys.forEach(key=>storage.removeItem(key))}
}}
const localStorage=scopedAccountStorage(window.localStorage),sessionStorage=scopedAccountStorage(window.sessionStorage);
// What a page showed last (Fravær, Beskeder, Opgaver, Karakterer), kept on this Mac under the account. The page opens
// with it at once after a restart and is then replaced by the fresh answer from Lectio; nothing extra is fetched.
const pageMemory={
 load(name){try{const saved=JSON.parse(localStorage.getItem('lectio-page:'+name)||'null');return saved&&typeof saved==='object'?saved:null}catch{return null}},
 save(name,value){try{const text=JSON.stringify(value);if(text.length<=600000)localStorage.setItem('lectio-page:'+name,text);else localStorage.removeItem('lectio-page:'+name)}catch{}}
};
let accountRestarting=false,instanceAtLoad='',dialogSequence=0,messageOpenSequence=0,reasonOpenSequence=0;
const loginView={status:null,schools:[],loading:false,pending:false,error:'',message:'',school:'',filter:'',check:null};
fetch('/health').then(r=>r.json()).then(r=>{instanceAtLoad=r.instance||''}).catch(()=>{});
const paths={grade:'<path d="M14 4h-7a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7"/><path d="m9 13 2.5 2.5L20 7"/>',grid:'<rect x="3.5" y="3.5" width="7" height="7" rx="1.8"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.8"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.8"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.8"/>',sliders:'<path d="M4 7h7m4 0h5M4 17h3m4 0h9"/><circle cx="13" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',lock:'<rect x="5" y="10" width="14" height="11" rx="3"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',mail:'<rect x="3" y="5" width="18" height="14" rx="4"/><path d="m4 7 8 6 8-6"/>',chat:'<path d="M20 12a8 8 0 0 1-11.6 7.1L4 20l1-4.1A8 8 0 1 1 20 12z"/>',home:'<path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z"/>',book:'<path d="M12 6C9 4 5 4 3 5v15c3-1 6-1 9 1 3-2 6-2 9-1V5c-2-1-6-1-9 1v15"/>',calendar:'<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 11h18m-13 4h2m4 0h2m-8 3h2"/>',file:'<path d="M14 3H5v18h14V8zM14 3v5h5M8 12h8m-8 4h6"/>',folder:'<path d="M3 7V5h6l2 3h10v12H3z"/>',person:'<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',search:'<circle cx="10" cy="10" r="6"/><path d="m15 15 5 5"/>',arrow:'<path d="m9 5 7 7-7 7"/>',left:'<path d="m15 5-7 7 7 7"/>',refresh:'<path d="M20 4v6h-6"/><path d="M20 10a8 8 0 1 0-1 7"/>',check:'<path d="m5 12 4 4L19 6"/>',external:'<path d="M14 3h7v7m0-7L10 14M10 3H3v18h18v-7"/>',close:'<path d="m6 6 12 12M6 18 18 6"/>',link:'<path d="m10 13 4-4m-6 6-2 2a4 4 0 0 1-5-5l5-5a4 4 0 0 1 5 0m2 2 2-2a4 4 0 0 1 5 5l-5 5a4 4 0 0 1-5 0"/>',spark:'<path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5z"/>',expand:'<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',shrink:'<path d="M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5"/>',clip:'<path d="m20 11-8.5 8.5a5 5 0 0 1-7-7L13 4a3.5 3.5 0 0 1 5 5l-8.5 8.5a2 2 0 0 1-3-3L14 7"/>'};
const ico=(name)=>`<svg viewBox="0 0 24 24" aria-hidden="true">${paths[name]||paths.file}</svg>`;
// Fravær and Karakterer had the same icons as Lektier and Opgaver (13.12.2026): a clock and a rosette of their own.
paths.clock='<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>';
paths.award='<circle cx="12" cy="9" r="5.5"/><path d="m8.6 13.4-1.6 7.1 5-2.6 5 2.6-1.6-7.1"/>';
paths.youtube='<rect x="1" y="4" width="22" height="16" rx="5" fill="#ff0033" stroke="none"/><path d="m10 8 6 4-6 4z" fill="#fff" stroke="none"/>';
const esc=(x)=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
// Copy of the publisher table in lectio_core/books/book_hosts.py (checked by tests/test_book_hosts.py).
const BOOK_HOST=/(?:^|\.)systime\.dk$|\.ibog\.(?:forlagetplenum|forlagetcolumbus|dansklf|organdonor)\.dk$/;
const safeUrl=u=>{try{let x=new URL(u);return x.protocol==='https:'?x.href:'#'}catch{return '#'}};
let snapshot={state:{},data:{homework:[],modules:[]},profile:{name:'Min profil',className:'',done:[],photo:''},books:{}};
let page=typeof NOTCH_EMBED!=='undefined'&&NOTCH_EMBED?'notch':typeof PAGE_WINDOW!=='undefined'&&PAGE_WINDOW?PAGE_WINDOW:location.hash==='#login'?'login':'overview',query='',filter='all',selectedDate=new Date(),demo=false,profilePhoto='',lastSignature='',toastTimer;
let lectioConnectPending=false;
let gradesData=pageMemory.load('grades'),gradesBusy=false,gradesError='',gradesTerm='',gradesTab='standpoints',gradesSubject='',gradesPeriod='',gradesType='',gradesLoadSequence=0;
const navs=[['overview','home','Overblik'],['homework','calendar','Lektier'],['assignments','file','Opgaver'],['absence','clock','Fravær'],['grades','award','Karakterer'],['chat','chat','Chat'],['training','spark','Træning'],['exams','book','Eksamen'],['opgaveretter','grade','Opgaveretter'],['billedbeskrivelser','image','Billedbeskrivelser'],['messages','mail','Beskeder'],['documents','folder','Dokumenter'],['instructions','sliders','Faste instruktioner'],['favorites','book','Materialer'],['connections','link','Forbindelser'],['profile','person','Min profil'],['ai-settings','spark','AI-indstillinger'],['automation','spark','Automatik'],['answers-settings','file','Besvarelser'],['module-context','file','Kontekst'],['login','lock','Log in'],['mainmenu','grid','Hovedmenu'],['settings','sliders','Indstillinger'],['setup','spark','Kom i gang']];
// Everything that is not the school day lives under one Indstillinger page with its own tabs.
// Pages opened from inside another page: not in the side menu, and that page is lit while they are open.
const navParents={training:'chat',billedbeskrivelser:'chat'};
const settingsNavPages=new Set(['settings','instructions','favorites','connections','ai-settings','automation','answers-settings','module-context','profile','login']);
const SETTINGS_TABS=[['instructions','Faste instruktioner'],['favorites','Materialer'],['connections','Forbindelser'],['ai-settings','AI-indstillinger'],['automation','Automatik'],['answers-settings','Besvarelser'],['module-context','Kontekst'],['profile','Min profil'],['login','Log ind']];
function sidebarNavigation(){
 let shortcut=0;
 const button=([id,icon,label],active=id===page)=>`<button data-page="${id}" class="${active?'active':''}" ${active?'aria-current="page"':''}${++shortcut<10?` title="⌘${shortcut}"`:''}>${ico(icon)}${label}${id==='mainmenu'&&typeof mainMenuYear!=='undefined'&&mainMenuYear&&mainMenuYear.value!==mainMenuYear.current?`<span class="nav-year-badge" title="Valgt skoleår i Lectio">${esc(mainMenuYearLabel())}</span>`:''}</button>`;
 const main=navs.filter(([id])=>!settingsNavPages.has(id)&&!navParents[id]&&id!=='mainmenu'&&id!=='setup').map(item=>button(item,item[0]===page||navParents[page]===item[0])).join('');
 const settings=navs.find(([id])=>id==='settings'),mainmenu=navs.find(([id])=>id==='mainmenu');
 // Lectio's own main menu (changes, schedules, course descriptions) comes last, above Indstillinger.
 // The search stands first; it is no page, and ⌘1–⌘9 count the pages only.
 return `<button type="button" class="nav-find" data-nav-find title="⌘K">${ico('search')}Søg</button>${main}<div class="nav-settings-entry">${button(mainmenu)}${button(settings,settingsNavPages.has(page))}</div>`;
}
// The tabs are built once and kept, so the active pill can slide to its tab and the page
// slides in from the side of the tab it came from. Indstillinger itself opens on the first tab.
function renderSettingsTabs(){
 let host=$('#settingsTabs');
 if(!host){host=document.createElement('nav');host.id='settingsTabs';host.className='settings-tabs';host.setAttribute('aria-label','Indstillinger');$('.pagehead').after(host)}
 if(!settingsNavPages.has(page)){host._indicatorWatch?.disconnect();host._indicatorWatch=null;host.hidden=true;host.innerHTML='';renderSettingsTabs.last='';return}
 host.hidden=false;
 if(!host.querySelector('.settings-tabs-indicator')){
  host.innerHTML=`<span class="settings-tabs-indicator" aria-hidden="true"></span>${SETTINGS_TABS.map(([id,label])=>`<button type="button" data-page="${id}">${label}</button>`).join('')}<span class="settings-tabs-gap"></span>${appearanceControl()}`;
  bindAppearanceControls(host);
  // The pill follows every reflow of the bar, not only a resized window: a scrollbar that comes with a longer
  // page (a mouse is connected) narrows the bar, the tabs wrap anew, and the pill stayed in the tab's old slot.
  // A reflow in the middle of a slide re-aims the slide instead of cutting it short.
  if(typeof ResizeObserver==='function'){
   host._indicatorWatch?.disconnect();
   host._indicatorWatch=new ResizeObserver(()=>{const indicator=host.querySelector('.settings-tabs-indicator');placeSettingsIndicator(host,!(indicator&&performance.now()<(indicator._slideUntil||0)))});
   host._indicatorWatch.observe(host);host.querySelectorAll('button[data-page]').forEach(button=>host._indicatorWatch.observe(button));
  }
 }
 host.querySelectorAll('button[data-page]').forEach(button=>{const active=button.dataset.page===page;button.classList.toggle('active',active);if(active)button.setAttribute('aria-current','page');else button.removeAttribute('aria-current')});
 const previous=renderSettingsTabs.last;renderSettingsTabs.last=page;
 placeSettingsIndicator(host,!previous);
 if(previous&&previous!==page){
  const order=SETTINGS_TABS.map(([id])=>id),direction=order.indexOf(page)>order.indexOf(previous)?'from-right':'from-left';
  for(const view of [$('#content'),$('.connections')]){if(!view)continue;view.classList.remove('settings-slide','from-right','from-left');void view.offsetWidth;view.classList.add('settings-slide',direction)}
 }
}
function placeSettingsIndicator(host=$('#settingsTabs'),instant=false){
 const indicator=host?.querySelector('.settings-tabs-indicator'),active=host?.querySelector('button[data-page].active');
 if(!indicator||!active)return;
 indicator.classList.toggle('instant',instant);
 if(!instant)indicator._slideUntil=performance.now()+300;
 // Measured from the drawn boxes, so half pixels are kept (offsetLeft/Top round a 35.5px tab to 36 and the pill
 // sat half a pixel low on the second row). The tab's centre is used, because a pressed tab shrinks around its
 // centre (scale .96), and the ratio undoes a scaled ancestor.
 const style=getComputedStyle(active),width=parseFloat(style.width)||active.offsetWidth,height=parseFloat(style.height)||active.offsetHeight;
 const bar=host.getBoundingClientRect(),tab=active.getBoundingClientRect(),scale=bar.width/host.offsetWidth||1;
 const left=(tab.left+tab.width/2-bar.left)/scale-host.clientLeft-width/2,top=(tab.top+tab.height/2-bar.top)/scale-host.clientTop-height/2;
 indicator.style.width=width+'px';indicator.style.height=height+'px';indicator.style.transform=`translate(${left}px,${top}px)`;
}
if(typeof window!=='undefined'&&window.addEventListener){
 window.addEventListener('resize',()=>placeSettingsIndicator(undefined,true));
 document.addEventListener('animationend',event=>{if(event.target.classList?.contains('settings-slide'))event.target.classList.remove('settings-slide','from-right','from-left')});
}
const $=s=>document.querySelector(s);
// Reading innerHTML back never equals the source (SVG, quotes, attribute spacing), so compare with what was written.
function setHTML(el,html){if(el._html===html&&el._htmlFirst===el.firstChild)return false;el.innerHTML=html;el._html=html;el._htmlFirst=el.firstChild;return true}

// A modal dialog (the open module) lies in the top layer, above every z-index: the message is shown as a
// popover, opened after the dialog, so it lies above it. Without popover support it is shown as before.
function raiseToast(node,show){
 if(typeof node.showPopover!=='function')return;
 try{if(node.matches(':popover-open'))node.hidePopover();if(show){node.setAttribute('popover','manual');node.showPopover()}}catch{node.removeAttribute('popover')}
}
function toast(text){const node=$('#toast');node.textContent=text;node.classList.remove('hidden');raiseToast(node,true);clearTimeout(toastTimer);toastTimer=setTimeout(()=>{node.classList.add('hidden');raiseToast(node,false)},4500)}
// A request that gets no answer at all (the app restarting: "Load failed") is retried once for
// read-only lookups after the server answers again; other actions get a clear message instead.
const API_READ_ONLY=/^(?:lectio-module-feedback|module-task-files|lectio-module-work-status|lectio-schedule-module|lectio-week-status|lectio-book-reading|book-reading|module-chat|lectio-schedule|state)$/;
async function serverBack(limitMs=20000){const until=Date.now()+limitMs;while(Date.now()<until){try{const r=await fetch('/',{cache:'no-store'});if(r.ok)return true}catch{}await new Promise(resolve=>setTimeout(resolve,1000))}return false}
async function api(path,body,timeoutMs=190000){
 // Only a concurrent read of the same model list is shared. Never cache a generation or a settings change.
 if(path==='module-chat-models'&&body?.refresh===false&&Object.keys(body).length===1&&timeoutMs===30000){
  if(api.modelList)return api.modelList;
  try{return await (api.modelList=requestWithRetry(path,body,timeoutMs))}
  finally{api.modelList=null}
 }
 return requestWithRetry(path,body,timeoutMs);
}
async function requestWithRetry(path,body,timeoutMs){
 try{return await apiOnce(path,body,timeoutMs)}
 catch(e){
  if(!(e instanceof TypeError))throw e;
  if((API_READ_ONLY.test(path)||(path==='lectio-module-work-start'&&body?.mode==='preview'))&&await serverBack()){
   try{return await apiOnce(path,body,timeoutMs)}catch(again){if(!(again instanceof TypeError))throw again}
  }
  throw Error('Appen svarede ikke – den genstartede måske. Prøv igen om et øjeblik.');
 }
}
async function apiOnce(path,body,timeoutMs=190000){if(typeof NOTCH_EMBED!=='undefined'&&NOTCH_EMBED&&!(typeof notchApiAllowed==='function'&&notchApiAllowed(path,body)))throw Error('Åbn modulet i Lectio-appen.');const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),timeoutMs);try{let response=await fetch('/api/'+path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json','X-Lectio-Token':token},body:body===undefined?undefined:JSON.stringify(body),signal:controller.signal});let result=await response.json();if(!response.ok){const error=Error(result.error||'Kunne ikke udføre handlingen');error.status=response.status;throw error}return result}catch(e){if(e.name==='AbortError')throw Error('Handlingen tog for lang tid. Prøv igen.');throw e}finally{clearTimeout(timer)}}
async function action(name,body={}){try{await api(name,body);await refresh(true)}catch(e){toast(e.message)}}
// Login (19.12.2026, ønsket): Lectios egen loginside (MitID/Unilogin) kommer i et vindue oven på appen og lukker sig selv,
// når man er logget ind (native/LectioLogin.swift). Appen ser hverken adgangskode eller MitID. Uden det vindue (siden åbnet i
// en browser, telefonen) åbner serveren login som før. step: '' | 'opening' | 'shown' | 'checking'.
const lectioLogin={step:'',timer:0};
function lectioLoginWindow(){try{return globalThis.webkit?.messageHandlers?.lectioLogin||null}catch{return null}}
function lectioLoginStep(step){
 clearTimeout(lectioLogin.timer);lectioLogin.step=step;
 lectioConnectPending=step==='opening'||step==='checking';
 // The window answers when it is shown or has given up; a message lost on the way must not leave the button grey.
 if(lectioConnectPending)lectioLogin.timer=setTimeout(()=>lectioLoginStep(''),75000);
 renderStatus();renderAuto();
 if(page==='login'||lectioLockShown==='login')loginPage();
}
// offer: the login comes up by itself at the start of the app, at most once (the window keeps count), and says nothing if it cannot.
function lectioLoginOpen({school='',type='mitId',offer=false}={}){
 const native=lectioLoginWindow();if(!native)return false;
 if(!offer){loginView.error='';lectioLoginStep('opening')}
 native.postMessage({action:offer?'offer':'open',school:String(school||loginView.school||snapshot.state?.school||''),type});
 return true;
}
function lectioLoginOffer(){
 const state=snapshot.state||{};
 if(state.saved_student&&!state.connected&&state.lectio_checked&&!state.lectio_unreachable&&!state.busy&&page!=='login')lectioLoginOpen({offer:true});
}
// What the window tells the page.
globalThis.lectioLoginEvent=(name,detail={})=>{
 if(name==='shown'||name==='checking'){lectioLoginStep(name);return}
 lectioLoginStep('');
 if(name==='down'||name==='error'){
  const text=name==='down'?'Lectio er nede lige nu. Du kan bruge appen imens og logge ind senere.':String(detail.error||'Login lykkedes ikke. Prøv igen.')+' Du kan også vælge Log ind i et browservindue under Andre måder.';
  if(name==='error'){loginView.more=true;if(page!=='login'&&!lectioLockShown)navigate('login')}
  if(page==='login'||lectioLockShown==='login'){loginView.error=text;loginPage()}else toast(text);
 }else if(name==='done'){
  if(detail.restart){waitForAccountRestart(detail.instance);return}
  loginView.error='';loginView.status=null;
  refresh(true).then(()=>{if(page==='login'&&snapshot.state?.connected)navigate('overview')});
 }
};
async function connectLectio(){
 if(lectioConnectPending||snapshot.state.busy)return;
 if(typeof lectioLoginOpen==='function'&&lectioLoginOpen())return;
 lectioConnectPending=true;renderStatus();renderActions();
 try{await api('connect',{});await refresh(true)}catch(e){toast(e.message)}
 finally{lectioConnectPending=false;renderStatus();renderActions()}
}
let appBootstrapping=true,searchRenderTimer=0;
let stateVersions={},refreshPending=null,refreshAgain=false;
// The lessons and the answers arrive as their changed entries only (one answer's progress, not all 11 MB).
// Entries the page already has keep their object. A patch that cannot be completed asks for the whole list again.
// The keys belong to the exact list they described: a list replaced by another reply has none and is fetched whole.
const stateListKeys=new WeakMap();
function applyStatePatches(delta,versions){
 let incomplete=false;
 for(const name of Object.keys(delta)){
  if(!name.endsWith('_patch'))continue;
  const patch=delta[name],part=name.slice(0,-6),old=snapshot[part]?.[patch.field]||[],known=new Map();delete delta[name];
  const keys=stateListKeys.get(old);
  // A new timestamp or automation status can arrive with exactly the same lessons or answers.
  if(keys && keys.length===patch.keys.length && !Object.keys(patch.entries).length && keys.every((key,i)=>key===patch.keys[i])){
   delta[part]={...patch.rest,[patch.field]:old};continue;
  }
  keys?.forEach((key,index)=>known.set(key,old[index]));
  const list=patch.keys.map(key=>Object.prototype.hasOwnProperty.call(patch.entries,key)?patch.entries[key]:known.get(key));
  if(list.includes(undefined)){versions[part]='';incomplete=true;continue}
  stateListKeys.set(list,patch.keys);delta[part]={...patch.rest,[patch.field]:list};
 }
 return incomplete;
}
async function refresh(force=false){
 if(appBootstrapping||(typeof accountRestarting!=='undefined'&&accountRestarting))return;
 if(refreshPending){if(force)refreshAgain=true;return refreshPending}
 const visible=()=>typeof document==='undefined'||(!document.hidden&&(typeof window==='undefined'||(window.lectioNativeVisible??window.lectioNativeActive)!==false));
 refreshPending=(async()=>{
  do{
   const forced=force||refreshAgain;force=false;refreshAgain=false;
   try{
    // When the week was just fetched from Lectio while starting, the first state is what that timetable was drawn
    // from, not news: treating it as news fetched the week again, twice. A start from the saved week has not asked
    // Lectio yet, so there the first state still fetches it, once.
    const baseline=!Object.keys(stateVersions).length&&typeof timetable!=='undefined'&&!!timetable&&!!timetableAttempt&&!timetableError;
    const delta=await api('state?patch=1&versions='+encodeURIComponent(JSON.stringify(stateVersions)));
    const versions=delta.versions||{};delete delta.versions;
    // A state from before the start-up confirmed the login, arriving after the start screen has learned of it (the first
    // state is large and slow): taken, it drew "Forbinder til Lectio …" over the open app. It is asked for again.
    if(delta.state?.lectio_checked===false&&snapshot.state?.lectio_checked===true){delete delta.state;delete versions.state;refreshAgain=true}
    if(typeof applyStatePatches==='function'&&applyStatePatches(delta,versions))refreshAgain=true;
    stateVersions={...stateVersions,...versions};
    const changed=Object.keys(delta),s={...snapshot,...delta},becameConnected=!!s.state.connected&&(!snapshot.state.connected||refresh.connectionPending===true);
    const booksChanged=!!s.library?.source_revision&&s.library.source_revision!==snapshot.library?.source_revision;
    // A week refresh sets data.updated; a focus read of the lesson now (or the open one) sets data.content_revision.
    const contentUpdated=!baseline&&((s.data?.updated&&s.data.updated!==snapshot.data?.updated)||(s.data?.content_revision&&s.data.content_revision!==snapshot.data?.content_revision));
    const scheduleUpdated=!baseline&&changed.includes('schedules');
    snapshot=s;
    if(typeof syncSchoolYear==='function')syncSchoolYear(s.state?.school_year);
    if(typeof claimAutomationWeek==='function')claimAutomationWeek();
    // Receive saved progress in the background without rebuilding a hidden
    // WebKit surface while Mission Control is animating its window snapshot.
    if(!visible()){
     refresh.needsPaint=true;refresh.needsContentSync=refresh.needsContentSync||!!contentUpdated||scheduleUpdated;
     refresh.connectionPending=becameConnected;refresh.missed=[...new Set([...(refresh.missed||[]),...changed])];continue;
    }
    const back=refresh.needsPaint===true,repaint=forced||back,arrived=[...changed,...(refresh.missed||[])];refresh.missed=[];refresh.needsPaint=false;refresh.connectionPending=false;
    if(contentUpdated||scheduleUpdated||refresh.needsContentSync){refresh.needsContentSync=false;syncFetchedLectioContent().catch(()=>{})}
    if(page==='training'&&typeof trainingRefreshConnection==='function'&&(forced||arrived.some(key=>['state','ai','library'].includes(key))))trainingRefreshConnection();
    if(booksChanged)refreshBookTaskPlans();
    if(typeof followServerFullUpdates==='function')followServerFullUpdates(s.wispr?.full_updates);
    // Background progress updates paint their own controls, not the entire timetable.
    const dependencies={overview:['data'],homework:['data','answers','profile'],favorites:[],absence:[],grades:[],training:[],messages:[],connections:[],instructions:['answers'],profile:[],login:['state'],setup:['state','ai','ibog']};
    // Lectio-låsen: går den til eller fra, eller skifter den fra kontrol til login, tegnes siden forfra.
    const lockChanged=typeof lectioGate==='function'&&(lectioGate(s.state)!==lectioLockShown||(!!lectioLockShown&&arrived.includes('state')));
    // A window that comes back repaints the pages drawn from the lessons (the day may have changed) and the ones whose
    // parts arrived meanwhile. Any other page stands as the student left it: Eget materiale was drawn anew and lost its
    // title and link, when the student had been in a browser to copy the address.
    const drawnFrom=dependencies[page]||[];
    if(lockChanged)render();
    else if(forced||(back&&drawnFrom.includes('data'))||drawnFrom.some(key=>arrived.includes(key))){
     // The schedule hidden behind an open module waits: rebuilding it there makes scrolling the module stutter.
     if(page==='overview'&&typeof document!=='undefined'&&document.getElementById?.('detail')?.open)refresh.overviewBehindDialog=true;
     // Nor are the last two drawn from the state: a job done in the background emptied Eget materiale's title, link and
     // file, and took Hovedmenu from the page being read back to its first one.
     else if(!['profile','instructions','favorites','mainmenu'].includes(page)||(page==='mainmenu'&&becameConnected))render();
     else if(page==='instructions'){
      if(!$('#instructionText')&&instructionSubjects().length)instructionPage();
      else{paintInstructionStatus();paintTaskLayoutStatus()}
     }
    }
    if(repaint||changed.includes('profile'))renderChrome();
    const recovered=refresh.hadError===true;refresh.hadError=false;
    if(repaint||changed.length||recovered){renderStatus();renderActions()}
    openPendingModuleAnswers().catch(e=>toast(e.message));
    // A version-only heartbeat does not change cards or reports. Their own
    // asynchronous actions already repaint when previews/files arrive.
    if(repaint||changed.some(key=>['data','answers','library','state','ai'].includes(key))){
     paintModuleReport();paintModuleTasks();paintWeekAutomationReport();paintWorkOverview();paintModuleThinking();if(page==='answers-settings')answersSettingsPage();if(page==='automation')paintAutomationPage();
    }
    // Logged in on another page: a week that could not be fetched without the login is fetched for Overblik.
    if(becameConnected){warmScheduleModules();if(page==='overview'||typeof timetableError!=='undefined'&&timetableError)loadSchedule()}
    if(becameConnected&&['absence','messages'].includes(page))loadService();
    if(becameConnected&&page==='assignments')loadAssignments();
    if(becameConnected&&page==='grades')loadGrades(true);
    // A new user who has just logged in goes back to the guide for the remaining steps.
    if(becameConnected&&page==='login'&&typeof setupWanted==='function'&&setupWanted())navigate('setup');
   }catch(e){
    if([403,503].includes(e.status)&&typeof instanceAtLoad!=='undefined'&&instanceAtLoad){
     try{const h=await fetch('/health',{cache:'no-store'});const current=await h.json();if(current.instance&&current.instance!==instanceAtLoad){waitForAccountRestart(instanceAtLoad);return}}catch{if(e.status===503){waitForAccountRestart(instanceAtLoad);return}}
    }
    refresh.hadError=true;
    if(!visible()){refresh.needsPaint=true;continue}
    const status=$('#status');if(status.dataset)delete status.dataset.message;status.className='statusbar error';
    status.innerHTML=e.status===403?'<span class="dot"></span>Appen er genstartet. <button type="button" class="btn" data-reconnect-app>Genindlæs appen</button>':'<span class="dot"></span>Kunne ikke hente status. Prøver igen automatisk.';
    const reconnect=status.querySelector?.('[data-reconnect-app]');if(reconnect)reconnect.onclick=()=>location.reload();
   }
  }while(refreshAgain);
 })().finally(()=>{refreshPending=null});
 return refreshPending;
}
function shouldRefreshState(){
 const visible=!document.hidden&&(typeof window==='undefined'||(window.lectioNativeVisible??window.lectioNativeActive)!==false);
 return !appBootstrapping&&(visible||page==='login'||snapshot.state?.busy||snapshot.answers?.enabled||pendingModuleAnswerOpens.size>0||
        (snapshot.answers?.items||[]).some(item=>['preparing','running'].includes(item.status)));
}
function pollAppState(){
 if(!shouldRefreshState())return;
 const visible=!document.hidden&&(typeof window==='undefined'||(window.lectioNativeVisible??window.lectioNativeActive)!==false),time=Date.now();
 if(!visible){if(time-(pollAppState.lastBackground??-Infinity)<15000)return;pollAppState.lastBackground=time}
 // Idle foreground polls are spaced out; actions, focus and running work still refresh at once.
 const working=page==='login'||snapshot.state?.busy||['checking','working'].includes(snapshot.answers?.automation_progress?.phase)||snapshot.answers?.bulk_delete?.running||pendingModuleAnswerOpens.size>0||(snapshot.answers?.items||[]).some(item=>['preparing','running'].includes(item.status));
 if(visible&&!working){if(time-(pollAppState.lastIdle??-Infinity)<6000)return;pollAppState.lastIdle=time}
 refresh();
}
// active: Lectio is the app in front. visible: its window can be seen, also beside another app in front; the page
// only stands still (no polls, no animation) when it cannot be seen. An older app sends only active.
function setLectioNativeActive(active,visible=active){
 const front=active===true,seen=front||visible===true;
 const changed=window.lectioNativeActive!==front||window.lectioNativeVisible!==seen;window.lectioNativeActive=front;window.lectioNativeVisible=seen;
 document.body.classList.toggle('app-background',!seen);
 if(!changed)return;
 document.dispatchEvent(new Event('lectio-visibilitychange'));
 if(seen)refresh();
}
function avatar(size=''){const p=snapshot.profile;return p.photo?`<img src="${esc(p.photo)}" alt="Dit profilbillede">`:esc(p.name.trim().split(/\s+/).map(x=>x[0]).slice(0,2).join('').toUpperCase())}
function dateKey(d){return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`}
function moduleDate(m){let match=m.title.match(/\b(\d{1,2})\/(\d{1,2})(?:-(\d{4}))?\b/);if(!match)return null;let base=snapshot.data.updated?new Date(snapshot.data.updated):new Date();let year=Number(match[3]||base.getFullYear());let d=new Date(year,Number(match[2])-1,Number(match[1]));if(!match[3]&&d-base < -180*86400000)d.setFullYear(year+1);if(!match[3]&&d-base>180*86400000)d.setFullYear(year-1);return d}
function subject(m){
 const value=String(m.subject||'').trim(),code=value.toUpperCase();
 if(subjectLabels[code])return code;
 const named=Object.entries(subjectLabels).find(([,name])=>name.toLocaleLowerCase('da')===value.toLocaleLowerCase('da'));
 if(named)return named[0];
 const match=String(m.title||value).match(/(?:^|\s)\d+(?:\.\d+)?[A-ZÆØÅ]*\s+([A-ZÆØÅ]{2})(?=\s|$)/i);
 return match&&subjectLabels[match[1].toUpperCase()]?match[1].toUpperCase():value||'Fag';
}
function subjectName(code){return subjectLabels[code]||code}
function appearanceControl(){
 const dark=document.documentElement.dataset.theme==='dark',label=dark?'Lys tilstand':'Mørk tilstand';
 return `<button type="button" class="appearance-toggle" data-appearance-toggle aria-label="${label}" title="${label}" aria-pressed="${dark}"><span class="appearance-thumb" aria-hidden="true"></span><svg class="appearance-sun" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.3M12 19.2v2.3M2.5 12h2.3M19.2 12h2.3M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6"/></svg><svg class="appearance-moon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20.2 14.6A8.3 8.3 0 0 1 9.4 3.8a8.3 8.3 0 1 0 10.8 10.8Z"/></svg></button>`;
}
// Kom i gang: the first page a new user meets. Everything the app needs is connected from here, once:
// Lectio, an AI and the books. It reads the same states as Forbindelser and shows its rows below.
// Its two notes are kept for the Mac, not per account: logging in to Lectio changes the account, and the guide must
// still be there afterwards for the remaining steps.
const setupNotes={get(key){try{return window.localStorage.getItem('lectio-setup-'+key)}catch{return null}},set(key){try{window.localStorage.setItem('lectio-setup-'+key,'1')}catch{}}};
function setupWanted(hasSchedule=false){
 if(setupNotes.get('done'))return false;
 if(setupNotes.get('started'))return true;
 // Someone who has used the app has a name, a saved timetable or a login: only a new profile is guided.
 return !snapshot.state?.connected&&!hasSchedule&&(snapshot.profile?.name||'Min profil')==='Min profil';
}
function setupSteps(){
 const state=snapshot.state||{},providers=Object.values(snapshot.ai?.providers||{}),ready=providers.filter(provider=>provider.connected),ibog=snapshot.ibog||{};
 return [
  {id:'lectio',title:'Log ind på Lectio',done:!!state.connected,text:state.connected?'Forbundet som '+(state.lectio_name||'din elevprofil')+'.':'Vælg din skole, og log ind med din egen elevprofil. Appen gemmer ikke din adgangskode.',action:state.connected?'':'Log ind på Lectio',required:true},
  {id:'ai',title:'Forbind en AI',done:ready.length>0,text:ready.length?'Forbundet: '+ready.map(provider=>provider.provider).join(', ')+'.':'AI-funktionerne bruger dit eget abonnement hos ChatGPT (Codex), Claude eller Gemini. Én er nok.',action:ready.length?'':'Vis AI-forbindelser'},
  {id:'books',title:'Forbind dine bøger',done:!!ibog.connected,text:ibog.connected?'iBog er forbundet'+((ibog.books||[]).length?' · '+ibog.books.length+' bøger':'')+'.':'Log ind på iBog én gang, så kan appen læse de sider, dine lærere henviser til.',action:ibog.connected?'':'Vis bogforbindelsen'}
 ];
}
function setupPage(){
 setupNotes.set('started');
 const steps=setupSteps(),connected=steps.filter(step=>step.done).length,lectio=steps[0].done;
 $('#content').innerHTML=`<section class="setup-guide" aria-label="Kom i gang"><header class="setup-head"><div><h2>Velkommen til Lectio</h2><p>Tre korte trin. Alt gemmes kun på din Mac, og du kan altid ændre det igen under Indstillinger.</p></div><div class="setup-progress" role="img" aria-label="${connected} af 3 forbundet"><strong>${connected}</strong><span>af 3 forbundet</span></div></header><ol class="setup-steps">${steps.map((step,index)=>`<li class="setup-step ${step.done?'is-done':''}"><span class="setup-number" aria-hidden="true">${step.done?ico('check'):index+1}</span><div class="setup-copy"><h3>${esc(step.title)}${step.required&&!step.done?'<small>Nødvendig</small>':''}</h3><p>${esc(step.text)}</p></div>${step.action?`<button type="button" class="btn ${!step.done&&(step.id==='lectio'||lectio)?'primary':''}" data-setup-step="${step.id}">${esc(step.action)}</button>`:'<span class="setup-ready">Klar</span>'}</li>`).join('')}</ol><footer class="setup-foot"><p>${lectio?'Du er klar. Resten kan du forbinde nu eller senere under Forbindelser.':'Log ind på Lectio først. De andre trin kan vente.'}</p><button type="button" class="btn ${lectio?'primary':''}" id="setupDone">${lectio?'Færdig – vis mit skema':'Spring over for nu'}</button></footer><h3 class="setup-below">Forbindelser</h3></section>`;
 const reveal=id=>{const row=document.getElementById(id);if(row){row.scrollIntoView({behavior:'smooth',block:'center'});row.classList.add('setup-flash');setTimeout(()=>row.classList.remove('setup-flash'),1400)}};
 document.querySelectorAll('[data-setup-step]').forEach(button=>button.onclick=()=>{
  const step=button.dataset.setupStep;
  if(step==='lectio')navigate('login');
  else if(step==='ai')reveal('aiStatus');
  else if(step==='books')reveal('ibogStatus');
 });
 $('#setupDone').onclick=()=>{setupNotes.set('done');navigate('overview')};
}
let lastEnteredPage='',pageEnterAnimation;
function animatePageEnter(){
 const key=page==='overview'&&typeof scheduleView!=='undefined'?page+':'+scheduleView:page;
 if(key===lastEnteredPage)return;lastEnteredPage=key;
 pageEnterAnimation?.cancel();
 if(document.getElementById('bootScreen'))return;
 if(typeof scheduleViewMorphing!=='undefined'&&scheduleViewMorphing)return;
 if(document.documentElement.dataset.design!=='ny'||matchMedia('(prefers-reduced-motion: reduce)').matches)return;
 const content=document.getElementById('content');
 pageEnterAnimation=content?.animate?.([{opacity:0},{opacity:1}],{duration:180,easing:'ease-out'});
}
function setAppearance(mode){
 if(!['light','dark'].includes(mode))return;
 const root=document.documentElement;
 root.classList.add('appearance-switching');root.dataset.theme=mode;
 // Commit paint without color transitions, including a background WKWebView.
 // Otherwise macOS can suspend those transitions at their previous colors.
 void root.offsetWidth;root.classList.remove('appearance-switching');
 try{localStorage.setItem('lectio-appearance',mode)}catch{}
 document.querySelectorAll('[data-appearance-toggle]').forEach(button=>{
  const dark=mode==='dark',label=dark?'Lys tilstand':'Mørk tilstand';
  button.setAttribute('aria-pressed',String(dark));button.setAttribute('aria-label',label);button.title=label;
 });
}
function bindAppearanceControls(root=document){
 root.querySelectorAll('[data-appearance-toggle]').forEach(button=>button.onclick=()=>setAppearance(document.documentElement.dataset.theme==='dark'?'light':'dark'));
}
function color(code){return ['AF','EN','SP'].includes(code)?'green':['VØ','HI'].includes(code)?'orange':''}
function matches(x){return !query||JSON.stringify(x).toLocaleLowerCase('da').includes(query.toLocaleLowerCase('da'))}
function demoData(){let d=new Date(),prefix=d.toLocaleDateString('da-DK',{weekday:'short'}).replace('.','')+' '+d.getDate()+'/'+(d.getMonth()+1);return {modules:[{title:prefix+' 2. modul - 3I AF • Eksempel • 5.27 - Pris og efterspørgsel',url:'demo-af',note:'Læs om bundling og prisfastsættelse. Dette er eksempeldata til designvisningen.',homework_text:'Kapitel 19.5 og 19.6',links:[]},{title:prefix+' 4. modul - 3I VØ • Eksempel • 5.27 - Indgående logistik',url:'demo-vo',note:'Optimal indkøbsstørrelse, tabelløsning og grafisk løsning.',homework_text:'Dette er eksempeldata, ikke et hentet skema.',links:[]}],homework:[]}}
function data(){return demo?demoData():snapshot.data}
// The mark on the chosen menu entry or tab glides there from the one you came from, across the ones between, stretches a
// little on the way and settles where you pressed. It borrows the chosen entry's own look, so it fits every design.
const GLIDE_STRIPS='.mainmenu-tabs,.mainmenu-subtabs,.integrated-tabs,.assignment-tabs,.absence-tabs,.message-tabs,.grades-tabs,.schedule-switch,.schedule-date-strip,.instruction-mode-tabs,.studentcard-display-tabs,.xl-tabs';
const GLIDE_CHOSEN='button.active,button.selected,button.grades-tab-active,button[aria-selected="true"],button[aria-pressed="true"],button[aria-checked="true"]';
function glideBox(host,mark){
 if(!host||!mark||typeof mark.getBoundingClientRect!=='function'||typeof host.getBoundingClientRect!=='function')return null;
 const box=mark.getBoundingClientRect(),home=host.getBoundingClientRect();
 return box.width&&box.height?{x:box.left-home.left-(host.clientLeft||0)+(host.scrollLeft||0),y:box.top-home.top-(host.clientTop||0)+(host.scrollTop||0),w:box.width,h:box.height}:null;
}
function glideMark(host,from,active){
 if(!host||!from||!active||typeof active.animate!=='function'||typeof getComputedStyle!=='function')return false;
 if(typeof matchMedia==='function'&&matchMedia('(prefers-reduced-motion: reduce)').matches)return false;
 const to=glideBox(host,active);if(!to)return false;
 const dx=from.x-to.x,dy=from.y-to.y,distance=Math.hypot(dx,dy);
 if(distance<2)return false;
 host.querySelector('.mark-glider')?.remove();host.classList.remove('mark-gliding','mark-landed');
 // Read before the entry's own mark is hidden: the glider is that mark, moved.
 const look=getComputedStyle(active),idle=[...host.querySelectorAll('button')].find(button=>button!==active&&!button.matches(GLIDE_CHOSEN)&&button.offsetParent!==null);
 const glider=document.createElement('span'),face=document.createElement('span');
 glider.className='mark-glider';glider.setAttribute('aria-hidden','true');glider.appendChild(face);
 Object.assign(glider.style,{left:to.x+'px',top:to.y+'px',width:to.w+'px',height:to.h+'px'});
 Object.assign(face.style,{background:look.background,boxShadow:look.boxShadow,borderRadius:look.borderRadius,borderTop:look.borderTop,borderRight:look.borderRight,borderBottom:look.borderBottom,borderLeft:look.borderLeft});
 if(getComputedStyle(host).position==='static'){host.style.position='relative';host.dataset.glidePlaced='1'}
 host.prepend(glider);host.classList.add('mark-gliding');
 const duration=Math.round(Math.min(420,220+distance*.5)),vertical=Math.abs(dy)>=Math.abs(dx),stretch=Math.min(.38,distance/520),long=1+stretch,thin=1-stretch*.12;
 const travel=glider.animate([{transform:`translate(${dx}px,${dy}px)`},{transform:'translate(0,0)'}],{duration,easing:'cubic-bezier(.45,.05,.2,1.12)'});
 face.animate([{transform:`scale(${from.w/to.w},${from.h/to.h})`},{offset:.42,transform:vertical?`scale(${thin},${long})`:`scale(${long},${thin})`},{transform:'scale(1,1)'}],{duration,easing:'cubic-bezier(.45,0,.3,1)'});
 // The entry's text takes its chosen colour as the mark arrives, not before it.
 if(idle){
  const shade=(node,other)=>{if(node&&other)node.animate([{color:getComputedStyle(other).color},{color:getComputedStyle(node).color}],{duration:duration*.8,easing:'cubic-bezier(.6,0,.7,.5)'})};
  shade(active.querySelector('svg'),idle.querySelector('svg'));shade(active,idle);
 }
 const land=()=>{
  if(!glider.isConnected)return;
  // The entry shows its own mark again in the same frame, without fading it in.
  host.classList.add('mark-landed');host.classList.remove('mark-gliding');glider.remove();
  if(host.dataset.glidePlaced){host.style.position='';delete host.dataset.glidePlaced}
  requestAnimationFrame(()=>requestAnimationFrame(()=>host.classList.remove('mark-landed')));
 };
 travel.finished.then(land,land);return true;
}
// The menu is drawn again when the page changes: where its mark was is read first, and the glide starts from there.
function navActiveBox(nav){
 if(!nav||typeof nav.querySelector!=='function')return null;
 // A glide that is still on its way starts the next one from where it is now.
 return glideBox(nav,nav.querySelector('.mark-glider')||nav.querySelector('button.active'));
}
function navGlide(nav,from){glideMark(nav,from,nav?.querySelector?.('button.active'))}
// Tabs inside the pages: a press remembers where the strip's mark was; when the strip shows its new choice (it is often
// drawn again, sometimes a moment later), the mark glides there.
let glideWatch=0;
function glideChosen(strip){const chosen=strip?[...strip.querySelectorAll(GLIDE_CHOSEN)]:[];return chosen.length===1?chosen[0]:null}
if(typeof document!=='undefined'&&document.addEventListener&&typeof requestAnimationFrame==='function')document.addEventListener('click',event=>{
 const strip=event.target?.closest?.(GLIDE_STRIPS),button=event.target?.closest?.('button');
 if(!strip||!button)return;
 if(typeof matchMedia==='function'&&matchMedia('(prefers-reduced-motion: reduce)').matches)return;
 let chosen=glideChosen(strip);
 if(button===chosen)return;
 const name='.'+strip.classList[0],index=[...document.querySelectorAll(name)].indexOf(strip),from=glideBox(strip,strip.querySelector('.mark-glider')||chosen);
 if(!from)return;
 const watch=++glideWatch,started=Date.now();
 const look=()=>{
  if(watch!==glideWatch)return;
  const now=strip.isConnected?strip:document.querySelectorAll(name)[index],active=glideChosen(now);
  if(active&&active!==chosen){
   if(glideMark(now,from,active))return;
   chosen=active;
  }
  if(Date.now()-started<700)requestAnimationFrame(look);
 };
 requestAnimationFrame(look);
},true);
function renderChrome(){let p=snapshot.profile;const signature=[page,demo,p.name,p.className,p.photo,typeof mainMenuYear!=='undefined'&&mainMenuYear?mainMenuYear.value:''];
 if(signature.every((value,i)=>value===renderChrome.signature?.[i]))return;
 renderChrome.signature=signature;const nav=$('#nav'),glideFrom=navActiveBox(nav);nav.innerHTML=sidebarNavigation();navGlide(nav,glideFrom);const find=nav.querySelector?.('[data-nav-find]');if(find)find.onclick=()=>togglePalette();$('#nav').querySelectorAll('[data-page]').forEach(b=>b.onclick=()=>navigate(b.dataset.page));$('#sideprofile').innerHTML=`<span class="avatar">${avatar()}</span><span><strong style="font-size:12px">${esc(p.name)}</strong><span class="muted small" style="display:block">${esc(p.className)} · Min profil</span></span><span class="chev">${ico('arrow')}</span>`;$('#topavatar').innerHTML=avatar();$('#crumb').textContent=navs.find(n=>n[0]===page)[2];$('#demoNotice').innerHTML=demo?'<div class="demo-banner">Designvisning · Kortene viser eksempeldata. <button id="exitDemo">Tilbage til mine data</button></div>':'';if(demo)$('#exitDemo').onclick=()=>{demo=false;render()}}
// Lectio-låsen: kun en bruger, der aldrig har været logget ind, møder login før appen (19.12.2026, ønsket: appen skal kunne
// bruges uden login, også når Lectio er nede). Alle andre ser det gemte, og statuslinjen siger Log ind. Mens opstarten kontrollerer det
// gemte login, bliver startskærmen stående (hideBootScreen); kun hvis det trækker ud, står der "Forbinder til Lectio …". En testprofil (LECTIO_DATA_DIR, fx træningskopien) har ingen lås.
// '' = appen er åben, 'checking' = kontrollerer, 'login' = log ind først.
function lectioGate(state){
 state=state||{};
 // lectioOffline (7.12.2026, ønsket): Lectio selv kan være nede. Med "Åbn uden Lectio" på låsen åbner appen på de gemte
 // data, til den lukkes; et login, der lykkes imens, gælder som altid.
 if(state.connected||state.test_profile||state.saved_student&&state.lectio_checked!==false||typeof lectioOffline!=='undefined'&&lectioOffline)return '';
 // Før serverens første svar (eller under opstartens kontrol) vides det endnu ikke.
 return !('connected' in state)||state.lectio_checked===false?'checking':'login';
}
let lectioLockShown='',lectioOffline=false;
// Knappen står, mens opstarten ikke kan få svar fra Lectio, og når den har opgivet, fordi Lectio ikke kunne nås
// (lectio_unreachable). Mangler der blot et login, vises den ikke: så er det login, der skal til.
function lectioOfflineOffer(text){return `<div class="lectio-offline-offer"><p>${text}</p><button type="button" class="btn" data-lectio-offline>Åbn uden Lectio</button></div>`}
function lectioOfflineWire(){const button=$('#content').querySelector?.('[data-lectio-offline]');if(button)button.onclick=()=>{lectioOffline=true;render();if(typeof hideBootScreen==='function')hideBootScreen(true)}}
// Tegner låsen i stedet for siden og returnerer true, når appen er låst. page bliver stående, så man efter login kommer
// tilbage til den side, man var på.
function renderLectioLock(){
 if(typeof PAGE_WINDOW!=='undefined'&&PAGE_WINDOW)return false;  // Opened from the app, which is past its own lock.
 const gate=lectioGate(snapshot.state),locking=!!gate&&!lectioLockShown;
 lectioLockShown=gate;
 document.body.classList.toggle('lectio-locked',!!gate);
 if(!gate)return false;
 if(locking){
  // Et vindue (et modul, ⌘K) må ikke blive stående oven på låsen.
  if(typeof hideModuleHover==='function')hideModuleHover();
  document.querySelectorAll('dialog[open]').forEach(dialog=>{try{dialog.close()}catch(_){}});
 }
 document.body.dataset.page='login';
 $('#heading').textContent='Log ind';$('#subheading').textContent='';
 renderStatus();
 if(gate==='checking'){
  $('#content').innerHTML=`<section class="lectio-login-panel lectio-lock-checking" role="status" aria-live="polite"><header><span class="login-symbol">${ico('lock')}</span><div><h2>Forbinder til Lectio …</h2><p>Det tager længere end normalt. Appen åbner, så snart forbindelsen er klar.</p></div></header>${lectioOfflineOffer('Er Lectio nede? Du kan åbne appen med det, der er gemt fra sidst. Nyt fra Lectio hentes, når forbindelsen er tilbage.')}</section>`;
 }else{
  loginPage();
  if(snapshot.state?.lectio_unreachable)$('#content').querySelector?.('.lectio-login-panel')?.insertAdjacentHTML('beforeend',lectioOfflineOffer('Lectio kunne ikke nås. Du kan åbne appen med det, der er gemt fra sidst, og logge ind senere.'));
 }
 lectioOfflineWire();
 return true;
}
function renderActions(){const signature=JSON.stringify([page]);if($('#mainactions').dataset.state===signature)return;$('#mainactions').dataset.state=signature;$('#mainactions').innerHTML='';bindAppearanceControls($('#mainactions'))}
function renderStatus(){
 renderAuto();renderAI();renderIbog();renderWispr();if(typeof aiNewsFollow==='function')aiNewsFollow();
 const summary=[snapshot.state?.connected?("Lectio · "+(snapshot.state.lectio_name||"logget ind")):"Lectio · login kræves",(typeof aiLostText==='function'&&aiLostText())||(snapshot.ai?.connected?"AI forbundet":snapshot.ai?.busy?"AI forbinder …":"AI · login kræves"),snapshot.ibog?.connected?"iBog forbundet":"iBog ikke forbundet"].join("   ·   "),connection=$('#connectionSummary');
 if(connection.textContent!==summary)connection.textContent=summary;
 const state=snapshot.state,status=$('#status'),reconnect=!state.connected||lectioConnectPending,connecting=lectioConnectPending||(!state.connected&&state.busy),opening=lectioConnectPending||(!state.connected&&state.busy&&/^Åbner Chrome/.test(state.message||'')),loginOpen=snapshot.browser?.login_open||typeof lectioLogin!=='undefined'&&lectioLogin.step==='shown',entering=typeof lectioLogin!=='undefined'&&lectioLogin.step==='checking';
 const type='statusbar'+(state.error&&!connecting?' error':state.busy||connecting?' busy':'')+(reconnect?' connectable':''),
  text=connecting?(entering?'Logger ind …':opening?'Åbner Lectio-login …':state.message||'Forbinder Lectio …'):state.error||(reconnect&&loginOpen?'Lectio-login er åbent. Appen forbinder automatisk, når du er logget ind.':state.message)||'Forbind din Lectio-konto.',
  label=reconnect?(connecting?(entering?'Logger ind …':opening?'Åbner …':'Forbinder …'):loginOpen?'Fortsæt login':'Log ind på Lectio'):'';
 if(status.dataset.message!==text||status.className!==type||status.dataset.action!==label){
  status.dataset.message=text;status.dataset.action=label;status.className=type;
  status.innerHTML=reconnect?`<button type="button" class="status-connect" data-lectio-connect aria-label="${connecting?(opening?'Åbner Lectio-login':'Forbinder Lectio'):label}" aria-busy="${!!connecting}" ${connecting?'disabled':''}><span class="dot" aria-hidden="true"></span><span class="status-connect-message">${esc(text)}</span><span class="status-connect-action" aria-hidden="true">${label}${connecting?'':''}</span></button>`:'<span class="dot"></span><span>'+esc(text)+'</span>';
  const button=status.querySelector?.('[data-lectio-connect]');if(button)button.onclick=connectLectio;
 }
}
// Fortæl Python, om dette vindue er i brug. Flere vinduer deler samme timer.
const clientId = crypto.randomUUID();
async function sendPresence(closed=false){
    if(typeof NOTCH_EMBED!=='undefined'&&NOTCH_EMBED)return;  // The notch showing a module is not use of the app; presence steers automation.
    if(typeof PAGE_WINDOW!=='undefined'&&PAGE_WINDOW)return;  // The app's own page speaks for both windows (publishFocus in Launcher.swift).
    try { await fetch('/api/presence', {method:'POST',keepalive:true,
        headers:{'Content-Type':'application/json','X-Lectio-Token':token},
        body:JSON.stringify({client:clientId,active:typeof window.lectioNativeActive==='boolean'?window.lectioNativeActive:(!document.hidden && document.hasFocus()),closed})});
    } catch (_) {} // Appen kan være lukket; statusfeltet viser forbindelsesfejlen.
}

// AI-knappen bruger sin egen status, så Lectio fortsat kan hente imens.
const AI_PROVIDERS=[
 {id:'codex',name:'ChatGPT via Codex',button:'Forbind AI',check:'Kontrollér AI-login',idle:'Brug dit eksisterende ChatGPT-abonnement via Codex.'},
 {id:'claude',name:'Claude via Claude Code',button:'Forbind Claude',check:'Kontrollér Claude-login',idle:'Brug dit eksisterende Claude-abonnement via Claude Code.',codeLabel:'Kode fra Claudes login-side'},
 {id:'gemini',name:'Gemini via Google',button:'Forbind Gemini',check:'Kontrollér Google-login',idle:'Brug din egen Google-konto med Gemini via Googles Antigravity-CLI.',codeLabel:'Kode eller adresse fra Googles login-side'}];
function renderAI(){
    const a=snapshot.ai||{busy:false,connected:false,message:AI_PROVIDERS[0].idle};
    // Older snapshots only describe Codex; each provider is one row with its own login.
    const providers=a.providers||{codex:a};
    const signature=JSON.stringify(providers);
    if($('#aiStatus').dataset.state===signature)return;
    $('#aiStatus').dataset.state=signature;
    const row=(info,state)=>connectionRow({icon:ico('spark'),name:info.name,tone:state.busy?'busy':state.connected?'ok':state.lost?'warn':'off',status:state.busy?'Forbinder …':state.connected?'Forbundet':state.available===false?'Ikke installeret':state.lost?'Forbindelsen er røget':'Ikke forbundet',text:esc(state.message||info.idle),
     actions:`<button class="btn ${state.connected?'':'primary'}" ${info.id==='codex'?'id="aiConnect"':''} data-ai-connect="${info.id}" ${state.busy||state.available===false?'disabled':''}>${state.busy?'Forbinder …':state.connected?'Kontrollér':info.button}</button>${state.busy?`<button class="btn" ${info.id==='codex'?'id="aiCancel"':''} data-ai-cancel="${info.id}">Annuller</button>`:''}`,
     extra:`${state.awaiting_code?`<form class="ai-login-code" data-ai-login-code="${info.id}"><label for="aiLoginCode-${info.id}">${info.codeLabel||'Kode fra login-siden'}</label><div><input id="aiLoginCode-${info.id}" type="password" autocomplete="one-time-code" spellcheck="false" required minlength="8" maxlength="2000" placeholder="Indsæt koden"><button class="btn primary" type="submit">Fortsæt</button></div></form>`:''}`});
    $('#aiStatus').innerHTML=AI_PROVIDERS.filter(info=>providers[info.id]).map(info=>row(info,providers[info.id])).join('')+'<p class="conn-note">Model og tænkeniveau vælges under AI-indstillinger.</p>';
    $('#aiStatus').querySelectorAll('[data-ai-connect]').forEach(button=>button.onclick=()=>action('ai-connect',{provider:button.dataset.aiConnect}));
    $('#aiStatus').querySelectorAll('[data-ai-cancel]').forEach(button=>button.onclick=()=>action('ai-cancel',{provider:button.dataset.aiCancel}));
    // The one-time code from Claude's or Google's sign-in page goes straight to that provider's CLI; it is not kept in the page.
    // Claude and Gemini can wait for a code at the same time: each form sends its own (a form without it reloaded the page).
    $('#aiStatus').querySelectorAll('[data-ai-login-code]').forEach(codeForm=>{codeForm.onsubmit=event=>{event.preventDefault();const field=codeForm.querySelector('input'),code=field.value.trim();field.value='';if(code)action('ai-login-code',{code,provider:codeForm.dataset?.aiLoginCode||'claude'})}});
}

let ibogPending=false;
async function ibogAction(operation,body={}){
 if(ibogPending)return;
 ibogPending=true;renderIbog();
 try{snapshot.ibog=await api('lectio-ibog-'+operation,body);toast(operation==='login'?'Log ind i det åbne iBog-vindue':operation==='unilogin'?'Log ind med UNI-Login i det åbne vindue':operation==='book'?'Bogen er klar til at matche lærerens henvisninger':snapshot.ibog.message)}
 catch(e){toast(e.message)}
 finally{ibogPending=false;renderIbog();await refresh(true)}
}
function ibogWhen(value){
 const d=new Date(value);if(!value||isNaN(d))return 'Ikke kontrolleret';
 const clock=d.toLocaleTimeString('da-DK',{hour:'2-digit',minute:'2-digit'}),day=dateKey(d),today=dateKey(new Date()),y=new Date();y.setDate(y.getDate()-1);
 return day===today?'I dag '+clock:day===dateKey(y)?'I går '+clock:d.toLocaleDateString('da-DK',{day:'numeric',month:'short'})+' '+clock;
}
function ibogHue(text){let h=0;for(const c of String(text||''))h=(h*31+c.codePointAt(0))%360;return h}
function ibogHost(url){try{return new URL(url).hostname.replace(/^www\./,'')}catch{return ''}}
function renderIbog(){
 const root=$('#ibogStatus');if(!root)return;
 const s=snapshot.ibog||{},busy=ibogPending||s.busy,signature=JSON.stringify([s,busy]);
 if(root.dataset.state===signature)return;root.dataset.state=signature;
 const wasOpen=root.querySelector('.ibog-books')?.open,manualOpen=root.querySelector('.ibog-manual')?.open,openSubjects=new Set([...root.querySelectorAll('.ibog-subject[open]')].map(n=>n.dataset.subject));
 const selectedSubject=$('#ibogBookSubject')?.value||'',enteredBook=$('#ibogBookTitle')?.value||'';
 const books=[...(s.books||[])];
 const groups=[...new Set(books.map(b=>b.subject||''))].sort((a,b)=>(!a)-(!b)||a.localeCompare(b,'da')).map(subject=>({subject,books:books.filter(b=>(b.subject||'')===subject).sort((a,b)=>(b.selected-a.selected)||(b.chapters||0)-(a.chapters||0)||a.title.localeCompare(b.title,'da'))}));
 const subjects=[...new Set(Object.values(subjectLabels))].sort((a,b)=>a.localeCompare(b,'da'));
 const d=s.discovery||{},finding=['queued','running'].includes(d.phase),failures=d.failures||[];
 // "Kontrollerer" only while it is checked; a saved login not checked yet says so (13.12.2026: it said "Kontrollerer …"
 // for ever while Lectio was logged out, as the check waits for Lectio).
 const state=s.connected?'connected':s.login_open?'login':s.remembered?(s.busy?'checking':'saved'):'off';
 const title={connected:s.name?'Forbundet som '+s.name:'Forbundet',login:'Login i gang',checking:'Kontrollerer gemt login …',saved:'Gemt login, ikke kontrolleret endnu',off:'Ikke forbundet'}[state];
 const percent=finding&&d.total?Math.round(100*(d.completed||0)/d.total):100;
 const bookRow=b=>{const host=ibogHost(b.url);return `<li class="ibog-book ${b.selected?'selected':''}"><span class="ibog-cover" style="--hue:${ibogHue(b.title)}" aria-hidden="true">${esc((b.title||'?').trim().charAt(0).toUpperCase())}</span><span class="ibog-book-text"><strong>${esc(b.title)}</strong><small>${esc([host,b.chapters?b.chapters+' afsnit':''].filter(Boolean).join(' · '))}</small></span>${b.selected?'<span class="ibog-chip">Bruges</span>':''}${host?`<a class="ibog-open" href="${esc(safeUrl(b.url))}" target="_blank" rel="noopener noreferrer" aria-label="Åbn ${esc(b.title)} i iBog">${''}</a>`:''}</li>`};
 const stats=s.connected?[books.length+' '+(books.length===1?'bog':'bøger')+' i '+groups.filter(g=>g.subject).length+' fag','kontrolleret '+ibogWhen(s.checked).toLowerCase()].join(' · '):state==='saved'&&/^Kontrollerer gemt/i.test(s.message||'')?'Dit iBog-login er gemt. Det kontrolleres, når Lectio er forbundet, eller når du trykker Kontrollér.':s.message||'Forbind iBog for at læse lærerens boghenvisninger.';
 root.innerHTML=connectionRow({icon:'<b>iB</b>',name:'iBog',tone:{connected:'ok',login:'warn',checking:'busy',saved:'warn',off:'off'}[state],status:{connected:s.name?'Forbundet som '+s.name:'Forbundet',login:'Login i gang',checking:'Kontrollerer …',saved:'Ikke kontrolleret',off:'Ikke forbundet'}[state],text:esc(stats),
  actions:`<button class="btn ${s.connected?'':'primary'}" id="ibogLogin" ${busy?'disabled':''}>${s.connected?'Åbn iBog':'Log ind'}</button><button class="btn" id="ibogCheck" ${busy?'disabled':''}>${busy?'Arbejder …':'Kontrollér'}</button><details class="conn-more"><summary class="btn" aria-label="Flere valg for iBog" title="Flere valg">⋯</summary><div class="conn-menu"><button type="button" id="ibogUnilogin" ${busy?'disabled':''}>Log ind på MinLæring / Filmcentralen</button>${s.connected||s.login_open||s.remembered?`<button type="button" id="ibogLogout" ${busy?'disabled':''}>Log ud af iBog</button>`:''}</div></details>`})+`
 ${s.login_open?'<ol class="ibog-steps"><li>Log ind i iBog-vinduet, der er åbnet.</li><li>Kom tilbage hertil.</li><li>Tryk <strong>Kontrollér</strong>. Så lukker vinduet, og appen læser i baggrunden.</li></ol>':''}
 ${finding?`<div class="conn-progress" role="status"><span>${esc(`Finder bøger${d.total?' · '+(d.completed||0)+' af '+d.total:''}${d.current?' · '+d.current:''}`)}</span><div class="ibog-progress running" aria-hidden="true"><span style="width:${percent}%"></span></div></div>`:''}
 ${failures.length?`<details class="ibog-book-failures"><summary>${failures.length} bogopslag kunne ikke gennemføres</summary><ul>${failures.map(f=>`<li><strong>${esc(f.title)}</strong><span>${esc(f.subject+' · '+f.message)}</span></li>`).join('')}</ul></details>`:''}
 <details class="ibog-books" ${wasOpen?'open':''}><summary><span>Dine iBøger</span><span class="ibog-count">${books.length}</span></summary><div class="ibog-books-head"><p>Bøgerne findes ud fra dine fag, lærerens links og dit bibliotek. Et præcist link fra læreren har forrang, og bøger mærket <strong>Bruges</strong> vælges først.</p><button type="button" class="btn" id="ibogDiscover" ${busy||finding||!s.connected?'disabled':''}>${finding?'Finder bøger …':'Find bøger igen'}</button></div>
 ${groups.length?`<div class="ibog-subjects">${groups.map(g=>`<details class="ibog-subject" data-subject="${esc(g.subject)}" ${openSubjects.has(g.subject)?'open':''}><summary><span class="ibog-subject-dot" style="--hue:${ibogHue(g.subject)}"></span><strong>${esc(g.subject||'Uden fag')}</strong><span>${g.books.length} ${g.books.length===1?'bog':'bøger'}</span>${ico('arrow')}</summary><ul>${g.books.map(bookRow).join('')}</ul></details>`).join('')}</div>`:'<p class="ibog-empty">Ingen bøger fundet endnu. Log ind, så finder appen dem automatisk.</p>'}
 <details class="ibog-manual" ${manualOpen?'open':''}><summary>Tilføj en bestemt bog</summary><form id="ibogBookForm"><label for="ibogBookSubject">Fag</label><select id="ibogBookSubject">${subjects.map(subject=>`<option ${subject===selectedSubject?'selected':''}>${esc(subject)}</option>`).join('')}</select><label for="ibogBookTitle">Bogens præcise titel eller webadresse</label><input id="ibogBookTitle" type="text" value="${esc(enteredBook)}" maxlength="1000" placeholder="Fx Virksomhedsøkonomi" required><button class="btn" ${busy||!s.connected?'disabled':''}>Tilføj bog</button></form></details>
 <small class="ibog-footnote">Dit iBog-login, dine boghenvisninger og opgaveopsætninger følger denne Lectio-profil.</small></details>`;
 $('#ibogLogin').onclick=()=>ibogAction('login');$('#ibogUnilogin').onclick=()=>ibogAction('unilogin');$('#ibogCheck').onclick=()=>ibogAction('check');
 if($('#ibogLogout'))$('#ibogLogout').onclick=()=>ibogAction('logout');
 $('#ibogDiscover').onclick=()=>ibogAction('discover');
 $('#ibogBookForm').onsubmit=e=>{e.preventDefault();ibogAction('book',{subject:$('#ibogBookSubject').value,book:$('#ibogBookTitle').value})};
}

// Lectio: the account and the automatic fetch share one card.
function renderAuto(){
 const root=$('#autoStatus'),a=snapshot.auto||{},s=snapshot.state||{},busy=!!(s.busy||lectioConnectPending),login=!!snapshot.browser?.login_open;
 const signature=JSON.stringify([a.enabled,a.paused_error,a.mode,s.connected,s.lectio_name,busy,login]);
 if(root.dataset.state===signature)return;root.dataset.state=signature;
 const account=s.connected?s.lectio_name||'Logget ind':login?'Log ind i Lectio-vinduet. Appen forbinder automatisk.':'Log ind for at hente skema, lektier og opgaver.';
 root.innerHTML=connectionRow({icon:ico('link'),name:'Lectio',tone:s.connected?'ok':login?'warn':'off',status:s.connected?'Forbundet':login?'Login i gang':'Ikke forbundet',text:esc(account),
   actions:`<button class="btn" id="connect" ${busy?'disabled':''}>${lectioConnectPending?'Åbner …':s.connected?'Kontrollér':login?'Fortsæt login':'Log ind'}</button>${login?'<button class="btn" id="hideBrowser">Færdig med login</button>':''}<button class="btn primary" id="sync" ${busy||!s.connected?'disabled':''}>${ico('refresh')}${busy?'Arbejder …':'Hent nu'}</button>`})
  +connectionRow({icon:ico('calendar'),name:'Automatisk hentning',tone:a.enabled?(a.paused_error?'warn':'ok'):'off',status:a.enabled?(a.paused_error?'Venter':'Til'):'Fra',
   text:esc(a.enabled?(a.paused_error?'Lectio svarede ikke. Appen prøver igen automatisk.':'Henter skema, lærerbeskeder og materialer hvert 30. sekund, mens appen er åben.'):'Slået fra. Tryk Hent nu for at hente manuelt.'),
   actions:`<label class="conn-switch"><input type="checkbox" role="switch" id="autoRefreshToggle" aria-label="Hent automatisk fra Lectio hvert 30. sekund" ${a.enabled?'checked':''}><span aria-hidden="true"></span></label>`});
 $('#autoRefreshToggle').onchange=async e=>{const control=e.target;control.disabled=true;try{await api('auto',{enabled:control.checked});await refresh()}catch(error){control.checked=!!a.enabled;toast(error.message)}finally{control.disabled=false}};
 const connect=$('#connect'),sync=$('#sync'),hide=$('#hideBrowser');
 if(connect)connect.onclick=()=>snapshot.state.connected?checkLectioConnection():connectLectio();
 if(sync)sync.onclick=()=>{demo=false;action('sync');loadSchedule()};
 if(hide)hide.onclick=()=>action('background');
}
if(typeof document!=='undefined'&&document.addEventListener)document.addEventListener('click',event=>{
 for(const menu of document.querySelectorAll('.conn-more[open]'))if(!menu.contains(event.target)||event.target.closest('.conn-menu button'))menu.open=false;
});
// Every connection is one row: icon, name with a status pill, one line of explanation and its buttons.
// Wispr Flow: recordings of lessons become material for their lesson (lesson_recordings.py). Shown when Wispr Flow is on this Mac.
let wisprPending=false;
function renderWispr(){
 const section=$('#wisprSection'),root=$('#wisprStatus');if(!root||!section)return;
 const s=snapshot.wispr||{},busy=wisprPending||s.busy,signature=JSON.stringify([s,busy]);
 if(root.dataset.state===signature)return;root.dataset.state=signature;
 section.hidden=!s.installed&&!s.enabled;
 const latest=s.recent?.[0],count=s.count||0;
 const text=s.error?s.error:s.enabled?[count?count+' '+(count===1?'time':'timer')+' lagt ind':'Ingen timer lagt ind endnu',latest?.lesson?'senest '+latest.lesson:'',s.checked?'kontrolleret '+ibogWhen(s.checked).toLowerCase():''].filter(Boolean).join(' · ')
  :'Optag en time med Wispr Flow, så lægger appen optagelsen ind som materiale til modulet under Eget materiale. Det, der blev sagt i timen, sendes til din AI sammen med modulet.';
 root.innerHTML=connectionRow({icon:'<b>W</b>',name:'Wispr Flow',tone:s.error?'warn':s.enabled?'ok':'off',status:s.error?'Kan ikke læse':s.enabled?'Slået til':'Slået fra',text:esc(text),
  actions:`${s.enabled?`<button class="btn" id="wisprSync" ${busy?'disabled':''}>${busy?'Henter …':'Hent nu'}</button>`:''}<button class="btn ${s.enabled?'':'primary'}" id="wisprToggle" ${busy?'disabled':''}>${s.enabled?'Slå fra':'Slå til'}</button>`})+(s.enabled?wisprAutoRow(s,busy):'');
 $('#wisprToggle').onclick=()=>wisprAction(s.enabled?'off':'on');
 if($('#wisprSync'))$('#wisprSync').onclick=()=>wisprAction('sync');
 if($('#wisprAuto'))$('#wisprAuto').onclick=()=>wisprAction(s.auto?'auto-off':'auto-on');
 if($('#wisprTry'))$('#wisprTry').onclick=()=>wisprAction('try');
}
// Automatic recording (6.12.2026): its own switch under Wispr Flow, there only while Wispr Flow itself is on.
function wisprAutoRow(s,busy){
 const text=s.auto_problem?s.auto_problem:s.auto?'Når en time begynder, starter appen optagelsen i Wispr Flow'+(s.shortcut?' med din genvej '+s.shortcut:'')+' og trykker Opdatér helt i modulet. Når timen slutter, stopper den optagelsen. Opdatér helt sletter modulets svar og chat og henter alt forfra.'
  :'Lad appen starte optagelsen, når timen begynder, stoppe den, når timen slutter, og trykke Opdatér helt i modulet ved timens start.';
 return connectionRow({icon:'<b>W</b>',name:'Automatisk optagelse af timer',tone:s.auto_problem&&s.auto?'warn':s.auto?'ok':'off',status:s.auto?'Slået til':'Slået fra',text:esc(text),
  actions:`<button class="btn" id="wisprTry" ${busy?'disabled':''} title="Starter en optagelse i Wispr Flow, lader den køre i 20 sekunder og stopper den igen. Mikrofonen optager imens.">${wisprPending==='try'?'Prøver …':'Prøv nu'}</button><button class="btn ${s.auto?'':'primary'}" id="wisprAuto" ${busy?'disabled':''}>${s.auto?'Slå fra':'Slå til'}</button>`});
}
async function wisprAction(action){
 if(wisprPending)return;
 const before=snapshot.wispr?.count||0;
 wisprPending=action==='try'?'try':true;renderWispr();
 try{
  const result=await api('wispr-flow',{action},action==='try'?180000:60000),trial=result.trial;delete result.trial;
  snapshot.wispr=result;
  if(trial)toast(trial.text);
  if(action==='sync'){const added=(snapshot.wispr.count||0)-before;toast(added>0?(added===1?'Én optagelse':added+' optagelser')+' lagt ind under Eget materiale':'Ingen nye optagelser af timer')}
  else if(action==='on')toast('Appen henter nu dine optagelser af timer fra Wispr Flow');
  ownData=null;
 }
 catch(e){toast(e.message)}
 finally{wisprPending=false;renderWispr()}
}
// Each module's own Wispr Flow control (6.12.2026): "Optag timen" makes the next recording made in Wispr Flow belong
// to this module whatever the schedule says, and a recording already made can be attached to it. Its state comes
// from its own call, never from the module's detail, so the module is not painted again by it.
function moduleRecordingWhen(value){const d=new Date(value);return isNaN(d)?'':d.toLocaleDateString('da-DK',{day:'numeric',month:'numeric'})+' kl. '+d.toLocaleTimeString('da-DK',{hour:'2-digit',minute:'2-digit'})}
// The Mac always listens for Danish (9.12.2026): lessons are spoken in Danish, also English lessons, where only a
// little English is said. No language to choose.
const moduleSpeechLocale='da-DK';
let moduleSpeechSink=null;
if(typeof window!=='undefined')window.lectioSpeechUpdate=update=>{if(moduleSpeechSink)moduleSpeechSink(update||{})};
// What the dot is called. It only starts (9.12.2026): while it records, or waits for Wispr Flow, it says so, and the
// recording is stopped from its panel.
function moduleRecordingLabel(s){
 if(!s||!s.enabled)return 'Optag timen';
 if(s.recording)return 'Optager timen';
 if(s.armed)return 'Venter på Wispr Flow';
 return 'Optag timen';
}
// The top of the dot's panel (redesign 9.12.2026): what is under way now, in its own box with its own button. While it
// records: how long, Stop optagelsen, and the live transcript; while it waits for Wispr Flow: Fortryd. Nothing when
// nothing is under way. busy is '', 'record', 'stop' or 'work' (another call), and the box shows where it is going.
function moduleRecordingNowHtml(s,busy='',problem='',liveOpen=false){
 if(!s)return '<p class="module-style-intro">Henter fra Wispr Flow …</p>';
 if(!s.enabled)return `<button type="button" class="btn primary" data-recording="on" ${busy?'disabled':''}>Slå Wispr Flow til</button>`;
 const said=s.error||problem||(s.may_press===false&&!s.recording?'Lectio har ikke lov til at starte Wispr Flow. Slå Lectio til under Systemindstillinger → Anonymitet & sikkerhed → Tilgængelighed, og åbn Lectio igen.':'');
 const box=(tone,title,small,action='',foot='')=>`<div class="module-recording-now is-${tone}"><span class="module-recording-now-dot" aria-hidden="true"></span><span class="module-recording-now-text"><strong>${title}</strong>${small?`<small>${small}</small>`:''}</span>${action}${foot?`<div class="module-recording-now-foot">${foot}</div>`:''}</div>`;
 let now='';
 if(busy==='record')now=box('busy','Starter optagelsen …','');
 else if(s.recording)now=box('live','Optager',s.recording.minutes?s.recording.minutes+' min':'',
  `<button type="button" class="btn module-recording-stop" data-recording-stop ${busy?'disabled':''}><span class="module-recording-stop-icon" aria-hidden="true"></span>${busy==='stop'?'Stopper …':'Stop optagelsen'}</button>`,
  `<button type="button" class="module-recording-link" data-recording-live aria-pressed="${liveOpen}">${liveOpen?'Skjul live-transskript':'Vis live-transskript'}</button>`);
 else if(s.armed)now=box('waiting','Venter på Wispr Flow',s.shortcut?'Start selv med '+esc(s.shortcut):'',
  `<button type="button" class="btn module-recording-cancel" data-recording-stop ${busy?'disabled':''}>${busy==='stop'?'Fortryder …':'Fortryd'}</button>`);
 return (said?`<p class="notice">${esc(said)}</p>`:'')+now;
}
// Under it the module's recordings, each to read or to delete: one list with a line between the rows, the whole name
// on up to two lines, and a bin that asks once before it deletes. One still being written out can only be deleted.
const moduleRecordingBin='<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M10 11v6M14 11v6M5.5 7l1 12a2 2 0 0 0 2 1.8h7a2 2 0 0 0 2-1.8l1-12M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg>';
function moduleRecordingListHtml(s,busy='',shown='',asking=''){
 if(!s?.enabled)return '';
 const off=busy?'disabled':'';
 const name=r=>String(r.title||'').replace(/^Optagelse af timen \d\d\.\d\d – /,'')||'Uden titel';
 const bin=(r,waiting)=>`<button type="button" class="module-recording-delete${r.id===asking?' is-asking':''}" data-recording-delete="${esc(r.id)}"${waiting?' data-waiting':''} aria-label="${r.id===asking?'Slet helt?':'Slet optagelsen'}" ${off}>${r.id===asking?'Slet helt?':moduleRecordingBin}</button>`;
 const row=(r,extra,action,open=false)=>`<li${open?' class="is-shown"':''}><span><strong>${esc(name(r))}</strong><small>${esc([moduleRecordingWhen(r.start),r.minutes?r.minutes+' min':'',extra].filter(Boolean).join(' · '))}</small></span><div class="module-recording-row-actions">${action}</div></li>`;
 const rows=(s.waiting||[]).map(r=>row(r,'skrives ud …',bin(r,true))).concat((s.here||[]).map(r=>row(r,'',`<button type="button" class="btn module-recording-show" data-recording-show="${esc(r.id)}" aria-pressed="${r.id===shown}" ${off}>${r.id===shown?'Skjul':'Vis'}</button>${bin(r,false)}`,r.id===shown)));
 if(rows.length)return `<ul class="module-recording-list">${rows.join('')}</ul>`;
 return s.recording||s.armed||busy==='record'?'':'<p class="module-recording-empty"><strong>Ingen optagelser endnu</strong><small>Tryk på den røde prik for at optage timen.</small></p>';
}
// The panel's button that had the keyboard, found again in the panel painted anew (9.12.2026).
function moduleRecordingFocusKey(element){
 const data=element?.dataset||{};
 for(const [name,attribute] of [['recordingShow','data-recording-show'],['recordingDelete','data-recording-delete'],['recordingStop','data-recording-stop'],['recordingLive','data-recording-live'],['recording','data-recording']])
  if(name in data)return data[name]?`[${attribute}="${String(data[name]).replace(/["\\]/g,'\\$&')}"]`:`[${attribute}]`;
 return '';
}
// The module's own Wispr Flow control (6.12.2026): only a red dot. A press starts Wispr Flow's recording for this
// module and the dot turns a weaker red. The dot never stops anything (9.12.2026): a press while it records only opens
// the panel, where the recording is stopped. Holding the mouse over the dot shows the panel, with what is being said
// (text that can be marked and copied), and a finished recording's transcript is shown from the same panel.
function bindModuleRecording(view){
 const root=$('#detailBody .module-detail-content'),actions=root?.querySelector('.module-session-actions');
 // Off under Forbindelser means gone: no button in any module.
 if(!actions||actions.querySelector('.module-recording-control')||!snapshot.wispr?.installed||!snapshot.wispr?.enabled)return;
 const control=document.createElement('div');control.className='module-style-control module-recording-control';
 control.innerHTML=`<button type="button" class="module-recording-button" aria-haspopup="dialog" aria-expanded="false" aria-label="Optag timen"><span class="module-recording-dot" aria-hidden="true"></span></button><div class="module-style-panel module-toolbar-panel module-recording-panel" role="dialog" aria-label="Wispr Flow i dette modul" popover="manual" hidden><header><span class="module-recording-title"><strong>Optagelser</strong><small>Wispr Flow</small></span><button type="button" class="module-style-close" aria-label="Luk Wispr Flow">×</button></header><div class="module-recording-body"></div><section class="module-recording-live" hidden><h4><span data-live-title>Live-transskript</span> <small data-live-count></small><button type="button" class="module-recording-link" data-recording-copy>Kopiér alt</button></h4><div class="module-recording-lines" tabindex="0" aria-label="Transskript"><div class="module-recording-rows"></div><p class="module-recording-heard" data-heard hidden></p></div></section><div class="module-recording-items"></div><p class="module-style-status" role="status" aria-live="polite"></p></div>`;
 actions.append(control);
 const button=control.querySelector('.module-recording-button'),panel=control.querySelector('.module-recording-panel'),body=control.querySelector('.module-recording-body'),items=control.querySelector('.module-recording-items'),status=control.querySelector('.module-style-status');
 const liveBox=control.querySelector('.module-recording-live'),liveScroll=control.querySelector('.module-recording-lines'),liveLines=control.querySelector('.module-recording-rows'),heard=control.querySelector('[data-heard]'),liveCount=control.querySelector('[data-live-count]'),liveTitle=control.querySelector('[data-live-title]');
 const alive=()=>control.isConnected&&openModuleView===view;
 // The transcript box shows the recording under way (only new lines are fetched and added, and the box follows the
 // newest line unless the student has scrolled up to read), or the finished recording the student asked to see.
 // Both are kept on the view, so a module painted again shows them at once.
 let liveShown=0,boxOf='';
 // What the Mac itself hears (7.12.2026): Wispr Flow writes a sentence out 6–16 seconds after it was said, so until
 // then the words stand under its lines, as they are said. Only what was said after Wispr Flow's last line is shown.
 const speechHandler=()=>typeof window!=='undefined'&&window.webkit?.messageHandlers?.lectioSpeech||null;
 function heardText(){
  const speech=view.recordingSpeech,until=view.recordingLive?.until||0;if(!speech)return '';
  return speech.finals.filter(row=>row.end>until).map(row=>row.text).concat(speech.partial||[]).join(' ').trim();
 }
 // The Mac listens for as long as this module's recording runs, shown or not (7.12.2026): the module's chat is told
 // what was just said, so it can be asked about it at once. The words are only shown when the student asks for them.
 let heardTimer=0;
 function tellHeard(){
  if(heardTimer)return;
  heardTimer=setTimeout(()=>{
   heardTimer=0;const speech=view.recordingSpeech;if(!speech||!alive())return;
   const until=view.recordingLive?.until||0;
   api('wispr-flow',{action:'heard',url:view.module.url,rows:speech.finals.filter(row=>row.end>until).slice(-60),partial:speech.partial||''},10000).catch(()=>{});
  },1500);
 }
 function speechSync(){
  const handler=speechHandler();if(!handler)return;
  const want=alive()&&!!view.recording?.recording;
  if(want){
   const locale=moduleSpeechLocale;
   if(view.recordingSpeech?.locale!==locale)view.recordingSpeech={locale,finals:[],partial:'',error:''};
   moduleSpeechSink=sink;
   // Asked for again every few seconds: the Mac stops listening by itself when the module no longer asks.
   handler.postMessage({action:'start',locale});view.recordingSpeechOn=true;
   if(!view.recordingSpeechBeat)view.recordingSpeechBeat=setInterval(speechSync,4000);
  }else{
   clearInterval(view.recordingSpeechBeat);view.recordingSpeechBeat=0;
   if(view.recordingSpeechOn){
    view.recordingSpeechOn=false;
    // Another module that has taken over the listening is left alone.
    if(moduleSpeechSink===sink){moduleSpeechSink=null;handler.postMessage({action:'stop'})}
    if(view.recordingSpeech){view.recordingSpeech.partial='';view.recordingSpeech.finals=[]}
   }
  }
 }
 // A module painted again is bound again on the same view: what the Mac says goes to this binding from then on, and
 // the beat of the binding before it ends, so it neither stops the listening nor tells a page that is gone.
 const sink=update=>{
    const speech=view.recordingSpeech;if(!speech)return;
    // The Mac knows a word a moment after it was said; Wispr Flow's clock is the sound's own.
    if(update.final?.text){speech.finals.push({text:update.final.text,end:(update.final.end||Date.now())-700});if(speech.finals.length>120)speech.finals.splice(0,speech.finals.length-120)}
    speech.partial=update.partial||'';speech.error=update.state==='error'?update.error||'Macen kunne ikke lytte med.':'';
    tellHeard();if(alive())paintLiveSoon();
 };
 // What the Mac hears comes many times a second: the box is painted at most four times a second (9.12.2026, "der er
 // stadig lag i den"). Each paint made the whole page work out its styles again.
 let liveSoon=0;
 function paintLiveSoon(){if(!liveSoon)liveSoon=setTimeout(()=>{liveSoon=0;if(alive())paintLive()},250)}
 // Text is changed in place, and only when it changed: a text node put in anew makes the page look at every element.
 function setText(element,text){const node=element.firstChild;if(node&&node.nodeType===3&&!node.nextSibling){if(node.data!==text)node.data=text}else if(element.textContent!==text)element.textContent=text}
 // Whether the student reads further up is kept as the box is scrolled, instead of being measured at every paint.
 let following=true;
 liveScroll.addEventListener?.('scroll',()=>{following=liveScroll.scrollHeight-liveScroll.scrollTop-liveScroll.clientHeight<40},{passive:true});
 if(moduleSpeechSink&&moduleSpeechSink===view.recordingSink)moduleSpeechSink=sink;
 view.recordingSink=sink;clearInterval(view.recordingSpeechBeat);view.recordingSpeechBeat=0;
 function paintLive(){
  // Shown only when asked for (7.12.2026): the live one by its button, a finished one by its own. Never by itself.
  const live=view.recordingLiveOpen?view.recordingLive:null,done=live?null:view.recordingShown;
  const listening=!!view.recordingLiveOpen&&!!view.recording?.recording&&!!speechHandler();
  liveBox.hidden=!live&&!done&&!listening;
  if(liveBox.hidden){if(liveShown||boxOf)liveLines.innerHTML='';heard.hidden=true;liveShown=0;boxOf='';return}
  // Under what it belongs to (9.12.2026): the live one under the recording's own box, a finished one under the list.
  const under=done?items:body;if(under.nextElementSibling!==liveBox)under.after(liveBox);
  if(done){
   setText(liveTitle,'Transskript');setText(liveCount,'');heard.hidden=true;
   if(boxOf!=='done:'+done.id){liveLines.innerHTML=done.text?done.text.split('\n').map(row=>`<p>${esc(row)||'&nbsp;'}</p>`).join(''):'<p class="module-recording-quiet">Optagelsen har ingen tekst.</p>';liveScroll.scrollTop=0;boxOf='done:'+done.id;liveShown=0}
   return;
  }
  const rows=live?.rows||[],key='live:'+(live?.meeting||''),before=liveShown;
  if(boxOf!==key||liveShown>rows.length||!liveShown){if(liveShown||boxOf!==key)liveLines.innerHTML='';liveShown=0;boxOf=key;following=true}
  if(rows.length>liveShown)liveLines.insertAdjacentHTML('beforeend',rows.slice(liveShown).map(row=>`<p>${esc(row)}</p>`).join(''));
  liveShown=rows.length;
  const now=listening?heardText():'',problem=listening?view.recordingSpeech?.error||'':'',said=problem||now||(listening?'Lytter …':'Der er ikke skrevet noget ud endnu.');
  heard.hidden=!(now||problem||listening||!rows.length);
  heard.classList.toggle('is-problem',!!problem);
  const grew=liveShown!==before||heard.textContent!==said;setText(heard,said);
  setText(liveTitle,'Live-transskript');setText(liveCount,!live||live.running?'· optager':'· optagelsen er slut');
  // The box follows the newest words while the student has not scrolled up to read.
  if(grew&&following)liveScroll.scrollTop=liveScroll.scrollHeight;
 }
 function takeLive(transcript){
  if(!transcript){view.recordingLive=null;return}
  const kept=view.recordingLive;
  if(!kept||kept.meeting!==transcript.meeting||!transcript.after)view.recordingLive={meeting:transcript.meeting,running:transcript.running,rows:[...transcript.lines],until:transcript.until||0};
  // Two calls can be on their way at once (the look every half second and a press), both asked for the lines after
  // the same one: an answer is laid in from the line it was asked from, and one that holds nothing new is left out.
  else{kept.running=transcript.running;kept.until=transcript.until||kept.until||0;if(transcript.after+transcript.lines.length>=kept.rows.length){kept.rows.length=Math.min(kept.rows.length,transcript.after);kept.rows.push(...transcript.lines)}}
 }
 // busy: 'record' or 'stop' while Wispr Flow is asked ('work' for any other call); the dot shows where it is going at
 // once, and so does the box at the top of the panel.
 let busy='',painted='',paintedList='',asking='',askTimer=0;
 function paint(){
  if(!alive())return;
  const s=view.recording,html=moduleRecordingNowHtml(s,busy,view.recordingProblem||'',!!view.recordingLiveOpen),list=moduleRecordingListHtml(s,busy,view.recordingShown?.id||'',asking);
  const state=busy==='record'?'live':busy==='stop'?'':s?.recording?'live':s?.armed?'waiting':'';
  const text=busy==='record'?'Starter optagelsen …':busy==='stop'?'Stopper optagelsen …':moduleRecordingLabel(s);
  // No tooltip (9.12.2026): the panel opens over the dot and says the same, and macOS' box stood over its heading.
  button.dataset.state=state;button.setAttribute('aria-busy',String(!!busy));button.setAttribute('aria-label',text);
  // A button pressed in the panel is painted again: the keyboard stays on the same button (Slet helt?, Skjul), or on ×
  // while it cannot be pressed. Never on the dot, where the next Enter would start a recording.
  const active=document.activeElement,again=active&&panel.contains(active)?moduleRecordingFocusKey(active):'';
  const changed=html!==painted||list!==paintedList;
  if(html!==painted){body.innerHTML=html;painted=html}
  if(list!==paintedList){items.innerHTML=list;paintedList=list}
  if(again&&!panel.contains(document.activeElement)){const same=panel.querySelector(again);(same&&!same.disabled?same:panel.querySelector('.module-style-close'))?.focus()}
  speechSync();paintLive();
  if(changed)place(false);
 }
 // Over the whole window (9.12.2026, "den viser ikke hele siden"): the panel is shown in the page's top layer, so the
 // window of a short module no longer cuts it off. It stands under the dot, or over it when there is far more room
 // there (chosen as it opens, so it never jumps while it is read), and follows the dot when the module is scrolled.
 // Where the top layer is missing, it stays in the module as before.
 let upward=false,placing=0;
 function place(fresh){
  if(panel.hidden)return;
  if(!panel.matches?.(':popover-open')){positionModuleToolbarPanel(control,panel);return}
  const anchor=button.getBoundingClientRect(),gap=8,edge=12,width=Math.min(380,innerWidth-2*edge);
  const below=innerHeight-anchor.bottom-gap-edge,above=anchor.top-gap-edge;
  // The dot scrolled out of the module's window (under its heading, or below it): the panel goes with it.
  const window_=control.closest?.('dialog'),frame=window_?.getBoundingClientRect(),head=window_?.querySelector(':scope>.dialoghead')?.getBoundingClientRect();
  if(frame&&(anchor.bottom<Math.max(frame.top,head?head.bottom:frame.top)||anchor.top>frame.bottom)){toggle(false);return}
  if(fresh)upward=below<320&&above>below;
  Object.assign(panel.style,{width:width+'px',maxWidth:'none',left:Math.round(Math.max(edge,Math.min(anchor.left,innerWidth-edge-width)))+'px',
   top:upward?'auto':Math.round(anchor.bottom+gap)+'px',bottom:upward?Math.round(innerHeight-anchor.top+gap)+'px':'auto',maxHeight:Math.max(140,Math.floor(upward?above:below))+'px'});
 }
 panel.placeOverPage=()=>place(false);
 const follow=event=>{if(panel.hidden||panel.contains(event.target)||placing)return;placing=requestAnimationFrame(()=>{placing=0;place(false)})};
 async function call(action,extra={},timeout=60000){
  const result=await api('wispr-flow',{action,url:view.module.url,title:view.module.title||'',subject:view.module.subject||'',after:view.recordingLive?.rows.length||0,live:view.recordingLive?.meeting||'',...extra},timeout);
  const before=view.recording?.here?.length;takeLive(result.transcript);delete result.transcript;view.recording=result;
  if(before!=null&&(result.here||[]).length>before&&alive()){
   toast('Optagelsen er lagt ind i modulet');
  }
  return result;
 }
 async function show(id){
  if(view.recordingShown?.id===id){view.recordingShown=null;paint();return}
  try{const made=await api('wispr-flow',{action:'transcript',id},30000);if(!alive())return;view.recordingShown={id,title:made.title,text:made.text};paint()}
  catch(error){if(alive())status.textContent=error.message}
 }
 // Looked at again while the module waits for something from Wispr Flow, or while the panel is open.
 function watch(){
  clearTimeout(view.recordingTimer);
  const s=view.recording,waits=s?.enabled&&(s.armed||s.recording||s.waiting?.length);
  if(!alive()||!(waits||!panel.hidden))return;
  view.recordingTimer=setTimeout(async()=>{if(!alive())return;speechSync();if(!busy){try{await call('module');paint()}catch{}}watch()},!panel.hidden&&s?.recording&&view.recordingLiveOpen?500:waits?4000:8000);
 }
 async function act(action,extra,done){
  if(busy)return;
  busy=action==='record'||action==='stop'?action:'work';status.textContent='';view.recordingProblem='';paint();
  try{
   if(action==='on'){snapshot.wispr=await api('wispr-flow',{action:'on'},60000);await call('module')}
   // Wispr Flow may have to open first, and its stop button is looked for in its window: both take their time.
   else await call(action,extra,action==='record'||action==='stop'?150000:60000);
   // Said where the student looks, and kept in the panel: the next look at Wispr Flow would otherwise take it away.
   if(view.recording?.error){view.recordingProblem=view.recording.error;if(alive()&&panel.hidden)toast(view.recording.error)}
   else if(action==='stop'&&view.recording?.recording){view.recordingProblem='Optagelsen kører stadig. Stop den i Wispr Flow.';if(alive()&&panel.hidden)toast(view.recordingProblem)}
   else if(done&&alive())toast(done);
  }catch(error){view.recordingProblem=error.message;if(alive()&&panel.hidden)toast(error.message)}
  finally{busy='';paint();watch()}
 }
 // The panel opens while the mouse is over the dot or the panel, and for the keyboard on focus. It stays while text
 // in it is being marked, and a press on × or outside closes it.
 let closing=0,marking=false;
 function toggle(open){
  clearTimeout(closing);
  if(panel.hidden===!open)return;
  panel.hidden=!open;view.recordingOpen=open;button.setAttribute('aria-expanded',String(open));
  // In the page's top layer while it is open, and followed as the module scrolls.
  try{if(open)panel.showPopover?.();else if(panel.matches?.(':popover-open'))panel.hidePopover?.()}catch{}
  root.ownerDocument[open?'addEventListener':'removeEventListener']('scroll',follow,true);
  if(open){place(true);if(!busy)call('module').then(paint).catch(error=>{if(alive())status.textContent=error.message})}
  watch();
 }
 // Shut with the module's window, for the top layer would otherwise keep it on the screen.
 const dialog=root.closest?.('dialog'),shut=()=>{if(!control.isConnected){dialog.removeEventListener('close',shut);return}toggle(false)};
 dialog?.addEventListener('close',shut);
 const leave=()=>{clearTimeout(closing);closing=setTimeout(()=>{if(!marking&&!control.matches(':hover')&&!control.contains(document.activeElement))toggle(false)},350)};
 control.closeToolbarPanel=()=>toggle(false);
 control.addEventListener('mouseenter',()=>toggle(true));
 control.addEventListener('mouseleave',leave);
 control.addEventListener('focusin',()=>toggle(true));
 control.addEventListener('focusout',leave);
 panel.addEventListener('pointerdown',()=>{marking=true});
 // Taken off again with the control: a module is painted again many times in a lesson.
 const doc=root.ownerDocument,released=()=>{if(!control.isConnected){doc.removeEventListener('pointerup',released);return}if(marking){marking=false;if(alive()&&!control.matches(':hover'))leave()}};
 doc.addEventListener('pointerup',released);
 root.addEventListener('pointerdown',event=>{if(!control.contains(event.target)&&!panel.hidden)toggle(false)});
 // The dot itself only starts (9.12.2026). While this module records, or waits for Wispr Flow, a press opens the panel,
 // where Stop optagelsen (or Fortryd) is.
 button.onclick=()=>{
  const s=view.recording;
  if(busy)return;
  if((s&&!s.enabled)||s?.recording||s?.armed){toggle(true);return}
  view.recordingShown=null;view.recordingLiveOpen=false;act('record');
 };
 function stop(){
  const s=view.recording;
  if(s?.recording)act('stop',{},'Optagelsen er stoppet. Den lægges ind i modulet, når Wispr Flow har skrevet den ud.');
  else if(s?.armed)act('stop',{},'Modulet venter ikke længere på en optagelse.');
 }
 control.querySelector('.module-style-close').onclick=()=>{toggle(false);button.blur()};
 control.onkeydown=event=>{if(event.key==='Escape'&&!panel.hidden){event.preventDefault();event.stopPropagation();toggle(false)}};
 control.querySelector('[data-recording-copy]').onclick=async()=>{
  const text=view.recordingLiveOpen&&view.recording?.recording?[...(view.recordingLive?.rows||[]),heardText()].filter(Boolean).join('\n'):view.recordingShown?.text||'';
  try{await navigator.clipboard.writeText(text);toast('Transskriptet er kopieret')}
  catch{
   const selection=getSelection(),all=document.createRange();all.selectNodeContents(liveScroll);selection.removeAllRanges();selection.addRange(all);
   toast(document.execCommand('copy')?'Transskriptet er kopieret':'Teksten er markeret. Tryk ⌘C for at kopiere.');
  }
 };
 // The box at the top and the list under it have the same buttons' work.
 body.onclick=items.onclick=event=>{
  const target=event.target.closest('button');if(!target)return;
  if(target.dataset.recording==='on')act('on');
  else if('recordingStop' in target.dataset)stop();
  else if(target.dataset.recordingShow)show(target.dataset.recordingShow);
  else if(target.dataset.recordingDelete){
   // Two presses: the first asks, the second deletes. The question goes away again by itself.
   const id=target.dataset.recordingDelete;clearTimeout(askTimer);
   if(asking!==id){asking=id;askTimer=setTimeout(()=>{asking='';paint()},4000);paint();return}
   asking='';if(view.recordingShown?.id===id)view.recordingShown=null;
   // One still being written out is let go of before it is laid in; one laid in is removed from the module.
   act('delete','waiting' in target.dataset?{meeting:id}:{id},'Optagelsen er slettet fra modulet');
  }
  else if('recordingLive' in target.dataset){view.recordingLiveOpen=!view.recordingLiveOpen;paint();if(view.recordingLiveOpen&&!busy)call('module').then(paint).catch(()=>{});watch()}
 };
 paint();
 // A module painted again keeps its open panel; a module opened anew asks once, so its dot says what it has.
 // A module painted again while the panel is read keeps it: whether the mouse is still there is seen a moment later.
 if(view.recordingOpen){toggle(true);closing=setTimeout(leave,700)}
 else if(snapshot.wispr?.enabled)call('module').then(()=>{paint();watch()}).catch(()=>{})
}
// name, status and tone are escaped here. icon, text, actions and extra are HTML: the caller escapes any text in them.
// A connection's "⋯" menu closes on Escape and on a press outside it (13.12.2026: only "⋯" closed it).
document.addEventListener?.('keydown',e=>{if(e.key!=='Escape')return;const open=document.querySelector('details.conn-more[open]');if(!open||$('#detail')?.open)return;e.preventDefault();open.open=false;open.querySelector('summary')?.focus()});
document.addEventListener?.('pointerdown',e=>{for(const open of document.querySelectorAll('details.conn-more[open]'))if(!open.contains(e.target))open.open=false},true);
function connectionRow({icon,name,tone='',status='',text='',actions='',extra=''}){
 return `<div class="conn-row"><span class="conn-icon ${esc(tone)}" aria-hidden="true">${icon}</span><span class="conn-text"><strong>${esc(name)}${status?`<em class="conn-pill ${esc(tone)}">${esc(status)}</em>`:''}</strong>${text?`<small>${text}</small>`:''}</span>${actions?`<div class="conn-actions">${actions}</div>`:''}${extra}</div>`;
}
async function syncFetchedLectioContent(){
 scheduleModuleGeneration++;scheduleModuleCache.clear();scheduleModulePending.clear();timetableFetched.clear();
 // Also behind another page: Overblik went on showing a lesson as it was before it was cancelled or moved.
 await loadSchedule({force:true});
 const view=openModuleView;
 if(view&&!view.pending&&$('#detail').open){
  const detail=await scheduleModuleDetail(view.module);
  if(openModuleView===view&&!view.pending&&$('#detail').open)paintOpenModule(view,detail);
 }
}
window.addEventListener('focus',()=>{sendPresence();refresh()});
window.addEventListener('blur',()=>sendPresence());
document.addEventListener('visibilitychange',()=>{sendPresence();if(!document.hidden)refresh()});
window.addEventListener('pagehide',()=>sendPresence(true));
setInterval(()=>sendPresence(),15000);
sendPresence();
// The module the materials page is adding to, only until the student leaves that page.
let ownForModule=null;
function navigate(p){
 if(p!=='favorites')ownForModule=null;
 if(p==='settings')p='instructions';
 // A page's own window shows only that page; another page is opened in the app.
 if(typeof PAGE_WINDOW!=='undefined'&&PAGE_WINDOW){if(p!==PAGE_WINDOW)window.webkit?.messageHandlers?.lectioOwnWindow?.postMessage({action:'show',page:p});return}
 dialogSequence++;
 if(page==='mainmenu'&&p!=='mainmenu'&&typeof leaveMainMenu==='function')leaveMainMenu();
 // WebKit throttles replaceState, including writes of the unchanged URL.
 if(p==='login'?location.hash!=='#login':location.hash||location.search)
  history.replaceState(null,'',p==='login'?'#login':location.pathname);
 // One of the study pages (nyt.js) may stand in Træning's place, or be about to.
 const study=typeof nytTurn==='function'&&nytTurn(p);
 if(page==='training'&&!study&&(p!=='training'||typeof nyt!=='undefined'&&nyt.over)&&typeof trainingLeave==='function')trainingLeave();
 if(page==='chat'&&p!=='chat'&&typeof generalChatLeave==='function')generalChatLeave();
 if(page==='assignments'&&p!=='assignments')assignmentSequence++;
 page=navs.some(n=>n[0]===p)?p:'overview';
 query='';filter='all';$('#search').value='';
 if(['absence','messages'].includes(page))loadService({entering:true});
 else if(page==='assignments')loadAssignments({entering:true});
 else render();
 if(page==='grades')loadGrades();
 if(page==='favorites')refresh(true);
}

function tidyPageDetails(){
 const items=[['.answer-footnote','Om besvarelser'],['.examples-explanation','Sådan bruges dine eksempler'],['.examples-footnote','Om dine gemte eksempler'],['.instruction-application:not(.shared-answer-rule)','Sådan bruges instruktionen']];
 const content=$('#content');
 for(const el of content.querySelectorAll(items.map(([selector])=>selector).join(','))){
  if(el.closest('.design-details'))continue;
  const box=document.createElement('details'),summary=document.createElement('summary'),body=document.createElement('div');
  box.className='design-details';summary.textContent=items.find(([selector])=>el.matches(selector))[1];
  el.before(box);body.appendChild(el);box.append(summary,body);
 }
}

function renderSchedule(){
 const content=$('#content'),key=scheduleView==='week'?'week:'+scheduleWeekKey(selectedDate):'day:'+dateKey(selectedDate);
 const selector=scheduleView==='week'?'.weekly-scroll':'.daily-scroll';
 const previous=content.dataset.scheduleScrollKey===key?content.querySelector(selector):null;
 const top=previous?.scrollTop||0,left=previous?.scrollLeft||0;
 overview();
 content.dataset.scheduleScrollKey=key;
 if(top||left){
  const scroller=content.querySelector(selector);
  if(scroller){scroller.scrollTop=top;scroller.scrollLeft=left}
 }
}

function render(){if(accountRestarting)return;if(typeof renderLectioLock==='function'&&renderLectioLock())return;if(page==='settings')page='instructions';if(page==='overview'&&moduleHoverTarget?.isConnected){moduleHoverRenderPending=true;return}hideModuleHover();document.body.classList.toggle('overview-page',page==='overview');document.body.dataset.page=page;document.querySelector('.connections').style.display=page==='connections'||page==='setup'?'block':'none';document.querySelector('.connections').open=true;renderChrome();renderActions();renderStatus();/* A page's heading stands alone: no line under it explaining the page. */const names={overview:['Dit skema',''],connections:['Forbindelser',''],homework:['Dine lektier',''],assignments:['Opgaver',''],absence:['Fravær',''],grades:['Karakterer',''],training:['Træning',''],exams:['Eksamen',''],opgaveretter:['Opgaveretter',''],chat:['Chat',''],billedbeskrivelser:['Billedbeskrivelser',''],messages:['Beskeder',''],documents:['Dokumenter',''],favorites:['Materialer',''],instructions:['Faste instruktioner',''],profile:['Min profil',''],mainmenu:['Hovedmenu',''],'ai-settings':['AI-indstillinger',''],lectio:['Lectio',''],automation:['Automatik',''],'answers-settings':['Besvarelser',''],'module-context':['Kontekst',''],login:['Log ind',''],setup:['Kom i gang','']};$('#heading').textContent=settingsNavPages.has(page)?'Indstillinger':names[page][0];$('#subheading').textContent=names[page][1];renderSettingsTabs();({connections:()=>{$('#content').innerHTML=''},overview:()=>renderSchedule(),homework:homework,assignments:assignments,absence:absence,grades:gradesPage,training:()=>typeof nytOver==='function'&&nytOver()||trainingPage(),exams:()=>typeof examsPage==='function'?examsPage():$('#content').replaceChildren(),opgaveretter:()=>bookReviewPage(),chat:()=>typeof generalChatPage==='function'?generalChatPage():$('#content').replaceChildren(),billedbeskrivelser:()=>typeof pictureDescriptionsPage==='function'?pictureDescriptionsPage():$('#content').replaceChildren(),mainmenu:()=>typeof lectioMainMenu==='function'?lectioMainMenu():$('#content').replaceChildren(),messages:messages,documents:()=>typeof lectioDocumentsPage==='function'?lectioDocumentsPage():$('#content').replaceChildren(),favorites:favoriteBooks,instructions:instructionPage,profile:profile,'ai-settings':()=>aiModelDefaultsPage(),automation:()=>automationPage(),'answers-settings':()=>answersSettingsPage(),'module-context':()=>moduleContextPage(),login:()=>loginPage(),setup:()=>setupPage()})[page]();tidyPageDetails();if(typeof pageFrameSync==='function')pageFrameSync();if(typeof animatePageEnter==='function')animatePageEnter();document.querySelectorAll('button[data-page]').forEach(b=>b.onclick=()=>navigate(b.dataset.page));document.querySelectorAll('[data-book]').forEach(b=>b.onclick=()=>openLocalDocument(b.dataset.book,(b.textContent||'').trim()));bindAnswerButtons($('#content'));if($('#preview'))$('#preview').onclick=()=>{demo=true;selectedDate=new Date();render()}}
// title and desc are text and escaped here; extra is HTML.
function empty(icon,title,desc,extra=''){return `<div class="empty"><div class="emptyicon">${ico(icon)}</div><h3>${esc(title)}</h3><p>${esc(desc)}</p>${extra}</div>`}
function wordIcon(){return `<img class="word-app-icon" src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAABGdBTUEAALGPC/xhBQAAACBjSFJNAAB6JgAAgIQAAPoAAACA6AAAdTAAAOpgAAA6mAAAF3CculE8AAAAeGVYSWZNTQAqAAAACAAEARoABQAAAAEAAAA+ARsABQAAAAEAAABGASgAAwAAAAEAAgAAh2kABAAAAAEAAABOAAAAAAAAAJAAAAABAAAAkAAAAAEAA6ABAAMAAAABAAEAAKACAAQAAAABAAAAQKADAAQAAAABAAAAQAAAAACU3PoRAAAACXBIWXMAABYlAAAWJQFJUiTwAAACnGlUWHRYTUw6Y29tLmFkb2JlLnhtcAAAAAAAPHg6eG1wbWV0YSB4bWxuczp4PSJhZG9iZTpuczptZXRhLyIgeDp4bXB0az0iWE1QIENvcmUgNi4wLjAiPgogICA8cmRmOlJERiB4bWxuczpyZGY9Imh0dHA6Ly93d3cudzMub3JnLzE5OTkvMDIvMjItcmRmLXN5bnRheC1ucyMiPgogICAgICA8cmRmOkRlc2NyaXB0aW9uIHJkZjphYm91dD0iIgogICAgICAgICAgICB4bWxuczp0aWZmPSJodHRwOi8vbnMuYWRvYmUuY29tL3RpZmYvMS4wLyIKICAgICAgICAgICAgeG1sbnM6ZXhpZj0iaHR0cDovL25zLmFkb2JlLmNvbS9leGlmLzEuMC8iPgogICAgICAgICA8dGlmZjpYUmVzb2x1dGlvbj4xNDQ8L3RpZmY6WFJlc29sdXRpb24+CiAgICAgICAgIDx0aWZmOllSZXNvbHV0aW9uPjE0NDwvdGlmZjpZUmVzb2x1dGlvbj4KICAgICAgICAgPHRpZmY6UmVzb2x1dGlvblVuaXQ+MjwvdGlmZjpSZXNvbHV0aW9uVW5pdD4KICAgICAgICAgPGV4aWY6UGl4ZWxZRGltZW5zaW9uPjEwNDwvZXhpZjpQaXhlbFlEaW1lbnNpb24+CiAgICAgICAgIDxleGlmOlBpeGVsWERpbWVuc2lvbj4xMDQ8L2V4aWY6UGl4ZWxYRGltZW5zaW9uPgogICAgICAgICA8ZXhpZjpDb2xvclNwYWNlPjE8L2V4aWY6Q29sb3JTcGFjZT4KICAgICAgPC9yZGY6RGVzY3JpcHRpb24+CiAgIDwvcmRmOlJERj4KPC94OnhtcG1ldGE+CtiBoZMAABaYSURBVHgB1ZtZjJxVdsdPbV1VbXe3225vLMbGrDGYgUw8CTNRLM2M5iEk4QWQ8kCUFxReGGlEogghRUhIUV6iDIqE5JcoSEiBCGmCIBEzzBglbCETgmGMwTbGK3a37d632vP7n/vdr77uLrvNogy57Vt3O/fc8//fc5fvq3LOPkd46qmnyg888MC60dHR4WKxuG5oaGigUCj09/X1rWm3232fQ9WXFs3n83XCXKvVmp+ampppNpuTmzdvnnjuuecmH3nkkdqXHgAFOSl59NFH11y4cOF78/Pzf8OArzLgIcCOEmeJtU6n0yD+ukJDNiS2jMo22ShbZbNsT4hwLEl+1cSF9+7dWzx//vwfoPBnDLD460L4RceVzbJdGITlSolw8G+88camxcXFp1Gy8EUN+Lr0EwZhEabVSHDwR44c2Qlzv/i6APiq7BCmDz74YOelSBD43KuvvroZwf1f1aBfNz14wv6XX355i7AmMeHDLL99+/bK3Nzcvq+b0V+1PcIorCDPR/Tu+idPnrz3/8Wab/em5BLVK4SFUVgT8DntjvmHHnpo7aZNm36Yy+Uq9PA2sbI0l7NcjpqO80VbBz/KUVQdPpXLWa3dsXOtnJ0lnWjnrBXFScOh6qqXfORpKzBmEYGC54286jKRchGZAjoLnu+2SbaPj/61HSupoOAm8pGxN6ARhlxFWMG8f9++fbMSzR09evQH119//b/Q2BcJcEVX8CEFwvdpw+y/MPCjttmZutlE04zsqkGAqi2zMsJlFFViuqyuQrlP7aSScTnJEqvo6O83G7m2YxUKOZw7crDcAE0UGOvHjh37oxtuuOEVcZbbuHHj9x28Q1ne5fJlzfL7gP1vhjzK/evsrNkk6SyG4QirBnlAFkwkoJwAdWIygKOsp5Khfz9o6zNmLbzvqp14gu6kkYRlFmiChVWYafpp8b777hvgKnun5DpXYnFGoVg+3MzZrwB/AgMmFsyaGKVV1MHoK8DvMnRxb6FLSOmY5mNdkopwmel9MEDlJsILkJ67CPEbOzY0TJ62dJejbzbIC4RZ2IsPPvjgEPf5q7MCV5KX8jFc/lOUnZtLDMAYAW8TnQTKqwUBaSG/JAqgoup75ZM2AS8qLx0ig0x9nr1niD1FNsgLNEs9gjALe5GHiPUU4IyAsrB4vBQ+etXR0gLhOTbEcdx/njWvcRy00kye7KoBWwMIUtT5BpgCE0Ci6mOdy6hMdPBJynwkxLNFY5tjlzEKbmCSkgizsBfXESj7Q4N2dreeiiUhKkkqpatG3Qz0zgLeu6mropiP+SVKLl2IIERENsZ6pVmSYlmAszLuBQwebHA03UGxyYPb5oU1wl4cHBwcYE0UOR+7wqvkBLBOZMlbAwv8tHHFzkXyQaOPs4oymiPoLLBYJ5AeJad8lE/Aq5ySQJ2G9Bg/eqyBZCN07MVKRQeHH6/M3JVZzDgMylpLBiPpHRAUOQpK1G9JGitUT95jIpMCp4ODpl2bX1qPXFom7+RJhgGzc38pTEx6QdiLpVJpjQqfywNkJMbI4MsFb05koujyNCzUBAzK0llGMILVOCkJ5N3VE1kBj3sCB5LLuW2yj9jDAdxkYRb2Im9WvvCbHMZbEWJdTKMAtnhQvfLL272CSvcCGZ/IRfAxFSlqc9cnn7o/dSJGbfrUPTWUlPYOwh4vj+7+l3KXXt3DQKFFeQ0ThxLry5mPbeqRzaus4KA4ttytSVX2CFIdZwLsmxud24mcH5PUu3eQigAniI7pQlhlWacE0P8LhSVgKOQxTrc7EgfgHxISmkuF2B5lBBpZRQce88ilS4RGB06aegGDNmCwrZ7uSnSU7suElADN/hV5AArjxhb1agzFvNqSqLwMTD1BApkgcAqqVt7lspVRnjRicVyJvK9ztdFHnqBLge4LC7N88O4n9QDppop/PUNKQM/WXpVRmTRmjNQDiGZd0Z/kaNODzmphmRqfTieY/k4m4CKpYtTzDJJzdgMBeVAU2clmz7ZtnU4B2SjFit0kFJZ9pgT47KtjBJUIOnsyxjn1B2BXnN60kFOXAkaVE8S6huphxo1YNmCvYhxS9mpX0lOf+pdI+6SLqFT1nib5UkwbuP0Ep8FEztrcadu4RAcX1Pjs9pGHMDR16cSRTQlQq9xmqXRSTKtdQqIhSBmhjBa5vM13rDVNOtOxPLck7QVODql7B6k4il7SKy0yA5LR87+M0/XX60hLlOVdqvNUZUjocBudZsxpHsi2bYcA9gFNkELPZU3/GJYQECuvJI06yljVxoC5ixhwoWOfjbXs4nTLFhfbYSmgrJCASo2mrIFVLkGRUgEJgClje1eWfKLDyUj6BZKSycRbGnhBtYoGiEuvwoyjJXO5kBJwxZtg1Ob+hXHcQmbHO3b2XNuOnWna9FzL5htta/KoFoH7jCVAI/ACZdXHWc3KxrdDWVknREQxflY2lNGDC+bd7f2FR+IB8oRocO80JaB386VrpXeRt0CzvAA5x/o7yczX2Ibb+L1ek+lMThaQL4OoSXuKb2SkktEyCdMUri5tpPWk6Z28LVGDbFCpjBqSslIUttO1Tlto9sT7uHTvjyUExPF6i2Zq5Wb8TQF+at7ss4ttzmLAY1iTtEFsukxqi89EYpcrUj6OF/NhBBEYNrA4YrZd5Gp9q07B30xq9unTYlPxvqoXiRKifnnI7gspAaGDYC0PUsCmRqKdXkHD57XuEB5n0xPYFr7YYDqzkWXNzQ5pGSHFbE6aLc9rFuMalbFhfknVnJQl6mJZ2SChT9dFKtsU/SbovZFPgGfBqo9C7Kd8SoAKvQO7McCn5tv24Wdmo9M5X98zzY4dpm5sgvU+z0bAc3G+1rJyo2k5ovYAziPOa8GBmDVV66xdGxBhrB+oMhxb9TAj2KFWn7oOhLJaQjmkXlAT5Amk/lqJB7RJVa2uPmokWEouEVICxFQvtorM7LGxjv3zu0V7/3jLpqbq1gRsW++fWg1PW82mtZo4PmmBujJpiXKrxYJI0lypYI2rN1nnumswPO84ZBNaHJk8xYFivNKARKnK1Ai0igKXehEEUueXMES0BOR1Lpp8uHOp4yVCSkCvdrnVNGf7C+8W7M2DdRsbnQRonWOmRdoEPKAB2VY+KbcBHPKhXXmRIF2l6Slrl/ssd9UWB0lV2Cx9NinIaM2qp7EcUsej5kAH/UJOj8DqoxNAeREaZ1/gxdXlQkqAewCSOe+lLtpYOnZ0tGOHTnfs/NgkwOqADmA7bQETSM1+JADHxTPkHV6feIrqWiKtUbfSqdOW37oJ3XgBRvufDCU6KE8ZnjSSIRDeLrOoV5Ps9b60xc1XS0kniCD4Zil5pGJwlRSynp4S4ELqrEz3wyZ44zszXbN2g/fOgC50WOu5ptWZfX6Q4LOd6zSZAS0JHYUQI5KIeS7suTwnBPuACJAtrbl59gf08PJe7iuXDUdmMLRrLvCwI7TJqG6L20dRm7FokLmKek2np0GNFy5DtImNTFDpc2yCUkQXjNeMi4DH/nir3bGz3577xajt+8lJq3KTefLPbrLf2LHWFhab9pc/fs/e+WDUbr9h0H78F3t86B/99ev23sFRK/flAcyGiFG6wPj6JY0gXNjLyRxk8jJ8aRQ4ERgef0WFEwDPDe4jLT03X0GQDR7CEkCNe0GSakS9LAV4jljj5qOj8MZrqvbt2wadlOGBvH1797Dt2jFg37x12G69fgAi6nbjNsq7Ruzqzf12kcsCJnEKtuFSdwSM9JjjzkCMefaCRowM7W3e3ktG7cw6QOuYWGeiajwEzdUafgKF5wHRkvwJ17Io4E5A6iYCrBBTzzM/eIDcXJverz7hiYNw3ZaKreERdMv6kg0NlGwB5tXtpu0DyLUhYNDlDh2fsrNjswyEAe6e7cToxHD6dUEon0R8X3lOVr50VYxAQ7vXIRPamKNCwS7M1O0k39K408o9FJRk8Xhl9yPdA1ISum0yGdZYx6x7EVBk7X98YtrqTOHGdWUbGSrats0VK/McvMg01tnUbto+ZP2VnN24Y52P+/7HF2xmtmbVPq6r2gcgh13E/9hmGU3LAhvxWNmsK60DSMo6PXRESkbRH5TwCvX0ZUR7OV+wmYWmvf2fn9m13+UpI18JO4OTgMDyEMmh3gmI4GOayjt7EID754klNrRTZ2fsAt9+bt1QAXzZdlzT7wZPzTUAWbSrNq2xazevIWVPAO//HBzjlMD9eVemZ3RVNs6wJPo4FajjgAxgGEvNecAGWvTQI3ooY/DSVPWhTRetBb6UPH3kgk1yIatWNrBMkZcAYQUmVWbOxtQDVN87aIvStwDygJZNTzft2OlZu2qkYrfg7juvGfAvR/a/fda+ccsGG2Rd3HUr6do+G59kyXw05sZqWWhX17FSe/mI1QqsH9y2G3rMVFqVZhCPeVJlpVP7FDe28vqKVcs8ZaI2SKkxypPNhEhMSoAqFKO4urqnoFyzr+MP/+UW2LBDn07Zd74xYt+6fYNt3bjG5pjVf/v3k7ZuoGx3QsJ3776WZVCyT09O2gmi1n8gAO2QaGBP32r4IZ8M5oMnFng9ea2NOGMxRdyBSZQ6Xm9bgfv6AORXOWm0TOIRKYaERXr0Aw/HpHISliwB1blwbFVZe4CvWt3O5QktO8zGtsg+cMfNw7h/3s5fXLR3Dpyz37x1xHbftMH23L7V+rj6fvDReZucnHf7w16CQvm1fqGjWSIv4yWgP/+ney3Bz2oHLMO9RrXJP69wGckVRADHk16IFHVMhWYZz7+0sAK8tKYeoMLyEMgIS6CgmQN8icvNidPTNjnD6mVgbVjHTk3b6TNT9uGRi9b83k43rAlBBz4ctVaNvYNZEQFh1WIf4IulPMayYSnqVpiC7YKjkj6XIYBNQzuGrsF828t3/kXL+yNrMuvLAfUopwTEJbBEBnA5DM/j/kV/Ddu2Eu+uzl2YsdELC7Z5ZA1HGz+QOHzRFvmO/OOjF2yOzVB2z7MhfXx4jPWJ57geiKRBpJUwtshCLRQxmPIKAqSAqD9X5iSIDIUuIfEqLdDSUyyW2EiRS2ZdExjXunft8bFiCWRlggIIYOblAR1IKOG2s7OLdvT4BBtdxRY5rA+w02vNnTjNmj8z48RcnJxjDxgP2zUM5ASUqGeAvMCLBI6vHMYHAhLXlTfw5wQIDCG7HLIEaOYlJ/BaBvyAmzFkSQLc9w9XsfRDAkng5WtHF6rs/pc0IYUCNeikLmgDgYAiaR8u/PfPvMfA77MBNn1JVCtFGx9fsB/+1Sv+arvGjezc+TlmWS4uQxOgibtq9kVCTiRQJxICuAx4J0BtIiKbqhjK0avy6HEC3FMDhLAQ1BcoxJBzWF4l7EV+PTlHRvcPviHOUJN0qvIyvpDMvHxZtzkRMDG1wCuxhs3h6g1egmrn1ZPYqc94auShSEcT+IjMSmKsjMwXeA+Mq/oSoC1dAsxgCjKRF8i07pIEBPcPS0Bj8YiOHRFuyFMkRHRaJsIs7CJgAd3a4TB3aRAf27aUbXhtzuammSndCNnLOsWcVbjZ1dncWk26cb+Xt+n5o8SM68vM8CEAmCIgclH9kK+8jidBCIAdLYWUAMm4l6hPMrtOiopxWbi2lNBAbCSAGfQ9JWzWklwy7V7R/aBvS9iL4+Pjs6xLLYMVvxFsAWwLN74f/M6wvfDTWRufQIypbhNLxDJnb4uvZ9q8ieh0RJBejKIpNVwFEUCVPKEybLmBLU5S8ACA+RLQ+g8gnSw6+JLwtOv6rghyfAZpi3uA1r97AEdvWEo6soWfvzjtbkn48DF4lhL2Iv+xYAp3WEDBGj3fLw9NSPjWHSO2frBkbx8YtbOj87bIE4g2v5OjDTs1yhLo8L6Aa3Ke78T4yWoYVMbz5//yPDNXhixf3YAX9Pmy0NLIaw/wWRcRIkFkyREDAdobFCIZoT4hJEOOwCuGPYU+jl4fob8ryXxIVj+ZFfZirVaboDBB55EGt7xeQTfNG3nI2bltrdX0loe1odn+5eGa/d0LDZvhXkADa4hZSQb1XR9wmlk30PcC8nJ9YsH3gwQsBkWQgRAxEerAmeQ9g5zanNrUVBFVIBaJCWehrQcH8giNL8zCXnz22Wen7r///jP8cPDG7IaRak8yAq07oa9xlGimv3lL3v7w7pz90/5Bm+DG19CbYCgQBw4EYG4ssyoS/Bh0sFCVuL4ABdCJrPqgIO2vvPcRATFk8z6E3//7uWFuGAjuHyRXLgFx0scexH8LOCPsxZ///OdzbAYHqtXq3qi+ZypDnVEZx6DkNd/3fqfKa6ic/etbeb4jqPvbGLEcQYUZE2DNqNYtsx5Be10ALoIQ8n7Zdo0iXSEIuIxQ6Oa1F/Sxwd5ydd2u2cBGTZPeZwYZF+5+YJyWysLCwgFh10Woc+rUqf0DA2sfZjPs83d33lUXiqgkDIopSR2qNQgDVysFu//3qnbdxoK98suiHR9t2/wi3sJR4IYLbAZoICaAUr0URbJQmOQzdWqXkV0IS3M06kS6aWvdfv+ueR6GAIhdsk+9ss8CqhF4lrp+LL1fAhKr7N27d91LL730PL+a+t3p6Wk6e2/Jrxp0VOrerxeRkzMtO86XpPqqbIavx/Uiw2fBQQadwSNC/Yq8z3YytgMnv4ot+tJm42DTdmxu2gA/+OvjiK7ytMkJKz5XhKHBIavVa/9xzz333P/aa69NajR5QfHdd9+9d/fu3f8wMzNT0QuMnrRLOk5FkldRnqIDxN/+cmro+OTxv3siSJnke4QuvoxAHOMy/VJViWqRKdD6gUWRI9o3Q5ZBTrdZF+ZX5JxAePrigQMH/vSuu+76CdX+tYJ46uMXo/24xd8ODw//ycTEBK5DZxrUOaZkPcgply8PNei00Obo4MlLRvuBNEQdSmOQg2TLsT6k3RblIicxn6ZklNc2AW7cn7wqFJS6F4KFyg0bNnBdH//HHTt2/AhP52tdq+scct0cCQL93t13330nZGxjk6ApG6LWbJ3y3XoNrH2hgCWahTTilp5Xms0jm5YTeX3PH+qCG2tW5eZc8tCRyWfrqGdpZ8BHm5TyLAM7As9/qHz9ySeffHT//v2TNOjM13e6HpyEN998c37nzp3v3HzzzbtEgu4FLb3Kcn1hFgPgpQMEFd065eSC6uczQlkp/3rUhQ2rgLBmSTPJVpj0V7qyTnqjnOclE4zIfKpGbl8yvFq7/uvPPPPMI4899thxGgTev5ONBFD2l665F198cdJqtv/O37pzkP8bfAsK9JN6XxISimHlgIGa0B5aV5qlmrgmEw0kyrmnRhhJnYpRR0yT2fBh0rrYT7VacxCi3X5wYNDKlfIiS/rZJ5544s8ff/zxE0gIuAjwSdfY2aCy3tjplyv9b7311vdvu+22hyDht1HYp6uy3gk2SfXbYu0TYY27rqAnZhPNKi4fJAh++U/3GFGEu+keIdBc6FguRX39VmdZv33o0KF9e/bs+Rmjac0LePID/zB+L9tUJwIU87t27Rp++umn9+zYsWMvy2I3A2xlYP0fg34I0PsEeVHB7+0RPBVC3Z0hVVwm9HThjHwPXSKf5aFbD9+p5viNRmce0JMs27OcZO9/8sknrz388MPvHDx4kB/wuHcLfDrzUXsvAmKbH48URITk8hyTazk/161fv37dyMjIEP/9bC03yOrAwEAVA8qx4/9FymzXZqdmF/Q3NjY2qwcbdvjJ559/fpL/BcePdxy0pkSg5fa+5kmXhP8FrZmZsIpsfRYAAAAASUVORK5CYII=" alt="" aria-hidden="true">`}
function moduleAnswerKey(m){try{const u=new URL(m.url);for(const key of ['exerciseid','absid'])if(u.searchParams.has(key))return u.pathname+'?'+key+'='+u.searchParams.get(key)}catch(e){}return m.url||m.title||''}
function isWordMaterial(material){return [material.source_file,material.title,material.url].some(value=>/\.docx?(?:$|[?#])/i.test(value||''))}
function isFileMaterial(l){return /\.(?:pptx?|docx?|pdf|txt|xlsx?|png|jpe?g|webp|gif|tiff?)(?:$|[?\s])/i.test((l.title||'')+' '+(l.url||''))||safeUrl(l.url).includes('lectio.dk/')}
function isPowerPointMaterial(material){return [material.source_file,material.title,material.url].some(value=>/\.pptx?(?:$|[?#])/i.test(value||''))}
function materialDisplayTitle(material,fallback='Materialet'){return String(material.title||fallback).trim().replace(/\.pptx?$/i,' – PowerPoint')}
function materialOpenLabel(material){return isPowerPointMaterial(material)?`<span class="sr-only">Vis slides</span>${ico('arrow')}`:isWordMaterial(material)?`${wordIcon()} Åbn Word`:isFileMaterial(material)?'Åbn fil':`Åbn hjemmeside ${''}`}
function moduleMaterialFormat(material){
 const values=[material.source_file,material.title,material.url].filter(Boolean).join(' ');
 return /\.xlsx?(?=$|[?#\s])/i.test(values)?'Excel':isWordMaterial(material)?'Word':/\.pdf(?=$|[?#\s])/i.test(values)?'PDF':isPowerPointMaterial(material)?'PowerPoint':'Fil';
}
function bookCoverUrl(book){
 const cover=book?.cover;
 return typeof cover==='string'&&/^(?:data:image\/(?:png|jpeg|webp);base64,[A-Za-z0-9+/=]+|\/assets\/[0-9a-f]{64})$/.test(cover)?cover:'';
}
function materialBook(link){
 const books=snapshot.library?.books||[];
 const named=books.find(book=>book.id===link.book_id);if(named)return named;
 const normalize=value=>String(value||'').normalize('NFC').replace(/\\/g,'/');
 const source=normalize(link.source_file),local=books.filter(book=>{
  if(!book.local_directory)return false;
  const root='/Bøger/'+normalize(book.local_directory).replace(/\/$/,'')+'/';
  const at=source.indexOf(root);if(at<0)return false;
  return !Array.isArray(book.local_files)||book.local_files.some(file=>source.slice(at+root.length)===normalize(file));
 });
 if(local.length){const longest=Math.max(...local.map(book=>normalize(book.local_directory).length));const precise=local.filter(book=>normalize(book.local_directory).length===longest);if(precise.length===1)return precise[0]}
 const host=value=>{try{return new URL(value).hostname.toLowerCase().replace(/\.ibog\.forlagetcolumbus\.dk$/,'.ibog.forlagetplenum.dk')}catch{return ''}};
 const domain=host(link.url),candidates=domain?books.filter(book=>host(book.url)===domain):[];
 if(candidates.length===1)return candidates[0];
 const title=value=>normalize(value).replace(/[–—]/g,'-').replace(/\s+/g,' ').trim().toLocaleLowerCase('da');
 const suffix=title(String(link.title||'').split('|').at(-1));
 const titled=(candidates.length?candidates:books).filter(book=>title(book.title)===suffix);
 return titled.length===1?titled[0]:null;
}
function moduleBookLogo(link){
 const online=typeof snapshot!=='undefined'&&snapshot.book_source?.local_books===false;
 let cover=online?(link.book_cover||''):bookCoverUrl(materialBook(link));
 // A link whose own page is not looked up wears the cover the book's other links have.
 if(online&&!cover&&(link.book_id||link.book_title))for(const m of snapshot.data?.modules||[]){
  const same=(m.links||[]).find(l=>l.book_cover&&(link.book_id?l.book_id===link.book_id:l.book_title===link.book_title));
  if(same){cover=same.book_cover;break}
 }
 return cover?`<img class="module-book-logo${online?' module-book-cover':''}" src="${esc(cover)}" width="60" height="32" alt="" aria-hidden="true">`:`<span class="module-book-logo" aria-hidden="true">${ico('book')}</span>`;
}
// Which boxes are open or folded is remembered per lesson for the rest of the week; a new week starts fresh.
// A key set with remember=false lives only while the lesson is open.
function moduleFoldWeek(now=new Date()){
 const day=new Date(now.getFullYear(),now.getMonth(),now.getDate());day.setDate(day.getDate()+3-(day.getDay()+6)%7);
 const first=new Date(day.getFullYear(),0,4);
 return day.getFullYear()+'-W'+(1+Math.round(((day-first)/864e5-3+(first.getDay()+6)%7)/7));
}
class ModuleFoldMemory extends Map{
 constructor(){super();this.module='';this.passing=new Set()}
 stored(){
  const week=moduleFoldWeek();
  try{const saved=JSON.parse(localStorage.getItem('lectio-module-folds')||'null');if(saved&&saved.week===week&&saved.modules)return saved}catch{}
  return {week,modules:{}};
 }
 open(url){
  super.clear();this.passing.clear();this.module=String(url||'');
  for(const [key,open] of Object.entries(this.stored().modules[this.module]||{}))if(typeof open==='boolean')super.set(key,open);
  return this;
 }
 set(key,open,remember=true){super.set(key,open);if(remember)this.passing.delete(key);else this.passing.add(key);this.save();return this}
 delete(key){const had=super.delete(key);this.passing.delete(key);if(had)this.save();return had}
 save(){
  if(!this.module)return;
  const saved=this.stored(),own={};
  for(const [key,open] of this)if(!this.passing.has(key))own[key]=open;
  delete saved.modules[this.module];if(Object.keys(own).length)saved.modules[this.module]=own;
  const urls=Object.keys(saved.modules);while(urls.length>300)delete saved.modules[urls.shift()];
  try{localStorage.setItem('lectio-module-folds',JSON.stringify(saved))}catch{}
 }
}
const moduleSectionsOpen=new ModuleFoldMemory();
function moduleSectionPrompt(){return '<span class="module-section-open"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg></span>'}
// body is HTML; title, key and classes are escaped here, and level is a heading tag or h3.
function moduleSection(title,body,key,classes,level='h3'){
 if(!/^h[1-6]$/.test(level))level='h3';
 return `<details open class="${esc(classes)} module-section-disclosure" data-module-section="${esc(key)}"><summary class="module-section-summary"><${level}>${esc(title)}${moduleSectionPrompt()}</${level}></summary>${body}</details>`;
}
function bindModuleSections(root){
 if(!root)return;
 // The videos the student has opened in this module (emptied when a module is opened: videos start closed).
 const moduleVideosOpen=bindModuleSections.videos||=new Set();
 root.querySelectorAll('[data-video-fold]').forEach(button=>{
  const key=button.dataset.moduleUrl+'\n'+button.dataset.videoFold,player=button.closest?.('.web-card')?.querySelector('.web-card-player'),frame=player?.querySelector('iframe');
  if(!player||!frame)return;
  // Closed, the video is taken out of the page, so it also stops playing. A background repaint keeps an opened one open.
  const paint=open=>{button.setAttribute('aria-expanded',String(open));player.hidden=!open;if(open){if(frame.getAttribute('src')!==frame.dataset.src)frame.setAttribute('src',frame.dataset.src)}else frame.removeAttribute('src')};
  paint(moduleVideosOpen.has(key));
  button.onclick=()=>{const open=button.getAttribute('aria-expanded')!=='true';if(open)moduleVideosOpen.add(key);else moduleVideosOpen.delete(key);paint(open)};
 });
 root.querySelectorAll('[data-module-section]').forEach(section=>{
  section.open=moduleSectionsOpen.get(section.dataset.moduleSection)!==false;
  section.ontoggle=()=>{
   if(!section.isConnected)return;
   moduleSectionsOpen.set(section.dataset.moduleSection,section.open);
   if(moduleSectionsOpen.size>200)moduleSectionsOpen.delete(moduleSectionsOpen.keys().next().value);
  };
 });
 bindModuleCollapse(root);
 bindModuleGroups(root);
}
function bindModuleCollapse(root){
 const kinds=['module-panel','module-task-section','module-task-card','module-task-column','module-teacher-task-group','module-topic-explanation'];
 const selector=kinds.map(kind=>'.'+kind).join(',');
 const headingFor=section=>Array.from(section.children).find(child=>child.matches('.module-panel-heading,.module-task-section-head,header,h4,h5'));
 const titleFor=section=>{
  const heading=headingFor(section);if(!heading)return '';
  const label=heading.querySelector('h3,h4,h5')||heading;
  // Task counts change as files arrive; the heading's own text stays stable.
  return Array.from(label.childNodes).filter(node=>node.nodeType===3).map(node=>node.textContent).join('').trim()||label.textContent.trim();
 };
 const kindFor=section=>kinds.find(kind=>section.classList.contains(kind));
 const identity=section=>{
  const title=titleFor(section),kind=kindFor(section);
  const peers=Array.from(section.parentElement?.children||[]).filter(peer=>peer.classList.contains(kind)&&titleFor(peer)===title);
  return [kind,title,peers.indexOf(section)];
 };
 const sections=[...(root.matches?.(selector)?[root]:[]),...root.querySelectorAll(selector)];
 for(const section of sections){
  if(section.matches('details'))continue;
  const heading=headingFor(section),content=Array.from(section.children).filter(child=>child!==heading);
  if(!heading||!content.length||heading.querySelector('.module-collapse-button'))continue;
  const scope=section.closest('[data-module-context]')?.dataset.moduleContext||section.closest('[data-module-tasks]')?.dataset.moduleTasks||'';
  const parents=[];let parent=section.parentElement?.closest(selector);
  while(parent){parents.unshift(identity(parent));parent=parent.parentElement?.closest(selector)}
  const key=JSON.stringify(['collapse',scope,...parents,identity(section)]),title=titleFor(section);
  const button=document.createElement('button');button.type='button';button.className='module-collapse-button';button.innerHTML=ico('arrow');
  if(section.classList.contains('module-book-links')){heading.classList.add('module-wide-collapse-heading');button.classList.add('module-wide-collapse-button')}
  const groupOverview=section.classList.contains('module-groups');
  // The chapter field under a lesson with content starts folded, until the student opens it this week.
  const foldedChapter=section.classList.contains('module-chapter-below');
  const controlled=groupOverview?Array.from(section.querySelectorAll('[data-student-group]:not([data-own-group="true"])')):content;
  button.setAttribute('aria-controls',controlled.map(child=>{if(!child.id)child.id='moduleCollapse'+(bindModuleCollapse.nextId=(bindModuleCollapse.nextId||0)+1);return child.id}).join(' '));
  function paint(open){
   section.classList.toggle('module-is-collapsed',!open);
   button.setAttribute('aria-expanded',String(open));
   button.setAttribute('aria-label',groupOverview?(open?'Skjul øvrige grupper':'Vis alle grupper'):(open?'Skjul':'Vis')+' indhold under '+title);
   button.title=groupOverview?(open?'Vis kun min gruppe':'Vis alle grupper'):(open?'Fold sammen':'Fold ud');
  }
  button.onclick=()=>{
   const open=button.getAttribute('aria-expanded')!=='true';moduleSectionsOpen.set(key,open);
   if(moduleSectionsOpen.size>200)moduleSectionsOpen.delete(moduleSectionsOpen.keys().next().value);
   foldModuleSection(controlled,open,paint,section);
  };
  // The whole bar opens and closes the panel; buttons and links inside it keep their own action.
  heading.onclick=event=>{if(event.target.closest('button,a,input,select,label,summary,[role="button"]'))return;button.click()};
  heading.classList.add('module-collapse-heading');heading.append(button);section.dataset.moduleCollapseBound='1';
  // A task section where no task was found starts folded; the student can still open it.
  const noTasks=section.classList.contains('module-task-section')&&!!section.querySelector('.module-no-tasks');
  // Elevfeedback is open only when the module asks for a hand-in there; the student can still open it.
  const quietFeedback=section.classList.contains('module-feedback')&&!section.classList.contains('module-feedback-asked');
  paint(moduleSectionsOpen.has(key)?moduleSectionsOpen.get(key):!groupOverview&&!noTasks&&!quietFeedback&&!foldedChapter);
 }
}
// Folding glides: the box itself grows or shrinks to the height it ends at while its content fades, so what is
// below follows smoothly. Both heights are measured before anything moves. Moving only the content did nothing
// in a box whose content fills it, such as the Opgaveopsætning and Besvarelse columns stretched beside each
// other: they stood still and then jumped. Only the part on screen moves (the rest is out of sight and just
// follows). The new state is painted at once, so a second click during a glide turns it around from where it is.
function foldModuleSection(parts,open,paint,section){
 const motion=typeof matchMedia==='function'&&!matchMedia('(prefers-reduced-motion: reduce)').matches&&typeof Element!=='undefined'&&typeof Element.prototype.animate==='function';
 // Where a running glide has come to is read before it stops.
 const box=section?.getBoundingClientRect?.(),fades=parts.map(part=>part._fold&&typeof getComputedStyle==='function'?Number(getComputedStyle(part).opacity):null);
 for(const element of [section,...parts])if(element?._fold){element._fold.cancel?.();element._fold=null}
 if(section?.style)section.style.overflow='';
 paint(open);
 const view=Math.min(typeof innerHeight==='number'?innerHeight:800,section?.closest?.('dialog')?.getBoundingClientRect?.().bottom??Infinity);
 if(!motion||!box||box.top>=view||box.top+box.height<=0)return;
 // A folding box keeps its content in place while it shrinks around it, and is folded when the glide ends.
 const end=section.getBoundingClientRect().height;
 if(!open)section.classList.remove('module-is-collapsed');
 const room=view-box.top,from=Math.min(box.height,room),to=Math.min(end,room);
 if(Math.abs(from-to)<1){if(!open)paint(false);return}
 const timing={duration:open?260:220,easing:'cubic-bezier(.33,1,.68,1)',fill:'forwards'};
 section.style.overflow='clip';
 const glide=section.animate([{height:from+'px'},{height:to+'px'}],timing);section._fold=glide;
 parts.forEach((part,index)=>{part._fold=part.animate([{opacity:fades[index]??(open?0:1)},{opacity:open?1:0}],timing)});
 glide.finished.then(()=>{
  if(section._fold!==glide)return;
  if(!open)paint(false);
  for(const element of [section,...parts]){element._fold?.cancel?.();element._fold=null}
  section.style.overflow='';
 }).catch(()=>{});
}
// A website link as a card: the site's own logo and name, a clean title, and for videos a player
// (YouTube) or "Se i appen" (DRTV and others that cannot be shown inside the page) instead of page text.
const WEBSITE_NAMES=[[/(^|\.)dr\.dk$/,url=>/^\/drtv\b/.test(url.pathname)?'DRTV':'DR'],[/(^|\.)(youtube\.com|youtu\.be|youtube-nocookie\.com)$/,()=>'YouTube'],[/(^|\.)vimeo\.com$/,()=>'Vimeo'],[/(^|\.)tv2\.dk$/,url=>/^\/play\b/.test(url.pathname)||/^play\./.test(url.hostname)?'TV 2 Play':'TV 2'],[/(^|\.)wikipedia\.org$/,()=>'Wikipedia'],[/(^|\.)systime\.dk$/,()=>'Systime'],[/(^|\.)lex\.dk$/,()=>'Lex']];
// A site the app has no name for is named by its own address: "quizlet.com" is "Quizlet", "bbc.co.uk" is "Bbc".
function websiteHostName(host){
 const parts=String(host||'').split('.').filter(Boolean);if(parts.length<2)return host;
 parts.pop();if(parts.length>1&&/^(?:co|com|org|net|ac|gov|edu)$/.test(parts.at(-1)))parts.pop();
 const label=parts.at(-1)||'';
 // A name of two or three letters is an abbreviation and is written as one: "WSJ", "DR".
 return /^[a-z][a-z0-9-]+$/.test(label)?(label.length<4?label.toUpperCase():label[0].toUpperCase()+label.slice(1)):host;
}
function websiteInfo(link){
 let url;try{url=new URL(link.url)}catch{return {name:'Hjemmeside',host:'',video:'',youtube:''}}
 const host=url.hostname.replace(/^www\./,''),known=WEBSITE_NAMES.find(([pattern])=>pattern.test(url.hostname));
 const name=known?known[1](url):websiteHostName(host);
 // Other sites have a "?v=" of their own (facebook.com/watch/?v=…).
 const youtube=name!=='YouTube'?'':(url.hostname.endsWith('youtu.be')?url.pathname.slice(1):url.searchParams.get('v')||(url.pathname.match(/\/(?:embed|shorts|live)\/([\w-]{11})/)||[])[1]||'').slice(0,11);
 const video=youtube?'youtube':/^(DRTV|TV 2 Play|Vimeo)$/.test(name)?'external':'';
 return {name,host,video,youtube:/^[\w-]{11}$/.test(youtube)?youtube:''};
}
function websiteOrigin(link){
 const origin=(link.origin_materials||[]).find(o=>/\.pptx?$/i.test(String(o.title||'').trim()))||(link.reference_role==='material'?(link.origin_materials||[]).find(o=>/\.(?:docx?|pdf)$/i.test(String(o.title||'').trim())):null);
 return origin&&!link.direct_module_link?' · '+esc('Fra '+(origin.slide?'slide '+origin.slide+' i ':'')+String(origin.title).trim()):'';
}
// A slide's label carries its link: "Kapitel 2, afsnit 2.1: https://…" is "Kapitel 2, afsnit 2.1"; "Link: https://…" is only the link.
function linkLabel(title){return String(title||'').trim().replace(/\s*:?\s*https?:\/\/\S+$/i,'').replace(/^(?:link|se|læs)\s*$/i,'').replace(/\s*:\s*$/,'')}
function websiteTitle(link,info){
 let title=linkLabel(link.title);
 // A link without a name of its own is called what its page calls itself, when the page has been read.
 // The page's headline only: "Headline | Section | Site" loses what follows the first bar, and a last part after a dash
 // goes when it is the site's own name ("… - Berlingske"). A dash inside the headline itself stays.
 if((!title||/^https?:\/\//i.test(title))&&String(link.page_title||'').trim()){
  const whole=String(link.page_title).trim(),first=whole.split(/\s+\|\s+/)[0],plain=text=>String(text||'').toLowerCase().replace(/[^a-z0-9æøå]/g,'');
  let host='';try{host=plain(new URL(link.url).hostname.replace(/^www\./,'').split('.').slice(0,-1).join(''))}catch{}
  title=first.length>=12?first:whole;
  const tail=title.match(/^(.{12,}?)\s+[–—-]\s+([^–—-]{2,40})$/),named=tail&&plain(tail[2]);
  if(named&&host&&named.length>1&&(host.includes(named)||named.includes(host)))title=tail[1];
 }
 if(!title||/^https?:\/\//i.test(title)){
  // "…/drtv/se/conquistadorernes-storhed-og-fald_-aztekerne_408902" → "Conquistadorernes storhed og fald – Aztekerne".
  let slug='';try{slug=decodeURIComponent(new URL(link.url).pathname.split('/').filter(Boolean).pop()||'')}catch{}
  // …and without the site's own number at the end ("…-mounts-123028", "…-low-5f2ee53e").
  slug=slug.replace(/\.[a-z]{2,4}$/i,'').replace(/[-_](?:\d{5,}|(?=[a-f]*\d)[0-9a-f]{8,})$/i,'').replace(/_-/g,' – ').replace(/[-_]+/g,' ').trim();
  title=slug?slug[0].toLocaleUpperCase('da')+slug.slice(1):info.name;
 }
 return title.replace(new RegExp('\\s*[|–-]\\s*'+info.name.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'\\s*$','i'),'').trim()||info.name;
}
const websiteIcons=new Map();
function paintWebsiteIcons(root){
 root.querySelectorAll('[data-site-icon]').forEach(slot=>{
  const url=slot.dataset.siteIcon;if(slot.dataset.loaded)return;slot.dataset.loaded='1';
  let host='';try{host=new URL(url).hostname}catch{return}
  if(!websiteIcons.has(host)){
   // Offline the icon fails: it is asked for again in five minutes instead of staying blank for the session.
   websiteIcons.set(host,api('site-icon',{url},15000).then(result=>result.icon||'').catch(()=>{setTimeout(()=>websiteIcons.delete(host),300000);return ''}));
   if(websiteIcons.size>300)websiteIcons.delete(websiteIcons.keys().next().value);
  }
  websiteIcons.get(host).then(icon=>{if(icon&&slot.isConnected){slot.innerHTML=`<img src="${esc(icon)}" alt="" decoding="async">`;slot.classList.add('has-logo')}});
 });
}
// YouTube refuses to play inside a page on an IP address (127.0.0.1); the app's localhost page holds the player.
function youtubeFrameUrl(id){const port=typeof location!=='undefined'&&location.port||'8766';return `http://localhost:${port}/youtube-frame?v=${encodeURIComponent(id)}`}
// Keep these words and hosts identical to lectio_core/lessons/test_links.py.
function isTestMaterial(link){
 if(link.test)return true;
 const words=/(?<![\p{L}\p{N}])(?:tests?|testen|testene|quiz(?:zer|zes)?|selvtest|multiple[\s-]+choice|(?:check|tjek)\s+(?:dig\s+selv|din\s+viden))(?![\p{L}\p{N}])/iu;
 const hosts=['kahoot.it','kahoot.com','quizlet.com','socrative.com','socrative.net','wordwall.net','learningapps.org','quizizz.com'];
 const forms=['forms.office.com','forms.microsoft.com'];
 let host='';try{host=new URL(link.url).hostname.toLowerCase()}catch{}
 // Statistics calls a method a test ("t-test", "χ²-test", "Test af hypoteser"); keep identical to STATISTICS in test_links.py.
 const statistics=/(?:[-‐–]\s*tests?\b|\b(?:hypotese\w*|nulhypotese\w*|signifikans\w*|chi|χ|binomial\w*|p-værdi\w*|stikprøve\w*|goodness|uafhængighedstest\w*)|\bstatistiske?\s+tests?\b|\btests?\s+(?:for|af)\s+(?:en\s+|et\s+)?(?:uafhængighed|homogenitet|normalfordel|middelværdi|andel|varians)\w*)/iu;
 const label=String(link.title||'')+'\n'+String(link.context||'');
 // Words around the link count only when they ask the student to take a test; keep identical to CONTEXT_WORDS in test_links.py.
 const asked=/(?:\b(?:prøv|tag|lav|løs|tjek|check)\w*\s+(?:denne|den|en|jeres|din|vores)?\s*(?:lille\s+|korte\s+)?(?:test|testen|quiz|quizzen)\b|\bquiz\w*|\bselvtest\w*|\btest\s+(?:din|dig|jeres)\b)/iu;
 const named=(words.test(String(link.title||''))||asked.test(String(link.context||'')))&&!statistics.test(label);
 if(hosts.some(domain=>host===domain||host.endsWith('.'+domain)))return true;
 if(forms.includes(host))return named||words.test(String(link.url||''));
 return named;
}
// Anything about an exam or an exam guide is never read or answered, only linked. Keep identical to lectio_core/exams/exam_material.py.
function isExamMaterial(link){
 if(link.exam)return true;
 const words=/eksam|terminsprøve|årsprøve|(?<!\p{L})exam(?:s|ination\p{L}*)?(?!\p{L})|(?<!\p{L})(?:mdt|mdl|mundtlig|skriftlig|skr)\.?\s+eks(?!\p{L})/iu;
 let path='';try{path=decodeURIComponent(new URL(link.url).pathname)}catch{}
 return words.test(String(link.title||''))||words.test(path);
}
// An exam file (a student guide, an exam PowerPoint, a PDF) is shown and opened like every other file of its kind,
// but nothing in it is read, summarised or answered.
function isExamFile(link){return isExamMaterial(link)&&!isTestMaterial(link)&&['Word','PDF','PowerPoint','Excel'].includes(moduleMaterialFormat(link))&&safeUrl(link.url)!=='#'}
function moduleTestCard(m,link){
 // A test looks like the lesson's other book links: the book's cover, its heading and an arrow. The whole bar opens
 // the test directly with the app's login (no preview, nothing read or answered).
 const title=link.title||'Test';
 let host='';try{host=new URL(link.url).hostname}catch{}
 // The test itself is never read, so its cover comes from another link to the same book in the lesson.
 const sameBook=link.book_cover?null:(m.links||[]).find(other=>{if(other===link||!other.book_cover)return false;try{return new URL(other.url).hostname===host}catch{return false}});
 // The book icon is for books. A test or quiz on any other site (Quizlet, Kahoot, a page the app has no rule for)
 // shows that site's own logo and name, like every other website link, and still opens directly.
 const book=!!(link.book_cover||link.book_id||sameBook||materialBook(link)||(typeof isLocalBookLink==='function'&&isLocalBookLink(link)));
 if(!book&&/^https:\/\//i.test(String(link.url||''))){
  const info=websiteInfo(link),letter=esc((info.name[0]||'W').toLocaleUpperCase('da'));
  return `<article class="module-resource module-link-resource module-test-resource web-card"><button type="button" class="web-card-head module-test-open" data-material-url="${esc(link.url)}" data-module-url="${esc(m.url)}" aria-label="${esc(title)}" title="Åbn linket"><span class="web-card-logo" data-site-icon="${esc(link.url)}" aria-hidden="true">${letter}</span><span class="web-card-text"><strong>${esc(title)}</strong><small>${esc(info.name)}${info.host&&info.host!==info.name.toLowerCase()?' · '+esc(info.host):''}</small></span><span class="web-card-go" aria-hidden="true">${ico('arrow')}</span></button></article>`;
 }
 const logo=moduleBookLogo(sameBook?{...link,book_cover:sameBook.book_cover,book_title:link.book_title||sameBook.book_title}:link);
 return `<article class="module-resource module-book-resource module-test-resource"><div class="module-book-summary"><span class="module-book-icon">${logo}</span><div class="module-book-summary-content"><h4 class="module-book-title"><button type="button" class="module-book-reading-toggle module-test-open" data-material-url="${esc(link.url)}" data-module-url="${esc(m.url)}" aria-label="${esc(title)}"><span>${esc(title)}</span>${ico('arrow')}</button></h4></div></div></article>`;
}
function moduleWebsiteCard(m,link,error){
 if(!isTestMaterial(link)&&isExamFile(link))return moduleMaterialCard(m,link);
 if(isTestMaterial(link)||isExamMaterial(link))return moduleTestCard(m,link);
 const info=websiteInfo(link),title=websiteTitle(link,info);
 // An outside site whose text the app could not read still opens in the viewer as it looks; the read error
 // (often worded as if Lectio failed) says nothing useful there and is left out.
 try{if(!/(^|\.)lectio\.dk$/i.test(new URL(link.url).hostname))error=''}catch{}
 const letter=esc((info.name[0]||'W').toLocaleUpperCase('da'));
 // The whole bar is the link itself and opens it like any link.
 let target=`data-material-url="${esc(link.url)}" data-module-url="${esc(m.url)}"${info.video?'':` data-website-view="true" data-website-title="${esc(title)}"`}`;
 // A YouTube video is folded until the student opens it with the arrow: the bar shows and hides the player
 // (bindModuleSections), and the video is first fetched when it is opened.
 if(info.youtube)target=`data-video-fold="${esc(link.url)}" data-module-url="${esc(m.url)}" aria-expanded="false"`;
 const hint=info.youtube?'Vis eller skjul videoen':'Åbn '+(info.video?info.name:'linket');
 const player=info.youtube?`<div class="web-card-player" hidden><iframe data-src="${youtubeFrameUrl(info.youtube)}" title="${esc(title)}" loading="lazy" referrerpolicy="strict-origin-when-cross-origin" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen></iframe></div><div class="web-card-open"><button type="button" data-material-url="${esc(link.url)}" data-module-url="${esc(m.url)}">Åbn på YouTube</button></div>`:'';
 // (Under the opened player the link itself can still be opened: a video whose owner has turned embedding off only
 // shows "Video unavailable" in the player.)
 // A video page's text is the site's menus, not the programme; it is left out.
 const excerpt=info.video?'':moduleMaterialExcerpt(link,m.url);
 return `<article class="module-resource module-link-resource web-card ${info.video?'is-video':''}"><button type="button" class="web-card-head" ${target} aria-label="${esc(hint+': '+title)}" title="${esc(hint)}"><span class="web-card-logo" data-site-icon="${esc(link.url)}" aria-hidden="true">${letter}</span><span class="web-card-text"><strong>${esc(title)}</strong><small>${esc(info.name)}${info.host&&info.host!==info.name.toLowerCase()?' · '+esc(info.host):''}${websiteOrigin(link)}</small></span><span class="web-card-go" aria-hidden="true">${ico('arrow')}</span></button>${error?`<p class="notice">${esc(error)}</p>`:''}${player}${excerpt}</article>`;
}
function moduleWebsiteIcon(material){
 try{if(/(?:^|\.)(?:youtube\.com|youtu\.be|youtube-nocookie\.com)$/i.test(new URL(material.url).hostname))return ico('youtube')}catch{}
 return '';
}
function moduleVisibleMaterialMessage(message){
 const text=String(message||'').trim();
 if(typeof snapshot!=='undefined'&&snapshot.book_source?.local_books===false&&/lokale bøger|lokale bogbibliotek|dit bogbibliotek/i.test(text))return '';
 // This extraction diagnostic stays in the source record, outside the reader's card.
 return /^Kun et meget kort tekstuddrag blev hentet\.\s*Kontrollér kilden; opgaven er ikke godkendt som fuldt læst\.?$/i.test(text.normalize('NFC'))?'':text;
}
function moduleMaterialExcerpt(material,moduleUrl=''){
 // The folded "Indhold" reader is retired: documents open in their own page view instead.
 return '';
}
async function mountMaterialContent(details){
 if(details._contentRequest)return details._contentRequest;
 const reader=details.querySelector('.module-excerpt-reader');if(!reader)return;
 details._contentRequest=(async()=>{
  try{
   const result=await api('lectio-material-content',{module_url:details.dataset.moduleUrl,url:details.dataset.contentUrl},details.hasAttribute?.('data-spreadsheet-content')?120000:15000);
   if(details.isConnected&&result.sheets){mountSpreadsheetContent(reader,result.sheets);reader.dataset.structured='1'}
  }catch(error){
   details._contentRequest=null;
   if(details.isConnected&&details.hasAttribute?.('data-spreadsheet-content')){
    reader.innerHTML=`<p role="status">${esc(error.message)} <button type="button" class="btn" data-sheet-retry>Prøv igen</button></p>`;
    reader.querySelector('[data-sheet-retry]').onclick=()=>{reader.innerHTML='<p role="status">Indlæser regnearket …</p>';mountMaterialContent(details)};
   }
  } // Word retains its readable fallback; a workbook never masquerades as text.
 })();
 return details._contentRequest;
}
// The sheet as Excel shows it: the file's own fonts, colours, borders and text boxes on white paper, under column
// letters and beside row numbers, with the sheet tabs below. Read-only.
const XL_LINES={hair:'1px solid',thin:'1px solid',dotted:'1px dotted',dashed:'1px dashed',dashDot:'1px dashed',dashDotDot:'1px dotted',medium:'2px solid',mediumDashed:'2px dashed',mediumDashDot:'2px dashed',mediumDashDotDot:'2px dashed',slantDashDot:'2px dashed',thick:'3px solid',double:'3px double'};
// Every value from the workbook that goes into a style is checked here first: a colour is six hex digits, a font name letters only.
function xlColour(value){return /^#[0-9a-f]{6}$/i.test(String(value||''))?String(value):''}
function xlFamily(name){
 const clean=String(name||'').replace(/[^0-9A-Za-zÀ-ÿ \-]/g,'').trim();if(!clean)return '';
 // Calibri and Aptos come with Office, not with the Mac: the nearest face on the Mac stands in when they are missing.
 return `'${clean}',`+(/times|cambria|georgia|garamond|palatino|antiqua|century|constantia|serif/i.test(clean)?`'Times New Roman',Times,serif`:/calibri|aptos|segoe|tahoma|verdana/i.test(clean)?`'Helvetica Neue',Helvetica,Arial,sans-serif`:'Arial,Helvetica,sans-serif');
}
// A length that follows the sheet's zoom (--xl-z on the sheet). Lines keep their width, as Excel's gridlines do.
function xlZoomed(length){return `calc(${length}*var(--xl-z,1))`}
function xlLine(spec){const [style,colour]=String(spec||'').split(' '),line=XL_LINES[style];return line?line+' '+(xlColour(colour)||'#000'):''}
function xlRunStyle(run){
 const size=Number(run.s);
 return [run.f&&xlFamily(run.f)?'font-family:'+xlFamily(run.f):'',size>=1&&size<=409?'font-size:'+xlZoomed(size+'pt'):'',xlColour(run.color)?'color:'+run.color:'',run.b?'font-weight:700':'',run.i?'font-style:italic':'',run.u||run.strike?'text-decoration:'+[run.u?'underline':'',run.strike?'line-through':''].filter(Boolean).join(' '):''].filter(Boolean).join(';');
}
function xlLetter(index){let letters='';index++;while(index>0){const rest=(index-1)%26;letters=String.fromCharCode(65+rest)+letters;index=(index-1-rest)/26}return letters}
// A formula from a text box as MathML. The tree comes from the reader (sheet_grid._math); every text is escaped here
// and only the tags below are written. Operators and numbers get their own tags, so the spacing is the formula's own.
function xlMathHtml(parts,depth=0){
 if(!Array.isArray(parts)||depth>14)return '';
 const row=inner=>'<mrow>'+xlMathHtml(inner,depth+1)+'</mrow>',mark=value=>Array.isArray(value)?row(value):'<mo>'+esc(String(value||'').slice(0,4))+'</mo>';
 const text=(value,upright)=>String(value||'').split(/([=+\-−×·÷<>≤≥±≠≈→∙*/])/).map(piece=>{
  if(!piece.trim())return '';
  if(/^[=+\-−×·÷<>≤≥±≠≈→∙*/]$/.test(piece))return '<mo>'+esc(piece==='-'?'−':piece)+'</mo>';
  const word=piece.trim();
  if(/^[\d.,\s]*\d[\d.,\s]*$/.test(word))return '<mn>'+esc(word)+'</mn>';
  // Words keep their spaces (a plain space would be dropped inside a formula).
  if(upright||/\s|\d/.test(word))return '<mtext>'+esc(word.replace(/ /g,'\u00a0'))+'</mtext>';
  return word.length===1?'<mi>'+esc(word)+'</mi>':'<mi mathvariant="italic">'+esc(word)+'</mi>';
 }).join('');
 return parts.slice(0,400).map(part=>{
  if(!Array.isArray(part))return '';
  const [kind,a,b,c,d]=part;
  if(kind==='r')return text(a,b===true);
  if(kind==='f')return '<mfrac>'+row(a)+row(b)+'</mfrac>';
  if(kind==='sup')return '<msup>'+row(a)+row(b)+'</msup>';
  if(kind==='sub')return '<msub>'+row(a)+row(b)+'</msub>';
  if(kind==='subsup')return '<msubsup>'+row(a)+row(b)+row(c)+'</msubsup>';
  if(kind==='rad')return Array.isArray(a)&&a.length?'<mroot>'+row(b)+row(a)+'</mroot>':'<msqrt>'+xlMathHtml(b,depth+1)+'</msqrt>';
  if(kind==='d')return '<mrow><mo>'+esc(String(a||'').slice(0,4))+'</mo>'+(Array.isArray(c)?c:[]).map(row).join('<mo>,</mo>')+'<mo>'+esc(String(b||'').slice(0,4))+'</mo></mrow>';
  if(kind==='nary')return '<mrow><munderover><mo>'+esc(String(a||'∫').slice(0,4))+'</mo>'+row(b)+row(c)+'</munderover>'+row(d)+'</mrow>';
  if(kind==='over')return '<mover>'+row(a)+mark(b)+'</mover>';
  if(kind==='under')return '<munder>'+row(a)+mark(b)+'</munder>';
  if(kind==='rows')return '<mtable>'+(Array.isArray(a)?a:[]).map(cells=>'<mtr>'+(Array.isArray(cells)?cells:[]).map(cell=>'<mtd>'+xlMathHtml(cell,depth+1)+'</mtd>').join('')+'</mtr>').join('')+'</mtable>';
  return '';
 }).join('');
}
// What floats over the cells: a text box with its own paragraphs, a picture, or a note where a chart is.
function spreadsheetBoxHtml(box,index){
 if(box.kind==='img')return /^data:image\/(?:png|jpeg|gif);base64,[A-Za-z0-9+/=]+$/.test(box.src||'')?`<img class="xl-box xl-box-img" data-xl-box="${index}" src="${box.src}" alt="" draggable="false">`:'';
 if(box.kind==='chart')return `<div class="xl-box xl-box-chart" data-xl-box="${index}"><span>Diagram · brug Åbn i Excel for at se det</span></div>`;
 const pad=(Array.isArray(box.pad)&&box.pad.length===4?box.pad:[10,5,10,5]).map(value=>Math.max(0,Math.min(200,Number(value)||0)));
 const style=[`padding:${[pad[1],pad[2],pad[3],pad[0]].map(value=>xlZoomed(value+'px')).join(' ')}`,xlColour(box.fill)?'background:'+box.fill:'',xlColour(box.line)?`border:${Math.max(1,Math.min(8,Number(box.lw)||1))}px solid ${box.line}`:'',box.va==='center'?'justify-content:center':box.va==='bottom'?'justify-content:flex-end':''].filter(Boolean).join(';');
 const paragraphs=(box.paras||[]).map(paragraph=>{
  const points=key=>Math.max(0,Math.min(200,Number(paragraph[key])||0)),height=Number(paragraph.lh),empty=Number(paragraph.s);
  const look=[['center','right','justify'].includes(paragraph.a)?'text-align:'+paragraph.a:'',`margin:${xlZoomed(points('before')+'pt')} 0 ${xlZoomed(points('after')+'pt')}`,height>=.5&&height<=4?'line-height:'+Math.round(height*117)/100:'',empty>=1&&empty<=409?'font-size:'+xlZoomed(empty+'pt'):''].filter(Boolean).join(';');
  const list=paragraph.runs||[],alone=list.length>0&&list.every(run=>Array.isArray(run.m));
  const runs=list.map(run=>run.t==='\n'?'<br>':Array.isArray(run.m)?`<math class="xl-math" displaystyle="true" style="${xlRunStyle({s:run.s,color:run.color})}">${xlMathHtml(run.m)}</math>`:`<span style="${xlRunStyle(run)}">${esc(run.t)}</span>`).join('');
  // A formula alone on its line stands in the middle, as in Excel.
  return `<p style="${look}${alone&&!paragraph.a?';text-align:center':''}">${runs||'<br>'}</p>`;
 }).join('');
 return `<div class="xl-box xl-box-text" data-xl-box="${index}" style="${style}">${paragraphs}</div>`;
}
function spreadsheetGridHtml(sheet){
 const measure=spreadsheetGridHtml.canvas||(spreadsheetGridHtml.canvas=document.createElement('canvas').getContext('2d'));
 const base={f:sheet.font?.f||'Calibri',s:Number(sheet.font?.s)||11},rowPx=Math.max(8,Number(sheet.rowHeight)||20),columnPx=Math.max(8,Number(sheet.colWidth)||64);
 // Excel never ends: the cells go on past the content, to the right and downwards.
 const columns=(sheet.columns||[]).slice();let total=columns.reduce((sum,column)=>sum+(Number(column.width)||0),0);
 while(!sheet.truncated&&columns.length<52&&total<1500){columns.push({letter:xlLetter(columns.length),width:columnPx});total+=columnPx}
 const covered=new Map(),spans=new Map();
 for(const m of sheet.merges||[]){spans.set(m.r+':'+m.c,m);for(let r=m.r;r<m.r+m.rows;r++)for(let c=m.c;c<m.c+m.cols;c++)if(r!==m.r||c!==m.c)covered.set(r+':'+c,m)}
 const byRow=new Map((sheet.rows||[]).map(row=>[row.n,{row,cells:new Map((row.cells||[]).map(cell=>[cell.c,cell]))}]));
 const content=Math.max(0,...(sheet.rows||[]).map(row=>row.n)),last=sheet.truncated?content:Math.max(content+12,45);
 // The cell at a place, as its looks go: a merged area is its first cell, an empty place has its column's shading and frame.
 const at=(n,c)=>{if(n<1||c<0||c>=columns.length)return null;const merge=covered.get(n+':'+c);return merge?byRow.get(merge.r)?.cells.get(merge.c)||null:byRow.get(n)?.cells.get(c)||columns[c].d||null};
 // One line per edge, whichever of the two cells beside it asks: a real border first, else a shaded cell's own
 // colour over the gridline, as in Excel, and white where a long text runs across.
 const edge=(own,side,other,opposite,crossed)=>{
  const line=xlLine(own?.bd?.[side])||xlLine(other?.bd?.[opposite]);if(line)return line;
  const paint=xlColour(own?.fill)||xlColour(other?.fill)||(crossed?'#fff':'');
  return paint?'1px solid '+paint:'';
 };
 const face=cell=>`${cell.i?'italic ':''}${cell.b?'700 ':''}${(Number(cell.s)||base.s)*4/3}px ${xlFamily(cell.f||base.f)}`;
 let body='';
 for(let n=1;n<=last;n++){
  const entry=byRow.get(n);if(entry?.row.hidden)continue;
  const fixed=Number(entry?.row.h)>0?Number(entry.row.h):0,cells=entry?.cells||new Map(),spill=new Map(),crossed=new Set();
  // Text longer than its column runs on across the empty cells after it, as in Excel.
  for(const [c,cell] of cells){
   if(c>=columns.length||!cell.t||cell.wrap||cell.a==='right'||cell.a==='center'||spans.has(n+':'+c)||covered.has(n+':'+c))continue;
   measure.font=face(cell);
   const need=measure.measureText(cell.t).width+8+(Number(cell.in)||0)*9;let width=columns[c].width,reach=c;
   while(width<need&&reach+1<columns.length&&!cells.get(reach+1)?.t&&!covered.has(n+':'+(reach+1))&&!spans.has(n+':'+(reach+1))){reach++;width+=columns[reach].width}
   if(reach>c){spill.set(c,width);for(let k=c+1;k<=reach;k++)crossed.add(k)}
  }
  let html=`<th class="xl-rowhead" scope="row">${n}</th>`;
  for(let c=0;c<columns.length;c++){
   if(covered.has(n+':'+c))continue;
   const merge=spans.get(n+':'+c),across=Math.min(merge?.cols||1,columns.length-c),down=merge?.rows||1,cell=at(n,c),shown=cells.get(c);
   const style=[],indent=Math.max(0,Math.min(60,Number(shown?.in)||0)),size=Number(shown?.s);
   if(shown?.f&&xlFamily(shown.f))style.push('font-family:'+xlFamily(shown.f));
   if(size>=1&&size<=409)style.push('font-size:'+xlZoomed(size+'pt'));
   if(xlColour(shown?.color))style.push('color:'+shown.color);
   if(xlColour(cell?.fill))style.push('background:'+cell.fill);
   if(['left','right','center'].includes(shown?.a))style.push('text-align:'+shown.a);
   if(shown?.va==='top'||shown?.va==='center')style.push('vertical-align:'+(shown.va==='top'?'top':'middle'));
   if(indent)style.push(`padding-${shown.a==='right'?'right':'left'}:${xlZoomed(3+indent*9+'px')}`);
   // Each cell draws the line under it and the line to its right (the first row and column also their outer line), so
   // every line has one owner and the letters and numbers, which stay put while the sheet scrolls, keep their own.
   for(const [name,line] of [['top',n===1?edge(cell,'t',null,'b'):''],['left',c===0?edge(cell,'l',null,'r'):''],['bottom',edge(cell,'b',at(n+down,c),'t')],['right',edge(cell,'r',at(n,c+across),'l',crossed.has(c+across))]])if(line)style.push(`border-${name}:${line}`);
   const classes=[shown?.b?'xl-b':'',shown?.i?'xl-i':'',shown?.u?'xl-u':'',shown?.strike?'xl-s':'',shown?.wrap?'xl-wrap':'',spill.has(c)?'xl-spill':''].filter(Boolean).join(' ');
   const text=shown?.runs?shown.runs.map(run=>`<span style="${xlRunStyle(run)}">${esc(run.t)}</span>`).join(''):esc(shown?.t||'');
   // A row with a height of its own keeps it: its text is cut at the row, not the row stretched by the text.
   const room=[spill.has(c)?`width:${xlZoomed(Math.max(1,spill.get(c)-7-indent*9)+'px')}`:'',fixed&&down===1?`max-height:${xlZoomed(Math.max(1,fixed-1)+'px')}`:''].filter(Boolean).join(';');
   html+=`<td${across>1?` colspan="${across}"`:''}${down>1?` rowspan="${down}"`:''}${classes?` class="${classes}"`:''}${style.length?` style="${style.join(';')}"`:''}>${text?`<div class="xl-t"${room?` style="${room}"`:''}>${text}</div>`:''}</td>`;
   c+=across-1;
  }
  body+=`<tr data-r="${n}" style="height:${xlZoomed((fixed||rowPx)+'px')}">${html}</tr>`;
 }
 const cols=columns.map(col=>`<col data-w="${Number(col.width)||0}" style="width:${xlZoomed((Number(col.width)||0)+'px')}">`).join('');
 const head=columns.map(col=>`<th scope="col">${esc(col.letter)}</th>`).join('');
 const boxes=(sheet.boxes||[]).map(spreadsheetBoxHtml).join('');
 return `<div class="xl-sheet" data-row-height="${rowPx}"><table class="xl-grid${sheet.grid===false?' xl-nogrid':''}" style="font-family:${xlFamily(base.f)};font-size:${xlZoomed((base.s>=1&&base.s<=409?base.s:11)+'pt')}"><colgroup><col class="xl-rowhead-col">${cols}</colgroup><thead><tr><th class="xl-corner"></th>${head}</tr></thead><tbody>${body}</tbody></table>${boxes}</div>${sheet.truncated?'<p class="xl-note">Arket er større end visningen. Åbn i Excel for at se det hele.</p>':''}`;
}
// Text boxes and pictures are put where the file anchors them, once the rows have their heights; the rows go on
// under a box that reaches below the last one.
function layoutSpreadsheetBoxes(holder,sheet){
 const table=holder?.querySelector?.('table.xl-grid'),boxes=sheet.boxes||[],body=table?.tBodies?.[0];if(!body||!boxes.length)return;
 const widths=[...table.querySelectorAll('colgroup col')].map(col=>Number(col.dataset.w)||0),count=widths.length-1,rowPx=Number(holder.dataset.rowHeight)||20;
 widths[0]=42;
 const left=(c,x)=>{let sum=0;for(let i=0;i<=Math.min(c,count);i++)sum+=widths[i];return sum+x};
 let lastRow=Number(body.lastElementChild?.dataset.r)||0;
 const grow=to=>{let html='';to=Math.min(to,3000);while(lastRow<to){lastRow++;html+=`<tr data-r="${lastRow}" style="height:${xlZoomed(rowPx+'px')}"><th class="xl-rowhead" scope="row">${lastRow}</th>${'<td></td>'.repeat(count)}</tr>`}if(html)body.insertAdjacentHTML('beforeend',html)};
 const top=(r,y)=>{grow(r+1);const row=body.querySelector(`tr[data-r="${r+1}"]`)||[...body.rows].find(candidate=>Number(candidate.dataset.r)>r);return (row?row.offsetTop:table.offsetHeight)+y};
 for(const element of holder.querySelectorAll('[data-xl-box]')){
  const box=boxes[Number(element.dataset.xlBox)];if(!box)continue;
  const x=left(Number(box.c)||0,Number(box.x)||0),y=top(Number(box.r)||0,Number(box.y)||0);
  const width=box.c2!==undefined?left(Number(box.c2)||0,Number(box.x2)||0)-x:Number(box.w)||0,height=box.r2!==undefined?top(Number(box.r2)||0,Number(box.y2)||0)-y:Number(box.h)||0;
  // Measured at 100 %; written so the box follows the zoom with the cells it sits over.
  element.style.left=xlZoomed(x+'px');element.style.top=xlZoomed(y+'px');element.style.width=xlZoomed(Math.max(8,width)+'px');
  element.style.height=box.auto&&box.kind==='text'?'auto':xlZoomed(Math.max(8,height)+'px');
  const below=y+element.offsetHeight-table.offsetHeight;
  if(below>0)grow(lastRow+Math.ceil(below/rowPx)+2);
 }
}
// A pinch on the touchpad, handed over by the Mac window: how much was pinched since the last step (0.02 is 2 % larger)
// and where the pointer is. It zooms the sheet under the pointer, or the one sheet that is shown when the pointer is
// beside it, and nothing else.
if(typeof window!=='undefined')window.lectioPinch=(step,x,y)=>{
 step=Number(step);if(!Number.isFinite(step)||Math.abs(step)>2)return;
 let viewport=document.elementFromPoint(Number(x)||0,Number(y)||0)?.closest?.('.xl-viewport');
 if(!viewport){const shown=[...document.querySelectorAll('.xl-viewport')].filter(candidate=>candidate.getClientRects().length);if(shown.length===1)viewport=shown[0]}
 if(viewport?._pinch)viewport._pinch(step,Number(x),Number(y));
};
// The fingers were lifted: the stretched sheet is drawn sharp at once.
if(typeof window!=='undefined')window.lectioPinchEnd=()=>{for(const viewport of document.querySelectorAll('.xl-viewport'))if(viewport._pinchEnd)viewport._pinchEnd()};
function mountSpreadsheetContent(reader,sheets){
 if(!Array.isArray(sheets)||!sheets.length)throw Error('Regnearket indeholder ingen synlige ark.');
 if(sheets[0].rows){
  reader.classList.add('module-spreadsheet-reader','xl-reader');
  reader.innerHTML=`<div class="xl-bar"><span class="xl-badge"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></svg>Visning · kun til at læse</span><label>Zoom <select data-sheet-zoom aria-label="Zoom i regneark">${[50,75,90,100,125,150,200,300].map(zoom=>`<option value="${zoom}" ${zoom===100?'selected':''}>${zoom} %</option>`).join('')}<option value="" data-sheet-zoom-free hidden></option></select></label></div><div class="xl-viewport" tabindex="0" role="region" aria-label="Regneark"></div>${sheets.length>1?`<div class="xl-tabs" role="tablist">${sheets.map((sheet,index)=>`<button type="button" role="tab" data-sheet-tab="${index}" aria-selected="${index===0}">${esc(sheet.name)}</button>`).join('')}</div>`:`<div class="xl-tabs"><span class="xl-tab-single">${esc(sheets[0].name)}</span></div>`}`;
  const viewport=reader.querySelector('.xl-viewport'),zoom=reader.querySelector('[data-sheet-zoom]');
  let level=100,target=100,held=null,settle=0,frame=0,pinned=[],floor=40;
  const label=percent=>{
   const free=zoom.querySelector('[data-sheet-zoom-free]'),preset=[...zoom.options].some(option=>option!==free&&Number(option.value)===percent);
   if(free){free.hidden=preset;free.value=preset?'':String(percent);free.textContent=preset?'':percent+' %'}
   zoom.value=String(percent);
  };
  // The place on the screen that keeps its cell: the pointer, or the middle of what is shown when the pointer is
  // outside the sheet (the menu, a pinch beside the sheet).
  const hold=(x,y)=>{
   const box=viewport.getBoundingClientRect(),inside=Number.isFinite(x)&&Number.isFinite(y)&&x>=box.left&&x<=box.right&&y>=box.top&&y<=box.bottom,left=inside?x-box.left:box.width/2,top=inside?y-box.top:box.height/2;
   return {left,top,x:viewport.scrollLeft+left,y:viewport.scrollTop+top};
  };
  // The zoom in percent. Every length in the sheet is multiplied by it (--xl-z); CSS zoom is not used, because WebKit
  // puts the sticky letters and numbers a few pixels off inside a zoomed box. Laying the whole sheet out again takes
  // too long to do for every step of a pinch, so while the fingers move the sheet is only stretched as a picture
  // (glide), and it is laid out once when they rest (rest).
  const rest=()=>{
   clearTimeout(settle);settle=0;if(frame){cancelAnimationFrame(frame);frame=0}
   const grid=viewport.querySelector('.xl-sheet'),place=held,next=Math.round(target);held=null;target=next;
   if(!grid)return;
   grid.style.transform='';grid.style.transformOrigin='';grid.style.willChange='';for(const head of pinned)head.style.transform='';pinned=[];
   if(next===level){label(level);return}
   const ratio=next/level;level=next;grid.style.setProperty('--xl-z',level/100);
   if(place){viewport.scrollLeft=Math.max(0,place.x*ratio-place.left);viewport.scrollTop=Math.max(0,place.y*ratio-place.top)}
   label(level);
  };
  // The furthest out: where the whole sheet can just be seen. Further out there would only be emptiness around it,
  // and a sheet that is all there at 100 % is not made smaller. Measured from the sheet as laid out, at the level it has.
  const least=()=>{
   const grid=viewport.querySelector('.xl-sheet'),wide=grid?grid.offsetWidth*100/level:0,high=grid?grid.offsetHeight*100/level:0;
   if(!(wide>0&&high>0&&viewport.clientWidth>0&&viewport.clientHeight>0))return 40;
   return Math.max(10,Math.min(100,Math.floor(Math.min(viewport.clientWidth/wide,viewport.clientHeight/high)*100)));
  };
  const setZoom=(percent,x,y)=>{target=Math.max(least(),Math.min(400,Number(percent)||100));held=hold(x,y);rest()};
  const glide=(percent,x,y)=>{
   const grid=viewport.querySelector('.xl-sheet');if(!grid)return;
   if(!held)floor=least();
   target=Math.max(floor,Math.min(400,Number(percent)||100));
   // The cell under the pointer when the pinch began stays there until the fingers rest.
   // The letters and numbers are pushed back to the edge they stick to, each by its own style: a value handed down
   // from the sheet would make every cell work out its style again for every step.
   if(!held){held=hold(x,y);grid.style.willChange='transform';grid.style.transformOrigin=held.x+'px '+held.y+'px';
    pinned=[...grid.querySelectorAll('thead th, th.xl-rowhead')];for(const head of pinned)head.sideways=head.classList.contains('xl-corner')?2:head.classList.contains('xl-rowhead')?1:0}
   if(!frame)frame=requestAnimationFrame(()=>{frame=0;if(!held)return;const live=viewport.querySelector('.xl-sheet');if(live){const scale=target/level,back=1-1/scale;live.style.transform='scale('+scale+')';const x=held.left*back,y=held.top*back;for(const head of pinned)head.style.transform=head.sideways===2?'translate('+x+'px,'+y+'px)':head.sideways?'translateX('+x+'px)':'translateY('+y+'px)'}label(Math.round(target))});
   clearTimeout(settle);settle=setTimeout(rest,160);
  };
  const show=index=>{if(held)rest();viewport.innerHTML=spreadsheetGridHtml(sheets[index]);viewport.scrollTop=0;viewport.scrollLeft=0;
   // The boxes are placed at 100 %, and the zoom then scales cells and boxes together.
   layoutSpreadsheetBoxes(viewport.firstElementChild,sheets[index]);viewport.firstElementChild.style.setProperty('--xl-z',level/100);
   reader.querySelectorAll('[data-sheet-tab]').forEach(tab=>tab.setAttribute('aria-selected',String(Number(tab.dataset.sheetTab)===index)))};
  reader.querySelectorAll('[data-sheet-tab]').forEach(tab=>tab.onclick=()=>show(Number(tab.dataset.sheetTab)));
  zoom.onchange=()=>setZoom(Number(zoom.value)||100);
  // Two fingers on the touchpad zoom the sheet in and out (WebKit's own pinch events; ⌘ or ctrl with a scroll does
  // the same), and the cell under the pointer stays where it is.
  let pinchFrom=100;
  // In the app the Mac window hands over each pinch itself (lectioPinch below): WebKit sends a page inside the app
  // no pinch events. A browser sends them, so there they are used.
  if(typeof window==='undefined'||!window.lectioNativePinch){
   viewport.addEventListener('gesturestart',event=>{event.preventDefault();pinchFrom=target});
   viewport.addEventListener('gesturechange',event=>{event.preventDefault();glide(pinchFrom*(Number(event.scale)||1),event.clientX,event.clientY)});
   viewport.addEventListener('gestureend',event=>{event.preventDefault();rest()});
  }
  // One pinch arrives as many small steps: they are added up unrounded, or steps under half a percent would be lost.
  viewport._pinch=(step,x,y)=>glide(target*(1+step),x,y);viewport._pinchEnd=()=>{if(held)rest()};
  viewport.addEventListener('wheel',event=>{if(!event.ctrlKey&&!event.metaKey)return;event.preventDefault();glide(target*Math.exp(-(Number(event.deltaY)||0)*(event.deltaMode===1?.05:.01)),event.clientX,event.clientY)},{passive:false});
  show(0);return;
 }
 reader.classList.add('module-spreadsheet-reader');
 reader.innerHTML=`<div class="module-sheet-toolbar"><label>Ark <select data-sheet-select aria-label="Vælg ark">${sheets.map((sheet,index)=>`<option value="${index}">${esc(sheet.name)}</option>`).join('')}</select></label><label>Zoom <select data-sheet-zoom aria-label="Zoom i regneark">${[50,75,100,125,150,200].map(zoom=>`<option value="${zoom}" ${zoom===100?'selected':''}>${zoom} %</option>`).join('')}<option value="fit">Tilpasset bredde</option></select></label><button type="button" class="btn" data-sheet-fit>Tilpas bredden</button></div><div class="module-sheet-viewport" tabindex="0" role="region" aria-label="Regneark"><img class="module-sheet-image" draggable="false"></div>`;
 const select=reader.querySelector('[data-sheet-select]'),zoom=reader.querySelector('[data-sheet-zoom]'),viewport=reader.querySelector('.module-sheet-viewport'),image=reader.querySelector('img');
 const selected=()=>sheets[Number(select.value)||0];
 function resize(){const sheet=selected();image.style.width=zoom.value==='fit'?'100%':Math.max(480,Number(sheet.display_width)||480)*(Number(zoom.value)||100)/100+'px'}
 function show(){const sheet=selected();if(!/^\/assets\/[a-f0-9]{64}$/.test(sheet.image||''))throw Error('Regnearkets visning mangler.');image.src=sheet.image;image.alt=sheet.name+' – originalt regneark';resize();viewport.scrollTop=0;viewport.scrollLeft=0}
 select.onchange=show;zoom.onchange=resize;
 reader.querySelector('[data-sheet-fit]').onclick=()=>{zoom.value='fit';resize();viewport.scrollLeft=0};
 show();
}
function bindMaterialExcerpts(root){
 if(!root)return;
 root.querySelectorAll('.module-material-excerpt').forEach(details=>{
  if(details.dataset.excerptBound)return;details.dataset.excerptBound='1';let requested=false;
  const summary=details.querySelector('summary');
  summary.addEventListener('click',()=>{requested=true});
  // Fetch the formatted text as soon as the pointer or focus reaches "Indhold", so it is ready on open.
  const prefetch=()=>{if(details.hasAttribute('data-formatted-content'))mountMaterialContent(details)};
  summary.addEventListener('pointerenter',prefetch,{once:true});summary.addEventListener('focus',prefetch,{once:true});
  details.addEventListener('toggle',()=>{
   if(!requested||!details.open||!details.isConnected){requested=false;return}
   requested=false;
   if(details.hasAttribute('data-inline-presentation')){
    const viewer=details.querySelector('.module-inline-presentation');
    if(!viewer._request)mountPresentation(viewer,details.dataset.moduleUrl,details.dataset.presentationUrl);
   }
   if(details.hasAttribute('data-formatted-content'))mountMaterialContent(details);
   // Scroll only when the opened content would start off screen, and then gently.
   const heading=details.closest('.module-detail-dialog')?.querySelector('.dialoghead');
   const offset=(heading?.getBoundingClientRect().height||16)+12,top=details.getBoundingClientRect().top;
   details.style.scrollMarginTop=offset+'px';
   if(top<offset||top>window.innerHeight*.6)details.scrollIntoView({block:'start',behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});
  });
 });
}
// What the document view needs for a lesson's Word document or PDF: its pages, and the button that opens the file
// itself. A file not on this Mac yet has no path; the app then fetches it from the lesson for both.
function materialDocumentSource(data){
 const body={module_url:data.moduleUrl,url:data.materialDocument},path=data.materialPath||'';
 // The saved file can be gone (an old lesson): the button then fetches the file from the lesson instead.
 const onLectio=/^https:\/\/www\.lectio\.dk\//i.test(data.materialDocument||'');
 return {preview:['lectio-material-preview',body],open:path?['open-file',{path,name:data.materialTitle||''}]:['lectio-material-open',body],
  ...(path&&onLectio?{fallback:['lectio-material-open',body]}:{}),format:data.materialFormat==='PDF'||/\.pdf$/i.test(path)?'PDF':'Word'};
}
// How a lesson's file opens when it is pressed: the same view wherever its row is shown.
function moduleMaterialTarget(moduleUrl,material,title){
 const format=moduleMaterialFormat(material),remote=safeUrl(material.url)!=='#',slides=format==='PowerPoint'&&remote,local=material.source_file&&!slides;
 // A Word document or PDF on the lesson opens inside the app, page by page, like the lesson's answers. Also one the
 // teacher has just added to Lectio and the app has not downloaded yet: it is fetched when it is opened, never sent
 // to Word. A document on another site is only shown as pages once the app has its file.
 const named=[material.source_file,material.title,material.url].filter(Boolean).join(' '),onLectio=/^https:\/\/www\.lectio\.dk\//i.test(material.url||'');
 const wordPreview=remote&&!slides&&(local||onLectio)&&(format==='Word'&&/\.docx?(?=$|[?#\s])/i.test(named)||format==='PDF'&&/\.pdf(?=$|[?#\s])/i.test(named));
 // An Excel file the app has downloaded opens inside the app as well, as its sheet with "Åbn i Excel" in the window.
 // One that is not downloaded yet, and an old .xls, open in Excel as before.
 const sheetPreview=remote&&!slides&&local&&format==='Excel'&&/\.xlsx$/i.test(material.source_file||'');
 return sheetPreview?`data-material-sheet="${esc(material.url)}" data-material-path="${esc(material.source_file||'')}" data-module-url="${esc(moduleUrl)}" data-material-title="${esc(title)}"`:wordPreview?`data-material-document="${esc(material.url)}" data-material-path="${esc(material.source_file||'')}" data-material-format="${format}" data-module-url="${esc(moduleUrl)}" data-material-title="${esc(title)}"`:local?`data-book="${esc(material.source_file)}"`:`data-material-url="${esc(material.url)}" data-module-url="${esc(moduleUrl)}" ${slides?'data-material-slides="true"':''}`;
}
function moduleMaterialCard(module,material){
 if(isTestMaterial(material)||isExamMaterial(material)&&!isExamFile(material))return moduleTestCard(module,material);
 const exam=isExamFile(material);
 const format=moduleMaterialFormat(material),slides=format==='PowerPoint'&&safeUrl(material.url)!=='#';
 const title=materialDisplayTitle(material,format);
 const error=moduleVisibleMaterialMessage(material.error);
 const remote=safeUrl(material.url)!=='#',local=material.source_file&&!slides;
 if(!remote&&!local)return '';
 const target=moduleMaterialTarget(module.url,material,title);
 const action=slides?'Vis slides':'Åbn';
 return `<article class="module-resource module-file-resource ${slides?'module-presentation-resource':''}"><button type="button" class="module-task-file module-material-file ${slides?'module-presentation-file':''}" ${target} aria-label="${esc(action+' '+title)}">${bookFormatIcon(format)}<span class="module-task-file-copy"><strong>${esc(title)}</strong></span>${slides?'':`<span class="module-task-file-action"><span data-material-open-label>${action}</span> ${ico('arrow')}</span>`}</button>${slides?presentationExpandControl(title):''}${error?`<p class="notice">${esc(error)}</p>`:''}${exam?'':slides?presentationSummaryControl(module,material):format==='PDF'&&remote&&String(material.text||'').trim()?presentationSummaryControl(module,material,true):format==='Word'&&remote&&material.reading_summary?presentationSummaryControl(module,material,true,'Word'):''}${exam?'':moduleMaterialExcerpt(material,module.url)}</article>`;
}
// Only the small arrow folds the slides out inside the card; the rest of the row opens the full-screen viewer.
function presentationExpandControl(title){
 return `<button type="button" class="module-presentation-expand" data-presentation-expand data-slides-title="${esc(title)}" aria-expanded="false" aria-label="${esc('Vis slides her: '+title)}">${ico('arrow')}</button><section class="module-inline-presentation" data-inline-slides tabindex="-1" role="region" aria-label="${esc('Slides: '+title)}" hidden>${presentationContentMarkup()}</section>`;
}
function bindPresentationExpand(root){
 root.querySelectorAll('[data-presentation-expand]').forEach(toggle=>toggle.onclick=event=>{
  event.stopPropagation();
  const card=toggle.closest('.module-presentation-resource'),source=card?.querySelector('[data-material-slides]'),viewer=card?.querySelector('[data-inline-slides]');
  if(!source||!viewer)return;
  const open=viewer.hidden;viewer.hidden=!open;toggle.setAttribute('aria-expanded',String(open));
  toggle.setAttribute('aria-label',(open?'Skjul slides: ':'Vis slides her: ')+(toggle.dataset.slidesTitle||'PowerPoint'));
  if(open&&!viewer._request)mountPresentation(viewer,source.dataset.moduleUrl,source.dataset.materialUrl);
 });
}
function bindMaterialActions(root){
 if(!root)return;
 bindMaterialExcerpts(root);
 bindPresentationExpand(root);
 bindPresentationSummaries(root);
 root.querySelectorAll('[data-earlier-answer]').forEach(button=>button.onclick=async()=>{
  try{await openModuleAnswerFile({id:button.dataset.earlierAnswer},button.dataset.earlierModule)}catch(e){toast(e.message)}
 });
 root.querySelectorAll('[data-earlier-open]').forEach(button=>button.onclick=()=>openLectioModule({url:button.dataset.earlierOpen,title:button.dataset.earlierTitle}));
 root.querySelectorAll('[data-material-document]').forEach(button=>button.onclick=()=>showDocumentPreview(button.dataset.moduleUrl,'',button.dataset.materialTitle,materialDocumentSource(button.dataset)));
 root.querySelectorAll('[data-material-sheet]').forEach(button=>button.onclick=()=>{
  const body={module_url:button.dataset.moduleUrl,url:button.dataset.materialSheet},path=button.dataset.materialPath||'';
  showSpreadsheetPreview(button.dataset.materialTitle,{preview:['lectio-material-content',body],open:path?['open-file',{path,name:button.dataset.materialTitle||''}]:['lectio-material-open',body]});
 });
 root.querySelectorAll('[data-material-url]').forEach(button=>button.onclick=async()=>{
  if(button.disabled)return;
  if(button.dataset.materialSlides){showPresentation(button.dataset.moduleUrl,button.dataset.materialUrl,null,['lectio-material-open',{module_url:button.dataset.moduleUrl,url:button.dataset.materialUrl}]);return}
  const status=button.querySelector('[data-material-open-label]'),label=status?status.textContent:button.innerHTML;
  const sourceView=typeof openModuleView==='undefined'?null:openModuleView;
  // A website bar keeps its logo and title while the link opens; it only shows a quiet busy state.
  const quiet=!!(button.classList?.contains?.('web-card-head')||button.classList?.contains?.('module-test-open'));
  button.disabled=true;button.setAttribute('aria-busy','true');if(!quiet){if(status)status.textContent='Henter …';else button.textContent='Henter …'}
  try{
   if(button.dataset.websiteView){
    if(await openWebsiteInApp(button.dataset.moduleUrl,button.dataset.materialUrl,button.dataset.websiteTitle||''))return;
    const source={preview:['lectio-website-preview',{module_url:button.dataset.moduleUrl,url:button.dataset.materialUrl}],open:['lectio-material-open',{module_url:button.dataset.moduleUrl,url:button.dataset.materialUrl}],format:'Web'};
    showDocumentPreview(button.dataset.moduleUrl,'',button.dataset.websiteTitle||'',source);return;
   }
   const result=await api('lectio-material-open',{module_url:button.dataset.moduleUrl,url:button.dataset.materialUrl});
   if(result.kind==='lectio-page'){
    if(button.isConnected===false||sourceView&&openModuleView!==sourceView)return;
    showIntegratedMaterialPage(result.page,sourceView);
   }else toast('Åbner '+result.name);
  }
  catch(error){toast(error.message)}
  finally{button.disabled=false;button.removeAttribute('aria-busy');if(!quiet){if(status)status.textContent=label;else button.innerHTML=label}}
 });
 root.querySelectorAll('[data-book]').forEach(button=>button.onclick=()=>openLocalDocument(button.dataset.book,(button.textContent||'').trim()));
}
// Also holds, under 'task-only|'+url, the tasks a "Lav svar" on single task cards is making, so only their cards show that they are being written.
const moduleActionPending=new Map();
function moduleAnswerPlanReady(item,url=''){
 if(!item?.completion?.answer_ready)return false;
 const entry=url?moduleActivity.get(url):moduleActivity.get(item.completion.url||'')||[...moduleActivity.entries()].find(([key])=>moduleAnswerKey({url:key})===item.module_key)?.[1];
 const plan=entry?.preview?.tasks||entry?.savedFiles?.tasks;
 if(!plan?.length)return true;
 const reports=[...(item.completion.tasks||[]),...(entry?.savedFiles?.tasks||[])],files=entry?.savedFiles?.answers||[];
 return plan.every(task=>!task.error&&(reports.some(report=>moduleTaskMatches(task,report)&&report.answer_ready)||files.some(file=>moduleTaskMatches(task,file))));
}
function moduleAnswerStatus(item){
 if(!item)return 'Klar til opgave';
 if(item.status==='done'&&item.completion&&!moduleAnswerPlanReady(item))return 'Svar mangler · se rapport';
 if(item.status==='queued'){
  if(!snapshot.ai?.connected)return 'Afventer AI-forbindelse';
  if(snapshot.answers?.paused&&!item.manual)return 'Automatik på pause · tryk Start';
  if(!snapshot.answers?.enabled&&!item.manual)return 'Automatik slået fra · tryk Start';
  return 'I kø';
 }
 if(item.shortage)return item.shortage.label;
 return ({preparing:'Finder materiale',running:'Skriver svar',done:'Færdig',missing:'Mangler materiale',error:'Prøv igen',ready:'Klar'})[item.status]||'Klar';
}
function isStudySupportModule(m){
 if(m.processing_skipped===true||m.activity_type==='Eksamen')return true;
 const support=/(?:^|[^a-zæøå])(?:lektie(?:[ -]?modul(?:er)?|caf[eé]|hjælp)|studie(?:caf[eé]|modul(?:er)?)|skrive(?:caf[eé]|værksted|detention))(?:$|[^a-zæøå])/i.test(m.title||'');
 if(m.processing_skipped===false)return support;
 const topic=m.topic||String(m.title||'').split(' - ').at(-1);
 return support||/^(?:grill(?:hygge|fest|arrangement)?|klassefest|julehygge|sommerfest|fællesspisning|dimission)[.! ]*$/i.test(topic)||(/\beksamen\b|\b(?:mdt|mdl)\.?\s+eks\./i.test(m.title||'')&&!/eksamensforberedelse|eksamenstræning|prøveeksamen|forberedelse|øvelse/i.test(m.title||''));
}
const moduleWorksheetPending=new Set(),pendingModuleAnswerOpens=new Set(),moduleActivity=new Map();
function moduleAnswerItem(url){const key=moduleAnswerKey({url});return (snapshot.answers?.items||[]).find(i=>i.module_key===key)}
function moduleAnswerBusy(url){return ['queued','preparing','running'].includes(moduleAnswerItem(url)?.status)}
function moduleActivityEvent(url,stage){
 let activity=moduleActivity.get(url);if(!activity){activity={events:[]};moduleActivity.set(url,activity)}
 if(stage&&activity.events.at(-1)?.stage!==stage)activity.events.push({time:new Date().toISOString(),stage});
 activity.events=activity.events.slice(-40);paintModuleReport();
}
function moduleAnswerBar(m){
 if(demo)return '';
 const detail=scheduleModuleCache.get(m.url)?.detail||(snapshot.data?.modules||[]).find(x=>x.url===m.url)||m;
 if(!moduleShowsTasks(detail))return '';
 const item=moduleAnswerItem(m.url),key=moduleAnswerKey(m),busy=moduleActionPending.has(key)||['preparing','running'].includes(item?.status);
 const opening=moduleWorksheetPending.has(key),waiting=pendingModuleAnswerOpens.has(key),preview=moduleActivity.get(m.url)?.preview;
 const worksheetExcel=preview?.subject==='Virksomhedsøkonomi'&&(preview.excel_files||[]).some(f=>f.source_file&&!f.error);
 const vo=/VØ|Virksomhedsøkonomi/i.test(detail.title||'');
 const worksheetIcon=worksheetExcel?bookFormatIcon('Excel'):vo?ico('file'):wordIcon();
 const answerExcel=item?.preferred_format==='Excel'||(item?.subject==='Virksomhedsøkonomi'&&(item?.excel_files||[]).length)||worksheetExcel;
 const answerIcon=answerExcel?bookFormatIcon('Excel'):vo?ico('file'):wordIcon(),answerFormat=answerExcel?'Excel':vo?'': 'Word';
 return `<aside class="module-answer-bar module-direct-actions" aria-label="Opgave og besvarelse"><button class="btn module-word-action" data-module-worksheet="${esc(m.url)}" ${opening?'disabled aria-busy="true"':''} title="Åbn modulets konkrete opgaver${worksheetExcel?' i Excel':''}">${worksheetIcon}<span>Opgave</span></button><div class="module-answer-with-report"><button class="btn module-word-action" data-module-answer-open="${esc(m.url)}" ${waiting?'disabled aria-busy="true"':''} title="${item?.status==='done'?'Åbn besvarelsen':'Lav besvarelsen'}${answerFormat?' i '+answerFormat:''}">${answerIcon}<span>Svar</span></button><button class="module-report-link" data-module-report="${esc(m.url)}">Rapport</button></div><button class="btn answer-delete" ${item?`data-answer-delete="${esc(item.id)}"`:''} ${!item?'disabled':''}>${busy?'Stop og slet':'Slet'}</button></aside>`;
}
function moduleTaskKey(task){return JSON.stringify([task.source_file||'',task.title||''])}
function moduleTaskReference(title){
 const ref=String(title||'').match(/^(opgave|case)\s+(\d+(?:[.,]\d+)*)/i);
 // Two tasks on one lesson with one number carry their page's address ("Opgave 3.1 (link id=12)"), as task_key does.
 const mark=ref&&String(title).match(/ \(link ([^()\s]*[=/#?.][^()\s]*)\)/);
 return ref?ref[1].toLowerCase()+' '+ref[2].split(/[.,]/).map(Number).join('.')+(mark?mark[0].toLocaleLowerCase('da'):''):String(title||'').trim().toLocaleLowerCase('da');
}
function moduleTaskMatches(task,saved){
 const source=task.source_file||'',origin=saved.source_file||'';
 if(source!==origin)return false;
 const aliases=source&&Array.isArray(task.source_title_aliases)?task.source_title_aliases.filter(title=>typeof title==='string'&&title.trim()):[];
 if(task.task_kind==='module_questions'&&Array.isArray(task.question_title_aliases))aliases.push(...task.question_title_aliases.filter(title=>typeof title==='string'&&title.trim()));
 return [task.title,...aliases].some(title=>moduleTaskReference(title)===moduleTaskReference(saved.title));
}
function moduleTaskGroups(url){
 const activity=moduleActivity.get(url),preview=activity?.preview,saved=activity?.savedFiles,item=moduleAnswerItem(url);
 const base=preview?.tasks||saved?.tasks||item?.task_sources||[],excel=preview?.excel_files||[];
 // A task with a finished, saved answer stays visible even if a preview made before its document
 // was read left it out.
 const kept=preview?(saved?.tasks||[]).filter(task=>task.answer_ready&&!base.some(other=>moduleTaskMatches(other,task))):[];
 const tasks=[...base,...kept];
 return tasks.map(task=>{
  const key=moduleTaskKey(task),ref=moduleTaskReference(task.title);
  const sources=excel.filter(f=>f.task_title===task.title&&f.task_source_file===task.source_file);
  const verified=(saved?.tasks||item?.completion?.tasks||[]).filter(t=>moduleTaskMatches(task,t));
  const exact=verified.filter(t=>moduleTaskReference(t.title)===ref),finished=verified.filter(t=>t.answer_ready);
  const completion=exact.length===1&&exact[0].answer_ready?exact[0]:finished.length===1?finished[0]:exact.length===1?exact[0]:verified.length===1?verified[0]:null,index=completion?.excel_index;
  const file=index!=null?item?.excel_files?.[index]:null;
  const answer=completion?.answer_ready&&file?.output_version===2?{file,index}:null;
  const matches=file=>task.task_kind==='module_questions'?moduleTaskMatches(task,file):moduleTaskReference(file.title)===ref&&(file.source_file||'')===(task.source_file||'');
  const setup=(saved?.worksheets||[]).filter(matches),response=(saved?.answers||[]).filter(file=>moduleTaskMatches(task,file));
  return {task,key,source:sources.length===1?sources[0]:null,answer,completion,localSetup:setup.length===1?setup[0]:null,localAnswer:response.length===1?response[0]:null,ready:setup.length===1||!!(preview&&activity?.previewJob)};
 });
}
function moduleDisplayTaskGroups(url){
 const atomic=moduleTaskGroups(url),activity=moduleActivity.get(url),preview=activity?.preview,saved=activity?.savedFiles,item=moduleAnswerItem(url);
 const rawKey=group=>moduleTaskKey(group.task),byKey=new Map(atomic.map(group=>[rawKey(group),group]));
 const membersOf=group=>(group.tasks||group.members||group.group_tasks||[]).map(task=>typeof task==='string'?byKey.get(task):byKey.get(moduleTaskKey(task))).filter(Boolean);
 const memberKeys=members=>members.map(rawKey).sort().join('\n');
 const isExcel=group=>group.localSetup?.format==='Excel'||group.localAnswer?.format==='Excel'||!!group.answer||!!group.source||group.task.source_kind==='excel'||['excel','xlsx','xls'].includes(String(group.task.format||group.task.answer_format||'').toLowerCase())||/\.(?:xlsx?|xlsm|csv)$/i.test(group.task.source_file||'');
 const isInfo=group=>['resume','summary','info'].includes(group.task.task_kind)||group.task.source_kind==='resume';
 const savedGroups=saved?.page_groups||[],candidates=preview?.page_groups||saved?.page_groups||item?.completion?.page_groups||[],assignments=new Map();
 for(const group of candidates){
  if(group.page_group!==true)continue;
  const members=membersOf(group),declared=group.tasks||group.members||group.group_tasks||[];
  if(!members.length||members.length!==declared.length||members.some(g=>isInfo(g)||isExcel(g)))continue;
  const signature=memberKeys(members),stored=savedGroups.find(candidate=>candidate.page_group===true&&memberKeys(membersOf(candidate))===signature&&(candidate.tasks||candidate.members||candidate.group_tasks||[]).length===members.length);
  const descriptor={...group,...(stored||{})};
  for(const member of members)assignments.set(rawKey(member),{descriptor,members});
 }
 // Metadata from the current source plan also gives legacy receipts their page
 // layout while the backend prepares a single file for that exact page scope.
 const fallback=new Map();
 for(const group of atomic){
  const task=group.task,page=Number(task.printed_page||(/^[1-9]\d*$/.test(String(task.source_pages||task.pages||''))?task.source_pages||task.pages:0));
  if(assignments.has(rawKey(group))||isInfo(group)||isExcel(group)||!Number.isInteger(page)||page<1||!task.source_file)continue;
  const bookTitle=String(task.book_title||'').normalize('NFC').trim().toLocaleLowerCase('da');
  const book=bookTitle&&(task.book_id?'id:'+task.book_id+'|'+bookTitle:'file:'+task.source_file+'|'+bookTitle);if(!book)continue;
  const identity=JSON.stringify([book,page]);if(!fallback.has(identity))fallback.set(identity,[]);fallback.get(identity).push(group);
 }
 for(const [identity,members] of fallback){
  const task=members[0].task,page=Number(task.printed_page||task.source_pages||task.pages),title='Side '+page+' – Opgaver';
  const descriptor={id:'page:'+identity,page_group:true,title,display_title:title,book_id:task.book_id,book_title:task.book_title,source_file:task.source_file,printed_page:page,source_pages:String(page),tasks:members.map(g=>g.task),group_tasks:members.map(g=>g.task)};
  for(const member of members)assignments.set(rawKey(member),{descriptor,members});
 }
 const displayed=[],emitted=new Set();
 for(const group of atomic){
  const page=assignments.get(rawKey(group));if(!page){displayed.push(group);continue}
  // Assignment records are shared through their descriptor, including those
  // supplied by the backend whose members live in separate receipt files.
  if(emitted.has(page.descriptor))continue;emitted.add(page.descriptor);
  const {descriptor,members}=page,title=descriptor.display_title||descriptor.title;
  const worksheet=descriptor.worksheet_ready!==false&&descriptor.worksheet?.file_id?descriptor.worksheet:null;
  const response=(descriptor.answer_ready===true||descriptor.answer_available===true)&&descriptor.answer?.file_id?descriptor.answer:null;
  const answered=members.filter(member=>member.localAnswer||member.completion?.answer_ready).length;
  const error=[descriptor.error,descriptor.worksheet_error,...members.flatMap(member=>[member.task.error,member.source?.error])].filter(Boolean).join(' ');
  const answerError=descriptor.answer_error||'';
  displayed.push({task:{...descriptor,title,display_title:title,error},key:JSON.stringify(['page-group',descriptor.source_file||'',descriptor.title]),members,pageGroup:true,source:null,answer:null,completion:null,localSetup:worksheet,localAnswer:response,ready:!!worksheet||members.every(member=>member.ready),answerError,answerAssemblyPending:answered===members.length&&!response&&!answerError,missingAnswers:members.length-answered});
 }
 return displayed;
}
function moduleTeacherTaskSections(m,groups){
 // Use the full teacher message on every repaint, including saved-file polling.
 const lesson=(typeof scheduleModuleCache!=='undefined'?scheduleModuleCache.get(m.url)?.detail:null)||(typeof savedModuleDetail==='function'?savedModuleDetail(m):null)||(typeof moduleActivity!=='undefined'?moduleActivity.get(m.url)?.savedFiles?.module:null)||m;
 const clean=text=>String(text||'').normalize('NFC').trim();
 const normalize=text=>clean(text).toLocaleLowerCase('da').replace(/[^\p{L}\p{N}]+/gu,' ').trim();
 const number=value=>String(value).split('.').map(part=>String(Number(part))).join('.');
 const numeric='\\d+(?:\\.\\d+)*';
 function references(line){
  const refs=[];
  const markers=/\b(opg(?:ave(?:r|n)?)?\.?|øvelser?|exercises?|tasks?|questions?|spørgsmål|cases?|ejercicios?|actividad(?:es)?|side(?:r)?|s\.|pages?|p\.|páginas?)\s*(?:nr\.?\s*)?(?=\d)/gi;
  for(const marker of line.matchAll(markers)){
   const label=marker[1].toLocaleLowerCase('da'),kind=/^(?:side|s\.|page|p\.|página)/.test(label)?'page':/^case/.test(label)?'case':'task';
   let rest=line.slice(marker.index+marker[0].length);
   while(rest){
    const match=rest.match(new RegExp('^('+numeric+')(?:\\s*(?:[-–—]|til|to|a)\\s*('+numeric+'))?'));
    if(!match)break;
    const start=number(match[1]),parts=start.split('.');let end=match[2]?number(match[2]):start;
    if(match[2]&&!end.includes('.')&&parts.length>1)end=[...parts.slice(0,-1),end].join('.');
    refs.push({kind,start,end});rest=rest.slice(match[0].length);
    const separator=rest.match(/^\s*(?:[,;]|\bog\b|\band\b|\by\b|&|\/)\s*(?=\d)/i);
    if(!separator)break;rest=rest.slice(separator[0].length);
   }
  }
  return refs;
 }
 function contains(ref,value){
  const parts=number(value).split('.'),start=ref.start.split('.'),end=ref.end.split('.');
  return parts.length===start.length&&parts.length===end.length&&parts.slice(0,-1).join('.')===start.slice(0,-1).join('.')&&parts.slice(0,-1).join('.')===end.slice(0,-1).join('.')&&Number(parts.at(-1))>=Number(start.at(-1))&&Number(parts.at(-1))<=Number(end.at(-1));
 }
 const tiers=[];
 for(const text of [lesson.note,lesson.homework_text,lesson.other_text]){
  const lines=clean(text).replace(/(^|\s)[•●▪-]\s*(?=[\p{L}])/gu,'\n').split(/\r?\n/).map(line=>line.replace(/^\s*(?:[•●▪-]\s*|\d+[.)]\s+)/,'').trim()).filter(Boolean);
  const sections=[];
  for(const line of lines){
   const refs=references(line);
   if(!refs.length)continue;
   // Label the task group with the teacher's actual assignment sentence.
   // A separate subject/theory heading must never replace that instruction.
   const title=line;
   let section=sections.find(section=>section.title===title);
   if(!section){section={title,refs:[],groups:[]};sections.push(section)}
   section.refs.push(...refs);
  }
  tiers.push(sections);
 }
 const sections=[],remaining=[];
 for(const group of groups){
  const tasks=group.pageGroup?group.members.map(member=>member.task):[group.task];
  let selected=group.task.instruction_heading?{title:String(group.task.instruction_heading).split('|')[0].trim(),groups:[]}:null;
  for(const tier of tiers){
   const matches=tier.filter(section=>tasks.every(task=>{
    const ref=String(task.title||'').match(/^(opgave|opg\.?|case|øvelse|exercise|task|question|spørgsmål|ejercicio)\s+(\d+(?:\.\d+)*)\b/i);
    const page=task.printed_page||(/^\d+$/.test(String(task.source_pages))?task.source_pages:'');
    return section.refs.some(entry=>entry.kind==='page'?page&&contains(entry,page):ref&&(entry.kind==='case')===(ref[1].toLowerCase()==='case')&&contains(entry,ref[2]));
   }));
   if(matches.length){if(matches.length===1)selected=matches[0];break}
  }
  // Unnumbered assignments can use a teacher heading only when their full
  // title is present verbatim; never infer a topic from task order or a filename.
  if(!selected&&!/^\s*(?:opgave|case|side|exercise|task|question)\s+\d/i.test(group.task.title||'')){
   const title=normalize(group.task.display_title||group.task.title);
   const lines=clean(lesson.note).split(/\r?\n/).map(line=>line.replace(/^\s*[-•]\s*/,''));
   const matches=lines.filter(line=>title.length>=6&&(' '+normalize(line)+' ').includes(' '+title+' '));
   if(matches.length===1)selected={title:matches[0],groups:[]};
  }
  if(!selected){remaining.push(group);continue}
  let section=sections.find(section=>section.title===selected.title);
  if(!section){section={title:selected.title,groups:[]};sections.push(section)}
  section.groups.push(group);
 }
 // Keep the teacher's sequence even if the saved files arrive in another order.
 const order=tiers.flat().map(section=>section.title);
 sections.sort((a,b)=>order.indexOf(a.title)-order.indexOf(b.title));
 if(remaining.length)sections.push({title:sections.length?'Øvrige opgaver':'',groups:remaining});
 return sections;
}
function moduleTasksHtml(m,part='all'){
 const url=m.url,activity=moduleActivity.get(url),item=moduleAnswerItem(url),groups=moduleDisplayTaskGroups(url),preview=activity?.preview;
 // An old summary saved before the Info section was removed is not shown, and is no task.
 const oldSummary=({task})=>['resume','summary','info'].includes(task.task_kind)||task.source_kind==='resume';
 const taskGroups=groups.filter(group=>!oldSummary(group));
 // A sheet that only frames a presentation (presentation_brief on the server): no task to answer, only the points the
 // group goes through, the extra challenge marked optional. Stikord or a PowerPoint come from the module chat on request.
 const briefs=(list=>{
  if(!Array.isArray(list)||!list.length)return '';
  return list.map(brief=>{
   const extra=brief.extra?`<section class="module-brief-extra"><h5>${esc(brief.extra.title)}<span class="report-chip">Valgfri</span></h5>${brief.extra.text?`<p>${esc(brief.extra.text)}</p>`:''}${brief.extra.points?.length?`<ul>${brief.extra.points.map(point=>`<li>${esc(point)}</li>`).join('')}</ul>`:''}</section>`:'';
   return `<article class="module-task-card module-brief-card" aria-label="${esc(brief.title)}"><header><div class="module-task-title"><h4>${esc(brief.title)}</h4><p class="module-task-fulltitle">Ingen opgave at besvare: punkterne er det, I skal komme igennem i fremlæggelsen.</p></div></header><section class="module-brief-points"><h5>Det skal I komme igennem</h5><ol>${(brief.points||[]).map(point=>`<li>${esc(point)}</li>`).join('')}</ol></section>${extra}<p class="module-brief-help">Bed modulchatten om stikord eller en PowerPoint, når I har valgt, hvad I fremlægger om.</p></article>`;
  }).join('');
 })(preview?.presentation_briefs);
 if(groups.length&&!taskGroups.length&&!briefs)return '';
 const busy=['queued','preparing','running'].includes(item?.status)||moduleActionPending.has(moduleAnswerKey(m));
 const checking=item?.status==='done'&&!activity?.savedFiles&&(!item.completion||!preview);
 // When single tasks are being made (the server names them; a click is known here first), the other cards stay as they are.
 if(!busy)moduleActionPending.delete('task-only|'+url);
 const onlyKeys=[...(item?.making_tasks||[]),...(moduleActionPending.get('task-only|'+url)||[])],only=onlyKeys.length?new Set(onlyKeys):null;
 const taskButton=(label,key='',disabled=false)=>`<button class="module-task-file" data-module-worksheet="${esc(url)}" data-module-task="${esc(key)}" ${disabled?'disabled':''}>${label}</button>`;
 const references=(preview?.referenced_modules||[]).map(r=>`<div class="module-task-reference"><span><strong>Materiale fundet i tidligere modul</strong><small>${esc(r.material_title)} · ${esc(r.date)}${r.task_slides?.length?' · slides '+esc(r.task_slides.join(', ')):''}</small></span><button class="btn" data-module-reference="${esc(r.url)}" data-module-reference-title="${esc(r.title)}">Se kildemodul ${ico('arrow')}</button></div>`).join('')+(preview?.reference_errors||[]).map(error=>`<p class="module-task-status notice">${esc(error)}</p>`).join('');
 // A task's file button shows the task only (icon and title), never an "Åbn …" line; the whole box is the button.
 const fileContent=(format,title,caption)=>`${bookFormatIcon(format)}<span class="module-task-file-copy"><strong>${esc(title)}</strong>${caption?`<small>${esc(caption)}</small>`:''}</span>`;
 const renderCard=({task,key,source,answer,completion,ready,localSetup,localAnswer,pageGroup,answerAssemblyPending,answerError,missingAnswers,members})=>{
  // Both files of a task presented to the class are remembered, so switching shows the other one at once.
  if(task.class_presentation){
   const stored=url+'|'+key+'|',wanted=task.presentation_format==='powerpoint'?'PowerPoint':'Word';
   if(localAnswer)moduleFormatFiles.set(stored+localAnswer.format,localAnswer);
   localAnswer=moduleFormatFiles.get(stored+wanted)||null;
  }
  // Until the module's lookup arrives, the saved answer already knows the subject, the task's own Excel file and
  // an Excel answer, so an Excel card is drawn as Excel from the first moment instead of Word turning into Excel.
  const subject=preview?.subject||item?.subject,excelAnswer=!preview&&completion?.answer_format==='Excel';
  const excel=localSetup?localSetup.format==='Excel':subject==='Virksomhedsøkonomi'&&!source?.error&&!!(source?.source_file||source?.verified_excel_file||task.verified_excel_file||excelAnswer||(preview?.excel_files||[]).some(file=>file.task_title===task.title&&!file.error)),format=excel?'Excel':'Word';
  const pending=moduleWorksheetPending.has(moduleAnswerKey(m)+'|'+key),error=task.error||source?.error,display=linkLabel(task.display_title||task.title);
  // The card's short heading (task_headings.py); the full task text stands below it, and files and gaps keep the full title.
  const heading=linkLabel(task.card_title)||display,titleBlock=`<div class="module-task-title"><h4>${esc(heading)}</h4>${heading!==display?`<p class="module-task-fulltitle">${esc(display)}</p>`:''}</div>`;
  const awaitingMaterial=task.material_availability==='awaiting_printed_material'&&!localSetup&&!localAnswer&&!completion?.answer_ready;
  const savedButton=(file,label)=>`<button class="module-task-file" data-module-saved-file="${esc(file.file_id)}" data-module-file-url="${esc(url)}" data-module-file-format="${esc(file.format||'')}" data-module-file-name="${esc(file.name||'')}">${label}</button>`;
  const taskLabel=fileContent(format,heading,pending?'Åbner …':ready?'':'Finder filen …');
  const taskFile=localSetup?savedButton(localSetup,taskLabel):taskButton(taskLabel,key,!ready||!!error||pending);
  // An Excel task has one action only: open it in Excel. The whole bordered box is the button.
  const taskRow=taskFile;
  const answerFile=awaitingMaterial?'<div class="module-task-answer-state"><p>Besvarelsen kan laves, når opgavearket er tilgængeligt.</p></div>':localAnswer?savedButton(localAnswer,fileContent(localAnswer.format,heading,'')):answer?`<button class="module-task-file module-task-answer" data-answer-excel="${esc(item.id)}" data-excel-index="${answer.index}">${fileContent('Excel',heading,'')}</button>`:completion?.answer_ready&&((completion.answer_format==='Word'&&item?.word)||(completion.answer_format==='PowerPoint'&&item?.presentation_files?.length))?`<button class="module-task-file module-task-answer" data-module-answer-open="${esc(url)}" data-module-task="${esc(pageGroup?'':key)}">${fileContent(completion.answer_format||'Word',heading,'')}</button>`:`<div class="module-task-answer-state"><p role="status">${esc(answerError|| (checking?'Kontrollerer gemte svar …':busy?moduleAnswerStatus(item):answerAssemblyPending?'Samler besvarelsen …':pageGroup&&missingAnswers>0?'Mangler svar til '+missingAnswers+' af '+members.length+' afsnit.':'Svar mangler eller er ikke gemt endnu'))}</p>${checking||answerAssemblyPending?'':answerError?`<button class="btn" data-module-task-retry="${esc(url)}">Prøv igen</button>`:`<button class="btn" ${busy?'data-module-report':pageGroup?'data-module-answer-open':'data-module-task-make'}="${esc(url)}" ${busy||pageGroup?'':`data-module-task="${esc(key)}"`} ${!busy&&pendingModuleAnswerOpens.has(moduleAnswerKey(m))?'disabled':''}>${busy?'Se status':'Lav svar'}</button>`}</div>`;
  // A saved answer with gaps: one small click under the file's name, in line with its text, shows what is missing,
  // sorted by task and exercise. The card itself says nothing more about the gaps.
  // Only a card whose task has a gap of its own on the list (or a gap of the whole module) gets the button.
  const missingButton=localAnswer?.draft&&!awaitingMaterial&&taskHasMissing(url,task)?`<div class="module-task-missing-row"><button type="button" class="module-task-missing" data-module-missing="${esc(url)}" data-module-task-title="${esc(task.display_title||task.title||'')}">Se hvad der mangler</button></div>`:'';
  // "Lav igen": the saved answer stays reachable, but the column shows that a new one is being written.
  const remaking=busy&&!awaitingMaterial&&!answerError&&(!only||only.has(key)),previousAnswer=answerFile.startsWith('<button');
  // A task that has an answer can be made again alone, from its own card.
  const remake=previousAnswer&&!busy&&!pageGroup&&!awaitingMaterial?`<button type="button" class="btn module-task-make" data-module-task-make="${esc(url)}" data-module-task="${esc(key)}" data-module-task-wish>Lav igen</button>`:'';
  const remakeText=item?.status==='queued'?'I kø · svaret laves'+(previousAnswer?' igen':''):item?.status==='preparing'?'Finder materiale …':previousAnswer?'Laver svaret igen …':'Skriver svaret …';
  const answerShown=remaking?`<div class="module-task-answer-state module-task-remaking"><p role="status">${thinkDots(answerModel(item))}${esc(remakeText)}</p><button class="btn" data-module-report="${esc(url)}">Se status</button></div>${previousAnswer?`<div class="module-task-previous" title="Forrige svar · erstattes, når det nye er færdigt">${answerFile}</div>`:''}`:answerFile;
  const setupBody=`<div class="module-task-files">${awaitingMaterial?`<div class="module-task-material-note"><strong>Udleveres på papir</strong><p>${esc(error)}</p></div>`:error?`<p class="notice">${esc(error)}</p>${pageGroup&&task.worksheet_error?`<button class="btn" data-module-task-retry="${esc(url)}">Prøv igen</button>`:''}`:taskRow}</div>`,responseBody=`<div class="module-task-files">${answerShown}${remaking?'':missingButton}</div>`;
  const setup=`<section class="module-task-column module-task-setup" aria-label="Opgaveopsætning til ${esc(display)}"><h5>Opgaveopsætning</h5>${setupBody}</section>`;
  const response=`<section class="module-task-column module-task-response" aria-label="Besvarelse til ${esc(display)}"><h5>Besvarelse</h5>${responseBody}</section>`;
  // A task presented to the class: the student picks Word (talepapir) or PowerPoint.
  const presentFormat=task.presentation_format==='powerpoint'?'powerpoint':'word';
  const presentChoice=task.class_presentation?`<div class="module-present-choice" role="group" aria-label="Format til fremlæggelsen">${[['word','Word'],['powerpoint','PowerPoint']].map(([value,label])=>`<button type="button" data-present-format="${value}" data-present-task="${esc(key)}" data-present-url="${esc(url)}" aria-pressed="${presentFormat===value}" class="${presentFormat===value?'active':''}">${label}</button>`).join('')}</div>`:'';
  // PowerPoint chosen: the card shows the presentation alone; Word shows the setup and the answer.
  if(task.class_presentation&&presentFormat==='powerpoint')return `<article class="module-task-card module-present-card"><header>${titleBlock}${presentChoice}</header><section class="module-task-column module-task-response module-present-deck" aria-label="PowerPoint til ${esc(display)}"><h5>PowerPoint</h5><div class="module-task-files">${moduleDeckState(url,key,localAnswer,heading,savedButton,fileContent,busy)}</div></section></article>`;
  // A sheet's own tasks when one of them is oral ("Opgave 1: Practica palabras" only asks to practise the words):
  // every task stays in the list, the oral ones marked, so it is clear why they get no written answer.
  const parts=Array.isArray(task.task_parts)?task.task_parts.filter(part=>part&&part.title):[];
  const partChip=mode=>mode==='oral'?'<span class="report-chip module-task-oral" title="Øves eller tales; der skrives intet svar">Mundtlig</span>':mode==='mixed'?'<span class="report-chip module-task-oral" title="Kun den skriftlige del besvares">Delvis mundtlig</span>':'';
  const partList=parts.some(part=>part.mode==='oral'||part.mode==='mixed')?`<ul class="module-task-parts" aria-label="${esc('Opgaver i '+display)}">${parts.map(part=>`<li class="${part.mode==='oral'?'is-oral':''}"><span>${esc(part.title)}</span>${partChip(part.mode)}</li>`).join('')}</ul>`:'';
  return `<article class="module-task-card"><header>${titleBlock}${presentChoice}${remake}</header>${partList}<div class="module-task-columns">${setup}${response}</div></article>`;
 };
 const previous='';  // Earlier saved files are never shown; only the module's current work.
 const cards=moduleTeacherTaskSections(m,taskGroups).map(section=>section.title?`<section class="module-teacher-task-group" aria-label="${esc(linkLabel(section.title))}"><h4 class="module-teacher-task-heading">${esc(linkLabel(section.title))}</h4><div class="module-teacher-task-cards">${section.groups.map(renderCard).join('')}</div></section>`:section.groups.map(renderCard).join('')).join('');
 return `<header class="module-task-section-head"><h3>${!taskGroups.length&&briefs?'Fremlæggelse':'Opgaver'}${taskGroups.length?`<span>${taskGroups.length}</span>`:''}</h3></header>${references}${briefs}${cards?`<div class="module-task-grid">${cards}</div>`:briefs?'':activity?.tasksError?`<p class="module-task-status notice">${esc(activity.tasksError)} <button class="btn" data-module-task-retry="${esc(url)}">Prøv igen</button></p>`:preview?(previous?'<p class="module-task-status">Appen finder ingen opgaver i modulet lige nu. Dine tidligere gemte filer ligger nedenfor.</p>':'<p class="module-task-status module-no-tasks">Ingen konkrete opgavenumre fundet. Se lærerens besked og materialerne.</p>'):'<p class="module-task-status" role="status">Finder modulets opgaver og filer …</p>'}${cards&&activity?.tasksError?`<p class="module-task-status notice">${esc(activity.tasksError)} <button class="btn" data-module-task-retry="${esc(url)}">Prøv igen</button></p>`:''}${previous}`;
}
const moduleFormatFiles=new Map();
// The PowerPoint side of a task presented to the class: the file when it exists, else that it is being made.
function moduleDeckState(url,key,localAnswer,display,savedButton,fileContent,busy){
 if(localAnswer?.format==='PowerPoint')return savedButton(localAnswer,fileContent('PowerPoint',display,''));
 const job=moduleAnswerItem(url)?.presentation_jobs?.[key];
 if(job?.status==='error')return `<div class="module-task-answer-state"><p class="notice">${esc(job.error||'PowerPointen kunne ikke laves.')}</p><button type="button" class="btn" data-present-format="powerpoint" data-present-task="${esc(key)}" data-present-url="${esc(url)}">Prøv igen</button></div>`;
 if(job?.status==='running'||busy)return `<div class="module-task-answer-state module-task-remaking"><p role="status">${thinkDots()}Laver PowerPointen … dine andre opgaver røres ikke</p></div>`;
 return '<div class="module-task-answer-state"><p role="status">Henter PowerPointen …</p></div>';
}
// A lesson with work, or with an answer the student had made from what they found in an empty lesson.
function moduleShowsTasks(m){
 return !!moduleAnswerItem(m.url)?.listed||(!isStudySupportModule(m)&&m.has_academic_content===true);
}
function moduleTasksPanel(m,part='all'){
 if(demo||!moduleShowsTasks(m))return '';
 const html=moduleTasksHtml(m,part);
 return `<section class="module-task-section" data-module-tasks="${esc(m.url)}" data-module-task-part="${part}" aria-label="Modulets opgaver og filer" ${html?'':'hidden'}>${html}</section>`;
}
// Under the module's buttons: what the current answer was made with, so a new style or model is easy to compare.
function answerMadeText(item,catalog=[]){
 if(!item||!item.model_used&&!item.module_style_used)return '';
 const working=['queued','preparing','running'].includes(item.status);
 const style=item.module_style_used?.id&&item.module_style_used.id!=='standard'?item.module_style_used.label:'Standard skrivestil';
 // Known names from the model list; otherwise "gpt-6.1-sol" → "GPT-6.1-Sol", "claude-opus-5-5" → "Claude Opus 5.5".
 const raw=String(item.model_used||''),model=catalog.find(m=>m.id===raw)?.name||(/^gpt-/i.test(raw)?'GPT-'+raw.slice(4).split('-').map(part=>/^\d/.test(part)?part:part[0].toUpperCase()+part.slice(1)).join('-'):raw.replace(/^claude-/,'Claude ').replace(/^gemini-/,'Gemini ').replace(/-(\d+)-(\d+)$/,' $1.$2').replace(/(^|\s)(\w)/g,(_,a,b)=>a+b.toUpperCase()));
 const when=item.updated?new Date(item.updated):null,day=when&&!isNaN(when)?(when.toDateString()===new Date().toDateString()?'i dag ':when.toLocaleDateString('da-DK',{day:'numeric',month:'short'})+' ')+when.toLocaleTimeString('da-DK',{hour:'2-digit',minute:'2-digit'}):'';
 return (working?'Laves nu med: ':'Lavet med: ')+[style,model,item.reasoning_effort_used?reasoningLabel(item.reasoning_effort_used)+' tænkning':'',working?'':day].filter(Boolean).join(' · ');
}
// "Lav igen" thinks (four dots) from the click until the new answer is finished, also after reopening the module.
function paintRedoButton(view){
 const button=$('#refreshModule');if(!button||openModuleView!==view)return;
 const item=moduleAnswerItem(view.module.url),busy=!!view.pending||['queued','preparing','running'].includes(item?.status);
 paintModuleStop(view);
 if(button.dataset.busy===String(busy))return;
 button.dataset.busy=String(busy);button.disabled=busy;button.setAttribute('aria-busy',String(busy));
 // Nothing made yet: the button makes the first answer, not one "again".
 button.innerHTML=busy?thinkDots(answerModel(item))+'Laver …':item?'Lav igen':'Lav besvarelse';
}
// Everything the module is making: its answer, a task's PowerPoint, or a "Lav igen" starting.
function moduleIsMaking(view){
 const url=view.module.url,item=moduleAnswerItem(url);
 return !!view.pending||['queued','preparing','running'].includes(item?.status)
  ||Object.values(item?.presentation_jobs||{}).some(job=>job?.status==='running');
}
// "Stop" beside "Laver …": ends all of the module's work in the app's backend; "Lav igen" starts it again.
function paintModuleStop(view){
 const button=$('#stopModule');if(!button||openModuleView!==view)return;
 const making=moduleIsMaking(view);
 if(button.dataset.stopping==='1'&&making)return;
 delete button.dataset.stopping;button.hidden=!making;button.disabled=false;button.textContent='Stop';
}
async function stopModuleWork(view){
 const button=$('#stopModule'),url=view.module.url;if(!button||button.disabled)return;
 button.disabled=true;button.dataset.stopping='1';button.textContent='Stopper …';
 try{
  const result=await api('lectio-module-stop',{url},20000);
  moduleActivityEvent(url,result.stopped?'Stoppet af dig':'Der var ikke noget at stoppe');
  toast(result.stopped?'Stoppet. Tryk Lav igen for at starte forfra; din tidligere version er bevaret.':'Modulet var allerede færdigt.');
  await refresh(true);
 }catch(e){toast(e.message)}
 finally{delete button.dataset.stopping;button.disabled=false;paintModuleStop(view)}
}
// The module window shows no "Lavet med …" line; that detail lives under Indstillinger → Besvarelser.
function paintAnswerMade(view){
 if(typeof paintRedoButton==='function')paintRedoButton(view);
}
function paintModuleTasks(){
 if(openModuleView&&$('#detail').open&&typeof paintAnswerMade==='function')paintAnswerMade(openModuleView);
 const modal=$('#detail').open&&openModuleView;
 const assignment=!modal&&page==='assignments'&&assignmentDetail;
 const view=assignment?{module:assignmentDetail}:openModuleView,container=assignment?$('#content'):$('#detailBody');
 if(!view||!assignment&&!$('#detail').open||!container)return;
 const activity=moduleActivity.get(view.module.url),version=moduleAnswerItem(view.module.url)?.updated||'';
 // A completed background answer must replace the old local file bindings
 // while the module stays open. This reads saved files only, never Lectio.
 if(activity?.savedFiles&&activity.savedVersion!==version&&!activity.savedPromise&&activity.savedRefreshAttempt!==version){
  activity.savedRefreshAttempt=version;savedModuleFiles(view.module.url).catch(()=>{});
 }
 const scroll=$('#detail').scrollTop;
 for(const root of container.querySelectorAll('[data-module-tasks]')){
  if(root.dataset.moduleTasks!==view.module.url)continue;
  // An assignment whose tasks are not looked for keeps the box hidden: it would say "Finder …" for ever (13.12.2026).
  const html=moduleTasksHtml(view.module,root.dataset.moduleTaskPart||'all');root.hidden=!html||!!assignment&&!moduleShowsTasks(view.module)&&html.includes('Finder modulets opgaver og filer');
  if(root.moduleTaskHtml===html||root.innerHTML===html){root.moduleTaskHtml=html;continue}
  root.innerHTML=html;root.moduleTaskHtml=html;bindAnswerButtons(root);
 }
 if(typeof placeModuleDocuments==='function')placeModuleDocuments(container);
 if(modal&&typeof preloadOpenModule==='function')preloadOpenModule(openModuleView);  // New task cards get ready too.
 $('#detail').scrollTop=scroll;
}
// The same priority when the task list arrives later: documents first while no task is found, after it otherwise.
function placeModuleDocuments(container){
 for(const tasks of container.querySelectorAll('[data-module-task-part="tasks"]')){
  if(!tasks.parentElement?.children)continue;
  const documents=[...tasks.parentElement.children].find(el=>el.classList.contains('module-documents'));if(!documents)continue;
  const first=!tasks.hidden&&!!tasks.querySelector('.module-no-tasks');
  if(first&&documents.nextElementSibling!==tasks)tasks.before(documents);
  else if(!first&&tasks.nextElementSibling!==documents)tasks.after(documents);
 }
}
async function moduleTaskPreview(url,{force=false}={}){
 moduleActivityEvent(url,'Finder modulets konkrete opgaver');
 const activity=moduleActivity.get(url);
 const bookRevision=JSON.stringify([snapshot.library?.source_revision||'',snapshot.book_source?.revision||'']);
 if(activity.previewPromise){
  if((activity.previewPendingRevision||'')===bookRevision)return activity.previewPromise;
  try{await activity.previewPromise}catch{}
  return moduleTaskPreview(url,{force:true});
 }
 if(!force&&activity.previewJob&&(activity.previewBookRevision||'')===bookRevision&&Date.now()-(activity.previewTime||0)<180000)return {job:activity.previewJob,result:activity.preview};
 const request=moduleWork(url,'preview',stage=>moduleActivityEvent(url,stage)).then(job=>{
  activity.preview=job.result;activity.previewJob=job.job;activity.previewTime=Date.now();activity.previewBookRevision=bookRevision;activity.tasksError='';return job;
 }).catch(error=>{activity.tasksError=error.message;throw error}).finally(()=>{delete activity.previewPromise;paintModuleTasks()});
 activity.previewPendingRevision=bookRevision;activity.previewPromise=request;return request;
}
async function savedModuleFiles(url,{fresh=false}={}){
 let activity=moduleActivity.get(url);if(!activity){activity={events:[]};moduleActivity.set(url,activity)}
 const version=moduleAnswerItem(url)?.updated||'';
 if(!fresh&&activity.savedFiles&&activity.savedVersion===version&&Date.now()-(activity.savedTime||0)<60000)return activity.savedFiles;
 if(activity.savedPromise)return activity.savedPromise;
 const request=api('module-task-files',{url}).then(result=>{activity.savedFiles=result;activity.savedVersion=version;activity.savedTime=Date.now();return result}).finally(()=>{delete activity.savedPromise;paintModuleTasks()});
 activity.savedPromise=request;return request;
}
function sameTaskMaterials(first,second){
 const plain=value=>String(value||'').replace(/\r\n?/g,'\n').trim();
 const signature=value=>JSON.stringify([plain(value?.note),plain(value?.homework_text),plain(value?.other_text),(value?.links||[]).filter(l=>!l.generated_book_source).map(l=>[l.url||'',plain(l.title),l.section||'']).sort((a,b)=>JSON.stringify(a).localeCompare(JSON.stringify(b)))]);
 return signature(first)===signature(second);
}
function refreshBookTaskPlans(){
 // A changed local book invalidates source previews, never completed answers.
 const view=openModuleView&&$('#detail').open?openModuleView:page==='assignments'&&assignmentDetail?{module:assignmentDetail}:null;
 if(!view)return;
 const detail=scheduleModuleCache.get(view.module.url)?.detail||view.module;
 loadOpenModuleTasks(view,detail).catch(()=>{});
}
async function loadOpenModuleTasks(view,detail,{force=false}={}){
 if(!moduleShowsTasks(detail))return;
 const bookRevision=JSON.stringify([snapshot.library?.source_revision||'',snapshot.book_source?.revision||'']);
 const signature=JSON.stringify([detail.title,detail.note,detail.homework_text,detail.other_text,detail.links,bookRevision]);
 if(!force&&view.tasksSignature===signature){paintModuleTasks();return}
 try{
  const saved=await savedModuleFiles(view.module.url,{fresh:force});
  const complete=saved.tasks?.length&&saved.tasks.every(task=>(task.task_kind==='resume'?saved.answers:saved.worksheets).some(file=>moduleTaskReference(file.title)===moduleTaskReference(task.title)&&(file.source_file||'')===(task.source_file||'')));
  const scopedQuestions=(saved.question_sections||[]).every(section=>saved.tasks?.some(task=>task.question_scope===section.question_scope&&task.title===section.title));
  const verifiedMaterials=(saved.material_assignments||[]).every(source=>saved.tasks?.some(task=>moduleTaskMatches(source,task)&&task.material_instruction_version===source.material_instruction_version&&task.instruction_fingerprint===source.instruction_fingerprint&&task.material_content_fingerprint===source.material_content_fingerprint));
  const pageReference=/\b(?:side(?:r|n|rne)?|s\.|pages?|pp?\.)\s*\d/i.test([detail.title,detail.note,detail.homework_text,detail.other_text].filter(Boolean).join('\n'));
  const activity=moduleActivity.get(view.module.url),verifiedPages=activity?.preview&&activity.tasksSignature===signature;
  const sameBooks=activity?.tasksBookRevision===undefined?(!snapshot.book_source||saved.module?.book_source_revision===snapshot.book_source.revision):activity.tasksBookRevision===bookRevision;
  if(!force&&complete&&scopedQuestions&&verifiedMaterials&&sameBooks&&sameTaskMaterials(saved.module,detail)&&(!pageReference||verifiedPages)){view.tasksSignature=signature;activity.tasksBookRevision=bookRevision;paintModuleTasks();return}
  if(force||!sameTaskMaterials(saved.module,detail))delete moduleActivity.get(view.module.url).savedFiles;
 }catch{} // A missing local file falls back to the existing source lookup.
 view.tasksSignature=signature;
 const activity=moduleActivity.get(view.module.url),changed=!!activity?.tasksSignature&&activity.tasksSignature!==signature;
 try{await moduleTaskPreview(view.module.url,{force:force||changed});await savedModuleFiles(view.module.url,{fresh:true});const current=moduleActivity.get(view.module.url);current.tasksSignature=signature;current.tasksBookRevision=bookRevision;paintModuleTasks()}catch{paintModuleTasks()}
}
// The task a card's key names in a fresh lookup. The same task under an alias still counts;
// a task the lookup no longer lists is asked for as shown, so the server can open its saved
// worksheet (a finished answer's material may since have been left out, fx as exam material).
function moduleTaskForKey(tasks,taskKey){
 const exact=tasks.find(t=>moduleTaskKey(t)===taskKey);if(exact)return exact;
 let shown;try{const [source_file,title]=JSON.parse(taskKey);shown={source_file:String(source_file||''),title:String(title||'')}}catch{return null}
 if(shown.source_file==='page-group'||!shown.title.trim())return null;
 const aliases=tasks.filter(t=>moduleTaskMatches(t,shown));
 return aliases.length===1?aliases[0]:aliases.length?null:shown;
}
async function openModuleWorksheet(url,taskKey=''){
 const key=moduleAnswerKey({url})+(taskKey?'|'+taskKey:'');if(moduleWorksheetPending.has(key))return;
 moduleWorksheetPending.add(key);moduleActivityEvent(url,'Finder modulets konkrete opgaver');
 // Only the pages with the lessons are drawn, here and when it is done: the window may stand over another page (a lesson
 // opened from Hovedmenu or the search), and the student may be writing on one by then.
 if(page==='overview'||page==='homework')render();
 paintModuleTasks();
 try{
  const job=await moduleTaskPreview(url);
  const activity=moduleActivity.get(url);if(activity)activity.preview=job.result;
  const page=(job.result.page_groups||[]).find(group=>group.page_group===true&&JSON.stringify(['page-group',group.source_file||'',group.title])===taskKey);
  const task=page||(taskKey?moduleTaskForKey(job.result.tasks||[],taskKey):null);
  if(taskKey&&!task)throw Error('Opgaven er ændret. Hent modulet igen.');
  moduleActivityEvent(url,'Opretter opgavefilerne');
  const result=await api('lectio-module-worksheet',{job:job.job,...(task?{task:{title:task.title,source_file:task.source_file||'',...(page?{group_tasks:page.group_tasks||page.tasks||page.members}: {})}}:{}),preview:true},120000);
  // One Word worksheet is shown inside the app, like a saved one; Word itself opens from the viewer's "Åbn i Word".
  const shownTitle=task?.display_title||task?.title||result.files?.[0]?.document_title||'Opgave';
  // An Excel worksheet is shown the same way, as its sheet; "Åbn i Excel" opens the file itself.
  if(result.opened===false&&result.files?.[0]?.file_id&&/\.xlsx$/i.test(result.path||result.files[0].path||'')&&typeof showSpreadsheetPreview==='function'){const file={url,file_id:result.files[0].file_id};moduleActivityEvent(url,'Opgavearket er vist i appen');showSpreadsheetPreview(shownTitle,{preview:['module-file-preview',file],open:['module-chat-open-file',file]})}
  else if(result.opened===false&&result.files?.[0]?.file_id&&typeof showDocumentPreview==='function'){moduleActivityEvent(url,'Opgavearket er vist i appen');showDocumentPreview(url,result.files[0].file_id,shownTitle)}
  else moduleActivityEvent(url,'Opgavearket er åbnet i '+(result.formats||['Word']).join(' og '));
 }catch(e){moduleActivityEvent(url,'Opgavearket kunne ikke åbnes: '+e.message);toast(e.message)}
 finally{moduleWorksheetPending.delete(key);if(page==='overview'||page==='homework')render();paintModuleTasks();paintModuleReport()}
}
async function openModuleAnswerFile(item,url,task=''){
 const result=await api('module-answer-open',{id:item.id,...(task?{task}:{}),preview:true},120000),formats=(result.formats||['Word']).join(' og ');
 if(result.preview){
  // One Word or Excel answer is shown inside the app; "Åbn i Word" or "Åbn i Excel" opens the same file.
  const body={id:item.id,...(task?{task}:{})},source={preview:['module-answer-preview',body],open:['module-answer-open',body]};
  // An Excel answer is shown as its sheet, a Word answer as its pages.
  if(result.formats?.[0]==='Excel'&&typeof showSpreadsheetPreview==='function')showSpreadsheetPreview(item.title||'Besvarelse',source);
  else showDocumentPreview(url||'','',item.title||'Besvarelse',source);
  if(url)moduleActivityEvent(url,'Besvarelsen er vist i appen');return true;
 }
 if(result.pending){
  item.status='queued';pendingModuleAnswerOpens.add(item.module_key||moduleAnswerKey({url}));
  if(url)moduleActivityEvent(url,'Klargør besvarelsen i '+formats+' med den gemte opsætning');
  return false;
 }
 if(url)moduleActivityEvent(url,'Besvarelsen er åbnet i '+formats);
 toast('Besvarelsen åbnes i '+formats);return true;
}
// "Lav svar" / "Lav igen" on one task card: only that task is made; the lesson's other tasks and answers are not touched.
async function makeModuleTask(url,task,wish=''){
 const key=moduleAnswerKey({url});
 if(!task)return;
 if(moduleActionPending.has(key)){if(wish)toast('Modulet er allerede i gang. Prøv igen, når det er færdigt.');return}
 // The lesson's window, which the button may stand in, covered the page it is about.
 if(!snapshot.ai?.connected){toast('Forbind AI under Forbindelser først.');if($('#detail')?.open)$('#detail').close();navigate('connections');return}
 const only=moduleActionPending.get('task-only|'+url)||new Set();only.add(task);moduleActionPending.set('task-only|'+url,only);
 moduleActionPending.set(key,true);paintModuleTasks();
 try{await moduleWork(url,'task',null,null,wish?{task,wish}:{task});askRemakeWish.kept?.delete(url+'|'+task);await refresh(true)}
 catch(e){only.delete(task);toast(e.message)}
 finally{moduleActionPending.delete(key);paintModuleTasks()}
}
// "Lav igen" on a task card opens a small field under the button: what should be different this time (may be left
// empty), then Send. The field hangs on the page (or the open module window) itself, not in the card, so it keeps
// its words while the cards are drawn again. They are kept (askRemakeWish.kept) until the new answer is being made: a
// start that failed, or a press beside the field, does not take them.
function askRemakeWish(url,task){
 closeRemakeWish();
 let button=null,frame=0;
 const anchor=()=>button?.isConnected?button:button=[...document.querySelectorAll('[data-module-task-wish]')].find(b=>b.dataset.moduleTaskMake===url&&(b.dataset.moduleTask||'')===task)||null;
 if(!anchor())return;
 const box=document.createElement('form');box.className='remake-wish';box.setAttribute('role','dialog');box.setAttribute('aria-label','Lav igen');
 box.innerHTML='<textarea rows="3" maxlength="2000" placeholder="Beskriv, hvad der skal ændres (valgfrit)" aria-label="Beskriv dine ændringer"></textarea><div class="remake-wish-actions"><button type="button" class="btn" data-remake-cancel>Annullér</button><button type="submit" class="btn primary">Send</button></div>';
 // An open module is a modal window: only what is inside it can be seen and written in.
 (anchor().closest('dialog')||document.body).append(box);
 const field=box.querySelector('textarea'),kept=askRemakeWish.kept||(askRemakeWish.kept=new Map()),own=url+'|'+task;
 field.value=kept.get(own)||'';field.oninput=()=>kept.set(own,field.value);
 const place=()=>{
  if(!anchor())return;
  const r=button.getBoundingClientRect(),width=box.offsetWidth,height=box.offsetHeight;
  // Measured from where the box's own frame starts: a window with a blur or transform is that frame, not the screen.
  box.style.left=box.style.top='0px';const origin=box.getBoundingClientRect();
  box.style.left=Math.max(8,Math.min(r.right-width,innerWidth-width-8))-origin.left+'px';
  box.style.top=(r.bottom+6+height>innerHeight-8&&r.top-6-height>8?r.top-6-height:r.bottom+6)-origin.top+'px';
 };
 const follow=()=>{frame||=requestAnimationFrame(()=>{frame=0;place()})};
 const outside=e=>{if(!box.contains(e.target)&&!e.target.closest?.('[data-module-task-wish]'))closeRemakeWish()};
 // Escape closes the field only, not the module window it stands in.
 const key=e=>{if(e.key==='Escape'){e.preventDefault();e.stopPropagation();closeRemakeWish()}};
 box._close=()=>{cancelAnimationFrame(frame);removeEventListener('scroll',follow,true);removeEventListener('resize',follow);document.removeEventListener('pointerdown',outside,true);document.removeEventListener('keydown',key,true);box.remove()};
 addEventListener('scroll',follow,true);addEventListener('resize',follow);document.addEventListener('pointerdown',outside,true);document.addEventListener('keydown',key,true);
 field.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();box.requestSubmit()}};
 box.querySelector('[data-remake-cancel]').onclick=()=>{kept.delete(own);closeRemakeWish()};
 box.onsubmit=e=>{e.preventDefault();const wish=field.value.trim();closeRemakeWish();makeModuleTask(url,task,wish)};
 place();field.focus();
}
function closeRemakeWish(){document.querySelector('.remake-wish')?._close?.()}
async function openModuleAnswer(url,task=''){
 const key=moduleAnswerKey({url}),item=moduleAnswerItem(url);
 if(pendingModuleAnswerOpens.has(key))return;
 if(item?.status==='done'&&moduleAnswerPlanReady(item,url)){
  try{await openModuleAnswerFile(item,url,task)}
  catch(e){moduleActivityEvent(url,'Besvarelsen kunne ikke åbnes: '+e.message);toast(e.message)}return;
 }
 if(['queued','preparing','running'].includes(item?.status)||moduleActionPending.has(key)){
  pendingModuleAnswerOpens.add(key);moduleActivityEvent(url,'Åbner besvarelsen, når den er færdig');if(page==='overview'||page==='homework')render();return;
 }
 if(!snapshot.ai?.connected){toast('Forbind AI under Forbindelser først.');if($('#detail')?.open)$('#detail').close();navigate('connections');return}
 pendingModuleAnswerOpens.add(key);moduleActivityEvent(url,'Starter besvarelsen med fagets opgaveopsætning');
 const started=await startModuleAnswer(url);
 if(!started){pendingModuleAnswerOpens.delete(key);if(page==='overview'||page==='homework')render()}
 await openPendingModuleAnswers();
}
async function openPendingModuleAnswers(){
 for(const key of [...pendingModuleAnswerOpens]){
  const item=(snapshot.answers?.items||[]).find(i=>i.module_key===key);if(!item)continue;
  const url=[...moduleActivity.keys()].find(url=>moduleAnswerKey({url})===key);
  if(item.status==='done'&&moduleAnswerPlanReady(item,url)){
   pendingModuleAnswerOpens.delete(key);
   try{await openModuleAnswerFile(item,url)}
   catch(e){if(url)moduleActivityEvent(url,'Besvarelsen kunne ikke åbnes: '+e.message);toast(e.message)}
   if(page==='overview'||page==='homework')render();
  }else if(['error','missing','skipped'].includes(item.status)||(item.status==='done'&&item.completion&&!moduleAnswerPlanReady(item,url))){
   pendingModuleAnswerOpens.delete(key);toast(item.error||'Besvarelsen kræver din opmærksomhed. Se Rapport.');
   if(page==='overview'||page==='homework')render();
  }
 }
}
// Only the latest run's course: older answers kept their steps in progress_log, and the page's own
// events from earlier clicks belong to those runs too.
function currentRunEvents(item,activity){
 const log=item?.progress_log||[],start=log.map(e=>e.stage).lastIndexOf('Besvarelsen er sat i kø');
 const run=start>=0?log.slice(start):log,began=Date.parse(run[0]?.time)||0;
 // The page's fetch steps ("Henter opgave …") come just before the run is queued.
 const local=(activity?.events||[]).filter(e=>!began||(Date.parse(e.time)||0)>=began-10*60000);
 return [...run,...local].sort((a,b)=>(Date.parse(a.time)||0)-(Date.parse(b.time)||0));
}
// Indstillinger → Besvarelser: see, open or delete every saved answer.
let answersSettingsQuery='',answersSettingsOpen=new Set();
function answersSettingsPage(){
 const root=$('#content');if(!root)return;
 const a=snapshot.answers||{};
 const items=(a.items||[]).filter(i=>i.listed);
 const query=answersSettingsQuery.trim().toLocaleLowerCase('da');
 const shown=items.filter(i=>!query||[i.title,i.subject].join(' ').toLocaleLowerCase('da').includes(query));
 const groups=[...new Set(shown.map(i=>i.subject||'Uden fag'))].sort((x,y)=>x.localeCompare(y,'da')).map(subject=>({subject,items:shown.filter(i=>(i.subject||'Uden fag')===subject)}));
 const working=i=>['queued','preparing','running'].includes(i.status);
 const bulk=a.bulk_delete||{},deleting=!!bulk.running;
 const frame=JSON.stringify([bulk,items.map(i=>[i.id,i.status,i.updated]),[...answersSettingsOpen]]),signature=JSON.stringify([frame,query]);
 if(root.dataset.answersSettings===signature&&root.querySelector('.answers-settings'))return;
 const row=i=>{const made=answerMadeText(i).replace(/^Lavet med: /,'');return `<li class="answers-row"><div><strong>${esc(i.title)}</strong><small>${esc(moduleAnswerStatus(i))}${made?' · '+esc(made):''}</small></div><div class="conn-actions"><button type="button" class="btn" data-answers-report="${esc(i.module_key||'')}">Rapport</button><button type="button" class="btn answer-delete" data-answer-delete="${esc(i.id)}">${working(i)?'Stop og slet':'Slet'}</button></div></li>`};
 const results=groups.length?groups.map(g=>`<details class="answers-subject" data-subject="${esc(g.subject)}" ${answersSettingsOpen.has(g.subject)||query?'open':''}><summary><strong>${esc(g.subject)}</strong><span class="conn-pill">${g.items.length}</span>${ico('arrow')}</summary><ol class="answers-list">${g.items.map(row).join('')}</ol></details>`).join(''):`<p class="conn-note answers-empty">${items.length?'Ingen besvarelser matcher søgningen.':'Der er ingen gemte besvarelser.'}</p>`;
 const bindResults=scope=>{
  bindAnswerButtons(scope);
  scope.querySelectorAll('.answers-subject').forEach(d=>d.ontoggle=()=>{d.open?answersSettingsOpen.add(d.dataset.subject):answersSettingsOpen.delete(d.dataset.subject)});
  scope.querySelectorAll('[data-answers-report]').forEach(b=>b.onclick=()=>{const module=(snapshot.data?.modules||[]).find(m=>moduleAnswerKey(m)===b.dataset.answersReport);if(module)showModuleReport(module.url);else toast('Modulet findes ikke længere i skemaet.')});
 };
 // Only the search changed: the list is drawn again, the field is left alone (an accent being typed, a marked word).
 const list=root.querySelector('.answers-settings .answers-results');
 if(list&&root.dataset.answersFrame===frame){root.dataset.answersSettings=signature;list.innerHTML=results;bindResults(list);return}
 root.dataset.answersSettings=signature;root.dataset.answersFrame=frame;
 const scroll=document.scrollingElement?.scrollTop;
 root.innerHTML=`<div class="answers-settings"><h3 class="conn-section">Tidligere besvarelser</h3><div class="conn-group">${connectionRow({icon:ico('file'),name:'Alle besvarelser',tone:items.length?'busy':'off',status:items.length+(items.length===1?' besvarelse':' besvarelser'),
   text:esc(deleting?`Sletter ${bulk.deleted+bulk.skipped} af ${bulk.total} … Du kan bruge appen imens.`:bulk.finished&&bulk.total?`${bulk.deleted} besvarelser blev flyttet til papirkurven${bulk.skipped?', '+bulk.skipped+' kunne ikke slettes':''}.`:'Slettede besvarelser og deres filer flyttes til papirkurven, så de kan gendannes.'),
   actions:`<button type="button" class="btn answer-delete" id="answersDeleteAll" ${items.length&&!deleting?'':'disabled'}>${deleting?'Sletter …':'Slet alle'}</button>`})}
 ${deleting?`<div class="answers-progress" role="progressbar" aria-valuemin="0" aria-valuemax="${bulk.total}" aria-valuenow="${bulk.deleted+bulk.skipped}"><span style="width:${bulk.total?Math.round(100*(bulk.deleted+bulk.skipped)/bulk.total):0}%"></span></div>`:''}
 <div class="answers-find"><input type="search" id="answersSearch" placeholder="Søg efter modul eller fag …" value="${esc(answersSettingsQuery)}" aria-label="Søg i besvarelser"></div>
 <div class="answers-results">${results}</div></div></div>`;
 if(scroll!==undefined)document.scrollingElement.scrollTop=scroll;
 bindResults(root);
 const search=$('#answersSearch');search.oninput=()=>{answersSettingsQuery=search.value;answersSettingsPage()};
 $('#answersDeleteAll').onclick=()=>confirmDeleteAllAnswers(items.length);
}
function confirmDeleteAllAnswers(count){
 showDialog('Slet alle besvarelser?',`<p>Alle ${count} besvarelser og deres Word-, Excel- og PowerPoint-filer flyttes til papirkurven. Besvarelser, der laves lige nu, stoppes og slettes.${snapshot.answers?.automation_plan?.weeks?.length?' Uger, der er valgt under Automatik, starter forfra med det samme. Slå ugen fra, hvis de ikke skal laves igen.':''}</p><p class="small muted">Dine moduler, faste instruktioner og bøger røres ikke.</p><div class="delete-answer-actions"><button class="btn" id="cancelDeleteAll">Annuller</button><button class="btn answer-delete" id="confirmDeleteAll">Slet alle</button></div><p class="delete-answer-error" id="deleteAllStatus" role="status"></p>`);
 $('#detail').classList.add('delete-confirm-dialog');$('#cancelDeleteAll').focus();
 $('#cancelDeleteAll').onclick=()=>$('#detail').close();
 $('#confirmDeleteAll').onclick=async()=>{
  // The deletion runs in the background: close at once, and follow it under Besvarelser and "I gang".
  const b=$('#confirmDeleteAll'),cancel=$('#cancelDeleteAll');b.disabled=true;cancel.disabled=true;
  try{await api('answer-delete-all',{confirm:true},15000);$('#detail').close();toast('Besvarelserne slettes i baggrunden. Du kan bruge appen imens.');await refresh(true)}
  catch(e){$('#deleteAllStatus').textContent=e.message;b.disabled=false;cancel.disabled=false}
 };
}
// "I gang": one button in the top bar while anything works, opening a list of every running and queued answer.
function workOverviewItems(){
 const order={running:0,preparing:1,queued:2};
 return (snapshot.answers?.items||[]).filter(i=>i.status in order).sort((a,b)=>order[a.status]-order[b.status]||String(a.updated).localeCompare(String(b.updated)));
}
// A lesson in the list looks as in the timetable: its timetable entry when known, else the saved lesson.
function workOverviewModule(url,item){
 const event=(timetable?.days||[]).flatMap(day=>day.events||[]).find(entry=>entry.url===url);
 const saved=(snapshot.data?.modules||[]).find(entry=>entry.url===url);
 if(event)return {...saved,...event,homework:event.homework||saved?.homework_text};
 // Outside the week on screen: the saved title starts with its day ("ti 3/11 2. modul - 3I AF • jhan • 5.13 - Kap. 20.4").
 return {...saved,url,title:String(item.title||'').split(' - ').slice(1).join(' - ')||item.title,homework:saved?.homework_text};
}
function workOverviewHtml(){
 const items=workOverviewItems(),bulk=snapshot.answers?.bulk_delete||{};
 const since=t=>{const ms=Date.now()-(Date.parse(t)||Date.now()),min=Math.max(0,Math.round(ms/60000));return min<1?'under et minut':min+' min'};
 const rows=items.map(i=>{
  const run=currentRunEvents(i,null),step=i.status==='queued'?'':run.at(-1)?.stage||'',started=run[0]?.time||i.updated;
  const label=i.status==='queued'?'I kø':'Arbejder';
  const url=i.completion?.url||'',m=workOverviewModule(url,i),text=scheduleEventText(m);
  const when=m.time_text||(m.start&&m.end?m.start+'–'+m.end:String(i.title||'').split(' - ')[0]);
  return `<li class="work-row ${esc(i.status)}"><button type="button" class="schedule-event daily-event subject-${esc(subject(m).toLowerCase())} ${m.changed?'changed':''} work-module" data-work-open="${esc(url)}" data-work-title="${esc(i.title)}" aria-label="Åbn ${esc(i.title)}"><strong class="schedule-module-heading">${esc(text.header)}</strong>${text.topic?`<span class="daily-course schedule-module-topic">${esc(text.topic)}</span>`:''}<small class="work-status"><span class="work-dot" aria-hidden="true"></span>${esc(label)}${i.status==='queued'?'':' · '+esc(since(started))}${step?' · '+esc(moduleStepName(step)):''}</small>${moduleContentBadge(m)}<span class="daily-event-time">${esc(when)}</span></button><span class="work-row-actions"><button type="button" class="btn work-module-stop" data-work-stop="${esc(i.id)}" aria-label="Stop ${esc(i.title)}">Stop</button><button type="button" class="btn work-module-report" data-work-key="${esc(i.module_key||'')}">Rapport</button></span></li>`;
 }).join('');
 return `<div class="work-overview">${bulk.running?`<p class="work-lectio"><span class="work-dot" aria-hidden="true"></span>Sletter besvarelser: ${esc(bulk.deleted+bulk.skipped)} af ${esc(bulk.total)}</p>`:''}${rows?`<ol class="work-list">${rows}</ol>`:bulk.running?'':'<p class="small muted">Der arbejdes ikke på noget lige nu.</p>'}</div>`;
}
// In the timetable the lesson being worked on right now shows the thinking dots of the model writing it; a lesson
// waiting for its turn shows a quiet dot. Only the mark is touched, so the timetable is never drawn again for it.
function paintModuleThinking(){
 document.querySelectorAll('.schedule-event[data-work-module]').forEach(card=>{
  const item=card.dataset.workModule?moduleAnswerItem(card.dataset.workModule):null;
  const state=['running','preparing'].includes(item?.status)?'working':item?.status==='queued'?'queued':'';
  let mark=card.querySelector('.module-thinking');
  card.classList.toggle('module-working',state==='working');card.classList.toggle('module-queued',state==='queued');
  const name=card.getAttribute('aria-label')||'';
  if(!state){if(mark){mark.remove();card.title=name}return}
  const key=state+'|'+(state==='working'?answerModel(item)||'':'');
  if(!mark){mark=document.createElement('span');mark.className='module-thinking';mark.setAttribute('role','status');card.append(mark)}
  if(mark.dataset.key===key)return;
  const label=state==='working'?'Arbejder nu':'I kø';
  mark.dataset.key=key;mark.innerHTML=(state==='working'?thinkDots(answerModel(item)):'<span class="work-dot" aria-hidden="true"></span>')+`<span class="module-thinking-label">${label}</span>`;
  card.title=label+' · '+name;
 });
}
function paintWorkOverview(){
 // In the sidebar, above the profile: the top bar is hidden on the week overview.
 // Only answers and deletions show here; fetching from Lectio runs quietly in the background.
 const host=document.querySelector('.sidebottom');if(!host)return;
 let button=$('#workOverview');
 const items=workOverviewItems(),running=items.filter(i=>i.status!=='queued').length,queued=items.length-running,bulk=snapshot.answers?.bulk_delete||{},busy=items.length||bulk.running;
 if(!button){button=document.createElement('button');button.type='button';button.id='workOverview';button.className='work-pill';host.prepend(button);button.onclick=()=>{showDialog('I gang',workOverviewHtml());$('#detail').dataset.workOverview='1';bindWorkOverview()}}
 button.hidden=!busy;
 const text=running?`${running} arbejder`+(queued?` · ${queued} i kø`:''):queued?`${queued} i kø`:bulk.running?`Sletter ${(bulk.deleted||0)+(bulk.skipped||0)}/${bulk.total||0}`:'';
 if(button.dataset.text!==text){button.dataset.text=text;button.innerHTML=`<span class="work-dot" aria-hidden="true"></span>${esc(text)}`;button.setAttribute('aria-label','I gang: '+text)}
 const dialog=$('#detail');if(dialog?.open&&dialog.dataset.workOverview){const html=workOverviewHtml();if(setHTML($('#detailBody'),html))bindWorkOverview()}
}
// The same view as from the timetable: the lesson's own timetable entry when it is on screen, else the saved lesson.
function openWorkModule(url,title){
 const dialog=$('#detail');delete dialog.dataset.workOverview;delete dialog.dataset.moduleReport;
 const event=(timetable?.days||[]).flatMap(day=>day.events||[]).find(entry=>entry.url===url);
 openScheduleModule(event||(snapshot.data?.modules||[]).find(m=>m.url===url)||{url,title});
}
function bindWorkOverview(){
 $('#detailBody').querySelectorAll('[data-work-open]').forEach(b=>b.onclick=()=>{
  if(b.dataset.workOpen)openWorkModule(b.dataset.workOpen,b.dataset.workTitle);else toast('Modulet findes ikke længere i skemaet.');
 });
 $('#detailBody').querySelectorAll('[data-work-key]').forEach(b=>b.onclick=()=>{
  const module=(snapshot.data?.modules||[]).find(m=>moduleAnswerKey(m)===b.dataset.workKey);
  if(module){delete $('#detail').dataset.workOverview;showModuleReport(module.url)}else toast('Modulet findes ikke længere i skemaet.');
 });
 // Stop ends a queued or running answer at once; "Lav igen" on the lesson starts it again.
 $('#detailBody').querySelectorAll('[data-work-stop]').forEach(b=>b.onclick=async()=>{
  if(b.disabled)return;b.disabled=true;b.textContent='Stopper …';
  try{const result=await api('answer-stop',{id:b.dataset.workStop},15000);toast(result.stopped?'Opgaven er stoppet. Tryk Lav igen på modulet for at starte den igen.':'Opgaven var allerede færdig.');await refresh(true)}
  catch(e){b.disabled=false;b.textContent='Stop';toast(e.message)}
 });
}
// The four things that happen to an answer, in the student's words; the log's own sentences stay under "Vis alle trin".
const MODULE_STEPS=[['read','Læser materialet'],['write','Skriver svaret'],['check','Kontrollerer svaret'],['save','Gemmer filerne']];
function moduleStepOf(stage){
 const text=String(stage||'');
 if(/gemt|Opretter Word/i.test(text))return 'save';
 if(/Kontrollerer svaret|^Retter/i.test(text))return 'check';
 if(/Skriver|Udfylder/i.test(text))return 'write';
 if(/Henter|opgaveopsætning|opgavefiler|Fandt|sat i kø/i.test(text))return 'read';
 return '';
}
function moduleStepName(stage){return (MODULE_STEPS.find(([id])=>id===moduleStepOf(stage))||[,stage])[1]}
function moduleReportSteps(status,events){
 const finished=['done','missing'].includes(status),last=[...events].reverse().map(e=>moduleStepOf(e.stage)).find(Boolean)||'read';
 const at=finished?MODULE_STEPS.length:status==='queued'?-1:MODULE_STEPS.findIndex(([id])=>id===last);
 return MODULE_STEPS.map(([id,label],index)=>({id,label,state:index<at?'done':index===at?'now':'todo'}));
}
function moduleReportHeadline(item,activity){
 if(!item)return activity?.events.at(-1)?.stage||'Der er ikke lavet noget på dette modul endnu.';
 // The same test as the answer's row ("Svar mangler · se rapport"): the report said "Svaret er færdigt" next to it (13.12.2026).
 if(item.status==='done'&&item.completion&&typeof moduleAnswerPlanReady==='function'&&!moduleAnswerPlanReady(item))return 'Svaret er færdigt, men der mangler noget';
 return ({queued:'Venter på sin tur',preparing:'Arbejder på svaret',running:'Arbejder på svaret',done:'Svaret er færdigt',missing:'Svaret er færdigt, men der mangler noget',error:'Svaret blev ikke færdigt',skipped:'Der var ikke noget at besvare',ready:'Svaret er ikke startet'})[item.status]||moduleAnswerStatus(item);
}
function moduleReportHtml(url){
 const item=moduleAnswerItem(url),activity=moduleActivity.get(url),preview=activity?.preview;
 const module=(snapshot.data?.modules||[]).find(m=>m.url===url)||scheduleModuleCache.get(url)?.detail;
 const displayed=moduleDisplayTaskGroups(url),tasks=displayed.map(group=>group.task);
 const pageFiles=[...new Map(displayed.filter(group=>group.pageGroup&&group.localAnswer).map(group=>[group.localAnswer.file_id,{...group.localAnswer,title:group.task.display_title||group.task.title}])).values()];
 const word=item?.word&&!displayed.some(group=>group.pageGroup);
 const events=currentRunEvents(item,activity);
 const time=t=>{const d=new Date(t);return Number.isNaN(d.valueOf())?'':d.toLocaleTimeString('da-DK',{hour:'2-digit',minute:'2-digit'})};
 const problems=[...new Set([...(item?.completion?.problems||[]),item?.error,...(item?.missing||[])].filter(Boolean).map(x=>typeof x==='string'?x:JSON.stringify(x)))];
 const working=['queued','preparing','running'].includes(item?.status);
 const minutes=events.length>1||working?Math.round(((working?Date.now():Date.parse(events.at(-1)?.time))-Date.parse(events[0]?.time))/60000):NaN;
 const spent=Number.isNaN(minutes)||minutes<0?'':minutes<1?'Under et minut':minutes+' min';
 const steps=working?`<ol class="report-steps">${moduleReportSteps(item.status,events).map(step=>`<li class="${step.state}" ${step.state==='now'?'aria-current="step"':''}><span aria-hidden="true">${step.state==='done'?'✓':''}</span>${esc(step.label)}</li>`).join('')}</ol>`:'';
 const states=new Map((item?.completion?.tasks||[]).map(task=>[task.display_title||task.title,task]));
 const chip=task=>{const state=states.get(task.display_title||task.title);if(!state)return '';return state.answer_ready?'<span class="report-chip ok">Svar klar</span>':state.answer_available?'<span class="report-chip ok">Tidligere svar gemt</span>':working?'<span class="report-chip">Undervejs</span>':'<span class="report-chip warn">Svar mangler</span>'};
 const style=item?.module_style_used?.label,facts=[item?.subject&&['Fag',item.subject],style&&['Skrivestil',style],item?.model_used&&['Model',modelDisplayName(item.model_used)],spent&&['Tid',spent]].filter(Boolean);
 const files=word||pageFiles.length||item?.excel_files?.length?`<section><h3>Dine filer</h3><div class="module-report-files">${word?`<button class="btn" data-answer-word="${esc(item.id)}">${wordIcon()} Word</button>`:''}${pageFiles.map(file=>`<button class="btn" data-module-saved-file="${esc(file.file_id)}" data-module-file-url="${esc(url)}">${bookFormatIcon('Word')}${esc(file.title)}</button>`).join('')}${(item?.excel_files||[]).map((f,i)=>`<button class="btn" data-answer-excel="${esc(item.id)}" data-excel-index="${i}">${bookFormatIcon('Excel')}${esc(f.title||'Excel')}</button>`).join('')}</div></section>`:'';
 return `<div class="module-report"><p class="module-report-title">${esc(item?.title||preview?.title||module?.title||'Modulet')}</p><div class="module-report-status">${esc(moduleReportHeadline(item,activity))}</div>${steps}
 ${problems.length?`<section><h3>${esc(item?.shortage?.label||'Det skal du være opmærksom på')}</h3>${item?.shortage?`<p>${esc(item.shortage.hint)}</p>`:''}${problems.map(p=>`<p class="notice">${esc(p)}</p>`).join('')}${item?.shortage?.kind==='material'?`<button type="button" class="btn" data-report-add-material="${esc(url)}" data-subject="${esc(item.subject||'')}" data-title="${esc(item.title||'')}">${ico('file')} Læg materiale ind</button>`:''}</section>`:''}
 ${files}
 ${tasks.length?`<section><h3>Opgaver i modulet</h3>${tasks.map(t=>`<div class="module-report-source"><div class="report-task-head"><strong>${esc(t.display_title||t.title)}</strong>${chip(t)}</div>${t.notice?`<p>${esc(t.notice)}</p>`:''}${t.error?`<p class="notice">${esc(t.error)}</p>`:''}</div>`).join('')}</section>`:''}
 ${fileReportsHtml(item)}
 ${facts.length?`<dl class="report-facts">${facts.map(([label,value])=>`<div><dt>${esc(label)}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>`:''}
 ${events.length?`<details class="report-log"><summary>Vis alle trin</summary><ol>${events.map(e=>`<li><time>${esc(time(e.time))}</time><span>${esc(e.stage)}</span></li>`).join('')}</ol></details>`:''}
 <div class="report-actions"><button type="button" class="btn" data-report-open="${esc(url)}" data-report-title="${esc(item?.title||module?.title||'')}">Åbn modulet</button></div></div>`;
}
// The check report of each saved Word and Excel file, read from the files by the app.
const fileReportCache=new Map();
function loadFileReports(item){
 const key=item.id+'|'+(item.updated||''),cached=fileReportCache.get(item.id);
 if(cached?.key===key)return cached;
 const entry={key,loading:true};fileReportCache.set(item.id,entry);
 api('answer-file-reports',{id:item.id},60000).then(r=>{entry.files=r.files||[]}).catch(e=>{entry.error=e.message}).finally(()=>{entry.loading=false;paintModuleReport()});
 return entry;
}
function fileReportsHtml(item){
 if(!item||!(item.word||item.excel_files?.length||item.task_receipts?.length||['done','missing'].includes(item.status)))return '';
 const entry=loadFileReports(item);
 const marks={ok:'✓',warn:'!',fail:'✕'},labels={ok:'Godkendt',warn:'Se bemærkning',fail:'Kræver handling'};
 const body=entry.loading?'<p class="small muted" role="status">Kontrollerer filerne …</p>':entry.error?`<p class="notice">${esc(entry.error)}</p>`:!entry.files?.length?'<p class="small muted">Der er ingen gemte Word- eller Excel-filer at kontrollere endnu.</p>':entry.files.map(file=>`<article class="file-check-card ${esc(file.state)}"><header>${bookFormatIcon(file.format)}<span class="file-check-name"><strong>${esc(file.title||file.name)}</strong><small>${esc(file.name)}</small></span><span class="file-check-badge ${esc(file.state)}">${labels[file.state]||''}</span></header><ul>${file.checks.map(c=>`<li class="file-check-item ${esc(c.state)}"><span class="file-check-mark" aria-label="${labels[c.state]||''}">${marks[c.state]||''}</span><div><strong>${esc(c.label)}</strong>${c.detail?`<p>${esc(c.detail)}</p>`:''}</div></li>`).join('')}</ul></article>`).join('');
 // Everything approved folds away; a file that needs a look stays open.
 const allGood=!entry.loading&&!entry.error&&entry.files?.length&&entry.files.every(file=>file.state==='ok');
 return `<section class="file-check"><details ${allGood?'':'open'}><summary><h3>Kontrol af filer${allGood?' · alt er godkendt':''}</h3></summary>${body}</details></section>`;
}
function bindModuleReport(){
 const open=$('#detailBody').querySelector('[data-report-open]');
 if(open)open.onclick=()=>openWorkModule(open.dataset.reportOpen,open.dataset.reportTitle);
 const add=$('#detailBody').querySelector('[data-report-add-material]');
 if(add)add.onclick=()=>{ownForModule={url:add.dataset.reportAddMaterial,title:add.dataset.title,subject:add.dataset.subject};ownSubject=add.dataset.subject||null;ownData=null;materialWorkspace='own';$('#detail').close();navigate('favorites')};
}
// What is missing, as a report: each note of the answer under the task it names, with the exercise and what to do.
function missingNoteKind(text){
 const t=String(text).toLowerCase();
 if(/forslag|tilpas|opdigte|skift (?:dem|det|den) ud/.test(t))return 'Tilpas selv';
 if(/udfyld|huller|____|og sæt det ind i besvarelsen/.test(t))return 'Udfyld selv';
 if(/intet svar|ikke besvaret|svar mangler/.test(t))return 'Svar mangler';
 if(/kunne ikke (læses|åbnes|hentes|findes)|ikke læst|ikke fundet|ikke tilgængelig|kræver login|mangler materiale/.test(t))return 'Materiale mangler';
 if(/lytte|høre|se (den|videoen|klippet|filmen)|\blyt\b|\bhør\b/.test(t))return 'Se eller hør selv';
 if(/kontroll|tjek|usikker|ikke afgøres/.test(t))return 'Tjek selv';
 return 'Mangler';
}
function missingReportGroups(notes,titles){
 const key=x=>String(x||'').normalize('NFC').toLowerCase().replace(/^opgaver?\s*[:–-]\s*/,'').replace(/[^\p{L}\p{N}]+/gu,' ').trim();
 const tasks=titles.map(title=>({title,key:key(title),items:[]})),general={title:'Hele modulet',key:'',items:[]};
 for(const raw of [...new Set(notes.filter(Boolean).map(String))]){
  const colon=raw.indexOf(':',raw.toLowerCase().startsWith('opgave:')?8:0),head=colon>0&&colon<140?raw.slice(0,colon):'',whole=key(raw),headKey=key(head);
  // The task named before the colon wins; otherwise the task whose whole title stands in the note. The longest title first.
  const named=key(head.replace(/,?\s*(?:opgave|øvelse|spørgsmål|ejercicio|exercise|task)\s+\d.*$/i,''));
  const sorted=[...tasks].filter(t=>t.key).sort((a,b)=>b.key.length-a.key.length);
  const group=sorted.find(t=>headKey&&headKey.startsWith(t.key))||sorted.find(t=>headKey&&headKey.includes(t.key))||sorted.find(t=>whole.includes(t.key))||sorted.find(t=>named.length>=6&&t.key.includes(named))
   // "Opgave 18.1: …" names the task by its number alone: the one task whose title begins with that number.
   ||(headKey&&/\d/.test(headKey)&&tasks.filter(t=>t.key.startsWith(headKey.replace(/\s+(?:spørgsmål|opgave|øvelse)\s+\d.*$/,'')+' ')).length===1?tasks.find(t=>t.key.startsWith(headKey.replace(/\s+(?:spørgsmål|opgave|øvelse)\s+\d.*$/,'')+' ')):null)||general;
  // A note that opens with its task's whole title ("Opgave 18.4: Mælkeforbruget i en familie, opgave 2: …") is shown
  // without it, since it stands under that title; the exercise is read from what follows.
  const words=group===general?[]:String(group.title).normalize('NFC').replace(/^opgaver?\s*[:–-]\s*/i,'').match(/[\p{L}\p{N}]+/gu)||[];
  const lead=words.length?raw.normalize('NFC').match(new RegExp('^\\P{L}*(?:opgaver?\\s*[:–-]\\s*)?'+words.map(w=>w.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('[^\\p{L}\\p{N}]+')+'[!?.]*[\\s,:;–-]*','iu')):null;
  const after=lead?raw.normalize('NFC').slice(lead[0].length):'',afterColon=after.indexOf(':'),afterHead=afterColon>0&&afterColon<60?after.slice(0,afterColon):'';
  const unit=/(?:opgave|øvelse|spørgsmål|ejercicio|exercise|task)\s+\d+(?:\.\d+)*\s*[a-zæøå]?\b/i;
  const part=(lead?(afterHead.match(unit)||after.match(/^(?:opgave|øvelse|spørgsmål)\s+\d+(?:\.\d+)*(?:\s*[a-zæøå]\b)?(?:\s*(?:,|og|-|–|til)\s*\d+)*/i)||['']):head.match(unit)||raw.match(/(?:opgave|øvelse|spørgsmål)\s+\d+(?:\.\d+)*(?:\s*[a-zæøå]\b)?(?:\s*(?:,|og|-|–|til)\s*\d+)*/i)||[''])[0];
  let text=lead&&after?(afterHead&&afterHead.match(unit)?after.slice(afterColon+1).trim():after):head&&group!==general&&headKey.startsWith(group.key)?raw.slice(colon+1).trim():raw;
  text=text.charAt(0).toUpperCase()+text.slice(1);
  group.items.push({where:part?part.charAt(0).toUpperCase()+part.slice(1).toLowerCase():'',kind:missingNoteKind(raw),text});
 }
 // A module with one task: a note that names no other task is about that task ("Opgaven: …").
 if(tasks.length===1&&general.items.length){tasks[0].items.push(...general.items);general.items=[]}
 return [...tasks,general];
}
// A programme on MitCFU that waits for login is told once: the answer's own note says what to look for in it, so the
// reader's "…: Log ind på mitcfu …" is left out beside it.
function missingNotes(item){
 const notes=[...(item?.completion?.problems||[]),item?.error,...(item?.missing||[])].filter(Boolean).map(x=>typeof x==='string'?x:JSON.stringify(x));
 return notes.filter(note=>{
  const film=note.match(/^(.+?)(?: \(afsnit \d+\))?: Log ind på mitcfu for at læse udsendelsen\.$/)?.[1].toLowerCase();
  return !film||!notes.some(other=>other!==note&&other.toLowerCase().includes(film)&&!other.endsWith('Log ind på mitcfu for at læse udsendelsen.'));
 });
}
// Whether the list of gaps has something for this task: a note under its own title. A note that belongs to no task
// ("Hele modulet") is shown once, in the module's own report and at the end of the list, never as a button on every card.
function taskHasMissing(url,task){
 const tasks=moduleDisplayTaskGroups(url).map(g=>g.task).filter(t=>t.display_title||t.title),full=t=>t.display_title||t.title;
 const groups=missingReportGroups(missingNotes(moduleAnswerItem(url)),[...new Set(tasks.map(full))]);
 return groups.some(g=>g.items.length&&g.title===full(task));
}
function missingReportHtml(url,first=''){
 const item=moduleAnswerItem(url),tasks=moduleDisplayTaskGroups(url).map(g=>g.task).filter(t=>t.display_title||t.title);
 // Notes are matched by the full task title; each group is shown under the card's short heading.
 const full=t=>t.display_title||t.title,headings=new Map(tasks.map(t=>[full(t),linkLabel(t.card_title)||full(t)]));
 const notes=missingNotes(item);
 const all=missingReportGroups(notes,[...new Set(tasks.map(full))]).sort((a,b)=>(b.title===first)-(a.title===first));
 const total=all.reduce((n,g)=>n+g.items.length,0);
 // One gap per line: where, what (its first sentence; the rest small below), and what kind of gap.
 const line=(i,g)=>{const [lead,...rest]=String(i.text).replace(/^(?:opgaven|the task|la tarea)\s*:\s*(?=\S)/i,'').replace(/^./,c=>c.toUpperCase()).split(/(?<=[.!?])\s+(?=[\p{Lu}»"(])/u);return `<li><span class="missing-where">${esc(i.where||(g.title==='Hele modulet'?'Modulet':'Hele opgaven'))}</span><span class="missing-text">${esc(lead)}${rest.length?`<small>${esc(rest.join(' '))}</small>`:''}</span><span class="missing-kind">${esc(i.kind)}</span></li>`};
 const section=g=>`<section class="missing-group"><h3><span>${esc(headings.get(g.title)||g.title)}</span><span class="report-chip ${g.items.length?'warn':'ok'}">${g.items.length?g.items.length+(g.items.length===1?' mangel':' mangler'):'Intet mangler'}</span></h3>${g.items.length?`<ol class="missing-list">${g.items.map(i=>line(i,g)).join('')}</ol>`:''}</section>`;
 return `<div class="module-report missing-report"><p class="module-report-title">${esc(item?.title||'Modulet')}</p><div class="module-report-status">${total?total+' ting mangler i modulet, ordnet under den opgave, de hører til.':'Appen har ikke noteret konkrete mangler. Lav opgaven igen, hvis filen stadig står som ufærdig.'}</div>${all.filter(g=>g.items.length||g.title!=='Hele modulet').map(section).join('')}</div>`;
}
function showMissingReport(url,first=''){showDialog('Det mangler',missingReportHtml(url,first));$('#detail').classList.add('module-report-dialog');if(typeof filmLoginOffer==='function')filmLoginOffer(url,$('#detailBody .missing-report'))}
function showModuleReport(url){showDialog('Rapport',moduleReportHtml(url));$('#detail').classList.add('module-report-dialog');$('#detail').dataset.moduleReport=url;bindModuleReport()}
function paintModuleReport(){
 const dialog=$('#detail');if(!dialog?.open||!dialog.dataset.moduleReport)return;
 const html=moduleReportHtml(dialog.dataset.moduleReport),scroll=dialog.scrollTop;if(!setHTML($('#detailBody'),html))return;
 bindAnswerButtons($('#detailBody'));bindModuleReport();dialog.scrollTop=scroll;
}
function confirmDeleteAnswer(id){
 const item=(snapshot.answers?.items||[]).find(i=>i.id===id);if(!item){toast('Besvarelsen findes ikke længere.');return}
 const busy=['queued','preparing','running'].includes(item.status);
 showDialog(busy?'Stop og slet besvarelsen?':'Slet besvarelsen?',`<p class="delete-answer-title">${esc(item.title)}</p>${busy?'<p class="small muted">Arbejdet stoppes med det samme, og appen laver ikke svaret igen af sig selv.</p>':''}<div class="delete-answer-actions"><button class="btn" id="cancelDeleteAnswer">Annuller</button><button class="btn answer-delete" id="confirmDeleteAnswer">${busy?'Stop og slet':'Slet'}</button></div><p class="delete-answer-error" id="deleteAnswerStatus" role="status"></p>`);
 $('#detail').classList.add('delete-confirm-dialog');$('#cancelDeleteAnswer').focus();
 $('#cancelDeleteAnswer').onclick=()=>$('#detail').close();
 $('#confirmDeleteAnswer').onclick=async()=>{
  const b=$('#confirmDeleteAnswer'),cancel=$('#cancelDeleteAnswer');b.disabled=true;cancel.disabled=true;
  try{await api('answer-delete',{id});$('#detail').close();await refresh(true);toast('Besvarelsen er flyttet til papirkurven')}
  catch(e){$('#deleteAnswerStatus').textContent=e.message;b.disabled=false;cancel.disabled=false}
 };
}
async function moduleWork(url,mode,progress,previewJob,options={}){
 const start=()=>api('lectio-module-work-start',{url,mode,preview_job:previewJob,...options},15000);
 let job=await start(),restarted=false;
 const deadline=Date.now()+(options.full?615000:195000);
 while(job.status==='running'){
  if(progress)progress(job.stage);
  if(Date.now()>deadline)throw Error('Hentningen tager længere tid end forventet. Prøv igen for at se status.');
  await new Promise(resolve=>setTimeout(resolve,900));
  try{job=await api('lectio-module-work-status',{job:job.job},15000)}
  catch(error){
   // The app restarted while a preview ran: its job is gone, so look the tasks up once more.
   if(mode!=='preview'||restarted)throw error;
   restarted=true;await serverBack();job=await start();
  }
 }
 if(job.status==='error')throw Error(job.error);
 return job;
}
async function startModuleAnswer(url,previewJob){
 const key=moduleAnswerKey({url});if(moduleActionPending.has(key))return;
 if(!snapshot.ai?.connected){toast('Forbind AI under Forbindelser først.');if($('#detail')?.open)$('#detail').close();navigate('connections');return}
 moduleActionPending.set(key,true);if($('#detail').open&&openModuleView?.module.url!==url)$('#detail').close();if(page==='overview'||page==='homework')render();paintModuleTasks();
 try{await moduleWork(url,'answer',stage=>moduleActivityEvent(url,stage),previewJob);await refresh(true);toast('Besvarelsen er startet. Se Rapport for forløbet.');return true}
 catch(e){moduleActivityEvent(url,e.message);toast(e.message);return false}finally{moduleActionPending.delete(key);if(page==='overview'||page==='homework')render();paintModuleTasks()}
}
async function previewModuleTask(url){
 showDialog('Opgave og opsætning','<p id="taskPreviewProgress" role="status">Henter opgaven …</p>');
 const marker=$('#taskPreviewProgress');
 try{
  const job=await moduleWork(url,'preview',stage=>{if(marker.isConnected)marker.textContent=stage});
  if(!marker.isConnected||!$('#detail').open)return;
  const r=job.result,style=r.writing_style||{},examples=style.examples||[],worksheetExcel=r.subject==='Virksomhedsøkonomi'&&(r.excel_files||[]).some(f=>f.source_file&&!f.error),existing=(snapshot.answers?.items||[]).find(i=>i.module_key===moduleAnswerKey({url})&&i.answer);
  const textBlock=(label,text)=>moduleHasText(text)?modulePanel(label,moduleReadableText(text)):'';
  const displayTasks=r.page_groups?.length?r.page_groups:r.tasks;
  const taskText=t=>`${t.error?`<p class="notice">${esc(t.error)}</p>`:''}<div class="readtext">${esc((t.text||'').startsWith(t.title+'\n')?(t.text||'').slice(t.title.length).trimStart():(t.text||''))}</div>${t.notice?`<details class="module-resource-excerpt"><summary>Kilde og kontrol</summary><p class="small muted">${esc(t.notice)}</p></details>`:''}`;
  const taskCards=displayTasks.map(t=>modulePanel(t.display_title||t.title,t.page_group?(t.tasks||t.group_tasks||[]).map(member=>`<section><h4>${esc(member.section_title||member.exercise_title||member.display_title||member.title)}</h4>${taskText(member)}</section>`).join(''):taskText(t))).join('');
  const setup=modulePanel('Din opgaveopsætning',`<details class="module-resource-excerpt"><summary>Se opsætning og instruktioner</summary>${moduleReadableText(r.task_layout||(r.default_layout||[]).join('\n'))}${textBlock('Fast instruktion',style.instruction)}${examples.map(e=>textBlock(e.title||'Tidligere opgave',[e.feedback,e.takeaways].filter(Boolean).join('\n'))).join('')}${(style.feedback_notes||[]).map(e=>textBlock(e.title,[e.feedback,e.takeaways].filter(Boolean).join('\n'))).join('')}</details><button class="btn" id="taskEditInstruction">Rediger opgaveopsætning</button>`);
  const excel=(r.excel_files||[]).length?modulePanel('Excel-filer til opgaverne',(r.excel_files||[]).map(f=>`<article class="module-resource"><div class="module-resource-top"><h4>${esc(f.title)}</h4>${f.source_file?`<button class="btn" data-book="${esc(f.source_file)}">Åbn Excel</button>`:''}</div>${f.error?`<p class="notice">${esc(f.error)}</p>`:''}<details class="module-resource-excerpt"><summary>Se indhold og kilde</summary><p class="small muted">${esc(f.notice||'')}</p><div class="readtext">${esc(f.text||'')}</div></details></article>`).join('')):'';
  const context=`<aside class="task-module-context"><div class="context-eyebrow">FRA LECTIO</div><h3>Modulets indhold</h3><p class="small muted">Sammenlign lærerens besked med opgaverne til højre.</p>${moduleHasText(r.note)?`<section><h4>Lærerens besked</h4>${moduleReadableText(r.note)}</section>`:''}${moduleHasText(r.homework_text)?`<section><h4>Lektier og henvisninger</h4>${moduleReadableText(r.homework_text)}</section>`:''}${!moduleHasText(r.note)&&!moduleHasText(r.homework_text)?'<p class="muted">Ingen besked eller lektietekst på modulet.</p>':''}<section><h4>Hentet fra bøgerne</h4><ul>${displayTasks.map(t=>`<li>${esc(t.display_title||t.title)}${t.error?' · kræver kontrol':''}</li>`).join('')||'<li>Ingen opgaver fundet</li>'}</ul></section></aside>`;
  const materials=moduleReadingContent({url,note:'',homework_text:'',other_text:r.other_text,links:r.materials||[]});
  showDialog('Modulets opgaver',`<div class="module-overview-meta"><span class="module-time">${esc(r.subject)}</span><span class="small muted">${esc(r.title)}</span></div><div class="module-organized task-comparison">${context}<div class="module-reading"><div class="context-eyebrow">HENTET OPGAVETEKST</div>${taskCards||modulePanel('Opgaven','<p>Se lærerens besked og materialer nedenfor.</p>')}${excel}${materials}${setup}</div><aside class="module-work"><h3>Opgave og besvarelse</h3><div class="module-answer-bar"><button class="btn" id="taskWorksheetWord" ${!r.tasks.length||r.tasks.some(t=>t.error)?'disabled':''}>${worksheetExcel?bookFormatIcon('Excel'):wordIcon()} Åbn opgaver${worksheetExcel?' i Excel':' i Word'}</button><button class="btn primary" id="taskPreviewGenerate">${existing?'Se besvarelsen':'Lav hele besvarelsen'}</button><p class="small muted">${r.task_layout?'Bruger fagets gemte opgaveopsætning.':'Ingen personlig opgaveopsætning gemt til faget. Standardopsætningen bruges.'}</p>${!r.tasks.length?'<p class="notice">Opgavearket kræver et sikkert match til modulets konkrete opgaver. Materialet kan ses nedenfor.</p>':r.tasks.some(t=>t.error)?'<p class="notice">Afklar de markerede opgaver, før opgavearket kan laves.</p>':''}</div></aside></div>`);
  $('#taskWorksheetWord').onclick=async()=>{const b=$('#taskWorksheetWord');b.disabled=true;try{const result=await api('lectio-module-worksheet',{job:job.job},120000);toast('Opgaverne åbnes i '+(result.formats||['Word']).join(' og '))}catch(e){toast(e.message)}finally{b.disabled=false}};
  if(existing){$('#taskPreviewGenerate').dataset.answerView=existing.id;bindAnswerButtons($('#detailBody'))}else $('#taskPreviewGenerate').onclick=()=>startModuleAnswer(url,job.job);
  $('#taskEditInstruction').onclick=()=>{$('#detail').close();instructionSubject=r.subject;instructionPanel='layout';navigate('instructions')};
 }catch(e){if(marker.isConnected)marker.innerHTML=`<span class="notice">${esc(e.message)}</span><br><button class="btn" id="taskPreviewRetry">Prøv igen</button>`;if($('#taskPreviewRetry'))$('#taskPreviewRetry').onclick=()=>previewModuleTask(url)}
}
// Content readers (a file's Indhold, a book section) can fill the screen with one button; Esc or the button leaves.
function makeFullscreenable(host){
 if(!host||host.querySelector(':scope > .fullscreen-toggle'))return;
 host.classList.add('fullscreen-host');
 const button=document.createElement('button');button.type='button';button.className='fullscreen-toggle';
 const paint=()=>{const on=document.fullscreenElement===host||host.classList.contains('is-pseudo-fullscreen');button.innerHTML=ico(on?'shrink':'expand');button.title=on?'Afslut fuld skærm':'Vis i fuld skærm';button.setAttribute('aria-label',button.title)};
 button.onclick=async event=>{
  event.stopPropagation();
  if(document.fullscreenElement===host){await document.exitFullscreen().catch(()=>{});return}
  if(host.classList.contains('is-pseudo-fullscreen')){host.classList.remove('is-pseudo-fullscreen');paint();return}
  // The app's own window allows real fullscreen; a browser that refuses it gets a window-filling view.
  try{await host.requestFullscreen()}catch{host.classList.add('is-pseudo-fullscreen');paint()}
 };
 host._paintFullscreen=paint;paint();host.prepend(button);
}
if(typeof document!=='undefined'&&document.addEventListener){
 document.addEventListener('fullscreenchange',()=>document.querySelectorAll('.fullscreen-host').forEach(host=>host._paintFullscreen?.()));
 document.addEventListener('keydown',event=>{if(event.key!=='Escape')return;const open=document.querySelector('.is-pseudo-fullscreen');if(open){event.preventDefault();event.stopPropagation();open.classList.remove('is-pseudo-fullscreen');open._paintFullscreen?.()}},true);
}
function bindAnswerButtons(root){
 if(typeof makeFullscreenable==='function')root.querySelectorAll?.('.module-excerpt-body').forEach(makeFullscreenable);
 if(typeof bindMaterialActions==='function')bindMaterialActions(root);
 bindModuleSections(root);
 root.querySelectorAll('[data-module-saved-file]').forEach(b=>b.onclick=async()=>{if(b.disabled)return;
  // A Word file is shown inside the app, page by page as in Word; other files open in their program.
  if((b.dataset.moduleFileFormat==='Word'||/\.docx?$/i.test(b.dataset.moduleFileName||''))&&typeof showDocumentPreview==='function'){showDocumentPreview(b.dataset.moduleFileUrl,b.dataset.moduleSavedFile,(b.querySelector('.module-task-file-copy strong')||b).textContent.trim());return}
  // An Excel file is shown inside the app too, as its sheet; "Åbn i Excel" in that window opens the file itself.
  if(!/\.xls$/i.test(b.dataset.moduleFileName||'')&&(b.dataset.moduleFileFormat==='Excel'||/\.xlsx$/i.test(b.dataset.moduleFileName||''))&&typeof showSpreadsheetPreview==='function'){const file={url:b.dataset.moduleFileUrl,file_id:b.dataset.moduleSavedFile};showSpreadsheetPreview((b.querySelector('.module-task-file-copy strong')||b).textContent.trim(),{preview:['module-file-preview',file],open:['module-chat-open-file',file]});return}
  b.disabled=true;try{await api('module-chat-open-file',{url:b.dataset.moduleFileUrl,file_id:b.dataset.moduleSavedFile})}catch(e){const activity=moduleActivity.get(b.dataset.moduleFileUrl);if(activity){delete activity.savedFiles;delete activity.savedTime}if(openModuleView?.module.url===b.dataset.moduleFileUrl)openModuleView.tasksSignature='';paintModuleTasks();toast(e.message)}finally{b.disabled=false}});
 root.querySelectorAll('[data-module-reference]').forEach(b=>b.onclick=()=>openLectioModule({url:b.dataset.moduleReference,title:b.dataset.moduleReferenceTitle}));
 root.querySelectorAll('[data-module-worksheet]').forEach(b=>b.onclick=()=>openModuleWorksheet(b.dataset.moduleWorksheet,b.dataset.moduleTask||''));
 root.querySelectorAll('[data-module-task-retry]').forEach(b=>b.onclick=()=>{if(page==='assignments'&&assignmentDetail?.url===b.dataset.moduleTaskRetry)moduleTaskPreview(b.dataset.moduleTaskRetry,{force:true}).catch(e=>toast(e.message));else if(openModuleView)loadOpenModuleTasks(openModuleView,scheduleModuleCache.get(openModuleView.module.url)?.detail||openModuleView.module,{force:true})});
 root.querySelectorAll('[data-module-answer-open]').forEach(b=>b.onclick=()=>openModuleAnswer(b.dataset.moduleAnswerOpen,b.dataset.moduleTask||''));
 root.querySelectorAll('[data-module-report]').forEach(b=>b.onclick=()=>showModuleReport(b.dataset.moduleReport));
 root.querySelectorAll('[data-module-missing]').forEach(b=>b.onclick=()=>showMissingReport(b.dataset.moduleMissing,b.dataset.moduleTaskTitle||''));
 root.querySelectorAll('[data-module-task-make]').forEach(b=>b.onclick=()=>'moduleTaskWish' in b.dataset?askRemakeWish(b.dataset.moduleTaskMake,b.dataset.moduleTask||''):makeModuleTask(b.dataset.moduleTaskMake,b.dataset.moduleTask||''));
 root.querySelectorAll('[data-present-format]').forEach(b=>b.onclick=async()=>{
  if(b.classList.contains('active'))return;
  const {presentFormat:format,presentTask:task,presentUrl:url}=b.dataset,activity=moduleActivity.get(url),item=moduleAnswerItem(url);
  // The switch answers at once: both files are remembered, and the server only has to record the choice.
  const choose=value=>{for(const list of [activity?.preview?.tasks,activity?.savedFiles?.tasks,item?.completion?.tasks,item?.task_sources,item?.task_receipts?.map(r=>r.task)])for(const t of list||[])if(JSON.stringify([t.source_file||'',t.title||''])===task)t.presentation_format=value;paintModuleTasks()};
  const before=format==='powerpoint'?'word':'powerpoint';
  choose(format);
  try{
   const reply=await api('module-presentation-format',{url,task,format});
   if(reply.making&&item){item.presentation_jobs={...item.presentation_jobs,[task]:{status:'running'}};paintModuleTasks()}
   // Only the list of saved files is read again; nothing is made.
   if(activity?.savedPromise)await activity.savedPromise.catch(()=>{});
   await savedModuleFiles(url,{fresh:true});
   refresh(true).catch(()=>{});
  }catch(e){choose(before);toast(e.message)}
 });
 root.querySelectorAll('[data-module-preview]').forEach(b=>b.onclick=()=>previewModuleTask(b.dataset.modulePreview));
 root.querySelectorAll('[data-module-generate]').forEach(b=>b.onclick=()=>startModuleAnswer(b.dataset.moduleGenerate));
 const items=snapshot.answers?.items||[];
 const labels={ready:'Klar',queued:'I kø',preparing:'Finder materiale',running:'Skriver svar',done:'Færdig',missing:'Mangler materiale',error:'Prøv igen'};
 root.querySelectorAll('[data-answer-delete]').forEach(b=>b.onclick=()=>confirmDeleteAnswer(b.dataset.answerDelete));
 root.querySelectorAll('[data-answer-excel]').forEach(b=>b.onclick=()=>action('answer-excel-open',{id:b.dataset.answerExcel,index:Number(b.dataset.excelIndex)}));
 root.querySelectorAll('[data-answer-files]').forEach(b=>b.onclick=()=>{const i=items.find(i=>i.id===b.dataset.answerFiles);showDialog('Filer til besvarelsen',answerFileCards(i))});
 root.querySelectorAll('[data-answer-word]').forEach(b=>b.onclick=()=>showAnswerDocument(b.dataset.answerWord,(items.find(i=>i.id===b.dataset.answerWord)||{}).title));
 root.querySelectorAll('[data-answer-view]').forEach(b=>b.onclick=async()=>{let i=items.find(i=>i.id===b.dataset.answerView);if(!i){toast('Besvarelsen findes ikke længere.');return}showDialog(i.title,'<p id="pairedAnswerLoading" role="status">Samler opgaver og svar …</p>');const marker=$('#pairedAnswerLoading');let taskData={tasks:[]};try{taskData=await api('answer-task-layout',{id:i.id})}catch(e){taskData.error=e.message}if(!marker.isConnected||!$('#detail').open)return;showDialog(i.title,`<div class="module-overview-meta"><span class="module-time">${esc(labels[i.status]||i.status)}</span><span class="small muted">AI-genereret besvarelse</span></div><div class="module-organized"><div class="module-reading">${i.error?modulePanel('Kræver din opmærksomhed',`<p class="notice">${esc(i.error)}</p>`):''}${taskData.error?modulePanel('Opgavegrundlag',`<p class="notice">${esc(taskData.error)}</p>`):''}${taskData.document_html||answerSections(i.answer,taskData.tasks)}${taskData.document_html?'':modulePanel('Word og Excel',answerFileCards(i))}</div><aside class="module-work"><h3>Din besvarelse</h3><div class="module-answer-bar">${i.word?`<button class="btn" data-answer-word="${esc(i.id)}">${wordIcon()} Åbn i Word</button>`:''}</div></aside></div>`)});

}
let timetable=null,timetableBusy=false,timetableError='',timetableAttempt=0,timetablePending=false,timetableRequest=null,timetableForcePending=false;
const timetableFetched=new Map();
async function loadSchedule({force=false}={}){
 const requested=dateKey(selectedDate),week=scheduleWeekKey(selectedDate);
 if(timetableBusy){timetablePending=true;timetableForcePending||=force;return timetableRequest}
 if(!force&&timetableFetched.has(week)){warmScheduleModules();if(typeof fetchViewedWeek==='function')fetchViewedWeek();return}
 timetableBusy=true;timetableError='';timetableAttempt=Date.now();
 if(page==='overview')render();
 timetableRequest=(async()=>{
  try{const result=await api('lectio-schedule',{date:requested,fetch:true},60000);
   const days=new Map((timetable?.days||[]).filter(d=>scheduleWeekKey(new Date(d.date+'T12:00:00'))!==week).map(d=>[d.date,d]));
   result.days.forEach(d=>days.set(d.date,d));
   timetable={...result,days:[...days.values()].sort((a,b)=>a.date.localeCompare(b.date))};
   timetableError=result.error||'';
   if(!result.needs_refresh&&result.available!==false&&result.days.some(day=>scheduleWeekKey(new Date(day.date+'T12:00:00'))===week))timetableFetched.set(week,Date.now());
   else timetableFetched.delete(week);
  }catch(e){timetableError=e.message}
  finally{
   timetableBusy=false;if(page==='overview')render();
   if(timetablePending||requested!==dateKey(selectedDate)){
    const nextForce=timetableForcePending;timetablePending=false;timetableForcePending=false;await loadSchedule({force:nextForce});
   }else{warmScheduleModules();if(typeof fetchViewedWeek==='function')fetchViewedWeek()}
  }
 })();
 return timetableRequest;
}
function selectScheduleDate(date){hideModuleHover();selectedDate=new Date(date);syncWeekAutomation();startDayAutomation();render();loadSchedule()}
function weekNumber(date){let d=new Date(Date.UTC(date.getFullYear(),date.getMonth(),date.getDate()));d.setUTCDate(d.getUTCDate()+4-(d.getUTCDay()||7));return Math.ceil((((d-new Date(Date.UTC(d.getUTCFullYear(),0,1)))/86400000)+1)/7)}
function timeMinutes(s){if(String(s||'').trim()==='24:00')return 1440;const match=String(s||'').trim().match(/^([01]?\d|2[0-3])[:.]([0-5]\d)$/);return match?Number(match[1])*60+Number(match[2]):NaN}
function hasScheduleTime(m){return Number.isFinite(timeMinutes(m.start))&&Number.isFinite(timeMinutes(m.end))&&timeMinutes(m.end)>timeMinutes(m.start)}
function scheduleTimePosition(time,start,end){return ((typeof time==='number'?time:timeMinutes(time))-start)/(end-start)*100}
// "8:10 - 9:20" as Lectio writes a module's period, from the timetable's own slot times.
function scheduleSlotTime(slot){const short=t=>String(t||'').trim().replace(/^0(\d)/,'$1');return `${short(slot.start)} - ${short(slot.end)}`}
// Modules outside the school's periods (e.g. an evening theatre trip) get their own time row, only around that module.
function scheduleExtraRows(slots,events){
 const inSlot=m=>slots.some(s=>timeMinutes(m.start)<timeMinutes(s.end)&&timeMinutes(m.end)>timeMinutes(s.start));
 const spans=events.filter(m=>hasScheduleTime(m)&&!inSlot(m)).map(m=>({start:timeMinutes(m.start),end:timeMinutes(m.end)})).sort((a,b)=>a.start-b.start),rows=[];
 for(const span of spans){const last=rows[rows.length-1];if(last&&span.start<=last.end)last.end=Math.max(last.end,span.end);else rows.push({...span})}
 const clock=n=>`${Math.floor(n/60)}:${String(n%60).padStart(2,'0')}`;
 return rows.map(r=>({start:clock(r.start),end:clock(r.end),extra:true}));
}
function scheduleTimeStyle(item,start,end){
 // Keep the actual time boundaries; visual spacing belongs inside the card.
 return `top:${scheduleTimePosition(item.start,start,end)}%;bottom:${100-scheduleTimePosition(item.end,start,end)}%;height:auto`;
}

// Hover and opening use saved content until an explicit refresh.
const scheduleModuleCache=new Map(),scheduleModulePending=new Map();
let openModuleView=null,scheduleModuleGeneration=0;
// The open lesson is read first from Lectio and checked often while it stays open and visible.
let sentModuleFocus='';
function sendModuleFocus(){
 if(typeof NOTCH_EMBED!=='undefined'&&NOTCH_EMBED)return;
 const url=!document.hidden&&$('#detail')?.open&&openModuleView?.module?.url||'';
 if(!url&&!sentModuleFocus)return;
 sentModuleFocus=url;api('module-focus',{url}).catch(()=>{});
}
setInterval(sendModuleFocus,30000);
document.addEventListener('visibilitychange',sendModuleFocus);
$('#detail')?.addEventListener('close',()=>setTimeout(sendModuleFocus,0));
// The schedule catches up once, when the module that covered it closes.
$('#detail')?.addEventListener('close',()=>{if(refresh.overviewBehindDialog){refresh.overviewBehindDialog=false;if(page==='overview')render()}});
let moduleHoverTimer=null,moduleHoverCloseTimer=null,moduleHoverTarget=null,moduleHoverSequence=0,moduleHoverRenderPending=false;
function hideModuleHover(){clearTimeout(moduleHoverTimer);clearTimeout(moduleHoverCloseTimer);moduleHoverSequence++;if(moduleHoverTarget)moduleHoverTarget.removeAttribute('aria-describedby');moduleHoverTarget=null;document.getElementById('moduleHoverPreview')?.remove();if(moduleHoverRenderPending){moduleHoverRenderPending=false;setTimeout(()=>{if(page==='overview'&&!moduleHoverTarget)render();else if(page==='overview')moduleHoverRenderPending=true},0)}}
async function scheduleModuleDetail(m,{fresh=false}={}){
 if(m.activity_type==='Eksamen'||!String(m.url||'').includes('/aktivitet/'))return {...m,note:'',homework_text:'',other_text:'Se oplysningerne om aktiviteten på Lectio.',links:[]};
 if(!fresh){
  const cached=scheduleModuleCache.get(m.url)?.detail||savedModuleDetail(m);
  if(cached&&cached.book_source_revision===snapshot.book_source?.revision)return cached;
 }
 if(scheduleModulePending.has(m.url))return scheduleModulePending.get(m.url);
 const generation=scheduleModuleGeneration;
 const request=api('lectio-schedule-module',{url:m.url,...(fresh?{refresh:true}:{})}).then(detail=>{if(generation===scheduleModuleGeneration)scheduleModuleCache.set(m.url,{detail,time:Date.now()});return detail}).finally(()=>{if(scheduleModulePending.get(m.url)===request)scheduleModulePending.delete(m.url)});
 scheduleModulePending.set(m.url,request);return request;
}
function positionModuleHover(anchor,popup){
 const scale=(parseFloat(window.getComputedStyle?.(document.documentElement)?.fontSize)||16)/16;
 const r=anchor.getBoundingClientRect(),margin=12*scale,width=Math.min(360*scale,window.innerWidth-2*margin);
 popup.style.width=width+'px';popup.style.maxHeight=Math.min(420*scale,window.innerHeight-2*margin)+'px';
 const h=popup.offsetHeight,gap=10*scale;
 // Beside the lesson, right or left. A lesson as wide as the window (the Dag view) has room on neither side: the preview
 // goes under it (or over it) from its own left edge, instead of over the side menu (13.12.2026).
 let left,top=r.top;
 if(r.right+gap+width<=window.innerWidth-margin)left=r.right+gap;
 else if(r.left-gap-width>=margin)left=r.left-gap-width;
 else{left=r.left+16*scale;top=r.bottom+gap+h<=window.innerHeight-margin?r.bottom+gap:Math.max(margin,r.top-gap-h)}
 popup.style.left=Math.max(margin,Math.min(left,window.innerWidth-width-margin))+'px';
 popup.style.top=Math.max(margin,Math.min(top,window.innerHeight-h-margin))+'px';
}
function moduleHoverContent(m,detail){
 const section=(title,text)=>text?.trim()?`<section><h4>${title}</h4><div>${esc(text)}</div></section>`:'';
 const links=detail.links||[],has=detail.note?.trim()||detail.homework_text?.trim()||detail.other_text?.trim()||links.length;
 return `<strong class="module-hover-title">${esc(m.title)}</strong><p class="module-hover-time">${esc(m.time_text||m.start+'–'+m.end)}</p>${section('Lærerens note',detail.teacher_texts?.note??detail.note)}${section('Lektier',detail.teacher_texts?.homework_text??detail.homework_text)}${section('Øvrigt indhold',detail.teacher_texts?.other_text??detail.other_text)}${links.length?`<section><h4>Materialer</h4><ul>${links.map(l=>`<li>${esc(l.title||'Materiale')}</li>`).join('')}</ul></section>`:''}${has?'':'<p class="muted">Ingen noter, lektier eller materialer på modulet.</p>'}<p class="module-hover-hint">Klik på modulet for at åbne det.</p>`;
}
function savedModuleDetail(m){
 // A state patch replaces the list. Index it once and preserve the first match for Lectio URL aliases.
 const modules=snapshot.data?.modules,cache=savedModuleDetail.cache??=new WeakMap();
 let index=cache.get(modules);
 if(modules&&index?.length!==modules.length){
  const lessons=new Map();
  for(const entry of modules){
   const key=moduleAnswerKey(entry);
   if(!lessons.has(key))lessons.set(key,entry);
  }
  index={length:modules.length,lessons};cache.set(modules,index);
 }
 const saved=m.url?index?.lessons.get(moduleAnswerKey(m)):modules?.find(x=>x.url===m.url||moduleAnswerKey(x)===moduleAnswerKey(m));
 if(saved)return saved;
 return ['note','homework_text','other_text'].some(k=>typeof m[k]==='string'&&m[k].trim())?m:null;
}
const preparedMaterials=new Map();
let preparingWeek=null,preparingWeekKey='';
function preparedMaterial(action,moduleUrl,url){
 const key=JSON.stringify([action,moduleUrl,url]);
 if(preparedMaterials.has(key))return preparedMaterials.get(key);
 const request=api(action,{module_url:moduleUrl,url},300000).catch(error=>{preparedMaterials.delete(key);throw error});
 preparedMaterials.set(key,request);return request;
}
function warmScheduleModules(){
 if(typeof NOTCH_EMBED!=='undefined'&&NOTCH_EMBED)return;
 if(appBootstrapping||demo||!snapshot.state.connected)return;
 const today=new Date(),week=scheduleWeekKey(today);
 if(preparingWeek)return preparingWeek;
 if(preparingWeekKey===week)return;
 preparedMaterials.clear();
 preparingWeekKey=week;
 preparingWeek=(async()=>{
  const schedule=await api('lectio-schedule',{date:dateKey(today),prepare:true});
  const current=()=>scheduleWeekKey(new Date())===week;
 const events=new Map((schedule.days||[]).filter(d=>scheduleWeekKey(new Date(d.date+'T12:00:00'))===week).flatMap(d=>d.events||[]).filter(m=>m.url&&!m.cancelled&&!isStudySupportModule(m)&&String(m.url).includes('/aktivitet/')).map(m=>[m.url,m]));
  // Saved chapters can prepare immediately, without waiting for slide rendering.
  for(const m of events.values()){
   if(!current())break;
   const saved=scheduleModuleCache.get(m.url)?.detail||savedModuleDetail(m);
   if(saved)queueModuleBookSummaries(saved,current);
  }
  for(const m of events.values()){
   if(!current())break;
   try{
    const detail=await api('lectio-schedule-module',{url:m.url,prepare:true});
    if(!current())break;
    scheduleModuleCache.set(m.url,{detail,time:Date.now()});
    queueModuleBookSummaries(detail,current);
    for(const link of detail.links||[]){
     if(!current())break;
     try{
      if(isPowerPointMaterial(link))await preparedMaterial('lectio-material-slides',m.url,link.url);
      else if(isImageMaterial(link))await preparedMaterial('lectio-material-preview',m.url,link.url);
     }catch{} // Opening a failed material remains an explicit retry.
    }
    if(current())await loadOpenModuleTasks({module:m},detail);
   }catch{} // One unavailable module must not stop the rest of the week.
  }
  // Study cafés and other offers are only read, so their note is there on hover; nothing is prepared for them.
  const offers=new Map((schedule.days||[]).filter(d=>scheduleWeekKey(new Date(d.date+'T12:00:00'))===week).flatMap(d=>d.events||[]).filter(m=>m.url&&!m.cancelled&&isStudySupportModule(m)&&String(m.url).includes('/aktivitet/')).map(m=>[m.url,m]));
  for(const m of offers.values()){
   if(!current())break;
   try{const detail=await api('lectio-schedule-module',{url:m.url,prepare:true});if(current())scheduleModuleCache.set(m.url,{detail,time:Date.now()})}
   catch{}
  }
 })().catch(()=>{preparingWeekKey=''}).finally(()=>{preparingWeek=null;if(scheduleWeekKey(new Date())!==week)warmScheduleModules()});
 return preparingWeek;
}
setInterval(()=>{if(preparingWeekKey!==scheduleWeekKey(new Date()))warmScheduleModules()},30000);
// The week the student goes to (or opens a lesson in) is fetched from Lectio once in the background, so its
// lessons are up to date when opened. This week is kept fresh by warmScheduleModules; leaving the week stops it.
const viewedWeeksFetched=new Set();let viewedWeekFetching=null;
function fetchViewedWeek(date=selectedDate){
 if(appBootstrapping||demo||!snapshot.state.connected||!timetable)return;
 const week=scheduleWeekKey(date);
 if(week===scheduleWeekKey(new Date())||viewedWeeksFetched.has(week)||viewedWeekFetching)return;
 const lessons=[...new Map((timetable.days||[]).filter(day=>scheduleWeekKey(new Date(day.date+'T12:00:00'))===week).flatMap(day=>day.events||[])
  .filter(m=>m.url&&!m.cancelled&&String(m.url).includes('/aktivitet/')).map(m=>[m.url,m])).values()]
  .sort((a,b)=>isStudySupportModule(a)-isStudySupportModule(b));  // Study cafés and other offers are read too, after the lessons.
 if(!lessons.length)return;
 viewedWeeksFetched.add(week);
 const viewing=()=>scheduleWeekKey(selectedDate)===week;
 viewedWeekFetching=(async()=>{
  for(const m of lessons){
   if(!viewing()){viewedWeeksFetched.delete(week);break}
   try{const detail=await api('lectio-schedule-module',{url:m.url,week_view:true},120000);scheduleModuleCache.set(m.url,{detail,time:Date.now()})}
   catch{} // One unavailable lesson must not stop the rest of the week.
  }
 })().finally(()=>{viewedWeekFetching=null;if(scheduleWeekKey(selectedDate)!==week)fetchViewedWeek()});
}

function bindModuleHover(button,m){
 button.removeAttribute('title');button.querySelectorAll('[title]').forEach(el=>el.removeAttribute('title'));
 function begin(event){
  if(event?.pointerType==='touch')return;
  if(moduleHoverTarget===button){clearTimeout(moduleHoverCloseTimer);return}
  hideModuleHover();moduleHoverTarget=button;const sequence=moduleHoverSequence;
  const request=scheduleModuleDetail(m);request.catch(()=>{});
  moduleHoverTimer=setTimeout(async()=>{
   if(moduleHoverTarget!==button||!button.isConnected)return;
   const popup=document.createElement('div');popup.id='moduleHoverPreview';popup.className='module-hover-preview';popup.setAttribute('role','tooltip');
   const cached=scheduleModuleCache.get(m.url),saved=cached?.detail||savedModuleDetail(m);
   popup.innerHTML=saved?moduleHoverContent(m,saved):`<strong class="module-hover-title">${esc(m.title)}</strong><p class="muted">Henter indhold …</p>`;
   document.body.appendChild(popup);button.setAttribute('aria-describedby',popup.id);positionModuleHover(button,popup);
   popup.onpointerenter=()=>clearTimeout(moduleHoverCloseTimer);popup.onpointerleave=leave;
   try{
    let detail;
    try{detail=await request}
    // A lesson not fetched yet is read from Lectio for the preview, instead of asking for the update button.
    catch(e){if(!/ikke hentet endnu/i.test(e.message)||snapshot.state?.connected===false)throw e;detail=await scheduleModuleDetail(m,{fresh:true})}
    if(sequence!==moduleHoverSequence||moduleHoverTarget!==button||!button.isConnected)return;popup.innerHTML=moduleHoverContent(m,detail);positionModuleHover(button,popup)}
   catch(e){if(sequence!==moduleHoverSequence||moduleHoverTarget!==button)return;if(!saved)popup.innerHTML=`<strong class="module-hover-title">${esc(m.title)}</strong><p class="muted">${esc(e.message||'Indholdet kunne ikke hentes. Klik for at prøve igen.')}</p>`;positionModuleHover(button,popup)}
  },event?.type==='focus'?0:100);
 }
 function leave(){clearTimeout(moduleHoverTimer);moduleHoverCloseTimer=setTimeout(hideModuleHover,120)}
 button.addEventListener('pointerenter',begin);button.addEventListener('pointerleave',leave);
 button.addEventListener('focus',begin);button.addEventListener('blur',leave);button.addEventListener('click',hideModuleHover);
}

document.addEventListener('keydown',e=>{if(e.key==='Escape')hideModuleHover()});
document.addEventListener('scroll',e=>{if(moduleHoverTarget&&!document.getElementById('moduleHoverPreview')?.contains(e.target))hideModuleHover()},{capture:true,passive:true});
window.addEventListener('resize',hideModuleHover);


function isImageMaterial(l){return !!l.preview_image||/\.(?:png|jpe?g|webp|gif|tiff?)(?:$|[?\s])/i.test((l.title||'')+' '+(l.url||''))}
function moduleImageMarkup(l,moduleUrl){return `<figure class="module-image" data-image-url="${esc(l.url)}" data-module-url="${esc(moduleUrl)}"><figcaption>${esc(l.title||'Billede')}</figcaption><div class="module-image-status">Henter billede …</div></figure>`}

function showImageViewer(source){
 // A picture still loading has no size to fit yet (the zoom said "Infinity %"): it opens when it has arrived.
 if(source&&!source.naturalWidth&&!source.complete&&source.addEventListener){source.addEventListener('load',()=>showImageViewer(source),{once:true});return}
 if(!source?.naturalWidth||!source?.naturalHeight)return;
 let viewer=document.getElementById('imageViewer');
 if(!viewer){viewer=document.createElement('dialog');viewer.id='imageViewer';viewer.setAttribute('aria-label','Stort billede');viewer.innerHTML=`<header class="image-viewer-toolbar"><h3 id="imageViewerTitle"></h3><div class="actions"><button class="btn" id="imageZoomOut" aria-label="Zoom ud">−</button><span class="image-viewer-scale" id="imageZoomScale"></span><button class="btn" id="imageZoomIn" aria-label="Zoom ind">+</button><button class="btn" id="imageZoomFit">Tilpas</button><button class="iconbtn" id="imageViewerClose" aria-label="Luk billede">${ico('close')}</button></div></header><div class="image-viewer-stage"><div class="image-viewer-canvas"><img id="imageViewerImage" alt=""></div></div>`;document.body.appendChild(viewer);viewer.onclick=e=>{if(e.target===viewer){const r=viewer.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)viewer.close()}};viewer.addEventListener('close',()=>{$('#imageViewerImage').removeAttribute('src')})}
 const image=$('#imageViewerImage'),stage=viewer.querySelector('.image-viewer-stage'),canvas=viewer.querySelector('.image-viewer-canvas');let scale=1,fitted=true;const width=source.naturalWidth,height=source.naturalHeight;
 canvas.replaceChildren(image);
 const slideFrame=source._slideData?createPresentationSlideCanvas(image,source._readingSubject||''):null;
 if(slideFrame){canvas.replaceChildren(slideFrame);paintPresentationTextLayer(slideFrame,source._slideData)}
 $('#imageViewerTitle').textContent=source.alt||'Billede';image.alt=source.alt;image.src=source.src;
 function paint(){const w=Math.max(1,width*scale),h=Math.max(1,height*scale);image.style.width=w+'px';if(slideFrame){slideFrame.style.width=w+'px';slideFrame.style.height=h+'px'}$('#imageZoomScale').textContent=Math.round(scale*100)+' %';image.style.cursor=slideFrame?'default':fitted?'zoom-in':'zoom-out'}
 function fit(){fitted=true;scale=Math.min((stage.clientWidth-32)/width,(stage.clientHeight-32)/height);paint();stage.scrollTop=0;stage.scrollLeft=0}
 function zoom(factor){fitted=false;const old=scale;scale=Math.min(4,Math.max(.1,scale*factor));const x=stage.scrollLeft+stage.clientWidth/2,y=stage.scrollTop+stage.clientHeight/2;paint();stage.scrollLeft=x*scale/old-stage.clientWidth/2;stage.scrollTop=y*scale/old-stage.clientHeight/2}
 $('#imageZoomOut').onclick=()=>zoom(1/1.25);$('#imageZoomIn').onclick=()=>zoom(1.25);$('#imageZoomFit').onclick=fit;$('#imageViewerClose').onclick=()=>viewer.close();image.onclick=slideFrame?null:()=>{if(fitted){fitted=false;scale=Math.max(1,scale*1.5);paint()}else fit()};
 if(!viewer.open)viewer.showModal();fit();
 const resize=()=>{if(viewer.open&&fitted)fit()};window.addEventListener('resize',resize);viewer.addEventListener('close',()=>window.removeEventListener('resize',resize),{once:true});
}

function bindModuleImages(root){
 if(!root||!root.querySelector('[data-image-url]'))return;
 const observer=new IntersectionObserver(entries=>{for(const entry of entries){if(!entry.isIntersecting)continue;observer.unobserve(entry.target);load(entry.target)}},{rootMargin:'200px'});
 async function load(figure){if(!figure.isConnected)return;try{const r=await preparedMaterial('lectio-material-preview',figure.dataset.moduleUrl,figure.dataset.imageUrl);if(!figure.isConnected)return;const img=document.createElement('img');img.alt=figure.querySelector('figcaption').textContent;img.src=r.image;img.onclick=()=>showImageViewer(img);img.tabIndex=0;img.setAttribute('role','button');img.setAttribute('aria-label','Se '+img.alt+' i stor størrelse');img.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();showImageViewer(img)}};img.onload=()=>{figure.querySelector('.module-image-status')?.remove()};img.onerror=()=>{figure.querySelector('.module-image-status').textContent='Billedet kunne ikke vises.'};figure.appendChild(img);const hint=document.createElement('p');hint.className='small muted';hint.textContent='Klik på billedet for at se det større.';figure.appendChild(hint)}catch(e){if(!figure.isConnected)return;figure.querySelector('.module-image-status').textContent=e.message;const retry=document.createElement('button');retry.className='btn';retry.textContent='Prøv igen';retry.onclick=()=>{retry.remove();load(figure)};figure.appendChild(retry)}}
 root.querySelectorAll('[data-image-url]').forEach(figure=>observer.observe(figure));
 const closer=()=>observer.disconnect();if(root.id==='detailBody')$('#detail').addEventListener('close',closer,{once:true});
}


function moduleReadableText(text){
 const lines=String(text||'').split('\n'),parts=[];let bullets=[],kind='',start=1;
 const flush=()=>{if(bullets.length){parts.push('<'+kind+' class="module-bullets"'+(kind==='ol'?` start="${start}"`:'')+'>'+bullets.map(t=>'<li>'+esc(t)+'</li>').join('')+'</'+kind+'>');bullets=[]}kind=''};
 for(const line of lines){const t=line.trim();if(!t){flush();continue}if(/^[-_=*–—~]{3,}$/.test(t)){flush();parts.push('<hr class="module-document-rule">');continue}const numbered=t.match(/^(\d+)[.)]\s+(.+)$/),bullet=t.match(/^[-•]\s*(.+)$/),next=numbered?'ol':bullet?'ul':'';if(next){if(kind!==next||(numbered&&Number(numbered[1])!==start+bullets.length)){flush();start=numbered?Number(numbered[1]):1}kind=next;bullets.push(numbered?numbered[2]:bullet[1])}else{flush();parts.push('<p>'+esc(t)+'</p>')}}flush();return parts.join('');
}
function moduleHasText(text){return !!String(text||'').trim()&&!/^(intet indhold\.?|ingen note(?: på (?:dette )?modulet?)?\.?|ingen lektier\.?)$/i.test(String(text).trim())}
// title and kind (classes) are escaped here; body and actions are HTML.
function modulePanel(title,body,kind='',actions=''){return `<section class="module-panel ${esc(kind)}"><header class="module-panel-heading"><h3>${esc(title)}</h3>${actions}</header><div class="module-panel-body">${body}</div></section>`}
function parseModuleGroups(value){
 const lines=String(value||'').split('\n'),groups=[],consumed=new Set();
 const line=value=>value.normalize('NFC').trim().replaceAll('**','').replace(/^#{1,6}\s+/,'').trim();
 const header=/^(?:gruppe|group|grupo)\s+(\d+|[a-z])\s*(?::\s*|[–—-]\s+)?(.*)$/i;
 const label=/^(?:grupper|gruppeinddeling|gruppeliste|groups|grupos)\s*:?$/i;
 const notName=/^(?:opgaver?|spørgsmål|materialer|lektier|plan|besvar|forklar|diskuter|diskutér|arbejd|læs|find|undersøg|vurder|vurdér|analyse|fremlæggelse|tasks?|questions?|explain|answer|read|discuss|responde|explica)\b/i;
 const connectors=new Set(['af','de','del','der','den','van','von','da','do','dos','la','le','el','y']);
 const name=value=>{
  const clean=line(value).replace(/^(?:[-–•*]\s*|\d+[.)]\s+)/,'').trim(),words=clean.split(/\s+/);
  if(!clean||clean.length>140||words.length>14||header.test(clean)||label.test(clean)||notName.test(clean))return '';
  return words.every(word=>/\p{L}/u.test(word)&&/^[\p{L}\p{M}–’'.-]+$/u.test(word)&&(connectors.has(word.toLocaleLowerCase('da'))||/^\p{Lu}/u.test(word)||/^[dDlL][’']\p{Lu}/u.test(word)))?clean:'';
 };
 for(let i=0;i<lines.length;){
  const match=line(lines[i]).match(header);if(!match){i++;continue}
  const members=[],memberLines=[],tail=match[2].trim(),inline=tail.split(/\s*[;,]\s*/).map(name),inlineNames=inline.length>=2&&inline.every(Boolean);
  if(inlineNames)members.push(...inline);
  let end=i+1;
  while(end<lines.length){if(!lines[end].trim()){end++;continue}const member=name(lines[end]);if(!member)break;members.push(member);memberLines.push(end);end++}
  if(!members.length){i++;continue}
  groups.push({title:'Gruppe '+match[1],identifier:match[1],members,...(tail&&!inlineNames?{topic:tail}:{})});
  consumed.add(i);for(const index of memberLines)consumed.add(index);
  let previous=i-1;while(previous>=0&&!lines[previous].trim())previous--;
  if(previous>=0&&label.test(line(lines[previous])))consumed.add(previous);
  i=end;
 }
 return {groups,line_indexes:[...consumed].sort((a,b)=>a-b),text:lines.filter((_,index)=>!consumed.has(index)).join('\n').trim()};
}
function moduleGroupName(value){
 return String(value||'').normalize('NFC').replace(/,\s*\d+[a-zæøå]+\s*$/i,'').replace(/\s+/g,' ').trim().toLocaleLowerCase('da');
}
function matchModuleGroup(groups,profile={},lectioName=''){
 // A verified full Lectio name wins over a nickname in the local profile.
 const identity=moduleGroupName(lectioName||profile.full_name||profile.name),people=groups.flatMap((group,index)=>group.members.map(member=>({index,member,name:moduleGroupName(member)})));
 if(!identity)return {status:'missing'};
 let matches=people.filter(person=>person.name===identity);
 if(!matches.length&&!identity.includes(' '))matches=people.filter(person=>person.name.split(' ')[0]===identity);
 if(matches.length!==1)return {status:matches.length?'ambiguous':'missing'};
 return {status:'matched',index:matches[0].index,member:matches[0].member};
}
function moduleGroupContent(m){
 const texts={},groups=[],seen=new Set();
 // The server's teacher_texts are the lesson's texts without link titles and Lectio's placeholders (module_text.py).
 for(const field of ['note','homework_text','other_text']){
  const parsed=parseModuleGroups(typeof m.teacher_texts?.[field]==='string'?m.teacher_texts[field]:m[field]);texts[field]=parsed.text;
  for(const group of parsed.groups){const id=JSON.stringify([moduleGroupName(group.title),group.topic||'',group.members.map(moduleGroupName)]);if(seen.has(id))continue;seen.add(id);groups.push({...group,key:JSON.stringify(['student-group',m.url||'',id])})}
 }
 const state=typeof snapshot==='undefined'?{}:snapshot,match=matchModuleGroup(groups,state.profile,state.state?.lectio_name);
 return {texts,groups,match};
}
function moduleGroupsMarkup(content){
 if(!content.groups.length)return '';
 const ordered=content.groups.map((group,index)=>({group,index})).sort((a,b)=>Number(b.index===content.match.index)-Number(a.index===content.match.index));
 const cards=ordered.map(({group,index})=>{
  const own=content.match.index===index;
  return `<details open class="module-student-group${own?' module-own-group':''}" data-module-section="${esc(group.key)}" data-student-group${own?' data-own-group="true"':''}><summary class="module-group-summary"><span class="module-group-title">${esc(group.title)}</span>${own?'<span class="module-own-group-label">Din gruppe</span>':''}${moduleSectionPrompt()}</summary>${group.topic?`<p class="module-group-topic">${esc(group.topic)}</p>`:''}<ul class="module-group-members">${group.members.map(member=>`<li${own&&member===content.match.member?' class="module-group-self"':''}>${esc(member)}</li>`).join('')}</ul></details>`;
 }).join('');
 return modulePanel('Grupper',`<div class="module-group-grid">${cards}</div>`,'module-groups module-is-collapsed'+(content.match.status==='matched'?' module-has-own-group':''),`<button type="button" class="btn module-own-group-button" data-show-own-group data-group-match="${esc(content.match.status)}">${ico('person')}Min gruppe</button>`);
}
function bindModuleGroups(root){
 root.querySelectorAll('[data-show-own-group]').forEach(button=>button.onclick=()=>{
  const panel=button.closest('.module-groups'),group=panel.querySelector('[data-own-group="true"]');
  if(!group){toast(button.dataset.groupMatch==='ambiguous'?'Flere elever matcher dit navn. Skriv dit fulde navn under Min profil.':'Dit navn blev ikke fundet i grupperne. Kontrollér navnet under Min profil.');return}
  group.open=true;moduleSectionsOpen.set(group.dataset.moduleSection,true);
  group.querySelector('summary').focus({preventScroll:true});
  group.scrollIntoView({block:'center',behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});
 });
}
function isLocalBookLink(link){
 try{const host=new URL(link.url).hostname;return BOOK_HOST.test(host)||(snapshot.library?.books||[]).some(b=>{try{return new URL(b.url).hostname===host}catch{return false}})}catch{return false}
}
// Boglinks og hjemmesider shows what the teacher put on the Lectio page, and the links a document on it sends the
// student to ("Read the following article: https://…" in a worksheet, reference_role "material"). A word in a
// text that merely is a hyperlink stays with its document, and the same link is listed once. Exercises on one
// book page differ by their #anchor ("Opgave 26.11"–"26.14") and all stay.
// A link the teacher put in a PowerPoint (a book chapter, Statistikbanken) is shown with the lesson's own links.
function fromPresentation(link){return (link.origin_materials||[]).some(origin=>/\.pptx?$/i.test(String(origin.title||'').trim()))}
function fromDocument(link){return link.reference_role==='material'&&!link.error&&(link.origin_materials||[]).some(origin=>/\.(?:docx?|pdf)$/i.test(String(origin.title||'').trim()))}
function moduleOwnWebLinks(links){
 // One page, however its address is written: "…/index.php?id=227&L=0#c795" is "…/?id=227#c795".
 const plain=url=>String(url||'').replace(/\/index\.php(?=[?#]|$)/,'/').replace(/([?&])L=0(?:&|(?=#|$))/,(all,lead)=>all.endsWith('&')?lead:'').replace(/\?(?=#|$)/,'');
 const page=link=>link.url?plain(link.url):link.title;
 const own=links.filter(link=>link.direct_module_link||!(link.origin_materials||[]).length||fromPresentation(link)||fromDocument(link));
 // The same page under the same name is one link, also when one address points into the page ("?id=138#c352")
 // and the other at the page itself ("?id=138"): "Chapter 1: Old Major's Speech" is shown once.
 const named=link=>plain(link.url).split('#')[0]+'|'+String(link.title||'').split(' | ')[0].normalize('NFC').replace(/["'’‘“”´`]/g,"'").replace(/\s+/g,' ').trim().toLocaleLowerCase();
 const seen=new Set();
 return own.filter(link=>{const keys=[page(link),...(link.url&&link.title?[named(link)]:[])];if(keys.some(key=>seen.has(key)))return false;keys.forEach(key=>seen.add(key));return true});
}
function moduleMaterialLinks(m){
 const text=[m.note,m.homework_text,m.other_text].filter(Boolean).join('\n'),normalize=value=>String(value||'').normalize('NFC').trim().replace(/\s+/g,' ').toLocaleLowerCase(),labels=new Set(text.split('\n').map(normalize));
 return (m.links||[]).filter(link=>!link.origin_materials?.length||link.direct_module_link||link.reference_role==='material'||(link.url&&text.includes(link.url))||(link.title&&labels.has(normalize(link.title)))||(!link.reference_role&&isLocalBookLink(link)));
}
// "Arbejde med kildesæt": the lesson continues work handed out in an earlier lesson.
function earlierReferencePanel(m){
 let ref=m.earlier_reference;if(!ref?.module?.url)return '';
 const live=typeof moduleAnswerItem==='function'?moduleAnswerItem(ref.module.url):null;
 if(!ref.answer&&live)ref={...ref,answer:{id:live.id,status:live.status}};
 const when=ref.module.module_date?new Date(ref.module.module_date+'T12:00'):null;
 const day=when?when.toLocaleDateString('da-DK',{weekday:'long',day:'numeric',month:'long'}):'',short=when?when.toLocaleDateString('da-DK',{day:'numeric',month:'numeric'}):'';
 // "on 28/10 5. modul - 3I Hi • jkan • 5.13" → "5. modul · 3I Hi".
 const parts=String(ref.module.title||'').match(/(\d+\.\s*modul)\s*-\s*([^•]+)/),lesson=parts?parts[1]+' · '+parts[2].trim():ref.module.title;
 const format=d=>{const ext=String(d.source_file||d.title||'').split('.').pop().toLowerCase();return ext==='pdf'?'PDF':['doc','docx'].includes(ext)?'Word':['xls','xlsx'].includes(ext)?'Excel':['ppt','pptx'].includes(ext)?'PowerPoint':'Fil'};
 const docs=(ref.documents||[]).map(d=>`<button type="button" class="earlier-ref-file" ${moduleMaterialTarget(ref.module.url,d,materialDisplayTitle(d,format(d)))} aria-label="Åbn ${esc(d.title)}"><span class="earlier-ref-logo">${bookFormatIcon(format(d))}</span><span class="earlier-ref-name"><strong>${esc(String(d.title||'').replace(/\.(?:pdf|docx?|xlsx?|pptx?)$/i,''))}</strong></span><span class="earlier-ref-format">${esc(format(d))}</span>${''}</button>`).join('');
 // One row for the earlier lesson, the teacher's wording, its materials, and the answer from then.
 const tile=when?`<span class="earlier-ref-tile" aria-hidden="true"><small>${esc(when.toLocaleDateString('da-DK',{month:'short'}).replace('.',''))}</small><strong>${when.getDate()}</strong></span>`:`<span class="earlier-ref-tile" aria-hidden="true">${ico('calendar')}</span>`;
 const lessonRow=`<div class="earlier-ref-lesson-row">${tile}<span class="earlier-ref-when"><strong>${esc(day?day[0].toLocaleUpperCase('da')+day.slice(1):ref.module.title)}</strong><small>${esc(lesson)}</small></span><button type="button" class="btn" data-earlier-open="${esc(ref.module.url)}" data-earlier-title="${esc(ref.module.title)}">Åbn modulet ${ico('arrow')}</button></div>`;
 const answer=ref.answer?.status==='done'?`<div class="earlier-ref-answer"><span class="earlier-ref-logo">${wordIcon()}</span><span class="earlier-ref-name"><strong>Din besvarelse fra dengang</strong><small>Færdig · kan bruges som udgangspunkt</small></span><button type="button" class="btn primary" data-earlier-answer="${esc(ref.answer.id)}" data-earlier-module="${esc(ref.module.url)}">Åbn</button></div>`:`<p class="earlier-ref-note">${ico('file')}Det tidligere modul har endnu ingen færdig besvarelse.</p>`;
 return modulePanel('Fortsætter tidligere arbejde',`<div class="earlier-ref"><p class="earlier-ref-lead"><span class="earlier-ref-quote">»${esc(ref.phrase)}«</span>Læreren henviser til materialet fra en tidligere lektion.</p>${lessonRow}${docs?`<section class="earlier-ref-group"><h4>Materialer fra dengang <span>${(ref.documents||[]).length}</span></h4><div class="earlier-ref-files">${docs}</div></section>`:''}${answer}</div>`,'module-earlier-reference');
}
// Lectio prints a bare "Afsnit" above a lesson's files; on its own the word says nothing and is left out,
// so a section with nothing else is not shown at all.
function withoutLectioPlaceholders(text){return String(text||'').split('\n').filter(line=>!/^\s*(?:afsnit|section)\s*:?\s*$/i.test(line)).join('\n')}
function moduleReadingContent(m,taskSection='',infoSection='',chapterBelow=false){
 const links=moduleMaterialLinks(m),groupContent=moduleGroupContent(m),texts=groupContent.texts;let out='';
 const note=withoutLectioPlaceholders(texts.note);
 if(moduleHasText(note))out+=modulePanel('Lærerens besked',moduleReadableText(note),'module-note');
 out+=earlierReferencePanel(m);
 for(const [section,title,text] of [['homework','Lektier og forberedelse',texts.homework_text],['other','Øvrigt indhold',texts.other_text]]){
  const sectionLinks=links.filter(l=>(l.section||'other')===section);
  const names=new Set(sectionLinks.map(l=>String(l.title||'').trim()));
  const cleaned=withoutLectioPlaceholders(String(text||'').split('\n').filter(line=>!names.has(line.trim())).join('\n'));
  const images=sectionLinks.filter(isImageMaterial);
  if(moduleHasText(cleaned)||images.length)out+=modulePanel(title,(moduleHasText(cleaned)?moduleReadableText(cleaned):'')+images.map(l=>moduleImageMarkup(l,m.url)).join(''),'module-preparation');
 }
 out+=moduleGroupsMarkup(groupContent)+taskSection;
 const materialLinks=links.filter(l=>!isImageMaterial(l));
 const groups=[['Dokumenter',materialLinks.filter(l=>!l.generated_book_source&&isFileMaterial(l))],['Boglinks og hjemmesider',(typeof moduleOwnWebLinks==='function'?moduleOwnWebLinks:links=>links)(materialLinks.filter(l=>!l.generated_book_source&&!isFileMaterial(l)))],['Fra dine bøger',materialLinks.filter(l=>l.generated_book_source)]];
 for(const [name,items] of groups){if(!items.length)continue;
  const body=`<div class="module-resources">${items.map(l=>{
   if(!isTestMaterial(l)&&isExamFile(l))return moduleMaterialCard(m,l);
   if(isTestMaterial(l)||isExamMaterial(l))return moduleTestCard(m,l);
   const ext=((l.source_file||l.title||'')+' '+(l.url||'')).toLowerCase(),bookLink=isLocalBookLink(l),error=moduleVisibleMaterialMessage(l.error);
   const referenceOrigin=typeof moduleReferenceOrigin==='function'?moduleReferenceOrigin(l):'';
   const type=/\.xlsx?\b/.test(ext)?'Excel':isWordMaterial(l)?'Word':/\.pdf\b/.test(ext)?'PDF':/\.pptx?\b/.test(ext)?'PowerPoint':l.generated_book_source?'Bogafsnit':isFileMaterial(l)?'Fil':bookLink?'Boglink':'Hjemmeside';
   if(!l.generated_book_source&&isFileMaterial(l)){const card=moduleMaterialCard(m,l);if(card)return card}
   if(!bookLink&&!l.generated_book_source&&safeUrl(l.url)!=='#')return typeof moduleWebsiteCard==='function'?moduleWebsiteCard(m,l,error):`<article class="module-resource module-link-resource"><button type="button" class="module-task-file" data-material-url="${esc(l.url)}" data-module-url="${esc(m.url)}" aria-label="Åbn ${esc(l.title||'Hjemmeside')}">${moduleWebsiteIcon(l)}<span class="module-task-file-copy"><strong>${esc(l.title||'Hjemmeside')}</strong></span></button>${error?`<p class="notice">${esc(error)}</p>`:''}${moduleMaterialExcerpt(l,m.url)}</article>`;
   // A book card only when there is something to show: read book text, or the saved book page of an
   // interactive exercise. A page that gave neither is a plain link that opens the book page itself.
   if(bookLink&&!l.generated_book_source&&safeUrl(l.url)!=='#'&&!String(l.text||'').trim()&&!l.book_view&&typeof moduleWebsiteCard==='function')return moduleWebsiteCard(m,l,error).replace(/<\/article>$/,referenceOrigin+'</article>');
   const {reading,toggle}=moduleBookReading(m,l,bookLink);
   const actions=`${safeUrl(l.url)!=='#'&&(!l.source_file||bookLink||isPowerPointMaterial(l))?`<button class="btn ${bookLink?'module-book-open':''}" data-material-url="${esc(l.url)}" ${isPowerPointMaterial(l)?'data-material-slides="true"':''} data-module-url="${esc(m.url)}">${bookLink?moduleBookLogo(l)+' <span data-material-open-label>Åbn</span>':materialOpenLabel(l)}</button>`:''}${l.source_file&&!bookLink&&!isPowerPointMaterial(l)?`<button class="btn" data-book="${esc(l.source_file)}">${isWordMaterial(l)?wordIcon():ico('book')} ${isWordMaterial(l)?'Åbn Word':'Åbn dokument'}</button>`:''}`;
   const heading=toggle||`<div><span class="module-resource-type">${esc(type)}</span><h4>${esc(linkLabel(l.title)||'Materiale')}</h4></div>`;
   return `<article class="module-resource ${toggle?'module-book-resource':''}"><div class="module-resource-top">${heading}${toggle?'':`<div class="module-resource-actions">${actions}</div>`}</div>${referenceOrigin}${error?`<p class="notice">${esc(error)}</p>`:''}${reading}${!reading?moduleMaterialExcerpt(l,m.url):''}</article>`;
  }).join('')}</div>`;
  const panel=modulePanel(name,body,'module-materials'+(name==='Boglinks og hjemmesider'?' module-book-links':name==='Dokumenter'?' module-documents':''));
  // No task from the teacher: the lesson's documents are the work, so they come before "Opgaver".
  if(name==='Dokumenter'&&taskSection&&taskSection.includes('module-no-tasks')){const at=out.lastIndexOf(taskSection);out=out.slice(0,at)+panel+out.slice(at);continue}
  out+=panel;
 }
 // An empty lesson has the chapter field on top and open. A lesson with content has it at the very bottom,
 // folded, so it never pushes the teacher's own content down; the student can open it and search the same way.
 const empty=moduleIsEmpty(m,links,texts);
 if(empty||(!chapterBelow&&moduleChapterFinds.get(m.url)?.length))out+=moduleChapterPanel(m);
 out+=infoSection;
 out+=moduleFeedbackPanel(m);
 if(!empty&&chapterBelow)out+=moduleChapterPanel(m,true);
 return out||'<div class="module-panel module-empty">Der er endnu ingen beskeder, lektier eller materialer på modulet.</div>';
}
// A linked box in a book ("kilde 26") says nothing about itself: the book puts its heading, the sentence
// that introduces it (who and when) and its questions around it. Find them in the box or the chapter text.
function bookSourceInfo(m,l){
 const label=String(l.title||'').trim().match(/^(kilde|tekst|dokument)\s+(\d+[a-z]?)\b/i);if(!label)return null;
 const kind=label[1],number=label[2].replace(/[.*+?^${}()|[\]\\]/g,'\\$&'),name=kind[0].toUpperCase()+kind.slice(1).toLowerCase()+' '+label[2];
 const headRe=new RegExp('^\\s*'+kind+'\\s+'+number+'\\s*[:.–-]\\s*(.+)$','im'),mention=new RegExp('\\s*\\('+kind+'\\s+'+number+'\\)','i'),nextBox=new RegExp('^\\s*'+kind+'\\s+\\d','im');
 let heading='',context='',questions=[];
 for(const text of [l.text||'',...(m.links||[]).filter(other=>other!==l).map(other=>other.text||'')]){
  const hit=!heading&&text.match(headRe);
  if(hit){
   heading=hit[1].trim();
   const after=text.slice(hit.index+hit[0].length),asked=after.match(/\n\s*Arbejdsspørgsmål:?\s*\n((?:[ \t]*\n|[ \t]*\d+[.)][ \t]+[^\n]+\n?)+)/i),next=after.search(nextBox);
   if(asked&&(next<0||asked.index<next))questions=asked[1].split('\n').map(line=>line.replace(/^\s*\d+[.)]\s+/,'').trim()).filter(Boolean).slice(0,8);
  }
  // The paragraph that mentions it says who and when; a long one is cut to its sentence. A full stop
  // before a lowercase word is a date ("23. august"), not the end of a sentence.
  const paragraph=!context&&text.split(/\n+/).find(line=>mention.test(line));
  if(paragraph)context=(paragraph.length<450?paragraph:paragraph.split(/(?<=[.!?])\s+(?=[A-ZÆØÅ"«“(])/).find(sentence=>mention.test(sentence))||'').replace(mention,'').trim();
 }
 return {name,heading,context,questions};
}
const moduleReadingCache=new Map(),moduleBookReadings=new Map();
let moduleReadingNextId=0;
// "Så læser vi kapitel 3" with no book: the card says which earlier lesson placed the chapter in its book.
function moduleReferenceOrigin(l){
 const origin=String(l?.reference_origin||'').trim();
 return origin?`<p class="module-reference-origin">${esc(origin)}</p>`:'';
}
function moduleBookReading(m,l,bookLink){
 const local=!!(l.generated_book_source&&l.text),foldable=bookLink||local;
 if(!local&&(!l.url||isFileMaterial(l)))return {toggle:'',reading:''};
 const id='moduleReading'+(++moduleReadingNextId),key=JSON.stringify([m.url,l.url,l.title,l.source_file]);
 const source=foldable?bookSourceInfo(m,l):null,label=source?(source.heading?source.name+': '+source.heading:source.name):linkLabel(l.title)||'Bogafsnit';
 const reading=`<section id="${id}" class="module-inline-reading" data-reading-key="${esc(key)}" data-reading-module="${esc(m.url)}" data-reading-title="${esc(l.title||'')}" data-reading-subject="${esc(m.subject||subjectName(subject(m)))}" data-reading-source-file="${esc(l.source_file||'')}" data-summary-url="${safeUrl(l.url)!=='#'&&l.reference_role!=='interactive'?esc(l.url):''}" ${foldable?'data-book-reading':''} ${!local?`data-reading-url="${esc(l.url)}"`:''} hidden>${local?`<div class="module-theory-scroll" tabindex="0" role="region" aria-label="Bogtekst: ${esc(label)}">${moduleReadableText(l.text)}</div>`:'<p class="module-reading-status">Henter indhold fra dine bøger …</p>'}</section>`;
 const about=source?`<span class="module-source-kind">${esc(source.name.split(' ')[0])}</span>${source.context?`<p class="module-source-context">${esc(source.context)}</p>`:''}<p class="module-source-from">${esc(l.book_title?'Fra '+l.book_title:'Fra bogen')}</p>${source.questions.length?`<details class="module-source-questions"><summary>Arbejdsspørgsmål · ${source.questions.length}</summary><ol>${source.questions.map(q=>`<li>${esc(q)}</li>`).join('')}</ol></details>`:''}`:'';
 const toggle=foldable?`<div class="module-book-summary" ${source?'data-book-source':''}><span class="module-book-icon">${moduleBookLogo(l)}</span><div class="module-book-summary-content">${source?about.slice(0,about.indexOf('</span>')+7):''}<h4 class="module-book-title"><button type="button" class="module-book-reading-toggle" data-reading-toggle="${id}" aria-controls="${id}" aria-expanded="false"><span>${esc(label)}</span>${ico('arrow')}</button></h4>${source?about.slice(about.indexOf('</span>')+7):''}</div></div>`:'';
 const origin=foldable?(safeUrl(l.url)!=='#'?`<button type="button" class="module-origin-link" data-material-url="${esc(l.url)}" data-module-url="${esc(m.url)}">Se bogen i iBog</button>`:l.source_file?`<button type="button" class="module-origin-link" data-book="${esc(l.source_file)}">Se kildedokumentet</button>`:''):'';
 return {toggle,reading:reading+(origin?`<div class="module-reading-origin" data-reading-origin="${id}"${foldable?' hidden':''}>${origin}</div>`:'')};
}
// An iBog page keeps the publisher's look: a bar in the book's own colour with its name. The colour is
// read from the cover, so every book gets its own.
function ibogBar(data){return `<header class="ibog-bar"><span class="ibog-bar-mark" aria-hidden="true"></span><strong>${esc(data.book||'iBog')}</strong></header>`}
const bookColors=new Map();
function paintBookColor(region,cover){
 const apply=color=>{if(color&&region.isConnected)region.style.setProperty('--book',color)};
 if(!cover)return;
 if(bookColors.has(cover)){
  const cached=bookColors.get(cover);
  if(Array.isArray(cached))cached.push(apply);else apply(cached);
  return;
 }
 const pending=[apply];bookColors.set(cover,pending);
 const finish=color=>{
  bookColors.set(cover,color);
  if(bookColors.size>64)bookColors.delete(bookColors.keys().next().value);
  for(const paint of pending)paint(color);
 };
 const image=new Image();
 image.onload=()=>{
  try{
   const canvas=document.createElement('canvas'),size=40;canvas.width=canvas.height=size;
   const context=canvas.getContext('2d');context.drawImage(image,0,0,size,size);
   const pixels=context.getImageData(0,0,size,size).data,buckets=new Map();let best=null,score=0;
   for(let i=0;i<pixels.length;i+=4){
    const [r,g,b]=[pixels[i],pixels[i+1],pixels[i+2]],max=Math.max(r,g,b),min=Math.min(r,g,b),saturation=max?(max-min)/max:0;
    if(saturation<.35||max<70||max>245)continue;
    const key=[r>>5,g>>5,b>>5].join(),bucket=buckets.get(key)||{r:0,g:0,b:0,count:0,weight:0};
    bucket.r+=r;bucket.g+=g;bucket.b+=b;bucket.count++;bucket.weight+=1+saturation;buckets.set(key,bucket);
   }
   for(const bucket of buckets.values())if(bucket.weight>score){score=bucket.weight;best=bucket}
   // Dark enough for white text on the bar and readable as link colour on white.
   let color='';
   if(best){const rgb=[best.r,best.g,best.b].map(v=>v/best.count),light=(.299*rgb[0]+.587*rgb[1]+.114*rgb[2])/255,scale=light>.45?.45/light:1;color=`rgb(${rgb.map(v=>Math.round(v*scale)).join(',')})`}
   finish(color);
  }catch{finish('')}
 };
 image.onerror=()=>{bookColors.delete(cover)};image.src=cover;
}
// A section opens right below whatever stays fixed at the top (the module window's header or the
// full-screen bar), so its heading and first lines are visible instead of hidden behind it.
function scrollToBookSection(heading){
 if(!heading)return;
 const target=heading.closest('.ibog-section')||heading;
 let scroller=target.parentElement;
 while(scroller&&scroller!==document.body&&!(scroller.scrollHeight>scroller.clientHeight&&/(auto|scroll)/.test(getComputedStyle(scroller).overflowY)))scroller=scroller.parentElement;
 if(!scroller||scroller===document.body)scroller=document.scrollingElement;
 const fixed=scroller.querySelector?.(':scope > .dialoghead');
 const offset=(fixed&&getComputedStyle(fixed).position==='sticky'?fixed.getBoundingClientRect().height:0)+16;
 const top=target.getBoundingClientRect().top-(scroller===document.scrollingElement?0:scroller.getBoundingClientRect().top)+scroller.scrollTop-offset;
 scroller.scrollTo({top:Math.max(0,top),behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});
}
// Links in a book page open from the app: another book page in the reader, a file from the book
// in its program, a video or website in the browser. "Sidens indhold" jumps to its section.
function bindBookLinks(reader,viewUrl){
 reader.querySelectorAll('.ibog-page table').forEach(table=>{
  if(table.parentElement?.classList.contains('ibog-table-scroll'))return;
  const wrapper=document.createElement('div');
  wrapper.className='ibog-table-scroll';wrapper.tabIndex=0;
  wrapper.setAttribute('role','region');wrapper.setAttribute('aria-label','Tabel fra bogen');
  table.before(wrapper);wrapper.appendChild(table);
 });
 const tocItems=[...reader.querySelectorAll('[data-ibog-section]')],headings=new Map();
 if(tocItems.length)for(const heading of reader.querySelectorAll('h3')){
  const name=heading.textContent.replace(/\s+/g,' ').trim();
  if(!headings.has(name))headings.set(name,heading);
 }
 const headingFor=item=>headings.get(item.dataset.ibogSection);
 const markCurrent=current=>tocItems.forEach(item=>item.classList.toggle('is-current',item===current));
 tocItems.forEach(item=>{item.tabIndex=0;item.setAttribute('role','link');item.onclick=()=>{scrollToBookSection(headingFor(item));markCurrent(item);item.closest('details.ibog-toc')?.removeAttribute('open')};item.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();item.click()}}});
 reader.querySelectorAll('details.ibog-toc').forEach(toc=>{if(toc.dataset.closeBound)return;toc.dataset.closeBound='1';const closing=new AbortController();document.addEventListener('pointerdown',event=>{if(!toc.isConnected){closing.abort();return}if(toc.open&&!toc.contains(event.target))toc.removeAttribute('open')},{signal:closing.signal})});
 // "Sidens indhold" marks the section in the upper part of the view while reading.
 if(tocItems.length&&typeof IntersectionObserver==='function'){
  const sections=tocItems.map(item=>[item,headingFor(item)?.closest('.ibog-section')]).filter(([,section])=>section),visible=new Set();
  const observer=new IntersectionObserver(entries=>{for(const entry of entries)entry.isIntersecting?visible.add(entry.target):visible.delete(entry.target);const current=sections.find(([,section])=>visible.has(section));if(current)markCurrent(current[0])},{rootMargin:'0px 0px -60% 0px'});
  sections.forEach(([,section])=>observer.observe(section));
 }
 reader.querySelectorAll('a.ibog-video').forEach(link=>link.replaceWith(bookVideoPlayer(link)));
 reader.querySelectorAll('a[data-ibog-link]').forEach(link=>link.onclick=async e=>{
  e.preventDefault();if(link.getAttribute('aria-busy')==='true')return;link.setAttribute('aria-busy','true');
  try{
   const result=await api('lectio-book-link',{view_url:viewUrl,url:link.getAttribute('href'),title:link.textContent.trim()},120000);
   if(result.kind==='reading'){
    const items=(result.items||[]).map(item=>item.html).join('');
    showDialog(result.title||'Bogafsnit',`<section class="module-inline-reading book-link-reading"><div class="module-theory-scroll">${items}</div></section>`);
    const opened=document.querySelector('.book-link-reading .module-theory-scroll');if(opened){opened.querySelectorAll('img').forEach(img=>{img.onclick=()=>showImageViewer(img)});bindBookLinks(opened,result.view_url)}
   }else toast(result.kind==='opened'?'Filen åbnes: '+(result.title||''):'Åbnes i din browser');
  }catch(error){toast(error.message)}finally{link.removeAttribute('aria-busy')}
 });
}
// A book page's YouTube video plays in the app; "Transskription" shows what is said in it.
function bookVideoPlayer(link){
 const url=link.getAttribute('href')||'',id=(url.match(/[?&]v=([A-Za-z0-9_-]{11})/)||[])[1],raw=link.textContent.trim();
 const title=!raw||/^(embed|video|youtube|youtube video player|video på youtube)$/i.test(raw)?'Video':raw;
 const box=document.createElement('figure');box.className='ibog-player';
 if(!id){box.innerHTML=`<figcaption><strong>${esc(title)}</strong></figcaption>`;return box}
 box.innerHTML=`<div class="ibog-player-frame"><iframe src="${youtubeFrameUrl(id)}" title="${esc(title)}" loading="lazy" referrerpolicy="strict-origin-when-cross-origin" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen></iframe></div><figcaption><strong>${esc(title)}</strong><button type="button" class="btn" data-video-transcript aria-expanded="false">Transskription</button><a class="ibog-player-open" href="https://www.youtube.com/watch?v=${id}" target="_blank" rel="noopener noreferrer">Se på YouTube</a></figcaption><div class="ibog-transcript" hidden></div>`;
 const button=box.querySelector('[data-video-transcript]'),panel=box.querySelector('.ibog-transcript');
 button.onclick=async()=>{
  const open=panel.hidden;panel.hidden=!open;button.setAttribute('aria-expanded',String(open));
  if(!open||panel.dataset.loaded)return;
  panel.innerHTML='<p class="muted">Henter transskription … det kan tage lidt tid.</p>';button.disabled=true;
  try{
   const result=await api('video-transcript',{url,title},600000);panel.dataset.loaded='1';
   panel.innerHTML=`<p class="small muted">${esc(result.method||'Transskription')}${result.language?' · '+esc(result.language):''}</p><div class="ibog-transcript-text">${esc(result.text).split(/\n+/).filter(Boolean).map(line=>`<p>${line}</p>`).join('')}</div>`;
  }catch(error){panel.innerHTML=`<p class="notice">${esc(error.message)}</p>`}
  finally{button.disabled=false}
 };
 return box;
}
function bindModuleReadings(root){
 if(!root)return;
 if(typeof paintWebsiteIcons==='function')paintWebsiteIcons(root);
 root.querySelectorAll('[data-video-url]').forEach(button=>button.onclick=()=>{try{window.webkit.messageHandlers.lectioVideo.postMessage({url:button.dataset.videoUrl,title:button.dataset.videoTitle||''})}catch(error){toast('Videoen kunne ikke åbnes i appen.')}});
 function prepareReader(region){
  const reader=region.querySelector('.module-theory-scroll');if(!reader||reader._prepared)return;reader._prepared=true;
  reader.querySelectorAll('img').forEach(img=>{img.tabIndex=0;img.setAttribute('role','button');img.setAttribute('aria-label','Se figur i stor størrelse');img.onclick=()=>showImageViewer(img);img.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();showImageViewer(img)}}});
  bindBookLinks(reader,region.dataset.readingUrl);
  bindBookSummary(region);
  if(typeof makeFullscreenable==='function')makeFullscreenable(region);
  showBookAnchor(region);
 }
 // The teacher's link points at one block of the page ("#c2090"): the page opens there, as in the browser.
 function showBookAnchor(region){
  let anchor=region.querySelector('[data-ibog-anchor]');const reader=region.querySelector('.module-theory-scroll');
  // A searched word found as a heading inside the page ("AIDAE-modellen" in 22.2): the page opens at that heading.
  const wanted=region.closest('.module-chapter-find')?.dataset?.chapterSection,key=text=>String(text||'').replace(/\s+/g,' ').trim().toLowerCase();
  const section=wanted&&reader?[...reader.querySelectorAll('h1,h2,h3,h4,h5,h6')].find(heading=>key(heading.textContent)===key(wanted)):null;
  if(section)anchor=section;
  // Only a linked box in a long chapter ("kilde 26") moves the page; opening a chapter stays where it is.
  if(!anchor||region.hidden||region.dataset.anchorShown||(!section&&!region.closest('.module-book-resource')?.querySelector('[data-book-source]')))return;
  region.dataset.anchorShown='1';
  const later=typeof requestAnimationFrame==='function'?requestAnimationFrame:run=>run();
  later(()=>{
   if(reader&&reader.scrollHeight>reader.clientHeight+4)reader.scrollTop=Math.max(0,anchor.getBoundingClientRect().top-reader.getBoundingClientRect().top+reader.scrollTop-12);
   anchor.scrollIntoView?.({block:'start',behavior:typeof matchMedia==='function'&&matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});
  });
 }
 async function load(region){
  if(!region.dataset.readingUrl||region.dataset.readingLoaded||region.dataset.readingLoading)return;
  region.dataset.readingLoading='1';region.setAttribute('aria-busy','true');
  const online=typeof snapshot!=='undefined'&&snapshot.book_source?.local_books===false,revision=typeof snapshot!=='undefined'?snapshot.book_source?.revision||'':'';
  const key=JSON.stringify([online,revision,region.dataset.readingModule,region.dataset.readingSubject,region.dataset.readingUrl,region.dataset.readingTitle]);
  try{
   let cached=moduleReadingCache.get(key);
   if(!cached||cached.time&&Date.now()-cached.time>60000){
    const promise=api(online?'lectio-book-reading':'library-reading',{module_url:region.dataset.readingModule,source_revision:revision,url:region.dataset.readingUrl,title:region.dataset.readingTitle,subject:region.dataset.readingSubject},online?90000:20000);
    cached={time:0,promise};moduleReadingCache.set(key,cached);
    if(moduleReadingCache.size>60)moduleReadingCache.delete(moduleReadingCache.keys().next().value);
   }
   let data;
   try{data=await cached.promise}catch(e){if(moduleReadingCache.get(key)===cached)moduleReadingCache.delete(key);throw e}
   if(!cached.time)cached.time=Date.now();
   if(!data.ready&&moduleReadingCache.get(key)===cached)moduleReadingCache.delete(key);
   if(!region.isConnected)return;
   const moduleUrl=region.dataset.readingModule;
   if(moduleUrl){
    if(!moduleBookReadings.has(moduleUrl))moduleBookReadings.set(moduleUrl,new Map());
    moduleBookReadings.get(moduleUrl).set(JSON.stringify([region.dataset.readingUrl||'',region.dataset.readingTitle||'']),{matched:!!data.matched,titles:[region.dataset.readingTitle,...(data.items||[]).map(item=>item.title)]});
    if(moduleBookReadings.size>80)moduleBookReadings.delete(moduleBookReadings.keys().next().value);
    if(typeof paintModuleTasks==='function'){
     if(typeof requestAnimationFrame!=='function')paintModuleTasks();
     else if(!bindModuleReadings.taskFrame)bindModuleReadings.taskFrame=requestAnimationFrame(()=>{bindModuleReadings.taskFrame=0;paintModuleTasks()});
    }
   }
   if(!data.matched){
    if(!data.ready){region.innerHTML='<p class="module-reading-status">Klargør dit bogbibliotek …</p>';setTimeout(()=>{if(region.isConnected&&!region.hidden)load(region)},1000)}
    else{
     region.dataset.readingLoaded='1';
     if(region.hasAttribute('data-book-reading'))region.innerHTML=`<div class="module-reading-unavailable">${online?'Afsnittet kunne ikke læses fra iBog. Kontrollér iBog-forbindelsen under Indstillinger → Forbindelser.':'Afsnittet er ikke gemt i dine lokale bøger. Brug linket til netbogen nedenfor.'}</div>`;
     else region.hidden=true;
    }
    return;
   }
   region.dataset.readingLoaded='1';
   if(data.source_mode==='ibog'){
    const card=region.closest('.module-book-resource'),button=card?.querySelector('.module-book-reading-toggle');
    // A book source keeps its own name; the chapter it sits in becomes the line saying where it is from.
    const from=card?.querySelector('[data-book-source] .module-source-from');
    if(data.title&&from)from.textContent='Fra '+[data.title,data.book].filter(Boolean).join(' · ');
    else if(data.title){region.dataset.readingTitle=data.title;const title=button?.querySelector('span');if(title)title.textContent=data.title;button?.setAttribute('aria-label',(region.hidden?'Vis':'Skjul')+' bogindhold: '+data.title)}
    const icon=card?.querySelector('.module-book-icon');
    if(icon&&data.cover)icon.innerHTML=`<img class="module-book-logo module-book-cover" src="${esc(data.cover)}" alt="${esc(data.book||'Bogforside')}">`;
   }
   region.closest?.('.module-resource')?.querySelector(':scope > .notice')?.remove();
   if(!region.hasAttribute('data-book-reading'))region.hidden=false;
   const renderReading=()=>{
    region.innerHTML=(data.source_mode==='ibog'&&typeof ibogBar==='function'?ibogBar(data):'')+`<div class="module-theory-scroll" tabindex="0" role="region" aria-label="Bogindhold: ${esc(region.dataset.readingTitle)}">${data.items.map(item=>`<article class="book-reading-section">${String(item.html).replace(/<img /g,'<img loading="lazy" decoding="async" ')}</article>`).join('')}${data.remaining?'<p class="module-reading-status">Se de resterende afsnit via linket til netbogen nedenfor.</p>':''}</div>`;
    if(data.source_mode==='ibog'&&typeof paintBookColor==='function')paintBookColor(region,data.cover);
    prepareReader(region);
   };
   if(data.source_mode==='ibog'&&region.hidden&&region.hasAttribute('data-book-reading')){
    region._renderReading=renderReading;
    bindBookSummary(region);
   }else renderReading();
  }catch(e){
   if(!region.isConnected)return;region.innerHTML=`<p class="module-reading-status">Indholdet kunne ikke vises: ${esc(e.message)} <button type="button" class="btn">Prøv igen</button></p>`;region.querySelector('button').onclick=()=>load(region);
  }finally{delete region.dataset.readingLoading;region.setAttribute('aria-busy','false')}
 }
 root.querySelectorAll('[data-book-reading]').forEach(region=>{
  const card=region.closest('.module-book-resource'),button=card?.querySelector(`[data-reading-toggle="${region.id}"]`);
  if(!button||button.dataset.readingBound)return;
  button.dataset.readingBound='1';
  const heading=card.querySelector('.module-book-summary'),origin=card.querySelector(`[data-reading-origin="${region.id}"]`);
  const key=JSON.stringify(['book-reading',region.dataset.readingKey]);
  function paint(open,gently=false){
   button.setAttribute('aria-expanded',String(open));
   button.setAttribute('aria-label',(open?'Skjul':'Vis')+' bogindhold: '+region.dataset.readingTitle);
   if(open&&region._renderReading){const render=region._renderReading;delete region._renderReading;render()}
   foldBookReading(region,origin,open,gently);
  }
  function toggle(){
   const open=button.getAttribute('aria-expanded')!=='true';paint(open,true);moduleSectionsOpen.set(key,open);
   if(moduleSectionsOpen.size>200)moduleSectionsOpen.delete(moduleSectionsOpen.keys().next().value);
   if(open){load(region);showBookAnchor(region)}
  }
  button.onclick=toggle;
  if(heading){heading.classList.add('module-book-heading-toggle');heading.onclick=event=>{if(!event.target.closest('button,a,details,summary,input'))toggle()}}
  paint(moduleSectionsOpen.get(key)===true);
 });
 root.querySelectorAll('[data-reading-url]').forEach(load);
 root.querySelectorAll('[data-book-reading]').forEach(prepareReader);
}
// A chapter folds in and out softly. Only the part on screen is animated: a whole chapter would make every frame slow.
function foldBookReading(region,origin,open,gently){
 region._fold?.cancel();region._fold=null;
 const still=!gently||typeof region.animate!=='function'||(typeof matchMedia==='function'&&matchMedia('(prefers-reduced-motion: reduce)').matches);
 const finish=()=>{region.style.overflow='';region._fold=null;region.hidden=!open;if(origin)origin.hidden=!open};
 if(still){finish();return}
 region.hidden=false;
 const limit=Math.round((typeof innerHeight==='number'?innerHeight:800)*.8);
 const height=region.scrollHeight;
 region.style.overflow='hidden';
 const shut={height:'0px',opacity:0},shown={height:height+'px',opacity:1};
 const frames=height>limit?[{opacity:open?0:1},{opacity:open?1:0}]:open?[shut,shown]:[shown,shut];
 const fold=region.animate(frames,{duration:open?190:130,easing:'cubic-bezier(.22,.7,.2,1)'});
 region._fold=fold;
 fold.onfinish=finish;
}
function bookSummaryMarkup(data,showSource=true){
 const summary=data.summary;
 return `${showSource?`<p class="book-summary-source">${esc(data.book)} · ${esc(data.title)}</p>`:''}<p class="book-summary-overview">${esc(summary.overview)}</p><div class="book-summary-sections">${summary.sections.map(section=>`<section><h5>${esc(section.heading)}</h5><ul>${section.points.map(point=>`<li>${esc(point)}</li>`).join('')}</ul></section>`).join('')}</div>${summary.key_terms.length?`<section class="book-summary-terms"><h5>Centrale begreber</h5><dl>${summary.key_terms.map(term=>`<div><dt>${esc(term.term)}</dt><dd>${esc(term.explanation)}</dd></div>`).join('')}</dl></section>`:''}<section class="book-summary-remember"><h5>Det vigtigste at huske</h5><ul>${summary.remember.map(point=>`<li>${esc(point)}</li>`).join('')}</ul></section>`;
}
function presentationSummaryControl(module,material,compact=false,kind='PDF'){
 const revision=JSON.stringify([material.content_digest||material.source_file||'',module.note||'',module.homework_text||'',typeof snapshot!=='undefined'?snapshot.library?.source_revision||'':'']);
 // A PDF or a Word reading lesson gets one small "Opsummering"; a PowerPoint also gets its glossary.
 return (compact?[['Opsummering',false]]:[['Opsummering',false],['Fagord og begreber',true]]).map(([label,glossary])=>`<details class="module-book-abstract module-presentation-summary ${glossary?'module-presentation-glossary':''} ${compact?'module-pdf-summary':''}" data-presentation-summary ${compact?`data-summary-kind="${kind}"`:''} ${glossary?'data-presentation-glossary="true"':''} data-summary-module="${esc(module.url)}" data-summary-url="${esc(material.url)}" data-summary-revision="${esc(revision)}"><summary>${ico(glossary?'book':'file')}<span><strong>${label}</strong></span><span class="book-summary-chevron" aria-hidden="true">${ico('arrow')}</span></summary><div class="book-summary-body" aria-live="polite"></div></details>`).join('');
}
function presentationSummaryMarkup(data){
 return bookSummaryMarkup({...data,summary:{...data.summary,key_terms:[]}},false);
}
function presentationGlossaryMarkup(data){
 const terms=data.summary.glossary||[];
 if(!terms.length)return '<p class="book-summary-status">Denne PowerPoint indeholder ingen fagbegreber, der kræver en særskilt forklaring.</p>';
 return `<div class="presentation-glossary">${terms.map(term=>`<article class="presentation-term"><h5>${esc(term.term)}</h5><p>${esc(term.explanation)}</p>${term.application?`<div class="presentation-term-application"><h6>Sådan bruges begrebet</h6><p>${esc(term.application)}</p></div>`:''}${term.example?`<div class="presentation-term-example"><h6>Eksempel</h6><p>${esc(term.example)}</p></div>`:''}</article>`).join('')}</div>`;
}
const completedPresentationSummaries=new Map(),preparingPresentationSummaries=new Map();
function presentationSummaryKey(body){return JSON.stringify([body.module_url,body.url,body.revision,body.summary_language||'da'])}
function preparePresentationSummary(body){
 const key=presentationSummaryKey(body);
 if(completedPresentationSummaries.has(key))return Promise.resolve(completedPresentationSummaries.get(key));
 if(preparingPresentationSummaries.has(key))return preparingPresentationSummaries.get(key);
 const request=(async()=>{
  let job='';
  while(true){
   // The notch shows saved summaries only: it never starts one (that is AI work on the student's subscription).
   const data=await api('presentation-summary',job?{action:'status',id:job}:{action:'start',...body,...(typeof NOTCH_EMBED!=='undefined'&&NOTCH_EMBED?{saved_only:true}:{})},20000);job=data.id;
   if(data.status==='done'){
    completedPresentationSummaries.set(key,data);
    if(completedPresentationSummaries.size>100)completedPresentationSummaries.delete(completedPresentationSummaries.keys().next().value);
    return data;
   }
   if(data.status==='error')throw Error(data.error||'Opsummeringen af PowerPointen kunne ikke laves.');
   // Only a job still queued or running is asked again; any other answer ends the wait.
   if(!job||!['queued','running'].includes(data.status))throw Error(data.error||'Opsummeringen af PowerPointen kunne ikke laves.');
   await new Promise(resolve=>setTimeout(resolve,1000));
  }
 })().finally(()=>preparingPresentationSummaries.delete(key));
 preparingPresentationSummaries.set(key,request);return request;
}
function bindPresentationSummaries(root){
 root.querySelectorAll('[data-presentation-summary]').forEach(details=>{
  if(details.dataset.summaryBound)return;details.dataset.summaryBound='1';
  const body=details.querySelector('.book-summary-body'),glossary=details.dataset.presentationGlossary==='true',markup=glossary?presentationGlossaryMarkup:presentationSummaryMarkup,
   source={module_url:details.dataset.summaryModule,url:details.dataset.summaryUrl,revision:details.dataset.summaryRevision,summary_language:typeof moduleSummaryLanguage==='function'?moduleSummaryLanguage(details.dataset.summaryModule):'da'};
  const disclosureKey=JSON.stringify(['presentation-disclosure',source.module_url,source.url,glossary]),preserve=typeof moduleSectionsOpen!=='undefined'&&!details.closest?.('#presentationViewer');
  if(preserve)details.open=moduleSectionsOpen.get(disclosureKey)===true;
  let pending=false,done=false;
  const cached=completedPresentationSummaries.get(presentationSummaryKey(source));
  if(cached){body.innerHTML=markup(cached);done=true}
  async function load(){
   if(pending||done||!details.isConnected)return;
   pending=true;details.setAttribute('aria-busy','true');
   body.innerHTML='<p class="book-summary-status" role="status">'+(glossary?'Forklarer PowerPointens fagord og begreber …':details.dataset.summaryKind==='PDF'?'Læser PDF-filen og laver en opsummering …':details.dataset.summaryKind==='Word'?'Læser teksten og laver et kort referat …':'Læser PowerPointen og laver en uddybende opsummering …')+'</p>';
   try{
    const data=await preparePresentationSummary(source);
    if(!details.isConnected)return;
    body.innerHTML=markup(data);done=true;
   }catch(error){
    if(!details.isConnected)return;
    body.innerHTML=`<p class="book-summary-status notice" role="alert">${esc(error.message)}</p><button type="button" class="btn book-summary-retry">Prøv igen</button>`;
    body.querySelector('button').onclick=load;
   }finally{pending=false;details.setAttribute('aria-busy','false')}
  }
  details.ontoggle=()=>{
   if(!details.isConnected)return;
   if(preserve)moduleSectionsOpen.set(disclosureKey,details.open);
   if(!details.open)return;
   for(const sibling of details.parentElement?.querySelectorAll?.(':scope > [data-presentation-summary]')||[]){if(sibling!==details)sibling.open=false}
   load();
  };
  load();
 });
}
// An English or Spanish module always gets its summaries in the subject's language; there is no choice.
const moduleLanguageSubjects=new Map();
function moduleSummaryLanguage(moduleUrl,subject=''){
 // The module itself says its subject, also before it has been opened and whatever is painted first:
 // a summary in an English module is in English, in a Spanish module in Spanish.
 const known=()=>{
  const found=[typeof scheduleModuleCache!=='undefined'?scheduleModuleCache.get(moduleUrl)?.detail:null,
   typeof snapshot!=='undefined'?(snapshot.data?.modules||[]).find(m=>m.url===moduleUrl):null,
   typeof openModuleView!=='undefined'&&openModuleView?.module?.url===moduleUrl?openModuleView.module:null,
   typeof snapshot!=='undefined'?(snapshot.answers?.items||[]).find(i=>i.url===moduleUrl||(i.module_key&&String(moduleUrl||'').endsWith(i.module_key))):null];
  for(const module of found){const name=module?moduleAnswerLanguageSubject(module):'';if(name)return name}
  return '';
 };
 const name=moduleLanguageSubjects.get(moduleUrl)||(moduleUrl?known():'')||(/^Engelsk$/i.test(subject)?'Engelsk':/^Spansk$/i.test(subject)?'Spansk':'');
 if(name&&moduleUrl)moduleLanguageSubjects.set(moduleUrl,name);
 return name==='Engelsk'?'en':name==='Spansk'?'es':'da';
}
// A lesson's sections are summarised one at a time in the teacher's order ("21.5 21.7 21.8": 21.5 first).
const completedBookSummaries=new Map(),preparingBookSummaries=new Map(),bookSummaryQueue=[],queuedBookSummaries=new Set(),warmingBookSummaryModules=new Set();
// A section the background could not summarise (its book text is not read yet, AI is offline) is left alone for five minutes
// instead of being asked for again on every repaint; opening its summary still tries at once.
const failedBookSummaries=new Map();
let warmingBookSummaries=0;
function bookSummaryKey(body){return JSON.stringify([snapshot.library?.source_revision||'',body.url||'',body.title||'',body.subject||'',body.source_file||'',body.summary_language||'da',body.module_url||''])}
function prepareBookSummary(body){
 const key=bookSummaryKey(body);
 if(completedBookSummaries.has(key))return Promise.resolve(completedBookSummaries.get(key));
 if(preparingBookSummaries.has(key))return preparingBookSummaries.get(key);
 const request=(async()=>{
  let job='';
  while(true){
   const data=await api('book-summary',job?{action:'status',id:job}:{action:'start',...body,...(typeof NOTCH_EMBED!=='undefined'&&NOTCH_EMBED?{saved_only:true}:{})},20000);
   job=data.id;
   if(data.status==='done'){
    completedBookSummaries.set(key,data);
    if(completedBookSummaries.size>100)completedBookSummaries.delete(completedBookSummaries.keys().next().value);
    return data;
   }
   if(data.status==='error')throw Error(data.error||'Opsummeringen kunne ikke laves.');
   if(!job||!['queued','running'].includes(data.status))throw Error(data.error||'Opsummeringen kunne ikke laves.');
   await new Promise(resolve=>setTimeout(resolve,1000));
  }
 })().finally(()=>preparingBookSummaries.delete(key));
 preparingBookSummaries.set(key,request);return request;
}
function queueModuleBookSummaries(module,current){
 for(const link of module.links||[]){
  if(!current())break;
  if(!link.generated_book_source&&!isLocalBookLink(link))continue;
  const name=module.subject||subjectName(subject(module));
  const body={url:safeUrl(link.url)==='#'?'':link.url,title:link.title||'',subject:name,source_file:link.source_file||'',module_url:module.url||'',summary_language:typeof moduleSummaryLanguage==='function'?moduleSummaryLanguage(module.url,name):'da'};
  const key=bookSummaryKey(body);
  if(queuedBookSummaries.has(key)||completedBookSummaries.has(key)||preparingBookSummaries.has(key)||Date.now()-(failedBookSummaries.get(key)||0)<300000)continue;
  queuedBookSummaries.add(key);bookSummaryQueue.push({body,key,current,module:module.url||''});
 }
 function next(){
  while(warmingBookSummaries<2){
   const index=bookSummaryQueue.findIndex(entry=>!entry.current()||!warmingBookSummaryModules.has(entry.module));
   if(index<0)return;
   const [entry]=bookSummaryQueue.splice(index,1);
   if(!entry.current()){queuedBookSummaries.delete(entry.key);continue}
   warmingBookSummaries++;warmingBookSummaryModules.add(entry.module);
   prepareBookSummary(entry.body).catch(()=>{failedBookSummaries.set(entry.key,Date.now());if(failedBookSummaries.size>300)failedBookSummaries.delete(failedBookSummaries.keys().next().value)}).finally(()=>{warmingBookSummaries--;warmingBookSummaryModules.delete(entry.module);queuedBookSummaries.delete(entry.key);next()});
  }
 }
 next();
}
function bindBookSummary(region){
 // An interactive exercise's book page has no assigned text to summarise (its card has no summary url).
 if(region.dataset&&'summaryUrl' in region.dataset&&!region.dataset.summaryUrl&&region.dataset.readingUrl)return;
 const heading=region.closest?.('.module-book-resource')?.querySelector('.module-book-summary-content');
 if((heading||region).querySelector('.module-book-abstract'))return;
 const details=document.createElement('details');details.className='module-book-abstract';
 details.innerHTML=`<summary>${ico('file')}<span><strong>Opsummering</strong></span><span class="book-summary-chevron">${ico('arrow')}</span></summary><div class="book-summary-body" aria-live="polite"></div>`;
 if(heading)heading.appendChild(details);else region.insertBefore(details,region.querySelector('.module-theory-scroll'));
 const body=details.querySelector('.book-summary-body'),source={url:region.dataset.summaryUrl||region.dataset.readingUrl||'',title:region.dataset.readingTitle,subject:region.dataset.readingSubject,source_file:region.dataset.readingSourceFile||'',module_url:region.dataset.readingModule||'',summary_language:typeof moduleSummaryLanguage==='function'?moduleSummaryLanguage(region.dataset.readingModule,region.dataset.readingSubject):'da'};
 let pending=false,done=false;
 const cached=completedBookSummaries.get(bookSummaryKey(source));
 if(cached){body.innerHTML=bookSummaryMarkup(cached);done=true}
 async function load(){
  if(pending||done||!details.isConnected)return;
  pending=true;details.setAttribute('aria-busy','true');
  body.innerHTML='<p class="book-summary-status" role="status">Laver opsummeringen af bogafsnittet …</p>';
  try{
   const data=await prepareBookSummary(source);
   if(!details.isConnected)return;
   body.innerHTML=bookSummaryMarkup(data);done=true;
  }catch(error){
   if(!details.isConnected)return;
   body.innerHTML=`<p class="book-summary-status notice" role="alert">${esc(error.message)}</p><button type="button" class="btn book-summary-retry">Prøv igen</button>`;
   body.querySelector('button').onclick=load;
  }finally{pending=false;details.setAttribute('aria-busy','false')}
 }
 details.ontoggle=()=>{if(details.open)load()};
 // Finding a readable chapter starts preparation. The disclosure only decides
 // whether the already prepared summary is visible.
 load();
}
// One controller and draft per module; background responses never replace another chat.
const moduleChatDrafts=new Map();
const moduleChatDraftQueues=new Map();
function bindModuleChat(view){
 const root=$('#detailBody .module-detail-content');if(!root)return;
 const actions=root.querySelector('.module-session-actions');
 if(!actions.querySelector('[data-open-module-chat]'))actions.insertAdjacentHTML('beforeend',`<button type="button" class="btn module-chat-open-button" data-open-module-chat aria-label="Spørg til modulet" title="Spørg til modulet" aria-haspopup="dialog" aria-expanded="false">${chatgptIcon()}</button>`);
 if(!view.chat)view.chat=createModuleChat(view.module);
 const controller=view.chat;hostModuleChat(controller,$('#detail'));
 const button=actions.querySelector('[data-open-module-chat]');
 controller.attach(root,button);button.onclick=()=>controller.toggle();
}
// The chat's window stays where it is while its module or assignment is shown. The page under it is drawn again
// whenever fresh content arrives; a window that was moved along lost its place in the conversation (it jumped to
// the top) and a reply being written out stopped. An earlier module's window in the same place is taken away.
function hostModuleChat(controller,host){
 if(!host||!controller?.panel)return;
 host.querySelectorAll?.(':scope>.module-chat-panel').forEach(panel=>{if(panel!==controller.panel){if(panel.open)panel.close();panel.remove()}});
 if(controller.panel.parentElement!==host)host.appendChild(controller.panel);
}
function positionModuleToolbarPanel(control,panel){
 if(typeof window==='undefined'||typeof control.getBoundingClientRect!=='function'||panel.hidden)return;
 // A panel shown in the page's top layer places itself over the whole window (the recording panel, 9.12.2026).
 if(typeof panel.placeOverPage==='function'&&panel.matches?.(':popover-open'))return panel.placeOverPage();
 const dialog=$('#detail'),bounds=dialog.getBoundingClientRect(),anchor=control.getBoundingClientRect();
 panel.style.maxWidth=Math.max(160,Math.min(window.innerWidth-32,bounds.width-32))+'px';
 const width=panel.getBoundingClientRect().width,left=Math.max(16,bounds.left+16),right=Math.min(window.innerWidth-16,bounds.right-16);
 panel.style.left=(Math.max(left,Math.min(anchor.left,right-width))-anchor.left)+'px';
 panel.style.maxHeight=Math.max(160,Math.min(window.innerHeight*.72,window.innerHeight-anchor.bottom-24))+'px';
}
// English and Spanish modules choose the answer language: the subject's own language or Danish.
// The choice is kept per module and used the next time the answer is made ("Lav igen").
function moduleAnswerLanguageSubject(module){
 const text=String(module?.subject||'')+' '+String(module?.title||'');
 if(/\bEngelsk\b/i.test(text)||/\b\d\w*\s+EN\b/.test(text))return 'Engelsk';
 if(/\bSpansk\b/i.test(text)||/\b\d\w*\s+SP\b/.test(text))return 'Spansk';
 return '';
}
// The open module's subject language is remembered, so summaries opened from it are written in that language.
function bindModuleAnswerLanguage(view){
 const subject=moduleAnswerLanguageSubject(view.module);
 if(subject)moduleLanguageSubjects.set(view.module.url,subject);
}
function bindModuleWritingStyle(view){
 const root=$('#detailBody .module-detail-content'),actions=root?.querySelector('.module-session-actions');
 if(!actions||actions.querySelector('.module-style-control'))return;
 const control=document.createElement('div');control.className='module-style-control';
 control.innerHTML=`<button type="button" class="btn module-style-button" aria-label="Skrivestil for dette modul" aria-haspopup="dialog" aria-expanded="false"><span class="module-style-icon" aria-hidden="true">Aa</span><span data-style-label>Skrivestil</span></button><div class="module-style-panel module-toolbar-panel" role="dialog" aria-label="Skrivestil for dette modul" hidden><header><strong>Skrivestil</strong><button type="button" class="module-style-close" aria-label="Luk skrivestil">×</button></header><p class="module-style-intro">Vælg en stil, og tryk derefter Opdatér i modulet.</p><div class="module-style-options">Henter skrivestile …</div><p class="module-style-status" role="status"></p></div>`;
 actions.append(control);
 const button=control.querySelector('.module-style-button'),panel=control.querySelector('.module-style-panel'),options=control.querySelector('.module-style-options'),status=control.querySelector('.module-style-status');
 const saving=document.createElement('p');saving.className='module-export-status';saving.hidden=true;root.querySelector('.module-overview-meta').append(saving);
 function toggle(open){panel.hidden=!open;button.setAttribute('aria-expanded',String(open));if(open)positionModuleToolbarPanel(control,panel)}
 control.closeToolbarPanel=()=>toggle(false);
 root.addEventListener('pointerdown',event=>{if(!control.contains(event.target))toggle(false)});
 button.onclick=()=>toggle(panel.hidden);control.querySelector('.module-style-close').onclick=()=>toggle(false);
 control.onkeydown=event=>{if(event.key==='Escape'&&!panel.hidden){event.preventDefault();event.stopPropagation();toggle(false);button.focus()}};
 function paint(data){
  if(!control.isConnected||openModuleView!==view)return;
  options.innerHTML=data.options.map(style=>`<label class="module-style-option"><input type="radio" name="module-writing-style" value="${esc(style.id)}" ${style.id===data.selected?'checked':''}><span><strong>${esc(style.label)}</strong><small>${esc(style.description)}</small></span></label>`).join('');
  const applied=data.options.find(style=>style.id===data.applied);
  status.textContent=data.pending?'Valget er gemt. Tryk Lav igen for at lave en ny gennemgang med denne stil.':'Anvendt stil: '+(applied?.label||'Standard · slået fra');
  // The button names the chosen style; Standard keeps the plain "Skrivestil".
  const chosen=data.options.find(style=>style.id===data.selected);
  button.dataset.pending=String(data.pending);button.title='Skrivestil · '+(chosen?.label||'Standard');
  const label=button.querySelector('[data-style-label]');if(label)label.textContent=chosen&&chosen.id!=='standard'?chosen.label:'Skrivestil';
  saving.textContent=data.export?.label||'';
  if(!panel.hidden)positionModuleToolbarPanel(control,panel);
  options.querySelectorAll('input').forEach(input=>input.onchange=()=>{
   options.querySelectorAll('input').forEach(choice=>choice.disabled=true);status.textContent='Gemmer stilvalg …';
   const save=view.styleSave=api('module-writing-style',{url:view.module.url,selected:input.value},15000).then(result=>{view.writingStyle=result;paint(result);return result});
   // Not saved: the saved style is shown again, the one "Lav igen" uses.
   save.catch(error=>{if(view.styleSave===save)view.styleSave=null;if(control.isConnected){paint(view.writingStyle);status.textContent='Stilvalget kunne ikke gemmes: '+error.message}});
  });
 }
 control.refreshWritingStyle=paint;
 // A lookup that failed (the app was busy) is let go (null): kept, it made every "Lav igen" fail until the module was closed.
 view.loadWritingStyle=()=>{
  if(!view.writingStyleReady){const asked=view.writingStyleReady=api('module-writing-style',{url:view.module.url},15000).then(data=>{view.writingStyle=data;return data});asked.catch(()=>{if(view.writingStyleReady===asked)view.writingStyleReady=null})}
  view.writingStyleReady.then(()=>paint(view.writingStyle)).catch(error=>{if(control.isConnected){options.textContent='Skrivestile kunne ikke hentes.';status.textContent=error.message}});
 };
 view.loadWritingStyle();
}
function chatgptIcon(){return `<img class="chatgpt-icon" src="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAzNiAzNiI+PHBhdGggZD0iTTcgNmgyMmE0IDQgMCAwIDEgNCA0djEzYTQgNCAwIDAgMS00IDRIMTZsLTcgNnYtNkg3YTQgNCAwIDAgMS00LTRWMTBhNCA0IDAgMCAxIDQtNHoiIGZpbGw9Im5vbmUiIHN0cm9rZT0iIzExMSIgc3Ryb2tlLXdpZHRoPSIyLjYiIHN0cm9rZS1saW5lam9pbj0icm91bmQiLz48ZyBmaWxsPSIjMTExIj48Y2lyY2xlIGN4PSIxMS41IiBjeT0iMTYuNSIgcj0iMi4yIi8+PGNpcmNsZSBjeD0iMTgiIGN5PSIxNi41IiByPSIyLjIiLz48Y2lyY2xlIGN4PSIyNC41IiBjeT0iMTYuNSIgcj0iMi4yIi8+PC9nPjwvc3ZnPgo=" alt="" aria-hidden="true">`}
// While a chat's agent works, its speech bubble thinks: the bubble keeps its outline, and the three dots give way to
// the working model's own mark (thinkDots: Claude's orange dots, ChatGPT's breathing dot, Gemini's sparkle). The chat
// button of a module or an assignment shows it, and so does the chat's heading (2.12.2026).
function chatThinkingIcon(model){return `<span class="chat-think-icon" aria-hidden="true"><svg viewBox="0 0 36 36" focusable="false"><path d="M7 6h22a4 4 0 0 1 4 4v13a4 4 0 0 1-4 4H16l-7 6v-6H7a4 4 0 0 1-4-4V10a4 4 0 0 1 4-4z" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linejoin="round"/></svg>${thinkDots(model)}</span>`}
// The chats whose agent is working, and with which model. A module's window makes a new chat controller each time it
// opens; the new one looks at the chat once more only when it was working, since reading a chat also publishes the
// lesson's saved answers into its work files and is too heavy for every module that is opened.
const moduleChatWorking=new Map();
function moduleChatMarkup(text){return answerMarkup(text).replace(/(?<!\*)\*([^*\n]+)\*(?!\*)/g,'<em>$1</em>')}
// A lesson chat reply arrives whole. The reply to the message just sent is written out at a reading pace, like an
// answer in a chat that comes while it is written; its sources and changed files appear when the text stands there.
// The view follows the text down until the reply's first line reaches the top, and lets go if the student scrolls.
const MODULE_CHAT_PACE=380;
function moduleChatWriteOut(article,text,log){
 const body=article?.querySelector?.(':scope>div');
 if(!body||!text||typeof SmoothText==='undefined')return null;
 // The student's own scrolling is known by what they do (wheel, touch, keys, the scroll bar), not by where the view
 // is: the log scrolls softly by itself when a message arrives, and that must not look like a hand on the wheel.
 let follow=true;const moves=['wheel','touchmove','keydown','pointerdown'],letGo=()=>{follow=false};
 for(const move of moves)log?.addEventListener?.(move,letGo,{passive:true});
 const keepInView=()=>{
  if(!follow||!log)return;
  log.style.scrollBehavior='auto';log.scrollTop=Math.max(0,article.offsetTop-12);log.style.scrollBehavior='';
 };
 article.classList.add('is-writing');
 const flow=new SmoothText(shown=>{smoothHTML(body,moduleChatMarkup(shown));keepInView()},{active:()=>article.isConnected,complete:()=>{
  smoothHTML(body,moduleChatMarkup(text));article.classList.remove('is-writing');keepInView();flow.dispose();
  for(const move of moves)log?.removeEventListener?.(move,letGo);
 },gone:()=>!article.isConnected,abandoned:()=>{for(const move of moves)log?.removeEventListener?.(move,letGo)}});
 body.innerHTML='';flow.set(text,{final:true,pace:MODULE_CHAT_PACE});return flow;
}
function modelProvider(model){return model?.provider||'codex'}
// "claude-sonnet-5-5" as people say it: "Claude Sonnet 5.5"; a name from the model list wins (13.12.2026: the report showed the id).
function modelDisplayName(id){
 id=String(id||'');const known=(aiModelDefaultsView?.models||[]).find(model=>model.id===id)?.name;if(known)return known;
 const m=id.match(/^(claude|gemini|gpt)-(.+)$/i);if(!m)return id;
 const brand={claude:'Claude',gemini:'Gemini',gpt:'GPT'}[m[1].toLowerCase()];
 const rest=m[2].replace(/(\d+)-(\d+)(?=$|-)/g,'$1.$2').split('-').map(word=>/^\d/.test(word)?word:word.charAt(0).toUpperCase()+word.slice(1)).join(' ');
 return brand==='GPT'?'GPT-'+rest:brand+' '+rest;
}
// The thinking indicator follows the model doing the work: Claude's three orange dots in orbit, ChatGPT's breathing dot,
// Gemini's sparkle. Without a model it is the default from AI-indstillinger, which comes with the page's state
// (ai_model; 16.12.2026: it was only known once AI-indstillinger had been opened, so Claude was shown as ChatGPT).
function providerOfModel(id){id=String(id||'');return /^claude-/i.test(id)?'claude':/^gemini-/i.test(id)?'gemini':'codex'}
// A running answer knows its model (also after a fallback); a queued one will use the module's choice.
function answerModel(item){return item?.status==='running'?item.model_used:''}
// The Gemini mark's colours. Each mark had its own copy with the same id; WebKit then drew every mark from the first
// copy, and when that one was hidden the others lost their colour. One copy that is always drawn serves them all.
function thinkGeminiInk(){
 if(typeof document==='undefined'||!document.body||document.getElementById('thinkGeminiInk'))return;
 document.body.insertAdjacentHTML('beforeend','<svg width="0" height="0" aria-hidden="true" focusable="false" style="position:absolute;width:0;height:0;overflow:hidden"><defs><linearGradient id="thinkGeminiInk" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="#1a73e8"/><stop offset=".55" stop-color="#8e6cd8"/><stop offset="1" stop-color="#e2697a"/></linearGradient></defs></svg>');
}
function thinkDots(model){
 const p=providerOfModel(model||openModuleView?.modelSettings?.model||aiModelDefaultsView?.settings?.model||(typeof snapshot!=='undefined'?snapshot?.ai_model:''));
 if(p==='gemini')thinkGeminiInk();
 const mark=p==='gemini'?'<svg viewBox="0 0 24 24"><path d="M12 1.5C12.8 7 17 11.2 22.5 12 17 12.8 12.8 17 12 22.5 11.2 17 7 12.8 1.5 12 7 11.2 11.2 7 12 1.5Z" fill="url(#thinkGeminiInk)"/></svg>':p==='codex'?'<i></i>':'<i></i><i></i><i></i>';
 return `<span class="think-dots think-${p}" aria-hidden="true">${mark}</span>`;
}
function moduleChatModelMenuHtml(models,selected,{loading=false,error='',disabled=false}={}){
 // The picker speaks of chat and school work, not of programming (3.12.2026): the models of the ChatGPT login stand
 // under "ChatGPT", and what Codex writes about them for programmers ("Fast, go-to model for coding and everyday
 // work.") is said in Danish from its own words, so a model that comes later is described too.
 const about=m=>{
  const text=String(m?.description||'');if(modelProvider(m)!=='codex'||!text)return text;
  const has=pattern=>pattern.test(text),age=has(/\bprevious generation\b/i)?'Forrige generation. ':has(/\blegacy\b|\bolder\b|\bdeprecated\b/i)?'Ældre model. ':'';
  const kind=has(/most capable|complex|advanced/i)?'Den grundigste, til svære opgaver og lange besvarelser':has(/visual|image|vision/i)?'Effektiv og god til billeder og figurer':has(/affordable|easier|simpler|lightweight/i)?'Hurtig og let, til korte svar og enkle opgaver':has(/everyday|go-to|\bfast\b|\bgeneral\b/i)?'Hurtig og alsidig, til de fleste opgaver':'';
  return kind?age+kind+'.':has(/\bcod(?:e|ing)\b|programming|software/i)?age+'Model fra dit ChatGPT-abonnement.':text;
 };
 // With both providers available, each model sits under its provider's name.
 const grouped=new Set(models.map(modelProvider)).size>1;
 const heading=(m,i)=>grouped&&(i===0||modelProvider(models[i-1])!==modelProvider(m))?`<p class="module-chat-picker-title">${({claude:'Claude',gemini:'Gemini'})[modelProvider(m)]||'ChatGPT'}</p>`:'';
 return `${error?`<p class="module-chat-model-error" role="status">${esc(error)}</p>`:''}${loading?'<p class="module-chat-model-loading" role="status">Henter modeller …</p>':models.map((m,i)=>heading(m,i)+`<button type="button" class="module-chat-model-choice" data-chat-model-choice="${esc(m.id)}" aria-pressed="${m.id===selected}" ${disabled?'disabled':''}><span><strong>${esc(m.name)}</strong>${about(m)?`<small>${esc(about(m))}</small>`:''}</span><span class="module-chat-model-check" aria-hidden="true">${m.id===selected?ico('check'):''}</span></button>`).join('')}<button type="button" class="module-chat-model-refresh" data-chat-model-refresh ${loading||disabled?'disabled':''}>${ico('refresh')} Opdatér modelliste</button>`;
}
function moduleModelDefaultOption(models,settings,disabled=false){
 const ident=settings?.default_model;if(!ident)return '';
 const model=models.find(choice=>choice.id===ident),label=model?.name||ident;
 return `<button type="button" class="module-chat-model-choice module-model-default-choice" data-chat-use-default aria-pressed="${settings.uses_default===true}" ${disabled||!model?'disabled':''}><span><strong>Brug standard</strong><small>${esc(label)} · ${esc(reasoningLabel(settings.default_reasoning_effort))}</small></span><span class="module-chat-model-check" aria-hidden="true">${settings.uses_default===true?ico('check'):''}</span></button>`;
}
function reasoningLabel(value){return ({none:'Ingen',minimal:'Minimal',low:'Lav',medium:'Mellem',high:'Høj',xhigh:'Meget høj',max:'Maksimal',ultra:'Ultra'})[value]||value||'Standard'}
function moduleChatEffortMenuHtml(model,selected,disabled=false,title='Tænkeniveau · gemmes i modulet'){
 const descriptions={none:'Svar uden ekstra tænkning',minimal:'Hurtigste tænkning',low:'Hurtigt svar med lettere tænkning',medium:'Balance mellem hastighed og grundighed',high:'Mere grundig tænkning til svære spørgsmål',xhigh:'Ekstra grundig tænkning',max:'Mest grundig tænkning til svære opgaver',ultra:'Maksimal tænkning med automatisk delegering'};
 return `<p class="module-chat-picker-title">${esc(title)}</p>${(model?.reasoning_efforts||[]).map(e=>`<button type="button" class="module-chat-model-choice" data-chat-effort-choice="${esc(e.id)}" aria-pressed="${e.id===selected}" ${disabled?'disabled':''}><span><strong>${esc(reasoningLabel(e.id))}</strong><small>${esc(descriptions[e.id]||e.description)}</small></span><span class="module-chat-model-check" aria-hidden="true">${e.id===selected?ico('check'):''}</span></button>`).join('')||'<p class="module-chat-model-loading">Henter tænkeniveauer …</p>'}`;
}
// The chat shows thinking levels as one compact row instead of a second long list.
function moduleChatEffortChipsHtml(model,selected,disabled=false){
 const efforts=model?.reasoning_efforts||[];if(!efforts.length)return '';
 const descriptions={none:'Svar uden ekstra tænkning',minimal:'Hurtigste tænkning',low:'Hurtigt svar med lettere tænkning',medium:'Balance mellem hastighed og grundighed',high:'Grundigere tænkning til svære spørgsmål',xhigh:'Ekstra grundig tænkning',max:'Mest grundig tænkning til svære opgaver',ultra:'Maksimal tænkning med automatisk delegering'};
 const current=efforts.find(e=>e.id===selected);
 return `<p class="module-chat-picker-title">Tænkeniveau</p><div class="module-chat-effort-chips">${efforts.map(e=>`<button type="button" data-chat-effort-choice="${esc(e.id)}" aria-pressed="${e.id===selected}" title="${esc(descriptions[e.id]||e.description||'')}" ${disabled?'disabled':''}>${esc(reasoningLabel(e.id))}</button>`).join('')}</div><p class="module-chat-effort-hint">${esc(current?descriptions[current.id]||current.description||'':'')}</p>`;
}
function bindModuleGenerationModel(view){
 const root=$('#detailBody .module-detail-content'),actions=root?.querySelector('.module-session-actions');
 if(!actions||actions.querySelector('.module-generation-model-control'))return;
 const control=document.createElement('div');control.className='module-generation-model-control';
 control.innerHTML=`<button type="button" class="btn module-generation-model-button" aria-label="Vælg model til modulets opgaver" aria-haspopup="dialog" aria-expanded="false"><span data-generation-model-label>Model</span>${ico('arrow')}</button><div class="module-generation-model-panel module-toolbar-panel" role="dialog" aria-label="Model til modulets opgaver" hidden><header><strong>Model til opgaver</strong><button type="button" class="module-style-close" aria-label="Luk modelvalg">×</button></header><p class="module-generation-model-intro">Vælg modellen, der skal skrive modulets opgaver.</p><div data-generation-model-menu></div><details class="module-generation-effort-picker"><summary>Tænkeniveau <span data-generation-effort-label></span>${ico('arrow')}</summary><div data-generation-effort-menu></div></details><p class="module-generation-model-status" role="status"></p></div>`;
 actions.append(control);
 const button=control.querySelector('.module-generation-model-button'),label=control.querySelector('[data-generation-model-label]'),panel=control.querySelector('.module-generation-model-panel'),menu=control.querySelector('[data-generation-model-menu]'),effortPicker=control.querySelector('.module-generation-effort-picker'),effortLabel=control.querySelector('[data-generation-effort-label]'),effortMenu=control.querySelector('[data-generation-effort-menu]'),status=control.querySelector('.module-generation-model-status');
 let models=view.modelCatalog||[],loading=false,saving=false,error='';
 function toggle(open){panel.hidden=!open;button.setAttribute('aria-expanded',String(open));if(open)positionModuleToolbarPanel(control,panel);else effortPicker.open=false}
 control.closeToolbarPanel=()=>toggle(false);
 button.onclick=()=>toggle(panel.hidden);control.querySelector('[aria-label="Luk modelvalg"]').onclick=()=>toggle(false);
 root.addEventListener('pointerdown',event=>{if(!control.contains(event.target))toggle(false)});
 control.onkeydown=event=>{if(event.key==='Escape'&&!panel.hidden){event.preventDefault();event.stopPropagation();toggle(false);button.focus()}};
 function paint(){
  if(!control.isConnected||openModuleView!==view)return;
  const selected=view.modelSettings?.model||'',choice=models.find(model=>model.id===selected),effort=view.modelSettings?.reasoning_effort||choice?.reasoning_effort||'';
  label.textContent=choice?.name||selected||'Model';button.title=choice?.name?'Model til opgaver · '+choice.name:'Vælg model til opgaver';
  const html=moduleModelDefaultOption(models,view.modelSettings,loading||saving)+moduleChatModelMenuHtml(models,selected,{loading,error,disabled:saving});
  if(setHTML(menu,html)){
   menu.querySelectorAll('[data-chat-model-choice]').forEach(option=>option.onclick=()=>choose(option.dataset.chatModelChoice));
   const standard=menu.querySelector('[data-chat-use-default]');if(standard)standard.onclick=()=>choose(view.modelSettings.default_model,view.modelSettings.default_reasoning_effort,true);
   menu.querySelector('[data-chat-model-refresh]').onclick=()=>load(true);
  }
  effortLabel.textContent=reasoningLabel(effort);effortPicker.hidden=!choice?.reasoning_efforts?.length;
  const effortHtml=moduleChatEffortMenuHtml(choice,effort,loading||saving);
  if(setHTML(effortMenu,effortHtml)){effortMenu.querySelectorAll('[data-chat-effort-choice]').forEach(option=>option.onclick=()=>choose(selected,option.dataset.chatEffortChoice))}
  status.textContent=error|| (saving?'Gemmer modelvalg …':view.modelSettings?.uses_default===true?'Følger standarden fra AI-indstillinger. Tryk Lav igen for at bruge valget på opgaverne.':'Gemmes kun for dette modul. Tryk Lav igen for at bruge valget på opgaverne.');
  if(!panel.hidden)positionModuleToolbarPanel(control,panel);
 }
 control.refreshModelSelection=data=>{if(data?.model){view.modelSettings={model:data.model,reasoning_effort:data.reasoning_effort,uses_default:data.uses_default,default_model:data.default_model,default_reasoning_effort:data.default_reasoning_effort};paint()}};
 async function load(force=false){
  if(loading)return;
  loading=true;error='';paint();
  if(!view.modelSettingsReady||force){const asked=view.modelSettingsReady=api('module-model-settings',{url:view.module.url},15000).then(data=>{view.modelSettings=data;return data});asked.catch(()=>{if(view.modelSettingsReady===asked)view.modelSettingsReady=null})}
  try{
   const catalog=await Promise.all([api('module-chat-models',{refresh:force},30000),view.modelSettingsReady]);
   models=catalog[0].models||[];view.modelCatalog=models;
   if(view.modelSettings?.model&&!models.some(model=>model.id===view.modelSettings.model))error='Den valgte model er ikke tilgængelig. Hent modellisten igen, eller vælg en anden.';
  }catch(problem){error=problem.message}
  finally{loading=false;paint()}
 }
 async function choose(ident,effort,useDefault=false){
  const choice=models.find(model=>model.id===ident);if(!choice||loading||saving)return;
  const selectedEffort=effort===undefined?choice.reasoning_effort:effort;
  saving=true;error='';paint();
  const request=api('module-model-settings',{url:view.module.url,...(useDefault?{use_default:true}:{model:ident,...(selectedEffort?{reasoning_effort:selectedEffort}:{})})},15000);
  view.modelSave=request;
  try{
   const data=await request;view.modelSettings=data;view.chat?.modelSettingsChanged?.(data);toggle(false);
  }catch(problem){error='Modelvalget kunne ikke gemmes: '+problem.message}
  finally{if(view.modelSave===request)view.modelSave=null;saving=false;paint()}
 }
 view.loadModelSettings=load;load();
}
function createModuleChat(module){
 const moduleKey=moduleAnswerKey(module);
 const panel=document.createElement('dialog');panel.className='module-chat-panel';panel.hidden=true;panel.setAttribute('aria-label',module.assignment?'Chat om opgaven':'Chat om modulet');
 // Model, thinking level and work file sit in the composer, so the header only names the module.
 panel.innerHTML=`<header class="module-chat-header"><div class="module-chat-title">${chatgptIcon()}<div><strong>${module.assignment?'Chat om opgaven':'Chat om modulet'}</strong><small title="${esc(module.title||'Modul')}">${esc(module.title||'Modul')}</small></div></div><button type="button" class="iconbtn" data-chat-close aria-label="Luk modulchat">${ico('close')}</button></header>
 <section class="module-chat-document" aria-label="Dokumentet, chatten arbejder i" hidden><header><strong data-chat-doc-title></strong><span data-chat-doc-state role="status" aria-live="polite"></span><button type="button" class="btn" data-chat-doc-now hidden>Tilbage til nuværende</button><button type="button" class="btn module-chat-doc-office" data-chat-doc-office>Åbn i Word</button><button type="button" class="iconbtn" data-chat-doc-close aria-label="Skjul dokumentet" title="Skjul dokumentet">${ico('close')}</button></header><div class="document-stage module-chat-document-stage" tabindex="0"></div></section>
 <div class="module-chat-messages" role="log" aria-label="Samtale" aria-live="polite"><div class="module-chat-thread"></div><div class="module-chat-live"></div></div>
 <div class="module-chat-bottom"><div class="module-chat-state" role="status" aria-live="polite"></div>
 <form class="module-chat-compose"><div class="module-chat-pasted" aria-label="Billeder i beskeden" hidden></div><label class="sr-only" for="${esc('moduleChatInput-'+moduleKey)}">Din besked til modulet</label><textarea id="${esc('moduleChatInput-'+moduleKey)}" rows="1" maxlength="12000" placeholder="Spørg til modulet …"></textarea><div class="module-chat-toolbar">
 <details class="module-chat-task-picker" hidden><summary aria-label="Vælg den opgave, chatten skal arbejde i" title="Vælg opgave"><span data-chat-task-label>Hele modulet</span>${ico('arrow')}</summary><div class="module-chat-pop module-chat-task-pop"><p class="module-chat-picker-title">Arbejd direkte i en opgave</p><div class="module-chat-model-list" data-chat-task-menu></div></div></details>
 <details class="module-chat-files"><summary aria-label="Arbejdsfil" title="Arbejdsfil">${ico('clip')}<small data-chat-current-file></small></summary><div class="module-chat-pop module-chat-files-pop"><p class="module-chat-picker-title">Arbejdsfil</p><label>Vælg en fil til spørgsmål eller rettelser<select data-chat-file aria-label="Arbejdsfil"><option value="">Find filen ud fra min besked</option></select></label><div class="module-chat-office-buttons"><button type="button" class="btn" data-chat-upload>Vedhæft fil</button><button type="button" class="btn" data-chat-office="Word">Åben Word-fil</button><button type="button" class="btn" data-chat-office="Excel">Åben Excel-fil</button></div><input data-chat-upload-input type="file" accept=".docx,.xlsx,.pptx,.txt,.md,.csv" hidden><div class="module-chat-office-picker" hidden><label>Vælg filen, du arbejder i<select data-chat-office-target aria-label="Åbne Office-filer"></select></label><button type="button" class="btn" data-chat-office-connect>Brug i modulet</button></div><small>Forbind en åben Word- eller Excel-fil for at rette direkte, også før du har gemt. Vedhæftede filer får en arbejdskopi her.</small></div></details>
 <details class="module-chat-model-picker"><summary aria-label="Vælg model og tænkeniveau"><span data-chat-model-label>GPT-6.1-Sol</span><span class="module-chat-effort-tag" data-chat-effort-label>Mellem</span>${ico('arrow')}</summary><div class="module-chat-pop module-chat-model-pop"><div class="module-chat-model-list" data-chat-model-menu></div><div class="module-chat-effort-section" data-chat-effort-menu></div></div></details>
 <span class="module-chat-toolbar-gap"></span><button type="button" class="btn" data-chat-stop hidden>Stop</button><button type="submit" class="btn primary" data-chat-send aria-label="Send besked">${ico('arrow')}</button></div></form><div class="module-chat-starters" aria-label="Forslag fra bogen" hidden></div></div>`;
 const log=panel.querySelector('.module-chat-messages'),thread=panel.querySelector('.module-chat-thread'),live=panel.querySelector('.module-chat-live'),status=panel.querySelector('.module-chat-state'),input=panel.querySelector('textarea'),select=panel.querySelector('[data-chat-file]'),form=panel.querySelector('form'),send=panel.querySelector('[data-chat-send]'),stop=panel.querySelector('[data-chat-stop]'),modelPicker=panel.querySelector('.module-chat-model-picker'),modelMenu=panel.querySelector('[data-chat-model-menu]'),modelLabel=panel.querySelector('[data-chat-model-label]');
 let pasted=[],picturesIn=0,sendWhenIn=false;const pastedBox=panel.querySelector('.module-chat-pasted');  // pictures put in the message (⌘V)
 const starters=panel.querySelector('.module-chat-starters'),filePicker=panel.querySelector('.module-chat-files'),effortMenu=panel.querySelector('[data-chat-effort-menu]'),effortLabel=panel.querySelector('[data-chat-effort-label]');
 const taskPicker=panel.querySelector('.module-chat-task-picker'),taskMenu=panel.querySelector('[data-chat-task-menu]'),taskLabel=panel.querySelector('[data-chat-task-label]'),docPane=panel.querySelector('.module-chat-document'),docStage=panel.querySelector('.module-chat-document-stage'),docTitle=panel.querySelector('[data-chat-doc-title]'),docState=panel.querySelector('[data-chat-doc-state]'),docNow=panel.querySelector('[data-chat-doc-now]'),docOffice=panel.querySelector('[data-chat-doc-office]');
 let taskFiles=null,docChange=null,docShown='',docHidden=false,docRequest=null,docChanges=null;
 let root=null,button=null,opened=false,state=null,timer=null,sequence=0,sending=false,fileBusy=false,signature=null,selected='',pendingRequest=null,fileChoiceInitialized=false,draftHydrated=false,draftTimer=null,draftTouched=false,draftChain=Promise.resolve(),renderedKeys=[],liveHtml='',shownRequest='',writtenRequest='',modelPaintKey='',selectionKey='',thinkingKey='',thinkingButton=null;
 let models=[],modelsVersion=0,confirmedSettings=null,saveChain=Promise.resolve(),saveSerial=0,chosenModel='',chosenEffort='',modelLoading=false,modelSaving=false,modelError='',modelSequence=0;
 const draftKey='lectio-module-chat-draft:'+moduleKey;
 try{input.value=moduleChatDrafts.get(moduleKey)||localStorage.getItem(draftKey)||localStorage.getItem('lectio-module-chat-draft:'+module.url)||''}catch(e){input.value=moduleChatDrafts.get(moduleKey)||''}
 try{draftTouched=localStorage.getItem(draftKey+':pending')==='1'}catch{}
 const saveDraft=()=>{draftTouched=true;moduleChatDrafts.set(moduleKey,input.value);try{localStorage.setItem(draftKey,input.value);localStorage.setItem(draftKey+':pending','1')}catch(e){}clearTimeout(draftTimer);draftTimer=setTimeout(()=>{const body={url:module.url,draft:moduleChatDrafts.get(moduleKey)||''};draftChain=(moduleChatDraftQueues.get(moduleKey)||Promise.resolve()).catch(()=>{}).then(()=>api('module-memory-save',body)).then(()=>{if(moduleChatDrafts.get(moduleKey)===body.draft)try{localStorage.removeItem(draftKey+':pending')}catch{}}).catch(e=>{status.textContent='Kladden er ikke gemt i appen: '+e.message});moduleChatDraftQueues.set(moduleKey,draftChain)},300)};
 function updateSend(){
  const unavailable=!!(models.length&&chosenModel&&!models.some(m=>m.id===chosenModel));
  send.disabled=!state||sending||fileBusy||modelLoading||!!state?.busy||!(input.value.trim()||pasted.length)||unavailable;
  // A model the connection no longer offers keeps the button grey for good; the reason stood only inside the closed model menu.
  if(unavailable&&state&&!status.textContent){status.textContent=modelError||'Den valgte model er ikke tilgængelig. Vælg en anden model.';status.classList.toggle('is-error',true)}
 }
 input.oninput=()=>{saveDraft();fitInput();updateSend()};
 function fitInput(){input.style.height='auto';input.style.height=Math.min(200,input.scrollHeight)+'px'}
 // Pictures put in the message with ⌘V (a screenshot of a slide) or dropped on it: made at most 2560 px wide and sent as PNG.
 function paintPasted(){
  pastedBox.hidden=!pasted.length;
  pastedBox.innerHTML=pasted.map(p=>`<figure><img src="${esc(p.url)}" alt="${esc(p.name)}"><button type="button" class="module-chat-pasted-remove" data-pasted-remove="${esc(p.id)}" aria-label="Fjern ${esc(p.name)}" title="Fjern billedet">${ico('close')}</button></figure>`).join('');
  pastedBox.querySelectorAll('[data-pasted-remove]').forEach(b=>b.onclick=()=>{const gone=pasted.find(p=>p.id===b.dataset.pastedRemove);pasted=pasted.filter(p=>p!==gone);paintPasted();input.focus()});
  updateSend();
 }
 async function pictureData(file){
  const bitmap=await createImageBitmap(file).catch(()=>{throw Error((file.name||'Billedet')+' kan ikke læses som billede. Gem det som PNG eller JPG, og prøv igen.')}),scale=Math.min(1,2560/Math.max(bitmap.width,bitmap.height));
  const canvas=document.createElement('canvas');canvas.width=Math.max(1,Math.round(bitmap.width*scale));canvas.height=Math.max(1,Math.round(bitmap.height*scale));
  canvas.getContext('2d').drawImage(bitmap,0,0,canvas.width,canvas.height);bitmap.close?.();
  const blob=await new Promise((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(Error('Billedet kunne ikke læses')),'image/png'));
  if(blob.size>10000000)throw Error('Billedet er for stort. Tag et mindre udsnit.');
  const data=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]);reader.onerror=reject;reader.readAsDataURL(blob)});
  return {data,url:'data:'+blob.type+';base64,'+data};  // the page allows data: pictures, not blob:
 }
 async function addPictures(files){
  const room=6-pasted.length;if(room<=0)return toast('Sæt højst 6 billeder ind i én besked');
  if(files.length>room)toast('Sæt højst 6 billeder ind i én besked');
  let whole=true;picturesIn++;
  for(const file of files.slice(0,room)){
   try{const made=await pictureData(file);pasted.push({id:crypto.randomUUID(),name:'Billede '+(pasted.length+1),...made})}
   catch(e){whole=false;toast(e.message||'Billedet kunne ikke læses')}
  }
  picturesIn--;paintPasted();input.focus();
  // Send pressed meanwhile (⌘V and Enter): the message goes now, with its picture; not if one could not be read.
  if(!whole)sendWhenIn=false;
  if(!picturesIn&&sendWhenIn){sendWhenIn=false;form.requestSubmit()}
 }
 const pictureFiles=list=>[...(list||[])].filter(f=>/^image\//.test(f.type));
 panel.addEventListener('paste',e=>{
  if(docPane?.contains(e.target))return;  // the document shown beside the chat keeps its own paste
  const files=pictureFiles(e.clipboardData?.files);if(!files.length)return;
  e.preventDefault();addPictures(files);
 });
 form.addEventListener('dragover',e=>{if([...(e.dataTransfer?.types||[])].includes('Files')){e.preventDefault();e.dataTransfer.dropEffect='copy'}});
 form.addEventListener('drop',e=>{const files=pictureFiles(e.dataTransfer?.files);if(!files.length)return;e.preventDefault();addPictures(files)});
 function paintModels(){
  // Polling repaints every second while the AI works; skip the menus unless their inputs changed.
  const key=[modelsVersion,chosenModel,chosenEffort,modelLoading,!!state?.busy,modelError,state?.uses_default,state?.default_model,state?.default_reasoning_effort].join('|');
  if(key!==modelPaintKey){
   modelPaintKey=key;
   const choice=models.find(m=>m.id===chosenModel),busy=modelLoading||!!state?.busy;modelLabel.textContent=choice?.name||chosenModel||'GPT-6.1-Sol';
   effortLabel.textContent=reasoningLabel(chosenEffort||choice?.reasoning_effort||'medium');effortLabel.hidden=!!choice&&!choice.reasoning_efforts?.length;
   effortMenu.innerHTML=moduleChatEffortChipsHtml(choice,chosenEffort,busy);
   effortMenu.querySelectorAll('[data-chat-effort-choice]').forEach(b=>b.onclick=()=>chooseSettings(chosenModel,b.dataset.chatEffortChoice,false,true));
   modelMenu.innerHTML=moduleModelDefaultOption(models,state,busy)+moduleChatModelMenuHtml(models,chosenModel,{loading:modelLoading,error:modelError,disabled:!!state?.busy});
   modelMenu.querySelectorAll('[data-chat-model-choice]').forEach(b=>b.onclick=()=>chooseModel(b.dataset.chatModelChoice));
   const standard=modelMenu.querySelector('[data-chat-use-default]');if(standard)standard.onclick=()=>chooseSettings(state.default_model,state.default_reasoning_effort,true,true);
   modelMenu.querySelector('[data-chat-model-refresh]').onclick=()=>loadModels(true);
  }
  updateSend();
 }
 async function loadModels(force=false){
  if(modelLoading||models.length&&!force)return;
  const own=++modelSequence;modelLoading=true;modelError='';paintModels();
  try{const catalog=await api('module-chat-models',{refresh:force},30000);if(own!==modelSequence)return;models=catalog.models||[];modelsVersion++;chosenModel=state?.model||chosenModel||catalog.default_model||'';chosenEffort=(state?.model===chosenModel?state.reasoning_effort:'')||chosenEffort||models.find(m=>m.id===chosenModel)?.reasoning_effort||'';if(chosenModel&&!models.some(m=>m.id===chosenModel))modelError='Den valgte model er ikke tilgængelig på din forbindelse. Vælg en anden.'}
  catch(e){if(own===modelSequence)modelError=e.message}
  finally{if(own===modelSequence){modelLoading=false;paintModels()}}
 }
 async function chooseModel(ident){
  return chooseSettings(ident,models.find(m=>m.id===ident)?.reasoning_effort||'');
 }
 // The choice shows at once and saves in the background, in order; only the newest answer is painted.
 // A new model keeps the picker open so its thinking level can be adjusted right below.
 async function chooseSettings(ident,effort,useDefault=false,close=false){
  if(state?.busy||!models.some(m=>m.id===ident))return;
  if(close)modelPicker.open=false;
  if(ident===chosenModel&&effort===chosenEffort&&(state?.uses_default===true)===useDefault)return;
  confirmedSettings??={model:chosenModel,effort:chosenEffort,uses_default:state?.uses_default};
  chosenModel=ident;chosenEffort=effort;if(state)state={...state,model:ident,reasoning_effort:effort,uses_default:useDefault};
  modelError='';modelSaving=true;sequence++;clearTimeout(timer);paintModels();
  const own=++saveSerial,body={url:module.url,...(useDefault?{use_default:true}:{model:ident,...(effort?{reasoning_effort:effort}:{})})};
  const request=saveChain.catch(()=>{}).then(()=>api('module-chat-settings',body,30000));saveChain=request;
  try{const value=await request;if(own!==saveSerial)return;confirmedSettings=null;modelSaving=false;paint(value)}
  catch(e){
   if(own!==saveSerial)return;
   const back=confirmedSettings;confirmedSettings=null;modelSaving=false;chosenModel=back.model;chosenEffort=back.effort;
   if(state)state={...state,model:back.model,reasoning_effort:back.effort,uses_default:back.uses_default};
   modelError='Valget kunne ikke gemmes: '+e.message;status.textContent=modelError;status.classList.toggle('is-error',true);paintModels();
  }
 }
 const messageHtml=(m,fresh)=>`<article class="module-chat-message ${m.role==='user'?'from-user':'from-assistant'}${fresh?' is-new':''}"><span>${m.role==='user'?'Dig':esc(m.model_name||'Modulchat')}</span><div>${m.role==='user'?`${(m.images||[]).filter(i=>i.url).length?`<div class="module-chat-user-pictures">${m.images.filter(i=>i.url).map(i=>`<img src="${esc(i.url)}" alt="${esc(i.name||'Billede')}" loading="lazy">`).join('')}</div>`:''}${m.content?`<p class="module-chat-user-text">${esc(m.content)}</p>`:''}`:moduleChatMarkup(m.content)}</div>${(m.citations||[]).length?`<details class="module-chat-citations"><summary>${ico('book')}<span>${m.citations.length} ${m.citations.length===1?'kilde':'kilder'}</span></summary><div>${m.citations.map(s=>`<details><summary>${esc(s.title)}</summary>${s.notice?`<small>${esc(s.notice)}</small>`:''}<div>${answerMarkup(s.text||s.error||'Kilden indeholder ikke læsbar tekst.')}</div></details>`).join('')}</div></details>`:''}${(m.changes||[]).map(f=>`<button class="btn module-chat-changed-file" data-chat-open-file="${esc(f.file_id)}" ${f.mode!=='live'&&isWordFile(f.name)?`data-chat-file-name="${esc(f.name)}"`:f.mode!=='live'&&isSheetFile(f.name)?`data-chat-sheet-name="${esc(f.name)}"`:''}>${ico('file')} ${f.mode==='live'?'Vis i '+esc(f.app):(chatShows(f.name)?'Vis ':'Åbn ')+esc(f.name)}</button>${f.created?'':`<button class="btn module-chat-before" data-chat-open-before="${esc(f.id)}">${f.mode==='live'?'Se indhold før rettelsen':'Se tidligere version'}</button>`}<small class="module-chat-saved ${f.error?'is-partial':''}">${f.error?'Delvist rettet · se beskeden ovenfor':f.created?'Ny fil · gemt blandt modulets filer':f.mode==='live'?'Rettet i den åbne '+esc(f.app)+'-fil':'Gemt · tidligere version bevaret'}</small>`).join('')}</article>`;
 function paint(value){
  state=value;
  if(!draftHydrated){if(!draftTouched&&state.draft!==undefined)input.value=state.draft;else if(draftTouched)saveDraft();draftHydrated=true}
  if(!fileChoiceInitialized){try{selected=state.default_file??localStorage.getItem(draftKey+':file')??''}catch(e){selected=state.default_file||''}fileChoiceInitialized=true}
  if(pendingRequest&&state.messages.some(m=>m.role==='user'&&m.request_id===pendingRequest.id)){const left=input.value.trim();if(left&&(left===pendingRequest.text||left.startsWith(pendingRequest.text+'\n')&&pendingRequest.text)){input.value=left.slice(pendingRequest.text.length).trimStart();saveDraft()}pendingRequest=null}
  // Only new messages are rendered and appended; earlier answers keep their DOM, scroll and open sources.
  const messages=state.messages||[],keys=messages.map((m,i)=>[m.id||m.request_id||i,m.role,(m.content||'').length,(m.citations||[]).length,(m.changes||[]).length].join('|')),next=keys.join('\n');
  if(next!==signature){
   const first=signature===null,appended=renderedKeys.length>0&&keys.length>renderedKeys.length&&renderedKeys.every((k,i)=>k===keys[i]);
   const added=appended?messages.slice(renderedKeys.length):[],reply=added[added.length-1];
   if(appended)thread.insertAdjacentHTML('beforeend',added.map(m=>messageHtml(m,!(m.role==='user'&&m.request_id===shownRequest))).join(''));
   else thread.innerHTML=messages.map(m=>messageHtml(m,false)).join('');
   signature=next;renderedKeys=keys;paintLive();
   const last=thread.lastElementChild;
   // Only the reply to the message sent from here, once; a conversation that is opened stands as it is.
   const written=reply?.role==='assistant'&&!!reply.request_id&&reply.request_id===shownRequest&&writtenRequest!==shownRequest&&!!moduleChatWriteOut(last,reply.content||'',log);
   if(written)writtenRequest=shownRequest;
   // A file the chat made on request (a new Word document or PowerPoint) is the chat's work file at once: it is shown
   // beside the conversation, and what is asked for next is changed in it. Not another file's earlier version.
   const made=reply?.role==='assistant'&&!!reply.request_id&&reply.request_id===shownRequest?(reply.changes||[]).find(f=>f.created):null;
   if(made){selected=made.file_id;docHidden=false;docChange=null;docChanges=null;try{localStorage.setItem(draftKey+':file',selected)}catch(e){}}
   if(first)scrollLog(log.scrollHeight,true);
   else if(appended&&last?.classList?.contains('from-assistant')){if(!written)scrollLog(last.offsetTop-12)}
   else if(appended)scrollLog(log.scrollHeight);
  }else paintLive();
  status.textContent=state.error||'';status.classList.toggle('is-error',!!state.error);
  stop.hidden=!state.busy;
  if(!modelSaving&&state.model){chosenModel=state.model;chosenEffort=state.reasoning_effort||models.find(m=>m.id===chosenModel)?.reasoning_effort||''}paintModels();
  const selection=[state.model,state.reasoning_effort,state.uses_default,state.default_model,state.default_reasoning_effort].join('|');
  if(selection!==selectionKey){selectionKey=selection;root?.querySelector('.module-generation-model-control')?.refreshModelSelection?.(state)}
  const options='<option value="">Find filen ud fra min besked</option>'+(state.files||[]).map(f=>`<option value="${esc(f.id)}">${esc(f.label)} · ${esc(f.name)}</option>`).join('');
  if(setHTML(select,options))select.value=selected
  if(state.selected_file)selected=state.selected_file;
  if(selected&&!(state.files||[]).some(f=>f.id===selected))selected=(state.files||[]).some(f=>f.id===state.default_file)?state.default_file:'';
  select.value=selected;showFile();paintTasks();
  // A correction the chat has just made in the shown document is drawn at once, at the place the student was reading.
  const changes=(state.messages||[]).flatMap(m=>(m.changes||[]).filter(f=>f.file_id===selected).map(f=>f.id)).join('|'),count=text=>text?text.split('|').length:0,corrected=docChanges!==null&&changes!==docChanges&&count(changes)>=count(docChanges);
  docChanges=changes;
  if(docState){docState.textContent=state.busy&&selected?'Arbejder i dokumentet …':corrected?'Rettet lige nu':docState.textContent==='Arbejder i dokumentet …'?'':docState.textContent}
  showDocument(corrected?null:docChange,corrected);
 }
 // The module's tasks and their documents (answer first, then the task sheet), for the picker in the composer.
 function chatShows(name){return /\.(?:docx?|xlsx)$/i.test(String(name||''))}
 function taskEntries(){
  const known=new Map((state?.files||[]).map(f=>[f.id,f])),entries=[];
  const add=(f,role)=>{const file=known.get(f?.file_id);if(file&&!entries.some(e=>e.id===file.id))entries.push({id:file.id,title:f.title||file.label||file.name,role,format:f.format||(/\.xlsx?$/i.test(file.name)?'Excel':/\.pptx?$/i.test(file.name)?'PowerPoint':'Word'),name:file.name})};
  const titles=[...new Set([...(taskFiles?.tasks||[]).map(t=>t.title),...(taskFiles?.answers||[]).map(f=>f.title),...(taskFiles?.worksheets||[]).map(f=>f.title)])];
  for(const title of titles){
   for(const f of taskFiles?.answers||[])if(f.title===title)add(f,f.draft?'Besvarelse · kladde':'Besvarelse');
   for(const f of taskFiles?.worksheets||[])if(f.title===title)add(f,'Opgaveark');
  }
  return entries;
 }
 function paintTasks(){
  if(!taskPicker)return;
  const entries=taskEntries(),current=entries.find(e=>e.id===selected);
  taskPicker.hidden=!entries.length;taskPicker.classList.toggle('has-task',!!current);
  taskLabel.textContent=current?current.title+' · '+current.role:'Hele modulet';taskLabel.title=taskLabel.textContent;
  input.placeholder=current?'Bed om en ændring i '+current.title+' …':module.assignment?'Spørg til opgaven …':'Spørg til modulet …';
  const choice=(id,title,note)=>`<button type="button" class="module-chat-model-choice" data-chat-task="${esc(id)}" aria-pressed="${id===(current?.id||'')}"><span><strong>${esc(title)}</strong><small>${esc(note)}</small></span></button>`;
  if(setHTML(taskMenu,choice('','Hele modulet','Spørg uden at arbejde i et dokument')+entries.map(e=>choice(e.id,e.title,e.role+' · '+e.format+' · rettes direkte i dokumentet')).join('')))
   taskMenu.querySelectorAll('[data-chat-task]').forEach(b=>b.onclick=()=>{taskPicker.open=false;chooseFile(b.dataset.chatTask)});
 }
 async function loadTasks(){
  try{const result=await api('module-task-files',{url:module.url},30000);if(!panel.isConnected)return;taskFiles=result;paintTasks()}catch{}
 }
 // The chosen document is the chat's work file: it is shown beside the conversation, and what is asked for is changed in it.
 function chooseFile(id){
  selected=id||'';docHidden=false;select.value=selected;showFile();paintTasks();
  docChanges=(state?.messages||[]).flatMap(m=>(m.changes||[]).filter(f=>f.file_id===selected).map(f=>f.id)).join('|');
  if(docState)docState.textContent='';
  try{localStorage.setItem(draftKey+':file',selected)}catch(e){}
  api('module-memory-save',{url:module.url,file_id:selected}).catch(e=>{status.textContent=e.message});
  showDocument();input.focus();
 }
 // Word as its pages and Excel as its grid, inside the chat: no other window opens. `change` shows the version kept
 // from before one of the chat's corrections; `fresh` draws the document again after a correction.
 async function showDocument(change=null,fresh=false){
  if(!docPane)return;
  const file=state?.files?.find(f=>f.id===selected),usable=opened&&!!file&&!file.live&&chatShows(file.name)&&!docHidden;
  panel.classList.toggle('has-document',usable);docPane.hidden=!usable;
  if(!usable){docShown='';docChange=null;docRequest=null;docPane._request=null;docStage.replaceChildren?.();return}
  const key=file.id+'|'+(change?.id||'');docChange=change;
  if(key===docShown&&!fresh)return;
  const again=key===docShown,top=again?docStage.scrollTop:0,request={};
  docShown=key;docRequest=request;docPane._request=request;
  docTitle.textContent=(change?'Før rettelsen · ':'')+file.name;docTitle.title=file.name;docNow.hidden=!change;
  if(docOffice){const app=/\.xlsx?$/i.test(file.name)?'Excel':'Word';docOffice.textContent='Åbn i '+app;docOffice.title=(change?'Åbn den tidligere version i ':'Åbn filen i ')+app}
  if(!again)docStage.innerHTML=`<div class="document-loading" role="status">${thinkDots(chosenModel||state?.model)}Henter dokumentet …</div>`;
  const body={url:module.url,file_id:file.id,...(change?{change_id:change.id}:{})};
  try{
   if(fresh&&typeof documentPreviews!=='undefined'&&typeof documentPreviewKey==='function')documentPreviews.delete(documentPreviewKey('module-file-preview',body));
   const result=await (!fresh&&!change&&typeof documentPreviewFetch==='function'?documentPreviewFetch('module-file-preview',body):api('module-file-preview',body,180000));
   if(docRequest!==request||!panel.isConnected)return;
   if(result.sheets){
    const reader=document.createElement('div');reader.className='module-excerpt-reader sheet-reader';reader.tabIndex=0;
    docStage.replaceChildren(reader);docStage.classList.add('is-sheet');mountSpreadsheetContent(reader,result.sheets);
   }else{
    const total=result.pages.length;docStage.classList.remove('is-sheet');
    docStage.innerHTML=result.pages.map(page=>`<figure class="document-page" data-document-page="${page.page}" style="--ratio:${page.width}/${page.height}"><div class="document-sheet"><img class="is-loaded" src="${esc(page.vector||page.image)}"${page.vector?` data-fallback="${esc(page.image)}"`:''} alt="Side ${page.page}" decoding="async"></div><figcaption>Side ${page.page} af ${total}</figcaption></figure>`).join('');
    docStage.querySelectorAll('.document-page img').forEach(img=>img.addEventListener('error',()=>{if(img.dataset.fallback){img.src=img.dataset.fallback;delete img.dataset.fallback}}));
    if(typeof paintDocumentText==='function')paintDocumentText(docPane,docStage,result.pages,request);
   }
   docStage.scrollTop=top;
  }catch(e){
   if(docRequest!==request)return;
   docShown='';docStage.innerHTML=`<div class="document-loading" role="alert">${esc(e.message)} <button type="button" class="btn" data-chat-doc-retry>Prøv igen</button></div>`;
   const retry=docStage.querySelector('[data-chat-doc-retry]');if(retry)retry.onclick=()=>showDocument(change,true);
  }
 }
 // An empty chat has no text in the middle: the composer sits centred with prompts built on the lesson's book sections, and glides down with the first message.
 function paintStarters(){
  const empty=!(state?.messages||[]).length&&!pendingRequest?.shown&&!sending&&!state?.busy;
  panel.classList.toggle('is-empty',empty);
  const html=empty?(state?.book_prompts||[]).map(p=>`<button type="button" data-chat-suggestion data-chat-prompt="${esc(p.prompt)}" title="${esc(p.prompt)}">${ico('book')}<span>${esc(p.label)}</span></button>`).join(''):'';
  setHTML(starters,html);starters.hidden=!html;
 }
 function scrollLog(top,instant=false){if(instant)log.style.scrollBehavior='auto';log.scrollTop=top;if(instant)log.style.scrollBehavior=''}
 // The sent message and a typing indicator appear at once, before the server has answered.
 function paintLive(){
  paintStarters();paintThinking();
  const waiting=pendingRequest?.shown&&!(state?.messages||[]).some(m=>m.role==='user'&&m.request_id===pendingRequest.id);
  const html=(waiting?`<article class="module-chat-message from-user is-new"><div>${(pendingRequest.urls||[]).length?`<div class="module-chat-user-pictures">${pendingRequest.urls.map(u=>`<img src="${esc(u)}" alt="Billede">`).join('')}</div>`:''}${pendingRequest.text?`<p class="module-chat-user-text">${esc(pendingRequest.text)}</p>`:''}</div></article>`:'')+(sending||state?.busy?`<div class="module-chat-typing">${thinkDots(chosenModel||state?.model)}<span>${esc(state?.busy&&state.status||'Sender …')}</span></div>`:'');
  if(html===liveHtml)return;
  const bottom=log.scrollHeight-log.scrollTop-log.clientHeight<120;liveHtml=html;live.innerHTML=html;if(bottom||waiting)scrollLog(log.scrollHeight);
 }
 // The chat button and the heading think while the agent works (chatThinkingIcon), with the same model as the typing
 // line above. Drawn again only when that changes, so the poll does not restart the mark's motion.
 function paintThinking(){
  const known=!!state,working=sending||(known?!!state.busy:moduleChatWorking.has(module.url));
  // While the server works, its own model; just sent, the model chosen here (paint takes state.model over after this).
  const model=working?(state?.busy&&state.model)||chosenModel||state?.model||moduleChatWorking.get(module.url)||'':'';
  if(working)moduleChatWorking.set(module.url,model);else if(known)moduleChatWorking.delete(module.url);
  const key=working?'think|'+model:'idle',changed=key!==thinkingKey;
  if(!changed&&button===thinkingButton)return;
  thinkingKey=key;thinkingButton=button;
  const icon=working?chatThinkingIcon(model):chatgptIcon();
  if(button){button.dataset.idleTitle??=button.title||'';button.title=working?'Chatten arbejder …':button.dataset.idleTitle;button.classList.toggle('is-thinking',working);button.innerHTML=icon}
  const mark=changed&&panel.querySelector('.module-chat-title')?.firstElementChild;if(mark)mark.outerHTML=icon;
 }
 // A closed chat still follows its agent, more slowly, so the button stops thinking when the reply is there. It lets
 // go when the button is gone or the module's window is closed; opened again, the module looks once more.
 function follow(ms){
  clearTimeout(timer);
  const shown=!!button?.isConnected&&button.closest?.('dialog')?.open!==false;
  if(panel.isConnected&&(opened||shown))timer=setTimeout(load,opened?ms:Math.max(ms,1500));
 }
 async function load(){
  const own=++sequence;
  // A chat that never loaded (the app was busy) kept its send button dead until it was closed and opened again: it tries again.
  try{const value=await api('module-chat',{url:module.url},15000);if(own!==sequence||!panel.isConnected)return;paint(value)}catch(e){if(own===sequence){status.textContent=e.message;if(!state&&opened)follow(3000)}}
  followOn();
 }
 // What puts the reading of the chat aside (a file attached, an Office file connected, a stop that did not get through, a
 // new model) takes it up again: otherwise an answer under way was never shown, until the chat was closed and opened.
 function followOn(){if(state?.busy)follow(700)}
 function toggle(force){
  opened=force===undefined?!opened:force;panel.hidden=!opened;root?.classList.toggle('module-chat-open',opened);button?.setAttribute('aria-expanded',String(opened));
  clearTimeout(timer);sequence++;
  if(opened){if(!panel.open)panel.showModal();load();loadModels();loadTasks();showDocument();input.focus()}
  else{modelPicker.open=false;filePicker.open=false;if(taskPicker)taskPicker.open=false;if(panel.open)panel.close();if(button?.isConnected)button.focus({preventScroll:true});if(state?.busy)follow(1500)}
 }
 form.onsubmit=async e=>{
  e.preventDefault();if(picturesIn){sendWhenIn=true;return}const text=input.value.trim(),pictures=pasted.slice(),pictureKey=pictures.map(p=>p.id).join();if(!(text||pictures.length)||send.disabled||sending||fileBusy||modelLoading||state?.busy)return;
  const requestId=pendingRequest?.text===text&&pendingRequest.pictureKey===pictureKey&&pendingRequest.model===chosenModel&&pendingRequest.effort===chosenEffort?pendingRequest.id:crypto.randomUUID();pendingRequest={id:requestId,text,pictureKey,urls:pictures.map(p=>p.url),model:chosenModel,effort:chosenEffort};
  sending=true;sequence++;send.disabled=true;status.textContent='';status.classList.toggle('is-error',false);clearTimeout(timer);
  pendingRequest.shown=true;shownRequest=requestId;input.value='';fitInput();modelPicker.open=false;filePicker.open=false;if(taskPicker)taskPicker.open=false;if(selected&&docState)docState.textContent='Arbejder i dokumentet …';paintLive();
  clearTimeout(draftTimer);await (moduleChatDraftQueues.get(moduleKey)||draftChain).catch(()=>{});
  // The lesson may be closed and opened again meanwhile: what is written there is the draft now, not this panel's empty field.
  const newer=()=>{const draft=(moduleChatDrafts.get(moduleKey)||'').trim();return draft===text?'':draft};
  try{
   const value=await api('module-chat-send',{url:module.url,message:text,...(pictures.length?{images:pictures.map(p=>({data:p.data}))}:{}),file_id:selected,...(selected?{direct:true}:{}),request_id:requestId,...(state?.uses_default===true?{use_default:true}:{}),...(chosenModel?{model:chosenModel}:{}),...(chosenEffort?{reasoning_effort:chosenEffort}:{})},30000);
   if(!input.value.trim()&&!newer())saveDraft();
   pasted=pasted.filter(p=>!pictures.includes(p));paintPasted();
   paint(value);follow(500);
  }catch(e){
   // What was written meanwhile stands under the message that did not go: neither is lost.
   pendingRequest.shown=false;input.value=[text,input.value.trim()||newer()].filter(Boolean).join('\n');saveDraft();fitInput();status.textContent=e.message;status.classList.add('is-error');if(opened&&panel.isConnected)timer=setTimeout(load,1200)}
  finally{sending=false;paintLive();updateSend()}
 };
 input.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();form.requestSubmit()}};
 function showFile(){const f=state?.files?.find(f=>f.id===selected),label=panel.querySelector('[data-chat-current-file]');label.textContent=f?(f.live?f.live.app+' · ':'')+f.name:'';label.title=label.textContent;filePicker.classList.toggle('has-file',!!f)}
 select.onchange=()=>chooseFile(select.value);
 panel.querySelector('[data-chat-doc-close]').onclick=()=>{docHidden=true;showDocument()};
 // The shown document in the Office program itself: the file kept among the module's files, or the version from before a correction.
 if(docOffice)docOffice.onclick=async()=>{
  const body={url:module.url,...(docChange?{change_id:docChange.id}:{file_id:selected})};docOffice.disabled=true;
  try{await api('module-chat-open-file',body,60000)}catch(e){toast(e.message)}finally{docOffice.disabled=false}
 };
 docNow.onclick=()=>showDocument(null,true);
 panel.querySelector('[data-chat-close]').onclick=()=>toggle(false);
 function closePicker(){const picker=modelPicker.open?modelPicker:filePicker.open?filePicker:taskPicker?.open?taskPicker:null;if(!picker)return false;picker.open=false;picker.querySelector('summary').focus();return true}
 // Reopening the dialog would otherwise replay the entrance of every message added this session.
 thread.addEventListener('animationend',e=>e.target.classList?.remove('is-new'));
 modelPicker.addEventListener('toggle',()=>{if(modelPicker.open)filePicker.open=false});filePicker.addEventListener('toggle',()=>{if(filePicker.open){modelPicker.open=false;taskPicker.open=false}});taskPicker.addEventListener('toggle',()=>{if(taskPicker.open){modelPicker.open=false;filePicker.open=false}});modelPicker.addEventListener('toggle',()=>{if(modelPicker.open)taskPicker.open=false});
 starters.addEventListener('click',e=>{const target=e.target.closest?.('[data-chat-suggestion]');if(!target)return;input.value=target.dataset.chatPrompt||target.textContent;input.oninput();saveDraft();input.focus();input.setSelectionRange(input.value.length,input.value.length)});
 log.addEventListener('click',async e=>{
  const target=e.target.closest?.('[data-chat-suggestion],[data-chat-open-file],[data-chat-open-before]');if(!target)return;
  if(target.matches('[data-chat-suggestion]')){input.value=target.dataset.chatPrompt||target.textContent;input.oninput();saveDraft();input.focus();input.setSelectionRange(input.value.length,input.value.length);return}
  const changed=(state?.messages||[]).flatMap(m=>m.changes||[]).find(f=>target.dataset.chatOpenBefore?f.id===target.dataset.chatOpenBefore:f.file_id===target.dataset.chatOpenFile);
  const here=changed&&changed.mode!=='live'&&chatShows(changed.name)&&(state?.files||[]).some(f=>f.id===changed.file_id&&!f.live);
  if(here){
   if(selected!==changed.file_id||docHidden)chooseFile(changed.file_id);
   if(target.dataset.chatOpenBefore)showDocument(changed,true);else if(docNow&&!docNow.hidden)showDocument(null,true);
   return;
  }
  if(target.dataset.chatFileName){showDocumentPreview(module.url,target.dataset.chatOpenFile,target.dataset.chatFileName);return}
  if(target.dataset.chatSheetName&&target.dataset.chatOpenFile){const file={url:module.url,file_id:target.dataset.chatOpenFile};showSpreadsheetPreview(target.dataset.chatSheetName,{preview:['module-file-preview',file],open:['module-chat-open-file',file]});return}
  try{await api('module-chat-open-file',{url:module.url,...(target.dataset.chatOpenFile?{file_id:target.dataset.chatOpenFile}:{change_id:target.dataset.chatOpenBefore})})}catch(err){toast(err.message)}
 });
 panel.addEventListener('cancel',e=>{e.preventDefault();if(!closePicker())toggle(false)});
 panel.addEventListener('keydown',e=>{if(e.key==='Escape'&&(modelPicker.open||filePicker.open)){e.preventDefault();e.stopPropagation();closePicker()}});
 panel.addEventListener('click',e=>{if(!modelPicker.contains(e.target))modelPicker.open=false;if(!filePicker.contains(e.target))filePicker.open=false;if(taskPicker&&!taskPicker.contains(e.target))taskPicker.open=false;if(e.target===panel){const r=panel.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)toggle(false)}});
 stop.onclick=async()=>{stop.disabled=true;sequence++;try{paint(await api('module-chat-cancel',{url:module.url}));clearTimeout(timer);timer=setTimeout(load,600)}catch(e){status.textContent=e.message;followOn()}finally{stop.disabled=false}};
 panel.querySelectorAll('[data-chat-office]').forEach(b=>b.onclick=async()=>{
  b.disabled=true;status.textContent='Forbinder '+b.dataset.chatOffice+' …';status.classList.remove('is-error');
  try{
   const result=await api('module-chat-office-list',{app:b.dataset.chatOffice},180000),picker=panel.querySelector('.module-chat-office-picker'),targets=panel.querySelector('[data-chat-office-target]');
   if(!result.documents.length)throw Error('Åbn den fil, du vil arbejde i, i '+b.dataset.chatOffice+', og prøv igen.');
   targets.innerHTML=result.documents.map(t=>`<option value="${esc(t.id)}" title="${esc(t.full_name)}">${esc(t.name)}${t.saved?'':' · ikke-gemte ændringer'}</option>`).join('');picker.hidden=false;status.textContent='Vælg den åbne fil, der skal høre til modulet.';
  }catch(e){status.textContent=e.message;status.classList.add('is-error')}finally{b.disabled=false}
 });
 panel.querySelector('[data-chat-office-connect]').onclick=async()=>{
  const b=panel.querySelector('[data-chat-office-connect]');if(fileBusy)return;fileBusy=true;sequence++;clearTimeout(timer);b.disabled=true;send.disabled=true;status.textContent='Læser den åbne fil …';
  try{paint(await api('module-chat-office-connect',{url:module.url,target_id:panel.querySelector('[data-chat-office-target]').value},60000));try{localStorage.setItem(draftKey+':file',selected)}catch(e){}panel.querySelector('.module-chat-office-picker').hidden=true;filePicker.open=false;status.textContent='Forbundet. Agenten kan nu rette direkte i den åbne fil.';input.focus()}catch(e){status.textContent=e.message;status.classList.add('is-error')}finally{fileBusy=false;b.disabled=false;input.oninput();followOn()}
 };
 panel.querySelector('[data-chat-upload]').onclick=()=>panel.querySelector('[data-chat-upload-input]').click();
 panel.querySelector('[data-chat-upload-input]').onchange=async e=>{
  const file=e.target.files[0];e.target.value='';if(!file)return;
  if(file.size>25000000)return toast('Filen må højst være 25 MB');
  if(fileBusy)return;fileBusy=true;sequence++;clearTimeout(timer);send.disabled=true;const upload=panel.querySelector('[data-chat-upload]');upload.disabled=true;status.textContent='Gemmer arbejdsfil …';
  try{const data=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=reject;reader.readAsDataURL(file)});paint(await api('module-chat-upload',{url:module.url,name:file.name,data},60000));status.textContent='Arbejdsfilen er klar';input.focus()}catch(e){status.textContent=e.message||'Filen kunne ikke læses'}finally{fileBusy=false;upload.disabled=false;input.oninput();followOn()}
 };
 send.disabled=!input.value.trim();
 // A new button (the toolbar is drawn again) shows at once whether the agent works; a chat that was working when its
 // window was last shown is looked at again, so the button follows it to the end.
 return {panel,attach(r,b){root=r;button=b;root.classList.toggle('module-chat-open',opened);button.setAttribute('aria-expanded',String(opened));paintThinking();if(opened&&!panel.open){panel.showModal();clearTimeout(timer);load();loadModels()}else if(!opened&&!state&&moduleChatWorking.has(module.url))load();else if(!opened&&state?.busy)follow(1500)},toggle,
  modelSettingsChanged(data){sequence++;clearTimeout(timer);chosenModel=data.model;chosenEffort=data.reasoning_effort||'';if(state)state={...state,...data};paintModels();followOn()}};
}

function moduleDetailView(m,actions,meta=''){
 return `<div class="module-detail-content" data-module-context="${esc(m.url)}"><div class="module-overview-meta"><div class="module-session-actions">${meta}</div></div><div class="module-organized"><div class="module-reading">${m.error?`<p class="notice">${esc(m.error)}</p>`:''}${moduleReadingContent(m,moduleTasksPanel(m,'tasks'),'',true)}</div></div></div>`;
}

function bindOpenModuleControls(view){
 bindModuleFeedback($('#detailBody'));
 bindModuleChapter($('#detailBody'));
 if(typeof bindModuleChat==='function')bindModuleChat(view);
 if(typeof bindModuleWritingStyle==='function')bindModuleWritingStyle(view);
 if(typeof bindModuleRecording==='function')bindModuleRecording(view);
 if(typeof bindModuleAnswerLanguage==='function')bindModuleAnswerLanguage(view);
 if(typeof bindModuleGenerationModel==='function')bindModuleGenerationModel(view);
 if(typeof window!=='undefined'&&window.addEventListener&&!bindOpenModuleControls.resizeBound){
  bindOpenModuleControls.resizeBound=true;
  window.addEventListener('resize',()=>{$('#detailBody')?.querySelectorAll('.module-toolbar-panel').forEach(panel=>{if(!panel.hidden)positionModuleToolbarPanel(panel.parentElement,panel)})});
 }
 const refreshButton=$('#refreshModule');if(refreshButton)refreshButton.onclick=()=>refreshOpenModule({force:true});
 const stopButton=$('#stopModule');if(stopButton)stopButton.onclick=()=>stopModuleWork(view);
 const fullButton=$('#updateModuleFully');if(fullButton){fullButton.onclick=()=>updateModuleFully(view);paintFullUpdateButton(view)}
 if(typeof paintRedoButton==='function')paintRedoButton(view);
 const retryButton=$('#retryModuleRefresh');if(retryButton)retryButton.onclick=()=>refreshOpenModule({force:true});
 const linksButton=$('#moduleActivityLinks');if(linksButton)linksButton.onclick=()=>showIntegratedScheduleLinks(view.module);
 const done=$('#done');if(done)done.onchange=async()=>{const checked=snapshot.profile.done.includes(view.module.url);try{await api('done',{key:view.module.url});await refresh()}catch(e){done.checked=checked;toast(e.message)}};
}
// A module painted again in the background (a week refresh, a focus read of the open lesson, a copy with new
// bookkeeping from the server) is built anew. Its fetched book chapters came back only a moment later (load() waits
// for the reading), so the scroll position put back at once fell on a shorter page and a student reading a chapter
// was thrown up to its top; the chapter's own anchor scrolled it again, and an open "Indhold" closed. What the student
// has open or what was fetched after painting is therefore moved over as it is instead of being built again: a
// fetched chapter with its card and summary, a material's "Indhold" (open, or with its formatted text) and a lesson's
// picture. Text drawn straight from the lesson is built again as before.
const MODULE_KEPT_SCROLLERS='.module-excerpt-reader,.xl-viewport,.module-theory-scroll';
// A part is only moved over while the lesson's own words in it are the same (a source box's context and questions, a
// material's text, a picture's caption): a repaint is there to show what the teacher changed. They are noted when the
// part is painted; a part made later (a chapter the student searched for) is read as it is, without what is filled in
// after painting: the chapter itself, its summary, and the book's cover, name and "Fra …" line.
const MODULE_FETCHED_PARTS='[data-reading-key],.module-book-abstract,.module-source-from,.module-book-reading-toggle,.module-book-icon';
function moduleLessonText(part){
 // The "not fetched yet" notice right in a chapter's card goes when the chapter comes.
 const read=node=>[...node.childNodes].map(kid=>kid.nodeType===3?kid.data:kid.nodeType===1&&!kid.matches(MODULE_FETCHED_PARTS)&&!(node===part&&kid.matches('.notice'))?read(kid):'').join('');
 return part.matches(MODULE_FETCHED_PARTS)?'':read(part).replace(/\s+/g,' ').trim();
}
function moduleKeptPartsIn(body){
 const parts=[];
 for(const region of body.querySelectorAll('[data-reading-key]')){
  const card=region.parentElement?.matches?.('.module-resource')?region.parentElement:region;
  parts.push([card,'reading '+region.dataset.readingKey,!!(region.dataset.readingUrl&&region.dataset.readingLoaded)]);
 }
 for(const part of body.querySelectorAll('.module-material-excerpt,.module-image')){
  const image=part.matches('.module-image'),id=image?part.dataset.imageUrl:part.dataset.contentUrl||part.querySelector('.module-excerpt-reader')?.getAttribute('aria-label');
  if(id)parts.push([part,(image?'image ':'excerpt ')+id,image?!!part.querySelector('img'):!!(part.open||part.querySelector('.module-excerpt-reader[data-structured]'))]);
 }
 return parts;
}
function moduleReadingIn(part){return part.matches('[data-reading-key]')?part:part.querySelector('[data-reading-key]')}
function moduleKeptParts(body){
 const kept=new Map();
 // A place inside a part (an "Indhold" scrolled within itself) is lost when the part is moved, so it is noted too.
 for(const [part,key,filled] of moduleKeptPartsIn(body))if(filled&&!kept.has(key))kept.set(key,{part,lesson:part._lesson??moduleLessonText(part),anchor:!!moduleReadingIn(part)?.dataset.anchorShown,scrolls:[...part.querySelectorAll(MODULE_KEPT_SCROLLERS)].filter(el=>el.scrollTop||el.scrollLeft).map(el=>[el,el.scrollTop,el.scrollLeft])});
 return kept;
}
function keepModuleParts(body,kept){
 for(const [part,key] of moduleKeptPartsIn(body)){
  const lesson=moduleLessonText(part),old=kept.get(key);part._lesson=lesson;
  // A chapter built again for new words is fetched again, but one already opened at its linked box is not moved there again.
  if(!old||old.lesson!==lesson||!body.contains(part)){const region=old?.anchor&&moduleReadingIn(part);if(region)region.dataset.anchorShown='1';continue}
  kept.delete(key);old.part._lesson=lesson;part.replaceWith(old.part);for(const [el,top,left] of old.scrolls){el.scrollTop=top;el.scrollLeft=left}
 }
}
// What is fetched again anyway (the chapters after a rebuild, another book source) comes back a moment later: until
// it is back, and the window is as tall as before, it keeps its old height, so the place put back is not cut short.
// A chapter still fetched is waited for up to 20 s, a window that stays shorter 2 s; another window ends it at once.
// The new lower panels drawn in full meanwhile (drawModulePanels) go back to being drawn near the view only a frame
// after, so they keep the height they were drawn with also when off screen.
function holdModuleHeight(body,height,inner,panels=[]){
 // Meanwhile WebKit's scroll anchoring would follow whatever stood at the place while the chapter was still short, and
 // move with it when the chapter came (seen live, 1378 -> 1620 px): the place in numbers is the right one, so it is off.
 const hold={},content=body.firstElementChild,started=Date.now();body._heightHold=hold;body.style.minHeight=height+'px';body.style.overflowAnchor='none';
 const check=()=>{
  if(body._heightHold!==hold)return;
  const age=Date.now()-started,loading=!!body.querySelector('[data-reading-loading]');
  if(body.firstElementChild===content&&$('#detail').open&&(loading&&age<20000||!loading&&content.offsetHeight<inner&&age<2000)){setTimeout(check,150);return}
  body._heightHold=null;body.style.minHeight='';body.style.overflowAnchor='';
  requestAnimationFrame(()=>requestAnimationFrame(()=>panels.forEach(panel=>panel.style.contentVisibility='')));
 };
 setTimeout(check,0);
}
// The lower panels are drawn only near the view (content-visibility in app.css), and a new one counts as 320 px until
// it has been: with the place in or below such a panel, the place put back missed, or was cut short and the panel never
// came near the view to get its height. The new panels are therefore drawn in full until the place is back. (Giving
// them their old height as contain-intrinsic-size instead made WebKit lay a moved book card out a line too short.)
function drawModulePanels(body){
 const panels=[...(body.querySelector('.module-reading')?.children||[])].filter(panel=>getComputedStyle(panel).contentVisibility==='auto');
 panels.forEach(panel=>panel.style.contentVisibility='visible');return panels;
}
// A chapter or "Indhold" in full screen leaves it when its window is built again, and the student lands back in the
// module window. A repaint in the background waits until full screen ends; the newest copy is painted then.
function moduleFullscreenWait(view,detail){
 const full=typeof document!=='undefined'&&document.fullscreenElement;
 if(!full||!$('#detail').contains?.(full))return false;
 view.fullscreenDetail=detail;
 if(!view.fullscreenWait){view.fullscreenWait=()=>{if(document.fullscreenElement)return;document.removeEventListener('fullscreenchange',view.fullscreenWait);view.fullscreenWait=null;paintOpenModule(view,view.fullscreenDetail)};document.addEventListener('fullscreenchange',view.fullscreenWait)}
 return true;
}
function paintOpenModule(view,detail){
 if(openModuleView!==view||!$('#detail').open)return;
 $('#detailBody').querySelector('[data-module-refresh-error]')?.remove();
 const signature=JSON.stringify(detail);if(signature===view.signature){paintModuleTasks();return}
 if(view.detail&&moduleFullscreenWait(view,detail))return;
 const scroll=$('#detail').scrollTop,bodyScroll=$('#detailBody').scrollTop,height=$('#detailBody').offsetHeight,inner=$('#detailBody').firstElementChild?.offsetHeight||0,shown=!!view.detail;
 // A rebuild asked for (view.signature emptied) or another book source makes everything again.
 const kept=view.signature&&view.detail?.book_source_revision===detail.book_source_revision?moduleKeptParts($('#detailBody')):null;
 const chatFocus=typeof document!=='undefined'&&view.chat?.panel.contains(document.activeElement)?document.activeElement:null;
 const meta=view.meta+`<button class="btn" id="refreshModule" title="Henter det nyeste fra Lectio og laver besvarelsen igen med den valgte skrivestil og model. Tidligere versioner gemmes.">${typeof moduleAnswerItem!=='function'||moduleAnswerItem(view.module.url)?'Lav igen':'Lav besvarelse'}</button><button class="btn module-stop" id="stopModule" type="button" hidden title="Stopper alt, hvad modulet laver lige nu. Din tidligere version bevares, og Lav igen starter forfra.">Stop</button><button class="btn module-full-button" id="updateModuleFully" type="button" aria-label="Opdatér helt" title="Opdatér helt: sletter alt, appen husker om modulet (svar, opgaveopsætninger, chat, fund), henter alt fra Lectio forfra og bygger opgaveopsætningerne igen. Svarene laves ikke af sig selv. Det slettede lægges i papirkurven.">${ico('refresh')}</button>`+((view.module.links||[]).some(link=>link.url!==view.module.url)?'<button class="btn" id="moduleActivityLinks">Flere oplysninger</button>':'')+(view.homework?`<label class="check"><input type="checkbox" id="done" ${snapshot.profile.done.includes(view.module.url)?'checked':''}>Jeg har læst lektien</label>`:'');
 const first=!view.signature;
 showDialog(view.shownTitle||view.module.title,moduleDetailView({...detail,url:view.module.url},moduleAnswerBar(view.module),meta));
 openModuleView=view;view.signature=signature;view.detail=detail;
 // The first real content fades in over the placeholder; later refreshes repaint quietly in place.
 if(first)$('#detailBody').querySelector('.module-detail-content')?.classList.add('module-enter');
 // The place is put back when everything is in: the kept parts, and the chapter finds that come with the controls.
 const place=()=>{keepModuleParts($('#detailBody'),kept||new Map());if(shown&&scroll>0)holdModuleHeight($('#detailBody'),height,inner,drawModulePanels($('#detailBody')));$('#detail').scrollTop=scroll;$('#detailBody').scrollTop=bodyScroll};
 // The notch shows the module only: no toolbar, chat or task lookup that could start work.
 if(typeof NOTCH_EMBED!=='undefined'&&NOTCH_EMBED){place();if(typeof notchModulePainted==='function')notchModulePainted(view,detail);return}
 bindOpenModuleControls(view);place();
 if(chatFocus?.isConnected)chatFocus.focus({preventScroll:true});
 loadOpenModuleTasks(view,detail);
 if(typeof preloadOpenModule==='function')preloadOpenModule(view);  // Its slides and documents get ready in the background.
}
async function processNewWeekTasks(view,detail,writingStyle='standard',modelSelection){
 const job=await moduleWork(view.module.url,'update',stage=>moduleActivityEvent(view.module.url,stage),undefined,{writing_style:writingStyle,redo:true,...(modelSelection?{model_selection:modelSelection}:{}),finds:(moduleChapterFinds.get(view.module.url)||[]).map(find=>find.url)});
 if(job.result?.new_work)moduleActivityEvent(view.module.url,'Opdaterer opgaveopsætning og svar med de seneste instrukser. Tidligere versioner bevares.');
 // "Lav igen" makes the module's summaries and glossaries again too: the copies shown so far are let go.
 if(job.result?.redone&&typeof completedBookSummaries!=='undefined'){for(const cache of [completedPresentationSummaries,completedBookSummaries,failedBookSummaries])cache.clear();if(openModuleView===view){view.signature='';paintOpenModule(view,detail)}}
 await loadOpenModuleTasks(view,detail,{force:true});
 if(view.writingStyle){
  const state=await api('module-writing-style',{url:view.module.url},15000);view.writingStyle=state;
  if(openModuleView===view)$('#detailBody .module-style-control')?.refreshWritingStyle?.(state);
 }
 await refresh(true);
 // An empty lesson that has just got its first answer shows it as tasks, like any other lesson.
 if(openModuleView===view&&moduleShowsTasks(detail)&&!$('#detailBody [data-module-tasks]')){view.signature='';paintOpenModule(view,detail);await loadOpenModuleTasks(view,detail,{force:true})}
 // A redo that met work already under way is not an error: the answers are being made.
 const underWay=!job.result?.redone&&!job.result?.new_work&&moduleAnswerBusy(view.module.url);
 toast(job.result?.redone||underWay?'Besvarelsen laves igen med den valgte stil og model. Den tidligere version gemmes.':job.result?.new_work?'Opgaveopsætning og svar er sat til opdatering':job.result?.redo_error||'Modulet er kontrolleret. Ingen nye ændringer.');
 if(typeof paintAnswerMade==='function')paintAnswerMade(view);
}
// "Opdatér helt": the module and every material is read from Lectio again (nothing read earlier is reused) and every
// task setup is built again. No answer is made by it; "Lav igen" does that.
function paintFullUpdateButton(view){
 const button=$('#updateModuleFully');if(!button||openModuleView!==view)return;
 const busy=!!view.fullUpdate;
 button.disabled=busy;button.setAttribute('aria-busy',String(busy));
 // A round mark (6.12.2026): it turns while the update works, and what the app is doing right now is its label.
 if(button.dataset.rest==null)button.dataset.rest=button.title;
 button.title=busy?(view.fullStage||'Opdaterer …'):button.dataset.rest;
 button.setAttribute('aria-label',busy?'Opdatér helt: '+(view.fullStage||'opdaterer …'):'Opdatér helt');
}
function fullUpdateMessage(result={}){
 const made=result.setups||0,errors=result.setup_errors||[];
 const start='Modulets hukommelse er slettet, og alt er hentet forfra fra Lectio.';
 if(result.skipped)return start+' '+(result.reason||'Modulet behandles ikke.');
 if(result.empty)return start+' Det har ingen opgaver.';
 return start+' '+(made?(made===1?'1 opgaveopsætning er bygget.':made+' opgaveopsætninger er bygget.'):'Ingen opgaveopsætninger blev bygget.')+(errors.length?' Kunne ikke sættes op: '+errors[0]+(errors.length>1?' (og '+(errors.length-1)+' mere)':''):'')+' Svarene laves først, når du trykker Lav igen.';
}
// After "Opdatér helt" the module's memory is deleted on the server: what the page holds of it is let go too.
function forgetModuleShown(url){
 // The student's finds, the summaries and the chat shown so far are gone with the module's memory.
 if(typeof moduleChapterFinds!=='undefined')moduleChapterFinds.delete(url);
 if(typeof completedBookSummaries!=='undefined')for(const cache of [completedPresentationSummaries,completedBookSummaries,failedBookSummaries])cache.clear();
 // Everything the app has shown of the module is let go: it is painted from the new reading and the new setups.
 scheduleModuleCache.delete(url);
 // Also the pages drawn ahead, the copied context and the feedback read for the lesson.
 if(typeof documentPreviews!=='undefined')for(const [key,entry] of documentPreviews)if(!entry.pending)documentPreviews.delete(key);
 if(typeof moduleContextInfo!=='undefined')moduleContextInfo.delete(url);
 if(typeof moduleFeedbackCache!=='undefined')moduleFeedbackCache.delete(url);
 const activity=moduleActivity.get(url);
 if(activity)for(const key of ['savedFiles','savedVersion','savedTime','preview','previewJob','previewTime','tasksSignature'])delete activity[key];
}
async function repaintModuleAfterFullUpdate(view,url){
 if(openModuleView!==view||!$('#detail').open)return;
 const detail=await api('lectio-schedule-module',{url});
 scheduleModuleCache.set(url,{detail,time:Date.now()});
 view.signature='';paintOpenModule(view,detail);
 await loadOpenModuleTasks(view,detail,{force:true});
}
// Automatic recording runs "Opdatér helt" from the server as a lesson starts (snapshot.wispr.full_updates). The page
// follows each such job once and then does what the button does, so an open module never keeps showing the deleted
// chat, finds and summaries. The jobs listed when the page starts are old: the page holds nothing of them.
let serverFullUpdatesSeen=null;
function followServerFullUpdates(list){
 const rows=(Array.isArray(list)?list:[]).filter(row=>row?.job&&row.url);
 if(!serverFullUpdatesSeen){serverFullUpdatesSeen=new Set(rows.map(row=>row.job));return}
 for(const row of rows){
  if(serverFullUpdatesSeen.has(row.job))continue;
  serverFullUpdatesSeen.add(row.job);
  (async()=>{
   const deadline=Date.now()+615000;
   try{
    let job={status:'running'};
    while(job.status==='running'&&Date.now()<deadline){await new Promise(resolve=>setTimeout(resolve,2000));job=await api('lectio-module-work-status',{job:row.job},15000)}
   }catch{}  // The job is no longer kept: it has ended.
   // The same lesson can stand with two spellings of its address: it is known by its own key, and what the page holds
   // of it is kept under the address the open module has.
   const view=openModuleView,here=!!view?.module?.url&&moduleAnswerKey(view.module)===moduleAnswerKey({url:row.url});
   if(here&&view.fullUpdate)return;  // The button's own update is under way and does this itself.
   forgetModuleShown(row.url);
   if(!here)return;
   if(view.module.url!==row.url)forgetModuleShown(view.module.url);
   try{await refresh(true);await repaintModuleAfterFullUpdate(view,view.module.url)}catch{}
  })();
 }
}
async function updateModuleFully(view){
 if(!view||openModuleView!==view||view.pending||view.fullUpdate)return;
 const url=view.module.url;
 view.fullUpdate=true;view.fullStage='Sletter modulets hukommelse …';paintFullUpdateButton(view);
 const stageNow=stage=>{moduleActivityEvent(url,stage);if(stage){view.fullStage=String(stage).replace(/[.…\s]+$/,'')+' …';paintFullUpdateButton(view)}};
 try{
  // Asked again if it did not answer before; never made in a style or with a model that is only a guess.
  if(view.writingStyleReady===null)view.loadWritingStyle();
  if(view.writingStyleReady)await view.writingStyleReady;
  if(view.styleSave)await view.styleSave;
  if(view.modelSettingsReady===null)view.loadModelSettings();
  if(view.modelSettingsReady)await view.modelSettingsReady;
  if(view.modelSave)await view.modelSave;
  // The style and model chosen in the module go with it: the module's own memory of them is deleted too.
  const modelSelection=view.modelSettings?{id:view.modelSettings.model,reasoning_effort:view.modelSettings.reasoning_effort}:undefined;
  const job=await moduleWork(url,'update',stageNow,undefined,{full:true,writing_style:view.writingStyle?.selected||'standard',...(modelSelection?{model_selection:modelSelection}:{})});
  forgetModuleShown(url);
  view.fullStage='Henter modulet igen …';paintFullUpdateButton(view);
  await refresh(true);
  await repaintModuleAfterFullUpdate(view,url);
  toast(fullUpdateMessage(job.result));
 }catch(e){toast('Modulet kunne ikke opdateres helt: '+e.message)}
 finally{view.fullUpdate=false;view.fullStage='';paintFullUpdateButton(view)}
}
async function refreshOpenModule({force=false}={}){
 const view=openModuleView;
 if(!force||!view||!$('#detail').open||view.pending)return;
 view.pending=true;view.lastAttempt=Date.now();for(const id of ['#refreshModule','#retryModuleRefresh']){const button=$(id);if(button)button.disabled=true}
 if(typeof paintRedoButton==='function')paintRedoButton(view);
 // "Lav igen" shows at once that the answers are being made, also while Lectio is read first.
 const actionKey=moduleAnswerKey(view.module),ownAction=!moduleActionPending.has(actionKey);
 if(ownAction){moduleActionPending.set(actionKey,true);paintModuleTasks()}
 try{
  if(view.writingStyleReady===null)view.loadWritingStyle();
  if(view.writingStyleReady)await view.writingStyleReady;
  if(view.styleSave)await view.styleSave;
  if(view.modelSettingsReady===null)view.loadModelSettings();
  if(view.modelSettingsReady)await view.modelSettingsReady;
  if(view.modelSave)await view.modelSave;
  const writingStyle=view.writingStyle?.selected||'standard';
  const modelSelection=view.modelSettings?{id:view.modelSettings.model,reasoning_effort:view.modelSettings.reasoning_effort}:undefined;
  const detail=await scheduleModuleDetail(view.module,{fresh:true});paintOpenModule(view,detail);if(force)await processNewWeekTasks(view,detail,writingStyle,modelSelection)
 }
 catch(e){
  if(openModuleView!==view||!$('#detail').open)return;
  // The answers started anyway (the queue picked the module up): no error for work that is under way.
  try{await refresh(true)}catch{}
  if(openModuleView!==view||!$('#detail').open)return;
  if(moduleAnswerBusy(view.module.url)){bindOpenModuleControls(view);return}
  $('#detailBody').querySelector('[data-module-refresh-error]')?.remove();
  if(!view.signature)$('#detailBody').innerHTML='';
  $('#detailBody').insertAdjacentHTML('afterbegin',`<p class="notice" data-module-refresh-error role="status">${view.signature?'Viser senest hentede indhold. ':''}Kunne ikke hente opdateringer: ${esc(e.message)} <button class="btn" id="retryModuleRefresh">Prøv igen</button></p>`);
  bindOpenModuleControls(view);
 }finally{if(ownAction){moduleActionPending.delete(actionKey);paintModuleTasks()}view.pending=false;if(openModuleView===view)for(const id of ['#refreshModule','#retryModuleRefresh']){const current=$(id);if(current)current.disabled=false}if(typeof paintRedoButton==='function'){const button=$('#refreshModule');if(button)delete button.dataset.busy;paintRedoButton(view)}}
}
async function openLectioModule(m,meta='',homework=false){
 moduleSectionsOpen.open(m.url);if(typeof bindModuleSections==='function')bindModuleSections.videos?.clear();
 // From Lektier the lesson's title is Lectio's raw one ("fr 11/12 2. modul - …"): the window is named as from the
 // timetable, team and topic, with the time as a chip (13.12.2026). The module itself keeps its title.
 let shownTitle=m.title;
 if(homework&&typeof homeworkTitleParts==="function"){const {when,team,topic}=homeworkTitleParts(m.title);shownTitle=[team,topic].filter(Boolean).join(' - ')||m.title;if(when&&!meta)meta=`<span class="module-time">${esc(when)}</span>`}
 // Open at full size with a placeholder, so the window does not jump when the module arrives.
 hideModuleHover();showDialog(shownTitle,`<div class="module-detail-content module-skeleton" aria-busy="true" aria-label="Åbner modulet">${'<div class="module-skeleton-block"><i></i><i></i><i></i></div>'.repeat(3)}</div>`);
 const view={module:m,meta,homework,shownTitle,signature:'',lastAttempt:0,pending:false};openModuleView=view;if(typeof sendModuleFocus==='function')sendModuleFocus();
 const cached=scheduleModuleCache.get(m.url)?.detail||savedModuleDetail(m);
 if(cached){paintOpenModule(view,cached);return}
 let detail;
 try{detail=await scheduleModuleDetail(m)}
 catch(e){
  // A lesson not fetched yet is read from Lectio when it is opened, instead of asking for the update button.
  if(!/ikke hentet endnu/i.test(e.message)||snapshot.state?.connected===false){paintOpenModule(view,{...m,error:e.message});return}
  const skeleton=$('#detailBody')?.querySelector?.('.module-skeleton');if(skeleton)skeleton.setAttribute('aria-label','Henter modulet fra Lectio');
  try{detail=await scheduleModuleDetail(m,{fresh:true})}
  catch(error){if(openModuleView===view)paintOpenModule(view,{...m,error:error.message});return}
 }
 if(openModuleView===view)paintOpenModule(view,detail);
}
async function openScheduleModule(m){
 if(!m.url&&(m.links||[]).length){showIntegratedScheduleLinks(m);return}
 // A lesson opened from I gang or a report is the saved one or only its title, not the timetable's: the module's
 // number stands in Lectio's title ("undefined–undefined" was shown).
 const time=m.time_text||(m.start&&m.end?m.start+'–'+m.end:typeof homeworkTitleParts==='function'&&homeworkTitleParts(m.title).when)||'';
 if(typeof fetchViewedWeek==='function')fetchViewedWeek();  // Opening a lesson also fetches the rest of its week once.
 if(m.activity_type==='Eksamen'||!String(m.url||'').includes('/aktivitet/')){
  hideModuleHover();
  const rows=[['Fag / hold',m.course],['Lærer',m.teacher],['Lokale',m.room],['Tid',time]].filter(([,value])=>value);
  showDialog(m.title,`<section class="schedule-activity-detail"><dl>${rows.map(([label,value])=>`<div><dt>${esc(label)}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>${m.url?'<button type="button" class="btn primary" id="openScheduleDetails">Vis alle oplysninger</button>':''}</section>`);
  const button=$('#openScheduleDetails');if(button)button.onclick=()=>openIntegratedActivity(m);
  return;
 }
 await openLectioModule(m,time?`<span class="module-time">${esc(time)}</span>`:'');
}
function scheduleRemarkDays(){
 const date=new Date(selectedDate);
 if(scheduleView==='day')return (timetable?.days||[]).filter(day=>day.date===dateKey(date));
 const mon=new Date(date);mon.setDate(mon.getDate()-(mon.getDay()+6)%7);
 const keys=Array.from({length:7},(_,i)=>{const d=new Date(mon);d.setDate(mon.getDate()+i);return dateKey(d)});
 return (timetable?.days||[]).filter(day=>keys.includes(day.date));
}
function scheduleRemarksHtml(days){
 const groups=days.filter(day=>(day?.remarks||[]).length);
 if(!groups.length)return `<p class="schedule-remarks-empty">Ingen bemærkninger ${scheduleView==='day'?'denne dag':'denne uge'}.</p>`;
 return `<div class="schedule-remarks" aria-label="Bemærkninger til skemaet">${groups.map(day=>`<section class="schedule-remark-day"><h3>${esc(new Date(day.date+'T12:00:00').toLocaleDateString('da-DK',{weekday:'long',day:'numeric',month:'long'}))}</h3><ul>${day.remarks.map((remark,index)=>`<li class="schedule-remark ${remark.changed?'changed':''} ${remark.cancelled?'cancelled':''}">${remark.links?.length?`<button type="button" class="schedule-remark-title link" data-schedule-remark="${index}" data-schedule-remark-date="${esc(day.date||'')}">${esc(remark.title||'Bemærkning')}${ico('arrow')}</button>`:`<span class="schedule-remark-title">${esc(remark.title||'Bemærkning')}</span>`}${remark.time?`<span class="schedule-remark-time">${esc(remark.time)}</span>`:''}</li>`).join('')}</ul></section>`).join('')}</div>`;
}
function openScheduleSchool(openHome=false){
 showDialog('Fra skolen',`<section class="schedule-school"><h3 class="schedule-school-heading">${scheduleView==='day'?'Bemærkninger i dag':'Bemærkninger i uge '+weekNumber(selectedDate)}</h3>${scheduleRemarksHtml(scheduleRemarkDays())}<details class="schedule-school-home" id="scheduleSchoolHome" ${openHome?'open':''}><summary>Meddelelser fra skolen${ico('arrow')}</summary><section class="integrated-workspace" data-lectio-feature="home"></section></details></section>`);
 bindScheduleRemarks();
 const panel=$('#scheduleSchoolHome'),mount=()=>{if(panel.open&&typeof mountFeature==='function')mountFeature('home',panel.querySelector('[data-lectio-feature]'))};
 panel.ontoggle=mount;mount();
}
function bindScheduleRemarks(){
 document.querySelectorAll('[data-schedule-remark]').forEach(button=>button.onclick=()=>{const day=timetable?.days.find(day=>day.date===button.dataset.scheduleRemarkDate),remark=day?.remarks?.[Number(button.dataset.scheduleRemark)];if(remark)showIntegratedScheduleLinks(remark)});
}
// Placér samtidige aktiviteter i separate spor inden for samme dag.
function weekLanes(events){
 const sorted=events.map((m,i)=>({m,i,start:timeMinutes(m.start),end:timeMinutes(m.end)})).sort((a,b)=>a.start-b.start||a.end-b.end);
 let group=[],end=-1;
 function finish(){let lanes=[];for(const e of group){let lane=lanes.findIndex(t=>t<=e.start);if(lane<0)lane=lanes.length;lanes[lane]=e.end;e.lane=lane}for(const e of group)e.columns=lanes.length;group=[]}
 for(const e of sorted){if(e.start>=end){finish();end=-1}group.push(e);end=Math.max(end,e.end)}finish();return sorted;
}
let scheduleView=globalThis.document?.documentElement?.dataset?.skin==='phone'?'week':'day';
function moduleContentBadge(m,withText=false){
 // Lectio's timetable marks only a note or homework, and only when the week was read. What the app has read of the
 // lesson itself counts too, so new teacher content (a focus read) shows at once, also when it is "Øvrigt indhold".
 const saved=typeof savedModuleDetail==='function'?savedModuleDetail(m):null,has=text=>typeof text==='string'&&!!text.trim();
 const note=!!m.note||has(saved?.note),homework=!!m.homework||has(saved?.homework_text);
 const other=!note&&!homework&&(has(saved?.other_text)||!!(saved?.links||[]).length);
 if(!note&&!homework&&!other)return '';
 const label=note&&homework?'Note og lektier':homework?'Lektier':note?'Note':'Indhold';
 return `<span class="module-content-badge ${withText?'with-text':''}" role="img" aria-label="${label}" title="${label} på modulet – klik for at læse"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 4h14a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1h-8l-5 4v-4H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1Z"/><path d="M8 9h8M8 12h5"/></svg>${withText?'<span>Indhold</span>':''}</span>`;
}


let weekAutomationScope='',weekAutomationPending=false,weekAutomationSequence=0;
function scheduleWeekKey(date=selectedDate){const monday=new Date(date);monday.setDate(monday.getDate()-(monday.getDay()+6)%7);return dateKey(monday)}
function weekAutomationOn(date=selectedDate){return snapshot.answers?.auto_weeks?.[scheduleWeekKey(date)]===true}
// The app selects one automation week; another week's status is read without selecting it.
const weekStatusCache=new Map(),weekStatusPending=new Set();
function loadWeekStatus(week,date){
 if(weekStatusPending.has(week))return;weekStatusPending.add(week);
 api('lectio-week-status',{date:dateKey(date)},15000).then(state=>{weekStatusCache.set(week,{...state.automation_progress,loaded:Date.now()});paintWeekAutomationReport()}).catch(()=>{}).finally(()=>weekStatusPending.delete(week));
}
const pendingAnswerRecoveries=new Set();
const weekReportRefreshes=new Map();
function weekReportTargets(week){
 if(snapshot.answers?.automation_progress?.week!==week)return [];
 const scheduled=(timetable?.days||[]).filter(day=>day.date&&scheduleWeekKey(new Date(day.date+'T12:00:00'))===week)
  .flatMap(day=>(day.events||[]).filter(module=>!module.cancelled).map(module=>({...module,date:day.date})));
 return [...new Map([...(snapshot.answers.automation_progress.modules||[]),...scheduled]
  .filter(module=>module.url&&String(module.url).includes('/aktivitet/')&&!module.cancelled&&!isStudySupportModule({...((typeof snapshot!=='undefined'?snapshot.data?.modules:[])||[]).find(m=>m.url===module.url),...module})&&(!module.date||scheduleWeekKey(new Date(module.date+'T12:00:00'))===week))
  .map(module=>[module.url,module])).values()];
}
async function refreshWeekAutomationReport(week){
 const current=weekReportRefreshes.get(week);if(current?.busy)return current.promise;
 const progress=snapshot.answers?.automation_progress;
 if(progress?.week!==week)return;
 const modules=weekReportTargets(week);
 if(!modules.length)return;
 const state={busy:true,completed:0,total:modules.length,queued:0,errors:[],message:'Henter nyt fra modulerne …'};
 weekReportRefreshes.set(week,state);
 state.promise=(async()=>{
  let next=0;
  const worker=async()=>{
   while(next<modules.length){
    const module=modules[next++];
    try{
     const detail=await scheduleModuleDetail(module,{fresh:true});
     if(detail.has_academic_content!==false&&!isStudySupportModule(detail)){
      const job=await moduleWork(module.url,'update');
      if(job.result?.new_work)state.queued++;
     }
     const activity=moduleActivity.get(module.url);
     if(activity)for(const key of ['savedFiles','savedVersion','savedTime','preview','previewJob','previewTime','tasksSignature'])delete activity[key];
    }catch(error){state.errors.push({title:module.title||'Modul',message:error.message||'Modulet kunne ikke opdateres.'})}
    state.completed++;state.message=`${state.completed} af ${state.total} moduler kontrolleret`;
    paintWeekAutomationReport();
   }
  };
  try{
   await Promise.all(Array.from({length:Math.min(2,modules.length)},()=>worker()));
   await refresh(true);
   state.message=state.errors.length?`${state.total-state.errors.length} af ${state.total} moduler opdateret. Prøv igen for resten.`:
    state.queued?'Opdateret. Nye og manglende svar bliver lavet i baggrunden.':'Opdateret. Dit gemte arbejde er bevaret.';
  }catch(error){state.errors.push({title:'Status',message:error.message||'Status kunne ikke opdateres.'});state.message='Status kunne ikke opdateres. Prøv igen.'}
  finally{state.busy=false;paintWeekAutomationReport()}
  return state;
 })();
 paintWeekAutomationReport();return state.promise;
}
async function recoverWeekFiles(id){
 if(pendingAnswerRecoveries.has(id))return;
 pendingAnswerRecoveries.add(id);paintWeekAutomationReport();
 try{await api('answer-recover',{id});await refresh(true);toast('De gemte opgaver og svar er gendannet')}
 catch(e){toast(e.message)}
 finally{pendingAnswerRecoveries.delete(id);paintWeekAutomationReport()}
}
function weekAutomationReportHtml(week){
 const progress=snapshot.answers?.automation_progress?.week===week?snapshot.answers.automation_progress:weekStatusCache.get(week);
 if(progress?.week!==week){
  // Another week is selected for automation: read this week's status without selecting it.
  loadWeekStatus(week,new Date(week+'T12:00:00'));
  return '<p class="week-progress-empty">Henter status for ugen …</p>';
 }
 const update=weekReportRefreshes.get(week),available=weekReportTargets(week).length>0;
 const controls=`<div class="week-progress-refresh"><button type="button" class="btn" data-week-refresh="${esc(week)}" ${update?.busy||!available?'disabled':''} aria-busy="${!!update?.busy}">${ico('refresh')}${update?.busy?'Opdaterer …':'Opdatér'}</button><span role="status" aria-live="polite">${esc(update?.message||'Tjek materialer igen og opdatér opgaver og status.')}</span></div>${update?.errors.length?`<ul class="notice week-progress-refresh-errors">${update.errors.map(e=>`<li>${esc(e.title)}: ${esc(e.message)}</li>`).join('')}</ul>`:''}`;
 const groups=[['attention','Kræver handling'],['checking','Kontrollerer indhold'],['working','Arbejder'],['done','Færdige']];
 const summary=`<div class="week-progress-summary" data-phase="${esc(progress.phase)}">${ico(progress.phase==='done'?'check':'calendar')}<span>${esc(progress.detail)}</span></div>`;
 const sections=groups.map(([state,label])=>{
  const modules=(progress.modules||[]).filter(m=>m.state===state);
  if(!modules.length)return '';
  return `<section class="week-progress-group"><h3>${label} · ${modules.length}</h3>${modules.map(m=>{
   const title=String(m.title||'Modul').replace(/^[a-zæøå]+\s+\d+\/\d+\s+\d+[.]?\s*modul\s*-\s*/i,'');
   const period=String(m.title||'').match(/\b(\d+)\.?\s*modul\b/i);
   const date=(m.date?new Date(m.date+'T12:00:00').toLocaleDateString('da-DK',{weekday:'long',day:'numeric',month:'short'}):'')+(period?' · '+period[1]+'. modul':'');
   const summaryOnly=m.tasks?.length&&m.tasks.every(t=>t.task_kind==='resume');
   // Done as far as it can be (only paper handouts or login pages are missing): shown as finished, without notes.
   const settled=m.settled_done&&state==='done';
   const answerStatus=m.answer_ready||settled&&m.answer_available?'Gemt':m.answer_available?(m.update_pending?'Tidligere version gemt':'Gemt · kontrol afventer'):'Afventer';
   return `<article class="week-progress-module" data-state="${state}"><div class="week-progress-date">${esc(date)}</div><div class="week-progress-module-top">${m.url?`<button type="button" data-week-module="${esc(m.url)}">${esc(title)}${ico('arrow')}</button>`:`<strong>${esc(title)}</strong>`}<span class="week-progress-label">${esc(m.label)}</span></div>${state==='checking'||settled&&m.without_material?'':`<div class="week-progress-files">${summaryOnly?'':`<span class="${m.worksheet_ready||settled?'is-ready':''}">Opgaveark: ${m.worksheet_ready?'Gemt':settled?'Udleveres':'Afventer'}</span>`}<span class="${m.answer_ready||settled?'is-ready':''}">${summaryOnly?'Info':'Svar'}: ${answerStatus}</span></div>`}${m.problems?.length&&!settled?`<ul class="week-progress-problems">${m.problems.map(problem=>`<li>${esc(problem)}</li>`).join('')}</ul>`:''}${m.recovery_id?`<button type="button" class="btn" data-week-recover="${esc(m.recovery_id)}" ${pendingAnswerRecoveries.has(m.recovery_id)?'disabled':''}>${pendingAnswerRecoveries.has(m.recovery_id)?'Gendanner …':'Gendan gemte filer'}</button>`:''}</article>`;
  }).join('')}</section>`;
 }).join('');
 return controls+summary+(sections||'<p class="week-progress-empty">'+(progress.phase==='checking'?'Modulerne vises, efterhånden som de bliver fundet.':'Der er ingen opgaver i oversigten for denne uge.')+'</p>');
}
function bindWeekAutomationReport(){
 $('#detailBody').querySelectorAll('[data-week-refresh]').forEach(button=>button.onclick=()=>refreshWeekAutomationReport(button.dataset.weekRefresh));
 $('#detailBody').querySelectorAll('[data-week-recover]').forEach(button=>button.onclick=()=>recoverWeekFiles(button.dataset.weekRecover));
 $('#detailBody').querySelectorAll('[data-week-module]').forEach(button=>button.onclick=()=>{
  const week=$('#detail').dataset.weekProgress,progress=snapshot.answers?.automation_progress?.week===week?snapshot.answers.automation_progress:weekStatusCache.get(week);
  if(progress?.week!==week)return;
  const module=progress.modules.find(m=>m.url===button.dataset.weekModule);if(!module)return;
  const event=timetable?.days.flatMap(d=>d.events||[]).find(m=>m.url===module.url);
  openScheduleModule(event||{url:module.url,title:module.title});
 });
}
function showWeekAutomationReport(date=selectedDate){
 const week=scheduleWeekKey(date);
 showDialog('Uge '+weekNumber(date)+' · Opgaver og svar',weekAutomationReportHtml(week));
 $('#detail').classList.add('week-progress-dialog');$('#detail').dataset.weekProgress=week;
 bindWeekAutomationReport();
}
function paintWeekAutomationReport(){
 const dialog=$('#detail'),week=dialog?.dataset.weekProgress;if(!dialog?.open||!week)return;
 const root=$('#detailBody'),html=weekAutomationReportHtml(week);if(root._html===html&&root._htmlFirst===root.firstChild)return;
 const scroll=dialog.scrollTop,focused=root.querySelector('[data-week-module]:focus')?.dataset.weekModule;
 setHTML(root,html);bindWeekAutomationReport();dialog.scrollTop=scroll;
 if(focused)[...root.querySelectorAll('[data-week-module]')].find(b=>b.dataset.weekModule===focused)?.focus({preventScroll:true});
}
async function syncWeekAutomation(enabled){
 if(appBootstrapping)return;
 const date=new Date(selectedDate),week=scheduleWeekKey(date);
 if(enabled===undefined&&weekAutomationScope===week)return;
 const sequence=++weekAutomationSequence;
 weekAutomationScope=week;
 if(enabled!==undefined)weekAutomationPending=true;
 try{
  const state=await api('lectio-week-automation',{date:dateKey(date),...(enabled===undefined?{}:{enabled})},15000);
  if(sequence===weekAutomationSequence)snapshot.answers={...snapshot.answers,...state};
  if(enabled!==undefined)await refresh(true);
 }catch(e){if(sequence===weekAutomationSequence)weekAutomationScope='';toast(e.message)}
 finally{if(enabled!==undefined)weekAutomationPending=false}
}
// The window in use tells the app which week it shows, also after the app restarted (which forgets it);
// otherwise a switched-on week would wait. Only the focused window claims it, so two windows never fight.
function claimAutomationWeek(){
 if(typeof document==='undefined'||!document.hasFocus?.()||typeof page!=='undefined'&&page!=='overview'||!snapshot?.answers)return;
 const week=scheduleWeekKey();
 if(snapshot.answers.active_week!==week&&!weekAutomationPending){weekAutomationScope='';dayAutomationDate='';syncWeekAutomation()}
 startDayAutomation();
}
// The day the student is on in the day view starts by itself, unless switched off under Indstillinger.
// A short wait, so clicking past a day on the way to another does not start it. A chosen earlier school year never starts.
let dayAutomationDate='',dayAutomationTimer=null;
function dayAutomationApplies(){
 return !appBootstrapping&&page==='overview'&&scheduleView==='day'&&snapshot?.answers?.day_automation!==false&&document.hasFocus?.()
  &&!(typeof mainMenuYear!=='undefined'&&mainMenuYear&&mainMenuYear.value!==mainMenuYear.current);
}
function startDayAutomation(){
 if(!dayAutomationApplies())return;
 const date=dateKey(selectedDate);if(dayAutomationDate===date)return;
 clearTimeout(dayAutomationTimer);dayAutomationDate=date;
 dayAutomationTimer=setTimeout(async()=>{
  if(!dayAutomationApplies()||dateKey(selectedDate)!==date){if(dayAutomationDate===date)dayAutomationDate='';return}
  try{weekAutomationScope=scheduleWeekKey(selectedDate);const state=await api('lectio-week-automation',{date,day:true},15000);snapshot.answers={...snapshot.answers,...state}}
  catch(e){if(dayAutomationDate===date)dayAutomationDate='';toast(e.message)}
 },1200);
}
function scheduleTop(date){
 const unread=(messageData?.threads||[]).filter(t=>t.unread).length;
 const onToday=dateKey(date)===dateKey(new Date()),towardToday=dateKey(date)>dateKey(new Date())?'left':'right';
 return `<header class="schedule-header reference-header"><div class="schedule-period"><div class="schedule-date">${esc(date.toLocaleDateString('da-DK',{day:'numeric',month:'long',year:'numeric'}))}${typeof mainMenuYear!=='undefined'&&mainMenuYear&&mainMenuYear.value!==mainMenuYear.current?`<span class="schedule-year-pill" title="Valgt skoleår i Lectio">${esc(mainMenuYearLabel())}</span>`:''}</div><div class="week-title-row"><h2>Uge ${weekNumber(date)}</h2></div></div><div class="schedule-visible-navigation">${viewSwitch()}<div class="actions"><button class="iconbtn" id="scheduleBack" aria-label="Forrige ${scheduleView==='day'?'dag':'uge'}">${ico('left')}</button><button class="iconbtn" id="scheduleForward" aria-label="Næste ${scheduleView==='day'?'dag':'uge'}">${ico('arrow')}</button></div></div><div class="schedule-round-actions"><button class="schedule-round-button" id="scheduleToday" aria-label="Gå til i dag" title="Gå til i dag"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v4m10-4v4M3 10h18"/>${onToday?'':`<path data-today-direction="${towardToday}" transform="${towardToday==='left'?'translate(24 0) scale(-1 1)':''}" d="M8 15h8m-3-3 3 3-3 3"/>`}</svg></button><button class="schedule-round-button" id="scheduleSchool" aria-label="Fra skolen" title="Fra skolen"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 10v4a1 1 0 0 0 1 1h3l6 4V5L7 9H4a1 1 0 0 0-1 1Z"/><path d="M17 9a4 4 0 0 1 0 6"/></svg></button><button class="schedule-round-button" id="scheduleMessages" aria-label="Beskeder" title="Beskeder">${ico('mail')}${unread?`<span class="schedule-unread">${unread}</span>`:''}</button><button class="schedule-round-button" id="scheduleOptions" aria-label="Skemamuligheder" title="Skemamuligheder"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v16M4 12h16"/></svg></button><button class="schedule-round-button schedule-refresh-button" id="scheduleRefresh" aria-label="Hent nyt fra Lectio" title="Hent nyt fra Lectio">${ico('refresh')}</button></div></header>`
}
let overviewRefreshPending=false;
function paintOverviewRefresh(){
 const button=$('#scheduleRefresh');if(!button)return;
 button.disabled=overviewRefreshPending;button.setAttribute('aria-busy',String(overviewRefreshPending));
 button.setAttribute('aria-label',overviewRefreshPending?'Henter fra Lectio':'Hent nyt fra Lectio');
 button.title=overviewRefreshPending?'Henter friske oplysninger fra Lectio …':'Hent nyt fra Lectio';
}
async function refreshOverview(){
 if(overviewRefreshPending)return;
 overviewRefreshPending=true;hideModuleHover();paintOverviewRefresh();
 try{
  scheduleModuleGeneration++;
  const requested=dateKey(selectedDate),week=scheduleWeekKey(selectedDate);
  const result=await api('lectio-refresh',{date:requested},180000);
  scheduleModuleCache.clear();scheduleModulePending.clear();preparedMaterials.clear();moduleReadingCache.clear();moduleBookReadings.clear();
  const days=new Map((timetable?.days||[]).filter(day=>scheduleWeekKey(new Date(day.date+'T12:00:00'))!==week).map(day=>[day.date,day]));
  result.schedule.days.forEach(day=>days.set(day.date,day));
  timetable={...result.schedule,days:[...days.values()].sort((a,b)=>a.date.localeCompare(b.date))};
  timetableFetched.set(week,Date.now());timetableError='';
  for(const detail of result.modules||[])if(!detail.error)scheduleModuleCache.set(detail.url,{detail,time:Date.now()});
  await refresh(true);
  const slow=result.slow?.length||0;
  toast(result.errors?.length?'Lectio er opdateret · '+result.errors.length+' moduler kunne ikke hentes':slow?'Nyt fra Lectio er hentet · '+(slow===1?'et modul læses':slow+' moduler læses')+' stadig færdigt':'Nyt fra Lectio er hentet');
 }catch(e){toast('Kunne ikke opdatere siden: '+e.message)}
 finally{overviewRefreshPending=false;paintOverviewRefresh()}
}

function bindScheduleHeader(){
 bindAppearanceControls();
 bindViewSwitch();
 if($('#scheduleSchool'))$('#scheduleSchool').onclick=()=>openScheduleSchool();
 syncWeekAutomation();startDayAutomation();
 $('#scheduleRefresh').onclick=refreshOverview;paintOverviewRefresh();
 const move=direction=>{const date=new Date(selectedDate);date.setDate(date.getDate()+direction*(scheduleView==='day'?1:7));selectScheduleDate(date)};
 $('#scheduleBack').onclick=()=>move(-1);$('#scheduleForward').onclick=()=>move(1);
 $('#scheduleToday').onclick=()=>scheduleViewTransition('day',()=>selectScheduleDate(typeof schoolYearToday==='function'?schoolYearToday():new Date()));
 $('#scheduleMessages').onclick=()=>navigate('messages');
 $('#scheduleOptions').onclick=()=>{
  showDialog('Skemavisning',`<div class="actions" style="margin-bottom:20px"><button class="btn primary" type="button" id="scheduleAppointment">${ico('calendar')} Privat aftale</button></div>${viewSwitch()}<div class="actions" style="margin:20px 0"><button class="btn" id="schedulePrevious">${ico('left')} Forrige ${scheduleView==='day'?'dag':'uge'}</button><button class="btn" id="scheduleNext">Næste ${scheduleView==='day'?'dag':'uge'} ${ico('arrow')}</button></div><label for="scheduleDateChoice">Gå til dato</label><div class="actions" style="margin-top:8px"><input type="date" id="scheduleDateChoice" value="${dateKey(selectedDate)}"><button class="btn primary" id="scheduleChooseDate">Vis dato</button></div>`);
  $('#scheduleAppointment').onclick=()=>openIntegratedAppointment();
  $('#detailBody').querySelectorAll('[data-schedule-view]').forEach(b=>b.onclick=()=>{$('#detail').close();scheduleView=b.dataset.scheduleView;render()});
  const move=direction=>{const d=new Date(selectedDate);d.setDate(d.getDate()+direction*(scheduleView==='day'?1:7));$('#detail').close();selectScheduleDate(d)};
  $('#schedulePrevious').onclick=()=>move(-1);$('#scheduleNext').onclick=()=>move(1);
  $('#scheduleChooseDate').onclick=()=>{const value=$('#scheduleDateChoice').value;if(!value)return;$('#detail').close();scheduleView='day';selectScheduleDate(new Date(value+'T12:00:00'))};
 }
}

function viewSwitch(){return `<div class="schedule-switch" role="group" aria-label="Skemavisning"><button data-schedule-view="week" class="${scheduleView==='week'?'active':''}" aria-pressed="${scheduleView==='week'}">Uge</button><button data-schedule-view="day" class="${scheduleView==='day'?'active':''}" aria-pressed="${scheduleView==='day'}">Dag</button></div>`}
// Day ↔ week glides instead of jumping: today's day pill moves into today's column header
// and the new timetable fades in. Only transform and opacity animate, which WebKit draws
// on the GPU; a View Transition snapshots the whole page and stutters there.
let scheduleViewMorphing=false;
function scheduleViewTransition(view,update){
 const animate=view!==scheduleView&&typeof Element.prototype.animate==='function'&&!matchMedia('(prefers-reduced-motion: reduce)').matches;
 const todayMark=()=>[...document.querySelectorAll('.schedule-date-strip button.today,.weekly-day.today')].find(el=>el.getClientRects().length);
 const from=animate&&todayMark()?.getBoundingClientRect();
 scheduleView=view;scheduleViewMorphing=animate;
 try{update()}finally{scheduleViewMorphing=false}
 if(!animate)return;
 // Opacity on the timetable and a pure move of today's mark: the cheapest frames WebKit can draw
 // (no scaling, so nothing is re-rasterised while it moves).
 const ease='cubic-bezier(.25,.8,.25,1)';
 document.querySelectorAll('.schedule-shell :is(.daily-scroll,.weekly-scroll)').forEach(body=>body.animate([{opacity:0},{opacity:1}],{duration:280,easing:'ease-out'}));
 const mark=todayMark(),to=mark?.getBoundingClientRect();
 if(from&&to&&to.width){
  const dx=from.left+from.width/2-(to.left+to.width/2),dy=from.top+from.height/2-(to.top+to.height/2);
  mark.animate([{transform:`translate3d(${dx}px,${dy}px,0)`},{transform:'translate3d(0,0,0)'}],{duration:380,easing:ease});
 }
}
function bindViewSwitch(){document.querySelectorAll('[data-schedule-view]').forEach(b=>b.onclick=()=>{hideModuleHover();scheduleViewTransition(b.dataset.scheduleView,render);startDayAutomation()})}
// One way to show a day, in the day view's strip and as the week view's headings: the weekday in full and the date as
// a number ("Mandag 23"), in the same pill. filled: the day the strip has chosen, or today in the week view.
// A narrow window has no room for seven full weekdays; the stylesheet then shows the short one ("man.") in both views.
function scheduleDayPill(d,filled,attributes=''){
 return `<button type="button" data-select-schedule-day="${dateKey(d)}" class="${filled?'selected':''} ${dateKey(d)===dateKey(new Date())?'today':''}" ${attributes}><span data-short="${esc(d.toLocaleDateString('da-DK',{weekday:'short'}))}">${esc(d.toLocaleDateString('da-DK',{weekday:'long'}))}</span><strong>${d.getDate()}</strong></button>`;
}
function scheduleDayStrip(){
 const mon=new Date(selectedDate);mon.setDate(mon.getDate()-(mon.getDay()+6)%7);
 return `<div class="schedule-date-strip">${Array.from({length:7},(_,i)=>{const d=new Date(mon);d.setDate(d.getDate()+i);const chosen=dateKey(d)===dateKey(selectedDate);return scheduleDayPill(d,chosen,`aria-pressed="${chosen}"`)}).join('')}</div>`;
}
let calendarTodayKey=dateKey(new Date());
function updateCalendarDate(){
 const today=dateKey(new Date());if(today===calendarTodayKey)return;
 const wasToday=dateKey(selectedDate)===calendarTodayKey;calendarTodayKey=today;
 if(wasToday)selectedDate=new Date();
 if(page==='overview')render();
 // Into a new week on another page, Overblik had no lessons for it when the student came back.
 if(wasToday)loadSchedule();
}
setInterval(updateCalendarDate,30000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)updateCalendarDate()});
function bindScheduleDays(){document.querySelectorAll('[data-select-schedule-day]').forEach(b=>b.onclick=()=>{hideModuleHover();scheduleViewTransition('day',()=>selectScheduleDate(new Date(b.dataset.selectScheduleDay+'T12:00:00')))})}
function scheduleEventText(m){if(m.header)return {header:m.header,topic:m.topic||'',course:m.course||'',teacher:m.teacher||'',room:m.room||''};const parts=m.title.split(/\s+-\s+/),meta=parts[0].split(/\s*[•·]\s*/).map(s=>s.trim()).filter(Boolean);return {topic:parts.slice(1).join(' - '),course:meta[0]||'',teacher:meta.length>2?meta[1]:'',room:meta.length>2?meta.slice(2).join(' • '):(meta[1]||''),header:meta.join(' • ')}}

function scheduleNowLine(date,start,end,className,now=new Date()){
 const minute=now.getHours()*60+now.getMinutes()+now.getSeconds()/60;
 const visible=dateKey(date)===dateKey(now)&&minute>=start&&minute<=end;
 return `<div class="${className}" data-schedule-now data-date="${dateKey(date)}" data-start="${start}" data-end="${end}" style="top:${scheduleTimePosition(minute,start,end)}%" aria-hidden="true" ${visible?'':'hidden'}></div>`;
}
function paintScheduleNow(now=new Date()){
 const minute=now.getHours()*60+now.getMinutes()+now.getSeconds()/60;
 document.querySelectorAll('[data-schedule-now]').forEach(line=>{
  const start=Number(line.dataset.start),end=Number(line.dataset.end);
  line.hidden=line.dataset.date!==dateKey(now)||minute<start||minute>end;
  if(!line.hidden)line.style.top=scheduleTimePosition(minute,start,end)+'%';
 });
}
setInterval(paintScheduleNow,15000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)paintScheduleNow()});

let scheduleCardObserver,weeklyFitFrame=0;
function fitScheduleCards(){
 scheduleCardObserver?.disconnect();cancelAnimationFrame(weeklyFitFrame);
 document.querySelectorAll('.daily-event,.weekly-event').forEach(card=>{card.title=card.getAttribute('aria-label')||card.title});
 if(typeof paintModuleThinking==='function')paintModuleThinking();
 const grid=document.querySelector('.weekly-shell .weekly-grid');
 if(!grid)return;
 fitWeeklyCards();
 // The cards follow the window: a new width or height gives each card a new number of lines.
 if(typeof ResizeObserver==='function'){
  let width=grid.clientWidth,height=grid.clientHeight;
  scheduleCardObserver=new ResizeObserver(()=>{
   if(!grid.isConnected||grid.clientWidth===width&&grid.clientHeight===height)return;
   width=grid.clientWidth;height=grid.clientHeight;
   cancelAnimationFrame(weeklyFitFrame);weeklyFitFrame=requestAnimationFrame(fitWeeklyCards);
  });
  scheduleCardObserver.observe(grid);
 }
}
// The week's cards: every text part gets the whole lines there is room for and ends in "…" when cut, so a card
// never shows half a line, a word broken in the middle or letters stacked one per line. The task icon in the
// corner keeps its own place: text that reaches its row gives way on the right, and in a lane too narrow for
// both the text stays above it, or the icon steps aside in a card with room for only one line.
function fitWeeklyCards(){document.querySelectorAll('.weekly-shell .weekly-event').forEach(fitWeeklyCard)}
function fitWeeklyCard(card){
 const parts=[...card.children].filter(el=>el.matches('.schedule-module-heading,.schedule-module-topic,.weekly-event-time,.weekly-cancelled'));
 if(!parts.length)return;
 card.classList.remove('weekly-badge-hidden');
 for(const part of parts){part.hidden=false;part.classList.remove('beside-badge');part.style.removeProperty('padding-right');part.style.setProperty('--lines','99')}
 const cs=getComputedStyle(card),padTop=parseFloat(cs.paddingTop)||0,height=card.clientHeight-padTop-(parseFloat(cs.paddingBottom)||0);
 const width=card.clientWidth-(parseFloat(cs.paddingLeft)||0)-(parseFloat(cs.paddingRight)||0);
 if(height<=0||width<=0)return;
 if(width<34){card.classList.add('weekly-badge-hidden');parts.forEach((part,i)=>{part.style.setProperty('--lines','1');part.hidden=i>0});return}
 const gap=parseFloat(cs.rowGap)||0;
 const lh=parts.map(part=>{const s=getComputedStyle(part);return parseFloat(s.lineHeight)||parseFloat(s.fontSize)*1.2});
 let needs=parts.map((part,i)=>Math.max(1,Math.round(part.offsetHeight/lh[i])));
 // First one line for each part (the heading always), then the rest of the room in reading order.
 const allocate=room=>{
  const lines=parts.map(()=>0);let used=0;
  parts.forEach((part,i)=>{const cost=lh[i]+(used?gap:0);if(!i||used+cost<=room+.5){lines[i]=1;used+=cost}});
  parts.forEach((part,i)=>{while(lines[i]&&lines[i]<needs[i]&&used+lh[i]<=room+.5){lines[i]++;used+=lh[i]}});
  return lines;
 };
 const badge=[...card.children].find(el=>el.classList.contains('module-content-badge'));
 let lines;
 if(!badge||!badge.offsetWidth||getComputedStyle(badge).display==='none')lines=allocate(height);
 else{
  const box=card.getBoundingClientRect(),mark=badge.getBoundingClientRect();
  const above=mark.top-box.top-card.clientTop-padTop-2;
  const room=Math.ceil(box.left+card.clientLeft+card.clientWidth-(parseFloat(cs.paddingRight)||0)-mark.left+3);
  const free=allocate(above);
  if(above>=lh[0]&&free.every((n,i)=>n===needs[i]))lines=free;
  else if(width-room>=40){
   lines=allocate(height);
   for(let pass=0;pass<3;pass++){
    let y=0,changed=false;
    parts.forEach((part,i)=>{if(!lines[i])return;const end=y+(y?gap:0)+lines[i]*lh[i];if(end>above+.5&&!part.classList.contains('beside-badge')){part.classList.add('beside-badge');part.style.paddingRight=room+'px';changed=true}y=end});
    if(!changed)break;
    needs=parts.map((part,i)=>Math.max(1,Math.round(part.offsetHeight/lh[i])));
    lines=allocate(height);
   }
  }
  else if(above>=lh[0])lines=free;
  else{card.classList.add('weekly-badge-hidden');lines=allocate(height)}
 }
 parts.forEach((part,i)=>{part.style.setProperty('--lines',String(lines[i]||1));part.hidden=!lines[i]});
}

function dailyAgenda(){
 if(!appBootstrapping&&!timetable&&!timetableBusy&&!timetableAttempt)setTimeout(loadSchedule,0);
 const date=new Date(selectedDate),day=timetable?.days.find(d=>d.date===dateKey(date)),allEvents=(day?.events||[]).filter(matches),events=allEvents.filter(hasScheduleTime),untimed=allEvents.filter(m=>!hasScheduleTime(m));
 const emptyDay=!!day&&!(day.events||[]).length;
 const slots=(day?.slots||[]).filter(hasScheduleTime),starts=[...slots.map(s=>timeMinutes(s.start)),...events.map(e=>timeMinutes(e.start))],ends=[...slots.map(s=>timeMinutes(s.end)),...events.map(e=>timeMinutes(e.end))];
 // Like Lectio: the day runs from the first to the last module, taken from the timetable's own slot times.
 const start=starts.length?Math.min(...starts):480,end=ends.length?Math.max(...ends):960;
 const extraRows=scheduleExtraRows(slots,events);
 $('#content').innerHTML=`<section class="schedule-shell agenda-shell">${scheduleTop(new Date(selectedDate))}${scheduleDayStrip()}${timetableError?`<p class="notice">${esc(timetableError)}</p>`:''}<div class="daily-scroll ${emptyDay?'empty-day':''}"><div class="daily-timeline">${slots.map(s=>`<div class="daily-slot" style="${scheduleTimeStyle(s,start,end)}"><div class="daily-slot-time"><strong>${esc(s.number)}. modul</strong><span>${esc(scheduleSlotTime(s))}</span></div></div>`).join('')}${extraRows.map(s=>`<div class="daily-slot extra-slot" style="${scheduleTimeStyle(s,start,end)}"><div class="daily-slot-time"><span>${esc(scheduleSlotTime(s))}</span></div></div>`).join('')}${weekLanes(events).map(e=>{const m=e.m,index=events.indexOf(m),text=scheduleEventText(m);return `<div class="daily-module-pair ${e.columns>1?'overlapping':''}" data-answer-module="${esc(m.url)}" style="${scheduleTimeStyle(m,start,end)};left:calc(7.25rem + (100% - 8rem)*${e.lane/e.columns});width:calc((100% - 8rem)/${e.columns} - .375rem)"><button class="schedule-event daily-event subject-${esc(subject(m).toLowerCase())} ${m.activity_type==='Eksamen'?'exam-event':''} ${m.changed?'changed':''} ${m.cancelled?'cancelled':''}" data-agenda-event="${index}" data-work-module="${esc(m.url||'')}" aria-label="${esc(m.title+' '+m.start+'–'+m.end)}"><strong class="schedule-module-heading">${esc(text.header)}</strong>${text.topic?`<span class="daily-course schedule-module-topic">${esc(text.topic)}</span>`:''}${moduleContentBadge(m)}<span class="daily-event-time">${esc(m.time_text||m.start+'–'+m.end)}</span></button></div>`}).join('')}${emptyDay?'':scheduleNowLine(date,start,end,'daily-now')}${!day?`<p class="daily-empty">${timetableBusy?'Henter skema …':'Skemaet er ikke hentet.'}</p>`:emptyDay?'':!events.length&&!untimed.length?'<p class="daily-empty">Ingen moduler matcher din søgning.</p>':''}</div>${untimed.length?`<div class="untimed-events"><span class="small muted">Uden klokkeslæt</span>${untimed.map((m,i)=>`<button class="btn" data-untimed="${i}">${esc(m.title)}</button>`).join('')}</div>`:''}</div>${timetableBusy?'<p class="schedule-loading" role="status">Henter skema …</p>':''}</section>`;
 fitScheduleCards();bindViewSwitch();bindScheduleDays();document.querySelectorAll('[data-untimed]').forEach(b=>b.onclick=()=>openScheduleModule(untimed[Number(b.dataset.untimed)]));document.querySelectorAll('[data-agenda-event]').forEach(b=>{const m=events[Number(b.dataset.agendaEvent)];b.onclick=()=>openScheduleModule(m);bindModuleHover(b,m)});
 bindScheduleHeader();
}

function isLongScheduleEvent(m){return hasScheduleTime(m)&&timeMinutes(m.end)-timeMinutes(m.start)>=240}
function weeklyScheduleLayout(days){
 const entries=days.map(d=>(d.data?.events||[]).filter(matches));
 const timed=entries.map(events=>events.filter(hasScheduleTime)),untimed=entries.map(events=>events.filter(m=>!hasScheduleTime(m)));
 const slots=days.reduce((all,d)=>{const found=(d.data?.slots||[]).filter(hasScheduleTime);return found.length>all.length?found:all},[]);
 const all=timed.flat(),starts=[...slots.map(s=>timeMinutes(s.start)),...all.map(m=>timeMinutes(m.start))],ends=[...slots.map(s=>timeMinutes(s.end)),...all.map(m=>timeMinutes(m.end))];
 const start=starts.length?Math.min(...starts):490,end=ends.length?Math.max(...ends):975;
 return {timed,untimed,slots,extraRows:scheduleExtraRows(slots,all),start,end,timelineHeight:Math.max(120,Math.round((end-start)*.9))};
}
function weeklyEventText(m){return scheduleEventText({...m,title:String(m.title||'').replace(/^\s*\d{1,2}:\d{2}\s*[-–—]\s*\d{1,2}:\d{2}\s*/,'')})}
function overview(){
 if(scheduleView==='day'){dailyAgenda();return}
 if(!appBootstrapping&&!timetable&&!timetableBusy&&!timetableAttempt)setTimeout(loadSchedule,0);
 const mon=new Date(selectedDate);mon.setDate(mon.getDate()-(mon.getDay()+6)%7);
 const days=Array.from({length:5},(_,i)=>{const date=new Date(mon);date.setDate(mon.getDate()+i);return {date,data:timetable?.days.find(d=>d.date===dateKey(date))}});
 const {timed,untimed,slots,extraRows,start,end,timelineHeight}=weeklyScheduleLayout(days);
 const weekDays=Array.from({length:7},(_,i)=>{const date=new Date(mon);date.setDate(mon.getDate()+i);return timetable?.days.find(day=>day.date===dateKey(date))});
 const emptyWeek=!appBootstrapping&&!timetableBusy&&!timetableError&&timetable?.available!==false&&weekDays.every(day=>day&&Array.isArray(day.events)&&day.events.length===0);
 const weekEmptyMessage=emptyWeek?`<div class="weekly-empty-state" role="status"><span class="weekly-empty-icon" aria-hidden="true">${ico('calendar')}</span><h3>Ingen moduler denne uge</h3><p>Uge ${weekNumber(selectedDate)} er hentet fra Lectio.<br>Der er ingen moduler eller aktiviteter i skemaet.</p></div>`:'';
 const now=new Date(),eventList=[],simple=globalThis.document?.documentElement?.dataset?.skin==='phone';
 $('#content').innerHTML=`<section class="schedule-shell weekly-shell">${scheduleTop(new Date(selectedDate))}${timetableError?`<div class="notice">${esc(timetableError)} ${timetable?'Senest hentede skema vises.':''}<button class="btn" id="scheduleRetry">Prøv igen</button></div>`:''}${scheduleDayStrip()}${!timetable?empty('calendar',timetableBusy?'Henter dit ugeskema …':'Skemaet er ikke hentet','Forbind Lectio under Forbindelser.'):`<div class="weekly-scroll"><div class="weekly-grid ${emptyWeek?'empty-week':''}" style="--weekly-timeline-height:${timelineHeight/16}rem"><div class="weekly-corner">Modul</div>${days.map((d,i)=>`<div class="weekly-day"><span class="schedule-date-strip weekly-day-pill">${scheduleDayPill(d.date,dateKey(d.date)===dateKey(now),`aria-label="Vis ${esc(d.date.toLocaleDateString('da-DK',{weekday:'long',day:'numeric',month:'long'}))} i dagsvisning"${dateKey(d.date)===dateKey(now)?' aria-current="date"':''}`)}</span>${untimed[i].map(m=>{const index=eventList.push(m)-1;return `<button class="btn weekly-untimed" data-event="${index}" aria-label="${esc(m.title+' · Uden klokkeslæt')}">${esc(m.title)}</button>`}).join('')}</div>`).join('')}<div class="weekly-times">${slots.map(s=>`<div class="weekly-slot-time" style="${scheduleTimeStyle(s,start,end)}"><strong>${esc(s.number)}. modul</strong><span>${esc(scheduleSlotTime(s))}</span></div>`).join('')}${extraRows.map(s=>`<div class="weekly-slot-time extra-slot" style="${scheduleTimeStyle(s,start,end)}"><span>${esc(scheduleSlotTime(s))}</span></div>`).join('')}</div>${days.map((d,i)=>`<div class="weekly-column ${dateKey(d.date)===dateKey(now)?'today':''}">${[...slots,...extraRows].map(s=>`<div class="weekly-slot${s.extra?' extra-slot':''}" style="${scheduleTimeStyle(s,start,end)}"></div>`).join('')}${!d.data?`<p class="weekly-unavailable">${timetableBusy?'Henter …':'Ikke hentet'}</p>`:''}${weekLanes(timed[i]).map(e=>{const m=e.m,index=eventList.push(m)-1,code=subject(m),text=weeklyEventText(m),long=isLongScheduleEvent(m);
 const label=simple&&!m.cancelled&&!long&&m.activity_type!=='Eksamen'&&subjectLabels[code]||'';
 const location=label?[text.teacher,text.room].filter(Boolean).join(' · '):'';
 return `<button class="schedule-event weekly-event${e.columns>1?' weekly-shared':''} subject-${esc(code.toLowerCase())} ${m.activity_type==='Eksamen'?'exam-event':''} ${long?'weekly-long-event':''} ${m.changed?'changed':''} ${m.cancelled?'cancelled':''}" style="${scheduleTimeStyle(m,start,end)};left:calc((100% - .5rem)*${e.lane/e.columns} + .375rem);width:calc((100% - .5rem)/${e.columns} - .25rem)" data-event="${index}" data-work-module="${esc(m.url||'')}" aria-label="${esc(m.title+' '+m.start+'–'+m.end)}" title="${esc(m.title+' · '+m.start+'–'+m.end)}"><strong class="schedule-module-heading">${esc(location?label:text.header)}</strong>${text.topic?`<span class="weekly-meta schedule-module-topic">${esc(text.topic)}</span>`:''}${long?`<span class="weekly-event-time">${esc(m.time_text||m.start+'–'+m.end)}</span>`:''}${location?'<span class="weekly-event-time lesson-place">'+esc(location)+'</span>':''}${moduleContentBadge(m)}${m.cancelled?'<span class="weekly-cancelled">Aflyst</span>':''}</button>`}).join('')}${scheduleNowLine(d.date,start,end,'weekly-now')}</div>`).join('')}${weekEmptyMessage}</div></div>`}${timetableBusy?'<p class="schedule-loading" role="status">Henter skema …</p>':''}</section>`;
 fitScheduleCards();
 $('#content').querySelectorAll('[data-event]').forEach(b=>{const m=eventList[Number(b.dataset.event)];b.onclick=()=>openScheduleModule(m);bindModuleHover(b,m)});
 bindScheduleHeader();bindViewSwitch();bindScheduleDays();
 if($('#scheduleRetry'))$('#scheduleRetry').onclick=loadSchedule;
}
// Lektier: the same tabs and search as Opgaver; each lesson is the timetable's card with a status,
// one list per day in module order. Only the chosen tab's days are drawn, and earlier days a few at a time:
// a school year is some 800 lessons, and drawing them all made the page slow.
let homeworkOnlyWithText=(()=>{try{return localStorage.getItem('homework-only-text')==='1'}catch{return false}})();
let homeworkTab='upcoming',homeworkQuery='',homeworkPastShown=14;
// The teacher's lines stay apart ("Læs om minimalisme · Minimalisme teori.docx"), not run together.
// A line of only bullets or dashes (a group list's "•") is left out, so the preview has no "· •" in it.
function homeworkLines(text){return String(text||'').split(/\n+/).map(l=>l.replace(/\s+/g,' ').trim()).filter(l=>/[\p{L}\p{N}]/u.test(l)).join(' · ')}
function homeworkText(m){return homeworkLines(m.homework_text)||homeworkLines(m.note)}
// What counts as homework. Text in Lectio's Lektier section is homework unless every sentence says otherwise:
// "Ingen læselektier", what happens in the lesson ("Vi mødes i kantinen", "på klassen", a programme), or a
// practical notice ("Husk computer", group lists). Hiding real homework is worse than showing one lesson too
// many, so a reading list, an exercise number or a bare link stays. A teacher's note is held to the strict rule:
// it counts only when its words ask for work before the lesson ("Lektie: læs …", "s. 12-20", "Read chapter 3").
const HOMEWORK_NONE=/(?<!\p{L})(?:ingen|intet|ikke\s+(?:nogen|noget|have)|no)\s+(?:\p{L}+\s+)?(?:\p{L}*lekti\p{L}*|forberedelse|hjemmearbejde|homework|reading)|(?<!\p{L})lektiefri/iu;
const HOMEWORK_IN_CLASS=/^\s*(?:[-–•*]\s*)?(?:vi|we)(?!\p{L})|(?<!\p{L})(?:i\s+timen|på\s+timen|i\s+klassen|på\s+klassen|i\s+fællesskab|i\s+grupper|in\s+class|i\s+dette\s+modul|i\s+dag\s+skal\s+vi|vi\s+skal\s+i\s+dag|today\s+(?:we|we['’]ll)|mødes|kantinen?|lokale|aflyst)(?!\p{L})|^\s*(?:program|dagsorden|plan\s+for\s+(?:modul\p{L}*|timen))(?!\p{L})/iu;
const HOMEWORK_BEFORE=/(?<!\p{L})(?:før\s+timen|til\s+timen|til\s+i\s+dag|til\s+næste\s+gang|derhjemme|lekti(?:e|er|en)|homework|for\s+today|before\s+class|have\s+(?:lavet|læst|set))(?!\p{L})/iu;
const HOMEWORK_PRACTICAL=/^\s*(?:husk|medbring|tag|bring)\s+(?:\p{L}+\s+)?(?:computer|pc|mac|oplader|høretelefoner|headset|lommeregner|penalhus|laptop|charger|blyant|kuglepind|pencil|pen)(?!\p{L})|^\s*(?:fremlæggelser\s+)?gruppe\s+\d|^\s*titel(?!\p{L})|^\s*undervisningsbeskrivelse:?\s*$|^\s*(?:afslutning|opsummering)(?!\p{L})/iu;
// A study café or other open offer mentions homework without setting any.
const HOMEWORK_OFFER=/(?<!\p{L})(?:studiecaf[eé]|frivilligt?\s+tilbud|kom\s+forbi)(?!\p{L})/iu;
// The teacher is away or lays out the lesson: what follows is the work in class, not before it.
const HOMEWORK_LESSON_PLAN=/^\s*(?:program|dagsorden)(?!\p{L})|(?<!\p{L})(?:arbejde\s+selv|mål\s+med\s+timen|programmet)(?!\p{L})/iu;
const HOMEWORK_ASK=[
 /(?<!\p{L})\p{L}*lekti(?:e|er|en|erne)(?!\p{L})|(?<!\p{L})homework(?!\p{L})/iu,
 /(?<!\p{L})(?:gen(?:nem)?)?l[æe]s(?:e|es|ning|t)?(?!\p{L})|(?<!\p{L})(?:read|watch|finish|complete|prepare|revise|review)(?!\p{L})/iu,
 /(?<!\p{L})forbered\p{L}*|(?<!\p{L})medbring(?!\p{L})/iu,
 /(?<!\p{L})(?:se|hør|kig\s+på)\s(?:.*\s)?(?:\p{L}*video\p{L}*|klip(?:pet)?|film(?:en)?|podcast\p{L}*|\p{L}*dokumentar\p{L}*|udsendelse\p{L}*)(?!\p{L})/iu,
 /(?<!\p{L})(?:s|pp?)\.\s*\d|(?<!\p{L})sider?\s*\d|\d+\s*sider?(?!\p{L})|(?<!\p{L})kap(?:itel|\.)\s*\d|(?<!\p{L})(?:opg(?:ave)?\.?|exercise|øvelse)\s*\d/iu,
 /(?<!\p{L})(?:lav|løs|regn|beregn|besvar|færdiggør|skriv|do|answer)\p{L}*\s+(?:\p{L}+\s+)?(?:opg\p{L}*|øvelse\p{L}*|spørgsmål\p{L}*|questions?|exercises?|\d)/iu,
 /(?<!\p{L})(?:før\s+timen|til\s+(?:i\s+dag|timen|næste\s+gang)|derhjemme|færdige?\s+med|have\s+(?:lavet|læst|set))(?!\p{L})/iu,
];
// Sentences end at a line break or at ". " before a capital letter, so "s. 12", "kap. 3" and "60 min. af" stay whole.
function homeworkSentences(text){return String(text||'').split(/\n+|(?<=[.!?])\s+(?=\p{Lu})/u).map(c=>c.replace(/\s+/g,' ').trim()).filter(c=>/[\p{L}\d]/u.test(c))}
// "Ingen lektier, men læs kap. 2": the part after the negation can still ask for work.
function homeworkParts(sentence){return sentence.split(/,|(?<!\p{L})(?:men|but)(?!\p{L})/iu).map(c=>c.trim()).filter(Boolean)}
function homeworkAsks(part){return HOMEWORK_ASK.some(r=>r.test(part))}
const homeworkInClass=part=>HOMEWORK_IN_CLASS.test(part)&&!HOMEWORK_BEFORE.test(part);
function homeworkSectionAsks(sentence){
 if(HOMEWORK_NONE.test(sentence))return homeworkParts(sentence).some(p=>!HOMEWORK_NONE.test(p)&&homeworkAsks(p));
 return !HOMEWORK_PRACTICAL.test(sentence)&&!HOMEWORK_OFFER.test(sentence)&&!homeworkInClass(sentence);
}
function homeworkNoteAsks(sentence){
 if(HOMEWORK_OFFER.test(sentence)||HOMEWORK_PRACTICAL.test(sentence)||homeworkInClass(sentence))return false;
 return homeworkParts(sentence).some(p=>!HOMEWORK_NONE.test(p)&&!homeworkInClass(p)&&homeworkAsks(p));
}
function homeworkAsked(m){
 const section=homeworkSentences(m.homework_text),note=homeworkSentences(m.note);
 // A programme for the lesson lists what happens in class; only work set for before the lesson counts there.
 const sectionPlan=section.length&&HOMEWORK_LESSON_PLAN.test(section[0]);
 if(sectionPlan?section.some(s=>HOMEWORK_BEFORE.test(s)&&!HOMEWORK_NONE.test(s)):section.some(homeworkSectionAsks))return true;
 // A note that says "Ingen læselektier" or lays out the lesson only counts for work it sets before the lesson.
 const strict=note.some(s=>HOMEWORK_NONE.test(s)||HOMEWORK_LESSON_PLAN.test(s));
 return note.some(s=>strict?homeworkParts(s).some(p=>HOMEWORK_BEFORE.test(p)&&!HOMEWORK_NONE.test(p)&&!HOMEWORK_OFFER.test(p)):homeworkNoteAsks(s));
}
// The teacher said in so many words that there is nothing to prepare.
function homeworkNone(m){return homeworkSentences(`${m.homework_text||''}\n${m.note||''}`).some(c=>HOMEWORK_NONE.test(c))}
function homeworkStatus(m){
 if(snapshot.profile.done.includes(m.url))return ['submitted','Læst'];
 if(homeworkAsked(m))return ['waiting','Lektie'];
 if(homeworkNone(m))return ['plain','Ingen lektier'];
 if(homeworkLines(m.homework_text)||homeworkLines(m.note))return ['plain','Note'];
 if(homeworkLines(m.other_text)||(m.links||[]).length)return ['plain','Materiale'];
 return null;
}
// "ma 16/11 2. modul - 3I DA • strk • 5.02 - Emne" or, outside the timetable's modules,
// "ti 3/11 13:40 - 15:00 - ... • sibn - Studiecafé": when, team and topic.
function homeworkTitleParts(title){
 const range=String(title).match(/\b(\d{1,2}:\d{2}) - (\d{1,2}:\d{2}) - (.*)$/),number=String(title).match(/(\d+)\. modul/);
 const rest=range?range[3].split(' - '):String(title).split(' - ').slice(1);
 const team=(rest[0]||'').replace(/^\.\.\.\s*(?:•\s*)?/,'').trim();
 return {when:range?range[1]+'–'+range[2]:number?number[1]+'. modul':'',team,topic:rest.slice(1).join(' - ')};
}
function homeworkRow(m,i){
 // The same card as in the timetable: team, teacher and room on top, the topic under it, the time in the corner.
 const {when,team,topic}=homeworkTitleParts(m.title);
 const text=homeworkText(m)||homeworkLines(m.other_text),links=(m.links||[]).length,status=homeworkStatus(m);
 const corner=[when,links?links+(links===1?' materiale':' materialer'):''].filter(Boolean).join(' · ');
 // A lesson whose title holds no team (a morning assembly) is named by its topic.
 const heading=team||topic||m.title||'Modul',under=team?topic:'';
 return `<button class="homework-module${m.changed?' changed':''}${m.cancelled?' cancelled':''}" data-module="${i}"><strong class="homework-module-heading">${esc(heading)}</strong>${under?`<span class="homework-module-topic">${esc(under)}</span>`:''}${text?`<span class="homework-preview">${esc(text.slice(0,260))}</span>`:''}${status?assignmentBadge(status[0],status[1]):''}${corner?`<span class="homework-module-time">${esc(corner)}</span>`:''}</button>`;
}
function homeworkDate(m){
 // The lesson's own date; the title only holds day/month, so its year would be a guess.
 if(/^\d{4}-\d{2}-\d{2}$/.test(m.module_date||''))return new Date(m.module_date+'T00:00:00');
 const d=moduleDate(m);if(d)d.setHours(0,0,0,0);return d;
}
function homeworkDaySection(date,items,today){
 const order=m=>Number((m.title.match(/(\d+)\. modul/)||[])[1]||99),d=data();
 const lessons=items.filter(m=>!isStudySupportModule(m)).sort((a,b)=>order(a)-order(b));
 const offers=items.filter(m=>isStudySupportModule(m));
 const shown=homeworkOnlyWithText?lessons.filter(homeworkAsked):lessons;
 if(!shown.length&&(homeworkOnlyWithText||!offers.length))return '';
 const withText=lessons.filter(homeworkAsked).length,isToday=date&&date.getTime()===today.getTime();
 let label=date?date.toLocaleDateString('da-DK',{weekday:'long',day:'numeric',month:'long'}):'Dato ikke angivet';label=label.charAt(0).toUpperCase()+label.slice(1);
 const row=m=>homeworkRow(m,d.modules.indexOf(m));
 return `<section class="homework-day ${isToday?'is-today':''}"><header class="homework-day-head"><h2>${esc(label)}${isToday?' <span class="homework-today">I dag</span>':''}</h2>${lessons.length?`<span>${withText} af ${lessons.length} med lektier</span>`:''}</header><div class="homework-list">${shown.map(row).join('')}${offers.length?`<details class="homework-offers"${homeworkQuery.trim()?' open':''}><summary>${ico('arrow')}<span>Frivillige tilbud</span><small>${offers.length}</small></summary>${offers.map(row).join('')}</details>`:''}</div></section>`;
}
function homeworkDays(){
 const q=homeworkQuery.trim().toLocaleLowerCase('da'),today=new Date();today.setHours(0,0,0,0);
 const hit=m=>!q||[m.title,m.subject,subjectName(subject(m)),m.note,m.homework_text,m.other_text].join('\n').toLocaleLowerCase('da').includes(q);
 const days=new Map();
 for(const m of data().modules){
  if(!matches(m)||!hit(m))continue;
  const date=homeworkDate(m),key=date?date.getTime():Infinity;
  if(!days.has(key))days.set(key,{date,items:[]});days.get(key).items.push(m);
 }
 const all=[...days.entries()].sort(([a],[b])=>a-b);
 // Today and the coming days in order (undated last); earlier days newest first.
 return {today,upcoming:all.filter(([key])=>key>=today.getTime()),past:all.filter(([key])=>key<today.getTime()).reverse()};
}
function homeworkList(){
 const list=$('#homeworkList');if(!list)return;
 const {today,upcoming,past}=homeworkDays();
 // The tabs count lessons with homework; while searching, what the search found.
 const searching=!!homeworkQuery.trim(),count=days=>days.reduce((n,[,day])=>n+day.items.filter(m=>searching||!isStudySupportModule(m)&&homeworkAsked(m)).length,0);
 document.querySelectorAll('[data-homework-tab]').forEach(b=>{
  const on=b.dataset.homeworkTab===homeworkTab;b.classList.toggle('selected',on);b.setAttribute('aria-pressed',on);
  b.querySelector('span').textContent=count(b.dataset.homeworkTab==='past'?past:upcoming);
 });
 const sections=[];let more=false;
 for(const [,day] of homeworkTab==='past'?past:upcoming){
  const html=homeworkDaySection(day.date,day.items,today);if(!html)continue;
  if(homeworkTab==='past'&&sections.length>=homeworkPastShown){more=true;break}
  sections.push(html);
 }
 const other=homeworkTab==='past'?upcoming:past;
 const nothing=homeworkQuery.trim()?['Ingen lektier passer til søgningen',count(other)?'Prøv et andet ord, eller se under '+(homeworkTab==='past'?'Kommende':'Tidligere')+'.':'Prøv et andet ord.']
  :homeworkOnlyWithText?['Ingen moduler med lektier','Slå "Kun med lektier" fra for at se alle moduler.']
  :homeworkTab==='past'?['Ingen tidligere moduler','Her kommer de dage, der er gået.']:['Ingen kommende moduler','Tidligere dage ligger under Tidligere.'];
 list.innerHTML=sections.length?sections.join('')+(more?'<button type="button" class="btn homework-more" id="homeworkMore">Vis flere dage</button>':''):empty('book',nothing[0],nothing[1]);
 // A card opens the lesson it shows: a hidden window's lessons are replaced without drawing the list again.
 const lessons=data().modules;list.querySelectorAll('[data-module]').forEach(b=>b.onclick=()=>openModule(Number(b.dataset.module),lessons));
 const next=$('#homeworkMore');if(next)next.onclick=()=>{homeworkPastShown+=14;homeworkList()};
}
function homework(){
 if(!data().modules.length){$('#content').innerHTML=empty('book','Ingen lektier at vise','Hent fra Lectio for at se dine lektier.');return}
 // A refresh from Lectio redraws only the list: the search field keeps its text and its cursor.
 if($('#content #homeworkList')){homeworkList();return}
 $('#content').innerHTML=`<div class="assignment-toolbar"><div class="assignment-tabs" role="group" aria-label="Periode">${[['upcoming','Kommende'],['past','Tidligere']].map(([id,label])=>`<button type="button" data-homework-tab="${id}" aria-pressed="${homeworkTab===id}" class="${homeworkTab===id?'selected':''}">${label}<span></span></button>`).join('')}</div></div><div class="assignment-searchbar"><label class="assignment-search">${ico('search')}<input id="homeworkSearch" type="search" placeholder="Søg i lektier" aria-label="Søg i lektier" value="${esc(homeworkQuery)}"></label><button type="button" class="btn homework-only ${homeworkOnlyWithText?'selected':''}" id="homeworkOnlyText" aria-pressed="${homeworkOnlyWithText}">${ico('check')}Kun med lektier</button></div><section class="nyt" id="homeworkAgain" hidden></section><div id="homeworkList"></div>`;
 if(typeof nytAgainLoad==='function')nytAgainLoad();
 document.querySelectorAll('[data-homework-tab]').forEach(b=>b.onclick=()=>{homeworkTab=b.dataset.homeworkTab;homeworkPastShown=14;homeworkList()});
 $('#homeworkSearch').oninput=e=>{homeworkQuery=e.target.value;homeworkPastShown=14;homeworkList()};
 const only=$('#homeworkOnlyText');
 only.onclick=()=>{homeworkOnlyWithText=!homeworkOnlyWithText;try{localStorage.setItem('homework-only-text',homeworkOnlyWithText?'1':'0')}catch{}only.classList.toggle('selected',homeworkOnlyWithText);only.setAttribute('aria-pressed',homeworkOnlyWithText);homeworkList()};
 homeworkList();
}

function answerFileCards(i){return `<section class="answer-files"><div class="answer-files-heading"><h3>${['queued','preparing','running'].includes(i.status)?'Filer fra den tidligere besvarelse':'Dine færdige filer'}</h3><p>Forklaringer i Word · beregninger med formler i Excel</p></div><div class="answer-file-grid">${i.word?`<button class="answer-file-card word" data-answer-word="${esc(i.id)}"><span class="file-type">${wordIcon()}</span><span><strong>Word-besvarelse</strong><small>Åbn og rediger i Word</small></span><span aria-hidden="true">↗</span></button>`:''}${(i.excel_files||[]).map((f,index)=>`<button class="answer-file-card excel" data-answer-excel="${esc(i.id)}" data-excel-index="${index}"><span class="file-type">X</span><span><strong>${esc(f.title)}</strong><small>Åbn i Excel · formler og beregninger</small></span><span aria-hidden="true">↗</span></button>`).join('')}</div>${!(i.excel_files||[]).length&&(i.sources||[]).some(s=>s.source_kind==='excel')?'<p class="muted small">Der er endnu ingen færdige Excel-filer. Vælg Lav igen for at lave Word og Excel sammen.</p>':''}</section>`}
function answerSections(text,tasks=[]){
 const blocks=[];let title='Besvarelse',body=[];
 const flush=()=>{if(body.some(x=>x.trim()))blocks.push({title,text:body.join('\n')});body=[]};
 for(const line of String(text||'').split('\n')){const h=line.match(/^#{1,2}\s+(.+)/);if(h){flush();title=h[1]}else body.push(line)}flush();
 const key=t=>{const n=String(t).match(/^(opgave|case)\s+(\d+)\.(\d+)(?![\d.])/i);return n?`${n[1].toLowerCase()} ${Number(n[2])}.${Number(n[3])}`:String(t).trim().toLowerCase()};
 const used=new Set();
 return blocks.map(b=>{
  // Only attach an unambiguous exact task title/number; never use fuzzy guesses.
  const combined=/\b(?:og|and)\s+\d+\.\d+/i.test(b.title);
  const matches=combined?[]:tasks.filter(t=>!t.error&&key(t.title)===key(b.title));
  const task=matches.length===1?matches[0]:null;if(task)used.add(task);
  const question=task&&!b.text.includes('**Opgavetekst**')&&!b.text.includes('**Svar**')?`<div class="paired-question"><span class="paired-label">Opgaven</span>${moduleReadableText(task.text||'')}</div>`:'';
  return modulePanel(task?.display_title||b.title,`${question}<div class="paired-response"><span class="paired-label">${/kilder/i.test(b.title)?'Kildegrundlag':'Besvarelse'}</span><div class="answer-document">${answerMarkup(b.text)}</div></div>`);
 }).join('')+(tasks.filter(t=>!used.has(t)).length?modulePanel('Øvrigt opgavegrundlag',tasks.filter(t=>!used.has(t)).map(t=>`<details class="module-resource-excerpt"><summary>${esc(t.display_title||t.title)}</summary>${t.error?`<p class="notice">${esc(t.error)}</p>`:moduleReadableText(t.text||'')}</details>`).join('')):'')||modulePanel('Besvarelse','<p>Der er endnu ikke skrevet et svar.</p>');
}
function withoutSourceCodes(value){
 // Keep these rules aligned with lectio_core/materials/source_labels.py and its shared fixtures.
 let text=String(value||'');
 const label=String.raw`[KW](?:\d+|\(\s*\d+\s*\))(?:[ \t]*[-–—][ \t]*(?:[KW])?\d+)?`;
 const separator=String.raw`[ \t]*(?:[,;]|\bog\b|\band\b|&)[ \t]*`,sequence=label+'(?:'+separator+label+')*';
 const onlyLabels=new RegExp('^\\s*'+label+'(?:'+separator+'(?:'+label+'|\\d+))*\\s*$','i');
 const tokens=()=>new RegExp('(?<![\\p{L}\\p{N}_$])'+label+'(?![\\p{L}\\p{N}_])','giu');
 if(!tokens().test(text))return text;
 const saved=[],protect=value=>{saved.push(value);return '\ue100'+(saved.length-1)+'\ue101'};
 text=text.replace(/`([^`\n]+)`/g,(whole,body)=>onlyLabels.test(body)?body:whole);
 text=text.replace(/```[^\n]*\n[\s\S]*?(?:```|$)|`[^`\n]+`|https?:\/\/[^\s<>]+/g,protect);
 const cellContext=/(?:celler?|cellen|cells?|området?|range)\s+(?:(?:\$?[A-Z]{1,3}\$?\d+)\s*(?:[:,;]|og|and|til|[-–—])\s*)*$/i;
 const dataLabel=String.raw`(?:varen(?:ummer|r\.?)|artikel(?:nummer|nr\.?)|produkt(?:kode|nummer)|konto(?:nummer|nr\.?)?|ordre(?:nummer|nr\.?)|SKU|vitamin)`;
 text=text.replace(tokens(),(whole,offset,original)=>{
  const before=original.slice(0,offset),after=original.slice(offset+whole.length);
  // A bare W100/K113 outside a citation bracket is a product or account name, not a source ID.
  if(!/[(\[][^()\[\]\n]*$/.test(before)&&/^[KW]\d{3,}$/i.test(whole))return protect(whole);
  const table=[];for(const line of before.split('\n').reverse()){if(!line.trimStart().startsWith('|'))break;table.push(line)}
  return before.endsWith('!')||cellContext.test(before.slice(-120))||new RegExp(dataLabel+'\\s*[:=]?\\s*$','i').test(before.slice(-80))||(table.length&&new RegExp(dataLabel,'i').test(table.join('\n')))||/[=+*/×÷^][ \t]*$/.test(before)||/^[ \t]*(?:[=+*/×÷^]|:\$?[A-Z]{1,3}\$?\d+)/i.test(after)||(/[A-Z]\d+:$/i.test(before))?protect(whole):whole;
 });
 if(!tokens().test(text))return String(value||'');
 text=text.replace(new RegExp('(\\*\\*|__|\\*|_)(?:\\(|\\[)?('+sequence+')(?:\\)|\\])?\\1','gi'),'');
 text=text.replace(/(?:\(([^()\n]*)\)|\[([^\[\]\n]*)\])(?:[ \t]*[,;][ \t]*)?/g,(whole,a,b)=>onlyLabels.test(a||b||'')?'':whole);
 text=text.replace(new RegExp('(?<!\\w)(kildehenvisning(?:en)?|henvisning(?:en)?)[ \\t]+til[ \\t]+'+sequence+'(?!\\w)','gi'),'$1');
 text=text.replace(new RegExp('(\\*\\*|__|\\*|_)('+sequence+')\\1','gi'),'');
 text=text.replace(new RegExp('(?<![\\p{L}\\p{N}_$])'+sequence+'(?![\\p{L}\\p{N}_])(?:[ \\t]*[,;][ \\t]*)?','giu'),'');
 for(let i=0;i<3;i++){
  text=text.replace(/([\[(])[ \t]*[,;]?[ \t]*/g,'$1').replace(/[ \t]*[,;]?[ \t]*([\])])/g,'$1').replace(/\([ \t]*\)|\[[ \t]*\]/g,'');
 }
 text=text.replace(/^[ \t]*(?:#{1,6}[ \t]*)?(?:Kilder?|Sources?)[ \t]*:[ \t]*$/gim,'').replace(/(?<=\S)[ \t]{2,}/g,' ').replace(/[ \t]+([.,;:!?])/g,'$1').replace(/(?<!\.)\.[ \t]*\.(?!\.)/g,'.').replace(/[ \t]+(?=\n|$)/g,'').trim();
 return text.replace(/\ue100(\d+)\ue101/g,(_,index)=>saved[Number(index)]);
}
function answerMarkup(text){
 const lines=withoutSourceCodes(text).split('\n'),out=[];let quote=[];
 // Quoted lines in a row are one quote, also across blank lines; an empty quoted line adds nothing.
 const endQuote=()=>{if(quote.length)out.push('<blockquote class="answer-quote">'+quote.join('<br>')+'</blockquote>');quote=[]};
 // ==tekst== and =={farve}tekst== are highlights (a "highlight with different colours" task).
 const marks={gul:'yellow',yellow:'yellow',grøn:'green',green:'green',blå:'blue',blue:'blue',turkis:'blue',turquoise:'blue',lyserød:'pink',pink:'pink',rød:'pink',red:'pink',grå:'gray',grey:'gray',gray:'gray'};
 const safe=value=>esc(value).replace(/`([^`]+)`/g,'<code>$1</code>').replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>').replace(/==(?:\{([a-zæøå]+)\})?(?=\S)(.+?)(?<=\S)==/gi,(_,colour,body)=>/^(?:understreg|understregning|underline)$/i.test(colour||'')?`<u>${body}</u>`:`<mark class="answer-mark answer-mark-${marks[(colour||'gul').toLowerCase()]||'yellow'}">${body}</mark>`);
 const cells=line=>line.trim().replace(/^\||\|$/g,'').split(/(?<!\\)\|/).map(c=>c.trim().replace(/\\\|/g,'|'));
 for(let i=0;i<lines.length;i++){
  const line=lines[i],header=cells(line),separator=i+1<lines.length?cells(lines[i+1]):[];
  if(/^\s*>\s?/.test(line)){const body=line.replace(/^\s*>\s?/,'');if(body.trim())quote.push(safe(body.replace(/^\s*[-*]\s+/,'• ')));continue}
  if(line.trim())endQuote();
  if(line.includes('|')&&header.length>1&&separator.length===header.length&&separator.every(c=>/^:?-{3,}:?$/.test(c))){
   const rows=[];let end=i+2;
   while(end<lines.length&&lines[end].includes('|')&&cells(lines[end]).length===header.length){rows.push(cells(lines[end]));end++}
   if(rows.length){out.push(`<div class="answer-table-wrap"><table class="answer-table"><thead><tr>${header.map(c=>`<th scope="col">${safe(c)}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map(c=>`<td>${safe(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`);i=end-1;continue}
  }
  const heading=line.match(/^(#{1,6})\s+(.+)/);
  if(heading)out.push('<h3>'+safe(heading[2])+'</h3>');
  else if(/^[-*] /.test(line))out.push('<p style="margin:4px 0 4px 14px">• '+safe(line.slice(2))+'</p>');
  else if(line.trim())out.push('<p>'+safe(line)+'</p>');
 }
 endQuote();return out.join('');
}

// File references are saved separately so uploads never replace a typed draft.
const instructionReferenceJobs=new Map(),instructionReferenceMessages=new Map();
const instructionReferenceExtensions=['docx','xlsx','pdf','pptx','txt','md','png','jpg','jpeg'];
function instructionReferences(subject,scope){return (snapshot.answers?.instruction_references||[]).filter(r=>r.subject===subject&&(!scope||r.scope===scope))}
function instructionReferenceKey(subject,scope){return JSON.stringify([subject,scope])}
function instructionReferenceRoot(scope){return $('#'+(scope==='layout'?'taskLayout':'instruction')+'References')}
function instructionReferenceIcon(reference){
 const kind=String(reference.kind||reference.name?.split('.').pop()||'').toLowerCase();
 if(kind==='docx'||kind==='word')return wordIcon();
 if(kind==='xlsx'||kind==='excel')return bookFormatIcon('Excel');
 if(kind==='pptx'||kind==='ppt'||kind==='powerpoint')return bookFormatIcon('PowerPoint');
 return kind==='pdf'?bookFormatIcon('PDF'):ico('file');
}
function fileNameIcon(name){return instructionReferenceIcon({name:String(name||'').split(/[?#]/)[0]})}
function renderInstructionReferences(scope,subject=instructionSubject){
 if(page!=='instructions'||instructionSubject!==subject)return;
 const root=instructionReferenceRoot(scope);if(!root)return;
 const key=instructionReferenceKey(subject,scope),refs=instructionReferences(subject,scope),jobs=instructionReferenceJobs.get(key)||[],message=instructionReferenceMessages.get(key)||'';
 const busy=jobs.some(j=>j.status==='uploading'),signature=JSON.stringify([subject,refs,jobs.map(j=>[j.name,j.status,j.error]),message]);
 if(root.dataset.referenceSignature===signature)return;
 root.dataset.referenceSignature=signature;
 root.innerHTML=`<div class="instruction-reference-heading"><div><h3>Filer som forbillede <span>${refs.length||''}</span></h3><p>Bruges som forbillede i nye dokumenter</p></div><button class="btn instruction-reference-add" type="button" ${busy?'disabled':''}>${ico('link')} Tilføj filer</button><input class="instruction-reference-input" type="file" multiple accept="${instructionReferenceExtensions.map(x=>'.'+x).join(',')}" hidden aria-label="Tilføj filer som forbillede til ${scope==='layout'?'opgaveopsætning':'instruktion'}"></div><div class="instruction-reference-list">${refs.map(r=>`<div class="instruction-reference-card"><button class="instruction-reference-open" type="button" data-reference-open="${esc(r.id)}" title="Åbn ${esc(r.name)}"><span class="instruction-reference-icon">${instructionReferenceIcon(r)}</span><span><strong>${esc(r.name)}</strong><small>${esc(r.summary||'Strukturen er klar til brug')}</small></span></button><button class="instruction-reference-remove" type="button" data-reference-remove="${esc(r.id)}" aria-label="Fjern tilknytning til ${esc(r.name)}" title="Fjern tilknytning">${ico('close')}</button></div>`).join('')}${jobs.map((j,i)=>`<div class="instruction-reference-job ${j.status==='error'?'is-error':''}"><span>${ico('file')}</span><div><strong>${esc(j.name)}</strong><small role="status">${esc(j.error||'Læser struktur og gemmer …')}</small></div>${j.status==='error'?`<button class="btn text" type="button" data-reference-retry="${i}">Prøv igen</button><button class="instruction-reference-remove" type="button" data-reference-dismiss="${i}" aria-label="Fjern ${esc(j.name)} fra køen">${ico('close')}</button>`:''}</div>`).join('')}</div>${!refs.length&&!jobs.length?'<div class="instruction-reference-drop">Træk filer hertil, eller vælg Tilføj filer.</div>':''}<p class="instruction-reference-status" role="status" aria-live="polite">${esc(message)}</p>`;
 const input=root.querySelector('.instruction-reference-input');
 root.querySelector('.instruction-reference-add').onclick=()=>input.click();
 input.onchange=e=>{const files=[...e.target.files];e.target.value='';return addInstructionReferenceFiles(subject,scope,files)};
 root.ondragover=e=>{if(e.dataTransfer?.types?.includes('Files')){e.preventDefault();root.classList.add('is-dragging')}};
 root.ondragleave=e=>{if(!root.contains(e.relatedTarget))root.classList.remove('is-dragging')};
 root.ondrop=e=>{e.preventDefault();root.classList.remove('is-dragging');if(e.dataTransfer?.files?.length)return addInstructionReferenceFiles(subject,scope,[...e.dataTransfer.files])};
 root.querySelectorAll('[data-reference-open]').forEach(b=>b.onclick=async()=>{
  b.disabled=true;try{await api('instruction-reference-open',{id:b.dataset.referenceOpen});}catch(e){instructionReferenceMessages.set(key,e.message);renderInstructionReferences(scope,subject)}finally{b.disabled=false}
 });
 for(const reference of refs.filter(r=>r.purpose==='calculation')){
  const card=root.querySelector(`[data-reference-open="${reference.id}"]`)?.closest('.instruction-reference-card');
  if(card){card.classList.add('has-calculation-method');card.insertAdjacentHTML('beforeend',`<details class="instruction-calculation-method"><summary>Beregningsmetode</summary><p>${esc(reference.analysis?.method?.instruction||'')}</p><small>Anvendes på relevante opgaver ved Opdatér i modulet.</small></details>`)}
 }
 root.querySelectorAll('[data-reference-remove]').forEach(b=>b.onclick=async()=>{
  if(b.disabled)return;b.disabled=true;
  try{await api('instruction-reference-remove',{id:b.dataset.referenceRemove,subject,scope});snapshot.answers.instruction_references=(snapshot.answers.instruction_references||[]).filter(r=>r.id!==b.dataset.referenceRemove);instructionReferenceMessages.set(key,'Tilknytningen er fjernet');renderInstructionReferences(scope,subject);paintInstructionStatus()}
  catch(e){instructionReferenceMessages.set(key,e.message);renderInstructionReferences(scope,subject)}finally{b.disabled=false}
 });
 root.querySelectorAll('[data-reference-retry]').forEach(b=>b.onclick=()=>{
  const job=(instructionReferenceJobs.get(key)||[])[Number(b.dataset.referenceRetry)];if(!job||busy)return;
  instructionReferenceJobs.set(key,jobs.filter(j=>j!==job));return addInstructionReferenceFiles(subject,scope,[job.file]);
 });
 root.querySelectorAll('[data-reference-dismiss]').forEach(b=>b.onclick=()=>{instructionReferenceJobs.set(key,jobs.filter((j,i)=>i!==Number(b.dataset.referenceDismiss)));renderInstructionReferences(scope,subject)});
}
function readInstructionReferenceFile(file){return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]);reader.onerror=()=>reject(Error('Filen kunne ikke læses.'));reader.readAsDataURL(file)})}
async function addInstructionReferenceFiles(subject,scope,files){
 const key=instructionReferenceKey(subject,scope),existing=instructionReferenceJobs.get(key)||[];
 // One at a time. A file dropped meanwhile stands in the list with "Prøv igen"; it was gone without a word.
 const busy=existing.some(j=>j.status==='uploading');
 const jobs=files.map(file=>({file,name:file.name,status:busy?'error':'uploading',error:busy?'Vent, til den første fil er lagt ind, og tryk så Prøv igen.':''}));if(!jobs.length)return;
 instructionReferenceJobs.set(key,[...existing,...jobs]);instructionReferenceMessages.delete(key);renderInstructionReferences(scope,subject);
 if(busy)return;
 for(const job of jobs){
  try{
   const extension=String(job.file.name).split('.').pop().toLowerCase();
   if(!instructionReferenceExtensions.includes(extension))throw Error('Vælg Word, Excel, PDF, PowerPoint, tekst eller et billede.');
   if(job.file.size>20*1024*1024)throw Error('Vælg en fil på højst 20 MB.');
   const base64=await readInstructionReferenceFile(job.file),result=await api('instruction-reference-add',{subject,scope,name:job.file.name,base64});
   const reference=result.reference;if(!reference||reference.subject!==subject||reference.scope!==scope)throw Error('Filen blev ikke knyttet til det valgte fag. Prøv igen.');
   snapshot.answers.instruction_references=[...(snapshot.answers.instruction_references||[]).filter(r=>r.id!==reference.id),reference];
   instructionReferenceJobs.set(key,(instructionReferenceJobs.get(key)||[]).filter(j=>j!==job));
  }catch(e){job.status='error';job.error=e.message||'Filen kunne ikke tilføjes.'}
  renderInstructionReferences(scope,subject);
 }
 if(!(instructionReferenceJobs.get(key)||[]).some(j=>j.status==='error'))instructionReferenceMessages.set(key,jobs.length===1?'Filen er gemt og klar til nye dokumenter':'Filerne er gemt og klar til nye dokumenter');
 renderInstructionReferences(scope,subject);paintInstructionStatus();
}

const taskLayoutDrafts={},taskLayoutMessages={};let taskLayoutSaving='';
try{Object.assign(taskLayoutDrafts,JSON.parse(sessionStorage.getItem('lectio-task-layout-drafts-v2')||'{}'))}catch{}
function storeTaskLayoutDrafts(){try{sessionStorage.setItem('lectio-task-layout-drafts-v2',JSON.stringify(taskLayoutDrafts))}catch{}}
function taskLayoutState(name){
 const saved=snapshot.answers?.task_layouts?.[name]||'';let d=taskLayoutDrafts[name];
 if(!d||typeof d.text!=='string'||typeof d.base!=='string'||(d.text===d.base&&d.base!==saved))d=taskLayoutDrafts[name]={text:saved,base:saved};
 return d;
}
function taskLayoutChanged(name){return taskLayoutState(name).text.trim()!==(snapshot.answers?.task_layouts?.[name]||'')}
function instructionEditorMarkup(layout=false){
 const id=layout?'taskLayout':'instruction',limit=layout?'12.000':'8.000';
 return `<div class="instruction-editor-body"><div class="instruction-field-label"><label for="${id}Text">${layout?'Din opgaveopsætning':'Din instruktion'}</label><button class="instruction-template" id="${id}Template" type="button">${ico('file')} Brug skabelon</button></div><p class="instruction-help" id="${id}Help">${layout?'Rækkefølge, overskrifter og beregninger.':'Sprog, niveau og faglige krav.'}</p><textarea id="${id}Text" class="instruction-writing-area" rows="10" aria-describedby="${id}Help ${id}Count" placeholder=""></textarea><div class="instruction-under-field"><span title="Kladder bevares ved skift af fag og fane">Kladde gemmes i denne fane</span><span id="${id}Count">0 / ${limit}</span></div><section id="${id}References" class="instruction-references" aria-label="Filer som forbillede"></section></div><footer class="instruction-editor-footer"><span id="${id}Status" class="instruction-save-state" role="status" aria-live="polite"></span><div><button class="btn instruction-undo" id="${id}Undo" type="button">Fortryd</button><button class="btn primary instruction-save" id="${id}Save" type="button">Gem ændringer</button></div></footer>`;
}
function paintTaskLayoutStatus(){
 if(page!=='instructions'||!$('#taskLayoutText'))return;
 const name=instructionSubject,d=taskLayoutState(name),dirty=taskLayoutChanged(name),saving=taskLayoutSaving===name,msg=taskLayoutMessages[name];
 $('#taskLayoutCount').textContent=d.text.length.toLocaleString('da-DK')+' / 12.000';
 $('#taskLayoutCount').classList.toggle('over-limit',d.text.length>12000);
 $('#taskLayoutSave').disabled=!dirty||!!taskLayoutSaving||d.text.length>12000;
 $('#taskLayoutSave').textContent=saving?'Gemmer …':'Gem ændringer';
 $('#taskLayoutUndo').disabled=!dirty||saving;
 $('#taskLayoutStatus').textContent=msg?.error?msg.text:saving?'Gemmer …':dirty?'Ikke gemt':msg?.text||(snapshot.answers?.task_layouts?.[name]?'Gemt':'Standardopsætning');
 $('#taskLayoutStatus').className='instruction-save-state'+(msg?.error?' is-error':dirty?' is-dirty':'');
}
// The instruction fields grow with their text, so the page has one scrollbar instead of a second one inside the field.
// A field shown later (another tab) or made narrower is measured again when its size changes.
const writingAreaObserver=typeof ResizeObserver==='function'?new ResizeObserver(entries=>{for(const {target} of entries)if(target.offsetParent&&Math.abs(target.clientHeight-target.scrollHeight)>2)fitWritingArea(target)}):null;
function fitWritingArea(field){
 if(!field)return;
 writingAreaObserver?.observe(field);
 if(!field.offsetParent)return;
 // Shrinking to measure would make the page jump; keep the scroll position of whatever scrolls the page.
 let scroller=field.parentElement;
 while(scroller&&scroller!==document.body&&!/(auto|scroll)/.test(getComputedStyle(scroller).overflowY))scroller=scroller.parentElement;
 scroller=scroller&&scroller!==document.body?scroller:document.scrollingElement;
 const keep=scroller?.scrollTop;
 field.style.height='auto';field.style.height=(field.scrollHeight+2)+'px';
 if(scroller&&keep!==undefined)scroller.scrollTop=keep;
}
if(typeof document!=='undefined'&&document.addEventListener)document.addEventListener('input',event=>{if(event.target.classList?.contains('instruction-writing-area'))fitWritingArea(event.target)});
function setupTaskLayout(){
 const name=instructionSubject,root=$('#taskLayoutPanel');root.innerHTML=instructionEditorMarkup(true);
 const input=$('#taskLayoutText');input.value=taskLayoutState(name).text;fitWritingArea(input);
 input.oninput=()=>{taskLayoutState(name).text=input.value;delete taskLayoutMessages[name];storeTaskLayoutDrafts();paintTaskLayoutStatus();paintInstructionStatus()};
 input.onkeydown=e=>{if((e.metaKey||e.ctrlKey)&&e.key==='Enter'){e.preventDefault();if(!$('#taskLayoutSave').disabled)$('#taskLayoutSave').click()}};
 $('#taskLayoutTemplate').onclick=()=>{
  const template=snapshot.answers?.default_task_layouts?.[name]||'';
  // The template is put in once: a second press says it is there (13.12.2026: each press added it again, past the limit).
  if(template.trim()&&input.value.includes(template.trim())){input.focus();toast('Skabelonen står der allerede.');return}
  input.focus();input.setRangeText((input.value?'\n\n':'')+template,input.selectionStart,input.selectionEnd,'end');input.oninput();
 };
 $('#taskLayoutUndo').onclick=()=>{delete taskLayoutDrafts[name];delete taskLayoutMessages[name];storeTaskLayoutDrafts();setupTaskLayout();paintInstructionStatus()};
 $('#taskLayoutSave').onclick=async()=>{
  if(taskLayoutSaving||!taskLayoutChanged(name)||taskLayoutState(name).text.length>12000)return;
  const value=taskLayoutState(name).text;taskLayoutSaving=name;delete taskLayoutMessages[name];paintTaskLayoutStatus();
  try{
   await api('task-layout',{subject:name,layout:value});
   snapshot.answers.task_layouts={...(snapshot.answers.task_layouts||{})};
   if(value.trim())snapshot.answers.task_layouts[name]=value.trim();else delete snapshot.answers.task_layouts[name];
   const current=taskLayoutState(name);current.base=value.trim();if(current.text===value)current.text=value.trim();storeTaskLayoutDrafts();
   taskLayoutMessages[name]={text:value.trim()?'Gemt':'Standardopsætning'};
   await refresh();
  }catch(e){taskLayoutMessages[name]={error:true,text:'Kunne ikke gemme: '+e.message}}
  finally{taskLayoutSaving='';paintTaskLayoutStatus();paintInstructionStatus()}
 };
 renderInstructionReferences('layout',name);paintTaskLayoutStatus();
}

const instructionDrafts={};
let instructionSubject='',instructionSaving='';
const instructionMessages={};
try{Object.assign(instructionDrafts,JSON.parse(sessionStorage.getItem('lectio-instruction-drafts-v2')||'{}'))}catch{}
function storeInstructionDrafts(){try{sessionStorage.setItem('lectio-instruction-drafts-v2',JSON.stringify(instructionDrafts))}catch{}}
function instructionState(name){
 const saved=(snapshot.answers?.writing_styles||{})[name]||'';
 let d=instructionDrafts[name];
 if(!d||typeof d.text!=='string'||typeof d.base!=='string')d=instructionDrafts[name]={text:saved,base:saved};
 if(d.text===d.base&&d.base!==saved)d=instructionDrafts[name]={text:saved,base:saved};
 return d;
}
function instructionChanged(name){const d=instructionState(name);return d.text.trim()!==((snapshot.answers?.writing_styles||{})[name]||'')}
function instructionSubjects(){return snapshot.answers?.writing_subjects||[]}
function instructionSummary(){
 return instructionSubjects().filter(n=>snapshot.answers?.writing_styles?.[n]||snapshot.answers?.task_layouts?.[n]||instructionReferences(n).length||subjectExamplesFor(n).some(e=>!e.deleted&&e.enabled)).length+' tilpasset';
}
function subjectExamplesFor(name){return (snapshot.answers?.writing_examples||[]).filter(e=>e.subject===name)}
function paintInstructionStatus(){
 if(page!=='instructions'||!$('#instructionText'))return;
 const name=instructionSubject,d=instructionState(name),dirty=instructionChanged(name),saving=instructionSaving===name;
 const count=d.text.length,over=count>8000;
 $('#instructionCount').textContent=count.toLocaleString('da-DK')+' / 8.000';$('#instructionCount').classList.toggle('over-limit',over);
 $('#instructionSave').disabled=!dirty||!!instructionSaving||over;
 $('#instructionSave').textContent=saving?'Gemmer …':'Gem ændringer';
 $('#instructionUndo').disabled=!dirty||saving;
 const message=instructionMessages[name],status=$('#instructionStatus');
 status.className='instruction-save-state'+(message?.error?' is-error':dirty?' is-dirty':'');
 status.textContent=message?.error?message.text:saving?'Gemmer …':dirty?'Ikke gemt':message?.text||(snapshot.answers?.writing_styles?.[name]?'Gemt':'Standardinstruktion');
 $('#instructionSummary').textContent=instructionSummary();
 document.querySelectorAll('[data-instruction-subject]').forEach(b=>{
  const n=b.dataset.instructionSubject,changed=instructionChanged(n)||taskLayoutChanged(n);
  const active=!!(snapshot.answers?.writing_styles?.[n]||snapshot.answers?.task_layouts?.[n]||instructionReferences(n).length||subjectExamplesFor(n).some(e=>!e.deleted&&e.enabled));
  const label=changed?'Ikke gemt':active?'Tilpasset':'Standard';
  b.classList.toggle('has-draft',changed);b.classList.toggle('has-settings',active);b.title=n+' · '+label;
  const marker=b.querySelector('.instruction-subject-state');marker.setAttribute('aria-label',label);marker.title=label;
 });
 renderInstructionReferences('instruction',name);renderInstructionReferences('layout',name);
}
function instructionPage(){
 const subjects=instructionSubjects();
 if(!subjects.length){$('#content').innerHTML=empty('sliders','Henter dine instruktioner','Fagoversigten er snart klar.');return}
 if(!subjects.includes(instructionSubject))instructionSubject=subjects[0];
 const name=instructionSubject,draft=instructionState(name),codes={Afsætning:'AF',Virksomhedsøkonomi:'VØ',Dansk:'DA',Engelsk:'EN',Spansk:'SP',Matematik:'MA',Historie:'HI',Samfundsfag:'SA',Idræt:'ID',Studieområdet:'SO',Musik:'MU','International økonomi':'IØ',Innovation:'IN'};
 const shown=subjects.filter(n=>!query||n.toLocaleLowerCase('da').includes(query.toLocaleLowerCase('da')));
 $('#content').innerHTML=`<div class="instructions-layout instruction-workbench"><aside class="instruction-subjects" aria-label="Vælg fag"><header class="instruction-subjects-heading"><span>Fag <span class="instruction-subject-total">${subjects.length}</span></span><span id="instructionSummary"></span></header><div class="instruction-subject-list">${shown.map(n=>`<button class="instruction-subject ${n===name?'selected':''}" data-instruction-subject="${esc(n)}" aria-pressed="${n===name}"><span class="instruction-subject-code" aria-hidden="true">${esc(codes[n]||Object.keys(subjectLabels).find(code=>subjectLabels[code]===n)||n.slice(0,2))}</span><span class="instruction-subject-name">${esc(n)}</span><span class="instruction-subject-state" role="img"></span></button>`).join('')||'<p class="instruction-no-match">Ingen fag fundet.</p>'}</div></aside><section class="instruction-workspace" aria-labelledby="instructionHeading"><header class="instruction-editor-head"><div class="instruction-current-code" aria-hidden="true">${esc(codes[name]||name.slice(0,2))}</div><div><h2 id="instructionHeading">${esc(name)}</h2><p>Tilpas dine næste besvarelser</p></div><span class="instruction-scope">Gælder fra næste besvarelse</span></header><div class="instruction-mode-tabs" role="tablist" aria-label="Indstillinger for faget"><button id="instructionTabGeneral" role="tab" data-instruction-panel="general" aria-controls="instructionGeneral" aria-selected="true">Instruktion</button><button id="instructionTabLayout" role="tab" data-instruction-panel="layout" aria-controls="taskLayoutPanel" aria-selected="false" tabindex="-1">Opgaveopsætning</button><button id="instructionTabExamples" role="tab" data-instruction-panel="examples" aria-controls="writingExamplesPanel" aria-selected="false" tabindex="-1">Feedback</button></div><section id="instructionGeneral" role="tabpanel" aria-labelledby="instructionTabGeneral">${instructionEditorMarkup()}</section><section id="taskLayoutPanel" role="tabpanel" aria-labelledby="instructionTabLayout" hidden></section><section id="writingExamplesPanel" role="tabpanel" aria-labelledby="instructionTabExamples" hidden></section></section></div>`;
 const input=$('#instructionText');input.value=draft.text;fitWritingArea(input);
 document.querySelectorAll('[data-instruction-subject]').forEach(b=>b.onclick=()=>{instructionSubject=b.dataset.instructionSubject;instructionPage()});
 input.oninput=()=>{instructionState(name).text=input.value;delete instructionMessages[name];storeInstructionDrafts();paintInstructionStatus()};
 input.onkeydown=e=>{if((e.metaKey||e.ctrlKey)&&e.key==='Enter'){e.preventDefault();if(!$('#instructionSave').disabled)$('#instructionSave').click()}};
 $('#instructionTemplate').onclick=()=>{
  const template='Sprog og niveau\n\nFaglige krav\n\nMetoder og begrundelser\n';
  if(input.value.includes(template.trim())){input.focus();toast('Skabelonen står der allerede.');return}
  input.focus();input.setRangeText((input.value?'\n\n':'')+template,input.selectionStart,input.selectionEnd,'end');input.oninput();
 };
 $('#instructionUndo').onclick=()=>{instructionDrafts[name]={text:snapshot.answers?.writing_styles?.[name]||'',base:snapshot.answers?.writing_styles?.[name]||''};delete instructionMessages[name];storeInstructionDrafts();instructionPage()};
 $('#instructionSave').onclick=async()=>{
  if(instructionSaving||!instructionChanged(name)||instructionState(name).text.length>8000)return;
  const value=instructionState(name).text;instructionSaving=name;delete instructionMessages[name];paintInstructionStatus();
  try{
   await api('answer-style',{subject:name,instruction:value});
   snapshot.answers.writing_styles={...(snapshot.answers.writing_styles||{})};
   if(value.trim())snapshot.answers.writing_styles[name]=value.trim();else delete snapshot.answers.writing_styles[name];
   const current=instructionState(name);current.base=value.trim();if(current.text===value)current.text=value.trim();
   instructionMessages[name]={text:value.trim()?'Gemt':'Standardinstruktion'};storeInstructionDrafts();
   if(page==='instructions'&&instructionSubject===name&&$('#instructionText')?.value===value)$('#instructionText').value=current.text;
   await refresh();
  }catch(e){instructionMessages[name]={error:true,text:'Kunne ikke gemme: '+e.message};}
  finally{instructionSaving='';paintInstructionStatus()}
 };
 setupTaskLayout();setupWritingExamples();paintInstructionStatus();
}

let instructionPanel='general';
const exampleDrafts={};let exampleBusy=false;
try{Object.assign(exampleDrafts,JSON.parse(sessionStorage.getItem('lectio-example-drafts-v1')||'{}'))}catch{}
function finishExampleBusy(){exampleBusy=false;const add=$('#addWritingExample');if(add)add.disabled=subjectExamples().filter(e=>!e.deleted).length>=12}
function storeExampleDrafts(){try{sessionStorage.setItem('lectio-example-drafts-v1',JSON.stringify(exampleDrafts))}catch{}}
function subjectExamples(){return subjectExamplesFor(instructionSubject)}
function switchInstructionPanel(panel){
 instructionPanel=['general','layout','examples'].includes(panel)?panel:'general';
 $('#instructionGeneral').hidden=instructionPanel!=='general';$('#writingExamplesPanel').hidden=instructionPanel!=='examples';$('#taskLayoutPanel').hidden=instructionPanel!=='layout';
 document.querySelectorAll('[data-instruction-panel]').forEach(b=>{
  const selected=b.dataset.instructionPanel===instructionPanel;
  b.classList.toggle('selected',selected);b.setAttribute('aria-selected',String(selected));b.tabIndex=selected?0:-1;
 });
 // A field in a tab that was hidden had no height to measure; fit it now that it shows.
 document.querySelectorAll('.instruction-writing-area').forEach(fitWritingArea);
}
function setupWritingExamples(){
 const tabs=[...document.querySelectorAll('[data-instruction-panel]')];
 tabs.forEach((b,index)=>{
  b.onclick=()=>switchInstructionPanel(b.dataset.instructionPanel);
  b.onkeydown=e=>{
   if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;e.preventDefault();
   const next=e.key==='Home'?0:e.key==='End'?tabs.length-1:(index+(e.key==='ArrowRight'?1:-1)+tabs.length)%tabs.length;
   tabs[next].focus();switchInstructionPanel(tabs[next].dataset.instructionPanel);
  };
 });
 renderWritingExamples();switchInstructionPanel(instructionPanel);
}
function renderWritingExamples(){
 const root=$('#writingExamplesPanel');if(!root)return;
 const subject=instructionSubject,entries=subjectExamples(),live=entries.filter(e=>!e.deleted),trash=entries.filter(e=>e.deleted),d=exampleDrafts[subject];
 const tab=document.querySelector('[data-instruction-panel="examples"]');
 if(tab)tab.innerHTML='Feedback'+(live.length?` <span class="instruction-tab-count">${live.length}</span>`:'');
 root.innerHTML=`<header class="examples-heading"><div><h3>Tidligere opgaver</h3><p>Tilføj besvarelser og lærerens feedback.</p></div><button class="btn primary" id="addWritingExample" ${exampleBusy||live.length>=12?'disabled':''}>+ Tilføj opgave</button></header><div id="exampleEditor"></div><div class="examples-list">${live.map(e=>`<article class="writing-example ${e.enabled?'':'paused'}"><div class="example-card-top"><span class="example-paper">${ico('file')}</span><div class="example-card-description"><h4>${esc(e.title)}</h4><span class="example-card-meta">${e.feedback?'Med lærerfeedback':'Uden lærerfeedback'}${e.attachments?.length?' · '+e.attachments.length+(e.attachments.length===1?' fil':' filer'):''}</span></div><span class="example-badge ${e.enabled?'active':''}">${e.enabled?'Aktiv':'På pause'}</span></div><p class="example-feedback-preview">${esc((e.feedback||e.takeaways||e.answer||e.task).slice(0,130))}${(e.feedback||e.takeaways||e.answer||e.task).length>130?'…':''}</p><div class="example-card-actions"><button class="btn" data-example-edit="${esc(e.id)}">Rediger</button><button class="btn text" data-example-toggle="${esc(e.id)}">${e.enabled?'Sæt på pause':'Aktivér'}</button><button class="btn text example-delete" data-example-delete="${esc(e.id)}">Slet</button></div></article>`).join('')||(!d?`<div class="examples-empty"><span>${ico('file')}</span><h4>Ingen eksempler endnu</h4><p>Start med en opgave, du har fået feedback på.</p></div>`:'')}</div><div class="example-bottom-row"><span>${live.length} / 12 eksempler</span><details class="example-privacy"><summary>Om dine eksempler</summary><p>Filer gemmes på din Mac. Relevante eksempler og feedback sendes til AI, når appen laver et nyt svar.</p></details></div>${trash.length?`<details class="example-trash"><summary>Slettede · ${trash.length}</summary>${trash.map(e=>`<div><span>${esc(e.title)}</span><button class="btn text" data-example-restore="${esc(e.id)}">Gendan</button></div>`).join('')}</details>`:''}`;
 $('#addWritingExample').onclick=()=>{if(d){$('#exampleEditor').scrollIntoView({block:'nearest',behavior:'smooth'});return}exampleDrafts[subject]={title:'',task:'',answer:'',feedback:'',takeaways:'',attachments:[],enabled:true};storeExampleDrafts();renderWritingExamples()};
 root.querySelectorAll('[data-example-edit]').forEach(b=>b.onclick=()=>{
  if(exampleDrafts[subject]){toast('Gem eller luk din nuværende kladde først.');return}
  exampleDrafts[subject]=structuredClone(entries.find(e=>e.id===b.dataset.exampleEdit));storeExampleDrafts();renderWritingExamples();$('#exampleEditor').scrollIntoView({block:'nearest',behavior:'smooth'});
 });
 for(const [attr,action] of [['toggle','toggle'],['delete','delete'],['restore','restore']])root.querySelectorAll('[data-example-'+attr+']').forEach(b=>b.onclick=async()=>{
  if(exampleBusy)return;const id=b.dataset['example'+attr[0].toUpperCase()+attr.slice(1)],entry=entries.find(e=>e.id===id);exampleBusy=true;b.disabled=true;
  try{await api('writing-example-'+action,{id,subject,enabled:!entry.enabled});await refresh();exampleBusy=false;if(page==='instructions'&&instructionSubject===subject){renderWritingExamples();paintInstructionStatus()}}catch(e){toast(e.message)}finally{finishExampleBusy();b.disabled=false}
 });
 if(d)renderExampleEditor();
}

function renderExampleEditor(){
 const subject=instructionSubject,d=exampleDrafts[subject],root=$('#exampleEditor');if(!d||!root)return;
 const definitions=[['task','Opgavetekst','Hvad skulle du besvare?',20000],['answer','Din tidligere besvarelse','Indsæt det svar, du afleverede.',30000],['feedback','Lærerens feedback','Hvad roste eller rettede læreren? Indsæt gerne de præcise kommentarer.',12000],['takeaways','Husk fremover','Fx: Begrund vurderinger med konkrete tal.',4000]];
 root.innerHTML=`<form class="example-form" id="writingExampleForm"><div class="example-form-title"><h4>${d.id?'Rediger eksempel':'Nyt eksempel'}</h4><span>Kladde bevares ved fagskift</span></div><label for="exampleTitle">Opgavens titel</label><input id="exampleTitle" maxlength="160" required placeholder="Fx: Regnskabsanalyse – aflevering 3"><div class="example-fields">${definitions.map(([field,label,placeholder,max])=>`<div><div class="example-field-heading"><label for="example-${field}">${label}</label>${field!=='takeaways'?`<button type="button" class="instruction-template" data-example-import="${field}">${ico('file')} Tilføj fil</button>`:''}</div><textarea id="example-${field}" rows="${field==='task'||field==='takeaways'?3:5}" maxlength="${max}" placeholder="${placeholder}"></textarea><div class="example-attachments" data-attachments="${field}"></div></div>`).join('')}</div><p class="example-upload-help">Tilføj Word, Excel, PDF, tekst eller billede · maks. 12 MB.</p><input type="file" id="exampleFile" accept=".docx,.xlsx,.pdf,.txt,.png,.jpg,.jpeg,.webp" hidden><p class="example-form-status" id="exampleFormStatus" role="status" aria-live="polite"></p><div class="example-form-footer"><button class="btn" type="button" id="closeExampleEditor">Kassér</button><button class="btn primary" id="saveWritingExample" type="submit">${ico('check')} Gem eksempel</button></div></form>`;
 $('#exampleTitle').value=d.title;$('#exampleTitle').oninput=e=>{d.title=e.target.value;storeExampleDrafts()};
 definitions.forEach(([field])=>{const el=$('#example-'+field);el.value=d[field]||'';el.oninput=()=>{d[field]=el.value;storeExampleDrafts()}});
 function attachments(){root.querySelectorAll('[data-attachments]').forEach(el=>{el.innerHTML=(d.attachments||[]).filter(a=>a.field===el.dataset.attachments).map(a=>`<span>${fileNameIcon(a.name)}${esc(a.name)}<button type="button" data-remove-attachment="${esc(a.id)}" aria-label="Fjern vedhæftning ${esc(a.name)}">×</button></span>`).join('')});root.querySelectorAll('[data-remove-attachment]').forEach(b=>b.onclick=()=>{d.attachments=d.attachments.filter(a=>a.id!==b.dataset.removeAttachment);storeExampleDrafts();attachments()})}
 attachments();let importField='';
 root.querySelectorAll('[data-example-import]').forEach(b=>b.onclick=()=>{importField=b.dataset.exampleImport;$('#exampleFile').click()});
 $('#exampleFile').onchange=async e=>{
  const file=e.target.files[0];e.target.value='';if(!file||exampleBusy)return;
  const status=$('#exampleFormStatus'),field=importField;
  if(file.size>12*1024*1024){status.textContent='Vælg en fil på højst 12 MB.';return}
  if((d.attachments||[]).length>=6){status.textContent='Du kan tilføje højst seks filer til et eksempel.';return}
  exampleBusy=true;status.textContent='Læser '+file.name+' …';root.querySelectorAll('button,input,textarea').forEach(el=>el.disabled=true);
  try{
   const data=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=()=>reject(Error('Filen kunne ikke læses.'));reader.readAsDataURL(file)});
   const result=await api('writing-example-import',{subject,field,name:file.name,data});
   const combined=[d[field],result.text].filter(Boolean).join('\n\n'),limit={task:20000,answer:30000,feedback:12000}[field];
   if(combined.length>limit)throw Error('Teksten bliver for lang. Indsæt et kortere uddrag i feltet.');
   const feedbackCombined=[d.feedback,result.feedback_text].filter(Boolean).join('\n\n');
   if(feedbackCombined.length>12000)throw Error('Kommentarerne bliver for lange. Tilføj de vigtigste kommentarer som et uddrag.');
   if(result.feedback_text)d.feedback=feedbackCombined;
   d[field]=combined;d.attachments=d.attachments||[];d.attachments.push(result.attachment);storeExampleDrafts();
   if(page==='instructions'&&instructionSubject===subject&&$('#example-'+field)){$('#example-'+field).value=combined;if(result.feedback_text)$('#example-feedback').value=d.feedback;attachments();status.textContent=file.name+' er indlæst. '+(result.feedback_text?'Kommentarer fra filen er tilføjet under lærerens feedback. ':'')+result.notice}
  }catch(err){status.textContent=err.message}
  finally{finishExampleBusy();root.querySelectorAll('button,input,textarea').forEach(el=>el.disabled=false)}
 };
 $('#closeExampleEditor').onclick=()=>{delete exampleDrafts[subject];storeExampleDrafts();renderWritingExamples()};
 const form=$('#writingExampleForm');
 const saveExample=async e=>{
  e.preventDefault();if(exampleBusy||!form.reportValidity())return;exampleBusy=true;const button=$('#saveWritingExample'),status=$('#exampleFormStatus');button.disabled=true;status.textContent='Gemmer …';
  try{await api('writing-example-save',{...d,subject});delete exampleDrafts[subject];storeExampleDrafts();await refresh();exampleBusy=false;if(page==='instructions'&&instructionSubject===subject){renderWritingExamples();toast('Opgave og feedback er gemt til '+subject)}}catch(err){status.textContent=err.message}finally{finishExampleBusy();button.disabled=false}
 };
 form.onsubmit=saveExample;$('#saveWritingExample').onclick=saveExample;
}


function subjectArtwork(name){
 const art={
 'Afsætning':['#faf0df','#ac7735','<circle cx="29" cy="34" r="19" fill="currentColor" opacity=".13"/><circle cx="29" cy="34" r="13"/><circle cx="29" cy="34" r="5" fill="currentColor" stroke="none"/><path d="m29 34 22-22M43 12h8v8"/><path d="M12 53h33" opacity=".4"/>'],
 'Virksomhedsøkonomi':['#e5f2ec','#39816b','<rect x="10" y="14" width="43" height="39" rx="9" fill="currentColor" opacity=".12" stroke="none"/><path d="M17 44V34h7v10M29 44V27h7v17M41 44V20h7v24" fill="currentColor" stroke="none"/><path d="M17 22 29 17l10 2 12-9"/><circle cx="51" cy="10" r="2" fill="currentColor" stroke="none"/>'],
 'Dansk':['#eee8f7','#8766a4','<path d="M9 20q11-5 23 2 12-7 23-2v29q-12-4-23 2-11-6-23-2z" fill="currentColor" opacity=".12" stroke="none"/><path d="M9 20q11-5 23 2 12-7 23-2v29q-12-4-23 2-11-6-23-2zM32 22v29M16 29l9 2M16 36l9 2"/><path d="m38 34 11-19 5 3-11 19-6 4z" fill="#fff"/><path d="m49 15 5 3"/>'],
 'Engelsk':['#e5f0fa','#487ba4','<path d="M8 13h37v27H25l-11 9v-9H8z" fill="currentColor" opacity=".13" stroke="none"/><path d="M8 13h37v27H25l-11 9v-9H8zM16 22h20M16 29h13"/><path d="M37 34h18v18h-6l-7 5v-5h-5z" fill="#fff"/><path d="M43 41h6M43 46h4"/>'],
 'Historie':['#f4eadd','#a17a4e','<path d="m10 25 22-15 22 15z" fill="currentColor" opacity=".2" stroke="none"/><path d="m10 25 22-15 22 15zM12 52h40M8 56h48M16 31v15M26 31v15M38 31v15M48 31v15"/><path d="M22 28h20v20H22z" fill="currentColor" opacity=".08" stroke="none"/>'],
 'Matematik':['#e8edfb','#607fc1','<path d="M11 50h43M16 54V10" opacity=".5"/><path d="M20 43q10 0 14-13t16-15" stroke-width="3"/><path d="M20 43q10 0 14-13t16-15v35H20z" fill="currentColor" opacity=".12" stroke="none"/><circle cx="34" cy="30" r="4" fill="currentColor" stroke="#e8edfb" stroke-width="2"/><path d="M40 10h10v10"/>'],
 'Musik':['#f7e7ef','#aa6d91','<circle cx="31" cy="33" r="23" fill="currentColor" opacity=".1" stroke="none"/><path d="M25 43V17l25-5v26M25 25l25-5" stroke-width="2.5"/><ellipse cx="19" cy="46" rx="7" ry="5" fill="currentColor" stroke="none"/><ellipse cx="44" cy="41" rx="7" ry="5" fill="currentColor" stroke="none"/><path d="M8 23v7M5 27h6" opacity=".6"/>'],
 'Spansk':['#fcf0df','#c18843','<circle cx="39" cy="23" r="12" fill="currentColor" opacity=".28" stroke="none"/><path d="M40 5v4M54 10l-3 3M58 24h-4"/><path d="M9 25h28v20H23l-9 8v-8H9z" fill="#fff"/><path d="M17 32h12M17 38h8"/><path d="M40 40q7 1 12-4" opacity=".5"/>'],
 'Diverse':['#eaf0f4','#668195','<path d="M9 21h18l6 6h22v23H9z" fill="currentColor" opacity=".16" stroke="none"/><path d="M9 21v-7h18l6 7h18v6M9 21h18l6 6h22v23H9z"/><path d="M19 32h23M19 38h16" opacity=".5"/><path d="M47 9v7M44 12h6"/>']
 };
 const [bg,ink,path]=art[name]||art.Diverse;
 return `<span class="subject-artwork" style="background:${bg};color:${ink}" aria-hidden="true"><svg viewBox="0 0 64 64">${path}</svg></span>`;
}
// The materials page (Eget materiale, Dokumenter, Bogudlån) is drawn by lectio-features.js.
function favoriteBooks(){}
// Eget materiale: the student's own files and links, shelved by subject like the books.
let ownSubject=null,ownData=null,ownBusy=false,ownTimer=0;
// A file goes as it is, not inside a JSON request: a film or a whole book would not fit.
async function uploadOwnMaterial(file,subject,title,module){
 const query=new URLSearchParams({subject,title,name:file.name});if(module)query.append('module',module);
 const response=await fetch('/api/own-material-file?'+query,{method:'POST',headers:{'X-Lectio-Token':token,'Content-Type':'application/octet-stream'},body:file}).catch(()=>{throw Error('Filen kunne ikke sendes. Prøv igen.')});
 const result=await response.json().catch(()=>null);if(!response.ok||!result)throw Error(result?.error||'Filen kunne ikke gemmes.');return result;
}
function ownMaterialState(i){
 if(i.status==='reading')return '<p class="own-material-state" role="status">Læser filen. En hel film kan tage en halv time. Du kan bruge appen imens.</p>';
 if(i.status==='error')return `<p class="own-material-state notice">${esc(i.error||'Filen kunne ikke læses.')}</p>`;
 if(!i.waiting?.length)return '';
 const names=i.waiting.map(m=>m.title).join('\n');
 return `<div class="own-material-waiting" title="${esc(names)}"><span>${i.waiting.length===1?'Ét modul mangler':i.waiting.length+' moduler mangler'} dette materiale</span><button type="button" class="btn primary" data-own-redo="${esc(i.id)}">Lav ${i.waiting.length===1?'det':'dem'} igen</button></div>`;
}
async function ownMaterials(tabs,operation=null){
 const content=$('#content'),shown=()=>page==='favorites'&&materialWorkspace==='own';
 try{if(operation||!ownData)ownData=await api('own-materials',operation||{action:'list'},120000)}
 catch(e){toast(e.message);if(!ownData){if(shown())content.innerHTML=tabs+empty('book','Eget materiale kunne ikke hentes',e.message);return}}
 // The answer can arrive after the student has gone to another page, or to Bogudlån: that page keeps its own content.
 if(!shown())return;
 const items=ownData.items||[],subjects=ownData.subjects||[];
 const form=`<section class="book-source-choice own-material-add"><div><h2>${ownForModule?'Læg materiale ind til modulet':'Tilføj eget materiale'}</h2><p>${ownForModule?esc(ownForModule.title)+'. Læg det, der mangler, ind her: en PDF, billeder af siderne, en film eller en tekst. ':'Noter, trykte bøger, film eller links. '}Skriv bogens eller filmens titel, så finder appen selv de andre moduler, der bruger den.</p>
  <form class="own-material-form" id="ownMaterialForm"><label>Fag<select name="subject" required>${subjects.map(n=>`<option ${n===(ownForModule?.subject||ownSubject||'')?'selected':''}>${esc(n)}</option>`).join('')}</select></label>
  <label>Titel<input name="title" maxlength="160" placeholder="Fx España en la calle"></label>
  <label>Fil<input name="file" type="file" multiple accept=".docx,.pdf,.pptx,.xlsx,.txt,.png,.jpg,.jpeg,.mp4,.mov,.m4v,.mp3,.m4a,.wav"></label>
  <label>eller link<input name="url" type="url" placeholder="https://"></label>
  <button class="btn primary" type="submit" ${ownBusy?'disabled':''}>${ownBusy?'Gemmer …':'Tilføj'}</button></form></div></section>`;
 let body;
 if(!ownSubject){
  const groups=[...new Set(items.map(i=>i.subject))].sort((a,b)=>a.localeCompare(b,'da')).map(name=>({name,count:items.filter(i=>i.subject===name).length}));
  body=`<section class="library-subject-toolbar"><h2>Fag</h2><span class="library-summary">${groups.length} fag <span aria-hidden="true">·</span> ${items.length} ${items.length===1?'materiale':'materialer'}</span></section>${groups.length?`<div class="subject-library-grid">${groups.map(g=>`<button class="subject-library-card" data-own-subject="${esc(g.name)}">${subjectArtwork(g.name)}<span class="subject-library-info"><strong>${esc(g.name)}</strong><span class="subject-library-count">${g.count} ${g.count===1?'materiale':'materialer'}</span></span><span class="subject-library-arrow" aria-hidden="true">${ico('arrow')}</span></button>`).join('')}</div>`:empty('book','Intet eget materiale endnu','Tilføj en fil eller et link ovenfor. Det vises her under sit fag.')}`;
 }else{
  const visible=items.filter(i=>i.subject===ownSubject).sort((a,b)=>a.title.localeCompare(b.title,'da'));
  body=`<section class="library-intro"><div><div class="eyebrow">EGET MATERIALE</div><button class="btn library-back" id="ownSubjects">← Alle fag</button><div class="subject-library-heading">${subjectArtwork(ownSubject)}<h2>${esc(ownSubject)}</h2></div></div><span class="library-total"><strong>${visible.length}</strong> ${visible.length===1?'materiale':'materialer'}</span></section>${visible.length?`<div class="favorite-grid ${visible.length>=3?'many-books':''}">${visible.map(i=>`<div class="own-material-card"><button type="button" class="favorite-book" data-own-open="${esc(i.id)}" aria-label="Åbn ${esc(i.title)}"><div class="book-cover" aria-hidden="true"><span>${bookFormatIcon(i.format)}</span><strong>${esc(i.title)}</strong><small>${esc(i.subject)}</small></div><div class="favorite-meta"><p class="favorite-subject">${esc(i.subject)}</p><h3>${esc(i.title)}</h3><span class="favorite-open">Åbn · ${esc(i.format)} <span class="favorite-arrow">${ico('arrow')}</span></span></div></button><button type="button" class="btn own-material-delete" data-own-delete="${esc(i.id)}" aria-label="Slet ${esc(i.title)}">Slet</button>${ownMaterialState(i)}</div>`).join('')}</div>`:empty('book','Intet materiale i faget','Tilføj en fil eller et link ovenfor.')}`;
 }
 // Drawn anew (a subject opened, something deleted, a file added), the form keeps what is written and chosen in it: it moves over.
 const kept=content.querySelector('#ownMaterialForm'),field=kept?.contains(document.activeElement)?document.activeElement:null;
 content.innerHTML=tabs+form+body;
 const drawn=$('#ownMaterialForm'),shelf=drawn.subject.value,current=kept||drawn,send=current.querySelector('button[type=submit]');
 if(kept){
  const chosen=kept.dataset.shelf===shelf?kept.subject.value:shelf;
  kept.subject.innerHTML=drawn.subject.innerHTML;kept.subject.value=chosen;drawn.replaceWith(kept);field?.focus({preventScroll:true});
 }
 current.dataset.shelf=shelf;send.disabled=ownBusy;send.textContent=ownBusy?'Gemmer …':'Tilføj';
 content.querySelectorAll('[data-material-workspace]').forEach(button=>button.onclick=()=>{materialWorkspace=button.dataset.materialWorkspace;favoriteBooks()});
 content.querySelectorAll('[data-own-subject]').forEach(b=>b.onclick=()=>{ownSubject=b.dataset.ownSubject;ownMaterials(tabs)});
 const back=$('#ownSubjects');if(back)back.onclick=()=>{ownSubject=null;ownMaterials(tabs)};
 content.querySelectorAll('[data-own-open]').forEach(b=>b.onclick=()=>api('own-materials',{action:'open',id:b.dataset.ownOpen},30000).catch(e=>toast(e.message)));
 content.querySelectorAll('[data-own-delete]').forEach(b=>b.onclick=async()=>{if(!await confirmDelete('Slet materialet?','Materialet fjernes fra appen.','Slet materialet'))return;await ownMaterials(tabs,{action:'delete',id:b.dataset.ownDelete})});
 $('#ownMaterialForm').onsubmit=async e=>{
  e.preventDefault();if(ownBusy)return;const f=e.target,url=f.url.value.trim(),subject=f.subject.value,title=f.title.value,target=ownForModule;
  // A file that is added is not sent again when the student tries once more after another one failed.
  const added=f.added||(f.added=new Set()),files=[...f.file.files].filter(file=>!added.has(file));
  if(!files.length&&!url)return toast('Vælg en fil eller skriv et link');
  ownBusy=true;send.disabled=true;send.textContent='Gemmer …';
  try{
   let failed=null;
   for(const file of files)try{ownData=await uploadOwnMaterial(file,subject,title,target?.url||'');added.add(file)}catch(err){failed??=Error((files.length>1?file.name+': ':'')+err.message)}
   if(!files.length)ownData=await api('own-materials',{action:'add',subject,title,url,modules:target?[target.url]:[]},120000);
   if(failed)throw failed;
   ownSubject=subject;if(ownForModule===target)ownForModule=null;toast(files.length>1?files.length+' filer er tilføjet':'Materialet er tilføjet');added.clear();f.reset();
  }catch(err){toast(err.message)}finally{ownBusy=false}
  ownMaterials(tabs);
 };
 content.querySelectorAll('[data-own-redo]').forEach(b=>b.onclick=async()=>{
  const item=(ownData?.items||[]).find(i=>i.id===b.dataset.ownRedo);if(!item)return;b.disabled=true;
  let started=0;for(const module of item.waiting||[]){try{await api('lectio-module-work-start',{url:module.url,mode:'update',redo:true},15000);started++}catch(err){toast(err.message)}}
  if(started){b.textContent='Sat i gang';toast(started===1?'Modulet bliver lavet igen':started+' moduler bliver lavet igen')}else b.disabled=false;
 });
 clearTimeout(ownTimer);
 if(items.some(i=>i.status==='reading'))ownTimer=setTimeout(()=>{const f=$('#ownMaterialForm');if(page==='favorites'&&materialWorkspace==='own'&&f&&!f.title.value&&!f.file.files.length&&!f.url.value){ownData=null;ownMaterials(tabs)}},20000);
}
function bookFormatIcon(format){
 if(format==='Word')return wordIcon();
 const images={"Excel": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAABGdBTUEAALGPC/xhBQAAACBjSFJNAAB6JgAAgIQAAPoAAACA6AAAdTAAAOpgAAA6mAAAF3CculE8AAAAeGVYSWZNTQAqAAAACAAEARoABQAAAAEAAAA+ARsABQAAAAEAAABGASgAAwAAAAEAAgAAh2kABAAAAAEAAABOAAAAAAAAAJAAAAABAAAAkAAAAAEAA6ABAAMAAAABAAEAAKACAAQAAAABAAAAQKADAAQAAAABAAAAQAAAAACU3PoRAAAACXBIWXMAABYlAAAWJQFJUiTwAAACnGlUWHRYTUw6Y29tLmFkb2JlLnhtcAAAAAAAPHg6eG1wbWV0YSB4bWxuczp4PSJhZG9iZTpuczptZXRhLyIgeDp4bXB0az0iWE1QIENvcmUgNi4wLjAiPgogICA8cmRmOlJERiB4bWxuczpyZGY9Imh0dHA6Ly93d3cudzMub3JnLzE5OTkvMDIvMjItcmRmLXN5bnRheC1ucyMiPgogICAgICA8cmRmOkRlc2NyaXB0aW9uIHJkZjphYm91dD0iIgogICAgICAgICAgICB4bWxuczp0aWZmPSJodHRwOi8vbnMuYWRvYmUuY29tL3RpZmYvMS4wLyIKICAgICAgICAgICAgeG1sbnM6ZXhpZj0iaHR0cDovL25zLmFkb2JlLmNvbS9leGlmLzEuMC8iPgogICAgICAgICA8dGlmZjpYUmVzb2x1dGlvbj4xNDQ8L3RpZmY6WFJlc29sdXRpb24+CiAgICAgICAgIDx0aWZmOllSZXNvbHV0aW9uPjE0NDwvdGlmZjpZUmVzb2x1dGlvbj4KICAgICAgICAgPHRpZmY6UmVzb2x1dGlvblVuaXQ+MjwvdGlmZjpSZXNvbHV0aW9uVW5pdD4KICAgICAgICAgPGV4aWY6UGl4ZWxZRGltZW5zaW9uPjEwNDwvZXhpZjpQaXhlbFlEaW1lbnNpb24+CiAgICAgICAgIDxleGlmOlBpeGVsWERpbWVuc2lvbj4xMDQ8L2V4aWY6UGl4ZWxYRGltZW5zaW9uPgogICAgICAgICA8ZXhpZjpDb2xvclNwYWNlPjE8L2V4aWY6Q29sb3JTcGFjZT4KICAgICAgPC9yZGY6RGVzY3JpcHRpb24+CiAgIDwvcmRmOlJERj4KPC94OnhtcG1ldGE+CtiBoZMAABgESURBVHgBzVtrjF3VdV7n3nMf856xPQZswBhbODxiwBSauIU6FIekdRtaiZCoKlVb1RJ/iBrRP4j+QKKRWqmRwh8kVCWCFlVQRQrEqOWVMRhDwsP4EWcKxsTjsT2esed5349zb79vrb3PvXNnbAxBDXtmn/3ee33fWvtxHjeQT+AeffTRzD333DM4OTk5FIbh4MDAQF8ymexOp9M9jUYj/Qm6+o2rJhKJKlwhiqLi/Px8rl6vz1100UWzTz/99Nz9999f+Y0HQAcBO3nggQd6zp49e0exWPxnDPgyBhwF2En4PHyl2WzW4H9brkYZnCyTlI0yUlbKTNkdEYrFxT820Mrbtm0Lz5w58yfo8CUMUP5tIfy041Jmyk4MxHKhRCj4vXv3ri6Xy4+hk9KnFeDz0o4YiIWYPo4EBX/kyJENYO5nnxcAn5UcxHTo0KEN5yKB4IOXX375IlQc+awG/bz1A0sYef755y8mVucdHyKJK664IlsoFB7/vAn9WctDjMQK5AmPXk3/+PHjd30e5nwDiL3/pOAb2vL8rYiRWB34gKtjYufOnb2rV6/+ThAEWTTXMrKyOBZIECCnqXyhrAk7CpBkHm0qkGqzIrnGtCw0Z6QgRak3634cNbpGoykQUprNSKJGA3GkGxF8Q2oIk1Ekl3cPyGCmWxratyDkSAxNHh8yj57XVLNXhhKXSjboQYotoVwTE8VxBHWJIcgSKzCPPP7443mWBh9++OGdV1555bMoTHsC2PWFOHZAIWfqx2WiOSqTzVNyNpqVhUZJKlJDCanhwCL1qC61OnxUc/Ga1Go1qdSqckm2V+5ccZX0ZRJSBpFVtCR9EXwdcR+SAMbpOa4SkkhIX/MiuVb+QFYm12KshB8VtRY7YIQCmtWPPvroGxs3bnyBFhAMDw9vV/Do8JO6CNqcqh+WqWBUxiunZKoyK/l6WQqNqlRQRguhQBhVcFpTwCShXiUZNamCgCSG/eoXtshQNiljpQmpwiIUMPIJ3ojwIcEbcE9GMxHIdHpeyolItjb+VLoTvZKUFLW9BA4VTKzEjMIXw7vvvrsPR9kbWRNTaEmDj8uYjd6XheB9OVUYl9nygpq9mjnNnTpCl0EAUfkfIY/5Ec0fHkBJwDUDF8twb7ccKx6DdQA8GtUwcAv84jgJUCtA35SYU6larsvJzHGZlHFZF1wFCzArWE5+EkPMxB7ee++9AzjPr12u4vnyOEChMSGVYEwmi6elVC1jUAijc9vAKRHI5BQg8xHmOY6r8ACpYYSpEElfOgtrgdmDHAVPAuBJgCdCLQL9++mgBDhLEFqYMSwLiXkoIQLpSUhoE3A5HMRM7CHMcgUSQ1qJdHZazXJ5qBZhgas1JyQXzQB8yZpTIxCcXhc4aFlVBMZV+9Q8CeLCx7imEVewNq9p7uYJHiSgT28JPt/A21Rock7r6Hapoy9OyyStD38kXx2DNizETOzhIByK9KZB19v23qypNfRxDQNosyyNYF7y1byWc/o0AQ6bGAD6OEJaAPpUk3dmz7o+HZOFen5Ro4kTCL23AFsHREmJCUAbiss+oHKFCjrtD3lcf/inzgVMan1gJvawv7+/D3MipGYu1HG8SMrQTEnqDeoHDhdqkmW8cBD1rlPTPAky8EqYqwM+oDVvAZzf9JZuxZeSAUPX/giek8ANrXIo68yg5jscZSBmYg+z2WwXypOsw4ILczBpwG9gGijDaNYaS3Na3bQKLM+NoSPxohGQx2mCpHnGQZRLkwxvAUoUQDHtVUbwdO1YvRTnwgQCksSeSKVSPUycq6J13XmF1AqkfUjDYvhs+PjKzDawBtohR0AgXPxoCRpn2vkYONKMq0c9li917AOjuvE8CUvrccYESWLHg5XEp3yS4wDEvVtaKfFFPozrLB9htXbgOiWQR5A+n6HGMQBD79pVwHxOSU43gicP53PE7h8UKGufzApc1/6oGQ/GUx880gyZjcDsU6V15d5gCQgCQ2z8mRV44A2WoR616i3Cjsjaa2yE2i2yuKvUGzhlsjeePRLsUUvPyUNMwDlrnKNA2VVkvgIHaoFTEtzgjCfASAL7NVhXYhiqR14NQtewnuj8Rsft859ajYlAnJrFKDYoeYCn4kzjTalU0Rf+IpwKVTfnxy8xAdqJorK+z3llh17rcSUbRUEjSgEZZz0GliZw6A8ZelZ3YZhIylQB22kdzzFBiu4WHEI9Lcggm1FzQI7FUnbM0FyA43C1UpPpyVmJ1vIGC+1wxtbWJMlX7Aj9AtqRfZ6k9sRuF7sEBEgAFLXMU1gSwJLJBEJ4hkmkwxBhKCHjCFmGp8typpiTwyeOA1II7TvwkEw1j369BXBMwldCXcgUx0wl0zK676icGjuNDlCLHdGhUaesVmDXRRaglTlCmyPJ7M90wULXo82BuCbNOZPkc4a0BFiIAtzxJZo8y5nAzQTmcYCjL0+Q+OPRF5Lr6t/EFPjF0Q/lTG5BLlk5BM0lUQOHHoxRx5AMmfaYEG05kF4tVeXw2+/K268eki07voQ9PakkLYfHCRS3jwlgjuq1gy5NOszn4jITZqD1rOSLZTlbKEquhLs83PpiTdJefbtmkyYeIh9CAxnugtVH1UBy+Zzseuc9KUzOgxSYMG0TBAGJWoAXy4fsmY4qKeTLkp8rymDPIO4EuwAfd4JagsLlpnVbJ4sIYIcX4nx7hpkwK0Xc2h6dK8ipfEmmZ89KEWB477+8A80Qig9E9OaIYMHUsf3jcuSdIwAO1jJJTI2UJDB1OLehZFihkeHH9n0TaJgIZSAzJD2pXkknsphIzAWDrEyGzuNiAi54EXSdsT77LkVJOQDg4zDfiVNjUs4vAFBNRdCqKnFLbIvZgYU3RVwQ56dz8iHmbwPTJOzukkwqK2nMaRLAQYwEI6AdkGk50LWEU7Ar7JIQD7kUvKKnAbTGXo6HmIDlCj8ur1Ary+FSJCewiJ08fUKiagVWqxK3TI8stUvNpCOFQnMxXDizIBEekiR6MpINu2EAGeTbNklFthOgu0vcI63DPPsK0RcXRO90B+gc2xe6cBEBlEvl7ai0OOlq4c7ug2JJTkLbU2cntUqAld/3oRgXN7SUK6CgFJCCR3goAtVJKpWRdJiWFMxfgSUJzhGgU4EJ/i8O2Rd9GGLx47pBx3G8MJrRurRbRUyAZsJclgrODu0Qw0cMTFGAMqbqaQg/nZvT+c5tUFvT5LAH6wPU1pjaSuVR+RSCHni0ClGiPecyt0+vcSXBW4AjwBSsnTjtQx5nBYGbMsTicbSD9eKwvncxAT5jaYh5iX19tpKTg7kxmSjP4WlOTXL1nPxv/bRMzeekVMH+XcWTnmoWqzw0i6c8XH2NVAiIbTGVqEo2A7EMgQ5DOjllNAsAaQ2c9wwpoxJB4PRt1oAS/OGqlawPtuG0YZ6BJwltp8alwDQnJkBZo/Y6HE9qR3In5YnTr8l7M0dlIZeTRt1OWkEdZsB/LGZNPLppEjzfkiO/iZW9ibOtPmfEQpkK0tKXLcjQAM2e6AgBAmscSQJX8ATEfOY58J4Ebw2Er//Wjx7AlDxajwcALPq/FJOvwTAmoD3Tx9nxfKUg/zG5V/acOiRnJqewWEG7AG0AiR4gHVge5vWpkB7qHQGMo04IAYuZlCSDmgwOxlLaUMaFai+g9hU46EGci2BiCRFsQA5BkPMkLZlCW7UNyIHTG64ubcMsd40J8PMmoBVo/9AEDi4f5E/JL+fG5OzUWWxvKHOAmqplaJ4Eu3yavmpdCQEBXAtQxrwa9vtiLZK5dEJ6e6MYnFoNFQktxxZAEgicBOBRDS2GFqJW4ayBYNrB60KoddAZZTL1OyxMWzahta8LMQFWg5y5mozhHDxdy0m+gOd+AJwAkAg+ALAM1oUI7Nf12T62MFoFDze1uqR1L+ZDJtydRTjukQh0hwA3LDgBwop0xaZ+eMsKFql5AjbPfBICcV1oluGIQh6RYXgENmVorVwDmCYG87QExlqOKRLn3WICfG5bSC0SHG+v9TAO7eJ2Rr53+065ZvgKOZOfle/u+oEcnzmtLz2+cc2t8ve3fRs3J6H8ywtPyE/e2y3ZZMokUhbskbgubAQB0siOAoZcHriWO63TMlTbMRkGQPOURBAH87B6XvjFwH1uZwjKzNkUMMZoB5qmZtBPAmd377FRSb5clD3H9svVq9bJbVfcIH95w9ekXCnLikyvfOe2b8n1a6/S5/17PtiHHQTCEqR6nABhQTwmx09uMAYtQi0A+7gegHAzRDAWN2DJEOEijzouzTLzWARpAdQ68TNAvB2Px6V1UEUJ8AltRD7YuM3hhIr1QBWlhGRg4j89vEf2jh3UWt+8/g9lw4q1suOa35fr12yUCu7t//XFJ2RqYVrvy3ShVAsisXjyQ6E4H+D4mmxmeg6HICyQAB4QPDRtc96tC1wElRCk/TRBnq4ZJEHLWQe+Zd0KXAfpwKN57hJPgZiEtlLN4xTAipqED+B5awZR8T6gKD94/Wn54sXrZRh3Yf+4/W9k4yq+mAxk18HXZNeB17BOhLpDkFC2pSYaEYV08xXm+9H7v5aF2bwMdA/qUZYkqCkrCQaKAAlcASrItimAvpQU7gIgyRjgSOdxtBDnlAAP3oe+EPLBGiAsp4AngCSgfRduVl4/ul/+a/8r8hc3f13u2HSzVj82fUK+/+K/4za3Jhmc7Lgwsg+OSUHrOELOncFZAvlTU9N4gjMnPZg6XekuScMKuDiaBVDDIMBZg+YxTu/UzIWPgGOr4CnSxMOYtDaK2gLbwkVg5mIL8BmdIbdFgg/hGwreQr7R5W7wn+++KH98zVbcvYU47YUy8qt35L1fj0o3nhE0eWbg+Kzr2pZyJTl2dFQCmC7P/P1d/dKN7wF4B8g0tWigHQFAxDQJ0B0BJNIZdgIxQkiKEqKl/sLBW2B9LkOv7JgAZtD76iY3rvi3KQDBmMQc5npAMjiPb9+4RVd8zuUqngDddPkmuXr1Ovng1BhOf7g1NTWoIIySiL6uQbydTUkmnYbW7eaHj8Za5o96XvsOfOscsJgABc7pgSnAhdRMwLAYYGcDGJf3J5Sh3Wlvng0WsLyjDuY/5hfWS/WM48hbq1bldy7dJN++6U7d/n78zstyYvq0XNK/Sv7utj93ByAejHgg4qnQPNeSPph8Hz6I6Mn2SFcGpg8ilACaPywgoQsh53RbelE+6gCs9wRuzx7dLuAQmlI9oKXgWc3odA06A+UOlKFb7Py43VQPUwND3Nt3fvkuGerqldFTR+Wfnv03+e8De/Rrj69cfbNs3bhZqng+wGnCXUCp506Avgg4ncatr2ofpwpoP0wBrNvOOPd12wNovxVq6OY/ta7epWn6Ok0QxibcCeYc6ZgAPwUWh+gPslNrXPlDaJ8k8LT3R1f/nvzuuuskXyrKj159VqbnZ+SZN1+QcVhBFnP5b7/yZ9Kb6sKqjz0ewEkEPQxVNauAuIW1ab0FFmRgQVNrQGjgncZBjmqeFkEr8KFaBIggUCjNlMcoNb/Uez6WTAFfYCE1x+M4FiwSgOMvT4OX9g/Lt266Q7X92vvvyiuHfw6wWTmGp0I//sULMldckKsuWSdfvf7L+lkMT3tcC7gRckCadsvbgwwDb/kExbTV6QDJE1+b+XeSQAowlMqtJCwGFMPy2SHY4RNnkuTXP1fWaq5TgIsM0DegEZ7/v/fTH0qhXJCJ2Slp4CYnZDk0//Te/5HdB9/Szoo4HWawO6ijUDoFMO+otdijd9UqzRiWAnBqyTRvxskY4+yEFu7MnOl4KiDPb5NWkfg5YMsx5QHCoOmAuVkL8fVkARG+nU7ybcoih4pdeHeK57PY4nClMJgT5VpFjucmpFAs4AhcQhlujGjikBZfmsqxqZPs3qYPETh2gQNYsKboXIe246MvgQIkyhky4s8AKo9m8aJFFMKBZ9pNCSWLArbAU6vtRHh0XDOImdhJQAn98d2jfiOgPbgLv+K4vG9YBtO9UkgV9BsezgIJsaJzn0/h+wBsfzjcIxPSUTAA4JNZLnx6O6wiUIPIh+mn0nVd8Aw8SWCbTgIMGNvov3bt40y4cgDBPzytBlZlCZQCqkertZdeQFxE7OHMzEwed1KcBku+EeQ7+9U9Q7J93U3ybP41fAuIBY32A3BRiJMedoIIDzJ5o8PFEmLg0MdtDwnKyUwnDO/W0pmGZHvwcMSd+EhIy/wViQIy0ATHPAKk9xHNsnwSh7/2dQC1qF2lHVGNM2x32hduQ4g9xA8L5tGghE56+OVWp4tgBTdferXe6b09Piqn56fxBrYiFczvk9MTWAMmcJNf1jlYx1zm62td6dTsuexBQGQlwwjgYTzYAlPc9uD9OkCBOFOItAUWSTbUbFdOuMzSCwOmOV1aCyNytY3yThlcXcu0KwnDUbxE7GGlUplFYhYr7ip+tbmc41TYOHyZrF+xBq+08OoZGucAh8Z+KT989QkZm89jayzrB486PsC0a9b2d25rNHmC5yLIFZ+mS3AGhG1tDWiB83mGg3UhIdtQUIeVpq9e+1kOQSsPnOjYxEzsiaeeemoewE9SI2o6NJ82r+NgAFoCrZ/1MjRhHFw2r/+ibN98uwyvHJbe7l7JZPBiQ30WIXzWhYhn8C1gms/91fzRni8xlAQS0ea57+vebwRpGTTmt0Qti8utHTXK/BTWpV68HjNn7LRj0Tg0Rxlg7SeJPXzllVcKWAwOdHV1bXMtlw28KflQcChKYL7fecN2PNyI5KWDIzKXm9G4fh4Lbfi7OrMGaJvbHXyc9nUQcp5Qy9q/C1XbULNZCMSi5okrDmkENg7Xlcv61srFvfw5gOuHSxDrtzsol2SWSqUDxM5Nujk+Pj7S19d7HxaqNF9Y0rFj20LYA3tqz6O8KAfzWWh2x01flzVDa2T3r17FSfCElGolWAvmH0G56eBXer+9cd5yR4mnAEngPxHyXwlp5WmaMvh6KpARQqtc07NWbltzK16Q9tiiyE7gaPLmLELwsHh+LD3CYtbKbtu2bXDXrl3P4KnMrQsLCyaEa/ZxAdcH/ewV68J8cV7Gz47L6YVJKVSKWBC5CBEUesFFydCEA6ggrYzjWD3GGPcNmbC0a2ppq6T1+tP9clnvZXhD3I+plcJRPKNvmbjzdLqB/gEu4nt27Njxzd27d89RNFpBuG/fvrs2b978o1wul9Vn/yyJ2XPdLJPnNxx91e2+0PLfBPPR1+JOiMT1hUCjbelFJXE+9xHrxYftfbAXbob850ucEAc2XV+4FTEbOjYY+F0Bbr5g6eUDBw789ZYtW36Cbvn9hW5aaXw12Q2z+P7Q0NBfzc7O6kLIQjb2IaLqlpseLNDPX2EJGupC6s6+1myZK02YFHIEc34szWlPeGW0qvomaM1+QAQ07r0WanvrhOUrV64U7P1PrF+//ruw9CLqVHmu066xJRD0/q1bt94IMi7HIhEPYJFlRtaCVr4KgXWBqzK1Yd8DYdvDvKNWzJuG9FTIPNbDkyQ+TWLYqscyK9cQdbU/X8+F2kY1j20Wi4pOnVhyA09SCB4/qHz9kUceeWBkZGQOVbjn46WdOSXhjTfeKG7YsOGtTZs2XUsSeC7gp+0298gzHa8etA2g2W15zOUiaVqhZszbkdXKKJT268qYYB674Uhq1gxdHmhVU6XBsn/t28ddicnhryYbnzbDqrnqv/7kk0/e/+CDDx5DDYLXT1g8AWxFew2ee+65OfzWZeTGm2/sx2+Dv4AO+Em9TglW8o7dd7pWnsU8Zd56DZqfk642Ao21Lprhk74PHxprNnKcZz1YJtcdkMnVvr+vXzLZTBlT+qmHH374Hx566KExVCJwEqBi6TjWUq9M89NZvMqR7jfffHP7ddddtxMkfAkdprna12EV/JEDn+raIYPtWhDjqOuZJZ2DsMVn4WgF+ofdRA9DAO0fr0FpVUzrn4+Ojj5+yy23vITxOOcJHO/qYimXlY3ykgD6xLXXXjv02GOP3bJ+/fptmBabMcAlGJi/MegGAXyeQCtK6v7cxgN7bmkINc7nFMh5KizTF8nH1OJHRnhFGeCnBc0iQM9h2k5gJzt49OjR3ffdd99bhw8fnkXPtG6CjzXvRzufcnR7REUSwXoJbJO92D8HV6xYMbhq1aoB/PysFyfIrr6+vi4IgNvC/z8Hi6zk5/Ml/k1NTeV5Y4MVfu6ZZ56Zw6/g8DZXQVMlBE2z1zmPcJH7P8Ui/3OTV0U5AAAAAElFTkSuQmCC", "PowerPoint": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAABGdBTUEAALGPC/xhBQAAACBjSFJNAAB6JgAAgIQAAPoAAACA6AAAdTAAAOpgAAA6mAAAF3CculE8AAAAeGVYSWZNTQAqAAAACAAEARoABQAAAAEAAAA+ARsABQAAAAEAAABGASgAAwAAAAEAAgAAh2kABAAAAAEAAABOAAAAAAAAAJAAAAABAAAAkAAAAAEAA6ABAAMAAAABAAEAAKACAAQAAAABAAAAQKADAAQAAAABAAAAQAAAAACU3PoRAAAACXBIWXMAABYlAAAWJQFJUiTwAAACnGlUWHRYTUw6Y29tLmFkb2JlLnhtcAAAAAAAPHg6eG1wbWV0YSB4bWxuczp4PSJhZG9iZTpuczptZXRhLyIgeDp4bXB0az0iWE1QIENvcmUgNi4wLjAiPgogICA8cmRmOlJERiB4bWxuczpyZGY9Imh0dHA6Ly93d3cudzMub3JnLzE5OTkvMDIvMjItcmRmLXN5bnRheC1ucyMiPgogICAgICA8cmRmOkRlc2NyaXB0aW9uIHJkZjphYm91dD0iIgogICAgICAgICAgICB4bWxuczp0aWZmPSJodHRwOi8vbnMuYWRvYmUuY29tL3RpZmYvMS4wLyIKICAgICAgICAgICAgeG1sbnM6ZXhpZj0iaHR0cDovL25zLmFkb2JlLmNvbS9leGlmLzEuMC8iPgogICAgICAgICA8dGlmZjpYUmVzb2x1dGlvbj4xNDQ8L3RpZmY6WFJlc29sdXRpb24+CiAgICAgICAgIDx0aWZmOllSZXNvbHV0aW9uPjE0NDwvdGlmZjpZUmVzb2x1dGlvbj4KICAgICAgICAgPHRpZmY6UmVzb2x1dGlvblVuaXQ+MjwvdGlmZjpSZXNvbHV0aW9uVW5pdD4KICAgICAgICAgPGV4aWY6UGl4ZWxZRGltZW5zaW9uPjEwNDwvZXhpZjpQaXhlbFlEaW1lbnNpb24+CiAgICAgICAgIDxleGlmOlBpeGVsWERpbWVuc2lvbj4xMDQ8L2V4aWY6UGl4ZWxYRGltZW5zaW9uPgogICAgICAgICA8ZXhpZjpDb2xvclNwYWNlPjE8L2V4aWY6Q29sb3JTcGFjZT4KICAgICAgPC9yZGY6RGVzY3JpcHRpb24+CiAgIDwvcmRmOlJERj4KPC94OnhtcG1ldGE+CtiBoZMAABw/SURBVHgBxZtrjF1XdcfXOffcufP0zNhjD44feTlRLAdIAjGBktaCQCkCFaES1KpS2y+RIqQgVSmN8hEpUlNVlYqQKuVDq6pFEIoiighSHuCUhAgcHkmcOA87iTF+jZ/zvnfuveec/v5rn33nzsSJi6jUbe+7z9ln77XX+q/Hfpwzif0W6Wtf+1rji1/84sTMzMxklmUT4+PjY7VabXhgYGCkKIqB34LU79w0TdM2aSnP8+W5ubmFbrc7Oz09ffHhhx+eveeee1Z+5wEgkIjIvffeO3Lu3Lk7lpeXH2TAJxnwFYSdIS+SV8qy7JD/v1JHPFS8zIg38ShexbN4r4BwWarryxbeeN++fdnZs2c/C8EnGKD1bhIWRVnShp9Q9t/HuljqGY259ca67OunukAjlv10Y53KyyXxLN4lg2T53wLhwv/kJz/Z0mq1/hkizTiQGCnynEzJdV5wrbpYUu91/nz1Wazrb587LbVfT2uV7mr7t9fpWXzeX0Z64ismrpuSRTJdDgQX/vDBw9eC3I8igVwCuXCRWRiKdS5sEORSdQ6Q+va1C6BVfWD0UgJcuq4aX0rwfuHer9fRFxBxzCiHZDp48OC17wSChE+efPLJ6XarvV+dAqMgLeIMGrXWGzAKpjIOGOv6GYx1VTunG68p3aKqMjK9pg5aPqbK9e2rZ17f1y5agujFa8mEJex/9NFH3yNZq1zhYZZeddVVg0tLSw+poXxMWgjCr6IZNFOZdwTFXaACyE1Tg0YtqazaRwZdgwKYMRhqTfZxNR59PAehoxBBKX2ARAAi7XXlmrFdsLKUjJIVyVNJH5Eojx079rnt27d/M0mSQQAITyj4741KWqqx7vUTrxMu3qku0RM6lqlah1QW9O20zDpLVuaUBRVKtTp5yCwj67rq4zSgk2hEjaWxqzEj1fV1PX6SsuoZypSO4NA6fvz4n+7cufO7jJooOqZ33XXX6JYtW74s4UGZAcJIQWixUDEQS2fg3evEbZkAsrhcOmd24XVLLhyyZO6IWfM0ACxaWnaDNGndylrDkvqolQObrBzeauXYtVaOX2PlyFZLGmPQYjxHL0ASCAfwIyCMVCXaSljuNHyPU/onSTooWZF5/0MPPbSo58mRI0f+8JprrvkvOg30tC9SUqAa6JKfQCzUx+ve4Kuwh8GLFUtO/MqS1x+z8uzPLemeBOqmWZs1ShvBpXknjg5qrKEycr1BiXWqHBg1G5oCgJ1WTL7fiqlbzMausLSWQp+ODCweVL6zBUT+gwrVvLKC9ptvvvnHu3btekwWkGzevPkTLrwowVWJtGEQ3fZE5aYPhFjdq6NvisaL3LqvvmTlTxH85RdsfuaczS0uIVRqI1M1m9yR2OAEnQUAbc0Ao9sJudMGDADCGqyOezQXLVk6a7X5w5aeedryjR+wYvqjlmzYZklNIIgjpd6Fg6HbqBg9cbGqJrgAz5IBycyjx7MvfOELYyxlbxaZqHG/9vtIuELbVSbi1EfYvVsQPj95yvLHHrPiV7+0JQSfn1+25VZi7U7DOp2anTrSsNrzDdv+3qbtuKkNHYTMZQ0CAhAUDgS464Ef3Xf5wWKSlRXLWhesnH3J8s0fteI9H7ZkaMySFIEEvPrIKqru3PWS8xvvKr4ls2SvPfjgg9PXXXfdl1jTb3Ia3jAQqmwMojEKCJBocrSBWKkRqese+LnZw9+x9sGXbe7MeVtcbloX4Qo4I7h75tdW8IJTb6bWoZzalalnYN5qFYuSQDQ9SDttfyDGc3y4aFraOm7J4nHLs01mjYnIZuivrtR44VeQq4RWnccDeKauMzo6+u2MTcRGhJ8M3cLY3pnxxEdENBAMELnMkCpBvkQzxeP7LXn6WWvOzNji/DyCwygClMoEHrlUzAnRPa3V7Mgv6jbEqFd/aMxseblilVE0hM8MsgppFoAcDAFEXlG5QM1hy44uWrf1ccunb2LiIDbIEiR8YJbrKlGxvkoyS/ZsgkQz3zS4f6ip+FAngcBDdXcwVIqmEJXwzZaV33vcErS/fOaMtZpN2knoILB3KsXU2iyLSpKavfpMbtM3DNow8Q4/0aBkCS12NZKy/EC5iheymIS21oLqOaufesy63RXLt95q6UDNwXUeaSHT17V+pXmlPnBGJHu6YcOGMRr6ZiF0CN2DeYtR8RO7QwDhhTTLKisfedzswAvWOnueOCbG0E4RhCh7gmtg5bUgKJovzdXs+EvUN8Z5rt00uYQV+pY5bCM3KyUyF54BISd3q9wmjnQWLDvzQ0tO/tTydm6FnklBpCi2uI9cVI8ETibZ08HBQVYelQNW0FVFsABuZAkxyTKcoSd/ZskLr1n7/CyDaghpjlYOsQYMQ6reM/XMwSHrma8REjt7VJQBIMEIk2Gy2NFCDTAKAEUeGUAAggEUFCVkRyAAersFCEuWzfzYbOZFeMHlFFTFS8W3OLlEqkn2rF6vj4CGJhW3PDX2frGXbqprDybS/i9Y0Bx4xVYQPocZN3tvVAkroV3YGiXgRMF715gq17W0Zi2WIt18g2UJTDvjklbsKnwq8csjN4foDgltkjAzuLZxmaS+iDv8yNqNjWYbdxATcgxS8YKuUrsU4HeBvGSW7BknK7I9krRYPfT72FA31RMFmRNnLfnxQeueQ/ie2QtxtVGW8JQSWjR7wqs+WEqvFJhFRt5AP4RySSWtriW+wKBUVmD0YSglfOSJVj4uY6blBctOPmXdoc8z1ggAQ1/t+oQPrUWb9sjuvh8qE6aqahlMhS+GVKq/eJBQHYLPf7PIOXXBukuK3DXaYQGlNK2+Elg5aDhljk6LFG0rxzquVQ9zqk+MdX/JdEA77Jdr6CG4sms9WkaK9LkCpdrwH1AqMRiPvlXOFo9YfuaXVmz7SFg1ZvAd+aeUGJVBSGzrAeAzAE9D4JC/xgFCnQ/w6nGzw6etO78IJQkPkwLBGY6CxjIKTOkCS+gaWikt93vqazl1AFAIAFgp2tAUAAhJpiXjILRHfUX+IEyYGrlzfqmjdBBkoQhcP/OcrYzvIoRMuxUwiHqG7oCgZjH1AHBkJE81hjq45lVqoBWWqb84ZsWFBcaXhqDiU5aIi2IAIgS84PvSuoB0C0D4qPka9QUg1Gq01gSUE/wU3QWCa1jCV4KLMWUxpkI7VZ4a7ufm7SbK+BqLMVSmxXmWzs9D9g4HOalHGnRdl3oAuKuJsOjz44U35lrm9Ra+f+yiFazwSgaJixXEoJWQEzsFAknT1OIWsiovuddqsIRBCZ4ScnuuIXUUrP0LBM7x2bIDJdHkWuMKXN8aS/pwqyIpdfArq6CdBE+5Juh54JMVXHzFWlM3s1rcQjU0HET1hFMFzYpcHwAwKBTWJzVEO8krM1bMLodgrHlaA5OlcQdEIEgLrnEJy1NASKHp/q5rBK/Rt2B6K2oFjMklBKYAwOyrNQR7Y2hqYCxPpdhShrYckobUyz2wSm2kHAD6pF3GIkDKCgiIyexhy0c2sukPbknnXvJAzV0PgN6T9Rdi4AK7sqPzwQ16Gpd2YF5TklzB62HOg6EGhAkHg9LBECDUo/EaQBQI6S4g5ksAYN/gCx+BK3qSOwov8q4cKUnjaamtoEj2kr5duQBlDQDqCqxdq829Ye3N72eFiKJkHSirHwQ6rwLgUfWSFkDn38yZzbHmZ1cm8/Tg5NrXdaUVhPWgITdAYDEs7Qa6aN0Fk5aCdRQAkbkFsCHSOxVZgOSpplPpWTi41t3vZWFkbyQLQHc+M9BJCyK/p8wEhkAA4OXTLNdZqA0OeixQgITdNalnAZcEQCaDZpITi1YuY2rOnMxeaCoQOpvOmJbIYlYzgscCCc+/6AY1nvsYCF4iuGKCANLMAIdkBJFyGSNAWnEqmoCWCIQ0aF9TpevOSwHHzMGMEtYK8KWVIi6WdpfYNc5YPrbF0jr3Wku4a61isArAat3aqxUAuICvUQYzl+DB/+EIejLZVVcQOAJBYIT5vypl+rICyiA892iklsJCKQsAYNe0hkdgCS5MHRXRk/AI5llsw4+PKxeiXiDIJVQ6mAhMm6R5Dh1iFTl8yQ0AoIJWA626gEaThtYkobUMkXkIaO0NSYEgptwCYFL9ArNBaCoqpqHHc/m7fNpBg2G5R6axiMxZBi0EL1dEZxDGw/hOrwIhmAXjyfcV+NwFBIAy9755EhjQ9NWigKAtIChQpu1Z1m9tjEPrDUBBJhl2TKLi6ZIuAD9JC8000bqESDi8pC4Yf2BWv37lYFTEVOOjCAxER2h3Afk/gguMDCCLsm7dlSVOj07YxPR1rHeYbXr9RFeUEUa5J7wsMQIQrdKjJCAJBMYUkMpynTbrFlaQAsefS4C+dFkATNoBhHJpBjc4D5McdgpdX7CoZAtKltlzDu/XBZpRHW8LvNQCpdZoAERwAzddemRYREnwO/nqj21waBN5zN1c7qMcgi3CE+xKlswe+V14BFfQI4cpGEtyHoJu5QKJrAFhaxy9l0yVvDyBFwD5rQDQQmQRBI8+TRw4bOX8RY+wshbtG3h9gaiw6dcqtYgtrEupuq5nhMHUs8aIjY1PEY0VB2AMK5BPGlawsnyeE6L/tM07brKxiS1MZ9iYzgttBerMPqkWPWSWxGVCmRKTuFZgGxisWX1owNvx48kDKRYgaxDApU+x0BQoKKE/9SygvzJe63Ch/vQzVh57yZZPn2DN0XHhIFkJJwAIR5WgPaF57mCoXlwxaH1oyes2bpp2P1Rd0BdMsfdvty7arw89QdsaZx/Qx2yVeUtEiTUhiKzahaq0mLCUHhyp2fTOIdu5Z8QmdgwBfyWgwKhydG+V7gbBz1zMHgCxkdeqryLmqbOW/vIlTnzOsPTuurBB47IA2kBQZiVrkME6DfXlmcRSnf53Mckux2VJNmsbxieNfTiMBEYzlVqqAoJOmjracbIcxtQgAnz0DWsElRqDR565ptlCs2PzZ5p2/NU523XrlO36/W0++2h8b4itCWk/m/SqtW7wjgAoGhXzmP/CAqfSaILObtqYkcqC5zmCCAD/Bwg5R1RdjsrUtqhnARyuldRO2szZSDVYmfkqT4yhMW2OQMSzB01ua11NkWSOxmS5XS8VZxwHp0kPktDgP+AcfvYsa6LEdn92FzLTUHzy0qUQfW8aeA3AhKoeALFSTWSaQZvcccPYlfZVcoLD253GB2+ybQ/cx8A0xhTFRHdx0RYPHrKT3/yOzXE8LhDU39dPYTx+tXbQLlDyakYQcxJFVhBywqbIzwqwCC2UeE9KCYAIGQBQe/GoXwjptzLrUy+cs4krJ2zbbdtZuXJYWtNRG3R5ruZhskKu0NlDqt9IQzHpqmfecCoAutI49Q6G7H9kyBq7r3fec1kKnA1OXmejt95sk5+6w178y7tt9uBLWDbzr+iJAWdEzLD8JdDVhIz2Dg6KYoKeCSCtDxgDbrUmiPeqE1+a5p2mmoRLLqodHnUnD5y0qRu3WmOkYd26zhuliNBS/Xt96CvIe2joYS+DF7Rcey48vaIlaNPmgLXx/Vbbjn7lq3bwjs/b0a/+gxWLTWtcMW1b/+xPmHpWaWgcZ1cCSmDNA2jYd4TEAC2LtTfIvNQ+ocrs5DJWjFksMRi/x+qYXOivrOehHMC9OvNtm3vzIqfNQ5bz4kTmJqFdnlhWCncAxFpP8AoEKrwuh8kCAvL5AualL7lBgfY8IiNk+8w5W37rmJ34l2/Y0utHRM6Gdu6wBO2HcaR9ZSkK7SKkzwJca9co4bVnV3bBEbbOdV2lZ6a6qhQQdQSua8/vwEh4rqu6jMMP1TdPzsH3oHU5JJXhCQQHIMrnXIYl1Rrhq3qHSwwXEO7CTBe/5PsDrIBSYKihLzkJfh7cutaYnLRMbzl42J0NblFmgCDzq3I4v8MFtLaX+cOQ7x7p5H4vC9F5gZwVcPXuz7fVOlsk6/W94kAQJnIbzN9jC7xqBViyd2mnk+y0xwCYOkchKDr2UrkaBPtrue5ZhGIAIOSyAmUGlwVoseEAwOT47R+x+rattunTn7TBndsZvGMzTz7lgMXNhxiGC/5jAcr+T1Vh86R3M/J3iaYyj4BJaNxFgMllcoHD1Cjnch5ElqRxHAB4TABhYKhhrZHtSMhGS76yLgXLfBcLcADoJAvIcbQ8C0tJWYH28uDA9ExYxAp2fOkuf/2tKNk+d85+842H7fQPeGXGPtxDDnLDXWUJYkYuELSm+VnxQFrTlJISHH2N4CAFMGQNCbs5rTdkDTpUDQcjgisIL/rCLIUuH3FafXqrdcZ2+srT32TpYZSaPqHnuwCgxvqXg6YA0BGWax8hAwCYKtfaeZ361iPW/M0Ja8/N2uzzB23+dZbN9POXpxrXs3zQnRFGpVHHhB/ZM2KIOPUCwdfr1MnRdIqUCwC5nrQvC9dsoH+Snlb+3wEgvKKcxijnC9e9l2OGcY8rVNJGVusd1KmXei4ggv1Jd2qv73tyTle0tGXckEHYg5qiPAub04/8wM7/7GdYgT51QRMDLD4Ci86cGIwSS9sCIDxwZ9JI3AYOwlI1PPXYoEc803pAFuAW6G4h5shKEh4hNUyNtUd9+zYrrn1fqNP0AHhqKtCVontrBnIAHBkpoh8ECawaNFngQwGAAIKsQlbg9KQ47fSGWXD0Vn9ijAcaTIL1AeDBqLKAHgGB4mPTT6c+ukZYBicjfGUVzBMeHAvACC6qcSSYAAggDIzxndEHbzeb2IxB0Z8sWxL9iFcPCfr2AJDwa0yE1rpX4HML0HM6yGMLTW8IlfNeX9HWmZFQzphgkwiVybnwziV9QjSWOUsbYjwARQ+AktDa3roLOICr9W4Zoko7P1sADKmIji68CNZRhO1+n3X33OKukLilSlGShaZV0qjimclLhzPaUugeXfW1ihrxyC9CNJLwjubokC28ddReuOdvcYHcWjNsmnjJLIh0chMECMLJAippoaA6xYHgApJfS+HAIP3kGvCgPvL/AI7aBofy0UUvJvqLogIqb3kt3brdmh/+GC+XecPM9Cvtq4H36JOt6o643U7W6bSW8C2NBrB9xKkqGiwk8H9rsOmBbw9qCm4Qzldy65zmkAQA1C2V3wOphA/BSyQFSbAIyZ3wGqzG5iQEwcC9C08rTXMaX/fOsgSN/Hh9xbYXEhvNu0UxSSJstmmzLd/+KbMt7AbhUe7oL0xcJP/pEXDLg7FOq7OU8floE1IYg6ul10iarW2c5MuLad61nbU26iqZCn3uV0lOFfT4KEHv6hUM5QI6LXIQOKEJlsDg0ijBcXhwkp0gCyWpXqbOaG41Ljz3tPN7/cqSaBPvnbFK+8F15NdEfa0GJzfa8kc+afm1eyrhcYVaL773ZFpzgWcvtZaa2enTZxd37/Z3TANrLIDWCSgOfPwPrHme185Mc3wCi5siTAZbAoGj6ITpkb1rWPf7ukCCwzxTlkpfLjNvDzMlXbHpetYksgBFdfppDDd1mbm0FMDykr4qg0Vw6Yl7aZ1a0EbGAUs3Tljzto9bZ/dNgIHQ/q2hhK96RisKBPzXg2aSdi5cuLCYXbx4cQ7Bm1SOrAdAUUIrvLE/v9PSnz9v7eMnOITgWEq8MgX6VxodhGx2LTvHNztL3fCpDIcnfkjCgYbS0MAGm+Qjx8EBnQtiOYrYmv/d8KAjelG7fitBVakUzJ0Kv0ZxyI7wvNkvpzH7W3/POtfsdmW58LJKzftKlxBe1cGCyiZ/VDGXraysXKTiInPilJ/GqEVM8j0EHdi40eqf/Biv53W4qGUoScSV8QC5QeOteRs/MGvpqUVr62OpPLzqloa1ntdpYYLAOiZ3l4hjKEa4OzjV6pnaB9H9V7IrUaZ8R1xjm9vZscOWPrDX8i36ehRrk+axWLlWYDC09359P2JZ8z97iouSvba4uJjyweAfUXkVFX1N+y4rYYWcb2GlAYjoWoPrE7ViatjanMlpGTrUZlfHQDqDlzKkcX8PSHAK2g/1bskI5bFMJe2laGVv55aCEjQOdLOhIUum32PLN33Alm/5kBUTm3BHjtcIwFqEhaAoAn28r7uUlY+wZmEDd/D+++//dzUdPH369N/xxdSXZ2dn1zVfe/s2F4mPtUSEsPzdsIb6qWUbPjRrjV/P69AOC+FkV1936IiU4Ohm4+ava+r9OroEbSprSTgOl0LTRmb55Ki1rmKau+ZqBGePL627zyM41460kLtcgs+pzZttYWHhnzZt2nSfokV59OjR/TfeeOPdaGBA2821SUQR7N0SmhLs7rdYYmfnmM1ODzF7TNggb5UbJ/mU7SLfCzcBQq+z9aLCDz4r2s54mEUUvf3z1wbOMzxgXQRf2jZlLQ5Z8vENbnHsb4PPCwDNFD4+LMhSL5Mq82/z5wH71UMcDO7bt2/ikUce+TYPb1/gS0+hGWKQfFGTDSVMqs570ElTXKgLpTDyduJBjGANbhGaHpfaANC0+vllPlxoWm2RgMlJUgIYCWf2/uJDcYLTnGIoYxeHj0+OkEd5sTnMnl4nxrCqaVZbWxccfuRfSpfQvNio4O2VsuCNnFnA+9Of/sxn7nzqqadm1UZWkD333HOfwwr+FTcY1Kdv3osHEqx3rXulWEcpQERkTZ3fUCeXqLKDoakNQLR48tdgGqeyOD8lR7MlJz7+woR1g+KACycBKzPXXt+B15gaWYNHflQVr/tL1dNO8Wlqaqr14osv/tUtt9zyXWo5QwZX8gAxYPi11177xw3j439x8QJfZYOWHqonulk3TqiLowcegguEQwqNXiW/5CeCIetQHWUvpqhOCUJhTK5d47Am4VUpq6SQ8ErxV7yFO0qe9azUScZnelTaNAF0fn7+366++uq/ptRnbm3sySmYZgCi+vO33XbbzWNjYzubTGUhQdQbrZbqEhiAcPWsIuNdInO6cX71I4HQngTxLD9WlmAKaB7UZN59OQY39RENCej/AgdSwypXcdQodHgmgDQbbdkyLRmfeeCBB+7dv3+/or2iMscsITlezz777PL1V19/4Pobrt8jEPhTM/wYH3baYSg1v9SVakOKZX9NZM47A4BK6lzL60rVV1m9lJXWCr5aF4DX0yB4P2+ysDo71y1E/c5K55lv/ce37rnv/vuO0jtMSVxEAERR4T/53qPfm2VBtH/v3r0b+Jj6hlpWy/RarGeuFUuBsThcvBOZt9et1VP1PKC6rn2/uIhGm9A6/LqW1vXzuoonjS4cFJd0xM7fNhuu3eJvi7/x4N8/+Ddfue8rv6aFlqcCIJDjoj+JA1YVVuePCYafeOKJT9xwww13MTvchnsM8H097+54R0jk1nTpoMiX6RDcWFdiVnUitfr7bnWhJc29faVLVV4m+cJJ42FJWpT5WWB9wAb8OJ71aZ7/9NChQw/t3fuxJ3jNLZ+X4LxaZqAqXWoY1el1jnK6Z8+eya9//et7r7zyyn2A8r5Go8GfcdkE79uHWXkxg5TaRtfETH96+72errZZ/7zXlyZB372at11oKAEODQ6PPfPuJlmGj1nc9hSr2xffeOONp+6+++4DL7/8Mm9I3LolfE/zkegqR7FmtfTpkVsBoXYpf2U1euedd05gVhOTk5PjV1xxxejw6OjQMJ+dMzhLoNUkjVwqaSHyf5EQeGV5YYFY3WyeOX9+kZ3dHH/WP/v9739/lmmOb3ldaGlaQsvsw86Mi/70P5+1EEbgV7T5AAAAAElFTkSuQmCC"};
 if(images[format])return `<img class="office-format-icon" src="${images[format]}" width="24" height="24" alt="">`;
 if(format==='PDF')return '<svg class="pdf-format-icon" viewBox="0 0 64 64" aria-hidden="true"><defs><linearGradient id="pdfTile" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fbfbfc"/><stop offset="1" stop-color="#ececf0"/></linearGradient><linearGradient id="pdfDoc" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ff5a52"/><stop offset="1" stop-color="#d4161c"/></linearGradient></defs><rect x="2" y="2" width="60" height="60" rx="14" fill="url(#pdfTile)" stroke="#e1e2e7" stroke-width="1"/><path d="M19 10h18l12 12v29a3 3 0 0 1-3 3H19a3 3 0 0 1-3-3V13a3 3 0 0 1 3-3Z" fill="url(#pdfDoc)" stroke="none"/><path d="M37 10v9a3 3 0 0 0 3 3h9Z" fill="#ffb1ad" stroke="none"/><text stroke="none" x="32.5" y="45" text-anchor="middle" font-family="-apple-system,BlinkMacSystemFont,Helvetica,Arial,sans-serif" font-size="13" font-weight="800" letter-spacing=".4" fill="#fff">PDF</text></svg>';
 return ico(format==='Link'?'external':'file');
}
function bookFileAction(format){return `${bookFormatIcon(format)}<span>${esc(format)}</span>`}
function libraryFileRows(files){
 return files.map(file=>{
  const format=file.format||'Fil';
  return `<button class="book-file-row" data-book="${esc(file.path)}" title="${esc(file.name)}"><strong>${esc(file.label||file.name)}</strong><span class="book-file-action">${bookFileAction(format)}</span></button>`;
 }).join('');
}


let assignmentData=pageMemory.load('assignments'),assignmentDetail=null,assignmentFilter='all',assignmentSubject='',assignmentQuery='',assignmentBusy=false,assignmentError='',assignmentCurrent=true,assignmentTerm=true,assignmentSort='priority',assignmentDescending=false,assignmentSequence=0,assignmentLoadSequence=0;
const assignmentDrafts=new Map(),assignmentWorkspaces=new Map();
let assignmentControlsAbort=null;
function saveAssignmentDraft(id,draft,patch){
 draft.chain=(draft.chain||Promise.resolve()).catch(()=>{}).then(()=>api('lectio-assignment-draft',{id,...patch})).then(value=>{if('comment' in patch&&patch.comment===draft.comment)try{localStorage.removeItem('lectio-assignment-comment:'+id+':pending')}catch{};return value});
 return draft.chain;
}
function queueAssignmentComment(id,draft){
 try{localStorage.setItem('lectio-assignment-comment:'+id,draft.comment);localStorage.setItem('lectio-assignment-comment:'+id+':pending','1')}catch{}
 clearTimeout(draft.timer);draft.timer=setTimeout(()=>saveAssignmentDraft(id,draft,{comment:draft.comment}).then(()=>{if(assignmentDetail?.id===id&&document.querySelector('#assignmentDraftStatus'))document.querySelector('#assignmentDraftStatus').textContent='Kladde gemt på denne Mac'}).catch(e=>{if(assignmentDetail?.id===id&&document.querySelector('#assignmentDraftStatus'))document.querySelector('#assignmentDraftStatus').textContent='Ikke gemt: '+e.message}),350);
}
function assignmentBadge(kind,status,absence){
 // Afleveret, men Lectio regner stadig fravær (for sent eller ikke godkendt): gult mærke som i Lectio.
 const text=String(status||''),match=/fravær:?\s*(\d+)/i.exec(text)||/(\d+)/.exec(String(absence||'')),percent=kind==='submitted'&&match?Number(match[1]):0;
 if(percent>0)return `<span class="assignment-badge absence" title="Afleveret, men Lectio har registreret ${percent} % fravær for opgaven – typisk fordi den er afleveret for sent eller ikke er godkendt.">Afleveret / Fravær: ${percent}%</span>`;
 return `<span class="assignment-badge ${esc(kind)}">${esc(text.replace(/\s*\/\s*fravær.*$/i,'')||'Ukendt status')}</span>`}
// Lectio's absence for a handed-in assignment: "Afleveret / Fravær: 100%" in the status or the absence column.
function assignmentAbsence(x){const match=/fravær:?\s*(\d+)/i.exec(String(x.status||''))||/(\d+)/.exec(String(x.absence||''));return match?Number(match[1]):0}
// Missing: not handed in and past its deadline (or Lectio says so). Absence: handed in, but Lectio still counts absence.
function assignmentLate(x){if(x.status_kind==='submitted')return false;if(x.status_kind==='missing')return true;const due=Date.parse(x.deadline_iso||'');return Number.isFinite(due)&&due<Date.now()}
function assignmentInTab(x,tab){
 if(tab==='submitted')return x.status_kind==='submitted';
 if(tab==='open')return x.status_kind!=='submitted'&&!assignmentLate(x);
 if(tab==='missing')return assignmentLate(x)||x.status_kind==='submitted'&&assignmentAbsence(x)>0;
 return true;
}
function assignmentDate(value){
 const date=new Date(value||'');if(!Number.isFinite(date.getTime()))return 'Ingen frist';
 const format=assignmentDate.format||(assignmentDate.format={date:new Intl.DateTimeFormat('da-DK',{day:'numeric',month:'short',year:'numeric'}),time:new Intl.DateTimeFormat('da-DK',{hour:'2-digit',minute:'2-digit'})});
 return format.date.format(date)+' · '+format.time.format(date);
}
async function loadAssignments({entering=false}={}){
 if(assignmentBusy){if(entering)render();return}
 const ticket=++assignmentLoadSequence;assignmentBusy=true;assignmentError='';
 // An open assignment is not drawn from the list: its comment field stands, also when the list arrives while writing.
 const paint=()=>{if(page==='assignments'&&!assignmentDetail)assignments()};
 if(entering)render();else paint();
 try{const data=await api('lectio-assignments',{current:assignmentCurrent,this_term:assignmentTerm});if(ticket!==assignmentLoadSequence)return;assignmentData=data;assignmentError=data.error||'';if(assignmentCurrent&&assignmentTerm&&!data.error)pageMemory.save('assignments',data)}
 catch(e){if(ticket===assignmentLoadSequence)assignmentError=e.message}
 finally{if(ticket===assignmentLoadSequence){assignmentBusy=false;paint()}}
}
function assignments(){
 const viewWasOpen=$('#assignmentView')?.getAttribute('aria-expanded')==='true',active=document.activeElement,focusedControl=active?.id,cursor=focusedControl==='assignmentSearch'?[active.selectionStart,active.selectionEnd]:null;
 assignmentControlsAbort?.abort();
 if(assignmentDetail){assignmentDetails(assignmentDetail);return}
 const all=assignmentData?.items||[],counts=Object.fromEntries(['all','open','missing','submitted'].map(tab=>[tab,all.filter(x=>assignmentInTab(x,tab)&&(!assignmentSubject||x.subject===assignmentSubject)).length]));
 const subjects=['',...[...new Set([...all.map(x=>x.subject),assignmentSubject].filter(Boolean))].sort((a,b)=>a.localeCompare(b,'da'))];
 $('#content').innerHTML=`<div class="assignment-toolbar"><div class="assignment-tabs" role="group" aria-label="Opgavestatus">${[['open','Kommende'],['missing','Mangler og fravær'],['all','Alle'],['submitted','Afleverede']].map(([id,label])=>`<button data-assignment-filter="${id}" aria-pressed="${assignmentFilter===id}" class="${assignmentFilter===id?'selected':''}">${label}<span>${counts[id]}</span></button>`).join('')}</div><button class="btn" id="assignmentRefresh" ${assignmentBusy?'disabled':''}>${ico('refresh')}${assignmentBusy?'Henter …':'Opdatér'}</button></div><div class="assignment-searchbar"><label class="assignment-search">${ico('search')}<input id="assignmentSearch" type="search" placeholder="Søg i opgaver" aria-label="Søg i opgaver" value="${esc(assignmentQuery)}"></label><div class="assignment-subject"><button type="button" id="assignmentSubject" class="assignment-filter-trigger" aria-haspopup="listbox" aria-expanded="false" aria-controls="assignmentSubjectMenu"><span class="sr-only">Hold: </span><span id="assignmentSubjectValue">${esc(assignmentSubject||'Alle hold')}</span>${ico('arrow')}</button><div id="assignmentSubjectMenu" class="assignment-subject-menu" role="listbox" aria-label="Hold" hidden>${subjects.map(x=>`<button type="button" role="option" data-assignment-subject="${esc(x)}" aria-selected="${assignmentSubject===x}" tabindex="-1"><span>${esc(x||'Alle hold')}</span><span class="assignment-option-check" aria-hidden="true">${ico('check')}</span></button>`).join('')}</div></div><div class="assignment-more"><button type="button" id="assignmentView" class="assignment-filter-trigger" aria-expanded="false" aria-controls="assignmentViewMenu">${ico('sliders')}<span>Visning</span>${ico('arrow')}</button><div id="assignmentViewMenu" class="assignment-view-menu" role="group" aria-labelledby="assignmentView" hidden><span class="assignment-view-heading">Afgræns opgaver</span>${[['assignmentCurrent','Kun aktuelle',assignmentCurrent],['assignmentTerm','Dette skoleår',assignmentTerm]].map(([id,label,checked])=>`<label class="assignment-toggle"><span>${label}</span><input id="${id}" type="checkbox" role="switch" ${checked?'checked':''} ${assignmentBusy?'disabled':''}><span class="assignment-toggle-track" aria-hidden="true"></span></label>`).join('')}</div></div></div>${assignmentError?`<p class="notice" role="status">${esc(assignmentError)}${assignmentData?' Viser senest hentede opgaver.':''}</p>`:assignmentBusy&&assignmentData?'<p class="sr-only" role="status">Henter opgaver …</p>':''}<section class="assignment-list" id="assignmentList" aria-label="Opgaver" aria-busy="${assignmentBusy}"></section>`;
 $('#assignmentRefresh').onclick=loadAssignments;
 document.querySelectorAll('[data-assignment-filter]').forEach(b=>b.onclick=()=>{assignmentFilter=b.dataset.assignmentFilter;assignments();document.querySelector(`[data-assignment-filter="${assignmentFilter}"]`)?.focus()});
 const sortHost=$('#assignmentSearch').closest('.assignment-searchbar');sortHost.insertAdjacentHTML('beforeend',`<label class="assignment-sort">Sortér<select id="assignmentSort">${[['priority','Status og frist'],['week','Uge'],['subject','Hold'],['title','Opgavetitel'],['deadline_iso','Afleveringsfrist'],['student_time','Elevtid'],['status','Status'],['absence','Fravær'],['awaiting','Afventer'],['note','Opgavenote'],['grade','Karakter'],['student_note','Elevnote']].map(([value,label])=>`<option value="${value}" ${assignmentSort===value?'selected':''}>${label}</option>`).join('')}</select></label><button type="button" class="btn" id="assignmentSortDirection" aria-label="Vend sorteringen">${assignmentDescending?'Faldende':'Stigende'}</button>`);
 $('#assignmentSort').onchange=e=>{assignmentSort=e.target.value;paintAssignmentList()};$('#assignmentSortDirection').onclick=e=>{assignmentDescending=!assignmentDescending;e.currentTarget.textContent=assignmentDescending?'Faldende':'Stigende';paintAssignmentList()};
 $('#assignmentSearch').oninput=e=>{assignmentQuery=e.target.value;paintAssignmentList()};
 for(const [id,key] of [['assignmentCurrent','current'],['assignmentTerm','term']])$('#'+id).onchange=e=>{if(assignmentBusy){e.target.checked=key==='current'?assignmentCurrent:assignmentTerm;return}if(key==='current')assignmentCurrent=e.target.checked;else assignmentTerm=e.target.checked;loadAssignments()};
 bindAssignmentFilters(viewWasOpen,focusedControl);
 // The list arrives from Lectio seconds after the page is opened: what is typed meanwhile goes on in the new field.
 if(cursor){const field=$('#assignmentSearch');field.focus({preventScroll:true});field.setSelectionRange(...cursor)}
 paintAssignmentList();if(typeof nytNewsLoad==='function')nytNewsLoad();
}
function bindAssignmentFilters(viewWasOpen,focusedControl){
 const subjectPicker=$('.assignment-subject'),subjectButton=$('#assignmentSubject'),subjectMenu=$('#assignmentSubjectMenu'),options=[...subjectMenu.querySelectorAll('[data-assignment-subject]')],viewPicker=$('.assignment-more'),viewButton=$('#assignmentView'),viewMenu=$('#assignmentViewMenu');
 const closeSubject=(restore=false)=>{subjectMenu.hidden=true;subjectButton.setAttribute('aria-expanded','false');if(restore)subjectButton.focus()};
 const closeView=(restore=false)=>{viewMenu.hidden=true;viewButton.setAttribute('aria-expanded','false');if(restore)viewButton.focus()};
 const openSubject=index=>{closeView();subjectMenu.hidden=false;subjectButton.setAttribute('aria-expanded','true');options[index??Math.max(0,options.findIndex(b=>b.dataset.assignmentSubject===assignmentSubject))]?.focus({preventScroll:true})};
 const openView=()=>{closeSubject();viewMenu.hidden=false;viewButton.setAttribute('aria-expanded','true')};
 let typed='',typedAt=0;
 const typeahead=e=>{
  if(e.key.length!==1||e.key===' '||e.ctrlKey||e.altKey||e.metaKey)return;
  const now=Date.now();typed=(now-typedAt<600?typed:'')+e.key.toLocaleLowerCase('da');typedAt=now;
  const query=[...typed].every(c=>c===typed[0])?typed[0]:typed,index=options.indexOf(document.activeElement),ordered=options.slice(index+1).concat(options.slice(0,index+1));
  const match=ordered.find(b=>(b.dataset.assignmentSubject||'Alle hold').toLocaleLowerCase('da').startsWith(query));
  if(match){e.preventDefault();openSubject(options.indexOf(match))}
 };
 subjectButton.onclick=()=>subjectMenu.hidden?openSubject():closeSubject();
 subjectButton.onkeydown=e=>{if(['ArrowDown','ArrowUp','Home','End'].includes(e.key)){e.preventDefault();openSubject(e.key==='Home'?0:e.key==='End'?options.length-1:undefined)}else typeahead(e)};
 subjectMenu.onkeydown=e=>{
  const index=options.indexOf(document.activeElement),next=e.key==='Home'?0:e.key==='End'?options.length-1:e.key==='ArrowDown'?(index+1)%options.length:e.key==='ArrowUp'?(index-1+options.length)%options.length:null;
  if(next!==null){e.preventDefault();options[next].focus({preventScroll:true})}else typeahead(e);
 };
 options.forEach(b=>b.onclick=()=>{assignmentSubject=b.dataset.assignmentSubject;
  // The tabs count what the chosen team has (13.12.2026: they counted every team).
  {const items=assignmentData?.items||[];document.querySelectorAll('[data-assignment-filter]').forEach(tab=>{const span=tab.querySelector?.('span');if(span)span.textContent=items.filter(x=>assignmentInTab(x,tab.dataset.assignmentFilter)&&(!assignmentSubject||x.subject===assignmentSubject)).length})}
  $('#assignmentSubjectValue').textContent=assignmentSubject||'Alle hold';options.forEach(option=>option.setAttribute('aria-selected',String(option===b)));closeSubject(true);paintAssignmentList()});
 subjectPicker.onkeydown=e=>{if(e.key==='Escape'&&!subjectMenu.hidden){e.preventDefault();e.stopPropagation();closeSubject(true)}};
 subjectPicker.onfocusout=e=>{if(!subjectPicker.contains(e.relatedTarget))closeSubject()};
 viewButton.onclick=()=>viewMenu.hidden?openView():closeView();
 viewPicker.onkeydown=e=>{if(e.key==='Escape'&&!viewMenu.hidden){e.preventDefault();e.stopPropagation();closeView(true)}};
 viewPicker.onfocusout=e=>{if(!viewPicker.contains(e.relatedTarget))closeView()};
 const controller=new AbortController();assignmentControlsAbort=controller;
 document.addEventListener('pointerdown',e=>{if(!subjectPicker.isConnected){controller.abort();return}if(!subjectPicker.contains(e.target))closeSubject();if(!viewPicker.contains(e.target))closeView()},{signal:controller.signal});
 if(viewWasOpen){openView();if(['assignmentView','assignmentCurrent','assignmentTerm'].includes(focusedControl)){const control=$('#'+focusedControl);(control.disabled?viewButton:control).focus({preventScroll:true})}}
}
function paintAssignmentList(){
 const list=$('#assignmentList');if(!list)return;
 const deadline=x=>{const value=Date.parse(x.deadline_iso||'');return Number.isFinite(value)?value:Number.MAX_SAFE_INTEGER},rows=(assignmentData?.items||[]).filter(x=>assignmentInTab(x,assignmentFilter)&&(!assignmentSubject||x.subject===assignmentSubject)&&(!assignmentQuery||[x.title,x.subject,x.note,x.status,x.deadline].join(' ').toLocaleLowerCase('da').includes(assignmentQuery.toLocaleLowerCase('da')))).sort((a,b)=>{
  const sort=typeof assignmentSort==='string'?assignmentSort:'priority',direction=typeof assignmentDescending!=='undefined'&&assignmentDescending?-1:1;
  if(sort!=='priority')return direction*(sort==='deadline_iso'?deadline(a)-deadline(b):String(a[sort]||'').localeCompare(String(b[sort]||''),'da',{numeric:true,sensitivity:'base'}));
  if(assignmentFilter==='all'||assignmentFilter==='open')return direction*(deadline(a)-deadline(b));
  const rank=x=>x.status_kind==='missing'?0:x.status_kind==='submitted'?2:1;
  // Missing and absence: the most recent deadline first, like Afleverede. Kommende (above): the nearest deadline first, undated last.
  return direction*(assignmentFilter==='submitted'||assignmentFilter==='missing'?String(b.deadline_iso).localeCompare(a.deadline_iso):rank(a)-rank(b)||String(a.deadline_iso).localeCompare(b.deadline_iso));
 });
 // Keep subject and title sorts continuous. Only date-ordered lists have week headings.
 const byWeek=list.ownerDocument?.documentElement.dataset.skin==='phone'&&['priority','deadline_iso'].includes(assignmentSort);
 let lastWeek='';
 const weekHeading=item=>{
  if(!byWeek)return '';
  const date=new Date(item.deadline_iso||'');
  let title='Uden frist';
  if(Number.isFinite(date.getTime())){
   // Thursday determines the ISO week year, including weeks spanning New Year.
   date.setDate(date.getDate()+4-(date.getDay()||7));
   title='Uge '+weekNumber(date)+' · '+date.getFullYear();
  }
  if(title===lastWeek)return '';
  lastWeek=title;
  return '<h3 class="assignment-week">'+title+'</h3>';
 };
 list.innerHTML=rows.length?`<div class="assignment-column-head" aria-hidden="true"><span>Opgave</span><span>Afleveringsfrist</span><span>Status</span><span></span></div>${rows.map(x=>weekHeading(x)+`<button class="assignment-row" data-assignment="${esc(x.id)}"><span class="assignment-row-main"><small>${typeof nytIsNew==='function'&&nytIsNew(x.id)?'<b class="assignment-new">Ny</b>':''}${esc(x.subject)}${x.student_time?' · '+esc(x.student_time)+' elevtimer':''}</small><strong>${esc(x.title)}</strong>${x.note?`<span>${esc(x.note)}</span>`:''}</span><span class="assignment-row-date ${x.status_kind==='missing'?'is-late':''}">${esc(assignmentDate(x.deadline_iso))}<small>Uge ${esc(x.week)}</small></span>${assignmentBadge(x.status_kind,x.status,x.absence)}<span class="assignment-chevron">${ico('arrow')}</span></button>`).join('')}`:!assignmentData?empty('file',assignmentBusy?'Henter opgaver …':assignmentError?'Opgaver kunne ikke hentes':'Log ind for at hente opgaver',assignmentBusy?'':assignmentError?'Prøv Opdatér, eller kontrollér dit Lectio-login under Forbindelser.':'Åbn Forbindelser og forbind Lectio.'):empty('file','Ingen opgaver i denne visning',assignmentQuery?'Prøv en anden søgning.':'Vælg en anden status eller et andet hold.');
 // A row shows it is opening and takes one press; the list's place is kept for the way back (13.12.2026).
 list.querySelectorAll('[data-assignment]').forEach(b=>b.onclick=()=>{if(b.getAttribute('aria-busy')==='true')return;b.setAttribute('aria-busy','true');assignmentReturn={id:b.dataset.assignment,top:assignmentScroller().scrollTop};openAssignment(b.dataset.assignment,'',{fromList:true}).finally(()=>b.removeAttribute('aria-busy'))});
}
// The scrolling box around the page's content.
function assignmentScroller(){for(let el=$('#content');el&&el!==document.body;el=el.parentElement){const style=getComputedStyle(el);if(/(auto|scroll)/.test(style.overflowY)&&el.scrollHeight>el.clientHeight)return el}return document.scrollingElement||document.documentElement}
let assignmentReturn=null;
async function openAssignment(id,url='',{fromList=false}={}){
 const ticket=++assignmentSequence;try{const detail=await api('lectio-assignment-open',url?{id,url}:{id});if(ticket!==assignmentSequence)return;assignmentDetail=detail;const activity=moduleActivity.get(detail.url);if(activity)activity.previewTime=0;if(page==='assignments'){assignments();if(fromList){assignmentScroller().scrollTop=0;$('#assignmentBack')?.focus({preventScroll:true})}}}catch(e){toast(e.message)}
}
// The teacher's note with its web addresses as links that open in the browser (13.12.2026: they were plain text).
function assignmentNoteHtml(note){
 return String(note||'').split(/(https?:\/\/[^\s<>"]+)/g).map((part,i)=>{
  if(i%2===0)return esc(part);
  const trail=(part.match(/[.,;:!?)\]]+$/)||[''])[0],url=part.slice(0,part.length-trail.length),safe=safeUrl(url);
  return (safe==='#'?esc(url):`<a href="${esc(safe)}" target="_blank" rel="noopener noreferrer">${esc(url)}</a>`)+esc(trail);
 }).join('');
}
function assignmentFiles(files,id){return files.length?`<div class="assignment-files">${files.map(f=>`<button class="assignment-file" data-assignment-file="${esc(f.url)}" data-assignment-id="${esc(id)}">${fileNameIcon(f.name)}<span>${esc(f.name)}</span>${''}</button>`).join('')}</div>`:''}
function assignmentDetails(d){
 const saved=d.draft||{};let cachedComment='',cachedPending=false;try{cachedComment=localStorage.getItem('lectio-assignment-comment:'+d.id)||'';cachedPending=localStorage.getItem('lectio-assignment-comment:'+d.id+':pending')==='1'}catch{}
 const draft=assignmentDrafts.get(d.id)||{comment:cachedPending?cachedComment:(saved.comment??cachedComment),file:saved.file||null,review:d.pending_submission||null,sending:false};assignmentDrafts.set(d.id,draft);if(!draft.review&&d.pending_submission)draft.review=d.pending_submission;if(cachedPending)queueAssignmentComment(d.id,draft);
 const student=d.students[0]||{},listRow=assignmentData?.items.find(x=>x.id===d.id),kind=listRow?.status_kind||assignmentStatusFromDetail(student.status),status=listRow?.status||student.status;
 $('#content').innerHTML=`<div class="assignment-toolbar"><button class="btn" id="assignmentBack">${ico('left')}Alle opgaver</button><div class="actions"><button class="btn" id="assignmentDetailRefresh">${ico('refresh')}Opdatér</button><button type="button" class="module-chat-open-button" id="assignmentChat" aria-label="Spørg til opgaven" title="Spørg til opgaven" aria-haspopup="dialog">${chatgptIcon()}</button></div></div><section class="assignment-detail-title"><div><span>${esc(d.subject)}</span><h2>${esc(d.title)}</h2></div>${assignmentBadge(kind,status,listRow?.absence)}</section>${d.error?`<p class="notice">${esc(d.error)} · Viser senest gemte opgave. Dine filer og samtalen er gemt lokalt.</p>`:''}<div class="assignment-detail-grid"><div><section class="assignment-section"><h3>Opgaven</h3>${d.note?`<div class="assignment-note">${assignmentNoteHtml(d.note)}</div>`:'<p class="muted">Ingen opgavenote.</p>'}${assignmentFiles(d.files,d.id)}</section><section class="assignment-section"><h3>Indlæg og afleveringer <span>${d.entries.length}</span></h3>${d.entries.length?d.entries.map(e=>`<article class="assignment-entry"><header><strong>${esc(e.sender)}</strong><time>${esc(e.date)}</time></header>${e.comment?`<p>${esc(e.comment)}</p>`:''}${assignmentFiles(e.files,d.id)}</article>`).join(''):'<p class="muted">Ingen indlæg endnu.</p>'}</section>${d.can_upload||d.can_comment?`<section class="assignment-section assignment-compose"><h3>Din aflevering</h3><form id="assignmentForm"><label for="assignmentComment">Kommentar <span>valgfri med en fil</span></label><textarea id="assignmentComment" rows="4" maxlength="100000" placeholder="Skriv en kommentar …">${esc(draft.comment)}</textarea>${d.can_upload?`<div class="assignment-upload"><input id="assignmentFileInput" type="file" hidden><button class="btn" type="button" id="assignmentChooseFile">${ico('file')}Vælg fil</button><span id="assignmentFilename"></span><small class="muted">Op til 25 MB · én fil ad gangen</small><button class="btn text" type="button" id="assignmentRemoveFile" hidden>Fjern</button></div>`:''}<p id="assignmentSendError" class="notice" hidden></p><small id="assignmentDraftStatus" role="status">Kladde gemmes lokalt</small><button class="btn primary" id="assignmentReview" ${draft.sending?'disabled':''}>Gennemse aflevering</button><div id="assignmentReviewArea" aria-live="polite"></div></form></section>`:`<section class="assignment-section"><h3>Afleveringen er lukket</h3><p>Lectio tillader ikke nye indlæg på denne opgave.</p></section>`}</div><aside><section class="assignment-section assignment-facts"><h3>Oplysninger</h3><dl>${[['Afleveringsfrist',d.deadline],['Ansvarlig',d.teacher],['Elevtid',d.student_time],['Afventer',student.awaiting],['Karakter',student.grade],['Karakternote',student.grade_note],['Elevnote',student.note]].filter(x=>x[1]).map(([k,v])=>`<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>${d.closed?'<span class="assignment-badge submitted">Afsluttet</span>':''}</section></aside></div>`;
 $('#assignmentBack').onclick=()=>{assignmentSequence++;assignmentDetail=null;assignments();const back=assignmentReturn;assignmentReturn=null;if(back){assignmentScroller().scrollTop=back.top;document.querySelector(`[data-assignment="${CSS.escape(back.id)}"]`)?.focus({preventScroll:true})}};$('#assignmentDetailRefresh').onclick=()=>openAssignment(d.id);
 document.querySelectorAll('[data-assignment-file]').forEach(b=>b.onclick=async()=>{b.disabled=true;try{const r=await api('lectio-assignment-file',{id:b.dataset.assignmentId,url:b.dataset.assignmentFile});toast('Åbner '+r.name)}catch(e){toast(e.message)}finally{b.disabled=false}});
 if(!assignmentWorkspaces.has(d.id))assignmentWorkspaces.set(d.id,{});
 const memory=assignmentWorkspaces.get(d.id),workRoot=document.querySelector('.assignment-detail-grid>div');
 const taskRoot=document.createElement('section');taskRoot.className='module-task-section';taskRoot.dataset.moduleTasks=d.url;taskRoot.dataset.moduleTaskPart='tasks';taskRoot.setAttribute('aria-label','Opgaveopsætning og besvarelse');taskRoot.innerHTML=moduleTasksHtml(d,'tasks');taskRoot.hidden=!taskRoot.innerHTML||!moduleShowsTasks(d)&&taskRoot.innerHTML.includes('Finder modulets opgaver og filer');workRoot.querySelector('.assignment-section').after(taskRoot);bindAnswerButtons(taskRoot);
 // An assignment whose tasks are not looked for (moduleShowsTasks) has no box: it said "Finder modulets opgaver og filer …"
 // for ever, as nothing was ever asked for (13.12.2026).
 loadOpenModuleTasks({module:d},d).catch(()=>{});
 if(!memory.chat)memory.chat=createModuleChat({url:d.url,title:d.title,assignment:true});
 hostModuleChat(memory.chat,document.body);memory.chat.attach(workRoot,$('#assignmentChat'));$('#assignmentChat').onclick=()=>memory.chat.toggle();
 if(!$('#assignmentForm'))return;
 const isCurrent=()=>page==='assignments'&&assignmentDetail?.id===d.id;
 const error=message=>{if(!isCurrent())return;const el=$('#assignmentSendError');if(el){el.hidden=!message;el.textContent=message||''}};
 const invalidate=()=>{draft.review=null;$('#assignmentReviewArea').innerHTML=''};
 const paintFile=()=>{if(!$('#assignmentFilename'))return;$('#assignmentFilename').textContent=draft.file?draft.file.name+' · '+(draft.file.size<100000?Math.max(1,Math.round(draft.file.size/1000))+' kB':(draft.file.size/1000000).toLocaleString('da-DK',{maximumFractionDigits:1})+' MB'):'Ingen fil valgt';$('#assignmentRemoveFile').hidden=!draft.file};paintFile();
 $('#assignmentComment').oninput=e=>{draft.comment=e.target.value;invalidate();queueAssignmentComment(d.id,draft)};$('#assignmentComment').onblur=()=>{clearTimeout(draft.timer);saveAssignmentDraft(d.id,draft,{comment:draft.comment}).catch(e=>error(e.message))};
 if(d.can_upload){$('#assignmentChooseFile').onclick=()=>$('#assignmentFileInput').click();$('#assignmentFileInput').onchange=e=>{const f=e.target.files[0];e.target.value='';if(!f)return;if(f.size>25000000){error('Vælg en fil på højst 25 MB.');return}draft.file=f;invalidate();paintFile();error('');
 draft.filePromise=(async()=>{const data=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]);reader.onerror=()=>reject(Error('Filen kunne ikke læses.'));reader.readAsDataURL(f)});const saved=await saveAssignmentDraft(d.id,draft,{file:{name:f.name,data}});if(draft.file===f)draft.file=saved.file;if(isCurrent())$('#assignmentDraftStatus').textContent='Fil og kladde gemt på denne Mac'})();draft.filePromise.catch(e=>error('Filen er ikke gemt: '+e.message))};$('#assignmentRemoveFile').onclick=()=>{draft.file=null;invalidate();paintFile();draft.filePromise=(draft.filePromise||Promise.resolve()).catch(()=>{}).then(()=>saveAssignmentDraft(d.id,draft,{file:null}));draft.filePromise.catch(e=>error(e.message))}}
 const setSending=busy=>{draft.sending=busy;if(!isCurrent()||!$('#assignmentForm'))return;for(const el of $('#assignmentForm').querySelectorAll('input,textarea,button'))el.disabled=busy};
 const applyReceipt=r=>{
  draft.review=r;
  if(r.status==='outdated'){draft.review=null;if(isCurrent()){$('#assignmentReviewArea').innerHTML='';error(r.message)}return}
  if(r.status==='retry_ready'){draft.review=null;if(isCurrent()){$('#assignmentReviewArea').innerHTML='';error(draft.file?'Gennemse filen og kommentaren igen, før du sender.':'Vælg en fil eller skriv en kommentar, og gennemse afleveringen igen.')}return}
  if(r.status==='confirmed'){
   draft.comment='';draft.file=null;draft.review=null;clearTimeout(draft.timer);try{localStorage.removeItem('lectio-assignment-comment:'+d.id);localStorage.removeItem('lectio-assignment-comment:'+d.id+':pending')}catch{};if(r.detail&&isCurrent())assignmentDetail=r.detail;
   if(assignmentData){const row=assignmentData.items.find(x=>x.id===d.id),student=r.detail?.students[0];if(row&&student){row.status=student.status;row.status_kind=assignmentStatusFromDetail(student.status)}}
   if(page==='assignments'&&assignmentDetail?.id===d.id)assignments();toast('Lectio har bekræftet dit indlæg.');return;
  }
  paintReview(r);
 };
 const paintReview=r=>{
  if(!isCurrent())return;const area=$('#assignmentReviewArea');if(!area)return;
  const uncertain=r.status!=='prepared';area.innerHTML=`<div class="assignment-review"><h4>${uncertain?'Kontrollér afleveringen':'Klar til aflevering'}</h4><strong>${esc(r.title)}</strong>${r.filename?`<p>${esc(r.filename)} · ${(r.size/1000000).toLocaleString('da-DK',{maximumFractionDigits:1})} MB</p>`:''}${r.comment?`<p class="readtext">${esc(r.comment)}</p>`:''}${uncertain?`<p>${esc(r.message||'Afsendelsen er ikke bekræftet. Kontrollér status, før du prøver igen.')}</p><button type="button" class="btn" id="assignmentCheckReceipt">Kontrollér i Lectio</button>${r.checked_at?'<button type="button" class="btn text" id="assignmentRetry">Forbered nyt forsøg</button>':''}`:`<p>Sendes til denne opgave på din Lectio-profil.</p><button type="button" class="btn primary" id="assignmentSubmit">${r.filename?'Aflevér i Lectio':'Send kommentar i Lectio'}</button>`}</div>`;
  if($('#assignmentRetry'))$('#assignmentRetry').onclick=async()=>{setSending(true);try{const result=await api('lectio-assignment-retry',{token:r.token});setSending(false);applyReceipt(result)}catch(e){setSending(false);error(e.message)}};
  const button=$('#assignmentSubmit')||$('#assignmentCheckReceipt');button.onclick=async()=>{setSending(true);error('');try{const result=await api(uncertain?'lectio-assignment-receipt':'lectio-assignment-submit',{token:r.token});setSending(false);applyReceipt(result)}catch(e){setSending(false);error(e.message);r.status='uncertain';r.message='Forbindelsen blev afbrudt. Kontrollér, om Lectio modtog indlægget.';paintReview(r)}};
 };
 $('#assignmentForm').onsubmit=async e=>{
  e.preventDefault();if(draft.sending)return;
  if(draft.review&&draft.review.status!=='prepared'){paintReview(draft.review);return}
  setSending(true);error('');try{
   clearTimeout(draft.timer);await (draft.filePromise||Promise.resolve());await saveAssignmentDraft(d.id,draft,{comment:draft.comment});let file=null;if(draft.file&&!draft.file.id){const data=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]);reader.onerror=()=>reject(Error('Filen kunne ikke læses.'));reader.readAsDataURL(draft.file)});file={name:draft.file.name,data}}
   const r=await api('lectio-assignment-prepare',{id:d.id,comment:draft.comment,file,...(draft.file?.id?{draft_file_id:draft.file.id}:{})});setSending(false);draft.review=r;paintReview(r);
  }catch(e){setSending(false);error(e.message)}
 };
 if(draft.review)paintReview(draft.review);if(draft.sending)setSending(true);
}
function assignmentStatusFromDetail(status){return /ikke aflev|mangler/i.test(status||'')?'missing':/afleveret|^aflev\./i.test(status||'')?'submitted':'waiting'}


// Fravær og beskeder hentes separat; følsomme oplysninger indgår aldrig i AI-køen.
let absenceData=pageMemory.load('absence'), messageData=pageMemory.load('messages'), messageFolder='-70', serviceBusy=false, serviceError='', serviceFetched=0;
let absenceFilters={start:'',end:'',expanded:false},absencePeriodDraft=null,absenceSort='week',absenceDescending=false;
let messageListFilters={query:'',sort:'',show_deleted:false},messageSearchDraft='',messageSelection=new Set(),messageListBusy=false;
const serviceRequests={}, serviceErrors={}, serviceTimes={};
function serviceRequestBody(target){return target==='messages'?{folder:messageFolder,...messageListFilters}:{...absenceFilters}}
// Only the page as it first opens is remembered, not a search or another folder.
const serviceFirstRequest={};
async function loadService({entering=false}={}){
 const target=page;
 if(!['absence','messages'].includes(target)||serviceRequests[target]||target==='messages'&&messageListBusy){if(entering)render();return}
 const body=serviceRequestBody(target);let signature=JSON.stringify(body);
 serviceFirstRequest[target]??=signature;
 serviceRequests[target]=true;serviceErrors[target]='';render();
 try{
  const result=await api('lectio-'+target,body);
  if(signature===JSON.stringify(serviceRequestBody(target))){
   if(target==='absence'){absenceData=result;if(result.filters)absenceFilters={...absenceFilters,...result.filters};signature=JSON.stringify(serviceRequestBody(target))}
   else{messageData=result;const visibleIds=new Set((result.threads||[]).map(thread=>String(thread.id)));messageSelection=new Set([...messageSelection].filter(id=>visibleIds.has(id)))}
   if(JSON.stringify(body)===serviceFirstRequest[target]&&!result.error)pageMemory.save(target,result);
  }
  serviceTimes[target]=Date.now();
 }catch(e){serviceErrors[target]=e.message;serviceTimes[target]=Date.now()}
 finally{serviceRequests[target]=false;if(page===target){render();if(signature!==JSON.stringify(serviceRequestBody(target)))loadService()}await refresh()}
}

function serviceToolbar(){serviceBusy=!!serviceRequests[page];serviceError=serviceErrors[page]||'';return `<div class="actions" style="margin-bottom:20px"><button class="btn primary" id="serviceRefresh" ${serviceBusy?'disabled':''}>${serviceBusy?'Henter fra Lectio …':'Opdatér fra Lectio'}</button></div>${serviceError?`<p class="notice">${esc(serviceError)}</p>`:''}`}
function bindService(){
 $('#serviceRefresh').onclick=loadService;
}
let absenceTab='reasons';
function absencePeriodControls(){
 const values=absencePeriodDraft||absenceFilters,busy=!!serviceRequests.absence;
 const sorts=[['week','Uge'],['percent','Fravær'],['registered','Registreret'],['activity','Aktivitet']];
 // One panel: the period on the left, sorting next to it and the Lectio refresh on the right.
 return `<div class="absence-toolbar"><form id="absencePeriodForm" class="absence-period-controls"><div class="absence-field"><label for="absenceStart">Fra</label><input type="date" id="absenceStart" value="${esc(values.start||'')}"></div><div class="absence-field"><label for="absenceEnd">Til</label><input type="date" id="absenceEnd" value="${esc(values.end||'')}"></div><label class="absence-check"><input type="checkbox" id="absenceExpanded" ${values.expanded?'checked':''}>Udvid oversigten</label><button class="btn" ${busy?'disabled':''}>Vis periode</button></form><div class="absence-sort"><div class="absence-field"><label for="absenceSort">Sortér</label><select id="absenceSort">${sorts.map(([value,label])=>`<option value="${value}" ${absenceSort===value?'selected':''}>${label}</option>`).join('')}</select></div><button type="button" class="btn absence-direction" id="absenceSortDirection" aria-label="Sorteringsretning">${absenceDescending?'Faldende':'Stigende'}</button></div><button class="btn primary absence-refresh" id="serviceRefresh" ${busy?'disabled':''}>${ico('refresh')}${busy?'Henter fra Lectio …':'Opdatér fra Lectio'}</button></div>${serviceErrors.absence?`<p class="notice">${esc(serviceErrors.absence)}</p>`:''}`;
}
function bindAbsencePeriodControls(){
 const values=()=>({start:$('#absenceStart').value,end:$('#absenceEnd').value,expanded:$('#absenceExpanded').checked});
 for(const id of ['#absenceStart','#absenceEnd','#absenceExpanded'])$(id).oninput=()=>{absencePeriodDraft=values()};
 $('#absencePeriodForm').onsubmit=event=>{event.preventDefault();const next=values();if(next.start&&next.end&&next.start>next.end){toast('Startdatoen skal ligge før slutdatoen.');return}absenceFilters=next;absencePeriodDraft=null;loadService()};
 $('#absenceSort').onchange=event=>{absenceSort=event.target.value;absence()};$('#absenceSortDirection').onclick=()=>{absenceDescending=!absenceDescending;absence()};
}
function sortAbsenceEntries(entries){
 const key=typeof absenceSort==='string'?absenceSort:'week',direction=typeof absenceDescending!=='undefined'&&absenceDescending?-1:1;
 const value=entry=>{const text=String(entry[key]||'');if(key==='percent'){const number=text.match(/-?\d+(?:[.,]\d+)?/);return number?Number(number[0].replace(',','.')):-1}if(key==='registered'){const date=text.match(/(\d{2})[.\/-](\d{2})[.\/-](\d{4})/);if(date)return date[3]+date[2]+date[1]+text.slice(date.index+date[0].length)}return text};
 return [...entries].sort((a,b)=>{const first=value(a),second=value(b);return direction*(typeof first==='number'?first-second:String(first).localeCompare(String(second),'da',{numeric:true,sensitivity:'base'}))});
}
const absenceEditIcon='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 4 5 5M4 20l4-1L20 7a2 2 0 0 0-4-4L4 15z"/></svg>';
function absenceRow(e,compact=false){
 const missing=/mangler/i.test(e.reason||'');
 const title=e.activity||e.title.split('\n').slice(0,2).join(' · ');
 const percent=(e.percent||'').replace(/^Fravær\s*/i,'');
 const reason=(e.reason||'Ingen årsag').replace(/^\(|\)$/g,'');
 return `<tr class="${missing?'needs-reason':''}"><td class="week-cell">${esc(e.week)}</td><td class="activity-cell"><button class="activity-link" data-reason="${esc(e.id)}" title="${esc(e.title)}">${esc(title)}</button></td><td><span class="absence-pill">${esc(percent||'—')}</span></td>${compact?'':`<td class="registered-cell">${esc(e.registered||'—')}</td>`}<td class="note-cell">${esc(e.note||'—')}</td>${compact?'':`<td class="note-cell"><span class="absence-pill ${missing?'missing':'recorded'}">${esc(reason)}</span></td>`}<td><button class="absence-edit" data-reason="${esc(e.id)}" aria-label="Redigér årsag: ${esc(title)}">${absenceEditIcon}</button></td></tr>`;
}
function absence(){
 const a=absenceData;
 if(!a){$('#content').innerHTML=serviceToolbar()+empty('calendar','Dit fravær fra Lectio',serviceBusy?'Henter dine registreringer …':'Tryk Opdatér fra Lectio.');bindService();return}
 const unavailable=!!a.reasons_error&&!a.entries_cached_at;
 const total=a.subjects.find(s=>s.subject.trim().toLowerCase()==='samlet');
 const missing=a.entries.filter(e=>/mangler/i.test(e.reason||''));
 const entries=sortAbsenceEntries(a.entries.filter(matches)),needs=sortAbsenceEntries(missing.filter(matches));
 const summary=`<div class="absence-summary"><section class="absence-metric"><span class="metric-label">Almindeligt fravær</span><span class="metric-symbol">${ico('calendar')}</span><strong>${esc(total?.percent||'—')}</strong></section><section class="absence-metric mint"><span class="metric-label">Skriftligt fravær</span><span class="metric-symbol">${ico('file')}</span><strong>${esc(total?.written_percent||'—')}</strong></section><section class="absence-metric amber"><span class="metric-label">Mangler en årsag</span><span class="metric-symbol">${absenceEditIcon}</span><strong>${unavailable?'—':missing.length}</strong><small>${unavailable?'Årsager kunne ikke hentes':(missing.length===1?'registrering mangler':'registreringer mangler')+' en fraværsårsag'}</small></section></div>`;
 const missingPanel=`<section class="panel absence-panel"><div class="panelhead"><div><h2>Manglende fraværsårsager</h2><p>Vælg en aktivitet eller blyanten for at tilføje en årsag.</p></div><span class="absence-pill missing">${missing.length} mangler</span></div>${needs.length?`<div class="absence-scroll"><table class="absence-table"><thead><tr><th>Uge</th><th>Aktivitet</th><th>Fravær</th><th>Bemærkning</th><th><span class="sr-only">Redigér</span></th></tr></thead><tbody>${needs.map(e=>absenceRow(e,true)).join('')}</tbody></table></div>`:empty('check',missing.length?'Ingen søgeresultater':'Alle årsager er udfyldt',missing.length?'Prøv en anden søgning.':'Der mangler ingen fraværsårsager i Lectio.')}</section>`;
 const records=`<section class="panel absence-panel"><div class="panelhead"><div><h2>Fraværsregistreringer</h2><p>Dine registrerede aktiviteter og årsager.</p></div><span class="badge">${entries.length} registreringer</span></div><div class="absence-scroll"><table class="absence-table"><thead><tr><th>Uge</th><th>Aktivitet</th><th>Fravær</th><th>Registreret</th><th>Bemærkning</th><th>Fraværsårsag / kommentar</th><th><span class="sr-only">Redigér</span></th></tr></thead><tbody>${entries.map(e=>absenceRow(e)).join('')}</tbody></table></div>${!entries.length?empty('calendar','Ingen registreringer','Ingen fraværsregistreringer matcher visningen.'):''}</section>`;
 const overview=`<section class="panel absence-panel"><div class="panelhead"><div><h2>Fravær pr. fag</h2><p>Periode: ${esc(a.period)}</p></div></div><div class="absence-scroll"><table class="absence-table"><thead><tr><th>Hold</th><th>Moduler i perioden</th><th>Opgjort fravær</th><th>Elevtid i perioden</th><th>Opgjort skriftligt</th></tr></thead><tbody>${a.subjects.filter(matches).map(s=>`<tr title="${esc(s.details)}"><td><strong>${esc(s.subject)}</strong></td><td>${esc(s.modules||'—')}</td><td><span class="absence-pill">${esc(s.percent||'—')}</span></td><td>${esc(s.written_time||'—')}</td><td><span class="absence-pill recorded">${esc(s.written_percent||'—')}</span></td></tr>`).join('')}</tbody></table></div><p class="absence-footnote">Moduler og elevtid gælder den valgte periode.</p></section><p class="absence-footnote">${esc(a.warnings)}</p>`;
 $('#content').innerHTML=`<div class="absence-tabs" role="group" aria-label="Fraværsvisning"><button data-absence-tab="overview" class="${absenceTab==='overview'?'selected':''}" aria-pressed="${absenceTab==='overview'}">Oversigt</button><button data-absence-tab="reasons" class="${absenceTab==='reasons'?'selected':''}" aria-pressed="${absenceTab==='reasons'}">Fraværsårsager</button></div>${summary}${absencePeriodControls()}${a.reasons_error?`<p class="notice" role="status">${esc(a.reasons_error)}${a.entries_cached_at?' Viser senest hentede registreringer fra '+esc(new Date(a.entries_cached_at).toLocaleString('da-DK')): ' Fraværsprocenterne er hentet. Se dem under Oversigt.'}</p>`:''}${absenceTab==='reasons'?(unavailable?empty('calendar','Registreringer er midlertidigt utilgængelige','Lectio kunne ikke levere listen. Tryk Opdatér fra Lectio for at prøve igen.'):missingPanel+records):overview}<div class="absence-meta"><span>Farverne skelner mellem typer og udfyldte / manglende årsager.</span></div>`;
 bindService();bindAbsencePeriodControls();document.querySelectorAll('[data-reason]').forEach(b=>b.onclick=()=>openReason(b.dataset.reason));document.querySelectorAll('[data-absence-tab]').forEach(b=>b.onclick=()=>{absenceTab=b.dataset.absenceTab;absence()});
}

async function openReason(id){
 const request=++reasonOpenSequence,sourcePage=page,generation=dialogSequence;
 try{const f=await api('lectio-absence-open',{id});if(request!==reasonOpenSequence||page!==sourcePage||dialogSequence!==generation)return;
 // What was written when the save failed is in the form again: it says "Luk og åbn årsagen igen", and the comment was gone.
 const kept=openReason.kept?.get(id);if(kept){f.note=kept.note;if(f.choices.some(o=>o.value===kept.reason))f.choices.forEach(o=>{o.selected=o.value===kept.reason})}
 showDialog('Fraværsårsag',`<p class="readtext">${esc(f.title)}</p><form id="reasonForm" class="service-form"><label>Årsag<select id="reasonChoice">${f.choices.map(o=>`<option value="${esc(o.value)}" ${o.selected?'selected':''}>${esc(o.title||'Ingen årsag')}</option>`).join('')}</select></label><label>Kommentar<textarea id="reasonNote" rows="4">${esc(f.note)}</textarea></label><p class="small muted">Gem ændrer årsagen på din rigtige Lectio-profil.</p><p id="reasonError" class="notice" hidden></p><button class="btn primary" id="reasonSave">Gem i Lectio</button></form>`);
 const reasonGeneration=dialogSequence;
 $('#reasonForm').onsubmit=async e=>{e.preventDefault();const button=$('#reasonSave'),written={reason:$('#reasonChoice').value,note:$('#reasonNote').value};button.disabled=true;try{absenceData=await api('lectio-absence-save',{token:f.token,...written});openReason.kept?.delete(id);if(dialogSequence===reasonGeneration&&$('#detail').open)$('#detail').close();if(page==='absence')render();toast('Fraværsårsagen er gemt og kontrolleret i Lectio.')}catch(err){(openReason.kept||=new Map()).set(id,written);if(dialogSequence!==reasonGeneration||!$('#detail').open){toast('Fraværsårsagen blev ikke gemt i Lectio: '+err.message);return}$('#reasonError').hidden=false;$('#reasonError').textContent=err.message;button.textContent='Luk og åbn årsagen igen'}};
 }catch(e){toast(e.message)}
}
// Lectio dates are "14:28" today, "fr 30/10" for the last seven days and "22/10-2026" before that.
// The seven days reach into last week: "Denne uge" is the calendar week, from Monday.
function messageGroup(date,now=new Date()){
 const d=String(date||'').trim();if(/^\d{1,2}[:.]\d{2}$/.test(d))return 'I dag';
 if(!/^(ma|ti|on|to|fr|lø|sø)(?=[\s.,]|$)/i.test(d))return 'Ældre';
 const at=d.match(/(\d{1,2})\/(\d{1,2})/);if(!at)return 'Denne uge';
 const monday=new Date(now.getFullYear(),now.getMonth(),now.getDate()-(now.getDay()+6)%7),day=new Date(now.getFullYear(),at[2]-1,+at[1]);
 if(day>now)day.setFullYear(day.getFullYear()-1);
 return day>=monday?'Denne uge':'Sidste uge';
}
function messageSender(sender){const match=String(sender||'').match(/^(.*?)\s*\(([^)]+)\)\s*$/);return match?[match[1],match[2]]:[String(sender||''),'']}
function messageInitials(name){const parts=String(name||'').trim().split(/\s+/).filter(Boolean);return ((parts[0]?.[0]||'?')+(parts.length>1?parts.at(-1)[0]:'')).toUpperCase()}
function messageHue(name){let hue=0;for(const char of String(name||''))hue=(hue*31+char.charCodeAt(0))%360;return hue}
// Profile photos come from the person's Lectio contact card; initials stand in until (or unless) one exists.
// '' = being asked, or Lectio has no photo. Anyone the app could not get (Lectio busy or away) is asked again later,
// with longer and longer pauses: before, one failed answer left initials for the rest of the session. After four more
// tries (about four minutes) the person keeps initials for the session, as before: some cards Lectio never shows.
const messagePhotos=new Map(),messagePhotoRetry=new Map(),MESSAGE_PHOTO=/^data:image\/(?:jpeg|png);base64,/,MESSAGE_PHOTO_TRIES=4;let messagePhotoTimer=0;
// Lectio writes "11-11-2026 08:57:18"; the thread shows "I dag 08:57" or "4. nov. 2026, 08:57".
function messageTime(sent,now=new Date()){const m=String(sent||'').match(/^(\d{1,2})-(\d{1,2})-(\d{4})\s+(\d{1,2}):(\d{2})/);if(!m)return String(sent||'');const date=new Date(+m[3],m[2]-1,+m[1]),clock=m[4].padStart(2,'0')+':'+m[5],days=Math.round((new Date(now.getFullYear(),now.getMonth(),now.getDate())-date)/864e5);if(days===0)return 'I dag '+clock;if(days===1)return 'I går '+clock;return `${+m[1]}. ${['jan.','feb.','mar.','apr.','maj','jun.','jul.','aug.','sep.','okt.','nov.','dec.'][m[2]-1]}${+m[3]===now.getFullYear()?'':' '+m[3]}, ${clock}`}
function messagePersonName(name){return String(name||'').replace(/\s+/g,' ').trim()}
function messageAvatar(name,id=''){const key=messagePersonName(name),src=messagePhotos.get(key);return `<span class="mail-avatar${src?' has-photo':''}" data-person="${esc(key)}"${id?` data-person-id="${esc(id)}"`:''} style="--hue:${messageHue(messageSender(key)[0])}" aria-hidden="true">${src?`<img src="${esc(src)}" alt="">`:esc(messageInitials(messageSender(key)[0]))}</span>`}
function paintMessagePhotos(){document.querySelectorAll('.mail-avatar[data-person]').forEach(avatar=>{const src=messagePhotos.get(avatar.dataset.person);if(src&&avatar.querySelector('img')?.getAttribute('src')!==src){avatar.classList.add('has-photo');avatar.innerHTML=`<img src="${esc(src)}" alt="">`}})}
// Avatars marked data-lazy (Elever/Lærere) are asked for only when scrolled into view.
async function loadMessagePhotos(){
 const wanted=new Map();document.querySelectorAll('.mail-avatar[data-person]:not([data-lazy])').forEach(avatar=>{const name=avatar.dataset.person;if(name&&!messagePhotos.has(name))wanted.set(name,avatar.dataset.personId||wanted.get(name)||'')});
 return requestMessagePhotos(wanted);
}
// First what the app already has on disk: it comes at once, also while Lectio is busy or away. Then the rest from Lectio.
async function requestMessagePhotos(wanted){
 for(const name of [...wanted.keys()])if(messagePhotoRetry.get(name)?.at>Date.now())wanted.delete(name);
 if(!wanted.size)return;
 // At most 40 at a time (the app reads 60 per request, the rest went unanswered): the others follow.
 if(wanted.size>40){const rest=new Map([...wanted].slice(40));await requestMessagePhotos(new Map([...wanted].slice(0,40)));return requestMessagePhotos(rest)}
 for(const name of wanted.keys())if(!messagePhotos.get(name))messagePhotos.set(name,'');
 const settled=new Set(),ask=(people,fetch)=>api('lectio-message-photos',{people:[...people].map(([name,id])=>({name,id})),...(fetch?{fetch:true}:{})},fetch?120000:30000);
 const keep=result=>{for(const [name,src] of Object.entries(result.photos||{}))if(MESSAGE_PHOTO.test(src)){messagePhotos.set(messagePersonName(name),src);settled.add(messagePersonName(name))}for(const name of result.missing||[])settled.add(messagePersonName(name))};
 try{
  const quick=await ask(wanted,false);keep(quick);paintMessagePhotos();
  const pending=new Map((quick.pending||[]).map(person=>[messagePersonName(person.name),String(person.id||'')]).filter(([name])=>wanted.has(name)));
  for(const name of pending.keys())settled.delete(name);  // A photo past its week shows while it is fetched again.
  if(pending.size)keep(await ask(pending,true));
 }catch(e){}
 for(const [name,id] of wanted){
  if(settled.has(name)||messagePhotos.get(name)){messagePhotoRetry.delete(name);continue}
  const tries=(messagePhotoRetry.get(name)?.tries||0)+1;
  if(tries>MESSAGE_PHOTO_TRIES){messagePhotos.set(name,'');messagePhotoRetry.delete(name);continue}
  messagePhotos.delete(name);messagePhotoRetry.set(name,{id,tries,at:Date.now()+15000*2**(tries-1)});
 }
 paintMessagePhotos();scheduleMessagePhotoRetry();
}
// Asks again for those still showing initials when their pause is over. In Elever/Lærere (photos load lazily) only
// the cards on screen: every card of the school is on the page there.
function scheduleMessagePhotoRetry(){
 clearTimeout(messagePhotoTimer);const now=Date.now(),next=Math.min(...[...messagePhotoRetry.values()].map(retry=>retry.at).filter(at=>at>now));
 if(next===Infinity)return;
 const seen=avatar=>{if(!avatar.hasAttribute('data-lazy'))return true;const box=avatar.getBoundingClientRect();return box.bottom>-300&&box.top<innerHeight+300};
 messagePhotoTimer=setTimeout(()=>{const shown=new Set([...document.querySelectorAll('.mail-avatar[data-person]')].filter(seen).map(avatar=>avatar.dataset.person)),due=new Map();for(const [name,retry] of messagePhotoRetry)if(retry.at<=Date.now()&&shown.has(name)&&!messagePhotos.has(name))due.set(name,retry.id);requestMessagePhotos(due);scheduleMessagePhotoRetry()},next-now+50);
}
// Hovering a person's photo (or a card in Elever/Lærere) shows it very large. Lectio only has 180×240,
// so the app enlarges it 4× on this Mac with noise reduction and sharpening; the small photo shows until then.
// It opens after a short pause, growing out of the person, stays on one side of the window, and while it is open
// moving to the next person just swaps the picture (no new animation, no jump to the other side).
// The enlarged photo is asked for a little before the picture opens, so it is usually sharp from the start.
const PHOTO_ZOOM_DELAY=320,PHOTO_ZOOM_WARM=110,PHOTO_ZOOM_GRACE=180;
const messageLargePhotos=new Map();let photoZoomTarget=null,photoZoomTimer=0,photoZoomWarm=0,photoZoomClose=0,photoZoomSide='';
function hidePhotoZoom(){clearTimeout(photoZoomTimer);clearTimeout(photoZoomWarm);clearTimeout(photoZoomClose);photoZoomTarget=null;photoZoomSide='';const card=document.querySelector('.photo-zoom:not(.is-leaving)');if(!card)return;card.classList.add('is-leaving');setTimeout(()=>card.remove(),220)}
function placePhotoZoom(card,target){
 const height=Math.min(innerHeight-48,400),width=Math.min(Math.round(height*.8),innerWidth-48),box=target.getBoundingClientRect(),center=box.left+box.width/2;
 // The side is chosen when the zoom opens and kept; it only moves if the person would end up hidden behind it.
 const covers=side=>side==='right'?box.right+20+width>innerWidth-24:box.left-20-width<24;
 if(!photoZoomSide)photoZoomSide=center<innerWidth*.55?'right':'left';
 if(covers(photoZoomSide)&&!covers(photoZoomSide==='right'?'left':'right'))photoZoomSide=photoZoomSide==='right'?'left':'right';
 // Kept beside the person, vertically, so the eye does not have to travel; moves glide (see CSS).
 const top=Math.max(16,Math.min(Math.round(box.top+box.height/2-height/2),innerHeight-height-16));
 card.style.height=height+'px';card.style.width=width+'px';card.style.top=top+'px';
 card.style.left=(photoZoomSide==='right'?Math.min(box.right+20,innerWidth-24-width):Math.max(24,box.left-20-width))+'px';
 // It grows out of (and shrinks back into) the person it belongs to.
 card.style.transformOrigin=`${photoZoomSide==='right'?'0%':'100%'} ${Math.max(0,Math.min(height,Math.round(box.top+box.height/2-top)))}px`;
}
function loadLargePhoto(name,id){
 if(!name||!messagePhotos.get(name)||messageLargePhotos.has(name))return;
 messageLargePhotos.set(name,'');
 api('lectio-message-photo-large',{person:{name,id:id||''}},60000).then(result=>{
  if(!/^data:image\/jpeg;base64,/.test(result.photo||'')){messageLargePhotos.delete(name);return}
  messageLargePhotos.set(name,result.photo);if(messageLargePhotos.size>60)messageLargePhotos.delete(messageLargePhotos.keys().next().value);
  const layer=[...document.querySelectorAll('.photo-zoom .photo-zoom-layer')].find(item=>item.dataset.person===name);if(!layer||layer.querySelector('.photo-zoom-large'))return;
  const image=new Image();image.className='photo-zoom-large';image.alt='';image.onload=()=>{if(!layer.isConnected)return;layer.insertBefore(image,layer.querySelector('figcaption'));requestAnimationFrame(()=>image.classList.add('is-ready'))};image.src=result.photo;
 }).catch(()=>messageLargePhotos.delete(name));
}
function zoomAvatar(target){return target.matches('.mail-avatar')?target:target.querySelector('.mail-avatar')}
function fillPhotoZoom(card,target){
 const avatar=zoomAvatar(target),name=avatar?.dataset.person,small=name&&messagePhotos.get(name);if(!small)return false;
 const[person,team]=messageSender(name),large=messageLargePhotos.get(name);
 if(card.dataset.person===name){placePhotoZoom(card,target);return true}
 card.dataset.person=name;
 // A new layer fades in over the previous person, which is removed once it is covered.
 const layer=document.createElement('div');layer.className='photo-zoom-layer';layer.dataset.person=name;
 layer.innerHTML=`<img class="photo-zoom-small" src="${esc(small)}" alt="">${large?`<img class="photo-zoom-large is-ready" src="${esc(large)}" alt="">`:''}<figcaption><strong>${esc(person)}</strong>${team?`<span>${esc(team)}</span>`:''}</figcaption>`;
 const old=[...card.querySelectorAll('.photo-zoom-layer')];card.append(layer);
 requestAnimationFrame(()=>{layer.classList.add('is-in');setTimeout(()=>old.forEach(item=>item.remove()),260)});
 placePhotoZoom(card,target);
 loadLargePhoto(name,avatar.dataset.personId);
 return true;
}
function showPhotoZoom(target){
 if(photoZoomTarget!==target||!target.isConnected)return;
 hideMessagePreview();
 let card=document.querySelector('.photo-zoom:not(.is-leaving)');const fresh=!card;
 if(fresh){card=document.createElement('figure');card.className='photo-zoom';card.setAttribute('aria-hidden','true')}
 if(fresh){card.classList.add('is-placing');document.body.append(card)}
 if(!fillPhotoZoom(card,target)){card.remove();return}
 if(fresh)requestAnimationFrame(()=>card.classList.remove('is-placing'));
}
addEventListener('mouseover',event=>{
 const found=event.target.closest?.('.person-card, .mail-avatar.has-photo'),target=found&&zoomAvatar(found)?.classList.contains('has-photo')?found:null;
 if(target===photoZoomTarget){clearTimeout(photoZoomClose);return}
 const open=document.querySelector('.photo-zoom:not(.is-leaving)');
 if(!target){
  // A short grace, so crossing the gap between two cards does not close and reopen the picture.
  clearTimeout(photoZoomTimer);clearTimeout(photoZoomWarm);if(open){clearTimeout(photoZoomClose);photoZoomClose=setTimeout(hidePhotoZoom,PHOTO_ZOOM_GRACE)}else photoZoomTarget=null;return}
 clearTimeout(photoZoomTimer);clearTimeout(photoZoomClose);photoZoomTarget=target;
 if(open)showPhotoZoom(target);else{
  photoZoomTimer=setTimeout(()=>showPhotoZoom(target),PHOTO_ZOOM_DELAY);
  clearTimeout(photoZoomWarm);photoZoomWarm=setTimeout(()=>{const avatar=zoomAvatar(target);if(photoZoomTarget===target&&avatar)loadLargePhoto(avatar.dataset.person,avatar.dataset.personId)},PHOTO_ZOOM_WARM)}
});
addEventListener('scroll',()=>{if(photoZoomTarget)hidePhotoZoom()},{capture:true,passive:true});addEventListener('mousedown',hidePhotoZoom,true);
// Hovering a thread shows its newest message. Elev chose this for unread threads too: Lectio then marks the thread read, as opening it would.
const messagePreviews=new Map();let messagePreviewTimer=0,messagePreviewFor='';
function hideMessagePreview(){clearTimeout(messagePreviewTimer);messagePreviewFor='';document.querySelector('.message-preview-card')?.remove()}
function placeMessagePreview(card,row){const box=row.getBoundingClientRect(),width=Math.min(420,innerWidth-24);card.style.width=width+'px';const left=Math.max(12,Math.min(box.left+64,innerWidth-width-12));card.style.left=left+'px';const below=box.bottom+6,height=card.offsetHeight;card.style.top=(below+height>innerHeight-12&&box.top-6-height>12?box.top-6-height:Math.min(below,innerHeight-height-12))+'px'}
function showMessagePreview(row,thread,preview,failure=''){
 if(messagePreviewFor!==thread.id||!row.isConnected||document.querySelector('.photo-zoom'))return;
 document.querySelector('.message-preview-card')?.remove();
 const card=document.createElement('div');card.className='message-preview-card';card.setAttribute('role','tooltip');
 const[name]=messageSender(preview?.sender||thread.sender);
 card.innerHTML=preview?`<header>${messageAvatar(preview.sender||thread.sender,preview.sender_id)}<span><strong>${esc(name)}</strong><small>${esc(messageTime(preview.sent))}${preview.count>1?` · ${preview.count} beskeder i tråden`:''}</small></span></header><p class="message-preview-subject">${esc(thread.title||'(Intet emne)')}</p><div class="message-preview-text">${esc(preview.text||'(Ingen tekst)')}</div>${preview.files?`<p class="message-preview-files">${ico('file')}${preview.files} vedhæftet fil${preview.files>1?'er':''}</p>`:''}`:failure?`<p class="message-preview-note">${esc(failure)}</p>`:`<p class="message-preview-note message-preview-loading">Henter beskeden …</p>`;
 document.body.append(card);placeMessagePreview(card,row);if(preview)loadMessagePhotos();
}
function bindMessagePreviews(threads){
 const byId=new Map(threads.map(thread=>[String(thread.id),thread]));
 document.querySelectorAll('.mail-row[data-thread]').forEach(row=>{
  row.onmouseenter=()=>{const thread=byId.get(row.dataset.thread);if(!thread)return;hideMessagePreview();messagePreviewFor=thread.id;
   messagePreviewTimer=setTimeout(async()=>{
    const key=thread.id+'|'+thread.date,known=messagePreviews.get(key);
    if(known)return showMessagePreview(row,thread,known);
    showMessagePreview(row,thread,null);
    try{const preview=await api('lectio-message-preview',{id:thread.id},30000);messagePreviews.set(key,preview);if(messagePreviews.size>150)messagePreviews.delete(messagePreviews.keys().next().value);
     if(thread.unread){thread.unread=false;row.classList.remove('unread');row.setAttribute('aria-label',row.getAttribute('aria-label').replace(/^Ulæst: /,''));if(typeof messageReadShown==='function')messageReadShown()}
     showMessagePreview(row,thread,preview)}
    catch(failure){showMessagePreview(row,thread,null,failure.message)}
   },450)};
  row.onmouseleave=hideMessagePreview;row.addEventListener('click',hideMessagePreview);
 });
}
addEventListener('scroll',()=>{if(messagePreviewFor)hideMessagePreview()},{capture:true,passive:true});
// Elever/Lærere: every current student and teacher, alphabetical, photos loaded as they scroll into view.
let messageView='threads',peopleList=null,peopleError='',peopleFilter='all',peopleQuery='',peopleLoading=false,peopleObserver=null,peopleWanted=new Map(),peopleTimer=0;
function messageTabs(){return `<nav class="message-tabs" role="tablist" aria-label="Beskeder">${[['threads','Beskeder'],['people','Elever/Lærere']].map(([id,label])=>`<button type="button" role="tab" data-message-view="${id}" aria-selected="${messageView===id}">${label}</button>`).join('')}</nav>`}
function bindMessageTabs(){document.querySelectorAll('[data-message-view]').forEach(button=>button.onclick=()=>{if(messageView===button.dataset.messageView)return;messageView=button.dataset.messageView;hideMessagePreview();messages()})}
function peopleLetter(name){const first=String(name||'').trim().charAt(0).toLocaleUpperCase('da');return /[A-ZÆØÅ]/.test(first)?first:'#'}
function peopleMatches(person){
 if(peopleFilter==='student'&&person.role!=='student')return false;if(peopleFilter==='teacher'&&person.role!=='teacher')return false;if(peopleFilter==='mine'&&!person.mine)return false;
 const name=person.name.toLocaleLowerCase('da');return peopleQuery.toLocaleLowerCase('da').split(/\s+/).filter(Boolean).every(word=>name.includes(word));
}
async function loadPeopleList(){
 if(peopleLoading)return;peopleLoading=true;peopleError='';
 try{peopleList=(await api('lectio-message-people',{my_class:snapshot.profile.className||''},180000)).people||[]}catch(failure){peopleError=failure.message}
 finally{peopleLoading=false;if(page==='messages'&&messageView==='people')paintPeople()}
}
function askPeoplePhotos(){clearTimeout(peopleTimer);peopleTimer=setTimeout(()=>{const batch=new Map([...peopleWanted].slice(0,40));for(const name of batch.keys())peopleWanted.delete(name);requestMessagePhotos(batch).then(()=>{if(peopleWanted.size)askPeoplePhotos()})},120)}
function paintPeople(){
 const host=$('#peopleList');if(!host)return;
 if(!peopleList){host.innerHTML=peopleError?`<p class="notice">${esc(peopleError)}</p>`:'<p class="people-empty">Henter elever og lærere fra Lectio …</p>';$('#peopleLetters').innerHTML='';$('#peopleCount').textContent='';return}
 const shown=peopleList.filter(peopleMatches),groups=[];
 for(const person of shown){const letter=peopleLetter(person.display);if(groups.at(-1)?.letter!==letter)groups.push({letter,people:[]});groups.at(-1).people.push(person)}
 $('#peopleCount').textContent=shown.length.toLocaleString('da-DK')+(shown.length===1?' person':' personer');
 $('#peopleLetters').innerHTML=groups.map(group=>`<button type="button" data-people-letter="${esc(group.letter)}">${esc(group.letter)}</button>`).join('');
 host.innerHTML=groups.length?groups.map(group=>`<section class="people-group" id="people-letter-${esc(group.letter)}"><h3>${esc(group.letter)}</h3><div class="people-grid">${group.people.map(person=>`<button type="button" class="person-card${person.mine?' is-mine':''}" data-person-pick="${esc(person.id)}" aria-label="Skriv en besked til ${esc(person.display)}">${messageAvatar(person.name,person.id).replace('<span class="mail-avatar','<span data-lazy class="mail-avatar')}<span class="person-name"><strong>${esc(person.display)}</strong><small>${person.role==='teacher'?'Lærer':'Elev'}${person.group?' · '+esc(person.group):''}</small></span><span class="person-write" aria-hidden="true">${ico('mail')}</span></button>`).join('')}</div></section>`).join(''):'<p class="people-empty">Ingen matcher søgningen.</p>';
 const byId=new Map(peopleList.map(person=>[person.id,person]));
 host.querySelectorAll('[data-person-pick]').forEach(button=>button.onclick=()=>{const person=byId.get(button.dataset.personPick);if(!person)return;openMessage(undefined,{id:person.id,name:person.name,person:true})});
 $('#peopleLetters').querySelectorAll('[data-people-letter]').forEach(button=>button.onclick=()=>document.getElementById('people-letter-'+button.dataset.peopleLetter)?.scrollIntoView({behavior:'smooth',block:'start'}));
 peopleObserver?.disconnect();
 if(typeof IntersectionObserver==='function'){
  peopleObserver=new IntersectionObserver(entries=>{for(const entry of entries){if(!entry.isIntersecting)continue;const avatar=entry.target;peopleObserver.unobserve(avatar);const name=avatar.dataset.person;if(name&&!messagePhotos.has(name))peopleWanted.set(name,avatar.dataset.personId||'')}if(peopleWanted.size)askPeoplePhotos()},{rootMargin:'300px 0px'});
  host.querySelectorAll('.mail-avatar[data-lazy]').forEach(avatar=>{if(!messagePhotos.has(avatar.dataset.person))peopleObserver.observe(avatar)});
 }
}
function messagePeopleView(){
 if($('#peopleDirectory'))return;  // Background refreshes keep the list, its scroll and the search field as they are.
 $('#content').innerHTML=`${messageTabs()}<section class="panel people-panel" id="peopleDirectory"><header class="people-head"><div class="people-search">${ico('search')}<input type="search" id="peopleQuery" aria-label="Søg efter elev eller lærer" value="${esc(peopleQuery)}" autocomplete="off" spellcheck="false"></div><div class="people-filters" role="group" aria-label="Vis">${[['all','Alle'],['student','Elever'],['teacher','Lærere'],['mine','Min klasse']].map(([id,label])=>`<button type="button" data-people-filter="${id}" aria-pressed="${peopleFilter===id}">${label}</button>`).join('')}</div><span class="people-count" id="peopleCount"></span></header><nav class="people-letters" id="peopleLetters" aria-label="Spring til bogstav"></nav><div id="peopleList" class="people-list"></div></section>`;
 bindMessageTabs();
 let typing=0;$('#peopleQuery').oninput=event=>{clearTimeout(typing);typing=setTimeout(()=>{peopleQuery=event.target.value;paintPeople()},90)};
 document.querySelectorAll('[data-people-filter]').forEach(button=>button.onclick=()=>{peopleFilter=button.dataset.peopleFilter;document.querySelectorAll('[data-people-filter]').forEach(other=>other.setAttribute('aria-pressed',String(other===button)));paintPeople()});
 paintPeople();if(!peopleList&&!peopleLoading)loadPeopleList();
}
// Beskeder follows a mail list: folder on top, search and sort folded, selection only on request.
let messageSelecting=false,messageMoreOpen=false,messageMoreAbort=null;
function messages(){
 hideMessagePreview();
 if(messageView==='people')return messagePeopleView();
 const m=messageData,controls=m?.controls||{},busy=!!serviceRequests.messages||messageListBusy,active=document.activeElement,focus=active?.id,selection=focus==='messageServerQuery'?[active.selectionStart,active.selectionEnd]:null;
 const threads=(m?.threads||[]).filter(matches),selectable=!!controls.can_select;
 const selectAll=threads.length&&threads.every(thread=>messageSelection.has(String(thread.id)));
 const unreadCount=threads.filter(t=>t.unread).length,serviceErr=serviceErrors.messages||'';
 const groups=[];for(const t of threads){const g=messageGroup(t.date);if(groups.at(-1)?.title!==g)groups.push({title:g,items:[]});groups.at(-1).items.push(t)}
 const row=t=>{const[name,team]=messageSender(t.sender);return `<div class="message-list-row">${selectable&&messageSelecting?`<input class="message-row-check" type="checkbox" data-message-select="${esc(t.id)}" aria-label="Vælg ${esc(t.title)}" ${messageSelection.has(String(t.id))?'checked':''} ${busy?'disabled':''}>`:''}<button class="mail-row ${t.unread?'unread':''}" data-thread="${esc(t.id)}" ${busy?'disabled':''} aria-label="${esc((t.unread?'Ulæst: ':'')+t.sender+', '+t.title+', '+t.date)}">${messageAvatar(t.sender)}<span class="mail-text"><span class="mail-top"><strong class="mail-sender">${esc(name)}</strong>${team?`<span class="mail-team">${esc(team)}</span>`:''}<span class="mail-date">${t.flagged?'<span class="mail-flag" title="Markeret">★</span>':''}${esc(t.date)}</span></span><span class="mail-subject"><span class="mail-dot" aria-hidden="true"></span>${esc(t.title||'(Intet emne)')}</span></span></button></div>`};
 $('#content').innerHTML=`${messageTabs()}<section class="panel message-list-panel"><header class="message-head"><div class="message-head-left"><label class="message-folder"><span class="sr-only">Mappe</span><select id="messageFolder" ${busy?'disabled':''}>${(m?.folders||[{id:'-70',title:'Nyeste'}]).map(f=>`<option value="${esc(f.id)}" ${f.id===messageFolder?'selected':''}>${esc(f.title)}</option>`).join('')}</select></label>${m?`<span class="message-count ${unreadCount?'has-unread':''}">${messageUnreadText(unreadCount,threads.length)}</span>`:''}</div><div class="message-head-actions"><button type="button" class="iconbtn message-refresh ${busy?'is-busy':''}" id="serviceRefresh" ${busy?'disabled':''} aria-label="Opdatér fra Lectio" title="Opdatér fra Lectio">${ico('refresh')}</button><button class="btn primary" id="newMessage" ${busy?'disabled':''}>${ico('mail')}Ny besked</button></div></header>${serviceErr?`<p class="notice message-notice">${esc(serviceErr)}</p>`:''}<div class="message-toolbar">${controls.can_search?`<form id="messageSearchForm" class="message-server-search" role="search">${ico('search')}<input type="search" id="messageServerQuery" value="${esc(messageSearchDraft)}" placeholder="Søg i emne eller indhold" aria-label="Søg i Lectio-beskeder" ${busy?'disabled':''}></form>`:''}<span class="message-top-actions">${controls.sorts?.length||controls.can_show_deleted?`<details class="message-more" ${messageMoreOpen?'open':''}><summary class="btn">${ico('sliders')}Filtre</summary><div class="message-more-body">${controls.sorts?.length?`<label>Sortér<select id="messageListSort" ${busy?'disabled':''}>${controls.sorts.map(sort=>`<option value="${esc(sort.value)}" ${sort.value===messageListFilters.sort?'selected':''}>${esc(sort.label)}</option>`).join('')}</select></label>`:''}${controls.can_show_deleted?`<label class="message-list-checkbox"><input type="checkbox" id="messageShowDeleted" ${messageListFilters.show_deleted?'checked':''} ${busy?'disabled':''}>Vis slettede</label>`:''}</div></details>`:''}${selectable?`<button type="button" class="btn" id="messageSelectMode" aria-pressed="${messageSelecting}">${messageSelecting?'Færdig':'Vælg'}</button>`:''}${controls.can_mark_all_read&&unreadCount?`<button type="button" class="btn" id="messageMarkAllRead" ${busy?'disabled':''}>${ico('check')}Alle læst</button>`:''}</span></div>${selectable&&messageSelecting?`<div class="message-bulk-actions"><label class="message-list-checkbox"><input id="messageSelectAll" type="checkbox" ${selectAll?'checked':''} ${busy?'disabled':''}>Vælg alle viste</label><span id="messageSelectionCount">${messageSelection.size} valgt</span>${controls.bulk_actions?.length?`<label><span class="sr-only">Handling for valgte</span><select id="messageBulkAction" ${busy?'disabled':''}>${controls.bulk_actions.map(action=>`<option value="${esc(action.id)}">${esc(action.label)}</option>`).join('')}</select></label><button type="button" class="btn" id="messageBulkApply" ${busy||!messageSelection.size?'disabled':''}>Udfør for valgte</button>`:''}</div>`:''}<div id="messageListReview"></div><div class="message-groups">${m?groups.map(g=>`<section class="mail-group"><h3>${esc(g.title)}</h3>${g.items.map(row).join('')}</section>`).join('')||empty('mail','Ingen beskeder','Der er ingen beskeder i den valgte mappe, som matcher søgningen.'):empty('mail','Din beskedoversigt',busy?'Henter fra Lectio …':'Tryk på opdatér for at hente dine beskeder.')}</div>${controls.pages?.length?`<div class="message-list-pages" aria-label="Sider i beskedlisten">${controls.pages.map(item=>`<button type="button" class="btn" data-message-page="${esc(item.id)}" ${busy?'disabled':''}>${esc(item.label)}</button>`).join('')}</div>`:''}</section>`;
 bindService();bindMessageTabs();loadMessagePhotos();$('#messageFolder').onchange=e=>{messageFolder=e.target.value;messageSelection.clear();loadService()};$('#newMessage').onclick=()=>openMessage();
 document.querySelectorAll('[data-thread]').forEach(b=>b.onclick=()=>openMessage(b.dataset.thread));bindMessagePreviews(threads);
 if($('#messageSelectMode'))$('#messageSelectMode').onclick=()=>{messageSelecting=!messageSelecting;if(!messageSelecting)messageSelection.clear();messages()};
 if($('.message-more'))$('.message-more').ontoggle=e=>{messageMoreOpen=e.target.open};
 // Filtre closes on Escape and on a press outside it, as the app's other menus (13.12.2026: only Filtre closed it,
 // and it covered the first messages).
 messageMoreAbort?.abort();messageMoreAbort=new AbortController();
 const closeMore=()=>{const more=$('.message-more');if(more?.open){more.open=false;messageMoreOpen=false;return true}return false};
 document.addEventListener('pointerdown',e=>{const more=$('.message-more');if(more?.open&&!more.contains(e.target))closeMore()},{signal:messageMoreAbort.signal,capture:true});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&$('.message-more')?.open&&!$('#detail')?.open&&closeMore()){e.preventDefault();$('.message-more summary')?.focus()}},{signal:messageMoreAbort.signal});
 if($('#messageServerQuery'))$('#messageServerQuery').oninput=e=>{messageSearchDraft=e.target.value};
 if($('#messageSearchForm'))$('#messageSearchForm').onsubmit=e=>{e.preventDefault();messageListFilters.query=messageSearchDraft.trim();messageSelection.clear();loadService()};
 if($('#messageListSort'))$('#messageListSort').onchange=e=>{messageListFilters.sort=e.target.value;loadService()};
 if($('#messageShowDeleted'))$('#messageShowDeleted').onchange=e=>{messageListFilters.show_deleted=e.target.checked;messageSelection.clear();loadService()};
 const updateSelection=()=>{$('#messageSelectionCount').textContent=messageSelection.size+' valgt';if($('#messageBulkApply'))$('#messageBulkApply').disabled=busy||!messageSelection.size;$('#messageListReview').innerHTML='';if($('#messageSelectAll'))$('#messageSelectAll').checked=threads.length>0&&threads.every(thread=>messageSelection.has(String(thread.id)))};
 document.querySelectorAll('[data-message-select]').forEach(input=>input.onchange=()=>{if(input.checked)messageSelection.add(input.dataset.messageSelect);else messageSelection.delete(input.dataset.messageSelect);updateSelection()});
 if($('#messageSelectAll'))$('#messageSelectAll').onchange=e=>{for(const thread of threads)if(e.target.checked)messageSelection.add(String(thread.id));else messageSelection.delete(String(thread.id));document.querySelectorAll('[data-message-select]').forEach(input=>input.checked=messageSelection.has(input.dataset.messageSelect));updateSelection()};
 if($('#messageBulkApply'))$('#messageBulkApply').onclick=()=>{const action=controls.bulk_actions.find(action=>action.id===$('#messageBulkAction').value);if(action)runMessageListAction(action,[...messageSelection])};
 if($('#messageMarkAllRead'))$('#messageMarkAllRead').onclick=()=>runMessageListAction({id:'mark-all-read',label:'Markér alle som læst',confirmation:true},[]);
 document.querySelectorAll('[data-message-page]').forEach(button=>button.onclick=()=>runMessageListAction({id:button.dataset.messagePage,label:button.textContent},[]));
 if(focus&&$('#'+focus)&&!$('#'+focus).disabled){$('#'+focus).focus({preventScroll:true});if(selection)$('#'+focus).setSelectionRange(...selection)}
}
async function runMessageListAction(chosen,ids,confirmed=false){
 if(messageListBusy||!messageData?.list_token)return;
 const token=messageData.list_token,signature=JSON.stringify(serviceRequestBody('messages'));
 if((chosen.destructive||chosen.confirmation)&&!confirmed){
  $('#messageListReview').innerHTML=`<section class="integrated-confirm"><h3>${esc(chosen.label)}</h3><p>${ids.length?ids.length+' valgte beskedtråde':'Beskederne i den aktuelle mappe'}</p><div class="actions"><button class="btn" type="button" id="messageListCancel">Annuller</button><button class="btn primary" type="button" id="messageListConfirm">${esc(chosen.label)}</button></div></section>`;
  $('#messageListCancel').onclick=()=>$('#messageListReview').innerHTML='';$('#messageListConfirm').onclick=()=>{if(messageData?.list_token!==token||signature!==JSON.stringify(serviceRequestBody('messages')))return;runMessageListAction(chosen,ids,true)};return;
 }
 messageListBusy=true;messages();
 try{
  const result=await api('lectio-message-list-action',{token,action:chosen.id,ids},60000);
  if(signature!==JSON.stringify(serviceRequestBody('messages')))return;
  if(result.threads){messageData=result;messageSelection.clear()}else if(page==='messages'){messageListBusy=false;await loadService()}
 }catch(error){serviceErrors.messages=error.message}
 finally{messageListBusy=false;if(page==='messages')messages()}
}

// A thread that has been opened is read (Lectio marks it so): its row, the count over the list and the number on
// the schedule's message button all say so at once, without waiting for the list to be fetched again.
function markMessageRead(id){
 const thread=(messageData?.threads||[]).find(t=>String(t.id)===String(id));
 if(!thread?.unread)return false;
 thread.unread=false;
 document.querySelectorAll('.mail-row[data-thread]').forEach(row=>{if(row.dataset.thread!==String(id))return;row.classList.remove('unread');row.setAttribute('aria-label',(row.getAttribute('aria-label')||'').replace(/^Ulæst: /,''))});
 messageReadShown();
 return true;
}
function messageUnreadText(unread,total){return unread?unread+(unread===1?' ulæst':' ulæste'):total+(total===1?' besked':' beskeder')}
function messageReadShown(){
 const threads=messageData?.threads||[],unread=threads.filter(t=>t.unread).length,count=document.querySelector('.message-count');
 if(count){count.classList.toggle('has-unread',!!unread);count.textContent=messageUnreadText(unread,threads.length)}
 if(!unread)document.getElementById('messageMarkAllRead')?.remove();
 // The list kept for the next start says the same, when it is the ordinary list that is shown.
 try{if(messageData&&!messageData.error&&(!serviceFirstRequest.messages||JSON.stringify(serviceRequestBody('messages'))===serviceFirstRequest.messages))pageMemory.save('messages',messageData)}catch{}
 if(typeof paintIntegratedNavigationDot==='function')paintIntegratedNavigationDot();
}

// Recipients picked in the open editor, shown as chips at once while Lectio is told in the background.
let messageChosen=[],messagePendingRecipient=null;
async function openMessage(id,recipient=null){messageChosen=[];messagePendingRecipient=recipient;const request=++messageOpenSequence,sourcePage=page,generation=dialogSequence;
 // Shown as read the moment it is pressed, not when Lectio has answered; taken back if the message could not be opened.
 const wasUnread=id?markMessageRead(id):false;
 try{const editor=await api(id?'lectio-message-open':'lectio-message-compose',id?{id}:{});if(request!==messageOpenSequence||page!==sourcePage||dialogSequence!==generation)return;messageEditor.thread=id||'';messageEditor(editor)}catch(e){messagePendingRecipient=null;if(wasUnread){const t=(messageData?.threads||[]).find(t=>String(t.id)===String(id));if(t){t.unread=true;if(page==='messages')messages();else messageReadShown()}}toast(e.message)}}
let messagePageSequence=0;
// What the student has written in a message that is not sent yet, by thread ("new" for Ny besked): Escape, a click
// outside or the X closed the window and the text was gone (13.12.2026). It comes back when the message is opened again,
// and goes when it is sent. Kept only while the app runs, on the function itself, by the thread's own id (messageEditor.thread, set by
// openMessage): by title, the words to one teacher came up in the answer to another with the same title.
function messageEditor(f){
 const editorSequence=++messagePageSequence,messageDrafts=messageEditor.drafts||(messageEditor.drafts=new Map());
 const links=f.messages.flatMap(message=>message.links||[]);
 const linkHtml=link=>{
  const label=esc(link.title||link.label||'Vis vedhæftning eller oplysninger');
  if(link.kind==='external')return `<a class="btn text" href="${esc(safeUrl(link.url))}" target="_blank" rel="noopener noreferrer">${label}</a>`;
  return `<button type="button" class="btn text" data-message-link="${links.indexOf(link)}">${ico(link.kind==='file'?'file':'arrow')}${label}</button>`;
 };
 const attachments=f.attachments||[];
 const threadTitle=f.messages[0]?.title||'',plainTitle=title=>String(title||'').replace(/^(?:\s*(?:re|sv|fw|vs)\s*:\s*)+/i,'').trim().toLocaleLowerCase('da');
 const entry=message=>{const person=message.sender_name||message.sender,[name,team]=messageSender(person);return `<article class="message-thread-entry">${messageAvatar(person,message.sender_id)}<div class="message-entry-body"><header class="message-entry-head"><strong class="message-entry-sender">${esc(name)}</strong>${team?`<span class="mail-team">${esc(team)}</span>`:''}${message.sent?`<time title="${esc(message.sent)}">${esc(messageTime(message.sent))}</time>`:''}</header>${message.title&&plainTitle(message.title)!==plainTitle(threadTitle)?`<h3 class="message-entry-title">${esc(message.title)}</h3>`:''}<div class="readtext message-entry-text">${esc(message.text)}</div>${(message.links||[]).length?`<div class="integrated-links">${message.links.map(linkHtml).join('')}</div>`:''}</div></article>`};
 const replying=f.messages.length>0;
 showDialog(f.messages.length?(threadTitle||'Beskedtråd'):'Ny besked',`<p class="message-recipients"><span>Til</span>${esc(f.recipients||'Ingen modtager')}</p>${(f.actions||[]).length?`<div class="message-thread-actions">${f.actions.filter(action=>!(replying&&f.editable&&action.label==='Besvar')).map(action=>`<button type="button" class="btn${/slet|fjern/i.test(action.label||'')?' danger-text':''}" data-message-action="${esc(action.id)}">${esc(action.label)}</button>`).join('')}</div><div id="messageActionReview"></div>`:''}${f.messages.length?`<div class="message-thread">${f.messages.map(entry).join('')}</div>`:''}${f.editable?`${replying?`<details class="message-reply"${String(f.body||'').trim()||attachments.length?' open':''}><summary class="btn primary">${ico('mail')}Skriv et svar</summary>`:''}<form id="messageForm" class="service-form">${f.can_add?'<div class="recipient-picker"><label for="recipientSearch">Find modtager</label><div id="recipientChips" class="recipient-chips" aria-live="polite"></div><div class="recipient-search">'+ico('search')+'<input id="recipientSearch" type="search" aria-label="Find modtager: navn, lærerinitialer eller hold" autocomplete="off" spellcheck="false" role="combobox" aria-expanded="false" aria-controls="recipientResults" aria-autocomplete="list"></div><div id="recipientResults" class="recipient-results" role="listbox" aria-label="Modtagere"></div></div>':''}<label>Emne<input id="messageSubject" maxlength="100" required value="${esc(f.subject)}"></label><label>Besked<textarea id="messageBody" rows="9" maxlength="100000" required>${esc(f.body)}</textarea></label>${f.notify.length?`<label>Notifikation<select id="messageNotify">${f.notify.map(option=>`<option value="${esc(option.value)}" ${option.selected?'selected':''}>${esc(option.title)}</option>`).join('')}</select></label>`:''}${f.reply_restriction?`<label class="message-list-checkbox"><input type="checkbox" id="messageRepliesNotAllowed" ${f.reply_restriction.value?'checked':''} ${f.reply_restriction.disabled?'disabled':''}>${esc(f.reply_restriction.label||'Tillad ikke svar')}</label>`:''}${f.can_attach?'<div class="message-attachment-picker"><button type="button" class="btn" id="messageChooseAttachment">'+ico('file')+' Vedhæft fil</button><input type="file" id="messageAttachmentInput" hidden><span class="small muted">Højst 25 MB pr. fil</span></div>':''}${attachments.length?`<section class="message-compose-attachments" aria-label="Vedhæftede filer"><h4>Vedhæftede filer</h4>${attachments.map(file=>`<div><span>${ico('file')}${esc(file.title||file.name||'Vedhæftet fil')}</span>${file.remove_id?`<button type="button" class="btn text" data-message-remove-attachment="${esc(file.remove_id)}">Fjern</button>`:''}</div>`).join('')}</section>`:''}<p class="small muted">Beskeden sendes til de valgte modtagere i Lectio, når du har gennemset og bekræftet den.</p><p class="notice" id="messageError" hidden></p><button class="btn primary" id="reviewMessage">Gennemse før afsendelse</button><div id="sendReview"></div></form>${replying?'</details>':''}`:'<p class="message-no-reply">Lectio tillader ikke svar i denne tråd.</p>'}`);
 loadMessagePhotos();
 const draftKey=f.messages.length?'thread:'+(messageEditor.thread||threadTitle||f.token||''):'new',kept=messageDrafts.get(draftKey);
 if(kept){
  const subjectField=$('#messageSubject'),bodyField=$('#messageBody');let restored=false;
  if(subjectField&&!subjectField.value.trim()&&kept.subject){subjectField.value=kept.subject;restored=true}
  if(bodyField&&!bodyField.value.trim()&&kept.body){bodyField.value=kept.body;restored=true}
  if(restored)toast('Det, du skrev, er sat ind igen.');
 }
 const keepDraft=()=>{const subject=$('#messageSubject')?.value||'',body=$('#messageBody')?.value||'';if(subject.trim()||body.trim())messageDrafts.set(draftKey,{subject,body});else messageDrafts.delete(draftKey)};
 for(const selector of ['#messageSubject','#messageBody'])$(selector)?.addEventListener?.('input',keepDraft);
 $('#detail')._lectioTransientCleanup=()=>{if(!$('#detail').open&&messageDrafts.has(draftKey))toast('Din besked er gemt som kladde. Åbn den igen for at skrive videre.')};
 const editorGeneration=typeof dialogSequence==='undefined'?0:dialogSequence;
 const currentEditor=()=>editorSequence===messagePageSequence&&(typeof dialogSequence==='undefined'||editorGeneration===dialogSequence)&&$('#detail')?.open;
 const error=error=>{if(!currentEditor())return;const node=$('#messageError');if(node){node.hidden=false;node.textContent=error.message}else toast(error.message)};
 const values=()=>({token:f.token,subject:$('#messageSubject')?.value??f.subject,body:$('#messageBody')?.value??f.body,notify:$('#messageNotify')?.value||'',replies_not_allowed:$('#messageRepliesNotAllowed')?.checked??f.reply_restriction?.value??false});
 $('#detailBody').querySelectorAll('[data-message-link]').forEach(button=>button.onclick=async()=>{
  const link=links[Number(button.dataset.messageLink)];if(!link)return;button.disabled=true;
  try{
   if(link.kind==='file'){await api('lectio-message-file',{token:f.token,url:link.url},120000);toast('Vedhæftningen er åbnet i dit program.')}
   else{const sequence=++messagePageSequence,draft={...f,...values()},result=await api('lectio-message-page',{token:f.token,url:link.url},60000);if(sequence===messagePageSequence&&$('#detail').open&&button.isConnected)showIntegratedMessagePage(result,()=>messageEditor(draft))}
  }catch(failure){error(failure)}finally{button.disabled=false}
 });
 $('#detailBody').querySelectorAll('[data-message-action]').forEach(button=>button.onclick=()=>{
  const chosen=(f.actions||[]).find(action=>String(action.id)===button.dataset.messageAction);if(!chosen)return;
  const run=async()=>{button.disabled=true;try{const next=await api('lectio-message-action',{...values(),id:chosen.id},60000);if(!currentEditor())return;if(next.deleted===true){$('#detail').close();toast('Beskeden er flyttet til slettet.');await loadService()}else messageEditor(next)}catch(failure){error(failure);button.disabled=false}};
  if(chosen.destructive||/slet|fjern/i.test(chosen.label||'')){
   $('#messageActionReview').innerHTML=`<section class="notice"><p>${esc(chosen.confirmation||'Vil du '+String(chosen.label||'udføre handlingen').toLocaleLowerCase('da')+'?')}</p><div class="actions"><button type="button" class="btn" id="cancelMessageAction">Annuller</button><button type="button" class="btn primary" id="confirmMessageAction">${esc(chosen.label)}</button></div></section>`;
   $('#cancelMessageAction').onclick=()=>$('#messageActionReview').innerHTML='';$('#confirmMessageAction').onclick=run;
  }else run();
 });
 if(!f.editable)return;
 let attaching=false;
 const invalidateReview=()=>{$('#sendReview').innerHTML=''};
 ['#messageSubject','#messageBody','#messageNotify','#messageRepliesNotAllowed'].forEach(selector=>{if($(selector))$(selector).oninput=invalidateReview});
 const setAttachmentBusy=busy=>{attaching=busy;$('#messageForm').querySelectorAll('input,textarea,select,button').forEach(control=>control.disabled=busy)};
 if(f.can_attach){
  $('#messageChooseAttachment').onclick=()=>$('#messageAttachmentInput').click();
  $('#messageAttachmentInput').onchange=async event=>{
   const file=event.target.files?.[0];event.target.value='';if(!file||attaching)return;
   if(!file.size||file.size>25000000){error(Error('Vælg en fil på højst 25 MB.'));return}
   const draft=values();invalidateReview();setAttachmentBusy(true);
   try{const data=await featureFileData(file);if(!currentEditor())return;const next=await api('lectio-message-attach',{...draft,file:{name:file.name,data}},120000);if(currentEditor())messageEditor(next)}
   catch(failure){if(!currentEditor())return;setAttachmentBusy(false);error(failure);const button=$('#messageChooseAttachment');if(button){button.disabled=true;button.textContent='Kontrollér vedhæftningen før et nyt forsøg'}}
  };
 }
 $('#detailBody').querySelectorAll('[data-message-remove-attachment]').forEach(button=>button.onclick=async()=>{
  if(attaching)return;const draft=values();invalidateReview();setAttachmentBusy(true);
  try{const next=await api('lectio-message-remove-attachment',{...draft,id:button.dataset.messageRemoveAttachment},60000);if(currentEditor())messageEditor(next)}
  catch(failure){if(!currentEditor())return;setAttachmentBusy(false);error(failure);button.disabled=true}
 });
 if(f.can_add){
  // Results follow every keystroke; the newest answer wins, and photos fill in as they arrive.
  const input=$('#recipientSearch'),list=$('#recipientResults');let timer=0,asked=0,active=-1,listed='';
  const options=()=>[...list.querySelectorAll('[data-recipient]')];
  // Whether the list on screen belongs to the words in the field. Enter pressed before the new list has come took the first
  // one of the old list, someone else; now it only brings the list at once, and nobody is picked unseen.
  const listCurrent=()=>{if(listed===input.value.trim())return true;clearTimeout(timer);search();return false};
  // Only the keyboard scrolls the list; scrolling under the mouse moved the row and the click hit someone else.
  const highlight=(index,scroll=true)=>{const all=options();active=all.length?(index+all.length)%all.length:-1;all.forEach((option,i)=>option.setAttribute('aria-selected',String(i===active)));if(active>=0){if(scroll)all[active].scrollIntoView({block:'nearest'});input.setAttribute('aria-activedescendant',all[active].id)}else input.removeAttribute('aria-activedescendant')};
  // Picking is instant: the chip shows at once, the search clears, and Lectio is told in order in the background.
  let queue=Promise.resolve(),pending=0;
  const showRecipients=()=>{const node=$('.message-recipients');if(node)node.innerHTML=`<span>Til</span>${esc(f.recipients||'Ingen modtager')}`};
  const removable=()=>!f.messages.length&&!attachments.length&&!pending;
  const renderChips=()=>{const host=$('#recipientChips');if(!host)return;host.innerHTML=messageChosen.map(chosen=>`<span class="recipient-chip${chosen.state==='adding'?' is-adding':''}">${chosen.person?messageAvatar(chosen.name,chosen.id):`<span class="mail-avatar recipient-group" style="--hue:${messageHue(chosen.name)}" aria-hidden="true">${esc(String(chosen.name).trim().slice(0,3))}</span>`}<span>${esc(messageSender(chosen.name)[0])}</span>${chosen.state==='adding'?'<span class="recipient-chip-spinner" aria-label="Tilføjes"></span>':removable()?`<button type="button" class="recipient-chip-remove" data-unchoose="${esc(chosen.id)}" aria-label="Fjern ${esc(chosen.name)}">${ico('close')}</button>`:''}</span>`).join('');host.querySelectorAll('[data-unchoose]').forEach(button=>button.onclick=()=>unchoose(button.dataset.unchoose));paintMessagePhotos()};
  const choose=contact=>{
   if(!contact)return;const id=contact.dataset?contact.dataset.recipient:contact.id;
   const known=messageChosen.find(chosen=>chosen.id===id);
   input.value='';list.innerHTML='';listed='';input.setAttribute('aria-expanded','false');active=-1;asked++;input.focus();
   if(known)return;
   const chosen={id,name:contact.dataset?contact.dataset.name:contact.name,person:contact.dataset?contact.dataset.person==='1':!!contact.person,state:'adding'};
   messageChosen.push(chosen);pending++;renderChips();invalidateReview();
   queue=queue.then(async()=>{
    try{const next=await api('lectio-message-recipient',{...values(),id});chosen.state='ok';if(!currentEditor())return;Object.assign(f,{token:next.token,recipients:next.recipients,can_add:next.can_add});showRecipients()}
    catch(failure){messageChosen=messageChosen.filter(item=>item!==chosen);error(failure)}
    finally{pending--;if(currentEditor())renderChips()}
   });
  };
  // Lectio has no "remove" on a new message, so the draft is started again with the others (nothing is sent).
  const unchoose=async id=>{
   if(!removable())return;const draft=values(),before=messageChosen,keep=messageChosen.filter(chosen=>chosen.id!==id);
   messageChosen=keep;keep.forEach(chosen=>chosen.state='adding');pending++;renderChips();invalidateReview();
   queue=queue.then(async()=>{
    // The form follows each step, so a failure halfway leaves the chips as the draft on Lectio has them, not a spinner.
    let restarted=false;const follow=next=>{if(currentEditor())Object.assign(f,{token:next.token,recipients:next.recipients})};
    try{let next=await api('lectio-message-compose',{});restarted=true;follow(next);
     for(const chosen of keep){next=await api('lectio-message-recipient',{...draft,token:next.token,id:chosen.id});chosen.state='ok';follow(next)}
     if(!currentEditor())return;showRecipients()}
    catch(failure){
     // Not restarted: the old draft is unchanged, everyone still on it. Restarted: only those added again are on it.
     if(restarted)messageChosen=messageChosen.filter(chosen=>!keep.includes(chosen)||chosen.state==='ok');
     else{before.forEach(chosen=>chosen.state='ok');messageChosen=before.concat(messageChosen.filter(chosen=>!before.includes(chosen)))}
     if(currentEditor())showRecipients();error(failure)}
    finally{pending--;if(currentEditor())renderChips()}
   });
  };
  f.recipientsPending=()=>pending;renderChips();
  const search=async()=>{const query=input.value.trim(),ticket=++asked;
   if(!query){list.innerHTML='';listed='';input.setAttribute('aria-expanded','false');return}
   list.classList.add('is-loading');
   try{
    // Adding a recipient replaces the form's token on Lectio: search with the new one, not the one just used up.
    if(pending){await queue.catch(()=>{});if(ticket!==asked||!currentEditor())return}
    const result=await api('lectio-message-contacts',{token:f.token,query,my_class:snapshot.profile.className||''});if(ticket!==asked||!currentEditor())return;
    listed=query;list.innerHTML=result.contacts.length?result.contacts.map((contact,index)=>{const[name,team]=messageSender(contact.name);return `<button type="button" class="recipient-option" role="option" id="recipientOption${index}" aria-selected="false" data-recipient="${esc(contact.id)}" data-name="${esc(contact.name)}" data-person="${contact.person?1:0}">${contact.person?messageAvatar(contact.name,contact.id):`<span class="mail-avatar recipient-group" style="--hue:${messageHue(name)}" aria-hidden="true">${esc(String(name).trim().slice(0,3))}</span>`}<span class="recipient-name"><strong>${esc(name)}</strong>${team?`<small>${esc(team)}</small>`:contact.person?'':'<small>Hold eller gruppe</small>'}</span></button>`}).join(''):'<p class="recipient-empty">Ingen modtagere matcher.</p>';
    input.setAttribute('aria-expanded',String(!!result.contacts.length));active=-1;
    options().forEach(option=>{option.onclick=()=>choose(option);option.onmouseenter=()=>highlight(options().indexOf(option),false)});
    loadMessagePhotos()}
   catch(failure){if(ticket===asked)error(failure)}finally{if(ticket===asked)list.classList.remove('is-loading')}};
  input.oninput=()=>{clearTimeout(timer);timer=setTimeout(search,input.value.trim().length<2?60:140)};
  if(messagePendingRecipient){const person=messagePendingRecipient;messagePendingRecipient=null;choose(person);$('#messageSubject')?.focus()}
  input.onkeydown=event=>{if(event.key==='ArrowDown'||event.key==='ArrowUp'){event.preventDefault();highlight(active+(event.key==='ArrowDown'?1:-1))}else if(event.key==='Enter'){event.preventDefault();choose(listCurrent()?options()[active>=0?active:0]:null)}else if(event.key==='Escape'&&input.value){event.preventDefault();event.stopPropagation();input.value='';search()}};
 }
 $('#messageForm').onsubmit=event=>{
  event.preventDefault();if(attaching)return;if(f.recipientsPending?.()){toast('Et øjeblik – modtagerne tilføjes i Lectio.');return}
  if(!String(f.recipients||'').trim()){toast('Vælg mindst én modtager.');$('#messageRecipient')?.focus?.();return}
  const draft=values();
  $('#sendReview').innerHTML=`<section style="margin-top:20px"><h3>Kontrollér din besked</h3><p><strong>Til:</strong> ${esc(f.recipients)}</p><p><strong>Emne:</strong> ${esc(draft.subject)}</p><div class="readtext">${esc(draft.body)}</div>${attachments.length?`<p><strong>Vedhæftninger:</strong> ${attachments.map(file=>esc(file.title||file.name||'Vedhæftet fil')).join(', ')}</p>`:''}<button type="button" class="btn primary" id="sendMessage">Send besked i Lectio</button></section>`;
  $('#sendMessage').onclick=async()=>{
   if(JSON.stringify(values())!==JSON.stringify(draft)){invalidateReview();toast('Beskeden er ændret. Gennemse den igen før afsendelse.');return}
   const button=$('#sendMessage');button.disabled=true;$('#reviewMessage').disabled=true;
   try{await api('lectio-message-send',draft);messageDrafts.delete(draftKey);if(currentEditor()){$('#detail').close();messageFolder='-80'}toast('Lectio har bekræftet afsendelsen.');await loadService()}
   catch(failure){error(failure);button.textContent='Kontrollér Sendte beskeder før et nyt forsøg'}
  };
 };
}

const aiModelDefaultsView={settings:null,draft:null,models:[],provider:null,loading:false,saving:false,error:'',saved:false,speed:null,speedSaving:false,speedError:'',tasks:null,taskSaving:false,taskError:''};
// Hurtig tilstand: the same model answering faster, one switch per provider (lectio_core/ai/speed.py), saved at once.
function aiSpeedFactor(description){const found=String(description||'').match(/(\d+(?:\.\d+)?)\s*x\s*speed/i);return found?found[1].replace('.',',')+'×':''}
function aiSpeedHtml(state,provider,choice){
 if(provider==='gemini')return `<div class="ai-speed-row"><div><h3>Hurtig tilstand</h3><p>Gemini har ingen hurtig tilstand. Vælg tænkeniveauet <strong>Lav</strong> for hurtigere svar.</p></div></div>`;
 const speed=state.speed,own=state.models.filter(model=>modelProvider(model)===provider),fast=own.filter(model=>model.fast),on=speed?.[provider]===true;
 if(!speed||!fast.length)return '';
 const disabled=state.speedSaving?'disabled':'',label=provider==='claude'?'Hurtig tilstand for Claude':'Hurtig tilstand for ChatGPT';
 let text,note='';
 if(provider==='claude'){
  text=`Op til 2,5× hurtigere svar med samme model. <strong>Koster ekstra:</strong> Claude betaler den med usage credits uden for dit Claude-abonnement, i chatten, besvarelser og Automatik. Virker kun med ${esc(fast.map(model=>model.name).join(' og '))}, og kun når usage credits er slået til på claude.ai.`;
  const last=speed.claude_state||{};
  if(on&&last.state==='on')note='Claude brugte hurtig tilstand ved det seneste svar.';
  else if(on&&last.reason==='extra_usage_disabled')note='Claude svarede sidst uden hurtig tilstand: usage credits er slået fra på din Claude-konto, så der er ikke betalt ekstra.';
  else if(on&&last.state)note='Claude svarede sidst uden hurtig tilstand'+(last.reason?' ('+esc(last.reason)+')':'')+'.';
  if(choice&&modelProvider(choice)==='claude'&&!choice.fast)note=(note?note+' ':'')+esc(choice.name)+' har ikke hurtig tilstand og svarer som før.';
 }else{
  const factor=aiSpeedFactor((choice?.fast||fast[0].fast)?.description);
  text=`Samme model, svar ${factor?'op til '+factor+' ':''}hurtigere. Bruger mere af dit ChatGPT-abonnement, også i besvarelser og Automatik.`;
  if(choice&&modelProvider(choice)==='codex'&&!choice.fast)note=esc(choice.name)+' har ikke hurtig tilstand og svarer som før.';
 }
 return `<div class="ai-speed-row"><div><h3>Hurtig tilstand</h3><p>${text}</p>${note?`<p class="ai-speed-note" role="status">${note}</p>`:''}${state.speedError?`<p class="notice" role="alert">${esc(state.speedError)}</p>`:''}</div><label class="conn-switch"><input type="checkbox" role="switch" data-ai-speed="${provider}" aria-label="${label}" ${on?'checked':''} ${disabled}><span aria-hidden="true"></span></label></div>`;
}
async function saveAiSpeed(provider,on){
 const state=aiModelDefaultsView;if(state.speedSaving)return;
 state.speedSaving=true;state.speedError='';if(page==='ai-settings')aiModelDefaultsPage();
 try{state.speed=await api('ai-speed',{provider,on},15000);toast(on?'Hurtig tilstand er slået til.':'Hurtig tilstand er slået fra.')}
 catch(error){state.speedError='Hurtig tilstand kunne ikke gemmes: '+error.message}
 finally{state.speedSaving=false;if(page==='ai-settings')aiModelDefaultsPage()}
}
// Model pr. opgave: one model for each of the app's small AI jobs (lectio_core/ai/task_models.py), saved at once.
// "Automatisk" is the app's own choice, as before the setting was there.
function aiTaskModelsHtml(state){
 const data=state.tasks;if(!data?.tasks?.length)return '';
 const disabled=state.taskSaving||state.loading?'disabled':'',groups=[['codex','ChatGPT'],['claude','Claude'],['gemini','Gemini']];
 const rows=data.tasks.map(task=>{
  const chosen=data.chosen?.[task.id],model=chosen?state.models.find(item=>item.id===chosen.model):null,gone=!!chosen&&!model&&state.models.length>0;
  const options=groups.map(([id,name])=>{const own=state.models.filter(item=>modelProvider(item)===id);return own.length?`<optgroup label="${name}">${own.map(item=>`<option value="${esc(item.id)}" ${chosen?.model===item.id?'selected':''}>${esc(item.name)}</option>`).join('')}</optgroup>`:''}).join('');
  const efforts=model?.reasoning_efforts||[];
  const note=gone?'Den valgte model er ikke på din forbindelse lige nu, så appen vælger selv.':chosen?'':'Automatisk: '+esc(task.automatic);
  return `<div class="ai-task-row"><div><h3>${esc(task.name)}</h3><p>${esc(task.text)}</p>${note?`<p class="ai-task-note">${note}</p>`:''}</div><div class="ai-task-choice"><select data-ai-task-model="${esc(task.id)}" aria-label="Model til ${esc(task.name)}" ${disabled}><option value="" ${chosen?'':'selected'}>Automatisk</option>${chosen&&!model?`<option value="${esc(chosen.model)}" selected>${esc(chosen.model)}</option>`:''}${options}</select>${efforts.length?`<select data-ai-task-effort="${esc(task.id)}" aria-label="Tænkeniveau til ${esc(task.name)}" ${disabled}>${efforts.map(effort=>`<option value="${esc(effort.id)}" ${effort.id===chosen.reasoning_effort?'selected':''}>${esc(reasoningLabel(effort.id))}</option>`).join('')}</select>`:''}</div></div>`;
 }).join('');
 return `<section class="ai-default-settings ai-task-models" aria-label="Model pr. opgave"><header><span class="ai-default-icon">${ico('spark')}</span><div><h2>Model pr. opgave</h2><p>Vælg, hvilken model der skal løse hver slags opgave. <strong>Automatisk</strong> lader appen vælge selv. Valget gemmes med det samme.</p></div></header>${state.taskError?`<p class="notice" role="alert">${esc(state.taskError)}</p>`:''}${rows}<div class="ai-default-help"><p>Besvarelser og modulchatten følger standarden ovenfor eller modulets eget modelvalg. Kan den valgte model ikke svare, prøver appen sit automatiske valg. Opgaveretter viser i stedet fejlen, så du kan vælge en anden model dér.</p></div></section>`;
}
async function saveAiTaskModel(task,model,effort){
 const state=aiModelDefaultsView;if(state.taskSaving)return;
 state.taskSaving=true;state.taskError='';if(page==='ai-settings')aiModelDefaultsPage();
 try{state.tasks=await api('ai-task-models',{task,model:model||null,...(model&&effort?{reasoning_effort:effort}:{})},30000);toast(model?'Modellen er gemt.':'Appen vælger selv model igen.')}
 catch(error){state.taskError='Modellen kunne ikke gemmes: '+error.message}
 finally{state.taskSaving=false;if(page==='ai-settings')aiModelDefaultsPage()}
}
function sameModuleModelSettings(first,second){return !!first&&!!second&&first.model===second.model&&first.reasoning_effort===second.reasoning_effort}
function aiModelDefaultsPage(){
 const state=aiModelDefaultsView,selected=state.draft||state.settings,choice=state.models.find(model=>model.id===selected?.model),busy=state.loading||state.saving;
 // The provider follows the chosen model; picking a provider shows only its models.
 const provider=state.provider||modelProvider(choice)||'codex',models=state.models.filter(model=>modelProvider(model)===provider);
 const offered=new Set(state.models.map(modelProvider));
 const providerField=`<div class="ai-default-field ai-provider-field"><span id="aiProviderLabel">AI-udbyder</span><div class="ai-provider-switch" role="radiogroup" aria-labelledby="aiProviderLabel">${[['codex','ChatGPT','Dit ChatGPT-abonnement'],['claude','Claude','Dit Claude-abonnement via Claude Code'],['gemini','Gemini','Din Google-konto via Antigravity']].map(([id,name,text])=>`<button type="button" role="radio" data-ai-provider="${id}" aria-checked="${id===provider}" ${busy||!offered.has(id)?'disabled':''}><strong>${name}</strong><small>${typeof aiLost==='function'&&aiLost(id)?'<span class="ai-provider-lost">Forbindelsen er røget</span>':offered.has(id)||state.loading?text:id==='claude'?'Claude Code er ikke fundet på denne Mac':id==='gemini'?'Forbind Gemini under Forbindelser':'Codex er ikke forbundet'}</small></button>`).join('')}</div></div>`;
 const valid=!!choice&&(!choice.reasoning_efforts?.length||choice.reasoning_efforts.some(effort=>effort.id===selected?.reasoning_effort));
 const root=$('#content');
 root.innerHTML=`<section class="ai-default-settings" aria-label="Standardmodel for moduler" aria-busy="${busy}"><header><span class="ai-default-icon">${ico('spark')}</span><div><h2>Standard for alle moduler</h2><p>Vælg den AI-udbyder, model og det tænkeniveau, appen skal bruge som udgangspunkt.</p></div></header>${typeof aiNewsHtml==='function'?aiNewsHtml(state):''}${providerField}<div class="ai-default-fields"><div class="ai-default-field"><span>Standardmodel</span><details class="ai-default-picker" data-default-picker="model"><summary aria-label="Vælg standardmodel"><span>${esc(choice?.name||selected?.model||'Vælg model')}</span>${ico('arrow')}</summary><div class="ai-default-menu" data-default-model-menu>${moduleChatModelMenuHtml(models,selected?.model,{loading:state.loading,disabled:state.saving})}</div></details></div><div class="ai-default-field"><span>Tænkeniveau</span><details class="ai-default-picker" data-default-picker="effort"><summary aria-label="Vælg standardtænkeniveau"><span>${esc(reasoningLabel(selected?.reasoning_effort))}</span>${ico('arrow')}</summary><div class="ai-default-menu" data-default-effort-menu>${moduleChatEffortMenuHtml(choice,selected?.reasoning_effort,busy,'Standardtænkeniveau')}</div></details></div></div>${state.error?`<p class="notice" role="alert">${esc(state.error)} <button type="button" class="btn" data-default-retry>Prøv igen</button></p>`:''}<footer><button type="button" class="btn primary" data-ai-default-save ${busy||!valid||sameModuleModelSettings(state.settings,selected)?'disabled':''}>${state.saving?'Gemmer …':'Gem standard'}</button><p role="status">${state.loading?'Henter dine indstillinger …':state.saved?'Din standardmodel og dit tænkeniveau er gemt.':sameModuleModelSettings(state.settings,selected)?'Bruges i moduler uden et særskilt modelvalg.':'Tryk Gem standard for at bruge valget i dine moduler.'}</p></footer>${aiSpeedHtml(state,provider,choice)}<div class="ai-default-help"><p>Du kan stadig vælge en anden model i det enkelte modul. Vælg <strong>Brug standard</strong> dér for at følge denne indstilling igen.</p><p>Færdige opgaver ændres, når du trykker <strong>Opdatér</strong> i modulet.</p></div></section>${typeof aiTaskModelsHtml==='function'?aiTaskModelsHtml(state):''}`;
 root.querySelectorAll('[data-chat-model-choice]').forEach(button=>button.onclick=()=>{
  if(busy)return;const model=state.models.find(model=>model.id===button.dataset.chatModelChoice);if(!model)return;
  state.draft={model:model.id,reasoning_effort:model.reasoning_effort};state.saved=false;state.error='';aiModelDefaultsPage();root.querySelector('[data-default-picker="model"] summary').focus();
 });
 root.querySelectorAll('[data-ai-provider]').forEach(button=>button.onclick=()=>{
  const id=button.dataset.aiProvider;if(busy||id===provider)return;
  const own=state.models.filter(model=>modelProvider(model)===id),model=own.find(model=>model.is_default)||own[0];if(!model)return;
  state.provider=id;state.draft={model:model.id,reasoning_effort:model.reasoning_effort};state.saved=false;state.error='';aiModelDefaultsPage();
  root.querySelector(`[data-ai-provider="${id}"]`)?.focus();
 });
 root.querySelectorAll('[data-chat-effort-choice]').forEach(button=>button.onclick=()=>{
  if(busy||!choice)return;state.draft={model:choice.id,reasoning_effort:button.dataset.chatEffortChoice};state.saved=false;state.error='';aiModelDefaultsPage();root.querySelector('[data-default-picker="effort"] summary').focus();
 });
 root.querySelector('[data-chat-model-refresh]').onclick=()=>loadAiModelDefaults(true);
 const retry=root.querySelector('[data-default-retry]');if(retry)retry.onclick=()=>loadAiModelDefaults(true);
 root.querySelector('[data-ai-default-save]').onclick=saveAiModelDefaults;
 if(typeof aiNewsBind==='function')aiNewsBind(root);
 root.querySelectorAll('[data-ai-speed]').forEach(input=>input.onchange=()=>saveAiSpeed(input.dataset.aiSpeed,input.checked));
 // Another model keeps the Tænkeniveau chosen for the job when that model has it, also after a turn through Automatisk
 // (13.12.2026: it went back to the model's default without a word).
 root.querySelectorAll('[data-ai-task-model]').forEach(select=>select.onchange=()=>{
  const id=select.dataset.aiTaskModel,efforts=state.taskEfforts||(state.taskEfforts={}),before=state.tasks?.chosen?.[id]?.reasoning_effort||efforts[id]||'';
  if(before)efforts[id]=before;
  const model=state.models.find(item=>item.id===select.value),keep=before&&(model?.reasoning_efforts||[]).some(level=>level.id===before)?before:'';
  return saveAiTaskModel(id,select.value,keep);
 });
 root.querySelectorAll('[data-ai-task-effort]').forEach(select=>select.onchange=()=>saveAiTaskModel(select.dataset.aiTaskEffort,state.tasks?.chosen?.[select.dataset.aiTaskEffort]?.model,select.value));
 const pickers=[...root.querySelectorAll('.ai-default-picker')];
 pickers.forEach(picker=>{picker.ontoggle=()=>{if(picker.open)pickers.forEach(other=>{if(other!==picker)other.open=false})}});
 const section=root.querySelector('.ai-default-settings');
 section.onclick=event=>pickers.forEach(picker=>{if(!picker.contains(event.target))picker.open=false});
 section.onkeydown=event=>{if(event.key==='Escape'){const picker=pickers.find(picker=>picker.open);if(picker){event.preventDefault();event.stopPropagation();picker.open=false;picker.querySelector('summary').focus()}}};
 if(!state.settings&&!state.loading&&!state.error)loadAiModelDefaults();
}
async function loadAiModelDefaults(force=false){
 const state=aiModelDefaultsView;if(state.loading||state.saving)return;
 const keepDraft=state.draft&&!sameModuleModelSettings(state.draft,state.settings);
 state.loading=true;state.error='';if(page==='ai-settings')aiModelDefaultsPage();
 try{
  const [catalog,settings]=await Promise.all([api('module-chat-models',{refresh:force},30000),api('module-model-defaults',{},15000)]);
  state.models=catalog.models||[];state.revision=typeof snapshot!=='undefined'&&snapshot?.ai?.news?.revision||'';state.settings=settings;if(!keepDraft){state.draft={...settings};state.provider=null}
  // Hurtig tilstand is its own small call: when it fails, the model choice above still works.
  state.speed=await api('ai-speed',{},15000).catch(()=>state.speed);
  state.tasks=await api('ai-task-models',{},15000).catch(()=>state.tasks);
  if(!state.models.some(model=>model.id===state.draft?.model))state.error='Din standardmodel er ikke tilgængelig på forbindelsen. Vælg en anden model.';
 }catch(error){state.error='AI-indstillingerne kunne ikke hentes: '+error.message}
 finally{state.loading=false;if(page==='ai-settings')aiModelDefaultsPage()}
}
async function saveAiModelDefaults(){
 const state=aiModelDefaultsView;if(state.saving||state.loading||!state.draft)return;
 const selected={...state.draft};state.saving=true;state.error='';state.saved=false;if(page==='ai-settings')aiModelDefaultsPage();
 try{state.settings=await api('module-model-defaults',selected,15000);state.draft={...state.settings};state.saved=true}
 catch(error){state.error='Standarden kunne ikke gemmes: '+error.message}
 finally{state.saving=false;if(page==='ai-settings')aiModelDefaultsPage()}
}
async function cropProfilePhoto(file){
 const image=new Image();
 try{const url=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=reject;reader.readAsDataURL(file)});await new Promise((resolve,reject)=>{image.onload=resolve;image.onerror=reject;image.src=url})}catch(e){toast('Billedet kunne ikke læses. Vælg et andet JPG-, PNG- eller WebP-billede.');return}
 showDialog('Tilpas profilbillede',`<div class="photo-crop-editor"><p class="readtext">Træk billedet frit i cirklen. Zoom med scroll, knib med to fingre eller brug − og +.</p><canvas id="photoCropCanvas" width="960" height="960" tabindex="0" role="img" aria-label="Profilbillede: træk for at flytte. Piletaster flytter billedet, plus og minus zoomer."></canvas><div class="photo-crop-zoom"><button class="btn" id="photoZoomOut" aria-label="Zoom ud">−</button><span id="photoZoomLevel">100 %</span><button class="btn" id="photoZoomIn" aria-label="Zoom ind">+</button><button class="btn" id="photoCropCenter">Centrér</button></div><div class="actions"><button class="btn" id="photoCropCancel">Annuller</button><button class="btn primary" id="photoCropApply">Brug billede</button></div><p class="small muted">Gem bagefter din profil for at beholde billedet.</p></div>`);
 const canvas=$('#photoCropCanvas'),ctx=canvas.getContext('2d'),size=320;
 // A sharp backing canvas on Retina displays; coordinates remain in logical pixels.
 canvas.width=canvas.height=Math.ceil(size*Math.max(2,Math.min(4,window.devicePixelRatio||1)));
 const base=Math.max(size/image.naturalWidth,size/image.naturalHeight);let scale=base,ox=0,oy=0,gesture=null;
 const pointers=new Map();
 function draw(){ctx.setTransform(canvas.width/size,0,0,canvas.height/size,0,0);ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='high';ctx.fillStyle='#fff';ctx.fillRect(0,0,size,size);ctx.drawImage(image,size/2-image.naturalWidth*scale/2+ox,size/2-image.naturalHeight*scale/2+oy,image.naturalWidth*scale,image.naturalHeight*scale);$('#photoZoomLevel').textContent=Math.round(scale/base*100)+' %'}
 function zoom(factor,x=0,y=0){const next=Math.max(base*0.5,Math.min(base*8,scale*factor)),ratio=next/scale;ox=x+(ox-x)*ratio;oy=y+(oy-y)*ratio;scale=next;draw()}
 function point(e){const r=canvas.getBoundingClientRect();return {x:(e.clientX-r.left)*size/r.width-size/2,y:(e.clientY-r.top)*size/r.height-size/2}}
 function begin(){const pts=[...pointers.values()];if(!pts.length){gesture=null;canvas.classList.remove('dragging');return}canvas.classList.add('dragging');if(pts.length>1){const mid={x:(pts[0].x+pts[1].x)/2,y:(pts[0].y+pts[1].y)/2};gesture={...mid,ox,oy,scale,distance:Math.max(1,Math.hypot(pts[1].x-pts[0].x,pts[1].y-pts[0].y))}}else gesture={...pts[0],ox,oy,scale}}
 canvas.onpointerdown=e=>{e.preventDefault();pointers.set(e.pointerId,point(e));canvas.setPointerCapture(e.pointerId);begin()};
 canvas.onpointermove=e=>{if(!pointers.has(e.pointerId)||!gesture)return;pointers.set(e.pointerId,point(e));const pts=[...pointers.values()];if(pts.length>1&&gesture.distance){const mid={x:(pts[0].x+pts[1].x)/2,y:(pts[0].y+pts[1].y)/2},distance=Math.hypot(pts[1].x-pts[0].x,pts[1].y-pts[0].y);scale=Math.max(base*0.5,Math.min(base*8,gesture.scale*distance/gesture.distance));const ratio=scale/gesture.scale;ox=mid.x+(gesture.ox-gesture.x)*ratio;oy=mid.y+(gesture.oy-gesture.y)*ratio}else{ox=gesture.ox+pts[0].x-gesture.x;oy=gesture.oy+pts[0].y-gesture.y}draw()};
 const end=e=>{pointers.delete(e.pointerId);begin()};canvas.onpointerup=end;canvas.onpointercancel=end;
 canvas.addEventListener('wheel',e=>{e.preventDefault();const p=point(e);zoom(Math.exp(-e.deltaY*0.002),p.x,p.y)},{passive:false});
 canvas.onkeydown=e=>{let handled=true;if(e.key==='ArrowLeft')ox-=5;else if(e.key==='ArrowRight')ox+=5;else if(e.key==='ArrowUp')oy-=5;else if(e.key==='ArrowDown')oy+=5;else if(e.key==='+'||e.key==='=')zoom(1.15);else if(e.key==='-')zoom(1/1.15);else handled=false;if(handled){e.preventDefault();draw()}};
 $('#photoZoomOut').onclick=()=>zoom(1/1.15);$('#photoZoomIn').onclick=()=>zoom(1.15);$('#photoCropCenter').onclick=()=>{ox=oy=0;draw()};$('#photoCropCancel').onclick=()=>$('#detail').close();
 $('#photoCropApply').onclick=()=>{const output=document.createElement('canvas');const resolution=Math.max(1,Math.min(512,Math.round(size/scale)));output.width=output.height=resolution;const target=output.getContext('2d');target.imageSmoothingEnabled=true;target.imageSmoothingQuality='high';target.fillStyle='#fff';target.fillRect(0,0,resolution,resolution);const ratio=resolution/size;target.drawImage(image,(size/2-image.naturalWidth*scale/2+ox)*ratio,(size/2-image.naturalHeight*scale/2+oy)*ratio,image.naturalWidth*scale*ratio,image.naturalHeight*scale*ratio);profilePhoto=output.toDataURL('image/jpeg',.92);$('#editavatar').innerHTML=`<img src="${esc(profilePhoto)}" alt="Tilpasset profilbillede">`;$('#detail').close()};
 draw();
}




function profile(){profilePhoto=snapshot.profile.photo;$('#content').innerHTML=`<form class="profileform profile-card" id="profileform"><header class="profile-hero"><div class="avatar" id="editavatar">${avatar()}</div><div class="profile-hero-text"><h2>${esc(snapshot.profile.name||'Din profil')}</h2><p>${esc(snapshot.profile.className?'Klasse '+snapshot.profile.className:'Ingen klasse valgt')}</p><div class="profile-photo-actions"><button class="btn" type="button" id="choosePhoto">Skift billede</button><button class="btn text" type="button" id="removePhoto">Fjern</button></div><small>JPG, PNG eller WebP · højst 25 MB</small><input type="file" id="photoInput" accept="image/png,image/jpeg,image/webp" hidden></div></header><div class="profile-fields"><label><span>Dit navn</span><input id="profileName" type="text" maxlength="60" value="${esc(snapshot.profile.name)}" required></label><label><span>Klasse</span><input id="profileClass" type="text" maxlength="30" value="${esc(snapshot.profile.className)}" placeholder="Fx 3I"></label></div><footer class="profile-foot"><span class="small muted">Gemmes kun i appen. Din profil på Lectio ændres ikke.</span><button class="btn primary" type="submit">Gem profil</button></footer></form><section class="profile-app-card"><div><h3>Baggrundsprogram</h3><p>Lukker appens server. Automatik og notifikationer stopper, indtil du åbner appen igen.</p></div><button class="btn profile-quit" id="quit">Luk baggrundsprogram</button></section>`;$('#choosePhoto').onclick=()=>$('#photoInput').click();$('#photoInput').onchange=async e=>{const file=e.target.files[0];e.target.value='';if(!file)return;if(file.size>25000000)return toast('Vælg et billede på højst 25 MB');if(!['image/png','image/jpeg','image/webp'].includes(file.type))return toast('Vælg PNG, JPG eller WebP');await cropProfilePhoto(file)};$('#removePhoto').onclick=()=>{profilePhoto='';$('#editavatar').textContent=$('#profileName').value.slice(0,1).toUpperCase()};$('#profileform').onsubmit=async e=>{e.preventDefault();try{await api('profile',{name:$('#profileName').value,className:$('#profileClass').value,photo:profilePhoto});await refresh();toast('Din profil er gemt')}catch(err){toast(err.message)}};$('#quit').onclick=async()=>{try{await api('quit',{});toast('Appen er lukket. Du kan lukke denne fane.');$('#status').textContent='Appen er lukket.'}catch(e){toast(e.message)}}}
function showDialog(title,html){dialogSequence++;closeRemakeWish();$('#detail')._lectioTransientCleanup?.();delete $('#detail')._lectioTransientCleanup;openModuleView=null;$('#detail').classList.remove('book-content-dialog','module-report-dialog','delete-confirm-dialog','task-finder-dialog','module-detail-dialog','week-progress-dialog','studentcard-display-dialog');delete $('#detail').dataset.moduleReport;delete $('#detail').dataset.workOverview;delete $('#detail').dataset.weekProgress;$('#detailTitle').textContent=title;$('#detailBody').innerHTML=html;if($('#detailBody .module-detail-content'))$('#detail').classList.add('module-detail-dialog');$('#detail').showModal();bindModuleImages($('#detailBody'));bindModuleReadings($('#detailBody'));bindAnswerButtons($('#detailBody'))}
// "Slet?" asked in the app's own window. The Mac window never shows the browser's confirm() (it answers no at once), so
// a deletion that asked with confirm() could not be done (14.12.2026: chats in Chat could not be deleted).
function confirmDelete(title,text,label='Slet'){
 showDialog(title,`<p class="delete-answer-title">${esc(text)}</p><div class="delete-answer-actions"><button type="button" class="btn" id="confirmDeleteCancel">Annuller</button><button type="button" class="btn answer-delete" id="confirmDeleteYes">${esc(label)}</button></div>`);
 const dialog=$('#detail'),sequence=dialogSequence;dialog.classList.add('delete-confirm-dialog');
 return new Promise(resolve=>{
  let settled=false;
  // Closes only its own window: one opened on top since (a new dialogSequence) is left open.
  const cancel=()=>finish(false),finish=confirmed=>{if(settled)return;settled=true;dialog.removeEventListener('close',cancel);dialog.classList.remove('delete-confirm-dialog');resolve(confirmed);if(dialog.open&&sequence===dialogSequence)dialog.close()};
  dialog.addEventListener('close',cancel,{once:true});
  dialog._lectioTransientCleanup=cancel;
  $('#confirmDeleteCancel').onclick=cancel;
  $('#confirmDeleteYes').onclick=()=>finish(true);
  $('#confirmDeleteCancel').focus();
 });
}
function openModule(i,lessons=data().modules){let m=lessons[i];if(!demo)return openLectioModule(m,'',true);let checked=snapshot.profile.done.includes(m.url);showDialog(m.title,moduleDetailView(m,moduleAnswerBar(m),`<label class="check"><input type="checkbox" id="done" ${checked?'checked':''} ${demo?'disabled':''}>Jeg har læst lektien${demo?' (eksempel)':''}</label>`));$('#done').onchange=async()=>{try{await api('done',{key:m.url});await refresh()}catch(e){$('#done').checked=checked;toast(e.message)}}}

$('#detail').addEventListener('close',()=>{dialogSequence++;closeRemakeWish();$('#detail')._lectioTransientCleanup?.();delete $('#detail')._lectioTransientCleanup;$('#detail').classList.remove('studentcard-display-dialog');delete $('#detail').dataset.workOverview;openModuleView?.chat?.toggle(false);openModuleView=null});
$('#closeDetail').innerHTML=ico('close');$('#closeDetail').onclick=()=>$('#detail').close();$('#detail').onclick=e=>{if(e.target===$('#detail')){let r=$('#detail').getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)$('#detail').close()}};$('#sideprofile').onclick=()=>navigate('profile');$('#topprofile').onclick=()=>navigate('profile');$('#search').oninput=e=>{query=e.target.value;clearTimeout(searchRenderTimer);searchRenderTimer=setTimeout(()=>{if(page!=='profile')render()},120)};document.querySelectorAll('[data-icon]').forEach(el=>el.innerHTML=ico(el.dataset.icon));if(typeof NOTCH_EMBED!=='undefined'&&NOTCH_EMBED)setTimeout(()=>notchStart());else if(typeof PAGE_WINDOW!=='undefined'&&PAGE_WINDOW)setTimeout(()=>bootstrapApp());else{render();bootstrapApp();setInterval(pollAppState,1800)}

// ⌘1–⌘9 opens the pages of the side menu from top to bottom, ⌘, opens Min profil. Not while a dialog is open
// (it covers the page).
function navigationShortcut(event){
 if(!(event.metaKey||event.ctrlKey)||event.altKey||event.shiftKey||event.isComposing)return false;
 if(lectioGate(snapshot.state))return false;  // Lectio-låsen: ingen genveje ind i appen før login.
 if(document.querySelector('dialog[open]'))return false;
 if(event.key===','){navigate('profile');return true}
 if(!/^[1-9]$/.test(event.key))return false;
 const target=[...document.querySelectorAll('#nav [data-page]')][Number(event.key)-1];
 if(!target)return false;
 if(target.dataset.page!==page)target.click();
 return true;
}
document.addEventListener('keydown',event=>{if(navigationShortcut(event))event.preventDefault()});

// The start screen opens (its logo glides to the sidebar) as soon as the first page is drawn, also if starting fails. While the start-up is
// still confirming the saved Lectio login, the screen stays (6.12.2026): a saved login is never announced as being
// checked, and the page behind is either the app or, only when a login is needed, the login page. force: show the page
// whatever the login's state (starting failed, or it took too long).
let bootLoginWait=0;
function hideBootScreen(force=false){
 const screen=document.getElementById('bootScreen');if(!screen||screen.classList.contains('boot-done')){clearInterval(bootLoginWait);bootLoginWait=0;return}
 if(!force&&typeof lectioGate==='function'&&lectioGate(snapshot.state)==='checking'){bootWaitForLogin();return}
 clearInterval(bootLoginWait);bootLoginWait=0;
 const burst=()=>{
  if(screen.classList.contains('boot-done'))return;
  if(typeof lectioLoginOffer==='function')setTimeout(lectioLoginOffer,900);  // once the app itself is on the screen
  // The logo glides to its place in the sidebar and lands on the logo there. Without a sidebar (the login page, the
  // notch) or in a hidden window, the start screen only fades.
  const logo=screen.querySelector('.boot-mark svg'),home=typeof document.querySelector==='function'?document.querySelector('.brand .brand-mark'):null;
  const from=logo?.getBoundingClientRect?.(),to=home?.getBoundingClientRect?.();
  if(from?.width>4&&to?.width>4&&!document.body?.classList?.contains('lectio-locked')&&!document.hidden){
   logo.style.transform=`translate(${(to.left+to.width/2-from.left-from.width/2).toFixed(1)}px,${(to.top+to.height/2-from.top-from.height/2).toFixed(1)}px) scale(${(to.width/from.width).toFixed(4)})`;
   screen.classList.add('boot-fly');
  }
  screen.classList.add('boot-done');
  // A timer, not the animation's end: a hidden window's page gets no animation frames.
  setTimeout(()=>screen.remove(),800);
 };
 // The page just drawn must be on the screen before the start screen opens on it: opened at once, it showed the page from
 // before (the login's "Forbinder til Lectio …") for a moment. Two frames and a little more; a hidden window gets no
 // frames, so a timer opens it there.
 if(force||typeof requestAnimationFrame!=='function'){burst();return}
 if(screen.dataset.leaving)return;
 screen.dataset.leaving='1';
 requestAnimationFrame(()=>requestAnimationFrame(()=>setTimeout(burst,120)));setTimeout(burst,600);
}
// Asks the server for the login's state alone until it is known (the ordinary state is not read while starting).
function bootWaitForLogin(){
 if(bootLoginWait)return;
 let asking=false;
 bootLoginWait=setInterval(async()=>{
  if(!document.getElementById('bootScreen')){clearInterval(bootLoginWait);bootLoginWait=0;return}
  if(asking)return;asking=true;
  try{
   const gate=await api('lectio-gate');
   if(bootLoginWait&&lectioGate({...snapshot.state,...gate})!=='checking'){
    // The ordinary state still sees the connection as new, so what follows a login (the week, the modules) is fetched.
    if(gate.connected&&!snapshot.state?.connected)refresh.connectionPending=true;
    snapshot.state={...snapshot.state,...gate};
    render();hideBootScreen();
   }
  }catch(_){}
  asking=false;
 },200);
}
setTimeout(()=>{
 if(typeof hideBootScreen!=='function'||!document.getElementById('bootScreen'))return;
 // Lectio answers slowly or not at all: the app opens on what is saved, and the login goes on being checked behind it.
 if(snapshot.state?.saved_student&&lectioGate(snapshot.state)==='checking'){lectioOffline=true;render()}
 hideBootScreen(true);
},8000);
async function bootstrapApp(){
 // A page's own window: its page and nothing after it. appBootstrapping stays true, so nothing else is fetched or started.
 if(typeof PAGE_WINDOW!=='undefined'&&PAGE_WINDOW){try{const initial=await api('bootstrap?date='+dateKey(selectedDate));delete initial.schedule;snapshot={...snapshot,...initial}}catch{}render();hideBootScreen(true);return}
 try{
  const initial=await api('bootstrap?date='+dateKey(selectedDate));
  const cached=initial.schedule;delete initial.schedule;snapshot={...snapshot,...initial};
  if(page==='overview'&&typeof setupWanted==='function'&&setupWanted(!!cached))page='setup';
  if(typeof syncSchoolYear==='function')syncSchoolYear(snapshot.state?.school_year,{initial:true});
  if(cached){timetable=cached;if(!cached.needs_refresh)timetableFetched.set(scheduleWeekKey(selectedDate),Date.now())}
  render();if(typeof hideBootScreen==='function')hideBootScreen();
  if(!cached||cached.needs_refresh)await loadSchedule();
 }catch(e){timetableError=e.message;if(page==='overview')render();if(typeof hideBootScreen==='function')hideBootScreen(true)}
 if(typeof hideBootScreen==='function')hideBootScreen();
 // Present the timetable first. Hidden WKWebViews suspend animation frames,
 // so a bounded event-loop fallback must still release their saved task queue.
 await new Promise(resolve=>{const timer=setTimeout(resolve,160);requestAnimationFrame(()=>requestAnimationFrame(()=>{clearTimeout(timer);resolve()}))});
 try{snapshot.startup=await api('startup-ready',{date:dateKey(selectedDate),loaded:!!timetable&&!timetableError},20000)}
 catch(e){toast('Kunne ikke starte baggrundsarbejdet: '+e.message)}
 appBootstrapping=false;
 await syncWeekAutomation();
 startDayAutomation();
 await refresh(true);
 warmScheduleModules();
}


function presentationContentMarkup(){
 return `<div class="presentation-stage" aria-live="polite"><p>Slides vises her, når du åbner indholdet.</p></div><footer class="presentation-controls"><div class="presentation-navigation" role="group" aria-label="Skift slide"><button type="button" class="btn" data-slide-prev aria-label="Forrige slide" disabled>← Forrige</button><button type="button" class="btn" data-slide-next aria-label="Næste slide" disabled>Næste →</button></div><span data-slide-count role="status"></span><button type="button" class="btn" data-slide-zoom disabled>Forstør</button></footer>`;
}
function createPresentationSlideCanvas(image,readingSubject=''){
 const frame=document.createElement('div');frame.className='presentation-slide-canvas';frame.dataset.readingSubject=readingSubject;
 const layer=document.createElement('div');layer.className='document-text-layer';layer.setAttribute('role','document');layer.setAttribute('aria-label','Markerbar tekst på sliden');
 image.draggable=false;image._readingSubject=readingSubject;frame.append(image,layer);frame._textLayer=layer;return frame;
}
// A slide's text is laid out and marked the same way as a document's pages.
function paintPresentationTextLayer(frame,slide){
 const layer=frame._textLayer;frame.querySelector('img')._slideData=slide;
 frame.querySelectorAll('.document-mark').forEach(bar=>bar.remove());
 layer._page=slide;layer._lines=null;layer._marked=false;layer.innerHTML=documentTextLayerHtml(slide);
}
function fitPresentationSlideCanvas(frame,stage,slide){
 const padding=getComputedStyle(stage),availableWidth=stage.clientWidth-parseFloat(padding.paddingLeft||0)-parseFloat(padding.paddingRight||0),availableHeight=stage.clientHeight-parseFloat(padding.paddingTop||0)-parseFloat(padding.paddingBottom||0);
 if(availableWidth<=0||availableHeight<=0)return;
 const aspect=(slide.width||16)/(slide.height||9),width=Math.max(1,Math.min(availableWidth,availableHeight*aspect)),height=width/aspect;
 frame.style.width=width+'px';frame.style.height=height+'px';
}
// Word files shown inside the app as their pages, laid out like Word, with "Åbn i Word" beside them.
let documentZoom=1;
// `source` ({preview:[api,body],open:[api,body]}) shows any other Word document the app knows:
// a lesson's material, a book file or a saved answer. Without it: a module's saved task/answer file.
function isWordFile(name){return /\.docx?$/i.test(String(name||''))}
function isPreviewFile(name){return /\.(?:docx?|pdf)$/i.test(String(name||''))}
// A file from the books or a lesson: Word is shown in the app, anything else opens in its program.
// A workbook the app can draw as its sheet. An old .xls cannot be read here, so it opens in Excel as before.
function isSheetFile(name){return /\.xlsx$/i.test(String(name||''))}
function openLocalDocument(path,title){
 if(isSheetFile(path)&&typeof showSpreadsheetPreview==='function')return showSpreadsheetPreview(title||String(path).split('/').pop(),{preview:['file-preview',{path}],open:['open-file',{path,name:title||''}]});
 if(isPreviewFile(path))return showDocumentPreview('','',title||String(path).split('/').pop(),{preview:['file-preview',{path}],open:['open-file',{path,name:title||''}],format:/\.pdf$/i.test(path)?'PDF':'Word'});
 return action('open-file',{path,name:title||''});
}
function showAnswerDocument(id,title){return showDocumentPreview('','',title||'Besvarelse',{preview:['answer-preview',{id}],open:['answer-open',{id}]})}
// A viewer glides open (design.css) and glides shut again instead of vanishing at once.
// A document's pages and their text wait until the opening glide has ended: put in during it, they held the
// glide up so the window came in with a jump.
function documentViewerOpened(viewer){
 const glides=typeof viewer.getAnimations==='function'?viewer.getAnimations().filter(glide=>glide.playState==='running'):[];
 if(!glides.length)return Promise.resolve();
 return Promise.race([Promise.all(glides.map(glide=>glide.finished.catch(()=>{}))),new Promise(resolve=>setTimeout(resolve,450))]);
}
// The closing glide moves only the window and its backdrop. A class on the window made every word of the
// document's text layer be restyled first, so the glide began with a jump.
function closeDocumentViewer(viewer){
 if(!viewer.open||viewer._closing)return;
 if(typeof viewer.animate!=='function'||typeof matchMedia==='function'&&matchMedia('(prefers-reduced-motion: reduce)').matches){viewer.close();return}
 const timing={duration:160,easing:'cubic-bezier(.4,0,1,1)',fill:'forwards'};
 const glides=[viewer.animate([{opacity:1,transform:'none'},{opacity:0,transform:'translateY(6px) scale(.985)'}],timing)];
 try{glides.push(viewer.animate([{opacity:1},{opacity:0}],{...timing,pseudoElement:'::backdrop'}))}catch{}
 const closing={glides};viewer._closing=closing;
 // A window that is hidden does not run its glides, so it closes in any case.
 const done=()=>{if(viewer._closing!==closing)return;keepDocumentViewer(viewer);if(viewer.open)viewer.close()};
 closing.timer=setTimeout(done,400);glides[0].finished.then(done,()=>{});
}
// Opened again while it glides shut: it stays open.
function keepDocumentViewer(viewer){
 const closing=viewer._closing;if(!closing)return;
 viewer._closing=null;clearTimeout(closing.timer);closing.glides.forEach(glide=>glide.cancel());
}
// A press beside the window closes it, like a module's window. The press must also begin out there: a drag that
// marks text and is let go outside the window leaves the document open.
function bindPressOutside(viewer,close){
 const outside=event=>{if(event.target!==viewer)return false;const r=viewer.getBoundingClientRect();return event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom};
 let began=false;
 viewer.addEventListener('pointerdown',event=>{began=outside(event)});
 viewer.addEventListener('click',event=>{const both=began&&outside(event);began=false;if(both)close()});
}
function bindDocumentViewerClose(viewer,button){
 button.onclick=()=>closeDocumentViewer(viewer);
 bindPressOutside(viewer,()=>closeDocumentViewer(viewer));
 viewer.addEventListener('cancel',event=>{event.preventDefault();closeDocumentViewer(viewer)});  // Escape glides shut the same way.
}
// Emptying a big document takes a moment; it is done after the frame without the window, unless it was opened again.
function afterDocumentViewerClosed(viewer,empty){
 keepDocumentViewer(viewer);
 setTimeout(()=>{if(!viewer.open)empty()});
}
async function showDocumentPreview(moduleUrl,fileId,title,source=null){
 source=source||{preview:['module-file-preview',{url:moduleUrl,file_id:fileId}],open:['module-chat-open-file',{url:moduleUrl,file_id:fileId}]};
 const pdf=source.format==='PDF'||/\.pdf$/i.test(String(title||''));
 let viewer=document.getElementById('documentViewer');
 if(!viewer){
  viewer=document.createElement('dialog');viewer.id='documentViewer';viewer.className='document-viewer';viewer.setAttribute('aria-labelledby','documentTitle');
  viewer.innerHTML=`<header class="document-toolbar"><button type="button" class="iconbtn document-outline-toggle" data-document-outline-toggle aria-label="Vis afsnit" title="Afsnit" hidden><svg viewBox="0 0 24 24"><path d="M4 6h16M4 12h10M4 18h13"/></svg></button><span class="document-badge" aria-hidden="true"></span><h3 id="documentTitle">Dokument</h3><div class="document-tools"><span class="document-pages" data-document-pages aria-live="polite"></span><button type="button" class="iconbtn" data-document-zoom="-1" aria-label="Zoom ud" title="Zoom ud"><svg viewBox="0 0 24 24"><path d="M6 12h12"/></svg></button><span class="document-zoom" data-document-zoom-label>100 %</span><button type="button" class="iconbtn" data-document-zoom="1" aria-label="Zoom ind" title="Zoom ind"><svg viewBox="0 0 24 24"><path d="M6 12h12M12 6v12"/></svg></button><button type="button" class="btn" data-document-open></button><button type="button" class="iconbtn" data-document-close aria-label="Luk">${ico('close')}</button></div></header><div class="document-body"><nav class="document-outline" aria-label="Afsnit" hidden></nav><div class="document-stage" tabindex="0" role="region" aria-label="Dokumentets sider"></div></div>`;
  document.body.appendChild(viewer);
  bindDocumentViewerClose(viewer,viewer.querySelector('[data-document-close]'));
  viewer.querySelectorAll('[data-document-zoom]').forEach(button=>button.onclick=()=>{documentZoom=Math.min(2,Math.max(.6,Math.round((documentZoom+Number(button.dataset.documentZoom)*.15)*100)/100));paintDocumentZoom(viewer)});
  viewer.querySelector('[data-document-outline-toggle]').onclick=()=>{const nav=viewer.querySelector('.document-outline');nav.hidden=!nav.hidden;viewer.querySelector('[data-document-outline-toggle]').setAttribute('aria-expanded',String(!nav.hidden))};
  viewer.addEventListener('close',()=>{viewer._request=null;viewer._pageWatch?.disconnect();afterDocumentViewerClosed(viewer,()=>{viewer.querySelector('.document-stage').replaceChildren();viewer.querySelector('.document-outline').replaceChildren()})});
 }
 const request={};viewer._request=request;
 // A website is shown as one continuous picture of the page, exactly as on the site.
 const web=source.format==='Web';
 const icon=web?ico('arrow'):pdf?(typeof bookFormatIcon==='function'?bookFormatIcon('PDF'):''):(typeof wordIcon==='function'?wordIcon():'');
 viewer.querySelector('.document-badge').innerHTML=web?'':icon;
 viewer.querySelector('[data-document-open]').innerHTML=web?'Åbn i browser':icon+(pdf?'Åbn PDF':'Åbn i Word');
 viewer.querySelector('#documentTitle').textContent=title||(web?'Hjemmeside':pdf?'PDF':'Word');
 viewer.classList.toggle('is-web',web);
 viewer.querySelector('[data-document-open]').onclick=async()=>{
  try{await api(...source.open)}
  catch(error){
   if(!source.fallback){toast(error.message);return}
   try{await api(...source.fallback)}catch(second){toast(second.message)}
  }
 };
 const stage=viewer.querySelector('.document-stage'),outline=viewer.querySelector('.document-outline'),toggle=viewer.querySelector('[data-document-outline-toggle]'),counter=viewer.querySelector('[data-document-pages]');
 outline.hidden=true;outline.replaceChildren();toggle.hidden=true;counter.textContent='';viewer._pageWatch?.disconnect();
 stage.innerHTML=`<div class="document-loading" role="status">${thinkDots()}${web?'Henter siden, som den ser ud på hjemmesiden …':'Henter dokumentet …'}</div>`;
 keepDocumentViewer(viewer);if(!viewer.open)viewer.showModal();
 try{
  // The same document made ready in the background when the module opened is used (module-preload.js).
  const result=await (typeof documentPreviewFetch==='function'?documentPreviewFetch(source.preview[0],source.preview[1]):api(source.preview[0],source.preview[1],180000));
  if(viewer._request!==request||!viewer.open)return;
  await documentViewerOpened(viewer);
  if(viewer._request!==request||!viewer.open)return;
  const total=result.pages.length;
  stage.innerHTML=result.pages.map(page=>`<figure class="document-page" data-document-page="${page.page}" style="--ratio:${page.width}/${page.height}"><div class="document-sheet"><img src="${esc(page.vector||page.image)}"${page.vector?` data-fallback="${esc(page.image)}"`:''} alt="Side ${page.page}" decoding="async" loading="${page.page>2?'lazy':'eager'}">${documentLinksHtml(page)}</div><figcaption>Side ${page.page} af ${total}</figcaption></figure>`).join('');
  // Each page fades in once its picture is decoded, instead of popping in half drawn.
  stage.querySelectorAll('.document-page img').forEach(img=>{const shown=()=>img.classList.add('is-loaded');if(img.complete&&img.naturalWidth)shown();else{img.addEventListener('load',shown,{once:true});img.addEventListener('error',()=>{if(img.dataset.fallback){img.src=img.dataset.fallback;delete img.dataset.fallback}else shown()})}});
  // Like a PDF viewer: the page in view is shown as "Side 2 af 7", and the document's own sections jump to their page.
  counter.textContent=total?'Side 1 af '+total:'';
  if(typeof IntersectionObserver==='function'&&total>1){
   const visible=new Map();
   viewer._pageWatch=new IntersectionObserver(entries=>{for(const entry of entries)visible.set(Number(entry.target.dataset.documentPage),entry.intersectionRatio);const best=[...visible].filter(([,r])=>r>0).sort((a,b)=>b[1]-a[1]||a[0]-b[0])[0];if(best)counter.textContent='Side '+best[0]+' af '+total},{root:stage,threshold:[0,.25,.5,.75,1]});
   stage.querySelectorAll('.document-page').forEach(page=>viewer._pageWatch.observe(page));
  }
  const sections=Array.isArray(result.sections)?result.sections:[];
  if(sections.length){
   outline.innerHTML=sections.map(section=>`<button type="button" data-document-goto="${section.page}" style="--level:${section.level||0}"><span>${esc(section.title)}</span><small>${section.page}</small></button>`).join('');
   outline.querySelectorAll('[data-document-goto]').forEach(button=>button.onclick=()=>stage.querySelector(`[data-document-page="${button.dataset.documentGoto}"]`)?.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'}));
   toggle.hidden=false;outline.hidden=window.innerWidth<760;toggle.setAttribute('aria-expanded',String(!outline.hidden));
  }
  paintDocumentZoom(viewer);stage.scrollTop=0;stage.focus({preventScroll:true});
  paintDocumentText(viewer,stage,result.pages,request);
 }catch(error){
  if(viewer._request!==request)return;
  stage.innerHTML=`<div class="document-loading" role="alert">${esc(error.message)} <button type="button" class="btn" data-document-retry>Prøv igen</button></div>`;
  stage.querySelector('[data-document-retry]').onclick=()=>showDocumentPreview(moduleUrl,fileId,title,source);
 }
}
// A document's web links can be pressed where they stand on the page; they open in the browser.
function documentLinksHtml(page){
 return (page.links||[]).filter(link=>/^https:\/\//i.test(link.url||'')&&Array.isArray(link.b)).map(link=>{
  const [x,y,w,h]=link.b.map(Number);
  return `<a class="document-link" href="${esc(safeUrl(link.url))}" target="_blank" rel="noopener noreferrer" title="${esc(link.url)}" aria-label="Åbn ${esc(link.url)}" style="left:${(x*100).toFixed(3)}%;top:${(y*100).toFixed(3)}%;width:${(w*100).toFixed(3)}%;height:${(h*100).toFixed(3)}%"></a>`;
 }).join('');
}
// The text over a page's picture, line by line. Its size follows the page through the CSS (cqh), so zooming costs no work here.
function documentAdvance(text){
 documentAdvance.context||=Object.assign(document.createElement('canvas').getContext('2d'),{font:'100px Arial'});
 return documentAdvance.context.measureText(text).width;
}
function documentTextLayerHtml(page){
 const ratio=page.width/page.height;let html='';
 for(const run of page.runs||[]){
  const [x,y,w,h]=run.b;let words='';
  for(const [text,left,width] of run.w){
   const scale=width*w*ratio/(Math.max(1,documentAdvance(text))/100*h);
   words+=`<span class="document-text-word" style="left:${(left*100).toFixed(2)}%;transform:scaleX(${scale.toFixed(3)})">${esc(text)}</span>`;
  }
  html+=`<span class="document-text-run" data-after="${esc(run.a)}" style="left:${(x*100).toFixed(3)}%;top:${(y*100).toFixed(3)}%;width:${(w*100).toFixed(3)}%;--h:${h.toFixed(5)}">${words}</span>\n`;
 }
 return html;
}
// One page at a time between frames, after the pages themselves are drawn: eight pages of text at once held the
// window still for a moment when it opened.
async function paintDocumentText(viewer,stage,pages,request){
 for(const page of pages){
  await new Promise(resolve=>setTimeout(resolve));
  if(viewer._request!==request)return;
  const sheet=stage.querySelector(`[data-document-page="${page.page}"] .document-sheet`);
  if(!sheet||!page.runs?.length)continue;
  const layer=document.createElement('div');layer.className='document-text-layer';layer.innerHTML=documentTextLayerHtml(page);layer._page=page;sheet.append(layer);
 }
}
// The engine's own marking jumps whenever the pointer is between lines, since this text lies loose over a picture.
// So the app finds the nearest letter itself from the places of the words, and draws the marking as one bar a line.
function documentLinesOf(page){
 const lines=(page.runs||[]).map(run=>{
  const [x,y,w,h]=run.b;
  return {x,y,w,h,after:run.a,left:x,right:x+w,top:y-h*.08,bottom:y+h*1.08,words:run.w.map(([text,left,width])=>({text,left:x+left*w,width:width*w}))};
 });
 // A short line counts as wide as its paragraph, so a pointer beside it stays on it and does not slip to the next line.
 let start=0;
 for(let index=1;index<=lines.length;index++){
  const line=lines[index],before=lines[index-1];
  if(line&&line.y>before.y&&line.y-before.y<before.h*2.5&&line.x<before.x+before.w&&before.x<line.x+line.w){
   // Closely set lines meet exactly, so their marking is one even area. Lines with air between them keep it.
   if(line.y-before.y<before.h*1.6)before.bottom=line.top;
   continue;
  }
  const block=lines.slice(start,index),left=Math.min(...block.map(member=>member.x)),right=Math.max(...block.map(member=>member.x+member.w));
  for(const member of block){member.left=left;member.right=right}
  start=index;
 }
 return lines;
}
function documentCaretInLines(lines,x,y,ratio,advance){
 let line=null,distance=Infinity;
 for(const candidate of lines){
  if(!candidate.words?.length)continue;  // a line without words has no place for the caret
  const away=Math.max(candidate.y-y,y-candidate.y-candidate.h,0)+Math.max(candidate.left-x,x-candidate.right,0)*ratio;
  if(away<distance){line=candidate;distance=away}
 }
 if(!line)return null;
 let word=line.words[0];
 for(const candidate of line.words)if(x>=candidate.left)word=candidate;
 const reached=(x-word.left)/word.width*advance(word.text);
 let offset=0;
 for(let letters=1;letters<=word.text.length;letters++){
  if(Math.abs(advance(word.text.slice(0,letters))-reached)<Math.abs(advance(word.text.slice(0,offset))-reached))offset=letters;
 }
 return {line,word,offset};
}
function documentParagraph(lines,line){
 let first=lines.indexOf(line),last=first;
 while(first>0&&lines[first-1].after==='s')first--;
 while(last<lines.length-1&&lines[last].after==='s')last++;
 return [lines[first],lines[last]];
}
function documentLayerLines(layer){
 if(layer._lines)return layer._lines;
 const lines=documentLinesOf(layer._page),runs=layer.querySelectorAll('.document-text-run');
 lines.forEach((line,index)=>{line.element=runs[index];line.words.forEach((word,place)=>{word.node=runs[index].children[place].firstChild})});
 return layer._lines=lines;
}
function documentCaretAt(stage,clientX,clientY){
 let layer=null,box=null,distance=Infinity;
 for(const candidate of stage.querySelectorAll('.document-text-layer')){
  const rect=candidate.getBoundingClientRect(),away=Math.max(rect.top-clientY,clientY-rect.bottom,0);
  if(away<distance){layer=candidate;box=rect;distance=away}
  if(!away)break;
 }
 if(!layer)return null;
 const lines=documentLayerLines(layer),caret=documentCaretInLines(lines,(clientX-box.left)/box.width,(clientY-box.top)/box.height,box.width/box.height,documentAdvance);
 return caret&&{...caret,lines};
}
function documentMarkStart(event,stage){
 if(event.button||event.ctrlKey)return;
 const scroller=stage.closest('.presentation-stage,.image-viewer-stage')||stage;
 const start=documentCaretAt(stage,event.clientX,event.clientY);if(!start?.word.node)return;
 event.preventDefault();stage.focus({preventScroll:true});
 const selection=getSelection();
 if(event.detail===2){selection.setBaseAndExtent(start.word.node,0,start.word.node,start.word.text.trimEnd().length);return}
 if(event.detail>2){
  const [first,last]=documentParagraph(start.lines,start.line),begin=first.words[0],end=last.words.at(-1);
  if(begin?.node&&end?.node)selection.setBaseAndExtent(begin.node,0,end.node,end.text.length);return;
 }
 const keep=event.shiftKey&&selection.rangeCount&&stage.contains(selection.anchorNode);
 const anchorNode=keep?selection.anchorNode:start.word.node,anchorOffset=keep?selection.anchorOffset:start.offset;
 let x=event.clientX,y=event.clientY,timer=null;
 const mark=()=>{const caret=documentCaretAt(stage,x,y);if(caret?.word.node)selection.setBaseAndExtent(anchorNode,anchorOffset,caret.word.node,caret.offset)};
 // Holding the pointer at the edge of the view rolls the pages on, and the scrolling itself moves the marking along.
 const roll=()=>{
  const box=scroller.getBoundingClientRect(),over=y<box.top+12?y-box.top-12:y>box.bottom-12?y-box.bottom+12:0;
  if(over){scroller.scrollTop+=over/3;timer=setTimeout(roll,16)}else timer=null;
 };
 const move=moved=>{x=moved.clientX;y=moved.clientY;mark();if(timer===null)roll()};
 const stop=()=>{
  window.removeEventListener('mousemove',move);window.removeEventListener('mouseup',stop);window.removeEventListener('blur',stop);scroller.removeEventListener('scroll',mark);
  clearTimeout(timer);scroller.classList.remove('is-marking');
 };
 // Leaving the window while marking (⌘-Tab, a click in another app) ends it: no mouseup comes, and the view rolled on.
 window.addEventListener('mousemove',move);window.addEventListener('mouseup',stop);window.addEventListener('blur',stop);scroller.addEventListener('scroll',mark,{passive:true});
 scroller.classList.add('is-marking');mark();
}
function documentEdge(line,node,offset,otherwise){
 const word=line.words.find(candidate=>candidate.node===node);
 return word?word.left+word.width*documentAdvance(word.text.slice(0,offset))/Math.max(1,documentAdvance(word.text)):otherwise;
}
function documentRootOf(node){
 const element=node?.nodeType===1?node:node?.parentElement;
 return element?.closest('.document-stage,.presentation-slide-canvas')||null;
}
function documentPaintMarks(){
 const selection=getSelection();
 const range=selection?.rangeCount&&!selection.isCollapsed&&documentRootOf(selection.anchorNode)?selection.getRangeAt(0):null;
 for(const layer of document.querySelectorAll('.document-text-layer')){
  const touched=!!range&&range.intersectsNode(layer);
  if(!touched&&!layer._marked)continue;
  layer._marked=touched;
  for(const line of documentLayerLines(layer)){
   const from=touched&&range.intersectsNode(line.element)?documentEdge(line,range.startContainer,range.startOffset,line.x):1;
   const to=from<1?documentEdge(line,range.endContainer,range.endOffset,line.x+line.w):0;
   if(to<=from){if(line.bar)line.bar.hidden=true;continue}
   if(!line.bar){
    line.bar=document.createElement('div');line.bar.className='document-mark';
    line.bar.style.top=(line.top*100).toFixed(3)+'%';line.bar.style.height=((line.bottom-line.top)*100).toFixed(3)+'%';
    layer.before(line.bar);
   }
   line.bar.hidden=false;line.bar.style.left=(from*100).toFixed(3)+'%';line.bar.style.width=((to-from)*100).toFixed(3)+'%';
  }
 }
}
// Copied text reads as the document does: wrapped lines become one paragraph again, columns keep a tab.
function documentJoinRuns(parts){
 const between={s:' ',t:'\t',n:'\n'};let out='',previous=null;
 for(const part of parts){
  if(!part.text)continue;
  if(previous){
   const gap=between[previous.after]??' ';
   if(gap===' '&&/\p{L}-$/u.test(out)&&/^\p{Ll}/u.test(part.text))out=out.slice(0,-1);
   else out+=gap;
  }
  out+=part.text;previous=part;
 }
 return out.trim();
}
function documentCopy(event){
 const selection=getSelection();if(!selection||selection.isCollapsed||!selection.rangeCount)return;
 const root=documentRootOf(selection.anchorNode);if(!root)return;
 const range=selection.getRangeAt(0),parts=[];
 for(const run of root.querySelectorAll('.document-text-run')){
  if(!range.intersectsNode(run))continue;
  let text='';
  for(const word of run.children){
   if(!range.intersectsNode(word))continue;
   const node=word.firstChild;if(!node)continue;const value=node.data;
   text+=value.slice(range.startContainer===node?range.startOffset:0,range.endContainer===node?range.endOffset:value.length);
  }
  parts.push({text:text.trimEnd(),after:run.dataset.after});
 }
 if(!parts.length)return;
 event.clipboardData.setData('text/plain',documentJoinRuns(parts));event.preventDefault();
}
// Documents and slides share one way of marking, wherever they are shown.
let documentMarkRoot=null;
document.addEventListener('mousedown',event=>{
 const layer=event.target.closest?.('.document-text-layer');documentMarkRoot=layer?documentRootOf(layer):null;
 if(layer&&documentMarkRoot)documentMarkStart(event,documentMarkRoot);
});
document.addEventListener('selectionchange',documentPaintMarks);
document.addEventListener('copy',documentCopy);
document.addEventListener('keydown',event=>{
 if(!event.metaKey||event.key.toLowerCase()!=='a'||event.target.closest?.('input,textarea,[contenteditable],.presentation-summary-slot'))return;
 const root=documentMarkRoot?.isConnected?documentMarkRoot:document.querySelector('dialog[open] .document-stage,dialog[open] .presentation-slide-canvas');
 if(root?.querySelector('.document-text-layer')){event.preventDefault();getSelection().selectAllChildren(root)}
});
function paintDocumentZoom(viewer){
 viewer.style.setProperty('--document-zoom',documentZoom);
 const label=viewer.querySelector('[data-document-zoom-label]');if(label)label.textContent=Math.round(documentZoom*100)+' %';
}
// A workbook from Dokumenter in its own window, with the same read-only grid as a lesson's Excel material.
async function showSpreadsheetPreview(title,source){
 let viewer=document.getElementById('sheetViewer');
 if(!viewer){
  viewer=document.createElement('dialog');viewer.id='sheetViewer';viewer.className='document-viewer sheet-viewer';viewer.setAttribute('aria-labelledby','sheetTitle');
  viewer.innerHTML=`<header class="document-toolbar"><span class="document-badge" aria-hidden="true">${bookFormatIcon('Excel')}</span><h3 id="sheetTitle">Excel</h3><div class="document-tools"><button type="button" class="btn" data-sheet-open>${bookFormatIcon('Excel')}Åbn i Excel</button><button type="button" class="iconbtn" data-sheet-close aria-label="Luk">${ico('close')}</button></div></header><div class="sheet-stage"></div>`;
  document.body.appendChild(viewer);
  bindDocumentViewerClose(viewer,viewer.querySelector('[data-sheet-close]'));
  viewer.addEventListener('close',()=>{viewer._request=null;afterDocumentViewerClosed(viewer,()=>viewer.querySelector('.sheet-stage').replaceChildren())});
 }
 const request={};viewer._request=request;
 viewer.querySelector('#sheetTitle').textContent=title||'Excel';
 viewer.querySelector('[data-sheet-open]').onclick=async()=>{try{await api(...source.open)}catch(error){toast(error.message)}};
 const stage=viewer.querySelector('.sheet-stage');
 stage.innerHTML=`<div class="document-loading" role="status">${thinkDots()}Henter regnearket …</div>`;
 keepDocumentViewer(viewer);if(!viewer.open)viewer.showModal();
 try{
  const result=await api(source.preview[0],source.preview[1],180000);
  if(viewer._request!==request||!viewer.open)return;
  await documentViewerOpened(viewer);
  if(viewer._request!==request||!viewer.open)return;
  const reader=document.createElement('div');reader.className='module-excerpt-reader sheet-reader';reader.tabIndex=0;
  stage.replaceChildren(reader);mountSpreadsheetContent(reader,result.sheets);
 }catch(error){
  if(viewer._request!==request)return;
  stage.innerHTML=`<div class="document-loading" role="alert">${esc(error.message)} <button type="button" class="btn" data-sheet-retry>Prøv igen</button></div>`;
  stage.querySelector('[data-sheet-retry]').onclick=()=>showSpreadsheetPreview(title,source);
 }
}
// open: the call that opens the file itself in PowerPoint, like "Åbn i Word" and "Åbn i Excel" in the other viewers.
async function showPresentation(moduleUrl,url,load=null,open=null){
 let viewer=document.getElementById('presentationViewer');
 if(!viewer){
  viewer=document.createElement('dialog');viewer.id='presentationViewer';viewer.setAttribute('aria-labelledby','presentationTitle');
  viewer.innerHTML=`<header class="presentation-toolbar"><h3 id="presentationTitle">PowerPoint</h3><div class="document-tools"><button type="button" class="btn" data-presentation-open>${bookFormatIcon('PowerPoint')}Åbn i PowerPoint</button><button class="iconbtn" data-presentation-close aria-label="Luk præsentation">${ico('close')}</button></div></header><div class="presentation-summary-slot" tabindex="0" role="region" aria-label="Opsummering af PowerPoint"></div>${presentationContentMarkup()}`;
  document.body.appendChild(viewer);viewer.querySelector('[data-presentation-close]').onclick=()=>viewer.close();
  bindPressOutside(viewer,()=>viewer.close());
  viewer.addEventListener('close',()=>{viewer._request=null;viewer._slideResize?.disconnect();viewer._slideResize=null;viewer.querySelector('.presentation-stage').replaceChildren();viewer._paint=null;viewer._move=null});
 }
 viewer.querySelector('#presentationTitle').textContent='PowerPoint';
 // The window is reused: the button is set for every file, so it never opens the previous one.
 const office=viewer.querySelector('[data-presentation-open]');office.style.display=open?'':'none';office.disabled=false;
 office.onclick=async()=>{if(!open||office.disabled)return;office.disabled=true;try{await api(...open,120000)}catch(error){toast(error.message)}finally{office.disabled=false}};
 const module=savedModuleDetail({url:moduleUrl})||{url:moduleUrl},material=(module.links||[]).find(link=>link.url===url)||{url};
 viewer.dataset.readingSubject=module.subject||subjectName(subject(module));
 const summary=viewer.querySelector('.presentation-summary-slot');summary.innerHTML=load||isExamMaterial(material)?'':presentationSummaryControl(module,material);if(!load)bindPresentationSummaries(summary);
 if(!viewer.open)viewer.showModal();
 await mountPresentation(viewer,moduleUrl,url,load);
}
async function mountPresentation(viewer,moduleUrl,url,load=null){
 viewer._slideResize?.disconnect();viewer._slideResize=null;
 const request={};viewer._request=request;
 const stage=viewer.querySelector('.presentation-stage'),prev=viewer.querySelector('[data-slide-prev]'),next=viewer.querySelector('[data-slide-next]'),zoom=viewer.querySelector('[data-slide-zoom]'),count=viewer.querySelector('[data-slide-count]');
 if(!viewer._slideKeyBound){viewer._slideKeyBound=true;viewer.addEventListener('keydown',e=>{if(e.shiftKey||e.altKey||e.ctrlKey||e.metaKey||e.target?.closest('.presentation-summary-slot,.word-help,.word-help-action'))return;if(['ArrowLeft','ArrowRight','Home','End'].includes(e.key)&&viewer._move){e.preventDefault();viewer._move(e.key)}})}
 viewer._move=null;
 prev.disabled=next.disabled=zoom.disabled=true;count.textContent='';stage.innerHTML='<p role="status">Henter og klargør slides …</p>';
 try{
  const result=await (load?load():preparedMaterial('lectio-material-slides',moduleUrl,url));
  if(!viewer.isConnected||viewer._request!==request)return;
  if(!result.slides?.length)throw Error('PowerPointet indeholder ingen slides, der kan vises.');
  let current=0;const title=viewer.querySelector('#presentationTitle');if(title)title.textContent=materialDisplayTitle({title:result.name},'PowerPoint');
  const image=document.createElement('img'),frame=createPresentationSlideCanvas(image,viewer.dataset?.readingSubject||'');stage.replaceChildren(frame);
  const fit=()=>fitPresentationSlideCanvas(frame,stage,result.slides[current]);image.onload=fit;
  function paint(){if(typeof wordHelpClose==='function')wordHelpClose();image.src=result.slides[current].image;image.alt='Slide '+(current+1)+' af '+result.slides.length;paintPresentationTextLayer(frame,result.slides[current]);fit();count.textContent=(current+1)+' / '+result.slides.length;prev.disabled=current===0;next.disabled=current===result.slides.length-1;zoom.disabled=false}
  const enlarge=()=>{if(image.complete&&image.naturalWidth)showImageViewer(image)};zoom.onclick=enlarge;
  image.onerror=()=>{count.textContent='Sliden kunne ikke vises. Luk og prøv igen.'};
  prev.onclick=()=>{if(current>0){current--;paint()}};next.onclick=()=>{if(current<result.slides.length-1){current++;paint()}};
  viewer._move=key=>{current=key==='Home'?0:key==='End'?result.slides.length-1:Math.max(0,Math.min(result.slides.length-1,current+(key==='ArrowRight'?1:-1)));paint()};
  if(typeof ResizeObserver!=='undefined'){viewer._slideResize=new ResizeObserver(fit);viewer._slideResize.observe(stage)}paint();
 }catch(error){if(!viewer.isConnected||viewer._request!==request)return;stage.replaceChildren();const message=document.createElement('p');message.textContent=error.message;const retry=document.createElement('button');retry.className='btn';retry.textContent='Prøv igen';retry.onclick=()=>mountPresentation(viewer,moduleUrl,url,load);stage.append(message,retry)}
}


// Lectio login stays in the app-owned browser and never asks for a password here.
async function waitForAccountRestart(previous){
 if(accountRestarting)return;accountRestarting=true;
 history.replaceState(null,'','#login');
 const overlay=document.createElement('div');overlay.className='account-transition';overlay.setAttribute('role','status');
 overlay.textContent='Åbner dine oplysninger …';document.body.appendChild(overlay);
 document.querySelectorAll('dialog[open]').forEach(d=>d.close());
 for(let attempt=0;attempt<90;attempt++){
  await new Promise(resolve=>setTimeout(resolve,500));
  try{const response=await fetch('/health',{cache:'no-store'});if(response.ok){const value=await response.json();if(value.instance&&value.instance!==previous){location.reload();return}}}catch{}
 }
 overlay.innerHTML='<p>Det tager længere tid end forventet.</p><button class="btn">Prøv igen</button>';
 overlay.querySelector('button').onclick=()=>location.reload();
}
async function loadLogin(force=false){
 if(loginView.loading||accountRestarting)return;
 // The lock draws the login page while page keeps its own value: it is drawn again there too.
 const repaint=()=>{if(typeof lectioLockShown!=='undefined'&&lectioLockShown==='login')render();else if(page==='login')loginPage()};
 if(loginView.status&&!force)return;
 loginView.loading=true;loginView.error='';
 try{
  // The status first, and the school list by itself (7.12.2026): with Lectio slow or down the list never came, and the
  // login buttons stayed grey although the school is known from the last login.
  const status=await api('lectio-login-status',{},15000);
  loginView.status=status;instanceAtLoad=status.instance;
  if(status.notice)loginView.error=status.notice;  // Logout could not delete the login key from the Keychain.
  if(!loginView.school)loginView.school=status.school;
  if(!loginView.schools.length&&!loginView.schoolsLoading){
   loginView.schoolsLoading=true;
   api('lectio-login-schools',{},70000).then(catalog=>{loginView.schools=catalog.schools||[];loginView.schoolsError=''}).catch(e=>{loginView.schoolsError=e.message}).finally(()=>{loginView.schoolsLoading=false;if(!loginView.pending)repaint()});
  }
 }catch(e){loginView.error=e.message}
 finally{loginView.loading=false;repaint()}
}
// After "Log ud" the page's storage holds nothing of the account (page caches, drafts) but the display preferences, a
// preference the head script in index.html reads before the page is drawn; the next account cannot read the rest.
const ACCOUNT_KEPT_KEYS=['lectio-appearance'];
function forgetAccountStorage(){for(const store of [localStorage,sessionStorage])try{store.forget(ACCOUNT_KEPT_KEYS)}catch{}}
async function loginOperation(operation,body={}){
 if(loginView.pending)return;loginView.pending=true;loginView.error='';loginView.message='';loginPage();
 try{
  const result=await api('lectio-login-'+operation,body,60000);
  if(operation==='logout'){
   // The page starts afresh on the login page, without anything the account had left in its storage.
   forgetAccountStorage();history.replaceState(null,'','#login');location.reload();return;
  }
  if(result.restart){await waitForAccountRestart(result.instance);return}
  if(operation==='check'){loginView.check=result;loginView.message=`Forbindelsen virker. ${result.activities} aktiviteter er hentet fra Lectio.`;timetable=null;await loadSchedule({force:true})}
  else if(operation==='begin')loginView.message='Gennemfør login i Lectio-vinduet. Appen åbner dine oplysninger bagefter.';
  await loadLogin(true);await refresh(true);
 }catch(e){loginView.error=e.message}
 finally{loginView.pending=false;if(page==='login'&&!accountRestarting)loginPage()}
}
function loginSchoolOptions(v){
 const options=v.schools.filter(s=>!v.filter||s.Name.toLocaleLowerCase('da').includes(v.filter.toLocaleLowerCase('da'))||String(s.LectioAfdNo)===String(v.school));
 // Without the list the school of the last login still stands, so the login can be begun.
 if(!options.length)return v.school?`<option value="${esc(v.school)}" selected>Din skole fra sidste login</option>`:`<option value="">${v.schoolsError?'Skolelisten kunne ikke hentes':'Henter skoler …'}</option>`;
 return options.map(s=>`<option value="${esc(s.LectioAfdNo)}" ${String(s.LectioAfdNo)===String(v.school)?'selected':''}>${esc(s.Name)}</option>`).join('');
}
function loginPage(){
 if(accountRestarting)return;
 const v=loginView,status=v.status,connected=!!snapshot.state.connected,step=typeof lectioLogin!=='undefined'?lectioLogin.step:'',disabled=v.pending||!!snapshot.state.busy||step==='opening'||step==='checking';
 const known=!!snapshot.state.saved_student;
 // The student's own school is known at once; the button waits for no answer.
 if(known&&!v.school)v.school=String(snapshot.state.school||'');
 const school=v.schools.find(s=>String(s.LectioAfdNo)===String(v.school));
 const schools=`<div class="login-school"><label for="lectioSchoolSearch">Skole</label><input id="lectioSchoolSearch" type="search" placeholder="Søg efter din skole" value="${esc(v.filter)}" ${disabled?'disabled':''}><select id="lectioSchool" aria-label="Vælg skole" ${disabled?'disabled':''}>${loginSchoolOptions(v)}</select></div>`,
  username=`<button type="button" class="btn" id="lectioUsername" ${disabled||!v.school?'disabled':''}>Log ind med brugernavn</button>`;
 // The schools and the login's state arrive while the student is typing the school's name: the field keeps the cursor.
 const field=typeof document==='undefined'?null:document.activeElement,cursor=field?.id==='lectioSchoolSearch'?[field.selectionStart,field.selectionEnd]:null;
 const text=v.error||v.message||(step==='opening'?'Åbner Lectio-login …':step==='shown'?'Log ind i vinduet. Det lukker selv, når du er logget ind.':step==='checking'?'Logger ind …':v.loading?'Henter loginstatus …':snapshot.state.busy?'Venter på den igangværende hentning …':connected?'Din konto er forbundet til Lectio.':'');
 $('#content').innerHTML=`<section class="lectio-login-panel"><header><span class="login-symbol">${ico('lock')}</span><div><h2>${connected?'Din Lectio-konto':'Log ind på Lectio'}</h2><p>${connected?'Dine oplysninger og besvarelser hører til din egen profil.':'Du logger ind med MitID eller Unilogin på Lectios egen side.'}</p></div></header>
 ${connected?`<div class="login-account"><span class="login-state-dot"></span><div><strong>${esc(snapshot.state.lectio_name||'Logget ind')}</strong><span>${esc(school?.Name||'Lectio')}</span></div><span class="login-connected">Logget ind</span></div><div class="login-actions"><button type="button" class="btn" id="lectioLoginCheck" ${disabled?'disabled':''}>Kontrollér forbindelse</button><button type="button" class="btn login-logout" id="lectioLogout" ${disabled?'disabled':''}>Log ud</button></div>`:
 `${known?'':schools}<div class="login-actions"><button type="button" class="btn primary" id="lectioMitId" ${disabled||!v.school?'disabled':''}>Log ind</button>${known?'':username}</div>${known?`<p class="login-help">Du kan også bruge appen uden at logge ind. Så ser du det, der er gemt fra sidst.</p><details class="login-more" ${v.more?'open':''}><summary>Andre måder at logge ind på</summary>${schools}<div class="login-actions">${username}${typeof lectioLoginWindow==='function'&&lectioLoginWindow()?`<button type="button" class="btn" id="lectioBrowserLogin" ${disabled||!v.school?'disabled':''}>Log ind i et browservindue</button>`:''}</div></details>`:''}`}
 <div class="login-feedback ${v.error?'error':''}" role="status" aria-live="polite">${esc(text)}</div>
 ${connected?'<p class="login-help">Vil en anden bruge appen? Log ud først, og lad den anden logge ind med sin egen Lectio-profil.</p>':''}</section>`;
 const more=$('#content').querySelector?.('.login-more');if(more)more.ontoggle=()=>{v.more=more.open};
 // Should MitID not work in the app's own window, the app's browser is still there.
 if($('#lectioBrowserLogin'))$('#lectioBrowserLogin').onclick=()=>loginOperation('begin',{school:v.school,type:'mitId'});
 const begin=type=>{if(!lectioLoginOpen({school:v.school,type}))loginOperation('begin',{school:v.school,type})};
 const search=$('#lectioSchoolSearch');if(search)search.oninput=e=>{v.filter=e.target.value;const select=$('#lectioSchool');if(select)select.innerHTML=loginSchoolOptions(v)};
 if(cursor&&search&&!search.disabled){search.focus({preventScroll:true});search.setSelectionRange(...cursor)}
 const select=$('#lectioSchool');if(select)select.onchange=e=>{v.school=e.target.value};
 if($('#lectioMitId'))$('#lectioMitId').onclick=()=>begin('mitId');
 if($('#lectioUsername'))$('#lectioUsername').onclick=()=>begin('brugernavn');
 if($('#lectioLogout'))$('#lectioLogout').onclick=()=>loginOperation('logout');
 if($('#lectioLoginCheck'))$('#lectioLoginCheck').onclick=()=>loginOperation('check',{date:dateKey(new Date())});
 if(!v.status&&!v.loading&&!v.error)loadLogin();
}
// Focus rings only while the keyboard is used. WebKit also shows them after a click or when the window
// gets focus back (for example after a Word document is opened), which drew a blue frame around the module.
function bindKeyboardFocusRings(doc=document){
 if(doc.documentElement.dataset.focusRingsBound)return;
 doc.documentElement.dataset.focusRingsBound='1';
 doc.addEventListener('keydown',event=>{if(['Tab','ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].includes(event.key))doc.documentElement.classList.add('keyboard-nav')},true);
 doc.addEventListener('pointerdown',()=>doc.documentElement.classList.remove('keyboard-nav'),true);
}
if(typeof document!=='undefined'&&document.documentElement)bindKeyboardFocusRings();
