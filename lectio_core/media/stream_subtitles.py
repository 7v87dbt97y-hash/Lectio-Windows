"""The subtitles a film's own player offers (HLS), read as text.

A streamed film names its subtitle tracks in its master playlist. Reading those gives what is said in the film
without fetching the film itself. Only what the player would fetch for the signed-in student is fetched.
"""
import asyncio
import re
from urllib.parse import urljoin, urlsplit

_ATTRIBUTE=re.compile(r'([A-Z0-9-]+)=("[^"]*"|[^,]*)')
_TIME=re.compile(r'(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{3})\s*-->')
MAX_SEGMENTS=2000  # over five hours in pieces of ten seconds


def _https(url):
    parts=urlsplit(url)
    return parts.scheme=='https' and bool(parts.hostname) and not parts.username and not parts.password


def _host(url):
    try:return (urlsplit(str(url or '')).hostname or '').lower().rstrip('.')
    except ValueError:return ''


# A player whose files lie on a server of their own: mitcfu's Kaltura player names its subtitles on MitCFU's own file
# server. Whole host names only.
_FILE_SERVERS={'kaltura.com':frozenset({'cdn-cfu.imgplay.com'})}


def same_site(url,master):
    """url is on the master playlist's own site, by the last two labels of its host (as material_login._site):
    cdnapisec.kaltura.com → kaltura.com. The subtitles are fetched with the student's session, and the playlist names
    their addresses, so it cannot send the app to another site."""
    site='.'.join(_host(master).split('.')[-2:]);host=_host(url)
    return '.' in site and (host==site or host.endswith('.'+site) or host in _FILE_SERVERS.get(site,()))


class SiteRequest:
    """A request whose get refuses an address off the master playlist's site. guarded_get asks it once per redirect
    hop, so a redirect cannot take the student's session to another site either."""
    def __init__(self,request,master):self.request=request;self.master=master
    async def get(self,url,**options):
        if not same_site(url,self.master):raise ValueError('Underteksterne ligger på et andet websted end afspilleren.')
        return await self.request.get(url,**options)


def subtitle_tracks(master,base):
    """The subtitle tracks of a master playlist (at base): language, name and the address of each track's own
    playlist, on the master playlist's site."""
    tracks=[]
    for line in str(master or '').splitlines():
        if not line.startswith('#EXT-X-MEDIA:'):continue
        fields={key:value.strip('"') for key,value in _ATTRIBUTE.findall(line.split(':',1)[1])}
        if fields.get('TYPE')!='SUBTITLES' or not fields.get('URI'):continue
        address=urljoin(base,fields['URI'])
        if _https(address) and same_site(address,base):tracks.append(dict(language=fields.get('LANGUAGE','').casefold(),name=fields.get('NAME',''),url=address))
    return tracks


def playlist_segments(playlist,base,master=None):
    """The parts of one track (its playlist at base), in order, on the master playlist's site (base's by default)."""
    parts=[urljoin(base,line.strip()) for line in str(playlist or '').splitlines() if line.strip() and not line.startswith('#')]
    return [part for part in parts if _https(part) and same_site(part,master or base)]


def cues(vtt):
    """(start in seconds, text) for every subtitle in a WebVTT text."""
    found=[]
    for block in re.split(r'\n\s*\n',str(vtt or '').replace('\r\n','\n')):
        lines=[line for line in block.split('\n') if line.strip()]
        at=next((i for i,line in enumerate(lines) if _TIME.search(line)),None)
        if at is None:continue
        hours,minutes,seconds,milli=_TIME.search(lines[at]).groups()
        text=' '.join(re.sub(r'<[^>]+>','',line).strip() for line in lines[at+1:]).strip()
        if text:found.append((int(hours or 0)*3600+int(minutes)*60+int(seconds)+int(milli)/1000,text))
    return found


def transcript(found,block=60):
    """Subtitles as running text: one line per minute, each starting with its time in the film."""
    lines=[];current=None;last=None
    for start,text in sorted(found,key=lambda cue:cue[0]):
        if (start,text)==last:continue  # a subtitle on the border of two parts is in both
        last=(start,text);slot=int(start//block)
        if slot!=current:
            current=slot;minutes=int(start//60)
            lines.append(f'[{minutes//60}:{minutes%60:02}:{int(start%60):02}] ' if minutes>=60 else f'[{minutes}:{int(start%60):02}] ')
        lines[-1]+=('' if lines[-1].endswith('] ') else ' ')+text
    return '\n'.join(lines)


async def hls_subtitles(fetch,master,master_url,prefer=('da','en')):
    """Read one subtitle track in full. fetch(url) → text. Danish first, then English, then whatever there is."""
    tracks=subtitle_tracks(master,master_url)
    if not tracks:raise ValueError('Udsendelsen har ingen undertekster, appen kan læse.')
    track=min(tracks,key=lambda t:prefer.index(t['language']) if t['language'] in prefer else len(prefer))
    parts=playlist_segments(await fetch(track['url']),track['url'],master_url)
    if not parts:raise ValueError('Underteksterne er tomme.')
    # Never a part of them: the reading is kept and used as the whole film.
    if len(parts)>MAX_SEGMENTS:raise ValueError('Udsendelsens undertekster er delt i for mange stykker til at blive læst.')
    # Six pieces at a time, in their own order: one by one a long broadcast took half a minute.
    gate=asyncio.Semaphore(6)
    async def piece(part):
        async with gate:
            try:return cues(await fetch(part))
            except Exception:return cues(await fetch(part))  # one of hundreds that failed for a moment stopped the whole film
    found=[cue for cues_of_part in await asyncio.gather(*(piece(part) for part in parts)) for cue in cues_of_part]
    if sum(len(text.split()) for _,text in found)<40:raise ValueError('Kun et kort uddrag af underteksterne blev hentet.')
    return dict(text=transcript(found),language=track['language'],name=track['name'],duration=max(start for start,_ in found))
