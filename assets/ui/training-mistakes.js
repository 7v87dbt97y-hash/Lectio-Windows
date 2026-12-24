// Øv dine fejl i Spansk (24.12.2026, asked for): a page of its own in Træning (view "mistakes") with the mistakes made anywhere
// in Træning, gathered by the server as they are made and put in sections (own_mistakes.py). A press on Øv starts a row on
// that section's mistakes at the level the student is at. One answered right at the first try leaves the list.
const trainingMistakes={report:null,error:'',run:0,asked:0,open:{}};
const TRAINING_MISTAKES_ROW=24,TRAINING_MISTAKES_TOPICS=16,TRAINING_MISTAKES_FRESH=15000;
function trainingMistakesFits(subject){return /^spansk\b/i.test(String(subject||'').trim())}
function trainingMistakesCount(count){return count===1?'1 fejl':count+' fejl'}
function trainingMistakesKnown(){return Number(trainingMistakes.report?.total??trainingStored('mistakes',0))||0}
function trainingMistakesTileHtml(subject){
 if(!trainingMistakesFits(subject))return '';
 trainingMistakesFollow();const count=trainingMistakesKnown();
 return `<button type="button" class="tr-skill" style="--th-hue:8" data-tm-open><span class="tr-skill-icon" aria-hidden="true">${trainingHubIcon('correct')}</span><span class="tr-skill-text"><strong>Øv dine fejl</strong><small>${count?trainingMistakesCount(count)+' at øve':'Samles, mens du øver'}</small></span></button>`;
}
// First on the grammar page, where the student's own mistakes have stood since 16.12.2026.
function trainingMistakesCardHtml(subject,skill){
 if(skill!=='grammar'||!trainingMistakesFits(subject))return '';
 const count=trainingMistakesKnown(),names=(trainingMistakes.report?.sections||[]).map(section=>section.title).join(' · ');
 return `<button type="button" class="gr-group-card" data-tm-open><span class="gr-group-card-icon">${trainingHubIcon('correct')}</span><span class="gr-group-card-body"><span class="gr-group-card-head"><strong class="gr-group-card-text">Øv dine fejl</strong>${count?`<span class="gr-group-card-count">${trainingMistakesCount(count)}</span>`:''}</span><small class="gr-group-card-line">${esc(names||'De fejl, du laver i Træning, samles her')}</small></span>${trainingHubIcon('chevron')}</button>`;
}
function trainingMistakesOpen(){trainingCloseMenu();trainingCloseOverlay();trainingSetView('mistakes');trainingPaintSessionBar();trainingMistakesLoad()}
// The count on the tile, asked for again when the subject's page is looked at a while after the last time.
function trainingMistakesFollow(){
 if(Date.now()-trainingMistakes.asked<TRAINING_MISTAKES_FRESH)return;
 trainingMistakes.asked=Date.now();setTimeout(()=>trainingMistakesLoad(),0);
}
// What Billedbeskrivelser kept on the page before the server gathered the mistakes. Sent once.
function trainingMistakesPictures(){
 const kept=typeof pdMemory==='function'?pdMemory().mistakes||{}:{};
 return Object.entries(kept).map(([id,entry])=>({at:Number(entry?.at)||0,mistakes:pdMistakes(id).map(({rule,wrong,right,sentence,explain})=>({rule,wrong,right,sentence,explain}))})).filter(one=>one.mistakes.length);
}
async function trainingMistakesLoad(extra={}){
 const run=++trainingMistakes.run;trainingMistakes.asked=Date.now();trainingMistakes.error='';trainingPaintMistakes();
 try{
  let report=await api('training-translate',{action:'mistakes',...extra});
  if(!report?.before)report=await api('training-translate',{action:'mistakes',pictures:trainingMistakesPictures()});
  if(run!==trainingMistakes.run||!Array.isArray(report?.sections))return;
  trainingMistakes.report=report;trainingStore('mistakes',report.total);
 }catch(error){if(run!==trainingMistakes.run)return;trainingMistakes.error=error.message||'Dine fejl kunne ikke hentes.'}
 trainingPaintMistakes();if(trainingState.view==='home')trainingPaintBelow();if(trainingState.view==='setup')trainingPaintSetup();
}
function trainingMistakePair(item){return `<p lang="es"><del><span class="sr-only">Du skrev: </span>${esc(item.wrong)}</del><ins><span class="sr-only">Rigtigt: </span>${esc(item.right)}</ins></p>`}
function trainingMistakeHtml(item,section){
 const rule=item.rule&&item.rule!==section.title?`<strong>${esc(item.rule)}</strong>`:'',times=item.times>1?`<small>${item.times} gange</small>`:'';
 const sentence=item.sentence&&item.sentence!==item.wrong?`<p class="tm-sentence" lang="es">${esc(item.sentence)}</p>`:'';
 return `<li><div>${rule||times?`<span class="tm-rule">${rule}${times}</span>`:''}${trainingMistakePair(item)}${sentence}</div><button type="button" class="tm-gone" data-tm-remove="${esc(item.id)}" aria-label="Fjern fejlen fra listen" title="Fjern fra listen">×</button></li>`;
}
function trainingMistakeSectionHtml(section,index,online){
 return `<li class="tm-section"><details data-tm-fold="${esc(section.title)}"${trainingMistakes.open[section.title]?' open':''}><summary><strong>${esc(section.title)}</strong><span class="tl-few">${trainingMistakesCount(section.count)}</span></summary><ul class="tl-work tm-list">${section.mistakes.map(item=>trainingMistakeHtml(item,section)).join('')}</ul></details><button type="button" class="tl-go" data-tm-practise="${index}" aria-label="Øv ${esc(section.title)}" ${online?'':'disabled'}>Øv</button></li>`;
}
function trainingMistakesPageHtml(){
 const {report,error}=trainingMistakes,online=trainingOnline(),head=`<div class="gr tl-page" data-no-word-help><header class="gr-head is-back"><button type="button" class="tr-link tr-back" data-tm-back aria-label="Tilbage til Spansk">${trainingHubIcon('chevron')}<span>Spansk</span></button><h1>Øv dine fejl</h1></header>`;
 if(!report)return head+(error?`<p class="tl-note" role="alert">${esc(error)}</p><button type="button" class="tl-go" data-tm-again>Prøv igen</button>`:'<p class="tl-note" role="status">Finder dine fejl …</p>')+'</div>';
 const problem=error?`<p class="tl-note" role="alert">${esc(error)}</p>`:'';
 if(!report.total)return `${head}${problem}<p class="tl-note">${report.right?'Du har ingen fejl tilbage. ':''}Når du laver en fejl i Træning, kommer den her af sig selv.</p></div>`;
 return `${head}${problem}<div class="tm-all"><p class="tl-note">Svar rigtigt første gang, så forsvinder fejlen fra listen.</p>${online?'':'<button type="button" class="tk-link" data-training-connect>Forbind AI for at træne</button>'}${report.sections.length>1?`<button type="button" class="gr-start" data-tm-practise="all" ${online?'':'disabled'}><span>Øv alle blandet</span>${trainingHubIcon('arrow')}</button>`:''}</div>
<ul class="tl-skills">${report.sections.map((section,index)=>trainingMistakeSectionHtml(section,index,online)).join('')}</ul></div>`;
}
function trainingPaintMistakes(){
 const box=trainingState.root?.querySelector?.('#trainingMistakes');if(!box)return;
 const on=trainingState.view==='mistakes';if(box.hidden===on)box.hidden=!on;if(!on)return;
 for(const fold of box.querySelectorAll?.('[data-tm-fold]')||[])trainingMistakes.open[fold.dataset.tmFold]=fold.open;
 const html=trainingMistakesPageHtml();if(box._html===html)return;
 box.innerHTML=html;box._html=html;
}
// The mistakes of a row: a section's newest, or one from each section in turn.
function trainingMistakesPicked(sections){
 const picked=[];
 for(let at=0;picked.length<TRAINING_MISTAKES_ROW&&sections.some(section=>section.mistakes[at]);at++)for(const section of sections)if(section.mistakes[at]&&picked.length<TRAINING_MISTAKES_ROW)picked.push(section.mistakes[at]);
 return picked;
}
function trainingMistakesStart(sections){
 const mistakes=trainingMistakesPicked(sections);if(!mistakes.length||!trainingOnline())return;
 const mode=sections.length===1?sections[0].mode:'grammar',level=trainingMistakes.report?.level||2;
 const choice={...trainingDrillChoice({topics:[...new Set(mistakes.map(item=>String(item.rule||'').slice(0,80)).filter(Boolean))].slice(0,TRAINING_MISTAKES_TOPICS),level,kind:'mixed',form:''}),
  section:sections.length===1?sections[0].title:'Alle blandet',mistakes:mistakes.map(({id,rule,wrong,right,sentence,explain})=>({id,rule,wrong,right,sentence,explain}))};
 trainingMistakes.asked=0;trainingStart({subject:'Spansk',mode,message:trainingDrillLine(choice,mode),drill:choice});
}
// How many of a row's mistakes are not yet answered right: {left, of}, or null for every other row (row_state in own_mistakes.py).
function trainingMistakesLeft(active){
 const ids=(active?.drill?.mistakes||[]).map(item=>item.id).filter(Boolean);if(!ids.length)return null;
 const messages=active.messages||[],right=new Set();
 messages.forEach((asked,index)=>{
  const said=messages[index+1];if(!asked.mistake||said?.role!=='user'||said.skip)return;
  const verdict=said.checked?.verdict||messages[index+2]?.check;if(verdict==='correct')right.add(asked.mistake);else if(verdict)right.delete(asked.mistake);
 });
 return {left:ids.filter(id=>!right.has(id)).length,of:ids.length};
}
function trainingMistakesChipHtml(active){
 const state=trainingMistakesLeft(active);if(!state)return '';
 return `<button type="button" class="pd-link tm-left" data-tm-open title="Se dine fejl">${state.left?trainingMistakesCount(state.left)+' tilbage':'Alle fejl er øvet'}</button>`;
}
function trainingMistakesClick(find){
 if(find('[data-tm-open]')){trainingMistakesOpen();return true}
 if(trainingState.view!=='mistakes')return false;
 let node;const sections=trainingMistakes.report?.sections||[];
 if(find('[data-tm-back]')){trainingSetView('home');return true}
 if(find('[data-tm-again]')){trainingMistakesLoad();return true}
 if((node=find('[data-tm-remove]'))){trainingMistakesLoad({remove:node.dataset.tmRemove});return true}
 if((node=find('[data-tm-practise]'))){const which=node.dataset.tmPractise,chosen=which==='all'?sections:sections.slice(Number(which),Number(which)+1);if(chosen.length)trainingMistakesStart(chosen);return true}
 return false;
}
function trainingMistakesCrumbs(next){return `<button type="button" class="tr-crumb" data-tm-back>${esc(trainingState.active?.subject||'Spansk')}</button>${next}<span class="tr-crumb is-here">Øv dine fejl</span>`}
