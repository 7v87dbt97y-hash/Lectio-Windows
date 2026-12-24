"""One correction of model output that omitted the original task headings."""
import copy
import re
from lectio_core.answers.missing_notes import replaced_missing
from lectio_core.tasks.processed_tasks import task_key
from lectio_core.ai.silent_gaps import has_text
from lectio_core.answers.task_answers import _loose, heading_task, task_answer_sections

STOPPED=('Besvarelsen kunne ikke deles sikkert op i modulets opgaver, heller ikke efter en rettet opdeling og et svar '
         'pr. opgave ({}). Der er ikke gemt noget nyt svar, så intet står under en forkert opgave. Prøv »Lav igen«.')


def _without_other_tasks(answer,task,tasks):
    """A reply asked for one task alone may still answer another under that task's heading ("## Opgaver til Hala
    Madrid" in the answer to "Lærerens spørgsmål"). That task gets its own answer, so the part is left out here,
    never moved under this task; the headings left out are returned."""
    own=task_key(task);kept=[];left=[];depth=None
    for line in str(answer or '').splitlines():
        heading=re.match(r'^(#{1,6})[ \t]+(.+)',line)
        if heading and depth is not None and len(heading[1])<=depth:depth=None
        if heading and depth is None and heading_task(heading[2].strip(),tasks) not in (None,own):
            depth=len(heading[1]);left.append(heading[2].strip())
        if depth is None:kept.append(line)
    return '\n'.join(kept),left


def structured_task_answer(result,context,empty=()):
    """empty: the source ids answered with nothing at all when each task was asked for alone; they keep their
    heading with nothing under it, and the list of gaps says so."""
    entries=result.get('word_answers',[])
    if not entries:return result
    tasks=[s for s in context.get('sources',[]) if s.get('source_kind') in {'opgave','case'} and not s.get('error')]
    if not tasks:
        # No concrete task to attach answers to: the split parts are one answer.
        parts=[e['answer'].strip() for e in entries if isinstance(e,dict) and isinstance(e.get('answer'),str) and e['answer'].strip()]
        return dict(result,answer=result.get('answer','').strip() or '\n\n'.join(parts))
    expected={task.get('id') for task in tasks}
    if (not isinstance(entries,list) or len(entries)!=len(tasks) or None in expected
            or any(not isinstance(entry,dict) or entry.get('source_id') not in expected or not isinstance(entry.get('answer'),str) or not (entry['answer'].strip() or entry['source_id'] in empty) for entry in entries)
            or len({entry['source_id'] for entry in entries})!=len(entries)):
        raise ValueError('Svarene er ikke tilknyttet alle de originale opgaver entydigt.')
    byid={entry['source_id']:entry['answer'].strip() for entry in entries};parts=[]
    for task in tasks:
        body=byid[task['id']]
        import re
        first=re.match(r'^#{1,6}\s+([^\n]+)\n?',body)
        # Its own title once, also as "## **9.C Sergio habla del Clásico.**" or in another normalization.
        if first and (first[1].replace('**','').strip()==task['title'] or _loose(first[1])==_loose(task['title'])):
            body=body[first.end():].lstrip()
        body=re.sub(r'(?m)^(#{1,5})(?=\s)',r'#\1',body)
        parts.append('# '+task['title']+'\n\n'+body)
    updated=dict(result,answer='\n\n'.join(parts));task_answer_sections(updated['answer'],tasks)
    return updated


def _answer_task_by_task(context,tasks,generator,progress,attempts=None):
    """The last try when one reply cannot keep the tasks apart: each task is asked for on its own.

    A task whose reply only answers the other tasks (all of it under their headings) is answered by pointing to
    them: "Lærerens spørgsmål" with "2) Lav opgaverne 1-5" is done in "9.C Sergio habla del Clásico". A task with
    no reply at all keeps its heading and a gap in the list; only when no task has an answer does the work stop."""
    entries=[];missing=[];left=[];empty=set()
    for task in tasks:
        single=copy.deepcopy(context)
        single['sources']=[s for s in single.get('sources',[]) if s.get('source_kind') not in {'opgave','case'} or s.get('id')==task['id']]
        single['answer_boundary_correction']=dict(
            instruction='Besvar kun denne ene opgave. De øvrige opgaver i modulet besvares for sig.',exact_titles=[task['title']])
        progress();reply=generator(single);missing+=reply.get('missing',[])
        parts=[e.get('answer') for e in reply.get('word_answers') or [] if isinstance(e,dict)]
        answer,other=_without_other_tasks(str(reply.get('answer') or '\n\n'.join(p for p in parts if isinstance(p,str))),task,tasks)
        if attempts is not None:attempts.append(dict(task=task['title'],reply=str(reply.get('answer') or '')[:20000],
            word_answers=[str(p)[:20000] for p in parts],missing=reply.get('missing',[]),left_out=other))
        if not has_text(answer) and other:
            names=list(dict.fromkeys(t['title'] for t in tasks if task_key(t)!=task_key(task) and any(heading_task(o,tasks)==task_key(t) for o in other)))
            answer='Svarene står under '+' og '.join('»'+n+'«' for n in names)+'.'
        elif not has_text(answer):
            empty.add(task['id']);missing.append(task['title']+': der kom intet svar på denne opgave. Lav den selv, eller prøv »Lav igen«.')
        entries.append(dict(source_id=task['id'],answer=answer));left+=[task['title']+': '+title for title in other]
    if len(empty)==len(tasks):raise ValueError('Ingen af opgaverne fik et svar, da de blev bedt om hver for sig.')
    corrected=structured_task_answer(dict(word_answers=entries,answer=''),context,empty=empty)
    task_answer_sections(corrected.get('answer',''),tasks)
    return dict(corrected,missing=missing,left_out=left)


def _reply(reply):
    """What one try gave, for the diagnosis: the answer and the per-task answers, each cut to 20.000 characters."""
    reply=reply if isinstance(reply,dict) else {}
    return dict(answer=str(reply.get('answer') or '')[:20000],missing=[str(m)[:2000] for m in reply.get('missing') or []][:30],
                word_answers=[dict(source_id=str(e.get('source_id')),answer=str(e.get('answer') or '')[:20000]) for e in reply.get('word_answers') or [] if isinstance(e,dict)][:20])


def save_split_diagnosis(folder,record,*,keep=20,limit=300_000):
    """One JSON file per stopped split with what each try gave and why the check refused it, so the cause can be
    found afterwards. At most `keep` files of at most `limit` bytes: the longest texts are cut first, the oldest file goes."""
    import json,time
    from pathlib import Path
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    def cut(value,size):
        if isinstance(value,str):return value if len(value)<=size else value[:size]+' […]'
        if isinstance(value,list):return [cut(v,size) for v in value]
        if isinstance(value,dict):return {k:cut(v,size) for k,v in value.items()}
        return value
    size=20000;text=json.dumps(record,ensure_ascii=False,indent=1)
    while len(text.encode())>limit and size>100:
        size//=2;text=json.dumps(cut(record,size),ensure_ascii=False,indent=1)
    target=folder/('opdeling-'+time.strftime('%Y%m%d-%H%M%S')+'-'+str(time.time_ns())+'.json')  # sorts oldest first
    target.write_text(text,encoding='utf-8')
    for old in sorted(folder.glob('opdeling-*.json'))[:-keep]:old.unlink(missing_ok=True)
    return target


def split_diagnosis(folder,title):
    """The diagnose callback for ensure_answer_boundaries: the file in folder and one line in the log naming it."""
    def diagnose(record):
        target=save_split_diagnosis(folder,dict(record,module=str(title or '')[:200]))
        print('Opgaveopdelingen stoppede arbejdet:',str(title or '')[:60],'| diagnose:',target.name,'|',str(record.get('error',''))[:160],flush=True)
    return diagnose


def ensure_answer_boundaries(result,context,*,generator,progress=lambda:None,diagnose=None):
    """diagnose(record): called once when the work stops, with each try's reply and the check's reasons."""
    first_reply=_reply(result)
    tasks=[s for s in context.get('sources',[]) if s.get('source_kind') in {'opgave','case'} and not s.get('error')]
    # A missing or extra per-task answer is corrected like a wrong split, not stopped.
    try:result=structured_task_answer(result,context)
    except ValueError as exc:
        if not tasks:raise
        first_error=str(exc)+' Giv præcis ét word_answers-svar til hver source_id: '+', '.join(t['id']+' ('+t['title']+')' for t in tasks)+'.'
    else:
        if len(tasks)<2:return result
        try:task_answer_sections(result.get('answer',''),tasks);return result
        except ValueError as exc:first_error=str(exc)
    corrected_context=copy.deepcopy(context)
    corrected_context['answer_boundary_correction']=dict(
        instruction='Ret besvarelsens opgaveopdeling. Skriv præcis én Markdown-overskrift med hver original opgavetitel og dens egne svar nedenunder. Ingen fælles besvarelse. Flyt ikke spørgsmål eller svar til en anden opgave. Brug de fulde opgavetekster til at kontrollere afgrænsningen. Bevar korrekte svar og mangler; opfind ikke materiale. Returner også de øvrige felter i det krævede format.',
        exact_titles=[task['title'] for task in tasks],error=first_error,previous_answer=result.get('answer',''))
    progress();second={}
    try:
        second=generator(corrected_context)
        corrected=structured_task_answer(second,context)
        task_answer_sections(corrected.get('answer',''),tasks)
    except ValueError as second_error:
        # Only when each task asked for alone still cannot be told apart does the work stop, and it says why.
        attempts=[]
        try:corrected=_answer_task_by_task(context,tasks,generator,progress,attempts)
        except ValueError as exc:
            if diagnose is not None:
                try:diagnose(dict(tasks=[dict(id=t.get('id'),title=t.get('title')) for t in tasks],first=dict(first_reply,error=first_error),
                    corrected=dict(_reply(second),error=str(second_error)),per_task=attempts,error=str(exc)))
                except Exception as problem:print('Opdelingens diagnose kunne ikke gemmes:',str(problem)[:160],flush=True)
            raise ValueError(STOPPED.format(str(exc).rstrip('.'))) from exc
    updated=dict(result,answer=corrected['answer'])
    # The correction writes the whole answer again, its gaps too: its list replaces the first one instead of following
    # it (the same five gaps twice, worded a little differently). A first note it says nothing like is kept.
    updated['missing']=replaced_missing(result.get('missing',[]),corrected.get('missing',[]))
    if updated['missing']:updated['status']='missing'
    context['_answer_boundary_repair']=dict(success=True,first_error=first_error,left_out=corrected.get('left_out',[]))
    return updated
