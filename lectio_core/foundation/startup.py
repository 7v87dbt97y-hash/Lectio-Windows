"""The timetable is painted before automatic assignment work can run."""
import copy
import hashlib
import json
import threading
import time
from datetime import date, timedelta
from lectio_core.foundation.storage import atomic_json, load_json, StateRecoveryError
from lectio_core.lectio.mobile_schedule import SCHEDULE_FORMAT_VERSION


class StartupOrder:
    def __init__(self):
        self.ready=threading.Event();self.lock=threading.RLock()
        self.started=time.monotonic();self.events=[]
        self.mark('starting')

    def mark(self,stage,**details):
        with self.lock:
            self.events.append(dict(stage=stage,elapsed_ms=round((time.monotonic()-self.started)*1000),**details))

    def release(self,**details):
        with self.lock:
            if self.ready.is_set():return False
            self.mark('schedule_painted',**details)
            self.ready.set();self.mark('assignments_enabled')
            return True

    def snapshot(self):
        with self.lock:return {'ready':self.ready.is_set(),'events':copy.deepcopy(self.events)}


class ScheduleCache:
    """Validated week snapshots retain every explicitly fetched historical week."""
    def __init__(self,path):
        self.path=path;self.lock=threading.RLock()
        try:self.weeks=load_json(path,{},validator=self.valid)
        except StateRecoveryError:self.weeks={}  # A derived cache must never prevent a fresh timetable.

    @staticmethod
    def week(value):
        selected=date.fromisoformat(value)
        return (selected-timedelta(days=selected.weekday())).isoformat()

    @classmethod
    def valid(cls,value):
        if not isinstance(value,dict):return False
        for week,schedule in value.items():
            try:
                if cls.week(week)!=week or not isinstance(schedule,dict):return False
                days=schedule.get('days')
                if not isinstance(days,list) or not 1<=len(days)<=7:return False
                seen=set()
                for day in days:
                    if not isinstance(day,dict) or cls.week(day['date'])!=week or day['date'] in seen:return False
                    seen.add(day['date'])
                    if not isinstance(day.get('events'),list) or len(day['events'])>100:return False
                    if not all(isinstance(event,dict) and isinstance(event.get('title'),str) for event in day['events']):return False
            except (ValueError,TypeError,KeyError):return False
        return True

    def get(self,value):
        with self.lock:return copy.deepcopy(self.weeks.get(self.week(value)))

    def restore(self,value,previous):
        """Roll back one preview without discarding independently fetched weeks."""
        if previous is not None:
            self.put(value,previous)
            return
        week=self.week(value)
        with self.lock:
            remaining={key:entry for key,entry in self.weeks.items() if key!=week}
            atomic_json(self.path,remaining,validator=self.valid)
            self.weeks=remaining

    @staticmethod
    def current(schedule):
        return bool(schedule and schedule.get('format_version') == SCHEDULE_FORMAT_VERSION)

    def revisions(self):
        # Fetch timestamps change every 30 seconds; redraw only real changes.
        with self.lock:
            return {week:hashlib.sha256(json.dumps([schedule.get('format_version'),schedule['days']],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
                    for week,schedule in self.weeks.items()}

    def put(self,value,schedule):
        week=self.week(value)
        schedule=dict(schedule,days=[d for d in schedule.get('days',[]) if self.week(d.get('date',''))==week])
        if not self.valid({week:schedule}):raise ValueError('Skemaet indeholder ugyldige datoer eller moduler.')
        with self.lock:
            next_weeks={k:v for k,v in self.weeks.items() if k!=week}
            next_weeks[week]=copy.deepcopy(schedule)
            atomic_json(self.path,next_weeks,validator=self.valid)
            self.weeks=next_weeks
