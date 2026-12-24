"""Use the actual linked book questions when the teacher assigns their exercises."""
import hashlib
import re
from urllib.parse import urlsplit,parse_qs
from lectio_core.books.book_hosts import canonical_book_host,is_book_url
from lectio_core.tasks.material_assignments import module_instruction_text


# Sites where the exercise is done on the site itself. They hold no text to answer, so they are never a task of their own.
_PRACTICE_HOSTS=('quizlet.com','kahoot.it','kahoot.com','menti.com','mentimeter.com','iquiz.dk','socrative.com','wordwall.net','blooket.com',
                 'gimkit.com','quizizz.com','wayground.com','duolingo.com','minlaering.dk','bookwidgets.com','booklet.dk','booklet.com','ahaslides.eu','ahaslides.com',
                 'memrise.com','learningapps.org','nearpod.com','educaplay.com','matematikfessor.dk','grammatip.com')
_PRACTICE_NAME=re.compile(r'(?i)(?<![\w-])(?:quizlet|kahoot|menti(?:meter)?|iquiz|socrative|wordwall|blooket|gimkit|quizizz|duolingo|min\s?læring|minlaering|bookwidgets|booklet|ahaslides|memrise|learningapps|nearpod|educaplay|matematikfessor|grammatip)(?![\w-])')


def is_online_practice(url):
    host=(urlsplit(str(url or '')).hostname or '').casefold()
    return any(host==name or host.endswith('.'+name) for name in _PRACTICE_HOSTS)


# "In your booklet", "the grammar booklet", "booklet s. 4": the teacher's own, not the site.
_OWN_BOOKLET=re.compile(r'(?i)\b(?:jeres|din|vores|mit|min|lærerens|et|en|your|our|my|a|the|this)\s+(?:[\w-]+\s+)?booklet\b|\bbooklet(?=\s+(?:s\.|side|p\.|pp\.|page|kap|chapter)(?!\w))'
                        r'|(?<!\bpå )(?<!\bon )\bbooklet(?=\s+(?:med|om|on|about)(?!\w))')  # "på Booklet om …" is the site.


def names_online_practice(title,links=()):
    """True for a task named after a practice site, or after a link leading to one."""
    plain=' '.join(str(title or '').split()).casefold()
    return bool(_PRACTICE_NAME.search(_OWN_BOOKLET.sub(' ',plain))) or any(is_online_practice(link.get('url')) and ' '.join(str(link.get('title','')).split()).casefold()==plain for link in links)


PRACTICE_NOTICE='Øvelsen laves på hjemmesiden selv. Appen læser og besvarer den ikke.'
# In a note "booklet" is mostly the teacher's own booklet, so there only the site's address counts.
_PRACTICE_NOTED=re.compile(_PRACTICE_NAME.pattern.replace('booklet|',''))
_PRACTICE_ADDRESS=re.compile(r'(?i)\b(?:[\w-]+\.)*(?:'+'|'.join(re.escape(host) for host in _PRACTICE_HOSTS)+r')(?![\w-]|\.\w)')
# "Øvelserne ligger på en anden hjemmeside", "quizzen skal laves på siden": the same said about a site not on the list.
_DONE_ELSEWHERE=re.compile(r'(?i)\b(?:øvelse\w*|quiz\w*|træning\w*|onlineopgave\w*|opgave\w*)\b[^.;]{0,80}\b(?:ligger|laves|løses|udføres|findes|foregår|skal\s+laves)\b[^.;]{0,40}\b(?:på|i)\s+(?:en\s+(?:anden|ekstern)|et\s+(?:andet|eksternt)|den\s+eksterne|det\s+eksterne)\s+(?:\w+\s+)?(?:hjemmeside\w*|website\w*|websted\w*|side|site|platform\w*|læringsportal\w*|træningssite\w*)\b')
_NUMBERED=re.compile(r'(?i)\b(?:opgave|øvelse|exercise|task)\s+(\d+(?:\.\d+)*)')


# Something else the answer lacked, in a sentence of its own ("Filmen er ikke læst. …").
_OTHER_MATERIAL=re.compile(r'(?i)\b(?:film\w*|video\w*|udsendelse\w*|artikel\w*|artikler\w*|tekst|teksten|kapit\w+|bilag\w*|dokument\w*|billede\w*|figur\w*)\b[^.;]*\b(?:mangler|ikke|kræver)\b')


def practice_gap(note):
    """A note about an exercise the student does on another site (Min Læring, Quizlet): that is no gap in the answer.

    A note that also names another numbered task ("Opgave 1 om filmen …, og opgave 3 ligger i Min Læring") stays."""
    text=' '.join(str(note or '').split())
    about=lambda part:bool(_PRACTICE_NOTED.search(part) or _PRACTICE_ADDRESS.search(part) or _DONE_ELSEWHERE.search(part))
    if not about(text):return False
    parts=re.split(r'(?<=[.!?;])\s+|,\s+(?:og|men|and)\s+(?=(?:opgave|øvelse|exercise|task)\s+\d)',text,flags=re.I)
    elsewhere={n for part in parts if about(part) for n in _NUMBERED.findall(part)}
    return all(about(part) or set(_NUMBERED.findall(part))<=elsewhere and not _OTHER_MATERIAL.search(part) for part in parts)


def without_practice_gaps(result):
    """The answer without notes about exercises on other sites; finished when nothing else is missing."""
    missing=result.get('missing') or [];left=[m for m in missing if not practice_gap(m)]
    if len(left)==len(missing):return result
    return dict(result,missing=left,status='done' if not left and result.get('status')=='missing' else result.get('status'))


def without_online_practice(item):
    """The lesson as task finding should see it: no Quizlet, Duolingo, Min Læring and the like, neither as a link nor as a line naming one."""
    links=item.get('links') or []
    def named(part):
        return names_online_practice(part,links)
    def clean(line):
        # Only the part naming the site goes: "Læs s. 10-20 og lav Quizlet" keeps the reading.
        if not named(line):return line
        sentences=[' og '.join(clause for clause in re.split(r'\s+(?:og|and)\s+',sentence) if not named(clause)) for sentence in re.split(r'(?<=[.!?;])\s+(?=[A-ZÆØÅ])',line)]
        return ' '.join(sentence for sentence in sentences if sentence)
    changed={key:'\n'.join(clean(line) for line in str(item.get(key) or '').splitlines()) for key in ('note','homework_text','other_text') if item.get(key)}
    return dict(item,links=[link for link in links if not is_online_practice(link.get('url'))],**changed)


def external_assignment_sources(item):
    """Keep explicitly assigned online exercises separate, including login walls."""
    instruction=module_instruction_text(item)
    sentences=re.split(r'[.!?\n]+',instruction)
    action=re.compile(r'(?i)\b(?:lav\w*|løs\w*|besvar\w*|færdiggør\w*|do|answer|complete|finish)\b[^\n]{0,140}\b(?:lektie\w*|opgave\w*|øvelse\w*|homework|exercises?|tasks?|questions?)\b')
    result=[]
    for link in item.get('links',[]):
        url=link.get('url','');parsed=urlsplit(url);title=link.get('title','').strip()
        from lectio_core.media.video_recovery import public_media_key
        if (parsed.scheme!='https' or not parsed.hostname or parsed.hostname=='www.lectio.dk' or public_media_key(url)
                or is_book_url(url) or link.get('origin_materials') or link.get('generated_book_source') or not title):continue
        numbered=re.search(r'(?i)\b(?:opg(?:ave(?:r)?)?\.?|exercises?|tasks?|questions?)\s*\d',title)
        words=set(re.findall(r'[^\W\d_]{5,}',title.casefold()))-{'lektie','lektier','repetition','opgaver','exercises','questions','homework'}
        named=any(action.search(sentence) and any(re.search(r'(?<!\w)'+re.escape(word)+r'(?!\w)',sentence,re.I) for word in words) for sentence in sentences)
        # A numbered direct exercise label is itself the teacher's assignment.
        # Navigation/helper links inside a document never reach this branch.
        if not numbered and not named:continue
        text=link.get('text','').strip();error=link.get('error','')
        if not error and len(text)<120:error='Den tildelte onlineopgaves spørgsmål er ikke indlæst endnu. Åbn materialet og prøv Opdatér igen.'
        source=dict(title=title,text='' if error else without_media_credits(text),url=url,assignment_material_url=url,
                    images=[dict(i) for i in link.get('images',[]) if i.get('image_path')],
                    source_file='',source_kind='opgave',source_chapter='modul',source_text_only=True,
                    task_kind='online_assignment',instruction_fingerprint=hashlib.sha256((url+'\n'+text).encode()).hexdigest())
        if error:source['error']=error
        result.append(source)
    return result


_CREDIT=re.compile(r'(?i)^\s*(?:(?:foto|fotos|photo|photos|billede|billeder|ill\.?|illustration|grafik|tegning)\s*[:.]|©)')
_STOCK=re.compile(r'(?i)\b(?:istock(?:photo)?|shutterstock|colourbox|scanpix|ritzau|getty\s*images|adobe\s*stock|polfoto)\b')


def is_media_credit(line):
    """A line that only credits a photo ("Foto: iStockphoto.com/…"), not reading or task content."""
    line=str(line or '')
    return bool(line.strip() and len(line.split())<=14 and (_CREDIT.match(line) or _STOCK.search(line) and len(line.split())<=6))


def without_media_credits(text):
    """Drop lines that only credit a photo; they are not task content."""
    return '\n'.join(line for line in str(text or '').splitlines() if not is_media_credit(line))


def linked_source_work(item,taken=()):
    """Linked iBog sources ("KILDE 19: …") with their own work questions, when the teacher asks for source work.

    As with local books: a source link alone is reading. Named sources ("kilde 19") limit the work to those.
    """
    from lectio_core.tasks.source_assignments import is_source_work,source_assignment_references
    instruction='\n'.join(str(item.get(k) or '') for k in ('note','homework_text'))
    if not is_source_work(instruction):return []
    numbers=source_assignment_references(instruction);urls={s['url'] for s in taken};result=[]
    for link in item.get('links',[]):
        title=link.get('title','').split(' | ',1)[0].strip();text=link.get('text','').strip();number=re.match(r'(?i)^KILDE\s+0*(\d+(?:\.\d+)*)\s*:',title)
        if (not number or link['url'] in urls or link.get('error') or not is_book_url(link.get('url',''))
                or not re.search(r'(?im)^\s*arbejdsspørgsmål\s*:?',text) or numbers and number[1] not in numbers):continue
        result.append(dict(title=title,text=without_media_credits(text),url=link['url'],images=[dict(i) for i in link.get('images',[]) if i.get('image_path')],
                           source_file='',source_kind='opgave',source_chapter='kilde',source_text_only=True,task_kind='online_assignment',
                           instruction_fingerprint=hashlib.sha256((link['url']+text).encode()).hexdigest(),
                           notice='Læreren har bedt om kildearbejde; kildens egne arbejdsspørgsmål er medtaget.'))
    return result


# A book page that is one exercise by its own heading: "Opgave 27.6 …", "Case 12.1 …", "PBL-opgave 27.1: …".
_EXERCISE_PAGE=re.compile(r'(?i)^\s*(?:pbl[- ]?opgave|opgave|case)\s+\d+(?:\.\d+)+(?![\d.]\d)')
# What the page asks the student to do or hand in.
_PAGE_WORK=re.compile(r'(?im)\?\s*$|^\s*(?:\d+|[a-zæøå])[.)]\s+\S|\b(?:beregn|redegør|analys[eé]r|vurd[eé]r|diskut[eé]r|forklar|opstil|udarbejd\w*|undersøg|besvar|saml\s+(?:dine|jeres)|power\s*point|præsentation)\b')


def exercise_page_heading(link):
    """The exercise heading a linked book page opens with ('' for a chapter, a text or an overview)."""
    first=next((line.strip() for line in str(link.get('text') or '').splitlines() if line.strip()),'')
    return first if _EXERCISE_PAGE.match(first) and len(first)<=200 else ''


def linked_exercise_pages(item,taken=()):
    """A book exercise the teacher links by its address alone is the lesson's task.

    "Intro og opstart" over a bare link to "PBL-opgave 27.1: Produktion i bilbranchen" names no exercise number,
    so nothing matched it and the page was read as a text. The page's own heading says what it is.
    """
    from lectio_core.tasks.material_references import direct_module_material,link_label
    urls={s.get('url') for s in taken};result=[]
    for link in item.get('links',[]):
        url=link.get('url','');text=str(link.get('text') or '').strip()
        if (not is_book_url(url) or url in urls or link.get('error') or link.get('generated_book_source') or link.get('ibog_discovered_link')
                or link.get('matched_book_reference') or link.get('reference_role') or not direct_module_material(item,link)):continue
        heading=exercise_page_heading(link)
        if not heading or len(text)<200 or not _PAGE_WORK.search(text):continue
        title=link_label(link.get('title') or '')
        if not _EXERCISE_PAGE.match(title):title=heading
        source=dict(title=title,text=without_media_credits(text),url=url,images=[dict(i) for i in link.get('images',[]) if i.get('image_path')],
                    source_file='',source_kind='opgave',source_chapter='modul',source_text_only=True,task_kind='online_assignment',exercise_page=True,
                    book_id=link.get('book_id',''),book_title=link.get('book_title',''),
                    instruction_fingerprint=hashlib.sha256((url+text).encode()).hexdigest(),
                    notice='Læreren har linket direkte til opgaven i bogen.')
        if link.get('verified_excel_file'):source.update(verified_excel_file=link['verified_excel_file'],verified_excel_sheets=list(link.get('verified_excel_sheets') or []))
        result.append(source);urls.add(url)
    return result


# The maths books call the exercises inside a chapter "Øvelse 2.7.1 (H)", and those after it "Opgave 2.51 (H)".
_DRILL=re.compile(r'(?i)^\s*øvelse\s+\d+(?:\.\d+)+(?![\d.]\d)')


def linked_drill_heading(link):
    """The heading of the book's "Øvelse 2.7.1" a link of the teacher's leads straight to ('' for anything else).

    Straight to: the address names the exercise's own place on the page. The teacher's: in the lesson or in a file of
    the teacher's, not a cross-reference on one of the book's pages. The title names a drill behind a login."""
    url=str(link.get('url') or '')
    if (not is_book_url(url) or not urlsplit(url).fragment or link.get('matched_book_reference') or link.get('generated_book_source')
            or link.get('reference_role') not in (None,'','material') or any(is_book_url(o.get('url','')) for o in link.get('origin_materials') or [])):return ''
    heading=next((line.strip() for line in str(link.get('text') or link.get('title') or '').splitlines() if line.strip()),'')
    return heading if _DRILL.match(heading) and len(heading)<=200 else ''


def linked_drills(item,taken=()):
    """The book's drills the teacher links to are tasks, like "Opgave 2.51" beside them on the same slide.

    "Opgave 2.51" is found by its number; "Øvelse 2.7.1" matched no such number and was cut out of the reading as an
    exercise (reading_sources), so it was nowhere in the lesson."""
    from lectio_core.tasks.material_references import link_label
    urls={s.get('url') for s in taken};result=[]
    for link in item.get('links',[]):
        heading=linked_drill_heading(link);url=link.get('url','')
        if not heading or url in urls:continue
        text=str(link.get('text') or '').strip();error=link.get('error','');images=[dict(i) for i in link.get('images',[]) if i.get('image_path')]
        if not error and len(text)<80 and not images:error='iBog-øvelsens tekst er ikke læst helt. Opdatér modulet.'
        title=link_label(link.get('title') or '')
        source=dict(title=title if _DRILL.match(title) else heading,text='' if error else without_media_credits(text),url=url,images=images,
                    source_file='',source_kind='opgave',source_chapter='modul',source_text_only=True,task_kind='online_assignment',exercise_page=True,
                    book_id=link.get('book_id',''),book_title=link.get('book_title',''),
                    instruction_fingerprint=hashlib.sha256((url+text).encode()).hexdigest(),
                    notice='Læreren har linket direkte til øvelsen i bogen.')
        if error:source['error']=error
        result.append(source);urls.add(url)
    return result


def online_assignment_sources(item):
    instruction=module_instruction_text(item)
    # A numbered iBog match has already been resolved to the exercise's own
    # verified fragment. Keep that exact task, even when it has only one prompt
    # or uses a heading that differs from the generic exercise-group patterns.
    matched=[]
    for link in item.get('links',[]):
        reference=link.get('matched_book_reference','')
        if not reference.startswith('exercise ') or not is_book_url(link.get('url','')):continue
        number=reference.split(' ',1)[1];text=link.get('text','').strip();error=link.get('error','')
        # "Løs uligheden" with the inequality as a picture is a whole exercise; a few words without one are a cut-off page.
        pictured=any(i.get('image_path') for i in link.get('images',[]))
        # "Interaktiv opgave 28.8" is a small program on the book's page: it is found, but there is no text to answer from.
        if not error and not text and link.get('reference_role')=='interactive':error='Interaktiv opgave: Den laves direkte i iBogen og har ingen tekst, appen kan læse.'
        if not error and (len(text)<80 and not pictured or not re.search(r'(?im)^\s*(?:interaktiv\s+)?(?:opgave|case|exercise|task)\s+'+re.escape(number)+r'(?![\d.]\d)(?:[.)\s:–—-]|$)',text)):
            error='iBog-opgavens præcise tekst kunne ikke bekræftes. Opdatér modulet eller brug et præcist boglink.'
        # The exercise's own figures (fx its photo) belong in the task sheet; credits do not.
        from lectio_core.tasks.material_references import link_label
        source=dict(title=link_label(link['title']),text='' if error else without_media_credits(text),url=link['url'],images=[dict(i) for i in link.get('images',[]) if i.get('image_path')],source_file='',source_kind='opgave',source_chapter='modul',source_text_only=True,task_kind='online_assignment',book_id=link.get('book_id',''),book_title=link.get('book_title',''),matched_book_reference=reference,instruction_fingerprint=hashlib.sha256((link['url']+text).encode()).hexdigest(),notice='Lærerens opgavenummer er matchet med opgavens eget afsnit i iBog.')
        if link.get('verified_excel_file'):source.update(verified_excel_file=link['verified_excel_file'],verified_excel_sheets=list(link.get('verified_excel_sheets') or []))
        if error:source['error']=error
        matched.append(source)
    matched+=linked_source_work(item,matched)
    matched+=linked_exercise_pages(item,matched)
    drills=linked_drills(item,matched)  # Beside a chapter's own questions, not instead of them (matched, below).
    if not re.search(r'(?is)\b(?:lav|løs|besvar|gennemgå|do|answer|complete)\b[^.!?\n]{0,75}\b(?:opgave\w*|spørgsmål\w*|øvelse\w*|questions?|exercises?|tasks?)\b',instruction):return matched+drills
    links=[link for link in item.get('links',[]) if is_book_url(link.get('url','')) and not link.get('error')
           and not (matched and link.get('matched_book_reference','').startswith(('chapter ','theory ')))
           and isinstance(link.get('text'),str) and len(link['text'].strip())>=200]
    selected=matched+drills
    def page(url):
        # A Columbus link and the Plenum address it leads to are the same page.
        p=urlsplit(url);return canonical_book_host(p.hostname),parse_qs(p.query).get('id',[''])[0]
    for link in links:
        if link['url'] in {s['url'] for s in matched+drills}:continue
        text=link['text'].strip();url=link['url']
        # A separately linked anchored exercise is its own task, not a second
        # copy inside the parent page. The actual matching heading sets the end.
        if not urlsplit(url).fragment:
            for child in links:
                if child is link or not urlsplit(child['url']).fragment or page(child['url'])!=page(url):continue
                heading=next((line.strip() for line in child['text'].splitlines() if line.strip()),'')
                if len(heading)<10:continue
                positions=[m.start() for m in re.finditer(r'(?m)^'+re.escape(heading)+r'\s*$',text)]
                if len(positions)==1 and positions[0]>100:text=text[:positions[0]].rstrip()
        marker=re.search(r'(?im)^\s*(?:¡?VAMOS A TRABAJAR!?|arbejdsspørgsmål\s*:?|questions\s*:?|øvelse\s+\d+|\d+[.)]\s+Preguntas\s*:?)',text)
        if not marker:continue
        prompts=re.findall(r'(?m)^\s*(?:\d+[.)]\s+[^\n]+|[a-z][.)]\s+[^\n]*[?¿][^\n]*|Øvelse\s+\d+)',text[marker.start():])
        if len(prompts)<2:continue
        title=link.get('title','Bogopgaver').split(' | ',1)[0].strip()
        selected.append(dict(title=title,text=without_media_credits(text),url=url,images=[dict(i) for i in link.get('images',[]) if i.get('image_path')],source_file='',source_kind='opgave',source_chapter='modul',
                             source_text_only=True,task_kind='online_assignment',
                             instruction_fingerprint=hashlib.sha256(text.encode()).hexdigest(),
                             notice='Opgaverne er læst fra det bogafsnit, læreren har tildelt.'))
    return selected
