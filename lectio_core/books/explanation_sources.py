"""Relevant, current textbook passages from the existing local book index.

No student answers, OCR, web fetches or browser-supplied file paths are used.
Retrieval runs on the explanation/summary worker.
"""
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3

from lectio_core.training.training_sources import _terms, normalized


class BookExplanationSources:
    def __init__(self,index_provider,subjects):
        self.index_provider=index_provider
        self.subjects={normalized(name):name for name in subjects}

    @staticmethod
    def excerpt(text,terms,limit):
        if len(text)<=limit:return text
        paragraphs=[part.strip() for part in re.split(r'\n\s*\n|\n',text) if part.strip()]
        ranked=sorted(range(len(paragraphs)),key=lambda i:len(set(_terms(paragraphs[i]))&terms),reverse=True)
        selected=set();budget=limit
        for i in ranked:
            if not set(_terms(paragraphs[i]))&terms:continue
            for n in range(max(0,i-1),min(len(paragraphs),i+2)):
                if n in selected:continue
                if len(paragraphs[n])+5>budget:continue
                selected.add(n);budget-=len(paragraphs[n])+5
            if budget<200:break
        if not selected:
            matches=[m for m in re.finditer(r'[^\W_]+',text) if set(_terms(m[0]))&terms]
            start=max(0,(matches[0].start() if matches else 0)-400)
            return ('[…] ' if start else '')+text[start:start+limit-12]+' […]'
        return '\n[…]\n'.join(paragraphs[i] for i in sorted(selected))[:limit]

    def __call__(self,request):
        empty=dict(passages=[],revision='')
        subject=self.subjects.get(normalized(request.get('subject')))
        query=str(request.get('word') or request.get('text') or '')
        focus=set(_terms(query));context=set(_terms(str(request.get('context',''))))
        if not focus:return empty
        try:
            index=self.index_provider()
            with index.connect() as db:
                if not subject:
                    books=db.execute('SELECT DISTINCT book,subject FROM readings').fetchall()
                    named=[(row[0],row[1]) for row in books if normalized(row[0])==normalized(request.get('title'))]
                    if len(named)!=1:return empty
                    book,subject=named[0]
                    rows=db.execute("SELECT entry FROM readings WHERE subject=? AND book=? AND kind IN ('teori','theory','tekst','text')",(subject,book)).fetchall()
                else:
                    rows=db.execute("SELECT entry FROM readings WHERE subject=? AND kind IN ('teori','theory','tekst','text')",(subject,)).fetchall()
            candidates=[]
            for row in rows:
                try:
                    entry=json.loads(row[0]);path=Path(entry['path']).resolve()
                    if not path.is_relative_to(index.root.resolve()) or entry.get('subject')!=subject:continue
                    stat=path.stat();stamp=json.dumps([stat.st_mtime_ns,stat.st_size,subject,entry['book']],ensure_ascii=False)
                    if entry.get('source_stamp')!=stamp:continue
                    text=entry.get('text','').strip()
                    if not text:continue
                    words=set(_terms(text));matched=words&focus
                    if matched:candidates.append((entry,words,matched))
                except (KeyError,TypeError,ValueError,OSError):continue
            if not candidates:return empty
            rarity={term:math.log(1+(len(rows)+1)/(1+sum(term in words for _,words,_ in candidates))) for term in focus}
            chapters={n.split('.')[0] for n in re.findall(r'\b\d+\.\d+(?:\.\d+)*\b',str(request.get('title','')))}
            def score(candidate):
                entry,words,matched=candidate;heading=set(_terms(entry.get('title','')))
                return (sum(rarity[t] for t in matched)+4*sum(rarity[t] for t in heading&focus)+
                        .3*len(words&context)+3*(entry.get('number','').split('.')[0] in chapters))
            candidates.sort(key=score,reverse=True)
            threshold=max(2,score(candidates[0])*.25)
            candidates=[candidate for candidate in candidates if score(candidate)>=threshold]
            whole_deck=bool(request.get('whole_deck'));limit=24 if whole_deck else 6
            budget=70000 if whole_deck else 18000;passages=[];seen=set();covered=set()
            for _ in range(limit):
                if not candidates or budget<500:break
                best=max(candidates,key=lambda c:score(c)+(2*len(c[2]-covered) if whole_deck else 0))
                candidates.remove(best);entry,words,matched=best
                text=self.excerpt(entry['text'],focus|context,min(7000,budget))
                identity=(entry['path'],hashlib.sha256(text.encode()).hexdigest())
                if identity in seen:continue
                passages.append(dict(id='B'+str(len(passages)+1),title=entry['title'],book=entry['book'],
                    text=text,source_id=entry.get('id',''),stamp=entry['source_stamp']))
                budget-=len(text);seen.add(identity);covered|=matched
            revision=hashlib.sha256(json.dumps(passages,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
            return dict(passages=passages,revision=revision)
        except (OSError,ValueError,sqlite3.Error):return empty
