"""Account-local iBog login and conservative lookup of teacher references.

Only the book's navigation is indexed. Full text is read by the existing
material reader, for the specific pages assigned by the teacher.
"""
import asyncio
import base64
import copy
import hashlib
import json
import re
import threading
import time
import unicodedata
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit
from lectio_core.foundation.public_errors import first_error_line

from lectio_core.books.book_hosts import is_book_url, is_portal_url
from lectio_core.books.search_store import FRESH_SINCE, WORKED_SECONDS, SearchStore
from lectio_core.books.direct_search import NO_ACCESS_SECONDS, SETTINGS, DirectSearch, access
from lectio_core.media.video_recovery import public_media_key
from lectio_core.foundation.browser_runtime import CAPTURE_SCALE, configure_browser_runtime, launch_options, install_chromium, chromium_missing
from lectio_core.foundation.storage import atomic_json, load_json
from lectio_core.tasks.processed_tasks import plain
from lectio_core.books.ibog_discovery import discovery_plan,book_root,canonical_url,choose_reference

LOGIN_URL='https://ibog.dk/?id=499&action=login'
HOME_URL='https://ibog.dk/?id=494'
FOLDERS_URL='https://ibog.dk/?id=668'  # Mapper: the student's own folders, one per subject
FOLDER_TAGS='tagging.services.systime.dk/tags/'  # where iBog's own page fetches the folders and their books
FOLDER_SECONDS=24*3600
FOLDER_INDEX_RETRY_SECONDS=6*3600
TITLE_HIT_SECONDS=24*3600
TITLE_MISS_SECONDS=6*3600
SEARCH_RETRY_SECONDS=10*60  # A book search that timed out or lost the connection is tried again this soon.
TITLE_SEARCH_SECONDS=90  # One title search across a subject's books; it must not hold up the lesson for minutes.


LOGIN_REST_SECONDS=60  # signed out: how long the book pages are told so without a new look for the login
BOOK_ANSWER_SECONDS=60  # one book: its page and its answer. Without it an answer that began and never ended was waited for for ever.
SEARCH_PAGES=4  # books searched at the same time in one search
SEARCH_PAGES_TOTAL=6  # and across searches running together


# What a search page fetches beside its results: pictures, fonts, media, statistics, and what the book's site keeps in the
# student's own account (latest searches, book last used). The app's lookups must not stand among the student's own.
LEFT_OUT=('*.png*','*.jpg*','*.jpeg*','*.webp*','*.gif*','*.svg*','*.avif*','*.woff*','*.ttf*','*.mp3*','*.mp4*','*.webm*',
          '*user-settings-service*','*highlights.services*','*ai-bot-service*','*faro.services*','*://m2.systime.dk/*')
# The book's own search has answered. Until then its page says "Søgeresultater (0)" and shows only the book's menu.
_SEARCH_ANSWER=re.compile(r'/books/[^/?#]+/search(?:[?#]|$)')


def search_answer(response):
    return response.status==200 and bool(_SEARCH_ANSWER.search(str(response.url)))


# Resolves when nothing on the page has changed for that many milliseconds (at most four seconds): the results are drawn.
DRAWN='''quiet=>new Promise(done=>{
 let last=performance.now();const end=last+4000,watch=new MutationObserver(()=>{last=performance.now()});
 watch.observe(document.documentElement,{childList:true,subtree:true,characterData:true});
 const timer=setInterval(()=>{const now=performance.now();if(now-last<quiet&&now<end)return;clearInterval(timer);watch.disconnect();done(true)},50);
})'''


def search_question(query):
    return 'søg '+' '.join(str(query).split()).casefold()


async def light_page(page):
    """A search result page is read for its links only (LEFT_OUT is not fetched). The browser itself leaves it out:
    page.route turns the browser's cache off, and every search fetched all of the reader's scripts again."""
    try:
        session=await page.context.new_cdp_session(page)
        await session.send('Network.enable');await session.send('Network.setBlockedURLs',dict(urls=list(LEFT_OUT)))
        return
    except Exception:pass  # another browser than Chromium (the iPhone)
    async def choose(route):
        try:
            if route.request.resource_type in ('image','media','font'):await route.abort()
            else:await route.continue_()
        except Exception:pass
    try:await page.route('**/*',choose)
    except Exception:pass



def storage_restore_script(origins):
    """The book sites' saved localStorage, given back to the restarted browser. It also runs in other pages of that
    browser, so it lives inside a function called at once: no page script can read the saved map."""
    return ('(()=>{const ibogSaved='+json.dumps(origins)+';'
            'for(const [key,value] of Object.entries(ibogSaved[location.origin]||{}))localStorage.setItem(key,value);})();')

class SearchResult(list):
    """Hits from the books' own search. Not complete when a book could not be searched: then a miss proves nothing."""
    complete=True

    def __init__(self,*rows):
        super().__init__(*rows)
        self.direct=set()  # the books that answered directly (direct_search): their rows hold no menu
        self.waiting=[]    # quick: the books that have not answered yet
LIBRARY_URL='https://ibog.dk/api/?eID=publications_list'


def normalized(value):
    return ' '.join(re.sub(r'[^\w]+',' ',unicodedata.normalize('NFKC',str(value)).casefold()).split())


def book_url(value):
    value=str(value or '').strip();p=urlsplit(value)
    if p.scheme!='https' or p.username or p.password or p.port not in (None,443) or not is_book_url(value):
        raise ValueError('Brug en https-adresse til en iBog fra iBog, Systime eller Plenum.')
    if is_portal_url(value):
        raise ValueError('Vælg selve bogen, ikke login- eller forsiden.')
    return value


UNILOGIN_SIGN_IN='https://app.minlaering.dk/unilogin/redirect?redirect=%2F'


def external_task_site(url):
    """An https page outside Lectio and the book publishers, holding its own numbered exercises."""
    parts=urlsplit(str(url or ''))
    host=(parts.hostname or '').casefold()
    return parts.scheme=='https' and bool(host) and not host.endswith('lectio.dk') and not book_root(url) and not is_book_url(url)


def clean_reference_text(text):
    """\"case 18,.2\" is a typo for 18.2; a lone comma stays a list separator.

    "opgave 18. og 18.3": a dangling dot before a list word must not end the list.
    """
    # Lectio delivers teacher text with Windows line endings.
    text=str(text or '').replace('\r\n','\n').replace('\r','\n')
    # "Vi retter 21.5 (Rema)": the verb names an exercise, so it is looked up as "opgave 21.5".
    # "Lav case 23.1 og 23.2" is two cases, and "opgave 23.4 b) og 23.5" goes on after the part.
    from lectio_core.tasks.bare_exercise_numbers import name_bare_exercises,name_listed_exercises
    text=name_listed_exercises(name_bare_exercises(text))
    # "Vi er færdig med 23.3 om neuromarketing": a number with its topic is that section, looked up as "kap 23.3".
    from lectio_core.tasks.named_sections import name_bare_sections
    text=name_bare_sections(text)
    text=re.sub(r'(\d)\s*(?:,\s*\.|\.\s*,)\s*(\d)',r'\1.\2',text)
    text=re.sub(r'(?i)(\d)\.(?=\s+(?:og|and|&)\s+\d)',r'\1',text)
    # "Vi laver opg:\n25.1\n25.2": a keyword line followed by one number per line is one list.
    text=re.sub(r'(?im)\b((?:kap(?:itel|itler)?|afsnit|opg(?:ave(?:r)?)?|cases?|exercises?|tasks?)\.?\s*:?)[ \t]*\n((?:[ \t]*[-•*]?[ \t]*\d+(?:\.\d+)+[ \t]*(?:\n|$))+)',
                lambda m:m[1]+' '+' og '.join(re.findall(r'\d+(?:\.\d+)+',m[2]))+'\n',text)
    # "kap 32.6 (+ 32.5)" and "opg 3.1 + 3.2": a plus adds to the same list.
    text=re.sub(r'(\d)\s*\(\s*\+\s*(\d+(?:\.\d+)*)\s*\)',r'\1 og \2',text)
    return re.sub(r'(\d)\s*\+\s*(?=\d)',r'\1 og ',text)


_FILE_NAME=re.compile(r'(?i)\.(?:pdf|docx?|pptx?|xlsx?|odt|rtf)$')
# Words in a document that send the student to a book: then its number is looked up there.
_BOOK_DIRECTION=re.compile(r'(?i)\bi-?bog\w*|\bi\s+bogen\b|\bbogens\b|\b(?:lære|grund|fag|text)bog\w*|\bsystime\b|\bkap(?:itel)?\.?\s*\d|\bside\s+\d|\bs\.\s*\d+')


def file_sends_to_book(link):
    """True when an attached document itself says the work is in a book (a book link or "i iBogen", "kap. 3")."""
    if any(is_book_url(ref.get('url','')) for ref in link.get('embedded_references') or []):return True
    return bool(_BOOK_DIRECTION.search(str(link.get('text') or '')))


def attached_file_numbers(item):
    """Numbers that only appear as the name of a document the teacher attached ("Opgave 1.1.docx").

    Lectio lists attachments by name in the lesson text. Such a document is the task itself, not a
    reference to the book's exercise 1.1, unless the document says to find something in a book.
    """
    names={}
    for link in item.get('links',[]):
        title=plain(link.get('title',''))
        if not _FILE_NAME.search(title) or link.get('origin_materials') and not link.get('direct_module_link'):continue
        for name in (title,_FILE_NAME.sub('',title).strip()):names[name]=names.get(name,False) or file_sends_to_book(link)
    if not names:return lambda number:False
    instruction='\n'.join(str(item.get(k) or '') for k in ('title','note','homework_text'))
    def only_files(number):
        lines=[plain(line) for line in instruction.splitlines() if re.search(r'(?<![\d.])'+re.escape(number)+r'(?!\d)(?!\.\d)',line)]
        return bool(lines) and all(line in names and not names[line] for line in lines)
    return only_files


def requested_sections(instruction):
    result=[]
    instruction=clean_reference_text(instruction)
    # "Hjælp til opgaver 31 august.docx": a day before a month is a date, not exercise 31.
    instruction=re.sub(r'(?i)(?<![\d.])(\d{1,2})\.?[ \t]+(?=(?:jan(?:uar)?|feb(?:ruar)?|mar(?:ts)?|apr(?:il)?|maj|jun[i]?|jul[i]?|aug(?:ust)?|sep(?:t(?:ember)?)?|okt(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b)',r'den \1 ',instruction)
    # "Læs 14.2 Eksempel på beregning": a section number straight after the verb is that section. It takes a
    # dotted number that is no date: "Læs 10 sider" and "Læs 14.2.2026" name no section.
    instruction=re.sub(r'(?i)(?<!\w)((?:gennem)?læs(?:e|es|ning)?)\s*:?\s*(?!\d+\.\d+\.\d{4}(?!\d))(?=\d+(?:\.\d+)+)',r'\1 kap ',instruction)
    # "Læs 21.5 21.7 21.8": dotted numbers with only spaces between them are one list. A date
    # ("14.11.2026") is no section, and a line break ends the list.
    spaced=r'[ \t]+(?!\d{1,2}\.\d{1,2}\.\d{2,4}(?!\d))(?=\d+\.\d)'
    pattern=r'(?i)\b(kap(?:itel|itler)?\.?|afsnit|chapter|cap[ií]tulo|opg(?:ave(?:r)?)?\.?|cases?|exercise(?:s)?|task(?:s)?)\s*:?\s*(\d+(?:\.\d+)*(?:(?:\s*(?:,|og|and|&|–|—|-)\s*|'+spaced+r')\d+(?:\.\d+)*)*)'
    for match in re.finditer(pattern,instruction):
        kind='exercise' if re.match(r'(?i)opg|case|exercise|task',match[1]) else 'chapter'
        numbers=[]
        for part in re.finditer(r'(\d+(?:\.\d+)*)(?:\s*[–—-]\s*(\d+(?:\.\d+)*))?',match[2]):
            if not part[2]:numbers.append(part[1]);continue
            first,last=part[1].split('.'),part[2].split('.')
            # "Kap 22.1-2" is 22.1–22.2: a shorter end keeps the start's leading numbers.
            if len(last)<len(first):last=first[:len(first)-len(last)]+last
            if first[:-1]!=last[:-1] or not 0<=int(last[-1])-int(first[-1])<=20:
                raise ValueError('Boghenvisningens interval er uklart. Brug enkelte kapitel- eller opgavenumre.')
            numbers.extend('.'.join(first[:-1]+[str(n)]) for n in range(int(first[-1]),int(last[-1])+1))
        if kind=='exercise':
            # "opgave 18 og 18.3": a bare chapter number beside its own exercises
            # is an incomplete reference, not a separate exercise 18.
            numbers=[n for n in numbers if '.' in n or not any(o.startswith(n+'.') for o in numbers)]
        for number in numbers:
            # "Opg 32.09" is exercise 32.9: one spelling for lookup, matching and checks.
            number='.'.join(str(int(piece)) for piece in number.split('.'))
            # "Læs 33.3.0" is the introduction of section 33.3, before 33.3.1.
            # "Læs 33.0-33.1": 33.0 is chapter 33's own introduction page.
            if kind=='chapter' and number.count('.')>=1 and number.endswith('.0'):number=number[:-2]
            ref=(kind,number)
            if ref not in result:result.append(ref)
    if len(result)>40:raise ValueError('Der er for mange boghenvisninger på én gang. Del dem op i mindre grupper.')
    return result


def linked_entry_title(text,line=''):
    """An exercise overview links only the name: "Opgave 20.4: <a>OOONO</a>".

    Keep the number from the surrounding line, or the exercise cannot be found.
    """
    text=' '.join(str(text or '').split());line=' '.join(str(line or '').split())
    if text and line!=text and len(line)<=160 and line.endswith(text) and re.match(r'(?i)(?:opgave|case|øvelse|exercise)\s*\d+(?:\.\d+)*\s*[:.–-]?\s*$',line[:-len(text)]):
        return line
    return text


def exercise_range_holds(title,number):
    """True when a page title like "Opgaver til 33.4 (Opg. 33.20 - 33.21)" covers number.

    The exercise range in brackets wins over the section range before it:
    "Opgaver til 25.1-25.4 (25.1 - 25.11)" holds exercises 25.1-25.11, and
    "Opgaver til 25.5 (Opg. 25.12)" holds only 25.12.
    """
    title=str(title or '')
    wanted=re.fullmatch(r'(\d+)\.(\d+)',str(number or ''))
    if not wanted:return False
    match=re.search(r'(?i)\(\s*(?:op(?:g(?:aver?)?)?\.?\s*)?(\d+)\.(\d+)(?:\s*[-–]\s*(\d+)\.(\d+))?\s*\)',title)
    if match and not match[3]:return match[1]==wanted[1] and int(match[2])==int(wanted[2])
    match=match or re.search(r'(?i)\bop(?:g(?:aver?)?)?\.?\s*(\d+)\.(\d+)\s*[-–]\s*(\d+)\.(\d+)',title)
    if not match or not match[1]==match[3]==wanted[1]:return False
    return int(match[2])<=int(wanted[2])<=int(match[4])


def exercise_by_title(line,number,entries):
    """The exercise whose own title the teacher wrote after the number, if unique.

    Only used when that title clearly differs from the numbered entry's title.
    """
    after=re.split(r'(?<![\d.])'+re.escape(number)+r'(?!\d)(?!\.\d)\s*[:.–-]?',line,maxsplit=1)
    words=set(re.findall(r'\w{4,}',after[1].casefold())) if len(after)>1 else set()
    if len(words)<2:return None
    def title_words(entry):return set(re.findall(r'\w{4,}',entry['title'].split(':',1)[-1].casefold()))
    exercises=[e for e in entries if re.match(r'(?i)^\s*(?:opgave|case)\s+\d',e['title'])]
    numbered=[e for e in exercises if re.match(r'(?i)^\s*(?:opgave|case)\s+'+re.escape(number)+r'(?!\d)(?!\.\d)',e['title'])]
    if any(len(words&title_words(e))>=2 for e in numbered):return None  # the number already fits
    found={e['url'].split('#')[0]+'|'+e['title'].casefold():e for e in exercises if words<=title_words(e) or len(words&title_words(e))>=max(2,len(words)-1)}
    return next(iter(found.values())) if len(found)==1 else None


def exercise_name(line,number):
    """The teacher's own name for an exercise: "16.5 (Bones)", "16.5: Bones", "Lav opgave 13.4 Montana"."""
    named=re.search(r'(?<![\d.])'+re.escape(number)+r'(?!\d)(?!\.\d)\s*(?:\(([^()\d]{3,60})\)|:\s*([^\d\n]{3,60})$|\s([A-ZÆØÅ][\w&\'’-]{2,40}(?:\s+[A-ZÆØÅ][\w&\'’-]+){0,3})\s*$)',str(line or ''))
    return ' '.join((named[1] or named[2] or named[3]).split()) if named else ''


def exercise_by_name(name,books,number=''):
    """The one exercise in the subject's books whose own title carries the teacher's name ("Bones" → "Opgave 16.7: Bone's").

    A name in several exercises ("Salling Group", "Sallings egne mærker") is settled by the teacher's chapter.
    """
    clean=lambda value:{w.replace("'",'').replace('’','') for w in re.findall(r"[\w'’]{4,}",value.casefold())}
    words=clean(name)
    if not words:return None
    found={}
    for book in books:
        for entry in book.get('entries',[]):
            own=entry['title'].split(':',1)[1] if ':' in entry['title'] else ''
            if not re.match(r'(?i)^\s*(?:opgave|case)\s+\d',entry['title']) or not own:continue
            have=clean(own)
            if all(any(h==w or h.startswith(w) and len(h)-len(w)<=2 for h in have) for w in words):
                found[entry['url'].split('#')[0]+'|'+entry['title'].casefold()]=(book,entry)
    rows=list(found.values())
    chapter=number.split('.')[0] if number else ''
    if len(rows)>1 and chapter:
        rows=[(b,e) for b,e in rows if re.match(r'(?i)^\s*(?:opgave|case)\s+'+re.escape(chapter)+r'\.',e['title'])] or rows
    return rows[0] if len(rows)==1 else None


def exercise_name_fit(line,number,options):
    """(options whose title has the teacher's exercise name, message when none has it).

    Only a name in brackets, after a colon or as a proper name ending the line counts:
    "opgave 16.5 (Bones)", "opgave 16.5: Bones", "Lav opgave 13.4 Montana".
    """
    name=exercise_name(line,number)
    words=set(re.findall(r'\w{4,}',name.casefold()))
    if not words:return [],''
    own=lambda entry:entry['title'].split(':',1)[1].strip() if ':' in entry['title'] else ''
    fitting=[(b,e) for b,e in options if words&set(re.findall(r'\w{4,}',own(e).casefold()))]
    if fitting or not all(own(e) for _,e in options):return fitting,''
    titles=sorted({f'»{own(e)}« i {b["title"]}' for b,e in options})
    return [],f'Opgave {number} ({name}) findes ikke i fagets bøger; dér hedder opgave {number} '+' og '.join(titles)+'.'


def in_teacher_order(links,refs):
    """The found book links in the order the lesson names them: "21.5 21.7 21.8" reads 21.5 first.

    A reference found on a second attempt or by a fallback is appended late; it moves back to its place.
    Links that answer no numbered reference keep their own positions.
    """
    rank={ref:n for n,ref in reversed(list(enumerate(refs)))}
    def place(link):
        kind,_,number=str(link.get('matched_book_reference') or '').partition(' ')
        return rank.get((kind,number))
    ranked=[n for n,link in enumerate(links) if place(link) is not None]
    ordered=sorted((links[n] for n in ranked),key=place)
    result=list(links)
    for n,link in zip(ranked,ordered):result[n]=link
    return result


# The reader's table of contents as the page shows it: every link, and the links inside the chapter's own branch.
CHAPTER_ROWS='''(nodes,target)=>{
 const key=url=>String(url||'').split('#')[0],row=a=>({title:a.getAttribute('aria-label')||a.innerText,url:a.href});
 const own=nodes.find(a=>key(a.href)===target),branch=own&&own.closest('li');
 return {inside:branch?[...branch.querySelectorAll('a.toc-link__trigger[href]')].filter(a=>a!==own).map(row):[],all:nodes.map(row)};
}'''


def chapter_rows(rows,target,known=()):
    """The pages under the chapter at target, from the reader's table of contents (CHAPTER_ROWS), in the book's order:
    the links inside the chapter's own branch, or else the links after the chapter up to the next of the book's known
    chapters. Only pages of the same book, each once."""
    key=lambda url:str(url or '').split('#',1)[0]
    rows=rows if isinstance(rows,dict) else {};host=urlsplit(target).hostname
    inside=[row for row in rows.get('inside') or [] if isinstance(row,dict)]
    if not inside:
        flat=[row for row in rows.get('all') or [] if isinstance(row,dict)];stops={key(url) for url in known}-{target}
        at=next((index for index,row in enumerate(flat) if key(row.get('url'))==target),None)
        for row in flat[at+1:] if at is not None else []:
            if key(row.get('url')) in stops:break
            inside.append(row)
    found=[];seen={target}
    for row in inside:
        url=key(row.get('url'));title=' '.join(str(row.get('title') or '').split())
        if not title or not url.startswith('https://') or urlsplit(url).hostname!=host or url in seen:continue
        seen.add(url);found.append(dict(title=title,url=url))
    return found


def chapter_file(links,number):
    """'file' when an attached file is that chapter ("DOX_kap.2_dokumentaren.pdf", "Animal Farm Chapter 7 +
    prereading.docx"); 'short' when every file named after the chapter has been read and is too short to hold it
    ("Chapter 9 worksheet.docx" with a page of questions), so the chapter is still to be found in the book; else ''."""
    named=[l for l in links or [] if re.search(r'(?i)\.(?:pdf|docx?|pptx?)(?:$|\s)',str(l.get('title','')))
           and re.search(r'(?i)(?:kap(?:itel)?|chapter|cap[ií]tulo|chapitre)[\s._-]*'+re.escape(number)+r'(?!\d)(?!\.\d)',str(l.get('title','')))]
    if not named:return ''
    return 'short' if all(0<len(str(l.get('text') or '').strip())<3000 for l in named) else 'file'


def chapter_beside_short_file(item):
    """A lesson asks for a chapter whose only attached file is too short to be it (chapter_file)."""
    instruction=clean_reference_text('\n'.join(str(item.get(k) or '') for k in ('title','note','homework_text')))
    try:refs=requested_sections(instruction)
    except ValueError:return False
    return any(kind=='chapter' and chapter_file(item.get('links'),number)=='short' for kind,number in refs)


def sibling_chapter(entries,number):
    """The known chapter nearest to a numbered chapter the book's index lacks ("Chapter 8: Battle of the Windmill"
    for chapter 7 or 9). The table of contents on that chapter's page lists the chapters beside it."""
    pieces=str(number).split('.')
    if not pieces[-1].isdigit():return None
    near=[]
    for entry in entries:
        found=re.match(r'(?i)^\s*(?:(?:kapitel|chapter|cap[ií]tulo|chapitre|afsnit)\s*)?(\d+(?:\.\d+)*)(?!\d)(?!\.\d)(?:[.)\s:–—-]|$)',str(entry.get('title') or ''))
        other=found[1].split('.') if found else []
        if len(other)==len(pieces) and other[:-1]==pieces[:-1] and other!=pieces:near.append((abs(int(other[-1])-int(pieces[-1])),entry))
    return min(near,key=lambda row:row[0])[1] if near else None


def match_sections(instruction,entries):
    """No fuzzy-number match: 19.6 is not 19, 19.60, or exercise 19.6."""
    selected=[];missing=[]
    requested=requested_sections(instruction)
    exercise_title=lambda n:re.compile(r'^\s*(?:opg(?:ave(?:r)?)?\.?|exercise|task)\s*'+re.escape(n)+r'(?!\d)(?!\.\d)(?:[.)\s:–—-]|$)',re.I)
    for kind,number in requested:
        case=bool(re.search(r'(?i)\bcases?\s*'+re.escape(number)+r'(?!\d)(?!\.\d)',instruction))
        prefix=(r'cases?\s*' if case else r'(?:opg(?:ave(?:r)?)?\.?|exercise|task)\s*') if kind=='exercise' else r'(?:(?:kapitel|chapter|cap[ií]tulo|afsnit)\s*)?'
        pattern=re.compile(r'^\s*'+prefix+re.escape(number)+r'(?!\d)(?!\.\d)(?:[.)\s:–—-]|$)',re.I)
        candidates={e['url']:e for e in entries if pattern.search(e['title'])}
        # The same exercise can be indexed twice on one page (its heading and a
        # link to it). One page with one title is one exercise, not a choice.
        same={}
        for url,entry in candidates.items():same.setdefault((url.split('#')[0],' '.join(entry['title'].casefold().split())),url)
        if len(same)==1:candidates={url:candidates[url] for url in [min(candidates,key=len)]}
        if not candidates and kind=='exercise' and not case:
            # The book has exercise 28.8 as "Interaktiv opgave 28.8" and as nothing else: that is the one the teacher means.
            interactive=re.compile(r'^\s*interaktiv\s+opgave\s*'+re.escape(number)+r'(?!\d)(?!\.\d)(?:[.)\s:–—-]|$)',re.I)
            candidates={e['url']:e for e in entries if interactive.search(e['title'])}
        if not candidates and kind=='exercise' and not case:
            # The teacher may call a book case an exercise ("Opgave 18.2 Nicehair" is
            # "Case 18.2: NiceHair"); accept it when the case's own name is mentioned.
            named=re.compile(r'^\s*cases?\s*'+re.escape(number)+r'(?!\d)(?!\.\d)(?:[.)\s:–—-]|$)',re.I)
            cases={e['url']:e for e in entries if named.search(e['title'])}
            words=lambda title:{w for w in re.findall(r'\w{4,}',title.split(':',1)[-1].casefold())}
            # A bare exercise list ("OPGAVE: 18.1 18.2 18.3") also counts the chapter's case, when the book has
            # no exercise with that number and the list's other numbers are exercises in the same chapter.
            chapter=number.split('.')[0]
            siblings=[n for k,n in requested if k=='exercise' and n!=number and '.' in number and n.split('.')[0]==chapter
                      and any(exercise_title(n).search(e['title']) for e in entries)]
            if not siblings:
                cases={u:e for u,e in cases.items() if words(e['title']) and words(e['title'])&set(re.findall(r'\w{4,}',instruction.casefold()))}
            if len({u.split('#')[0] for u in cases})==1:candidates={min(cases,key=len):cases[min(cases,key=len)]}
        if len(candidates)==1:
            found=next(iter(candidates.values()))
            if found['url'] not in {e['url'] for e in selected}:selected.append(dict(found,match=kind+' '+number))
        else:missing.append(dict(kind=kind,number=number,reason='ambiguous' if candidates else 'missing'))
    return selected,missing


def folder_names(rows):
    """iBog's own answer for the student's folders, as (id, name) pairs in the folders' own order by name."""
    found=[]
    for row in rows if isinstance(rows,list) else []:
        if not isinstance(row,dict) or row.get('resource_type')!='myaccount_user_folder':continue
        value=str(row.get('tag_value') or '')
        try:name=json.loads(base64.b64decode(value+'='*(-len(value)%4)).decode('utf-8')).get('folder','')
        except (ValueError,AttributeError):continue
        name=' '.join(str(name or '').split());ident=str(row.get('resource_name') or '')
        if name and re.fullmatch(r'[\w-]{8,80}',ident):found.append((ident,name))
    return sorted(dict.fromkeys(found),key=lambda pair:normalized(pair[1]))


def folder_isbns(rows):
    """The books in one folder, as iBog's own page gets them: their ISBN numbers."""
    return list(dict.fromkeys(str(row.get('resource_name')) for row in rows if isinstance(row,dict) and row.get('resource_type')=='internetbook' and re.fullmatch(r'\d{10,13}',str(row.get('resource_name') or '')))) if isinstance(rows,list) else []


def publication_isbn(row):
    """A book's ISBN in iBog's list of the account's books: its own field, else the number its cover is filed under."""
    for key in ('isbn13','isbn'):
        if re.fullmatch(r'\d{10,13}',str(row.get(key) or '')):return str(row[key])
    cover=re.search(r'/generated/(\d{10,13})/',str(row.get('coverImageUrl') or ''))
    return cover[1] if cover else ''


class IbogConnection:
    def __init__(self,directory):
        self.root=Path(directory)/'iBog';self.path=self.root/'connection.json'
        self.session=self.root/'session.json';self.profile=self.root/'browser-profile'
        self.data=load_json(self.path,{'enabled':False,'books':[]},validator=lambda x:isinstance(x,dict) and isinstance(x.get('books'),list))
        self.connected=None if self.data.get('enabled') else False
        self.login_missing=0;self.ask_login_at=0  # how many times in a row the login was not there, and when it is looked for again
        self.message='Kontrollerer gemt iBog-login …' if self.connected is None else 'Forbind iBog for at læse lærerens boghenvisninger.'
        self.context=None;self.pw=None;self.headless=None;self.login_open=False;self.busy=False;self.reader=None
        # snapshot() runs on the HTTP server's threads, everything else on the app's loop: a change that adds keys to
        # state snapshot() copies (the discovery state) is made under state_lock, which is never held across an await.
        self.lock=asyncio.Lock();self.state_lock=threading.RLock();self.restore_task=None
        self.discovery_task=None;self.discovery_sources=None;self.folder_misses={}
        self.title_searches={}
        # A new version of this file may find what the old one did not: what the app worked out itself is not carried over.
        try:code=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:16]
        except OSError:code=''
        self.answers=SearchStore(self.root/'opslag',code)
        self.direct=DirectSearch();self.late_searches=set();self.no_access={}
        self.pages_read=None  # the pages read whole (LectioServices.keep_book_page)
        self.readers=set();self.readers_idle=asyncio.Event();self.readers_idle.set()

    @property
    def enabled(self):return bool(self.data.get('enabled'))

    def snapshot(self):
        with self.state_lock:
            return dict(connected=self.connected is True,remembered=self.connected is None,busy=self.busy,
                        login_open=self.login_open,message=self.message,name=self.data.get('name',''),
                        checked=self.data.get('checked',''),automatic=True,discovery=self.discovery_snapshot(),books=[dict({k:b.get(k,'') for k in ('id','title','subject','url','indexed','automatic')},chapters=len(b.get('entries') or []),selected=self.data.get('selected',{}).get(b['subject'])==b['id'] or (not self.data.get('selected',{}).get(b['subject']) and sum(other['subject']==b['subject'] for other in self.data['books'])==1)) for b in self.data['books']])

    def discovery_snapshot(self):
        return copy.deepcopy(self.data.get('discovery',dict(phase='idle',message='Bøger findes automatisk ud fra dine fag og lærerens henvisninger.')))

    def configure_discovery(self,modules,library,subject_of):
        self.discovery_sources=(modules,library,subject_of)

    def start_discovery(self,force=False):
        if not self.enabled or not self.discovery_sources or self.login_open:return False
        if self.discovery_task and not self.discovery_task.done():return False
        if not self.data.get('discovery',{}).get('finished'):
            self.data['discovery']=dict(self.data.get('discovery',{}),phase='queued',message='Finder iBøger til dine fag …')
        async def run():
            await self.discover(force=force)
            await self.sync_folders(force=force)  # after the lessons' books, so the two never index at the same time
        self.discovery_task=asyncio.create_task(run())
        return True

    async def discover(self,force=False):
        try:
            modules,library,subject_of=self.discovery_sources
            plan=await asyncio.to_thread(lambda:discovery_plan(modules(),library(),subject_of))
            previous=self.data.get('discovery',{})
            if not force and previous.get('signature')==plan['signature'] and previous.get('finished') and (not previous.get('failures') or time.time()-previous.get('finished_at',0)<300):
                with self.state_lock:previous.update(phase='ready',message='Dine iBøger findes og vælges automatisk.')
                return
            progress=dict(phase='running',subjects=plan['subjects'],total=len(plan['candidates']),completed=0,available=0,failures=[],signature=plan['signature'],finished=False,message='Finder iBøger til dine fag …')
            self.data['discovery']=progress
            for candidate in plan['candidates']:
                if self.login_open:raise ValueError('Bogkoblingen fortsætter, når iBog-login er afsluttet.')
                with self.state_lock:progress['current']=candidate['subject']+' · '+(candidate['title'] or urlsplit(candidate['url']).hostname)
                existing=next((b for b in self.data['books'] if b['subject']==candidate['subject'] and book_root(b['url'])==candidate['url']),None)
                try:
                    if existing and existing.get('entries'):
                        book=existing
                    else:
                        book={}
                        # Follow addresses actually supplied by this student's
                        # teachers/library, including surviving publisher aliases.
                        for source_url in list(dict.fromkeys(candidate.get('source_urls',[])+[candidate['url']])):
                            try:
                                async with self.read_context():book=await asyncio.wait_for(self.index_book(source_url,candidate['subject']),timeout=25)
                                break
                            except Exception:
                                if source_url==list(dict.fromkeys(candidate.get('source_urls',[])+[candidate['url']]))[-1]:raise
                    with self.state_lock:  # a saved book gains keys: under the lock, a copy taken under it is whole
                        book['evidence']={k:candidate[k] for k in ('origins','teacher_count','labels')}
                        book['automatic']=True
                    self.data['books']=[b for b in self.data['books'] if b['subject']!=book['subject'] or book_root(b['url'])!=book_root(book['url'])]+[book]
                    progress['available']+=1
                except Exception as exc:
                    message='Bogens hjemmeside kunne ikke åbnes. Appen prøver igen senere.'
                    if isinstance(exc,ValueError):message=first_error_line(exc,message)
                    progress['failures'].append(dict(subject=candidate['subject'],title=candidate['title'] or urlsplit(candidate['url']).hostname,message=message))
                progress['completed']+=1;self.save()
                await asyncio.sleep(0)
            with self.state_lock:progress.update(phase='ready',finished=True,finished_at=time.time(),current='',message='Dine iBøger findes og vælges automatisk.')
            self.save()
        except asyncio.CancelledError:
            with self.state_lock:self.data.setdefault('discovery',{}).update(phase='pending',finished=False,message='Bogkoblingen fortsætter, når appen åbnes igen.')
            self.save();raise
        except Exception as exc:
            with self.state_lock:self.data.setdefault('discovery',{}).update(phase='attention',finished=False,message=first_error_line(exc,'Bogkoblingen stoppede. Appen prøver igen senere.'))
            self.save()

    async def stop_discovery(self):
        if self.discovery_task and not self.discovery_task.done():
            self.discovery_task.cancel()
            await asyncio.gather(self.discovery_task,return_exceptions=True)

    async def shutdown(self):
        await self.stop_discovery()
        active=list(self.readers)
        for task in active:task.cancel()
        if active:await asyncio.gather(*active,return_exceptions=True)
        await self.close()

    def save(self):
        self.root.mkdir(parents=True,exist_ok=True,mode=0o700)
        atomic_json(self.path,self.data);self.path.chmod(0o600)

    async def save_session(self):
        if not self.context:return
        state=await self.context.storage_state()
        # Only this publisher's cookies, never Lectio or external SSO credentials.
        state['cookies']=[c for c in state['cookies'] if is_book_url('https://'+c['domain'].lstrip('.'))]
        state['origins']=[o for o in state['origins'] if is_book_url(o['origin'])]
        atomic_json(self.session,state,backup=False);self.session.chmod(0o600)

    async def close(self):
        await self.readers_idle.wait()
        if self.context:
            try:await self.save_session()
            except Exception:pass
            await self.context.close()
        if self.reader:
            try:await self.reader.close()
            except Exception:pass
        if self.pw:await self.pw.stop()
        self.context=None;self.pw=None;self.headless=None;self.reader=None

    async def ensure(self,headless=True):
        if self.context and self.headless==headless:return
        await self.close()
        self.profile.mkdir(parents=True,exist_ok=True,mode=0o700)
        configure_browser_runtime()
        from playwright.async_api import async_playwright
        self.pw=await async_playwright().start()
        try:self.context=await self.pw.chromium.launch_persistent_context(str(self.profile),device_scale_factor=CAPTURE_SCALE,**launch_options(headless))
        except Exception as exc:
            if not chromium_missing(exc):raise
            self.message='Henter appens egen browser første gang (ca. 150 MB download) …'
            await asyncio.to_thread(install_chromium)
            self.context=await self.pw.chromium.launch_persistent_context(str(self.profile),device_scale_factor=CAPTURE_SCALE,**launch_options(headless))
        self.headless=headless;context=self.context
        context.on('close',lambda *_:self._closed(context))
        if not headless:
            # The login window's red button closes its page and leaves the browser itself running without a window.
            follow=lambda page:page.on('close',lambda *_:None if context.pages else self._closed(context,quit=False))
            context.on('page',follow)
            for page in context.pages:follow(page)
        try:
            saved=json.loads(self.session.read_text())
            cookies=[c for c in saved.get('cookies',[]) if is_book_url('https://'+c['domain'].lstrip('.')) and (c.get('expires',-1)==-1 or c['expires']>time.time())]
            if cookies:await self.context.add_cookies(cookies)
            origins={o['origin']:{v['name']:v['value'] for v in o.get('localStorage',[])} for o in saved.get('origins',[]) if is_book_url(o['origin'])}
            if origins:await self.context.add_init_script(storage_restore_script(origins))
        except (OSError,ValueError,KeyError,TypeError):pass

    def _closed(self,context,quit=True):
        """The browser crashed, or the student closed the login window without Kontrollér. A browser that was gone was kept as
        if it still ran, and a login that waited in a closed window kept the books from being looked up: both until the app was
        restarted. The next read starts a new browser and checks the login itself."""
        if self.context is not context:return
        if quit:self.context=None;self.headless=None
        if self.login_open:
            self.login_open=False
            if self.connected is not True:self.message='iBog-vinduet er lukket. Tryk Kontrollér, hvis du har logget ind.'

    async def open_reader(self,url):
        """Show a book page in its own window with the saved iBog login.

        The user's normal browser has no iBog session. This window gets only
        book-host cookies and never touches the background reading browser.
        """
        url=book_url(url)
        if not self.enabled:raise ValueError('Forbind iBog under Indstillinger → Forbindelser.')
        async with self.lock:
            await self.ensure(self.headless is not False)
            state=await self.context.storage_state()
            cookies=[c for c in state['cookies'] if is_book_url('https://'+c['domain'].lstrip('.'))]
            if self.reader is None:
                # Its own profile keeps choices made in the window, such as the cookie banner.
                profile=self.root/'reader-profile';profile.mkdir(parents=True,exist_ok=True,mode=0o700)
                self.reader=await self.pw.chromium.launch_persistent_context(str(profile),no_viewport=True,**launch_options(False))
                reader=self.reader
                reader.on('close',lambda _=None:setattr(self,'reader',None) if self.reader is reader else None)
            if cookies:await self.reader.add_cookies(cookies)
            page=next((p for p in self.reader.pages if p.url=='about:blank'),None) or await self.reader.new_page()
        await page.goto(url,wait_until='domcontentloaded',timeout=30000)
        await page.bring_to_front()

    async def connect(self,url=LOGIN_URL):
        if url!=LOGIN_URL:book_url(url)
        async with self.lock:
            await self.ensure(False);self.data['enabled']=True;self.save()
            self.login_open=True;self.message='Log ind i iBog-vinduet. Tryk derefter Kontrollér forbindelse.'
            page=self.context.pages[0] if self.context.pages else await self.context.new_page()
            await page.goto(url,wait_until='domcontentloaded',timeout=30000);await page.bring_to_front()
        return self.snapshot()

    async def connect_unilogin(self):
        """Open Min Læring's UniLogin sign-in in the iBog window. The student signs in there once; Min Læring and
        Filmcentralen are then read with that same session, like the iBooks. Nothing is typed by the app."""
        async with self.lock:
            await self.ensure(False);self.data['enabled']=True;self.save()
            self.login_open=True;self.message='Log ind med UNI-Login i iBog-vinduet. Tryk derefter Kontrollér forbindelse.'
            page=self.context.pages[0] if self.context.pages else await self.context.new_page()
            await page.goto(UNILOGIN_SIGN_IN,wait_until='domcontentloaded',timeout=30000);await page.bring_to_front()
        return self.snapshot()

    async def verify(self):
        page=await self.context.new_page()
        try:
            await page.goto(HOME_URL,wait_until='domcontentloaded',timeout=30000)
            profile=page.get_by_role('button',name=re.compile(r'Min profil',re.I))
            try:await profile.first.wait_for(state='visible',timeout=15000)
            except Exception:
                self.connected=False;self.message='iBog kræver login. Dine bogvalg er bevaret.';self.login_missing+=1
                if self.login_missing>1:self.ask_login_at=time.monotonic()+LOGIN_REST_SECONDS
                raise ValueError(self.message) from None
            self.data['name']=re.sub(r'\s*Min profil\s*','',await profile.first.inner_text()).strip()
            self.data['enabled']=True;self.data['checked']=datetime.now().astimezone().isoformat()
            self.connected=True;self.message='iBog er forbundet. Boghenvisninger kan læses i baggrunden.';self.login_missing=self.ask_login_at=0
            self.__dict__.get('_resting',{}).clear()  # without the login no book could answer
            self.save();await self.save_session()
        finally:await page.close()

    async def check(self,hide=True):
        async with self.lock:
            await self.readers_idle.wait()
            self.busy=True
            try:
                await self.ensure(self.headless is not False)
                await self.verify()
                if hide:await self.ensure(True);self.login_open=False
            finally:self.busy=False
        self.start_discovery()
        return self.snapshot()

    @asynccontextmanager
    async def read_context(self):
        async with self.lock:
            if not self.enabled:raise ValueError('Forbind iBog under Indstillinger → Forbindelser.')
            # Signed out, each page of a week waited its own 15 seconds here, one after the other. Told twice in a row that
            # there is no login, the next ones hear it at once for a while; Kontrollér always asks.
            resting=self.connected is not True and time.monotonic()<self.ask_login_at
            if self.login_open:
                # A login window left open must not block reading once the login itself succeeded.
                try:
                    if resting:raise ValueError(self.message)
                    await self.verify()
                except Exception:raise ValueError('Afslut iBog-login med Kontrollér forbindelse under Forbindelser.') from None
                await self.ensure(True);self.login_open=False
            await self.ensure(True)
            if resting:raise ValueError('iBog kræver login. Dine bogvalg er bevaret.')
            if self.connected is not True:await self.verify()
            task=asyncio.current_task();self.readers.add(task);self.readers_idle.clear()
            context=self.context
        try:
            yield context
        finally:
            self.readers.discard(task)
            if not self.readers:self.readers_idle.set()

    async def logout(self):
        # The book discovery would go on looking for books without the login (and wait for this lock).
        await self.stop_discovery()
        async with self.lock:
            await self.readers_idle.wait()
            cleared=False
            try:
                await self.ensure(True)
                await self.context.clear_cookies()
                for page in list(self.context.pages):await page.close()
                # Remove publisher web storage so a later login can choose another user.
                saved=await self.context.storage_state();cleared=True
                for origin in saved.get('origins',[]):
                    page=await self.context.new_page()
                    try:
                        await page.goto(origin['origin'],wait_until='domcontentloaded',timeout=12000)
                        await page.evaluate('() => {localStorage.clear();sessionStorage.clear()}')
                    except Exception:cleared=False  # offline or a site that does not answer: the others are still cleared
                    finally:await page.close()
                await self.context.clear_cookies()
            except Exception:cleared=False  # the browser could not be used: the login saved here is removed all the same
            finally:
                # The logout always ends on this computer, also offline: the saved login and the account's lookups go.
                try:await self.close()
                except Exception:cleared=False
                self.session.unlink(missing_ok=True)
                self.data.update(enabled=False,name='',checked='')
                for key in ('library_catalog','folders','folder_books'):self.data.pop(key,None)
                await self.stop_discovery()  # one a Lectio refresh started while this logout ran; none can start now
                self.title_searches.clear();self.answers.clear();self.direct.clear();self.no_access.clear()
                if self.pages_read is not None:self.pages_read.clear()
                self.connected=False;self.login_open=False
                self.message='iBog er logget ud.'+('' if cleared else ' Appens browser kunne ikke ryddes helt, fx fordi der ikke er net.')
                self.save()
        return self.snapshot()

    async def find_book(self,title):
        """Use the site's own title search and follow one exact book card."""
        page=await self.context.new_page();popup=None
        try:
            await page.goto(HOME_URL,wait_until='domcontentloaded',timeout=30000)
            await page.get_by_role('textbox',name='Søg',exact=True).fill(title)
            card=page.locator('li.book-container').filter(has=page.get_by_role('heading',name=title,exact=True))
            await card.first.wait_for(state='visible',timeout=20000)
            if await card.count()!=1:raise ValueError('Flere bøger passer til titlen. Indsæt bogens webadresse i stedet.')
            async with self.context.expect_page(timeout=15000) as opened:await card.click()
            popup=await opened.value;await popup.wait_for_load_state('domcontentloaded')
            return book_url(popup.url)
        finally:
            if popup:await popup.close()
            await page.close()

    async def index_book(self,url,subject):
        url=book_url(canonical_url(url));page=await self.context.new_page()
        try:
            await page.goto(url,wait_until='domcontentloaded',timeout=30000)
            await page.get_by_role('button',name=re.compile(r'Min profil',re.I)).first.wait_for(state='visible',timeout=15000)
            await page.locator('nav a.toc-link__trigger').first.wait_for(state='attached',timeout=15000)
            # Start with navigation metadata. Only the chapter path actually
            # referenced by the teacher is expanded later, rather than crawling
            # every chapter or reading the whole book.
            rows=await page.locator('nav a.toc-link__trigger[href]').evaluate_all('(nodes)=>nodes.map(a=>({title:a.getAttribute("aria-label")||a.innerText,url:a.href}))')
            host=urlsplit(page.url).hostname;entries={}
            for row in rows:
                if urlsplit(row['url']).hostname!=host:continue
                if row['title'].strip():entries[row['url']]=dict(title=' '.join(row['title'].split()),url=book_url(row['url']))
            if not entries:raise ValueError('Bogens indholdsfortegnelse kunne ikke læses. Åbn et præcist afsnit fra Lectio.')
            title=(await page.title()).split(' | ')[-1].strip()
            root=urlunsplit(('https',urlsplit(page.url).netloc,'/','',''))
            return dict(id=hashlib.sha256((subject+'\n'+root).encode()).hexdigest()[:20],title=title,subject=subject,url=root,entries=list(entries.values()),indexed=datetime.now().astimezone().isoformat())
        finally:await page.close()

    async def cover_url(self,title):
        cached=self.data.get('covers',{}).get(title)
        if cached:return cached
        page=await self.context.new_page()
        try:
            await page.goto(HOME_URL,wait_until='domcontentloaded',timeout=25000)
            await page.get_by_role('textbox',name='Søg',exact=True).fill(title)
            card=page.locator('li.book-container').filter(has=page.get_by_role('heading',name=title,exact=True))
            await card.first.wait_for(state='visible',timeout=10000)
            if await card.count()!=1:return ''
            src=await card.locator('img').first.evaluate('img=>img.currentSrc||img.src')
            self.data.setdefault('covers',{})[title]=src;self.save();return src
        finally:await page.close()

    async def add_book(self,subject,value):
        subject=str(subject).strip();value=str(value).strip()
        if not subject or len(subject)>80 or not value or len(value)>1000:raise ValueError('Vælg fag og skriv bogens præcise titel eller webadresse.')
        async with self.read_context():
            url=book_url(value) if value.startswith('https://') else await self.find_book(value)
            book=await self.index_book(url,subject)
            self.data['books']=[b for b in self.data['books'] if b['id']!=book['id']]+[book]
            self.data.setdefault('selected',{})[subject]=book['id'];self.save();await self.save_session()
        return self.snapshot()

    def select_book(self,ident):
        book=next((b for b in self.data['books'] if b['id']==str(ident)),None)
        if not book:raise ValueError('Bogen findes ikke på denne profil.')
        self.data.setdefault('selected',{})[book['subject']]=book['id'];self.save()
        return self.snapshot()

    async def extend_reference_index(self,book,instruction,pages=()):
        visited=set()
        async def inspect(url,headings=False):
            if url in visited or len(visited)>=10:return
            visited.add(url);page=await self.context.new_page()
            try:
                await page.goto(url,wait_until='domcontentloaded',timeout=30000)
                await page.get_by_role('button',name=re.compile(r'Min profil',re.I)).first.wait_for(state='visible',timeout=15000)
                await page.locator('nav a.toc-link__trigger[aria-label]').first.wait_for(state='attached',timeout=15000)
                rows=await page.locator('nav a.toc-link__trigger[href]').evaluate_all('(nodes)=>nodes.map(a=>({title:a.getAttribute("aria-label")||a.innerText,url:a.href}))')
                if headings:
                    await page.locator('#js-page-content').wait_for(state='visible',timeout=15000)
                    rows+=await page.locator('#js-page-content h1,#js-page-content h2,#js-page-content h3,#js-page-content h4,#js-page-content h5').evaluate_all('nodes=>nodes.map(h=>({title:h.innerText,url:location.href.split("#")[0]+"#"+(h.closest("[id^=c]")?.id||"")}))')
                    rows+=await page.locator('#js-page-content a[href]').evaluate_all('nodes=>nodes.map(a=>({title:a.innerText,line:(a.closest("p,li,td")||a).innerText,url:a.href}))')
                merged={e['url']:e for e in book['entries']}
                for row in rows:
                    if urlsplit(row['url']).hostname!=urlsplit(book['url']).hostname or not row['title'].strip():continue
                    if '#' in row['url'] and not re.fullmatch(r'c[1-9][0-9]*',urlsplit(row['url']).fragment):continue
                    title=linked_entry_title(row['title'],row.get('line',''))
                    old=merged.get(row['url'],{}).get('title','')
                    # Link text inside a page is weaker than the TOC or a heading:
                    # it may only add detail ("OOONO" -> "Opgave 20.4: OOONO").
                    if 'line' in row and old and not (len(title)>len(old) and old.casefold() in title.casefold()):continue
                    merged[row['url']]=dict(title=title,url=book_url(row['url']))
                book['entries']=list(merged.values())
            finally:await page.close()
        refs=requested_sections(instruction)
        async with self.read_context():
            for kind,number in refs:
                # Following the chapter opens its children in the site's TOC.
                pieces=number.split('.')
                for level in range(1,len(pieces)+1):
                    prefix='.'.join(pieces[:level]);hits,_=match_sections('kapitel '+prefix,book['entries'])
                    if len(hits)==1:await inspect(hits[0]['url'])
                if kind=='chapter' and not match_sections('kapitel '+number,book['entries'])[0]:
                    # "Chapter 7" is not in the index but "Chapter 8: …" is: that page's table of contents lists it.
                    near=sibling_chapter(book['entries'],number)
                    if near:await inspect(near['url'])
                if kind!='exercise':continue
                major=re.escape(pieces[0])
                groups=[e for e in book['entries'] if re.search(r'(?i)^opgaver?(?:\s+og\s+cases)?\s+til\s+kap(?:itel)?\.?\s*'+major+r'(?!\d)',e['title'])]
                if len({e['url'] for e in groups})==1:await inspect(groups[0]['url'],headings=True)
                # Some books split exercises into pages titled with their range,
                # fx "Opgaver til 33.4 (Opg. 33.20 - 33.21)". Open the one holding it.
                for entry in [e for e in book['entries'] if exercise_range_holds(e['title'],number)][:2]:
                    await inspect(entry['url'],headings=True)
                label='case ' if re.search(r'(?i)\bcases?\s*'+re.escape(number)+r'(?!\d)(?!\.\d)',instruction) else 'opgave '
                candidates,_=match_sections(label+number,book['entries'])
                if len({e['url'] for e in candidates})==1:await inspect(candidates[0]['url'],headings=True)
            # A section whose own exercises are wanted: the headings on its page name them.
            for url in pages:await inspect(url,headings=True)
            book['indexed']=datetime.now().astimezone().isoformat();self.save()

    async def search_reference(self,book,kind,number,query=None):
        """Publisher TOCs differ. The book's own search is a bounded fallback, scoped to this exact book; never use
        another book's identically numbered task. (ibog.dk's shared search looks through every book of the account and
        shows the first ten: "Opgave 19.6" gave the one in another book, while this book's own search has it first.)"""
        query=query or ('Opgave ' if kind=='exercise' else 'Kapitel ')+number
        try:rows=await self.search_titles(query,[book])
        except Exception as exc:
            # The search is only a fallback: when it cannot be used, the reference is a miss like any other
            # (remembered by resolve), and the lesson's other references are still found.
            print('Bogens søgning kunne ikke bruges:',book.get('title',''),'·',query,'·',first_error_line(exc,type(exc).__name__),flush=True)
            # A timeout, a lost connection or a closed browser says nothing about the book: resolve looks again soon, not in days.
            return 'retry'
        selected,_=match_sections(query,rows)
        if selected:
            merged={e['url']:e for e in book['entries']}
            for entry in selected:merged[entry['url']]={k:entry[k] for k in ('title','url')}
            book['entries']=list(merged.values());book['indexed']=datetime.now().astimezone().isoformat();self.save()
        return None if selected or getattr(rows,'complete',True) else 'retry'

    async def catalog(self):
        """iBog's own list of the books this account can open (kept a day), each with its subjects and ISBN."""
        cache=self.data.get('library_catalog') or {}
        if time.time()-cache.get('fetched',0)>86400 or not cache.get('books') or not all('isbn' in b for b in cache['books']):
            async with self.read_context():
                response=await self.context.request.get(LIBRARY_URL,timeout=30000)
                payload=await response.json() if response.ok else {}
            books=[]
            for row in payload.get('publications',[]) if isinstance(payload,dict) else []:
                url=str(row.get('url',''));subjects=row.get('subjects','')
                subjects=subjects if isinstance(subjects,list) else re.split(r'\s*[,;|]\s*',str(subjects))
                if row.get('mediaType','iBog')=='iBog' and url.startswith('https://') and is_book_url(url):
                    books.append(dict(title=str(row.get('title','')),url=url,subjects=[str(s).strip() for s in subjects if str(s).strip()],isbn=publication_isbn(row)))
            if books:
                cache=dict(fetched=time.time(),books=books);self.data['library_catalog']=cache;self.save()
            elif not response.ok and not cache.get('books'):raise ValueError('iBogs liste over dine bøger kunne ikke hentes.')  # no list is not an empty one
        return cache.get('books',[])

    async def library_books(self,subject):
        """Every iBog this student can open for a subject, from iBog's own list of the account's books (kept a day)."""
        want=normalized(subject)
        return [dict(title=b['title'],url=b['url'],subject=subject) for b in await self.catalog() if any(normalized(s)==want for s in b['subjects'])]

    async def read_folders(self):
        """The student's folders on iBog's own page (Mapper), as the page itself fetches them: name and books."""
        catalog={}
        for book in await self.catalog():
            if book.get('isbn'):catalog.setdefault(book['isbn'],book)
        folders_answer=lambda r:FOLDER_TAGS+'by_resource/' in r.url and r.url.split('?')[0].endswith('/myaccount_user_folder')
        async with self.read_context():
            page=await self.context.new_page()
            try:
                async with page.expect_response(folders_answer,timeout=30000) as answer:
                    await page.goto(FOLDERS_URL,wait_until='domcontentloaded',timeout=30000)
                response=await answer.value
                if not response.ok:raise ValueError('iBogs mapper kunne ikke hentes.')
                shelves=[]
                for ident,name in folder_names(await response.json()):
                    books_answer=lambda r,ident=ident:FOLDER_TAGS+'by_tag_name/' in r.url and r.url.split('?')[0].rstrip('/').endswith('/'+ident)
                    async with page.expect_response(books_answer,timeout=30000) as answer:
                        await page.goto(FOLDERS_URL+'&folder='+quote(ident),wait_until='domcontentloaded',timeout=30000)
                    response=await answer.value
                    if not response.ok:raise ValueError('Mappen '+name+' kunne ikke hentes fra iBog.')
                    books=[{k:catalog[isbn][k] for k in ('title','url','isbn')} for isbn in folder_isbns(await response.json()) if isbn in catalog]
                    shelves.append(dict(name=name,books=sorted(books,key=lambda b:normalized(b['title']))))
                return shelves
            finally:await page.close()

    async def sync_folders(self,force=False):
        """Keep the student's iBog folders (read once a day) and index the chapter list of each folder book once.

        The folders are the student's own sorting of books by subject; the module chat's shelf follows them.
        A folder that cannot be read leaves the saved folders as they are.
        """
        if not self.enabled or self.login_open:return
        try:
            saved=self.data.get('folders') or {}
            # A read that failed is tried again after an hour, not at every Lectio refresh.
            if force or (time.time()-saved.get('fetched',0)>FOLDER_SECONDS and time.time()-self.folder_misses.get('',0)>3600):
                self.folder_misses['']=time.time()
                shelves=await self.read_folders();self.folder_misses.pop('',None)
                with self.state_lock:self.data['folders']=dict(fetched=time.time(),shelves=shelves)
                self.save()
            for book in [b for shelf in (self.data.get('folders') or {}).get('shelves',[]) for b in shelf.get('books',[])]:
                root=book_root(book.get('url'))
                if not root or self.login_open:continue
                if (self.data.get('folder_books') or {}).get(root,{}).get('entries') or any(b.get('entries') and book_root(b.get('url'))==root for b in self.data['books']):continue
                if time.time()-self.folder_misses.get(root,0)<FOLDER_INDEX_RETRY_SECONDS:continue
                try:
                    async with self.read_context():indexed=await asyncio.wait_for(self.index_book(book['url'],''),timeout=25)
                    with self.state_lock:self.data.setdefault('folder_books',{})[root]={k:indexed[k] for k in ('title','url','entries','indexed')}
                    self.save()
                except asyncio.CancelledError:raise
                except Exception as exc:
                    self.folder_misses[root]=time.time()
                    print('iBog-mappens bog kunne ikke indekseres:',book.get('title',''),'·',first_error_line(exc,type(exc).__name__),flush=True)
                await asyncio.sleep(0)
        except asyncio.CancelledError:raise
        except Exception as exc:
            print('iBogs mapper kunne ikke læses:',first_error_line(exc,type(exc).__name__),flush=True)

    def shelf_books(self):
        """The books the module chat may use: every indexed book, and the folder books as records under their folder's name."""
        from lectio_core.books.chat_books import folder_records
        with self.state_lock:
            known=copy.deepcopy(self.data.get('books',[]))
            folders=copy.deepcopy((self.data.get('folders') or {}).get('shelves',[]))
            indexed=copy.deepcopy(list((self.data.get('folder_books') or {}).values()))
        return known+folder_records(folders,known,indexed)

    def lately(self,key,found=bool):
        """What that search gave when it was made lately, as (result, whether every book had answered), else None. A find
        counts for a day, a miss for 6 hours, and a miss that some book had no say in for ten minutes. By the clock on
        the wall: time.monotonic stands still while the Mac sleeps."""
        kept=self.title_searches.get(key)
        if not kept or kept[0]<FRESH_SINCE.get():return None
        sure=len(kept)<3 or kept[2]
        seconds=TITLE_HIT_SECONDS if found(kept[1]) else TITLE_MISS_SECONDS if sure else SEARCH_RETRY_SECONDS
        return (kept[1],sure) if -60<time.time()-kept[0]<seconds else None

    def remember(self,key,result,sure=True):self.title_searches[key]=(time.time(),result,bool(sure))

    def missing(self,book,what):
        """Looked for in this book lately and not there ('soon': the book could not be asked). Opening the book's pages and
        its search takes up to a minute."""
        return self.answers.get(book_root(book.get('url')),'mangler '+normalized(what)) or False

    def note_missing(self,book,what,soon=False):
        self.answers.put(book_root(book.get('url')),'mangler '+normalized(what),'soon' if soon else True,SEARCH_RETRY_SECONDS if soon else WORKED_SECONDS,own=False)

    def remembered_topic(self,term,subject,loose=False):
        """A topic search already made (list), or None when it has not run lately."""
        # The same key as topic_chapters keeps it under (with loose): without it the search was never found,
        # the lesson never got its topic's section and the search ran again at every opening.
        remembered=self.lately(('topic',normalized(term),normalized(subject),loose))
        return remembered[0] if remembered else None

    async def topic_chapters(self,term,subject,loose=False):
        """The book section for a topic written only in the timetable ("Melodik"): searched in the subject's
        known books and the account's other books for the subject. Remembered for a day (a miss for 6 hours)."""
        key=('topic',normalized(term),normalized(subject),loose)
        remembered=self.lately(key)
        if remembered:return remembered[0]
        known=[b for b in self.data['books'] if b['subject']==subject];listed=True
        try:library=await self.library_books(subject)
        except Exception as exc:  # the account's other books are not asked: a miss proves nothing
            print('iBog-boglisten kunne ikke hentes:',first_error_line(exc,type(exc).__name__),flush=True);library=[];listed=False
        roots={book_root(b['url']) for b in known}
        books=known+[b for b in library if book_root(b['url']) not in roots][:8]
        word=normalized(term)
        # The topic or its inflection ("Investering" → "33. Investeringer"), as whole words.
        named=re.compile(r'(?:^|\s)'+re.escape(word)+r'\w{0,4}(?=\s|$)')
        label=lambda title:normalized(re.sub(r'^\s*\d+(?:\.\d+)*\.?\s*','',title))
        def fits(rows):
            # A numbered section whose title names the topic ("2.3 Melodik"), not a menu link or a quote.
            return [h for h in rows if re.match(r'^\d+(?:\.\d+)*\.?\s',h['title']) and named.search(normalized(h['title']))]
        about=lambda rows:[h for h in fits(rows) if named.match(label(h['title']))]
        rows=await self.search_titles(term,books,until=about) if books else []
        hits=fits(rows);sure=listed and getattr(rows,'complete',True)
        # The section that is about the topic, broadest first: "33. Investeringer" before "35.5 Finansiering
        # af en investering", "2.3 Melodik" before "2.3.3 Melodik og akkorder".
        # And the general before what elaborates on it, as in every search of the books (wide_search.heading_order).
        from lectio_core.books.wide_search import heading_order
        hits.sort(key=lambda h:(not named.match(label(h['title'])),heading_order(term,h['title'])[0],h['title'].split()[0].strip('.').count('.'),len(h['title'])))
        best=[]
        if hits:
            hit=hits[0];book=next((b for b in books if book_root(b['url'])==book_root(hit['url'])),{})
            best=[dict(title=hit['title'],url=hit['url'].split('#',1)[0],book_title=book.get('title',''),book_id=book.get('id',''))]
        print('Søgt efter emnet',term,'i',len(books),'bøger til',subject+':',best[0]['title'] if best else 'ikke fundet',flush=True)
        if not best:
            wide,asked_all=await self._wide_search(term,subject,known,loose=loose);sure=sure and asked_all
            if wide:best=[{k:wide[k] for k in ('title','url','book_title','book_id')}]
        self.remember(key,best,sure)
        return best

    async def keyword_search(self,term,subject,limit=3,seconds=100,wide=False):
        """keyword_search_now, asked once: the search field asks for the same words ahead and for its first pages, so the
        search itself waits for the one that is already running."""
        running=self.__dict__.setdefault('_keyword_running',{});key=(normalized(term),subject,limit,wide)
        task=running.get(key)
        if task is None or task.done() or task.get_loop() is not asyncio.get_running_loop():
            task=running[key]=asyncio.create_task(self.keyword_search_now(term,subject,limit,seconds,wide))
            task.add_done_callback(lambda done:(running.pop(key,None) if running.get(key) is done else None,done.cancelled() or done.exception()))
        return [dict(hit) for hit in await asyncio.shield(task)]

    async def keyword_search_now(self,term,subject,limit=3,seconds=100,wide=False):
        """Words the student searches for in "Find kapitler og opgaver" ("Gallups kompasmodel", "nonverbale tegn"):
        the pages where the books themselves find them, also when no heading names them and in books without
        numbered sections. The subject's own books first, the account's other books for the subject only when
        those have nothing. Remembered for a day (a miss for 6 hours).

        wide: the pages the book excerpts are chosen from (candidate_pages): also those that only mention the words,
        and searched for the words that say which thing it is ("smok" for "SMOK model")."""
        from lectio_core.books.wide_search import candidate_pages,content_words,key_words,ranked_pages,shared_pages
        words=key_words(term) if wide else content_words(term)
        if not words:return []
        key=('keyword',normalized(term),normalized(subject),limit)+(('wide',) if wide else ())
        remembered=self.lately(key)
        if remembered:return remembered[0]
        if key in self.__dict__.get('_ask_again',()):
            # forget_keyword_search: the books themselves are asked, not the answers kept from them.
            self._ask_again.discard(key);asked=FRESH_SINCE.set(time.time())
            try:return await self.keyword_search_now(term,subject,limit,seconds,wide)
            finally:FRESH_SINCE.reset(asked)
        deadline=time.monotonic()+seconds;phrase=' '.join(words)
        ranked=candidate_pages if wide else ranked_pages
        known=[b for b in self.data['books'] if b['subject']==subject]
        menus=self.__dict__.setdefault('_search_menus',{});state=dict(sure=True)
        async def menu(books):
            # What a book's search page shows whatever is searched for (its own menu), found once per book.
            roots=[r for r in dict.fromkeys(book_root(b.get('url')) for b in books) if r]
            missing=[dict(url=root) for root in roots if root not in menus]
            if missing and time.monotonic()<deadline:
                # Only a menu that was really read is kept: a book whose search failed is asked again next time.
                rows=await self.search_titles('zqxvkjwpq',missing,urgent=True)
                if getattr(rows,'complete',True):
                    for book in missing:menus[book['url']]=set()
                for row in rows:menus.setdefault(book_root(row['url']),set()).add(str(row['url']).split('#',1)[0])
            return set().union(*(menus.get(root,set()) for root in roots))
        async def look(books):
            if not books or time.monotonic()>deadline:return []
            # What answers directly is there in a fraction of a second. With finds among it the student does not wait for the
            # books that must be opened (two of Dansk's 18 held a search back for 34 s): they are finished behind it.
            rows=await self.search_titles(phrase,books,urgent=True,quick=True)
            async def ranked_hits(rows,shown):
                # A book whose menu is not known cannot be judged: its menu pages would look like finds.
                judged=lambda rows:[row for row in rows if book_root(row['url']) in rows_direct or book_root(row['url']) in menus]
                rows_direct=rows.direct
                if len(judged(rows))<len(rows) or not getattr(rows,'complete',True):state['sure']=False
                hits=ranked(term,judged(rows),shown,limit)
                if hits or len(words)==1:return hits
                # No page for the words together: the pages each word's own search finds, when they are the same pages.
                if time.monotonic()>deadline:return []
                single=sorted(words,key=len,reverse=True)[:3]
                alone=dict(zip(single,await asyncio.gather(*(self.search_titles(word,books,urgent=True,quick=bool(rows.waiting)) for word in single))))
                if not all(getattr(each,'complete',True) for each in alone.values()):state['sure']=False
                rows_direct=set().union(rows.direct,*(each.direct for each in alone.values()))
                return ranked(term,judged(shared_pages(alone)),shown,limit)
            closed=lambda rows:[book for book in books if book_root(book.get('url')) not in rows.direct]
            if rows.waiting:
                hits=ranked(term,[row for row in rows if book_root(row['url']) in rows.direct],set(),limit)
                if hits:
                    state['partly']=True;self.finish_later(phrase,rows.waiting);return hits
                rows,shown=await asyncio.gather(self.search_titles(phrase,books,urgent=True),menu([dict(url=root) for root in rows.waiting]))
            else:shown=await menu(closed(rows))
            return await ranked_hits(rows,shown)
        hits=await look(known)
        if not hits:
            try:library=await self.library_books(subject)
            except Exception as exc:
                print('iBog-boglisten kunne ikke hentes:',first_error_line(exc,type(exc).__name__),flush=True);library=[];state['sure']=False
            roots={book_root(b['url']) for b in known}
            others=[b for b in library if book_root(b['url']) not in roots][:8]
            hits=await look(others);known=known+others
        found=[]
        for hit in hits:
            book=next((b for b in known if book_root(b['url'])==book_root(hit['url'])),{})
            found.append(dict(title=hit['title'],url=hit['url'],book_title=book.get('title',''),book_id=book.get('id',''),match=hit['match'],section=hit.get('section','')))
        print('Søgt efter ordene',term,'i bøgerne til',subject+(' (sider til uddrag)' if wide else '')+':',', '.join(f['title'] for f in found) or 'ikke fundet',flush=True)
        # A miss while a book could not be judged or did not answer proves nothing, so it is not remembered.
        # Finds with some books still to come are good for now; when those are in, the next search counts them too.
        if state.get('partly'):self.title_searches[key]=(time.time()-TITLE_HIT_SECONDS+SEARCH_RETRY_SECONDS,found,True)
        elif found or state['sure']:self.remember(key,found)
        return found

    def forget_keyword_search(self,term,subject,limit=3,wide=False):
        """keyword_search's pages turned out not to hold the words (a search page read before its results came): the
        next search for them asks the books again instead of remembering those pages for a day."""
        key=('keyword',normalized(term),normalized(subject),limit)+(('wide',) if wide else ())
        self.title_searches.pop(key,None);self.__dict__.setdefault('_ask_again',set()).add(key)

    async def chapter_pages(self,url,title='',limit=8):
        """The pages under a chapter of a book, in the book's order (chapter_rows): the reader's table of contents opens a
        chapter's own pages when the chapter is shown, as extend_reference_index uses. Remembered for some days."""
        target=str(url or '').split('#',1)[0]
        if not target.startswith('https://') or not urlsplit(target).hostname:return []
        kept=self.answers.get(book_root(target),'kapitel '+target)
        if kept is not None:return kept[:limit]
        book=next((b for b in self.data['books'] if book_root(b.get('url'))==book_root(target)),None) or (self.data.get('folder_books') or {}).get(book_root(target)) or {}  # a folder book's chapters are known too
        async with self.read_context():
            page=await self.context.new_page()
            try:
                await page.goto(target,wait_until='domcontentloaded',timeout=30000)
                await page.get_by_role('button',name=re.compile(r'Min profil',re.I)).first.wait_for(state='visible',timeout=15000)
                await page.locator('nav a.toc-link__trigger[href]').first.wait_for(state='attached',timeout=15000)
                rows=await page.locator('nav a.toc-link__trigger[href]').evaluate_all(CHAPTER_ROWS,target)
            finally:await page.close()
        # A section's own subsections, once known ("27.1.1" under "27.1"), are not where the section ends.
        number=re.match(r'\s*(\d+(?:\.\d+)+)',str(title or ''))
        found=chapter_rows(rows,target,[entry.get('url') for entry in book.get('entries') or []
                                        if not (number and str(entry.get('title') or '').strip().startswith(number[1]+'.'))])
        print('Undersider til kapitlet',(title or target)+':',', '.join(row['title'] for row in found) or 'ingen',flush=True)
        # A chapter without pages may be one whose list was not drawn yet: it is looked at again the same day.
        self.answers.put(book_root(target),'kapitel '+target,found,WORKED_SECONDS if found else TITLE_MISS_SECONDS,own=False)
        return found[:limit]

    async def wide_search(self,name,subject,books=(),loose=False):
        """The exact words found nothing: other forms of them, each word alone, and all the subject's books.
        Remembered like the exact search, so a lesson is not looked up again on every fetch."""
        return (await self._wide_search(name,subject,books,loose))[0]

    async def _wide_search(self,name,subject,books=(),loose=False):
        """(the section or None, whether every book has answered)."""
        from lectio_core.books.wide_search import best_hit,title_holds_all,wide_queries
        queries=wide_queries(name)
        if not queries:return None,True
        known=list(books) or [b for b in self.data['books'] if b['subject']==subject]
        # The automatic fetch looks in the subject's own books; every other book only when the student searches or there are none.
        library=[];listed=True
        if loose or not known:
            try:library=await self.library_books(subject)
            except Exception as exc:
                listed=False;print('iBog-boglisten kunne ikke hentes:',first_error_line(exc,type(exc).__name__),flush=True)
        roots={book_root(b.get('url')) for b in known}
        everything=known+[b for b in library if book_root(b['url']) not in roots][:8]
        key=('wide',normalized(name),normalized(subject),loose)
        remembered=self.lately(key)
        if remembered:return remembered
        results={}
        for query in queries:
            results[query]=await self.search_titles(query,everything,until=lambda rows:any(title_holds_all(name,row['title']) for row in rows))
            if any(title_holds_all(name,row['title']) for row in results[query]):break
        # What every search page shows anyway (the book's menu) is found by searching for nonsense, and only when a title did not settle it.
        menu=[];sure=listed and all(getattr(rows,'complete',True) for rows in results.values())
        if loose and not any(title_holds_all(name,row['title']) for rows in results.values() for row in rows):
            direct=set.intersection(*(rows.direct for rows in results.values())) if results else set()
            shown=await self.search_titles('zqxvkjwpq',[book for book in everything if book_root(book['url']) not in direct])
            menu=[row['url'].split('#',1)[0] for row in shown if book_root(row['url']) not in shown.direct]
            # A book whose menu could not be read cannot be judged: its menu pages would look like finds.
            read={book_root(row['url']) for row in shown}|direct
            if not getattr(shown,'complete',True):
                sure=False;results={query:[row for row in rows if book_root(row['url']) in read] for query,rows in results.items()}
        hit=best_hit(name,results,loose,menu)
        found=None
        if hit:
            book=next((b for b in everything if book_root(b['url'])==book_root(hit['url'])),{})
            found=dict(title=hit['title'],url=hit['url'].split('#',1)[0],book_title=book.get('title',''),book_id=book.get('id',''),match=hit['match'])
        print('Søgt bredt efter',name,'i',len(everything),'bøger til',subject+':',found['title'] if found else 'ikke fundet',flush=True)
        self.remember(key,found,sure)
        return found,sure or bool(found)

    def remember_entries(self,book,rows):
        """A chapter found once (by the book's own search, or as the teacher's own link) stays in the book's index.

        Animal Farm's table of contents lists no chapters, so "kapitel 3" was only found while the publisher's
        search answered; a later failed search dropped it again from this and every later lesson."""
        merged={e['url']:e for e in book.get('entries',[])};changed=False
        # A section anchor keeps its own title ("1.1 Why I Write" is ?id=138#c346, not the chapter page).
        known={(normalized(e.get('title','')),str(e['url']).split('#',1)[0]) for e in merged.values()}
        for title,url in rows:
            title=' '.join(str(title or '').split('|',1)[0].split());url=str(url or '')
            if not title or not url or book_root(url)!=book_root(book.get('url')) or url in merged:continue
            if (normalized(title),url.split('#',1)[0]) in known:continue
            merged[url]=dict(title=title,url=url);known.add((normalized(title),url.split('#',1)[0]));changed=True
        if changed:
            book['entries']=list(merged.values());self.save()

    def saved_page_titles(self):
        """{book root: [(title, url)]} of the numbered book pages the app has read and saved (iBog/visninger).

        Only each file's last bytes are read (the title and address follow the page), and the result is kept
        until the folder changes: no request leaves the computer."""
        folder=self.root/'visninger'
        try:stamp=folder.stat().st_mtime_ns
        except OSError:return {}
        cached=getattr(self,'_saved_pages',None)
        if cached and cached[0]==stamp:return cached[1]
        pages={}
        for path in folder.glob('*.json'):
            try:
                with open(path,'rb') as handle:
                    handle.seek(0,2);handle.seek(max(0,handle.tell()-20000));tail=handle.read().decode('utf-8','ignore')
                titles=re.findall(r'"title": ("(?:[^"\\]|\\.)*")',tail);urls=re.findall(r'"url": "(https://[^"]+)"',tail)
                if not titles or not urls:continue
                title=' '.join(str(json.loads(titles[-1])).split());root=book_root(urls[-1])
                if root and re.match(r'(?i)^(?:(?:kap(?:itel)?\.?|chapter|cap[ií]tulo|chapitre|opgave|case|exercise)\s*)?\d+(?:\.\d+)*\s*[:.–—-]?\s*\S',title):
                    pages.setdefault(root,[]).append((title,urls[-1]))
            except (OSError,ValueError):continue
        self._saved_pages=(stamp,pages)
        return pages

    async def chapter_in_linked_book(self,kind,number,instruction,direct,books,word_in_book=None):
        roots={book_root(link.get('url')) for link in direct}
        linked=[book for book in books if book_root(book.get('url')) in roots]
        if len(linked)!=1:return None
        word=re.search(r'(?i)\b(chapter|cap[ií]tulo|kapitel|kap|afsnit)\b\.?\s*:?\s*'+re.escape(number)+r'(?!\d)(?!\.\d)',instruction)
        if not word:return None
        # "kapitel 3" in an English novel: the book's own word for its chapters ("Chapter 3") is searched for.
        query=(word_in_book or ('Kapitel' if word[1].casefold()=='kap' else word[1].capitalize()))+' '+number
        if self.missing(linked[0],'search '+query):return None
        try:hits=await self.search_titles(query,linked)
        except Exception as exc:
            self.note_missing(linked[0],'search '+query,soon=True)  # no login or no net: not tried again on every fetch
            print('iBog-søgning efter',query,'mislykkedes:',first_error_line(exc,type(exc).__name__),flush=True);return None
        selected,_=match_sections(query,hits)
        if len({entry['url'].split('#')[0] for entry in selected})!=1:return None
        self.remember_entries(linked[0],[(selected[0]['title'],selected[0]['url'])])
        return dict(selected[0],book=linked[0])

    async def search_titles(self,query,books,until=None,urgent=False,quick=False):
        """Each book's own search ("Søg i denne iBog") for a named text ("Ringen"); results only from
        these books. ibog.dk's shared search looks through all the account's books. `until` stops at a fitting hit.
        A book that has answered the same question before is not opened again (SearchStore). The others are searched
        several at the same time, each on its own page; the hits keep the books' order.
        `urgent`: the student is waiting, so the search does not queue behind the lessons' own lookups.
        Every book is asked directly first (direct_search), all at the same time; only one that does not answer there is
        opened. `quick`: those are left in found.waiting instead, for the caller to decide whether it is worth the wait."""
        roots=[r for r in dict.fromkeys(book_root(b.get('url')) for b in books) if r][:25]
        found=SearchResult()
        if not roots:return found
        question=search_question(query);rows_of={}
        for root in roots:
            rows=self.answers.get(root,'direkte '+question)
            if rows is not None:rows_of[root]=rows;found.direct.add(root);continue
            rows=self.answers.get(root,question)
            if rows is not None:rows_of[root]=rows
        state=dict(stop=bool(until) and any(until(rows) for rows in rows_of.values()),late=False)
        resting=self.__dict__.setdefault('_resting',{});deadline=time.monotonic()+TITLE_SEARCH_SECONDS
        queue=[root for root in roots if root not in rows_of];failed=[]
        if not urgent:
            # A book that failed twice in a row is left alone for a while; the student's own search and "Opdatér helt" ask it all the same.
            asked=[root for root in queue if FRESH_SINCE.get() or resting.get(root,(0,0))[1]<=time.monotonic()]
            if len(asked)<len(queue):found.complete=False
            queue=asked
        async def directly(root):
            try:rows=await self.ask_directly(root,query)
            except Exception:return  # its page is opened instead
            rows_of[root]=rows;found.direct.add(root);resting.pop(root,None)
            if until and until(rows):state['stop']=True
        if queue and not state['stop']:
            async with self.read_context():await asyncio.gather(*(directly(root) for root in queue))
            queue=[root for root in queue if root not in rows_of]
        if quick:found.waiting=[root for root in roots if root not in rows_of];queue=[];found.complete=found.complete and not found.waiting
        slots=self.__dict__.setdefault('_search_slots',asyncio.Semaphore(SEARCH_PAGES_TOTAL))
        waiting=self.__dict__.setdefault('_urgent_searches',[0])
        async def search(page,root):
            rows=rows_of[root]=await self.ask_book(page,root,query,slots)
            resting.pop(root,None)
            if until and until(rows):state['stop']=True
        async def fresh_page(old=None):
            if old is not None:
                try:await old.close()
                except Exception:pass
            page=await self.context.new_page()
            try:await light_page(page)
            except BaseException:  # the search was stopped in this moment
                await page.close();raise
            return page
        async def worker(todo,second):
            page=await fresh_page()
            try:
                while todo and not state['stop']:
                    # The lessons' own lookups stand back while the student's search runs.
                    while not urgent and waiting[0] and time.monotonic()<deadline:await asyncio.sleep(0.3)
                    # Another worker may have taken the last book, or found the hit, during that wait.
                    if not todo or state['stop']:break
                    if time.monotonic()>deadline:
                        state['late']=True;return
                    root=todo.pop(0)
                    try:await search(page,root)
                    except Exception as exc:
                        print('Søgning i',root,'mislykkedes:',str(exc).splitlines()[0] if str(exc) else type(exc).__name__,flush=True)
                        if second:
                            found.complete=False
                            # The browser was closed, or the Mac had no net: no fault of the book's.
                            if not re.search(r'closed|net::ERR_(?:INTERNET_DISCONNECTED|NETWORK_)',str(exc)):
                                times=resting.get(root,(0,0))[0]+1
                                resting[root]=(times,time.monotonic()+min(TITLE_MISS_SECONDS,SEARCH_RETRY_SECONDS*4**(times-1)))
                        else:failed.append(root)
                        # A crashed page fails everything after it.
                        page=await fresh_page(page)
            finally:
                try:await page.close()
                except Exception:pass
        if queue and not state['stop']:
            waiting[0]+=bool(urgent)
            try:
                async with self.read_context():
                    await asyncio.gather(*(worker(queue,False) for _ in range(min(SEARCH_PAGES,len(queue)))))
                    # A book that failed gets one more try after the others, on a fresh page.
                    if failed and not state['stop'] and not state['late']:await worker([r for r in roots if r in failed],True)
            finally:waiting[0]-=bool(urgent)
        if state['late']:
            found.complete=False;print('Søgning efter',query,'stoppet efter',TITLE_SEARCH_SECONDS,'sekunder',flush=True)
        if state['stop']:found.complete=True
        for root in roots:found.extend(rows_of.get(root,[]))
        return found

    async def sign_in_there(self,root):
        """The book's front page as a browser opens it: a book from another publisher signs the student in by itself there
        (about a second, through a few redirects), when the student has it. True when the book gives access afterwards."""
        if self.no_access.get(root,0)>time.time():return False
        page=await self.context.new_page();given=asyncio.Event()
        async def seen(response):
            if SETTINGS in response.url:
                try:
                    if access(await response.json()):given.set()
                except Exception:pass
        try:
            page.on('response',seen)
            await page.goto(root,wait_until='domcontentloaded',timeout=10000)
            await asyncio.wait_for(given.wait(),8)
        except Exception:pass
        finally:await page.close()
        self.direct.forget(root)
        if not given.is_set():self.no_access[root]=time.time()+NO_ACCESS_SECONDS
        return given.is_set()

    async def warm(self,subject):
        """The student has put the cursor in the search field: the access to the subject's books is fetched while they type,
        so the search itself is one short question to each book."""
        if not self.enabled:return
        books=[book_root(book.get('url')) for book in [*self.data['books'],*(self.data.get('shelf') or {}).get('books',[])] if book.get('subject')==subject]
        slots=asyncio.Semaphore(3)
        async def one(root):
            try:
                if (await self.direct.book(self.context.request,root))['token']:return
                async with slots:
                    if await self.sign_in_there(root):await self.direct.book(self.context.request,root)
            except Exception:pass  # the search itself says what does not answer
        async with self.read_context():await asyncio.gather(*(one(root) for root in dict.fromkeys(books) if root))

    async def ask_directly(self,root,query):
        """A book's rows without its page, kept like the others but under a name of their own: they hold no menu."""
        rows=[row for row in await self.direct.ask(self.context.request,root,query) if book_root(row['url'])==root]
        self.answers.put(root,'direkte '+search_question(query),rows)
        return rows

    def finish_later(self,query,roots):
        """The books that did not answer directly are searched through their pages while the student already reads the finds
        of the others. Their page signs the student in there, so the next search gets a direct answer from them too."""
        key=(search_question(query),tuple(roots))
        if key in self.late_searches or not roots:return
        self.late_searches.add(key)
        async def run():
            try:
                async with self.read_context():
                    for root in roots:await self.sign_in_there(root)
                await self.search_titles(query,[dict(url=root) for root in roots])
            except Exception as exc:print('Resten af bøgerne kunne ikke søges:',first_error_line(exc,type(exc).__name__),flush=True)
            finally:self.late_searches.discard(key)
        task=asyncio.create_task(run());kept=self.__dict__.setdefault('_late_tasks',set());kept.add(task);task.add_done_callback(kept.discard)

    async def ask_book(self,page,root,query,slots):
        """That book's hits for the words, kept on this computer. Two lessons that ask the same book for the same words at
        the same time share one search."""
        question=search_question(query);asking=self.__dict__.setdefault('_asking',{})
        if (root,question) in asking:return copy.deepcopy(await asyncio.shield(asking[(root,question)]))
        answer=asking[(root,question)]=asyncio.get_running_loop().create_future()
        try:
            async with slots:rows=await asyncio.wait_for(self.search_book(page,root,query),timeout=BOOK_ANSWER_SECONDS)
            rows=[dict(title=' '.join(r['title'].split()),url=r['url']) for r in rows if book_root(r['url'])==root and r['title'].strip()]
            self.answers.put(root,question,rows);answer.set_result(rows)
            return copy.deepcopy(rows)
        except BaseException as exc:
            # The one that waited tries again itself. A stopped search must not look like its own being stopped.
            answer.set_exception(exc if isinstance(exc,Exception) else ValueError('Søgningen blev afbrudt.'));answer.exception()
            raise
        finally:asking.pop((root,question),None)

    async def search_page_number(self,root):
        """The page of the book's site that shows its search results: 61 in most books, but not in all (0: not known)."""
        number=self.answers.get(root,'søgeside')
        if number:return number
        try:
            response=await self.context.request.get(root+'api/?type=834',timeout=15000)  # the settings its own pages read
            number=int((await response.json())['site']['settings']['searchPageId']) if response.ok else 0
        except Exception:number=0
        if number>0:self.answers.put(root,'søgeside',number)
        return max(number,0)

    async def search_book(self,page,root,query):
        """The links on one book's search result page, read once the book has answered.

        Opened at the address of the results: with four books at a time, typing in the search field of a book's front page
        failed in every third search. The page that was then opened instead was the front page, whatever was searched for,
        and the words counted as not in the book for hours."""
        number=await self.search_page_number(root)
        try:
            async with page.expect_response(search_answer,timeout=30000) as answered:
                if number:await page.goto(root+'?id='+str(number)+'&q='+quote(query),wait_until='domcontentloaded',timeout=25000)
                else:
                    await page.goto(root,wait_until='domcontentloaded',timeout=25000)
                    box=page.locator('#search-field-topbar')
                    await box.wait_for(state='attached',timeout=10000)
                    await page.keyboard.press('Escape')  # The cookie notice covers the page, not the field.
                    await box.fill(query);await box.press('Enter')
            await (await answered.value).body()  # all of it is here, not only its first line
        except Exception:
            if number:self.answers.forget(root,'søgeside')  # the site may have moved it
            raise
        await page.evaluate(DRAWN,300)
        return await page.locator('a[href]').evaluate_all('nodes=>nodes.map(a=>({title:a.innerText.trim(),url:a.href}))')

    async def exercises_by_number(self,item,subject):
        """({'28.15': 'opgave', …}, warning): the numbers in the teacher's text that no word names and the subject's own book
        has as exercises (tasks/numbers_in_book). A chapter whose exercises the saved index has not come to is opened first;
        the warning says that it could not be, so that the lesson is looked up again."""
        from lectio_core.tasks.numbers_in_book import book_says,number_lists
        if not number_lists(item):return {},''
        roots={book_root(l.get('url')) for l in item.get('links',[]) if book_root(l.get('url')) and not l.get('ibog_discovered_link')}
        books=[b for b in self.data['books'] if b['subject']==subject and (not roots or book_root(b['url']) in roots)]
        chosen=[b for b in books if b.get('id')==self.data.get('selected',{}).get(subject)]
        said={};warning=''
        for book in chosen or books:
            # With no book chosen for the subject, a number that is a section in another of its books is not certain.
            others=[] if chosen else [entry for other in books if other is not book for entry in other['entries']]
            said,unread=book_says(item,book['entries'],others)
            unread=[number for number in unread if match_sections('kapitel '+number.split('.')[0],book['entries'])[0]]
            # Numbers without a word are no reason to open all the subject's books.
            if unread and self.connected is not False and len(chosen or books)<=3:
                query='opgave '+' og '.join(unread);tried=self.missing(book,query)
                if not tried:
                    try:await self.extend_reference_index(book,query);tried=True
                    except Exception as exc:
                        # Signed out, the lesson is looked up again when iBog is connected (enrich_cached_ibog's stamp).
                        tried='soon' if self.connected is not False else ''
                        print('Bogens sider kunne ikke åbnes:',book.get('title',''),'·',query,'·',first_error_line(exc,type(exc).__name__),flush=True)
                    said,unread=book_says(item,book['entries'],others)
                    if unread and tried:self.note_missing(book,query,tried=='soon')
                if unread and tried=='soon':warning='iBog: Kapitel '+unread[0].split('.')[0]+' kunne ikke åbnes lige nu, så numrene i lærerens besked er ikke slået op. Appen prøver igen af sig selv.'
            if said:break
        # The text names them all already ("opg 32.8 og 32.9 … I må gerne give 32.09 et skud"): nothing is added.
        try:named={number for kind,number in requested_sections('\n'.join(str(item.get(k) or '') for k in ('title','note','homework_text'))) if kind=='exercise'}
        except ValueError:named=set()
        if said and set(said)<=named:return {},''
        return said,'' if said else warning

    async def resolve(self,item,subject,preferred=None):
        from lectio_core.tasks.named_sections import section_topic,named_section_work,carries_name,named_numbers
        from lectio_core.tasks.numbers_in_book import with_book_numbers
        if not self.enabled or self.login_open:return [],[]
        # "Fremlæggelser" over "28.15 – sammen (TDC)": no word says what the number is, so the subject's own book does.
        # From here the text reads "opgave 28.15 – sammen (TDC)", and the link keeps the number the teacher wrote.
        by_book,not_opened=await self.exercises_by_number(item,subject)
        if by_book:item=with_book_numbers(item,by_book)
        written=lambda kind,number:{'teacher_number':number} if kind=='exercise' and number in by_book else {}
        # "23.3 om neuromarketing": the numbers this lesson names only by their topic. "Læs kap 22.2 om …" is reading
        # as before and brings no exercises.
        by_topic=named_numbers('\n'.join(str(item.get(k) or '') for k in ('title','note','homework_text')).replace('\r\n','\n').replace('\r','\n'))
        instruction=clean_reference_text('\n'.join(str(item.get(k) or '') for k in ('title','note','homework_text')))
        refs=requested_sections(instruction)
        direct=[l for l in item.get('links',[]) if book_root(l.get('url')) and not l.get('ibog_discovered_link')]
        # "Lav opgave 1-5" on a linked page is page-local numbering. It must
        # never turn into five unrelated exercises elsewhere in the book.
        # So is "Titel\nløs opg 3" beside a link to another exercise site (an exam set): its own numbering.
        sites=[l for l in item.get('links',[]) if external_task_site(l.get('url')) and not public_media_key(l.get('url',''))]
        if direct or sites:refs=[r for r in refs if r[0]!='exercise' or '.' in r[1]]
        # "Chapter 1: Old Major's Speech | Animal Farm" is the label of the teacher's own link:
        # that link is the chapter, so the number is no reference to find in the subject's books.
        labels={' '.join(str(l.get('title','')).split()).casefold() for l in direct if l.get('title')}
        def only_labels(number):
            lines=[' '.join(l.split()).casefold() for l in instruction.splitlines() if re.search(r'(?<![\d.])'+re.escape(number)+r'(?!\d)(?!\.\d)',l)]
            return bool(lines) and all(line in labels for line in lines)
        # "Kap. 2: Lav en overblikslæsning" beside the attached "DOX_kap.2_dokumentaren.pdf": the chapter is that file.
        # So is "Homework: read chapter 7" beside "Animal Farm Chapter 7 + prereading.docx". A page of questions
        # named after the chapter ("Chapter 9 worksheet.docx") is not the chapter (chapter_file).
        refs=[r for r in refs if not (r[0]=='chapter' and chapter_file(item.get('links'),r[1])=='file')]
        # "Opgave 1.1.docx" attached by the teacher is the task itself: no exercise 1.1 to look for in the books.
        only_files=attached_file_numbers(item)
        refs=[r for r in refs if not only_files(r[1])]
        # "Udvidet tid opgave 1,3,5" as the label of a link to another site (Min Læring) numbers
        # that site's exercises: no book exercise to look for.
        elsewhere={' '.join(str(l.get('title','')).split()).casefold() for l in item.get('links',[]) if l.get('title') and external_task_site(l.get('url'))}
        def only_elsewhere(number):
            lines=[' '.join(l.split()).casefold() for l in instruction.splitlines()
                   if re.search(r'(?i)\b(?:opg|opgave|opgaver|exercises?|tasks?)\b\.?[^\n]*?(?<![\d.])'+re.escape(number)+r'(?!\d)(?!\.\d)',l)]
            return bool(lines) and all(line in elsewhere for line in lines)
        if elsewhere:refs=[r for r in refs if not (r[0]=='exercise' and '.' not in r[1] and only_elsewhere(r[1]))]
        # "work with chapter 1" beside the teacher's link "Chapter 1: Old Major's Speech" is that same chapter.
        named=lambda number:any(re.search(r'(?i)\b(?:chapter|kapitel|capítulo|chapitre|kap\.?)\s*'+re.escape(number)+r'(?!\d)(?!\.\d)',label) for label in labels)
        # "Læs kap 33.4 + brug 15 min på opg 33.20" labels the link to 33.4: the chapter is that link,
        # but exercise 33.20 is still to be found. An exercise label is that exercise's own link only
        # when the label starts with it ("Opgave 17.2: Booking.com").
        own_exercise=lambda number:any(re.match(r'(?i)(?:opg(?:ave)?|case|exercise|task)\.?\s*'+re.escape(number)+r'(?!\d)(?!\.\d)',label) for label in labels)
        if labels:refs=[r for r in refs if not (only_labels(r[1]) and (r[0]!='exercise' or own_exercise(r[1]))) and not (r[0]=='chapter' and named(r[1]))]
        books=[b for b in self.data['books'] if b['subject']==subject]
        roots={book_root(l['url']) for l in direct}
        candidates=list(roots)
        if not books and preferred and book_root(preferred.get('url')):candidates.append(preferred['url'])
        # New teacher links register themselves without waiting for a complete
        # all-subject discovery pass. Metadata is never copied across accounts.
        for url in candidates:
            if not any(book_root(b['url'])==book_root(url) for b in books):
                async with self.read_context():book=await self.index_book(url,subject)
                # The discovery may have added the same book while it was indexed here: it is there once.
                book['automatic']=True
                self.data['books']=[b for b in self.data['books'] if b['subject']!=subject or book_root(b['url'])!=book_root(book['url'])]+[book]
                books=[b for b in books if book_root(b['url'])!=book_root(book['url'])]+[book];self.save()
        if roots:books=[b for b in books if book_root(b['url']) in roots]
        # A page read once ("Chapter 3: A New Beginning") is part of the book's index from then on.
        saved=self.saved_page_titles() if refs else {}
        for book in books:
            if saved.get(book_root(book['url'])):self.remember_entries(book,saved[book_root(book['url'])])
        named=[b for b in books if len(normalized(b['title']))>=8 and normalized(b['title']) in normalized(instruction)]
        if named:books=named
        # "Så læser vi kapitel 3" with no book: the class's earlier lessons (saved by the app, newest first)
        # say which book's chapter 3. Never against a book this lesson links or names itself.
        earlier_refs=[r for r in item.get('earlier_book_references') or [] if isinstance(r,dict) and r.get('url')]
        def from_earlier(kind,number):
            fitting=[r for r in earlier_refs if r.get('kind')==kind and r.get('number')==number
                     and (not roots or book_root(r['url']) in roots)
                     and (not named or any(book_root(b['url'])==book_root(r['url']) for b in named))]
            titled=[r for r in fitting if len(normalized(r.get('book_title','')))>=4 and normalized(r['book_title']) in normalized(instruction)]
            return (titled or fitting or [None])[0]
        def class_book_root():
            # The book this class read numbered chapters in lately: the one this lesson names, else the newest.
            chapters=[r for r in earlier_refs if r.get('kind')=='chapter' and book_root(r['url'])
                      and (not named or any(book_root(b['url'])==book_root(r['url']) for b in named))]
            titled=[r for r in chapters if len(normalized(r.get('book_title','')))>=4 and normalized(r['book_title']) in normalized(instruction)]
            chosen=(titled or chapters or [None])[0]
            if not chosen:return None
            word=re.match(r'(?i)(chapter|kapitel|cap[ií]tulo|chapitre)\b',chosen.get('title',''))
            return book_root(chosen['url']),(word[1].capitalize() if word else None),chosen
        def earlier_link(reference):
            from lectio_core.lessons.earlier_reference import book_reference_origin
            return dict(title=reference.get('title') or reference['url'],url=reference['url'],source_kind='tekst',book_id=reference.get('book_id',''),
                        book_title=reference.get('book_title',''),matched_book_reference=reference['kind']+' '+reference['number'],ibog_discovered_link=True,
                        reference_origin=book_reference_origin(reference))
        if not self.discovery_sources and len(books)>1:
            chosen=self.data.get('selected',{}).get(subject)
            if chosen:books=[b for b in books if b['id']==chosen]
        links=[];warnings=[not_opened] if not_opened else []
        # After a restart the saved login is only remembered. Confirm it now, or
        # chapter expansion and the book search below would be skipped.
        if refs and self.connected is None:
            try:
                async with self.read_context():pass
            except Exception:pass  # Without a confirmed login the saved index is still used.
        # A later reference can open the exercise page that also holds an earlier
        # one (25.2 opens "Opgaver til 25.1-25.4"). Retry misses once on the grown index.
        size=lambda:sum(len(b['entries']) for b in books)
        pending=list(refs);before=size();ambiguous={}
        for attempt in (0,1):
            missed=[]
            for kind,number in pending:
                # A section named with its topic is looked up in the book itself: its page's exercises come with it.
                earlier=from_earlier(kind,number) if kind=='chapter' and not roots and number not in by_topic else None
                if earlier:
                    # The chapter the class read is known already: no book index or search is opened for it.
                    if earlier['url'] not in {link['url'] for link in links}:links.append(earlier_link(earlier))
                    continue
                exercise_label='case ' if re.search(r'(?i)\bcases?\s*'+re.escape(number)+r'(?!\d)(?!\.\d)',instruction) else 'opgave '
                query=(exercise_label if kind=='exercise' else 'kapitel ')+number
                options=[];line=''
                for book in books:
                    hits,missing=match_sections(query,book['entries'])
                    # Opening the book's pages and its search takes up to a minute; a reference that was not
                    # there is not looked for again on every 30-second fetch, only after some days.
                    if missing and self.connected is True and not self.missing(book,query):
                        prefix=number.split('.')[0]
                        possible,_=match_sections('kapitel '+prefix,book['entries'])
                        certain=book_root(book['url']) in roots or book in named
                        soon=False
                        if possible or (certain and kind=='chapter' and sibling_chapter(book['entries'],number)):
                            # A page that did not open is looked at again soon. The lesson's other references are still found.
                            try:await self.extend_reference_index(book,query)
                            except Exception as exc:
                                if self.connected is not True:raise  # the login has run out: that is what the lesson shows
                                soon=True;print('Bogens sider kunne ikke åbnes:',book.get('title',''),'·',query,'·',first_error_line(exc,type(exc).__name__),flush=True)
                            hits,missing=match_sections(query,book['entries'])
                        if missing and certain:
                            soon=await self.search_reference(book,kind,number,query)=='retry' or soon
                            hits,missing=match_sections(query,book['entries'])
                        if missing:self.note_missing(book,query,soon)
                    mentions=[l for l in instruction.splitlines() if re.search(r'(?<![\d.])'+re.escape(number)+r'(?!\d)(?!\.\d)',l)]
                    # Prefer the line that names it as an exercise ("Opgave: 17.3: …") over "kap. 17.3".
                    line=next((l for l in mentions if re.search(r'(?i)\b(?:opg(?:ave)?|case)\b\.?\s*:?\s*'+re.escape(number)+r'(?!\d)(?!\.\d)',l)),mentions[0] if mentions else '')
                    if not hits and line:
                        # The teacher's own line can name the exercise ("case 18.2 Nicehair").
                        hits=[h for h in match_sections(line,book['entries'])[0] if h['match']==kind+' '+number]
                    if not hits and kind=='exercise':
                        # The whole list decides a bare number: "OPGAVE: 18.1 18.2 18.3" holds the chapter's case 18.2.
                        hits=[h for h in match_sections(instruction,book['entries'])[0] if h['match']==kind+' '+number]
                    if kind=='exercise' and line:
                        # Book editions renumber exercises: "Opgave 17.3: Danskernes forbrug af
                        # sødmælk" is 17.5 in this edition. The teacher's title wins over the number.
                        titled=exercise_by_title(line,number,book['entries'])
                        if titled and not any(h['url']==titled['url'] for h in hits):
                            own=re.match(r'(?i)^\s*(?:opgave|case)\s+(\d+(?:\.\d+)*)',titled['title'])
                            hits=[dict(titled,match=kind+' '+(own[1] if own else number))]
                    options.extend((book,entry) for entry in hits)
                named_miss=''
                if kind=='exercise' and options:
                    # "Lav opgave 16.5 (Bones)": the teacher's name for the exercise picks the book.
                    # A name no book uses is a missing exercise, not a choice between books – also
                    # with a single book: "Lav opgave 13.4 Montana" is not that book's 13.4 Airtame.
                    fitting,names=exercise_name_fit(line,number,options)
                    if fitting:options=fitting
                    elif names:named_miss=names
                chosen=choose_reference(options,item) if not named_miss else None
                # Several books hold the number ("kap 12" in Marketing and Innovationsgrundbogen):
                # the book chosen for the subject in the book settings decides.
                preferred_book=self.data.get('selected',{}).get(subject)
                if named_miss:
                    # "Lav opgave 16.5 (Bones)" in an older edition: the exercise of that name in this one.
                    renamed=exercise_by_name(exercise_name(line,number),books,number)
                    if renamed:
                        own=re.match(r'(?i)^\s*(?:opgave|case)\s+(\d+(?:\.\d+)*)',renamed[1]['title'])
                        chosen=(renamed[0],dict(renamed[1],match=kind+' '+(own[1] if own else number)));named_miss=''
                    else:
                        # No exercise anywhere carries the name: it describes the exercise ("Opgave 20.4
                        # (Fartkontrol)" for »OOONO«, a traffic-alarm case), so the teacher's number decides.
                        described=exercise_name(line,number);named_miss=''
                        chosen=choose_reference(options,item)
                        if chosen:chosen=(chosen[0],dict(chosen[1],notice=f'Læreren kalder opgaven »{described}«; opgave {number} i bogen hedder »{chosen[1]["title"].split(":",1)[-1].strip()}«.'))
                if not chosen and not named_miss and preferred_book:
                    own=[(b,e) for b,e in options if b.get('id')==preferred_book]
                    if len({e['url'] for _,e in own})==1:chosen=own[0]
                if chosen:
                    book,entry=chosen;work=[]
                    topic=section_topic(instruction,number) if kind=='chapter' and number in by_topic else ''
                    if topic:
                        # "23.3 om neuromarketing": the name decides. The section of that name brings the exercises
                        # on its own page as the lesson's tasks; a name only "Opgave 23.3" carries means that exercise.
                        section,work=named_section_work(topic,number,entry,book['entries'])
                        on_page='page exercises '+entry['url']
                        if section and not work and carries_name(entry['title'],topic) and self.connected is True and not self.missing(book,on_page):
                            # The page's exercises are not in the index yet: its headings are read once.
                            unread=False
                            try:await self.extend_reference_index(book,'',pages=[entry['url']])
                            except Exception:unread=True
                            section,work=named_section_work(topic,number,entry,book['entries'])
                            if not work:self.note_missing(book,on_page,soon=unread)
                        if not section:entry=None
                    for found in ([entry] if entry else [])+work:
                        if found['url'] not in {link['url'] for link in links}:
                            links.append(dict(title=found['title'],url=found['url'],source_kind='tekst',book_id=book['id'],book_title=book['title'],matched_book_reference=found.get('match') or kind+' '+number,ibog_discovered_link=True,**({'notice':found['notice']} if found.get('notice') else {}),**written(kind,number)))
                else:
                    if named_miss:missed.append((kind,number,'iBog: '+named_miss));continue
                    if options:ambiguous[(kind,number)]=options
                    missed.append((kind,number,'iBog: '+('Opgave ' if kind=='exercise' else 'Afsnit ')+number+(' passer til flere bøger, og lærerens henvisning afgør ikke hvilken.' if options else ' er endnu ikke fundet i fagets bøger.')))
            if attempt==0 and missed and size()>before:
                pending=[(k,n) for k,n,_ in missed];continue
            # "kap 16.2" fits two books, but this lesson's "Case 16.2: Københavns Skiklub" was found in
            # one of them: the lesson works in that book, so the same book settles the other reference.
            settled={link.get('book_id') for link in links}|{l.get('book_id') for l in item.get('links',[]) if l.get('ibog_discovered_link') and l.get('book_id')}
            settled.discard(None);settled.discard('')
            for kind,number,message in list(missed):
                fitting=[(b,e) for b,e in ambiguous.get((kind,number),[]) if b['id'] in settled]
                if len(settled)==1 and len({e['url'] for _,e in fitting})==1:
                    book,entry=fitting[0];missed.remove((kind,number,message))
                    if entry['url'] not in {link['url'] for link in links}:
                        links.append(dict(title=entry['title'],url=entry['url'],source_kind='tekst',book_id=book['id'],book_title=book['title'],matched_book_reference=entry.get('match') or kind+' '+number,ibog_discovered_link=True,**written(kind,number)))
            for kind,number,message in list(missed):
                # Not found, or found in several books: the class's earlier lesson with the same number decides.
                earlier=from_earlier(kind,number)
                if earlier:
                    missed.remove((kind,number,message))
                    fitting=[(b,e) for b,e in ambiguous.get((kind,number),[]) if book_root(e['url'])==book_root(earlier['url'])]
                    if len({e['url'] for _,e in fitting})==1:
                        book,entry=fitting[0]
                        found=dict(earlier_link(earlier),title=entry['title'],url=entry['url'],book_id=book['id'],book_title=book['title'])
                    else:found=earlier_link(earlier)
                    if found['url'] not in {link['url'] for link in links}:links.append(dict(found,**written(kind,number)))
            for kind,number,message in list(missed):
                # "Read chapter 3" beside a link to this book's chapter 2: the book's table lists no chapters, so its own search finds it.
                entry=await self.chapter_in_linked_book(kind,number,instruction,direct,books) if kind=='chapter' else None
                class_book=class_book_root() if kind=='chapter' and not entry and not roots else None
                if class_book:
                    # No book in this lesson: the book the class has read chapters in lately is searched.
                    class_root,word_in_book,class_reference=class_book
                    entry=await self.chapter_in_linked_book(kind,number,instruction,[dict(url=class_root)],books,word_in_book)
                    if entry:
                        from lectio_core.lessons.earlier_reference import book_reference_origin
                        entry['reference_origin']=book_reference_origin(dict(class_reference,kind=kind,number=number,book_title=entry['book']['title']),class_book=True)
                if entry:
                    missed.remove((kind,number,message));book=entry['book']
                    if entry['url'] not in {link['url'] for link in links}:
                        links.append(dict(title=entry['title'],url=entry['url'],source_kind='tekst',book_id=book['id'],book_title=book['title'],matched_book_reference=kind+' '+number,ibog_discovered_link=True,
                                          **({'reference_origin':entry['reference_origin']} if entry.get('reference_origin') else {})))
            # A number read as a section only because of its topic ("14.12 om …" may be a date) is no missing reference.
            warnings.extend(message for kind,number,message in missed if not (kind=='chapter' and number in by_topic));break
        # A named theory heading can be matched without a chapter number, but
        # exercises require an explicit assignment or the linked page's prompts.
        if not refs:
            for book in books:
                for entry in book['entries']:
                    label=re.sub(r'^\s*\d+(?:\.\d+)*[.)]?\s*','',entry['title']).strip()
                    key=normalized(label)
                    if len(key)<12 or len(key.split())<2 or re.match(r'(?i)opgaver?|exercises?|questions?',label):continue
                    if key in normalized(instruction) and entry['url'] not in {l['url'] for l in links}:
                        links.append(dict(title=entry['title'],url=entry['url'],source_kind='tekst',book_id=book['id'],book_title=book['title'],matched_book_reference='theory '+label,ibog_discovered_link=True))
        # A lesson whose only text is its timetable topic ("Melodik") reads that topic's section in the books.
        topic=' '.join(str(item.get('title') or '').rsplit(' - ',1)[-1].split()) if str(item.get('title') or '').count(' - ')>=2 else ''
        if not refs and not direct and not links and topic and not str(item.get('note') or '').strip() and normalized(item.get('homework_text',''))==normalized(topic):
            for hit in await self.topic_chapters(topic,subject):
                links.append(dict(title=hit['title'],url=hit['url'],source_kind='tekst',book_id=hit.get('book_id',''),book_title=hit.get('book_title',''),matched_book_reference='theory '+topic,ibog_discovered_link=True))
        # A lesson that only names a work or a VØ case ("Klaus Rifbjerg »Livet på badeværelset«", "Danica
        # Pharma casen") is looked up with the publisher's search in the subject's own books.
        from lectio_core.materials.topic_research import book_search_name,named_book_sources
        name=book_search_name(item,subject) if not refs and not direct and not links else ''
        if name:
            fits=lambda rows:[h for h in rows if named_book_sources(name,[dict(h,text='x'*80)])]
            # The automatic fetch runs every 30 seconds; searching each book's site again every time
            # made one lesson take up to a minute. A found text is remembered for a day, a miss for 6 hours.
            key=(normalized(name),tuple(sorted({book_root(b.get('url')) for b in books}-{None,''})))
            remembered=self.lately(key,found=fits)
            if remembered:hits,searched=remembered[0],False
            else:
                searched=True
                try:
                    hits=await self.search_titles(name,books,until=fits)
                    self.remember(key,hits,getattr(hits,'complete',True))
                except Exception as exc:hits=[];print('iBog-søgning efter',name,'mislykkedes:',first_error_line(exc,type(exc).__name__),flush=True)
            fitting=fits(hits)
            hit=next((h for h in fitting if '#' not in h['url']),fitting[0] if fitting else None)
            book=next((b for b in books if hit and book_root(b['url'])==book_root(hit['url'])),None)
            if hit and book:
                url=hit['url'].split('#',1)[0]
                links.append(dict(title=hit['title'],url=url,source_kind='tekst',book_id=book['id'],book_title=book['title'],matched_book_reference='theory '+hit['title'],ibog_discovered_link=True))
            if searched:print('Søgt i fagets iBøger efter',name+':',hit['title'] if hit and book else 'ikke fundet',flush=True)
            if not (hit and book):
                try:wide=await self.wide_search(name,subject,books)
                except Exception as exc:wide=None;print('Bred iBog-søgning efter',name,'mislykkedes:',first_error_line(exc,type(exc).__name__),flush=True)
                if wide:
                    links.append(dict(title=wide['title'],url=wide['url'],source_kind='tekst',book_id=wide['book_id'],book_title=wide['book_title'],matched_book_reference='theory '+wide['title'],ibog_discovered_link=True))
        for link in direct:
            # "Chapter 2: The Rebellion | Animal Farm" as the teacher's link names a chapter the book's own table may lack.
            label=link.get('title','').split('|',1)[0].strip()
            book=next((b for b in books if book_root(b['url'])==book_root(link['url'])),None)
            if book and re.match(r'(?i)^(?:kap(?:itel)?\.?|chapter|cap[ií]tulo|chapitre)\s*\d+(?:\.\d+)*\s*[:.–—-]\s*\S',label):
                self.remember_entries(book,[(label,link['url'])])
        for link in direct:
            # The teacher's own chapter link is already stronger evidence than
            # a book-wide lookup. Preserve its URL and classify its actual label.
            if link['url'] in {l['url'] for l in links}:continue
            label=link.get('title','').split('|',1)[0].strip()
            number=re.match(r'(?i)^(?:(opgave|case|exercise|task)\s+|(?:kap(?:itel)?\.?|afsnit|chapter)\s*)?(\d+(?:\.\d+)*)(?:[)\s:–—-]|\.(?=\s|$)|$)',label)
            book=next((b for b in books if book_root(b['url'])==book_root(link['url'])),None)
            if number and book:
                kind='exercise' if number[1] else 'chapter'
                links.append(dict(title=link['title'],url=link['url'],source_kind='tekst',book_id=book['id'],book_title=book['title'],matched_book_reference=kind+' '+number[2],ibog_discovered_link=False))
        return in_teacher_order(links,refs),warnings
