// A lesson with no content has it on top, open; a lesson with content has it folded at the very bottom. A field where the student writes "21" or "opgave 26.7" and the app shows it from the
// subject's books. Each find lands under the ones before it. It is only shown, until the student presses
// "Lav opgaven" on an exercise: then it is treated as if the teacher had put it on the lesson, set up and answered.
// A chapter is reading, with nothing to answer; the chapter of an exercise is read as its material by itself.
const moduleChapterFinds=new Map();
// The finds stay in their lesson, also after a restart: fetched once, so the lesson can show them when it opens.
async function loadModuleChapterFinds(){
 try{
  const data=await api('lectio-module-chapter',{operation:'all'},15000);
  for(const [url,links] of Object.entries(data.finds||{}))moduleChapterFinds.set(url,links);
  const view=openModuleView;
  if(view&&moduleChapterFinds.get(view.module?.url)?.length&&!$('#detailBody .module-chapter-find')&&$('#detail').open){const detail=scheduleModuleCache.get(view.module.url)?.detail;if(detail){view.signature='';paintOpenModule(view,detail)}}
 }catch{}
}
setTimeout(loadModuleChapterFinds,0);
function moduleIsEmpty(m,links,texts){
 return !links.length&&![texts.note,texts.homework_text,texts.other_text].some(text=>moduleHasText(withoutLectioPlaceholders(text)));
}
function moduleChapterPanel(m,below=false){
 return modulePanel('Find kapitler, opgaver og formler',`<form class="module-chapter-form" data-module-chapter="${esc(m.url)}" data-chapter-title="${esc(m.title||'')}" data-chapter-subject="${esc(m.subject||subjectName(subject(m)))}"><input type="text" name="query" maxlength="120" autocomplete="off" aria-label="Find kapitler, opgaver og formler i fagets bøger"><button type="submit" class="btn primary">Find</button></form><p class="module-chapter-status" role="status" aria-live="polite"></p><div class="module-chapter-excerpts"></div><div class="module-resources module-chapter-results"></div>`,'module-chapter'+(below?' module-chapter-below':''));
}
// For words ("Overskudsgraden", "AIDA-modellen") the books' own blocks, shown as a chapter found is shown: a book card
// with the cover and the words as its title, the book's bar in its own colour, and each page in the book's own type
// with its title, the blocks in the book's order under the book's own headings and "…" where the book has more between
// two of them. The AI only pointed the blocks out; nothing is fetched or summed up. Kept with the lesson; the pages
// they are from stand as finds under them.
const moduleChapterExcerpts=new Map();
const moduleExcerptRequests=new Map();
function moduleExcerptPages(items){
 const pages=new Map();
 for(const item of items||[]){
  if(!pages.has(item.url))pages.set(item.url,{url:item.url,title:String(item.page_title||'').trim(),book:item.book||'',blocks:new Map()});
  pages.get(item.url).blocks.set(item.block,item);
 }
 // The section's own look as the book has it (the intro without a frame, a box with the book's mark at its heading).
 const look=block=>{const kinds=String(block.section_kind||'').split(/\s+/).filter(kind=>/^ibog-[a-z-]{1,30}$/.test(kind));return (kinds.includes('ibog-section')?kinds:['ibog-section',...kinds]).join(' ')};
 return [...pages.values()].map(page=>{
  const blocks=[...page.blocks.values()].sort((a,b)=>(a.position??0)-(b.position??0));
  let out='',section,heading,last=null;
  for(const block of blocks){
   const place=block.section??0;
   if(place!==section){out+=(section===undefined?'':'</section>')+`<section class="${esc(look(block))}">`;section=place;heading=undefined;last=null}
   const own=String(block.heading||'').trim(),shown=own===page.title?'':own;
   if(shown&&shown!==heading){const level=Math.min(Math.max(Number(block.level)||3,2),6);out+=`<h${level}>${esc(shown)}</h${level}>`;heading=shown}
   else if(last!==null&&block.position!=null&&block.position!==last+1)out+='<p class="module-excerpt-gap" title="Bogen har mere tekst her">…</p>';
   out+=String(block.html||'').replace(/<img (?![^>]*\bdecoding=)/g,'<img decoding="async" ');
   last=block.position??null;
  }
  if(section!==undefined)out+='</section>';
  return {...page,html:`<article class="book-reading-section" data-excerpt-page="${esc(page.url)}"><div class="ibog-page">${page.title?`<h2>${esc(page.title)}</h2>`:''}${out}</div></article>`};
 });
}
// Open unless the student folded it: the formula is what the search was for.
function moduleExcerptOpenKey(moduleUrl,excerpt){return JSON.stringify(['book-excerpt',moduleUrl,excerpt.id])}
function moduleExcerptIsOpen(moduleUrl,excerpt){return typeof moduleSectionsOpen==='undefined'||moduleSectionsOpen.get(moduleExcerptOpenKey(moduleUrl,excerpt))!==false}
// moduleUrl: the lesson, so "Se bogen i iBog" opens the page the blocks are from (the server only opens pages kept for it).
function moduleExcerptMarkup(excerpt,moduleUrl=''){
 const items=excerpt.items||[],pages=moduleExcerptPages(items),books=new Map(),covers=excerpt.covers||{};
 for(const page of pages){if(!books.has(page.book))books.set(page.book,[]);books.get(page.book).push(page)}
 const id='moduleExcerpt-'+String(excerpt.id||'').replace(/[^\w-]/g,''),ids=[...books.keys()].map((_,index)=>id+'-'+index),first=pages[0]?.book||'';
 const open=moduleExcerptIsOpen(moduleUrl,excerpt),query=String(excerpt.query||'').trim(),title=query.charAt(0).toLocaleUpperCase('da')+query.slice(1);
 const regions=[...books.entries()].map(([book,list],index)=>`<section id="${ids[index]}" class="module-inline-reading module-excerpt-reading" data-excerpt-book="${esc(book)}"${open?'':' hidden'}><header class="ibog-bar"><span class="ibog-bar-mark" aria-hidden="true"></span><strong>${esc(book||'iBog')}</strong></header><div class="module-theory-scroll" tabindex="0" role="region" aria-label="Bogens tekst om ${esc(query)}">${list.map(page=>page.html).join('')}</div></section>`).join('');
 const origin=moduleUrl?`<div class="module-reading-origin module-excerpt-origin"${open?'':' hidden'}>${pages.map(page=>`<button type="button" class="module-origin-link" data-material-url="${esc(page.url)}" data-module-url="${esc(moduleUrl)}">${pages.length>1?'Se '+esc(page.title||'siden')+' i iBog':'Se bogen i iBog'}</button>`).join('')}</div>`:'';
 const formulas=items.filter(item=>item.group==='formel').length,explanations=items.length-formulas;
 const count=[formulas?`${formulas} ${formulas===1?'formel eller model':'formler og modeller'}`:'',explanations?`${explanations} ${explanations===1?'forklaring':'forklaringer'}`:''].filter(Boolean).join(' og ');
 const from=[count,pages.map(page=>page.title).filter(Boolean).join(' · ')].filter(Boolean).join(' fra ');
 const logo=covers[first]?`<img class="module-book-logo module-book-cover" src="${esc(covers[first])}" alt="${esc(first||'Bogforside')}">`:typeof moduleBookLogo==='function'?moduleBookLogo({book_title:first}):`<span class="module-book-logo" aria-hidden="true">${ico('book')}</span>`;
 return `<article class="module-resource module-book-resource module-chapter-excerpt" data-excerpt-id="${esc(excerpt.id)}"><button type="button" class="module-chapter-remove" aria-label="Fjern ${esc(query)}">${ico('close')}</button><div class="module-resource-top"><div class="module-book-summary module-book-heading-toggle"><span class="module-book-icon">${logo}</span><div class="module-book-summary-content"><h4 class="module-book-title"><button type="button" class="module-book-reading-toggle" data-excerpt-toggle aria-controls="${ids.join(' ')}" aria-expanded="${open}" aria-label="${open?'Skjul':'Vis'} bogens tekst om ${esc(query)}"><span>${esc(title)}</span>${ico('arrow')}</button></h4><p class="module-source-from">${esc(from)}</p></div></div></div>${regions}${origin}</article>`;
}
// The card comes alive as a chapter card does: the book's colour, figures that open large, the book's own links, full
// screen, the soft fold, and "Se bogen i iBog".
function moduleExcerptCard(box,m,excerpt){
 [...box.querySelectorAll('[data-excerpt-id]')].find(card=>card.dataset.excerptId===excerpt.id)?.remove();
 box.insertAdjacentHTML('beforeend',moduleExcerptMarkup(excerpt,m.url));
 const card=box.lastElementChild,covers=excerpt.covers||{};
 const button=card.querySelector('[data-excerpt-toggle]'),regions=[...card.querySelectorAll('.module-excerpt-reading')],origin=card.querySelector('.module-excerpt-origin');
 for(const region of regions){
  if(typeof paintBookColor==='function')paintBookColor(region,covers[region.dataset.excerptBook]||'');
  region.querySelectorAll('[data-excerpt-page]').forEach(page=>{if(typeof bindBookLinks==='function')bindBookLinks(page,page.dataset.excerptPage)});
  region.querySelectorAll('.module-theory-scroll img').forEach(img=>{img.tabIndex=0;img.setAttribute('role','button');img.setAttribute('aria-label','Se figur i stor størrelse');img.onclick=()=>showImageViewer(img);img.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();showImageViewer(img)}}});
  if(typeof makeFullscreenable==='function')makeFullscreenable(region);
 }
 const query=String(excerpt.query||'').trim();
 const toggle=()=>{
  const open=button.getAttribute('aria-expanded')!=='true';
  button.setAttribute('aria-expanded',String(open));button.setAttribute('aria-label',(open?'Skjul':'Vis')+' bogens tekst om '+query);
  regions.forEach((region,index)=>typeof foldBookReading==='function'?foldBookReading(region,index===regions.length-1?origin:null,open,true):(region.hidden=!open));
  if(typeof foldBookReading!=='function'&&origin)origin.hidden=!open;
  if(typeof moduleSectionsOpen!=='undefined')moduleSectionsOpen.set(moduleExcerptOpenKey(m.url,excerpt),open);
 };
 if(button)button.onclick=toggle;
 const heading=card.querySelector('.module-book-summary');
 if(heading)heading.onclick=event=>{if(!event.target.closest('button,a,details,summary,input'))toggle()};
 // "Se bogen i iBog" opens the page itself, as on the chapter cards, to check the blocks against the book.
 if(typeof bindMaterialActions==='function')bindMaterialActions(card);
 card.querySelector('.module-chapter-remove').onclick=()=>{
  moduleChapterExcerpts.set(m.url,(moduleChapterExcerpts.get(m.url)||[]).filter(item=>item.id!==excerpt.id));
  card.remove();
  api('lectio-module-chapter',{operation:'remove-excerpt',url:m.url,excerpt_id:excerpt.id},15000).catch(e=>toast(e.message));
 };
 return card;
}
// A new search for the same words takes the place of the earlier one (the server keeps only the newest too).
function moduleExcerptRemember(url,excerpt){
 const query=text=>String(text||'').replace(/\s+/g,' ').trim().toLowerCase();
 moduleChapterExcerpts.set(url,[...(moduleChapterExcerpts.get(url)||[]).filter(item=>item.id!==excerpt.id&&query(item.query)!==query(excerpt.query)),excerpt]);
}
async function loadModuleExcerpts(box,m){
 if(!moduleChapterExcerpts.has(m.url)){
  let request=moduleExcerptRequests.get(m.url);
  if(!request){
   request=api('lectio-module-chapter',{operation:'excerpts',url:m.url},30000).then(data=>{
    const newer=moduleChapterExcerpts.get(m.url)||[];
    moduleChapterExcerpts.set(m.url,data.excerpts||[]);
    for(const item of newer)moduleExcerptRemember(m.url,item);
   }).finally(()=>moduleExcerptRequests.delete(m.url));
   moduleExcerptRequests.set(m.url,request);
  }
  try{await request}
  catch{return}
 }
 if(!box.isConnected)return;
 const shown=new Set([...box.querySelectorAll('[data-excerpt-id]')].map(card=>card.dataset.excerptId));
 for(const excerpt of moduleChapterExcerpts.get(m.url)||[])if(!shown.has(excerpt.id))moduleExcerptCard(box,m,excerpt);
}
// "Opgave 22.1: …" or a case: something to answer. A section like "22.1 Organisering af …" is reading.
function moduleChapterIsExercise(link){return String(link.matched_book_reference||'').startsWith('exercise ')||/^\s*(?:opgave|case)\b/i.test(String(link.title||''))}
// The find becomes the lesson's task: set up and answered like one the teacher put there. Only this one; the
// lesson's other answers are left as they are.
async function moduleChapterAssign(m,link,button){
 if(!snapshot.ai?.connected){toast('Forbind AI under Forbindelser først.');return}
 const label=button.textContent,view=typeof openModuleView!=='undefined'&&openModuleView?.module?.url===m.url?openModuleView:null;
 button.disabled=true;button.textContent='Sætter i gang …';
 try{
  const model=view?.modelSettings?{model_selection:{id:view.modelSettings.model,reasoning_effort:view.modelSettings.reasoning_effort}}:{};
  const job=await moduleWork(m.url,'update',stage=>moduleActivityEvent(m.url,stage),undefined,{writing_style:view?.writingStyle?.selected||'standard',...model,finds:[link.url]});
  try{await refresh(true)}catch{}
  toast(job.result?.new_work?`${link.title} bliver sat op og besvaret som en opgave i modulet.`:`${link.title} er allerede lavet i modulet.`);
  if(button.isConnected)button.textContent='Lagt i modulet';
 }catch(e){toast(e.message||'Opgaven kunne ikke sættes i gang.');if(button.isConnected){button.disabled=false;button.textContent=label}}
}
function moduleChapterCard(results,m,link){
 const {toggle,reading}=moduleBookReading(m,link,true);
 const assign=moduleChapterIsExercise(link)?`<div class="module-chapter-actions"><button type="button" class="btn primary module-chapter-assign" title="Sætter opgaven op og besvarer den, som om læreren havde lagt den på modulet.">Lav opgaven</button></div>`:'';
 results.insertAdjacentHTML('beforeend',`<article class="module-resource module-book-resource module-chapter-find" data-chapter-url="${esc(link.url)}"><button type="button" class="module-chapter-remove" aria-label="Fjern ${esc(link.title)}">${ico('close')}</button><div class="module-resource-top">${toggle}</div>${reading}${assign}</article>`);
 const card=results.lastElementChild;
 // The heading the search found inside the page ("AIDAE-modellen"): the page opens there (showBookAnchor).
 if(link.section&&card.dataset)card.dataset.chapterSection=link.section;
 const assignButton=card.querySelector?.('.module-chapter-assign');
 if(assignButton)assignButton.onclick=()=>moduleChapterAssign(m,link,assignButton);
 card.querySelector('.module-chapter-remove').onclick=()=>{
  const found=moduleChapterFinds.get(m.url)||[];
  moduleChapterFinds.set(m.url,found.filter(item=>item.url!==link.url));
  card.remove();
  api('lectio-module-chapter',{operation:'remove',url:m.url,link_url:link.url},15000).catch(e=>toast(e.message));
 };
 bindModuleReadings(card);
 return card;
}
function moduleChapterOpenState(m,link,open){
 moduleSectionsOpen.set(JSON.stringify(['book-reading',JSON.stringify([m.url,link.url,link.title,link.source_file])]),open);
}
// A search keeps going while the lesson is painted again (a refresh of the open lesson makes the panel anew, and a
// search for words takes a minute): what it is doing is kept here, and its answer lands in the panel shown when it comes.
const moduleChapterSearching=new Map();
function moduleChapterLive(url){
 const form=[...document.querySelectorAll('[data-module-chapter]')].find(item=>item.dataset.moduleChapter===url);
 if(!form)return null;
 const panel=form.parentElement;
 return {form,button:form.querySelector('button'),status:panel.querySelector('.module-chapter-status'),results:panel.querySelector('.module-chapter-results'),excerpts:panel.querySelector('.module-chapter-excerpts')};
}
// The answer is kept with the lesson first, so a lesson painted later shows it; then it is shown in the panel (live) if
// the lesson is open.
function moduleChapterFound(m,query,data,live){
 const url=m.url,links=data.links||[];
 const clear=()=>{if(live&&live.form.elements.query.value.trim()===query)live.form.elements.query.value=''};
 if(data.excerpt&&(live?live.excerpts:true)){
  // The book's formula and explanations come first; the pages they are from stand folded under them.
  moduleExcerptRemember(url,data.excerpt);
  const known=[...(moduleChapterFinds.get(url)||[])],fresh=links.filter(link=>!known.some(item=>item.url===link.url));
  moduleChapterFinds.set(url,[...known,...fresh]);
  for(const link of fresh)moduleChapterOpenState(m,link,false);
  if(!live)return;
  const card=moduleExcerptCard(live.excerpts,m,data.excerpt);
  for(const link of fresh)if(![...live.results.querySelectorAll('[data-chapter-url]')].some(item=>item.dataset.chapterUrl===link.url))moduleChapterCard(live.results,m,link);
  live.status.textContent=data.message||'';clear();
  card.scrollIntoView?.({block:'nearest',behavior:typeof matchMedia==='function'&&matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});
  return;
 }
 const known=[...(moduleChapterFinds.get(url)||[])];
 // A page shown already, now found for another heading inside it: its card is made again and opens at that heading.
 for(const link of links.filter(link=>link.section&&known.some(item=>item.url===link.url&&item.section!==link.section))){
  if(live)[...live.results.querySelectorAll('[data-chapter-url]')].find(card=>card.dataset.chapterUrl===link.url)?.remove();
  known.splice(known.findIndex(item=>item.url===link.url),1);
 }
 const fresh=links.filter(link=>!known.some(item=>item.url===link.url));
 // The one just found is open; those above fold up so it is not far down the page.
 if(live&&fresh.length)live.results.querySelectorAll('.module-book-reading-toggle[aria-expanded="true"]').forEach(toggle=>toggle.click());
 known.forEach(link=>moduleChapterOpenState(m,link,false));
 moduleChapterFinds.set(url,[...known,...fresh]);
 fresh.forEach(link=>moduleChapterOpenState(m,link,true));
 if(!live)return;
 live.status.textContent=data.message||'';
 if(links.length)clear();
 let last=null;
 for(const link of fresh)if(![...live.results.querySelectorAll('[data-chapter-url]')].some(item=>item.dataset.chapterUrl===link.url))last=moduleChapterCard(live.results,m,link);
 last?.scrollIntoView?.({block:'nearest',behavior:typeof matchMedia==='function'&&matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});
}
const moduleChapterWords=query=>!/^\s*(?:(?:kap(?:itel)?|opg(?:ave)?|case|afsnit)\.?\s*)?\d+(?:\.\d+)*\s*$/i.test(query);
// The pages whose headings name the words stand there at once, while the AI still points out the formula and the
// explanations. They are not kept with the lesson: the answer itself does that, and those it leaves out go again,
// unless the student has opened them.
async function moduleChapterPagesFirst(m,query){
 let links=[];
 try{links=(await api('lectio-module-chapter',{operation:'pages',url:m.url,query,title:m.title},60000)).links||[]}catch{return}
 const live=moduleChapterLive(m.url);
 if(!live||!moduleChapterSearching.has(m.url))return;
 const there=new Set([...live.results.querySelectorAll('[data-chapter-url]')].map(card=>card.dataset.chapterUrl));
 for(const link of links)if(!there.has(link.url)){moduleChapterOpenState(m,link,false);moduleChapterCard(live.results,m,link).dataset.chapterPassing='1'}
 if(links.length){const note='Siderne er fundet. AI udpeger formel, model og forklaring …';moduleChapterSearching.set(m.url,note);live.status.textContent=note}
}
function moduleChapterPassed(live,links){
 for(const card of live?.results.querySelectorAll('[data-chapter-passing]')||[]){
  if(links.some(link=>link.url===card.dataset.chapterUrl)||card.querySelector('.module-book-reading-toggle[aria-expanded="true"]'))delete card.dataset.chapterPassing;
  else card.remove();
 }
}
// The books' access is fetched when the cursor is put in the field, and a pause in the words asks the books, so the
// answer is there when Enter is pressed. Nothing is shown and no AI is used before the student searches.
function moduleChapterAhead(form,m){
 const field=form.elements.query;let timer=0,asked='';
 const ask=(operation,query='')=>api('lectio-module-chapter',{operation,url:m.url,query,title:m.title},60000).catch(()=>{});
 field.addEventListener('focus',()=>{if(!form.dataset.chapterWarm){form.dataset.chapterWarm='1';ask('warm')}});
 field.addEventListener('input',()=>{
  clearTimeout(timer);const query=field.value.trim();
  if(query.length>=4&&query!==asked&&moduleChapterWords(query))timer=setTimeout(()=>{if(form.isConnected&&!moduleChapterSearching.has(m.url)){asked=query;ask('ahead',query)}},450);
 });
 form.addEventListener('submit',()=>clearTimeout(timer));
}
function bindModuleChapter(root){
 root?.querySelectorAll('[data-module-chapter]').forEach(form=>{
  if(form.dataset.chapterBound)return;form.dataset.chapterBound='1';
  const url=form.dataset.moduleChapter,button=form.querySelector('button'),panel=form.parentElement,status=panel.querySelector('.module-chapter-status'),results=panel.querySelector('.module-chapter-results');
  const m={url,title:form.dataset.chapterTitle,subject:form.dataset.chapterSubject},excerpts=panel.querySelector('.module-chapter-excerpts');
  (moduleChapterFinds.get(url)||[]).forEach(link=>moduleChapterCard(results,m,link));
  if(excerpts)loadModuleExcerpts(excerpts,m);
  // Painted again while a search runs: it still says so, and a second search is not started.
  if(moduleChapterSearching.has(url)){button.disabled=true;status.textContent=moduleChapterSearching.get(url)}
  moduleChapterAhead(form,m);
  form.onsubmit=async event=>{
   event.preventDefault();
   const query=form.elements.query.value.trim();if(!query||moduleChapterSearching.has(url))return;
   // A chapter or an exercise ("21", "opgave 26.7") is only looked up; words also have the AI point out the book's blocks.
   const words=moduleChapterWords(query);
   const note=words?'Leder i fagets bøger og lader AI udpege formel, model og forklaring …':'Leder i fagets bøger …';
   moduleChapterSearching.set(url,note);button.disabled=true;status.textContent=note;
   let data=null,failure='';
   if(words)moduleChapterPagesFirst(m,query);
   try{data=await api('lectio-module-chapter',{url,query},260000)}catch(e){failure=e.message||'Søgningen mislykkedes.'}
   moduleChapterSearching.delete(url);
   const live=moduleChapterLive(url);
   moduleChapterPassed(live,data?.links||[]);
   if(failure){if(live)live.status.textContent=failure}
   else moduleChapterFound(m,query,data,live);
   if(live){live.button.disabled=false;if(live.form===form&&document.activeElement===live.button)form.elements.query.focus({preventScroll:true})}
  };
 });
}
