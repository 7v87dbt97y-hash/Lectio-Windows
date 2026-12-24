"""Every exam set shown in the same design: the 2026 edition's menu to the left and one page at a time.

The ministry has changed the look of its web versions several times since 2004. Here the pages of an older edition
are read out of its own files (its menu, and each page's own text, tables, pictures, films and links) and shown in
the same frame the app builds for sets without a web version. Nothing is rewritten: the words and files are the
set's own, only what surrounds them is new. The edition as it was stays in the set's hidden folder ".før-design",
so the pages can be made again from it. A 2026 edition and a page the app built itself are left as they are.

    python3 -m lectio_core.exams.exam_web_restyle
"""
import argparse
import html
import json
import os
import posixpath
import re
import shutil
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from bs4 import BeautifulSoup

from lectio_core.exams.exam_web_builder import GENERATOR, LOGO, SCRIPT, STYLE, _track, template_assets
from lectio_core.exams.exam_web_view import web_root

MARK = 'lectio-nyt-design'
BACKUP = '.før-design'
MISSING_FILM = 'Filmen findes ikke i denne udgave.'
FILMS = ('.mp4', '.m4v')
SOUNDS = ('.mp3', '.m4a')
# What the older pages need beside the built page's own style: their pictures and tables keep inside the page.
EXTRA_STYLE = '''
.doc img,.doc video,.doc svg,.doc canvas{max-width:100%;height:auto}
.doc table{width:auto}
.doc td,.doc th{border-color:#c9d3da}
.doc table:not([border]) td,.doc table:not([border]) th,.doc table[border="0"] td,.doc table[border="0"] th{border:0}
.doc iframe.side{width:100%;height:78vh;border:1px solid #d5d9dd;background:#fff}
.doc details{margin:0 0 14px;padding:10px 14px;background:#eef5f8}
.doc summary{cursor:pointer;font-weight:600}
.doc audio{display:block;width:100%;margin:0 0 14px}
.doc .samlet>div+div{margin-top:28px}
.doc td{vertical-align:top}
.doc{overflow-wrap:anywhere}
/* A narrow cell keeps its word whole: the "a)" in front of a choice is not broken into "a" over ")". */
.doc td,.doc th{overflow-wrap:break-word}
.doc a{word-break:break-word}
.doc [style*="nowrap"],.doc .nowrap,.doc [nowrap]{white-space:normal!important}
.doc *{font-family:inherit}
.doc h1,.doc h2,.doc h3,.doc h4{color:#000}
.doc.forside h1{color:#177EAB;font-family:"Bebas Neue","Arial Narrow",Impact,sans-serif}
.doc pre,.doc code{font-family:ui-monospace,Menlo,monospace}
.doc,.doc div,.doc span,.doc li,.doc a,.doc b,.doc strong,.doc i,.doc em,.doc u,.doc font,.doc label,.doc blockquote,.doc dd,.doc dt{font-size:16px;line-height:24px}
.doc td,.doc th,.doc td *,.doc th *{font-size:16px;line-height:22px}
.doc .lille,.doc .lille *{font-size:14.4px}
.doc .stor,.doc .stor *{font-size:22px;line-height:28px}
.doc h1,.doc h1 *,.doc h2,.doc h2 *{font-size:18.72px;line-height:24px;font-weight:700}
.doc h1,.doc h2{margin:22px 0 10px}
.doc h3,.doc h3 *,.doc h4,.doc h4 *{font-size:16px;line-height:24px;font-weight:700}
.doc h3,.doc h4{margin:18px 0 6px}
.doc h5,.doc h5 *,.doc h6,.doc h6 *{font-size:14.4px;line-height:22px;font-weight:400}
.doc h5,.doc h6{margin:6px 0}
.doc .titel,.doc .titel *{font-size:22px;line-height:28px;font-weight:700}
.doc .titel{margin:0 0 18px}
.doc h1 .lille,.doc h2 .lille,.doc h3 .lille,.doc .titel .lille{font-size:inherit}
.doc sup,.doc sub,.doc sup *,.doc sub *{font-size:11.5px;line-height:0}
.doc .pdf{font-size:16px}
.doc.forside p,.doc.forside p *{font-size:18px;line-height:28px}
.doc.forside h1,.doc.forside h1 *{font-size:90px;line-height:90px;font-weight:300}
.doc b,.doc strong,.doc b *,.doc strong *{font-weight:700}
.kode{display:block;padding:26px 12px 0;font-size:13px;color:#fff;text-align:center;overflow-wrap:anywhere}
'''
# A film link opens a player under itself; a second click closes it (as in exam_web_films).
TOGGLE = ('var a=this,v=a.nextSibling;if(v&&v.tagName=="VIDEO"){v.parentNode.removeChild(v)}else{v=document.createElement("video");'
          'v.controls=true;v.autoplay=true;v.src="%s";v.style.cssText="display:block;max-width:100%%;margin:8px 0;background:#000";'
          'a.parentNode.insertBefore(v,a.nextSibling)};return false')
def _js_text(value):
    """An address inside the toggle script's "…": a quote or backslash in it ended the string early."""
    return str(value).replace('\\', '\\\\').replace('"', '\\"').replace('<', '\\x3c')


# A link to one of the set's own saved pages (an article, a web page kept with the set) is shown inside the page,
# so the menu stays. Files and other sites are left to the app.
EXTRA_SCRIPT = '''
(function(){
 var MISSING='Filmen findes ikke i denne udgave.';
 function back(){var open=document.querySelector('.doc:not([hidden])');return '<p><a href="#" data-doc="'+(open&&open.id!=='side'?open.id:(document.getElementById('side').getAttribute('data-fra')||'forside'))+'">\\u2190 Tilbage</a></p>'}
 function shown(pane,from){pane.setAttribute('data-fra',from);var docs=document.querySelectorAll('.doc');for(var i=0;i<docs.length;i++)docs[i].hidden=docs[i]!==pane;window.scrollTo(0,0)}
 // The saved page's own words, pictures and links, without its scripts, styles and layout: it is set as the rest of the set.
 function tidy(body,address){
  var drop=body.querySelectorAll('script,style,link,meta,iframe,frame,frameset,form,input,select,button,noscript,base,title'),i;
  var film=body.querySelector('object,embed,applet')||/\\.(flv|asf|wmv|swf)\\b/i.test(body.innerHTML);
  for(i=0;i<drop.length;i++)drop[i].remove();
  var gone=body.querySelectorAll('object,embed,applet');for(i=0;i<gone.length;i++)gone[i].remove();
  var all=body.querySelectorAll('*');
  for(i=0;i<all.length;i++){var el=all[i],keep={href:1,src:1,alt:1,colspan:1,rowspan:1,controls:1,target:1},names=[];
   for(var k=0;k<el.attributes.length;k++)names.push(el.attributes[k].name);
   for(k=0;k<names.length;k++)if(!keep[names[k]])el.removeAttribute(names[k]);
   if(el.hasAttribute('src'))try{el.setAttribute('src',new URL(el.getAttribute('src'),address).href)}catch(e){}
   if(el.hasAttribute('href')&&/^\\s*(javascript|data|vbscript):/i.test(el.getAttribute('href')))el.removeAttribute('href');
   if(el.hasAttribute('href')&&!/^(#|javascript:|mailto:)/i.test(el.getAttribute('href')))try{el.setAttribute('href',new URL(el.getAttribute('href'),address).href)}catch(e){}
   if(el.tagName==='IMG')el.onerror=function(){this.remove()};
   if(el.tagName==='A'&&/\\.(flv|asf|wmv|swf)([?#]|$)/i.test(el.getAttribute('href')||'')){var note=document.createElement('span');note.textContent=el.textContent+' ('+MISSING+')';el.replaceWith(note)}
  }
  // A table the old page used to place columns side by side (it holds running text or other tables) is read from the
  // top down; a table of figures stays a table.
  var tables=[].slice.call(body.querySelectorAll('table')).reverse();
  for(i=0;i<tables.length;i++){
   var table=tables[i],cells=table.querySelectorAll('td,th'),layout=!!table.querySelector('table'),c;
   for(c=0;c<cells.length&&!layout;c++)if((cells[c].textContent||'').replace(/\\s+/g,' ').length>300||cells[c].querySelector('p,ul,ol,h1,h2,h3,div'))layout=true;
   if(!layout)continue;
   var flat=document.createElement('div');
   for(c=0;c<cells.length;c++){if(cells[c].closest('table')!==table)continue;if(!(cells[c].textContent||'').trim()&&!cells[c].querySelector('img,video,audio'))continue;var part=document.createElement('div');while(cells[c].firstChild)part.appendChild(cells[c].firstChild);flat.appendChild(part)}
   table.replaceWith(flat);
  }
  if(film&&!body.querySelector('video')){var p=document.createElement('p');p.textContent=MISSING;body.insertBefore(p,body.firstChild)}
  return body;
 }
 function decode(buffer){
  var bytes=new Uint8Array(buffer),head='';for(var i=0;i<Math.min(bytes.length,3000);i++)head+=String.fromCharCode(bytes[i]);
  var named=/charset\\s*=\\s*["']?([a-z0-9_-]+)/i.exec(head),order=named?[named[1],'utf-8','windows-1252']:['utf-8','windows-1252'];
  for(i=0;i<order.length;i++){try{var name=/^(iso-8859-1|latin-?1)$/i.test(order[i])?'windows-1252':order[i];return new TextDecoder(name,{fatal:true}).decode(bytes)}catch(e){}}
  return new TextDecoder('windows-1252').decode(bytes);
 }
 // A saved page built of frames (a menu, a banner and the text) is read as its text: the frame that says the most.
 function read(address,depth){
  return fetch(address).then(function(reply){if(!reply.ok)throw 0;return reply.arrayBuffer()}).then(function(buffer){
   var page=new DOMParser().parseFromString(decode(buffer),'text/html'),frames=page.querySelectorAll('frame[src]'),i,inner=[];
   if(frames.length){
    if(depth>2)throw 0;
    for(i=0;i<frames.length;i++){try{inner.push(read(new URL(frames[i].getAttribute('src'),address).href,depth+1).catch(function(){return null}))}catch(e){}}
    return Promise.all(inner).then(function(list){list=list.filter(Boolean);if(!list.length)throw 0;list.sort(function(a,b){return b.size-a.size});return list[0]});
   }
   if(!page.body)throw 0;
   var name=((page.querySelector('title')||{}).textContent||'').trim(),size=(page.body.textContent||'').replace(/\\s+/g,' ').length;
   return {name:name,size:size,body:tidy(page.body,address)};
  });
 }
 document.addEventListener('click',function(event){
  var link=event.target.closest&&event.target.closest('a[href]');if(!link||link.hasAttribute('data-doc'))return;
  var href=link.getAttribute('href')||'';if(!/\\.html?([?#].*)?$/i.test(href))return;
  var address;try{address=new URL(href,location.href)}catch(e){return}
  if(address.origin!==location.origin)return;
  event.preventDefault();event.stopImmediatePropagation();
  var pane=document.getElementById('side'),open=document.querySelector('.doc:not([hidden])'),from=open&&open.id!=='side'?open.id:(pane.getAttribute('data-fra')||'forside');
  var top='<p><a href="#" data-doc="'+from+'">\\u2190 Tilbage</a></p>';
  read(address.href,0).then(function(found){
   var name=found.name||link.textContent||'',body=found.body;
   pane.innerHTML=top;
   if(name.trim()&&!body.querySelector('h1,h2')){var title=document.createElement('h2');title.className='titel';title.textContent=name.trim().slice(0,160);pane.appendChild(title)}
   var first=body.querySelector('h1,h2');if(first)first.className='titel';
   while(body.firstChild)pane.appendChild(body.firstChild);
   shown(pane,from);
  }).catch(function(){
   pane.innerHTML=top+'<iframe class="side" src="'+address.href.replace(/"/g,'&quot;')+'"></iframe>';shown(pane,from);
  });
 },true);
})();
'''


def _text(raw):
    """A page's text in the encoding it says it is in; the oldest are ISO-8859-1 or Windows-1252."""
    head = raw[:2000].decode('latin-1').lower()
    named = re.search(r'charset\s*=\s*["\']?([a-z0-9_-]+)', head)
    for encoding in ([named[1]] if named else []) + ['utf-8', 'windows-1252']:
        try:
            return raw.decode('windows-1252' if encoding in ('iso-8859-1', 'latin-1', 'latin1') else encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode('latin-1')


def _plain(node):
    return ' '.join(BeautifulSoup(str(node), 'html.parser').get_text(' ').split())


class _Set:
    def __init__(self, folder):
        self.folder = folder
        self.media = {}
        for path in sorted(folder.rglob('*')):
            if path.is_file() and path.suffix.lower() in FILMS + SOUNDS and not any(part.startswith('.') for part in path.relative_to(folder).parts):
                self.media.setdefault(path.stem.lower(), path.relative_to(folder).as_posix())

    def film(self, name):
        """The set's film or sound for a name its page uses ("194064_assignment_1")."""
        return self.media.get(Path(unquote(str(name))).stem.lower()) or self.media.get(str(name).lower())

    def clean(self, markup, base='', pages=None):
        """One page's own content, made to work in the new frame: links between the set's pages, films with an ordinary
        player, and addresses that hold when the page came from a folder of its own (base).

        Not a sanitizer: the set's own markup keeps its handlers (on* other than the onclick rewritten here, javascript:
        links, onclick with window.open). Its output is shown only in the sandboxed exam frame (Handler.exam_web:
        sandbox="allow-scripts", no origin of its own, web_csp, and an address with only the exam-web token), where the
        set's own script runs by design. Never put it into the app's page or a frame with the app's origin."""
        soup = BeautifulSoup(markup, 'html.parser')
        for node in soup.select('script,link,meta,title,noscript,base'):
            node.decompose()
        pages = pages or {}

        def address(value):
            """An address from a page in a folder, as it is from the set's first page."""
            value = str(value or '').strip()
            if not base or not value or value.startswith(('#', '/', 'data:')) or re.match(r'^[a-z][a-z0-9+.-]*:', value, re.I):
                return value
            parts = urlsplit(value.replace('\\', '/'))
            path = posixpath.normpath(posixpath.join(base, unquote(parts.path)))
            return quote(path) + ('?' + parts.query if parts.query else '') + ('#' + parts.fragment if parts.fragment else '')

        for node in soup.find_all(class_=True):
            # Names the old menu used to show and hide its entries: on a link inside a page they would hide the link.
            kept = [name for name in node.get('class') or [] if not re.match(r'(web-document-link|child-document-of-|noActiveRelation|parent-document|active$|activeParent)', name)]
            if kept:
                node['class'] = kept
            else:
                del node['class']
        for node in soup.find_all(True):
            for name in ('src', 'href', 'poster', 'background'):
                if node.has_attr(name):
                    node[name] = address(node[name])
            for name in [name for name in node.attrs if name.startswith('data-mce-') or name in ('contenteditable', 'pbyg-data-src-id', 'pbyg-data-href-id', 'pbyg-data-onclick-id')]:
                del node[name]

        # Headings are black in the 2026 edition: the colour an older edition gave its headings is not kept.
        for heading in soup.find_all(['h1', 'h2', 'h3', 'h4']):
            for node in [heading, *heading.find_all(True)]:
                if node.has_attr('style'):
                    kept = ';'.join(part for part in node['style'].split(';') if part.strip() and not re.match(r'\s*color\s*:', part, re.I))
                    if kept:
                        node['style'] = kept
                    else:
                        del node['style']
                if node.name == 'font':
                    node.attrs.pop('color', None)

        for node in soup.select('#zoom_controls'):
            node.decompose()  # the old page's own zoom buttons, which need its script
        def sized(node, percent):
            """The older pages set their own sizes in the text. The 2026 edition has three: its ordinary text, a smaller one
            (a source, a caption, a note) and a larger one (a lead). A size the page chose is one of those three."""
            name = 'lille' if percent < 92 else 'stor' if percent >= 125 else ''
            if name and node.name not in ('h1', 'h2', 'h3', 'h4'):
                node['class'] = [*(node.get('class') or []), name]

        held = []
        for node in soup.find_all('font'):
            node.attrs.pop('face', None)
            size = str(node.attrs.pop('size', '')).strip()
            if re.fullmatch(r'[+-]?\d', size):
                number = int(size) + (3 if size[0] in '+-' else 0)
                sized(node, 80 if number <= 2 else 130 if number >= 5 else 100)
        for node in soup.find_all(['big', 'small']):
            if node.name == 'small':
                sized(node, 80)
            node.name = 'span'
        for node in soup.find_all(style=True):
            # The typeface is the new design's, whatever an older page asked for.
            parts = [part.strip() for part in node['style'].split(';') if part.strip() and not re.match(r'font-family\s*:', part.strip(), re.I)]
            parts = [re.sub(r'^font\s*:.*$', '', part, flags=re.I) for part in parts]
            parts = [part for part in parts if part]
            for part in parts:
                size = re.match(r'font-size\s*:\s*([\d.]+)\s*(%|em|rem|px|pt)?', part, re.I)
                word = re.match(r'font-size\s*:\s*(x*-?small|smaller|x*-?large|larger)', part, re.I)
                if size:
                    unit = (size[2] or 'px').lower()
                    sized(node, float(size[1]) * {'%': 1, 'em': 100, 'rem': 100, 'px': 100 / 16, 'pt': 100 / 12}[unit])
                elif word:
                    sized(node, 80 if 'small' in word[1].lower() else 130)
            # Text the old page set large or bold as a heading is black, as headings are in the 2026 edition.
            if 'stor' in (node.get('class') or []) or any(re.match(r'font-weight\s*:\s*(bold|[6-9]00)', part, re.I) for part in parts):
                parts = [part for part in parts if not re.match(r'color\s*:', part, re.I)]
            # A height the old page fixed (a spacer, a row measured for another type) and a table squeezed to a sliver.
            if node.name not in ('img', 'video', 'audio', 'svg', 'canvas', 'iframe', 'object', 'embed'):
                parts = [part for part in parts if not re.match(r'(min-|max-)?height\s*:', part, re.I)]
            if node.name == 'table':
                parts = [part for part in parts if not re.match(r'width\s*:\s*(?:(?:[0-3]?\d(?:\.\d+)?)\s*%|(?:[01]?\d?\d(?:\.\d+)?)\s*px|0\b)', part, re.I)]
            # The size, the line height and the spacing of the words are the new design's.
            parts = [part for part in parts if not re.match(r'(font-size|line-height|letter-spacing|word-spacing)\s*:', part, re.I)]
            fixed = any(re.match(r'position\s*:\s*fixed', part, re.I) for part in parts)
            placed = fixed or any(re.match(r'position\s*:\s*absolute', part, re.I) for part in parts)
            if placed:
                # Laid over the page at a fixed spot in the old layout: here it stands in the page's own flow.
                parts = [part for part in parts if not re.match(r'(position|top|left|right|bottom|z-index)\s*:', part, re.I)]
            parts = [part for part in parts if not re.match(r'margin(-top|-left)?\s*:\s*-\d{2,}', part, re.I)]
            if parts:
                node['style'] = ';'.join(parts)
            else:
                del node['style']
            if fixed:
                # A text the old page held in view beside its questions: the page is one long page here, the text
                # first and the questions under it, with no pane that scrolls on its own.
                for inner in [node, *node.find_all(style=True)]:
                    kept = ';'.join(part for part in (inner.get('style') or '').split(';') if part.strip()
                                    and not re.match(r'\s*(overflow(-[xy])?|height|max-height)\s*:', part, re.I))
                    if kept:
                        inner['style'] = kept
                    elif inner.has_attr('style'):
                        del inner['style']
                held.append(node)

        for node in held:
            table = node.find_parent('table') if node.name in ('td', 'th') else None
            if table is None or table.parent is None:
                continue
            # The table only placed the text beside the questions: its cells follow each other down the page.
            page = soup.new_tag('div')
            page['class'] = 'samlet'
            for cell in table.find_all(['td', 'th']):
                if cell.find_parent('table') is not table:
                    continue
                if not cell.get_text(strip=True) and not cell.find(['img', 'video', 'audio', 'svg', 'table']):
                    continue
                part = soup.new_tag('div')
                for child in list(cell.contents):
                    part.append(child.extract())
                page.append(part)
            table.replace_with(page)

        def player(source, kind=None):
            tag = soup.new_tag('audio' if (kind or '').lower() == 'audio' or source.lower().endswith(SOUNDS) else 'video')
            tag['controls'] = ''
            tag['preload'] = 'metadata'
            tag['src'] = quote(source)
            return tag

        # The ministry's own players, which need its script: an ordinary player with the same film.
        for box in soup.select('.new-player, .video-player, .audio-player'):
            inner = box.find(['video', 'audio'])
            source = unquote(inner.get('src', '')) if inner and inner.get('src') else self.film(box.get('data-source', '')) or ''
            if source:
                title = box.select_one('.new-player-title')
                label = _plain(title) if title else ''
                box.replace_with(player(source, inner.name if inner else None))
        for media in soup.find_all(['video', 'audio']):
            media['controls'] = ''
            media['preload'] = 'metadata'
            for name in ('width', 'height', 'autoplay'):
                media.attrs.pop(name, None)
        for node in soup.find_all(attrs={'onclick': True}):
            action = node['onclick']
            page = re.search(r'funcLoadContent\(\s*["\']?(\d+)', action) or (re.search(r'funcLoadMenu\(\s*["\']?(\d+)', action))
            film = re.search(r'(?:Popup\.ShowVideo|funcLoadPlayer|funcLoadFlashPlayer)\(\s*(["\'])(.*?)\1', action)
            popup = re.search(r'funcLoadPopup\(\s*(["\'])(.*?)\1', action)
            if 'createElement("video")' in action:
                if node.get('href'):
                    node['onclick'] = TOGGLE % _js_text(node['href'])  # the film link from exam_web_films, with its address as it is from here
                continue
            if 'changeDocument' in action and node.get('data-document-id'):
                page = re.match(r'(\d+)', node['data-document-id'])
            if film and self.film(film[2]):
                source = quote(self.film(film[2]))
                del node['onclick']
                if source.lower().endswith(SOUNDS):
                    node.insert_after(player(unquote(source)))
                else:
                    node['href'] = source
                    node['onclick'] = TOGGLE % _js_text(source)
            elif popup:
                box = node if node.select_one('.popdiv') else soup.find(id=popup[2])
                content = box.select_one('.popdiv') if box else None
                if content:
                    title = box.select_one('.popdivTitle')
                    shown = soup.new_tag('details')
                    summary = soup.new_tag('summary')
                    summary.string = _plain(box.select_one('a') or title or box)[:120] or 'Vis'
                    shown.append(summary)
                    content.name = 'div'
                    content.attrs = {}
                    shown.append(content.extract())
                    box.replace_with(shown)
            elif page and ('d' + page[1]) in pages:
                del node['onclick']
                node['href'] = '#'
                node['data-doc'] = 'd' + page[1]
                node.attrs.pop('target', None)
            elif film:
                del node['onclick']
                note = soup.new_tag('span')
                note.string = node.get_text(' ', strip=True) + ' (' + MISSING_FILM + ')'
                node.replace_with(note)
            elif not re.search(r'window\.open\(', action):
                del node['onclick']
        # The smaller size is for a source, a caption or a note. A page whose own text the old edition set small
        # throughout is ordinary text here.
        for node in soup.find_all(class_='lille'):
            if len(node.get_text(' ', strip=True)) > 260:
                kept = [name for name in node['class'] if name != 'lille']
                if kept:
                    node['class'] = kept
                else:
                    del node['class']
        for node in soup.find_all(['table', 'tr', 'td', 'th', 'div']):
            node.attrs.pop('height', None)
        # Rows of empty lines held the old layout apart: two are a paragraph's distance, and none are needed at the end.
        for br in soup.find_all('br'):
            run, node = [br], br.next_sibling
            while node is not None and ((getattr(node, 'name', None) == 'br') or (isinstance(node, str) and not node.strip())):
                if getattr(node, 'name', None) == 'br':
                    run.append(node)
                node = node.next_sibling
            for extra in run[2:]:
                extra.extract()
        while True:
            last = next((node for node in reversed(soup.contents) if not (isinstance(node, str) and not node.strip())), None)
            if last is not None and (getattr(last, 'name', None) == 'br' or (getattr(last, 'name', None) in ('p', 'div') and not last.get_text(strip=True) and not last.find(True))):
                last.extract()
            else:
                break
        # The page's title is set as the 2026 edition sets its titles; the headings under it are smaller.
        for heading in soup.find_all(['h1', 'h2']):
            if heading.get_text(strip=True):
                heading['class'] = [*(heading.get('class') or []), 'titel']
                break
        # A film the set has no copy of: the words stay, and say that the film is not here, instead of a dead link.
        for link in soup.find_all('a', href=True):
            if re.search(r'\.(flv|asf|wmv|swf)([?#]|$)', link['href'], re.I) and 'createElement("video")' not in (link.get('onclick') or ''):
                note = soup.new_tag('span')
                note.string = link.get_text(' ', strip=True) + ' (' + MISSING_FILM + ')'
                link.replace_with(note)
        for link in soup.find_all('a', href=True):
            # A link to a page that only held the old Flash player for such a film.
            target = link['href'].split('#')[0].split('?')[0]
            if re.search(r'\.html?$', target, re.I) and not re.match(r'[a-z][a-z0-9+.-]*:|/', target, re.I):
                page = self.folder / unquote(target)
                try:
                    if page.resolve().is_relative_to(self.folder.resolve()) and page.is_file() and page.stat().st_size < 30000:
                        text = page.read_bytes().decode('latin-1')
                        if re.search(r'flvPath=|\.swf\b|x-shockwave-flash', text, re.I) and '<video' not in text.lower():
                            note = soup.new_tag('span')
                            note.string = link.get_text(' ', strip=True) + ' (' + MISSING_FILM + ')'
                            link.replace_with(note)
                except OSError:
                    pass
        for box in soup.find_all(['object', 'embed']):
            if re.search(r'\.(flv|swf|asf|wmv)', str(box), re.I):
                note = soup.new_tag('p')
                note.string = MISSING_FILM
                box.replace_with(note)
        # A link to one of the set's pages by its own file ("../opg160/frameset.html") goes to that page here.
        for link in soup.find_all('a', href=True):
            target = pages.get(posixpath.normpath(unquote(link['href'].split('#')[0].split('?')[0]))) if link['href'].split('#')[0] else None
            if target and not link.has_attr('data-doc'):
                link['href'] = '#'
                link['data-doc'] = target
                link.attrs.pop('target', None)
                link.attrs.pop('onclick', None)
        return str(soup)


_RULE = re.compile(r'([^{}@]+)\{([^{}]*)\}')
# Names that belong to the old frame around the pages, not to what is in them.
_FRAME = re.compile(r'skabelon|web-document|wrapper|menu|PAGE\b|frontpage|new-player|popup|blanket|tooltip|ui-|tox|mce|draggable|logo|top\b|main\b', re.I)


def content_style(folder, used, sheets=()):
    """The older edition's own rules for the classes its pages use (a picture's caption, a framed box, a hidden twin
    of a drawing), so what is in a page stands as it stood. Rules for the old frame, for ids and for whole kinds of
    element are left out, and so is the choice of typeface: that is the new design's."""
    if not used:
        return ''
    rules, size = [], 0
    files = sorted(path for path in folder.rglob('*.css') if not any(part.startswith('.') for part in path.relative_to(folder).parts)
                   and not re.search(r'jquery|video-player|audio-player|print', path.name, re.I))
    for path in files:
        base = path.parent.relative_to(folder).as_posix()
        text = re.sub(r'/\*.*?\*/', '', _text(path.read_bytes()), flags=re.S)
        text = re.sub(r'@(media|supports|font-face|keyframes|-webkit-keyframes|import|charset)[^{;]*(\{(?:[^{}]|\{[^{}]*\})*\}|;)', '', text)
        for selectors, body in _RULE.findall(text):
            kept = []
            for selector in selectors.split(','):
                selector = ' '.join(selector.split())
                names = set(re.findall(r'\.(-?[_a-zA-Z][\w-]*)', selector))
                if names and names <= used and '#' not in selector and not _FRAME.search(selector) and not re.match(r'(html|body)\b', selector):
                    kept.append('.doc ' + selector)
            # How the words are set (typeface, size, colour, line height) is the new design's; where things stand is the page's.
            declarations = [part.strip() for part in body.split(';') if part.strip() and not re.match(r'(font-family|font|font-size|line-height|color|letter-spacing)\s*:', part.strip(), re.I)]
            if not kept or not declarations:
                continue
            rule = ','.join(kept) + '{' + ';'.join(declarations) + '}'
            rule = re.sub(r'url\(\s*["\']?(?!data:|https?:|/)([^"\')]+)["\']?\s*\)', lambda match: 'url(' + quote(posixpath.normpath(posixpath.join(base, match[1]))) + ')', rule)
            size += len(rule)
            if size > 60000:
                return '\n'.join(rules)
            rules.append(rule)
    return '\n'.join(rules)


def _web_documents(soup, kit):
    """2022-2025: the menu's links name the pages, and each page is a block of its own."""
    rows, known = [], {}
    for link in soup.select('a.web-document-link[data-document-id]'):
        ident = link['data-document-id']
        block = soup.find(id='web-document-' + ident)
        if block is None or ident in known:
            continue
        known[ident] = True
        rows.append(dict(id='d' + ident, title=_plain(link), parent=('d' + link['data-parent-document-id']) if link.get('data-parent-document-id') else '',
                         node=block, front='frontpage-web-document' in (block.get('class') or [])))
    for block in soup.select('div.web-document'):
        ident = (block.get('id') or '').replace('web-document-', '')
        if ident and ident not in known:
            rows.append(dict(id='d' + ident, title='', parent='', node=block, front=False))
    pages = {row['id']: row['id'] for row in rows}
    return [dict(row, html=kit.clean(row['node'].decode_contents(), pages=pages)) for row in rows]


def _page_blocks(soup, kit):
    """2014-2024: every page is a block with its number, its place in the menu and its name there."""
    rows = []
    for block in soup.select('div.PAGE[data-id]'):
        parent = block.get('data-parentid', '0')
        rows.append(dict(id='d' + block['data-id'], title=_plain(BeautifulSoup(block.get('data-menutekst') or '', 'html.parser')).replace(' /', '/'),
                         parent='' if parent in ('', '0') else 'd' + parent, node=block, front=False))
    pages = {row['id']: row['id'] for row in rows}
    rows = [dict(row, html=kit.clean(row['node'].decode_contents(), pages=pages)) for row in rows]
    return _first_is_front(rows)


def _xml_pages(folder, kit):
    """2010-2014: the pages are kept in data/uvmXml.xml, each with its number, its place in the menu, its name and its content."""
    text = _text((folder / 'data/uvmXml.xml').read_bytes())
    rows = []
    for page in re.findall(r'<PAGE>(.*?)</PAGE>', text, re.S):
        field = lambda name: (re.search(rf'<{name}>(.*?)</{name}>', page, re.S) or [None, ''])[1]
        inner = lambda value: ''.join(re.findall(r'<!\[CDATA\[(.*?)\]\]>', value, re.S)) if '<![CDATA[' in value else value
        ident, parent = field('ID').strip(), field('PARENTID').strip()
        # The data file writes a quote as \\' in places; it is a quote.
        title, content = inner(field('TITLE')).replace("\\'", "'"), inner(field('CONTENT')).replace("\\'", "'")
        if ident:
            rows.append(dict(id='d' + ident, title=title, parent='' if parent in ('', '0') else 'd' + parent, content=content, front=False))
    pages = {row['id']: row['id'] for row in rows}
    result = []
    for row in rows:
        body = kit.clean(row['content'], pages=pages)
        name = BeautifulSoup(row['title'], 'html.parser')
        link = name.find('a', href=True)
        # A menu entry that is only a link to another site: the page says where it goes.
        if link and not _plain(body):
            body = f'<p><a href="{html.escape(link["href"])}" target="_blank" rel="noopener">{html.escape(_plain(name))}</a></p>'
        result.append(dict(id=row['id'], title=_plain(name), parent=row['parent'], html=body, front=False))
    return _first_is_front(result)


def _first_is_front(rows):
    """The first page of the menu is the set's front page, whatever the old edition called it ("Maj 2015", "Home",
    "Digital eksamensopgave med adgang til internettet"): a short page that names the subject and the day."""
    for row in rows:
        if row['title'] and not row['parent']:
            named = row['title'].casefold() in ('forside', 'front page', 'portada', 'frontpage', 'home')
            if named or (len(_plain(row['html'])) < 900 and not re.search(r'<(video|audio|table[^>]*border="[1-9])', row['html'])):
                row['front'] = True
                row['title'] = 'Forside'
            break
    return rows


def _titled(markup, title):
    """Every page begins with its title, set as the 2026 edition sets it. An older page that named itself in ordinary
    bold text (the framesets do) has that line as its title; a page that named nothing is named as the menu names it."""
    if re.search(r'<h[12]\b[^>]*class="[^"]*\btitel\b', markup) or not title:
        return markup
    soup = BeautifulSoup(markup, 'html.parser')
    key = lambda text: re.sub(r'[\W_]+', '', str(text).casefold())
    wanted = key(title)
    # The first words of the page, when they are the page's own name: they become the title instead of standing twice.
    for node in soup.find_all(string=True):
        text = node.strip()
        if not text:
            continue
        if node.find_parent('a') is not None:
            break  # a link is not a title: it stays where it is
        holder = node.parent if node.parent is not None and node.parent.name in ('b', 'strong', 'span', 'font', 'p', 'div', 'td', 'u', 'em', 'i') else None
        said = key(holder.get_text() if holder is not None and len(holder.get_text()) < 120 else text)
        if said and (said == wanted or wanted.endswith(said) or said.endswith(wanted)) and len(said) >= 3:
            if holder is not None and holder.name not in ('td', 'div') and key(holder.get_text()) == said:
                holder.decompose()
            else:
                node.extract()
        break
    heading = soup.new_tag('h2')
    heading['class'] = 'titel'
    heading.string = title
    soup.insert(0, heading)
    return str(soup)


def _front(subject, exam_set, original):
    """The front page as the 2026 editions have it: the subject, the day, and what else the set's own front page says."""
    esc = html.escape
    named = exam_set.get('title', '') if not re.match(r'^(skriftlig|mundtlig) eksamen$', exam_set.get('title', ''), re.I) else ''
    said = [esc(subject)] + ([esc(exam_set['date'])] if exam_set.get('date') else [])
    lines = [f'<h1>{esc(subject)}</h1>'] + ([f'<p>{esc(exam_set["date"])}</p>'] if exam_set.get('date') else []) + ([f'<p>EMNE: {esc(named)}</p>'] if named else [])
    soup = BeautifulSoup(original or '', 'html.parser')
    for node in soup.select('img,hr,script,style'):
        node.decompose()
    known = {' '.join(BeautifulSoup(text, 'html.parser').get_text().split()).casefold() for text in said} | {subject.casefold(), named.casefold()}
    for text in soup.get_text('\n').splitlines():
        text = ' '.join(text.split())
        if text and text.casefold() not in known and not re.fullmatch(r'[\W_]*', text):
            known.add(text.casefold())
            lines.append(f'<p>{esc(text)}</p>')
    return ''.join(lines)


def page(subject, exam_set, documents, assets, style=''):
    """The whole page: the menu to the left, the documents to the right, one shown at a time."""
    esc = html.escape
    institution, designation = _track(exam_set, subject)
    tops = [row for row in documents if row['title'] and not row['parent']]
    ids = {row['id'] for row in tops}
    menu = []
    for row in tops:
        children = [child for child in documents if child['title'] and child['parent'] == row['id']]
        inner = ''.join(f'<li><a href="#" data-doc="{child["id"]}">{esc(child["title"])}</a></li>' for child in children)
        menu.append(f'<li{" class=\"open\"" if row.get("front") else ""}><a href="#" data-doc="{row["id"]}"{" class=\"active\"" if row.get("front") else ""}>{esc(row["title"])}</a>' + (f'<ul>{inner}</ul>' if inner else '') + '</li>')
    # A page deeper in the menu than the new one goes, or under a page that has no name, is listed at the top level.
    for row in documents:
        if row['title'] and row['parent'] and row['parent'] not in ids:
            menu.append(f'<li><a href="#" data-doc="{row["id"]}">{esc(row["title"])}</a></li>')
    body = ''.join(f'<section class="doc{" forside" if row.get("front") else ""}" id="{row["id"]}"{"" if row.get("front") else " hidden"}>{row["html"]}</section>' for row in documents)
    logo = f'<img class="logo" src="assets/images/{LOGO}" alt="">' if any(asset.name == LOGO for asset in assets) else ''
    code = f'<span class="kode">{esc(exam_set["code"])}</span>' if exam_set.get('code') else ''
    return (f'<!DOCTYPE html><html lang="da"><head><meta charset="utf-8"><meta name="generator" content="{MARK}">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(exam_set.get("code") or exam_set.get("title", ""))}</title>'
            f'<style>{STYLE}{EXTRA_STYLE}{style}</style></head><body><div class="skabelon"><nav class="menu"><span class="institution">{esc(institution)}</span>'
            f'<span class="designation">{esc(designation)}</span><ul>{"".join(menu)}</ul>{code}</nav><main class="indhold">{logo}{body}<section class="doc" id="side" hidden></section></main></div>'
            f'<script>{EXTRA_SCRIPT}{SCRIPT}</script></body></html>')


def source(folder):
    """The set's first page as the ministry made it: the kept one, when the page has been made new before."""
    kept = folder / BACKUP / 'index.html'
    return kept if kept.is_file() else folder / 'index.html'


def restyle(root, subject, exam_set):
    """Shows one set in the new design. Returns the number of pages in its menu; 0 when the set is left as it is."""
    root = Path(root)
    folder = web_root(root, exam_set['id'])
    first = source(folder)
    if not first.is_file():
        return 0
    raw = first.read_bytes()
    text = _text(raw)
    if f'content="{GENERATOR}"' in text[:700] or (f'content="{MARK}"' in text[:700] and first.parent.name != BACKUP):
        return 0
    lower = text.lower()
    # The 2026 edition is the design itself.
    if 'web-document' in text and first.parent.name != BACKUP and (folder / 'assets/fonts/BebasNeue-Regular.ttf').is_file():
        return 0
    kit = _Set(folder)
    soup = BeautifulSoup(text, 'html.parser')
    if (folder / 'data/uvmXml.xml').is_file():
        documents = _xml_pages(folder, kit)
    elif soup.select_one('div.PAGE[data-id]'):
        documents = _page_blocks(soup, kit)
    elif soup.select_one('div.web-document'):
        documents = _web_documents(soup, kit)
    elif '<frameset' in lower:
        from lectio_core.exams.exam_web_frames import frame_pages
        documents = frame_pages(folder, kit)
    else:
        return 0
    documents = [row for row in documents if row['title'] or _plain(row['html']) or re.search(r'<(img|video|audio|iframe|svg|table)\b', row['html'])]
    # A page outside the menu that holds nothing but a heading (the old editions kept such spacers) is left out.
    documents = [row for row in documents if row['title'] or row.get('front') or _plain(re.sub(r'<h[1-4]\b.*?</h[1-4]>', '', row['html'], flags=re.S | re.I))
                 or re.search(r'<(img|video|audio|iframe|svg|table)\b', row['html'])]
    # Entries the old menu held that are no pages of the set: a row of dashes between groups, and the old site's own
    # "technical help" and "finish the test", which were about the old program.
    documents = [row for row in documents if not row['title'] or (re.search(r'\w', row['title'])
                 and row['title'].casefold().strip() not in ('teknisk hjælp', 'afslut opgaven', 'technical help', 'afslut opgave'))]
    if not any(row['title'] for row in documents):
        return 0
    # The same page listed twice in the old menu (the same name and the very same content) is one page.
    seen, twice = {}, {}
    for row in documents:
        mark = (row['title'].casefold(), row['html']) if row['title'] and _plain(row['html']) else None
        if mark and mark in seen:
            twice[row['id']] = seen[mark]
        elif mark:
            seen[mark] = row['id']
    if twice:
        documents = [row for row in documents if row['id'] not in twice]
        for row in documents:
            if row['parent'] in twice:
                row['parent'] = twice[row['parent']]
            for gone, kept in twice.items():
                row['html'] = row['html'].replace(f'data-doc="{gone}"', f'data-doc="{kept}"')
    folded = {}
    for row in documents:
        above = next((other for other in documents if other['id'] == row['parent']), None) if row['parent'] else None
        if above is None or not row['title']:
            continue
        soup = BeautifulSoup(row['html'], 'html.parser')
        links = soup.find_all('a', href=True)
        for link in links:
            link.extract()
        # Nothing on the page but links to files, under a page with the same name: the links stand on that page.
        if links and not _plain(str(soup)).strip() and row['title'].casefold() == above['title'].casefold() and _plain(above['html']):
            above['html'] += '<p>' + ' '.join(str(link) for link in links) + '</p>'
            folded[row['id']] = above['id']
    if folded:
        documents = [row for row in documents if row['id'] not in folded]
        for row in documents:
            for gone, kept in folded.items():
                row['html'] = row['html'].replace(f'data-doc="{gone}"', f'data-doc="{kept}"')
    for row in documents:
        children = [child for child in documents if child['title'] and child['parent'] == row['id']]
        if row['title'] and children and not _plain(row['html']) and not re.search(r'<(img|video|audio|iframe|svg|table)\b', row['html']):
            # A menu entry that only gathers other pages: it lists them, as the 2026 edition's "Bilag" does.
            row['html'] = ''.join(f'<p><a href="#" data-doc="{child["id"]}">{html.escape(child["title"])}</a></p>' for child in children)
    for row in documents:
        if not row.get('front'):
            row['html'] = _titled(row['html'], row['title'])
    front = next((row for row in documents if row.get('front')), None)
    if front is None:
        front = dict(id='forside', title='Forside', parent='', html='', front=True)
        documents.insert(0, front)
    front['html'] = _front(subject, exam_set, front['html'])
    assets = template_assets(root)
    for asset in assets:
        destination = folder / 'assets' / asset.parent.name / asset.name
        if not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(asset, destination)
    kept = folder / BACKUP / 'index.html'
    if not kept.exists():
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_bytes(raw)
    new = folder / '.index.ny'
    used = {name for row in documents for names in re.findall(r'class="([^"]*)"', row['html']) for name in names.split()}
    new.write_text(page(subject, exam_set, documents, assets, content_style(folder, used)), encoding='utf-8')
    os.replace(new, folder / 'index.html')
    return sum(1 for row in documents if row['title'])


def all_sets(root):
    root = Path(root)
    catalogue = json.loads((root / 'katalog.json').read_text(encoding='utf-8'))
    for subject in catalogue.get('subjects', []):
        for exam_set in subject.get('sets', []):
            yield subject['name'], exam_set
    try:
        extra = json.loads((root / 'web/ekstra.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        extra = []
    for entry in extra if isinstance(extra, list) else []:
        if isinstance(entry, dict) and isinstance(entry.get('set'), dict) and isinstance(entry.get('subject'), str):
            yield entry['subject'], entry['set']


def restyle_all(root, progress=print, only=None):
    done = {}
    for subject, exam_set in all_sets(root):
        if only and exam_set['id'] not in only:
            continue
        try:
            count = restyle(root, subject, exam_set)
        except Exception as error:
            progress(f"{subject} · {exam_set.get('title', '')}: kunne ikke laves om ({type(error).__name__}: {error})")
            continue
        if count:
            done[exam_set['id']] = count
            progress(f"{subject} · {exam_set.get('title', '')} ({exam_set.get('year', '')}): {count} sider i menuen")
    return done


def main():
    from lectio_core.exams.exam_library import default_root
    parser = argparse.ArgumentParser(description='Vis alle eksamenssæt i 2026-udgavens design.')
    parser.add_argument('--root', default=str(default_root()))
    parser.add_argument('sets', nargs='*', help='kun disse sæt (id)')
    args = parser.parse_args()
    print(len(restyle_all(args.root, only=set(args.sets) or None)), 'sæt vist i det nye design')


if __name__ == '__main__':
    main()
