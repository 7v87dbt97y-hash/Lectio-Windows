// The panel in Træning and in Billedbeskrivelser as a window (16.12.2026, asked for: "the same as in the Mac itself"): every
// edge and every corner can be dragged, with the Mac's own cursors and nothing drawn on them. Over the panel stands a bar
// as the Mac's windows have (without the three dots): held, it moves the panel, two presses on it make the panel full and
// back, and the button in it, shown only while the panel is smaller, gives the full size, as the Mac's green button.
// One size for both pages. It is kept as the distance to each side of the room the panel has in the app, so it follows
// the app's window; a small window takes from the distances before the panel gets too small to use.
// The handles lie in a layer of their own over the page (the panels clip what is in them), and the panel is sized by the
// padding of .page, only on these two pages (page-frame.css).
const PAGE_FRAME={ready:{width:.78,height:.82},least:{width:600,height:420},snap:10,sides:['left','top','right','bottom'],panels:{training:'#content .training-shell',billedbeskrivelser:'#pdPage'},edges:['n','s','w','e','nw','ne','sw','se']};
const pageFrame={layer:null,size:null,drag:null};
// Not in a page's own window (the Mac's window is sized itself) and not in the notch.
function pageFramePanel(){
 if(typeof PAGE_WINDOW!=='undefined'&&PAGE_WINDOW||document.documentElement.classList.contains('notch-embed'))return null;
 const panel=PAGE_FRAME.panels[page];return panel?$(panel):null;
}
function pageFrameRoom(panel){const box=panel.closest('.page').getBoundingClientRect();return {left:box.left,top:box.top,width:box.width,height:box.height}}
function pageFrameSaved(){const saved=pageMemory.load('ramme');return saved&&PAGE_FRAME.sides.some(side=>Number(saved[side])>0)?Object.fromEntries(PAGE_FRAME.sides.map(side=>[side,Math.max(0,Number(saved[side])||0)])):null}
function pageFrameFit(size,room){
 const fit={...size};
 for(const [from,to,length,least] of [['left','right',room.width,PAGE_FRAME.least.width],['top','bottom',room.height,PAGE_FRAME.least.height]]){
  const taken=fit[from]+fit[to],free=Math.max(0,length-least);
  if(taken>free){fit[from]*=free/taken;fit[to]*=free/taken}
 }
 return fit;
}
// One edge or corner moved by x and y from where the drag began. The opposite side stays; close to the room's side it snaps.
function pageFrameMove(start,edge,x,y,room){
 const size={...start},free={x:Math.max(0,room.width-PAGE_FRAME.least.width),y:Math.max(0,room.height-PAGE_FRAME.least.height)};
 const put=(side,value,most)=>{const at=Math.max(0,Math.min(most,value));size[side]=at<PAGE_FRAME.snap?0:at};
 if(edge.includes('w'))put('left',start.left+x,free.x-start.right);
 if(edge.includes('e'))put('right',start.right-x,free.x-start.left);
 if(edge.includes('n'))put('top',start.top+y,free.y-start.bottom);
 if(edge.includes('s'))put('bottom',start.bottom-y,free.y-start.top);
 return size;
}
function pageFramePaint(panel,size){
 const room=pageFrameRoom(panel),fit=size?pageFrameFit(size,room):{left:0,top:0,right:0,bottom:0},sized=PAGE_FRAME.sides.some(side=>fit[side]>=1);
 for(const side of PAGE_FRAME.sides)document.body.style.setProperty('--frame-'+side,Math.round(fit[side])+'px');
 document.body.classList.toggle('is-framed',sized);
 Object.assign(pageFrame.layer.style,{left:Math.round(room.left+fit.left)+'px',top:Math.round(room.top+fit.top)+'px',width:Math.round(room.width-fit.left-fit.right)+'px',height:Math.round(room.height-fit.top-fit.bottom)+'px'});
 pageFrame.size=fit;
 if(page==='billedbeskrivelser'&&pdState.tab==='pictures')pdFitAll();
}
// last: the smaller size the panel had, which the bar gives back when the panel is full.
function pageFrameKeep(size){
 const sized=size&&PAGE_FRAME.sides.some(side=>size[side]>=1)?Object.fromEntries(PAGE_FRAME.sides.map(side=>[side,Math.round(size[side])])):null,last=sized||pageMemory.load('ramme')?.last;
 pageMemory.save('ramme',{...(sized||{}),...(last?{last}:{})});
}
// The whole panel moved: what one side gives the other takes, so the size stays; close to a side it snaps to it.
function pageFrameShift(start,x,y){
 const size={...start};
 for(const [from,to,by] of [['left','right',x],['top','bottom',y]]){
  const free=start[from]+start[to];let at=Math.max(0,Math.min(free,start[from]+by));if(at<PAGE_FRAME.snap)at=0;else if(free-at<PAGE_FRAME.snap)at=free;
  size[from]=at;size[to]=free-at;
 }
 return size;
}
// The smaller size from before (or a common one, in the middle), as the panel gets it again from full.
function pageFrameSmaller(room){
 const last=pageMemory.load('ramme')?.last,kept=last&&Object.fromEntries(PAGE_FRAME.sides.map(side=>[side,Math.max(0,Number(last[side])||0)]));
 if(kept&&PAGE_FRAME.sides.some(side=>kept[side]>=1))return pageFrameFit(kept,room);
 const x=room.width*(1-PAGE_FRAME.ready.width)/2,y=room.height*(1-PAGE_FRAME.ready.height)/2;return pageFrameFit({left:x,right:x,top:y,bottom:y},room);
}
// Taken from full, the panel gets its smaller size with the same place of the bar under the pointer.
function pageFrameLift(room,x,y,height){
 const size=pageFrameSmaller(room),wide=size.left+size.right,high=size.top+size.bottom,left=Math.max(0,Math.min(wide,x*wide/room.width)),top=Math.max(0,Math.min(high,y-height/2));
 return {left,right:wide-left,top,bottom:high-top};
}
function pageFrameSized(size=pageFrame.size){return !!size&&PAGE_FRAME.sides.some(side=>size[side]>=1)}
function pageFrameBar(panel){
 if(panel.querySelector(':scope>.pf-bar'))return;
 const bar=document.createElement('div');bar.className='pf-bar';bar.innerHTML=pageFrameButton('pf-full');panel.prepend(bar);panel.classList.add('has-frame-bar');
 bar.addEventListener('pointerdown',event=>{
  if(event.button||event.target.closest('button'))return;event.preventDefault();
  const room=pageFrameRoom(panel),from={x:event.clientX,y:event.clientY};let start=pageFrameSized()?{...pageFrame.size}:null,size=null;
  bar.setPointerCapture(event.pointerId);
  const move=at=>{
   const x=at.clientX-from.x,y=at.clientY-from.y;if(!size&&Math.hypot(x,y)<4)return;
   if(!start)start=pageFrameLift(room,from.x-room.left,from.y-room.top,bar.offsetHeight);
   document.body.classList.add('is-framing');document.body.style.setProperty('--frame-cursor','default');size=pageFrameShift(start,x,y);pageFramePaint(panel,size);
  };
  const ends=['pointerup','pointercancel','lostpointercapture'],end=()=>{bar.removeEventListener('pointermove',move);for(const name of ends)bar.removeEventListener(name,end);document.body.classList.remove('is-framing');if(size)pageFrameKeep(size)};
  bar.addEventListener('pointermove',move);for(const name of ends)bar.addEventListener(name,end);
 });
 bar.addEventListener('dblclick',event=>{
  if(event.target.closest('button'))return;
  if(pageFrameSized())pageFrameFull();else{const size=pageFrameSmaller(pageFrameRoom(panel));pageFrameKeep(size);pageFramePaint(panel,size)}
 });
}
function pageFrameFull(){pageFrameKeep(null);pageFrameSync()}
// page-frame.css hides it while the panel has its full size.
function pageFrameButton(classes){
 return `<button type="button" class="${classes}" data-page-frame-full title="Fuld størrelse" aria-label="Fuld størrelse"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6M20 4l-7 7M10 20H4v-6M4 20l7-7"/></svg></button>`;
}
function pageFrameLayer(){
 const layer=document.createElement('div');layer.id='pageFrame';layer.hidden=true;
 layer.innerHTML=PAGE_FRAME.edges.map(edge=>`<div class="pf-edge is-${edge}" data-frame-edge="${edge}"${edge==='se'?' tabindex="0" role="separator" aria-label="Størrelse: piletasterne gør feltet større og mindre"':''}></div>`).join('');
 layer.addEventListener('pointerdown',event=>{
  const handle=event.target.closest?.('[data-frame-edge]'),panel=pageFramePanel();if(!handle||!panel||event.button)return;
  event.preventDefault();
  const edge=handle.dataset.frameEdge,start={...pageFrame.size},room=pageFrameRoom(panel),from={x:event.clientX,y:event.clientY};let size=null;
  handle.setPointerCapture(event.pointerId);document.body.classList.add('is-framing');document.body.style.setProperty('--frame-cursor',getComputedStyle(handle).cursor);
  const move=at=>{const now=pageFramePanel();if(!now)return;size=pageFrameMove(start,edge,at.clientX-from.x,at.clientY-from.y,room);pageFramePaint(now,size)};
  const ends=['pointerup','pointercancel','lostpointercapture'],end=()=>{handle.removeEventListener('pointermove',move);for(const name of ends)handle.removeEventListener(name,end);document.body.classList.remove('is-framing');if(size)pageFrameKeep(size)};
  handle.addEventListener('pointermove',move);for(const name of ends)handle.addEventListener(name,end);
 });
 // A double click takes that edge (or both a corner's) out to the side, as on a window.
 layer.addEventListener('dblclick',event=>{
  const edge=event.target.closest?.('[data-frame-edge]')?.dataset.frameEdge,panel=pageFramePanel();if(!edge||!panel)return;
  const size={...pageFrame.size};for(const [letter,side] of [['w','left'],['e','right'],['n','top'],['s','bottom']])if(edge.includes(letter))size[side]=0;
  pageFrameKeep(size);pageFramePaint(panel,size);
 });
 layer.addEventListener('keydown',event=>{
  const step={ArrowLeft:[-24,0],ArrowRight:[24,0],ArrowUp:[0,-24],ArrowDown:[0,24]}[event.key],panel=pageFramePanel();if(!step||!panel)return;
  event.preventDefault();const size=pageFrameMove(pageFrame.size,'se',step[0],step[1],pageFrameRoom(panel));pageFrameKeep(size);pageFramePaint(panel,size);
 });
 document.body.append(layer);return layer;
}
// After every render() and when the app's window changes size. On any other page nothing of it is left.
function pageFrameSync(){
 const panel=pageFramePanel();
 if(!panel){if(pageFrame.layer)pageFrame.layer.hidden=true;document.body.classList.remove('is-framed','is-framing');return}
 pageFrame.layer||=pageFrameLayer();pageFrame.layer.hidden=false;pageFrameBar(panel);pageFramePaint(panel,pageFrameSaved());
}
if(typeof window!=='undefined')window.addEventListener?.('resize',()=>pageFrameSync());
document.addEventListener('click',event=>{if(event.target?.closest?.('[data-page-frame-full]'))pageFrameFull()});
