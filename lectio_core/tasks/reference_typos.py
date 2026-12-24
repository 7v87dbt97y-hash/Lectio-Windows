"""A bare chapter number beside its own exercise ("opgave 18. og 18.3") is a typo, not a gap."""
import re


def incomplete_exercise_numbers(text):
    """Bare numbers written next to one of their own sub-exercises in a teacher list."""
    return {m[1] for m in re.finditer(r'(?i)\bopg(?:ave(?:r)?)?\.?\s*:?\s*(\d+)\.?\s+(?:og|and|&|,)\s+\1\.\d+',str(text or ''))}


def without_incomplete_reference_gaps(result,context):
    """Drop a missing entry that only complains about such a typo, when its sibling exercise was found."""
    text='\n'.join(str(context.get(k) or '') for k in ('teacher_note','homework','other_content'))
    found={m[1] for s in context.get('sources',[]) if s.get('source_kind') in ('opgave','case') and not s.get('error')
           for m in [re.match(r'(?i)\s*(?:opgave|case)\s+(\d+)\.\d+',str(s.get('title','')))] if m}
    bare=incomplete_exercise_numbers(text)&found
    if not bare or not result.get('missing'):return result
    def typo(entry):
        # Any entry about the bare reference itself is the typo, however the writer words it
        # ("ufuldstændig", "uklar", "mangler et entydigt opgavenummer", ...).
        return any(re.search(r'(?i)\bopg\w*\.?\s*[»"“]?\s*'+n+r'\.?\s*[«"”]?(?![\d.]*\d)',entry) for n in bare)
    rest=[m for m in result['missing'] if not typo(m)]
    if len(rest)==len(result['missing']):return result
    note='Bemærk: »opgave '+', '.join(sorted(bare))+'.« i lærerens besked er læst som en ufuldstændig henvisning ved siden af den fundne delopgave.'
    updated=dict(result,missing=rest,answer=(str(result.get('answer') or '').rstrip()+'\n\n'+note).strip())
    if not rest and updated.get('status')=='missing':updated['status']='done'
    return updated
