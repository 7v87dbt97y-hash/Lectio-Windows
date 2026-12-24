"""A book's bare label over its questions ("Spørgsmål", "Opgaver", "Questions") is not written in the worksheet.

The numbered questions under it say what they are; the label alone on a line only looks like a loose word. A label
that is more than the word ("Spørgsmål til teksten", "Opgave 21.5") is a heading and stays, and so does a label
with no numbered question right under it.
"""
import re

_LABEL = re.compile(r'(?i)^\W*(?:spørgsmål|opgaver|arbejdsspørgsmål|questions|tasks|exercises|preguntas|ejercicios|fragen|aufgaben)\W*$')
_QUESTION = re.compile(r'(?i)^\s*(?:\*\*)?(?:\d{1,2}|[a-zæøå])[.)]\s+\S')


def without_question_labels(lines):
    lines = list(lines)
    kept = []
    for index, line in enumerate(lines):
        if _LABEL.match(str(line).strip() or '-'):
            following = next((x for x in lines[index + 1:] if str(x).strip()), '')
            if _QUESTION.match(str(following)):
                continue
        kept.append(line)
    return kept
