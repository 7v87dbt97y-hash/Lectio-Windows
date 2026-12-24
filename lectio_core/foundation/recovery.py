"""Explicit recovery of saved work. Never queues AI or overwrites an original file."""
import copy
import hashlib
import json
import math
import re
from pathlib import Path


class SavedRecovery:
    def __init__(self, output, item,extra_roots=()):
        self.root=Path(output).resolve();self.item=copy.deepcopy(item);self.trash=None;self.mapping={}
        self.roots=tuple(dict.fromkeys([self.root,*[Path(root).resolve() for root in extra_roots]]))
        key=item['id']
        if not re.fullmatch(r'[\w-]{1,100}',key):raise ValueError('Ugyldig besvarelse.')
        folders=sorted([folder for root in self.roots for folder in (root/'Papirkurv'/key).glob('*')],key=lambda p:p.name,reverse=True)
        for folder in folders:
            if not any(folder.resolve().is_relative_to(root) for root in self.roots):continue
            metadata=folder/'besvarelser.json'
            if not metadata.is_file():continue
            try:
                records=json.loads(metadata.read_text())
                record=next(r for r in records if isinstance(r,dict) and r.get('id')==key and not r.get('deleted'))
                index=folder/'filer.json'
                rows=json.loads(index.read_text()) if index.is_file() else []
                mapping={row['source']:row for row in rows if isinstance(row,dict) and all(isinstance(row.get(k),str) for k in ('source','name','sha256'))}
            except (OSError,ValueError,TypeError,StopIteration):continue
            # A damaged trash folder is skipped; an older intact one may still hold the answer.
            self.item=copy.deepcopy(record);self.trash=folder;self.mapping=mapping
            break
        if self.item.get('status') not in ('done','missing','error'):
            raise ValueError('Der blev ikke fundet en gemt besvarelse at gendanne.')

    def source(self, value, required=True):
        if not value:
            if required:raise ValueError('Den gemte fil mangler.')
            return None
        original=Path(value).resolve()
        if not any(original.is_relative_to(root) for root in self.roots):raise ValueError('Den gemte fil ligger uden for appens besvarelser.')
        if original.is_file():return original
        matches=[];row=self.mapping.get(str(original))
        if row and self.trash:
            target=(self.trash/row['name']).resolve()
            if not target.is_relative_to(self.trash.resolve()):raise ValueError('Ugyldig fil i papirkurven.')
            if target.is_file():
                if hashlib.sha256(target.read_bytes()).hexdigest()!=row['sha256']:raise ValueError('Den gemte fil i papirkurven er ændret.')
                matches=[target]
        elif self.trash:
            matches=[p for p in self.trash.iterdir() if p.is_file() and p.resolve().is_relative_to(self.trash.resolve()) and re.fullmatch(r'\d+-'+re.escape(original.name),p.name)]
        if len(matches)==1:return matches[0]
        if not required and not matches:return None
        raise ValueError('Filen kunne ikke findes entydigt i papirkurven: '+original.name)


def saved_question_answers(task_title, body, paragraphs):
    """Match exact task number, question labels and wording; never infer new answers."""
    def reference(title):
        found=re.match(r'(?i)(opgave|case)\s+(\d+)\.(\d+)',title.strip())
        return (found[1].casefold(),int(found[2]),int(found[3])) if found else title.casefold().strip()
    headings=list(re.finditer(r'(?m)^(#{1,2})\s+([^\n]+)\s*$',body))
    matches=[(i,h) for i,h in enumerate(headings) if reference(h[2])==reference(task_title)]
    if len(matches)!=1:raise ValueError('Det gemte svar kunne ikke matches entydigt med '+task_title+'.')
    index,heading=matches[0];end=headings[index+1].start() if index+1<len(headings) else len(body)
    text=body[heading.end():end]
    questions=[p for p in paragraphs if re.match(r'^[A-Z]+[.)]\s+',p['text']) and not p.get('writing_space')]
    if not questions:questions=[p for p in paragraphs if re.match(r'^\d+[.)]\s+',p['text']) and not p.get('writing_space')]
    answers=list(re.finditer(r'(?m)^###\s+([A-Za-z]+|\d+)[.)]\s+([^\n]+)\s*$',text))
    if len(answers)!=len(questions):raise ValueError(task_title+': ikke alle delspørgsmål har et gemt svar.')
    normalize=lambda value:' '.join(re.sub(r'[*`]', '',value).split()).casefold()
    result=[]
    for index,(question,answer) in enumerate(zip(questions,answers)):
        expected=re.match(r'^([A-Z]+|\d+)[.)]\s+(.+)',question['text'],re.S)
        if answer[1].upper()!=expected[1] or normalize(answer[2])!=normalize(expected[2].splitlines()[0]):
            raise ValueError(task_title+': det gemte svar passer ikke præcist til spørgsmål '+expected[1]+'.')
        segment=text[answer.end():answers[index+1].start() if index+1<len(answers) else len(text)].strip()
        segment=re.sub(r'^(?:\*\*Svar:?\*\*|Svar:)\s*','',segment).strip()
        if not segment:raise ValueError(task_title+': svar '+expected[1]+' er tomt.')
        result.append(dict(label=expected[1],text=segment))
    return result


def verify_excel_recovery(before, after, checks):
    """Formatting may uppercase question labels; every formula and result must survive."""
    errors=('#REF!','#DIV/0!','#VALUE!','#NAME?','#NUM!','#N/A','#SPILL!')
    if set(before)!=set(after):raise ValueError('Et ark mangler i den gendannede Excel-fil.')
    for sheet,cells in before.items():
        for address,cell in cells.items():
            saved=after[sheet].get(address)
            if not saved:raise ValueError('En celle mangler efter gendannelse: '+sheet+'!'+address)
            if cell.get('formula')!=saved.get('formula'):raise ValueError('En formel er ændret ved gendannelse.')
            original,value=cell.get('value'),saved.get('value')
            if original!=value and not (isinstance(original,str) and re.fullmatch(r'\s*[a-z][.)]\s*',original) and value==original.strip().upper()):
                raise ValueError('En celleværdi er ændret ved gendannelse: '+sheet+'!'+address)
            if isinstance(value,str) and value.startswith(errors):raise ValueError('Excel-filen indeholder en formelfejl.')
    for check in checks:
        actual=after.get(check['sheet'],{}).get(check['cell'],{}).get('value');expected=check['expected']
        if isinstance(actual,bool) or not isinstance(actual,(int,float)) or not math.isclose(actual,expected,rel_tol=1e-8,abs_tol=1e-8):
            raise ValueError('Kontroltallet stemmer ikke: '+check['sheet']+'!'+check['cell'])
