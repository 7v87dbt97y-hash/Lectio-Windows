"""What a module's gap means to the student: try again, material is missing, or only the student can do it."""
import re

RETRY = dict(kind='retry', label='Prøv igen', hint='Der skete en fejl. Prøv at lave modulet igen.')
MATERIAL = dict(kind='material', label='Mangler materiale', hint='Appen mangler noget for at gøre svaret færdigt. Læg det ind, eller spørg læreren.')
STUDENT = dict(kind='student', label='Kræver dig', hint='Det sker i timen eller kræver dit eget login, så appen kan ikke gøre det for dig.')

# In Danish and in the language subjects, whose gaps were written in Spanish or English.
_STUDENT_WORK = re.compile(
    r'(?i)\b(?:i timen|i klassen|på klassen|klassens|lokalet|medbring\w*|gruppens|gruppefordeling\w*|login|log ind|unilogin'
    r'|al grupo|el profesor|la profesora|aula|iniciar sesi[oó]n|in class|log in)\b|gruppearbejde')


def shortage(item):
    """The kind of gap in a module, or None while it works and when nothing is missing."""
    status = item.get('status')
    if status in ('queued', 'preparing', 'running', 'skipped', 'deleted'):
        return None
    if item.get('error') and status in ('missing', 'error'):
        return dict(RETRY)
    receipts = item.get('task_receipts', [])
    gaps = [*item.get('missing', []), *(gap for receipt in receipts if receipt.get('complete') is False for gap in receipt.get('missing', []))]
    if not gaps and status != 'missing':
        return None
    titles = [receipt['task'].get('title', '') for receipt in receipts if receipt.get('complete') is False]
    return dict(STUDENT if _STUDENT_WORK.search('\n'.join(map(str, [*gaps, *titles]))) else MATERIAL)
