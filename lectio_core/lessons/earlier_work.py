"""A task that builds on the student's own earlier work is answered with that work.

"I slutningen af 2.g udarbejdede I en analyse af en virksomheds strategi ..." points at one of
the student's own submitted hand-ins. The candidates are the submitted hand-ins from that
school year (the "2I …" teams for 2.g); the one whose text best matches the task becomes
background for the answer, so the app does not have to ask for the company or conclusions.
"""
import re

_REFERENCE = re.compile(
    r'(?is)\b(?:'
    r'(?:i|du|vi)\s+(?:udarbejdede|lavede|skrev|analyserede|undersøgte|arbejdede\s+med|afleverede)\b[^.!?]{0,160}?\b(?:i|fra|på|af)\s+(1|2)\.\s?g\b'
    r'|(?:i\s+(?:slutningen|starten|løbet)\s+af|fra|i)\s+(1|2)\.\s?g\b[^.!?]{0,160}?\b(?:analyse\w*|opgave\w*|projekt\w*|rapport\w*|aflevering\w*|udarbejdede|lavede|skrev)'
    r'|den\s+virksomhed,?\s+(?:i|du)\s+(?:analyserede|undersøgte|valgte|arbejdede\s+med)'
    r'|(?:jeres|din|dit)\s+(?:tidligere|forrige)\s+(?:analyse|opgave|aflevering|rapport|projekt)'
    # "din egen opgavebesvarelse", "jeres egen analyse" is mostly the one being written now: it takes a hand-in or a "fra 2.g".
    r'|(?:jeres|din|dit)\s+(?:egen|eget)\s+(?:aflevering|(?:analyse|opgave|rapport|projekt)\w*\s+fra)\b'
    r')')
_STOP = set('''aldrig alle andet andre arbejde bliver blive bruge deres dette disse eller efter eksempel
fordi foran forhold gerne giver godt havde hvordan hvorfor have hvert hvilke hvilken ikke imellem inden
jeres kunne lidt lige mange meget mellem mere mest nogle noget omkring opgave opgaven opgaver over
samme sidst skal skulle skriv spørg spørgsmål starte under uden virkelig være været mens altid
including about these those their there which would should could'''.split())


def earlier_work_reference(text):
    """{'year': 1|2|None, 'phrase': …} when the task builds on the student's own earlier work."""
    match = _REFERENCE.search(text or '')
    if not match:
        return None
    year = next((group for group in match.groups() if group), None)
    return dict(year=int(year) if year else None, phrase=' '.join(match[0].split())[:240])


def candidate_rows(rows, lesson_date='', reference=None, limit=12):
    """The student's submitted hand-ins that the reference can mean, newest first.

    With a year ("2.g") only that year's teams count ("2I AF", "2IJ SP"); every hand-in must
    be due before the lesson.
    """
    year = (reference or {}).get('year')
    seen = set(); result = []
    for row in sorted(rows, key=lambda r: r.get('deadline_iso', ''), reverse=True):
        ident = str(row.get('id', ''))
        if not ident or ident in seen:
            continue
        if row.get('status_kind') != 'submitted' and not str(row.get('status', '')).startswith('Afleveret'):
            continue
        if lesson_date and row.get('deadline_iso', '')[:10] >= lesson_date[:10]:
            continue
        if year and not re.match(r'^' + str(year) + r'[A-ZÆØÅ]', str(row.get('subject', '')).strip()):
            continue
        seen.add(ident); result.append(row)
    return result[:limit]


def _words(text):
    return {w for w in re.findall(r'[a-zæøå]{5,}', (text or '').casefold()) if w not in _STOP}


def relevance(task_text, submission_text):
    """Share of the task's distinctive words that the submission also uses (0–1)."""
    task = _words(task_text)
    if not task or not submission_text:
        return 0.0
    found = _words(submission_text)
    return len(task & found) / len(task)


def best_submission(task_text, readings, minimum=.12):
    """The most relevant reading ({'row', 'text', …}) or None when nothing clearly matches."""
    scored = sorted(((relevance(task_text, r.get('text', '')), r) for r in readings if r.get('text')),
                    key=lambda pair: pair[0], reverse=True)
    if not scored or scored[0][0] < minimum:
        return None
    # A near tie between two different hand-ins is not a reliable choice.
    if len(scored) > 1 and scored[1][0] > scored[0][0] * .92 and scored[1][1]['row'].get('id') != scored[0][1]['row'].get('id'):
        return None
    return dict(scored[0][1], score=round(scored[0][0], 3))
