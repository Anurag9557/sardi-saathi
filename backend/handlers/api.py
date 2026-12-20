"""HTTP API (API Gateway HTTP API -> this Lambda).

GET  /elders                      list people being looked after
POST /elders                      create or update a profile
GET  /elders/{id}                 profile, tonight's brief, live status
GET  /elders/{id}/timeline        recent events, newest first
POST /elders/{id}/checkin         "मैं ठीक हूँ"
POST /speak                       Hindi text -> MP3 (Amazon Polly)

Demo-only (DEMO_MODE=true), so the 3-minute video can show a whole night:
POST /demo/reset                  clear events, create the sample profile
POST /demo/brief                  run the evening agent now, optional min_temp
POST /demo/watch                  run the watchdog at a simulated time
"""

import base64
import json
import logging
import os
import re
from datetime import datetime, timedelta
from pathlib import Path

from common import brief_agent, notify, store
from common.risk import ESCALATION_MINUTES
from common.timeutil import at_clock, morning_open, night_start, now_ist, parse, pretty
from handlers import watchdog

log = logging.getLogger()
log.setLevel(logging.INFO)

DEMO = os.environ.get("DEMO_MODE", "false").lower() == "true"

SAMPLE_ELDER = {
    "id": "kamla",
    "name": "कमला",
    "name_en": "Kamla",
    "relation": "Amma",
    "city": "Varanasi",
    "lat": 25.3176,
    "lon": 82.9739,
    "heating": "angithi",
    "wake_by": "08:30",
    "language": "hi",
}


# ---- helpers ----------------------------------------------------------------

def _resp(status: int, body) -> dict:
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json; charset=utf-8"},
        "body": json.dumps(body, ensure_ascii=False, default=str),
    }


def _body(event) -> dict:
    raw = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode()
    return json.loads(raw or "{}")


def _clock(value: str | None) -> datetime:
    """Real time, or a simulated time in demo mode."""
    if DEMO and value:
        return parse(value)
    return now_ist()


def _demo_night() -> datetime:
    """The evening the demo pretends is 'tonight': today 18:00 IST."""
    return now_ist().replace(hour=18, minute=0, second=0, microsecond=0)


def _night_events(elder_id: str, now: datetime) -> list[dict]:
    since = (night_start(now) - timedelta(hours=2)).isoformat(timespec="seconds")
    return [e for e in store.list_events(elder_id, since_iso=since) if parse(e["ts"]) <= now]


def status_of(elder: dict, now: datetime) -> dict:
    events = _night_events(elder["id"], now)
    brief = next((e for e in events if e["type"] == "BRIEF"), None)
    mo = morning_open(now)
    checkin = next((e for e in events if e["type"] == "CHECKIN" and parse(e["ts"]) >= mo), None)
    alert = next((e for e in events if e["type"] == "ALERT"), None)
    nudge = next((e for e in events if e["type"] == "NUDGE"), None)
    bedtime = next((e for e in events if e["type"] == "BEDTIME"), None)
    level = brief["data"]["risk"]["level"] if brief else "LOW"
    name = elder.get("name_en") or elder["name"]

    if checkin:
        state, headline = "OK", f"{name} checked in at {pretty(checkin['ts'])}"
    elif alert:
        state, headline = "ALERT", f"No check-in from {name} yet. We emailed you at {pretty(alert['ts'])}"
    elif now >= mo:
        wake = at_clock(mo, elder.get("wake_by", "08:30"))
        remind_at = wake + timedelta(minutes=ESCALATION_MINUTES[level][0])
        alert_at = wake + timedelta(minutes=ESCALATION_MINUTES[level][1])
        if nudge:
            state, headline = "WAITING", f"Reminded {name} at {pretty(nudge['ts'])}. Family alert at {pretty(alert_at)} if no answer"
        else:
            state, headline = "WAITING", f"Waiting for the morning check-in. Reminder at {pretty(remind_at)}"
    elif brief:
        state, headline = "NIGHT", f"Watching over tonight: {brief['data']['risk']['label']['en'].lower()}"
    else:
        state, headline = "QUIET", "No brief yet tonight. It goes out at 6:00 PM"

    return {
        "state": state,
        "headline": headline,
        "now": now.isoformat(timespec="seconds"),
        "brief": brief,
        "checkin": checkin,
        "nudge_pending": bool(nudge and not checkin),
        "bedtime": bedtime if now < mo else None,
    }


# ---- routes -----------------------------------------------------------------

def list_elders(event, params):
    return _resp(200, store.list_elders())


def upsert_elder(event, params):
    b = _body(event)
    required = ["name", "city", "lat", "lon"]
    if any(k not in b for k in required):
        return _resp(400, {"error": f"need {required}"})
    elder_id = b.get("id") or re.sub(r"[^a-z0-9]+", "-", (b.get("name_en") or b["name"]).lower()).strip("-") or "elder"
    profile = {
        "id": elder_id,
        "name": b["name"],
        "name_en": b.get("name_en", b["name"]),
        "relation": b.get("relation", ""),
        "city": b["city"],
        "lat": float(b["lat"]),
        "lon": float(b["lon"]),
        "heating": b.get("heating", "none"),
        "wake_by": b.get("wake_by", "08:30"),
        "language": "hi",
    }
    return _resp(200, store.put_elder(profile))


def get_elder(event, params):
    elder = store.get_elder(params["id"])
    if not elder:
        return _resp(404, {"error": "not found"})
    now = _clock((event.get("queryStringParameters") or {}).get("at"))
    return _resp(200, {"elder": elder, "status": status_of(elder, now)})


def timeline(event, params):
    now = _clock((event.get("queryStringParameters") or {}).get("at"))
    events = [e for e in store.list_events(params["id"], limit=60) if parse(e["ts"]) <= now]
    return _resp(200, events)


def checkin(event, params):
    elder = store.get_elder(params["id"])
    if not elder:
        return _resp(404, {"error": "not found"})
    now = _clock(_body(event).get("at"))
    evt = store.add_event(elder["id"], "CHECKIN", {"via": "button"}, ts=now.isoformat(timespec="seconds"))
    # If the family was already worried, tell them straight away instead of waiting for the next run.
    watchdog.run_for(elder, now + timedelta(seconds=1))
    return _resp(200, evt)


def speak(event, params):
    text = (_body(event).get("text") or "").strip()
    if not text:
        return _resp(400, {"error": "text required"})
    try:
        return _resp(200, {"audio_b64": notify.speak_hindi(text), "format": "mp3"})
    except Exception as err:
        log.exception("Polly failed")
        return _resp(502, {"error": str(err)})


def demo_reset(event, params):
    b = _body(event)
    elder_id = b.get("elder_id", SAMPLE_ELDER["id"])
    if not store.get_elder(elder_id):
        store.put_elder(SAMPLE_ELDER if elder_id == SAMPLE_ELDER["id"] else {**SAMPLE_ELDER, "id": elder_id})
    n = store.delete_events(elder_id)
    return _resp(200, {"cleared": n, "night": _demo_night().isoformat(timespec="seconds")})


def demo_brief(event, params):
    b = _body(event)
    elder = store.get_elder(b.get("elder_id", SAMPLE_ELDER["id"]))
    if not elder:
        return _resp(404, {"error": "not found; call /demo/reset first"})
    min_temp = b.get("min_temp")
    brief = brief_agent.compose(elder, float(min_temp) if min_temp not in (None, "") else None)
    evt = store.add_event(elder["id"], "BRIEF", brief, ts=_demo_night().isoformat(timespec="seconds"))
    return _resp(200, evt)


def demo_watch(event, params):
    b = _body(event)
    elder = store.get_elder(b.get("elder_id", SAMPLE_ELDER["id"]))
    if not elder:
        return _resp(404, {"error": "not found"})
    now = parse(b["at"]) if b.get("at") else now_ist()
    done = watchdog.run_for(elder, now)
    return _resp(200, {"at": now.isoformat(timespec="seconds"), "done": done})


STATIC_DIR = Path(__file__).resolve().parents[1] / "static"
STATIC_TYPES = {
    "index.html": "text/html; charset=utf-8",
    "styles.css": "text/css; charset=utf-8",
    "app.js": "application/javascript; charset=utf-8",
}


def static_file(event, params):
    """Serves the web app from this API too, so it has a link even without Amplify."""
    name = params.get("file") or "index.html"
    if name == "config.js":
        body, ctype = 'window.SARDI_CONFIG = { API_BASE: "", ELDER_ID: "kamla" };', "application/javascript"
    elif name in STATIC_TYPES and (STATIC_DIR / name).exists():
        body, ctype = (STATIC_DIR / name).read_text(encoding="utf-8"), STATIC_TYPES[name]
    else:
        return _resp(404, {"error": "not found"})
    return {"statusCode": 200, "headers": {"content-type": ctype, "cache-control": "no-cache"}, "body": body}


ROUTES = {
    "GET /": static_file,
    "GET /{file}": static_file,
    "GET /elders": list_elders,
    "POST /elders": upsert_elder,
    "GET /elders/{id}": get_elder,
    "GET /elders/{id}/timeline": timeline,
    "POST /elders/{id}/checkin": checkin,
    "POST /speak": speak,
}
DEMO_ROUTES = {
    "POST /demo/reset": demo_reset,
    "POST /demo/brief": demo_brief,
    "POST /demo/watch": demo_watch,
}


def handler(event, context):
    route = event.get("routeKey", "")
    fn = ROUTES.get(route) or (DEMO_ROUTES.get(route) if DEMO else None)
    if not fn:
        return _resp(404, {"error": f"no route {route}"})
    try:
        return fn(event, event.get("pathParameters") or {})
    except Exception as err:
        log.exception("Error in %s", route)
        return _resp(500, {"error": str(err)})
