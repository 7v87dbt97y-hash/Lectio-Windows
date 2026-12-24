"""An answer that names the setup's questions only by their marks still gets each answer under its question.

A model may answer "a. ¿Cuántas veces al año juegan el Clásico?" with "a. Dos veces al año." and question 2 with
"**2.**" over its answer, without the question's words. The setup's own marks (1., 2), a., b) …) tell which question
each answer belongs to: a letter within the numbered task above it, in the setup's order. Each such line becomes the
setup's question as a bold line with the answer under it, the form the sheet is filled from (answer_on_worksheet).
A line that already gives the question, or a numbered list inside an answer, is left as it is.
"""
import re
import unicodedata

_MARK = re.compile(r'^(\d{1,2}|[a-zæøå])[.)](?=\s|$)\s*(.*)$', re.I)


def _nfc(text):
    return unicodedata.normalize('NFC', str(text or ''))


def _plain(line):
    text = re.sub(r'^\s*#{1,6}\s+', '', _nfc(line)).replace('**', '').replace('__', '')
    return re.sub(r'^\s*[-*•]\s+', '', text).strip()


def _key(text):
    return ' '.join(re.sub(r'[^\w]+', ' ', _nfc(text).casefold()).split())


def sheet_parts(lines):
    """The setup's marked questions in order: [((top, letter), [line, follow-up questions …])].

    "5. ¿Qué deportes …?" with "¿Qué deportes te gustan a ti y por qué?" right under it is one part of two lines.
    A mark that stands twice is no clear mark, and is left out."""
    parts, seen, top, current = [], {}, None, None
    for line in lines:
        text = ' '.join(_nfc(line).split())
        if not text:
            continue
        found = _MARK.match(text)
        if found:
            label = found[1].casefold()
            if label.isdigit():
                top = label
            mark = (label, '') if label.isdigit() else (top, label)
            if mark in seen:
                seen[mark] = None
                current = None
                continue
            seen[mark] = [text]
            parts.append(mark)
            current = mark
        elif current and seen.get(current) and text.endswith('?'):
            seen[current].append(text)
        else:
            current = None
    return [(mark, seen[mark]) for mark in parts if seen.get(mark)]


def with_sheet_questions(body, sheet_lines):
    """The answer with each line marked only by the setup's mark ("a. Dos veces al año.", "**2.**") written as that
    question in bold with the answer under it. Unchanged when fewer than two lines are paired this way."""
    parts = sheet_parts(sheet_lines)
    if len(parts) < 2:
        return body
    order = {mark: index for index, (mark, _) in enumerate(parts)}
    texts = dict(parts)
    owners = {}
    for top, letter in order:
        if letter:
            owners.setdefault(letter, set()).add(top)
    sheet_keys = [_key(_MARK.match(line)[2]) for _, lines in parts for line in lines[:1]] + \
                 [_key(line) for _, lines in parts for line in lines[1:]]
    out, top, last, used, changed, fence = [], None, -1, set(), 0, False
    for line in str(body or '').splitlines():
        if line.lstrip().startswith('```'):
            fence = not fence
        found = None if fence or line.lstrip().startswith('|') else _MARK.match(_plain(line))
        if not found:
            out.append(line)
            continue
        label, rest = found[1].casefold(), found[2].strip()
        if label.isdigit():
            mark = (label, '')
        else:
            owner = top if top is not None else (next(iter(owners[label])) if len(owners.get(label, ())) == 1 else None)
            mark = (owner, label)
        # A numbered list inside an answer ("1. Real Madrid …" under question 2) goes back in the setup's order.
        if mark not in order or mark in used or order[mark] < last:
            out.append(line)
            continue
        if label.isdigit():
            top = label
        used.add(mark)
        last = order[mark]
        question = texts[mark]
        own, rest_key = _key(_MARK.match(question[0])[2]), _key(rest)
        heading = bool(re.match(r'^\s*(?:#{1,6}\s|\*\*)', line))
        if rest_key and (rest_key.startswith(own) or own.startswith(rest_key) or any(
                k and (k.startswith(rest_key) or rest_key.startswith(k)) for k in sheet_keys)):
            # The line gives the question itself: as a heading it is the setup's line already.
            if heading or rest_key != own:
                out.append(line)
            else:
                out.append('**' + ' '.join(question) + '**')
                changed += 1
            continue
        out.append('**' + ' '.join(question) + '**')
        if rest:
            out.extend(['', rest])
        changed += 1
    return '\n'.join(out) if changed >= 2 else body
