"""How much of each module material reaches the answer.

Everything in a module is read before the writing rules are applied, but the
prompt has a size limit. Two rules keep that limit from hiding what matters:

* The assignments themselves (task text, cases and their task workbooks) are
  always included in full and never compete with reading material.
* Reading material shares the remaining room fairly, so an early, long link can
  no longer use up the room of the materials after it. A long document keeps
  the pages the lesson points to ("læs side 3-5") instead of only its start.
"""
import re

MATERIAL_BUDGET=120000    # characters shared by all reading material
MATERIAL_LIMIT=45000      # at most this much of one reading material
TASK_LIMIT=60000          # an assignment is read in full up to this safety limit
SECTION_FLOOR=6000        # room kept for each reading after a numbered book section
TASK_KINDS=('opgave','case','excel')

_PAGE=re.compile(r'(?m)^(?:Side|Slide|PDF-side) (\d{1,4})\n')
_RANGE=re.compile(r'(?i)(?<![\w])(?:s\.|sider?|slides?|pp?\.)\s*(\d{1,4})(?:\s*(?:-|–|—|til)\s*(\d{1,4}))?((?:\s*(?:\+|,|og)\s*\d{1,4}(?!\s*\.\s*\d))*)')
# "vedhæftet PDF", "pdf'en": a lesson line about the module's only PDF without naming it.
_GENERIC_PDF=re.compile(r"(?i)\b(?:vedhæftet|vedhæftede|vedlagt|vedlagte)\s+(?:pdf|fil|dokument)|\bpdf(?:'en|-filen|en)\b")


def is_assignment(link):
    return link.get('source_kind') in TASK_KINDS


def requested_pages(link,instruction='',sole_pdf=False):
    """Pages the lesson asks for in this material: its own label, or a lesson line naming it.

    sole_pdf: the material is the module's only PDF, so "læs s. 7 i vedhæftet PDF" means it.
    """
    texts=[str(link.get(key) or '') for key in ('title','label','context','source_pages')]
    stem=re.sub(r'\.[a-z0-9]{2,4}$','',str(link.get('title') or ''),flags=re.I)
    words=[w for w in re.findall(r'[A-Za-zÆØÅæøå]{5,}',stem)][:4]
    for line in str(instruction or '').splitlines():
        if words and sum(w.casefold() in line.casefold() for w in words)>=min(2,len(words)):texts.append(line)
        elif sole_pdf and _GENERIC_PDF.search(line):texts.append(line)
    pages=set()
    for text in texts:
        if re.fullmatch(r'\s*\d{1,4}\s*(?:-|–)\s*\d{1,4}\s*|\s*\d{1,4}\s*',text):text='side '+text
        for match in _RANGE.finditer(text):
            first=int(match[1]);last=int(match[2] or match[1])
            if first<=last<=first+60:pages.update(range(first,last+1))
            pages.update(int(n) for n in re.findall(r'\d{1,4}',match[3] or ''))
    return pages


def _pages(text):
    marks=list(_PAGE.finditer(text))
    if not marks:return []
    return [(int(m[1]),text[m.start():marks[n+1].start() if n+1<len(marks) else len(text)]) for n,m in enumerate(marks)]


def fit_text(text,limit,pages=()):
    """(included text, note) – the requested pages first, then their surroundings, in page order."""
    text=str(text or '')
    if len(text)<=limit:return text,''
    chunks=_pages(text);wanted=set(pages)
    if chunks and wanted&{number for number,_ in chunks}:
        # Requested pages, then two pages either side (printed and PDF numbering often differ by a page or two).
        order=sorted(wanted)+[p for d in (1,2) for w in sorted(wanted) for p in (w-d,w+d) if p not in wanted]
        chosen=set();size=0
        for number in dict.fromkeys(order):
            chunk=next((c for n,c in chunks if n==number),None)
            # The pages the lesson asks for may use a full material's room; surroundings only the share.
            room=max(limit,MATERIAL_LIMIT) if number in wanted else limit
            if chunk is None or size+len(chunk)>room:continue
            chosen.add(number);size+=len(chunk)
        if chosen&wanted:
            included=''.join(c for n,c in chunks if n in chosen)
            shown=sorted(chosen)
            return included,(' Dokumentet er afkortet til de sider, lektien peger på, og siderne omkring dem (side '+
                             _span(shown)+'). Resten af dokumentet er ikke vedlagt.')
    return text[:limit],' Teksten er afkortet; materialet er ikke fuldstændigt.'


def _span(numbers):
    parts=[];start=prev=None
    for n in numbers:
        if start is None:start=prev=n
        elif prev is not None and n==prev+1:prev=n
        else:parts.append(str(start) if start==prev else f'{start}-{prev}');start=prev=n
    if start is not None:parts.append(str(start) if start==prev else f'{start}-{prev}')
    return ', '.join(parts)


def is_named_section(link):
    return str(link.get('matched_book_reference') or '').startswith('chapter ')


def allowances(links,budget=MATERIAL_BUDGET,limit=MATERIAL_LIMIT,task_limit=TASK_LIMIT,floor=SECTION_FLOOR):
    """Characters per link: assignments in full; reading material shares the budget fairly.

    Book sections the lesson numbers ("Læs 21.5 21.7 21.8") come first, in the teacher's order:
    21.5 gets its full room, then 21.7, and so on. Each later reading keeps at least `floor`.
    """
    sizes=[len(str(link.get('text') or '')) for link in links]
    result=[min(size,task_limit) if is_assignment(link) else 0 for link,size in zip(links,sizes)]
    named=[i for i,link in enumerate(links) if not is_assignment(link) and is_named_section(link)]
    reading=sorted((i for i,link in enumerate(links) if not is_assignment(link) and i not in named),key=lambda i:sizes[i])
    left=budget
    # With 20 other readings the floor took the whole budget and the teacher's numbered section got nothing:
    # the floor is at most half an even share, so the named sections always keep half the budget.
    floor=min(floor,budget//max(1,2*(len(named)+len(reading))))
    for position,i in enumerate(named):
        after=len(named)-position-1+len(reading)
        result[i]=max(0,min(sizes[i],limit,left-floor*after));left-=result[i]
    for position,i in enumerate(reading):
        share=left//(len(reading)-position)
        result[i]=min(sizes[i],limit,share);left-=result[i]
    return result
