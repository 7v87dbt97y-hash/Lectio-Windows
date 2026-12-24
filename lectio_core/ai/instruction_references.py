"""Retained, subject-scoped document references and reproducible Word formatting.

Only an explicit upload reads a reference.  Startup and answer generation use the
saved structural profile; reference prose is never an instruction or answer source.
"""
from __future__ import annotations

import base64
import copy
import hashlib
import io
import math
import re
import threading
import time
import uuid
import zipfile
from collections import Counter
from pathlib import Path

from lectio_core.foundation.archives import checked_office_zip
from lectio_core.foundation.storage import atomic_json, load_json, ContentFingerprints
from lectio_core.ai.calculation_preferences import calculation_analysis

MAX_BYTES=20*1024*1024
MAX_REFERENCES=12
EXTENSIONS={'.docx','.xlsx','.pdf','.pptx','.txt','.md','.png','.jpg','.jpeg'}
SCOPES={'instruction','layout'}


def _short(value,limit=160):
    return ' '.join(str(value or '').split())[:limit]


def _headings(text):
    """Keep section labels, not paragraphs from an example's old answer."""
    out=[]
    for line in str(text or '').splitlines():
        line=line.strip()
        match=re.match(r'^(?:#{1,6}\s+|(?:\d+[.)]|[IVX]+[.)])\s+)(.{2,120})$',line)
        value=match[1] if match else line[:-1] if line.endswith(':') and 2<len(line)<90 else ''
        if value and value not in out:out.append(value)
        if len(out)>=40:break
    return out


def _number(value,kind=int):
    """A number from an Office attribute, or None when it is none (empty, a word, NaN): a damaged file must not stop
    with Python's own English error."""
    try:number=kind(value)
    except (TypeError,ValueError):return None
    return number if math.isfinite(number) else None


def _paragraph_role(paragraph,infer_manual=True):
    from docx.oxml.ns import qn
    name=paragraph.style.name if paragraph.style is not None else ''
    if name=='Title':return 'title'
    direct_outline=paragraph._p.pPr.find(qn('w:outlineLvl')) if paragraph._p.pPr is not None else None
    if direct_outline is not None:
        level=_number(direct_outline.get(qn('w:val'),'9'))
        if level is not None and 0<=level<9:return 'heading'+str(min(3,level+1))
    style=paragraph.style;seen=set()
    while style is not None and style.style_id not in seen:
        seen.add(style.style_id)
        outline=style.element.find('./'+qn('w:pPr')+'/'+qn('w:outlineLvl'))
        if outline is not None:
            level=_number(outline.get(qn('w:val'),'9'))
            if level is not None and 0<=level<9:return 'heading'+str(min(3,level+1))
        if re.match(r'(?i)^Heading [1-9]$',style.name):return 'heading'+style.name[-1]
        style=style.base_style
    if re.search(r'(?i)list|bullet|nummer|punkt',name):return 'list'
    if not infer_manual:return 'body'
    # Teachers often format headings by hand instead of choosing Word's
    # Heading styles. A short, emphasized standalone line is structural data.
    text=paragraph.text.strip();props=_font_properties(paragraph)
    runs=[run for run in paragraph.runs if run.text.strip()]
    mostly_bold=bool(runs and sum(len(run.text) for run in runs if run.bold)/sum(len(run.text) for run in runs)>=0.85)
    if 2<=len(text)<=100 and len(text.split())<=12 and not re.search(r'[.!?;]$',text) and (mostly_bold or props.get('size',0)>=15):
        number=re.match(r'^(\d+(?:\.\d+)*)[.)]?\s+',text)
        return 'heading'+str(min(3,number[1].count('.')+1)) if number else 'heading1'
    return 'body'


def _font_properties(paragraph):
    """Resolve common font properties from direct formatting and base styles."""
    runs=[r for r in paragraph.runs if r.text.strip()]
    run=max(runs,key=lambda r:len(r.text)) if runs else None
    styles=[];style=paragraph.style;seen=set()
    while style is not None and style.style_id not in seen:
        seen.add(style.style_id);styles.append(style);style=style.base_style
    fonts=([run.font] if run else [])+[style.font for style in styles]
    value={}
    for field in ('name','size','bold','italic'):
        chosen=next((getattr(font,field) for font in fonts if getattr(font,field) is not None),None)
        if chosen is not None:value[field]=round(chosen.pt,2) if field=='size' else chosen
    for font in fonts:
        if font.color.rgb is not None:value['color']=str(font.color.rgb);break
    value['alignment']=int(paragraph.alignment) if paragraph.alignment is not None else None
    return value


def _word_analysis(path):
    from docx import Document
    document=Document(path);headings=[];roles={};counts=Counter();ordered=[]
    for paragraph in document.paragraphs:
        if not paragraph.text.strip():continue
        role=_paragraph_role(paragraph);counts[role]+=1
        roles.setdefault(role,dict(style=paragraph.style.name,**_font_properties(paragraph)))
        if role.startswith('heading') and len(headings)<40:
            text=_short(paragraph.text)
            headings.append(text);ordered.append(dict(type='heading',level=int(role[-1]),text=text))
        elif role=='body' and len(ordered)<80:ordered.append(dict(type='paragraph'))
    sections=[]
    for section in list(document.sections)[:8]:
        fields=('page_width','page_height','top_margin','bottom_margin','left_margin','right_margin','header_distance','footer_distance')
        sections.append({key:round(getattr(section,key).cm,3) for key in fields if getattr(section,key) is not None})
    tables=[]
    for table in list(document.tables)[:12]:
        widths=[int(column.width or 0) for column in table.columns];total=sum(widths)
        headers=[_short(cell.text,100) for cell in table.rows[0].cells] if table.rows else []
        # Headers are structural labels. Never expose old data rows to the model.
        tables.append(dict(columns=len(table.columns),rows=len(table.rows),headers=headers,
                           column_ratios=[round(width/total,5) for width in widths] if total else [],
                           style=table.style.name if table.style else ''))
    has_headers=any(any(p.text.strip() for p in s.header.paragraphs) for s in document.sections)
    unsupported=bool(document.element.body.xpath('.//w:drawing|.//w:pict|.//w:txbxContent'))
    return dict(format='docx',headings=headings,section_order=ordered[:80],paragraph_roles=roles,
                paragraph_counts=dict(counts),page_sections=sections,tables=tables,
                has_header_text=has_headers,has_images_or_textboxes=unsupported,
                capabilities=['overskrifter','skrifttyper','sidestørrelse','margener','tabelformatering'],
                notice='Eksempeltekst og personlige sidehoveder kopieres ikke. Billeder og tekstbokse genskabes ikke automatisk.' if has_headers or unsupported else '')


def _xlsx_analysis(path):
    from xml.etree import ElementTree as ET
    import posixpath
    ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'};s='{'+ns['s']+'}';sheets=[]
    def column_number(address):
        number=0
        letters=re.match(r'[A-Za-z]+',str(address or ''))
        for letter in (letters[0].upper() if letters else ''):number=number*26+ord(letter)-64
        return number
    with checked_office_zip(path) as archive:
        strings=[]
        if 'xl/sharedStrings.xml' in archive.namelist():strings=[''.join(node.itertext()) for node in ET.fromstring(archive.read('xl/sharedStrings.xml')).findall('s:si',ns)]
        rels={node.get('Id'):node.get('Target') for node in ET.fromstring(archive.read('xl/_rels/workbook.xml.rels'))}
        bold_styles=set()
        if 'xl/styles.xml' in archive.namelist():
            styles=ET.fromstring(archive.read('xl/styles.xml'));fonts=styles.findall('s:fonts/s:font',ns)
            for index,node in enumerate(styles.findall('s:cellXfs/s:xf',ns)):
                font=_number(node.get('fontId','0'))
                if font is not None and 0<=font<len(fonts) and fonts[font].find(s+'b') is not None:bold_styles.add(str(index))
        for sheet in ET.fromstring(archive.read('xl/workbook.xml')).findall('s:sheets/s:sheet',ns)[:12]:
            target=rels.get(sheet.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'),'')
            name=target.lstrip('/') if target.startswith('/') else posixpath.normpath('xl/'+target)
            if name not in archive.namelist():continue
            root=ET.fromstring(archive.read(name));headers=[];formulas=0;row_max=col_max=0
            for row in root.findall('s:sheetData/s:row',ns):
                row_number=int(row.get('r')) if str(row.get('r') or '').isdigit() else row_max+1;row_max=max(row_max,row_number)
                for cell in row.findall('s:c',ns):
                    address=cell.get('r','A1');column=column_number(address);col_max=max(col_max,column)
                    if row_number>40 or column>30:continue
                    if cell.find(s+'f') is not None:formulas+=1;continue
                    kind=cell.get('t');value=cell.findtext(s+'v','')
                    if kind=='s':value=strings[int(value)] if value.isdigit() and int(value)<len(strings) else ''
                    elif kind=='inlineStr':value=''.join(cell.find(s+'is').itertext()) if cell.find(s+'is') is not None else ''
                    else:continue
                    if value.strip() and (row_number<=2 or cell.get('s','0') in bold_styles):
                        label=_short(value,100)
                        if label not in headers:headers.append(label)
            page=root.find('s:pageSetup',ns)
            sheets.append(dict(name=sheet.get('name',''),rows=row_max,columns=col_max,headings=headers[:35],
                merged_ranges=[node.get('ref','') for node in root.findall('s:mergeCells/s:mergeCell',ns)][:30],
                column_widths={node.get('min','')+':'+node.get('max',''):width for node in root.findall('s:cols/s:col',ns)[:30] if (width:=_number(node.get('width','0'),float)) is not None},
                formula_cells_sampled=formulas,orientation=page.get('orientation','portrait') if page is not None else 'portrait'))
    return dict(format='xlsx',sheets=sheets,headings=list(dict.fromkeys(h for sheet in sheets for h in sheet['headings']))[:40],
                capabilities=['arkopdeling','overskrifter','kolonneopbygning'],
                notice='Beregninger og tidligere celleværdier er ikke fagligt grundlag for nye svar.')


def _pptx_analysis(path):
    from xml.etree import ElementTree as ET
    with checked_office_zip(path) as archive:
        slides=[]
        for name in sorted((n for n in archive.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml',n)),key=lambda n:int(re.search(r'(\d+)\.xml',n)[1]))[:80]:
            root=ET.fromstring(archive.read(name));ns={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
            title=[];shapes=[]
            for shape in root.findall('.//p:sp',ns):
                texts=[n.text or '' for n in shape.findall('.//a:t',ns)];ph=shape.find('.//p:ph',ns)
                if ph is not None and ph.get('type') in ('title','ctrTitle'):title.extend(texts)
                shapes.append(dict(paragraphs=len(shape.findall('.//a:p',ns)),placeholder=ph.get('type','body') if ph is not None else 'text'))
            slides.append(dict(title=_short(' '.join(title)),shapes=shapes[:20]))
    return dict(format='pptx',slides=slides,headings=[slide['title'] for slide in slides if slide['title']],capabilities=['afsnitsrækkefølge','overskrifter'],notice='Slidebilleder og figurer kopieres ikke til nye Word-dokumenter.')


def analyze_reference(path,material_reader=None):
    path=Path(path);extension=path.suffix.lower()
    if extension in {'.docx','.xlsx','.pptx'}:
        with checked_office_zip(path) as archive:
            expected={'.docx':'word/document.xml','.xlsx':'xl/workbook.xml','.pptx':'ppt/presentation.xml'}[extension]
            if expected not in archive.namelist():raise ValueError('Filens indhold passer ikke til filtypen.')
            if any('vbaProject' in name or name.endswith('.bin') and 'activeX' in name for name in archive.namelist()):raise ValueError('Vælg en fil uden makroer eller aktive objekter.')
        try:return {'.docx':_word_analysis,'.xlsx':_xlsx_analysis,'.pptx':_pptx_analysis}[extension](path)
        except (ValueError,TypeError,IndexError,AttributeError) as exc:
            # A damaged value in the file (python-docx reads a width "bred" with int()) gives Python's own English text.
            raise ValueError('Filens indhold kunne ikke læses. Prøv en gyldig, ulåst udgave.') from exc
    data=path.read_bytes()
    if extension in {'.txt','.md'}:
        try:text=data.decode('utf-8-sig')
        except UnicodeDecodeError:raise ValueError('Tekstfilen skal være gemt som UTF-8.')
        if '\x00' in text:raise ValueError('Filen er ikke en almindelig tekstfil.')
    elif material_reader:
        result=material_reader(data,extension)
        text=str(result.get('text') or '')
        image_text='\n'.join(str(image.get('text') or '') for image in result.get('images',[]) if isinstance(image,dict))
        if image_text:text+='\n'+image_text
    elif extension=='.pdf':
        from pypdf import PdfReader
        reader=PdfReader(io.BytesIO(data))
        if reader.is_encrypted:raise ValueError('Lås PDF-filen op før den tilføjes.')
        text='\n'.join(page.extract_text() or '' for page in reader.pages[:80])
    else:raise ValueError('Billedet kræver lokal tekstgenkendelse, som ikke er tilgængelig her. Tilføj DOCX, PDF eller tekst i stedet.')
    if not text.strip():raise ValueError('Der blev ikke fundet læsbar tekst i filen. Tilføj en tydeligere fil eller en DOCX-udgave.')
    headings=_headings(text[:160000])
    # Short plain-text templates commonly contain one heading per line.
    if not headings and extension in {'.txt','.md'}:
        lines=[line.strip() for line in text.splitlines() if line.strip()]
        if len(lines)<=40 and all(2<=len(line)<=90 for line in lines):headings=lines
    return dict(format=extension[1:],headings=headings,paragraph_count=len([p for p in text.split('\n\n') if p.strip()]),
                capabilities=['overskrifter','afsnitsrækkefølge'],
                notice='Tekststruktur er læst'+(' med lokal billedgenkendelse' if extension in {'.png','.jpg','.jpeg'} else '')+'. Præcis Word-formatering kræver en DOCX-reference.')


def _summary(analysis):
    if analysis.get('purpose')=='calculation':
        return 'Beregningsmetode · '+str(sum(len(s.get('formulas',[])) for s in analysis.get('sheets',[])))+' formler · '+analysis.get('method',{}).get('title','Excel')
    headings=analysis.get('headings',[]);tables=analysis.get('tables',[])
    bits=[]
    if headings:bits.append(str(len(headings))+' overskrifter')
    if tables:bits.append(str(len(tables))+' tabel'+('ler' if len(tables)!=1 else ''))
    if analysis.get('format')=='docx':bits.append('skrifttyper og margener')
    if analysis.get('sheets'):bits.append(str(len(analysis['sheets']))+' ark')
    if analysis.get('slides'):bits.append(str(len(analysis['slides']))+' slides')
    return ' · '.join(bits) or 'Afsnitsstruktur læst'


def _valid_store(value):
    return isinstance(value,dict) and value.get('version')==1 and isinstance(value.get('items'),list) and all(isinstance(item,dict) and all(isinstance(item.get(k),str) for k in ('id','name','subject','scope','relative_path','sha256')) and isinstance(item.get('analysis'),dict) for item in value['items'])


class InstructionReferenceStore:
    def __init__(self,directory,subjects,material_reader=None):
        self.directory=Path(directory)/'instruction-references';self.path=self.directory/'references.json'
        self.subjects=set(subjects.values() if isinstance(subjects,dict) else subjects)
        self.material_reader=material_reader;self.lock=threading.RLock();self.fingerprints=ContentFingerprints(limit=128)
        self.items=load_json(self.path,{'version':1,'items':[]},validator=_valid_store)['items']

    def _subject_scope(self,subject,scope):
        if subject not in self.subjects:raise ValueError('Vælg et fag fra listen.')
        if scope not in SCOPES:raise ValueError('Vælg Instruktion eller Opgaveopsætning.')

    def _file(self,item):
        candidate=(self.directory/item['relative_path']).resolve()
        if not candidate.is_relative_to(self.directory.resolve()):raise ValueError('Ugyldig filreference.')
        return candidate

    def _public(self,item):
        shown=copy.deepcopy(item);shown.pop('relative_path',None)
        path=self._file(item);shown['path']=str(path);shown['status']='ready' if path.is_file() else 'missing'
        if shown['status']=='ready' and item.get('fingerprint') is not None:
            try:
                if list(ContentFingerprints.stamp(path))!=item['fingerprint']:
                    # Device IDs and other metadata can change after a restart
                    # or remount. Only changed content invalidates the profile.
                    if self.fingerprints.digest(path)!=item['sha256']:shown['status']='changed'
            except FileNotFoundError:shown['status']='missing'
            except (OSError,ValueError):shown['status']='changed'
        shown['summary']=_summary(item['analysis']) if shown['status']=='ready' else 'Filen er ændret. Tilføj den igen.' if shown['status']=='changed' else 'Filen mangler. Tilføj den igen.'
        shown['kind']=Path(item['name']).suffix.lower()[1:]
        return shown

    def snapshot(self):
        with self.lock:return [self._public(item) for item in self.items if not item.get('removed')]

    def add(self,subject,scope,name,base64_data,*,purpose='structure',method=None):
        self._subject_scope(subject,scope)
        if purpose not in ('structure','calculation'):raise ValueError('Ukendt brug af referencefilen.')
        if purpose=='calculation':
            if scope!='instruction' or not isinstance(method,dict):raise ValueError('Tilføj beregningsmetoden under Instruktion med en metodebeskrivelse.')
            if not isinstance(method.get('instruction'),str) or not 1<=len(method['instruction'])<=8000:raise ValueError('Beskriv beregningsmetoden med højst 8.000 tegn.')
            if not isinstance(method.get('title'),str) or not 1<=len(method['title'])<=120:raise ValueError('Giv beregningsmetoden en kort titel.')
            if not isinstance(method.get('match_terms'),list) or not method['match_terms'] or any(not isinstance(t,str) or not 2<=len(t)<=100 for t in method['match_terms']):raise ValueError('Angiv de opgavetyper, metoden gælder for.')
            method={key:copy.deepcopy(method[key]) for key in ('title','instruction','match_terms')}
        if not isinstance(name,str) or not 1<=len(name)<=240 or '\x00' in name:raise ValueError('Ugyldigt filnavn.')
        name=Path(name.replace('\\','/')).name.strip()
        extension=Path(name).suffix.lower()
        if purpose=='calculation' and extension!='.xlsx':raise ValueError('Beregningsreferencen skal være en XLSX-fil.')
        if extension not in EXTENSIONS:raise ValueError('Vælg DOCX, XLSX, PDF, PPTX, TXT, MD eller et JPG/PNG-billede.')
        if not isinstance(base64_data,str) or len(base64_data)>((MAX_BYTES+2)//3)*4:raise ValueError('Filen må højst fylde 20 MB.')
        try:data=base64.b64decode(base64_data,validate=True)
        except (ValueError,TypeError):raise ValueError('Filen kunne ikke læses. Tilføj den igen.')
        if not data or len(data)>MAX_BYTES:raise ValueError('Vælg en fil på højst 20 MB.')
        digest=hashlib.sha256(data).hexdigest()
        with self.lock:
            existing=next((item for item in self.items if item['subject']==subject and item['scope']==scope and item['sha256']==digest and item.get('purpose','structure')==purpose and not item.get('removed')),None)
            if existing:
                try:
                    if self.fingerprints.digest(self._file(existing))==digest and (purpose!='calculation' or existing['analysis'].get('method')==method and existing['analysis'].get('version')==2):return self._public(existing)
                except (OSError,ValueError):pass
            if sum(item['subject']==subject and item['scope']==scope and not item.get('removed') and item is not existing for item in self.items)>=MAX_REFERENCES:raise ValueError('Der kan tilføjes højst 12 filer pr. fane og fag.')
            key=uuid.uuid4().hex;folder=self.directory/'files'/key;folder.mkdir(parents=True,exist_ok=False)
            target=folder/('reference'+extension)
            try:
                target.write_bytes(data);target.chmod(0o600)
                analysis=calculation_analysis(target,method) if purpose=='calculation' else analyze_reference(target,self.material_reader)
                created=time.strftime('%Y-%m-%dT%H:%M:%S%z')
                item=dict(id=key,subject=subject,scope=scope,name=name,relative_path=str(target.relative_to(self.directory)),sha256=digest,
                          size=len(data),fingerprint=list(ContentFingerprints.stamp(target)),created=created,analysis=analysis,purpose=purpose)
                updated=[dict(previous,removed=True) if previous is existing else previous for previous in self.items]+[item]
                atomic_json(self.path,dict(version=1,items=updated),validator=_valid_store)
                self.items=updated
                return self._public(item)
            except Exception as exc:
                # This new private staging copy has never been published as user data.
                if target.exists():target.unlink()
                if folder.exists():folder.rmdir()
                from xml.etree.ElementTree import ParseError
                if isinstance(exc,(zipfile.BadZipFile,KeyError,ParseError)):
                    raise ValueError('Filens indhold kunne ikke læses. Prøv en gyldig, ulåst udgave.') from exc
                raise

    def remove(self,key,subject,scope):
        self._subject_scope(subject,scope)
        with self.lock:
            updated=copy.deepcopy(self.items)
            item=next((item for item in updated if item['id']==key and item['subject']==subject and item['scope']==scope and not item.get('removed')),None)
            if not item:raise ValueError('Filreferencen blev ikke fundet i dette fag og denne fane.')
            item['removed']=True
            atomic_json(self.path,dict(version=1,items=updated),validator=_valid_store);self.items=updated
            return dict(removed=True,id=key)

    def resolve(self,key):
        with self.lock:
            item=next((item for item in self.items if item['id']==key and not item.get('removed')),None)
            if not item:raise ValueError('Filreferencen blev ikke fundet.')
            path=self._file(item)
            if not path.is_file():raise ValueError('Filen mangler. Tilføj den igen.')
            if self.fingerprints.digest(path)!=item['sha256']:raise ValueError('Referencefilen er ændret. Tilføj den igen, så strukturen kan læses på ny.')
            return path

    def profile(self,subject):
        if subject not in self.subjects:return dict(instruction_references=[],layout_references=[],calculation_references=[])
        with self.lock:
            entries=[]
            for item in self.items:
                if item['subject']!=subject or item.get('removed'):continue
                try:
                    if self.fingerprints.digest(self._file(item))!=item['sha256']:continue
                except (OSError,ValueError):continue
                entry=self._public(item);entry['status']='ready';entry['summary']=_summary(item['analysis']);entries.append(entry)
        return dict(instruction_references=[item for item in entries if item['scope']=='instruction' and item.get('purpose')!='calculation'],
                    layout_references=[item for item in entries if item['scope']=='layout'],
                    calculation_references=[item for item in entries if item.get('purpose')=='calculation'])


def _copy_style_system(source,target):
    """Import real styles and remap numbering, leaving existing answer text intact."""
    from docx.oxml.ns import qn
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    # A Word file without lists has no numbering part (python-docx raises NotImplementedError): its styles are
    # copied all the same, without numbering to remap.
    try:source_numbering=source.part.numbering_part.element
    except (KeyError,NotImplementedError,AttributeError):source_numbering=None
    target_numbering=None
    if source_numbering is not None:
        try:target_numbering=target.part.numbering_part.element
        except NotImplementedError:
            # An answer without lists of its own (a teacher's worksheet) gets a numbering part for the reference's lists.
            from docx.opc.constants import CONTENT_TYPE as CT
            from docx.parts.numbering import NumberingPart
            part=NumberingPart.load(target.part.package.next_partname('/word/numbering%d.xml'),CT.WML_NUMBERING,
                                    b'<w:numbering xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"/>',target.part.package)
            target.part.relate_to(part,RT.NUMBERING);target_numbering=part.element
        except (KeyError,AttributeError):source_numbering=None
    # Danish Word saves Word's own styles under Danish ids ("heading 1" as Overskrift1, "Table Grid" as Tabel-Gitter).
    # Such a style replaces the answer's style of the same name under the answer's id: Word knows its own styles by
    # name (two named "heading 1" is one too many), and the answer's text keeps pointing at it. References follow.
    def name(node):
        found=node.find(qn('w:name'))
        return (node.get(qn('w:type')) or 'paragraph',str(found.get(qn('w:val')) or '').casefold()) if found is not None else None
    styles=[node for node in source.styles.element if node.tag==qn('w:style')];taken={node.get(qn('w:styleId')) for node in styles}
    own={name(node):node.get(qn('w:styleId')) for node in target.styles.element if node.tag==qn('w:style') and name(node)}
    renamed={node.get(qn('w:styleId')):own[name(node)] for node in styles if name(node) in own and own[name(node)] not in taken}
    def follow(node):
        for ref in node.iter(qn('w:basedOn'),qn('w:next'),qn('w:link'),qn('w:pStyle'),qn('w:styleLink'),qn('w:numStyleLink')):
            if ref.get(qn('w:val')) in renamed:ref.set(qn('w:val'),renamed[ref.get(qn('w:val'))])
    mappings={};abstract={}
    for tag,attribute,lookup in (() if source_numbering is None else (('w:abstractNum','w:abstractNumId',abstract),('w:num','w:numId',mappings))):
        values=[_number(n.get(qn(attribute))) for n in target_numbering.findall(qn(tag))]
        highest=max((value for value in values if value is not None),default=-1)
        for node in source_numbering.findall(qn(tag)):
            highest+=1;old=node.get(qn(attribute));lookup[old]=str(highest);new=copy.deepcopy(node);new.set(qn(attribute),str(highest))
            if tag=='w:num':
                ref=new.find(qn('w:abstractNumId'))
                if ref is not None:ref.set(qn('w:val'),abstract.get(ref.get(qn('w:val')),ref.get(qn('w:val'))))
            follow(new);target_numbering.append(new)
    for node in source.styles.element:
        if node.tag not in {qn('w:style'),qn('w:docDefaults')}:continue
        new=copy.deepcopy(node);follow(new)
        if node.get(qn('w:styleId')) in renamed:new.set(qn('w:styleId'),renamed[node.get(qn('w:styleId'))])
        for num in new.findall('.//'+qn('w:numId')):
            if num.get(qn('w:val')) in mappings:num.set(qn('w:val'),mappings[num.get(qn('w:val'))])
            # A list the reference does not define points at nothing, or at one of the answer's own lists ("0" is no list).
            elif num.get(qn('w:val'))!='0' and num.getparent() is not None and num.getparent().getparent() is not None:
                num.getparent().getparent().remove(num.getparent())
        if node.tag==qn('w:style'):
            old=next((style for style in target.styles.element if style.tag==qn('w:style') and style.get(qn('w:styleId'))==new.get(qn('w:styleId'))),None)
        else:old=target.styles.element.find(qn('w:docDefaults'))
        if old is not None:old.getparent().replace(old,new)
        else:target.styles.element.append(new)
    # Source theme controls theme fonts and colors used by the copied styles.
    try:target.part.part_related_by(RT.THEME)._blob=source.part.part_related_by(RT.THEME).blob
    except KeyError:pass


def _style(styles,kind,ids,name):
    """The answer's style of this kind: the first of these ids, else the one with Word's name, else None.

    The reference's styles were copied under their own ids. A name alone can find another style: Danish Word saves
    its heading as the id Overskrift1 named "heading 1", beside the answer's own Heading1 of that name, and another
    program may keep the id Heading1 and call it "Overskrift 1"."""
    found=[style for style in styles if style.type==kind]
    return (next((style for wanted in ids if wanted for style in found if style.style_id==wanted),None)
            or next((style for style in found if (style.name or '').casefold()==str(name or '').casefold()),None))


def _apply_role(paragraph,reference,semantic=True):
    from docx.oxml.ns import qn
    from docx.enum.style import WD_STYLE_TYPE
    if reference.style is not None:
        role=_paragraph_role(reference)
        # A manually bold heading still becomes a semantic Word heading in the
        # answer (the reference's own heading style when it has one); its actual visual font is applied below.
        if semantic and role.startswith('heading') and reference.style.name=='Normal':
            name='Heading '+role[-1]
            ids=[style.style_id for style in reference.part.styles if style.type==WD_STYLE_TYPE.PARAGRAPH and (style.name or '').casefold()==name.casefold()]+['Heading'+role[-1]]
        else:name=reference.style.name;ids=[reference.style.style_id]
        style=_style(paragraph.part.styles,WD_STYLE_TYPE.PARAGRAPH,ids,name)
        if style is not None:paragraph.style=style
    source_pr=reference._p.pPr
    # Remove generic export defaults even when the source paragraph relies
    # entirely on its style; otherwise 6pt direct spacing masks a 12pt style.
    properties={'spacing','ind','jc','keepNext','keepLines','widowControl','tabs','contextualSpacing','pBdr','shd','pageBreakBefore'}
    keep_question=paragraph.paragraph_format.keep_with_next
    target_pr=paragraph._p.get_or_add_pPr()
    for node in list(target_pr):
        if node.tag.split('}')[-1] in properties:target_pr.remove(node)
    if source_pr is not None:
        # No section breaks or old numbering anchors are copied from sample prose.
        for source_node in source_pr:
            if source_node.tag.split('}')[-1] not in properties:continue
            old=target_pr.find(source_node.tag)
            if old is not None:target_pr.remove(old)
            target_pr.append(copy.deepcopy(source_node))
    if keep_question and (source_pr is None or source_pr.find(qn('w:keepNext')) is None):paragraph.paragraph_format.keep_with_next=True
    # Direct font settings override previously generated generic Calibri sizes.
    props=_font_properties(reference)
    from docx.shared import Pt,RGBColor
    for run in paragraph.runs:
        if props.get('name'):run.font.name=props['name']
        if props.get('size'):run.font.size=Pt(props['size'])
        if props.get('color'):run.font.color.rgb=RGBColor.from_string(props['color'])
        # Preserve meaningful answer emphasis; body bold is not copied from a
        # single long emphasized fragment in an example.
        if _paragraph_role(reference)!='body':
            if 'bold' in props:run.font.bold=props['bold']
            if 'italic' in props:run.font.italic=props['italic']


def _apply_table(table,reference,available_width):
    from docx.oxml.ns import qn
    from docx.shared import Emu
    from docx.enum.style import WD_STYLE_TYPE
    if table.style is not None and reference.style is not None:
        # Danish Word saves "Table Grid" as the id Tabel-Gitter: the copied style itself, as for paragraphs (_style).
        style=_style(table.part.styles,WD_STYLE_TYPE.TABLE,[reference.style.style_id],reference.style.name)
        if style is not None:table.style=style
    for node in list(table._tbl.tblPr):
        if node.tag!=qn('w:tblW'):table._tbl.tblPr.remove(node)
    for node in reference._tbl.tblPr:
        if node.tag not in {qn('w:tblW'),qn('w:tblpPr')}:table._tbl.tblPr.append(copy.deepcopy(node))
    widths=[int(column.width or 0) for column in reference.columns]
    if len(widths)==len(table.columns) and sum(widths):
        target_widths=[int(available_width*width/sum(widths)) for width in widths]
        table.autofit=False
        for column,width in zip(table.columns,target_widths):column.width=Emu(width)
        for row in table.rows:
            for cell,width in zip(row.cells,target_widths):cell.width=Emu(width)
    for index,row in enumerate(table.rows):
        if not reference.rows:break
        source_row=reference.rows[0 if index==0 else min(1,len(reference.rows)-1)]
        source_pr=source_row._tr.trPr
        if source_pr is not None:
            tr_pr=row._tr.get_or_add_trPr()
            for node in source_pr:
                if node.tag==qn('w:trHeight'):continue
                old=tr_pr.find(node.tag)
                if old is not None:tr_pr.remove(old)
                tr_pr.append(copy.deepcopy(node))
        for column,cell in enumerate(row.cells):
            if column>=len(source_row.cells):continue
            source_cell=source_row.cells[column]
            if source_cell._tc.tcPr is not None:
                tc_pr=cell._tc.get_or_add_tcPr()
                for node in source_cell._tc.tcPr:
                    if node.tag in {qn('w:tcW'),qn('w:gridSpan'),qn('w:vMerge')}:continue
                    old=tc_pr.find(node.tag)
                    if old is not None:tc_pr.remove(old)
                    tc_pr.append(copy.deepcopy(node))
            if source_cell.paragraphs:
                for paragraph in cell.paragraphs:_apply_role(paragraph,source_cell.paragraphs[0],semantic=False)


def apply_word_reference(document,references):
    """Apply a retained Word reference to a *new* document, never its sample text.

    Later layout files win over instruction files. Other reference formats still
    provide their measured structural profile to the model but cannot supply
    exact editable Word styles.
    """
    from docx import Document
    candidates=[entry for entry in references or [] if isinstance(entry,dict) and Path(str(entry.get('path',''))).suffix.lower()=='.docx']
    candidates.sort(key=lambda entry:entry.get('scope')=='layout')
    if not candidates:return dict(applied=False,reason='Ingen DOCX-reference til præcis Word-formatering.')
    entry=candidates[-1];path=Path(entry['path'])
    if not path.is_file():raise ValueError('Referencefilen mangler: '+entry.get('name',path.name))
    if entry.get('sha256') and hashlib.sha256(path.read_bytes()).hexdigest()!=entry['sha256']:raise ValueError('Referencefilen er ændret. Tilføj den igen før dokumentet dannes.')
    with checked_office_zip(path):pass
    reference=Document(path)
    # Capture role assignments before replacing styles: a custom heading style
    # in the new document may otherwise resolve differently after the import.
    targets=[(paragraph,_paragraph_role(paragraph,infer_manual=False)) for paragraph in document.paragraphs]
    roles={}
    for paragraph in reference.paragraphs:
        if paragraph.text.strip():roles.setdefault(_paragraph_role(paragraph),paragraph)
    _copy_style_system(reference,document)
    for index,section in enumerate(document.sections):
        source=reference.sections[min(index,len(reference.sections)-1)]
        for field in ('orientation','page_width','page_height','top_margin','bottom_margin','left_margin','right_margin','header_distance','footer_distance'):
            value=getattr(source,field)
            if value is not None:setattr(section,field,value)
    applied_roles=set()
    for paragraph,role in targets:
        sample=roles.get(role)
        if sample is not None:_apply_role(paragraph,sample);applied_roles.add(role)
    width=int(document.sections[0].page_width-document.sections[0].left_margin-document.sections[0].right_margin)
    table_count=0
    for table in document.tables:
        source=next((sample for sample in reference.tables if len(sample.columns)==len(table.columns)),None)
        if source is not None:_apply_table(table,source,width);table_count+=1
    document.core_properties.keywords=' '.join(filter(None,[document.core_properties.keywords,'lectio-reference:'+entry.get('id','')])).strip()
    return dict(applied=True,reference_id=entry.get('id',''),reference_name=entry.get('name',path.name),roles=sorted(applied_roles),tables=table_count,
                notice='Indholdet er nyt; referencefilens skrifttyper, margener og tilgængelige tabelmønstre er overført.')
