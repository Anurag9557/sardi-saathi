"""DynamoDB access. One table, two kinds of items:

PK = ELDER#<id>, SK = PROFILE          -> who we look after
PK = ELDER#<id>, SK = EVT#<iso time>   -> BRIEF, CHECKIN, NUDGE, ALERT, BEDTIME, ALL_CLEAR
"""

import json
import os
import uuid
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Attr, Key

from common.timeutil import now_ist

_table = None


def table():
    global _table
    if _table is None:
        _table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
    return _table


def _to_db(obj):
    return json.loads(json.dumps(obj), parse_float=Decimal)


def _from_db(obj):
    if isinstance(obj, list):
        return [_from_db(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _from_db(v) for k, v in obj.items()}
    if isinstance(obj, Decimal):
        return int(obj) if obj == obj.to_integral_value() else float(obj)
    return obj


# ---- profiles -------------------------------------------------------------

def put_elder(profile: dict) -> dict:
    item = {"pk": f"ELDER#{profile['id']}", "sk": "PROFILE", **profile}
    table().put_item(Item=_to_db(item))
    return profile


def get_elder(elder_id: str) -> dict | None:
    res = table().get_item(Key={"pk": f"ELDER#{elder_id}", "sk": "PROFILE"})
    item = res.get("Item")
    if not item:
        return None
    item = _from_db(item)
    item.pop("pk", None)
    item.pop("sk", None)
    return item


def list_elders() -> list[dict]:
    items, kwargs = [], {"FilterExpression": Attr("sk").eq("PROFILE")}
    while True:
        res = table().scan(**kwargs)
        items.extend(res.get("Items", []))
        if "LastEvaluatedKey" not in res:
            break
        kwargs["ExclusiveStartKey"] = res["LastEvaluatedKey"]
    out = []
    for it in _from_db(items):
        it.pop("pk", None)
        it.pop("sk", None)
        out.append(it)
    return out


# ---- events ---------------------------------------------------------------

def add_event(elder_id: str, kind: str, data: dict | None = None, ts: str | None = None) -> dict:
    ts = ts or now_ist().isoformat(timespec="seconds")
    # A short suffix keeps two events in the same second from overwriting each other.
    sk = f"EVT#{ts}#{uuid.uuid4().hex[:6]}"
    item = {"pk": f"ELDER#{elder_id}", "sk": sk, "type": kind, "ts": ts, "data": data or {}}
    table().put_item(Item=_to_db(item))
    return {"type": kind, "ts": ts, "data": data or {}}


def list_events(elder_id: str, since_iso: str | None = None, limit: int = 100) -> list[dict]:
    """Newest first."""
    cond = Key("pk").eq(f"ELDER#{elder_id}")
    cond &= Key("sk").gte(f"EVT#{since_iso}") if since_iso else Key("sk").begins_with("EVT#")
    res = table().query(KeyConditionExpression=cond, ScanIndexForward=False, Limit=limit)
    items = _from_db(res.get("Items", []))
    return [{"type": i["type"], "ts": i["ts"], "data": i.get("data", {})} for i in items if i["sk"].startswith("EVT#")]


def delete_events(elder_id: str) -> int:
    res = table().query(KeyConditionExpression=Key("pk").eq(f"ELDER#{elder_id}"))
    n = 0
    for it in res.get("Items", []):
        if it["sk"].startswith("EVT#"):
            table().delete_item(Key={"pk": it["pk"], "sk": it["sk"]})
            n += 1
    return n
