"""The user's common calculation layout and native, editable Word equations.

This is a presentation parser, never a calculator. Unsupported notation remains
literal text inside the equation rather than being evaluated or guessed.
"""
import re

MATH_PREFERENCE='Formler og regnestykker skal opstilles som i WordMat eller en tilsvarende matematisk opstilling. Vis først den generelle formel, derefter indsatte tal, nødvendige mellemregninger og til sidst et tydeligt resultat med enhed og kort forklaring. Sæt hver regnelinje på sin egen linje. Flere resultater (A = …, B = …) står på hver sin linje med bogstavet forrest. Brug rigtige brøker, rødder, potenser og sænkede indekser i redigerbare Word-ligninger, når der laves Word-dokumenter. Brug tydelige matematiske symboler og samme regneopstilling i chatten. Almindelig matematik skal ikke skrives som programmeringskode.'


def _element(name,*children):
    from docx.oxml import OxmlElement
    value=OxmlElement('m:'+name)
    for child in children:value.append(child)
    return value


def _run(text):
    from docx.oxml.ns import qn
    value=_element('t');value.set(qn('xml:space'),'preserve');value.text=text
    run=_element('r',value)
    if re.search(r'[A-Za-zÆØÅæøå]{2,}',text):
        style=_element('sty');style.set(qn('m:val'),'p')
        run.insert(0,_element('rPr',style))
    return run


def _wrapped(text):
    if not text.startswith('(') or not text.endswith(')'):return False
    depth=0
    for index,char in enumerate(text):
        depth+=char=='(';depth-=char==')'
        if depth==0 and index<len(text)-1:return False
        if depth<0:return False
    return depth==0


def _positions(text,operators):
    depth=0;positions=[]
    for i,char in enumerate(text):
        if char in '({[':depth+=1
        elif char in ')}]':depth-=1
        elif depth==0 and char in operators and i>0 and text[i+1:].strip():
            previous=text[:i].rstrip()[-1:]
            if char not in '+-−' or previous not in '=+-−*/·×^_':positions.append(i)
    return positions


def _expression(text,depth=0):
    from docx.oxml.ns import qn
    text=text.strip()
    if not text or depth>30:return [_run(text)]
    if text.endswith('.') and len(text)>1:return _expression(text[:-1],depth+1)+[_run('.')]
    if text[:1] in '=≈≤≥×·':return [_run(text[0]+' ')]+_expression(text[1:],depth+1)
    if _wrapped(text):return [_element('d',_element('e',*_expression(text[1:-1],depth+1)))]
    for operators in ('=≈≤≥<>','+-−','*/·×'):
        positions=_positions(text,operators)
        if not positions:continue
        index=positions[-1];left=text[:index];right=text[index+1:];operator=text[index]
        if operator=='/':return [_element('f',_element('num',*_expression(left,depth+1)),_element('den',*_expression(right,depth+1)))]
        return _expression(left,depth+1)+[_run(' '+('·' if operator=='*' else '−' if operator=='-' else operator)+' ')]+_expression(right,depth+1)
    for operator,name,argument in [('^','sSup','sup'),('_','sSub','sub')]:
        positions=_positions(text,operator)
        if positions:
            index=positions[0];right=text[index+1:]
            # Only group a complete, explicit base and exponent. Ambiguous
            # implicit products or trailing units must retain their notation.
            base=text[:index].strip();script_value=right.strip()
            atom=r'[\w.,]+(?:[_^][\w.,]+)?'
            if not (_wrapped(base) or re.fullmatch(atom,base)):return [_run(text)]
            if not (_wrapped(script_value) or script_value.startswith('{') and script_value.endswith('}') or re.fullmatch(r'[+\-−]?[\w.,]+',script_value)):return [_run(text)]
            if _wrapped(right) or right.startswith('{') and right.endswith('}'):right=right[1:-1]
            return [_element(name,_element('e',*_expression(text[:index],depth+1)),_element(argument,*_expression(right,depth+1)))]
    if text.startswith('sqrt(') and _wrapped(text[4:]):text='√'+text[4:]
    if text.startswith('√'):
        argument=text[1:].strip()
        if not (_wrapped(argument) or re.fullmatch(r'[\w.,]+',argument)):return [_run(text)]
        if _wrapped(argument):argument=argument[1:-1]
        hide=_element('degHide');hide.set(qn('m:val'),'1')
        return [_element('rad',_element('radPr',hide),_element('deg'),_element('e',*_expression(argument,depth+1)))]
    return [_run(text)]


def equation_line(value):
    text=str(value).strip()
    if text.startswith('**') and text.endswith('**'):text=text[2:-2].strip()
    if not 3<=len(text)<=350 or len(text.split())>45 or re.search(r'https?://|\b(?:fordi|hvilket|therefore|because)\b',text,re.I):return None
    if '\\' in text or '`' in text:return None
    if not re.search(r'[=≈≤≥]',text):return None
    if not re.search(r'\d|[√^_*/·×+−]|\w\s*-\s*\w',text):return None
    if any(text.count(a)!=text.count(b) for a,b in [('(',')'),('[',']'),('{','}')]):return None
    return text


def add_word_equation(paragraph,value):
    text=equation_line(value)
    if text is None:return False
    paragraph._p.append(_element('oMath',*_expression(text)))
    return True


def drawing_equation(value,run_properties=None):
    """The same editable Office math in Excel's DrawingML equation container.

    DrawingML uses a:rPr, whereas Word uses w:rPr. Keeping the expression tree
    shared prevents a fraction or square root changing meaning between formats.
    """
    from copy import deepcopy
    from lxml import etree as E
    a='http://schemas.openxmlformats.org/drawingml/2006/main'
    m='http://schemas.openxmlformats.org/officeDocument/2006/math'
    a14='http://schemas.microsoft.com/office/drawing/2010/main'
    field=E.Element('{'+a14+'}m',nsmap={'a14':a14,'m':m})
    math=_element('oMath',*_expression(str(value)))
    for run in math.iter('{'+m+'}r'):
        properties=deepcopy(run_properties) if run_properties is not None else E.Element('{'+a+'}rPr',lang='da-DK',sz='1100')
        for font in list(properties):
            if E.QName(font).localname in {'latin','ea','cs','sym'}:properties.remove(font)
        E.SubElement(properties,'{'+a+'}latin',typeface='Cambria Math')
        run.insert(1 if run.find('{'+m+'}rPr') is not None else 0,properties)
    field.append(math)
    return field


_LABEL=r'[A-Za-zÆØÅæøå][A-Za-zÆØÅæøå_.-]{0,24}(?:\s+[A-Za-zÆØÅæøå][A-Za-zÆØÅæøå_.-]{0,24}){0,2}'


def _assignments(sentence):
    """Split "A = …, B = …" at each comma that is followed by a new label and its own "="."""
    if len(re.findall(r'[=≈]',sentence))<2:return [sentence]
    pieces=re.split(r',\s+(?=(?:'+_LABEL+r')\s*[=≈](?![=≈]))',sentence)
    # Only when every piece is "label = something"; a chain like "x = 2 + 3 = 5" stays whole.
    if len(pieces)<2 or not all(re.match(r'\s*'+_LABEL+r'\s*[=≈]',piece) for piece in pieces):return [sentence]
    return pieces


def calculation_parts(value):
    """Separate existing explanations and calculation steps without solving them.

    Dates, URLs, code, and ordinary prose remain text. Every numeric token and
    unit in a calculation is retained; only terminal punctuation and layout
    change. An equation chain becomes successive lines of the same calculation.
    """
    original=str(value).strip()
    text=re.sub(r'\*\*([^*\n]+)\*\*',r'\1',original)
    if not text or re.search(r'https?://|[`\\]',text):return [('text',text)]
    if not re.search(r'[=≈≤≥]',text):
        bare=re.sub(r'\s+(?:stk\.?|kr\.?|flasker|pakker|anslag|dage)(?:\s+(?:pr\.?|år\.?|årligt))*\.?$','',text,flags=re.I)
        pure=bool(re.search(r'\d',bare) and re.search(r'[+×·*√^−]|\s/\s',bare) and re.fullmatch(r'[\d\s.,()+*/×·√^−-]+|(?:[A-Za-z]\s*[×·*/+]\s*[\d\s.,()+*/×·√^−-]+)',bare))
        return [('equation',text)] if pure else [('text',original)]
    parts=[]
    sentences=re.split(r'(?<=\.)\s+(?=[A-ZÆØÅ])|(?=,\s+(?:hvor|svarende til|og\b|men\b|som\b))',text)
    # "A = P43 og J98, B = N54, C = K87" lists several results, not one chain: each label
    # starts its own line, so "B" is never left at the end of the line above its "=".
    sentences=[piece for sentence in sentences for piece in _assignments(sentence)]
    for sentence in sentences:
        if not re.search(r'[=≈≤≥]',sentence):
            if sentence:parts.append(('text',sentence))
            continue
        expression=sentence.strip();prefix=''
        before=re.split(r'[=≈≤≥]',expression,maxsplit=1)[0]
        if ':' in before:
            # The label's colon, the last one before "=": a colon after it (a ratio 2:1, a time) is the calculation's own.
            cut=before.rfind(':')+1
            prefix,expression=expression[:cut],expression[cut:].strip()
            before=re.split(r'[=≈≤≥]',expression,maxsplit=1)[0]
        if re.search(r'\b(?:er|dermed|stiger|med|på|ved|og|giver|findes|fås|udgør)\b',before,re.I):
            # A number mentioned in the explanation is not an operand. For
            # "ved 5 indkøb ... og 800 / 5 = 160", the fraction starts at 800.
            start=re.search(r'√|\(|(?<![\w.,])(?:[+−-]?\d[\d.,]*|\w+)(?=\s*[×·*/+−])',before)
            if start is None:start=re.search(r'(?<!\w)[+−-]?\d',before)
            if start:
                prefix=(' '.join(filter(None,[prefix,expression[:start.start()].strip()]))).strip()
                expression=expression[start.start():]
        if equation_line(expression) is None:
            parts.append(('text',sentence));continue
        if prefix:parts.append(('text',prefix))
        positions=_positions(expression,'=≈')
        if expression.startswith(('=','≈')):
            boundaries=[0]+positions+[len(expression)]
            lines=[expression[a:b].strip() for a,b in zip(boundaries,boundaries[1:])]
        elif len(positions)>1:
            boundaries=[0]+positions[1:]+[len(expression)]
            lines=[expression[a:b].strip() for a,b in zip(boundaries,boundaries[1:])]
        else:lines=[expression]
        parts.extend(('equation',line) for line in lines)
    return parts if any(kind=='equation' for kind,_ in parts) else [('text',original)]


def calculation_text(value):
    """Use the same calculation line breaks in saved answer text and Word."""
    lines=[];fence=None
    for line in str(value).splitlines():
        marker=re.match(r'^\s*(`{3,}|~{3,})',line)
        if marker:
            if fence is None:fence=marker[1][0]
            elif marker[1][0]==fence:fence=None
            lines.append(line);continue
        if fence is not None or line.lstrip().startswith(('|','#')):
            lines.append(line);continue
        parts=calculation_parts(line)
        lines.extend(part for _,part in parts) if any(kind=='equation' for kind,_ in parts) else lines.append(line)
    return '\n'.join(lines)


def add_word_calculation(paragraph,value):
    parts=calculation_parts(value)
    if not any(kind=='equation' for kind,_ in parts):return False
    from docx.oxml.ns import qn
    if any(True for _ in paragraph._p.iterancestors(qn('w:tc'))):
        fitted=[]
        for kind,text in parts:
            positions=_positions(text,'=≈') if kind=='equation' and len(text)>26 else []
            boundaries=[0]+positions+[len(text)]
            fitted.extend((kind,text[a:b].strip()) for a,b in zip(boundaries,boundaries[1:]))
        parts=[]
        for kind,text in fitted:
            while kind=='equation' and len(text)>30:
                positions=_positions(text,'×·*')
                if not positions:break
                index=next((i for i in reversed(positions) if i<=26),positions[0])
                parts.append((kind,text[:index].strip()));text=text[index:].strip()
            parts.append((kind,text))
    for index,(kind,text) in enumerate(parts):
        if index and not (kind=='text' and text.startswith(',')):paragraph.add_run().add_break()
        if kind=='equation':paragraph._p.append(_element('oMath',*_expression(text)))
        else:paragraph.add_run(text)
    return True
