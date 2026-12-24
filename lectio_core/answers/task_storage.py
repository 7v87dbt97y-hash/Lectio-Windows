"""Human-readable subject/topic folders and durable task-file placement."""
from __future__ import annotations

import json
import re
import os
import threading
import unicodedata
from pathlib import Path

from lectio_core.foundation.config import SUBJECT_LABELS, ORIGINAL_INSTALL
from lectio_core.foundation.storage import atomic_json, load_json
from lectio_core.answers.task_documents import task_display_title

EXCEL_EXTENSIONS=frozenset({'.xlsx','.xls','.xlsm','.xlsb'})


def excel_role(role):
    return 'Svar' if role in ('Besvarelse','Excel-svar') else 'Opgaveark' if role=='Opgaveopsætning' else 'Materiale'


def excel_filename(title,payload,role,chat_id,extension,version=1):
    subject=next((code for code,label in SUBJECT_LABELS.items() if label==payload.get('subject')),'Lectio')
    context=module_folder(payload,chat_id)
    suffix=' – '+excel_role(role)+' – '+subject+' – '+context+(' – Version '+str(version) if version>1 else '')
    return component(title.replace(':',' – '),limit=max(20,190-len(suffix.encode('utf-8'))))+suffix+extension


def component(value, fallback='Opgave', limit=110):
    text = unicodedata.normalize('NFC', str(value or ''))
    text = re.sub(r'[/\\<>:"|?*\x00-\x1f]', ' ', text)
    text = ' '.join(text.split()).strip(' .–-') or fallback
    while len(text.encode('utf-8')) > limit:text = text[:-1].rstrip(' .–-')
    return text or fallback


def clean_task_title(title):
    title = ' '.join(str(title or 'Opgave').split())
    title = re.sub(r'\s*[–-]\s*(?:Opgave|Besvaret|Besvarelse)\s*\d{12,}\b', '', title, flags=re.I)
    title = re.sub(r'\s*[–-]\s*(?:Opgaveopsætning|Besvarelse|Excel)\s*$', '', title, flags=re.I)
    return re.sub(r'(?i)(\b(?:opgave|case)\s+\d+\.)0+(\d+)', r'\1\2', title)


def chapter_title(value):
    match = re.search(r'(?:^|/)(?:Kapitel\s+)?\d{1,2}\s*[–-]\s*([^/]+)', str(value or ''))
    return re.sub(r'\s*\([AB]\)\s*$', '', match[1]).strip() if match else ''


HISTORY_TOPICS = [
    ('Aztekerriget og den spanske erobring', r'aztek|cort[eé]s|tenochtitl'),
    ('Enevælden og Ludvig XIV', r'enevæld|solkong|ludvig\s*(?:xiv|14)|louis de rouroy|gud skaber konger|kongens brevspion|religionsfriheden|morgenkur'),
    ('Industrialiseringen i England', r'industrielle revolution|industrialisering|engelske landbrug|bill of rights|glorious revolution'),
    ('Den franske revolution', r'franske revolution|bastillen|robespierre'),
    ('Første Verdenskrig', r'første verdenskrig|1\.? verdenskrig|skyttegrav'),
    ('Anden Verdenskrig', r'anden verdenskrig|2\.? verdenskrig|holocaust|nazisme'),
    ('Den kolde krig', r'kolde krig|jerntæppe|cubakrise'),
    ('Reformationen', r'reformation|martin luther'),
    ('Kildekritik og historisk metode', r'kildekrit|historisk metode'),
]


def topic_name(subject, payload=None, task=None, chapters=None):
    payload, task = payload or {}, task or {}
    explicit = task.get('topic') or payload.get('topic')
    if explicit:return component(explicit)
    title = clean_task_title(task.get('task_title') or task.get('document_title') or task.get('title') or '')
    content = '\n'.join(str(task.get(k, '')) for k in ('text', 'source_file', 'task_source_file'))
    module = '\n'.join(str(payload.get(k, '')) for k in ('title', 'note', 'homework_text', 'other_text'))
    if subject == 'Historie':
        if ';' in title:
            course = re.search(r'["“]([^"”\n]{8,100})["”]', payload.get('homework_text', ''))
            if course:return component(course[1].replace(' - ', ' – '))
        # The task itself wins over a module containing several periods/events.
        for text in (title + '\n' + task.get('text', ''), module):
            for topic, pattern in HISTORY_TOPICS:
                if re.search(pattern, text, re.I):return topic
    for source in [task.get('task_source_file'), task.get('source_file')] + [s.get('file') or s.get('source_file') for s in payload.get('sources', []) if isinstance(s, dict)]:
        if source:
            chapter = chapter_title(source)
            if chapter:return component(chapter)
    number = re.match(r'(?i)(?:opgave|case)\s+(\d+)\.', title)
    if number and chapters and (subject, int(number[1])) in chapters:
        return component(chapters[subject, int(number[1])])
    text = title + '\n' + content + '\n' + module
    rules = {
        'Afsætning': [('International produktstrategi', r'bold drinks|international produkt'), ('Prisstrategi', r'positioneringskort|prisgaranti|prismatch'), ('Distribution', r'distribution|økologiske landmænd'), ('Priselasticitet', r'hansen.*netto|krydspris|priselastic')],
        'Virksomhedsøkonomi': [('Indgående logistik', r'indgående logistik|wilson|indkøbsstørrelse'), ('Investeringer', r'investering|nettobetalingsstrøm|fenster'), ('Optimering af knappe resurser', r'knap.*(?:kapacitet|resurs)|lineær programmering'), ('Logistik', r'logistik|leveringsservice')],
        'Dansk': [('Det moderne gennembrud', r'dmg|moderne gennembrud|dukkehjem|karens jul|fattigliv'), ('Jeppe Aakjær – Karup Aa', r'karup\s*(?:aa|å)|pløjemanden'), ('Johannes V. Jensen – På Memphis Station', r'memphis|johannes v\.? jensen')],
        'Engelsk': [('Grammatik', r'grammat|grammar'), ('Corporate activism', r'corporate activism|pride month|woke washing'), ('Reklameanalyse – Coca-Cola', r'coca.?cola'), ('Arbejdsliv og gigøkonomi', r'gig worker|gig economy|companies violate'), ('New Zealand – Kolonisering og identitet', r'new zealand|grandmother remembers|māori')],
        'Spansk': [('Soñar en Cubano', r'soñar|sonar en cubano'), ('Spansk hverdagsliv – Stambaren', r'stambaren|bar barón|bar baron'), ('Fodbold og identitet i Spanien', r'cl[aá]sico|real madrid|kound[eé]|barça')],
        'Studieområdet': [('SO6 – Nike og New Zealand', r'nike|why do it|new zealand'), ('SO6 – Vejledning og metode', r'so\s*6|mini.?sop')],
    }
    for topic, pattern in rules.get(subject, []):
        if re.search(pattern, text, re.I):return topic
    # Teacher-provided course names are more useful than a room/teacher code.
    quoted = re.search(r'["“»]([^"”«\n]{8,90})["”«]', payload.get('homework_text', ''))
    if quoted:return component(quoted[1])
    parts = re.split(r'\s+[–-]\s+', payload.get('title', ''))
    if len(parts) > 1 and not re.search(r'(?i)(?:modul|^3\w|^\d{1,2}:)', parts[-1]):return component(parts[-1])
    return 'Øvrige emner'


def module_folder(payload, chat_id):
    date = str(payload.get('module_date') or payload.get('date', ''))[:10]
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
        match = re.match(r'\w+\s+(\d{1,2})/(\d{1,2})\s', payload.get('title', ''))
        if match:
            year = str(payload.get('created', ''))[:4]
            if year.isdigit():date = f'{year}-{int(match[2]):02}-{int(match[1]):02}'
    number = re.search(r'(?i)(\d+)\.\s*modul', payload.get('title', ''))
    if date and re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):return date + (' – Modul ' + number[1] if number else '')
    if payload.get('assignment_id'):
        deadline=re.search(r'(\d{1,2})/(\d{1,2})[-/](\d{4})',str(payload.get('deadline','')))
        return f'Aflevering – {deadline[3]}-{int(deadline[2]):02}-{int(deadline[1]):02}' if deadline else 'Aflevering'
    return 'Uden dato'


class SubjectTaskStorage:
    def __init__(self, directory, desktop=None, books=None):
        self.directory = Path(directory)
        default_desktop=Path(os.environ['LECTIO_SUBJECT_DESKTOP']) if os.environ.get('LECTIO_SUBJECT_DESKTOP') else Path.home()/'Desktop' if ORIGINAL_INSTALL else self.directory/'Fagmapper'
        self.desktop = Path(desktop) if desktop is not None else default_desktop
        self.file = self.directory / 'subject-folders.json'; self.lock = threading.RLock()
        aliases = {'Afsætning': ['Afsætning', 'Afsætn1ng'], 'Virksomhedsøkonomi': ['Virksomheds Økonomi', 'Virksomhedsøkonomi']}
        self.roots = load_json(self.file, {}, validator=lambda d:isinstance(d, dict) and all(k in SUBJECT_LABELS.values() and isinstance(v, str) and Path(v).is_absolute() for k, v in d.items()))
        for subject in dict.fromkeys(SUBJECT_LABELS.values()):
            if subject not in self.roots:
                candidates = [self.desktop / name for name in aliases.get(subject, [subject])]
                self.roots[subject] = str(next((p for p in candidates if p.is_dir()), candidates[0]).resolve())
        atomic_json(self.file, self.roots)
        self.chapters = {}
        if books:
            for subject in self.roots:
                for folder in (Path(books) / subject).glob('Kapitel *'):
                    match = re.match(r'Kapitel\s+(\d+)\s*[–-]\s*(.+)', folder.name)
                    if match:self.chapters[subject, int(match[1])] = re.sub(r'\s*\([AB]\)$', '', match[2])

    def owned_roots(self):
        return [(Path(value) / 'Emner').resolve() for value in self.roots.values()]

    def owns(self, path):
        path = Path(path).resolve()
        return any(path.is_relative_to(root) for root in self.owned_roots())

    @staticmethod
    def needs_name_update(path, role):
        if Path(path).suffix.lower() in EXCEL_EXTENSIONS:
            return not re.search(r' – '+excel_role(role)+r' – (?:[A-ZÆØÅ]{2}|Lectio) – ',Path(path).stem)
        return role in ('Besvarelse','Excel-svar') and bool(re.search(r'\s+[–-]\s*Besvarelse$',Path(path).stem,re.I))

    def destination(self, payload, descriptor, chat_id, previous=None, *, reserved_names=()):
        previous=Path(previous) if previous and self.owns(previous) else None
        role=descriptor.get('document_role','')
        rename=previous and self.needs_name_update(previous,role)
        if previous and not descriptor.get('_presentation_title') and not rename:return previous
        subject = payload.get('subject')
        if subject not in self.roots:raise ValueError('Faget mangler en opgavemappe. Åbn modulet igen.')
        task = dict(descriptor)
        original = task.get('task_title') or task.get('document_title') or task.get('title') or Path(task.get('path', 'Opgave')).stem
        title = clean_task_title(task['document_title'] if task.get('_presentation_title') else task_display_title(dict(task,title=original)))
        topic = topic_name(subject, payload, task, self.chapters)
        if ';' in title:
            refs = re.findall(r'(?i)\bopgave\s+(\d+\.\d+)', title)
            page_groups=re.findall(r'(?i)(?:^|;)\s*Side\s+(\d+)\s*[–-]\s*Opgave\s+(\d+)\b',title)
            if len(page_groups)==len(title.split(';')) and len({page for page,_ in page_groups})==1:
                numbers=sorted({int(number) for _,number in page_groups})
                groups=str(numbers[0])+'–'+str(numbers[-1]) if len(numbers)>1 and numbers==list(range(numbers[0],numbers[-1]+1)) else ', '.join(map(str,numbers))
                title='Side '+page_groups[0][0]+' – Opgave '+groups
            # One numbered exercise with a case ("Opgave 18.2; Case 18.3") is not "Opgave 18.2–18.2".
            else:title = 'Opgave ' + refs[0] + ('–' + refs[-1] if refs[-1] != refs[0] else '') if refs else topic + ' – Samlet arbejde'
        extension = Path(task.get('path', '')).suffix.lower() or '.docx'
        name = component(title.replace(':', ' – '), limit=150) + extension
        excel=extension in EXCEL_EXTENSIONS
        if excel:name=excel_filename(title,payload,role,chat_id,extension)
        if extension in ('.md', '.txt') and role == 'Svartekst':name = 'Svartekst' + extension
        if previous and previous.name==name:return previous
        folder = Path(self.roots[subject]) / 'Emner' / component(topic) / 'Opgaver' / component(title) / module_folder(payload, chat_id)
        if rename and not descriptor.get('_presentation_title'):folder=previous.parent
        # Setup and answer keep the same task title without sharing one file.
        if role in ('Besvarelse','Excel-svar') and folder.name!='Svar' and not (excel and rename):folder /= 'Svar'
        if role == 'Svartekst':folder /= '.Lectio'
        # The newest version is always the main file: this returns the unchanged main path even when a
        # file is there; the caller moves that one aside with archive_main() before writing.
        # A kept older version stays where it is; it is not a new version of the main file.
        if previous and previous.parent.parent==folder/VERSIONS and same_version_chain(previous,folder/name):return previous
        if not excel:return folder/name
        with self.lock:
            # A workbook keeps the main name it already has, so the newest file always lands where it was.
            present=next((p for p in sorted(folder.glob('*'+extension)) if p.is_file() and same_version_chain(p,folder/name)),None)
            if present:return present
            # Excel cannot open two workbooks with one name. The present main is excluded: it is renamed
            # "… – Version N" when archived. A bare name gives no folder and stays reserved.
            reserved={name_key(value) for value in reserved_names if not (Path(value).is_absolute() and Path(value).parent==folder and same_version_chain(Path(value),folder/name))}
            version=1
            while name_key(name) in reserved:
                version+=1;name=excel_filename(title,payload,role,chat_id,extension,version)
        return folder/name


VERSIONS='Versioner'
VERSION_SUFFIX=re.compile(r' – Version (\d+)$')
NEWEST_MARK='.nyeste-er-hovedfilen.json'


def name_key(value):
    return unicodedata.normalize('NFC',Path(value).stem).casefold()


def version_base(path):
    """A file's name without an Excel version suffix; Word and text versions keep the exact name."""
    path=Path(path)
    return (VERSION_SUFFIX.sub('',path.stem) if path.suffix.lower() in EXCEL_EXTENSIONS else path.stem)+path.suffix.lower()


def same_version_chain(path,main):
    path,main=Path(path),Path(main)
    if path.suffix.lower()!=main.suffix.lower():return False
    if path.suffix.lower() not in EXCEL_EXTENSIONS:return unicodedata.normalize('NFC',path.name)==unicodedata.normalize('NFC',main.name)
    return unicodedata.normalize('NFC',version_base(path))==unicodedata.normalize('NFC',version_base(main))


def kept_versions(main):
    """Older versions of `main`, as {N: path} from <folder>/Versioner/Version N/."""
    main=Path(main);found={}
    for folder in (main.parent/VERSIONS).glob('Version *'):
        if not folder.name[8:].isdigit() or not folder.is_dir():continue
        for path in folder.iterdir():
            if path.is_file() and not path.name.startswith(('.','~$')) and same_version_chain(path,main):found[int(folder.name[8:])]=path
    return dict(sorted(found.items()))


def version_name(main,number):
    """Workbooks carry the number in the name as well, so an old and the new one can be open in Excel together."""
    main=Path(main)
    if main.suffix.lower() not in EXCEL_EXTENSIONS:return main.name
    return VERSION_SUFFIX.sub('',main.stem)+' – Version '+str(number)+main.suffix


def next_version_path(main,reserved=()):
    """The next own number: the first file ever is Version 1, the next 2 … An existing file is never overwritten."""
    main=Path(main);number=max(kept_versions(main),default=0)+1
    taken={name_key(value) for value in reserved}
    while True:
        target=main.parent/VERSIONS/('Version '+str(number))/version_name(main,number)
        if not target.exists() and not (main.suffix.lower() in EXCEL_EXTENSIONS and name_key(target) in taken):return target
        number+=1


def newest_is_main(main):
    """The mark the migration reads: this file's versions already follow "newest is the main file"."""
    return unicodedata.normalize('NFC',version_base(main)) in _marked(main)


def _marked(main):
    # Read only (no recovery copies): the migration's dry run must not write anything.
    try:names=json.loads((Path(main).parent/VERSIONS/NEWEST_MARK).read_text(encoding='utf-8'))
    except (OSError,ValueError):return []
    return [n for n in names if isinstance(n,str)] if isinstance(names,list) else []


def mark_newest_is_main(main):
    mark=Path(main).parent/VERSIONS/NEWEST_MARK;names=_marked(main)
    key=unicodedata.normalize('NFC',version_base(main))
    if key not in names:mark.parent.mkdir(parents=True,exist_ok=True);atomic_json(mark,sorted(names+[key]),backup=False)


def archive_main(main,reserved=(),ready=None,before=None):
    """Move the present main file into its own Versioner/Version N and return that path.

    The main path is never empty for longer than a rename: `ready` (the new file, fully written beside the
    main by staged_copy) replaces it right after the old one moved. `before(kept)` runs first, so the
    records naming the old main are saved pointing at its version path before anything moves. A crash
    then leaves: nothing moved (the next claim picks the same next free Version N, so the saved records
    are right again), the old file in its version and no main (the next write puts the new one there),
    or both in place. Renames on one volume are atomic; no file is ever lost.
    """
    main=Path(main);kept=next_version_path(main,reserved);kept.parent.mkdir(parents=True,exist_ok=True)
    if kept.exists():raise FileExistsError(str(kept))
    if before is not None:before(kept)
    os.rename(main,kept)
    if ready is not None:os.replace(ready,main)
    mark_newest_is_main(main)
    return kept


def staged_copy(source,target,prepare=None):
    """A full copy of source written beside target under a hidden temporary name (same folder, so the
    final move is a rename), prepared by prepare(path) when given; returns its path. The caller moves it
    into place (archive_main's `ready`, or os.replace) and removes it if it was not used."""
    import shutil,tempfile
    target=Path(target);target.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.'+target.stem+'-',suffix=target.suffix,dir=target.parent)
    os.close(fd)
    try:
        shutil.copy2(source,name)
        if prepare is not None:prepare(Path(name))
    except BaseException:
        Path(name).unlink(missing_ok=True);raise
    return Path(name)


def repoint_paths(value,moved):
    """Replace every stored path string that names a moved file, in place; returns [(old, new)].

    `moved` maps old -> new paths. A record's "name" follows its "path" (a workbook's name changes).
    Matching is exact after NFC normalisation, so free text that merely mentions a path is untouched.
    """
    table={}
    for old,new in moved.items():
        for form in (str(old),str(Path(old).resolve()) if Path(old).is_absolute() else str(old)):table[unicodedata.normalize('NFC',form)]=str(new)
    changes=[]
    def swap(text):
        new=table.get(unicodedata.normalize('NFC',text)) if isinstance(text,str) else None
        if new is not None:changes.append((text,new))
        return new
    def walk(node):
        if isinstance(node,dict):
            for key,item in list(node.items()):
                new=swap(item)
                if new is None:walk(item);continue
                if key in ('path','full_name') and node.get('name')==Path(item).name:node['name']=Path(new).name
                node[key]=new
        elif isinstance(node,list):
            for index,item in enumerate(node):
                new=swap(item)
                if new is None:walk(item)
                else:node[index]=new
    walk(value)
    return changes
