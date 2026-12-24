"""One bounded correction of an otherwise ready presentation's rejected layout."""
import copy
from lectio_core.office.presentation_outputs import DECK_GAPS,presentation_tasks
from lectio_core.foundation.interruption import WorkInterrupted


def export_with_repair(directory,item,result,context,*,exporter,generator,progress=lambda:None,rounds=2):
    """Export, then correct a rejected or missing PowerPoint plan with its concrete errors.

    A second round only follows when the first changed the problem (fx a missing
    plan became a layout error); the same failure is never repeated.
    """
    prior_missing=list(result.get('missing',[]));prior_status=result.get('status');files=exporter(directory,item,result,context)
    errors=[e for e in result.get('missing',[]) if e not in prior_missing];gaps=[e for e in errors if e.endswith(DECK_GAPS)]
    for _ in range(rounds):
        saved={file['source_id'] for file in files}
        plans=[plan for plan in result.get('presentations',[]) if isinstance(plan,dict)]
        # A rejected ready plan, or a plan the model left out entirely, gets a correction.
        failed={task['id'] for task in presentation_tasks(context) if task['id'] not in saved
                and (any(plan.get('source_id')==task['id'] and plan.get('ready') is True for plan in plans)
                     or not any(plan.get('source_id')==task['id'] for plan in plans))}
        if not failed or not errors:break
        repair=copy.deepcopy(context)
        from lectio_core.office.excel_repair import repair_effort
        repair['_reasoning_effort']=repair_effort(context.get('_reasoning_effort'))
        repair['presentation_plan_correction']=dict(instruction='Ret kun den afviste PowerPoint-plans layout eller kildetilknytning efter fejlene, eller lav den manglende plan til opgaven. Bevar det faglige indhold, original opgaveidentitet og verificerede citater.',
            errors=errors,rejected_plans=[plan for plan in plans if plan.get('source_id') in failed])
        progress()
        try:corrected=generator(repair)
        except WorkInterrupted:raise  # Stopping the app requeues the task; it is not a failed repair.
        except Exception as exc:
            context['_presentation_plan_repair']=dict(success=False,error=str(exc)[:400]);break
        fixed=[plan for plan in corrected.get('presentations',[]) if isinstance(plan,dict) and plan.get('source_id') in failed]
        attempt=dict(status='done',missing=[],presentations=fixed)
        narrow=dict(context,sources=[source for source in context['sources'] if source not in presentation_tasks(context) or source['id'] in failed])
        repaired=exporter(directory,item,attempt,narrow);files.extend(repaired)
        result['presentations']=[plan for plan in plans if plan.get('source_id') not in failed]+fixed
        context['_presentation_plan_repair']=dict(success=len(repaired)==len(failed),first_errors=errors,remaining=attempt.get('missing',[]))
        same=set(attempt.get('missing',[]))==set(errors);errors=attempt.get('missing',[]);gaps+=[e for e in errors if e.endswith(DECK_GAPS)]
        if same:break
    saved={file['source_id'] for file in files}
    unsolved=[task for task in presentation_tasks(context) if task['id'] not in saved]
    # Said to the student (which task has no presentation and what to do, and what a saved one lacks); the layout errors were for the model.
    told=[str(task.get('title') or 'Præsentationen')+': PowerPoint-præsentationen kunne ikke laves, fordi den ikke bestod kontrollen. Lav opgaven igen.'
          for task in unsolved] if errors else []
    result['missing']=list(dict.fromkeys(prior_missing+gaps+told))
    result['status']='missing' if result['missing'] else prior_status
    return files
