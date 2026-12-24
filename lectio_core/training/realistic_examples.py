"""The app's fixed rule for sentences the AI makes up itself in Træning: exercises, choices and examples.

8 Dec 2026, asked for: "Me parece que el perro está en el jardín" ("Jeg synes, at hunden er ude i haven") was a strange
example. Nobody gives an opinion about where the dog is, and the Danish turned the guess into an opinion. Every
made-up sentence should now be something a real person could say in a real situation, with each expression used for
what it is used for.

9 Dec 2026, asked for: "Vælg den rigtige form: Hoy mi søster y yo ___ la película nueva en el cine." had a Danish word
in the Spanish sentence. The rule now says that a sentence is in one language, and mixed_gap_sentence finds the ones
that slip through, so the exercise is left out (training_quick.queue_items).
"""
import re

REALISTIC_RULE = '''REALISTISKE SÆTNINGER (fast regel for alle sætninger, du selv finder på: øvelser, svarmuligheder og eksempler):
Hver sætning skal være noget, et rigtigt menneske kunne sige eller skrive i en rigtig situation, som en HHX-elev
kender: skole, arbejde, fritid, familie og venner, rejser, indkøb, mad, sport, nyheder, sociale medier eller fagets eget
stof. Tænk på, hvem der siger sætningen, til hvem og hvorfor, før du skriver den. Reglen gælder det, du selv skriver,
aldrig elevens egen tekst: den retter du efter fagets regler, som den står.
- Brug hvert udtryk til det, det bruges til, og lad indholdet passe til det. En mening gælder noget, man kan mene noget
  om: en film, en plan, en pris, en idé. Et gæt eller et indtryk gælder noget, man ikke ved med sikkerhed, og der er en
  grund til at gætte. Et spørgsmål er noget, man faktisk ville spørge om, og en følelse har en grund.
- Indholdet skal hænge sammen. Sæt ikke tilfældige ord sammen bare for at vise en regel (hunden spiser bogen, katten er i
  køleskabet), og skriv ikke tomme lærebogssætninger (bordet er brunt, manden er høj), medmindre situationen gør dem
  naturlige.
- Skift mellem personer, steder og emner. Brug ikke de samme hunde, katte, haver og borde igen og igen.
- Ét sprog i hver sætning. En sætning på fagets fremmedsprog er på det sprog fra første til sidste ord: sæt aldrig et
  dansk ord ind i den, heller ikke når du mangler ordet (find ordet, eller vælg en anden sætning), og bland aldrig to
  sprog i samme sætning. Instruksen, forklaringen og en oversættelse i parentes er på dansk og står uden for sætningen.
  Læs hver sætning igennem ord for ord, før du giver den.
- En oversættelse har samme mening og tone som originalen på naturligt dansk.
- Hold sætningen kort og på elevens niveau, så reglen, øvelsen øver, stadig står tydeligt.'''


# The letters æ, ø and å stand in no word of Spanish, English, German or French, so a word with one of them in a
# sentence with a gap in those subjects is a Danish word that has slipped in ("Hoy mi søster y yo ___ …").
FOREIGN_SUBJECTS = frozenset({'Spansk', 'Engelsk', 'Tysk', 'Fransk'})
_GAP = re.compile(r'_{2,}')
_DANISH_WORD = re.compile(r'[^\W\d_]*[æøåÆØÅ][^\W\d_]*')
# What stands before the sentence itself: the Danish instruction up to its colon, and a Danish translation in brackets.
_LEAD = re.compile(r'^.*?:\s+(?=\S)')
_BRACKETS = re.compile(r'\([^()]*\)')

_PART = re.compile(r'(?<=[.!?…:])\s+')
_WORDS = re.compile(r'[^\W\d_]+')
# Words of Danish that are none in the other languages, and words of theirs that are none in Danish.
_DANISH_SIGNS = frozenset('og det så skal kun må på ved af til med jeg ikke hvor hvad hvordan hvilken hvilket som om fra bruges passer rigtige vælg bøj indsæt skriv udfyld verbet verberne ordet hvert hver gang min din sin sætningen nutid datid førnutid'.split())
_FOREIGN_SIGNS = frozenset('el la los las mi yo es una que y con está the my and is ich und ist mein die das le les je'.split())


def _danish_part(part):
    """Whether a sentence beside the one with the gap is Danish throughout: the instruction, or what it is about."""
    words = [word.lower() for word in _WORDS.findall(part)]
    return sum(word in _DANISH_SIGNS or bool(_DANISH_WORD.fullmatch(word)) for word in words) >= 2 and not any(word in _FOREIGN_SIGNS for word in words)


def mixed_gap_sentence(text, subject):
    """The Danish word in a sentence with a gap of an exercise in a foreign language, '' when there is none. Only the
    lines with ___ are read, each from after the instruction (its colon, or its Danish sentences) and without what stands in brackets: the
    instruction, the hint and a translation are Danish and stay so. In other subjects nothing is looked for."""
    subject = str(subject or '').strip()
    if subject not in FOREIGN_SUBJECTS:
        return ''
    for line in str(text or '').splitlines():
        if not _GAP.search(line):
            continue
        sentence = _BRACKETS.sub(' ', line)
        lead = _LEAD.match(sentence)
        if lead and _GAP.search(sentence[lead.end():]):
            sentence = sentence[lead.end():]
        # The instruction may stand on the same line with full stops only (24.12.2026: "Find det ord, der passer, og bøj
        # det. Las profesoras ___ …" was left out for its own "bøj").
        sentence = ' '.join(part for part in _PART.split(sentence) if _GAP.search(part) or not _danish_part(part))
        for found in _DANISH_WORD.finditer(sentence):
            word = found.group(0)
            # A name keeps its letters in every language (Søren, Århus, Mærsk): a word with a capital that does not
            # begin the sentence. Not in Tysk, where every noun has one.
            if word[0].isupper() and sentence[:found.start()].strip() and subject != 'Tysk':
                continue
            return word
    return ''
