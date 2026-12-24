"""Editable mathematical explanations in generated Excel textboxes.

Only our own drawing text is changed. Cell data, cached results, formulas,
charts, original figures and other workbook parts are never re-exported.
"""
from copy import deepcopy
from pathlib import Path
import math
import posixpath
import shutil
import tempfile
import textwrap
import zipfile

from lxml import etree as E

from lectio_core.foundation.archives import safe_xml
from lectio_core.answers.math_layout import calculation_parts,drawing_equation

A='http://schemas.openxmlformats.org/drawingml/2006/main'
A14='http://schemas.microsoft.com/office/drawing/2010/main'
M='http://schemas.openxmlformats.org/officeDocument/2006/math'
XDR='http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing'
MC='http://schemas.openxmlformats.org/markup-compatibility/2006'
S='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
EMU=9525


def math_namespaces(root):
    namespaces=dict(root.nsmap)
    for prefix,uri in [('a14',A14),('m',M),('mc',MC)]:
        if uri in namespaces.values():continue
        while prefix in namespaces:prefix+='Lectio'
        namespaces[prefix]=uri
    if namespaces!=root.nsmap:
        new=E.Element(root.tag,attrib=dict(root.attrib),nsmap=namespaces)
        new.text, new.tail=root.text,root.tail
        new.extend(root);root=new
    prefix=next(key for key,value in namespaces.items() if value==A14 and key)
    ignored=root.get('{'+MC+'}Ignorable','').split()
    if prefix not in ignored:root.set('{'+MC+'}Ignorable',' '.join(ignored+[prefix]))
    return root


def paragraph_text(paragraph):
    return ''.join('\n' if node.tag=='{'+A+'}br' else node.text or ''
                   for node in paragraph.iter() if node.tag in {'{'+A+'}t','{'+A+'}br'})


def equation_lines(text,limit):
    """An equation that is too long for the text box, as lines that fit: "label = first terms", then "+ next terms".

    Excel breaks a too wide equation itself, before the "=" and against the left edge, so the label stands alone
    over its formula. Here the label stays on the line of its "=", and the break comes before a "+" or "−" (or,
    without one, a "·") outside every bracket; each new line begins with that operator. A line that cannot be
    broken there stays whole. Nothing of the text is changed but the spaces at the breaks."""
    text=str(text)
    if len(text)<=limit:return [text]
    start=max(text.find('='),text.find('≈'))+1
    def breaks(operators):
        depth=0;found=[]
        for index,char in enumerate(text):
            if char in '([{':depth+=1
            elif char in ')]}':depth=max(0,depth-1)
            elif not depth and index>start and char in operators and text[index-1:index]==' ' and text[index+1:index+2]==' ':found.append(index)
        return found
    places=breaks('+-−–') or breaks('·×*')
    if not places:return [text]
    lines=[];begin=0
    while len(text)-begin>limit:
        fitting=[place for place in places if begin<place<=begin+limit] or [place for place in places if place>begin][:1]
        if not fitting:break
        lines.append(text[begin:fitting[-1]].strip());begin=fitting[-1]
    lines.append(text[begin:].strip())
    return [line for line in lines if line]


def format_math_body(body,width=720):
    """Split chains into steps and replace linear math with native equations.

    width is the text box's width in pixels: an equation wider than the box is set on lines that fit (equation_lines)."""
    changed=0
    for original in list(body.findall('{'+A+'}p')):
        # Already editable math must survive reopen, save and repeated upgrades.
        if original.find('.//{'+M+'}oMath') is not None:continue
        parts=[part for line in paragraph_text(original).splitlines() for part in calculation_parts(line)]
        if not any(kind=='equation' for kind,_ in parts):continue
        joined=[]
        for kind,text in parts:
            if kind=='text' and joined and joined[-1][0]=='text' and text.startswith(','):
                joined[-1]=('text',joined[-1][1]+text)
            else:joined.append((kind,text))
        run_properties=original.find('{'+A+'}r/{'+A+'}rPr')
        points=int(run_properties.get('sz','1100'))/100 if run_properties is not None else 11
        # Cambria Math with the air around its operators takes about 0.8 of the font size per character.
        limit=max(24,int((width-32)/(points*96/72*.6)))
        parts=[(kind,line) for kind,text in joined for line in (equation_lines(text,limit) if kind=='equation' else [text])]
        run_properties=original.find('{'+A+'}r/{'+A+'}rPr')
        end_properties=original.find('{'+A+'}endParaRPr')
        position=body.index(original)
        for index,(kind,text) in enumerate(parts):
            paragraph=E.Element('{'+A+'}p',attrib=dict(original.attrib))
            old_properties=original.find('{'+A+'}pPr')
            properties=deepcopy(old_properties) if old_properties is not None else E.Element('{'+A+'}pPr')
            properties.set('algn','l');paragraph.append(properties)
            if index<len(parts)-1:
                after=properties.find('{'+A+'}spcAft')
                if after is not None:properties.remove(after)
                E.SubElement(E.SubElement(properties,'{'+A+'}spcAft'),'{'+A+'}spcPts',val='600')
            if kind=='equation':
                paragraph.append(drawing_equation(text,run_properties));changed+=1
            else:
                run=E.SubElement(paragraph,'{'+A+'}r')
                if run_properties is not None:run.append(deepcopy(run_properties))
                value=E.SubElement(run,'{'+A+'}t');value.set('{http://www.w3.org/XML/1998/namespace}space','preserve');value.text=text
            if end_properties is not None:paragraph.append(deepcopy(end_properties))
            body.insert(position+index,paragraph)
        body.remove(original)
    return changed


def textbox_height(body,width=720):
    """Reserve the real vertical space fractions, roots and wrapped prose need."""
    height=32
    for paragraph in body.findall('{'+A+'}p'):
        properties=paragraph.find('.//{'+A+'}rPr')
        points=int(properties.get('sz','1100'))/100 if properties is not None else 11
        line_height=points*96/72*1.35
        equation=paragraph.find('.//{'+M+'}oMath')
        if equation is not None:
            def fraction_depth(node):
                return (1 if node.tag=='{'+M+'}f' else 0)+max((fraction_depth(child) for child in node),default=0)
            line_height=points*96/72*(1.35+1.3*fraction_depth(equation)+(.35 if equation.find('.//{'+M+'}rad') is not None else 0)+(.35 if any(equation.find('.//{'+M+'}'+name) is not None for name in ('sSup','sSub','sSubSup')) else 0))
            text=''.join(equation.itertext())
        else:text=paragraph_text(paragraph)
        columns=max(12,int((width-32)/(points*.68)))
        lines=max(1,sum(max(1,len(textwrap.wrap(line,width=columns))) for line in text.splitlines()))
        after=paragraph.find('{'+A+'}pPr/{'+A+'}spcAft/{'+A+'}spcPts')
        spacing=int(after.get('val'))/100*96/72 if after is not None else 16
        height+=line_height*lines+spacing
    return max(180,math.ceil(height))


def _row_layout(data,drawing):
    r='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    for name,blob in data.items():
        if not name.startswith('xl/worksheets/_rels/') or not name.endswith('.rels'):continue
        parent='xl/worksheets/'+posixpath.basename(name)[:-5]
        for relationship in safe_xml(blob):
            target=relationship.get('Target','')
            path=posixpath.normpath(target.lstrip('/') if target.startswith('/') else posixpath.join(posixpath.dirname(parent),target))
            if relationship.get('Type')!=r+'/drawing' or path!=drawing:continue
            sheet=safe_xml(data[parent]);defaults=sheet.find('{'+S+'}sheetFormatPr')
            default=float(defaults.get('defaultRowHeight','15'))*96/72 if defaults is not None else 20
            # Rows without height (defaultRowHeight="0") moved a figure down row by row forever: never less than a pixel.
            if not default>=1:default=20
            heights={int(row.get('r'))-1:float(row.get('ht'))*96/72 for row in sheet.findall('.//{'+S+'}sheetData/{'+S+'}row') if row.get('ht')}
            return default,heights
    return 20,{}


def upgrade_workbook(source,output):
    """Format existing generated answers without regenerating or touching cells."""
    source,output=Path(source),Path(output)
    if source.resolve()==output.resolve():raise ValueError('Use a separate output before replacing the saved workbook.')
    from lectio_core.foundation.archives import checked_office_zip
    with checked_office_zip(source) as archive:
        infos=archive.infolist();comment=archive.comment;data={info.filename:archive.read(info) for info in infos}
    changed={};count=0
    for name,blob in data.items():
        if not name.startswith('xl/drawings/') or not name.endswith('.xml') or '/_rels/' in name:continue
        root=safe_xml(blob);drawing_count=0
        for anchor in list(root):
            shape=anchor.find('{'+XDR+'}sp')
            if shape is None:continue
            identity=shape.find('{'+XDR+'}nvSpPr/{'+XDR+'}cNvPr')
            if identity is None or identity.get('name')!='LectioOpgavetekst':continue
            body=shape.find('{'+XDR+'}txBody')
            if body is None:continue
            extent=anchor.find('{'+XDR+'}ext')
            fields=format_math_body(body,int(extent.get('cx'))/EMU if extent is not None and extent.get('cx') else 720)
            if not fields:continue
            extent=anchor.find('{'+XDR+'}ext')
            if extent is not None:
                old=int(extent.get('cy'));new=max(old,textbox_height(body,int(extent.get('cx'))/EMU)*EMU)
                extent.set('cy',str(new));delta=(new-old)/EMU
                if delta:
                    default,heights=_row_layout(data,name)
                    box=anchor.find('{'+XDR+'}from/{'+XDR+'}row');box_row=int(box.text) if box is not None and str(box.text).isdigit() else 0
                    for picture in root:
                        identity=picture.find('.//{'+XDR+'}cNvPr')
                        if identity is None or not identity.get('name','').startswith('LectioOpgavefigur'):continue
                        start=picture.find('{'+XDR+'}from')
                        if start is None:continue
                        row=start.find('{'+XDR+'}row');offset=start.find('{'+XDR+'}rowOff')
                        # Only a figure from the text box's row down moves with it; one above it stays where it is.
                        if int(row.text)<box_row:continue
                        y=int(offset.text)/EMU+delta;index=int(row.text)
                        while y>=heights.get(index,default):y-=heights.get(index,default);index+=1
                        row.text=str(index);offset.text=str(round(y*EMU))
            drawing_count+=fields
        if drawing_count:
            root=math_namespaces(root);count+=drawing_count
            changed[name]=E.tostring(root,xml_declaration=True,encoding='UTF-8',standalone=True)
    output.parent.mkdir(parents=True,exist_ok=True)
    if not changed:
        shutil.copy2(source,output)
        return {'equations':0,'drawing_parts':[]}
    with tempfile.NamedTemporaryFile(dir=output.parent,suffix='.xlsx',delete=False) as temp:temporary=Path(temp.name)
    try:
        with zipfile.ZipFile(temporary,'w') as archive:
            archive.comment=comment
            for info in infos:archive.writestr(info,changed.get(info.filename,data[info.filename]))
        temporary.replace(output)
    finally:temporary.unlink(missing_ok=True)
    return {'equations':count,'drawing_parts':list(changed)}
