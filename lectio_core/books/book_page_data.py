"""What a Systime or Plenum book page holds beyond what its screen shows.

The page is drawn from its own data (/api/?id=N). That data lists every picture in an image slider,
even those not shown yet, and names the exercises that live in the publisher's quiz service.

The quiz data also holds the answer key. Only the wording is read, field by field, so the key never
reaches the AI: it has to solve the exercise itself.
"""
import asyncio
import html
import re
from urllib.parse import parse_qs, urljoin, urlsplit

QUIZ_HOST = 'api.iquiz.dk'
MAX_QUIZZES = 12
GAP = '[text input here]'

_FETCH = """async url=>{const r=await fetch(url,{credentials:'include'});if(!r.ok)throw new Error('HTTP '+r.status);return r.json()}"""
# Unfolds the closed panels and presses "Start quiz" in each, once. Answer buttons are never touched.
_START_QUIZZES = """()=>{const pressed=window.__lectioPressed=window.__lectioPressed||new WeakSet();
 document.querySelectorAll('button.v-expansion-panel-title[aria-expanded="false"]').forEach(b=>{if(!pressed.has(b)){pressed.add(b);b.click()}});
 document.querySelectorAll('button').forEach(b=>{if(!pressed.has(b)&&/^\\s*(?:start|forts\u00e6t|genoptag)\\s+quiz\\s*$/i.test(b.innerText||'')){pressed.add(b);b.click()}})}"""
_LINK = re.compile(r'<a\b[^>]*\bhref="([^"]+)"[^>]*>(.*?)</a>', re.I | re.S)
# "Find eksempler i teksten om Nicolás": the exercise is done on another page of the book.
_WATCHED = re.compile(r'(?i)\b(?:video\w*|v[ií]deo\w*|film\w*|klip\w*|youtube|watch|dokumentar\w*|udsendelse\w*|trailer\w*|tv-indslag\w*|indslag\w*)\b')
_TEXT_LINK = re.compile(r'(?i)\b(?:tekst\w*|text\w*|texto\w*)\b')


def plain(value):
    text = re.sub(r'(?i)<br\s*/?>|</p>|</li>', '\n', str(value or ''))
    # "Erstat de markerede ord": the marking is part of the exercise.
    text = re.sub(r'(?i)</?(?:b|strong|u)\b[^>]*>', '**', text)
    text = html.unescape(html.unescape(re.sub(r'<[^>]+>', '', text))).replace(GAP, '____')
    return '\n'.join(' '.join(line.split()) for line in text.splitlines() if line.strip())


def section_elements(data, fragment=''):
    """The page's blocks, or only the block a link's #c628 points to, with what is folded inside it."""
    rows = ((data or {}).get('content') or {}).get('colPos0') or []
    if not fragment:
        return rows
    match = re.fullmatch(r'c(\d+)', fragment)
    if not match:
        return []
    for index, row in enumerate(rows):
        if row.get('id') != int(match[1]):
            continue
        if row.get('type') != 'extended_cms_group_open':
            return [row]
        depth = 0
        for end, other in enumerate(rows[index:], index):
            depth += {'extended_cms_group_open': 1, 'extended_cms_group_close': -1}.get(other.get('type'), 0)
            if depth == 0:
                return rows[index:end + 1]
        return rows[index:]
    return []


def _numbered(value):
    """The gallery's rows and columns are numbered objects, or an empty list."""
    if isinstance(value, dict):
        return [value[key] for key in sorted(value, key=lambda key: int(key) if str(key).isdigit() else 0)]
    return value if isinstance(value, list) else []


def _larger(column, properties):
    """The book's own larger copy of a drawn figure (what a press on it opens, up to 1600 pixels; the page itself shows
    650): {large, width}, width being the figure's size on the page. Nothing for a photo or when it is hardly larger."""
    big = column.get('highslide') if isinstance(column.get('highslide'), dict) else {}
    size = lambda values: (values.get('dimensions') or {}).get('width') if isinstance(values.get('dimensions'), dict) else None
    width, wide = size(properties), size(big.get('properties') or {})
    if not big.get('publicUrl') or not isinstance(width, (int, float)) or not isinstance(wide, (int, float)) or wide < width * 1.2:
        return {}
    return {} if re.match(r'(?i)foto\b', plain(properties.get('credits') or '').strip()) else dict(large=big['publicUrl'], width=int(width))


def section_images(rows):
    """Every picture in the blocks, also the ones an image slider has not shown yet."""
    result = []
    for row in rows:
        gallery = (row.get('content') or {}).get('gallery') or {}
        for line in _numbered(gallery.get('rows')):
            for column in _numbered((line or {}).get('columns')):
                properties = (column or {}).get('properties') or {}
                url = (column or {}).get('publicUrl') or ''
                if url and properties.get('type', 'image') == 'image':
                    result.append(dict(url=url, alt=properties.get('alternative') or '', caption=str(properties.get('title') or '')[:160],
                                       **_larger(column, properties)))
    return result


def section_quizzes(rows):
    """(heading, quiz number) of each exercise. "Øvelse 2" keeps its heading on the folded group around it."""
    result = []
    groups = []  # nested folded groups: closing the inner one gives the outer its heading back
    for row in rows:
        content = row.get('content') or {}
        if row.get('type') == 'extended_cms_group_open':
            groups.append(plain(content.get('header')))
        elif row.get('type') == 'extended_cms_group_close':
            if groups:groups.pop()
        number = (content.get('template') or {}).get('quizNumber') if isinstance(content.get('template'), dict) else ''
        if number and re.fullmatch(r'[\w-]+', str(number)):
            group = next((name for name in reversed(groups) if name), '')
            result.append((plain(content.get('header')) or group or 'Øvelse', str(number)))
    return result


def section_text_links(rows, base):
    """Links in the blocks to a text elsewhere in the same book, which the exercise is done on, and to public videos."""
    result = []
    host = urlsplit(base).hostname
    for row in rows:
        for href, label in _LINK.findall(str((row.get('content') or {}).get('bodytext') or '')):
            url = urljoin(base, html.unescape(href))
            label = plain(label)
            if urlsplit(url).hostname == host and 'id=' in url and 'eID=' not in url and _TEXT_LINK.search(label):
                result.append(dict(url=url, title=label, slide=0))
        result.extend(video_links((row.get('content') or {}).get('bodytext')))
        result.extend(programme_links((row.get('content') or {}).get('bodytext')))
    return list({link['url']: link for link in result}.values())


def video_links(markup):
    """The public videos a page's text links to ("Toyota production in Japan" → YouTube), by their link text.

    Only a clip the app can read counts: every other outside link (a login page, a company's website) stays a link
    in the page and never becomes material of its own.
    """
    from lectio_core.media.video_recovery import public_media_key
    result = {}
    markup = str(markup or '')
    for match in _LINK.finditer(markup):
        url = html.unescape(match[1]).strip()
        key = public_media_key(url)
        if not key or key.startswith('drlyd-') or key in result:
            continue
        # The page presents it as a clip to watch ("Se fx følgende videoer", "…, YouTube"): a name or a word in a
        # theory text that merely links to YouTube is not material.
        end = markup.find('</p>', match.end())
        around = plain(markup[max(0, match.start() - 900):end if end != -1 and end - match.end() < 400 else match.end()])
        if _WATCHED.search(around):
            result[key] = dict(url=url, title=plain(match[2])[:160] or 'Video', slide=0)
    return list(result.values())


_EPISODE = re.compile(r'(?i)\b(?:episode|afsnit)\s+(\d{1,3})\b(?!\s*(?:,|og|eller|til|[-–])\s*\d)')
_SITE_LABEL = re.compile(r'(?i)(?:her|link(?:et)?|log ?ind|login|unilogin|(?:på |via )?mit ?cfu(?:\.dk)?|https?://\S+)')


def programme_links(markup):
    """The TV programmes a page's text sends the student to on MitCFU ("Secrets Of The Superfactories, BBC, 2020. … episode 1
    … Serien findes på MitCFU og tilgås med Unilogin").

    The book links to a login page, not to the programme, so the programme is known by the link's own words and the
    episode named after it (mitcfu_films.search_address). A link that only says "MitCFU" names no programme. Several
    episodes, or a later season, are left without an episode or out: which one is meant is never guessed.
    """
    from lectio_core.media.mitcfu_films import film_key, search_address
    found = {}
    for block in _PARAGRAPH.finditer(str(markup or '')):
        links = list(_LINK.finditer(block[2]))
        for index, match in enumerate(links):
            url = html.unescape(match[1]).strip()
            if not re.match(r'(?i)https?://[^?#]*\bmitcfu\b', url):
                continue
            label = ' '.join(plain(match[2]).split()).strip(' .,:»«"')
            after = plain(block[2][match.end():links[index + 1].start() if index + 1 < len(links) else None])
            said = label + ' ' + after
            if film_key(url):
                found[url] = dict(url=url, title=label[:160] or 'Udsendelse på MitCFU', slide=0)
                continue
            season = re.search(r'(?i)\b(?:sæson|season)\s+(\d+)', said)
            title = re.sub(r'(?i)[\s,:(–-]*\b(?:episode|afsnit)\s+\d+\)?$', '', label)
            if len(title) < 3 or _SITE_LABEL.fullmatch(title) or season and int(season[1]) > 1:
                continue
            episodes = {int(number) for number in _EPISODE.findall(said)}
            episode = episodes.pop() if len(episodes) == 1 else 0
            address = search_address(title[:160], episode)
            found[address] = dict(url=address, title=title[:160] + (f' (afsnit {episode})' if episode else ''), slide=0,
                                  context=' '.join(said.split())[:400])
    return list(found.values())


_VIEW_VIDEO = re.compile(r'<a\b[^>]*\bclass="ibog-video"[^>]*\bhref="([^"]+)"[^>]*>(.*?)</a>', re.I | re.S)
_GENERIC_VIDEO = re.compile(r'(?i)^(?:video(?: på youtube)?|youtube|embed)$')


def view_video_links(markup, title=''):
    """The videos a book page plays in its own player (Opgave 23.4: "Nedenfor kan du se en reklame …").

    The saved view holds each player as a video card with the clip's YouTube address, cut to the block the link
    points to, so a video in a neighbouring exercise is not this one's. The card's name is the player's own title;
    a player without one is named by the credit under it ("Kilde: Toyota Australia på Youtube").
    """
    from lectio_core.media.video_recovery import public_media_key
    markup = str(markup or '')
    found = {}
    for match in _VIEW_VIDEO.finditer(markup):
        url = html.unescape(match[1]).strip()
        key = public_media_key(url)
        if not key or key in found:
            continue
        name = plain(match[2])
        if not name or _GENERIC_VIDEO.fullmatch(name):
            after = plain(markup[match.end():match.end() + 600]).split('\n')
            credit = next((line for line in after if line.strip()), '')
            credit = re.sub(r'(?i)^\s*(?:kilde|source|fuente)\s*:\s*', '', credit) if re.match(r'(?i)^\s*(?:kilde|source|fuente)\s*:', credit) else ''
            name = 'Video: ' + credit[:140] if credit else ''
        found[key] = dict(url='https://www.youtube.com/watch?v=' + key if re.fullmatch(r'[\w-]{11}', key) else url, title=name, slide=0)
    videos = list(found.values())
    for number, video in enumerate(videos, 1):
        if not video['title']:
            video['title'] = ('Video' + (f' {number}' if len(videos) > 1 else '') + (' i ' + title if title else ''))[:160]
    return videos


# The exercise names what it links to as something to read: "Artikel: Lyden af dit brand".
_ARTICLE = re.compile(r'(?i)\b(?:(?:avis|nyheds|fag|baggrunds|web)?artik\w*|articles?|artículos?|kronik\w*|blogindlæg\w*|indlæg(?:get)?|reportage\w*|læserbrev\w*|pressemeddelelse\w*)\b')
_CREDIT = re.compile(r'(?i)^\s*(?:kilde\w*|source|fuente|foto|photo|billede|illustration)\s*:')
_PARAGRAPH = re.compile(r'(?is)<(p|li)\b[^>]*>(.*?)</\1>')
MAX_ARTICLES = 4


def view_article_links(markup):
    """The articles a book exercise sends the student out to read (Opgave 23.6: "Artikel: Lyden af dit brand",
    "Læs artiklen, før du svarer på spørgsmålene").

    The saved view holds the exercise's own paragraphs with their links. Only a link to a page outside the books,
    in a paragraph that calls it an article, counts: a company's website, a login page, a source credit or a name
    that merely links somewhere stays a link in the page. So does a site's own front page ("artikler eller på cvr.dk",
    "Google Scholar"): it is a place to search, not an article. A video is found by view_video_links.
    """
    from lectio_core.books.book_hosts import is_book_url
    from lectio_core.media.video_recovery import public_media_key
    found = {}
    for block in _PARAGRAPH.finditer(str(markup or '')):
        said = ' '.join(plain(block[2]).split())
        if not _ARTICLE.search(said) or _CREDIT.match(said):
            continue
        for href, label in _LINK.findall(block[2]):
            url = html.unescape(href).strip()
            label = ' '.join(plain(label).split())
            if (len(found) >= MAX_ARTICLES or url in found or not re.match(r'(?i)https://[^/\s]+\.[a-z]{2,}(?:[/?#]|$)', url) or not label
                    or re.fullmatch(r'(?i)https://[^/?#]+/?', url)
                    or is_book_url(url) or public_media_key(url)):
                continue
            found[url] = dict(url=url, title=label[:200], slide=0, context=said[:400])
    return list(found.values())


def quiz_text(title, quiz):
    """The exercise's wording as reading text. Whitelisted fields only: never isCorrect or correctText."""
    lines = ['Interaktiv øvelse i bogen: ' + title]
    if plain(quiz.get('quizDescription')):
        lines.append(plain(quiz['quizDescription']))
    for question in quiz.get('questions') or []:
        head = plain(question.get('introText')) or plain(question.get('displayName')) or plain(question.get('description'))
        answers = [plain(answer.get('answerText')) for answer in question.get('answers') or [] if isinstance(answer, dict)]
        answers = [answer for answer in answers if answer]
        columns = [plain(column.get('txt')) for column in question.get('answerBins') or [] if isinstance(column, dict)]
        if plain(question.get('freeText')):
            head = (head + '\n' + plain(question['freeText'])).strip()
        if columns:
            lines.append(head + '\nSvarmuligheder for hver linje: ' + ' / '.join(columns) + '\n' + '\n'.join('- ' + answer for answer in answers))
        elif any(answer.get('inputText') for answer in question.get('answers') or [] if isinstance(answer, dict)):
            lines.append(head + '\nUdfyld de tomme pladser (____):\n' + '\n'.join(answers))
        elif answers and all(len(answer) <= 40 for answer in answers) and len(answers) <= 8 and head and '\n' not in head and len(head) <= 60:
            lines.append(head + ': ' + ' / '.join(answers))
        else:
            lines.append(head + ('\n' + '\n'.join('- ' + answer for answer in answers) if answers else ''))
    return '\n\n'.join(line for line in lines if line.strip())


async def _get(page, url):
    return await asyncio.wait_for(page.evaluate(_FETCH, url), timeout=12)


async def section_data(page, fragment=''):
    """The pictures, exercises and text links in the block's data. Empty when the page has no such data."""
    empty = dict(images=[], quizzes=[], links=[], boxes=None)
    ident = parse_qs(urlsplit(page.url).query).get('id', [''])[0]
    if not ident.isdigit():
        return empty
    try:
        data = await _get(page, '/api/?id=' + ident)
        rows = section_elements(data, fragment)
    except Exception:
        return empty
    # The book's definitions and facts in their boxes, kept with the page; None when they could not be read.
    from lectio_core.books.book_boxes import page_boxes, page_rows
    try:
        boxes = page_boxes(rows) if page_rows(data) is not None else None
    except Exception:
        boxes = None
    return dict(boxes=boxes, images=section_images(rows), quizzes=section_quizzes(rows)[:MAX_QUIZZES], links=section_text_links(rows, page.url))


async def quiz_payloads(page, quizzes, seconds=14):
    """{quiz number: the service's own data, with the answer key}. Does what the student does to see an exercise: unfolds
    it and starts it.

    The service needs a key only the book's own page holds, so the page asks and its answer is read
    as it arrives. Starting an exercise only fetches it. Nothing is filled in, and nothing is sent.
    """
    if not quizzes:
        return {}
    found = {}

    async def store(response):
        try:
            value = await response.json()
            if isinstance(value, dict) and value.get('quizId'):
                found[str(value['quizId'])] = value  # the exercises are known by text numbers
        except Exception:
            pass

    pending = []

    def heard(response):
        if response.status == 200 and urlsplit(response.url).hostname == QUIZ_HOST and '/student/' in response.url:
            pending.append(asyncio.ensure_future(store(response)))

    page.on('response', heard)
    try:
        wanted = {number for _, number in quizzes}
        for _ in range(max(1, seconds // 2)):
            await page.evaluate(_START_QUIZZES)
            await page.wait_for_timeout(2000)
            if wanted <= set(found):
                break
        if pending:
            await asyncio.wait(pending, timeout=3)
    except Exception:
        pass
    finally:
        page.remove_listener('response', heard)
        for task in pending:
            if not task.done():task.cancel()
    return found


async def read_quizzes(page, quizzes, seconds=14):
    """(texts, titles not read): the exercises' wording for the AI, without the key."""
    found = await quiz_payloads(page, quizzes, seconds)
    return ([quiz_text(title, found[number]) for title, number in quizzes if number in found],
            [title for title, number in quizzes if number not in found])
