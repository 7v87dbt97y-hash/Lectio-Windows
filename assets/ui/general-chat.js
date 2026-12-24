// Chat: the side menu's own page for talking with the AI about anything, laid out as an ordinary chatbot page: the
// conversations to the left, the open one to the right with the field to write in at the bottom. The server keeps the
// conversations (lectio_core/ai/general_chat.py, /api/general-chat); the reply is shown while it is written.
// A conversation can be bound to a subject (the pill in the writing field): then it answers only from the chapters the
// app reads in that subject's iBooks, and each answer lists the chapters it builds on.
// As on an ordinary chatbot page, a message can carry pictures (⌘V, dropped or chosen with the clip) and files (PDF,
// Word, PowerPoint, Excel, text); a YouTube link plays in the message; a free conversation may use the web (Nettet),
// and its answers give their pages as links and play the videos they found. An answer can be made again. A Word
// document, PowerPoint or Excel workbook the student asks for is made by the app and shown as a card that opens it.
// A quick test is answered under the answer, one question at a time, as the exercises in Træning (gcTest…).
const gcState={fileDrafts:new Map(),attached:[],playing:new Set(),openChapters:new Set(),openSources:new Set(),tests:new Map(),readings:new Map(),web:(()=>{try{return localStorage.getItem('lectio-chat-web')!=='0'}catch{return true}})(),subjects:[],newSubject:(()=>{try{return localStorage.getItem('lectio-chat-subject')||''}catch{return ''}})(),menu:false,chats:null,model:'',active:'',chat:null,error:'',listError:'',drafts:new Map(),timer:null,epoch:0,renaming:'',stick:true,sending:false,place:0};
// What stands written and not sent is kept in the browser's store, as Træning's drafts are, so it is there after the app
// was closed. The first list says which conversations there still are; the draft of one that is gone goes with it.
function gcReadDrafts(){
 if(gcState.draftsRead)return;gcState.draftsRead=true;
 const kept=trainingStored('chat-drafts',{});
 if(kept&&typeof kept==='object')for(const [id,text] of Object.entries(kept))if(typeof text==='string'&&!gcState.drafts.has(id))gcState.drafts.set(id,text);
}
function gcKeepDrafts(){if(typeof trainingStore==='function')trainingStore('chat-drafts',Object.fromEntries([...gcState.drafts].filter(([,text])=>text)))}
function gcForgetDrafts(){
 if(gcState.draftsChecked||!gcState.chats)return;gcState.draftsChecked=true;
 for(const id of [...gcState.drafts.keys()])if(id&&id!==gcState.active&&!gcState.chats.some(chat=>chat.id===id))gcState.drafts.delete(id);
 gcKeepDrafts();
}
function gcApi(action,body={},timeout=60000){return api('general-chat',{action,...body},timeout)}
function gcRequestId(){const bytes=new Uint8Array(12);crypto.getRandomValues(bytes);return [...bytes].map(b=>b.toString(16).padStart(2,'0')).join('')}
function gcMarkup(text){return gcLinked(typeof trainingMarkup==='function'?trainingMarkup(text):'<p>'+esc(text).replace(/\n/g,'<br>')+'</p>')}
// Links in written (already escaped) text: [tekst](https://…) and a bare address open in the browser; code is left as
// it is. Only http(s) addresses become links. An address may have a pair of brackets in it, as Wikipedia's do
// ("…/wiki/Inflation_(økonomi)"); one that only closes the sentence's own bracket is not part of it.
function gcLinked(html){
 const anchor=(url,label)=>`<a class="gc-link" href="${url}" target="_blank" rel="noopener noreferrer">${label}</a>`;
 return String(html).split(/(<pre[\s\S]*?<\/pre>|<code>[\s\S]*?<\/code>|<a [\s\S]*?<\/a>)/).map((part,i)=>i%2?part:part.replace(
  /\[([^\]<]{1,300})\]\((https?:\/\/(?:(?!&quot;|&#39;|&gt;|&lt;)(?:\((?:(?!&quot;|&#39;|&gt;|&lt;)[^\s()<"])*\)|[^\s()<"]))+)\)|(https?:\/\/(?:(?!&quot;|&#39;|&gt;|&lt;)(?:\((?:(?!&quot;|&#39;|&gt;|&lt;)[^\s()<"`])*\)|[^\s()<"`]))*(?!&quot;|&#39;|&gt;|&lt;)(?:\((?:(?!&quot;|&#39;|&gt;|&lt;)[^\s()<"`])*\)|[^\s<"`.,;:!?()\]]))/g,(all,label,url,bare)=>bare?anchor(bare,bare.length>70?bare.slice(0,67)+'…':bare):anchor(url,label))).join('');
}
function gcYoutubeId(url){
 try{const u=new URL(url),host=u.hostname.replace(/^(www|m)\./,'');let id='';
  if(host==='youtu.be')id=u.pathname.slice(1).split('/')[0];
  else if(/^(youtube\.com|youtube-nocookie\.com|music\.youtube\.com)$/.test(host))id=u.pathname==='/watch'?u.searchParams.get('v')||'':(u.pathname.match(/^\/(?:shorts|embed|live|v)\/([\w-]{11})/)||[])[1]||'';
  return /^[\w-]{11}$/.test(id)?id:'';
 }catch{return ''}
}
function gcUrls(text){return [...new Set((String(text||'').match(/https?:\/\/[^\s<>"'\][)(]+/g)||[]).map(url=>url.replace(/[.,;:!?]+$/,'')))]}
// A YouTube video in the app's own player (youtubeFrameUrl, the localhost page YouTube accepts). It loads only when
// pressed, so a conversation with many videos opens fast and nothing is fetched from YouTube before that.
function gcVideoHtml(video){
 if(gcState.playing.has(video.id))return `<div class="gc-video gc-playing"><iframe src="${esc(typeof youtubeFrameUrl==='function'?youtubeFrameUrl(video.id):'')}" title="${esc(video.title||'YouTube-video')}" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe></div>`;
 return `<div class="gc-video"><button type="button" class="gc-video-play" data-gc-play="${esc(video.id)}" aria-label="Afspil ${esc(video.title||'videoen')}"><span class="gc-video-icon">${gcIcon('play')}</span><span class="gc-video-text"><strong>${esc(video.title||'YouTube-video')}</strong><small>YouTube · afspil her</small></span></button><a class="gc-video-out" href="https://www.youtube.com/watch?v=${esc(video.id)}" target="_blank" rel="noopener noreferrer" title="Åbn på YouTube" aria-label="Åbn på YouTube">${gcIcon('link')}</a></div>`;
}
function gcLinksHtml(message){
 const links=message.links||[];if(!links.length)return '';
 const host=url=>{try{return new URL(url).hostname.replace(/^www\./,'')}catch{return ''}};
 return `<div class="gc-sources"><span class="gc-sources-label">${message.web?'Fra nettet':'Links'}</span>${links.map(link=>`<a class="gc-source gc-weblink" href="${esc(link.url)}" target="_blank" rel="noopener noreferrer" title="${esc(link.url)}">${gcIcon('globe')}<span>${esc(link.title)}</span><small>${esc(host(link.url))}</small></a>`).join('')}</div>`;
}
function gcPictureUrl(chat,file){return '/api/chat-picture/'+encodeURIComponent(token)+'/'+encodeURIComponent(chat)+'/'+encodeURIComponent(file)}
// "claude-opus-5-5" → "Claude Opus 5.5", "gpt-6-luna" → "GPT-6 Luna", "gemini-3.8-flash" → "Gemini 3.8 Flash".
function gcModelName(model){
 const parts=String(model||'').split('-').filter(Boolean),out=[];
 for(const part of parts){
  if(/^\d+(\.\d+)?$/.test(part)&&out.length&&/\d$/.test(out[out.length-1])&&!/^GPT-/.test(out[out.length-1]))out[out.length-1]+='.'+part;
  else if(/^\d/.test(part)&&out[out.length-1]==='GPT')out[out.length-1]+='-'+part;
  else out.push(part==='gpt'?'GPT':part.charAt(0).toUpperCase()+part.slice(1));
 }
 return out.join(' ');
}
// Projects share the training catalogue and the same selection of subjects as the training history.
function gcShowProjects(open){
 $('#gcProjects').hidden=!open;
 $('[data-gc-training-toggle]').setAttribute('aria-expanded',String(open));
}
function gcTrainingProjects(){
 const panel=$('#gcProjects');if(!panel)return;
 const subjects=trainingState.index?trainingMySubjects():[];
 const limit=6,expanded=!!gcState.allProjects;
 panel.innerHTML=(expanded?subjects:subjects.slice(0,limit)).map(subject=>`<button type="button" class="gc-project" data-gc-project="${esc(subject)}" title="${esc(subject)}">${trainingSubjectIcon(subject)}<span>${esc(subject)}</span></button>`).join('')+
  (subjects.length>limit?`<button type="button" class="gc-project gc-more" data-gc-more-projects aria-expanded="${expanded}">${trainingHubIcon('chevron')}<span>${expanded?'Vis færre':'Vis flere'}</span></button>`:'')+
  `<button type="button" class="gc-project gc-all" data-gc-project="">${trainingHubIcon('folder')}<span>Alle fag</span></button>`;
}
function gcRail(open){
 const root=$('#gcRoot');if(!root)return;
 const narrow=window.matchMedia('(max-width: 820px)').matches;
 if(open===undefined)open=!narrow&&trainingStored('chat-rail',true);
 else if(!narrow)trainingStore('chat-rail',open);
 root.classList.toggle('gc-rail-open',open);
 $('#gcRail').inert=!open;
 $('#gcRoot .gc-main').inert=narrow&&open;
 $('#gcRailToggle').setAttribute('aria-expanded',String(open));
 $('#gcRailToggle').title=open?'Skjul sidepanel':'Vis sidepanel';
 $('#gcCurtain').hidden=!open||!narrow;
 if(narrow&&open)$('#gcSearch').focus();
}
function gcCloseDrawer(){
 if(window.matchMedia('(max-width: 820px)').matches)gcRail(false);
}
function gcScrollState(){
 const box=$('#gcScroll');if(!box)return;
 gcState.stick=box.scrollHeight-box.scrollTop-box.clientHeight<60;
 $('#gcJump').hidden=!gcState.active||gcState.stick;
}
function gcReady(){
 const send=$('#gcSend'),input=$('#gcInput');
 if(send&&input)send.disabled=!send.hasAttribute('data-gc-stop')&&!input.value.trim()&&!gcState.attached.length;
}
function gcFill(text){
 const input=$('#gcInput');if(!input)return;
 input.value=text;input.dispatchEvent(new Event('input',{bubbles:true}));input.focus();
 input.setSelectionRange(text.length,text.length);
}
function gcWelcome(){
 const subject=gcSubject(),books=gcSubjectBooks(subject);
 const heading=subject?'Spørg om '+subject:'Hvad vil du arbejde med?';
 const lookup=/^(virksomhedsøkonomi|matematik|international økonomi)$/i.test(subject)
  ?['search','Find en formel','Find formlen i min iBog for ']
  :/^(dansk|engelsk|spansk)$/i.test(subject)?['compose','Analysér tekst','Brug en analysemodel fra min iBog til denne tekst: ']
  :['search','Find et kapitel','Find kapitlet i min iBog om '];
 const prompts=subject?[['book','Forklar et begreb','Forklar følgende begreb ud fra min iBog, og giv et eksempel: '],lookup,['chat','Test mig','Giv mig en hurtig test i kapitlet om ']]:
 [['book','Forklar et emne','Forklar det her med et enkelt eksempel: '],['compose','Hjælp med en tekst','Giv mig feedback på denne tekst: '],['chat','Lav en quiz','Lav en quiz om ']];
 $('#gcPrompts').innerHTML=prompts.map(([icon,label,text])=>`<button type="button" data-gc-prompt="${esc(text)}">${trainingHubIcon(icon)}${esc(label)}</button>`).join('');
 return `<div class="gc-welcome"><span class="gc-welcome-icon">${subject?trainingSubjectIcon(subject):ico('spark')}</span><h2>${esc(heading)}</h2>${subject?`<p title="${esc(books.join(' · '))}">Svarene bygger kun på ${books.length===1?'din iBog · '+esc(books[0]):'dine iBøger i faget'}</p>`:''}</div>`;
}
function generalChatPage(){
 gcReadDrafts();
 if(!$('#gcRoot')?.isConnected){
  gcState.epoch++;
  $('#content').innerHTML=`<div class="gc-shell" id="gcRoot">
<button type="button" id="gcCurtain" aria-label="Luk sidepanel" hidden></button>
<aside class="gc-rail" id="gcRail" aria-label="Dine samtaler">
 <div class="gc-rail-heading"><strong>Chat</strong><button type="button" class="gc-tool" data-gc-hide aria-label="Skjul sidepanel" title="Skjul sidepanel">${trainingHubIcon('sidebar')}</button></div>
 <label class="gc-search" data-no-word-help>${trainingHubIcon('search')}<input type="search" id="gcSearch" placeholder="Søg i samtaler" aria-label="Søg i samtaler efter titel eller fag" autocomplete="off"></label><button type="button" class="gc-new" data-gc-new>${trainingHubIcon('compose')}<span>Ny chat</span><kbd>⌘⇧O</kbd></button><div class="gc-rail-scroll">
 <section class="gc-training" id="gcTraining"><div class="gc-training-head">
  <button type="button" class="gc-training-open" data-gc-training>Træning</button>
  <button type="button" class="gc-training-toggle" data-gc-training-toggle aria-controls="gcProjects" aria-label="Vis eller skjul træningsfag">${trainingHubIcon('chevron')}</button>
 </div><nav id="gcProjects" aria-label="Træningsfag"></nav></section>
 <div class="gc-list-head"><h3 class="gc-list-title">Samtaler</h3><button type="button" class="gc-tool gc-delete-all" id="gcDeleteAll" data-gc-delete-all title="Slet alle samtaler" aria-label="Slet alle samtaler" hidden>${gcIcon('trash')}</button></div><nav class="gc-list" id="gcList" aria-label="Samtaler"></nav>
</div></aside>
<section class="gc-main">
<header class="gc-bar"><button type="button" class="gc-tool" id="gcRailToggle" aria-controls="gcRail" aria-label="Vis eller skjul sidepanel">${trainingHubIcon('sidebar')}</button><strong id="gcTitle"></strong><span id="gcModel"></span><button type="button" class="gc-tool" data-gc-new title="Ny chat" aria-label="Ny chat">${trainingHubIcon('compose')}</button></header>
<div class="gc-stage"><div class="gc-scroll" id="gcScroll"><div class="gc-column" id="gcThread"></div></div>
<form class="gc-composer" id="gcForm" autocomplete="off"><div class="gc-column"><div class="gc-tray" id="gcTray" hidden></div><button type="button" class="gc-tool" id="gcJump" title="Gå til seneste besked" aria-label="Gå til seneste besked" hidden>${gcIcon('up')}</button><div class="gc-box"><textarea id="gcInput" rows="1" title="Enter sender · Shift+Enter giver ny linje" aria-label="Skriv en besked" placeholder="Skriv en besked …"></textarea><div class="gc-controls"><button type="button" class="gc-attach" data-gc-attach title="Vedhæft billeder eller filer" aria-label="Vedhæft billeder eller filer">${gcIcon('clip')}</button><button type="button" class="gc-subject" id="gcSubject" data-gc-subject-menu aria-haspopup="menu"></button><button type="button" class="gc-web" id="gcWeb" data-gc-web></button><input type="file" id="gcFile" multiple hidden accept="image/png,image/jpeg,image/gif,image/webp,.pdf,.docx,.pptx,.xlsx,.txt,.md,.csv"><button type="submit" class="gc-send" id="gcSend" aria-label="Send">${gcIcon('up')}</button></div></div><div id="gcPrompts"></div></div><div class="gc-menu" id="gcMenu" role="menu" hidden></div><p class="gc-foot" id="gcFoot"></p></form></div></section></div>`;
  const root=$('#gcRoot');
  root.addEventListener('click',gcClick);
  gcRail();
  const media=window.matchMedia('(max-width: 820px)');
  const resizeRail=()=>gcRail();
  media.addEventListener('change',resizeRail);
  gcState.releaseRail=()=>media.removeEventListener('change',resizeRail);
  $('#gcSearch').oninput=()=>{gcState.renaming='';gcPaintList()};
  gcShowProjects(trainingStored('chat-projects-open',true));
  gcTrainingProjects();
  trainingLoadIndex(true).then(()=>{if(root.isConnected)gcTrainingProjects()}).catch(()=>{});
  root.addEventListener('keydown',gcKey);
  root.addEventListener('input',gcTestInput);
  $('#gcForm').onsubmit=event=>{event.preventDefault();gcSend()};
  const input=$('#gcInput');
  input.oninput=()=>{gcState.drafts.set(gcState.active||'',input.value);gcKeepDrafts();gcResize()};
  $('#gcScroll').addEventListener('scroll',event=>{
   const box=event.currentTarget;
   if(!box.isConnected)return; // A queued scroll can arrive after navigating away.
   gcScrollState();
  },{passive:true});
  input.value=gcState.drafts.get(gcState.active||'')||'';gcResize();
  $('#gcFile').onchange=event=>{gcAttach([...event.target.files]);event.target.value=''};
  // ⌘V of a screenshot, or files dropped anywhere on the conversation, go along with the next message.
  root.addEventListener('paste',event=>{if(event.target.closest?.('[data-gc-rename-input]'))return;const files=[...(event.clipboardData?.files||[])];if(!files.length)return;event.preventDefault();gcAttach(files)});
  root.addEventListener('dragover',event=>{if([...(event.dataTransfer?.types||[])].includes('Files')){event.preventDefault();event.dataTransfer.dropEffect='copy';root.classList.add('gc-dropping')}});
  root.addEventListener('dragleave',event=>{if(!root.contains(event.relatedTarget))root.classList.remove('gc-dropping')});
  root.addEventListener('drop',event=>{root.classList.remove('gc-dropping');const files=[...(event.dataTransfer?.files||[])];if(!files.length)return;event.preventDefault();gcAttach(files)});
  gcPaintTray();
  gcPaintList();gcPaintThread(true);gcLoadList();
  if(gcState.active)gcOpen(gcState.active,{focus:false});else setTimeout(()=>$('#gcInput')?.focus({preventScroll:true}),0);
 }else{gcPaintList();gcPaintThread()}
}
function generalChatLeave(){gcState.releaseRail?.();document.querySelector('.gc-zoom')?.remove();gcState.epoch++;clearTimeout(gcState.timer);gcState.timer=null;gcState.renaming='';gcState.menu=false}
// The subject the field writes in: the open conversation's, else the one chosen for a new conversation.
function gcSubject(){return gcState.active?(gcState.chat?.id===gcState.active?gcState.chat.subject||'':gcState.chats?.find(chat=>chat.id===gcState.active)?.subject||''):gcState.newSubject}
// Pictures and files waiting in the field for the next message. A picture is made at most 2560 px wide and sent as
// PNG (as in the module chat); a file is sent as it is. The server checks both again.
const GC_FILE_KINDS={pdf:'PDF',docx:'Word',pptx:'PowerPoint',xlsx:'Excel',txt:'Tekst',md:'Tekst',csv:'CSV'};
const GC_MAX_BYTES=60000000,GC_MAX_FILE_BYTES=50000000;
function gcAttachedBytes(files){return files.reduce((sum,item)=>sum+item.size,0)}
async function gcPictureData(file){
 const bitmap=await createImageBitmap(file).catch(()=>{throw Error((file.name||'Billedet')+' kan ikke læses som billede. Gem det som PNG eller JPG, og prøv igen.')}),scale=Math.min(1,2560/Math.max(bitmap.width,bitmap.height));
 const canvas=document.createElement('canvas');canvas.width=Math.max(1,Math.round(bitmap.width*scale));canvas.height=Math.max(1,Math.round(bitmap.height*scale));
 canvas.getContext('2d').drawImage(bitmap,0,0,canvas.width,canvas.height);bitmap.close?.();
 const blob=await new Promise((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(Error('Billedet kunne ikke læses')),'image/png'));
 if(blob.size>10000000)throw Error('Billedet er for stort. Tag et mindre udsnit.');
 const data=await gcBase64(blob);return {data,size:blob.size,url:'data:'+blob.type+';base64,'+data};
}
function gcBase64(blob){return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]);reader.onerror=()=>reject(Error('Filen kunne ikke læses'));reader.readAsDataURL(blob)})}
// A file that is never read to the end (one still in iCloud, with no net) is told after a minute, so Send does not wait for good.
function gcInTime(work,name){return new Promise((resolve,reject)=>{const limit=setTimeout(()=>reject(Error(name+' blev ikke læst færdig. Prøv igen.')),60000);work.then(resolve,reject).finally(()=>clearTimeout(limit))})}
// gcAttach.reading: the message being written -> the work of reading what is put in it, so Send can wait for it (gcSend).
async function gcAttach(files){
 const draft=gcState.attached,reading=gcAttach.reading||(gcAttach.reading=new Map()),before=reading.get(draft),work=gcAttachRead(draft,files).then(async whole=>await before!==false&&whole);
 reading.set(draft,work);await work;if(reading.get(draft)===work)reading.delete(draft);
 if(draft===gcState.attached){gcPaintTray();$('#gcInput')?.focus()}
}
// Tells whether every file could be read.
async function gcAttachRead(draft,files){
 let whole=true;
 for(const file of files){
  const picture=/^image\//.test(file.type),ext=(file.name.split('.').pop()||'').toLowerCase();
  try{
   if(picture){
    if(draft.filter(item=>item.picture).length>=6)throw Error('Sæt højst 6 billeder ind i én besked.');
    const made=await gcInTime(gcPictureData(file),file.name||'Billedet'),number=draft.filter(item=>item.picture).length+1;
    if(gcAttachedBytes(draft)+made.size>GC_MAX_BYTES)throw Error('Der er ikke plads til flere filer i denne besked.');
    draft.push({id:gcRequestId(),picture:true,name:'Billede '+number,...made});
   }else{
    if(!GC_FILE_KINDS[ext])throw Error(file.name+' kan ikke læses af chatten. Vedhæft PDF, Word, PowerPoint, Excel eller tekst.');
    if(draft.filter(item=>!item.picture).length>=5)throw Error('Vedhæft højst 5 filer i én besked.');
    if(file.size>GC_MAX_FILE_BYTES)throw Error(file.name+' er for stor. En fil må højst fylde 50 MB.');
    if(gcAttachedBytes(draft)+file.size>GC_MAX_BYTES)throw Error('Der er ikke plads til flere filer i denne besked.');
    draft.push({id:gcRequestId(),picture:false,name:file.name,kind:GC_FILE_KINDS[ext],size:file.size,data:await gcInTime(gcBase64(file),file.name)});
   }
  }catch(error){whole=false;toast(error.message||'Filen kunne ikke læses')}
 }
 return whole;
}
function gcFileChip(item,remove=''){
 return `<span class="gc-file">${gcIcon('doc')}<span><strong>${esc(item.name)}</strong><small>${esc(item.kind||'Fil')}</small></span>${remove}</span>`;
}
function gcPaintTray(){gcReady();
 const tray=$('#gcTray');if(!tray)return;
 tray.hidden=!gcState.attached.length;
 const close=id=>`<button type="button" class="gc-tray-remove" data-gc-unattach="${esc(id)}" aria-label="Fjern" title="Fjern">${ico('close')}</button>`;
 tray.innerHTML=gcState.attached.map(item=>item.picture?`<span class="gc-tray-picture"><img src="${esc(item.url)}" alt="${esc(item.name)}">${close(item.id)}</span>`:gcFileChip(item,close(item.id))).join('');
}
function gcWebOn(){return gcState.web&&!gcSubject()}
function gcSubjectBooks(name){return gcState.subjects.find(row=>row.name===name)?.books||[]}
function gcPaintSubject(){
 const button=$('#gcSubject'),menu=$('#gcMenu');if(!button||!menu)return;
 const web=$('#gcWeb');
 if(web){
  // The web is for free conversations: one bound to a subject answers from the books only.
  web.hidden=!!gcSubject();web.classList.toggle('gc-on',gcState.web);web.setAttribute('aria-pressed',String(gcState.web));
  web.innerHTML=`${gcIcon('globe')}<span>Nettet</span>`;web.title=gcState.web?'Svarene må søge og læse på nettet. Tryk for at slå det fra.':'Nettet er slået fra. Tryk for at lade svarene søge på nettet.';
 }
 const subject=gcSubject(),busy=!!(gcState.chat?.busy&&gcState.chat.id===gcState.active);
 button.innerHTML=`${ico(subject?'book':'chat')}<span>${esc(subject||'Frit')}</span><svg class="gc-caret" viewBox="0 0 24 24" aria-hidden="true"><path d="m7 10 5 5 5-5"/></svg>`;
 button.classList.toggle('gc-bound',!!subject);button.disabled=busy;button.setAttribute('aria-expanded',String(gcState.menu));
 button.title=subject?'Svarene bygger kun på dine bøger i '+subject:'Vælg et fag, så svarene bygger på fagets bøger';
 menu.hidden=!gcState.menu;
 if(!gcState.menu)return;
 const row=(name,title)=>`<button type="button" role="menuitemradio" aria-checked="${name===subject}" class="gc-menu-row${name===subject?' active':''}" data-gc-pick="${esc(name)}">${ico(name?'book':'chat')}<span><strong>${esc(title)}</strong></span>${name===subject?ico('check'):''}</button>`;
 // The names alone (16.12.2026), and only the student's own subjects; the one a conversation is already bound to stays.
 menu.innerHTML=`${row('','Frit')}${gcState.subjects.filter(item=>item.mine!==false||item.name===subject).map(item=>row(item.name,item.name)).join('')}${gcState.subjects.length?'':'<p class="gc-menu-note">Ingen fag har bøger i appen endnu. Forbind iBog under Forbindelser.</p>'}`;
 const rect=button.getBoundingClientRect(),bounds=$('#gcRoot').getBoundingClientRect();
 menu.style.left=Math.max(8,Math.min(rect.left-bounds.left,bounds.width-menu.offsetWidth-10))+'px';
 menu.style.bottom=(bounds.bottom-rect.top+6)+'px';
 menu.style.maxHeight=Math.min(440,Math.max(90,rect.top-bounds.top-18))+'px';
 // The subject chosen is in sight when the menu opens.
 menu.querySelector('.gc-menu-row.active')?.scrollIntoView?.({block:'nearest'});
}
async function gcPick(name){
 gcState.menu=false;
 if(!gcState.active){gcState.newSubject=name;try{localStorage.setItem('lectio-chat-subject',name)}catch{}gcPaintSubject();gcPaintThread(true);$('#gcInput')?.focus();return}
 const id=gcState.active;
 try{const chat=await gcApi('subject',{id,subject:name});if(id!==gcState.active)return;gcState.chat=chat;const item=gcState.chats?.find(row=>row.id===id);if(item)item.subject=chat.subject}
 catch(error){toast(error.message)}
 gcPaintList();gcPaintThread();$('#gcInput')?.focus();
}
function gcIcon(name){
 const paths={up:'<path d="M12 19V5M6 11l6-6 6 6"/>',stop:'<rect x="7" y="7" width="10" height="10" rx="2" fill="currentColor" stroke="none"/>',
  copy:'<rect x="9" y="9" width="11" height="11" rx="2.5"/><path d="M5 15V6.5A2.5 2.5 0 0 1 7.5 4H15"/>',pencil:'<path d="m4 20 4.5-1 10-10a2.1 2.1 0 0 0-3-3l-10 10L4 20z"/>',
  trash:'<path d="M5 7h14M10 11v6M14 11v6M7 7l1 12a2 2 0 0 0 2 2h4a2 2 0 0 0 2-2l1-12M9.5 7V4.5h5V7"/>',
  clip:'<path d="m20.5 11.5-8.3 8.3a5.3 5.3 0 0 1-7.5-7.5l8.6-8.6a3.5 3.5 0 0 1 5 5l-8.6 8.6a1.8 1.8 0 0 1-2.5-2.5l8-8"/>',
  globe:'<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3z"/>',
  doc:'<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
  retry:'<path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/>',
  play:'<path d="M8 5.5v13l11-6.5z" fill="currentColor" stroke="none"/>',
  link:'<path d="M10 14a4.5 4.5 0 0 0 6.4 0l3-3a4.5 4.5 0 0 0-6.4-6.4l-1 1"/><path d="M14 10a4.5 4.5 0 0 0-6.4 0l-3 3a4.5 4.5 0 0 0 6.4 6.4l1-1"/>'};
 return `<svg viewBox="0 0 24 24" aria-hidden="true">${paths[name]||''}</svg>`;
}
function gcResize(){gcReady();const input=$('#gcInput');if(input){input.style.height='auto';input.style.height=Math.min(240,Math.max(24,input.scrollHeight))+'px'}}
async function gcLoadList(){
 const epoch=gcState.epoch;
 try{const data=await gcApi('list');if(epoch!==gcState.epoch)return;gcState.chats=data.chats||[];gcState.model=data.model||'';gcState.subjects=data.subjects||[];gcState.listError='';if(gcState.newSubject&&!gcState.subjects.some(row=>row.name===gcState.newSubject&&row.mine!==false))gcState.newSubject='';gcForgetDrafts()}
 catch(error){if(epoch!==gcState.epoch)return;gcState.listError=error.message||'Samtalerne kunne ikke hentes.'}
 if(gcState.active&&gcState.chats&&!gcState.chats.some(chat=>chat.id===gcState.active))gcNew();
 // The welcome names the subjects and their books, which come with the list: drawn again once they are here.
 else if(!gcState.active&&!$('#gcThread .gc-live'))gcPaintThread(true);
 gcPaintList();gcPaintFoot();
}
function gcPaintList(){
 const list=$('#gcList');if(!list)return;
 // A name being written stands: an answer done meanwhile drew the old one over it. The list is drawn when it is saved.
 if(gcState.renaming&&list.querySelector('[data-gc-rename-input]')?.dataset.gcRenameInput===gcState.renaming)return;
 const bin=$('#gcDeleteAll');if(bin)bin.hidden=!gcState.chats?.length;
 if(gcState.listError){list.innerHTML=`<p class="gc-list-note">${esc(gcState.listError)}</p>`;return}
 if(!gcState.chats){list.innerHTML='<p class="gc-list-note">Henter samtaler …</p>';return}
 if(!gcState.chats.length){list.innerHTML='<p class="gc-list-note">Dine samtaler kommer til at stå her.</p>';return}
 const query=($('#gcSearch')?.value||'').trim().toLocaleLowerCase('da');
 const matches=gcState.chats.filter(chat=>[chat.title,chat.subject].some(value=>String(value||'').toLocaleLowerCase('da').includes(query)));
 if(!matches.length){list.innerHTML='<p class="gc-list-note">Ingen samtaler matcher søgningen.</p>';return}
 list.innerHTML=matches.map(chat=>{
  const active=chat.id===gcState.active;
  if(gcState.renaming===chat.id)return `<div class="gc-item active" data-no-word-help><input class="gc-rename" data-no-word-help data-gc-rename-input="${esc(chat.id)}" value="${esc(chat.title)}" aria-label="Samtalens navn" maxlength="80"></div>`;
  return `<div class="gc-item${active?' active':''}"><button type="button" class="gc-item-open" data-gc-open="${esc(chat.id)}" ${active?'aria-current="true"':''}>${chat.busy?'<span class="gc-item-busy" aria-label="Svarer"></span>':''}<span class="gc-item-text"><span>${esc(chat.title||'Ny chat')}</span>${chat.subject?`<small>${esc(chat.subject)}</small>`:''}</span></button><span class="gc-item-tools"><button type="button" class="gc-tool" data-gc-rename="${esc(chat.id)}" title="Omdøb" aria-label="Omdøb">${gcIcon('pencil')}</button><button type="button" class="gc-tool" data-gc-delete="${esc(chat.id)}" title="Slet" aria-label="Slet">${gcIcon('trash')}</button></span></div>`;
 }).join('');
 const field=list.querySelector('[data-gc-rename-input]');if(field&&document.activeElement!==field){field.focus();field.select()}
}
// The chapters an answer builds on, as a lesson shows its chapters: the book's cover, the chapter's name, and the
// book's own text folded out under it. The page is read when its card is opened, not for every answer shown. All of
// them are folded under one bar, "Bygger på", closed until it is pressed (20.12.2026, asked for: as a lesson's
// sections are opened), so the answer itself stays in sight.
function gcChapterKey(message,source){return JSON.stringify([message.id,source.url])}
function gcChapterHtml(message,source,index){
 const id='gcChapter-'+message.id+'-'+index,cover=/^\/assets\/[0-9a-f]{64}$/.test(source.cover||'')?source.cover:'',from=source.book?`<p class="module-source-from">${esc(source.book)}</p>`:'';
 const logo=cover?`<img class="module-book-logo module-book-cover" src="${esc(cover)}" alt="${esc(source.book||'Bogforside')}" decoding="async">`:`<span class="module-book-logo" aria-hidden="true">${ico('book')}</span>`;
 return `<article class="module-resource module-book-resource gc-chapter" data-gc-chapter="${esc(gcChapterKey(message,source))}" data-gc-url="${esc(source.url)}" data-gc-message="${esc(message.id)}" data-gc-title="${esc(source.title)}"><div class="module-resource-top"><div class="module-book-summary module-book-heading-toggle" data-gc-chapter-toggle><span class="module-book-icon">${logo}</span><div class="module-book-summary-content"><h4 class="module-book-title"><button type="button" class="module-book-reading-toggle" aria-controls="${esc(id)}" aria-expanded="false" aria-label="${esc('Vis bogens tekst: '+source.title)}"><span>${esc(source.title)}</span>${ico('arrow')}</button></h4>${from}</div></div></div><section id="${esc(id)}" class="module-inline-reading" hidden></section><div class="module-reading-origin" hidden><button type="button" class="module-origin-link" data-gc-source="${esc(source.url)}" data-gc-message="${esc(message.id)}">Se bogen i iBog</button></div></article>`;
}
function gcSourcesHtml(message){
 const sources=message.sources||[],gaps=message.gaps||[];if(!sources.length&&!gaps.length)return '';
 const bar=sources.length?`<details class="module-panel module-section-disclosure gc-basis" data-gc-basis="${esc(message.id)}"><summary class="module-section-summary" data-gc-basis-toggle><h3><span>Bygger på</span><small>${sources.length===1?'1 kapitel':sources.length+' kapitler'}</small>${moduleSectionPrompt()}</h3></summary><div class="gc-basis-list">${sources.map((source,index)=>gcChapterHtml(message,source,index)).join('')}</div></details>`:'';
 return `<div class="gc-sources">${bar}${gaps.length?`<p class="gc-gaps">Kunne ikke læses: ${esc(gaps.join('; '))}</p>`:''}</div>`;
}
// The book's page in its card, with what it has in a lesson: the book's bar in its own colour, figures that open
// large, the book's own links and full screen.
function gcFillChapter(card,data){
 const region=card.querySelector('.module-inline-reading'),title=card.dataset.gcTitle;
 region.innerHTML=ibogBar(data)+`<div class="module-theory-scroll" tabindex="0" role="region" aria-label="${esc('Bogindhold: '+title)}">${(data.items||[]).map(item=>`<article class="book-reading-section">${String(item.html).replace(/<img /g,'<img loading="lazy" decoding="async" ')}</article>`).join('')}</div>`;
 paintBookColor(region,data.cover);
 const reader=region.querySelector('.module-theory-scroll');
 reader.querySelectorAll('img').forEach(img=>{img.tabIndex=0;img.setAttribute('role','button');img.setAttribute('aria-label','Se figur i stor størrelse');img.onclick=()=>showImageViewer(img);img.onkeydown=event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();showImageViewer(img)}}});
 bindBookLinks(reader,card.dataset.gcUrl);
 region.classList.remove('fullscreen-host');makeFullscreenable(region);
 card.dataset.gcLoaded='1';
}
async function gcLoadChapter(card){
 const key=card.dataset.gcChapter,region=card.querySelector('.module-inline-reading');
 if(card.dataset.gcLoaded||card.dataset.gcLoading)return;
 const kept=gcState.readings.get(key);if(kept)return gcFillChapter(card,kept);
 card.dataset.gcLoading='1';region.setAttribute('aria-busy','true');region.innerHTML='<p class="module-reading-status" role="status">Henter kapitlet …</p>';
 try{
  const data=await gcApi('read-source',{id:gcState.active,message_id:card.dataset.gcMessage,url:card.dataset.gcUrl},120000);
  gcState.readings.set(key,data);if(gcState.readings.size>30)gcState.readings.delete(gcState.readings.keys().next().value);
  // Painted again while it was read: the card that stands there now asks for it itself.
  if(card.isConnected)gcFillChapter(card,data);
 }catch(error){
  if(card.isConnected)region.innerHTML=`<p class="module-reading-status" role="alert">${esc(error.message||'Kapitlet kunne ikke vises.')} <button type="button" class="btn" data-gc-chapter-again>Prøv igen</button></p>`;
 }finally{delete card.dataset.gcLoading;region.removeAttribute('aria-busy')}
}
function gcShowChapter(card,open,gently=true){
 const button=card.querySelector('.module-book-reading-toggle'),key=card.dataset.gcChapter;
 button.setAttribute('aria-expanded',String(open));button.setAttribute('aria-label',(open?'Skjul':'Vis')+' bogens tekst: '+card.dataset.gcTitle);
 if(open){gcState.openChapters.add(key);gcLoadChapter(card)}else gcState.openChapters.delete(key);
 foldBookReading(card.querySelector('.module-inline-reading'),card.querySelector('.module-reading-origin'),open,gently);
}
// A message drawn again (another conversation was shown meanwhile) has its opened chapters open as they were.
function gcKeepChapters(thread){
 for(const bar of thread.querySelectorAll('[data-gc-basis]'))if(gcState.openSources.has(bar.dataset.gcBasis)&&!bar.open)bar.open=true;
 if(!gcState.openChapters.size)return;
 for(const card of thread.querySelectorAll('[data-gc-chapter]'))if(gcState.openChapters.has(card.dataset.gcChapter)&&card.querySelector('.module-inline-reading').hidden)gcShowChapter(card,true,false);
}
// A book figure an answer shows: the book's own picture file, whole (never cut or scaled up), on a white sheet so a
// figure drawn for a white page reads the same in dark mode. A press shows it in full size.
function gcFigureUrl(file){return '/api/chat-figure/'+encodeURIComponent(token)+'/'+encodeURIComponent(file)}
// A formula as the book has it: its own picture (saved at double size) in the running text, inside the book's edge.
// Without src: a screen that is not Retina would take that as the plain size and show the formula twice as large.
function gcFormulaImage(file,text){const src=gcFigureUrl(file);return `<img class="gc-formula" srcset="${esc(src)} 2x" alt="${esc(text||'Formel fra bogen')}" decoding="async">`}
function gcFigureHtml(figure){
 if(figure.formula)return `<div class="gc-book is-formula" role="group" aria-label="Formel fra bogen"><div class="gc-book-text">${gcFormulaImage(figure.file)}</div></div>`;
 const src=gcFigureUrl(figure.file),where=[figure.book,figure.chapter].filter(Boolean).join(' · ');
 return `<figure class="gc-figure"><button type="button" class="gc-figure-frame" data-gc-zoom="${esc(src)}" data-gc-zoom-caption="${esc(figure.caption||'')}" aria-label="Vis figuren i fuld størrelse"><img src="${esc(src)}" alt="${esc(figure.caption||'Figur fra bogen')}" decoding="async"></button><figcaption>${figure.caption?`<strong>${esc(figure.caption)}</strong>`:''}${where?`<span>${esc(where)}</span>`:''}${figure.credit?`<span>${esc(figure.credit)}</span>`:''}</figcaption></figure>`;
}
// One of the book's own boxes (a definition, a fact, a table), word for word, with the book's edge. Its markup is the
// server's (book_boxes.clean_box): plain reading markup without links, pictures or attributes.
function gcBoxHtml(box,several){
 let html=box.html;
 (box.formulas||[]).forEach((formula,index)=>{html=html.split(formula.html).join(`\u0000${index}\u0000`)});
 html=html.replace(/\u0000(\d+)\u0000/g,(mark,index)=>{const formula=box.formulas[index];return gcFormulaImage(formula.file,formula.html.replace(/<[^>]+>/g,'').replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&amp;/g,'&'))});
 const where=several?[box.book,box.chapter].filter(Boolean).join(' · '):'';
 return `<div class="gc-book${box.kind==='tabel'?' is-table':''}" role="group" aria-label="Fra bogen${box.title?': '+esc(box.title):''}">${box.title?`<strong class="gc-book-title">${esc(box.title)}</strong>`:''}<div class="gc-book-text" lang="da">${html}</div>${where?`<small>${esc(where)}</small>`:''}</div>`;
}
// The answer's text with its figures and boxes where the AI put them ([F2] or [B2] alone on a line).
function gcAnswerHtml(text,figures){
 const table=new Map((figures||[]).map(figure=>[figure.id,figure])),several=new Set((figures||[]).filter(row=>row.html).map(row=>row.url)).size>1,out=[];let chunk=[];
 const flush=()=>{if(chunk.join('').trim())out.push(gcMarkup(chunk.join('\n')));chunk=[]};
 for(const line of String(text||'').split('\n')){
  const id=line.trim().match(/^\[([FB]\d{1,2})\]$/)?.[1];
  if(id){flush();const row=table.get(id);if(row)out.push(row.html?gcBoxHtml(row,several):gcFigureHtml(row));continue}
  chunk.push(line);
 }
 flush();return out.join('');
}
// Copied, a box is its words and a figure its caption.
function gcCopyText(message){
 const table=new Map((message?.figures||[]).map(row=>[row.id,row]));
 return withoutSourceCodes(message?.content||'').replace(/^[ \t]*\[([FB]\d{1,2})\][ \t]*$/gm,(line,id)=>{const row=table.get(id);return row?row.html?[row.title,row.text].filter(Boolean).join('\n'):row.caption||'':''});
}
function gcZoom(src,caption){
 document.querySelector('.gc-zoom')?.remove();
 const layer=document.createElement('div');layer.className='gc-zoom';layer.setAttribute('role','dialog');layer.setAttribute('aria-label',caption||'Figur');
 layer.innerHTML=`<img src="${esc(src)}" alt="${esc(caption||'Figur fra bogen')}">${caption?`<p>${esc(caption)}</p>`:''}<button type="button" class="gc-zoom-close" aria-label="Luk">${ico('close')}</button>`;
 const close=()=>{layer.remove();document.removeEventListener('keydown',key,true)};
 const key=event=>{if(event.key==='Escape'){event.preventDefault();event.stopPropagation();close()}};
 layer.addEventListener('click',close);document.addEventListener('keydown',key,true);document.body.append(layer);
}
// A file an answer made, as a lesson shows its files: the program's icon, the name and "Åbn". It opens inside the app
// (pages, slides or sheets) with "Åbn i Word" and the like in that window; a PowerPoint also folds its slides out here.
const GC_MADE={word:'Word',powerpoint:'PowerPoint',excel:'Excel'};
function gcMadeHtml(message){
 const made=message.made||[];if(!made.length)return '';
 return `<div class="gc-made-list">${made.map(item=>{
  const format=GC_MADE[item.kind]||'Fil',slides=format==='PowerPoint',title=materialDisplayTitle({title:item.name},format),action=slides?'Vis slides':'Åbn';
  return `<article class="module-resource module-file-resource gc-made${slides?' module-presentation-resource':''}"><button type="button" class="module-task-file module-material-file${slides?' module-presentation-file':''}" data-gc-file="${esc(item.path)}" data-gc-kind="${esc(format)}" data-gc-name="${esc(title)}" aria-label="${esc(action+' '+title)}">${bookFormatIcon(format)}<span class="module-task-file-copy"><strong>${esc(title)}</strong></span>${slides?'':`<span class="module-task-file-action"><span>${action}</span> ${ico('arrow')}</span>`}</button>${slides?presentationExpandControl(title):''}<button type="button" class="gc-made-reveal" data-gc-reveal="${esc(item.path)}">Vis i Finder</button></article>`;
 }).join('')}</div>`;
}
function gcMadeSource(path){const body={id:gcState.active,path};return {preview:['general-chat',{action:'preview-file',...body}],open:['general-chat',{action:'open-file',...body}]}}
// The slides are asked for once, also when the window draws them again after an error.
function gcMadeSlides(source){let request=null;return ()=>request||=api(...source.preview,300000).catch(error=>{request=null;throw error})}
async function gcOpenMade(button){
 const {gcFile:path,gcKind:format,gcName:title}=button.dataset,source=gcMadeSource(path);
 if(format==='Word')return showDocumentPreview('','',title,{...source,format});
 if(format==='Excel')return showSpreadsheetPreview(title,source);
 if(format==='PowerPoint')return showPresentation('',path,gcMadeSlides(source),source.open);
 try{await api(...source.open)}catch(error){toast(error.message)}
}
function gcExpandSlides(toggle){
 const card=toggle.closest('.gc-made'),viewer=card.querySelector('[data-inline-slides]'),file=card.querySelector('[data-gc-file]'),open=viewer.hidden;
 viewer.hidden=!open;toggle.setAttribute('aria-expanded',String(open));
 toggle.setAttribute('aria-label',(open?'Skjul slides: ':'Vis slides her: ')+(toggle.dataset.slidesTitle||'PowerPoint'));
 if(open&&!viewer._request)mountPresentation(viewer,'',file.dataset.gcFile,gcMadeSlides(gcMadeSource(file.dataset.gcFile)));
}
// A quick test --------------------------------------------------------------------------------------------------------
// The questions an answer gave (message.test), one at a time on a card as in Træning's Spansk: the numbered steps, what
// to do on the left and the field on the right, "Tjek svar", what is wrong with a way on, and "Næste opgave". The
// exercises themselves are Træning's own (trainingExerciseHtml and trainingOptionsHtml, through trainingGuest); the server
// checks the answers (lectio_core/ai/chat_tests.py) and gives the right one only when the question is closed.
// view: at (the question on the card), hints (those whose help is open), sent ({number: the answer being checked}), error.
const GC_TEST_LABELS={choice:'Vælg svar',fill:'Udfyld hullerne',order:'Sæt i rækkefølge',match:'Forbind par',write:'Skriv selv'};
function gcTestClosed(question){return question.verdict==='correct'||!!question.skipped}
function gcTestView(message){
 let view=gcState.tests.get(message.id);
 if(!view){
  const open=message.test.questions.findIndex(question=>!gcTestClosed(question));
  view={at:open<0?message.test.questions.length-1:open,hints:new Set(),sent:{},error:''};gcState.tests.set(message.id,view);
 }
 return view;
}
function gcTestMessage(id){return gcState.chat?.id===gcState.active?gcState.chat?.messages?.find(message=>message.id===id&&message.test)||null:null}
// The question as the message Træning's exercises are drawn from.
function gcTestCard(message,view){
 const question=message.test.questions[view.at],sent=view.sent[view.at],waiting=!!question.checking||sent!==undefined,closed=gcTestClosed(question),open=!closed&&!waiting;
 const card={id:'gct-'+message.id+'-'+view.at,role:'assistant',content:question.prompt||''};
 // Passed by: the right answer stands in the exercise itself.
 const values=waiting?sent:question.skipped?question.answer_values:question.values,wrong=open&&question.values!==undefined;
 if(question.kind==='choice')return {...card,options:question.options,choiceState:{open,...(open?{}:{chosen:values}),...(wrong?{wrong:question.values}:{}),...(closed&&values!==undefined?{verdict:'correct'}:{})}};
 const marks=question.skipped&&Array.isArray(values)?values.map(()=>true):question.marks||[];
 return {...card,exercise:{kind:question.kind,left:question.left||[],right:question.right||[]},exerciseState:{open,
  ...(!open&&Array.isArray(values)?{answered:{values,...(waiting?{}:{marks})}}:{}),
  ...(wrong?question.kind==='write'?{previous:question.values}:{previousValues:{values:question.values,marks:question.marks||[]}}:{})}};
}
function gcTestMissHtml(question){
 const title=question.title||(question.kind==='choice'?`«${question.options[question.values]}» passer ikke her`:question.verdict==='partial'?'Næsten rigtigt':'Ikke rigtigt endnu');
 // The student's own words stay in sight, also when the blank is open to be filled again.
 let at=0;
 const rows=question.kind!=='fill'||!question.marks?.length?[]:question.left.map(text=>{const count=trainingFillParts(text).length-1,said={text,values:question.values.slice(at,at+count),right:question.marks.slice(at,at+count)};at+=count;return said}).filter(said=>said.right.includes(false));
 return `<section class="pd-review is-sentence tr-desk-miss" role="status" aria-label="Det kan du rette"><article class="pd-review-step is-fix"><p class="pd-review-kind"><span class="pd-review-icon" aria-hidden="true">!</span><span>Det kan du rette</span></p><h4>${esc(title)}</h4>${rows.map(said=>`<p class="pd-review-sentence">${trainingStepSaid(said)}</p>`).join('')}${question.feedback?`<p class="pd-review-explain">${trainingInlineMarkup(question.feedback)}</p>`:''}</article></section>`;
}
function gcTestDoneHtml(question){
 const text=value=>value?`<p>${trainingInlineMarkup(value)}</p>`:'';
 if(!question.skipped)return `<div class="pd-feedback is-right" role="status"><strong>Rigtigt!</strong>${text(question.feedback||question.why)}</div>`;
 const answer=question.kind==='write'||question.answer_values===undefined?(question.answer||[]).join('\n'):'';
 return `<div class="pd-feedback is-own tr-desk-right" role="status"><strong>${question.kind==='write'&&answer?'Sådan kan den løses':question.answer?'Det rigtige svar':'Sprunget over'}</strong>${text(answer)}${text(question.why)}</div>`;
}
function gcTestHtml(message){
 const view=gcTestView(message),{intro,questions}=message.test,question=questions[view.at],card=gcTestCard(message,view),open=!!(card.choiceState||card.exerciseState).open,closed=gcTestClosed(question);
 const word=item=>item.skipped?', sprunget over':item.verdict?', '+({correct:'rigtig',partial:'næsten rigtig',wrong:'ikke rigtig'})[item.verdict]:'';
 const steps=questions.map((item,index)=>{const done=item.verdict==='correct',here=index===view.at,label=`Opgave ${index+1}${word(item)}`;
  return `<button type="button" class="pd-free-step${here?' is-now':''}${done?' is-done':item.verdict||item.skipped?' is-over':''}" data-gc-test-go="${index}"${here?' aria-current="step"':''} title="${label}" aria-label="${label}">${done&&!here?'✓':index+1}</button>`}).join('');
 const answered=questions.filter(item=>item.verdict&&!item.skipped).length,rights=questions.filter(item=>item.verdict==='correct').length,all=questions.every(gcTestClosed);
 const exercise=trainingGuest(card,()=>card.options?trainingOptionsHtml(card,card.options):trainingExerciseHtml(card,card.exercise));
 const written=view.sent[view.at]??question.values,given=question.kind==='write'&&!open&&!question.skipped&&written?`<p class="pd-review-sentence gc-test-given">${esc(written)}</p>`:'';
 const hinted=view.hints.has(view.at),help=open&&question.hint&&question.hint!==question.feedback;
 const tools=open?`<div class="tr-message-tools">${help?`<button type="button" class="pd-button is-quiet" data-gc-test-hint aria-expanded="${hinted}">Hjælp</button>`:''}<button type="button" class="pd-button is-quiet" data-gc-test-skip>${trainingHubIcon('arrow')}<span>Spring over</span></button></div>`:'';
 const wait=!open&&!closed?`<p class="gc-test-wait" role="status">${typeof thinkDots==='function'?thinkDots('claude-sonnet-5-5'):''}<span>Tjekker svaret …</span></p>`:'';
 return `<header class="tr-desk-head"><div class="pd-free-steps" role="group" aria-label="Opgaverne i testen">${steps}</div>${answered?`<span class="pd-free-count" title="Rigtige ud af dem, du har svaret på">${rights}/${answered} rigtige</span>`:''}</header>`+
  `<div class="training-assistant-content is-task tr-desk${open?'':' is-done'}"><div class="tr-desk-task"><div class="tr-exercise-title"><span>${GC_TEST_LABELS[question.kind]}</span></div>${intro?`<div class="training-message-copy gc-test-intro">${trainingMarkup(intro)}</div>`:''}<div class="training-message-copy">${trainingMarkup(question.prompt||'')}</div></div>`+
  `<div class="tr-desk-work">${open&&question.verdict?gcTestMissHtml(question):''}${exercise}${given}${wait}${closed?gcTestDoneHtml(question):''}${open&&help&&hinted?`<p class="pd-feedback is-own">${trainingInlineMarkup(question.hint)}</p>`:''}${view.error?`<p class="gc-error" role="alert">${esc(view.error)}</p>`:''}${tools}</div></div>`+
  (closed?`<div class="tr-desk-nav tr-desk">${all?`<p class="gc-test-end" role="status">Testen er færdig: ${rights} af ${questions.length} rigtige.</p>`:'<button type="button" class="pd-button" data-gc-test-next>Næste opgave →</button>'}</div>`:'');
}
// The test is drawn in its own place in the message, only when something in it has changed: what is being written in
// it stays while the conversation around it is drawn again.
function gcPaintTest(message){
 const slot=$('#gcThread')?.querySelector(`[data-gc-test="${message.id}"]`);if(!slot)return;
 const view=gcTestView(message),key=JSON.stringify([message.test,view.at,[...view.hints],view.sent,view.error]);
 if(slot._key===key)return;
 slot.innerHTML=gcTestHtml(message);slot._key=key;
}
function gcPaintTests(){for(const message of gcState.chat?.messages||[])if(message.test)gcPaintTest(message)}
// The field is ready to write in, and the top of the test is in sight: the thread follows its end, which would leave
// what is said about an answer above the window.
function gcTestFocus(id){
 const slot=$('#gcThread')?.querySelector(`[data-gc-test="${id}"]`),box=$('#gcScroll');if(!slot||!box)return;
 slot.querySelector('.tr-desk-work :is(input:not(:disabled),textarea,[data-gc-test-next]),.tr-desk-nav button')?.focus({preventScroll:true});
 const over=box.getBoundingClientRect().top+14-slot.getBoundingClientRect().top;
 if(over>0){box.scrollTop-=over;gcScrollState()}
}
async function gcTestCall(message,action,number,body={}){
 const view=gcTestView(message),id=gcState.active,epoch=gcState.epoch;
 view.error='';gcPaintTest(message);
 try{
  const chat=await gcApi(action,{id,message_id:message.id,question:number,...body},180000);
  delete view.sent[number];
  // Tried again: what was right goes back in the exercise, and what was wrong is taken out.
  trainingExerciseDraft('gct-'+message.id+'-'+number).prefilled=false;
  if(epoch!==gcState.epoch||id!==gcState.active)return;
  gcState.chat=chat;gcPaintThread();if(view.at===number)gcTestFocus(message.id);
 }catch(error){
  delete view.sent[number];if(view.at===number)view.error=error.message||'Svaret kunne ikke tjekkes.';
  if(epoch===gcState.epoch&&id===gcState.active){const now=gcTestMessage(message.id);if(now)gcPaintTest(now)}
 }
}
function gcTestAnswer(message,values){
 const view=gcTestView(message),number=view.at,question=message.test.questions[number];
 if(gcTestClosed(question)||question.checking||view.sent[number]!==undefined)return;
 view.sent[number]=values;gcTestCall(message,'test-answer',number,{values});
}
function gcTestClick(event,slot){
 const message=gcTestMessage(slot.dataset.gcTest),find=selector=>event.target.closest(selector);if(!message)return;
 const view=gcTestView(message),questions=message.test.questions,go=find('[data-gc-test-go]');
 if(go||find('[data-gc-test-next]')){
  // On to the next one that is not done, from here and round.
  const order=questions.map((_,index)=>(view.at+1+index)%questions.length);
  view.at=go?Number(go.dataset.gcTestGo):order.find(index=>!gcTestClosed(questions[index]))??view.at;view.error='';
  gcPaintTest(message);gcTestFocus(message.id);return;
 }
 if(find('[data-gc-test-hint]')){if(!view.hints.delete(view.at))view.hints.add(view.at);gcPaintTest(message);slot.querySelector('[data-gc-test-hint]')?.focus({preventScroll:true});return}
 if(find('[data-gc-test-skip]'))return gcTestCall(message,'test-skip',view.at);
 const option=find('[data-training-option]');if(option)return option.disabled?undefined:gcTestAnswer(message,Number(option.dataset.trainingOption));
 const card=gcTestCard(message,view);
 trainingGuest(card,()=>trainingExerciseClick(event,slot,(text,answer)=>gcTestAnswer(message,answer?answer.values:text)));
}
function gcTestInput(event){
 const message=gcTestMessage(event.target.closest?.('[data-gc-test]')?.dataset.gcTest);
 if(message)trainingGuest(gcTestCard(message,gcTestView(message)),()=>trainingExerciseInput(event));
}
// Enter goes on as in Træning: to the next blank, and from the last one (or a written answer) it checks.
function gcTestKey(event){
 const field=event.target,box=field.closest('[data-training-exercise]');
 if(event.key!=='Enter'||event.isComposing||!box)return;
 if(field.dataset.trainingWrite!==undefined&&!event.shiftKey){event.preventDefault();box.querySelector('[data-training-write-send]')?.click()}
 if(field.dataset.trainingBlank!==undefined){event.preventDefault();const fields=[...box.querySelectorAll('[data-training-blank]')],next=fields[fields.indexOf(field)+1];if(next)next.focus();else box.querySelector('[data-training-fill-send]')?.click()}
}
function gcTestText(test){
 return [test.intro,...test.questions.map((question,index)=>[`${index+1}. ${question.prompt||''}`.trim(),...(question.options||question.left||[]).map(text=>'- '+text)].join('\n'))].filter(Boolean).join('\n\n');
}
function gcMessageHtml(message,index,list){
 if(message.role==='user'){
  const chat=gcState.chat?.id||'',pictures=(message.pictures||[]).map(item=>{const src=item.url||gcPictureUrl(chat,item.path);return `<button type="button" class="gc-own-picture" data-gc-zoom="${esc(src)}" data-gc-zoom-caption="${esc(item.name)}" aria-label="Vis ${esc(item.name)} i fuld størrelse"><img src="${esc(src)}" alt="${esc(item.name)}" decoding="async"></button>`}).join('');
  const files=(message.files||[]).map(item=>gcFileChip(item)).join('');
  const videos=gcUrls(message.content).map(gcYoutubeId).filter(Boolean).slice(0,3).map(id=>gcVideoHtml({id,title:'YouTube-video'})).join('');
  const actions=message.id&&message.id!=='local'&&message.content?`<div class="gc-msg-tools"><button type="button" class="gc-tool" data-gc-copy="${esc(message.id)}" title="Kopiér" aria-label="Kopiér beskeden">${gcIcon('copy')}</button><button type="button" class="gc-tool" data-gc-reuse="${esc(message.id)}" title="Brug teksten igen" aria-label="Brug teksten igen">${gcIcon('pencil')}</button></div>`:'';
  return `<div class="gc-msg gc-user">${pictures||files?`<div class="gc-own">${pictures}${files}</div>`:''}${message.content?`<div class="gc-bubble">${gcLinked(esc(message.content))}</div>`:''}${videos?`<div class="gc-own-videos">${videos}</div>`:''}${actions}</div>`;
 }
 return `<div class="gc-msg gc-ai"><div class="gc-text">${gcAnswerHtml(message.content,message.figures)}</div>${message.test?`<div class="gc-test" data-gc-test="${esc(message.id)}"></div>`:''}${gcMadeHtml(message)}${(message.videos||[]).map(gcVideoHtml).join('')}${gcLinksHtml(message)}${gcSourcesHtml(message)}<div class="gc-msg-tools"><button type="button" class="gc-tool" data-gc-copy="${esc(message.id)}" title="Kopiér" aria-label="Kopiér svaret">${gcIcon('copy')}</button><button type="button" class="gc-tool gc-again" data-gc-retry title="Lav svaret igen" aria-label="Lav svaret igen">${gcIcon('retry')}</button>${message.model?`<span class="gc-msg-model">${esc(gcModelName(message.model))}${message.stopped?' · stoppet':''}</span>`:''}</div></div>`;
}
// The pictures standing in the thread, kept over a repaint: made anew at every step of the answer, a figure went blank
// and came back, and the words under it jumped. A picture that is moved into the new text is not loaded again.
function gcKeepPictures(root){
 const kept=[...root.querySelectorAll('.gc-figure img,.gc-formula')].filter(img=>img.complete&&img.naturalWidth);
 const key=img=>img.getAttribute('srcset')||img.getAttribute('src');
 return ()=>{for(const img of root.querySelectorAll('.gc-figure img,.gc-formula')){if(kept.includes(img))continue;const at=kept.findIndex(old=>!old.isConnected&&key(old)===key(img)&&old.alt===img.alt);if(at>=0)img.replaceWith(kept.splice(at,1)[0])}};
}
// The answer being written stays the same element while it grows, so it does not fade in again at every step.
function gcPaintTail(html){
 const tail=$('#gcTail'),live=tail.querySelector('.gc-live'),next=document.createElement('template');next.innerHTML=html;
 const fresh=next.content.querySelector('.gc-live');
 if(!live||!fresh){tail.innerHTML=html;return}
 const text=live.querySelector('.gc-text'),written=fresh.querySelector('.gc-text');
 if(text&&written){if(text.innerHTML!==written.innerHTML)text.innerHTML=written.innerHTML}
 else if(written)live.prepend(written);else text?.remove();
 const line=live.querySelector('.gc-thinking'),now=fresh.querySelector('.gc-thinking');if(line.innerHTML!==now.innerHTML)line.replaceWith(now);
}
function gcPaintThread(reset=false){
 const thread=$('#gcThread'),root=$('#gcRoot');if(!thread||!root)return;
 const chat=gcState.chat&&gcState.chat.id===gcState.active?gcState.chat:null;
 root.classList.toggle('gc-empty',!gcState.active);
 if(!gcState.active){
  gcState.threadHtml='';
  thread.innerHTML=gcWelcome();
 }else if(!chat){gcState.threadHtml='';thread.innerHTML=gcState.error?`<p class="gc-error" role="alert">${esc(gcState.error)}</p>`:'<p class="gc-loading">Henter samtalen …</p>'}
 else{
  // The finished messages are painted only when they change, and the answer being written below them on its own: a
  // video playing in the conversation goes on playing while the next answer comes.
  const html='';let tail='';
  if(chat.busy){
   const partial=chat.partial||'';
   tail+=`<div class="gc-msg gc-ai gc-live" aria-live="polite">${partial?`<div class="gc-text">${gcAnswerHtml(partial,chat.partial_figures)}</div>`:''}<div class="gc-thinking">${typeof thinkDots==='function'?thinkDots(chat.model):''}<span>${esc(partial?'Skriver …':chat.status||'Tænker …')}</span></div></div>`;
  }
  if(chat.error)tail+=`<div class="gc-error" role="alert"><p>${esc(chat.error)}</p>${chat.messages.at(-1)?.role==='user'?`<button type="button" class="gc-retry" data-gc-retry>${gcIcon('retry')}<span>Prøv igen</span></button>`:''}</div>`;
  const parts=chat.messages.map(gcMessageHtml),keepPictures=gcKeepPictures(thread);
  if(reset||!$('#gcTail')||gcState.threadId!==chat.id){thread.innerHTML=parts.join('')+'<div id="gcTail"></div>';gcState.tailHtml=null}
  else{
   // Message by message: one that is the same stays as it is (a video in it goes on playing).
   const nodes=[...thread.children].filter(node=>node.id!=='gcTail'),tailNode=$('#gcTail');
   parts.forEach((part,i)=>{if(gcState.parts?.[i]===part&&nodes[i])return;if(nodes[i])nodes[i].outerHTML=part;else tailNode.insertAdjacentHTML('beforebegin',part)});
   nodes.slice(parts.length).forEach(node=>node.remove());
  }
  gcState.parts=parts;gcState.threadId=chat.id;gcState.threadHtml=html;gcKeepChapters(thread);gcPaintTests();
  root.classList.toggle('gc-busy',!!chat.busy);
  if(gcState.tailHtml!==tail){gcPaintTail(tail);gcState.tailHtml=tail}
  keepPictures();
 }
 const busy=!!chat?.busy,send=$('#gcSend');
 if(send){send.classList.toggle('gc-stop',busy);send.setAttribute('aria-label',busy?'Stop svaret':'Send');send.innerHTML=gcIcon(busy?'stop':'up');send.type=busy?'button':'submit';send.toggleAttribute('data-gc-stop',busy)}
 gcReady();gcPaintFoot();gcPaintSubject();
 // Pictures and figures load after the thread is drawn and make it taller: it stays at the newest message while they
 // come in, unless the student has scrolled up meanwhile.
 const box=$('#gcScroll');
 if(box&&(reset||gcState.stick)){
  box.scrollTop=gcState.active?box.scrollHeight:0;gcState.stick=true;
  $('#gcJump').hidden=true;
  for(const img of thread.querySelectorAll('img'))if(!img.complete)img.addEventListener('load',()=>{if(gcState.stick)box.scrollTop=box.scrollHeight},{once:true});
 }
}
function gcPlay(button){
 const id=button.dataset.gcPlay,title=button.querySelector('strong')?.textContent||'';
 gcState.playing.add(id);button.closest('.gc-video').outerHTML=gcVideoHtml({id,title});
 if(gcState.chat&&gcState.chat.id===gcState.active)gcState.parts=gcState.chat.messages.map(gcMessageHtml);
}
function gcPaintFoot(){
 const foot=$('#gcFoot');if(!foot)return;
 const model=gcState.chat?.busy?gcState.chat.model:gcState.model;
 $('#gcModel').textContent=gcModelName(model);
 $('#gcTitle').textContent=gcState.active?(gcState.chat?.title||gcState.chats?.find(c=>c.id===gcState.active)?.title||'Samtale'):'Ny chat';
 foot.textContent='AI kan tage fejl. Tjek vigtige oplysninger.';
}
function gcSwitchDraft(id){
 const old=gcState.active;
 if(old===id)return;
 gcState.fileDrafts.set(old,gcState.attached);
 gcState.attached=gcState.fileDrafts.get(id)||[];
 gcState.fileDrafts.delete(id);
 gcState.active=id;gcState.menu=false;
 gcPaintTray();
}
async function gcOpen(id,{focus=true}={}){
 gcCloseDrawer();
 const changed=id!==gcState.active;gcSwitchDraft(id);gcState.error='';gcState.renaming='';
 if(changed){gcState.chat=null;gcState.stick=true;const input=$('#gcInput');if(input){input.value=gcState.drafts.get(id)||'';gcResize()}}
 gcPaintList();gcPaintThread(true);
 if(focus)$('#gcInput')?.focus({preventScroll:true});
 await gcRefresh(true);
}
async function gcRefresh(reset=false){
 clearTimeout(gcState.timer);gcState.timer=null;
 const id=gcState.active,epoch=gcState.epoch;if(!id)return;
 try{
  const chat=await gcApi('get',{id});
  if(epoch!==gcState.epoch||id!==gcState.active)return;
  const was=gcState.chat?.busy;gcState.chat=chat;gcState.error='';
  if(was&&!chat.busy)gcLoadList();
 }catch(error){
  if(epoch!==gcState.epoch||id!==gcState.active)return;
  gcState.error=error.message||'Samtalen kunne ikke hentes.';
 }
 gcPaintThread(reset);
 if(gcState.chat?.busy&&gcState.chat.id===id)gcState.timer=setTimeout(()=>gcRefresh(),350);
 // An answer sent before the page was left is still being checked: asked after until it is there.
 else if(gcState.chat?.id===id&&gcState.chat.messages.some(message=>message.test?.questions.some((question,number)=>question.checking&&gcTestView(message).sent[number]===undefined)))gcState.timer=setTimeout(()=>gcRefresh(),1200);
}
// What a message that did not go says. While a login is still being checked (the first seconds after the start) the AI
// is not missing: the page says so in the status line's words.
function gcSendError(error){
 const text=error.message||'Beskeden kunne ikke sendes.',ai=typeof snapshot==='undefined'?null:snapshot.ai;
 return /^Forbind AI under Forbindelser/.test(text)&&ai?.busy?'AI forbinder … Send beskeden igen om lidt.':text;
}
async function gcSend(){
 const input=$('#gcInput');if(!input||gcState.sending)return;
 // A picture or file still being read belongs to this message: sent at once, it went without it, and the picture was
 // gone. It is sent when everything is in; not if something could not be read, or another conversation was opened.
 const files=gcState.attached,reading=gcAttach.reading?.get(files);
 if(reading){
  if(gcState.waiting===files)return;
  const id=gcState.active,epoch=gcState.epoch,place=gcState.place;gcState.waiting=files;  // Another conversation can send meanwhile.
  // One put in while the first is read goes along too: it was put into this message.
  let whole=true;for(let work=reading,seen=null;work&&work!==seen;work=gcAttach.reading.get(files)){whole=await work&&whole;seen=work}
  if(gcState.waiting===files)gcState.waiting=null;
  if(!whole||gcState.sending||id!==gcState.active||epoch!==gcState.epoch||place!==gcState.place)return;
 }
 const text=input.value.trim(),attached=gcState.attached.slice();if(!text&&!attached.length)return;
 if(gcState.chat?.busy&&gcState.chat.id===gcState.active)return;
 gcState.menu=false;gcPaintSubject();
 gcState.sending=true;const id=gcState.active,epoch=gcState.epoch,place=gcState.place,web=gcWebOn();
 // Sent once more as it stands, it is the same message: the server may have taken it, though its reply never came.
 const whole=JSON.stringify([id,id?'':gcState.newSubject,text,web,attached.map(item=>item.id)]),requestId=gcState.unsent?.whole===whole?gcState.unsent.requestId:gcRequestId();
 // Shown at once; the server's copy replaces it.
 const shown={id:'local',role:'user',content:text,created:'',pictures:attached.filter(item=>item.picture).map(item=>({name:item.name,url:item.url})),files:attached.filter(item=>!item.picture).map(item=>({name:item.name,kind:item.kind}))};
 gcState.attached=[];gcPaintTray();
 if(id&&gcState.chat?.id===id)gcState.chat={...gcState.chat,messages:[...gcState.chat.messages,shown],busy:true,partial:'',error:''};
 else if(!id){gcState.active='';gcState.chat=null;const root=$('#gcRoot');root?.classList.remove('gc-empty');$('#gcThread').innerHTML=`${gcMessageHtml(shown)}<div class="gc-msg gc-ai gc-live"><div class="gc-thinking">${typeof thinkDots==='function'?thinkDots(gcState.model):''}<span>${gcState.newSubject?'Finder kapitler i '+esc(gcState.newSubject)+' …':attached.length?'Læser det vedhæftede …':'Tænker …'}</span></div></div>`}
 gcState.stick=true;if(id)gcPaintThread();
 input.value='';gcState.drafts.delete(id||'');gcKeepDrafts();gcResize();
 try{
  const chat=await gcApi('send',{id:id||undefined,subject:id?undefined:gcState.newSubject||undefined,message:text,request_id:requestId,web,
   pictures:attached.filter(item=>item.picture).map(item=>({data:item.data})),files:attached.filter(item=>!item.picture).map(item=>({name:item.name,data:item.data}))},attached.length?180000:60000);
  gcState.unsent=null;
  if(epoch!==gcState.epoch)return;
  // Another conversation, or a new one, was begun meanwhile: this one stands in the list.
  if(id!==gcState.active||!id&&place!==gcState.place){gcLoadList();return}
  if(!id&&input.value){gcState.drafts.set(chat.id,input.value);gcState.drafts.delete('');gcKeepDrafts()}
  gcState.active=chat.id;gcState.chat=chat;
  if(!gcState.chats)gcState.chats=[];
  const same=!!id;
  gcState.chats=[{id:chat.id,title:chat.title,updated:chat.updated,busy:chat.busy,subject:chat.subject||''},...gcState.chats.filter(item=>item.id!==chat.id)];
  gcPaintList();gcPaintThread(!same);
  if(chat.busy)gcState.timer=setTimeout(()=>gcRefresh(),300);
 }catch(error){
  gcState.unsent={whole,requestId};
  if(epoch!==gcState.epoch||id!==gcState.active){
   // The page or the conversation was left meanwhile: the message waits in its own field, so nothing is lost.
   const draft=[text,gcState.drafts.get(id)].filter(Boolean).join('\n'),field=$('#gcInput');gcState.drafts.set(id,draft);gcKeepDrafts();
   if(id!==gcState.active)gcState.fileDrafts.set(id,[...attached,...(gcState.fileDrafts.get(id)||[])]);
   else{gcState.attached.unshift(...attached);gcPaintTray();if(field){field.value=draft;gcResize()}}
   toast(gcSendError(error));return
  }
  // The message did not go: it goes back in the field, so nothing is lost.
  input.value=[text,input.value].filter(Boolean).join('\n');gcState.drafts.set(id||'',input.value);gcKeepDrafts();gcResize();
  gcState.attached.unshift(...attached);gcPaintTray();
  if(id&&gcState.chat?.id===id){gcState.chat={...gcState.chat,messages:gcState.chat.messages.filter(message=>message!==shown),busy:false,error:gcSendError(error)};gcPaintThread()}
  else{gcState.active='';gcState.chat=null;gcPaintThread(true);$('#gcThread').insertAdjacentHTML('beforeend',`<p class="gc-error" role="alert">${esc(gcSendError(error))}</p>`)}
 }finally{gcState.sending=false}
}
async function gcRetry(){
 const id=gcState.active;if(!id||gcState.chat?.busy||gcState.sending)return;
 gcState.sending=true;const epoch=gcState.epoch;
 try{const chat=await gcApi('retry',{id,web:gcWebOn()});if(epoch!==gcState.epoch||id!==gcState.active)return;gcState.chat=chat;gcState.stick=true;
  // The list shows it is answering, as after a sent message.
  const item=gcState.chats?.find(row=>row.id===id);if(item){item.busy=!!chat.busy;gcPaintList()}
  gcPaintThread();if(chat.busy)gcState.timer=setTimeout(()=>gcRefresh(),300)}
 catch(error){toast(error.message)}
 finally{gcState.sending=false}
}
async function gcStop(){
 const id=gcState.active;if(!id)return;
 try{const chat=await gcApi('cancel',{id});if(id!==gcState.active)return;gcState.chat=chat;gcPaintThread()}catch(error){toast(error.message)}
 gcRefresh();
}
function gcNew(){
 gcCloseDrawer();gcState.place++;
 clearTimeout(gcState.timer);gcState.timer=null;gcSwitchDraft('');gcState.chat=null;gcState.error='';gcState.renaming='';gcState.playing.clear();
 gcState.menu=false;const input=$('#gcInput');if(input){input.value=gcState.drafts.get('')||'';gcResize();input.focus()}
 gcPaintList();gcPaintThread(true);
}
async function gcDelete(id){
 const chat=gcState.chats?.find(item=>item.id===id);
 if(!await confirmDelete('Slet samtalen?',chat?.title||'Ny chat','Slet samtalen'))return;
 try{await gcApi('delete',{id})}catch(error){toast(error.message);return}
 gcState.chats=(gcState.chats||[]).filter(item=>item.id!==id);gcState.drafts.delete(id);gcKeepDrafts();
 if(gcState.active===id)gcNew();else gcPaintList();gcState.fileDrafts.delete(id);
}
// The bin beside "Samtaler": every conversation at once, also those the search field hides, so the window says how many.
async function gcDeleteAll(){
 const count=gcState.chats?.length||0;if(!count)return;
 const text=count===1?'Din samtale slettes. Det kan ikke fortrydes.':`Alle ${count} samtaler slettes. Det kan ikke fortrydes.`;
 if(!await confirmDelete('Slet alle samtaler?',text+' Billeder og filer i samtalerne slettes også.','Slet alle samtaler'))return;
 try{await gcApi('delete-all',{confirm:true})}catch(error){toast(error.message);return}
 // What stands written or attached for a new conversation is kept: it belongs to none of the deleted ones.
 const input=$('#gcInput'),fresh=gcState.active?gcState.drafts.get('')||'':input?.value||'',files=gcState.active?gcState.fileDrafts.get('')||[]:gcState.attached;
 gcState.chats=[];gcState.drafts.clear();gcState.fileDrafts.clear();gcState.drafts.set('',fresh);gcKeepDrafts();
 if(gcState.active)gcState.fileDrafts.set('',files);
 const search=$('#gcSearch');if(search)search.value='';
 gcNew();for(const id of [...gcState.fileDrafts.keys()])if(id)gcState.fileDrafts.delete(id);
}
async function gcRenameSave(id,title){
 gcState.renaming='';
 const chat=gcState.chats?.find(item=>item.id===id);
 if(!chat||!title.trim()||title.trim()===chat.title){gcPaintList();return}
 try{const saved=await gcApi('rename',{id,title});chat.title=saved.title;if(gcState.chat?.id===id)gcState.chat.title=saved.title}catch(error){toast(error.message)}
 gcPaintList();gcPaintFoot();
}
async function gcClick(event){
 const find=selector=>event.target.closest(selector);
 if(gcState.menu&&!find('#gcMenu,[data-gc-subject-menu]')){gcState.menu=false;gcPaintSubject()}
 const test=find('[data-gc-test]');if(test)return gcTestClick(event,test);
 if(find('#gcRailToggle'))return gcRail(!$('#gcRoot').classList.contains('gc-rail-open'));
 if(find('[data-gc-hide],#gcCurtain')){gcRail(false);$('#gcRailToggle').focus();return}
 if(find('#gcJump')){const box=$('#gcScroll');box.scrollTop=box.scrollHeight;gcScrollState();return}
 const prompt=find('[data-gc-prompt]');
 if(prompt)return gcFill(($('#gcInput').value.trimEnd()+'\n'+prompt.dataset.gcPrompt).trimStart());
 if(find('[data-gc-training-toggle]')){
  const open=$('#gcProjects').hidden;
  gcShowProjects(open);trainingStore('chat-projects-open',open);return
 }
 const training=find('[data-gc-training]');
 if(training){
  if(!trainingState.index)await trainingLoadIndex().catch(()=>{});
  if(!training.isConnected)return;
  trainingState.fromChat=trainingHubSubject()||'';navigate('training');return
 }
 if(find('[data-gc-more-projects]')){
  gcState.allProjects=!gcState.allProjects;gcTrainingProjects();
  $('[data-gc-more-projects]')?.focus({preventScroll:true});return
 }
 const project=find('[data-gc-project]');
 if(project){trainingState.fromChat=project.dataset.gcProject;navigate('training');return}
 const pick=find('[data-gc-pick]');if(pick)return gcPick(pick.dataset.gcPick);
 if(find('[data-gc-subject-menu]')){gcState.menu=!gcState.menu;gcPaintSubject();return}
 const zoom=find('[data-gc-zoom]');if(zoom)return gcZoom(zoom.dataset.gcZoom,zoom.dataset.gcZoomCaption);
 if(find('[data-gc-attach]'))return $('#gcFile')?.click();
 const unattach=find('[data-gc-unattach]');if(unattach){const files=gcState.attached,at=files.findIndex(item=>item.id===unattach.dataset.gcUnattach);if(at>=0)files.splice(at,1);gcPaintTray();$('#gcInput')?.focus();return}
 if(find('[data-gc-web]')){gcState.web=!gcState.web;try{localStorage.setItem('lectio-chat-web',gcState.web?'1':'0')}catch{}gcPaintSubject();return}
 const play=find('[data-gc-play]');if(play)return gcPlay(play);
 if(find('[data-gc-retry]'))return gcRetry();
 const reveal=find('[data-gc-reveal]');if(reveal){gcApi('open-file',{id:gcState.active,path:reveal.dataset.gcReveal,reveal:true}).catch(error=>toast(error.message));return}
 const slides=find('.gc-made [data-presentation-expand]');if(slides)return gcExpandSlides(slides);
 const made=find('[data-gc-file]');if(made)return gcOpenMade(made);
 // The browser opens and closes the bar itself; it is remembered, so a message drawn again has it as it was.
 const basis=find('[data-gc-basis-toggle]')?.closest('[data-gc-basis]');
 if(basis){if(basis.open)gcState.openSources.delete(basis.dataset.gcBasis);else gcState.openSources.add(basis.dataset.gcBasis);return}
 const again=find('[data-gc-chapter-again]');if(again)return gcLoadChapter(again.closest('[data-gc-chapter]'));
 const chapter=find('[data-gc-chapter-toggle]');if(chapter){const card=chapter.closest('[data-gc-chapter]');return gcShowChapter(card,card.querySelector('.module-book-reading-toggle').getAttribute('aria-expanded')!=='true')}
 const source=find('[data-gc-source]');if(source){gcApi('open',{id:gcState.active,message_id:source.dataset.gcMessage,url:source.dataset.gcSource}).catch(error=>toast(error.message));return}
 if(find('[data-gc-new]'))return gcNew();
 if(find('[data-gc-stop]')){event.preventDefault();return gcStop()}
 const open=find('[data-gc-open]');if(open)return gcOpen(open.dataset.gcOpen);
 const rename=find('[data-gc-rename]');if(rename){gcState.renaming=rename.dataset.gcRename;gcPaintList();return}
 if(find('[data-gc-delete-all]'))return gcDeleteAll();
 const remove=find('[data-gc-delete]');if(remove)return gcDelete(remove.dataset.gcDelete);
 const reuse=find('[data-gc-reuse]');
 if(reuse){
  const text=gcState.chat?.messages?.find(m=>m.id===reuse.dataset.gcReuse)?.content;
  if(text)gcFill([$('#gcInput').value,text].filter(Boolean).join('\n'));return
 }
 const copy=find('[data-gc-copy]');
 if(copy){
  const message=gcState.chat?.messages?.find(item=>item.id===copy.dataset.gcCopy);
  try{await navigator.clipboard.writeText([gcCopyText(message),message?.test?gcTestText(message.test):''].filter(Boolean).join('\n\n'));copy.innerHTML=ico('check');setTimeout(()=>{copy.innerHTML=gcIcon('copy')},1200)}
  catch{toast('Teksten kunne ikke kopieres. Du kan markere den og kopiere den.')}
 }
}
function gcKey(event){
 if(event.target.closest?.('[data-gc-test]'))return gcTestKey(event);
 if(event.key==='Escape'&&!$('#gcCurtain').hidden&&!gcState.menu&&!event.target.closest('[data-gc-rename-input]')&&!(event.target.id==='gcSearch'&&event.target.value)){gcRail(false);$('#gcRailToggle').focus();return}
 if(event.target.id==='gcSearch'&&event.key==='Enter'){event.preventDefault();$('#gcList [data-gc-open]')?.click();return}
 const field=event.target.closest?.('[data-gc-rename-input]');
 if(field){
  if(event.key==='Enter'){event.preventDefault();gcRenameSave(field.dataset.gcRenameInput,field.value)}
  else if(event.key==='Escape'){event.preventDefault();event.stopPropagation();gcState.renaming='';gcPaintList()}
  return;
 }
 if(event.key==='Escape'&&gcState.menu){event.preventDefault();event.stopPropagation();gcState.menu=false;gcPaintSubject();$('#gcSubject')?.focus();return}
 if(event.target.id==='gcInput'&&event.key==='Enter'&&!event.shiftKey&&!event.isComposing){event.preventDefault();gcSend()}
}
document.addEventListener('focusout',event=>{const field=event.target.closest?.('[data-gc-rename-input]');if(field&&gcState.renaming===field.dataset.gcRenameInput)gcRenameSave(field.dataset.gcRenameInput,field.value)});
document.addEventListener('keydown',event=>{
 // ⌘⇧O starts a new conversation, as on the usual chatbot pages.
 if(page==='chat'&&(event.metaKey||event.ctrlKey)&&event.shiftKey&&!event.altKey&&event.key.toLowerCase()==='o'){event.preventDefault();gcNew()}
});
