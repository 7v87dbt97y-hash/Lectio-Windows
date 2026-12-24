"""Keep original iBog tasks and supporting theory separate in task plans."""
import copy
import re
from lectio_core.books.book_hosts import is_book_url
from lectio_core.books.ibog_discovery import canonical_url,book_root


def requested_question_groups(instruction):
    result={}
    pattern=r'(?i)\b(?:spørgsmål|spg\.?|questions?)\s+(\d+(?:\s*(?:,|og|and|&)\s*\d+)*)\s+(?:i|til|fra|in|of)\s+(?:opgave|opg\.?|case|exercise|task)\s+(\d+(?:\.\d+)+)'
    for match in re.finditer(pattern,instruction):result.setdefault(match[2],set()).update(re.findall(r'\d+',match[1]))
    return result


def reading_sources(item):
    rows=[]
    for link in item.get('links',[]):
        ref=link.get('matched_book_reference','');text=link.get('text','').strip()
        if not is_book_url(link.get('url','')) or link.get('error') or len(text)<80 or ref.startswith('exercise '):continue
        if not ref and not link.get('notice','').startswith(('Læst fra netbogen','Gemt webmateriale')):continue
        if not ref:
            marker=re.search(r'(?im)^\s*(?:¡?VAMOS A TRABAJAR!?|arbejdsspørgsmål\s*:?|questions\s*:?|øvelse\s+\d+|opgave\s+\d+)',text)
            if marker:text=text[:marker.start()].strip()
            if len(text)<80:continue
        rows.append(dict(title=link.get('title','Bogafsnit'),url=link['url'],text=text,source_file='',source_kind='tekst',
                         source_chapter=ref.split(' ',1)[-1] if ref else 'modul',task_kind='assignment_reference',
                         notice=link.get('notice',''),book_id=link.get('book_id',''),matched_book_reference=ref,
                         # The page's figures ("Illustration 16.3") belong to the reading, not only its text.
                         images=copy.deepcopy(link.get('images',[]))))
    return rows


def merge_sources(item,sources):
    from lectio_core.tasks.online_assignments import online_assignment_sources
    sources=copy.deepcopy(list(sources))
    current={canonical_url(s['url']):s for s in online_assignment_sources(item) if s.get('url')}
    def source_root(source):return book_root(source.get('url'))
    def exercise_kind(source):return 'case' if re.match(r'(?i)^\s*case\b',source.get('title','')) else 'opgave'
    precise={(book_root(s['url']),exercise_kind(s),s['matched_book_reference'].split(' ',1)[1]):key for key,s in current.items() if s.get('matched_book_reference','').startswith('exercise ')}
    # A linked page that is one exercise by its own heading is the task, not also a reading beside it.
    readings=[r for r in reading_sources(item) if not current.get(canonical_url(r['url']),{}).get('exercise_page')]
    reading_roots={book_root(r['url']) for r in readings}
    result=[];used=set()
    for source in sources:
        key=canonical_url(source.get('url',''))
        if key not in current and source.get('source_kind') in ('opgave','case'):
            number=re.match(r'(?i)^\s*(?:opgave|case|exercise|task)\s+(\d+(?:\.\d+)*)(?:\s|$|[):–—-])',source.get('title',''))
            if number:key=precise.get((source_root(source),exercise_kind(source),number[1]),key)
        if key in current and source.get('source_kind') in ('opgave','case'):
            if key in used:continue
            # Preserve the previously bound task file/identity when a local
            # copy and the live book point to the very same original exercise.
            source=dict(source,**{k:v for k,v in current[key].items() if k not in {'source_file','title'}})
            used.add(key)
        elif source.get('source_kind') in ('teori','tekst') and source_root(source) in reading_roots:
            # Keep diagrams from an exact, owned local section alongside its
            # current online text; unrelated chapters remain out of the plan.
            number=re.match(r'^\s*(\d+(?:\.\d+)*)(?:\s|[.)]|$)',source.get('title',''))
            for reading in readings:
                same_url=bool(source.get('url') and canonical_url(source['url'])==canonical_url(reading['url']))
                same_section=bool(number and reading.get('matched_book_reference')=='chapter '+number[1])
                if source_root(source)==book_root(reading['url']) and (same_url or same_section):
                    reading.setdefault('images',[]).extend(copy.deepcopy(source.get('images',[])))
            continue  # Replace broad imported chapters with the assigned live sections.
        result.append(source)
    for key,source in current.items():
        if key not in used:result.append(source);used.add(key)
    for reading in readings:
        key=canonical_url(reading['url'])
        existing=next((s for s in result if s.get('source_kind') not in ('opgave','case') and canonical_url(s.get('url',''))==key),None)
        if existing is None:result.append(reading)
        else:existing.update({k:v for k,v in reading.items() if k!='source_file'})
    return result
