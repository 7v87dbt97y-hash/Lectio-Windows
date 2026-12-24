"""Actual editable presentation deliverables, bound to their original task."""
import copy
import json
import re
import subprocess
import time
import hashlib
from pathlib import Path
from lectio_core.foundation.config import CODEX_DEPENDENCIES, CODEX_TOOLS_MISSING

VERSION=3
INSTRUCTION='''POWERPOINT SOM FAKTISK FIL:
Når en tildelt opgave udtrykkeligt kræver at lave en PowerPoint/ppt, skal presentations
indeholde en plan til den konkrete source_id. En tekst med slideforslag er ikke en færdig
PowerPoint. Appen opretter den rigtige redigerbare fil fra planen. Brug opgavens originale
titel. Lav normalt 7-12 slides til et længere oplæg, men følg altid lærerens antal/varighed.
Hvert slide har en kort konkret overskrift, højst fire korte body-afsnit og uddybende
talernoter. Højst 90 tegn i title, højst 150 tegn i hvert body-afsnit og 520 i alt pr. slide.
image_attachments indeholder højst ét af de faktisk vedhæftede billeders attachment_index
(nummereringen starter ved 1). Brug aldrig gruppelister, elevnavne eller opgaveinstruktioner
som illustrationer. Et slide med billede har højst tre body-afsnit på højst 100 tegn og intet
citat. video_source_id er en faktisk læst source_kind=video-kildes id eller tomt. Det bliver
et klikbart videoklip i filen. Brug kun relevante originale billeder og klip. Kræver læreren
billeder eller videoklip, skal de være med; stikord om at indsætte dem senere er ikke nok.
quote må kun være et ordret kort citat fra en faktisk læst originaltekst; ellers tomt.
Sæt kun ready=true, når indholdet kan laves fagligt ud fra de tilgængelige materialer.
Opfind ikke en manglende gruppetekst, interviews eller personlige erfaringer.
Når originalmaterialet er læst, er filformatet i sig selv ikke en manglende oplysning:
lav planen, så appen kan eksportere filen. Ingen kildelister, filnavne eller moduloplysninger.
Ved andre opgaver skal presentations være []. Ændr aldrig andre opgavers navne eller scope.'''


# The teacher's own deck, to be read: "I kan bruge powerpoint som jeg har uploadet til at finde spørgsmål … i skal lave".
# One the answer is written in and handed in ("Udarbejd jeres svar i den vedhæftede PowerPoint, og aflever den") is a deck to make.
_TEACHERS_DECK=re.compile(r'(?i)\b(?:power\s*point|pptx?)\b(?=,?\s+(?:(?:som|that|which)\s+)?(?:(?:jeg|læreren)\s+(?:har(?!\s+(?:\w+\s+){0,2}(?:beskrevet|forklaret|skitseret|nævnt|bedt)\b)|lagde|lægger|uploade\w*|viste|brugte|gennemgik|delte|sendte)\b|er\s+(?:lagt|uploadet|vedhæftet)|ligger\b|(?:I|the\s+teacher)\s+(?:(?:have|has)(?!\s+(?:\w+\s+){0,2}(?:described|explained|outlined|mentioned|asked)\b)|uploaded|shared|showed)\b))'
                          r'|\b(?:min|lærerens|(?:den|the)\s+(?:vedhæftede|uploadede|udleverede|attached|uploaded))\s+(?:power\s*point|pptx?)\b(?!,?\s+(?:og|and)\s+(?:aflever|upload|hand\s+in|send)\w*)')


def requires_presentation(task,results=True):
    """results=False: only an order to make the file, as before _RESULT_IN_DECK (the lesson's own text, see teacher_presentation_sources)."""
    # A task the student presents is prepared, not made (tasks/presentation_prep.py).
    # A saved mark gives way to the student's later choice of PowerPoint.
    if task.get('presentation_prep') and task.get('presentation_format')!='powerpoint':return False
    # The student chose PowerPoint for a task presented to the class.
    if task.get('class_presentation') and task.get('presentation_format')=='powerpoint':return True
    text=str(task.get('text',''))
    text='\n'.join(line for line in text.splitlines() if not re.fullmatch(r'\s*[^\n]*\.(?:pptx?|pdf|docx)\s*',line,re.I))
    text=_TEACHERS_DECK.sub('materialet',text)
    return bool(re.search(r'(?is)\b(?:lav\w*|udarbejd\w*|forbered\w*|inkl\w*|create|make|prepare)\b[^.!?\n]{0,160}\b(?:power\s*point|pptx?)\b',text)
                or re.search(r'(?is)\b(?:power\s*point|pptx?)\b[^.!?\n]{0,80}\b(?:skal|must)\b',text)
                or re.search(r'(?is)\b(?:præsentation\w*|presentations?)\b[^.!?\n]{0,70}\b(?:skal|must)\b[^.!?\n]{0,70}\b(?:power\s*point|pptx?)\b',text)
                # "Saml dine resultater i en PowerPoint, som kan danne grundlag for en præsentation": the work ends in the file.
                or results and _RESULT_IN_DECK.search(text))


_RESULT_IN_DECK=re.compile(r'(?is)\b(?:saml(?:es)?(?!\s+op\b)|aflever(?:es)?|præsent[eé]r(?:es)?|fremlæg(?:ges)?|opsummer(?:es)?|collect|gather|present|summari[sz]e|hand\s+in)\b[^.!?\n]{0,120}?'
                           r'\b(?:i|som|på|med|via|in|as|with|on)\s+(?:(?:en|et|din|dit|jeres|egen|a|an|your|the)\s+)?(?:(?:kort|lille|fælles|short|small)\s+)?(?:power\s*point|pptx?)\b')
_MINUTES=re.compile(r'(?i)\b(?:ca\.?\s*|cirka\s+|omkring\s+|about\s+|max\.?\s*|maks\.?\s*|højst\s+)?(\d{1,2})(?:\s*[-–]\s*(\d{1,2}))?\s*(?:min\.?|minut\w*|minutes?)(?!\w)')


def talk_minutes(text):
    """How long the presentation is to last, when the task says so ("ca. 15 minutters varighed"), else 0."""
    text=str(text or '')
    for match in _MINUTES.finditer(text):
        # The sentence the minutes stand in: "Læs 15 minutter i bogen. Lav en PowerPoint." is no talk of 15 minutes.
        start=max(text.rfind(mark,0,match.start()) for mark in ('.','!','?','\n'))+1
        ends=[position for position in (text.find(mark,match.end()) for mark in ('. ','!','?','\n')) if position!=-1]
        around=text[max(start,match.start()-200):min(ends) if ends else len(text)]
        if re.search(r'(?i)\b(?:præsentation\w*|oplæg\w*|fremlæg\w*|power\s*point|presentation\w*|talk|varighed)\b',around):
            minutes=int(match[2] or match[1])
            return minutes if 2<=minutes<=45 else 0
    return 0


def length_instructions(sources):
    """The deck's size for a task that names how long the talk lasts: slides and spoken words to fill the time."""
    lines=[]
    for task in sources:
        if task.get('source_kind') not in {'opgave','case'} or task.get('error') or not requires_presentation(task):continue
        minutes=talk_minutes(task.get('text',''))
        if not minutes:continue
        low=max(4,min(20,round(minutes*.6)));high=max(low+2,min(22,round(minutes*.85)))
        lines.append('Oplægget til '+str(task.get('id') or task.get('title') or 'opgaven')+' skal vare ca. '+str(minutes)+' minutter: lav '+str(low)+'-'+str(high)+
                     ' slides, og skriv talernoterne, som eleven kan sige dem, på i alt ca. '+str(minutes*110)+'-'+str(minutes*130)+
                     ' ord fordelt efter, hvor meget hvert slide skal fylde. Slidene har kun stikord; forklaringen står i noterne.')
    return '\n\nOPLÆGGETS LÆNGDE:\n'+'\n'.join(lines) if lines else ''


def teacher_presentation_sources(item,questions=()):
    sources=[]
    for field,section in [('note','note'),('homework_text','homework'),('other_text','other')]:
        text=str(item.get(field,'')).strip()
        # The lesson's own text makes a task of its own only on an order to make the file: "Skal fremlægges med ppt" beside
        # "Læg det i ppt" in another field is the same presentation, not a second one.
        if not requires_presentation(dict(text=text),results=False):continue
        def canonical(value):return ' '.join(re.findall(r'\w+',value.casefold()))
        duplicated=False
        for link in item.get('links',[]):
            if not re.search(r'(?i)\.pptx?\b',link.get('title','')+' '+link.get('url','')):continue
            for chunk in re.split(r'(?m)^Slide\s+\d+\s*$',link.get('text','')):
                core=re.split(r'(?im)^Noter til slide\b',chunk)[0].strip()
                if requires_presentation(dict(text=core)) and len(core)>150 and canonical(core) in canonical(text):duplicated=True;break
            if duplicated:break
        if duplicated:continue
        if any(q.get('section')==section and requires_presentation(q) for q in questions):continue
        headers=list(re.finditer(r'(?im)^\s*(?:fremlæggelser?|præsentation(?:er)?|presentations?|group work)\s*:?\s*$',text))
        if headers:text=text[headers[-1].start():].strip()
        first=text.splitlines()[0].strip().strip(':')
        title=first if len(first)<=100 and not requires_presentation(dict(text=first)) else 'Præsentation'
        sources.append(dict(title=title,text=text,source_file='',source_kind='opgave',source_chapter='modul',
                            task_kind='module_presentation',section=section,url=item.get('url',''),source_text_only=True,
                            instruction_fingerprint=hashlib.sha256(text.encode()).hexdigest(),
                            notice='Lærerens konkrete krav til fremlæggelsen er bevaret.'))
    return sources


def presentation_tasks(context):
    return [source for source in context.get('sources',[]) if source.get('source_kind') in {'opgave','case'}
            and not source.get('error') and requires_presentation(source)]


PICTURE_SUFFIXES=('.png','.jpg','.jpeg','.webp')  # what presentation_writer.mjs places; another file (a GIF, an SVG) it cannot
NOT_AN_ILLUSTRATION=re.compile(r'(?i)\b(?:groups?\s*:|gruppe(?:r|inddeling)?\s*\d|make a power|classmates)\b')


def read_texts(context):
    """The read texts a quote must stand in word for word (case and spacing aside)."""
    return [' '.join(str(s.get('text','')).split()).casefold() for s in context.get('sources',[]) if not s.get('error') and s.get('text')]


def quote_found(quote,texts):
    return any(' '.join(str(quote).split()).casefold() in text for text in texts)


def picture_as_read(image):
    """The attached picture is still the file that was read (its read_sha256)."""
    path=Path(str(image.get('image_path') or ''))
    return path.is_file() and bool(image.get('read_sha256')) and hashlib.sha256(path.read_bytes()).hexdigest()==image['read_sha256']


def original_video_url(source_id,context):
    """A read original video's own address ('' for anything else): the clip in the file links to it."""
    from lectio_core.media.video_recovery import public_media_key
    video=next((s for s in context.get('sources',[]) if s.get('id')==source_id and s.get('source_kind')=='video' and s.get('text') and not s.get('error')),None)
    key=public_media_key(video.get('url','')) if video else ''
    return video['url'] if key and not key.startswith('drlyd-') else ''


def proven_slides(slides,context):
    """Slides asked for in the module chat with only what the context proves: a quote not found word for word in a
    read text, a picture that is not one of the attached pictures as read, and a clip that is no read original video
    are left out, and the slide stays. A clip beside much text or a quote gets its own slide right after, as
    checked_plan gives a picture or a quote one."""
    texts=read_texts(context);images=context.get('images',[]);result=[]
    def proven(number):
        if type(number) is not int or not 1<=number<=len(images):return False
        image=images[number-1]
        return (Path(str(image.get('image_path') or '')).suffix.lower() in PICTURE_SUFFIXES and not NOT_AN_ILLUSTRATION.search(str(image.get('text','')))
                and picture_as_read(image))
    for slide in slides:
        if not isinstance(slide,dict):continue
        quote=' '.join(str(slide.get('quote') or '').split());body=[str(p) for p in slide.get('body') or []]
        quote=quote if quote and len(quote)<=240 and quote_found(quote,texts) else ''
        pictures=[number for number in slide.get('image_attachments') or [] if proven(number)][:1]
        video=str(slide.get('video_source_id') or '');video=video if video and original_video_url(video,context) else ''
        if video and (len(body)>3 or sum(map(len,body))>360 or quote):
            result+=[dict(slide,quote=quote,image_attachments=pictures,video_source_id=''),dict(title=slide.get('title',''),body=[],quote='',notes='',image_attachments=[],video_source_id=video)]
        else:result.append(dict(slide,quote=quote,image_attachments=pictures,video_source_id=video))
    return result


def checked_plan(plan,source,context):
    if not isinstance(plan,dict) or plan.get('source_id')!=source.get('id') or plan.get('ready') is not True:
        raise ValueError('Der mangler en færdig præsentationsplan til '+source['title']+'.')
    slides=plan.get('slides')
    if not isinstance(slides,list) or not 2<=len(slides)<=24:raise ValueError('PowerPoint-planen skal indeholde 2-24 slides.')
    originals=read_texts(context)
    clean=copy.deepcopy(plan)
    # Too much text beside a picture is a layout detail, not missing content:
    # give the picture its own slide right after, keeping every line of text.
    spaced=[]
    for slide in clean['slides']:
        body=slide.get('body') if isinstance(slide,dict) else None
        crowded=isinstance(body,list) and slide.get('image_attachments') and (len(body)>3 or any(isinstance(p,str) and len(p)>100 for p in body) or slide.get('quote'))
        quote=slide.get('quote') if isinstance(slide,dict) else ''
        # A quote needs room as well: with much text it gets its own slide too.
        cramped=isinstance(body,list) and isinstance(quote,str) and quote.strip() and (len(body)>3 or sum(len(p) for p in body if isinstance(p,str))>360)
        if crowded or cramped:
            spaced.append(dict(slide,image_attachments=[],quote=''))
            # A quote taken off the slide gets its own, also when only the picture made room scarce (it was lost).
            if cramped or (crowded and isinstance(quote,str) and quote.strip()):spaced.append(dict(title=slide.get('title',''),body=[],quote=quote,notes='',image_attachments=[],video_source_id=''))
            if crowded:spaced.append(dict(title=slide.get('title',''),body=[],quote='',notes='',image_attachments=slide['image_attachments'],video_source_id=''))
        else:spaced.append(slide)
    if len(spaced)<=24:clean['slides']=spaced
    for slide in clean['slides']:
        if not isinstance(slide,dict):raise ValueError('Et slide mangler indhold.')
        title=slide.get('title');body=slide.get('body');quote=slide.get('quote','');notes=slide.get('notes','')
        attachments=slide.get('image_attachments',[])
        if not isinstance(title,str) or not title.strip() or len(title)>90:raise ValueError('Et slide har en ugyldig overskrift.')
        if not isinstance(body,list) or len(body)>4 or any(not isinstance(p,str) or not p.strip() or len(p)>150 for p in body) or sum(map(len,body))>520:
            raise ValueError('Et slide har for meget tekst til at være læsbart.')
        if not isinstance(quote,str) or len(quote)>240 or not isinstance(notes,str) or len(notes)>5000:raise ValueError('Et slide har for lange noter eller citater.')
        if quote and not quote_found(quote,originals):
            raise ValueError('Et citat i PowerPointen findes ikke ordret i de læste materialer.')
        if quote and (len(body)>3 or sum(map(len,body))>360):raise ValueError('Slidet skal have mere plads omkring citatet.')
        if sum(map(len,body))+(len(quote) if quote else 0)>600:raise ValueError('Tekst og citat kan ikke være på samme slide.')
        if not isinstance(attachments,list) or len(attachments)>1 or any(type(n) is not int or not 1<=n<=len(context.get('images',[])) for n in attachments):raise ValueError('Slidet henviser til et billede, der ikke er læst.')
        if attachments and (len(body)>3 or any(len(p)>100 for p in body) or quote):raise ValueError('Teksten skal have mere plads ved siden af billedet.')
        if slide.get('video_source_id') and (len(body)>3 or sum(map(len,body))>360 or quote):raise ValueError('Videoklippet skal have mere plads på slidet.')
    return clean


# What a saved presentation still lacks (said to the student); every other problem means that no file was made.
DECK_GAPS=(' mangler de krævede illustrationer.',' mangler det krævede videoklip.')


def export_presentations(directory,item,result,context,*,builder=None):
    tasks=presentation_tasks(context)
    if not tasks:return []
    plans=result.get('presentations',[]);files=[];problems=[]
    runtime=CODEX_DEPENDENCIES/'node'
    helper=Path(__file__).resolve().parents[2]/'assets'/'presentation_writer.mjs'
    folder=Path(directory)/re.sub(r'[^\w.-]','',str(item['id']))/str(time.time_ns())
    for task in tasks:
        try:
            selected=[p for p in plans if isinstance(p,dict) and p.get('source_id')==task.get('id')]
            if task.get('class_presentation'):
                # The student chose PowerPoint for a presentation: it must not fail on a missing or
                # slightly too long plan. Without a plan the written oral explanation becomes the slides.
                from lectio_core.tasks.class_presentations import fit_plan,plan_from_answer
                written=next((str(w.get('answer','')) for w in result.get('word_answers',[]) if isinstance(w,dict) and w.get('source_id')==task.get('id')),'') or str(result.get('answer',''))
                selected=[fit_plan(dict(selected[0],ready=True))] if len(selected)==1 else [p for p in [plan_from_answer(task,written)] if p]
                if task.get('deck_style')=='plain':
                    from lectio_core.office.module_decks import tidy_deck_plan
                    selected=[tidy_deck_plan(p) for p in selected]
            if len(selected)!=1:raise ValueError('Der mangler én entydig PowerPoint-plan til '+task['title']+'.')
            plan=checked_plan(selected[0],task,context)
            image_paths={};video_urls={}
            for slide in plan['slides']:
                for number in slide.get('image_attachments',[]):
                    image=context['images'][number-1];path=Path(image['image_path'])
                    if NOT_AN_ILLUSTRATION.search(image.get('text','')):raise ValueError('Gruppelister og opgaveinstruktioner må ikke bruges som illustrationer.')
                    if not picture_as_read(image):raise ValueError('Illustrationen er ændret siden den blev læst.')
                    image_paths[str(number)]=str(path.resolve())
                sid=slide.get('video_source_id','')
                if sid:
                    url=original_video_url(sid,context)
                    if not url:raise ValueError('Videoklippet er ikke en læst original video.')
                    video_urls[sid]=url
            folder.mkdir(parents=True,exist_ok=True)
            name=re.sub(r'[^\w æøåÆØÅ.,–—-]','',task['title'])[:120].strip(' .') or 'Præsentation'  # a leading dot hid the file
            target=folder/(name+'.pptx');request=folder/(str(len(files))+'.plan.json')
            request.write_text(json.dumps(dict(style=task.get('deck_style',''),plan=plan,output=str(target),dependencies=str(runtime/'node_modules'),previews=str(folder/(str(len(files))+'-slides')),image_paths=image_paths,video_urls=video_urls,play_label='Play video clip' if context.get('subject')=='Engelsk' else 'Afspil videoklip'),ensure_ascii=False))
            if builder:builder(request,target)
            else:
                if not (runtime/'bin/node').is_file():raise ValueError('PowerPoint-udfyldning '+CODEX_TOOLS_MISSING)
                completed=subprocess.run([str(runtime/'bin/node'),str(helper),str(request)],capture_output=True,text=True,timeout=240)
                if completed.returncode:raise ValueError('PowerPoint-filen kunne ikke eksporteres: '+completed.stderr[-500:])
                if task.get('deck_style')=='plain':
                    # The writer may have cut a scanned page down to its picture; that copy is what the file holds.
                    image_paths.update(json.loads(Path(str(target)+'.build.json').read_text(encoding='utf-8')).get('pictures',{}))
            from lectio_core.foundation.archives import SavedOfficeFiles
            if not SavedOfficeFiles(folder).valid(target):raise ValueError('PowerPoint-filen består ikke filkontrollen.')
            from lectio_core.foundation.archives import checked_office_zip
            from xml.etree import ElementTree as E
            with checked_office_zip(target) as archive:
                embedded={hashlib.sha256(archive.read(name)).hexdigest() for name in archive.namelist() if name.startswith('ppt/media/') and archive.getinfo(name).file_size>100}
                if any(hashlib.sha256(Path(path).read_bytes()).hexdigest() not in embedded for path in image_paths.values()):raise ValueError('Illustrationerne mangler i PowerPoint-filen.')
                targets={r.get('Target') for name in archive.namelist() if re.fullmatch(r'ppt/slides/_rels/slide\d+\.xml.rels',name) for r in E.fromstring(archive.read(name)) if r.get('Type','').endswith('/hyperlink')}
                if not set(video_urls.values())<=targets:raise ValueError('Videoklippene mangler i PowerPoint-filen.')
            files.append(dict(path=str(target),format='PowerPoint',application='Microsoft PowerPoint',
                              task_title=task['title'],task_source_file=task.get('file') or task.get('source_file',''),
                              source_id=task['id'],document_title=task.get('display_title') or task['title'],output_version=VERSION))
            requested=task.get('text','')
            if re.search(r'(?is)\b(?:include|indehold\w*|medtag\w*)\b[^\n.!?]{0,100}\b(?:pictures|images|billeder)\b',requested) and len(image_paths)<2:
                problems.append('PowerPointen til '+task['title']+DECK_GAPS[0])
            if re.search(r'(?is)\b(?:include|indehold\w*|medtag\w*)\b[^\n.!?]{0,120}\b(?:video\s*clips?|videoklip)\b',requested) and not video_urls:
                problems.append('PowerPointen til '+task['title']+DECK_GAPS[1])
        except (OSError,ValueError,subprocess.TimeoutExpired) as exc:problems.append(str(exc))
    if problems:result.update(status='missing',missing=list(dict.fromkeys(result.get('missing',[])+problems)))
    return files
