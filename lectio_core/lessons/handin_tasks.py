"""Link a lesson to the Lectio hand-in it prepares, so the hand-in's own task text is used.

A teacher often writes "TIL OPGAVE 3: EMAIL" or "de emner I skal arbejde med i jeres
aflevering" in a lesson, while the actual task text lives in Lectio's Opgaver page.
"""
import re
from datetime import date, datetime

_MENTION=re.compile(r'(?i)\b(?:aflevering\w*|afleverings\w*|written assignment|delopgave\w*|delprøve\w*|hand-?in|skriftlig(?:e)? opgave\w*)\b')
_HOLD=re.compile(r'-\s*(\d+[A-ZÆØÅ]+\s+[A-ZÆØÅa-zæøå]{2,4})\s*•')
_GENERIC={'opgave','opgaver','aflevering','afleveringen','assignment','upload','here','your','jeres','eller','the','and','til'}
WINDOW_DAYS=21


def module_hold(module):
    found=_HOLD.search(str(module.get('title','')))
    return found[1] if found else ''


def module_text(module):
    teacher='\n'.join(str(module.get(k) or '') for k in ('note','homework_text','other_text'))
    # Teacher slides and documents attached to the lesson also name the hand-in.
    files='\n'.join(str(l.get('text') or '')[:20000] for l in module.get('links',[])
                    if re.search(r'(?i)\.(?:pptx?|docx?|pdf)\b',str(l.get('title',''))) and not l.get('error'))
    return teacher,files


def _deadline(row):
    try:return datetime.fromisoformat(str(row.get('deadline_iso') or '')).date()
    except ValueError:return None


def _words(text):
    return {w for w in re.findall(r'[0-9a-zæøå]+(?:-[0-9a-zæøå]+)?',str(text).casefold()) if (len(w)>=4 or '-' in w or w.isdigit()) and w not in _GENERIC}


def matching_handin(module,rows):
    """The one hand-in of the same class, due within three weeks after a lesson that mentions it."""
    hold=module_hold(module);teacher,files=module_text(module)
    try:lesson=date.fromisoformat(str(module.get('module_date') or ''))
    except ValueError:return None
    if not hold or not (_MENTION.search(teacher) or _MENTION.search(files)):return None
    unique={str(r.get('id')):r for r in rows if r.get('id')}
    candidates=[r for r in unique.values() if str(r.get('subject','')).strip()==hold
                and (due:=_deadline(r)) and 0<=(due-lesson).days<=WINDOW_DAYS]
    if len(candidates)<=1:return candidates[0] if candidates else None
    words=_words(teacher+'\n'+files)
    scored=sorted(((len(_words(r.get('title',''))&words),r) for r in candidates),key=lambda x:-x[0])
    # Several hand-ins in the window: only a clear title match decides, never a guess.
    if scored[0][0]>0 and scored[0][0]>scored[1][0]:return scored[0][1]
    return None


def handin_text(row,detail):
    """Readable task description from the hand-in's own page."""
    note=str((detail or {}).get('note') or row.get('note') or '').strip()
    lines=['Lectio-aflevering: '+str((detail or {}).get('title') or row.get('title','')).strip(),
           'Hold: '+str(row.get('subject','')),'Afleveringsfrist: '+str((detail or {}).get('deadline') or row.get('deadline',''))]
    if note:lines+=['','Opgavenote fra læreren:',note]
    return '\n'.join(lines)


def handin_links(detail,note=''):
    """Task files on the hand-in page and plain web links in its note."""
    files=[dict(title=f.get('name') or 'Opgavebeskrivelse',url=f['url']) for f in (detail or {}).get('files',[]) if f.get('url')]
    seen={f['url'] for f in files}
    for url in re.findall(r'https?://[^\s<>"\')]+',str(note or '')):
        url=url.rstrip('.,;')
        from lectio_core.lectio.reading_policy import refused
        if refused(url,resolve=False):continue  # Never this Mac, the local network or Lectio's log-out page.
        if url not in seen:seen.add(url);files.append(dict(title=url,url=url))
    return files
