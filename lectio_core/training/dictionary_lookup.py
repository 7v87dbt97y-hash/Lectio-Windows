"""Ordbogen.com beside a training conversation in a language subject: a single word the student writes in the
translator is looked up in the dictionary, signed in with the student's own login, and the dictionary's own entry is
shown as it is: headword, pronunciation, word class, gender, inflections, every meaning with its translations,
examples and set phrases, and the conjugation table of a Spanish verb (also of a Spanish verb that translates a Danish
word). No model takes part.

The login is the student's: the app types nothing. The student signs in once in the app's login window (Træning →
Oversæt → "Log ind på Ordbogen.com"), and the login is kept with the other site logins
(lectio_core/materials/material_login.py). The lookup itself is one call to the site's own search, the same call its
page makes. Without a login, or with a login that has no access to the dictionary, nothing is looked up anonymously:
the student is asked to sign in. Read-only."""
from collections import OrderedDict
import base64
import http.client
import http.cookiejar
import json
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.request

from lectio_core.materials.material_login import save_cookies, saved_cookies

SITE = 'ordbogen.com'
HOST = 'www.ordbogen.com'
NAME = 'Ordbogen.com'
LOGIN_URL = 'https://www.ordbogen.com/da/login'
SEARCH_URL = 'https://www.ordbogen.com/da/api/web/v1/search/classic'
# The dictionaries of each subject, best first: each its own name and its two search methods (from the language to
# Danish, and from Danish to the language). A login without access to the first is tried with the next.
DICTIONARIES = {
    'Spansk': (dict(title='Dansk/Spansk', methods=('ordbogen-esda', 'ordbogen-daes')),
               dict(title='Dansk/Spansk (Gyldendals Røde)', methods=('gyldendal-red-esda', 'gyldendal-red-daes'))),
}
LANGUAGE_CODES = {'Spansk': 'es'}
# The answers that mean the student is not signed in, or that the login has no access to this dictionary.
SIGNED_OUT = {'ip_free_searches_used'}
NO_ACCESS = {'license_not_available', 'user_no_licenses_available', 'network_no_licenses_available'}
MESSAGES = {
    'concurrent_license_not_available': 'Skolens adgang til Ordbogen.com bruges af for mange lige nu. Prøv igen om lidt.',
    'search_too_fast': 'Ordbogen.com bad om en lille pause. Prøv igen om et øjeblik.',
    'user_licenses_expired': 'Din adgang til Ordbogen.com er udløbet. Log ind igen, eller tjek adgangen hos skolen.',
}
MAX_WORD = 40
# The whole article is shown; these only keep an odd answer from flooding the panel.
MAX_ENTRIES = 12
MAX_MEANINGS = 40
MAX_TRANSLATIONS = 40
MAX_EXAMPLES = 12
MAX_TRANSLATION_EXAMPLES = 4
MAX_PHRASES = 40
MAX_SUGGESTIONS = 8
TIMEOUT = 12
CACHE_SIZE = 200
CACHE_SECONDS = 3600
USER_AGENT = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15'

# A word: letters, with a hyphen or an apostrophe inside it (fx "e-mail", "o'clock"), and an article or "at" before
# it, which is left out of the lookup ("la casa" is looked up as casa, "at spise" as spise).
_WORD = re.compile(r"^[^\W\d_]+(?:[-'’][^\W\d_]+)*$")
_LEADING = {'el', 'la', 'los', 'las', 'un', 'una', 'unos', 'unas', 'lo', 'at', 'en', 'et'}
_EDGE = '¿¡?!.,;:"“”«»()[]\'’'


def single_word(text):
    """The word to look up when the student wrote one word (with an article or "at" before it), else ''."""
    text = unicodedata.normalize('NFC', str(text or '')).strip()
    if not text or len(text) > MAX_WORD + 8 or '\n' in text:
        return ''
    words = [word.strip(_EDGE) for word in text.split()]
    words = [word for word in words if word]
    if len(words) == 2 and words[0].casefold() in _LEADING:
        words = words[1:]
    if len(words) != 1 or len(words[0]) > MAX_WORD or not _WORD.match(words[0]):
        return ''
    return words[0]


def signed_in_page(html):
    """Whether an Ordbogen.com page is shown signed in: the page says so itself (window.lemue.isAuthenticated)."""
    return bool(re.search(r'"isAuthenticated"\s*:\s*true', str(html or '')))


def site_url(url):
    """Whether an address is on Ordbogen.com."""
    match = re.match(r'(?i)^https://([^/?#:@]+)(?:[/?#]|$)', str(url or ''))
    host = (match.group(1) if match else '').casefold()
    return host == SITE or host.endswith('.' + SITE)


def site_cookies(cookies):
    """The kept cookies that belong to Ordbogen.com."""
    kept = []
    for cookie in cookies or []:
        domain = str(cookie.get('domain') or '').lstrip('.').casefold()
        if domain == SITE or domain.endswith('.' + SITE):
            kept.append(cookie)
    return kept


def _text(value, limit=200):
    text = re.sub(r'<[^>]*>', '', str(value or ''))
    return ' '.join(text.split())[:limit]


def _gender(metadata):
    genders = [_text(gender, 20) for gender in (metadata or {}).get('genders') or [] if _text(gender, 20)]
    return ', '.join(dict.fromkeys(genders))


def _pair(source_language, foreign, in_source, in_target):
    """A sentence pair as {foreign, danish}: in_source is in the language looked up from, in_target in the other."""
    if source_language == foreign:
        return dict(foreign=_text(in_source, 300), danish=_text(in_target, 300))
    return dict(foreign=_text(in_target, 300), danish=_text(in_source, 300))


# The conjugation table of a Spanish verb, as Ordbogen.com shows it: each block with its tenses in the site's own order.
# A tense is found by its key, never by its place: the answer lists them in another order. The tenses are named in
# Danish, as everywhere in Træning (spanish_tenses, 10.12.2026): "Førnutid", not the site's "Perfektum".
SCHEME_BLOCKS = (
    ('indicative', 'Indikativ', (('present', 'Nutid', ''), ('imperfect', 'Uafsluttet datid', ''),
                                 ('simple_past', 'Afsluttet datid', ''), ('future', 'Fremtid', ''),
                                 ('conditional', 'Fortids fremtid', ''))),
    ('common_compound_tenses', 'Indikativ, sammensatte tider', (
        ('present_perfect', 'Førnutid', ''), ('past_perfect', 'Førdatid', ''),
        ('future_perfect', 'Førfremtid', ''), ('conditional_perfect', 'Fortids førfremtid', ''))),
    ('subjunctive', 'Konjunktiv', (('present', 'Nutid', ''), ('imperfect', 'Datid', ''), ('future', 'Fremtid', ''))),
    ('perfect_tenses', 'Konjunktiv, sammensatte tider', (
        ('present_perfect', 'Førnutid', ''), ('past_perfect', 'Førdatid', ''), ('future_perfect', 'Førfremtid', ''))),
    ('imperative', 'Imperativ', (('affirmative', 'Bekræftende', ''), ('negative', 'Benægtende', ''))),
)
SCHEME_PERSONS = (('yo', ('first_person_singular',)), ('tú', ('second_person_singular',)),
                  ('él/ella/Ud', ('third_person_he_singular', 'third_person_she_singular', 'third_person_it_singular')),
                  ('nosotros', ('first_person_plural',)), ('vosotros', ('second_person_plural',)),
                  ('ellos/ellas/Uds', ('third_person_plural',)))
IMPERATIVE_PERSONS = (('tú', ('second_person_singular',)), ('Ud', ('third_person_singular',)), ('nosotros', ('first_person_plural',)),
                      ('vosotros', ('second_person_plural',)), ('Uds', ('third_person_plural',)))
SCHEME_FORMS = (('infinitive', 'Infinitiv'), ('gerundium', 'Gerundium'), ('participle', 'Participium'))


def _variants(rows):
    """The forms of one cell, each once: the verb itself apart from what stands before and after it ("me" como, "¡no te"
    comas "!"), as the site marks the verb."""
    found = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict) or not _text(row.get('inflexion'), 60):
            continue
        before, after = _text(row.get('prefix'), 40), _text(row.get('suffix'), 20)
        if before and before[-1].isalpha():
            before += ' '
        if after and after[0].isalpha():
            after = ' ' + after
        variant = dict(before=before, form=_text(row.get('inflexion'), 60), after=after)
        if variant not in found:
            found.append(variant)
    return found[:6]


def verb_scheme(scheme):
    """The conjugation table of a Spanish verb from the answer's inflectionScheme, or None (no table, or not a verb)."""
    raw = (scheme or {}).get('rawJson') if isinstance(scheme, dict) else None
    try:
        verb = (json.loads(raw) if isinstance(raw, str) else raw or {}).get('verb')
    except (ValueError, AttributeError):
        return None
    if not isinstance(verb, dict):
        return None
    forms = []
    for key, label in SCHEME_FORMS:
        variants = _variants((verb.get(key) or {}).get('present') if isinstance(verb.get(key), dict) else None)
        if variants:
            forms.append(dict(label=label, variants=variants))
    blocks = []
    for key, title, tenses in SCHEME_BLOCKS:
        block = verb.get(key) if isinstance(verb.get(key), dict) else {}
        shown = [(tense, name, note) for tense, name, note in tenses if isinstance(block.get(tense), dict)]
        persons = IMPERATIVE_PERSONS if key == 'imperative' else SCHEME_PERSONS
        rows = []
        for person, keys in persons:
            cells = []
            for tense, _, _ in shown:
                variants = []
                for name in keys:
                    for variant in _variants(block[tense].get(name)):
                        if variant not in variants:
                            variants.append(variant)
                cells.append(variants)
            if any(cells):
                rows.append(dict(person=person, cells=cells))
        if shown and rows:
            blocks.append(dict(title=title, tenses=[dict(name=name, note=note) for _, name, note in shown], rows=rows))
    return dict(forms=forms, blocks=blocks) if blocks else None


# The pronunciations lie openly on the site's file server; only a file name is passed on, and the address is made again
# here, so nothing but these files can be fetched (dictionary_sound).
SOUND_BASE = 'https://cdn.ordbogen.com/v1/AUTH_77735f024cff44e3ae86d6c8e09f554f/public/dictsys-pronunciations/'
_SOUND_NAME = re.compile(r'[lt]_[0-9a-f]{32}\.(?:wav|mp3)')
MAX_SOUND = 1_500_000


def sound_name(url):
    """The file name of a pronunciation on Ordbogen.com's file server, or ''."""
    url = str(url or '')
    if not url.startswith(SOUND_BASE):
        return ''
    name = url[len(SOUND_BASE):]
    return name if _SOUND_NAME.fullmatch(name) else ''


def _inflections(value):
    """The inflected forms the article lists ("casas"; "tiene, tenía, tuvo, tenido"), alternatives with a slash."""
    forms = []
    for group in (value or {}).get('long') or [] if isinstance(value, dict) else []:
        words = [_text(word, 60) for word in group if isinstance(word, str) and _text(word, 60)] if isinstance(group, list) else []
        if words:
            forms.append(' / '.join(dict.fromkeys(words)))
    return ', '.join(dict.fromkeys(forms))[:300]


def _labels(metadata):
    """Usage, variety and subject labels of an article or a translation (fx a region or a style), as plain words."""
    found = []
    for key in ('usages', 'varieties', 'categories'):
        for label in (metadata or {}).get(key) or [] if isinstance(metadata, dict) else []:
            if isinstance(label, dict):
                label = next((label.get(name) for name in ('danish', 'title', 'name', 'label') if isinstance(label.get(name), str)), '')
            if _text(label, 40):
                found.append(_text(label, 40))
    return list(dict.fromkeys(found))[:8]


def _entry(item, foreign, title):
    """One article of the dictionary as the page shows it, or None."""
    if not isinstance(item, dict) or not isinstance(item.get('article'), dict):
        return None
    article = item['article']
    source, target = str(item.get('sourceLanguage') or ''), str(item.get('targetLanguage') or '')
    headword = _text(article.get('headWord'), 80)
    if not headword or foreign not in (source, target) or 'da' not in (source, target):
        return None
    wordclass = article.get('wordclass') if isinstance(article.get('wordclass'), dict) else {}
    meanings, phrases = [], []
    for meaning in article.get('meanings') or []:
        if not isinstance(meaning, dict):
            continue
        translations, examples = [], []
        for translation in meaning.get('translations') or []:
            if not isinstance(translation, dict) or not _text(translation.get('translation')):
                continue
            # A translation's example is written in the language looked up to; its translation in the other. It stays
            # with its own translation, as the site shows it under the word ("casa f." → La casa es roja / Huset er
            # rødt; 5.12.2026); the meaning keeps them all as well, for an answer drawn the old way.
            own = [_pair(source, foreign, example.get('translation'), example.get('example'))
                   for example in translation.get('examples') or []
                   if isinstance(example, dict) and _text(example.get('example')) and _text(example.get('translation'))]
            translations.append(dict(text=_text(translation.get('translation'), 120),
                                     explanation=_text(translation.get('explanation'), 120),
                                     gender=_gender(translation.get('metadata')), labels=_labels(translation.get('metadata')),
                                     comment=_text(translation.get('grammaticalComment'), 200),
                                     inflections=_inflections(translation.get('inflections')),
                                     sound=sound_name(translation.get('pronunciationFileUrl')),
                                     examples=own[:MAX_TRANSLATION_EXAMPLES],
                                     # A Spanish verb that translates a Danish word has its own table.
                                     scheme=verb_scheme(translation.get('inflectionScheme')) if target == foreign else None))
            examples.extend(own)
        for combination in meaning.get('combinations') or []:
            if isinstance(combination, dict) and _text(combination.get('combination')) and _text(combination.get('translation')):
                phrases.append(_pair(source, foreign, combination.get('combination'), combination.get('translation')))
        if translations:
            meanings.append(dict(definition=_text(meaning.get('definition'), 200),
                                 translations=translations[:MAX_TRANSLATIONS], examples=examples[:MAX_EXAMPLES]))
    if not meanings:
        return None
    metadata = article.get('metadata') if isinstance(article.get('metadata'), dict) else {}
    spellings = [_text(word, 60) for word in article.get('alternativeSpellings') or [] if isinstance(word, str) and _text(word, 60)]
    # Konteksteksempler: sentences in which the word stands, as the site lists them under the article.
    context = [_text(example.get('example'), 300) for example in article.get('contextExamples') or [] if isinstance(example, dict)]
    return dict(headword=headword, wordclass=_text(wordclass.get('danish'), 40),
                gender=_gender(metadata), labels=_labels(metadata), context=[text for text in context if text][:MAX_EXAMPLES],
                inflections=_inflections(article.get('inflections')), spellings=spellings[:6],
                comment=_text(article.get('grammaticalComment'), 300), abbreviation=_text(article.get('abbreviationFor'), 120),
                sound=sound_name(article.get('pronunciationFileUrl')),
                scheme=verb_scheme(article.get('inflectionScheme')) if source == foreign else None,
                direction='to_danish' if target == 'da' else 'to_language',
                dictionary=title, meanings=meanings[:MAX_MEANINGS], phrases=phrases[:MAX_PHRASES])


def read_result(data, word, foreign, title=NAME):
    """The dictionary's answer for a word as the translator shows it.

    status: found (entries), none (not in the dictionary; suggestions are words it does have), login (not signed in),
    access (the login has no access to this dictionary) or error (message)."""
    if not isinstance(data, dict):
        return dict(status='error', word=word, message='Ordbogen.com svarede ikke som ventet. Prøv igen.')
    kind = data.get('type')
    # An answer without a kind (the site's "{}" with 205 when its session has to be made again) says nothing about the word.
    if not kind:
        return dict(status='error', word=word, message='Ordbogen.com svarede ikke som ventet. Prøv igen.')
    if kind == 'error':
        message = str(data.get('message') or '')
        if message in SIGNED_OUT:
            return dict(status='login', word=word)
        if message in NO_ACCESS:
            return dict(status='access', word=word)
        return dict(status='error', word=word, message=MESSAGES.get(message, 'Ordbogen.com kunne ikke slå ordet op. Prøv igen.'))
    # An answer for someone who is not signed in counts its free lookups; the student's own login is used, or none.
    if data.get('freeSearchesLeft') is not None:
        return dict(status='login', word=word)
    entries = []
    for group in data.get('articles') or []:
        for item in (group or {}).get('data') or [] if isinstance(group, dict) else []:
            entry = _entry((item or {}).get('json') if isinstance(item, dict) else None, foreign, title)
            if entry:
                entries.append(entry)
    if entries:
        return dict(status='found', word=word, dictionary=title, entries=entries[:MAX_ENTRIES])
    suggestions = [_text(query, MAX_WORD) for query in data.get('queries') or [] if isinstance(query, str) and _text(query, MAX_WORD)]
    suggestions = [query for query in dict.fromkeys(suggestions) if query.casefold() != word.casefold()]
    return dict(status='none', word=word, dictionary=title, suggestions=suggestions[:MAX_SUGGESTIONS])


def _jar(cookies):
    jar = http.cookiejar.CookieJar()
    for cookie in cookies:
        domain = str(cookie.get('domain') or '')
        expires = cookie.get('expires', -1)
        lasting = isinstance(expires, (int, float)) and not isinstance(expires, bool) and expires > 0
        jar.set_cookie(http.cookiejar.Cookie(
            0, str(cookie['name']), str(cookie['value']), None, False, domain, True, domain.startswith('.'),
            str(cookie.get('path') or '/'), True, bool(cookie.get('secure')), int(expires) if lasting else None,
            not lasting, None, None, {'HttpOnly': None} if cookie.get('httpOnly') else {}))
    return jar


def _rows(jar):
    rows = []
    for cookie in jar:
        rows.append(dict(name=cookie.name, value=cookie.value or '', domain=cookie.domain, path=cookie.path or '/',
                         expires=float(cookie.expires) if cookie.expires else -1,
                         httpOnly=cookie.has_nonstandard_attr('HttpOnly'), secure=bool(cookie.secure)))
    return rows


def _search(cookies, word, methods, opener=None):
    """One search on the site with these cookies: (the HTTP status, the answer, the cookies as they are afterwards)."""
    jar = _jar(cookies)
    body = json.dumps(dict(query=word, metadata=[], searchMethodIds=list(methods), resultMethodIds=list(methods))).encode()
    request = urllib.request.Request(SEARCH_URL, data=body, method='POST', headers={
        'User-Agent': USER_AGENT, 'Content-Type': 'application/json', 'Accept': 'application/json',
        'Origin': 'https://' + HOST, 'Referer': 'https://' + HOST + '/da/'})
    open_url = opener or urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar)).open
    if opener:
        jar.add_cookie_header(request)
    with open_url(request, timeout=TIMEOUT) as response:
        if opener:
            jar.extract_cookies(response, request)
        raw = response.read(4_000_000).decode('utf-8', errors='replace')
        status = getattr(response, 'status', 200)
    return status, json.loads(raw) if raw.strip() else {}, _rows(jar)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch_sound(name, opener=None):
    """A pronunciation from Ordbogen.com's file server as a data address the page can play, or ''. Only a file name is
    taken; no cookies go along, and no redirect is followed."""
    if not _SOUND_NAME.fullmatch(str(name or '')):
        return ''
    request = urllib.request.Request(SOUND_BASE + name, headers={'User-Agent': USER_AGENT, 'Accept': 'audio/*'})
    open_url = opener or urllib.request.build_opener(_NoRedirect).open
    with open_url(request, timeout=TIMEOUT) as response:
        if getattr(response, 'status', 200) != 200:
            return ''
        data = response.read(MAX_SOUND + 1)
    if not data or len(data) > MAX_SOUND:
        return ''
    # The kind follows the file itself: a translation's ".mp3" on the site is a WAV file (RIFF) (seen 5.12.2026).
    kind = 'audio/wav' if data[:4] == b'RIFF' or (name.endswith('.wav') and data[:3] != b'ID3') else 'audio/mpeg'
    return 'data:%s;base64,%s' % (kind, base64.b64encode(data).decode('ascii'))


class DictionaryLookup:
    """Single words looked up in Ordbogen.com with the student's kept login (Træning → Oversæt)."""

    def __init__(self, cookie_file, opener=None, clock=time.time, sound_opener=None):
        self.cookie_file = cookie_file
        self.opener = opener
        self.sound_opener = sound_opener
        self.sounds = OrderedDict()  # the pronunciations fetched, by file name
        self.sound_lock = threading.Lock()
        self.clock = clock
        self.lock = threading.Lock()  # one lookup at a time: the site refuses searches that come too fast
        self.cache = OrderedDict()

    @staticmethod
    def subjects():
        return list(DICTIONARIES)

    def lookup(self, body):
        """{subject, text}: the dictionary's entry for a single word, or status skip when it is not one (or the subject
        has no dictionary); the translator then translates as before."""
        subject = str((body or {}).get('subject') or '')
        word = single_word((body or {}).get('text'))
        if subject not in DICTIONARIES or not word:
            return dict(status='skip')
        key = (subject, word.casefold())
        with self.lock:
            now = self.clock()
            cached = self.cache.get(key)
            if cached and now - cached[0] < CACHE_SECONDS:
                self.cache.move_to_end(key)
                return dict(cached[1], login_url=LOGIN_URL)
            result = self._lookup(subject, word, now)
            if result['status'] in ('found', 'none'):
                self.cache[key] = (now, result)
                while len(self.cache) > CACHE_SIZE:
                    self.cache.popitem(last=False)
        return dict(result, login_url=LOGIN_URL)

    def sound(self, body):
        """{sound}: a pronunciation the page shows a button for, as a data address ({data}), kept for the next press."""
        name = str((body or {}).get('sound') or '')
        if not _SOUND_NAME.fullmatch(name):
            raise ValueError('Ukendt udtale.')
        with self.sound_lock:
            if name in self.sounds:
                self.sounds.move_to_end(name)
                return dict(data=self.sounds[name])
        try:
            data = fetch_sound(name, self.sound_opener)
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError, ValueError) as exc:
            print('Udtalen fra Ordbogen.com kunne ikke hentes:', type(exc).__name__, flush=True)
            data = ''
        if not data:
            raise ValueError('Udtalen kunne ikke hentes. Prøv igen.')
        with self.sound_lock:
            self.sounds[name] = data
            while len(self.sounds) > 40:
                self.sounds.popitem(last=False)
        return dict(data=data)

    def _lookup(self, subject, word, now):
        cookies = site_cookies(saved_cookies(self.cookie_file, now))
        if not cookies:
            return dict(status='login', word=word)
        foreign = LANGUAGE_CODES[subject]
        result = None
        for dictionary in DICTIONARIES[subject]:
            # 205: the site has made a new session and asks for the search again (its page reloads). Asked once more
            # with that session; when the login is gone (sso_token ends after 30 days) it stays 205: sign in again.
            for _ in range(2):
                try:
                    status, data, after = _search(cookies, word, dictionary['methods'], self.opener)
                except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError, ValueError) as exc:
                    print('Ordbogen.com kunne ikke nås:', type(exc).__name__, flush=True)
                    return dict(status='error', word=word, message='Kunne ikke nå Ordbogen.com. Tjek nettet, og prøv igen.')
                self._keep(cookies, after, now)
                cookies = site_cookies(after) or cookies
                if status != 205:
                    break
            else:
                return dict(status='login', word=word)
            result = read_result(data, word, foreign, NAME if dictionary is DICTIONARIES[subject][0] else NAME + ' · ' + dictionary['title'])
            if result['status'] != 'access':
                return result
        return result

    def _keep(self, before, after, now):
        """The site renews its session cookies with each answer; the renewed ones are kept for the next lookup."""
        old = {(row['name'], row['domain'], row['path']): row['value'] for row in before}
        changed = [row for row in site_cookies(after) if old.get((row['name'], row['domain'], row['path'])) != row['value']]
        if changed:
            try:
                save_cookies(self.cookie_file, changed, now)
            except OSError as exc:
                print('Login til Ordbogen.com kunne ikke gemmes:', type(exc).__name__, flush=True)
