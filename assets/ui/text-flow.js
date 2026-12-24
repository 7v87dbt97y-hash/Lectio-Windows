// Smooth the presentation of received text; never generate or delay saved answers.
class SmoothText{
 static instances=new Set();
 constructor(render,{active=()=>true,complete=()=>{},gone=null,abandoned=()=>{},interval=28,now=()=>typeof performance==='undefined'?Date.now():performance.now(),
  requestFrame=typeof requestAnimationFrame==='function'?callback=>requestAnimationFrame(callback):null,
  cancelFrame=typeof cancelAnimationFrame==='function'?id=>cancelAnimationFrame(id):()=>{},
  reduced=()=>typeof window!=='undefined'&&window.matchMedia?.('(prefers-reduced-motion: reduce)').matches}={}){
  this.render=render;this.active=active;this.complete=complete;this.gone=gone;this.abandoned=abandoned;this.interval=interval;this.now=now;this.requestFrame=requestFrame;this.cancelFrame=cancelFrame;this.reduced=reduced;
  this.shown='';this.target='';this.ends=[];this.frame=null;this.lastTick=0;this.lastPaint=-Infinity;this.lastInput=null;this.rate=160;this.credit=0;this.final=false;this.finishAt=0;this.completed=false;this.disposed=false;
  SmoothText.instances.add(this);
 }
 // pace: characters a second for a text that arrives whole and finished (0: as fast as a streamed text catches up).
 set(text,{final=false,immediate=false,pace=0}={}){
  if(this.disposed||this.leftBehind())return;
  text=String(text??'');const now=this.now(),changed=text!==this.target;
  if(changed){
   const growth=Math.max(0,text.length-this.target.length),elapsed=this.lastInput===null?0:(now-this.lastInput)/1000;
   if(growth&&elapsed>=.04&&elapsed<3)this.rate=this.rate*.65+Math.min(1800,growth/elapsed)*.35;
   const previous=this.target;this.lastInput=now;this.target=text;
   // A streamed text grows at its end: only the new part is split into letters, from the last two letters on
   // (the last letter can join with what comes, fx a skin tone after 👍). Splitting all of it each time grew with the answer.
   if(previous&&text.startsWith(previous)&&this.ends.length>2){
    const from=this.ends[this.ends.length-3];this.ends.length-=2;
    for(const end of SmoothText.boundaries(text.slice(from)))this.ends.push(from+end);
   }else this.ends=SmoothText.boundaries(text);
   this.completed=false;
  }
  // A finished text is caught up with at once; one that came whole is written out at its pace, in nine seconds at most.
  if(final&&(!this.final||changed))this.finishAt=now+(pace>0?Math.min(9000,Math.max(140,(text.length-this.shown.length)/pace*1000)):140);
  this.final=final;
  if(!this.active()||!SmoothText.visible())return;
  if(immediate||!this.requestFrame||this.reduced()||!text.startsWith(this.shown)){this.flush();return}
  if(!this.shown&&text){this.shown=text.slice(0,this.ends[0]);this.paint(now)}
  if(this.shown===this.target)this.finish();else this.schedule();
 }
 static visible(){return typeof document==='undefined'||(!document.hidden&&(typeof window==='undefined'||(window.lectioNativeVisible??window.lectioNativeActive)!==false))}
 static boundaries(text){
  if(typeof Intl!=='undefined'&&Intl.Segmenter){
   SmoothText.segmenter??=new Intl.Segmenter(undefined,{granularity:'grapheme'});
   return [...SmoothText.segmenter.segment(text)].map(part=>part.index+part.segment.length);
  }
  let offset=0;return Array.from(text,char=>(offset+=char.length));
 }
 endAt(index){
  let low=0,high=this.ends.length;
  while(low<high){const mid=(low+high)>>1;if(this.ends[mid]<=index)low=mid+1;else high=mid}
  const end=this.ends[low-1]||0;
  return end>this.shown.length?end:(this.ends[low]||this.target.length);
 }
 paint(now=this.now()){
  this.lastPaint=now;this.render(this.shown);
 }
 schedule(){
  if(this.disposed||this.frame!==null||!this.requestFrame||!this.active()||!SmoothText.visible())return;
  this.frame=this.requestFrame(time=>this.tick(time));
 }
 // The text's place is gone for good (the chat closed mid-answer): it lets go of it instead of staying in instances.
 leftBehind(){
  if(this.disposed||!this.gone?.())return false;
  this.dispose();this.abandoned();return true;
 }
 tick(time){
  this.frame=null;
  if(this.leftBehind())return;
  if(this.disposed||!this.active()||!SmoothText.visible()){this.lastTick=0;return}
  const dt=this.lastTick?Math.min(48,Math.max(0,time-this.lastTick)):16;this.lastTick=time;
  const remaining=this.target.length-this.shown.length;
  if(remaining<=0){this.finish();return}
  // Adapt to incoming speed and keep the visual buffer below a fraction of a second.
  const catchUp=this.final?Math.max(.016,(this.finishAt-time)/1000):.16;
  this.credit+=Math.max(65,this.rate*1.08,remaining/catchUp)*dt/1000;
  if(this.credit>=1&&time-this.lastPaint>=this.interval){
   const end=this.endAt(Math.min(this.target.length,this.shown.length+Math.floor(this.credit))),used=end-this.shown.length;
   this.shown=this.target.slice(0,end);this.credit=Math.max(0,this.credit-used);this.paint(time);
  }
  if(this.shown===this.target)this.finish();else this.schedule();
 }
 finish(){
  if(this.frame!==null){this.cancelFrame(this.frame);this.frame=null}
  this.lastTick=0;this.credit=0;
  if(this.final&&!this.completed){this.completed=true;this.complete()}
 }
 flush(){
  if(this.disposed)return;
  if(this.shown!==this.target){this.shown=this.target;this.paint()}
  this.finish();
 }
 dispose(){
  if(this.frame!==null)this.cancelFrame(this.frame);
  this.frame=null;this.disposed=true;SmoothText.instances.delete(this);
 }
}

// Keep existing paragraphs, text nodes and text selections in place while appending.
function reconcileTextDOM(current,desired){
 const wanted=[...desired.childNodes];
 for(let index=0;index<wanted.length;index++){
  const next=wanted[index];let existing=current.childNodes[index];
  if(!existing||existing.nodeType!==next.nodeType||existing.nodeType===1&&existing.nodeName!==next.nodeName){
   const replacement=next.cloneNode(true);
   if(existing)current.replaceChild(replacement,existing);else current.appendChild(replacement);
   continue;
  }
  if(existing.nodeType===3){
   if(existing.data===next.data)continue;
   if(next.data.startsWith(existing.data))existing.appendData(next.data.slice(existing.data.length));
   else existing.replaceData(0,existing.data.length,next.data);
  }else if(existing.nodeType===1){
   for(const attribute of [...existing.attributes])if(!next.hasAttribute(attribute.name)&&!(existing.nodeName==='DETAILS'&&attribute.name==='open'))existing.removeAttribute(attribute.name);
   for(const attribute of [...next.attributes])if(existing.getAttribute(attribute.name)!==attribute.value)existing.setAttribute(attribute.name,attribute.value);
   reconcileTextDOM(existing,next);
  }
 }
 while(current.childNodes.length>wanted.length)current.removeChild(current.lastChild);
}
// An innerHTML sink, the same as element.innerHTML=html: html is parsed as markup (template.innerHTML) and its nodes,
// attributes included, are copied into the page. Pass only markup whose text is escaped with esc(), never raw text.
function smoothHTML(element,html){
 if(!element.childNodes){element.innerHTML=html;return}
 const template=document.createElement('template');template.innerHTML=html;reconcileTextDOM(element,template.content);
}
function smoothPlainText(element,text){
 if(!element.childNodes){element.textContent=text;return}
 const node=element.firstChild;
 if(node?.nodeType===3&&element.childNodes.length===1){
  if(node.data===text)return;
  if(text.startsWith(node.data))node.appendData(text.slice(node.data.length));else node.replaceData(0,node.data.length,text);
 }else element.textContent=text;
}
function updateSmoothTextVisibility(){
 for(const flow of [...SmoothText.instances]){
  if(flow.leftBehind())continue;
  if(!SmoothText.visible()){if(flow.frame!==null)flow.cancelFrame(flow.frame);flow.frame=null;flow.lastTick=0}
  else if(flow.active())flow.flush();
 }
}
document.addEventListener('visibilitychange',updateSmoothTextVisibility);
document.addEventListener('lectio-visibilitychange',updateSmoothTextVisibility);
