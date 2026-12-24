"""A quiz from the student's iBog made ready to be done in the app, and marked without AI.

questions(quiz) turns the publisher's data into a few plain forms, each with its key; the rules for what is right are the
book's own. shown(question) is what the page may see: never the key. A question the app cannot show in full (a sound
file, a formula, a form it does not know) is left out instead of being shown so that it cannot be answered.

Forms: choice (one or several options), gaps (text or a table with fields to write in or choose from), grid (each row gets
a column), words (words in a text are marked), order (put in order), edit (a text to correct).
"""
import difflib
import random
import re
import unicodedata

from lectio_core.books.book_page_data import plain

RADIO, BLOCK, DROPDOWN, WORDS, TEXT, EDIT, CHECKBOX, TABLE_TEXT, TABLE_DROPDOWN, GRID_RADIO, GRID_CHECKBOX = 0, 4, 6, 7, 8, 9, 11, 12, 13, 14, 15
_HOLE = '\x00'
_GAP = {DROPDOWN: '[dropdown here]', TEXT: '[text input here]', BLOCK: '[block here]', WORDS: '[wordoption here]'}
_FORMULA = re.compile(r'\$[^$\n]*[\\^_={][^$\n]*\$|\\\(|\\\[|\\begin\{|katex')
_RAISED, _LOWERED = str.maketrans('0123456789+-', '⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻'), str.maketrans('0123456789', '₀₁₂₃₄₅₆₇₈₉')


class _Unfit(ValueError):
    """The question cannot be shown in full."""


def _text(value):
    value = str(value or '')
    if _FORMULA.search(value) or re.search(r'(?i)<(?:img|svg|iframe|audio|video|table)\b', value):
        raise _Unfit('indhold')
    for tag, letters in (('sup', _RAISED), ('sub', _LOWERED)):
        value = re.sub(rf'(?is)<{tag}\b[^>]*>(.*?)</{tag}>', lambda match: re.sub('<[^>]+>', '', match[1]).translate(letters), value)
    return re.sub(r'\*{4,}', '', plain(value)).strip()


def _bare(value):
    return _text(value).replace('**', '')


def _pieces(value, mark):
    """The text around each field. Bold that runs over a field is dropped: each piece stands on its own."""
    rows = _text(str(value or '').replace(mark, _HOLE)).split(_HOLE)
    return [row.replace('**', '') if row.count('**') % 2 else row for row in rows]


def _same(value, exact=False):
    value = unicodedata.normalize('NFC', str(value or '')).translate({0x2019: "'", 0x2018: "'", 0xb4: "'", 0x201d: '"', 0x201c: '"', 0xa0: ' '})
    value = ' '.join(value.split())
    return value if exact else value.casefold()


def _numbered(value):
    """{"row_0": …, "row_1": …} or a list, in order."""
    if isinstance(value, list):
        return value
    if not isinstance(value, dict):
        return []
    return [value[key] for key in sorted(value, key=lambda key: int((re.findall(r'\d+', str(key)) or [0])[-1]))]


def _bins(answer):
    return [int(row) for row in answer.get('bins') or [] if str(row).isdigit() and int(row) > 0]


def _shuffled(rows, seed, never=None):
    """The same order every time the quiz is opened, and never the right one."""
    rows, chance = list(rows), random.Random(str(seed))
    for _ in range(8):
        chance.shuffle(rows)
        if rows != never:
            break
    return rows


def _picture(media, picture):
    """The saved picture of a media file; '' when there is none."""
    if not isinstance(media, dict) or not (media.get('identifier') or media.get('id')):
        return ''
    found = picture(str(media.get('identifier') or ''))
    if not found:
        raise _Unfit('medie')
    return found


def _written(row):
    """The key of a field to write in: {right: [texts], low, high, exact}."""
    row = row if isinstance(row, dict) else {}
    key, low, high = dict(right=[part.strip() for part in _bare(row.get('correctText')).split('|')]), row.get('minCorrectValue'), row.get('maxCorrectValue')
    if low and high:
        key.update(low=float(low), high=float(high))
    return key


def _chosen(options):
    names = [_bare(row.get('option')) for row in options]
    right = [name for name, row in zip(names, options) if row.get('isCorrect')]
    if not right:
        raise _Unfit('facit')
    return dict(options=list(dict.fromkeys(names))), dict(right=right)


def _gaps(kind, question, seed):
    """parts: a list of texts and fields {id, options?}, or a table of such lists."""
    answers, fields, key = question.get('answers') or [], [], {}

    def field(shown, right):
        ident = f'f{len(fields)}'
        fields.append(ident)
        key[ident] = right
        return dict(shown, id=ident)
    first = answers[0]
    if kind in (TABLE_TEXT, TABLE_DROPDOWN):
        def cell(value):
            if not isinstance(value, dict):
                return [_text(value)]
            if 'segments' in value:
                return [_text(part.get('text')) if part.get('type') != 'input' else field({}, _written(part)) for part in value['segments']]
            return [field(*_chosen(value['options'])) if value.get('options') else field({}, _written(value))]
        table = [[cell(value) for value in _numbered(row)] for row in _numbered(first.get('tableData'))]
        if not fields:
            raise _Unfit('felter')
        return dict(form='gaps', table=table), key
    if kind == BLOCK:
        pieces, bins = _pieces(question.get('description'), _GAP[BLOCK]), sorted(question.get('answerBins') or [], key=lambda row: int(row.get('binindex') or 0))
        options = _shuffled(dict.fromkeys(_bare(answer.get('answerText')) for answer in answers), seed)
        if any(answer.get('mediafile') for answer in answers) or '' in options:
            raise _Unfit('medie')
        made = [(dict(options=options), dict(right=list(dict.fromkeys(filter(None, [_bare(row.get('txt')), *(_bare(answer.get('answerText')) for answer in answers if int(row['binindex']) in _bins(answer))]))))) for row in bins]
    else:
        pieces, rows = _pieces(first.get('answerText'), _GAP[kind]), _numbered(first.get('dropdown' if kind == DROPDOWN else 'inputText'))
        made = [_chosen(row) if kind == DROPDOWN else ({}, _written(row)) for row in rows]
    if len(pieces) != len(made)+1 or not made:
        raise _Unfit('felter')
    parts = [pieces[0]]
    for (shown, right), after in zip(made, pieces[1:]):
        parts += [field(shown, right), after]
    return dict(form='gaps', parts=parts), key


def _words(question):
    first = question['answers'][0]
    options = sorted((first.get('wordoptions') or {}).get('options') or [], key=lambda row: int(row.get('position') or 0))
    pieces, labels = _pieces(first.get('answerText'), _GAP[WORDS]), []
    for row in (first.get('wordoptions') or {}).get('answerOptions') or []:
        name = _bare(row.get('abbreviation') if isinstance(row, dict) else row)
        labels.append(dict(id=name, text=_bare(row.get('description')) or name if isinstance(row, dict) else name))
    if len(pieces) != len(options)+1 or not labels:
        raise _Unfit('felter')
    parts, key = [pieces[0]], {}
    for index, (row, after) in enumerate(zip(options, pieces[1:])):
        key[f'f{index}'] = dict(right=[_bare(row.get('answers'))])
        parts += [dict(id=f'f{index}', word=_bare(row.get('words'))), after]
    if not any(row['right'][0] for row in key.values()) or any(row['right'][0] not in ('', *(label['id'] for label in labels)) for row in key.values()):
        raise _Unfit('facit')
    return dict(form='words', parts=parts, labels=labels), key


def _grid(question, many, seed, shuffle, picture):
    bins = sorted(question.get('answerBins') or [], key=lambda row: int(row.get('binindex') or 0))
    if any((row.get('mediafile') or {}).get('id') for row in bins):
        raise _Unfit('medie')
    columns = [dict(id=str(row['binindex']), text=_text(row.get('txt'))) for row in bins]
    answers = question.get('answers') or []
    rows = [dict(id=f'f{index}', text=_text(answer.get('answerText')), picture=_picture(answer.get('mediafile'), picture)) for index, answer in enumerate(answers)]
    if len(columns) < 2 and not shuffle or not columns or not rows or any(not (row['text'] or row['picture']) for row in rows) or any(not row['text'] for row in columns):
        raise _Unfit('felter')
    key = {row['id']: dict(columns=[str(value) for value in _bins(answer)]) for row, answer in zip(rows, answers)}
    if not any(row['columns'] for row in key.values()):
        raise _Unfit('facit')
    return dict(form='grid', rows=rows, columns=_shuffled(columns, seed) if shuffle else columns, many=many, loose=any(not row['columns'] for row in key.values())), key


def _order(question, seed):
    bins = sorted(question.get('answerBins') or [], key=lambda row: int(row.get('binindex') or 0))
    right, texts = [_text(row.get('txt')) for row in bins], [_text(answer.get('answerText')) for answer in question['answers']]
    if any(answer.get('mediafile') for answer in question['answers']) or len(right) < 2 or sorted(right) != sorted(texts) or '' in right:
        raise _Unfit('facit')
    return dict(form='order', items=_shuffled(right, seed, right)), dict(order=dict(right=right))


def _question(question, seed, picture):
    kind, answers = question.get('questionTypeId'), question.get('answers') or []
    if not answers:
        raise _Unfit('svar')
    pictures = [_picture(media, picture) for media in question.get('medias') or [] if isinstance(media, dict) and media.get('identifier')]
    says = [question.get('introText')] + ([] if kind == BLOCK and question.get('questionType') == 'Block' else [question.get('description')]) + ([] if kind == EDIT else [question.get('freeText')])
    says = [text for text in map(_text, says) if text]
    if kind in (RADIO, CHECKBOX):
        options = [dict(id=f'o{index}', text=_text(answer.get('answerText')), picture=_picture(answer.get('mediafile'), picture)) for index, answer in enumerate(answers)]
        right = [option['id'] for option, answer in zip(options, answers) if answer.get('isCorrect')]
        if not right or len(options) < 2 or any(not (option['text'] or option['picture']) for option in options):
            raise _Unfit('facit')
        made = dict(form='choice', options=options, many=kind == CHECKBOX), dict(choice=dict(right=right))
    elif kind == BLOCK and question.get('questionType') == 'Sort':
        made = _order(question, seed)
    elif kind == BLOCK and question.get('questionType') == 'Match':
        made = _grid(question, False, seed, True, picture)
    elif kind in (GRID_RADIO, GRID_CHECKBOX):
        made = _grid(question, kind == GRID_CHECKBOX, seed, False, picture)
    elif kind == WORDS:
        made = _words(question)
    elif kind == EDIT:
        before, after = _bare(question.get('freeText')), _bare(answers[0].get('answerText'))
        if not before or not after or _same(before, True) == _same(after, True):
            raise _Unfit('facit')
        made = dict(form='edit', text=before), dict(text=dict(right=after))
    elif kind in (DROPDOWN, TEXT, TABLE_TEXT, TABLE_DROPDOWN) or kind == BLOCK and question.get('questionType') == 'Block':
        made = _gaps(kind, question, seed)
        if all(not any(row['right']) and 'low' not in row for row in made[1].values()):
            raise _Unfit('facit')
    else:
        raise _Unfit('type')
    shown, key = made
    if question.get('caseSensitive'):
        for row in key.values():
            row['exact'] = True
    return dict(shown, says='\n'.join(dict.fromkeys(says)) or _text(question.get('displayName')), pictures=pictures, key=key)


def questions(quiz, picture=lambda identifier: ''):
    """(the questions with their keys, how many were left out)."""
    made, left = [], 0
    for index, question in enumerate((quiz or {}).get('questions') or []):
        try:
            made.append(dict(_question(question, f'{quiz.get("quizId")}:{index}', picture), id=f'q{index}'))
        except (_Unfit, KeyError, TypeError, ValueError, AttributeError, IndexError):
            left += 1
    return made, left


def about(quiz):
    try:
        return _text((quiz or {}).get('quizDescription'))
    except _Unfit:
        return ''


def shown(question):
    """What the page may see: the question without its key."""
    return {name: question[name] for name in ('id', 'form', 'says', 'pictures', 'options', 'many', 'parts', 'table', 'labels', 'rows', 'columns', 'loose', 'items', 'text') if name in question}


def _fits(key, said):
    said = ' '.join(str(said or '').split())
    if 'low' in key:
        try:
            return key['low'] <= float(said.replace(',', '.')) <= key['high']
        except ValueError:
            return False
    return any(_same(right, key.get('exact')) == _same(said, key.get('exact')) for right in key['right'])


def _changes(before, after):
    """[(start, end, new words)] that make one list of words into the other."""
    return [(row[1], row[2], tuple(after[row[3]:row[4]])) for row in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes() if row[0] != 'equal']


def mark(question, said):
    """{verdict, fields: {field: right or not}, missing}: said is {field: a text, or a list of what is chosen}."""
    form, key, said = question['form'], question['key'], said if isinstance(said, dict) else {}
    listed = lambda name: {str(row) for row in said.get(name) or [] if row != ''} if isinstance(said.get(name), list) else {str(said[name])} if said.get(name) else set()
    fields, missing = {}, 0
    if form == 'choice':
        right, chosen = set(key['choice']['right']), listed('choice')
        fields, missing = {name: name in right for name in chosen}, len(right-chosen)
        # Radio buttons can have more than one right option; one of them is enough.
        missing = missing if question['many'] else int(not chosen)
    elif form == 'grid':
        for name, row in key.items():
            chosen, right = listed(name), set(row['columns'])
            if chosen or right:
                fields[name] = chosen == right if question['many'] else bool(chosen & right) if chosen else False
                missing += not chosen
    elif form == 'words':
        for name, row in key.items():
            label, right = str(said.get(name) or ''), row['right'][0]
            if label:
                fields[name] = label == right
            elif right:
                missing += 1
    elif form == 'order':
        right, given = key['order']['right'], [str(row) for row in said.get('order') or []]
        fields = {str(index): index < len(given) and given[index] == text for index, text in enumerate(right)}
    elif form == 'edit':
        given, right, before = (_same(text, True).split() for text in (said.get('text'), key['text']['right'], question['text']))
        wanted, still = len(_changes(before, right)), _changes(given, right)
        fields = {'text': not still}
        missing = len(still)
        return dict(verdict='right' if not still else 'partly' if len(still) < wanted else 'wrong', fields=fields, missing=missing)
    else:
        for name, row in key.items():
            text = str(said.get(name) or '').strip()
            fields[name] = _fits(row, text)
            missing += not text and not fields[name]
    good, bad = sum(fields.values()), sum(not value for value in fields.values())
    lacking = missing if form in ('choice', 'words') else 0
    return dict(verdict='right' if not bad and not lacking else 'partly' if good else 'wrong', fields=fields, missing=missing)


def solution(question):
    """The key in the same shape as an answer, to be put in the fields."""
    form, key = question['form'], question['key']
    if form == 'choice':
        return dict(choice=key['choice']['right'])
    if form == 'grid':
        return {name: row['columns'] for name, row in key.items()}
    if form in ('order', 'edit'):
        name = 'order' if form == 'order' else 'text'
        return {name: key[name]['right']}
    number = lambda value: f'{value:g}'.replace('.', ',')

    def told(row):
        text = next(filter(None, row['right']), '')
        if text or 'low' not in row:
            return text
        return number(row['low']) if row['low'] == row['high'] else f'{number(row["low"])}–{number(row["high"])}'
    return {name: told(row) for name, row in key.items()}
