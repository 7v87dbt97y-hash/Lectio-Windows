// Mundtlig eksamen as a spoken conversation (16.12.2026, asked for: "have en mundtlig samtale, hvor man også kunne se,
// hvad man selv sagde, og hvad selve chatbotten sagde"). The examiner's reply is read aloud by the Mac's voice while it
// arrives, its words marked as they are said; then the Mac listens (native/LiveSpeech.swift, on this Mac only) and what
// the student says stands on the page as it is heard. Each turn is an ordinary message of the conversation, so all of
// it can be read afterwards. Since 22.12.2026 ChatGPT's own voice holds the conversation (training-live.js); what
// stands here is the page around it, and what takes over when that voice cannot be had.
//
// One at a time: the Mac never listens while it speaks (it would hear the examiner as the student). After a pause the
// answer is sent by itself, but never during the opening talk, where one stops to think; "Færdig" sends at any time.
const TRAINING_VOICE_PAUSE=2200; // After the Mac has closed a sentence (1.6 s of silence): how long before the answer goes.
const TRAINING_VOICE_END='Eksaminationen er slut. Giv mig feedback på det, jeg sagde.';
const TRAINING_VOICE_LOCALES={es:'es-ES',en:'en-GB',de:'de-DE',fr:'fr-FR'};
const trainingVoice={open:false,id:'',phase:'',lang:'da',heard:[],partial:'',lastHeard:0,listenAt:0,beat:0,sink:null,timer:0,
 reply:'',said:0,done:'',skip:'',sentences:[],utter:null,utterStarted:0,word:null,sending:'',error:'',blocked:false,began:0,live:null,auto:trainingStored('voice-auto',true)!==false};

function trainingVoiceBridge(){try{return window.webkit?.messageHandlers?.lectioSpeech||null}catch{return null}}
function trainingVoiceReady(){return !!trainingVoiceBridge()&&trainingDictionaryCanSpeak()}
// The mark a message goes with: a spoken turn, or the request for feedback when the exam has ended.
function trainingVoiceMark(text){return String(text||'').endsWith(TRAINING_VOICE_END)?{voice:'end'}:trainingVoice.open?{voice:'turn'}:{}}
// The reply as it is said: without markdown, links' addresses and the like.
function trainingVoicePlain(text){
 return withoutSourceCodes(String(text||'')).replace(/\[([^\]]+)\]\([^)]*\)/g,'$1').replace(/^\s*(?:#{1,6}|[-*•]|>)\s+/gm,'').replace(/\*\*|__|`/g,'').replace(/(^|\s)[*_]([^*_\n]+)[*_](?=\W|$)/g,'$1$2').replace(/[ \t]+/g,' ').trim();
}
const TRAINING_VOICE_SHORT=/(?:^|[\s(])(?:fx|f\.eks|bl\.a|ca|dvs|evt|osv|mht|nr|kr|mio|mia|pct|jf|Dr|Mr|Mrs|Sr|Sra|\d+)\.$/i;
// Its sentences. While it is still being written only those that are whole: the last one may go on.
function trainingVoiceSentences(text,whole=true){
 const out=[];let start=0;const plain=trainingVoicePlain(text),ends=/[.!?…]+["»”’)]*(?=\s)|\n+/g;
 for(let match;(match=ends.exec(plain));){
  const end=match.index+match[0].length,piece=plain.slice(start,end).trim();
  if(!piece||match[0][0]!=='\n'&&TRAINING_VOICE_SHORT.test(piece))continue;
  out.push(piece);start=end;
 }
 const rest=plain.slice(start).trim();if(whole&&rest)out.push(rest);
 return out;
}
function trainingVoiceLast(active=trainingState.active){const messages=active?.messages||[];return messages[messages.length-1]||null}
function trainingVoiceTurns(active=trainingState.active){return (active?.messages||[]).filter(message=>message.role==='user'&&message.voice&&!message.page_line).length}
function trainingVoiceText(){return typeof trainingLive==='function'&&trainingLive()?trainingLiveText():[...trainingVoice.heard,trainingVoice.partial].filter(Boolean).join(' ').trim()}
function trainingVoiceProblem(active=trainingState.active){return trainingState.clientErrors.get(active?.id||trainingDraftKey(active))||(!active?.busy&&active?.error)||''}

// The button over an oral exam's conversation: on with it aloud.
function trainingVoiceTool(active,view){
 if(view!=='chat'||active?.mode!=='oral'||active.exam_task||trainingVoice.open||!trainingVoiceReady())return '';
 return `<button type="button" class="tr-tool" data-voice-open title="Fortsæt eksamen som en samtale">${trainingHubIcon('oral')}<span>Tal</span></button>`;
}
function trainingVoiceOpen(subject){
 if(!trainingVoiceReady())return false;
 // One ear on the Mac: a lesson's live transcript that is being written keeps it.
 if(moduleSpeechSink&&moduleSpeechSink!==trainingVoice.sink){toast('Macen lytter til en time lige nu. Skjul live-transskriptet, og prøv igen.');return false}
 const v=trainingVoice;trainingVoiceClose();
 Object.assign(v,{open:true,id:'',phase:'thinking',lang:trainingLanguage(subject)?.lang||'da',heard:[],partial:'',listenAt:0,reply:'',said:0,done:'',skip:'',sentences:[],word:null,sending:'',error:'',blocked:false,began:Date.now(),live:typeof trainingLiveCan==='function'&&trainingLiveCan()?trainingLiveNew():null});
 try{speechSynthesis.getVoices()}catch{} // The list of voices is empty until it has been asked for once.
 v.timer=setInterval(trainingVoiceTick,120);
 return true;
}
// A new oral exam: the page opens, and the examiner begins. False where it cannot be spoken: it is then written.
function trainingVoiceStart(subject,line){
 if(!trainingOnline()||!trainingVoiceOpen(subject))return false;
 trainingStart({subject,mode:'oral',message:line});trainingVoiceTick();return true;
}
// An exam that was begun goes on: the question that waits is read aloud again.
function trainingVoiceResume(){
 const active=trainingState.active;if(!active?.id||active.mode!=='oral')return;
 // After the feedback a new exam begins; the old one has ended.
 const asked=[...(active.messages||[])].reverse().find(message=>message.role==='user');
 if(asked?.voice==='end'){if(!active.busy)trainingVoiceStart(active.subject,trainingStartLine('oral',false));return}
 if(!trainingVoiceOpen(active.subject))return;
 trainingVoice.id=active.id;
 if(!trainingVoice.live&&!active.busy&&trainingVoiceLast(active)?.role!=='assistant'&&!trainingVoiceProblem(active))trainingVoiceListen();
 trainingVoiceTick();
}
// Left in the middle of an answer (another page or conversation, or the app is closed): what was said stands in that
// conversation's field. The live voice saves its own turns (trainingLiveSave).
function trainingVoiceKeep(text=trainingVoice.live&&trainingVoice.live.state!=='off'?'':trainingVoiceText(),id=trainingVoice.id){
 if(!text||!id)return;
 trainingVoiceDraft(text,trainingState.active?.id===id?trainingState.active:trainingState.sessions.get(id));trainingVoiceForget();
}
function trainingVoiceForget(){trainingVoice.heard=[];trainingVoice.partial=''}
function trainingVoiceClose(){
 const v=trainingVoice;if(!v.open)return;
 trainingVoiceKeep();
 v.open=false;clearInterval(v.timer);v.timer=0;trainingVoiceHush();trainingVoiceDeaf();
 if(v.live&&v.live.state!=='off'){for(const turn of trainingLiveTalk(v.live,'user'))trainingLiveSave(v.live,turn);trainingLiveEnd()}
 const root=trainingState.root;root?.classList?.remove('is-voice');root?.querySelector('#trainingVoice')?.remove();
 if(page==='training'&&root?.isConnected){trainingPaint();trainingScrollToBottom(true)}
}

// The voice.
function trainingVoicePick(list,lang){
 const own=(list||[]).filter(voice=>String(voice.lang||'').toLowerCase().startsWith(lang));
 // A better voice the student has downloaded, else Mónica in Spanish, else the Mac's own choice for the language.
 return own.find(voice=>/premium/i.test(voice.name+voice.voiceURI))||own.find(voice=>/enhanced|forbedret|udvidet/i.test(voice.name+voice.voiceURI))||own.find(voice=>/^m[oó]nica/i.test(voice.name))||null;
}
function trainingVoiceSay(text){
 const v=trainingVoice,say=new SpeechSynthesisUtterance(text),tag=TRAINING_VOICE_LOCALES[v.lang]||'da-DK';
 say.lang=tag;say.rate=1;
 try{const voice=trainingVoicePick(speechSynthesis.getVoices(),v.lang);if(voice)say.voice=voice}catch{}
 // Kept on the state: an utterance nothing holds on to is thrown away before it says it has ended.
 v.utter=say;v.utterStarted=Date.now();v.word=null;v.phase='speaking';
 const ended=()=>{if(v.utter!==say)return;v.utter=null;v.word=null;v.said++;trainingVoiceTick()};
 say.onend=ended;say.onerror=ended;
 say.onboundary=event=>{if(v.utter===say&&(!event.name||event.name==='word')){v.word=Number(event.charIndex)||0;trainingVoicePaint()}};
 try{speechSynthesis.speak(say)}catch{ended()}
}
function trainingVoiceHush(){const v=trainingVoice,was=v.utter;v.utter=null;v.word=null;if(was)try{speechSynthesis.cancel()}catch{}}

// The ear.
function trainingVoiceListen({keep=false}={}){
 const v=trainingVoice,handler=trainingVoiceBridge();if(!v.open||!handler)return;
 if(moduleSpeechSink&&moduleSpeechSink!==v.sink){v.phase='paused';v.error='Macen lytter til en time lige nu.';return}
 if(!keep)v.heard=[];
 v.partial='';v.error='';v.blocked=false;v.phase='listening';v.lastHeard=Date.now();
 v.sink=trainingVoiceHeard;moduleSpeechSink=v.sink;
 // Asked for again every few seconds: the Mac stops listening by itself when the page no longer asks.
 const ask=()=>{if(moduleSpeechSink===v.sink)handler.postMessage({action:'start',locale:TRAINING_VOICE_LOCALES[v.lang]||'da-DK'});else trainingVoicePause()};
 clearInterval(v.beat);ask();v.beat=setInterval(ask,4000);
}
function trainingVoiceDeaf(){
 const v=trainingVoice;clearInterval(v.beat);v.beat=0;
 if(v.sink&&moduleSpeechSink===v.sink){moduleSpeechSink=null;trainingVoiceBridge()?.postMessage({action:'stop'})}
 v.sink=null;
}
function trainingVoiceHeard(update){
 const v=trainingVoice;if(!v.open||v.phase!=='listening')return;
 if(update.state==='error'){trainingVoiceDeaf();v.heard=[trainingVoiceText()].filter(Boolean);v.partial='';v.phase='paused';v.blocked=true;v.error=String(update.error||'Macen kunne ikke lytte med.');trainingVoicePaint();return}
 const words=String(update.final?.text||'').trim(),partial=String(update.partial||'').trim();
 if(words)v.heard.push(words);
 if(words||partial!==v.partial)v.lastHeard=Date.now();
 v.partial=partial;trainingVoicePaint();
}

// What the student said goes as the next message.
async function trainingVoiceSend(){
 const v=trainingVoice,text=trainingVoiceText().slice(0,20000);if(!v.open||!text||v.sending||trainingState.active?.busy)return;
 const id=v.id,there=session=>(session?.messages||[]).some(message=>message.role==='user'&&message.content===text);
 trainingVoiceDeaf();v.phase='thinking';v.sending=text;v.heard=[];v.partial='';v.error='';trainingVoicePaint();
 await trainingSend(text);
 // Left while it was on its way, and it never got there: it stands in the field.
 if(!v.open||v.sending!==text){if(!there(trainingState.sessions.get(id)))trainingVoiceKeep(text,id);return}
 v.sending='';
 const said=there(trainingState.active);
 // Not taken (the connection was gone): what was said is not lost. A failed send has its own "Prøv igen".
 if(!said&&!trainingVoiceProblem()){v.heard=[text];v.phase='paused';v.error='Svaret blev ikke sendt. Prøv igen.'}
 trainingVoiceTick();
}
function trainingVoicePause(){
 const v=trainingVoice;if(!v.open||v.phase==='paused')return;
 trainingVoiceHush();trainingVoiceDeaf();v.heard=[trainingVoiceText()].filter(Boolean);v.partial='';v.phase='paused';trainingVoicePaint();
}
function trainingVoiceOn(){
 const v=trainingVoice,last=trainingVoiceLast();if(!v.open)return;
 v.error='';v.blocked=false;
 if(v.heard.length||last?.role==='assistant'&&last.id===v.done)trainingVoiceListen({keep:true});else v.phase='thinking';
 trainingVoiceTick();
}
// Pressed while the examiner speaks: it is the student's turn.
function trainingVoiceBreakIn(){
 const v=trainingVoice;if(v.phase!=='speaking')return;
 trainingVoiceHush();v.skip=v.reply;v.phase='thinking';trainingVoiceTick();
}
function trainingVoiceRetry(){const v=trainingVoice;v.error='';v.reply='';v.skip='';v.said=0;v.sentences=[];v.phase='thinking';trainingRetry();trainingVoicePaint()}
// Over: what stands unsent goes along, and the feedback is written in the conversation, where it can be read in peace.
async function trainingVoiceFinish(){
 const v=trainingVoice,active=trainingState.active,unsent=trainingVoiceText(),turns=trainingVoiceTurns(active)+(v.sending?1:0);
 if(!v.open)return;
 trainingVoiceHush();trainingVoiceDeaf();
 const live=v.live?.turns?v.live:null;live?.turns.clear(); // What was being said goes along with the request below.
 if(!turns&&!unsent&&!live?.pending.length){trainingVoiceClose();return}
 trainingVoiceForget();trainingVoiceClose();const unsaved=live?await trainingLiveUnsaved(live):null;
 if(active.busy)await trainingCancel();
 if(trainingState.active?.id!==active.id)return;
 const request=[unsaved?.(),unsent,TRAINING_VOICE_END].filter(Boolean).join('\n\n');
 if(trainingState.active.busy||!trainingOnline()){trainingVoiceDraft(request);toast('Eksaminator er stadig i gang. Bed om feedback i samtalen om lidt.');return}
 await trainingSend(request);
 // Not taken (the conversation's model is no longer on the connection, say): it stands in the field, ready to send.
 if(trainingState.active?.id===active.id&&!trainingState.active.busy&&!trainingVoiceProblem()&&!(trainingState.active.messages||[]).some(message=>message.role==='user'&&message.content===request))trainingVoiceDraft(request);
}
function trainingVoiceDraft(text,session=trainingState.active){
 if(!text||!session)return;
 // After what is written there already.
 const written=typeof trainingCurrentDraft==='function'?trainingCurrentDraft(session).trim():'';trainingSetDraft([written,text].filter(Boolean).join('\n\n'),session);
 if(session===trainingState.active){trainingHydrateComposer();trainingPaintControls()}
}

// Where it has come to, looked at eight times a second: the reply is read aloud sentence by sentence as it comes, then
// the Mac listens, then the answer goes.
function trainingVoiceTick(){
 const v=trainingVoice,active=trainingState.active,root=trainingState.root;if(!v.open)return;
 if(page!=='training'||!root?.isConnected||trainingState.view!=='chat'||!active||active.mode!=='oral'||v.id&&active.id!==v.id){trainingVoiceClose();return}
 if(!v.id&&active.id)v.id=active.id;
 if(v.live&&v.live.state!=='off'){trainingLiveTick(active);trainingVoicePaint();return}
 if(v.phase!=='paused'){
  const last=trainingVoiceLast(active),whole=!active.busy&&last?.role==='assistant'&&!last.incomplete,reply=active.busy?active.stream:whole?last:null;
  if(v.phase==='listening'){
   if(v.auto&&trainingVoiceTurns(active)>0&&v.heard.length&&!v.partial&&Date.now()-v.lastHeard>TRAINING_VOICE_PAUSE)trainingVoiceSend();
  }else if(reply?.id&&reply.id!==v.done&&!v.sending){
   if(reply.id!==v.reply){trainingVoiceHush();v.reply=reply.id;v.said=0}
   v.sentences=trainingVoiceSentences(reply.content,whole);
   // A voice that never says it has ended (a sound device taken away) does not hold the exam up.
   if(v.utter&&Date.now()-v.utterStarted>5000+v.utter.text.length*170){trainingVoiceHush();v.said++}
   if(v.skip===reply.id){v.said=v.sentences.length}
   if(!v.utter&&v.said<v.sentences.length)trainingVoiceSay(v.sentences[v.said]);
   else if(!v.utter&&whole){
    // A moment after the last word, so its echo is not heard as the student's.
    if(!v.listenAt)v.listenAt=Date.now()+(v.skip===reply.id?0:300);
    if(Date.now()>=v.listenAt){v.listenAt=0;v.done=reply.id;trainingVoiceListen()}
   }else if(!v.utter)v.phase='thinking';
  }
 }
 trainingVoicePaint();
}

function trainingVoiceShellHtml(){
 const icon=trainingHubIcon;
 return `<header class="tv-head"><time class="tv-time" data-tv-time>0.00</time><button type="button" class="tv-quiet" data-voice-write>${icon('pencil')}<span>Skriv i stedet</span></button><button type="button" class="tv-end" data-voice-finish>Afslut og få feedback</button></header>
 <div class="tv-scroll" data-tv-scroll tabindex="0" aria-label="Samtalen"><div class="tv-column"><div data-tv-past></div><div data-tv-now></div></div></div>
 <footer class="tv-dock"><p class="tv-status" data-tv-status role="status"></p><p class="tv-note">Du taler med ChatGPT. Lyden sendes til OpenAI.</p><p class="tv-error" data-tv-error role="alert" hidden></p>
 <div class="tv-buttons"><button type="button" class="tv-side" data-voice-pause></button><button type="button" class="tv-orb" data-voice-orb>${icon('oral')}<i aria-hidden="true"></i></button><button type="button" class="tv-side" data-voice-auto title="Send svaret af sig selv, når du holder en pause"></button></div></footer>`;
}
function trainingVoiceTurnHtml(who,html,kind=''){return `<article class="tv-turn is-${who}${kind}"><h3>${who==='you'?'Dig':'Eksaminator'}</h3><p>${html}</p></article>`}
// The reply being read: what has been said stands in full ink, the word being said is marked, the rest waits.
function trainingVoiceReplyHtml(){
 const v=trainingVoice;
 return v.sentences.map((text,index)=>{
  if(index<v.said)return `<span class="tv-said">${esc(text)}</span>`;
  if(index>v.said||!v.utter)return `<span>${esc(text)}</span>`;
  if(v.word===null)return `<span class="tv-said">${esc(text)}</span>`;
  const end=v.word+(text.slice(v.word).match(/^\S+/)?.[0].length||0);
  return `<span><span class="tv-said">${esc(text.slice(0,v.word))}<mark>${esc(text.slice(v.word,end))}</mark></span>${esc(text.slice(end))}</span>`;
 }).join(' ');
}
function trainingVoiceStatus(problem){
 const v=trainingVoice;
 if(problem)return 'Gik i stå';
 if(v.live&&v.live.state!=='off')return trainingLiveStatus();
 if(v.phase==='paused')return v.blocked?'Macen kan ikke lytte':'På pause';
 if(v.phase==='speaking')return 'Eksaminator taler';
 if(v.phase==='listening'){
  if(!trainingVoiceText())return trainingVoiceTurns()?'Din tur':'Din tur. Hold dit oplæg';
  if(!trainingVoiceTurns())return 'Lytter. Tryk, når dit oplæg er færdigt';
  return v.auto?'Lytter. Hold en pause, når du er færdig':'Lytter. Tryk, når du er færdig';
 }
 return trainingVoiceTurns()||v.sending?'Eksaminator tænker':'Eksaminator finder et emne';
}
function trainingVoicePaint(){
 const v=trainingVoice,active=trainingState.active,root=trainingState.root,stage=root?.querySelector('#trainingStage');if(!v.open||!stage||!active)return;
 let box=root.querySelector('#trainingVoice');
 if(!box){box=document.createElement('section');box.id='trainingVoice';box.className='tv';box.setAttribute('aria-label','Mundtlig eksamen');box.innerHTML=trainingVoiceShellHtml();stage.append(box);root.classList.add('is-voice');trainingPaintSessionBar();box.querySelector('[data-voice-orb]')?.focus({preventScroll:true})}
 const find=name=>box.querySelector(name),set=(node,html)=>{if(node._html!==html){node.innerHTML=html;node._html=html;return true}return false};
 const problem=trainingVoiceProblem(active),phase=problem?'stuck':v.phase;if(box.dataset.phase!==phase)box.dataset.phase=phase;
 const seconds=Math.max(0,Math.floor((Date.now()-v.began)/1000)),clock=Math.floor(seconds/60)+'.'+String(seconds%60).padStart(2,'0'),time=find('[data-tv-time]');if(time.textContent!==clock)time.textContent=clock;
 // The reply being read stands under the others until it has been read; then it is one of them.
 const reading=v.reply&&v.reply!==v.done&&v.sentences.length>0,messages=(active.messages||[]).filter(message=>!message.page_line&&!(reading&&message.id===v.reply)&&String(message.content||'').trim());
 const sent=v.sending&&!messages.some(message=>message.role==='user'&&message.content===v.sending)?v.sending:'';
 const past=messages.map(message=>trainingVoiceTurnHtml(message.role==='user'?'you':'examiner',esc(message.role==='user'?message.content:trainingVoicePlain(message.content)))).join('')+(sent?trainingVoiceTurnHtml('you',esc(sent)):'');
 const live=v.live&&v.live.state!=='off'?v.live:null,mine=trainingVoiceText(),now=live?trainingLiveHtml():reading?trainingVoiceTurnHtml('examiner',trainingVoiceReplyHtml(),' is-now'):mine?trainingVoiceTurnHtml('you',`${esc(v.heard.join(' '))}${v.partial?` <span class="tv-partial">${esc(v.partial)}</span>`:''}`,' is-now'):'';
 const scroll=find('[data-tv-scroll]'),near=scroll.scrollHeight-scroll.scrollTop-scroll.clientHeight<120;
 let changed=[set(find('[data-tv-past]'),past),set(find('[data-tv-now]'),now)].some(Boolean);
 const status=find('[data-tv-status]'),words=trainingVoiceStatus(problem);if(status.textContent!==words)status.textContent=words;
 const error=find('[data-tv-error]'),html=problem?`${esc(problem)} <button type="button" data-voice-retry>Prøv igen</button>`:v.error?esc(v.error)+(v.blocked?' <button type="button" data-voice-write>Skriv i stedet</button>':''):'';
 error.hidden=!html;if(set(error,html))changed=true;
 // Last, when the foot has its height: the newest line stays in view over it.
 if(changed&&near)scroll.scrollTop=scroll.scrollHeight;
 const mode=live?'on':'off';if(box.dataset.live!==mode)box.dataset.live=mode;
 const orb=find('[data-voice-orb]'),label=live?phase==='paused'?live.state==='broken'?'Fortsæt samtalen':'Slå mikrofonen til':live.state==='on'?'Slå mikrofonen fra':'Vent':phase==='speaking'?'Afbryd, og svar nu':phase==='listening'?'Færdig':phase==='paused'?'Fortsæt':'Vent';
 if(orb.getAttribute('aria-label')!==label){orb.setAttribute('aria-label',label);orb.title=label+(live||phase==='speaking'||phase==='listening'?' (mellemrum)':'')}
 const idle=live?live.state!=='on'&&live.state!=='broken':phase==='thinking'||phase==='stuck'||phase==='listening'&&!mine;if(orb.getAttribute('aria-disabled')!==String(idle))orb.setAttribute('aria-disabled',String(idle));
 orb.classList.toggle('is-hearing',phase==='listening'&&(live?!!mine:!!v.partial));
 const pause=find('[data-voice-pause]');set(pause,v.phase==='paused'?'Fortsæt':'Pause');pause.disabled=phase==='stuck';
 const auto=find('[data-voice-auto]');set(auto,v.auto?'Auto-send til':'Auto-send fra');auto.setAttribute('aria-pressed',String(v.auto));
}
function trainingVoiceOrb(){
 const v=trainingVoice;
 if(v.live&&v.live.state!=='off')trainingLiveToggle();
 else if(v.phase==='speaking')trainingVoiceBreakIn();else if(v.phase==='listening')trainingVoiceSend();else if(v.phase==='paused')trainingVoiceOn();
}
if(typeof document!=='undefined'&&document.addEventListener){
 document.addEventListener('click',event=>{
  const on=name=>event.target?.closest?.('[data-voice-'+name+']');
  if(on('open')){trainingVoiceResume();return}
  if(!trainingVoice.open)return;
  if(on('orb'))trainingVoiceOrb();
  else if(on('pause')){if(trainingVoice.phase==='paused')trainingVoiceOn();else trainingVoicePause()}
  else if(on('auto')){trainingVoice.auto=!trainingVoice.auto;trainingStore('voice-auto',trainingVoice.auto);trainingVoice.lastHeard=Date.now();trainingVoicePaint()}
  else if(on('write')){const text=trainingVoiceText();trainingVoice.live?.turns?.clear();trainingVoiceForget();trainingVoiceClose();trainingVoiceDraft(text);trainingFocusComposer()}
  else if(on('retry'))trainingVoiceRetry();
  else if(on('finish'))trainingVoiceFinish();
 });
 document.addEventListener('keydown',event=>{
  if(!trainingVoice.open||event.key!==' '||event.repeat||event.metaKey||event.ctrlKey||event.altKey||document.querySelector('dialog[open]'))return;
  // Space on another button presses that button; everywhere else it is the big one.
  const target=event.target;if(target?.closest?.('input,textarea,select,[contenteditable="true"]')||target?.closest?.('button')&&!target.closest('[data-voice-orb]'))return;
  event.preventDefault();trainingVoiceOrb();
 });
 if(typeof window!=='undefined')window.addEventListener?.('pagehide',()=>{if(trainingVoice.open)trainingVoiceKeep();trainingVoiceHush();trainingVoiceDeaf()});
}
