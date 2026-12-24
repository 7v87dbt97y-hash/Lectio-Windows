"""Independent subanswers belong in the teacher's answer box when one is provided."""
import re


def multiline_questions(text):
    from lectio_core.worksheets.worksheet_rules import BULLET, subquestion_lead
    from lectio_core.answers.question_formatting import is_question_prompt
    lines=[line.strip() for line in text.splitlines() if line.strip()]
    if len(lines)<3 or not subquestion_lead(lines[0]):return []
    children=lines[1:]
    return children if all(BULLET.match(t) and is_question_prompt(re.sub(r'^\s*[-•*–]\s+','',t)) for t in children) else []


def box_subquestion_problems(slots, index, actions, missing):
    from lectio_core.worksheets.worksheet_rules import BULLET, subquestion_lead
    from lectio_core.answers.question_formatting import line_key
    parent=slots[index];children=[];boxes={};cursor=index+1
    if parent.get('subquestions'):
        children=[dict(id=parent['id'],text=text) for text in parent['subquestions']]
    else:
        if not subquestion_lead(parent['text']) or re.search(r'(?i)\b(?:data|oplysninger|tal|produkter|products)\b',parent['text']):return []
        while cursor<len(slots):
            child=slots[cursor]
            if child.get('place')!=parent.get('place') or not BULLET.match(child['text']):break
            children.append(child);cursor+=1
            if cursor<len(slots) and slots[cursor]['kind']=='boks':
                boxes[child['id']]=slots[cursor];cursor+=1
    if len(children)<2:return []
    shared=None
    if parent.get('subquestions') and cursor<len(slots) and slots[cursor]['kind']=='boks':shared=slots[cursor]
    elif len(boxes)==1 and children[-1]['id'] in boxes:shared=boxes.pop(children[-1]['id'])
    problems=[]
    if not parent.get('subquestions') and actions.get(parent['id'],('ingen',))[0]=='svar':
        problems.append(f'{parent["id"]}: skriv hvert undersvar på dets eget punkt; hovedlinjen er instruktion.')
    keys={line_key(c['text']) for c in children}
    def separate_answer(lines, child):
        lines=[t.strip() for t in lines or [] if t.strip()]
        positions=[i for i,t in enumerate(lines) if line_key(t.replace('**',''))==line_key(child['text'])]
        return len(positions)==1 and positions[0]+1<len(lines) and line_key(lines[positions[0]+1].replace('**','')) not in keys
    for child in children:
        mark=child['id'];box=shared or boxes.get(mark)
        if mark in missing or box and box['id'] in missing:continue
        kind,payload=actions.get(mark,('ingen',None))
        if box:
            box_kind,lines=actions.get(box['id'],('ingen',None))
            answered=box_kind=='celle' and bool(lines)
            if shared:
                answered=answered and separate_answer(lines,child)
            if kind not in ('ingen','instruktion') or not answered:
                problems.append(f'{mark}: underspørgsmålet skal have sit eget svar i lærerens boks {box["id"]}, med punktet gentaget før svaret ved fælles boks.')
        elif kind not in ('svar','marker','huller') or parent.get('subquestions') and not separate_answer(payload,child):
            problems.append(f'{mark}: underspørgsmålet skal have sit eget svar eller stå under mangler.')
    return problems
