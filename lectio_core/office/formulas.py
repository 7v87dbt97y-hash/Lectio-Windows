"""Checks shared by generated workbooks and edits in an open Excel workbook."""
import re

FETCHING=('WEBSERVICE','HYPERLINK','RTD','CALL','EXEC','REGISTER','DDE','IMAGE')


def validate_formula(value,*,live=False):
    """A formula the file agent writes, refused when it can reach outside the workbook. A denylist: the functions are
    refused also as bare names (MAP(A1:A3,IMAGE) calls IMAGE without "IMAGE("), and an address is looked for also in
    text joined from pieces ("ht"&"tp://"). In a workbook open in Excel (live), INDIRECT can read another open
    workbook, so it is refused there too."""
    if not isinstance(value,str) or not value.startswith('=') or len(value)>2000:
        raise ValueError('Excel-formlen skal begynde med = og være højst 2.000 tegn.')
    texts=re.findall(r'"((?:[^"]|"")*)"',value)
    code=re.sub(r'"(?:[^"]|"")*"','""',value)
    names=FETCHING+(('INDIRECT',) if live else ())
    if re.search(r'\||(?:https?|file):|\[[^\]]+\][^!]*!',value,re.I) or re.search(r'(?:https?|file|ftp|smb|afp)\s*:',''.join(texts),re.I) \
            or re.search(r'(?<![\w.$])(?:_xlfn\.)?(?:'+'|'.join(names)+r')\b(?!\s*!)',code,re.I):
        raise ValueError('Formlen indeholder en ekstern forbindelse, som filagenten ikke må oprette.')
    return value


# Virksomhedsøkonomi follows the iBog's own workbooks: the publisher's Excel files
# only use plain arithmetic with cell references (=B7*C7, =D21/$D$30*100) and SUM.
# Lookup, logic and counting chains (INDEKS/SAMMENLIGN, HVIS, TÆL ...) are not
# the book's method, so a VØ answer may only use these short, familiar functions.
VO_FORMULA_FUNCTIONS=frozenset({'SUM','AVERAGE','MIN','MAX','ROUND','ABS','SQRT','POWER','RANK','RANK.EQ',
    'NPV','IRR','PMT','PV','FV','RATE','NPER'})
VO_FORMULA_MAX_LENGTH=80
VO_FORMULA_METHOD=('Brug bogens fremgangsmåde: almindelig regning med cellehenvisninger (fx =B7*C7, =D21+C22, '
    '=D21/$D$30*100) og SUM til totaler. En sorteret tabel henviser direkte til den rigtige række (fx =A7 og =D7), '
    'og A-, B- og C-klasser skrives som tekst ud fra klassegrænserne.')


def vo_formula_problem(formula):
    """Why a VØ formula does not follow the book's simple method, or ''."""
    text=re.sub(r'"(?:[^"]|"")*"|\'(?:[^\']|\'\')*\'','""',str(formula or ''))
    # Excel writes newer functions as _xlfn.NAME: without the "_" a forbidden _xlfn.XLOOKUP was never seen.
    used=[name.upper() for name in re.findall(r'(?<![\w.$])(_?[A-Za-z][A-Za-z0-9.]*)\s*\(',text)]
    foreign=sorted(set(name.removeprefix('_XLFN.') for name in used)-VO_FORMULA_FUNCTIONS)
    if foreign:return 'Formlen '+str(formula)+' bruger '+', '.join(foreign)+', som bogen ikke bruger. '+VO_FORMULA_METHOD
    if len(str(formula))>VO_FORMULA_MAX_LENGTH:return 'Formlen '+str(formula)[:60]+'… er for lang. '+VO_FORMULA_METHOD
    return ''
