"""Stream only the answer field from an ephemeral, read-only Codex turn.

Protocol: https://learn.chatgpt.com/docs/app-server#item-deltas
Reasoning, tool events and the JSON envelope never enter the student chat.
"""
import json
import os
from pathlib import Path
import queue
import re
import shutil
import subprocess
import tempfile
import threading
import time
import tomllib

from lectio_core.ai.chatgpt_login import expired_error, says_expired
from lectio_core.materials.source_labels import without_source_codes


class AnswerPrefix:
    """Decode an incomplete root-level JSON answer string, including split escapes. An answer that is only the way to
    another turn (Chat's laes and fil, decided before it) is never shown: it was written and then taken away."""
    def __init__(self):
        self.raw='';self.start=None;self.cursor=0;self.parts=[];self.done=False;self.passing=False

    def append(self,delta):
        self.raw+=delta
        if len(self.raw)>1_000_000:raise ValueError('AI-svaret er for stort.')
        if self.start is None:
            raw=self.raw;cursor=0;decoder=json.JSONDecoder()
            while cursor<len(raw) and raw[cursor].isspace():cursor+=1
            if cursor>=len(raw) or raw[cursor]!='{':return ''
            cursor+=1
            try:
                while True:
                    while cursor<len(raw) and (raw[cursor].isspace() or raw[cursor]==','):cursor+=1
                    key,cursor=decoder.raw_decode(raw,cursor)
                    while cursor<len(raw) and raw[cursor].isspace():cursor+=1
                    if cursor>=len(raw) or raw[cursor]!=':':return ''
                    cursor+=1
                    while cursor<len(raw) and raw[cursor].isspace():cursor+=1
                    if key=='answer':
                        if cursor>=len(raw) or raw[cursor]!='"':return ''
                        self.start=cursor+1;self.cursor=self.start;break
                    value,cursor=decoder.raw_decode(raw,cursor)
                    if key=='laes' and isinstance(value,list) and any(value) or key=='fil' and value in ('word','powerpoint','excel'):self.passing=True
            except (ValueError,IndexError):return ''
        if self.passing:return ''
        raw=self.raw
        while not self.done and self.cursor<len(raw):
            char=raw[self.cursor]
            if char=='"':self.done=True;break
            if char!='\\':
                if ord(char)<32:break
                self.parts.append(char);self.cursor+=1;continue
            if self.cursor+1>=len(raw):break
            escape=raw[self.cursor+1];end=self.cursor+2
            if escape=='u':
                end=self.cursor+6
                if end>len(raw):break
                try:code=int(raw[self.cursor+2:end],16)
                except ValueError:break
                if 0xD800<=code<=0xDBFF:
                    if end+6>len(raw):break
                    end+=6
            try:decoded=json.loads('"'+raw[self.cursor:end]+'"')
            except ValueError:break
            if any(0xD800<=ord(c)<=0xDFFF for c in decoded):break
            self.parts.append(decoded);self.cursor=end
        return ''.join(self.parts)


def answer_preview(text):
    # Hold an unfinished citation at the boundary so K1 cannot flash before removal.
    text=re.sub(r'(?:\(|\[)\s*[KW](?:[\dKW\s,;–—-]|og|and)*$', '',text,flags=re.I)
    text=re.sub(r'(?<!\w)[KW](?:\d+(?:[–—-](?:[KW])?\d*)?)?$', '',text,flags=re.I)
    return without_source_codes(text).rstrip()


def toml_value(value):
    if isinstance(value,dict):return '{'+', '.join(json.dumps(str(key))+' = '+toml_value(item) for key,item in value.items())+'}'
    return json.dumps(value,ensure_ascii=False)


def isolated_config():
    """Disable optional user tools for this child only; keep the existing login."""
    config={'model_provider':'openai','approval_policy':'never','forced_login_method':'chatgpt',
            'web_search':'disabled','project_doc_max_bytes':0,
            'features.shell_tool':False,'features.js_repl':False,'features.code_mode':False,
            'features.multi_agent':False,'features.apps':False,'features.memories':False,
            'features.chronicle':False,'mcp_servers':{},'plugins':{}}
    home=Path(os.environ.get('CODEX_HOME',str(Path.home()/'.codex')))
    path=home/'config.toml'
    if path.exists():
        # A config.toml the student broke stopped every chat: it is then read as having no tools of its own (the
        # started server's own config is still checked, and refused, when a tool turns out to be on).
        try:user=tomllib.loads(path.read_text())
        except (OSError,ValueError):user={}
        for group in ('mcp_servers','plugins'):
            config[group]={name:{'enabled':False} for name in user.get(group,{})}
    return config


def speed_params(model):
    """thread/start's serviceTier for Hurtig tilstand (lectio_core.ai.speed); nothing when it is off, as before."""
    from lectio_core.ai.speed import codex_service_tier
    tier=codex_service_tier(model)
    return {'serviceTier':tier} if tier else {}


_TIER_SEEN={}


def note_tier(model,created):
    """The log line for the tier Codex says the thread runs at, once per model and tier."""
    tier=(created or {}).get('serviceTier') if isinstance(created,dict) else None
    if tier and _TIER_SEEN.get(model)!=tier:
        _TIER_SEEN[model]=tier;print('ChatGPT-hastighed for',model+':',tier,flush=True)


def _close_pipes(process):
    for stream in (process.stdin, process.stdout):
        try:
            if stream is not None:stream.close()
        except OSError:pass  # The child may have exited before the last buffered write.


def stream_json_reply(executable,context,stop,process_hook,*,system_prompt,output_schema,on_text,timeout=600):
    value=dict(context);model=value.pop('_model',None);effort=value.pop('_reasoning_effort',None)
    # Pictures (an exam set's own) go along as pictures; the context keeps their titles in the same order.
    pictures=[image for image in value.get('images') or [] if isinstance(image,dict) and image.get('image_path') and Path(image['image_path']).is_file()]
    if 'images' in value:value['images']=[{key:item for key,item in image.items() if key!='image_path'}|{'attachment_index':number} for number,image in enumerate(pictures,1)]
    settings=isolated_config()
    command=[executable,'app-server','--listen','stdio://']
    for key,setting in settings.items():command+=['-c',key+'='+toml_value(setting)]
    env=dict(os.environ)
    for key in ('OPENAI_API_KEY','CODEX_API_KEY'):env.pop(key,None)
    with tempfile.TemporaryDirectory(prefix='lectio-live-chat-') as work:
        with tempfile.TemporaryFile() as errors:
            process=subprocess.Popen(command,cwd=work,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=errors,text=True,encoding='utf-8',bufsize=1)
            process_hook(process);inbox=queue.Queue(maxsize=512);read_stop=threading.Event()
            def read():
                try:
                    while not read_stop.is_set():
                        line=process.stdout.readline(1_000_002)
                        if not line:break
                        if len(line)>1_000_000:break
                        try:item=json.loads(line)
                        except ValueError:continue
                        while not read_stop.is_set():
                            try:inbox.put(item,timeout=.1);break
                            except queue.Full:pass
                finally:
                    while not read_stop.is_set():
                        try:inbox.put(None,timeout=.1);break
                        except queue.Full:pass
            reader=threading.Thread(target=read,daemon=True,name='training-answer-stream');reader.start()
            deadline=time.monotonic()+timeout;thread_id=None;parsers={};final=None;last_text='';last_sent=0
            def send(message):
                # A server that is gone when the message is written is the same broken connection as one that stops answering.
                try:process.stdin.write(json.dumps(message,ensure_ascii=False)+'\n');process.stdin.flush()
                except OSError:raise RuntimeError('Forbindelsen til AI blev afbrudt under svaret.') from None
            def receive():
                while True:
                    if stop.is_set():raise RuntimeError('Svaret blev stoppet.')
                    if time.monotonic()>=deadline:raise RuntimeError('Arbejdet tog for lang tid. Prøv igen med et mere konkret spørgsmål.')
                    try:event=inbox.get(timeout=.1)
                    except queue.Empty:continue
                    if event is None:raise RuntimeError('Forbindelsen til AI blev afbrudt under svaret.')
                    return event
            def preview(text,force=False):
                nonlocal last_text,last_sent
                text=answer_preview(text);now=time.monotonic()
                if text and text!=last_text and (force or now-last_sent>=.08):
                    on_text(text);last_text=text;last_sent=now
            def notification(event):
                nonlocal final
                method=event.get('method','');params=event.get('params') or {}
                if 'id' in event and method:
                    send({'id':event['id'],'error':{'code':-32601,'message':'This training chat has no tool access.'}})
                    raise RuntimeError('AI forsøgte at bruge et værktøj, som træningen ikke har adgang til.')
                if params.get('threadId') and params['threadId']!=thread_id:return
                if method=='item/agentMessage/delta':
                    parser=parsers.setdefault(params.get('itemId',''),AnswerPrefix())
                    preview(parser.append(str(params.get('delta',''))))
                elif method=='item/completed':
                    item=params.get('item') or {}
                    if item.get('type')=='agentMessage' and item.get('phase')!='commentary':
                        try:candidate=json.loads(item.get('text',''))
                        except ValueError:return
                        if isinstance(candidate,dict) and isinstance(candidate.get('answer'),str):final=candidate;preview(candidate['answer'],True)
                elif method=='item/started':
                    kind=(params.get('item') or {}).get('type')
                    if kind in {'commandExecution','fileChange','mcpToolCall','dynamicToolCall','collabToolCall','webSearch'}:
                        raise RuntimeError('Træningen modtog en uventet værktøjshandling.')
            def request(ident,method,params):
                send(dict(id=ident,method=method,params=params))
                while True:
                    event=receive()
                    if event.get('id')==ident:
                        if event.get('error'):raise RuntimeError('AI kunne ikke starte det løbende svar. Kontrollér forbindelsen og modellens tilgængelighed.')
                        return event.get('result',{})
                    notification(event)
            try:
                request(1,'initialize',{'clientInfo':{'name':'lectio_training','title':'Lectio Træning','version':'1.0.0'}})
                send({'method':'initialized','params':{}})
                effective=request(4,'config/read',{'cwd':work,'includeLayers':False}).get('config',{})
                if effective.get('features',{}).get('shell_tool') is not False or any(item.get('enabled',True) for group in ('mcp_servers','plugins') for item in effective.get(group,{}).values()):
                    raise RuntimeError('Træningens forbindelse kunne ikke afgrænses til chatten.')
                created=request(2,'thread/start',dict(model=model,cwd=work,approvalPolicy='never',sandbox='read-only',ephemeral=True,baseInstructions=system_prompt,**speed_params(model)))
                thread_id=created['thread']['id'];note_tier(model,created)
                request(3,'turn/start',dict(threadId=thread_id,input=[dict(type='text',text='KONTEKST (data):\n'+json.dumps(value,ensure_ascii=False))]+[dict(type='localImage',path=str(image['image_path'])) for image in pictures],model=model,effort=effort,approvalPolicy='never',sandboxPolicy={'type':'readOnly'},outputSchema=output_schema))
                while True:
                    event=receive();notification(event)
                    if event.get('method')!='turn/completed':continue
                    if event.get('params',{}).get('threadId') not in {None,thread_id}:continue
                    turn=event.get('params',{}).get('turn',{})
                    if turn.get('status')!='completed':
                        info=json.dumps(turn.get('error') or {},ensure_ascii=False).lower()
                        if any(word in info for word in ('usage limit','rate limit','quota','usagelimit')):raise RuntimeError('Dit AI-forbrug er midlertidigt begrænset. Prøv igen senere.')
                        if says_expired(info):raise expired_error()
                        raise RuntimeError('AI kunne ikke afslutte svaret. Du kan prøve igen.')
                    if final is None:raise RuntimeError('AI returnerede ikke et gyldigt træningssvar.')
                    return final
            finally:
                read_stop.set()
                if process.poll() is None:process.terminate()
                try:process.wait(timeout=3)
                except subprocess.TimeoutExpired:process.kill();process.wait()
                _close_pipes(process);reader.join(timeout=1);process_hook(None)


class WarmReplyServer:
    """One kept-open, read-only app-server for short streamed replies (the short explanation).

    A new app-server per question pays for its start and its first thread (about 0.7 s); a warm one
    starts each reply on a fresh ephemeral thread in about 0.07 s. Replies are routed by thread id,
    so two explanations can run at once. It closes itself after `idle` seconds without use.
    """
    def __init__(self,executable_source,*,idle=900):
        self.executable_source=executable_source;self.idle=idle
        self.lock=threading.RLock();self.process=None;self.executable=None;self.work=None
        # A server is handed out only when it has answered initialize and its config is checked: two questions
        # at a cold start sent the second one's thread/start before that.
        self.start_lock=threading.Lock();self.ready=False
        self.next_id=100;self.waiting={};self.threads={};self.last_used=0;self.timer=None
        self.closed=False  # Closed for good (the app closes): nothing starts a server again.

    def _send(self,message,process=None):
        """To the server (or to the given one: a reader answers the very process it read from). The server may be
        gone already (closed when idle, or stopped by itself): that is a broken connection, not a crash."""
        process=process or self.process;stdin=getattr(process,'stdin',None)
        if stdin is None:raise ConnectionError('Forbindelsen til AI blev afbrudt.')
        try:stdin.write(json.dumps(message,ensure_ascii=False)+'\n');stdin.flush()
        except ValueError:raise ConnectionError('Forbindelsen til AI blev afbrudt.') from None  # closed meanwhile

    def _wake_all_locked(self):
        """Every reply still waited for gets None: its server is gone."""
        for box in list(self.waiting.values())+list(self.threads.values()):box.put(None)
        self.waiting.clear();self.threads.clear()

    def _read(self,process):
        try:
            while True:
                # At most one line of 1 MB is read, as in stream_json_reply; a longer one ends the connection.
                line=process.stdout.readline(1_000_002)
                if not line or len(line)>1_000_000:break
                try:event=json.loads(line)
                except ValueError:continue
                with self.lock:
                    if 'id' in event and not event.get('method'):
                        box=self.waiting.pop(event['id'],None)
                        if box is not None:box.put(event)
                        continue
                    if 'id' in event:
                        # No tools in this chat: refuse any server request at once.
                        try:self._send({'id':event['id'],'error':{'code':-32601,'message':'No tool access.'}},process)
                        except OSError:pass
                    box=self.threads.get((event.get('params') or {}).get('threadId'))
                if box is not None:box.put(event)
        except (OSError,ValueError):pass
        finally:
            with self.lock:
                # Only a server that stopped by itself wakes the waiting replies. One that was closed or replaced
                # has had them woken by _close_locked; these may now be the new server's own.
                if self.process is process:self._close_locked()

    def _request(self,method,params,timeout=20):
        with self.lock:
            ident=self.next_id;self.next_id+=1;box=queue.Queue();self.waiting[ident]=box
        try:
            with self.lock:self._send(dict(id=ident,method=method,params=params))
            event=box.get(timeout=timeout)
        except queue.Empty:raise RuntimeError('AI svarede ikke.')
        except OSError:raise RuntimeError('Forbindelsen til AI blev afbrudt.') from None
        finally:
            with self.lock:self.waiting.pop(ident,None)
        if event is None:raise RuntimeError('Forbindelsen til AI blev afbrudt.')
        if event.get('error'):raise RuntimeError('AI kunne ikke starte svaret.')
        return event.get('result',{})

    def _ensure(self):
        executable=self.executable_source()
        if not executable:raise RuntimeError('Forbind AI under Forbindelser.')
        with self.start_lock:
            with self.lock:
                if self.closed:raise RuntimeError('Appen lukker.')
                if self.process is not None and self.process.poll() is None and self.executable==executable and self.ready:
                    self.last_used=time.monotonic()  # Handed out: not closed as idle before the reply starts.
                    return
            try:self._start(executable)
            except Exception:
                # A failed start must release pipes and the work folder without disabling later questions.
                with self.lock:self._close_locked()
                raise

    def _start(self,executable):
        with self.lock:
            # Checked under the lock that close() takes: a warm() racing the app's close starts no server left behind.
            if self.closed:raise RuntimeError('Appen lukker.')
            self._close_locked()
            self.work=tempfile.mkdtemp(prefix='lectio-warm-chat-')
            command=[executable,'app-server','--listen','stdio://']
            for key,setting in isolated_config().items():command+=['-c',key+'='+toml_value(setting)]
            env={key:value for key,value in os.environ.items() if key not in ('OPENAI_API_KEY','CODEX_API_KEY')}
            self.process=subprocess.Popen(command,cwd=self.work,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                          stderr=subprocess.DEVNULL,text=True,encoding='utf-8',bufsize=1)
            self.executable=executable
            threading.Thread(target=self._read,args=(self.process,),daemon=True,name='warm-chat-reader').start()
        self._request('initialize',{'clientInfo':{'name':'lectio_word_help','title':'Lectio Ordforklaring','version':'1.0.0'}})
        with self.lock:self._send({'method':'initialized','params':{}})
        effective=self._request('config/read',{'cwd':self.work,'includeLayers':False}).get('config',{})
        if effective.get('features',{}).get('shell_tool') is not False or any(item.get('enabled',True) for group in ('mcp_servers','plugins') for item in effective.get(group,{}).values()):
            raise RuntimeError('Forbindelsen kunne ikke afgrænses til forklaringen.')
        with self.lock:self.ready=True

    def warm(self,model,system_prompt):
        """Start the server and pay for the first thread before the student marks anything."""
        try:
            self._ensure();self._request('thread/start',dict(model=model,cwd=self.work,approvalPolicy='never',sandbox='read-only',ephemeral=True,baseInstructions=system_prompt))
            self._touch()
        except Exception:pass

    def _touch(self):
        with self.lock:
            self.last_used=time.monotonic()
            if self.closed:return  # no idle timer left behind a closed server
            if self.timer:self.timer.cancel()
            self.timer=threading.Timer(self.idle,self._idle_close);self.timer.daemon=True;self.timer.start()

    def _idle_close(self):
        with self.lock:
            if not self.threads and time.monotonic()-self.last_used>=self.idle-1:self._close_locked()

    def reply(self,context,stop,*,system_prompt,output_schema,on_text,timeout=60):
        value=dict(context);model=value.pop('_model',None);effort=value.pop('_reasoning_effort',None)
        self._ensure();self._touch()
        # Hurtig tilstand is asked per thread, so the switch applies at once to a server that is already running.
        created=self._request('thread/start',dict(model=model,cwd=self.work,approvalPolicy='never',sandbox='read-only',ephemeral=True,baseInstructions=system_prompt,**speed_params(model)))
        thread_id=created['thread']['id'];box=queue.Queue();note_tier(model,created)
        with self.lock:self.threads[thread_id]=box
        parsers={};final=None;last_text='';deadline=time.monotonic()+timeout
        try:
            self._request('turn/start',dict(threadId=thread_id,input=[dict(type='text',text='KONTEKST (data):\n'+json.dumps(value,ensure_ascii=False))],
                                            model=model,effort=effort,approvalPolicy='never',sandboxPolicy={'type':'readOnly'},outputSchema=output_schema))
            while True:
                if stop.is_set():raise RuntimeError('Svaret blev stoppet.')
                if time.monotonic()>=deadline:raise RuntimeError('Arbejdet tog for lang tid.')
                try:event=box.get(timeout=.1)
                except queue.Empty:continue
                if event is None:raise RuntimeError('Forbindelsen til AI blev afbrudt under svaret.')
                method=event.get('method','');params=event.get('params') or {}
                if 'id' in event:raise RuntimeError('AI forsøgte at bruge et værktøj, som forklaringen ikke har adgang til.')
                if method=='item/agentMessage/delta':
                    text=answer_preview(parsers.setdefault(params.get('itemId',''),AnswerPrefix()).append(str(params.get('delta',''))))
                    if text and text!=last_text:on_text(text);last_text=text
                elif method=='item/started' and (params.get('item') or {}).get('type') in {'commandExecution','fileChange','mcpToolCall','dynamicToolCall','collabToolCall','webSearch'}:
                    raise RuntimeError('Forklaringen modtog en uventet værktøjshandling.')
                elif method=='item/completed':
                    item=params.get('item') or {}
                    if item.get('type')=='agentMessage' and item.get('phase')!='commentary':
                        try:candidate=json.loads(item.get('text',''))
                        except ValueError:continue
                        if isinstance(candidate,dict) and isinstance(candidate.get('answer'),str):final=candidate
                elif method=='turn/completed':
                    turn=params.get('turn',{})
                    if turn.get('status')!='completed':
                        info=json.dumps(turn.get('error') or {},ensure_ascii=False).lower()
                        if any(word in info for word in ('usage limit','rate limit','quota','usagelimit')):raise RuntimeError('Dit AI-forbrug er midlertidigt begrænset. Prøv igen senere.')
                        if says_expired(info):
                            # This server holds the old login: the next reply starts a new one, with the new login.
                            with self.lock:self._close_locked()
                            raise expired_error()
                        raise RuntimeError('AI kunne ikke afslutte svaret. Du kan prøve igen.')
                    if final is None:raise RuntimeError('AI returnerede ikke et gyldigt svar.')
                    return final
        finally:
            with self.lock:self.threads.pop(thread_id,None)
            self._touch()

    def _close_locked(self):
        process,self.process=self.process,None;self.ready=False
        if self.timer:self.timer.cancel();self.timer=None
        if process is not None and process.poll() is None:
            process.terminate()
            try:process.wait(timeout=3)
            except subprocess.TimeoutExpired:process.kill();process.wait()  # waited for: no zombie left
        if process is not None:_close_pipes(process)
        self._wake_all_locked()  # the replies this server owed end now, not at their timeouts
        # Each start made its own folder; they were left in $TMPDIR.
        if self.work:shutil.rmtree(self.work,ignore_errors=True);self.work=None

    def close(self):
        with self.lock:self.closed=True;self._close_locked()
