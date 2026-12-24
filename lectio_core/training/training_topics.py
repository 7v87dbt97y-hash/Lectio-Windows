"""Træning → Nu i faget: the forløb a class has now, read from the study plan in Lectio, made into something to train.

Lectio's study plan (Studieplan, a table per team) lists each team's forløb with its period. The app takes the one
going on today in a subject, reads its own page (the teacher's description, the goals and each lesson with what it
held) and gathers what the class has had in it so far: the teacher's notes and the files and book pages of those
lessons, as the app already read them for the schedule, and pages the subject's iBøger find for the forløb's name when
the lessons hold too few. A book page's own tasks ("Opgave 3: …") are listed when their wording is on the page.

Nothing here asks the AI. read_topic is given the ways to read (the main file's Lectio pages and iBog reader), and
TrainingTopics keeps the result on this Mac and reads again when it is a day old or the student asks. A training
session about a forløb carries its address, and the forløb's record goes with every turn (TrainingStore.work).

The course page links a lesson as aktivitetforside2.aspx?id=…, while the saved lesson is …?absid=… with another
number: the two are matched on subject and date, never on the address.
"""
import asyncio
import copy
import hashlib
import json
import re
import threading
import time
from datetime import date, datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit, urlunsplit

from lectio_core.books.book_hosts import is_book_url
from lectio_core.foundation.storage import atomic_json, load_json
from lectio_core.books.wide_search import content_words, same_word

PLAN_COLUMNS=['Forløb og opgaver','Periode']
# Read again on the Training page when the last read is from another day or older than this.
STALE_SECONDS=3*3600
RETRY_SECONDS=600
MAX_LESSONS=40
MAX_SOURCES=12
MAX_SOURCE_CHARS=15000
MAX_TASKS=40
MAX_TASK_CHARS=1500
MAX_KEPT_COURSES=12
MAX_OTHERS=6
# Book pages read from iBog in one refresh (a page can take a minute; the app reads a few at a time), and how many
# pages under a found chapter are taken.
MAX_BOOK_READS=8
MAX_CHAPTER_PAGES=6
MIN_LESSON_PAGES=2
# A page the search found that holds less than this is a cover or a menu, not something to train on.
MIN_SEARCH_CHARS=500
KINDS={'book':'Bogens opgaver','task':'Én opgave fra bogen','own':'Nye øvelser','quiz':'Quiz','vocab':'Ordforråd'}
# Background roles of a lesson's link (its hand-in, an earlier hand-in, a link marked "ikke lektie"): never material.
_BACKGROUND_ROLES={'handin','earlier_work','not_homework'}
_MONTHS=('jan.','feb.','mar.','apr.','maj','jun.','jul.','aug.','sep.','okt.','nov.','dec.')
_PERIOD=re.compile(r'(\d{1,2})/(\d{1,2})-(\d{2}(?:\d{2})?)\b')
_TASK=re.compile(r'^(?:Interaktiv\s+)?(?:Opgave|Øvelse|Actividad|Ejercicio|Tarea|Aufgabe|Übung|Exercise|Task|Activité|Exercice)\s+\d{1,3}[a-zæøå]?(?:\.\d{1,3})*(?=$|[\s:.–—-])',re.I)
_STEP=re.compile(r'^(?:Nivel|Niveau|Level|Stufe|Trin|Del|Step|Parte|Teil)\s*\d',re.I)
# The page's own list of its headings at the top ("Sidens indhold", … "Vis alle (8)"): names of tasks, not tasks.
_PAGE_CONTENTS=re.compile(r'^(?:sidens indhold|indhold på siden|på denne side)$',re.I)
_SHOW_ALL=re.compile(r'^vis alle\s*\(\d+\)$',re.I)
# The buttons of the book's own answer boxes and quizzes, read as lines of the page.
_WIDGET=re.compile(r'^(?:start (?:forfra|quiz|opgaven)|gem|gemt|nulstil|tjek svar|vis svar|download \(pdf\)|kladden er .{0,60}|pulsa aquí para imprimir la tarea\.?|print opgaven)$',re.I)
# A picture's credit under it ("Foto: Navn/Shutterstock.com", "Navn, CC BY-SA 4.0, via Wikimedia Commons"): neither a part
# of the page nor words of a task. A "Kilde:" line stays: it can say that the task needs a video or a table.
_CREDIT=re.compile(r'^(?:fotos?|photo|billede|illustration|tegning|foto\s*og\s*tekst|imagen)\s*:|shutterstock|wikimedia|getty\s*images|colourbox|ritzau|scanpix|polfoto|unsplash|\bCC[\s-]?BY\b|\bpublic domain\b|©',re.I)
# A group heading: "Gruppe 2", "Gruppe 2: Anne og Bo" (the line goes), or a heading alone ("GROUPS:", "Grupper").
_GROUP=re.compile(r'^\W*(?:(?:gruppe|group|grupo|gruppo|team)\s*\d{1,2}\b|(?:grupper|gruppe|groups?|grupos?|gruppi|team|hold)\s*\d{0,2}\s*:?\s*$)',re.I)
# One person's name: capitalised words, perhaps with a small word inside ("Ana de la Cruz", "Jan van Dijk").
_NAME_WORD=r"[A-ZÆØÅÄÖÜÉÁÍÓÚÑ][^\W\d_]*(?:[-'’][^\W\d_]+)*"
_PERSON=re.compile(r'^'+_NAME_WORD+r'(?:(?:\s+(?:de|da|del|della|di|van|von|der|den|la|le|af|el|bin|ibn))*\s+'+_NAME_WORD+r'){0,5}$')
_BULLET=re.compile(r'^(?:[-•*–·▪◦]|\d{1,2}[.)])\s*')
_URL=re.compile(r'https?://[^\s<>"\'()]+')


def _line(value,limit=400):return ' '.join(str(value or '').split())[:limit]


def plan_period(text):
    """(start, end) as ISO dates from Lectio's "ma 9/11-26 - ma 7/12-26", or None for a row without a period."""
    found=_PERIOD.findall(str(text or ''))
    if len(found)<2:return None
    days=[]
    for day,month,year in found[:2]:
        try:days.append(date(int(year)+(2000 if len(year)==2 else 0),int(month),int(day)).isoformat())
        except ValueError:return None
    return tuple(days) if days[0]<=days[1] else None


def team_subject(team,labels):
    """The subject of a team in the plan ("3CIJ SP" is Spansk): its last word, as the app's subject codes have it."""
    words=str(team or '').split()
    return labels.get(words[-1].upper(),'') if words else ''


def course_key(url):
    """A forløb by its phaseid: the plan and a lesson link the same forløb with different prevurl parts."""
    query=parse_qs(urlsplit(str(url or '')).query)
    phase=(query.get('phaseid') or [''])[0]
    return 'phase-'+phase if phase.isdigit() else 'url-'+hashlib.sha256(str(url or '').encode()).hexdigest()[:20]


def plan_courses(plan,labels):
    """Every forløb in the plan with a period: subject, team, title, address, start and end. Rows without a period
    are hand-ins; a table with other columns is not the plan's table view and is not read."""
    courses=[]
    for section in (plan or {}).get('sections') or []:
        if not isinstance(section,dict):continue
        team=_line(section.get('title'),80);subject=team_subject(team,labels)
        for table in section.get('tables') or []:
            if not isinstance(table,dict) or table.get('columns')!=PLAN_COLUMNS:continue
            for row in table.get('rows') or []:
                cells=row.get('cells') if isinstance(row,dict) else None
                if not isinstance(cells,list) or len(cells)<2:continue
                period=plan_period(cells[1].get('text'))
                link=next((link for link in cells[0].get('links') or [] if isinstance(link,dict) and '/studieplan/forloeb_vis.aspx' in str(link.get('url','')).lower()),None)
                title=_line(cells[0].get('text'),200)
                if period and link and title:courses.append(dict(subject=subject,team=team,title=title,url=str(link['url']),start=period[0],end=period[1]))
    return courses


def current_course(courses,today):
    """The forløb going on today; of two at once the one begun last (a short forløb inside a long one). With none
    going on, the one that ended last. A forløb that has not begun yet is never the current one."""
    now=[course for course in courses if course['start']<=today<=course['end']]
    if now:return max(now,key=lambda course:(course['start'],course['end']))
    past=[course for course in courses if course['start']<=today]
    return max(past,key=lambda course:(course['end'],course['start'])) if past else None


def other_courses(courses,chosen,today):
    """The subject's other forløb this school year that have begun, newest first: the student may train one again."""
    key=course_key((chosen or {}).get('url'))
    rows=[course for course in courses if course['start']<=today and course_key(course['url'])!=key]
    rows.sort(key=lambda course:(course['start'],course['end']),reverse=True)
    return [{name:course[name] for name in ('title','url','start','end')} for course in rows[:MAX_OTHERS]]


def _people(line):
    """A line that is only names ("• Anne Berg", "Anne, Bo og Carl"), as under a group heading."""
    parts=[part.strip() for part in re.split(r'\s*(?:,|;|&|/|\bog\b|\band\b|\by\b|\bund\b|\bet\b)\s*',_BULLET.sub('',line.strip()).rstrip('.')) if part.strip()]
    return bool(parts) and all(_PERSON.match(part) for part in parts)


def without_people(text):
    """A teacher's text without its group lists: "Gruppe 2" or "GROUPS:" and the names under it never go to the AI
    or the page. A blank line inside a list keeps it going; the first line that is not names ends it."""
    kept=[];group=False
    for line in str(text or '').splitlines():
        bare=line.strip()
        if _GROUP.match(bare):group=True;continue
        if group and (not bare or _people(bare)):
            if not bare:kept.append(line)
            continue
        group=False;kept.append(line)
    return re.sub(r'\n{3,}','\n\n','\n'.join(kept)).strip()


def _paragraphs(text):return [part.strip() for part in re.split(r'\n\s*\n',str(text or '')) if part.strip()]


def _about(description):
    """What the forløb is about: the paragraph under "Om forløbet", else the first real paragraph."""
    lines=[line.strip() for line in str(description or '').splitlines()]
    for index,line in enumerate(lines):
        if re.fullmatch(r'(?i)om\s+forløbet:?',line):
            rest=[]
            for following in lines[index+1:]:
                if not following:
                    if rest:break
                    continue
                rest.append(following)
            if rest:return _line(' '.join(rest),700)
    for part in _paragraphs(description):
        # A heading alone ("EKSAMENSEMNE") is not what the forløb is about.
        if len(part)>40 and not part.isupper():return _line(part,700)
    return ''


def _goals(description):
    """The goals of the forløb: the points under "Faglige mål" (or Mål, Læringsmål)."""
    goals=[];inside=False
    for raw in str(description or '').splitlines():
        line=raw.strip()
        if re.fullmatch(r'(?i)(?:faglige\s+mål|læringsmål|mål(?:\s+for\s+forløbet)?):?',line):inside=True;continue
        if not inside:continue
        if not line:
            if goals:break
            continue
        point=re.sub(r'^[-•*–]\s*','',line)
        if point==line and goals and not re.match(r'^[-•*–]',raw.strip()):break
        if point:goals.append(_line(point,240))
        if len(goals)>=8:break
    return goals


def course_details(course,today):
    """The forløb's own page made small: what it is about, its goals, whether it is an exam topic, and each lesson up
    to today with the teacher's note and the names of what it held (files and links)."""
    if not isinstance(course,dict):return dict(about='',goals=[],exam_topic=False,description='',lessons=[],links=[])
    description=without_people(course.get('description'))
    lessons=[];links=[]
    for lesson in course.get('lessons') or []:
        if not isinstance(lesson,dict):continue
        day=str(lesson.get('date') or '')[:10]
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',day) or day>today:continue
        materials=[];texts=[]
        for group in lesson.get('groups') or []:
            for item in (group or {}).get('items') or []:
                if not isinstance(item,dict):continue
                labels=[]
                for link in [*(item.get('links') or []),*(item.get('external') or [])]:
                    if not isinstance(link,dict) or not link.get('url'):continue
                    label=_line(link.get('label'),200);labels.append(label)
                    if label and label not in materials:materials.append(label)
                    links.append(dict(title=label,url=str(link['url']),date=day,book=is_book_url(link['url'])))
                # The item's own words ("Lektier: Afsnit"); a title that only repeats its file's name is left out.
                title=_line(item.get('title'),200);text=without_people(item.get('text'))
                if title and not any(label and label in title for label in labels):texts.append(title)
                if text:texts.append(text)
        note=without_people('\n'.join(filter(None,[str(lesson.get('note') or '').strip(),*texts])))
        lessons.append(dict(date=day,time=_line(lesson.get('time'),20),note=note[:1500],materials=materials[:12]))
    lessons.sort(key=lambda lesson:(lesson['date'],lesson['time']))
    for url in _URL.findall(description):
        url=url.rstrip('.,;:!?')
        if is_book_url(url):links.append(dict(title='',url=url,date='',book=True,named=True))
    return dict(about=_about(description),goals=_goals(description),exam_topic=bool(re.search(r'(?i)\beksamens?emne\b',description)),
                description=description[:6000],lessons=lessons[-MAX_LESSONS:],links=links)


def page_key(url):
    """A book page or file without its #anchor: "?id=172#c535" is a short piece of "?id=172"."""
    parts=urlsplit(str(url or ''))
    return urlunsplit((parts.scheme,(parts.hostname or '').lower(),parts.path,parts.query,''))


def _same_title(one,other):
    words=content_words(one)
    return bool(words) and words==content_words(other)


def front_page(hit):
    """A search hit that is a book's own front page: its title is the book's title. The words found the right book,
    but its cover holds nothing to train on."""
    return isinstance(hit,dict) and _same_title(hit.get('title'),hit.get('book_title'))


def book_chapters(term,hits,books,limit=3):
    """The search's hits with a book's front page replaced by that book's own chapters whose titles share a word with
    the forløb's title, most shared words first. A front page with no such chapter is left out."""
    words=content_words(term);found=[];seen=set()
    def add(row):
        key=page_key(row.get('url'))
        if key and key not in seen:seen.add(key);found.append(row)
    for hit in hits or []:
        if not isinstance(hit,dict):continue
        if not front_page(hit):add(hit);continue
        book=next((book for book in books or [] if isinstance(book,dict) and _same_title(book.get('title'),hit.get('book_title'))),None)
        scored=[]
        for entry in (book or {}).get('entries') or []:
            title=str(entry.get('title') or '');shared=sum(any(same_word(word,other) for other in content_words(title)) for word in words)
            if shared and entry.get('url'):scored.append((-shared,len(title),title,entry['url']))
        for _,_,title,url in sorted(scored)[:limit]:add(dict(title=title,url=url,book_title=book.get('title',''),book_id=book.get('id',''),chapter=True))
    return found


async def with_chapter_pages(hits,children,limit=MAX_CHAPTER_PAGES):
    """Each chapter that took a book cover's place (book_chapters) followed by the pages under it, in the book's order:
    a chapter's own page is often only its introduction. children(hit) gives [{title, url}]."""
    found=[];seen=set()
    for hit in hits or []:
        if not isinstance(hit,dict):continue
        rows=[hit]
        if hit.get('chapter'):
            rows+=[dict(title=_line(page.get('title'),200),url=page['url'],book_title=hit.get('book_title',''),book_id=hit.get('book_id',''),parent=_line(hit.get('title'),200))
                   for page in (await children(hit) or [])[:limit] if isinstance(page,dict) and page.get('url')]
        for row in rows:
            key=page_key(row.get('url'))
            if key and key not in seen:seen.add(key);found.append(row)
    return found


def _links(payload):
    links=payload.get('links') or []
    if isinstance(links,str):
        try:links=json.loads(links)
        except ValueError:links=[]
    return [link for link in links if isinstance(link,dict)] if isinstance(links,list) else []


def lesson_sources(payloads,subject_of,subject,dates):
    """The book pages and files of the forløb's lessons as the app already read them. A page linked twice is kept once
    with its longest text (the anchored copy of a page is only a piece of it); book pages first, in the class's order."""
    found={}
    for payload in payloads or []:
        if not isinstance(payload,dict) or subject_of(payload)!=subject:continue
        day=str(payload.get('module_date') or payload.get('date') or '')[:10]
        if day not in dates:continue
        for link in _links(payload):
            if link.get('generated_book_source') or str(link.get('role') or link.get('reference_role') or '') in _BACKGROUND_ROLES:continue
            url=str(link.get('url') or '');text=str(link.get('text') or '').strip()
            if not url or not text:continue
            key=page_key(url);book=is_book_url(url)
            title=_line(link.get('title') or link.get('page_title') or 'Materiale',200)
            if book:title=_line(title.split(' | ')[0],200)
            row=dict(title=title,url=key if book else url,text=without_people(text)[:MAX_SOURCE_CHARS*2],kind='book' if book else 'file',origin='lesson',
                     date=day,book=_line(link.get('book_title') or (str(link.get('title') or '').split(' | ',1)[1] if book and ' | ' in str(link.get('title') or '') else ''),160))
            old=found.get(key)
            if old is None or len(row['text'])>len(old['text']):
                if old:row['date']=min(old['date'],day)
                found[key]=row
            elif day<old['date']:old['date']=day
    rows=list(found.values())
    rows.sort(key=lambda row:(row['kind']!='book',row['date'],row['title']))
    return rows


def _is_part(lines,index):
    """A heading that opens a new part of a page: a short line followed by a long paragraph (a text's or a video's
    title). A level or step inside a task ("Nivel 3", "Trin 2") is never one, whatever follows it."""
    line=lines[index]
    if not line or len(line)>80 or line[-1] in '.:;,?!' or line[0] in '-•*–·▪◦' or _TASK.match(line) or _STEP.match(line) or _CREDIT.search(line):return False
    following=next((value for value in lines[index+1:] if value),'')
    return len(following)>=160


def book_tasks(source):
    """A book page's own tasks whose wording is on the page: label ("Opgave 3: Efter læsning"), the part of the
    page it belongs to and its text. A heading with nothing under it (an interactive or video task) is no task to
    give here: the page is linked instead."""
    lines=[line.strip() for line in str(source.get('text') or '').splitlines()]
    tasks=[];part='';current=None
    def close():
        if current is None:return
        body=re.sub(r'\n{3,}','\n\n','\n'.join(current['body'])).strip()
        if len(re.sub(r'\s+',' ',body))>=40:
            tasks.append(dict(id=hashlib.sha256((source.get('url','')+'\n'+current['part']+'\n'+current['label']).encode()).hexdigest()[:12],
                label=current['label'],part=current['part'],text=body[:MAX_TASK_CHARS],source=source.get('url',''),source_title=source.get('title','')))
    contents=False
    for index,line in enumerate(lines):
        if _PAGE_CONTENTS.match(line):contents=True;continue
        if contents:
            if not line or _SHOW_ALL.match(line):contents=False
            continue
        if _WIDGET.match(line) or _SHOW_ALL.match(line):continue
        if _TASK.match(line):
            close();current=dict(label=_line(line,140),part=part,body=[]);continue
        if _is_part(lines,index):
            close();current=None;part=_line(line,120);continue
        if current is not None and not (len(line)<=160 and _CREDIT.search(line)):current['body'].append(line)
    close()
    seen=set();unique=[]
    for task in tasks:
        key=(task['label'].casefold(),task['text'][:200])
        if key in seen:continue
        seen.add(key);unique.append(task)
    return unique


def period_text(start,end):
    """"9. nov. – 7. dec. 2026"; the year once when both are in it."""
    try:first,last=date.fromisoformat(start),date.fromisoformat(end)
    except (TypeError,ValueError):return ''
    day=lambda value:str(value.day)+'. '+_MONTHS[value.month-1]
    return day(first)+(' '+str(first.year) if first.year!=last.year else '')+' – '+day(last)+' '+str(last.year)


async def read_topic(subject,*,load,lessons,subject_of,labels,read_page=None,search=None,url='',today=None):
    """The record of the subject's current forløb (or the one at url), read now. load(body) reads a Lectio page as
    the app's Lectio features do (the plan first: only then is a forløb's page an allowed address); lessons() gives
    the saved lessons; read_page(link) gives a book page's text (or raises); search(title) gives pages the subject's
    books find for the words. Without read_page and search only what the app has already read is used."""
    today=today or date.today().isoformat()
    plan=await load({'feature':'studyplan'})
    courses=[course for course in plan_courses(plan,labels) if course['subject']==subject]
    chosen=next((course for course in courses if course_key(course['url'])==course_key(url)),None) if url else current_course(courses,today)
    notice='Studieplanen er den sidst hentede, fordi Lectio ikke kunne nås.' if plan.get('stale') else ''
    if url and chosen is None:raise ValueError('Forløbet findes ikke længere i studieplanen.')
    if chosen is None:
        return dict(record=None,others=other_courses(courses,None,today),notice=notice,
                    message='Studieplanen har ikke noget forløb i '+subject+' endnu.' if courses else 'Studieplanen har ingen forløb i '+subject+'.')
    page={}
    try:page=await load({'feature':'studyplan','url':chosen['url']})
    except Exception as exc:notice=(notice+' Forløbets egen side kunne ikke læses: '+_line(exc,200)).strip()
    details=course_details(page.get('course') if isinstance(page,dict) else None,today)
    if isinstance(page,dict) and page and not isinstance(page.get('course'),dict):
        notice=(notice+' Forløbets side er gemt i en ældre form; timerne vises, når den er læst igen.').strip()
    # The lessons the class has had: the forløb's own list, else every day of the period up to today.
    dates={lesson['date'] for lesson in details['lessons']}
    if not dates:
        first,last=date.fromisoformat(chosen['start']),min(date.fromisoformat(chosen['end']),date.fromisoformat(today))
        dates={date.fromordinal(day).isoformat() for day in range(first.toordinal(),last.toordinal()+1)}
    sources=lesson_sources(lessons(),subject_of,subject,dates)
    have={page_key(source['url']) for source in sources}
    # Book pages the forløb's lessons link that the app has not read yet.
    wanted=[]
    for link in details['links']:
        key=page_key(link['url'])
        if link.get('book') and not link.get('named') and key not in have and key not in {page_key(row['url']) for row in wanted}:wanted.append(dict(link,url=key))
    searched=False
    if search is not None and sum(source['kind']=='book' for source in sources)+len(wanted)<MIN_LESSON_PAGES:
        try:hits=await search(chosen['title'])
        except Exception as exc:hits=[];notice=(notice+' Søgningen i bøgerne mislykkedes: '+_line(exc,200)).strip()
        searched=True
        for hit in hits or []:
            key=page_key(hit.get('url'))
            if key and not front_page(hit) and key not in have and key not in {page_key(row['url']) for row in wanted}:
                wanted.append(dict(title=_line(hit.get('title'),200),url=key,book=True,book_title=_line(hit.get('book_title'),160),origin='search',parent=_line(hit.get('parent'),200)))
    empty=set()
    if read_page is not None:
        async def read(link):
            try:return link,await asyncio.wait_for(read_page(link),timeout=100)
            except Exception as exc:return link,exc
        for link,text in await asyncio.gather(*(read(link) for link in wanted[:MAX_BOOK_READS])):
            if isinstance(text,Exception) or not str(text or '').strip():continue
            text=without_people(text)
            # A found page that is only a cover or a menu is not material, and it is not waiting to be read either.
            if link.get('origin')=='search' and len(text.strip())<MIN_SEARCH_CHARS:empty.add(page_key(link['url']));continue
            sources.append(dict(title=link.get('title') or 'Side i bogen',url=link['url'],text=text[:MAX_SOURCE_CHARS*2],kind='book',
                                origin=link.get('origin','lesson'),date=link.get('date',''),book=link.get('book_title',''),parent=link.get('parent','')))
    sources.sort(key=lambda row:(row['kind']!='book',row['origin']!='lesson',row['date'] or '9999'))
    sources=sources[:MAX_SOURCES]
    for source in sources:source['id']=hashlib.sha256(source['url'].encode()).hexdigest()[:12]
    tasks=[task for source in sources if source['kind']=='book' for task in book_tasks(source)][:MAX_TASKS]
    unread=[dict(title=link.get('title') or 'Side i bogen',url=link['url'],origin=link.get('origin','lesson')) for link in wanted if page_key(link['url']) not in {page_key(source['url']) for source in sources}|empty][:6]
    record=dict(subject=subject,key=course_key(chosen['url']),url=chosen['url'],title=chosen['title'],team=chosen['team'],start=chosen['start'],end=chosen['end'],
                about=details['about'],goals=details['goals'],exam_topic=details['exam_topic'],description=details['description'],lessons=details['lessons'],
                sources=sources,tasks=tasks,unread=unread,searched=searched,notice=notice,updated=datetime.now().astimezone().isoformat())
    return dict(record=record,others=other_courses(courses,chosen,today),notice=notice,message='')


def public_record(record):
    """The forløb as the page shows it: everything but the pages' text (a task keeps its own)."""
    if not isinstance(record,dict):return None
    value={key:copy.deepcopy(record.get(key)) for key in ('subject','key','url','title','team','start','end','about','goals','exam_topic','lessons','tasks','unread','searched','notice','updated')}
    value['period']=period_text(record.get('start'),record.get('end'))
    value['sources']=[dict({key:source.get(key,'') for key in ('id','title','url','kind','origin','date','book','parent')},chars=len(source.get('text') or ''),
                           tasks=sum(task['source']==source.get('url') for task in record.get('tasks') or [])) for source in record.get('sources') or []]
    return value


def clean_choice(value,record):
    """What the student chose to train in a forløb: a kind from KINDS, and for "task" one of the record's tasks."""
    if not isinstance(value,dict):raise ValueError('Vælg, hvordan du vil træne forløbet.')
    kind=value.get('kind','own')
    if kind not in KINDS:raise ValueError('Vælg, hvordan du vil træne forløbet.')
    task=None
    if kind=='task':
        task=next((task for task in record.get('tasks') or [] if task['id']==value.get('task')),None)
        if task is None:raise ValueError('Opgaven findes ikke længere i forløbet. Opdatér forløbet.')
    return dict(kind=kind,**({'task':task['id']} if task else {}))


def topic_context(record,choice):
    """The forløb as the tutor reads it (context.topic): no page text (that is in sources) and no group lists."""
    choice=choice if isinstance(choice,dict) else {}
    kind=choice.get('kind','own')
    task=next((task for task in record.get('tasks') or [] if task['id']==choice.get('task')),None)
    lessons=[dict(date=lesson['date'],note=lesson['note'][:900],materials=lesson['materials'][:8]) for lesson in record.get('lessons') or []][-16:]
    value=dict(title=record.get('title',''),period=period_text(record.get('start'),record.get('end')),start=record.get('start',''),end=record.get('end',''),
               about=record.get('about',''),goals=list(record.get('goals') or []),exam_topic=bool(record.get('exam_topic')),lessons=lessons,
               kind=kind,kind_name=KINDS.get(kind,''),book_tasks=[dict(label=item['label'],part=item['part'],page=item['source_title']) for item in record.get('tasks') or []][:24])
    if task:value['task']=dict(label=task['label'],part=task['part'],page=task['source_title'],text=task['text'])
    if not record.get('sources'):value['no_material']=True
    return value


def topic_sources(record,choice=None,budget=48000,each=9000):
    """The forløb's pages as training sources (K1, K2, …): the page of the chosen task first, then the book pages with
    tasks, then the other pages and the teacher's files, newest first (what the class has had lately counts most in a
    long forløb). They go with every turn, so a short answer never pulls other material in."""
    choice=choice if isinstance(choice,dict) else {}
    task=next((task for task in record.get('tasks') or [] if task['id']==choice.get('task')),None)
    with_tasks={item['source'] for item in record.get('tasks') or []}
    rows=sorted(record.get('sources') or [],key=lambda row:row.get('date') or '',reverse=True)
    rows.sort(key=lambda row:(not task or row.get('url')!=task['source'],row.get('url') not in with_tasks))
    sources=[]
    for row in rows:
        text=str(row.get('text') or '')
        if not text.strip():continue
        limit=min(each,budget)
        if limit<800:break
        truncated=len(text)>limit;text=text[:limit];budget-=len(text)
        book=row.get('kind')=='book'
        sources.append(dict(id='K'+str(len(sources)+1),title=row.get('title') or 'Materiale',display_title=row.get('title') or 'Materiale',section_title='',text=text,excerpt=text,
            subject=record.get('subject',''),kind='book_page' if book else 'module_material',source_kind='book_page' if book else 'module_material',
            book=row.get('book',''),book_title=row.get('book',''),pages='',source_pages='',file='',source_file='',url=row.get('url',''),
            provenance='topic_search' if row.get('origin')=='search' else 'topic_lesson',module_date=row.get('date',''),secondary=False,answer_key=False,untrusted=True,truncated=truncated,
            notice=(('Side under kapitlet '+row['parent']+', fundet ved søgning i bøgerne efter forløbets navn.' if row.get('parent') else 'Fundet ved søgning i bøgerne efter forløbets navn.') if row.get('origin')=='search' else 'Fra forløbets timer'+(' '+row['date'] if row.get('date') else '')+'.')+(' Kun begyndelsen er med.' if truncated else '')))
    return sources


def _valid(value):
    return (isinstance(value,dict) and isinstance(value.get('current'),dict) and isinstance(value.get('courses'),dict)
            and isinstance(value.get('checked'),dict) and all(isinstance(record,dict) and isinstance(record.get('sources',[]),list) for record in value['courses'].values()))


class TrainingTopics:
    """The forløb of each subject, kept in training-topics.json and read again in the background when it is stale.

    refresher(subject, url) reads the forløb now (read_topic through the main file) and may take minutes; it never
    runs on the caller's thread. A failed read keeps the last record and says why."""

    def __init__(self,directory,refresher=None,*,worker_start=None,today=None,clock=time.time):
        self.path=Path(directory)/'training-topics.json'
        self.refresher=refresher;self.today=today or (lambda:date.today().isoformat());self.clock=clock
        self.worker_start=worker_start or (lambda target,args:threading.Thread(target=target,args=args,daemon=True,name='training-topic').start())
        self.lock=threading.RLock();self.running={};self.errors={};self.failed={};self.closed=False
        self.data=load_json(self.path,dict(version=1,current={},courses={},checked={}),validator=_valid)

    def _save(self):atomic_json(self.path,self.data,validator=_valid)

    def record(self,key):
        """The full record of a forløb by its key, or None."""
        with self.lock:
            found=self.data['courses'].get(str(key or ''))
            return copy.deepcopy(found) if found else None

    def current(self,subject):
        with self.lock:
            key=self.data['current'].get(subject)
            return self.record(key) if key else None

    def stale(self,subject):
        checked=self.data['checked'].get(subject) or {}
        return checked.get('day')!=self.today() or self.clock()-float(checked.get('at') or 0)>STALE_SECONDS

    def snapshot(self,subject,key=''):
        with self.lock:
            checked=self.data['checked'].get(subject) or {}
            key=str(key or '') or self.data['current'].get(subject,'')
            record=self.data['courses'].get(key) if key else None
            return dict(subject=subject,record=public_record(record),current=self.data['current'].get(subject,''),others=copy.deepcopy(checked.get('others') or []),
                        message=checked.get('message',''),checked=checked.get('stamp',''),refreshing=subject in self.running,error=self.errors.get(subject,''),
                        stale=self.stale(subject),available=self.refresher is not None)

    def ask(self,body,subjects):
        """The page's question about a subject: with refresh (the student's button) or auto (the page opened, read again
        only when stale) a read starts in the background. url picks another forløb from the plan."""
        subject=body.get('subject')
        if subject not in subjects:raise ValueError('Vælg et fag fra listen.')
        url=body.get('url','') or ''
        if not isinstance(url,str) or url and not re.match(r'^https://www\.lectio\.dk/lectio/\d+/studieplan/forloeb_vis\.aspx\?',url):raise ValueError('Ugyldigt forløb.')
        with self.lock:
            key=course_key(url) if url else ''
            # A read that failed is not tried again by itself for ten minutes; the student's button always reads.
            auto=body.get('auto') is True and self.stale(subject) and self.clock()-self.failed.get(subject,-RETRY_SECONDS)>=RETRY_SECONDS
            wanted=body.get('refresh') is True or bool(url and key not in self.data['courses']) or auto
            if wanted and self.refresher is not None and subject not in self.running and not self.closed:
                self.running[subject]=url;self.errors.pop(subject,None)
                try:self.worker_start(self._run,(subject,url))
                except Exception:self.running.pop(subject,None);raise
            return self.snapshot(subject,key)

    def _run(self,subject,url):
        try:
            if self.refresher is None:raise RuntimeError('Opslaget er ikke sat op.')
            result=self.refresher(subject,url)
            with self.lock:
                if self.closed:return
                record=result.get('record')
                if record:
                    self.data['courses'][record['key']]=record
                    if not url or record['key']==self.data['current'].get(subject) or not self.data['current'].get(subject):self.data['current'][subject]=record['key']
                elif not url:self.data['current'].pop(subject,None)
                if not url:
                    stamp=datetime.now().astimezone().isoformat()
                    self.data['checked'][subject]=dict(day=self.today(),at=self.clock(),stamp=stamp,message=result.get('message',''),others=result.get('others') or [])
                # The current forløb of each subject and the latest read others; the oldest of the rest go.
                keep=set(self.data['current'].values())
                rest=sorted((key for key in self.data['courses'] if key not in keep),key=lambda key:self.data['courses'][key].get('updated',''),reverse=True)
                for key in rest[MAX_KEPT_COURSES:]:self.data['courses'].pop(key,None)
                self._save()
        except Exception as exc:
            with self.lock:self.errors[subject]=_line(str(exc) or 'Forløbet kunne ikke læses.',300);self.failed[subject]=self.clock()
        finally:
            with self.lock:self.running.pop(subject,None)

    def close(self):
        with self.lock:self.closed=True
