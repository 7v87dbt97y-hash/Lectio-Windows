// The panes of a conversation in Træning (16.12.2026, asked for): the exercise, the set, up to three schemes and Spørg
// stand beside each other, and the student arranges them. A pane is taken by its head and let go to the left or right of
// another, or over or under it; the lines between them are dragged to share the room. They always fill it: a pane
// clicks into place, as chosen, and never lies over another.
// The layout is columns of panes, kept on the Mac for every conversation (a pane that is closed keeps its place). The
// panes are placed by left, top, width and height and never moved in the page: a moved frame would load its set again.
// Too narrow for the columns, the tools share one; too narrow for two, training.css lays a tool over the exercise as
// before (no has-panes). That is decided here alone, from the room the conversation has, not from the app's window.
// Billedbeskrivelser has the same panes beside its photo task (16.12.2026, asked for; picture-descriptions.js, pdPanes):
// what differs, the panes there are and where the layout is kept, is a desk, and Træning's own is the one used when none
// is given.
const TRAINING_PANES={all:['stage','set','scheme','scheme2','scheme3','aside'],nodes:{stage:'#trainingStage',set:'#trainingSetPane',scheme:'#trainingScheme',scheme2:'#trainingScheme2',scheme3:'#trainingScheme3',aside:'#trainingAside'},
 least:{stage:340,set:300,scheme:260,scheme2:260,scheme3:260,aside:260},low:{stage:220,set:130,scheme:130,scheme2:130,scheme3:130,aside:150},share:{stage:1,set:1,scheme:.66,scheme2:.66,scheme3:.66,aside:.55},
 good:{stage:400,scheme:300,scheme2:300,scheme3:300},gap:10,edge:10,room:630,heads:'.training-set-head,.tr-scheme-head,.tr-aside-head',still:'.tr-icon'};
const TRAINING_PANES_DESK={set:TRAINING_PANES,root:()=>trainingState.root,work:()=>trainingState.root?.querySelector?.('.training-work')||null,state:()=>trainingPanesState(),keep:()=>trainingPanesKeep(),
 // The set is only offered, and the schemes only stand beside Spørg, where there is room: that is drawn anew.
 fits:()=>{trainingPaintSetPane();trainingPaintScheme();trainingPaintSessionBar()}};
// A kept layout with only what can be used of it: every pane once, shares over nothing.
function trainingPanesClean(saved,all){
 const numbers=value=>Object.fromEntries(Object.entries(value&&typeof value==='object'?value:{}).filter(([id,share])=>all.includes(id)&&Number(share)>0).map(([id,share])=>[id,Number(share)])),seen=new Set();
 return {cols:(Array.isArray(saved?.cols)?saved.cols:[]).map(col=>(Array.isArray(col)?col:[]).filter(id=>all.includes(id)&&!seen.has(id)&&seen.add(id))).filter(col=>col.length),w:numbers(saved?.w),h:numbers(saved?.h)};
}
function trainingPanesState(){
 if(trainingState.panes)return trainingState.panes;
 const {cols,w,h}=trainingPanesClean(trainingStored('panes',null),TRAINING_PANES.all),ratio=Math.min(.68,Math.max(.28,Number(trainingState.split?.ratio)||.5));
 return trainingState.panes={cols:trainingPanesWhole(cols),w:{set:ratio/(1-ratio),...w},h};
}
// Every pane has a place, also one never opened: a scheme beside the schemes, the set beside the exercise, Spørg last.
function trainingPanesWhole(cols){
 const whole=cols.map(col=>[...col]),at=id=>whole.findIndex(col=>col.includes(id));
 for(const id of TRAINING_PANES.all){
  if(at(id)>=0)continue;
  const after=id==='set'?['stage']:id.startsWith('scheme')?['scheme3','scheme2','scheme','set','stage']:id==='stage'?[]:null;
  const beside=after===null?whole.length-1:Math.max(-1,...after.map(at).filter(index=>index>=0).slice(0,1));
  whole.splice(beside+1,0,[id]);
 }
 return whole;
}
function trainingPanesKeep(){const {cols,w,h}=trainingPanesState();trainingStore('panes',{cols,w,h})}
// The room the conversation has (0 where it cannot be measured), and whether two panes can stand beside each other in it.
function trainingPanesRoom(desk=TRAINING_PANES_DESK){return Number(desk.work()?.clientWidth)||0}
function trainingPanesFit(desk=TRAINING_PANES_DESK){return trainingPanesRoom(desk)>=desk.set.room}
// The columns as they can be shown: only open panes, and the tools put together until every column has its least width.
function trainingPanesShown(cols,open,width,set=TRAINING_PANES){
 let shown=cols.map(col=>col.filter(id=>open.includes(id))).filter(col=>col.length);
 // Four columns only where each has a good width; three stay as long as they have their least.
 const least=col=>Math.max(...col.map(id=>shown.length>3&&set.good[id]||set.least[id])),over=()=>shown.reduce((sum,col)=>sum+least(col),0)+set.gap*(shown.length-1)+2*set.edge>width;
 while(shown.length>2&&over()){
  // The last two columns of tools that stand together, else the last two there are.
  let at=-1;for(let index=shown.length-2;index>=0;index--)if(!shown[index].includes('stage')&&!shown[index+1].includes('stage')){at=index;break}
  if(at>=0)shown.splice(at,2,[...shown[at],...shown[at+1]]);
  else{const tools=shown.map((col,index)=>col.includes('stage')?-1:index).filter(index=>index>=0),last=tools.pop(),into=tools.pop();if(into===undefined)break;shown[into]=[...shown[into],...shown[last]];shown.splice(last,1)}
 }
 return shown;
}
// total shared by weight, none under its least (all of them smaller, when the least do not fit either).
function trainingPanesShare(total,weights,least){
 const need=least.reduce((sum,value)=>sum+value,0);if(need>=total)return least.map(value=>value*total/need);
 const size=weights.map(()=>0),fixed=new Set();
 for(let round=0;round<=weights.length;round++){
  const free=total-[...fixed].reduce((sum,index)=>sum+least[index],0),sum=weights.reduce((all,weight,index)=>fixed.has(index)?all:all+weight,0);let again=false;
  weights.forEach((weight,index)=>{size[index]=fixed.has(index)?least[index]:free*weight/sum;if(!fixed.has(index)&&size[index]<least[index]-.01){fixed.add(index);again=true}});
  if(!again)break;
 }
 return size;
}
function trainingPanesRects(shown,width,height,shares,set=TRAINING_PANES){
 const {gap,edge}=set,weight=(kind,id)=>shares[kind][id]||(kind==='w'?set.share[id]:1),rects={},lines=[];
 const wide=trainingPanesShare(width-2*edge-gap*(shown.length-1),shown.map(col=>weight('w',col[0])),shown.map(col=>Math.max(...col.map(id=>set.least[id]))));
 let left=edge;
 shown.forEach((col,at)=>{
  const high=trainingPanesShare(height-2*edge-gap*(col.length-1),col.map(id=>weight('h',id)),col.map(id=>set.low[id]));let top=edge;
  col.forEach((id,row)=>{
   rects[id]={left,top,width:wide[at],height:high[row]};
   if(row<col.length-1)lines.push({kind:'h',at:row,col,sizes:high,left,top:top+high[row],width:wide[at],height:gap});
   top+=high[row]+gap;
  });
  if(at<shown.length-1)lines.push({kind:'w',at,cols:shown,sizes:wide,left:left+wide[at],top:edge,width:gap,height:height-2*edge});
  left+=wide[at]+gap;
 });
 return {rects,lines};
}
function trainingPanesNode(id,desk=TRAINING_PANES_DESK){return desk.root()?.querySelector?.(desk.set.nodes[id])||null}
function trainingPanesOpen(desk=TRAINING_PANES_DESK){return desk.set.all.filter(id=>{const node=id==='stage'?null:trainingPanesNode(id,desk);return id==='stage'||node&&!node.hidden})}
// open: the panes to lay out, when that is not the ones that are open (a tool on its way out of the page).
function trainingPanesLayout(cols,desk=TRAINING_PANES_DESK,open=trainingPanesOpen(desk)){
 const work=desk.work(),width=work?.clientWidth||0,height=work?.clientHeight||0;cols||=desk.state().cols;
 if(!width||!height||width<desk.set.room||!open.length)return null;
 const shown=trainingPanesShown(cols,open,width,desk.set);return {shown,open,...trainingPanesRects(shown,width,height,desk.state(),desk.set)};
}
function trainingPanesPut(node,rect){for(const side of ['left','top','width','height'])node.style[side]=rect?Math.round(rect[side]*2)/2+'px':''}
// Called whenever a pane is opened or closed, and when the room changes.
function trainingPanesPaint(desk=TRAINING_PANES_DESK){
 const root=desk.root(),work=desk.work();if(!work?.style||!root.classList?.toggle||typeof work.append!=='function')return;
 if(!work._panes)trainingPanesBind(work,desk);
 const open=trainingPanesOpen(desk),layout=open.length>1?trainingPanesLayout(null,desk,open):null,on=!!layout;root.classList.toggle('has-panes',on);
 for(const id of desk.set.all){const node=trainingPanesNode(id,desk);if(node)trainingPanesPut(node,on?layout.rects[id]:null)}
 const box=work._panes.lines,lines=on?layout.lines:[];work._panes.shown=lines;
 while(box.children.length>lines.length)box.lastElementChild.remove();
 while(box.children.length<lines.length){const line=document.createElement('div');line.setAttribute('role','separator');line.setAttribute('tabindex','0');line.setAttribute('aria-label','Træk for at ændre størrelsen');box.append(line)}
 lines.forEach((line,index)=>{const node=box.children[index];node.className='tr-pane-line is-'+line.kind;node.dataset.paneLine=index;node.setAttribute('aria-orientation',line.kind==='w'?'vertical':'horizontal');trainingPanesPut(node,line)});
}
// A line moved by so many pixels from where it began: the two sides of it share what they had.
function trainingPanesMoveLine(line,by,desk=TRAINING_PANES_DESK){
 const {set}=desk,state=desk.state(),sizes=[...line.sizes],least=line.kind==='w'?line.cols.map(col=>Math.max(...col.map(id=>set.least[id]))):line.col.map(id=>set.low[id]),both=sizes[line.at]+sizes[line.at+1];
 const low=Math.min(least[line.at],sizes[line.at]),high=both-Math.min(least[line.at+1],sizes[line.at+1]);
 sizes[line.at]=Math.max(low,Math.min(high,sizes[line.at]+by));sizes[line.at+1]=both-sizes[line.at];
 const share=value=>Math.round(value)/1000;
 if(line.kind==='w')line.cols.forEach((col,index)=>{for(const id of col)state.w[id]=share(sizes[index])});else line.col.forEach((id,index)=>{state.h[id]=share(sizes[index])});
}
// The columns with one pane taken out and put to a side of another ("left", "right": a column of its own beside the other's).
function trainingPanesPlace(cols,id,target,side){
 if(id===target)return cols;
 const placed=cols.map(col=>col.filter(other=>other!==id)).filter(col=>col.length),at=placed.findIndex(col=>col.includes(target));if(at<0)return cols;
 if(side==='left'||side==='right')placed.splice(at+(side==='right'?1:0),0,[id]);
 else placed[at].splice(placed[at].indexOf(target)+(side==='below'?1:0),0,id);
 return placed;
}
function trainingPanesSet(cols,desk=TRAINING_PANES_DESK){desk.state().cols=cols;desk.keep();trainingPanesPaint(desk)}
// The pane under the pointer and the side of it that is nearest.
function trainingPanesTarget(rects,id,x,y){
 for(const [target,rect] of Object.entries(rects)){
  if(target===id||x<rect.left||x>rect.left+rect.width||y<rect.top||y>rect.top+rect.height)continue;
  const across=(x-rect.left)/rect.width,down=(y-rect.top)/rect.height;
  return {target,side:[['left',across],['right',1-across],['above',down],['below',1-down]].sort((a,b)=>a[1]-b[1])[0][0]};
 }
 return null;
}
function trainingPanesDrag(work,head,event,desk=TRAINING_PANES_DESK){
 const pane=head.parentElement,id=desk.set.all.find(name=>trainingPanesNode(name,desk)===pane);if(!id||!desk.root().classList.contains('has-panes'))return;
 trainingPanesHold(work,id,pane,head,event,desk,next=>trainingPanesSettle(()=>trainingPanesSet(next,desk),desk));
}
// Something held and let go at a side of a pane: the pane itself, or a mark for a tool that is not a pane yet (pull).
function trainingPanesHold(work,id,pane,head,event,desk,drop,pull=null){
 const root=desk.root(),from={x:event.clientX,y:event.clientY},mark=work._panes.mark,open=[...new Set([...trainingPanesOpen(desk),id])];let moving=false,next=null;
 const move=at=>{
  if(!work.isConnected){done();return}
  if(!moving){if(Math.hypot(at.clientX-from.x,at.clientY-from.y)<6)return;moving=true;head.setPointerCapture?.(event.pointerId);root.classList.add('is-arranging');pane.classList.add('is-held');mark.hidden=false;pull?.()}
  const box=work.getBoundingClientRect(),now=trainingPanesLayout(null,desk,pull?open.filter(name=>name!==id):open);if(!now)return;
  // Held out over the side of the room, it goes to that side.
  const {edge}=desk.set,inside=(value,length)=>Math.max(edge+1,Math.min(length-edge-1,value)),found=trainingPanesTarget(now.rects,id,inside(at.clientX-box.left,box.width),inside(at.clientY-box.top,box.height));
  next=found?trainingPanesPlace(desk.state().cols,id,found.target,found.side):null;
  // The mark is where the pane will stand, worked out as the layout itself is.
  trainingPanesPut(mark,next?trainingPanesLayout(next,desk,open)?.rects[id]:now.rects[id]);pane.style.transform=`translate(${at.clientX-from.x}px,${at.clientY-from.y}px)`;
 };
 const done=stop=>{
  document.removeEventListener('pointermove',move);for(const name of ['pointerup','pointercancel'])document.removeEventListener(name,done);window.removeEventListener('blur',done);document.removeEventListener('keydown',escape,true);
  if(!moving)return;
  root.classList.remove('is-arranging');pane.classList.remove('is-held');pane.style.transform='';mark.hidden=true;if(pull)pane.remove();
  // The press that ends a drag is not a press on the set's name.
  const swallow=click=>{click.stopPropagation();click.preventDefault()};document.addEventListener('click',swallow,{capture:true,once:true});setTimeout(()=>document.removeEventListener('click',swallow,true),0);
  if(next&&stop?.type==='pointerup')drop(next);
 };
 const escape=key=>{if(key.key==='Escape'){key.preventDefault();key.stopPropagation();done(key)}};
 document.addEventListener('pointermove',move);for(const name of ['pointerup','pointercancel'])document.addEventListener(name,done);window.addEventListener('blur',done);document.addEventListener('keydown',escape,true);
}
function trainingPanesSettle(change,desk=TRAINING_PANES_DESK){const root=desk.root();root.classList.add('is-settling');change();clearTimeout(desk.timer);desk.timer=setTimeout(()=>root.classList.remove('is-settling'),260)}
// The arrow keys on a head's grip: to the column beside, or into it over and under.
function trainingPanesStep(id,key,desk=TRAINING_PANES_DESK){
 const layout=trainingPanesLayout(null,desk);if(!layout)return null;
 const {shown}=layout,at=shown.findIndex(col=>col.includes(id)),col=shown[at],row=col.indexOf(id),cols=desk.state().cols;
 if(key==='ArrowLeft'||key==='ArrowRight'){
  const side=key==='ArrowLeft'?'left':'right';if(col.length>1)return trainingPanesPlace(cols,id,col[row?0:1],side);
  const beside=shown[at+(side==='left'?-1:1)];return beside?trainingPanesPlace(cols,id,beside[0],side):null;
 }
 if(col.length>1){const other=col[row+(key==='ArrowUp'?-1:1)];return other?trainingPanesPlace(cols,id,other,key==='ArrowUp'?'above':'below'):null}
 const beside=shown[at-1]||shown[at+1];if(!beside)return null;return trainingPanesPlace(cols,id,key==='ArrowUp'?beside[0]:beside.at(-1),key==='ArrowUp'?'above':'below');
}
function trainingPanesBind(work,desk=TRAINING_PANES_DESK){
 const lines=document.createElement('div'),mark=document.createElement('div');lines.className='tr-pane-lines';mark.className='tr-pane-mark';mark.hidden=true;work.append(lines,mark);work._panes={lines,mark,shown:[]};
 work.addEventListener('pointerdown',event=>{
  if(event.button)return;
  const node=event.target.closest?.('[data-pane-line]'),head=event.target.closest?.(desk.set.heads);
  if(head&&!event.target.closest(desk.set.still))return trainingPanesDrag(work,head,event,desk);
  const line=node&&work._panes.shown[Number(node.dataset.paneLine)];if(!line)return;
  event.preventDefault();const root=desk.root(),from=line.kind==='w'?event.clientX:event.clientY;root.classList.add('is-resizing');root.classList.toggle('is-resizing-rows',line.kind==='h');node.setPointerCapture?.(event.pointerId);
  const move=at=>{trainingPanesMoveLine(line,(line.kind==='w'?at.clientX:at.clientY)-from,desk);trainingPanesPaint(desk)};
  // A drag also ends when it is interrupted, so the line never stays held.
  const done=()=>{root.classList.remove('is-resizing','is-resizing-rows');document.removeEventListener('pointermove',move);for(const name of ['pointerup','pointercancel'])document.removeEventListener(name,done);window.removeEventListener('blur',done);desk.keep()};
  document.addEventListener('pointermove',move);for(const name of ['pointerup','pointercancel'])document.addEventListener(name,done);window.addEventListener('blur',done);
 });
 // Two presses on a line: its two sides become equal.
 work.addEventListener('dblclick',event=>{
  const node=event.target.closest?.('[data-pane-line]'),line=node&&work._panes.shown[Number(node.dataset.paneLine)];if(!line)return;
  trainingPanesSettle(()=>{trainingPanesMoveLine(line,(line.sizes[line.at+1]-line.sizes[line.at])/2,desk);desk.keep();trainingPanesPaint(desk)},desk);
 });
 work.addEventListener('keydown',event=>{
  if(!/^Arrow/.test(event.key))return;
  const grip=event.target.closest?.('[data-pane-grip]'),node=event.target.closest?.('[data-pane-line]');
  if(grip){event.preventDefault();event.stopPropagation();const pane=grip.parentElement.parentElement,id=desk.set.all.find(name=>trainingPanesNode(name,desk)===pane),cols=id&&trainingPanesStep(id,event.key,desk);if(cols)trainingPanesSettle(()=>trainingPanesSet(cols,desk),desk);return}
  const line=node&&work._panes.shown[Number(node.dataset.paneLine)],by={w:{ArrowLeft:-24,ArrowRight:24},h:{ArrowUp:-24,ArrowDown:24}}[line?.kind]?.[event.key];
  if(by){event.preventDefault();trainingPanesMoveLine(line,by,desk);desk.keep();trainingPanesPaint(desk)}
 });
 if(typeof ResizeObserver!=='undefined'){let fits=trainingPanesFit(desk);const watch=new ResizeObserver(()=>{
  if(!work.isConnected){watch.disconnect();return}
  const now=trainingPanesFit(desk);if(now!==fits){fits=now;desk.fits()}trainingPanesPaint(desk);
 });watch.observe(work)}
}
// The six dots in a pane's head: what it is taken by, and moved with the arrow keys.
function trainingPaneGrip(name){return `<button type="button" class="tr-pane-grip" data-pane-grip aria-label="Flyt ${esc(name)} (træk, eller brug piletasterne)" title="Træk for at flytte ruden"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="9" cy="6" r="1.5"/><circle cx="15" cy="6" r="1.5"/><circle cx="9" cy="12" r="1.5"/><circle cx="15" cy="12" r="1.5"/><circle cx="9" cy="18" r="1.5"/><circle cx="15" cy="18" r="1.5"/></svg></button>`}
