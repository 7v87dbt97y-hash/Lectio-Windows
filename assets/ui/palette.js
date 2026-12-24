// Søgningen (⌘K, og Søg øverst i menuen): sider, dagens moduler og alt, appen har gemt (nytSearch i nyt.js). Ingen kald til Lectio.
const PALETTE_SETTINGS=[['instructions','Faste instruktioner'],['favorites','Materialer'],['connections','Forbindelser'],['ai-settings','AI-indstillinger'],['automation','Automatik'],['answers-settings','Besvarelser'],['module-context','Kontekst'],['login','Log ind'],['profile','Min profil']];
// "mork" finds "Mørk": æ, ø and å have no accent to strip, so they are written out.
function paletteNormal(text){return String(text||'').toLowerCase().replace(/ø/g,'o').replace(/æ/g,'ae').replace(/å/g,'a').normalize('NFD').replace(/[\u0300-\u036f]/g,'')}
// Every word typed must occur; a hit at the start of the title ranks first.
function paletteRank(command,words){
 const title=paletteNormal(command.title),all=title+' '+paletteNormal(command.hint)+' '+paletteNormal(command.group);
 let rank=0;
 for(const word of words){const at=all.indexOf(word);if(at<0)return -1;rank+=title.startsWith(word)?0:title.includes(word)?1:2}
 return rank;
}
function paletteTodayEvents(now=new Date()){
 const day=(typeof timetable!=='undefined'&&timetable?.days||[]).find(d=>d.date===dateKey(now));
 return (day?.events||[]).filter(m=>!m.cancelled&&hasScheduleTime(m)).sort((a,b)=>timeMinutes(a.start)-timeMinutes(b.start));
}
function paletteCommands(){
 const commands=[];
 for(const [id,icon,label] of navs){
  if(['settings','login','instructions','favorites','connections','profile','ai-settings','automation','answers-settings','module-context'].includes(id))continue;
  commands.push({group:'Gå til',title:label,icon,run:()=>navigate(id)});
 }
 if(typeof NYT_VIEWS!=='undefined'&&!nytOnPhone())for(const [id,[label,icon]] of Object.entries(NYT_VIEWS))commands.push({group:'Gå til',title:label,icon,run:()=>nytGo(id)});
 for(const [id,label] of PALETTE_SETTINGS)commands.push({group:'Indstillinger',title:label,icon:'sliders',run:()=>navigate(id)});
 for(const m of paletteTodayEvents()){
  const text=scheduleEventText(m);
  commands.push({group:'I dag',title:[text.course,text.topic].filter(Boolean).join(' · ')||m.title,hint:`${m.start}–${m.end}${text.room?' · '+text.room:''}`,icon:'calendar',run:()=>{if(page!=='overview')navigate('overview');openScheduleModule(m)}});
 }
 const dark=document.documentElement.dataset.theme==='dark';
 commands.push({group:'Udseende',title:dark?'Lys tilstand':'Mørk tilstand',icon:'spark',run:()=>setAppearance(dark?'light':'dark')});
 return commands;
}
function paletteMatches(commands,text){
 const words=paletteNormal(text).split(/\s+/).filter(Boolean);
 if(!words.length)return commands;
 return commands.map((command,index)=>({command,index,rank:paletteRank(command,words)})).filter(row=>row.rank>=0).sort((a,b)=>a.rank-b.rank||a.index-b.index).map(row=>row.command);
}
let paletteShown=[],paletteIndex=0;
// What the search in everything found for the text. kind: one kind only, chosen with "Vis alle".
const paletteFound={text:'',kind:'',rows:[],counts:{},busy:false,ticket:0,timer:0};
function paletteFind(text,kind='',wait=120){
 const found=paletteFound,ticket=++found.ticket;clearTimeout(found.timer);text=text.trim();
 if(text.length<2||typeof nytSearch!=='function'){Object.assign(found,{text,kind:'',rows:[],counts:{},busy:false});return}
 found.busy=true;
 found.timer=setTimeout(async()=>{
  let result={rows:[],counts:{}};
  try{result=await nytSearch(text,kind)}catch(error){if(ticket===found.ticket)toast(error.message)}
  if(ticket!==found.ticket)return;
  Object.assign(found,{text,kind,busy:false},result);if(kind)paletteIndex=0;
  if(paletteDialog().open)paletteRender(!!kind);
 },wait);
}
// Everything together: the two best of each kind, and a line that opens the rest of the kind.
function paletteFoundCommands(){
 const {rows,counts,kind,text}=paletteFound,out=[];if(!text)return out;
 if(kind)out.push({group:'',title:'Tilbage til alt',icon:'left',keep:true,run:()=>paletteFind(text,'',0)});
 for(const id of Object.keys(NYT_KINDS)){
  const [group,icon]=NYT_KINDS[id],mine=rows.filter(row=>row.kind===id),total=Math.max(counts[id]||0,mine.length);
  for(const row of kind?mine:mine.slice(0,2))out.push({group,icon,title:row.title,hint:row.subject||'',text:row.title.toLowerCase().includes(text.toLowerCase())?'':row.text,run:()=>nytOpen(row.target)});
  if(!kind&&total>2)out.push({group,icon:'arrow',title:`Vis alle ${total}`,keep:true,run:()=>paletteFind(text,id,0)});
 }
 return out;
}
function paletteDialog(){
 let dialog=document.getElementById('commandPalette');
 if(dialog)return dialog;
 dialog=document.createElement('dialog');dialog.id='commandPalette';dialog.className='command-palette';dialog.setAttribute('aria-label','Kommandopalet');
 dialog.innerHTML=`<div class="command-palette-search">${ico('search')}<input id="commandPaletteInput" type="text" autocomplete="off" spellcheck="false" placeholder="Søg i alt" aria-label="Søg i alt" role="combobox" aria-expanded="true" aria-autocomplete="list" aria-controls="commandPaletteList"><kbd>esc</kbd></div><div class="command-palette-list" id="commandPaletteList" role="listbox"></div><div class="command-palette-foot"><span><kbd>↑</kbd><kbd>↓</kbd> vælg</span><span><kbd>↵</kbd> åbn</span><span><kbd>⌘K</kbd> åbn og luk</span></div>`;
 document.body.appendChild(dialog);
 const input=dialog.querySelector('input'),list=dialog.querySelector('.command-palette-list');
 input.oninput=()=>{paletteIndex=0;paletteFind(input.value);paletteRender()};
 input.onkeydown=event=>{
  if(event.key==='ArrowDown'||event.key==='ArrowUp'){event.preventDefault();if(paletteShown.length)paletteHighlight((paletteIndex+(event.key==='ArrowDown'?1:-1)+paletteShown.length)%paletteShown.length)}
  else if(event.key==='Enter'&&!event.isComposing){event.preventDefault();paletteRun(paletteIndex)}
 };
 list.onclick=event=>{const row=event.target.closest('[data-command]');if(row)paletteRun(Number(row.dataset.command))};
 // Moving the pointer only moves the marking: drawing the list again replaced the row under a press, and the click was lost.
 list.onmousemove=event=>{const row=event.target.closest('[data-command]');if(row&&Number(row.dataset.command)!==paletteIndex)paletteHighlight(Number(row.dataset.command),false)};
 // A click on the dimmed page around the palette closes it.
 dialog.onclick=event=>{if(event.target===dialog)dialog.close()};
 return dialog;
}
function paletteRender(scroll=true){
 const dialog=paletteDialog(),list=dialog.querySelector('.command-palette-list');
 const typed=dialog.querySelector('input').value.trim();
 paletteShown=[...(paletteFound.kind?[]:paletteMatches(paletteCommands(),typed).slice(0,40)),...(typed?paletteFoundCommands():[])];
 if(paletteIndex>=paletteShown.length)paletteIndex=0;
 let group='';
 list.innerHTML=paletteShown.length?paletteShown.map((command,index)=>{
  const head=command.group!==group?`<div class="command-palette-group">${esc(command.group)}</div>`:'';group=command.group;
  return `${head}<button type="button" class="command-palette-row" role="option" id="commandPaletteOption${index}" data-command="${index}" aria-selected="${index===paletteIndex}">${ico(command.icon||'arrow')}<span>${esc(command.title)}${command.text?`<em>${esc(command.text).replace(/\u0002/g,'<mark>').replace(/\u0003/g,'</mark>')}</em>`:''}</span>${command.hint?`<small>${esc(command.hint)}</small>`:''}</button>`;
 }).join(''):`<p class="command-palette-empty">${paletteFound.busy?'Søger …':`Ingen steder med ${esc('”'+typed+'”')}.`}</p>`;
 paletteHighlight(paletteIndex,scroll);
}
// The marked row, for the eye and for VoiceOver (the search field points at it).
function paletteHighlight(index,scroll=true){
 const dialog=paletteDialog(),rows=[...dialog.querySelectorAll('[data-command]')],input=dialog.querySelector('input');
 paletteIndex=index;rows.forEach(row=>row.setAttribute('aria-selected',String(Number(row.dataset.command)===index)));
 const active=rows.find(row=>Number(row.dataset.command)===index);
 if(active){input.setAttribute('aria-activedescendant',active.id);if(scroll)active.scrollIntoView({block:'nearest'})}else input.removeAttribute('aria-activedescendant');
}
function paletteRun(index){
 const command=paletteShown[index];if(!command)return;
 if(command.keep){command.run();paletteDialog().querySelector('input').focus();return}
 paletteDialog().close();
 try{command.run()}catch(error){toast(error.message)}
}
// True when the palette opened or closed. With another window open ⌘K is left to that window.
function togglePalette(){
 const dialog=paletteDialog();
 if(dialog.open){dialog.close();return true}
 if(document.querySelector('dialog[open]'))return false;
 if(typeof lectioGate==='function'&&lectioGate(snapshot.state))return false;  // Lectio-låsen: ingen genveje ind i appen før login.
 dialog.querySelector('input').value='';paletteFind('');paletteIndex=0;paletteRender();dialog.showModal();dialog.querySelector('input').focus();return true;
}
document.addEventListener('keydown',event=>{
 if((event.metaKey||event.ctrlKey)&&!event.altKey&&!event.shiftKey&&event.key.toLowerCase()==='k'&&togglePalette())event.preventDefault();
});
