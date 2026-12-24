// Nyt om AI'erne (22.12.2026, bedt om): a connection that has been lost, and newer versions of the chosen models.
// Both come with the page's state (ai.providers[id].lost and ai.news; lectio_core/ai/connection_watch.py and
// model_news.py), so AI-indstillinger is right without being refreshed, and the student is told on any page.
// app.js draws the status while the page's files are still being read, before a const in this file has its value:
// what the status needs is therefore kept in functions, which are there from the start.
function aiNames(){return {codex:'ChatGPT',claude:'Claude',gemini:'Gemini'}}
function aiNewsState(){return aiNewsState.value||(aiNewsState.value={lost:null,signature:undefined,busy:'',error:''})}
function aiLost(id){return snapshot.ai?.providers?.[id]?.lost===true}
function aiLostNames(){return Object.keys(aiNames()).filter(aiLost).map(id=>aiNames()[id])}
function aiLostText(){const names=aiLostNames();return names.length?'Forbindelsen til '+aiNewsList(names)+' er røget':''}
function aiNewsList(names){return names.length<2?names.join(''):names.slice(0,-1).join(', ')+' og '+names.at(-1)}
// Told once: a new model stays told after a restart, a lost connection is told again as long as it is lost.
function aiNewsTold(value){
 try{if(value)window.localStorage.setItem('lectio-ai-news',JSON.stringify(value));return JSON.parse(window.localStorage.getItem('lectio-ai-news')||'[]')}catch{return aiNewsState().told||[]}
 finally{if(value)aiNewsState().told=value}
}
function aiNewsFollow(){
 const aiNews=aiNewsState();
 const own=!(typeof NOTCH_EMBED!=='undefined'&&NOTCH_EMBED)&&!(typeof PAGE_WINDOW!=='undefined'&&PAGE_WINDOW);
 const news=snapshot.ai?.news||{},offers=news.offers||[],lost=aiLostNames(),before=aiNews.lost||[];
 const signature=JSON.stringify([lost,snapshot.ai?.news||null]),repaint=aiNews.signature!==undefined&&aiNews.signature!==signature;
 aiNews.lost=lost;aiNews.signature=signature;
 document.querySelectorAll?.('#settingsTabs [data-page="ai-settings"]').forEach(tab=>tab.classList.toggle('has-ai-news',!!(lost.length||offers.length)));
 if(own){
  const gone=lost.filter(name=>!before.includes(name)),back=before.filter(name=>!lost.includes(name)&&snapshot.ai?.providers?.[Object.keys(aiNames()).find(id=>aiNames()[id]===name)]?.connected);
  if(gone.length)toast('Forbindelsen til '+aiNewsList(gone)+' er røget. Forbind igen under Forbindelser.');
  else if(back.length)toast(aiNewsList(back)+' er forbundet igen.');
  else aiNewsTell(news,offers);
 }
 // The open settings page follows. A menu that is open is left alone; the page catches up when it is next drawn.
 const state=aiModelDefaultsView;
 if(aiNewsCatchUp()||page!=='ai-settings'||!repaint||aiNewsMenuOpen()||!state.settings||state.loading||state.saving)return;
 aiModelDefaultsPage();
}
function aiNewsMenuOpen(){return !!$('#content').querySelector?.('.ai-default-picker[open]')}
// The page shows an older list than the app has: read it again. Asked once for each list, so a failed reading does not go round.
function aiNewsCatchUp(){
 const state=aiModelDefaultsView,revision=snapshot.ai?.news?.revision,aiNews=aiNewsState();
 if(page!=='ai-settings'||!revision||revision===state.revision||revision===aiNews.asked||!state.settings||state.loading||state.saving||aiNewsMenuOpen())return false;
 aiNews.asked=revision;loadAiModelDefaults();return true;
}
function aiNewsTell(news,offers){
 if(!news.revision)return;
 const told=new Set(aiNewsTold()),later=offers.filter(offer=>!told.has(offer.to)),fresh=(news.new||[]).filter(model=>!told.has(model.id));
 if(!later.length&&!fresh.length)return;
 aiNewsTold([...told,...later.map(offer=>offer.to),...fresh.map(model=>model.id)].slice(-60));
 if(later.length)toast(aiNewsList([...new Set(later.map(offer=>offer.to_name))])+' er kommet. Skift under AI-indstillinger.');
 else toast((fresh.length>1?'Nye modeller: ':'Ny model: ')+aiNewsList(fresh.map(model=>model.name))+'. Du finder '+(fresh.length>1?'dem':'den')+' under AI-indstillinger.');
}
function aiNewsHtml(state){
 const aiNews=aiNewsState();
 const lost=Object.keys(aiNames()).filter(aiLost).map(id=>{
  const own=snapshot.ai.providers[id];
  return `<div class="ai-news is-lost" role="alert"><div><h3>Forbindelsen til ${aiNames()[id]} er røget</h3><p>${esc(own.message||'')}</p></div><div class="ai-news-actions"><button type="button" class="btn primary" data-ai-news-connect="${id}">${own.available===false?'Åbn Forbindelser':'Forbind igen'}</button></div></div>`;
 }).join('');
 const offers=snapshot.ai?.news?.offers||[];if(!offers.length)return lost;
 const speed=offers.filter(offer=>{const from=state.models.find(model=>model.id===offer.from),to=state.models.find(model=>model.id===offer.to);return to&&from?.fast&&!to.fast&&state.speed?.[modelProvider(to)]===true});
 const busy=aiNews.busy?'disabled':'';
 return lost+`<div class="ai-news" role="status"><div><h3>${offers.length>1?'Nyere udgaver af dine modeller':'Nyere udgave af din model'}</h3><ul>${offers.map(offer=>`<li><strong>${esc(offer.from_name)} → ${esc(offer.to_name)}</strong><small>${esc(offer.uses.join(', '))}</small></li>`).join('')}</ul>${speed.length?`<p>${esc(aiNewsList(speed.map(offer=>offer.to_name)))} har ikke hurtig tilstand.</p>`:''}<p>Tænkeniveauet følger med. Moduler med deres egen model ændres ikke.</p>${aiNews.error?`<p class="notice" role="alert">${esc(aiNews.error)}</p>`:''}</div><div class="ai-news-actions"><button type="button" class="btn primary" data-ai-news="switch" ${busy}>${aiNews.busy==='switch'?'Skifter …':offers.length>1?'Skift til de nyeste':'Skift til '+esc(offers[0].to_name)}</button><button type="button" class="btn" data-ai-news="keep" ${busy}>Behold ${offers.length>1?'mine':'min'}</button></div></div>`;
}
function aiNewsBind(root){
 // Also when the list changed while the page was closed, loading, or had a menu open.
 setTimeout(aiNewsCatchUp,0);
 root.querySelectorAll('[data-ai-news]').forEach(button=>button.onclick=()=>aiNewsChoose(button.dataset.aiNews));
 root.querySelectorAll('[data-ai-news-connect]').forEach(button=>button.onclick=()=>{
  const id=button.dataset.aiNewsConnect,available=snapshot.ai?.providers?.[id]?.available!==false;
  // Claude and Gemini ask for a code from their login page; its field is on Forbindelser.
  navigate('connections');if(available)action('ai-connect',{provider:id});
 });
}
async function aiNewsChoose(choice){
 const state=aiModelDefaultsView,aiNews=aiNewsState();if(aiNews.busy||state.loading||state.saving)return;
 const names=aiNewsList([...new Set((snapshot.ai?.news?.offers||[]).map(offer=>offer.to_name))]);
 aiNews.busy=choice;aiNews.error='';aiModelDefaultsPage();
 try{
  const news=await api('ai-model-news',{choice},60000);
  if(snapshot.ai)snapshot.ai={...snapshot.ai,news};
  if(choice==='switch')state.draft=null;
  toast(choice==='switch'?'Dine valg er skiftet til '+names+'.':'Du beholder dine modeller. Næste nye udgave får du besked om.');
 }catch(error){aiNews.error='Modellerne kunne ikke skiftes: '+error.message}
 finally{aiNews.busy=''}
 if(choice==='switch'&&!aiNews.error)await loadAiModelDefaults();
 else if(page==='ai-settings')aiModelDefaultsPage();
}
