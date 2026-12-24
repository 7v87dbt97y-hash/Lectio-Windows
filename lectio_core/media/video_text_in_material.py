"""A video that cannot be opened is no gap when its text is in the material.

"Hør sangen her, og læs teksten imens, som jeg har indsat herover: <YouTube-link>": the song's lyrics stand in
the teacher's sheet. When the clip is gone (fx a closed YouTube account), the task is answered from that text,
and the dead link is never reported as missing, so the answer is finished and is not made again and again.
"""
import re

_VIDEO_URL = re.compile(r'(?i)(?:youtu\.be/|youtube(?:-nocookie)?\.com/(?:watch\?v=|embed/|shorts/|live/)|vimeo\.com/)([\w-]{6,})')
# The text of the clip: lyrics, a manuscript or transcript, or the teacher pointing to the text beside the link.
_TEXT_MARKS = re.compile(r'(?im)^\s*(?:lyrics|sangtekst(?:en)?|tekst(?:en)?|transskription|transcript|manuskript|udskrift)\s*:?\s*$'
                         r'|\b(?:læs|følg med i|se)\s+(?:\w+\s+){0,3}(?:teksten|sangteksten|manuskriptet|transskriptionen)\b')
_SPEAKER = re.compile(r'(?m)^\s*\[[A-ZÆØÅ][A-ZÆØÅ &.\'-]{1,40}\]\s*$')
_ABOUT_CLIP = re.compile(r'(?i)\b(?:video\w*|klip\w*|youtube\w*|filmatisering\w*|optagelse\w*|link\w*)\b')
_ABOUT_VIDEO = re.compile(r'(?i)\b(?:video\w*|klip\w*|youtube\w*|filmatisering\w*|optagelse\w*)\b')


def _video_id(text):
    match = _VIDEO_URL.search(str(text or ''))
    return match[1] if match else ''


def _failed(sources):
    """{video id: source} for the clips that could not be opened."""
    failed = {}
    for source in sources:
        video = _video_id(source.get('url')) or _video_id(source.get('title'))
        if video and (source.get('error') or not str(source.get('text') or '').strip()):
            failed[video] = source
    return failed


def covered_videos(context):
    """{video id: title of the source holding its text} for clips that failed to open but whose text is in the material."""
    sources = context.get('sources', [])
    failed = _failed(sources)
    covered = {}
    for video in failed:
        for source in sources:
            text = str(source.get('text') or '')
            if source.get('error') or _video_id(source.get('url')) == video or video not in text:
                continue
            if _TEXT_MARKS.search(text) or len(_SPEAKER.findall(text)) >= 3:
                covered[video] = str(source.get('title') or 'materialet')
                break
    return covered


def with_video_text_notes(context):
    """The failed clip's source says where its text is, so the answer is written from it."""
    covered = covered_videos(context)
    for source in context.get('sources', []):
        video = _video_id(source.get('url')) or _video_id(source.get('title'))
        if video in covered:
            source['notice'] = (str(source.get('notice') or '') + ' Klippet kan ikke åbnes, men dets tekst står i »' + covered[video]
                                + '«. Besvar hele opgaven ud fra teksten og offentlig viden om værket. Det er ikke en mangel og nævnes ikke i svaret.').strip()
    return covered


def without_covered_video_gaps(missing, context):
    """The reported gaps without the ones about a clip whose text is in the material."""
    covered = covered_videos(context) if missing else {}
    if not covered:
        return list(missing or [])
    sources = context.get('sources', [])
    # Another clip that failed has no text in the material: its gap is real, and the gaps cannot be told apart.
    if set(_failed(sources)) - set(covered):
        return list(missing)
    # A failed source that is no clip (a dead article link): a gap that only says "link" may be about it.
    other = any(source.get('error') and not (_video_id(source.get('url')) or _video_id(source.get('title'))) for source in sources)
    about = _ABOUT_VIDEO if other else _ABOUT_CLIP
    return [entry for entry in missing if not about.search(str(entry))]
