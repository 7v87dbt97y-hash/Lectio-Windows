"""A text the teacher handed out in an earlier lesson of the same team, when this lesson's answer misses it."""
import copy
import re

MAX_MATERIALS = 3
RARE_IN_AT_MOST = 3
_STOP = {'opgave', 'opgaver', 'opgaven', 'teksten', 'tekst', 'modul', 'module', 'mangler', 'bogen', 'kilder', 'kilderne', 'side', 'sider',
         'falta', 'faltan', 'texto', 'the', 'and', 'der', 'det', 'den', 'til', 'for', 'med', 'ikke', 'som', 'kan', 'from', 'are', 'los', 'las',
         'del', 'que', 'para', 'por', 'una', 'este', 'esta', 'task', 'exercise', 'ejercicio', 'ejercicios', 'solo', 'materialet', 'materialerne'}


_RECORDING = re.compile(r'(?i)\b(?:video\w*|udsendelse\w*|optagelse\w*|episode\w*|filmen|dokumentar\w*|youtube|vimeo|mitcfu|lydklip\w*|podcast\w*)\b[^\n]{0,200}?'
                        r'\b(?:ikke\s+(?:\w+\s+)?(?:læst|set|hørt|afspillet|åbnet)|kunne\s+ikke\s+(?:\w+\s+)?(?:læses|ses|høres|afspilles|åbnes))\b|'
                        r'\b(?:ikke\s+(?:læst|set|hørt)|kunne\s+ikke\s+(?:læses|ses|høres|afspilles|åbnes))\b[^\n]{0,200}?\b(?:video\w*|udsendelse\w*|optagelse\w*|episode\w*|filmen|dokumentar\w*|youtube|vimeo|mitcfu|lydklip\w*|podcast\w*)\b')


def _words(text):
    return {word for word in re.findall(r'[^\W\d_]{3,}', str(text).casefold()) if word not in _STOP}


def team_of(title):
    match = re.search(r' - ([^•]+?)\s*•', str(title))
    return ' '.join(match[1].split()) if match else ''


def earlier_materials(payload, gaps, items):
    """Materials from the team's earlier lessons that the gaps point to, newest first. Each is added only once."""
    team, date = team_of(payload.get('title')), str(payload.get('module_date') or '')
    if not team or not date:
        return []
    # A recording that could not be read ("De første 10 minutter af udsendelsen … er ikke læst") is no text from an earlier
    # lesson: its words matched unrelated files there, and the lesson was answered again and again with them.
    gaps = [gap for gap in gaps if not _RECORDING.search(str(gap))]
    if not gaps:
        return []
    wanted = _words(' '.join(map(str, gaps)))
    held = {link.get('url') for link in payload.get('links', [])}
    candidates = []
    seen = set()
    for item in items:
        earlier = item.get('payload') or {}
        when = str(earlier.get('module_date') or '')
        if item.get('deleted') or item.get('archived') or team_of(earlier.get('title')) != team or not when or when >= date:
            continue
        for link in earlier.get('links', []):
            url = link.get('url')
            if not url or url in held or url in seen or link.get('error') or link.get('generated_book_source') or not str(link.get('text', '')).strip():
                continue
            seen.add(url)
            candidates.append((when, earlier.get('title', ''), link))
    long_words = {word for word in wanted if len(word) >= 10}
    found_in = {word: [c for c in candidates if word in _words(c[2].get('title', '') + ' ' + str(c[2].get('text', ''))[:4000])] for word in long_words}
    rare = {word for word, hits in found_in.items() if 0 < len(hits) <= RARE_IN_AT_MOST}
    fitting = []
    for when, title, link in candidates:
        named = _words(link.get('title', ''))
        if len(wanted & named) >= 2 or any(link is hit[2] for word in rare for hit in found_in[word]):
            fitting.append((when, title, link))
    fitting.sort(key=lambda c: c[0], reverse=True)
    result = []
    for when, title, link in fitting[:MAX_MATERIALS]:
        copied = copy.deepcopy(link)
        copied.pop('origin_materials', None)
        copied['notice'] = (str(copied.get('notice') or '') + ' Fra et tidligere modul: ' + str(title)).strip()
        copied['earlier_module_material'] = True
        result.append(copied)
    return result
