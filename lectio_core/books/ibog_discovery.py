"""Evidence for automatic iBook discovery and module-specific book selection."""
import hashlib
import json
import re
from collections import defaultdict
from urllib.parse import urlsplit, urlunsplit
from lectio_core.books.book_hosts import is_book_url, is_portal_url, canonical_book_host


def canonical_url(url):
    p=urlsplit(str(url or ''));host=(p.hostname or '').lower()
    host=canonical_book_host(host)
    return urlunsplit((p.scheme,host,p.path or '/',p.query,p.fragment))


def book_root(url):
    original=urlsplit(str(url or ''))
    if original.username or original.password or original.port not in (None,443):return ''
    p=urlsplit(canonical_url(url))
    if p.scheme!='https' or p.username or p.password or not is_book_url(url):return ''
    if is_portal_url(url):return ''
    return urlunsplit(('https',p.netloc,'/','',''))


def discovery_plan(modules,library,subject_of):
    candidates={};subjects=set();observed=defaultdict(set)
    def candidate(subject,url,title='',origin='teacher'):
        root=book_root(url)
        if not root:return None
        key=subject+'\n'+root
        row=candidates.setdefault(key,dict(subject=subject,url=root,title=title,origins=[],teacher_modules=[],labels=[],source_urls=[]))
        original=urlsplit(url);original_root=urlunsplit(('https',original.netloc,'/','',''))
        if original_root not in row['source_urls']:row['source_urls'].append(original_root)
        if title and origin=='library':row['title']=title
        if origin not in row['origins']:row['origins'].append(origin)
        return row
    for module in modules:
        subject=subject_of(module)
        if not subject:continue
        subjects.add(subject)
        for link in module.get('links',[]):
            if link.get('generated_book_source') or link.get('ibog_discovered_link'):continue
            if link.get('matched_book_reference') and not link.get('section'):continue
            row=candidate(subject,link.get('url',''))
            if row is None:continue
            ident=module.get('url') or module.get('title','')
            if ident not in row['teacher_modules']:row['teacher_modules'].append(ident)
            label=' '.join(str(link.get('title','')).split())
            if label and label not in row['labels']:row['labels'].append(label)
            if not row['title'] and '|' in label:
                named=label.rsplit('|',1)[-1].strip()
                if 5<len(named)<140 and not named.startswith('https://'):row['title']=named
            observed[subject].add(row['url'])
    # These are the current student's own book records, never another profile's
    # library or an unfiltered list of every book sold by the publisher.
    for book in library:
        own_subjects=book.get('subjects',[])
        for subject in own_subjects:
            if len(own_subjects)>1 and subject not in subjects:continue
            if book_root(book.get('url')):
                subjects.add(subject);candidate(subject,book['url'],book.get('title',''),origin='library')
    rows=sorted(candidates.values(),key=lambda r:(-len(r['teacher_modules']),r['subject'],r['url']))
    for row in rows:
        row['teacher_count']=len(row.pop('teacher_modules'));row['labels']=sorted(row['labels'])[:8]
    signature=hashlib.sha256(json.dumps([sorted(subjects),rows],ensure_ascii=False,sort_keys=True).encode()).hexdigest()
    return dict(subjects=sorted(subjects),candidates=rows,signature=signature)


_STOP=set('kapitel chapter afsnit opgave opgaver exercise exercises læs read gennemgå besvar spørgsmål teori skole modul today dear today skal læst lektier engelsk dansk historie spansk virksomhedsøkonomi afsætning samt dette denne disse efter før igen videre analyse analysis questions text teksten arbejde'.split())


def words(text):
    return set(re.findall(r'[^\W\d_]{4,}',str(text).casefold()))-_STOP


def candidate_score(book,item,entry):
    """Explicit links/names dominate; a bare shared chapter number adds no score."""
    instruction='\n'.join(str(item.get(k) or '') for k in ('title','note','homework_text'))
    root=book_root(book['url'])
    direct={book_root(l.get('url','')) for l in item.get('links',[]) if not l.get('ibog_discovered_link') and not l.get('generated_book_source')}
    score=100 if root in direct else 0
    title=' '.join(re.sub(r'[^\w]+',' ',book.get('title','').casefold()).split())
    text=' '.join(re.sub(r'[^\w]+',' ',instruction.casefold()).split())
    if len(title)>=8 and re.search(r'(?<!\w)'+re.escape(title)+r'(?!\w)',text):score+=80
    label=re.sub(r'^\s*\d+(?:\.\d+)*[.)]?\s*','',entry['title']).strip()
    label=' '.join(re.sub(r'[^\w]+',' ',label.casefold()).split())
    if len(label)>=10 and re.search(r'(?<!\w)'+re.escape(label)+r'(?!\w)',text):score+=30
    overlap=words(entry['title'])&words(instruction)
    if len(overlap)>=2:score+=4*len(overlap)
    return score


def choose_reference(candidates,item):
    """Return one (book, entry), or leave a genuine conflict unresolved."""
    unique={(book_root(book['url']),entry['url']):(book,entry) for book,entry in candidates}
    rows=list(unique.values())
    if len(rows)==1:return rows[0]
    ranked=sorted(((candidate_score(b,item,e),b,e) for b,e in rows),key=lambda x:x[0],reverse=True)
    if ranked and ranked[0][0]>0 and ranked[0][0]>(ranked[1][0] if len(ranked)>1 else -1):return ranked[0][1:]
    return None
