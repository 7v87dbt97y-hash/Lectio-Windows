"""A TV programme on mitcfu.dk that the teacher has lent the student: what is said in it, from its own subtitles.

The teacher's link opens the programme's information page, which only describes it. The programme itself is
played from the student's own loans ("Materialer udlånt til dig"). This follows that same path as the signed-in
student, lets the player name its subtitles, and reads those. The film itself is not fetched or kept.

A textbook names a programme without its address ("Secrets Of The Superfactories, BBC … episode 1 … findes på MitCFU",
with a link to a login page). Such a programme gets an address of the app's own making, a search on mitcfu for its
title and episode (search_address), and is found there when the student is signed in. The app never borrows anything:
a programme that is not among the student's loans is only told to be missing.
"""
import hashlib
import html
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

from lectio_core.media.stream_subtitles import SiteRequest, hls_subtitles

SITE='https://mitcfu.dk'
SIGN_IN='Log ind på mitcfu for at læse udsendelsen.'


def film_key(url):
    """The programme's number when the link is a mitcfu information page, else ''."""
    try:parts=urlsplit(str(url or ''))
    except ValueError:return ''
    if parts.scheme!='https' or (parts.hostname or '').casefold() not in ('mitcfu.dk','www.mitcfu.dk') or parts.username or parts.password:return ''
    if not parts.path.casefold().rstrip('/').endswith('/materialeinfo'):return ''
    number=parse_qs(parts.query).get('faust',[''])[0]
    return number if re.fullmatch(r'[A-Za-z0-9]{6,24}',number) else ''


def search_address(title,episode=0):
    """The address of a programme known by its name alone. The mark after # is the app's own, so a teacher's ordinary
    link to a search on mitcfu is never taken for one programme."""
    return SITE+'/Search?s='+quote(' '.join(str(title).split()))+'#udsendelse'+(f'-{int(episode)}' if episode else '')


def named_film(url):
    """(title, episode) of an address made by search_address, else ('',0). Episode 0: none was named."""
    try:parts=urlsplit(str(url or ''))
    except ValueError:return '',0
    mark=re.fullmatch(r'udsendelse(?:-(\d{1,3}))?',parts.fragment)
    if not mark or parts.scheme!='https' or (parts.hostname or '').casefold()!='mitcfu.dk' or parts.username or parts.password or parts.path!='/Search':return '',0
    title=' '.join(parse_qs(parts.query).get('s',[''])[0].split())
    return (title,int(mark[1] or 0)) if title else ('',0)


def is_film(url):
    return bool(film_key(url) or named_film(url)[0])


def found_films(page_html):
    """The programmes on a search page: number, name as shown ("… (E01)"), series, episode and mitcfu's description."""
    found={}
    for hit in re.finditer(r'<a href="/MaterialeInfo/\?faust=([A-Za-z0-9]{6,24})[^"]*"[^>]*>\s*<h2 class="title">(.*?)</h2>\s*</a>(.*?)(?=<table|<h2 class="title"|\Z)',str(page_html or ''),re.S):
        plain=lambda value:' '.join(html.unescape(re.sub(r'<[^>]+>',' ',value)).split())
        name=plain(hit[2]);parts=re.fullmatch(r'(.*?)\s*\(E(\d+)\)\s*(.*)',name)
        about=re.search(r'<p>(.*?)</p>',hit[3],re.S)
        found.setdefault(hit[1],dict(number=hit[1],name=name,series=parts[1] if parts else name,episode=int(parts[2]) if parts else 0,about=plain(about[1]) if about else ''))
    return list(found.values())


def matching_film(films,title,episode=0):
    """The one programme with exactly this title (and episode). None or several: said as it is, never guessed."""
    key=lambda value:' '.join(re.findall(r'\w+',str(value).casefold()))
    named=f'»{title}«'+(f', afsnit {episode},' if episode else '')
    hits=[film for film in films if key(title) in (key(film['series']),key(film['name'])) and (not episode or film['episode']==episode)]
    if not hits:raise ValueError(f'Udsendelsen {named} blev ikke fundet på MitCFU.')
    if len(hits)>1:raise ValueError(f'MitCFU har {len(hits)} udsendelser, der hedder {named} og opgaven siger ikke hvilken.')
    return hits[0]


def film_logins(lesson):
    """The programmes of a lesson that wait for the student to sign in to mitcfu: [{url,title}]."""
    from lectio_core.materials.material_login import asks_for_login
    return [dict(url=link['url'],title=str(link.get('title') or 'Udsendelsen')) for link in (lesson or {}).get('links') or []
            if is_film(link.get('url')) and (asks_for_login(link.get('error')) or SIGN_IN in str(link.get('notice') or ''))]


def unread_films(lesson):
    """The programmes that could not be read for another reason than the login (not lent, not found): [{url,title,error}]."""
    waiting={film['url'] for film in film_logins(lesson)}
    return [dict(url=link['url'],title=str(link.get('title') or 'Udsendelsen'),error=str(link.get('error') or link.get('notice')))
            for link in (lesson or {}).get('links') or [] if is_film(link.get('url')) and link['url'] not in waiting
            and (link.get('error') or 'Udsendelsens indhold er ikke læst' in str(link.get('notice') or ''))]


def cover_id(page_html):
    """The programme's picture on its information page; the same picture marks it among the student's loans."""
    found=re.search(r'ShowImage\.ashx\?ROWGUID=([0-9a-fA-F-]{36})[^"]*"\s+alt="Billede af materialet',str(page_html or ''))
    return found[1].casefold() if found else ''


def loan_id(student_html,cover):
    """The student's loan of the programme with this picture, from "Materialer udlånt til dig"."""
    if not cover:return ''
    for found in re.finditer(r"<a href=\"javascript:\s*Show\('([A-Za-z0-9]{4,24})'\);\"[^>]*>(.*?)</a>",str(student_html or ''),re.S):
        if 'rowguid='+cover in found[2].casefold():return found[1]
    return ''


def signed_out(page_html):
    """The page offers to sign in, so nobody is signed in (mitcfu ends a login after a short while)."""
    return 'href="/Login/UNILogin"' in str(page_html or '')


def player_id(loan_html):
    found=re.search(r"OpenPlayer\('([A-Za-z0-9]{4,24})'\)",str(loan_html or ''))
    return found[1] if found else ''


def film_text(result):
    minutes=round(result['duration']/60)
    language={'da':'danske','en':'engelske'}.get(result['language'],'')
    return (f"Udsendelsens {language+' ' if language else ''}undertekster (hele udsendelsen, ca. {minutes} min.; tallene i kantede parenteser er tiden i udsendelsen):\n"
            +result['text'])


async def read_film(context,url,cache_dir):
    """What is said in the lent programme, as text. Read once and kept, so the player is only opened the first time."""
    number=film_key(url)
    if not number:raise ValueError('Linket er ikke en udsendelse på mitcfu.')
    cache=Path(cache_dir)/('mitcfu-'+number+'.json')
    try:
        saved=json.loads(cache.read_text(encoding='utf-8'))
        if saved.get('number')==number and len(saved.get('text','').split())>=40:return saved
    except (OSError,ValueError):pass
    page=await context.new_page()
    try:
        await page.goto(url,wait_until='domcontentloaded',timeout=30000)
        cover=cover_id(await page.content())
        if not cover:raise ValueError('Udsendelsen blev ikke fundet på siden.')
        await page.goto(SITE+'/Student',wait_until='load',timeout=30000)
        # The loans are filled in by the page after it has loaded.
        try:await page.wait_for_selector("a[href^='javascript: Show(']",state='attached',timeout=15000)
        except Exception:pass
        student=await page.content()
        if urlsplit(page.url).path.casefold().startswith('/login') or signed_out(student):raise ValueError(SIGN_IN)
        loan=loan_id(student,cover)
        if not loan:raise ValueError('Udsendelsen er ikke udlånt til dig på mitcfu, så den kan ikke afspilles.')
        # Opening the loan, as a click on it does, puts its play button on the page.
        await page.click("a[href*=\"Show('"+loan+"')\"]",timeout=15000)
        try:await page.wait_for_selector("a[href^='javascript: OpenPlayer(']",state='attached',timeout=20000)
        except Exception:pass
        player=player_id(await page.content())
        if not player:raise ValueError('Udsendelsen kan ikke afspilles fra dit lån.')
        master=lambda response:'/playManifest/' in response.url or urlsplit(response.url).path.endswith('.m3u8')
        async with page.expect_response(master,timeout=40000) as waiting:
            await page.goto(SITE+'/Player/PopupPlayer/'+player+'?iframe=true',wait_until='domcontentloaded',timeout=30000)
        response=await waiting.value
        playlist,address=await response.text(),response.url
        # The player has named its subtitles; it is closed again right away, so the film is not played through.
        await page.goto('about:blank')
        # The subtitles are fetched with the student's session: only on the player's own site, a redirect one hop
        # at a time and checked first (not followed by the browser itself to wherever it leads).
        from lectio_core.lectio.reading_policy import guarded_get
        request=SiteRequest(context.request,address)
        async def fetch(target):
            reply=await guarded_get(request,target,timeout=30000)
            try:
                if not reply.ok:raise ValueError('Underteksterne kunne ikke hentes.')
                return await reply.text()
            finally:
                # Hundreds of pieces a film: their buffers were kept.
                dispose=getattr(reply,'dispose',None)
                if dispose is not None:await dispose()
        result=await hls_subtitles(fetch,playlist,address)
    finally:
        await page.close()
    saved=dict(number=number,url=url,text=film_text(result),language=result['language'],duration=result['duration'],
               notice='Udsendelsens egne undertekster er læst fra mitcfu; billedsiden er ikke læst.',fetched_at=datetime.now().astimezone().isoformat())
    cache.parent.mkdir(parents=True,exist_ok=True)
    from lectio_core.foundation.storage import atomic_json
    atomic_json(cache,saved,backup=False,durable=False)
    return saved


async def read_named_film(context,url,cache_dir):
    """A programme the task only names (search_address): found on mitcfu as the signed-in student and read as read_film
    does. What was found is kept too, so a programme once read needs no login again."""
    title,episode=named_film(url)
    if not title:raise ValueError('Linket er ikke en udsendelse på mitcfu.')
    from lectio_core.foundation.storage import atomic_json
    kept=Path(cache_dir)/('mitcfu-navn-'+hashlib.sha256(url.encode()).hexdigest()[:16]+'.json')
    try:
        film=json.loads(kept.read_text(encoding='utf-8'))
        if film.get('url')!=url or not film_key(SITE+'/MaterialeInfo/?faust='+str(film.get('number'))):film=None
    except (OSError,ValueError,AttributeError):film=None
    if film is None:
        page=await context.new_page()
        try:
            await page.goto(url,wait_until='domcontentloaded',timeout=30000)
            shown=await page.content()
            if urlsplit(page.url).path.casefold().startswith('/login') or signed_out(shown):raise ValueError(SIGN_IN)
            if not found_films(shown):
                # The hits may be filled in by the page after it has loaded.
                try:await page.wait_for_selector('#mitcfu-search-result h2.title',state='attached',timeout=10000)
                except Exception:pass
                shown=await page.content()
        finally:
            await page.close()
        film=dict(matching_film(found_films(shown),title,episode),url=url)
        kept.parent.mkdir(parents=True,exist_ok=True)
        atomic_json(kept,film,backup=False,durable=False)
    read=await read_film(context,SITE+'/MaterialeInfo/?faust='+film['number'],cache_dir)
    about=('MitCFU om udsendelsen: '+film['about']+'\n\n') if film.get('about') else ''
    return dict(read,text=film['name']+'\n\n'+about+read['text'])
