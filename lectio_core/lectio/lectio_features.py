"""Structured Lectio features rendered by the app, without embedding website HTML.

Only source-advertised links and opaque, short-lived form actions are accepted.
Hidden ASP.NET state remains on the backend; write requests are never retried.
"""
from __future__ import annotations

import ast
import asyncio
import base64
import copy
import hashlib
import html as html_escape
import json
import mimetypes
import re
import secrets
import time
from datetime import date, datetime
from pathlib import Path
from urllib.parse import parse_qs, parse_qsl, quote, unquote, urlencode, urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup

from lectio_core.lectio.lectio_navigation import safe_navigation_url
from lectio_core.lectio.lectio_requests import read_response
from lectio_core.foundation.public_errors import public_error
from lectio_core.foundation.storage import atomic_bytes, atomic_json

FEATURES = {
    'home': ('Fra skolen', 'forside.aspx'),
    'appointment': ('Privat aftale', 'privat_aftale.aspx'),
    'documents': ('Dokumenter', 'DokumentOversigt.aspx'),
    'loans': ('Bogudlån', 'BD/UserReservations.aspx'),
    'studyplan': ('Studieplan', 'studieplan.aspx?displaytype=ugeteksttabel'),
    'questionnaires': ('Spørgeskemaer', 'spoergeskema/spoergeskema_rapport.aspx'),
    'sps': ('SPS', 'Elev_SPS.aspx'),
    'profile': ('Lectio-profil', 'indstillinger/studentIndstillinger.aspx'),
    'studentcard': ('Studiekort', 'digitaltStudiekort.aspx'),
    'directory': ('Skolens kontakter', 'FindSkema.aspx?type=laerer'),
    'activity': ('Aktivitet', ''),
    'mainmenu': ('Hovedmenu', 'default.aspx'),
}
FEATURE_FORMAT_VERSION = 3
_TYPES = {'text', 'email', 'tel', 'number', 'date', 'time', 'checkbox', 'radio', 'file', 'url'}
_FILE_SUFFIXES = {'.doc', '.docx', '.pdf', '.xls', '.xlsx', '.ppt', '.pptx', '.txt', '.csv', '.zip', '.png', '.jpg', '.jpeg', '.gif', '.webp',
                  '.mp4', '.mov', '.mp3', '.m4a', '.wav'}
_POSTBACK = re.compile(r"__doPostBack\(\s*(['\"])((?:\\.|(?!\1).)*)\1\s*,\s*(['\"])((?:\\.|(?!\3).)*)\3\s*\)", re.S)
_DANGEROUS = re.compile(r'password|adgangskode|autologin|session|credential|getqrcodebtn', re.I)


def _id(*values):
    return hashlib.sha256('\x1f'.join(map(str, values)).encode()).hexdigest()[:20]


def _text(node):
    if node is None:return ''
    clone=BeautifulSoup(str(node),'html.parser')
    for icon in clone.select('script,style,.ls-fonticon,.material-icons,input,select,textarea'):
        icon.decompose()
    # Lectio underlines a button's shortcut letter in its own element: "Quiz" is one word, not "Q uiz".
    for letter in clone.select('.shortcutletter'):letter.unwrap()
    clone.smooth()
    return ' '.join(clone.get_text(' ',strip=True).replace('\xad','').split())


def _label(node, root):
    ident=node.get('id')
    explicit=root.find('label',attrs={'for':ident}) if ident else None
    if explicit:return _text(explicit)
    for key in ('aria-label','placeholder','title'):
        if node.get(key):return str(node[key]).strip()[:200]
    row=node.find_parent('tr')
    if row:
        heading=row.find('th',recursive=False) or row.find('td',recursive=False)
        if heading and not heading.find(lambda tag:tag is node):
            value=_text(heading).rstrip(': ')
            if value and len(value)<160:return value
    parent=node.find_parent('label')
    if parent:return _text(parent)
    sibling=node.find_next_sibling('label')
    if sibling:return _text(sibling)
    stem=re.sub(r'.*(?:Content\$|Content_)','',node.get('name',ident or 'Felt'))
    stem=re.sub(r'(?i)(?:txt|textbox|checkbox|dropdown|_tb|\$tb|_dd|\$dd)$','',stem)
    return re.sub(r'(?<=[a-zæøå])(?=[A-ZÆØÅ])',' ',stem).replace('_',' ').strip()[:120] or 'Felt'


def _postback(node):
    code=' '.join(str(node.get(key,'')) for key in ('href','onclick','onchange'))
    # WebForms commonly wraps a postback in setTimeout('...\'target\'...').
    code=code.replace("\\'", "'").replace('\\"','"')
    match=_POSTBACK.search(code)
    if match:
        try:
            target=ast.literal_eval(match[1]+match[2]+match[1]);argument=ast.literal_eval(match[3]+match[4]+match[3])
        except (ValueError,SyntaxError):return None
        if len(target)<=300 and len(argument)<=3000 and not re.search(r'[\x00-\x1f]',target+argument):return target,argument
    # The standard ASP.NET submit variant wraps its target in PostBackOptions.
    match=re.search(r"WebForm_PostBackOptions\(\s*(['\"])([^'\"]+)\1\s*,\s*(['\"])([^'\"]*)\3",code)
    if match:return match[2],match[4]
    return None


def _safe_url(value,base,school):
    if not isinstance(value,str) or not value or value.startswith(('#','javascript:')):return None
    return safe_navigation_url(urljoin(base,value),school)


def _safe_resource_url(value,base,school,*,file_only=True):
    """Validate source-advertised resources without rejecting encoded filenames.

    Page navigation stays stricter. Resource paths may contain spaces/Unicode,
    but never encoded separators, control characters or ambiguous double escapes.
    Authentication query values remain backend-only for an explicit QR request.
    """
    if not isinstance(value,str) or not value or len(value)>8192 or value!=value.strip() or re.search(r'[\x00-\x20\\]',value):return None
    try:
        parsed=urlsplit(urljoin(base,value))
        if (parsed.scheme!='https' or parsed.hostname not in {'www.lectio.dk','lectio.dk'}
                or parsed.username is not None or parsed.password is not None or parsed.port not in (None,443)):
            return None
        if re.search(r'%(?:2f|5c)',parsed.path,re.I):return None
        path=unquote(parsed.path,errors='strict')
        if (not path.startswith(f'/lectio/{school}/') or '%' in path or '\\' in path
                or re.search(r'[\x00-\x1f\x7f]',path) or any(part in {'.','..'} for part in path.split('/'))
                or re.search(r'(?:login|logout|autologin|completeLogin)',path,re.I)):
            return None
        query=parse_qsl(parsed.query,keep_blank_values=True,max_num_fields=100)
        if file_only and (any(re.search(r'session|autologin|password|credential|token',key,re.I) for key,_ in query)
                          or _kind(parsed.geturl())!='file'):return None
        return urlunsplit(('https','www.lectio.dk',quote(path,safe='/~!$&\'()*+,;=:@-._'),parsed.query,''))
    except (ValueError,TypeError,UnicodeError):return None


def _iso_date(value):
    if not isinstance(value,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value):raise ValueError('Vælg en gyldig dato.')
    try:return date.fromisoformat(value)
    except ValueError:raise ValueError('Vælg en gyldig dato.') from None


def _iso_time(value):
    if not isinstance(value,str) or not re.fullmatch(r'\d{2}:\d{2}',value):raise ValueError('Vælg et gyldigt tidspunkt.')
    try:return datetime.strptime(value,'%H:%M').time()
    except ValueError:raise ValueError('Vælg et gyldigt tidspunkt.') from None


def _source_date(value):
    for fmt in ('%d/%m-%Y','%d/%m/%Y','%d-%m-%Y','%Y-%m-%d','%d.%m.%Y'):
        try:return datetime.strptime(value,fmt).date().isoformat(),fmt
        except ValueError:pass
    raise ValueError('Lectios dato kunne ikke læses. Opdatér oplysningerne.')


def _feature_for_url(url,fallback):
    path=urlsplit(url).path.lower()
    for feature,(_,suffix) in FEATURES.items():
        if suffix and path.endswith('/'+urlsplit(suffix).path.lower()):return feature
    if '/studieplan/' in path:return 'studyplan'
    if '/spoergeskema/' in path:return 'questionnaires'
    return fallback


def _kind(url):
    path=urlsplit(url).path.lower()
    # A document a teacher has handed out is served from .../lc/<id>/res/<id>: a file, whatever its title is.
    if (Path(path).suffix.lower() in _FILE_SUFFIXES or re.search(r'dokumenthent|documentdownload|dokumentdownload',path)
            or re.search(r'/lc/\d+/res/\d+$',path)):
        return 'file'
    return 'page'


def _root(soup):
    return soup.select_one('#contenttable') or soup.select_one('#s_m_Content_Content') or soup.select_one('#s_m_Content') or soup.select_one('#aspnetForm')


def _disabled(node):
    return node.has_attr('disabled') or any(parent.has_attr('disabled') for parent in node.parents if parent.name in {'optgroup','fieldset'})


def _read_filter(feature,name):
    if re.fullmatch(r'(?:s\$)?m\$ChooseTerm\$term',name):return True
    patterns={
        'documents':r'searchJustThisFolderCb$',
        'loans':r'ShowActiveOnlyCB$',
        'studyplan':r'(?:Visningstype|KunaktuelleHold|showganttCB)$',
        'questionnaires':r'ShowOnlyAktu?lleCB$|ShowOnlyAktuelleCB$',
        'profile':r'ChooseTerm.*term$',
        'directory':r'(?:ShowOnlyAktulleCB|ShowOnlyCurrentShoolAfdelingCB)$',
    }
    return bool(feature in patterns and re.search(patterns[feature],name,re.I))


def _link(node,base,school,feature):
    href=node.get('href','')
    url=(_safe_resource_url(href,base,school) if _kind(urljoin(base,href))=='file' else _safe_url(href,base,school))
    label=_text(node) or str(node.get('title') or node.get('aria-label') or '').strip()
    if not label:
        icon=node.select_one('img[alt],img[title],[aria-label],[title]')
        if icon:label=str(icon.get('alt') or icon.get('title') or icon.get('aria-label') or '').strip()
    if url and not label and urlsplit(url).path.lower().endswith('/dokumentrediger.aspx'):label='Rediger dokument'
    if not url or not label:return None
    if urlsplit(url).path.lower().endswith('/elevaflevering.aspx') and re.fullmatch(r'\d+(?:[.,]\d+)*',label):label='Opgave '+label
    return dict(id=_id(url,label),label=label[:500],url=url,kind=_kind(url),feature=_feature_for_url(url,feature))


def _home_sections(root,url,school):
    sections=[]
    for island in root.select('section.lf-island'):
        content=island.select_one('.islandContent')
        if content is None:continue
        title=_text(island.select_one('.islandHeaderContainer')) or 'Fra skolen'
        links=[];seen=set()
        for node in content.select('a[href]'):
            link=_link(node,url,school,'home')
            if link and link['feature']!='studyplan' and link['id'] not in seen:links.append(link);seen.add(link['id'])
        tables=[]
        for table in content.find_all('table'):
            if table.find('table') is not None:continue
            parsed=_table(table,url,school,'home')
            if parsed:
                for row in parsed['rows']:
                    for cell in row['cells']:cell['links']=[link for link in cell['links'] if link['feature']!='studyplan']
                tables.append(parsed)
        clone=BeautifulSoup(str(content),'html.parser')
        for node in clone.select('table,script,style,input,select,textarea,a,img,.ls-fonticon,.material-icons'):node.decompose()
        text='\n'.join(line.strip() for line in clone.get_text('\n',strip=True).splitlines() if line.strip())
        if text or links or tables:sections.append(dict(title=title,text=text[:200000],links=links,tables=tables,images=[]))
    return sections


def _lines(node):
    """A cell's text with its line breaks kept: a teacher's description is written in lines and lists."""
    clone=BeautifulSoup(str(node),'html.parser')
    for junk in clone.select('script,style,.ls-fonticon,.material-icons,input,select,textarea'):junk.decompose()
    # The source's own line breaks are layout; only <br> and block elements break a line.
    for text in clone.find_all(string=True):text.replace_with(re.sub(r'\s+',' ',text))
    for br in clone.find_all('br'):br.replace_with('\n')
    for block in clone.find_all(['p','div','li','tr','h1','h2','h3','h4']):block.append('\n')
    lines=[' '.join(line.replace('\xad','').split()) for line in clone.get_text().split('\n')]
    return re.sub(r'\n{3,}','\n\n','\n'.join(lines)).strip()


def _course(root,url,school):
    """A course page (forloeb_vis) as what it is: its facts, the teacher's description and each lesson with what it had.

    Lectio's page is a print layout: every lesson repeats "Intet indhold", the lesson is written twice (wide and
    narrow screen) and the toolbar's buttons are part of the text. Only what says something is returned.
    """
    content=root.select_one('#phaseContent');overview=content.select_one('#overview') if content else None
    table=overview.find('table') if overview else None
    if table is None:return None,[]
    links=[];seen=set()
    def keep(node,label=''):
        link=_link(node,url,school,'studyplan')
        if link and label:link=dict(link,label=label[:500],id=_id(link['url'],label))
        if link and link['id'] not in seen:links.append(link);seen.add(link['id'])
        return link
    title=re.sub(r'^Forløb\s*-\s*','',_text(overview.select_one('.ls-section-title-heading')))
    facts=[];description=''
    for row in table.find_all('tr'):
        if row.find_parent('table') is not table:continue
        head=row.find('th',recursive=False);cell=row.find('td',recursive=False)
        if not head or not cell:continue
        label=_text(head).rstrip(':');value=_lines(cell);inner=cell.find('table')
        if not label or not value or re.fullmatch(r'Ikke angivet|Der er ingen data\W*',value):continue
        if label=='Forløbsbeskrivelse':description=value[:20000]
        elif inner:
            # "Skriftligt arbejde" is a small table: one line for each piece of work.
            rows=[' · '.join(filter(None,(_text(c) for c in r.find_all('td')))) for r in inner.find_all('tr')]
            facts.append(dict(label=label[:80],value='\n'.join(filter(None,rows))[:2000]))
        else:facts.append(dict(label=label[:80],value=(', '.join(filter(None,value.split('\n'))) if label=='Hold' else ' '.join(value.split()))[:2000]))
    lessons=[]
    for block in content.select('.ls-phase-activity[id^="ACC"]'):
        brick=block.select_one('a.s2skemabrik[href]')
        if brick is None:continue
        whole=_text(brick.select_one('.OnlyDesktop') or brick);tip=str(brick.get('data-tooltip',''))
        when=re.search(r'(\d{1,2})/(\d{1,2})-(\d{4}) (\d{1,2}:\d{2}) til (?:\d{1,2}/\d{1,2}-\d{4} )?(\d{1,2}:\d{2})',tip)
        day=''
        if when:
            try:day=date(int(when[3]),int(when[2]),int(when[1])).isoformat()
            except ValueError:pass
        module=re.search(r'\b(\d{1,2})\. modul\b',whole)
        heading=block.select_one('.ls-section-title-heading');note=heading.find_next_sibling('div') if heading else None
        link=keep(brick,whole)
        groups=[]
        for part in block.select('.ls-phase-activity-content > div'):
            name=_text(part.select_one('.ls-section-subgroup-heading'))
            if not name:continue
            items=[]
            for article in part.select('article'):
                own=[];outside=[]
                for anchor in article.select('a[href]'):
                    target=urlsplit(urljoin(url,anchor['href']))
                    if target.scheme in {'http','https'} and target.netloc.lower() not in {'www.lectio.dk','lectio.dk'}:
                        if target.scheme=='https' and _text(anchor):outside.append(dict(label=_text(anchor)[:300],url=urlunsplit(target)[:2000]))
                    else:
                        found=keep(anchor)
                        if found:own.append(found)
                shown={entry['label'] for entry in own+outside}
                head=next((_text(h) for h in article.find_all('h1') if _text(h)),'')
                clone=BeautifulSoup(str(article),'html.parser')
                for used in clone.select('h1,a'):used.decompose()
                item=dict(title='' if head in shown else head[:300],text=_lines(clone)[:4000],links=own,external=outside)
                if item['title'] or item['text'] or own or outside:items.append(item)
            if items:groups.append(dict(title=name[:80],items=items))
        lessons.append(dict(date=day,time=when[4]+'–'+when[5] if when else '',module=module[1]+'. modul' if module else '',
                            title=_text(brick.select_one('.s2skemabrik-std-title'))[:300],note=_lines(note)[:4000] if note else '',
                            link=link['id'] if link else '',groups=groups))
    return dict(title=title[:300],facts=facts,description=description,lessons=lessons),links


def _logical_cells(row):
    """Map physical cells onto their colspan-based logical column intervals."""
    result=[];column=0
    for cell in row.find_all(['th','td'],recursive=False):
        if set(cell.get('class',[]))&{'OnlyMobile','nodisplay'}:continue
        raw=str(cell.get('colspan','1'))
        span=int(raw) if raw.isdigit() and 1<=int(raw)<=100 else 1
        result.append((column,column+span,cell));column+=span
    return result


def _table(table,base,school,feature):
    rows=[r for r in table.find_all('tr') if r.find_parent('table') is table]
    def cells(row):
        return [c for c in row.find_all(['th','td'],recursive=False) if not set(c.get('class',[]))&{'OnlyMobile','nodisplay'}]
    if not rows:return None
    first=cells(rows[0]);header=first if first and all(c.name=='th' for c in first) else []
    columns=[_text(c) for c in header]
    result=[]
    for row in rows[1:] if header else rows:
        cols=cells(row)
        if not cols or all(c.name=='th' for c in cols):continue
        data=[]
        for cell in cols:
            links=[];seen=set()
            for node in cell.select('a[href]'):
                link=_link(node,base,school,feature)
                if link and link['id'] not in seen:links.append(link);seen.add(link['id'])
            data.append(dict(text=_text(cell),links=links))
        if any(c['text'] or c['links'] for c in data):
            entry=dict(cells=data)
            # The document list writes "on 18/11 5. modul"; the full date stands in the row's narrow-screen cell.
            stamp=row.select_one('.document-list-datetime') if feature=='documents' else None
            full=re.search(r'\d{1,2}/\d{1,2}-\d{4}',_text(stamp)) if stamp else None
            if full:entry['date']=full[0]
            result.append(entry)
    if not result and not columns:return None
    width=max([len(columns),*(len(r['cells']) for r in result)],default=0)
    if not columns:columns=['Felt','Oplysning'] if width==2 else ['' for _ in range(width)]
    # Empty-state rows deliberately keep their source message and colspan.
    return dict(columns=columns,rows=result[:1000],truncated=len(result)>1000)


def _form_fields(soup):
    form=soup.select_one('#aspnetForm') or soup.find('form')
    fields={}
    if not form:return fields
    for node in form.select('input[name],textarea[name],select[name]'):
        if node.has_attr('disabled'):continue
        name=node.get('name');typ=node.get('type','text').lower()
        if typ in {'submit','button','image','file','password','reset'}:continue
        if typ in {'checkbox','radio'} and not node.has_attr('checked'):continue
        if node.name=='textarea':value=node.get_text()
        elif node.name=='select':
            selected=node.select('option[selected]')
            if not selected:selected=node.select('option')[:1]
            values=[option.get('value',_text(option)) for option in selected]
            value=values if node.has_attr('multiple') else (values[0] if values else '')
        else:value=node.get('value','')
        fields[name]=value
    return fields


def _parse_page(html,feature,url,school):
    soup=html if isinstance(html,BeautifulSoup) else BeautifulSoup(html,'html.parser')
    root=_root(soup)
    if root is None or soup.select_one('input[type=password]'):
        raise ValueError('Lectio-oplysningerne kunne ikke læses. Kontrollér dit login og prøv igen.')
    form=soup.select_one('#aspnetForm') or soup.find('form')
    # POSTs can redirect into a source detail editor. Its own form action is
    # authoritative, and remains restricted to the same Lectio school.
    if form and form.get('action'):
        action_url=_safe_url(form['action'],url,school)
        if not action_url:raise ValueError('Lectios formular har en ukendt adresse.')
        url=action_url
    if root.select_one('.ls-studiekort'):
        feature='studentcard'
    elif urlsplit(url).path.lower().endswith('/privat_aftale.aspx'):
        feature='appointment'
    title_node=root.find(['h1','h2'])
    route_title={'kalender.aspx':'Skolens kalender','proevehold.aspx':'Eksamen','skemany.aspx':'Skema','skemadagsaendringer.aspx':'Dagens skemaændringer','skemaugeaendringer.aspx':'Ugens skemaændringer'}.get(Path(urlsplit(url).path).name.lower())
    title=_text(title_node) or route_title or FEATURES[feature][0]
    public=dict(feature=feature,url=url,title=title,format_version=FEATURE_FORMAT_VERSION,updated=datetime.now().astimezone().isoformat(),cached=False,error='',sections=[],fields=[],actions=[])
    fields={};actions={};seen_names=set()
    controls=list(root.select('input[name],select[name],textarea[name]'))
    controls.extend(node for node in soup.select('select[name]') if re.fullmatch(r'(?:s\$)?m\$ChooseTerm\$term',node['name']) and node not in controls)
    for node in controls:
        name=node.get('name','');typ=node.get('type','text').lower()
        if typ in {'hidden','password','submit','button','reset','image'} or _DANGEROUS.search(name):continue
        typ='textarea' if node.name=='textarea' else 'select' if node.name=='select' else typ
        if typ not in _TYPES|{'textarea','select'}:continue
        if name in seen_names and typ!='radio':continue
        seen_names.add(name);ident='field-'+_id(name)
        options=[];group=[];selected=None
        if typ=='select':
            options=[dict(value=o.get('value',_text(o)),label=_text(o),disabled=_disabled(o)) for o in node.select('option')]
            selected=node.select_one('option[selected]') or node.select_one('option')
            value=([o.get('value',_text(o)) for o in node.select('option[selected]')] if node.has_attr('multiple')
                   else selected.get('value',_text(selected)) if selected else '')
        elif typ=='checkbox':value=node.has_attr('checked')
        elif typ=='radio':
            group=root.find_all('input',attrs={'name':name,'type':'radio'})
            options=[dict(value=n.get('value',''),label=_label(n,root),disabled=_disabled(n)) for n in group]
            selected=next((n for n in group if n.has_attr('checked')),None)
            value=selected.get('value','') if selected else ''
            if selected is None:options.insert(0,dict(value='',label='Vælg svar',disabled=False))
            if ident in fields:continue
            typ='select'
        elif typ=='textarea':
            value=node.get_text()
            if re.search(r'(?is)<(?:p|div|br|span|strong|em|ul|ol|li|script|style)\b',value):
                content=BeautifulSoup(value,'html.parser')
                for unsafe in content.select('script,style'):unsafe.decompose()
                value=content.get_text('\n',strip=True)
        elif typ=='file':value=''
        else:value=node.get('value','')
        label=_label(node,root);readonly=node.has_attr('readonly') or _disabled(node)
        global_term=bool(re.fullmatch(r'(?:s\$)?m\$ChooseTerm\$term',name))
        if global_term:label='Skoleår'
        calendar_month=bool(urlsplit(url).path.lower().endswith('/kalender.aspx') and name=='monthdropdown' and 'UrlChangeMonth' in str(node.get('onchange','')))
        if calendar_month:label='Måned'
        if node.get('type','').lower()=='radio':readonly=all(_disabled(n) for n in group)
        if feature=='documents':
            if re.search(r'SearchTb',name,re.I):label='Søg i dokumenter'
            elif re.search(r'FolderSelect',name,re.I):label='Flyt til mappe'
        source_date_format=None;appointment_role=None
        if feature=='appointment':
            if re.search(r'titelTextBox\$tb$',name):label='Titel';appointment_role='title'
            elif re.search(r'commentTextBox\$tb$',name):label='Note';appointment_role='note'
            elif re.search(r'(?:start|end)dateCtrl\$_date\$tb$',name):
                value,source_date_format=_source_date(value);typ='date'
                appointment_role='startdate' if 'startdateCtrl' in name else 'enddate'
                label='Startdato' if appointment_role=='startdate' else 'Slutdato'
            elif re.search(r'(?:start|end)dateCtrl\$(?:start|end)dateCtrl_time\$tb$',name):
                _iso_time(value);typ='time'
                appointment_role='starttime' if 'startdateCtrl' in name else 'endtime'
                label='Starttid' if appointment_role=='starttime' else 'Sluttid'
            elif re.search(r'privateonly',name,re.I):label='Kun synlig for mig';appointment_role='privateonly'
        spec=dict(name=name,type=typ,value=value,options=options,readonly=readonly,maxlength=int(node.get('maxlength',100000)) if str(node.get('maxlength','100000')).isdigit() else 100000,node=node)
        if source_date_format:spec['source_date_format']=source_date_format
        if appointment_role:spec['appointment_role']=appointment_role
        if global_term:spec['global_term']=True
        if node.name=='select' and node.has_attr('multiple'):spec['multiple']=True
        if typ=='textarea' and node.get_text()!=value:spec.update(richtext=True,raw_value=node.get_text())
        if node.get('type','').lower()=='radio':spec.update(radio_group=True,unselected=selected is None)
        fields[ident]=spec
        pub=dict(id=ident,type=typ,label=label,value=value,options=options,readonly=readonly)
        if global_term and isinstance(value,str) and re.fullmatch(r'\d{2,4}',value):public['context_year']=value
        if spec.get('multiple'):pub['multiple']=True
        public['fields'].append(pub)
        pb=_postback(node)
        # These published WebForms filters have their change handlers bound by
        # Lectio's shared script, so there is no inline onchange attribute.
        if not pb and _read_filter(feature,name):pb=(name,'')
        if pb and not readonly:
            aid='action-'+_id(*pb)
            label_action='Opdatér '+label.lower()
            actions[aid]=dict(target=pb[0],argument=pb[1],submit=None)
            if global_term:actions[aid]['context_changed']='school-year'
            read_filter=_read_filter(feature,name) or bool(re.search(r'term|visning|aktuelle|activeonly|showactive|showonly|showgantt|filter|search',name+' '+pb[0],re.I))
            public['actions'].append(dict(id=aid,label=label_action,kind='submit',mutating=not read_filter,field=ident))
            pub['action']=aid
        elif calendar_month and not readonly:
            aid='action-'+_id('calendar-month',name)
            actions[aid]=dict(target='',argument='',submit=None,navigate_month=ident)
            public['actions'].append(dict(id=aid,label='Vis måned',kind='submit',mutating=False,field=ident))
            pub['action']=aid
    if feature=='profile':
        for node in root.select('a[href],a[onclick],button'):
            pb=_postback(node)
            if not _disabled(node) and pb and pb[0].rsplit('$',1)[-1]=='getQRcodeBtn' and pb[1]=='':
                public['login_qr_available']=True
                code=str(node.get('onclick',''));confirm=re.search(r"confirm\(\s*(['\"])(.*?)\1\s*\)",code,re.S)
                if confirm:
                    try:public['login_qr_confirmation']=ast.literal_eval(confirm[1]+confirm[2]+confirm[1])[:2000]
                    except (ValueError,SyntaxError):pass
                break
    # Lectio's native document chooser uploads to dokumentupload.aspx and binds
    # an opaque serialized document id; it is not a normal HTML file input.
    for node in root.select('input[type=hidden][name$="$selectedDocumentId"]'):
        name=node['name'];ident='field-'+_id(name);target=name.rsplit('$',1)[0]
        aid='action-'+_id(target,'documentId')
        fields[ident]=dict(name=name,type='file',value='',options=[],readonly=False,maxlength=0,node=node,document_picker=True)
        public['fields'].insert(0,dict(id=ident,type='file',label='Fil',value='',options=[],readonly=False,action=aid))
        actions[aid]=dict(target=target,argument='documentId',submit=None)
        public['actions'].append(dict(id=aid,label='Vedhæft fil',kind='submit',mutating=True,field=ident))
    # ASP.NET actions are parsed, never executed as website JavaScript.
    for node in root.select('a[onclick],a[href],button,input[type=submit],input[type=image]'):
        if _disabled(node):continue
        pb=_postback(node);name=node.get('name');typ=node.get('type','').lower()
        if not pb and not (name and typ in {'submit','image'}):continue
        if pb and _DANGEROUS.search(pb[0]):continue
        label=_text(node) or node.get('value') or node.get('title') or node.get('alt') or 'Udfør'
        if not label or label in {'menu','Søg'} and not pb:continue
        target,argument=pb if pb else ('','')
        if argument.startswith('Sort$'):label='Sorter efter '+str(label).lower()
        submit=({name+'.x':'0',name+'.y':'0'} if typ=='image' else {name:node.get('value','')}) if not pb and name else None
        aid='action-'+_id(target,argument,submit)
        if any(action['id']==aid for action in public['actions']):continue
        code=str(node.get('onclick',''));confirmation=''
        confirm=re.search(r"confirm\(\s*(['\"])(.*?)\1\s*\)",code,re.S)
        if confirm:
            try:confirmation=ast.literal_eval(confirm[1]+confirm[2]+confirm[1])
            except (ValueError,SyntaxError):confirmation='Bekræft handlingen.'
        mutating=not bool(re.search(r'sort\$|page\$|search|søg|visning|choose|term|show|filter|studiekort',target+' '+argument+' '+label,re.I))
        if feature=='documents' and target.rsplit('$',1)[-1]=='CreateNewDocumentBtn' and argument=='':
            # Verified source behavior: this opens the editor; attaching and
            # saving the document remain separate, mutating actions.
            mutating=False
        actions[aid]=dict(target=target,argument=argument,submit=submit,requires_confirmation=bool(confirmation))
        public['actions'].append(dict(id=aid,label=str(label)[:200],kind='submit',mutating=mutating,confirmation=confirmation,requires_confirmation=bool(confirmation)))
    links=[];seen=set()
    for node in root.select('a[href]'):
        link=_link(node,url,school,feature)
        if link and link['id'] not in seen:links.append(link);seen.add(link['id'])
    if feature=='directory' and urlsplit(url).path.lower().endswith('/findskema.aspx'):
        directory_links=[]
        for value,label in [('laerer','Lærere'),('elev','Elever')]:
            href=urljoin(f'https://www.lectio.dk/lectio/{school}/','FindSkema.aspx?'+urlencode({'type':value}))
            directory_links.append(dict(id=_id(href,label),label=label,url=href,kind='page',feature='directory',selected=urlsplit(url).path.lower().endswith('/findskema.aspx') and parse_qs(urlsplit(url).query).get('type')==[value]))
        public['sections'].append(dict(title='Kontaktbog',text='',links=directory_links,tables=[],images=[]))
    # Lectio's document tree stores its folders in attributes, not hyperlinks.
    if feature=='documents':
        folders=[]
        for node in root.select('a.TreeNode[lec-command="ltv-selectnode"]'):
            owner=node.find_parent(attrs={'lec-node-id':True})
            folder=owner.get('lec-node-id','') if owner else ''
            if not re.fullmatch(r'[A-Za-z0-9_:-]{1,240}',folder):continue
            target=urlsplit(url);query=parse_qs(target.query);query['folderid']=[folder]
            href=urlunsplit((target.scheme,target.netloc,target.path,urlencode(query,doseq=True),''))
            names=[]
            for parent in node.parents:
                if parent is root:break
                if parent.has_attr('lec-node-id'):
                    labelnode=parent.select_one(':scope > .TreeNode-container > a.TreeNode .TreeNode-title')
                    if labelnode:
                        label=_text(labelnode)
                        if label and label not in names:names.append(label)
            label=' / '.join(reversed(names)) or _text(node)
            folders.append(dict(id=_id(href,label),label=label,url=href,kind='page',feature='documents',selected='selectedFolder' in node.get('class',[])))
        if folders:public['sections'].append(dict(title='Mapper',text='',links=folders,tables=[],images=[]))
    # The study plan is a calendar made of nested positioned divs; turn it into
    # course rows instead of flattening a full year into one enormous table cell.
    study=root.select_one('table[id$="spUge_theTable"]') if feature=='studyplan' else None
    home_sections=_home_sections(root,url,school) if feature=='home' else []
    course,course_links=_course(root,url,school) if urlsplit(url).path.lower().endswith('/forloeb_vis.aspx') else (None,[])
    if course:
        # The page is drawn from "course"; the section only carries the links that may be opened from it.
        public['course']=course;public['title']=course['title'] or public['title']
        public['sections'].append(dict(title='',text='',links=course_links,tables=[],images=[]))
    elif home_sections:
        public['sections'].extend(home_sections)
    elif study:
        table_rows=[r for r in study.find_all('tr') if r.find_parent('table') is study]
        header=_logical_cells(table_rows[0]) if table_rows else []
        width=header[-1][1] if header else 0
        candidates=[r for r in table_rows[1:] if r.find('td',recursive=False)]
        # Subject headers may cover separate course and assignment columns.
        # Select the activity row, not repeated footer headers or totals.
        body_row=next((r for r in candidates if any(re.search(r'/forloeb_vis\.aspx|/ElevAflevering\.aspx',a.get('href',''),re.I) for a in r.select('a[href]'))),None)
        if body_row is None:
            body_row=next((r for r in candidates if _logical_cells(r) and _logical_cells(r)[-1][1]>=width),None)
        body=_logical_cells(body_row) if body_row is not None else []
        for start,end,head in header:
            if not head.select_one('a[data-lectiocontextcard^="HE"]'):continue
            rows=[];seen_links=set()
            matching=[cell for first,last,cell in body if first<end and last>start]
            for cell in matching:
                for node in cell.select('a[href]'):
                    link=_link(node,url,school,feature)
                    if not link or link['id'] in seen_links:continue
                    seen_links.add(link['id'])
                    tip=str(node.get('data-tooltip',''));period=re.search(r'(?im)^Periode:\s*(.+)',tip)
                    rows.append(dict(cells=[dict(text=link['label'],links=[link]),dict(text=period[1].strip() if period else '',links=[])]))
            public['sections'].append(dict(title=_text(head),text='',links=[],tables=[dict(columns=['Forløb og opgaver','Periode'],rows=rows,truncated=False)],images=[]))
        if not public['sections']:
            # Alternate calendar orientations still retain all published rows.
            parsed=_table(study,url,school,feature)
            if parsed:public['sections'].append(dict(title='Studieplan',text='',links=[],tables=[parsed],images=[]))
    else:
        # Leaf tables retain actual data when a school's content root is itself
        # a layout table; parent layout tables must not duplicate their text.
        tables=[]
        for table in ([root] if root.name=='table' else [])+root.find_all('table'):
            if table.find('table') is not None:continue
            parsed=_table(table,url,school,feature)
            if parsed:tables.append(parsed)
        clone=BeautifulSoup(str(root),'html.parser')
        for node in clone.select('table,script,style,input,select,textarea,a,img,.ls-fonticon,.material-icons'):
            node.decompose()
        # Keep paragraph/heading boundaries for readable native sections.
        text='\n'.join(line.strip() for line in clone.get_text('\n',strip=True).splitlines() if line.strip())
        if text or links or tables:public['sections'].append(dict(title=FEATURES[feature][0],text=text[:200000],links=links,tables=tables,images=[]))
    # Read images only from the student card/profile itself, not marketing badges.
    images=[]
    if feature=='studentcard':
        for img in root.select('img[src]'):
            href=_safe_url(img.get('src',''),url,school)
            if href:images.append(dict(id=_id(href),url=href,alt=img.get('alt') or 'Studiekort'))
        for script in soup.select('script:not([src])'):
            match=re.search(r"LectioQRCode\.Initialize\(\s*('(?:[^'\\]|\\.)*')\s*,\s*('(?:[^'\\]|\\.)*')",script.get_text())
            if match:
                try:href=_safe_url(ast.literal_eval(match[2]),url,school)
                except (ValueError,SyntaxError):href=None
                if href:images.append(dict(id=_id(href),url=href,alt='QR-kode på studiekort'))
    public['empty']=not any(s.get('text') or s.get('links') or s.get('tables') for s in public['sections']) and not public['fields']
    private=dict(soup=soup,fields=fields,actions=actions,images=images)
    return public,private


def parse_feature(html,feature,url):
    """Pure normalized source parser; no hidden fields or form state is returned."""
    if feature not in FEATURES:raise ValueError('Ukendt Lectio-funktion.')
    match=re.match(r'https://www\.lectio\.dk/lectio/([1-9][0-9]*)/',url)
    if not match:raise ValueError('Ugyldig Lectio-adresse.')
    return _parse_page(html,feature,url,match[1])[0]


class LectioFeatures:
    def __init__(self,service,directory,base):
        self.service=service;self.directory=Path(directory);self.base=base
        match=re.fullmatch(r'https://www\.lectio\.dk/lectio/([1-9][0-9]*)/',base)
        if not match:raise ValueError('Ugyldig Lectio-skole.')
        self.school=match[1];self.defaults={key:urljoin(base,path) for key,(_,path) in FEATURES.items() if path}
        self.allowed={url for url in self.defaults.values()};self.allowed_files=set();self.forms={};self.cache={};self.locks={}
        # Both list routes are advertised by the school's authenticated main menu.
        self.allowed.add(urljoin(base,'FindSkema.aspx?type=elev'))
        self.cache_dir=self.directory/'Lectio-funktioner';self.cache_dir.mkdir(parents=True,exist_ok=True,mode=0o700)
        # Page reads wait while study_years has the session on another school year.
        self.year_free=asyncio.Event();self.year_free.set();self.reading=0

    def set_navigation(self,navigation):
        rows=navigation.get('items',[]) if isinstance(navigation,dict) else []
        if isinstance(navigation,dict) and not rows:rows=navigation.get('Tabs',[])+navigation.get('MoreItems',[])
        for row in rows:
            if not isinstance(row,dict):continue
            url=_safe_url(row.get('url',row.get('Url','')),self.base,self.school)
            if not url:continue
            self.allowed.add(url)
            feature=_feature_for_url(url,'directory')
            if feature in self.defaults and feature!='directory':self.defaults[feature]=url

    def allow_urls(self,urls,feature='activity'):
        if feature not in FEATURES:raise ValueError('Ukendt Lectio-funktion.')
        for value in urls:
            url=_safe_url(value,self.base,self.school)
            if url:self.allowed.add(url)

    def _target(self,feature,value=None):
        if feature not in FEATURES:raise ValueError('Ukendt Lectio-funktion.')
        url=_safe_url(value or self.defaults.get(feature,''),self.base,self.school)
        if not url or url not in self.allowed:raise ValueError('Siden findes ikke blandt dine hentede Lectio-oplysninger.')
        return url

    def _body_target(self,body):
        feature=body.get('feature','documents')
        if feature=='appointment' and not body.get('url'):
            day=_iso_date(body.get('date',date.today().isoformat()))
            clock=_iso_time(body.get('time','08:00'))
            previous='Skema/Skema1dag.aspx?date='+day.strftime('%d%m%Y')
            url=urljoin(self.base,'privat_aftale.aspx?'+urlencode(dict(date=day.isoformat(),time=clock.strftime('%H:%M'),prevurl=previous)))
            self.allowed.add(url)
            return feature,url
        return feature,self._target(feature,body.get('url'))

    def _remember_links(self,data):
        for section in data['sections']:
            for link in section.get('links',[]):
                self.allowed.add(link['url'])
                if link['kind']=='file':self.allowed_files.add(link['url'])
            for table in section.get('tables',[]):
                for row in table['rows']:
                    for cell in row['cells']:
                        for link in cell['links']:
                            self.allowed.add(link['url'])
                            if link['kind']=='file':self.allowed_files.add(link['url'])

    def _cache_path(self,feature,url):return self.cache_dir/(feature+'-'+_id(url)+'.json')

    def _offline(self,feature,url,error):
        old=self.cache.get(url,{}).get('data') or _cached_json(self._cache_path(feature,url),{})
        if (not isinstance(old,dict) or old.get('feature') not in FEATURES
                or not isinstance(old.get('sections'),list) or not isinstance(old.get('fields'),list)
                or any(not isinstance(section,dict) or not isinstance(section.get('links',[]),list)
                       or not isinstance(section.get('tables',[]),list) for section in old['sections'])
                or any(not isinstance(field,dict) for field in old['fields'])):return None
        if old.get('feature')=='studyplan' and old.get('format_version')!=FEATURE_FORMAT_VERSION:return None
        old=copy.deepcopy(old);old.pop('form_token',None)
        old.pop('login_qr_available',None);old.pop('login_qr_confirmation',None)
        old.update(cached=True,stale=True,error=public_error(error),actions=[])
        for field in old.get('fields',[]):field['readonly']=True;field.pop('action',None)
        self._remember_links(old)
        return old

    def cached(self,body,error):
        """A scoped read-only fallback when restoring authentication is offline."""
        try:
            feature,url=self._body_target(body)
            return self._offline(feature,url,error)
        except (ValueError,TypeError,OSError):return None

    async def _images(self,data,private):
        if not private['images']:return
        images=[]
        for image in private['images'][:4]:
            response=None
            try:
                response=await read_response(self.service.browser.context.request,image['url'])
                if not response.ok or not _safe_url(response.url,self.base,self.school):continue
                raw=await response.body()
                if len(raw)>3_000_000:continue
                mime='image/png' if raw.startswith(b'\x89PNG\r\n\x1a\n') else 'image/jpeg' if raw.startswith(b'\xff\xd8\xff') else 'image/gif' if raw.startswith((b'GIF87a',b'GIF89a')) else 'image/webp' if raw.startswith(b'RIFF') and raw[8:12]==b'WEBP' else ''
                if mime:images.append(dict(id=image['id'],alt=image['alt'],src='data:'+mime+';base64,'+base64.b64encode(raw).decode()))
            except Exception:pass
            finally:
                if response is not None:await response.dispose()
        if images:
            if not data['sections']:data['sections'].append(dict(title='Studiekort',text='',links=[],tables=[],images=[]))
            data['sections'][0]['images']=images

    async def _render(self,soup,feature,url,*,cache_alias=True):
        data,private=_parse_page(soup,feature,url,self.school)
        source_url=data['url'];self.allowed.add(source_url)
        self._remember_links(data)
        if private['actions'] or private['fields'] or data.get('login_qr_available'):
            self.forms={key:record for key,record in self.forms.items() if time.monotonic()-record['created']<900}
            if len(self.forms)>60:self.forms.pop(next(iter(self.forms)))
            token=secrets.token_urlsafe(24)
            self.forms[token]=dict(private,feature=data['feature'],url=source_url,created=time.monotonic(),owner=(getattr(self.service.browser,'api_user',None) or {}).get('UsrId'))
            data['form_token']=token
        await self._images(data,private)
        persisted=copy.deepcopy(data);persisted.pop('form_token',None);persisted['actions']=[]
        persisted.pop('login_qr_available',None);persisted.pop('login_qr_confirmation',None)
        for field in persisted['fields']:field['readonly']=True;field.pop('action',None)
        urls={source_url,url} if cache_alias else {source_url}
        entry=dict(data=copy.deepcopy(data),checked=time.monotonic())
        for cache_url in urls:
            path=self._cache_path(feature,cache_url)
            atomic_json(path,persisted,validator=lambda d:isinstance(d,dict) and isinstance(d.get('sections'),list),backup=False)
            path.chmod(0o600);self.cache[cache_url]=entry
        return data

    async def load(self,body):
        feature,url=self._body_target(body)
        await self.year_free.wait();self.reading+=1
        try:return await self._load(body,feature,url)
        finally:self.reading-=1

    def _plan(self,soup,url):
        data=_parse_page(soup,'studyplan',url,self.school)[0]
        # A plan Lectio shows another way (horizontal, or assignments only) is not a year's plan and is never kept as one.
        display=soup.select_one('select[name$="Visningstype"]')
        if (any(table['columns']!=['Forløb og opgaver','Periode'] for section in data['sections'] for table in section['tables'])
                or display and display.select_one('option[selected]') not in (None,display.select_one('option'))):
            raise ValueError('Studieplanen står i en anden visning i Lectio. Åbn Studieplan igen.')
        self._remember_links(data)
        return [section for section in data['sections'] if any(table['rows'] for table in section['tables'])]

    async def study_years(self,body):
        """The study plan of every school year the student has had at the school, newest first.

        Lectio shows one school year at a time and remembers the choice for the whole session. Another year is
        read by choosing it, reading the plan and choosing the session's own year again, while no other page is
        read. A year that is over hardly changes: it is read once a month and kept on this Mac (outside
        cache_dir, which a year change empties). Nothing here goes through _render: that would save another
        year's plan as the Studieplan page.
        """
        url=self.defaults['studyplan'];fresh={'Cache-Control':'no-cache','Pragma':'no-cache'}
        folder=self.directory/'Studieplan-år'
        def term(soup):
            node=next((n for n in soup.select('select[name]') if re.fullmatch(r'(?:s\$)?m\$ChooseTerm\$term',n['name'])),None)
            options=[(o.get('value',''),_text(o)) for o in node.select('option') if re.fullmatch(r'\d{4}',o.get('value',''))] if node else []
            if not options:raise ValueError('Lectios skoleår kunne ikke læses. Prøv igen om lidt.')
            picked=node.select_one('option[selected]') or node.select_one('option')
            return node['name'],options,picked.get('value','')
        self.year_free.clear()
        try:
            for _ in range(200):
                if not self.reading:break
                await asyncio.sleep(.1)
            soup=await self.service.fetch(url,headers=fresh)
            name,options,home=term(soup)
            newest=max(value for value,_ in options);at=home;years=[];own=self._plan(soup,url)
            try:
                for value,label in options:
                    path=folder/(value+'.json')
                    kept=value!=home and value<newest and path.is_file() and time.time()-path.stat().st_mtime<30*86400
                    saved=_cached_json(path,None) if kept else None
                    if value==home:sections=own
                    elif isinstance(saved,dict) and saved.get('format_version')==FEATURE_FORMAT_VERSION and isinstance(saved.get('sections'),list):
                        sections=saved['sections'];self._remember_links(saved)
                    else:
                        at=value;soup=await self.service.post(soup,url,name,updates={name:value})
                        soup=await self.service.fetch(url,headers=fresh)
                        if term(soup)[2]!=value:raise ValueError('Lectio bekræftede ikke det valgte skoleår. Prøv igen.')
                        sections=self._plan(soup,url)
                        if value<newest:
                            folder.mkdir(parents=True,exist_ok=True,mode=0o700)
                            atomic_json(path,dict(format_version=FEATURE_FORMAT_VERSION,sections=sections),validator=lambda d:isinstance(d,dict) and isinstance(d.get('sections'),list),backup=False)
                            path.chmod(0o600)
                    years.append(dict(value=value,label=label,sections=sections))
            finally:
                if at!=home:
                    try:
                        # From a page read now: after a choice that failed, the last page is from before it, and
                        # Lectio may or may not have changed year.
                        back=await self.service.fetch(url,headers=fresh)
                        if term(back)[2]!=home:
                            await self.service.post(back,url,name,updates={name:home})
                            if term(await self.service.fetch(url,headers=fresh))[2]!=home:raise ValueError
                    except Exception:
                        raise ValueError('Lectio blev stående på et andet skoleår. Vælg dit skoleår igen øverst på siden.') from None
            return dict(years=years,current=home,updated=datetime.now().astimezone().isoformat())
        finally:self.year_free.set()

    async def _load(self,body,feature,url):
        lock=self.locks.setdefault(url,asyncio.Lock())
        async with lock:
            old=self.cache.get(url)
            token=(old or {}).get('data',{}).get('form_token')
            if old and (not token or token in self.forms) and body.get('refresh') is not True and time.monotonic()-old['checked']<60:
                return dict(copy.deepcopy(old['data']),cached=True)
            try:
                soup=await self.service.fetch(url)
                return await self._render(soup,feature,url)
            except Exception as exc:
                previous=self._offline(feature,url,exc)
                if previous:return previous
                raise

    def _values(self,record,values,*,validate_appointment=False):
        if not isinstance(values,dict) or set(values)-set(record['fields']):raise ValueError('Formularen indeholder ukendte felter.')
        payload=_form_fields(record['soup']);uploads={}
        for ident,spec in record['fields'].items():
            value=values.get(ident,spec['value'])
            if spec['readonly']:
                if ident in values and value!=spec['value']:raise ValueError('Dette felt kan ikke ændres.')
                continue
            name=spec['name'];payload.pop(name,None)
            if spec['type']=='checkbox':
                if not isinstance(value,bool):raise ValueError('Vælg en gyldig afkrydsning.')
                if value:payload[name]=spec['node'].get('value','on')
            elif spec['type']=='file':
                if not value:continue
                if not isinstance(value,dict) or set(value)-{'name','data'}:raise ValueError('Ugyldig fil.')
                filename=value.get('name','')
                if not isinstance(filename,str) or not filename or len(filename)>200 or any(c in filename for c in '/\\\r\n\x00') or filename.startswith('.'):
                    raise ValueError('Vælg en fil med et almindeligt filnavn.')
                try:raw=base64.b64decode(value.get('data',''),validate=True)
                except (ValueError,TypeError):raise ValueError('Filen kunne ikke læses.') from None
                if not raw or len(raw)>25_000_000:raise ValueError('Vælg en fil på højst 25 MB.')
                uploads[name]=dict(name=filename,mimeType=mimetypes.guess_type(filename)[0] or 'application/octet-stream',buffer=raw)
            else:
                if spec['type']=='select':
                    original=spec['value'] if isinstance(spec['value'],list) else [spec['value']]
                    permitted={option['value'] for option in spec['options'] if not option.get('disabled') or option['value'] in original}
                    if spec.get('multiple'):
                        if not isinstance(value,list) or len(value)>len(spec['options']) or any(not isinstance(v,str) or v not in permitted for v in value):raise ValueError('Vælg muligheder fra listen.')
                        if not value:continue
                    elif not isinstance(value,str) or value not in permitted:raise ValueError('Vælg en mulighed fra listen.')
                    if spec.get('radio_group') and spec.get('unselected') and value=='':continue
                elif not isinstance(value,str) or len(value)>min(spec['maxlength'],100000):raise ValueError('Et felt er ugyldigt eller for langt.')
                if spec['type']=='date':
                    day=_iso_date(value)
                    if spec.get('source_date_format'):value=day.strftime(spec['source_date_format'])
                elif spec['type']=='time':_iso_time(value)
                payload[name]=(spec['raw_value'] if value==spec['value'] else '<p>'+html_escape.escape(value).replace('\n','<br>')+'</p>') if spec.get('richtext') else value
        if record['feature']=='appointment' and validate_appointment:
            by_role={spec['appointment_role']:values.get(ident,spec['value']) for ident,spec in record['fields'].items() if spec.get('appointment_role')}
            if not str(by_role.get('title','')).strip():raise ValueError('Giv aftalen en titel.')
            if all(key in by_role for key in ('startdate','starttime','enddate','endtime')):
                start=datetime.combine(_iso_date(by_role['startdate']),_iso_time(by_role['starttime']))
                end=datetime.combine(_iso_date(by_role['enddate']),_iso_time(by_role['endtime']))
                if end<=start:raise ValueError('Sluttidspunktet skal ligge efter starttidspunktet.')
        return payload,uploads

    def _consume(self,token):
        self.forms.pop(token,None)
        for url,entry in list(self.cache.items()):
            if entry['data'].get('form_token')==token:self.cache.pop(url,None)

    def _clear_context_cache(self):
        self.cache.clear();self.forms.clear()
        # Also the .bak copies written before page copies were kept without one: no older page outlives the change.
        for path in [*self.cache_dir.glob('*.json'),*self.cache_dir.glob('*.bak')]:path.unlink(missing_ok=True)

    async def _post_encoded(self,url,payload,uploads=None):
        """Repeated form keys are required for native multiple-choice controls; a form with files goes as multipart.

        Both are judged alike: a 302/303 to a page of this school (Lectio's Post-Redirect-Get) is read, any other
        redirect (the login, another school) or a page without the form confirms nothing."""
        request=self.service.browser.context.request
        if uploads:response=await request.post(url,multipart=dict(payload,**uploads),timeout=45000,max_redirects=0)
        else:response=await request.post(url,data=urlencode(payload,doseq=True),headers={'Content-Type':'application/x-www-form-urlencoded'},timeout=25000,max_redirects=0)
        next_url=None;html=''
        try:
            if response.status in (302,303):
                next_url=_safe_url(response.headers.get('location',''),url,self.school)
                if not next_url:raise ValueError('Lectio returnerede en ukendt adresse.')
            elif not response.ok or not _safe_url(response.url,url,self.school):raise ValueError('Lectio bekræftede ikke handlingen.')
            else:html=await response.text()
        finally:await response.dispose()
        if next_url:return await self.service.fetch(next_url)
        soup=BeautifulSoup(html,'html.parser')
        if soup.select_one('input[type=password]') or not soup.select_one('#aspnetForm'):raise ValueError('Dit Lectio-login skal fornyes.')
        if 'Der opstod en ukendt fejl' in soup.get_text(' ',strip=True):raise ValueError('Lectio kunne ikke behandle formularen.')
        return soup

    async def login_qr(self,body):
        """An explicitly requested personal login QR, never rendered or cached.

        Only the profile's verified source action can generate it. The source
        response and authenticated image URL remain in memory for this request.
        """
        token=body.get('token') or body.get('form_token');record=self.forms.get(token)
        if (not record or record['feature']!='profile' or time.monotonic()-record['created']>900
                or record['owner']!=(getattr(self.service.browser,'api_user',None) or {}).get('UsrId')):
            raise ValueError('Åbn din Lectio-profil igen, før du viser login-QR.')
        if body.get('confirmed') is not True:raise ValueError('Bekræft, at du vil vise din personlige login-QR.')
        root=_root(record['soup']);target=None
        for node in root.select('a[href],a[onclick],button'):
            pb=_postback(node)
            if not _disabled(node) and pb and pb[0].rsplit('$',1)[-1]=='getQRcodeBtn' and pb[1]=='':target=pb;break
        if target is None:raise ValueError('Lectio tilbyder ikke login-QR på denne profil.')
        payload=_form_fields(record['soup']);payload.update(__EVENTTARGET=target[0],__EVENTARGUMENT=target[1])
        self._consume(token)
        try:
            soup=await self.service.fetch(record['url'],fields=payload)
            candidates=[]
            string=r"(?:'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")"
            # LectioQRCode.Initialize(imageId, url, inlineImage): the image is either a GetImage.aspx
            # URL or, as now, an inline data: image in a later argument.
            for script in soup.select('script:not([src])'):
                for match in re.finditer(r'LectioQRCode\.Initialize\(((?:\s*'+string+r'\s*,?)+)',script.get_text()):
                    for literal in re.findall(string,match[1])[1:]:
                        try:value=ast.literal_eval(literal)
                        except (ValueError,SyntaxError):continue
                        if value:candidates.append(value)
            for value in candidates:
                inline=_login_qr_inline_image(value)
                if inline:return dict(image=dict(src=inline,alt='Personlig login-QR'))
            for node in soup.select('img[src]'):
                if re.search(r'qr',str(node.get('alt',''))+' '+str(node.get('id','')),re.I):candidates.append(node['src'])
            for value in candidates:
                url=_safe_resource_url(value,record['url'],self.school,file_only=False)
                if not url or not urlsplit(url).path.lower().endswith('/getimage.aspx'):continue
                # This is a credential-generating flow: every request is single
                # attempt, including the image GET, and nothing is persisted.
                response=await self.service.browser.context.request.get(url,timeout=15000,max_redirects=0)
                try:
                    if not response.ok or not _safe_resource_url(response.url,self.base,self.school,file_only=False):continue
                    raw=await response.body()
                    if len(raw)>3_000_000:continue
                    mime='image/png' if raw.startswith(b'\x89PNG\r\n\x1a\n') else 'image/jpeg' if raw.startswith(b'\xff\xd8\xff') else 'image/gif' if raw.startswith((b'GIF87a',b'GIF89a')) else 'image/webp' if raw.startswith(b'RIFF') and raw[8:12]==b'WEBP' else ''
                    if mime:return dict(image=dict(src='data:'+mime+';base64,'+base64.b64encode(raw).decode(),alt='Personlig login-QR'))
                finally:await response.dispose()
        except Exception:
            raise ValueError('Login-QR kunne ikke bekræftes. Opdatér din profil, før du prøver igen.') from None
        raise ValueError('Lectios login-QR kunne ikke læses. Opdatér profilen og prøv igen.')

    async def submit(self,body):
        token=body.get('token') or body.get('form_token');record=self.forms.get(token)
        if not record or time.monotonic()-record['created']>900:raise ValueError('Formularen er udløbet. Opdatér oplysningerne og prøv igen.')
        owner=(getattr(self.service.browser,'api_user',None) or {}).get('UsrId')
        if owner!=record['owner']:raise ValueError('Formularen tilhører et andet login. Genindlæs oplysningerne.')
        if body.get('feature') not in (None,record['feature']):raise ValueError('Formularen tilhører en anden funktion.')
        action=record['actions'].get(body.get('action'))
        if not action:raise ValueError('Vælg en handling fra formularen.')
        # Lectio asks "Er du sikker?" for this action (confirm() in its onclick): only sent when the student confirmed it
        # in the app's review, not on a plain submit. The form stays usable for the confirmed try.
        if action.get('requires_confirmation') and body.get('confirmed') is not True:
            raise ValueError('Bekræft handlingen i appen, før den sendes til Lectio.')
        payload,uploads=self._values(record,body.get('values',{}),validate_appointment=not action.get('context_changed'))
        payload.update(__EVENTTARGET=action['target'],__EVENTARGUMENT=action['argument'])
        if action['submit']:payload.update(action['submit'])
        picker_names={spec['name'] for spec in record['fields'].values() if spec.get('document_picker')}
        if (action['argument']=='documentId' and any(name.rsplit('$',1)[0]==action['target'] for name in picker_names)
                and not any(name in uploads for name in picker_names)):
            raise ValueError('Vælg en fil, før du trykker Vedhæft fil.')
        # One-use token prevents duplicate sends even when the response is lost.
        self._consume(token)
        if action.get('context_changed'):self._clear_context_cache()
        try:
            if action.get('navigate_month'):
                spec=record['fields'][action['navigate_month']];value=payload.get(spec['name'],'')
                match=re.fullmatch(r'(\d{1,2})_(\d{1,2})_(\d{4})',value)
                if not match:raise ValueError('Vælg en gyldig måned.')
                date(int(match[3]),int(match[2]),int(match[1]))
                parts=urlsplit(record['url']);query=parse_qs(parts.query);query['startdato']=[value]
                url=_safe_url(urlunsplit((parts.scheme,parts.netloc,parts.path,urlencode(query,doseq=True),'')),self.base,self.school)
                if not url:raise ValueError('Lectios måned kunne ikke læses.')
                self.allowed.add(url);soup=await self.service.fetch(url)
                return await self._render(soup,record['feature'],url)
            pickers={spec['name']:spec for spec in record['fields'].values() if spec.get('document_picker')}
            picker_uploads={name:file for name,file in uploads.items() if name in pickers}
            if picker_uploads:
                if len(picker_uploads)!=1 or len(uploads)!=1:raise ValueError('Vedhæft én fil ad gangen.')
                name,file=next(iter(picker_uploads.items()))
                response=await self.service.browser.context.request.post(self.base+'dokumentupload.aspx',multipart={'file':file},timeout=45000,max_redirects=0)
                try:
                    if not response.ok or not _safe_url(response.url,self.base,self.school):raise ValueError('Upload blev ikke bekræftet.')
                    uploaded=await response.json();serialized=uploaded.get('serializedId') if isinstance(uploaded,dict) else None
                    if not isinstance(serialized,str) or not serialized or len(serialized)>20000:raise ValueError('Filen blev ikke registreret.')
                finally:await response.dispose()
                payload[name]=json.dumps({'serializedId':serialized})
                payload.update(__EVENTTARGET=name.rsplit('$',1)[0],__EVENTARGUMENT='documentId')
                soup=(await self._post_encoded(record['url'],payload) if any(isinstance(value,list) for value in payload.values())
                      else await self.service.fetch(record['url'],fields=payload))
                result=await self._render(soup,record['feature'],record['url'],cache_alias=False)
                result['notice']='Filen er vedhæftet. Gennemse oplysningerne og vælg Gem for at afslutte.'
                return result
            if uploads:soup=await self._post_encoded(record['url'],payload,uploads)
            elif any(isinstance(value,list) for value in payload.values()):soup=await self._post_encoded(record['url'],payload)
            else:soup=await self.service.fetch(record['url'],fields=payload)
            result=await self._render(soup,record['feature'],record['url'],cache_alias=False)
            if action.get('context_changed'):result['context_changed']=action['context_changed']
            return result
        except Exception:
            raise ValueError('Handlingen kunne ikke bekræftes. Opdatér oplysningerne, før du forsøger igen.') from None

    async def file_names(self,body):
        """The real file names behind handed-out documents with a free title ("Lektie: læs side 3").

        Lectio lists such a document by its title only, and answers no header-only request for it, so its type
        shows first when it is served. A name that is found is remembered, so each document is fetched for it once.
        """
        urls=[url for url in dict.fromkeys(body.get('urls') or []) if isinstance(url,str) and url in self.allowed_files][:120]
        path=self.cache_dir/'filnavne.json'
        known=_cached_json(path,{})
        missing=[url for url in urls if not isinstance(known.get(url),str)]
        slots=asyncio.Semaphore(4)
        async def served(url):
            async with slots:
                try:
                    response=await read_response(self.service.browser.context.request,url)
                    try:
                        disposition=response.headers.get('content-disposition','') if response.ok and _safe_resource_url(response.url,self.base,self.school) else ''
                    finally:await response.dispose()
                except Exception:return url,''
                # Any served name tells the kind, also one this app cannot open (a sound file): it is only used for the logo.
                return url,_served_name(disposition,url) if disposition else ''
        found={url:name for url,name in await asyncio.gather(*(served(url) for url in missing)) if name}
        if found:
            # Read again right before writing (no await between): another list may have saved names meanwhile.
            known={**_cached_json(path,{}),**found}
            atomic_json(path,known,validator=lambda value:isinstance(value,dict),backup=False);path.chmod(0o600)
        return dict(names={url:known[url] for url in urls if isinstance(known.get(url),str)})

    async def file(self,body):
        path=await self.download(body)
        await self.service.launch_material(str(path))
        return dict(ok=True,name=path.name)

    async def download(self,body):
        """A listed file saved in the app's own folder, without opening it: the path it lies at."""
        feature=body.get('feature','documents')
        if feature not in FEATURES:raise ValueError('Ukendt Lectio-funktion.')
        url=_safe_resource_url(body.get('url',''),self.base,self.school)
        if not url or url not in self.allowed_files:raise ValueError('Filen findes ikke blandt dine hentede Lectio-oplysninger.')
        response=await read_response(self.service.browser.context.request,url)
        try:
            if not response.ok or not _safe_resource_url(response.url,self.base,self.school) or 'text/html' in response.headers.get('content-type','').lower():
                raise ValueError('Filen kunne ikke hentes. Opdatér forbindelsen og prøv igen.')
            raw=await response.body();disposition=response.headers.get('content-disposition','')
        finally:await response.dispose()
        if not raw or len(raw)>50_000_000:raise ValueError('Vælg en fil på højst 50 MB.')
        name=_served_name(disposition,url)
        if Path(name).suffix.lower() not in _FILE_SUFFIXES:raise ValueError('Lectio returnerede en filtype, der ikke kan åbnes her.')
        folder=self.cache_dir/'Filer'/_id(url)/hashlib.sha256(raw).hexdigest()[:20]
        try:
            folder.mkdir(parents=True,exist_ok=True,mode=0o700)
            original=Path(name);path=folder/name;version=1
            # Opening the source again must never overwrite edits in Word/Excel. No await from here on, so no other
            # download comes between the check and the write; written in one step, a write that fails (a full disk)
            # leaves no half file under the name.
            while path.exists() and path.read_bytes()!=raw:
                version+=1;path=folder/(original.stem+' – Lectio '+str(version)+original.suffix)
            if not path.exists():
                atomic_bytes(path,raw,durable=False);path.chmod(0o600)
        except OSError:
            raise ValueError('Filen kunne ikke gemmes på denne Mac. Kontrollér, at der er plads, og prøv igen.') from None
        return path

def _cached_json(path,default):
    """A saved copy of what Lectio showed (a page, a year's plan, file names). One that cannot be read counts as
    missing and is fetched again: it is not the student's own data, so it is neither restored from a backup nor
    an error ("Gendan en gyldig sikkerhedskopi") that stops the page."""
    try:value=json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError,ValueError):return default
    return value if isinstance(value,dict) else default


def _served_name(disposition,url):
    """The file name Lectio serves a download under, made safe for a folder on this Mac."""
    quoted=re.search(r'filename\*?=(?:UTF-8\'\')?"?([^";]+)',disposition or '',re.I)
    name=unquote(quoted[1] if quoted else Path(urlsplit(url).path).name)
    return re.sub(r'[^\w .()–-]','_',name).strip(' .')[:200] or 'Dokument'


def _login_qr_inline_image(value):
    """A data: image from Lectio's QR script, accepted only if its bytes really are an image."""
    match=re.fullmatch(r'data:image/(?:png|jpeg|gif|webp);base64,([A-Za-z0-9+/=\s]+)',str(value or ''))
    if not match:return ''
    try:raw=base64.b64decode(re.sub(r'\s+','',match[1]),validate=True)
    except (ValueError,TypeError):return ''
    if not raw or len(raw)>3_000_000:return ''
    mime='image/png' if raw.startswith(b'\x89PNG\r\n\x1a\n') else 'image/jpeg' if raw.startswith(b'\xff\xd8\xff') else 'image/gif' if raw.startswith((b'GIF87a',b'GIF89a')) else 'image/webp' if raw.startswith(b'RIFF') and raw[8:12]==b'WEBP' else ''
    return 'data:'+mime+';base64,'+base64.b64encode(raw).decode() if mime else ''
