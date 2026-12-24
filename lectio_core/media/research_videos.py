"""Read short public clips actually found for a video-search assignment."""
import re
import json
import hashlib
import threading
from pathlib import Path
from lectio_core.media.video_recovery import public_media_key
from lectio_core.materials.context_images import select_context_images
from lectio_core.foundation.storage import atomic_json
_REGISTRY_LOCK=threading.RLock()


def video_analysis_requested(instructions):
    return bool(re.search(r'(?is)\b(?:find|søg|search|look for)\b.{0,100}\b(?:video\w*|klip|clips?)\b',instructions)
        or re.search(r'(?is)\b(?:choose|vælg|watch|se|analys[eé]r?|analyze)\b[^.!?]{0,180}\b(?:commercials?|reklame(?:film|video)?r?|video(?:klip)?|film|clips?)\b',instructions))


def task_scopes(tasks):
    return sorted({hashlib.sha256(' '.join(s.get('text','').split()).casefold().encode()).hexdigest()
                   for s in tasks if s.get('source_kind') in {'opgave','case'} and s.get('text')})


def remember_research_videos(data_dir,context,clips):
    with _REGISTRY_LOCK:return _remember_research_videos(data_dir,context,clips)


def _remember_research_videos(data_dir,context,clips):
    scopes=task_scopes(context.get('sources',[]));subject=context.get('subject')
    if not scopes or not subject:return
    path=Path(data_dir)/'research-videos.json'
    try:records=json.loads(path.read_text())
    except (OSError,ValueError):records=[]
    if not isinstance(records,list):records=[]
    for clip in clips:
        if not public_media_key(clip.get('url','')):continue
        record=dict(title=clip['title'],url=clip['url'],subject=subject,task_scopes=scopes)
        records=[r for r in records if not (isinstance(r,dict) and r.get('url')==record['url'] and r.get('subject')==subject and r.get('task_scopes')==scopes)]
        records.append(record)
    atomic_json(path,records[-200:])


def saved_research_videos(data_dir,subject,tasks):
    scopes=set(task_scopes(tasks))
    if not scopes:return []
    try:records=json.loads((Path(data_dir)/'research-videos.json').read_text())
    except (OSError,ValueError):return []
    if not isinstance(records,list):return []
    return [dict(title=r['title'],url=r['url'],language={'Spansk':'es','Engelsk':'en'}.get(subject,''),max_duration=1800)
            for r in records if isinstance(r,dict) and isinstance(r.get('title'),str) and r.get('subject')==subject
            and public_media_key(r.get('url','')) and isinstance(r.get('task_scopes'),list)
            and all(isinstance(s,str) for s in r['task_scopes']) and scopes.intersection(r['task_scopes'])][:2]


def refine_researched_videos(context,result,*,reader,generator,remember=None):
    tasks=[s for s in context.get('sources',[]) if s.get('source_kind') in {'opgave','case'}]
    instructions='\n'.join([context.get('instructions','')]+[s.get('text','') for s in tasks])
    if not video_analysis_requested(instructions):return result
    known={public_media_key(s.get('url','')) for s in context.get('sources',[]) if s.get('source_kind')=='video' and s.get('text') and s.get('visuals_read')}
    clips=[];seen=set(known)
    for source in result.get('web_sources',[]):
        key=public_media_key(source.get('url',''))
        if not key or key in seen:continue
        seen.add(key);clips.append(source)
        if len(clips)==2:break
    recovered=[];images=[]
    for clip in clips:
        try:
            read=reader(dict(clip,language={'Spansk':'es','Engelsk':'en'}.get(context.get('subject'),''),max_duration=1800,require_visuals=True))
            recovered.append(dict(id='RV'+str(len(recovered)+1),title=clip['title'],url=clip['url'],source_kind='video',
                                  file='',pages='',text=read['text'],error='',notice=read['method']+' '+read.get('visual_notice',''),visuals_read=bool(read.get('images'))))
            images.extend(dict(image,visual_source=clip['url']) for image in read.get('images',[]))
        except Exception as exc:context.setdefault('research_video_checks',[]).append(dict(url=clip['url'],error=str(exc)[:400]))
    if not recovered:return result
    if remember:remember(recovered)
    context['sources'].extend(recovered)
    context['images']=select_context_images(list(context.get('images',[]))+images)[0]
    context['research_video_checks']=context.get('research_video_checks',[])+[dict(url=s['url'],read=True) for s in recovered]
    context['video_refinement']=dict(instruction='De fundne videoklip er nu læst som original lyd og faktiske repræsentative billeder. Ret de relevante videosvar ud fra dem. Hold de samme tildelte opgaver og deres navne. Andre svar bevares. Oplysninger, som kilden udtrykkeligt ikke giver, besvares som ikke oplyst; de er ikke automatisk manglende materiale.',previous_answer=result.get('answer','')[:40000])
    return generator(context)
