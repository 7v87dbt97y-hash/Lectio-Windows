"""Look up models chosen by the answer, including open questions asking which analyses to use."""
import re

from lectio_core.books.book_models import _MODEL_WORD, _fold, _names_model
from lectio_core.books.task_book_lookup import _book_for, _tasks, is_theory


RULE = '''VALG AF ANALYSER OG MODELLER: Når opgaven spørger, hvilke analyser eller modeller der bør bruges,
skal du selv vælge relevante modeller fra fagets bog og aktivt slå deres afsnit op via read_sections,
også når opgaven ikke nævner modelnavnene. En løs liste med navne er ikke en besvarelse.
Begrund hvert valg med kæden: konkret oplysning fra casen → relevante dele af bogens model →
hvad analysen skal undersøge → hvilken beslutning resultatet hjælper virksomheden med at træffe.
Forklar modellens egne begreber præcist ud fra de læste sider. Skeln mellem en undersøgelse,
en model og afprøvning af kampagnen. Opfind ikke undersøgelsesresultater.
Indsæt bogens tilgængelige modelbilleder med lectio-skabelon-blokkene ved den relevante forklaring.
Vælg få velbegrundede modeller, så hvert valg kan forklares inden for den ønskede svarlængde.'''


def answer_tasks(sources, answer):
    """Associate answer sections with their own tasks; never leak a choice into another task."""
    tasks = _tasks(sources)
    headings = list(re.finditer(r'(?m)^#{1,6}\s+(.+?)\s*$', str(answer or '')))
    for task in tasks:
        title = _fold(task.get('title'))
        start = next((h for h in headings if _fold(h[1]) == title), None)
        if start:
            end = next((h.start() for h in headings if h.start() > start.start()
                        and any(_fold(h[1]) == _fold(t.get('title')) for t in tasks)), len(answer))
            yield task, answer[start.end():end]
        elif len(tasks) == 1:
            yield task, str(answer or '')


def only_an_everyday_word(title, name, text):
    """A section named by one ordinary word ("11. Årsrapporten", "24.3 Logistiksystemet") is no choice because the
    word stands in a sentence ("Søg i årsrapporten"). It is one when the answer sets it as a term of its own: in a
    heading, in bold, under a picture, or with the section's number."""
    word = _fold(name)
    if ' ' in word or re.search(_MODEL_WORD, word) or re.search(r'[A-ZÆØÅ]{2}', name):
        return False
    set_out = re.findall(r'(?m)^#{1,6}\s+(.+)$|\*{1,2}([^*\n]+)\*{1,2}', text)
    if any(re.search(r'(?:^| )' + re.escape(word) + r'(?: |$)', _fold(part)) for parts in set_out for part in parts):
        return False
    number = re.match(r'\s*(\d+(?:\.\d+)*)', title)
    return not (number and re.search(r'(?<![\d.])' + re.escape(number[1]) + r'\.?\s+' + re.escape(word), text.casefold()))


def chosen_sections(sources, answer, shelf):
    """Use the subject's indexed theory titles to discover choices in the draft, without invented URLs."""
    wanted, seen = [], set()
    for task, text in answer_tasks(sources, answer):
        task['selected_model_text'] = text
        book = _book_for(task, shelf)
        if not book:
            continue
        # Line by line: "Porter" in one place and "værdikæde" in another do not name "Porters værdikæde".
        lines = [line for line in map(_fold, text.splitlines()) if line]
        for page in book['pages']:
            name = re.sub(r'^\s*\d+(?:\.\d+)*\.?\s*', '', page['title'])
            if not is_theory(page['title']) or not any(_names_model(name, line, True) for line in lines) or only_an_everyday_word(page['title'], name, text):
                continue
            if page['url'] not in seen:
                seen.add(page['url'])
                wanted.append(dict(title=page['title'], url=page['url'], book=book['title'],
                                   why='Modellen er valgt i besvarelsen og skal begrundes ud fra bogen'))
    return wanted[:8]
