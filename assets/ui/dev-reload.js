// Udviklingstilstanden i træningskopien (lectio_core/app/dev_reload.py). Kun med i siden, når LECTIO_DEV=1 og en
// testprofil er sat; i den rigtige app findes denne fil ikke i siden. Siden spørger /health hver halve sekund:
// ændrede stilark skiftes ud med det samme, ændret JavaScript eller en genstartet Python genindlæser siden på den side,
// man var på. Kopien viser kun Træning og Træningens egne sider (se "Kun Træning" herunder).
(()=>{
 window.lectioDevReady=true;  // Sikkerhedsnettet i <head> (dev_reload.head_script) ved så, at app.js kører.
 if(typeof LECTIO_DEV_BUILT==='undefined'||typeof NOTCH_EMBED!=='undefined'&&NOTCH_EMBED)return;
 const PAGE='lectio-dev-page',SCROLL='lectio-dev-scroll';
 const seen={...LECTIO_DEV_BUILT};
 let checking=false,downSince=0,badge=null,badgeTimer=0,pending=null;
 const read=key=>{try{return sessionStorage.getItem(key)}catch{return null}};
 const scroller=()=>document.querySelector('.main')||document.scrollingElement;
 function remember(){
  try{sessionStorage.setItem(PAGE,page);sessionStorage.setItem(SCROLL,String(scroller()?.scrollTop||0))}catch{}
 }
 function show(text,{flash=false}={}){
  if(!badge){
   badge=document.createElement('div');badge.setAttribute('role','status');
   badge.style.cssText='position:fixed;right:16px;bottom:16px;z-index:2147483647;padding:7px 12px;border-radius:999px;'+
    'background:rgba(20,24,33,.88);color:#fff;font:600 12px/1.3 -apple-system,system-ui,sans-serif;pointer-events:none;'+
    'box-shadow:0 4px 14px rgba(0,0,0,.18);max-width:420px';
   document.body.appendChild(badge);
  }
  badge.textContent=text;clearTimeout(badgeTimer);
  if(flash)badgeTimer=setTimeout(hide,1100);
 }
 function hide(){clearTimeout(badgeTimer);badge?.remove();badge=null}
 function reload(text){remember();show(text);location.reload()}
 async function swapStyles(){
  const html=await (await fetch('/',{cache:'no-store'})).text();
  const href=new DOMParser().parseFromString(html,'text/html').querySelector('link[rel="stylesheet"]')?.getAttribute('href');
  const old=[...document.querySelectorAll('link[rel="stylesheet"]')].pop();
  if(!href||!old)return reload('Genindlæser …');
  if(old.getAttribute('href')===href)return;
  const fresh=old.cloneNode();fresh.setAttribute('href',href);
  // Det gamle stilark bliver, til det nye er hentet, så siden ikke blinker uden stil.
  fresh.onload=()=>{document.querySelectorAll('link[rel="stylesheet"]').forEach(link=>{if(link!==fresh)link.remove()})};
  old.after(fresh);
  show('CSS opdateret',{flash:true});
 }
 async function check(){
  if(checking)return;checking=true;
  try{
   const value=await (await fetch('/health',{cache:'no-store'})).json(),dev=value.dev||{};
   if(downSince){downSince=0;hide()}
   // Genindlæs først, når den nye tilstand har stået stille i 1,5 s (fire svar i træk). Gemmes en Python-fil samtidig,
   // når overvågningen at stoppe serveren, før siden henter sine filer fra den (ellers stod siden uden CSS og JS).
   const restarted=value.instance!==seen.instance,edited=!!dev.js&&dev.js!==seen.js;
   if(restarted||edited){
    const key=value.instance+'|'+dev.js;
    if(pending?.key!==key){pending={key,count:1};show(restarted?'Python er genstartet …':'JavaScript ændret …');return}
    if(++pending.count<4)return;
    return reload('Genindlæser …');
   }
   pending=null;
   if(dev.css&&dev.css!==seen.css){seen.css=dev.css;await swapStyles()}
  }catch{
   pending=null;downSince=downSince||Date.now();
   const seconds=(Date.now()-downSince)/1000;
   if(seconds>1.2)show(seconds<20?'Python genstarter …':'Python svarer ikke. Se Terminal-vinduet: måske en fejl i koden. Gem rettelsen, så starter den igen.');
  }finally{checking=false}
 }
 // Kun Træning (brugeren 6.12.2026: "den skal helt isoleres til kun at vise træning sektionen"). Hovedmenuen,
 // søgefeltet, ⌘K og ⌘1-9 er væk, og andre sider kan ikke åbnes. Træningens egne veje videre virker stadig og har en
 // knap tilbage: Eksamen (fra Eksamenssæt), Billedbeskrivelser og Forbindelser (Forbind AI).
 const OWN=new Set(['training','exams','billedbeskrivelser','connections']);
 const allowed=name=>OWN.has(name);
 document.documentElement.classList.add('dev-training-only');
 const style=document.createElement('style');style.id='devTrainingOnly';
 style.textContent='.dev-training-only .shell>.sidebar,.dev-training-only .topbar,.dev-training-only .connections,'+
  '.dev-training-only #mainactions,.dev-training-only #demoNotice,.dev-training-only .statusbar{display:none!important}'+
  '.dev-training-away .main{padding-top:46px!important}'+
  '.dev-training-only .shell{display:block!important}'+
  '.dev-training-only .main{margin-left:0!important;padding-left:0!important;max-width:none!important}'+
  '.dev-training-only .main>.page{max-width:none!important;width:auto!important}'+
  '#devTrainingBack{position:fixed;left:14px;top:12px;z-index:2147483646;display:flex;align-items:center;gap:4px;'+
  'padding:6px 12px 6px 9px;border:1px solid rgba(0,0,0,.1);border-radius:999px;background:rgba(255,255,255,.92);'+
  'color:#1f2430;font:600 13px/1.2 -apple-system,system-ui,sans-serif;cursor:pointer;box-shadow:0 2px 10px rgba(0,0,0,.08)}';
 document.head.appendChild(style);
 function backButton(){
  let button=document.getElementById('devTrainingBack');
  document.documentElement.classList.toggle('dev-training-away',page!=='training');
  if(page==='training'){button?.remove();return}
  if(button)return;
  button=document.createElement('button');button.type='button';button.id='devTrainingBack';button.textContent='‹ Træning';
  button.onclick=()=>navigate('training');document.body.appendChild(button);
 }
 const realNavigate=navigate,realRender=render;
 navigate=function(name,...rest){return realNavigate.call(this,allowed(name)?name:'training',...rest)};
 render=function(...args){if(!allowed(page))page='training';const result=realRender.apply(this,args);backButton();return result};
 if(typeof togglePalette==='function')togglePalette=()=>false;
 // Siden, man var på (første gang: Træning), og hvor langt nede man var.
 const stored=read(PAGE),wanted=allowed(stored)?stored:'training',top=Number(read(SCROLL)||0);
 if(typeof navigate==='function'&&page!==wanted)navigate(wanted);
 if(top>0)for(const delay of [250,800,1600])setTimeout(()=>{const box=scroller();if(box&&box.scrollTop<top)box.scrollTop=top},delay);
 setInterval(check,500);setInterval(remember,1000);
 addEventListener('pagehide',remember);
})();
