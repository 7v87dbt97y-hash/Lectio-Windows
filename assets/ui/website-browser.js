// A website from a lesson opens in the app's own web browser: the real page in a window on top of the app
// (native/WebsiteBrowser.swift). The page behind it is veiled, and a press beside the window closes it, as with a document.
// Without that window (the phone, the notch, an app that has not been built anew) the page is shown as a picture, as before.
function websiteBrowserBridge(){try{return globalThis.webkit?.messageHandlers?.lectioWebsite||null}catch{return null}}
async function openWebsiteInApp(moduleUrl,url,title){
 const bridge=websiteBrowserBridge();if(!bridge)return false;
 const site=await api('lectio-website-open',{module_url:moduleUrl,url});
 if(!site.url)return false;  // a page of a book: it opens with the app's own login to the book
 bridge.postMessage({action:'open',url:site.url,title:title||site.title||'',script:site.script});
 veilWebsite(bridge);return true;
}
function veilWebsite(bridge){
 let veil=document.getElementById('websiteVeil');
 if(!veil){
  veil=document.createElement('dialog');veil.id='websiteVeil';veil.className='website-veil';veil.setAttribute('aria-label','En hjemmeside er åben oven på appen');
  document.body.appendChild(veil);
  const close=()=>{bridge.postMessage({action:'close'});veil.close()};
  veil.addEventListener('click',close);
  veil.addEventListener('cancel',event=>{event.preventDefault();close()});
 }
 if(!veil.open)veil.showModal();
}
// The window has closed (its own button, Esc, ⌘W), or the address was not one it shows.
function websiteBrowserClosed(){const veil=document.getElementById('websiteVeil');if(veil?.open)veil.close()}
if(typeof window!=='undefined')window.lectioWebsiteClosed=websiteBrowserClosed;
