"""Subject-independent, local-first research for named works and lesson topics."""
import hashlib
import json
import re
import threading
import unicodedata
from pathlib import Path
from xml.etree import ElementTree as ET

from lectio_core.foundation.archives import checked_office_zip
from lectio_core.books.book_hosts import is_book_url
from lectio_core.foundation.storage import atomic_json


def normalized(value):
    text=unicodedata.normalize('NFKD',str(value or '').casefold())
    return ' '.join(re.sub(r'[^\w]+',' ',''.join(c for c in text if not unicodedata.combining(c))).split())


def original_index(text,position):
    """The index in text of the character normalized(text)[position] comes from. normalized() drops accents and
    makes each run of spaces, line breaks and punctuation one space, so its own index falls ever earlier in text."""
    produced=0;gap=True
    for index,character in enumerate(text):
        for c in unicodedata.normalize('NFKD',character.casefold()):
            if unicodedata.combining(c):continue
            word=c.isalnum() or c=='_'
            if word or not gap:
                if produced==position:return index
                produced+=1;gap=not word
    return len(text)


PRACTICAL=re.compile(r'(?i)\b(?:ingen (?:lektier|note|lektietekst)|intet (?:indhold|øvrigt indhold)|aflyst|lokaleskift|fravær|fremmøde|medbring\w*|(?:remember\s+to\s+)?bring\s+(?:your|the|a)\b|skrive(?:dag|dage|værksted)|reading day|writing day|no homework|class cancel\w*|(?:read|see) (?:my|our|the) message|write to (?:me|us|the teacher)|studiepraktik|praktisk information|hjemmearbejdsdag|teams|mødetid|oplader|computer|sygemeld\w*|vikar|ferie|fri i dag|god weekend|se (?:min|vores) besked|syg[te]?\s+barn|arbejde\s+selv|link(?:et)?\s+til\s+(?:terminsprøve\w*|prøve\w*|eksamen\w*)|høretelefoner|fremlæg\w*|linket\s+åbnes|prøven\s+(?:starter|begynder)|underviser|morgensamling|snak\s+om|karaktergivning|vi\s+spiller|lodtrækning|mål(?:et)?\s+(?:i|med)\s+timen|tidsplan\w*|tidspunkter\w*|pøj\s+pøj|(?:er\s+)?synlig\s+på|\w*quiz\w*|juleafslutning\w*|julehygge\w*|besøg\s+af|vejledning\s+(?:man|tirs|ons|tors|fre)dag|optage\s+video|ingen\s+forberedelse|opstart\s+på\s+(?:nyt|et\s+nyt)\s+\w*forløb)\b')
ASSIGNMENT=re.compile(r'(?i)\b(?:opg(?:ave[ rn]*)?\.?\s*\d+|case\s+\d+|besvar\w*|beregn\w*|lav(?:e|er)?|løs(?:e|er)?|skriv(?:e|er)?|analys[eé]r\w*|redegør\w*|diskut[eé]r\w*|undersøg\w*|sammenlign\w*|forklar\w*|nævn\w*|beskriv\w*|find\s+(?:\w+\s+){0,2}(?:i|ud|frem|eksempler)\b|noter\s+(?:mindst|ned|\d+|to|tre|fire|fem|stikord|dine|jeres)|arbejdsspørgsmål|questions?|assignment|answer|solve|calculate|analy[sz]e|explain|write)\b')
# School rules and exam information ("Eksamensreglement", "Regler for MG-dysten") are not a subject topic.
# A lesson plan line ("I klassen: Øvelser til kongruens", "Ude: Duolingo") says what happens in class, not a topic to summarise.
LESSON_PLAN=re.compile(r'(?i)^(?:program\s*:?\s*$|(?:i\s+klassen|i\s+timen|på\s+klassen|ude|hjemme|in\s+class|at\s+home|en\s+clase|en\s+casa)\s*:)')
# "Opgaver til kongruens" labels exercises (usually the linked page's), not a topic to summarise.
# Words that head a block of a lesson ("Opgave", "Præsentation", "Spørgsmål") without naming its subject.
GENERIC_HEADING=re.compile(r'(?i)(?:opgave(?:r|n|rne)?|øvelse(?:r|n|rne)?|spørgsmål(?:ene)?|præsentation(?:en)?|presentation|lektie(?:r|n|rne)?|fremlæggelse(?:r|n|rne)?|test(?:en|s)?|quiz|note|noter|info(?:rmation)?|plan(?:en)?|indhold|materiale(?:r|t)?|tasks?|exercises?|questions?|homework|assignment)[.!:]?')
EXERCISE_LABEL=re.compile(r'(?i)^(?:opgaver|øvelser|arbejdsspørgsmål|spørgsmål|exercises?|tasks?|ejercicios|actividades)\s+(?:til|om|i|på|med|to|on|about|for|de|sobre|para)\b')
SCHOOL_INFO=re.compile(r'(?i)^(?:info(?:rmation)?\s+om\s+)?(?:eksamens?(?:reglement\w*|regler|info(?:rmation)?|plan\w*|afvikling)|prøve(?:reglement\w*|regler)|reglement\w*|regler\s+(?:for|til|om)\b|studieordning\w*|ordensregler)')
CLASSROOM_ONLY=re.compile(r'(?i)^\s*(?:(?:læses|gennemgås|laves|arbejdes med)\s+(?:i timen|på klassen)|(?:double\s+)?(?:module|lesson)\s+continued|(?:fortsættelse|fortsætter)\s+(?:fra sidst|i næste modul)|klar\s+til\s+ekskursion|kildesæt|(?:opsummering|afrunding|evaluering)\s+(?:på|af)\s+(?:året|skoleåret|forløbet)|afslutning(?:\s+(?:på|af)\s+(?:året|skoleåret|forløbet))?|sidste\s+modul(?:\s+(?:inden|før)\s+(?:ferien|sommerferien|eksamen))?|rapportskrivning|problemformulering\s+og\s+proces{1,2}ark|info(?:rmation)?\s+om\s+historiefagdag|(?:SOP|SO6)[ -]eksempler|(?:opfølgning|feedback|gennemgang|tilbagemelding)\s+(?:på|af)\s+(?:(?:den|jeres|din)\s+)?(?:terminsprøve\w*|prøve\w*|eksamen\w*|aflevering\w*|opgave\w*)|skriftlig[t]? arbejde|sidste modul inden barsel|i løbet af modulet viser jeg nogle eksempler på SOP(?: med [\wØø]+)?)\s*[.!:]?\s*$')


# "Danica Pharma casen", "Casen om VoltBikes", "Case: Danica Pharma" name a case, not a topic for the web.
CASE_NAME=re.compile(r'(?i)^(?:casen?\s*(?:om\s+|:\s*|\s)(?P<a>.{2,60}?)|(?P<b>.{2,60}?)[\s-]+casen?)\s*[.!]?$')


def named_case(text):
    """The case a lesson names by name only; numbered cases ("Case 18.2") are book references."""
    from lectio_core.lessons.delivery_context import _MARKER
    for line in str(text or '').splitlines():
        # "Case: VoltBikes A/S (udfyld de tomme felter) - Udskrives" names the case VoltBikes A/S.
        line=re.sub(r'\([^)]*\)',' ',line)
        marker=_MARKER.search(line)
        if marker and not line[marker.end():].strip(' .!'):line=line[:marker.start()]
        match=CASE_NAME.match(' '.join(line.split()).strip(' •–-:'))
        if not match:continue
        name=(match['a'] or match['b']).strip(' "“”«»:–-')
        if re.match(r'\d',name) or re.search(r'[()\[\]]',name) or len(name.split())>6 or not re.search(r'[^\W\d_]{2}',name):continue
        return name
    return ''


SMALL_WORDS=set('i på af og en et den det de til fra om med for the a an of in on and y el la los las de del en'.split())


def significant_words(value):
    return [w for w in normalized(value).split() if len(w)>2 and w not in SMALL_WORDS]


def named_book_sources(name,sources):
    """Read book pages that are this work or case: their title, or the start of their text, holds every
    significant word of the teacher's name for it ("Livet på badeværelset" is "Livet i badeværelset")."""
    words=significant_words(name)
    def holds(value):
        have=set(normalized(value).split())
        return bool(words) and all(w in have for w in words)
    return [source for source in sources if not source.get('error') and len(str(source.get('text','')).strip())>=80
            and is_book_url(source.get('url','')) and (holds(source.get('title','')) or holds(str(source.get('text',''))[:400]))]


def book_search_name(item,subject):
    """What to look up in the subject's own books: a VØ case named alone, else the named work or topic."""
    case=named_case('\n'.join(str(item.get(k) or '') for k in ('note','homework_text','other_text'))) if subject=='Virksomhedsøkonomi' else ''
    if case:return case
    request=topic_request(item)
    name=request.get('work') or request['title'] if request else ''
    # Only heading words left ("Opgave", "Opgaver og test"): any book page with them in its title would fit.
    if name and not [w for w in significant_words(name) if not GENERIC_HEADING.fullmatch(w)]:return ''
    # The teacher already links the work itself ("Flugt | Filmcentralen"): another "Flugt" in a book is not it.
    if name and any(normalized(str(link.get('title','')).split('|',1)[0])==normalized(name) for link in item.get('links',[])
                    if not link.get('ibog_discovered_link')):return ''
    return name


def complete_named_material(request,sources):
    """A full, explicitly linked original is stronger than an unrelated corpus search."""
    if request.get('urls'):
        # The teacher's own "Link: …" beside each reading is that reading.
        return [source for source in sources if source.get('url') in request['urls'] and not source.get('error')
                and len(source.get('text','').strip())>=650]
    title=normalized(request.get('work') or request.get('title','').split('|',1)[0])
    if not title:return []
    # "Politiken_Lad hjertet tale_OG_nej lad hjernen tale.docx" is the attached text "Lad hjertet tale".
    files=[source for source in sources if not source.get('error') and len(source.get('text','').strip())>=650
           and re.search(r'(?i)\.(?:docx?|pdf|txt)$',source.get('title','')) and len(title.split())>=2
           and (' '+title+' ') in (' '+normalized(re.sub(r'[_]+',' ',source.get('title','')))+' ')]
    if files:return files
    # "Konfidensinterval for en andel p" is the linked book section "6.5 Konfidensinterval for en andel og hypotesetest".
    if len(significant_words(title))>=2:
        found=named_book_sources(title,sources)
        if found:return found
    # The title of a bare link is its address; then the page's own heading names the work.
    return [source for source in sources if not source.get('error')
            and len(source.get('text','').strip())>=650 and len(source.get('text','').split())>=80
            and (normalized(source.get('title','').split('|',1)[0])==title
                 or len(title.split())>=3 and re.match(r'https?://',source.get('title',''))
                 and (' '+title+' ') in (' '+normalized(source.get('text','')[:400])+' '))
            and not re.search(r'afkortet|kort uddrag|kun.*overskrift|log ind|køb adgang',source.get('notice',''),re.I)]


def work_title(value):
    return re.sub(r'(?i)\s*[-–—:]\s*(?:værklæsning|forløb|intro(?:duktion)?|introduction|reading|analyse)\s*$','',value).strip()


def person_name(value):
    value=re.sub(r'\s*\(?\d{4}\s*[-–—]\s*\d{4}\)?\s*$','',value).strip(' ,.:–-')
    words=value.split()
    stop=set('dear kære we vi our vores you today today lesson subject emne tema læs læser read reading begin begynder learn about the en et den det af by og and til fra novellen teksten værket forfatter forfatteren author'.split())
    if not 1<=len(words)<=6 or any(normalized(w) in stop or re.search(r'[^\w’\'.-]|\d',w) for w in words):return ''
    return value


def topic_request(item):
    """Use academic content, never a timetable/room title or a practical message."""
    from lectio_core.lessons.lesson_processing import processing_skip_reason
    if processing_skip_reason(item):return None
    if item.get('kind')=='opgave' or item.get('simulation') or item.get('referenced_tasks'):return None
    for key in ('note','homework_text','other_text'):
        for line in str(item.get(key) or '').splitlines():
            outside_quotes=re.sub(r'["“«][^"“”«»]*["”»]','',line)
            if not PRACTICAL.search(line) and (ASSIGNMENT.search(outside_quotes) or '?' in outside_quotes):return None
    # "• #Oscarssowhite (3 sider)\nLink: https://…": each reading is its title with the linked page.
    readings=[]
    for key in ('note','homework_text','other_text'):
        rows=[' '.join(line.split()).strip(' •–-') for line in str(item.get(key) or '').splitlines()]
        for title,following in zip(rows,rows[1:]):
            link=re.fullmatch(r'(?i)link\s*:\s*(https?://\S+)',following)
            if link and title and not re.match(r'(?i)https?://|link\s*:',title):
                readings.append((re.sub(r'(?i)\s*\(\s*\d+\s*(?:sider|side|pages?|s\.)\s*\)','',title).strip(),link[1]))
    if readings:
        title=' og '.join(name for name,_ in readings)
        return dict(title=title,author='',work=readings[0][0] if len(readings)==1 else '',terms=[w for w in normalized(title).split() if len(w)>2][:18],
                    query=title,urls=[url for _,url in readings])
    lines=[]
    # The teachers' initials from the title ("2I Ma • ankm kavp • 2.05"): a line of only those names nobody's topic.
    teachers={word.casefold() for part in str(item.get('title') or '').split('•')[1:-1] for word in part.split()}
    for key in ('note','homework_text','other_text'):
        roster=False
        for line in str(item.get(key) or '').splitlines():
            line=' '.join(line.split()).strip(' •–-')
            # The names under a group heading ("Nye grupper", "Gruppe 3") are students, not a topic.
            if re.fullmatch(r'(?i)(?:nye\s+)?grupper(?:ne)?[.!:]?|gruppe\s+\d+[.:]?',line):roster=True;continue
            if roster and line and len(line.split())<=7 and all(word[:1].isupper() for word in line.split()):continue
            roster=False
            if teachers and line and (all(word.casefold() in teachers for word in line.split()) or line.split()[0].casefold() in teachers):continue
            if re.fullmatch(r'[A-ZÆØÅ]{3,4}',line):continue  # a teacher's initials ("THMA") alone
            if not line or PRACTICAL.search(line) or SCHOOL_INFO.match(line) or LESSON_PLAN.match(line) or EXERCISE_LABEL.match(line) or CLASSROOM_ONLY.fullmatch(line) or re.fullmatch(r'(?i)evaluering\s+af\s+(?:forløb(?:et)?|modul(?:et)?|undervisning(?:en)?)(?:\s*\(Padlet\))?[.!]?',line) or re.match(r'(?i)^(?:oprydning\b|join\s+(?:(?:the|a)\s+)?(?:meeting|mødet|conversation)\b)',line):continue
            # A file reference alone still needs its actual material, not a generic web substitute.
            if re.search(r'https?://|@|\.(?:docx?|pptx?|xlsx?|pdf|png|jpe?g|gif|webp|heic)\b|\b(?:side|sider|kap\.?|kapitel|page|chapter)\s*\d|\b(?:den linkede|det linkede|vedhæfte\w*|vedlagte|the attached|this text)\b',line,re.I):continue
            if re.match(r'^\d+[.)]\s',line):continue
            # A label ("Lektie:", "I timen:", "Tidsplan (ca.):") or a timetable row ("10:50 - fraværstjek") is no topic.
            if re.fullmatch(r'[^\W\d][\w ().]{0,24}:',line) or re.match(r'^\d{1,2}[:.]\d{2}\b',line):continue
            if re.fullmatch(r'(?i)(?:gruppearbejde|projektarbejde|pbl|(?:nye\s+)?grupper(?:ne)?(?:\s+\S+){0,6}?)[.!:]?',line) and not re.search(r'(?i)\bemne\b',line):continue
            # So is a presentation plan ("Torsdag d. 5/2", "Gruppe 2 11.00").
            if re.match(r'(?i)^(?:(?:man|tirs|ons|tors|fre|lør|søn)dag\b(?:\s+(?:d\.\s*)?\d{1,2}[./]\d{1,2})?|gruppe\s+\d+\b)',line):continue
            # A greeting ("Hej alle", "Kære 2I") opens a message; it is no topic.
            if re.match(r'(?i)^(?:hej(?:sa)?|kære|dear|hi|hello|godmorgen|good morning)\b',line) and len(line.split())<=4:continue
            # So is a signature ("Kh Martin", "Mvh Gitte", "/Martin").
            if re.match(r'(?i)^(?:kh|mvh|vh|hilsen|venlig\s+hilsen|de\s+bedste\s+hilsner|best\s+regards|kind\s+regards)\b|^/\s*\w+$',line):continue
            line=re.sub(r'(?i)^(?:(?:vi )?(?:læser|læs|read)\b|(?:emne|tema|topic|værk|novelle|tekst)\s*:)\s*','',line).strip(' .')
            # "From Fury Road to Green Havens (6 sider)": the page count is no part of the title.
            line=re.sub(r'(?i)\s*\(\s*\d+\s*(?:sider|side|pages?|s\.)\s*\)','',line).strip()
            # "Videre med DK i krig" continues the topic DK i krig.
            line=re.sub(r'(?i)^(?:vi\s+)?(?:arbejder\s+|arbejde\s+)?(?:videre\s+med|fortsætter\s+med)\s+','',line).strip(' .')
            # "Karen Blixen fortsat" continues the topic Karen Blixen; the word is no part of its name.
            line=re.sub(r'(?i)\s*[-–(]?\s*\b(?:fortsat|forsat|fortsætter|fortsættelse|continued|cont\.)\s*\)?\s*[.!]?\s*$','',line).strip(' .–-')
            if not 3<=len(line)<=200 or not re.search(r'[^\W\d_]{3}',line):continue
            # A heading word alone ("Opgave" over the task in a Præsentation) names no topic: searched in the books,
            # every page with that word in its title fits, and an unrelated "Opgave: Etiske overvejelser" was read.
            if GENERIC_HEADING.fullmatch(line):continue
            # A line pointing at a test ("I kan også prøve denne lille test: …") is opened by the student, not a topic.
            from lectio_core.lessons.test_links import is_test_link
            if is_test_link('', '', line):continue
            if re.search(r'(?i)\b(?:jeg|du|jeres|vores|husk|mød|mødes|besked|pause|frokost|skema|login|adgangskode)\b',line):continue
            # "Slide 26-28 er nye ift. det tidligere uploadede powerpoint" is about files, not a topic.
            if re.search(r'(?i)\b(?:slides?|powerpoint\w*|ppt|upload\w*|uploade\w*)\b',line):continue
            lines.append(line)
    if not lines:return None
    # Quoted work names have priority over broad context headings.
    line=next((s for s in lines if re.search(r'["“”«»]',s)),lines[0])
    match=re.search(r'["“«]([^"“”«»]{2,100})["”»]',line)
    author='';work=''
    if match:
        work=work_title(match[1])
        before=line[:match.start()].strip(' :–-,')
        after=line[match.end():].strip(' :–-,')
        before=re.sub(r'(?i)^(?:novellen|teksten|digtet|romanen|the novel|the poem)\s*','',before).strip()
        author=person_name(re.sub(r'(?i)^(?:af|by)\s+','',before or after))
        if not author:
            name=re.search(r'(?i:forfatter(?:en)?|author|af|by)\s*[:,]?\s+([A-ZÆØÅÀ-ÖØ-Þ][\w’\'.-]*(?:\s+[A-ZÆØÅÀ-ÖØ-Þ][\w’\'.-]*){0,4})',line[:match.start()]+' '+line[match.end():])
            if name:author=person_name(name[1])
    elif re.search(r'(?i)\b(?:dear|kære|our|vores|we|vi|jeres)\b|\b[1-3]\.?[A-Z]\b',line):return None
    terms=[w for w in normalized(work or line).split() if len(w)>2 and w not in {'det','den','der','the','and','for','med','til','fra','som','om','af','og'}]
    if not terms:return None
    display=(author+' – '+work) if author and work else work or line
    return dict(title=display,author=author,work=work,terms=list(dict.fromkeys(terms))[:18],query=' '.join(filter(None,[author,work])) or line)


def group_topic(text,student_name):
    """The topic of the student's own group in a roster of "*" blocks, each with an "Emne: …" line.

    None when the text is no such roster; '' when it is one but the student is not uniquely in a group,
    so no other group's topic is summarised for the student.
    """
    text=str(text or '').replace('\r\n','\n').replace('\r','\n')
    # Groups are "*" blocks, or blank-line blocks headed "3 - Las drogas".
    blocks=[block for block in re.split(r'(?m)^\s*\*\s*$' if re.search(r'(?m)^\s*\*\s*$',text) else r'\n\s*\n',text) if block.strip()]
    rosters=[]
    for block in blocks:
        lines=[' '.join(line.split()) for line in block.splitlines() if line.strip()]
        header=re.fullmatch(r'\d+\s*(?:[-–.:)]\s*(.*))?',lines[0]) if lines else None
        topic=next((re.sub(r'(?i)^emne\s*:\s*','',line) for line in lines if re.match(r'(?i)^emne\s*:',line)),'') or (header[1] or '' if header else '')
        members=lines[1:] if header else lines
        rosters.append((topic.strip(),[line.casefold() for line in members if not re.match(r'(?i)^emne\s*:',line)]))
    if sum(1 for topic,_ in rosters if topic)<2:return None
    name=' '.join(str(student_name or '').split(',',1)[0].casefold().split())
    if not name:return ''
    first=name.split()[0]
    own=[topic for topic,members in rosters if name in members or first in members]
    return own[0] if len(own)==1 else ''


def summary_task(request):
    return dict(title='Resumé: '+request['title'],source_file='',source_kind='opgave',task_kind='resume',
                text='Lav et kildeunderbygget resumé af '+request['title']+'. Forklar hvad det er, relevante personer/forfatter og indhold, handling eller centrale begreber. Der er ikke tildelt spørgsmål; opfind ingen.')


def read_blocks(path):
    """Keep complete heading sections, so a work isn't lost inside a long chapter."""
    suffix=path.suffix.lower()
    if suffix=='.docx':
        with checked_office_zip(path) as z:root=ET.fromstring(z.read('word/document.xml'))
        ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        blocks=[];current=dict(title=path.stem,text='',url='')
        for node in root.findall('w:body/*',ns):
            text=''.join(node.itertext()) if node.tag.endswith('}t') else '\n'.join(''.join(t.text or '' for t in p.findall('.//w:t',ns)) for p in ([node] if node.tag.endswith('}p') else node.findall('.//w:p',ns)))
            style=node.find('w:pPr/w:pStyle',ns)
            heading=style is not None and re.match(r'(?i)(?:heading|overskrift|title|titel)\d*$',style.get('{'+ns['w']+'}val',''))
            if heading and text.strip():
                if current['text'].strip():blocks.append(current)
                current=dict(title=text.strip(),text='',url='')
            elif text.strip():current['text']+=text.strip()+'\n'
        if current['text'].strip():blocks.append(current)
        return blocks
    if suffix=='.pdf':
        from pypdf import PdfReader
        pages=list(PdfReader(path).pages)
        if len(pages)>600:raise ValueError('PDF har mere end 600 sider og kræver en afgrænset læsning.')
        texts=[p.extract_text() or '' for p in pages]
        from lectio_core.materials.pdf_chapters import chapter_blocks
        return [dict(title=path.stem,text='\n\n'.join('Side '+str(i)+'\n'+text for i,text in enumerate(texts,1)),url='')]+chapter_blocks(texts,path.stem)
    if suffix=='.pptx':
        with checked_office_zip(path) as z:
            names=sorted((n for n in z.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml',n)),key=lambda n:int(re.search(r'(\d+)\.xml$',n)[1]))
            return [dict(title=path.stem+' · slide '+str(i),text='\n'.join(ET.fromstring(z.read(n)).itertext()),url='') for i,n in enumerate(names,1)]
    from lectio_core.materials.file_kind import plain_file_text
    return [dict(title=path.stem,text='\n'.join(plain_file_text(path.read_bytes()).splitlines()),url='')]


class LocalTopicSearch:
    """Content cache is invalidated by file identity/mtime/ctime; no startup scan."""
    def __init__(self,directory,reader=read_blocks):
        self.directory=Path(directory);self.reader=reader;self.lock=threading.RLock()

    def blocks(self,path):
        s=path.stat();stamp=[s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
        if path.suffix.lower()=='.pdf':stamp.append('printed-contents-v1')
        cache=self.directory/(hashlib.sha256(str(path).encode()).hexdigest()+'.json')
        with self.lock:
            # Derived from the file: kept without a backup or a forced disk write, and one that cannot be read is
            # made again from the file (load_json would raise and keep a damaged copy on every search).
            try:old=json.loads(cache.read_text(encoding='utf-8'))
            except (OSError,ValueError):old=None
            if isinstance(old,dict) and old.get('stamp')==stamp and isinstance(old.get('blocks'),list):return old['blocks']
            blocks=self.reader(path)
            after=path.stat()
            if [after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns]!=stamp[:5]:raise ValueError('Filen blev ændret under læsning.')
            atomic_json(cache,dict(stamp=stamp,blocks=blocks),backup=False,durable=False)
            return blocks

    def search(self,request,roots):
        sources=[];errors=[];seen=set();count=0
        author=normalized(request['author']);work=normalized(request['work']);terms=request['terms']
        for folder in dict.fromkeys(Path(r).resolve() for r in roots if r):
            if not folder.is_dir():continue
            for path in sorted(folder.rglob('*')):
                try:
                    if path.is_symlink() or not path.is_file() or path.suffix.lower() not in ('.docx','.pdf','.txt','.md','.pptx'):continue
                    parts=path.relative_to(folder).parts
                    if any(p.startswith('.') or p in ('Versioner','Papirkurv','Sikkerhedskopier','Besvarelser','Svar','Kladder','Opgaver') for p in parts) or path.name.startswith(('~$','Resumé')):continue
                    if not path.resolve().is_relative_to(folder):continue
                    s=path.stat();key=(s.st_dev,s.st_ino)
                    if key in seen:continue
                    seen.add(key);count+=1
                    limit=150_000_000 if path.suffix.lower() in ('.docx','.pptx') else 100_000_000 if path.suffix.lower()=='.pdf' else 35_000_000
                    if s.st_size>limit:errors.append(path.name+': for stor til tekstsøgning');continue
                    for block in self.blocks(path):
                        title=block['title'];text=block['text'];heading=normalized(title+' '+path.stem);body=normalized(text)
                        combined=heading+' '+body
                        exact=bool(work and re.search(r'(?<!\w)'+re.escape(work)+r'(?!\w)',combined) and (not author or author in combined))
                        author_heading=normalized(re.sub(r'\(?\d{4}\s*[-–—]\s*\d{4}\)?','',title))==author if author else False
                        biography=[line for line in text.splitlines() if author and author in normalized(line) and
                            (re.search(r'\d{4}\s*[-–—]\s*\d{4}',line) or re.search(r'\b(?:forfatter\w*|digter\w*|født|debut\w*|novelist|writer|born)\b',line,re.I))]
                        background=bool(author and not exact and (author_heading or biography))
                        if work and not exact and not background:continue
                        if not work and not all(re.search(r'(?<!\w)'+re.escape(t)+r'(?!\w)',combined) for t in terms):continue
                        if background and not author_heading:
                            text='\n\n'.join(biography)[:6000];title='Forfatterbaggrund: '+request['author']+' · '+title
                        strong=bool((work in heading and (not author or author in heading)) if work else all(t in heading.split() for t in terms))
                        if block.get('section_title'):
                            chapter=normalized(block['section_title'])
                            strong=strong and (work in chapter if work else all(t in chapter.split() for t in terms))
                        # A passing mention is supporting context, never proof that the work was read.
                        sufficient=strong and not background and len(text.strip())>=650
                        score=100*strong+30*exact+min(len(text),3000)/1000
                        allowance=45000 if strong else 18000;included=text[:allowance];excerpt=len(text)>allowance
                        if not strong and len(text)>allowance:
                            target=work or terms[0];position=normalized(text).find(target)
                            if position>=0:position=original_index(text,position)
                            start=max(0,position-1500);included=text[start:start+allowance]
                        sources.append(dict(title=title,text=included,source_file=str(path),url=block.get('url',''),source_kind='tekst',
                            notice=('Lokalt dokument · '+('forfatterbaggrund, ikke selve værket' if background else 'matchende afsnit' if strong else 'omtale; ikke selve værket'))+(' · uddrag, afsnittet er afkortet' if excerpt else ' · hele afsnittet er læst'),
                            local_sufficient=sufficient and not excerpt,background=background,score=score))
                except (OSError,ValueError,KeyError,ET.ParseError) as exc:errors.append(path.name+': '+type(exc).__name__)
                except Exception as exc:errors.append(path.name+': '+type(exc).__name__)
        unique=[];seen_text=set();backgrounds=[]
        for source in sorted(sources,key=lambda x:x['score'],reverse=True):
            key=hashlib.sha256(normalized(source['text']).encode()).hexdigest()
            if key in seen_text:continue
            seen_text.add(key);source.pop('score')
            if source.pop('background'):backgrounds.append(source)
            else:unique.append(source)
        unique=unique[:4]+backgrounds[:2] if backgrounds else unique[:6]
        sufficient=any(s['local_sufficient'] for s in unique)
        return dict(sources=unique,searched_files=count,errors=errors,coverage='matching_section' if sufficient else 'mentions_only' if unique else 'none',
                    web_fallback=not sufficient,request=request)


RESEARCH_INSTRUCTIONS='''EMNERESUMÉ (gælder alle fag):
Når topic_research er med, er modulets navngivne værk, person eller emne i sig selv
en bestilling på et resumé, også uden lærerformulerede spørgsmål. Returnér ikke skipped.
Søgningen i elevens lokale fagmapper og bøger er allerede udført FØR dette kald.
Brug de matchende lokale afsnit først. De øvrige opgaver, som eventuelt optræder i
en bog, er reference og må ikke besvares. Opfind ingen læreropgave eller spørgsmål.
Skriv: Hvad er det?; Forfatter/person eller faglig baggrund hvis relevant; Resumé af
handling/indhold; Centrale temaer eller begreber med forklaring. Tilpas til faget:
et historisk emne har forløb, årsager og følger; en teori har begreber og eksempler.
Skeln mellem primær tekst og en omtale: en biografi eller kort omtale er ikke et læst værk.
Brug kun nettet hvis topic_research.web_fallback er true. Søg da efter offentlige
faglige ord fra topic_research.request.query, åbn de relevante sider, prioriter
forlag, biblioteker, leksika, universiteter, museer og andre faglige udgivere.
Undlad elevopgaver og færdige analysebesvarelser som kilder. Send ingen private
modultekster, filnavne, elevnavne eller lokale stier som søgeord. Gengiv ikke hele værker.
Gem faktisk læste sider i web_sources; skriv et resumé med egne ord. Angiv tydeligt
i resuméet når selve værket ikke er læst og indholdet bygger på sekundære kilder.
Findes der hverken brugbar lokal dokumentation eller læsbare webkilder, returnér
missing med begrundelsen kun i feltet missing og en tom answer, frem for et gættet resumé.
Dæk kun underbyggede dele. Mangler kun enkelte baggrundsoplysninger, så udelad dem uden at
nævne det, og returnér done. Emneresuméet følger denne opbygning,
frem for fagets opsætning for beregningsopgaver eller besvarelse af spørgsmål.
'''
