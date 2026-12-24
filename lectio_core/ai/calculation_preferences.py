"""Method references describe calculation dependencies, never document formatting."""
import copy
import hashlib
import json
import posixpath
import re
import unicodedata
from xml.etree import ElementTree as ET
from lectio_core.foundation.archives import checked_office_zip


def _cell_position(address):
    match=re.fullmatch(r'([A-Z]+)([1-9]\d*)',address.upper());column=0
    if not match:raise ValueError('Ugyldig formelposition i eksemplet.')
    for letter in match[1]:column=column*26+ord(letter)-64
    return column,int(match[2])


def _shared_formula(formula,origin,destination):
    start=_cell_position(origin);end=_cell_position(destination);dx=end[0]-start[0];dy=end[1]-start[1]
    def shift(match):
        column,row=_cell_position(match[2]+match[4])
        if column>16384 or row>1048576:return match[0]
        column+=0 if match[1] else dx;row+=0 if match[3] else dy
        if column<1 or row<1:raise ValueError('En fællesformel peger uden for regnearket.')
        letters=''
        while column:column,part=divmod(column-1,26);letters=chr(65+part)+letters
        return match[1]+letters+match[3]+str(row)
    # Strings and quoted sheet names never contain shiftable references.
    tokens=re.split(r'("(?:[^"]|"")*"|\'(?:[^\']|\'\')*\')',formula)
    return ''.join(token if i%2 else re.sub(r'(?<![\w.])(\$?)([A-Z]{1,3})(\$?)([1-9]\d{0,6})(?![\w.(])',shift,token) for i,token in enumerate(tokens))


def calculation_analysis(path,method):
    ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'};s='{'+ns['s']+'}'
    sheets=[]
    with checked_office_zip(path) as archive:
        if any('vbaProject' in name or name.endswith('.bin') and 'activeX' in name for name in archive.namelist()):raise ValueError('Vælg en fil uden makroer eller aktive objekter.')
        strings=[]
        if 'xl/sharedStrings.xml' in archive.namelist():strings=[''.join(node.itertext()) for node in ET.fromstring(archive.read('xl/sharedStrings.xml')).findall('s:si',ns)]
        rels={node.get('Id'):node.get('Target') for node in ET.fromstring(archive.read('xl/_rels/workbook.xml.rels'))}
        for sheet in ET.fromstring(archive.read('xl/workbook.xml')).findall('s:sheets/s:sheet',ns)[:12]:
            target=rels.get(sheet.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'),'')
            name=target.lstrip('/') if target.startswith('/') else posixpath.normpath('xl/'+target)
            if name not in archive.namelist():continue
            labels=[];formulas=[]
            cells=ET.fromstring(archive.read(name)).findall('s:sheetData/s:row/s:c',ns)
            shared={f.get('si'):(cell.get('r',''),f.text) for cell in cells if (f:=cell.find(s+'f')) is not None and f.get('t')=='shared' and f.text}
            for cell in cells:
                formula=cell.find(s+'f');address=cell.get('r','')
                if formula is not None:
                    expression=formula.text
                    if not expression and formula.get('t')=='shared' and formula.get('si') in shared:
                        origin,master=shared[formula.get('si')];expression=_shared_formula(master,origin,address)
                    if not expression:raise ValueError('En formel i eksemplet kunne ikke læses: '+address)
                    if len(formulas)<600:formulas.append(dict(cell=address,formula='='+expression,references=list(dict.fromkeys(re.findall(r'\$?[A-Z]{1,3}\$?[1-9]\d*',expression)))))
                    continue
                kind=cell.get('t');value=cell.findtext(s+'v','')
                if kind=='s':value=strings[int(value)] if value.isdigit() and int(value)<len(strings) else ''
                elif kind=='inlineStr':value=''.join(cell.find(s+'is').itertext()) if cell.find(s+'is') is not None else ''
                else:continue
                if value.strip() and len(labels)<150:labels.append(dict(cell=address,text=value[:160]))
            sheets.append(dict(name=sheet.get('name',''),labels=labels,formulas=formulas))
    if not any(sheet['formulas'] for sheet in sheets):raise ValueError('Referencefilen indeholder ingen læsbare formler.')
    return dict(format='xlsx',purpose='calculation',version=2,method=copy.deepcopy(method),sheets=sheets,
        capabilities=['formler','celleafhængigheder','beregningsmetode'],
        notice='Kun beregningsmetoden anvendes. Eksemplets tal, formatering, kolonneplacering og arkstruktur kopieres ikke.')


def calculation_versions(profile,task):
    text=unicodedata.normalize('NFKC','\n'.join(str(task.get(k,'') or '') for k in ('title','text','section_title','group_title'))).casefold()
    versions={}
    for reference in profile.get('calculation_references',[]):
        method=reference.get('analysis',{}).get('method',{})
        if not any(re.search(r'(?<!\w)'+re.escape(unicodedata.normalize('NFKC',term).casefold())+r'(?!\w)',text) for term in method.get('match_terms',[])):continue
        version=dict(sha256=reference.get('sha256'),method=method)
        versions[reference['id']]=hashlib.sha256(json.dumps(version,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    return versions


def scoped_calculation_references(profile,tasks):
    wanted={key for task in tasks for key in calculation_versions(profile,task)}
    return [copy.deepcopy(reference) for reference in profile.get('calculation_references',[]) if reference['id'] in wanted]
