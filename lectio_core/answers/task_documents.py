"""Human-readable task titles shared by generated and remembered Word files."""
import re
import unicodedata
import os
import tempfile
import zipfile
import json
import hashlib
from functools import lru_cache
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from lxml import etree

from lectio_core.foundation.archives import safe_xml

WORD_NS='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
TASK_PRESENTATION_FIELDS=('display_title','book_title','printed_page','source_pages','pages','exercise_number','exercise_title','source_title_aliases')
_PRESENTATION_PASS=ContextVar('lectio_task_presentation_pass',default=None)
_PRESENTATION_PASS_LIMIT=512
_PRESENTATION_INPUT_FIELDS=('task_source_file','source_file','file','task_title','title','document_title','section_titles',
    'book_title','exercise_number','exercise_title','printed_page','source_pages','pages','display_title')


@contextmanager
def presentation_pass():
    """Reuse labels and source metadata within one response, never across polls.

    Nested callers share the current pass. ContextVar keeps HTTP threads and
    independent async contexts separate, and the outer caller always releases
    the bounded memo, including when formatting raises an exception.
    """
    if _PRESENTATION_PASS.get() is not None:
        yield
        return
    token=_PRESENTATION_PASS.set({'metadata':{},'presentation':{}})
    try:yield
    finally:_PRESENTATION_PASS.reset(token)


def _presentation_key(value):
    if isinstance(value,(str,int,float,bool,type(None))):return (type(value).__name__,value)
    if isinstance(value,(list,tuple)):return tuple(_presentation_key(item) for item in value)
    if isinstance(value,set):return tuple(sorted((_presentation_key(item) for item in value),key=repr))
    # Unknown metadata types do not get cached; ordinary source data is plain JSON.
    raise TypeError('Unsupported presentation metadata')


def _remember_presentation(bucket,key,value):
    if key in bucket or len(bucket)<_PRESENTATION_PASS_LIMIT:bucket[key]=value


def _raw_task_title(task):
    return ' '.join(str(task.get('task_title') or task.get('title') or task.get('document_title') or '').split()).strip()


@lru_cache(maxsize=64)
def _book_task_catalog(path, modified, size, changed=0, inode=0):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def _book_task_metadata(task):
    memo=_PRESENTATION_PASS.get()
    if memo is None:return _read_book_task_metadata(task)
    source=task.get('task_source_file') or task.get('source_file') or task.get('file')
    key=(str(source or ''),_raw_task_title(task),tuple(value for value in task.get('section_titles',[]) if isinstance(value,str)))
    bucket=memo['metadata']
    if key not in bucket:
        value=_read_book_task_metadata(task)
        _remember_presentation(bucket,key,value)
        return dict(value)
    return dict(bucket[key])


def _read_book_task_metadata(task):
    """Recover labels for old saved tasks from the exact source file and heading.

    This is a bounded metadata lookup, never a book-text scan or an answer job.
    The task's original title and source identity are left intact.
    """
    source=task.get('task_source_file') or task.get('source_file') or task.get('file')
    if not source:return {}
    source=Path(source).resolve()
    clean=lambda value:' '.join(unicodedata.normalize('NFC',str(value or '')).casefold().split())
    title=_raw_task_title(task)
    titles={clean(title),clean(re.sub(r' – Spørgsmål .*$','',title,flags=re.I))}
    titles.update(clean(value) for value in task.get('section_titles',[]) if isinstance(value,str))
    for folder in list(source.parents)[:5]:
        metadata=folder/'Bogdata.json'
        if not metadata.is_file():continue
        try:
            stamp=metadata.stat();book=_book_task_catalog(str(metadata),stamp.st_mtime_ns,stamp.st_size,stamp.st_ctime_ns,stamp.st_ino)
            matches=[]
            for chapter in book.get('chapters',[]):
                relative=chapter.get('exercise_file')
                if not relative or (folder/relative).resolve()!=source:continue
                for exercise in chapter.get('exercises',[]):
                    labels={clean(exercise.get('index_title')),clean(exercise.get('title'))}-{''}
                    if labels&titles:matches.append(exercise)
            if len(matches)==1:
                exercise=matches[0]
                return dict(book_title=book.get('title',''),printed_page=exercise.get('source_page'),
                            exercise_number=str(exercise.get('number') or ''),exercise_title=exercise.get('title',''))
        except (OSError,ValueError,TypeError,AttributeError):pass
        return {}
    return {}


def task_presentation(task):
    """Add a readable label without modifying lookup headings or receipt keys."""
    memo=_PRESENTATION_PASS.get();bucket=memo['presentation'] if memo is not None else None
    try:key=tuple(_presentation_key(task.get(name)) for name in _PRESENTATION_INPUT_FIELDS) if bucket is not None else None
    except TypeError:key=None
    if bucket is not None and key is not None and key in bucket:
        return _with_heading(dict(task,**bucket[key]))
    shown=dict(task);raw=_raw_task_title(task)
    if not all(shown.get(key) for key in ('book_title','exercise_number','exercise_title')) or not(shown.get('printed_page') or shown.get('source_pages') or shown.get('pages')):
        for key,value in _book_task_metadata(task).items():
            if shown.get(key) in (None,'',[]):shown[key]=value
    number=str(shown.get('exercise_number') or '')
    pages=shown.get('printed_page') or shown.get('source_pages') or shown.get('pages')
    if isinstance(pages,(list,tuple,set)):pages=', '.join(map(str,sorted(set(pages))))
    pages=str(pages or '').strip()
    label=shown.get('display_title') or raw
    if re.fullmatch(r'\d+(?:[.,]\d+)*',number) and re.fullmatch(r'\d+(?:\s*[,–—-]\s*\d+)*',pages):
        group=' '.join(str(shown.get('exercise_title') or raw).split())
        prefix=r'(?i)^(?:(?:opgave|øvelse|exercise|ejercicio|task)\s+)?'+re.escape(number)+r'(?!\d|\.\d)(?:[.)]|\s*[:–—-])?\s*'
        stripped=re.sub(prefix,'',group).strip(' :.–—-')
        if stripped==group and group==raw:
            match=re.search(r'(?<![\d.])'+re.escape(number)+r'(?!\d|\.\d)(?:[.)])?\s+(.+)$',group)
            if match:stripped=match[1].strip(' :.–—-')
        label='Side '+re.sub(r'\s*[-–—]\s*','–',pages)+' – Opgave '+number+(': '+stripped if stripped else '')
        subset=re.search(r' – Spørgsmål .+$',raw,re.I)
        if subset and subset[0].casefold() not in label.casefold():label+=subset[0]
    shown['display_title']=label
    if bucket is not None and key is not None:
        # Keep text, source identity and all non-presentation fields from this
        # exact call, even when another task with the same label was formatted.
        computed={name:shown[name] for name in ('book_title','printed_page','exercise_number','exercise_title','display_title')
                  if name in shown and (name=='display_title' or name not in task or shown[name]!=task[name])}
        _remember_presentation(bucket,key,computed)
    return _with_heading(shown)


def _with_heading(shown):
    # The card's short heading is shown only; display_title, file names and receipts keep the full title.
    # It reads fields outside the memo key (slide, sheet), so it is computed per call, never cached.
    from lectio_core.tasks.task_headings import task_heading
    shown['card_title']=task_heading(shown)
    return shown


def task_display_title(task, include_book=False):
    shown=task_presentation(task);title=shown['display_title']
    book=' '.join(str(shown.get('book_title') or '').split())
    return book+' – '+title if include_book and book and not title.casefold().startswith(book.casefold()) else title


def task_section_title(task):
    """The book's own numbered subsection label, without its index prefix."""
    shown=task_presentation(task);number=str(shown.get('exercise_number') or '')
    if not re.fullmatch(r'\d+(?:\.\d+)*',number):return task_display_title(shown)
    group=' '.join(str(shown.get('exercise_title') or '').split())
    if group:
        group=re.sub(r'(?i)^(?:(?:opgave|øvelse|exercise|ejercicio|task)\s+)?'+re.escape(number)+r'(?!\d|\.\d)(?:[.)]|\s*[:–—-])?\s*','',group).strip(' :.–—-')
    if not group:
        label=task_display_title(shown);match=re.search(r' – Opgave '+re.escape(number)+r':\s*(.+)',label)
        group=match[1] if match else ''
    return number+'. '+group if group else 'Opgave '+number


def _task_pages(task):
    value=task.get('printed_page') or task.get('source_pages') or task.get('pages')
    if isinstance(value,int):return (value,) if value>0 else ()
    if isinstance(value,(list,tuple,set)):
        try:pages=tuple(sorted({int(p) for p in value if str(p).isdigit() and int(p)>0}))
        except (TypeError,ValueError):return ()
        return pages if len(pages)==len(set(value)) else ()
    value=str(value or '').strip()
    if not re.fullmatch(r'\d+(?:\s*[,–—-]\s*\d+)*',value):return ()
    pages=set();parts=list(re.finditer(r'\d+',value))
    for i,part in enumerate(parts):
        number=int(part[0])
        if number<1:return ()
        if i and re.fullmatch(r'\s*[-–—]\s*',value[parts[i-1].end():part.start()]):
            first=int(parts[i-1][0])
            if not 0<=number-first<=200:return ()
            pages.update(range(first,number+1))
        else:pages.add(number)
    return tuple(sorted(pages))


def _page_label(pages):
    ranges=[];start=previous=pages[0]
    for page in (*pages[1:],None):
        if page is not None and previous is not None and page==previous+1:previous=page;continue
        ranges.append(str(start) if start==previous else str(start)+'–'+str(previous))
        start=previous=page
    return ('Side ' if len(pages)==1 else 'Sider ')+', '.join(ranges)


def page_assignment_groups(tasks):
    """Group display/documents by verified book and printed pages, not receipts.

    Atomic source titles, source files and task keys are kept on every member.
    Missing book/page evidence, reading summaries and Excel remain individual.
    """
    groups=[];positions={}
    for index,task in enumerate(tasks):
        shown=task_presentation(task);shown['section_title']=task_section_title(shown)
        pages=_task_pages(shown);book=' '.join(str(shown.get('book_title') or '').split())
        source=str(shown.get('task_source_file') or shown.get('source_file') or shown.get('file') or '')
        excluded=shown.get('task_kind') in {'resume','summary','info'} or shown.get('source_kind') not in (None,'','opgave','case') or str(shown.get('format') or shown.get('answer_format') or '').casefold() in {'excel','xlsx','xls'} or Path(source).suffix.lower() in {'.xlsx','.xls','.xlsm','.csv'}
        eligible=bool(book and source and pages and not excluded)
        identity=str(shown.get('book_id') or '') or str(Path(source).resolve())
        key=(identity,unicodedata.normalize('NFC',book).casefold(),pages) if eligible else ('individual',index)
        if key not in positions:
            title=_page_label(pages)+' – Opgaver' if eligible else task_display_title(shown)
            members=[];group=dict(id='page-'+hashlib.sha256(repr(key).encode()).hexdigest()[:20] if eligible else 'task-'+str(index),
                title=title,display_title=title,page_group=eligible,group_tasks=members,tasks=members,members=members,
                book_id=shown.get('book_id',''),book_title=book,source_file=source,
                printed_page=pages[0] if eligible and len(pages)==1 else None,source_pages=', '.join(map(str,pages)) if eligible else shown.get('source_pages',''))
            positions[key]=len(groups);groups.append(group)
        groups[positions[key]]['group_tasks'].append(shown)
    return groups


_WORD_STYLE_SIZES={'title':20,'heading 1':14,'heading 2':12,'heading 3':11}


def word_style(document,name):
    """The document's style with this name. A teacher's file may have only a few styles; a missing one is added."""
    from docx.enum.style import WD_STYLE_TYPE
    from docx.shared import Pt,RGBColor
    wanted=name.casefold()
    for style in document.styles:
        if style.type==WD_STYLE_TYPE.PARAGRAPH and style.name.casefold()==wanted:return style
    style=document.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH,builtin=True)
    if wanted!='normal':style.base_style=word_style(document,'Normal')
    if wanted in _WORD_STYLE_SIZES:
        style.font.bold=True;style.font.size=Pt(_WORD_STYLE_SIZES[wanted]);style.font.color.rgb=RGBColor(0,0,0)
        style.paragraph_format.keep_with_next=True
    return style


def present_task_document(document, tasks):
    """Relabel copied headings after source selection and answer pairing finish."""
    tasks=[task for task in tasks if task.get('source_kind') in (None,'','opgave','case')]
    groups=page_assignment_groups(tasks)
    names={}
    for group in groups:
        for task in group['group_tasks']:
            # Visible headings name the exercise, not the book (the user does not want the book title in documents).
            label=task_section_title(task) if group['page_group'] else task_display_title(task)
            aliases={_raw_task_title(task),task_display_title(task),task_display_title(task,include_book=True)}
            aliases.update(str(t) for t in task.get('section_titles',[]))
            for alias in aliases:
                if alias:names[alias]=label
    for paragraph in document.paragraphs:
        if paragraph.style.name.startswith('Heading') and paragraph.text.strip() in names:
            original=paragraph.text.strip();label=names[original]
            if label!=original:paragraph.text=label
    if groups and all(group['page_group'] for group in groups):
        main_title=task_document_title(tasks)
        known_titles={main_title,task_document_title(tasks,include_book=True)}
        known_titles.update('; '.join(task_display_title(task,include_book=include_book) for task in tasks) for include_book in (False,True))
        known_titles.add('; '.join(_raw_task_title(task) for task in tasks))
        title=next((p for p in document.paragraphs if p.style.name=='Title' and p.text.strip() in known_titles),None)
        if title is None:
            title=document.add_paragraph(main_title,word_style(document,'Title'));document.element.body.insert(0,title._p)
        else:title.text=main_title


def modern_word_settings(settings):
    """Use Word's current layout mode while preserving all other document settings."""
    tag=lambda name:'{'+WORD_NS+'}'+name
    compat=settings.find(tag('compat'))
    if compat is None:compat=etree.SubElement(settings,tag('compat'))
    matches=[node for node in compat.findall(tag('compatSetting')) if node.get(tag('name'))=='compatibilityMode']
    node=matches[0] if matches else etree.SubElement(compat,tag('compatSetting'))
    changed=node.get(tag('val'))!='15' or len(matches)!=1
    node.set(tag('name'),'compatibilityMode');node.set(tag('uri'),'http://schemas.microsoft.com/office/word');node.set(tag('val'),'15')
    for duplicate in matches[1:]:compat.remove(duplicate)
    return changed


def modern_word_document(document):
    modern_word_settings(document.settings.element)


def modern_word_file(path):
    """Normalize an app-owned, closed working copy without rewriting its contents."""
    path=Path(path)
    if path.suffix.lower()!='.docx':return False
    from lectio_core.foundation.archives import checked_office_zip
    with checked_office_zip(path) as source:
        if 'word/settings.xml' not in source.namelist():return False
        settings=safe_xml(source.read('word/settings.xml'))
        if not modern_word_settings(settings):return False
        data=etree.tostring(settings,xml_declaration=True,encoding='UTF-8',standalone=True)
        fd,temporary=tempfile.mkstemp(prefix='.'+path.stem+'-',suffix='.docx',dir=path.parent)
        try:
            with os.fdopen(fd,'wb') as stream:
                os.fchmod(stream.fileno(),path.stat().st_mode&0o7777)  # the file keeps its own permissions
                with zipfile.ZipFile(stream,'w') as target:
                    for info in source.infolist():target.writestr(info,data if info.filename=='word/settings.xml' else source.read(info))
                stream.flush();os.fsync(stream.fileno())
            os.replace(temporary,path)
        finally:
            Path(temporary).unlink(missing_ok=True)
    return True


def task_document_title(tasks, fallback='Opgave', *, include_book=False):
    titles=[]
    for group in page_assignment_groups(tasks):
        title=group['title']
        if include_book and group.get('page_group') and group.get('book_title'):title=group['book_title']+' – '+title
        elif not group.get('page_group'):title=task_display_title(group['group_tasks'][0],include_book=include_book)
        if title and title.casefold() not in {t.casefold() for t in titles}:titles.append(title)
    return '; '.join(titles) or ' '.join(str(fallback or 'Opgave').split()).strip() or 'Opgave'


def task_document_name(title, role=''):
    if role in ('Opgaveopsætning','Besvarelse'):role=''
    title=unicodedata.normalize('NFC',str(title or 'Opgave'))
    title=re.sub(r'\s*:\s*',' – ',title)
    title=re.sub(r'[/\\<>"|?*\x00-\x1f]',' ',title)
    title=' '.join(title.split()).strip(' .') or 'Opgave'
    # Leave room for the role and extension on filesystems with byte-based limits.
    suffix=(' – '+role) if role else ''
    while len((title+suffix+'.docx').encode('utf-8'))>240:title=title[:-1].rstrip(' .;–-')
    return title+suffix+'.docx'


def answer_document_title(item, sources=None, *, include_book=False):
    tasks=[s for s in (sources or item.get('task_sources') or item.get('sources') or [])
           if s.get('source_kind') in ('opgave','case') or (not s.get('source_kind') and s in item.get('task_sources',[]))]
    return task_document_title(tasks,item.get('title') or item.get('payload',{}).get('title') or 'Besvarelse',include_book=include_book)
