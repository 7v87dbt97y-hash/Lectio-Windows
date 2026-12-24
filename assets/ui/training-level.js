// Dit niveau i Spansk (24.12.2026, asked for): a page of its own in Træning (view "level") with how far the student has come,
// on the European scale. The level is worked out by the server from the answers already given, without AI
// (spanish_level.py); this page only shows it. Little text: the whole, a line for each skill and what is hard. The rest is folded.
const TRAINING_LEVEL_NAMES=['A1','A2','B1','B2'];
const TRAINING_LEVEL_CAN={A1:'Du kan skrive helt korte sætninger om dig selv.',A2:'Du kan skrive enkle sætninger om hverdagen.',B1:'Du kan skrive en sammenhængende tekst om det, du kender.',B2:'Du kan skrive klart og detaljeret om mange emner.'};
// The ways to write in Skriftlig fremstilling that train each of the two: where the student finds the words, and where the task has them.
const TRAINING_LEVEL_TOPICS={own:['Svar på et spørgsmål','Skriv en sætning med ordene','Fuldfør sætningen','Udvid sætningen','Beskriv en person eller et sted','Fortæl, hvad der skete','Skriv en besked','Giv din mening'],
 writing:['Oversæt en sætning til spansk','Sæt to sætninger sammen','Skriv om i en anden tid','Sig det samme med andre ord','Find og ret fejlene','Oversæt et kort afsnit']};
const trainingLevel={report:null,error:'',run:0,open:{}};
function trainingLevelIcon(){return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20V14M10 20V10M16 20V6M22 20H2"/></svg>'}
function trainingLevelFits(subject){return /^spansk\b/i.test(String(subject||'').trim())}
function trainingLevelTileHtml(subject){
 if(!trainingLevelFits(subject))return '';
 const known=String(trainingStored('level','')||'');
 return `<button type="button" class="tr-skill" style="--th-hue:212" data-tl-open><span class="tr-skill-icon" aria-hidden="true">${trainingLevelIcon()}</span><span class="tr-skill-text"><strong>Dit niveau</strong><small>${known?`Du er omkring ${esc(known)}`:'Se, hvor langt du er'}</small></span></button>`;
}
function trainingLevelOpen(){trainingCloseMenu();trainingCloseOverlay();trainingSetView('level');trainingPaintSessionBar();trainingLevelLoad()}
// The descriptions checked in Billedbeskrivelser before the level was kept: only this page's memory has them. Sent once.
function trainingLevelPictures(){
 const memory=typeof pdMemory==='function'?pdMemory():{},drafts=memory.drafts||{},mistakes=memory.mistakes||{};
 return [...new Set([...Object.keys(drafts),...Object.keys(mistakes)])].map(id=>({id,at:Number(mistakes[id]?.at)||0,
  sentences:(drafts[id]?.done||[]).filter(text=>String(text||'').trim()),mistakes:(mistakes[id]?.items||[]).map(({rule,wrong,right,sentence})=>({rule,wrong,right,sentence}))})).filter(one=>one.sentences.length||one.mistakes.length);
}
async function trainingLevelLoad(){
 const run=++trainingLevel.run;trainingLevel.error='';trainingPaintLevel();
 try{
  let report=await api('training-translate',{action:'level'});
  if(!report.pictures)report=await api('training-translate',{action:'level',pictures:trainingLevelPictures()});
  if(run!==trainingLevel.run)return;
  trainingLevel.report=report;trainingStore('level',report.total?.level||'');
 }catch(error){if(run!==trainingLevel.run)return;trainingLevel.error=error.message||'Dit niveau kunne ikke hentes.'}
 trainingPaintLevel();
}
function trainingLevelAt(value){return Math.max(0,Math.min(100,(Number(value)-1)*25))}
function trainingLevelTrend(trend){return trend>0?'<span class="tl-trend is-up"><span aria-hidden="true">↑</span> På vej op</span>':trend<0?'<span class="tl-trend is-down"><span aria-hidden="true">↓</span> På vej ned</span>':'<span class="tl-trend">Stabil</span>'}
function trainingLevelSkillHtml(skill){
 const left=skill.needed-skill.count,practise=`<button type="button" class="tl-go" data-tl-practise="${skill.id}" aria-label="Øv ${esc(skill.title)}">Øv</button>`;
 if(!skill.ready)return `<li class="tl-skill is-waiting"><strong>${esc(skill.title)}</strong><span class="tl-few">${left===1?'1 svar':left+' svar'} mere, før det kan måles</span>${practise}</li>`;
 return `<li class="tl-skill"><strong>${esc(skill.title)}</strong><span class="tl-bar" aria-hidden="true"><i style="width:${trainingLevelAt(skill.value)}%"></i></span><b>${esc(skill.level)}</b>${trainingLevelTrend(skill.trend)}${practise}</li>`;
}
function trainingLevelWorkHtml(work){
 if(!work.length)return '';
 return `<section class="tl-section"><h2>Det driller mest</h2><ul class="tl-work">${work.map((item,index)=>`<li><div><strong>${esc(item.title)}</strong>${item.first&&item.right?`<p lang="es"><del><span class="sr-only">Du skrev: </span>${esc(item.first)}</del><ins><span class="sr-only">Rigtigt: </span>${esc(item.right)}</ins></p>`:''}</div>${item.topics.length?`<button type="button" class="tl-go" data-tl-work="${index}" aria-label="Øv ${esc(item.title)}">Øv</button>`:''}</li>`).join('')}</ul></section>`;
}
// The whole at the end of each day, as one line over the levels. {points:[{x,y,day,level}], lines:[{y,name}]} in the box 600 × 200.
function trainingLevelPlot(history){
 const time=day=>new Date(day+'T12:00:00').getTime(),values=history.map(row=>row.value),low=Math.floor(Math.min(...values)),high=Math.max(low+1,Math.ceil(Math.max(...values))),from=time(history[0].day),span=Math.max(1,time(history.at(-1).day)-from);
 const y=value=>Math.round(180-(value-low)/(high-low)*160);
 return {points:history.map(row=>({x:Math.round(44+(time(row.day)-from)/span*540),y:y(row.value),day:row.day,level:row.level})),lines:Array.from({length:high-low+1},(_,index)=>({y:y(low+index),name:TRAINING_LEVEL_NAMES[low+index-1]||''}))};
}
function trainingLevelDay(day){const [,month,date]=String(day).split('-');return Number(date)+'/'+Number(month)}
function trainingLevelChartHtml(history){
 if(history.length<2)return '<p class="tl-note">Kurven kommer, når du har øvet dig på flere dage.</p>';
 const {points,lines}=trainingLevelPlot(history),last=points.at(-1);
 return `<div class="tl-chart"><svg viewBox="0 0 600 214" role="img" aria-label="Dit samlede niveau: ${esc(history[0].level)} den ${trainingLevelDay(history[0].day)}, ${esc(history.at(-1).level)} den ${trainingLevelDay(history.at(-1).day)}">
${lines.map(line=>`<path class="tl-grid" d="M44 ${line.y}H584"/><text x="4" y="${line.y+4}">${line.name}</text>`).join('')}
<path class="tl-line" d="M${points.map(point=>point.x+' '+point.y).join('L')}"/><circle class="tl-dot" cx="${last.x}" cy="${last.y}" r="5"/>
${points.map((point,index)=>`<g class="tl-hit" tabindex="0" role="img" aria-label="${trainingLevelDay(point.day)}: ${esc(point.level)}"><rect x="${index?(points[index-1].x+point.x)/2:0}" y="0" width="${(index<points.length-1?(point.x+points[index+1].x)/2:600)-(index?(points[index-1].x+point.x)/2:0)}" height="190"/><circle cx="${point.x}" cy="${point.y}" r="5"/><text x="${Math.max(70,Math.min(556,point.x))}" y="${point.y<34?point.y+24:point.y-12}" text-anchor="middle">${trainingLevelDay(point.day)}: ${esc(point.level)}</text></g>`).join('')}
<text x="44" y="210">${trainingLevelDay(points[0].day)}</text><text x="584" y="210" text-anchor="end">${trainingLevelDay(last.day)}</text></svg></div>`;
}
function trainingLevelFold(id,title,body){return `<details class="tl-fold" data-tl-fold="${id}"${trainingLevel.open[id]?' open':''}><summary>${title}</summary>${body}</details>`}
function trainingLevelPageHtml(){
 const {report,error}=trainingLevel,head=`<div class="gr tl-page" data-no-word-help><header class="gr-head is-back"><button type="button" class="tr-link tr-back" data-tl-back aria-label="Tilbage til Spansk">${trainingHubIcon('chevron')}<span>Spansk</span></button><h1>Dit niveau</h1></header>`;
 if(!report)return head+(error?`<p class="tl-note" role="alert">${esc(error)}</p><button type="button" class="tl-go" data-tl-again>Prøv igen</button>`:'<p class="tl-note" role="status">Regner på dine svar …</p>')+'</div>';
 const total=report.total,whole=total?`<section class="tl-whole"><p class="tl-big"><small>ca.</small> ${esc(total.level)}</p><div><p class="tl-can">${esc(TRAINING_LEVEL_CAN[total.level.slice(0,2)]||'')}</p>
<div class="tl-scale" role="img" aria-label="Du er på ${esc(total.level)}${total.next?`, ${total.way} % af vejen til ${total.next}`:''}">${TRAINING_LEVEL_NAMES.map(name=>`<span class="${name===total.level.slice(0,2)?'is-here':''}">${name}</span>`).join('')}<i style="left:${trainingLevelAt(total.value)}%"></i></div>${total.next?`<p class="tl-note">${total.way} % af vejen fra ${esc(total.level.slice(0,2))} til ${esc(total.next)}</p>`:''}</div></section>`
  :'<p class="tl-note">Skriv og øv dig lidt mere, så kan dit samlede niveau måles.</p>';
 return `${head}${whole}<ul class="tl-skills">${report.skills.map(trainingLevelSkillHtml).join('')}</ul>${trainingLevelWorkHtml(report.work||[])}
${trainingLevelFold('time','Udvikling',trainingLevelChartHtml(report.history||[]))}
${trainingLevelFold('how','Sådan måles det',`<ul class="tl-how"><li>Kun dit første forsøg tæller, og en opgave, du springer over, tæller ikke.</li><li>Et rigtigt svar på en svær opgave løfter mest. En fejl i en let opgave trækker mest ned.</li><li>I sætninger, du selv skriver, tæller fejlene i forhold til længden. En glemt accent tæller mindre.</li><li>Skalaen er den europæiske: A1, A2, B1 og B2. Et plus er den øverste del af et niveau.</li><li>Det er et skøn ud fra ${report.answers} svar i appen, ikke en officiel test. Opgaverne her når højst til B2.</li></ul>`)}</div>`;
}
function trainingPaintLevel(){
 const box=trainingState.root?.querySelector?.('#trainingLevel');if(!box)return;
 const on=trainingState.view==='level';if(box.hidden===on)box.hidden=!on;if(!on)return;
 const html=trainingLevelPageHtml();if(box._html===html)return;
 for(const fold of box.querySelectorAll?.('[data-tl-fold]')||[])trainingLevel.open[fold.dataset.tlFold]=fold.open;
 box.innerHTML=trainingLevelPageHtml();box._html=html;
}
function trainingLevelStart(mode,topics,level){
 const choice=trainingDrillChoice({topics,level,kind:'mixed',form:''});
 trainingStart({subject:trainingState.active?.subject||'Spansk',mode,message:trainingDrillLine(choice,mode),drill:choice});
}
function trainingLevelClick(find){
 if(find('[data-tl-open]')){trainingLevelOpen();return true}
 if(trainingState.view!=='level')return false;
 let node;const skills=trainingLevel.report?.skills||[],suited=id=>skills.find(skill=>skill.id===id)?.suited||2;
 if(find('[data-tl-back]')){trainingSetView('home');return true}
 if(find('[data-tl-again]')){trainingLevelLoad();return true}
 if((node=find('[data-tl-work]'))){const item=trainingLevel.report?.work?.[Number(node.dataset.tlWork)];if(item)trainingLevelStart('grammar',item.topics,suited('grammar'));return true}
 if((node=find('[data-tl-practise]'))){
  const id=node.dataset.tlPractise;
  if(TRAINING_LEVEL_TOPICS[id])trainingLevelStart('writing',TRAINING_LEVEL_TOPICS[id],suited(id));
  else if(id==='reading')trainingShowSets(trainingState.active?.subject||'Spansk');
  else trainingOpenSetup(id);
  return true;
 }
 return false;
}
function trainingLevelCrumbs(next){return `<button type="button" class="tr-crumb" data-tl-back>${esc(trainingState.active?.subject||'Spansk')}</button>${next}<span class="tr-crumb is-here">Dit niveau</span>`}
