"""Account-local recovery of the actual audio and frames of a public video."""
import hashlib
import json
import re
import subprocess
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from lectio_core.media.media_runtime import media_python
from lectio_core.books.book_hosts import is_book_url, is_portal_url

# One local media job at a time (Whisper, ffmpeg, the sound analysis): two at once share the Mac's cores and memory
# and make the app sluggish. Held for the job only; a finished reading is checked without it (recover_public_video).
_LOCK=threading.Lock()
_OWN_LOCK=threading.Lock()  # the student's own films: they can take hours, and no answer waits for them


def public_media_key(url):
    try:p=urlsplit(url)
    except ValueError:return ''
    if p.scheme!='https' or p.username or p.password:return ''
    host=(p.hostname or '').lower()
    if host in {'youtube.com','www.youtube.com','m.youtube.com','youtu.be','www.youtube-nocookie.com','youtube-nocookie.com'}:
        value=p.path.strip('/').split('/')[0] if host=='youtu.be' else parse_qs(p.query).get('v',[''])[0]
        if host!='youtu.be' and p.path.startswith(('/embed/','/shorts/','/live/')):value=p.path.split('/')[2]
        return value if re.fullmatch(r'[A-Za-z0-9_-]{11}',value) else ''
    if host in {'www.dr.dk','dr.dk'} and (match:=re.fullmatch(r'/drtv/(?:se|episode)/[^/]+_(\d+)',p.path)):
        return 'drtv-'+match[1]
    if host in {'vimeo.com','www.vimeo.com','player.vimeo.com'} and (match:=re.fullmatch(r'/(?:video/)?(\d{5,12})/?',p.path)):
        return 'vimeo-'+match[1]
    if host in {'www.dr.dk','dr.dk'} and (match:=re.fullmatch(r'/lyd/.+-(\d+)',p.path)):
        return 'drlyd-'+match[1]
    return ''


def validated_recovery(folder,video_id):
    folder=Path(folder).resolve()
    value=json.loads((folder/'recovery.json').read_text(encoding='utf-8'))
    if value.get('version')!=1 or value.get('video_id')!=video_id:raise ValueError('Videoidentiteten stemmer ikke.')
    if value.get('source_url') and public_media_key(value['source_url'])!=video_id:raise ValueError('Den gemte video henviser til en anden kilde.')
    def checked(name,expected):
        path=(folder/name).resolve()
        if not path.is_relative_to(folder) or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
            raise ValueError('Den gemte videokilde er ændret eller mangler.')
        return path
    media=checked(value['media'],value['media_sha256'])
    duration=float(value['duration'])
    if not 0<duration<=7200:raise ValueError('Ugyldig videolængde.')
    segments=value['segments'];previous=-1
    visual_only=value.get('visual_only') is True
    if not isinstance(segments,list) or not segments and not visual_only:raise ValueError('Videoens tale mangler.')
    for segment in segments:
        start=float(segment['start']);end=float(segment['end'])
        if start<previous or not start<end<=duration+2 or not isinstance(segment['text'],str):raise ValueError('Ugyldige taletidspunkter.')
        previous=start
    text='\n'.join(f"[{s['start']:.0f}–{s['end']:.0f} sek.] {s['text'].strip()}" for s in segments)
    if sum(len(s['text'].split()) for s in segments)<40 and not visual_only:raise ValueError('For lidt genkendt tale til at læse videoen.')
    images=[]
    for frame in value.get('frames',[])[:12]:
        image=checked(frame['path'],frame['sha256'])
        samples=frame.get('samples')
        if samples is not None and (not isinstance(samples,list) or not 1<=len(samples)<=6 or samples!=sorted(set(samples)) or any(not isinstance(t,(int,float)) or not 0<=t<=duration for t in samples)):
            raise ValueError('Videobilledernes tidsmærker er ugyldige.')
        title=(f"{len(samples)} videobilleder {samples[0]:.2f}–{samples[-1]:.2f} sek. Hvert felt har sit eget tidsmærke; tomme felter er ikke videobilleder." if samples else f"Videobillede ved {frame['time']:.0f} sek.")
        images.append(dict(image_path=str(image),file=str(media),title=title,priority=True,text=''))
    from lectio_core.media.sound_events import sound_observations
    sounds=sound_observations(folder,value['media_sha256'],duration)
    if visual_only:
        if sum(len(frame.get('samples') or [frame['time']]) for frame in value.get('frames',[])[:12])<8:raise ValueError('Billedsiden har for få kontrollerede nedslag.')
        text=('Billednedslag fra den originale video er vedhæftet. Kun nedenstående taleuddrag er genkendt sikkert; øvrige ord og sangtekst er ikke verificeret.\n' if sounds else 'Billednedslag fra den originale video er vedhæftet. Kun nedenstående taleuddrag er genkendt sikkert; den øvrige lydside er ikke verificeret.\n')+text
    if sounds:text+='\n\n'+sounds
    described=' '.join(str(value.get('description') or '').split())[:900]
    # The uploader's own words about the clip (fx its timeline: "0:00 – Motomachi (Crown) 6:16 – Motomachi (Mirai)")
    # say what the pictures show; they are marked as a description, never as something said in the clip.
    if described:text=('Videoens titel: '+str(value.get('title') or '').strip()+'\nUdgiverens egen beskrivelse af videoen (ikke noget, der bliver sagt i den): '+described+'\n\n'+text).strip()
    method=value.get('method') or 'Maskintransskription af videoens originale lyd; enkelte ord kan være fejlgenkendt'
    if sounds:method='Originale videobilleder, maskintransskription og lokal genkendelse af lydtyper; observationerne har tidsmærker og usikkerhed.'
    # The whole video seen and described with times (video_viewing): what it shows becomes part of its text.
    from lectio_core.media.video_viewing import seen_text
    whole=seen_text(folder,value['media_sha256'])
    if whole:
        text=text.rstrip()+'\n\n'+whole
        method+=' · Hele videoen er set igennem, og det, billederne viser, er beskrevet med tidsmærker.'
    return dict(text=text,images=images,language=value.get('language',''),method=method,
                fetched_at=value['fetched_at'],transcript_url=value.get('source_url') or 'https://www.youtube.com/watch?v='+video_id,
                visual_notice=('Hele videoen er set: beskrivelsen med tidsmærker står i teksten, og de vedhæftede billeder er nedslag i den.' if whole else
                               'De vedhæftede billeder er repræsentative nedslag i den originale video, ikke en fuld billedanalyse.'))


def book_referer(url):
    """An https book page from one of the publishers, which may embed the video."""
    try:source=urlsplit(str(url or ''))
    except ValueError:return False
    return source.scheme=='https' and not source.username and not source.password and is_book_url(url) and not is_portal_url(url)


def recover_public_video(data_dir,helper,video_id,language='',url='',referer='',max_duration=7200):
    if not isinstance(max_duration,int) or not 1<=max_duration<=7200:raise ValueError('Ugyldig grænse for videoens længde.')
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}|drtv-\d+|vimeo-\d{5,12}',video_id):raise ValueError('Ugyldig videoidentitet.')
    if url and public_media_key(url)!=video_id:raise ValueError('Videolinket tilhører ikke den angivne video.')
    if video_id.startswith('drtv-') and not url:raise ValueError('DR-videoens oprindelige link mangler.')
    if video_id.startswith('drtv-'):url=url.replace('/drtv/episode/','/drtv/se/',1)  # the page that tells of it, and the page with the film
    if video_id.startswith('vimeo-'):url=url or 'https://vimeo.com/'+video_id[6:]
    elif not video_id.startswith('drtv-'):url='https://www.youtube.com/watch?v='+video_id
    if referer and not book_referer(referer):
        raise ValueError('Videoens indlejringsside er ugyldig.')
    root=Path(data_dir);python=media_python(root);folder=root/'Videolæsning'/video_id
    native=Path(helper).parent.parent/'audio-events';analyser=Path(helper).parent/'analyse_sound.py'
    def existing():
        """The finished reading, and whether its sound types are still to be read (a local job of its own)."""
        result=validated_recovery(folder,video_id)
        metadata=json.loads((folder/'recovery.json').read_text())
        if float(metadata['duration'])>max_duration:raise ValueError('Videoklippet er længere end den tilladte læsning.')
        if metadata.get('visual_only') and float(metadata['duration'])<=600 and metadata.get('reader_version',1)<2:
            raise ValueError('Det korte klips tale eller sang skal kontrolleres med den opdaterede læser.')
        if float(metadata['duration'])<=180 and metadata.get('reader_version',1)<3:
            raise ValueError('Det korte klips klipning og slutbillede skal læses med den opdaterede læser.')
        if metadata.get('visual_only') and float(metadata['duration'])>180 and metadata.get('reader_version',1)<4:
            raise ValueError('Den lange films billeder skal læses tættere med den opdaterede læser.')
        return result,bool(python and float(metadata['duration'])<=600 and native.is_file() and analyser.is_file() and not (folder/'audio-events.json').exists())
    def with_sounds(result):
        try:
            subprocess.run([str(python),'-s',str(analyser),str(folder),str(native)],capture_output=True,text=True,timeout=180)
            return validated_recovery(folder,video_id)
        except (OSError,ValueError,subprocess.TimeoutExpired):return result
    # One local job at a time (speech, pictures, sound types) keeps the app responsive. A finished reading is only
    # checked, without waiting: another video can hold the lock for many minutes.
    try:result,unread=existing()
    except (OSError,ValueError,KeyError,TypeError):result,unread=None,False
    if result is not None:
        if not unread:return result
        # Its sound types are read when no other job runs; until then the reading is used without them.
        if not _LOCK.acquire(blocking=False):return result
        try:return with_sounds(result)
        finally:_LOCK.release()
    if python is None:return None  # no reader is installed: nothing to wait for
    with _LOCK:
        # Another request for the same video may have read it while this one waited.
        try:
            result,unread=existing()
            return with_sounds(result) if unread else result
        except (OSError,ValueError,KeyError,TypeError):pass
        try:result=subprocess.run([str(python),'-s',str(helper),video_id,str(folder),language if language in {'da','en','es'} else '',url,referer,str(max_duration)],
                                  capture_output=True,text=True,timeout=1200)
        except subprocess.TimeoutExpired:raise ValueError('Videoen er for lang til at blive læst på 20 minutter.') from None
        if result.returncode:
            error=result.stderr.strip().splitlines()
            raise ValueError('Den originale video kunne heller ikke lydlæses: '+(error[-1][:350] if error else 'Videolæseren mislykkedes.'))
        result,unread=existing()
        return with_sounds(result) if unread else result


def read_own_media(data_dir,helper,path,folder,language=''):
    """Read a film or sound file the student added. One at a time, and beside the public videos an answer waits for."""
    python=media_python(Path(data_dir))
    if python is None:raise ValueError('Videolæseren er ikke installeret i appen.')
    folder=Path(folder)
    with _OWN_LOCK:
        result=subprocess.run([str(python),'-s',str(helper),str(path),str(folder),language if language in {'da','en','es'} else ''],capture_output=True,text=True,timeout=4*3600)
    if result.returncode:
        lines=result.stderr.strip().splitlines()
        raise ValueError(lines[-1][:300] if lines else 'Filen kunne ikke læses.')
    return json.loads((folder/'result.json').read_text(encoding='utf-8'))


# A video whose facts could not be read (private, removed, no network) is not asked again for this long: every
# context build asks for each selected video, one after another, and a probe can take a minute (5.12.2026).
FACTS_RETRY_SECONDS=3*3600


def video_facts(data_dir,video_id,url='',referer='',*,clock=time.time):
    """A public video's title and length without fetching it; None when they cannot be read. Kept beside its reading,
    and so is a failed probe (facts-failed.json), which is not tried again for FACTS_RETRY_SECONDS."""
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}|vimeo-\d{5,12}',str(video_id or '')) or re.fullmatch(r'drtv-\d+',video_id):return None  # drtv-582850 is as long as a YouTube id
    root=Path(data_dir);folder=root/'Videolæsning'/video_id
    for name in ('metadata.json','facts.json'):
        try:
            value=json.loads((folder/name).read_text(encoding='utf-8'))
            if float(value.get('duration') or 0)>0:return dict(title=str(value.get('title') or ''),duration=float(value['duration']))
        except (OSError,ValueError,TypeError):pass
    try:
        failed=float(json.loads((folder/'facts-failed.json').read_text(encoding='utf-8')).get('failed_at') or 0)
        if 0<=clock()-failed<FACTS_RETRY_SECONDS:return None
    except (OSError,ValueError,TypeError,AttributeError):pass
    python=media_python(root)
    if python is None:return None
    address=(url or 'https://vimeo.com/'+video_id[6:]) if video_id.startswith('vimeo-') else 'https://www.youtube.com/watch?v='+video_id
    if public_media_key(address)!=video_id or referer and not book_referer(referer):return None
    script=('import json,sys,yt_dlp\n'
            'o=dict(quiet=True,no_warnings=True,noplaylist=True,skip_download=True,socket_timeout=20,retries=1)\n'
            'if sys.argv[2]:o["http_headers"]={"Referer":sys.argv[2]}\n'
            'i=yt_dlp.YoutubeDL(o).extract_info(sys.argv[1],download=False)\n'
            'print(json.dumps(dict(title=i.get("title") or "",duration=i.get("duration") or 0)))')
    def failure():
        try:
            folder.mkdir(parents=True,exist_ok=True)
            (folder/'facts-failed.json').write_text(json.dumps(dict(failed_at=clock())),encoding='utf-8')
        except OSError:pass
    try:
        done=subprocess.run([str(python),'-s','-c',script,address,referer if video_id.startswith('vimeo-') else ''],capture_output=True,text=True,timeout=60)
        value=json.loads(done.stdout.strip().splitlines()[-1]) if done.returncode==0 and done.stdout.strip() else None
        if not value or float(value.get('duration') or 0)<=0:failure();return None
        facts=dict(title=str(value.get('title') or ''),duration=float(value['duration']))
        folder.mkdir(parents=True,exist_ok=True)
        (folder/'facts.json').write_text(json.dumps(facts,ensure_ascii=False),encoding='utf-8')
        (folder/'facts-failed.json').unlink(missing_ok=True)
        return facts
    except (OSError,ValueError,TypeError,IndexError,subprocess.TimeoutExpired):failure();return None


def _clip_name(title):
    return ' '.join(re.findall(r'[0-9a-zæøå]+',re.sub(r'(?i)\.(?:mp4|mov|m4v|webm|avi)$','',str(title or '').strip()).casefold()))


def same_clip(first,second):
    """Two addresses of one clip: the same name and the same length to the second (a book's own player and its YouTube original)."""
    if not first or not second:return False
    return bool(_clip_name(first['title']) and _clip_name(first['title'])==_clip_name(second['title']) and abs(first['duration']-second['duration'])<=2)


def without_twin_videos(records,facts):
    """One record per clip. A clip linked twice (the page's player and the public original) is read once: the public
    YouTube address is kept, as the one that opens outside the book, and the other is its fallback (twins)."""
    known=[(record,facts(record)) for record in records];kept=[]
    for record,fact in known:
        twin=next((entry for entry in kept if same_clip(entry[1],fact)),None)
        if twin is None:kept.append([dict(record),fact]);continue
        public=lambda r:bool(re.fullmatch(r'[A-Za-z0-9_-]{11}',public_media_key(r.get('url',''))))
        if public(record) and not public(twin[0]):
            twin[0]=dict(record,twins=[dict(twin[0],twins=[])]+list(twin[0].get('twins') or []))
        else:twin[0].setdefault('twins',[]).append(dict(record))
    return [entry[0] for entry in kept]
