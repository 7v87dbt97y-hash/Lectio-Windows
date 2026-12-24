// Fixed editable slide renderer. Model output is data, never executable code.
import fs from 'node:fs/promises';
import path from 'node:path';
import {createRequire} from 'node:module';
const request=JSON.parse(await fs.readFile(process.argv[2],'utf8'));
const req=createRequire(path.join(request.dependencies,'package.json'));
const {Presentation,PresentationFile}=await import(req.resolve('@oai/artifact-tool'));
const presentation=Presentation.create({slideSize:{width:1280,height:720}});
await fs.mkdir(request.previews,{recursive:true});
const plain=request.style==='plain';
const FONT=plain?'Calibri':'Aptos';
const pictures={};
// Plain decks: a scanned page becomes just its picture, without the page's white margins and caption.
// Rows with ink form blocks; the tallest block counts as a picture only when it is densely filled, so a page of text stays whole.
async function pictureOnly(source,number){
 try{
  const sharp=req('sharp');
  const {data,info}=await sharp(source).flatten({background:'#FFFFFF'}).greyscale().raw().toBuffer({resolveWithObject:true});
  const {width,height}=info,ink=(x,y)=>data[y*width+x]<235;
  const inked=[];
  for(let y=0;y<height;y++){let count=0;for(let x=0;x<width;x++)if(ink(x,y))count++;inked.push(count>width*.005);}
  const gap=Math.ceil(height*.005);let best=null,start=-1,last=-1;
  for(let y=0;y<=height;y++){
   if(y<height&&inked[y]){if(start<0||y-last>gap)start=y;last=y;if(!best||last-start>best.bottom-best.top)best={top:start,bottom:last};}
  }
  if(!best||best.bottom-best.top<height*.1)return source;
  let left=width,right=0,filled=0;
  for(let y=best.top;y<=best.bottom;y++)for(let x=0;x<width;x++)if(ink(x,y)){filled++;if(x<left)left=x;if(x>right)right=x;}
  const box={left,top:best.top,width:right-left+1,height:best.bottom-best.top+1};
  if(filled/(box.width*box.height)<.35||(box.width===width&&box.height===height))return source;
  const folder=request.previews+'-billeder';await fs.mkdir(folder,{recursive:true});
  const target=path.join(folder,String(number)+'.png');
  await sharp(source).extract(box).png().toFile(target);
  pictures[String(number)]=target;return target;
 }catch{return source;}
}
function text(slide,name,value,left,top,width,height,size,bold=false,color='#243750',italic=false){
 const shape=slide.shapes.add({name,geometry:'textbox',position:{left,top,width,height},fill:'none',line:{fill:'none',width:0}});
 shape.text=value;shape.text.style={typeface:FONT,fontSize:size,bold,color,italic};return shape;
}
for(const [index,spec] of request.plan.slides.entries()){
 const slide=presentation.slides.add();slide.background.fill=plain||index!==0?'#FFFFFF':'#E6EEF8';
 // Plain: a white slide, a blue title and ordinary points, as a student would make it.
 // A front page with only its title has the title in the middle of the slide.
 // Its one line is a subtitle, not a point.
 const front=plain&&index===0&&spec.body.length<=1,lonely=front&&spec.image_attachments?.[0]==null;
 if(plain)text(slide,'Overskrift',spec.title,70,lonely?250:34,1140,lonely?130:90,index===0?50:38,true,'#1F3864');
 else text(slide,'Overskrift',spec.title,72,64,1136,130,index===0&&spec.title.length<=55?58:45,true);
 let y=plain?140:230;
 const imageNumber=spec.image_attachments?.[0],hasImage=imageNumber!=null;
 if(hasImage){
  let source=request.image_paths?.[String(imageNumber)];if(!source)throw new Error('Ukendt billedhenvisning');
  if(plain)source=pictures[String(imageNumber)]||await pictureOnly(source,imageNumber);
  const blob=new Uint8Array(await fs.readFile(source));
  const contentType=/\.png$/i.test(source)?'image/png':/\.webp$/i.test(source)?'image/webp':'image/jpeg';
  const alone=plain&&!spec.body.length;
  slide.images.add({blob,contentType,alt:'Faglig illustration',fit:'contain',position:plain?(front&&spec.body.length?{left:240,top:195,width:800,height:490}:alone?{left:240,top:140,width:800,height:540}:{left:740,top:150,width:470,height:350}):{left:735,top:230,width:470,height:350}});
 }
 for(const [j,value] of spec.body.entries()){
  if(front){text(slide,'Undertitel',value,70,lonely?370:120,1140,60,28,false,'#000000');continue;}
  if(plain){
   const height=Math.max(50,Math.ceil(value.length/(hasImage?44:82))*36+14);
   text(slide,'Punkt '+(j+1),'• '+value,70,y,hasImage?630:1140,height,26,false,'#000000');y+=height+12;
   continue;
  }
  const height=Math.max(66,Math.ceil(value.length/(hasImage?40:72))*38+18);
  text(slide,'Afsnit '+(j+1),value,76,y,hasImage?600:1128,height,31);y+=height+18;
 }
 if(spec.video_source_id){
  const url=request.video_urls?.[spec.video_source_id];if(!url)throw new Error('Ukendt videohenvisning');
  const label=request.play_label||'Afspil videoklip';
  const link=text(slide,'Videoklip',label,76,635,1100,48,29,false,'#275AA6');
  link.text.get(label).link={uri:url,isExternal:true};
 }
 if(spec.quote){
  const height=Math.ceil(spec.quote.length/84)*31+24;
  if(plain)text(slide,'Citat','"'+spec.quote+'"',70,y+18,1140,height,26,false,'#000000',true);
  else text(slide,'Citat',spec.quote,90,Math.max(y+4,570-height),1090,height,26,false,'#395B7A',true);
 }
 slide.speakerNotes.text=spec.notes||'';
 const png=await presentation.export({slide,format:'png',scale:1});
 await fs.writeFile(path.join(request.previews,String(index+1).padStart(2,'0')+'.png'),new Uint8Array(await png.arrayBuffer()));
}
await (await PresentationFile.exportPptx(presentation)).save(request.output);
await fs.writeFile(request.output+'.build.json',JSON.stringify({slides:request.plan.slides.length,font:FONT,width:1280,height:720,pictures}));
