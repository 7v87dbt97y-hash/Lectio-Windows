"""Pictures of the websites the AI found, when a task asks about what a website shows.

The AI's own web search reads only the text of a page. A task like "Med udgangspunkt i Bone's' hjemmeside,
både tekst og billeder, ..." then gets an answer without the pictures. The app photographs the top of the
pages the AI actually read, attaches the pictures and asks for the affected answers again.
"""
import re
from urllib.parse import urlparse, urlunparse

from lectio_core.materials.context_images import select_context_images
from lectio_core.media.video_recovery import public_media_key

PAGES = 3      # websites photographed per answer
PIECES = 2     # page-sized pictures from the top of each website

_WEBSITE = r'(?:hjemmeside\w*|web\s?sider?|websites?|webshop\w*|netbutik\w*|sociale\s+medier|instagram\w*|facebook\w*|p[aá]gina\s+web|sitio\s+web)'
_LOOKS = (r'(?:billed\w*|foto\w*|udseende|design\w*|layout|visuel\w*|farve\w*|physical\s+evidence|fysiske?\s+(?:omgivelser|rammer)|'
          r'indretning\w*|images?|pictures?|photos?|visuals?|looks?|im[aá]gen(?:es)?|fotos?)')
_ASKS = re.compile(r'(?is)\b' + _WEBSITE + r'\b[^.!?\n]{0,160}\b' + _LOOKS + r'\b|\b' + _LOOKS + r'\b[^.!?\n]{0,160}\b' + _WEBSITE + r'\b')


def website_pictures_requested(tasks):
    """A task asks about a website's pictures or looks, not only its text."""
    return any(_ASKS.search(str(task.get('text') or '')) for task in tasks)


def _photographable(url):
    parts = urlparse(str(url or ''))
    host = (parts.hostname or '').casefold()
    if parts.scheme != 'https' or not host or parts.username or parts.password:
        return False
    from lectio_core.app.site_icons import public_host
    from lectio_core.lectio.reading_policy import refused
    if not public_host(url) or refused(url, resolve=False):
        return False  # this Mac or the local network in any spelling: the AI's address could come from a manipulated document
    # Lectio and the books are read by the app already; a video is read as a video.
    if host.endswith(('lectio.dk', 'systime.dk', 'ibog.dk')) or public_media_key(url):
        return False
    return True


def _page(url):
    """The page itself: what the AI wrote after '?' or '#' never reaches the app's browser."""
    parts = urlparse(url)
    return urlunparse((parts.scheme, parts.netloc, parts.path or '/', '', '', ''))


def refine_researched_websites(context, result, *, capture, generator, web_allowed=False):
    """Attach pictures of the websites in web_sources and ask again; the result unchanged when nothing was pictured.

    capture(url) returns the paths of the page's pictures, top first. web_sources is the AI's own text: it names pages
    the AI read only when it could read the web in that turn (web_allowed, answer_needs_web). Without web it could
    only be invented, perhaps by a manipulated source, so nothing is photographed.
    """
    tasks = [s for s in context.get('sources', []) if s.get('source_kind') in {'opgave', 'case'}]
    if not web_allowed or context.get('website_refinement') or not website_pictures_requested(tasks):
        return result
    urls = []
    for source in result.get('web_sources', []):
        url = str(source.get('url') or '').strip()
        if _photographable(url) and _page(url) not in urls:
            urls.append(_page(url))
    images = []
    checks = context.setdefault('website_picture_checks', [])
    for url in urls[:PAGES]:
        title = next((str(s.get('title') or '') for s in result['web_sources'] if _page(str(s.get('url') or '').strip()) == url), '') or urlparse(url).hostname
        try:
            paths = capture(url)[:PIECES]
        except Exception as exc:
            checks.append(dict(url=url, error=str(exc)[:300]))
            continue
        checks.append(dict(url=url, pictures=len(paths)))
        for index, path in enumerate(paths, 1):
            images.append(dict(title='Billede af hjemmesiden ' + title + ' (' + str(index) + ')', image_path=str(path), file='',
                               priority=True, visual_source=url))
    if not images:
        return result
    for image in images:
        context['sources'].append({'id': 'K' + str(len(context['sources']) + 1), 'title': image['title'], 'url': image['visual_source'],
                                   'text': '', 'file': '', 'pages': '', 'section': '', 'error': '',
                                   'notice': 'Et billede af hjemmesiden, som den så ud, er vedhæftet til AI og kan læses visuelt.'})
    context['images'] = select_context_images(list(context.get('images', [])) + images)[0]
    context['website_refinement'] = dict(
        instruction='Billeder af de hjemmesider, du fandt, er nu vedhæftet, som siderne så ud. Ret de svar, der handler om '
                    'hjemmesidernes billeder, udseende eller fysiske rammer, ud fra billederne. Beskriv kun det, billederne faktisk viser. '
                    'Hold de samme tildelte opgaver og deres navne. Andre svar bevares. Står der i missing, at billederne ikke kunne ses, '
                    'fjernes det, når billederne nu er vedhæftet.',
        previous_answer=result.get('answer', '')[:40000])
    refined = generator(context)
    if not refined.get('web_sources'):
        refined = dict(refined, web_sources=result.get('web_sources', []))
    return refined
