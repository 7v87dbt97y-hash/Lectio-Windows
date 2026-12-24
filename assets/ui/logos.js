// Lavet af native/byg-logoer.py. Ret logoerne dér og kør scriptet igen.
const LECTIO_LOGOS=[{"id": "lectio", "name": "Lectio", "text": "Lectios eget logo.", "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 120 120\" aria-hidden=\"true\"><defs><linearGradient id=\"lectio-low\" x1=\"0\" y1=\"0\" x2=\"0\" y2=\"1\"><stop offset=\".45\" stop-color=\"#EAF2F6\"/><stop offset=\"1\" stop-color=\"#C3D3E2\"/></linearGradient><linearGradient id=\"lectio-top\" x1=\"0\" y1=\"0\" x2=\"0\" y2=\"1\"><stop stop-color=\"#BCC1C6\"/><stop offset=\"1\" stop-color=\"#9BA3AB\"/></linearGradient></defs><rect width=\"120\" height=\"120\" rx=\"27\" fill=\"url(#lectio-low)\"/><path d=\"M27 0 H93 A27 27 0 0 1 120 27 V51.1 Q60 82.1 0 51.1 V27 A27 27 0 0 1 27 0Z\" fill=\"#F5F8FA\"/><path d=\"M36 14 H60 V88 H91 V105 H36Z\" fill=\"#71828D\"/><path d=\"M36 14 H60 V58 H36Z\" fill=\"url(#lectio-top)\"/></svg>"}];
// Appen har ét logo, Lectios eget. Det bruges af sidebjælken, fanebladsikonet og startskærmen.
// Et logo, der blev valgt, dengang det kunne vælges, ryddes væk, så intet andet læser det.
const LOGO_KEY='lectio-logo';
function currentLogo(){return LECTIO_LOGOS[0]}
function forgetStoredLogo(){
 for(const store of [typeof window!=='undefined'&&window.localStorage,typeof localStorage!=='undefined'&&localStorage])try{store&&store.removeItem(LOGO_KEY);store&&store.removeItem(LOGO_KEY+'-svg')}catch{}
 return currentLogo();
}
function logoDataUrl(logo){return 'data:image/svg+xml;base64,'+btoa(unescape(encodeURIComponent(logo.svg)))}
function showLogo(logo){
 const url=logoDataUrl(logo);
 document.querySelectorAll('.brand-mark').forEach(img=>{img.src=url});
 const icon=document.querySelector('link[rel="icon"]');if(icon)icon.href=url;
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>showLogo(forgetStoredLogo()));else showLogo(forgetStoredLogo());
