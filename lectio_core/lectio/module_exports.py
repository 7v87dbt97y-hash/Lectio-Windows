"""Resolve the real lesson end in Copenhagen; unknown times never export early."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from lectio_core.lessons.module_writing import module_key

COPENHAGEN = ZoneInfo('Europe/Copenhagen')


def export_deadline(payload, schedules=()):
    if payload.get('assignment_id'):
        return None
    date = str(payload.get('module_date') or payload.get('date') or '')[:10]
    end = payload.get('module_end') or payload.get('end'); start = payload.get('start')
    try: key = module_key(payload.get('url', ''))
    except ValueError: return None
    if isinstance(schedules, dict): schedules = schedules.values()
    for schedule in schedules:
        for day in schedule.get('days', []):
            for event in day.get('events', []):
                try: matches = module_key(event.get('url', '')) == key
                except ValueError: matches = False
                if matches:
                    if event.get('cancelled'): return None
                    date, end, start = day.get('date'), event.get('end'), event.get('start')
    if not date or not end: return None
    try:
        finish = datetime.fromisoformat(date + 'T' + str(end)).replace(tzinfo=COPENHAGEN)
        if start and str(end) < str(start): finish += timedelta(days=1)
    except (ValueError, TypeError): return None
    return finish - timedelta(minutes=5)


def local_now():
    return datetime.now(COPENHAGEN)
