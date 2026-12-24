// The login window for a site, opened only when the student presses for it: "Log ind" on the context page
// (module-context.js), in the dictionary (training.js) and for a programme on MitCFU under "Det mangler" (below). The app never asks for a login by itself, and no answer
// waits for one. Signing in happens in the app's own login window; the app types nothing.
// The app's own login window (native/MaterialLogin.swift): it lies on top of the app and goes away again, so the
// student never leaves the app. Without it (the page opened in a browser) the server opens a browser window.
function materialLoginNative(){try{return globalThis.webkit?.messageHandlers?.lectioMaterialLogin||null}catch{return null}}
// Opens the login for a material. The server says whether the material may be opened and where; path is its own
// action for the place the student pressed.
async function materialLoginOpenWindow(path,moduleUrl,linkUrl,title=''){
 const native=materialLoginNative();
 const result=await api(path,{module_url:moduleUrl,url:linkUrl,...(native?{native:true}:{})},60000);
 if(result.native&&native)native.postMessage({action:'open',url:linkUrl,module_url:moduleUrl,title});
 return result;
}
// "Hent igen" and "Jeg er logget ind": the app's login window hands over the login it holds, and closes, before the lesson is read again.
// A press while the window is handing over (both buttons, or a double click) waits for that same handover.
let materialLoginHandedOver=null;
globalThis.materialLoginNativeFinished=()=>materialLoginHandedOver?.finish();
function materialLoginHandOver(){
 const native=materialLoginNative();if(!native)return Promise.resolve();
 if(materialLoginHandedOver)return materialLoginHandedOver.promise;
 const handover={};handover.promise=new Promise(resolve=>{handover.finish=()=>{if(materialLoginHandedOver===handover)materialLoginHandedOver=null;resolve()}});
 materialLoginHandedOver=handover;setTimeout(handover.finish,12000);try{native.postMessage({action:'finish'})}catch{handover.finish()}
 return handover.promise;
}
// The login window closes by itself when the student is signed in, and the server reads the lesson again.
// This waits for that: true when it has happened, false when the wait is given up (alive() says no, or time is up).
async function materialLoginSignedIn(url,alive=()=>true,minutes=15){
 const end=Date.now()+minutes*60000;
 while(Date.now()<end){
  await new Promise(resolve=>setTimeout(resolve,2000));
  if(!alive())return false;
  try{const state=await api('lectio-material-login-progress',{url},15000);if(state.done){if(state.error)toast(state.error);return true}}catch{}
 }
 return false;
}
// The name a material is shown by. A teacher's bare link has its address as title: the site and the page say enough.
function materialLoginName(link){
 const title=String(link?.title||'').trim();if(title&&!/^https?:\/\//i.test(title))return title;
 try{const at=new URL(title||link.url),path=at.pathname.replace(/\/+$/,'');return at.hostname.replace(/^www\./,'')+(path.length>48?path.slice(0,47)+'…':path)}catch{return title||'Materialet'}
}
// "Det mangler": a TV programme on MitCFU that the task names can be read when the student signs in there. The offer
// stands under the gaps; signed in, the app reads what is said in the programme and makes the task again.
async function filmLoginOffer(url,report){
 if(!report||document.documentElement.dataset.device==='phone')return;
 let state;try{state=await api('lectio-film-logins',{module_url:url},15000)}catch{return}
 const film=state.films?.[0];if(!film||!report.isConnected)return;
 const names=state.films.map(f=>'»'+f.title+'«').join(' og '),box=document.createElement('section');
 box.className='missing-login';
 box.innerHTML=`<p>${esc(names)} ligger på MitCFU. Log ind dér med dit Unilogin, så læser appen, hvad der bliver sagt i udsendelsen, og laver opgaven igen.</p><button type="button" class="btn primary">Log ind på MitCFU</button>`;
 report.append(box);
 const text=box.querySelector('p'),button=box.querySelector('button');
 button.onclick=()=>filmLogin(url,film,button,message=>{if(box.isConnected)text.textContent=message;else toast(message)});
}
async function filmLogin(url,film,button,say){
 button.disabled=true;
 try{await materialLoginOpenWindow('lectio-film-login',url,film.url,'MitCFU')}
 catch(e){say(e.message||'Loginvinduet kunne ikke åbnes.');button.disabled=false;return}
 say('Log ind i vinduet. Det lukker selv, når du er logget ind.');
 // The window may be closed without a login: the button can be pressed again while the app waits.
 const press=button.filmPress=(button.filmPress||0)+1;setTimeout(()=>{if(button.filmPress===press)button.disabled=false},4000);
 if(!await materialLoginSignedIn(film.url,()=>button.filmPress===press))return;
 button.disabled=true;
 let state;try{state=await api('lectio-film-logins',{module_url:url},15000)}catch(e){say(e.message);button.disabled=false;return}
 if((state.films||[]).some(f=>f.url===film.url)){say('MitCFU bad om login igen, så udsendelsen er ikke læst. Prøv igen.');button.disabled=false;return}
 const unread=(state.unread||[]).find(f=>f.url===film.url);
 if(unread){button.remove();say('Du er logget ind, men udsendelsen kan ikke læses: '+unread.error);return}
 button.remove();
 const tasks=filmTasks(url,film);
 if(!tasks.length){say('Udsendelsen er læst. Lav opgaven igen for at få den med.');return}
 say('Udsendelsen er læst. Appen laver opgaven igen med den.');
 for(const task of tasks)await makeModuleTask(url,task);
}
// The tasks to make again: those whose gaps name the programme or MitCFU; a lesson's only task needs no such note.
function filmTasks(url,film){
 const tasks=moduleDisplayTaskGroups(url).map(g=>g.task).filter(t=>t.display_title||t.title),full=t=>t.display_title||t.title;
 if(tasks.length===1)return [moduleTaskKey(tasks[0])];
 const name=film.title.replace(/ \(afsnit \d+\)$/,'').toLowerCase();
 const groups=missingReportGroups(missingNotes(moduleAnswerItem(url)),[...new Set(tasks.map(full))]);
 const about=new Set(groups.filter(g=>g.items.some(i=>/mitcfu/i.test(i.text)||i.text.toLowerCase().includes(name))).map(g=>g.title));
 return tasks.filter(t=>about.has(full(t))).map(moduleTaskKey);
}
