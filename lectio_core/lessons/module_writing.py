"""Per-module writing choices. Selection and explicit application are separate."""
from __future__ import annotations

import copy
import re
import threading
from functools import lru_cache
from urllib.parse import urlparse, parse_qs

from lectio_core.foundation.storage import atomic_json, load_json

STYLE_VERSION = 1
STYLES = (
    ('standard', 'Standard', 'Korte, enkle svar med dine faste instruktioner.', 'Svar kort og enkelt: sigt efter 80-120 ord under hvert spørgsmål og aldrig over 150, i korte sætninger og hverdagssprog. Skriv kun det, spørgsmålet beder om.'),
    ('simple', 'Kort og enkel', 'Korte, direkte svar i et enkelt sprog.', 'Svar meget kort: 2-4 korte sætninger i et enkelt sprog under hvert spørgsmål, omkring 50 ord og aldrig over 80. Ét afsnit pr. spørgsmål. Kun det, spørgsmålet beder om.'),
    ('detailed', 'Uddybende', 'Grundige svar med forklaringer, sammenhænge og eksempler.', 'Giv grundige svar: mindst 80 ord under hvert spørgsmål, der ikke kun er en beregning eller et faktum, med tydelige begrundelser, relevante sammenhænge og konkrete eksempler fra materialet. Undgå gentagelser.'),
    ('simple_explained', 'Kort svar + uddybende forklaring', 'Først et enkelt svar, derefter en forklaring nedenunder.', 'Skriv under HVERT oprindeligt spørgsmål: først ét kort og enkelt svar på højst 40 ord i sit eget afsnit, derefter en kort forklaring i et nyt afsnit nedenunder på højst 70 ord, så der aldrig står over 130 ord i alt under spørgsmålet. Bevar spørgsmålenes rækkefølge; saml ikke alle korte svar og forklaringer i to separate dokumentdele.'),
    ('steps', 'Trin for trin', 'Vis fremgangsmåde og mellemtrin i en tydelig rækkefølge.', 'Forklar løsningen som en nummereret liste (1., 2., 3. …) under hvert spørgsmål, med mindst to trin, omkring 110 ord og aldrig over 140 ord pr. spørgsmål. Vis nødvendige mellemregninger og forklar, hvorfor de enkelte trin udføres. Afslut hvert spørgsmål med et klart svar.'),
    ('bullets', 'Punktform', 'Korte, overskuelige punkter under hvert spørgsmål.', 'Skriv KUN i korte punkter (linjer, der starter med "- ") under hvert oprindeligt spørgsmål, højst 5 punkter på ca. 20 ord og højst 100 ord pr. spørgsmål. Bevar faglige begrundelser. Brug kun sammenhængende tekst, når lærerens opgave udtrykkeligt kræver det.'),
    ('academic', 'Faglig og præcis', 'Præcise fagbegreber og tydelige argumenter.', 'Skriv fagligt præcist og kort, omkring 100 ord og aldrig over 130 ord pr. spørgsmål. Nævn fagets modeller og begreber ved deres navn, og begrund hver påstand med en konkret oplysning fra materialet. Skriv sagligt uden jeg-form og uden fyldord, i korte sætninger.'),
    ('beginner', 'Let at forstå', 'Forklar begreber og metoder fra bunden.', 'Skriv, så en, der aldrig har haft faget, forstår det: hverdagsord og korte sætninger, omkring 100 ord og aldrig over 130 ord pr. spørgsmål. Hver gang et fagbegreb eller en model nævnes første gang, forklares det med almindelige ord i samme sætning ("… det vil sige …"). Brug højst to fagbegreber pr. spørgsmål, ingen opremsninger af fagord, og højst ét enkelt eksempel.'),
    ('exam', 'Eksamensbesvarelse', 'Fokuserede svar med belæg, vurdering og konklusion.', 'Skriv en fokuseret eksamensbesvarelse på HHX-niveau, omkring 130 ord og aldrig over 160 ord pr. spørgsmål, konklusionen medregnet. Besvar opgaveordene præcist, begrund påstande med materialets oplysninger, vurder hvor opgaven kræver det, og afslut hver opgave med et afsnit, der begynder med "Konklusion:" (på opgavens sprog).'),
    ('oral', 'Til mundtlig forklaring', 'Et naturligt sprog, som er nemt at forklare højt.', 'Skriv, som eleven ville sige det højt til læreren: talesprog i jeg-form med tydelige overgange ("Først …", "Det betyder, at …", "Derfor …"), omkring 100 ord og aldrig over 130 ord pr. spørgsmål. Korte sætninger; ingen parenteser, skråstreger, forkortelser, tabeller eller lange opremsninger. Bevar korrekt faglighed og de oprindelige spørgsmål; skriv ikke et rollespil eller opdigtede personlige erfaringer.'),
)
_STYLES = {row[0]: row for row in STYLES}
# Words of written text under one question. Uddybende alone has no ceiling: every other style is short and simple.
WORD_LIMITS = {'standard': 150, 'simple': 80, 'simple_explained': 130, 'steps': 140, 'bullets': 100, 'academic': 130, 'beginner': 130, 'exam': 160, 'oral': 130}
_SHORT_AND_SIMPLE = (' Fælles for alle svar: ingen indledning eller afrunding, gentag ikke spørgsmålet, ingen ekstra underoverskrifter og ingen tabeller eller '
    'punktopstillinger, opgaven ikke selv beder om. Beregninger må stå i fuld længde og tæller ikke med. Kræver opgaven citater, så højst ét kort citat pr. punkt. '
    'Længden gælder, medmindre læreren udtrykkeligt kræver et omfang eller et længere produkt, fx et essay.')


def style_choice(value):
    if not isinstance(value, str) or value not in _STYLES:
        raise ValueError('Vælg en af modulets skrivestile.')
    row = _STYLES[value]
    return dict(id=row[0], label=row[1], description=row[2], instruction=row[3], version=STYLE_VERSION)


def style_signature(choice=None):
    choice = choice or {}
    name = choice.get('id', 'standard')
    base = 'standard' if name == 'standard' else name + ':' + str(choice.get('version', STYLE_VERSION))
    return base + ('|da' if choice.get('language') == 'da' else '')


@lru_cache(maxsize=16384)
def _module_key(url):
    parsed = urlparse(url); query = parse_qs(parsed.query)
    ident = query.get('absid', [''])[0]
    if not ident.isdigit() or '/aktivitet/' not in parsed.path.lower(): return ''
    return parsed.netloc.lower() + parsed.path.lower() + '?absid=' + ident


def module_key(url):
    key = _module_key(str(url))
    if not key: raise ValueError('Åbn et gyldigt modul først.')
    return key


class ModuleWritingStyles:
    def __init__(self, directory):
        self.file = directory / 'module-writing-styles.json'
        self.lock = threading.RLock()
        self.entries = load_json(self.file, {}, validator=lambda data: isinstance(data, dict) and all(
            isinstance(key, str) and isinstance(row, dict) and row.get('selected') in _STYLES
            and row.get('applied') in _STYLES for key, row in data.items()))

    def snapshot(self, url):
        with self.lock:
            row = self.entries.get(module_key(url), dict(selected='standard', applied='standard'))
            return dict(selected=row['selected'], applied=row['applied'], pending=row['selected'] != row['applied'],
                        language='subject', language_set=False,
                        options=[{k: v for k, v in style_choice(name).items() if k != 'instruction'} for name in _STYLES])

    def select(self, url, value):
        style_choice(value)
        with self.lock:
            updated = copy.deepcopy(self.entries)
            row = updated.setdefault(module_key(url), dict(selected='standard', applied='standard'))
            row['selected'] = value
            atomic_json(self.file, updated)
            self.entries = updated
            return self.snapshot(url)

    def active(self, url):
        try:
            state = self.snapshot(url)
            return dict(style_choice(state['applied']), language=state['language'], language_set=state['language_set'])
        except ValueError:return style_choice('standard')  # Non-module legacy work keeps its existing behavior.

    def apply(self, url, value):
        """Apply exactly the choice captured by the update click, even if changed later."""
        choice = style_choice(value)
        with self.lock:
            updated = copy.deepcopy(self.entries)
            row = updated.setdefault(module_key(url), dict(selected='standard', applied='standard'))
            row['applied'] = value
            atomic_json(self.file, updated)
            self.entries = updated
            return dict(choice, language='subject', language_set=False)


def apply_module_style(context, choice):
    """Every answer gets a style: Standard is short and simple too; only Uddybende may run long."""
    subject_language = {'Engelsk': 'engelsk', 'Spansk': 'spansk'}.get(str(context.get('writing_style', {}).get('subject', '')))
    # English and Spanish work is always written in the subject's language; there is no choice of Danish.
    # The subject's own instructions say so too, but stated here the answer cannot drift into Danish.
    if subject_language:
        # Info, resumés and summaries follow the subject's language too.
        profile = context.setdefault('writing_style', {})
        profile['answer_language'] = subject_language
        profile['instruction'] = (profile.get('instruction', '') + '\n\nSvarsprog for dette modul: ' + subject_language + '. Skriv alle svar, '
            'forklaringer, resuméer og læsenoter på ' + subject_language + ' – også når skrivestilen eller instruktionerne er skrevet på dansk. '
            'Bland ikke dansk ind i svarene. Bevar lærerens opgaveformuleringer og skabelon.').strip()
    # An exam task's weight decides its length (the book's guide): no style may cut it short, and nothing checks it against a word limit.
    if context.get('vo_exam_method'):
        context.setdefault('writing_style', {}).pop('module_style', None)
        return context
    choice = dict(style_choice((choice or {}).get('id', 'standard')), language='subject')
    if choice['id'] != 'detailed':
        choice['instruction'] += _SHORT_AND_SIMPLE
    profile = context.setdefault('writing_style', {})
    profile['module_style'] = choice
    # Standard adds no style text to the subject's instruction: its rule is the last thing in the prompt (style_reminder).
    if choice['id'] == 'standard':
        return context
    profile['instruction'] = (profile.get('instruction', '') + '\n\nValgt skrivestil for dette modul: ' + choice['instruction']
        + '\nDenne udtrykkeligt valgte stil styrer svarenes længde og form og går forud for alt andet om længde og form i de faste instruktioner, eksempler og referencer. Lærerens konkrete krav, opgavens ordlyd, korrekt faglighed og beregningsmetoder skal stadig følges.').strip()
    return context


def style_reminder(profile):
    """The last words of the prompt: a chosen style is what the student sees first, so it must not drown in the rest."""
    choice = (profile or {}).get('module_style') or {}
    if not choice.get('instruction'):
        return ''
    return '\n\nVALGT SKRIVESTIL "' + choice.get('label', '') + '" (går forud for alt andet om længde og form): ' + choice['instruction']


_TASK_HEADING = re.compile(r'(?i)^#{1,6}\s+\**\s*(?:opgave|case|task|exercise|tarea|ejercicio)\s+\d+(?:\.\d+)*\**\s*$')
_SENTENCE = re.compile(r'[.!?]+(?:\s|$)')
_CONCLUSION = re.compile(r'(?i)\b(?:konklusion|konkluder\w*|samlet\s+set|sammenfattende|conclusion|to\s+conclude|in\s+conclusion|overall|conclusión|en\s+conclusión|en\s+resumen)\b')


def _question_level(lines):
    """The heading level that marks a question; deeper sub-headings belong to the question above them."""
    levels, fenced = set(), False
    for line in lines:
        if line.strip().startswith('```'):
            fenced = not fenced
            continue
        match = None if fenced else re.match(r'^(#{1,6})\s', line.strip())
        if match:
            levels.add(len(match[1]))
    return 3 if 3 in levels else min(levels, default=0)


def _answer_sections(answer):
    """(question heading, text lines) under each heading; a task's own title holds no answer."""
    all_lines = str(answer or '').splitlines()
    level = _question_level(all_lines)
    sections, heading, lines, fenced = [], '', [], False
    for line in all_lines:
        # A block the app turns into a figure or a filled-in template (```lectio-figur, ```lectio-skabelon) is no text.
        if line.strip().startswith('```'):
            fenced = not fenced
            continue
        if fenced:
            continue
        match = re.match(r'^(#{1,6})\s+(.*)', line.strip())
        if match and len(match[1]) <= level:
            if heading or any(l.strip() for l in lines):
                sections.append((heading, lines))
            heading, lines = match[2].replace('**', '').strip(), []
        elif match:
            lines.append(match[2].replace('**', ''))
        else:
            lines.append(line)
    if heading or any(l.strip() for l in lines):
        sections.append((heading, lines))
    return [(title, body) for title, body in sections if any(l.strip() for l in body)]


def _prose(lines):
    """Written text: tables, calculation lines and blank lines are not prose."""
    kept = []
    for line in lines:
        text = line.strip()
        if not text or text.startswith('|') or re.search(r'(?:=|≈).*\d', text) and len(text.split()) < 25:
            continue
        kept.append(text)
    return kept


def _word_count(lines):
    return sum(len(re.findall(r'[\wæøåÆØÅáéíóúñüÁÉÍÓÚÑÜ]+', line)) for line in lines)


_SUB_QUESTION = re.compile(r'^\s*(?:\*\*[^*\n].*\*\*|__[^_\n].*__)\s*:?\s*$')


def _sub_questions(lines):
    """Bold question lines inside one heading's text (the teacher's numbered sub-questions). The answer's own
    bold labels ("**Stimuli**", "**Organisme**") are no questions: a question is numbered, asks, or is a whole line."""
    count = 0
    for line in lines:
        if not _SUB_QUESTION.match(line):
            continue
        text = line.strip().strip(':').strip().strip('*_').strip()
        count += bool(re.match(r'(?:\d+(?:\.\d+)*|[a-zæøå])[.):]\s', text, re.I) or text.endswith('?') or len(text.split()) >= 4)
    return count


def _style_findings(answer, choice, question_count=0, length_set=False):
    """(question heading or '', Danish description) for each measurable breach of the chosen style."""
    style = (choice or {}).get('id', 'standard')
    label = (choice or {}).get('label') or style
    sections = _answer_sections(answer)
    named = [(title, body) for title, body in sections if title]
    # Headings that do not separate the questions (fx only the task's own title above all the
    # answers) are no measure of one question: the whole answer is judged with room for each.
    if named and len(named) < question_count and not any(_sub_questions(body) for _, body in named):
        named = []
    # An answer without headings is judged as a whole, with room for each question.
    parts = named or [('', [line for _, body in sections for line in body])]
    findings = []
    for title, body in parts:
        # A teacher's heading over several numbered questions ("1. Hamilton", "2. La Fayette" …)
        # has room for each of them: the limit is per question, not per heading.
        scale = max(1, _sub_questions(body)) if title else max(1, question_count)
        prose = _prose(body)
        words = _word_count(prose)
        name = '"' + title[:60] + '"' if title else 'hele besvarelsen'
        if style == 'oral' and any(line.strip().startswith('|') for line in body):
            findings.append((title, f'Skrivestilen "{label}" skal kunne læses højt og må ikke indeholde tabeller. Skriv tabellen under {name} om til almindelige sætninger.'))
        if not words:
            continue
        sentences = sum(len(_SENTENCE.findall(line)) or 1 for line in prose)
        limit = WORD_LIMITS.get(style)
        if limit and not length_set and words > limit * scale:
            findings.append((title, f'Skrivestilen "{label}" tillader højst {limit * scale} ord, men der står {words} ord under {name}. Forkort svaret, så kun det nødvendige står tilbage.'))
        if style == 'detailed' and words < 60 * scale and sentences > 1:
            findings.append((title, f'Skrivestilen "{label}" kræver et grundigt svar, men der står kun {words} ord under {name}. Uddyb med begrundelser og eksempler.'))
        elif style == 'simple_explained':
            if len(prose) < 2 or _word_count(prose[:1]) > 40:
                findings.append((title, f'Skrivestilen "{label}" kræver først et kort svar på højst 40 ord og derefter en forklaring i et nyt afsnit under {name}.'))
        elif style == 'bullets':
            bullets = sum(bool(re.match(r'^[-*•]\s', line)) for line in prose)
            if bullets < 0.7 * len(prose):
                findings.append((title, f'Skrivestilen "{label}" kræver korte punkter, men {len(prose) - bullets} af {len(prose)} linjer under {name} er almindelig tekst. Skriv dem som punkter.'))
        elif style == 'steps' and sum(bool(re.match(r'^(?:\d+[.)]|trin\s+\d)', line, re.I)) for line in prose) < 2 and words > 25:
            findings.append((title, f'Skrivestilen "{label}" kræver nummererede trin, men der er ikke mindst to under {name}.'))
        elif style != 'detailed' and words > 40 and words / sentences > 24:
            findings.append((title, f'Skrivestilen "{label}" kræver korte sætninger, men sætningerne under {name} er i gennemsnit {round(words / sentences)} ord. Del dem op.'))
    if style == 'exam' and sections and not _CONCLUSION.search(' '.join(sections[-1][1])):
        findings.append((sections[-1][0], f'Skrivestilen "{label}" kræver en klar konklusion til sidst. Tilføj et afsnit, der begynder med "Konklusion:".'))
    return findings


def style_problems(answer, choice, question_count=0, length_set=False):
    """Measurable breaches of the chosen style, in Danish; length_set: the teacher decides the length."""
    return [message for _, message in _style_findings(answer, choice, question_count, length_set)]


# The teacher asks for a length or for a longer piece of writing: the word limit gives way, the simple language does not.
_SETS_LENGTH = re.compile(r'(?i)\b\d+\s*(?:-\s*\d+\s*)?(?:ord|sider|normalsider|tegn|words|pages|palabras|páginas)\b'
    r'|\b(?:skriv|lav|udarbejd|write|escribe)\s+(?:\w+\s+){0,3}(?:essay|stil|kronik|artikel|brev|rapport|synopsis|fortælling|novelle|story|letter|article|report|carta|redacción|texto)\b')


def task_sets_length(texts):
    return any(_SETS_LENGTH.search(str(text or '')) for text in texts)


def partial_correction(answer, choice, problems, question_count=0, length_set=False):
    """The flawed questions' text when the only flaws are the style's and each names its question, else ''.

    Writing an answer takes about as long as its length, so a correction sends back only what has to change.
    """
    findings = _style_findings(answer, choice, question_count, length_set)
    if not findings or {message for _, message in findings} != set(problems) or not all(title for title, _ in findings):
        return ''
    flawed = {title for title, _ in findings}
    return '\n\n'.join('### ' + title + '\n' + '\n'.join(body) for title, body in _answer_sections(answer) if title in flawed)


def splice_sections(answer, corrected):
    """answer with its questions' text replaced by the corrected ones; None when a heading does not match."""
    new = {title: body for title, body in _answer_sections(corrected) if title}
    if not new:
        return None
    lines = str(answer or '').splitlines()
    level = _question_level(lines)
    out, found, skipping, fenced = [], set(), False, False
    for line in lines:
        if line.strip().startswith('```'):
            fenced = not fenced
        match = None if fenced or line.strip().startswith('```') else re.match(r'^(#{1,6})\s+(.*)', line.strip())
        if match and len(match[1]) <= level:
            title = match[2].replace('**', '').strip()
            skipping = title in new
            out.append(line)
            if skipping:
                found.add(title)
                out.extend(new[title] + [''])
            continue
        if not skipping:
            out.append(line)
    return '\n'.join(out).strip() if found == set(new) else None
