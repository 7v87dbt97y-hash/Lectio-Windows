"""A request to formulate questions is not itself a finished question sheet."""
import copy
import hashlib
import json
import re
import unicodedata
from lectio_core.tasks.processed_tasks import plain

PROBLEM_SETUP_VERSION=1
PROBLEM_SETUP_FIELDS=('setup_mode','problem_count_min','problem_count_max','problem_setup_version',
                      'setup_questions','setup_fingerprint','assignment_instruction')
PROBLEM_SETUP_RULE=(
    'Når en tildelt opgave har setup_mode=problem_formulations, skal du selv formulere de konkrete '
    'problemstillinger ud fra bilagene. Lærerens besked om at opstille problemstillinger er en instruktion, '
    'ikke opgaveopsætningen. Returnér præcis én assignment_setups-post for hver sådan opgaves source_id. '
    'questions skal kun indeholde de konkrete problemformuleringer uden svar, eksamensvejledning, '
    'kildeoversigt eller pladsholdere. Overhold problem_count_min og problem_count_max. '
    'Brug de samme problemformuleringer ordret som overskrifter over deres svar i answer. '
    'ready må kun være true, når bilagene faktisk giver grundlag for spørgsmålene, og du har besvaret dem. '
    'Er grundlaget uklart eller utilstrækkeligt, sættes ready=false og status=missing med årsagen i missing. '
    'Uklare opgaveopsætninger må ikke gemmes eller udgives som færdige. '
    'For almindelige opgaver, der allerede har konkrete spørgsmål, returneres ingen assignment_setups-poster; '
    'deres oprindelige opgaveark og spørgsmål bevares.')
_ASK=re.compile(r'\b(?:opstil(?:le)?|formul[eé]r(?:e)?|udarbejd(?:e)?|udform(?:e)?|lav(?:e)?|skriv(?:e)?)\b[^.!?\n]{0,90}\b(?:problemstilling\w*|problemformulering\w*)\b|'
                r'\b(?:formulate|develop|draft|create|write|construct|propose)\b[^.!?\n]{0,90}\b(?:research questions?|problem statements?)\b|'
                r'\b(?:formular?|plantear?)\b[^.!?\n]{0,90}\b(?:preguntas? de investigaci[oó]n|planteamientos? del problema)\b',re.I)
_NUM={'en':1,'et':1,'én':1,'ét':1,'one':1,'una':1,'uno':1,'to':2,'two':2,'dos':2,'tre':3,'three':3,'tres':3,
      'fire':4,'four':4,'cuatro':4,'fem':5,'five':5,'cinco':5,'seks':6,'six':6,'seis':6,'syv':7,'seven':7,
      'otte':8,'eight':8,'ni':9,'nine':9,'ti':10,'ten':10}
_NUMBER=r'(?:10|[1-9]|'+ '|'.join(sorted(_NUM,key=len,reverse=True))+')'


def problem_setup_spec(source):
    """Recognize the deliverable across subjects, never infer it from a filename."""
    if source.get('task_kind') in {'resume','project_formulation'}:return {}
    if source.get('setup_mode')=='problem_formulations':
        return dict(setup_mode='problem_formulations',problem_count_min=source.get('problem_count_min',1),
                    problem_count_max=source.get('problem_count_max',3),problem_setup_version=PROBLEM_SETUP_VERSION)
    text=unicodedata.normalize('NFC',str(source.get('text','')))
    match=_ASK.search(text)
    if not match:return {}
    # A normal multi-question worksheet may include a formulation as one subpart.
    # Keep its supplied setup; do not replace all its questions with new ones.
    if len(re.findall(r'^\s*\d+[.)]\s+\S',text,re.M))>=2 or text.count('?')>=2:return {}
    phrase=match.group(0);numbers=re.search(r'\b('+_NUMBER+r')(?:\s*(?:til|to|or|eller|o|a|[-–])\s*('+_NUMBER+r'))?\s+(?:[\w-]+\s+){0,2}(?:problem|research|pregunta|planteamiento)',phrase,re.I)
    minimum,maximum=1,3
    if numbers:
        values=[_NUM.get(value.casefold(),int(value) if value.isdigit() else 0) for value in numbers.groups() if value]
        minimum,maximum=min(values),max(values)
    return dict(setup_mode='problem_formulations',problem_count_min=minimum,problem_count_max=maximum,
                problem_setup_version=PROBLEM_SETUP_VERSION)


def setup_fingerprint(source,questions):
    return hashlib.sha256(json.dumps([PROBLEM_SETUP_VERSION,source.get('instruction_fingerprint',''),questions],ensure_ascii=False).encode()).hexdigest()


def _valid_questions(source,questions):
    spec=problem_setup_spec(source)
    return (bool(spec) and isinstance(questions,list) and spec['problem_count_min']<=len(questions)<=spec['problem_count_max']
            and all(isinstance(q,str) and 20<=len(q.strip())<=1200 and '\n' not in q and q.strip().endswith('?')
                    and not _ASK.search(q) for q in questions)
            and len({plain(q) for q in questions})==len(questions))


def problem_setup_file_valid(task,file):
    if not problem_setup_spec(task):return True
    questions=file.get('setup_questions')
    return bool(file.get('problem_setup_version')==PROBLEM_SETUP_VERSION and _valid_questions(task,questions)
                and file.get('setup_fingerprint')==setup_fingerprint(task,questions))


def require_problem_setup(source):
    if not problem_setup_spec(source):return
    if not problem_setup_file_valid(source,source) or source.get('text')!='\n'.join(f'{i}. {q}' for i,q in enumerate(source['setup_questions'],1)):
        raise ValueError('Problemformuleringerne er ikke afklaret endnu. Opdatér modulet for at udarbejde dem. Der er ikke gemt et opgaveark.')


def prepared_problem_setups(context,result):
    """Validate the complete model result before creating any generated documents."""
    tasks=[s for s in context.get('sources',[]) if s.get('source_kind') in ('opgave','case') and problem_setup_spec(s)]
    if not tasks:return []
    entries=result.get('assignment_setups',[])
    def unavailable():
        raise ValueError('Problemformuleringerne kunne ikke afklares sikkert. Der er ikke gemt en ny opgaveopsætning eller besvarelse. Opdatér modulet, når grundlaget er klarere.')
    if result.get('status')!='done' or result.get('missing') or not isinstance(entries,list):unavailable()
    ids={s['id'] for s in tasks}
    if len(entries)!=len(tasks) or any(not isinstance(e,dict) or e.get('source_id') not in ids for e in entries):unavailable()
    answer=plain(re.sub(r'[*_#]','',result.get('answer','')));prepared=[]
    for task in tasks:
        matches=[e for e in entries if e.get('source_id')==task['id']]
        if len(matches)!=1:unavailable()
        entry=matches[0];questions=entry.get('questions')
        if entry.get('ready') is not True or not _valid_questions(task,questions):unavailable()
        questions=[q.strip() for q in questions]
        if any(plain(q) not in answer for q in questions):unavailable()
        source=copy.deepcopy(task)
        source.update(problem_setup_spec(task))
        source.update(source_file=task.get('file',task.get('source_file','')),source_text_only=True,images=[],
                      assignment_instruction=task.get('assignment_instruction') or task.get('text',''),setup_questions=questions,
                      setup_fingerprint=setup_fingerprint(task,questions),text='\n'.join(f'{i}. {q}' for i,q in enumerate(questions,1)))
        prepared.append(source)
    return prepared
