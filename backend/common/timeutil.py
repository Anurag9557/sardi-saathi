"""Time helpers. India has no daylight saving, so a fixed +05:30 offset is exact
and avoids depending on tzdata being present in the Lambda image."""

from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30), name="IST")

# The "night" we watch over starts at 18:00 (evening brief) and the morning
# check-in window opens at 05:00 the next day.
NIGHT_START_HOUR = 18
MORNING_OPEN_HOUR = 5
MORNING_CLOSE_HOUR = 14


def now_ist() -> datetime:
    return datetime.now(IST)


def parse(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)
    return dt.astimezone(IST)


def night_start(now: datetime) -> datetime:
    """18:00 of the night that `now` belongs to.

    Afternoon/evening (>= 12:00) belongs to tonight; early morning belongs to
    the night that started yesterday evening.
    """
    base = now if now.hour >= 12 else now - timedelta(days=1)
    return base.replace(hour=NIGHT_START_HOUR, minute=0, second=0, microsecond=0)


def morning_open(now: datetime) -> datetime:
    ns = night_start(now)
    return (ns + timedelta(days=1)).replace(hour=MORNING_OPEN_HOUR, minute=0)


def at_clock(day: datetime, hhmm: str) -> datetime:
    h, m = (int(x) for x in hhmm.split(":"))
    return day.replace(hour=h, minute=m, second=0, microsecond=0)


def pretty(ts: str | datetime | None) -> str:
    if not ts:
        return "—"
    dt = parse(ts) if isinstance(ts, str) else ts
    return dt.strftime("%-I:%M %p")
