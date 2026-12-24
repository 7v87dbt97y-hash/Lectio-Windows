"""One account-local choice for automatic textbook retrieval."""
import copy
import hashlib
import json
import re
from pathlib import Path
import contextvars
import threading
import time

from lectio_core.books.book_hosts import is_book_url
from lectio_core.foundation.storage import atomic_json,load_json


# Inside one lookup, local books without an iBog edition are read as in local mode.
FORCE_LOCAL=contextvars.ContextVar('lectio_force_local_books',default=False)


class BookSourceMode:
    """Book text always comes from iBog; local book folders are no longer used."""

    def __init__(self,directory):
        self.path=Path(directory)/'book-source.json';self.lock=threading.RLock()
        self.data=load_json(self.path,dict(mode='ibog',revision='ibog'),validator=lambda x:isinstance(x,dict) and x.get('mode') in ('local','ibog') and isinstance(x.get('revision'),str))
        if self.data['mode']!='ibog' or not self.path.exists():
            # A saved choice of local books changes once to iBog; the new revision refreshes earlier views.
            self.data=dict(mode='ibog',revision=self.data['revision'] if self.data['mode']=='ibog' else str(time.time_ns()))
            atomic_json(self.path,self.data)

    def snapshot(self):
        with self.lock:data=dict(self.data)
        return dict(data,local_books=False,local_only=[])


def local_book_file(source,root):
    value=source.get('source_file') or source.get('file') or source.get('path')
    if not value:return False
    try:return Path(value).resolve().is_relative_to(Path(root).resolve())
    except (OSError,ValueError,TypeError):return False


def local_only_file(source,choice):
    """A file from a local book that has no iBog edition (usable in iBog mode too)."""
    value=source.get('source_file') or source.get('file') or source.get('path')
    if not value:return False
    try:path=Path(value).resolve()
    except (OSError,ValueError,TypeError):return False
    return any(path.is_relative_to(Path(folder).resolve()) for folder in choice.get('local_only',[]))


def allowed_source(source,choice,root):
    owned=local_book_file(source,root)
    # The chosen source decides, not a temporary local lookup (FORCE_LOCAL).
    if choice.get('mode','local' if choice['local_books'] else 'ibog')!='local':return not owned or local_only_file(source,choice)
    return not is_book_url(source.get('url','')) or owned or not source.get('text')


def source_payload(payload,choice,root):
    """Keep teacher links as lookup evidence, remove the other reader's text.

    Stored teacher content and saved answers are never changed by this view.
    """
    item=copy.deepcopy(payload);local=choice.get('mode','local' if choice['local_books'] else 'ibog')=='local';links=[]
    for link in item.get('links',[]):
        book=is_book_url(link.get('url',''))
        if local and (link.get('ibog_discovered_link') or link.get('title')=='iBog-henvisning'):continue
        if not local and link.get('generated_book_source'):continue
        owned=local_book_file(link,root)
        if book and not local and re.search(r'(?i)lokale bøger|lokale bogbibliotek|dit bogbibliotek',str(link.get('error',''))):
            link.update(error='',text='',notice='',source_file='')
        if book and ((local and not owned) or (not local and owned and not local_only_file(link,choice))):
            for key in ('text','error','source_file','source_pages','source_chapter','notice','content_digest','book_id','book_title','matched_book_reference','teacher_number'):
                link[key]=''
            link['images']=[]
        if local and book:
            for key in ('matched_book_reference','teacher_number','book_id','book_title'):link[key]=''
        links.append(link)
    item['links']=links
    if not local:
        item['referenced_tasks']=[s for s in item.get('referenced_tasks',[]) if not local_book_file(s,root) or local_only_file(s,choice)]
    if '_task_scope_sources' in item and any(not allowed_source(source,choice,root) for source in item['_task_scope_sources']):
        raise ValueError('Kildevalget er ændret. Åbn modulet igen, før opgaven fortsættes.')
    item.update(book_source_mode=choice['mode'],book_source_revision=choice['revision'])
    return item


def online_explanation_sources(request,payloads,root):
    """Use relevant already-read iBog sections; never borrow the local index."""
    from lectio_core.books.explanation_sources import BookExplanationSources
    from lectio_core.training.training_sources import _terms
    focus=set(_terms(str(request.get('word') or request.get('text') or '')))
    subject=request.get('subject','');rows=[];seen=set()
    if not focus:return dict(passages=[],revision='')
    for payload in payloads:
        if subject and payload.get('subject')!=subject:continue
        for link in payload.get('links',[]):
            text=link.get('text','').strip();url=link.get('url','')
            if not is_book_url(url) or link.get('error') or local_book_file(link,root) or link.get('generated_book_source') or len(text)<80:continue
            if link.get('matched_book_reference','').startswith('exercise '):continue
            score=len(focus&set(_terms(text)))+4*len(focus&set(_terms(link.get('title',''))))
            if not score or url in seen:continue
            rows.append((score,dict(title=link.get('title','iBog'),book=link.get('book_title') or 'iBog',url=url,
                text=BookExplanationSources.excerpt(text,focus,5000),source_id=url,stamp=hashlib.sha256(text.encode()).hexdigest())))
            seen.add(url)
    rows.sort(key=lambda r:r[0],reverse=True)
    passages=[dict(row,id='B'+str(i+1)) for i,(_,row) in enumerate(rows[:6])]
    return dict(passages=passages,revision=hashlib.sha256(json.dumps(passages,ensure_ascii=False,sort_keys=True).encode()).hexdigest())
