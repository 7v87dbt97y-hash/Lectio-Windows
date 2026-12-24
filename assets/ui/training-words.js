// Indsæt ord i rigtig form i Spansk (22.12.2026, asked for): a page of its own in Træning for the exam's own kind of task (delprøve 1),
// a short text with gaps and a bank of words in their base form: find the word that fits, bend it, and put it in. Not verbs
// only: the student picks the kinds of word, the tenses the verbs stand in, how hard and what the texts are about, as on
// the grammar page, and the tutor makes the row as a grammar row with drill.bend (lectio_core/training/word_drills.py).

// ---- The choice: plain data and functions with no page in them (tests/test_training_words.js) ----
// The names are the server's own (word_drills.KINDS; a test keeps them equal). The last two are not bent, only found.
const TRAINING_WORD_KINDS=['Verber','Navneord','Tillægsord','Kendeord','Ejestedord','Påpegende stedord','Personlige stedord','Mængdeord','Ordenstal','Biord','Forholdsord','Bindeord'];
const TRAINING_WORD_TITLE='Indsæt ord i rigtig form';
function trainingWordKinds(kinds){return TRAINING_WORD_KINDS.filter(kind=>(kinds||[]).includes(kind))}
// Tenses are about verbs: with other kinds chosen and no verbs there is nothing to put in a tense.
function trainingWordVerbs(kinds){const chosen=trainingWordKinds(kinds);return !chosen.length||chosen.includes('Verber')}
function trainingWordDrill({kinds,tenses,level,theme}){
 const chosen=trainingWordKinds(kinds),times=trainingWordVerbs(kinds)?trainingDrillTenses({tenses}):[];
 return {topics:chosen.length?chosen:[...TRAINING_WORD_KINDS],level,kind:'form',form:'fill',bend:true,...(theme==='free'?{theme:'free'}:{}),...(times.length?{tenses:times}:{})};
}
// The choice as the student's first line (also when the row is begun again, trainingDrillLine).
function trainingWordLine(drill){
 const list=items=>items.length>1?items.slice(0,-1).join(', ')+' og '+items.at(-1):items[0]||'',lower=items=>items.map(item=>item.charAt(0).toLowerCase()+item.slice(1));
 const kinds=trainingWordKinds(drill.topics),tenses=trainingDrillTenses(drill);
 return `Jeg vil øve at finde det rigtige ord, bøje det og sætte det ind: ${kinds.length&&kinds.length<TRAINING_WORD_KINDS.length?list(lower(kinds)):'alle ordtyper blandet'}.${tenses.length?` Verberne kun i ${list(lower(tenses))}.`:''} Sværhedsgrad: ${trainingDrillLevelName(drill.level).toLowerCase()}.${drill.theme==='free'?' Emner: frie hverdagsemner, ikke skolens pensum.':''} Giv mig den første øvelse.`;
}
// Whether what stands in a blank is a bent form of a word that is no verb (trainingIsBent knows the verbs): "bonitas" of
// "bonito", "ciudades" of "ciudad". A wrong form counts too: the card is used, and "Tjek svar" says whether it is right.
const TRAINING_WORD_FORMS={el:'la los las',un:'una uno unos unas',yo:'me mi conmigo',tu:'te ti contigo tus tuyo tuya',el_:'lo le se la los las les',ella:'la le se las',nosotros:'nos',vosotros:'os',ellos:'los les se las',ellas:'las les se',usted:'lo la le se',ustedes:'los las les se',
 mi:'mis mio mia',su:'sus suyo suya',este:'esta estos estas esto',ese:'esa esos esas eso',aquel:'aquella aquellos aquellas aquello',alguno:'algun',ninguno:'ningun',bueno:'buen bien mejor',malo:'mal peor',grande:'gran',primero:'primer',tercero:'tercer',ciento:'cien'};
const trainingWordKept=new Map();
function trainingWordForms(word){
 // "el" is the article and, with its accent, "han": the bank's word says which.
 const base=trainingBentPlain(word),key=/^él$/i.test(String(word).normalize('NFC').trim())?'el_':base;if(!base)return new Set();
 if(trainingWordKept.has(key))return trainingWordKept.get(key);
 const forms=new Set([base,...(TRAINING_WORD_FORMS[key]?.split(' ')||[])]);
 if(!['el','un','yo','tu','mi','su'].includes(base)){
  const stem=base.replace(/[aeo]$/,'');
  for(const one of new Set([stem,stem.replace(/z$/,'c'),base]))if(one.length>1)for(const end of ['a','o','e','as','os','es','s','mente','amente','emente'])forms.add(one+end);
 }
 trainingWordKept.set(key,forms);return forms;
}
function trainingWordIsBent(word,value){const said=trainingBentPlain(value);return !!said&&trainingWordForms(word).has(said)}
// The row that is open: its bank is the task itself, so it is never hidden, and its cards follow every kind of word.
function trainingWordsRow(active=trainingState.active){return active?.drill?.bend===true}

// ---- The page (view "words") and its tile on the subject's page ----
// Nothing picked is remembered but what the texts are about, which is the grammar page's own choice (trainingDrillDraft).
const trainingWords={kinds:[],tenses:[],level:0};
function trainingWordsFits(subject){return /^spansk\b/i.test(String(subject||'').trim())}
function trainingWordsIcon(){return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="7" y="3.5" width="10" height="6" rx="3"/><path d="M12 9.5v4M9.8 11.5 12 13.7l2.2-2.2"/><path d="M3 19.5h4M17 19.5h4"/><rect x="8.5" y="16.5" width="7" height="4.5" rx="1.5"/></svg>'}
function trainingWordsTileHtml(subject){
 if(!trainingWordsFits(subject))return '';
 return `<button type="button" class="tr-skill" style="--th-hue:172" data-tw-open><span class="tr-skill-icon" aria-hidden="true">${trainingWordsIcon()}</span><span class="tr-skill-text"><strong>${TRAINING_WORD_TITLE}</strong><small>Find ordet, bøj det, og sæt det ind</small></span></button>`;
}
function trainingWordsOpen(){
 Object.assign(trainingWords,{kinds:[],tenses:[],level:0});trainingCloseMenu();trainingCloseOverlay();trainingSetView('words');trainingPaintSessionBar();
 const scroll=trainingState.root?.querySelector?.('#trainingScroll');if(scroll)scroll.scrollTop=0;
}
function trainingWordsDraft(){return trainingDrillDraft(trainingState.active?.subject||'Spansk','grammar')}
function trainingWordsChoice(){return trainingWordDrill({...trainingWords,theme:trainingWordsDraft().theme})}
function trainingWordsSummary(){
 const {level}=trainingWords;if(!level)return 'Vælg en sværhedsgrad for at starte';
 const kinds=trainingWordKinds(trainingWords.kinds),drill=trainingWordsChoice(),tenses=drill.tenses||[];
 return [!kinds.length?'Alle ordtyper blandet':kinds.length>2?kinds.length+' ordtyper':kinds.join(' og '),tenses.length>2?tenses.length+' tider':tenses.join(' og '),drill.theme==='free'?'Frie emner':'',trainingDrillLevelName(level)].filter(Boolean).join(' · ');
}
function trainingWordsPageHtml(){
 const icon=trainingHubIcon,kinds=trainingWordKinds(trainingWords.kinds),tenses=trainingDrillTenses(trainingWords),level=trainingWords.level,theme=trainingWordsDraft().theme||'school',online=trainingOnline();
 const chips=(all,on,name)=>all.map(item=>`<button type="button" class="gr-topic${on.includes(item)?' is-on':''}" data-tw-${name}="${esc(item)}" aria-pressed="${on.includes(item)}">${on.includes(item)?icon('check'):''}<span>${esc(item)}</span></button>`).join('');
 const section=(id,title,note,clear,body)=>`<section class="gr-section" aria-labelledby="${id}"><div class="gr-section-head"><h3 id="${id}">${title}</h3>${note?`<span class="gr-note">${note}</span>`:''}${clear}</div>${body}</section>`;
 const picked=list=>list.length===1?'1 valgt':list.length+' valgt',clear=name=>`<button type="button" class="gr-group-all" data-tw-clear="${name}">Fravælg alle</button>`;
 const levels=TRAINING_DRILL_LEVELS.map(item=>`<button type="button" class="gr-level${item.id===level?' is-on':''}" role="radio" aria-checked="${item.id===level}" data-tw-level="${item.id}">${trainingLevelBars(item.id)}<span>${item.label}</span></button>`).join('');
 const themes=TRAINING_DRILL_THEMES.map(item=>`<button type="button" class="gr-kind${item.id===theme?' is-on':''}" role="radio" aria-checked="${item.id===theme}" data-tw-theme="${item.id}"><span class="gr-kind-icon">${icon(item.icon)}</span><span class="gr-kind-text"><strong>${item.title}</strong><small>${item.line}</small></span></button>`).join('');
 return `<div class="gr" data-no-word-help><header class="gr-head is-back"><button type="button" class="tr-link tr-back" data-tw-back aria-label="Tilbage til Spansk">${icon('chevron')}<span>Spansk</span></button><h1>${TRAINING_WORD_TITLE}</h1><p class="gr-lead">Som i delprøve 1: ordene står i grundform i en ordbank. Find det, der passer i hullet, bøj det, og sæt det ind. Hvert ord bruges kun én gang.</p></header>
${section('twKindsTitle','Ordtyper',kinds.length?picked(kinds):'Ingen valgt: alle ordtyper blandes',kinds.length?clear('kinds'):'',`<div class="gr-topics" role="group" aria-labelledby="twKindsTitle">${chips(TRAINING_WORD_KINDS,kinds,'kind')}</div>`)}
${trainingWordVerbs(kinds)?section('twTensesTitle','Verbernes tider',tenses.length?picked(tenses):'Ingen valgt: tiderne følger sværhedsgraden',tenses.length?clear('tenses'):'',`<div class="gr-topics" role="group" aria-labelledby="twTensesTitle">${chips(TRAINING_WRITING_TENSES,tenses,'tense')}</div>`):''}
${section('twLevelTitle','Sværhedsgrad','','',`<div class="gr-levels" role="radiogroup" aria-labelledby="twLevelTitle">${levels}</div>`)}
${section('twThemeTitle','Det handler teksterne om','','',`<div class="gr-kinds" role="radiogroup" aria-labelledby="twThemeTitle">${themes}</div>`)}
<footer class="gr-foot"><span class="gr-summary">${esc(trainingWordsSummary())}</span>${online?'':'<button type="button" class="tk-link" data-training-connect>Forbind AI for at træne</button>'}<button type="button" class="gr-start" data-tw-start ${online&&level?'':'disabled'}><span>Start øvelserne</span>${icon('arrow')}</button></footer></div>`;
}
function trainingPaintWords(){
 const box=trainingState.root?.querySelector?.('#trainingWords');if(!box)return;
 const on=trainingState.view==='words';if(box.hidden===on)box.hidden=!on;if(!on)return;
 const html=trainingWordsPageHtml();if(box._html===html)return;
 // Drawn again, the button pressed keeps the keyboard.
 const held=box.contains?.(document.activeElement)?[...document.activeElement.attributes].find(one=>one.name.startsWith('data-tw-')):null;
 box.innerHTML=html;box._html=html;
 if(held)box.querySelector(`[${held.name}="${held.value}"]`)?.focus?.({preventScroll:true});
}
function trainingWordsClick(find){
 if(find('[data-tw-open]')){trainingWordsOpen();return true}
 if(trainingState.view!=='words')return false;
 const state=trainingWords;let node;
 if(find('[data-tw-back]')){trainingSetView('home');return true}
 if(find('[data-tw-start]')){
  if(!state.level||!trainingOnline())return true;
  const drill=trainingWordsChoice();trainingStart({subject:trainingState.active?.subject||'Spansk',mode:'grammar',message:trainingWordLine(drill),drill});return true;
 }
 const toggle=(list,all,item)=>all.filter(one=>one===item?!list.includes(one):list.includes(one));
 if((node=find('[data-tw-kind]')))state.kinds=toggle(state.kinds,TRAINING_WORD_KINDS,node.dataset.twKind);
 else if((node=find('[data-tw-tense]')))state.tenses=toggle(state.tenses,TRAINING_WRITING_TENSES,node.dataset.twTense);
 else if((node=find('[data-tw-clear]')))state[node.dataset.twClear==='tenses'?'tenses':'kinds']=[];
 else if((node=find('[data-tw-level]'))){const id=Number(node.dataset.twLevel);if(TRAINING_DRILL_LEVELS.some(item=>item.id===id))state.level=id}
 else if((node=find('[data-tw-theme]'))){const draft=trainingWordsDraft();if(node.dataset.twTheme==='free')draft.theme='free';else delete draft.theme;trainingDrillStore()}
 else return false;
 trainingPaintWords();return true;
}
function trainingWordsCrumbs(next){return `<button type="button" class="tr-crumb" data-tw-back>${esc(trainingState.active?.subject||'Spansk')}</button>${next}<span class="tr-crumb is-here">${TRAINING_WORD_TITLE}</span>`}
