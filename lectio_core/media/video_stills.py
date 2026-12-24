"""Pictures from the videos the app has read, put into an answer where the facts they show stand.

Elev (22.12.2026): "opgaven skal også kunne bruge billeder den har taget". The preparation for PBL 27.1 told the
group to take screenshots of the Toyota film themselves, although the app had the whole film. The writer now asks for
a picture by the source's id and a time:

    ```lectio-billede
    {"kilde": "K3", "tid": "6:24", "tekst": "Mirai-biler i en åben hal"}
    ```

and the app cuts that very frame out of the original video (still_frame.py) and leaves its caption line in the text.
Only a real frame of a video in the lesson's own sources is used. A video that was read by its subtitles alone has no
pictures: a request for one is taken out and leaves no trace.
"""
import json
import os
import re
import subprocess
from pathlib import Path

from lectio_core.media.media_runtime import media_python
from lectio_core.media.video_recovery import public_media_key, validated_recovery
from lectio_core.media.video_viewing import clock, seen, video_folder

FENCE = 'lectio-billede'
MAX_STILLS = 8
_BLOCK = re.compile(r'```[ \t]*' + FENCE + r'[^\n]*\n(.*?)(?:\n?[ \t]*```|\Z)', re.S)


def still_videos(sources, data_dir):
    """The lesson's videos the app holds as a film: [dict(id, title, url, key, folder, duration)], each once."""
    videos, known = [], set()
    for source in sources or ():
        if not isinstance(source, dict) or source.get('error'):
            continue
        key = public_media_key(str(source.get('url') or ''))
        folder = video_folder(data_dir, key) if key and not key.startswith('drlyd-') else None
        if folder is None or key in known:
            continue
        try:
            validated_recovery(folder, key)
            duration = float(json.loads((folder / 'recovery.json').read_text(encoding='utf-8'))['duration'])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        known.add(key)
        videos.append(dict(looked=_looked_at(folder, duration), id=str(source.get('id') or ''), title=' '.join(str(source.get('title') or 'Video').split()),
                           url=str(source['url']), key=key, folder=folder, duration=duration))
    return videos


def _looked_at(folder, duration):
    """The times whose pictures the AI has seen: the reading's samples, and every step of a video seen as a whole."""
    value = json.loads((folder / 'recovery.json').read_text(encoding='utf-8'))
    times = {float(time) for frame in value.get('frames') or () for time in frame.get('samples') or [frame['time']]}
    whole = seen(folder, value['media_sha256'])
    if whole:
        times.update(float(time) for time in range(0, int(duration), int(whole['step'])))
    return sorted(time for time in times if time < duration)


def _seen_time(video, second):
    """The time looked at that the writer means: "25:48" is the picture seen at 1548.93 s. In a film that is cut every
    few seconds, the whole second before it may show another shot than the one described."""
    near = min(video['looked'], key=lambda time: abs(time - second), default=None)
    return near if near is not None and abs(near - second) <= 2.5 else float(second)


def seconds(value):
    """"6:24", "1:02:05", "[384 sek.]" or 384 as whole seconds; a span ("4:35-5:45") is its first time. None if none."""
    text = str(value if value is not None else '')
    timed = re.search(r'(?<!\d)(?:(\d{1,2}):)?(\d{1,3}):([0-5]\d)(?!\d)', text)
    if timed:
        return int(timed[1] or 0) * 3600 + int(timed[2]) * 60 + int(timed[3])
    plain = re.search(r'\d+', text)
    return int(plain[0]) if plain else None


def take_still(data_dir, video, second, helper):
    """The frame's file, cut once and kept beside the video's reading; None when it cannot be taken."""
    folder = Path(video['folder']) / 'stills'
    name = f'{round(second * 100):07}'
    target = folder / f'still-{name}.jpg'
    if target.is_file() and target.stat().st_size:
        return target
    python = media_python(Path(data_dir))
    if python is None:
        return None
    # Written under a name of its own and moved into place: a run cut short leaves no half picture behind.
    partial = folder / f'.still-{name}-{os.getpid()}.jpg'
    try:
        folder.mkdir(exist_ok=True)
        done = subprocess.run([str(python), '-s', str(helper), str(video['folder']), str(second), str(partial)],
                              capture_output=True, text=True, timeout=100)
        if done.returncode or not partial.is_file() or not partial.stat().st_size:
            return None
        os.replace(partial, target)
        return target
    except (OSError, subprocess.SubprocessError):
        return None
    finally:
        partial.unlink(missing_ok=True)


def take_video_stills(text, sources, data_dir, helper, take=take_still):
    """(figures, text): every lectio-billede block becomes its frame and a caption line, or goes without a trace.

    figures are dict(caption, path, heading, still=True), as the drawn figures (drawn_figures.add_drawn_figures)."""
    text = str(text or '')
    if FENCE not in text:
        return [], text
    videos = still_videos(sources, data_dir)
    stills, out, cursor, used = [], [], 0, set()
    for match in _BLOCK.finditer(text):
        out.append(text[cursor:match.start()])
        cursor = match.end()
        try:
            data = json.loads(match[1])
        except (ValueError, RecursionError):
            continue
        if not isinstance(data, dict) or len(stills) >= MAX_STILLS:
            continue
        mark = ' '.join(str(data.get('kilde') or '').split())
        video = next((v for v in videos if mark and mark.casefold() in (v['id'].casefold(), v['url'].casefold(), v['title'].casefold())), None)
        second = seconds(data.get('tid'))
        if video is None or second is None or not second < video['duration']:
            continue
        second = _seen_time(video, second)
        if (video['key'], second) in used:
            continue
        path = take(data_dir, video, second, helper)
        if not path:
            continue
        used.add((video['key'], second))
        shows = re.sub(r'[*`|\[\]]', '', ' '.join(str(data.get('tekst') or '').split())).strip(' .')[:120]
        place = video['title'] + ', ' + clock(second)
        caption = 'Billede: ' + (shows + ' (' + place + ')' if shows else place)
        headings = re.findall(r'(?m)^#{1,6}\s+(.+?)\s*$', text[:match.start()])
        stills.append(dict(caption=caption, path=str(path), heading=headings[-1].replace('**', '').strip() if headings else '', still=True))
        out.append('*' + caption + '*\n')
    out.append(text[cursor:])
    return stills, re.sub(r'\n{3,}', '\n\n', ''.join(out))
