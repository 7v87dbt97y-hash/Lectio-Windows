"""Tasks on one lesson that share a title, but come from different pages, get a title each.

An iBog page can link three sources with the same words ("Se teksten"), each with its own work questions. The title
and origin file are a task's identity everywhere: receipts, saved setups and answers, folders and the card the student
presses. Three tasks with one identity would share all of that, so each gets its own address in its title:
"Se teksten (link id=497)". The address never changes for the page, so the title is stable. The page's own title
("Jarlen af Cromer om Ægypten 1908") is only shown (display_title): a missing saved page then changes no identity.

A task whose title is already unique on the lesson is returned untouched, so nothing it has saved goes stale. So is
the lesson's own task (the teacher's questions, a file on Lectio) when a linked page shares its title: only the page
gets its address.
"""
import json
import re
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

from lectio_core.tasks.material_references import link_label
from lectio_core.tasks.processed_tasks import is_task, plain, task_key

MAX_TITLE_BYTES = 100   # a folder name keeps 110 bytes: the address at the end must not be cut off


def _safe(label):
    # The mark is one word without spaces or brackets, so it is read back exactly (LINK_MARK).
    return re.sub(r'[\s()]', lambda m: '%{:02X}'.format(ord(m[0])), label)


def _short_label(url):
    """The part of an address that names the page: "id=497" for …/?id=497, else "/kap3" (the last path part), else
    the host. It always holds one of = / # ? . so a teacher's own "(link her)" is never read as a mark."""
    parts = urlsplit(url)
    tail = '#' + parts.fragment if parts.fragment else ''
    if parts.query:return (parts.query if re.search(r'[=/#?.]', parts.query) else '?' + parts.query) + tail
    segment = parts.path.rstrip('/').rsplit('/', 1)[-1]
    return ('/' + segment if segment else parts.hostname or '') + tail


def _full_label(url):
    parts = urlsplit(url)
    return ((parts.hostname or '') + parts.path + ('?' + parts.query if parts.query else '') + ('#' + parts.fragment if parts.fragment else '')).rstrip('/')


def _labels(urls):
    """One label per address. Each keeps its short label unless another address in the group has the same one."""
    labels = [[_safe(option) for option in (_short_label(url), _full_label(url), url) if option] for url in urls]
    chosen = [options[0] if options else '' for options in labels]
    for level in (1, 2):
        counts = {}
        for label in chosen:counts[plain(label)] = counts.get(plain(label), 0) + 1
        for index, label in enumerate(chosen):
            if counts[plain(label)] > 1 and len(labels[index]) > level:chosen[index] = labels[index][level]
    counts = {}
    for label in chosen:counts[plain(label)] = counts.get(plain(label), 0) + 1
    # Addresses that differ only in letter case cannot be told apart in a title (identities ignore case).
    return [label if counts[plain(label)] == 1 and re.search(r'[=/#?.]', label) else '' for label in chosen]


def _marked(title, label):
    base = ' '.join(str(title or 'Opgave').split())
    mark = ' (link ' + label + ')'
    if len((base + mark).encode('utf-8')) > MAX_TITLE_BYTES:
        while base and len((base + '…' + mark).encode('utf-8')) > MAX_TITLE_BYTES:base = base[:-1]
        base = base.rstrip(' .,:;–-') + '…'
    return base + mark


def _linked(url):
    """A page the lesson links to. The lesson's own text and files (no address, or one on Lectio) are not."""
    host = (urlsplit(url).hostname or '').casefold() if url else ''
    return bool(host) and host != 'lectio.dk' and not host.endswith('.lectio.dk')


def _numbered(title):
    return bool(re.match(r'(?i)\s*(?:opgave|case|øvelse|exercise|task|assignment)\s+\d', str(title or '')))


def _siblings(links, groups):
    """Linked pages of the lesson that would take a task's identity if they were a task too, by task_key.

    A page that failed to load this time, or was read as reading, still counts: otherwise the other page would
    lose its address while it is gone, and its finished answer would be made again under the bare title.
    """
    found = {}
    for link in links or ():
        if not isinstance(link, dict):continue
        url = str(link.get('url') or '').strip();label = link_label(str(link.get('title') or '').split(' | ', 1)[0])
        if not _linked(url) or not label.strip():continue
        key = task_key(dict(title=label, source_file=''))
        if key in groups:found.setdefault(key, set()).add(url)
    return found


def distinct_task_titles(sources, page_title=None, links=()):
    """Give tasks that share task_key, but come from different linked pages, a title each.

    The lesson's own task (the teacher's questions or file, which has no address or one on Lectio) keeps its title
    and so all it has saved; the linked pages that share its title get their address. links are the lesson's links:
    one with a task's title counts as its sibling even when it is no task now. page_title(url) may name the page
    itself; it becomes display_title when it tells the task apart.
    Tasks with the same address cannot be told apart and keep their title.
    """
    sources = list(sources)
    groups = {}
    for index, source in enumerate(sources):
        if isinstance(source, dict) and is_task(source):groups.setdefault(task_key(source), []).append(index)
    siblings = _siblings(links, groups)
    taken = set(groups)
    renamed = {}
    for key, members in groups.items():
        urls = [str(sources[index].get('url') or '').strip() for index in members]
        others = sorted(siblings.get(key, set()) - set(urls))
        if len(members) < 2 and not others:continue
        addressed = [index for index, url in zip(members, urls) if _linked(url) and urls.count(url) == 1]
        if not addressed:continue
        # The siblings' addresses take part, so each label stays the same when a sibling later becomes a task.
        labels = _labels([str(sources[index]['url']).strip() for index in addressed] + others)[:len(addressed)]
        for index, label in zip(addressed, labels):
            if not label:continue
            source = sources[index]
            changed = dict(source, title=_marked(source.get('title'), label))
            new_key = task_key(changed)
            if new_key in taken:continue
            taken.add(new_key)
            renamed[index] = changed
    if not renamed:return sources
    # The page's own title is shown when it names this task and no other task on the lesson. Not for a numbered
    # exercise or an anchored part of a page: a page's title there can name the page's first exercise, not this one.
    if page_title is not None:
        shown = {}
        for index, changed in renamed.items():
            original = sources[index];url = str(original.get('url') or '').strip()
            if original.get('display_title') or urlsplit(url).fragment or _numbered(original.get('title')):continue
            try:name = clean_page_title(page_title(url))
            except Exception:name = ''
            if name and not _numbered(name) and plain(name) != plain(original.get('title')):shown[index] = name
        others = {plain(source.get('display_title') or source.get('title')) for index, source in enumerate(sources)
                  if isinstance(source, dict) and is_task(source) and index not in shown}
        others |= {plain(changed['title']) for changed in renamed.values()}
        names = [plain(name) for name in shown.values()]
        for index, name in shown.items():
            if names.count(plain(name)) == 1 and plain(name) not in others:renamed[index]['display_title'] = name
    # Else a task whose own title no other task has ("Opgave 2.9 (H)" beside "Opgave 2.9", which task_key took for
    # one) shows that title: the address stays in its identity, off the card and out of the documents.
    titles = [plain(source.get('display_title') or source.get('title')) for source in sources if isinstance(source, dict) and is_task(source)]
    shown_names = {plain(changed.get('display_title')) for changed in renamed.values() if changed.get('display_title')}
    for index, changed in renamed.items():
        title = ' '.join(str(sources[index].get('title') or '').split())
        if not changed.get('display_title') and title and titles.count(plain(title)) == 1 and plain(title) not in shown_names:
            changed['display_title'] = title
    return [renamed.get(index, source) for index, source in enumerate(sources)]


def distinct_file_titles(sources):
    """The same for the teacher's own files: "Arbejdsspørgsmål.docx" uploaded again with corrections beside the old one.

    With one identity for two texts the saved answer fits one of them at most, and every update would make both again.
    The file uploaded first keeps its title and all it has saved; a later one gets its own number on Lectio.
    """
    files = {}
    for index, source in enumerate(sources):
        number = re.search(r'/res/(\d+)', str(source.get('url') or ''))
        if number and not _linked(source['url']):files.setdefault(task_key(source), {}).setdefault(int(number[1]), index)
    result = list(sources)
    for group in files.values():
        for place, number in enumerate(sorted(group)[1:], 2):
            source = result[group[number]]
            result[group[number]] = dict(source, title=_marked(source['title'], 'res=' + str(number)), display_title=source['title'] + ' (' + str(place) + ')')
    return result


def clean_page_title(value):
    """A page title without its site name ("Jarlen af Cromer om Ægypten 1908 | Verden efter 1914")."""
    text = ' '.join(str(value or '').split(' | ', 1)[0].split())
    return text[:150].strip()


@lru_cache(maxsize=256)
def _saved_view_title(path, url, modified, size):
    try:view = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):return ''
    if not isinstance(view, dict) or view.get('url') != url:return ''
    return str(view.get('title') or '')


def saved_book_page_title(root, url, view_id=''):
    """The heading an iBog page was saved with (iBog/visninger/<id>.json), whatever reading version saved it."""
    url = str(url or '')
    names = [name for name in (str(view_id or ''), sha256(url.encode()).hexdigest()) if re.fullmatch(r'[0-9a-f]{64}', name)]
    for name in dict.fromkeys(names):
        path = Path(root) / (name + '.json')
        try:stat = path.stat()
        except OSError:continue
        title = _saved_view_title(str(path), url, stat.st_mtime_ns, stat.st_size)
        if title:return title
    return ''
