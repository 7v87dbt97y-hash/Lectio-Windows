"""Recognize explicit class rosters without turning group assignments into people."""
import re
import unicodedata

_HEADER = re.compile(r'^(?:gruppe|group|grupo)\s+(\d+|[a-z])\s*(?::\s*|[–—-]\s+)?(.*)$', re.I)
# One line for several groups: "Gruppe 1-5: Den integrerede strategi", "Group 6 - 8: Question 3" or only "Gruppe 7-9".
_SEVERAL = re.compile(r'^(?:grupperne|grupper|gruppe|groups?|grupos?)\s+(\d{1,2})(?:[-–—]|\s+[-–—]\s+(?=\d{1,2}\s*(?::|$)))(\d{1,2})(?:\s*:|\s|$)(.*)$', re.I)
_LABEL = re.compile(r'^(?:grupper|gruppeinddeling|gruppeliste|groups|grupos)\s*:?$', re.I)
_NOT_NAME = re.compile(r'^(?:opgaver?|spørgsmål|materialer|lektier|plan|besvar|forklar|diskuter|diskutér|arbejd|læs|find|undersøg|vurder|vurdér|analyse|fremlæggelse|tasks?|questions?|explain|answer|read|discuss|responde|explica)\b', re.I)
_CONNECTORS = {'af', 'de', 'del', 'der', 'den', 'van', 'von', 'da', 'do', 'dos', 'la', 'le', 'el', 'y'}


def _line(value):
    return re.sub(r'^#{1,6}\s+', '', unicodedata.normalize('NFC', value).strip().replace('**', '')).strip()


def _name(value):
    value = re.sub(r'^(?:[-–•*]\s*)+', '', _line(value)).strip()
    numbered=bool(re.match(r'^\d+[.)]\s+',value))
    value = re.sub(r'^\d+(?:[.)])?\s+', '', value).strip()
    if not value or len(value) > 140 or _HEADER.fullmatch(value) or _LABEL.fullmatch(value) or _NOT_NAME.match(value):
        return ''
    if re.search(r'(?i)\.(?:docx?|pdf|pptx?|xlsx?)$',value):return ''
    words = value.split()
    if numbered and len(words)<2:return ''
    if len(words) > 14:
        return ''
    for word in words:
        if not any(c.isalpha() for c in word) or any(not (c.isalpha() or unicodedata.category(c).startswith('M') or c in "-–’'.") for c in word):
            return ''
        particle = len(word) > 2 and word[:2].casefold() in {"d'", 'd’', "l'", 'l’'} and word[2].isupper()
        if word.casefold() not in _CONNECTORS and not word[0].isupper() and not particle:
            return ''
    return value


def parse_module_groups(value):
    """Return groups, consumed line indexes and remaining exact teacher text.

    A numbered group heading must be followed by actual names. Instructions
    such as 'Gruppe 1: Forklar udviklingen' remain ordinary teacher content.
    """
    lines = str(value or '').split('\n'); groups = []; consumed = set(); i = 0
    while i < len(lines):
        header = _HEADER.fullmatch(_line(lines[i]))
        if not header:
            i += 1
            continue
        members = []; member_lines = []; tail = header[2].strip()
        if tail:
            names = [_name(part) for part in re.split(r'\s*[;,]\s*', tail)]
            if len(names) >= 2 and all(names):
                members.extend(names)
            # A topic after the group number may be followed by a separate roster.
        end = i + 1
        while end < len(lines):
            if not lines[end].strip():
                end += 1
                continue
            name = _name(lines[end])
            if not name:
                break
            members.append(name); member_lines.append(end); end += 1
        if not members:
            i += 1
            continue
        group = dict(title='Gruppe ' + header[1], identifier=header[1], members=members)
        if tail and not (len(re.split(r'\s*[;,]\s*', tail)) >= 2 and all(_name(part) for part in re.split(r'\s*[;,]\s*', tail))):
            group['topic'] = tail
        groups.append(group); consumed.add(i); consumed.update(member_lines)
        previous = i - 1
        while previous >= 0 and not lines[previous].strip():
            previous -= 1
        if previous >= 0 and _LABEL.fullmatch(_line(lines[previous])):
            consumed.add(previous)
        i = end
    return dict(groups=groups, line_indexes=sorted(consumed), text='\n'.join(line for index, line in enumerate(lines) if index not in consumed).strip())


def own_assignment_group(item,student_name):
    """Use only this lesson's explicit rosters, including attached OCR rosters."""
    name=' '.join(unicodedata.normalize('NFC',str(student_name or '').split(',',1)[0]).casefold().split())
    if len(name.split())<2:return None
    fields=[dict(title=field,text=item.get(field,'')) for field in ('note','homework_text','other_text')]
    fields.extend(dict(title=link.get('title',''),text=link.get('text','')) for link in item.get('links',[]) if not link.get('error'))
    matches=[]
    for source in fields:
        for group in parse_module_groups(source['text'])['groups']:
            members=[' '.join(unicodedata.normalize('NFC',member).casefold().split()) for member in group['members']]
            if name in members:matches.append(dict(group,evidence=source['title']))
    identifiers={group['identifier'].casefold() for group in matches}
    if len(identifiers)!=1:return None
    group=matches[0];topics=set()
    if group.get('topic'):topics.add(group['topic'])
    for source in fields:
        parsed=parse_module_groups(source['text']);groups=parsed['groups']
        labels={};ambiguous=False
        for line in source['text'].splitlines():
            match=re.fullmatch(r'\s*(\d+)[.)]\s+([^\n?]{2,75})\s*',line)
            if not match:continue
            identifier=str(int(match[1]));label=match[2].strip()
            if (identifier in labels or _NOT_NAME.match(label)
                    or re.match(r'(?i)^(?:beregn|beskriv|redegør|sammenlign|calculate|describe|discuss|analyse|analyze|compare|make|prepare|present)\b',label)):
                ambiguous=True;break
            labels[identifier]=label
        # A numbered topic list with exactly the same complete number set as
        # the adjacent roster is an explicit one-to-one group allocation.
        ids={g['identifier'] for g in groups}
        if not ambiguous and len(ids)>=2 and ids==set(labels) and group['identifier'] in labels:
            topics.add(labels[group['identifier']])
    for field in ('note','homework_text','other_text'):
        for line in str(item.get(field,'')).splitlines():
            several=_SEVERAL.fullmatch(_line(line))
            if several:
                if group['identifier'].isdigit() and int(several[1])<=int(group['identifier'])<=int(several[2]) and several[3].strip(' –—-'):topics.add(several[3].strip(' –—-'))
                continue
            match=_HEADER.fullmatch(_line(line))
            if match and match[1].casefold()==group['identifier'].casefold() and match[2].strip():topics.add(match[2].strip())
    if len(topics)==1:group['assigned_topic']=next(iter(topics))
    return group


def cached_group_sections(item,group,cache):
    """Read the assigned numbered topic from the verified parent book page."""
    from urllib.parse import urlsplit,urlunsplit
    from lectio_core.books.book_hosts import is_book_url
    if not group or not str(group.get('identifier','')).isdigit() or not group.get('assigned_topic'):return []
    def words(text):return set(re.findall(r'[^\W\d_]{3,}',unicodedata.normalize('NFC',text).casefold()))
    wanted=words(group['assigned_topic']);result=[];seen=set()
    for link in item.get('links',[]):
        url=link.get('url','');parts=urlsplit(url)
        if not is_book_url(url) or not parts.fragment:continue
        parent=urlunsplit(parts._replace(fragment=''))
        if parent in seen:continue
        seen.add(parent);value=cache.get(parent)
        if not value or value.get('origin') not in {'reviewed-browser-content','verified-book-page'}:continue
        lines=value['text'].splitlines()
        candidates=[i for i,line in enumerate(lines) if re.match(r'^\s*'+re.escape(str(group['identifier']))+r'[.)]\s+',line) and wanted<=words(line)]
        if len(candidates)!=1:continue
        start=candidates[0];end=next((i for i in range(start+1,len(lines)) if re.match(r'^\s*\d+[.)]\s+',lines[i])),len(lines))
        text='\n'.join(lines[start:end]).strip()
        if len(text)<35:continue
        result.append(dict(title=lines[start].strip(),text=text,url=parent,source_file=str(cache.path(parent)),source_kind='tekst',
                           notice='Det oprindelige bogafsnit til din gruppes nummererede emne er læst i den kontrollerede kopi.'))
    return result


_ALLOCATION = re.compile(r'^\s*((?:kilde|tekst|source|text|fuente|texto)\s*\d+[a-z]?)\s*:\s*(\d+(?:\s*(?:\+|,|og|and|y|&)\s*\d+)+)\s*$', re.I)


def matrix_allocation(item, student_name=''):
    """'Kilde 7: 4 + 5 + 6' beside a roster of '• 4 Name' lines assigns sources by student number.

    The numbers are the students' places in their group, never question numbers.
    Returns the allocation and the student's own source when their number is known.
    """
    text = '\n'.join(str(item.get(k) or '') for k in ('note', 'homework_text', 'other_text'))
    allocation = {}
    for line in text.splitlines():
        found = _ALLOCATION.match(_line(line))
        if found:
            for number in re.findall(r'\d+', found[2]):allocation.setdefault(number, found[1].strip())
    if len(set(allocation.values())) < 2:return None
    roster = {}
    for line in text.splitlines():
        found = re.match(r'^\s*(?:[-–•*]\s*)+(\d+)[.)]?\s+(.+?)\s*$', unicodedata.normalize('NFC', line))
        if found and _name(found[2]):roster.setdefault(found[1], set()).add(' '.join(found[2].casefold().split()))
    # Only when the roster uses exactly these numbers is it a matrix allocation.
    if not roster or set(roster) - set(allocation):return None
    name = ' '.join(unicodedata.normalize('NFC', str(student_name or '').split(',', 1)[0]).casefold().split())
    own = [number for number, names in roster.items() if name and name in names]
    sources = list(dict.fromkeys(allocation.values()))
    return dict(sources=sources, allocation=allocation, own_number=own[0] if len(own) == 1 else '',
                own_source=allocation[own[0]] if len(own) == 1 else '')


def matrix_instruction(found):
    if not found:return ''
    listed = ', '.join(found['sources'])
    if found['own_source']:
        return ('MATRIXGRUPPER: Tallene ved ' + listed + ' er elevernes numre i grupperne, ikke spørgsmålsnumre. '
                'Eleven har nummer ' + found['own_number'] + ' og arbejder med ' + found['own_source'] + ': besvar alle '
                'arbejdsspørgsmål til den kilde. De andre kilder er gruppekammeraternes og besvares ikke.')
    return ('MATRIXGRUPPER: Tallene ved ' + listed + ' er elevernes numre i grupperne, ikke spørgsmålsnumre. '
            'Eleven står ikke på gruppelisten, så elevens egen kilde er ukendt: besvar alle arbejdsspørgsmål til hver af '
            + listed + ' under hver sin overskrift, og skriv kort øverst, at eleven bruger den kilde, eleven får tildelt. '
            'Det er ikke en mangel.')
