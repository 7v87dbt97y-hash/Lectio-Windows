"""Lines of a song or a play are never questions.

"[HAMILTON] / How you say, no sweat / … / What?": the teacher pastes lyrics with speaker tags above the tasks.
A line there may start with "How" or end with "?", but it is the text being studied, not something to answer,
so it is never made a question, a heading or bold.
"""
import re

_SPEAKER = re.compile(r"^\s*\[[A-ZÆØÅ][A-ZÆØÅ0-9 &.,'’/-]{0,40}\]\s*$")
# The lyrics end where the teacher's own part begins ("Opgave", "Spørgsmål til teksten", …).
_TEACHER_PART = re.compile(r'(?i)^\s*(?:opgaver?|spørgsmål|arbejdsspørgsmål|delspørgsmål|questions?|tasks?|exercises?|øvelser?|ejercicios?|preguntas?)\b.{0,60}$')


def is_speaker_tag(text):
    return bool(_SPEAKER.match(str(text or '')))


def lyric_lines(lines):
    """For each line: True when it belongs to lyrics or a script (under a speaker tag, before the teacher's part)."""
    lines = [str(line or '') for line in lines]
    if sum(is_speaker_tag(line) for line in lines) < 2:
        return [False] * len(lines)
    flags, inside = [], False
    for line in lines:
        if is_speaker_tag(line):
            inside = True
        elif inside and _TEACHER_PART.match(line):
            inside = False
        flags.append(inside)
    return flags


def speaker_lines(lines):
    """For each line of an answer: True when it names who sings or speaks the lines under it ("[KOR]"). A place for the
    student to fill in is written in capitals now and then too ("[DATO]"): it stands alone, or last before the next
    heading or question ("# …")."""
    lines = [str(line or '').strip() for line in lines]
    flags, said = [], False
    for line, lyric in zip(reversed(lines), reversed(lyric_lines(lines))):
        tag = is_speaker_tag(line)
        if line and not tag:
            said = not line.startswith('#')
        flags.append(tag and lyric and said)
    return flags[::-1]
