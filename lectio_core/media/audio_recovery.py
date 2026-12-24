"""Original DR audio discovered through its ordinary player, without login data."""
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import urlsplit
from lectio_core.foundation.storage import atomic_json
from lectio_core.media.media_runtime import media_python
from lectio_core.media.video_recovery import _LOCK, validated_recovery


def audio_key(url):
    try:p=urlsplit(url)
    except ValueError:return ''
    if p.scheme!='https' or p.hostname not in {'dr.dk','www.dr.dk'} or p.username or p.password:return ''
    match=re.fullmatch(r'/lyd/.+-(\d+)',p.path)
    return 'drlyd-'+match[1] if match else ''


def official_stream(url):
    try:p=urlsplit(url)
    except ValueError:return False
    return bool(p.scheme=='https' and not p.username and not p.password and
        re.fullmatch(r'drod\d+t\.akamaized\.net',p.hostname or '') and p.path.endswith('.m3u8'))


async def capture_audio(page,url,title,directory):
    key=audio_key(url)
    if not key:return
    # Listen for the actual ordinary player request, without reading headers,
    # cookies, application state or unrelated traffic.
    async with page.expect_request(lambda request:official_stream(request.url),timeout=12000) as pending:
        await page.get_by_role('button',name='Lyt',exact=True).click(timeout=5000)
    request=await pending.value
    await page.wait_for_function('() => {const a=document.querySelector("audio"); return a && Number.isFinite(a.duration) && a.duration>0;}',timeout=12000)
    duration=await page.locator('audio').evaluate('(audio)=>audio.duration')
    if not 0<float(duration)<=7200:raise ValueError('Lydudsendelsen er for lang eller mangler en varighed.')
    atomic_json(Path(directory)/key/'pending.json',dict(id=key,url=url,title=title,stream=request.url,duration=duration))


def recover_audio(directory,helper,url):
    key=audio_key(url)
    if not key:return None
    root=Path(directory);folder=root/'Videolæsning'/key
    try:return validated_recovery(folder,key)
    except (OSError,ValueError,KeyError,TypeError):pass
    pending=root/'Audiolæsning'/key/'pending.json';python=media_python(root)
    if python is None or not pending.is_file():return None
    descriptor=json.loads(pending.read_text())
    if audio_key(descriptor.get('url',''))!=key or not official_stream(descriptor.get('stream','')):
        raise ValueError('Den officielle lydkilde kunne ikke kontrolleres.')
    with _LOCK:
        # Another request for the same broadcast may have read it while this one waited (Whisper takes minutes).
        try:return validated_recovery(folder,key)
        except (OSError,ValueError,KeyError,TypeError):pass
        try:result=subprocess.run([str(python),'-s',str(helper),str(pending),str(folder)],capture_output=True,text=True,timeout=1200)
        except subprocess.TimeoutExpired:raise ValueError('Lydudsendelsen er for lang til at blive læst på 20 minutter.') from None
    if result.returncode:
        lines=result.stderr.strip().splitlines()
        raise ValueError('Lydudsendelsen kunne ikke læses: '+(lines[-1][:350] if lines else 'lydlæseren stoppede uden besked.'))
    return validated_recovery(folder,key)
