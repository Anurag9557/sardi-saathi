from datetime import datetime

from common.timeutil import IST
from handlers.watchdog import decide

ELDER = {"id": "kamla", "name": "कमला", "name_en": "Kamla", "wake_by": "08:30"}


def at(day, hh, mm=0):
    return datetime(2026, 12, day, hh, mm, tzinfo=IST)


def brief(level, co=True):
    return {"type": "BRIEF", "ts": at(20, 18).isoformat(), "data": {"risk": {"level": level, "min_temp": 3.0, "co_warning": co}}}


def test_bedtime_reminder_only_on_dangerous_nights_with_fuel_heating():
    assert decide(at(20, 21, 30), ELDER, [brief("HIGH")]) == ["BEDTIME"]
    assert decide(at(20, 21, 30), ELDER, [brief("HIGH", co=False)]) == []
    assert decide(at(20, 21, 30), ELDER, [brief("MODERATE")]) == []
    assert decide(at(20, 21, 0), ELDER, [brief("SEVERE")]) == []  # not yet 21:30


def test_cold_night_escalates_fast():
    events = [brief("HIGH")]
    assert decide(at(21, 8, 15), ELDER, events) == []
    assert decide(at(21, 8, 30), ELDER, events) == ["NUDGE"]
    events.insert(0, {"type": "NUDGE", "ts": at(21, 8, 30).isoformat(), "data": {}})
    assert decide(at(21, 9, 0), ELDER, events) == []
    assert decide(at(21, 9, 15), ELDER, events) == ["ALERT"]


def test_mild_night_stays_quiet_much_longer():
    events = [brief("LOW", co=False)]
    assert decide(at(21, 9, 15), ELDER, events) == []
    assert decide(at(21, 9, 30), ELDER, events) == ["NUDGE"]
    events.insert(0, {"type": "NUDGE", "ts": at(21, 9, 30).isoformat(), "data": {}})
    assert decide(at(21, 11, 15), ELDER, events) == []
    assert decide(at(21, 11, 30), ELDER, events) == ["ALERT"]


def test_checkin_stops_everything_and_sends_all_clear_after_alert():
    events = [{"type": "CHECKIN", "ts": at(21, 8, 10).isoformat(), "data": {}}, brief("SEVERE")]
    assert decide(at(21, 10, 0), ELDER, events) == []

    alerted = [
        {"type": "CHECKIN", "ts": at(21, 9, 40).isoformat(), "data": {}},
        {"type": "ALERT", "ts": at(21, 9, 0).isoformat(), "data": {}},
        {"type": "NUDGE", "ts": at(21, 8, 30).isoformat(), "data": {}},
        brief("SEVERE"),
    ]
    assert decide(at(21, 9, 45), ELDER, alerted) == ["ALL_CLEAR"]


def test_yesterday_evening_checkin_does_not_count_for_morning():
    events = [{"type": "CHECKIN", "ts": at(20, 20, 0).isoformat(), "data": {}}, brief("SEVERE")]
    assert decide(at(21, 8, 30), ELDER, events) == ["NUDGE"]
