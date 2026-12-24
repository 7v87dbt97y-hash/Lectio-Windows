"""A teacher's exercise number can differ from the book's: the name beside it tells which exercise is meant."""
import re


def _words(text):
    return re.sub(r"['’`´]", '', str(text)).casefold().split()


def named_under_other_number(number, instructions, titles):
    """True when "opgave 13.4 Montana" means a task on the lesson under another number ("Opgave 13.3: Montana")."""
    # Every mention counts, and the name stands on the number's own line: "kap. 17.3" above
    # "Opgave: 17.3: Danskernes forbrug af sødmælk" names nothing, the second line does.
    names = {_words(match[1])[0] for match in re.finditer(
        r'(?<![\d.])' + re.escape(number) + r'(?![\d.]?\d)[^\S\n]*[:(–—-]?[^\S\n]*([A-ZÆØÅ][\w\'’`´-]{2,})', str(instructions or ''))}
    if not names:
        return False
    for title in titles:
        heading = re.match(r'(?i)^\s*(?:opgave|case)\s+\d+(?:\.\d+)+\s*[:–—-]?\s*(.*)$', str(title or ''))
        if heading and names & {re.sub(r'\W', '', word) for word in _words(heading[1])}:
            return True
    return False
