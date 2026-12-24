"""The whole video seen: what happens in it, minute by minute, written down once and kept beside its reading.

"Toyota production in Japan" (26 minutes, no speech) was read as 72 pictures, one every 22 s, attached as twelve
sheets to every answer: the writer saw a sample and wrote nothing down about it, so the code sheet on the bonnet,
the supplier's crates at the line and the light tunnel at the end were seen by chance or not at all (22.12.2026).
Now the film is gone through as a whole: a picture every few seconds (view_frames.py, nine to a sheet), and a model
looks at the sheets a few minutes at a time and writes what is shown, with times. The description is saved in
seen.json beside recovery.json and becomes part of the video's text (video_recovery.validated_recovery), so every
later answer, chat and preparation has the whole film as text, with its speech.

The model describes only what the pictures show; the description is resumable, so a stopped viewing goes on
where it stopped, and it is tied to the original's checksum, so a new download is seen again.
"""
import json
import re
import subprocess
import threading
import time
from pathlib import Path

from lectio_core.foundation.storage import atomic_json
from lectio_core.media.media_runtime import media_python

VERSION = 2  # 2: a picture is of the time it is stamped with (view_frames.py)
SHEET_FRAMES = 9
SHEETS_PER_LOOK = 6
MAX_FRAMES = 540
WHOLE_HEADING = 'HELE VIDEOEN SET IGENNEM'
# A viewing that failed (no AI answer, a broken look) is not tried again for this long: the module's sources are
# built often, and each try costs model turns (as video_recovery.FACTS_RETRY_SECONDS).
RETRY_SECONDS = 3 * 3600
# One viewing at a time: each look is a model turn with six pictures.
_LOCK = threading.Lock()

VIEW_PROMPT = '''Du ser en del af en video gennem billedark. Hvert ark har ni billeder i læseretning (venstre mod højre,
oppefra og ned), og hvert billede har sit tidsmærke øverst til venstre (timer:minutter:sekunder). Billederne er taget
med faste mellemrum, så du ser hele tidsrummet.

Skriv på dansk, hvad videoen viser i hele tidsrummet, i tidsorden, som afsnit på ca. 20-90 sekunder (et nyt afsnit ved
hvert skift af sted eller handling). For hvert afsnit: start og slut i hele sekunder og en konkret beskrivelse af det,
man ser: stedet (fx samlebånd, lager, testbane), maskiner og robotter og hvad de gør, mennesker (omtrent hvor mange, hvad
de laver, med hænderne eller med værktøj), produkter og dele, kasser, vogne og hvordan ting flyttes, skærme og skilte.
Skrift i billedet (tekst på skilte, kasser, ark, skærme, undertekster) skrives ordret med sit eget sprog; kan du læse den
sikkert og er den på et andet sprog end dansk eller engelsk, så sæt en dansk oversættelse i parentes. Skift mellem scener
og ting, der går igen, nævnes.

Beskriv kun det, billederne viser. Gæt ikke, hvad der sker mellem billederne, hvem personerne er eller hvorfor noget
sker, og brug ikke din egen viden om virksomheden eller emnet. Kan noget ikke ses tydeligt, skriv »utydeligt«.
Ingen fortolkning og ingen fagbegreber: kun iagttagelser. Videoens titel, udgiverens beskrivelse og tale i tidsrummet
står i konteksten; de hjælper dig med at genkende ting, men skriv kun det, du ser.'''

VIEW_SCHEMA = {
    'type': 'object', 'additionalProperties': False, 'required': ['parts'],
    'properties': {'parts': {'type': 'array', 'items': {
        'type': 'object', 'additionalProperties': False, 'required': ['start', 'end', 'text'],
        'properties': {'start': {'type': 'integer'}, 'end': {'type': 'integer'}, 'text': {'type': 'string'}}}}},
}


def viewing_step(duration):
    """Seconds between pictures: every 4 s in a short clip, 5 s up to 45 minutes, then as many as MAX_FRAMES allow."""
    duration = float(duration or 0)
    if duration <= 600:
        return 4
    return max(5, min(60, -(-int(duration) // MAX_FRAMES)))


def clock(seconds):
    seconds = max(0, int(round(float(seconds))))
    hours, rest = divmod(seconds, 3600)
    return (f'{hours}:{rest // 60:02}:{rest % 60:02}' if hours else f'{rest // 60}:{rest % 60:02}')


def _load(path):
    try:
        value = json.loads(Path(path).read_text(encoding='utf-8'))
        return value if isinstance(value, dict) else None
    except (OSError, ValueError):
        return None


def seen(folder, media_sha256):
    """The finished description for this original, else None."""
    value = _load(Path(folder) / 'seen.json')
    if not value or value.get('version') != VERSION or value.get('media_sha256') != media_sha256 or not value.get('complete'):
        return None
    parts = value.get('parts')
    if not isinstance(parts, list) or not parts:
        return None
    return value


def seen_text(folder, media_sha256):
    """The description as the video's text: '' until the whole video has been seen."""
    value = seen(folder, media_sha256)
    if not value:
        return ''
    lines = [f'{WHOLE_HEADING} (et billede hvert {value["step"]}. sekund, beskrevet med tidsmærker; kun det, billederne viser):']
    for part in value['parts']:
        lines.append(f'[{clock(part["start"])}–{clock(part["end"])}] {" ".join(str(part["text"]).split())}')
    return '\n'.join(lines)


def _sheets(data_dir, folder, step, media_sha256, helper):
    """The picture sheets of the whole video, made once (view_frames.py with the media tools' own Python)."""
    listed = _load(folder / 'view' / 'sheets.json')
    if listed and listed.get('version') == VERSION and listed.get('step') == step and listed.get('media_sha256') == media_sha256:
        sheets = [folder / 'view' / name for name in listed.get('sheets', [])]
        if sheets and all(sheet.is_file() for sheet in sheets):
            return sheets
    python = media_python(Path(data_dir))
    if python is None:
        raise ValueError('Videolæseren er ikke installeret i appen.')
    done = subprocess.run([str(python), '-s', str(helper), str(folder), str(step)], capture_output=True, text=True, timeout=1900)
    if done.returncode:
        lines = done.stderr.strip().splitlines()
        raise ValueError(lines[-1][:300] if lines else 'Videoens billeder kunne ikke tages.')
    listed = _load(folder / 'view' / 'sheets.json') or {}
    return [folder / 'view' / name for name in listed.get('sheets', [])]


def _clean_parts(parts, start, end):
    """The model's sections inside the look's time span, in order, each with text."""
    kept = []
    for part in parts if isinstance(parts, list) else ():
        try:
            first, last = int(part['start']), int(part['end'])
            text = ' '.join(str(part['text']).split())
        except (KeyError, TypeError, ValueError):
            continue
        first, last = max(start, first), min(end, last)
        if text and first < last:
            kept.append(dict(start=first, end=last, text=text[:1500]))
    return sorted(kept, key=lambda part: part['start'])


def _speech(recovery, start, end):
    return ' '.join(str(s.get('text') or '').strip() for s in recovery.get('segments') or ()
                    if isinstance(s, dict) and float(s.get('end', 0)) > start and float(s.get('start', 0)) < end)[:3000]


def view_whole_video(data_dir, folder, describe, helper, *, stop=None):
    """See the whole video once and keep it in seen.json; True when it is seen.

    describe(context) is one model turn: context holds images (image_path) and the look's time span, title,
    the uploader's description and the speech in the span; it returns {'parts': [{start, end, text}]}.
    A viewing stopped half way is kept and goes on from the next look.
    """
    folder = Path(folder)
    recovery = _load(folder / 'recovery.json')
    if not recovery or not recovery.get('media_sha256'):
        return False
    sha = recovery['media_sha256']
    if seen(folder, sha):
        return True
    with _LOCK:
        if seen(folder, sha):
            return True
        duration = float(recovery.get('duration') or 0)
        if not 0 < duration <= 7200:
            return False
        step = viewing_step(duration)
        sheets = _sheets(data_dir, folder, step, sha, Path(helper))
        if not sheets:
            return False
        span = step * SHEET_FRAMES
        progress = _load(folder / 'seen.json') or {}
        if progress.get('version') != VERSION or progress.get('media_sha256') != sha or progress.get('step') != step:
            progress = dict(version=VERSION, media_sha256=sha, step=step, parts=[], looked=0, complete=False)
        while progress['looked'] < len(sheets):
            if stop is not None and stop.is_set():
                return False
            first = progress['looked']
            batch = sheets[first:first + SHEETS_PER_LOOK]
            start, end = first * span, min(int(duration + 1), (first + len(batch)) * span)
            if start >= end:  # a sheet past the end of the film holds nothing to see
                progress.update(looked=len(sheets), complete=bool(progress['parts']))
                atomic_json(folder / 'seen.json', progress)
                break
            context = dict(
                task=f'Beskriv videoen fra {clock(start)} til {clock(end)}.',
                video_title=str(recovery.get('title') or ''),
                uploader_description=str(recovery.get('description') or '')[:900],
                speech_in_span=_speech(recovery, start, end),
                time_span=dict(start=start, end=end),
                images=[dict(image_path=str(sheet), title=f'Billedark {first + i + 1}: {clock((first + i) * span)}–{clock((first + i + 1) * span)}')
                        for i, sheet in enumerate(batch)])
            result = describe(context)
            parts = _clean_parts((result or {}).get('parts'), start, end)
            if not parts:
                raise ValueError('Videoen kunne ikke beskrives fra ' + clock(start) + '.')
            progress['parts'] += parts
            progress['looked'] = first + len(batch)
            progress['complete'] = progress['looked'] >= len(sheets)
            atomic_json(folder / 'seen.json', progress)
        return True


def viewing_failed_recently(folder, *, now=time.time):
    try:
        failed = float(json.loads((Path(folder) / 'seen-failed.json').read_text(encoding='utf-8')).get('failed_at') or 0)
    except (OSError, ValueError, TypeError, AttributeError):
        return False
    return 0 <= now() - failed < RETRY_SECONDS


def remember_failed_viewing(folder, *, now=time.time):
    try:
        (Path(folder) / 'seen-failed.json').write_text(json.dumps(dict(failed_at=now())), encoding='utf-8')
    except OSError:
        pass


def video_folder(data_dir, video_id):
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}|drtv-\d+|vimeo-\d{5,12}|drlyd-\d+', str(video_id or '')):
        return None
    return Path(data_dir) / 'Videolæsning' / video_id
