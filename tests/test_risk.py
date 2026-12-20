from common.risk import assess


def test_imd_thresholds():
    assert assess(1.5, 0.0, "none").level == "SEVERE"
    assert assess(2.0, 1.0, "none").level == "SEVERE"
    assert assess(3.9, 3.0, "none").level == "HIGH"
    assert assess(4.0, 3.0, "none").level == "HIGH"
    assert assess(8.0, 7.0, "none").level == "MODERATE"
    assert assess(10.0, 9.0, "none").level == "MODERATE"
    assert assess(12.0, 11.0, "none").level == "LOW"


def test_feels_like_raises_level():
    r = assess(6.0, 1.5, "none")
    assert r.level == "HIGH"
    assert any("feel like" in x for x in r.reasons)


def test_carbon_monoxide_warning_only_when_cold_and_fuel_heating():
    assert assess(5.0, 4.0, "angithi").co_warning is True
    assert assess(5.0, 4.0, "electric").co_warning is False
    assert assess(14.0, 13.0, "angithi").co_warning is False


def test_to_dict_has_labels_and_escalation():
    d = assess(3.0, 2.5, "angithi").to_dict()
    assert d["label"]["hi"] == "कड़ाके की ठंड"
    assert d["escalation"] == {"remind_after_min": 0, "alert_family_after_min": 45}
