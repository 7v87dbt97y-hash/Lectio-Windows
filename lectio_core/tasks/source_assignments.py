"""Find named historical sources within the chapter the teacher actually linked."""
import re
from pathlib import Path

# The teacher asks the class to work on the linked sources, not only to read them.
SOURCE_WORK=re.compile(r'(?i)\bkilde(?:opgave|arbejde)\b|\b(?:arbejd\w*\s+med|gennemgå\w*|analys[eé]r\w*|besvar\w*|dykker\s+(?:vi\s+)?ned\s+i)\s+(?:de\s+)?kilder\w*')


def is_source_work(instruction):
    return bool(SOURCE_WORK.search(instruction or ''))


def source_assignment_references(instruction):
    return list(dict.fromkeys('.'.join(str(int(n)) for n in match[1].split('.'))
                             for match in re.finditer(r'(?i)\bkilde\s+(\d+(?:\.\d+)*)(?![\d.])',instruction)))


def scoped_source_assignments(instruction,entries,readings,reader=None):
    numbers=source_assignment_references(instruction)
    known={str(Path(entry['path']).resolve()) for entry in entries if entry.get('path')}
    chapters={Path(value).resolve().parent for reading in readings
              if (value:=reading.get('source_file') or reading.get('file')) and str(Path(value).resolve()) in known}
    selected=[];errors=[]
    for number in numbers:
        pattern=re.compile(r'^KILDE\s+0*'+re.escape(number)+r'(?![\d.])(?:\s|:|$)',re.I)
        matches={ (str(Path(entry['path']).resolve()),entry['title']):entry for entry in entries
                  if entry.get('kind') in {'opgave','case'} and entry.get('path')
                  and Path(entry['path']).resolve().parent in chapters and pattern.match(entry['title'])}
        # Imported books index the parent page (e.g. Christopher Columbus).
        # Its source headings are real subsections, bounded in the original Word file.
        if reader:
            for parent in entries:
                if not parent.get('path') or Path(parent['path']).resolve().parent not in chapters:continue
                for heading in re.findall(r'(?m)^KILDE\s+\d+(?:\.\d+)*\s*:[^\n]+',parent.get('text','')):
                    if pattern.match(heading) and (entry:=reader(parent,heading)):
                        matches[(str(Path(entry['path']).resolve()),entry['title'])]=entry
        if len(matches)==1:selected.append(next(iter(matches.values())))
        else:errors.append(dict(title='Kilde '+number,source_kind='opgave',source_file='',text='',
                                error='Kilde '+number+' kunne ikke findes entydigt i det kapitel, læreren har henvist til. Andre kapitlers kilder med samme nummer bruges ikke.'))
    return selected,errors
