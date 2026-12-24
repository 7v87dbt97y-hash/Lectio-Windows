"""One bounded correction of rejected workbook plans, keeping successful work."""
import copy
from lectio_core.tasks.processed_tasks import task_key
from lectio_core.foundation.interruption import WorkInterrupted

# The checker's placement errors (Lectio app samlet.py, validate_vo_excel_answers): which part a calculation stands
# under. Only these may end in a workbook written with a gap; any other error still rejects the plan.
PLACEMENT_MARKS=('er placeret under en anden delopgave','skal være knyttet til den rigtige delopgave')


def repair_effort(effort):
    """A rejected plan is corrected with at least medium reasoning, never less than chosen."""
    order=['minimal','low','medium','high','xhigh','max']
    return effort if effort in order and order.index(effort)>=order.index('medium') else 'medium'


def repair_context(context,failed):
    """Keep workbook IDs and each workbook's actual assignment in one scope."""
    repair=copy.deepcopy(context);ids={s['id'] for s in failed};keys={task_key(s) for s in failed}
    repair['sources']=[]
    for source in context.get('sources',[]):
        role=source.get('source_kind')
        if role=='excel' and source.get('id') not in ids:continue
        if role in ('opgave','case') and task_key(source) not in keys:continue
        repair['sources'].append(copy.deepcopy(source))
    tasks=[s for s in repair['sources'] if s.get('source_kind') in ('opgave','case')]
    if 'task_scope' in repair:repair['task_scope']['tasks']=[s['title'] for s in tasks]
    if 'vo_excel_output' in repair:
        repair['vo_excel_output']['workbooks']=[book for book in repair['vo_excel_output'].get('workbooks',[]) if book.get('source_id') in ids]
    return repair


def merge_repaired_answer(result,corrected,context,repair,repaired_ids):
    from lectio_core.answers.task_answers import task_answer_sections
    tasks=[s for s in context.get('sources',[]) if s.get('source_kind') in ('opgave','case') and not s.get('error')]
    selected=[s for s in repair.get('sources',[]) if s.get('source_kind') in ('opgave','case') and not s.get('error')]
    keys={task_key(s) for s in repair.get('sources',[]) if s.get('id') in repaired_ids}
    if not selected or not all(task.get('id') and task.get('title') for task in selected) or not corrected.get('answer'):return
    try:
        sections=task_answer_sections(result.get('answer',''),tasks)
        updates=task_answer_sections(corrected['answer'],selected)
    except ValueError:return  # Preserve the existing answer if boundaries are uncertain.
    sections.update({key:text for key,text in updates.items() if key in keys})
    result['answer']='\n\n'.join(sections[task_key(task)] for task in tasks)


def export_with_repair(directory,item,result,context,*,exporter,generator,progress=lambda:None,rounds=3):
    """Export, then correct rejected plans with the checker's concrete errors.

    Up to three rounds are allowed because a correction can fix one problem (fx no
    sheets) and still contain another (fx a wrong control value).
    """
    original_status=result.get('status')
    previous_missing=list(result.get('missing',[]))
    files=exporter(directory,item,result,context)
    errors=[message for message in result.get('missing',[]) if message not in previous_missing]
    rejected=result.get('excel_workbooks',[])
    for _ in range(rounds):
        saved={f['source_id'] for f in files}
        failed=[s for s in context.get('sources',[]) if s.get('source_kind')=='excel'
                and not s.get('error') and s.get('id') not in saved]
        if not failed or not errors:break
        failed_ids={s['id'] for s in failed}
        repair=repair_context(context,failed);repair['_reasoning_effort']=repair_effort(context.get('_reasoning_effort'))
        repair['excel_plan_correction']={
            'instruction':'Ret kun de afviste Excel-planer og deres egne opgavesvar. Denne gennemgang er afgrænset til opgavekilderne nedenfor; word_answers skal kun indeholde disse source_id. Følg de konkrete kontrolfejl. Et kontroltal skal være præcis det tal, formlen giver med arkets værdier. Står der, at en beregning skal udfyldes med en formel, så skriv mindst én af svarets celler som Excel-formel (fx =B7/B9) og medtag den i svarets cells.',
            'errors':errors,
            'rejected_plans':[p for p in rejected if isinstance(p,dict) and p.get('source_id') in failed_ids]}
        progress()
        try:corrected=generator(repair)
        except WorkInterrupted:raise  # Stopping the app requeues the task; it is not a failed repair.
        except Exception as exc:
            context.setdefault('_excel_plan_repairs',[]).append(dict(success=False,error=str(exc)[:400]))
            break
        plans=[p for p in corrected.get('excel_workbooks',[]) if isinstance(p,dict) and p.get('source_id') in failed_ids]
        attempt=dict(status='done',answer=result.get('answer',''),missing=[],excel_workbooks=plans)
        repaired=exporter(directory,item,attempt,repair)
        files.extend(repaired)
        # The corrected plan's own gaps were noted on the repair copy of the context; the student must see them.
        new=[gap for gap in repair.get('_excel_field_gaps',[]) if gap not in context.get('_excel_field_gaps',[])]
        if new:context.setdefault('_excel_field_gaps',[]).extend(new)
        merge_repaired_answer(result,corrected,context,repair,{f['source_id'] for f in repaired})
        result['excel_workbooks']=[p for p in result.get('excel_workbooks',[]) if p.get('source_id') not in failed_ids]+plans
        context.setdefault('_excel_plan_repairs',[]).append(dict(success=len(repaired)==len(failed),source_ids=sorted(failed_ids),first_errors=errors,remaining=attempt.get('missing',[])))
        same=set(attempt.get('missing',[]))==set(errors)
        errors=attempt.get('missing',[]);rejected=plans
        if same:break  # No progress: another round would repeat the same failure.
    # A check never leaves the student without a workbook: a plan whose only remaining fault is where its
    # calculations stand (placement) is written after the rounds, and what the check found joins the gaps in
    # words the student understands (context['_excel_field_gaps'], added to missing by the caller).
    saved={f['source_id'] for f in files}
    unsolved=[s for s in context.get('sources',[]) if s.get('source_kind')=='excel' and not s.get('error') and s.get('id') not in saved]
    if unsolved and errors and all(any(mark in error for mark in PLACEMENT_MARKS) for error in errors):
        ids={s['id'] for s in unsolved}
        plans=[p for p in rejected if isinstance(p,dict) and p.get('source_id') in ids]
        gaps=context.setdefault('_excel_field_gaps',[])
        lenient=dict(context,_excel_soft_placement=gaps)
        attempt=dict(status='done',answer=result.get('answer',''),missing=[],excel_workbooks=plans)
        written=exporter(directory,item,attempt,lenient) if plans else []
        files.extend(written)
        if written:
            context.setdefault('_excel_plan_repairs',[]).append(dict(success=True,source_ids=sorted(f['source_id'] for f in written),written_with_gaps=True))
        saved={f['source_id'] for f in files}
        unsolved=[s for s in unsolved if s.get('id') not in saved]
        errors=attempt.get('missing',[]) if unsolved else errors
    # Only the problems still unsolved after the corrections remain, said to the student: which task has no workbook
    # and what to do. The check's own errors (cells, control values) were for the model (its correction rounds).
    told=[(s.get('task_title') or s.get('title') or 'Excel-opgaven')+': Excel-svaret kunne ikke laves, fordi beregningerne ikke bestod kontrollen. '
          'Lav opgaven igen, eller regn den selv i lærerens Excel-ark.' for s in unsolved] if errors else []
    result['missing']=list(dict.fromkeys(previous_missing+told))
    result['status']='missing' if result['missing'] else original_status
    return files
