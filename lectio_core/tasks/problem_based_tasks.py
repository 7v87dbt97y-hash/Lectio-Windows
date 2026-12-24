"""A problem-based task (PBL): a problem, work questions the student chooses, and one product at the end.

"PBL-opgave 27.1: Produktion i bilbranchen" states a problem, asks the student to formulate work questions
("Eksempler på arbejdsspørgsmål kan være: …", fifteen of them), points to videos and to the student's own search,
and ends in a PowerPoint for a talk. Read as an ordinary exercise it has one question and a long tail: the examples
were either all answered or all ignored, and the questions about how the student will work were answered as content.
"""
import re

_TITLE = re.compile(r'(?i)^\s*pbl\b')
_WORK_QUESTIONS = re.compile(r'(?i)\b(?:udarbejd\w*|formul[eé]r\w*|opstil\w*|lav\w*|vælg\w*|find\w*)\b[^.!?\n]{0,120}\barbejdsspørgsmål\w*|'
                             r'\bformulering\s+af\s+arbejdsspørgsmål\w*|\beksempler\s+på\s+arbejdsspørgsmål\w*')


def is_problem_based(task):
    """The task is a PBL task by its name, or it asks the student to make the work questions."""
    if task.get('source_kind') not in ('opgave', 'case') or task.get('error'):
        return False
    return bool(_TITLE.match(str(task.get('title') or '')) or _TITLE.match(str(task.get('text') or '')) or _WORK_QUESTIONS.search(str(task.get('text') or '')))


def problem_based_instructions(sources):
    """What the writer is told about the lesson's PBL tasks; '' when there are none."""
    from lectio_core.office.presentation_outputs import requires_presentation
    # A PBL task the student presents gets the preparation instead (tasks/presentation_prep.py).
    tasks = [task for task in sources if is_problem_based(task) and not task.get('presentation_prep')]
    if not tasks:
        return ''
    names = ', '.join(str(task.get('id') or task.get('title') or 'opgaven') for task in tasks)
    lines = [
        'PROBLEMBASERET OPGAVE (PBL): ' + names,
        'Opgaven stiller et problem, og eleven vælger selv de arbejdsspørgsmål, der skal til for at besvare det. Det er dig, der løser opgaven, som eleven ville gøre det; skriv ikke en vejledning i, hvordan den kan løses.',
        'Vælg 5-8 arbejdsspørgsmål, som tilsammen besvarer problemet. Tag dem fra opgavens egne eksempler, hvor de passer, og formulér selv andre, hvis noget mangler. Eksemplerne er et udvalg at vælge fra: de skal ikke alle besvares. Spørgsmål, der står under selve problemet som dele af det, skal alle besvares.',
        'Spørgsmål om elevens arbejdsgang (hvilke informationer eleven har, hvor mere skal findes, hvordan problemet ønskes løst) er ikke indhold: besvar dem ikke, og gengiv dem ikke.',
        'Brug begreberne fra det kapitel, opgaven nævner, og brug dem på opgavens konkrete virksomheder eller forhold: hvert arbejdsspørgsmål besvares med fagbegreb, konkret iagttagelse og hvad den betyder for problemet.',
        'Konkrete oplysninger om virksomheder (tal, årstal, fabrikker, arbejdsgange) skal komme fra en kilde, du har læst: opgavens tekst, en læst video (source_kind video) eller en webside, du selv har fundet. Beder opgaven eleven om selv at søge yderligere information, er det dig, der søger; de læste websider skrives i web_sources.',
        'En læst video uden tale er læst gennem sine vedhæftede billednedslag med tidsmærker: beskriv kun det, billederne viser (fx robotter, samlebånd, håndarbejde, antal personer ved en station), og knyt det til fagbegreberne.',
        'En video eller udsendelse, opgaven nævner som forslag (»Se fx«), men som ikke står blandt kilderne, standser ikke opgaven: find oplysninger om det samme med websøgning, og skriv én gang i missing, hvilken optagelse der ikke er læst, og hvad eleven selv skal se i den. Planen er stadig ready=true.',
    ]
    if any(requires_presentation(task) for task in tasks):
        lines += [
            'Produktet er PowerPointen: den er besvarelsen. Byg planen sådan: slide 1 opgavens emne som titel; slide 2 problemet, ordret fra opgaven; slide 3 de valgte arbejdsspørgsmål som korte punkter; derefter ét til to slides pr. arbejdsspørgsmål med spørgsmålet (forkortet til højst 90 tegn) som overskrift; hvor to ting sammenlignes, et slide med lighederne og forskellene stillet over for hinanden; til sidst en konklusion, der svarer direkte på problemet og hver af dets dele, og et sidste slide »Kilder« med de videoer, bogafsnit og websider, der faktisk er brugt (navn og udgiver, ingen adresser). Kildeslidet er en del af denne opgave, selv om andre PowerPoints ikke har et.',
            'Sæt video_source_id på det slide, hvor en læst video bruges, så klippet kan åbnes fra slidet. Stikord på slidene; den sammenhængende forklaring, som eleven kan sige den, står i talernoterne.',
        ]
    else:
        lines.append('Skriv hvert valgt arbejdsspørgsmål som fed overskrift med svaret under, og slut med en konklusion, der svarer direkte på problemet og hver af dets dele.')
    return '\n\n' + '\n'.join(lines)
