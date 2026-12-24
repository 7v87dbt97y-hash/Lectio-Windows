"""The words already explained, kept for good (24.12.2026, asked for: the words are there before the mouse is on them).

A word's meaning is kept by the sentence it stands in (training-words.json in the account's own folder), so the same sentence
never asks the AI twice, also after a restart. ReadyExercises (ready_exercises.py) has the words of the exercises that wait
explained beforehand, and then the common words of the subject's own material. A word met in a new sentence shows what it is
and what it means on its own at once, from here, while its meaning in that sentence is made.
"""
import json
import re
import unicodedata
from collections import Counter

from lectio_core.foundation.storage import atomic_json, load_json

FILE = 'training-words.json'
MAX_LINES = 6000
MAX_ALONE = 20000
_WORD = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*")
_BLANK = re.compile(r'_{2,}')
# Words that are Danish and nothing in the languages taught ("han" is Spanish too: han hecho): a line with one of them is not a sentence to explain.
_DANISH = set('jeg du hun er og det at på til af som ikke et vi skal kan der hvad hvor hvordan hvilken hvilket vælg skriv udfyld sæt oversæt sætning sætningen ord ordet ordene den rigtige i hvert hullet hullerne med din dit find bøj passer'.split())
_SPANISH = set('el la los las un una que en es por con para se lo su al del como más pero está son hay muy también porque cuando donde sin sobre mi tu yo no ya nos les me te este esta'.split())


def line_key(line):
    """A sentence as the page and the exercise write it, whatever its marks; a word bank in whatever order it is shown."""
    text = re.sub(r'\*+', '', unicodedata.normalize('NFC', str(line or '')))
    text = ' '.join(_BLANK.sub('___', re.sub(r'^\s*(?:[-•]|\d+[.)])\s+', '', text)).split())
    return ' / '.join(sorted(text.split(' / '))) if ' / ' in text else text


def words_of(line):
    return list(dict.fromkeys(_WORD.findall(_BLANK.sub(' ', unicodedata.normalize('NFC', str(line or ''))))))


def danish(line):
    return any(word.lower() in _DANISH for word in words_of(line))


def lines_of(item):
    """The lines of an exercise the student can point at, as the page has them (trainingTaskLines): the Danish ones left out."""
    exercise = item.get('exercise') if isinstance(item.get('exercise'), dict) else {}
    kind, left, right = exercise.get('kind'), [str(line) for line in exercise.get('left') or []], [str(line) for line in exercise.get('right') or []]
    lines = []
    for line in str(item.get('content') or '').split('\n'):
        for part in re.split(r'(?<=[.!?…])\s+', re.sub(r'\*+', '', line)):
            # "Vælg den rigtige form: Mi hermana ___ profesora." is its Spanish sentence only, as on the page.
            if danish(part) and ':' in part:
                part = part.rsplit(':', 1)[1]
            if len(words_of(part)) > 1:
                lines.append(part.strip())
    if kind == 'fill':
        lines += left + ([' / '.join(right)] if right else [])
    elif kind == 'order':
        lines += [' / '.join(left)]
    else:
        lines += left + right + [str(option) for option in item.get('options') or []]
    return [line for line in dict.fromkeys(line_key(line) for line in lines) if words_of(line) and not danish(line)]


def common_words(texts, least=3):
    """The Spanish words of some texts, the most used first: read from whole Spanish sentences only."""
    count = Counter()
    for text in texts:
        for line in re.split(r'(?<=[.!?:])\s+|\n+', str(text or '')):
            words = [word.lower() for word in words_of(line)]
            known = sum(word in _SPANISH for word in words)
            if len(words) >= 4 and known >= 2 and known * 6 >= len(words) and not any(word in _DANISH for word in words):
                count.update(word for word in words if len(word) > 1)
    return [word for word, times in count.most_common() if times >= least]


def valid(value):
    return isinstance(value, dict) and all(isinstance(value.get(name), dict) and all(isinstance(row, dict) for row in value[name].values()) for name in ('lines', 'alone'))


class WordStore:
    """Not locked: every call is made with the translator's lock held."""
    def __init__(self, directory):
        self.path = directory / FILE
        self.data = load_json(self.path, dict(lines={}, alone={}), validator=valid)

    @staticmethod
    def _place(subject, line):
        return subject + '|' + line_key(line)

    def find(self, subject, line, words):
        """{word: its explanation in that line} for the words that have one."""
        kept = self.data['lines'].get(self._place(subject, line)) or {}
        return {word: dict(kept[word.casefold()]) for word in words if word.casefold() in kept}

    def alone(self, subject, words):
        """{word: base, meanings, form} for words met before in any sentence."""
        kept = self.data['alone'].get(subject) or {}
        return {word: dict(kept[word.casefold()]) for word in words if word.casefold() in kept}

    def missing(self, subject, line):
        kept = self.data['lines'].get(self._place(subject, line)) or {}
        return [word for word in words_of(line) if word.casefold() not in kept]

    def keep(self, subject, line, found):
        """found: explanations of words in line, as clean_explanations gives them."""
        lines, alone = self.data['lines'], self.data['alone'].setdefault(subject, {})
        place = self._place(subject, line)
        row = lines.pop(place, {})
        for item in found:
            key = item['word'].casefold()
            row[key] = {name: item[name] for name in ('base', 'translation', 'meanings', 'note', 'form') if item.get(name)}
            if item.get('meanings') or item.get('base'):
                alone[key] = {name: item[name] for name in ('base', 'meanings', 'form') if item.get(name)}
        lines[place] = row
        while len(lines) > MAX_LINES:
            lines.pop(next(iter(lines)))
        while len(alone) > MAX_ALONE:
            alone.pop(next(iter(alone)))

    def save(self):
        try:
            atomic_json(self.path, self.data, validator=valid)
        except (OSError, ValueError) as exc:
            print('Træning: ordene kunne ikke gemmes: ' + str(exc)[:160], flush=True)


def material_texts(directory, limit=4000):
    """The text of the subject material the app has read already (TrainingSources)."""
    for path in sorted((directory / 'TrainingSources').glob('*.json'))[:limit]:
        try:
            text = json.loads(path.read_text(encoding='utf-8')).get('text')
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(text, str):
            yield text
