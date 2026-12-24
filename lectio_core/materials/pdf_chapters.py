"""Bound literary PDF chapters using the printed contents and repeated page headers."""
from collections import Counter
import re
import unicodedata


def normalized(value):
    return ' '.join(unicodedata.normalize('NFC',value).upper().split()).strip(' *"“”')


def chapter_blocks(pages,book_title):
    toc=[]
    for text in pages[:20]:
        rows=[]
        for line in text.splitlines():
            match=re.fullmatch(r'\s*[*"“”]?([A-ZÆØÅ][A-ZÆØÅ .’\'-]{3,80})\s+(\d{1,3})\s*',line)
            if match:rows.append((normalized(match[1]),int(match[2])))
        if len(rows)>=4 and all(a[1]<b[1] for a,b in zip(rows,rows[1:])):toc=rows;break
    if not toc:return []
    titles={title for title,_ in toc};offsets=[]
    for number,text in enumerate(pages,1):
        first=next((line.strip() for line in text.splitlines() if line.strip()),'')
        for pattern in [r'^(\d+)\s+(.+)$',r'^(.+?)\s+(\d+)$']:
            match=re.fullmatch(pattern,first)
            if not match:continue
            printed,title=(int(match[1]),match[2]) if match[1].isdigit() else (int(match[2]),match[1])
            if normalized(title) in titles:offsets.append(number-printed)
    if len(offsets)<5:return []
    offset,count=Counter(offsets).most_common(1)[0]
    if count/len(offsets)<.95:return []
    blocks=[]
    for index,(title,printed) in enumerate(toc):
        first=printed+offset;last=(toc[index+1][1]+offset-1) if index+1<len(toc) else len(pages)
        if not 1<=first<=last<=len(pages) or normalized(title) not in normalized(pages[first-1][:250]):continue
        text='\n\n'.join('PDF-side '+str(n)+'\n'+pages[n-1] for n in range(first,last+1))
        text=re.sub(r'(?<=\w)\xad\s*\n\s*(?=\w)','',text)
        blocks.append(dict(title=book_title+' – '+title,section_title=title,source_pages=f'{first}-{last}',text=text,url=''))
    return blocks
