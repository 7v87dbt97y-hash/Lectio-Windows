"""One structure for every answer, whichever model writes it.

The same instructions go to every model, but they do not read them alike. Measured on the answers the student has
kept (standard style): ChatGPT turned the task's "a." into "A." (44 of 46 labels, Claude 12 of 160), wrote "×" where
the student's calculations use "·" (149 to 0, Claude 72 to 293), and more often left a result standing without the
sentence that says what it means. The rule states that structure outright, the reminder repeats it as the prompt's
last words but the chosen style, and the multiplication sign is made the same afterwards (dot_multiplication)."""
import re

STRUCTURE_RULE = '''SVARETS OPBYGNING (fast regel, ens for alle modeller):
1. Spørgsmålet står præcis, som opgaven skriver det: samme mærke ("a.", "b)", "1.", aldrig ændret til "A." eller "1)"),
samme ordlyd og samme rækkefølge. Mærket og ordlyden står i overskriften uden fed, kursiv eller anførselstegn.
2. Svaret begynder lige under spørgsmålet med selve svaret. Ingen indledning ("For at besvare …"), ingen gentagelse af
spørgsmålet og ingen gentagende opsummering til sidst, medmindre opgaven eller skrivestilen beder om en konklusion.
3. Et spørgsmål, der besvares i ord, skrives som sammenhængende tekst i korte afsnit: den faglige pointe først, derefter
oplysningerne fra opgaven eller kilden, så forklaringen af sammenhængen. Punktform bruges kun, når spørgsmålet beder om
en liste, eller den valgte skrivestil kræver punkter.
4. En beregning står med én regnelinje pr. linje: formlen med ord eller bogstaver, de indsatte tal, nødvendige
mellemregninger og resultatet med enhed. Gangetegnet er "·" og minus "−". Der er intet punktum efter resultatet.
5. Lige efter et resultat står én kort sætning i ord om, hvad tallet betyder i opgaven ("Ved 500 stk. er lager- og
ordreomkostningerne samlet lavest."), medmindre spørgsmålet kun beder om tallet, og sætningen blot ville gentage det.
6. Opgavens egen tekst mellem to spørgsmål ("Det forudsættes nu, at …") bliver stående på sin plads og skrives ikke om.'''

STRUCTURE_REMINDER = ('\n\nHUSK SVARETS OPBYGNING: spørgsmålets mærke og ordlyd præcis som i opgaven ("a." bliver ikke "A."), '
                      'svaret direkte under spørgsmålet, sammenhængende tekst frem for punkter, én regnelinje pr. linje med "·" som '
                      'gangetegn, og én kort sætning om, hvad resultatet betyder.')

# "5.000 × 150", "Q/2 × k × r", "antal indkøb × O": a multiplication sign between two operands of a calculation.
_TIMES = re.compile(r'(?<=[\w)%.,]) ?× ?(?=[\w(√−-])')
_MEASURE = re.compile(r'\d\s*×\s*\d+(?:[.,]\d+)?\s*(?:cm|mm|m|px|pixels?|tommer|")(?![\w])', re.I)


def dot_multiplication(text):
    """"×" written as "·" in the lines of a calculation (a line with "="), never in running text or a measure
    ("10 × 15 cm"), a table row, a link or a code block. The student's calculations use "·" everywhere."""
    lines, fenced = [], False
    for line in str(text or '').split('\n'):
        if line.lstrip().startswith('```'):
            fenced = not fenced
        elif not fenced and '×' in line and '=' in line and not line.lstrip().startswith('|') and '](' not in line and not _MEASURE.search(line):
            line = _TIMES.sub(' · ', line)
        lines.append(line)
    return '\n'.join(lines)
