"""Small personal details only the student knows are fill-in lines, never a gap."""
import re

_DETAIL=re.compile(r'(?i)(arbejdet\s+(?:alene|sammen)|samarbejd|hvem\s+(?:eleven|du|man)\s+har\s+arbejdet|makker|gruppemedlem|gruppens?\s+(?:navn|nummer|medlemmer)|gruppenummer|elevens\s+(?:eget\s+)?navn|dit\s+(?:eget\s+)?navn|hvilken\s+klasse|klassebetegnelse)')
# Real activities must still be documented by the student and are never filled in.
_ACTIVITY=re.compile(r'(?i)(interview|undersøgelse|måling|forsøg|data|resultat|referat|besvarelse|tekst|materiale|opgaveformulering|fil|link|login|billede|figur)')
_FIELDS=(('samarbejd|arbejdet|makker|gruppemedlem|medlemmer','Samarbejde: [skriv navne, eller »alene«]'),
         ('gruppens?\\s+navn|gruppenummer|gruppens?\\s+nummer','Gruppe: [skriv gruppe]'),
         ('navn','Navn: [skriv dit navn]'),('klasse','Klasse: [skriv klasse]'))

def personal_detail(entry):
    text=str(entry or '')
    return bool(_DETAIL.search(text)) and not _ACTIVITY.search(_DETAIL.sub(' ',text))

_PAIR_TASK=re.compile(r'(?i)\b(?:parøvelse|pararbejde|interview\s+(?:din|jeres)\s+(?:makker|sidemand)|spørg\s+(?:din|jeres)\s+makker|pair\s*work|interview\s+your\s+partner|ask\s+your\s+partner|entrevista\s+a\s+tu\s+compañer[oa])\b')
_PARTNER_ANSWERS=re.compile(r'(?i)\b(?:makker\w*|sidemand\w*|partner\w*|compañer[oa]\w*)\b[^.;]{0,40}\bsvar\w*|\bsvar\w*\b[^.;]{0,40}\b(?:makker\w*|sidemand\w*|partner\w*)')


def partner_answers(entry,tasks_text):
    """A class pair exercise's partner answers only exist after the lesson."""
    return bool(_PAIR_TASK.search(tasks_text or '') and _PARTNER_ANSWERS.search(str(entry or '')))


# Work the class does by talking: exchanging questions with another pair, reading answers aloud.
_SPOKEN_TASK=re.compile(r'(?i)\b(?:parøvelse|pararbejde|makker\w*|sidemand\w*|højt\s+for|mundtlig\w*|pair\s*work|in\s+pairs|another\s+pair|partner|aloud|en\s+parejas?|compañer[oa]s?|en\s+voz\s+alta)\b')
_SPOKEN_GAP=re.compile(r'(?i)\b(?:mundtlig\w*|pararbejde\w*|parøvelse\w*|højtlæsning\w*|oplæsning\w*|læse\w*\s+(?:\w+\s+){0,3}højt)\b')
_NOT_DONE=re.compile(r'(?i)\b(?:ikke\s+(?:\w+\s+)?(?:dokumentere\w*|udfør\w*|gennemfør\w*|besvar\w*|lave\w*)|foregår|sker|skal\s+(?:\w+\s+){0,3}(?:gennemføres|udføres|laves|tages)|i\s+timen)\b')
# Something else is missing too, or the task wants the talk itself written down: then the note stays.
_MORE_THAN_TALK=re.compile(r'(?i)\b(?:interview\w*|undersøgelse\w*|måling\w*|forsøg\w*|data|resultat\w*|referat\w*|materiale\w*|artikel\w*|billede\w*|fil\w*|link\w*|video\w*|tekst|teksten|navn\w*|egen|eget|egne|kræver|læst|ligger\s+ikke|udfyld\w*)\b')
_TALK_WRITTEN_DOWN=re.compile(r'(?i)\b(?:referat\w*|referér|dokument[eé]r\w*|optag\b|optagelse\s+af\s+jeres|minutes|record\s+your|(?:write|summari[sz]e|note)\s+(?:down\s+)?(?:\w+\s+){0,3}(?:discussion|conversation|partner\S*|other\s+pair\S*))\b')


def spoken_work(entry,tasks_text):
    """A note that only says the class has not yet talked together: that happens in the lesson and is no gap."""
    text=str(entry or '')
    return bool(_SPOKEN_TASK.search(tasks_text or '') and _SPOKEN_GAP.search(text) and _NOT_DONE.search(text)
                and not _MORE_THAN_TALK.search(text) and not _TALK_WRITTEN_DOWN.search(tasks_text or ''))


def with_personal_fill_ins(result,tasks_text=''):
    """Turn missing entries about collaborators, own name, class or group into fill-in lines."""
    answer=str(result.get('answer') or '')
    spoken=[m for m in result.get('missing') or [] if spoken_work(m,tasks_text)]
    if spoken and answer.strip():
        result=dict(result,missing=[m for m in result['missing'] if m not in spoken])
        if not result['missing'] and result.get('status')=='missing':result['status']='done'
    partner=[m for m in result.get('missing') or [] if partner_answers(m,tasks_text)]
    if partner and answer.strip():
        lines='Makkerens svar: [udfyldes under parøvelsen i timen]'
        result=dict(result,missing=[m for m in result['missing'] if m not in partner],
                    answer=answer if lines.lower() in answer.lower() else lines+'\n\n'+answer)
        if not result['missing'] and result.get('status')=='missing':result['status']='done'
        answer=result['answer']
    details=[m for m in result.get('missing') or [] if personal_detail(m)]
    if not details or not answer.strip():return result
    lines=[]
    for entry in details:
        for pattern,line in _FIELDS:
            if re.search('(?i)'+pattern,entry) and line not in lines:lines.append(line);break
    lines=[line for line in lines if line.split(':')[0].lower()+':' not in answer.lower()]
    rest=[m for m in result['missing'] if m not in details]
    updated=dict(result,missing=rest,answer=('\n'.join(lines)+'\n\n'+answer) if lines else answer)
    if not rest and updated.get('status')=='missing':updated['status']='done'
    return updated
