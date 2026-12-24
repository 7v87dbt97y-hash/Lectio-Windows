"""A teacher may name a book section by its number and its topic: "Vi er færdig med 23.3 om neuromarketing".

The number alone does not say what is meant: the book has both the section "23.3 Neuromarketing" and
"Opgave 23.3: Scor.dk". The name after the number decides. The section whose own title carries the name is
the lesson's section, and the exercises on that section's page are the lesson's tasks. When only the
exercise with that number carries the name, the exercise is meant.
"""
import re

_TOPIC_WORD=r'(?:om|omkring|vedr\.|vedrørende|angående)'
# A dotted number with two parts and then "om <navn>". Three parts are a date or a subsection.
_NAMED=re.compile(r'(?i)(?<![\w.])(\d{1,3}\.\d{1,3})(?![\d]|\.\d)(?=[ \t]+'+_TOPIC_WORD+r'[ \t]+(?!(?:morgenen|formiddagen|eftermiddagen|aftenen|natten|dagen|ugen|måneden|året|timen|(?:man|tirs|ons|tors|fre|lør|søn)dag\w*)\b)[A-Za-zÆØÅæøå])')
# The number already says what it is ("opgave 22.1 om …", "figur 17.3 om …", "kl. 8.10 om …"), also as the
# later number of a list ("opgave 3.1 og 3.2 om …"). After "den", "d.", "til" or "senest" it is a date ("den 18.12 om …").
_KEYWORD=re.compile(r'(?i)(?:\b(?:kap(?:itel|itler)?|afsnit|chapter|opg(?:ave(?:n|r|rne)?)?|cases?|casen|exercises?|tasks?|fig(?:ur)?|ill(?:ustration)?|tabel|model|boks|eksempel'
                    r'|side|s|slides?|kl|klokken|uge|lektion|modul|video|bilag|§|d|den|dato|til|fra|senest|inden|frist|deadline)\.?[ \t]*:?[ \t]*)(?:\d+(?:\.\d+)*[ \t]*(?:,|og|and|&|\+|[-–—])[ \t]*)*$')


def name_bare_sections(text):
    """"Vi er færdig med 23.3 om neuromarketing" -> "Vi er færdig med kap 23.3 om neuromarketing".

    Text that already says what the number is ("opgave 22.1 om …", "kap 23.3 om …") is unchanged.
    """
    text=str(text or '')
    def named(match):
        return match[0] if _KEYWORD.search(text[:match.start()]) else 'kap '+match[0]
    return _NAMED.sub(named,text)


def named_numbers(text):
    """The numbers name_bare_sections names in the text: {"23.3"} for "Vi er færdig med 23.3 om neuromarketing"."""
    text=str(text or '')
    return {match[1] for match in _NAMED.finditer(text) if not _KEYWORD.search(text[:match.start()])}


def section_topic(instruction,number):
    """The teacher's name for a numbered section: "neuromarketing" in "kap 23.3 om neuromarketing"."""
    found=re.search(r'(?i)(?<![\d.])'+re.escape(number)+r'(?![\d.]\d)[ \t]+'+_TOPIC_WORD+r'[ \t]+([^\n.;:!?()]{3,80})',str(instruction or ''))
    return ' '.join(found[1].split()) if found else ''


def _words(text):
    return {word for word in re.findall(r'[^\W\d_]{4,}',str(text).casefold())}


def carries_name(title,name):
    """True when the title holds one of the name's own words ("neuromarketingen" fits "23.3 Neuromarketing")."""
    have=_words(title)
    return any(w==h or (w.startswith(h) or h.startswith(w)) and abs(len(w)-len(h))<=3 for w in _words(name) for h in have)


def _page(url):
    return str(url or '').split('#',1)[0]


def _exercise_number(title):
    found=re.match(r'(?i)^\s*(opgave|case)\s+(\d+(?:\.\d+)*)',str(title or ''))
    return (found[1].lower(),found[2]) if found else None


def page_exercises(section,entries):
    """The book's exercises that stand on the section's own page, in the book's order of numbers."""
    rows={}
    for entry in entries:
        own=_exercise_number(entry.get('title'))
        if own and '#' in str(entry.get('url') or '') and _page(entry['url'])==_page(section['url']):
            rows.setdefault(own,entry)
    return [dict(rows[key],match='exercise '+key[1]) for key in sorted(rows,key=lambda key:[int(piece) for piece in key[1].split('.')])]


def named_section_work(name,number,section,entries):
    """What "23.3 om <name>" means beside the found section: (the section is meant, the exercises to add).

    The section's title carries the name: the exercises on its page. Only "Opgave 23.3: <name>" carries it:
    that exercise instead of the section. No title carries it: the section as the teacher numbered it, and no tasks.
    """
    if not name:return True,[]
    if carries_name(section.get('title',''),name):return True,page_exercises(section,entries)
    same=[entry for entry in entries if (_exercise_number(entry.get('title')) or ('',''))[1]==number
          and carries_name(str(entry['title']).split(':',1)[-1],name)]
    if len({_page(entry['url'])+'|'+' '.join(str(entry['title']).casefold().split()) for entry in same})==1:
        return False,[dict(min(same,key=lambda entry:len(entry['url'])),match='exercise '+number)]
    return True,[]


def named_section_exercise(item,link):
    """True for an exercise link that is in the lesson because it stands on the page of the section the teacher
    named with its topic: the lesson's text names no exercise, but this one is its task."""
    if not str(link.get('matched_book_reference') or '').startswith('exercise ') or '#' not in str(link.get('url') or ''):return False
    text=name_bare_sections('\n'.join(str(item.get(key) or '') for key in ('title','note','homework_text')))
    for other in item.get('links',[]):
        section=re.match(r'chapter (\S+)$',str(other.get('matched_book_reference') or ''))
        if section and _page(other.get('url'))==_page(link['url']) and carries_name(other.get('title',''),section_topic(text,section[1])):return True
    return False
