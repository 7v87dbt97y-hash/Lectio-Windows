"""Exact task boundaries for Word answers, independent of the selected style."""
import hashlib
import re
import time
import unicodedata
from pathlib import Path

from lectio_core.tasks.processed_tasks import task_key
from lectio_core.answers.task_documents import task_display_title, task_section_title, task_document_title, task_document_name
from lectio_core.answers.page_documents import merge_page_documents


def _plain(value):
    return ' '.join(unicodedata.normalize('NFC', str(value)).replace('**', '').strip().casefold().split())


def _loose(value):
    """A task title as a heading may give it: "Opgave til Hala Madrid:" and "«Opgaver til Hala Madrid»" are
    "Opgaver til Hala Madrid" ("hala madrid"); "4) Lav opgaverne til Hala Madrid", a teacher's point, is not."""
    words=' '.join(re.sub(r'[^\w]+',' ',_plain(value)).split())
    return re.sub(r'^(?:opgaver?(?:ne)?|øvelser?(?:ne)?|exercises?|tasks?|ejercicios?)\s+(?:til|to|for|para)\s+','',words)


def _named(names,title):
    return names.get(_plain(title)) or names.get(' '+_loose(title),set())


def _reference(value):
    match = re.match(r'^(opgave|case|task|exercise|øvelse|ejercicio)\s+(\d+(?:[.,]\d+)+)(?![\d.,])(?:\s|[:–—-]|$)', _plain(value))
    if not match:return None
    return match[1], tuple(int(n) for n in re.split('[.,]', match[2]))


def _task_names(tasks):
    names={};references={}
    for task in tasks:
        key=task_key(task)
        for title in (task.get('title',''), task_display_title(task), task_display_title(task,include_book=True), task_section_title(task),*task.get('answer_heading_aliases',[])):
            if title:
                names.setdefault(_plain(title),set()).add(key)
                if len(_loose(title))>=6:names.setdefault(' '+_loose(title),set()).add(key)
        ref=_reference(task.get('title',''))
        if ref:references.setdefault(ref,set()).add(key)
    return names,references


def heading_task(title, tasks):
    """The one task a heading names by its title or number ("Opgaver til Hala Madrid"), else None."""
    names,references=_task_names(tasks)
    found=_named(names,title) or references.get(_reference(title),set())
    numbered=re.findall(r'(?i)\b(?:opgave|case|task|exercise|øvelse|ejercicio)\s+\d+(?:[.,]\d+)+',title)
    return next(iter(found)) if len(found)==1 and len(numbered)<=1 else None


def own_answer(answer, task, tasks):
    """This task's part of a saved text: from the heading that names it to the next one that names another task.

    A task without a Word file of its own (an Excel answer, answers kept in one file) is saved with the whole module's
    text. A text that does not name the task is returned as it is."""
    text=str(answer or '');key=task_key(task)
    named=[(match.start(),found) for match in re.finditer(r'(?m)^#{1,6}[ \t]+([^\n]+)',text) if (found:=heading_task(match[1].strip(),tasks))]
    start=next((at for at,found in named if found==key),None)
    if start is None:return text.strip()
    return text[start:next((at for at,found in named if at>start and found!=key),len(text))].strip()


def task_answer_sections(answer, tasks):
    """Return each whole original task; ambiguous/missing boundaries never share a file."""
    names,references=_task_names(tasks)
    keys={task_key(task) for task in tasks}
    if not keys:return {}
    # One task owns the whole answer, whatever headings it uses for its parts,
    # unless a heading names a different number than the task's own. An unnumbered
    # task (a teacher slide) has no other task in scope that a heading could mean.
    if len(keys)==1:
        own=_reference(tasks[0].get('title',''))
        for match in re.finditer(r'(?m)^#{1,6}[ \t]+([^\n]+)',answer):
            ref=_reference(match[1].strip())
            if ref and own and ref!=own:raise ValueError('Besvarelsens opgaveafsnit kan ikke adskilles sikkert: '+match[1].strip())
        return {next(iter(keys)):answer.strip()}
    headings=[]
    for match in re.finditer(r'(?m)^#{1,6}[ \t]+([^\n]+)',answer):
        title=match[1].strip();ref=_reference(title)
        found=_named(names,title) or references.get(ref,set())
        # A heading naming several tasks cannot identify an atomic answer.
        numbered=re.findall(r'(?i)\b(?:opgave|case|task|exercise|øvelse|ejercicio)\s+\d+(?:[.,]\d+)+',title)
        if found and len(found)==1 and len(numbered)<=1:
            headings.append((next(iter(found)),match.start(),match.end(),len(match[0].split()[0])))
        elif found or ref:
            raise ValueError('Besvarelsens opgaveafsnit kan ikke adskilles sikkert: '+title)
    if headings:
        level=min(h[3] for h in headings)
        boundaries=[h for h in headings if h[3]==level]
        if {h[0] for h in boundaries}==keys:
            current=None
            for key,start,end,depth in headings:
                if depth==level:current=key
                elif key!=current:raise ValueError('En anden opgaves overskrift står inde i besvarelsen af den foregående opgave: '+answer[start:end].lstrip('# ').strip())
            headings=boundaries
    headings=[h[:3] for h in headings]
    if len(keys)==1 and not headings:return {next(iter(keys)):answer.strip()}
    if {key for key,_,_ in headings}!=keys or len(headings)!=len(keys):
        raise ValueError('Besvarelsen mangler entydige overskrifter til hver opgave. Opdatér modulet igen.')
    result={}
    for index,(key,start,_) in enumerate(headings):
        end=headings[index+1][1] if index+1<len(headings) else len(answer)
        result[key]=answer[start:end].strip()
    return result


def split_word_answers(path, answer, tasks, *, module_title='', selected_keys=None, output_directory=None):
    """Create separate editable files without rewriting or overwriting the input."""
    tasks=list(tasks);sections=task_answer_sections(answer,tasks)
    path=Path(path);files=[];folder=None;done=set()
    for task in tasks:
        key=task_key(task)
        if selected_keys is not None and key not in selected_keys:continue
        # Two tasks with one key share one answer section; a second file would collide with the first.
        if key in done:continue
        done.add(key)
        title=task_document_title([task]);word_title=title
        if len(tasks)>1:
            if folder is None:folder=Path(output_directory or path.parent/'Enkeltopgaver')/str(time.time_ns())
            target=folder/hashlib.sha256(key.encode()).hexdigest()[:12]/task_document_name(title)
            merge_page_documents(target,inputs=[dict(path=str(path),tasks=[task],source_tasks=tasks)],
                tasks=[task],title=word_title,role='Besvarelse',module_title=module_title)
            # The section's own "# 9.C Sergio habla del Clásico" is the file's title: it stands once.
            own=re.match(r'#\s+([^\n]+)\n*',sections[key]);section=sections[key][own.end():] if own and _loose(own[1])==_loose(word_title) else sections[key]
            text=target.with_suffix('.md');text.write_text('# '+word_title+'\n\n'+section+'\n',encoding='utf-8')
        else:target=path;text=path.with_suffix('.md')
        files.append(dict(path=str(target),text=str(text) if text.is_file() else '',answer=sections[key],format='Word',
            document_title=title,task_title=task['title'],task_source_file=task.get('source_file') or task.get('file','')))
    return files
