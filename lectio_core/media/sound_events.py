"""Conservative, time-stamped observations; no invented emotional or musical detail."""
import json,math
from pathlib import Path

LABELS={'music':'musik','speech':'tale','singing':'sang','humming':'nynnen','bell':'klokkelyd','chime':'kort klang',
        'percussion':'slagtøj','drum':'trommer','applause':'bifald','laughter':'latter','silence':'stilhed',
        'plucked_string_instrument':'knipsede strenge','acoustic_guitar':'akustisk guitar','piano':'klaver'}


def sound_observations(folder,media_sha,duration):
    try:
        value=json.loads((Path(folder)/'audio-events.json').read_text())
        if value.get('version')!=1 or value.get('media_sha256')!=media_sha:return ''
        windows=value['windows']
        if not isinstance(windows,list) or not 2<=len(windows)<=1200:return ''
        groups={};covered=[];previous=-1
        for window in windows:
            start=float(window['start']);length=float(window['duration']);end=min(duration,start+length)
            if not all(math.isfinite(n) for n in (start,length)) or start<previous or not 0<length<=15 or not 0<=start<end<=duration:return ''
            previous=start;covered.append((start,end))
            for classification in window['labels']:
                label=classification['label'];confidence=float(classification['confidence'])
                if not math.isfinite(confidence) or not 0<=confidence<=1:return ''
                if label in LABELS and confidence>=.7:groups.setdefault(label,[]).append((start,end,confidence))
        # Unanalyzed gaps must not be presented as a full sound-event pass.
        cursor=0;coverage=0
        for start,end in covered:
            if end>cursor:coverage+=end-max(cursor,start);cursor=end
        if coverage<duration*.9:return ''
        lines=[]
        for label,events in groups.items():
            spans=[]
            for start,end,confidence in events:
                if spans and start<=spans[-1][1]+.1:
                    spans[-1]=(spans[-1][0],max(end,spans[-1][1]),max(confidence,spans[-1][2]))
                else:spans.append((start,end,confidence))
            for start,end,confidence in spans:
                lines.append((start,f'[{start:.0f}–{end:.0f} sek.] {LABELS[label]} (maskinscore {confidence:.2f})'))
        if not lines:return ''
        return ('Automatisk genkendelse af lydtyper i den originale videos lydspor. Dette er maskinelle observationer, ikke en menneskelig gennemlytning. '
                'Brug kun de påviste lydtyper og tidsmærker; angiv formål og virkning som fortolkning. Genre, præcist tempo, stemmens følelse og ikke-genkendte ord er ikke verificeret.\n'
                +'\n'.join(line for _,line in sorted(lines)[:60]))
    except (OSError,ValueError,KeyError,TypeError):return ''
