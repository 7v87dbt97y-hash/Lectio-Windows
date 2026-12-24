// Indstillinger → Automatik: the weeks the app works on by itself. Choosing a week is all it takes: the server reads
// the timetable and every lesson from Lectio and answers the tasks. Status comes from the server; nothing runs here.
let automationSeq=0,automationState=null,automationMore=0,automationPastMore=0,automationPastOpen=null,automationTimer=null,automationPainted='';
const AUTOMATION_DAYS=[[0,'Man'],[1,'Tir'],[2,'Ons'],[3,'Tor'],[4,'Fre']];
const AUTOMATION_UPCOMING=6,AUTOMATION_PAST=12,AUTOMATION_PAST_STEP=26;
const AUTOMATION_RECHECK=[[6,'Hver 6. time'],[24,'Én gang om dagen'],[0,'Aldrig, kun første gang']];
function automationMonday(offset){
 const monday=new Date(scheduleWeekKey(new Date())+'T12:00:00');
 monday.setDate(monday.getDate()+offset*7);return monday;
}
function automationRange(monday){
 const friday=new Date(monday);friday.setDate(friday.getDate()+4);
 const month=d=>d.toLocaleDateString('da-DK',{month:'short'}).replace('.','');
 // Far back the same week number comes again: another year says which it is.
 const year=friday.getFullYear()===new Date().getFullYear()?'':' '+friday.getFullYear();
 return (monday.getMonth()===friday.getMonth()?`${monday.getDate()}.–${friday.getDate()}. ${month(friday)}`:`${monday.getDate()}. ${month(monday)} – ${friday.getDate()}. ${month(friday)}`)+year;
}
// Nearest first: this week, then the coming weeks in order; earlier weeks count backwards in their own group.
// `reach` is how far back the oldest chosen week lies: a chosen week is always on the list, or it could not be turned off.
function automationWeekOffsets(more=0,pastMore=0,reach=0){
 return {upcoming:Array.from({length:AUTOMATION_UPCOMING+more},(_,i)=>i+1),past:Array.from({length:Math.max(AUTOMATION_PAST+pastMore,reach)},(_,i)=>-i-1)};
}
function automationWeeksBack(weeks){
 const thisWeek=automationMonday(0),oldest=weeks.reduce((first,week)=>week<first?week:first,dateKey(thisWeek));
 return Math.round((thisWeek-new Date(oldest+'T12:00:00'))/(7*24*3600*1000));
}
function automationProgressHtml(done,total){
 return total?`<span class="auto-bar" role="progressbar" aria-valuemin="0" aria-valuemax="${total}" aria-valuenow="${done}"><span style="width:${Math.round(100*done/total)}%"></span></span>`:'';
}
function automationWeekStatus(status,paused){
 const done=status?.done||0,total=status?.total||0,count=`${done} af ${total} moduler færdige`;
 if(paused&&status?.phase!=='done')return {tone:'warn',text:'På pause'+(total?' · '+count:''),done,total};
 switch(status?.phase){
  case 'checking':
   if(!status.reading)return {tone:'off',text:'Venter på tur',done:0,total:0};
   return {tone:'busy',text:status.modules_found?`Læser moduler … ${status.modules_read} af ${status.modules_found}`:'Læser ugens skema …',done:0,total:0};
  case 'working':return {tone:'busy',text:count,done,total};
  case 'attention':return {tone:'warn',text:status.label+(total?' · '+count:''),done,total};
  case 'done':return {tone:'ok',text:'Alt er færdigt',done,total};
  case 'empty':return {tone:'off',text:'Ingen opgaver i ugen',done:0,total:0};
  case 'idle':return {tone:done&&done===total?'ok':'off',text:total?count:'Ikke kontrolleret endnu',done,total};
  default:return {tone:'off',text:'Starter, når Lectio er forbundet',done:0,total:0};
 }
}
function automationSummary(state){
 const weeks=state.automation_plan?.weeks||[],all=Object.values(state.plan_status||{});
 if(!weeks.length)return {tone:'off',title:'Ingen uger valgt',text:'Slå en uge til herunder, så henter appen selv indholdet og går i gang.',done:0,total:0};
 const total=all.reduce((n,s)=>n+(s.total||0),0),done=all.reduce((n,s)=>n+(s.done||0),0),issues=all.reduce((n,s)=>n+(s.issues||0)+(s.scan_errors||0),0);
 // While a chosen week is still being read, the total is not known yet: no number that would grow is shown.
 const finding=all.some(s=>s.phase==='checking');
 const count=weeks.length===1?'1 uge valgt':weeks.length+' uger valgt',modules=finding?' · Finder opgaver …':total?` · ${done} af ${total} moduler færdige`:'';
 const result=(tone,title)=>({tone,title,text:count+modules,done:finding?0:done,total:finding?0:total});
 if(state.paused)return result('warn','Automatik er på pause');
 if(all.some(s=>['checking','working'].includes(s.phase)))return result('busy','Automatik arbejder');
 if(issues)return result('warn',issues===1?'Ét modul kræver handling':issues+' moduler kræver handling');
 return result('ok','Automatik er slået til');
}
function automationWeekRow(state,offset,badge=''){
 const monday=automationMonday(offset),key=dateKey(monday),on=(state.automation_plan?.weeks||[]).includes(key);
 const status=on?automationWeekStatus(state.plan_status?.[key],state.paused):null;
 // The week's name is a link to that week in the timetable.
 return `<li class="auto-row" data-on="${on}"><button type="button" class="auto-row-name" data-auto-open="${key}" aria-label="Gå til uge ${weekNumber(monday)} i skemaet"><strong>Uge ${weekNumber(monday)}${badge?`<em class="conn-pill busy">${badge}</em>`:''}<span class="auto-row-go" aria-hidden="true">${ico('arrow')}</span></strong><small>${esc(automationRange(monday))}</small></button>
  <div class="auto-row-status">${status?`<small data-tone="${status.tone}">${esc(status.text)}</small>${automationProgressHtml(status.done,status.total)}`:''}</div>
  <div class="auto-row-actions">${on?`<button type="button" class="btn" data-auto-report="${key}">Se opgaver</button>`:''}<button type="button" class="answers-auto-switch" data-auto-week="${key}" role="switch" aria-checked="${on}" aria-label="Automatik i uge ${weekNumber(monday)}"><span aria-hidden="true"></span></button></div></li>`;
}
// Whether the Mac tells of new hand-ins; null until it is known (the server side is lectio_core/study).
let automationNotices=null;
function automationPageHtml(state){
 const plan=state.automation_plan||{weeks:[],weekdays:[0,1,2,3,4],recheck_hours:6},automatic=state.day_automation!==false;
 const summary=automationSummary(state),offsets=automationWeekOffsets(automationMore,automationPastMore,automationWeeksBack(plan.weeks));
 const thisWeek=automationMonday(0),pastChosen=plan.weeks.filter(week=>week<dateKey(thisWeek)).length;
 const pastOpen=automationPastOpen===null?pastChosen>0:automationPastOpen;
 const days=AUTOMATION_DAYS.map(([day,label])=>`<button type="button" class="auto-day" data-auto-day="${day}" aria-pressed="${plan.weekdays.includes(day)}">${label}</button>`).join('');
 const recheck=AUTOMATION_RECHECK.map(([hours,label])=>`<option value="${hours}" ${plan.recheck_hours===hours?'selected':''}>${label}</option>`).join('');
 return `<div class="automation-page">
  <section class="auto-summary" data-tone="${summary.tone}"><span class="conn-icon ${summary.tone}" aria-hidden="true">${ico('spark')}</span><div><strong>${esc(summary.title)}</strong><small>${esc(summary.text)}</small>${automationProgressHtml(summary.done,summary.total)}</div>${plan.weeks.length?`<button type="button" class="btn" id="autoPause">${state.paused?'Fortsæt':'Sæt på pause'}</button>`:''}</section>
  <h3 class="conn-section">Uger</h3>
  <div class="conn-group auto-weeks">
   <ul class="auto-list">${automationWeekRow(state,0,'Denne uge')}</ul>
   <h4 class="auto-group-title">Kommende uger</h4>
   <ul class="auto-list">${offsets.upcoming.map(o=>automationWeekRow(state,o)).join('')}</ul>
   <div class="auto-more"><button type="button" class="btn" data-auto-more>Vis flere uger</button></div>
   <details class="auto-past" ${pastOpen?'open':''}><summary><span>Tidligere uger${pastChosen?`<em class="conn-pill busy">${pastChosen} valgt</em>`:''}</span>${ico('arrow')}</summary><ul class="auto-list">${offsets.past.map(o=>automationWeekRow(state,o)).join('')}</ul><div class="auto-more"><button type="button" class="btn" data-auto-more-past>Vis flere uger</button></div></details>
  </div>
  <h3 class="conn-section">Valg</h3>
  <div class="conn-group">
   ${connectionRow({icon:ico('calendar'),name:'Dage i de valgte uger',text:esc(plan.weekdays.length?'Appen arbejder kun på moduler på disse dage.':'Vælg mindst én dag, ellers laver appen ikke noget i ugerne.'),actions:`<div class="auto-days" role="group" aria-label="Dage i de valgte uger">${days}</div>`})}
   ${connectionRow({icon:ico('refresh'),name:'Tjek for ændringer fra lærerne',text:'Hvor tit de valgte uger læses igen, så nye og ændrede opgaver kommer med.',actions:`<select id="autoRecheck" aria-label="Tjek for ændringer fra lærerne">${recheck}</select>`})}
   ${automationNotices===null?'':connectionRow({icon:ico('file'),name:'Nye afleveringer',tone:automationNotices?'ok':'off',status:automationNotices?'Til':'Fra',text:'Besked på Mac\'en, når der kommer en ny opgave i Lectio.',actions:`<button type="button" class="answers-auto-switch" id="assignmentNotices" role="switch" aria-checked="${automationNotices}" aria-label="Besked om nye afleveringer"><span aria-hidden="true"></span></button>`})}
   ${connectionRow({icon:ico('spark'),name:'Dagen du står på',tone:automatic?'ok':'off',status:automatic?'Til':'Fra',text:esc(automatic?'Dagen i dagsvisningen starter også af sig selv.':'Dagen i dagsvisningen starter ikke af sig selv.'),actions:`<button type="button" class="answers-auto-switch" id="answersAutomation" role="switch" aria-checked="${automatic}" aria-label="Dagen du står på"><span aria-hidden="true"></span></button>`})}
   ${connectionRow({icon:ico('sliders'),name:'AI-model',text:'Automatik bruger din standardmodel. Hvert modul med opgaver bruger AI.',actions:`<button type="button" class="btn" data-page="ai-settings">AI-indstillinger</button>`})}
  </div>
  <p class="conn-note auto-note">Automatik kører, mens appen er åben, og fortsætter, når du åbner den igen. Færdige besvarelser laves kun om, hvis læreren ændrer opgaverne. Slet alle under Besvarelser starter de valgte uger forfra, mens et svar, du sletter enkeltvis, ikke kommer igen.</p>
 </div>`;
}
function paintAutomationPage(){
 const root=$('#content');if(page!=='automation'||!root||!automationState)return;
 const html=automationPageHtml(automationState);if(html===automationPainted&&root.querySelector('.automation-page'))return;
 const active=document.activeElement,focus=['autoWeek','autoDay','autoReport','autoOpen'].map(key=>active?.dataset?.[key]!==undefined?`[data-auto-${key.slice(4).toLowerCase()}="${active.dataset[key]}"]`:'').find(Boolean)||(active?.id&&active.closest?.('.automation-page')?'#'+active.id:'');
 const scroll=document.scrollingElement?.scrollTop;
 automationPainted=html;root.innerHTML=html;
 if(scroll!==undefined)document.scrollingElement.scrollTop=scroll;
 if(focus)root.querySelector(focus)?.focus({preventScroll:true});
 const plan=automationState.automation_plan;
 root.querySelectorAll('[data-auto-week]').forEach(b=>b.onclick=()=>{const week=b.dataset.autoWeek;changeAutomationPlan({weeks:plan.weeks.includes(week)?plan.weeks.filter(w=>w!==week):[...plan.weeks,week].sort()})});
 root.querySelectorAll('[data-auto-day]').forEach(b=>b.onclick=()=>{const day=Number(b.dataset.autoDay);changeAutomationPlan({weekdays:plan.weekdays.includes(day)?plan.weekdays.filter(d=>d!==day):[...plan.weekdays,day].sort()})});
 root.querySelector('[data-auto-more]').onclick=()=>{automationMore+=AUTOMATION_UPCOMING;paintAutomationPage()};
 root.querySelector('[data-auto-more-past]').onclick=()=>{automationPastMore+=AUTOMATION_PAST_STEP;paintAutomationPage()};
 root.querySelector('.auto-past').ontoggle=event=>{automationPastOpen=event.target.open};
 root.querySelectorAll('[data-auto-open]').forEach(b=>b.onclick=()=>openAutomationWeek(b.dataset.autoOpen));
 root.querySelectorAll('[data-auto-report]').forEach(b=>b.onclick=()=>{weekStatusCache.delete(b.dataset.autoReport);showWeekAutomationReport(new Date(b.dataset.autoReport+'T12:00:00'))});
 root.querySelectorAll('[data-page]').forEach(b=>b.onclick=()=>navigate(b.dataset.page));
 const pause=$('#autoPause');if(pause)pause.onclick=()=>changeAutomationPlan({paused:!automationState.paused});
 $('#autoRecheck').onchange=event=>changeAutomationPlan({recheck_hours:Number(event.target.value)});
 const automatic=automationState.day_automation!==false;
 const notices=$('#assignmentNotices');if(notices)notices.onclick=async()=>{notices.disabled=true;try{automationNotices=(await nytApi('notices',{on:!automationNotices})).notices;paintAutomationPage()}catch(e){toast(e.message);notices.disabled=false}};
 $('#answersAutomation').onclick=async()=>{const b=$('#answersAutomation');b.disabled=true;try{automationState={...automationState,...await api('answer-automation',{enabled:!automatic})};snapshot.answers={...snapshot.answers,day_automation:automationState.day_automation};dayAutomationDate='';paintAutomationPage()}catch(e){toast(e.message);b.disabled=false}};
}
// Opens the timetable on the chosen week, shown as a whole week.
function openAutomationWeek(key){
 scheduleView='week';navigate('overview');selectScheduleDate(new Date(key+'T12:00:00'));
}
async function changeAutomationPlan(change){
 // Shown at once; the server's answer then replaces it.
 const before=automationState,seq=++automationSeq;
 const {paused,...plan}=change;
 automationState={...before,automation_plan:{...before.automation_plan,...plan},...(paused===undefined?{}:{paused})};paintAutomationPage();
 try{const state=await api('answer-automation-plan',change,15000);snapshot.answers={...snapshot.answers,automation_plan:state.automation_plan,paused:state.paused};if(seq===automationSeq){automationState=state;paintAutomationPage()}}
 catch(e){if(seq===automationSeq){automationState=before;paintAutomationPage()}toast(e.message)}
}
async function loadAutomationState(){
 clearTimeout(automationTimer);
 if(page!=='automation')return;
 // A window that cannot be seen is not asked every four seconds; it is asked again when it is seen.
 const visible=!document.hidden&&(typeof window==='undefined'||(window.lectioNativeVisible??window.lectioNativeActive)!==false);
 if(visible){
  const seq=automationSeq;
  try{const state=await api('answer-automation-plan',{},15000);if(seq===automationSeq&&page==='automation'){automationState=state;paintAutomationPage()}}
  // Nothing to show yet: said, instead of "Henter automatik …" for good.
  catch(error){if(!automationState&&page==='automation')$('#content').innerHTML=`<p class="conn-note" role="alert">Automatikken kunne ikke hentes. ${esc(error.message)} Appen prøver selv igen.</p>`}
  const report=$('#detail');if(report?.open&&report.dataset.weekProgress)loadWeekStatus(report.dataset.weekProgress,new Date(report.dataset.weekProgress+'T12:00:00'));
 }
 if(page==='automation')automationTimer=setTimeout(loadAutomationState,4000);
}
function automationPage(){
 const root=$('#content');automationPainted='';
 if(automationState)paintAutomationPage();else root.innerHTML='<p class="conn-note">Henter automatik …</p>';
 loadAutomationState();
 if(typeof nytApi==='function')nytApi('notices').then(({notices})=>{automationNotices=notices;paintAutomationPage()}).catch(()=>{});
}
