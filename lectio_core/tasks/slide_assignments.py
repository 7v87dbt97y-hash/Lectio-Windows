"""Keep complete teacher slide exercises alongside independently found book tasks."""
import hashlib
import re
import subprocess
from pathlib import Path


_SERIES=re.compile(r'(?i)^\s*(opgave|assignment|exercise|øvelse|task)\s+(\d+)(?:\s*\.?\s*([a-z]))?\b')


def slide_series(body):
    """'Assignment 2.a' starts a numbered task series in one deck."""
    first=(body.strip().splitlines() or [''])[0]
    found=_SERIES.match(first)
    return dict(word=found[1],number=int(found[2]),letter=(found[3] or '').lower()) if found else None


def series_part(body,series):
    """A bare '2.b' / '2.C' slide continues the deck's own task series.

    Only the same or the next main number, and only when the slide gives an
    instruction; the heading is restored as 'Assignment 2.b' for the student.
    """
    lines=body.strip().splitlines()
    if not series or not lines:return None
    found=re.match(r'^\s*(\d+)\s*\.?\s*([a-zA-Z])?\s*[.)]?\s*$',lines[0])
    if not found or int(found[1]) not in (series['number'],series['number']+1):return None
    if int(found[1])==series['number'] and not found[2]:return None
    instruction='\n'.join(lines[1:])
    if not re.search(r'(?im)^\s*(?:[a-z][.)]\s*)?(?:find|skriv|bestem|udfyld|analys[eé]r|forklar|beregn|besvar|vurd[eé]r|foretag|lav|omskriv|oversæt|beskriv|angiv|write|identify|analy[sz]e|explain|answer|translate|describe|rewrite|make)\b',instruction):return None
    word=series['word'][0].upper()+series['word'][1:].lower()
    return word+' '+found[1]+('.'+found[2].lower() if found[2] else '')+'\n'+instruction


# "Øvelse: Find adverbialleddene i teksten", "Opgave 1 – med makkeren: Hvordan …?": beside the exercise's own name stands the instruction.
_NAMED_EXERCISE=re.compile(r'(?i)^\W*(?:opgave|øvelse|assignment|exercise|task)\b(?:\s*\d+(?:\s*\.?\s*[a-z])?\b)?')
_POINTS_BACK=re.compile(r'(?i)\b(?:(?:de|den|det)\s+(?:\w+\s+)?(?:nævnte|omtalte|viste|ovennævnte|ovenstående)|ovenstående|ovenfor|forrige\s+slide|sliden?\s+før|fra\s+før|som\s+(?:vist|nævnt)|the\s+(?:\w+\s+)?(?:mentioned|above)|previous\s+slide|mentioned\s+above)\b')


def direct_slide_assignments(queries):
    result=[]
    for query in queries:
        if query.get('refs') or query.get('reference_only') or not re.search(r' · Slide \d+\b',query.get('origin','')):continue
        text=query.get('text','').strip();lines=text.splitlines()
        if len(lines)<2:continue
        # The heading names the task; a link on the same line ("OPGAve 2 Findes også som interaktiv opgave på: https://…")
        # stays in the task text, not in its name.
        heading=re.sub(r'(?i)\s*(?:findes\s+også\s+som\s+interaktiv\s+opgave\s*(?:på)?\s*:?\s*)?https?://\S+','',lines[0]).strip(' :') or lines[0].strip()
        # Information about the lesson, or a slide number read as a heading: not a task.
        if re.search(r'(?i)^\W*(?:dagens program|plan(?:en)?|hvad lærte vi|opsamling|repetition|godt at vide|jeres tema|forløb|slide\s+\d+)\b',heading) or re.fullmatch(r'\W*\d+\W*',heading):continue
        body=re.sub(r'https?://\S+','','\n'.join(lines[1:])).strip()
        if len(body.split())<8 or len(body)<45:continue
        asked='\n'.join(re.split(r'\s*[:–—]\s*|\s+-\s+',_NAMED_EXERCISE.sub('',heading))+[body]) if _NAMED_EXERCISE.match(heading) else body
        from lectio_core.tasks.class_presentations import is_class_presentation
        # "→ Gennemgå de enkelte fordele … → Fremlægges på klassen" is a task too, however it is worded.
        if (not re.search(r'(?im)^\s*(?:[a-z0-9]+[.):]\s*|[→>•-]\s*)?(?:find|undersøg|vælg|skriv|bestem|udfyld|analys[eé]r|forklar|beregn|udregn|besvar|vurd[eé]r|sammenlign|redegør|diskut[eé]r|foretag|lav|omskriv|oversæt|beskriv|angiv|nævn|gennemgå|præsenter|fremlæg|tegn|skits[eé]r|indtegn|illustr[eé]r|opstil|placér|placer|draw|sketch|write|identify|analyse|analyze|explain|answer|compare|discuss|translate|calculate|describe|rewrite|make|present|prepare)\b',asked)
                and '?' not in asked and not is_class_presentation(body)):continue
        # "Tegn TLC og PLC kurven for de tre nævnte produkter": the slide points back, so the slide before it
        # (the one that names the products) is part of the task.
        before=str(query.get('slide_before') or '').strip()
        if before and _POINTS_BACK.search(body) and before not in text:
            text+='\n\nFra sliden før, som opgaven henviser til:\n'+before
        result.append(dict(title='Opgave – '+heading,text=text,source_file='',source_kind='opgave',source_chapter='powerpoint',
            source_text_only=True,task_kind='slide_assignment',instruction_fingerprint=hashlib.sha256(text.encode()).hexdigest(),
            slide_source_title=query['origin'][:re.search(r' · Slide (\d+)\b',query['origin']).start()],slide_page=int(re.search(r' · Slide (\d+)\b',query['origin'])[1]),
            images=query.get('visuals',[]),notice='Lærerens originale spørgsmål fra '+query['origin']+'.'))
    return _distinct_titles(result)


def _distinct_titles(tasks):
    """Two slides both headed "Opgave" are two tasks and need two names, or their answers share one file.

    Only tasks whose names collide are renamed, so a saved task with its own name keeps it.
    """
    def renamed(field):
        counts={}
        for task in tasks:counts[task['title'].casefold()]=counts.get(task['title'].casefold(),0)+1
        for task in tasks:
            if counts[task['title'].casefold()]>1:task['title']=task['title']+' ('+field(task)+')'
    renamed(lambda task:'slide '+str(task['slide_page']))
    renamed(lambda task:task['slide_source_title'])
    return tasks


def include_slide_assignments(sources,queries):
    sources=list(sources)
    normalize=lambda value:' '.join(re.findall(r'\w+',str(value).casefold()))
    for task in direct_slide_assignments(queries):
        text=normalize(task['text'])
        if any(source.get('source_kind') in {'opgave','case'} and len(existing:=normalize(source.get('text','')))>70
               and (text in existing or existing in text) for source in sources):continue
        sources.append(task)
    return sources


def supporting_slide_reference(link,tasks):
    """Full local grammar sentences need no second copy on the cited book page.

    Links on other slides are also outside the selected assignment. A request
    to open/read the external exercise remains a real material dependency.
    """
    origins=link.get('origin_materials',[]);url=link.get('url','')
    if not origins or not tasks or not url:return False
    if any(not task.get('slide_source_title') or not task.get('slide_page') for task in tasks):return False
    for task in tasks:
        matching=[origin for origin in origins if origin.get('title')==task['slide_source_title'] and origin.get('slide')==task['slide_page']]
        text=task.get('text','')
        if not matching:
            if url in text:return False
            continue
        without_url=re.sub(r'https?://\S+','',text)
        if re.search(r'(?i)\b(?:læs|read|åbn|open|hent|download|besøg|visit|klik|click|følg|follow)\b[^\n]{0,100}'+re.escape(url),text):return False
        if re.search(r'(?i)\b(?:på|fra|via|on|from)\s+(?:den |det |the )?(?:hjemmeside\w*|link\w*|netbog\w*|website|webpage)\b',without_url):return False
        if len(without_url.strip())<180:return False
        if not re.search(r'(?i)(?:følgende\s+(?:sætninger|tekst)|fremhævede\s+led|(?:analys[eé]r|analy[sz]e)\s+(?:følgende\s+)?tekststykke|following\s+(?:sentences|passage)|highlighted\s+(?:phrases|words))',without_url):return False
    return True


def original_marked_slide_images(item,tasks,material_root,renderer):
    """A formatting-dependent question receives its actual original slide pixels."""
    images=[];errors=[];seen=set();root=Path(material_root).resolve()
    for task in tasks:
        if task.get('task_kind')!='slide_assignment' or not re.search(r'(?i)\b(?:fremhæve\w*|understrege\w*|markerede|highlighted|underlined|bold(?:ed)?)\b',task.get('text','')):continue
        title=task.get('slide_source_title');page=task.get('slide_page')
        if not title or type(page) is not int:continue
        links=[link for link in item.get('links',[]) if link.get('title')==title and not link.get('error')]
        if len(links)!=1:continue
        link=links[0];path=Path(link.get('source_file','')).resolve();stamp=link.get('content_digest');identity=(stamp,page)
        if identity in seen:continue
        try:
            if not path.is_relative_to(root) or path.suffix.lower() not in {'.pptx','.ppt'} or not path.is_file() or not stamp:raise ValueError('Det originale slide mangler.')
            data=path.read_bytes()
            if hashlib.sha256(data).hexdigest()!=stamp:raise ValueError('Originalfilen er ændret siden læsningen.')
            result=renderer(data,path.suffix.lower());slide=next((s for s in result['slides'] if s['page']==page),None)
            if slide is None:raise ValueError('Det tildelte slide findes ikke i originalen.')
            images.append(dict(image_path=slide['image_path'],file=str(path),page=page,title=title+' · Slide '+str(page),text=task['text'],priority=True,required=True,
                               notice='Det fulde originale slide er vedhæftet, så lærerens fremhævninger og understregninger skal læses visuelt.'))
            seen.add(identity)
        except (OSError,ValueError,subprocess.TimeoutExpired) as exc:errors.append(dict(title=task['title'],error='Slidets fremhævninger kunne ikke kontrolleres: '+str(exc)))
    return images,errors
