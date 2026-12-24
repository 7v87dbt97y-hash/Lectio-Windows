// Elevfeedback in every module, with the tools of Lectio's own tab in a calmer layout. It only reads from Lectio:
// Gem saves on this Mac, and the student copies the text over by hand. There is deliberately no way to send to Lectio.
// Per module: what Lectio holds, the newest text of the draft (the view can be drawn again while the student writes),
// and the text as last saved on this Mac. They outlive a drawing, so an editor a redraw has left behind knows them too.
const moduleFeedbackCache=new Map(),moduleFeedbackDrafts=new Map(),moduleFeedbackSaved=new Map();
const FB_ICON={
 save:'M5 3h11l3 3v15H5zM8 3v6h7V3M8 21v-7h8v7',read:'M12 6C9 4 6 4 3 5v14c3-1 6-1 9 1 3-2 6-2 9-1V5c-3-1-6-1-9 1zM12 6v14',
 undo:'M9 14 4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3',redo:'m15 14 5-5-5-5M20 9H10a6 6 0 0 0 0 12h3',
 cut:'M6 6m-3 0a3 3 0 1 0 6 0a3 3 0 1 0-6 0M6 18m-3 0a3 3 0 1 0 6 0a3 3 0 1 0-6 0M8.1 8 20 20M8.1 16 20 4',copy:'M9 9h11v11H9zM5 15H4V4h11v1',
 clear:'m7 21-4-4L14 6l6 6-9 9zM9 11l6 6M3 21h18',left:'M4 6h16M4 10h10M4 14h16M4 18h10',center:'M4 6h16M7 10h10M4 14h16M7 18h10',right:'M4 6h16M10 10h10M4 14h16M10 18h10',justify:'M4 6h16M4 10h16M4 14h16M4 18h16',
 ol:'M10 6h10M10 12h10M10 18h10M4 5l1-1v4M4 16h2l-2 3h2',ul:'M10 6h10M10 12h10M10 18h10M5 6h.01M5 12h.01M5 18h.01',outdent:'M4 6h16M12 10h8M12 14h8M4 18h16M8 9l-4 3 4 3',indent:'M4 6h16M12 10h8M12 14h8M4 18h16M4 9l4 3-4 3',
 file:'M6 3h8l5 5v13H6zM14 3v5h5',link:'M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1',image:'M3 5h18v14H3zM3 16l5-5 4 4 3-3 6 6M15 9h.01',video:'M3 5h18v14H3zM10 9l5 3-5 3z',audio:'M9 18V6l10-2v12M9 18a3 3 0 1 1-6 0a3 3 0 0 1 6 0zM19 16a3 3 0 1 1-6 0a3 3 0 0 1 6 0z',
 table:'M3 5h18v14H3zM3 10h18M3 15h18M9 5v14M15 5v14',formula:'M18 5H6l6 7-6 7h12',symbol:'M8 20H4v-2c-1-2-1-4-1-6a9 9 0 0 1 18 0c0 2 0 4-1 6v2h-4',quote:'M9 7H5v6h4v-6zM9 13c0 2-1 4-4 4M19 7h-4v6h4v-6zM19 13c0 2-1 4-4 4',section:'M12 5v14M5 12h14',
};
function fbIcon(name){return `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${FB_ICON[name]}"/></svg>`}
function fbTool(command,label,content){return `<button type="button" class="fb-tool" data-fb="${command}" title="${esc(label)}" aria-label="${esc(label)}">${content}</button>`}
function fbInsert(command,label,icon){return `<button type="button" class="fb-tool fb-tool-labelled" data-fb="${command}">${fbIcon(icon)}<span>${esc(label)}</span></button>`}
const FB_SYMBOLS='≈ ≠ ≤ ≥ ± × ÷ √ ∞ π ∑ ∫ ∆ α β γ μ σ € £ § ° → ⇒ ↔ ¿ ¡ ñ é ½ ¼ ²  ³'.split(/\s+/);
const FB_COLORS=['#111827','#b91c1c','#c2410c','#a16207','#15803d','#0369a1','#6d28d9'],FB_MARKS=['#fff176','#b9f6ca','#b3e5fc','#f8bbd0','#e0e0e0'];
function moduleFeedbackToolbar(){
 const swatch=(kind,color)=>`<button type="button" class="fb-swatch" data-fb="${kind}" data-value="${color}" style="background:${color}" aria-label="Farve ${color}"></button>`;
 return `<div class="fb-toolbar" role="toolbar" aria-label="Formatering af elevfeedback">
  <div class="fb-row">
   <div class="fb-group">${fbTool('undo','Fortryd',fbIcon('undo'))}${fbTool('redo','Gentag',fbIcon('redo'))}${fbTool('cut','Klip',fbIcon('cut'))}${fbTool('copy','Kopiér',fbIcon('copy'))}</div>
   <select class="fb-format" data-fb-format aria-label="Formatering"><option value="p">Afsnit</option><option value="h2">Overskrift 1</option><option value="h3">Overskrift 2</option><option value="h4">Overskrift 3</option><option value="pre">Kode</option></select>
   <div class="fb-group">${fbTool('bold','Fed','<b>B</b>')}${fbTool('italic','Kursiv','<i>I</i>')}${fbTool('strikeThrough','Gennemstreget','<s>S</s>')}${fbTool('subscript','Sænket skrift','X<sub>2</sub>')}${fbTool('superscript','Hævet skrift','X<sup>2</sup>')}</div>
   <div class="fb-group">${fbTool('pop-color','Tekstfarve','<span class="fb-letter">A</span>')}${fbTool('pop-mark','Overstregning','<span class="fb-letter fb-letter-mark">A</span>')}${fbTool('removeFormat','Fjern formatering',fbIcon('clear'))}</div>
   <div class="fb-group">${fbTool('justifyLeft','Venstrestil',fbIcon('left'))}${fbTool('justifyCenter','Centrér',fbIcon('center'))}${fbTool('justifyRight','Højrestil',fbIcon('right'))}${fbTool('justifyFull','Lige margener',fbIcon('justify'))}</div>
   <div class="fb-group">${fbTool('insertOrderedList','Nummereret liste',fbIcon('ol'))}${fbTool('insertUnorderedList','Punktliste',fbIcon('ul'))}${fbTool('outdent','Ryk ud',fbIcon('outdent'))}${fbTool('indent','Ryk ind',fbIcon('indent'))}</div>
  </div>
  <div class="fb-row fb-row-insert"><span class="fb-row-label">Indsæt</span>${fbInsert('section','Nyt afsnit','section')}${fbInsert('file','Fil','file')}${fbInsert('pop-link','Link','link')}${fbInsert('image','Billede','image')}${fbInsert('video','Video','video')}${fbInsert('audio','Lyd','audio')}${fbInsert('pop-table','Tabel','table')}${fbInsert('pop-formula','Formel','formula')}${fbInsert('pop-symbol','Symbol','symbol')}${fbInsert('quote','Citat','quote')}</div>
  <div class="fb-pop" data-fb-pop="color" hidden>${FB_COLORS.map(c=>swatch('foreColor',c)).join('')}</div>
  <div class="fb-pop" data-fb-pop="mark" hidden>${FB_MARKS.map(c=>swatch('hiliteColor',c)).join('')}<button type="button" class="btn" data-fb="hiliteColor" data-value="transparent">Ingen</button></div>
  <form class="fb-pop" data-fb-pop="link" hidden><label>Adresse<input name="url" type="url" placeholder="https://" required></label><label>Tekst<input name="text" placeholder="Valgfri"></label><button class="btn">Indsæt link</button></form>
  <form class="fb-pop" data-fb-pop="video" hidden><label>Videoadresse<input name="url" type="url" placeholder="https://" ></label><button class="btn">Indsæt link</button><button type="button" class="btn" data-fb="video-file">Vælg videofil</button></form>
  <form class="fb-pop" data-fb-pop="table" hidden><label>Rækker<input name="rows" type="number" min="1" max="30" value="3"></label><label>Kolonner<input name="cols" type="number" min="1" max="10" value="3"></label><button class="btn">Indsæt tabel</button></form>
  <form class="fb-pop" data-fb-pop="formula" hidden><label>Formel<input name="formula" placeholder="DB = 120 - 80 = 40" required></label><button class="btn">Indsæt formel</button></form>
  <div class="fb-pop fb-pop-symbols" data-fb-pop="symbol" hidden>${FB_SYMBOLS.map(s=>`<button type="button" class="fb-tool" data-fb="symbol" data-value="${esc(s)}">${esc(s)}</button>`).join('')}</div>
  <input type="file" data-fb-input hidden>
 </div>`;
}
// The module itself says something is to be handed in under Elevfeedback, in the teacher's message or a material:
// "Aflever jeres svar under elevfeedback", "Upload it to Elevfeedback". A mere mention, or an earlier lesson's, is not enough.
function moduleAsksForFeedback(m){
 const texts=[m?.note,m?.homework_text,m?.other_text,...(m?.links||[]).map(link=>link?.text)];
 return texts.some(text=>String(text||'').split(/[\n.!?]+/).some(line=>/elev[\s-]?feedback/i.test(line)
  &&/aflever|upload|\bdel\b|\bdele\b|\blæg|\bligge|\bskriv|\bindsend|\bsend|\bsubmi|\bhand\s+in|\bpost\b|\bshare|\bsube|\bentrega/i.test(line)
  &&!/\bi\s+(?:man|tirs|ons|tors|fre|lør|søn)dags\b|\bi\s+går\b|sidste\s+gang|\b(?:har|havde)\s+(?:\w+\s+)?(?:afleveret|uploadet)/i.test(line)));
}
function moduleFeedbackPanel(m){
 if(!/\/aktivitet\/aktivitetforside2\.aspx/i.test(String(m?.url||'')))return '';
 return modulePanel('Elevfeedback',`<div class="fb-lectio" data-module-feedback="${esc(m.url)}" role="status"><p class="small muted">Henter fra Lectio …</p></div>
  <div class="fb-editor-card">${moduleFeedbackToolbar()}<div class="fb-editor" data-fb-editor contenteditable="true" role="textbox" aria-multiline="true" aria-label="Din elevfeedback" data-placeholder="Skriv noter eller svar på lærerens spørgsmål her …"></div></div>
  <div class="fb-actions"><button type="button" class="btn primary" data-fb-save>${fbIcon('save')}Gem</button><button type="button" class="btn" data-fb-read aria-pressed="false">${fbIcon('read')}<span>Læs</span></button><button type="button" class="btn" data-fb-copy>${fbIcon('copy')}Kopiér til Lectio</button><span class="fb-status small muted" data-fb-status role="status"></span></div>
  <p class="small muted fb-note">Gem gemmer kun på din Mac. Appen sender ikke noget til Lectio: kopiér teksten, og indsæt den selv under Elevfeedback i Lectio.</p>`,'module-feedback'+(moduleAsksForFeedback(m)?' module-feedback-asked':' module-is-collapsed'));
}
// Text from the web or an old draft may carry anything: only plain formatting and the app's own inserts survive.
const FB_TAGS=new Set('P BR DIV SPAN B STRONG I EM U S STRIKE SUB SUP H2 H3 H4 PRE CODE BLOCKQUOTE UL OL LI A TABLE THEAD TBODY TR TH TD IMG AUDIO VIDEO FONT'.split(' '));
const FB_DROP=new Set('SCRIPT STYLE IFRAME OBJECT EMBED LINK META FORM INPUT BUTTON TEXTAREA SELECT SVG MATH TEMPLATE'.split(' '));
function fbCleanStyle(style){
 return String(style||'').split(';').map(rule=>rule.trim()).filter(rule=>/^(?:color|background-color|text-align|margin-left|padding-left)\s*:\s*[#\w\s(),.%-]+$/i.test(rule)&&!/url|expression/i.test(rule)).join(';');
}
function moduleFeedbackClean(html){
 const doc=new DOMParser().parseFromString(String(html||''),'text/html');
 const walk=node=>{
  for(const el of [...node.children]){
   // SVG and MathML elements have a lower-case tagName ("svg", "math"): compared in upper case, they are dropped too.
   if(FB_DROP.has(el.tagName.toUpperCase())){el.remove();continue}
   walk(el);
   if(!FB_TAGS.has(el.tagName)){el.replaceWith(...el.childNodes);continue}
   const keep={};
   const style=fbCleanStyle(el.getAttribute('style'));if(style)keep.style=style;
   for(const name of ['colspan','rowspan'])if(/^\d{1,2}$/.test(el.getAttribute(name)||''))keep[name]=el.getAttribute(name);
   const src=el.getAttribute('src')||'',href=el.getAttribute('href')||'',cls=el.getAttribute('class')||'';
   if(el.tagName==='A'){
    if(/^https?:\/\//i.test(href)){keep.href=href;keep.target='_blank';keep.rel='noopener noreferrer'}
    if(cls==='fb-file'&&/^[0-9a-f]{16}$/.test(el.dataset.fileId||'')){keep.class='fb-file';keep['data-file-id']=el.dataset.fileId}
   }
   if(el.tagName==='SPAN'&&cls==='fb-formula')keep.class='fb-formula';
   if(el.tagName==='IMG'){if(!/^data:image\/(?:png|jpe?g|gif|webp);base64,/i.test(src)){el.remove();continue}keep.src=src;keep.alt=el.getAttribute('alt')||''}
   if(el.tagName==='AUDIO'||el.tagName==='VIDEO'){if(!/^data:(?:audio|video)\/[\w.+-]+;base64,/i.test(src)){el.remove();continue}keep.src=src;keep.controls=''}
   for(const attribute of [...el.attributes])el.removeAttribute(attribute.name);
   for(const [name,value] of Object.entries(keep))el.setAttribute(name,value);
  }
 };
 walk(doc.body);return doc.body.innerHTML;
}
function moduleFeedbackLectioHtml(data){
 const text=(data.lines||[]).map(line=>`<p>${esc(line)}</p>`).join('');
 const files=(data.files||[]).map((file,index)=>`<button type="button" class="btn" data-feedback-file="${index}">${fbIcon('file')}${esc(file.label)}</button>`).join('');
 if(!text&&!files)return '<p class="small muted">Du har ikke skrevet noget under elevfeedback i Lectio.</p>';
 return `<h4>Det står i Lectio</h4>${text}${files?`<div class="fb-files">${files}</div>`:''}`;
}
function fbFileData(file){return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result));reader.onerror=()=>reject(new Error('Filen kunne ikke læses.'));reader.readAsDataURL(file)})}
async function bindModuleFeedback(root=document){
 const host=root.querySelector?.('[data-module-feedback]');if(!host)return;
 const url=host.dataset.moduleFeedback,panel=host.closest('.module-feedback'),editor=panel.querySelector('[data-fb-editor]'),status=panel.querySelector('[data-fb-status]'),toolbar=panel.querySelector('.fb-toolbar'),input=panel.querySelector('[data-fb-input]');
 let range=null,timer=null;
 const say=text=>{status.textContent=text};
 const stamp=value=>{const day=new Date(value);return Number.isNaN(day.getTime())?'':day.toLocaleString('da-DK',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})};
 // True when the text is on the Mac. The draft there is read first when it is not known yet (still on its way, or the reading
 // failed): new words saved without it replaced it.
 const save=async()=>{
  clearTimeout(timer);
  if(!moduleFeedbackSaved.has(url)){try{await readDraft(true)}catch(e){say(e.message);return false}if(!moduleFeedbackSaved.has(url))return false;clearTimeout(timer)}
  // An editor a redraw has left behind still saves (the last words may be in it), but the newest text, which is in memory.
  const html=moduleFeedbackClean(host.isConnected?editor.innerHTML:moduleFeedbackDrafts.get(url)??editor.innerHTML);moduleFeedbackDrafts.set(url,html);
  if(html===(moduleFeedbackSaved.get(url)??''))return true;
  try{const updated=new Date().toISOString();await api('feedback-draft',{operation:'save',url,html,updated});moduleFeedbackSaved.set(url,html);say('Gemt på din Mac · '+stamp(updated));return true}
  catch(e){say(e.message);return false}
 };
 const changed=()=>{moduleFeedbackDrafts.set(url,editor.innerHTML);say('Ikke gemt endnu');clearTimeout(timer);timer=setTimeout(save,900)};
 const remember=()=>{const selection=getSelection();if(selection.rangeCount&&editor.contains(selection.anchorNode))range=selection.getRangeAt(0).cloneRange()};
 const restore=()=>{editor.focus();if(range){const selection=getSelection();selection.removeAllRanges();selection.addRange(range)}};
 const closePops=()=>toolbar.querySelectorAll('[data-fb-pop]').forEach(pop=>pop.hidden=true);
 const insert=html=>{restore();document.execCommand('insertHTML',false,html);remember();changed()};
 // A chosen file is read and put on the Mac first. Is the lesson drawn again by then, or its window closed, it is put last
 // in the text shown now, else in the draft; this editor's own text is older and must not replace the newest.
 const insertRead=html=>{
  if(host.isConnected&&host.closest('dialog')?.open!==false)return insert(html);
  const shown=bindModuleFeedback.shown;if(shown?.isConnected&&shown.dataset.moduleFeedback===url)return bindModuleFeedback.append(html);
  moduleFeedbackDrafts.set(url,(moduleFeedbackDrafts.get(url)??'')+html);save();
 };
 const run=(command,value=null)=>{restore();document.execCommand('styleWithCSS',false,true);document.execCommand(command,false,value);remember();paintState();changed()};
 const paintState=()=>{toolbar.querySelectorAll('[data-fb]').forEach(button=>{const command=button.dataset.fb;if(['bold','italic','strikeThrough','subscript','superscript','insertOrderedList','insertUnorderedList','justifyLeft','justifyCenter','justifyRight','justifyFull'].includes(command))button.setAttribute('aria-pressed',String(document.queryCommandState(command)))})};
 const pickFile=accept=>new Promise(resolve=>{input.accept=accept;input.value='';input.onchange=()=>resolve(input.files[0]||null);input.click()});
 const insertMedia=async kind=>{
  const file=await pickFile(kind+'/*');if(!file)return;
  if(file.size>25_000_000){toast('Vælg en fil på højst 25 MB.');return}
  try{const data=moduleFeedbackClean(kind==='image'?`<img src="${await fbFileData(file)}" alt="${esc(file.name)}">`:`<${kind} src="${await fbFileData(file)}" controls></${kind}>`);if(!data){toast('Filtypen kan ikke indsættes her.');return}insertRead(data+'<p><br></p>')}catch(e){toast(e.message)}
 };
 const insertFile=async()=>{
  const file=await pickFile('');if(!file)return;
  if(file.size>25_000_000){toast('Vælg en fil på højst 25 MB.');return}
  say('Gemmer filen på din Mac …');
  try{const data=(await fbFileData(file)).split(',')[1]||'';const added=await api('feedback-draft',{operation:'attach',url,name:file.name,data},60000);insertRead(`<a class="fb-file" data-file-id="${esc(added.id)}">${esc(added.name)}</a>&nbsp;`)}catch(e){say(e.message)}
 };
 // Escape in an open small panel (link, table, formula, symbol, colour) closes only that panel, not the module window
 // around it, and gives the writing back its place.
 toolbar.addEventListener?.('keydown',event=>{
  if(event.key!=='Escape')return;const open=[...toolbar.querySelectorAll('[data-fb-pop]')].find(pop=>!pop.hidden);if(!open)return;
  event.preventDefault();event.stopPropagation();closePops();restore();
 });
 toolbar.onmousedown=event=>{if(event.target.closest('button'))event.preventDefault()};
 toolbar.onclick=event=>{
  const button=event.target.closest('[data-fb]');if(!button||editor.getAttribute('contenteditable')==='false')return;
  const command=button.dataset.fb,value=button.dataset.value;
  if(command.startsWith('pop-')||command==='video'){const name=command.replace('pop-',''),pop=toolbar.querySelector(`[data-fb-pop="${name}"]`),show=pop.hidden;closePops();pop.hidden=!show;pop.querySelector('input')?.focus();return}
  closePops();
  if(command==='image'||command==='audio')return void insertMedia(command);
  if(command==='video-file')return void insertMedia('video');
  if(command==='file')return void insertFile();
  if(command==='symbol')return insert(esc(value));
  if(command==='quote')return run('formatBlock','<blockquote>');
  if(command==='section')return insert('<h3><br></h3><p><br></p>');
  if(command==='cut'||command==='copy'){restore();document.execCommand(command);remember();if(command==='cut')changed();return}
  run(command,value||null);
 };
 toolbar.querySelector('[data-fb-format]').onchange=event=>{run('formatBlock','<'+event.target.value+'>');event.target.value='p'};
 toolbar.querySelectorAll('form[data-fb-pop]').forEach(form=>form.onsubmit=event=>{
  event.preventDefault();const values=new FormData(form),kind=form.dataset.fbPop;
  if(kind==='link'||kind==='video'){
   const address=String(values.get('url')||'').trim();if(!/^https?:\/\//i.test(address)){toast('Skriv en adresse, der starter med https://');return}
   insert(`<a href="${esc(address)}" target="_blank" rel="noopener noreferrer">${esc(String(values.get('text')||'').trim()||address)}</a>&nbsp;`);
  }else if(kind==='table'){
   const rows=Math.min(30,Math.max(1,Number(values.get('rows'))||1)),cols=Math.min(10,Math.max(1,Number(values.get('cols'))||1));
   insert(`<table><tbody>${Array.from({length:rows},()=>`<tr>${'<td><br></td>'.repeat(cols)}</tr>`).join('')}</tbody></table><p><br></p>`);
  }else if(kind==='formula')insert(`<span class="fb-formula">${esc(String(values.get('formula')||''))}</span>&nbsp;`);
  form.reset();closePops();
 });
 editor.oninput=changed;
 editor.onkeyup=editor.onmouseup=()=>{remember();paintState()};
 editor.onpaste=event=>{const html=event.clipboardData?.getData('text/html');if(html){event.preventDefault();insert(moduleFeedbackClean(html))}};
 editor.onclick=event=>{
  const file=event.target.closest?.('a.fb-file');if(!file)return;event.preventDefault();
  api('feedback-draft',{operation:'open',url,id:file.dataset.fileId}).catch(e=>toast(e.message));
 };
 panel.querySelector('[data-fb-save]').onclick=async()=>{
  if(!await save()){toast('Teksten er ikke gemt. '+status.textContent);return}
  if(!status.textContent.startsWith('Gemt'))say('Gemt på din Mac');toast('Gemt på din Mac. Intet er sendt til Lectio.');
 };
 const readButton=panel.querySelector('[data-fb-read]');
 readButton.onclick=()=>{
  const reading=editor.getAttribute('contenteditable')==='true';
  editor.setAttribute('contenteditable',String(!reading));closePops();
  toolbar.classList.toggle('is-reading',reading);readButton.setAttribute('aria-pressed',String(reading));readButton.querySelector('span').textContent=reading?'Rediger':'Læs';
 };
 panel.querySelector('[data-fb-copy]').onclick=async()=>{
  const html=moduleFeedbackClean(editor.innerHTML),text=editor.innerText;
  if(!text.trim()&&!html.includes('<img')){toast('Der er ikke noget at kopiere endnu.');return}
  try{await navigator.clipboard.write([new ClipboardItem({'text/html':new Blob([html],{type:'text/html'}),'text/plain':new Blob([text],{type:'text/plain'})})]);toast('Kopieret. Indsæt det selv under Elevfeedback i Lectio.')}
  catch{const selection=getSelection(),all=document.createRange();all.selectNodeContents(editor);selection.removeAllRanges();selection.addRange(all);toast(document.execCommand('copy')?'Kopieret. Indsæt det selv under Elevfeedback i Lectio.':'Teksten er markeret. Tryk ⌘C for at kopiere.')}
 };
 // The text in memory is newest: the view can be drawn again while the student writes. The draft on the Mac is read the
 // first time (again if that failed); text written before it came stays after it, caret and all, so neither is lost.
 // closed: the module's window is gone, and what was typed is saved from memory; an editor drawn since does it itself.
 const readDraft=async(closed=false)=>{
  const draft=await api('feedback-draft',{operation:'load',url});
  if(moduleFeedbackSaved.has(url))return;
  const html=moduleFeedbackClean(draft.html);
  if(!host.isConnected){if(closed&&bindModuleFeedback.shown===host){moduleFeedbackSaved.set(url,html);moduleFeedbackDrafts.set(url,html+(moduleFeedbackDrafts.get(url)??''))}return}
  if(moduleFeedbackDrafts.has(url)){moduleFeedbackSaved.set(url,html);if(html)editor.insertAdjacentHTML('afterbegin',html);changed()}
  else{editor.innerHTML=html;const shown=moduleFeedbackClean(editor.innerHTML);moduleFeedbackSaved.set(url,shown);moduleFeedbackDrafts.set(url,shown);if(draft.updated)say('Gemt på din Mac · '+stamp(draft.updated))}
 };
 bindModuleFeedback.shown=host;bindModuleFeedback.append=html=>{editor.insertAdjacentHTML('beforeend',html);changed()};
 if(moduleFeedbackDrafts.has(url))editor.innerHTML=moduleFeedbackClean(moduleFeedbackDrafts.get(url));
 if(!moduleFeedbackSaved.has(url))try{await readDraft()}catch(e){say(e.message)}
 const paint=data=>{
  if(!host.isConnected)return;
  host.innerHTML=moduleFeedbackLectioHtml(data);
  host.querySelectorAll('[data-feedback-file]').forEach(button=>button.onclick=async()=>{
   try{await api('lectio-feature-file',{feature:'activity',url:data.files[Number(button.dataset.feedbackFile)].url},120000);toast('Filen er åbnet i dit program.')}catch(e){toast(e.message)}
  });
 };
 // A folded panel asks Lectio nothing until the student opens it.
 const read=async()=>{
  if(panel.dataset.feedbackRead)return;panel.dataset.feedbackRead='1';
  if(moduleFeedbackCache.has(url)){paint(moduleFeedbackCache.get(url));return}
  try{const data=await api('lectio-module-feedback',{url},60000);moduleFeedbackCache.set(url,data);paint(data)}
  catch(e){if(host.isConnected)host.innerHTML=`<p class="small muted">Elevfeedback kunne ikke hentes fra Lectio: ${esc(e.message)}</p>`}
 };
 if(!panel.classList.contains('module-is-collapsed'))return read();
 new MutationObserver((_,observer)=>{if(!panel.classList.contains('module-is-collapsed')){observer.disconnect();read()}}).observe(panel,{attributes:true,attributeFilter:['class']});
}
