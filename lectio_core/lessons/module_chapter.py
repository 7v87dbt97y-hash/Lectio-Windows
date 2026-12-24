"""The student's own lookup in an empty lesson: "kapitel 21" finds and shows that chapter in the subject's books."""
import copy
import re
import threading
from pathlib import Path

from lectio_core.books.ibog_connection import requested_sections
from lectio_core.foundation.storage import atomic_json, load_json

MAX_QUERY = 120


def clean_query(text):
    return ' '.join(str(text or '').split())[:MAX_QUERY]


def reference_text(query):
    """The query as a book reference, or '' when it is words to search for ("Investering").

    A bare number means a chapter: "21" and "21.3" are chapters to a student looking for one.
    """
    if re.fullmatch(r'\d+(?:\.\d+)*', query):
        return 'Kapitel ' + query
    try:
        return query if requested_sections(query) else ''
    except ValueError:
        return ''


def is_exercise(link):
    return str(link.get('matched_book_reference') or '').startswith('exercise ') or bool(re.match(r'(?i)\s*(?:opgave|case)\b', str(link.get('title') or '')))


def background_sections(finds):
    """Book sections to read for the exercises found: their chapter and its first sections, unless the student chose some."""
    chapters = {match[1] for link in finds if is_exercise(link) and (match := re.search(r'(?<![\d.])(\d+)\.\d', str(link.get('matched_book_reference') or link.get('title') or '')))}
    chosen = {str(link.get('matched_book_reference') or '').split(' ', 1)[-1].split('.')[0] for link in finds if not is_exercise(link)}
    return sorted(chapters - chosen, key=int)


def with_student_finds(payload, finds):
    """The lesson with what the student found: exercises to answer, everything else as reading. Safe to apply twice."""
    if not finds:
        return payload
    known = {link.get('url') for link in payload.get('links', [])}
    fresh = [dict(link, section='homework') for link in finds if link.get('url') not in known]
    wanted = [('Lav ' if is_exercise(link) else 'Læs ') + str(link.get('title') or '').strip() for link in finds]
    if not any(is_exercise(link) for link in finds):
        wanted = []  # Reading alone is no request for an answer.
    text = str(payload.get('homework_text') or '')
    lines = [line for line in wanted if line not in text.splitlines()]
    return dict(payload, links=list(payload.get('links', [])) + fresh, homework_text='\n'.join(filter(None, [text, *lines])),
                has_academic_content=True, sections_known=True,
                _student_finds=list(dict.fromkeys([*payload.get('_student_finds', []), *(link.get('url') for link in finds)])))


SAVED_FIELDS = ('title', 'url', 'book_title', 'book_id', 'matched_book_reference', 'source_kind', 'ibog_discovered_link', 'section')
MAX_PER_MODULE = 40


class ModuleFinds:
    """What the student has found in each lesson; it stays there, also after a restart. The book text is not kept here."""

    def __init__(self, path):
        self.path = Path(path)
        self.lock = threading.RLock()
        self.data = load_json(self.path, {}, validator=lambda value: isinstance(value, dict))

    def all(self):
        with self.lock:
            return copy.deepcopy(self.data)

    def get(self, url):
        with self.lock:
            return copy.deepcopy(self.data.get(url, []))

    def has(self, url, link_url):
        with self.lock:
            return any(link.get('url') == link_url for link in self.data.get(url, []))

    def add(self, url, links):
        with self.lock:
            saved = self.data.setdefault(url, [])
            for link in links:
                known = next((entry for entry in saved if entry.get('url') == link.get('url')), None)
                if known is None:
                    saved.append({key: link[key] for key in SAVED_FIELDS if link.get(key)})
                elif link.get('section'):
                    # The same page found for another heading inside it: it opens at the one searched for last.
                    known['section'] = link['section']
            del saved[:-MAX_PER_MODULE]
            atomic_json(self.path, self.data)
            return copy.deepcopy(saved)

    def forget(self, url):
        """"Opdatér helt": nothing found earlier stays in the lesson. True when there was something."""
        with self.lock:
            if self.data.pop(url, None) is None:
                return False
            atomic_json(self.path, self.data)
            return True

    def remove(self, url, link_url):
        with self.lock:
            saved = [link for link in self.data.get(url, []) if link.get('url') != link_url]
            if saved:
                self.data[url] = saved
            else:
                self.data.pop(url, None)
            atomic_json(self.path, self.data)
            return copy.deepcopy(saved)


EXCERPT_FIELDS = ('group', 'url', 'block', 'page_title', 'book')
MAX_EXCERPTS = 12


class ModuleExcerpts:
    """The book's formulas, models and explanations the student found in each lesson (book_excerpts): for each block
    only its page and id, so it is shown from the saved page as the app reads it then. A new search for the same
    words takes the place of the earlier one."""

    def __init__(self, path):
        self.path = Path(path)
        self.lock = threading.RLock()
        self.data = load_json(self.path, {}, validator=lambda value: isinstance(value, dict))

    def get(self, url):
        with self.lock:
            return copy.deepcopy(self.data.get(url, []))

    def add(self, url, query, items):
        import secrets
        record = dict(id=secrets.token_hex(6), query=clean_query(query),
                      items=[{key: str(item.get(key) or '') for key in EXCERPT_FIELDS} for item in items])
        same = ' '.join(record['query'].casefold().split())
        with self.lock:
            saved = [entry for entry in self.data.get(url, []) if ' '.join(str(entry.get('query') or '').casefold().split()) != same]
            saved.append(record)
            self.data[url] = saved[-MAX_EXCERPTS:]
            atomic_json(self.path, self.data)
            return copy.deepcopy(record)

    def remove(self, url, ident):
        with self.lock:
            saved = [entry for entry in self.data.get(url, []) if entry.get('id') != ident]
            if saved:
                self.data[url] = saved
            else:
                self.data.pop(url, None)
            atomic_json(self.path, self.data)
            return copy.deepcopy(saved)

    def forget(self, url):
        with self.lock:
            if self.data.pop(url, None) is None:
                return False
            atomic_json(self.path, self.data)
            return True
