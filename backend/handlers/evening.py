"""Runs at 18:00 IST (EventBridge Scheduler): one brief per person."""

import logging

from common import brief_agent, store

log = logging.getLogger()
log.setLevel(logging.INFO)


def run_for(elder: dict, override_min_temp: float | None = None) -> dict:
    brief = brief_agent.compose(elder, override_min_temp)
    return store.add_event(elder["id"], "BRIEF", brief)


def handler(event, context):
    results = []
    for elder in store.list_elders():
        try:
            evt = run_for(elder)
            results.append({"id": elder["id"], "level": evt["data"]["risk"]["level"], "by": evt["data"]["composed_by"]})
        except Exception:
            log.exception("Brief failed for %s", elder.get("id"))
            results.append({"id": elder.get("id"), "error": True})
    log.info("Evening briefs: %s", results)
    return {"briefs": results}
