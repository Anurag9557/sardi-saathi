"""The evening agent, built with Strands Agents (AWS open source) on Amazon Bedrock.

The agent gathers tonight's facts through tools, then writes one short, warm
message in Hindi for the person and one line for the family. It cannot change
the danger level: that comes from common.risk. If the model fails or never
calls save_brief, a fixed message is used, so a cold night is never missed.
"""

import logging
import os

from common import forecast, messages, risk, store
from common.timeutil import pretty

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are Sardi Saathi, a calm and caring winter companion for an elderly person who lives alone in north India.
Every evening you prepare ONE short message about tonight.

Steps:
1. Call get_tonight_forecast.
2. Call assess_cold_risk. Its level is final: never raise or lower it, and never invent numbers.
3. You may call get_recent_checkins to see how they have been.
4. Call save_brief exactly once, then stop.

message_hi rules:
- Simple spoken Hindi in Devanagari, the way a loving grandchild would talk. Address them by name with "जी".
- At most 3 short sentences and about 45 words. Say tonight's low as a whole number with °C.
- At most two concrete actions.
- If co_warning is true, one action MUST be about the angithi or heater: never sleep with it burning in a closed room, put it out and take it outside before sleeping, keep a window slightly open.
- If the level is LOW, keep it light and reassuring, with no warnings.
- End with a reminder to press 'मैं ठीक हूँ' in the morning.

message_en: the same message in plain English, for the family.
family_note: one sentence for the family about tonight's risk and what Sardi Saathi will watch for."""


def compose(elder: dict, override_min_temp: float | None = None) -> dict:
    """Run the agent for one person. Returns the brief to store."""
    facts: dict = {}
    saved: dict = {}

    def _forecast() -> dict:
        if "forecast" not in facts:
            facts["forecast"] = forecast.tonight(elder["lat"], elder["lon"], override_min_temp)
        return facts["forecast"]

    def _risk() -> dict:
        if "risk" not in facts:
            f = _forecast()
            facts["risk"] = risk.assess(f["min_temp"], f.get("feels_like_min"), elder.get("heating", "none")).to_dict()
        return facts["risk"]

    # Always compute the facts first: the fallback needs them too.
    _risk()

    composed_by = "fallback"
    try:
        if os.environ.get("AGENT_DISABLED") == "1":
            raise RuntimeError("agent disabled (local run without Bedrock)")
        from strands import Agent, tool
        from strands.models import BedrockModel

        @tool
        def get_tonight_forecast() -> dict:
            """Tonight's forecast (18:00 to 08:00) for where the person lives: low in °C, feels-like low, coldest hour, wind."""
            return {**_forecast(), "city": elder.get("city")}

        @tool
        def assess_cold_risk() -> dict:
            """The fixed danger level for tonight based on IMD cold-wave rules, the reasons, and whether to warn about carbon monoxide (co_warning)."""
            r = _risk()
            return {"level": r["level"], "min_temp": r["min_temp"], "co_warning": r["co_warning"], "reasons": r["reasons"]}

        @tool
        def get_recent_checkins() -> list:
            """Times of the person's last few morning check-ins."""
            events = store.list_events(elder["id"], limit=40)
            return [pretty(e["ts"]) for e in events if e["type"] == "CHECKIN"][:3]

        @tool
        def save_brief(message_hi: str, message_en: str, family_note: str) -> str:
            """Save tonight's message. Call this exactly once at the end.

            Args:
                message_hi: The message for the person, in Hindi (Devanagari).
                message_en: The same message in English.
                family_note: One sentence for the family.
            """
            saved.update(message_hi=message_hi.strip(), message_en=message_en.strip(), family_note=family_note.strip())
            return "saved"

        model = BedrockModel(
            model_id=os.environ.get("MODEL_ID", "apac.amazon.nova-lite-v1:0"),
            region_name=os.environ.get("BEDROCK_REGION") or None,
            temperature=0.4,
            max_tokens=900,
        )
        agent = Agent(
            model=model,
            tools=[get_tonight_forecast, assess_cold_risk, get_recent_checkins, save_brief],
            system_prompt=SYSTEM_PROMPT,
            callback_handler=None,
        )
        agent(
            f"Prepare tonight's message for {elder['name']} ({elder.get('city')}). "
            f"Heating: {elder.get('heating', 'none')}. Language: Hindi."
        )
        if saved.get("message_hi"):
            composed_by = f"agent:{model.get_config().get('model_id')}"
    except Exception as err:  # model unavailable, throttled, no credentials...
        if os.environ.get("AGENT_DISABLED") == "1":
            log.info("Agent disabled; using the fixed message")
        else:
            log.exception("Agent failed (%s); using the fixed message", err)

    if not saved.get("message_hi"):
        saved = messages.fallback_brief(elder, facts["risk"])

    return {**saved, "risk": facts["risk"], "forecast": facts["forecast"], "composed_by": composed_by}
