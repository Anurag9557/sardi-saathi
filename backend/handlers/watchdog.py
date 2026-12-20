"""Runs every 15 minutes (EventBridge Scheduler).

Evening: after a dangerous forecast, a bedtime reminder about the angithi.
Morning: if there is no check-in, first a gentle reminder to the person, then
an email to the family. The colder the night, the sooner each step happens.
If she checks in after the family was alerted, the family gets an all-clear.
"""

import logging
from datetime import datetime, timedelta

from common import messages, notify, store
from common.risk import ESCALATION_MINUTES
from common.timeutil import MORNING_CLOSE_HOUR, at_clock, morning_open, night_start, now_ist, parse

log = logging.getLogger()
log.setLevel(logging.INFO)

BEDTIME_AT = "21:30"
DEFAULT_RISK = {"level": "LOW", "min_temp": None, "co_warning": False, "label": {"en": "No forecast"}}


def decide(now: datetime, elder: dict, events: list[dict]) -> list[str]:
    """Pure decision: which steps are due right now. `events` are this night's events."""
    ns = night_start(now)
    mo = morning_open(now)
    kinds = {e["type"] for e in events}
    briefs = [e for e in events if e["type"] == "BRIEF"]
    risk = briefs[0]["data"]["risk"] if briefs else DEFAULT_RISK
    level = risk["level"]
    due: list[str] = []

    # Evening: bedtime reminder only when the night is dangerous and fuel is burnt indoors.
    bedtime_at = at_clock(ns, BEDTIME_AT)
    if bedtime_at <= now < mo and level in ("HIGH", "SEVERE") and risk.get("co_warning") and "BEDTIME" not in kinds:
        due.append("BEDTIME")

    # Morning check-in window.
    if mo <= now < mo.replace(hour=MORNING_CLOSE_HOUR):
        checked_in = any(e["type"] == "CHECKIN" and parse(e["ts"]) >= mo for e in events)
        if checked_in:
            if "ALERT" in kinds and "ALL_CLEAR" not in kinds:
                due.append("ALL_CLEAR")
            return due
        wake = at_clock(mo, elder.get("wake_by", "08:30"))
        remind_after, alert_after = ESCALATION_MINUTES[level]
        if now >= wake + timedelta(minutes=remind_after) and "NUDGE" not in kinds:
            due.append("NUDGE")
        if now >= wake + timedelta(minutes=alert_after) and "ALERT" not in kinds:
            due.append("ALERT")
    return due


def run_for(elder: dict, now: datetime | None = None) -> list[dict]:
    now = now or now_ist()
    since = (night_start(now) - timedelta(hours=2)).isoformat(timespec="seconds")
    # Ignore anything stamped after `now` (demo runs use a simulated clock).
    events = [e for e in store.list_events(elder["id"], since_iso=since) if parse(e["ts"]) <= now]
    done = []
    ts = now.isoformat(timespec="seconds")

    for step in decide(now, elder, events):
        briefs = [e for e in events if e["type"] == "BRIEF"]
        risk = briefs[0]["data"]["risk"] if briefs else DEFAULT_RISK
        if step == "BEDTIME":
            done.append(store.add_event(elder["id"], "BEDTIME", messages.bedtime(elder), ts=ts))
        elif step == "NUDGE":
            done.append(store.add_event(elder["id"], "NUDGE", messages.nudge(elder), ts=ts))
        elif step == "ALERT":
            last = next((e["ts"] for e in events if e["type"] == "CHECKIN"), None)
            nudged = next((e["ts"] for e in events if e["type"] == "NUDGE"), None) or ts
            subject, body = messages.family_alert(elder, {**DEFAULT_RISK, **risk, "min_temp": risk.get("min_temp", "?")}, last, nudged)
            sent = notify.email_family(subject, body)
            done.append(store.add_event(elder["id"], "ALERT", {"subject": subject, "body": body, "emailed": sent}, ts=ts))
        elif step == "ALL_CLEAR":
            checkin = next(e["ts"] for e in events if e["type"] == "CHECKIN")
            subject, body = messages.all_clear(elder, checkin)
            sent = notify.email_family(subject, body)
            done.append(store.add_event(elder["id"], "ALL_CLEAR", {"subject": subject, "body": body, "emailed": sent}, ts=ts))
        events.insert(0, done[-1])  # so later steps in this run see it
    return done


def handler(event, context):
    out = {}
    for elder in store.list_elders():
        try:
            out[elder["id"]] = [d["type"] for d in run_for(elder)]
        except Exception:
            log.exception("Watchdog failed for %s", elder.get("id"))
    log.info("Watchdog: %s", out)
    return out
