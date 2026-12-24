"""Stable assignment receipts: refreshing a lesson never repeats processed work."""
import copy
import hashlib
import json
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path


def plain(value):
    return ' '.join(unicodedata.normalize('NFC', str(value or '')).casefold().split())


# "Opgave 3.1 (link id=12)": two tasks on one lesson with one title get their page's address in it
# (lectio_core.tasks.shared_titles). The address part always holds = / # ? or . so a teacher's own
# "(link her)" is no mark: no other title has it, so no other key changes.
LINK_MARK = re.compile(r' \(link ([^()\s]*[=/#?.][^()\s]*)\)')


def task_key(task):
    title = plain(task.get('task_title') or task.get('title'))
    number = re.match(r'(opgave|case)\s+(\d+(?:[.,]\d+)+)', title)
    # A numbered title is known by its number alone; the address mark still tells two such tasks apart.
    if number:mark = LINK_MARK.search(title);title = number[1]+' '+'.'.join(str(int(n)) for n in re.split('[.,]', number[2]))+(mark[0] if mark else '')
    # A workbook or file tied to a task names that task's own origin. An online
    # task has none, so never fall back to the attachment's own file path.
    if task.get('task_title'):source = plain(task.get('task_source_file'))
    else:source = plain(task.get('task_source_file') or task.get('source_file') or task.get('file'))
    return json.dumps([source, title], ensure_ascii=False)


def task_identity_keys(task):
    """Current identity plus verified same-file titles from an index migration.

    Aliases only protect saved work. New page scopes keep their own distinct
    task_key so assigning both pages cannot collapse two independent tasks.
    """
    keys={task_key(task)}
    origin=json.loads(task_key(task))[0]
    aliases=task.get('source_title_aliases',[])
    if origin and isinstance(aliases,list):
        for title in aliases:
            if isinstance(title,str) and title.strip():
                alias=dict(task,title=title);alias.pop('task_title',None)
                keys.add(task_key(alias))
    return keys


def is_task(source):
    return source.get('source_kind') in ('opgave', 'case') or source.get('source_chapter') == 'powerpoint' or bool(source.get('error'))


# "… – Spørgsmål 3–4": the part of a list a later answer holds. "Lektier – spørgsmål" itself is the app's name for a whole list.
_PART=re.compile(r' – spørgsmål (?:\d+|[a-zæøå])(?:–(?:\d+|[a-zæøå]))?(?: \(\d+\))?$')


def task_family_key(task):
    origin,title=json.loads(task_key(task))
    return origin,_PART.sub('', title)


def question_units(task):
    if task.get('source_file') or task.get('file') or not (task.get('task_kind')=='module_questions' or re.search(r'spørgsmål|questions', task.get('title', ''), re.I)):return []
    from lectio_core.lessons.module_instructions import module_question_sections, normalized_inline_task
    sections=module_question_sections(task.get('text',''))
    # Legacy receipts may still contain several teacher headings. Scope them
    # before flattening, so question 1 in another chapter is never marked done.
    if len(sections)>1 or sections and sections[0]['question_scope']:
        return [unit for section in sections for unit in question_units(dict(task,text=section['text'],question_scope=section['question_scope'] or task.get('question_scope','')))]
    text = normalized_inline_task(task).get('text', '')
    starts = list(re.finditer(r'(?m)^([ \t]*)(\d+[.)])[ \t]+', text))
    if not starts:starts=list(re.finditer(r'(?m)^([ \t]*)([a-zæøå][.)])[ \t]+',text,re.I))
    if starts:
        indent=min(len(m[1].expandtabs()) for m in starts)
        starts=[m for m in starts if len(m[1].expandtabs())==indent]
    # "1. 2. 3." with nothing after them are answer lines under an unnumbered question
    # ("Find three examples …"), not questions: the task cannot be split by them.
    if any(not text[match.end():(starts[index+1].start() if index+1 < len(starts) else len(text))].strip() for index, match in enumerate(starts)):return []
    result = []
    for index, match in enumerate(starts):
        end = starts[index+1].start() if index+1 < len(starts) else len(text)
        body = text[match.end():end].strip()
        group=_PART.sub('', plain(task.get('title')))
        scope=plain(task.get('question_scope')) or group
        number=plain(match[2].rstrip('.)'))
        key = hashlib.sha256(json.dumps([scope,number],ensure_ascii=False).encode()).hexdigest()
        exact = hashlib.sha256(json.dumps([number,plain(body)],ensure_ascii=False).encode()).hexdigest()
        result.append(dict(key=key,exact_key=exact,scoped=bool(task.get('question_scope')),scope=scope,words=plain(body),text=text[match.start():end].strip(),number=match[2].rstrip('.)')))
    return result


def _new_questions(questions,answered):
    """The numbered questions no saved answer holds (both from question_units).

    A question is known by its number, so one the teacher only rewords is not asked again. Put in between, a new question
    takes a number that belonged to another one: when that one still stands in the list, it moved, and this one is new."""
    standing={(q['scope'],q['words']) for q in questions};held={(u['scope'],u['words']) for u in answered}
    exact={u['exact_key'] for u in answered};unscoped={u['exact_key'] for u in answered if not u['scoped']};result=[]
    for question in questions:
        before=[u for u in answered if u['key']==question['key']]
        if ((question['scope'],question['words']) in held or question['exact_key'] in (unscoped if question['scoped'] else exact)
                or any((u['scope'],u['words']) not in standing for u in before)):continue
        result.append(question)
    return result


# "Besvar disse spørgsmål til teksten:", "Besvar spørgsmålene." (with a page or a question of its own it is a task).
_LEADS_IN=re.compile(r'(?i):\s*$|^\W*(?:besvar|svar\s+på|answer)\s+(?:disse|følgende|nedenstående|spørgsmålene|these|the\s+(?:following|questions))\b[^\d?]*$')


def _new_lines(source,receipts):
    """(text, first place, last place) of what the teacher has added to a list without numbers since it was answered."""
    if source.get('task_kind')!='module_questions' or source.get('source_file'):return ()
    from lectio_core.answers.question_formatting import is_question_prompt
    from lectio_core.lessons.module_instructions import module_question_sections
    bare=lambda line:re.sub(r'^(?:[•●▪*-]|\d+[.)])\s*','',plain(line))
    mine=[r['task'] for r in receipts if task_family_key(r['task'])==task_family_key(source) and plain(r['task'].get('text'))]
    if not any(task_key(task)==task_key(source) for task in mine):return ()  # An old receipt without its text.
    held={bare(line) for task in mine for line in task['text'].splitlines()};lines=[line for line in source.get('text','').splitlines() if line.strip()]
    gone=held-{bare(line) for line in lines}
    # A line much like one that is gone is that one reworded: an edit is no new work.
    added=[line for line in lines if bare(line) not in held and not any(SequenceMatcher(None,bare(line),old).ratio()>=.6 for old in gone)]
    asked=[line for line in lines if module_question_sections(line) or is_question_prompt(line)]
    # Put over the questions already answered, a line that only leads to them asks for nothing new.
    leads=[line for line,below in zip(lines,lines[1:]) if _LEADS_IN.search(line) and below not in added]
    places=[n for n,line in enumerate(asked,1) if line in added and line not in leads]
    return ('\n'.join(added),str(places[0]),str(places[-1])) if places else ()


def pending_sources(sources, receipts, *, retry_incomplete=False):
    """Retain theory but select only tasks/questions absent from saved attempts."""
    if retry_incomplete:
        # A failed attempt is not completed work. Legacy receipts without an
        # explicit completion flag retain their existing protection.
        receipts=[r for r in receipts if r.get('complete') is not False]
    protected = {task_key(r['task']) for r in receipts}
    old_tasks=[json.loads(key) for key in protected]
    old_units=[u for r in receipts for u in question_units(r['task'])]
    result = []
    def part(source,text,first,last):
        chosen=copy.deepcopy(source);chosen['text']=text
        chosen['title']=title=source['title']+' – Spørgsmål '+first+('–'+last if last!=first else '');n=2
        if task_key(chosen)==task_key(source):return copy.deepcopy(source)  # "Opgave 1.2" is known by its number alone: a part would take the place of the whole answer.
        # The place can have been another added question's: that answer keeps its name.
        while task_key(chosen) in protected:chosen['title']=title+' ('+str(n)+')';n+=1
        return chosen
    for source in sources:
        if not is_task(source):result.append(copy.deepcopy(source));continue
        source_keys=task_identity_keys(source)
        questions = question_units(source)
        if questions:
            if source_keys & protected and any(task_key(r['task']) in source_keys and not question_units(r['task']) for r in receipts):continue
            remaining = _new_questions(questions,old_units)
            if not remaining:continue
            # With every question open the task stays whole: what stands before the first number belongs to it, and
            # "31. marts 2023" in an article under the real questions is no number at all.
            if len(remaining) == len(questions):result.append(copy.deepcopy(source))
            else:result.append(part(source,'\n\n'.join(q['text'] for q in remaining),remaining[0]['number'],remaining[-1]['number']))
        else:
            origin,title=json.loads(task_key(source))
            if source_keys & protected or any(title==old_title and (not origin or not old_origin) for old_origin,old_title in old_tasks):
                if added:=_new_lines(source,receipts):result.append(part(source,*added))
                continue
            result.append(copy.deepcopy(source))
    return result


def retire_error_only_receipts(item):
    """Retire receipts that a failed book-level lookup created by mistake."""
    receipts=item.get('task_receipts',[])
    retired=[r for r in receipts if not r.get('complete') and not r.get('missing') and not r.get('error') and not r.get('worksheet_files') and not r.get('excel_files')
        and not r.get('presentation_files') and not r.get('text') and not r.get('word')
        and not (r.get('task',{}).get('text') or '').strip() and not r.get('task',{}).get('source_file')
        and not r.get('task',{}).get('task_kind')]
    if not retired:return False
    item.setdefault('superseded_task_receipts',[]).extend(copy.deepcopy(retired))
    item['task_receipts']=[r for r in receipts if r not in retired]
    return True


def retire_reading_notes(item):
    """Retire every "Læsenoter" the app made itself; the feature is removed. Saved files stay on disk."""
    receipts=item.get('task_receipts',[])
    retired=[r for r in receipts if plain(r.get('task',{}).get('title'))=='læsenoter' and not r.get('task',{}).get('source_file')]
    if not retired:return False
    item.setdefault('superseded_task_receipts',[]).extend(dict(copy.deepcopy(r),retired_reason='reading_notes_removed') for r in retired)
    item['task_receipts']=[r for r in receipts if r not in retired]
    return True



def retire_covered_question_receipts(item,sources,*,completed_attempts):
    """Archive old failed fragments only when a current saved answer covers them.

    Question numbers alone are never evidence. Require the exact full wording,
    an unambiguous current assignment, and caller-verified saved files. An active
    assignment or a completed attempt is retained even when its wording overlaps.
    """
    current=[s for s in sources if is_task(s) and not (s.get('source_file') or s.get('file')) and question_units(s)]
    active={task_key(s) for s in current};eligible=[]
    for source in current:
        expected={u['exact_key'] for u in question_units(source)}
        for receipt in item.get('task_receipts',[]):
            task=receipt['task']
            paths=[receipt.get('word')]+[f.get('path') for f in receipt.get('excel_files',[])]
            if not receipt.get('complete') or not any((task_key(task),path) in completed_attempts for path in paths if path) or task_key(task)!=task_key(source):continue
            if task.get('question_scope') and source.get('question_scope') and task['question_scope']!=source['question_scope']:continue
            covered={u['exact_key'] for u in question_units(task)}
            if expected<=covered:eligible.append((source,covered))
    retired=[]
    for receipt in item.get('task_receipts',[]):
        task=receipt['task']
        if receipt.get('complete') is not False or task.get('source_file') or task_key(task) in active:continue
        units={u['exact_key'] for u in question_units(task)}
        matches={task_key(source) for source,covered in eligible if units and units<=covered
                 and not (task.get('question_scope') and source.get('question_scope') and task['question_scope']!=source['question_scope'])}
        if len(matches)==1:
            retired.append(dict(copy.deepcopy(receipt),retired_reason='covered_by_saved_question_answer',replacement_task_keys=sorted(matches)))
    if not retired:return False
    keys={task_key(r['task']) for r in retired}
    item.setdefault('superseded_task_receipts',[]).extend(retired)
    item['task_receipts']=[r for r in item['task_receipts'] if not (r.get('complete') is False and task_key(r['task']) in keys)]
    return True


def retire_regrouped_question_receipts(item,sources,*,completed_attempts):
    """The lesson's questions are now read as one list; the earlier split tasks that each held a part of it go away.

    An earlier reading of the lesson could cut one numbered list in two ("Lektier – spørgsmål" and a task named
    after a point in the middle). When the whole list is a current task with a saved answer, and an older inline
    task is no longer given by the lesson and holds only questions of that list, word for word, the older task is
    retired: it would otherwise stand beside the list as a second answer to the same questions. Its files stay on disk.
    """
    current=[s for s in sources if is_task(s) and s.get('task_kind')=='module_questions' and not (s.get('source_file') or s.get('file')) and question_units(s)]
    active={task_key(s) for s in current};whole=[]
    for source in current:
        receipt=next((r for r in item.get('task_receipts',[]) if r.get('complete') and task_key(r['task'])==task_key(source)),None)
        paths=[receipt.get('word')]+[f.get('path') for f in receipt.get('excel_files',[])] if receipt else []
        if any((task_key(source),path) in completed_attempts for path in paths if path):
            # What the answer itself holds: with questions the teacher added later, the answer to those is a task of its own.
            whole.append((source,{u['exact_key'] for u in question_units(receipt['task'])}))
    retired=[]
    for receipt in item.get('task_receipts',[]):
        task=receipt['task']
        if task.get('task_kind')!='module_questions' or task.get('source_file') or task.get('file') or task_key(task) in active:continue
        units={u['exact_key'] for u in question_units(task)}
        matches=[source for source,covered in whole if units and units<=covered and (task.get('section') or source.get('section'))==source.get('section')]
        if len(matches)==1:
            retired.append(dict(copy.deepcopy(receipt),retired_reason='regrouped_into_current_question_list',replacement_task_keys=[task_key(matches[0])]))
    if not retired:return False
    gone={task_key(r['task']) for r in retired}
    item.setdefault('superseded_task_receipts',[]).extend(retired)
    item['task_receipts']=[r for r in item['task_receipts'] if task_key(r['task']) not in gone]
    if item.get('task_sources'):item['task_sources']=[t for t in item['task_sources'] if task_key(t) not in gone]
    return True


def carry_renamed_question_receipts(item,sources):
    """The lesson's questions now carry the teacher's own heading as name ("Spørgsmål til teksten" instead of
    "Lektier – spørgsmål"). An answer saved under the earlier name is the answer to the same questions: it takes
    the new name, so the questions are not seen as unanswered and made once more. Its files stay where they are.

    Only when the questions are the same (the saved task holds nothing but questions of the current one), the
    current name has no saved answer of its own, and no current task still has the earlier name.
    """
    receipts=item.get('task_receipts') or []
    current={task_key(s) for s in sources if is_task(s)}
    renamed={}
    for source in sources:
        earlier=source.get('legacy_question_title')
        if not earlier or source.get('task_kind')!='module_questions' or source.get('source_file') or source.get('file') or plain(earlier)==plain(source.get('title')):continue
        new=task_key(source);old=task_key(dict(source,title=earlier))
        if old in current or any(task_key(r['task'])==new for r in receipts):continue
        units={u['exact_key'] for u in question_units(source)}
        for receipt in receipts:
            task=receipt['task']
            name=plain(task.get('title'))
            part=name.startswith(plain(earlier)+' – spørgsmål ')
            if task.get('source_file') or task.get('file') or not (name==plain(earlier) or part):continue
            if (task.get('section') or source.get('section'))!=source.get('section'):continue
            saved={u['exact_key'] for u in question_units(task)}
            # The whole list under the earlier name, or a part of it saved as a part ("… – Spørgsmål 3–4").
            if not (saved and (saved==units or part and saved<=units) or plain(task.get('text'))==plain(source.get('text'))):continue
            # "Lektier – spørgsmål – Spørgsmål 3–4" keeps the part it names. The earlier name matched by plain() (case
            # and spacing aside), so the part is what follows the shortest beginning of the saved title that matches so.
            saved_title=str(task.get('title') or '')
            cut=next((n for n in range(len(saved_title)+1) if plain(saved_title[:n])==plain(earlier)),len(saved_title))
            title=source['title']+saved_title[cut:].rstrip()
            renamed[task_key(task)]=title;receipt['task']=dict(task,title=title)
    if not renamed:return False
    if item.get('task_sources'):item['task_sources']=[dict(t,title=renamed[task_key(t)]) if task_key(t) in renamed else t for t in item['task_sources']]
    return True


# "lav … om" is two things in Danish, told apart by the verb's object. "om" as the particle after something made
# before ("lav det om", "lav besvarelsen om", "lav opgave 3 om igen") orders it made again; "om" as the preposition
# before a topic after an indefinite object ("lav en tidslinje om revolutionen") asks for something new. A thing the
# chat makes itself (the PowerPoint, the table, a quiz) is never the module's answers.
REDO_SKIP = r'(?:(?:lige|venligst|godt|gerne|hurtigt|bare|mig|os|for mig|til mig)\s+)*'
REDO_INDEFINITE = r'(?:(?:en|et|nogle|par|flere|mange|noget|lidt|ny|nyt|nye|anden|andet|andre|ekstra|kort|kortere|to|tre|fire|fem|seks|syv|otte|ni|ti)\b|\d+(?=\s+(?!om\b|igen\b)[a-zæøå]))'
REDO_DEFINITE = r'(?:det|den|dem|de|dette|denne|disse|alt|alle|hele|begge|resten|samme|første|sidste|min|mit|mine|din|dit|dine|vores|jeres|sin|sit|sine)\b'
REDO_ANSWER = r'(?:besvarels|svar|opgave|delopgave|opsætning|opgaveopsætning|spørgsmål|lektie|aflevering)\w*'
REDO_CHAT_THING = r'\b(?:dokument\w*|fil(?:en|er|erne)?|pow\w{0,3} ?-?point\w*|pptx?|præsentation\w*|slide\w*|dias\w*|regneark\w*|excel\w*|word\w*|ark(?:et|ene)?|tabel\w*|diagram\w*|tidslinje\w*|quiz\w*|resum[eé]\w*|noter\w*|mindmap\w*|flashcards?)\b'
REDO_PARTICLE = r'om(?=\s*(?:$|[.,!?;:)"]|(?:igen|så|og|til|på|i|med|fra|uden|efter|ved|nu|tak|venligst|please|helt|en gang)\b))'


def regeneration_requested(message):
    """Only the latest direct human instruction can request repeat generation."""
    text = plain(message)
    if re.search(r'\b(?:ikke|aldrig|undlad|uden at)\b', text):return False
    if re.match(r'^(?:hvad|hvorfor|hvordan|hvornår|hvilke|kan jeg|skal jeg|hvis)\b', text):return False
    text = re.sub(r'^(?:kan|vil) du (?:lige |venligst |godt )?', '', text)
    if re.match(r'^(?:(?:genlav|genskab|genberegn|regener[eé]r)\b|(?:opdat[eé]r)\s+(?:alle |mine |de |den |det )?(?:besvarels\w*|svar\w*|opgave\w*))', text):return True
    verb = re.match(r'^(?:lav|lave|gener[eé]r|skriv)\b\s*' + REDO_SKIP, text)
    if not verb or not re.search(r'\b(?:igen|om)\b', text[verb.end():verb.end() + 180]):return False
    rest = text[verb.end():]
    head = re.split(r'\b(?:om|igen)\b', rest, maxsplit=1)[0]  # the object: what stands before the first om/igen
    if re.search(REDO_CHAT_THING, head) and not re.search(r'\b' + REDO_ANSWER, head):return False
    if re.match(r'(?:om|igen)\b', rest):
        # No object: "lav om på …" and "skriv om igen" make again; "skriv om reklamen" writes about it.
        return bool(re.match(r'igen\b|' + REDO_PARTICLE, rest) or re.match(r'om\s+(?:' + REDO_ANSWER + r'|(?:det|den|dem|dette|disse|alt|alle|hele)(?=\s*(?:$|[.,!?;:]|(?:igen|så|og|til|på|i|hele)\b)))', rest))
    if re.match(REDO_INDEFINITE, rest):return False
    # The pronoun alone ("lav det om", "lav dem alle om igen"): what follows it stands where the particle stands.
    if re.fullmatch(r'(?:det|den|dem|dette|denne|disse|alt|alle)(?:\s+(?:hele|sammen|alle|lige|bare|venligst|godt))*\s*', head):return True
    # The module's answers by a definite name: "besvarelsen", "opgaven", "opgave 26.9", "alle opgaver", "min besvarelse", "b".
    if (re.search(r'\b' + REDO_ANSWER + r'(?:e?n|et|ne)\b|\b' + REDO_ANSWER + r'\s+(?:\d[\w.]*|[a-h])\b|^' + REDO_DEFINITE + r'(?:\s+\S+){0,2}?\s+' + REDO_ANSWER, head)
            or re.fullmatch(r'(?:\d+(?:\.\d+)*[a-h]?|[a-h])\s*', head)):return True
    # Anything else ("analysen", "svar på …", "det vigtigste", "din mening", "mindst 5 spørgsmål") is made again only
    # with the particle or "igen": "lav analysen om" is, "skriv din mening om reklamen" is not.
    return bool(re.search(r'\bigen\b', rest[:180]) or re.search(r'\b' + REDO_PARTICLE, rest[:180]))


def retire_reclassified_reading_receipts(item, sources):
    """Fresh discovery can identify an old guessed task as reading material.

    Only an explicit unfinished receipt with the exact same file/title moves
    to history. Completed work and unavailable/absent sources remain intact.
    """
    reading={task_key(s) for s in sources if not is_task(s) and s.get('source_file') and s.get('text','').strip()}
    assigned={task_key(s) for s in sources if is_task(s)}
    supporting_sections={(str(Path(s['source_file']).parent),plain(s['title'])) for s in sources
                         if s.get('task_kind')=='assignment_reference' and s.get('source_file') and s.get('text','').strip() and not s.get('error')}
    from lectio_core.tasks.material_assignments import document_assignment_plan
    from lectio_core.materials.topic_research import CLASSROOM_ONLY
    payload=item.get('observed_payload') or item.get('payload',{})
    guide_urls={link.get('url') for link in payload.get('links',[]) if not link.get('error') and document_assignment_plan(link)['role']=='guide'}
    from lectio_core.lessons.module_instructions import module_question_sections
    from lectio_core.answers.question_formatting import is_question_prompt
    def obsolete_context(task):
        if task.get('task_kind')=='material_assignment' and task.get('assignment_material_url') in guide_urls:return True
        if task.get('task_kind')=='resume' and CLASSROOM_ONLY.fullmatch(re.sub(r'(?i)^resumé\s*:\s*','',task.get('title',''))):return True
        return (task.get('task_kind')=='module_questions' and not task.get('source_file')
                and task.get('text','').strip() and not module_question_sections(task['text'])
                and not any(is_question_prompt(line) for line in task['text'].splitlines() if line.strip()))
    retired=[r for r in item.get('task_receipts',[]) if r.get('complete') is False
             and task_key(r['task']) not in assigned and (task_key(r['task']) in reading or obsolete_context(r['task'])
                 or r['task'].get('source_file') and (str(Path(r['task']['source_file']).parent),plain(r['task']['title'])) in supporting_sections)]
    if not retired:return False
    item.setdefault('superseded_task_receipts',[]).extend(dict(copy.deepcopy(r),retired_reason='reclassified_as_material') for r in retired)
    item['task_receipts']=[r for r in item['task_receipts'] if r not in retired]
    return True


def retire_reclassified_topic_receipts(item, sources):
    """A failed guessed summary must not block the newly identified real assignment."""
    current={task_key(s) for s in sources if is_task(s)}
    concrete=[s for s in sources if is_task(s) and s.get('task_kind')!='resume'
              and s.get('text','').strip() and not s.get('error')]
    if not concrete:return False
    retired=[r for r in item.get('task_receipts',[]) if r.get('complete') is False
             and r['task'].get('task_kind')=='resume' and not r['task'].get('source_file')
             and task_key(r['task']) not in current]
    if not retired:return False
    item.setdefault('superseded_task_receipts',[]).extend(dict(copy.deepcopy(r),retired_reason='reclassified_as_assigned_work') for r in retired)
    item['task_receipts']=[r for r in item['task_receipts'] if r not in retired]
    return True


def retire_outdated_receipts(item,sources,*,inline_title):
    """An unfinished task the lesson no longer gives goes away, with the gaps only it reported.

    It covers the teacher's rewritten message, a slide no longer read as a task and an exercise number
    that turned out to be a task already on the lesson. Worksheets and other material tasks are never touched.
    A paper handout ("27.29 Printes") is shown but never made, so an unmade "Opgave 27.29 not found" goes too.
    """
    active={task_key(s) for s in sources if is_task(s) and s.get('material_availability')!='awaiting_printed_material'}
    payload=item.get('observed_payload') or item.get('payload',{})
    instructions=plain(' '.join(str(payload.get(k,'')) for k in ('note','homework_text','other_text')))
    readable={plain(link.get('title')) for link in payload.get('links',[]) if not link.get('error')}
    retired=[]
    for receipt in item.get('task_receipts',[]):
        task=receipt['task'];title=task.get('title','');text=task.get('text','')
        if receipt.get('complete') is not False or task_key(task) in active:continue
        first=next((line for line in text.splitlines() if line.strip()),'')
        if ((title==inline_title and first and plain(first) not in instructions)
                or (task.get('task_kind')=='slide_assignment' and plain(task.get('slide_source_title')) in readable)
                or (not text.strip() and not task.get('source_file') and re.match(r'(?i)^(opgave|case)\s+\d+(?:\.\d+)+\s*$',title))):
            retired.append(receipt)
    if not retired:return False
    gone={task_key(receipt['task']) for receipt in retired}
    item['task_receipts']=[r for r in item['task_receipts'] if task_key(r['task']) not in gone]
    item.setdefault('superseded_task_receipts',[]).extend(retired)
    if item.get('task_sources'):item['task_sources']=[t for t in item['task_sources'] if task_key(t) not in gone]
    kept={gap for receipt in item['task_receipts'] for gap in receipt.get('missing',[])}
    reported={gap for receipt in retired for gap in receipt.get('missing',[])}-kept
    if reported:
        item['missing']=[gap for gap in item.get('missing',[]) if gap not in reported]
        # Done only when every task left is answered (as when a removed material takes its task along).
        if (item.get('status')=='missing' and not item['missing'] and not item.get('error') and item['task_receipts']
                and all(r.get('complete') for r in item['task_receipts'])):item['status']='done'
    return True


def retire_resolved_placeholder_receipts(item,sources,*,book_titles=()):
    """Archive failed generated placeholders only when fresh evidence replaces them."""
    concrete=[s for s in sources if is_task(s) and s.get('text','').strip() and not s.get('error')]
    if not concrete:return False
    active={task_key(s) for s in sources if is_task(s)}
    project_support={url for s in concrete if s.get('task_kind')=='project_formulation' for url in s.get('project_support_urls',[])}
    attached={s.get('source_file') for s in sources if s.get('attached_page_selection') and not s.get('error')}
    payload=item.get('observed_payload') or item.get('payload',{})
    instructions=plain(' '.join(str(payload.get(k,'')) for k in ('note','homework_text','other_text')))
    from lectio_core.books.book_hosts import is_book_url
    verified_books=[link for link in payload.get('links',[]) if is_book_url(link.get('url'))
                    and not link.get('error') and len(link.get('text','').split())>=80]
    known_titles={plain(title) for title in book_titles if title}
    retired=[]
    for receipt in item.get('task_receipts',[]):
        task=receipt['task'];title=task.get('title','');text=task.get('text','')
        if receipt.get('complete') is not False or task_key(task) in active:continue
        replace=False
        if not task.get('source_file'):
            if task.get('task_kind')=='material_assignment' and task.get('assignment_material_url') in project_support:replace=True
            if not text.strip() and (page_title:=re.search(r' · side ([\d, ]+)$',title)):
                from lectio_core.tasks.material_assignments import book_reference_text
                from lectio_core.books.printed_books import page_references
                numbers={int(n) for n in re.findall(r'\d+',page_title[1])}
                citations=[link for link in payload.get('links',[]) if re.search(r'(?i)\.pdf$',link.get('title',''))]
                if (not page_references(book_reference_text(payload)) and any(numbers==pages for link in citations for pages,_ in page_references(link['title']))):replace=True
            if (not text.strip() and plain(title) in known_titles and plain(title) not in instructions
                    and verified_books and all(plain(title) not in plain(link.get('title')) for link in verified_books)):
                replace=True  # Empty failed lookup in a different preferred book.
            if not text.strip() and plain(title) in known_titles and verified_books:
                from lectio_core.tasks.material_assignments import book_reference_text
                # A book name printed inside a verified support-link label is
                # not an outstanding exercise after fresh discovery found the
                # actual tasks. Preserve explicit teacher references in prose.
                actual_instruction=plain(book_reference_text(payload))
                if plain(title) not in actual_instruction and any(plain(title) in plain(link.get('title')) for link in verified_books):replace=True
            if not text.strip() and (reference:=re.match(r'(?i)^(opgave|case)\s+(\d+(?:\.\d+)+)\s*$',title)):
                identity=(reference[1].lower(),reference[2])
                candidates=[s for s in concrete if s.get('source_file') and (m:=re.match(r'(?i)^(opgave|case)\s+(\d+(?:\.\d+)+)(?![\d.])',s['title'])) and (m[1].lower(),m[2])==identity]
                replace=len(candidates)==1
            if not text.strip() and title=='Boghenvisning' and not any(s.get('error') for s in sources):replace=True
            if not text.strip() and title.startswith('Opgave fra '):
                origin=title[len('Opgave fra '):]
                replace=any(origin in s.get('notice','') or origin=='Modultekst' and s.get('task_kind')=='module_questions' for s in concrete)
                if origin=='Modultekst' and not replace:
                    from lectio_core.lessons.module_instructions import module_question_sections
                    payload=item.get('observed_payload') or item.get('payload',{})
                    questions=[section['text'] for key in ('note','homework_text','other_text') for section in module_question_sections(payload.get(key,''))]
                    replace=any(plain(question) in plain(s['text']) for question in questions for s in concrete)
                    if not replace:
                        # A bare failed lookup is superseded by the actual
                        # teacher presentation instructions from the same field.
                        replace=any(s.get('task_kind')=='module_presentation' for s in concrete)
            if title=='Opgave – Opgave':
                replace=any(s.get('task_kind')=='module_questions' and plain(s['text']) in plain(text) for s in concrete)
            if title.startswith('Opgave – ') and len(plain(text).split())>=20:
                replace=any(s.get('task_kind')=='material_assignment' and plain(title[9:]) in
                            {plain(s.get('title')),*(plain(a) for a in s.get('answer_heading_aliases',[]))}
                            and (plain(text) in plain(s['text']) or plain(s['text']) in plain(text)) for s in concrete)
            if task.get('task_kind')=='material_assignment' and task.get('assignment_material_url'):
                candidates=[s for s in concrete if s.get('assignment_material_url')==task['assignment_material_url']]
                replace=replace or len(candidates)==1 and plain(text)==plain(candidates[0].get('text'))
            if task.get('task_kind')=='module_questions' and text.strip():
                lines=[line.strip() for line in text.splitlines() if line.strip()]
                # Old numbered attachment labels and teacher summaries were
                # once mistaken for student questions. No actual prompt here.
                replace=replace or all(re.fullmatch(r'(?i).+\.(?:pdf|docx?|pptx?)',line)
                                       or re.match(r'(?i)^Tekst\s+\d+\s*:',line) and '?' not in line for line in lines)
            if task.get('task_kind')=='module_presentation':
                canonical=lambda value:' '.join(re.findall(r'\w+',value.casefold()))
                for source in concrete:
                    if source.get('source_chapter')!='powerpoint':continue
                    core=re.split(r'(?im)^Noter til slide\b',source.get('text',''))[0].strip()
                    if len(core)>150 and canonical(core) in canonical(text):replace=True
        elif attached and task.get('source_file') not in attached and task.get('source_pages') and plain(task.get('exercise_title'))=='spørgsmål':
            replace=True  # Wrong library-page questions for an explicitly attached PDF.
        if replace:retired.append(dict(copy.deepcopy(receipt),retired_reason='resolved_generated_placeholder'))
    if not retired:return False
    keys={task_key(r['task']) for r in retired}
    item.setdefault('superseded_task_receipts',[]).extend(retired)
    item['task_receipts']=[r for r in item['task_receipts'] if not (r.get('complete') is False and task_key(r['task']) in keys)]
    return True
