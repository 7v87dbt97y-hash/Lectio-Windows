"""A visible browser window of its own for signing in to a material's site (Indstillinger → Kontekst).

The app's reading browser works hidden and closes any visible window as soon as it reads again, so a login page
opened there disappears before the student can use it. This window has its own profile and stays open until the
student is done. Its cookies are then handed to the reading browser, which reads the material signed in.
The app types nothing: the student signs in on the site itself.
"""
import asyncio
import json
import os
import re
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlsplit

from lectio_core.foundation.browser_runtime import chromium_missing, configure_browser_runtime, install_chromium, launch_options

# The Lectio session belongs to the reading browser alone; a Lectio cookie from this window must never replace it.
_KEPT_OUT=('lectio.dk',)


def transferable(cookies):
    """The cookies the reading browser may take over: everything but Lectio's own."""
    kept=[]
    for cookie in cookies or []:
        domain=str(cookie.get('domain') or '').lstrip('.').casefold()
        if not domain or any(domain==name or domain.endswith('.'+name) for name in _KEPT_OUT):continue
        kept.append(cookie)
    return kept


# The schools' own login services. A material's site signs the student in through them, and the reading browser passes
# through them again when the site's own login has ended, so their logins go along with the material's.
LOGIN_SERVICES=frozenset({'unilogin.dk','mitid.dk','nemlog-in.dk'})


# Public suffixes of two labels under which unrelated owners each have a name of their own (bbc.co.uk, one school's
# school.github.io). No public suffix list is at hand offline, so these are the common ones, from the Public Suffix
# List. native/MaterialLogin.swift has the same list (sharedSuffixes).
_SHARED_SUFFIXES=frozenset({
    'ac.uk','co.uk','gov.uk','ltd.uk','me.uk','net.uk','nhs.uk','org.uk','plc.uk','police.uk',
    'asn.au','com.au','edu.au','gov.au','id.au','net.au','org.au',
    'ac.nz','co.nz','govt.nz','net.nz','org.nz','school.nz',
    'ac.jp','co.jp','go.jp','ne.jp','or.jp',
    'com.br','edu.br','gov.br','net.br','org.br',
    'ac.za','co.za','gov.za','net.za','org.za',
    'ac.in','co.in','edu.in','gov.in','net.in','org.in',
    'ac.kr','co.kr','go.kr','ne.kr','or.kr',
    'com.cn','edu.cn','gov.cn','net.cn','org.cn',
    'com.hk','edu.hk','gov.hk','net.hk','org.hk',
    'com.sg','edu.sg','gov.sg','net.sg','org.sg',
    'com.tw','edu.tw','gov.tw','net.tw','org.tw',
    'com.mx','edu.mx','gob.mx','net.mx','org.mx',
    'com.ar','com.tr','edu.tr','gov.tr','org.tr',
    'ac.il','co.il','gov.il','org.il',
    'com.es','edu.es','gob.es','org.es',
    'com.pl','net.pl','org.pl',
    'ac.at','co.at','gv.at','or.at',
    'github.io','gitlab.io','readthedocs.io','netlify.app','vercel.app','web.app','pages.dev','workers.dev','fly.dev',
    'herokuapp.com','blogspot.com','appspot.com','firebaseapp.com','myshopify.com','onrender.com','glitch.me',
    'azurewebsites.net','cloudfront.net','cloudfunctions.net',
})


def _site(host):
    """The site a host or a cookie's domain belongs to, by its last two labels, or the last three under a shared public
    suffix: school.github.io and another owner's evil.github.io are two sites (native/MaterialLogin.swift site())."""
    labels=str(host or '').strip('.').casefold().split('.')
    return '.'.join(labels[-3:] if '.'.join(labels[-2:]) in _SHARED_SUFFIXES else labels[-2:])


def for_sites(cookies,*urls):
    """Only the cookies of the sites of these addresses and of the schools' login services. The login window reports
    what its cookie store holds for the sites it has been on, and a page decides some of those (a frame, a redirect)."""
    sites=set(LOGIN_SERVICES)
    for url in urls:
        try:host=urlsplit(str(url or '')).hostname or ''
        except ValueError:continue
        if '.' in host:sites.add(_site(host))
    return [cookie for cookie in cookies or [] if _site(cookie.get('domain')) in sites]


_FIELDS=('name','value','domain','path','expires','httpOnly','secure','sameSite')


def window_cookies(cookies):
    """The cookies the app's own login window reports (native/MaterialLogin.swift) as rows for a browser: each with a
    name, a domain and a path, an end date or -1 (ends with the session), and nothing else from the window."""
    rows=[]
    for cookie in cookies[:2000] if isinstance(cookies,list) else []:
        if not isinstance(cookie,dict) or not all(isinstance(cookie.get(key),str) and cookie.get(key) for key in ('name','domain','path')) or not isinstance(cookie.get('value'),str):continue
        row={key:cookie[key] for key in ('name','value','domain','path')}
        expires=cookie.get('expires');row['expires']=float(expires) if isinstance(expires,(int,float)) and not isinstance(expires,bool) and expires>0 else -1
        row.update(httpOnly=cookie.get('httpOnly') is True,secure=cookie.get('secure') is True)
        if cookie.get('sameSite') in ('Strict','Lax','None'):row['sameSite']=cookie['sameSite']
        rows.append(row)
    return rows
SESSION_KEPT=30*24*3600  # a login without an end date is tried for this long; the site itself decides when it has ended


def _still_valid(row,now):
    """Whether a kept login can still be valid: before its end date, or, without one (-1), saved within SESSION_KEPT."""
    expires=row.get('expires',-1)
    if not isinstance(expires,(int,float)):return False
    if expires!=-1:return expires>now
    try:return now-float(row.get('saved') or 0)<=SESSION_KEPT
    except (TypeError,ValueError):return False


def saved_cookies(path,now):
    """The material logins kept on this Mac that can still be valid, ready for a browser."""
    try:rows=json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError,ValueError):return []
    kept=[]
    for row in rows if isinstance(rows,list) else []:
        if not isinstance(row,dict) or not all(isinstance(row.get(k),str) for k in ('name','value','domain','path')):continue
        if _still_valid(row,now):kept.append({k:row[k] for k in _FIELDS if k in row})
    return transferable(kept)


def has_login(cookies,url):
    """Whether a login is kept for the site of this address (a cookie of the host or of a domain above it)."""
    try:host=(urlsplit(str(url or '')).hostname or '').casefold()
    except ValueError:return False
    if not host:return False
    for cookie in cookies or []:
        domain=str(cookie.get('domain') or '').lstrip('.').casefold()
        if domain and '.' in domain and (host==domain or host.endswith('.'+domain)):return True
    return False


# The same words the page looks for in a material's error (assets/ui/material-login-ask.js). "adgang" alone is not
# one of them: "Kontrollér adgang til netbogen" is a book page that did not load, and no login changes that.
_LOGIN_ERROR=re.compile(r'(?i)\blog(?:ge)?\s?ind?\b|login')


def asks_for_login(error):
    """Whether a material's error says that its site asks for login."""
    return bool(_LOGIN_ERROR.search(str(error or '')))


def own_login_site(url):
    """Whether the login window can sign in to this address. Lectio's own files follow the Lectio session,
    which the window never hands over (transferable)."""
    try:host=(urlsplit(str(url or '')).hostname or '').casefold()
    except ValueError:return False
    return bool(host) and not any(host==name or host.endswith('.'+name) for name in _KEPT_OUT)


def needs_login(link):
    """A material that could not be read because its site asks for login: an error saying so, and no text."""
    return bool(isinstance(link,dict) and str(link.get('url') or '').startswith('https://') and link.get('error')
                and asks_for_login(link['error']) and not str(link.get('text') or '').strip() and own_login_site(link['url']))


def login_materials(lesson):
    """The materials of a lesson that wait for login: [{url,title,host}], each address once."""
    found={}
    for link in (lesson or {}).get('links') or []:
        if needs_login(link) and link['url'] not in found:
            found[link['url']]=dict(url=link['url'],title=str(link.get('title') or 'Materialet'),host=urlsplit(link['url']).hostname or '')
    return list(found.values())


def with_read_materials(lesson,saved):
    """The lesson with each material that waited for login as the saved lesson has it now: read after the student
    signed in, failed for another reason, or taken off the lesson by the teacher. Without a saved lesson nothing changes."""
    if not saved or not login_materials(lesson):return lesson
    now={link.get('url'):link for link in saved.get('links') or [] if isinstance(link,dict)}
    links=[]
    for link in lesson.get('links') or []:
        if not needs_login(link):links.append(link)
        elif link['url'] in now:links.append(link if needs_login(now[link['url']]) else dict(now[link['url']]))
    return dict(lesson,links=links)


_SAVE_LOCK=threading.Lock()


def save_cookies(path,cookies,now):
    """Keep these logins for the next start of the app, on top of the ones already kept. Only this user can read the file."""
    with _SAVE_LOCK:  # two saves at once read the same old file, and one login was lost
        _save_cookies(Path(path),cookies,now)


def _save_cookies(path,cookies,now):
    merged={}
    try:old=json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError):old=[]
    fresh=[dict({k:c[k] for k in _FIELDS if k in c},saved=now) for c in transferable(cookies)]
    for row in [r for r in (old if isinstance(old,list) else []) if isinstance(r,dict)]+fresh:
        # The same rule as saved_cookies: an ended login, also one without an end date, does not stay on disk.
        if _still_valid(row,now):merged[(row.get('name'),row.get('domain'),row.get('path'))]=row
    path.parent.mkdir(parents=True,exist_ok=True)
    # A file of its own for each save (mkstemp: only this user can read it), put in place whole.
    descriptor,temporary=tempfile.mkstemp(dir=path.parent,prefix=path.name+'.',suffix='.tmp')
    try:
        with os.fdopen(descriptor,'w',encoding='utf-8') as handle:json.dump(list(merged.values()),handle)
        os.replace(temporary,path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True);raise


LOGIN_ADDRESS=re.compile(r'(?i)/(?:log-?in|sign-?in|auth|sso|oauth|saml|unilogin|wayf)\w*(?:[/?#.]|$)')


class MaterialLogin:
    settle=1.5  # seconds a page gets before it is judged

    def __init__(self,profile,launch=None):
        self.profile=profile;self.launch=launch;self.lock=asyncio.Lock()
        self.pw=None;self.context=None;self.cookies=[]
        # Knowing when the student is signed in: where the login began, whether a login page has been passed, and what to do then.
        self.target='';self.passed_login=False;self.signed_in=None;self.done=None;self.finishing=False;self.presumed=set()
        # The materials shown since the login was last taken. The window's profile keeps every site it was ever on;
        # only these materials' sites and the login services' leave it (for_sites, as the app's own window does).
        self.opened=set()

    @property
    def open_now(self):return self.context is not None

    async def _launch(self):
        if self.launch:return await self.launch()
        from playwright.async_api import async_playwright
        self.profile.mkdir(parents=True,exist_ok=True,mode=0o700)
        configure_browser_runtime()
        if self.pw is not None:
            # The window was closed by hand: its driver is still running.
            try:await self.pw.stop()
            except Exception:pass
        self.pw=await async_playwright().start()
        try:return await self.pw.chromium.launch_persistent_context(str(self.profile),**launch_options(False))
        except Exception as exc:
            if not chromium_missing(exc):raise
            await asyncio.to_thread(install_chromium)
            return await self.pw.chromium.launch_persistent_context(str(self.profile),**launch_options(False))

    async def _remember(self):
        # After each page change: a window the student closes by hand still leaves its newest cookies here.
        context=self.context
        if context is None:return
        try:self.cookies=transferable(await context.cookies())
        except Exception:pass

    def _closed(self,context):
        if self.context is context:self.context=None

    async def _watch(self,page):
        """After a page change: has the student come back signed in? Then the window has done its job.

        The sign: a login page was passed (another site, like UNI-Login or MitID, or the site's own login address),
        the window is back on the material's site on an ordinary page, and that page is no login page (signed_in).
        """
        # The material this page change belongs to. open() for another material replaces it while this page is
        # being judged below (up to 9.5 s); the old page must then never finish that login (its done closes the window).
        # The same material opened again is still this login: the page that is signed in finishes it.
        target=self.target
        await self._remember()
        if self.done is None or self.finishing or not target or self.target!=target:return
        try:
            address=urlsplit(page.url);home=(urlsplit(target).hostname or '').casefold()
            host=(address.hostname or '').casefold();login_address=bool(LOGIN_ADDRESS.search(address.path))
            if host and (host!=home or login_address):
                self.passed_login=True;return
            if not self.passed_login or host!=home:return
            # The page settles first: a site may show its front page for a moment before it knows who is signed in.
            await page.wait_for_load_state('domcontentloaded',timeout=8000)
            await asyncio.sleep(self.settle)
            if self.target!=target or page.is_closed() or urlsplit(page.url).hostname!=address.hostname or LOGIN_ADDRESS.search(urlsplit(page.url).path):return
            if self.signed_in is not None and not await self.signed_in(page):return
        except Exception:return
        if self.finishing or self.target!=target or self.done is None:return
        self.finishing=True;done=self.done
        try:
            await done()
            if self.done is done:self.done=None  # once per login: a later page change does not finish it again
        except Exception as exc:print('Loginvinduet kunne ikke afslutte selv:',str(exc).splitlines()[0] if str(exc) else type(exc).__name__,flush=True)
        finally:self.finishing=False

    def _follow(self,page):
        """Watch a page's changes once. A new page got two watchers (the context's and open's own), and a reused
        blank page one more for every material."""
        watched=self.__dict__.setdefault('_watched',set())
        if id(page) in watched:return
        watched.add(id(page));page.on('close',lambda *_:watched.discard(id(page)))
        page.on('framenavigated',lambda frame:asyncio.ensure_future(self._watch(page)) if frame==page.main_frame else None)

    async def open(self,url,signed_in=None,done=None):
        """Show the material's page in the login window, in front.

        done: called once when the student has signed in (see _watch); it normally takes the login and closes the window.
        signed_in(page): whether the page shown is past the login, by the reader's own rule for login pages.
        """
        async with self.lock:
            if self.context is None:
                context=await self._launch()
                self.context=context
                context.on('close',lambda *_:self._closed(context))
                # A login opened in a new tab or window (some sites do) is watched as well. Once per window:
                # the window lives on between materials, and _watch reads what is being waited for as it is now.
                context.on('page',self._follow)
            pages=[page for page in self.context.pages if page.url in ('','about:blank')]
            page=pages[0] if pages else await self.context.new_page()
            self.target=url;self.passed_login=False;self.signed_in=signed_in;self.done=done;self.opened.add(url)
            self._follow(page)
            try:await page.goto(url,wait_until='domcontentloaded',timeout=25000)
            finally:
                try:await page.bring_to_front()
                except Exception:pass
            # The window keeps its own profile: a student who is still signed in there has nothing to do,
            # so the page that opens is judged as if a login had just been passed. Once per material: when the
            # material still cannot be read afterwards, the window must stay open the next time.
            if done is not None and signed_in is not None and url not in self.presumed:
                self.presumed.add(url);self.passed_login=True
                asyncio.ensure_future(self._watch(page))

    async def take(self):
        """The cookies gathered in the login window for the materials it showed, once; the window is closed."""
        async with self.lock:
            await self._remember()
            context,self.context=self.context,None
            if context is not None:
                try:await context.close()
                except Exception:pass
            if self.pw is not None:
                try:await self.pw.stop()
                except Exception:pass
                self.pw=None
            cookies,self.cookies=self.cookies,[]
            opened,self.opened=self.opened,set()
            return for_sites(cookies,*opened)
