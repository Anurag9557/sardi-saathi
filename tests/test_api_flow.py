"""End to end through the API handler, with DynamoDB and SNS mocked by moto."""

import json
from datetime import timedelta

from common.timeutil import now_ist


def call(route, body=None, path=None, query=None):
    from handlers import api

    res = api.handler(
        {"routeKey": route, "body": json.dumps(body or {}), "pathParameters": path or {}, "queryStringParameters": query},
        None,
    )
    return res["statusCode"], json.loads(res["body"])


def test_full_cold_night(aws):
    tonight = now_ist().replace(hour=18, minute=0, second=0, microsecond=0)
    morning = tonight + timedelta(days=1)

    code, body = call("POST /demo/reset")
    assert code == 200

    code, brief = call("POST /demo/brief", {"min_temp": 3})
    assert code == 200
    data = brief["data"]
    assert data["risk"]["level"] == "HIGH"
    assert data["risk"]["co_warning"] is True
    assert "अंगीठी" in data["message_hi"]
    assert data["composed_by"] == "fallback"

    # 9:30 PM: bedtime reminder about the angithi
    code, w = call("POST /demo/watch", {"at": tonight.replace(hour=21, minute=30).isoformat()})
    assert [d["type"] for d in w["done"]] == ["BEDTIME"]

    # 8:30 AM: no check-in -> gentle reminder; 9:15 AM -> family alert
    code, w = call("POST /demo/watch", {"at": morning.replace(hour=8, minute=30).isoformat()})
    assert [d["type"] for d in w["done"]] == ["NUDGE"]
    code, w = call("POST /demo/watch", {"at": morning.replace(hour=9, minute=15).isoformat()})
    assert [d["type"] for d in w["done"]] == ["ALERT"]
    assert w["done"][0]["data"]["emailed"] is True
    assert "Kamla" in w["done"][0]["data"]["subject"]

    code, s = call("GET /elders/{id}", path={"id": "kamla"}, query={"at": morning.replace(hour=9, minute=20).isoformat()})
    assert s["status"]["state"] == "ALERT"

    # She presses the button at 9:25 -> all clear goes to the family immediately
    code, c = call("POST /elders/{id}/checkin", {"at": morning.replace(hour=9, minute=25).isoformat()}, path={"id": "kamla"})
    assert code == 200
    code, s = call("GET /elders/{id}", path={"id": "kamla"}, query={"at": morning.replace(hour=9, minute=26).isoformat()})
    assert s["status"]["state"] == "OK"

    code, tl = call("GET /elders/{id}/timeline", path={"id": "kamla"}, query={"at": morning.replace(hour=9, minute=30).isoformat()})
    assert [e["type"] for e in tl] == ["ALL_CLEAR", "CHECKIN", "ALERT", "NUDGE", "BEDTIME", "BRIEF"]


def test_mild_night_is_quiet(aws):
    tonight = now_ist().replace(hour=18, minute=0, second=0, microsecond=0)
    morning = tonight + timedelta(days=1)
    call("POST /demo/reset")
    code, brief = call("POST /demo/brief", {"min_temp": 13})
    assert brief["data"]["risk"]["level"] == "LOW"
    assert "अंगीठी" not in brief["data"]["message_hi"]
    for hhmm in [(21, 30), (8, 30), (9, 15)]:
        code, w = call("POST /demo/watch", {"at": (tonight if hhmm[0] > 12 else morning).replace(hour=hhmm[0], minute=hhmm[1]).isoformat()})
        assert w["done"] == []


def test_create_profile(aws):
    code, p = call("POST /elders", {"name": "शांति", "name_en": "Shanti", "city": "Lucknow", "lat": 26.85, "lon": 80.95, "heating": "electric"})
    assert code == 200 and p["id"] == "shanti"
    code, lst = call("GET /elders")
    assert [e["id"] for e in lst] == ["shanti"]
