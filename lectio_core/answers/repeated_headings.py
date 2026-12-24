"""A heading stands once in the answer.

A model sometimes writes each heading twice, once as a Markdown heading and once as a bold line ("#### 2. Søg klip
…" right above "**2. Søg klip …**", or "#### 2) Lav opgaverne 1-5" above "### 2. Lav opgaverne 1-5"). The second
one is left out: the same text, whatever its level, bold, Unicode normalization or numbering and closing marks.
"""
import re
import unicodedata

_HEADING = re.compile(r'^\s*(?:(#{1,6})\s+(.+?)\s*#*|\*\*(.+?)\*\*\s*:?)\s*$')


def _key(text):
    text = unicodedata.normalize('NFC', str(text)).replace('**', '').casefold()
    return ' '.join(re.sub(r'[^\w]+', ' ', text).split())


def without_repeated_headings(answer):
    """The answer with a heading line left out when the heading right above it (blank lines between) says the same."""
    out, last, fence = [], None, False
    for line in str(answer or '').splitlines():
        if line.lstrip().startswith('```'):
            fence = not fence
        match = None if fence else _HEADING.match(line)
        if match:
            key = _key(match[2] or match[3])
            if key and key == last:
                while out and not out[-1].strip():
                    out.pop()
                continue
            last = key if match[1] else None  # only a Markdown heading is repeated by the line under it
        elif line.strip():
            last = None
        out.append(line)
    return '\n'.join(out) + ('\n' if str(answer or '').endswith('\n') else '')


def same_heading(a, b):
    """Two lines that say the same heading: the same words, whatever their case, punctuation, bold or Unicode form
    ("Opgave 21.7: LEGO samarbejder i Kina" and "Opgave 21.7: Lego samarbejder i Kina")."""
    def key(value):
        # An app wrapper is not part of the teacher's title; never strip a numbered task label.
        return _key(re.sub(r'(?i)^\s*(?:opgave|task|besvarelse)\s*[–—-]\s*','',str(value)))
    return bool(key(a)) and key(a) == key(b)
