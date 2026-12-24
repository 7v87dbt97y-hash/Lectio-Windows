"""Timetable activities without coursework never become automatic AI tasks."""
import re

from lectio_core.exams.exam_material import SKIP_REASON as EXAM_SKIP_REASON, is_exam_source, is_exam_text

_PROMPT=re.compile(r'(?i)\b(?:besvar|beregn|udregn|analys[eé]r|redegør|diskut[eé]r|vurd[eé]r|oversæt|sammenlign|answer|calculate|analyse|analyze|explain|translate)\b|\b(?:lav|løs|læs|read|do|complete)\s+(?:\w+\s+){0,3}(?:opgave|spørgsmål|øvelse|kapitel|afsnit|side|task|question|exercise|chapter|page)\b|\b(?:opg(?:ave)?\.?|case|exercise)\s*\d')
_SOCIAL=re.compile(r'(?i)\b(?:grill(?:hygge|fest|arrangement)?|klassefest|julehygge|sommerfest|fællesspisning|morgenmad|dimission|idrætsdag)\b')
_EXAM=re.compile(r'(?i)\b(?:eksamen|(?:mdt|mdl|mundtlig|skriftlig)\.?\s+eks\.)\b|\b(?:mdt|mdl)\.?\s+eks\.')
_LECTURE=re.compile(r'(?i)\b(?:foredrag|gæsteforelæsning|virksomhedsbesøg|besøg\s+hos|skoleforestilling|teaterforestilling)\b')
# A test taken in the lesson: the timetable says only "Prøve", or the teacher writes "Vi laver en prøve uden hjælpemidler".
# Preparing for a test, or getting it back, is ordinary work; "Goodness of fit-test" and "test for uafhængighed" are subject matter.
_TEST_TOPIC=re.compile(r'(?i)(?:skriftlig\s+|mundtlig\s+)?(?:prøve|test|delprøve|terminsprøve|årsprøve)(?:\s*\d+)?[.! ]*')
_TEST_NOTE=re.compile(r'(?i)\b(?:vi|i)\s+(?:laver|har|skal(?:\s+\w+){0,4}?\s+(?:lave|have|tage))\s+(?:en\s+|jeres\s+|den\s+)?(?:\w+\s+)?(?:prøve|test)\b(?!\s+(?:for|af|i)\b)|\bprøve\s+(?:uden|med)\s+hjælpemidler\b')
_TEST_WORK=re.compile(r'(?i)forbered|opfølgning|gennemgang|gennemgå|tilbage|retning|repeti|træning|øvelse|øv\s+dig|prøveeksamen')


def _class_test(item,topic,content,assigned):
    if assigned or item.get('links') or _TEST_WORK.search(topic+'\n'+content):return False
    return bool(_TEST_TOPIC.fullmatch(topic.strip()) or _TEST_NOTE.search(content))


# The team part of a timetable title for a whole year group: "3F div 3H div", "1.2 klassemodul", or Lectio's "..." for many teams.
_COMMON_TEAM=re.compile(r'(?i)(?:^| - )(?:\.\.\.|\S+ (?:div|klassemodul)(?: \S+ (?:div|klassemodul))*)(?: • | - |$)')
_ASSIGNED_FILE=re.compile(r'(?i)opgave|øvelse|arbejdsspørgsmål')


def _common_module(item,title,assigned):
    if str(item.get('subject') or '').strip() or not _COMMON_TEAM.search(title) or assigned:return False
    return not any(_ASSIGNED_FILE.search(str(link.get('title') or '')) for link in item.get('links') or [] if isinstance(link,dict))


def processing_skip_reason(item):
    title=str(item.get('title') or '');kind=str(item.get('activity_type') or '')
    # Nothing about an exam is handled: exams, mock exams, exam preparation and exam guides (exam_material.py).
    if kind.casefold() in {'eksamen','prøve','exam'} or _EXAM.search(title) or is_exam_text(title) or is_exam_text(item.get('topic')):
        return EXAM_SKIP_REASON
    # What the student found and asked to have made is made, whatever the lesson is called.
    if item.get('_student_finds'):return ''
    content='\n'.join(str(item.get(k) or '') for k in ('note','homework_text','other_text'))
    # A worksheet about a grill or preparation for an exam is still coursework.
    # A timetable label or a photograph alone never invents an assignment.
    assigned=bool(_PROMPT.search(content))
    topic=str(item.get('topic') or title.rsplit(' - ',1)[-1])
    if _SOCIAL.search(topic) and not assigned:return 'Arrangement uden en konkret opgave.'
    if _LECTURE.search(content+'\n'+topic) and not assigned and (item.get('sections_known') or content.strip()):
        return 'Foredrag eller besøg uden en konkret opgave.'
    if _class_test(item,topic,content,assigned):return 'Prøve i timen uden en opgave at besvare.'
    if _common_module(item,title,assigned):return 'Fællesmodul uden fag og uden en konkret opgave.'
    return ''


# "Kap. 20.4", "Kapitel 3 og 4", "Afsnit 2.1-2.3", "Chapter 5": the timetable topic names the reading itself.
_TOPIC_READING=re.compile(r'(?i)^(?:kap(?:itel|itlerne)?\.?|afsnit(?:tene)?|ch(?:apter)?\.?|s\.|sider?|siderne)\s*\d+(?:\.\d+)*'
                          r'(?:\s*(?:[-–]|til|og|&|,|\+)\s*\d+(?:\.\d+)*)*\.?(?:\s*[-–:]?\s*[^\n]{0,60})?$')


# The teacher's own text names a reading or exercise ("Læs kap. 21 i stedet", "s. 30-35", "opg 4.2").
_OWN_READING=re.compile(r'(?i)\b(?:kap(?:itel|itlerne)?|afsnit(?:tene)?|ch(?:apter)?|s|sider?|siderne|pages?|opg(?:ave|aver)?|case|øvelse|exercises?)\.?\s*\d')


def topic_reading(item):
    """The timetable topic as the lesson's reading, unless the teacher's own text names another one.

    "Kap 21.4" as the topic with the note "Vi starter med kontrakter og samarbejder" still reads 21.4;
    with "Læs kap. 21 i stedet" the teacher's text decides.
    """
    if str(item.get('homework_text') or '').strip():return ''
    if any(_OWN_READING.search(str(item.get(k) or '')) for k in ('note','other_text')):return ''
    title=str(item.get('title') or '')
    topic=' '.join(str(item.get('topic') or (title.rsplit(' - ',1)[-1] if title.count(' - ')>=2 else '')).split())
    return topic if len(topic)<=80 and _TOPIC_READING.match(topic) else ''


_GENERIC_TOPICS=re.compile(r'(?i)^(?:prøve|eksamen|eksamens\w*|terminsprøve|fravær|ekskursion|studietur|aflevering|evaluering|studietid|lektiecafé|lektiecafe|vejledning|projekt\w*|intro(?:duktion)?|opsamling|repetition|test|quiz|aflyst|ændret|fællestime|morgensamling|temadag|emnedag|ferie|fri|studiepraktik|praktik|velkommen\b.*|rep|dyst|introforløb|skriftlig dag)$')


def topic_term(item, subject=''):
    """A subject word written only as the timetable topic ("Melodik", "Sammenspil"), to look up in the
    subject's books. Not chapters (topic_reading), not the subject's own name and not lesson admin."""
    if any(str(item.get(k) or '').strip() for k in ('note','homework_text','other_text')):return ''
    title=str(item.get('title') or '')
    topic=' '.join(str(item.get('topic') or (title.rsplit(' - ',1)[-1] if title.count(' - ')>=2 else '')).split())
    if not topic or topic_reading(item) or _GENERIC_TOPICS.match(topic):return ''
    if subject and topic.casefold()==str(subject).casefold():return ''
    if not 3<=len(topic)<=40 or len(topic.split())>4 or not re.fullmatch(r"[\wÆØÅæøå' &-]+",topic) or re.search(r'\d',topic):return ''
    return topic


def processing_payload(item):
    # "Om Amalie Skram: https://…" typed as text is a link, also on a lesson saved before the rule.
    from lectio_core.lessons.teacher_text_links import with_teacher_text_links
    item=with_teacher_text_links(item)
    reading=topic_reading(item)
    if reading:item=dict(item,homework_text=reading,homework_from_schedule=True)
    reason=processing_skip_reason(item)
    # An exam document is shown only as a link, even when its title says nothing ("retteark Carlsberg.pptx").
    if any(isinstance(link,dict) and not link.get('exam') and is_exam_source(link) for link in item.get('links') or []):
        item=dict(item,links=[dict(link,exam=True) if isinstance(link,dict) and is_exam_source(link) else link for link in item['links']])
    # A Word reading lesson gets a short summary under its card, like a lesson PDF.
    from lectio_core.tasks.material_assignments import is_word_reading
    links=item.get('links') or []
    marked=[];changed=False
    for link in links:
        if isinstance(link,dict) and bool(link.get('reading_summary'))!=(reading:=is_word_reading(link)):
            link=dict(link,reading_summary=True) if reading else {k:v for k,v in link.items() if k!='reading_summary'};changed=True
        marked.append(link)
    if changed:item=dict(item,links=marked)
    # What the app shows as the teacher's text: without link titles and Lectio's placeholders (module_text.py).
    # The saved texts themselves stay as read, so the lesson's revision and its tasks do not change.
    from lectio_core.lessons.module_text import teacher_texts
    item=dict(item,teacher_texts=teacher_texts(item))
    # A note with nothing but exercise numbers has tasks once the subject's book has said what they are (numbers_in_book.py).
    numbers=any(isinstance(link,dict) and link.get('teacher_number') for link in item.get('links') or [])
    return dict(item,processing_skipped=bool(reason),processing_reason=reason,
                **({'has_academic_content':False} if reason else {'has_academic_content':True} if numbers else {}))
