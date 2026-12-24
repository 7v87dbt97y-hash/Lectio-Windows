// Træning i Musik: øvelser i at genkende noder og rytmer, på nodelinjerne og med øret (6.12.2026, asked for). They are
// made in the app itself, without AI: the notes are drawn as SVG in the page's own ink, and the sound is made by the
// browser (Web Audio), so an exercise opens at once and works offline. Five kinds: the name of a note, the value of a
// note or a rest, and three listening ones (a tone after c, an interval, a rhythm picked among written bars).
// Names are the Danish school ones: the note under c is h, and the values are helnode, halvnode, fjerdedelsnode …

// ---- What is asked: plain functions with no page in them (tests/test_training_music.js) ----
const TRAINING_MUSIC_LETTERS=['c','d','e','f','g','a','h'];
const TRAINING_MUSIC_SEMITONES=[0,2,4,5,7,9,11];
// A clef's bottom line as a diatonic number (octave*7 + the letter's place): e' under the G clef, G under the F clef.
const TRAINING_MUSIC_CLEFS={g:{name:'G-nøgle',bottom:4*7+2},f:{name:'F-nøgle',bottom:2*7+4}};
// step: 0 is the bottom line, 1 the space over it, 8 the top line; under and over the staff it goes on.
function trainingMusicNote(clef,step){
 const number=TRAINING_MUSIC_CLEFS[clef].bottom+step,place=((number%7)+7)%7,octave=Math.floor(number/7);
 return {clef,step,letter:TRAINING_MUSIC_LETTERS[place],octave,midi:12*(octave+1)+TRAINING_MUSIC_SEMITONES[place]};
}
// The step of a tone (a MIDI number of a white key) under a clef.
function trainingMusicStep(clef,midi){
 const octave=Math.floor(midi/12)-1,place=TRAINING_MUSIC_SEMITONES.indexOf(((midi%12)+12)%12);
 return place<0?null:octave*7+place-TRAINING_MUSIC_CLEFS[clef].bottom;
}
const TRAINING_MUSIC_INTERVALS=['prim','lille sekund','stor sekund','lille terts','stor terts','kvart','tritonus','kvint','lille sekst','stor sekst','lille septim','stor septim','oktav'];
// The values: how many beats each lasts in 4/4, and what it is called.
const TRAINING_MUSIC_VALUES=[
 {id:'w',name:'helnode',beats:4},{id:'h',name:'halvnode',beats:2},{id:'q',name:'fjerdedelsnode',beats:1},{id:'e',name:'ottendedelsnode',beats:.5},{id:'s',name:'sekstendedelsnode',beats:.25},
 {id:'wr',name:'helnodepause',beats:4,rest:true},{id:'hr',name:'halvnodepause',beats:2,rest:true},{id:'qr',name:'fjerdedelspause',beats:1,rest:true},{id:'er',name:'ottendedelspause',beats:.5,rest:true},
 {id:'hd',name:'punkteret halvnode',beats:3,dotted:true},{id:'qd',name:'punkteret fjerdedelsnode',beats:1.5,dotted:true}];
function trainingMusicBeats(beats){const whole=Math.floor(beats),part=beats-whole,mark=part===.5?'½':part===.25?'¼':'';return (whole||!mark?String(whole):'')+mark+' slag'}
// The pieces a bar of rhythm is put together of: each fills whole beats, and its notes share beams.
// A note is [length in beats, rest?]; beams: how many of the cell's notes are joined, and where the second beam lies.
const TRAINING_MUSIC_CELLS={
 q:{beats:1,notes:[[1]]},ee:{beats:1,notes:[[.5],[.5]],beam:true},h:{beats:2,notes:[[2]]},
 qr:{beats:1,notes:[[1,true]]},qde:{beats:2,notes:[[1.5],[.5]]},w:{beats:4,notes:[[4]]},
 ssss:{beats:1,notes:[[.25],[.25],[.25],[.25]],beam:true},ess:{beats:1,notes:[[.5],[.25],[.25]],beam:true},sse:{beats:1,notes:[[.25],[.25],[.5]],beam:true},ere:{beats:1,notes:[[.5,true],[.5]]}};
const TRAINING_MUSIC_KINDS=[
 {id:'notes',title:'Nodenavne',line:'Hvad hedder noden på linjerne?',lead:'Se noden på nodelinjerne, og vælg dens navn. Du hører tonen, når du har svaret.',ask:'Hvad hedder noden?',
  levels:[{id:'g',name:'G-nøgle'},{id:'f',name:'F-nøgle'},{id:'gf',name:'Begge nøgler'},{id:'far',name:'Med hjælpelinjer'}]},
 {id:'values',title:'Nodeværdier',line:'Noder, pauser og hvor længe de varer',lead:'Genkend noder og pauser, og hvor mange slag de varer i 4/4.',ask:'',
  levels:[{id:'notes',name:'Noder'},{id:'rests',name:'Noder og pauser'},{id:'dotted',name:'Med punkteringer'}]},
 {id:'ear',title:'Lyt: toner',line:'Hør en tone, og find den',lead:'Først hører du c, så en ny tone. Hvilken tone er den nye?',ask:'Hvilken tone hører du efter c?',listen:true,
  levels:[{id:'few',name:'c til g',letters:[0,1,2,3,4]},{id:'all',name:'Hele skalaen',letters:[0,1,2,3,4,5,6]}]},
 {id:'intervals',title:'Lyt: intervaller',line:'Hør afstanden mellem to toner',lead:'Du hører to toner efter hinanden. Hvilket interval er der imellem dem?',ask:'Hvilket interval hører du?',listen:true,
  levels:[{id:'few',name:'Fire intervaller',steps:[2,4,7,12]},{id:'more',name:'Syv intervaller',steps:[2,3,4,5,7,9,12]},{id:'all',name:'Alle',steps:[1,2,3,4,5,6,7,8,9,10,11,12]}]},
 {id:'rhythm',title:'Lyt: rytmer',line:'Hør en rytme, og find den i noder',lead:'Efter fire slag som optakt hører du en takt i 4/4. Hvilken af takterne er det?',ask:'Hvilken takt hører du?',listen:true,
  levels:[{id:'easy',name:'Fjerdedele og ottendedele',cells:['q','ee','h']},{id:'mid',name:'Med pauser og punktering',cells:['q','ee','h','qr','qde','w']},{id:'hard',name:'Med sekstendedele',cells:['q','ee','qr','ssss','ess','sse','ere']}]}];
function trainingMusicKind(id){return TRAINING_MUSIC_KINDS.find(kind=>kind.id===id)||TRAINING_MUSIC_KINDS[0]}
function trainingMusicLevel(kind,id){return kind.levels.find(level=>level.id===id)||kind.levels[0]}
function trainingMusicPick(list,random){return list[Math.min(list.length-1,Math.floor(random()*list.length))]}
function trainingMusicShuffle(list,random){const out=[...list];for(let index=out.length-1;index>0;index--){const other=Math.floor(random()*(index+1));[out[index],out[other]]=[out[other],out[index]]}return out}
// One bar of 4/4 of the level's cells, and what it sounds like: its notes as "length" or "length r", for telling bars apart.
function trainingMusicBar(cells,random){
 const bar=[];let left=4;
 while(left>0){const fits=cells.filter(id=>TRAINING_MUSIC_CELLS[id].beats<=left&&(id!=='w'||random()<.25));const id=trainingMusicPick(fits.length?fits:['q'],random);bar.push(id);left-=TRAINING_MUSIC_CELLS[id].beats}
 return bar;
}
function trainingMusicBarNotes(bar){const notes=[];let at=0;for(const id of bar)for(const [beats,rest] of TRAINING_MUSIC_CELLS[id].notes){notes.push({at,beats,rest:!!rest});at+=beats}return notes}
// Two bars sound the same when the same notes begin at the same times and last as long (silence joins silence).
function trainingMusicBarSound(bar){return trainingMusicBarNotes(bar).filter(note=>!note.rest).map(note=>note.at+':'+note.beats).join(' ')}
// The next question of a kind at a level. before: the question just asked, so the same one does not come twice.
function trainingMusicQuestion(kindId,levelId,random=Math.random,before=null){
 const kind=trainingMusicKind(kindId),level=trainingMusicLevel(kind,levelId);
 for(let tries=0;;tries++){
  const question=trainingMusicMake(kind,level,random);
  if(tries>=20||!before||question.key!==before.key)return question;
 }
}
function trainingMusicMake(kind,level,random){
 const options=(names,right)=>names.map(name=>({id:name,label:name,right:name===right}));
 if(kind.id==='notes'){
  const clef=level.id==='gf'||level.id==='far'?trainingMusicPick(['g','f'],random):level.id;
  // On the staff and just around it: from the space under the first ledger line to the one over the staff.
  const range=level.id==='far'?[-5,-4,-3,-2,10,11,12,13]:clef==='g'?[-2,-1,0,1,2,3,4,5,6,7,8,9]:[-1,0,1,2,3,4,5,6,7,8,9,10];
  const note=trainingMusicNote(clef,trainingMusicPick(range,random));
  return {kind:'notes',key:clef+note.step,ask:kind.ask,note,right:note.letter,options:options(TRAINING_MUSIC_LETTERS,note.letter),answer:`Noden hedder ${note.letter}.`};
 }
 if(kind.id==='values'){
  const pool=TRAINING_MUSIC_VALUES.filter(value=>level.id==='dotted'||!value.dotted&&(level.id==='rests'||!value.rest)),value=trainingMusicPick(pool,random),beats=random()<.5;
  const others=trainingMusicShuffle(beats?[...new Set(pool.map(entry=>entry.beats))].filter(entry=>entry!==value.beats):pool.filter(entry=>entry!==value).map(entry=>entry.name),random).slice(0,3);
  const right=beats?trainingMusicBeats(value.beats):value.name,names=beats?[...others,value.beats].sort((a,b)=>a-b).map(trainingMusicBeats):trainingMusicShuffle([...others,value.name],random);
  return {kind:'values',key:value.id+(beats?'b':'n'),ask:beats?`Hvor længe varer ${value.rest?'pausen':'noden'} i 4/4?`:value.rest?'Hvad hedder pausen?':'Hvad hedder noden?',value,right,options:options(names,right),answer:`Det er en ${value.name}: ${trainingMusicBeats(value.beats)}.`};
 }
 if(kind.id==='ear'){
  const place=trainingMusicPick(level.letters,random),letter=TRAINING_MUSIC_LETTERS[place],midi=60+TRAINING_MUSIC_SEMITONES[place];
  return {kind:'ear',key:letter,ask:kind.ask,tones:[60,midi],right:letter,options:options(level.letters.map(index=>TRAINING_MUSIC_LETTERS[index]),letter),answer:place?`Tonen er ${letter}.`:'Tonen er c igen.'};
 }
 if(kind.id==='intervals'){
  const steps=trainingMusicPick(level.steps,random),low=55+Math.floor(random()*10),name=TRAINING_MUSIC_INTERVALS[steps];
  return {kind:'intervals',key:steps+':'+low,ask:kind.ask,tones:[low,low+steps],right:name,options:options(level.steps.map(step=>TRAINING_MUSIC_INTERVALS[step]),name),answer:`Det er en ${name}.`};
 }
 const bars=[trainingMusicBar(level.cells,random)],sounds=new Set([trainingMusicBarSound(bars[0])]);
 for(let tries=0;bars.length<4&&tries<200;tries++){const bar=trainingMusicBar(level.cells,random),sound=trainingMusicBarSound(bar);if(!sounds.has(sound)){sounds.add(sound);bars.push(bar)}}
 const right=bars[0].join(' '),shown=trainingMusicShuffle(bars,random);
 return {kind:'rhythm',key:right,ask:kind.ask,bar:bars[0],right,options:shown.map(bar=>({id:bar.join(' '),bar,right:bar===bars[0]})),answer:''};
}

// ---- The notes, drawn in the page's own ink. One staff space is 10 units; y0 is the top line. ----
function trainingMusicHead(x,y,open,whole){return `<ellipse cx="${x}" cy="${y}" rx="${whole?7.4:6.3}" ry="${whole?4.6:4.4}" transform="rotate(-20 ${x} ${y})" ${open?'fill="none" stroke="currentColor" stroke-width="2"':'fill="currentColor"'}/>`}
// A note of a value at (x, y): its head, its stem (up, or down from the middle line and over) and its flags (not under a beam).
function trainingMusicGlyph(x,y,beats,{down=false,flags=true,stem=31,line=false}={}){
 const dotted=beats===3||beats===1.5,base=dotted?beats/1.5:beats,open=base>=2;
 let out=trainingMusicHead(x,y,open,base===4);
 if(base<4){
  const sx=down?x-5.7:x+5.7,sy=down?y+1.6:y-1.6,end=down?y+stem:y-stem;
  out+=`<path d="M${sx} ${sy}V${end}" fill="none" stroke="currentColor" stroke-width="1.5"/>`;
  const count=!flags?0:base===.5?1:base===.25?2:0;
  for(let index=0;index<count;index++){const fy=end+(down?-index*7:index*7);out+=`<path d="M${sx} ${fy}c1 ${down?-7:7} 9.5 ${down?-8:8} 7.5 ${down?-19:19}" fill="none" stroke="currentColor" stroke-width="1.8"/>`}
 }
 if(dotted)out+=`<circle cx="${x+12}" cy="${y-(line?5:0)}" r="1.9" fill="currentColor"/>`;
 return out;
}
// A rest of a value, centred on x, on a staff whose top line is y0.
function trainingMusicRest(x,y0,beats){
 if(beats>=4)return `<rect x="${x-7}" y="${y0+10}" width="14" height="5.4" rx=".8" fill="currentColor"/>`;
 if(beats>=2)return `<rect x="${x-7}" y="${y0+14.6}" width="14" height="5.4" rx=".8" fill="currentColor"/>`;
 if(beats>=1)return `<path d="M${x-3} ${y0+7}l6.5 8.5c-4 3.5-4 6.5 1 11.5c-6-2-10 1.5-5 7.5" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linejoin="round"/>`;
 return `<circle cx="${x-3.5}" cy="${y0+17}" r="2.7" fill="currentColor"/><path d="M${x-3.5} ${y0+19.3}c4 1 7-1 8.5-4.300L${x} ${y0+34}" fill="none" stroke="currentColor" stroke-width="1.8"/>`;
}
function trainingMusicLines(x,width,y0){return [0,1,2,3,4].map(line=>`<path d="M${x} ${y0+line*10}H${x+width}" fill="none" stroke="currentColor" stroke-width="1" opacity=".55"/>`).join('')}
// The clefs as lines, like the app's other symbols. x is the clef's middle.
function trainingMusicClef(clef,x,y0){
 if(clef==='f')return `<circle cx="${x-7}" cy="${y0+11}" r="2.9" fill="currentColor"/><path d="M${x-7} ${y0+11}c-1.5-7 4-11 9.5-11c6.5 0 10 5 10 11.500c0 10-8.5 17-20.5 22.5" fill="none" stroke="currentColor" stroke-width="2.2"/><circle cx="${x+19}" cy="${y0+5}" r="1.9" fill="currentColor"/><circle cx="${x+19}" cy="${y0+15}" r="1.9" fill="currentColor"/>`;
 return `<path d="M${x+1} ${y0+33}c-4-.5-5-6.5-.5-8.500c5.5-2 10.5 3 9 9c-1.5 6-9.5 8-15 4.500c-7-4.5-7-13.5-1.5-20c4.5-5.5 11-10.5 11-19.500c0-5.5-2-9-4.5-9c-3.5 0-5.5 6-4.5 12.500l6 41c1 6.5-2.5 10.5-6.5 10.500c-3.5 0-5.5-2.5-5-5.5" fill="none" stroke="currentColor" stroke-width="2.1"/><circle cx="${x-6.5}" cy="${y0+56.5}" r="2.6" fill="currentColor"/>`;
}
function trainingMusicSvg(width,height,inner,label,cls=''){const scale=cls==='mu-staff'?1.7:1;return `<svg class="mu-svg${cls?' '+cls:''}" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" style="width:${Math.round(width*scale)}px;aspect-ratio:${width}/${height}" role="img" aria-label="${esc(label)}" stroke-linecap="round" stroke-linejoin="round">${inner}</svg>`}
// A staff with a clef and some notes (step numbers) side by side, with their ledger lines.
function trainingMusicStaff(clef,steps,label){
 const y0=44,left=14,gap=46,first=left+78,width=first+gap*(steps.length-1)+52;
 const notes=steps.map((step,index)=>{
  const x=first+index*gap,y=y0+40-step*5;let ledger='';
  for(let line=-2;line>=step;line-=2)ledger+=`<path d="M${x-11} ${y0+40-line*5}H${x+11}" fill="none" stroke="currentColor" stroke-width="1.2"/>`;
  for(let line=10;line<=step;line+=2)ledger+=`<path d="M${x-11} ${y0+40-line*5}H${x+11}" fill="none" stroke="currentColor" stroke-width="1.2"/>`;
  return ledger+trainingMusicGlyph(x,y,1,{down:step>=4});
 }).join('');
 return trainingMusicSvg(width,128,trainingMusicLines(left,width-left*2,y0)+trainingMusicClef(clef,left+26,y0)+notes,label,'mu-staff');
}
// One note or rest alone on a staff without a clef: the value is what is asked.
function trainingMusicValueSvg(value){
 const y0=40,width=170,x=width/2;
 return trainingMusicSvg(width,120,trainingMusicLines(18,width-36,y0)+(value.rest?trainingMusicRest(x,y0,value.beats):trainingMusicGlyph(x-(value.dotted?4:0),y0+25,value.beats)),value.rest?'En pause på nodelinjerne':'En node på nodelinjerne','mu-staff');
}
// A bar of rhythm on one line: 4/4, the notes where they fall in the bar, beamed by beat.
function trainingMusicBarSvg(bar,label){
 const line=44,beat=50,left=44,width=left+beat*4+10,y0=line-20;let out=`<path d="M6 ${line}H${width-6}" fill="none" stroke="currentColor" stroke-width="1" opacity=".55"/><path d="M${width-6} ${line-14}V${line+14}" fill="none" stroke="currentColor" stroke-width="1.4"/>`;
 out+=`<text x="20" y="${line-3}" text-anchor="middle" font-size="19" font-weight="700" fill="currentColor">4</text><text x="20" y="${line+16}" text-anchor="middle" font-size="19" font-weight="700" fill="currentColor">4</text>`;
 let at=0;
 for(const id of bar){
  const cell=TRAINING_MUSIC_CELLS[id];let inner=0;const xs=[];
  for(const [beats,rest] of cell.notes){
   const x=left+(at+inner)*beat+8;xs.push(x);
   out+=rest?trainingMusicRest(x,y0,beats):trainingMusicGlyph(x,line,beats,{flags:!cell.beam,stem:30,line:true});
   inner+=beats;
  }
  if(cell.beam){
   const top=line-30,sx=x=>x+5.7,bar1=(from,to,y)=>`<path d="M${sx(from)} ${y}H${sx(to)}" fill="none" stroke="currentColor" stroke-width="4.2" stroke-linecap="butt"/>`;
   out+=bar1(xs[0],xs.at(-1),top+1.3);
   // The second beam joins the sixteenths: all four, the last two or the first two.
   const quick=cell.notes.map(([beats])=>beats===.25),from=quick.indexOf(true),to=quick.lastIndexOf(true);
   if(from>=0&&to>from)out+=bar1(xs[from],xs[to],top+8.3);
  }
  at+=cell.beats;
 }
 return trainingMusicSvg(width,84,out,label,'mu-bar');
}

// ---- The sound ----
const trainingMusicSound={context:null,master:null,timers:[]};
function trainingMusicFrequency(midi){return 440*Math.pow(2,(midi-69)/12)}
// The context is made in the press that starts the first sound: a page may not make sound before that.
function trainingMusicContext(){
 const Audio=typeof window!=='undefined'&&(window.AudioContext||window.webkitAudioContext);if(!Audio)return null;
 const sound=trainingMusicSound;
 try{if(!sound.context)sound.context=new Audio();if(sound.context.state==='suspended'||sound.resting){sound.resting=false;sound.context.resume()}}catch{return null}
 return sound.context;
}
// With nothing new to play the sound device is let go (resting); the next sound takes it again.
function trainingMusicStop(){
 const sound=trainingMusicSound,context=sound.context,master=sound.master;sound.master=null;
 if(context&&master){try{master.gain.cancelScheduledValues(context.currentTime);master.gain.setTargetAtTime(0,context.currentTime,.015);setTimeout(()=>{try{master.disconnect();if(!sound.master){sound.resting=true;context.suspend?.()}}catch{}},200)}catch{}}
}
// What is played: tones as {midi, at, length, held} (held: the tone lasts its whole length, as in a rhythm; else it
// rings out like a struck string) and ticks as {tick:true, at}. Times are in seconds from the start.
function trainingMusicPlay(events){
 const context=trainingMusicContext();if(!context)return false;
 trainingMusicStop();
 const master=context.createGain();master.gain.value=1;master.connect(context.destination);trainingMusicSound.master=master;
 const start=context.currentTime+.06;
 for(const event of events){
  const at=start+event.at,gain=context.createGain();gain.connect(master);
  if(event.tick){
   const tick=context.createOscillator();tick.type='square';tick.frequency.value=1500;tick.connect(gain);
   gain.gain.setValueAtTime(0,at);gain.gain.linearRampToValueAtTime(.07,at+.002);gain.gain.exponentialRampToValueAtTime(.0005,at+.05);tick.start(at);tick.stop(at+.07);continue;
  }
  const frequency=trainingMusicFrequency(event.midi),length=Math.max(.12,event.length||1),end=at+length;
  gain.gain.setValueAtTime(0,at);gain.gain.linearRampToValueAtTime(.26,at+.012);
  if(event.held){gain.gain.setTargetAtTime(.17,at+.012,.08);gain.gain.setValueAtTime(.17,Math.max(at+.05,end-.07));gain.gain.linearRampToValueAtTime(0,end-.01)}
  else gain.gain.exponentialRampToValueAtTime(.0006,end);
  for(const [type,times,level] of [['triangle',1,1],['sine',2,.28],['sine',3,.1]]){
   const voice=context.createOscillator(),part=context.createGain();voice.type=type;voice.frequency.value=frequency*times;part.gain.value=level;voice.connect(part);part.connect(gain);voice.start(at);voice.stop(end+.05);
  }
 }
 return true;
}
const TRAINING_MUSIC_BEAT=.66;
// The sound of a question: two tones one after the other, or four ticks and the bar on one tone.
function trainingMusicEvents(question){
 if(question.kind==='notes')return [{midi:question.note.midi,at:0,length:1.3}];
 if(question.tones)return question.tones.map((midi,index)=>({midi,at:index*.8,length:1.4}));
 if(question.bar){
  const beat=TRAINING_MUSIC_BEAT,events=[0,1,2,3].map(index=>({tick:true,at:index*beat}));
  for(const note of trainingMusicBarNotes(question.bar))if(!note.rest)events.push({midi:69,at:(4+note.at)*beat,length:note.beats*beat*.94,held:true});
  return events;
 }
 return [];
}

// ---- The page (view "music") and the section on the subject's page ----
const trainingMusic={kind:'notes',levels:trainingStored('music-levels',{}),best:trainingStored('music-best',{}),question:null,picked:null,streak:0,right:0,total:0,timer:0,silent:false};
function trainingMusicFits(subject){return /^musik\b/i.test(String(subject||'').trim())}
const TRAINING_MUSIC_ICONS={
 notes:'<path d="M3.5 8h17M3.5 12h17M3.5 16h17"/><ellipse cx="9" cy="16" rx="2.4" ry="1.8" fill="currentColor" stroke="none"/><path d="M11.4 16V6.5"/>',
 values:'<ellipse cx="6.5" cy="17" rx="2.5" ry="1.9"/><path d="M9 17V6"/><ellipse cx="16" cy="17" rx="2.5" ry="1.9" fill="currentColor"/><path d="M18.5 17V6c.5 2.5 3 3 2.5 6"/>',
 ear:'<path d="M7 9.500a5 5 0 0 1 10 0c0 3-2.5 3.5-3 6a3 3 0 0 1-5.5 1.5"/><path d="M10 10a2 2 0 0 1 4 0c0 1.2-1 1.5-1.5 2.5"/>',
 intervals:'<circle cx="6.5" cy="16.5" r="2.3"/><circle cx="17.5" cy="7.5" r="2.3"/><path d="M8.5 14.500l7-5"/><path d="M12.5 9h3.500v3.5"/>',
 rhythm:'<path d="M5 18V7M11 18V7M5 7h6"/><ellipse cx="3.6" cy="18" rx="1.7" ry="1.3" fill="currentColor"/><ellipse cx="9.6" cy="18" rx="1.7" ry="1.3" fill="currentColor"/><path d="M19 18V7"/><ellipse cx="17.6" cy="18" rx="1.7" ry="1.3" fill="currentColor"/>',
 play:'<path d="M8 5.500v13l10.5-6.500z"/>',again:'<path d="M4.5 12a7.5 7.5 0 1 0 2.3-5.4"/><path d="M4.5 4.500v4h4"/>'};
function trainingMusicIcon(name){return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${TRAINING_MUSIC_ICONS[name]||''}</svg>`}
function trainingMusicSectionHtml(subject){
 if(!trainingMusicFits(subject))return '';
 const tiles=TRAINING_MUSIC_KINDS.map(kind=>`<button type="button" class="tr-skill mu-tile" style="--th-hue:${kind.listen?262:286}" data-mu-open="${kind.id}"><span class="tr-skill-icon" aria-hidden="true">${trainingMusicIcon(kind.id)}</span><span class="tr-skill-text"><strong>${esc(kind.title)}</strong><small>${esc(kind.line)}</small></span></button>`).join('');
 return `<section class="tr-section" aria-labelledby="muSectionTitle"><header><h2 id="muSectionTitle">Noder, rytmer og gehør</h2></header><div class="tr-skills mu-tiles" role="group" aria-label="Øvelser i noder, rytmer og gehør">${tiles}</div></section>`;
}
function trainingMusicLevelId(kind){return trainingMusicLevel(kind,trainingMusic.levels[kind.id]).id}
function trainingMusicBestKey(kind){return kind.id+':'+trainingMusicLevelId(kind)}
function trainingMusicNext({sound=true}={}){
 const state=trainingMusic,kind=trainingMusicKind(state.kind);clearTimeout(state.timer);
 state.question=trainingMusicQuestion(kind.id,trainingMusicLevelId(kind),Math.random,state.question);state.picked=null;
 if(kind.listen&&sound)state.silent=!trainingMusicPlay(trainingMusicEvents(state.question));else trainingMusicStop();
 trainingPaintMusic();
}
function trainingMusicOpen(kindId,{sound=true}={}){
 const state=trainingMusic;state.kind=trainingMusicKind(kindId).id;state.streak=0;state.right=0;state.total=0;state.question=null;
 // The press that opens the page is also the one that lets the page make sound.
 if(sound)trainingMusicContext();
 if(trainingState.view!=='music'){trainingCloseMenu();trainingCloseOverlay();trainingSetView('music');trainingPaintSessionBar()}
 trainingMusicNext({sound});trainingPaintSessionBar();
}
function trainingMusicAnswer(id){
 const state=trainingMusic,question=state.question;if(!question||state.picked!==null)return;
 const option=question.options.find(option=>option.id===id);if(!option)return;
 state.picked=id;state.total++;
 if(option.right){state.right++;state.streak++;const key=trainingMusicBestKey(trainingMusicKind(state.kind));if(state.streak>(state.best[key]||0)){state.best={...state.best,[key]:state.streak};trainingStore('music-best',state.best)}}else state.streak=0;
 // The note read is heard once it is answered; what was listened to is heard again after a wrong answer.
 if(question.kind==='notes'||(!option.right&&question.kind!=='values'))trainingMusicPlay(trainingMusicEvents(question));
 trainingPaintMusic();
 // A right answer goes on by itself; after a wrong one the right answer stands until "Næste" is pressed.
 if(option.right)state.timer=setTimeout(()=>{if((typeof page==='undefined'||page==='training')&&trainingState.view==='music'&&state.question===question)trainingMusicNext()},question.kind==='notes'?1100:900);
}
function trainingMusicStageHtml(question,answered){
 if(question.kind==='notes')return trainingMusicStaff(question.note.clef,[question.note.step],`En node i ${TRAINING_MUSIC_CLEFS[question.note.clef].name}`);
 if(question.kind==='values')return trainingMusicValueSvg(question.value);
 const play=`<button type="button" class="mu-play" data-mu-play>${trainingMusicIcon(answered?'again':'play')}<span>${answered?'Hør igen':'Afspil igen'}</span></button>`;
 // What was heard is shown as notes once it is answered.
 if(answered&&question.tones){const steps=question.tones.map(midi=>trainingMusicStep('g',midi));if(steps.every(step=>step!==null))return trainingMusicStaff('g',steps,'De to toner som noder')+play}
 return play;
}
function trainingMusicPageHtml(){
 const state=trainingMusic,kind=trainingMusicKind(state.kind),question=state.question,level=trainingMusicLevelId(kind);if(!question)return '';
 const answered=state.picked!==null,picked=question.options.find(option=>option.id===state.picked),right=!!picked?.right;
 const tabs=TRAINING_MUSIC_KINDS.map(entry=>`<button type="button" class="ts-group${entry.id===kind.id?' is-on':''}" data-mu-open="${entry.id}" aria-pressed="${entry.id===kind.id}">${esc(entry.title)}</button>`).join('');
 const chips=kind.levels.map(entry=>`<button type="button" class="gr-topic${entry.id===level?' is-on':''}" data-mu-level="${entry.id}" aria-pressed="${entry.id===level}"><span>${esc(entry.name)}</span></button>`).join('');
 const state_=option=>answered?(option.right?' is-right':option.id===state.picked?' is-wrong':''):'';
 const choices=question.options.map((option,index)=>`<button type="button" class="mu-choice${option.bar?' is-bar':''}${state_(option)}" data-mu-pick="${esc(option.id)}" ${answered?'disabled':''}>${option.bar?`<span class="mu-choice-no" aria-hidden="true">${index+1}</span>${trainingMusicBarSvg(option.bar,'Takt '+(index+1))}`:esc(option.label)}</button>`).join('');
 const best=state.best[trainingMusicBestKey(kind)]||0;
 const score=`<p class="mu-score" aria-live="polite"><span><strong>${state.streak}</strong> i træk</span><span><strong>${state.right}</strong> af ${state.total} rigtige</span>${best?`<span>Bedst: <strong>${best}</strong> i træk</span>`:''}</p>`;
 const result=answered?`<p class="mu-result ${right?'is-right':'is-wrong'}" role="status">${trainingHubIcon(right?'check':'close')}<span>${right?'Rigtigt':'Ikke helt'}${question.answer?' · '+esc(question.answer):question.bar&&!right?` · Det var takt ${question.options.findIndex(option=>option.right)+1}.`:''}</span></p>`:'';
 const silent=kind.listen&&state.silent?'<p class="mu-note">Lyden kunne ikke startes. Tryk på Afspil igen.</p>':'';
 const next=answered&&!right?`<button type="button" class="mu-next" data-mu-next>Næste${trainingHubIcon('chevron')}</button>`:'';
 return `<div class="gr mu-page" data-no-word-help><header class="gr-head"><button type="button" class="tr-icon" data-mu-back aria-label="Tilbage" title="Tilbage">${trainingHubIcon('close')}</button><div><p class="gr-kicker">Musik</p><h1>${esc(kind.title)}</h1><p class="gr-lead">${esc(kind.lead)}</p></div></header>
<nav class="ts-groups" aria-label="Øvelser">${tabs}</nav><div class="gr-topics" role="group" aria-label="Niveau">${chips}</div>
<section class="mu-card" aria-label="Øvelse">${score}<h2 class="mu-ask">${esc(question.ask)}</h2><div class="mu-stage">${trainingMusicStageHtml(question,answered)}</div>${silent}
<div class="mu-choices is-${question.kind}" role="group" aria-label="Svar">${choices}</div><div class="mu-foot">${result}${next}</div></section></div>`;
}
function trainingPaintMusic(){
 const box=trainingState.root?.querySelector?.('#trainingMusic');if(!box)return;
 const on=trainingState.view==='music';if(box.hidden===on)box.hidden=!on;
 if(!on){if(trainingMusic.question){clearTimeout(trainingMusic.timer);trainingMusicStop();trainingMusic.question=null}return}
 // The page opened without a press (the window was drawn again): a question stands there, silent until "Afspil igen".
 if(!trainingMusic.question)trainingMusic.question=trainingMusicQuestion(trainingMusic.kind,trainingMusicLevelId(trainingMusicKind(trainingMusic.kind)));
 const html=trainingMusicPageHtml();
 if(box._html!==html){box.innerHTML=html;box._html=html}
}
function trainingMusicClick(find){
 const open=find('[data-mu-open]');if(open){trainingMusicOpen(open.dataset.muOpen);return true}
 if(trainingState.view!=='music')return false;
 if(find('[data-mu-back]')){trainingSetView('home');return true}
 const level=find('[data-mu-level]');
 if(level){const state=trainingMusic;state.levels={...state.levels,[state.kind]:level.dataset.muLevel};trainingStore('music-levels',state.levels);state.streak=0;state.right=0;state.total=0;trainingMusicNext();return true}
 const pick=find('[data-mu-pick]');if(pick){trainingMusicAnswer(pick.dataset.muPick);return true}
 if(find('[data-mu-play]')){const question=trainingMusic.question;if(question){trainingMusic.silent=!trainingMusicPlay(trainingMusicEvents(question));trainingPaintMusic()}return true}
 if(find('[data-mu-next]')){trainingMusicNext();return true}
 return false;
}
function trainingMusicCrumbs(next){return `<span class="tr-crumb">${esc(trainingState.active?.subject||'Musik')}</span>${next}<span class="tr-crumb is-here">${esc(trainingMusicKind(trainingMusic.kind).title)}</span>`}
// The keys: a note's letter or an option's number answers, the space bar plays again, Enter goes on.
function trainingMusicKey(event){
 if(typeof page!=='undefined'&&page!=='training'||trainingState.view!=='music'||event.metaKey||event.ctrlKey||event.altKey)return;
 if(event.target?.closest?.('input,textarea,select,[contenteditable="true"]'))return;
 const state=trainingMusic,question=state.question;if(!question)return;
 const key=String(event.key||'').toLowerCase();
 if(key==='enter'&&state.picked!==null){event.preventDefault();trainingMusicNext();return}
 if(key===' '&&trainingMusicKind(state.kind).listen){event.preventDefault();state.silent=!trainingMusicPlay(trainingMusicEvents(question));return}
 if(state.picked!==null)return;
 const byLetter=['notes','ear'].includes(question.kind)&&question.options.find(option=>option.id===key),byNumber=/^[1-9]$/.test(key)&&question.kind!=='notes'&&question.kind!=='ear'&&question.options[Number(key)-1];
 const option=byLetter||byNumber;if(option){event.preventDefault();trainingMusicAnswer(option.id)}
}
if(typeof document!=='undefined'&&document.addEventListener)document.addEventListener('keydown',trainingMusicKey);
