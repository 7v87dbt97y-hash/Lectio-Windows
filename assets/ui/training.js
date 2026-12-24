// Training: a chat like the ones in AI apps. A side panel with the conversations, exam sets as projects with their own
// conversations, and one writing field that stays mounted across state refreshes.
const trainingModes=[{id:'chat',label:'Faglig samtale'},{id:'practice',label:'Øvelser'},{id:'assignments',label:'Opgaver'},{id:'exam',label:'Eksamen'},{id:'quiz',label:'Quiz'},{id:'explain',label:'Forklaringer'},{id:'examset',label:'Eksamenssæt'},{id:'correct',label:'Rettelse'},{id:'bilag',label:'Læs bilag'},{id:'calc',label:'Beregninger'},{id:'models',label:'Modeller og analyse'},{id:'discuss',label:'Diskussion og vurdering'},{id:'concepts',label:'Begreber'},{id:'writing',label:'Skriftlig fremstilling'},{id:'text',label:'Tekstanalyse'},{id:'grammar',label:'Grammatik'},{id:'vocab',label:'Ordforråd'},{id:'oral',label:'Mundtlig eksamen'},{id:'topic',label:'Forløb'}];
function trainingStored(key,fallback){try{const value=JSON.parse(localStorage.getItem('lectio-training:'+key)||'null');return value??fallback}catch{return fallback}}
function trainingStore(key,value){try{localStorage.setItem('lectio-training:'+key,JSON.stringify(value))}catch{}}
const trainingState={hideOptions:trainingStored('hideOptions',false)===true,autoNext:trainingStored('autoNext',false)===true,awaitedReplies:new Set(),choiceSends:new Map(),answerSends:new Map(),aside:{open:false,session:'',items:[],busy:false,error:'',sending:false,timer:0},root:null,index:null,indexPromise:null,indexError:'',sourceStatus:null,indexTimer:null,catalog:null,catalogPromise:null,catalogError:'',sessions:new Map(),active:null,epoch:0,opening:false,sendLocks:new Set(),cancelLocks:new Set(),retryLocks:new Set(),saveBuffers:new Map(),saveTimers:new Map(),saveQueues:new Map(),editVersions:new Map(),saveErrors:new Map(),clientErrors:new Map(),failedSends:new Map(),drafts:trainingStored('drafts',{}),preferences:trainingStored('preferences',{subject:'Dansk',mode:'chat',model:'gpt-6.1-sol',reasoning_effort:'medium',module_date:''}),restored:trainingStored('active',null),pollTimer:null,polling:null,pollFailures:0,sidebarOpen:false,uploadLocks:new Set(),uploading:new Map(),view:'',project:'',hubSubject:'',search:'',setSearch:'',menu:null,narrow:false,rail:trainingStored('rail',true)!==false,split:trainingStored('split',{on:true,ratio:.5}),poppedOut:'',examData:null,examPromise:null,tasks:new Map(),taskRetry:'',taskChat:false,forms:new Map(),formTimer:null,formWait:'',formText:new Set(),formDrafts:trainingStored('taskForms',{}),skipped:trainingStored('skipped',{}),topics:new Map(),topicAsked:new Set(),topicTimers:new Map(),topicPending:new Set(),topicShown:null};
function trainingSession(value){return value?.session||value}
function trainingDraftKey(session=trainingState.active){return session?.id||'blank:'+(session?.subject||'')+':'+(session?.module_date||'')}
function trainingCurrentDraft(session=trainingState.active){const value=trainingState.drafts[trainingDraftKey(session)];return typeof value==='string'?value:String(session?.draft||'')}
function trainingSetDraft(text,session=trainingState.active){
 if(!session)return;
 trainingState.drafts[trainingDraftKey(session)]=String(text);session.draft=String(text);trainingStore('drafts',trainingState.drafts);
 if(session.id)trainingQueueSave(session.id,{draft:String(text)},{debounce:true});
}
function trainingCaptureComposer(session=trainingState.active){
 const root=trainingState.root,input=root?.querySelector('#trainingInput'),key=trainingDraftKey(session);
 if(session&&page==='training'&&root?.isConnected&&input&&key===trainingDraftKey()&&(!input.dataset.trainingDraftKey||input.dataset.trainingDraftKey===key)&&input.value!==trainingCurrentDraft(session))trainingSetDraft(input.value,session);
 return trainingCurrentDraft(session);
}
function trainingPersistActive(){const active=trainingState.active;if(!active)return;trainingStore('active',{id:active.id||'',subject:active.subject,mode:active.mode,model:active.model,reasoning_effort:active.reasoning_effort,module_date:active.module_date||''})}
// Deleted here: an answer about it that was already on its way does not put it back in the list (22.12.2026).
const trainingDeleted=new Set();
function trainingRemember(value){
 const session=trainingSession(value);if(!session||typeof session.id!=='string'||!session.id||trainingDeleted.has(session.id))return session;
 const previous=trainingState.sessions.get(session.id)||{},merged={...previous,...session};
 const before=Date.parse(previous.updated||''),after=Date.parse(session.updated||'');
 if(Number.isFinite(before)&&Number.isFinite(after)&&(before>after||before===after&&String(previous.updated).slice(-6)===String(session.updated).slice(-6)&&String(previous.updated)>String(session.updated)))return previous;
 if(session.source_status)trainingState.sourceStatus=session.source_status;
 if(trainingState.saveBuffers.has(session.id)||trainingState.saveQueues.has(session.id))for(const key of ['model','reasoning_effort','mode','drill'])if(previous[key]!==undefined)merged[key]=previous[key];
 trainingState.sessions.set(session.id,merged);return merged;
}
// The window can be seen, also while another app is in front: a reply being written goes on arriving.
function trainingIsVisible(){return page==='training'&&!!trainingState.root?.isConnected&&!document.hidden&&(typeof window==='undefined'||(window.lectioNativeVisible??window.lectioNativeActive)!==false)}
function trainingOnline(){return typeof snapshot.ai?.connected==='boolean'?snapshot.ai.connected:trainingState.index?.ai?.connected===true}
function trainingIndexStatus(){
 const value=trainingState.sourceStatus||trainingState.active?.source_status||trainingState.index?.source_status||{},pending=Number(value.pending)||0;
 const errors=Array.isArray(value.index_errors)?value.index_errors.length:Number(value.index_errors)||0;
 return {pending,total:Number(value.total)||0,errors,error:String(value.error||''),indexing:pending>0||value.indexing===true&&value.complete!==true,complete:value.complete===true||value.ready===true};
}
function trainingScheduleIndexStatus(delay=2800){
 if(!trainingIsVisible()||!trainingIndexStatus().indexing){clearTimeout(trainingState.indexTimer);trainingState.indexTimer=null;return}
 if(trainingState.indexTimer)return;
 trainingState.indexTimer=setTimeout(()=>{trainingState.indexTimer=null;trainingLoadIndex(true).catch(()=>{}).finally(()=>trainingScheduleIndexStatus())},delay);
}
function trainingUuid(){return typeof crypto!=='undefined'&&typeof crypto.randomUUID==='function'?crypto.randomUUID():'training-'+Date.now()+'-'+Math.random().toString(36).slice(2)}
function trainingBlank(settings={}){
 const blank={id:'',subject:'Dansk',mode:'chat',model:'gpt-6.1-sol',reasoning_effort:'medium',module_date:'',exam_set:'',exam_title:'',exam_task:'',exam_task_label:'',draft:'',messages:[],attachments:[],pending_attachments:[],busy:false,status:'ready',...trainingState.preferences,...settings};
 // Practising a set needs a set: a new conversation without one is a plain conversation.
 if(blank.mode==='examset'&&!blank.exam_set)blank.mode='chat';
 return blank;
}
function trainingModeLabel(id){return (trainingState.index?.modes||trainingModes).find(mode=>mode.id===id)?.label||id||'Faglig samtale'}
function trainingSourcePages(source){
 const pages=source.pages||source.source_pages||source.printed_page||'';
 const label=Array.isArray(pages)?pages.join(', '):String(pages);
 return label?(/^(?:side|sider|pdf)/i.test(label)?label:(label.includes(',')||/[-–]/.test(label)?'Sider ':'Side ')+label):'';
}
function trainingSourceTitle(source){
 const title=String(source.display_title||source.title||source.book_title||source.book||'Kilde');
 // Canonical book task labels stay internal; use the verified page for display.
 const indexed=source.exercise_number||source.source_kind==='opgave'||source.kind==='task'||/^.+\s+\d+\s+(?:Spørgsmål til teksten|Oversæt til \w+|Frie opgaver)$/i.test(title);
 return !source.display_title&&indexed&&trainingSourcePages(source)?trainingSourcePages(source)+' – Opgaver':title;
}
function trainingSourceText(source,text){
 // Relabel only the first matching index heading. Quoted text, line endings
 // and all following lines remain byte-for-byte equal to the supplied excerpt.
 const original=String(text||''),section=String(source.section_title||'').trim(),pages=source.source_pages||source.pages||source.printed_page;
 const verifiedPages=Array.isArray(pages)?pages.length>0&&pages.every(page=>/^[1-9]\d*$/.test(String(page))):/^[1-9]\d*(?:\s*[,–—-]\s*[1-9]\d*)*$/.test(String(pages||''));
 const number=section.match(/^(\d+(?:\.\d+)*)(?:[.):])?\s+(.+)$/);
 if(!verifiedPages||!number||!['opgave','case','task','exercise'].includes(source.source_kind||source.kind))return original;
 const pieces=original.split(/(\r?\n)/),index=pieces.findIndex((part,index)=>index%2===0&&part.trim());if(index<0)return original;
 const raw=pieces[index],heading=raw.trim();if(heading===section)return original;
 const literal=value=>value.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
 const match=new RegExp('^(?:.+?\\s+)?'+literal(number[1])+'(?:\\s*[.):–—-]\\s*|\\s+)'+literal(number[2])+'$');
 if(!match.test(heading))return original;
 pieces[index]=raw.match(/^[ \t]*/)[0]+section+raw.match(/[ \t]*$/)[0];return pieces.join('');
}
function trainingMarkup(text){
 const lines=withoutSourceCodes(text).split('\n'),out=[];let code=null,quote=[];
 // Quoted lines in a row are one quote, also across blank lines; an empty quoted line adds nothing.
 const endQuote=()=>{if(quote.length)out.push('<blockquote>'+quote.map(line=>'<p>'+line+'</p>').join('')+'</blockquote>');quote=[]};
 const inline=value=>esc(value).replace(/`([^`\n]+)`/g,'<code>$1</code>').replace(/\*\*([^*\n]+)\*\*/g,'<strong>$1</strong>').replace(/(?<!\*)\*([^*\n]+)\*(?!\*)/g,'<em>$1</em>');
 const cells=line=>line.trim().replace(/^\||\|$/g,'').split(/(?<!\\)\|/).map(cell=>cell.trim().replace(/\\\|/g,'|'));
 for(let i=0;i<lines.length;i++){
  const line=lines[i];
  if(/^\s*>\s?/.test(line)&&!code){const body=line.replace(/^\s*>\s?/,'');if(body.trim())quote.push(inline(body.replace(/^\s*[-*]\s+/,'• ')));continue}
  if(line.trim())endQuote();
  if(/^\s*```/.test(line)){if(code){out.push('<pre><code>'+esc(code.join('\n'))+'</code></pre>');code=null}else code=[];continue}
  if(code){code.push(line);continue}
  const header=cells(line),separator=i+1<lines.length?cells(lines[i+1]):[];
  if(line.includes('|')&&header.length>1&&separator.length===header.length&&separator.every(cell=>/^:?-{3,}:?$/.test(cell))){
   const rows=[];let end=i+2;while(end<lines.length&&lines[end].includes('|')&&cells(lines[end]).length===header.length){rows.push(cells(lines[end]));end++}
   out.push(`<div class="training-table-scroll"><table><thead><tr>${header.map(cell=>`<th scope="col">${inline(cell)}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map(cell=>`<td>${inline(cell)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`);i=end-1;continue;
  }
  const heading=line.match(/^#{1,4}\s+(.+)/),list=line.match(/^\s*(?:[-*]|(\d+)[.)])\s+(.+)/);
  if(heading)out.push('<h3>'+inline(heading[1])+'</h3>');
  else if(list)out.push(`<p class="training-list-line"><span>${list[1]?esc(list[1])+'.':'•'}</span><span class="training-list-text">${inline(list[2])}</span></p>`);
  else if(line.trim())out.push('<p>'+inline(line)+'</p>');
 }
 endQuote();if(code)out.push('<pre><code>'+esc(code.join('\n'))+'</code></pre>');return out.join('');
}
function trainingSourcesHtml(message){
 const sources=Array.isArray(message.sources)?message.sources:[];if(!sources.length)return '';
 return `<details class="training-sources"><summary>${trainingHubIcon('book')}<span>${sources.length===1?'1 kilde':sources.length+' kilder'}</span>${trainingHubIcon('chevron')}</summary><div class="training-source-list">${sources.map(source=>{
  const title=trainingSourceTitle(source),book=source.book_title||source.book||'',pages=trainingSourcePages(source),token=source.source_token||source.id;
  return `<article><button type="button" data-training-source="${esc(token||'')}" data-training-source-message="${esc(message.id)}" ${!token?'disabled':''} aria-label="Åbn kilde: ${esc(title)}"><span class="training-source-title"><strong>${esc(title)}</strong>${book||pages?`<small>${esc([book,pages].filter(Boolean).join(' · '))}</small>`:''}</span>${''}</button>${source.excerpt||source.text?`<p>${esc(trainingSourceText(source,String(source.excerpt||source.text).slice(0,700)))}</p>`:''}</article>`;
 }).join('')}</div></details>`;
}
// A question the student answers by picking one of some fixed choices shows them as buttons under the reply, and
// pressing one sends it ("b) Katten"), like an exercise in a language app. The tutor names the choices in the reply's
// own options. A reply saved before that (or from a tutor that wrote its choices into the text anyway) is read for a
// lettered list a), b), c) … under a word that says it is a choice; sub-tasks a), b) the student writes answers to are not.
const TRAINING_OPTION_LETTERS='abcdefgh';
// The lettered list a), b), c) … in a reply's text: its items, and the text without it. null when there is none.
function trainingLetteredList(text){
 const lines=String(text).split('\n'),found=[],alphabet='abcdefghijklmnopqrstuvwxyz';
 for(let index=0;index<lines.length;index++){
  const match=lines[index].match(/^\s*(?:[-*]\s+)?\**([a-z])[).]\**\s+(.+?)\s*$/i);
  if(!match){if(found.length&&lines[index].trim())break;continue}
  if(match[1].toLowerCase()!==alphabet[found.length]){if(found.length)break;continue}
  found.push({index,text:match[2].replace(/^\*\*(.+)\*\*$/,'$1')});
 }
 if(found.length<2)return null;
 const used=new Set(found.map(item=>item.index));
 // A heading over the list ("Svarmuligheder:") says by itself that it is a choice, and goes with the list.
 let heading=found[0].index-1;while(heading>=0&&!lines[heading].trim())heading--;
 const label=heading>=0&&/^\s*\**\s*(?:svarmuligheder|valgmuligheder|muligheder|options|choices)\s*:?\s*\**\s*:?\s*$/i.test(lines[heading]);
 const without=gone=>lines.filter((line,index)=>!gone.has(index)).join('\n').replace(/\n{3,}/g,'\n\n').trim();
 return {items:found.map(item=>item.text),label,rest:without(used),shown:without(label?new Set([...used,heading]):used)};
}
function trainingReplyChoices(message,{fromText=!!message?.choiceState?.fromText}={}){
 const text=String(message?.content||message?.text||'');
 if(message?.role!=='assistant')return {text,options:[]};
 const given=Array.isArray(message.options)?message.options.filter(option=>typeof option==='string'&&option.trim()):[];
 const list=given.length>=2||fromText?trainingLetteredList(text):null;
 if(given.length>=2){
  // A tutor that wrote its choices into the text as well: they are shown once, as the buttons.
  const plain=value=>String(value).replace(/\*\*/g,'').trim().toLowerCase();
  const twice=!!list&&list.items.length===given.length&&list.items.every((item,index)=>plain(item)===plain(given[index]));
  return {text:twice?list.shown:text,options:given.slice(0,8)};
 }
 // The text is only read for a list on the question that waits for its answer; an older reply stands as it was
 // written. More than eight is a list to read, not a row of buttons.
 if(!list||list.items.length>8)return {text,options:[]};
 // The word that says "pick one": the heading over the list, or a question that names the letters or asks to choose.
 if(!list.label&&!/\(\s*a\s*[-–]\s*[b-h]\s*\)|svarmulighed|hvad vælger du|vælg (?:det|den|én|en|et)\b|multiple.?choice|which (?:one|option)|choose (?:one|the)/i.test(list.rest))return {text,options:[]};
 return {text:list.shown,options:list.items};
}
function trainingOptionAnswer(options,index){return TRAINING_OPTION_LETTERS[index]+') '+options[index]}
function trainingCanWriteChoice(prompt){
 const text=String(prompt||'').replace(/[*#]/g,'').trim();
 if(/_{2,}|\[\s*\]/.test(text))return true;
 if(!text||/følgende|nedenstående|ovenstående|hvilke[nt]? (?:er|passer) (?:det |den )?(?:rigtig|korrekt|bedst)|hvad er (?:det )?(?:rigtigt|korrekt)\s*\?|which is (?:right|correct)|cuál (?:de|es la correcta)|af (?:disse|dem)|which (?:of |one|sentence|option)|hvilke[nt]? (?:sætning|udsagn|mulighed|påstand|form|ord) (?:er|passer)|vælg (?:en|én) af|rækkefølge|sæt kryds|(?:a|1)\s*[-–]\s*(?:d|c|b|3|4)\b/i.test(text))return false;
 if(/^(?:vælg|markér|sæt ring|find|choose|select|elige)\b/i.test(text))return /[.:\n]\s*\S+/.test(text);
 return text.includes('?')||/^(?:oversæt|skriv|bøj|angiv|udregn|beregn|translate|write|conjugate|traduce|escribe)\s/i.test(text);
}
function trainingTypedChoice(id){
 const active=trainingState.active,message=active?.messages?.at(-1),text=trainingExerciseDraft(id).text.trim();
 if(!trainingState.hideOptions||!text||active?.busy||String(message?.id)!==id)return;
 const {options,text:prompt}=trainingReplyChoices(message,{fromText:true});
 if(!options.length||!trainingCanWriteChoice(prompt))return;
 const index=options.findIndex(option=>option.trim().normalize()===text.normalize());
 trainingSend(text,index<0?null:{message_id:id,kind:'choice',values:index});
}
// The hidden choices' words in their base form (22.12.2026, asked for): "Infinitiv: ser" over the field, and the student
// bends it. They come from base_forms.py, which reads the choices but never knows the right one, and are kept by the task and its
// words, so an exercise asked again in another order has them at once. The field can be written in meanwhile; without
// AI, or when there is nothing to bend, nothing is shown.
const trainingBases={entries:new Map(),waiting:[],queue:Promise.resolve()};
function trainingBaseTask(kind,text,words){
 const clean=value=>String(value||'').replace(/[*#]/g,'').replace(/\s+/g,' ').trim(),language=trainingLanguage(trainingState.active?.subject);
 const task={kind,text:clean(text).slice(-700),words:[...new Set((words||[]).map(clean).filter(Boolean))].sort()};
 if(!trainingState.hideOptions||!language||!/_{2,}/.test(task.text)||!task.words.length||task.words.length>14||task.words.some(word=>word.length>80||word.split(' ').length>5))return null;
 return {...task,id:trainingSolvedId([kind,language.lang,task.text,...task.words])};
}
function trainingBaseInner(id){
 const entry=trainingBases.entries.get(id),lang=trainingLanguage(trainingState.active?.subject)?.lang||'';
 if(entry?.status==='queued'){const dots=typeof thinkDots==='function'?thinkDots(trainingState.active?.model||''):'';return `<span class="tr-translate-dots">${dots}</span><span>Finder ordet …</span>`}
 if(entry?.status!=='done'||!entry.words.length)return '';
 return `<span>${entry.verb?'Infinitiv':'Grundform'}</span>${entry.words.map(word=>`<strong lang="${esc(lang)}">${esc(word)}</strong>`).join('')}`;
}
function trainingBaseHtml(kind,text,words){
 const task=trainingBaseTask(kind,text,words);if(!task)return '';
 trainingBaseAsk(task);const inner=trainingBaseInner(task.id);
 return `<p class="tr-base" data-training-base="${task.id}" data-no-word-help${inner?'':' hidden'}>${inner}</p>`;
}
// The parts of a set's task are drawn together, and asked for a few at a time: the first ones are there soon.
function trainingBaseAsk(task){
 const kept=trainingBases.entries.get(task.id);
 if(kept&&!(kept.status==='error'&&Date.now()-kept.at>60000)||!trainingOnline())return;
 trainingBases.entries.set(task.id,{status:'queued'});trainingBases.waiting.push(task);
 if(trainingBases.waiting.length===1)Promise.resolve().then(()=>{
  const tasks=trainingBases.waiting.splice(0);
  for(let at=0;at<tasks.length;at+=5)trainingBaseFetch(tasks.slice(at,at+5));
 });
}
function trainingBaseFetch(tasks){
 const active=trainingState.active;
 trainingBases.queue=trainingBases.queue.catch(()=>{}).then(async()=>{
  const state=trainingTranslateState();let job=null;
  try{
   job=await api('training-translate',{action:'bases',client_id:state.client,session_id:active?.id||'',subject:active?.subject||'',tasks:tasks.map(({kind,text,words})=>({kind,text,words}))},30000);
   job=await trainingAwaitWords(job,state);
  }catch{job=null}
  tasks.forEach((task,index)=>{
   const found=job?.status==='done'?job.bases?.[index]:null;
   // Stopped (another conversation opened): asked for again when the exercise is drawn again.
   if(job?.status==='stopped')trainingBases.entries.delete(task.id);
   else trainingBases.entries.set(task.id,Array.isArray(found?.words)?{status:'done',words:found.words.map(String),verb:found.verb===true}:{status:'error',at:Date.now()});
   trainingBasePaint(task.id);
  });
  trainingTrim(trainingBases.entries,300);
 });
}
// Only the word's own line is drawn again: what is being written under it stays.
function trainingBasePaint(id){
 if(typeof document==='undefined')return;
 const inner=trainingBaseInner(id);
 for(const box of document.querySelectorAll(`[data-training-base="${id}"]`)){box.innerHTML=inner;box.hidden=!inner}
}
// open: the question still waits for its answer. chosen: the choice the student sent, once it is answered.
function trainingOptionsHtml(message,options){
 if(trainingState.hideOptions&&trainingCanWriteChoice(trainingReplyChoices(message).text)){
  const id=String(message.id||''),draft=trainingExerciseDraft(id),chosen=message.choiceState?.chosen;
  if(!message.choiceState?.open)return Number.isInteger(chosen)?`<p class="tr-written-choice">${esc(options[chosen])}</p>`:'';
  return `<div class="training-exercise tr-recall" data-training-exercise="${esc(id)}">${trainingBaseHtml('choice',trainingReplyChoices(message).text,options)}<input type="text" data-training-recall="${esc(id)}" aria-label="Dit svar" placeholder="Skriv dit svar…" value="${esc(draft.text)}" autocomplete="off" autocorrect="off" spellcheck="false" maxlength="6000" data-no-word-help><button type="button" class="training-exercise-send" data-training-recall-send ${draft.text.trim()?'':'disabled'}>Tjek svar</button></div>`;
 }
 // A choice in the subject's language can be pointed at, word by word, like the exercise's own words (trainingHoverText).
 const words=trainingHoverWords(message),optionHtml=text=>words&&trainingPlainItem(text)?trainingHoverText(text,words):trainingMarkup(text).replace(/^<p>|<\/p>$/g,'');
 const state=message.choiceState||{},open=!!state.open,judged=index=>state.chosen===index&&state.verdict?(state.verdict==='correct'?' is-right':' is-wrong'):'';
 return `<div class="training-options${open?'':' is-answered'}" role="group" aria-label="Svarmuligheder">${options.map((option,index)=>`<button type="button" class="training-option${state.chosen===index?' is-chosen':''}${state.wrong===index?' is-wrong':''}${judged(index)}" data-training-option="${index}" data-training-option-message="${esc(message.id||'')}" ${open&&state.wrong!==index?'':'disabled'}${state.chosen===index?' aria-pressed="true"':''}><span class="training-option-letter" aria-hidden="true">${TRAINING_OPTION_LETTERS[index]}</span><span class="training-option-text">${optionHtml(option)}</span></button>`).join('')}</div>`;
}
// A task the student works in under the reply instead of reading it as text (the tutor names it in the reply's own
// exercise): "match" is two columns paired by pressing, "write" is a box to write the answer in.
const TRAINING_PAIR_LETTERS='abcdefghijklmnopqrstuvwxyz';
// What the student has paired or written so far, by message. It is kept beside the messages: painting a reply again must not lose it.
const trainingExerciseDrafts=new Map();
function trainingExerciseDraft(id){let draft=trainingExerciseDrafts.get(id);if(!draft){const kept=trainingKeptAnswers()[id];draft={pairs:{},picked:0,text:String(kept?.text||''),order:null,blanks:{...kept?.blanks},focus:'',marked:false};trainingExerciseDrafts.set(id,draft)}return draft}
// What is written in an exercise, and not sent yet, is kept as the chat field's draft is (22.12.2026): the page loaded again
// or the app started again does not take it. Only the newest ones.
function trainingKeptAnswers(){const kept=trainingStored('answers',{});return kept&&typeof kept==='object'&&!Array.isArray(kept)?kept:{}}
function trainingKeepAnswer(id){
 const draft=trainingExerciseDraft(id),blanks=Object.fromEntries(Object.entries(draft.blanks).filter(([,value])=>value)),{[id]:_,...kept}=trainingKeptAnswers();
 if(draft.text||Object.keys(blanks).length)kept[id]={text:draft.text,blanks};
 trainingStore('answers',Object.fromEntries(Object.entries(kept).slice(-20)));
}
function trainingPairLetter(index){return TRAINING_PAIR_LETTERS[index]||String(index+1)}
// Two columns a tutor wrote into its text anyway ("1. hogar … a. casi …" under a task that says to connect them):
// the columns, and the text without them. null when the text is not such a task.
function trainingTextColumns(text){
 const lines=String(text).split('\n'),numbered=[];
 for(let index=0;index<lines.length;index++){
  const match=lines[index].match(/^\s*(?:[-*]\s+)?\**(\d{1,2})[.)]\**\s+(.+?)\s*$/);
  if(!match){if(numbered.length&&lines[index].trim())break;continue}
  if(Number(match[1])!==numbered.length+1){if(numbered.length)break;continue}
  numbered.push({index,text:match[2].replace(/^\*\*(.+)\*\*$/,'$1')});
 }
 if(numbered.length<2)return null;
 const after=numbered.at(-1).index+1,lettered=trainingLetteredList(lines.slice(after).join('\n'));
 if(!lettered||lettered.items.length<numbered.length||lettered.items.length>18||numbered.length>14)return null;
 const head=lines.slice(0,numbered[0].index).join('\n');
 if(!/forbind|match|sæt\b.{0,40}\bsammen|\bpar\b|kombin[eé]r|synonym|empareja|relaciona|connect|pair/i.test(head))return null;
 // The headings over the two lists ("Ord fra tekst:", "Synonymer:") and a last line on how to write the answer go with them.
 const kept=lines.slice(0,numbered[0].index);while(kept.length&&!kept.at(-1).trim())kept.pop();
 if(kept.length&&/:\s*\**\s*$/.test(kept.at(-1))&&kept.length>1)kept.pop();
 const rest=lettered.rest.split('\n').filter(line=>line.trim()&&!/:\s*\**\s*$/.test(line)&&!/^\s*skriv dit svar\b/i.test(line));
 return {left:numbered.map(item=>item.text),right:lettered.items,text:[...kept,'',...rest].join('\n').replace(/\n{3,}/g,'\n\n').trim()};
}
// What to do, without the exercise itself (24.12.2026, asked for: the sentences stood both in the task's text and in the
// fields to fill in). The tutor is told not to write them twice, but now and then does. Taken out are the sentences with
// blanks, on lines of their own or after the instruction, the word bank under them, and points that stand as a list.
// null when nothing stands twice. A sentence without its blank is not the exercise (an explanation may quote it).
function trainingTextAlone(text,exercise){
 const whole=String(text||'').replace(/\\_/g,'_'),plain=line=>line.replace(/[*`\\]/g,'').replace(/_{2,}/g,'___').replace(/\s+/g,' ').trim().toLowerCase(),bare=line=>plain(line.replace(/^\s*(?:>\s*)?(?:[-*•]\s+)?(?:\*\*)?(?:(?:\d{1,2}[.)]|[a-z]\))(?:\*\*)?\s+)?(?=\S)/i,''));
 const items=new Set([...exercise.left,...(exercise.right||[])].map(plain)),fill=exercise.kind==='fill',lines=whole.split('\n');
 const listed=lines.map(line=>!!line.trim()&&(items.has(bare(line))||items.has(plain(line))));
 let kept=lines,out=false;
 if(fill?listed.some((is,index)=>is&&/_{2,}/.test(lines[index])):listed.filter(Boolean).length>1){
  out=true;
  // An exercise asked again for its wrong sentences: the others of the list go with them.
  kept=lines.filter((line,index)=>!listed[index]&&!(fill&&/_{2,}/.test(line)&&/^\s*\**\d{1,2}[.)]/.test(line)));
 }
 let rest=kept.join('\n');
 if(fill)for(const sentence of exercise.left){
  const words=sentence.replace(/_{2,}/g,' ___ ').trim().split(/\s+/).map(word=>word==='___'?'[*`]*_{2,}[*`]*':word.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'));
  const shorter=rest.replace(new RegExp('(^|[\\s:])["“«*]*'+words.join('\\s*')+'["”»*]*(?=\\s|$)','iu'),'$1');
  if(shorter!==rest){rest=shorter;out=true}
 }
 if(!out)return null;
 if(fill&&exercise.right?.length)rest=rest.replace(/^.*\bord(?:ene)? at vælge imellem\b.*$/gim,'');
 // The line that led to them ("Udfyld hullet: …") ends as a sentence, and one that was only their heading goes.
 rest=rest.split('\n').map(line=>line.trimEnd()).join('\n').replace(/\n{3,}/g,'\n\n').trim()
  .replace(/(^|[.!?]\s+|\n)(?:\*\*)?(?:sætning(?:en|erne)?|tekst(?:en)?|opgave(?:n)?|øvelse(?:n)?)(?:\*\*)?:(?:\*\*)?(?=\s*(?:\n|$))/gi,'$1').trim();
 return rest.replace(/\s*:(\**)$/,'.$1');
}
// fromText: the reply is the last word in the conversation, so its text may be read for a task the tutor did not name.
function trainingReplyExercise(message,{fromText=!!message?.exerciseState?.fromText}={}){
 if(message?.role!=='assistant'||message.incomplete||message.streaming)return null;
 const exercise=message.exercise;
 if(!exercise||typeof exercise!=='object'){
  if(!fromText||Array.isArray(message.options)&&message.options.length>=2)return null;
  const columns=trainingTextColumns(message.content||message.text||'');
  return columns?{kind:'match',...columns}:null;
 }
 if(exercise.kind==='write')return {kind:'write'};
 const texts=list=>Array.isArray(list)?list.filter(item=>typeof item==='string'&&item.trim()):[];
 const left=texts(exercise.left),right=texts(exercise.right),ints=list=>Array.isArray(list)&&list.every(Number.isInteger)?list:null;
 // An exercise asked again for its wrong parts: their numbers from the first time, and where each part stood then.
 const numbers=ints(exercise.numbers)?.length===left.length?exercise.numbers:null,from=ints(exercise.blanks_from||exercise.items_from);
 const alone=['match','order','fill'].includes(exercise.kind)&&left.length?trainingTextAlone(message.content||message.text,{kind:exercise.kind,left,right}):null;
 const extra={...(numbers?{numbers}:{}),...(from?{from}:{}),...(alone===null?{}:{text:alone})};
 if(exercise.kind==='match')return left.length>=(numbers?1:2)&&right.length>=left.length?{kind:'match',left,right,...extra}:null;
 if(exercise.kind==='order')return left.length>=2?{kind:'order',left,...(alone===null?{}:{text:alone})}:null;
 if(exercise.kind==='fill')return left.length&&left.every(text=>/_{2,}/.test(text))?{kind:'fill',left,right,...extra}:null;
 return null;
}
// The order the student has put the points in: places in the list the tutor gave.
function trainingOrderNow(exercise,draft){
 if(!Array.isArray(draft.order)||draft.order.length!==exercise.left.length)draft.order=exercise.left.map((text,index)=>index);
 return draft.order;
}
// The number a sentence or a pair has on the page: its own, or the one it had the first time.
function trainingNumber(exercise,index){return Array.isArray(exercise?.numbers)&&Number.isInteger(exercise.numbers[index])?exercise.numbers[index]:index+1}
// A sentence's parts around its blanks, and every blank of the task by its key "sentence:blank".
function trainingFillParts(text){return String(text).split(/_{2,}/)}
function trainingFillKeys(exercise){return exercise.left.flatMap((text,sentence)=>trainingFillParts(text).slice(1).map((part,blank)=>sentence+':'+blank))}
function trainingFillAnswer(exercise,blanks){
 return exercise.left.map((text,sentence)=>{const parts=trainingFillParts(text);return `${trainingNumber(exercise,sentence)}. `+parts.map((part,blank)=>part+(blank<parts.length-1?String(blanks[sentence+':'+blank]||'').trim():'')).join('')}).join('\n');
}
// A bank of Spanish verbs to be bent (22.12.2026): "es" uses the card "ser", and "me siento" the card "sentirse". A form
// is a stem and an ending. The stems are made by the rules (puede, pide, tengo, conozco, busqué), and those no rule
// gives stand here: BENT_ENDS for a verb and those made from it (tener, mantener), BENT_WHOLE for the short ones, form
// by form. A form bent wrongly (poden) counts too: the card is used, and whether it is right is for "Tjek svar".
const TRAINING_BENT_ENDS={tener:'tuv tendr',hacer:'hic hiz hag har hech',poner:'pus pondr puest',venir:'vendr',decir:'dig dij dir dich',traer:'traj',ducir:'duj',querer:'quis querr',poder:'podr',saber:'sup sabr sep',caber:'quep cup cabr',
 salir:'saldr',valer:'valdr',volver:'vuelt',scribir:'scrit',abrir:'abiert',cubrir:'cubiert',morir:'muert',romper:'rot'};
const TRAINING_BENT_WHOLE={ser:'soy eres es somos sois son era eras eramos erais eran fui fuiste fue fuimos fuisteis fueron sere seras sera seremos sereis seran seria serias seriamos seriais serian sea seas seamos seais sean sido siendo',
 estar:'estoy estas esta estamos estais estan estaba estabas estabamos estabais estaban estuve estuviste estuvo estuvimos estuvisteis estuvieron estare estaras estara estaremos estareis estaran estaria estarias estariamos estariais estarian este estes estemos esteis esten estado estando',
 ir:'voy vas va vamos vais van iba ibas ibamos ibais iban fui fuiste fue fuimos fuisteis fueron ire iras ira iremos ireis iran iria irias iriamos iriais irian vaya vayas vayamos vayais vayan ido yendo',
 haber:'he has ha hemos habeis han hay habia habias habiamos habiais habian hube hubiste hubo hubimos hubisteis hubieron habre habras habra habremos habreis habran habria habrias habriamos habriais habrian haya hayas hayamos hayais hayan habido habiendo',
 dar:'doy das da damos dais dan daba dabas dabamos dabais daban di diste dio dimos disteis dieron dare daras dara daremos dareis daran daria darias dariamos dariais darian de des demos deis den dado dando',
 ver:'veo ves ve vemos veis ven veia veias veiamos veiais veian vi viste vio vimos visteis vieron vere veras vera veremos vereis veran veria verias veriamos veriais verian vea veas veamos veais vean visto viendo'};
const TRAINING_BENT_ENDINGS='o as a amos ais an es e emos eis en imos is i aste asteis aron iste io isteis ieron eron aba abas abamos abais aban ia ias iamos iais ian ara aras aramos arais aran iera ieras ieramos ierais ieran ado ada ados adas ido ida idos idas ando iendo endo'.split(' ');
const TRAINING_BENT_BEFORE=new Set(('me te se nos os a '+TRAINING_BENT_WHOLE.haber+' '+TRAINING_BENT_WHOLE.estar+' '+TRAINING_BENT_WHOLE.ir).split(' '));
const trainingBentKept=new Map();
// Small letters without accents: a forgotten accent is still the same verb. ñ is a letter of its own.
function trainingBentPlain(text){return String(text||'').normalize('NFD').replace(/[\u0301\u0308]/g,'').normalize('NFC').toLowerCase().replace(/\s+/g,' ').trim()}
// Every form of a Spanish infinitive, or null when the word is none.
function trainingBentForms(word){
 const verb=trainingBentPlain(word).replace(/se$/,'');if(trainingBentKept.has(verb))return trainingBentKept.get(verb);
 let forms=null;
 if(TRAINING_BENT_WHOLE[verb])forms=new Set([verb,...TRAINING_BENT_WHOLE[verb].split(' ')]);
 else if(/^(?:o|[a-zñ]{2,})[aei]r$/.test(verb)){
  const stem=verb.slice(0,-2),stems=new Set([stem]);
  for(const [from,to] of [['e','ie'],['e','i'],['o','ue'],['o','u'],['u','ue']])if(new RegExp(from+'[^aeiou]+$').test(stem))stems.add(stem.replace(new RegExp(from+'([^aeiou]+)$'),to+'$1'));
  for(const one of [...stems])for(const [from,to] of [[/c$/,'qu'],[/c$/,'z'],[/([aeiou])c$/,'$1zc'],[/z$/,'c'],[/g$/,'gu'],[/g$/,'j'],[/gu$/,'g'],[/([ln])$/,'$1g'],[/([aeou])$/,'$1y'],[/([ao])$/,'$1ig']])if(from.test(one))stems.add(one.replace(from,to));
  for(const [end,odd] of Object.entries(TRAINING_BENT_ENDS))if(verb.endsWith(end))for(const one of odd.split(' '))stems.add(verb.slice(0,-end.length)+one);
  stems.add(verb);forms=new Set([verb]);for(const one of stems)for(const ending of TRAINING_BENT_ENDINGS)forms.add(one+ending);
 }
 trainingBentKept.set(verb,forms);return forms;
}
// Whether what stands in a blank is a form of the bank's word: "es", "me siento", "ha dicho".
function trainingIsBent(word,value,bend=typeof trainingWordsRow==='function'&&trainingWordsRow()){
 if(bend&&typeof trainingWordIsBent==='function'&&trainingWordIsBent(word,value))return true;
 const forms=trainingBentForms(word);if(!forms)return false;
 const said=trainingBentPlain(value).split(' '),last=said.pop();
 return forms.has(last)&&said.every(one=>TRAINING_BENT_BEFORE.has(one));
}
// How far a word is from another: letters changed, left out, put in or swapped with the next. Over most it is Infinity.
function trainingLettersApart(one,other,most){
 if(Math.abs(one.length-other.length)>most)return Infinity;
 let older=[],last=Array.from({length:other.length+1},(item,at)=>at);
 for(let i=1;i<=one.length;i++){
  const row=[i];let least=i;
  for(let j=1;j<=other.length;j++){
   row[j]=Math.min(last[j]+1,row[j-1]+1,last[j-1]+(one[i-1]===other[j-1]?0:1));
   if(i>1&&j>1&&one[i-1]===other[j-2]&&one[i-2]===other[j-1])row[j]=Math.min(row[j],older[j-2]+1);
   least=Math.min(least,row[j]);
  }
  if(least>most)return Infinity;
  older=last;last=row;
 }
 return last[other.length]<=most?last[other.length]:Infinity;
}
// A form that is not to be found ("valienten", "se leventa") is still that card's word, bent or spelled wrongly (24.12.2026):
// how far it is from the nearest form. One letter in a short word, two in a long one. Verbs always; other words only
// where the bank is to be bent, for elsewhere its words are the answers themselves.
function trainingBentNear(word,value,bend){
 const forms=trainingBentForms(word)||(bend&&typeof trainingWordForms==='function'?trainingWordForms(word):null),said=trainingBentPlain(value).split(' ').pop();
 if(!forms||said.length<3)return Infinity;
 let best=Infinity;
 for(const form of forms){const size=Math.min(said.length,form.length),far=size<3?0:size<7?1:2;best=Math.min(best,trainingLettersApart(said,form,Math.min(far,best)));if(!best)break}
 return best;
}
// Which blank uses each card of a bank: the place in values, or -1. Each card goes in one blank: when a word stands in n
// blanks, the first n cards with it are used (the app gives a word the solution needs twice two cards). The same word
// comes first, then a bent one; a form two verbs share (fui) takes the card that lets the other blanks have theirs.
function trainingBankOwners(words,values,bend=typeof trainingWordsRow==='function'&&trainingWordsRow()){
 const same=text=>String(text||'').trim().toLowerCase(),owners=words.map(()=>-1),rest=[];
 values.forEach((value,at)=>{if(!same(value))return;const card=words.findIndex((word,index)=>owners[index]<0&&same(word)===same(value));if(card<0)rest.push(at);else owners[card]=at});
 const fixed=owners.map(owner=>owner>=0);
 const place=(at,tried)=>words.some((word,card)=>{
  if(fixed[card]||tried.has(card)||!trainingIsBent(word,values[at],bend))return false;
  tried.add(card);if(owners[card]>=0&&!place(owners[card],tried))return false;
  owners[card]=at;return true;
 });
 for(const at of rest)place(at,new Set());
 // What is no form of any card takes the free one it looks most like; one that looks as much like two takes none.
 const near=[];
 for(const at of rest){
  if(owners.includes(at)||words.some(word=>trainingIsBent(word,values[at],bend)))continue;
  const found=words.map((word,card)=>({at,card,far:owners[card]<0?trainingBentNear(word,values[at],bend):Infinity})).filter(item=>item.far<Infinity).sort((a,b)=>a.far-b.far);
  if(found.length&&!(found[1]?.far===found[0].far&&same(words[found[1].card])!==same(words[found[0].card])))near.push(found);
 }
 for(const found of near.sort((a,b)=>a[0].far-b[0].far)){const free=found.find(item=>owners[item.card]<0);if(free)owners[free.card]=free.at}
 return owners;
}
// A used card is not pressed in again.
function trainingFillUsed(exercise,draft){return trainingBankOwners(exercise.right,trainingFillKeys(exercise).map(key=>draft.blanks[key])).map(owner=>owner>=0)}
// What stands under a task with blanks: how far the student is, which words are used, and whether it can be sent.
function trainingFillSync(box,exercise,draft){
 const keys=trainingFillKeys(exercise),filled=keys.filter(key=>String(draft.blanks[key]||'').trim()).length,used=trainingFillUsed(exercise,draft);
 const status=box.querySelector?.('.training-exercise-status'),send=box.querySelector?.('[data-training-fill-send]');
 if(status)status.textContent=`${filled} af ${keys.length} udfyldt`;if(send)send.disabled=filled<keys.length;
 for(const chip of box.querySelectorAll?.('[data-training-bank]')||[]){const on=!!used[Number(chip.dataset.trainingBank)];chip.classList?.toggle('is-used',on);chip.setAttribute?.('aria-disabled',String(on))}
}
// The values of an answer pressed into an exercise go beside its text: the app checks them against the exercise's
// solution at once (training_quick.py), so a right answer needs no AI turn and shows at once.
function trainingAnswerValues(id,exercise,draft){
 if(exercise.kind==='fill')return {message_id:id,kind:'fill',values:trainingFillKeys(exercise).map(key=>String(draft.blanks[key]||'').trim())};
 if(exercise.kind==='match')return {message_id:id,kind:'match',values:exercise.left.map((text,index)=>draft.pairs[index])};
 if(exercise.kind==='order')return {message_id:id,kind:'order',values:[...trainingOrderNow(exercise,draft)]};
 return null;
}
// An answer as the page shows it in the exercise afterwards, from the values that were sent.
function trainingAnsweredDraft(exercise,values){
 const view={pairs:{},picked:null,text:'',order:null,blanks:{},focus:'',marked:false,wrong:new Set()};
 if(!Array.isArray(values))return view;
 if(exercise.kind==='fill')trainingFillKeys(exercise).forEach((key,index)=>{view.blanks[key]=String(values[index]??'')});
 if(exercise.kind==='match')values.forEach((right,left)=>{if(Number.isInteger(right))view.pairs[left]=right});
 if(exercise.kind==='order'&&values.length===exercise.left.length)view.order=[...values];
 return view;
}
// The same exercise asked again after a wrong answer: what was right goes back in; what the student wrote wrong is
// taken out (30 Nov 2026: the student writes it again in an empty field), and the field stays marked until it is filled.
// A field that is not known to be right (a typed form the tutor judged) counts as wrong here.
function trainingPrefillValues(exercise,draft,previous){
 if(!previous||draft.prefilled)return;draft.prefilled=true;
 // An answer to the whole exercise, put into the parts asked again (from says where each stood).
 let values=Array.isArray(previous.values)?previous.values:[],marks=Array.isArray(previous.marks)?previous.marks:[];
 const count=exercise.kind==='fill'?trainingFillKeys(exercise).length:exercise.left.length;
 if(values.length!==count&&Array.isArray(exercise.from)){values=exercise.from.map(index=>values[index]);marks=exercise.from.map(index=>marks[index]??null)}
 const view=trainingAnsweredDraft(exercise,values),written=draft.blanks;
 Object.assign(draft,{blanks:view.blanks,pairs:view.pairs,...(view.order?{order:view.order}:{})});
 const keys=exercise.kind==='fill'?trainingFillKeys(exercise):null;
 const key=index=>keys?keys[index]:index;
 draft.wrong=new Set(marks.map((right,index)=>right===false?key(index):null).filter(item=>item!==null&&item!==undefined));
 draft.right=new Set(marks.map((right,index)=>right===true?key(index):null).filter(item=>item!==null&&item!==undefined));
 if(exercise.kind==='fill')keys.forEach((field,index)=>{
  const words=value=>String(value||'').trim().replace(/\s+/g,' '),said=words(draft.blanks[field]),since=words(written[field]);if(marks[index]!==true)draft.blanks[field]='';
  // What was written since that answer stands, unmarked: the page was loaded anew before it was sent (trainingKeepAnswer).
  if(since&&since!==said){draft.blanks[field]=written[field];draft.wrong.delete(field);draft.right.delete(field)}
 });
 if(exercise.kind==='match')exercise.left.forEach((item,index)=>{if(marks[index]!==true)delete draft.pairs[index]});
 if(exercise.kind==='match'){const next=exercise.left.findIndex((item,index)=>!(index in draft.pairs));draft.picked=next<0?null:next}
}
// The pairs as the message the student sends: "1. hogar → f) casa", one line a pair.
function trainingPairAnswer(exercise,pairs){return exercise.left.map((text,index)=>`${trainingNumber(exercise,index)}. ${text} → ${trainingPairLetter(pairs[index])}) ${exercise.right[pairs[index]]}`).join('\n')}
// A correction of a text the student wrote (the reply's review): what was good, what was wrong and where, and how far
// the practice of the errors has come, one error at a time. The page draws it, so right and wrong stand apart.
const TRAINING_REVIEW_STAGES=['review','practice','test','done'];
function trainingReview(message){
 const review=message?.role==='assistant'?message.review:null;
 if(!review||typeof review!=='object'||!TRAINING_REVIEW_STAGES.includes(review.stage))return null;
 const texts=list=>Array.isArray(list)?list.filter(item=>typeof item==='string'&&item.trim()):[];
 const errors=(Array.isArray(review.errors)?review.errors:[]).filter(error=>error&&typeof error==='object').map(error=>({rule:String(error.rule||'Fejl'),why:String(error.why||''),
  places:(Array.isArray(error.places)?error.places:[]).filter(place=>place&&typeof place==='object'&&(place.wrong||place.right)).map(place=>({wrong:String(place.wrong||''),right:String(place.right||'')}))}));
 // pieces: the sentences the test goes through, one at a time (focus is the one asked), kept on the reply by the app.
 return {stage:review.stage,focus:Number.isInteger(review.focus)?review.focus:0,strengths:texts(review.strengths),errors,...(review.stage==='test'?{pieces:texts(review.pieces)}:{})};
}
// For every reply: its own correction (with the text the student wrote just before it), and the correction that was
// going on when it was written (the text and errors of the latest review that is not done).
function trainingCorrections(messages){
 const found=new Map();let current=null,said='';
 for(const message of Array.isArray(messages)?messages:[]){
  if(message?.role==='user'){said=String(message.own_text||message.content||message.text||'');continue}
  if(message?.role!=='assistant')continue;
  const review=trainingReview(message);
  if(review?.stage==='review')current=review.errors.length?{text:said,errors:review.errors}:null;
  found.set(String(message.id||''),{review,correction:current,text:review?.stage==='review'?said:''});
  if(review?.stage==='done')current=null;
 }
 return found;
}
// The student's own text that "Indsæt min tekst" puts in a box to write in: in the test only the sentence asked, as
// the student wrote it and without marks (the first try is without help); else the whole text with its errors.
function trainingOwnFor(found){
 const review=found?.review,piece=review?.stage==='test'&&review.pieces?.length&&review.focus>=1?review.pieces[review.focus-1]:'';
 return piece?{text:piece,errors:[],piece:true}:found?.correction||null;
}
function trainingOwnText(id){return trainingOwnFor(trainingCorrections(trainingState.active?.messages).get(String(id||'')))}
// Where the wrong words of a correction stand in a text: [{start,end,error,place}] in order, never overlapping. A place
// is looked for as the student wrote it, as whole words; then without regard to capitals; then with any spacing.
// Words that are no longer there (the student has put them right) are simply not marked.
// A mark is set only where the app knows it belongs (6.12.2026: in an exam task with the same answer under several
// statements, "a) Kun sandt for billede 1" was marked under the first statement, which was right, while the correction
// was about the third). Words that stand more often than the correction names them go where the block around them (an
// answer with its question, a paragraph) shares more words with their error's rule and explanation than any other
// block does, two at least; a place that cannot be told among blocks is not marked in the text (it is still in the list). Words that
// stand no more often than they are named are all wrong, and words within one block are taken first to last, as before.
// lectio_core/training/training.py (_error_spans) finds them the same way.
function trainingErrorMarks(text,errors){
 const value=String(text||''),taken=[],literal=part=>part.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'),list=Array.isArray(errors)?errors:[];
 const words=part=>new Set(String(part||'').normalize('NFC').toLowerCase().match(/[\p{L}\p{N}]{4,}/gu)||[]);
 // The blocks of the text: the parts between blank lines.
 const blocks=[];let from=0;for(const gap of value.matchAll(/\n[ \t]*\n\s*/g)){blocks.push([from,gap.index]);from=gap.index+gap[0].length}blocks.push([from,value.length]);
 const near=start=>{const block=blocks.find(([begin,end])=>start>=begin&&start<end)||[0,value.length];return words(value.slice(block[0],block[1]))};
 // Where words stand and are not marked yet: as written, else without regard to capitals, else with any spacing.
 const spotsOf=wrong=>{
  const exact=literal(wrong),spaced=wrong.split(/\s+/).map(literal).join('\\s+');
  for(const [source,flags] of [[exact,'gu'],[exact,'giu'],[spaced,'giu']]){
   let pattern;try{pattern=new RegExp('(?<![\\p{L}\\p{N}])'+source+'(?![\\p{L}\\p{N}])',flags)}catch{continue}
   const spots=[...value.matchAll(pattern)].filter(match=>match[0].length).map(match=>({start:match.index,end:match.index+match[0].length})).filter(spot=>!taken.some(mark=>spot.start<mark.end&&spot.end>mark.start));
   if(spots.length)return spots;
  }
  return [];
 };
 const places=[];
 list.forEach((error,index)=>(error?.places||[]).forEach((place,at)=>{
  const wrong=String(place?.wrong||'').normalize('NFC').trim().replace(/^(?:\*\*|\*|__|_|`|«|»|"|“|”|„|'|‘|’)+|(?:\*\*|\*|__|_|`|«|»|"|“|”|„|'|‘|’)+$/g,'').trim();
  if(wrong)places.push({error:index,place:at,wrong,key:wrong.toLowerCase().split(/\s+/).join(' '),said:words([error.rule,error.why,place.right].join(' '))});
 }));
 for(const key of new Set(places.map(item=>item.key))){
  const group=places.filter(item=>item.key===key),own=words(group[0].wrong);let spots=spotsOf(group[0].wrong);
  const mark=(item,spot)=>{taken.push({start:spot.start,end:spot.end,error:item.error,place:item.place});spots=spots.filter(other=>other!==spot)};
  const left=[];
  // Two shared words at least: one word of the explanation can belong to another question with the same answer.
  for(const item of group){
   const scores=spots.map(spot=>[...near(spot.start)].filter(word=>!own.has(word)&&item.said.has(word)).length),best=Math.max(0,...scores);
   if(best>=2&&scores.filter(score=>score===best).length===1)mark(item,spots[scores.indexOf(best)]);else left.push(item);
  }
  // The rest in the text's order when every spot left is wrong, or when they stand in one block (one paragraph the
  // student wrote in one go: the first of the same words, as always). Spread over blocks, a guess could fall on a
  // right answer, so those places are not marked.
  const rest=[...spots],blockOf=spot=>blocks.findIndex(([begin,end])=>spot.start>=begin&&spot.start<end);
  if(rest.length<=left.length||rest.every(spot=>blockOf(spot)===blockOf(rest[0])))left.forEach((item,order)=>{if(rest[order])mark(item,rest[order])});
 }
 return taken.sort((a,b)=>a.start-b.start);
}
function trainingInlineMarkup(text){return esc(withoutSourceCodes(String(text||''))).replace(/\*\*([^*\n]+)\*\*/g,'<strong>$1</strong>').replace(/(?<!\*)\*([^*\n]+)\*(?!\*)/g,'<em>$1</em>').replace(/\n+/g,'<br>')}
// A tip stands under its mark, inside the box it belongs to; where there is no room under the mark in the
// conversation's visible part, it stands over it.
function trainingPlaceTip(tip,rect,outer){
 if(!tip?.style||!rect||!outer)return;
 const width=tip.offsetWidth||300,height=tip.offsetHeight||90,view=trainingState.root?.querySelector?.('#trainingScroll')?.getBoundingClientRect?.();
 const bottom=view?view.bottom-28:Infinity,top=view?view.top:-Infinity,under=rect.bottom+6+height<=bottom||rect.top-6-height<top;
 tip.style.top=Math.round(under?rect.bottom-outer.top+6:rect.top-outer.top-height-6)+'px';
 tip.style.left=Math.round(Math.max(0,Math.min(rect.left-outer.left,outer.width-width)))+'px';
}
// A mark in the student's text in a review: its tip is placed when the mouse or the keyboard comes to it.
function trainingReviewTip(mark,x,y){
 const box=mark?.closest?.('.tr-review-text'),tip=mark?.querySelector?.('.tr-tip');if(!box||!tip||!box.getBoundingClientRect)return;
 const rects=[...(mark.getClientRects?.()||[])],rect=Number.isFinite(x)&&rects.find(r=>x>=r.left&&x<=r.right&&y>=r.top&&y<=r.bottom)||rects[0];
 trainingPlaceTip(tip,rect,box.getBoundingClientRect());
}
function trainingMarkedText(text,marks,mark){
 const value=String(text||'');let html='',at=0;
 marks.forEach((range,order)=>{html+=esc(value.slice(at,range.start))+mark(range,esc(value.slice(range.start,range.end)),order);at=range.end});
 return html+esc(value.slice(at));
}
const TRAINING_CHECKS={correct:{label:'Rigtigt',icon:'check'},partial:{label:'Delvist rigtigt',icon:'half'},wrong:{label:'Ikke rigtigt',icon:'close'}};
// A card the student passed by with "Spring over" says so at its foot.
const TRAINING_RESULTS={...TRAINING_CHECKS,skipped:{label:'Sprunget over',icon:'arrow'}};
// How the answer to the exercise before stood: a clear mark at the top of the reply.
function trainingCheckHtml(message){const check=TRAINING_CHECKS[message?.check];return check?`<p class="tr-check is-${esc(message.check)}">${trainingHubIcon(check.icon)}<span>${check.label}</span></p>`:''}
// What the page draws of a reply's correction. state: {stage, focus, strengths, errors, text} for a review (text is
// the student's own text), {stage, focus, rules} while the errors are practised and tested, {stage, strengths} when done.
function trainingReviewState(found){
 const review=found?.review;if(!review)return null;
 if(review.stage==='review')return {stage:'review',focus:review.focus,strengths:review.strengths,errors:review.errors,text:found.text||''};
 if(review.stage==='done')return {stage:'done',strengths:review.strengths};
 return {stage:review.stage,focus:review.focus,rules:(found.correction?.errors||[]).map(error=>error.rule),...(review.pieces?.length?{pieces:review.pieces}:{})};
}
function trainingReviewSteps(rules,focus,stage){
 if(!rules.length)return '';
 return `<span class="tr-step-dots" aria-hidden="true">${rules.map((rule,index)=>`<i class="${stage==='test'||index+1<focus?'is-done':index+1===focus?'is-now':''}"></i>`).join('')}</span>`;
}
// The corrections whose other errors are folded out, by the corrected text: painting the reply again keeps them open.
const trainingReviewRest=new Set();
function trainingReviewRestKey(state){const text=String(state?.text||'');let hash=0;for(const char of text)hash=(hash*31+char.codePointAt(0))>>>0;return text.length+':'+hash}
if(typeof document!=='undefined'&&document.addEventListener)document.addEventListener('toggle',event=>{const key=event.target?.dataset?.trReviewRest;if(key===undefined)return;if(event.target.open)trainingReviewRest.add(key);else trainingReviewRest.delete(key)},true);
function trainingReviewHtml(state){
 if(!state||!TRAINING_REVIEW_STAGES.includes(state.stage))return '';
 const icon=trainingHubIcon,inline=text=>trainingMarkup(text).replace(/^<p>|<\/p>$/g,'');
 const good=list=>list?.length?`<div class="tr-review-good"><h4>${icon('check')}<span>Det gjorde du godt</span></h4><ul>${list.map(item=>`<li>${inline(item)}</li>`).join('')}</ul></div>`:'';
 // The test asks for one of the student's own sentences at a time: which one of how many, and the sentence as written.
 const pieces=state.stage==='test'&&state.pieces?.length&&state.focus>=1&&state.focus<=state.pieces.length?state.pieces:null;
 if(pieces){
  const label=`Sætning ${state.focus} af ${pieces.length}`;
  return `<div class="tr-step is-test" role="group" aria-label="Test, ${esc(label)}"><span class="tr-step-label">Test</span><span class="tr-step-text">${label}</span>${trainingReviewSteps(pieces,state.focus,'practice')}<p class="tr-step-piece"><span class="tr-step-piece-label">Du skrev</span><span class="tr-step-piece-text">${esc(pieces[state.focus-1])}</span></p></div>`;
 }
 if(state.stage==='practice'||state.stage==='test'){
  const rules=state.rules||[],test=state.stage==='test',rule=!test&&rules[state.focus-1];
  const label=test?'Test':rules.length&&state.focus>0&&state.focus<=rules.length?`Fejl ${state.focus} af ${rules.length}`:'Øvelse';
  return `<div class="tr-step${test?' is-test':''}" role="group" aria-label="${esc(label)}"><span class="tr-step-label">${label}</span><span class="tr-step-text">${test?'Skriv teksten igen med det, du har øvet':rule?esc(rule):'Én fejl ad gangen'}</span>${trainingReviewSteps(rules,state.focus,state.stage)}</div>`;
 }
 if(state.stage==='done')return `<section class="tr-review is-done" aria-label="Rettelsen er færdig"><p class="tr-review-clean">${icon('check')}<span>Alle fejl er rettet</span></p>${good(state.strengths)}</section>`;
 const errors=state.errors||[],marks=trainingErrorMarks(state.text,errors);
 const text=state.text&&marks.length?`<div class="tr-review-text"><h4><span>Din tekst</span><small>Hold musen over en markering</small></h4><p class="tr-review-marked">${trainingMarkedText(state.text,marks,(range,inner)=>{
  const error=errors[range.error],place=error.places[range.place];
  return `<mark class="tr-mark" tabindex="0" data-error="${range.error+1}">${inner}<span class="tr-tip" role="tooltip"><strong>${range.error+1}. ${esc(error.rule)}</strong><span class="tr-tip-fix"><del>${esc(place.wrong)}</del><span aria-hidden="true">→</span><ins>${esc(place.right)}</ins></span>${error.why?`<span class="tr-tip-why">${trainingInlineMarkup(error.why)}</span>`:''}</span></mark>`;
 })}</p></div>`:'';
 const list=errors.length?`<div class="tr-review-bad"><h4>${icon('close')}<span>Det skal rettes</span><small>${errors.length===1?'1 fejl':errors.length+' fejl'} · én ad gangen</small></h4>${(()=>{const items=errors.map((error,index)=>{
  const now=index+1===state.focus;
  return `<li class="tr-review-error${now?' is-now':''}"><div class="tr-review-head"><span class="tr-review-no">${index+1}</span><strong>${esc(error.rule)}</strong>${now?'<span class="tr-review-now">Øves nu</span>':''}</div>${error.places.map(place=>`<p class="tr-review-fix">${place.wrong?`<del><span class="sr-only">Du skrev: </span>${esc(place.wrong)}</del>`:'<span class="tr-review-missing">Mangler</span>'}<span class="tr-review-arrow" aria-hidden="true">→</span><ins><span class="sr-only">Rigtigt: </span>${esc(place.right)}</ins></p>`).join('')}${error.why?`<details class="tr-review-why"><summary>Hvorfor?</summary><div class="training-message-copy">${trainingMarkup(error.why)}</div></details>`:''}</li>`;
  });
  // Only the error being practised stands open (the first one before the practice begins); the others lie under an
  // arrow (6.12.2026, asked for: six errors filled the screen). Each keeps its own number.
  const first=state.focus>=1&&state.focus<=items.length?state.focus-1:0,rest=items.filter((item,index)=>index!==first);
  return `<ol>${items[first]}</ol>`+(rest.length?`<details class="tr-review-rest" data-tr-review-rest="${esc(trainingReviewRestKey(state))}"${trainingReviewRest.has(trainingReviewRestKey(state))?' open':''}><summary>${rest.length===1?'Den anden fejl':`De ${rest.length} andre fejl`}</summary><ol>${rest.join('')}</ol></details>`:'');
 })()}</div>`:`<p class="tr-review-clean">${icon('check')}<span>Ingen fejl i teksten</span></p>`;
 return `<section class="tr-review" aria-label="Rettelse af din tekst">${good(state.strengths)}${text}${list}</section>`;
}
// The correction as words, for the copy button.
function trainingReviewPlain(state){
 if(state?.stage!=='review')return '';
 const lines=[];
 if(state.strengths?.length)lines.push('Det gjorde du godt:',...state.strengths.map(item=>'- '+item));
 if(state.errors?.length)lines.push('Det skal rettes:',...state.errors.map((error,index)=>`${index+1}. ${error.rule}: `+error.places.map(place=>place.wrong?place.wrong+' → '+place.right:'mangler: '+place.right).join('; ')));
 return lines.join('\n');
}
// The box a written answer goes in: what is written, the student's own text with its errors marked when it was put in
// with "Indsæt min tekst", and a round arrow that sends it (Enter does too; Shift+Enter is a new line).
function trainingWriteStatus(text,marks,marked){
 const count=trainingWordCount(text);
 if(!marked)return count;
 return count+' · '+(marks.length?(marks.length===1?'1 fejl markeret':marks.length+' fejl markeret'):'ingen markeringer tilbage');
}
function trainingWriteMarksHtml(text,marks){return trainingMarkedText(text,marks,(range,inner,order)=>`<mark data-mark="${order}">${inner}</mark>`)+(String(text).endsWith('\n')?' ':'')}
function trainingWriteSync(box,id){
 const draft=trainingExerciseDraft(id),own=draft.marked?trainingOwnText(id):null,marks=own?trainingErrorMarks(draft.text,own.errors):[];
 const layer=box?.querySelector?.('.training-write-marks');if(layer)layer.innerHTML=own?trainingWriteMarksHtml(draft.text,marks):'';
 const send=box?.querySelector?.('[data-training-write-send]'),count=box?.querySelector?.('[data-training-write-count]'),field=box?.querySelector?.('[data-training-write]');
 if(send)send.disabled=!draft.text.trim();if(count)count.textContent=trainingWriteStatus(draft.text,marks,!!own);
 if(field?.style){trainingGrow(field,{most:420,scroller:trainingState.root?.querySelector?.('#trainingScroll')});if(layer)layer.scrollTop=field.scrollTop}
 return {own,marks};
}
// "Indsæt min tekst": the text the student wrote before goes into the box, with its errors marked (in the test, the
// sentence asked goes in without marks).
function trainingWriteOwn(box,id){
 const own=trainingOwnText(id);if(!own?.text)return;
 const draft=trainingExerciseDraft(id),field=box?.querySelector?.('[data-training-write]'),area=box?.querySelector?.('.training-write-area');
 if(own.errors?.length){
  draft.marked=true;box?.querySelector?.('.training-write-field')?.classList?.add('has-marks');
  if(area&&!area.querySelector('.training-write-marks')&&typeof document!=='undefined'){const layer=document.createElement('div');layer.className='training-write-marks';layer.setAttribute('aria-hidden','true');area.insertBefore(layer,area.firstChild)}
 }
 if(field){
  // Put in as if typed where the browser can: Cmd+Z then takes it out again.
  field.focus?.({preventScroll:true});field.select?.();let typed=false;
  try{typed=!!document.execCommand?.('insertText',false,own.text)}catch{typed=false}
  if(!typed||field.value!==own.text)field.value=own.text;
  field.setSelectionRange?.(0,0);field.scrollTop=0;
 }
 draft.text=own.text;trainingWriteSync(box,id);
}
// A marked error explains itself: under the mouse, or where the writing mark stands. The corrected words are not
// shown here, so writing the text again still tests what was learnt.
function trainingWriteTip(field,{x,y,caret}={}){
 const box=field?.closest?.('[data-training-exercise]'),tip=box?.querySelector?.('.training-write-tip'),area=box?.querySelector?.('.training-write-area');if(!tip||!area)return;
 const id=field.dataset.trainingWrite,draft=trainingExerciseDraft(id),own=draft.marked?trainingOwnText(id):null,marks=own?trainingErrorMarks(draft.text,own.errors):[];
 // Under the mouse first; else where the writing mark stands.
 const nodes=[...(box.querySelectorAll?.('.training-write-marks mark')||[])];let order=-1,rect=null,from='mouse';
 if(Number.isFinite(x))for(const [index,node] of nodes.entries()){rect=[...node.getClientRects()].find(r=>x>=r.left&&x<=r.right&&y>=r.top&&y<=r.bottom)||null;if(rect){order=index;break}}
 if(order<0&&Number.isInteger(caret)){order=marks.findIndex(range=>caret>=range.start&&caret<=range.end);from='caret'}
 if(order<0||!marks[order]){tip.hidden=true;return}
 if(tip.dataset)tip.dataset.from=from;
 rect=rect||nodes[order]?.getClientRects?.()[0]||null;
 const range=marks[order],error=own.errors[range.error],place=error.places[range.place],html=`<strong>${range.error+1}. ${esc(error.rule)}</strong>${place.wrong?`<span class="training-write-tip-said">Du skrev: <em>${esc(place.wrong)}</em></span>`:''}${error.why?`<span>${trainingInlineMarkup(error.why)}</span>`:''}`;
 if(tip._html!==html){tip.innerHTML=html;tip._html=html}
 tip.hidden=false;
 if(rect&&area.getBoundingClientRect)trainingPlaceTip(tip,rect,area.getBoundingClientRect());
}
// A task asked again after a wrong answer (retry): the student's answer goes back into it, once.
function trainingPrefill(exercise,draft,answer){
 if(!exercise||!draft||draft.prefilled||!answer)return;draft.prefilled=true;
 const text=String(answer),lines=text.split('\n').map(line=>line.trim()).filter(Boolean),literal=part=>part.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
 if(exercise.kind==='write'){if(!draft.text)draft.text=text;return}
 if(exercise.kind==='fill'){
  exercise.left.forEach((sentence,row)=>{
   const number=trainingNumber(exercise,row),line=lines.find(item=>item.startsWith(number+'. '));if(!line)return;
   const match=line.slice(String(number).length+2).match(new RegExp('^'+trainingFillParts(sentence).map(part=>literal(part.trim())).join('\\s*(.*?)\\s*')+'$'));
   if(match)match.slice(1).forEach((value,blank)=>{if(!draft.blanks[row+':'+blank])draft.blanks[row+':'+blank]=value.trim()});
  });
  return;
 }
 if(exercise.kind==='match'){
  for(const line of lines){const found=line.match(/^(\d+)\.\s.*?→\s*([a-z])\)/i);if(!found)continue;const left=Array.isArray(exercise.numbers)?exercise.numbers.indexOf(Number(found[1])):Number(found[1])-1,right=TRAINING_PAIR_LETTERS.indexOf(found[2].toLowerCase());if(left>=0&&left<exercise.left.length&&right>=0&&right<exercise.right.length)draft.pairs[left]=right}
  const next=exercise.left.findIndex((item,index)=>!(index in draft.pairs));draft.picked=next<0?null:next;return;
 }
 if(exercise.kind==='order'){const order=[];for(const line of lines){const text=line.replace(/^\d+\.\s*/,''),index=exercise.left.findIndex((item,at)=>item===text&&!order.includes(at));if(index>=0)order.push(index)}if(order.length===exercise.left.length&&new Set(order).size===order.length)draft.order=order}
}
function trainingWordCount(text){const words=String(text).trim().split(/\s+/).filter(Boolean).length;return words===1?'1 ord':words+' ord'}
function trainingExerciseHtml(message,exercise){
 const id=esc(String(message.id||'')),open=!!message.exerciseState?.open,inline=text=>trainingMarkup(text).replace(/^<p>|<\/p>$/g,'');
 // The words in the subject's language can be pointed at (trainingHoverText); a plain item is written word by word.
 const words=trainingHoverWords(message),itemHtml=text=>words&&trainingPlainItem(text)?trainingHoverText(text,words):/^\s*\d+[.)]\s/.test(String(text||''))?trainingInlineMarkup(text):inline(text);
 // ("9. april 1940" is a date, not the ninth point of a list: set as one, it lost its space and the row its place.)
 const help=open?trainingHelpParts(message,exercise):{button:'',box:''};
 // Answered: the exercise shows the answer that was sent, each field right or wrong when the app checked it.
 const answered=!open&&message.exerciseState?.answered,marks=answered&&Array.isArray(answered.marks)?answered.marks:null;
 const draft=answered?trainingAnsweredDraft(exercise,answered.values):trainingExerciseDraft(String(message.id||''));
 if(open&&message.exerciseState?.previousValues)trainingPrefillValues(exercise,draft,message.exerciseState.previousValues);
 if(open&&message.exerciseState?.previous)trainingPrefill(exercise,draft,message.exerciseState.previous);
 // A mark may be unknown (null): a typed form the tutor may have accepted is not painted either way.
 const judged=(index,key=index)=>marks?(marks[index]===true?' is-right':marks[index]===false?' is-wrong':''):open&&draft.wrong?.has(key)?' is-wrong':open&&draft.right?.has(key)?' is-right':'';
 if(exercise.kind==='write'){
  // In Spansk the sentence is checked on its card, as in Billedbeskrivelser (training-desk.js).
  const desk=typeof trainingDeskWriteHtml==='function'?trainingDeskWriteHtml(message,help):null;if(desk!==null)return desk;
  // Once it is sent, the answer stands in the conversation itself. While a correction goes on, the student's own text
  // can be put in to be corrected (own); its errors are marked in a layer under the text.
  if(!open)return '';
  const own=message.exerciseState?.own,marked=!!(draft.marked&&own?.errors?.length),marks=marked?trainingErrorMarks(draft.text,own.errors):[];
  return `<div class="training-exercise training-write" data-training-exercise="${id}"><div class="training-write-field${marked?' has-marks':''}"><div class="training-write-area">${marked?`<div class="training-write-marks" aria-hidden="true">${trainingWriteMarksHtml(draft.text,marks)}</div>`:''}<label class="sr-only" for="trainingWrite-${id}">Dit svar</label><textarea class="training-write-box" id="trainingWrite-${id}" data-training-write="${id}" rows="3" spellcheck="true" enterkeyhint="send" data-no-word-help>${esc(draft.text)}</textarea><div class="training-write-tip" role="tooltip" hidden></div></div><div class="training-write-row">${help.button}${own?`<button type="button" class="training-write-own" data-training-write-own title="${own.piece?'Sæt sætningen, som du skrev den, ind her':'Sæt den tekst, du skrev, ind her med fejlene markeret'}">${trainingHubIcon('pencil')}<span>${own.piece?'Indsæt min sætning':'Indsæt min tekst'}</span></button>`:''}<span class="training-exercise-status" data-training-write-count>${trainingWriteStatus(draft.text,marks,marked)}</span><button type="button" class="training-write-send" data-training-write-send aria-label="Send svar" title="Send (Enter). Ny linje: Shift+Enter" ${draft.text.trim()?'':'disabled'}>${trainingHubIcon('up')}</button></div></div>${help.box}</div>`;
 }
 if(exercise.kind==='order'){
  const order=trainingOrderNow(exercise,draft);
  return `<div class="training-exercise training-order${open?'':' is-answered'}" data-training-exercise="${id}"><ol class="training-order-list">${order.map((item,place)=>`<li class="training-order-item${judged(place)}"><span class="training-pair-mark" aria-hidden="true">${place+1}</span><span class="training-pair-text">${itemHtml(exercise.left[item])}</span>${open?`<button type="button" class="training-order-move" data-training-order-up="${place}" ${place?'':'disabled'} aria-label="Flyt op">${trainingHubIcon('up')}</button><button type="button" class="training-order-move" data-training-order-down="${place}" ${place<order.length-1?'':'disabled'} aria-label="Flyt ned">${trainingHubIcon('down')}</button>`:''}</li>`).join('')}</ol>${open?'':trainingSolvedSlot(message,exercise,trainingSolvedOrder(message,exercise))}${open?`<div class="training-exercise-foot">${help.button}<span class="training-exercise-status">Flyt punkterne med pilene</span><button type="button" class="training-exercise-send" data-training-order-send>Tjek svar</button></div>${help.box}`:''}</div>`;
 }
 if(exercise.kind==='fill'){
  const keys=trainingFillKeys(exercise),filled=keys.filter(key=>String(draft.blanks[key]||'').trim()).length,used=trainingFillUsed(exercise,draft);
  const bank=exercise.right.length&&(!trainingState.hideOptions||typeof trainingWordsRow==='function'&&trainingWordsRow())?`<div class="training-fill-bank" role="group" aria-label="Ord at vælge imellem">${exercise.right.map((word,index)=>`<button type="button" class="training-fill-word${used[index]?' is-used':''}" data-training-bank="${index}" ${open?`aria-disabled="${used[index]}"`:'disabled'}>${words?trainingHoverText(word,words):esc(word)}</button>`).join('')}</div>`:open&&exercise.right.length?trainingBaseHtml('fill',exercise.left.join(' / '),exercise.right):'';
  const solved=open?null:trainingSolvedFill(message,exercise),whyKey=open?'':trainingWhyRowsKey(message,exercise);
  const sentences=exercise.left.map((text,sentence)=>{const parts=trainingFillParts(text);return `<li class="training-fill-sentence"><span class="training-pair-mark" aria-hidden="true">${trainingNumber(exercise,sentence)}</span><span class="training-fill-text">${parts.map((part,blank)=>trainingHoverText(part,words)+(blank<parts.length-1?`<input type="text" class="training-blank${judged(keys.indexOf(sentence+':'+blank),sentence+':'+blank)}" data-training-blank="${sentence}:${blank}" value="${esc(draft.blanks[sentence+':'+blank]||'')}" size="${Math.max(6,String(draft.blanks[sentence+':'+blank]||'').length+1)}" aria-label="Hul ${blank+1} i sætning ${sentence+1}" autocomplete="off" autocapitalize="off" spellcheck="false" ${open?'':'disabled'}>`:'')).join('')}${solved?trainingSolvedSlot(message,exercise,solved[sentence]):''}${whyKey?trainingWhySlot(whyKey,sentence):''}</span></li>`}).join('');
  return `<div class="training-exercise training-fill${open?'':' is-answered'}" data-training-exercise="${id}">${bank}<ol class="training-fill-list">${sentences}</ol>${open?`<div class="training-exercise-foot">${help.button}<span class="training-exercise-status">${filled} af ${keys.length} udfyldt</span><button type="button" class="training-exercise-send" data-training-fill-send ${filled===keys.length?'':'disabled'}>Tjek svar</button></div>${help.box}`:''}</div>`;
 }
 // Pairing: each item on its own row with a box for its answer, and every answer to choose from in one box under them.
 // Press a row (the first one without an answer is chosen already), then an answer; a pair has one colour in both places.
 const owner=new Map(Object.entries(draft.pairs).map(([left,right])=>[right,Number(left)])),done=Object.keys(draft.pairs).length,hue=index=>(index*47+210)%360,whyKey=open?'':trainingWhyRowsKey(message,exercise);
 // Answered right: each sentence's Danish under its beginning, as in a task with blanks (trainingSolvedMatch).
 const solved=open?null:trainingSolvedMatch(message,exercise,trainingLanguage(trainingState.active?.subject));
 const rows=exercise.left.map((text,index)=>{
  const paired=index in draft.pairs,picked=open&&draft.picked===index,answer=paired?exercise.right[draft.pairs[index]]:'';
  const slot=paired?`<span class="training-pair-link">${trainingPairLetter(draft.pairs[index])}</span><span class="training-match-answer">${itemHtml(answer)}</span>`:`<span class="training-match-empty">${picked?'Vælg et svar nedenfor':'Vælg'}</span>`;
  return `<li class="training-match-row${picked?' is-picked':''}${judged(index)}"><span class="training-pair-mark" aria-hidden="true">${trainingNumber(exercise,index)}</span><span class="training-match-word">${itemHtml(text)}${solved?trainingSolvedSlot(message,exercise,solved[index]):''}</span><button type="button" class="training-match-slot${paired?' is-paired':''}${picked?' is-picked':''}" data-training-pair-left="${index}" ${paired?`style="--pair-hue:${hue(index)}"`:''} ${open?'':'disabled'} aria-pressed="${picked}" aria-label="Svar til ${esc(text)}${paired?': '+esc(answer):''}">${slot}</button>${whyKey?trainingWhySlot(whyKey,index):''}</li>`;
 }).join('');
 const bank=open?`<div class="training-match-bank" role="group" aria-label="Svarmuligheder">${exercise.right.map((text,index)=>{
  const used=owner.has(index);
  return `<button type="button" class="training-match-option${used?' is-paired':''}" data-training-pair-right="${index}" ${used?`style="--pair-hue:${hue(owner.get(index))}"`:''}><span class="training-pair-mark" aria-hidden="true">${trainingPairLetter(index)}</span><span>${itemHtml(text)}</span>${used?`<span class="training-pair-link">${trainingNumber(exercise,owner.get(index))}<span class="sr-only"> hører til</span></span>`:''}</button>`;
 }).join('')}</div>`:'';
 const foot=open?`<div class="training-exercise-foot">${help.button}<span class="training-exercise-status">${done} af ${exercise.left.length} forbundet</span><button type="button" class="training-exercise-reset" data-training-pair-reset ${done?'':'disabled'}>Nulstil</button><button type="button" class="training-exercise-send" data-training-pair-send ${done===exercise.left.length?'':'disabled'}>Tjek svar</button></div>${help.box}`:'';
 return `<div class="training-exercise training-match${open?'':' is-answered'}" data-training-exercise="${id}"><ol class="training-match-rows">${rows}</ol>${bank}${foot}</div>`;
}
// An exercise outside Træning (the quick test in Chat, general-chat.js) is drawn and pressed by the same code: its one
// message stands as the open conversation while run goes on. What is open in Træning is untouched.
function trainingGuest(message,run){
 const {active,hideOptions}=trainingState;
 trainingState.active={guest:true,id:'',subject:'',messages:[message]};trainingState.hideOptions=false;
 try{return run()}finally{trainingState.active=active;trainingState.hideOptions=hideOptions}
}
// A press in a task under a reply. The task is redrawn in place: the reply around it stands as it is.
// send: where the answer goes (its text and its values).
function trainingExerciseClick(event,root,send=trainingSend){
 const box=event.target.closest?.('[data-training-exercise]');if(!box||!root.contains(box))return false;
 const id=box.dataset.trainingExercise,active=trainingState.active,message=active?.messages?.find(message=>String(message.id||'')===id),exercise=message&&trainingReplyExercise(message,{fromText:true});
 if(event.target.closest('[data-training-recall-send]')){trainingTypedChoice(id);return true}
 // "Hjælp" opens and closes the help under the exercise; only the help box itself is redrawn.
 const help=event.target.closest?.('[data-training-help],[data-training-help-again]');
 if(help){if(exercise)trainingExerciseHelp(message,exercise,help.matches('[data-training-help-again]'));return true}
 // Only the task that waits for its answer can be worked in.
 if(!exercise||active.messages[active.messages.length-1]!==message||active.busy)return true;
 const draft=trainingExerciseDraft(id),hit=name=>event.target.closest(`[data-training-${name}]`);
 if(exercise.kind==='write'){if(hit('write-send')&&draft.text.trim())send(draft.text.trim());else if(hit('write-own'))trainingWriteOwn(box,id);return true}
 let button;
 if(exercise.kind==='fill'){
  const keys=trainingFillKeys(exercise);
  if(button=hit('blank')){draft.focus=button.dataset.trainingBlank;return true}
  if(hit('fill-send')){if(keys.every(key=>String(draft.blanks[key]||'').trim()))send(trainingFillAnswer(exercise,draft.blanks),trainingAnswerValues(id,exercise,draft));return true}
  if(button=hit('bank')){
   if(trainingFillUsed(exercise,draft)[Number(button.dataset.trainingBank)])return true;
   // A word from the bank goes into the blank the student stands in when it is empty, else into the first empty one.
   const word=String(exercise.right[Number(button.dataset.trainingBank)]||''),empty=key=>!String(draft.blanks[key]||'').trim();
   const key=keys.includes(draft.focus)&&empty(draft.focus)?draft.focus:keys.find(empty);if(!word||!key)return true;
   draft.blanks[key]=word;const field=box.querySelector?.(`[data-training-blank="${key}"]`);if(field){field.value=word;field.size=Math.max(6,word.length+1)}
   // A word in its base form is bent where it stands: the cursor stays with it.
   const bend=typeof trainingWordsRow==='function'&&trainingWordsRow();
   draft.focus=bend?key:keys.find(empty)||'';trainingKeepAnswer(id);trainingFillSync(box,exercise,draft);
   if(draft.focus)box.querySelector?.(`[data-training-blank="${draft.focus}"]`)?.focus?.({preventScroll:true});
  }
  return true;
 }
 if(exercise.kind==='order'){
  const order=trainingOrderNow(exercise,draft),up=hit('order-up'),down=hit('order-down');
  if(hit('order-send')){send(order.map((item,place)=>`${place+1}. ${exercise.left[item]}`).join('\n'),trainingAnswerValues(id,exercise,draft));return true}
  if(!up&&!down)return true;
  const place=Number(up?up.dataset.trainingOrderUp:down.dataset.trainingOrderDown),other=place+(up?-1:1);
  if(!Number.isInteger(place)||other<0||other>=order.length)return true;
  [order[place],order[other]]=[order[other],order[place]];draft.wrong?.clear();draft.right?.clear();
 }
 else if(button=hit('pair-left')){const index=Number(button.dataset.trainingPairLeft);draft.picked=draft.picked===index?null:index}
 else if(button=hit('pair-right')){
  const index=Number(button.dataset.trainingPairRight),taken=Object.keys(draft.pairs).find(left=>draft.pairs[left]===index);
  if(draft.picked===null){
   // With nothing picked, a paired word on the right is let go, and its word on the left is the one to pair again.
   if(taken===undefined)return true;
   delete draft.pairs[taken];draft.picked=Number(taken);
  }else{
   if(taken!==undefined)delete draft.pairs[taken];
   draft.pairs[draft.picked]=index;draft.wrong?.delete(draft.picked);draft.right?.delete(draft.picked);
   // On to the next word that has no partner yet.
   const next=exercise.left.findIndex((text,left)=>!(left in draft.pairs));draft.picked=next<0?null:next;
  }
 }
 // Nulstil empties every row, and the red and green of the last try go with the pairs they marked.
 else if(hit('pair-reset')){draft.pairs={};draft.picked=0;draft.wrong?.clear();draft.right?.clear()}
 else if(hit('pair-send')){if(Object.keys(draft.pairs).length===exercise.left.length)send(trainingPairAnswer(exercise,draft.pairs),trainingAnswerValues(id,exercise,draft));return true}
 else return true;
 const html=trainingExerciseHtml({...message,exerciseState:{open:true,fromText:true}},exercise);
 if(typeof smoothHTML==='function'){const holder=document.createElement('div');holder.innerHTML=html;smoothHTML(box,holder.firstElementChild.innerHTML)}else box.outerHTML=html;
 return true;
}
// Writing in a task's box: the text is kept as it is written, and the button wakes when there is something to send.
function trainingExerciseInput(event){
 if(event.target?.dataset?.trainingRecall){
  const field=event.target;
  trainingExerciseDraft(field.dataset.trainingRecall).text=field.value;trainingKeepAnswer(field.dataset.trainingRecall);
  field.closest('[data-training-exercise]').querySelector('[data-training-recall-send]').disabled=!field.value.trim();
  return;
 }
 const field=event.target;
 if(field?.dataset?.trainingBlank){
  const box=field.closest?.('[data-training-exercise]'),id=box?.dataset?.trainingExercise,active=trainingState.active,message=active?.messages?.find(message=>String(message.id||'')===id),exercise=message&&trainingReplyExercise(message,{fromText:true});
  if(!exercise||exercise.kind!=='fill')return;
  const draft=trainingExerciseDraft(id);draft.blanks[field.dataset.trainingBlank]=field.value;draft.focus=field.dataset.trainingBlank;field.size=Math.max(6,field.value.length+1);trainingKeepAnswer(id);
  if(draft.wrong?.delete(field.dataset.trainingBlank))field.classList?.remove('is-wrong');
  if(draft.right?.delete(field.dataset.trainingBlank))field.classList?.remove('is-right');
  trainingFillSync(box,exercise,draft);return;
 }
 if(!field?.dataset?.trainingWrite)return;
 const draft=trainingExerciseDraft(field.dataset.trainingWrite),box=field.closest?.('[data-training-exercise]');draft.text=field.value;trainingKeepAnswer(field.dataset.trainingWrite);
 if(field.style)trainingGrow(field,{most:420,scroller:trainingState.root?.querySelector?.('#trainingScroll')});
 if(draft.marked&&box){trainingWriteSync(box,field.dataset.trainingWrite);trainingWriteTip(field,{caret:field.selectionStart});return}
 const send=box?.querySelector('[data-training-write-send]'),count=box?.querySelector('[data-training-write-count]');
 if(send)send.disabled=!draft.text.trim();if(count)count.textContent=trainingWordCount(draft.text);
}
// One correction at a time (6.12.2026, asked for): an answer with several wrong parts comes back one part at a time.
// Over the part's field stands which correction it is, the student's own answer to the part with the wrong words
// marked, and right under it why they are wrong: the tutor's explanation of that part, else one made beside the
// conversation (the translator's "miss"), asked for once when the card is first shown. It never holds the answer.
const trainingMisses=new Map();
function trainingStepSaid(said){
 const wrong=text=>`<mark class="tr-step-wrong"><span class="sr-only">Forkert: </span>${esc(text||'(tomt)')}</mark>`;
 if(Array.isArray(said.values)){
  const parts=trainingFillParts(said.text||''),right=Array.isArray(said.right)?said.right:[];
  return parts.map((part,index)=>esc(part)+(index<parts.length-1?right[index]?`<strong>${esc(said.values[index]||'')}</strong>`:wrong(said.values[index]):'')).join('');
 }
 return `${esc(said.text||'')}<span class="tr-step-arrow" aria-hidden="true">→</span>${wrong(said.value)}`;
}
// The line the explanation is asked with: the part with the student's answer in [brackets], as the model reads it.
function trainingStepLine(said){
 if(Array.isArray(said.values)){const parts=trainingFillParts(said.text||'');return parts.map((part,index)=>part+(index<parts.length-1?'['+(said.values[index]||'')+']':'')).join('')}
 return (said.text||'')+' = ['+(said.value||'')+']';
}
function trainingStepWhyHtml(message,steps){
 if(steps.why)return trainingInlineMarkup(steps.why);
 if(!message.local)return '';
 const state=trainingMisses.get(String(message.id||''));
 if(state?.status==='done')return trainingInlineMarkup(state.why);
 if(state?.status==='loading')return `<span class="tr-step-wait" role="status">${typeof thinkDots==='function'?thinkDots(trainingState.active?.model||''):'<span class="tr-thinking-dot"></span>'}<span>Forklarer fejlen …</span></span>`;
 // No explanation to be had (AI away, or it failed): the exercise's own nudge stands instead.
 return message.hint?trainingInlineMarkup(message.hint):'';
}
function trainingStepHtml(message,steps,open){
 const total=Math.max(1,Number(steps.total)||1),at=Math.min(total,Math.max(1,Number(steps.at)||1)),id=esc(String(message.id||''));
 const dots=Array.from({length:total},(item,index)=>`<i class="${index<at-1?'is-done':index===at-1?'is-now':''}"></i>`).join('');
 const why=trainingStepWhyHtml(message,steps);
 if(open&&!steps.why&&message.local&&!trainingMisses.has(String(message.id||''))&&trainingOnline())setTimeout(()=>trainingMissAsk(message),0);
 return `<section class="tr-step" aria-label="Rettelse ${at} af ${total}"><header class="tk-walk-top"><span class="tk-walk-count">Rettelse ${at} af ${total}</span><span class="tk-walk-dots" aria-hidden="true">${dots}</span></header>`
  +`<div class="tk-walk-part is-wrong"><h4>${trainingHubIcon('close')}<span>Du svarede</span></h4><p class="tk-walk-said">${trainingStepSaid(steps.said)}</p><p class="tk-walk-because" data-training-miss="${id}"${why?'':' hidden'}>${why}</p></div></section>`;
}
function trainingPaintMiss(message){
 const html=trainingStepWhyHtml(message,message.steps||{});
 for(const slot of document.querySelectorAll(`[data-training-miss="${String(message.id||'')}"]`)){slot.hidden=!html;slot.innerHTML=html}
}
async function trainingMissAsk(message){
 const active=trainingState.active,id=String(message?.id||''),steps=message?.steps;
 if(!active?.subject||!id||!steps?.said||trainingMisses.has(id))return;
 const state={status:'loading',why:''};trainingMisses.set(id,state);trainingTrim(trainingMisses,80);trainingPaintMiss(message);
 // The exercise's instruction stands on the card the corrections began from (not on a follow-up exercise between
 // them: the app asks the later parts' explanations ahead with the same, 8.12.2026).
 const messages=active.messages||[],here=messages.findIndex(item=>String(item.id||'')===id);
 let task='';for(let index=here-1;index>=0;index--){const item=messages[index];if(item.role==='assistant'&&!item.steps&&!item.repair&&item.exercise){task=String(item.content||item.text||'');break}}
 const translate=trainingTranslateState();
 try{
  let job=await api('training-translate',{action:'miss',client_id:translate.client,session_id:active.id||'',subject:active.subject,task:task.replace(/\s+/g,' ').trim().slice(0,600),lines:[trainingStepLine(steps.said)],right:(message.solution||[]).filter(item=>typeof item==='string').slice(0,6)},30000);
  job=await trainingAwaitWords(job,translate);
  if(job?.status==='done'&&job.why)Object.assign(state,{status:'done',why:String(job.why)});else state.status='error';
 }catch(error){state.status='error'}
 trainingPaintMiss(message);
}
// The way on under the last reply of a set's task is the page's own markup (trainingTaskChatOnward), kept under a Symbol:
// JSON from the server cannot carry a Symbol key, so a message's own field named onward is never drawn.
const TRAINING_ONWARD=Symbol('onward');
function trainingMessageHtml(message){
 if(message.role==='user'&&message.folded)return `${trainingMessageAttachments(message)}<div class="training-user-content is-folded"><p class="tr-folded-line"><strong>${esc(message.folded.title)}</strong><span>${esc(message.folded.line)}</span></p>`
  +`<details class="tr-folded-more"><summary>Vis det, du sendte</summary><div>${esc(message.content||message.text||'')}</div></details></div>`;
 if(message.role==='user')return `${trainingMessageAttachments(message)}<div class="training-user-content">${esc(message.content||message.text||'')}</div>`;
 const choices=message.streaming?{text:String(message.content||message.text||''),options:[]}:trainingReplyChoices(message),exercise=trainingReplyExercise(message),text=exercise?.text??choices.text;
 // An exercise stands as a card of its own: what to do, the fields to work in and its button. The app's own reply to a
 // checked answer (local) has nothing to copy and no sources; a wrong one offers the tutor's explanation.
 const task=!message.streaming&&!message.incomplete&&(!!exercise&&exercise.kind!=='write'||choices.options.length>0);
 const open=!!(message.exerciseState?.open||message.choiceState?.open);
 const why=message.local&&message.check==='wrong'&&open?`<button type="button" class="tr-why" data-training-why>${trainingHubIcon('chat')}<span>Forklar fejlen</span></button>`:'';
 // An exercise that waits can be passed by: the next one comes (in a correction's test, the next sentence). Not on a
 // set's task, which has its own way on.
 const skip=open&&!message.streaming&&!message.incomplete&&(exercise||choices.options.length)&&!trainingState.active?.exam_task?`<button type="button" class="tr-why tr-skip" data-training-skip="${esc(message.id||'')}">${trainingHubIcon('arrow')}<span>Spring over</span></button>`:'';
 // Under a finished answer, on one line: copy it, and the sources it was written from. An exercise card has nothing to copy.
 const tools=message.streaming?'':(text&&!task?`<button type="button" class="training-copy" data-training-copy="${esc(message.id)}" aria-label="Kopiér svar" title="Kopiér">${trainingHubIcon('copy')}${trainingHubIcon('check')}</button>`:'')+trainingSourcesHtml(message)+why+skip;
 // How this card's own answer stood stands on the card itself; the next reply then does not say it again on top.
 // A card answered since says only how that answer stood, at its foot.
 // A correction in a conversation goes through its steps one at a time (training-review-steps.js, 8.12.2026).
 const check=message.streaming||message.checkMoved||task&&message.result?'':trainingCheckHtml(message),review=message.streaming?'':(typeof trainingReviewStepsHtml==='function'&&trainingReviewStepsHtml(message))||trainingReviewHtml(message.reviewState);
 // "Rigtigt" can be pressed to see why the answer is right (3.12.2026); the other verdicts stand as text.
 const right=message.result==='correct'&&!message.streaming&&!message.incomplete?trainingWhyParts(message,exercise,choices):null;
 const result=!TRAINING_RESULTS[message.result]?'':right?`<button type="button" class="tr-result is-correct" data-training-right="${right.key}" aria-expanded="${right.shown}" title="Se, hvorfor svaret er rigtigt">${trainingHubIcon(TRAINING_RESULTS.correct.icon)}<span>${TRAINING_RESULTS.correct.label}</span><small>Hvorfor?</small></button>${right.box}`:`<p class="tr-result is-${esc(message.result)}">${trainingHubIcon(TRAINING_RESULTS[message.result].icon)}<span>${TRAINING_RESULTS[message.result].label}</span></p>`;
 // One correction at a time: the part's own block stands over its field, in place of the text and the tip.
 const steps=task&&exercise&&message.steps&&typeof message.steps==='object'&&message.steps.said?message.steps:null,stepHtml=steps?trainingStepHtml(message,steps,open):'';
 const tip=!steps&&message.local&&message.retry&&message.hint&&open?`<p class="tr-hint"><strong>Tip</strong><span>${trainingInlineMarkup(message.hint)}</span></p>`:'';
 // Made first: the Danish under each sentence of the exercise's own box knows from it that it is on its way.
 const solvedHtml=trainingSolvedHtml(message,exercise,choices);
 const type=exercise?.kind||(choices.options.length?'choice':''),recall=trainingState.hideOptions&&type==='choice'&&trainingCanWriteChoice(choices.text);
 const label=recall?'Skriv dit svar':({choice:'Vælg svar',fill:'Udfyld hullerne',order:'Sæt i rækkefølge',match:'Forbind par',write:'Skriv selv'})[type];
 const keepOptions=trainingState.hideOptions&&(type==='choice'&&!recall||type==='match'||type==='order');
 const heading=open&&label?`<div class="tr-exercise-title">${trainingHubIcon(recall||type==='write'?'write':'practice')}<span>${label}</span>${keepOptions?'<small>Kræver valgmuligheder</small>':''}</div>`:'';
 const desk=typeof trainingDeskShown==='function'&&trainingDeskShown()&&!message.streaming&&!message.incomplete&&!review&&(!!exercise||choices.options.length>0);
 const miss=desk?trainingDeskMissHtml(message,text,choices.options):'';
 const prompt=recall?text.replace(/^\s*(?:\*\*)?vælg (?:det|den) (?:rigtige|korrekte) (?:svar|ord|form|mulighed)[.:!]\*{0,2}\s*(?=\S)/i,''):text;
 if(desk){
  // The task on one side, the work on the other. An error stands over the fields to try again in, with its own explanation.
  const extra=task&&message.repair?`<p class="tr-step-extra">${trainingHubIcon('refresh')}<span><strong>Ekstra øvelse</strong> Samme regel som i rettelsen, i en ny sætning. Du kan springe den over.</span></p>`:'';
  const handy=trainingSourcesHtml(message)+skip,onward=message[TRAINING_ONWARD]||'';
  return trainingDeskCardHtml({cls:'training-assistant-content is-task'+(open?'':' is-done'),miss,message,whole:trainingDeskWholeHtml(message),
   task:`${message.check&&message.check!=='correct'&&!miss&&open?check:''}<div class="tr-exercise-title"><span>${label||({choice:'Vælg svar',fill:'Udfyld hullerne',order:'Sæt i rækkefølge',match:'Forbind par',write:'Skriv selv'})[type]}</span>${keepOptions&&open?'<small>Kræver valgmuligheder</small>':''}</div>${extra}<div class="training-message-copy" data-training-words-message="${esc(message.id||'')}">${trainingCopyHtml(trainingDeskTask(message,prompt),message)}</div>`,
   work:`${miss?'':tip}${exercise?trainingExerciseHtml(message,exercise):trainingOptionsHtml(message,choices.options)}${result}${message.result==='skipped'?trainingDeskSkipped(message):''}${solvedHtml}${handy?`<div class="tr-message-tools">${handy}</div>`:''}${onward}`});
 }
 return `<div class="training-assistant-content${task?' is-task':''}${task&&!open?' is-done':''}">${check}${review}${heading}${stepHtml}${task&&message.repair?`<p class="tr-step-extra">${trainingHubIcon('refresh')}<span><strong>Ekstra øvelse</strong> Samme regel som i rettelsen, i en ny sætning. Du kan springe den over.</span></p>`:''}${steps&&(steps.why||message.local)?'':`<div class="training-message-copy"${task?` data-training-words-message="${esc(message.id||'')}"`:''}>${task?trainingCopyHtml(prompt,message):trainingMarkup(text)}</div>`}${tip}${exercise?trainingExerciseHtml(message,exercise):choices.options.length&&!message.incomplete?trainingOptionsHtml(message,choices.options):''}${result}${solvedHtml}${message.incomplete?'<small class="training-incomplete">Afbrudt svar</small>':''}${tools?`<div class="tr-message-tools">${tools}</div>`:''}${message[TRAINING_ONWARD]&&!message.streaming?message[TRAINING_ONWARD]:''}</div>`;
}
// An exercise in a language subject answered right ends with its sentences in Danish (2.12.2026): each sentence in the
// language as the student completed it, and its Danish right under it, to compare the two. Only sentences of three
// words or more: a pairing task's single words are vocabulary, not sentences. The Danish is made by the conversation's
// quick model (the translator's "sentences") once, and kept by the sentences, so the card painted again has it at once.
// It is made by itself only for the card just answered; an earlier card's when its button is pressed (a long
// conversation opened again would otherwise ask the model once for every card answered right), and so when AI is away.
const trainingSolved={entries:new Map(),queue:Promise.resolve()};
function trainingSolvedPlain(line){return String(line||'').replace(/^\s*(?:[-*•]|\d+[.)])\s+/,'').replace(/\*\*([^*]+)\*\*/g,'$1').replace(/(?<!\*)\*([^*]+)\*(?!\*)/g,'$1').replace(/^>\s*/,'').replace(/\s+/g,' ').trim()}
// A line that is Danish and not the language: æ, ø or å, or more Danish small words than the language's own. "de", "en",
// "han", "der", "at", "her" and "men" are Spanish, German and English words too, so one of them never makes a sentence
// Danish (3.12.2026: "Mis amigos son de Madrid." was left out, and only one sentence of an exercise got its Danish).
function trainingSolvedCount(line,language){
 const written=String(line||'').match(/[\p{L}\p{M}]+/gu)||[],words=written.map(word=>word.toLowerCase()),small=TRAINING_SMALL_WORDS[language?.lang];
 // clear: the language's small words that are not Danish words as well (the English "I" is one when written large).
 const clear=small?written.filter(word=>small.has(word.toLowerCase())&&(!TRAINING_SHARED_WORDS.has(word.toLowerCase())||language.lang==='en'&&word==='I')).length:0;
 return {words:words.length,listed:!!small,own:small?words.filter(word=>small.has(word)).length:0,clear,danish:words.filter(word=>TRAINING_DANISH_WORDS.has(word)&&!small?.has(word)).length};
}
function trainingSolvedDanish(line,language){
 if(/[æøå]/i.test(String(line||'')))return true;
 if(language?.lang==='es'&&/[ñ¿¡]/i.test(String(line||'')))return false;
 const count=trainingSolvedCount(line,language);
 return count.listed?count.danish>count.own&&(count.danish>=2||count.words<=2):count.danish*2>count.words;
}
// A sentence in the language, among a reply's own lines (the instruction there is Danish): it must show its language.
function trainingSolvedForeign(line,language){
 const count=trainingSolvedCount(line,language);
 // More Danish words than the language's own: Danish with a few words of the language in it ("Brug tener som i Tengo veinte años.").
 if(count.words<3||/[æøå]/i.test(String(line||''))||count.danish>count.own)return false;
 if(language?.lang==='es'&&/[ñ¿¡]/i.test(String(line||'')))return true;
 // Small words that are Danish too ("en", "i", "for") do not show the language alone: "En formel forretningsmail" is
 // Danish (4.12.2026: a Danish choice stood under "På dansk" with itself as its Danish). Then a word must show it.
 const pattern=TRAINING_WORD_SIGNS[language?.lang];
 if(!count.clear&&!(String(line||'').match(/[\p{L}\p{M}]+/gu)||[]).some(word=>pattern?.test(word)))return false;
 return count.own>0&&count.own>count.danish;
}
// A reply's line as whole sentences: cut only where a sentence ends and a new one begins, never at a colon or a
// semicolon inside it ("Cuando era niño, jugaba al fútbol: me gustaba mucho." is one sentence). Danish words in front
// of a colon ("Det er helt rigtigt: Yo he comprado un regalo.") are left out.
function trainingSolvedSentences(line,language){
 const sentences=[];
 for(const piece of String(line||'').split(/(?<=[.!?…]["»”]?)\s+(?=["«“¿¡]?\p{Lu})/u)){
  const last=sentences[sentences.length-1];
  if(last!==undefined&&last.split(/\s+/).length<=2&&/(?:^|\s)\p{L}{1,3}\.$/u.test(last))sentences[sentences.length-1]=last+' '+piece;else sentences.push(piece);
 }
 return sentences.map(sentence=>{
  const cut=sentence.indexOf(':'),head=cut>0?sentence.slice(0,cut):'';
  return (head&&trainingDanishLine(head)&&!trainingSolvedForeign(head,language)&&!/_{2,}/.test(head)?sentence.slice(cut+1):sentence).trim();
 }).filter(sentence=>/_{2,}/.test(sentence)?!trainingSolvedDanish(sentence,language):trainingSolvedForeign(sentence,language));
}
// Each sentence of a task with blanks as it was completed, in the task's order; null when a blank has no answer.
function trainingSolvedFill(message,exercise,shown=value=>value){
 // Every blank filled: with the answer pressed in, else (an answer typed and judged by the tutor) with the exercise's
 // own solution; without either the card has no sentences to show, never one with its blanks left out.
 const keys=trainingFillKeys(exercise),full=values=>Array.isArray(values)&&values.length===keys.length&&values.every(value=>typeof value==='string'&&value.trim());
 const values=full(message.exerciseState?.answered?.values)?message.exerciseState.answered.values:full(message.solution)?message.solution:null;if(!values)return null;
 const blanks=Object.fromEntries(keys.map((key,index)=>[key,values[index].trim()]));
 return exercise.left.map((text,sentence)=>{const parts=trainingFillParts(text);return trainingSolvedPlain(parts.map((part,blank)=>part+(blank<parts.length-1?shown(blanks[sentence+':'+blank]):'')).join(''))});
}
// The sentence of an ordering task, only in the order the student pressed: the tutor's own order is the scrambled one.
function trainingSolvedOrder(message,exercise){
 const values=message.exerciseState?.answered?.values;
 if(!Array.isArray(values)||values.length!==exercise.left.length||new Set(values).size!==values.length||!values.every(index=>Number.isInteger(index)&&index>=0&&index<exercise.left.length))return '';
 return trainingSolvedPlain(values.map(index=>trainingSolvedPlain(exercise.left[index])).join(' ').replace(/\s+([,.;:!?])/g,'$1'));
}
// A pairing task of sentence halves: each beginning with the ending the student paired with it is a whole sentence
// (5.12.2026: "Compramos fruta" + "en el mercado." had no Danish, while a task with blanks had its sentences in Danish).
// Only when they are halves: no beginning ends a sentence and every ending does, and neither column is Danish; a pairing
// of words or of words and their Danish has no sentences.
function trainingSolvedMatch(message,exercise,language){
 const values=message.exerciseState?.answered?.values,left=(exercise.left||[]).map(trainingSolvedPlain),right=(exercise.right||[]).map(trainingSolvedPlain);
 if(!left.length||!Array.isArray(values)||values.length!==left.length||!values.every(index=>Number.isInteger(index)&&index>=0&&index<right.length))return null;
 const ends=line=>/[.!?…]["'»”)]*$/.test(line);
 if(left.some(ends)||!values.every(index=>ends(right[index]))||[...left,...values.map(index=>right[index])].some(line=>trainingSolvedDanish(line,language)))return null;
 return left.map((begin,index)=>trainingSolvedPlain(begin+' '+right[values[index]]));
}
function trainingSolvedLines(message,exercise,choices){
 const language=trainingLanguage(trainingState.active?.subject);if(!language||message?.role!=='assistant'||message.result!=='correct')return [];
 const words=line=>(line.match(/[\p{L}\p{M}]+/gu)||[]).length;
 // The exercise's own sentences are in the language: every one of them is taken, also a short one ("Tengo hambre.").
 const own=line=>!!line&&!/_{2,}/.test(line)&&words(line)>=2&&!trainingSolvedDanish(line,language);
 let lines=[];
 if(exercise?.kind==='fill')lines=(trainingSolvedFill(message,exercise)||[]).filter(own);
 else if(exercise?.kind==='order')lines=[trainingSolvedOrder(message,exercise)].filter(own);
 else if(exercise?.kind==='match')lines=(trainingSolvedMatch(message,exercise,language)||[]).filter(line=>own(line)&&words(line)>=3);
 else if(!exercise&&choices?.options?.length){
  // A question: its own sentences in the language, whole, the blanks filled with the choice made ("fui / cené" fills
  // two); a choice that is itself a sentence.
  const chosen=message.choiceState?.chosen,answer=Number.isInteger(chosen)?trainingSolvedPlain(choices.options[chosen]):'';
  const found=String(choices.text||'').split('\n').flatMap(line=>trainingSolvedSentences(trainingSolvedPlain(line),language));
  const fill=line=>{
   const blanks=(line.match(/_{2,}/g)||[]).length;if(!answer||!blanks)return line;
   const parts=blanks===1?[answer]:answer.split(/\s*(?:\/|,|;|…|\.{3})\s*/).filter(Boolean);if(parts.length!==blanks)return line;
   let at=0;return line.replace(/_{2,}/g,()=>parts[at++]);
  };
  lines=found.map(fill);
  if(answer&&!found.some(line=>/_{2,}/.test(line))&&trainingSolvedForeign(answer,language))lines.push(answer);
  lines=lines.map(trainingSolvedPlain).filter(line=>!/_{2,}/.test(line)&&words(line)>=3);
 }
 return [...new Set(lines)].slice(0,TRAINING_TASK_LINES);
}
// A line that came back as itself was Danish already: it has no Danish to show.
function trainingSolvedSame(a,b){const bare=value=>String(value||'').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,'');return bare(a)===bare(b)}
function trainingSolvedSentencesOf(job,lines){return job.sentences.map((item,index)=>({foreign:item?.foreign??lines[index]??'',danish:trainingSolvedSame(item?.danish,item?.foreign??lines[index])?'':String(item?.danish||'')}))}
function trainingSolvedId(lines){let hash=5381;for(const char of JSON.stringify(lines))hash=(hash*33+char.charCodeAt(0))>>>0;return 's'+hash.toString(36)}
// In a task with blanks and in an ordering task the Danish stands inside the exercise's own box, right under each
// sentence (3.12.2026, asked for by the student); the part after the card then holds only the button or what went wrong.
function trainingSolvedInline(exercise){return exercise?.kind==='fill'||exercise?.kind==='order'||exercise?.kind==='match'}
function trainingSolvedHtml(message,exercise,choices){
 if(message.streaming||message.incomplete)return '';
 const lines=trainingSolvedLines(message,exercise,choices);if(!lines.length)return '';
 const id=trainingSolvedId(lines);if(!trainingSolved.entries.has(id))trainingSolved.entries.set(id,{status:'idle',lines});
 if(trainingSolvedRecent(message))trainingSolvedFetch(lines);
 const inline=trainingSolvedInline(exercise),inner=trainingSolvedInner(lines,inline);
 return `<section class="tr-solved${trainingSolved.entries.get(id)?.status==='idle'?' is-idle':''}${inline?' is-inline':''}" data-training-solved="${id}"${inline?' data-solved-inline="1"':''} aria-label="Sætningerne på dansk"${!inner?' hidden':''}>${inner}</section>`;
}
// The Danish of one sentence, under it in the exercise's box: line is the sentence as completed.
function trainingSolvedSlotInner(id,index){
 const entry=trainingSolved.entries.get(id);
 if(entry?.status==='done')return esc(entry.sentences?.[index]?.danish||'');
 if(entry?.status!=='queued')return '';
 const dots=typeof thinkDots==='function'?thinkDots(trainingState.active?.model||''):'<span class="tr-thinking-dot"></span>';
 return `<span class="tr-translate-dots">${dots}</span><span>Oversætter …</span>`;
}
function trainingSolvedSlot(message,exercise,line){
 if(!line||message.streaming||message.incomplete)return '';
 const lines=trainingSolvedLines(message,exercise,null),index=lines.indexOf(line);if(index<0)return '';
 const id=trainingSolvedId(lines),inner=trainingSolvedSlotInner(id,index);
 return `<span class="tr-solved-under${trainingSolved.entries.get(id)?.status==='queued'?' is-waiting':''}" lang="da" data-training-solved-slot="${id}" data-solved-line="${index}"${inner?'':' hidden'}>${inner}</span>`;
}
// The card just answered: among the conversation's last few messages (the card, the answer, the next card).
function trainingSolvedRecent(message){const messages=trainingState.active?.messages||[],at=messages.findIndex(item=>String(item.id||'')===String(message.id||''));return at>=0&&at>=messages.length-4}
function trainingSolvedInner(lines,inline=false){
 const lang=trainingLanguage(trainingState.active?.subject)?.lang||'',entry=trainingSolved.entries.get(trainingSolvedId(lines)),head='<p class="tr-solved-head">På dansk</p>';
 const row=(foreign,danish)=>`<li><p class="tr-solved-foreign" lang="${esc(lang)}">${esc(foreign)}</p>${danish}</li>`;
 if(!entry||entry.status==='idle')return `<button type="button" class="tr-word-again tr-solved-show" data-training-solved-again="${trainingSolvedId(lines)}">${trainingHubIcon('translate')}<span>Vis på dansk</span></button>`;
 if(inline)return entry.status==='error'?`<p class="tr-solved-error">${esc(entry.error||'Sætningerne kunne ikke oversættes.')}</p><button type="button" class="tr-word-again" data-training-solved-again="${trainingSolvedId(lines)}">${trainingHubIcon('refresh')}<span>Prøv igen</span></button>`:'';
 if(entry?.status==='done'){
  // Only the sentences that got their Danish; none (the lines were Danish already): no card.
  const rows=entry.sentences.filter(item=>item.danish);
  return rows.length?head+`<ol class="tr-solved-list">${rows.map(item=>row(item.foreign,`<p class="tr-solved-danish" lang="da">${esc(item.danish)}</p>`)).join('')}</ol>`:'';
 }
 if(entry?.status==='error')return head+`<ol class="tr-solved-list">${lines.map(line=>row(line,'')).join('')}</ol><p class="tr-solved-error">${esc(entry.error||'Sætningerne kunne ikke oversættes.')}</p><button type="button" class="tr-word-again" data-training-solved-again="${trainingSolvedId(lines)}">${trainingHubIcon('refresh')}<span>Prøv igen</span></button>`;
 const dots=typeof thinkDots==='function'?thinkDots(trainingState.active?.model||''):'<span class="tr-thinking-dot"></span>';
 return head+`<ol class="tr-solved-list">${lines.map(line=>row(line,`<p class="tr-solved-danish is-waiting"><span class="tr-translate-dots">${dots}</span><span>Oversætter …</span></p>`)).join('')}</ol>`;
}
// One job after another; sentences done or waiting are not asked again, failed ones only by their button. A job
// stopped (another conversation opened) leaves the button.
function trainingSolvedFetch(lines,{again=false}={}){
 const id=trainingSolvedId(lines),entry=trainingSolved.entries.get(id),active=trainingState.active;
 if(entry&&entry.status!=='idle'&&!(again&&entry.status==='error')||!active?.subject||!trainingOnline())return;
 trainingSolved.entries.set(id,{status:'queued',lines});
 trainingSolved.queue=trainingSolved.queue.catch(()=>{}).then(async()=>{
  const state=trainingTranslateState();
  try{
   let job=await api('training-translate',{action:'sentences',client_id:state.client,session_id:active.id||'',subject:active.subject,lines},30000);
   job=await trainingAwaitWords(job,state);
   if(job?.status==='stopped')trainingSolved.entries.set(id,{status:'idle',lines});
   else if(job?.status==='done'&&Array.isArray(job.sentences))trainingSolved.entries.set(id,{status:'done',lines,sentences:trainingSolvedSentencesOf(job,lines)});
   else trainingSolved.entries.set(id,{status:'error',lines,error:String(job?.error||'Sætningerne kunne ikke oversættes.')});
  }catch(error){trainingSolved.entries.set(id,{status:'error',lines,error:error.message})}
  trainingTrim(trainingSolved.entries,200);trainingSolvedPaint(id);
 });
}
function trainingSolvedPaint(id){
 const entry=trainingSolved.entries.get(id);if(!entry?.lines||typeof document==='undefined')return;
 for(const box of document.querySelectorAll(`[data-training-solved="${id}"]`)){
  const inline=box.dataset?.solvedInline==='1',inner=trainingSolvedInner(entry.lines,inline);
  box.classList?.toggle('is-idle',entry.status==='idle');box.innerHTML=inner;box.hidden=!inner;
 }
 for(const slot of document.querySelectorAll(`[data-training-solved-slot="${id}"]`)){
  const inner=trainingSolvedSlotInner(id,Number(slot.dataset?.solvedLine));
  slot.innerHTML=inner;slot.hidden=!inner;slot.classList?.toggle('is-waiting',entry.status==='queued');
 }
}
function trainingMessageAttachments(message){
 const files=message.attachments||[];if(!files.length)return '';
 return `<div class="training-message-attachments">${files.map(file=>`<button type="button" data-training-attachment-open="${esc(file.id)}" title="${esc(file.name)}">${trainingHubIcon('assignments')}<span>${esc(file.name)}</span></button>`).join('')}</div>`;
}
function trainingPendingFiles(active=trainingState.active){const pending=new Set(active?.pending_attachments||[]);return (active?.attachments||[]).filter(file=>pending.has(file.id))}
function trainingUploadBusy(active=trainingState.active){return trainingState.uploadLocks.has(active?.id||trainingDraftKey(active))}
function trainingPaintAttachments(){
 const root=trainingState.root,active=trainingState.active,box=root?.querySelector('#trainingAttachments');if(!box||!active)return;
 const files=trainingPendingFiles(active),loading=trainingState.uploading.get(active.id||trainingDraftKey(active)),busy=!!active.busy||trainingUploadBusy(active);
 const html=files.map(file=>`<span class="training-file-chip"><button type="button" data-training-attachment-open="${esc(file.id)}" title="${esc(file.name)}">${trainingHubIcon('assignments')}<span>${esc(file.name)}</span></button><button type="button" data-training-attachment-remove="${esc(file.id)}" aria-label="Fjern ${esc(file.name)}" ${busy?'disabled':''}>${trainingHubIcon('close')}</button></span>`).join('')+(loading?`<span class="training-file-loading" role="status">${esc(loading)}</span>`:'');
 box.hidden=!html;if(box.innerHTML!==html)box.innerHTML=html;
 const add=root.querySelector('#trainingAttach');if(add)add.disabled=busy||trainingState.opening;
}
async function trainingUpload(files){
 const initial=trainingState.active;if(!initial||!files.length||initial.busy||trainingState.opening||trainingUploadBusy(initial))return;
 if(files.length+trainingPendingFiles(initial).length>6){toast('Du kan vedhæfte højst seks filer til én besked.');return}
 if(files.some(file=>file.size>25000000)){toast('Hver fil må højst fylde 25 MB.');return}
 const epoch=trainingState.epoch,originalKey=initial.id||trainingDraftKey(initial),locks=[originalKey];trainingState.uploadLocks.add(originalKey);trainingPaintControls();
 let active=initial;
 try{
  active=await trainingEnsureSession(epoch);if(!active||epoch!==trainingState.epoch)return;
  locks.push(active.id);trainingState.uploadLocks.add(active.id);
  for(const file of files){
   trainingState.uploading.set(active.id,'Læser '+file.name+' …');if(trainingState.active?.id===active.id)trainingPaintControls();
   const data=await readInstructionReferenceFile(file);
   const saved=trainingRemember(await api('training-upload',{session_id:active.id,name:file.name,data},240000));
   if(epoch===trainingState.epoch&&trainingState.active?.id===active.id){trainingCaptureComposer();trainingState.active=saved;trainingPersistActive();trainingPaintControls()}
  }
 }catch(error){toast(error.message||'Filen kunne ikke tilføjes. Din tekst er bevaret.')}
 finally{
  for(const key of locks){trainingState.uploadLocks.delete(key);trainingState.uploading.delete(key)}
  if(epoch===trainingState.epoch){trainingPaintControls();trainingFocusComposer()}
 }
}
async function trainingRemoveAttachment(id){
 const active=trainingState.active;if(!active?.id||active.busy||trainingUploadBusy(active))return;
 const epoch=trainingState.epoch;trainingState.uploadLocks.add(active.id);trainingPaintControls();
 try{
  const saved=trainingRemember(await api('training-attachment-remove',{session_id:active.id,attachment_id:id},30000));
  if(epoch===trainingState.epoch&&trainingState.active?.id===active.id){trainingCaptureComposer();trainingState.active=saved;trainingPaintControls()}
 }catch(error){toast(error.message)}finally{trainingState.uploadLocks.delete(active.id);if(epoch===trainingState.epoch)trainingPaintControls()}
}
async function trainingOpenAttachment(id){
 const active=trainingState.active;if(!active?.id)return;
 try{const result=await api('training-attachment-open',{session_id:active.id,attachment_id:id},30000);if(result.source)showDialog(result.source.title,`<section class="training-source-preview"><div>${esc(result.source.text||'')}</div></section>`)}catch(error){toast(error.message)}
}
// Enter sends from a box for an answer; Shift+Enter is a new line, and Enter that ends a composed letter is not a send.
function trainingSendKey(event){return event.key==='Enter'&&!event.shiftKey&&!event.altKey&&!event.isComposing&&event.keyCode!==229}
// The reply that waits for its answer in an exercise of its own (a box to write in, blanks, pairs, an order, or
// choices to press), else ''. While it waits, that is the only place to answer, and the chat field waits behind
// small buttons.
function trainingWaitingExercise(active=trainingState.active){
 if(!active||trainingState.view!=='chat'||active.busy||trainingState.opening||trainingState.sendLocks.has(active.id||trainingDraftKey(active)))return '';
 const messages=Array.isArray(active.messages)?active.messages:[],last=messages[messages.length-1];
 if(last?.role!=='assistant'||last.incomplete)return '';
 return trainingReplyExercise(last,{fromText:true})||trainingReplyChoices(last,{fromText:true}).options.length?String(last.id||''):'';
}
// An answer to an exercise is on its way, or the reply to it is: pressed, written in the exercise's own box or skipped,
// not a message written in the chat field (8.12.2026, asked for: after a right answer the chat field came up at the
// bottom while the tutor thought). The field then stays put away as it was over the exercise, and only the thinking
// shows until the next exercise or answer comes. The tag names the answer, so the pencil can open the field for it.
function trainingAnswerKeys(){return trainingState.answerKeys||(trainingState.answerKeys=new Set())}
function trainingAnswerPending(active=trainingState.active){
 if(!active||trainingState.view!=='chat')return '';
 const key=active.id||trainingDraftKey(active);if(trainingAnswerKeys().has(key))return 'answer:'+key;
 if(!active.busy)return '';
 const messages=Array.isArray(active.messages)?active.messages:[];
 let at=messages.length-1;while(at>=0&&messages[at]?.role!=='user')at--;
 const said=messages[at];if(!said||said.chat_field)return '';
 const asked=messages[at-1],tag='answer:'+String(said.id||key);
 if(said.answer&&typeof said.answer==='object'||said.skip)return tag;
 return asked?.role==='assistant'&&(trainingReplyExercise(asked,{fromText:true})||trainingReplyChoices(asked,{fromText:true}).options.length)?tag:'';
}
// Something written or attached in the chat field keeps it open. Put away by the student (the pencil again, the field's
// × or Escape), what is written waits as the draft until the pencil opens it again; only files on their way keep it open.
function trainingComposerTucked(active=trainingState.active){
 const answering=trainingAnswerPending(active);
 if(answering)return trainingState.composerFor!==answering&&!trainingPendingFiles(active).length&&!trainingUploadBusy(active)&&((!!active.id&&trainingState.composerShut===active.id)||!trainingCurrentDraft(active).trim());
 const id=trainingWaitingExercise(active);
 if(!id||trainingState.composerFor===id||trainingPendingFiles(active).length||trainingUploadBusy(active))return false;
 return (!!active.id&&trainingState.composerShut===active.id)||!trainingCurrentDraft(active).trim();
}
// The chat field over an exercise that waits can be put away again (6.12.2026: it could only be left by sending).
function trainingComposerClosable(active=trainingState.active){
 return !!(trainingWaitingExercise(active)||trainingAnswerPending(active))&&!trainingComposerTucked(active)&&!trainingPendingFiles(active).length&&!trainingUploadBusy(active);
}
function trainingComposerOpen(){
 trainingState.composerFor=trainingWaitingExercise()||trainingAnswerPending();trainingState.composerShut='';trainingPaintControls();
}
function trainingComposerClose(){
 trainingState.composerFor='';trainingState.composerShut=trainingState.active?.id||'';trainingPaintControls();trainingFocusWrite();
}
function trainingFocusWrite(){
 const nodes=trainingState.root?.querySelectorAll?.('#trainingMessages [data-training-message]')||[],last=nodes[nodes.length-1];
 const field=last?.querySelector?.('[data-training-write]')||[...(last?.querySelectorAll?.('[data-training-blank]')||[])].find(input=>!String(input.value||'').trim());
 field?.focus?.({preventScroll:true});return !!field;
}
// A reply whose box is where one writes takes the writing mark when it comes, once, if nothing else has it (the chat
// field it stands in for had it). The box may only be drawn when the reply has been written out, so this is asked
// again then.
function trainingFocusWriteOnce(){
 const id=trainingComposerTucked()?trainingWaitingExercise():'';if(!id||trainingState.writeFocused===id||typeof document==='undefined')return;
 const focused=document.activeElement,input=trainingState.root?.querySelector('#trainingInput');
 if(focused&&focused!==document.body&&focused!==input)return;
 if(trainingFocusWrite())trainingState.writeFocused=id;
}
// The translator beside a conversation in a language subject: Danish to the subject's language and back, with the
// conversation as context. What is translated stays in the panel; nothing is added to the conversation.
const TRAINING_LANGUAGES={Spansk:{name:'spansk',lang:'es'},Engelsk:{name:'engelsk',lang:'en'},Tysk:{name:'tysk',lang:'de'},Fransk:{name:'fransk',lang:'fr'}};
function trainingLanguage(subject){return TRAINING_LANGUAGES[String(subject||'').trim()]||null}
// The subjects whose single words are looked up in Ordbogen.com (lectio_core/training/dictionary_lookup.py, DICTIONARIES).
const TRAINING_DICTIONARY_SUBJECTS=new Set(['Spansk']);
const TRAINING_DICTIONARY_TITLE='Ordbogen: slå et ord op, eller oversæt en sætning';
function trainingDictionarySubject(subject){return TRAINING_DICTIONARY_SUBJECTS.has(String(subject||'').trim())}
function trainingCapital(word){return String(word).charAt(0).toUpperCase()+String(word).slice(1)}
function trainingTranslateState(){return trainingState.translate||(trainingState.translate={open:false,items:[],client:'tr'+String(trainingUuid()).replace(/[^a-zA-Z0-9]/g,'').slice(0,40),explained:new Map(),terms:new Map(),prepared:new Set(),wordQueue:Promise.resolve(),tip:null})}
// Where the translator's answers are kept and drawn: Træning's panel beside the conversation (this one), or another
// page's own (Billedbeskrivelser's Ordbogen, picture-descriptions.js, 5.12.2026). A desk has its state (open, items,
// client), the subject and conversation it asks in, and its paint. trainingTranslate, the dictionary's lookup and login
// and its presses take a desk, Træning's when none is given.
const trainingDesk={get state(){return trainingTranslateState()},get subject(){return trainingState.active?.subject||''},get session(){return trainingState.active?.id||''},paint(){trainingPaintTranslate()}};
// Only a language subject has the panel (Oversæt, Ordbogen). The "Forklar et begreb" panel of the other subjects is gone
// (6.12.2026): a term is asked about in the chat field itself.
function trainingTranslateShown(){const active=trainingState.active;return !!(trainingTranslateState().open&&active?.subject&&trainingLanguage(active.subject)&&!['sets','own','task'].includes(trainingState.view))}
function trainingTranslateResize(field){if(field?.style){field.style.height='auto';field.style.height=Math.min(120,Math.max(24,field.scrollHeight||0))+'px'}}
// The task's sentence in the subject's language stands over the translator's field, with every word to press for a
// quick explanation. The explanations are made beforehand: the new words first, the small words after (the student
// knows those: una, en, la, ser, estar …).
const TRAINING_SMALL_WORDS={
 es:new Set('a al algo algún alguna alguno algunos algunas ante aquí así aunque cada como con cual cuando de del desde donde e el ella ellas ellos en entre era eras eran eres es esa esas ese eso esos esta está estaba estado están estar estás este esto estos estoy fue fueron ha había han has hay he la las le les lo los me mi mis muy nada ni no nos o os para pero por porque que qué se sea ser si sí sin sobre son soy su sus te ti toda todas todo todos tu tú tus u un una uno unas unos y ya yo'.split(' ')),
 en:new Set('a am an and are as at be been but by can could did do does for from had has have he her him his how i if in into is it its me my no not of on or our she so some than that the their them then there these they this those to too us was we were what when where which who will with would you your'.split(' '))};
const TRAINING_DANISH_WORDS=new Set('jeg du han hun er og det at på med har til af som den ikke et de vi skal kan der man hvad hvor helt rigtigt rigtig forkert godt prøv igen skriv vælg sætningen sætning svar svaret nu her hvilken hvordan hvorfor fordi også men eller'.split(' '));
// Words of TRAINING_SMALL_WORDS that are Danish words too.
const TRAINING_SHARED_WORDS=new Set('de en han der at her men i for os to is by ni se al ser ti sin te le'.split(' '));
function trainingSmallWord(word,language){return !!TRAINING_SMALL_WORDS[language?.lang]?.has(String(word).toLowerCase())}
// A word that shows its language by its own letters or ending (medio, desarrollar, canción), where a short term has no
// small words to tell it.
const TRAINING_WORD_SIGNS={es:/[ñáéíóú¿¡]|(?:o|os|a|as|ar|ir|ción|ciones|dad|dades|mente)$/i,en:/(?:ing|tion|tions|ly|ness|ment|ments|ous|ful|ship|ity|th)$/i,
 de:/[äöüß]|(?:ung|ungen|keit|heit|lich|isch|chen|schaft)$/i,fr:/[àâçèéêëîïôùûœ]|(?:eau|eaux|eux|tion|ment|que|oir|ée|ées)$/i};
// The number of lines of a task the words are explained from (the translator takes as many).
const TRAINING_TASK_LINES=12;
// A Danish word that is one of the language's own small words as well ("de" in Spanish, "at" and "her" in English)
// tells neither language by itself (5.12.2026: the choices "de fresa." and "de Argentina." were taken for Danish, and
// their words had nothing to point at, while "en el mercado." and "con los auriculares." had).
function trainingBothWord(word,language){const value=String(word).toLowerCase();return TRAINING_DANISH_WORDS.has(value)&&trainingSmallWord(value,language)}
function trainingDanishLine(text,language){const value=String(text||'');return /[æøå]/i.test(value)||(value.toLowerCase().match(/[\p{L}\p{M}]+/gu)||[]).some(word=>TRAINING_DANISH_WORDS.has(word)&&!trainingBothWord(word,language))}
function trainingForeignSign(text,language){
 if(trainingDanishLine(text,language))return false;
 const pattern=TRAINING_WORD_SIGNS[language?.lang];
 return (String(text||'').match(/[\p{L}\p{M}]+/gu)||[]).some(word=>trainingSmallWord(word,language)&&!trainingBothWord(word,language)||!!pattern?.test(word));
}
// A column of short items (a pairing task's column, the choices) is in the language when at least half its items show it
// and none is Danish: then every item is, also a term such as "sede principal" with nothing of its own that tells
// (1 Dec 2026: only the one-word terms of a pairing task could be pointed at).
function trainingForeignColumn(items,language){
 const lines=items.filter(line=>/\p{L}/u.test(line));
 return lines.length>0&&lines.filter(line=>trainingForeignSign(line,language)).length*2>=lines.length&&!lines.some(line=>trainingDanishLine(line,language));
}
// The items of a column in the language. Outside such a column each item tells by itself: loose (the items and the
// choices, as before), one word without Danish in it counts; else only more words with the language's small words.
function trainingForeignItems(items,language,{loose=true,column=trainingForeignColumn(items,language)}={}){
 return items.filter(line=>/\p{L}/u.test(line)&&(column?!trainingDanishLine(line,language):trainingLooksForeign(line,language)&&(loose||line.split(/\s+/).length>1)));
}
// A line is in the subject's language when its small words are that language's rather than Danish ones. A word that is
// both (trainingBothWord) counts for neither; when it is the line's only small word, another word must show the
// language by its letters or ending ("de fresa.", "de Argentina."), so "de kommer i morgen" stays Danish.
function trainingLooksForeign(text,language){
 const value=String(text||''),words=value.toLowerCase().match(/[\p{L}\p{M}]+/gu)||[];
 if(!language||!words.length||/[æøå]/i.test(value))return false;
 if(language.lang==='es'&&/[ñ¿¡]/i.test(value))return true;
 if(words.length===1)return !TRAINING_DANISH_WORDS.has(words[0]);
 const own=words.filter(word=>trainingSmallWord(word,language)),danish=words.filter(word=>TRAINING_DANISH_WORDS.has(word)&&!trainingBothWord(word,language)).length;
 if(!own.length||own.length<=danish)return false;
 return own.some(word=>!trainingBothWord(word,language))||words.some(word=>!trainingSmallWord(word,language)&&!!TRAINING_WORD_SIGNS[language.lang]?.test(word));
}
// The lines the student works with now, from the last reply: its own sentences in the language (a sentence with a
// blank first of all), then the exercise's lines (sentences with blanks, the words to order, the left column) or the
// choices. Without any of those: the bits of its text set in italics or quotes that are in the language.
function trainingTaskLines(message,language){
 if(message?.role!=='assistant'||message.streaming||!language)return [];
 const exercise=trainingReplyExercise(message,{fromText:true}),choices=exercise?{text:String(exercise.text??message.content??''),options:[]}:trainingReplyChoices(message,{fromText:true});
 const plain=line=>String(line||'').replace(/^\s*(?:[-*•]|\d+[.)])\s+/,'').replace(/\*\*([^*]+)\*\*/g,'$1').replace(/(?<!\*)\*([^*]+)\*(?!\*)/g,'$1').replace(/^>\s*/,'').replace(/\s+/g,' ').trim();
 // Whole sentences, also one with "de" or "en" in it (3.12.2026: such a sentence had no words to point at and no help).
 const own=String(choices.text||'').split('\n').flatMap(line=>trainingSolvedSentences(plain(line),language));
 let lines=[];
 // A task with blanks: its sentences, and its word bank as one line (the words to choose between, 2.12.2026).
 if(exercise?.kind==='fill'){lines=exercise.left.map(plain).filter(line=>/\p{L}/u.test(line));const bank=trainingForeignItems((exercise.right||[]).map(plain),language);if(bank.length)lines.push(bank.join(' / '))}
 else if(exercise?.kind==='order')lines=[exercise.left.map(plain).join(' / ')];
 else if(exercise?.kind==='match'){
  // Both columns: the answers too when they are the column in the language. Then items that show none of it are Danish.
  const left=exercise.left.map(plain),right=exercise.right.map(plain),answers=trainingForeignColumn(right,language);
  lines=[...trainingForeignItems(left,language,{loose:!answers||left.some(line=>trainingForeignSign(line,language))}),...trainingForeignItems(right,language,{loose:false,column:answers})];
 }
 else if(choices.options.length)lines=trainingForeignItems(choices.options.map(plain),language);
 lines=[...own,...lines];
 if(!lines.length)lines=[...String(message.content||message.text||'').matchAll(/(?<!\*)\*([^*\n]{3,240})\*(?!\*)|«([^»\n]{3,240})»|“([^”\n]{3,240})”|"([^"\n]{3,240})"/g)].map(match=>plain(match[1]||match[2]||match[3]||match[4])).filter(line=>line.split(/\s+/).length>=2&&trainingLooksForeign(line,language));
 return [...new Set(lines)].slice(0,TRAINING_TASK_LINES);
}
// The parts of a line that are in the language and hold no Danish: a line is cut at its sentence marks, so "Det er
// helt rigtigt: Yo he comprado un regalo." gives only the Spanish sentence.
function trainingSentenceTokens(line){return String(line).match(/_{2,}|[\p{L}\p{M}]+(?:['’-][\p{L}\p{M}]+)*|[^_\p{L}\p{M}]+|_/gu)||[]}
function trainingIsWord(token){return /^[\p{L}\p{M}]/u.test(token)}
// The words of the lines once each, in order: the new ones and the small ones.
function trainingSentenceWords(lines,language){
 const seen=new Set(),words=[];
 for(const line of lines)for(const token of trainingSentenceTokens(line))if(trainingIsWord(token)&&!seen.has(token.toLowerCase())){seen.add(token.toLowerCase());words.push(token)}
 return {fresh:words.filter(word=>!trainingSmallWord(word,language)),small:words.filter(word=>trainingSmallWord(word,language))};
}
// A word is explained in the line it stands in (at), so the same word has an explanation for each of its sentences;
// with no line named, the first line it stands in.
function trainingWordLine(lines,word){const low=String(word).toLowerCase(),at=lines.findIndex(line=>trainingSentenceTokens(line).some(token=>token.toLowerCase()===low));return at<0?0:at}
function trainingWordKey(lines,word,at=-1){return JSON.stringify(lines)+'|'+(at>=0?at:trainingWordLine(lines,word))+'|'+String(word).toLowerCase()}
// A words job is asked after until it is done: at most two minutes, and not after Træning was left or another
// conversation opened (it went on asking). A stopped job leaves nothing behind, so it is asked again later.
async function trainingAwaitWords(job,state){
 const epoch=trainingState.epoch;
 for(let tries=0;job&&['queued','running'].includes(job.status);tries++){
  if(tries>=800||epoch!==trainingState.epoch)return {status:'stopped'};
  await new Promise(resolve=>setTimeout(resolve,150));
  if(epoch!==trainingState.epoch)return {status:'stopped'};
  job=await api('training-translate',{action:'status',client_id:state.client,id:job.id},15000);
 }
 return job;
}
// The explained words and prepared terms are kept for the newest few hundred task texts, not for every one since start.
function trainingTrim(map,limit=400){while(map.size>limit)map.delete(map.keys().next().value)}
// The task the student works on now: the last reply, or, when it asks the same task again, the reply that first
// asked it (its text holds the task itself; the one asking again says what to put right).
function trainingCurrentTask(){
 const messages=trainingState.active?.messages||[];let index=messages.length-1;
 while(index>=2&&messages[index]?.role==='assistant'&&messages[index].retry&&messages[index-2]?.role==='assistant')index-=2;
 return messages[index];
}
function trainingCurrentLines(){const active=trainingState.active,language=trainingLanguage(active?.subject),task=trainingCurrentTask();return language?trainingTaskLines(task,language):trainingTaskTextLines(task)}
// One job for each line the words stand in, three at a time (6.12.2026: every word of an exercise in one job took 27 s,
// so the tips were long in coming; a line is done in a few seconds). The line pointed at (at, front) goes first.
function trainingQueueWords(lines,words,{at=-1,front=false}={}){
 const state=trainingTranslateState(),wanted=new Set(words.map(word=>String(word).toLowerCase())),jobs=[];
 lines.forEach((line,index)=>{
  if(at>=0&&index!==at)return;
  const seen=new Set(),missing=[];
  for(const token of trainingSentenceTokens(line)){
   const low=token.toLowerCase();if(!trainingIsWord(token)||!wanted.has(low)||seen.has(low))continue;seen.add(low);
   const entry=state.explained.get(trainingWordKey(lines,token,index));if(!entry||entry.status==='error'||entry.status==='missing'&&entry.retry)missing.push(token);
  }
  if(missing.length)jobs.push({lines,at:index,words:missing.slice(0,40)});
 });
 if(!jobs.length)return state.wordQueue;
 for(const job of jobs){for(const word of job.words)state.explained.set(trainingWordKey(lines,word,job.at),{status:'queued'});job.done=new Promise(resolve=>{job.resolve=resolve})}
 state.wordJobs=front?[...jobs,...(state.wordJobs||[])]:[...(state.wordJobs||[]),...jobs];
 state.wordQueue=Promise.all([state.wordQueue.catch(()=>{}),...jobs.map(job=>job.done)]);
 trainingPumpWords(state);return state.wordQueue;
}
function trainingPumpWords(state){
 while((state.wordRunning||0)<3&&state.wordJobs?.length){
  const job=state.wordJobs.shift();state.wordRunning=(state.wordRunning||0)+1;
  trainingExplainWords(job.lines,job.words,job.at,state).catch(()=>{}).then(()=>{state.wordRunning--;job.resolve();trainingPumpWords(state)});
 }
}
async function trainingExplainWords(lines,words,at,state=trainingTranslateState()){
 const active=trainingState.active,key=word=>trainingWordKey(lines,word,at);
 if(!active||!trainingLanguage(active.subject)){for(const word of words)state.explained.delete(key(word));return}
 const set=(word,entry)=>{state.explained.set(key(word),entry);trainingTrim(state.explained)};
 try{
  let job=await api('training-translate',{action:'words',client_id:state.client,session_id:active.id||'',subject:active.subject,lines,words,line:at},30000);
  if(['queued','running'].includes(job?.status)&&job.items?.length){
   const known=new Map(job.items.map(item=>[String(item.word).toLowerCase(),item]));
   for(const word of words){const item=known.get(word.toLowerCase());if(item)set(word,{status:item.translation?'done':'known',data:item})}
   trainingHoverRefresh();
  }
  job=await trainingAwaitWords(job,state);
  if(job?.status==='stopped'){for(const word of words)state.explained.delete(key(word));return}
  if(job?.status==='done'){const got=new Map();for(const item of job.words||[]){const low=String(item.word).toLowerCase();if(!got.has(low)||item.line===at&&got.get(low).line!==at)got.set(low,item)}for(const word of words){const item=got.get(word.toLowerCase());set(word,item?{status:'done',data:item}:{status:'missing'})}}
  else for(const word of words)set(word,{status:'error',error:String(job?.error||'Kunne ikke forklare ordet.')});
 }catch(error){for(const word of words)set(word,{status:'error',error:error.message})}
 trainingPaintTranslate();trainingHoverRefresh();
}
// The words the student works with right now: the ones to choose between (a task's word bank, a question's choices,
// a pairing task's answers). Their explanations are made first, in a job of their own, so they are there before the
// rest of the sentence's words (2.12.2026).
function trainingActiveWords(message,language){
 if(message?.role!=='assistant'||message.streaming||!language)return [];
 const exercise=trainingReplyExercise(message,{fromText:true}),items=exercise?(['fill','match'].includes(exercise.kind)?exercise.right:[]):trainingReplyChoices(message,{fromText:true}).options;
 const seen=new Set(),words=[];
 for(const item of items||[])for(const token of trainingSentenceTokens(String(item||'')))if(trainingIsWord(token)&&!seen.has(token.toLowerCase())){seen.add(token.toLowerCase());words.push(token)}
 return words;
}
// Made beforehand: the words to choose between first, then the new words of a reply's sentence as soon as the reply is
// there; the small ones when the translator is opened.
function trainingPrepareWords(lines,{small=false,active=[]}={}){
 const language=trainingLanguage(trainingState.active?.subject);if(!language||!lines.length||!trainingOnline())return;
 const words=trainingSentenceWords(lines,language),present=new Set([...words.fresh,...words.small].map(word=>word.toLowerCase()));
 const first=active.filter(word=>present.has(word.toLowerCase())),chosen=new Set(first.map(word=>word.toLowerCase())),rest=list=>list.filter(word=>!chosen.has(word.toLowerCase()));
 if(first.length)trainingQueueWords(lines,first);
 trainingQueueWords(lines,rest(words.fresh));
 if(small&&words.small.length)trainingQueueWords(lines,rest(words.small));
}
function trainingTranslatePrefetch(){
 const active=trainingState.active,state=trainingTranslateState();
 if(!active?.subject||active.busy||trainingState.view!=='chat'||!trainingOnline())return;
 const lines=trainingCurrentLines(),sig=JSON.stringify(lines);if(!lines.length||state.prepared.has(sig))return;
 state.prepared.add(sig);
 if(trainingLanguage(active.subject))trainingPrepareWords(lines,{active:trainingActiveWords(trainingCurrentTask(),trainingLanguage(active.subject))});else trainingPrepareTerms(lines);
}
// An exercise that asks which tense, person, gender or class a word has: until it is answered the word's tip does not say it.
const trainingFormNames=/^(?:(?:før)?nutid|(?:u?afsluttet |før)?datid|(?:før)?fremtid|fortids (?:før)?fremtid|ir a \+ infinitiv|konjunktiv.*|indikativ|imperativ|infinitiv|gerundium|hankøn|hunkøn|intetkøn|ental|flertal|[123]\. person.*|(?:navne|udsagns|tillægs|kende|sted|bi|forholds|binde|tal)ord|verbum|substantiv|adjektiv)$/i;
function trainingAsksForm(message){
 if(message?.role!=='assistant')return false;
 const names=[...(message.options||[]),...(message.exercise?.right||[])].map(item=>String(item||'').replace(/^\s*[a-h][).]\s+/i,'').replace(/[*_.]/g,'').trim());
 return names.filter(name=>trainingFormNames.test(name)).length>1||/\bhvilken (?:tid|person|ordklasse|form)\b|\bhvilket (?:køn|tal)\b/i.test(String(message.content||''));
}
// The word's meaning in the sentence it stands in (at: that line's number), what kind of word it is and its form
// (24.12.2026, word_form.py: only what the word has), and under it the word's meanings on its own
// when they say more (6.12.2026: the student asked for the meaning in the sentence, and the direct translation with it).
// The lists the first exercises are made beforehand for (24.12.2026, ready_exercises.py): the student's own subjects, the
// topics of their exercise pages and the start cards' lines. Told once while the app is open; the app makes them quietly.
function trainingTellReady(){
 if(trainingState.toldReady||!trainingOnline())return;
 const all=trainingMySubjects(),first=trainingState.preferences?.subject,subjects=[...new Set([...(all.includes(first)?[first]:[]),...all])];if(!subjects.length)return;
 trainingState.toldReady=true;
 const rows=subjects.map(subject=>{
  const ids=trainingSkillIds(subject),topics={},lines={};
  for(const skill of ids){const groups=trainingDrillTopics(subject,skill);if(groups)topics[skill]=[...new Set(groups.flatMap(group=>group.topics))];else if(trainingSkills[skill]?.start)lines[skill]=trainingSkills[skill].start}
  return {subject,topics,lines};
 });
 Promise.resolve(api('training-translate',{action:'ready',subjects:rows},15000)).catch(()=>{trainingState.toldReady=false});
}
function trainingWordTipHtml(lines,word,language,at=-1){
 const formed=form=>form?.kind&&!trainingAsksForm(trainingCurrentTask())?`<p class="tr-word-form"><b>${esc(form.kind[0].toUpperCase()+form.kind.slice(1))}</b>${['gender','person','number','tense'].filter(name=>form[name]).map(name=>`<span>${esc(form[name])}</span>`).join('')}</p>`:'';
 const entry=trainingTranslateState().explained.get(trainingWordKey(lines,word,at)),data=entry?.data;
 if(entry?.status==='done'){
  const plain=text=>String(text||'').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim(),alone=plain(data.meanings)&&plain(data.meanings)!==plain(data.translation)?data.meanings:'';
  return `<div class="tr-word-head"><strong lang="${language.lang}">${esc(word)}</strong>${data.base&&data.base.toLowerCase()!==word.toLowerCase()?`<span class="tr-word-base" lang="${language.lang}">${esc(data.base)}</span>`:''}</div>${formed(data.form)}${alone?'<p class="tr-word-label">I sætningen</p>':''}<p class="tr-word-da">${esc(data.translation)}</p>${alone?`<p class="tr-word-label">Ordet alene</p><p class="tr-word-alone">${esc(alone)}</p>`:''}${data.note?`<p class="tr-word-note">${esc(data.note)}</p>`:''}`;
 }
 // Met before in another sentence: what it is and means on its own is there while its meaning here is made.
 if(entry?.status==='known')return `<div class="tr-word-head"><strong lang="${language.lang}">${esc(word)}</strong>${data.base&&data.base.toLowerCase()!==word.toLowerCase()?`<span class="tr-word-base" lang="${language.lang}">${esc(data.base)}</span>`:''}</div>${formed(data.form)}${data.meanings?`<p class="tr-word-label">Ordet alene</p><p class="tr-word-alone">${esc(data.meanings)}</p>`:''}<p class="tr-word-wait"><span>Finder betydningen i sætningen …</span></p>`;
 if(entry?.status==='error'||entry?.status==='missing')return `<p class="tr-word-none">${esc(entry.status==='missing'?'Der kom ingen forklaring på dette ord.':entry.error||'Kunne ikke forklare ordet.')}</p><button type="button" class="tr-word-again" data-training-word-again="${esc(word)}">${trainingHubIcon('refresh')}<span>Prøv igen</span></button>`;
 return `<p class="tr-word-wait"><span class="tr-translate-dots">${typeof thinkDots==='function'?thinkDots(trainingState.active?.model||''):'<span class="tr-thinking-dot"></span>'}</span><span>Forbereder forklaringen …</span></p>`;
}
// The task's terms above the field in a subject without a foreign language (Matematik, Historie): a term pressed shows
// its explanation. A language subject has no such box (5.12.2026): the exercise's sentence written out word by word is
// gone from Ordbog; its words are pointed at in the exercise itself, and a word is looked up in the field.
function trainingPaintSentence(panel,language){
 const box=panel?.querySelector?.('.tr-sentence');if(!box)return;
 const state=trainingTranslateState(),lines=language?[]:trainingCurrentLines(),sig=JSON.stringify(lines),terms=state.terms.get(sig)?.terms||[];
 if(state.tip&&state.tip.sig!==sig)state.tip=null;
 const html=lines.length?trainingTermsHtml(lines,terms):'';box.hidden=!html;
 const tipHtml=state.tip&&lines.length?trainingTermTipHtml(lines,state.tip.word):'';
 if(box._html!==html){box.innerHTML=html+'<div class="tr-word-tip" role="status" hidden></div>';box._html=html;box._tip=''}
 const tip=box.querySelector?.('.tr-word-tip');if(!tip)return;
 if(box._tip!==tipHtml){tip.innerHTML=tipHtml;box._tip=tipHtml}
 tip.hidden=!tipHtml;
 const word=state.tip&&box.querySelector?.(`[data-training-word-at="${state.tip.at}"]`);
 if(tipHtml&&word?.getBoundingClientRect&&box.getBoundingClientRect){
  const rect=word.getBoundingClientRect(),outer=box.getBoundingClientRect(),width=tip.offsetWidth||260;
  tip.style.top=Math.round(rect.bottom-outer.top+6)+'px';tip.style.left=Math.round(Math.max(0,Math.min(rect.left-outer.left,outer.width-width)))+'px';
 }
}
// The help beside a conversation: in a language subject it translates (in Spansk: Ordbogen, looked up in Ordbogen.com);
// in every other subject it explains terms, and the task's terms are found and explained beforehand.
function trainingHelpKind(subject){return trainingLanguage(subject)?'translate':'explain'}
// In a subject without a language (Matematik, Historie) the panel explains terms: its words say so, not "Oversætter".
function trainingExplaining(){try{return trainingHelpKind(trainingState.active?.subject||'')==='explain'}catch{return false}}
// The task's own text in a subject that is no foreign language: the question (lines with a blank or a question
// mark, else the last four lines) and the exercise's lines or choices.
function trainingTaskTextLines(message){
 if(message?.role!=='assistant'||message.streaming)return [];
 const exercise=trainingReplyExercise(message,{fromText:true}),choices=exercise?{text:String(exercise.text??message.content??''),options:[]}:trainingReplyChoices(message,{fromText:true});
 const plain=line=>String(line||'').replace(/^\s*(?:[-*•]|\d+[.)])\s+/,'').replace(/\*\*([^*]+)\*\*/g,'$1').replace(/(?<!\*)\*([^*]+)\*(?!\*)/g,'$1').replace(/^>\s*/,'').replace(/^#+\s*/,'').replace(/\s+/g,' ').trim();
 const text=String(choices.text||'').split('\n').map(plain).filter(line=>/\p{L}/u.test(line));
 // Without a question mark the task is the end of the text (a calculation's figures and what to work out).
 let own=text.filter(line=>/_{2,}/.test(line)||/\?\s*$/.test(line));if(!own.length)own=text.slice(-4);
 const items=exercise?.kind==='fill'||exercise?.kind==='order'?exercise.left:exercise?.kind==='match'?[...exercise.left,...exercise.right]:choices.options;
 return [...new Set([...own,...(items||[]).map(plain)])].filter(line=>line&&line.length<=400).slice(0,6);
}
// The task's terms as they stand in a line: [{start,end,term}], the longest first, never overlapping.
function trainingFindTerms(line,terms){
 const value=String(line||''),found=[],literal=part=>part.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
 for(const item of [...(terms||[])].sort((a,b)=>String(b.term).length-String(a.term).length)){
  let pattern;try{pattern=new RegExp('(?<![\\p{L}\\p{N}])'+literal(String(item.term))+'(?![\\p{L}\\p{N}])','giu')}catch{continue}
  let match;while((match=pattern.exec(value))){const start=match.index,end=start+match[0].length;if(!found.some(mark=>start<mark.end&&end>mark.start)){found.push({start,end,term:item.term});break}}
 }
 return found.sort((a,b)=>a.start-b.start);
}
function trainingTermsHtml(lines,terms){
 const tip=trainingTranslateState().tip;
 return lines.map((line,row)=>{
  const marks=trainingFindTerms(line,terms);let html='',at=0;
  for(const mark of marks){
   const place=row+':'+mark.start,open=tip?.at===place;
   html+=esc(line.slice(at,mark.start)).replace(/_{2,}/g,'<span class="tr-gap"><span class="sr-only">hul</span></span>')+`<button type="button" class="tr-word tr-term${open?' is-open':''}" data-training-term="${esc(mark.term)}" data-training-word-at="${place}" aria-expanded="${open}">${esc(line.slice(mark.start,mark.end))}</button>`;at=mark.end;
  }
  return `<p class="tr-sentence-line">${html+esc(line.slice(at)).replace(/_{2,}/g,'<span class="tr-gap"><span class="sr-only">hul</span></span>')}</p>`;
 }).join('');
}
function trainingTermTipHtml(lines,term){
 const entry=trainingTranslateState().terms.get(JSON.stringify(lines)),item=entry?.terms?.find(found=>String(found.term).toLowerCase()===String(term).toLowerCase());
 if(!item)return '';
 return `<div class="tr-word-head"><strong>${esc(item.term)}</strong>${item.note?`<span class="tr-word-base">${esc(item.note)}</span>`:''}</div><p class="tr-term-text">${esc(item.explanation)}</p>`;
}
// The task's terms, found and explained beforehand by the conversation's own quick model.
async function trainingPrepareTerms(lines){
 const active=trainingState.active,state=trainingTranslateState(),sig=JSON.stringify(lines);
 if(!active?.subject||!lines.length||!trainingOnline()||state.terms.has(sig))return;
 state.terms.set(sig,{status:'queued',terms:[]});
 state.wordQueue=state.wordQueue.catch(()=>{}).then(async()=>{
  try{
   let job=await api('training-translate',{action:'words',client_id:state.client,session_id:active.id||'',subject:active.subject,lines},30000);
   job=await trainingAwaitWords(job,state);
   if(job?.status==='stopped'){state.terms.delete(sig);return}
   state.terms.set(sig,job?.status==='done'?{status:'done',terms:Array.isArray(job.terms)?job.terms:[]}:{status:'error',terms:[],error:String(job?.error||'')});trainingTrim(state.terms);
  }catch(error){state.terms.set(sig,{status:'error',terms:[],error:error.message})}
  trainingPaintTranslate();
 });
 return state.wordQueue;
}
function trainingTranslateItemHtml(item,language){
 if(String(item.kind||'').startsWith('dictionary'))return trainingDictionaryItemHtml(item,language||{name:'',lang:''});
 if(item.status==='done'&&item.kind==='explain'){
  const examples=(item.examples||[]).map(example=>`<li><span class="tr-translate-foreign">${esc(example.example)}</span>${example.note?`<small>${esc(example.note)}</small>`:''}</li>`).join('');
  return `<article class="tr-translate-item"><p class="tr-translate-dir">Begreb</p><p class="tr-translate-target">${esc(item.text)}</p><p class="tr-translate-explain">${esc(item.explanation)}</p>${item.context_note?`<p class="tr-translate-note">${esc(item.context_note)}</p>`:''}${examples?`<ul class="tr-translate-examples" aria-label="Eksempler">${examples}</ul>`:''}</article>`;
 }
 // Explained only where there is no language: Træning's panel in a subject such as Historie. A desk in a language
 // (Billedbeskrivelser: Spansk) translates, whatever conversation is open in Træning.
 const explaining=language?false:trainingExplaining();
 language=language||{name:'',lang:''};
 const foreign=trainingCapital(language.name),toDanish=item.direction==='to_danish';
 if(item.status==='error')return `<article class="tr-translate-item is-error"><p class="tr-translate-source">${esc(item.text)}</p><p class="tr-translate-error">${esc(item.error||(explaining?'Kunne ikke forklare.':'Kunne ikke oversætte.'))}</p><button type="button" class="tr-translate-again" data-training-translate-again="${esc(item.key)}">${trainingHubIcon('refresh')}<span>Prøv igen</span></button></article>`;
 if(item.status!=='done')return `<article class="tr-translate-item is-working" aria-busy="true"><p class="tr-translate-source">${esc(item.text)}</p><p class="tr-translate-wait"><span class="tr-translate-dots">${typeof thinkDots==='function'?thinkDots(item.model||trainingState.active?.model||''):'<span class="tr-thinking-dot"></span>'}</span><span>${explaining?'Forklarer …':'Oversætter …'}</span></p></article>`;
 const examples=(item.examples||[]).map(example=>`<li><span class="tr-translate-foreign" lang="${language.lang}">${esc(example.foreign)}</span><span class="tr-translate-danish" lang="da">${esc(example.danish)}</span>${example.meaning?`<small>${esc(example.meaning)}</small>`:''}</li>`).join('');
 return `<article class="tr-translate-item"><p class="tr-translate-dir">${toDanish?foreign:'Dansk'} → ${toDanish?'Dansk':foreign}</p><p class="tr-translate-source">${esc(item.text)}</p><p class="tr-translate-target" lang="${toDanish?'da':language.lang}">${esc(item.translation)}</p>${item.context_note?`<p class="tr-translate-note">${esc(item.context_note)}</p>`:''}${examples?`<ul class="tr-translate-examples" aria-label="Eksempler">${examples}</ul>`:''}</article>`;
}
function trainingPaintTranslate(){
 const root=trainingState.root,panel=root?.querySelector('#trainingTranslate'),active=trainingState.active;if(!panel)return;
 const state=trainingTranslateState(),language=trainingLanguage(active?.subject),kind=trainingHelpKind(active?.subject),shown=trainingTranslateShown();
 panel.hidden=!shown;
 // In a subject with a dictionary (Spansk) the panel is "Ordbogen" (5.12.2026): a word is looked up in Ordbogen.com, a
 // sentence translated. Its head has the name alone (no "Dansk ⇄ Spansk · Ordbogen.com" beside it).
 const dictionary=kind==='translate'&&trainingDictionarySubject(active?.subject);
 const name=dictionary?'Ordbogen':kind==='translate'?'Oversæt':'Forklar',icon=dictionary?'book':kind==='translate'?'translate':'explain';
 for(const button of root.querySelectorAll?.('[data-training-translate-toggle]')||[]){
  button.hidden=!active?.subject||kind!=='translate';button.setAttribute?.('aria-pressed',String(shown));button.title=dictionary?TRAINING_DICTIONARY_TITLE:kind==='translate'?'Oversæt':'Forklar et begreb';
  // The buttons with words keep them; the chat field's round button gets the word "Ordbogen" too, so it is found.
  if(button.dataset&&(button.dataset.helpKind!==kind||button.dataset.helpName!==name)){
   button.dataset.helpKind=kind;button.dataset.helpName=name;
   const worded=!!button.classList?.contains?.('tr-tuck-button')||!!button.classList?.contains?.('tr-tool'),label=worded||dictionary;
   button.innerHTML=trainingHubIcon(icon)+(label?`<span>${name}</span>`:'');button.classList?.toggle?.('has-label',label&&!worded);button.setAttribute?.('aria-label',name);
  }
 }
 const region=dictionary?'Ordbogen':kind==='translate'?'Oversætter':'Forklaringer';if(panel.getAttribute?.('aria-label')!==region)panel.setAttribute?.('aria-label',region);
 if(!shown)return;
 // The panel is built once (per kind), so what is being written in it stays while the rest is drawn again.
 if(!panel.firstChild||panel._shell!==panel.firstChild||panel._kind!==kind+name){
  panel.innerHTML=`<header class="tr-translate-head"><span class="tr-translate-mark">${trainingHubIcon(icon)}</span><strong>${name}</strong><button type="button" class="tr-icon" data-training-translate-close aria-label="Luk" title="Luk">${trainingHubIcon('close')}</button></header>${kind==='translate'?'':'<div class="tr-sentence" aria-label="Opgavens tekst. Tryk på et begreb for en forklaring" hidden></div>'}<div class="tr-translate-list" aria-live="polite"></div><div class="tr-translate-form" data-no-word-help><label class="sr-only" for="trainingTranslateInput">${kind==='translate'?'Tekst at oversætte':'Begreb at få forklaret'}</label><textarea id="trainingTranslateInput" rows="1" maxlength="600" spellcheck="true" autocomplete="off" enterkeyhint="go"></textarea><button type="button" class="tr-translate-go" data-training-translate-go aria-label="${name}" title="${name} (Enter)">${trainingHubIcon('up')}</button></div>`;
  panel._shell=panel.firstChild;panel._kind=kind+name;
 }
 trainingPaintSentence(panel,language);
 const input=panel.querySelector('#trainingTranslateInput'),hint=dictionary?'Slå et ord op, eller skriv en sætning':kind==='translate'?'Spørg om et ord':'Spørg om et begreb';if(input&&input.placeholder!==hint)input.placeholder=hint;
 const items=state.items.filter(item=>item.subject===active?.subject);
 // An open conjugation table gets room: the panel grows while one is open.
 panel.classList?.toggle?.('has-scheme',items.some(item=>Object.values(item.open||{}).some(Boolean)));
 const list=panel.querySelector('.tr-translate-list'),html=items.map(item=>trainingTranslateItemHtml(item,language)).join('');
 if(list&&list._html!==html){list.innerHTML=html;list._html=html;list.hidden=!html}
}
function trainingTranslateOpen(open,{focus=true}={}){
 const state=trainingTranslateState();state.open=!!open;
 if(!state.open){
  for(const item of state.items)if(item.job&&!['done','error'].includes(item.status))api('training-translate',{action:'cancel',client_id:state.client,id:item.job}).catch(()=>{});
  // What was looked up and what was written goes with it (11.12.2026): the panel is built once, so its field is emptied.
  state.items=[];state.tip=null;
  const input=trainingState.root?.querySelector?.('#trainingTranslateInput');if(input){input.value='';trainingTranslateResize(input)}
 }else if(!trainingLanguage(trainingState.active?.subject))trainingPrepareTerms(trainingCurrentLines());
 trainingPaintTranslate();
 if(state.open)trainingState.root?.querySelector('#trainingTranslateInput')?.focus?.({preventScroll:true});else if(focus)trainingFocusComposer();
}
// Without AI only a single word can be looked up: a sentence stays in its field until it can be asked about.
function trainingTranslateTakes(text,desk=trainingDesk){
 if(trainingOnline()||trainingDictionaryWord(desk.subject,text))return true;
 toast('Forbind AI for at få hjælp.');return false;
}
function trainingTranslateSubmit(){
 const input=trainingState.root?.querySelector('#trainingTranslateInput'),text=String(input?.value||'').trim();if(!text||!trainingTranslateTakes(text))return;
 if(input){input.value='';trainingTranslateResize(input)}
 trainingTranslateState().tip=null;trainingTranslate(text);
}
// desk: where the answer is kept and drawn (trainingDesk: Træning's panel, in the open conversation's subject).
async function trainingTranslate(text,item=null,{dictionary=true,desk=trainingDesk}={}){
 const subject=desk.subject,session=desk.session,state=desk.state,value=String(text||'').trim();if(!subject||!value)return;
 const explaining=trainingHelpKind(subject)==='explain';
 // A single word in a subject with a dictionary is looked up in it first; that needs no AI.
 const lookup=dictionary&&trainingDictionaryWord(subject,value);
 if(!lookup&&!trainingOnline()){toast('Forbind AI for at få hjælp.');return}
 // An item belongs to the subject it was asked in: the panel shows the open subject's own.
 if(item)Object.assign(item,{status:'queued',kind:'',error:'',job:'',subject,login:''});else{item={key:trainingUuid(),text:value,status:'queued',subject};state.items=[item,...state.items].slice(0,6)}
 desk.paint();
 if(lookup&&await trainingDictionaryLookup(item,subject,value,desk))return desk.paint();
 if(!trainingOnline()){Object.assign(item,{status:'error',kind:'',error:'Forbind AI for at få hjælp.'});return desk.paint()}
 try{
  let job=await api('training-translate',{action:'start',client_id:state.client,session_id:session,subject,text:value},30000);
  // Asked after until it is done. Closing the panel (also while the job was started and had no id to stop yet),
  // leaving Træning or a newer translation ends the wait, and the job on the server with it.
  const stopped=()=>!state.open||!state.items.includes(item)||item.status==='error';
  while(job&&['queued','running'].includes(job.status)){
   item.job=job.id;if(!stopped())await new Promise(resolve=>setTimeout(resolve,150));
   if(stopped()){api('training-translate',{action:'cancel',client_id:state.client,id:job.id}).catch(()=>{});return}
   job=await api('training-translate',{action:'status',client_id:state.client,id:job.id},15000);
  }
  if(job?.status==='done')Object.assign(item,{status:'done',kind:job.kind||'translate',translation:String(job.translation||''),explanation:String(job.explanation||''),direction:job.direction,context_note:String(job.context_note||''),examples:Array.isArray(job.examples)?job.examples:[]});
  else Object.assign(item,{status:'error',error:job?.status==='cancelled'?(explaining?'Forklaringen blev stoppet.':'Oversættelsen blev stoppet.'):String(job?.error||(explaining?'Kunne ikke forklare. Prøv igen.':'Kunne ikke oversætte. Prøv igen.'))});
 }catch(error){Object.assign(item,{status:'error',error:error.message})}
 desk.paint();
}
// Ordbogen.com (lectio_core/training/dictionary_lookup.py): a single word in Spansk is looked up in the student's own
// dictionary, signed in with the student's own login, and the dictionary's entry is shown as it is, without a model.
// A sentence, a question or a word the dictionary does not have is translated by the model as before.
function trainingDictionaryWord(subject,text){
 const words=String(text||'').trim().split(/\s+/).filter(Boolean);
 return trainingDictionarySubject(subject)&&words.length>=1&&words.length<=2&&String(text).length<=48;
}
// True when the dictionary has answered for the item (found, not found, needs login, an error); false: the model translates.
async function trainingDictionaryLookup(item,subject,text,desk=trainingDesk){
 const state=desk.state;let result;
 Object.assign(item,{status:'working',kind:'dictionary'});desk.paint();
 try{result=await api('training-translate',{action:'dictionary',client_id:state.client,subject,text},20000)}
 catch(error){Object.assign(item,{status:'error',kind:'dictionary-error',error:error.message||'Kunne ikke nå Ordbogen.com.'});return true}
 if(!state.items.includes(item))return true;
 const status=String(result?.status||'');
 // Only the dictionary's own answers are shown as such; skip (a sentence) or anything else goes to the model as before.
 if(!['found','none','login','access','error'].includes(status)){item.kind='';return false}
 item.login_url=String(result.login_url||'');item.word=String(result.word||text);item.dictionary=String(result.dictionary||'Ordbogen.com');
 if(status==='found'){Object.assign(item,{status:'done',kind:'dictionary',entries:Array.isArray(result.entries)?result.entries:[],open:item.open||{}});trainingDictionaryPrefetch(item.entries)}
 else if(status==='none')Object.assign(item,{status:'done',kind:'dictionary-none',suggestions:Array.isArray(result.suggestions)?result.suggestions:[]});
 else if(status==='login'||status==='access')Object.assign(item,{status:'done',kind:'dictionary-login',access:status==='access'});
 else Object.assign(item,{status:'error',kind:'dictionary-error',error:String(result.message||'Ordbogen.com kunne ikke slå ordet op. Prøv igen.')});
 return true;
}
// "Log ind på Ordbogen.com": the app's own login window (native/MaterialLogin.swift), or a browser window of its own
// when the page is opened outside the app. The student signs in there; the app types nothing. The word is looked up
// again as soon as the window is done.
async function trainingDictionaryLogin(item,desk=trainingDesk){
 const state=desk.state;if(item.login)return;
 let native=null;try{native=globalThis.webkit?.messageHandlers?.lectioMaterialLogin||null}catch{}
 item.login='opening';desk.paint();
 let result;
 try{result=await api('lectio-dictionary-login',native?{native:true}:{},60000)}
 catch(error){item.login='';toast(error.message||'Login-vinduet kunne ikke åbnes.');return desk.paint()}
 const url=String(result?.url||item.login_url||'');
 if(result?.native&&native)try{native.postMessage({action:'open',url,module_url:'',title:'Ordbogen.com'})}catch{}
 item.login='window';desk.paint();
 const waiting=item.waiting=trainingUuid(),until=Date.now()+15*60*1000;
 while(Date.now()<until){
  await new Promise(resolve=>setTimeout(resolve,1500));
  if(!state.open||!state.items.includes(item)||item.waiting!==waiting||item.login!=='window')return;
  let progress=null;try{progress=await api('lectio-material-login-progress',{url},15000)}catch{}
  if(progress?.done){if(progress.error)toast(progress.error);break}
 }
 if(item.waiting!==waiting||!state.items.includes(item))return;
 item.login='';item.waiting='';
 return trainingTranslate(item.text,item,{desk});
}
// A pronunciation: fetched through the app (the page may only play its own sounds), kept for the next press. The first
// entry's sound is fetched as soon as the word is found, so a press on it plays at once.
const trainingDictionarySounds=new Map();
const TRAINING_DICTIONARY_SOUND_ICON='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 9.5v5h3.5L12 18.5v-13L7.5 9.5z"/><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/></svg>';
function trainingDictionarySound(name){
 if(!/^[lt]_[0-9a-f]{32}\.(?:wav|mp3)$/.test(String(name||'')))return Promise.reject(Error('Ukendt udtale.'));
 if(!trainingDictionarySounds.has(name))trainingDictionarySounds.set(name,api('training-translate',{action:'dictionary-sound',client_id:trainingTranslateState().client,sound:name},20000).then(reply=>{const data=String(reply?.data||'');if(!data.startsWith('data:audio/'))throw Error('Udtalen kunne ikke hentes.');return data}).catch(error=>{trainingDictionarySounds.delete(name);throw error}));
 return trainingDictionarySounds.get(name);
}
// The sound fetched first: a Danish word's first translation (shown at once), else a Spanish word's own.
function trainingDictionaryPrefetch(entries){
 const first=entries?.[0],sound=first?.direction==='to_danish'?first.sound:first?.meanings?.[0]?.translations?.[0]?.sound;
 if(sound)trainingDictionarySound(sound).catch(()=>{});
}
async function trainingDictionaryPlay(name){
 try{await new Audio(await trainingDictionarySound(name)).play()}catch(error){toast(error?.message&&!/NotAllowed/i.test(error.name||'')?error.message:'Udtalen kunne ikke afspilles.')}
}
// A word in the foreign language without its own recording on Ordbogen.com is read by the computer's voice for the
// language (Mónica on a Mac), so every Spanish word has its speaker (5.12.2026). Only where the page can speak.
function trainingDictionaryCanSpeak(){try{return typeof speechSynthesis!=='undefined'&&typeof SpeechSynthesisUtterance!=='undefined'}catch{return false}}
function trainingDictionarySoundHtml(name,word,lang=''){
 if(name)return `<button type="button" class="tr-dict-sound" data-training-dictionary-sound="${esc(name)}" aria-label="Hør udtalen af ${esc(word)}" title="Hør udtalen">${TRAINING_DICTIONARY_SOUND_ICON}</button>`;
 if(lang&&word&&trainingDictionaryCanSpeak())return `<button type="button" class="tr-dict-sound" data-training-dictionary-speak="${esc(word)}" data-speak-lang="${esc(lang)}" aria-label="Hør udtalen af ${esc(word)}" title="Hør udtalen (computerens stemme)">${TRAINING_DICTIONARY_SOUND_ICON}</button>`;
 return '';
}
const TRAINING_SPEECH_LANGUAGES={es:'es-ES',en:'en-GB',de:'de-DE',fr:'fr-FR',da:'da-DK'};
function trainingDictionarySpeak(text,lang){
 try{
  const synth=speechSynthesis,tag=TRAINING_SPEECH_LANGUAGES[lang]||String(lang||''),own=voice=>String(voice.lang||'').replace('_','-').toLowerCase();
  // Mónica when the Mac has her; else the system's own voice for the language (the list begins with Eddy, Grandma …).
  const voice=(synth.getVoices?.()||[]).find(voice=>own(voice).startsWith(String(lang).toLowerCase())&&String(voice.name||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().startsWith('monica'));
  const say=new SpeechSynthesisUtterance(String(text||''));say.lang=tag;if(voice)say.voice=voice;say.rate=.9;
  synth.cancel();synth.speak(say);
 }catch{toast('Udtalen kunne ikke afspilles.')}
}
// A gender as the dictionary writes it beside a Spanish word: f. (hunkøn) and m. (hankøn), the whole word when the
// pointer rests on it. Any other gender stands as the site gives it.
const TRAINING_DICTIONARY_GENDERS={hunkøn:'f.',hankøn:'m.'};
function trainingDictionaryGenderHtml(gender){
 return String(gender||'').split(/\s*,\s*/).filter(Boolean).map(word=>{const short=TRAINING_DICTIONARY_GENDERS[word.toLowerCase()];return short?`<abbr class="tr-dict-gender" title="${esc(word)}">${short}</abbr>`:`<span class="tr-dict-gender">${esc(word)}</span>`}).join('');
}
// One form of the conjugation table: the verb itself marked, what stands before and after it (me, ¡no te … !) plain.
function trainingDictionaryForm(variant){return `${esc(variant?.before||'')}<strong>${esc(variant?.form||'')}</strong>${esc(variant?.after||'')}`}
// The conjugation table, built only while it is open (a Danish verb carries one for each Spanish translation).
function trainingDictionarySchemeHtml(scheme,lang){
 const forms=(scheme?.forms||[]).map(form=>`<span><small>${esc(form.label)}</small> <span lang="${lang}">${(form.variants||[]).map(trainingDictionaryForm).join(' / ')}</span></span>`).join('');
 const blocks=(scheme?.blocks||[]).map(block=>`<section class="tr-dict-block"><h5>${esc(block.title)}</h5><div class="tr-dict-table-wrap"><table class="tr-dict-table"><thead><tr><th scope="col"><span class="sr-only">Person</span></th>${(block.tenses||[]).map(tense=>`<th scope="col">${esc(tense.name)}${tense.note?`<small>${esc(tense.note)}</small>`:''}</th>`).join('')}</tr></thead><tbody>${(block.rows||[]).map(row=>`<tr><th scope="row" lang="${lang}">${esc(row.person)}</th>${(row.cells||[]).map(cell=>`<td lang="${lang}">${(cell||[]).map(trainingDictionaryForm).join('<br>')||'–'}</td>`).join('')}</tr>`).join('')}</tbody></table></div></section>`).join('');
 return `<div class="tr-dict-scheme">${forms?`<p class="tr-dict-forms">${forms}</p>`:''}${blocks}</div>`;
}
function trainingDictionarySchemeButton(item,path,label){
 const open=!!item.open?.[path];
 return `<button type="button" class="tr-dict-scheme-toggle" data-training-dictionary-scheme="${esc(item.key)}|${esc(path)}" aria-expanded="${open}">${trainingHubIcon('chevron')}<span>${esc(label)}</span></button>`;
}
// One article as Ordbogen.com shows it (5.12.2026): the word, then each translation as a point of its own, bold, with
// its gender (f./m.), its speaker and its example under it, the Danish in italics:
//   • casa  f.  🔊
//     La casa es roja
//     Huset er rødt
// Gender and speaker belong to the Spanish words only: a Danish word has neither (no "intetkøn", no speaker at "hus").
// Each translation is a word to press: it is looked up in its turn, as on the site. direction: the "Dansk → Spansk"
// line, only when one answer holds articles both ways. part: 'all'; 'first' (only the first translation, the most
// obvious one, with its example); 'rest' (everything else: the word itself, its word class and inflections, the other
// translations; what the arrow opens).
function trainingDictionaryEntryHtml(entry,language,item={key:'',open:{}},index=0,direction=false,part='all'){
 const toDanish=entry.direction==='to_danish',from=toDanish?language.lang:'da',to=toDanish?'da':language.lang,foreign=trainingCapital(language.name);
 const tags=[entry.wordclass,...(entry.labels||[])].filter(Boolean).map(text=>`<span class="tr-dict-tag">${esc(text)}</span>`).join('');
 const facts=[entry.inflections?`<span><small>Bøjning</small> <span lang="${from}">${esc(entry.inflections)}</span></span>`:'',
  (entry.spellings||[]).length?`<span><small>Også</small> <span lang="${from}">${esc(entry.spellings.join(', '))}</span></span>`:'',
  entry.abbreviation?`<span><small>Forkortelse for</small> <span lang="${from}">${esc(entry.abbreviation)}</span></span>`:''].filter(Boolean).join('');
 const path='e'+index,scheme=entry.scheme?trainingDictionarySchemeButton(item,path,'Bøjningsskema')+(item.open?.[path]?trainingDictionarySchemeHtml(entry.scheme,language.lang):''):'';
 const pair=example=>`<li><span class="tr-dict-example" lang="${language.lang}">${esc(example.foreign)}</span><span class="tr-dict-example-da" lang="da">${esc(example.danish)}</span></li>`;
 const examplesHtml=(list,label)=>list.length?`<ul class="tr-dict-examples" aria-label="${label}">${list.map(pair).join('')}</ul>`:'';
 const point=(t,m,k)=>{
  const where=`${path}m${m}t${k}`,table=t.scheme?trainingDictionarySchemeButton(item,where,'Bøjningsskema for '+t.text)+(item.open?.[where]?trainingDictionarySchemeHtml(t.scheme,language.lang):''):'';
  const notes=`${t.explanation?`<small class="tr-dict-explain">(${esc(t.explanation)})</small>`:''}${(t.labels||[]).map(label=>`<small class="tr-dict-explain">${esc(label)}</small>`).join('')}${t.comment?`<small class="tr-dict-explain">(${esc(t.comment)})</small>`:''}${t.inflections?`<small lang="${to}">(${esc(t.inflections)})</small>`:''}`;
  const spanish=toDanish?'':`${trainingDictionaryGenderHtml(t.gender)}${trainingDictionarySoundHtml(t.sound,t.text,language.lang)}`;
  return `<li class="tr-dict-point"><p class="tr-dict-line"><button type="button" class="tr-dict-lookup" data-training-dictionary-word="${esc(t.text)}" lang="${to}" title="Slå ${esc(t.text)} op">${esc(t.text)}</button>${spanish}${notes}</p>${table}${examplesHtml(t.examples||[],'Eksempel')}</li>`;
 };
 // An answer from before the examples followed their own translation keeps them under the meaning.
 const shared=meaning=>(meaning.translations||[]).some(t=>Array.isArray(t.examples))?'':examplesHtml(meaning.examples||[],'Eksempler');
 const meaningHtml=(meaning,m,skip=0)=>{
  const points=(meaning.translations||[]).slice(skip).map((t,k)=>point(t,m,k+skip)).join('');
  return `${meaning.definition?`<p class="tr-dict-definition">${esc(meaning.definition)}</p>`:''}${points?`<ul class="tr-dict-points">${points}</ul>`:''}`;
 };
 const meanings=entry.meanings||[],many=meanings.length>1;
 const head=`${direction?`<p class="tr-translate-dir">${toDanish?foreign:'Dansk'} → ${toDanish?'Dansk':foreign}</p>`:''}<p class="tr-dict-head"><strong class="tr-dict-headword" lang="${from}">${esc(entry.headword)}</strong>${toDanish?`${trainingDictionaryGenderHtml(entry.gender)}${trainingDictionarySoundHtml(entry.sound,entry.headword,language.lang)}`:''}${tags}</p>${facts?`<p class="tr-dict-facts">${facts}</p>`:''}${entry.comment?`<p class="tr-dict-definition">${esc(entry.comment)}</p>`:''}${scheme}`;
 const phrases=(entry.phrases||[]).length?`<p class="tr-dict-label">Udtryk</p><ul class="tr-dict-examples tr-dict-phrases" aria-label="Udtryk">${entry.phrases.map(phrase=>`<li><span class="tr-dict-example" lang="${language.lang}">${esc(phrase.foreign)}</span><span class="tr-dict-example-da" lang="da">${esc(phrase.danish)}</span></li>`).join('')}</ul>`:'';
 const context=(entry.context||[]).map(text=>`<li><span class="tr-translate-foreign" lang="${to}">${esc(text)}</span></li>`).join('');
 const tail=`${phrases}${context?`<p class="tr-dict-label">Konteksteksempler</p><ul class="tr-translate-examples" aria-label="Konteksteksempler">${context}</ul>`:''}`;
 const list=(items,start=1)=>items?`<ol class="tr-dict-meanings${many?'':' is-single'}"${start>1?` start="${start}"`:''}>${items}</ol>`:'';
 const first=meanings[0]?.translations?.[0];
 if(part==='first')return `<section class="tr-dict-entry">${first?`<ul class="tr-dict-points">${point(first,0,0)}</ul>`:head}</section>`;
 if(part==='rest'){
  if(!first)return '';
  // The first meaning without its first translation; when nothing of it is left, the numbers go on from 2.
  const opening=meaningHtml(meanings[0],0,1)+shared(meanings[0]);
  const items=(opening?`<li class="tr-dict-meaning">${opening}</li>`:'')+meanings.slice(1).map((meaning,i)=>`<li class="tr-dict-meaning">${meaningHtml(meaning,i+1)}${shared(meaning)}</li>`).join('');
  return `<section class="tr-dict-entry tr-dict-more-of">${head}${list(items,opening?1:2)}${tail}</section>`;
 }
 return `<section class="tr-dict-entry">${head}${list(meanings.map((meaning,m)=>`<li class="tr-dict-meaning">${meaningHtml(meaning,m)}${shared(meaning)}</li>`).join(''))}${tail}</section>`;
}
function trainingDictionaryItemHtml(item,language){
 // No "Ordbogen.com" line under the answer (5.12.2026): the panel is Ordbogen already.
 const source=`<p class="tr-translate-source">${esc(item.text)}</p>`;
 const ai=`<button type="button" class="tr-translate-again" data-training-dictionary-ai="${esc(item.key)}">${trainingHubIcon('translate')}<span>Oversæt med AI</span></button>`;
 if(item.status==='error')return `<article class="tr-translate-item tr-dict is-error">${source}<p class="tr-translate-error">${esc(item.error)}</p><div class="tr-dict-actions"><button type="button" class="tr-translate-again" data-training-translate-again="${esc(item.key)}">${trainingHubIcon('refresh')}<span>Prøv igen</span></button>${ai}</div></article>`;
 if(item.status!=='done')return `<article class="tr-translate-item tr-dict is-working" aria-busy="true">${source}<p class="tr-translate-wait"><span class="tr-lookup-ring" aria-hidden="true"></span><span>Slår op i Ordbogen.com …</span></p></article>`;
 if(item.kind==='dictionary-login'){
  const text=item.login==='window'?'Log ind i vinduet, der er åbnet. Ordet slås op, så snart du er logget ind. Lukker vinduet ikke selv, så tryk Jeg er logget ind.':item.access?'Dit login på Ordbogen.com har ikke adgang til den spanske ordbog. Log ind med et andet login, fx skolens UNI-login.':'Ordet slås op i Ordbogen.com med dit eget login. Log ind én gang, så husker appen det.';
  const button=item.login==='window'?`<button type="button" class="btn primary tr-dict-login" data-training-dictionary-done="${esc(item.key)}">Jeg er logget ind</button>`:`<button type="button" class="btn primary tr-dict-login" data-training-dictionary-login="${esc(item.key)}"${item.login?' disabled':''}>${item.login==='opening'?'Åbner …':'Log ind på Ordbogen.com'}</button>`;
  return `<article class="tr-translate-item tr-dict">${source}<p class="tr-translate-note">${esc(text)}</p><div class="tr-dict-actions">${button}${ai}</div></article>`;
 }
 if(item.kind==='dictionary-none'){
  const suggestions=(item.suggestions||[]).map(word=>`<button type="button" class="tr-dict-suggestion" data-training-dictionary-word="${esc(word)}" lang="${language.lang}">${esc(word)}</button>`).join('');
  return `<article class="tr-translate-item tr-dict">${source}<p class="tr-translate-note">${esc(item.word||item.text)} står ikke i ordbogen.${suggestions?' Mente du:':''}</p>${suggestions?`<div class="tr-dict-suggestions">${suggestions}</div>`:''}<div class="tr-dict-actions">${ai}</div></article>`;
 }
 // Found: the first translation; everything else lies behind the arrow until it is pressed (5.12.2026).
 const entries=item.entries||[],both=new Set(entries.map(entry=>entry.direction)).size>1;
 if(!entries.length)return `<article class="tr-translate-item tr-dict">${source}</article>`;
 const rest=trainingDictionaryEntryHtml(entries[0],language,item,0,both,'rest')+entries.slice(1).map((entry,index)=>trainingDictionaryEntryHtml(entry,language,item,index+1,both)).join('');
 const open=!!item.open?.more,more=rest?`<button type="button" class="tr-dict-more" data-training-dictionary-more="${esc(item.key)}" aria-expanded="${open}">${trainingHubIcon('chevron')}<span>${open?'Vis mindre':'Vis mere'}</span></button>${open?`<div class="tr-dict-rest">${rest}</div>`:''}`:'';
 return `<article class="tr-translate-item tr-dict">${trainingDictionaryEntryHtml(entries[0],language,item,0,both,'first')}${more}</article>`;
}
// Presses around the chat field: the chat field itself while a box waits for the answer, and the translator.
function trainingDockClick(event,root){
 const find=selector=>{const node=event.target.closest?.(selector);return node&&root.contains(node)?node:null};
 // The pencil opens the chat field over the exercise, and pressed again it puts it away, as the field's own × does.
 if(find('[data-training-composer-close]')){trainingComposerClose();return true}
 if(find('[data-training-tuck-chat]')){if(trainingComposerClosable()){trainingComposerClose();return true}trainingComposerOpen();root.querySelector('#trainingInput')?.focus?.({preventScroll:true});return true}
 if(find('[data-training-tuck-attach]')){root.querySelector('#trainingFiles')?.click?.();return true}
 // The model: the chat field opens with its list of models.
 if(find('[data-training-tuck-model]')){trainingComposerOpen();root.querySelector('.tr-select-model .picker-button')?.click?.();return true}
 if(find('[data-training-translate-toggle]')){trainingTranslateOpen(!trainingTranslateShown());return true}
 if(find('[data-training-translate-close]')){trainingTranslateOpen(false);return true}
 if(find('[data-training-translate-go]')){trainingTranslateSubmit();return true}
 const state=trainingTranslateState(),term=find('[data-training-term]');
 if(term){const at=term.dataset.trainingWordAt,lines=trainingCurrentLines();state.tip=state.tip?.at===at?null:{at,word:term.dataset.trainingTerm,sig:JSON.stringify(lines)};trainingPaintTranslate();return true}
 const again=find('[data-training-word-again]');
 if(again){const lines=trainingCurrentLines(),word=again.dataset.trainingWordAgain;lines.forEach((line,index)=>{const entry=state.explained.get(trainingWordKey(lines,word,index));if(entry)entry.retry=true});trainingQueueWords(lines,[word]);trainingPaintTranslate();return true}
 if(state.tip&&find('#trainingTranslate')&&!find('.tr-word-tip')){state.tip=null;trainingPaintTranslate()}
 if(find('[data-training-dictionary-word]'))state.tip=null;
 return trainingDictionaryClick(find);
}
// The presses on the translator's answers (Prøv igen, the dictionary's login, Oversæt med AI, Bøjningsskema, the
// pronunciation, Vis mere, a word to look up), on Træning's panel or another page's desk (Billedbeskrivelser). find:
// the pressed element's nearest match of a selector. True when the press was one of these.
function trainingDictionaryClick(find,desk=trainingDesk){
 const state=desk.state,item=key=>state.items.find(item=>item.key===key);
 const retry=find('[data-training-translate-again]');
 if(retry){const found=item(retry.dataset.trainingTranslateAgain);if(found){found.waiting='';found.login='';trainingTranslate(found.text,found,{desk})}return true}
 const login=find('[data-training-dictionary-login]');
 if(login){const found=item(login.dataset.trainingDictionaryLogin);if(found)trainingDictionaryLogin(found,desk);return true}
 // "Jeg er logget ind": the app's login window hands over what it holds and closes (as "Færdig" for a material), and the word is looked up.
 const done=find('[data-training-dictionary-done]');
 if(done){const found=item(done.dataset.trainingDictionaryDone);if(found){found.waiting='';found.login='';Promise.resolve(typeof materialLoginHandOver==='function'?materialLoginHandOver():null).catch(()=>{}).then(()=>trainingTranslate(found.text,found,{desk}))}return true}
 const ai=find('[data-training-dictionary-ai]');
 if(ai){const found=item(ai.dataset.trainingDictionaryAi);if(found){found.waiting='';found.login='';trainingTranslate(found.text,found,{dictionary:false,desk})}return true}
 const scheme=find('[data-training-dictionary-scheme]');
 if(scheme){const [key,path]=scheme.dataset.trainingDictionaryScheme.split('|'),found=item(key);if(found&&path){found.open={...(found.open||{}),[path]:!found.open?.[path]};desk.paint()}return true}
 const sound=find('[data-training-dictionary-sound]');
 if(sound){trainingDictionaryPlay(sound.dataset.trainingDictionarySound);return true}
 const more=find('[data-training-dictionary-more]');
 if(more){const found=item(more.dataset.trainingDictionaryMore);if(found){found.open={...(found.open||{}),more:!found.open?.more};desk.paint()}return true}
 const speak=find('[data-training-dictionary-speak]');
 if(speak){trainingDictionarySpeak(speak.dataset.trainingDictionarySpeak,speak.dataset.speakLang);return true}
 const suggestion=find('[data-training-dictionary-word]');
 if(suggestion){trainingTranslate(suggestion.dataset.trainingDictionaryWord,null,{desk});return true}
 return false;
}
// What a pane beside the conversation is taken by (training-panes.js).
function trainingPaneHead(name){return typeof trainingPaneGrip==='function'?trainingPaneGrip(name):''}
function trainingShellHtml(){
 const icon=trainingHubIcon;
 return `<section class="training-shell" data-view="${esc(trainingState.view||'home')}" aria-label="Faglig træning">
 <aside class="tr-rail" id="trainingHistory" aria-label="Samtaler og eksamenssæt">
  <header class="tr-rail-head"><h2>Træning</h2><button type="button" class="tr-icon" id="trainingHistoryClose" aria-label="Skjul sidepanelet" title="Skjul sidepanelet">${icon('sidebar')}</button></header>
  <div class="tr-rail-actions"><button type="button" class="tr-rail-action" data-tr-back-chat>${icon('chat')}<span>Tilbage til Chat</span></button><button type="button" class="tr-rail-action" id="trainingNew">${icon('compose')}<span>Ny samtale</span></button><div class="tr-rail-pair"><button type="button" class="tr-rail-action" id="trainingHome">${icon('folder')}<span>Eksamenssæt</span></button><button type="button" class="tr-rail-toggle" id="trainingSetsToggle" data-tr-sets-toggle aria-expanded="false" aria-controls="trainingRailSets" aria-label="Vis dine tidligere sæt" title="Dine tidligere sæt" hidden>${icon('chevron')}</button></div><div class="tr-rail-sets" id="trainingRailSets" hidden></div><button type="button" class="tr-rail-action" id="trainingOwn" data-tr-own>${icon('camera')}<span>Mine opgaver</span></button><input type="file" id="trainingOwnFiles" multiple accept="image/*,.heic,.heif" hidden></div>
  <label class="tr-rail-search" data-no-word-help>${icon('search')}<span class="sr-only">Søg i samtaler og eksamenssæt</span><input type="search" id="trainingSearch" placeholder="Søg" autocomplete="off" spellcheck="false"></label>
  <nav class="tr-rail-list" id="trainingHistoryList" aria-label="Eksamenssæt og samtaler"></nav>
 </aside>
 <button type="button" class="tr-rail-backdrop" id="trainingHistoryBackdrop" aria-label="Luk sidepanelet" hidden></button>
 <div class="tr-main">
  <header class="tr-top"><button type="button" class="tr-icon" id="trainingHistoryToggle" aria-label="Vis sidepanelet" title="Vis sidepanelet" aria-controls="trainingHistory" aria-expanded="false">${icon('sidebar')}</button><button type="button" class="tr-icon" id="trainingNewQuick" aria-label="Ny samtale" title="Ny samtale">${icon('compose')}</button><h2 class="training-heading-hidden">Træning</h2><div class="tr-bar" id="trainingSessionBar" hidden></div></header>
  <div class="training-work"><div class="tr-stage" id="trainingStage">
   <div class="tr-scroll" id="trainingScroll" tabindex="0" aria-label="Træningssamtale">
    <div class="tr-library" id="trainingHub" hidden></div>
    <div class="tr-column"><div id="trainingWelcome" class="tr-welcome"></div><div id="trainingTask" class="tk" hidden></div><div id="trainingSetup" class="tr-setup" hidden></div><div id="trainingTopic" class="tr-setup" hidden></div><div id="trainingSchemePage" class="tr-setup" hidden></div><div id="trainingLevel" class="tr-setup" hidden></div><div id="trainingMistakes" class="tr-setup" hidden></div><div id="trainingMusic" class="tr-setup" hidden></div><div id="trainingSymbols" class="tr-setup" hidden></div><div id="trainingClasses" class="tr-setup" hidden></div><div id="trainingTenses" class="tr-setup" hidden></div><div id="trainingWords" class="tr-setup" hidden></div><div id="trainingSimilarTop" class="tk-similar-top" hidden></div><div id="trainingMessages" class="training-messages" role="log" aria-label="Beskeder" aria-live="polite" aria-relevant="additions text"></div><div class="tr-thinking" id="trainingThinking" role="status" hidden><span class="tr-thinking-mark" aria-hidden="true"><span class="tr-thinking-dot"></span></span><span class="tr-thinking-text" hidden></span><button type="button" class="tr-thinking-stop" id="trainingThinkingStop" aria-label="Stop svar" title="Stop svar" hidden><span aria-hidden="true"></span></button></div><div id="trainingChatError" class="tr-error" role="alert" hidden></div></div>
   </div>
   <div class="tr-dock"><button type="button" class="tr-jump" id="trainingJump" aria-label="Gå til nyeste besked" hidden>${icon('down')}</button>
    <section class="tr-translate" id="trainingTranslate" aria-label="Oversætter" hidden></section>
    <div class="tr-tuck" id="trainingTuck" role="toolbar" aria-label="Chat og hjælp" hidden><button type="button" class="tr-tuck-button" data-training-tuck-chat title="Spørg træningslæreren">${icon('chat')}<span>Spørg</span></button><button type="button" class="tr-tuck-button" data-training-translate-toggle aria-pressed="false" title="Oversæt" hidden>${icon('translate')}<span>Oversæt</span></button><button type="button" class="tr-tuck-button tr-tuck-icon" data-training-tuck-attach aria-label="Tilføj filer" title="Tilføj filer">${icon('plus')}</button><button type="button" class="tr-tuck-button tr-tuck-model" data-training-tuck-model title="Skift model"><span data-training-tuck-model-name></span>${icon('chevron')}</button></div>
    <form class="tr-composer" id="trainingForm"><button type="button" class="tr-icon tr-composer-close" data-training-composer-close aria-label="Tilbage til øvelsen" title="Tilbage til øvelsen (Esc)" hidden>${icon('close')}</button><div class="tr-attachments" id="trainingAttachments" aria-label="Vedhæftede filer" hidden></div><label class="sr-only" for="trainingInput">Din besked til træningen</label><textarea id="trainingInput" rows="1" maxlength="20000"></textarea>
     <div class="tr-composer-row"><button type="button" class="tr-icon tr-attach" id="trainingAttach" aria-label="Tilføj filer" title="Tilføj filer">${icon('plus')}</button><input type="file" id="trainingFiles" multiple accept=".pdf,.docx,.xlsx,.pptx,.txt,.md,.csv,.tsv,.png,.jpg,.jpeg,.webp" hidden><button type="button" class="tr-icon tr-attach tr-translate-button" data-training-translate-toggle aria-pressed="false" aria-label="Oversæt" title="Oversæt" hidden>${icon('translate')}</button>
      <div class="tr-composer-context"><label class="tr-select tr-select-subject"><span class="sr-only">Fag</span><select id="trainingSubject" aria-label="Fag"></select></label><label class="tr-select tr-select-mode"><span class="sr-only">Træningsform</span><select id="trainingMode" aria-label="Træningsform"></select></label><details class="tr-scope" id="trainingScope"><summary title="Brug kun materiale fra én dato">${icon('calendar')}<span id="trainingScopeLabel">Alle datoer</span></summary><div><label for="trainingDate">Brug kun materiale fra én dato</label><input type="date" id="trainingDate"><button type="button" id="trainingAllDates">Alle datoer</button></div></details></div>
      <div class="tr-composer-model"><label class="tr-select tr-select-model"><span class="sr-only">Model</span><select id="trainingModel" aria-label="Model"><option value="gpt-6.1-sol">GPT-6.1-Sol</option></select></label><label class="tr-select tr-select-effort"><span class="sr-only">Tænkeniveau</span><select id="trainingEffort" aria-label="Tænkeniveau"><option value="medium">Mellem</option></select></label></div>
      <button type="button" class="tr-stop" id="trainingStop" aria-label="Stop svar" hidden><span aria-hidden="true"></span></button><button type="submit" class="tr-send" id="trainingSend" aria-label="Send besked">${icon('up')}</button></div></form>
    <div class="tr-notice" id="trainingNotice" role="status" aria-live="polite" hidden></div>
    <div class="tr-below" id="trainingBelow" hidden></div>
   </div>
  </div><aside class="training-set-pane" id="trainingSetPane" aria-label="Eksamenssættet" hidden></aside>
   <aside class="tr-scheme" id="trainingScheme" data-scheme-slot="1" aria-label="Bøjningsskema" hidden></aside><aside class="tr-scheme" id="trainingScheme2" data-scheme-slot="2" aria-label="Bøjningsskema 2" hidden></aside><aside class="tr-scheme" id="trainingScheme3" data-scheme-slot="3" aria-label="Bøjningsskema 3" hidden></aside><aside class="tr-aside" id="trainingAside" aria-label="Spørg" hidden><header class="tr-aside-head">${trainingPaneHead('Spørg')}<span class="tr-aside-mark" aria-hidden="true">${icon('chat')}</span><h3>Spørg</h3><button type="button" class="tr-icon" data-tr-aside-close aria-label="Luk Spørg" title="Luk">${icon('close')}</button></header>
    <div class="tr-aside-list" id="trainingAsideList" role="log" aria-live="polite" aria-label="Spørgsmål og svar"></div><p class="tr-aside-error" id="trainingAsideError" role="alert" hidden></p>
    <form class="tr-aside-form" id="trainingAsideForm"><label class="sr-only" for="trainingAsideInput">Dit spørgsmål</label><textarea id="trainingAsideInput" rows="1" maxlength="4000" placeholder="Spørg om øvelsen …" spellcheck="true"></textarea><button type="submit" class="tr-aside-send" id="trainingAsideSend" aria-label="Send spørgsmål">${icon('up')}</button></form></aside></div>
 </div>
 <div class="tr-menu" id="trainingMenu" role="menu" data-no-word-help hidden></div>
</section>`;
}
function trainingPage(){
 if(!trainingState.root?.isConnected){
  // A visit begins on the start page, where the subject is chosen; a conversation or a set that was open stays open.
  trainingState.view=trainingState.active?.id?'chat':trainingState.active?.exam_set&&trainingState.view==='set'?'set':'subjects';
  // A set whose pictures were still being looked for is fetched anew too: its asking again stopped with the visit.
  for(const [id,found] of trainingState.tasks)if(found?.failed||found?.figures==='working'||found?.figures==='error')trainingState.tasks.delete(id);
  // Each visit asks once whether the forløb should be read again (the app decides: once a day).
  trainingState.topicAsked.clear();
  $('#content').innerHTML=trainingShellHtml();trainingState.root=$('#content .training-shell');trainingState.epoch++;trainingState.menu=null;
  trainingBind();
  // A question begun in Spørg stands there again.
  if(trainingState.aside.draft)trainingState.root.querySelector('#trainingAsideInput').value=trainingState.aside.draft;
  if(!trainingState.active){const restored=trainingState.restored;trainingState.active=trainingBlank(restored||{});if(trainingState.active.id)trainingState.view='chat'}
  trainingHydrateComposer();trainingLayout();trainingPaint({reset:true});trainingLoadIndex(true);trainingLoadModels();trainingLoadExams(true);trainingLoadOwn(true);if(typeof nytTilesLoad==='function')nytTilesLoad();
  const project=trainingState.fromChat;delete trainingState.fromChat;
  if(project)trainingGoHome({subject:project});
  else if(project==='')trainingShowSubjects();
  else if(trainingState.active.id)trainingOpen(trainingState.active.id,{focus:false});
 }else trainingPaint();
 trainingSchedulePoll();trainingScheduleIndexStatus();
}
function trainingLeave(){
 if(typeof trainingVoiceClose==='function')trainingVoiceClose();
 if(typeof trainingMusicStop==='function')trainingMusicStop();
 const session=trainingState.active;trainingCaptureComposer(session);
 trainingStopTextFlows();trainingCloseMenu();
 if(session?.id)trainingFlushSave(session.id).catch(()=>{});
 trainingPersistActive();trainingState.epoch++;clearTimeout(trainingState.pollTimer);trainingState.pollTimer=null;clearTimeout(trainingState.indexTimer);trainingState.indexTimer=null;trainingState.sidebarOpen=false;
 for(const timer of trainingState.topicTimers.values())clearTimeout(timer);trainingState.topicTimers.clear();
 // The help panel's and the task form's waits stop with the page too (they went on asking after it was left).
 clearTimeout(trainingState.aside?.timer);if(trainingState.aside)Object.assign(trainingState.aside,{timer:null,asked:false,draft:trainingState.root?.querySelector?.('#trainingAsideInput')?.value||''});clearTimeout(trainingState.formTimer);trainingState.formTimer=null;trainingState.formWait='';
 // The translator closes as a press outside it closes it, and what it waits for is stopped on the server (left by the
 // keyboard, or from a set's page where it is hidden, it went on asking after it every 0.35 s).
 if(trainingState.translate?.open)trainingTranslateOpen(false,{focus:false});
}
function trainingHydrateComposer(){
 const input=trainingState.root?.querySelector('#trainingInput');if(!input)return;
 const draft=trainingCurrentDraft();if(input.value!==draft)input.value=draft;input.dataset.trainingDraftKey=trainingDraftKey();trainingResizeComposer();
}
function trainingResizeComposer(){const input=trainingState.root?.querySelector('#trainingInput');if(input){input.style.height='auto';input.style.height=Math.min(220,Math.max(26,input.scrollHeight))+'px'}}
function trainingFocusComposer(){if(['sets','own'].includes(trainingState.view))return;if(trainingComposerTucked()&&trainingFocusWrite())return;trainingState.root?.querySelector('#trainingInput')?.focus({preventScroll:true})}
// The side panel stands beside the conversation in a wide window. In a narrow one (or with a set beside the
// conversation) it lies over the page instead and closes again when something is chosen.
function trainingLayout(){
 const root=trainingState.root;if(!root)return;
 const width=Number(root.clientWidth)||0,narrow=width>0&&width<(trainingSplitOn()?1240:860);
 if(narrow!==!!trainingState.narrow){trainingState.narrow=narrow;trainingState.sidebarOpen=false}
 trainingPaintRail();
}
function trainingRailShown(){return trainingState.narrow?!!trainingState.sidebarOpen:trainingState.rail!==false}
function trainingPaintRail(){
 const root=trainingState.root;if(!root)return;
 const shown=trainingRailShown(),over=!!trainingState.narrow&&shown;
 root.classList?.toggle('is-narrow',!!trainingState.narrow);root.classList?.toggle('rail-open',shown);root.classList?.toggle('history-open',over);
 const backdrop=root.querySelector('#trainingHistoryBackdrop');if(backdrop)backdrop.hidden=!over;
 root.querySelector('#trainingHistoryToggle')?.setAttribute('aria-expanded',String(shown));
}
function trainingSetHistoryOpen(open){
 const root=trainingState.root;if(!root)return;
 if(trainingState.narrow)trainingState.sidebarOpen=!!open;else{trainingState.sidebarOpen=false;trainingState.rail=!!open;trainingStore('rail',!!open)}
 trainingPaintRail();
 if(open)root.querySelector('#trainingNew').focus({preventScroll:true});else root.querySelector('#trainingHistoryToggle').focus({preventScroll:true});
}
// Choosing something in the panel that lies over the page puts the panel away.
function trainingCloseOverlay(){if(trainingState.sidebarOpen){trainingState.sidebarOpen=false;trainingPaintRail()}}
function trainingBind(){
 const root=trainingState.root,input=root.querySelector('#trainingInput');
 trainingBindSplit(root);
 root.querySelector('#trainingNew').onclick=()=>trainingShowSubjects();root.querySelector('#trainingNewQuick').onclick=()=>trainingShowSubjects();
 const home=root.querySelector('#trainingHome');if(home)home.onclick=()=>trainingShowSets();
 trainingBindOwn(root);
 root.querySelector('#trainingHistoryToggle').onclick=()=>trainingSetHistoryOpen(!trainingRailShown());
 root.querySelector('#trainingHistoryClose').onclick=()=>trainingSetHistoryOpen(false);root.querySelector('#trainingHistoryBackdrop').onclick=()=>trainingSetHistoryOpen(false);
 const search=root.querySelector('#trainingSearch');if(search)search.oninput=()=>{trainingState.search=String(search.value||'');trainingPaintHistory()};
 root.querySelector('#trainingSubject').onchange=event=>{const subject=event.target.value;trainingNewAsked(()=>trainingNew({subject},{restoreDraft:true}))};
 root.querySelector('#trainingMode').onchange=event=>trainingSettings({mode:event.target.value});
 root.querySelector('#trainingModel').onchange=event=>{const model=trainingState.catalog?.models?.find(model=>model.id===event.target.value);if(model)trainingSettings({model:model.id,reasoning_effort:trainingModelEffort(model)})};
 root.querySelector('#trainingEffort').onchange=event=>trainingSettings({reasoning_effort:event.target.value});
 root.querySelector('#trainingAttach').onclick=()=>root.querySelector('#trainingFiles').click();
 root.querySelector('#trainingFiles').onchange=event=>{const files=[...event.target.files];event.target.value='';trainingUpload(files)};
 root.querySelector('#trainingDate').onchange=event=>{const date=event.target.value;root.querySelector('#trainingScope').open=false;trainingNewAsked(()=>trainingNew({module_date:date}))};
 root.querySelector('#trainingAllDates').onclick=()=>{root.querySelector('#trainingScope').open=false;trainingNewAsked(()=>trainingNew({module_date:''}))};
 // The date choice closes as the other menus do: Escape, or a press outside it (13.12.2026: it stayed open over the field).
 const scope=root.querySelector('#trainingScope');
 if(scope)scope.onkeydown=event=>{if(event.key==='Escape'&&scope.open){event.preventDefault();event.stopPropagation();scope.open=false;scope.querySelector('summary')?.focus()}};
 if(!trainingBind.scopeOutside){trainingBind.scopeOutside=true;document.addEventListener?.('pointerdown',event=>{const open=document.querySelector('#trainingScope[open]');if(open&&!open.contains(event.target))open.open=false},true)}
 input.oninput=()=>{
  const hadText=!!trainingCurrentDraft().trim();
  trainingSetDraft(input.value);trainingResizeComposer();
  if(hadText!==!!input.value.trim())trainingPaintControls();
 };
 input.onkeydown=event=>{
  if(event.key==='Enter'&&!event.shiftKey&&!event.isComposing&&!event.altKey&&!event.ctrlKey&&!event.metaKey){event.preventDefault();trainingSend();return}
  // Escape puts the chat field away again while a box under the reply waits for the answer; what is written stays as the draft.
  if(event.key==='Escape'&&trainingComposerClosable()){event.preventDefault();event.stopPropagation();trainingComposerClose()}
 };
 root.querySelector('#trainingForm').onsubmit=event=>{event.preventDefault();trainingSend()};
 root.querySelector('#trainingAsideForm').onsubmit=event=>{event.preventDefault();trainingAsideSubmit()};
 // A click on the writing field's empty edge writes in it, as in any message field.
 root.querySelector('#trainingForm').onclick=event=>{if(event.target===event.currentTarget||event.target?.classList?.contains?.('tr-composer-row'))trainingFocusComposer()};
 root.querySelector('#trainingStop').onclick=()=>trainingCancel();
 // The stop beside the thinking, while the chat field is put away after an answer to an exercise (8.12.2026).
 const thinkingStop=root.querySelector('#trainingThinkingStop');if(thinkingStop)thinkingStop.onclick=()=>trainingCancel();
 root.querySelector('#trainingJump').onclick=()=>trainingScrollToBottom(true);
 const scroller=root.querySelector('#trainingScroll');
 scroller.onscroll=()=>{
  if(trainingState.menu)trainingCloseMenu();
  if(typeof requestAnimationFrame!=='function')return trainingPaintJump();
  if(!scroller.jumpFrame)scroller.jumpFrame=requestAnimationFrame(()=>{scroller.jumpFrame=0;if(root===trainingState.root)trainingPaintJump()});
 };
 root.oninput=event=>{if(event.target?.id==='trainingTranslateInput'){trainingTranslateResize(event.target);return}if(!trainingTaskInput(event))trainingExerciseInput(event)};
 root.onkeydown=event=>{
  if(trainingInPicture(event))return;
  // A corrected word in the student's answer is pressed with the keys too.
  if((event.key==='Enter'||event.key===' ')&&event.target?.classList?.contains?.('tk-marked-fix')){event.preventDefault();trainingWalkGo(Number(event.target.dataset.tkWalkStep));return}
  // In the boxes for an answer Enter sends, as in a chat; Shift+Enter is a new line.
  if(event.target?.id==='trainingTaskAnswer'){if(trainingSendKey(event)){event.preventDefault();trainingTaskCheck()}return}
  if(event.target?.id==='trainingAsideInput'){if(trainingSendKey(event)){event.preventDefault();trainingAsideSubmit()}else if(event.key==='Escape'){event.preventDefault();event.stopPropagation();trainingAsideOpen(false)}return}
  if(event.target?.dataset?.trainingRecall){if(trainingSendKey(event)){event.preventDefault();trainingTypedChoice(event.target.dataset.trainingRecall)}return}
  if(event.target?.dataset?.trainingWrite){if(trainingSendKey(event)){event.preventDefault();if(event.target.dataset.trDeskWrite){trainingDeskCheck(event.target.dataset.trDeskWrite);return}const text=trainingExerciseDraft(event.target.dataset.trainingWrite).text.trim();if(text&&!trainingState.active?.busy)trainingSend(text)}return}
  if(event.target?.id==='trainingTranslateInput'){
   if(trainingSendKey(event)){event.preventDefault();trainingTranslateSubmit()}
   else if(event.key==='Escape'){event.preventDefault();event.stopPropagation();const state=trainingTranslateState();if(state.tip){state.tip=null;trainingPaintTranslate()}else trainingTranslateOpen(false)}
   return;
  }
  // In a blank Enter goes on to the next blank, and from the last one it checks the answer.
  if(event.target?.dataset?.trainingBlank){
   if(event.key==='Enter'){event.preventDefault();const box=event.target.closest?.('[data-training-exercise]'),fields=[...(box?.querySelectorAll?.('[data-training-blank]')||[])],next=fields[fields.indexOf(event.target)+1];if(next)next.focus?.();else box?.querySelector?.('[data-training-fill-send]')?.click?.()}
   return;
  }
  const rename=event.target?.dataset?.trRename;
  if(rename&&event.key==='Enter'){event.preventDefault();trainingRenameCommit(rename,event.target.value);return}
  if(event.key==='Escape'&&trainingState.menu){event.preventDefault();event.stopPropagation();trainingCloseMenu(true);return}
  if(event.key==='Escape'&&trainingState.sidebarOpen){event.preventDefault();event.stopPropagation();trainingSetHistoryOpen(false)}
  if(event.key==='Tab'&&trainingState.sidebarOpen){const buttons=[...root.querySelector('#trainingHistory').querySelectorAll('button:not(:disabled),input')].filter(button=>button.getClientRects().length);if(event.shiftKey&&document.activeElement===buttons[0]){event.preventDefault();buttons.at(-1)?.focus()}else if(!event.shiftKey&&document.activeElement===buttons.at(-1)){event.preventDefault();buttons[0]?.focus()}}
 };
 root.addEventListener?.('mousemove',event=>{
  const field=event.target?.dataset?.trainingWrite!==undefined?event.target:null;
  if(field)trainingWriteTip(field,{x:event.clientX,y:event.clientY,caret:document.activeElement===field&&field.selectionStart===field.selectionEnd?field.selectionStart:undefined});
  else for(const tip of root.querySelectorAll?.('.training-write-tip[data-from="mouse"]:not([hidden])')||[])tip.hidden=true;
 });
 root.addEventListener?.('mouseover',event=>{const mark=event.target?.closest?.('.tr-mark');if(mark&&root.contains(mark))trainingReviewTip(mark,event.clientX,event.clientY)});
 root.addEventListener?.('focusin',event=>{if(event.target?.classList?.contains?.('tr-mark'))trainingReviewTip(event.target)});
 const caretTip=event=>{const field=event.target;if(field?.dataset?.trainingWrite!==undefined&&field.selectionStart===field.selectionEnd)trainingWriteTip(field,{caret:field.selectionStart})};
 root.addEventListener?.('keyup',caretTip);root.addEventListener?.('mouseup',caretTip);
 root.addEventListener?.('focusout',event=>{if(event.target?.dataset?.trainingWrite!==undefined){const tip=event.target.closest?.('[data-training-exercise]')?.querySelector?.('.training-write-tip');if(tip)tip.hidden=true}});
 root.addEventListener?.('scroll',event=>{const field=event.target;if(field?.dataset?.trainingWrite!==undefined){const box=field.closest?.('[data-training-exercise]'),layer=box?.querySelector?.('.training-write-marks'),tip=box?.querySelector?.('.training-write-tip');if(layer)layer.scrollTop=field.scrollTop;if(tip)tip.hidden=true}},true);
 if(typeof ResizeObserver!=='undefined'){trainingState.resize?.disconnect();trainingState.resize=new ResizeObserver(()=>trainingLayout());trainingState.resize.observe(root)}
 root.onclick=async event=>{
  if(trainingInPicture(event))return;
  const removeAttachment=event.target.closest('[data-training-attachment-remove]');if(removeAttachment&&root.contains(removeAttachment)){trainingRemoveAttachment(removeAttachment.dataset.trainingAttachmentRemove);return}
  const attachment=event.target.closest('[data-training-attachment-open]');if(attachment&&root.contains(attachment)){trainingOpenAttachment(attachment.dataset.trainingAttachmentOpen);return}
  if(trainingHubClick(event,root))return;
  if(trainingDockClick(event,root))return;
  const sessionButton=event.target.closest('[data-training-session]');if(sessionButton&&root.contains(sessionButton)){trainingSetView('chat',false);trainingOpen(sessionButton.dataset.trainingSession);return}
  const retry=event.target.closest('[data-training-retry]');if(retry&&root.contains(retry)){trainingRetry();return}
  const option=event.target.closest('[data-training-option]');if(option&&root.contains(option)){trainingChoose(option);return}
  // After a wrong answer the app checked itself: the tutor explains what is wrong, without giving the answer.
  if(event.target.closest('[data-training-why]')){trainingAsideOpen(true);trainingAsideSend('Forklar, hvad der er forkert i mit svar, uden at give mig svaret.');return}
  // "Spring over": the exercise is passed by; the app (or the tutor) gives the next one.
  const skip=event.target.closest('[data-training-skip]');if(skip&&root.contains(skip)){trainingSend('Spring over',{message_id:skip.dataset.trainingSkip,kind:'skip'});return}
  const right=event.target.closest('[data-training-right],[data-training-right-again]');if(right&&root.contains(right)){trainingWhyAsk(right.dataset.trainingRight||right.dataset.trainingRightAgain,right.matches('[data-training-right-again]'));return}
  const solved=event.target.closest('[data-training-solved-again]');if(solved&&root.contains(solved)){const entry=trainingSolved.entries.get(solved.dataset.trainingSolvedAgain);if(entry?.lines){trainingSolvedFetch(entry.lines,{again:true});trainingSolvedPaint(solved.dataset.trainingSolvedAgain)}return}
  if(trainingExerciseClick(event,root))return;
  const source=event.target.closest('[data-training-source]');if(source&&root.contains(source)){if(source.disabled)return;source.disabled=true;const id=trainingState.active?.id;try{const result=await api('training-source-open',{session_id:id,source_id:source.dataset.trainingSource,message_id:source.dataset.trainingSourceMessage},30000);if(result.source){const material=result.source;showDialog(trainingSourceTitle(material),`<section class="training-source-preview"><p>${esc([material.book_title||material.book,trainingSourcePages(material)].filter(Boolean).join(' · '))}</p><div>${esc(trainingSourceText(material,material.text||material.excerpt||'Kilden indeholder ingen tekst, der kan vises her.'))}</div></section>`);$('#detail').addEventListener('close',()=>{if(source.isConnected)source.focus({preventScroll:true})},{once:true})}}catch(error){toast(error.message)}finally{if(source.isConnected)source.disabled=false}return}
  const copy=event.target.closest('[data-training-copy]');if(copy&&root.contains(copy)){const message=trainingState.active?.messages?.find(message=>message.id===copy.dataset.trainingCopy);try{const review=trainingReview(message),plain=review?.stage==='review'?trainingReviewPlain(review):'';await navigator.clipboard.writeText([plain,withoutSourceCodes(message?.content||message?.text||'')].filter(Boolean).join('\n\n'));trainingCopied(copy)}catch{toast('Teksten kunne ikke kopieres. Du kan markere den og kopiere den.')}return}
  const connect=event.target.closest('[data-training-connect]');if(connect&&root.contains(connect))navigate('connections');
  const reload=event.target.closest('[data-training-index-retry]');if(reload&&root.contains(reload))trainingLoadIndex(true);
  const models=event.target.closest('[data-training-model-retry]');if(models&&root.contains(models)){trainingPickerClose();trainingLoadModels(true)}
 };
}
// Billedbeskrivelser's page put into a task (training-pictures.js) answers its own presses; only the foot is the task's.
function trainingInPicture(event){return !!event.target?.closest?.('.pd-page.is-exam')&&!event.target.closest('.tk-picture-foot')}
// The copy button answers where it was pressed: a check mark for a moment, no message across the window.
function trainingCopied(button){
 if(!button?.classList?.add){toast('Svaret er kopieret');return}
 button.classList.add('is-done');button.setAttribute('aria-label','Kopieret');
 setTimeout(()=>{if(button.isConnected){button.classList.remove('is-done');button.setAttribute('aria-label','Kopiér svar')}},1600);
}
function trainingSyncSelect(selector,options,value,disabled=false){
 const select=trainingState.root?.querySelector(selector);if(!select)return;
 const html=options.map(option=>`<option value="${esc(option.id)}" ${option.disabled?'disabled':''}>${esc(option.label)}</option>`).join('');
 if(select.dataset.options!==html){select.innerHTML=html;select.dataset.options=html}
 if(select.value!==String(value||''))select.value=String(value||'');select.disabled=disabled;
 trainingPicker(select);
}
// The selects open an in-app menu (title, short explanation, check mark) instead of the macOS list.
// The real <select> stays underneath, so every existing change handler keeps working.
const trainingPickerInfo={
 trainingModel:{title:'Model'},
 trainingEffort:{title:'Tænkeniveau',notes:{low:'Hurtigst svar',medium:'God balance mellem tid og kvalitet',high:'Tænker grundigt før svar',xhigh:'Til svære spørgsmål',max:'Endnu grundigere, tager længere tid',ultra:'Det grundigste – til de sværeste opgaver',minimal:'Næsten ingen tænkning'}},
 trainingSubject:{title:'Fag'},
 trainingMode:{title:'Træningsform'}
};
function trainingPicker(select){
 const wrap=select?.parentElement,info=trainingPickerInfo[select?.id];
 if(!info||!wrap||typeof wrap.insertAdjacentHTML!=='function'||typeof select.closest!=='function')return;
 let button=wrap.querySelector(':scope > .picker-button');
 if(!button){
  wrap.classList.add('picker');wrap.insertAdjacentHTML('beforeend',`<button type="button" class="picker-button" aria-haspopup="listbox" aria-expanded="false"><span class="picker-label"></span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m7 10 5 5 5-5"/></svg></button>`);
  button=wrap.querySelector(':scope > .picker-button');select.tabIndex=-1;select.setAttribute('aria-hidden','true');
  button.onclick=event=>{event.preventDefault();wrap.querySelector(':scope > .picker-menu')?trainingPickerClose():trainingPickerOpen(select)};
  select.addEventListener('change',()=>trainingPickerLabel(select));
 }
 trainingPickerLabel(select);
}
function trainingPickerLabel(select){
 const button=select.parentElement?.querySelector(':scope > .picker-button');if(!button)return;
 button.querySelector('.picker-label').textContent=select.selectedOptions?.[0]?.textContent||select.options?.[0]?.textContent||'';
 button.disabled=select.disabled;button.setAttribute('aria-label',(trainingPickerInfo[select.id]?.title||'Vælg')+': '+button.querySelector('.picker-label').textContent);
}
function trainingPickerClose(focus=false){
 document.querySelectorAll('.picker-menu').forEach(menu=>{const button=menu.parentElement.querySelector(':scope > .picker-button');button?.setAttribute('aria-expanded','false');menu.remove();if(focus)button?.focus()});
}
function trainingPickerOpen(select){
 trainingPickerClose();
 const wrap=select.parentElement,info=trainingPickerInfo[select.id],button=wrap.querySelector(':scope > .picker-button');
 const optionHtml=option=>`<button type="button" role="option" class="picker-option" data-value="${esc(option.value)}" aria-selected="${option.selected}" ${option.disabled?'disabled':''}><span class="picker-option-text"><strong>${esc(option.textContent)}</strong>${info.notes?.[option.value]?`<small>${esc(info.notes[option.value])}</small>`:''}</span><svg class="picker-check" viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12 5 5 9-10"/></svg></button>`;
 // Models are grouped by provider, like the model menus in AI apps.
 const all=[...select.options],groups=select.id==='trainingModel'?[['ChatGPT',all.filter(option=>!/^(claude|gemini)/i.test(option.textContent))],['Claude',all.filter(option=>/^claude/i.test(option.textContent))],['Gemini',all.filter(option=>/^gemini/i.test(option.textContent))]].filter(([,items])=>items.length):[['',all]];
 const options=groups.map(([name,items])=>(groups.length>1?`<p class="picker-group">${esc(name)}</p>`:'')+items.map(optionHtml).join('')).join('');
 wrap.insertAdjacentHTML('beforeend',`<div class="picker-menu" role="listbox" aria-label="${esc(info.title)}"><p class="picker-title">${esc(info.title)}</p>${options}${select.id==='trainingModel'?`<button type="button" class="picker-foot" data-training-model-retry>${trainingHubIcon('refresh')}<span>Opdatér modellisten</span></button>`:''}</div>`);
 const menu=wrap.querySelector(':scope > .picker-menu'),items=[...menu.querySelectorAll('.picker-option:not(:disabled)')];
 button.setAttribute('aria-expanded','true');
 // The menu opens to the side with the most room, and never grows past the page.
 const place=button.getBoundingClientRect?.(),host=trainingState.root?.getBoundingClientRect?.();
 if(place&&host){const above=place.top-host.top,below=host.bottom-place.bottom,up=above>below;menu.classList.toggle('picker-up',up);menu.style.maxHeight=Math.max(180,Math.min(420,(up?above:below)-20))+'px'}
 (items.find(item=>item.getAttribute('aria-selected')==='true')||items[0])?.focus();
 menu.onclick=event=>{const item=event.target.closest('.picker-option');if(!item||item.disabled)return;if(select.value!==item.dataset.value){select.value=item.dataset.value;select.dispatchEvent(new Event('change',{bubbles:true}))}trainingPickerLabel(select);trainingPickerClose(true)};
 menu.onkeydown=event=>{const index=items.indexOf(document.activeElement);
  if(event.key==='ArrowDown'||event.key==='ArrowUp'){event.preventDefault();items[(index+(event.key==='ArrowDown'?1:-1)+items.length)%items.length]?.focus()}
  else if(event.key==='Escape'){event.preventDefault();trainingPickerClose(true)}
  else if(event.key==='Tab')trainingPickerClose()};
 if(!trainingPickerOpen.bound){trainingPickerOpen.bound=true;document.addEventListener('pointerdown',event=>{if(!event.target.closest?.('.picker'))trainingPickerClose()})}
}
// The side panel: the exam sets that are being practised (each a project with its own conversations), then the free conversations by day.
function trainingSortedSessions(){return [...trainingState.sessions.values()].sort((a,b)=>String(b.updated||b.created||'').localeCompare(String(a.updated||a.created||'')))}
// A conversation in the side panel: its name and, where several conversations have the same name, when it was. No mark
// (6.12.2026, asked for: the panel is a plain list, as in a chat app).
function trainingSessionRow(session,nested=false,withSet=false,stamp=false){
 const current=session.id===trainingState.active?.id&&trainingState.view==='chat',name=String(trainingSessionName(session,true)+(withSet&&session.exam_title?' · '+session.exam_title:'')).slice(0,140);
 const when=stamp?trainingRowWhen(session.updated||session.created):'';
 return `<div class="tr-row${current?' is-active':''}${nested?' is-nested':''}"><button type="button" class="tr-row-main" data-training-session="${esc(session.id)}" ${current?'aria-current="true"':''} title="${esc(name)}"><span class="tr-row-title">${esc(name)}</span>${when?`<span class="tr-row-when">${esc(when)}</span>`:''}</button>${session.busy?'<span class="tr-live" role="img" aria-label="Svarer nu"></span>':''}<button type="button" class="tr-row-more" data-tr-menu="${esc(session.id)}" aria-haspopup="menu" aria-label="Flere valg for ${esc(name)}">${trainingHubIcon('more')}</button></div>`;
}
// When a conversation was, short: the time today, else the day.
function trainingRowWhen(stamp){
 const time=Date.parse(stamp||'');if(!Number.isFinite(time))return '';
 const date=new Date(time),now=new Date();
 return date.toDateString()===now.toDateString()?date.toLocaleTimeString('da-DK',{hour:'2-digit',minute:'2-digit'}):date.toLocaleDateString('da-DK',{day:'numeric',month:'short'});
}
function trainingProjectRow(set,open=false){
 const label=trainingSetLabel(set),current=trainingState.project===set.id&&trainingState.view==='set';
 return `<div class="tr-row tr-row-set${current?' is-active':''}${open?' is-open':''}"><button type="button" class="tr-row-main" data-th-set="${esc(set.id)}" ${current?'aria-current="true"':''} title="${esc(label.name)}"><span class="tr-row-title">${esc(label.name)}</span></button><button type="button" class="tr-row-more" data-tr-menu="set:${esc(set.id)}" aria-haspopup="menu" aria-label="Flere valg for ${esc(label.name)}">${trainingHubIcon('more')}</button></div>`;
}
function trainingOwnRow(set,open=false){
 const current=trainingState.project===set.id&&trainingState.view==='set';
 return `<div class="tr-row tr-row-set${current?' is-active':''}${open?' is-open':''}"><button type="button" class="tr-row-main" data-th-set="${esc(set.id)}" ${current?'aria-current="true"':''} title="${esc(set.title)}"><span class="tr-row-title">${esc(set.title)}</span></button><button type="button" class="tr-row-more" data-tr-menu="own:${esc(set.id)}" aria-haspopup="menu" aria-label="Flere valg for ${esc(set.title)}">${trainingHubIcon('more')}</button></div>`;
}
function trainingClosedGroups(){const value=trainingStored('closed-groups',[]);return Array.isArray(value)?value.filter(key=>typeof key==='string'):[]}
function trainingPaintHistory(){
 const root=trainingState.root,list=root?.querySelector('#trainingHistoryList');if(!list)return;
 // A conversation that never got a line is not listed (the open one is).
 const every=trainingSortedSessions().filter(session=>trainingSessionUsed(session)||session.id===trainingState.active?.id&&trainingState.view==='chat'),sessions=every.filter(session=>!session.exam_task||session.id===trainingState.active?.id&&trainingState.view==='chat'),query=String(trainingState.search||'').trim().toLowerCase(),parts=[];
 // A group with a key (Fag, Seneste) has an arrow in its heading and can be closed (6.12.2026); it stays closed
 // until it is opened again (trainingStore). While searching, every group is open.
 const closed=query?[]:trainingClosedGroups();let sets=[];
 const group=(title,rows,key='')=>{
  if(!rows.length)return;
  if(!key||query)return void parts.push(`<section class="tr-group"><h3>${esc(title)}</h3>${rows.join('')}</section>`);
  const shut=closed.includes(key);
  parts.push(`<section class="tr-group${shut?' is-closed':''}"><h3><button type="button" class="tr-group-toggle" data-tr-group="${key}" aria-expanded="${!shut}"><span>${esc(title)}</span>${trainingHubIcon('chevron')}</button>${key==='recent'?`<button type="button" class="tr-group-clear" data-tr-recent-clear title="Slet alle samtaler" aria-label="Slet alle samtaler">${trainingHubIcon('trash')}</button>`:''}</h3>${shut?'':rows.join('')}</section>`);
 };
 if(query){
  group('Eksamenssæt',trainingScheduledSets().filter(set=>trainingSetLabel(set).name.toLowerCase().includes(query)||String(set.title||'').toLowerCase().includes(query)).slice(0,8).map(set=>trainingProjectRow(set)));
  group('Mine opgaver',trainingOwnSets().filter(set=>set.status==='ready'&&String(set.title||'').toLowerCase().includes(query)).slice(0,8).map(set=>trainingOwnRow(trainingOwnSet(set.id))));
  group('Samtaler',sessions.filter(session=>[trainingSessionName(session),session.title,session.exam_title,session.subject].some(text=>String(text||'').toLowerCase().includes(query))).slice(0,30).map(session=>trainingSessionRow(session,false,true)));
  if(!parts.length)parts.push(`<p class="tr-rail-empty">Intet passer til "${esc(query)}".</p>`);
 }else{
  // The subjects stand first, as the projects in a chat app (6.12.2026): one opens the subject's page.
  group('Fag',trainingMySubjects().map(trainingSubjectRow),'subjects');
  // A set is listed when it has conversations, or while it is the one being looked at.
  const open=trainingState.view==='set'?trainingState.project:['chat','task'].includes(trainingState.view)?trainingState.active?.exam_set||'':'',order=[];
  for(const session of every)if(session.exam_set&&!trainingIsOwn(session.exam_set)&&!order.includes(session.exam_set))order.push(session.exam_set);
  if(open&&!trainingIsOwn(open)&&!order.includes(open))order.unshift(open);
  const shown=order.slice(0,6);if(open&&!trainingIsOwn(open)&&!shown.includes(open))shown[shown.length-1]=open;
  // The sets being practised lie under the "Eksamenssæt" button at the top (6.12.2026, asked for): its arrow opens
  // and closes them, and they are closed until it is pressed (kept by trainingStore).
  sets=shown.map(id=>{
   const set=trainingProjectSet(id)||{id,title:every.find(session=>session.exam_set===id)?.exam_title||'Eksamenssæt'};
   return trainingProjectRow(set,id===open)+(id===open?sessions.filter(session=>session.exam_set===id).slice(0,8).map(session=>trainingSessionRow(session,true)).join(''):'');
  });
  // Mine opgaver: the student's own sets, newest first, the open one with its conversations under it.
  const ownSets=trainingOwnSets().filter(set=>set.status==='ready'),ownShown=ownSets.slice(0,6);
  if(trainingIsOwn(open)&&!ownShown.some(set=>set.id===open)){const found=ownSets.find(set=>set.id===open);if(found)ownShown[Math.max(0,Math.min(ownShown.length,5))]=found}
  group('Mine opgaver',ownShown.map(item=>{const set=trainingOwnSet(item.id);return trainingOwnRow(set,item.id===open)+(item.id===open?sessions.filter(session=>session.exam_set===item.id).slice(0,8).map(session=>trainingSessionRow(session,true)).join(''):'')}),'own');
  const free=sessions.filter(session=>!session.exam_set),names=new Map();
  for(const session of free){const name=trainingSessionName(session,true);names.set(name,(names.get(name)||0)+1)}
  // One list, newest first, called "Seneste" (6.12.2026, asked for: not split into I dag, I går and Tidligere).
  group('Seneste',free.map(session=>trainingSessionRow(session,false,false,names.get(trainingSessionName(session,true))>1)),'recent');
  if(parts.length<2&&!sets.length)parts.push('<p class="tr-rail-empty">Dine samtaler samles her, når du går i gang.</p>');
 }
 const under=root.querySelector('#trainingRailSets'),toggle=root.querySelector('#trainingSetsToggle'),setsOpen=sets.length>0&&trainingStored('sets-open',false)===true;
 if(toggle){toggle.hidden=!sets.length;toggle.setAttribute('aria-expanded',String(setsOpen));toggle.setAttribute('aria-label',setsOpen?'Skjul dine tidligere sæt':'Vis dine tidligere sæt')}
 if(under){const inner=setsOpen?sets.join(''):'';under.hidden=!inner;if(under._html!==inner){under.innerHTML=inner;under._html=inner}}
 const html=parts.join('');
 if(list._html!==html||list._htmlFirst!==list.firstChild){
  const focused=document.activeElement?.closest?.('[data-training-session]')?.dataset.trainingSession;list.innerHTML=html;list._html=html;list._htmlFirst=list.firstChild;
  if(focused)[...list.querySelectorAll('[data-training-session]')].find(button=>button.dataset.trainingSession===focused)?.focus({preventScroll:true});
 }
}
function trainingPaintWelcome(){
 const active=trainingState.active,root=trainingState.root,welcome=root?.querySelector('#trainingWelcome');if(!welcome||!active)return;
 welcome.hidden=!['home','set','subjects'].includes(trainingState.view)||trainingState.opening;
 if(welcome.hidden)return;
 if(trainingState.view==='set'&&active.exam_set){trainingLoadTasks(active.exam_set);trainingFormsAhead(active.exam_set)}
 const subject=active.subject||'dit fag',first=String((typeof snapshot!=='undefined'&&snapshot.profile?.name)||'').trim().split(/\s+/)[0];
 const html=trainingWelcomeHtml(active,subject,first);
 if(welcome._html!==html||welcome._htmlFirst!==welcome.firstChild){welcome.innerHTML=html;welcome._html=html;welcome._htmlFirst=welcome.firstChild;
 }
}
function trainingNearBottom(){const scroll=trainingState.root?.querySelector('#trainingScroll');return !scroll||scroll.scrollHeight-scroll.scrollTop-scroll.clientHeight<100}
function trainingScrollToBottom(force=false){
 const root=trainingState.root,scroll=root?.querySelector('#trainingScroll');if(!scroll||(!force&&!trainingNearBottom()))return;
 // A task's screen is read from the top; its verdict is brought into view when it comes (see trainingPaintTask).
 if(trainingState.view==='task'||typeof trainingDeskPaged==='function'&&trainingDeskPaged())return;
 if(!trainingState.active?.messages?.length){scroll.scrollTop=0;trainingPaintJump();return}
 scroll.scrollTop=scroll.scrollHeight;trainingPaintJump();
}
function trainingPaintJump(){const jump=trainingState.root?.querySelector('#trainingJump');if(jump)jump.hidden=trainingNearBottom()||!trainingState.active?.messages?.length}
function trainingStopTextFlows(root=trainingState.root){
 for(const node of root?.querySelectorAll('[data-training-message]')||[]){node.trainingTextFlow?.dispose();node.trainingTextFlow=null}
}
function trainingStreamMarkup(text){
 // Close only presentation delimiters while a line is still arriving.
 // The saved reply always uses its original, complete Markdown.
 let display=text;const line=text.slice(text.lastIndexOf('\n')+1);
 if(/^\s*(?:#{1,3}|\*{1,2}|`{1,2})\s*$/.test(line))display=text.slice(0,text.length-line.length);
 else if(line.includes('`')){if(!/^\s*```/.test(line)&&(line.match(/`/g)||[]).length%2)display+='`'}
 else{
  const bold=(line.match(/\*\*/g)||[]).length;
  if(bold%2){
   const last=display.lastIndexOf('**');
   if(last===display.length-2)display=display.slice(0,last);
   else{if(display.endsWith('*')&&!display.endsWith('**'))display=display.slice(0,-1);display+='**'}
  }else if(!/^\s*[-*]\s/.test(line)&&(line.replace(/\*\*/g,'').match(/\*/g)||[]).length%2){
   const last=display.lastIndexOf('*'),tail=display.slice(last+1);
   if(!tail)display=display.slice(0,last);else if(/^\p{L}/u.test(tail))display+='*';
  }
 }
 return trainingMarkup(display);
}
// Characters a second for a reply written out after it arrived whole: about the speed a streamed answer comes at.
const TRAINING_REPLY_PACE=380;
// 6.12.2026 ("når man spørger om ret fejlene viser den hele processen … bare lad den tænke og spring over al det andet"):
// a correction was written out while it was made, and turned into its card only when it was done. Now the reply is not
// shown while it is made: the tutor's mark thinks, and the reply stands whole, card and all, when it is done. So in a
// Rettelse, and in every step of a correction that goes on in another conversation (its practice and test are cards
// too). before: the reply asked about (the correction going on before it counts); none: the reply being made now. A
// set's task has its own page (trainingTaskHtml) and its conversation is written out as before.
function trainingQuietReply(active,before=''){
 if(!active||active.exam_task)return false;
 if(active.mode==='correct')return true;
 const messages=Array.isArray(active.messages)?active.messages:[],at=before?messages.findIndex(item=>String(item?.id||'')===String(before)):-1;
 const earlier=at>=0?messages.slice(0,at):messages;
 if(typeof trainingDeskQuiet==='function'&&trainingDeskQuiet(active,earlier))return true;
 const last=[...earlier].reverse().find(item=>item?.role==='assistant');
 const found=last?trainingCorrections(earlier).get(String(last.id||'')):null;
 return !!(found?.correction&&found.review?.stage!=='done');
}
function trainingPaintMessageNode(node,message){
 const update=()=>{
  const html=trainingMessageHtml(message);
  if(typeof smoothHTML==='function')smoothHTML(node,html);else node.innerHTML=html;
  // An answer pressed into an exercise is shown in the exercise itself, not as a message of its own.
  node.className='training-message training-message-'+message.role+(message.streaming?' is-streaming':'')+(message.role==='user'&&message.answer?' is-answer':'')+(message.superseded?' is-superseded':'')+(message.start?' is-start':'');
  node.setAttribute('aria-busy',String(!!message.streaming));
 };
 // A reply that arrives whole (the provider gave nothing while it wrote) is still written out, not dropped in: only
 // the reply to a message sent from this page, once. An old conversation that is opened again stands as it is.
 // (A reply that did come while it was written has been seen once it is painted, so it is never written out later.)
 const expected=message.role==='assistant'&&!!message.request_id&&trainingState.awaitedReplies.delete(message.request_id);
 // The app's own reply to a checked answer (local) comes at once and stands at once: no writing out.
 const awaited=expected&&!message.local&&!message.streaming&&!message.incomplete&&!node.trainingTextFlow&&!trainingQuietReply(trainingState.active,message.id);
 // A correction that comes whole is read from its top: the view goes to where it starts, when it comes into an open
 // conversation (trainingPaintMessages; also when Billedbeskrivelser sent the request, which this page did not await).
 if(message.role==='assistant'&&!node.trainingMessageSignature&&!awaited&&!message.streaming&&!message.incomplete&&!node.trainingTextFlow&&trainingQuietReply(trainingState.active,message.id))trainingState.landOn=node;
 if(message.role!=='assistant'||typeof SmoothText==='undefined'||!message.streaming&&!node.trainingTextFlow&&!awaited){update();return}
 if(!node.querySelector('.training-message-copy'))node.innerHTML=trainingMessageHtml({...message,content:'',streaming:true});
 const copy=node.querySelector('.training-message-copy');if(!copy){update();return}
 node.trainingPendingMessage=message;
 if(!node.trainingTextFlow){
  const flow=new SmoothText(text=>{
   const near=trainingNearBottom();smoothHTML(copy,trainingStreamMarkup(text));
   if(near)trainingScrollToBottom(true);else trainingPaintJump();
  },{active:()=>node.isConnected&&trainingIsVisible(),gone:()=>!node.isConnected,interval:28,complete:()=>{
   if(node.trainingTextFlow!==flow||!node.isConnected)return;
   const final=node.trainingPendingMessage,near=trainingNearBottom();
   smoothHTML(node,trainingMessageHtml(final));node.className='training-message training-message-'+final.role;node.setAttribute('aria-busy','false');
   flow.dispose();node.trainingTextFlow=null;trainingFocusWriteOnce();
   if(near)trainingScrollToBottom(true);else trainingPaintJump();
  }});
  node.trainingTextFlow=flow;
 }
 node.className='training-message training-message-assistant is-streaming';
 node.setAttribute('aria-busy','true');
 // The text the reply will end as: its choices become buttons when it is finished, so they are not written out first.
 node.trainingTextFlow.set(message.streaming?message.content||message.text||'':(trainingReplyExercise(message)?.text??trainingReplyChoices(message).text),{final:!message.streaming,immediate:!!message.incomplete,pace:awaited?TRAINING_REPLY_PACE:0});
}
function trainingPaintMessages({reset=false}={}){
 const active=trainingState.active,root=trainingState.root,log=root?.querySelector('#trainingMessages');if(!active||!log)return;
 const identity=trainingDraftKey(active),newChat=log.dataset.session!==identity,near=reset||newChat||trainingNearBottom();
 if(newChat){trainingStopTextFlows(log);log.innerHTML='';log.dataset.session=identity}
 const live=active.busy&&active.stream?.content&&!trainingQuietReply(active)?active.stream:null,saved=Array.isArray(active.messages)?active.messages:[];
 const sourceMessages=live?[...saved,live]:saved,version=active.messages_revision?[active.messages_revision,live?.id||'',live?.revision||0].join(':'):null;
 // A conversation with a card to answer in (choices, or an exercise) is painted again when an answer starts or ends:
 // the card closes while the page waits and opens after. The app's own reply to a checked answer comes back while the
 // send still waits, so the card it brings opens only on this second paint. Any other status-only poll leaves the
 // messages alone.
 const waitingNow=!!active.busy||trainingState.sendLocks.has(active.id||trainingDraftKey(active));
 // A set's task whose answer is approved: the way on under the last reply (it changes when the set's tasks come).
 const onward=trainingTaskChatOnward(active,waitingNow||!!live);
 const tail=log.lastElementChild;
 if(live?.streaming&&version&&!reset&&!newChat&&tail?.trainingTextFlow&&tail.dataset.trainingMessage===live.id&&log.trainingSavedRevision===active.messages_revision&&log.trainingMessagesWaiting===waitingNow){
  if(log.trainingMessagesVersion!==version){
   trainingPaintMessageNode(tail,live);
   log.trainingMessagesVersion=version;
  }
  return;
 }
 if(!version||reset||newChat||log.trainingMessagesVersion!==version||log.trainingMessagesLength!==sourceMessages.length||log.trainingMessagesChoices&&log.trainingMessagesWaiting!==waitingNow||(log.trainingMessagesOnward||'')!==onward){
  // (Whether a card can be answered is known on the painted copy of a message, not on the message itself.)
  let answerable=false;
  const messages=sourceMessages.filter(message=>['user','assistant'].includes(message.role)),nodes=new Map([...log.children].map(node=>[node.dataset.trainingMessage,node])),used=new Set();
  const waiting=!!active.busy||trainingState.sendLocks.has(active.id||trainingDraftKey(active)),corrections=trainingCorrections(messages);
  for(const [position,original] of messages.entries()){
   // A question's choices can be pressed while it is the last word in the conversation; after that they show what was picked.
   let message=original;
   if(original.role==='assistant'&&!original.streaming){
    const last=position===messages.length-1,options=trainingReplyChoices(original,{fromText:last}).options;
    if(options.length){
     const next=messages[position+1],sent=next?.role==='user'?String(next.content||next.text||'').trim().toLowerCase():'',typed=next?.role==='user'?String(next.content||next.text||'').trim():'';
     const same=typed?options.findIndex((option,index)=>typed===trainingOptionAnswer(options,index)||typed===option.trim()):-1;
     const chosen=same>=0?same:sent?options.findIndex((option,index)=>sent===trainingOptionAnswer(options,index).toLowerCase()||sent===option.trim().toLowerCase()||sent===TRAINING_OPTION_LETTERS[index]||sent===TRAINING_OPTION_LETTERS[index]+')'):-1;
     const pressed=next?.role==='user'&&next.answer?.kind==='choice'?next:null;
     message={...original,choiceState:{open:last&&!waiting,chosen:pressed&&Number.isInteger(pressed.answer.values)?pressed.answer.values:chosen<0?null:chosen,fromText:last,...(pressed?.checked?{verdict:pressed.checked.verdict}:{})}};
    }
    // A task to work in is open on the same terms as a row of choices.
    // The same task asked again after a wrong answer: the answer before it, to put back (or strike out, for a choice).
    const before=original.retry&&messages[position-1]?.role==='user'?String(messages[position-1].content||messages[position-1].text||''):'';
    if(before&&message.choiceState){const sent=before.trim().toLowerCase(),bare=sent.replace(/^[a-z]\)\s*/,''),exact=before.trim().replace(/^[a-z]\)\s*/i,'');
     // Letter for letter first: "Roja" and "roja" are two choices in an exercise about capitals.
     let wrong=options.findIndex(option=>exact===option.trim()||before.trim()===option.trim());if(wrong<0)wrong=options.findIndex(option=>bare===option.trim().toLowerCase()||sent===option.trim().toLowerCase());if(wrong>=0)message={...message,choiceState:{...message.choiceState,wrong}}}
    // How each field of an answer stood: as the app checked it; else, beside the tutor's verdict, a blank that matches
    // the solution exactly is right, and when exactly one misses, that one is wrong (two that miss may hold an accepted form).
    const fieldMarks=(said,verdict)=>{
     if(Array.isArray(said?.checked?.marks))return said.checked.marks;
     if(!Array.isArray(said?.exact))return null;
     if(verdict==='correct')return said.exact.map(()=>true);
     if(verdict!=='partial'&&verdict!=='wrong')return null;
     const misses=said.exact.filter(mark=>!mark).length;return said.exact.map(mark=>mark?true:misses===1?false:null);
    };
    const shape=trainingReplyExercise(original,{fromText:last});
    if(shape){
     const after=messages[position+1],earlier=original.retry?messages[position-1]:null,then=messages[position+2];
     const answered=after?.role==='user'&&after.answer?.kind===shape.kind?{values:after.answer.values,marks:fieldMarks(after,then?.role==='assistant'?then.check:'')}:null;
     const previousValues=!original.steps&&earlier?.role==='user'&&earlier.answer?.kind===shape.kind?{values:earlier.answer.values,marks:fieldMarks(earlier,original.check)}:null;
     message={...message,exerciseState:{open:last&&!waiting,fromText:last,...(previousValues?{previousValues}:before&&!original.steps?{previous:before}:{}),...(answered?{answered}:{})}};
    }
    // Its correction, and (in a box to write in, while a correction goes on) the student's own text to correct in it.
    const found=corrections.get(String(original.id||'')),reviewState=trainingReviewState(found);
    if(reviewState)message={...message,reviewState};
    const own=trainingOwnFor(found);
    if(message.exerciseState?.open&&own?.text&&(!found.review||found.review.stage==='test'))message={...message,exerciseState:{...message.exerciseState,own}};
    if(onward&&position===messages.length-1&&!original.incomplete)message={...message,[TRAINING_ONWARD]:onward};
   }
   // An answered exercise asked again (retry) gives way to the new card, which shows the attempt marked; else the
   // answered card says how it stood, and the reply after it does not say it again on top.
   // (Only an exercise to press in: a text to write is corrected by the tutor's reply, which keeps its own mark.)
   const pressable=item=>{const shape=trainingReplyExercise(item);return shape?shape.kind!=='write':trainingReplyChoices(item).options.length>0};
   if(original.role==='assistant'&&(message.choiceState||message.exerciseState)&&pressable(original)){
    const said=messages[position+1],then=messages[position+2];
    // (Only when the app asked it again itself, or carried it under an answer to a question: the tutor's own retry
    // keeps its explanation and sources, so the card it answers stays.)
    if(said?.role==='user'&&then?.role==='assistant'&&(then.retry&&then.local&&!then.focused||then.carried))message={...message,superseded:true};
    else if(said?.role==='user'&&said.skip)message={...message,result:'skipped'};
    else if(said?.role==='user'){const verdict=said.checked?.verdict||(then?.role==='assistant'?then.check:'');if(TRAINING_CHECKS[verdict])message={...message,result:verdict}}
   }
   // (In Spansk the sentence passed by says so too, on its card.)
   if(message.exerciseState&&!message.result&&messages[position+1]?.skip&&typeof trainingDeskOn==='function'&&trainingDeskOn(active))message={...message,result:'skipped'};
   if(original.role==='assistant'&&original.check){
    const asked=messages[position-2];
    // The card answered stays (it shows how each field stood) unless the app asked the whole of it again.
    const shown=!(original.retry&&original.local&&!original.focused)&&!original.carried;
    if(shown&&asked?.role==='assistant'&&pressable(asked))message={...message,checkMoved:true};
   }
   // The first line of a training form other than a free conversation is the choice made on the page: not shown (training.css), the title bar names it.
   if(original.role==='user'&&position===0&&original.page_line)message={...message,start:true};
   // The request Billedbeskrivelser wrote for the student (its photo, its task and the whole description) is one line;
   // the correction shows the description with its marks. What was sent can be unfolded.
   if(original.role==='user'&&position===0&&active.picture?.title&&!original.page_line)message={...message,folded:{title:'Ret min billedbeskrivelse',line:String(active.picture.title)}};
   if(message.choiceState||message.exerciseState)answerable=true;
   const id=String(message.id||''),signature=(message.message_revision||JSON.stringify([message.role,message.content||message.text||'',message.sources||[],message.attachments||[],!!message.streaming,!!message.incomplete]))+(message.choiceState?'|'+JSON.stringify(message.choiceState):'')+(message.exerciseState?'|x'+JSON.stringify(message.exerciseState):'')+(message.reviewState?'|r'+JSON.stringify(message.reviewState):'')+(message[TRAINING_ONWARD]?'|o'+message[TRAINING_ONWARD]:'')+'|'+[message.superseded?'s':'',message.result||'',message.checkMoved?'m':'',message.start?'t':'',trainingState.hideOptions&&(message.choiceState||message.exerciseState)?'h':''].join('');let node=nodes.get(id);
   if(!node){node=document.createElement('article');node.dataset.trainingMessage=id;node.className='training-message training-message-'+message.role;node.setAttribute('aria-label',message.role==='user'?'Dig':'Træning');log.appendChild(node)}
   if(node.trainingMessageSignature!==signature){const opened=[...node.querySelectorAll('details[open]')].length>0;trainingPaintMessageNode(node,message);node.trainingMessageSignature=signature;if(opened)node.querySelector('details')?.setAttribute('open','')}
   used.add(id);
  }
  for(const node of [...log.children])if(!used.has(node.dataset.trainingMessage)){node.trainingTextFlow?.dispose();node.remove()}
  trainingSimilarFocus(log,active,sourceMessages);
  log.trainingSavedRevision=active.messages_revision;
  log.trainingMessagesVersion=version;log.trainingMessagesLength=sourceMessages.length;log.trainingMessagesWaiting=waiting;log.trainingMessagesChoices=answerable;log.trainingMessagesOnward=onward;
 }
 const thinking=root.querySelector('#trainingThinking');thinking.hidden=!!live||!trainingState.opening&&!active.busy&&!trainingState.sendLocks.has(active.id||trainingDraftKey(active));
 // While the tutor works, its own mark thinks (Claude's four dots, ChatGPT's breathing dot, Gemini's spark): it says
 // which AI is answering, and there are no words beside it. Opening a conversation is the app's own wait: a plain line.
 const opening=!!trainingState.opening,model=active.model||trainingState.catalog?.default_model||'',modelName=(trainingState.catalog?.models||[]).find(item=>item.id===model)?.name||model;
 const markKey=opening||typeof thinkDots!=='function'?'':'model:'+model;
 if(thinking.dataset.mark!==markKey){thinking.dataset.mark=markKey;thinking.querySelector('.tr-thinking-mark').innerHTML=markKey?thinkDots(model):'<span class="tr-thinking-dot"></span>'}
 const words=thinking.querySelector('.tr-thinking-text');words.textContent=opening?'Åbner samtalen …':'';words.hidden=!opening;
 thinking.setAttribute('aria-label',opening?'Åbner samtalen':modelName?modelName+' tænker':'Tænker');thinking.title=opening?'':modelName;
 const land=trainingState.landOn,scroll=root.querySelector('#trainingScroll');trainingState.landOn=null;
 if(land&&near&&!newChat&&!reset&&land.isConnected&&scroll){scroll.scrollTop+=land.getBoundingClientRect().top-scroll.getBoundingClientRect().top-12;trainingPaintJump()}
 else if(near)trainingScrollToBottom(true);else trainingPaintJump();
}
// "Lignende opgaver" is shown as a page of the app and not as a conversation (9.12.2026; the student asked for the
// app's own look with the AI as the engine behind it): only the task that waits and what was said about the answer to
// the one before it stand on the page, under a head as a set's task has it: the way back to the task they are made
// after, a piece per answer so far (right, half right, wrong) and how many were right. The conversation itself is the
// same underneath, and "Vis alle" unfolds it. Every other conversation is left as it was.
function trainingSimilarOn(active=trainingState.active){return !!(active?.similar?.task&&!active.exam_set)}
function trainingSimilarResults(messages){
 const results=[];
 (messages||[]).forEach((message,index)=>{
  if(message.role!=='user')return;
  const reply=messages[index+1]?.role==='assistant'?messages[index+1]:null,verdict=message.checked?.verdict||reply?.check||reply?.verdict;
  if(verdict==='correct'||verdict==='partial'||verdict==='wrong')results.push(verdict);
 });
 return results;
}
// The first message that stays on the page: the task that waits (the last reply with something to press or fill in),
// else the last reply (a task answered in writing has no card). A card far back does not hold the page.
function trainingSimilarFrom(messages){
 const card=message=>message.role==='assistant'&&(message.exercise&&typeof message.exercise==='object'||Array.isArray(message.options)&&message.options.length>0);
 let last=-1,carded=-1;
 messages.forEach((message,index)=>{if(message.role==='assistant'&&!message.streaming){last=index;if(card(message))carded=index}});
 return carded>=0&&last-carded<=4?carded:last;
}
function trainingSimilarFocus(log,active,messages){
 // Every row of exercises in Spansk is such a page, with its own head (training-desk.js, 19.12.2026).
 if(typeof trainingDeskFocus==='function'){if(trainingDeskOn(active)){trainingDeskFocus(log,active,messages);return}if(log.dataset?.desk){trainingState.root.dataset.desk='';trainingDeskNav(null,false);log.dataset.desk='';log.trainingDeskCard='';for(const node of log.children||[])if(node.dataset)node.dataset.deskPast=''}}
 const on=trainingSimilarOn(active)&&trainingState.view==='chat'&&!trainingState.similarAll?.has(active.id||''),from=on?trainingSimilarFrom(messages):-1;
 if(log.dataset)log.dataset.similar=on?'page':'';
 const past=new Set(from>0?messages.slice(0,from).map(message=>String(message.id||'')):[]);
 for(const node of log.children||[])node.classList?.toggle?.('is-past',past.has(node.dataset?.trainingMessage));
 trainingPaintSimilarTop(active,messages);
}
function trainingPaintSimilarTop(active=trainingState.active,messages=active?.messages||[]){
 const box=trainingState.root?.querySelector?.('#trainingSimilarTop');if(!box)return;
 const on=trainingSimilarOn(active)&&trainingState.view==='chat';box.hidden=!on;
 if(!on){if(box._html){box.innerHTML='';box._html=''}return}
 const results=trainingSimilarResults(messages),right=results.filter(value=>value==='correct').length,shown=results.slice(-24),all=!!trainingState.similarAll?.has(active.id||'');
 const word={correct:'rigtig',partial:'delvist rigtig',wrong:'forkert'};
 const pieces=shown.map(value=>`<i class="is-${value}" title="${word[value]}"></i>`).join('')+'<i class="is-here" title="Opgaven nu"></i>';
 const similar=active.similar,source=String(similar.label||'opgaven').slice(0,40),past=results.length>0||messages.filter(message=>message.role==='assistant').length>1;
 const html=`<header class="tk-top"><button type="button" class="tr-icon" data-th-similar-back aria-label="Tilbage til ${esc(source)}" title="Tilbage til ${esc(source)}">${trainingHubIcon('close')}</button><div class="tk-results" role="img" aria-label="${results.length?right+' af '+results.length+' svar er rigtige':'Ingen svar endnu'}">${pieces}</div><span class="tk-count">${results.length?right+' / '+results.length:''}</span></header>`
  +`<div class="tk-similar-head"><p class="tk-kicker">Lignende opgaver · lavet efter ${esc(source)}</p><div class="tk-title"><h1>${esc(similar.kind||'Samme slags opgave')}</h1></div>${past?`<button type="button" class="tk-link" data-th-similar-all aria-pressed="${all}">${trainingHubIcon('list')}<span>${all?'Vis kun opgaven nu':'Vis alle opgaverne'}</span></button>`:''}</div>`;
 if(box._html!==html){box.innerHTML=html;box._html=html}
}
// Spørg: questions about the training beside the exercises. The app answers them apart from the conversation
// (training-aside), so the exercises never wait for them and an answer here can never overwrite one there. The answer
// shows while it is written (stream); the items only come again when they changed (last, sent back as known).
function trainingAsideState(){const active=trainingState.active,state=trainingState.aside;if(state.session!==(active?.id||'')){clearTimeout(state.timer);Object.assign(state,{session:active?.id||'',items:[],busy:false,error:'',sending:false,timer:0,loaded:false,asked:false,last:'',stream:''})}return state}
function trainingAsideOpen(open){
 const state=trainingAsideState();state.open=!!open;
 if(open&&trainingState.active?.id&&!state.loaded)trainingAsideLoad();
 trainingPaintAside();trainingPaintSessionBar();
 if(open)trainingState.root?.querySelector?.('#trainingAsideInput')?.focus?.({preventScroll:true});
}
function trainingAsideTake(result){
 const state=trainingAsideState();if(!result||result.session_id!==state.session)return;
 if(Array.isArray(result.items))state.items=result.items;
 Object.assign(state,{last:typeof result.last==='string'?result.last:'',stream:result.busy?String(result.stream||''):'',busy:!!result.busy,error:result.error||'',loaded:true});
 // While the answer is written it is asked for often, so it comes word by word; the reply is small (no items).
 clearTimeout(state.timer);if(state.busy)state.timer=setTimeout(()=>trainingAsideLoad(),state.stream?300:600);
}
async function trainingAsideLoad(){
 const state=trainingAsideState(),id=state.session;if(!id)return;state.asked=true;
 try{trainingAsideTake(await api('training-aside',{session_id:id,...(state.loaded&&state.last?{known:state.last}:{})},20000))}catch(error){if(state.session===id){state.error=error.message;state.busy=false;state.stream=''}}
 trainingPaintAside();
}
async function trainingAsideSend(text){
 const state=trainingAsideState(),id=state.session,question=String(text||'').trim();if(!id||!question||state.busy||state.sending)return;
 state.sending=true;state.error='';state.stream='';state.follow=true;state.items=[...state.items,{id:'pending',role:'user',content:question}];state.busy=true;trainingPaintAside();
 try{trainingAsideTake(await api('training-aside',{session_id:id,message:question},30000))}
 catch(error){if(state.session===id){state.items=state.items.filter(item=>item.id!=='pending');state.busy=false;state.error=error.message;return false}}
 finally{state.sending=false;trainingPaintAside()}
}
// One question at a time: what is written while an answer is on its way stays in the field, and a question that did not
// get through stands there again, unless the next one is begun.
async function trainingAsideSubmit(){
 const input=trainingState.root?.querySelector?.('#trainingAsideInput'),state=trainingAsideState(),text=String(input?.value||'').trim();if(!text||!state.session||state.busy||state.sending)return;
 input.value='';if(input.style)input.style.height='auto';
 if(await trainingAsideSend(text)===false&&!input.value.trim())input.value=text;
}
function trainingPaintAside(){
 const root=trainingState.root,panel=root?.querySelector?.('#trainingAside'),active=trainingState.active;if(!panel)return;
 const state=trainingAsideState(),on=state.open&&!!active?.id&&['chat','task'].includes(trainingState.view);
 panel.hidden=!on;root.classList?.toggle?.('has-aside',on);if(typeof trainingPanesPaint==='function')trainingPanesPaint();if(!on)return;
 // What was asked before is read once, also when a conversation is opened with Spørg already standing here, and an answer
 // that was on its way when Træning was left is waited for again: it stood at "Tænker" for good.
 if(!state.asked&&!state.sending&&(!state.loaded||state.busy))trainingAsideLoad();
 const list=root.querySelector('#trainingAsideList'),error=root.querySelector('#trainingAsideError'),send=root.querySelector('#trainingAsideSend');
 const items=state.items.map(item=>item.role==='user'?`<p class="tr-aside-q">${esc(item.content)}</p>`:`<div class="tr-aside-a training-message-copy">${trainingMarkup(item.content)}</div>`).join('');
 // The answer on its way stands where it will stay, and grows as it is written.
 const coming=state.busy&&state.stream?`<div class="tr-aside-a training-message-copy is-streaming">${trainingMarkup(state.stream)}</div>`:'';
 const html=(items||'<p class="tr-aside-empty">Spørg om øvelsen, dine fejl, reglerne eller bogens stof. Spørg kender hele træningen, og øvelserne venter imens.</p>')+coming+(state.busy?'<p class="tr-aside-wait" aria-label="Tænker">'+(typeof thinkDots==='function'?thinkDots(trainingState.active?.model||''):'<span class="tr-thinking-dot"></span>')+'</p>':'');
 if(list&&list._html!==html){
  // The list follows the answer only while one reads at the bottom (or has just asked); reading higher up, it stays.
  const near=!list._html||state.follow||(list.scrollHeight||0)-(list.scrollTop||0)-(list.clientHeight||0)<48;
  list.innerHTML=html;list._html=html;if(near)list.scrollTop=list.scrollHeight||0;state.follow=false;
 }
 if(error){error.hidden=!state.error;error.textContent=state.error}
 if(send)send.disabled=state.busy||state.sending;
}
function trainingPaintControls(){
 const active=trainingState.active,root=trainingState.root;if(!root||!active)return;
 const models=trainingState.catalog?.models||[],selectedModel=models.find(model=>model.id===active.model),busy=!!active.busy||trainingState.sendLocks.has(active.id||trainingDraftKey(active))||trainingState.retryLocks.has(active.id)||trainingUploadBusy(active);
 const subjects=trainingMySubjects();
 if(active.id&&active.subject&&!subjects.includes(active.subject))subjects.push(active.subject);
 trainingSyncSelect('#trainingSubject',subjects.map(subject=>({id:typeof subject==='string'?subject:subject.id||subject.name,label:typeof subject==='string'?subject:subject.label||subject.name})),active.subject,trainingState.opening);
 // Forløb is chosen from Nu i faget, never in the list: without a forløb the mode would have nothing to go on.
 trainingSyncSelect('#trainingMode',(trainingState.index?.modes||trainingModes).filter(mode=>mode.id!=='topic'||active.topic).map(mode=>({id:mode.id,label:mode.label})),active.mode,busy||trainingState.opening);
 const modelOptions=models.map(model=>({id:model.id,label:model.name||model.id}));
 if(!models.some(model=>model.id===active.model))modelOptions.unshift({id:active.model||'gpt-6.1-sol',label:(active.model==='gpt-6.1-sol'?'GPT-6.1-Sol':active.model)+(models.length?' · utilgængelig':''),disabled:models.length>0});
 trainingSyncSelect('#trainingModel',modelOptions,active.model,busy||trainingState.opening||!models.length);
 const efforts=selectedModel?.reasoning_efforts||[],invalidEffort=!!(efforts.length&&!efforts.some(effort=>effort.id===active.reasoning_effort)),effortValue=selectedModel&&!efforts.length?'':active.reasoning_effort;trainingSyncSelect('#trainingEffort',efforts.length?efforts.map(effort=>({id:effort.id,label:reasoningLabel(effort.id)})):[{id:effortValue||'',label:selectedModel&&!efforts.length?'Standard':reasoningLabel(active.reasoning_effort||'medium')}],effortValue,busy||trainingState.opening||!efforts.length);
 const date=root.querySelector('#trainingDate');if(date.value!==(active.module_date||''))date.value=active.module_date||'';
 root.querySelector('#trainingScopeLabel').textContent=active.module_date?new Date(active.module_date+'T12:00:00').toLocaleDateString('da-DK',{day:'numeric',month:'short',year:'numeric'}):'Alle datoer';
 trainingPaintAttachments();
 const input=root.querySelector('#trainingInput'),send=root.querySelector('#trainingSend'),stop=root.querySelector('#trainingStop');
 // The writing field says what it is for: a new conversation in the subject, a conversation in the set, or the next answer.
 // Over an exercise it says what the tutor does with it: explains with small exercises, or makes new ones.
 const view=trainingState.view,writing=trainingWaitingExercise(active),hint=writing?'Spørg om det, du ikke forstår, eller bed om nye opgaver':active.mode==='correct'?'Vedhæft din besvarelse, og skriv hvad jeg skal se efter':view==='set'?'Skriv til '+(active.exam_title||'sættet'):view==='home'?(active.mode==='explain'?'Hvad vil du have forklaret?':'Spørg om hvad som helst i '+(active.subject||'dit fag')):view==='subjects'?'Spørg om hvad som helst':'Skriv dit svar';
 if(input.placeholder!==hint)input.placeholder=hint;
 // A box under the reply waits for the answer: it is where one writes, and the chat field waits behind a button.
 const tucked=trainingComposerTucked(active),form=root.querySelector('#trainingForm'),tuck=root.querySelector('#trainingTuck');
 if(form&&form.hidden!==tucked)form.hidden=tucked;if(tuck&&!tuck.hidden)tuck.hidden=true;
 // Opened over the exercise, the field has its way back: an × at its corner (and the pencil, pressed, in the bar).
 const closable=trainingComposerClosable(active),close=root.querySelector('[data-training-composer-close]');
 if(close&&close.hidden===closable)close.hidden=!closable;form?.classList?.toggle?.('can-close',closable);
 // The bar at the top holds the field's tools while it is tucked away; it changes with it.
 const barState=tucked?'tucked':closable?'open':'';
 trainingState.barTucked=barState;
 const modelName=root.querySelector('[data-training-tuck-model-name]'),modelLabel=[(models.find(model=>model.id===active.model)||{}).name||active.model||'',active.reasoning_effort?reasoningLabel(active.reasoning_effort):''].filter(Boolean).join(' · ');
 if(modelName&&modelName.textContent!==modelLabel)modelName.textContent=modelLabel;
 if(tucked)trainingFocusWriteOnce();
 trainingPaintTranslate();trainingTranslatePrefetch();
 send.disabled=busy||trainingState.opening||!trainingOnline()||(!input.value.trim()&&!trainingPendingFiles(active).length)||!!(models.length&&!selectedModel)||invalidEffort;send.hidden=!!active.busy;send.setAttribute('aria-busy',String(trainingState.sendLocks.has(active.id||trainingDraftKey(active))));
 stop.hidden=!active.busy;stop.disabled=trainingState.cancelLocks.has(active.id);stop.setAttribute('aria-busy',String(trainingState.cancelLocks.has(active.id)));
 // With the chat field put away while the reply to an exercise comes, its stop goes with it: a small one by the thinking.
 const thinkingStop=root.querySelector('#trainingThinkingStop');
 if(thinkingStop){const shown=!!active.busy&&tucked;if(thinkingStop.hidden===shown)thinkingStop.hidden=!shown;thinkingStop.disabled=trainingState.cancelLocks.has(active.id)}
 const notice=root.querySelector('#trainingNotice'),saveError=active.id&&trainingState.saveErrors.get(active.id),modelError=models.length&&!selectedModel?'Den valgte model er ikke tilgængelig. Opdatér modellisten, eller vælg en anden model.':'';
 const indexStatus=trainingIndexStatus(),indexLabel=indexStatus.indexing?'Indekserer dit fagmateriale'+(indexStatus.pending?' · '+indexStatus.pending+' tilbage':'')+' …':'';
 const noticeHtml=!trainingOnline()?`<span>Forbind AI for at starte træningen.</span><button type="button" data-training-connect>Åbn forbindelser${trainingHubIcon('chevron')}</button>`:saveError?`<span>Kladden er gemt lokalt, men ikke i appens historik: ${esc(saveError)}</span>`:trainingState.catalogError?`<span>${esc(trainingState.catalogError)}</span>`:modelError?`<span>${esc(modelError)}</span>`:invalidEffort?'<span>Vælg et tænkeniveau, som den valgte model understøtter.</span>':trainingState.indexError?`<span>${esc(trainingState.indexError)}</span><button type="button" data-training-index-retry>Prøv igen</button>`:indexStatus.error?`<span>Materialet kunne ikke klargøres: ${esc(indexStatus.error)}</span><button type="button" data-training-index-retry>Prøv igen</button>`:indexLabel?`<span class="training-index-status ${indexStatus.indexing?'is-indexing':''}">${esc(indexLabel)}</span>`:'';
 notice.hidden=!noticeHtml;if(notice._html!==noticeHtml||notice._htmlFirst!==notice.firstChild){notice.innerHTML=noticeHtml;notice._html=noticeHtml;notice._htmlFirst=notice.firstChild}
 const stopped=active.can_retry&&!active.error&&['Stoppet','cancelled'].includes(active.status);
 const error=trainingState.clientErrors.get(active.id||trainingDraftKey(active))||active.error||(stopped?'Svaret blev stoppet.':''),errorBox=root.querySelector('#trainingChatError');errorBox.classList.toggle('is-stopped',!!stopped);
 const errorHtml=error?`<p>${esc(error)}</p><button type="button" data-training-retry ${busy||!trainingOnline()?'disabled':''}>${trainingHubIcon('refresh')}Prøv igen</button>`:'';
 errorBox.hidden=!errorHtml;if(errorBox._html!==errorHtml||errorBox._htmlFirst!==errorBox.firstChild){errorBox.innerHTML=errorHtml;errorBox._html=errorHtml;errorBox._htmlFirst=errorBox.firstChild}
 trainingPaintSessionBar();trainingPaintMenu();
 trainingPaintWelcome();
}
// The pages around the conversation and the set pane are drawn in a background window too (the app often starts there); the conversation waits for a visible one.
function trainingPaint(options={}){
 const root=trainingState.root;if(root?.dataset)root.dataset.view=trainingState.view||'home';
 trainingPaintHub();trainingPaintTask();trainingPaintSetup();trainingPaintTopic();trainingPaintBelow();trainingPaintSetPane();trainingPaintAside();if(typeof trainingPaintMusic==='function')trainingPaintMusic();if(typeof trainingPaintSymbols==='function')trainingPaintSymbols();if(typeof trainingPaintClasses==='function')trainingPaintClasses();if(typeof trainingPaintTenses==='function')trainingPaintTenses();if(typeof trainingPaintLevel==='function')trainingPaintLevel();if(typeof trainingPaintMistakes==='function')trainingPaintMistakes();if(typeof trainingPaintWords==='function')trainingPaintWords();if(typeof trainingPaintScheme==='function')trainingPaintScheme();
 if(!trainingIsVisible()){trainingPaintWelcome();trainingPaintSessionBar();return}
 trainingPaintHistory();trainingPaintMessages(options);trainingPaintControls();
}
function trainingRefreshConnection(){if(page==='training'&&trainingState.root?.isConnected){trainingPaintControls();trainingSchedulePoll();trainingScheduleIndexStatus()}}
function trainingLoadIndex(force=false){
 if(trainingState.indexPromise)return trainingState.indexPromise;
 if(trainingState.index&&!force){trainingPaintHistory();return trainingState.index}
 const request=api('training').then(result=>{
  trainingState.index=result;trainingState.indexError='';trainingTellReady();if(result.source_status)trainingState.sourceStatus=result.source_status;for(const summary of result.sessions||[])trainingRemember(summary);
  const subjects=trainingMySubjects();
  if(subjects.length&&trainingState.active&&!trainingState.active.id&&!subjects.includes(trainingState.active.subject)){trainingState.active.subject=subjects[0];trainingHydrateComposer()}
  if(page==='training'){trainingPaint();trainingScheduleIndexStatus()}return result;
 }).catch(error=>{trainingState.indexError='Træningens status kunne ikke hentes: '+error.message;trainingPaintControls();throw error}).finally(()=>{trainingState.indexPromise=null});
 trainingState.indexPromise=request;request.catch(()=>{});return request;
}
function trainingLoadModels(force=false){
 if(trainingState.catalogPromise)return trainingState.catalogPromise;
 if(trainingState.catalog&&!force)return trainingState.catalog;
 const request=api('training-models',{refresh:force},30000).then(result=>{trainingState.catalog=result;trainingState.catalogError='';trainingPaintControls();return result}).catch(error=>{trainingState.catalogError=error.message;trainingPaintControls();throw error}).finally(()=>{trainingState.catalogPromise=null;trainingPaintControls()});
 trainingState.catalogPromise=request;trainingPaintControls();request.catch(()=>{});return request;
}
function trainingNew(settings={},options={}){
 const previous=trainingState.active;trainingCaptureComposer(previous);if(previous?.id)trainingFlushSave(previous.id).catch(()=>{});
 clearTimeout(trainingState.pollTimer);trainingState.pollTimer=null;trainingState.epoch++;trainingState.opening=false;
 const active=trainingBlank({...previous,id:'',messages:[],attachments:[],pending_attachments:[],busy:false,status:'ready',status_message:'',stage:'',error:'',draft:'',exam_set:'',exam_title:'',exam_task:'',exam_task_label:'',drill:null,topic:null,similar:null,...settings});
 trainingState.taskChat=false;
 trainingState.active=active;trainingState.preferences={subject:active.subject,mode:active.mode,model:active.model,reasoning_effort:active.reasoning_effort,module_date:active.module_date||''};trainingStore('preferences',trainingState.preferences);
 if(!options.restoreDraft)trainingSetDraft('',active);
 trainingCloseOverlay();trainingCloseMenu();
 trainingPersistActive();trainingHydrateComposer();trainingPaint({reset:true});trainingFocusComposer();
}
// A question begun on the start page or a subject's page follows when its subject or its date is chosen. One that is
// begun in the other subject already stays there, and so does this one.
function trainingNewAsked(start){
 const from=trainingState.active,written=from&&!from.messages?.length&&['subjects','home'].includes(trainingState.view)?trainingCaptureComposer(from):'',key=trainingDraftKey(from);
 start();
 if(!written.trim()||trainingCurrentDraft().trim())return;
 if(key!==trainingDraftKey())trainingSetDraft('',from);
 trainingSetDraft(written);trainingHydrateComposer();trainingPaintControls();
}
async function trainingOpen(id,{focus=true}={}){
 if(typeof id!=='string'||!id)return;
 if(trainingState.active?.id===id&&trainingState.opening)return;
 if(trainingState.active?.id!==id)trainingState.taskChat=false;
 const previous=trainingState.active;trainingCaptureComposer(previous);if(previous?.id)trainingFlushSave(previous.id).catch(()=>{});
 clearTimeout(trainingState.pollTimer);trainingState.pollTimer=null;
 const epoch=++trainingState.epoch;trainingState.opening=true;trainingState.active={...(trainingState.active?.id===id?trainingState.active:trainingBlank()),...(trainingState.sessions.get(id)||{}),id};
 trainingCloseOverlay();trainingCloseMenu();
 trainingHydrateComposer();trainingPaint({reset:true});
 try{
  const session=trainingRemember(await api('training-session',{id},30000));
  if(epoch!==trainingState.epoch||trainingState.active?.id!==id)return;
  trainingCaptureComposer();trainingState.active=session;trainingState.opening=false;trainingState.clientErrors.delete(id);
  // The session can come while the material is being indexed: its status is asked after until it is done, else
  // "Indekserer dit fagmateriale …" stays under the conversation (13.12.2026).
  trainingScheduleIndexStatus();
  // One task of a set opens as the task it is, not as a conversation (unless the student asked to talk about it).
  if(session.exam_task&&trainingState.view==='chat'&&!trainingState.taskChat){trainingState.view='task';trainingState.project=session.exam_set||''}
  // A conversation that never got its first line is shown as a new one: on its set's page, or on the start page.
  if(trainingState.view==='chat'&&!session.messages?.length&&!session.busy&&!session.error){trainingState.view=session.exam_set?'set':'home';trainingState.project=session.exam_set||''}
  trainingPersistActive();trainingHydrateComposer();trainingLayout();trainingPaint({reset:true});if(focus)trainingFocusComposer();trainingSchedulePoll();
 }catch(error){if(epoch===trainingState.epoch){trainingState.opening=false;trainingState.clientErrors.set(id,'Samtalen kunne ikke åbnes: '+error.message);trainingPaint()}}
}
// A model that is picked (in the chat field or the bar above) starts at its own level, its first one, or none when it
// has no levels. Another model's level could be one it lacks: Send stood greyed out, and the app refused the model.
function trainingModelEffort(model){return model.reasoning_effort??model.reasoning_efforts?.[0]?.id??null}
function trainingSettings(patch){
 const active=trainingState.active;if(!active||active.busy)return;
 Object.assign(active,patch);if(active.id){trainingState.sessions.set(active.id,active);trainingQueueSave(active.id,patch).catch(()=>{})}
 Object.assign(trainingState.preferences,patch);trainingStore('preferences',trainingState.preferences);trainingPersistActive();trainingPaintControls();trainingPaintHistory();trainingPaintBelow();
}
function trainingQueueSave(id,patch,{debounce=false}={}){
 trainingState.saveBuffers.set(id,{...(trainingState.saveBuffers.get(id)||{}),...patch});trainingState.editVersions.set(id,(trainingState.editVersions.get(id)||0)+1);
 clearTimeout(trainingState.saveTimers.get(id));trainingState.saveTimers.delete(id);
 if(debounce){trainingState.saveTimers.set(id,setTimeout(()=>trainingFlushSave(id).catch(()=>{}),350));return Promise.resolve()}
 return trainingFlushSave(id);
}
function trainingFlushSave(id){
 clearTimeout(trainingState.saveTimers.get(id));trainingState.saveTimers.delete(id);
 const patch=trainingState.saveBuffers.get(id),previous=trainingState.saveQueues.get(id)||Promise.resolve();if(!patch)return previous;
 trainingState.saveBuffers.delete(id);const version=trainingState.editVersions.get(id);
 const request=previous.catch(()=>{}).then(()=>api('training-save',{session_id:id,...patch},30000)).then(result=>{
  const shown=trainingState.active;
  trainingState.saveErrors.delete(id);trainingRemember(result);
  if(trainingState.editVersions.get(id)===version){const raw=trainingSession(result),cached=trainingState.sessions.get(id);if(raw&&cached){for(const key of ['mode','model','reasoning_effort','drill'])if(raw[key]!==undefined)cached[key]=raw[key];if(trainingState.active?.id===id)trainingState.active=cached}}
  // A save that comes back with a reply that finished meanwhile shows it: nothing else will (the wait for it ends here).
  const now=trainingState.active;
  if(now?.id===id){if(shown?.id===id&&(!!shown.busy!==!!now.busy||(shown.messages_revision||'')!==(now.messages_revision||'')))trainingPaint();else trainingPaintControls()}
  return result;
 }).catch(error=>{trainingState.saveErrors.set(id,error.message);if(trainingState.active?.id===id)trainingPaintControls();throw error}).finally(()=>{if(trainingState.saveQueues.get(id)===request)trainingState.saveQueues.delete(id)});
 trainingState.saveQueues.set(id,request);return request;
}
async function trainingEnsureSession(epoch){
 const active=trainingState.active;if(active?.id)return active;
 const settings={subject:active.subject,mode:active.mode,model:active.model,reasoning_effort:active.reasoning_effort,module_date:active.module_date||'',...(active.exam_set?{exam_set:active.exam_set}:{}),...(active.exam_set&&active.exam_task?{exam_task:active.exam_task}:{}),...(active.drill&&TRAINING_DRILL_SKILLS.includes(active.mode)?{drill:active.drill}:{}),...(active.similar&&!active.exam_set?{similar:{set:active.similar.set,task:active.similar.task}}:{})};
 // A forløb goes with the request only: the session that comes back says which forløb it is (its title and dates).
 const session=trainingRemember(await api('training-create',{...settings,...(active.topic&&active.mode==='topic'?{topic:active.topic}:{})},30000));
 if(epoch!==trainingState.epoch)return null;
 const draft=trainingCaptureComposer(active),blankKey=trainingDraftKey(active);
 trainingState.active={...session,...settings};trainingState.sessions.set(session.id,trainingState.active);trainingState.drafts[blankKey]='';trainingState.drafts[session.id]=draft;trainingStore('drafts',trainingState.drafts);const input=trainingState.root?.querySelector('#trainingInput');if(input)input.dataset.trainingDraftKey=session.id;trainingPersistActive();return trainingState.active;
}
// Pressing a choice under a question answers it: the choice is sent as the student's message, letter and text.
// What stands in the writing field is left as it is.
function trainingChoose(button){
 if(button.disabled)return;
 const active=trainingState.active,message=active?.messages?.find(message=>String(message.id||'')===button.dataset.trainingOptionMessage);
 const options=message?trainingReplyChoices(message,{fromText:true}).options:[],index=Number(button.dataset.trainingOption);
 // (The form's own submit calls trainingSend() without a choice; only a string from here is one.)
 if(!message||active.messages[active.messages.length-1]!==message||!Number.isInteger(index)||!options[index])return;
 trainingSend(trainingOptionAnswer(options,index),{message_id:String(message.id||''),kind:'choice',values:index});
}
// answer: the values of an answer pressed into an exercise, sent beside its text (trainingAnswerValues).
// The conversation's model, or its level, is not on the connection: nothing can be sent before another is chosen.
function trainingModelMissing(active=trainingState.active){
 const models=trainingState.catalog?.models||[],model=models.find(model=>model.id===active?.model);
 return models.length>0&&(!model||!!model.reasoning_efforts?.length&&!model.reasoning_efforts.some(effort=>effort.id===active.reasoning_effort));
}
async function trainingSend(choice='',answer=null){
 const initial=trainingState.active;if(!initial||initial.busy||trainingState.opening||trainingState.retryLocks.has(initial.id)||trainingUploadBusy(initial)||!trainingOnline())return;
 // The notice under the chat field says so; the page of a set's task has none.
 if(trainingModelMissing(initial)){trainingPaintControls();if(trainingState.view==='task')toast('Den valgte model er ikke tilgængelig. Vælg en anden under Værktøjer.');return}
 const picked=typeof choice==='string'?choice.trim():'',typed=trainingCaptureComposer(initial).trim(),draft=picked||typed;
 const originalKey=trainingDraftKey(initial),text=draft||(trainingPendingFiles(initial).length?'Hjælp mig med de vedhæftede filer.':'');if(!text||trainingState.sendLocks.has(originalKey))return;
 // A pressed choice goes by itself: files that wait for the next written message stay where they are.
 const epoch=trainingState.epoch,keys=[originalKey];trainingState.sendLocks.add(originalKey);trainingState.clientErrors.delete(originalKey);if(picked)trainingAnswerKeys().add(originalKey);
 // The first line turns the new conversation into the conversation itself.
 if(trainingState.view!=='chat'&&trainingState.view!=='task'){trainingState.view='chat';trainingLayout()}
 trainingPaint();
 let id='';
 try{
  const active=await trainingEnsureSession(epoch);if(!active||epoch!==trainingState.epoch)return;id=active.id;keys.push(id);trainingState.sendLocks.add(id);if(picked)trainingAnswerKeys().add(id);
  await trainingFlushSave(id);if(epoch!==trainingState.epoch||trainingState.active?.id!==id)return;
  const current=trainingState.active,attachmentIds=picked?[]:[...(current.pending_attachments||[])],failed=trainingState.failedSends.get(id),sameFailed=failed?.message===text&&JSON.stringify(failed.attachment_ids||[])===JSON.stringify(attachmentIds),requestId=sameFailed?failed.request_id:trainingUuid();
  const structured=picked&&answer&&typeof answer==='object'?answer:null;
  const pageLine=!picked&&!!trainingState.pageLine&&text===trainingState.pageLine;trainingState.pageLine='';
  // Written in the chat field (not in the box under an exercise, not a pressed choice): the app tells the tutor when an
  // exercise waited beside it (the pencil, 6.12.2026).
  const body={session_id:id,message:text,request_id:requestId,model:current.model,reasoning_effort:current.reasoning_effort,mode:current.mode,attachment_ids:attachmentIds,...(structured?{answer:structured}:{}),...(pageLine?{page_line:true}:{}),...(typeof trainingVoiceMark==='function'?trainingVoiceMark(text):{}),...(picked?{}:{chat_field:true})};
  trainingState.failedSends.set(id,body);if(picked)trainingState.choiceSends.set(id,picked);else trainingState.choiceSends.delete(id);
  if(structured)trainingState.answerSends.set(id,structured);else trainingState.answerSends.delete(id);
  trainingState.awaitedReplies.add(requestId);trainingPaintControls();
  const session=trainingRemember(await api('training-send',body,30000));trainingState.failedSends.delete(id);trainingState.choiceSends.delete(id);trainingState.answerSends.delete(id);
  // Gone on to something else before the app answered: what was sent does not stand in this conversation's field again.
  if(epoch!==trainingState.epoch||trainingState.active?.id!==id){if(trainingCurrentDraft(session).trim()===text){trainingSetDraft('',session);if(trainingState.active?.id===id)trainingHydrateComposer()}return}
  trainingCaptureComposer();trainingState.active=session;trainingState.clientErrors.delete(id);
  if(trainingCurrentDraft(session).trim()===text){trainingSetDraft('',session);trainingHydrateComposer()}else trainingQueueSave(id,{draft:trainingCurrentDraft(session)},{debounce:true});
  trainingPersistActive();trainingPaint();trainingScrollToBottom(true);trainingSchedulePoll();trainingFocusComposer();
 }catch(error){const key=id||originalKey;trainingState.clientErrors.set(key,error.message);if(epoch===trainingState.epoch){trainingPaint();trainingFocusComposer()}}
 finally{for(const key of keys){trainingState.sendLocks.delete(key);trainingAnswerKeys().delete(key)}if(epoch===trainingState.epoch)trainingPaint()}
}
function trainingSchedulePoll(delay=null){
 clearTimeout(trainingState.pollTimer);trainingState.pollTimer=null;
 if(!trainingIsVisible()||!trainingState.active?.id||!trainingState.active.busy)return;
 trainingState.pollTimer=setTimeout(()=>trainingPoll(),delay??180);
}
async function trainingPoll(){
 if(!trainingIsVisible()||!trainingState.active?.id||!trainingState.active.busy)return;
 const id=trainingState.active.id,epoch=trainingState.epoch;
 if(trainingState.polling?.id===id&&trainingState.polling.epoch===epoch)return trainingState.polling.promise;
 const promise=api('training-session',{id,...(trainingState.active.messages_revision?{messages_revision:trainingState.active.messages_revision}:{})},20000).then(result=>{
  const session=trainingRemember(result);trainingState.pollFailures=0;
  if(epoch!==trainingState.epoch||trainingState.active?.id!==id)return;
  const before=trainingState.active,delta=trainingSession(result);
  const sameChat=trainingState.view==='chat'&&before.messages_revision&&before.messages_revision===session.messages_revision&&before.messages===session.messages&&!trainingState.clientErrors.has(id);
  const onlyStream=sameChat&&Object.keys(delta).every(key=>key==='stream'||before[key]===session[key]||typeof session[key]==='object'&&JSON.stringify(before[key])===JSON.stringify(session[key]));
  trainingState.active=session;trainingState.clientErrors.delete(id);
  if(!onlyStream)trainingPaint();
  else if(before.stream?.id!==session.stream?.id||before.stream?.revision!==session.stream?.revision||before.stream?.content!==session.stream?.content)trainingPaintMessages();
  trainingSchedulePoll();
 }).catch(error=>{
  if(epoch!==trainingState.epoch||trainingState.active?.id!==id)return;
  trainingState.pollFailures++;trainingState.clientErrors.set(id,'Forbindelsen blev afbrudt. Samtalen er gemt. '+error.message);trainingPaintControls();trainingSchedulePoll(Math.min(6000,1500*trainingState.pollFailures));
 }).finally(()=>{if(trainingState.polling?.promise===promise)trainingState.polling=null});
 trainingState.polling={id,epoch,promise};return promise;
}
// Stopped while an answer to an exercise was judged: the app takes the answer back (withdraw), and the exercise is open
// again with what was written in it (trainingExerciseDrafts), the writing mark at the end of its first field.
function trainingFocusAnswer(){
 if(!trainingWaitingExercise())return;
 const nodes=trainingState.root?.querySelectorAll?.('#trainingMessages [data-training-message]')||[],last=nodes[nodes.length-1];
 const field=last?.querySelector?.('[data-training-write],[data-training-blank],[data-training-recall]');if(!field)return;
 field.focus({preventScroll:true});const end=String(field.value||'').length;field.setSelectionRange?.(end,end);
}
async function trainingCancel(){
 const active=trainingState.active,id=active?.id;if(!id||!active.busy||trainingState.cancelLocks.has(id))return;
 const epoch=trainingState.epoch;trainingState.cancelLocks.add(id);trainingPaintControls();
 try{const session=trainingRemember(await api('training-cancel',{session_id:id,withdraw:true},30000));if(epoch===trainingState.epoch&&trainingState.active?.id===id){trainingState.active=session;trainingState.clientErrors.delete(id);trainingPaint();trainingSchedulePoll();trainingFocusAnswer()}}
 catch(error){trainingState.clientErrors.set(id,'Kunne ikke stoppe svaret: '+error.message);if(epoch===trainingState.epoch)trainingPaintControls()}
 finally{trainingState.cancelLocks.delete(id);if(epoch===trainingState.epoch)trainingPaintControls()}
}
async function trainingRetry(){
 const active=trainingState.active,id=active?.id;if(!active||active.busy||!trainingOnline())return;
 // A send that never reached the app is sent again as it was: the pressed choice, or what stands in the field.
 if(!id||trainingState.failedSends.has(id))return trainingSend(trainingState.choiceSends.get(id)||'',trainingState.answerSends.get(id)||null);
 if(trainingState.clientErrors.has(id)&&!active.error){if(trainingState.opening)return;return trainingOpen(id,{focus:false})}
 if(trainingState.retryLocks.has(id))return;
 // A set's task is shown on its own page: the press and a refusal are seen there too.
 const epoch=trainingState.epoch,paint=()=>{trainingPaintControls();trainingPaintTask()};trainingState.retryLocks.add(id);paint();
 try{await trainingFlushSave(id);const session=trainingRemember(await api('training-retry',{session_id:id,...(active.retry_request_id?{request_id:active.retry_request_id}:{}),model:active.model,reasoning_effort:active.reasoning_effort,mode:active.mode},30000));if(active.retry_request_id)trainingState.awaitedReplies.add(active.retry_request_id);if(epoch===trainingState.epoch&&trainingState.active?.id===id){trainingState.active=session;trainingState.clientErrors.delete(id);trainingPaint();trainingSchedulePoll()}}
 catch(error){trainingState.clientErrors.set(id,error.message)}
 finally{trainingState.retryLocks.delete(id);if(epoch===trainingState.epoch)paint()}
}
function trainingResume(){
 if(!trainingIsVisible())return;
 trainingPaint();trainingSchedulePoll(30);trainingScheduleIndexStatus(30);
}
document.addEventListener('pointerdown',event=>{
 if(page!=='training'||!trainingState.translate?.open||!trainingTranslateShown())return;
 const target=event.target,panel=trainingState.root?.querySelector('#trainingTranslate');
 if(panel?.contains?.(target)||target?.closest?.('[data-training-translate-toggle],[data-tr-menu^="tools:"],#trainingMenu'))return;
 // Ordbogen keeps nothing (11.12.2026): a press anywhere else, an exercise's answer field too, closes it.
 trainingTranslateOpen(false,{focus:false});
},true);
document.addEventListener('visibilitychange',()=>{if(page==='training'){if(document.hidden){clearTimeout(trainingState.pollTimer);trainingState.pollTimer=null;clearTimeout(trainingState.indexTimer);trainingState.indexTimer=null}else trainingResume()}});
if(typeof window!=='undefined')window.addEventListener('focus',trainingResume);
document.addEventListener('lectio-visibilitychange',()=>{if(page==='training'&&(window.lectioNativeVisible??window.lectioNativeActive)!==false)trainingResume()});

// ---------------------------------------------------------------------------------------------------------------
// Around the conversation: the start page (a new conversation with the subject's ways to train), the library of
// exam sets, and one page per set. A set is a project: its conversations are kept with it, and the tutor in them
// reads that set. Every card starts an ordinary training session; the conversation above does the rest.
const trainingHubIcons={
 examset:'<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4"/><path d="m9.5 14.5 2 2 3.5-4"/>',
 correct:'<circle cx="12" cy="12" r="9"/><path d="m8 12.5 3 3 5-6"/>',
 bilag:'<path d="M4 4v16h16"/><path d="M8 16v-4M12 16V8M16 16v-6"/>',
 calc:'<rect x="5" y="3" width="14" height="18" rx="2.5"/><path d="M8.5 7.5h7"/><path d="M8.5 12h.01M12 12h.01M15.5 12h.01M8.5 16h.01M12 16h.01M15.5 16h.01"/>',
 models:'<rect x="3.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.6"/>',
 discuss:'<path d="M4 5h10a2 2 0 0 1 2 2v4a2 2 0 0 1-2 2H9l-3.5 3v-3H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z"/><path d="M19 9.5h1a2 2 0 0 1 2 2V15a2 2 0 0 1-2 2h-.5v3L16 17h-3.5"/>',
 concepts:'<path d="M5 4h9a4 4 0 0 1 4 4v12H9a4 4 0 0 1-4-4z"/><path d="M9 9h5M9 13h5"/>',
 writing:'<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>',
 text:'<path d="M5 5h14M5 9.5h14M5 14h9M5 18.5h6"/>',
 grammar:'<path d="M3 18 8 6l5 12"/><path d="M5 14h6"/><circle cx="17.5" cy="14.5" r="3.5"/><path d="M21 11v7"/>',
 vocab:'<path d="M3 6h9M7.5 4v2M5 6c.5 3 2.3 5.4 5 6.8M10 6c-.5 3-2.3 5.4-5 6.8"/><path d="m12 20 4-9 4 9M13.4 17h5.2"/>',
 oral:'<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7"/>',
 quiz:'<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.6 2.2c-.7.4-1.1 1-1.1 1.8"/><path d="M12 17h.01"/>',
 explain:'<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/>',
 chat:'<path d="M5 5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-7l-5 4v-4H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z"/>',
 practice:'<path d="M6 8v8M3.5 10v4M18 8v8M20.5 10v4M6 12h12"/>',
 assignments:'<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4"/><path d="M10 13h5M10 17h5"/>',
 exam:'<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4"/><path d="m9.5 14.5 2 2 3.5-4"/>',
 open:'<path d="M14 4h6v6"/><path d="M20 4 11 13"/><path d="M19 14v4a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h4"/>',
 restart:'<path d="M4 12a8 8 0 1 0 2.6-5.9"/><path d="M4 4v5h5"/>',
 refresh:'<path d="M20 12a8 8 0 1 1-2.6-5.9"/><path d="M20 4v5h-5"/>',
 history:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
 list:'<path d="M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01"/>',
 arrow:'<path d="M5 12h14M13 6l6 6-6 6"/>',
 back:'<path d="M19 12H5M11 6l-6 6 6 6"/>',
 chevron:'<path d="m9.5 6 6 6-6 6"/>',
 close:'<path d="M6 6l12 12M18 6 6 18"/>',
 upload:'<path d="M12 16V5M7.5 9.5 12 5l4.5 4.5"/><path d="M5 19h14"/>',
 split:'<rect x="3" y="4.5" width="18" height="15" rx="3"/><path d="M12.5 4.5v15"/>',
 window:'<rect x="3" y="7" width="13" height="12" rx="2.5"/><path d="M8 7V6a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-3"/>',
 sidebar:'<rect x="3" y="4.5" width="18" height="15" rx="3.5"/><path d="M9.5 4.5v15"/>',
 camera:'<path d="M4 8.6A2.1 2.1 0 0 1 6.1 6.5h1.6l1.2-1.8a1 1 0 0 1 .8-.4h4.6a1 1 0 0 1 .8.4l1.2 1.8h1.6A2.1 2.1 0 0 1 20 8.6v8.3a2.1 2.1 0 0 1-2.1 2.1H6.1A2.1 2.1 0 0 1 4 16.9z"/><circle cx="12" cy="12.6" r="3.4"/>',
 compose:'<path d="M11.5 4.5H7.5a3 3 0 0 0-3 3v9a3 3 0 0 0 3 3h9a3 3 0 0 0 3-3v-4"/><path d="M17.6 3.6a1.9 1.9 0 0 1 2.8 2.8L12.5 14.3l-3.5.8.8-3.5z"/>',
 folder:'<path d="M3.5 8A2.5 2.5 0 0 1 6 5.5h3.2l2 2.2H18a2.5 2.5 0 0 1 2.5 2.5V16a2.5 2.5 0 0 1-2.5 2.5H6A2.5 2.5 0 0 1 3.5 16z"/>',
 search:'<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
 more:'<circle cx="5.5" cy="12" r="1.45" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.45" fill="currentColor" stroke="none"/><circle cx="18.5" cy="12" r="1.45" fill="currentColor" stroke="none"/>',
 trash:'<path d="M4.5 7h15M9.5 7V5.2A1.2 1.2 0 0 1 10.7 4h2.6a1.2 1.2 0 0 1 1.2 1.2V7M6.5 7l.8 11.2A2 2 0 0 0 9.3 20h5.4a2 2 0 0 0 2-1.8L17.5 7"/>',
 pencil:'<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>',
 plus:'<path d="M12 5v14M5 12h14"/>',
 up:'<path d="M12 19V5M6 11l6-6 6 6"/>',
 down:'<path d="M12 5v14M6 13l6 6 6-6"/>',
 calendar:'<rect x="3.5" y="5" width="17" height="15.5" rx="3"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
 copy:'<rect x="8.5" y="8.5" width="11.5" height="11.5" rx="2.5"/><path d="M15.5 5H6.5A2.5 2.5 0 0 0 4 7.5v9"/>',
 check:'<path d="m5 12.5 4.5 4.5L19 7.5"/>',
 half:'<circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 0 1 0 16z" fill="currentColor" stroke="none"/>',
 translate:'<path d="M3 6h9M7.5 4v2M5 6c.5 3 2.3 5.4 5 6.8M10 6c-.5 3-2.3 5.4-5 6.8"/><path d="m12 20 4-9 4 9M13.4 17h5.2"/>',
 book:'<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 20.5A2.5 2.5 0 0 0 6.5 23H20"/>',
 // The marks of the conversation's Værktøjer menu (6.12.2026, asked for: icons that match the app's). The sliders, the
 // open book, the spark and the paper clip are the app's own (paths in app.js); the rest are drawn like them.
 tools:'<path d="M4 7h7m4 0h5M4 17h3m4 0h9"/><circle cx="13" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
 ask:'<path d="M5.5 4.5h13A2.5 2.5 0 0 1 21 7v7.5a2.5 2.5 0 0 1-2.5 2.5H12l-4.5 3.5V17h-2A2.5 2.5 0 0 1 3 14.5V7a2.5 2.5 0 0 1 2.5-2.5z"/><path d="M10.1 9.1a2 2 0 1 1 3 1.7c-.7.4-1.1.8-1.1 1.5"/><path d="M12 14.4h.01"/>',
 table:'<rect x="3" y="4.5" width="18" height="15" rx="3"/><path d="M3 9.5h18M9 9.5v10M15 9.5v10"/>',
 dictionary:'<path d="M12 6C9 4 5 4 3 5v15c3-1 6-1 9 1 3-2 6-2 9-1V5c-2-1-6-1-9 1v15"/>',
 level:'<path d="M5 19v-3M10 19v-7M15 19V9M20 19V5"/>',
 model:'<path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5z"/>',
 write:'<path d="M4.5 19.5h3.2L18.5 8.7l-3.2-3.2L4.5 16.3z"/><path d="m13.6 7.2 3.2 3.2"/><path d="M12.5 19.5H20"/>',
 attach:'<path d="m20 11-8.5 8.5a5 5 0 0 1-7-7L13 4a3.5 3.5 0 0 1 5 5l-8.5 8.5a2 2 0 0 1-3-3L14 7"/>'};
function trainingHubIcon(name){return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${trainingHubIcons[name]||trainingHubIcons.chat}</svg>`}
// title: the card. hue: its own colour. start: what the student says to begin (empty = the student writes the first line).
const trainingSkills={
 examset:{title:'Eksamenssæt',hue:225,start:'Jeg vil øve hele sættet. Start med første opgave.'},
 correct:{title:'Rettelse',hue:150,start:''},
 bilag:{title:'Læs bilag',hue:205,start:'Jeg vil øve mig i at læse bilag. Giv mig det første.'},
 calc:{title:'Beregninger',hue:150,start:'Jeg vil træne beregninger. Giv mig den første opgave.'},
 models:{title:'Modeller og analyse',hue:265,start:'Jeg vil træne i at bruge fagets modeller. Giv mig en case.'},
 discuss:{title:'Diskussion og vurdering',hue:22,start:'Jeg vil træne diskussion og vurdering. Stil mig et spørgsmål.'},
 concepts:{title:'Begreber',hue:330,start:'Jeg vil træne fagbegreber. Spørg mig om det første.'},
 writing:{title:'Skriftlig fremstilling',hue:42,start:'Jeg vil træne skriftlig fremstilling. Giv mig et afsnit at skrive.'},
 text:{title:'Tekstanalyse',hue:265,start:'Jeg vil træne tekstanalyse. Vælg en tekst fra mit materiale, og stil det første spørgsmål.'},
 grammar:{title:'Grammatik',hue:150,start:'Jeg vil træne grammatik. Giv mig den første øvelse.'},
 vocab:{title:'Ordforråd',hue:205,start:'Jeg vil træne ordforråd. Start med de første ord.'},
 oral:{title:'Mundtlig eksamen',hue:355,start:'Jeg vil træne til mundtlig eksamen. Vær eksaminator, og giv mig et emne at lægge op til.'},
 practice:{title:'Øvelser',hue:120,start:'Giv mig en øvelse fra mit materiale. Lad mig prøve selv først.'},
 quiz:{title:'Quiz',hue:185,start:'Lav en quiz ud fra mit materiale. Stil ét spørgsmål ad gangen.'},
 explain:{title:'Forklaring',hue:42,start:''},
 topic:{title:'Forløb',hue:265,start:''},
 chat:{title:'Fri samtale',hue:225,start:''}};
// What a set's page offers. Each starts a conversation in the set; "pick" is the set's own tasks as a list.
const trainingSetActions={
 examset:{title:'Øv hele sættet',mode:'examset',icon:'examset',line:trainingSkills.examset.start},
 pick:{title:'Vælg en opgave',mode:'examset',icon:'list',line:'Vis mig sættets opgaver som knapper, så jeg kan trykke på den, jeg vil øve.'},
 bilag:{title:'Læs bilagene',mode:'bilag',icon:'bilag',line:'Jeg vil øve mig i at læse sættets bilag. Start med det første bilag.'},
 correct:{title:'Ret min besvarelse',mode:'correct',icon:'correct',line:''}};
// The grammar page: before a grammar conversation begins, the student picks the topics, how hard, and what kind of
// exercises. The choice is kept with the conversation (drill) and goes to the tutor with every turn.
// The Spanish tenses have their Danish names (10.12.2026, asked for; spanish_tenses.py renames earlier conversations).
const TRAINING_GRAMMAR={
 Spansk:[
  {group:'Verber i nutid',topics:['Ser og estar','Hay og estar','Regelmæssige verber i nutid','Uregelmæssige verber i nutid','Refleksive verber','Gustar og lignende verber']},
  {group:'Fortid',topics:['Førnutid','Afsluttet datid','Uafsluttet datid','Afsluttet eller uafsluttet datid']},
  {group:'Fremtid og andre former',topics:['Ir a + infinitiv','Fremtid','Fortids fremtid','Konjunktiv','Imperativ','Gerundium (estar + -ando)']},
  {group:'Navneord og tillægsord',topics:['Køn og tal','Bestemt og ubestemt kendeord','Tillægsord: bøjning og plads','Gradbøjning og sammenligning']},
  {group:'Småord',topics:['Por og para','Forholdsord (a, en, de, con)','Ejestedord','Personlige stedord (lo, la, le, se)','Spørgeord','Nægtelser (no, nunca, nada, nadie)']},
  {group:'Sætninger',topics:['Ordstilling','Bindeord (porque, aunque, sin embargo)','Relative stedord (que, quien, donde)']}],
 Engelsk:[
  {group:'Verber',topics:['Present simple og present continuous','Past simple og present perfect','Uregelmæssige verber','Fremtid (will, going to)','Passiv','Modalverber','If-sætninger','Indirekte tale']},
  {group:'Navneord og tillægsord',topics:['Ental og flertal','Kendeord (a, an, the)','Tillægsord og biord (-ly)','Gradbøjning og sammenligning','Genitiv (\'s og of)']},
  {group:'Småord',topics:['Forholdsord (in, on, at)','Some, any, much og many','Relative stedord (who, which, that)']},
  {group:'Sætninger',topics:['Ordstilling og do-omskrivning','Spørgsmål og nægtelse','Kongruens (he/she/it + s)']}]};
// The exercise page of the other skills and subjects, made the same way: the subject's topics for the skill.
// Skriftlig fremstilling in Spansk (19.12.2026, asked for: a whole rework): a row of writing exercises the tutor makes
// itself, from single sentences to short texts. The topics are the ways to write (writing_drills.py has what each is,
// by the same names; a test keeps them equal). The first heading is all of them, mixed: that is how one learns most.
const TRAINING_WRITING_GROUPS=[
 {group:'Enkelte sætninger',line:'Én sætning ad gangen: oversæt, svar, byg og fuldfør',topics:['Oversæt en sætning til spansk','Svar på et spørgsmål','Skriv en sætning med ordene','Fuldfør sætningen']},
 {group:'Byg og skriv om',line:'Gør sætninger længere, sæt dem sammen, skift tid, og ret fejl',topics:['Sæt to sætninger sammen','Udvid sætningen','Skriv om i en anden tid','Sig det samme med andre ord','Find og ret fejlene']},
 {group:'Små tekster',line:'Få sætninger, der hænger sammen: beskriv, fortæl, skriv en besked',topics:['Beskriv en person eller et sted','Fortæl, hvad der skete','Skriv en besked','Giv din mening','Oversæt et kort afsnit']}];
const TRAINING_WRITING=[{group:'Blandet træning',line:'Alle skriveøvelserne i skiftende rækkefølge, og dine fejl kommer igen',topics:TRAINING_WRITING_GROUPS.flatMap(group=>group.topics)},...TRAINING_WRITING_GROUPS];
// The tenses a writing row can be kept to (19.12.2026, asked for): chosen before the start, none is all of them. The
// names are the server's own (writing_drills.TENSES; a test keeps them equal).
const TRAINING_WRITING_TENSES=['Nutid','Førnutid','Afsluttet datid','Uafsluttet datid','Førdatid','Ir a + infinitiv','Fremtid','Førfremtid','Fortids fremtid','Fortids førfremtid','Konjunktiv'];
function trainingDrillTenses(drill){return TRAINING_WRITING_TENSES.filter(tense=>(drill?.tenses||[]).includes(tense))}
const TRAINING_DRILLS={
 Spansk:{grammar:TRAINING_GRAMMAR.Spansk,writing:TRAINING_WRITING,vocab:[
  {group:'Hverdag',topics:['Familie og venner','Bolig og hjem','Skole og uddannelse','Fritid og sport','Mad og drikke']},
  {group:'Samfund og arbejde',topics:['Arbejde og karriere','Virksomheder og handel','Turisme og rejser','Miljø og klima','Sundhed']},
  {group:'Kultur og sprog',topics:['Spansktalende lande','Medier og teknologi','Faste udtryk','Bindeord til tekster']}]},
 Engelsk:{grammar:TRAINING_GRAMMAR.Engelsk,vocab:[
  {group:'Hverdag',topics:['Family and friends','Home and housing','School and education','Leisure and sport','Food and drink']},
  {group:'Samfund og arbejde',topics:['Work and careers','Business and trade','Travel and tourism','Environment and climate','Health']},
  {group:'Kultur og sprog',topics:['English-speaking countries','Media and technology','Idioms and phrasal verbs','Linking words for essays']}]},
 'Almen sprogforståelse':{grammar:[
  {group:'Grammatik',topics:['Ordklasser','Sætningsled','Bøjning af navneord og udsagnsord','Kasus','Ledsætninger']},
  {group:'Sprog og kommunikation',topics:['Latinske ord og låneord','Sprogfamilier og sproghistorie','Lyd og udtale','Kommunikationsmodeller']}]},
 Dansk:{concepts:[
  {group:'Litteratur',topics:['Fortæller og synsvinkel','Personkarakteristik','Komposition','Tema og budskab','Genrer','Litteraturhistoriske perioder']},
  {group:'Sprog og stil',topics:['Sproglige virkemidler','Billedsprog','Ordklasser','Sætningsled','Kommaregler']},
  {group:'Argumentation og medier',topics:['Appelformer','Toulmins argumentationsmodel','Retoriske virkemidler','Journalistiske genrer','Film og billedanalyse']}]},
 Virksomhedsøkonomi:{calc:[
  {group:'Omkostninger og pris',topics:['Dækningsbidrag','Break-even','Prisoptimering','Faste og variable omkostninger','Begrænset kapacitet']},
  {group:'Budget og regnskab',topics:['Resultatbudget','Likviditetsbudget','Nøgletal for rentabilitet','Nøgletal for likviditet og soliditet','DuPont-modellen']},
  {group:'Investering og finansiering',topics:['Kapitalværdi','Intern rente','Annuitetslån','Moms og afgifter']}],concepts:[
  {group:'Virksomheden',topics:['Interessenter','Mission, vision og mål','Organisationsformer','Ledelse og motivation','CSR og bæredygtighed']},
  {group:'Strategi og marked',topics:['SWOT','Porters konkurrencekræfter','Porters generiske strategier','Ansoffs vækstmatrix','Markedsformer']},
  {group:'Drift og økonomi',topics:['Kapacitetsudnyttelse','Logistik og supply chain','Kvalitetsstyring','Finansiering','Regnskabets opbygning']}]},
 Afsætning:{calc:[
  {group:'Marked og pris',topics:['Markedsandele','Markedsvækst og indeks','Avance og prisberegning','Priselasticitet','Segmentstørrelse']}],concepts:[
  {group:'Marked og forbruger',topics:['Segmentering','Målgruppe og positionering','Købsadfærd','Markedsundersøgelser','Markedsformer']},
  {group:'Marketing',topics:['Marketingmix (4P)','Produktlivscyklus','Boston-matricen','Branding','AIDA og kommunikation','Digital markedsføring']},
  {group:'Internationalt',topics:['Internationalisering','Eksportformer','PESTEL']}]},
 'International økonomi':{calc:[
  {group:'Beregninger',topics:['Procent og indeks','BNP og økonomisk vækst','Betalingsbalancen','Valutakurser','Inflation','Arbejdsløshed og beskæftigelse']}],concepts:[
  {group:'Dansk økonomi',topics:['Konjunkturer','Finanspolitik','Pengepolitik','Økonomiske mål','Konkurrenceevne']},
  {group:'Verden',topics:['Frihandel og protektionisme','EU og euroen','Globalisering','Komparative fordele','Ulighed og fattigdom']}]},
 'Økonomisk grundforløb':{calc:[
  {group:'Beregninger',topics:['Procentregning','Indeks','Dækningsbidrag','Budget']}],concepts:[
  {group:'Begreber',topics:['Udbud og efterspørgsel','Det økonomiske kredsløb','Virksomhed og samfund','Markedsformer']}]},
 Erhvervscase:{calc:[
  {group:'Beregninger',topics:['Nøgletal','Dækningsbidrag','Break-even','Budget']}],concepts:[
  {group:'Caseanalyse',topics:['Situationsanalyse','SWOT','Strategi','Problemformulering','Handlingsplan']}]},
 Innovation:{concepts:[
  {group:'Innovation',topics:['Innovationsprocessen','Idégenerering','Business Model Canvas','Prototype og test','Entreprenørskab','Pitch']}]},
 Matematik:{calc:[
  {group:'Tal og procent',topics:['Procentregning','Rentesregning','Annuitet','Ligninger']},
  {group:'Funktioner',topics:['Lineære funktioner','Eksponentielle funktioner','Potensfunktioner','Andengradspolynomier','Regression']},
  {group:'Statistik og analyse',topics:['Deskriptiv statistik','Sandsynlighed','Differentialregning','Integralregning']}],concepts:[
  {group:'Begreber',topics:['Funktion og graf','Hældning og skæring','Fordoblings- og halveringskonstant','Middelværdi og median','Kvartiler og boksplot','Monotoniforhold']}]},
 Informatik:{calc:[
  {group:'Beregninger',topics:['Binære tal','Logiske udtryk','Algoritmers trin']}],concepts:[
  {group:'Begreber',topics:['Algoritmer','Datastrukturer','Databaser','Netværk og sikkerhed','Programmering','Brugervenlighed']}]},
 Historie:{concepts:[
  {group:'Perioder',topics:['Oplysningstiden og revolutionerne','Industrialiseringen','Imperialismen','Første verdenskrig','Mellemkrigstiden','Anden verdenskrig','Den kolde krig','Globaliseringen']},
  {group:'Metode',topics:['Kildekritik','Historiebrug','Årsag og virkning']}]},
 Samfundsfag:{concepts:[
  {group:'Politik',topics:['Ideologier','Partier og vælgere','Demokrati og magtdeling','EU','International politik']},
  {group:'Sociologi',topics:['Identitet og socialisering','Social ulighed','Velfærdsstaten']},
  {group:'Økonomi og metode',topics:['Økonomisk politik','Kvalitativ og kvantitativ metode']}]},
 Erhvervsret:{concepts:[
  {group:'Ret',topics:['Aftaleret','Køberet: mangler og forsinkelse','Erstatningsret','Ansættelsesret','Selskabsret','Markedsføringsret','Konkurs og insolvens','Persondataret (GDPR)']}]},
 Studieområdet:{concepts:[
  {group:'Metode',topics:['Problemformulering','Kvalitativ og kvantitativ metode','Taksonomi','Kildekritik','Fagligt samspil']}]},
 Idræt:{concepts:[
  {group:'Idræt',topics:['Træningsprincipper','Kondition og styrke','Fysiologi','Kost og præstation','Idrætspsykologi']}]},
 Musik:{concepts:[
  {group:'Musik',topics:['Skalaer og akkorder','Rytme og takt','Musikhistorie','Genrer','Instrumenter og besætning','Musikanalyse']}]}};
const TRAINING_DRILL_SKILLS=['grammar','vocab','calc','concepts','writing'];
// How hard, in words from very easy to very hard (asked for on 5 Dec 2026 instead of the grade scale 02-12): the ids
// 1-5 stay what is kept and sent. Never remembered: a group's page opens with none chosen, and Start waits for one.
const TRAINING_DRILL_LEVELS=[{id:1,label:'Meget let'},{id:2,label:'Let'},{id:3,label:'Mellem'},{id:4,label:'Svær'},{id:5,label:'Meget svær'}];
function trainingDrillLevelName(id){return (TRAINING_DRILL_LEVELS.find(item=>item.id===id)||TRAINING_DRILL_LEVELS[2]).label}
const TRAINING_DRILL_KINDS=[{id:'mixed',title:'Blandet',line:'Skifter mellem alle slags øvelser',icon:'practice'},{id:'form',title:'Fast form',line:'Samme slags øvelse hver gang',icon:'list'},{id:'errors',title:'Fokus på fejl',line:'Find og ret fejlen. Dine egne fejl kommer igen',icon:'correct'},{id:'test',title:'Test dig selv',line:'10 opgaver i træk og en score til sidst',icon:'quiz'}];
// What the sentences are about (grammar and vocabulary): the school's own topics and material, or everyday themes the
// tutor makes up. "school" is the page's start and is not sent, so earlier choices are as they were.
const TRAINING_DRILL_THEMES=[{id:'school',title:'Skolens emner',line:'Bygger på det, I har om i faget, og dit materiale',icon:'book'},{id:'free',title:'Frie emner',line:'Opdigtede hverdagsemner, ikke fra pensum',icon:'chat'}];
const TRAINING_DRILL_THEME_SKILLS=['grammar','vocab','writing'];
// A writing row has no kind of exercise to choose: its topics are the kinds, and the student always writes.
function trainingDrillHasKinds(skill){return skill!=='writing'}
// What a skill's topics are called on its page: the ways to write are exercises, not topics.
function trainingDrillNoun(skill,count){return skill==='writing'?(count===1?'øvelse':'øvelser'):(count===1?'emne':'emner')}
const TRAINING_DRILL_FORM_NAMES={fill:'Udfyld huller',choice:'Vælg det rigtige',match:'Forbind',order:'Sæt i rækkefølge',translate:'Oversæt',write:'Skriv selv',calculate:'Regn selv',explain:'Forklar med egne ord'};
const TRAINING_DRILL_FORMS_BY_SKILL={grammar:['fill','choice','match','order','translate','write'],vocab:['choice','match','fill','translate','write'],calc:['calculate','fill','choice','order'],concepts:['choice','match','fill','explain']};
function trainingDrillForms(skill){return (TRAINING_DRILL_FORMS_BY_SKILL[skill]||TRAINING_DRILL_FORMS_BY_SKILL.grammar).map(id=>({id,label:TRAINING_DRILL_FORM_NAMES[id]}))}
function trainingDrillTopics(subject,skill='grammar'){return TRAINING_DRILLS[String(subject||'').trim()]?.[skill]||null}
function trainingGrammarTopics(subject){return TRAINING_DRILLS[String(subject||'').trim()]?.grammar||null}
function trainingSkillName(skill){return trainingSkills[skill]?.title||'Øvelser'}
// The choice being made for a subject's skill. Only the kind of exercises (and its fixed form) and what they are about
// are remembered; the topics and how hard are chosen anew each time a group's page opens (asked for on 5 Dec 2026).
function trainingDrillDraft(subject,skill='grammar'){
 const all=trainingState.drills||(trainingState.drills=trainingStored('drills',{})),key=String(subject||'')+(skill==='grammar'?'':'|'+skill),ready=trainingState.drillReady||(trainingState.drillReady=new WeakSet());
 if(all[key]&&ready.has(all[key]))return all[key];
 const forms=trainingDrillForms(skill),saved=all[key]&&typeof all[key]==='object'?all[key]:{};
 const draft={topics:[],level:0,kind:TRAINING_DRILL_KINDS.some(kind=>kind.id===saved.kind)?saved.kind:'mixed',form:forms.some(form=>form.id===saved.form)?saved.form:forms[0].id,
  ...(TRAINING_DRILL_THEME_SKILLS.includes(skill)&&saved.theme==='free'?{theme:'free'}:{})};
 all[key]=draft;ready.add(draft);return draft;
}
// Kept without the topics and the level, so an earlier choice never shows as picked when a page opens.
function trainingDrillStore(){
 const kept=Object.entries(trainingState.drills||{}).filter(([,draft])=>draft&&typeof draft==='object').map(([key,draft])=>[key,{kind:draft.kind,form:draft.form,...(draft.theme==='free'?{theme:'free'}:{})}]);
 trainingStore('drills',Object.fromEntries(kept));
}
// The choice as the student's first line, and as the choice the app keeps.
function trainingDrillLine(drill,skill='grammar'){
 if(drill.bend&&typeof trainingWordLine==='function')return trainingWordLine(drill);
 const lower=text=>text.charAt(0).toLowerCase()+text.slice(1),topics=drill.topics||[];
 const list=topics.length>1?topics.slice(0,-1).map(lower).join(', ')+' og '+lower(topics.at(-1)):topics.length?lower(topics[0]):'en blanding af de vigtigste emner';
 const level=trainingDrillLevelName(drill.level).toLowerCase();
 const kind=drill.kind==='form'?'fast form – '+lower(TRAINING_DRILL_FORM_NAMES[drill.form]||TRAINING_DRILL_FORM_NAMES[trainingDrillForms(skill)[0].id]):lower((TRAINING_DRILL_KINDS.find(item=>item.id===drill.kind)||TRAINING_DRILL_KINDS[0]).title);
 const theme=drill.theme==='free'?' Emner: frie hverdagsemner, ikke skolens pensum.':'';
 const tenses=skill==='writing'?trainingDrillTenses(drill).map(lower):[],times=tenses.length?` Kun i ${tenses.length>1?tenses.slice(0,-1).join(', ')+' og '+tenses.at(-1):tenses[0]}.`:'';
 if(skill==='writing')return `Jeg vil træne skriftlig fremstilling: ${topics.length>6?'alle skriveøvelserne blandet':list}. Sværhedsgrad: ${level}.${times}${theme} Giv mig den første øvelse.`;
 return `${drill.mistakes?.length?`Jeg vil øve mine egne fejl: ${lower(drill.section||list)}`:`Jeg vil træne ${lower(trainingSkillName(skill))}: ${list}`}. Sværhedsgrad: ${level}. Opgavetype: ${kind}.${theme} Giv mig den første ${skill==='calc'?'opgave':'øvelse'}.`;
}
function trainingDrillChoice(draft){return {topics:[...draft.topics],level:draft.level,kind:draft.kind,form:draft.kind==='form'?draft.form:'',...(draft.theme==='free'?{theme:'free'}:{}),...(trainingDrillTenses(draft).length?{tenses:trainingDrillTenses(draft)}:{})}}
// The bar at the foot of a group's page: what will be trained, or, until a level is chosen, that one is missing.
function trainingDrillSummary(draft){
 if(!draft.level)return 'Vælg en sværhedsgrad for at starte';
 const writing=trainingSetupSkill()==='writing';
 const topics=draft.topics.length?(draft.topics.length===1?draft.topics[0]:draft.topics.length+' '+trainingDrillNoun(trainingSetupSkill(),2)):writing?'Alle øvelser blandet':'Alle emner blandet';
 const kind=writing?'':draft.kind==='form'?'Fast form: '+(TRAINING_DRILL_FORM_NAMES[draft.form]||''):(TRAINING_DRILL_KINDS.find(item=>item.id===draft.kind)||{}).title||'';
 const tenses=writing?trainingDrillTenses(draft):[],times=tenses.length>2?tenses.length+' tider':tenses.join(' og ');
 return [topics,times,draft.theme==='free'?'Frie emner':'',trainingDrillLevelName(draft.level),kind].filter(Boolean).join(' · ');
}
function trainingSetupSkill(){return TRAINING_DRILL_SKILLS.includes(trainingState.setupSkill)?trainingState.setupSkill:'grammar'}
// The group open on the exercise page; -1 is the list of the skill's headings. A skill with one group has no list.
function trainingSetupGroup(groups){const index=groups?.length===1?0:trainingState.setupGroup;return Number.isInteger(index)&&index>=0&&!!groups?.[index]?index:-1}
// The exercise page comes in two steps (asked for on 5 Dec 2026): first only the headings of the skill's groups, then
// a heading's own page with its topics, how hard (none chosen when it opens), what it is about and what kind, and Start.
function trainingSetupHtml(active,skill=trainingSetupSkill()){
 const subject=active?.subject||'',groups=trainingDrillTopics(subject,skill);if(!groups)return '';
 const icon=trainingHubIcon,open=trainingSetupGroup(groups),skillName=trainingSkillName(skill),many=groups.length>1;
 // The way back above the title, named after where it goes, as "Alle fag" on a subject's page (6.12.2026: it was a
 // cross beside a line that said again what the bar above says).
 const head=(back,title)=>`<header class="gr-head is-back"><button type="button" class="tr-link tr-back" data-gr-back aria-label="Tilbage til ${esc(back)}">${icon('chevron')}<span>${esc(back)}</span></button><h1>${esc(title)}</h1></header>`;
 // A group's card says what is in it (6.12.2026): its topics by name and how many there are.
 if(open<0)return `<div class="gr">${head(subject||'Træning',skillName)}${skill==='writing'?'<p class="gr-lead">Du skriver selv hver gang. Appen laver øvelserne, retter dem med det samme og lader det, du har svært ved, komme igen.</p>':''}<nav class="gr-groups" aria-label="${esc(skillName)}">${typeof trainingMistakesCardHtml==='function'?trainingMistakesCardHtml(subject,skill):''}${groups.map((group,index)=>`<button type="button" class="gr-group-card" data-gr-open="${index}"><span class="gr-group-card-icon">${icon(skill)}</span><span class="gr-group-card-body"><span class="gr-group-card-head"><strong class="gr-group-card-text">${esc(group.group)}</strong><span class="gr-group-card-count">${group.topics.length} ${trainingDrillNoun(skill,group.topics.length)}</span></span><small class="gr-group-card-line">${esc(group.line||group.topics.join(' · '))}</small></span>${icon('chevron')}</button>`).join('')}${typeof trainingSymbolsCardHtml==='function'?trainingSymbolsCardHtml(subject,skill):''}${typeof trainingClassesCardHtml==='function'?trainingClassesCardHtml(subject,skill):''}</nav></div>`;
 const group=groups[open],draft=trainingDrillDraft(subject,skill),picked=new Set(group.topics.filter(topic=>draft.topics.includes(topic))),all=group.topics.every(topic=>picked.has(topic));
 const bars=trainingLevelBars;
 const topics=`<div class="gr-topics">${group.topics.map(topic=>`<button type="button" class="gr-topic${picked.has(topic)?' is-on':''}" data-gr-topic="${esc(topic)}" aria-pressed="${picked.has(topic)}">${picked.has(topic)?icon('check'):''}<span>${esc(topic)}</span></button>`).join('')}</div>`;
 const levels=TRAINING_DRILL_LEVELS.map(item=>`<button type="button" class="gr-level${item.id===draft.level?' is-on':''}" role="radio" aria-checked="${item.id===draft.level}" data-gr-level="${item.id}">${bars(item.id)}<span>${item.label}</span></button>`).join('');
 const kinds=TRAINING_DRILL_KINDS.map(item=>`<button type="button" class="gr-kind${item.id===draft.kind?' is-on':''}" role="radio" aria-checked="${item.id===draft.kind}" data-gr-kind="${item.id}"><span class="gr-kind-icon">${icon(item.icon)}</span><span class="gr-kind-text"><strong>${item.title}</strong><small>${item.line}</small></span></button>`).join('');
 const forms=draft.kind==='form'?`<div class="gr-forms" role="radiogroup" aria-label="Hvilken slags øvelse">${trainingDrillForms(skill).map(form=>`<button type="button" class="gr-form${form.id===draft.form?' is-on':''}" role="radio" aria-checked="${form.id===draft.form}" data-gr-form="${form.id}">${esc(form.label)}</button>`).join('')}</div>`:'';
 const themes=TRAINING_DRILL_THEME_SKILLS.includes(skill)?`<section class="gr-section" aria-labelledby="grThemeTitle"><div class="gr-section-head"><h3 id="grThemeTitle">Det handler øvelserne om</h3></div><div class="gr-kinds" role="radiogroup" aria-labelledby="grThemeTitle">${TRAINING_DRILL_THEMES.map(item=>`<button type="button" class="gr-kind${item.id===(draft.theme||'school')?' is-on':''}" role="radio" aria-checked="${item.id===(draft.theme||'school')}" data-gr-theme="${item.id}"><span class="gr-kind-icon">${icon(item.icon)}</span><span class="gr-kind-text"><strong>${item.title}</strong><small>${item.line}</small></span></button>`).join('')}</div></section>`:'';
 // Which tenses the sentences stand in, for a writing row only: pressed on and off like the exercises above.
 const chosen=trainingDrillTenses(draft),tenses=skill==='writing'?`<section class="gr-section" aria-labelledby="grTenseTitle"><div class="gr-section-head"><h3 id="grTenseTitle">Tider</h3><span class="gr-note">${chosen.length?(chosen.length===1?'1 valgt':chosen.length+' valgt'):'Ingen valgt: tiderne følger sværhedsgraden'}</span>${chosen.length?'<button type="button" class="gr-group-all" data-gr-tenses-clear>Fravælg alle</button>':''}</div><div class="gr-topics" role="group" aria-labelledby="grTenseTitle">${TRAINING_WRITING_TENSES.map(tense=>`<button type="button" class="gr-topic${chosen.includes(tense)?' is-on':''}" data-gr-tense="${esc(tense)}" aria-pressed="${chosen.includes(tense)}">${chosen.includes(tense)?icon('check'):''}<span>${esc(tense)}</span></button>`).join('')}</div></section>
`:'';
 const online=trainingOnline();
 return `<div class="gr">${many?head(skillName,group.group):head(subject||'Træning',skillName)}
<section class="gr-section" aria-labelledby="grTopicsTitle"><div class="gr-section-head"><h3 id="grTopicsTitle">${skill==='writing'?'Skriveøvelser':'Emner'}</h3><span class="gr-note">${picked.size?(picked.size===1?'1 valgt':picked.size+' valgt'):skill==='writing'?'Ingen valgt: alle øvelserne blandes':'Ingen valgt: alle emner blandes'}</span><button type="button" class="gr-group-all" data-gr-group="${open}" aria-pressed="${all}">${all?'Fravælg alle':'Vælg alle'}</button></div>${topics}</section>
${tenses}<section class="gr-section" aria-labelledby="grLevelTitle"><div class="gr-section-head"><h3 id="grLevelTitle">Sværhedsgrad</h3></div><div class="gr-levels" role="radiogroup" aria-labelledby="grLevelTitle">${levels}</div></section>
${themes}${trainingDrillHasKinds(skill)?`<section class="gr-section" aria-labelledby="grKindTitle"><div class="gr-section-head"><h3 id="grKindTitle">Opgavetype</h3></div><div class="gr-kinds" role="radiogroup" aria-labelledby="grKindTitle">${kinds}</div>${forms}</section>`:''}
<footer class="gr-foot"><span class="gr-summary">${esc(trainingDrillSummary({...draft,topics:[...picked]}))}</span>${online?'':'<button type="button" class="tk-link" data-training-connect>Forbind AI for at træne</button>'}<button type="button" class="gr-start" data-gr-start ${online&&draft.level?'':'disabled'}><span>Start øvelserne</span>${icon('arrow')}</button></footer></div>`;
}
function trainingPaintSetup(){
 const root=trainingState.root,box=root?.querySelector('#trainingSetup'),active=trainingState.active;if(!box)return;
 const on=trainingState.view==='setup'&&!!trainingDrillTopics(active?.subject,trainingSetupSkill());box.hidden=!on;if(!on)return;
 const html=trainingSetupHtml(active);
 if(box._html!==html||box._htmlFirst!==box.firstChild){box.innerHTML=html;box._html=html;box._htmlFirst=box.firstChild}
}
// Which group is open (-1: the headings). Every time the page changes, no topic is picked and no level is chosen.
function trainingSetupReset(index){const draft=trainingDrillDraft(trainingState.active?.subject||'',trainingSetupSkill());trainingState.setupGroup=index;draft.topics=[];draft.level=0;delete draft.tenses}
function trainingOpenSetup(skill='grammar'){trainingState.setupSkill=skill;trainingSetupReset(-1);trainingCloseMenu();trainingCloseOverlay();trainingSetView('setup');trainingPaintSetup();trainingPaintSessionBar()}
// "Øv dine fejl" in Billedbeskrivelser: the page with all the student's own mistakes in Spansk (training-mistakes.js).
function trainingOpenMistakes(){trainingGoHome({subject:'Spansk'});trainingMistakesOpen()}
// The view stays "setup" between the headings and a group, so the page itself goes back to the top.
function trainingSetupOpenGroup(index){
 trainingSetupReset(index);trainingPaintSetup();trainingPaintSessionBar();
 const scroll=trainingState.root?.querySelector?.('#trainingScroll');if(scroll)scroll.scrollTop=0;
}
function trainingSetupClick(find){
 if(trainingState.view!=='setup')return false;
 const active=trainingState.active,subject=active?.subject||'',skill=trainingSetupSkill(),groups=trainingDrillTopics(subject,skill);if(!groups)return false;
 const draft=trainingDrillDraft(subject,skill),open=trainingSetupGroup(groups),done=()=>{trainingDrillStore();trainingPaintSetup()};
 // Back from a group goes to the headings (to the start page when the skill has only one group); from the headings home.
 if(find('[data-gr-back]')){if(open>=0&&groups.length>1)trainingSetupOpenGroup(-1);else trainingSetView('home');return true}
 if(find('[data-gr-groups]')){trainingSetupOpenGroup(-1);return true}
 const card=find('[data-gr-open]');if(card){trainingSetupOpenGroup(Number(card.dataset.grOpen));return true}
 if(open<0)return false;
 const list=groups[open].topics;
 // Start, once a level is chosen: the group's topics picked, in the page's own order whatever order they were pressed
 // in, or all of the group's topics when none is picked (an empty list would mix the whole subject).
 if(find('[data-gr-start]')){
  if(!draft.level||!trainingOnline())return true;
  const picked=list.filter(item=>draft.topics.includes(item)),choice=trainingDrillChoice({...draft,...(trainingDrillHasKinds(skill)?{}:{kind:'mixed'}),topics:picked.length?picked:[...list]});
  trainingStart({subject,mode:skill,message:trainingDrillLine(choice,skill),drill:choice});return true;
 }
 const topic=find('[data-gr-topic]');if(topic){const name=topic.dataset.grTopic;if(list.includes(name))draft.topics=draft.topics.includes(name)?draft.topics.filter(item=>item!==name):[...draft.topics,name];done();return true}
 if(find('[data-gr-group]')){draft.topics=list.every(item=>draft.topics.includes(item))?[]:[...list];done();return true}
 const tense=skill==='writing'?find('[data-gr-tense]'):null;if(tense){const name=tense.dataset.grTense,on=trainingDrillTenses(draft);if(TRAINING_WRITING_TENSES.includes(name))draft.tenses=on.includes(name)?on.filter(item=>item!==name):[...on,name];done();return true}
 if(skill==='writing'&&find('[data-gr-tenses-clear]')){draft.tenses=[];done();return true}
 const level=find('[data-gr-level]');if(level){const id=Number(level.dataset.grLevel);if(TRAINING_DRILL_LEVELS.some(item=>item.id===id))draft.level=id;done();return true}
 const theme=find('[data-gr-theme]');if(theme){if(theme.dataset.grTheme==='free'&&TRAINING_DRILL_THEME_SKILLS.includes(skill))draft.theme='free';else delete draft.theme;done();return true}
 const kind=find('[data-gr-kind]');if(kind){draft.kind=kind.dataset.grKind;done();return true}
 const form=find('[data-gr-form]');if(form){draft.form=form.dataset.grForm;done();return true}
 return false;
}
// ---------------------------------------------------------------------------------------------------------------
// Nu i faget: the forløb the class has now, from the study plan in Lectio (training_topics.py). The start page shows
// it as a card with ways to train it; its own page shows the book's tasks the app found on the forløb's pages, the
// goals and the lessons so far. The app reads the plan again by itself once a day, never with AI; Opdatér reads now.
const TRAINING_TOPIC_KINDS=[{id:'book',title:'Bogens opgaver',line:'Opgaverne fra forløbets bogsider, én ad gangen',icon:'book'},{id:'own',title:'Nye øvelser',line:'Lavet ud fra forløbets tekster og mål',icon:'practice'},{id:'quiz',title:'Quiz',line:'Spørgsmål til det, I har haft',icon:'quiz'},{id:'vocab',title:'Ordforråd',line:'Forløbets ord og vendinger',icon:'vocab'}];
// Bogens opgaver only when the app found tasks with their wording on the forløb's pages; Ordforråd only in a language.
function trainingTopicKinds(subject,record){return TRAINING_TOPIC_KINDS.filter(kind=>(kind.id!=='vocab'||trainingLanguage(subject))&&(kind.id!=='book'||(record?.tasks||[]).length>0))}
function trainingTopicKey(subject,url=''){return url?subject+'|'+url:subject}
function trainingTopicToday(){const now=new Date();return now.getFullYear()+'-'+String(now.getMonth()+1).padStart(2,'0')+'-'+String(now.getDate()).padStart(2,'0')}
function trainingTopicEnded(record){return !!record?.end&&record.end<trainingTopicToday()}
function trainingTopicDate(iso){const day=new Date(String(iso||'')+'T12:00:00');return Number.isFinite(day.getTime())?day.toLocaleDateString('da-DK',{weekday:'short',day:'numeric',month:'short'}):''}
function trainingPaintTopicViews(){if(trainingState.view==='home')trainingPaintBelow();if(trainingState.view==='topic'){trainingPaintTopic();trainingPaintSessionBar()}}
// Asks the app for the subject's forløb. The first question of a visit lets the app read it again when it is stale;
// while it reads, the page asks again every few seconds and shows the old forløb meanwhile.
function trainingLoadTopic(subject,{refresh=false,url=''}={}){
 if(!subject)return null;
 const id=trainingTopicKey(subject,url),epoch=trainingState.epoch,old=trainingState.topics.get(id);
 clearTimeout(trainingState.topicTimers.get(id));trainingState.topicTimers.delete(id);
 const body={subject,...(url?{url}:{}),...(refresh?{refresh:true}:trainingState.topicAsked.has(id)?{}:{auto:true})};
 trainingState.topicAsked.add(id);
 if(refresh)trainingState.topics.set(id,{...(old||{subject,record:null}),refreshing:true,error:''});
 trainingState.topicPending.add(id);
 const request=api('training-topic',body,30000).then(result=>{
  trainingState.topics.set(id,result);
  if(result?.refreshing&&epoch===trainingState.epoch)trainingState.topicTimers.set(id,setTimeout(()=>{trainingState.topicTimers.delete(id);if(page==='training'&&['home','topic'].includes(trainingState.view))trainingLoadTopic(subject,{url})},2500));
 }).catch(error=>{trainingState.topics.set(id,{...(trainingState.topics.get(id)||{subject,record:null}),refreshing:false,error:error?.message||'Forløbet kunne ikke hentes.'})}).finally(()=>{trainingState.topicPending.delete(id);trainingPaintTopicViews()});
 if(refresh)trainingPaintTopicViews();
 return request;
}
// Drawing the card or the page asks when nothing was asked this visit, or when a read is going on and nobody is waiting
// for it (the page was in a conversation when the last check came, so it stopped asking).
function trainingTopicFollow(subject,url=''){
 const id=trainingTopicKey(subject,url),entry=trainingState.topics.get(id);
 if(!subject||trainingState.topicPending.has(id)||trainingState.topicTimers.has(id))return;
 if(!trainingState.topicAsked.has(id)||entry?.refreshing)trainingLoadTopic(subject,{url});
}
function trainingTopicFacts(record){
 const lessons=(record.lessons||[]).length,pages=(record.sources||[]).filter(source=>source.kind==='book').length,tasks=(record.tasks||[]).length;
 return [record.period,lessons?(lessons===1?'1 time':lessons+' timer')+' indtil nu':'',tasks?(tasks===1?'1 opgave':tasks+' opgaver')+' i bogen':pages?(pages===1?'1 side':pages+' sider')+' fra bogen':''].filter(Boolean).join(' · ');
}
// The card on the start page. A subject without a forløb in the plan shows nothing; a failed read says so.
function trainingTopicCardHtml(subject){
 const entry=trainingState.topics.get(trainingTopicKey(subject)),record=entry?.record,icon=trainingHubIcon;
 if(entry?.available===false||entry&&!record&&!entry.refreshing&&!entry.error)return '';
 const heading=(record&&trainingTopicEnded(record)?'Seneste forløb i ':'Nu i ')+subject;
 let body;
 if(record){
  const kinds=trainingTopicKinds(subject,record).map(kind=>trainingChip(kind.icon,kind.title,`data-tp-start="${kind.id}"`,265)).join('');
  body=`<button type="button" class="tp-card" data-tp-open><span class="tp-card-icon">${icon('calendar')}</span><span class="tp-card-text"><strong>${esc(record.title)}</strong><small>${esc(trainingTopicFacts(record))}</small></span>${record.exam_topic?'<span class="tp-badge">Eksamensemne</span>':''}${icon('chevron')}</button><div class="tp-actions" role="group" aria-label="Træn forløbet">${kinds}</div>`;
 }else if(!entry||entry.refreshing)body=`<div class="tp-card is-waiting" role="status">${icon('calendar')}<span>Henter forløbet fra studieplanen …</span></div>`;
 else body=`<div class="tp-card is-empty" role="alert"><span>${esc(entry.error)}</span><button type="button" class="tr-link" data-tp-refresh>Prøv igen</button></div>`;
 const status=record&&entry.refreshing?'<span class="tp-status" role="status">Opdaterer …</span>':record&&entry.error?`<span class="tp-status is-error" title="${esc(entry.error)}">Kunne ikke opdatere</span>`:'';
 return `<section class="tr-section tp-now" aria-labelledby="tpNowTitle"><header><h2 id="tpNowTitle">${esc(heading)}</h2>${status}${record?`<button type="button" class="tr-link" data-tp-open>Se forløbet${icon('chevron')}</button>`:''}</header><div class="tp-panel">${body}</div></section>`;
}
function trainingTopicEntry(){const shown=trainingState.topicShown||{};return trainingState.topics.get(trainingTopicKey(shown.subject||'',shown.url||''))||null}
// The forløb's own page: ways to train it, the book's tasks page by page, the goals, the lessons so far, other forløb.
function trainingTopicHtml(){
 const active=trainingState.active,shown=trainingState.topicShown||{subject:active?.subject||'',url:''},subject=shown.subject,entry=trainingTopicEntry(),record=entry?.record,icon=trainingHubIcon;
 const back=`<button type="button" class="tr-icon" data-tp-back aria-label="Tilbage" title="Tilbage">${icon('close')}</button>`;
 if(!record){
  const waiting=!entry||entry.refreshing,text=waiting?'Henter forløbet fra studieplanen …':entry.error||entry.message||'Forløbet kunne ikke hentes.';
  return `<div class="gr tp"><header class="gr-head">${back}<div><p class="gr-kicker">${esc(subject)}</p><h1>Forløb</h1><p class="gr-lead" role="status">${esc(text)}</p></div></header>${waiting?'':'<div class="tp-foot"><span></span><button type="button" class="tr-link" data-tp-refresh>'+icon('refresh')+'Prøv igen</button></div>'}</div>`;
 }
 const online=trainingOnline(),base=trainingState.topics.get(trainingTopicKey(subject));
 const kicker=[subject,record.period,trainingTopicEnded(record)?'Afsluttet':'',record.exam_topic?'Eksamensemne':''].filter(Boolean).join(' · ');
 const kinds=trainingTopicKinds(subject,record).map(kind=>`<button type="button" class="gr-kind" data-tp-start="${kind.id}" ${online?'':'disabled'}><span class="gr-kind-icon">${icon(kind.icon)}</span><span class="gr-kind-text"><strong>${kind.title}</strong><small>${kind.line}</small></span></button>`).join('');
 // A page with tasks shows them to press; the pages without stand together in a short list, each with its link.
 const book=(record.sources||[]).filter(source=>source.kind==='book'),tasksOf=source=>(record.tasks||[]).filter(task=>task.source===source.url);
 const head=source=>{
  const where=[source.book,source.origin==='search'?(source.parent?'Under '+source.parent:'Fundet ved søgning i bøgerne'):source.date?'Fra timen '+trainingTopicDate(source.date):''].filter(Boolean).join(' · ');
  const open=/^https:\/\//.test(String(source.url||''))?`<a class="tr-link tp-open" href="${esc(source.url)}" target="_blank" rel="noopener noreferrer">Åbn i bogen${icon('open')}</a>`:'';
  return `<div class="tp-page-head"><span class="tp-page-icon">${icon('book')}</span><span class="tp-page-text"><strong>${esc(source.title)}</strong>${where?`<small>${esc(where)}</small>`:''}</span>${open}</div>`;
 };
 const withTasks=book.filter(source=>tasksOf(source).length),without=book.filter(source=>!tasksOf(source).length);
 const pages=withTasks.map(source=>`<div class="tp-page">${head(source)}<div class="tp-tasks">${tasksOf(source).map(task=>`<button type="button" class="tp-task" data-tp-task="${esc(task.id)}" ${online?'':'disabled'}><span class="tp-task-text"><strong>${esc(task.label)}</strong>${task.part?`<small>${esc(task.part)}</small>`:''}</span>${icon('arrow')}</button>`).join('')}</div></div>`).join('')
  +(without.length?`<div class="tp-page"><p class="tp-plain-title">${withTasks.length?'Andre sider i forløbet':without.length===1?'Siden i forløbet':'Siderne i forløbet'}</p><ul class="tp-rows">${without.map(source=>`<li>${head(source)}</li>`).join('')}</ul><p class="gr-note">${withTasks.length?'De har ingen opgaver med tekst, som kan løses her.':'Der er ingen opgaver med tekst, som kan løses her (fx video- og klikøvelser). Træn indholdet med Nye øvelser eller Quiz.'}</p></div>`:'');
 const ibog=typeof snapshot!=='undefined'&&!!snapshot?.ibog?.connected,files=(record.sources||[]).filter(source=>source.kind!=='book'),count=(record.tasks||[]).length;
 const none=`<p class="gr-note">Forløbets timer har ingen sider fra bøgerne, som appen har læst.${ibog?'':' Forbind iBog under Indstillinger → Forbindelser, så appen også kan søge i fagets bøger.'}</p>`;
 const unread=(record.unread||[]).length?`<p class="gr-note">Ikke læst endnu: ${esc(record.unread.map(item=>item.title).join(', '))}.${ibog?'':' Forbind iBog, og tryk på Opdatér.'}</p>`:'';
 const material=files.length?`<p class="tp-files">${icon('list')}<span>Lærerens materiale i træningen: ${esc(files.map(file=>file.title).join(', '))}</span></p>`:'';
 const goals=(record.goals||[]).length?`<section class="gr-section" aria-labelledby="tpGoalsTitle"><div class="gr-section-head"><h3 id="tpGoalsTitle">Det skal I kunne</h3></div><ul class="tp-goals">${record.goals.map(goal=>`<li>${esc(goal)}</li>`).join('')}</ul></section>`:'';
 const lessons=(record.lessons||[]).filter(lesson=>lesson.note||lesson.materials?.length).slice().reverse();
 const lessonList=lessons.length?`<section class="gr-section" aria-labelledby="tpLessonsTitle"><div class="gr-section-head"><h3 id="tpLessonsTitle">Timerne indtil nu</h3></div><ol class="tp-lessons">${lessons.map(lesson=>`<li><time datetime="${esc(lesson.date)}">${esc(trainingTopicDate(lesson.date))}</time><div>${lesson.note?`<p>${esc(lesson.note).replace(/\n+/g,'<br>')}</p>`:''}${lesson.materials?.length?`<small>${esc(lesson.materials.join(' · '))}</small>`:''}</div></li>`).join('')}</ol></section>`:'';
 const others=[...(shown.url&&base?.record?[{title:base.record.title,url:'',now:true}]:[]),...(base?.others||[]).filter(item=>item.url!==shown.url)];
 const otherList=others.length?`<section class="gr-section" aria-labelledby="tpOthersTitle"><div class="gr-section-head"><h3 id="tpOthersTitle">Andre forløb i ${esc(subject)}</h3></div><div class="gr-topics">${others.map(item=>`<button type="button" class="gr-topic" data-tp-course="${esc(item.url)}"><span>${esc(item.title)}${item.now?' (nu)':''}</span></button>`).join('')}</div></section>`:'';
 const error=entry.error?`<p class="tp-error" role="alert">${esc(entry.error)}</p>`:'';
 const foot=`<footer class="tp-foot"><span>${esc([record.updated?'Hentet fra Lectio '+trainingWhen(record.updated).toLowerCase():'',record.notice||''].filter(Boolean).join(' · '))}</span><button type="button" class="tr-link" data-tp-refresh ${entry.refreshing?'disabled':''}>${icon('refresh')}${entry.refreshing?'Opdaterer …':'Opdatér'}</button></footer>`;
 return `<div class="gr tp"><header class="gr-head">${back}<div><p class="gr-kicker">${esc(kicker)}</p><h1>${esc(record.title)}</h1>${record.about?`<p class="gr-lead">${esc(record.about)}</p>`:''}</div></header>${error}
<section class="gr-section" aria-labelledby="tpTrainTitle"><div class="gr-section-head"><h3 id="tpTrainTitle">Træn forløbet</h3>${online?'':'<button type="button" class="tk-link" data-training-connect>Forbind AI for at træne</button>'}</div><div class="gr-kinds">${kinds}</div></section>
<section class="gr-section" aria-labelledby="tpBookTitle"><div class="gr-section-head"><h3 id="tpBookTitle">${withTasks.length||!book.length?'Opgaver i bogen':'Bogen i forløbet'}</h3>${count?`<span class="gr-note">${count===1?'1 opgave':count+' opgaver'}</span>`:''}</div>${pages||none}${unread}${material}</section>
${goals}${lessonList}${otherList}${foot}</div>`;
}
function trainingPaintTopic(){
 const box=trainingState.root?.querySelector('#trainingTopic');if(!box)return;
 const on=trainingState.view==='topic';box.hidden=!on;if(!on)return;
 if(trainingState.topicShown)trainingTopicFollow(trainingState.topicShown.subject,trainingState.topicShown.url||'');
 const html=trainingTopicHtml();
 if(box._html!==html||box._htmlFirst!==box.firstChild){box.innerHTML=html;box._html=html;box._htmlFirst=box.firstChild}
}
function trainingOpenTopic(subject,url=''){
 trainingState.topicShown={subject,url};trainingCloseMenu();trainingCloseOverlay();
 trainingSetView('topic');trainingPaintSessionBar();
}
// The student's first line says what was chosen; the session carries the forløb, so the tutor has its pages every turn.
function trainingTopicLine(title,kind,task){
 if(kind==='task')return `Jeg vil lave ${task?.label||'opgaven'}${task?.part?' ('+task.part+')':''}${task?.source_title?' fra '+task.source_title:''} i forløbet ${title}.`;
 if(kind==='book')return `Jeg vil lave bogens opgaver i forløbet ${title}. Start med den første.`;
 if(kind==='quiz')return `Lav en quiz om forløbet ${title}. Stil ét spørgsmål ad gangen.`;
 if(kind==='vocab')return `Jeg vil øve ordforrådet fra forløbet ${title}. Start med de første ord.`;
 return `Lav nye øvelser til forløbet ${title} ud fra det, vi har haft. Giv mig den første.`;
}
function trainingStartTopic(subject,record,kind,task=null){
 if(!trainingOnline()){toast('Forbind AI for at træne.');return}
 trainingStart({subject,mode:'topic',message:trainingTopicLine(record.title,kind,task),topic:{key:record.key,kind,...(task?{task:task.id}:{})}});
}
function trainingTopicClick(find){
 const active=trainingState.active,onPage=trainingState.view==='topic',subject=onPage?trainingState.topicShown?.subject||active?.subject||'':active?.subject||'';
 // From a conversation: its own forløb, also when it is an earlier one than the subject's forløb now.
 if(find('[data-tp-open]')){const inChat=['chat','task'].includes(trainingState.view)&&active?.mode==='topic'&&active.topic?.url,now=trainingState.topics.get(trainingTopicKey(active?.subject||''))?.record?.key;trainingOpenTopic(active?.subject||'',inChat&&active.topic.key!==now?active.topic.url:'');return true}
 if(find('[data-tp-back]')){trainingSetView('home');return true}
 if(find('[data-tp-refresh]')){trainingLoadTopic(subject,{refresh:true,url:onPage?trainingState.topicShown?.url||'':''});return true}
 const course=find('[data-tp-course]');if(course){trainingOpenTopic(subject,course.dataset.tpCourse||'');return true}
 const start=find('[data-tp-start]'),task=find('[data-tp-task]');
 if(!start&&!task)return false;
 const record=(onPage?trainingTopicEntry():trainingState.topics.get(trainingTopicKey(subject)))?.record;if(!record)return true;
 const picked=task?(record.tasks||[]).find(item=>item.id===task.dataset.tpTask):null;if(task&&!picked)return true;
 trainingStartTopic(subject,record,task?'task':start.dataset.tpStart,picked);
 return true;
}
// Which skills a subject trains. The order is the order on the page.
function trainingSkillIds(subject){
 const name=String(subject||'').toLowerCase();
 if(/afsætning|virksomhedsøkonomi|international økonomi|økonomisk|erhvervscase|innovation/.test(name))return ['bilag','calc','models','discuss','concepts','writing','oral'];
 if(/matematik|informatik/.test(name))return ['calc','models','concepts','practice','oral'];
 if(/dansk/.test(name))return ['text','writing','discuss','concepts','oral'];
 if(/engelsk|spansk|tysk|fransk|sprog/.test(name))return ['text','writing','grammar','vocab','oral'];
 if(/historie|samfundsfag|erhvervsret|studieområdet/.test(name))return ['bilag','discuss','concepts','writing','oral'];
 return ['practice','concepts','discuss','writing','oral'];
}
// The start page's chips: the subject's skills, then the three that fit every subject.
function trainingHomeSkills(subject){const skills=trainingSkillIds(subject);return [...skills,...['explain','quiz','practice'].filter(id=>!skills.includes(id))]}
function trainingHubSubjects(){
 const list=(trainingState.index?.subjects||Object.values(typeof subjectLabels==='undefined'?{}:subjectLabels)).map(subject=>typeof subject==='string'?subject:subject.id||subject.name);
 return [...new Set(list.filter(Boolean))];
}
function trainingHubSubject(){
 const subjects=trainingMySubjects(),wanted=trainingState.active?.subject||trainingState.preferences.subject;
 return subjects.includes(wanted)||!subjects.length?wanted:subjects[0];
}
function trainingHue(text){let hue=0;for(const char of String(text))hue=(hue*31+char.codePointAt(0))%360;return hue}
// Every set that can be trained, with the training subject it belongs to: "Virksomhedsøkonomi" has both the A and the B sets.
function trainingAllSets(){
 const data=trainingState.examData,subjects=trainingHubSubjects(),key=subjects.join('|');if(!data)return [];
 if(trainingAllSets.data===data&&trainingAllSets.key===key)return trainingAllSets.list;
 const list=[];
 for(const item of data.subjects||[]){
  const name=String(item.name||'').toLowerCase(),subject=subjects.filter(subject=>{const wanted=subject.toLowerCase();return name===wanted||name.startsWith(wanted+' ')}).sort((a,b)=>b.length-a.length)[0];
  if(subject)for(const set of item.sets||[])if(set.requirement!==false)list.push({...set,subject,level:String(item.name).slice(subject.length).trim()});
 }
 Object.assign(trainingAllSets,{data,key,list});return list;
}
function trainingScheduledSets(){const subjects=trainingMySubjects();return trainingAllSets().filter(set=>subjects.includes(set.subject))}
function trainingHubSets(subject){return trainingAllSets().filter(set=>set.subject===subject)}
function trainingProjectSet(id){return trainingAllSets().find(set=>set.id===id)||trainingOwnSet(id)}
function trainingHubFindSet(id){for(const subject of trainingState.examData?.subjects||[])for(const set of subject.sets||[])if(set.id===id)return set;return null}
function trainingSetLabel(set){
 if(set?.own)return {name:set.title||'Egen opgave',line:'Egen opgave'};
 const parts=typeof examTileParts==='function'?examTileParts(set):{name:set.title,variants:[],mock:false};
 return {name:parts.name||set.title||'Eksamenssæt',line:[parts.mock?'Terminsprøve':'',set.year,set.level,...(parts.variants||[])].filter(Boolean).join(' · ')};
}
function trainingSetAvatar(set,name){
 if(set?.own||trainingIsOwn(set?.id))return trainingOwnAvatar(set);
 if(typeof examAvatar==='function')return examAvatar(set,name);
 return `<span class="exam-avatar is-initials" style="--exam-hue:${trainingHue(name)}" aria-hidden="true">${esc(String(name).slice(0,2).toUpperCase())}</span>`;
}
// A reading that failed is no list without sets: it is asked for again on the next visit and by "Prøv igen" (again), and
// when a page needs it a while later. Every drawing of a set's or a task's page asks here.
function trainingLoadExams(again=false){
 const failed=trainingState.examData?.failed;
 if(trainingState.examPromise||trainingState.examData&&!(failed&&(again||Date.now()-failed>20000)))return;
 trainingState.examData=null;trainingState.examPromise=api('exams',{action:'list'},30000).then(data=>{trainingState.examData=data||{subjects:[]};if(typeof examState!=='undefined'&&!examState.data)examState.data=data})
  .catch(()=>{trainingState.examData={subjects:[],failed:Date.now()}}).finally(()=>{trainingState.examPromise=null;trainingPaint()});
}
function trainingWhen(stamp){
 const time=Date.parse(stamp||'');if(!Number.isFinite(time))return '';
 const day=value=>{const date=new Date(value);return new Date(date.getFullYear(),date.getMonth(),date.getDate()).getTime()},days=Math.round((day(Date.now())-day(time))/86400000);
 return days<=0?'I dag':days===1?'I går':days<7?days+' dage siden':new Date(time).toLocaleDateString('da-DK',{day:'numeric',month:'short'});
}
// A conversation that holds something: a turn, a message, or an answer on its way. (A list entry without a count is taken to hold something.)
function trainingSessionUsed(session){return !!session.busy||Number(session.turns)>0||!!session.messages?.length||session.turns===undefined&&!Array.isArray(session.messages)}
// What a conversation is called. The name the student gave it or its first line; a conversation begun from a card is called what the card is called.
function trainingSessionName(session,withSubject=false){
 const title=String(session.title||'').trim(),base=session.exam_title||session.subject||'';
 if(session.exam_task)return session.exam_task_label||title.split(' – ').pop()||'Opgave';
 const made=!title||!!base&&title.startsWith(base+' – ')||Object.values(trainingSkills).some(skill=>skill.start&&skill.start===title)||Object.values(trainingSetActions).some(action=>action.line&&action.line===title);
 if(!made)return title;
 if(session.exam_set)return Object.values(trainingSetActions).find(action=>action.mode===session.mode)?.title||trainingModeLabel(session.mode);
 const skill=trainingSkills[session.mode];
 if(!skill||session.mode==='chat')return 'Ny samtale';
 return skill.title+(withSubject&&session.subject?' · '+session.subject:'');
}
function trainingSessionMeta(session){
 const turns=Number(session.turns)||(session.messages||[]).filter(message=>message.role==='user').length;
 return [turns?turns+' svar':'',trainingWhen(session.updated||session.created)].filter(Boolean).join(' · ');
}
function trainingChip(icon,title,attrs,hue,pressed){
 return `<button type="button" class="tr-chip" style="--th-hue:${hue}" ${attrs}${pressed===undefined?'':` aria-pressed="${pressed}"`} ${trainingOnline()?'':'disabled'}>${trainingHubIcon(icon)}<span>${esc(title)}</span></button>`;
}
// What each way to train is, in a line under its name on the subject's page.
// A few words under each way to train. Kept short: never a sentence.
const TRAINING_SKILL_LINES={bilag:'Tabeller, figurer og tekster',calc:'Trin for trin',models:'Brug dem på en case',discuss:'Argumentér og vurder',
 concepts:'Fagets begreber',writing:'Skriv og få det rettet',text:'Spørgsmål til en tekst',grammar:'Emner og øvelser',vocab:'Ord og vendinger',
 oral:'Tal med en eksaminator',explain:'Få et emne forklaret',quiz:'Ét spørgsmål ad gangen',practice:'Fra dit materiale'};
function trainingSkillTile(id,skill,pressed){
 return `<button type="button" class="tr-skill" style="--th-hue:${skill.hue}" data-th-skill="${id}"${pressed===undefined?'':` aria-pressed="${pressed}"`} ${trainingOnline()?'':'disabled'}><span class="tr-skill-icon" aria-hidden="true">${trainingHubIcon(id)}</span><span class="tr-skill-text"><strong>${esc(skill.title)}</strong>${TRAINING_SKILL_LINES[id]?`<small>${esc(TRAINING_SKILL_LINES[id])}</small>`:''}</span></button>`;
}
function trainingSetCard(set,sessions){
 const label=trainingSetLabel(set),count=sessions.filter(session=>session.exam_set===set.id&&!session.exam_task&&trainingSessionUsed(session)).length,solved=new Set(sessions.filter(session=>session.exam_set===set.id&&session.exam_task&&trainingSessionUsed(session)).map(session=>session.exam_task)).size;
 return `<button type="button" class="tr-card" data-th-set="${esc(set.id)}" title="${esc([set.title,set.date,set.label].filter(Boolean).join(' · '))}">${trainingSetAvatar(set,label.name)}<span class="tr-card-text"><strong>${esc(label.name)}</strong>${label.line?`<small>${esc(label.line)}</small>`:''}</span>${solved?`<span class="tr-card-count tr-card-solved" title="${solved===1?'1 opgave øvet':solved+' opgaver øvet'}">${trainingHubIcon('check')}${solved}</span>`:''}${count?`<span class="tr-card-count" title="${count===1?'1 samtale':count+' samtaler'}">${count}</span>`:''}</button>`;
}
function trainingConversationRow(session){
 const name=String(trainingSessionName(session)).slice(0,140),skill=trainingSkills[session.mode]||trainingSkills.chat;
 return `<div class="tr-convo" style="--th-hue:${skill.hue}"><button type="button" class="tr-convo-main" data-th-session="${esc(session.id)}"><span class="tr-convo-icon">${trainingHubIcon(trainingHubIcons[session.mode]?session.mode:'chat')}</span><span class="tr-convo-text"><strong>${esc(name)}</strong><small>${esc(trainingSessionMeta(session))}</small></span>${session.busy?'<span class="tr-live" role="img" aria-label="Svarer nu"></span>':''}</button><button type="button" class="tr-row-more" data-tr-menu="${esc(session.id)}" aria-haspopup="menu" aria-label="Flere valg for ${esc(name)}">${trainingHubIcon('more')}</button></div>`;
}
// Under the writing field of a new conversation: the subject's ways to train and its sets, or (on a set's page) what to do with the set and its conversations.
function trainingBelowHtml(){
 const active=trainingState.active,view=trainingState.view;if(!active)return '';
 if(view!=='home'&&view!=='set')return '';
 const sessions=trainingSortedSessions();
 if(view==='home'){
  const subject=active.subject,tiles=trainingHomeSkills(subject).map(id=>{const skill=trainingSkills[id];return {id,html:trainingSkillTile(id,skill,skill.start?undefined:active.mode===id)}});
  const picture=typeof pdTrainingTileHtml==='function'?pdTrainingTileHtml(subject):'';if(picture)tiles.push({id:'pictures',html:picture});
  const level=typeof trainingLevelTileHtml==='function'?trainingLevelTileHtml(subject):'';if(level)tiles.push({id:'level',html:level});
  const mistakes=typeof trainingMistakesTileHtml==='function'?trainingMistakesTileHtml(subject):'';if(mistakes)tiles.unshift({id:'mistakes',html:mistakes});
  const tenses=typeof trainingTensesTileHtml==='function'?trainingTensesTileHtml(subject):'';if(tenses)tiles.push({id:'tenses',html:tenses});
  const words=typeof trainingWordsTileHtml==='function'?trainingWordsTileHtml(subject):'';if(words)tiles.push({id:'words',html:words});
  const sets=trainingHubSets(subject),recent=[];for(const session of sessions){const set=session.exam_set&&sets.find(set=>set.id===session.exam_set);if(set&&!recent.includes(set))recent.push(set)}
  const shown=[...recent,...sets.filter(set=>!recent.includes(set))].slice(0,3);
  trainingTopicFollow(subject);
  const activities=`${typeof trainingMusicSectionHtml==='function'?trainingMusicSectionHtml(subject):''}${trainingSkillGroupsHtml(tiles)}`;
  const schemes=typeof trainingSchemeSectionHtml==='function'?trainingSchemeSectionHtml(subject):'';
  const exams=shown.length?`<section class="tr-section" aria-labelledby="trSetsTitle"><header><h2 id="trSetsTitle">Eksamenssæt i ${esc(subject)}</h2><button type="button" class="tr-link" data-tr-sets="${esc(subject)}">${sets.length>shown.length?'Se alle '+sets.length:'Åbn biblioteket'}${trainingHubIcon('chevron')}</button></header><div class="tr-cards">${shown.map(set=>trainingSetCard(set,sessions)).join('')}</div></section>`:'';
  const resources=trainingTopicCardHtml(subject)+schemes+(schemes?'':exams);
  return `<div class="tr-activities">${activities}${schemes?exams:''}</div>${resources?`<div class="tr-resources">${resources}</div>`:''}`;
 }
 if(view==='set'){
  const own=trainingIsOwn(active.exam_set),listed=trainingTaskList(active.exam_set).length>=(own?1:2);
  const chips=Object.entries(trainingSetActions).filter(([kind])=>(kind!=='pick'||!listed)&&(kind!=='bilag'||!own)).map(([kind,action])=>trainingChip(action.icon,action.title,`data-th-set-start="${kind}"`,(trainingSkills[action.mode]||trainingSkills.chat).hue,action.line?undefined:active.mode===action.mode)).join('');
  const mine=sessions.filter(session=>session.exam_set===active.exam_set&&session.id!==active.id&&!session.exam_task&&trainingSessionUsed(session));
  const upload=active.mode==='correct'?`<button type="button" class="tr-upload" data-th-upload ${trainingOnline()?'':'disabled'}>${trainingHubIcon('upload')}<span>Vælg din besvarelse</span></button>`:'';
  return `<div class="tr-chips" role="group" aria-label="Måder at øve sættet på">${chips}</div>${upload}<section class="tr-section" aria-labelledby="trConvoTitle"><header><h2 id="trConvoTitle">Samtaler i sættet</h2>${mine.length?`<span class="tr-count">${mine.length}</span>`:''}</header>${mine.length?`<div class="tr-convos">${mine.map(trainingConversationRow).join('')}</div>`:'<div class="tr-empty">Samtalerne om dette sæt samles her.</div>'}</section>`;
 }
 return '';
}
// A subject's ways to train in groups (6.12.2026, asked for: more structure): as at the exam, the language or the
// subject's terms, and quick training. A group of one joins the next, so no heading stands over a single tile; with
// one group left it is called "Træn". A way the table does not know goes with the quick ones.
const TRAINING_SKILL_GROUPS=[{title:'Som til eksamen',ids:['text','writing','bilag','calc','models','discuss','oral','pictures']},{title:'Sprog',ids:['mistakes','grammar','tenses','vocab','words','concepts','level']},{title:'Hurtig træning',ids:['explain','quiz','practice']}];
function trainingSkillGroupsHtml(tiles){
 const known=new Set(TRAINING_SKILL_GROUPS.flatMap(group=>group.ids));
 const groups=TRAINING_SKILL_GROUPS.map(group=>({title:group.title,tiles:tiles.filter(tile=>group.ids.includes(tile.id))}));
 groups.at(-1).tiles.push(...tiles.filter(tile=>!known.has(tile.id)));
 groups[1].title=groups[1].tiles.some(tile=>['grammar','vocab'].includes(tile.id))?'Sprog':'Begreber';
 groups.forEach((group,index)=>{
  if(group.tiles.length!==1)return;
  const next=groups.slice(index+1).find(other=>other.tiles.length),before=groups.slice(0,index).reverse().find(other=>other.tiles.length);
  if(next){next.tiles.unshift(...group.tiles);group.tiles=[]}else if(before){before.tiles.push(...group.tiles);group.tiles=[]}
 });
 const shown=groups.filter(group=>group.tiles.length);
 return shown.map((group,index)=>`<section class="tr-section" aria-labelledby="trSkills${index}"><header><h2 id="trSkills${index}">${shown.length>1?esc(group.title):'Træn'}</h2></header><div class="tr-skills" role="group" aria-labelledby="trSkills${index}">${group.tiles.map(tile=>tile.html).join('')}</div></section>`).join('');
}
function trainingPaintBelow(){
 const box=trainingState.root?.querySelector('#trainingBelow');if(!box)return;
 const html=trainingBelowHtml();box.hidden=!html;
 if(box._html!==html||box._htmlFirst!==box.firstChild){box.innerHTML=html;box._html=html;box._htmlFirst=box.firstChild}
}
// The library: every exam set as a project, by subject, with the ones in use first.
function trainingLibraryHtml(){
 if(!trainingState.examData)return '<div class="tr-empty">Henter eksamenssættene …</div>';
 if(trainingState.examData.failed)return '<div class="tr-empty tr-empty-large"><strong>Eksamenssættene kunne ikke hentes</strong><span>Prøv igen om et øjeblik.</span><button type="button" class="tr-link" data-tr-exams-retry>Prøv igen'+trainingHubIcon('refresh')+'</button></div>';
 const all=trainingScheduledSets(),sessions=trainingSortedSessions(),query=String(trainingState.setSearch||'').trim().toLowerCase();
 if(!all.length)return '<div class="tr-empty tr-empty-large"><strong>Ingen eksamenssæt endnu</strong><span>Når der ligger sæt under Eksamen, kan du øve dem her.</span><button type="button" class="tr-link" data-tr-exams>Åbn Eksamen'+trainingHubIcon('chevron')+'</button></div>';
 const counts=new Map();for(const set of all)counts.set(set.subject,(counts.get(set.subject)||0)+1);
 const filter=counts.has(trainingState.hubSubject)?trainingState.hubSubject:'';
 const pill=(name,label,count)=>`<button type="button" class="tr-pill${name===filter?' is-on':''}" data-th-subject="${esc(name)}" aria-pressed="${name===filter}">${esc(label)}<span>${count}</span></button>`;
 const pills=`<nav class="tr-pills" aria-label="Fag">${pill('','Alle',all.length)}${[...counts].map(([name,count])=>pill(name,name,count)).join('')}</nav>`;
 const match=set=>(!filter||set.subject===filter)&&(!query||[set.title,trainingSetLabel(set).name,set.year,set.subject,set.level].some(text=>String(text||'').toLowerCase().includes(query)));
 const shown=all.filter(match),section=(title,sets,id)=>`<section class="tr-section" aria-labelledby="${id}"><header><h2 id="${id}">${esc(title)}</h2><span class="tr-count">${sets.length}</span></header><div class="tr-cards">${sets.map(set=>trainingSetCard(set,sessions)).join('')}</div></section>`;
 if(!shown.length)return pills+`<div class="tr-empty">Ingen sæt passer til "${esc(query)}".</div>`;
 const recent=[];if(!query)for(const session of sessions){const set=session.exam_set&&shown.find(set=>set.id===session.exam_set);if(set&&!recent.includes(set)&&trainingSessionUsed(session))recent.push(set)}
 const groups=filter||query?section(query?'Resultater':filter,shown,'trLibAll'):[...counts.keys()].map((name,index)=>section(name,shown.filter(set=>set.subject===name),'trLib'+index)).join('');
 return pills+(recent.length?section('Senest øvet',recent.slice(0,4),'trLibRecent'):'')+groups;
}
function trainingPaintHub(){
 const root=trainingState.root,hub=root?.querySelector('#trainingHub');if(!hub)return;
 const on=['sets','own'].includes(trainingState.view);hub.hidden=!on;
 if(!on)return;
 if(trainingState.view==='own'){trainingLoadOwn();trainingPaintOwn(hub);return}
 trainingLoadExams();
 // The heading and the search field are put there once, so the field keeps what is being written in it.
 const head=`<div class="tr-lib"><header class="tr-lib-head"><h1>Eksamenssæt</h1><label class="tr-lib-search" data-no-word-help>${trainingHubIcon('search')}<span class="sr-only">Søg i eksamenssæt</span><input type="search" id="trainingSetSearch" placeholder="Søg i sættene" autocomplete="off" spellcheck="false"></label></header><div class="tr-lib-body" id="trainingSetList"></div></div>`;
 if(hub._html!==head||hub._htmlFirst!==hub.firstChild){
  hub.innerHTML=head;hub._html=head;hub._htmlFirst=hub.firstChild;
  const search=root.querySelector('#trainingSetSearch');if(search){search.value=trainingState.setSearch||'';search.oninput=()=>{trainingState.setSearch=String(search.value||'');trainingPaintHub()}}
 }
 const list=root.querySelector('#trainingSetList'),html=trainingLibraryHtml();
 if(list&&(list._html!==html||list._htmlFirst!==list.firstChild)){list.innerHTML=html;list._html=html;list._htmlFirst=list.firstChild}
}
// Shows the start page, the library, a set's page or the conversation. Leaving a conversation keeps it; it is in the side panel.
function trainingSetView(view,paint=true){
 const root=trainingState.root;if(!root)return;
 const changed=trainingState.view!==view;trainingState.view=view;
 if(view!=='chat'&&changed){trainingCaptureComposer();if(trainingState.active?.id)trainingFlushSave(trainingState.active.id).catch(()=>{})}
 if(!paint)return;
 trainingLayout();trainingPaint({reset:changed});
 if(changed){const scroll=root.querySelector('#trainingScroll');if(scroll&&view!=='chat')scroll.scrollTop=0;trainingFocusComposer()}
}
// A new conversation on the start page. Nothing is kept from the set or the skill that was open.
function trainingGoHome(settings={}){
 trainingCloseMenu();trainingState.view='home';trainingState.project='';
 trainingNew({mode:'chat',exam_set:'',exam_title:'',...settings});trainingLayout();
}
// The start page: every subject as a tile. Choosing one opens the subject's page with all its ways to train.
function trainingShowSubjects(){
 trainingCloseMenu();trainingCloseOverlay();trainingState.view='subjects';trainingState.project='';
 trainingNew({mode:'chat',exam_set:'',exam_title:''});trainingLayout();
}
function trainingShowSets(subject){
 trainingCloseMenu();trainingCloseOverlay();
 if(typeof subject==='string')trainingState.hubSubject=subject;
 trainingSetView('sets');
}
// A set's own page: a new conversation in the set, with the set's earlier conversations under it.
function trainingOpenProject(id){
 const set=trainingProjectSet(id);if(!set){toast(trainingIsOwn(id)?'Opgaven findes ikke længere under Mine opgaver.':'Sættet findes ikke længere i Eksamen.');return}
 if(set.own&&set.status!=='ready'){toast(set.status==='working'?'Billedet bliver læst. Opgaven er klar om et øjeblik.':'Opgaven er ikke læst. Tryk på Prøv igen under Mine opgaver.');return}
 trainingCloseMenu();trainingState.view='set';trainingState.project=id;
 trainingLoadTasks(id);
 trainingNew({subject:set.subject,mode:'examset',exam_set:id,exam_title:trainingSetLabel(set).name,module_date:''});trainingLayout();
}
// Starts a session from a card. With a first line the tutor begins at once; without one the student writes it.
function trainingStart({subject='',mode,exam_set='',exam_title='',message='',drill=null,topic=null,similar=null}){
 if(message&&!trainingOnline()){toast('Forbind AI for at træne.');return}
 trainingState.view=message?'chat':exam_set?'set':'home';trainingState.project=exam_set||'';
 trainingNew({subject:subject||trainingHubSubject(),mode,exam_set,exam_title,module_date:'',drill,topic,similar});trainingLayout();
 // The first line is the page's own words for what was chosen: the app keeps that mark, and the line is not shown in the conversation.
 if(message){trainingState.pageLine=message;trainingSetDraft(message);trainingHydrateComposer();trainingSend()}
}
function trainingStartLine(mode,hasSet){
 if(hasSet&&mode==='bilag')return trainingSetActions.bilag.line;
 return trainingSkills[mode]?.start||'';
}
function trainingOpenSet(id){
 if(trainingIsOwn(id))return trainingOwnView(id);
 const set=trainingHubFindSet(id);if(!set)return toast('Sættet findes ikke længere i Eksamen.');
 if(set.web_view&&typeof examOpenWebView==='function')return examOpenWebView(id);
 const file=(set.files||[]).find(file=>file.group==='Opgavesæt'&&file.kind==='pdf')||(set.files||[]).find(file=>file.group==='Opgavesæt')||(set.files||[])[0];
 if(file&&typeof examOpenFile==='function')return examOpenFile(file.id);
 toast('Sættet kan åbnes under Eksamen.');
}
function trainingHubClick(event,root){
 const find=selector=>{const node=event.target.closest?.(selector);return node&&root.contains(node)?node:null};
 const active=trainingState.active;
 if(find('[data-th-similar-all]')){const all=trainingState.similarAll||=new Set(),id=active?.id||'';if(all.has(id))all.delete(id);else all.add(id);const log=root.querySelector('#trainingMessages');if(log)trainingSimilarFocus(log,active,active?.messages||[]);return true}
 const source=find('[data-th-similar-back]');if(source){trainingCloseMenu();trainingOpenTaskWhenReady(active?.similar?.set,active?.similar?.task);return true}
 if(trainingTaskClick(find))return true;
 if(trainingOwnClick(find,root))return true;
 if(trainingSetupClick(find))return true;
 if(trainingTopicClick(find))return true;
 if(find('[data-tr-hide-options]')){
  trainingState.hideOptions=!trainingState.hideOptions;
  trainingStore('hideOptions',trainingState.hideOptions);trainingCloseMenu();
  if(trainingState.view==='task')trainingPaintTask();
  else trainingPaintMessages({reset:true});
  root.querySelector('[data-training-recall],.training-fill:not(.is-answered) input,.tk-part.is-choice [data-tk-text]')?.focus?.({preventScroll:true});
  return true;
 }
 const more=find('[data-tr-menu]');if(more){trainingOpenMenu(more,more.dataset.trMenu);return true}
 const rename=find('[data-tr-rename-start]');if(rename){trainingState.menu={...trainingState.menu,id:rename.dataset.trRenameStart,mode:'rename'};trainingPaintMenu();return true}
 const save=find('[data-tr-rename-save]');if(save){trainingRenameCommit(save.dataset.trRenameSave,root.querySelector('#trainingRename')?.value);return true}
 if(find('[data-tr-auto-next]')){trainingState.autoNext=!trainingState.autoNext;trainingStore('autoNext',trainingState.autoNext);trainingCloseMenu();if(typeof trainingDeskAutoStop==='function')trainingDeskAutoStop();return true}
 if(find('[data-tr-recent-clear]')){trainingDeleteRecent();return true}
 const remove=find('[data-tr-delete]');if(remove){trainingDelete(remove.dataset.trDelete);return true}
 const setOpen=find('[data-tr-set-open]');if(setOpen){trainingCloseMenu();trainingOpenSet(setOpen.dataset.trSetOpen);return true}
 const setsToggle=find('[data-tr-sets-toggle]');
 if(setsToggle){trainingStore('sets-open',trainingStored('sets-open',false)!==true);trainingPaintHistory();return true}
 const groupToggle=find('[data-tr-group]');
 if(groupToggle){const key=groupToggle.dataset.trGroup,closed=trainingClosedGroups();trainingStore('closed-groups',closed.includes(key)?closed.filter(item=>item!==key):[...closed,key]);trainingPaintHistory();trainingState.root?.querySelector?.(`[data-tr-group="${key}"]`)?.focus?.({preventScroll:true});return true}
 if(find('[data-tr-back-chat]')){navigate('chat');return true}
 const pickSubject=find('[data-th-pick-subject]');if(pickSubject){trainingState.preferences.subject=pickSubject.dataset.thPickSubject;trainingStore('preferences',trainingState.preferences);trainingNewAsked(()=>trainingGoHome({subject:pickSubject.dataset.thPickSubject}));return true}
 if(find('[data-th-subjects]')){trainingShowSubjects();return true}
 const study=find('[data-th-study]');if(study){nytGo(study.dataset.thStudy);return true}
 const pickModel=find('[data-tr-model]');if(pickModel){const model=(trainingState.catalog?.models||[]).find(item=>item.id===pickModel.dataset.trModel);trainingCloseMenu(true);if(model)trainingSettings({model:model.id,reasoning_effort:trainingModelEffort(model)});trainingPaintSessionBar();return true}
 const pickEffort=find('[data-tr-effort]');if(pickEffort){trainingCloseMenu(true);trainingSettings({reasoning_effort:pickEffort.dataset.trEffort});trainingPaintSessionBar();return true}
 const pickLevel=find('[data-tr-level]');if(pickLevel){trainingCloseMenu(true);trainingSetLevel(Number(pickLevel.dataset.trLevel));return true}
 if(typeof trainingSchemeClick==='function'&&trainingSchemeClick(find))return true;
 if(typeof trainingMusicClick==='function'&&trainingMusicClick(find))return true;
 if(typeof trainingSymbolsClick==='function'&&trainingSymbolsClick(find))return true;
 if(typeof trainingClassesClick==='function'&&trainingClassesClick(find))return true;
 if(typeof trainingLevelClick==='function'&&trainingLevelClick(find))return true;
 if(typeof trainingMistakesClick==='function'&&trainingMistakesClick(find))return true;
 if(typeof trainingTensesClick==='function'&&trainingTensesClick(find))return true;
 if(typeof trainingWordsClick==='function'&&trainingWordsClick(find))return true;
 if(find('[data-tr-aside]')){trainingAsideOpen(!trainingState.aside.open);return true}
 if(find('[data-tr-aside-close]')){trainingAsideOpen(false);return true}
 const setPage=find('[data-tr-set-page]');if(setPage){trainingCloseMenu();trainingOpenProject(setPage.dataset.trSetPage);return true}
 const setClear=find('[data-tr-set-clear]');if(setClear){if(trainingState.menu?.mode==='confirm')trainingDeleteSet(setClear.dataset.trSetClear);else{trainingState.menu={...trainingState.menu,mode:'confirm'};trainingPaintMenu()}return true}
 if(find('[data-th-split]')){trainingCloseMenu();trainingSetSplit(!trainingSplitOn());return true}
 if(find('[data-th-popout]')){trainingCloseMenu();trainingPopOut();return true}
 // A tool of the Værktøjer menu that the dock's own click does (the dictionary, the pencil, files).
 if(find('#trainingMenu [data-tr-tools-item]')&&trainingDockClick(event,root))return true;
 if(find('#trainingMenu'))return true;
 if(trainingState.menu)trainingCloseMenu();
 const subject=find('[data-th-subject]');if(subject){trainingState.hubSubject=subject.dataset.thSubject||'';trainingPaintHub();return true}
 const sets=find('[data-tr-sets]');if(sets){trainingShowSets(sets.dataset.trSets||undefined);return true}
 if(find('[data-tr-exams-retry]')){trainingLoadExams(true);trainingPaintHub();return true}
 if(find('[data-tr-exams]')){navigate('exams');return true}
 const tile=find('[data-th-set]');if(tile){trainingCloseOverlay();trainingOpenProject(tile.dataset.thSet);return true}
 const session=find('[data-th-session]');if(session){trainingSetView('chat',false);trainingOpen(session.dataset.thSession);return true}
 const setStart=find('[data-th-set-start]');
 if(setStart){
  const action=trainingSetActions[setStart.dataset.thSetStart];if(!action||!active?.exam_set)return true;
  if(!action.line){trainingSettings({mode:active.mode===action.mode?'examset':action.mode});trainingPaintBelow();trainingFocusComposer();return true}
  trainingStart({subject:active.subject,mode:action.mode,exam_set:active.exam_set,exam_title:active.exam_title||'',message:action.line});
  return true;
 }
 if(find('[data-th-set-open]')){trainingOpenSet(active?.exam_set||trainingState.project);return true}
 const skill=find('[data-th-skill]');
 if(skill){
  const mode=skill.dataset.thSkill,line=trainingStartLine(mode,false);
  if(trainingDrillTopics(active?.subject,mode)){if(!trainingOnline()){toast('Forbind AI for at træne.');return true}trainingOpenSetup(mode);return true}
  if(!line){trainingSettings({mode:active?.mode===mode?'chat':mode});trainingPaintBelow();trainingFocusComposer();return true}
  // Mundtlig eksamen is spoken where the Mac can listen and read aloud (training-voice.js); elsewhere it is written.
  if(mode==='oral'&&typeof trainingVoiceStart==='function'&&trainingVoiceStart(active?.subject||'',line))return true;
  trainingStart({subject:active?.subject||'',mode,message:line});return true;
 }
 // In the conversation: the bar above it and its menu.
 if(find('[data-th-restart]')&&active?.topic&&active.mode==='topic'){trainingCloseMenu();if(!active.busy)trainingStartTopic(active.subject,{key:active.topic.key,title:active.topic.title},active.topic.kind,active.topic.task?{id:active.topic.task,label:active.topic.task_label||''}:null);return true}
 if(find('[data-th-restart]')){trainingCloseMenu();if(active&&!active.busy)trainingStart({subject:active.subject,mode:active.mode,exam_set:active.exam_set||'',exam_title:active.exam_title||'',message:active.drill?trainingDrillLine(active.drill,active.mode):trainingStartLine(active.mode,!!active.exam_set),drill:active.drill||null});return true}
 if(find('[data-th-upload]')){root.querySelector('#trainingFiles')?.click();return true}
 return false;
}
// Above the conversation: where it belongs (the set, or the subject) and what it is called; for a set, the set beside the conversation or in its own window.
function trainingPaintSessionBar(){
 const root=trainingState.root,bar=root?.querySelector('#trainingSessionBar'),active=trainingState.active;if(!bar||!active)return;
 const view=trainingState.view,next=`<span class="tr-crumb-next" aria-hidden="true">${trainingHubIcon('chevron')}</span>`;
 const setName=esc(active.exam_title||(trainingIsOwn(active.exam_set)?'Egen opgave':'Eksamenssæt')),own=trainingIsOwn(active.exam_set),library=own?'<button type="button" class="tr-crumb tr-crumb-root" data-tr-own>Mine opgaver</button>':'<button type="button" class="tr-crumb tr-crumb-root" data-tr-sets>Eksamenssæt</button>';
 let crumbs='',tools='';
 if(view==='setup'){
  // In a group the skill's crumb goes back to its headings.
  const groups=trainingDrillTopics(active.subject,trainingSetupSkill())||[],open=trainingSetupGroup(groups),skillName=esc(trainingSkillName(trainingSetupSkill()));
  crumbs=`<span class="tr-crumb">${esc(active.subject||'')}</span>${next}`+(open>=0&&groups.length>1?`<button type="button" class="tr-crumb" data-gr-groups>${skillName}</button>${next}<span class="tr-crumb is-here">${esc(groups[open].group)}</span>`:`<span class="tr-crumb is-here">${skillName}</span>`);
 }
 else if(view==='topic')crumbs=`<span class="tr-crumb">${esc(trainingState.topicShown?.subject||active.subject||'')}</span>${next}<span class="tr-crumb is-here">Forløb</span>`;
 else if(view==='schemes'&&typeof trainingSchemeCrumbs==='function')crumbs=trainingSchemeCrumbs(next);
 else if(view==='music'&&typeof trainingMusicCrumbs==='function')crumbs=trainingMusicCrumbs(next);
 else if(view==='symbols'&&typeof trainingSymbolsCrumbs==='function')crumbs=trainingSymbolsCrumbs(next);
 else if(view==='classes'&&typeof trainingClassesCrumbs==='function')crumbs=trainingClassesCrumbs(next);
 else if(view==='level'&&typeof trainingLevelCrumbs==='function')crumbs=trainingLevelCrumbs(next);
 else if(view==='mistakes'&&typeof trainingMistakesCrumbs==='function')crumbs=trainingMistakesCrumbs(next);
 else if(view==='tenses'&&typeof trainingTensesCrumbs==='function')crumbs=trainingTensesCrumbs(next);
 else if(view==='words'&&typeof trainingWordsCrumbs==='function')crumbs=trainingWordsCrumbs(next);
 else if(view==='set')crumbs=`${library}<span class="tr-crumb-next tr-crumb-root" aria-hidden="true">${trainingHubIcon('chevron')}</span><span class="tr-crumb is-here">${setName}</span>`;
 else if(view==='chat'||view==='task'){
  // Under the Forløb crumb the conversation's name goes without its own "Forløb: " (a conversation from before it was named after its kind).
  const topicCrumb=!!(active.topic&&active.mode==='topic'),label=String(trainingSessionName(active)),name=`<span class="tr-crumb is-here">${esc((topicCrumb?label.replace(/^Forløb:\s*/,''):label).slice(0,90))}</span>`;
  crumbs=active.exam_set?`${library}<span class="tr-crumb-next tr-crumb-root" aria-hidden="true">${trainingHubIcon('chevron')}</span><button type="button" class="tr-crumb tr-crumb-set" data-th-set="${esc(active.exam_set)}">${setName}</button>${next}${name}`:topicCrumb?`<span class="tr-crumb">${esc(active.subject||'')}</span>${next}<button type="button" class="tr-crumb" data-tp-open>Forløb</button>${next}${name}`:active.similar?.task?`<span class="tr-crumb">${esc(active.subject||'')}</span>${next}<button type="button" class="tr-crumb" data-th-similar-back title="Tilbage til opgaven, de lignende opgaver er lavet efter">${esc(String(active.similar.label||'Opgaven').slice(0,40))}</button>${next}<span class="tr-crumb is-here">Lignende opgaver</span>`:`<span class="tr-crumb">${esc(active.subject||'')}</span>${next}${name}`;
  // 9.12.2026, asked for: the set's own tools (the set or the photo beside the conversation, the photo large, the set's
  // own window) stood as a group of their own in the bar. They are rows of the Værktøjer menu now, and a task's page
  // has the menu too (trainingToolsMenuHtml). The way back to the task stays a button.
  if(view==='chat'&&active.exam_task)tools=`<div class="tr-bar-group" role="group" aria-label="Sættet"><button type="button" class="tr-tool" data-tk-back title="Tilbage til opgaven">${trainingHubIcon('examset')}<span>Opgaven</span></button></div>`;
  tools=(typeof trainingVoiceTool==='function'?trainingVoiceTool(active,view):'')+trainingToolsButton(active,view)+tools;
  if(active.id)tools+=`<button type="button" class="tr-icon" data-tr-menu="${esc(active.id)}" aria-haspopup="menu" aria-label="Flere valg for samtalen">${trainingHubIcon('more')}</button>`;
 }
 const html=crumbs?`<nav class="tr-crumbs" aria-label="Hvor du er">${crumbs}</nav><span class="tr-bar-space"></span>${tools}`:'';
 bar.hidden=!html;if(bar._html!==html||bar._htmlFirst!==bar.firstChild){bar.innerHTML=html;bar._html=html;bar._htmlFirst=bar.firstChild}
}
// Over a conversation, at the right: Spørg opens the side chat. While an exercise waits (the writing field is tucked
// away), the rest of the field's tools stand here too: write in the conversation, add files, translate, the model.
// The tools stand in three groups (6.12.2026, asked for: simpler, like Apple's apps), each a capsule of its own: help
// beside the exercise (Spørg, the scheme, the dictionary), how the exercises are made (the level, the model), and
// writing (the pencil, files). Every tool stays one press away.
function trainingBarTools(active){
 const icon=trainingHubIcon,open=trainingState.aside.open&&!!active.id,help=[],make=[],write=[];
 if(active.id)help.push(`<button type="button" class="tr-tool${open?' is-on':''}" data-tr-aside aria-pressed="${open}" title="Stil et hurtigt spørgsmål ved siden af øvelserne">${icon('chat')}<span>Spørg</span></button>`);
 // Bøjningsskemaet til højre (training-schemes.js) i en grammatiksamtale.
 if(typeof trainingSchemeTool==='function')help.push(trainingSchemeTool(active));
 make.push(trainingLevelTool(active));
 // The pencil, pressed, while the field is open over the exercise: pressed again it goes back to the exercise.
 if(trainingComposerClosable(active))write.push(`<button type="button" class="tr-icon is-on" data-training-tuck-chat aria-pressed="true" aria-label="Tilbage til øvelsen" title="Tilbage til øvelsen (Esc)">${icon('pencil')}</button>`);
 if(trainingComposerTucked(active)){
  const kind=trainingHelpKind(active.subject),shown=trainingTranslateShown(),models=trainingState.catalog?.models||[];
  const model=[(models.find(item=>item.id===active.model)||{}).name||active.model||'',active.reasoning_effort?reasoningLabel(active.reasoning_effort):''].filter(Boolean).join(' · ');
  if(active.subject&&kind==='translate'&&trainingDictionarySubject(active.subject))help.push(`<button type="button" class="tr-tool" data-training-translate-toggle data-help-kind="${kind}" data-help-name="Ordbogen" aria-pressed="${shown}" title="${TRAINING_DICTIONARY_TITLE}">${icon('book')}<span>Ordbogen</span></button>`);
  else if(active.subject&&kind==='translate')help.push(`<button type="button" class="tr-icon" data-training-translate-toggle data-help-kind="translate" data-help-name="Oversæt" aria-pressed="${shown}" aria-label="Oversæt" title="Oversæt">${icon('translate')}</button>`);
  if(model)make.push(`<button type="button" class="tr-tool tr-bar-model" data-tr-menu="model:${esc(active.id||'new')}" aria-haspopup="menu" title="Skift model"><span>${esc(model)}</span>${icon('chevron')}</button>`);
  write.push(`<button type="button" class="tr-icon" data-training-tuck-chat aria-pressed="false" aria-label="Skriv til træningslæreren" title="Skriv til træningslæreren: spørg om det, du ikke forstår, eller bed om nye opgaver">${icon('pencil')}</button>`);
  write.push(`<button type="button" class="tr-icon" data-training-tuck-attach aria-label="Tilføj filer" title="Tilføj filer">${icon('plus')}</button>`);
 }
 const group=(label,items)=>{const shown=items.filter(Boolean);return shown.length?`<div class="tr-bar-group" role="group" aria-label="${label}">${shown.join('')}</div>`:''};
 return group('Hjælp',help)+group('Øvelserne',make)+group('Skriv',write);
}
// The tools folded into one button (6.12.2026, asked for: the row of them took the room of the conversation's name,
// "Grammatik: Ser o…"). Pressed, it folds out a menu with every tool of trainingBarTools as a row with its mark and
// name: the help, then the level and the model (each opens its own choices in the same menu), then writing.
function trainingToolsButton(active,view=trainingState.view){
 if(!trainingToolsMenuHtml(active,view))return '';
 const task=view==='task';
 return `<button type="button" class="tr-tool tr-bar-tools" data-tr-menu="tools:${esc(active.id||'new')}" aria-haspopup="menu" title="${task?'Opgaven som i sættet, billedet og lignende opgaver':active.exam_set?'Spørg, ordbog, model, skrivefelt og sættet':'Spørg, ordbog, sværhedsgrad, model og skrivefelt'}">${trainingHubIcon('tools')}<span>Værktøjer</span>${trainingHubIcon('chevron')}</button>`;
}
// The rows of the menu that belong to a set and to one of its tasks (9.12.2026, asked for: "Vis opgaven, som den står i
// sættet", "Se siden" and "Lav lignende opgaver" stood under every task, and the set's own buttons in the bar; they are
// chosen here instead, so the task's page holds the task alone).
function trainingToolsSetRows(active,view){
 const icon=trainingHubIcon,item=' role="menuitem" data-tr-tools-item',check=(on,rest)=>` role="menuitemcheckbox" aria-checked="${!!on}" data-tr-tools-item ${rest}`,task=[],set=[];
 if(!active?.exam_set||view!=='chat'&&view!=='task')return [task,set];
 const own=trainingIsOwn(active.exam_set),found=view==='task'?trainingActiveTask(active):null;
 if(found){
  if(trainingTaskFolded(active,found))task.push(`<button type="button"${check(trainingTaskOriginalOpen(active),'data-tk-original')} title="Viser hele opgaven under den, med sættets egen ordlyd">${icon('examset')}<span>Opgaven, som den står i sættet</span></button>`);
  const photo=found.photo;
  if(own&&Number.isInteger(photo)&&photo>=0)task.push(`<button type="button"${item} data-tr-own-view="${esc(active.exam_set)}" data-tr-own-index="${photo}" title="Se hele siden, opgaven står på (foto ${photo+1})">${icon('camera')}<span>Se siden</span></button>`);
  task.push(`<button type="button"${item} data-tk-similar title="Åbner en ny samtale med nye opgaver af samme slags som denne: samme opbygning, samme svarform og samme ordlyd, men nyt indhold">${icon('copy')}<span>Lav lignende opgaver</span></button>`);
 }
 if(trainingWide())set.push(`<button type="button"${check(trainingSplitOn(active),'data-th-split')} title="${own?'Viser billedet ved siden af':'Viser sættet ved siden af'}">${icon('split')}<span>${own?'Billede ved siden af':'Sæt ved siden af'}</span></button>`);
 set.push(own?`<button type="button"${item} data-tr-own-view="${esc(active.exam_set)}" title="Vis billedet af opgaven stort">${icon('camera')}<span>Vis billedet</span></button>`
  :`<button type="button"${item} data-th-popout title="Åbn sættet i sit eget vindue">${icon('window')}<span>Eget vindue</span></button>`);
 return [task,set];
}
function trainingToolsMenuHtml(active,view=trainingState.view){
 const rows=trainingToolsSetRows(active,view);
 const toggle=`<button type="button" role="menuitemcheckbox" aria-checked="${trainingState.hideOptions}" data-tr-tools-item data-tr-hide-options title="Skriv selv, når opgaven kan løses uden svarmuligheder. I sprog får du ordet i grundform, og så bøjer du det. Rækkefølge og par beholder alle dele.">${trainingHubIcon('write')}<span>Skjul svarmuligheder</span><span class="tr-menu-value">${trainingState.hideOptions?'Til':'Fra'}</span></button>`;
 if(view==='task'&&trainingTaskFormEntry(active)?.parts?.some(part=>part.kind==='choice'&&trainingCanWriteChoice(part.prompt)||part.kind==='fill'&&part.right?.length))rows[0].push(toggle);
 // On a task's page the conversation's own tools (the model, the pencil) have nothing to work on. The model stands
 // there when it is not on the connection any more: without another one no answer can be checked.
 if(view==='task'){
  if(trainingModelMissing(active))rows[0].push(`<button type="button" role="menuitem" aria-haspopup="menu" data-tr-menu="model:${esc(active.id||'new')}">${trainingHubIcon('model')}<span>Vælg en anden model</span><span class="tr-menu-value">${trainingHubIcon('chevron')}</span></button>`);
  // Beside a set's task they can stand too (16.12.2026, asked for): Spørg once there is a conversation to ask about.
  const beside=[],row=(on,rest,name,mark)=>`<button type="button" role="menuitemcheckbox" aria-checked="${!!on}" data-tr-tools-item ${rest}>${trainingHubIcon(mark)}<span>${name}</span></button>`;
  if(active?.exam_set&&active.id)beside.push(row(trainingState.aside.open,'data-tr-aside','Spørg','ask'));
  if(active?.exam_set&&typeof trainingSchemeFits==='function'&&trainingSchemeFits(active))beside.push(row(trainingSchemeState().on,'data-tr-scheme','Bøjningsskema','table'));
  return [...rows,beside].filter(group=>group.length).map(group=>group.join('')).join('<hr>');
 }
 const icon=trainingHubIcon,help=[],make=[],write=[],item=' role="menuitem" data-tr-tools-item',check=(on,rest)=>` role="menuitemcheckbox" aria-checked="${!!on}" data-tr-tools-item ${rest}`;
 const value=html=>`<span class="tr-menu-value">${html}${icon('chevron')}</span>`;
 const last=active.messages?.at(-1);
 // Not in Indsæt ord i rigtig form: the bank is the task itself there.
 if(!active.drill?.bend&&(active.drill||active.mode==='quiz'||active.similar||trainingState.hideOptions||last?.role==='assistant'&&(trainingReplyChoices(last,{fromText:true}).options.length||trainingReplyExercise(last,{fromText:true}))))make.push(toggle);
 // The row goes on by itself after a right answer (training-desk.js): off until it is turned on here (24.12.2026, asked for).
 if(typeof trainingDeskOn==='function'&&trainingDeskOn(active))make.push(`<button type="button"${check(trainingState.autoNext,'data-tr-auto-next')} title="Når svaret er rigtigt, kommer den næste opgave af sig selv.">${icon('arrow')}<span>Gå selv videre</span><span class="tr-menu-value">${trainingState.autoNext?'Til':'Fra'}</span></button>`);
 if(active.id)help.push(`<button type="button"${check(trainingState.aside.open,'data-tr-aside')}>${icon('ask')}<span>Spørg</span></button>`);
 if(typeof trainingSchemeFits==='function'&&trainingSchemeFits(active))help.push(`<button type="button"${check(trainingSchemeState().on,'data-tr-scheme')}>${icon('table')}<span>Bøjningsskema</span></button>`);
 const tucked=trainingComposerTucked(active),kind=trainingHelpKind(active.subject);
 if(tucked&&active.subject&&kind==='translate'){const name=trainingDictionarySubject(active.subject)?'Ordbogen':'Oversæt';help.push(`<button type="button"${check(trainingTranslateShown(),`data-training-translate-toggle data-help-kind="translate" data-help-name="${name}"`)}>${icon(name==='Ordbogen'?'dictionary':'translate')}<span>${name}</span></button>`)}
 if(active.id&&active.drill){
  const level=TRAINING_DRILL_LEVELS.some(entry=>entry.id===active.drill.level)?active.drill.level:3;
  make.push(`<button type="button" role="menuitem" aria-haspopup="menu" data-tr-menu="level:${esc(active.id)}" ${active.busy?'disabled title="Vent på svaret, før du skifter sværhedsgrad"':''}>${icon('level')}<span>Sværhedsgrad</span>${value(esc(trainingDrillLevelName(level)))}</button>`);
 }
 if(tucked){
  const models=trainingState.catalog?.models||[],model=[(models.find(entry=>entry.id===active.model)||{}).name||active.model||'',active.reasoning_effort?reasoningLabel(active.reasoning_effort):''].filter(Boolean).join(' · ');
  if(model)make.push(`<button type="button" role="menuitem" aria-haspopup="menu" data-tr-menu="model:${esc(active.id||'new')}">${icon('model')}<span>Model</span>${value(esc(model))}</button>`);
  write.push(`<button type="button"${item} data-training-tuck-chat>${icon('write')}<span>Skriv til træningslæreren</span></button>`);
  write.push(`<button type="button"${item} data-training-tuck-attach>${icon('attach')}<span>Tilføj filer</span></button>`);
 }else if(trainingComposerClosable(active))write.push(`<button type="button"${item} data-training-tuck-chat>${icon('write')}<span>Tilbage til øvelsen</span></button>`);
 return [help,make,write,...rows].filter(group=>group.length).map(group=>group.join('')).join('<hr>');
}
// How hard the exercises are, in a conversation from an exercise page (asked for on 6.12.2026: turn it up while an
// exercise is open). The bars and the level's name; pressed, a menu of the five levels. A new level holds from the next
// exercise: the one that is open stays as it is, and "Spring over" fetches one at the new level at once.
function trainingLevelBars(id){return `<span class="gr-level-bars" aria-hidden="true">${[1,2,3,4,5].map(bar=>`<i class="${bar<=id?'is-full':''}"></i>`).join('')}</span>`}
function trainingLevelTool(active){
 if(!active?.id||!active.drill)return '';
 const level=TRAINING_DRILL_LEVELS.some(item=>item.id===active.drill.level)?active.drill.level:3,name=trainingDrillLevelName(level);
 return `<button type="button" class="tr-tool tr-bar-level" data-tr-menu="level:${esc(active.id)}" aria-haspopup="menu" aria-label="Sværhedsgrad: ${esc(name)}" title="${active.busy?'Vent på svaret, før du skifter sværhedsgrad':'Skift sværhedsgrad'}" ${active.busy?'disabled':''}>${trainingLevelBars(level)}<span class="tr-level-name">${esc(name)}</span>${trainingHubIcon('chevron')}</button>`;
}
function trainingSetLevel(level){
 const active=trainingState.active;if(!active?.id||!active.drill||active.busy||!TRAINING_DRILL_LEVELS.some(item=>item.id===level))return;
 const before=active.drill.level;if(before===level)return;
 const id=active.id;active.drill={...active.drill,level};trainingState.sessions.set(id,active);trainingPaintSessionBar();
 trainingQueueSave(id,{level}).then(()=>{if(trainingState.active?.id===id)toast('Sværhedsgrad: '+trainingDrillLevelName(level).toLowerCase()+'. Gælder fra næste øvelse.')}).catch(error=>{
  const shown=trainingState.active;if(shown?.id===id&&shown.drill?.level===level){shown.drill={...shown.drill,level:before};trainingPaintSessionBar()}
  toast(error.message||'Sværhedsgraden kunne ikke skiftes.');
 });
}
// The small menu of a conversation: a new name, begin again, delete. It opens at the button that asked for it.
function trainingOpenMenu(anchor,id){
 const root=trainingState.root;if(!root||!id)return;
 if(trainingState.menu?.id===id&&trainingState.menu.anchor===anchor){trainingCloseMenu();return}
 // A row of the Værktøjer menu that opens choices of its own (the level, the model): they take the menu's place.
 if(trainingState.menu&&anchor.closest?.('#trainingMenu')){trainingState.menu={...trainingState.menu,id,mode:'menu'};trainingPaintMenu();return}
 const box=anchor.getBoundingClientRect?.(),host=root.getBoundingClientRect?.();
 trainingState.menu={id,mode:'menu',anchor,right:box&&host?Math.max(8,host.right-box.right):12,top:box&&host?box.bottom-host.top+6:48,above:box&&host?host.bottom-box.top+6:48,flip:!!(box&&host&&host.bottom-box.bottom<190)};
 anchor.setAttribute?.('aria-expanded','true');trainingPaintMenu();
 if(!trainingOpenMenu.bound&&typeof document.addEventListener==='function'){trainingOpenMenu.bound=true;document.addEventListener('pointerdown',event=>{if(trainingState.menu&&!event.target.closest?.('#trainingMenu,[data-tr-menu]'))trainingCloseMenu()});
  // A tool pressed in the Værktøjer menu does its work (the page's own click), and then the menu folds up.
  document.addEventListener('click',event=>{if(trainingState.menu&&event.target.closest?.('[data-tr-tools-item]'))trainingCloseMenu()})}
}
function trainingCloseMenu(focus=false){
 const menu=trainingState.menu;if(!menu)return;
 trainingState.menu=null;menu.anchor?.setAttribute?.('aria-expanded','false');trainingPaintMenu();
 if(focus&&menu.anchor?.isConnected)menu.anchor.focus?.({preventScroll:true});
}
function trainingPaintMenu(){
 const root=trainingState.root,box=root?.querySelector('#trainingMenu'),menu=trainingState.menu;if(!box)return;
 // A set's own menu: open the set, start a new conversation in it, or delete its conversations (that one asks twice: it removes several).
 if(menu&&String(menu.id).startsWith('set:')){
  const set=esc(menu.id.slice(4)),count=trainingSetSessions(menu.id.slice(4)).length;
  const html=`<button type="button" role="menuitem" data-tr-set-open="${set}">${trainingHubIcon('open')}<span>Åbn sættet</span></button><button type="button" role="menuitem" data-tr-set-page="${set}">${trainingHubIcon('plus')}<span>Ny samtale i sættet</span></button><button type="button" role="menuitem" class="is-danger" data-tr-set-clear="${set}" ${count?'':'disabled'}>${trainingHubIcon('trash')}<span>${menu.mode==='confirm'?(count===1?'Slet 1 samtale for altid':'Slet '+count+' samtaler for altid'):'Slet sættets samtaler'}</span></button>`;
  if(box.style){box.style.right=menu.right+'px';box.style.top=menu.flip?'auto':menu.top+'px';box.style.bottom=menu.flip?menu.above+'px':'auto'}
  box.hidden=false;if(box._html!==html){box.innerHTML=html;box._html=html;box.querySelector?.('[role="menuitem"]')?.focus?.({preventScroll:true})}
  return;
 }
 if(menu&&String(menu.id).startsWith('own:')){
  const html=trainingOwnMenuHtml(menu);
  if(box.style){box.style.right=menu.right+'px';box.style.top=menu.flip?'auto':menu.top+'px';box.style.bottom=menu.flip?menu.above+'px':'auto'}
  box.hidden=!html;
  if(box._html!==html){
   box.innerHTML=html;box._html=html;const field=box.querySelector?.('#trainingOwnRename');
   if(field){field.focus?.({preventScroll:true});field.select?.();field.onkeydown=event=>{if(event.key==='Enter'){event.preventDefault();box.querySelector('[data-tr-own-rename-save]')?.click()}}}
   else box.querySelector?.('[role="menuitem"]')?.focus?.({preventScroll:true});
  }
  return;
 }
 if(menu&&String(menu.id).startsWith('tools:')&&trainingState.active){
  const html=trainingToolsMenuHtml(trainingState.active);
  if(box.style){box.style.right=menu.right+'px';box.style.top=menu.flip?'auto':menu.top+'px';box.style.bottom=menu.flip?menu.above+'px':'auto'}
  box.hidden=!html;if(box._html!==html){box.innerHTML=html;box._html=html;box.querySelector?.('button:not(:disabled)')?.focus?.({preventScroll:true})}
  return;
 }
 if(menu&&String(menu.id).startsWith('model:')){
  const active=trainingState.active,models=trainingState.catalog?.models||[],chosen=models.find(item=>item.id===active?.model),check=on=>on?trainingHubIcon('check'):'<span class="tr-menu-gap"></span>';
  const html=models.map(item=>`<button type="button" role="menuitemradio" aria-checked="${item.id===active?.model}" data-tr-model="${esc(item.id)}">${check(item.id===active?.model)}<span>${esc(item.name||item.id)}</span></button>`).join('')
   +((chosen?.reasoning_efforts||[]).length?'<hr>'+(chosen.reasoning_efforts||[]).map(effort=>`<button type="button" role="menuitemradio" aria-checked="${effort.id===active?.reasoning_effort}" data-tr-effort="${esc(effort.id)}">${check(effort.id===active?.reasoning_effort)}<span>${esc(reasoningLabel(effort.id))}</span></button>`).join(''):'');
  if(box.style){box.style.right=menu.right+'px';box.style.top=menu.flip?'auto':menu.top+'px';box.style.bottom=menu.flip?menu.above+'px':'auto'}
  box.hidden=false;if(box._html!==html){box.innerHTML=html;box._html=html;box.querySelector?.('[aria-checked="true"]')?.focus?.({preventScroll:true})}
  return;
 }
 if(menu&&String(menu.id).startsWith('level:')){
  const active=trainingState.active,on=active?.drill?.level,check=item=>item.id===on?trainingHubIcon('check'):'<span class="tr-menu-gap"></span>';
  const html='<p class="tr-menu-head">Sværhedsgrad</p>'+TRAINING_DRILL_LEVELS.map(item=>`<button type="button" role="menuitemradio" aria-checked="${item.id===on}" data-tr-level="${item.id}">${check(item)}${trainingLevelBars(item.id)}<span>${esc(item.label)}</span></button>`).join('')+'<p class="tr-menu-note">Gælder fra næste øvelse</p>';
  if(box.style){box.style.right=menu.right+'px';box.style.top=menu.flip?'auto':menu.top+'px';box.style.bottom=menu.flip?menu.above+'px':'auto'}
  box.hidden=false;if(box._html!==html){box.innerHTML=html;box._html=html;box.querySelector?.('[aria-checked="true"]')?.focus?.({preventScroll:true})}
  return;
 }
 const session=menu&&(trainingState.sessions.get(menu.id)||(trainingState.active?.id===menu.id?trainingState.active:null));
 if(!menu||!session){box.hidden=true;if(box.innerHTML)box.innerHTML='';box._html='';return}
 const id=esc(menu.id),open=trainingState.active?.id===menu.id&&trainingState.view==='chat',active=trainingState.active;
 const html=menu.mode==='rename'?`<div class="tr-menu-rename"><label class="sr-only" for="trainingRename">Samtalens navn</label><input type="text" id="trainingRename" data-tr-rename="${id}" value="${esc(String(trainingSessionName(session)).slice(0,80))}" maxlength="80"><button type="button" data-tr-rename-save="${id}">Gem</button></div>`
  :`<button type="button" role="menuitem" data-tr-rename-start="${id}">${trainingHubIcon('pencil')}<span>Omdøb</span></button>${open?`<button type="button" role="menuitem" data-th-restart ${active.busy||!active.messages?.length?'disabled':''}>${trainingHubIcon('restart')}<span>Begynd igen</span></button>`:''}<button type="button" role="menuitem" class="is-danger" data-tr-delete="${id}">${trainingHubIcon('trash')}<span>Slet samtale</span></button>`;
 if(box.style){box.style.right=menu.right+'px';box.style.top=menu.flip?'auto':menu.top+'px';box.style.bottom=menu.flip?menu.above+'px':'auto'}
 box.hidden=false;if(box._html!==html){box.innerHTML=html;box._html=html;const field=box.querySelector?.('#trainingRename');if(field){field.focus?.({preventScroll:true});field.select?.()}else box.querySelector?.('[role="menuitem"]')?.focus?.({preventScroll:true})}
}
function trainingRenameCommit(id,value){
 const title=String(value||'').replace(/\s+/g,' ').trim().slice(0,80),session=trainingState.sessions.get(id)||(trainingState.active?.id===id?trainingState.active:null);
 trainingCloseMenu(true);
 if(!title||!session||title===trainingSessionName(session))return;
 const before=session.title;session.title=title;if(trainingState.active?.id===id)trainingState.active.title=title;
 trainingPaintHistory();trainingPaintBelow();trainingPaintSessionBar();
 api('training-rename',{session_id:id,title},30000).then(result=>{trainingRemember(result)}).catch(error=>{session.title=before;if(trainingState.active?.id===id)trainingState.active.title=before;toast(error.message);trainingPaintHistory();trainingPaintBelow();trainingPaintSessionBar()});
}
// The conversations of a set, the open one last (deleting it leaves the page it is on).
function trainingSetSessions(set){
 const list=[...trainingState.sessions.values()].filter(session=>session.exam_set===set),active=trainingState.active;
 if(active?.id&&active.exam_set===set&&!list.some(session=>session.id===active.id))list.push(active);
 return list.sort((a,b)=>(a.id===active?.id)-(b.id===active?.id));
}
async function trainingDeleteSet(set){for(const session of trainingSetSessions(set))await trainingDelete(session.id)}
// One press in the menu removes the conversation for good. Deleting the open one goes back to its set, or to the start page.
// What the page keeps of a conversation that is gone.
function trainingForget(id){
 trainingDeleted.add(id);trainingState.sessions.delete(id);delete trainingState.drafts[id];trainingStore('drafts',trainingState.drafts);
 for(const key of ['saveBuffers','saveQueues','editVersions','saveErrors','clientErrors','failedSends'])trainingState[key].delete(id);
 clearTimeout(trainingState.saveTimers.get(id));trainingState.saveTimers.delete(id);
}
// The bin beside "Seneste" (24.12.2026, asked for): every conversation in that list at once. The exam sets and what is solved
// in them are not in it and stay; so does the level in Spansk (spanish_level.py keeps the answers).
async function trainingDeleteRecent(){
 const count=trainingSortedSessions().filter(session=>!session.exam_set&&trainingSessionUsed(session)).length;if(!count)return;
 trainingCloseMenu();
 if(!await confirmDelete('Slet alle samtaler?',(count===1?'Samtalen under Seneste slettes.':`Alle ${count} samtaler under Seneste slettes.`)+' Det kan ikke fortrydes. Dine eksamenssæt bliver.','Slet alle samtaler'))return;
 let gone;try{gone=await api('training-delete',{recent:true,confirm:true},30000)}catch(error){toast(error.message);return}
 const subject=trainingState.active?.subject||'',open=(gone.ids||[]).includes(trainingState.active?.id);
 for(const id of gone.ids||[])trainingForget(id);
 if(open){clearTimeout(trainingState.pollTimer);trainingState.pollTimer=null;trainingState.active=trainingBlank({subject});trainingGoHome({subject})}else trainingPaint();
}
async function trainingDelete(id){
 const session=trainingState.sessions.get(id)||(trainingState.active?.id===id?trainingState.active:null);trainingCloseMenu();
 try{await api('training-delete',{session_id:id},30000)}catch(error){toast(error.message);return}
 trainingForget(id);
 if(trainingState.active?.id===id){
  const set=session?.exam_set||'',subject=session?.subject||trainingState.active.subject;
  clearTimeout(trainingState.pollTimer);trainingState.pollTimer=null;trainingState.active=trainingBlank({subject});
  if(set&&trainingProjectSet(set))trainingOpenProject(set);else trainingGoHome({subject});
 }else trainingPaint();
}
// ---------------------------------------------------------------------------------------------------------------
// The set beside the conversation, and the set in a window of its own.
// A narrow window has no room for the set beside the conversation: there it is neither shown nor offered.
function trainingWide(){
 if(typeof trainingPanesRoom==='function'&&trainingPanesRoom())return trainingPanesFit();
 return typeof matchMedia!=='function'||matchMedia('(min-width:981px)').matches;
}
// The set is chosen to stand beside this conversation (it is hidden, not dropped, while another page is shown).
function trainingSplitWanted(active=trainingState.active){return !!active?.exam_set&&trainingState.split.on!==false&&trainingState.poppedOut!==active.exam_set&&trainingWide()}
function trainingSplitOn(active=trainingState.active){return ['chat','task'].includes(trainingState.view)&&trainingSplitWanted(active)}
function trainingToken(){return typeof token==='string'?token:''}
// Exam-web addresses carry their own token: the set's script can read its address (H082).
function trainingWebToken(){return typeof examWebToken==='string'?examWebToken:''}
// Where a set is shown from: the ministry's own web version, else the set's PDF.
function trainingSetSource(id){
 const set=trainingHubFindSet(id);if(!set)return null;
 // On a task's own screen the set opens at the page the task stands on.
 const task=trainingState.view==='task'&&trainingState.active?.exam_set===id?trainingActiveTask():null;
 if(set.web_view)return {kind:'web',id,url:'/api/exam-web/'+encodeURIComponent(trainingWebToken())+'/'+encodeURIComponent(id)+'/index.html'+(task?.doc?'#doc='+encodeURIComponent(task.doc):'')};
 const file=(set.files||[]).find(file=>file.group==='Opgavesæt'&&file.kind==='pdf')||(set.files||[]).find(file=>file.kind==='pdf');
 return file?{kind:'file',id:file.id,url:'/api/exam-file?id='+encodeURIComponent(file.id)+'&token='+encodeURIComponent(trainingToken())}:null;
}
function trainingPaintSetPane(){
 const root=trainingState.root,pane=root?.querySelector('#trainingSetPane'),active=trainingState.active;if(!pane||!active)return;
 const on=trainingSplitOn(active);
 root.classList?.toggle('has-set-pane',on);pane.hidden=!on;trainingLayout();if(typeof trainingPanesPaint==='function')trainingPanesPaint();
 if(!on){if(pane._set&&!trainingSplitWanted(active)){pane._observer?.disconnect();pane._observer=null;pane.innerHTML='';pane._set=''}return}
 if(trainingIsOwn(active.exam_set)){
  const set=trainingOwnSet(active.exam_set),key=active.exam_set+':own:'+(set?set.photos:'wait');
  if(pane._set===key&&pane.firstChild)return;
  pane._set=key;pane._observer?.disconnect();pane._observer=null;
  pane.innerHTML=`<header class="training-set-head">${trainingPaneHead('sættet')}<button type="button" class="tr-crumb" data-th-set="${esc(active.exam_set)}" title="Gå til opgavens side">${esc(active.exam_title||'Egen opgave')}</button><span class="tr-bar-space"></span><button type="button" class="tr-icon" data-tr-own-view="${esc(active.exam_set)}" aria-label="Vis billedet stort" title="Vis billedet stort">${trainingHubIcon('open')}</button><button type="button" class="tr-icon" data-th-split aria-label="Skjul billedet" title="Skjul billedet">${trainingHubIcon('close')}</button></header><div class="training-set-body is-own">${set?trainingOwnPhotosHtml(set):`<div class="training-set-empty">${trainingOwn.sets?'Billedet findes ikke længere.':'Henter billedet …'}</div>`}</div>`;
  trainingOwnFillPhotos(pane.querySelector('.tr-own-photos'));
  return;
 }
 trainingLoadExams();
 const source=trainingState.examData?trainingSetSource(active.exam_set):null,key=active.exam_set+':'+(source?source.url:trainingState.examData?'none':'wait');
 if(pane._set===key&&pane.firstChild)return;
 pane._set=key;
 const title=esc(active.exam_title||'Eksamenssæt');
 // The ministry's page runs its own script in a frame that cannot reach the app; a PDF is shown by the system's own viewer.
 const body=source?`<iframe class="training-set-frame${source.kind==='web'?' is-web':''}" title="${title}" ${source.kind==='web'?'sandbox="allow-scripts" referrerpolicy="no-referrer"':''} src="${esc(source.url)}"></iframe>`:`<div class="training-set-empty">${trainingState.examData?'Sættet kan ikke vises her.':'Henter sættet …'}</div>`;
 pane.innerHTML=`<header class="training-set-head">${trainingPaneHead('sættet')}<button type="button" class="tr-crumb" data-th-set="${esc(active.exam_set)}" title="Gå til sættets side">${title}</button><span class="tr-bar-space"></span><button type="button" class="tr-icon" data-th-popout aria-label="Åbn sættet i sit eget vindue" title="Eget vindue">${trainingHubIcon('window')}</button><button type="button" class="tr-icon" data-th-split aria-label="Skjul sættet" title="Skjul sættet">${trainingHubIcon('close')}</button></header><div class="training-set-body">${body}</div>`;
 trainingFitSetFrame();
 // The frame follows the pane when the window or the dividing line moves.
 const box=pane.querySelector?.('.training-set-body');
 if(box&&typeof ResizeObserver!=='undefined'){pane._observer?.disconnect();pane._observer=new ResizeObserver(()=>trainingFitSetFrame());pane._observer.observe(box)}
}
// The ministry's page is made for a wide window. In a narrow pane it is drawn at its own width and scaled down,
// so headings and tables keep their shape instead of breaking letter by letter. A PDF fits itself.
// It is never drawn smaller than readable (.55), except in a very narrow pane, where the page still gets the width its
// own front page needs, so the large heading is not broken letter by letter.
const trainingSetPageWidth=940,trainingSetNarrowWidth=900;
function trainingSetScale(width){return width>0?Math.max(Math.min(.55,width/trainingSetNarrowWidth),Math.min(1,width/trainingSetPageWidth)):1}
function trainingFitSetFrame(){
 const frame=trainingState.root?.querySelector?.('.training-set-frame.is-web'),box=frame?.parentElement;if(!frame?.style||!box)return;
 const scale=trainingSetScale(box.clientWidth||0);
 frame.style.width=100/scale+'%';frame.style.height=100/scale+'%';frame.style.transform=scale<1?'scale('+scale+')':'';
}
function trainingSetSplit(on){
 trainingState.poppedOut='';trainingState.split={...trainingState.split,on:!!on};trainingStore('split',trainingState.split);
 trainingPaintSessionBar();trainingPaintSetPane();
}
// The set in its own window. The app opens the window; the page only says which set.
function trainingPopOut(){
 const active=trainingState.active;if(!active?.exam_set)return;
 const open=()=>{
  const source=trainingSetSource(active.exam_set);if(!source)return toast('Sættet kan ikke åbnes i et vindue.');
  const native=typeof window!=='undefined'&&window.webkit?.messageHandlers?.lectioExam;
  if(!native)return toast('Sættet kan kun åbnes i sit eget vindue i Mac-appen.');
  try{native.postMessage({kind:source.kind,id:source.id,set:active.exam_set,title:active.exam_title||'Eksamenssæt'})}catch{return toast('Vinduet kunne ikke åbnes.')}
  // The set is now in its own window, so the conversation gets the whole width back.
  trainingState.poppedOut=active.exam_set;trainingPaintSessionBar();trainingPaintSetPane();
 };
 trainingLoadExams();if(trainingState.examData)open();else trainingState.examPromise?.then(open);
}
function trainingBindSplit(root){
 // A file in the ministry's page (a spreadsheet, a Word file) cannot open in the frame: the page asks, and the app saves a copy and opens it.
 if(!trainingBindSplit.listening&&typeof window!=='undefined'){trainingBindSplit.listening=true;
  if(typeof matchMedia==='function')matchMedia('(min-width:981px)').addEventListener?.('change',()=>{trainingPaintSessionBar();trainingPaintSetPane()});
  window.addEventListener('message',event=>{
  const frame=trainingState.root?.querySelector?.('.training-set-frame'),set=trainingState.active?.exam_set;
  if(!frame||!set)return;
  // Asked as in Eksamen: a file to open, or one of the set's own pages to show (see examFrameAsks).
  if(typeof examFrameAsks==='function'){examFrameAsks(frame,set,trainingWebToken(),event);return}
  if(event.source!==frame.contentWindow||event.data?.type!=='lectio-exam-open')return;
  api('exams',{action:'web-open',set_id:set,path:String(event.data.path||'')},30000).then(result=>toast('Gemt i Overførsler og åbnet: '+result.name)).catch(error=>toast(error.message));
 })}
}
// Above the writing field of a new conversation: the subject on its page, the set itself on a set's page; nothing on
// the start page.
function trainingWelcomeHtml(active,subject,first){
 if(active.exam_set){
  const set=trainingProjectSet(active.exam_set)||trainingHubFindSet(active.exam_set)||{id:active.exam_set,title:active.exam_title},name=active.exam_title||trainingSetLabel(set).name;
  const line=[[active.subject,set.level].filter(Boolean).join(' '),set.label,set.date||set.year].filter(Boolean).join(' · ');
  return `<div class="tr-hero tr-hero-set">${trainingSetAvatar(set,name)}<div class="tr-hero-text"><h1>${esc(name)}</h1>${line?`<p>${esc(line)}</p>`:''}</div><button type="button" class="tr-tool" data-th-set-open>${trainingHubIcon(set.own?'camera':'open')}<span>${set.own?'Vis billedet':'Åbn sættet'}</span></button></div>${trainingPathHtml(active.exam_set)}`;
 }
 if(trainingState.view==='subjects'){
  const subjects=trainingMySubjects();
  if(!subjects.length)return '';
  const choices=subjects.map(name=>`<button type="button" class="tr-subject-choice" data-th-pick-subject="${esc(name)}">${trainingSubjectBadge(name)}<strong>${esc(name)}</strong>${trainingHubIcon('chevron')}</button>`).join('');
  return `<section class="tr-subject-picker" aria-labelledby="trPickTitle">${typeof nytTiles==='function'?nytTiles():''}<h1 id="trPickTitle">Vælg fag</h1><div class="tr-subject-grid">${choices}</div></section>`;
 }
 return `<header class="tr-subject-head"><button type="button" class="tr-link tr-back" data-th-subjects>${trainingHubIcon('chevron')}<span>Alle fag</span></button><div class="tr-subject-title">${trainingSubjectBadge(subject)}<h1>${esc(subject)}</h1></div></header>`;
}
// Each subject's own picture: a colour and a mark (the language's letters, or a symbol of the subject). Every subject
// also has a line symbol (glyph) for the side panel, drawn like the main menu's icons (6.12.2026).
const TRAINING_SUBJECT_LOOKS=[[/spansk/,{hue:12,mark:'Es',glyph:'languages'}],[/engelsk/,{hue:214,mark:'En',glyph:'bubbles'}],[/dansk/,{hue:354,mark:'Da',glyph:'feather'}],[/tysk/,{hue:42,mark:'De',glyph:'speech'}],[/fransk/,{hue:232,mark:'Fr',glyph:'letter'}],
 [/virksomhedsøkonomi/,{hue:152,glyph:'chart'}],[/afsætning/,{hue:322,glyph:'megaphone'}],[/international økonomi/,{hue:192,glyph:'globe'}],[/historie/,{hue:30,glyph:'columns'}],
 [/musik/,{hue:272,glyph:'note'}],[/studieområde/,{hue:176,glyph:'compass'}],[/matematik/,{hue:246,mark:'π',glyph:'calculator'}],[/samfund/,{hue:204,glyph:'people'}],[/informatik/,{hue:258,glyph:'code'}],
 [/erhvervsret/,{hue:8,glyph:'scales'}],[/erhvervscase/,{hue:118,glyph:'briefcase'}],[/innovation/,{hue:48,glyph:'bulb'}],[/idræt/,{hue:96,glyph:'run'}]];
const TRAINING_SUBJECT_GLYPHS={chart:'<path d="M3.5 19.5h17M6.5 16.5v-5M11 16.5V7M15.5 16.5v-4M20 16.5V9.5"/>',
 megaphone:'<path d="M4 10v4a1 1 0 0 0 1 1h2l5 4V5L7 9H5a1 1 0 0 0-1 1Z"/><path d="M16 8.5a5 5 0 0 1 0 7M18.5 6a8.5 8.5 0 0 1 0 12"/>',
 globe:'<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.6 2.4 3.8 5.3 3.8 8.5s-1.2 6.1-3.8 8.5c-2.6-2.4-3.8-5.3-3.8-8.5s1.2-6.1 3.8-8.5Z"/>',
 columns:'<path d="M4 9.5 12 5l8 4.5M5 9.5h14M6.5 9.5v8M10 9.5v8M14 9.5v8M17.5 9.5v8M4.5 19.5h15"/>',
 note:'<path d="M9 18V6.5l10-2v11"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="16.5" cy="15.5" r="2.5"/>',
 compass:'<circle cx="12" cy="12" r="8.5"/><path d="m15.5 8.5-2 5-5 2 2-5 5-2Z"/>',
 people:'<circle cx="9" cy="8.5" r="3"/><path d="M3.5 19c.6-3.2 2.7-5 5.5-5s4.9 1.8 5.5 5"/><circle cx="16.5" cy="9.5" r="2.5"/><path d="M15.5 14.2c2.3.1 4.2 1.7 4.8 4.8"/>',
 code:'<path d="m8.5 8-4 4 4 4M15.5 8l4 4-4 4M13.5 5.5l-3 13"/>',
 scales:'<path d="M12 4.5v15M7 19.5h10M5 7.5h14M7.5 7.5 5 13a2.5 2.5 0 0 0 5 0L7.5 7.5ZM16.5 7.5 14 13a2.5 2.5 0 0 0 5 0l-2.5-5.5Z"/>',
 briefcase:'<rect x="3.5" y="7.5" width="17" height="12" rx="2"/><path d="M9 7.5V6a1.5 1.5 0 0 1 1.5-1.5h3A1.5 1.5 0 0 1 15 6v1.5M3.5 12.5h17"/>',
 bulb:'<path d="M9 17.5h6M10 20.5h4M12 3.5a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2V17h5v-.6c0-.8.4-1.5 1-2A6 6 0 0 0 12 3.5Z"/>',
 run:'<circle cx="14.5" cy="5" r="1.8"/><path d="m5.5 20 3.5-5 3 2.5 1-5.5 3.5 3h2.5M8.5 11l3.5-3 2.5 2.5"/>',
 feather:'<path d="M20.2 12.2a6 6 0 0 0-8.5-8.5L5 10.5V19h8.5l6.7-6.8ZM16 8 3 21M17.5 15H9"/>',
 bubbles:'<path d="M14 9a2 2 0 0 1-2 2H6l-3.5 3.5V4.5a2 2 0 0 1 2-2H12a2 2 0 0 1 2 2V9Z"/><path d="M17.5 9h2a2 2 0 0 1 2 2v10.5L18 18h-6a2 2 0 0 1-2-2v-1.5"/>',
 languages:'<path d="m5 8 6 6M4 14l6-6 2-3M2.5 5h11.5M7.5 2.5v2.5M21.5 21.5l-5-10-5 10M13.5 17.5h6"/>',
 speech:'<path d="M20.5 15a2 2 0 0 1-2 2H7.5l-4 4V5.5a2 2 0 0 1 2-2h13a2 2 0 0 1 2 2V15Z"/><path d="M8 8.5h8M8 12h5"/>',
 letter:'<path d="M5 19.5 12 4.5l7 15M7.8 13.5h8.4"/>',
 calculator:'<rect x="5" y="3" width="14" height="18" rx="2.5"/><path d="M8.5 7.5h7M8.5 12h.01M12 12h.01M15.5 12h.01M8.5 16h.01M12 16h.01M15.5 16h.01"/>',
 book:'<path d="M5 5.5A2.5 2.5 0 0 1 7.5 3h11.5v15.5H7.5A2.5 2.5 0 0 0 5 21V5.5Z"/><path d="M5 18.5A2.5 2.5 0 0 1 7.5 16H19"/>'};
function trainingSubjectLook(subject){const name=String(subject||'').toLowerCase();for(const [pattern,look] of TRAINING_SUBJECT_LOOKS)if(pattern.test(name))return look;return {hue:trainingHue(subject),glyph:'book'}}
// The subject's line symbol, as in the side panel.
function trainingSubjectIcon(subject){return `<svg class="tr-row-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${TRAINING_SUBJECT_GLYPHS[trainingSubjectLook(subject).glyph]||TRAINING_SUBJECT_GLYPHS.book}</svg>`}
function trainingSubjectBadge(subject){
 const look=trainingSubjectLook(subject);
 const inner=look.mark?`<span class="tr-badge-mark">${esc(look.mark)}</span>`:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${TRAINING_SUBJECT_GLYPHS[look.glyph]||TRAINING_SUBJECT_GLYPHS.book}</svg>`;
 return `<span class="tr-subject-badge" style="--sub-hue:${look.hue}" aria-hidden="true">${inner}</span>`;
}
// A saved chat may belong to a former subject. Only lessons determine the current projects.
function trainingMySubjects(){
 const all=trainingHubSubjects(),scheduled=trainingState.index?.scheduled_subjects||[];
 const mine=new Set(scheduled.filter(name=>all.includes(name)));
 if(!mine.size){
  // If the timetable has not loaded yet, use dated lesson material from the same school year.
  const now=new Date(),year=now.getFullYear()-Number(now.getMonth()<7);
  const start=Math.max(+new Date(year,7,1),+now-28*86400000),end=Math.min(+new Date(year+1,7,1),+now+28*86400000);
  for(const module of (typeof snapshot!=='undefined'&&snapshot?.data?.modules)||[]){
   const day=Date.parse(module?.module_date+'T12:00:00');
   if(day>=start&&day<end&&!module.cancelled&&!module.optional&&all.includes(module.subject))mine.add(module.subject);
  }
 }
 return mine.size?[...mine].sort((a,b)=>a.localeCompare(b,'da')):all;
}
// One subject in the side panel: its symbol and its name; it opens the subject's page and is marked while that page is shown.
function trainingSubjectRow(subject){
 const current=trainingState.view==='home'&&trainingState.active?.subject===subject;
 return `<div class="tr-row tr-row-subject${current?' is-active':''}"><button type="button" class="tr-row-main" data-th-pick-subject="${esc(subject)}" ${current?'aria-current="page"':''} title="${esc(subject)}">${trainingSubjectIcon(subject)}<span class="tr-row-title">${esc(subject)}</span></button></div>`;
}

// ---------------------------------------------------------------------------------------------------------------
// A set as tasks to press. The app reads the set's tasks out of its own pages (no AI), so the set's page shows them
// at once: one tile per task, with how the student's latest answer stood. A tile opens the task on a screen of its
// own: the task, a field for the answer, and "Tjek svar". Only the check asks the AI. A task is an ordinary
// training session that carries the task's id, so the answers and the tutor's words are kept like any conversation.
const trainingVerdicts={correct:{title:'Rigtigt',line:'Svaret er godkendt.',icon:'check'},partial:{title:'Næsten',line:'Ret svaret til, så er du videre.',icon:'refresh'},wrong:{title:'Ikke endnu',line:'Prøv en gang til.',icon:'close'},none:{title:'Ikke godkendt endnu',line:'Svar på opgaven for at komme videre.',icon:'chat'}};
function trainingSetTasks(id){const found=trainingState.tasks.get(id);return found&&found!=='wait'?found:null}
function trainingTaskList(id){return trainingSetTasks(id)?.list||[]}
// 8.12.2026: an own set's pictures are looked for beside the page (own_figures.py; the page asks with figures:true, the
// one place that may start that pass). While the server says "working", the set is asked for again every few seconds
// in place (never back to 'wait': that would take the open task and its answer field away), so the pictures come
// without the set being opened anew. poll={chain,count}: one chain per fetch, stopped when the set is fetched anew,
// Træning is closed, the pass is done or after about four minutes (trainingPage fetches a set still "working" anew).
function trainingLoadTasks(id,poll=null){
 if(!id||!poll&&trainingState.tasks.has(id))return;
 if(!poll)trainingState.tasks.set(id,'wait');
 const own=trainingIsOwn(id),chain=poll?.chain||{},count=poll?.count||0;let changed=!poll;
 const subject=(trainingProjectSet(id)||trainingHubFindSet(id))?.subject||'';
 const again=()=>{if(count<60)setTimeout(()=>{if(trainingState.root?.isConnected&&trainingState.tasks.get(id)?.chain===chain)trainingLoadTasks(id,{chain,count:count+1})},4000)};
 api('training-tasks',{set_id:id,kinds:true,...(subject?{subject}:{}),...(own?{figures:true}:{})},30000).then(result=>{
  const before=trainingState.tasks.get(id);if(poll&&before?.chain!==chain)return;
  const groups=Array.isArray(result?.groups)?result.groups:[],list=[],figures=own?String(result?.figures||'none'):'';
  for(const group of groups)for(const task of group.tasks||[])list.push({...task,group});
  // The kind of each task (the server reads them once per set): asked for again in place while they are read.
  const kindsStatus=String(result?.kinds?.status||'none'),kinds=result?.kinds?.labels&&typeof result.kinds.labels==='object'?result.kinds.labels:{};
  trainingState.tasks.set(id,{groups,list,figures,chain,kinds,kindsStatus});
  changed=changed||before?.figures!==figures||before?.kindsStatus!==kindsStatus;
  if(figures==='working'||kindsStatus==='working')again();
 // A set whose tasks could not be fetched is trained as a conversation; it is asked for again when Træning is opened anew.
 // A failed asking again keeps what is shown and tries once more.
 }).catch(()=>{if(!poll)trainingState.tasks.set(id,{groups:[],list:[],failed:true});else again()}).finally(()=>{if(changed&&trainingState.root?.isConnected)trainingPaint()});
}
// The kind of a task as the set's page and the task show it ('' until the set's kinds are read).
function trainingTaskKind(setId,taskId){const entry=trainingState.tasks.get(setId);return entry&&typeof entry==='object'&&typeof entry.kinds?.[taskId]==='string'?entry.kinds[taskId]:''}
// The set's kinds of task on its page (9.12.2026): how each kind stands, the ones that go badly first, and a press to
// practise a kind with new tasks of it (Lignende opgaver, made after a task of the kind the student did not get right,
// else its first). Nothing until the kinds are read, and nothing for a set with one kind only.
function trainingKindsHtml(id,tasks,state){
 const kinds=new Map();
 for(const task of tasks.list){const kind=trainingTaskKind(id,task.id);if(!kind)continue;const key=kind.toLowerCase();if(!kinds.has(key))kinds.set(key,{name:kind,tasks:[]});kinds.get(key).tasks.push(task)}
 if(kinds.size<2)return '';
 const rows=[...kinds.values()].map((kind,order)=>{
  const states=kind.tasks.map(task=>state.get(task.id)),right=states.filter(value=>value==='correct').length,hard=states.filter(value=>value==='partial'||value==='wrong').length,tried=states.filter(value=>value!=='new'&&value!=='skipped').length;
  return {...kind,order,right,hard,tried,model:kind.tasks[states.findIndex(value=>value==='wrong')]||kind.tasks[states.findIndex(value=>value==='partial')]||kind.tasks[0]};
 }).sort((a,b)=>b.hard-a.hard||a.order-b.order);
 const hard=rows.filter(row=>row.hard).length;
 const row=item=>{
  const count=item.tasks.length,line=item.hard?`${item.hard} af ${count} at rette`:item.tried?`${item.right} af ${count} ${item.right===1?'rigtig':'rigtige'}`:count===1?'1 opgave':count+' opgaver';
  return `<div class="tk-kind-row${item.hard?' is-hard':item.tried&&item.right===count?' is-right':''}"><span class="tk-kind-name">${esc(item.name)}</span><small>${line}</small><button type="button" class="tk-link" data-tk-kind-practice="${esc(item.model.id)}" title="Nye opgaver af slagsen ${esc(item.name)}, lavet efter ${esc(trainingTaskSpoken(item.model,item.model.group))}">${trainingHubIcon('copy')}<span>Øv denne slags</span></button></div>`;
 };
 const open=trainingState.kindsOpen?.has(id)?trainingState.kindsOpen.get(id):hard>0;
 return `<details class="tk-kinds" data-tk-kinds="${esc(id)}"${open?' open':''}><summary>${trainingHubIcon('chevron')}<h2>Slags opgaver</h2><span>${hard?(hard===1?'1 slags':hard+' slags')+' driller lige nu':rows.length+' slags i sættet'}</span></summary><div class="tk-kind-rows">${rows.map(row).join('')}</div></details>`;
}
function trainingActiveTask(active=trainingState.active){return active?.exam_task?trainingTaskList(active.exam_set).find(task=>task.id===active.exam_task)||null:null}
function trainingTaskKey(active=trainingState.active){return 'task:'+(active?.exam_set||'')+':'+(active?.exam_task||'')}
// How the latest answer in a task's session stood: from its messages when they are here, else from the list.
function trainingTaskVerdict(session){
 if(Array.isArray(session?.messages)&&session.messages.length){for(let index=session.messages.length-1;index>=0;index--){const message=session.messages[index];if(message.role==='assistant'&&trainingVerdicts[message.verdict]&&message.verdict!=='none')return message.verdict}return ''}
 return trainingVerdicts[session?.verdict]&&session.verdict!=='none'?session.verdict:'';
}
// task id -> the session the student last worked on it in.
function trainingTaskProgress(id){
 const all=[...trainingState.sessions.values()],active=trainingState.active,found=new Map();
 if(active?.id&&!trainingState.sessions.has(active.id))all.push(active);
 all.sort((a,b)=>String(a.updated||a.created||'').localeCompare(String(b.updated||b.created||'')));
 for(const session of all)if(session.exam_set===id&&session.exam_task&&trainingSessionUsed(session))found.set(session.exam_task,session);
 return found;
}
// A task is new, skipped (passed by without an approved answer), tried, or stands as its latest verdict.
function trainingTaskState(session,key=''){return !session?(key&&trainingState.skipped[key]?'skipped':'new'):session.busy?'tried':trainingTaskVerdict(session)||'tried'}
function trainingTaskStates(id){const progress=trainingTaskProgress(id);return trainingTaskList(id).map(task=>trainingTaskState(progress.get(task.id),'task:'+id+':'+task.id))}
const trainingTaskStateLabels={new:'Ikke prøvet',skipped:'Sprunget over',tried:'Prøvet',correct:'Rigtigt',partial:'Næsten',wrong:'Ikke endnu'};
// The share of the set that is solved: by the tasks' own weights when the set gives them, else by count.
function trainingTaskShare(tasks,states){
 const weights=tasks.map(task=>Number(task.weight)||0),weighted=weights.every(weight=>weight>0),total=weighted?weights.reduce((sum,weight)=>sum+weight,0):tasks.length;
 const done=tasks.reduce((sum,task,index)=>sum+(states[index]==='correct'?(weighted?weights[index]:1):0),0);
 return total?Math.round(done/total*100):0;
}
// What a task is called on the set's page. A task the set numbers bare ("8") among siblings that are all named the
// same way ("Opgave 7", "Opgave 9") is called the same way ("Opgave 8"); a part numbered bare throughout gives no name
// to borrow, so the answer is empty and the page shows the number as a numbered list does. Display only: the task's
// label is what sessions, the task screen and the AI hang on, and it is never changed (8.12.2026).
function trainingTaskName(task,group){
 const label=String(task?.label||'').trim();if(!/^\d+$/.test(label))return label;
 const words=new Set((group?.tasks||[]).map(item=>String(item?.label||'').trim().match(/^(\D*\S)\s+\d+$/)?.[1]).filter(Boolean));
 return words.size===1?[...words][0]+' '+label:'';
}
// The same, where a name must be said in words (the button, a row's label for screen readers): a bare number without a
// name to borrow is said as "opgave 1 i Delprøve 2", which is what it is, without claiming a label the set does not give.
function trainingTaskSpoken(task,group){return trainingTaskName(task,group)||'opgave '+String(task?.label||'').trim()+(group?.title?' i '+group.title:'')}
// The set's page: how far the student is, the next task to take, and every task as a row under its part of the set.
function trainingPathHtml(id){
 const tasks=trainingSetTasks(id);
 if(!tasks)return trainingState.tasks.get(id)==='wait'?'<div class="tk-path is-waiting" aria-hidden="true"><span></span><span></span><span></span></div>':'';
 if(tasks.list.length===1&&tasks.list[0].presentation===true&&trainingIsOwn(id))return trainingBriefHtml(tasks.list[0]);
 if(tasks.list.length<(trainingIsOwn(id)?1:2))return '';
 const states=trainingTaskStates(id),state=new Map(tasks.list.map((task,index)=>[task.id,states[index]])),count=kind=>states.filter(value=>value===kind).length;
 const done=count('correct'),total=tasks.list.length,begun=states.some(value=>value!=='new'),share=trainingTaskShare(tasks.list,states);
 const next=tasks.list[states.findIndex(value=>value==='new')]||tasks.list[states.findIndex(value=>value!=='correct')]||null;
 const stat=(kind,number,label)=>`<span class="tk-stat is-${kind}"><strong>${number}</strong>${label}</span>`;
 const stats=begun?`<div class="tk-stats">${stat('correct',done,done===1?'rigtig':'rigtige')}${count('partial')+count('wrong')?stat('partial',count('partial')+count('wrong'),'at rette'):''}${count('skipped')?stat('skipped',count('skipped'),count('skipped')===1?'sprunget over':'sprunget over'):''}${stat('new',total-done,'tilbage')}</div>`:`<small>${total===1?'1 opgave. Tryk på den':total+' opgaver. Tryk på en'}, svar, og få svaret vurderet. Du er videre, når svaret er godkendt.</small>`;
 // A set that is solved shows a check in its ring; the number stays for screen readers in the ring's label.
 const ring=`<span class="tk-ring" style="--tk-part:${share}" role="img" aria-label="${share} procent af sættet er løst">${done===total?trainingHubIcon('check'):`<strong>${share}<i>%</i></strong>`}</span>`;
 const go=next?`<button type="button" class="tk-go" data-tk-open="${esc(next.id)}"><span>${begun?'Fortsæt med':'Start med'} ${esc(trainingTaskSpoken(next,next.group))}</span>${trainingHubIcon('arrow')}</button>`:'';
 const head=`<header class="tk-path-head${done===total?' is-done':''}">${ring}<div class="tk-path-text"><strong>${done===total?'Sættet er løst':begun?done+' af '+total+' opgaver er rigtige':'Sættets opgaver'}</strong>${stats}</div>${go}</header>`;
 // A row per task, in the set's order (6.12.2026: rows in one list per part instead of tiles, for an overview): its
 // name and instruction, then how it stood as a small pill (the Opgaver list's "Afleveret"), what comes next, its
 // weight and an arrow. 8.12.2026, the app's clean look: no round mark at the start (an empty circle per row read as
 // radio buttons); a state is the pill's colour, glyph and word, so it is never told by colour alone.
 const tile=(task,group)=>{
  const kind=state.get(task.id),upNext=next?.id===task.id,name=trainingTaskName(task,group),spoken=trainingTaskSpoken(task,group),said=spoken.charAt(0).toUpperCase()+spoken.slice(1);
  const pill=kind==='new'?'':`<em class="tk-state">${trainingHubIcon(kind==='correct'?'check':kind==='partial'?'refresh':kind==='wrong'?'close':kind==='skipped'?'arrow':'pencil')}${trainingTaskStateLabels[kind]}</em>`;
  const kindName=trainingTaskKind(id,task.id),kindTag=kindName&&kindName.toLowerCase()!==String(task.title||'').toLowerCase()?`<span class="tk-kind-tag">${esc(kindName)}</span>`:'';
  const end=kindTag+(upNext?`${pill}<span class="tk-tag">${begun?'Næste':'Start'}</span>`:pill);
  // A part numbered bare throughout is a numbered list: the number before the instruction, which is then the row's name.
  const body=name?`<span class="tk-tile-body"><span class="tk-no">${esc(name)}</span>${task.title?`<span class="tk-tile-text">${esc(task.title)}</span>`:''}</span>`:`<span class="tk-num" aria-hidden="true">${esc(String(task.label).trim())}</span><span class="tk-tile-body"><span class="tk-no">${esc(task.title||said)}</span></span>`;
  return `<button type="button" class="tk-tile is-${kind}${upNext?' is-next':''}${name?'':' is-numbered'}" data-tk-open="${esc(task.id)}" aria-label="${esc(said+': '+trainingTaskStateLabels[kind])}">${body}<span class="tk-tile-end">${end}${task.weight?`<small>${esc(task.weight)} %</small>`:''}${trainingHubIcon('chevron')}</span></button>`;
 };
 const groups=tasks.groups.map(group=>{
  const own=group.tasks||[],right=own.filter(task=>state.get(task.id)==='correct').length;
  return `<section class="tk-group"><header><h2>${esc(group.title||'Opgaver')}</h2>${group.subtitle?`<span>${esc(group.subtitle)}</span>`:''}<span class="tk-space"></span><span class="tk-group-count${right===own.length?' is-done':''}"><i style="--tk-part:${own.length?Math.round(right/own.length*100):0}"></i>${right} / ${own.length}</span></header><div class="tk-tiles">${own.map(task=>tile(task,group)).join('')}</div></section>`;
 }).join('');
 return `<div class="tk-path">${head}${trainingFiguresNote(id)}${trainingKindsHtml(id,tasks,state)}${groups}</div>`;
}
// A presentation sheet put in as photos (own_tasks.as_presentation, 14.12.2026): no task to answer and grade, only the
// points the group goes through, the extra challenge marked optional. Help comes from the set's own field under it.
function trainingBriefHtml(task){
 let html='',list=[];
 const flush=()=>{if(list.length)html+=`<ul>${list.map(point=>`<li>${esc(point)}</li>`).join('')}</ul>`;list=[]};
 for(const raw of String(task.text||'').split('\n')){
  const line=raw.trim();if(!line||/^Fremlæggelse for klassen\./.test(line))continue;  // said by the head above
  if(line.startsWith('- ')){list.push(line.slice(2));continue}
  flush();
  const optional=/\(valgfri\):$/.test(line),heading=optional||/:$/.test(line);
  html+=heading?`<h3>${esc(line.replace(/\s*\(valgfri\):$/,'').replace(/:$/,''))}${optional?'<span class="tk-brief-chip">Valgfri</span>':''}</h3>`:`<p>${esc(line)}</p>`;
 }
 flush();
 return `<div class="tk-path tk-brief"><header class="tk-path-head"><div class="tk-path-text"><strong>Fremlæggelse</strong><small>Ingen opgave at besvare: punkterne er det, I skal komme igennem. Skriv i feltet herunder, hvis I vil have hjælp til stikord eller feedback på jeres egne sætninger.</small></div></header><section class="tk-brief-card">${html}</section></div>`;
}
// How the pictures on an own set's photos stand, under the set's head (8.12.2026): while they are looked for, a quiet
// line says so; when that failed (the AI's usage limit, no connection), the line says it and has a press to look again
// (the app also looks again by itself ten minutes later: own_tasks.FIGURES_RETRY). Found or never looked for: nothing.
function trainingFiguresNote(id){
 const figures=trainingIsOwn(id)?trainingState.tasks.get(id)?.figures:'';
 if(figures==='working')return `<p class="tk-figures-note" role="status">${trainingHubIcon('camera')}<span>Finder billederne på fotoene …</span></p>`;
 if(figures==='error')return `<p class="tk-figures-note is-error" role="status">${trainingHubIcon('camera')}<span>Billederne på fotoene blev ikke fundet.</span><button type="button" data-tk-figures-again="${esc(id)}">Find dem igen</button></p>`;
 return '';
}
// "Find dem igen": the pictures are looked for at once, and the set is asked for again in place until they are there.
async function trainingFiguresAgain(id){
 if(!id)return;
 try{await api('training-own',{action:'figures',id},30000)}catch(error){toast(error.message||'Billederne kunne ikke findes lige nu.');return}
 const entry=trainingState.tasks.get(id);
 if(entry&&typeof entry==='object'){entry.figures='working';trainingPaint();trainingLoadTasks(id,{chain:entry.chain||(entry.chain={}),count:0})}
 else{trainingState.tasks.delete(id);trainingLoadTasks(id)}
}
function trainingOpenTask(setId,taskId){
 const set=trainingProjectSet(setId)||trainingHubFindSet(setId),task=trainingTaskList(setId).find(item=>item.id===taskId);if(!set||!task)return;
 trainingCloseMenu();trainingCloseOverlay();trainingState.taskRetry='';trainingState.walk=null;trainingState.project=setId;
 // Billedbeskrivelser's sheets could not be read: they are asked for again with the next task that is opened (training-pictures.js).
 if(typeof pdState!=='undefined'&&!pdState.data)pdState.error='';
 const before=trainingTaskProgress(setId).get(taskId);
 if(before?.id){
  if(trainingState.active?.id===before.id&&!trainingState.opening){trainingState.taskChat=false;trainingSetView('task');trainingTaskFocus();return}
  trainingState.view='task';trainingState.taskChat=false;trainingLayout();trainingOpen(before.id,{focus:false});return;
 }
 trainingState.view='task';
 trainingNew({subject:set.subject||trainingState.active?.subject,mode:'examset',exam_set:setId,exam_title:trainingState.active?.exam_set===setId&&trainingState.active.exam_title||trainingSetLabel(set).name,exam_task:taskId,exam_task_label:task.label,module_date:''});
 trainingLayout();trainingTaskFocus();
}
function trainingTaskFocus(){trainingState.root?.querySelector?.('#trainingTaskAnswer')?.focus?.({preventScroll:true})}
function trainingTaskParagraphs(text){return String(text||'').split('\n').filter(line=>line.trim()).map(line=>`<p>${esc(line)}</p>`).join('')}
// A picture of the set, shown with the task it stands in ("Giv billedet en titel" is no task without it). The address
// is the set's own file, asked for the way the set's page is. caption is HTML made of escaped words (trainingDocRuns),
// the picture's caption in the set, set under it (8.12.2026).
// An own set's pictures are cut from its photos and kept beside them (own_figures.py, 8.12.2026): one file name
// (fig-3.jpg) under /api/own-figure/, which takes nothing else; image.alt is what the picture shows, when known.
function trainingTaskPictureUrl(set,image){
 const path=String(image?.src||'').split(/[?#]/)[0].split('/').filter(part=>part&&part!=='.').map(encodeURIComponent).join('/'),own=trainingIsOwn(set);
 if(own&&!/^fig-\d+\.jpg$/.test(path))return '';
 return path&&set?`/api/${own?'own-figure':'exam-web'}/${encodeURIComponent(own?trainingToken():trainingWebToken())}/${encodeURIComponent(set)}/${path}`:'';
}
function trainingTaskPicture(set,image,caption=''){
 const url=trainingTaskPictureUrl(set,image),own=trainingIsOwn(set);
 return url?`<figure class="tk-picture"><img src="${url}" alt="${esc(own&&image.alt||'Billede til opgaven')}" decoding="async">${caption?`<figcaption>${caption}</figcaption>`:''}</figure>`:'';
}
// A text's lines with its pictures where they stand in the set (image.after lines of text come before a picture).
// wrap puts each run of lines in its box; a picture is never inside one, so it is not cut by the box's height.
// A task not shown as parts to press in (no form, or none yet: the AI at its limit) stands as the set sets it out
// (8.12.2026: "Vælg det rigtige af de fremhævede ord" stood without its words in bold, and question 7's table as lines
// with "|" in them): from the task's blocks when the server read them (exam_tasks.py: task.blocks), with its pictures
// where the set has them; else its plain lines, as before.
function trainingTaskWordingHtml(set,task,lines,pictures,wrap){
 let html='';try{const blocks=trainingDocValid(task?.blocks);html=blocks.length?trainingDocBlocks(set,blocks,pictures):''}catch{html=''}
 return html?wrap(`<div class="tk-doc">${html}</div>`):trainingTaskBlocks(set,lines,pictures,wrap);
}
function trainingTaskBlocks(set,lines,images,wrap){
 const pictures=(Array.isArray(images)?images:[]).filter(image=>image&&image.src).sort((a,b)=>(Number(a.after)||0)-(Number(b.after)||0)),out=[];let from=0;
 const text=to=>{const run=lines.slice(from,to);from=Math.max(from,to);if(run.length)out.push(wrap(run.map(line=>`<p>${esc(line)}</p>`).join('')))};
 for(const image of pictures){text(Math.min(lines.length,Math.max(0,Number(image.after)||0)));out.push(trainingTaskPicture(set,image))}
 text(lines.length);return out.join('');
}
// The reading text of one part of a set (group.intro, with its pictures), as the set itself sets it out (8.12.2026: it
// stood as flat lines, without the set's headings, bold questions, underlined glossed words, framed intro, captions and
// glossary table). From the set's blocks when the server read them (exam_tasks.py: group.intro_blocks), else from the
// plain lines by light rules. pictures are the part's pictures (group.images); a picture stands where the set has it.
function trainingReadingHtml(set,group,lines,pictures){
 const blocks=trainingDocValid(group?.intro_blocks);
 // Blocks that cannot be set out (a server newer or older than this page) give the plain lines, never an empty task.
 let html='';try{html=blocks.length?trainingDocBlocks(set,blocks,pictures):''}catch{html=''}
 return `<div class="tk-doc">${html||trainingDocLines(set,lines,pictures,true)}</div>`;
}
// A task's own wording as it stands in the set (the folded "Vis opgaven, som den står i sættet"). lines are the task's
// lines from where the card's own words end, so the blocks (task.blocks) lose as many lines from the top; lines that are
// not the end of the task's text are shown as they are. The task's pictures stand open in the card and are not repeated.
function trainingTaskOriginalHtml(set,task,lines){
 const given=(Array.isArray(lines)?lines:[]).map(line=>String(line??'').trim()).filter(Boolean),all=String(task?.text||'').split('\n').map(line=>line.trim()).filter(Boolean),skip=all.length-given.length;
 let html='';
 try{const blocks=skip>=0&&given.every((line,index)=>line===all[skip+index])?trainingDocDrop(trainingDocValid(task?.blocks).filter(block=>block.t!=='img'),skip):[];html=blocks.length?trainingDocBlocks(set,blocks,null):''}catch{html=''}
 return `<div class="tk-doc">${html||trainingDocLines(set,given,[],false)}</div>`;
}
// The kinds of block the server sends (exam_tasks.py) and the flags of a run of words: anything else is left out.
const TRAINING_DOC_KINDS=new Set(['h','p','note','img','cap','table','li']);
function trainingDocValid(blocks){return Array.isArray(blocks)?blocks.filter(block=>block&&typeof block==='object'&&TRAINING_DOC_KINDS.has(block.t)):[]}
// A block's runs of words ([text, flags]) as HTML: every word escaped, b/i/u/s as strong/em/u/small. A run of only line
// breaks is a <br> (two: an empty line).
function trainingDocRuns(runs){
 return (Array.isArray(runs)?runs:[]).map(run=>{
  if(!Array.isArray(run)||typeof run[0]!=='string')return '';
  const text=run[0],flags=typeof run[1]==='string'?run[1]:'';
  if(!text)return '';
  if(!text.replace(/\n/g,''))return '<br>'.repeat(Math.min(2,text.length));
  let html=esc(text);
  if(flags.includes('s'))html=`<small>${html}</small>`;
  if(flags.includes('u'))html=`<u>${html}</u>`;
  if(flags.includes('i'))html=`<em>${html}</em>`;
  if(flags.includes('b'))html=`<strong>${html}</strong>`;
  return html;
 }).join('');
}
// A framed box's runs as its paragraphs ("\n\n" parts them).
function trainingDocParagraphs(runs){
 const parts=[[]];for(const run of Array.isArray(runs)?runs:[])Array.isArray(run)&&run[0]==='\n\n'?parts.push([]):parts.at(-1).push(run);
 return parts.map(trainingDocRuns).filter(Boolean).map(html=>`<p>${html}</p>`).join('');
}
// The blocks as the .tk-doc page: items in a row are one list, a picture takes the captions under it. pictures (null: no
// pictures at all) are the ones that may be shown; one the blocks do not place still stands, at the end.
function trainingDocBlocks(set,blocks,pictures){
 const allowed=Array.isArray(pictures)?pictures.filter(image=>image&&image.src):[],placed=new Set(),out=[];
 for(let index=0;index<blocks.length;index++){
  const block=blocks[index];
  if(block.t==='img'){
   let caption='';
   while(blocks[index+1]?.t==='cap')caption+=(caption?'<br>':'')+trainingDocRuns(blocks[++index].r);
   const image=allowed.find(item=>item.src===block.src&&!placed.has(item.src));
   if(image){placed.add(image.src);out.push(trainingTaskPicture(set,image,caption))}
   else if(caption)out.push(`<p>${caption}</p>`);
   continue;
  }
  if(block.t==='li'){
   const items=[];
   for(;blocks[index]?.t==='li';index++){
    const mark=typeof blocks[index].m==='string'?blocks[index].m:'',html=trainingDocRuns(blocks[index].r);
    if(mark||html)items.push(`<li>${mark?`<span class="tk-doc-mark">${esc(mark)}</span>`:''}<span>${html}</span></li>`);
   }
   index--;if(items.length)out.push(`<ul class="tk-doc-list">${items.join('')}</ul>`);
   continue;
  }
  if(block.t==='table'){
   const rows=(Array.isArray(block.rows)?block.rows:[]).filter(Array.isArray).map(row=>row.map(trainingDocRuns)).filter(cells=>cells.some(Boolean)).map(cells=>`<tr>${cells.map(html=>`<td>${html}</td>`).join('')}</tr>`).join('');
   if(rows)out.push(`<table class="tk-doc-table"><tbody>${rows}</tbody></table>`);
   continue;
  }
  if(block.t==='note'){const html=trainingDocParagraphs(block.r);if(html)out.push(`<div class="tk-doc-note">${html}</div>`);continue}
  const html=trainingDocRuns(block.r);
  if(html)out.push(block.t==='h'?`<h3>${html}</h3>`:`<p>${html}</p>`);
 }
 for(const image of allowed)if(!placed.has(image.src)){placed.add(image.src);out.push(trainingTaskPicture(set,image))}
 return out.join('');
}
// The blocks without their first n lines, counted as the task's text counts them: a line break in a block, a table's
// row and an item each begin a line.
function trainingDocDrop(blocks,n){
 const out=[...blocks];
 while(n>0&&out.length){
  const block=out[0];
  if(block.t==='table'){
   const rows=(Array.isArray(block.rows)?block.rows:[]).filter(Array.isArray);
   n-=rows.length?1+Math.max(0,...rows[0].map(cell=>(Array.isArray(cell)?cell:[]).filter(run=>Array.isArray(run)&&run[0]&&!String(run[0]).replace(/\n/g,'')).length)):0;
   if(rows.length>1)out[0]={...block,rows:rows.slice(1)};else out.shift();
   continue;
  }
  const runs=Array.isArray(block.r)?block.r:[],cut=runs.findIndex(run=>Array.isArray(run)&&run[0]&&!String(run[0]).replace(/\n/g,''));
  if(cut<0)out.shift();else out[0]={...block,r:runs.slice(cut+1)};
  n--;
 }
 return out;
}
// The same page from a text's plain lines (own sets, and sets read before the blocks), by light rules: a short first line
// ("Texto A: …", heading=true) is the heading and short lines right under it its subtitle, a speaker (one or two words)
// on a line of its own ("Blanca:", "Entrevistadora:") is set in bold before what is said, "a) …" lines are items and lines
// with " | " the rows of a table. A picture stands after image.after lines of text, as the set has it.
function trainingDocLines(set,lines,pictures,heading){
 const list=(Array.isArray(lines)?lines:[]).map(line=>String(line??'').trim()).filter(Boolean);
 const images=(Array.isArray(pictures)?pictures:[]).filter(image=>image&&image.src).sort((a,b)=>(Number(a.after)||0)-(Number(b.after)||0));
 const out=[];let items=[],rows=[],label='',next=0,top=false;
 const flush=()=>{
  if(items.length)out.push(`<ul class="tk-doc-list">${items.join('')}</ul>`);
  if(rows.length)out.push(`<table class="tk-doc-table"><tbody>${rows.join('')}</tbody></table>`);
  if(label)out.push(`<p><strong>${esc(label)}</strong></p>`);
  items=[];rows=[];label='';
 };
 const row=cells=>`<tr>${cells.map(cell=>`<td>${esc(cell.trim())}</td>`).join('')}</tr>`;
 // A glossary written as lines («saludar(se) – at hilse (på hinanden)», 8.12.2026): three or more such lines in a row
 // are a table of word and meaning, the word in bold, as an exam set's own glossary stands; a line ending in ":"
 // just above them («Gloseliste til interview:») is its heading.
 const glossed=line=>String(line).match(/^([^|:]{1,60}?)\s[–—-]\s(\S.{0,120})$/),gloss=list.map(line=>!!glossed(line)&&!/[.!?]$/.test(line)&&!/[.!?]$/.test(glossed(line)[1]));
 const inGloss=list.map((_,index)=>{if(!gloss[index])return false;let from=index,to=index;while(from>0&&gloss[from-1])from--;while(to<list.length-1&&gloss[to+1])to++;return to-from>=2});
 list.forEach((line,index)=>{
  while(next<images.length&&Math.max(0,Number(images[next].after)||0)<=index){flush();out.push(trainingTaskPicture(set,images[next++]));top=false}
  if(inGloss[index]){if(items.length||label)flush();const found=glossed(line);rows.push(`<tr><td><strong>${esc(found[1].trim())}</strong></td><td>${esc(found[2].trim())}</td></tr>`);top=false;return}
  if(/:$/.test(line)&&line.length<=70&&inGloss[index+1]){flush();out.push(`<p><strong>${esc(line)}</strong></p>`);top=false;return}
  const mark=line.match(/^(\(?[a-zA-Z]\)|\(?\d{1,2}[.)])(?:\s*\|\s*|\s+)(\S.*)$/),closed=/[.!?…,;:]$/.test(line);
  if(heading&&index===0&&list.length>1&&line.length<=90&&!closed&&!mark&&!line.includes(' | ')||/^(texto|text|tekst|texte|testo)\s+[A-Z0-9]{1,2}\b/i.test(line)&&line.length<=90&&!closed){flush();out.push(`<h3>${esc(line)}</h3>`);top=true;return}
  if(top&&line.length<=70&&!closed&&!mark){out.push(`<p><strong>${esc(line)}</strong></p>`);return}
  top=false;
  if(mark){
   if(mark[2].includes(' | ')){if(items.length||label)flush();rows.push(row([mark[1],...mark[2].split(' | ')]));return}
   if(rows.length||label)flush();items.push(`<li><span class="tk-doc-mark">${esc(mark[1])}</span><span>${esc(mark[2])}</span></li>`);return;
  }
  if(line.includes(' | ')){if(items.length||label)flush();rows.push(row(line.split(' | ')));return}
  if(/^\p{Lu}[\p{L}'’.\-]{0,20}(?: [\p{L}'’.\-]{1,20})?:$/u.test(line)){flush();label=line;return}
  const speaker=line.match(/^(\p{Lu}\p{L}{1,20}(?: \p{Lu}\p{L}{1,20})?:)\s+(\S.*)$/u),said=label;
  if(items.length||rows.length)flush();label='';
  out.push(said?`<p><strong>${esc(said)}</strong> ${esc(line)}</p>`:speaker?`<p><strong>${esc(speaker[1])}</strong> ${esc(speaker[2])}</p>`:`<p>${esc(line)}</p>`);
 });
 while(next<images.length){flush();out.push(trainingTaskPicture(set,images[next++]))}
 flush();
 return out.join('');
}

// ---------------------------------------------------------------------------------------------------------------
// A task to press in. A task that asks for a choice, pairs, an order or words in blanks is not answered in a text
// box: the app has the AI read the task once and say what its parts are (kept ever after), and the page shows each
// part as something to press. A task that asks for written text keeps the text box. The answers are put together
// as text and checked like any other answer.
const TRAINING_CLICK_WORDS=/mark[ée]r|sandt eller falsk|sand eller falsk|true or false|forbind|vælg d|vælg mellem|sæt .{0,40}rækkefølge|indsæt|kryds af|sæt kryds|match the|choose the|fill in|put .{0,30}in order|multiple choice/i;
// Whether a task looks like one to press in: its words say so, it has blanks, columns, or words to choose between.
function trainingTaskClickable(task){
 const text=String(task?.text||'');
 // A question with lettered answers, a) b) c) on lines of their own, is pressed too (8.12.2026: "Angiv tekstens tema."
 // with a) … d) stood as text over a box to write in). The app makes such a task ready itself (training.py: local_form).
 return TRAINING_CLICK_WORDS.test(text.slice(0,400))||(text.match(/(?:^|\n)[ \t]*[a-hA-H][ \t]*[).][ \t]*(?:\|[ \t]*)?\S/g)||[]).length>=2||/_{3,}/.test(text)||(text.match(/ \| /g)||[]).length>=3||(text.match(/\S+ \/ \S+ \/ \S+/g)||[]).length>=2;
}
function trainingTaskFormEntry(active=trainingState.active){return trainingState.forms.get(trainingTaskKey(active))||null}
function trainingLoadForm(active=trainingState.active,start=false){
 const key=trainingTaskKey(active),entry=trainingState.forms.get(key);
 if(!active?.exam_task||entry?.status==='ready'||entry?.asking||entry?.status==='error'&&!start)return;
 trainingState.forms.set(key,{status:entry?.status||'working',parts:[],asking:true});
 api('training-task-form',{set_id:active.exam_set,task_id:active.exam_task,start:!!start},30000).then(result=>{
  // "none": nobody has asked for the task yet, and this page cannot (no AI): it is answered as text.
  trainingState.forms.set(key,{status:['ready','working','error'].includes(result?.status)?result.status:'error',parts:Array.isArray(result?.parts)?result.parts:[],error:result?.error||''});
 }).catch(error=>{trainingState.forms.set(key,{status:'error',parts:[],error:error.message})}).finally(()=>{
  if(!trainingState.root?.isConnected)return;
  // Still being made: asked after again in a moment. formWait names the task that waits; a task the student went away
  // from meanwhile is asked after when they come back to it (trainingPaintTask).
  if(trainingState.forms.get(key)?.status==='working'&&trainingTaskKey()===key&&trainingState.view==='task'){clearTimeout(trainingState.formTimer);trainingState.formWait=key;trainingState.formTimer=setTimeout(()=>{trainingState.formWait='';const entry=trainingState.forms.get(key);if(entry)entry.asking=false;if(trainingTaskKey()===key&&trainingState.view==='task')trainingLoadForm(trainingState.active,false)},1300)}
  trainingPaintTask();
 });
}
// Made ready ahead (8.12.2026, asked for: "kan appen forberede opgaver i baggrunden?"): while the student is on a task,
// the next two tasks of the set that are not right yet and are answered by pressing get their form made in the
// background; on the set's page, the first task not solved (the one its button opens). Only with AI connected, each
// task once (the app keeps what it made, so a task made before is only fetched), and the app makes no more than two
// such at a time: one it refuses for now ("busy") is asked again a little later. The result stands where opening the
// task looks for it: ready, or still being made (then the task's screen asks after it as it does for its own).
function trainingFormsAhead(setId,taskId=''){
 if(!setId||!trainingOnline())return;
 const tasks=trainingTaskList(setId);if(!tasks.length)return;
 const states=trainingTaskStates(setId),open=tasks.filter((task,index)=>states[index]!=='correct'),asked=trainingState.formsAhead||(trainingState.formsAhead=new Map());
 let wanted;
 if(taskId){const at=tasks.findIndex(task=>task.id===taskId);if(at<0)return;wanted=open.filter(task=>tasks.indexOf(task)>at).slice(0,2)}
 else{const first=tasks.find((task,index)=>states[index]==='new')||open[0];wanted=first?[first]:[]}
 for(const task of wanted){
  const key='task:'+setId+':'+task.id;
  if(!trainingTaskClickable(task)||trainingState.forms.has(key)||(asked.get(key)||0)>Date.now())continue;
  asked.set(key,Infinity);trainingState.forms.set(key,{status:'working',parts:[],asking:true,ahead:true});
  api('training-task-form',{set_id:setId,task_id:task.id,start:true,ahead:true},30000).then(result=>{
   if(result?.status==='ready'||result?.status==='working'){
    const entry={status:result.status,parts:Array.isArray(result.parts)?result.parts:[],error:''};trainingState.forms.set(key,entry);
    if(result.status==='working')trainingFormAheadWatch(setId,task.id,key,entry,0);
   }else{trainingState.forms.delete(key);if(result?.busy)asked.set(key,Date.now()+4000)}
  }).catch(()=>{trainingState.forms.delete(key);asked.set(key,Date.now()+30000)}).finally(()=>{
   // The student may have opened the task meanwhile: its screen shows the form, or asks after it.
   if(trainingState.root?.isConnected&&trainingState.view==='task'&&trainingTaskKey()===key)trainingPaintTask();
  });
 }
}
// A form being made ahead is asked after now and then (every four seconds, two minutes at most, while Træning is
// open), so it stands ready when its task is opened. It stops once the task's screen asks after it itself (the entry
// is replaced). Asked with ahead: one that failed is not made again from here, but when its task is opened.
function trainingFormAheadWatch(setId,taskId,key,entry,tries){
 setTimeout(()=>{
  if(tries>=30||trainingState.forms.get(key)!==entry||!trainingState.root?.isConnected)return;
  api('training-task-form',{set_id:setId,task_id:taskId,ahead:true},30000).then(result=>{
   if(trainingState.forms.get(key)!==entry)return;
   if(result?.status==='working')trainingFormAheadWatch(setId,taskId,key,entry,tries+1);
   else if(result?.status==='ready'){trainingState.forms.set(key,{status:'ready',parts:Array.isArray(result.parts)?result.parts:[],error:''});if(trainingState.view==='task'&&trainingTaskKey()===key)trainingPaintTask()}
   else trainingState.forms.delete(key);
  }).catch(()=>{});
 },4000);
}
// What stands under the task: "text" (a box to write in), "wait" (the task is being made ready), or "form".
function trainingTaskMode(active,task){
 const key=trainingTaskKey(active),entry=trainingState.forms.get(key);
 if(!trainingTaskClickable(task)||trainingState.formText.has(key))return 'text';
 if(entry?.status==='ready')return entry.parts.length?'form':'text';
 if(entry?.status==='error')return 'text';
 return 'wait';
}
function trainingFormDraft(key=trainingTaskKey()){
 let draft=trainingState.formDrafts[key];
 if(!draft||typeof draft!=='object'){draft={pick:{},pairs:{},order:{},blanks:{},text:{}};trainingState.formDrafts[key]=draft}
 for(const name of ['pick','pairs','order','blanks','text'])if(!draft[name]||typeof draft[name]!=='object')draft[name]={};
 return draft;
}
function trainingFormSave(){trainingStore('taskForms',trainingState.formDrafts)}
function trainingFormBlanks(part){return part.left.flatMap((text,sentence)=>trainingFillParts(text).slice(1).map((rest,blank)=>sentence+':'+blank))}
// The blank each word of a part's bank stands in, as it is or bent, or '' (trainingBankOwners).
function trainingFormOwners(part,draft,index){
 // The set's task says itself whether the bank's words are to be bent ("bøj det i den rigtige form").
 const keys=trainingFormBlanks(part),bend=/(?<!\p{L})bøj/iu.test((part.prompt||'')+' '+(trainingActiveTask(trainingState.active)?.text||''));
 return trainingBankOwners(part.right,keys.map(key=>draft.blanks[index]?.[key]),bend).map(owner=>keys[owner]||'')
}
function trainingFormOrder(part,draft,index){const kept=draft.order[index];return Array.isArray(kept)&&kept.length===part.left.length&&[...kept].sort((a,b)=>a-b).every((value,position)=>value===position)?kept:part.left.map((text,position)=>position)}
function trainingFormWriteChoice(part){return trainingState.hideOptions&&part?.kind==='choice'&&trainingCanWriteChoice(part.prompt)}
function trainingFormAnswered(part,draft,index){
 if(trainingFormWriteChoice(part))return !!String(draft.text[index]||'').trim();
 if(part.kind==='choice')return Number.isInteger(draft.pick[index])&&!!part.options[draft.pick[index]];
 if(part.kind==='match')return part.left.every((text,position)=>Number.isInteger(draft.pairs[index]?.[position]));
 if(part.kind==='fill')return trainingFormBlanks(part).every(key=>String(draft.blanks[index]?.[key]||'').trim());
 if(part.kind==='write')return !!String(draft.text[index]||'').trim();
 return true;
}
function trainingFormCount(parts,draft){return parts.filter((part,index)=>trainingFormAnswered(part,draft,index)).length}
// A part's question in pieces (6.12.2026): a sentence with several places to choose a word comes as one part per
// place, and each part's question kept the other places as they stand in the set ("conocidas / conocida / …"), which
// read as part of the sentence. A group of words that is another choice part's options is that part's place: it shows
// the word picked there, or "…" until one is. The part's own place (___) shows its own pick. [{kind,text,part}]:
// kind "text", "own" (this part's place) or "other" (another part's place).
function trainingFormPieces(parts,index){
 const text=String(parts[index]?.prompt||''),literal=part=>part.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'),pieces=[];
 const words=value=>new Set(String(value||'').toLowerCase().match(/[\p{L}\p{N}]{4,}/gu)||[]),own=words(text);
 const finders=parts.map((other,at)=>at!==index&&other?.kind==='choice'&&other.options?.length>1?{part:at,pattern:new RegExp('(?<![\\p{L}\\p{N}])'+other.options.map(option=>literal(String(option).trim())).join('\\s*/\\s*')+'(?![\\p{L}\\p{N}])','iu'),shared:[...own].filter(word=>words(other.prompt).has(word)).length}:null).filter(Boolean);
 let rest=text;
 while(rest){
  // The first group of another part's words. Where several parts have the same words: the nearest part's place, then
  // the part whose question shares the most words with this one (the same sentence); still even, the words stay as the
  // set wrote them, so a pick from another sentence is never put in.
  let first=null;
  for(const finder of finders){const match=finder.pattern.exec(rest);if(!match)continue;
   const found={index:match.index,length:match[0].length,kind:'other',part:finder.part,distance:Math.abs(finder.part-index),shared:finder.shared};
   if(!first||found.index<first.index)first=found;
   else if(found.index===first.index&&found.length===first.length){
    const nearer=found.distance-first.distance||first.shared-found.shared;
    if(nearer<0)first=found;else if(!nearer)first={...first,kind:'text'};
   }}
  const gap=/_{3,}/.exec(rest);if(gap&&(!first||gap.index<first.index))first={index:gap.index,length:gap[0].length,kind:'own',part:index};
  if(!first){pieces.push({kind:'text',text:rest});break}
  if(first.index)pieces.push({kind:'text',text:rest.slice(0,first.index)});
  pieces.push({kind:first.kind,text:rest.slice(first.index,first.index+first.length),part:first.part});
  rest=rest.slice(first.index+first.length);
 }
 return pieces;
}
function trainingFormPicked(parts,draft,at){if(trainingFormWriteChoice(parts[at]))return String(draft.text[at]||'').trim();const choice=draft.pick?.[at];return parts[at]?.kind==='choice'&&Number.isInteger(choice)?String(parts[at].options[choice]??''):''}
function trainingWithoutNumber(text,index){const own=String(text).match(/^\s*(\d+)[.)]\s+(?=\S)/);return own&&Number(own[1])===index+1?String(text).slice(own[0].length):text}
function trainingFormPromptHtml(parts,draft,index){
 return trainingFormPieces(parts,index).map((piece,place)=>{
  // The question's own number stands in the mark before it; a set that has it in the text too does not show it twice.
  if(piece.kind==='text')return esc(place||parts.length<2?piece.text:trainingWithoutNumber(piece.text,index));
  const picked=trainingFormPicked(parts,draft,piece.part);
  if(piece.kind==='own')return `<span class="tk-gap${picked?' is-filled':''}">${picked?esc(picked):'<span class="sr-only">hul</span>'}</span>`;
  return `<span class="tk-other" title="${picked?'Dit valg i ':'Vælges i '}spørgsmål ${piece.part+1}">${picked?esc(picked):'…'}</span>`;
 }).join('');
}
// The student's answers as the text the tutor reads: each part with what it asked and what was answered. Another
// part's place in a question stands with the word picked there, as the student saw it.
function trainingFormAnswer(parts,draft){
 return parts.map((part,index)=>{
  const asked=trainingFormPieces(parts,index).map(piece=>piece.kind==='other'?trainingFormPicked(parts,draft,piece.part)||piece.text:piece.text).join(''),head=parts.length>1?(index+1)+'. '+trainingWithoutNumber(asked,index):asked;
  if(part.kind==='choice'&&!trainingFormWriteChoice(part))return head+'\nSvar: '+TRAINING_OPTION_LETTERS[draft.pick[index]]+') '+part.options[draft.pick[index]];
  if(part.kind==='match')return head+'\n'+part.left.map((text,position)=>text+' → '+part.right[draft.pairs[index][position]]).join('\n');
  if(part.kind==='order')return head+'\nMin rækkefølge: '+trainingFormOrder(part,draft,index).map(position=>part.left[position]).join(' | ');
  if(part.kind==='fill')return head+'\n'+part.left.map((text,sentence)=>{const pieces=trainingFillParts(text);return pieces.map((piece,blank)=>piece+(blank<pieces.length-1?'['+String(draft.blanks[index]?.[sentence+':'+blank]||'').trim()+']':'')).join('')}).join('\n');
  return head+'\nSvar: '+String(draft.text[index]||'').trim();
 }).join('\n\n');
}
// The student's answer in the shape the app checks at once (form_keys.py): one value per part.
function trainingFormValues(parts,draft){
 return parts.map((part,index)=>trainingFormWriteChoice(part)||part.kind==='write'?String(draft.text[index]||'').trim():part.kind==='choice'?draft.pick[index]:part.kind==='match'?part.left.map((text,position)=>draft.pairs[index]?.[position]):part.kind==='order'?trainingFormOrder(part,draft,index):trainingFormBlanks(part).map(key=>String(draft.blanks[index]?.[key]||'').trim()));
}
// An answer the app has checked itself (message.form_check: values, marks, detail, parts) stands marked in the task.
function trainingFormChecked(reply,parts){const check=reply?.form_check;return check&&Array.isArray(check.values)&&check.values.length===parts?.length&&Array.isArray(check.marks)&&check.marks.length===parts.length&&Array.isArray(check.parts)?check:null}
function trainingFormShown(reply){return !!trainingState.formShown?.has(String(reply?.id||''))}
// One part as it was answered, marked: what was pressed in green or red, and under it why it is right, or where to look.
// The right answer to a wrong part stands there only when the student has asked for it ("Vis svaret").
function trainingFormResultHtml(part,index,check,shown){
 const value=check.values[index],ok=!!check.marks[index],rows=Array.isArray(check.detail?.[index])?check.detail[index]:[],key=check.parts[index]||{},reveal=shown&&!ok;
 const state=right=>right?' is-right':' is-wrong';let body='';
 if(part.kind==='choice'){
  const picked=Number.isInteger(value)?value:part.options.findIndex(option=>option.trim().toLowerCase()===String(value||'').trim().toLowerCase()),short=part.options.every(option=>option.length<=22)&&part.options.length<=5;
  body=`<div class="tk-options${short?' is-inline':''}">${part.options.map((option,choice)=>{const mark=choice===picked?state(ok):reveal&&choice===key.right?' is-right':'';return `<div class="tk-option is-fixed${mark}"><span class="tk-letter">${mark?trainingHubIcon(mark===' is-right'?'check':'close'):TRAINING_OPTION_LETTERS[choice]}</span><span>${esc(option)}</span>${mark?`<span class="sr-only">${choice===picked?(ok?'Dit svar, rigtigt':'Dit svar, forkert'):'Det rigtige svar'}</span>`:''}</div>`}).join('')}</div>`;
 }else if(part.kind==='match'){
  body=`<div class="tk-result-rows">${part.left.map((text,position)=>{const right=!!rows[position],to=part.right[value?.[position]]??'',fix=part.right[key.right?.[position]]??'';return `<div class="tk-result-row${state(right)}"><span class="tk-letter">${trainingHubIcon(right?'check':'close')}</span><div><strong>${esc(text)}</strong><span>${esc(to)}</span>${reveal&&!right&&fix?`<em>Rigtigt: ${esc(fix)}</em>`:''}</div></div>`}).join('')}</div>`;
 }else if(part.kind==='order'){
  body=`<ol class="tk-order">${(Array.isArray(value)?value:[]).map((item,place)=>`<li class="is-right"><span class="tk-letter">${place+1}</span><span>${esc(part.left[item]??'')}</span></li>`).join('')}</ol>`;
 }else if(part.kind==='fill'){
  let at=-1;
  body=`<div class="tk-fill">${part.left.map(text=>{const pieces=trainingFillParts(text);return `<p>${pieces.map((piece,blank)=>{if(blank>=pieces.length-1)return esc(piece);at++;const right=!!rows[at];return `${esc(piece)}<span class="tk-filled${state(right)}">${esc(String(value?.[at]??''))}</span>${reveal&&!right?`<span class="tk-filled is-right">${esc(String(key.right?.[at]??''))}</span>`:''}`}).join('')}</p>`}).join('')}</div>`;
 }
 const note=ok||reveal?key.why:key.hint;
 const said=note?`<p class="tk-note${ok||reveal?'':' is-hint'}">${ok||reveal?'':'<strong>Tip</strong> '}${esc(note)}</p>`:'';
 // Under a long list the hint was out of sight: there it stands over the rows it is about.
 return part.kind==='choice'||ok||reveal?body+said:said+body;
}
// result: {check, shown} when the app has checked the answer; busy while the tutor reads it (nothing can be pressed).
function trainingFormHtml(parts,draft,heading='',{check=null,shown=false,busy=false}={}){
 const many=parts.length>1,plain=text=>String(text||'').replace(/\s*\(?\s*\d+(?:[/,]\d+)?\s*points?\s*\)?\.?\s*$/i,'').replace(/[\s.:?!]+$/,'').replace(/\s+/g,' ').trim().toLowerCase(),said=!many&&!!heading&&plain(parts[0]?.prompt)===plain(heading);
 // The places in the questions show the answer that was checked, not what the student has chosen since.
 if(check)draft={...draft,pick:{...check.values},text:Object.fromEntries(check.values.map((value,index)=>[index,parts[index].options?.[value]??value]))};
 return `<div class="tk-form${check?' is-checked':''}"${busy?' inert':''}>${parts.map((part,index)=>{
  const done=trainingFormAnswered(part,draft,index)&&part.kind!=='order';
  const legend=said?'':`<header class="tk-part-head">${many?check?`<span class="tk-part-no ${check.marks[index]?'is-right':'is-wrong'}">${trainingHubIcon(check.marks[index]?'check':'close')}</span>`:`<span class="tk-part-no${done?' is-done':''}">${done?trainingHubIcon('check'):index+1}</span>`:''}<p>${trainingFormPromptHtml(parts,draft,index)}</p></header>`;
  let body='';
  if(check)body=trainingFormResultHtml(part,index,check,shown);
  else if(part.kind==='choice'&&!trainingFormWriteChoice(part)){
   const short=part.options.every(option=>option.length<=22)&&part.options.length<=5;
   body=`<div class="tk-options${short?' is-inline':''}" role="radiogroup">${part.options.map((option,choice)=>`<button type="button" class="tk-option${draft.pick[index]===choice?' is-on':''}" role="radio" aria-checked="${draft.pick[index]===choice}" data-tk-pick="${index}:${choice}"><span class="tk-letter">${TRAINING_OPTION_LETTERS[choice]}</span><span>${esc(option)}</span></button>`).join('')}</div>`;
  }else if(part.kind==='match'){
   const pairs=draft.pairs[index]||{},held=draft.held?.part===index?draft.held.left:-1,used=new Set(Object.values(pairs));
   body=`<div class="tk-match"><div class="tk-match-col">${part.left.map((text,position)=>{const to=pairs[position];return `<button type="button" class="tk-pair${held===position?' is-held':''}${Number.isInteger(to)?' is-paired':''}" data-tk-left="${index}:${position}"><span class="tk-letter">${position+1}</span><span>${esc(text)}</span>${Number.isInteger(to)?`<em>${trainingPairLetter(to)}</em>`:''}</button>`}).join('')}</div><div class="tk-match-col">${part.right.map((text,position)=>`<button type="button" class="tk-pair is-right${used.has(position)?' is-used':''}" data-tk-right="${index}:${position}"><span class="tk-letter">${trainingPairLetter(position)}</span><span>${esc(text)}</span></button>`).join('')}</div></div><p class="tk-hint">${held>=0?'Tryk nu på det, der hører til, i højre spalte.':'Tryk på et punkt til venstre og derefter på det, der hører til.'}</p>`;
  }else if(part.kind==='order'){
   const order=trainingFormOrder(part,draft,index);
   body=`<ol class="tk-order">${order.map((item,place)=>`<li><span class="tk-letter">${place+1}</span><span>${esc(part.left[item])}</span><button type="button" class="tr-icon" data-tk-move="${index}:${place}:-1" aria-label="Flyt op" ${place?'':'disabled'}>${trainingHubIcon('up')}</button><button type="button" class="tr-icon" data-tk-move="${index}:${place}:1" aria-label="Flyt ned" ${place<order.length-1?'':'disabled'}>${trainingHubIcon('down')}</button></li>`).join('')}</ol>`;
  }else if(part.kind==='fill'){
   const owners=trainingFormOwners(part,draft,index);
   body=`${part.right.length&&!trainingState.hideOptions?`<div class="tk-words-bank">${part.right.map((word,choice)=>`<button type="button" class="tk-word${owners[choice]?' is-used':''}" data-tk-word="${index}:${choice}">${esc(word)}</button>`).join('')}</div>`:part.right.length?trainingBaseHtml('fill',part.left.join(' / '),part.right):''}<div class="tk-fill">${part.left.map((text,sentence)=>{const pieces=trainingFillParts(text);return `<p>${pieces.map((piece,blank)=>esc(piece)+(blank<pieces.length-1?`<input type="text" class="tk-blank" data-tk-blank="${index}:${sentence}:${blank}" autocomplete="off" autocapitalize="off" spellcheck="false" aria-label="Hul ${blank+1}" data-no-word-help>`:'')).join('')}</p>`}).join('')}</div>`;
  }else if(part.kind==='choice')body=`${trainingBaseHtml('choice',part.prompt,part.options)}<input type="text" class="tk-answer tr-task-recall" maxlength="6000" placeholder="Skriv dit svar…" aria-label="Dit svar til spørgsmål ${index+1}" data-tk-text="${index}" data-no-word-help autocomplete="off" autocorrect="off" spellcheck="false">`;
  else body=`<textarea class="tk-answer tk-answer-small" rows="3" maxlength="6000" aria-label="Dit svar" data-tk-text="${index}" data-no-word-help></textarea>`;
  return `<section class="tk-part is-${part.kind}">${legend}${body}</section>`;
 }).join('')}</div>`;
}
// Where the student is on a task: writing, waiting for the check, reading the verdict, or stopped by a fault.
function trainingTaskStage(active){
 const messages=Array.isArray(active.messages)?active.messages:[],key=active.id||trainingDraftKey(active);
 let last=-1;for(let index=messages.length-1;index>=0;index--)if(messages[index].role==='user'){last=index;break}
 const answer=last>=0?messages[last]:null,reply=last>=0?messages.slice(last+1).reverse().find(message=>message.role==='assistant')||null:null;
 const waiting=!!active.busy||trainingState.sendLocks.has(key)||trainingState.retryLocks.has(active.id),error=trainingState.clientErrors.get(key)||active.error||(active.can_retry&&['Stoppet','cancelled'].includes(active.status)?'Vurderingen blev stoppet.':'');
 const stage=trainingState.opening?'opening':waiting?'waiting':trainingState.taskRetry===trainingTaskKey(active)?'answer':answer&&reply&&!reply.incomplete?'verdict':answer?'fault':'answer';
 return {stage,answer,reply,error,live:active.busy&&active.stream?.content?active.stream:null};
}
function trainingTaskGiven(answer){
 if(!answer)return '';
 const text=String(answer.content||answer.text||'');
 return text.length>320||text.split('\n').length>5?`<details class="tk-given"><summary>${trainingHubIcon('chevron')}<small>Dit svar</small></summary><div>${esc(text)}</div></details>`:`<div class="tk-given"><small>Dit svar</small><div>${esc(text)}</div></div>`;
}
// "Gennemgå fejlene" beside "Spring over" on a verdict (5.12.2026): the errors of the correction gone through one at a
// time on the task's own page. Each error is broken into its single changes, and every change says why the student's
// words are wrong and why the right ones are right. The conversation's own model makes an error's explanation when the
// student comes to it (the next one is made meanwhile); it is kept by the reply, so going back and forth asks nothing
// again. In every subject. trainingState.walk is {reply, step} while it is open: the reply it belongs to, and the error.
const trainingWalks=new Map();
// A verdict that is not approved yet goes through its errors one at a time at once (6.12.2026: the whole feedback at
// once was too much). "Hele feedbacken" shows it all, and it stays so for that reply (walkShut: the replies shown whole
// while Træning is open); an approved answer shows its verdict.
function trainingWalkOpen(reply){
 const id=String(reply?.id||'');if(!id)return false;
 if(trainingState.walk?.reply===id)return true;
 const review=trainingReview(reply);
 if(trainingState.walkShut?.has(id)||reply.verdict==='correct'||review?.stage!=='review'||!review.errors.length)return false;
 trainingState.walk={reply:id,step:0};return true;
}
function trainingWalkKey(reply,index,error){return 'k'+trainingHelpKey([String(reply?.id||''),index,error?.rule||'',error?.places||[]])}
// last: the last step; after the errors may come one more, with what the student did well.
function trainingWalkStep(errors,last=errors.length-1){return Math.max(0,Math.min(last,Number(trainingState.walk?.step)|0))}
// The result above the walk: the verdict and the feedback's first sentence (the rest is in "Hele feedbacken").
function trainingWalkVerdict(kind,text){
 const verdict=trainingVerdicts[kind]||trainingVerdicts.none;let line=String(text||'').trim().split(/\n\s*\n/)[0].replace(/\s+/g,' ').trim();
 line=line.match(/^.{20,}?[.!?](?=\s+[\p{Lu}¿¡*"“])/u)?.[0]||line;
 if(line.length>320)line=line.slice(0,320).replace(/\s+\S*$/,'')+' …';
 return `<div class="tk-walk-verdict is-${trainingVerdicts[kind]?kind:'none'}"><span class="tk-verdict-mark" aria-hidden="true">${trainingHubIcon(verdict.icon)}</span><p><strong>${verdict.title}</strong>${line?`<span>${trainingInlineMarkup(line)}</span>`:''}</p></div>`;
}
// The student's own answer with the corrections in it (24.12.2026, asked for: a card with "Du skrev [sienten]" and "Det
// rigtige [dicen]", away from the sentence, made no sense). The task stands as the student did it, every wrong word with
// the right one beside it, and why the one gone through is wrong right under its line; a press on another shows that one.
// The errors are gone through as they stand in the answer; what is missing, or cannot be placed for certain, comes last.
function trainingWalkErrors(review,answer){
 const errors=review?.stage==='review'?review.errors:[],marks=trainingErrorMarks(String(answer?.content||answer?.text||''),errors);
 const at=errors.map((error,index)=>marks.find(mark=>mark.error===index)?.start??Number.MAX_SAFE_INTEGER);
 return errors.map((error,index)=>index).sort((one,other)=>at[one]-at[other]||one-other).map(index=>errors[index]);
}
// Only what differs is struck out: "platicar → despedir" corrected to "platicar → callar" is one word. {start,end} in said.
function trainingWalkFix(said,right){
 const old=[...String(said).matchAll(/\S+/g)],put=[...String(right).matchAll(/\S+/g)];
 let from=0,tail=0;const most=Math.min(old.length,put.length),same=(one,other)=>one?.[0]===other?.[0];
 while(from<most&&same(old[from],put[from]))from++;
 while(tail<most-from&&same(old[old.length-1-tail],put[put.length-1-tail]))tail++;
 // Words that are only put in stand with a word beside them; nothing that differs: the whole place.
 if(from+tail>=old.length){if(from+tail>=put.length)from=tail=0;else if(from)from--;else tail--}
 const first=old[from],last=old[old.length-1-tail],start=put[from],end=put[put.length-1-tail];
 return {start:first?.index||0,end:last?last.index+last[0].length:String(said).length,right:start&&end&&end.index>=start.index?String(right).slice(start.index,end.index+end[0].length):''};
}
function trainingWalkText(answer,errors,index,why,task){
 const value=String(answer?.content||answer?.text||''),found=trainingErrorMarks(value,errors);if(!value.trim())return why;
 // Words written in a task's blanks stand in [brackets], for the tutor to read. Here they are the text's own words.
 const blanks=[...value.matchAll(/\[([^\[\]\n]*)\]/g)].map(match=>({start:match.index,end:match.index+match[0].length}));
 const bare=text=>blanks.length?String(text).replace(/[\[\]]/g,''):String(text);
 const marks=found.map(mark=>{
  const hole=blanks.find(blank=>blank.start===mark.start-1&&blank.end===mark.end+1),start=hole?.start??mark.start,end=hole?.end??mark.end;
  const fix=trainingWalkFix(value.slice(start,end),errors[mark.error].places[mark.place].right);
  return {error:mark.error,whole:{start,end},start:start+fix.start,end:start+fix.end,right:fix.right};
 });
 // A blank no error is about is right, when every error is known to stand somewhere else.
 const sure=errors.every((error,at)=>error.places.length&&error.places.filter(place=>place.wrong).length===found.filter(mark=>mark.error===at).length);
 const good=sure?blanks.filter(blank=>!marks.some(mark=>mark.whole.start<blank.end&&mark.whole.end>blank.start)).map(blank=>({...blank,good:true})):[];
 const spots=[...marks,...good].sort((one,other)=>one.start-other.start);
 // The task's own line over the blanks is in the card above already.
 const plain=text=>String(text||'').replace(/\s+/g,' ').trim().toLowerCase(),top=value.indexOf('\n'),head=top>0?value.slice(0,top):'';
 let at=head.trim()&&!/^\s*\d+[.)]\s/.test(head)&&value.slice(top).trim()&&plain(task?.text).includes(plain(head))&&!spots.some(spot=>spot.start<top)?top+1:0;
 const piece=spot=>{
  const said=bare(value.slice(spot.start,spot.end)).trim();
  if(spot.good)return `<span class="tk-marked-good"><span class="sr-only">Rigtigt: </span>${esc(said)}</span>`;
  const right=bare(spot.right).trim(),now=spot.error===index;
  return `<span class="tk-marked-fix${now?' is-now':''}" role="button" tabindex="0" data-tk-walk-step="${spot.error}" aria-expanded="${now}" title="Se hvorfor"><del><span class="sr-only">Du skrev: </span>${esc(said||'(tomt)')}</del>${right?` <ins><span class="sr-only">Rigtigt: </span>${esc(right)}</ins>`:''}</span>`;
 };
 let html='',fresh=false,told=false;
 while(at<value.length){
  // One line of the answer; a correction that runs over the end of a line keeps its lines together.
  let end=value.indexOf('\n',at);if(end<0)end=value.length;
  for(let over;over=spots.find(spot=>spot.start<end&&spot.end>end);){end=value.indexOf('\n',over.end);if(end<0)end=value.length}
  if(!value.slice(at,end).trim()){fresh=true;at=end+1;continue}
  const own=spots.filter(spot=>spot.start>=at&&spot.end<=end);let line='',from=at;
  for(const spot of own){line+=esc(bare(value.slice(from,spot.start)))+piece(spot);from=spot.end}
  html+=`<p${fresh&&html?' class="is-apart"':''}>${line}${esc(bare(value.slice(from,end)))}</p>`;fresh=false;
  if(!told&&own.some(spot=>spot.error===index)){html+=why;told=true}
  at=end+1;
 }
 return `<div class="tk-marked">${html}${told?'':why}</div>`;
}
// finish: the last step's main button; an approved answer goes onward (the verdict's own button), else it is written again.
// frame (the walk in place of the verdict): kind and text of the verdict for the line above it, strengths for one more
// step after the errors, and skip, the way past the task, beside the last step's button.
// One half of a correction in the walk (6.12.2026, asked for: a clean card with only the student's own words and why
// they are wrong, then the right words and why they are right; the task's text and where it stood are not repeated).
function trainingWalkPart(kind,label,text,why){
 if(!text&&!why)return '';
 return `<div class="tk-walk-part is-${kind}"><h4>${trainingHubIcon(kind==='right'?'check':'close')}<span>${label}</span></h4>${text?`<p class="tk-walk-said">${esc(text)}</p>`:''}${why?`<p class="tk-walk-because">${trainingInlineMarkup(why)}</p>`:''}</div>`;
}
function trainingWalkHtml(reply,answer,errors,finish='',frame={}){
 const strengths=Array.isArray(frame.strengths)?frame.strengths:[],end=errors.length-(strengths.length?0:1),own=(at,why)=>trainingWalkText(answer,errors,at,why,frame.task);
 const top=frame.kind?trainingWalkVerdict(frame.kind,frame.text):'',index=trainingWalkStep(errors,end);
 const back=`<button type="button" class="tk-plain" data-tk-walk-close>${trainingHubIcon('list')}<span>Hele feedbacken</span></button>`,before=`<button type="button" class="tk-plain" data-tk-walk-step="${index-1}" ${index?'':'disabled'}>Forrige</button>`;
 const done=finish||`<button type="button" class="tk-primary" data-tk-retry>${trainingHubIcon('pencil')}<span>${strengths.length?'Prøv igen':'Skriv svaret igen'}</span></button>`;
 // After the errors: what the student did well, and the way on.
 if(index===errors.length)return `${top}<section class="tk-walk tk-walk-end" aria-label="Det gjorde du godt"><header class="tk-walk-top"><span class="tk-walk-count">Til sidst</span><span class="tk-walk-dots" aria-hidden="true">${errors.map(()=>'<i class="is-done"></i>').join('')}</span></header>${own(-1,'')}`
  +`<h2 class="tk-walk-rule tk-walk-good-head">${trainingHubIcon('check')}<span>Det gjorde du godt</span></h2><ul class="tk-walk-good">${strengths.map(item=>`<li>${trainingInlineMarkup(item.replace(/«\[([^\[\]\n]*)\]»/g,'«$1»'))}</li>`).join('')}</ul>${finish?'':`<p class="tk-walk-next">Ret nu ${errors.length===1?'fejlen':'de '+errors.length+' fejl'} i dit svar, og tjek det igen.</p>`}${frame.more||''}</section>`
  +`<footer class="tk-foot tk-walk-foot">${back}<div class="tk-foot-actions">${before}${frame.skip||''}${done}</div></footer>`;
 const error=errors[index],state=trainingWalks.get(trainingWalkKey(reply,index,error))||{},last=index===end;
 const dots=errors.map((item,at)=>`<i class="${at<index?'is-done':at===index?'is-now':''}"></i>`).join('');
 // Why it is wrong, as the correction says it. The longer explanation, change by change, is made when it is asked for.
 const placed=trainingErrorMarks(String(answer?.content||answer?.text||''),errors).filter(mark=>mark.error===index).map(mark=>mark.place);
 const loose=error.places.filter((place,at)=>!placed.includes(at)).map(place=>`<p class="tr-review-fix">${place.wrong?`<del><span class="sr-only">Du skrev: </span>${esc(place.wrong)}</del>`:'<span class="tr-review-missing">Mangler</span>'}${place.right?`<span class="tr-review-arrow" aria-hidden="true">→</span><ins><span class="sr-only">Rigtigt: </span>${esc(place.right)}</ins>`:''}</p>`).join('');
 let body=error.why?`<div class="tk-walk-short training-message-copy">${trainingMarkup(error.why)}</div>`:'';
 if(state.status==='done'){
  const many=state.steps.length>1;
  body=`<ol class="tk-walk-steps">${state.steps.map((step,at)=>`<li class="tk-walk-step">${many?`<span class="tk-walk-no" aria-hidden="true">${at+1}</span>`:''}<div class="tk-walk-step-body">${trainingWalkPart('wrong',step.wrong?'Du skrev':'Mangler',step.wrong,step.wrong_why)}${trainingWalkPart('right','Det rigtige',step.right,step.right_why)}</div></li>`).join('')}</ol>`
   +`${state.remember?`<p class="tk-walk-remember"><strong>Husk</strong><span>${trainingInlineMarkup(state.remember)}</span></p>`:''}`;
 }else if(state.status==='error')body+=`<p class="tk-fault" role="alert">${esc(state.error||'Gennemgangen kunne ikke laves.')}</p><button type="button" class="tk-link" data-tk-walk-again>${trainingHubIcon('refresh')}<span>Prøv igen</span></button>`;
 else if(state.status==='loading')body+=`<p class="tk-walk-wait" role="status"><span class="tk-working">${typeof thinkDots==='function'?thinkDots(trainingState.active?.model||''):'<span class="tr-thinking-dot"></span>'}</span><span>Forklarer fejlen …</span></p>`;
 else if(trainingOnline())body+=`<button type="button" class="tk-link" data-tk-walk-again><span>Forklar grundigere</span></button>`;
 const why=`<div class="tk-marked-why"><h2 class="tk-walk-rule">${esc(error.rule)}</h2>${loose}${body}</div>`;
 const label=`Fejl ${index+1} af ${errors.length}`;
 return `${top}<section class="tk-walk" aria-label="${label}"><header class="tk-walk-top"><span class="tk-walk-count">${label}</span><span class="tk-walk-dots" aria-hidden="true">${dots}</span></header>${own(index,why)}${last?frame.more||'':''}</section>`
  +`<footer class="tk-foot tk-walk-foot">${back}<div class="tk-foot-actions">${before}`
  +`${last?(frame.skip||'')+done:`<button type="button" class="tk-primary" data-tk-walk-step="${index+1}"><span>${index===errors.length-1?'Videre':'Næste fejl'}</span>${trainingHubIcon('arrow')}</button>`}</div></footer>`;
}
// The walk on the task the student has open, or null when none is shown.
function trainingWalkNow(){
 const active=trainingState.active;if(!active?.exam_task||trainingState.view!=='task')return null;
 const {stage,answer,reply}=trainingTaskStage(active);if(stage!=='verdict'||!trainingWalkOpen(reply))return null;
 const review=trainingReview(reply),errors=trainingWalkErrors(review,answer);
 return errors.length?{active,answer,reply,errors,index:trainingWalkStep(errors,errors.length-(review.strengths.length?0:1))}:null;
}
function trainingWalkStart(){
 const {stage,reply}=trainingTaskStage(trainingState.active||{});if(stage!=='verdict'||!reply)return;
 trainingState.walk={reply:String(reply.id||''),step:0};trainingState.walkShut?.delete(trainingState.walk.reply);trainingPaintTask();
}
function trainingWalkGo(step){if(!trainingState.walk||!Number.isInteger(step)||step<0)return;trainingState.walk.step=step;trainingState.walk.moves=(trainingState.walk.moves||0)+1;trainingPaintTask()}
async function trainingWalkLoad(index,again=false){
 const now=trainingWalkNow();if(!now||!trainingOnline())return;
 const at=Number.isInteger(index)?index:now.index;if(at<0||at>=now.errors.length)return;
 const error=now.errors[at],key=trainingWalkKey(now.reply,at,error),state=trainingWalks.get(key)||{};
 trainingWalks.set(key,state);trainingTrim(trainingWalks,80);
 // By itself only for an error that came without a why (24.12.2026): the others say it at once, and more is asked for.
 if(state.status==='loading'||!again&&(state.status==='error'||error.why&&state.status!=='done'))return;
 if(state.status!=='done'){
  Object.assign(state,{status:'loading',error:''});if(at===now.index)trainingPaintTask();
  const translate=trainingTranslateState(),task=trainingActiveTask(now.active),moves=trainingState.walk.moves||0;
  try{
   let job=await api('training-translate',{action:'walk',client_id:translate.client,session_id:now.active.id||'',subject:now.active.subject,task:[task?.label,task?.text].filter(Boolean).join('\n'),
    answer:String(now.answer?.content||now.answer?.text||''),error:{rule:error.rule,why:error.why,places:error.places}},30000);
   job=await trainingAwaitWords(job,translate);
   if(job?.status==='done'&&Array.isArray(job.steps)&&job.steps.length)Object.assign(state,{status:'done',steps:job.steps,remember:String(job.remember||'')});
   // Stopped because the student went to another error meanwhile (its job stops this one): asked again when the
   // student comes to it. Stopped otherwise (Træning was left, the app closes): asked again only when pressed.
   else if(['cancelled','stopped'].includes(job?.status))Object.assign(state,(trainingState.walk?.moves||0)!==moves?{status:''}:{status:'error',error:'Forklaringen blev stoppet.'});
   else Object.assign(state,{status:'error',error:String(job?.error||'Gennemgangen kunne ikke laves. Prøv igen.')});
  }catch(error){Object.assign(state,{status:'error',error:error.message})}
  trainingPaintTask();
 }
 // One job at a time: the error the student stands at when it is not made yet (the student went on meanwhile), else,
 // once it is made, the one after it. After an error that failed, nothing more by itself.
 const after=trainingWalkNow();if(!after||String(after.reply.id||'')!==String(now.reply.id||''))return;
 const status=item=>item<after.errors.length?trainingWalks.get(trainingWalkKey(after.reply,item,after.errors[item]))?.status||'':'none';
 const next=!status(after.index)?after.index:status(after.index)==='done'&&!status(after.index+1)?after.index+1:-1;
 if(next>=0)trainingWalkLoad(next);
}
// The way on from a task of a set: the next task that is not right yet, and its button; from the last one, back to the
// set. The task's page offers it with an approved answer, and so does the conversation about the task.
function trainingTaskOnward(active=trainingState.active){
 const tasks=trainingTaskList(active?.exam_set),states=trainingTaskStates(active?.exam_set),position=tasks.findIndex(task=>task.id===active?.exam_task);
 const onward=position<0?null:tasks.slice(position+1).find((item,index)=>states[position+1+index]!=='correct')||null;
 const html=onward?`<button type="button" class="tk-primary" data-tk-open="${esc(onward.id)}"><span>Næste opgave</span>${trainingHubIcon('arrow')}</button>`:`<button type="button" class="tk-primary" data-tk-close><span>${tasks.length&&states.every(value=>value==='correct')?'Sættet er løst':'Til sættets opgaver'}</span>${trainingHubIcon('arrow')}</button>`;
 return {onward,html};
}
// 6.12.2026: a task's answer approved while the student is in the conversation about it (the task's "Spørg om
// feedbacken") stood there with "Alle fejl er rettet" and no way on: the conversation just stopped. Now the last reply
// there ends as the task's page does: "Rigtigt" and the button to the next task. '' when the task is not approved, while
// a reply is made, and until the set's tasks are known (the next one is not known before).
function trainingTaskChatOnward(active,waiting){
 if(!active?.exam_task||!active.exam_set||waiting||trainingTaskVerdict(active)!=='correct')return '';
 trainingLoadTasks(active.exam_set);if(!trainingSetTasks(active.exam_set))return '';
 const verdict=trainingVerdicts.correct;
 return `<div class="tr-onward" role="group" aria-label="${verdict.title}. ${verdict.line}"><span class="tk-verdict-mark" aria-hidden="true">${trainingHubIcon(verdict.icon)}</span><div class="tk-foot-text"><strong>${verdict.title}</strong><small>${verdict.line}</small></div>${trainingTaskOnward(active).html}</div>`;
}
// A task shown as parts to press in keeps its first line in the card; the rest of its wording is shown under it when
// the student asks for it in the Værktøjer menu ("Opgaven, som den står i sættet"), and stays so for that task.
function trainingTaskFolded(active,task){return !!task&&trainingTaskMode(active,task)==='form'&&String(task.text||'').split('\n').filter(line=>line.trim()).length>1}
function trainingTaskOriginalOpen(active){return !!trainingState.originalOpen?.get(trainingTaskKey(active))}
function trainingTaskHtml(active){
 const task=trainingActiveTask(active),tasks=trainingTaskList(active.exam_set);
 if(!task)return {head:`<div class="tk-wait">${trainingState.tasks.get(active.exam_set)==='wait'||!trainingState.tasks.has(active.exam_set)?'Henter opgaven …':'Opgaven findes ikke længere i sættet.'}</div>`,zone:'',stage:'none'};
 const states=trainingTaskStates(active.exam_set),position=tasks.indexOf(task),{stage,answer,reply,error,live}=trainingTaskStage(active);
 // The bar is the way between the set's tasks too (9.12.2026): a press on a piece opens that task. The one the student
 // is on is no way anywhere.
 const stepWord={new:'',tried:'prøvet',skipped:'sprunget over',correct:'rigtig',partial:'delvist rigtig',wrong:'forkert'};
 const steps=tasks.map((item,index)=>{const spoken=trainingTaskSpoken(item,item.group),name=`${spoken.charAt(0).toUpperCase()+spoken.slice(1)}${stepWord[states[index]]?' ('+stepWord[states[index]]+')':''}`;return `<button type="button" class="is-${states[index]}${index===position?' is-here':''}" ${index===position?'aria-current="step" tabindex="-1"':`data-tk-open="${esc(item.id)}"`} aria-label="${esc(name)}" title="${esc(name)}"><i></i></button>`}).join('');
 const group=task.group||{},kicker=[group.title,group.subtitle].filter(Boolean).join(' · ');
 // A task shown as parts to press in stands in those parts: the card keeps its first line, and the rest can be unfolded.
 const lines=String(task.text||'').split('\n').filter(line=>line.trim()),pressed=trainingTaskFolded(active,task);
 const boxed=html=>`<div class="tk-text">${html}</div>`,pictures=Array.isArray(task.images)?task.images:[];
 // The task's pictures always stand open in the card, also when the rest of its wording is folded away.
 const wording=pressed?`${boxed(trainingTaskParagraphs(lines[0]))}${pictures.map(image=>trainingTaskPicture(active.exam_set,image)).join('')}${trainingTaskOriginalOpen(active)?`<section class="tk-intro tk-original" aria-label="Opgaven, som den står i sættet"><header><span>Som den står i sættet</span><button type="button" class="tr-icon" data-tk-original aria-label="Skjul opgaven, som den står i sættet" title="Skjul">${trainingHubIcon('close')}</button></header><div>${trainingTaskOriginalHtml(active.exam_set,task,lines.slice(1))}</div></section>`:''}`:(trainingTaskWordingHtml(active.exam_set,task,lines,pictures,boxed)||boxed('<p>Opgaven står i sættet.</p>'));
 // A picture to write about stands in Billedbeskrivelser's page (training-pictures.js), with the reading text folded under it.
 const picture=typeof trainingPictureOf==='function'?trainingPictureOf(active,task):null;
 const wide=!!trainingState.taskWide&&!picture,introLines=String(group.intro||'').split('\n').filter(line=>line.trim()),introPictures=Array.isArray(group.images)?group.images:[];
 // The part's reading text as a row that unfolds it in the page (8.12.2026: it stood in a grey box with a scrollbar of
 // its own that cut it). Open by itself on the part's first task, folded on the others, and from the student's first
 // press as they left it, for the whole part (trainingState.readOpen, by set and part): the head is drawn again whenever
 // a task's state changes, so the page alone would forget it. The row names the text by its first line when it is short.
 const part=(trainingSetTasks(active.exam_set)?.groups||[]).indexOf(task.group),readKey=active.exam_set+':'+part;
 const readOpen=trainingState.readOpen?.has(readKey)?trainingState.readOpen.get(readKey):!picture&&(group.tasks||[])[0]?.id===task.id;
 const readable=group.intro&&group.intro.length>60||introPictures.length,readName=`Læs ${/^delprøve/i.test(group.title||'')?'teksten':'oplægget'}${group.title?' til '+esc(group.title):''}`;
 const reading=!readable?'':wide?`<section class="tk-sheet" data-tk-sheet="${esc(readKey)}" aria-label="${readName}"><div>${trainingReadingHtml(active.exam_set,group,introLines,introPictures)}</div></section>`:`<details class="tk-intro tk-reading" data-tk-read="${esc(readKey)}"${readOpen?' open':''}><summary><span class="tk-reading-icon">${trainingHubIcon('book')}</span><span class="tk-reading-label"><strong>${readName}</strong>${introLines[0]&&introLines[0].length<=90?`<small>${esc(introLines[0])}</small>`:''}</span>${trainingHubIcon('chevron')}</summary><div>${trainingReadingHtml(active.exam_set,group,introLines,introPictures)}</div></details>`;
 const kind=trainingTaskKind(active.exam_set,task.id);
 const top=`<header class="tk-top"><button type="button" class="tr-icon" data-tk-close aria-label="Tilbage til sættets opgaver" title="Tilbage til sættet">${trainingHubIcon('close')}</button><nav class="tk-steps" aria-label="Sættets opgaver, opgave ${position+1} af ${tasks.length}">${steps}</nav><span class="tk-count">${position+1} / ${tasks.length}</span></header>`,side=trainingDocHoverHtml(reading,trainingLanguage(active.subject));
 const card=`<article class="tk-card">${kicker||kind?`<p class="tk-kicker">${[kicker?`<span>${esc(kicker)}</span>`:'',kind?`<span class="tk-kind" title="Opgavens slags">${esc(kind)}</span>`:''].filter(Boolean).join('')}</p>`:''}<div class="tk-title"><h1>${esc(task.label)}</h1>${task.weight?`<span>${esc(task.weight)} %</span>`:''}</div>${trainingDocHoverHtml(wording,trainingLanguage(active.subject),true)}</article>`;
 const head=top+side+card,boxes={top,side,card,first:(group.tasks||[])[0]?.id===task.id};
 if(picture&&stage!=='opening')return {head:top+side,boxes:{...boxes,card:''},zone:TRAINING_PICTURE_SHELL,stage:'picture',mode:'',picture};
 const online=trainingOnline(),shown=trainingTaskGiven(answer),key=trainingTaskKey(active);
 const fault=error?`<p class="tk-fault" role="alert">${esc(error)}</p>`:'';
 const {onward,html:ahead}=trainingTaskOnward(active);
 const skip=`<button type="button" class="tk-plain" data-tk-skip>${onward?'Spring over':'Spring over og afslut'}</button>`;
 let zone='',mode='';
 if(stage==='opening')zone='<div class="tk-wait">Åbner opgaven …</div>';
 else if(stage==='answer'){
  mode=trainingTaskMode(active,task);
  const connect=online?'':'<button type="button" class="tk-link" data-training-connect>Forbind AI for at få svaret vurderet</button>';
  const leave=answer?'<button type="button" class="tk-plain" data-tk-cancel-retry>Fortryd</button>':skip;
  if(mode==='wait')zone=`<section class="tk-prep" aria-live="polite"><div class="tk-prep-rows"><span></span><span></span><span></span></div><p><span class="tk-working">${typeof thinkDots==='function'?thinkDots(active.model||trainingState.catalog?.default_model||''):'<span class="tr-thinking-dot"></span>'}</span>Gør opgaven klar, så du kan svare ved at trykke …</p><button type="button" class="tk-link" data-tk-as-text>Skriv svaret som tekst i stedet</button></section><footer class="tk-foot">${leave}<span class="tk-space"></span><button type="button" class="tk-primary" disabled>Tjek svar</button></footer>`;
  else if(mode==='form'){
   const parts=trainingTaskFormEntry(active).parts,draft=trainingFormDraft(key),count=trainingFormCount(parts,draft);
   zone=`${trainingFormHtml(parts,draft,lines[0])}${fault}<footer class="tk-foot">${leave}<span class="tk-words" id="trainingTaskWords">${count} af ${parts.length} besvaret</span><span class="tk-space"></span>${connect}<button type="button" class="tk-primary" data-tk-check ${online&&count===parts.length?'':'disabled'}>Tjek svar</button></footer>`;
  }else zone=`<label class="sr-only" for="trainingTaskAnswer">Dit svar på ${esc(task.label)}</label><textarea id="trainingTaskAnswer" class="tk-answer" rows="6" maxlength="20000" enterkeyhint="send" data-no-word-help></textarea>${fault}`
   +`<footer class="tk-foot">${leave}<span class="tk-words" id="trainingTaskWords"></span><span class="tk-space"></span>${connect}<button type="button" class="tk-primary" data-tk-check disabled>Tjek svar</button></footer>`;
 }else if(stage==='waiting'){
  // Only the tutor's mark thinks while the answer is judged: the feedback is not written out first and then folded
  // into its result line and its errors one at a time (see trainingQuietReply).
  const model=active.model||trainingState.catalog?.default_model||'',entry=trainingTaskFormEntry(active);
  // An answer that was pressed stays where it is while it is read: nothing on the page moves.
  if(entry?.parts?.length&&trainingTaskMode(active,task)==='form'){mode='form';zone=`${trainingFormHtml(entry.parts,trainingFormDraft(key),lines[0],{busy:true})}<footer class="tk-foot" aria-live="polite"><button type="button" class="tk-plain" data-tk-stop>Stop</button><span class="tk-space"></span><span class="tk-working">${typeof thinkDots==='function'?thinkDots(model):'<span class="tr-thinking-dot"></span>'}</span><span class="tk-words">Vurderer dit svar</span></footer>`}
  else zone=`${shown}<section class="tk-verdict is-working" aria-live="polite"><header><span class="tk-working">${typeof thinkDots==='function'?thinkDots(model):'<span class="tr-thinking-dot"></span>'}</span><strong>Vurderer dit svar</strong></header></section><footer class="tk-foot"><button type="button" class="tk-plain" data-tk-stop>Stop</button><span class="tk-space"></span><button type="button" class="tk-primary" disabled>Tjek svar</button></footer>`;
 }else if(stage==='verdict'&&trainingFormChecked(reply,trainingTaskFormEntry(active)?.parts)){
  // Checked by the app itself against the key made ahead: the marks stand in the task, and the bar says what is next.
  const parts=trainingTaskFormEntry(active).parts,check=trainingFormChecked(reply,parts),open=trainingFormShown(reply),kind=trainingVerdicts[reply.verdict]?reply.verdict:'none',passed=kind==='correct',right=check.marks.filter(Boolean).length;
  const line=parts.length>1?`${right} af ${parts.length} rigtige`:passed?'Godt klaret.':open?'Se forklaringen ved svaret.':check.parts.some((part,index)=>!check.marks[index]&&part?.hint)?'Brug tippet.':'Prøv en gang til.';
  const next=passed?ahead:open?`<button type="button" class="tk-plain" data-tk-retry>Prøv igen</button><button type="button" class="tk-primary" data-tk-skip><span>${onward?'Næste opgave':'Afslut'}</span>${trainingHubIcon('arrow')}</button>`:`<button type="button" class="tk-plain" data-tk-show>Vis svaret</button><button type="button" class="tk-primary" data-tk-retry>Prøv igen</button>`;
  mode='checked';
  zone=`${trainingFormHtml(parts,trainingFormDraft(key),lines[0],{check,shown:open})}<div class="tk-links"><button type="button" class="tk-link" data-tk-chat>${trainingHubIcon('chat')}<span>Spørg om svaret</span></button>${passed?'':trainingSimilarOffer}</div>`
   +`<footer class="tk-foot is-${kind}"><span class="tk-verdict-mark" aria-hidden="true">${trainingHubIcon(trainingVerdicts[kind].icon)}</span><div class="tk-foot-text" role="status"><strong>${trainingVerdicts[kind].title}</strong><small>${line}</small></div><div class="tk-foot-actions">${next}</div></footer>`;
 }else if(stage==='verdict'){
  const kind=trainingVerdicts[reply.verdict]?reply.verdict:'none',verdict=trainingVerdicts[kind],passed=kind==='correct';
  const text=trainingReplyExercise(reply)?.text??trainingReplyChoices(reply).text,review=trainingReview(reply);
  const errors=trainingWalkErrors(review,answer);
  const card=review?.stage==='review'?trainingReviewHtml({stage:'review',focus:0,strengths:review.strengths,errors:review.errors,text:String(answer?.content||answer?.text||'')}):'';
  // The errors gone through one at a time, in place of the verdict, while the student is at it.
  // Opened by itself on a verdict that is not approved: the result in one line above it, what was good after the errors.
  if(errors.length&&trainingWalkOpen(reply)){
   const strengths=review.strengths||[],step=trainingWalkStep(errors,errors.length-(strengths.length?0:1));
   return {head,boxes,zone:trainingWalkHtml(reply,answer,errors,passed?ahead:'',{kind,text,strengths,task,skip:passed?'':skip,more:passed?'':`<div class="tk-links tk-walk-more">${trainingSimilarOffer}</div>`}),stage:'walk',mode:'error-'+step};
  }
  const walk=errors.length?`<button type="button" class="tk-plain tk-walk-open" data-tk-walk title="Gå fejlene igennem én ad gangen: hvorfor det, du skrev, er forkert, og hvorfor det rigtige er rigtigt">${trainingHubIcon('list')}<span>Gennemgå fejlene</span></button>`:'';
  // Onward only with an approved answer. Without one: make the answer better, or skip the task on purpose.
  const next=passed?`${walk}${ahead}`:`${skip}${walk}<button type="button" class="tk-primary" data-tk-retry>${trainingHubIcon('pencil')}<span>Prøv igen</span></button>`;
  zone=`${shown}<section class="tk-verdict is-${kind}">${passed?'<span class="tk-burst" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></span>':''}<div class="tk-feedback training-message-copy">${trainingMarkup(text)}</div>${card}<div class="tk-links"><button type="button" class="tk-link" data-tk-chat>${trainingHubIcon('chat')}<span>Spørg om feedbacken</span></button>${passed?`<button type="button" class="tk-link" data-tk-retry>${trainingHubIcon('pencil')}<span>Skriv et nyt svar</span></button>`:trainingSimilarOffer}</div></section>`
   +`<footer class="tk-foot is-${kind}${walk?' has-walk':''}"><span class="tk-verdict-mark" aria-hidden="true">${trainingHubIcon(verdict.icon)}</span><div class="tk-foot-text"><strong>${verdict.title}</strong><small>${verdict.line}</small></div>${walk?`<div class="tk-foot-actions">${next}</div>`:next}</footer>`;
 }else zone=`${shown}${fault||'<p class="tk-fault" role="alert">Svaret blev ikke vurderet.</p>'}<footer class="tk-foot"><button type="button" class="tk-plain" data-tk-retry>${trainingHubIcon('pencil')}<span>Ret svaret</span></button>${skip}<span class="tk-space"></span><button type="button" class="tk-primary" data-training-retry ${online?'':'disabled'}>Prøv igen</button></footer>`;
 return {head,boxes,zone,stage,mode};
}
// The set's pictures open large with the keyboard too (a press opens them: trainingTaskClick). The label keeps what
// the picture is (its alt) and says what a press does, as the book's figures do.
function trainingTaskPictures(node){
 for(const image of node.querySelectorAll?.('.tk-picture img')||[]){image.tabIndex=0;image.setAttribute('role','button');image.setAttribute('aria-label',(image.alt?image.alt+' – ':'')+'se billedet i stor størrelse');image.onkeydown=event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();if(typeof showImageViewer==='function')showImageViewer(image)}}}
}
// What scrolls on a task's page: beside the reading text the task has a column of its own, else the whole page scrolls.
function trainingTaskScroller(){const root=trainingState.root;return root?.classList?.contains?.('is-task-wide')&&root.querySelector('#trainingTask .tk-main')||root?.querySelector('#trainingScroll')||null}
// Room for the reading text beside the task (16.12.2026, asked for: a cleaner page). Measured on the part of the window
// Træning has, so the set's own pane, the side menu and the window's size all count.
const TRAINING_TASK_WIDE=900;
// A field as high as what is written in it (22.12.2026: a long answer sprang to its top at every key). To be measured it is
// made low for a moment; meanwhile the page and the field lose where they stood, so both are put back. most: the height from
// which it scrolls inside itself.
function trainingGrow(field,{least=0,most=Infinity,scroller=null}={}){
 if(!field?.style)return;
 const inside=field.scrollTop,page=scroller?.scrollTop;
 field.style.height='auto';field.style.height=Math.min(most,Math.max(least,(field.scrollHeight||0)+2))+'px';
 if(scroller&&scroller.scrollTop!==page)scroller.scrollTop=page;
 if(field.scrollTop!==inside)field.scrollTop=inside;
}
// The line being written stays over the bar at the bottom of the task (it lies over the page): the text up to the caret is
// measured in a copy of the field, and the page goes on only as far as the line is hidden.
function trainingCaretInSight(field,scroller,bar){
 if(!field||!scroller||typeof document==='undefined'||document.activeElement!==field||typeof getComputedStyle!=='function')return;
 const style=getComputedStyle(field),copy=document.createElement('div'),mark=document.createElement('span'),box=field.getBoundingClientRect();
 for(const name of ['fontFamily','fontSize','fontWeight','fontStyle','lineHeight','letterSpacing','paddingTop','paddingRight','paddingBottom','paddingLeft'])copy.style[name]=style[name];
 Object.assign(copy.style,{position:'absolute',visibility:'hidden',top:'0',left:'0',boxSizing:'border-box',width:field.clientWidth+'px',whiteSpace:'pre-wrap',overflowWrap:'break-word'});
 copy.textContent=field.value.slice(0,field.selectionEnd??field.value.length);mark.textContent='|';copy.append(mark);document.body.append(copy);
 const line=mark.getBoundingClientRect().bottom-copy.getBoundingClientRect().top;copy.remove();
 const caret=box.top+field.clientTop+line-field.scrollTop,end=(bar?.getBoundingClientRect?.().top??scroller.getBoundingClientRect().bottom)-10;
 if(caret>end)scroller.scrollTop+=caret-end;
}
function trainingTaskRoom(){
 const scroll=trainingState.root?.querySelector('#trainingScroll');if(!scroll)return;
 trainingState.taskWide=(scroll.clientWidth||0)>=TRAINING_TASK_WIDE;
 if(scroll._taskRoom||typeof ResizeObserver!=='function')return;
 scroll._taskRoom=new ResizeObserver(()=>{if(trainingState.view==='task'&&scroll.isConnected&&scroll.clientWidth&&(scroll.clientWidth>=TRAINING_TASK_WIDE)!==!!trainingState.taskWide)trainingPaintTask()});
 scroll._taskRoom.observe(scroll);
}
function trainingPaintTask(){
 const root=trainingState.root,box=root?.querySelector('#trainingTask'),active=trainingState.active;if(!box)return;
 const on=trainingState.view==='task'&&!!active?.exam_task;box.hidden=!on;
 if(!on){root.classList?.remove?.('is-task-wide','is-task-picture');if(typeof trainingPictureLeave==='function')trainingPictureLeave();return}
 trainingTaskRoom();
 trainingLoadExams();trainingLoadTasks(active.exam_set);
 // A task that looks like one to press in is made ready the first time it is opened (the app keeps the result). One
 // still being made, that nothing asks after now (the student went to another task or left Træning while it was
 // made), is asked after again: it stood at "Gør opgaven klar …" until the app was started again.
 const task=trainingActiveTask(active),form=trainingState.forms.get(trainingTaskKey(active));
 if(task&&trainingTaskClickable(task)&&(!form||form.status==='working'&&!form.asking&&trainingState.formWait!==trainingTaskKey(active)))trainingLoadForm(active,!form&&trainingOnline());
 // The next tasks are made ready while the student is on this one.
 trainingFormsAhead(active.exam_set,active.exam_task);
 // The task and the part under it are two boxes, so the field keeps its text while the rest is drawn again.
 if(!box.firstChild||box._shell!==box.firstChild){box.innerHTML='<div class="tk-bar"></div><div class="tk-body"><div class="tk-side"></div><div class="tk-main"><div class="tk-head"></div><div class="tk-zone"></div></div></div>';box._shell=box.firstChild}
 const head=box.querySelector?.('.tk-head'),zone=box.querySelector?.('.tk-zone');if(!head||!zone)return;
 const html=trainingTaskHtml(active),taskKey=trainingTaskKey(active),key=taskKey+':'+html.stage+':'+(html.mode||'');
 // The bar, the reading text and the task are boxes of their own: the text stays where the student was reading when
 // the next task of the same part opens, and only what has changed is drawn again.
 const bar=html.boxes&&box.querySelector('.tk-bar'),side=html.boxes&&box.querySelector('.tk-side'),split=!!(bar&&side),headHtml=split?html.boxes.card:html.head;
 const put=(node,text)=>{if(node._html===text)return false;node.innerHTML=text;node._html=text;return true};
 if(split){
  root.classList?.toggle?.('is-task-wide',!!trainingState.taskWide&&!!html.boxes.side&&!html.picture);root.classList?.toggle?.('is-task-picture',!!html.picture);
  put(bar,html.boxes.top);side.hidden=!html.boxes.side;
  if(put(side,html.boxes.side))trainingTaskPictures(side);
 }else if(html.stage==='none')root.classList?.remove?.('is-task-wide','is-task-picture');
 if(head._html!==headHtml){
  head.innerHTML=headHtml;head._html=headHtml;
  trainingTaskPictures(head);
 }
 if(html.stage==='verdict'){
  const stood=trainingTaskStage(active),draft=String(trainingState.drafts[taskKey]||'').trim();
  if(draft&&draft===String(stood.answer?.content||'').trim()){delete trainingState.drafts[taskKey];trainingStore('drafts',trainingState.drafts)}
  // An answer that was checked is no longer skipped.
  if(trainingState.skipped[taskKey]){delete trainingState.skipped[taskKey];trainingStore('skipped',trainingState.skipped)}
 }
 if(zone._html!==html.zone||zone._key!==key){
  const grown=zone._key===key&&html.stage==='waiting'&&typeof smoothHTML==='function';
  // A form that is drawn again (a choice was pressed) keeps what stands in its fields and where the page was.
  const scroller=trainingTaskScroller(),kept=scroller?.scrollTop;
  const focused=typeof document!=='undefined'?document.activeElement:null,caret=[focused?.selectionStart,focused?.selectionEnd],focus=focused?.id==='trainingTaskAnswer'?'#trainingTaskAnswer':focused?.dataset?.tkBlank?'[data-tk-blank="'+focused.dataset.tkBlank+'"]':focused?.dataset?.tkText?'[data-tk-text="'+focused.dataset.tkText+'"]':'';
  if(grown)smoothHTML(zone,html.zone);else zone.innerHTML=html.zone;
  const moved=zone._key!==key,other=zone._task!==taskKey,walked=String(zone._key||'').startsWith(taskKey+':walk:');
  zone._html=html.zone;zone._key=key;if(zone.dataset)zone.dataset.stage=html.stage;
  zone._task=taskKey;
  // A new task starts at its top. Where the reading text stands open over it, that is under the text: the student has
  // read it, and went past all of it to every question. The part's first task starts at the text. While the task is
  // still made ready there is too little under the text to get there: it is done again as it comes, until the student
  // scrolls.
  let placed=other;const landing=other||zone._land!=null&&kept===zone._land;
  if(landing&&scroller){
   const text=split&&scroller.id==='trainingScroll'&&!html.boxes.first&&side.querySelector?.('.tk-reading[open]'),main=text&&box.querySelector('.tk-main');
   if(other||main)scroller.scrollTop=0;
   if(main){scroller.scrollTop=main.getBoundingClientRect().top-scroller.getBoundingClientRect().top-12;placed=true}
   zone._land=main&&html.mode!=='form'&&html.mode!=='checked'?scroller.scrollTop:null;
  }else zone._land=null;
  // The walk starts at its result line. From one error to the next the answer stays where it is: the page only goes as
  // far as the corrected word and its why need to be in sight, over the bar at the foot.
  if(!placed&&html.stage==='walk'){
   const scroll=trainingTaskScroller();
   // Only the task's own scroll moves: scrollIntoView also moved the shell around it (the set beside the task). The
   // result line above the walk is in sight with it.
   const walk=zone.querySelector?.('.tk-walk-verdict')||zone.querySelector?.('.tk-walk');
   if(scroll&&walked){
    scroll.scrollTop=kept;
    const word=zone.querySelector?.('.tk-marked-fix.is-now'),why=zone.querySelector?.('.tk-marked-why')||zone.querySelector?.('.tk-walk-good');
    if(moved&&why){
     const view=scroll.getBoundingClientRect(),foot=zone.querySelector('.tk-foot')?.offsetHeight||0,low=why.getBoundingClientRect().bottom-(view.bottom-foot-16),high=(word||why).getBoundingClientRect().top-view.top-16;
     if(low>0||high<0)scroll.scrollTop+=high<0?high:Math.min(low,high);
    }
    if(focused?.classList?.contains?.('tk-marked-fix'))word?.focus?.({preventScroll:true});
   }else if(scroll&&walk&&moved){scroll.scrollTop+=walk.getBoundingClientRect().top-scroll.getBoundingClientRect().top}
  }
  // What was pressed stays in sight: a form that is drawn again, or marked, is where it was (WebKit moves the page when
  // what it showed is replaced).
  else if(!placed&&(html.mode==='form'||html.mode==='checked')){if(scroller&&scroller.scrollTop!==kept)scroller.scrollTop=kept}
  else if(!placed&&moved&&['waiting','verdict','fault'].includes(html.stage))(zone.querySelector?.('.tk-verdict,.tk-fault')||zone).scrollIntoView?.({block:'nearest',behavior:'smooth'});
  // The field being written in is a new one now: the student goes on writing in it, at the same place. Another task
  // has a field of its own, and begins at its top (trainingTaskFocus).
  const onward=()=>{const field=!other&&focus&&zone.querySelector?.(focus);if(field){field.focus?.({preventScroll:true});if(Number.isInteger(caret[0]))field.setSelectionRange?.(...caret)}};
  if(html.stage==='answer'&&html.mode==='text'){const field=zone.querySelector?.('#trainingTaskAnswer');if(field){field.value=String(trainingState.drafts[taskKey]||'');onward();trainingTaskSync()}}
  if(html.stage==='answer'&&html.mode==='form'){
   const draft=trainingFormDraft(taskKey);
   for(const field of zone.querySelectorAll?.('[data-tk-blank]')||[]){const [part,...rest]=field.dataset.tkBlank.split(':');field.value=String(draft.blanks[part]?.[rest.join(':')]||'');field.style.width=Math.max(7,Math.min(26,field.value.length+4))+'ch'}
   for(const field of zone.querySelectorAll?.('[data-tk-text]')||[])field.value=String(draft.text[field.dataset.tkText]||'');
   onward();
  }
 }
 if(html.stage==='answer'&&html.mode==='text'){const check=zone.querySelector?.('[data-tk-check]');if(check)check.disabled=!trainingOnline()||!String(trainingState.drafts[taskKey]||'').trim()}
 if(html.stage==='walk')trainingWalkLoad();
 if(html.picture)trainingPicturePaint(html.picture);else if(typeof trainingPictureLeave==='function')trainingPictureLeave();
}
// The count of words and the check button follow what stands in the field.
function trainingTaskSync(){
 const root=trainingState.root,field=root?.querySelector('#trainingTaskAnswer');if(!field)return;
 const text=String(field.value||''),words=root.querySelector('#trainingTaskWords'),check=root.querySelector('[data-tk-check]');
 if(words)words.textContent=text.trim()?trainingWordCount(text):'';
 if(check)check.disabled=!trainingOnline()||!text.trim();
 const scroller=trainingTaskScroller();trainingGrow(field,{least:150,scroller});trainingCaretInSight(field,scroller,root.querySelector('#trainingTask .tk-foot'));
}
// What is written in a form's fields is kept as it is written; the count and the check button follow.
function trainingFormSync(){
 const root=trainingState.root,entry=trainingTaskFormEntry();if(!entry?.parts?.length)return;
 const draft=trainingFormDraft(),count=trainingFormCount(entry.parts,draft),words=root?.querySelector('#trainingTaskWords'),check=root?.querySelector('[data-tk-check]');
 if(words)words.textContent=count+' af '+entry.parts.length+' besvaret';
 if(check)check.disabled=!trainingOnline()||count!==entry.parts.length;
 // The words of a bank follow what is written, letter by letter (22.12.2026: a word pressed in and written over stayed grey).
 const owners=new Map();
 for(const chip of root?.querySelectorAll?.('[data-tk-word]')||[]){
  const [index,choice]=chip.dataset.tkWord.split(':').map(Number),part=entry.parts[index];if(part?.kind!=='fill')continue;
  if(!owners.has(index))owners.set(index,trainingFormOwners(part,draft,index));
  chip.classList.toggle('is-used',!!owners.get(index)[choice]);
 }
}
function trainingTaskInput(event){
 const target=event.target;
 if(target?.dataset?.tkBlank){const [part,...rest]=target.dataset.tkBlank.split(':'),draft=trainingFormDraft();draft.blanks[part]={...(draft.blanks[part]||{}),[rest.join(':')]:String(target.value||'')};if(target.style)target.style.width=Math.max(7,Math.min(26,String(target.value||'').length+4))+'ch';trainingFormSave();trainingFormSync();return true}
 if(target?.dataset?.tkText){
  const draft=trainingFormDraft(),index=Number(target.dataset.tkText),parts=trainingTaskFormEntry()?.parts;
  draft.text[index]=String(target.value||'');trainingFormSave();trainingFormSync();
  if(trainingFormWriteChoice(parts?.[index])){
   const rows=trainingState.root?.querySelectorAll?.('#trainingTask .tk-form>.tk-part')||[];
   rows.forEach((row,position)=>{
    const question=row.querySelector('.tk-part-head p');
    if(question&&trainingFormWriteChoice(parts[position]))question.innerHTML=trainingFormPromptHtml(parts,draft,position);
   });
  }
  return true;
 }
 if(target?.id!=='trainingTaskAnswer')return false;
 trainingState.drafts[trainingTaskKey()]=String(target.value||'');trainingStore('drafts',trainingState.drafts);if(typeof trainingPicturePlain==='function')trainingPicturePlain();trainingTaskSync();return true;
}
// "Tjek svar": the answer goes to the tutor as the student's message in the task's session.
async function trainingTaskCheck(){
 const active=trainingState.active;if(!active?.exam_task||trainingState.view!=='task')return;
 const task=trainingActiveTask(active),mode=task?trainingTaskMode(active,task):'text',entry=trainingTaskFormEntry(active);
 let text='',answer=null;
 if(mode==='form'){const draft=trainingFormDraft(trainingTaskKey(active));if(trainingFormCount(entry.parts,draft)!==entry.parts.length)return;text=trainingFormAnswer(entry.parts,draft);answer={kind:'form',values:trainingFormValues(entry.parts,draft)}}
 else if(mode==='text')text=String(trainingState.drafts[trainingTaskKey(active)]||'').trim();
 if(!text)return;
 if(!trainingOnline()){toast('Forbind AI for at få dit svar vurderet.');return}
 const key=trainingTaskKey(active),again=trainingState.taskRetry===key;if(!trainingModelMissing(active))trainingState.taskRetry='';
 await trainingSend(text,answer);
 // It did not get through: the new answer stays open with the reason under it, not the verdict on the one before it.
 const now=trainingState.active;
 if(again&&!trainingState.taskRetry&&now&&trainingTaskKey(now)===key&&!now.busy&&trainingState.clientErrors.has(now.id)){trainingState.taskRetry=key;trainingPaintTask()}
}
// Trying again after the app's own check: what was right stays pressed, what was wrong is empty again.
function trainingFormRetry(active,key){
 const parts=trainingTaskFormEntry(active)?.parts,check=trainingFormChecked(trainingTaskStage(active).reply,parts);if(!check)return;
 const draft=trainingFormDraft(key),now=trainingFormValues(parts,draft);draft.held=null;
 parts.forEach((part,index)=>{
  const rows=check.detail?.[index]||[],value=check.values[index];
  // A part the student has worked in since that answer stands: the task was left before the new answer was sent.
  if([now[index]].flat().some(item=>item!==undefined&&item!=='')&&JSON.stringify(now[index])!==JSON.stringify(value))return;
  if(part.kind==='choice'){if(check.marks[index])Number.isInteger(value)?draft.pick[index]=value:draft.text[index]=value;else{delete draft.pick[index];delete draft.text[index]}}
  else if(part.kind==='match')draft.pairs[index]=Object.fromEntries((Array.isArray(value)?value:[]).map((to,position)=>[position,to]).filter(([position])=>rows[position]));
  else if(part.kind==='fill')draft.blanks[index]=Object.fromEntries(trainingFormBlanks(part).map((name,at)=>[name,value?.[at]??'']).filter((item,at)=>rows[at]));
 });
 trainingFormSave();
}
// Passing a task by without an approved answer is the student's own choice, and the set's page says so.
function trainingTaskSkip(){
 const active=trainingState.active,set=active?.exam_set;if(!set||!active.exam_task)return;
 const tasks=trainingTaskList(set),states=trainingTaskStates(set),position=tasks.findIndex(task=>task.id===active.exam_task),key=trainingTaskKey(active);
 if(states[position]!=='correct'){trainingState.skipped[key]=true;trainingStore('skipped',trainingState.skipped)}
 trainingState.taskRetry='';
 const onward=tasks.slice(position+1).find((task,index)=>states[position+1+index]!=='correct');
 if(onward)trainingOpenTask(set,onward.id);else if(trainingProjectSet(set))trainingOpenProject(set);else trainingGoHome();
}
// Where an answer was not approved (the verdict, and the last step of the errors gone through): the same press, said as
// what it is for there. That is where the student finds out that this kind of task is hard.
const trainingSimilarOffer=`<button type="button" class="tk-link" data-tk-similar title="Åbner nye opgaver af samme slags som denne, så du kan øve formen">${trainingHubIcon('copy')}<span>Øv denne slags</span></button>`;
// Back from "Lignende opgaver" to the task they were made from (its answer and draft stand as they were left). The
// set and its tasks may not be fetched yet (the app was just started): the task opens when they are, the set's page
// if the task is no longer in it. Given up when the student has gone elsewhere meanwhile.
function trainingOpenTaskWhenReady(setId,taskId,tries=0,token=null){
 if(!setId||!taskId)return;
 if(!token)token=trainingState.pendingTask={set:setId,task:taskId};
 if(trainingState.pendingTask!==token)return;
 trainingLoadExams();trainingLoadTasks(setId);
 const entry=trainingState.tasks.get(setId),set=trainingProjectSet(setId)||trainingHubFindSet(setId);
 if(set&&entry&&entry!=='wait'){
  trainingState.pendingTask=null;
  if(entry.list?.some(task=>task.id===taskId))trainingOpenTask(setId,taskId);else trainingOpenProject(setId);
  return;
 }
 // The set's tasks came back empty and the set is in no list: it has been deleted since (an own set photographed anew).
 const gone=!set&&entry&&entry!=='wait'&&!entry.list?.length&&!!trainingState.examData&&tries>=8;
 if(tries<60&&!gone)setTimeout(()=>trainingOpenTaskWhenReady(setId,taskId,tries+1,token),250);
 else{trainingState.pendingTask=null;toast(gone?'Sættet med opgaven findes ikke længere.':'Opgaven kunne ikke åbnes. Find den under sættet.')}
}
// Left and right arrow on a task's page go to the task before and after it in the set (9.12.2026), as a press on the
// bar's pieces does. Never while something is written or chosen in (a field, a menu, the large picture).
function trainingTaskArrow(event){
 if(typeof page==='undefined'||page!=='training'||trainingState.view!=='task'||!trainingState.root?.isConnected)return false;
 if(event.key!=='ArrowLeft'&&event.key!=='ArrowRight'||event.altKey||event.ctrlKey||event.metaKey||event.shiftKey||event.defaultPrevented)return false;
 const target=event.target,tag=String(target?.tagName||'').toLowerCase();
 if(['input','textarea','select'].includes(tag)||target?.isContentEditable||trainingState.menu||trainingState.opening)return false;
 if(document.querySelector?.('dialog[open]')||trainingOwnView?.key)return false;
 const active=trainingState.active,tasks=trainingTaskList(active?.exam_set),at=tasks.findIndex(task=>task.id===active?.exam_task),to=tasks[at+(event.key==='ArrowRight'?1:-1)];
 if(at<0||!to)return false;
 event.preventDefault?.();trainingOpenTask(active.exam_set,to.id);return true;
}
document.addEventListener('keydown',trainingTaskArrow);
// "Lav lignende opgaver" on a task: a conversation of its own with new tasks of the same kind as this one (the app
// keeps the task with the conversation: session.similar). The task itself and its answer stay as they are.
function trainingStartSimilar(active=trainingState.active,taskId=''){
 const setId=active?.exam_set||trainingState.project,task=taskId?trainingTaskList(setId).find(item=>item.id===taskId):trainingActiveTask(active);if(!task||!setId)return;
 if(!trainingOnline()){toast('Forbind AI for at få lignende opgaver.');return}
 trainingState.taskRetry='';trainingState.walk=null;
 const subject=active?.exam_set===setId&&active.subject||(trainingProjectSet(setId)||trainingHubFindSet(setId))?.subject||active?.subject||'',kind=trainingTaskKind(setId,task.id);
 trainingStart({subject,mode:'practice',message:'Lav nye opgaver af samme slags som '+trainingTaskSpoken(task,task.group)+(kind?' ('+kind+')':'')+'. Giv mig én ad gangen.',similar:{set:setId,task:task.id,label:String(task.label||''),...(kind?{kind}:{})}});
}
function trainingTaskClick(find){
 const active=trainingState.active,pair=node=>node.split(':').map(Number);
 if(find('[data-tk-similar]')){trainingCloseMenu();trainingStartSimilar(active);return true}
 // "Opgaven, som den står i sættet" (the Værktøjer menu, and the cross on the shown wording itself).
 if(find('[data-tk-original]')){trainingCloseMenu();(trainingState.originalOpen||=new Map()).set(trainingTaskKey(active),!trainingTaskOriginalOpen(active));trainingPaintTask();return true}
 const kindPractice=find('[data-tk-kind-practice]');if(kindPractice){trainingStartSimilar(active,kindPractice.dataset.tkKindPractice);return true}
 // The set's kinds stay open or folded as the student leaves them (the page is drawn again whenever a state changes).
 const kindsRow=find('.tk-kinds>summary');if(kindsRow){const box=kindsRow.parentElement;if(box?.dataset?.tkKinds)(trainingState.kindsOpen||=new Map()).set(box.dataset.tkKinds,!box.open);return true}
 // The reading text stays open or folded as the student leaves it, for the rest of the part (see trainingTaskHtml). The
 // press itself opens or folds it (nothing is prevented), so the state to keep is the one it is going to.
 const read=find('.tk-reading>summary');if(read){
  const box=read.parentElement;if(box?.dataset?.tkRead)(trainingState.readOpen||=new Map()).set(box.dataset.tkRead,!box.open);
  // Folded from its row stuck at the top deep in a long text, the screen would land far below the task (the text above
  // is gone): it goes back to the task's title, with the folded row and the question under it.
  const scroll=box?.open&&box.getBoundingClientRect?.().top<read.getBoundingClientRect?.().top-1&&box.closest?.('#trainingScroll');
  if(scroll)setTimeout(()=>{const card=scroll.querySelector('#trainingTask .tk-card');if(card)scroll.scrollTop+=card.getBoundingClientRect().top-scroll.getBoundingClientRect().top-12},0);
  return true;
 }
 // A picture of the set opens large in the app's own viewer, as a picture in a book's chapter does (8.12.2026).
 const picture=find('.tk-picture img');if(picture){if(typeof showImageViewer==='function')showImageViewer(picture);return true}
 const figures=find('[data-tk-figures-again]');if(figures){figures.disabled=true;trainingFiguresAgain(figures.dataset.tkFiguresAgain);return true}
 const open=find('[data-tk-open]');if(open){const set=active?.exam_set||trainingState.project;if(set)trainingOpenTask(set,open.dataset.tkOpen);return true}
 if(find('[data-tk-close]')){const set=active?.exam_set||trainingState.project;trainingState.taskRetry='';if(set&&trainingProjectSet(set))trainingOpenProject(set);else trainingGoHome();return true}
 if(find('[data-tk-check]')){trainingTaskCheck();return true}
 if(find('[data-tk-picture-save]')){trainingPictureSave();return true}
 if(find('[data-tk-skip]')){trainingTaskSkip();return true}
 if(find('[data-tk-stop]')){trainingCancel();return true}
 if(find('[data-tk-as-text]')){trainingState.formText.add(trainingTaskKey(active));trainingPaintTask();trainingTaskFocus();return true}
 // In a form: a choice, a pair, a move, a word for a blank.
 const pick=find('[data-tk-pick]');if(pick){const [part,choice]=pair(pick.dataset.tkPick),draft=trainingFormDraft();draft.pick[part]=draft.pick[part]===choice?null:choice;trainingFormSave();trainingPaintTask();return true}
 const left=find('[data-tk-left]');
 if(left){const [part,position]=pair(left.dataset.tkLeft),draft=trainingFormDraft(),pairs={...(draft.pairs[part]||{})};if(Number.isInteger(pairs[position])){delete pairs[position];draft.pairs[part]=pairs;draft.held=null}else draft.held=draft.held?.part===part&&draft.held.left===position?null:{part,left:position};trainingFormSave();trainingPaintTask();return true}
 const right=find('[data-tk-right]');
 if(right){const [part,position]=pair(right.dataset.tkRight),draft=trainingFormDraft(),entry=trainingTaskFormEntry(),pairs={...(draft.pairs[part]||{})};
  // Without a held point, the next one without a partner takes it.
  const from=draft.held?.part===part?draft.held.left:(entry?.parts?.[part]?.left||[]).findIndex((text,index)=>!Number.isInteger(pairs[index]));
  if(from>=0){for(const [key,value] of Object.entries(pairs))if(value===position)delete pairs[key];pairs[from]=position;draft.pairs[part]=pairs;draft.held=null;trainingFormSave();trainingPaintTask()}
  return true}
 const move=find('[data-tk-move]');
 if(move){const [part,place,step]=pair(move.dataset.tkMove),draft=trainingFormDraft(),entry=trainingTaskFormEntry(),order=[...trainingFormOrder(entry.parts[part],draft,part)],to=place+step;if(to>=0&&to<order.length){[order[place],order[to]]=[order[to],order[place]];draft.order[part]=order;trainingFormSave();trainingPaintTask()}return true}
 const word=find('[data-tk-word]');
 if(word){const [part,choice]=pair(word.dataset.tkWord),draft=trainingFormDraft(),entry=trainingTaskFormEntry(),item=entry?.parts?.[part];if(!item)return true;
  const blanks={...(draft.blanks[part]||{})},text=item.right[choice],taken=trainingFormOwners(item,draft,part)[choice];
  // A word that already stands in a blank is taken out again; else it goes in the first empty blank. One the student has
  // bent is the student's own writing: it stays, and the cursor goes to it.
  if(taken&&String(blanks[taken]).trim().toLowerCase()!==text.trim().toLowerCase()){trainingState.root?.querySelector?.(`[data-tk-blank="${part}:${taken}"]`)?.focus?.();return true}
  if(taken)delete blanks[taken];else{const empty=trainingFormBlanks(item).find(key=>!String(blanks[key]||'').trim());if(empty)blanks[empty]=text}
  draft.blanks[part]=blanks;trainingFormSave();trainingPaintTask();return true}
 if(find('[data-tk-walk]')){trainingWalkStart();return true}
 const walkStep=find('[data-tk-walk-step]');if(walkStep){trainingWalkGo(Number(walkStep.dataset.tkWalkStep));return true}
 // The whole feedback, and it stays so for this reply (the walk opens by itself only once).
 if(find('[data-tk-walk-close]')){const id=trainingState.walk?.reply;if(id)(trainingState.walkShut||=new Set()).add(id);trainingState.walk=null;trainingPaintTask();return true}
 if(find('[data-tk-walk-again]')){trainingWalkLoad(undefined,true);return true}
 if(find('[data-tk-retry]')){
  // The earlier answer is put back in the field, to be made better. (A form still holds what was pressed.) The walk
  // stays where it was: "Fortryd" goes back to it, and a new verdict has a walk of its own.
  const key=trainingTaskKey(active),answer=trainingTaskStage(active).answer,task=trainingActiveTask(active);
  if(task&&trainingTaskMode(active,task)==='text'&&!String(trainingState.drafts[key]||'').trim()&&answer){trainingState.drafts[key]=String(answer.content||answer.text||'');trainingStore('drafts',trainingState.drafts)}
  trainingFormRetry(active,key);
  trainingState.clientErrors.delete(active.id||trainingDraftKey(active));trainingState.taskRetry=key;trainingPaintTask();trainingTaskFocus();return true;
 }
 if(find('[data-tk-cancel-retry]')){trainingState.taskRetry='';trainingPaintTask();return true}
 if(find('[data-tk-show]')){const reply=trainingTaskStage(active).reply;if(reply)(trainingState.formShown||=new Set()).add(String(reply.id||''));trainingPaintTask();return true}
 if(find('[data-tk-chat]')){if(active?.id){trainingState.taskChat=true;trainingSetView('chat')}return true}
 if(find('[data-tk-back]')){trainingState.taskChat=false;trainingSetView('task');return true}
 return false;
}

// Words in an exercise of a language subject can be pointed at: the word's Danish meaning, its base form and a short
// note on its form, from the explanations the translator makes beforehand (trainingPrepareWords). The same sentence's
// explanations are used, so a card asking the task again shows them at once. Explanations of words not made yet are
// asked for only when the pointer rests on a word, never when it merely crosses the card.
function trainingHoverWords(message){
 const language=trainingLanguage(trainingState.active?.subject);if(!language||message?.role!=='assistant')return null;
 const lines=trainingTaskLines(message,language);if(!lines.length)return null;
 const found=trainingSentenceWords(lines,language),words=new Set([...found.fresh,...found.small].map(word=>word.toLowerCase()));
 return words.size?words:null;
}
// The text of an exercise card in a language subject: its own sentences in the language can be pointed at word by word,
// like the exercise's (5.12.2026: a choice question's sentence, «El mercado ___ visitamos …», stood in the text with no
// words to point at). Only those sentences: the Danish instruction around them keeps its words plain, also a word the
// two languages share ("de"). A text with Markdown, a list, a heading or a quote is written as before.
function trainingCopyHtml(text,message){
 const words=trainingHoverWords(message),language=trainingLanguage(trainingState.active?.subject);
 if(!words||!language)return trainingMarkup(text);
 const marked=lines=>lines.some(line=>!trainingPlainItem(line)||/^\s*(?:>|#{1,4}\s|[-*]\s|\d+[.)]\s)/.test(line));
 const plain=lines=>lines.map(line=>line.replace(/\s+/g,' ').trim()).filter(Boolean).map(line=>{
  let html='',at=0;
  for(const sentence of trainingSolvedSentences(line,language)){
   const start=sentence?line.indexOf(sentence,at):-1;if(start<0)continue;
   html+=esc(line.slice(at,start))+trainingHoverText(sentence,words);at=start+sentence.length;
  }
  return '<p>'+html+esc(line.slice(at))+'</p>';
 }).join('');
 const all=withoutSourceCodes(String(text||'')).split('\n');
 if(!marked(all))return plain(all);
 // Paragraph by paragraph (8.12.2026): one line with Markdown («**Fejl 2:** Spansk har to verber …») made the whole card
 // plain, also the sentence to work on under it («El baloncesto ___ un deporte muy popular.»), which then had no words
 // to point at. A paragraph without Markdown is written word by word; the paragraphs with Markdown in a row stay
 // together and are written as before (a list over a blank line stays one list).
 const out=[];let run=[];
 const flush=()=>{if(run.length){out.push(trainingMarkup(run.join('\n\n')));run=[]}};
 for(const block of String(text||'').split(/\n[ \t]*\n/)){
  const lines=withoutSourceCodes(block).split('\n');
  if(!lines.some(line=>line.trim()))continue;
  if(marked(lines))run.push(block);else{flush();out.push(plain(lines))}
 }
 flush();return out.join('');
}
// An item without Markdown is written word by word; one with Markdown keeps its formatting and has no words to point at.
// A blank (___) is no Markdown (3.12.2026: the sentences of a pairing task with a blank in them had no words to point at).
function trainingPlainItem(text){return !/[*_`[\]<>#|\\]/.test(String(text||'').replace(/_{2,}/g,''))}
function trainingHoverText(text,words){
 if(!words)return esc(text);
 return trainingSentenceTokens(String(text||'')).map(token=>trainingIsWord(token)&&words.has(token.toLowerCase())?`<span class="tr-hover-word" data-training-hover-word="${esc(token)}">${esc(token)}</span>`:esc(token)).join('');
}
// Words to point at on the task screen (8.12.2026): the reading text and the task's own wording in a language subject
// can be pointed at word by word, as an exercise in the chat can. Each paragraph (a heading, an item, a caption) is its
// own lines to explain a word in, its sentences. A paragraph in the language has all its words to point at; one in
// Danish only its sentences in the language (a Danish instruction with the sentence to work on). The set's framed note
// is Danish and stays plain, and a glossary's words already stand with their meaning. In a task's wording (cells) the
// cells of its tables are paragraphs too: question 7's statements stand in a table.
function trainingDocHoverLines(text,language){
 const flat=String(text||'').replace(/\s+/g,' ').trim();if(!flat||!language)return [];
 if(trainingSolvedForeign(flat,language))return flat.split(/(?<=[.!?…]["»”)]?)\s+(?=["«“¿¡(]?\p{Lu})/u).filter(Boolean);
 return trainingSolvedSentences(flat,language).map(line=>line.replace(/\s+/g,' ')).filter(Boolean);
}
// Where each line stands in the paragraph's text (its whitespace as written), or null.
function trainingDocHoverRanges(text,lines){
 let from=0;
 return lines.map(line=>{
  const found=new RegExp(line.split(' ').map(word=>word.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('\\s+'),'u').exec(text.slice(from));
  if(!found)return null;const range=[from+found.index,from+found.index+found[0].length];from=range[1];return range;
 });
}
const trainingDocHoverMade=new Map();
function trainingDocHoverHtml(html,language,cells=false){
 if(!language||!html)return html;
 const cacheKey=language.lang+(cells?'\u0001':'\u0000')+html;if(trainingDocHoverMade.has(cacheKey))return trainingDocHoverMade.get(cacheKey);
 const decode=text=>text.replace(/&(?:amp|lt|gt|quot|#39|nbsp|#(\d+));/g,(entity,code)=>code?String.fromCodePoint(+code):{'&amp;':'&','&lt;':'<','&gt;':'>','&quot;':'"','&#39;':"'",'&nbsp;':' '}[entity]);
 const block=(open,inner,close)=>{
  if(inner.includes('data-training-hover-word'))return open+inner+close;
  const parts=inner.split(/(<[^>]*>)/),text=parts.map((part,index)=>index%2?'':decode(part)).join('');
  const lines=trainingDocHoverLines(text,language),ranges=trainingDocHoverRanges(text,lines).filter(Boolean);
  if(!ranges.length)return open+inner+close;
  let at=0,out='';
  parts.forEach((part,index)=>{
   if(index%2){out+=part;return}
   for(const token of trainingSentenceTokens(decode(part))){
    const inside=trainingIsWord(token)&&ranges.some(([start,end])=>at>=start&&at+token.length<=end);
    out+=inside?`<span class="tr-hover-word" data-training-hover-word="${esc(token)}">${esc(token)}</span>`:esc(token);at+=token.length;
   }
  });
  return open.replace(/^<(\w+)/,'<$1 data-tk-hover')+out+close;
 };
 const made=html.split(/(<div class="tk-doc-note">[\s\S]*?<\/div>)/).map((part,index)=>index%2?part:part.replace(cells?/(<(p|h3|li|figcaption|td)(?:\s[^>]*)?>)([\s\S]*?)(<\/\2>)/g:/(<(p|h3|li|figcaption)(?:\s[^>]*)?>)([\s\S]*?)(<\/\2>)/g,(all,open,name,inner,close)=>block(open,inner,close))).join('');
 trainingDocHoverMade.set(cacheKey,made);trainingTrim(trainingDocHoverMade,60);
 return made;
}
// The line of a paragraph a pointed word stands in, by where it stands in the paragraph's text.
function trainingDocHoverAt(block,element,lines){
 let offset=0;const walker=document.createTreeWalker(block,NodeFilter.SHOW_TEXT);
 for(let node=walker.nextNode();node;node=walker.nextNode()){if(element.contains(node))break;offset+=node.data.length}
 return trainingDocHoverRanges(block.textContent,lines).findIndex(range=>range&&offset>=range[0]&&offset<range[1]);
}
const trainingHover={element:null,word:'',lines:null,at:-1,show:0,hide:0,tip:null};
// The sentence whose explanations a pointed word uses: the task the student works on when the word stands in it (a card
// asking the same task again among them), else the card's own lines.
function trainingHoverLinesFor(element,word,language){
 const block=element.closest?.('[data-tk-hover]');if(block){const lines=trainingDocHoverLines(block.textContent,language);return lines.length?lines:null}
 const id=element.closest?.('[data-training-exercise]')?.dataset.trainingExercise??element.closest?.('[data-training-option-message]')?.dataset.trainingOptionMessage??element.closest?.('[data-training-words-message]')?.dataset.trainingWordsMessage,message=trainingState.active?.messages?.find(item=>String(item.id||'')===id);
 const has=lines=>{const found=trainingSentenceWords(lines,language);return [...found.fresh,...found.small].some(item=>item.toLowerCase()===word.toLowerCase())};
 const current=trainingCurrentLines();if(current.length&&has(current))return current;
 const own=message?trainingTaskLines(message,language):[];return own.length&&has(own)?own:null;
}
// The number of the line a pointed word stands in: the only line with the word, else the line whose text stands around
// the word on the page ("listos" in two sentences of one exercise, 6.12.2026), else the first line with the word.
function trainingHoverLine(element,lines,word){
 const block=element?.closest?.('[data-tk-hover]');if(block){const at=trainingDocHoverAt(block,element,lines);if(at>=0)return at}
 const has=line=>trainingSentenceTokens(line).some(token=>token.toLowerCase()===word.toLowerCase()),held=lines.map((line,index)=>has(line)?index:-1).filter(index=>index>=0);
 if(held.length<2)return held.length?held[0]:-1;
 const flat=text=>String(text||'').replace(/\s+/g,' ').trim(),parts=index=>lines[index].split(/_{2,}/).map(flat).filter(Boolean);
 for(let node=element?.parentElement,depth=0;node&&depth<4;node=node.parentElement,depth++){
  if(node.matches?.('[data-training-exercise],.training-assistant-content'))break;
  const text=flat(node.textContent),found=held.filter(index=>parts(index).every(part=>text.includes(part)));
  if(found.length)return found[0];
 }
 return held[0];
}
function trainingHoverTipHtml(lines,word,language,at=-1){
 const entry=trainingTranslateState().explained.get(trainingWordKey(lines,word,at));
 if(entry?.status==='error'||entry?.status==='missing')return `<p class="tr-word-none">${esc(entry.status==='missing'?'Der kom ingen forklaring på dette ord.':entry.error||'Kunne ikke forklare ordet.')}</p>`;
 return trainingWordTipHtml(lines,word,language,at);
}
function trainingHoverPlace(){
 const {tip,element}=trainingHover;if(!tip||!element?.isConnected){trainingHoverHide(true);return}
 const rect=element.getBoundingClientRect(),width=tip.offsetWidth,height=tip.offsetHeight,room=innerHeight-rect.bottom;
 tip.style.left=Math.round(Math.max(8,Math.min(rect.left,innerWidth-width-8)))+'px';
 tip.style.top=Math.round(room<height+16&&rect.top>height+16?rect.top-height-6:rect.bottom+6)+'px';
}
function trainingHoverShow(element){
 const language=trainingLanguage(trainingState.active?.subject),word=element.dataset.trainingHoverWord||'';if(!language||!word)return;
 const lines=trainingHoverLinesFor(element,word,language);if(!lines)return;
 // Resting on a word asks once for every word of its sentence not explained yet (the small words with it), before
 // the lines still waiting.
 const at=trainingHoverLine(element,lines,word);
 if(trainingOnline()){const found=trainingSentenceWords(lines,language);trainingQueueWords(lines,[...found.fresh,...found.small],{at,front:true})}
 let tip=trainingHover.tip;
 if(!tip){tip=trainingHover.tip=document.createElement('div');tip.className='tr-word-tip tr-hover-tip';tip.setAttribute('role','tooltip');document.body.append(tip)}
 // The tip lives outside Træning's own box, so it takes the colours of the page it stands on.
 const shell=element.closest('.training-shell');if(shell){const style=getComputedStyle(shell);for(const name of ['--t-ink','--t-surface'])tip.style.setProperty(name,style.getPropertyValue(name))}
 trainingHover.element?.classList.remove('is-open');element.classList.add('is-open');
 Object.assign(trainingHover,{element,word,lines,at});tip.innerHTML=trainingHoverTipHtml(lines,word,language,at);tip.hidden=false;trainingHoverPlace();
}
function trainingHoverHide(now=false){
 clearTimeout(trainingHover.show);clearTimeout(trainingHover.hide);
 const done=()=>{trainingHover.element?.classList.remove('is-open');trainingHover.element=null;if(trainingHover.tip)trainingHover.tip.hidden=true};
 if(now)done();else trainingHover.hide=setTimeout(done,90);
}
function trainingHoverRefresh(){
 const {tip,element,word,lines,at}=trainingHover,language=trainingLanguage(trainingState.active?.subject);
 if(!tip||tip.hidden||!element||!language)return;
 const html=trainingHoverTipHtml(lines,word,language,at);if(tip.innerHTML!==html)tip.innerHTML=html;trainingHoverPlace();
}
// While text is being marked, or stands marked, the tip stays away: the marking has its own help (word-help.js).
function trainingHoverMarking(event){try{return !!event?.buttons||!getSelection().isCollapsed}catch{return false}}
document.addEventListener('pointerover',event=>{
 const element=event.target.closest?.('[data-training-hover-word]');if(!element||trainingHoverMarking(event))return;
 clearTimeout(trainingHover.hide);if(element===trainingHover.element&&!trainingHover.tip?.hidden)return;
 clearTimeout(trainingHover.show);trainingHover.show=setTimeout(()=>{if(element.isConnected&&element.matches(':hover')&&!trainingHoverMarking())trainingHoverShow(element)},trainingHover.tip&&!trainingHover.tip.hidden?40:140);
});
document.addEventListener('pointerout',event=>{
 const element=event.target.closest?.('[data-training-hover-word]');if(!element||element.contains(event.relatedTarget))return;
 clearTimeout(trainingHover.show);if(trainingHover.element)trainingHoverHide();
});
// Scrolling, typing or pressing puts the tip away; it never stands over the field being written in.
for(const type of ['scroll','keydown','pointerdown'])document.addEventListener(type,()=>{if(trainingHover.element)trainingHoverHide(true)},{capture:true,passive:true});

// "Rigtigt" on a card answered right can be pressed (3.12.2026): under it stands why the answer is right, made by the
// conversation's own model from the exercise as the student solved it. In every subject, for every kind of exercise.
// What is asked with is kept from the card as it was painted (the answer pressed in is known only there), and the
// explanation is kept with it, so it is asked for once.
const trainingWhys=new Map();
function trainingWhyAsked(message,exercise,choices){
 const messages=trainingState.active?.messages||[],at=messages.findIndex(item=>String(item.id||'')===String(message.id||'')),next=at>=0?messages[at+1]:null;
 const tidy=line=>trainingSolvedPlain(line).slice(0,380),said=next?.role==='user'?tidy(next.content||next.text||''):'';
 let lines=[],answered=false;
 if(exercise?.kind==='fill'){const filled=trainingSolvedFill(message,exercise,value=>'['+value+']');answered=!!filled;lines=filled||exercise.left.map(tidy)}
 else if(exercise?.kind==='order'){const line=trainingSolvedOrder(message,exercise);answered=!!line;lines=line?[line]:[exercise.left.map(tidy).join(' / ')]}
 else if(exercise?.kind==='match'){
  const pairs=message.exerciseState?.answered?.values;answered=Array.isArray(pairs)&&pairs.length===exercise.left.length&&pairs.every(right=>Number.isInteger(right)&&exercise.right[right]!==undefined);
  lines=answered?exercise.left.map((left,index)=>tidy(left)+' = ['+tidy(exercise.right[pairs[index]])+']'):[...exercise.left,...exercise.right].map(tidy);
 }
 else if(exercise)lines=(exercise.left||[]).map(tidy);
 else if(choices?.options?.length){
  const chosen=message.choiceState?.chosen;lines=['Svarmuligheder: '+choices.options.map(tidy).join(' / ')];
  if(Number.isInteger(chosen)&&choices.options[chosen]!==undefined){answered=true;lines.push('Elevens svar: '+tidy(choices.options[chosen]))}
 }
 lines=lines.filter(Boolean).slice(0,11);
 // The answer as it was sent, when the card itself does not hold it (a typed answer, a calculation, an answer in words).
 if(!answered&&said)lines.push('Elevens svar: '+said);
 const task=String(exercise?.text??choices?.text??message.content??message.text??'').replace(/[*`#>]|(?<!_)_(?!_)/g,'').replace(/\s+/g,' ').trim().slice(0,600);
 // rows: every line is a sentence or a pair of its own, so each gets its explanation right under it (5.12.2026).
 const rows=answered&&['fill','match'].includes(exercise?.kind)&&lines.length>1&&lines.length===exercise.left.length;
 return lines.length&&(answered||said)?{task,lines,...(rows?{rows:true}:{})}:null;
}
function trainingWhyKey(asked){return 'w'+trainingHelpKey([trainingState.active.subject,asked.task,asked.lines])}
// The explanations that stand each under its own line of the exercise: only when there is one for every line.
function trainingWhyItems(state){return state?.status==='done'&&state.rows&&Array.isArray(state.items)&&state.items.length===state.lines?.length?state.items:null}
// One line's explanation, right under the line (and its Danish) in the exercise's own box, painted by trainingPaintWhy.
function trainingWhySlot(key,index){
 const state=trainingWhys.get(key),items=state?.open?trainingWhyItems(state):null,inner=items?trainingInlineMarkup(items[index]||''):'';
 return `<span class="tr-why-under" data-training-right-item="${key}" data-why-line="${index}"${inner?'':' hidden'}>${inner}</span>`;
}
// The key of a card answered right whose lines each get their own explanation; '' when they do not.
function trainingWhyRowsKey(message,exercise){
 if(message?.result!=='correct'||message.streaming||message.incomplete||!trainingState.active?.subject)return '';
 const asked=trainingWhyAsked(message,exercise,null);return asked?.rows?trainingWhyKey(asked):'';
}
function trainingWhyBodyHtml(key,state){
 if(state?.status==='done'){
  // With each line's explanation under the line, the box holds only a rule for all of them, or nothing.
  const placed=trainingWhyItems(state),text=placed?String(state.why||'').trim():[String(state.why||''),...(state.items||[]).map(item=>'- '+item)].join('\n').trim();
  return text?`<div class="training-help-copy">${trainingMarkup(text)}</div>`:'';
 }
 if(state?.status==='error')return `<p class="training-help-error" role="alert">${esc(state.error||'Forklaringen kunne ikke laves.')}</p><button type="button" class="training-help-again" data-training-right-again="${key}">${trainingHubIcon('refresh')}<span>Prøv igen</span></button>`;
 return `<p class="training-help-wait" role="status">${typeof thinkDots==='function'?thinkDots(trainingState.active?.model||''):'<span class="tr-thinking-dot"></span>'}<span>Forklarer, hvorfor svaret er rigtigt …</span></p>`;
}
function trainingWhyParts(message,exercise,choices){
 const asked=trainingWhyAsked(message,exercise,choices);if(!asked||!trainingState.active?.subject)return null;
 const key=trainingWhyKey(asked),state=trainingWhys.get(key)||{};
 Object.assign(state,asked);trainingWhys.set(key,state);trainingTrim(trainingWhys,80);
 const shown=!!state.open,body=shown?trainingWhyBodyHtml(key,state):'';
 return {key,shown,box:`<section class="training-help-box tr-right-box" data-training-right-box="${key}" aria-label="Hvorfor svaret er rigtigt"${body?'':' hidden'}>${body}</section>`};
}
function trainingPaintWhy(key){
 const state=trainingWhys.get(key),shown=!!state?.open,html=shown?trainingWhyBodyHtml(key,state):'';
 for(const box of document.querySelectorAll(`[data-training-right-box="${key}"]`)){box.hidden=!html;if(box._html!==html){box.innerHTML=html;box._html=html}}
 const items=shown?trainingWhyItems(state):null;
 for(const slot of document.querySelectorAll(`[data-training-right-item="${key}"]`)){const inner=items?trainingInlineMarkup(items[Number(slot.dataset.whyLine)]||''):'';slot.hidden=!inner;if(slot._html!==inner){slot.innerHTML=inner;slot._html=inner}}
 for(const button of document.querySelectorAll(`[data-training-right="${key}"]`))button.setAttribute('aria-expanded',String(shown));
}
async function trainingWhyAsk(key,again=false){
 const active=trainingState.active,state=trainingWhys.get(key);if(!active||!state?.lines)return;
 if(state.open&&!again){state.open=false;trainingPaintWhy(key);return}
 state.open=true;
 if(state.status==='done'||state.status==='loading'&&!again){trainingPaintWhy(key);return}
 Object.assign(state,{status:'loading',error:''});trainingPaintWhy(key);
 const translate=trainingTranslateState();
 try{
  let job=await api('training-translate',{action:'why',client_id:translate.client,session_id:active.id||'',subject:active.subject,task:state.task,lines:state.lines,...(state.rows?{rows:true}:{})},30000);
  job=await trainingAwaitWords(job,translate);
  const items=Array.isArray(job?.items)?job.items.filter(item=>typeof item==='string'&&item.trim()):[];
  if(job?.status==='done'&&(job.why||items.length))Object.assign(state,{status:'done',why:String(job.why||''),items});
  else if(job?.status==='stopped')Object.assign(state,{status:'',open:false});
  else Object.assign(state,{status:'error',error:String(job?.error||'Forklaringen kunne ikke laves. Prøv igen.')});
 }catch(error){Object.assign(state,{status:'error',error:error.message})}
 trainingPaintWhy(key);
}
// "Hjælp" under an exercise: what the student needs to solve it alone (in a language a conjugation table and the rule),
// made by the conversation's own model when it is pressed, from the exercise's instruction and lines only, never its
// solution. It is kept by the exercise's lines, so a card asking the same task again has it at once.
const trainingHelps=new Map();
function trainingHelpLines(exercise,message){
 // A task to write an answer to has no lines of its own: its lines are the task as the reply words it (its last
 // paragraphs; what stands before them is the word on the answer before).
 const lines=exercise.kind==='write'?String(exercise.text??message?.content??'').replace(/[*`#>]|(?<!_)_(?!_)/g,'').split(/\n+/).filter(line=>line.trim()).slice(-3):exercise.kind==='match'?[...exercise.left,...exercise.right]:exercise.left;
 return (lines||[]).map(line=>String(line||'').replace(/\s+/g,' ').trim()).filter(Boolean).slice(0,12);
}
function trainingHelpKey(lines){let hash=5381;for(const char of JSON.stringify(lines))hash=(hash*33+char.charCodeAt(0))>>>0;return hash.toString(36)}
// Hjælp in a correction's test (8.12.2026, asked for: it answered "Jeg kan ikke se den sætning, du skal skrive om"): the
// sentence to write again stands above the reply, drawn by the page, not in the reply's text. It goes along to the help
// with the errors from the correction that stand in it: their name and the student's words, never the correction or
// its why (which often holds the right form). The task is then only the instruction, the reply's last paragraph: what
// stands before it is the word on the answer before ("store og små bogstaver sidder nu"), and the help followed that.
// In the practice of one error, that error. The sentence is part of the help's key: every test sentence has its own.
function trainingHelpFocus(message){
 const review=trainingReview(message);if(!review||!['test','practice'].includes(review.stage))return null;
 const errors=trainingCorrections(trainingState.active?.messages).get(String(message?.id||''))?.correction?.errors||[];
 const sentence=review.stage==='test'&&review.focus>=1&&review.focus<=(review.pieces||[]).length?String(review.pieces[review.focus-1]||''):'';
 let chosen=[];
 if(sentence){
  chosen=errors.map(error=>({...error,places:error.places.filter(place=>place.wrong&&sentence.includes(place.wrong))})).filter(error=>error.places.length);
  if(!chosen.length)chosen=errors.map(error=>({...error,places:[]}));
 }else if(review.stage==='practice'&&errors[review.focus-1])chosen=[errors[review.focus-1]];
 if(!sentence&&!chosen.length)return null;
 return {sentence,errors:chosen.slice(0,6).map(error=>({rule:error.rule,wrong:error.places.map(place=>place.wrong).filter(Boolean)}))};
}
function trainingHelpId(message,lines){const focus=trainingHelpFocus(message);return trainingHelpKey(focus?.sentence?[...lines,'\u0000'+focus.sentence]:lines)}
function trainingHelpBodyHtml(state){
 if(!state)return '';
 if(state.status==='done')return `<div class="training-help-copy">${trainingMarkup(state.help)}</div>${typeof trainingSchemePinHtml==='function'?trainingSchemePinHtml():''}`;
 if(state.status==='error')return `<p class="training-help-error" role="alert">${esc(state.error||'Hjælpen kunne ikke laves.')}</p><button type="button" class="training-help-again" data-training-help-again>${trainingHubIcon('refresh')}<span>Prøv igen</span></button>`;
 return `<p class="training-help-wait" role="status">${typeof thinkDots==='function'?thinkDots(trainingState.active?.model||''):'<span class="tr-thinking-dot"></span>'}<span>Finder hjælp til opgaven …</span></p>`;
}
function trainingHelpParts(message,exercise){
 if(trainingState.active?.guest)return {button:'',box:''};
 const lines=trainingHelpLines(exercise,message);if(!lines.length)return {button:'',box:''};
 const key=trainingHelpId(message,lines),state=trainingHelps.get(key),shown=!!state?.open;
 return {button:`<button type="button" class="training-exercise-help" data-training-help="${key}" aria-expanded="${shown}" title="Bøjningsskema, regel eller oversigt til opgaven">${trainingHubIcon('book')}<span>Hjælp</span></button>`,
  box:`<section class="training-help-box" data-training-help-box="${key}" aria-label="Hjælp til opgaven"${shown?'':' hidden'}>${shown?trainingHelpBodyHtml(state):''}</section>`};
}
function trainingPaintHelp(key){
 const state=trainingHelps.get(key),shown=!!state?.open,html=shown?trainingHelpBodyHtml(state):'';
 for(const box of document.querySelectorAll(`[data-training-help-box="${key}"]`)){box.hidden=!shown;if(box._html!==html){box.innerHTML=html;box._html=html}}
 for(const button of document.querySelectorAll(`[data-training-help="${key}"]`))button.setAttribute('aria-expanded',String(shown));
}
async function trainingExerciseHelp(message,exercise,again=false){
 const active=trainingState.active,lines=trainingHelpLines(exercise,message);if(!active||!lines.length)return;
 const key=trainingHelpId(message,lines),state=trainingHelps.get(key)||{};trainingHelps.set(key,state);
 if(state.open&&!again){state.open=false;trainingPaintHelp(key);return}
 state.open=true;
 if(state.status==='done'||state.status==='loading'&&!again){trainingPaintHelp(key);return}
 Object.assign(state,{status:'loading',error:''});trainingPaintHelp(key);
 const translate=trainingTranslateState(),task=String(exercise.text??message.content??'').replace(/[*`#>]|(?<!_)_(?!_)/g,'').replace(/\s+/g,' ').trim().slice(0,600);
 try{
  const focus=trainingHelpFocus(message),asked=focus?.sentence?lines.slice(-1):lines;
  let job=await api('training-translate',{action:'help',client_id:translate.client,session_id:active.id||'',subject:active.subject,task:focus?.sentence?asked[0].slice(0,600):task,lines:asked,...(focus?{sentence:focus.sentence,errors:focus.errors}:{})},30000);
  job=await trainingAwaitWords(job,translate);
  if(job?.status==='done'&&job.help)Object.assign(state,{status:'done',help:job.help});
  else if(job?.status==='stopped')Object.assign(state,{status:'',open:false});
  else Object.assign(state,{status:'error',error:String(job?.error||'Hjælpen kunne ikke laves. Prøv igen.')});
 }catch(error){Object.assign(state,{status:'error',error:error.message})}
 trainingTrim(trainingHelps,60);trainingPaintHelp(key);
}
// ---------------------------------------------------------------------------------------------------------------
// Mine opgaver (8.12.2026, asked for): the student's own tasks, put in as photos taken with the phone. A photo
// becomes a set of its own (lectio_core/training/own_tasks.py): the AI reads it once into tasks, and from there it
// is a set like one from Eksamen: its page lists the tasks, each opens on its own screen and is made ready to press
// in. The photo stands beside the task where an exam set shows the ministry's page.
const trainingOwn={sets:null,promise:null,timer:0,busy:false,subject:'',follow:'',photos:new Map(),drag:0};
function trainingIsOwn(id){return /^egen-[a-f0-9]{16}$/.test(String(id||''))}
function trainingOwnSets(){return trainingOwn.sets||[]}
// An own set in the shape the set's page, its rows and its cards know a set by.
function trainingOwnSet(id){
 const found=trainingIsOwn(id)&&trainingOwnSets().find(set=>set.id===id);
 return found?{...found,own:true,level:'',year:'',label:'Egen opgave',date:trainingWhen(found.created)}:null;
}
function trainingOwnSubject(){const subjects=trainingMySubjects();return subjects.includes(trainingOwn.subject)?trainingOwn.subject:trainingHubSubject()||subjects[0]||''}
function trainingOwnTake(result){
 const before=new Map(trainingOwnSets().map(set=>[set.id,set.status]));
 trainingOwn.sets=Array.isArray(result?.sets)?result.sets:[];
 for(const set of trainingOwn.sets){
  // A set read anew has new tasks: what the page fetched of it before is asked for again.
  if(before.get(set.id)!==set.status)trainingState.tasks.delete(set.id);
  if(before.get(set.id)==='working'&&set.status==='ready'){
   if(trainingOwn.follow===set.id&&trainingState.view==='own'){trainingOwn.follow='';trainingOpenProject(set.id)}
   else if(typeof toast==='function')toast('Klar under Mine opgaver: '+set.title);
  }
 }
 if(!trainingOwn.sets.some(set=>set.id===trainingOwn.follow))trainingOwn.follow='';
 trainingOwnFollow();
}
// While a photo is being read the list is asked for again, so its card turns into the tasks by itself. Also after a
// question that failed.
function trainingOwnFollow(delay=2000){
 clearTimeout(trainingOwn.timer);trainingOwn.timer=(trainingOwn.sets||[]).some(set=>set.status==='working')?setTimeout(()=>trainingLoadOwn(true),delay):0;
}
function trainingLoadOwn(force=false){
 if(trainingOwn.promise||trainingOwn.sets&&!force)return;
 trainingOwn.promise=api('training-own',{action:'list'},30000).then(trainingOwnTake).catch(()=>{if(!trainingOwn.sets)trainingOwn.sets=[];trainingOwnFollow(6000)})
  .finally(()=>{trainingOwn.promise=null;if(trainingState.root?.isConnected){trainingPaintHub();if(trainingIsVisible())trainingPaintHistory()}});
}
function trainingShowOwn(){trainingCloseMenu();trainingCloseOverlay();trainingLoadOwn(true);trainingSetView('own')}
// An own set's picture (9.12.2026, asked for: every set stood with the same camera). The first picture cut out of its
// photos (set.picture: own_tasks.py), else the first letters of its name on a colour of its own; the camera only while
// the photos are read and when the reading failed (there is no name yet).
function trainingOwnAvatar(set){
 const name=String(set?.title||''),hue=trainingHue(name||set?.subject||'Mine opgaver');
 if(set?.status==='ready'&&/^fig-\d{1,4}\.jpg$/.test(set.picture||''))return `<span class="exam-avatar tr-own-avatar is-photo" style="--exam-hue:${hue}" aria-hidden="true"><img src="/api/own-figure/${encodeURIComponent(trainingToken())}/${encodeURIComponent(set.id)}/${set.picture}" alt="" decoding="async" loading="lazy"></span>`;
 const words=name.split(/[^\p{L}\p{N}]+/u).filter(Boolean),initials=(words.filter(word=>word.length>1).length>=2?words.filter(word=>word.length>1):words).slice(0,2).map(word=>word[0].toUpperCase()).join('');
 if(set?.status==='ready'&&initials)return `<span class="exam-avatar is-initials tr-own-avatar" style="--exam-hue:${hue}" aria-hidden="true">${esc(initials)}</span>`;
 return `<span class="exam-avatar is-icon tr-own-avatar" style="--exam-hue:${trainingHue(set?.subject||'Mine opgaver')}" aria-hidden="true">${trainingHubIcon('camera')}</span>`;
}
function trainingOwnCard(set,sessions){
 const name=esc(set.title),menu=`<button type="button" class="tr-row-more" data-tr-menu="own:${esc(set.id)}" aria-haspopup="menu" aria-label="Flere valg for ${name}">${trainingHubIcon('more')}</button>`;
 if(set.status==='working')return `<div class="tr-own-card is-working" aria-busy="true">${trainingOwnAvatar(set)}<span class="tr-card-text"><strong>Læser ${set.photos===1?'billedet':'billederne'} …</strong><small>${esc(set.subject)} · det tager et øjeblik</small></span><span class="tr-own-spin" role="img" aria-label="Arbejder"></span>${menu}</div>`;
 if(set.status!=='ready')return `<div class="tr-own-card is-error">${trainingOwnAvatar(set)}<span class="tr-card-text"><strong>${name==='Ny opgave'?'Opgaven blev ikke læst':name}</strong><small title="${esc(set.error||'')}">${esc(set.error||'Opgaven kunne ikke læses.')}</small></span><button type="button" class="tr-own-retry" data-tr-own-retry="${esc(set.id)}">${trainingHubIcon('refresh')}<span>Prøv igen</span></button>${menu}</div>`;
 const solved=new Set(sessions.filter(session=>session.exam_set===set.id&&session.exam_task&&trainingTaskVerdict(session)==='correct').map(session=>session.exam_task)).size;
 const line=[set.subject,set.tasks===1?'1 opgave':set.tasks+' opgaver',trainingWhen(set.created)].filter(Boolean).join(' · ');
 return `<div class="tr-own-card"><button type="button" class="tr-own-main" data-th-set="${esc(set.id)}" title="${name}">${trainingOwnAvatar(set)}<span class="tr-card-text"><strong>${name}</strong><small>${esc(line)}</small></span>${solved?`<span class="tr-card-count tr-card-solved" title="${solved===1?'1 opgave løst':solved+' opgaver løst'}">${trainingHubIcon('check')}${solved}</span>`:''}</button>${menu}</div>`;
}
function trainingOwnHtml(){
 const subjects=trainingMySubjects(),chosen=trainingOwnSubject(),sets=trainingOwnSets(),sessions=trainingSortedSessions(),busy=trainingOwn.busy;
 const pick=`<label class="tr-own-subject" data-no-word-help><span>Fag</span><select id="trainingOwnSubject" aria-label="Fag til opgaven">${subjects.map(subject=>`<option value="${esc(subject)}"${subject===chosen?' selected':''}>${esc(subject)}</option>`).join('')}</select></label>`;
 const drop=`<div class="tr-own-drop${busy?' is-busy':''}" id="trainingOwnDrop"><span class="tr-own-drop-icon" aria-hidden="true">${trainingHubIcon('camera')}</span><div class="tr-own-drop-text"><strong>${busy?'Lægger billedet ind …':'Læg et billede af en opgave ind'}</strong></div><div class="tr-own-drop-tools">${pick}<button type="button" class="tr-own-add" data-tr-own-add ${busy?'disabled':''}>${trainingHubIcon('plus')}<span>Vælg billeder</span></button></div></div>`;
 const note=trainingOnline()?'':'<p class="tr-own-note">Forbind AI under AI-indstillinger: den læser opgaven på billedet.</p>';
 const list=!trainingOwn.sets?'<div class="tr-empty">Henter dine opgaver …</div>':sets.length?`<section class="tr-section" aria-labelledby="trOwnTitle"><header><h2 id="trOwnTitle">Dine opgaver</h2><span class="tr-count">${sets.length}</span></header><div class="tr-own-cards">${sets.map(set=>trainingOwnCard(set,sessions)).join('')}</div></section>`
  :'';
 return drop+note+list;
}
// The page Mine opgaver, drawn in the library's place.
function trainingPaintOwn(hub){
 const head='<div class="tr-lib tr-own"><header class="tr-lib-head"><h1>Mine opgaver</h1></header><div class="tr-lib-body" id="trainingOwnList"></div></div>';
 if(hub._html!==head||hub._htmlFirst!==hub.firstChild){hub.innerHTML=head;hub._html=head;hub._htmlFirst=hub.firstChild}
 const root=trainingState.root,list=root.querySelector('#trainingOwnList'),html=trainingOwnHtml();
 // The subject's list is left alone while it is open.
 if(list&&(list._html!==html||list._htmlFirst!==list.firstChild)&&document.activeElement?.id!=='trainingOwnSubject'){list.innerHTML=html;list._html=html;list._htmlFirst=list.firstChild}
 const select=root.querySelector('#trainingOwnSubject');if(select)select.onchange=()=>{trainingOwn.subject=select.value;select.blur?.();trainingPaintHub()};
}
// A photo as the page sends it: a JPEG turned the right way up and no larger than it needs to be read (the phone's
// HEIC and its rotation are taken care of by the page's own picture reader). A file the page cannot draw goes as it is.
async function trainingOwnPhoto(file){
 const raw=async()=>({name:file.name||'billede.jpg',data:await readInstructionReferenceFile(file)});
 if(typeof createImageBitmap!=='function'||typeof document.createElement!=='function')return raw();
 let bitmap=null;
 try{
  bitmap=await createImageBitmap(file,{imageOrientation:'from-image'});
  const scale=Math.min(1,2600/Math.max(bitmap.width,bitmap.height)),canvas=document.createElement('canvas');
  canvas.width=Math.max(1,Math.round(bitmap.width*scale));canvas.height=Math.max(1,Math.round(bitmap.height*scale));
  const context=canvas.getContext('2d');context.fillStyle='#fff';context.fillRect(0,0,canvas.width,canvas.height);context.drawImage(bitmap,0,0,canvas.width,canvas.height);
  const data=String(canvas.toDataURL('image/jpeg',.88)).split(',')[1]||'';
  if(!data)return raw();
  return {name:String(file.name||'billede').replace(/\.[^.]*$/,'')+'.jpg',data};
 }catch{return raw()}
 finally{bitmap?.close?.()}
}
function trainingOwnIsPhoto(file){return /^image\//.test(file?.type||'')||/\.(jpe?g|png|webp|heic|heif)$/i.test(file?.name||'')}
async function trainingOwnAdd(files){
 const photos=[...files].filter(trainingOwnIsPhoto);
 if(!photos.length){if(files.length)toast('Vælg et billede af opgaven: JPG, PNG eller HEIC fra telefonen.');return}
 if(trainingOwn.busy)return;
 if(photos.some(file=>file.size>25000000)){toast('Hvert billede må højst fylde 25 MB.');return}
 const subject=trainingOwnSubject();if(!subject){toast('Vælg et fag til opgaven.');return}
 trainingOwn.busy=true;trainingPaintHub();
 try{
  const sent=[];for(const file of photos)sent.push(await trainingOwnPhoto(file));
  // 9.12.2026, asked for: no limit on how much the photos fill together ("Billederne fylder for meget tilsammen" met
  // 16 photos of one set). The server takes 35 MB in one request, so they go in as many requests as they need: the
  // first makes the set, the rest are added to it, and the reading starts with the last. If one fails, the half set goes.
  const parts=[[]];let filled=0;
  for(const file of sent){if(parts.at(-1).length&&filled+file.data.length>24000000){parts.push([]);filled=0}parts.at(-1).push(file);filled+=file.data.length}
  let result=null,id='';
  try{
   for(const [index,files] of parts.entries()){
    const more=index<parts.length-1;
    result=await api('training-own',index?{action:'append',id,files,more}:{action:'add',subject,files,...(more?{more}:{})},240000);id=result.id||id;
   }
  }catch(error){if(id&&parts.length>1)await api('training-own',{action:'delete',id},60000).then(trainingOwnTake).catch(()=>{});throw error}
  trainingOwn.follow=id;trainingOwnTake(result);
 }catch(error){toast(error.message||'Billedet kunne ikke lægges ind.')}
 finally{trainingOwn.busy=false;if(trainingState.root?.isConnected){trainingPaintHub();if(trainingIsVisible())trainingPaintHistory()}}
}
async function trainingOwnAct(action,id,more={}){
 try{trainingOwnTake(await api('training-own',{action,id,...more},60000));return true}
 catch(error){toast(error.message||'Det lykkedes ikke.');return false}
 finally{if(trainingState.root?.isConnected)trainingPaint()}
}
// Deleting a set removes its photos and the conversations in it: the page forgets them too, and leaves the set if it is open.
async function trainingOwnDelete(id){
 trainingCloseMenu();
 let result;try{result=await api('training-own',{action:'delete',id},60000)}catch(error){toast(error.message||'Opgaven kunne ikke slettes.');return}
 for(const session of result.removed_sessions||[]){
  trainingState.sessions.delete(session);delete trainingState.drafts[session];
  for(const key of ['saveBuffers','saveQueues','editVersions','saveErrors','clientErrors','failedSends'])trainingState[key].delete(session);
  clearTimeout(trainingState.saveTimers.get(session));trainingState.saveTimers.delete(session);
 }
 trainingStore('drafts',trainingState.drafts);trainingState.tasks.delete(id);
 for(const key of [...trainingOwn.photos.keys()])if(key.startsWith(id+':'))trainingOwn.photos.delete(key);
 trainingOwnTake(result);
 if(trainingState.active?.exam_set===id||trainingState.project===id){
  clearTimeout(trainingState.pollTimer);trainingState.pollTimer=null;trainingState.project='';
  trainingState.active=trainingBlank({subject:trainingState.active?.subject});trainingPersistActive();trainingHydrateComposer();trainingState.view='own';trainingLayout();
 }
 trainingPaint({reset:true});
}
// The photos of a set, fetched once each: promise of the picture's address.
function trainingOwnPhotoData(id,index){
 const key=id+':'+index;
 if(!trainingOwn.photos.has(key)){
  const request=api('training-own',{action:'photo',id,index},60000).then(result=>String(result.data||''));
  trainingOwn.photos.set(key,request);request.catch(()=>trainingOwn.photos.delete(key));
 }
 return trainingOwn.photos.get(key);
}
// only: one photo's index, to show that page alone (a task's "Se siden"); else every photo of the set.
function trainingOwnPhotosHtml(set,only=null){
 const count=Math.max(1,Number(set.photos)||1),shown=Number.isInteger(only)&&only>=0&&only<count?[only]:Array.from({length:count},(_,index)=>index);
 return `<div class="tr-own-photos" data-tr-own-photos="${esc(set.id)}">${shown.map(index=>`<figure class="tr-own-photo is-loading" data-index="${index}"><img alt="Foto ${index+1} af opgaven" decoding="async"></figure>`).join('')}</div>`;
}
function trainingOwnFillPhotos(box){
 const id=box?.dataset?.trOwnPhotos;if(!id)return;
 for(const figure of box.querySelectorAll('.tr-own-photo')){
  const image=figure.querySelector('img');
  trainingOwnPhotoData(id,Number(figure.dataset.index)).then(data=>{if(image.isConnected){image.src=data;figure.classList.remove('is-loading')}})
   .catch(()=>{if(figure.isConnected){figure.classList.remove('is-loading');figure.classList.add('is-missing');figure.textContent='Billedet kunne ikke hentes.'}});
 }
}
// The photos over the page, to look closely at what the task says. Esc, the cross or a press beside them closes.
function trainingOwnView(id,only=null){
 const set=trainingOwnSet(id),root=trainingState.root;if(!set||!root)return toast('Opgaven findes ikke længere under Mine opgaver.');
 trainingOwnCloseView();
 const one=Number.isInteger(only)&&only>=0&&only<Math.max(1,Number(set.photos)||1);
 const box=document.createElement('div');box.className='tr-own-viewer';box.id='trainingOwnViewer';box.setAttribute('role','dialog');box.setAttribute('aria-modal','true');box.setAttribute('aria-label','Billedet af '+set.title);
 box.innerHTML=`<header><strong>${esc(set.title)}${one?` · foto ${only+1} af ${Math.max(1,Number(set.photos)||1)}`:''}</strong><button type="button" class="tr-icon" data-tr-own-view-close aria-label="Luk billedet" title="Luk (Esc)">${trainingHubIcon('close')}</button></header>${trainingOwnPhotosHtml(set,one?only:null)}`;
 box.onclick=event=>{if(event.target===box||event.target.closest('[data-tr-own-view-close]'))trainingOwnCloseView()};
 // Esc closes it wherever the focus is: the key is taken before the page's own Esc.
 trainingOwnView.key=event=>{if(event.key==='Escape'){event.preventDefault();event.stopPropagation();trainingOwnCloseView()}};
 document.addEventListener('keydown',trainingOwnView.key,true);
 root.appendChild(box);trainingOwnFillPhotos(box.querySelector('.tr-own-photos'));box.querySelector('button')?.focus({preventScroll:true});
}
function trainingOwnCloseView(){
 if(trainingOwnView.key){document.removeEventListener('keydown',trainingOwnView.key,true);trainingOwnView.key=null}
 trainingState.root?.querySelector('#trainingOwnViewer')?.remove();
}
// The menu of an own set: its photo, its name, a new reading and deleting (that one asks twice: the conversations go too).
function trainingOwnMenuHtml(menu){
 const id=String(menu.id).slice(4),set=trainingOwnSet(id);if(!set)return '';
 const key=esc(id),count=trainingSetSessions(id).length;
 if(menu.mode==='rename')return `<div class="tr-menu-rename"><label class="sr-only" for="trainingOwnRename">Opgavens navn</label><input type="text" id="trainingOwnRename" value="${esc(String(set.title).slice(0,90))}" maxlength="90"><button type="button" data-tr-own-rename-save="${key}">Gem</button></div>`;
 return `<button type="button" role="menuitem" data-tr-own-view="${key}">${trainingHubIcon('camera')}<span>Vis billedet</span></button>`
  +`<button type="button" role="menuitem" data-tr-own-rename="${key}" ${set.status==='ready'?'':'disabled'}>${trainingHubIcon('pencil')}<span>Omdøb</span></button>`
  +`<button type="button" role="menuitem" data-tr-own-retry="${key}" ${set.status==='working'?'disabled':''}>${trainingHubIcon('refresh')}<span>Læs billedet igen</span></button>`
  +`<button type="button" role="menuitem" class="is-danger" data-tr-own-delete="${key}">${trainingHubIcon('trash')}<span>${menu.mode==='confirm'?(count?'Slet med '+(count===1?'1 samtale':count+' samtaler')+' for altid':'Slet for altid'):'Slet opgaven'}</span></button>`;
}
function trainingOwnClick(find,root){
 if(find('[data-tr-own]')){trainingShowOwn();return true}
 // The Mac app opens this choice in the Photos library (native/Launcher.swift, lectioPhotos); elsewhere it is the file panel.
 if(find('[data-tr-own-add]')){try{globalThis.webkit?.messageHandlers?.lectioPhotos?.postMessage({})}catch{}root.querySelector('#trainingOwnFiles')?.click();return true}
 const view=find('[data-tr-own-view]');if(view){trainingCloseMenu();trainingOwnView(view.dataset.trOwnView,view.dataset.trOwnIndex===undefined?null:Number(view.dataset.trOwnIndex));return true}
 const retry=find('[data-tr-own-retry]');if(retry){trainingCloseMenu();if(!trainingOnline())toast('Forbind AI for at læse opgaven.');else{trainingOwn.follow=trainingState.view==='own'?retry.dataset.trOwnRetry:'';trainingOwnAct('retry',retry.dataset.trOwnRetry)}return true}
 const rename=find('[data-tr-own-rename]');if(rename){trainingState.menu={...trainingState.menu,mode:'rename'};trainingPaintMenu();return true}
 const save=find('[data-tr-own-rename-save]');
 if(save){
  const id=save.dataset.trOwnRenameSave,title=String(root.querySelector('#trainingOwnRename')?.value||'').replace(/\s+/g,' ').trim();trainingCloseMenu();
  if(title&&title!==trainingOwnSet(id)?.title)trainingOwnAct('rename',id,{title}).then(done=>{
   if(!done)return;
   for(const session of [...trainingState.sessions.values(),trainingState.active])if(session?.exam_set===id)session.exam_title=title;
   trainingPaint();
  });
  return true;
 }
 const remove=find('[data-tr-own-delete]');if(remove){if(trainingState.menu?.mode==='confirm')trainingOwnDelete(remove.dataset.trOwnDelete);else{trainingState.menu={...trainingState.menu,mode:'confirm'};trainingPaintMenu()}return true}
 return false;
}
// Photos dropped on the page Mine opgaver, or pasted while it is shown, are put in.
function trainingBindOwn(root){
 const pick=root.querySelector('#trainingOwnFiles');if(pick)pick.onchange=event=>{const files=[...event.target.files];event.target.value='';trainingOwnAdd(files)};
 const hub=root.querySelector('#trainingHub');if(!hub||typeof hub.addEventListener!=='function')return;
 const files=event=>[...(event.dataTransfer?.types||[])].includes('Files'),mark=on=>hub.querySelector('#trainingOwnDrop')?.classList.toggle('is-over',on);
 hub.addEventListener('dragenter',event=>{if(trainingState.view!=='own'||!files(event))return;event.preventDefault();trainingOwn.drag++;mark(true)});
 hub.addEventListener('dragover',event=>{if(trainingState.view==='own'&&files(event)){event.preventDefault();event.dataTransfer.dropEffect='copy'}});
 hub.addEventListener('dragleave',event=>{if(trainingState.view!=='own'||!files(event))return;trainingOwn.drag=Math.max(0,trainingOwn.drag-1);if(!trainingOwn.drag)mark(false)});
 hub.addEventListener('drop',event=>{if(trainingState.view!=='own'||!files(event))return;event.preventDefault();trainingOwn.drag=0;mark(false);trainingOwnAdd([...event.dataTransfer.files])});
 if(!trainingBindOwn.paste&&typeof document.addEventListener==='function'){
  trainingBindOwn.paste=true;
  document.addEventListener('paste',event=>{
   if(trainingState.view!=='own'||!trainingState.root?.isConnected||typeof page!=='undefined'&&page!=='training')return;
   const photos=[...(event.clipboardData?.files||[])].filter(trainingOwnIsPhoto);if(!photos.length)return;
   event.preventDefault();trainingOwnAdd(photos);
  });
 }
}
