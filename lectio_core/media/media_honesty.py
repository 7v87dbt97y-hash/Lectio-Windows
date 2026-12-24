"""The app has only heard or seen a recording when its text is among the sources.

"3) Hør sangen "Hala Madrid"" was answered with "He escuchado la canción … Habla de la historia del club":
nothing was heard. A video, song or sound clip counts as read only when a source holds its transcript,
subtitles, lyrics or observations. Otherwise the answer neither claims to have seen or heard it nor retells it.

A read recording is still only its text. "Lyt til sangen igen og udfyld de tomme pladser" was filled with
words from the model's memory of the song, different in every run: a gap is filled only with a word that stands
in the recording's text or in the material, and is otherwise left open for the student.
"""
import re
import unicodedata

from lectio_core.media.video_recovery import public_media_key
from lectio_core.media.video_text_in_material import covered_videos

MEDIA_RULE = '''VIDEO, LYD OG SANGE (fast regel):
Du har kun set eller hørt en optagelse, når dens tekst står blandt kilderne: en kilde med source_kind video uden error, eller en sangtekst, transskription eller et manuskript i materialet. Alt andet har du ikke set eller hørt, heller ikke når du kender værket i forvejen. En kort programbeskrivelse fra en videoside er ikke optagelsens indhold.
Skriv aldrig, at du eller eleven har set, hørt eller lyttet til noget (fx »He visto la entrevista«, »He escuchado la canción«, »Jeg har set videoen«), heller ikke når optagelsen er læst. Skriv heller ikke, at noget er afleveret, delt eller gennemført.
Gengiv ikke en optagelses indhold ud fra dens titel, beskrivelse, link eller din egen viden, når dens tekst ikke står blandt kilderne. Opfind ikke, hvad der bliver sagt eller sunget.
Et spørgsmål, der kun kan besvares ved at se eller høre en optagelse, du ikke har teksten til, besvares ikke. Skriv det én gang i missing: hvilken optagelse der ikke kunne læses, og hvad eleven selv skal se eller høre efter. Skriv det aldrig i selve svaret (ingen »no he podido ver el vídeo«, ingen »svaret afhænger af videoen«). Spørgsmål, der kan besvares ud fra de læste kilder, besvares som normalt.
En maskintransskription gengiver tale nogenlunde, men sang og musik dårligt: ord kan være forkerte eller mangle. Din egen viden om en sangs tekst er ikke en kilde, heller ikke for en kendt sang.
LYTTEØVELSER (udfyld de tomme pladser, markér de ord du hører, hvilket ord mangler): brug kun ord, der står i optagelsens læste tekst på det sted, eller i en sangtekst i materialet. Et hul, hvis ord du ikke kan læse dér, udfyldes ikke: lad det stå som ____ i svaret. Et ord, du ikke kan finde i den læste tekst, markeres hverken som hørt eller ikke hørt: skriv ____ ved det. Gæt aldrig et ord, fordi det passer i sammenhængen eller i den tekst, du mener at kende. Skriv én gang i missing, hvilke øvelser og huller eleven selv skal høre optagelsen for; nævn dér kun de huller og ord, der faktisk står som ____ i svaret.
Eleven har set eller hørt optagelsen, ikke læst en transskription: nævn aldrig transskriptionen, underteksterne eller lydkvaliteten i svaret (ingen »la transcripción no explica«, ingen »en el vídeo no se entiende bien«). Giver optagelsen ikke svaret, så skriv kun, at personen ikke siger det (fx »Sergio no dice por qué«).
Har eleven selv skullet finde klip, videoer, sange eller billeder (fx »¿Qué muestran los videoclips que habéis encontrado?«), kender du dem ikke: beskriv ikke, hvad de viser, og giv intet opdigtet eksempel. Skriv en udfyldningslinje, fx »[skriv, hvad dine klip viser]«.'''

_NOUN = (r'(?:video|vídeo|film|klip|clip|interview|entrevista|sang|canción|cancion|song|himno|podcast|lydfil|lydklip|audio|dokumentar|documental|documentary'
         r'|udsendelse|afsnit|película|pelicula|reklame|trailer|tale|speech|discurso)')
_DANISH_DEFINITE = (r'(?:videoe(?:n|rne)|filme(?:n|ne)|klippe(?:t|ne)|interviewe(?:t|ne)|sange(?:n|ne)|podcaste(?:n|ne)|lydfile(?:n|rne)|lydklippe(?:t|ne)'
                    r'|dokumentare(?:n|rne)|udsendelse(?:n|rne)|afsnitte(?:t|ne)|reklame(?:n|rne)|trailere(?:n|ne)|tale(?:n|rne))\b')
# A first-person report of having watched or listened to the named recording ("la entrevista", "videoen", "the song").
_CLAIM = re.compile(
    r'(?i)\b(?:(?:jeg|vi)\s+har\s+(?:nu\s+)?(?:set|hørt|lyttet\s+til)|(?:he|hemos)\s+(?:visto|escuchado|oído|oido|mirado)'
    r'|(?:i|we)(?:\s+have|\'ve)?\s+(?:watched|listened\s+to|seen|heard)|j\'ai\s+(?:regardé|écouté|vu|entendu))\s+(?:\S+\s+){0,2}?'
    r'(?:(?:el|la|los|las|the|this|that|den|det|de|le|les)\s+' + _NOUN + r'\w*|l\'' + _NOUN + r'\w*|' + _DANISH_DEFINITE + ')')
# The answer telling that a recording could not be seen or heard; that belongs in missing only.
_META = re.compile(
    r'(?i)[^.!?\n]*\b(?:no\s+(?:he|hemos)\s+podido\s+(?:ver|escuchar|oír|oir)|no\s+(?:he|hemos)\s+(?:visto|escuchado)\s+(?:el|la)\s+' + _NOUN +
    r'|(?:could\s+not|couldn\'t|was\s+unable\s+to|have\s+not\s+been\s+able\s+to)\s+(?:watch|listen|hear|see)'
    r'|(?:har|kunne)\s+ikke\s+(?:kunnet\s+)?(?:se|høre|lytte\s+til)\s+' + _DANISH_DEFINITE + r')[^.!?\n]*[.!?]?')
# Pages that hold a recording; their page text is a description, not what is said in it.
_MEDIA_HOST = re.compile(r'(?i)^https?://(?:[\w-]+\.)*(?:youtube\.com|youtu\.be|vimeo\.com|urplay\.se|urplay\.dk|filmcentralen\.dk|soundcloud\.com|open\.spotify\.com|ted\.com)(?:[/:?#]|$)'
                         r'|^https?://(?:www\.)?dr\.dk/(?:drtv|lyd)/')
_LISTEN = re.compile(r'(?i)\b(?:lyt\w*|hør\w*|listen\w*|escucha\w*|oye|écoute\w*)\b')
_NEW_EXERCISE = re.compile(r'(?i)^\W*(?:#{1,6}\s|(?:interaktiv\s+)?(?:øvelse|opgave|exercise|task|ejercicio|actividad)\b|\d+[.)]\s)')
_GAP = re.compile(r'_{2,}')


def _read(source):
    return source.get('source_kind') == 'video' and not source.get('error') and bool(str(source.get('text') or '').strip())


def _media_key(source):
    return public_media_key(str(source.get('url') or '')) or ' '.join(str(source.get('title') or '').casefold().split())


def unread_media(context):
    """Titles of the recordings among the sources that could not be read."""
    sources = context.get('sources', [])
    covered = covered_videos(context)
    read = {_media_key(s) for s in sources if _read(s)}
    titles = []
    for source in sources:
        url = str(source.get('url') or '')
        media = source.get('source_kind') == 'video' or bool(public_media_key(url)) or bool(_MEDIA_HOST.match(url))
        if not media or _read(source) or _media_key(source) in read:
            continue
        if any(video in url + str(source.get('title') or '') for video in covered):
            continue
        titles.append(str(source.get('title') or url or 'Optagelse'))
    return list(dict.fromkeys(titles))


def media_instructions(context):
    """The rule for the model, naming the recordings that were not read."""
    unread = unread_media(context)
    listed = ('\nDisse optagelser kunne IKKE læses, og deres indhold kender du ikke (en eventuel tekst fra siden er kun en beskrivelse): '
              + '; '.join('»' + title[:120] + '«' for title in unread[:10]) + '.') if unread else ''
    return '\n\n' + MEDIA_RULE + listed


def _words(text):
    plain = unicodedata.normalize('NFD', str(text or '').casefold())
    return re.findall(r'[a-zæø0-9]+', ''.join(c for c in plain if not unicodedata.combining(c)))


def listening_gaps(text):
    """The lines with a gap to fill by listening, as (line, compiled pattern whose groups are the gaps)."""
    gaps = []
    listening = False
    for raw in str(text or '').splitlines():
        line = raw.strip()
        if not line:
            continue
        instruction = bool(_LISTEN.search(line))
        if instruction:
            listening = True
        elif _NEW_EXERCISE.match(line):
            listening = False
        # "Udfyld de tomme pladser (____):" shows what a gap looks like; it is none.
        if not listening or instruction or not _GAP.search(line) or re.search(r'\(\s*_{2,}\s*\)', line):
            continue
        parts = [_words(part) for part in _GAP.split(line)]
        if sum(len(part) for part in parts) < 2:
            continue  # "(____):" and other lines with nothing to recognise them by
        pattern = r'^\W*' + r'\W*(.*?)\W*'.join(r'\W+'.join(map(re.escape, part)) for part in parts) + r'\W*$'
        gaps.append((line, re.compile(pattern)))
    return gaps


def listening_gap_problems(answer, context):
    """One line per task whose listening gaps hold words found neither in a read recording nor in the material."""
    sources = context.get('sources', [])
    # Without any recording among the sources (fx a saved answer checked without its material) nothing is judged.
    if not any(s.get('source_kind') == 'video' for s in sources):
        return []
    tasks = [s for s in sources if s.get('source_kind') in ('opgave', 'case') and not s.get('error')]
    evidence = set()
    for source in sources:
        if source in tasks or source.get('error') or (source.get('source_kind') == 'video' and not _read(source)):
            continue
        evidence.update(_words(source.get('text')))
    # An open gap (____) has no letters once normalised and gives an empty group.
    lines = [' '.join(_words(line)) for line in str(answer or '').splitlines()]
    problems = []
    for task in tasks:
        guessed = []
        for line, pattern in listening_gaps(task.get('text')):
            for candidate in lines:
                match = pattern.match(candidate) if candidate else None
                if not match:
                    continue
                words = [word for group in match.groups() for word in group.split()]
                unknown = [word for word in words if word not in evidence]
                if unknown:
                    guessed.append('»' + line[:60] + '« (' + ', '.join(unknown[:3]) + ')')
                break
        if guessed:
            problems.append(str(task.get('title') or 'Opgaven') + ': lytteøvelsens huller er udfyldt med ord, der hverken står i den læste optagelse eller i materialet: '
                            + '; '.join(guessed[:12]) + '. Lad hvert af de huller stå som ____ i stedet for at gætte, også når du mener at kende teksten. '
                            'Gå også øvelsens øvrige lytteopgaver igennem (markér ord, du hører): et ord, der ikke står i den læste tekst, får ____. '
                            'Skriv én gang i missing, at eleven selv skal høre optagelsen for de huller.')
    return problems


def media_problems(answer, context):
    """Lines for an answer that reports having seen or heard a recording, tells that it could not, or guesses what is sung."""
    text = str(answer or '')
    problems = []
    claims = list(dict.fromkeys(' '.join(match[0].split()) for match in _CLAIM.finditer(text)))
    if claims:
        problems.append('Besvarelsen skriver »' + '«, »'.join(claims[:4]) + '«, men appen ser og hører ikke optagelser; den har højst læst deres tekst. '
                        'Fjern påstanden. Et punkt, der kun beder eleven høre eller se noget, får ingen overskrift og intet svar. '
                        'Indhold fra en optagelse, hvis tekst ikke står blandt kilderne, fjernes også; skriv optagelsen i missing.')
    notes = list(dict.fromkeys(' '.join(match[0].split())[:120] for match in _META.finditer(text)))
    if notes:
        problems.append('Svaret skriver om en optagelse, der ikke kunne ses eller høres: »' + notes[0] + '«. Det hører kun under missing. '
                        'Fjern sætningen alle steder, og lad spørgsmålet stå ubesvaret.')
    return problems + listening_gap_problems(text, context)
