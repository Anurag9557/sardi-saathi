"""Checks the Strands agent path without calling Bedrock: a stand-in Agent calls
the real tools in the order the system prompt asks for."""

import strands

from common import brief_agent

ELDER = {"id": "kamla", "name": "कमला", "name_en": "Kamla", "city": "Varanasi", "lat": 25.3, "lon": 82.9, "heating": "angithi"}


class FakeAgent:
    calls = []

    def __init__(self, model=None, tools=None, system_prompt=None, callback_handler=None):
        self.tools = {t.tool_name: t for t in tools}
        assert "save_brief" in system_prompt

    def __call__(self, prompt):
        f = self.tools["get_tonight_forecast"]()
        r = self.tools["assess_cold_risk"]()
        FakeAgent.calls.append((f, r))
        self.tools["save_brief"](
            message_hi=f"कमला जी, आज रात {round(r['min_temp'])}°C है। अंगीठी बुझाकर सोइए।",
            message_en="Kamla ji, tonight is cold. Put the angithi out before sleeping.",
            family_note="Cold wave tonight.",
        )
        return "done"


def test_agent_tools_are_wired(aws, monkeypatch):
    monkeypatch.delenv("AGENT_DISABLED")
    monkeypatch.setattr(strands, "Agent", FakeAgent)
    out = brief_agent.compose(ELDER, override_min_temp=3.0)
    assert out["composed_by"].startswith("agent:")
    assert out["risk"]["level"] == "HIGH"
    assert out["message_hi"].startswith("कमला जी")
    f, r = FakeAgent.calls[-1]
    assert f["city"] == "Varanasi" and r["co_warning"] is True


def test_agent_that_never_saves_falls_back(aws, monkeypatch):
    class Lazy(FakeAgent):
        def __call__(self, prompt):
            return "I forgot to save"

    monkeypatch.delenv("AGENT_DISABLED")
    monkeypatch.setattr(strands, "Agent", Lazy)
    out = brief_agent.compose(ELDER, override_min_temp=1.0)
    assert out["composed_by"] == "fallback"
    assert out["risk"]["level"] == "SEVERE"
    assert "अंगीठी" in out["message_hi"]
