"""Picker-visible models: Codex models via the ChatGPT login, plus Claude Code's models when installed
and the Gemini models of the Google account Antigravity is signed in with."""
import copy
import json
import os
from pathlib import Path
import queue
import subprocess
import threading
import time

DEFAULT_MODEL = 'gpt-6.1-sol'
DEFAULT_REASONING_EFFORT = 'medium'
REASONING_EFFORTS = {'none','minimal','low','medium','high','xhigh','max','ultra'}


_DEFAULTS_SOURCE=None


def use_model_defaults(source):
    """Register where the user's global default (AI-indstillinger) is read; source() -> {model, reasoning_effort}."""
    global _DEFAULTS_SOURCE
    _DEFAULTS_SOURCE=source


def model_defaults():
    """The user's chosen default model and effort (Codex or Claude), else the built-in default."""
    try:value=_DEFAULTS_SOURCE() if _DEFAULTS_SOURCE else None
    except Exception:value=None
    if isinstance(value,dict) and isinstance(value.get('model'),str) and value['model']:
        return value['model'],value.get('reasoning_effort') or DEFAULT_REASONING_EFFORT
    return DEFAULT_MODEL,DEFAULT_REASONING_EFFORT


def valid_model_defaults(value):
    return (isinstance(value,dict) and isinstance(value.get('model'),str)
            and 1<=len(value['model'])<=150 and 'reasoning_effort' in value
            and (value.get('reasoning_effort') is None or isinstance(value['reasoning_effort'],str) and value['reasoning_effort'] in REASONING_EFFORTS))


def discover_models(executable, directory, timeout=25):
    if not executable:raise ValueError('Forbind AI under Forbindelser for at hente modeller.')
    env=dict(os.environ)
    for name in ('OPENAI_API_KEY','CODEX_API_KEY'):env.pop(name,None)
    command=[executable,'app-server','--listen','stdio://',
             '-c','model_provider="openai"','-c','forced_login_method="chatgpt"']
    # Whatever goes wrong here is a ValueError: the list is then made of the other connections' models (_load).
    failed='Modellerne kunne ikke hentes. Kontrollér AI-forbindelsen, og prøv igen.'
    try:process=subprocess.Popen(command,cwd=directory,env=env,stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
    except OSError as exc:raise ValueError(failed) from exc
    inbox=queue.Queue();deadline=time.monotonic()+timeout
    def read():
        try:
            # A line is read at most 2 MB at a time, not whole before its length is known.
            for line in iter(lambda:process.stdout.readline(2_000_002),''):
                if len(line)>2_000_000:break
                try:inbox.put(json.loads(line))
                except ValueError:continue
        finally:inbox.put(None)
    reader=threading.Thread(target=read,daemon=True,name='chat-model-catalog');reader.start()
    def send(value):process.stdin.write(json.dumps(value)+'\n');process.stdin.flush()
    def request(ident,method,params):
        send({'id':ident,'method':method,'params':params})
        while True:
            remaining=deadline-time.monotonic()
            if remaining<=0:raise TimeoutError()
            value=inbox.get(timeout=remaining)
            if value is None:raise RuntimeError()
            if value.get('id')!=ident:continue
            if value.get('error'):raise RuntimeError()
            return value.get('result',{})
    try:
        request(1,'initialize',{'clientInfo':{'name':'lectio_module_chat','title':'Lectio','version':'1.0.0'}})
        send({'method':'initialized','params':{}})
        models=[];cursor=None
        for page in range(10):
            result=request(page+2,'model/list',dict(limit=100,includeHidden=False,**({'cursor':cursor} if cursor else {})))
            if not isinstance(result.get('data'),list):raise RuntimeError()
            models.extend(result['data']);cursor=result.get('nextCursor')
            if not cursor:return models
        raise RuntimeError()
    except (OSError,ValueError,RuntimeError,queue.Empty,TimeoutError) as exc:
        raise ValueError(failed) from exc
    finally:
        if process.poll() is None:process.terminate()
        try:process.wait(timeout=2)
        except subprocess.TimeoutExpired:process.kill();process.wait()
        for stream in (process.stdin,process.stdout):
            try:stream.close()
            except OSError:pass  # It stopped before it had read the last message.
        reader.join(timeout=1)


def fast_entry(provider,ident,codex_description,claude_model):
    """Hurtig tilstand for this model, for the settings page: Codex' own tier text, Claude's paid fast mode, or None."""
    if provider=='codex':
        description=codex_description(ident)
        return dict(kind='codex',description=description) if description else None
    if provider=='claude' and claude_model(ident):return dict(kind='claude',description='')
    return None


class ChatModelCatalog:
    def __init__(self, executable, directory, loader=discover_models, ttl=600, claude=None, gemini=None):
        from lectio_core.ai.ai_providers import claude_executable,gemini_executable,gemini_models
        self.executable=executable;self.directory=Path(directory);self.loader=loader;self.ttl=ttl
        # Claude's models are offered whenever Claude Code is installed; its login is checked per task.
        self.claude=claude if claude is not None else (lambda:bool(claude_executable()))
        # Gemini's models come from the signed-in Google account itself (none when signed out).
        self.gemini=gemini if gemini is not None else (lambda:gemini_models(gemini_executable(),cwd=self.directory))
        self.lock=threading.Lock();self.cached=None;self.loaded_at=0;self.executable_path=None;self.loading=threading.Lock();self.renewing=False
        self.on_load=None  # Told about every list just read (model_news).
        self.answered={}  # The last list each program gave: one question that fails does not take its models away.

    def snapshot(self,force=False):
        """The models the connections offer. Asking the three programs takes seconds, so a list that has
        grown old is still answered at once and renewed in the background; only the first list, and a
        list asked for with force, is waited for."""
        executable=self.executable()
        with self.lock:
            if not force and self.cached is not None and self.executable_path==executable:
                if time.monotonic()-self.loaded_at>=self.ttl and not self.renewing:
                    self.renewing=True
                    threading.Thread(target=self._renew,args=(executable,),name='model-catalog',daemon=True).start()
                return copy.deepcopy(self.cached)
        with self.loading:  # One question to the programs at a time; the others take its answer.
            with self.lock:
                if not force and self.cached is not None and self.executable_path==executable and time.monotonic()-self.loaded_at<self.ttl:
                    return copy.deepcopy(self.cached)
            value=self._load(executable,force)
            with self.lock:
                self.cached=value;self.loaded_at=time.monotonic();self.executable_path=executable
            self._loaded(value)
            return copy.deepcopy(value)

    def _loaded(self,value):
        if self.on_load is None:return
        try:self.on_load(copy.deepcopy(value))
        except Exception as exc:print('Nyt om modellerne kunne ikke gemmes:',type(exc).__name__,flush=True)

    def _renew(self,executable):
        try:
            with self.loading:value=self._load(executable)
            # A list for another connection was stored while this renewal waited its turn: that one is newer.
            with self.lock:
                current=self.executable_path==executable
                if current:self.cached=value;self.loaded_at=time.monotonic()
            if current:self._loaded(value)
        except Exception:
            with self.lock:
                if self.executable_path==executable:self.loaded_at=time.monotonic()  # Keep the old list; ask again after the usual time.
        finally:
            with self.lock:self.renewing=False

    def _load(self,executable,force=False):
        from lectio_core.ai.ai_providers import claude_executable,claude_models,CODEX_PROVIDER
        from lectio_core.ai import claude_catalog
        claude=[]
        if self.claude():
            claude_catalog.refresh(claude_executable(),self.directory,force)  # Only in the running app; it keeps its own last answer.
            claude=claude_models()
        try:gemini=[item for item in self.gemini() or [] if isinstance(item,dict)]
        except Exception:gemini=[]
        gemini=self._kept('gemini',gemini)
        from lectio_core.ai.speed import note_codex_models,codex_fast_description,claude_fast_model
        try:entries=[dict(item,provider=CODEX_PROVIDER) for item in self.loader(executable,self.directory) if isinstance(item,dict)]
        except ValueError:
            entries=[]  # Codex is not connected: Claude's and Gemini's models still work.
            if not claude and not gemini:raise
        entries=self._kept(CODEX_PROVIDER,entries)
        note_codex_models(entries)  # Hurtig tilstand: which models this Codex offers its fast tier for.
        models=[];older=[];seen=set()
        for item in entries+claude+gemini:
            if not isinstance(item,dict) or item.get('hidden'):continue
            ident=item.get('model') or item.get('id')
            if not isinstance(ident,str) or not ident or len(ident)>150 or ident in seen:continue
            modalities=item.get('inputModalities')
            efforts=[]
            for option in item.get('supportedReasoningEfforts',[]) or []:
                if not isinstance(option,dict):continue
                effort=option.get('reasoningEffort')
                if isinstance(effort,str) and effort in REASONING_EFFORTS and not any(e['id']==effort for e in efforts):
                    efforts.append(dict(id=effort,description=str(option.get('description') or '')[:400]))
            default_effort=item.get('defaultReasoningEffort')
            if not efforts and isinstance(default_effort,str) and default_effort in REASONING_EFFORTS:efforts=[dict(id=default_effort,description='')]
            if ident==DEFAULT_MODEL and any(e['id']==DEFAULT_REASONING_EFFORT for e in efforts):default_effort=DEFAULT_REASONING_EFFORT
            (older if item.get('older') else models).append(dict(id=ident,name=str(item.get('displayName') or ident)[:160],
                description=str(item.get('description') or '')[:600],is_default=item.get('isDefault') is True,
                input_modalities=modalities if isinstance(modalities,list) else ['text','image'],
                reasoning_efforts=efforts,reasoning_effort=default_effort,provider=item.get('provider') or CODEX_PROVIDER,
                fast=fast_entry(item.get('provider') or CODEX_PROVIDER,ident,codex_fast_description,claude_fast_model)))
            seen.add(ident)
        if not models:raise ValueError('Forbindelsen returnerede ingen tilgængelige modeller.')
        # The user's chosen primary model must never silently become another model.
        # older: still on the connection and still usable where they are chosen, but not worth a line in the lists.
        return dict(models=models,older=older,default_model=DEFAULT_MODEL)

    def _kept(self,provider,entries):
        if entries:self.answered[provider]=copy.deepcopy(entries)
        return entries or copy.deepcopy(self.answered.get(provider) or [])

    def require(self,ident):
        if not isinstance(ident,str) or not ident:raise ValueError('Vælg en tilgængelig model.')
        value=self.snapshot()
        model=next((m for m in value['models']+value.get('older',[]) if m['id']==ident),None)
        if not model:raise ValueError('Modellen er ikke tilgængelig på din forbindelse. Hent modellisten igen.')
        return model

    def selection(self,ident=DEFAULT_MODEL,effort=None):
        model=self.require(ident)
        effort=model['reasoning_effort'] if effort is None else effort
        if effort is not None and (not isinstance(effort,str) or effort not in {e['id'] for e in model['reasoning_efforts']}):
            raise ValueError('Tænkeniveauet understøttes ikke af modellen. Vælg et niveau fra listen.')
        model['reasoning_effort']=effort
        return model
