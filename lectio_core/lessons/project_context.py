"""Find a uniquely named current project in the user's connected subject folders."""
import hashlib
import re
from pathlib import Path


def project_phase_sources(item):
    """An explicit current project phase does not assign the whole project guide."""
    instruction='\n'.join(str(item.get(k) or '') for k in ('note','homework_text'))
    if not re.search(r'(?i)\b(?:SO\s*\d+|SOP|DHO|SRP)\b',str(item.get('title',''))):return []
    if not re.search(r'(?i)\b(?:lav\w*|udarbejd\w*|skriv\w*|formuler\w*)\b[^\n.!?]{0,80}\bproblemformulering\w*',instruction):return []
    text=next(line.strip() for line in instruction.splitlines() if re.search(r'(?i)problemformulering',line))
    return [dict(title='Problemformulering',text=text+'\n\nUdarbejd kun problemformuleringen til den aktuelle projektfase. Brug den eksisterende lokale projektkladdes emne og elevens egne valg, hvis de findes. Gengiv den samlede problemformulering og dens delspørgsmål. Skriv ikke hele rapporten, afsluttende personlige evalueringer eller en præsentation fra senere projektfaser.',source_file='',source_kind='opgave',source_chapter='modul',source_text_only=True,task_kind='project_formulation',
                 project_support_urls=[link['url'] for link in item.get('links',[]) if re.search(r'(?i)elevvejledning|procesark|eksempler',link.get('title',''))])]


def local_project_sources(item,roots,reader):
    instruction='\n'.join(str(item.get(key) or '') for key in ('title','note','homework_text','other_text'))
    names={m.group().upper().replace(' ','') for m in re.finditer(r'(?i)\b(?:SO\s*\d+|SOP|DHO|SRP)\b',instruction)}
    numbered={name for name in names if re.fullmatch(r'SO\d+',name)}
    if len(numbered)==1 and names<=numbered|{'SOP'}:names=numbered
    if len(names)!=1:return []
    name=next(iter(names));candidates={}
    for root in dict.fromkeys(Path(r).resolve() for r in roots if r):
        if not root.is_dir():continue
        for path in root.glob('Emner/*/Opgaver/'+name+'/'+name+'.docx'):
            if path.is_symlink() or not path.resolve().is_relative_to(root):continue
            try:
                data=path.read_bytes()
                if len(data)>8_000_000:continue
                text=reader(data,'.docx')
                if len(text)<400 or not re.search(r'(?i)opgaveformulering',text) or '?' not in text:continue
                candidates.setdefault(hashlib.sha256(data).hexdigest(),(path,text))
            except (OSError,ValueError):continue
    # Two different current projects using the same identifier must not mix.
    if len(candidates)!=1:return []
    primary,text=next(iter(candidates.values()));paths=[(primary,text)]
    for path in sorted(primary.parent.glob('*.docx')):
        if path==primary or path.is_symlink() or not path.resolve().is_relative_to(primary.parent.resolve()):continue
        if not re.search(r'(?i)procesark|elevvejledning',path.stem) or re.search(r'(?i)eksempel',path.stem):continue
        try:
            if path.stat().st_size>8_000_000:continue
            paths.append((path,reader(path.read_bytes(),'.docx')))
        except (OSError,ValueError):continue
    result=[]
    for path,text in sorted(paths,key=lambda pair:(pair[0]!=primary,-pair[0].stat().st_mtime)):
        if not text.strip():continue
        result.append(dict(title=path.stem,text=text[:26000],source_file=str(path),url='',source_kind='project_context',
            notice='Aktuelt lokalt projektmateriale til '+name+'. Brugerens kladde og opgaveformulering er kontekst; faglige påstande skal stadig kontrolleres mod originalmaterialet. Dokumentet ændres ikke.',
            project_name=name,modified=path.stat().st_mtime))
    return result[:5]
