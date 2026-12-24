"""Put explicitly assigned book reading before the work it supports.

Only already resolved local sources are used. This never searches Lectio or
generates a new answer, and source documents are never modified.
"""
import copy
import re
from pathlib import Path

from lectio_core.books.printed_books import page_reference_details, normalized
from lectio_core.answers.task_documents import _task_pages


READING_DOCUMENT_VERSION=1
_START='lectio_reading_start'
_END='lectio_reading_end'


def reading_page_label(pages):
    values=sorted(set(pages));ranges=[]
    for value in values:
        if ranges and ranges[-1][-1]+1==value:ranges[-1].append(value)
        else:ranges.append([value])
    return 'Side '+', '.join(str(r[0]) if len(r)==1 else f'{r[0]}–{r[-1]}' for r in ranges)


def _same_book(source, task):
    if source.get('book_id') and task.get('book_id'):
        return source['book_id']==task['book_id']
    if source.get('book_title') and task.get('book_title'):
        return normalized(source['book_title'])==normalized(task['book_title'])
    left=source.get('source_file') or source.get('file')
    right=task.get('source_file') or task.get('file')
    if not left or not right:return False
    # Legacy sources kept the exact chapter path, but not its book ID.
    a,b=Path(left).resolve(),Path(right).resolve()
    for parent in [a.parent,*a.parents[:4]]:
        if (parent/'Bogdata.json').is_file():return b.is_relative_to(parent)
    return a.parent==b.parent


def assigned_readings(payload, tasks, sources=()):
    """Select explicit reading pages from the same resolved book as the tasks."""
    tasks=[task for task in tasks if not task.get('error') and task.get('source_kind') in (None,'','opgave','case')]
    text='\n'.join(str(payload.get(key) or '') for key in ('note','homework_text','other_text','description'))
    try:requested=set().union(*(pages for pages,kind,_ in page_reference_details(text) if kind=='reading'))
    except ValueError:return []
    if not requested or not tasks:return []
    candidates=[*sources,*payload.get('_task_scope_sources',[]),*payload.get('sources',[]),*payload.get('links',[])]
    result=[];seen=set()
    for source in candidates:
        if source.get('error') or source.get('source_kind') not in {'teori','tekst'}:continue
        pages=set(_task_pages(source))
        if not pages or not pages&requested or not any(_same_book(source,task) for task in tasks):continue
        path=source.get('source_file') or source.get('file') or ''
        key=(str(Path(path).resolve()) if path else '',source.get('title',''),tuple(sorted(pages)))
        if key in seen:continue
        seen.add(key)
        # A chapter range is not proof of where individual page boundaries lie.
        # Word files with real page markers can still be selected precisely.
        book_title=source.get('book_title') or next((task.get('book_title') for task in tasks if _same_book(source,task) and task.get('book_title')),'')
        result.append(dict(source,source_file=path,book_title=book_title,reading_pages=sorted(pages&requested),
                           reading_scope_exact=pages<=requested))
    return result


def reading_signature(sources, fingerprint):
    result=[]
    for source in sources:
        path=Path(source['source_file']) if source.get('source_file') else None
        stamp=fingerprint(path) if path and path.is_file() else None
        result.append([str(path or ''),stamp,source.get('title'),source.get('reading_pages'),
                       source.get('section_start'),source.get('section_end'),source.get('text','') if stamp is None else ''])
    return [READING_DOCUMENT_VERSION,result]


def _source_body(source):
    from docx import Document
    from docx.text.paragraph import Paragraph
    from docx.oxml.ns import qn
    path=Path(source.get('source_file') or '')
    if path.suffix.lower()!='.docx' or not path.is_file():return None,[]
    document=Document(path);body=list(document.element.body);nodes=[]
    markers=[]
    for index,node in enumerate(body):
        if node.tag==qn('w:p'):
            match=re.fullmatch(r'(?i)(?:side|page|p[aá]gina)\s+(\d+)\s*',Paragraph(node,document).text.strip())
            if match:markers.append((index,int(match[1])))
    if markers:
        wanted=set(source['reading_pages']);found=set()
        for number,(start,page) in enumerate(markers):
            if page not in wanted:continue
            found.add(page);end=markers[number+1][0] if number+1<len(markers) else len(body)
            nodes.extend(copy.deepcopy(n) for n in body[start+1:end] if n.tag!=qn('w:sectPr'))
        if found==wanted:return document,nodes
        return document,[]
    if not source.get('reading_scope_exact'):return document,[]
    titles=set(source.get('section_titles') or [source.get('title','')]);active=bool(source.get('whole_document'))
    for index,node in enumerate(body):
        if node.tag==qn('w:sectPr'):continue
        if source.get('section_start') is not None and source.get('section_end') is not None:
            if source['section_start']<=index<source['section_end']:nodes.append(copy.deepcopy(node))
            continue
        if node.tag==qn('w:p'):
            paragraph=Paragraph(node,document);style=paragraph.style.name
            if style=='Title' or style=='Subtitle':continue
            if paragraph.text.strip() in titles:active=True
            elif active and style=='Heading 1':break
        if active:nodes.append(copy.deepcopy(node))
    return document,nodes


def _remove_prefix(document):
    from docx.oxml.ns import qn
    body=document.element.body;active=False;removed=False
    for node in list(body):
        names={bookmark.get(qn('w:name')) for bookmark in node.iter(qn('w:bookmarkStart'))}
        if _START in names:active=True
        ending=_END in names
        if active:body.remove(node);removed=True
        if ending:break
    return removed


def clean_module_header(document, module_titles=()):
    """Remove known generated metadata only, before the first task section."""
    from lectio_core.answers.document_presentation import strip_document_boilerplate
    strip_document_boilerplate(document,module_titles=module_titles)


def prepend_assigned_reading(document, readings, *, module_titles=()):
    """Copy exact book wording and vocabulary before tasks, keeping answer edits."""
    from docx import Document
    from docx.text.paragraph import Paragraph
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor
    from lectio_core.answers.page_documents import _DocumentImport
    from lectio_core.answers.task_documents import word_style
    clean_module_header(document,module_titles)
    removed=_remove_prefix(document)
    if not readings:
        # The lesson no longer assigns reading: its old pages go, and the tasks start on the first page again.
        if removed:
            first=next((p for p in document.paragraphs if p.text.strip()),None)
            if first:first.paragraph_format.page_break_before=None
        return
    prefix=Document();first=prefix.add_paragraph(reading_page_label(p for r in readings for p in r['reading_pages']),'Title')
    books=list(dict.fromkeys(r.get('book_title') for r in readings if r.get('book_title')))
    if books:prefix.add_paragraph(' · '.join(books))
    state=dict(parts={},part_names={str(part.partname) for part in document.part.package.iter_parts()},part_number=0,
               drawing_id=10000,bookmark_id=10000,bookmark_names=set(),bookmark_renames={})
    nodes=[first._p,*[p._p for p in prefix.paragraphs[1:]]]
    for reading in readings:
        source,body=_source_body(reading)
        if body:
            importer=_DocumentImport(source,document,state)
            for node in body:
                importer.formatting(node);importer.relationships(node);importer.notes(node);importer.object_ids(node)
                nodes.append(node)
        else:
            # Text-only resolved PDF/OCR sources retain their verified wording.
            lines=reading.get('text','').splitlines() if reading.get('reading_scope_exact') and not source else []
            if lines:
                for index,line in enumerate(lines):
                    if line.strip():nodes.append(prefix.add_paragraph(line.strip(),'Heading 1' if index==0 else 'Normal')._p)
            else:nodes.append(prefix.add_paragraph(reading_page_label(reading['reading_pages'])+' kunne ikke afgrænses i det lokale boguddrag.')._p)
    ending=prefix.add_paragraph();nodes.append(ending._p)
    for node,name,number in [(nodes[0],_START,'99001'),(ending._p,_END,'99002')]:
        start=OxmlElement('w:bookmarkStart');start.set(qn('w:name'),name);start.set(qn('w:id'),number)
        end=OxmlElement('w:bookmarkEnd');end.set(qn('w:id'),number);node.append(start);node.append(end)
    # Native Word may localize style IDs (Title -> Titel). Resolve names in the
    # destination instead of inserting the scratch document's English IDs.
    own_nodes=set(prefix.element.body)
    for node in nodes:
        if node in own_nodes:
            name=Paragraph(node,prefix).style.name
            Paragraph(node,document).style=word_style(document,name)
    body=document.element.body
    first_task=next((p for p in document.paragraphs if p.text.strip()),None)
    if first_task:first_task.paragraph_format.page_break_before=True
    for index,node in enumerate(nodes):body.insert(index,node)
    title_style=word_style(document,'Title');title_style.font.color.rgb=RGBColor(0,0,0)
    for border in list(title_style.element.xpath('.//w:pBdr')):border.getparent().remove(border)
    for paragraph in document.paragraphs:
        if paragraph.style.name=='Title':
            for border in list(paragraph._p.xpath('./w:pPr/w:pBdr')):border.getparent().remove(border)
    # Reading stays compact; no worksheet answer spaces are inserted here.
    for paragraph in document.paragraphs:
        if paragraph._p is ending._p:break
        if not paragraph.style.name.startswith(('Heading','Title')):
            paragraph.paragraph_format.line_spacing=1.15
            paragraph.paragraph_format.space_after=Pt(8)
    available=int(document.sections[0].page_width-document.sections[0].left_margin-document.sections[0].right_margin)
    for shape in document.inline_shapes:
        if shape.width>available:
            ratio=available/shape.width;shape.width=available;shape.height=int(shape.height*ratio)
