"""A PowerPoint for the class from a module's own material, made when the student presses "Lav PowerPoint".

It stands beside the module's answers and never changes them. The look and the wording follow what the student
asked for: their own description if they wrote one, else three problem statements; few words, a plain slide and speaker notes in ordinary language.
"""
import hashlib
import json
import re
import threading
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from lectio_core.foundation.storage import atomic_json

DECK_TASK_ID = 'DECK'


def deck_instruction(description=''):
    """With nothing written, the student's standard deck; what the student writes goes before everything but the rules on truth and few words."""
    wish = str(description or '').strip()
    plan = ('Elevens egen beskrivelse af PowerPointen går forud for opbygningen herunder:\n' + wish + '\n'
            'Følg beskrivelsen. Det, den ikke nævner, bestemmer du selv ud fra materialet: normalt 8-11 slides med forside, '
            'ét til to slides til hvert hovedpunkt, en kort konklusion og et slide med kilderne.' if wish else
            'Lav selv tre problemstillinger ud fra materialet: én redegørende, én analyserende og én diskuterende. '
            'Skriv ordet Redegørende, Analyserende eller Diskuterende foran hver af dem. '
            'Passer problemstillinger ikke til faget eller materialet, så brug modulets tre vigtigste emner i stedet.\n'
            'Opbygning, 8-11 slides i denne rækkefølge: forside med emnet, et slide med problemstillingerne eller emnerne, ét til to slides til hver af dem, '
            'en kort konklusion og et slide med kilderne.')
    return ('Lav en PowerPoint, som eleverne selv kan fremlægge for klassen, ud fra modulets materialer.\n'
            + plan + '\n'
            'Brug materialet; brug iBog-teksterne, hvis der er tvivl.\n'
            'Skriv enkelt, som en elev selv ville skrive det. Overskrifter er korte spørgsmål eller emner, ikke hele konklusioner. '
            'Højst fire punkter pr. slide og højst 12 ord pr. punkt, højst tre punkter ved siden af et billede eller citat. Ingen fagligt pyntede vendinger. Talernoterne er korte, i almindeligt '
            'talesprog, i vi-form, så eleverne kan sige dem højt.\n'
            'Citater skal stå ordret i materialet, og intet må opfindes. Hører et bilag eller en kilde forkert hjemme, så skriv det i talernoterne. '
            'Bruger du et originalt billede fra materialet, skal det på forsiden eller på det slide, det handler om.\n'
            'Sæt planen i presentations med source_id ' + DECK_TASK_ID + ' og ready=true. answer er bare en kort opsummering af PowerPointen.')


def deck_task(title, description=''):
    """The one task the model sees: the module's own tasks are material for this deck, not work to answer."""
    return dict(id=DECK_TASK_ID, title=str(title or 'Fremlæggelse')[:90], text=deck_instruction(description), source_kind='opgave',
                error='', class_presentation=True, presentation_format='powerpoint', deck_style='plain')


def deck_context(context, title, description=''):
    sources = [dict(source, source_kind='materiale') if source.get('source_kind') in ('opgave', 'case') else source for source in context.get('sources', [])]
    context = dict(context, sources=sources + [deck_task(title, description)], instructions=deck_instruction(description))
    context.pop('topic_research', None)
    return context


def deck_title(module, sources=()):
    """The lesson's topic ("Den amerikanske revolution"), else its first task's title; never its day and room."""
    parts = [part.strip() for part in re.split(r'\s+-\s+', str((module or {}).get('title') or ''))]
    if len(parts) >= 3:
        return parts[-1]
    task = next((source.get('title') for source in sources if source.get('source_kind') in ('opgave', 'case') and source.get('title')), '')
    return str(task or 'Fremlæggelse')


def tidy_deck_plan(plan):
    """The student's plain deck: a picture on the front when there is one, and a quote stays with its points or in the notes."""
    if not isinstance(plan, dict) or not isinstance(plan.get('slides'), list) or not plan['slides']:
        return plan
    slides = []
    for slide in plan['slides']:
        slide = dict(slide) if isinstance(slide, dict) else slide
        if isinstance(slide, dict):
            body = [str(point) for point in slide.get('body') or []]
            quote = str(slide.get('quote') or '')
            if quote and (len(body) > 3 or sum(map(len, body)) > 360):
                slide['notes'] = (str(slide.get('notes') or '') + '\n\nCitat: "' + quote + '"').strip()
                slide['quote'] = ''
        slides.append(slide)
    first = slides[0]
    used = next((number for slide in slides if isinstance(slide, dict) for number in slide.get('image_attachments') or []), None)
    if isinstance(first, dict) and not first.get('image_attachments') and len(first.get('body') or [])<=1 and used is not None:
        slides[0] = dict(first, image_attachments=[used])
    return dict(plan, slides=slides)


class ModuleDecks:
    """Where each module's PowerPoint stands; a job the app no longer runs is reported as stopped."""

    def __init__(self, directory):
        self.root = Path(directory)
        self.running = set()
        self.lock = threading.RLock()  # two clicks at once both found the folder free and started two decks

    def folder(self, url):
        query = {key.lower(): value for key, value in parse_qsl(urlsplit(str(url or '')).query)}
        ident = query.get('absid') or query.get('id') or ''
        if not re.fullmatch(r'\d+', ident):
            raise ValueError('PowerPoint kan kun laves på et modul.')
        return self.root / hashlib.sha256(ident.encode()).hexdigest()[:32]

    def status(self, url):
        folder = self.folder(url)
        # Read and judged under the lock: a finish() between the two made a deck just made read as broken off.
        with self.lock:
            try:
                state = json.loads((folder / 'status.json').read_text(encoding='utf-8'))
            except (OSError, ValueError):
                state = dict(status='none')
            if state.get('status') == 'running' and str(folder) not in self.running:
                state = dict(state, status='error', error='Arbejdet blev afbrudt, da appen lukkede. Prøv igen.')
        if state.get('path') and not Path(state['path']).is_file():
            state.pop('path')
        return state

    def begin(self, url, description='', updated=''):
        """False when this module's PowerPoint is already being made."""
        folder = self.folder(url)
        with self.lock:
            if str(folder) in self.running:
                return False
            self.running.add(str(folder))
            try:
                folder.mkdir(parents=True, exist_ok=True)
                previous = self.status(url).get('path', '') if (folder / 'status.json').exists() else ''
                atomic_json(folder / 'status.json', dict(status='running', updated=updated, description=str(description or '')[:2000], path=previous, error=''))
            except Exception:
                # Not begun after all: every later click was told the deck was being made, until the app restarted.
                self.running.discard(str(folder))
                raise
        return True

    def finish(self, url, *, path='', error='', updated=''):
        folder = self.folder(url)
        with self.lock:
            try:
                previous = {}
                try:
                    previous = json.loads((folder / 'status.json').read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    pass
                atomic_json(folder / 'status.json', dict(previous, status='error' if error or not path else 'done', updated=updated,
                                                         path=path or previous.get('path', ''), error=str(error or '')[:300]))
            finally:
                # Ended also when the status cannot be written: the status then reads as broken off, and a new deck can start.
                self.running.discard(str(folder))
