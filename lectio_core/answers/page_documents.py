"""Combine a book page's existing Word work without changing its task receipts."""
import copy
import os
import posixpath
import tempfile
from pathlib import Path

from lxml import etree

from lectio_core.foundation.archives import safe_xml

from lectio_core.answers.docx_copy import add_definition,numbering_part
from lectio_core.answers.task_documents import (word_style,modern_word_document,
    task_display_title, task_document_title)

W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
WP='http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'
NS={'w':W}
PAGE_DOCUMENT_VERSION=2


def _tag(name):return '{'+W+'}'+name


class _DocumentImport:
    """Import body XML plus its OPC relationships, styles and numbering."""
    def __init__(self, source, destination, state):
        self.source=source;self.destination=destination;self.state=state
        self.styles={};self.numbers={};self.abstracts={};self.pictures={}

    def _part_name(self, source):
        from docx.opc.packuri import PackURI
        suffix=posixpath.splitext(str(source.partname))[1] or '.bin'
        while True:
            self.state['part_number']+=1
            name='/word/page-merge/part'+str(self.state['part_number'])+suffix
            if name not in self.state['part_names']:
                self.state['part_names'].add(name);return PackURI(name)

    def copy_part(self, part, relationship_type):
        from docx.opc.part import PartFactory
        if part is self.source.part:return self.destination.part
        key=id(part)
        if key in self.state['parts']:return self.state['parts'][key]
        clone=PartFactory(self._part_name(part),part.content_type,relationship_type,part.blob,self.destination.part.package)
        self.state['parts'][key]=clone
        # A copied part keeps its own rIds. Only the root document's rIds need
        # rewriting, so charts, linked workbooks and embedded images stay valid.
        for relation in part.rels.values():
            target=relation.target_ref if relation.is_external else self.copy_part(relation.target_part,relation.reltype)
            clone.rels.add_relationship(relation.reltype,target,relation.rId,relation.is_external)
        return clone

    def relationships(self, node, source_part=None, destination_part=None):
        source_part=source_part or self.source.part;destination_part=destination_part or self.destination.part
        if source_part is destination_part:return
        for element in node.iter():
            for attribute,value in list(element.attrib.items()):
                if not attribute.startswith('{'+R+'}'):continue
                relation=source_part.rels.get(value)
                if relation is None:raise ValueError('Dokumentets filhenvisning mangler: '+value)
                target=relation.target_ref if relation.is_external else self.copy_part(relation.target_part,relation.reltype)
                element.set(attribute,destination_part.relate_to(target,relation.reltype,is_external=relation.is_external))

    def style(self, style_id):
        if style_id in self.styles:return self.styles[style_id]
        original=self.source.styles.element.find("w:style[@w:styleId='"+style_id+"']",NS)
        if original is None:return style_id
        target=self.destination.styles.element
        found=target.find("w:style[@w:styleId='"+style_id+"']",NS)
        new_id=style_id
        if found is not None or new_id in self.styles.values():
            number=1
            while target.find("w:style[@w:styleId='pm"+str(number)+'_'+style_id+"']",NS) is not None or 'pm'+str(number)+'_'+style_id in self.styles.values():number+=1
            new_id='pm'+str(number)+'_'+style_id
        self.styles[style_id]=new_id
        clone=copy.deepcopy(original);clone.set(_tag('styleId'),new_id)
        clone.attrib.pop(_tag('default'),None)
        if style_id=='Normal':
            # Different documents may use the same empty Normal style while
            # inheriting different document defaults. Preserve those defaults
            # on this document's imported Normal style.
            for default,property_name in [('pPrDefault','pPr'),('rPrDefault','rPr')]:
                defaults=self.source.styles.element.find('w:docDefaults/w:'+default+'/w:'+property_name,NS)
                if defaults is None:continue
                properties=clone.find('w:'+property_name,NS)
                if properties is None:properties=etree.SubElement(clone,_tag(property_name))
                for child in defaults:
                    existing=properties.find(child.tag)
                    if existing is None:properties.append(copy.deepcopy(child))
                    else:
                        for name,value in child.attrib.items():
                            if name not in existing.attrib:existing.set(name,value)
        for element in clone.iter():
            if element.tag in {_tag('basedOn'),_tag('next'),_tag('link')}:
                value=element.get(_tag('val'))
                if value:element.set(_tag('val'),self.style(value))
        self.theme_fonts(clone)
        self.formatting(clone);self.relationships(clone,self.source.part._styles_part,self.destination.part._styles_part)
        target.append(clone);return new_id

    def theme_fonts(self, node):
        from docx.opc.constants import RELATIONSHIP_TYPE as RT
        try:root=safe_xml(self.source.part.part_related_by(RT.THEME).blob)
        except (KeyError,ValueError):return
        drawing='http://schemas.openxmlformats.org/drawingml/2006/main'
        for fonts in node.iter(_tag('rFonts')):
            for attribute,script in [('ascii','latin'),('hAnsi','latin'),('eastAsia','ea'),('cs','cs')]:
                theme=fonts.get(_tag(attribute+'Theme'))
                if not theme:continue
                family='majorFont' if theme.startswith('major') else 'minorFont'
                face=root.find('.//{'+drawing+'}fontScheme/{'+drawing+'}'+family+'/{'+drawing+'}'+script)
                if face is not None and face.get('typeface'):
                    if not fonts.get(_tag(attribute)):fonts.set(_tag(attribute),face.get('typeface'))
                    fonts.attrib.pop(_tag(attribute+'Theme'),None)

    def numbering(self, number_id):
        if number_id in self.numbers:return self.numbers[number_id]
        from docx.opc.constants import RELATIONSHIP_TYPE as RT
        # A file without lists has no numbering part (python-docx raises NotImplementedError for it): a source
        # without one has nothing to bring (numId 0 is Word's "no number"), a destination without one gets one.
        try:source=self.source.part.part_related_by(RT.NUMBERING)
        except KeyError:return number_id
        original=source.element.find("w:num[@w:numId='"+number_id+"']",NS)
        if original is None:return number_id
        destination=numbering_part(self.destination)
        existing=[int(n.get(_tag('numId'))) for n in destination.element.findall('w:num',NS)]+[int(n) for n in self.numbers.values()]
        new_id=str(max(existing,default=0)+1);self.numbers[number_id]=new_id
        clone=copy.deepcopy(original);clone.set(_tag('numId'),new_id)
        abstract=clone.find('w:abstractNumId',NS)
        if abstract is not None:abstract.set(_tag('val'),self.abstract_numbering(abstract.get(_tag('val')),source,destination))
        self.formatting(clone);self.relationships(clone,source,destination)
        add_definition(destination.element,clone);return new_id

    def abstract_numbering(self, abstract_id, source, destination):
        if abstract_id in self.abstracts:return self.abstracts[abstract_id]
        original=source.element.find("w:abstractNum[@w:abstractNumId='"+abstract_id+"']",NS)
        if original is None:raise ValueError('Dokumentets punktopstilling mangler en definition.')
        existing=[int(n.get(_tag('abstractNumId'))) for n in destination.element.findall('w:abstractNum',NS)]+[int(n) for n in self.abstracts.values()]
        new_id=str(max(existing,default=-1)+1);self.abstracts[abstract_id]=new_id
        clone=copy.deepcopy(original);clone.set(_tag('abstractNumId'),new_id)
        for element in clone.iter(_tag('lvlPicBulletId')):
            value=element.get(_tag('val'))
            if value not in self.pictures:
                picture=source.element.find("w:numPicBullet[@w:numPicBulletId='"+value+"']",NS)
                if picture is None:raise ValueError('Billedet i dokumentets punktopstilling mangler.')
                used=[int(n.get(_tag('numPicBulletId'))) for n in destination.element.findall('w:numPicBullet',NS)]
                self.pictures[value]=str(max(used,default=-1)+1)
                picture=copy.deepcopy(picture);picture.set(_tag('numPicBulletId'),self.pictures[value]);self.relationships(picture,source,destination)
                destination.element.insert(0,picture)
            element.set(_tag('val'),self.pictures[value])
        self.formatting(clone);self.relationships(clone,source,destination)
        add_definition(destination.element,clone)
        return new_id

    def formatting(self, node):
        for paragraph in node.iter(_tag('p')):
            properties=paragraph.find('w:pPr',NS)
            if properties is None:properties=etree.Element(_tag('pPr'));paragraph.insert(0,properties)
            if properties.find('w:pStyle',NS) is None:
                style=etree.Element(_tag('pStyle'));style.set(_tag('val'),self.style('Normal'));properties.insert(0,style)
        for element in list(node.iter()):
            if element.tag in {_tag('pStyle'),_tag('rStyle'),_tag('tblStyle')}:
                value=element.get(_tag('val'))
                if value:element.set(_tag('val'),self.style(value))
            elif element.tag==_tag('numId'):
                value=element.get(_tag('val'))
                if value:element.set(_tag('val'),self.numbering(value))

    def notes(self, node):
        from docx.opc.part import XmlPart
        from docx.oxml import parse_xml
        from docx.opc.constants import RELATIONSHIP_TYPE as RT
        definitions=[('footnotes','footnote',{'footnoteReference'},RT.FOOTNOTES),
                     ('endnotes','endnote',{'endnoteReference'},RT.ENDNOTES),
                     ('comments','comment',{'commentReference','commentRangeStart','commentRangeEnd'},RT.COMMENTS)]
        for root_name,child_name,references,relation_type in definitions:
            references=[element for element in node.iter() if element.tag in {_tag(name) for name in references}]
            if not references:continue
            try:source_part=self.source.part.part_related_by(relation_type)
            except KeyError:raise ValueError('En note eller kommentar i dokumentet mangler sin tekst.')
            source_root=safe_xml(source_part.blob)
            try:destination_part=self.destination.part.part_related_by(relation_type)
            except KeyError:
                root=parse_xml(('<w:'+root_name+' xmlns:w="'+W+'" xmlns:r="'+R+'"/>').encode())
                destination_part=XmlPart(self._part_name(source_part),source_part.content_type,root,self.destination.part.package)
                self.destination.part.relate_to(destination_part,relation_type)
            destination_root=destination_part._element if hasattr(destination_part,'_element') else safe_xml(destination_part.blob)
            used=[int(child.get(_tag('id'))) for child in destination_root if str(child.get(_tag('id')) or '').lstrip('-').isdigit()]
            next_id=max([0,*used])+1;mapping={}
            for reference in references:
                value=reference.get(_tag('id'))
                if value not in mapping:
                    original=source_root.find("w:"+child_name+"[@w:id='"+str(value)+"']",NS)
                    if original is None:raise ValueError('En note eller kommentar i dokumentet kunne ikke læses.')
                    clone=copy.deepcopy(original);mapping[value]=str(next_id);next_id+=1;clone.set(_tag('id'),mapping[value])
                    self.formatting(clone);self.relationships(clone,source_part,destination_part);destination_root.append(clone)
                reference.set(_tag('id'),mapping[value])
            if not hasattr(destination_part,'_element'):destination_part._blob=etree.tostring(destination_root,xml_declaration=True,encoding='UTF-8',standalone=True)

    def object_ids(self, node):
        bookmarks={}
        for element in node.iter():
            if element.tag=='{'+WP+'}docPr':
                self.state['drawing_id']+=1;element.set('id',str(self.state['drawing_id']))
            elif element.tag==_tag('bookmarkStart'):
                old=element.get(_tag('id'));self.state['bookmark_id']+=1;bookmarks[old]=str(self.state['bookmark_id']);element.set(_tag('id'),bookmarks[old])
                name=element.get(_tag('name'))
                if name in self.state['bookmark_names']:
                    new_name=name+'_pm'+str(self.state['bookmark_id']);self.state['bookmark_renames'][name]=new_name;element.set(_tag('name'),new_name)
                self.state['bookmark_names'].add(element.get(_tag('name')))
        for element in node.iter():
            if element.tag==_tag('bookmarkEnd') and element.get(_tag('id')) in bookmarks:element.set(_tag('id'),bookmarks[element.get(_tag('id'))])
            if element.tag==_tag('hyperlink') and element.get(_tag('anchor')) in self.state['bookmark_renames']:element.set(_tag('anchor'),self.state['bookmark_renames'][element.get(_tag('anchor'))])


def _inputs(inputs, tasks):
    result=[];seen={}
    for value in inputs:
        entry=dict(value) if isinstance(value,dict) else dict(path=value)
        path=Path(entry.get('path') or entry.get('file') or '').resolve()
        if path.suffix.lower()!='.docx' or not path.is_file():raise ValueError('En af sidens Word-filer findes ikke: '+str(path))
        members=list(entry.get('tasks') or entry.get('group_tasks') or tasks or [])
        if str(path) in seen:
            old=seen[str(path)]
            for task in members:
                if task not in old['tasks']:old['tasks'].append(task)
            for task in entry.get('source_tasks') or members:
                if task not in old['source_tasks']:old['source_tasks'].append(task)
            continue
        entry=dict(path=path,tasks=members,source_tasks=list(entry.get('source_tasks') or members));seen[str(path)]=entry;result.append(entry)
    return result


def _member_names(task):
    from lectio_core.answers.task_documents import task_section_title
    from lectio_core.tasks.material_references import link_label
    names={str(value) for value in [task.get('task_title') or task.get('title'),task_display_title(task),
        task_display_title(task,include_book=True),task_section_title(task),*task.get('section_titles',[]),*task.get('answer_heading_aliases',[])] if value}
    # A task saved with its link in the name ("Opgave 2.1: … https://og.systime.dk/…") is headed without it.
    return names|{link_label(name) for name in names}


def _remove_task_marks(body):
    """The marks only say where a task starts; they are not left in the finished document."""
    from lectio_core.worksheets.teacher_template import TASK_MARK_PREFIX
    for start in list(body.iter(_tag('bookmarkStart'))):
        if str(start.get(_tag('name')) or '').startswith(TASK_MARK_PREFIX):
            number=start.get(_tag('id'));parent=start.getparent()
            for end in [node for node in parent if node.tag==_tag('bookmarkEnd') and node.get(_tag('id'))==number]:parent.remove(end)
            parent.remove(start)


def _scope_teacher_sheet(body, source, selected, source_tasks):
    """A teacher's sheet has no heading per task: the sheet comes first, and each other task follows at its mark.

    Tasks answered inside the sheet itself cannot be told apart, so they keep the sheet together.
    """
    from lectio_core.answers.document_presentation import TEACHER_SHEET
    from lectio_core.tasks.processed_tasks import task_key
    from lectio_core.worksheets.teacher_template import appended_task_mark
    if source.core_properties.category!=TEACHER_SHEET:return False
    marks={appended_task_mark(task_key(task)):task_key(task) for task in source_tasks}
    owners=[];owner=None
    for node in body:
        if node.tag==_tag('p'):
            owner=next((marks[start.get(_tag('name'))] for start in node.iter(_tag('bookmarkStart')) if start.get(_tag('name')) in marks),owner)
        owners.append((node,owner))
    marked={key for _,key in owners if key}
    for node,key in owners:
        if node.tag!=_tag('sectPr') and not (key in selected if key else selected-marked):body.remove(node)
    _remove_task_marks(body)
    return True


def _scope_body(body, source, selected_tasks, source_tasks):
    """Select exact saved task sections when one answer spans several pages."""
    from lectio_core.tasks.processed_tasks import task_key
    from docx.text.paragraph import Paragraph
    selected={task_key(task) for task in selected_tasks};all_tasks={task_key(task) for task in source_tasks}
    if not(all_tasks-selected):return
    from lectio_core.answers.task_answers import _reference
    names={};references={}
    for task in source_tasks:
        for name in _member_names(task):names.setdefault(name,set()).add(task_key(task))
        # As in the answer split: "Opgave 18.9 Danalock" is exercise 18.9 under the teacher's own title.
        ref=_reference(task.get('title',''))
        if ref:references.setdefault(ref,set()).add(task_key(task))
    active=None;keep=[];found=set();observed=set()
    for node in body:
        if node.tag==_tag('p'):
            paragraph=Paragraph(node,source);text=paragraph.text.strip()
            keys=(names.get(text) or references.get(_reference(text))) if paragraph.style.name.startswith(('Heading','Title')) else None
            if keys:
                observed.update(keys)
                if keys&selected and keys-selected:raise ValueError('Sidens opgaveafsnit har ikke entydige overskrifter i den gemte fil.')
                active=bool(keys&selected);found.update(keys&selected)
        if active is not False:keep.append(node)
    if not selected<=found or not all_tasks<=observed:
        if not _scope_teacher_sheet(body,source,selected,source_tasks):raise ValueError('Sidens opgaveafsnit kunne ikke adskilles sikkert i den gemte fil.')
        return
    for node in list(body):
        if node not in keep:body.remove(node)
    _remove_task_marks(body)


def _same_title(a,b):
    import re,unicodedata
    key=lambda text:' '.join(re.sub(r'[^\w]+',' ',unicodedata.normalize('NFC',str(text or '')).casefold()).split())
    return bool(key(a)) and key(a)==key(b)


def merge_page_documents(output_path, inputs=None, *, tasks=None, title=None, role='Besvarelse',module_title=None,payload_title=None,reading_sources=()):
    """Write one new page document from closed working copies; never overwrite inputs.

    ``inputs`` accepts paths or ``{'path': path, 'tasks': atomic_tasks}`` records.
    A shared answer file is copied once. The return value is the saved path.
    """
    from docx import Document
    if isinstance(output_path,(list,tuple)) and isinstance(inputs,(str,Path)):output_path,inputs=inputs,output_path
    entries=_inputs(inputs or [],tasks)
    if not entries:raise ValueError('Der er ingen Word-filer at samle for siden.')
    target=Path(output_path).resolve()
    if target.suffix.lower()!='.docx':raise ValueError('Den samlede side skal gemmes som et Word-dokument.')
    if any(target==entry['path'] for entry in entries):raise ValueError('En eksisterende arbejdsfil må ikke overskrives ved samling.')
    if target.exists():raise FileExistsError('Den samlede arbejdsfil findes allerede og må ikke overskrives: '+str(target))
    all_tasks=list(tasks or [task for entry in entries for task in entry['tasks']])
    page_title=title or task_document_title(all_tasks)
    documents=[Document(str(entry['path'])) for entry in entries]
    if reading_sources:
        from lectio_core.books.reading_documents import _remove_prefix
        for document in documents:_remove_prefix(document)
    # A presentation's preparation keeps the look it has when its page holds other tasks too: the passes that set
    # questions and answers leave a file with the mark alone, and the other tasks had them in their own files.
    from lectio_core.answers.preparation_document import PREP_MARK,is_preparation
    prepared=any(is_preparation(document) for document in documents)
    destination=documents[0]
    original_bodies=[copy.deepcopy(document.element.body) for document in documents]
    for node in list(destination.element.body):
        if node.tag!=_tag('sectPr'):destination.element.body.remove(node)
    destination.add_paragraph(page_title,word_style(destination,'Title'))
    module_title=' '.join(str(module_title or payload_title or '').split())
    state=dict(parts={},part_names={str(part.partname) for part in destination.part.package.iter_parts()},part_number=0,drawing_id=0,bookmark_id=0,bookmark_names=set(),bookmark_renames={})
    for entry,source,body in zip(entries,documents,original_bodies):
        known_titles={task_document_title(entry['tasks']),task_document_title(entry['tasks'],include_book=True),page_title}
        known_titles.update({task_document_title(entry['source_tasks']),task_document_title(entry['source_tasks'],include_book=True)})
        known_titles.update('; '.join(task_display_title(task,include_book=include_book) for task in entry['tasks']) for include_book in (False,True))
        known_titles.update('; '.join(task_display_title(task,include_book=include_book) for task in entry['source_tasks']) for include_book in (False,True))
        known_titles.add('; '.join(str(task.get('task_title') or task.get('title') or '') for task in entry['source_tasks']))
        _scope_body(body,source,entry['tasks'],entry['source_tasks'])
        # Relabel a detached body rather than altering the opened input package. (present_task_document is not
        # run on the source: the first source is the destination, which holds only the page title by now, and a
        # page title other than this file's own title got a second Title paragraph above it.)
        from docx.text.paragraph import Paragraph
        names={}
        for task in entry['tasks']:
            from lectio_core.answers.task_documents import task_section_title
            for name in (task.get('task_title') or task.get('title'),task_display_title(task),task_display_title(task,include_book=True)):
                if name:names[str(name)]=task_section_title(task)
        task_headings=any(Paragraph(node,source).style.name.startswith(('Heading','Title')) and Paragraph(node,source).text.strip() in names for node in body if node.tag==_tag('p'))
        title_dropped=False;leading=True;header_lines={'Besvarelse og forklaringer'}|({module_title} if module_title else set())
        for node in list(body):
            if node.tag==_tag('sectPr'):body.remove(node);continue
            if node.tag==_tag('p'):
                paragraph=Paragraph(node,source);text=paragraph.text.strip();style=paragraph.style.name
                if style=='Title' and text in known_titles:body.remove(node);continue
                if task_headings and leading and text in header_lines:body.remove(node);continue
                if style.startswith(('Heading','Title')) and text in names:paragraph.text=names[text];leading=False
                # One task on the page: its heading would repeat the page title right under it.
                if len(entries)==1 and len(all_tasks)==1 and style.startswith('Heading') and _same_title(paragraph.text,page_title) and not title_dropped:body.remove(node);title_dropped=True;continue
        importer=_DocumentImport(source,destination,state)
        if source is not destination:
            importer.formatting(body);importer.relationships(body);importer.notes(body)
        importer.object_ids(body)
        # Before the section properties when there are some; a body without them is appended to (inserting at
        # len-1 put the content in reverse order then).
        section=destination.element.body.find(_tag('sectPr'))
        for node in list(body):
            if section is not None:section.addprevious(node)
            else:destination.element.body.append(node)
    modern_word_document(destination);destination.core_properties.title=page_title
    from lectio_core.books.reading_documents import prepend_assigned_reading
    prepend_assigned_reading(destination,reading_sources,module_titles=[module_title,payload_title])
    destination.core_properties.comments='lectio-page-document-v2'
    if prepared:destination.core_properties.keywords=PREP_MARK
    target.parent.mkdir(parents=True,exist_ok=True)
    descriptor,temporary=tempfile.mkstemp(prefix='.'+target.stem+'-',suffix='.docx',dir=target.parent)
    os.close(descriptor)
    try:
        destination.save(temporary)
        with open(temporary,'rb') as stream:os.fsync(stream.fileno())
        os.replace(temporary,target)
    finally:Path(temporary).unlink(missing_ok=True)
    return str(target)
