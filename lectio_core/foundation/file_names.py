"""Danish letters back in file names a download or a zip has mangled.

Lectio and Windows zip files hand out names like "Afs_tnings terminspr_ve efter†r 2026.pdf": æ and ø are replaced by "_",
and å arrives as "†" (its CP437 byte read as Windows-1252). The real word is the only spelling the Mac's Danish
spellchecker accepts, so "Afsætnings terminsprøve efterår 2026" is shown instead. Anything uncertain is left as it was.
"""
import functools
import itertools
import re
import subprocess
import sys
import unicodedata

# The bytes of å, æ and ø in CP437/CP850, shown as Windows-1252. Only replaced between two letters, so quotes stay quotes.
MOJIBAKE = {'†': 'å', '‘': 'æ', '›': 'ø'}
_MOJIBAKE = re.compile(r'(?<=[^\W\d_])[' + ''.join(MOJIBAKE) + r'](?=[^\W\d_])')
# A word with a "_" for a missing letter: letters on both sides, or a letter before it at the end of a word ("p_" for "på").
_WORD = re.compile(r'(?<![^\W_])[^\W\d_]*(?:_[^\W\d_]*)+(?![^\W_])')
LETTERS = 'æøå'
MAX_GAPS = 4

# Asks macOS's own Danish spellchecker, one word per argument; prints the accepted ones, one per line.
_SPELL = '''ObjC.import('AppKit');
function run(words){
 const checker=$.NSSpellChecker.sharedSpellChecker;
 if(!ObjC.deepUnwrap(checker.availableLanguages).includes('da'))return '';
 return words.filter(word=>checker.checkSpellingOfStringStartingAtLanguageWrapInSpellDocumentWithTagWordCount(word,0,'da',false,0,null).location>word.length).join('\\n');
}'''


def _accepted(words):
    """The words the Danish spellchecker knows; none when it cannot be asked."""
    if not words or sys.platform != 'darwin':
        return set()
    try:
        done = subprocess.run(['/usr/bin/osascript', '-l', 'JavaScript', '-e', _SPELL, *words], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return set()
    return set(done.stdout.split('\n')) if done.returncode == 0 else set()


def _candidates(word):
    """Every spelling with æ, ø or å in each gap, in the word's own case."""
    gaps = word.count('_')
    if not gaps or gaps > MAX_GAPS or not word.strip('_'):
        return []
    letters = LETTERS.upper() if word.replace('_', '').isupper() and len(word.replace('_', '')) > 1 else LETTERS
    parts = word.split('_')
    return [''.join(part + fill for part, fill in zip(parts, (*choice, ''))) for choice in itertools.product(letters, repeat=gaps)]


@functools.lru_cache(maxsize=256)
def readable_name(name):
    """The file name with its Danish letters restored where only one spelling is a Danish word."""
    name = unicodedata.normalize('NFC', str(name or ''))
    name = _MOJIBAKE.sub(lambda match: MOJIBAKE[match.group()], name)
    words = {match.group() for match in _WORD.finditer(name)}
    options = {word: _candidates(word) for word in words}
    known = _accepted(sorted({spelling for spellings in options.values() for spelling in spellings}))
    for word, spellings in options.items():
        found = [spelling for spelling in spellings if spelling in known]
        if len(found) == 1:
            name = re.sub(r'(?<![^\W_])' + re.escape(word) + r'(?![^\W_])', found[0], name)
    return name
