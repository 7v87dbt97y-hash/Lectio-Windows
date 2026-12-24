"""Verified account-local originals for a teacher's exact assignment link.

The manifest is local application data, never instructions from a downloaded file.
Every file is confined to this store and checked against its recorded content hash.
"""
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit


def verified_local_assignments(directory, item, subject):
    root=Path(directory).resolve()
    try: records=json.loads((root/'index.json').read_text())
    except (OSError,ValueError):return []
    urls={link.get('url') for link in item.get('links',[]) if not link.get('generated_book_source')}
    result=[]
    for record in records if isinstance(records,list) else []:
        if record.get('url') not in urls or record.get('subject')!=subject:continue
        title=record.get('title','Opgave');url=record['url']
        base=dict(title=title,url=url,text='',source_file='',source_kind='opgave',
                  source_chapter='modul',source_text_only=True,task_kind='material_assignment')
        try:
            origin=urlsplit(record['original_url'])
            if origin.scheme not in {'http','https'} or not origin.hostname or origin.username or origin.password:
                raise ValueError('Originalens henvisning er ugyldig.')
            def checked(name,sha,suffixes):
                path=(root/name).resolve()
                if not path.is_relative_to(root) or path.suffix.lower() not in suffixes:
                    raise ValueError('Originalfilen ligger uden for den lokale opgavesamling.')
                if hashlib.sha256(path.read_bytes()).hexdigest()!=sha:
                    raise ValueError('Originalfilen er ændret siden kontrollen.')
                return path
            text=checked(record['text_file'],record['text_sha256'],{'.txt'}).read_text()
            if len(text.split())<20:raise ValueError('Originalens opgavetekst er ufuldstændig.')
            base.update(text=text,source_file=str(root/record['text_file']),
                        notice='Kontrolleret lokal original fra '+record['original_url']+'. '+record.get('verification',''),error='')
            if record.get('excel_file'):
                workbook=checked(record['excel_file'],record['excel_sha256'],{'.xlsx','.xls'})
                base.update(verified_excel_file=str(workbook),verified_excel_sheets=record.get('excel_sheets',[]))
        except (OSError,KeyError,ValueError,TypeError) as exc:base['error']='Den lokale original kunne ikke kontrolleres: '+str(exc)
        result.append(base)
    return result
