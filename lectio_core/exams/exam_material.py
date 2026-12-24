"""Anything about an exam or an exam guide is never read, summarised or answered by the app.

Elev's rule (2026-11-09): "ting der omhandler eksamen eller eksamens guides skal ikke behandles".
It covers exams, mock exams (prøveeksamen, terminsprøve, årsprøve), exam preparation and exam guides
in the lessons. Træning > Eksamen is the student's own exam training and is not touched by this rule.
"""
import re
from urllib.parse import unquote, urlparse

# "eksamen", "eksamens…", "prøveeksamen", "eksamensvejledning", "eksamination"; "Højere Handelseksamen" too.
# English "exam" stands alone so "example" never counts. Keep identical to isExamMaterial in assets/ui/app.js.
EXAM_WORDS = re.compile(r'(?i)eksam|terminsprøve|årsprøve|(?<![^\W\d_])exam(?:s|ination\w*)?(?![^\W\d_])|(?<![^\W\d_])(?:mdt|mdl|mundtlig|skriftlig|skr)\.?\s+eks(?![^\W\d_])')
# Marks only an exam set or exam guide carries on its first page: a teacher's slides about a past exam set
# ("retteark Carlsberg.pptx") show "Merkantil studentereksamen", "Prøvesættet er underlagt ophavsret", "hhx251-AFS/A".
# A bare "studentereksamen" is no mark: a biography says "fik studentereksamen fra Viborg".
STRONG_WORDS = re.compile(r'(?i)merkantil\s+studentereksamen|højere\s+handelseksamen|højere\s+teknisk\s+eksamen|prøvesæt|eksamenssæt|eksamensopgave|eksamensvejledning|eksamensguide|prøveeksamen|terminsprøve|(?<![^\W\d_])(?:hhx|htx|stx|hf|eux)\d{3}(?![^\W_])')
# An exam set weighs its questions: "1.1 (10 %)" or "Opgave 1 – Virksomhedsanalyse, 45 %".
_WEIGHT = re.compile(r'\(\s*\d+(?:[.,]\d+)?\s*%\s*\)')
_WEIGHTED_TASK = re.compile(r'(?im)^\s*opgave\s+\d+\s*[–-]\s*[^\n,]{3,80},\s*\d+\s*%\s*$')
SKIP_REASON = 'Eksamen – behandles ikke.'


def is_exam_text(text):
    return bool(EXAM_WORDS.search(str(text or '')))


def is_exam_link(title, url=''):
    """The link's own text or address names an exam ("Eksamensvejledning.pdf", ".../eksamen/...")."""
    try:
        path = unquote(urlparse(str(url or '')).path)
    except ValueError:
        path = ''
    return is_exam_text(title) or is_exam_text(path)


def is_exam_source(source):
    """A link, file or book page about an exam: its name, the start of its text, or an exam set's weights."""
    if source.get('exam') or is_exam_link(source.get('title'), source.get('url')):return True
    if is_exam_text(str(source.get('source_file') or '').rsplit('/', 1)[-1]):return True
    text = str(source.get('text') or '')
    # The heading of a document says what it is ("Højere Handelseksamen", "Spørgeramme … til den mundtlige eksamen").
    # A passing word further down does not: a history task to set up problem statements that says
    # "Herefter forløber eksaminationen som en dialog" in its third line is ordinary coursework.
    heading = [line for line in text[:1500].splitlines() if line.strip()][:2]
    # An exam set's cover marks stand on its first page; an exercise text that mentions
    # "studentereksamensordning" halfway down a grammar page is no exam.
    if is_exam_text('\n'.join(heading)) or STRONG_WORDS.search(text[:600]):return True
    if source.get('source_kind') in ('opgave', 'case'):
        return len(_WEIGHT.findall(text)) >= 2 or bool(_WEIGHTED_TASK.search(text))
    return False


def mark_exam_link(link):
    """Stop before any network or cached read, and drop what an earlier version read."""
    if not (getattr(link, 'exam', False) or is_exam_link(link.title, link.url)):
        return False
    link.exam = True
    for name in ('text', 'error', 'notice', 'source_file', 'source_pages', 'source_chapter', 'content_digest', 'book_view'):
        setattr(link, name, '')
    link.images = []
    link.embedded_references = []
    return True


def _origin(source):
    """The document a derived task came from: a slide task names its presentation."""
    origin = source.get('slide_source_title') or source.get('origin_title') or str(source.get('origin') or '').split(' · ')[0]
    return str(origin or '')


def exam_titles(sources):
    """Titles of exam documents, so tasks taken out of them can be recognised too."""
    return {str(source.get('title')) for source in sources if source.get('title') and is_exam_source(source)}


def without_exam_sources(sources, titles=()):
    """No exam source and no task taken out of one ("Opg. 2: Vækststrategi" from a slide in an exam set)."""
    titles = set(titles) | exam_titles(sources)
    return [source for source in sources if not is_exam_source(source) and not (_origin(source) and (_origin(source) in titles or is_exam_link(_origin(source))))]


def without_exam_material(item):
    """The lesson without its exam links, exam sources and the teacher's lines about the exam."""
    links = item.get('links', [])
    exams = [link for link in links if is_exam_source(link)]
    titles = {str(link.get('title')) for link in exams if link.get('title')}
    fields = ('note', 'homework_text', 'other_text')
    scoped = ('_task_scope_sources', '_resolved_task_sources', 'task_sources')
    if not exams and not any(is_exam_text(item.get(key)) for key in fields) \
            and all(without_exam_sources(item.get(key) or []) == list(item.get(key) or []) for key in scoped):
        return item
    result = dict(item, links=[link for link in links if link not in exams])
    for key in scoped:
        if key in item:
            result[key] = [source for source in without_exam_sources(item[key], titles)
                           if not any(source.get('url') == link.get('url') for link in exams if link.get('url'))]

    def about_exam(line):
        return is_exam_text(line) or any((link.get('title') and link['title'] in line) or (link.get('url') and link['url'] in line) for link in exams)

    for key in fields:
        # Only the exam's own lines go; the lesson's other readings and tasks stay.
        result[key] = '\n'.join(line for line in str(item.get(key) or '').splitlines() if not about_exam(line))
    return result
