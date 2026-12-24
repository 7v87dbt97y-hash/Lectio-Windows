// Ordklasser og fagord i Spansk (20.12.2026, asked for): a page under Grammatik where the student goes through the whole
// grammar in small exercises, area by area: sounds, the word classes, the verb's tenses and moods, and the grammar's own
// words in Latin and Danish. Made in the app itself, without AI: the exercises and their answers are written in
// training-classes-bank.js, and an answer is checked at once. A round is eight exercises, those not seen for longest first.

// ---- The exercises: plain data and functions with no page in them (tests/test_training_classes.js) ----
const TRAINING_CLASS_ROUND=8;
function trainingClassArea(id){return TRAINING_CLASS_AREAS.find(area=>area.id===id)}
function trainingClassGroup(id){return TRAINING_CLASS_GROUPS.find(group=>group.id===id)}
function trainingClassPool(group='all',area='all'){
 const areas=group==='all'?null:area!=='all'&&trainingClassGroup(group)?.areas.includes(area)?[area]:trainingClassGroup(group)?.areas||[];
 return TRAINING_CLASS_BANK.filter(item=>!areas||areas.includes(item.area));
}
function trainingClassRound(group,area,seen=[],random=Math.random){
 const shuffled=trainingClassPool(group,area).map(item=>[random(),item]).sort((one,other)=>one[0]-other[0]).map(([,item])=>item);
 return shuffled.sort((one,other)=>seen.indexOf(one.id)-seen.indexOf(other.id)).slice(0,TRAINING_CLASS_ROUND).map(item=>item.id);
}
// The answers to pick from, turned by the exercise's number: the right one has no fixed place and still stands still
// while the page is drawn anew.
function trainingClassOptions(item){const all=[item.right,...item.wrong],turn=(item.id*7+3)%all.length;return [...all.slice(turn),...all.slice(0,turn)]}
function trainingClassAnswers(item){return String(item.a).split('|')}
// What was written, as it is compared: small letters, one space between words, no sign around it.
function trainingClassPlain(text){return String(text??'').normalize('NFC').toLowerCase().replace(/\s+/g,' ').trim().replace(/^[¡¿"«“]+|[.!?"»”]+$/g,'').trim()}
// The same without accents and the two dots; ñ is a letter of its own and stays.
function trainingClassBare(text){return trainingClassPlain(text).normalize('NFD').replace(/[\u0301\u0308]/g,'').normalize('NFC')}
// right, near (only an accent is missing or one too many), wrong, or '' when nothing is written.
function trainingClassJudge(item,typed){
 const said=trainingClassPlain(typed),answers=trainingClassAnswers(item);if(!said)return '';
 if(answers.some(answer=>trainingClassPlain(answer)===said))return 'right';
 return answers.some(answer=>trainingClassBare(answer)===trainingClassBare(typed))?'near':'wrong';
}
function trainingClassAnswer(item){return item.kind==='c'?item.right:trainingClassAnswers(item)[0]}
// The line with its gap, for a list: the gap filled with the answer.
function trainingClassFits(item){return item.kind==='f'||item.q.split('___').length===2&&!/^\(|…/.test(item.right)}
function trainingClassSolved(item){const answer=trainingClassAnswer(item);return trainingClassFits(item)?item.q.replace('___',`**${answer}**`):`${item.q} **${answer}**`}

// ---- The page (view "classes") and its card on the grammar page ----
// picked: the answer pressed last; wrong: those pressed that were wrong; verdict: of what was written; shown: the answer was asked for.
const trainingClasses={...{group:'all',area:'all',seen:[]},...trainingStored('classes',{}),round:null,at:0,right:0,missed:[]};
function trainingClassesStore(){const {group,area,seen}=trainingClasses;trainingStore('classes',{group,area,seen:seen.slice(-TRAINING_CLASS_BANK.length)})}
function trainingClassesFits(subject){return /^spansk\b/i.test(String(subject||'').trim())}
// An answer said in bold can have words of its own in italics ("**Det bøjes ikke: *hay***"): it is drawn by itself and put back.
function trainingClassCopy(text){
 const draw=typeof trainingInlineMarkup==='function'?trainingInlineMarkup:esc,bold=[];
 const line=String(text||'').replace(/\*\*((?:[^*\n]|\*(?!\*)[^*\n]+\*)+?)\*\*/g,(all,words)=>words.includes('*')?`\u2064${bold.push(draw(words))-1}\u2064`:all);
 return draw(line).replace(/\u2064(\d+)\u2064/g,(all,at)=>`<strong>${bold[at]}</strong>`);
}
function trainingClassesCardHtml(subject,skill){
 if(skill!=='grammar'||!trainingClassesFits(subject))return '';
 return `<button type="button" class="gr-group-card oc-card-open" data-oc-open><span class="gr-group-card-icon">${trainingHubIcon('book')}</span><span class="gr-group-card-body"><span class="gr-group-card-head"><strong class="gr-group-card-text">Ordklasser og fagord</strong><span class="gr-group-card-count">${TRAINING_CLASS_BANK.length} opgaver</span></span><small class="gr-group-card-line">Hele grammatikken i små opgaver, emne for emne, og de latinske fagord. Rettes med det samme</small></span>${trainingHubIcon('chevron')}</button>`;
}
function trainingClassNow(){const state=trainingClasses,id=state.round?.[state.at];return id===undefined?null:TRAINING_CLASS_BANK[id]||null}
function trainingClassesBegin(){
 const state=trainingClasses,item=trainingClassNow();
 Object.assign(state,{picked:'',wrong:[],typed:'',verdict:'',shown:false,clean:true,done:false});
 if(item){state.seen=[...state.seen.filter(id=>id!==item.id),item.id];trainingClassesStore()}
}
function trainingClassesRound(ids=null){
 const state=trainingClasses;state.round=ids||trainingClassRound(state.group,state.area,state.seen);state.at=0;state.right=0;state.missed=[];trainingClassesBegin();
}
function trainingClassesTidy(){
 const state=trainingClasses,group=trainingClassGroup(state.group);
 if(!group){state.group='all';state.area='all'}else if(!group.areas.includes(state.area))state.area='all';
 if(!Array.isArray(state.seen))state.seen=[];
}
function trainingClassesOpen(){
 trainingClassesTidy();trainingClassesRound();trainingCloseMenu();trainingCloseOverlay();trainingSetView('classes');trainingPaintSessionBar();
}
function trainingClassesPick(value){
 const state=trainingClasses,item=trainingClassNow();
 if(!item||item.kind!=='c'||state.done||!trainingClassOptions(item).includes(value)||state.wrong.includes(value))return;
 state.picked=value;if(value===item.right)state.done=true;else{state.clean=false;state.wrong=[...state.wrong,value]}
}
function trainingClassesCheck(){
 const state=trainingClasses,item=trainingClassNow();if(!item||item.kind!=='f'||state.done)return;
 const verdict=trainingClassJudge(item,state.typed);if(!verdict)return;
 state.verdict=verdict;if(verdict==='right')state.done=true;else state.clean=false;
}
function trainingClassesShow(){const state=trainingClasses,item=trainingClassNow();if(!item||state.done)return;Object.assign(state,{clean:false,shown:true,done:true,picked:item.kind==='c'?item.right:state.picked})}
function trainingClassesNext(){
 const state=trainingClasses,item=trainingClassNow();if(!item||!state.done)return;
 if(state.clean)state.right++;else state.missed.push(item.id);
 state.at++;trainingClassesBegin();
}
function trainingClassesNote(kind,text){return `<div class="sy-note is-${kind}" role="status">${trainingHubIcon(kind==='right'?'check':'close')}<p>${trainingClassCopy(text)}</p></div>`}
function trainingClassesOnward(){return trainingClasses.at<trainingClasses.round.length-1?'Næste opgave':'Se, hvordan det gik'}
function trainingClassesNextHtml(){return `<div class="sy-foot"><button type="button" class="gr-start" data-oc-next><span>${trainingClassesOnward()}</span>${trainingHubIcon('arrow')}</button></div>`}
// What is said when the answer is there: that it is right, the answer itself where it was asked for, and why.
function trainingClassesSaid(item){
 const state=trainingClasses,answer=`**${trainingClassAnswer(item)}**`,why=item.why?' '+item.why:'';
 return trainingClassesNote('right',state.shown?`Svaret er ${answer}.${why}`:`${state.clean?'**Rigtigt.**':`${answer} er rigtigt.`}${why}`);
}
// The line as it is shown: the gap as a line to fill, with the answer in it when it is there.
function trainingClassLine(item,filled=''){return trainingClassCopy(item.q.replace(/___/g,'\u2063')).replace(/\u2063/g,filled?`<strong class="oc-gap is-filled">${esc(filled)}</strong>`:'<span class="oc-gap" aria-label="hul"></span>')}
function trainingClassesChoiceHtml(item){
 const state=trainingClasses,area=trainingClassArea(item.area),long=trainingClassOptions(item).some(option=>option.length>22);
 const options=trainingClassOptions(item).map(option=>`<button type="button" class="sy-option oc-option${state.done&&option===item.right?' is-right':state.wrong.includes(option)?' is-wrong':''}" data-oc-pick="${esc(option)}" ${state.done||state.wrong.includes(option)?'disabled':''}>${trainingClassCopy(option)}</button>`).join('');
 const note=state.done?trainingClassesSaid(item):state.wrong.length?trainingClassesNote('wrong',`Ikke den. ${area.tip}`):'';
 return `<div class="sy-ask oc-ask"><h2>${trainingClassLine(item,state.done&&trainingClassFits(item)?item.right:'')}</h2></div><div class="oc-options${long?' is-long':''}" role="group" aria-label="Svarmuligheder">${options}</div>${note}${state.done?trainingClassesNextHtml():state.wrong.length?'<div class="sy-foot"><button type="button" class="sy-quiet" data-oc-show>Vis svaret</button></div>':''}`;
}
function trainingClassesFillHtml(item){
 const state=trainingClasses,area=trainingClassArea(item.area),line=trainingClassLine(item,state.done?trainingClassAnswer(item):'');
 const note=state.done?trainingClassesSaid(item):state.verdict==='near'?trainingClassesNote('wrong','**Næsten.** Bogstaverne er rigtige: se på accenten.'):state.verdict==='wrong'?trainingClassesNote('wrong',`Ikke rigtigt endnu. ${area.tip}`):'';
 const letters=['á','é','í','ó','ú','ñ','ü'].map(letter=>`<button type="button" class="oc-letter" data-oc-letter="${letter}" tabindex="-1" aria-label="Indsæt ${letter}">${letter}</button>`).join('');
 const field=state.done?'':`<div class="oc-write"><input class="oc-field" data-oc-field type="text" lang="es" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" aria-label="Dit svar" placeholder="Skriv svaret"><div class="oc-letters" role="group" aria-label="Bogstaver med accent">${letters}</div></div>`;
 return `<div class="sy-ask oc-ask"><h2>${line}</h2></div>${field}${note}${state.done?trainingClassesNextHtml():`<div class="sy-foot">${state.verdict?'<button type="button" class="sy-quiet" data-oc-show>Vis svaret</button>':''}<button type="button" class="gr-start" data-oc-check><span>Tjek</span></button></div>`}`;
}
function trainingClassesEndHtml(){
 const state=trainingClasses,total=state.round.length,missed=state.missed;
 if(!total)return '<div class="sy-ask"><h2>Der er ingen opgaver her endnu</h2></div>';
 return `<div class="sy-ask"><h2>${state.right} af ${total} rigtige i første forsøg</h2>${missed.length?'<p>De her drillede:</p>':'<p>Tag en runde mere, eller vælg et andet emne.</p>'}</div>${missed.length?`<ul class="sy-missed oc-missed">${missed.map(id=>`<li><span>${trainingClassCopy(trainingClassSolved(TRAINING_CLASS_BANK[id]))}</span></li>`).join('')}</ul>`:''}
<div class="sy-foot">${missed.length?'<button type="button" class="sy-quiet" data-oc-round>Ny runde</button><button type="button" class="gr-start" data-oc-again><span>Øv dem igen</span></button>':'<button type="button" class="gr-start" data-oc-round><span>Ny runde</span></button>'}</div>`;
}
function trainingClassesPageHtml(){
 const state=trainingClasses,item=trainingClassNow(),group=trainingClassGroup(state.group);
 const tab=(id,title)=>`<button type="button" class="ts-group${id===state.group?' is-on':''}" data-oc-group="${id}" aria-pressed="${id===state.group}">${esc(title)}</button>`;
 const tabs=tab('all','Blandet')+TRAINING_CLASS_GROUPS.map(one=>tab(one.id,one.title)).join('');
 const chip=(id,title)=>`<button type="button" class="gr-topic${id===state.area?' is-on':''}" data-oc-area="${id}" aria-pressed="${id===state.area}"><span>${esc(title)}</span></button>`;
 const areas=group?`<div class="gr-topics" role="group" aria-label="Emne">${chip('all','Alle')}${group.areas.map(id=>chip(id,trainingClassArea(id).title)).join('')}</div>`:'';
 const body=!item?trainingClassesEndHtml():item.kind==='c'?trainingClassesChoiceHtml(item):trainingClassesFillHtml(item);
 const total=state.round.length,count=item?`<div class="sy-count"><span>Opgave ${state.at+1} af ${total}</span><span class="sy-bar" aria-hidden="true"><i style="width:${Math.round(state.at/total*100)}%"></i></span><span class="oc-area">${esc(trainingClassArea(item.area).title)}</span></div>`:'';
 return `<div class="gr sy-page oc-page" data-no-word-help><header class="gr-head is-back"><button type="button" class="tr-link tr-back" data-oc-back aria-label="Tilbage til Grammatik">${trainingHubIcon('chevron')}<span>Grammatik</span></button><h1>Ordklasser og fagord</h1><p class="gr-lead">Vælg et emne, eller tag det hele blandet. Det, du ikke har set længe, kommer først.</p></header>
<nav class="ts-groups" aria-label="Område">${tabs}</nav>${areas}
<section class="sy-card oc-card" aria-label="Opgave">${count}${body}</section></div>`;
}
function trainingClassesPress(){const state=trainingClasses;if(state.done)trainingClassesNext();else trainingClassesCheck();trainingPaintClasses()}
function trainingPaintClasses(){
 const box=trainingState.root?.querySelector?.('#trainingClasses');if(!box)return;
 const on=trainingState.view==='classes';if(box.hidden===on)box.hidden=!on;if(!on)return;
 if(!trainingClasses.round){trainingClassesTidy();trainingClassesRound()}
 const state=trainingClasses,html=trainingClassesPageHtml();if(box._html===html)return;
 box.innerHTML=html;box._html=html;
 // The field keeps what is written while the page is drawn anew, and has the keyboard; with the answer there, the way on has it.
 const field=box.querySelector('[data-oc-field]');
 if(field){
  field.value=state.typed;field.oninput=()=>{state.typed=field.value};
  field.onkeydown=event=>{if(event.key==='Enter'&&!event.isComposing){event.preventDefault();state.typed=field.value;trainingClassesPress()}};
  field.focus?.({preventScroll:true});
 }else box.querySelector('[data-oc-next],[data-oc-again],[data-oc-round]')?.focus?.({preventScroll:true});
}
function trainingClassesClick(find){
 if(find('[data-oc-open]')){trainingClassesOpen();return true}
 if(trainingState.view!=='classes')return false;
 const state=trainingClasses;let node;
 if(find('[data-oc-back]')){trainingOpenSetup('grammar');return true}
 if((node=find('[data-oc-group]'))){if(state.group!==node.dataset.ocGroup){state.group=node.dataset.ocGroup;state.area='all';trainingClassesTidy();trainingClassesStore();trainingClassesRound()}}
 else if((node=find('[data-oc-area]'))){if(state.area!==node.dataset.ocArea){state.area=node.dataset.ocArea;trainingClassesTidy();trainingClassesStore();trainingClassesRound()}}
 else if((node=find('[data-oc-pick]')))trainingClassesPick(node.dataset.ocPick);
 else if((node=find('[data-oc-letter]'))){
  const field=trainingState.root?.querySelector?.('[data-oc-field]'),letter=node.dataset.ocLetter;
  if(field){const start=field.selectionStart??field.value.length,end=field.selectionEnd??start;field.value=field.value.slice(0,start)+letter+field.value.slice(end);field.focus?.({preventScroll:true});field.setSelectionRange?.(start+1,start+1);state.typed=field.value}else state.typed+=letter;
  return true;
 }
 else if(find('[data-oc-check]'))trainingClassesCheck();
 else if(find('[data-oc-show]'))trainingClassesShow();
 else if(find('[data-oc-next]'))trainingClassesNext();
 else if(find('[data-oc-round]'))trainingClassesRound();
 else if(find('[data-oc-again]'))trainingClassesRound([...state.missed]);
 else return false;
 trainingPaintClasses();return true;
}
function trainingClassesCrumbs(next){return `<span class="tr-crumb">${esc(trainingState.active?.subject||'Spansk')}</span>${next}<button type="button" class="tr-crumb" data-oc-back>Grammatik</button>${next}<span class="tr-crumb is-here">Ordklasser og fagord</span>`}
