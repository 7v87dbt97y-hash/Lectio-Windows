// Mundtlig eksamen as a real conversation (22.12.2026, asked for: "så den rent faktisk er den ægte AI chatfunktion").
// ChatGPT's own voice speaks and listens at the same time: the microphone and the loudspeaker are connected directly to
// OpenAI (WebRTC, lectio_core/training/live_voice.py). It hears itself when the student has finished, waits while they
// think, and stops when they speak. The words of both come as text beside the sound and are saved as ordinary messages.
//
// It lies under the page of training-voice.js: trainingVoice.live is this call, and null (or state "off") where it
// cannot be had. The Mac's own voice and ear then take over by themselves, from the question that waits.
// state: waiting (for the examiner's opening) | starting | on | broken (cut off twice; pressed to go on) | off
function trainingLiveCan(){return typeof RTCPeerConnection==='function'&&typeof navigator!=='undefined'&&!!navigator.mediaDevices?.getUserMedia}
function trainingLiveNew(cuts=[]){
 const live={state:'waiting',turns:new Map(),pending:[],saves:Promise.resolve(),opening:false,call:'',pc:null,mic:null,sound:null,half:false,cuts,said:'',lost:0};
 // Asked for at once, in the press that began the exam: the permission is given while the examiner finds a topic.
 live.asked=navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}}).then(mic=>{live.mic=mic;if(live.gone)mic.getTracks().forEach(track=>track.stop());return mic});
 live.asked.catch(()=>{});
 return live;
}
function trainingLive(){const live=trainingVoice.live;return live&&live.state!=='off'?live:null}
function trainingLiveTalk(live,role){return [...live.turns.values()].filter(turn=>turn.role===role)}
function trainingLiveText(){const live=trainingLive();return live?trainingLiveTalk(live,'user').map(turn=>turn.text.trim()).filter(Boolean).join(' '):''}
// The sound ends here; the saving of what was said goes on by itself.
function trainingLiveEnd(live=trainingVoice.live){
 if(!live||live.gone)return;live.gone=true;
 live.mic?.getTracks().forEach(track=>track.stop());
 if(live.sound){live.sound.pause?.();live.sound.srcObject=null}
 try{live.pc?.close()}catch{}
 if(live.call)api('training-voice-stop',{call:live.call},8000).catch(()=>{});
}
function trainingLiveOff(message){
 const v=trainingVoice,live=v.live;if(!live)return;
 for(const turn of trainingLiveTalk(live,'user'))trainingLiveSave(live,turn);
 trainingLiveEnd(live);v.live={state:'off'};v.phase='thinking';
 toast(message+' Macens egen stemme tager over.');
 const off=v.live;
 trainingLiveUnsaved(live).then(take=>{
  if(!v.open||v.live!==off)return;
  const text=take();
  if(text){v.heard=[text];v.phase='paused';v.error='Svaret blev ikke sendt. Prøv igen.'}
  else if(!trainingState.active?.busy&&trainingVoiceLast()?.role==='user')trainingVoiceListen();
  trainingVoiceTick();
 });
}

async function trainingLiveStart(){
 const v=trainingVoice,live=v.live,id=trainingState.active.id;live.state='starting';live.id=id;
 const spoken=(trainingState.active.messages||[]).filter(message=>!message.page_line&&String(message.content||'').trim());
 live.opening=spoken.length===1&&spoken[0].role==='assistant'; // Said aloud as it stands on the page: not one more message.
 try{
  const mic=await live.asked;if(live.gone)return;
  const pc=live.pc=new RTCPeerConnection();mic.getTracks().forEach(track=>pc.addTrack(track,mic));
  const events=pc.createDataChannel('oai-events');events.onmessage=event=>trainingLiveHeard(live,event.data);
  const connected=new Promise((resolve,reject)=>{
   events.onopen=resolve;live.timer=setTimeout(()=>reject(Error('Der kom ingen forbindelse til samtalen.')),35000);
   live.fail=()=>reject(Error('Forbindelsen til samtalen blev afbrudt.'));
  });
  connected.catch(()=>{});
  const cut=()=>live.state==='on'?trainingLiveCut(live):live.fail();
  events.onclose=cut;
  pc.onconnectionstatechange=()=>{
   if(pc.connectionState==='failed'||pc.connectionState==='closed')cut();
   // A short loss of the network heals by itself.
   else live.lost=pc.connectionState==='disconnected'?Date.now():0;
  };
  pc.ontrack=event=>{const sound=live.sound=live.sound||new Audio();sound.autoplay=true;sound.srcObject=event.streams?.[0]||new MediaStream([event.track]);Promise.resolve(sound.play()).catch(()=>{})};
  await pc.setLocalDescription(await pc.createOffer());
  await new Promise(resolve=>{if(pc.iceGatheringState==='complete')return resolve();pc.onicegatheringstatechange=()=>pc.iceGatheringState==='complete'&&resolve();setTimeout(resolve,1500)});
  const answer=await api('training-voice-start',{session_id:id,sdp:pc.localDescription.sdp},30000);live.call=answer.call;
  if(live.gone){api('training-voice-stop',{call:live.call},8000).catch(()=>{});return}
  await pc.setRemoteDescription({type:'answer',sdp:answer.sdp});await connected;clearTimeout(live.timer);
  if(live.gone)return;
  live.state='on';live.onAt=Date.now();trainingVoiceTick();
 }catch(error){
  clearTimeout(live.timer);if(live.gone||v.live!==live)return;
  trainingLiveOff(error?.name==='NotAllowedError'?'Lectio fik ikke lov til mikrofonen.':error?.name==='NotFoundError'?'Der er ingen mikrofon at tale i.':String(error?.message||'Samtalen kunne ikke startes.'));
 }
}
// Cut off: once by itself on again, from where it had come to. Again within a minute, the student is asked.
// Also with the microphone off: it is never opened again without a press.
function trainingLiveCut(live){
 const v=trainingVoice;if(live.gone||v.live!==live)return;
 for(const turn of trainingLiveTalk(live,'user'))trainingLiveSave(live,turn);
 trainingLiveEnd(live);
 const cuts=[...live.cuts.filter(at=>Date.now()-at<60000),Date.now()];
 live.saves.then(()=>{
  if(!v.open||v.live!==live)return;
  if(cuts.length<2&&v.phase!=='paused'){v.live=trainingLiveNew(cuts);v.phase='thinking'}
  else{live.state='broken';v.phase='paused';v.error='Samtalen blev afbrudt. Det, I har sagt, er gemt.'}
  trainingVoiceTick();
 });
}

function trainingLiveWords(text){return String(text||'').toLowerCase().match(/[\p{L}\p{N}]+/gu)||[]}
// The loudspeaker heard by the microphone: words the examiner is saying come back as the student's.
function trainingLiveEcho(live,text){
 const words=trainingLiveWords(text),own=new Set(trainingLiveWords(live.said)),same=words.filter(word=>own.has(word)).length;
 // A short answer borrows the question's words ("¿Te gusta la comida?" "Me gusta la comida"): one word of its own is enough.
 return words.length>=4&&(words.length<8?same===words.length:same/words.length>=.8);
}
function trainingLiveHeard(live,data){
 const v=trainingVoice;let event;try{event=JSON.parse(data)}catch{return}
 if(live.gone||v.live!==live)return;
 if(event.type==='turn.created'&&event.turn?.id){
  live.spoke=true;
  const {id,role}=event.turn,turn={id,role:role==='assistant'?'assistant':'user',text:String(event.turn.transcript||''),over:false};
  turn.over=turn.role==='user'&&(trainingLiveTalk(live,'assistant').length>0||Date.now()-(live.spokeAt||0)<1200);
  turn.opening=turn.role==='assistant'&&live.opening;if(turn.opening)live.opening=false;
  live.turns.set(id,turn);
 }else if(event.type==='turn.delta'&&live.turns.has(event.turn_id))live.turns.get(event.turn_id).text+=String(event.delta||'');
 else if(event.type==='turn.done'&&event.turn?.id){
  const turn=live.turns.get(event.turn.id)||{id:event.turn.id,role:event.turn.role==='assistant'?'assistant':'user'};
  turn.text=String(event.turn.transcript||turn.text||'');
  if(turn.role==='assistant'){live.said=turn.text;live.spokeAt=Date.now()}
  if(turn.over&&trainingLiveEcho(live,turn.text)){live.half=true;live.turns.delete(turn.id)} // From now on one at a time, as on a loud phone.
  else if(turn.opening)live.turns.delete(turn.id);
  else trainingLiveSave(live,turn);
 }else if(event.type==='error')console.warn('Mundtlig eksamen',event);
 else return;
 for(const turn of trainingLiveTalk(live,'assistant'))live.said=turn.text;
 trainingVoiceTick();
}
// In the order it was said. What could not be saved is tried again with the next, and by itself a few times, also after
// the page has closed; it stands on the page meanwhile.
function trainingLiveSave(live,turn){
 live.turns.delete(turn.id);if(!turn.text.trim())return;
 live.pending.push(turn);trainingLiveFlush(live);
}
function trainingLiveFlush(live){
 return live.saves=live.saves.then(async()=>{
  while(live.pending.length){
   const next=live.pending[0];
   const session=trainingRemember(await api('training-voice-turn',{session_id:live.id,turn_id:next.id,role:next.role,text:next.text.trim()},15000));
   live.pending.shift();live.tries=0;if(trainingState.active?.id===live.id)trainingState.active=session;
  }
 }).catch(error=>{
  console.warn('Mundtlig eksamen: indlægget blev ikke gemt',error);
  live.tries=(live.tries||0)+1;clearTimeout(live.again);if(live.tries<8)live.again=setTimeout(()=>trainingLiveFlush(live),5000);
 });
}
// One more try, and then the student's words that still are not saved: they go along with the next message instead.
async function trainingLiveUnsaved(live){
 await live.saves;if(live.pending.length)await trainingLiveFlush(live);
 return ()=>live.pending.splice(0).filter(turn=>turn.role==='user').map(turn=>turn.text.trim()).join('\n\n');
}

function trainingLiveTick(active){
 const v=trainingVoice,live=v.live;
 if(live.state==='waiting'){
  // The examiner's opening is written first, from the student's material.
  if(active.id&&!active.busy&&!v.sending&&!trainingVoiceProblem(active)&&(active.messages||[]).some(message=>message.role==='assistant'&&!message.incomplete)){v.phase='thinking';trainingLiveStart()}
 }else if(live.state==='on'){
  if(live.lost&&Date.now()-live.lost>8000){trainingLiveCut(live);return}
  // The examiner always begins. Silence means that no sound comes through (a microphone that sends nothing).
  if(!live.spoke&&Date.now()-live.onAt>20000){trainingLiveOff('Der kom ingen lyd igennem til samtalen.');return}
  const speaks=trainingLiveTalk(live,'assistant').length>0;
  if(v.phase!=='paused')v.phase=speaks?'speaking':live.said||trainingLiveTalk(live,'user').length?'listening':'thinking';
  // Closed until the examiner has begun: noise in the room would keep the opening waiting.
  const open=v.phase!=='paused'&&!!live.spoke&&!(live.half&&(speaks||Date.now()-(live.spokeAt||0)<400));
  live.mic?.getAudioTracks().forEach(track=>{if(track.enabled!==open)track.enabled=open});
  if(live.sound&&live.sound.muted!==(v.phase==='paused'))live.sound.muted=v.phase==='paused';
 }
}
function trainingLiveToggle(){
 const v=trainingVoice,live=v.live;
 if(live.state==='broken'){v.error='';v.live=trainingLiveNew();v.phase='thinking'}
 else if(live.state==='on')v.phase=v.phase==='paused'?'listening':'paused';
 trainingVoiceTick();
}
function trainingLiveStatus(){
 const v=trainingVoice,live=v.live;
 if(live.state==='broken')return 'Afbrudt';
 if(live.state==='starting'&&!live.mic)return 'Giv Lectio lov til at bruge mikrofonen';
 if(live.state==='starting'||live.state==='on'&&v.phase==='thinking')return 'Eksaminator er på vej';
 if(v.phase==='paused')return 'Mikrofonen er slået fra';
 if(v.phase==='speaking')return 'Eksaminator taler';
 if(v.phase==='listening')return trainingLiveText()?'Lytter':trainingVoiceTurns()?'Din tur':'Din tur. Hold dit oplæg';
 return 'Eksaminator finder et emne';
}
// What is being said now, and before it what has been said but is not saved yet.
function trainingLiveHtml(){
 const live=trainingLive(),saved=new Set((trainingState.active?.messages||[]).map(message=>message.content));
 return live.pending.filter(turn=>!saved.has(turn.text.trim())).map(turn=>trainingVoiceTurnHtml(turn.role==='user'?'you':'examiner',esc(turn.text.trim()))).join('')+
  [...live.turns.values()].filter(turn=>!turn.opening&&turn.text.trim()).map(turn=>trainingVoiceTurnHtml(turn.role==='user'?'you':'examiner',`<span class="tv-said">${esc(turn.text.trim())}</span>`,' is-now')).join('');
}
if(typeof window!=='undefined')window.addEventListener?.('pagehide',()=>trainingLiveEnd());
