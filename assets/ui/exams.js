// Eksamen: its own page under Træning in the sidebar. Old exam sets by subject and set; they are only shown, never graded.
const examState={open:false,data:null,promise:null,error:'',subject:null,section:'sets'};
const examKindLabels={pdf:'PDF',word:'Word',excel:'Excel',video:'Video',audio:'Lyd',image:'Billede'};
function examFind(id){
 for(const subject of [...(examState.data?.subjects||[]),...(examState.data?.answers||[])])for(const set of subject.sets)for(const file of set.files)if(file.id===id)return {set,file};
 return null;
}
function examSetName(set){return set.year?`${set.title} (${set.year})`:set.title}
// Word files carry the real Word logo, as everywhere else in the app; the other kinds keep their small label.
function examFileKind(file){return file.kind==='word'&&typeof wordIcon==='function'?`<span class="exam-file-kind is-word has-logo" aria-label="Word">${wordIcon()}</span>`:`<span class="exam-file-kind is-${esc(file.kind)}">${esc(examKindLabels[file.kind]||'Fil')}</span>`}
// The 12-tals original is just the Word logo; a file with a name of its own (an appendix) keeps it.
function examFileButton(file){const logoOnly=file.kind==='word'&&file.title==='Original'&&typeof wordIcon==='function';return `<button type="button" class="exam-file${logoOnly?' is-logo-only':''}" data-exam-file="${esc(file.id)}"${logoOnly?' aria-label="Åbn besvarelsen i Word" title="Åbn besvarelsen i Word"':''}>${examFileKind(file)}${logoOnly?'':`<span class="exam-file-title">${esc(file.title)}</span>`}</button>`}
function examGroupsHtml(set){
 const groups=new Map();for(const file of set.files){if(!groups.has(file.group))groups.set(file.group,[]);groups.get(file.group).push(file)}
 return [...groups].map(([name,files])=>{
  const list=`<div class="exam-files">${files.map(examFileButton).join('')}</div>`;
  // Pictures are mostly in the PDF as well, and there can be many, so they wait behind their heading.
  return name==='Billeder'?`<details class="exam-pictures"><summary>Billeder (${files.length})</summary>${list}</details>`:`<section class="exam-group"><h4>${esc(name)}</h4>${list}</section>`;
 }).join('');
}
// A set with a web version is a tile: the company's logo and its name, nothing else. The name and the logo come with the
// listing (set.tile); the logo is a file on this Mac, served by the app. A set about a whole market gets one of these drawings,
// and a set with neither gets its initials.
const examIcons={
 kaffe:'<path d="M5 9h11v5a5 5 0 0 1-5 5h-1a5 5 0 0 1-5-5z"/><path d="M16 10h1.5a2.5 2.5 0 0 1 0 5H16"/><path d="M8.5 3v2.5M12 3v2.5"/>',
 takeaway:'<path d="M6 8h12l-1 12H7z"/><path d="M9 8V6.5a3 3 0 0 1 6 0V8"/><path d="M10 13h4"/>',
 padel:'<circle cx="10" cy="9" r="6"/><path d="M14 13.5l5.5 6.5"/><circle cx="19" cy="5.5" r="1.6"/><path d="M8 7.5h.01M12 7.5h.01M8 10.5h.01M12 10.5h.01M10 9h.01"/>',
 dagligvarer:'<path d="M3 4h2.5l2.2 10.5h9.6L19.5 7H6.3"/><circle cx="9" cy="18.5" r="1.4"/><circle cx="16.5" cy="18.5" r="1.4"/>',
 byggemarked:'<path d="M4 20l8.5-8.5"/><path d="M11 6l3-3 7 7-3 3z"/>',
 charter:'<path d="M12 12v8"/><path d="M4 12a8 8 0 0 1 16 0z"/><path d="M6 20.5h12"/>',
 bryggeri:'<path d="M6 8h9v11a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1z"/><path d="M15 10.5h2a2 2 0 0 1 2 2v2.5a2 2 0 0 1-2 2h-2"/><path d="M6 8a2.5 2.5 0 0 1 1.5-4.3 3 3 0 0 1 5.5-.1A2.5 2.5 0 0 1 15 8"/><path d="M9 12v5M12 12v5"/>',
 convenience:'<path d="M7.2 9h9.6l-1.1 11H8.3z"/><path d="M6 9h12"/><path d="M12 9l1.5-6H16"/>',
 toej:'<path d="M12 8.5V8a2 2 0 1 0-2-2"/><path d="M12 8.5l8.2 6.2a1.3 1.3 0 0 1-.8 2.3H4.6a1.3 1.3 0 0 1-.8-2.3z"/>',
 // The language subjects' themes, and the subjects whose sets are a text or a document.
 hjerte:'<path d="M12 20s-7.5-4.6-7.5-10.2A4.2 4.2 0 0 1 12 7.2a4.2 4.2 0 0 1 7.5 2.6C19.5 15.4 12 20 12 20z"/>',
 telefon:'<rect x="7" y="3" width="10" height="18" rx="2.5"/><path d="M10.5 17.5h3"/>',
 verden:'<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17"/><path d="M12 3.5c3 3 3 14 0 17M12 3.5c-3 3-3 14 0 17"/>',
 chip:'<rect x="7" y="7" width="10" height="10" rx="2"/><path d="M10 3.5V7M14 3.5V7M10 17v3.5M14 17v3.5M3.5 10H7M3.5 14H7M17 10h3.5M17 14h3.5"/>',
 bog:'<path d="M5 5.5A1.5 1.5 0 0 1 6.5 4H19v14H6.5A1.5 1.5 0 0 0 5 19.500z"/><path d="M5 19.5A1.5 1.5 0 0 0 6.5 21H19"/>',
 mennesker:'<circle cx="9" cy="9" r="3"/><path d="M3.5 19a5.5 5.5 0 0 1 11 0"/><circle cx="17" cy="10" r="2.3"/><path d="M16.5 14.600a4.5 4.5 0 0 1 4 4.4"/>',
 megafon:'<path d="M4 10v4h3l8 4V6l-8 4z"/><path d="M18 9.500a3.5 3.5 0 0 1 0 5"/><path d="M8 14.5 9.5 19"/>',
 flag:'<path d="M6 21V4"/><path d="M6 5h11l-2 4 2 4H6"/>',
 skjold:'<path d="M12 3.5 19 6v5.500c0 4.4-3 7.6-7 9-4-1.4-7-4.6-7-9V6z"/><path d="m9 12 2.2 2.200L15 10.4"/>',
 terning:'<rect x="4.5" y="4.5" width="15" height="15" rx="3"/><path d="M9 9h.01M15 9h.01M12 12h.01M9 15h.01M15 15h.01"/>',
 fodbold:'<circle cx="12" cy="12" r="8.5"/><path d="m12 8 3.5 2.6-1.3 4.100H9.800l-1.3-4.100z"/><path d="M12 3.500V8M20.3 10.200l-4.8.400M17 19l-2.8-4.300M7 19l2.8-4.300M3.7 10.200l4.8.400"/>',
 moenter:'<circle cx="9.5" cy="9.5" r="5.5"/><path d="M14.9 9.100a5.5 5.5 0 1 1-5.8 5.8"/>',
 tremmer:'<rect x="4.5" y="4.5" width="15" height="15" rx="2"/><path d="M9 4.500v15M12 4.500v15M15 4.500v15"/>',
 stjerne:'<path d="m12 3.8 2.5 5.2 5.7.800-4.1 4 1 5.7-5.1-2.7-5.1 2.7 1-5.7-4.1-4 5.7-.800z"/>',
 spil:'<rect x="3" y="8" width="18" height="9" rx="4.5"/><path d="M7.5 11v3M6 12.500h3M15.5 11.500h.01M17.5 13.500h.01"/>',
 trappe:'<path d="M4 19.500h4v-4h4v-4h4v-4h4"/>',
 blad:'<path d="M5 19c0-8 5-13 14-14 0 9-5 14-14 14z"/><path d="M5 19c3-4 6-6.5 9-8"/>',
 hue:'<path d="m3 9.5 9-4.5 9 4.5-9 4.500z"/><path d="M7 11.800V16c1.5 1.3 3.2 2 5 2s3.5-.7 5-2v-4.2"/><path d="M21 9.500V15"/>',
 flamme:'<path d="M12 3.500c.5 3 4.5 5 4.5 9.500a4.5 4.5 0 0 1-9 0c0-1.8.800-3 1.8-4 .2 1.5 1 2.3 1.7 2.5-.4-2.5-.2-5.5 1-8z"/>',
 lag:'<path d="m12 4 8.5 4.500L12 13 3.5 8.500z"/><path d="m3.5 12.5 8.5 4.5 8.5-4.5"/><path d="m3.5 16.5 8.5 4.5 8.5-4.5"/>',
 taske:'<rect x="3.5" y="7.5" width="17" height="12" rx="2"/><path d="M9 7.500V6a1.5 1.5 0 0 1 1.5-1.500h3A1.5 1.5 0 0 1 15 6v1.500M3.5 12.500h17"/>',
 flaske:'<path d="M10 3.500h4v4l2 3.500v8.500a1 1 0 0 1-1 1H9a1 1 0 0 1-1-1V11l2-3.500z"/><path d="M8 14h8"/>',
 vaegt:'<path d="M12 4v16M7 20h10M5 8h14"/><path d="m5 8-2.5 6a2.5 2.5 0 0 0 5 0zM19 8l-2.5 6a2.5 2.5 0 0 0 5 0z"/>',
 hus:'<path d="m4 11 8-6.5 8 6.5"/><path d="M6 10v9.500h12V10"/><path d="M10 19.500v-5h4v5"/>',
 node:'<path d="M9 18V6l10-2v12"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="16.5" cy="16" r="2.5"/>',
 pen:'<path d="m4 20 1-4L16 5l3 3L8 19z"/><path d="m14 7 3 3"/>',
 dokument:'<path d="M7 3.500h7l4 4V20a.5.5 0 0 1-.5.500H7a.5.5 0 0 1-.5-.500V4a.5.5 0 0 1 .5-.500z"/><path d="M14 3.500v4h4M9.5 12h5M9.5 15.500h5"/>'};
function examIconNames(){return Object.keys(examIcons)}
// What sets two tiles of the same company apart is written in whole words.
const examVariantNames=[[/^engelsk oversættelse$/i,()=>'Engelsk udgave'],[/^ny ordning$/i,()=>'Ny ordning'],[/^gammel ordning$/i,()=>'Gammel ordning'],[/^vejledende\s*(\d+)?$/i,match=>match[1]?`Vejledende sæt ${match[1]}`:'Vejledende sæt']];
// "Stryhns - engelsk oversættelse - ny ordning" is the company Stryhns in an English version under the new order;
// "Terminsprøve – Carlsberg" is Carlsberg, and a terminsprøve.
function examTileParts(set){
 const parts=String(set.title||'').split(/\s+[-–]\s+/).filter(Boolean);
 const mock=parts.length>1&&/^terminsprøve$/i.test(parts[0]);if(mock)parts.shift();
 const variants=parts.slice(1).map(part=>{for(const [pattern,name] of examVariantNames){const match=part.match(pattern);if(match)return name(match)}return part});
 return {name:set.tile?.name||parts[0]||'',variants,mock};
}
// The extra line under a name. Most tiles have none: it is only there when two tiles in the subject carry the same name,
// and then it says only what differs between them. A terminsprøve always says so, as it is not an old exam.
// Sets that still read the same ("Skriftlig eksamen" every year) are told apart by their year.
function examTileLines(sets){
 const groups=new Map(),lines=new Map();
 for(const set of sets){const parts=examTileParts(set),key=parts.name.toLocaleLowerCase('da');if(!groups.has(key))groups.set(key,[]);groups.get(key).push([set,parts])}
 for(const group of groups.values()){
  for(const [set,parts] of group){
   const differs=group.length>1?parts.variants.filter(variant=>!group.every(([,other])=>other.variants.includes(variant))):[];
   lines.set(set.id,[parts.mock?'Terminsprøve':'',...differs].filter(Boolean).join(' · '));
  }
  const same=group.filter(([set])=>set.year&&group.some(([other])=>other!==set&&lines.get(other.id)===lines.get(set.id))).map(([set])=>set);
  for(const set of same)lines.set(set.id,[lines.get(set.id),set.year].filter(Boolean).join(' · '));
 }
 return lines;
}
function examAvatar(set,name){
 const key=name.toLowerCase(),logo=set.tile?.logo,icon=examIcons[set.tile?.icon];
 if(logo)return `<span class="exam-avatar is-logo" aria-hidden="true"><img src="/api/exam-logo/${encodeURIComponent(token)}/${encodeURIComponent(logo)}" alt="" decoding="async"></span>`;
 let hue=0;for(const char of key)hue=(hue*31+char.codePointAt(0))%360;
 if(icon)return `<span class="exam-avatar is-icon" style="--exam-hue:${hue}" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${icon}</svg></span>`;
 const initials=key.split(/[^\p{L}\p{N}]+/u).filter(Boolean).slice(0,2).map(word=>word[0].toUpperCase()).join('');
 return `<span class="exam-avatar is-initials" style="--exam-hue:${hue}" aria-hidden="true">${esc(initials)}</span>`;
}
function examTileHtml(set,line=''){
 const {name}=examTileParts(set);
 // Nothing but the picture and the name is on the tile; the mouse resting on it shows the name, the year and the date.
 // The app's window shows no browser tooltips, so the page draws the label itself (examHintBind).
 const hint=[set.title,[set.year,set.date&&set.date!==set.year?set.date:''].filter(Boolean).join(' · ')].filter(Boolean).join('\n');
 return `<button type="button" class="exam-tile" ${set.web_view?'data-exam-web':'data-exam-open'}="${esc(set.id)}" data-exam-hint="${esc(hint)}" aria-label="${esc([name,line].filter(Boolean).join(', '))}">${examAvatar(set,name)}<span class="exam-tile-text"><span class="exam-tile-name" lang="da">${esc(name)}</span>${line?`<span class="exam-tile-line">${esc(line)}</span>`:''}</span></button>`;
}
function examSubjectHtml(subject){
 const lines=examTileLines(subject.sets),wall=sets=>`<div class="exam-tiles">${sets.map(set=>examTileHtml(set,[lines.get(set.id),set.heading?set.label:''].filter(Boolean).join(' · '))).join('')}</div>`;
 // Every subject is a wall of tiles, so it fits the window. A set with a web version opens as the prøve; any other
 // opens with its files. The exam sets have no headings; the 12-tals answers keep theirs (Besvarelser, Vejledninger).
 // An answer's tile also says its grade and length, which is what tells the answers apart.
 const groups=new Map();for(const set of subject.sets){const key=set.heading||'';if(!groups.has(key))groups.set(key,[]);groups.get(key).push(set)}
 return [...groups].map(([heading,sets])=>heading?`<section class="exam-year"><h3>${esc(heading)}</h3>${wall(sets)}</section>`:wall(sets)).join('');
}
// Eksamenssæt and 12-tals besvarelser when the Mac has them, and Eksamensplan always.
function examTabsHtml(){
 const sets=examState.data?.subjects||[],answers=examState.data?.answers||[],count=list=>list.reduce((sum,item)=>sum+item.sets.length,0);
 const rows=[...(sets.length||!answers.length?[['sets','Eksamenssæt',count(sets)]]:[]),...(answers.length?[['answers','12-tals besvarelser',count(answers)]]:[]),...(typeof nytMount==='function'?[['plan','Eksamensplan',0]]:[])];
 return rows.length>1?`<nav class="exam-sections" aria-label="Eksamen">${rows.map(([id,label,number])=>`<button type="button" class="exam-section" data-exam-section="${id}" aria-pressed="${examState.section===id}">${label}${number?` <small>${number}</small>`:''}</button>`).join('')}</nav>`:'';
}
function examPaint(root){
 const panel=root.querySelector('#examLibrary');
 if(examState.section==='plan'){
  // The plan has its own state (nyt.js): only the tabs over it follow what is read from the shelf.
  const tabs=panel.querySelector('.exam-sections'),host=panel.querySelector('.exam-plan');
  if(host&&tabs){tabs.outerHTML=examTabsHtml();return}
  panel.innerHTML=`<div class="exam-width is-tiles">${examTabsHtml()}<section class="nyt exam-plan" aria-label="Eksamensplan"></section></div>`;nytMount(panel.querySelector('.exam-plan'),'plan');return;
 }
 if(examState.error){panel.innerHTML=`<div class="exam-empty" role="alert"><p>${esc(examState.error)}</p><button type="button" class="btn" data-exam-retry>Prøv igen</button></div>`;return}
 if(!examState.data){panel.innerHTML='<div class="exam-empty" role="status"><p>Henter eksamenssættene …</p></div>';return}
 const sets=examState.data.subjects||[],answers=examState.data.answers||[];
 if(!sets.length&&!answers.length){panel.innerHTML=`<div class="exam-width is-tiles">${examTabsHtml()}</div><div class="exam-empty"><h3>Der er ingen eksamenssæt på denne Mac</h3><p>Eksamensfilerne fylder for meget til at følge med installationen og skal lægges ind i appens data først.</p></div>`;return}
 // A Mac can have either part. The two have subjects of their own, so a subject is only looked for in the part shown.
 if(!(examState.section==='answers'?answers:sets).length)examState.section=answers.length?'answers':'sets';
 const subjects=examState.section==='answers'?answers:sets;
 if(!subjects.some(subject=>subject.name===examState.subject))examState.subject=subjects[0].name;
 const subject=subjects.find(subject=>subject.name===examState.subject);
 panel.innerHTML=`<div class="exam-width is-tiles">${examTabsHtml()}<nav class="exam-subjects" aria-label="Fag">${subjects.map(item=>`<button type="button" class="exam-subject" data-exam-subject="${esc(item.name)}" aria-pressed="${item.name===subject.name}">${esc(item.name)} <small>${item.sets.length}</small></button>`).join('')}</nav>${examSubjectHtml(subject)}</div>`;
}
function examOpenExternally(id){return api('exams',{action:'open',id},30000).catch(error=>toast(error.message))}
// A picture, video or sound opens in the set's own window: one opened from a set has a way back to it (13.12.2026), and a
// file that cannot be read says so instead of showing a broken picture or an empty player.
function examOpenMedia(set,file,{fromSet=false}={}){
 const url='/api/exam-file?id='+encodeURIComponent(file.id)+'&token='+encodeURIComponent(token);
 const player=file.kind==='video'?`<video controls autoplay playsinline src="${esc(url)}"></video>`:file.kind==='audio'?`<audio controls autoplay src="${esc(url)}"></audio>`:`<img src="${esc(url)}" alt="${esc(file.title)}">`;
 const back=fromSet?`<button type="button" class="btn" data-exam-back>← Tilbage til sættet</button>`:'';
 showDialog(file.title&&!/^(?:billede|video|lyd|image|audio)$/i.test(file.title.trim())?file.title+' · '+examSetName(set):examSetName(set),`<div class="exam-media">${player}<p class="exam-media-error" role="alert" hidden>Filen findes ikke i Eksamen.</p><div class="exam-media-actions">${back}${file.kind==='image'?'':`<button type="button" class="btn" data-exam-external="${esc(file.id)}">Åbn i eget program</button>`}</div></div>`);
 const body=$('#detailBody'),media=body.querySelector('video,audio'),shown=body.querySelector('.exam-media img,.exam-media video,.exam-media audio');
 if(shown)shown.addEventListener('error',()=>{shown.hidden=true;body.querySelector('.exam-media-error').hidden=false},{once:true});
 const backButton=body.querySelector('[data-exam-back]');if(backButton)backButton.onclick=()=>examOpenSet(set.id,{whole:true});
 const external=body.querySelector('[data-exam-external]');if(external)external.onclick=()=>examOpenExternally(file.id);
 // Without this the sound would go on after the window is closed.
 if(media)$('#detail')._lectioTransientCleanup=()=>{media.pause();media.removeAttribute('src');media.load()};
}
function examOpenFile(id,options={}){
 const found=examFind(id);if(!found)return;
 const {set,file}=found;
 // The preview names the file, so one of several PDFs in a set can be told from the others.
 if(file.kind==='pdf'||file.kind==='word')return showDocumentPreview('','',file.title&&!/^(?:pdf|word|docx?)$/i.test(file.title.trim())?file.title+' · '+examSetName(set):examSetName(set),{preview:['exams',{action:'preview',id}],open:['exams',{action:'open',id}],format:file.kind==='pdf'?'PDF':'Word'});
 if(file.kind==='excel'&&file.sheet===true&&typeof showSpreadsheetPreview==='function')return showSpreadsheetPreview(file.title||examSetName(set),{preview:['exams',{action:'preview',id}],open:['exams',{action:'open',id}]});
 if(file.kind==='video'||file.kind==='audio'||file.kind==='image')return examOpenMedia(set,file,options);
 return examOpenExternally(id);
}
// A set without a web version: its files in a window, grouped as the ministry groups them.
function examOpenSet(setId,{whole=false}={}){
 let set=null;for(const subject of [...(examState.data?.subjects||[]),...(examState.data?.answers||[])])for(const item of subject.sets)if(item.id===setId)set=item;
 if(!set)return;
 // A set that is one file (a 12-tals answer) opens that file at once; there is nothing to choose between.
 if(!whole&&set.files.length===1&&!(set.notes||[]).length)return examOpenFile(set.files[0].id);
 const meta=[set.date,set.label].filter(Boolean).join(' · '),notes=(set.notes||[]).map(note=>`<p class="exam-note">${esc(note)}</p>`).join('');
 showDialog(examSetName(set),`<div class="exam-set-dialog">${meta?`<p class="exam-set-meta">${esc(meta)}</p>`:''}${notes}${examGroupsHtml(set)}</div>`);
 const body=$('#detailBody');
 if(body){body.onclick=event=>{const file=event.target.closest?.('[data-exam-file]');if(file)examOpenFile(file.dataset.examFile,{fromSet:true})};
  // The dialog's body is shared: the next window that opens in it does not keep this click.
  $('#detail')._lectioTransientCleanup=()=>{body.onclick=null}}
}
function examLoad(root){
 examState.root=root;  // the page opened last: left and opened again while the shelf is read, it is a new one
 if(examState.data||examState.promise)return examState.promise;
 examState.error='';
 examState.promise=api('exams',{action:'list'},30000).then(data=>{examState.data=data}).catch(error=>{examState.error=error.message||'Eksamenssættene kunne ikke hentes.'}).finally(()=>{examState.promise=null;if(examState.root.isConnected&&examState.open)examPaint(examState.root)});
 return examState.promise;
}
// The label by a tile the mouse rests on: the set's name, then its year and date. It is one element on the page, placed
// under the tile (over it at the foot of the window), and it goes when the mouse leaves, the list scrolls or a tile is pressed.
function examHintBind(panel){
 if(typeof document==='undefined'||typeof document.createElement!=='function'||!panel?.addEventListener)return;
 let timer=0,watch=0,label=null;
 const hide=()=>{clearTimeout(timer);clearInterval(watch);if(label)label.hidden=true};
 const left=document.getElementById?.('examHint');if(left)left.hidden=true;  // one left standing from a visit before
 const show=tile=>{
  if(!tile.isConnected)return;
  // One shared tooltip for every visit (a new one was added each time Eksamen opened).
  if(!label)label=document.getElementById('examHint');
  if(!label){label=document.createElement('div');label.id='examHint';label.className='exam-hint';label.setAttribute('role','tooltip');document.body.appendChild(label)}
  const [name,...rest]=String(tile.dataset.examHint||'').split('\n');
  label.innerHTML=`<strong>${esc(name)}</strong>${rest.length?`<span>${esc(rest.join(' · '))}</span>`:''}`;
  label.hidden=false;
  // Left for another page while it shows (the tile is gone, no mouseout comes): it goes too.
  clearInterval(watch);watch=setInterval(()=>{if(!tile.isConnected)hide()},400);
  const box=tile.getBoundingClientRect(),own=label.getBoundingClientRect(),below=box.bottom+8+own.height<=window.innerHeight;
  label.style.left=Math.max(8,Math.min(window.innerWidth-own.width-8,box.left))+'px';
  label.style.top=(below?box.bottom+8:Math.max(8,box.top-own.height-8))+'px';
 };
 panel.addEventListener('mouseover',event=>{
  const tile=event.target.closest?.('[data-exam-hint]');
  if(!tile||tile.contains(event.relatedTarget))return;
  hide();timer=setTimeout(()=>show(tile),350);
 });
 panel.addEventListener('mouseout',event=>{const tile=event.target.closest?.('[data-exam-hint]');if(tile&&!tile.contains(event.relatedTarget))hide()});
 panel.addEventListener('scroll',hide,true);panel.addEventListener('click',hide,true);
}
function examLibraryBind(root){
 root.querySelector('#examLibrary').onclick=event=>{
  const web=event.target.closest('[data-exam-web]');if(web){examOpenWebView(web.dataset.examWeb);return}
  const opened=event.target.closest('[data-exam-open]');if(opened){examOpenSet(opened.dataset.examOpen);return}
  const file=event.target.closest('[data-exam-file]');if(file){examOpenFile(file.dataset.examFile);return}
  const section=event.target.closest('[data-exam-section]');if(section){examState.section=section.dataset.examSection;examPaint(root);root.querySelector('#examLibrary').scrollTop=0;return}
  const subject=event.target.closest('[data-exam-subject]');if(subject){examState.subject=subject.dataset.examSubject;examPaint(root);root.querySelector('#examLibrary').scrollTop=0;return}
  if(event.target.closest('[data-exam-retry]')){examState.error='';examPaint(root);examLoad(root)}
 };
 examHintBind(root.querySelector('#examLibrary'));
 examState.open=true;examPaint(root);examLoad(root);
}
// The page in the sidebar. The shelf is kept between visits, so it is only fetched once.
function examsPage(){
 // The app redraws the page when Lectio data changes; the shelf stays as it is, like the conversation in Træning.
 const shown=$('#content .exam-page');if(shown?.isConnected){examPaint(shown);return}
 $('#content').innerHTML='<div class="exam-page"><div class="exam-library" id="examLibrary"></div></div>';
 examLibraryBind($('#content .exam-page'));
}

// What a set's page asks the app for. The page and the frames inside it are sandboxed and cannot reach each other, so:
// a file is saved and opened on the Mac; a menu link that replaces the whole page ("_top") shows that page in the frame;
// a link aimed at another of the set's frames ("main") shows the page there. Only the set's own pages, and only when
// the question comes from the frame or a frame inside it.
function examFrameAsks(frame,setId,key,event){
 let from=event.source,inside=false;
 try{for(let i=0;frame&&from&&i<8;i++){if(from===frame.contentWindow){inside=true;break}if(from===from.parent)break;from=from.parent}}catch{}
 if(!inside)return;
 const data=event.data||{},path=String(data.path||'');
 if(data.type==='lectio-exam-open'){api('exams',{action:'web-open',set_id:setId,path},30000).then(result=>toast('Gemt i Overførsler og åbnet: '+result.name)).catch(error=>toast(error.message));return}
 if(!path.startsWith('/api/exam-web/'+encodeURIComponent(key)+'/'+encodeURIComponent(setId)+'/'))return;
 if(data.type==='lectio-exam-go'){frame.src=path;return}
 if(data.type!=='lectio-exam-frame')return;
 // Only a real frame inside the set by its name: win["top"] (or parent, opener) is the app's own window, and loading the
 // page there left the app for the exam page.
 // A refused name (32 of the saved framesets have a frame called "top") loads the page in the frame that asked, as
 // an unknown name always did.
 const name=String(data.name||''),allowed=/^[A-Za-z][\w-]{0,40}$/.test(name)&&!['top','parent','self','window','opener','frames'].includes(name.toLowerCase());
 // A frame's name cannot be read across the sandbox (it throws), but a named child can be looked up: it is taken only
 // when it is one of the window's own frames.
 const find=(win,depth)=>{try{const hit=win[name];for(let i=0;depth<5&&i<win.length;i++)if(hit&&win[i]===hit)return hit;for(let i=0;depth<5&&i<win.length;i++){const deeper=find(win[i],depth+1);if(deeper)return deeper}}catch{}return null};
 try{((allowed&&find(frame.contentWindow,0))||event.source).location.href=path}catch{frame.src=path}
}
// The ministry's own web version of the set, in a window inside the app. The frame is sandboxed: the page can run its
// own script and show its own files, but cannot reach the app or the network. Nothing is summarised or answered.
function examWebUrl(setId){return '/api/exam-web/'+encodeURIComponent(examWebToken)+'/'+encodeURIComponent(setId)+'/index.html'}
// In a narrow window the ministry's page is drawn at its own width and scaled down, as in Træning. Its narrow layout
// puts the menu on top of the page, and a pressed menu line then changes nothing that can be seen.
function examFitWebFrame(frame){
 const box=frame?.parentElement;if(!frame?.style||!box||typeof trainingSetScale!=='function')return;
 const scale=trainingSetScale(box.clientWidth||0);
 frame.style.flex=scale<1?'none':'';frame.style.width=100/scale+'%';frame.style.height=100/scale+'%';frame.style.transform=scale<1?'scale('+scale+')':'';
}
function examOpenWebView(setId){
 let set=null;for(const subject of examState.data?.subjects||[])for(const item of subject.sets)if(item.id===setId)set=item;
 if(!set?.web_view)return;
 showDialog(examSetName(set),`<iframe class="exam-web-frame" sandbox="allow-scripts" referrerpolicy="no-referrer" title="${esc(examSetName(set))}" src="${esc(examWebUrl(setId))}"></iframe>`);
 const detail=$('#detail');detail.classList.add('exam-web-dialog');
 const frame=$('#detailBody')?.querySelector?.('.exam-web-frame');
 // Excel, Word, PDF and the like cannot open in the frame: the page asks, and the app saves a copy and opens it.
 const asked=event=>examFrameAsks(frame,setId,examWebToken,event);
 window.addEventListener('message',asked);
 const fit=()=>examFitWebFrame(frame);fit();window.addEventListener('resize',fit);
 // Closing the window empties the frame, so a film in it stops at once.
 detail._lectioTransientCleanup=()=>{detail.classList.remove('exam-web-dialog');window.removeEventListener('message',asked);window.removeEventListener('resize',fit);if(frame)frame.src='about:blank'};
}
