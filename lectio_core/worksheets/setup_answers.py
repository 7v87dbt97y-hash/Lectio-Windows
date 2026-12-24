"""The model's answer text made to fit the app's own task setup (opgaveopsætning) before it is written into it.

The setup is the template and none of its lines may go. What the model wrote is fitted to it by rules that hold for
any task, whatever model wrote the answer:

* "**Han fortalte mig en historie.** O: fortalte …": a setup line named in bold with its answer after it on the same
  line is that line as a question with the answer under it (the line stands once, never once more under the answers);
* a setup paragraph of several sentences, each of which the answer names as its own bold line, is split into those
  sentences, each a line of its own with its analysis under it, so the block is not repeated above them;
* a caption (the line right under a picture, known from where the picture and its text came from) is no question:
  what the answer writes under it goes, with its placeholder line;
* lines the answer puts before the setup's first question (drawn figures and their explanation) go to the question
  they belong to: a figure to the question that asks for a drawing and shares the most words with it, the
  explanation after the figures. They never make the setup unusable.
"""
import copy
import re

HEADING = re.compile(r'^\s*(?:#{2,6}\s+(.+)|\*\*([^*\n]+)\*\*\s*:?\s*)$')
INLINE_ITEM = re.compile(r'^\s*\*\*([^*\n]+)\*\*\s*:?\s+(\S.*)$')
FIGURE_LINE = re.compile(r'^\s*[*_]*\s*(?:Figur|Figure)\s+\d+\s*:', re.I)
# A question that shows something graphically asks for a figure too ("vis grafisk i ét af diagrammerne").
GRAPHIC = re.compile(r'(?i)\b(?:vis|vise|show|illustr\w*)\b[^.?!\n]{0,30}\b(?:grafisk\w*|graphically|i (?:et|ét|en) (?:diagram\w*|figur\w*|graf\w*))')
SENTENCE_END = re.compile(r'(?<=[.!?])["”»]?\s+(?=["“„«]?[A-ZÆØÅ0-9])')


def _key(text):
    from lectio_core.worksheets.teacher_template import _key as key
    return key(text)


def _same(a, b):
    from lectio_core.worksheets.teacher_template import _same as same
    return same(a, b)


def captions(document):
    """The setup's captions: a line right under a picture in a caption style (set by the setup's builder)."""
    from lectio_core.worksheets.worksheet_rules import is_caption
    return [p for p in document.paragraphs if p.text.strip() and is_caption(p, document)]


def flat_bold_items(body, keys):
    """"**Drengen hentede *sin fætter*.**" (a setup line in bold with its marked words in italics, as the task asks
    about "de fremhævede led") is that setup line in bold: the inner marks go, so the line is known as the setup's
    own, also with its answer after it on the same line. Only when the words are a line of the setup."""
    out = []
    for line in str(body or '').splitlines():
        match = re.match(r'^(\s*)\*\*(.*)$', line)
        if match and '*' in match[2]:
            for end in [m.start() for m in re.finditer(r'\*\*(?!\*)', match[2])][::-1]:
                inner, rest = match[2][:end], match[2][end + 2:]
                plain = re.sub(r'(?<!\*)\*(?!\*)|_(?=\S)|(?<=\S)_', '', inner).replace('***', '').strip()
                if '*' not in plain and plain and _key(plain) in keys and (not rest.strip() or rest[:1].isspace() or rest.lstrip().startswith(':')):
                    line = match[1] + '**' + plain + '**' + rest
                    break
        out.append(line)
    return '\n'.join(out)


def split_inline_items(body, keys):
    """"**<setup line>** answer" becomes the setup line as a bold line with the answer on the next line.

    keys: how many times each line stands in the setup. Labels that come again in turn ("**Titel:** … **Link:** …" for
    each of three adverts), where the setup has them once, are the answer's own list: they stay whole, so each advert
    keeps its labels and its link."""
    lines = str(body or '').splitlines()
    labels = [_key(line.split('**')[1]) for line in lines if re.match(r'\s*\*\*[^*\n]+(?::\s*\*\*|\*\*\s*:)\s+\S', line)]
    in_turn = set()
    for key in set(labels) & set(keys):
        first, last = labels.index(key), len(labels) - 1 - labels[::-1].index(key)
        if labels.count(key) > keys[key] and set(labels[first:last]) != {key}:
            in_turn.add(key)
    out = []
    for line in lines:
        match = INLINE_ITEM.match(line)
        if match and _key(match[1]) in keys and _key(match[1]) not in in_turn:
            out.extend(['**' + match[1].strip() + '**', match[2].strip()])
        else:
            out.append(line)
    return '\n'.join(out)


def split_sentence_blocks(document, body):
    """A setup paragraph whose sentences all stand as the answer's own bold lines becomes one line per sentence.
    The setup's words stay exactly; only the paragraph is divided where its sentences end. Returns how many."""
    named = {_key(m[1] or m[2]) for m in (HEADING.match(line) for line in str(body or '').splitlines()) if m}
    split = 0
    for paragraph in list(document.paragraphs)[1:]:
        text = paragraph.text.strip()
        parts = [part.strip() for part in SENTENCE_END.split(text) if part.strip()]
        if len(parts) < 2 or _key(text) in named or not all(_key(part) in named for part in parts):
            continue
        runs = [run for run in paragraph.runs if run.text]
        look = copy.deepcopy(runs[0]._r.rPr) if runs and runs[0]._r.rPr is not None else None
        anchor = paragraph._p
        from docx.oxml.ns import qn
        from docx.text.paragraph import Paragraph
        for part in parts:
            # Each sentence keeps the paragraph's own properties and the look of its text.
            node = copy.deepcopy(paragraph._p)
            for child in list(node):
                if child.tag != qn('w:pPr'):
                    node.remove(child)
            run = Paragraph(node, paragraph._parent).add_run(part)
            if look is not None:
                run._r.insert(0, copy.deepcopy(look))
            anchor.addnext(node)
            anchor = node
        paragraph._p.getparent().remove(paragraph._p)
        split += 1
    return split


def without_caption_answers(body, caption_keys):
    """The answer's heading that names a caption, and what it wrote under it, go: a caption gets no answer.
    Returns (body, the captions that had an answer)."""
    out, dropping, dropped = [], False, []
    for line in str(body or '').splitlines():
        match = HEADING.match(line)
        if match:
            key = _key(match[1] or match[2])
            dropping = any(_same(key, caption) for caption in caption_keys)
            if dropping:
                dropped.append((match[1] or match[2]).replace('**', '').strip())
                continue
        elif re.match(r'^\s*#\s', line):
            dropping = False
        if not dropping:
            out.append(line)
    return '\n'.join(out), dropped


def _stems(text):
    return {word[:6] for word in re.findall(r'\w+', str(text or '').casefold()) if len(word) >= 4}


def place_leading_lines(body, questions, title=''):
    """Lines the answer writes before the setup's first question go under the question they belong to.

    questions: the setup's question texts in order. A figure caption line ("*Figur 2: …*") goes to the question that
    asks for a drawing (drawn_figures.is_drawing_task, or showing it graphically) and shares the most words with it
    and its answer, the first such one on a tie; any other line follows the first figure there, or, without figures,
    stands first under the first question. A line that only says the setup's title once more ("Assignment 2.a"
    under "# Opgave – Assignment 2.a") goes: the title stands once, as the setup's heading. Returns the body
    unchanged when nothing stands before the questions."""
    from lectio_core.answers.drawn_figures import is_drawing_task
    from lectio_core.answers.repeated_headings import same_heading
    lines = str(body or '').splitlines()
    keys = [_key(text) for text in questions]
    owner = {}
    for index, line in enumerate(lines):
        match = HEADING.match(line)
        if match:
            key = _key(match[1] or match[2])
            found = next((i for i, own in enumerate(keys) if _same(key, own)), None)
            if found is not None:
                owner[index] = found
    if not owner:
        return body
    first = min(owner)
    sheet = set(keys)
    leading = [i for i in range(first) if lines[i].strip() and not re.match(r'^\s*#\s', lines[i]) and not HEADING.match(lines[i])
               and _key(lines[i]) not in sheet]
    repeats = {i for i in leading if title and same_heading(lines[i], title)}
    leading = [i for i in leading if i not in repeats]
    if not leading:
        return '\n'.join(line for index, line in enumerate(lines) if index not in repeats) if repeats else body
    starts = sorted(owner)
    answers = {}
    for position, start in enumerate(starts):
        end = starts[position + 1] if position + 1 < len(starts) else len(lines)
        answers[start] = ' '.join(lines[start + 1:end])
    drawing = [start for start in starts if is_drawing_task(questions[owner[start]]) or GRAPHIC.search(questions[owner[start]])] or starts[:1]
    placed = {start: [] for start in starts}
    figures = [i for i in leading if FIGURE_LINE.match(lines[i])]
    for index in figures:
        words = _stems(re.sub(FIGURE_LINE, '', lines[index]))
        target = max(drawing, key=lambda start: (len(words & _stems(questions[owner[start]] + ' ' + answers[start])), -start))
        placed[target].append(lines[index])
    rest_target = next((start for start in starts if placed[start]), starts[0])
    placed[rest_target].extend(lines[i] for i in leading if i not in figures)
    out = []
    for index, line in enumerate(lines):
        if index in leading or index in repeats:
            continue
        out.append(line)
        if index in placed and placed[index]:
            out.extend(['', *[part for item in placed[index] for part in (item, '')]])
    return '\n'.join(out)


def without_gone_fill_ins(missing, files):
    """The gap notes for a fill-in line ("»[skriv hvor meget mælk I køber om ugen]«") that no longer stands in any
    file, because it was written under a caption and went with that answer (without_caption_answers). Other notes
    stay as they are; nothing changes unless a file had such an answer."""
    from docx import Document
    if not any(file.get('caption_answers') for file in files or ()):
        return list(missing or [])
    gone = {line for file in files for line in file.get('caption_fill_ins') or ()}
    if any('caption_fill_ins' in file for file in files):
        # Exactly the fill-in lines that went with a caption's answer: a placeholder line taken out of a file for
        # another reason (worksheet_rules.without_placeholder_lines) keeps its note on the list.
        # The note on a whole placeholder line says what to write in (missing_notes.own_entry), without the brackets.
        from lectio_core.answers.missing_notes import own_entry
        said = [own_entry(line) for line in gone]
        return [note for note in missing or [] if not ((lines := re.findall(r'»(\[[^»«]+\])«', str(note))) and all(line in gone for line in lines))
                and not any(': ' + entry in str(note) for entry in said)]
    text = []
    for file in files:
        try:
            document = Document(file['path'])
        except Exception:
            return list(missing or [])
        text += [p.text for p in document.paragraphs] + [c.text for t in document.tables for r in t.rows for c in r.cells]
    text = '\n'.join(text)
    kept = []
    for note in missing or []:
        lines = re.findall(r'»(\[[^»«]+\])«', str(note))
        if lines and not any(line in text for line in lines):
            continue
        kept.append(note)
    return kept



def placement_notes(files):
    """The gaps the pairing itself found, told to the student: a question of the setup that got no answer under it,
    and answer text that found no question and follows the setup under "Svar" (box_gaps on each file, set by
    teacher_template._answer_sheet). Only a file with such a finding gives a note, so an answer without one keeps
    its status; an answer that names none of the setup's questions follows it whole and gives none ('whole').
    Each note names the task and quotes the question."""
    notes = []
    for file in files or ():
        gaps = file.get('box_gaps') or {}
        task = str(file.get('task_title') or file.get('document_title') or file.get('title') or 'Opgaven').strip()
        for question in gaps.get('unanswered') or ():
            quote = question if len(question) <= 90 else question[:88].rsplit(' ', 1)[0].rstrip(' ,;:') + ' …'
            notes.append(task + ': spørgsmålet »' + quote + '« har ikke fået et svar under sig. Skriv svaret selv, eller flyt det derop, hvis det står et andet sted.')
        if gaps.get('unplaced') and not gaps.get('whole'):
            notes.append(task + ': en del af svaret kunne ikke sættes under et af arkets spørgsmål og står til sidst i filen. Flyt den op under det spørgsmål, den hører til.')
    return list(dict.fromkeys(notes))
