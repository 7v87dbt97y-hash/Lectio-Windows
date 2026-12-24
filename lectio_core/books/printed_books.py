"""Resolve printed page references against the actual imported book sections."""
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path


def normalized(value):
    value=unicodedata.normalize('NFKD',str(value or '').casefold())
    return ' '.join(re.findall(r'\w+',''.join(c for c in value if not unicodedata.combining(c))))


@lru_cache(maxsize=32)
def _metadata(path, modified, size):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def number_references(text,word):
    result=set()
    for match in re.finditer(r'(?i)\b'+word+r'[ \t]*(\d+(?:\.\d+)*(?:(?:[ \t]*[-–—,/][ \t]*|[ \t]+(?:og|and|til|to)[ \t]+)\d+(?:\.\d+)*)*)',text):
        parts=list(re.finditer(r'\d+(?:\.\d+)*',match[1]))
        for i,part in enumerate(parts):
            value='.'.join(str(int(n)) for n in part[0].split('.'));result.add(value)
            if i and re.fullmatch(r'\s*(?:[-–—]|til|to)\s*',match[1][parts[i-1].end():part.start()]):
                first=parts[i-1][0]
                if '.' not in first and '.' not in value:
                    if not 0<=int(value)-int(first)<=100:raise ValueError('Opgaveintervallet er uklart.')
                    result.update(str(n) for n in range(int(first),int(value)+1))
                elif '.' in first and '.' in value:
                    start=first.split('.');end=value.split('.')
                    if start[:-1]!=end[:-1] or not 0<=int(end[-1])-int(start[-1])<=100:raise ValueError('Opgaveintervallet er uklart.')
                    prefix='.'.join(str(int(n)) for n in start[:-1])+'.'
                    result.update(prefix+str(n) for n in range(int(start[-1]),int(end[-1])+1))
    return result


def exercise_numbers(text):
    return number_references(text,r'(?:opgaver?(?:ne|n)?|opg\.?|øvelser?(?:ne|n)?|cases?|tasks?|exercises?|ejercicios?)')


def question_numbers(text):
    return number_references(text,r'(?:\w*spørgsmål(?:ene)?|questions?|preguntas?)')


def reference_kind(text,page_assignment=False):
    # On a printed exercise page, ordinary "answer the questions" assigns the
    # whole page. Only a named type, numbered selection or "only" narrows it.
    if re.search(r'(?i)\b(?:oversæt\w*|translate\w*|traduce)\b',text):return 'translation'
    if re.search(r'(?i)\bfrie\s+opgaver\b',text):return 'free'
    if re.search(r'(?i)\b(?:\w*spørgsmål\w*|questions?|preguntas?)\b',text):
        explicit=question_numbers(text) or re.search(r'(?i)\b(?:\w+spørgsmål\w*|spørgsmål(?:ene)?\s+til\s+teksten|(?:comprehension|text)\s+questions|questions?\s+(?:about|on)\s+the\s+text|(?:kun|udelukkende|only|just)\s+(?:(?:de|the)\s+)?(?:\w*spørgsmål\w*|questions?|preguntas?))\b',text)
        return 'questions' if not page_assignment or explicit else 'tasks'
    if exercise_numbers(text) or re.search(r'(?i)\b(?:opgave\w*|øvelse\w*|exercises?|tasks?)\b',text):return 'tasks'
    if page_assignment and re.search(r'(?i)\b(?:lav(?:er)?|løs(?:er)?|færdiggør|besvar(?:er)?|complete(?:s)?|solve(?:s)?|answer(?:s)?)\b',text):return 'tasks'
    return 'reading'


def theory_page_numbers(chapter):
    exercise_pages={e.get('source_page') for e in chapter.get('exercises',[])}
    pages=set(chapter.get('source_pages',[]))-exercise_pages
    for paragraph in chapter.get('paragraphs',[]):
        pages.update(paragraph.get('source_pages',[]))
        if paragraph.get('source_page') is not None:pages.add(paragraph['source_page'])
    return pages


def page_reference_details(text):
    pattern=r'(?i)\b(?:side(?:r|n|rne)?|s\.|pages?|pp?\.)\s*(\d{1,4}(?:(?:\s*[-–—]\s*|\s+(?:til|to)\s+|\s*[,+]\s*|\s+(?:og|and)\s+)\d{1,4})*)'
    result=[];matches=list(re.finditer(pattern,text));boundary=r'[+;\n]|\.(?=\s+[A-ZÆØÅ])'
    for position,match in enumerate(matches):
        numbers=list(re.finditer(r'\d+',match[1]));pages=set()
        for i,number in enumerate(numbers):
            current=int(number[0])
            if current<1:raise ValueError('Sidetal skal være større end nul.')
            if i and re.fullmatch(r'\s*(?:[-–—]|til|to)\s*',match[1][numbers[i-1].end():number.start()]):
                first=int(numbers[i-1][0])
                if not 0<=current-first<=200:raise ValueError('Sideintervallet er uklart. Angiv et stigende interval på højst 200 sider.')
                pages.update(range(first,current+1))
            else:pages.add(current)
        # Keep restrictions next to their own page reference, including a
        # trailing "kun opgave 2", without borrowing a later sentence's words.
        before=re.split(boundary,text[:match.start()])[-1]
        same_clause=position and not re.search(boundary,text[matches[position-1].end():match.start()])
        if same_clause:before=text[matches[position-1].end():match.start()]
        end=matches[position+1].start() if position+1<len(matches) else len(text)
        after=re.split(boundary,text[match.end():end],maxsplit=1)[0]
        next_action=r'(?:læs(?:er)?|genlæs(?:er)?|read(?:s|ing)?|lav(?:er)?|løs(?:er)?|besvar(?:er)?|svar(?:er)?|oversæt(?:ter)?|answer(?:s|ing)?|complete(?:s|d)?|translate(?:s|d)?)\b'
        if position+1<len(matches):next_action=r'(?:'+next_action+r'|(?:opgaver?(?:ne|n)?|opg\.|øvelser?(?:ne|n)?|questions?|exercises?|tasks?)\s*\d)'
        after=re.split(r'(?i)\b(?:og|and)\s+(?=(?:(?:vi|du|we|you)\s+)?'+next_action+r')',after,maxsplit=1)[0]
        context=before+' '+after;kind=reference_kind(context,page_assignment=True)
        if same_clause and kind=='reading' and not re.search(r'(?i)\b(?:læs|genlæs|read)\b',context):
            kind=result[-1][1];context=result[-1][2]+' '+context
        result.append((pages,kind,context))
    return result


def page_references(text):
    return [(pages,kind) for pages,kind,_ in page_reference_details(text)]

