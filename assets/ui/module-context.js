// Indstillinger → Kontekst: a day and its modules. One click copies everything the app has read for a module
// (the teacher's note, homework and every material) as text, built by the server. Each module is also checked for
// materials that could not be read; those are listed with a way to sign in on the material's site and read it again.
// The tab starts on the day chosen in the timetable; its arrows only move the tab, never the timetable.
const moduleContextInfo=new Map();  // module url → {missing,materials,error} from its latest context
const moduleContextDays=new Map();  // date → a day fetched for this tab (a week the timetable has not shown)
const moduleContextBusy=new Map(),moduleContextPending=new Map();  // module url → 'check' | 'copy' | 'fresh' while its context is being built
let moduleContextDate=null,moduleContextSeen='',moduleContextChecking=false;
function moduleContextCurrent(){
 const seen=dateKey(new Date(selectedDate));
 // A new day chosen in the timetable is the day to show; until then the tab keeps its own.
 if(!moduleContextDate||moduleContextSeen!==seen){moduleContextSeen=seen;moduleContextDate=new Date(selectedDate)}
 return moduleContextDate;
}
function moduleContextDay(){
 const date=moduleContextCurrent(),key=dateKey(date);
 const day=(typeof timetable!=='undefined'&&timetable?.days||[]).find(d=>d.date===key)||moduleContextDays.get(key);
 // Only real lessons have material to copy: an exam or an activity without its own page has none.
 const events=day&&Array.isArray(day.events)?day.events.filter(m=>/\/aktivitet\//.test(String(m.url||''))&&/[?&]absid=/.test(String(m.url||''))).sort((a,b)=>(timeMinutes(a.start)||0)-(timeMinutes(b.start)||0)):null;
 return {date,key,events,error:day?.error||'',known:!!day};
}
// School days only: the arrows step over the weekend.
function moduleContextStep(date,step){const next=new Date(date);do next.setDate(next.getDate()+step);while([0,6].includes(next.getDay()));return next}
// Going to a day (its arrow, "I dag", "Prøv igen") asks once more for one that could not be fetched.
function moduleContextGo(date){
 moduleContextCurrent();moduleContextDate=new Date(date);
 const key=dateKey(moduleContextDate);if(moduleContextDays.get(key)?.error)moduleContextDays.delete(key);
 moduleContextPage();
}
async function moduleContextFetchDay(key){
 if(moduleContextFetchDay.busy?.has(key))return;
 (moduleContextFetchDay.busy||=new Set()).add(key);
 try{
  const result=await api('lectio-schedule',{date:key,fetch:true},60000);
  (result.days||[]).forEach(day=>moduleContextDays.set(day.date,day));
  if(!moduleContextDays.has(key))moduleContextDays.set(key,result.error||result.available===false?{date:key,events:null,error:result.error||'Skemaet kunne ikke hentes.'}:{date:key,events:[]});
 }catch(e){moduleContextDays.set(key,{date:key,events:null,error:e.message||'Skemaet kunne ikke hentes.'})}
 finally{moduleContextFetchDay.busy.delete(key);if(page==='module-context')moduleContextPage()}
}
function moduleContextTime(m){return m.time_text||(m.start&&m.end?m.start+'–'+m.end:'')}
function moduleContextTitle(m){const text=scheduleEventText(m);return [text.course,text.topic].filter(Boolean).join(' · ')||m.title||'Modul'}
function moduleContextRow(m,i){
 const text=scheduleEventText(m),info=moduleContextInfo.get(m.url),busy=moduleContextBusy.get(m.url),missing=info?.missing||[];
 const [tone,status]=busy==='check'?['busy','Tjekker …']:info?.error?['warn','Kunne ikke hentes']:missing.length?['warn',`Mangler ${missing.length}`]:info?.materials?['ok','Alt læst']:m.cancelled?['off','Aflyst']:['',''];
 const working=busy==='copy'||busy==='fresh';
 const row=connectionRow({icon:ico('calendar'),name:moduleContextTitle(m),tone,status,text:esc([moduleContextTime(m),text.teacher,text.room].filter(Boolean).join(' · ')),
  actions:`<button type="button" class="btn" data-context-copy="${i}" ${working?'disabled':''}>${busy==='copy'?'Henter …':'Kopiér kontekst'}</button>`});
 if(!info?.error&&!missing.length)return row;
 const again=`<button type="button" class="btn" data-context-fresh="${i}" ${working?'disabled':''}>${busy==='fresh'?'Henter …':'Hent igen'}</button>`;
 if(info.error)return row+`<div class="module-context-missing"><div class="module-context-missing-foot"><small>${esc(info.error)}</small>${again}</div></div>`;
 return row+`<div class="module-context-missing"><ul>${missing.map((item,j)=>`<li><span><strong>${esc(materialLoginName(item))}</strong><small>${esc(item.error)}</small></span>${item.login?`<button type="button" class="btn" data-context-login="${i}:${j}">Log ind</button>`:''}</li>`).join('')}</ul>
  <div class="module-context-missing-foot"><small>${missing.some(item=>item.login)?'Log ind på materialets side i det vindue, der åbner. Vinduet lukker selv, når du er logget ind, og materialet læses med dit login.':'Tryk Hent igen for at læse modulet fra Lectio en gang til.'}</small>${again}</div></div>`;
}
function moduleContextPage(){
 const root=$('#content');if(!root)return;
 const {date,key,events,error,known}=moduleContextDay(),today=key===dateKey(new Date());
 const day=date.toLocaleDateString('da-DK',{weekday:'long',day:'numeric',month:'long'}),heading=day[0].toLocaleUpperCase('da')+day.slice(1)+(today?' · i dag':'');
 let body;
 if(!events){
  // A day the timetable has not shown yet is fetched once and drawn when it arrives.
  body=`<p class="conn-note module-context-empty">${known?esc(error||'Dagens moduler kunne ikke hentes.'):'Henter dagens moduler …'}</p>${moduleContextDays.get(key)?.error?'<button type="button" class="btn" data-context-again>Prøv igen</button>':''}`;
  if(!known)moduleContextFetchDay(key);
 }else if(!events.length)body='<p class="conn-note module-context-empty">Der er ingen moduler denne dag.</p>';
 else body=`<div class="conn-group">${events.map(moduleContextRow).join('')}</div>`;
 const scroll=document.scrollingElement?.scrollTop;
 root.innerHTML=`<div class="module-context"><div class="module-context-head"><button type="button" class="btn" data-context-day="-1" aria-label="Forrige dag">${ico('left')}</button><h3 class="conn-section">${esc(heading)}</h3><button type="button" class="btn module-context-next" data-context-day="1" aria-label="Næste dag">${ico('left')}</button>${today?'':'<button type="button" class="btn" data-context-today>I dag</button>'}</div>${body}<p class="conn-note">Kopien indeholder lærerens note, lektier og alt det materiale, appen har læst for modulet. Mangler der noget, står det under modulet.</p></div>`;
 if(scroll!==undefined)document.scrollingElement.scrollTop=scroll;
 root.querySelectorAll('[data-context-day]').forEach(b=>b.onclick=()=>moduleContextGo(moduleContextStep(date,Number(b.dataset.contextDay))));
 root.querySelectorAll('[data-context-today]').forEach(b=>b.onclick=()=>moduleContextGo(new Date()));
 root.querySelectorAll('[data-context-again]').forEach(b=>b.onclick=()=>moduleContextGo(date));
 root.querySelectorAll('[data-context-copy]').forEach(b=>b.onclick=()=>moduleContextCopy(events[Number(b.dataset.contextCopy)],date));
 root.querySelectorAll('[data-context-fresh]').forEach(b=>b.onclick=()=>moduleContextFresh(events[Number(b.dataset.contextFresh)],date));
 // A login button acts on the material it shows, and only while that still stands as missing: the list can be older
 // than what is known (the login question in a module window may have read the material meanwhile). Else it is drawn anew.
 const drawn=(events||[]).map(m=>moduleContextInfo.get(m.url)?.missing||[]);
 root.querySelectorAll('[data-context-login]').forEach(b=>b.onclick=()=>{
  const [i,j]=b.dataset.contextLogin.split(':').map(Number),item=drawn[i]?.[j];
  if(!item||!(moduleContextInfo.get(events[i].url)?.missing||[]).some(now=>now.url===item.url&&now.login)){toast('Materialet står ikke længere som manglende.');return moduleContextPage()}
  return moduleContextLogin(b,events[i],item);
 });
 if(events?.length)moduleContextCheck();
}
function moduleContextRepaint(){if(page==='module-context')moduleContextPage()}
// One module's context from the server; what it is missing is remembered for the list.
function moduleContextRequest(m,date,kind,fresh=false){
 const text=scheduleEventText(m);
 const when=[date.toLocaleDateString('da-DK',{weekday:'long',day:'numeric',month:'long',year:'numeric'}),moduleContextTime(m)].filter(Boolean).join(', ');
 moduleContextBusy.set(m.url,kind);
 // A copy pressed while the check is reading the same lesson uses that reading instead of starting a second.
 let reading=!fresh&&moduleContextPending.get(m.url);
 if(!reading){
  reading=api('module-context',{url:m.url,when,teacher:text.teacher||m.teacher||'',room:text.room||m.room||'',...(fresh?{fresh:true}:{})});
  if(!fresh){moduleContextPending.set(m.url,reading);reading.catch(()=>{}).finally(()=>{if(moduleContextPending.get(m.url)===reading)moduleContextPending.delete(m.url)})}
 }
 return reading
  .then(result=>{moduleContextInfo.set(m.url,{missing:result.missing||[],materials:result.materials||0,error:''});return result},
        e=>{if(kind!=='copy'||!moduleContextInfo.has(m.url))moduleContextInfo.set(m.url,{missing:[],materials:0,error:e.message||'Konteksten kunne ikke hentes.'});throw e})
  .finally(()=>{if(moduleContextBusy.get(m.url)===kind)moduleContextBusy.delete(m.url)});
}
// The shown day's modules are looked through one at a time for materials that could not be read.
async function moduleContextCheck(){
 if(moduleContextChecking)return;
 moduleContextChecking=true;
 try{
  while(page==='module-context'){
   const {date,events}=moduleContextDay(),m=(events||[]).find(m=>!moduleContextInfo.has(m.url)&&!moduleContextBusy.has(m.url));
   if(!m)break;
   const request=moduleContextRequest(m,date,'check');moduleContextRepaint();
   try{await request}catch{}
   moduleContextRepaint();
  }
 }finally{moduleContextChecking=false}
}
async function moduleContextCopy(m,date){
 const title=moduleContextTitle(m),request=moduleContextRequest(m,date,'copy');
 let copied=false;
 // WebKit only lets a page write to the clipboard during the click itself, and the material takes a while to
 // read. The text is therefore handed over as a promise now and filled in when the server answers.
 let write=Promise.resolve();
 try{write=navigator.clipboard.write([new ClipboardItem({'text/plain':request.then(result=>new Blob([result.text],{type:'text/plain'}))})]).then(()=>{copied=true},()=>{})}catch{}
 moduleContextRepaint();
 try{
  const result=await request;await write;
  const lacking=(result.missing||[]).length,note=lacking?` ${lacking===1?'Ét materiale':lacking+' materialer'} mangler og står under modulet.`:'';
  if(copied)toast(`Konteksten for ${title} er kopieret (${result.characters.toLocaleString('da-DK')} tegn).${note}`);
  else moduleContextShow(title,result.text);
 }catch(e){await write;toast(e.message||'Konteksten kunne ikke hentes.')}
 moduleContextRepaint();
}
// After signing in to a material's site: the lesson is read from Lectio again, and the list shows what is still missing.
async function moduleContextFresh(m,date){
 if(typeof materialLoginHandOver==='function')await materialLoginHandOver();
 const request=moduleContextRequest(m,date,'fresh',true);moduleContextRepaint();
 try{const result=await request,lacking=(result.missing||[]).length;toast(lacking?`${lacking===1?'Ét materiale':lacking+' materialer'} mangler stadig.`:'Alt materiale er læst. Konteksten er klar til at kopiere.')}
 catch(e){toast(e.message||'Modulet kunne ikke hentes igen.')}
 moduleContextRepaint();
}
async function moduleContextLogin(button,m,item){
 button.disabled=true;
 let opened=false;
 try{const result=await materialLoginOpenWindow('lectio-context-login',m.url,item.url,item.title||'');opened=true;toast(result.message||'Log ind i det åbnede vindue. Det lukker selv, når du er logget ind.')}
 catch(e){toast(e.message||'Loginvinduet kunne ikke åbnes.')}
 finally{if(button.isConnected)button.disabled=false}
 // The window closes by itself when the student is signed in, and the lesson is read again: the list is shown anew.
 if(opened&&await materialLoginSignedIn(item.url,()=>page==='module-context')){
  try{const result=await moduleContextRequest(m,moduleContextCurrent(),'check'),lacking=(result.missing||[]).length;toast(lacking?`Du er logget ind. ${lacking===1?'Ét materiale':lacking+' materialer'} mangler stadig.`:'Du er logget ind, og alt materiale er læst.')}catch{}
  moduleContextRepaint();
 }
}
// The clipboard refused (the click was too long ago): the text is shown, and a new click copies it.
function moduleContextShow(title,text){
 showDialog('Kontekst · '+title,`<section class="module-context-dialog"><textarea readonly spellcheck="false" aria-label="Modulets kontekst">${esc(text)}</textarea><div class="module-context-dialog-actions"><button type="button" class="btn primary" id="moduleContextCopyAgain">Kopiér</button></div></section>`);
 const area=$('#detailBody textarea');
 $('#moduleContextCopyAgain').onclick=async()=>{
  try{await navigator.clipboard.writeText(text);toast('Konteksten er kopieret.')}
  catch{area.focus();area.select();toast(document.execCommand('copy')?'Konteksten er kopieret.':'Teksten er markeret. Tryk ⌘C for at kopiere.')}
 };
}
