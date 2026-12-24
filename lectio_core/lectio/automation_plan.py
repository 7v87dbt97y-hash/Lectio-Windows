"""The weeks the student has chosen under Indstillinger → Automatik, and when each is checked against Lectio."""
from datetime import date, datetime, timedelta

WEEKDAYS = (0, 1, 2, 3, 4)
RECHECK_CHOICES = (6, 24, 0)  # Hours between checks; 0 is only the first time.
RETRY_SECONDS = 15 * 60


def _monday(text):
    try:
        day = datetime.strptime(str(text), '%Y-%m-%d').date()
    except ValueError:
        return None
    return day if day.weekday() == 0 else None


def default_plan():
    return dict(weeks=[], weekdays=list(WEEKDAYS), recheck_hours=RECHECK_CHOICES[0], checked={})


def clean_weeks(weeks):
    """Valid Mondays in order. A week stays chosen however long ago it was: the student may go back through the whole timetable."""
    return sorted({str(week) for week in weeks if _monday(week)})


def clean_plan(raw):
    plan = default_plan()
    if not isinstance(raw, dict):
        return plan
    if isinstance(raw.get('weeks'), list):
        plan['weeks'] = clean_weeks(raw['weeks'])
    if isinstance(raw.get('weekdays'), list):
        plan['weekdays'] = sorted({day for day in raw['weekdays'] if day in WEEKDAYS and not isinstance(day, bool)})
    if raw.get('recheck_hours') in RECHECK_CHOICES and not isinstance(raw.get('recheck_hours'), bool):
        plan['recheck_hours'] = raw['recheck_hours']
    if isinstance(raw.get('checked'), dict):
        plan['checked'] = {week: str(stamp) for week, stamp in raw['checked'].items() if week in plan['weeks']}
    return plan


def weeks_by_priority(weeks, today):
    """This week first, then the coming weeks, then earlier ones starting with the latest."""
    current = today - timedelta(days=today.weekday())

    def rank(week):
        monday = _monday(week) or current
        return (monday < current, abs((monday - current).days))
    return sorted(weeks, key=rank)


def weeks_to_read(weeks, today, tried=()):
    """The order to read chosen weeks in. A week tried without success waits behind those not tried yet,
    or one week that keeps failing would be read over and over while the others never get their turn."""
    return sorted(weeks_by_priority(weeks, today), key=lambda week: week in tried)


def week_has_ended(week, today):
    """True from the Monday after it."""
    monday = _monday(week)
    return monday is not None and monday + timedelta(days=7) <= today


def date_in_plan(plan, week, date_text):
    """A lesson on a chosen weekday of a chosen week."""
    if week not in plan['weeks']:
        return False
    try:
        return date.fromisoformat(str(date_text)).weekday() in plan['weekdays']
    except ValueError:
        return False


def week_is_due(plan, week, moment, last_attempt=None, clock=0.0):
    """Whether a chosen week should be read from Lectio now.

    Never checked: now, with a pause after a failed attempt. Checked: after the chosen number of hours while the
    week is still to come; a week that has ended does not change any more.
    """
    if last_attempt is not None and clock - last_attempt < RETRY_SECONDS:
        return False
    stamp = plan['checked'].get(week)
    if not stamp:
        return True
    if not plan['recheck_hours'] or _monday(week) is None or week_has_ended(week, moment.date()):
        return False
    try:
        return moment - datetime.fromisoformat(stamp) >= timedelta(hours=plan['recheck_hours'])
    except ValueError:
        return True
