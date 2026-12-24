"""A number alone in the teacher's text, when the subject's own book says that it is an exercise.

3I VØ, 18/12 2026: "Fremlæggelser", and under it "28.15 – sammen (TDC)", "28.16 (TDC)", "28.10 (Egen eller ekstern)".
No word says what the numbers are, so the lesson had no tasks; the same list under "Vi laver følgende opgaver i
modulet:" (1/12) had five. The words around it cannot decide it: a column of numbers is just as often a timetable
("9.30 Gruppe 4"), dates or sections to read. The book can: it has an "Opgave 28.15" and no section 28.15.

number_lists finds the numbers no word names. The book lookup (IbogConnection.exercises_by_number) asks the book with
book_says and marks the links it finds with the teacher's number. From then on with_book_numbers gives the lesson's
text to every step that reads it as if the teacher had written "opgave 28.15 – sammen (TDC)".
"""
import re

from lectio_core.tasks.bare_exercise_numbers import name_bare_exercises
from lectio_core.tasks.named_sections import _KEYWORD, carries_name

# What the book lookup reads. Not the title: its "5.28" is the room.
FIELDS=('note','homework_text')

# Two parts, as an exercise is numbered: three parts are a section or a date, and a number with a unit is an amount.
_NUMBER=re.compile(r'(?i)(?<![\w.,§])\d{1,2}\.\d{1,2}(?!\d|\.\d|[ \t]*(?:%|‰|°|(?:kr|pct|procent|euro|dollars?|mio|mia|km|cm|mm|kg|liter'
                   r'|timer?|min(?:utter)?|sek(?:under)?|sider?|uger?|dage?|år|gange?|stk)\b))')
# A word that says what the number is, besides _KEYWORD's: "øvelse 2.1 + 2.2", "lokale 2.05", "sammen med 1.8".
_NAMED=re.compile(r'(?i)\b(?:øvelse\w*|lokale\w*|rum|formel|formler|kilde\w*|trin|version|aktivitet|spørgsmål|spm|punkt|regel|lektion|klasse|hold|sammen\s+med)'
                  r'\.?[ \t]*:?[ \t]*(?:\d+(?:\.\d+)*[ \t]*(?:,|og|&|\+|[-–—])[ \t]*)*$')
# "Vi arbejder med 4.11", "Opsamling på 28.9", "Fremlæggelse af 12.10": one works with an exercise, not with a date
# or a clock time.
_WORKED_WITH=re.compile(r'(?i)\b(?:(?:arbejd\w*|fortsæt\w*|videre|færdig\w*|start\w*|begynd\w*|i\s+gang|opsamling\w*|op|kig\w*|ser|øver?)\b[^.:!?\n]{0,30}?\b(?:med|på)'
                        r'|(?:gennemgang\w*|fremlæg\w*|præsentation\w*)\b[^.:!?\n]{0,30}?\baf)[ \t]+$')
# "Vi er i 4.24 i dag": the rooms are written like this.
_IN_ROOM=re.compile(r'(?i)\bi[ \t]+$')
_ROOM=re.compile(r'\d\.\d\d')
# The name of a link or a file, or an address, is not the teacher's words.
_NO_WORDS=re.compile(r'(?i)\||://|\.(?:docx?|pdf|pptx?|xlsx?|odt|rtf|txt|mp[34]|m4a)\b')
_BULLET=re.compile(r'[ \t]*(?:[-–•*▪●][ \t]*)?')
_JOINED=re.compile(r'(?i)[ \t]*(?:,(?:[ \t]*og)?|og|&|\+|[-–—])[ \t]*')


def _spelled(number):
    """'28.09' and '28.9' are the same exercise."""
    return '.'.join(str(int(piece)) for piece in number.split('.'))


def _labels(item):
    """The lines that are the names of links and files, and the room in the lesson's title."""
    from lectio_core.tasks.material_assignments import material_labels,plain
    return material_labels(item)|{plain(line) for line in item.get('link_lines') or []}|set(re.findall(r'(?<![\w.])\d\.\d\d(?![\w]|\.\d)',str(item.get('title') or '')))


def _lists(text,labels):
    """The lists of numbers no word names: each number as (number, where it stands, where it ends, what follows it), and how the list stands.

    Rows that begin with a number are one list, also with Lectio's blank lines between them; the numbers inside another
    line are one. A row with a question or a whole sentence is the teacher's own numbered text, not a reference."""
    from lectio_core.tasks.material_assignments import plain
    def unnamed(line,number):
        before=line[:number.start()]
        return not (_KEYWORD.search(before) or _NAMED.search(before) or number[0] in labels or _ROOM.fullmatch(number[0]) and _IN_ROOM.search(before))
    lists=[];rows=None;place=0
    for line in text.split('\n'):
        start=place;place+=len(line)+1
        if not line.strip():continue
        found=[] if _NO_WORDS.search(line) or plain(line) in labels else [m for m in _NUMBER.finditer(line) if unnamed(line,m)]
        row=bool(found) and found[0].start()==_BULLET.match(line).end()
        if row and ('?' in line or len(re.findall(r'[^\W\d_]+',line))>10):found=[]
        if not found:rows=None;continue
        ends=[m.start() for m in found[1:]]+[len(line)]
        numbers=[(m[0],start+m.start(),start+m.end(),line[m.end():end].strip()) for m,end in zip(found,ends)]
        if row and rows is not None:rows['numbers']+=numbers;rows['lines']+=1;continue
        lists.append(dict(numbers=numbers,lines=1,worked_with=bool(_WORKED_WITH.search(line[:found[0].start()]))))
        rows=lists[-1] if row else None
    return lists


def _time(number):
    """12.25 can be a clock time, 28.15 and 4.11 cannot."""
    hour,minutes=number.split('.')
    return 6<=int(hour)<=23 and len(minutes)==2 and int(minutes)<60


def _date(number):
    """28.10 can be a date, 28.15 cannot."""
    day,month=map(int,number.split('.'))
    return 1<=day<=31 and 1<=month<=12


SURE,MAYBE,NO=2,1,0


def _standing(entry):
    """SURE: the numbers can be exercises, so the book is asked. NO: they are more likely clock times, dates, classes or
    whole numbers, and that the book has an exercise with that number says nothing. MAYBE: one number that could be a
    date ("Husk 28.10"); it goes with the exercises beside it."""
    typed=[number[0] for number in entry['numbers']];pairs=[tuple(map(int,number.split('.'))) for number in typed]
    if any(not b for _,b in pairs):return NO  # "11.00"
    if entry['worked_with'] or not all(_time(number) or _date(number) for number in typed):return SURE
    if len(pairs)==1:return NO if _time(typed[0]) else MAYBE
    # "1.2 og 1.8 mødes i auditoriet": two classes of the first year.
    if entry['lines']==1 and all(a<=3 for a,_ in pairs):return NO
    steps=list(zip(pairs,pairs[1:]))
    # A timetable goes forward, five minutes or more at a time, and one group starts when the other ends; exercises in
    # one chapter are 12.10, 12.11, 12.14.
    if all(map(_time,typed)) and all((ahead:=c*60+d-a*60-b)==0 or ahead>=5 for (a,b),(c,d) in steps):return NO
    # Dates go forward from one day to another, not months at a time: 28.9, 28.10, 28.11 are no dates.
    return NO if all(map(_date,typed)) and all(a!=c and 0<d*31+c-b*31-a<=31 for (a,b),(c,d) in steps) else SURE


def _found(item):
    """The lesson's lists of unnamed numbers that may be exercises, with how they stand."""
    labels=_labels(item) if any(item.get(field) for field in FIELDS) else set()
    lists=[entry for field in FIELDS for entry in _lists(name_bare_exercises(item.get(field)).replace('\r',''),labels)]
    return [(entry,standing) for entry in lists if (standing:=_standing(entry))]


def number_lists(item):
    """The numbers in the teacher's text that only the book can place, list by list. Empty for nearly every lesson."""
    return [[_spelled(number[0]) for number in entry['numbers']] for entry,standing in _found(item) if standing==SURE]


def _exercise(number,entries):
    """'opgave' or 'case' when the book has the number as one: under its own title, or in the range of an exercise page."""
    from lectio_core.books.ibog_connection import exercise_range_holds
    own=re.compile(r'(?i)^\s*(?:interaktiv\s+)?(opg(?:ave)?\.?|exercise|task|case)\s*'+re.escape(number)+r'(?!\d|\.\d)')
    kinds=[match[1].casefold() for entry in entries if (match:=own.match(str(entry.get('title') or '')))]
    if kinds:return 'case' if set(kinds)=={'case'} else 'opgave'
    return 'opgave' if any(exercise_range_holds(entry.get('title'),number) for entry in entries) else ''


def _section(number,entries):
    """The title of the book's section with that number ('' when it has none)."""
    own=re.compile(r'(?i)^\s*(?:(?:kap(?:itel)?\.?|afsnit|chapter)\s*)?'+re.escape(number)+r'(?!\d|\.\d)(?:[.)\s:–—-]|$)')
    return next((str(entry['title']) for entry in entries if own.match(str(entry.get('title') or ''))),'')


def book_says(item,entries,other_books=()):
    """({'28.15': 'opgave', …}, [numbers whose exercises the book's index has not come to yet]).

    A list is exercises when the book has every number as one, and at least one of them as nothing else. "28.4" beside
    "28.15" is then an exercise too, though there is a section 28.4. When most of the list is exercises beyond doubt, one
    the book does not have is a missing exercise. A list of numbers that are all sections stays as it is, and so does a
    row with the section's own name ("26.7 ABC-analyse")."""
    said={};unread=[];maybe=[]
    for entry,standing in _found(item):
        rows={_spelled(typed):note for typed,_,_,note in entry['numbers']}
        sections={number:_section(number,entries) or _section(number,other_books) for number in rows}
        kinds={number:_exercise(number,entries) for number,note in rows.items() if not (sections[number] and carries_name(sections[number],note))}
        only=[number for number in kinds if not sections[number]]
        if not only:continue
        beyond_doubt=[number for number in only if kinds[number] and not _time(number) and not _date(number)]
        if standing==MAYBE:maybe.append((kinds,only))
        elif all(kinds.values()):said.update(kinds)
        elif len(beyond_doubt)>1 and len(beyond_doubt)*2>len(kinds):said.update({number:kind or 'opgave' for number,kind in kinds.items()})
        else:unread+=[number for number,kind in kinds.items() if not kind]
    # "Husk 28.10" in a text whose 28.15 is an exercise: the same chapter, and in the book nothing but an exercise.
    chapters={number.split('.')[0] for number in said}
    for kinds,only in maybe:
        if all(kinds.values()) and {number.split('.')[0] for number in only}<=chapters:said.update(kinds)
    return said,list(dict.fromkeys(unread))


def _with_words(text,kinds,labels):
    """The text with "opgave " (or "case ") before each of the numbers, once for numbers written as one list."""
    text=name_bare_exercises(text)
    # Lectio's "\r\n" stays: the places are found in the text without it and moved back.
    places=[index for index,char in enumerate(text) if char!='\r'];plain_text=text.replace('\r','');words=[]
    for entry in _lists(plain_text,labels):
        if not _standing(entry):continue
        before=None
        for typed,start,end,_ in entry['numbers']:
            kind=kinds.get(_spelled(typed),'')
            if kind and not (before and before[0]==kind and _JOINED.fullmatch(plain_text[before[1]:start])):words.append((places[start],kind+' '))
            before=(kind,end) if kind else None
    for place,word in reversed(words):text=text[:place]+word+text[place:]
    return text


def with_book_numbers(item,kinds=None):
    """The lesson as if the teacher had written "opgave 28.15 (TDC)" where the text says "28.15 (TDC)".

    kinds: what book_says found. Without it, the lesson's own links say which numbers the book lookup found, and its
    notice "iBog: Opgave 28.17 er endnu ikke fundet …" which of them the book does not have."""
    if kinds is None:
        links=[link for link in item.get('links') or [] if isinstance(link,dict)]
        kinds={link['teacher_number']:'case' if re.match(r'(?i)\s*case\b',str(link.get('title') or '')) else 'opgave' for link in links if link.get('teacher_number')}
        if kinds:kinds.update({missing[1]:'opgave' for link in links if not link.get('url') and (missing:=re.match(r'iBog: Opgave (\d+\.\d+)\b',str(link.get('error') or '')))})
    if not kinds:return item
    labels=_labels(item)
    return dict(item,**{field:_with_words(item[field],kinds,labels) for field in FIELDS if item.get(field)})
