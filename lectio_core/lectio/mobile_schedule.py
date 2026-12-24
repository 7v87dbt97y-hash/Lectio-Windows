"""Preserve Lectio's subjects, participants and per-day activity intervals."""
import math
import re
from datetime import date, datetime
from urllib.parse import unquote, urlsplit

SCHEDULE_FORMAT_VERSION = 3

def _minute(value):
    match=re.fullmatch(r'(\d{2}):(\d{2})(?::\d{2})?',str(value or ''))
    if not match:return None
    hour,minute=map(int,match.groups())
    return hour*60+minute if 0<=hour<24 and 0<=minute<60 else None


def _clock(value):
    return f'{value//60:02}:{value%60:02}'


def _module_number(value):
    # Lectio's ModuleNo is the period's whole number, printed as "N. modul"; anything else is dropped, not passed on.
    if isinstance(value,bool) or not isinstance(value,(int,str)):return None
    return int(value) if re.fullmatch(r'[0-9]{1,3}',str(value).strip()) else None


def api_schedule(days, school):
    school=str(school);result=[]
    slot_starts=[_minute(m.get('TimeFrom')) for d in days for m in d.get('Modules',[])]
    slot_ends=[_minute(m.get('TimeTo')) for d in days for m in d.get('Modules',[])]
    slot_starts=[x for x in slot_starts if x is not None]
    slot_ends=[x for x in slot_ends if x is not None]
    # The website rounds the school-day canvas to whole hours. Repeated
    # multi-day activities must use this day's visible intersection, rather
    # than the first day's start clock and the final day's end clock.
    canvas_start=(min(slot_starts)//60)*60 if slot_starts else 0
    canvas_end=math.ceil(max(slot_ends)/60)*60 if slot_ends else 1440

    def safe_url(value):
        try:
            value=str(value or '');p=urlsplit(value);path=unquote(p.path)
            valid=(not re.search(r'[\x00-\x20\\]',value) and p.scheme=='https' and p.hostname=='www.lectio.dk'
                   and p.port in (None,443) and p.username is None and p.password is None
                   and path.startswith('/lectio/'+school+'/') and '\\' not in path
                   and not re.search(r'[\x00-\x1f\x7f]',path) and '%' not in path
                   and not any(part in {'.','..'} for part in path.split('/')))
        except ValueError:return ''
        return value if valid else ''

    def links_for(item):
        links=[];seen=set()
        for link in item.get('Links',[]) if isinstance(item.get('Links',[]),list) else []:
            if not isinstance(link,dict):continue
            url=safe_url(link.get('Url'))
            if not url or url in seen:continue
            seen.add(url);links.append(dict(title=str(link.get('Title') or 'Vis oplysninger'),url=url))
        return links

    for day in days:
        key=str(day.get('Date',''))[:10];day_date=date.fromisoformat(key)
        slots=[]
        for m in day.get('Modules',[]):
            start=_minute(m.get('TimeFrom'));end=_minute(m.get('TimeTo'))
            if start is not None and end is not None:
                slots.append(dict(number=_module_number(m.get('ModuleNo')),start=_clock(start),end=_clock(end)))
        events=[]
        for activity in day.get('Activities',[]):
            raw_start=str(activity.get('StartDateTime') or '')
            raw_end=str(activity.get('EndDateTime') or '')
            start=end='';continues_before=continues_after=False
            if raw_start and raw_end:
                try:
                    first=datetime.fromisoformat(raw_start);last=datetime.fromisoformat(raw_end)
                    if last<=first:raise ValueError('Aktiviteten har ugyldige tider.')
                    if first.date()>day_date or last.date()<day_date:continue
                    if last.date()==day_date and last.hour==last.minute==last.second==0 and first.date()<day_date:continue
                    continues_before=first.date()<day_date;continues_after=last.date()>day_date
                    start_min=canvas_start if continues_before else first.hour*60+first.minute
                    end_min=canvas_end if continues_after else last.hour*60+last.minute
                    # Include out-of-hours starts/ends on the first/last day.
                    if continues_after and end_min<=start_min:end_min=min(1440,math.ceil((start_min+1)/60)*60)
                    if continues_before and end_min<=start_min:start_min=max(0,(end_min//60-1)*60)
                    start,end=_clock(start_min),_clock(end_min)
                except (ValueError,TypeError):
                    # An impossible time is that one activity's: it is shown without one, and the rest of the week as always.
                    raw_start=raw_end=start=end='';continues_before=continues_after=False
            participants=str(activity.get('Participants') or '').strip()
            topic=str(activity.get('Title') or '').strip()
            parts=[p.strip() for p in participants.split('•')]
            is_exam=activity.get('Type')=='Eksamen'
            if is_exam:
                course=topic or 'Eksamen';teacher=parts[0] if participants else '';room=' • '.join(parts[1:]);topic=''
            else:
                course=parts[0] if participants else '';teacher=parts[1] if len(parts)>1 else '';room=' • '.join(parts[2:])
            if course in {'...', '…'}:
                course=topic or 'Aktivitet';topic=''
            header=' • '.join(p for p in (course,teacher,room) if p)
            title=header+(' - '+topic if header and topic else '') if header else topic
            title=title or 'Aktivitet'
            subject=re.search(r'(?:^|[\s,])\d+(?:\.\d+)?[A-ZÆØÅ]*\s+([A-ZÆØÅ]{2})(?=\s|$)',course,re.I)
            slot=next((s for s in slots if s['start']==start and s['end']==end),None)
            events.append(dict(title=title,url=safe_url(activity.get('WebUrl')),links=links_for(activity),start=start,end=end,
                               number=slot['number'] if slot else None,subject=subject[1].upper() if subject else '',
                               course=course,teacher=teacher,room=room,topic=topic,header=header or title,
                               participants=participants,activity_type=activity.get('Type',''),
                               actual_start=raw_start,actual_end=raw_end,
                               continues_before=continues_before,continues_after=continues_after,
                               time_text=str(activity.get('TimeText') or '').replace('...','…').replace('-','–') if continues_before or continues_after else '',
                               changed=bool(activity.get('IsChanged')),cancelled=bool(activity.get('IsCancelled')),
                               optional=bool(activity.get('IsOptional')),homework=bool(activity.get('HasHomework')),note=bool(activity.get('HasNote'))))
        notices=[str(r.get('Title','')) for r in day.get('Remarks',[]) if r.get('Title')]
        remarks=[dict(title=str(r.get('Title') or ''),time=str(r.get('TimeText') or ''),links=links_for(r),
                      changed=bool(r.get('IsChanged')),cancelled=bool(r.get('IsCancelled')))
                 for r in day.get('Remarks',[]) if isinstance(r,dict) and r.get('Title')]
        result.append(dict(date=key,events=events,slots=slots,notices=notices,remarks=remarks))
    return dict(days=result,updated=datetime.now().astimezone().isoformat(),source='mobile-api',format_version=SCHEDULE_FORMAT_VERSION)
