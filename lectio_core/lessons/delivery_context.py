"""Teacher delivery instructions qualify source lookup; they never prove completion."""
import re
import unicodedata

# presentation_prep: the task is presented, so it is prepared, not made (tasks/presentation_prep.py).
TASK_DELIVERY_FIELDS = ('material_availability', 'delivery_context', 'class_presentation', 'presentation_format', 'presentation_prep')
_MARKER = re.compile(r'\b(?:udskrives|udskriv|udskrevet|printes|printet|udleveres|udleveret|skrives ud|på papir|papirkopi|printed handout|handed out)\b', re.I)
_NEGATED = re.compile(r'\b(?:ikke|aldrig|do not|don.t)\s+(?:\w+\s+){0,2}(?:udskriv\w*|print\w*|udlever\w*)\b|\b(?:udskriv\w*|print\w*|udlever\w*)\s+(?:dog\s+)?ikke\b|\budlever\w*\s+(?:digitalt|online|elektronisk|på Lectio)\b', re.I)


# "27.29 Printes", "Opgave 27.29 og 27.30 – udleveres": the teacher names book exercises by number alone.
_EXERCISE_NUMBER = r'\d{1,3}\.\d{1,3}[a-z]?'
_NUMBERED_TITLE = re.compile(r'(?i)^(?:opg(?:aver?|averne|aven)?\.?\s*)?(' + _EXERCISE_NUMBER + r'(?:\s*(?:,|og|&|\+|-|–|—)\s*' + _EXERCISE_NUMBER + r')*)$')


def normalized(text):
    return ' '.join(re.findall(r'[^\W_]+', unicodedata.normalize('NFC', str(text or '')).casefold()))


def exercise_number(text):
    """'27.06' and '27.6' are the same exercise: '27.6'. A letter after the number ('27.29a') belongs to that exercise."""
    match = re.match(r'\s*(\d+)\.(\d+)', str(text or ''))
    return f'{int(match[1])}.{int(match[2])}' if match else ''


def numbered_exercises(title):
    """'27.29' or 'Opgave 27.29 og 27.30' -> ['27.29', '27.30']; a range in one chapter ('27.29-27.31') is spelled out.
    Empty when the title is anything else than exercise numbers."""
    match = _NUMBERED_TITLE.match(str(title or '').strip())
    if not match: return []
    numbers = []
    parts = list(re.finditer(_EXERCISE_NUMBER, match[1], re.I))
    for index, part in enumerate(parts):
        current = exercise_number(part[0])
        between = match[1][parts[index-1].end():part.start()] if index else ''
        if index and re.fullmatch(r'\s*[-–—]\s*', between):
            (chapter, first), (other, last) = (map(int, numbers[-1].split('.')), map(int, current.split('.')))
            if chapter == other and 0 < last - first <= 50:
                numbers.extend(f'{chapter}.{n}' for n in range(first + 1, last))
        numbers.append(current)
    return list(dict.fromkeys(numbers))


def delivery_contexts(item):
    result = []
    for field in ('note', 'homework_text', 'other_text'):
        for block in re.split(r'\n\s*\n', str(item.get(field) or '')):
            previous = ''
            for raw in block.splitlines():
                line = raw.strip().lstrip('• ').strip()
                marker = _MARKER.search(line)
                if not marker or _NEGATED.search(line):
                    if line: previous = line
                    continue
                before = line[:marker.start()].strip(' -–—:;')
                if before.endswith('('):before=before[:-1].rstrip(' -–—:;')
                after = line[marker.end():].strip(' -–—:;')
                title = before or (after if re.search(r'\b(?:case|opgave|worksheet|exercise|guide)\b', after, re.I) else previous)
                if not title: continue
                title = re.sub(r'\s*(?:skal|bør|skal også)\s*$', '', title, flags=re.I).strip()
                kind = 'printed' if re.search(r'print|skriv|skrev|papir', marker[0], re.I) else 'handout'
                numbers = numbered_exercises(title)
                if numbers:
                    # "27.29 Printes": each exercise is the teacher's paper handout, one task per number.
                    for number in numbers:
                        context = dict(kind=kind, role='task', title='Opgave '+number, target=normalized(number), exercise=number,
                                       instruction=line, field=field, marker=marker[0])
                        if context not in result: result.append(context)
                    previous = title
                    continue
                role = 'guide' if re.search(r'\b(?:skriveguide|writing guide|vejledning|skabelon|manual|rubric)\b', title, re.I) else 'task' if re.search(r'\b(?:case|opgaver?|opgaveark|arbejdsark|opg\.?|øvelse|worksheet|exercise|assignment|udfyld|besvar|beregn)\b', title, re.I) else 'material'
                target = re.sub(r'\([^)]*\)', '', title)
                target = re.sub(r'^(?:case|opgaver?|opg\.?|worksheet|exercise|assignment)\s*[:–—-]?\s*', '', target, flags=re.I)
                target = re.sub(r'\b(?:a/s|aps|inc\.?|ltd\.?)\b', '', target, flags=re.I)
                context = dict(kind=kind, role=role, title=title, target=normalized(target), instruction=line, field=field, marker=marker[0])
                if context not in result: result.append(context)
                previous = title
    return result


def matches_delivery(context, text):
    target = context.get('target', '')
    return bool(target and re.search(r'(?<!\w)'+re.escape(target)+r'(?!\w)', normalized(text)))


def is_printed_case(context):
    """A printed case ("Case: VoltBikes A/S – Udskrives"): used when attached or in the book; when it is
    neither, it is the teacher's paper handout and nothing the app reports as missing."""
    return context.get('role') == 'task' and bool(re.match(r'(?i)casen?\b', context.get('title', '')))


def is_printed_exercise(context):
    """A book exercise the teacher names by number and hands out on paper ("27.29 Printes"). The class gets it as
    paper in the lesson, so it is never made, not even when the book or an attachment has an exercise with that number."""
    return context.get('role') == 'task' and bool(context.get('exercise'))


def printed_exercise_numbers(contexts):
    return {context['exercise'] for context in contexts if is_printed_exercise(context)}


def is_printed_exercise_source(source, numbers):
    """A source for one of those exercises ('Opgave 27.29', 'Opgave 27.29 – Excel', 'Case 27.29'): left out of the tasks."""
    if not numbers or source.get('material_availability') == 'awaiting_printed_material': return False
    for field in ('task_title', 'display_title', 'title'):
        match = re.match(r'(?i)\s*(?:opgave|opg\.?|case)\s*(\d+\.\d+)(?![\d])', str(source.get(field) or ''))
        if match and exercise_number(match[1]) in numbers: return True
    return False


def delivery_attachment(item, context):
    for link in item.get('links', []):
        if link.get('generated_book_source') or link.get('error') or not str(link.get('text') or '').strip(): continue
        if not re.search(r'\.(?:docx?|pdf|txt)(?:$|[?\s])', ' '.join(str(link.get(key) or '') for key in ('title','url','source_file')), re.I): continue
        if matches_delivery(context, link.get('title', '')) or matches_delivery(context, '\n'.join(link['text'].splitlines()[:3])):
            return link
    return None


def missing_delivery_source(context):
    if is_printed_exercise(context):
        error=('Læreren har skrevet “'+context['marker']+'” ved opgaven: den udleveres på papir i timen, så appen laver den ikke. '
               'Vil du have den besvaret, så tag et billede af arket og læg det i modulets chat.')
    else:
        error=('Læreren har markeret materialet med “'+context['marker']+'”: det udleveres på papir i timen. '
               'Appen kan ikke hente et papirark og leder derfor ikke efter det. Vil du have det besvaret, så tag et billede af arket og læg det i modulets chat.')
    return dict(title=context['title'], source_file='', url='', text='', source_kind='opgave',
                source_chapter='modul', task_kind='printed_material', material_availability='awaiting_printed_material',
                delivery_context=dict(context), notice='Lærerens besked: '+context['instruction'], error=error)

