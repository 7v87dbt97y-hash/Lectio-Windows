"""Apply a workbook reference's formatting to newly generated answer sheets only.

The original task's sheets, values, formulas, drawings and relationships are never
rewritten.  This operates on OOXML parts instead of round-tripping the workbook.
"""
import copy
import hashlib
import os
import posixpath
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as E

S='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
P='http://schemas.openxmlformats.org/package/2006/relationships'
NS={'s':S,'r':R,'p':P}


def _tag(name):return '{'+S+'}'+name


def _archive(path):
    from lectio_core.foundation.archives import checked_office_zip
    with checked_office_zip(path):pass  # the same checks as every Office file (DOCTYPE, encryption, members)
    archive=zipfile.ZipFile(path)
    try:
        if sum(info.file_size for info in archive.infolist())>120*1024*1024:
            raise ValueError('Excel-referencen er for stor, når den pakkes ud.')
        return archive
    except Exception:
        archive.close();raise


def _sheets(archive):
    workbook=E.fromstring(archive.read('xl/workbook.xml'))
    relations=E.fromstring(archive.read('xl/_rels/workbook.xml.rels'))
    targets={item.get('Id'):item.get('Target','') for item in relations if item.get('TargetMode')!='External'}
    result={}
    for item in workbook.findall('s:sheets/s:sheet',NS):
        target=targets.get(item.get('{'+R+'}id'))
        if not target:continue
        part=posixpath.normpath(target.lstrip('/') if target.startswith('/') else posixpath.join('xl',target))
        if part.startswith('xl/') and part in archive.namelist():result[item.get('name')]=part
    return result


class _Styles:
    def __init__(self,source,destination,theme=None):
        self.source=source;self.destination=destination;self.cache={};self.theme=theme

    def concrete(self,node):
        if self.theme is None:return
        drawing='http://schemas.openxmlformats.org/drawingml/2006/main'
        color_names=['lt1','dk1','lt2','dk2','accent1','accent2','accent3','accent4','accent5','accent6','hlink','folHlink']
        for color in node.iter():
            index=color.get('theme')
            if index is None or not index.isdigit() or int(index)>=len(color_names):continue
            definition=self.theme.find('.//{'+drawing+'}clrScheme/{'+drawing+'}'+color_names[int(index)])
            if definition is None or not len(definition):continue
            value=definition[0].get('lastClr') or definition[0].get('val','')
            if len(value)!=6:continue
            try:
                tint=float(color.get('tint','0'));channels=[int(value[i:i+2],16) for i in (0,2,4)]
                channels=[max(0,min(255,round(channel*(1+tint) if tint<0 else channel*(1-tint)+255*tint))) for channel in channels]
            except ValueError:continue
            color.attrib.pop('theme',None);color.attrib.pop('tint',None);color.set('rgb','FF'+''.join(f'{channel:02X}' for channel in channels))
        for font in node.iter(_tag('font')):
            scheme=font.find(_tag('scheme'))
            if scheme is None:continue
            family='majorFont' if scheme.get('val')=='major' else 'minorFont'
            latin=self.theme.find('.//{'+drawing+'}fontScheme/{'+drawing+'}'+family+'/{'+drawing+'}latin')
            if latin is not None and latin.get('typeface'):
                name=font.find(_tag('name'))
                if name is None:name=E.SubElement(font,_tag('name'))
                name.set('val',latin.get('typeface'));font.remove(scheme)

    def group(self,name):
        group=self.destination.find(_tag(name))
        if group is None:
            group=E.Element(_tag(name))
            order=['numFmts','fonts','fills','borders','cellStyleXfs','cellXfs','cellStyles','dxfs','tableStyles','colors','extLst']
            at=next((i for i,child in enumerate(self.destination) if child.tag.rsplit('}',1)[-1] in order and order.index(child.tag.rsplit('}',1)[-1])>order.index(name)),len(self.destination))
            self.destination.insert(at,group)
        return group

    def component(self,group_name,identifier):
        identifier=int(identifier or 0);key=(group_name,identifier)
        if key in self.cache:return self.cache[key]
        source=self.source.find(_tag(group_name))
        if source is None or not 0<=identifier<len(source):return 0
        clone=copy.deepcopy(source[identifier]);self.concrete(clone);destination=self.group(group_name)
        signature=E.tostring(clone)
        match=next((i for i,node in enumerate(destination) if E.tostring(node)==signature),None)
        if match is None:match=len(destination);destination.append(clone);destination.set('count',str(len(destination)))
        self.cache[key]=match;return match

    def number_format(self,identifier):
        identifier=int(identifier or 0)
        if identifier<164:return identifier
        key=('numFmts',identifier)
        if key in self.cache:return self.cache[key]
        source=self.source.find(_tag('numFmts'))
        original=next((node for node in ([] if source is None else source) if node.get('numFmtId')==str(identifier)),None)
        if original is None:return 0
        destination=self.group('numFmts');code=original.get('formatCode','')
        existing=next((node for node in destination if node.get('formatCode')==code),None)
        if existing is not None:new=int(existing.get('numFmtId'))
        else:
            new=max([163]+[int(node.get('numFmtId','0')) for node in destination])+1
            clone=copy.deepcopy(original);clone.set('numFmtId',str(new));destination.append(clone);destination.set('count',str(len(destination)))
        self.cache[key]=new;return new

    def cell(self,identifier):
        identifier=int(identifier or 0);key=('cellXfs',identifier)
        if key in self.cache:return self.cache[key]
        source=self.source.find(_tag('cellXfs'))
        if source is None or not 0<=identifier<len(source):return 0
        clone=copy.deepcopy(source[identifier]);destination=self.group('cellXfs')
        for attribute,group in [('fontId','fonts'),('fillId','fills'),('borderId','borders')]:
            clone.set(attribute,str(self.component(group,clone.get(attribute,'0'))))
        clone.set('numFmtId',str(self.number_format(clone.get('numFmtId','0'))))
        # Avoid a reference to a named style that belongs to the other package.
        clone.set('xfId','0')
        signature=E.tostring(clone)
        match=next((i for i,node in enumerate(destination) if E.tostring(node)==signature),None)
        if match is None:match=len(destination);destination.append(clone);destination.set('count',str(len(destination)))
        self.cache[key]=match;return match


def _copy_sheet_format(source,destination,styles):
    # These elements contain layout settings only, never sample text or formulas.
    order=['sheetPr','dimension','sheetViews','sheetFormatPr','cols','sheetData','sheetCalcPr','sheetProtection','protectedRanges','scenarios','autoFilter','sortState','dataConsolidate','customSheetViews','mergeCells','phoneticPr','conditionalFormatting','dataValidations','hyperlinks','printOptions','pageMargins','pageSetup','headerFooter','rowBreaks','colBreaks','customProperties','cellWatches','ignoredErrors','smartTags','drawing','legacyDrawing','legacyDrawingHF','picture','oleObjects','controls','webPublishItems','tableParts','extLst']
    for name in ('sheetFormatPr','cols','printOptions','pageMargins','pageSetup'):
        original=source.find(_tag(name))
        if original is None:continue
        clone=copy.deepcopy(original)
        for node in clone.iter():
            for attribute in list(node.attrib):
                if attribute.startswith('{'+R+'}'):del node.attrib[attribute]
            if 'style' in node.attrib:node.set('style',str(styles.cell(node.get('style'))))
        old=destination.find(_tag(name))
        if old is not None:destination.remove(old)
        at=next((i for i,node in enumerate(destination) if node.tag.rsplit('}',1)[-1] in order and order.index(node.tag.rsplit('}',1)[-1])>order.index(name)),len(destination))
        destination.insert(at,clone)
    source_rows={row.get('r'):row for row in source.findall('s:sheetData/s:row',NS)}
    for row in destination.findall('s:sheetData/s:row',NS):
        template_row=source_rows.get(row.get('r'))
        if template_row is not None:
            for attribute in ('ht','customHeight','thickTop','thickBot'):
                if attribute in template_row.attrib:row.set(attribute,template_row.get(attribute))
            if 's' in template_row.attrib:
                row.set('s',str(styles.cell(template_row.get('s'))));row.set('customFormat','1')
            source_cells={cell.get('r'):cell for cell in template_row.findall('s:c',NS)}
            for cell in row.findall('s:c',NS):
                template=source_cells.get(cell.get('r'))
                if template is not None:cell.set('s',str(styles.cell(template.get('s','0'))))


def apply_excel_reference(original,output,references,created_sheets=()):
    """Copy reference formatting to explicitly new sheets, preserving task sheets.

    The most recently linked layout workbook wins, otherwise the most recent
    instruction workbook. Matching sheet names take priority over sheet order.
    """
    report={'applied':False,'sheets':[]}
    eligible=[entry for entry in references or [] if isinstance(entry,dict) and Path(str(entry.get('path',''))).suffix.lower()=='.xlsx']
    if not eligible or not created_sheets:return report
    reference=next((entry for entry in reversed(eligible) if entry.get('scope')=='layout'),eligible[-1])
    reference_path=Path(reference['path'])
    if not reference_path.is_file():raise ValueError('Excel-referencen mangler: '+reference.get('name',reference_path.name))
    if reference.get('sha256') and hashlib.sha256(reference_path.read_bytes()).hexdigest()!=reference['sha256']:
        raise ValueError('Excel-referencen er ændret. Tilføj den igen før dokumentet dannes.')
    original=Path(original).resolve();output=Path(output).resolve()
    if original==output:raise ValueError('Excel-originalen må ikke overskrives med en reference.')
    with _archive(original) as before,_archive(output) as after,_archive(reference_path) as source:
        originals=_sheets(before);targets=_sheets(after);templates=_sheets(source)
        selected=[name for name in dict.fromkeys(created_sheets) if isinstance(name,str) and name in targets and name not in originals]
        if not selected or not templates:return report
        theme=E.fromstring(source.read('xl/theme/theme1.xml')) if 'xl/theme/theme1.xml' in source.namelist() else None
        if 'xl/styles.xml' not in source.namelist() or 'xl/styles.xml' not in after.namelist():return report
        styles=_Styles(E.fromstring(source.read('xl/styles.xml')),E.fromstring(after.read('xl/styles.xml')),theme)
        updates={};template_names=list(templates)
        for index,name in enumerate(selected):
            template_name=name if name in templates else template_names[min(index,len(template_names)-1)]
            worksheet=E.fromstring(after.read(targets[name]));template=E.fromstring(source.read(templates[template_name]))
            _copy_sheet_format(template,worksheet,styles)
            updates[targets[name]]=E.tostring(worksheet,encoding='utf-8',xml_declaration=True)
        updates['xl/styles.xml']=E.tostring(styles.destination,encoding='utf-8',xml_declaration=True)
        descriptor,temporary=tempfile.mkstemp(prefix='.'+output.stem+'-reference-',suffix='.xlsx',dir=output.parent);os.close(descriptor)
        try:
            with zipfile.ZipFile(temporary,'w') as archive:
                archive.comment=after.comment
                for info in after.infolist():archive.writestr(info,updates.get(info.filename,after.read(info.filename)))
            os.replace(temporary,output)
        finally:Path(temporary).unlink(missing_ok=True)
    return {'applied':True,'sheets':selected,'reference_id':reference.get('id',''),'reference_name':reference.get('name',Path(reference['path']).name)}
