"""Resolve explicit week/day references without guessing a task from other lessons."""
from datetime import date
import re
import unicodedata
import posixpath
from urllib.parse import urlsplit


def clean_link(url):
    """The address without the sentence's punctuation: "https://x.dk/a)." is "https://x.dk/a"; "…/Bog_(1880)" keeps its bracket."""
    while url and url[-1] in '.,;:!?)]}”’':
        if url[-1]==')' and url.count('(')>=url.count(')'):break
        url=url[:-1]
    return url
from xml.etree import ElementTree as ET
from lectio_core.materials.file_kind import lectio_file_address

REFERENCE_CONTEXT_VERSION=9  # 9: a programme a book names on MitCFU; 6: videos a book page plays in its own player; 7: articles a book exercise sends the student out to read; 8: "Look at …"
_SOURCE_HEADING=re.compile(r'(?i)\s*(?:kilder|kildeliste|kildehenvisninger|litteratur(?:liste)?|bibliografi|references|bibliography|sources)\s*:?\s*')

def link_label(title):
    """A slide's label without the address it ends with: "Opgave 2.1: Hvad ville der ske …? https://og.systime.dk/…"
    is "Opgave 2.1: Hvad ville der ske …?". A label that is only an address stays as it is."""
    title=' '.join(str(title or '').split())
    label=re.sub(r'\s*:?\s*https?://\S+$','',title).rstrip(' :')
    return label if label and not re.fullmatch(r'(?i)link|se|læs|her',label) else title


def public_reference_url(value):
    try:
        u=urlsplit(value);host=u.hostname or ''
        if u.scheme not in {'https','http'} or not host or u.username or u.password:return ''
        # This Mac, the local network and Lectio's log-out page in every spelling (127.1, localhost., ...): the reading
        # browser checks again, with a name lookup and on every redirect, before it requests anything.
        from lectio_core.lectio.reading_policy import refused
        if refused(value,resolve=False):return ''
        return value
    except ValueError:return ''


def document_links(archive):
    """Read original Word hyperlinks and printed URLs in paragraph order."""
    w='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    rid='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
    part='word/_rels/document.xml.rels'
    rels={r.get('Id'):r for r in ET.fromstring(archive.read(part))} if part in archive.namelist() else {}
    rows=[];previous='';citations=False;paragraphs=[]
    for number,p in enumerate(ET.fromstring(archive.read('word/document.xml')).iter(w+'p'),1):
        text=''.join(t.text or '' for t in p.iter(w+'t'));paragraphs.append(text)
        heading=p.find(w+'pPr/'+w+'pStyle')
        if _SOURCE_HEADING.fullmatch(text):citations=True
        elif heading is not None and re.search(r'(?i)heading|overskrift',heading.get(w+'val','')):citations=False
        context=dict(context=text,preceding_text=previous,source_reference=citations)
        for node in p.iter(w+'hyperlink'):
            rel=rels.get(node.get(rid))
            if rel is not None and rel.get('TargetMode')=='External' and rel.get('Type','').endswith('/hyperlink'):
                label=''.join(t.text or '' for t in node.iter(w+'t'))
                rows.append(dict(url=rel.get('Target',''),title=label or text,paragraph=number,slide=0,**context))
        for m in re.finditer(r'https?://[^\s<>"\u201d]+',text):
            rows.append(dict(url=clean_link(m[0]),title=text,paragraph=number,slide=0,**context))
        if text.strip():previous=text
    return checked_document_links(rows,'\n'.join(paragraphs))


def local_embedded_references(path,text=''):
    """Links of a saved attachment, read again from its local original file.

    None means the file cannot be re-read; the stored references then stay.
    """
    import zipfile
    from pathlib import Path
    from lectio_core.foundation.archives import checked_office_zip
    suffix=Path(path).suffix.lower() if path else ''
    if suffix=='.pdf':return text_links(text)
    if suffix not in {'.docx','.pptx'} or not Path(path).is_file():return None
    try:
        # The same checks as every other Office file: size, encryption and DOCTYPE/ENTITY.
        with checked_office_zip(path) as archive:return presentation_links(archive) if suffix=='.pptx' else document_links(archive)
    except (OSError,KeyError,ValueError,zipfile.BadZipFile,ET.ParseError):return None


def text_links(text):
    rows=[]
    for number,line in enumerate(text.splitlines(),1):
        for m in re.finditer(r'https?://[^\s<>"\u201d]+',line):
            rows.append(dict(url=clean_link(m[0]),title=line,paragraph=number,slide=0))
    return checked_document_links(rows,text)


MAX_DOCUMENT_LINKS=32


def checked_document_links(rows,text=None):
    """The document's distinct public links, in order.

    More than 32 links can only be checked in an assignment the student must work from: that one asks the
    teacher's material to be narrowed. A document with no sign of a task ("Oversigt over tilladte hjælpemidler",
    a link list) is shown and read as it is; its links are not followed, and it gets no warning."""
    result=[];seen=set()
    for row in rows:
        if row['url'] in seen or not public_reference_url(row['url']):continue
        if len(result)>=MAX_DOCUMENT_LINKS:
            if text is not None and not document_has_tasks(text):return []
            raise ValueError('Dokumentet har mere end 32 forskellige webhenvisninger. Afgræns materialet.')
        seen.add(row['url']);result.append(row)
    return result


def document_has_tasks(text):
    """The app's own reading of a document: an assignment, or only material, a guide or a list."""
    from lectio_core.tasks.material_assignments import document_assignment_plan
    return document_assignment_plan(dict(title='dokument.docx',text=str(text or '')))['role']=='assignment'


def attribution_reference(reference):
    """A pure printed source credit is not a separate assigned reading."""
    label=str(reference.get('title') or '').strip()
    # Word's own image caption: "Dette billede af Ukendt forfatter er licenseret under CC BY-NC-ND".
    caption=str(reference.get('context') or label)
    if re.match(r'(?i)^\s*(?:dette billede|this (?:photo|image|picture))\b.{0,200}\b(?:licens|licensed)',caption) or 'creativecommons.org' in str(reference.get('url') or ''):
        return True
    return bool(len(label)<=500 and re.match(r'(?i)^[([]?\s*(?:\d+[.)]?\s*)?(?:kilde|source|fra|from|foto|photo|billede)\s*:\s*https?://',label)
                and not re.search(r'(?i)\b(?:læs|besvar|se video|read|answer|watch|analyse|analyze)\b',label))


_REFERENCE_ACTION=re.compile(r'(?im)(?:^|[.!?:]\s*|\n)\s*(?:[-•*]|\d+[.)])?\s*(?:læs|se|lyt|hør|åbn|besøg|følg|hent|brug|undersøg|analys[eé]r|besvar|lav|løs|forklar|oversæt|kig\s+(?:på|i|nærmere)|read|watch|look\s+(?:at|through)|listen|open|visit|follow|download|use|analyse|analyze|answer|complete|explain|translate|lee|mira|escucha|abre|visita|responde)\b')
# Telling students to listen to or watch "the pieces" assigns every recording the
# worksheet links, also when each link sits under its own numbered heading.
_MEDIA_ACTION=re.compile(r'(?i)\b(?:lyt|hør|se|listen|hear|watch|escucha|mira)\b')


def embedded_reference_is_material(reference,parent,instruction='',*,teacher_instruction=None):
    """A link in a source is not a teacher resource merely because it is clickable.

    Preserve actual reading instructions and useful textbook references. Credits,
    bibliography entries and incidental term/name hyperlinks stay in the original.
    The same rule applies to newly extracted and previously cached references.
    """
    from lectio_core.books.book_hosts import is_book_url
    url=reference.get('url','');label=reference.get('title','').strip()
    if not url:return False
    # The teacher can explicitly assign a cited destination in the module itself.
    teacher_instruction=instruction if teacher_instruction is None else teacher_instruction
    if url in teacher_instruction and not attribution_reference(dict(title=teacher_instruction)):return True
    # The links in an elevvejledning or forløbsplan cover the whole course, not this lesson.
    from lectio_core.tasks.material_assignments import is_course_guide
    if is_course_guide(parent.get('title',''),parent.get('text','')):return False
    context=reference.get('context') or label
    preceding=reference.get('preceding_text','')
    if not reference.get('context'):
        # Old caches stored the destination/label but not the original wording.
        # Printed task URLs can still be paired with their native instruction.
        lines=parent.get('text','').splitlines()
        for index,line in enumerate(lines):
            if url in line or label and label in line:
                context=line
                preceding=next((value.strip() for value in reversed(lines[:index]) if value.strip()),'')
                break
    slide=reference.get('slide_context','')
    if reference.get('slide') and not slide:
        match=re.search(r'(?ms)^Slide '+str(reference['slide'])+r'\n(.*?)(?=^Slide \d+\n|\Z)',parent.get('text',''))
        if match:slide=match[1]
    first=next((line.strip() for line in slide.splitlines() if line.strip()),'')
    if reference.get('source_reference') or attribution_reference(reference) or attribution_reference(dict(title=context)) or _SOURCE_HEADING.fullmatch(first):return False
    # Every link the teacher put on a slide (not a photo credit or source list) is part of the lesson's material.
    if re.search(r'(?i)\.pptx?(?:$|[?#\s])',str(parent.get('title',''))+' '+str(parent.get('url',''))) and reference.get('slide') and not reference.get('notes'):
        from lectio_core.tasks.online_assignments import is_media_credit
        return not (is_media_credit(context) or is_media_credit(label))
    if url in instruction:return True  # A URL in the actual assigned questions is a dependency.
    # A normal book link in teacher slides/documents still resolves the exact
    # local chapter. It is distinct from a printed bibliography/source credit.
    if is_book_url(url):return True
    # A programme the book sends the student to on MitCFU (book_page_data.programme_links).
    from lectio_core.media.mitcfu_films import is_film
    if is_film(url) and is_book_url(parent.get('url','')):return True
    if is_book_url(parent.get('url','')) and _REFERENCE_ACTION.search(parent.get('text','')):return True
    if _REFERENCE_ACTION.search(context):return True
    from lectio_core.media.video_recovery import public_media_key
    if public_media_key(url) and _MEDIA_ACTION.search(parent.get('text','')):return True
    if len(preceding)<=220 and _REFERENCE_ACTION.search(preceding):return True
    if reference.get('slide') and not reference.get('notes'):
        if _REFERENCE_ACTION.search(slide):return True
    # Legacy caches predate paragraph context. Recover a named instruction from
    # the actual teacher worksheet, never a mere mention of the person's name.
    if label and not re.match(r'https?://',label) and len(label)>=4:
        for text in (instruction,parent.get('text','')):
            for match in _REFERENCE_ACTION.finditer(text):
                sentence=re.split(r'[.!?\n]',text[match.end():],maxsplit=1)[0][:220]
                if re.search(r'(?<!\w)'+re.escape(label)+r'(?!\w)',sentence,re.I):return True
    return False


def module_reference_instruction(item):
    """Include genuine worksheets when they explicitly use a supporting link."""
    from lectio_core.tasks.material_assignments import document_assignment_plan
    parts=[str(item.get(k) or '') for k in ('note','homework_text','other_text')]
    parts.extend(link.get('text','') for link in item.get('links',[])
                 if not link.get('origin_materials') and document_assignment_plan(link)['role']=='assignment')
    parts.extend(source.get('text','') for source in item.get('_task_scope_sources',[])
                 if source.get('source_kind') in {'opgave','case'} and not source.get('error'))
    return '\n'.join(parts)


def direct_module_material(item,link):
    """Recover teacher provenance from older caches which merged both origins."""
    if link.get('direct_module_link') or not link.get('origin_materials'):return True
    text='\n'.join(str(item.get(k) or '') for k in ('note','homework_text','other_text'))
    if link.get('url') and link['url'] in text:return True
    normalize=lambda value:' '.join(unicodedata.normalize('NFC',str(value)).split()).casefold()
    title=normalize(link.get('title',''))
    return bool(title and title in {normalize(line) for line in text.splitlines()})


def module_material_links(item):
    """Project only teacher links and meaningful embedded material; retain originals."""
    links=item.get('links',[])
    if not any(link.get('origin_materials') and not link.get('direct_module_link') for link in links):return list(links)
    direct={link.get('url'):link for link in links if direct_module_material(item,link)}
    instruction=module_reference_instruction(item)
    teacher='\n'.join(str(item.get(k) or '') for k in ('note','homework_text','other_text'))
    result=[]
    for link in links:
        if link.get('url') in direct:
            result.append(dict(link,direct_module_link=True) if link.get('origin_materials') else link);continue
        uses=[]
        for origin in link.get('origin_materials',[]):
            parent=direct.get(origin.get('url'))
            if not parent:continue
            refs=[ref for ref in parent.get('embedded_references',[]) if ref.get('url')==link.get('url')]
            uses.extend(embedded_reference_is_material(ref,parent,instruction,teacher_instruction=teacher) for ref in refs)
        if any(uses):result.append(dict(link,reference_role='material'))
    return result


def module_material_payload(item):
    return dict(item,links=module_material_links(item))


# A slide's task is often only its heading line ("Opgave 2.1: …", "Case: Thise"), the headings scoped_presentation
# splits slides by; a Word document's reading (document_has_tasks) does not see such a line as a task.
_SLIDE_TASK=re.compile(r'(?im)^\s*(?:opgave|case|øvelse|arbejdsspørgsmål)\b')


def presentation_links(archive):
    """Read clicked/printed web references in slide order, including speaker notes."""
    a='{http://schemas.openxmlformats.org/drawingml/2006/main}'
    p='{http://schemas.openxmlformats.org/presentationml/2006/main}'
    rid='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
    def part(base, target):
        return target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join(base,target))
    def relationships(name):
        name=posixpath.join(posixpath.dirname(name),'_rels',posixpath.basename(name)+'.rels')
        return {r.get('Id'):r for r in ET.fromstring(archive.read(name))} if name in archive.namelist() else {}
    def web_url(value):
        value=value.strip()
        try:
            u=urlsplit(value);host=u.hostname or ''
            if u.scheme not in {'https','http'} or not host or u.username or u.password:return ''
            return '' if public_reference_url(value)=='' else value
        except ValueError:return ''
    result=[];seen=set();texts=[];names=set(archive.namelist())
    def add(value,title,slide,notes=False,**context):
        url=web_url(value)
        if not url or (url,slide) in seen:return
        seen.add((url,slide));result.append(dict(url=url,title=title.strip() or url,slide=slide,notes=notes,**context))
    def inspect(name,slide,notes=False):
        # A part the presentation names but does not hold (a lost notes page, an outside address) is skipped.
        if name not in names:return
        root=ET.fromstring(archive.read(name));rels=relationships(name)
        lines=[''.join(t.text or '' for t in paragraph.iter(a+'t')) for paragraph in root.iter(a+'p')];texts.extend(lines)
        first=next((line.strip() for line in lines if line.strip()),'')
        metadata=dict(slide_context='\n'.join(lines),source_reference=bool(_SOURCE_HEADING.fullmatch(first)))
        parents={c:n for n in root.iter() for c in n}
        for node in root.iter():
            if node.tag not in {a+'hlinkClick',a+'hlinkMouseOver'}:continue
            rel=rels.get(node.get(rid))
            if rel is None or rel.get('TargetMode')!='External' or not rel.get('Type','').endswith('/hyperlink'):continue
            owner=parents.get(node)
            while owner is not None and owner.tag not in {a+'p',p+'sp',p+'pic',p+'graphicFrame'}:owner=parents.get(owner)
            label=''.join(t.text or '' for t in owner.iter(a+'t')) if owner is not None else ''
            add(rel.get('Target',''),label,slide,notes,context=label,**metadata)
        for paragraph in root.iter(a+'p'):
            text=''.join(t.text or '' for t in paragraph.iter(a+'t'))
            for match in re.finditer(r'https?://[^\s<>"\u201d]+',text):
                add(clean_link(match[0]),text,slide,notes,context=text,**metadata)
    manifest='ppt/presentation.xml';rels=relationships(manifest)
    for slide,node in enumerate(ET.fromstring(archive.read(manifest)).findall(p+'sldIdLst/'+p+'sldId'),1):
        rel=rels.get(node.get(rid))
        if rel is None:continue  # a slide whose relation is missing is skipped, not the whole presentation
        name=part('ppt',rel.get('Target',''));inspect(name,slide)
        for rel in relationships(name).values():
            if rel.get('Type','').endswith('/notesSlide') and rel.get('TargetMode')!='External':
                inspect(part(posixpath.dirname(name),rel.get('Target','')),slide,True)
    # A document's rule (checked_document_links): over 32 different addresses stop an assignment, which must be
    # narrowed; slides without tasks are read as they are, their links not followed. A link on many slides is one.
    if len({row['url'] for row in result})>MAX_DOCUMENT_LINKS:
        text='\n'.join(texts)
        if not _SLIDE_TASK.search(text) and not document_has_tasks(text):return []
        raise ValueError('Præsentationen har mere end 32 forskellige webhenvisninger. Afgræns materialet, så alle henvisninger kan undersøges.')
    return result

WEEKDAYS = {'mandag':0,'tirsdag':1,'onsdag':2,'torsdag':3,'fredag':4,'lørdag':5,'søndag':6}

def referenced_dates(item, today=None):
    text='\n'.join(str(item.get(k) or '') for k in ('note','homework_text','other_text'))
    if not re.search(r'(?i)\b(?:pp|pptx?|powerpoint\w*|præsentation\w*|modul\w*|time(?:n|rne)?)\b',text):return []
    anchor=None
    for key in ('module_date','deadline_iso','deadline','date','title'):
        value=str(item.get(key) or '')
        iso=re.search(r'\b(20\d{2})-(\d{2})-(\d{2})\b',value)
        danish=re.search(r'\b(\d{1,2})/(\d{1,2})[- /](20\d{2})\b',value)
        try:
            if iso:anchor=date(*map(int,iso.groups()))
            elif danish:anchor=date(int(danish[3]),int(danish[2]),int(danish[1]))
        except ValueError:continue
        if anchor:break
    anchor=anchor or today or date.today()
    result=[]
    # A reference must name both weekday and week, in the same sentence.
    pattern=r'(?i)\b('+'|'.join(WEEKDAYS)+r')\b[^.\n]{0,55}?\buge\s*(\d{1,2})(?:\s*[,/–-]?\s*(20\d{2}))?\b'
    for match in re.finditer(pattern,text):
        weekday=WEEKDAYS[match[1].casefold()]+1;week=int(match[2]);year=int(match[3]) if match[3] else anchor.isocalendar().year
        try:target=date.fromisocalendar(year,week,weekday)
        except ValueError:raise ValueError('Henvisningen angiver en ugyldig kalenderuge.')
        if not match[3] and abs((target-anchor).days)>183:
            year+=-1 if target>anchor else 1
            try:target=date.fromisocalendar(year,week,weekday)
            except ValueError:raise ValueError('Henvisningen angiver en ugyldig kalenderuge.')
        if target.isoformat() not in result:result.append(target.isoformat())
    if len(result)>4:raise ValueError('Der er mere end fire modulhenvisninger. Afgræns materialet, så ingen kilder springes over.')
    return result

def folded(value):
    value=unicodedata.normalize('NFKD',str(value).casefold())
    return ''.join(c for c in value if c.isalnum() and not unicodedata.combining(c))

def task_terms(title):
    words=re.findall(r'[\wæøåÆØÅ]+',str(title).casefold())
    ignore={'og','af','om','til','den','det','de','en','et','i','på','med','for','opgave','opgaven','aflevering','besvarelse','øvelse'}
    return list(dict.fromkeys(folded(w) for w in words if len(w)>=3 and w not in ignore and not w.isdigit()))

def matches_task(title, text):
    terms=task_terms(title);value=folded(text)
    return bool(terms) and all(term in value for term in terms)

def is_presentation(link):
    # A file whose name does not say so is known by the copy the app has read (materials/file_kind.py).
    return bool(re.search(r'(?i)\.(?:pptx?|ppsx?)(?:\b|$)',str(link.get('title',''))+' '+str(link.get('url','')))) or lectio_file_address(link.get('url')) and str(link.get('source_file') or '').lower().endswith(('.ppt','.pptx'))

def scoped_presentation(link, title):
    """Keep all repeated task/continuation slides plus theory, excluding other tasks."""
    value=dict(link);text=link.get('text','')
    chunks=[s for s in re.split(r'(?m)(?=^Slide \d+\n)',text) if s.strip()]
    if not chunks:return value
    result=[];selected=[];active=False
    for chunk in chunks:
        lines=chunk.splitlines();body='\n'.join(lines[1:]) if re.match(r'^Slide \d+$',lines[0]) else chunk
        heading=re.search(r'(?im)^\s*(?:opgave|case|øvelse|arbejdsspørgsmål)\b[^\n]*',body)
        if heading:active=matches_task(title,heading[0])
        continuation=bool(re.match(r'(?i)^\s*(?:\d+[.):]\s|[a-zæøå][.)]\s|(?:spørgsmål|beregn|forklar|udregn|analys[eé]r|diskut[eé]r|vurd[eé]r)\b)',body))
        if heading and active or not heading and active and continuation:
            result.append(chunk);selected.append(int(lines[0].split()[-1]) if re.match(r'^Slide \d+$',lines[0]) else None)
        elif not heading:
            active=False;result.append(chunk)
    # If no task heading matches, preserve the original and let the caller report uncertainty.
    if selected:
        value['text']='\n\n'.join(result)
        value['images']=[v for v in link.get('images',[]) if v.get('page') in {int(m[1]) for c in result if (m:=re.match(r'^Slide (\d+)\n',c))}]
        value['task_slides']=[n for n in selected if n is not None]
    return value

def task_slide_text(text, pages):
    """Native question text for editable worksheets; original slides stay as image sources."""
    result=[]
    for chunk in re.split(r'(?m)(?=^Slide \d+\n)',text):
        match=re.match(r'^Slide (\d+)\n',chunk)
        if not match or int(match[1]) not in pages:continue
        body=chunk[match.end():].strip()
        native=body.split('Billedtekst fra samme slide (OCR):',1)[0].strip()
        # Image-only questions still need their OCR; ordinary logos must not become task text.
        if re.search(r'(?im)^\s*(?:\d+[.):]\s|[a-zæøå][.):]\s|beregn\b|udregn\b|forklar\b)',native):body=native
        result.append(body)
    return '\n\n'.join(result)
