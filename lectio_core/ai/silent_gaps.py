"""What the app cannot write, it leaves out: no "Jeg kan ikke", no list of what is missing in the student's document.

Missing material is still recorded on the answer, so the module's report can show it.
"""
import re

SILENCE_RULE = '''NÅR DU IKKE KAN SKRIVE NOGET (fast regel):
Skriv det aldrig i answer eller word_answers. Ingen "Jeg kan ikke", ingen "Mangler:", ingen forklaring på, hvad du ikke kunne finde. Kan du ikke besvare en opgave eller et spørgsmål, så lad det være og skriv kun, hvad du kan underbygge. Det, der mangler, står kun i feltet missing. Kan du slet ikke skrive noget, er answer tom.'''

_CANNOT = re.compile(
    r'(?i)^\W*(?:jeg kan (?:desværre )?ikke (?:skrive|besvare|lave|finde|udfylde|læse|åbne|resumere|give|løse)'
    r'|emnet kan ikke (?:resumeres|beskrives)|opgaven kan ikke besvares|mangler\s*:|manglende materiale\b'
    r'|i (?:cannot|can\'t|am unable to) (?:write|answer|find|complete|read|open))')


def without_cannot_lines(text):
    """The answer without paragraphs that only say what could not be done."""
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(line for line in str(text or '').splitlines() if not _CANNOT.match(line))).strip()


def has_text(answer):
    """Anything written besides headings."""
    return any(line.strip() and not re.match(r'^\s*#{1,6}\s', line) for line in str(answer or '').splitlines())


def only_summaries(tasks):
    return bool(tasks) and all(task.get('task_kind') == 'resume' for task in tasks)
