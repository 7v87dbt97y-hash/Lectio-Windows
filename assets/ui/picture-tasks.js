// Billedbeskrivelser: the exam sets' picture tasks on the student's own photos (22.12.2026, asked for: choose several things and
// do them, so they fit the exam sets). A form is a focus of picture-descriptions.js with its own text for each photo
// ("calle@titel"); the demands on top of it (how many sentences, word classes, a tense, other words) are chosen as many at a
// time as the student likes and do not change the text already written. What there is to choose comes from the server
// (lectio_core/training/picture_tasks.py: data.foci with form, and data.demands), which also gives the AI the rule.
// pdMemory().wants: {photo's id: demands}, wantsLast: {form: demands}, pairs: {photo's id: "Sandt eller falsk"}.
function pdDemands(){return pdState.data?.demands||null}
function pdTaskForms(){return pdDemands()?pdFoci().filter(focus=>focus.form):[]}
function pdTaskChoices(){const talk=pdFocus('samtale');return [...pdTaskForms(),...(talk&&pdDemands()?[talk]:[])]}
function pdTaskCounts(form){return form.form?form.counts||[]:form.id==='samtale'?pdDemands()?.samtale||[]:[]}
function pdTaskSeed(text){let seed=7;for(const char of String(text))seed=(seed*31+char.codePointAt(0))%1000003;return seed}
// The demands of a text: its own, else what was last chosen for that form, else the exam's usual ones.
function pdWantsOf(key,form){
 const memory=pdMemory(),kept=(memory.wants||{})[key]||(memory.wantsLast||{})[form.id]||{words:form.words_first||[]},counts=pdTaskCounts(form),demands=pdDemands()||{words:[]};
 return {count:counts.find(count=>count.id===kept.count)?.id||(form.form?counts[0]?.id||'':''),words:form.shape==='pair'||form.kind==='pair'?[]:demands.words.map(word=>word.id).filter(id=>(kept.words||[]).includes(id)),
  tense:counts.length&&pdFocus('tid.'+kept.tense)?kept.tense:'',fresh:!!counts.length&&kept.fresh===true,turn:Number(kept.turn)||0,pick:(memory.wants||{})[key]?.pick||''};
}
function pdWantsSave(key,form,wants){
 const memory=pdMemory(),{count,words,tense,fresh}=wants;
 pdRemember({wants:{...(memory.wants||{}),[key]:wants},wantsLast:{...(memory.wantsLast||{}),[form.id]:{count,words,tense,fresh}}});
}
// A text begun keeps the demands it was begun with, also when others are chosen on the next photo.
function pdWantsKeep(id){
 if((pdMemory().wants||{})[id])return;
 const item=pdPicture(id),form=item?.practice&&pdFocus(item.focus);if(form)pdRemember({wants:{...(pdMemory().wants||{}),[id]:pdWantsOf(id,form)}});
}
function pdTaskDemandLine(wants){
 const demands=pdDemands(),said=wants.words.map(id=>`mindst ${demands.least} ${demands.words.find(word=>word.id===id)?.said}`),tense=wants.tense&&pdFocus('tid.'+wants.tense)?.name||'';
 return [said.length?'Brug '+(said.length>1?said.slice(0,-1).join(', ')+' og ':'')+said.at(-1)+'.':'',tense?`Skriv i ${tense.charAt(0).toLowerCase()+tense.slice(1)}.`:'',wants.fresh?demands.fresh:''].filter(Boolean).join(' ');
}
function pdTaskLine(form,wants){
 const first=form.form?form.line.replace('{antal}',wants.count):'Find selv på, hvad personerne snakker om.'+(wants.count?` Skriv ${wants.count} sætninger på spansk.`:'');
 return [first,pdTaskDemandLine(wants)].filter(Boolean).join(' ');
}
function pdTaskDanishTitle(item){return /^(den|det|de|et) /i.test(String(item?.title||''))}
// The three to choose between: the photo's own title and two that share no word with it.
function pdTaskOptions(item){
 const demands=pdDemands(),own=pdWords(item.title+' '+(item.place||'')).filter(word=>word.length>3),free=demands.wrong.filter(text=>!pdWords(text).some(word=>word.length>3&&own.includes(word))),seed=pdTaskSeed(pdBase(item.id)),first=seed%free.length,step=1+seed%(free.length-1);
 const options=[free[first],free[(first+step)%free.length]];options.splice(seed%3,0,item.title);return options;
}
function pdTaskBeginnings(item,wants,own){
 if(item.ai&&!wants.turn&&(own.starters||[]).length>=4&&!item.id.includes('@'))return own.starters;
 const seed=pdTaskSeed(pdBase(item.id))+wants.turn;return pdDemands().beginnings.map((row,index)=>row[(seed+index)%row.length]);
}
// The photo as the page shows it in one of these forms: free boxes as many as the task asks for, and never fewer than what is
// written, so another number of sentences takes nothing away.
function pdTaskItem(item){
 const form=item&&pdDemands()?pdFocus(item.focus):null;if(!form||!form.form&&form.id!=='samtale')return item;
 const wants=pdWantsOf(item.id,form);if(!form.form&&!wants.count&&!wants.words.length&&!wants.tense&&!wants.fresh)return item;
 const own=item.own||item.task||{},count=pdTaskCounts(form).find(entry=>entry.id===wants.count),shape=form.kind||'talk',boxes=shape!=='finish'&&shape!=='pair';
 const kept=(pdMemory().drafts||{})[item.id]?.more,written=Array.isArray(kept)?kept.reduce((most,line,index)=>String(line||'').trim()?index+1:most,0):0;
 const tense=wants.tense&&pdFocus('tid.'+wants.tense);
 return {...item,practice:true,shape,wants,hides:!!form.hides,free:boxes?Math.max(count?.most||PD_FREE,written):0,least:count?.least||0,most:count?.most||0,options:form.id==='forestiller'?pdTaskOptions(item):null,
  task:{instruction:pdTaskLine(form,wants),ending:form.ending,words_label:form.words_label,verbs:[],glossary:wants.fresh?[]:form.form?own.glossary||[]:item.task?.glossary||[],
   starts:shape==='finish'||shape==='pair'?[]:tense?tense.starts||[]:form.starts||[],starters:shape==='finish'?pdTaskBeginnings(item,wants,own):shape==='title'?['Título:']:[],labels:shape==='title'?['Titel']:[]}};
}
// What goes with every question to the AI about such a text.
function pdTaskSent(item){
 if(!item?.practice)return {};
 const {count,words,tense,fresh,pick}=item.wants;return {wants:{count,words,tense,fresh,...(item.options?{options:item.options,pick}:{})}};
}

// The checks beside the writing: hints while writing, counted from word lists; the feedback is what judges -------------------
const PD_TASK_PREPOSITIONS=new Set('a al ante bajo con contra de del desde durante en entre hacia hasta para por segun sin sobre tras'.split(' '));
const PD_TASK_ADVERBS=new Set('muy aqui alli ahi alla ahora hoy ayer anoche siempre nunca jamas tambien tampoco ya todavia aun bien mal mas menos tan solo solamente casi despues antes luego pronto temprano cerca lejos arriba abajo dentro fuera detras delante encima debajo enfrente quiza quizas bastante demasiado ademas entonces juntos'.split(' ').filter(word=>word!=='juntos'));
const PD_TASK_POSSESSIVES=new Set('mi mis tu tus su sus nuestro nuestra nuestros nuestras vuestro vuestra vuestros vuestras mío mía míos mías tuyo tuya tuyos tuyas suyo suya suyos suyas'.split(' '));
const PD_TASK_ADJECTIVES='grande pequeno bonito feo joven viejo anciano alto delgado gordo rubio moreno rojo azul verde amarillo blanco negro gris marron feliz triste contento cansado simpatico importante dificil facil largo corto nuevo bueno malo guapo tranquilo alegre serio rico pobre lleno vacio limpio sucio caliente frio interesante aburrido divertido diferente tradicional moderno hermoso sentado preocupado enfadado orgulloso amable colorido'.split(' ');
function pdTaskAdjectives(){
 if(pdTaskAdjectives.cache)return pdTaskAdjectives.cache;
 const forms=new Set(pdAdjectiveForms());
 for(const word of PD_TASK_ADJECTIVES){forms.add(word);if(word.endsWith('o'))for(const end of ['a','os','as'])forms.add(word.slice(0,-1)+end);else forms.add(word+(/[aeiou]$/.test(word)?'s':'es'))}
 return pdTaskAdjectives.cache=forms;
}
function pdTaskWordCount(kind,text){
 if(kind==='pos')return (String(text).normalize('NFC').toLowerCase().match(/\p{L}+/gu)||[]).filter(word=>PD_TASK_POSSESSIVES.has(word)).length;
 const words=pdWords(text);
 return words.filter(word=>kind==='prep'?PD_TASK_PREPOSITIONS.has(word):kind==='adv'?PD_TASK_ADVERBS.has(word)||word.length>6&&word.endsWith('mente'):pdTaskAdjectives().has(word)).length;
}
function pdTaskChecks(item,sheet){
 const draft=pdDraft(item.id),wants=item.wants,demands=pdDemands(),lines=item.shape==='finish'?draft.lines:draft.more,full=lines.filter(line=>String(line).trim()),text=full.join('\n'),checks=[];
 if(item.shape==='title')checks.push(['En titel','',!!String(draft.lines[0]||'').trim()]);
 if(item.options)checks.push(['Et kryds','',!!wants.pick]);
 if(item.shape==='finish')checks.push(['Alle begyndelser gjort færdige',`${full.length}/${item.task.starters.length}`,full.length>=item.task.starters.length]);
 if(item.least)checks.push([`${wants.count} ${item.shape==='dialogue'?'replikker':'sætninger'}`,`${Math.min(full.length,item.least)}/${item.least}`,full.length>=item.least]);
 for(const id of wants.words){const word=demands.words.find(entry=>entry.id===id),count=pdTaskWordCount(id,text);checks.push([`Mindst ${demands.least} ${word.name} (${word.examples})`,`${Math.min(count,demands.least)}/${demands.least}`,count>=demands.least])}
 if(wants.tense){const count=pdTenseCount(wants.tense,text),name=pdFocus('tid.'+wants.tense).name;checks.push([`Udsagnsord i ${name.charAt(0).toLowerCase()+name.slice(1)}`,`${Math.min(count,3)}/3`,count>=3])}
 if(wants.fresh){const again=pdRepeated(text);checks.push([again.length?`Gentaget: ${again.join(', ')}`:'Ingen ord gentaget','',full.length>1&&!again.length])}
 return [...checks,...(item.shape==='talk'||!wants.tense&&['beskriv','titel'].includes(item.focus)?sheet:[])];
}
// Every line right as the feedback has it, and the server says the text does what the task asks.
function pdTaskSolved(item,review){
 if(!item?.practice||review?.scope||review?.status!=='done'||review.solves!==true)return false;
 const {lines,fields}=pdReviewLines(item,pdDraft(item.id));
 return !!lines.length&&fields.length===review.fields.length&&lines.every(line=>line.approved)&&(!item.options||item.wants.pick===item.title);
}
// Kept when it happens, with the text and the task it was right for: another text or other demands have to be judged again.
function pdTaskSettle(review){
 const item=pdPicture(review?.picture);if(!pdTaskSolved(item,review))return;
 pdRemember({solved:{...(pdMemory().solved||{}),[item.id]:{text:pdDraftText(item,pdDraft(item.id)),task:item.task.instruction}}});
}
function pdTaskDone(id){
 const item=pdPicture(id);if(!item)return false;
 if(item.shape==='pair'){const pair=pdPairOf(id);return !!pair&&pair.rows.every((row,index)=>pair.marks?.[index]===true)}
 const kept=(pdMemory().solved||{})[item.id];return !!kept&&kept.text===pdDraftText(item,pdDraft(item.id))&&kept.task===item.task?.instruction&&(!item.options||item.wants.pick===item.title);
}

// The choices ---------------------------------------------------------------------------------------------------------------
function pdTaskWantsHtml(form,wants,where){
 const demands=pdDemands(),counts=pdTaskCounts(form),pill=(want,on,name,title='')=>`<button type="button" class="pd-pill is-small" data-pd-want="${esc(want)}" aria-pressed="${on}"${title?` title="${esc(title)}"`:''}>${esc(name)}</button>`,row=(name,pills)=>`<div class="pd-want-row" role="group" aria-label="${esc(name)}"><span class="pd-want-name">${esc(name)}</span><div class="pd-pills">${pills}</div></div>`;
 if(form.kind==='pair')return '';
 const tenses=pdFoci().find(focus=>focus.tenses)?.tenses||[];
 return `<div class="pd-wants" data-pd-wants="${where}">${counts.length?row(form.kind==='dialogue'?'Replikker':'Sætninger',(form.form?'':pill('count:',!wants.count,'Frit'))+counts.map(count=>pill('count:'+count.id,wants.count===count.id,count.id.replace('-','–'))).join('')):''}
  ${row(`Brug mindst ${demands.least}`,demands.words.map(word=>pill('words:'+word.id,wants.words.includes(word.id),word.name,word.examples)).join(''))}
  ${counts.length?row('Skriv i',pill('tense:',!wants.tense,'Valgfri tid')+tenses.map(tense=>pill('tense:'+tense.id.slice(4),wants.tense===tense.id.slice(4),tense.name)).join(''))+row('Ordvalg',pill('fresh:',wants.fresh,'Andre ord, end du plejer')):''}</div>`;
}
// Over the writing: which task, and what it asks for. The photo's own task stands first; a text written in one of the earlier
// focuses (a tense, other words) can still be opened.
function pdTaskRowHtml(item){
 const base=pdPicture(pdBase(item.id)),current=pdFocusOf(item),own=pdFocusOf(base),drafts=pdMemory().drafts||{},forms=pdTaskChoices().filter(form=>!(form.hides&&pdTaskDanishTitle(base))),ids=new Set(forms.map(form=>form.id));
 const old=pdIdsOf(base.id).map(id=>id.split('@')[1]).filter(id=>id&&id!==own&&!ids.has(id)&&pdFocus(id)&&(id===current||drafts[base.id+'@'+id]));if(!ids.has(current)&&current!==own&&!old.includes(current))old.push(current);
 const pill=(id,name)=>{const key=id===own?base.id:base.id+'@'+id;return `<button type="button" class="pd-pill" data-pd-focus="${esc(id)}" aria-pressed="${id===current}">${esc(name)}${pdTaskDone(key)?'<span class="pd-pill-done" aria-label="løst"> ✓</span>':''}</button>`};
 const form=pdFocus(current),wanted=(form?.form||current==='samtale')&&form.kind!=='pair';
 return `<section class="pd-choose"><div class="pd-choose-head"><h4 class="pd-subhead">Vælg opgave</h4><button type="button" class="pd-link" data-pd-exam-draw>Træk en eksamensopgave</button></div>
  <div class="pd-pills" role="group" aria-label="Opgave">${ids.has(own)?'':pill(own,own==='billede'?base.ai?pdKind(base):'Arkets opgave':pdFocus(own)?.name||pdKind(base))}${old.map(id=>pill(id,pdFocus(id).name)).join('')}${forms.map(entry=>pill(entry.id,entry.name)).join('')}</div>
  ${wanted?`<details class="pd-choose-wants"${pdMemory().wantsShut?'':' open'}><summary>Krav til teksten</summary>${pdTaskWantsHtml(form,pdWantsOf(item.id,form),'')}</details>`:''}</section>`;
}
function pdTaskMakeFocus(){const kept=pdMemory().makeFocus;return pdTaskChoices().some(form=>form.id===kept)?kept:'beskriv'}
function pdTaskMakeHtml(){
 const current=pdTaskMakeFocus(),form=pdFocus(current);
 return `<div class="pd-pills" role="group" aria-label="Opgave">${pdTaskChoices().map(entry=>`<button type="button" class="pd-pill" data-pd-make-focus="${entry.id}" aria-pressed="${entry.id===current}">${esc(entry.name)}</button>`).join('')}</div>${pdTaskWantsHtml(form,pdWantsOf('make:'+current,form),'make')}`;
}
function pdTaskMakeWants(){const focus=pdTaskMakeFocus(),{count,words,tense,fresh}=pdWantsOf('make:'+focus,pdFocus(focus));return {count,words,tense,fresh}}
function pdTaskDrawHtml(){return pdTaskForms().length?`<section class="pd-make pd-draw"><h3>Træn som til eksamen</h3><p class="pd-muted">Få en tilfældig billedopgave med de samme krav som i eksamenssættene.</p><button type="button" class="pd-button" data-pd-exam-draw>Træk en eksamensopgave</button></section>`:''}
// Over the writing in "Hvad forestiller billedet?".
function pdTaskOptionsHtml(item){
 if(!item.options)return '';
 const pick=item.wants.pick;
 return `<div class="pd-options" role="radiogroup" aria-label="Hvad forestiller billedet?">${item.options.map((option,index)=>`<button type="button" class="pd-option${pick===option?option===item.title?' is-right':' is-wrong':''}" role="radio" aria-checked="${pick===option}" data-pd-option="${index}"><span class="pd-option-box" aria-hidden="true">${pick===option?'×':''}</span><span lang="es">${esc(option)}</span></button>`).join('')}${pick&&pick!==item.title?'<p class="pd-feedback is-wrong" role="status">Kig på billedet igen.</p>':''}</div>`;
}
function pdTaskWant(want,where){
 const make=where==='make',item=make?null:pdPicture(pdState.picture),form=pdFocus(make?pdTaskMakeFocus():item?.focus);if(!form)return;
 const key=make?'make:'+form.id:item.id,wants=pdWantsOf(key,form),[name,value]=want.split(':');
 if(name==='words')wants.words=wants.words.includes(value)?wants.words.filter(id=>id!==value):[...wants.words,value];else if(name==='fresh')wants.fresh=!wants.fresh;else wants[name]=value;
 pdWantsSave(key,form,wants);
 // A feedback from before the change does not say whether the text does what is asked now.
 if(!make){const review=pdState.review,reviews=pdMemory().reviews||{};if(review?.picture===key&&review.solves)review.solves=false;if(reviews[key]?.solves)pdRemember({reviews:{...reviews,[key]:{...reviews[key],solves:false}}})}
 pdPaint();if(!make&&name==='fresh'&&wants.fresh)pdFreshFirst();
}
// A task as it could stand in a set: one of the forms with one of the sets' own numbers and, for a description, one word class.
// A text already begun is not given other demands.
function pdTaskDraw(){
 const pick=list=>list[Math.floor(Math.random()*list.length)],here=pdPicture(pdState.picture),forms=pdTaskForms(),drafts=pdMemory().drafts||{},key=(photo,form)=>pdFocusOf(photo)===form.id?photo.id:photo.id+'@'+form.id,begun=(photo,form)=>!!drafts[key(photo,form)]||!!pdPairOf(key(photo,form));
 const photos=here?[pdPicture(pdBase(here.id))]:(pdState.data.pictures||[]).filter(photo=>photo.kind!=='free');
 const all=photos.flatMap(photo=>forms.filter(form=>!(form.hides&&pdTaskDanishTitle(photo))&&!(here&&form.id===here.focus)).map(form=>({photo,form}))),fresh=all.filter(({photo,form})=>!begun(photo,form)),from=fresh.length?fresh:all;if(!from.length)return;
 // The form first, so each of them comes as often as the others.
 const form=pick([...new Set(from.map(entry=>entry.form))]),{photo}=pick(from.filter(entry=>entry.form===form)),id=key(photo,form);
 if(!begun(photo,form))pdRemember({wants:{...(pdMemory().wants||{}),[id]:{...pdWantsOf(id,form),count:pick(form.counts||[])?.id||'',words:form.id==='beskriv'?[pick(pdDemands().words).id]:[],tense:'',fresh:false}}});
 pdState.picture=photo.id;pdRemember({focusOf:{...(pdMemory().focusOf||{}),[photo.id]:form.id}});if(pdState.review?.picture&&pdState.review.picture!==id)pdReviewStop();pdIdeasStop();pdPictureOpen(photo.id);
}
async function pdTaskBeginningsNew(){
 const item=pdPicture(pdState.picture),form=pdFocus(item?.focus);if(item?.shape!=='finish')return;
 if(pdDraft(item.id).lines.some(line=>line.trim())&&!await confirmDelete('Slet dine sætninger?','Du får fire andre begyndelser, og det, du har skrevet til dem her, bliver slettet.','Slet og få nye'))return;
 const wants=pdWantsOf(item.id,form);pdReviewStop();pdMistakesSave(item.id,[]);pdSaveDraft(item.id,{lines:[],more:[],done:[]});pdWantsSave(item.id,form,{...wants,turn:wants.turn+1});pdPaint();
}

// "Sandt eller falsk?" over two photos ----------------------------------------------------------------------------------------
const pdPair={client:'pdt'+Date.now().toString(36)+Math.random().toString(36).slice(2,12),run:0,key:'',status:'',job:'',model:'',error:''};
function pdPairOf(id){const pair=(pdMemory().pairs||{})[id];return pair&&Array.isArray(pair.rows)&&pair.rows.length&&pdPicture(pair.other)?pair:null}
function pdPairSave(id,pair){pdRemember({pairs:{...(pdMemory().pairs||{}),[id]:pair}})}
function pdPairStop(){if(pdPair.status==='working'&&pdPair.job)api('training-translate',{action:'cancel',client_id:pdPair.client,id:pdPair.job}).catch(()=>{});Object.assign(pdPair,{run:pdPair.run+1,status:'',job:'',error:''})}
function pdPairShown(id){return pdHere()&&pdState.tab==='pictures'&&pdState.picture===id}
async function pdPairMake(){
 const item=pdPicture(pdState.picture);if(item?.shape!=='pair'||pdPair.status==='working'&&pdPair.key===item.id)return;
 pdPairStop();const run=pdPair.run,before=pdPairOf(item.id),base=pdBase(item.id),others=(pdState.data.pictures||[]).filter(photo=>photo.id!==base&&photo.kind!=='free'&&(photo.images||[]).length),fresh=others.filter(photo=>photo.id!==before?.other),from=fresh.length?fresh:others;
 if(!from.length){toast('Der skal være to billeder til den her opgave.');return}
 const other=from[Math.floor(Math.random()*from.length)].id,seen=[...(before?.seen||[]),...(before?.rows||[]).map(row=>row.es)].slice(-40),stopped=()=>pdPair.run!==run,paint=()=>{if(pdPairShown(item.id))pdPaint()};
 Object.assign(pdPair,{status:'working',key:item.id,model:''});paint();
 try{
  let job=await api('training-translate',{action:'picture-pair',client_id:pdPair.client,picture:item.id,other,seen},30000);
  while(job&&['queued','running'].includes(job.status)){
   if(stopped()){api('training-translate',{action:'cancel',client_id:pdPair.client,id:job.id}).catch(()=>{});return}
   pdPair.job=job.id;if(job.model&&job.model!==pdPair.model){pdPair.model=job.model;paint()}
   await new Promise(resolve=>setTimeout(resolve,400));if(!stopped())job=await api('training-translate',{action:'status',client_id:pdPair.client,id:job.id},15000);
  }
  if(stopped())return;
  if(job?.status==='done'&&Array.isArray(job.items)&&job.items.length){pdPairSave(item.id,{other,rows:job.items,picks:{},marks:{},shown:{},seen});Object.assign(pdPair,{status:'',job:''})}
  else Object.assign(pdPair,{status:'error',job:'',error:String(job?.error||'Sætningerne kunne ikke laves. Prøv igen.')});
 }catch(error){if(stopped())return;Object.assign(pdPair,{status:'error',job:'',error:error.message||'Sætningerne kunne ikke laves. Prøv igen.'})}
 paint();
}
function pdPairHtml(item){
 const pair=pdPairOf(item.id),mine=pdPair.key===item.id,working=mine&&pdPair.status==='working',other=pair&&pdPicture(pair.other),names={1:'Billede 1',begge:'Begge',2:'Billede 2'},all=pair&&pair.rows.every((_,index)=>pair.picks[index]),right=pair?pair.rows.filter((_,index)=>pair.marks[index]===true).length:0,checked=pair&&Object.keys(pair.marks).length;
 const photo=(picture,number)=>`<figure class="pd-pair-photo"><figcaption>Billede ${number}</figcaption><button type="button" class="pd-zoom" data-pd-zoom title="Vis billedet stort">${pdFigureHtml(picture,{large:true})}</button><small class="pd-credit">${esc([picture.place,picture.credit].filter(Boolean).join(' · '))}</small></figure>`;
 const rows=pair?`<ol class="pd-pair-rows">${pair.rows.map((row,index)=>{const mark=pair.marks[index];return `<li class="pd-pair-row${mark===true?' is-right':mark===false?' is-wrong':''}"><p lang="es">${esc(row.es)}</p><div class="pd-pills" role="group" aria-label="Hvor passer sætningen?">${['1','begge','2'].map(value=>`<button type="button" class="pd-pill is-small" data-pd-pair="${index}:${value}" aria-pressed="${pair.picks[index]===value}"${mark===true?' disabled':''}>${names[value]}</button>`).join('')}<span class="pd-pair-mark" role="status">${mark===true?'✓ Rigtigt':mark===false?'Kig igen':''}</span></div>${mark===false&&!pair.shown[index]?`<button type="button" class="pd-link" data-pd-pair-why="${index}">Vis forklaringen</button>`:''}${pair.shown[index]?`<p class="pd-muted">${esc(row.why)}</p>`:''}</li>`}).join('')}</ol>`:'';
 const wait=working?`<div class="pd-review-wait" role="status"><span class="pd-review-think">${pdThink(pdPair.model)}</span><div><p><strong>Ser på de to billeder og skriver sætninger …</strong></p></div></div><div class="pd-actions"><button type="button" class="pd-button is-quiet" data-pd-pair-stop>Stop</button></div>`:'';
 const error=mine&&pdPair.status==='error'?`<p class="pd-feedback is-wrong" role="alert">${esc(pdPair.error)}</p>`:'';
 return `<div class="pd-task"><div class="pd-task-left">${photo(item,1)}${other&&!working?photo(other,2):''}</div><div class="pd-task-right">${pdTaskRowHtml(item)}<p class="pd-instruction">${esc(item.task.instruction)}</p>${working?wait:`${rows}${error}${checked?`<p class="pd-feedback${right===pair.rows.length?' is-right':''}" role="status">${right===pair.rows.length?'Alle er rigtige.':`${right} af ${pair.rows.length} er rigtige.`}</p>`:''}<div class="pd-actions"><button type="button" class="pd-button${pair?' is-quiet':''}" data-pd-pair-make>${pair?'Et nyt billede og nye sætninger':'Find et billede mere, og lav sætningerne'}</button>${pair&&right<pair.rows.length?`<button type="button" class="pd-button" data-pd-pair-check${all?'':' disabled'}>Tjek svarene</button>`:''}</div>`}${pdSideHtml(item)}</div></div>`;
}
function pdPairClick(find){
 const id=pdState.picture,pair=pdPairOf(id);let node;
 if(find('[data-pd-pair-make]')){pdPairMake();return true}
 if(find('[data-pd-pair-stop]')){pdPairStop();pdPaint();return true}
 if(!pair)return false;
 if((node=find('[data-pd-pair]'))){const [index,value]=node.dataset.pdPair.split(':'),marks={...pair.marks};if(marks[index]!==true){delete marks[index];pdPairSave(id,{...pair,marks,picks:{...pair.picks,[index]:value}});pdPaint()}return true}
 if((node=find('[data-pd-pair-why]'))){pdPairSave(id,{...pair,shown:{...pair.shown,[node.dataset.pdPairWhy]:true}});pdPaint();return true}
 if(find('[data-pd-pair-check]')){if(pair.rows.every((_,index)=>pair.picks[index]))pdPairSave(id,{...pair,marks:Object.fromEntries(pair.rows.map((row,index)=>[index,pair.picks[index]===row.true]))});pdPaint();return true}
 return false;
}
function pdTaskClick(find){
 let node;
 if((node=find('[data-pd-want]'))){pdTaskWant(node.dataset.pdWant,node.closest('[data-pd-wants]')?.dataset?.pdWants||'');return true}
 if(find('[data-pd-exam-draw]')){pdTaskDraw();return true}
 if((node=find('.pd-choose-wants>summary'))){pdRemember({wantsShut:!!node.parentElement?.open});return true}
 if((node=find('[data-pd-option]'))){const item=pdPicture(pdState.picture);if(item?.options)pdWantsSave(item.id,pdFocus(item.focus),{...pdWantsOf(item.id,pdFocus(item.focus)),pick:item.options[Number(node.dataset.pdOption)]||''});pdPaint();return true}
 if(find('[data-pd-beginnings]')){pdTaskBeginningsNew();return true}
 return pdPairClick(find);
}
