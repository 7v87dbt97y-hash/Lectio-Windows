"""Recognize short teacher exercise lists, including per-item method notes."""
import re


def numbered_assignment_list(text):
    text=str(text).split('Billedtekst fra samme slide (OCR):',1)[0]
    header=re.search(r'(?i)\b(opg(?:ave(?:r)?)?\.?|cases?)\s*:?\s*(?=\d+\.\d+|\n)',text)
    if not header:return []
    kind='case' if header[1].casefold().startswith('case') else 'opgave'
    tail=text[header.end():].strip()
    parts=re.split(r'\n+|,\s*(?=\(?\d+\.\d+)|\s+og\s+(?=\(?\d+\.\d+)',tail,flags=re.I)
    rows=[]
    for part in parts:
        part=part.strip().lstrip('•- ').strip()
        # "Vi laver følgende opgaver:\nopgave 28.15 (TDC)": a row named by the list header is the same row.
        part=re.sub(r'(?i)^(?:opg(?:ave)?\.?|case)[ \t]+(?=\(?\d+\.\d)','',part)
        if not part:continue
        if re.match(r'\d+(?:\.\d+){2}',part):continue  # "26.6.3 Wilsons formel" is a book section
        match=re.fullmatch(r'\(?(\d+\.\d+)\)?\s*([^?\n]*)',part)
        if not match:
            words=lambda value:[w for w in re.findall(r'[^\W\d_]+',value.casefold()) if w not in {'opgave','case','og','and'}]
            if rows and words(part) and words(part)==words(rows[-1]['text']):continue
            return []
        if any(c in match[2] for c in '|\x1e'):return []
        number='.'.join(str(int(n)) for n in match[1].split('.'))
        label=match[2].strip(' ,;')
        # Parenthesized method hints do not claim to be the original task title.
        method=not label or bool(re.fullmatch(r'\([^)]*\)',label))
        rows.append(dict(text=kind.capitalize()+' '+number+(' '+label if label else ''),
                         refs=[(kind,number)],reference_only=method))
    return rows if len(rows)>=2 else []
