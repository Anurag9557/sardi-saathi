"""Cold-risk rules and the escalation policy.

The danger level is decided here, by fixed rules, never by the language model.
The model only turns the decision into warm words. Thresholds follow the India
Meteorological Department (IMD) criteria for plains stations:

* cold-wave conditions are considered once the minimum is 10 C or lower
* cold wave: actual minimum <= 4 C
* severe cold wave: actual minimum <= 2 C
"""

from dataclasses import asdict, dataclass, field

LEVELS = ["LOW", "MODERATE", "HIGH", "SEVERE"]

# Heating that burns fuel indoors and can build up carbon monoxide.
COMBUSTION_HEATING = {"angithi", "coal", "wood", "kerosene", "gas"}

LEVEL_LABELS = {
    "LOW": {"hi": "मौसम ठीक", "en": "Mild night"},
    "MODERATE": {"hi": "ठंड", "en": "Cold night"},
    "HIGH": {"hi": "कड़ाके की ठंड", "en": "Cold wave"},
    "SEVERE": {"hi": "बहुत ज़्यादा ठंड", "en": "Severe cold wave"},
}

# Minutes after the person's usual wake-up time (wake_by) at which we
# (1) gently remind them and (2) tell the family. Colder night -> sooner.
ESCALATION_MINUTES = {
    "SEVERE": (0, 30),
    "HIGH": (0, 45),
    "MODERATE": (30, 90),
    "LOW": (60, 180),
}


@dataclass
class Risk:
    level: str
    min_temp: float
    feels_like_min: float | None
    co_warning: bool
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["label"] = LEVEL_LABELS[self.level]
        d["escalation"] = {
            "remind_after_min": ESCALATION_MINUTES[self.level][0],
            "alert_family_after_min": ESCALATION_MINUTES[self.level][1],
        }
        return d


def _bump(level: str) -> str:
    return LEVELS[min(LEVELS.index(level) + 1, len(LEVELS) - 1)]


def assess(min_temp: float, feels_like_min: float | None, heating: str) -> Risk:
    reasons: list[str] = []
    t = round(min_temp, 1)

    if t <= 2:
        level = "SEVERE"
        reasons.append(f"Low of {t}°C is at or below 2°C, IMD's severe cold wave mark for the plains")
    elif t <= 4:
        level = "HIGH"
        reasons.append(f"Low of {t}°C is at or below 4°C, IMD's cold wave mark for the plains")
    elif t <= 10:
        level = "MODERATE"
        reasons.append(f"Low of {t}°C is 10°C or below, where IMD starts to consider cold-wave conditions")
    else:
        level = "LOW"
        reasons.append(f"Low of {t}°C is above 10°C")

    # Wind and humidity can make a night feel much colder than the thermometer.
    if feels_like_min is not None and feels_like_min <= 2 and level in ("LOW", "MODERATE"):
        level = _bump(level)
        reasons.append(f"It will feel like {round(feels_like_min, 1)}°C, so the level was raised one step")

    co_warning = heating.lower() in COMBUSTION_HEATING and level != "LOW"
    if co_warning:
        reasons.append(
            f"Heats with {heating}: burning it in a closed room can build up carbon monoxide overnight"
        )

    return Risk(level=level, min_temp=t, feels_like_min=feels_like_min, co_warning=co_warning, reasons=reasons)
