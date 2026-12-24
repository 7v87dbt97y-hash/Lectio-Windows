"""A teacher may name a book exercise by its number alone: "Vi retter 21.5 (Rema)".

The verb says it is an exercise: one corrects, makes, solves or answers an exercise,
not a book section. The number is then read as if the teacher had written "opgave 21.5",
so every later step (book lookup, task list, missing-material check) sees the same thing.
"""
import re

# Verbs whose object is an exercise. "Læs 21.5" is a section and "videre med 21.5" may be either: both stay as they are.
_VERB=(r'(?:ret(?:te|ter|tes|tet)?|lav(?:e|er|es|et)?|løs(?:e|er|es|t)?|regn(?:e|er|es|et)?|besvar(?:e|er|es|et)?'
       r'|færdiggør(?:e|es)?|gennemregn(?:e|er|es|et)?)')
# "I dag retter vi lige 21.5": small words between the verb and the number.
_FILLER=r'(?:[ \t]+(?:vi|i|lige|først|også|nu|så|sammen|derefter|videre|færdig))*'
# A dotted number with two parts. Three parts are a book section or a date ("14.11.2026"),
# and a number with a unit ("2.5 timer", "3.5 %") is an amount.
_NUMBER=(r'(?=\d{1,3}\.\d{1,3}(?![\d]|\.\d)'
         r'(?![ \t]*(?:%|kr\b|km\b|mio\b|mia\b|timer?\b|min(?:utter)?\b|sider?\b|uger?\b|dage?\b|gange?\b|stk\b)))')
_BARE=re.compile(r'(?i)(?<![\w.])('+_VERB+_FILLER+r')[ \t]*:?[ \t]+'+_NUMBER)


# "Løs opgaven 17.1 BOLD Drinks", "opgaverne 3.1 og 3.2", "casen 18.2": the definite form names the same exercise.
_DEFINITE=re.compile(r'(?i)\b(?:(opgave)(n|rne)|(case)(?:n|ne|rne|sne))(?=[ \t]*:?[ \t]*\d+\.\d)')


# "Vi laver følgende opgaver i modulet:" over a list of numbers, one per line: the header says each number is an
# exercise. The header names exercises (or cases) and ends with a colon; a number in it ("Opgave 3.1:") makes it an
# exercise of its own, not a list header.
_LIST_HEADER=re.compile(r'(?i)\b(?:opg(?:ave(?:r|rne)?)?\.?|(cases?|casene))(?![\wæøå])(?:(?!\d+\.\d)[^\n:]){0,60}:[ \t]*$')
# One list row: the number first (after a bullet), then at most a short note ("28.15 – sammen (TDC)", "28.10 (Egen
# eller ekstern)"). A question is the teacher's own task, and a second number after a dash is a clock time or a range.
# A link's name is no row either: "31.5 Prisoptimering | Virksomhedsøkonomi" after the note's last exercise.
_LIST_ROW=re.compile(r'^([ \t]*(?:[-•*▪●][ \t]*)?)'+_NUMBER+r'(\d{1,3}\.\d{1,3})(?!\d)(?![ \t]*[-–—][ \t]*\d)([^\n?|]{0,80})$')


def _list_rows(text):
    """Number every row of a list under an exercise header; the list ends at the first line that is no row."""
    lines=text.split('\n');kind=None
    for i,line in enumerate(lines):
        bare=line.rstrip('\r')
        if kind:
            row=_LIST_ROW.match(bare)
            if row and len(re.findall(r'\w+',row[3]))<=10:
                # Lectio's "\r\n" stays: only the word is added.
                lines[i]=row[1]+kind+' '+line[len(row[1]):];continue
            if not bare.strip():continue
            kind=None
        header=_LIST_HEADER.search(bare)
        if header:kind='case' if header[1] else 'opgave'
    return '\n'.join(lines)


# "Lav case 22,3", "opgave 21,5 og 21,7": a comma typed for the dot. Exercises are listed upwards, so a falling pair is
# one number; "opgave 1,3,5", "opgave 3,12" and "opgave 5,3 og 2" stay lists.
_PAIR=r'\d{1,3},\d{1,2}(?!\d|[.,]\d|[ \t]*%)'
_COMMA=re.compile(r'(?i)\b((?:opg(?:ave(?:n|r|rne)?)?\.?|case(?:s|n|ne|rne|sne)?)[ \t]*:?[ \t]*)('+_PAIR+r'(?:[ \t]*(?:og|&|\+|[-–—])[ \t]*'+_PAIR+r')*)(?![ \t]*(?:og\b|[,&+–—-])[ \t]*\d)')


def _dotted(match):
    pairs=re.findall(r'(\d+),(\d+)',match[2])
    return match[1]+(match[2].replace(',','.') if all(int(a)>int(b) for a,b in pairs) else match[2])


def name_bare_exercises(text):
    """One spelling for the teacher's exercise references, in lesson text and in slides and documents.

    "Vi retter 21.5 (Rema)" -> "Vi retter opgave 21.5 (Rema)"; "Løs opgaven 17.1" -> "Løs opgave 17.1".
    "Vi laver følgende opgaver i modulet:\n28.15 (TDC)" -> "…\nopgave 28.15 (TDC)".
    "Lav case 22,3" -> "Lav case 22.3".
    Text that already says "opgave 21.5" is unchanged, and so is "ill. 17.3" or "figur 17.3": no exercise.
    """
    text=_COMMA.sub(_dotted,str(text or ''))
    text=_DEFINITE.sub(lambda m:(m[1]+('r' if m[2].lower()=='rne' else '')) if m[1] else m[3],text)
    return _list_rows(_BARE.sub(r'\1 opgave ',text))


# "opgave 23.4 b) og 23.5", "opg 15.6 (Salling), 15.7 (Bilka)", "opgave 3.2, 3.3, og 3.4": the list goes on after a part,
# a name or a second "and". Two decimals at most: "opgave 3.2 Bageren, 12.500 kunder" is an amount.
_WORD=r'\b(opg(?:ave(?:r)?)?\.?|cases?)'
_ONE=r'\d{1,3}\.\d{1,3}(?!\d|\.\d)'
_ITEM=r'(?:\([^()\n]{1,60}\)|(?-i:[a-zæøå])\)?(?![\wæøå]))'
_QUESTION=r'(?:\d{1,2}|[a-zæøå])\)?(?![\wæøå]|\.\d)'
_BESIDE=(r'(?:[ \t]*'+_ITEM+r'(?:[ \t]*(?:[-–—+,&]|og)[ \t]*'+_ITEM+r')*|(?:[ \t]+(?-i:[A-ZÆØÅ])[\w\'’&-]*){1,4}'
         r'|[ \t]*(?:spørgsmål|spm|spg)\.?[ \t]*'+_QUESTION+r'(?:[ \t]*(?:[-–—+,&]|og)[ \t]*'+_QUESTION+r')*)')
_AND=r'[ \t]*(?:[,;/&+]|\b(?:og|samt|eller)\b)(?:[ \t]*\b(?:og|samt|eller)\b)?[ \t]*'
_OTHER_AND=r'[ \t]*(?:[;/]|\b(?:samt|eller)\b|,[ \t]*(?:og|samt|eller)\b|(?:og|[,&+])[ \t]*(?=\())[ \t]*'
_LISTED=re.compile(r'(?i)('+_WORD+r'[ \t]*:?[ \t]*'+_ONE+r'(?:[ \t]*(?:og|[-–—,&+])[ \t]*'+_ONE+r')*(?:'+_BESIDE+_AND+r'|'+_OTHER_AND+r')\(?)'
                   +_NUMBER+r'(?=\d+\.\d{1,2}(?!\d))')
_CASES=re.compile(r'(?i)\bcases?[ \t]*:?[ \t]*('+_ONE+r'(?:[ \t]*(?:og|[-–—,&+])[ \t]*'+_ONE+r')+)')
_UNTIL=re.compile(r'(?i)('+_WORD+r'[ \t]*:?[ \t]*(\d{1,3})\.(\d{1,2}))[ \t]+til[ \t]+(?=(\d{1,3})\.(\d{1,2})(?!\d|\.\d))')


def _named_cases(match):
    named=[]
    for first,last in re.findall(r'(\d+\.\d+)(?:[ \t]*[-–—][ \t]*(\d+\.\d+))?',match[1]):
        (chapter,a),(other,b)=(map(int,number.split('.')) for number in (first,last or first))
        if chapter!=other or not 0<=b-a<=20:return match[0]  # "case 3.4-4.1" stays the unclear range it is.
        named.extend(f'case {chapter}.{n}' for n in range(a,b+1))
    return ' og '.join(named)


def name_listed_exercises(text):
    """The teacher's list with the word before every number, for the readers of numbers (the lesson's text is unchanged).

    "Lav opgave 23.4 b) og 23.5" -> "Lav opgave 23.4 b) og opgave 23.5"; "opgave 3.1 til 3.4" -> "opgave 3.1-3.4".
    "Lav case 23.1 og 23.2" -> "Lav case 23.1 og case 23.2": the book has an "Opgave 23.2" too.
    """
    text=re.sub(r'(?i)'+_WORD+r'[ \t]+(?:nr|nummer)\.?[ \t]*(?=\d{1,3}\.\d)',r'\1 ',str(text or ''))
    text=_UNTIL.sub(lambda m:m[1]+'-' if m[3]==m[5] and 0<int(m[6])-int(m[4])<=20 else m[0],text)
    before=None
    while before!=text:
        # Each turn names one more number of every list, so it ends with the last one.
        before=text;text=_LISTED.sub(lambda m:m[1]+('case ' if m[2].lower().startswith('case') else 'opgave '),text)
    return _CASES.sub(_named_cases,text)
