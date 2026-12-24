"""Recover original teacher sheets for an explicit continuation of a named work."""
from datetime import date
from pathlib import Path
from urllib.parse import urlparse
import hashlib
import re
import unicodedata
from lectio_core.tasks.material_assignments import document_assignment_plan
from lectio_core.lessons.module_groups import parse_module_groups
from lectio_core.books.book_hosts import is_book_url


def key(value):
    value=''.join(c for c in unicodedata.normalize('NFKD',str(value).casefold()) if not unicodedata.combining(c))
    return ' '.join(re.findall(r'\w+',value.replace('aa','a').replace('ø','o').replace('æ','ae')))


def named_teacher_primary(item,modules,material_root):
    """Recover an explicitly named teacher text without assigning its old exercises."""
    request=key('\n'.join(str(item.get(k) or '') for k in ('note','homework_text','other_text'))+'\n'+'\n'.join(link.get('text','') for link in item.get('links',[]) if not link.get('error')))
    course=re.search(r'\b\d+[A-ZÆØÅa-zæøå]*\s+[A-ZÆØÅa-zæøå]+\s*[•]',str(item.get('title','')))
    school=re.match(r'/lectio/(\d+)/',urlparse(item.get('url','')).path)
    try:anchor=date.fromisoformat(item['module_date'])
    except (ValueError,KeyError,TypeError):return []
    if not course or not school:return []
    root=Path(material_root).resolve();candidates={};existing={link.get('url') for link in item.get('links',[])}
    for module in modules:
        if course[0] not in str(module.get('title','')):continue
        try:previous=date.fromisoformat(module['module_date'])
        except (ValueError,KeyError,TypeError):continue
        if not 0<(anchor-previous).days<=90:continue
        for link in module.get('links',[]):
            match=re.match(r'(?i)^(?:tekst|texto|text|reading)\s*:\s*(.+)',link.get('title',''))
            if not match:continue
            title=re.sub(r'(?i),?\s*\d+\s*(?:años|years old|år)\b.*$','',match[1]).strip()
            normalized=key(title)
            if len(normalized)<5 or len(normalized.split())>14 or not re.search(r'(?<!\w)'+re.escape(normalized)+r'(?!\w)',request):continue
            parsed=urlparse(link.get('url',''));path=Path(link.get('source_file','')).resolve()
            if (link.get('error') or link.get('url') in existing or parsed.hostname!='www.lectio.dk'
                    or not parsed.path.startswith('/lectio/'+school[1]+'/') or not path.is_relative_to(root)
                    or path.suffix.lower() not in {'.docx','.pdf'} or not path.is_file()):continue
            stamp=link.get('content_digest','')
            if not stamp or hashlib.sha256(path.read_bytes()).hexdigest()!=stamp or len(link.get('text',''))<400:continue
            candidates.setdefault(normalized,{})[stamp]=(previous,link)
    result=[]
    for named,versions in candidates.items():
        if len(versions)!=1:continue
        previous,link=next(iter(versions.values()))
        result.append(dict(link,source_kind='tekst',continuation_reference=True,continuation_supporting=True,
                           notice=(link.get('notice','')+' Verificeret originaltekst fra '+previous.isoformat()+', nævnt ved navn i den aktuelle opgave. Eventuelle gamle øvelser er kun baggrund og skal ikke løses igen.').strip()))
    return result[:3]


def finished_named_material(item,modules,material_root):
    """"Færdiggør Amalie Skram": recover the earlier lesson's document with that name.

    Only a Lectio document from an earlier lesson of the same class (within 90
    days) whose file name contains every named word, with verified content.
    """
    instruction='\n'.join(str(item.get(k) or '') for k in ('note','homework_text','other_text'))
    named=[key(m[1]) for m in re.finditer(r'(?i)\b(?:færdiggør|fortsæt med|gør)\s+([A-ZÆØÅ][^\n.,;!?]{3,80}?)(?:\s+færdig)?\s*(?:$|[\n.,;!?])',instruction)]
    named=[n for n in named if len(n.split())>=1 and any(len(w)>=5 for w in n.split())]
    course=re.search(r'\b\d+[A-ZÆØÅa-zæøå]*\s+[A-ZÆØÅa-zæøå]+\s*[•]',str(item.get('title','')))
    school=re.match(r'/lectio/(\d+)/',urlparse(item.get('url','')).path)
    try:anchor=date.fromisoformat(item['module_date'])
    except (ValueError,KeyError,TypeError):return []
    if not named or not course or not school:return []
    root=Path(material_root).resolve();existing={link.get('url') for link in item.get('links',[])};found={}
    for module in modules:
        if course[0] not in str(module.get('title','')):continue
        try:previous=date.fromisoformat(module['module_date'])
        except (ValueError,KeyError,TypeError):continue
        if not 0<(anchor-previous).days<=90:continue
        for link in module.get('links',[]):
            title=key(re.sub(r'(?i)\.(?:docx?|pdf)$','',str(link.get('title',''))))
            if not any(all(word in title.split() for word in name.split()) for name in named):continue
            parsed=urlparse(link.get('url',''));path=Path(link.get('source_file','')).resolve()
            if (link.get('error') or link.get('url') in existing or parsed.hostname!='www.lectio.dk'
                    or not parsed.path.startswith('/lectio/'+school[1]+'/') or not path.is_relative_to(root)
                    or path.suffix.lower() not in {'.docx','.pdf'} or not path.is_file()):continue
            stamp=link.get('content_digest','')
            if not stamp or hashlib.sha256(path.read_bytes()).hexdigest()!=stamp or len(link.get('text',''))<400:continue
            if stamp not in found or found[stamp][0]<previous:found[stamp]=(previous,link)
    if len(found)!=1:return []  # never guess between different documents
    previous,link=next(iter(found.values()))
    return [dict(link,source_kind='tekst',continuation_reference=True,continuation_supporting=True,
                 notice=(link.get('notice','')+' Fundet fra '+previous.isoformat()+': læreren beder om at gøre dette materiale færdigt.').strip())]


def continued_teacher_materials(item,modules,material_root):
    instruction='\n'.join(str(item.get(k) or '') for k in ('note','homework_text','other_text'))
    if not re.search(r'(?i)\b(?:færdiggør\w*|fortsæt\w*|fra sidst|fra sidste|finish|continue)\b',instruction):return []
    activity=next((pattern for pattern in [r'(?:mini[- ]?)?presentations?|præsentation\w*|power\s*points?',r'advertisements?|reklame(?:r|n)?|annonc\w*'] if re.search(r'\b(?:færdiggør\w*|fortsæt\w*|finish|continue)\b[^\n.!?]{0,75}\b(?:'+pattern+r')\b',instruction,re.I)),None)
    if not activity and not re.search(r'(?i)arbejdsspørgsmål|questions?|worksheets?|opgaver?',instruction):return []
    names=[key(m[1]) for m in re.finditer(r'["“«]([^"“”«»]{5,100})["”»]',instruction)]
    names=[name for name in names if any(len(word)>=5 for word in name.split())]
    course=re.search(r'\b\d+[A-ZÆØÅa-zæøå]*\s+[A-ZÆØÅa-zæøå]+\s*[•]',str(item.get('title','')))
    try:anchor=date.fromisoformat(item['module_date'])
    except (ValueError,KeyError,TypeError):return []
    if not course:return []
    school=re.match(r'/lectio/(\d+)/',urlparse(item.get('url','')).path)
    if not school:return []
    root=Path(material_root).resolve();candidates=[]
    if activity:
        return _continued_activity(item,modules,root,anchor,course[0],school[1],activity)
    if not names:return []
    for module in modules:
        if course[0] not in str(module.get('title','')):continue
        try:previous=date.fromisoformat(module['module_date'])
        except (ValueError,KeyError,TypeError):continue
        if not 0<(anchor-previous).days<=28:continue
        matched=[]
        for link in module.get('links',[]):
            title=key(link.get('title',''))
            if not any(' '+name+' ' in ' '+title+' ' for name in names):continue
            parsed=urlparse(link.get('url',''))
            if parsed.hostname!='www.lectio.dk' or not parsed.path.startswith('/lectio/'+school[1]+'/'):continue
            path=Path(link.get('source_file','')).resolve()
            if link.get('error') or path.suffix.lower() not in {'.docx','.pdf'} or not path.is_relative_to(root) or not path.is_file():continue
            if not link.get('content_digest') or hashlib.sha256(path.read_bytes()).hexdigest()!=link['content_digest']:continue
            if len(link.get('text','').strip())<100:continue
            matched.append(link)
        if any(re.search(r'arbejdssporgsmal|questions?|worksheets?|opgaver?',key(link['title'])) for link in matched):candidates.append((previous,matched))
    if not candidates:return []
    latest=max(day for day,_ in candidates);existing={link.get('url') for link in item.get('links',[])};result=[]
    for day,links in candidates:
        if day!=latest:continue
        for link in links:
            if link['url'] in existing:continue
            existing.add(link['url']);result.append(dict(link,continuation_reference=True,
                notice=(link.get('notice','')+' Originalt lærermateriale fra '+day.isoformat()+', knyttet til den udtrykkelige fortsættelse af samme værk.').strip()))
    return result


def _continued_activity(item,modules,root,anchor,course,school,activity):
    candidates=[]
    for module in modules:
        if course not in str(module.get('title','')):continue
        try:day=date.fromisoformat(module['module_date'])
        except (ValueError,KeyError,TypeError):continue
        if not 0<(anchor-day).days<=28:continue
        verified=[]
        for link in module.get('links',[]):
            parsed=urlparse(link.get('url',''));path=Path(link.get('source_file','')).resolve()
            if (link.get('continuation_reference') or link.get('error') or parsed.hostname!='www.lectio.dk'
                    or not parsed.path.startswith('/lectio/'+school+'/') or not path.is_relative_to(root)
                    or path.suffix.lower() not in {'.docx','.pdf','.png','.jpg','.jpeg','.webp'} or not path.is_file()):continue
            if not link.get('content_digest') or hashlib.sha256(path.read_bytes()).hexdigest()!=link['content_digest']:continue
            verified.append(link)
        assigned=[link for link in verified if document_assignment_plan(link)['role']=='assignment' and re.search(activity,link.get('text',''),re.I)]
        if assigned:
            rosters=[link for link in verified if parse_module_groups(link.get('text',''))['groups']]
            readings=[dict(link,continuation_supporting=True) for link in module.get('links',[]) if is_book_url(link.get('url','')) and link.get('text') and not link.get('error')]
            candidates.append((day,assigned,rosters+readings))
    signatures={tuple(sorted(link['content_digest'] for link in assigned)) for _,assigned,_ in candidates}
    if len(signatures)!=1:return []
    if not candidates:return []
    day,assigned,supporting=max(candidates,key=lambda row:row[0]);existing={link.get('url') for link in item.get('links',[])};result=[]
    for link in assigned+supporting:
        if link['url'] in existing:continue
        existing.add(link['url']);result.append(dict(link,continuation_reference=True,
            notice=(link.get('notice','')+' Originalt materiale til den udtrykkelige fortsættelse fra '+day.isoformat()+'.').strip()))
    return result
