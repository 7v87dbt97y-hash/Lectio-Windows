"""Tests are opened by the student with the app's login, never read as sources."""
import re
from urllib.parse import urlparse

# Keep these words and hosts identical to isTestMaterial in assets/ui/app.js.
TEST_WORDS = r'(?<![^\W_])(?:tests?|testen|testene|quiz(?:zer|zes)?|selvtest|multiple[\s-]+choice|(?:check|tjek)\s+(?:dig\s+selv|din\s+viden))(?![^\W_])'
# Statistics calls a method a test ("t-test", "χ²-test", "Test for uafhængighed"); a book section or slides about it is no quiz.
STATISTICS = r'(?:[-‐–]\s*tests?\b|\b(?:hypotese\w*|nulhypotese\w*|signifikans\w*|chi|χ|binomial\w*|p-værdi\w*|stikprøve\w*|goodness|uafhængighedstest\w*)|\bstatistiske?\s+tests?\b|\btests?\s+(?:for|af)\s+(?:en\s+|et\s+)?(?:uafhængighed|homogenitet|normalfordel|middelværdi|andel|varians)\w*)'
CONTEXT_WORDS = r'(?:\b(?:prøv|tag|lav|løs|tjek|check)\w*\s+(?:denne|den|en|jeres|din|vores)?\s*(?:lille\s+|korte\s+)?(?:test|testen|quiz|quizzen)\b|\bquiz\w*|\bselvtest\w*|\btest\s+(?:din|dig|jeres)\b)'
TEST_HOSTS = ('kahoot.it', 'kahoot.com', 'quizlet.com', 'socrative.com', 'socrative.net', 'wordwall.net', 'learningapps.org', 'quizizz.com')
FORM_HOSTS = ('forms.office.com', 'forms.microsoft.com')


def is_test_link(title, url, context=''):
    """Recognise whole test words in the label/local context and known quiz hosts."""
    try:
        host = (urlparse(str(url or '')).hostname or '').lower()
    except ValueError:
        host = ''
    label = str(title or '') + '\n' + str(context or '')
    # The link's own text may name the test; the words around it count only when they ask the student to take one
    # ("prøv denne lille test:"), since "læs kapitel 5 til testen" points at reading, not at a quiz.
    named = (bool(re.search(TEST_WORDS, str(title or ''), re.I)) or bool(re.search(CONTEXT_WORDS, str(context or ''), re.I))) \
        and not re.search(STATISTICS, label, re.I)
    if any(host == domain or host.endswith('.' + domain) for domain in TEST_HOSTS):
        return True
    if host in FORM_HOSTS:
        return named or bool(re.search(TEST_WORDS, str(url or ''), re.I))
    return named


def test_link_context(anchor):
    """Only inline neighbours up to another link or a line/block boundary."""
    parts = [anchor.get_text(' ', strip=True)]
    boundaries = {'a', 'br', 'p', 'li', 'div', 'article', 'tr', 'td', 'h1', 'h2', 'h3'}
    for siblings in (anchor.previous_siblings, anchor.next_siblings):
        for sibling in siblings:
            if getattr(sibling, 'name', None) in boundaries:
                break
            text = sibling.get_text(' ', strip=True) if hasattr(sibling, 'get_text') else str(sibling)
            if '\n' in text:
                break
            parts.append(text[:250])
    return ' '.join(parts)


def is_test_material(link):
    return bool(link.get('test')) or is_test_link(link.get('title'), link.get('url'), link.get('context', ''))


def mark_test_link(link):
    """Discard stale source data/errors before any network or cached-material read."""
    if not (getattr(link, 'test', False) or is_test_link(link.title, link.url)):
        return False
    link.test = True
    for name in ('text', 'error', 'notice', 'source_file', 'source_pages', 'source_chapter', 'content_digest', 'book_view'):
        setattr(link, name, '')
    link.images = []
    link.embedded_references = []
    return True


def without_test_links(item):
    """Exclude tests, including legacy failed reads, from answer/task selection."""
    tests = [link for link in item.get('links', []) if is_test_material(link)]
    if not tests:
        return item
    result = dict(item, links=[link for link in item.get('links', []) if not is_test_material(link)])
    for key in ('_task_scope_sources', '_resolved_task_sources'):
        if key in item:
            result[key] = [source for source in item[key] if not is_test_material(source) and not any(source.get('url') == link.get('url') for link in tests if link.get('url'))]
    for key in ('note', 'homework_text', 'other_text'):
        # Only the test's own line is removed; nearby chapter/task lines stay intact.
        result[key] = '\n'.join(line for line in str(item.get(key) or '').splitlines()
                                if not any((link.get('title') and link['title'] in line) or (link.get('url') and link['url'] in line) for link in tests))
    return result
