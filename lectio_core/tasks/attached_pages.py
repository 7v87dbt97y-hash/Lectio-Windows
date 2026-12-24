"""Resolve a teacher's file-page reference against the attached PDF itself."""
import copy
import re
from lectio_core.books.printed_books import page_reference_details


def attached_pdf_pages(item,*,has_teacher_questions=False):
    instruction='\n'.join(item.get(k,'') or '' for k in ('note','homework_text','other_text'))
    if not re.search(r'(?i)\b(?:vedhæfte\w*|vedlagte|attached)\s+(?:pdf|fil|dokument|document|file)\b',instruction):return None
    references=page_reference_details(instruction)
    if not references:return None
    candidates=[link for link in item.get('links',[]) if not link.get('generated_book_source') and re.search(r'(?i)\.pdf(?:$|[?\s])',link.get('title','')+' '+link.get('url',''))]
    if len(candidates)!=1:return None
    link=candidates[0];pages=sorted({p for selected,_,_ in references for p in selected})
    base=dict(title=link.get('title','Vedhæftet PDF')+' – side '+', '.join(map(str,pages)),source_file=link.get('source_file',''),
              url=link.get('url',''),source_chapter='modulmateriale',source_pages=', '.join(map(str,pages)),source_text_only=True,attached_page_selection=True,
              source_kind='tekst' if has_teacher_questions or all(kind=='reading' for _,kind,_ in references) else 'opgave',text='',images=[])
    if link.get('error'):return [dict(base,error=link['error'])]
    images={image['page']:image for image in link.get('images',[]) if isinstance(image.get('page'),int)}
    blocks={int(match[1]):match[2].strip() for match in re.finditer(r'(?ms)^Side\s+(\d+)\s*\n(.*?)(?=^Side\s+\d+\s*\n|\Z)',link.get('text',''))}
    values=[]
    for number in pages:
        text=blocks.get(number) or images.get(number,{}).get('text','')
        if not text.strip() and number not in images:return [dict(base,error=f'Side {number} kunne ikke læses i den vedhæftede PDF.')]
        values.append(f'Side {number}\n{text.strip()}')
    return [dict(base,text='\n\n'.join(values),images=[copy.deepcopy(images[number]) for number in pages if number in images],
                 notice='De tildelte sider er læst i lærerens vedhæftede PDF. Sidetallene henviser til denne fil.')]
