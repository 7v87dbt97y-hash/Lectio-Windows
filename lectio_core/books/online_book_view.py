"""Account-local, passive copies of the exact assigned iBog pages.

Only reading markup and bounded book images are copied. Scripts, forms and
interactive submission controls never enter the app's document.
"""
import base64
import asyncio
import hashlib
from functools import lru_cache
from html import escape,unescape
import re
import struct
from pathlib import Path
from urllib.parse import urlsplit

from lectio_core.tasks.online_assignments import is_media_credit
from lectio_core.foundation.storage import atomic_bytes,atomic_json,load_json
from lectio_core.books.book_boxes import kept_boxes
from lectio_core.books.book_hosts import SYSTIME, IBOG_PUBLISHERS
from lectio_core.foundation.browser_runtime import CAPTURE_SCALE

# Publisher domains and the image CDNs their book pages load figures from.
IMAGE_DOMAINS=(SYSTIME,'systime.com','ibog.dk',*IBOG_PUBLISHERS,'cloudfront.net','amazonaws.com','imgix.net')

VIEW_SCRIPT=r'''root => {
 const esc=s=>String(s||'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const allowed=new Set('article section div p span h1 h2 h3 h4 h5 h6 ul ol li table thead tbody tfoot tr th td blockquote figure figcaption strong em b i u sub sup br hr details summary'.split(' '));
 const blocked=new Set('SCRIPT STYLE FORM INPUT TEXTAREA SELECT BUTTON NAV NOSCRIPT TEMPLATE SVG CANVAS AUDIO VIDEO IFRAME'.split(' '));
 const images=[];let pictures=0;
 // A mathematics book sets every formula as a small picture with its LaTeX as text: they are counted for themselves, or
 // the first 24 symbols of a page took the place of the formula it is about.
 const formula=n=>/\\[a-zA-Z]|[=^_]|^(?!\p{L}{2,}$).{1,6}$/u.test(n.alt||'')&&n.getBoundingClientRect().height<=80;
 // In document order a label heading ("Illustration 16.3: Servicepakken") names the next image
 // after it, however deep that image is nested, unless another image comes first.
 const labelled=new Map(),labelPattern=/^(?:illustration|figur|figure|tabel|table|model|diagram|graf)\s+\d/i;
 {let pending='';for(const el of root.querySelectorAll('h3,h4,h5,h6,img')){
   if(el.tagName==='IMG'){if(formula(el))continue;if(pending)labelled.set(el,pending);pending=''}
   else{const t=(el.innerText||'').trim();pending=labelPattern.test(t)?t.split('\n')[0]:''}}}
 function walk(n){
  if(n.nodeType===3)return esc(n.textContent);
  // An embedded YouTube video becomes a video card that links to the video.
  if(n.nodeType===1&&n.tagName==='IFRAME'){
   const m=String(n.src||'').match(/(?:youtube(?:-nocookie)?\.com\/embed\/|youtu\.be\/)([\w-]{6,20})/);
   return m?'<a class="ibog-video" data-ibog-link href="https://www.youtube.com/watch?v='+m[1]+'">'+esc(n.title&&!/^(embed|video|youtube|youtube video player)$/i.test(n.title.trim())?n.title:'Video på YouTube')+'</a>':'';
  }
  if(n.nodeType!==1||blocked.has(n.tagName)||n.hidden||n.getAttribute('aria-hidden')==='true')return '';
  const style=getComputedStyle(n);if(style.display==='none'||style.visibility==='hidden')return '';
  if(n.tagName==='IMG'){
   // A picture further down the page loads when it is scrolled to: then its address is still in the data attributes.
   const lazy=n.dataset.src||n.dataset.lazySrc||n.dataset.original||(n.getAttribute('srcset')||n.dataset.srcset||'').trim().split(/\s+/)[0]||'';
   const src=n.currentSrc||n.src||(lazy?(()=>{try{return new URL(lazy,location.href).href}catch{return ''}})():'');const small=formula(n);if(!src||(small?images.length>=300:pictures>=24))return '';if(!small)pictures++;
   // The figure's own caption ("Illustration 16.3: Servicepakken") names it, so a task can refer to it.
   // iBog puts the label as a heading right before the figure; a heading after it labels the next one.
   const label=/^(?:illustration|figur|figure|tabel|table|model|diagram|graf)\s+\d/i,box=n.closest('figure,p,div')||n.parentElement;
   const before=box?.previousElementSibling,after=box?.nextElementSibling,text=el=>(el?.innerText||'').trim();
   let caption='';
   if(labelled.has(n))caption=labelled.get(n);
   else if(before&&/^H[4-6]$/.test(before.tagName)&&label.test(text(before)))caption=text(before);
   else if(text(n.closest('figure')?.querySelector('figcaption')))caption=text(n.closest('figure').querySelector('figcaption'));
   else if(after&&!/^H[1-6]$/.test(after.tagName)&&!after.querySelector('img')&&label.test(text(after)))caption=text(after);
   const i=images.push({url:src,alt:n.alt||'',caption:caption.trim().split('\n')[0].slice(0,160)})-1;
   return '<img src="__IBOG_IMG_'+i+'__" alt="'+esc(n.alt)+'" loading="lazy">';
  }
  const content=Array.from(n.childNodes).map(walk).join('');const tag=n.tagName.toLowerCase();
  // A picture drawn as an element's background, as in the book's image sliders.
  const background=!content.trim()&&pictures<24&&(style.backgroundImage||'').match(/^url\(["']?(https:[^"')]+)["']?\)$/);
  if(background){pictures++;const i=images.push({url:background[1],alt:'',caption:''})-1;return '<img src="__IBOG_IMG_'+i+'__" alt="" loading="lazy">'}
  // Links in the text ("this word document", "exercise 1.2") stay links the reader can open.
  if(tag==='a'){const href=n.href||'';return /^https:\/\//.test(href)&&content.trim()?'<a data-ibog-link href="'+esc(href)+'">'+content+'</a>':content}
  if(!allowed.has(tag))return content;
  const attrs=(tag==='details'?' open':'')+(['td','th'].includes(tag)?['rowspan','colspan'].map(a=>{const v=String(n.getAttribute(a)||'');return /^\d{1,2}$/.test(v)?' '+a+'="'+v+'"':''}).join(''):'');
  return '<'+tag+attrs+'>'+content+(tag==='br'||tag==='hr'?'':'</'+tag+'>');
 }
 const heading=root.matches('h1,h2,h3,h4,h5,h6')?root:root.querySelector('h1,h2,h3,h4,h5,h6');
 const pageTitle=document.title.trim();
 const cover=document.querySelector('meta[property="og:image"]')?.content||document.querySelector('nav img[class*="cover"],aside img[class*="cover"],img.book-cover')?.src||'';
 return {html:walk(root),images,whole:1,text:root.innerText,title:(heading?.innerText||pageTitle.split(' | ')[0]).trim(),book:pageTitle.split(' | ').at(-1).trim(),cover};
}'''


# A formula is at most a few lines of text high; photographs and models are far higher.
FORMULA_MAX_HEIGHT=80


def looks_like_formula(path,record):
    """The books' formulas are low PNG pictures. Their height in points tells them from a model in the same format."""
    if record.get('mime')!='image/png':return False
    try:
        with open(path,'rb') as file:head=file.read(24)
        width,height=struct.unpack('>II',head[16:24])
    except (OSError,struct.error):return False
    return width>0 and height*(record.get('width') or width)/width<=FORMULA_MAX_HEIGHT


def has_text(node):
    if node is None:return False
    return bool((node.get_text() if hasattr(node,'get_text') else str(node)).strip())


# The page's markup came out of VIEW_SCRIPT, which runs inside the book page, where the page's own scripts can change
# what it sees. So the app's Python keeps only reading markup before the page is shown in the app's origin.
_READING_TAGS=frozenset('article section div p span h1 h2 h3 h4 h5 h6 ul ol li table thead tbody tfoot tr th td blockquote '
                        'figure figcaption strong em b i u sub sup br hr details summary a img small'.split())
_DROPPED_TAGS=frozenset('script style template iframe frame frameset object embed applet svg math form input button textarea '
                        'select option noscript link meta base audio video source track canvas dialog portal head title'.split())
_ASSET=re.compile(r'/assets/[A-Za-z0-9_-]{1,128}')  # UIAssets.put_file: the app's own asset store
_LINK_CLASSES=frozenset({'ibog-video'})
_PARAGRAPH_CLASSES=frozenset({'book-reading-footnote'})


def reading_markup_only(soup):
    """Remove everything but reading markup: no scripts, styles, frames, forms or event attributes; links only to
    https addresses and pictures only from the app's own asset store."""
    from bs4 import Comment,Declaration,Doctype,ProcessingInstruction,CData
    for node in soup.find_all(string=lambda value:isinstance(value,(Comment,Declaration,Doctype,ProcessingInstruction,CData))):node.extract()
    for tag in soup.find_all(True):
        if getattr(tag,'decomposed',False):continue
        name=(tag.name or '').lower()
        if name in _DROPPED_TAGS:tag.decompose();continue
        if name not in _READING_TAGS:tag.unwrap();continue
        kept={}
        if name in ('td','th'):
            kept={key:str(tag[key]) for key in ('rowspan','colspan') if re.fullmatch(r'\d{1,2}',str(tag.get(key,'')))}
        elif name=='details' and tag.has_attr('open'):kept={'open':''}
        elif name=='a':
            href=str(tag.get('href','')).strip()
            if not re.match(r'https://',href,re.I):tag.unwrap();continue
            classes=[c for c in (tag.get('class') or []) if c in _LINK_CLASSES]
            kept={'href':href,**({'data-ibog-link':''} if tag.has_attr('data-ibog-link') else {}),**({'class':classes} if classes else {})}
        elif name=='img':
            src=str(tag.get('src','')).strip()
            kept={key:str(tag[key]) for key in ('width','height') if re.fullmatch(r'\d{1,5}',str(tag.get(key,'')))}
            # Any other address is dropped; the picture stays in the layout without one.
            kept.update({'src':src} if _ASSET.fullmatch(src) else {},alt=str(tag.get('alt','')),loading='lazy')
            if tag.has_attr('data-formula'):kept['data-formula']=''
        elif name=='p':
            classes=[c for c in (tag.get('class') or []) if c in _PARAGRAPH_CLASSES]
            if classes:kept={'class':classes}
        elif name=='ol' and 'ibog-slides' in (tag.get('class') or []):kept={'class':['ibog-slides']}  # an interactive block's slides
        elif name=='figure' and tag.has_attr('data-ibog-anchor'):kept={'data-ibog-anchor':''}  # the linked block's place
        tag.attrs=kept
    return soup


def clean_reading_html(html):
    """Turn a copied iBog page into a calm, sectioned reading page.

    The publisher's markup carries its breadcrumb trail, an in-page contents
    list, figures wrapped in lists and many empty layout boxes. Only the
    reading content is kept, grouped under its own headings.
    """
    from bs4 import BeautifulSoup
    soup=reading_markup_only(BeautifulSoup(html or '','html.parser'))
    for tag in soup.find_all(['div','span','section','article']):tag.unwrap()
    # A formula in a sentence stays in the sentence. One alone on its line is a displayed equation and stays there.
    for image in soup.find_all('img',attrs={'data-formula':True}):
        del image['data-formula']
        if image.find_parent(['td','th']) or (not image.find_parent('figure') and (has_text(image.previous_sibling) or has_text(image.next_sibling))):
            image['class']='book-inline-formula'
    def empty(tag):return not tag.get_text(strip=True) and not tag.find(['img','table','hr','br'])
    for _ in range(4):
        # The publisher's empty previous/next arrows are links too; left in, they pull the title into a section.
        for tag in soup.find_all(['a','p','li','ul','ol','i','b','u','em','strong','figcaption','figure','blockquote','h1','h2','h3','h4','h5','h6','details','summary']):
            if tag.parent is not None and tag.name!='br' and empty(tag):tag.decompose()
    lists=lambda:[t for t in soup.find_all(['ul','ol']) if t.find_parent(['ul','ol']) is None]
    title=soup.find(['h1','h2'])
    # The publisher's breadcrumb trail is the list placed before the page title.
    for tag in lists():
        if title is not None and title in tag.find_all_next(['h1','h2']):tag.decompose()
    plain=lambda tag:' '.join(tag.get_text(' ',strip=True).split())
    headings={plain(h) for h in soup.find_all(['h3','h4'])}
    sections=[t for t in dict.fromkeys(plain(h) for h in soup.find_all('h3')) if t]
    def contents_menu(entries):
        box=soup.new_tag('details',attrs={'class':'ibog-toc'});label=soup.new_tag('summary',attrs={'class':'ibog-toc-label'})
        name=soup.new_tag('span');name.string='Sidens indhold';count=soup.new_tag('span',attrs={'class':'ibog-toc-count'});count.string=str(len(entries))
        label.append(name);label.append(count)
        listing=soup.new_tag('ol')
        for text in entries:
            row=soup.new_tag('li',attrs={'data-ibog-section':text});row.string=text;listing.append(row)
        box.append(label);box.append(listing);return box
    def jumps_on_page(tag):
        # Older books link their in-page list to boxes on the same page ("?id=547#c2284"), not only to its headings.
        links=[li.find('a',href=True) for li in tag.find_all('li',recursive=False)]
        targets={str(a['href']).split('#')[0] for a in links if a}
        return all(a and '#' in str(a['href']) for a in links) and len(targets)==1
    entries=sections if len(sections)>=2 else []
    for tag in lists():
        items=[plain(li) for li in tag.find_all('li',recursive=False)]
        if items and all(li.find(['figure','img']) for li in tag.find_all('li',recursive=False)):
            for li in tag.find_all('li',recursive=False):li.unwrap()
            tag.unwrap()
        elif len(items)>=2 and (set(items)<=headings or jumps_on_page(tag)) and title is not None and tag.find_previous(['h1','h2'])==title and not tag.find_previous(['h3','h4']):
            # The publisher shows only the first entries until "Vis flere": list every section of the
            # page instead, folded by default.
            entries=entries or sections or items;tag.decompose()
    if entries:
        # Every page with sections gets the same menu beside its title, also books and older pages
        # without the publisher's own list, or with the list placed after the introduction.
        menu=contents_menu(entries)
        if title is None:soup.insert(0,menu)
        else:
            top=title
            while top.parent is not None and top.parent is not soup:top=top.parent
            top.insert_after(menu)
    for figure in soup.find_all('figure'):
        label=figure.find_previous_sibling()
        if label is not None and label.name in ('h4','h5','h6') and re.match(r'(?i)(?:illustration|figur|tabel|model|graf|kort)\b',label.get_text(strip=True)):
            caption=soup.new_tag('p',attrs={'class':'ibog-figure-label'});caption.string=label.get_text(' ',strip=True)
            label.decompose();figure.insert(0,caption)
        for credit in figure.find_all(['p','figcaption']):
            if credit.parent is not None and re.match(r'(?i)(?:kilde|source)\s*:',credit.get_text(strip=True)):credit.decompose()
    # Photo credits ("Foto: iStockphoto.com/…") are not reading content, wherever the publisher puts them.
    for credit in soup.find_all(['p','figcaption','small','li']):
        if credit.parent is not None and not credit.find(['img','table']) and is_media_credit(' '.join(credit.get_text(' ',strip=True).split())):credit.decompose()
    for tag in soup.find_all(['figcaption','li','ul','ol']):
        if tag.parent is not None and empty(tag):tag.decompose()
    for link in soup.find_all('a'):
        href=str(link.get('href',''))
        if not href.startswith('https://'):link.unwrap();continue
        classes=[c for c in (link.get('class') or []) if c=='ibog-video']
        link.attrs={'href':href,'data-ibog-link':'',**({'class':classes} if classes else {})}
    page=soup.new_tag('div',attrs={'class':'ibog-page'});section=None
    for node in list(soup.contents):
        node=node.extract()
        if getattr(node,'name',None) in ('h3',):
            section=soup.new_tag('section',attrs={'class':'ibog-section'});page.append(section)
        if section is None and (getattr(node,'name',None) in ('h1','h2') or 'ibog-toc' in (getattr(node,'get',lambda *_:None)('class') or [])):
            page.append(node);continue
        if not getattr(node,'name',None) and not str(node).strip():continue
        if section is None:
            section=soup.new_tag('section',attrs={'class':'ibog-section ibog-intro'});page.append(section)
        section.append(node)
    # "Sidens indhold" sits beside the page title as a small menu; the sections follow below.
    toc=page.find('details',class_='ibog-toc',recursive=False)
    if toc is not None:
        head=soup.new_tag('div',attrs={'class':'ibog-head'});main=soup.new_tag('div',attrs={'class':'ibog-main'})
        for node in list(toc.find_previous_siblings())[::-1]:head.append(node.extract())
        for node in list(toc.find_next_siblings()):main.append(node.extract())
        toc.insert_before(head);head.append(toc.extract());page.append(main)
    return str(page)


def image_url_allowed(url):
    try:
        p=urlsplit(url);host=(p.hostname or '').lower()
        return p.scheme=='https' and not p.username and not p.password and p.port in (None,443) and any(host==s or host.endswith('.'+s) for s in IMAGE_DOMAINS)
    except ValueError:return False


class _BookImageHosts:
    """The reading browser's request, but every address must be a book image host. guarded_get asks it once per
    redirect hop, so a hop away from the books' hosts is refused before it is requested with the student's session."""
    def __init__(self,request):self.request=request
    async def get(self,url,**options):
        if not image_url_allowed(url):raise ValueError('Billedet sender videre til en adresse uden for bogens billedværter.')
        return await self.request.get(url,**options)


async def svg_as_png(context,raw):
    """Render an SVG figure to PNG in a scratch page, with its width in points; scripts in <img> never run.

    The browser takes it at CAPTURE_SCALE, so a formula of 47 points is 94 pixels and stays sharp shown at 47 points.
    """
    page=await context.new_page()
    try:
        source='data:image/svg+xml;base64,'+base64.b64encode(raw).decode()
        await page.set_content('<html><body style="margin:0;background:#fff"><img id="f" style="display:block;max-width:1600px" src="'+source+'"></body></html>')
        figure=page.locator('#f')
        await page.wait_for_function("()=>{const i=document.getElementById('f');return i&&i.complete&&i.naturalWidth>0}",timeout=8000)
        width=(await figure.bounding_box())['width']
        return await figure.screenshot(type='png'),round(width)
    except Exception:return None,None
    finally:await page.close()


_MENTIONS_PICTURE=re.compile(r'(?i)\b(?:billed\w*|foto\w*|illustration\w*|images?|pictures?|photos?|imágenes|imagen|fotos?)\b')


async def exercise_picture(target,root,text):
    """A picture of the exercise as it looks in the book, when its text points to pictures that could not be read out."""
    if not _MENTIONS_PICTURE.search(str(text or '')):return None
    try:raw=await target.screenshot(type='png',timeout=6000)
    except Exception:return None
    if not raw or len(raw)>4_000_000:return None
    root=Path(root);root.mkdir(parents=True,exist_ok=True,mode=0o700)
    path=root/(hashlib.sha256(raw).hexdigest()+'.png')
    # Named by its content: a half-written file was never written again. It is put in place whole.
    if not path.exists():atomic_bytes(path,raw,durable=False)
    return str(path)


_cached_reading_html=lru_cache(maxsize=64)(clean_reading_html)


def cut_short(view):
    """Whether a page was saved when only its first 24 pictures were, formulas and all: it is read again when it can be."""
    return bool(view) and len(view.get('images') or [])==24 and not view.get('whole')


def text_with_formulas(view):
    """The page's text with each formula where it stands, as its LaTeX: on the page they are pictures, so the saved text
    had holes ("standardafvigelsen er , hvor n er …"). The text as it was saved when the page has none."""
    text,html=str((view or {}).get('text') or ''),str((view or {}).get('html') or '')
    if len(re.findall(r'alt="[^"]*(?:\\[a-zA-Z]|[=^_])[^"]*"',html))<2:return text
    from bs4 import BeautifulSoup
    soup=BeautifulSoup(html,'html.parser')
    for image in soup.find_all('img'):
        alt=unescape(str(image.get('alt') or '')).strip()
        if re.search(r'\\[a-zA-Z]|[=^_]',alt) or 0<len(alt)<=6:image.replace_with(' '+alt+' ')
        else:image.decompose()
    for tag in soup.find_all(['p','li','h1','h2','h3','h4','h5','h6','tr','br','figcaption','div']):tag.append('\n')
    for tag in soup.find_all(['td','th']):tag.append(' | ')
    lines=[' '.join(line.split()).strip('| ') for line in soup.get_text().split('\n')]
    return re.sub(r'\n{3,}','\n\n','\n'.join(lines)).strip() or text


SHARP=1  # the page's drawn figures have been looked for in the book's larger size (OnlineBookViews.sharpen)


class OnlineBookViews:
    # Raise when the way book pages are read changes, so saved pages are read again.
    version=6  # 3: SVG figures kept as PNG · 4: "fokuspunktet herunder" boxes included · 5: lazy and background pictures · 6: pictures from the page's data
    def __init__(self,root):self.root=Path(root)
    def key(self,url):return hashlib.sha256(url.encode()).hexdigest()
    def get(self,url):
        value=load_json(self.root/(self.key(url)+'.json'),{})
        return value if value.get('version')==self.version and value.get('url')==url else None

    async def capture(self,page,target,url,cover_fallback=None,more_images=(),boxes=None):
        # Pictures further down load only when they come into view.
        try:await target.evaluate("n=>{n.scrollIntoView();n.querySelectorAll('img[loading=lazy]').forEach(i=>{i.loading='eager'})}");await page.wait_for_timeout(600)
        except Exception:pass
        view=await target.evaluate(VIEW_SCRIPT);view.update(url=url,version=self.version,id=self.key(url),capture_scale=CAPTURE_SCALE)
        if boxes is not None:view['boxes']=kept_boxes(boxes)  # book_boxes: the definitions and facts the book sets in a box
        # The pictures the page's data lists but its screen has not drawn, such as the rest of an image slider.
        drawn=len(view['images'])
        for row in more_images:
            if len(view['images'])<max(24,drawn+4) and row['url'] not in {image['url'] for image in view['images']}:
                view['html']+='<figure><img src="__IBOG_IMG_'+str(len(view['images']))+'__" alt="'+escape(row.get('alt') or '',quote=True)+'" loading="lazy"></figure>'
                view['images'].append(dict(url=row['url'],alt=row.get('alt') or '',caption=row.get('caption') or ''))
        self.root.mkdir(parents=True,exist_ok=True,mode=0o700)
        budget=12_000_000;records=[None]*len(view['images']);cover=None
        asked={}
        async def fetch(value):
            # The same symbol stands many times on a page: it is fetched once.
            if value not in asked or asked[value].done() and not asked[value].cancelled() and asked[value].exception() is None and asked[value].result() is None:asked[value]=asyncio.ensure_future(fetch_one(value))
            found=await asyncio.shield(asked[value])
            return dict(found) if found else None
        async def fetch_one(value):
            nonlocal budget
            if not image_url_allowed(value):return None
            response=None
            try:
                from lectio_core.lectio.reading_policy import guarded_get
                response=await guarded_get(_BookImageHosts(page.context.request),value,timeout=6000,max_redirects=3)
                if not response.ok or not image_url_allowed(response.url):return None
                raw=await response.body();mime=response.headers.get('content-type','').split(';')[0];width=None
                if mime=='image/svg+xml' and raw and len(raw)<=3_000_000:
                    # Books draw many models and graphs as SVG ("Illustration 19.5").
                    # Shown only as an image (no scripts) and saved as PNG like the rest.
                    raw,width=await svg_as_png(page.context,raw);mime='image/png' if raw else mime
                extension={'image/png':'.png','image/jpeg':'.jpg','image/webp':'.webp','image/gif':'.gif'}.get(mime)
                if not extension or not raw or len(raw)>min(4_000_000,budget):return None
                path=self.root/(hashlib.sha256(raw).hexdigest()+extension)
                if not path.exists():atomic_bytes(path,raw,durable=False)
                budget-=len(raw);return dict(path=path.name,mime=mime,**({'width':width} if width else {}))
            except Exception:return None
            finally:
                if response:await response.dispose()
        # Prefer the publisher's actual cover; the portal supplies it when the
        # chapter itself has no cover metadata.
        cover_url=view.pop('cover','')
        async def images():
            nonlocal cover
            slots=asyncio.Semaphore(4)
            async def one(i,row):
                async with slots:records[i]=await fetch(row['url'])
            async def front():
                nonlocal cover
                cover=await fetch(cover_url)
                if not cover and cover_fallback:
                    try:cover=await fetch(await asyncio.wait_for(cover_fallback(view['book']),timeout=6))
                    except Exception:pass
            await asyncio.gather(front(),*(one(i,row) for i,row in enumerate(view['images'])))
        try:await asyncio.wait_for(images(),timeout=15 if len(view['images'])<=24 else 40)
        except Exception:pass  # Text remains usable when a publisher image is slow.
        # A picture that did not come the first time (a slow publisher, several pages read at once) is asked for
        # once more, one at a time: a model the page shows must not be missing from the saved page for that.
        missed=[i for i,record in enumerate(records) if record is None and image_url_allowed(view['images'][i].get('url',''))][:8]
        if missed:
            async def again():
                for i in missed:records[i]=await fetch(view['images'][i]['url'])
            try:await asyncio.wait_for(again(),timeout=12)
            except Exception:pass
        # A picture this page was saved with before, and that could not be fetched this time, is kept: reading a
        # page again must never make it poorer. Only when the page has the same number of pictures as then.
        earlier=load_json(self.root/(view['id']+'.json'),{})
        kept=earlier.get('images') if isinstance(earlier,dict) and earlier.get('url')==url else None
        if isinstance(kept,list) and len(kept)==len(records):
            for i,old in enumerate(kept):
                if records[i] is None and isinstance(old,dict) and old.get('path') and (self.root/str(old['path'])).is_file():
                    records[i]={key:value for key,value in old.items() if key!='caption'}
        view['images']=[dict(record,caption=row.get('caption','')) if record else None for record,row in zip(records,view['images'])];view['cover']=cover
        atomic_json(self.root/(view['id']+'.json'),view)
        if any(row.get('large') for row in more_images):
            try:await asyncio.wait_for(self.sharpen(page.context.request,url,more_images),timeout=8)
            except Exception:pass  # The page's own size stands; Chat asks for the larger one when it shows the figure.
            return self.get(url) or view
        return view

    async def sharpen(self,request,url,pictures):
        """Put the book's larger copy of its drawn figures in the saved page (21.12.2026: a model was 650 pixels wide and
        blurred on the screen). pictures: section_images. A figure is known by its bytes, never by its name or place: only the
        saved picture that is the very file the book enlarges is replaced, and it is shown at the same size as before."""
        from lectio_core.lectio.reading_policy import guarded_get
        extensions={'image/png':'.png','image/jpeg':'.jpg','image/webp':'.webp','image/gif':'.gif'}
        async def fetch(address):
            if not image_url_allowed(address):return None
            response=await guarded_get(_BookImageHosts(request),address,timeout=6000,max_redirects=3)
            try:
                mime=response.headers.get('content-type','').split(';')[0]
                raw=await response.body() if response.ok and image_url_allowed(response.url) and mime in extensions else b''
                return (raw,mime) if raw and len(raw)<=4_000_000 else None
            finally:await response.dispose()
        view=self.get(url)
        if not view:return 0
        have={Path(record['path']).stem for record in view['images'] if record};larger={};complete=True
        slots=asyncio.Semaphore(3)
        async def one(row):
            nonlocal complete
            async with slots:
                try:
                    small=await fetch(row['url']);name=hashlib.sha256(small[0]).hexdigest() if small else ''
                    if not small:complete=False
                    if name not in have:return
                    big=await fetch(row['large'])
                    if not big:complete=False;return
                    path=self.root/(hashlib.sha256(big[0]).hexdigest()+extensions[big[1]])
                    if not path.exists():atomic_bytes(path,big[0],durable=False)
                    larger[name]=dict(path=path.name,mime=big[1],width=row['width'])
                except Exception:complete=False
        await asyncio.gather(*(one(row) for row in pictures if row.get('large')))
        view=self.get(url)  # As it is now: its boxes may have been kept meanwhile.
        if view and (larger or complete):
            view['images']=[dict(record,**larger[Path(record['path']).stem]) if record and Path(record['path']).stem in larger else record for record in view['images']]
            atomic_json(self.root/(view['id']+'.json'),dict(view,**({'sharp':SHARP} if complete else {})))
        return len(larger)

    def is_sharp(self,view):
        return view.get('sharp')==SHARP

    def keep_boxes(self,url,boxes):
        """The boxes of a page that was saved before they were kept with it."""
        view=self.get(url)
        if view:atomic_json(self.root/(view['id']+'.json'),dict(view,boxes=kept_boxes(boxes)))

    def mark_anchor(self,view,marker,pictures=(),slides=()):
        """Put the teacher's linked block back on the saved page: a marker where it sits and, for a block
        drawn by the book's scripts (an interactive exercise), a picture of it as it looks in the book."""
        html=view.get('html','')
        at=html.find(marker)
        if at<0:return view
        html=html.replace(marker,'',1)
        close=re.search(r'</h[1-6]>',html[at:])
        place=at+close.end() if close else at
        figure='<figure data-ibog-anchor="">'
        if isinstance(pictures,(bytes,bytearray)):pictures=[pictures]
        for number,picture in enumerate(pictures or []):
            # A photograph of the block comes with its width in points, since it holds twice as many pixels.
            picture,width=picture if isinstance(picture,tuple) else (picture,None)
            mime='image/png' if picture[:4]==b'\x89PNG' else 'image/webp' if picture[:4]==b'RIFF' else 'image/jpeg'
            path=self.root/(hashlib.sha256(picture).hexdigest()+{'image/png':'.png','image/webp':'.webp','image/jpeg':'.jpg'}[mime])
            # Named by its content and never written again: put in place whole (private, like the other pictures).
            if not path.exists():atomic_bytes(path,picture,durable=False)
            figure+='<img src="__IBOG_IMG_'+str(len(view['images']))+'__" alt="Den interaktive blok i iBogen, billede '+str(number+1)+'" loading="lazy">'
            view['images'].append(dict(path=path.name,mime=mime,caption='',**({'width':width} if width else {})))
        if slides:
            # The slideshow's slides, readable in the app: the first is its title, the rest its questions.
            figure+='<ol class="ibog-slides">'+''.join('<li>'+escape(str(text))+'</li>' for text in slides)+'</ol>'
        if not pictures and not slides:figure+='<hr>'
        view['html']=html[:place]+figure+'</figure>'+html[place:]
        view['text']=str(view.get('text','')).replace(marker,'',1)
        atomic_json(self.root/(view['id']+'.json'),view);return view

    def cover(self,view):
        record=view.get('cover')
        if not record:return ''
        path=(self.root/record['path']).resolve()
        if not path.is_relative_to(self.root.resolve()) or not path.is_file():return ''
        raw=path.read_bytes()
        return 'data:'+record['mime']+';base64,'+base64.b64encode(raw).decode() if len(raw)<=1_000_000 else ''

    def figures_outdated(self,url):
        """A page saved before figures were photographed at CAPTURE_SCALE: its formulas are blurred until it is read again."""
        view=self.get(url)
        return bool(view) and view.get('capture_scale')!=CAPTURE_SCALE and any(record and record.get('mime')=='image/png' for record in view['images'])
    def reading(self,url,asset_writer,cut=None):
        """cut(view) → the part of the page's markup to show; the whole page when it gives nothing."""
        view=self.get(url)
        if not view:return None
        html=cut and cut(view) or view['html']
        for i,record in enumerate(view['images']):
            marker='__IBOG_IMG_'+str(i)+'__'
            path=(self.root/record['path']).resolve() if record else None
            if path and path.is_relative_to(self.root.resolve()) and path.is_file():
                # A photographed figure is shown at its size in points, not at its size in pixels.
                html=html.replace('src="'+marker+'"','src="'+escape(asset_writer(record['mime'],path),quote=True)+'"'+(' width="'+str(int(record['width']))+'"' if record.get('width') else '')+(' data-formula=""' if looks_like_formula(path,record) else ''))
            else:html=re.sub(r'<img\b[^>]*src="'+marker+r'"[^>]*>','<p class="book-reading-footnote">En figur kunne ikke hentes. Se den i netbogen.</p>',html)
        return dict(matched=True,ready=True,source_mode='ibog',title=view['title'],book=view['book'],cover=self.cover(view),
            items=[dict(title=view['title'],book=view['book'],html=_cached_reading_html(html) if len(html)<=128_000 else clean_reading_html(html))],remaining=0)
