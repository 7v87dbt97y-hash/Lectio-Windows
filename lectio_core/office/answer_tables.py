"""Empty answer tables in a task workbook ("Opgaveopsætning" in Excel): one per question, under the book's own table.

The book's sheet has a table with the task's figures (a dark header row, grey label cells, right-aligned numbers).
The student's own work gets the same look: for each question a header row with the question and a few empty
label | value rows to set the calculation up in. The cell formats are the book table's own, found in the sheet,
so the colours follow whatever book the workbook comes from. Nothing of the book's cells is changed, and text is
written inline, so sharedStrings.xml stays as it is; styles.xml only changes when a format has to be added.
"""
import copy
import math
import re
from collections import Counter

from lxml import etree as E

S='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
ANSWER_TABLE_ROWS=6      # empty label | value rows under a question with a statement or several figures to set up
SHORT_TABLE_ROWS=3       # ... under a question that asks for one figure
MAX_TABLE_COLUMNS=6      # a wide book table (one column per year) gives answer tables of at most this width
# The children of <worksheet> that come after <mergeCells> (CT_Worksheet's order).
AFTER_MERGES=('phoneticPr','conditionalFormatting','dataValidations','hyperlinks','printOptions','pageMargins','pageSetup',
              'headerFooter','rowBreaks','colBreaks','customProperties','cellWatches','ignoredErrors','smartTags','drawing',
              'legacyDrawing','legacyDrawingHF','picture','oleObjects','controls','webPublishItems','tableParts','extLst')


def _q(name):return '{'+S+'}'+name


def _column(address):
    number=0
    for char in re.match(r'[A-Z]+',address)[0]:number=number*26+ord(char)-64
    return number


def _row(address):return int(re.search(r'\d+',address)[0])


def _name(number):
    result=''
    while number:number,rest=divmod(number-1,26);result=chr(65+rest)+result
    return result


def question_rows(paragraphs,labels):
    """The task's own questions in order ("1. Vurder, om …"), one per label of excel_question_labels.

    A label in two sets of questions ("Del 1: 1., 2.", "Del 2: 1., 2.") is a question in each."""
    wanted=[str(label) for label in labels];found={}
    for paragraph in paragraphs:
        if paragraph.get('title') or paragraph.get('answer') or paragraph.get('writing_space'):continue
        text=' '.join(str(paragraph.get('text') or '').split())
        match=re.match(r'^([A-Z]+|\d+(?:\.\d+)*)(?:[.)]|(?=\s))\s+',text)
        if match and match[1] in wanted:found.setdefault(match[1],[]).append(text)
    return [found[label][min(wanted[:n].count(label),len(found[label])-1)] for n,label in enumerate(wanted) if label in found]


_LABEL=r'^(?:[A-Za-z]+|\d+(?:\.\d+)*)(?:[.)]|(?=\s))\s+'
_SET_UP=r'(?:opstil|udarbejd|udfyld|lav|konter|bogfør|prepare)\b'
_CALCULATE=r'(?:beregn|udregn|bestem|find|angiv|vis|calculate|determine)\b'
_JUDGE=r'(?:vurd[eé]r|undersøg|analys[eé]r|afgør|assess|evaluate)\b'
_WRITE=r'(?:forklar|redegør|diskut[eé]r|komment[eé]r|beskriv|begrund|defin[eé]r|nævn|hvorfor|hvordan|explain|discuss|describe|comment|why)\b'


def answer_table_rows(question,calculated=False):
    """How many empty rows a question needs in the sheet; 0 when it is answered in words and gets no table.

    The rule reads the question only, so a new task workbook and one that gets its tables later agree:
    - a statement to set up ("Opstil", "Udarbejd") or several figures ("Beregn X og Y"): a full table;
    - one figure ("Beregn, hvor stor …"): a short table;
    - an answer in words ("Forklar", "Diskuter", "Vurder fordele og ulemper"): no table, the text box has the room;
    - a judgement ("Vurder, om …") rests on figures: without a table before it (calculated=False) it gets a full
      one for its own calculation, after one it is written from the figures already there;
    - anything else: a short table."""
    text=re.sub(_LABEL,'',' '.join(str(question or '').split())).lower()
    if re.match(_SET_UP,text):return ANSWER_TABLE_ROWS
    if re.match(_CALCULATE,text):return ANSWER_TABLE_ROWS if re.search(r'\b(?:og|samt|hver[st]?|and|each)\b|;',text) else SHORT_TABLE_ROWS
    if re.match(_WRITE,text):return 0
    if re.match(_JUDGE,text):return 0 if calculated or re.search(r'\b(?:fordele|ulemper|advantages|disadvantages)\b',text) else ANSWER_TABLE_ROWS
    return SHORT_TABLE_ROWS


def sized_questions(questions,rows=None):
    """(question, rows) for the questions that get a table, in order; rows gives every question that many."""
    sized=[];calculated=False
    for text in questions:
        if not str(text or '').strip():continue
        count=rows if rows is not None else answer_table_rows(text,calculated)
        if count:sized.append((text,count));calculated=True
    return sized


class _Formats:
    """The workbook's cell formats (styles.xml): which ones draw a table, and new ones when the book has none."""

    def __init__(self,styles):
        self.root=styles;self.changed=False
        self.xfs=styles.find(_q('cellXfs'))
        if self.xfs is None:raise ValueError('Regnearket har ingen celleformater.')

    def _part(self,group,index):
        nodes=self.root.find(_q(group))
        try:return nodes[int(index or 0)] if nodes is not None else None
        except (IndexError,ValueError):return None

    def _xf(self,index):
        try:return self.xfs[int(index or 0)]
        except (IndexError,ValueError):return None

    def bordered(self,index):
        xf=self._xf(index);border=self._part('borders',xf.get('borderId')) if xf is not None else None
        return border is not None and any(side.get('style') not in (None,'none') for side in border if E.QName(side).localname in ('left','right','top','bottom'))

    def filled(self,index):
        """A coloured cell; a white fill (a sheet painted white to hide the grid) is no table."""
        xf=self._xf(index);fill=self._part('fills',xf.get('fillId')) if xf is not None else None
        pattern=fill.find(_q('patternFill')) if fill is not None else None
        if pattern is None or pattern.get('patternType')!='solid':return False
        colour=pattern.find(_q('fgColor'))
        if colour is None:return False
        white=(colour.get('rgb','').upper().endswith('FFFFFF') or colour.get('indexed') in ('9','65')
               or (colour.get('theme')=='0' and abs(float(colour.get('tint','0') or 0))<0.01))
        return not white

    def _add(self,group,node,before=None):
        nodes=self.root.find(_q(group))
        if nodes is None:
            nodes=E.Element(_q(group))
            anchor=self.root.find(_q(before)) if before else None
            if anchor is not None:anchor.addprevious(nodes)
            else:self.root.append(nodes)
        nodes.append(node);nodes.set('count',str(len(nodes)));self.changed=True
        return len(nodes)-1

    def wrapping(self,index):
        """The same format with wrapped text, for a question that is longer than the table is wide."""
        xf=self._xf(index)
        if xf is None:return index
        alignment=xf.find(_q('alignment'))
        if alignment is not None and alignment.get('wrapText') in ('1','true'):return index
        clone=copy.deepcopy(xf);alignment=clone.find(_q('alignment'))
        if alignment is None:alignment=E.Element(_q('alignment'));clone.insert(0,alignment)
        alignment.set('wrapText','1')
        if not alignment.get('vertical'):alignment.set('vertical','center')
        clone.set('applyAlignment','1')
        return self._add('cellXfs',clone)

    def keeping(self,base,current):
        """The table format base for a cell that keeps its own number format (the answer's decimals and per cent)."""
        own=self._xf(current);table=self._xf(base)
        if own is None or table is None:return base
        number=own.get('numFmtId','0')
        if number==table.get('numFmtId','0'):return base
        cache=self.__dict__.setdefault('kept',{})
        if (base,number) not in cache:
            clone=copy.deepcopy(table);clone.set('numFmtId',number);clone.set('applyNumberFormat','1')
            cache[(base,number)]=self._add('cellXfs',clone)
        return cache[(base,number)]

    def plain(self):
        """Header, label and value formats for a workbook whose sheet has no table to copy: grey as in the books."""
        first=self._xf(0);font_id=first.get('fontId','0') if first is not None else '0'
        font=self._part('fonts',font_id);white=copy.deepcopy(font) if font is not None else E.Element(_q('font'))
        for old in white.findall(_q('color'))+white.findall(_q('b')):white.remove(old)
        white.insert(0,E.Element(_q('b')));E.SubElement(white,_q('color')).set('rgb','FFFFFFFF')
        header_font=self._add('fonts',white,before='fills')
        def fill(rgb):
            node=E.Element(_q('fill'));pattern=E.SubElement(node,_q('patternFill'),patternType='solid')
            E.SubElement(pattern,_q('fgColor'),rgb=rgb);E.SubElement(pattern,_q('bgColor'),indexed='64')
            return self._add('fills',node,before='borders')
        border=E.Element(_q('border'))
        for side in ('left','right','top','bottom'):E.SubElement(E.SubElement(border,_q(side),style='thin'),_q('color'),auto='1')
        E.SubElement(border,_q('diagonal'));border_id=self._add('borders',border,before='cellStyleXfs')
        def xf(font,fill_id,horizontal,wrap=False):
            node=E.Element(_q('xf'),numFmtId='0',fontId=str(font),fillId=str(fill_id),borderId=str(border_id),xfId='0',
                           applyFont='1',applyFill='1',applyBorder='1',applyAlignment='1')
            alignment=E.SubElement(node,_q('alignment'),horizontal=horizontal,vertical='center')
            if wrap:alignment.set('wrapText','1')
            return self._add('cellXfs',node)
        dark,grey=fill('FF7F7F7F'),fill('FFD9D9D9')
        return xf(header_font,dark,'center',True),xf(font_id,grey,'left'),xf(font_id,grey,'right')


def _book_table(sheet,formats):
    """The sheet's first table: (first column, last column, header format, label format, value format) or None.

    A table is a block of cells with borders around them (or, in a book without borders, a coloured fill) on
    rows that follow each other. Its first row gives the header, its first column the labels and the rest the values."""
    cells=[(_row(cell.get('r')),_column(cell.get('r')),cell) for cell in sheet.iterfind(_q('sheetData')+'/'+_q('row')+'/'+_q('c')) if cell.get('r')]
    for drawn in (formats.bordered,formats.filled):
        boxed=sorted((row,column,cell) for row,column,cell in cells if drawn(cell.get('s','0')))
        if not boxed:continue
        rows=[boxed[0][0]]
        for row in sorted({row for row,_,_ in boxed}):
            if row==rows[-1]+1:rows.append(row)
            elif row>rows[-1]+1:break
        block=[entry for entry in boxed if entry[0] in rows]
        first=min(column for _,column,_ in block);last=min(max(column for _,column,_ in block),first+MAX_TABLE_COLUMNS-1)
        block=[entry for entry in block if entry[1]<=last]
        # A heading over the right half of a wide table only: the first row with cells in these columns is the header.
        rows=[row for row in rows if any(entry[0]==row for entry in block)]
        header=next(cell.get('s','0') for row,column,cell in block if row==rows[0])
        body=[entry for entry in block if entry[0]!=rows[0]]
        labels=Counter(cell.get('s','0') for _,column,cell in body if column==first)
        label=labels.most_common(1)[0][0] if labels else header
        number=lambda cell:cell.find(_q('v')) is not None and cell.get('t') not in ('s','str','inlineStr','b','e')
        values=Counter(cell.get('s','0') for _,column,cell in body if column!=first and number(cell)) or Counter(cell.get('s','0') for _,column,cell in body if column!=first)
        value=values.most_common(1)[0][0] if values else label
        return first,last,int(header),int(label),int(value)
    return None


def _used_bottom(sheet,formats,drawing=None):
    """The last row with anything on it: a value, a formula, a merged cell, a table cell or a picture.

    An empty cell that only carries a font (a column formatted far down the sheet) is not in use."""
    bottom=0
    for cell in sheet.iterfind(_q('sheetData')+'/'+_q('row')+'/'+_q('c')):
        if cell.get('r') and (len(cell) or formats.bordered(cell.get('s','0')) or formats.filled(cell.get('s','0'))):bottom=max(bottom,_row(cell.get('r')))
    for merge in sheet.iter(_q('mergeCell')):bottom=max(bottom,_row(merge.get('ref','A1').split(':')[-1]))
    if drawing is not None:
        for end in drawing.iter('{http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing}to'):
            row=end.find('{http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing}row')
            if row is not None and (row.text or '').isdigit():bottom=max(bottom,int(row.text)+1)
    return bottom


def _widths(sheet,first,last):
    """The width of the table's columns in characters, from the sheet's own column widths."""
    formats=sheet.find(_q('sheetFormatPr'));default=float(formats.get('defaultColWidth','0') or 0) if formats is not None else 0
    widths={column:default or 8.43 for column in range(first,last+1)}
    for col in sheet.iterfind(_q('cols')+'/'+_q('col')):
        if not col.get('width'):continue
        for column in range(max(first,int(col.get('min','1'))),min(last,int(col.get('max','1')))+1):widths[column]=float(col.get('width'))
    return sum(widths.values())


def _set_cell(sheet,row_number,column,style,text=None):
    data=sheet.find(_q('sheetData'))
    row=next((node for node in data if node.get('r')==str(row_number)),None)
    if row is None:
        row=E.Element(_q('row'),r=str(row_number))
        later=next((node for node in data if int(node.get('r','0'))>row_number),None)
        if later is not None:later.addprevious(row)
        else:data.append(row)
    row.attrib.pop('spans',None)
    address=_name(column)+str(row_number)
    cell=next((node for node in row if node.get('r')==address),None)
    if cell is None:
        cell=E.Element(_q('c'),r=address)
        later=next((node for node in row if node.get('r') and _column(node.get('r'))>column),None)
        if later is not None:later.addprevious(cell)
        else:row.append(cell)
    for child in list(cell):cell.remove(child)
    cell.attrib.pop('t',None);cell.set('s',str(style))
    if text:
        cell.set('t','inlineStr');node=E.SubElement(E.SubElement(cell,_q('is')),_q('t'));node.text=text
        node.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
    return row


def add_answer_tables(sheet,styles,questions,*,drawing=None,rows=None):
    """Write an empty answer table under what the sheet already holds for each question that needs one.

    Each table is as long as its question needs (answer_table_rows); rows gives every question that many instead,
    or as {question: rows} the size of each.

    sheet and styles are the parsed worksheet and styles.xml and are changed in place; give copies when the
    originals must survive an error. Returns {'tables', 'first_row', 'last_row', 'columns', 'styles_changed'}."""
    sized=[(text,rows[text]) for text in questions if rows.get(text)] if isinstance(rows,dict) else sized_questions(questions,rows)
    if not sized or sheet.find(_q('sheetData')) is None:return {'tables':0,'styles_changed':False}
    formats=_Formats(styles);table=_book_table(sheet,formats)
    if table:first,last,header,label,value=table
    else:
        used=[_column(cell.get('r')) for cell in sheet.iterfind(_q('sheetData')+'/'+_q('row')+'/'+_q('c')) if cell.get('r') and len(cell)]
        first=min(used) if used else 1;last=first+1;header,label,value=formats.plain()
    header=formats.wrapping(header)
    width=_widths(sheet,first,last)
    defaults=sheet.find(_q('sheetFormatPr'));line=float(defaults.get('defaultRowHeight','15') or 15) if defaults is not None else 15
    if line<=0:line=15
    merges=sheet.find(_q('mergeCells'))
    start=_used_bottom(sheet,formats,drawing)+2;current=start
    for text,rows in sized:
        row=_set_cell(sheet,current,first,header,text)
        for column in range(first+1,last+1):_set_cell(sheet,current,column,header)
        # A question longer than the table wraps; the row is made as tall as its lines (about 0.8 character per width unit).
        lines=max(1,math.ceil(len(text)/max(8,width*0.8)))
        if lines>1:row.set('ht',format(lines*line,'g'));row.set('customHeight','1')
        if last>first:
            if merges is None:
                merges=E.Element(_q('mergeCells'))
                anchor=next((node for node in sheet if E.QName(node).localname in AFTER_MERGES),None)
                if anchor is not None:anchor.addprevious(merges)
                else:sheet.append(merges)
            E.SubElement(merges,_q('mergeCell'),ref=_name(first)+str(current)+':'+_name(last)+str(current))
            merges.set('count',str(len(merges)))
        for offset in range(1,rows+1):
            _set_cell(sheet,current+offset,first,label)
            for column in range(first+1,last+1):_set_cell(sheet,current+offset,column,value)
        current+=rows+2
    bottom=current-2
    dimension=sheet.find(_q('dimension'))
    if dimension is not None:
        bounds=dimension.get('ref','A1').split(':');low,high=bounds[0],bounds[-1]
        dimension.set('ref',_name(min(_column(low),first))+str(min(_row(low),start))+':'+_name(max(_column(high),last))+str(max(_row(high),bottom)))
    return {'tables':len(sized),'first_row':start,'last_row':bottom,'columns':(first,last),'styles_changed':formats.changed}


def dress_answer_tables(sheet,styles,questions,written,text):
    """Give the calculations of an answer the look of the task workbook's answer tables, where they stand.

    The answer is written under a part label of its own ("1.", "B.") in the first column. Each such label that
    has calculations under it becomes the table's header row with the question, and its rows get the table's
    label and value formats (the book table's own, as in add_answer_tables); the cells keep their content,
    their place and their number formats, so no formula changes. A label with nothing under it (a question
    answered in words, in the text box) is taken away. questions: {label: question}; written: the addresses
    the answer added to the sheet; text(cell): the cell's text. Returns {'tables', 'styles_changed'}."""
    data=sheet.find(_q('sheetData'))
    if data is None or not questions or not written:return {'tables':0,'styles_changed':False}
    formats=_Formats(styles);table=_book_table(sheet,formats)
    cells={cell.get('r'):cell for cell in data.iterfind(_q('row')+'/'+_q('c')) if cell.get('r')}
    own=sorted((_row(address),_column(address)) for address in written if address in cells)
    if not own:return {'tables':0,'styles_changed':False}
    first=table[0] if table else min(column for _,column in own)
    parts=[]
    for row,column in own:
        if column!=first:continue
        match=re.fullmatch(r'\s*([A-Za-z]+|\d+(?:\.\d+)*)[.)]?\s*',text(cells[_name(column)+str(row)]) or '')
        label=match[1].upper() if match else None
        if label in questions and label not in [part[0] for part in parts]:parts.append((label,row))
    if not parts:return {'tables':0,'styles_changed':False}
    if table:_,last,header,label_format,value_format=table
    else:last=first+1;header,label_format,value_format=formats.plain()
    header=formats.wrapping(header)
    defaults=sheet.find(_q('sheetFormatPr'));line=float(defaults.get('defaultRowHeight','15') or 15) if defaults is not None else 15
    if line<=0:line=15
    merges=sheet.find(_q('mergeCells'));merged=[merge.get('ref','') for merge in merges] if merges is not None else []
    bottom=max(row for row,_ in own);made=0
    for index,(label,top) in enumerate(parts):
        end=parts[index+1][1]-1 if index+1<len(parts) else bottom
        body=[(row,column) for row,column in own if top<row<=end and column>=first]
        if not body:
            # Answered in words: the text box has the answer, and the sheet gets no empty heading.
            cell=cells[_name(first)+str(top)];cell.getparent().remove(cell);continue
        low=max(row for row,_ in body);right=max(last,max(column for _,column in body))
        if any(_row(ref.split(':')[0])<=low and _row(ref.split(':')[-1])>=top for ref in merged):continue
        question=' '.join(str(questions[label]).split())
        row=_set_cell(sheet,top,first,header,question)
        for column in range(first+1,right+1):_set_cell(sheet,top,column,header)
        lines=max(1,math.ceil(len(question)/max(8,_widths(sheet,first,right)*0.8)))
        if lines>1:row.set('ht',format(lines*line,'g'));row.set('customHeight','1')
        if right>first:
            if merges is None:
                merges=E.Element(_q('mergeCells'))
                anchor=next((node for node in sheet if E.QName(node).localname in AFTER_MERGES),None)
                if anchor is not None:anchor.addprevious(merges)
                else:sheet.append(merges)
            E.SubElement(merges,_q('mergeCell'),ref=_name(first)+str(top)+':'+_name(right)+str(top));merges.set('count',str(len(merges)))
        for number in range(top+1,low+1):
            for column in range(first,right+1):
                base=label_format if column==first else value_format;cell=cells.get(_name(column)+str(number))
                if cell is None or not len(cell):_set_cell(sheet,number,column,base)
                else:cell.set('s',str(formats.keeping(base,cell.get('s','0'))))
        made+=1
    return {'tables':made,'styles_changed':formats.changed}
