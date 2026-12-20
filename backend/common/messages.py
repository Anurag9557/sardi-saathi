"""Fixed wording, used for reminders and alerts, and as the fallback brief if
the model cannot be reached. Safety messages must never depend on the model."""

from common.timeutil import pretty

MORNING_HI = "कल सुबह उठकर 'मैं ठीक हूँ' दबाना न भूलें।"
MORNING_EN = "Please press 'I'm fine' when you wake up."


def _names(elder: dict) -> tuple[str, str]:
    return elder["name"], elder.get("name_en") or elder["name"]


def fallback_brief(elder: dict, risk: dict) -> dict:
    name, name_en = _names(elder)
    t = round(risk["min_temp"])
    level, co = risk["level"], risk["co_warning"]

    if level in ("SEVERE", "HIGH"):
        hi = f"{name} जी, आज रात कड़ाके की ठंड है, तापमान {t}°C तक गिरेगा।"
        en = f"{name_en} ji, tonight is bitterly cold, down to {t}°C."
        if co:
            hi += " अंगीठी जलाकर बंद कमरे में बिल्कुल न सोएँ, सोने से पहले उसे बुझाकर बाहर रख दें।"
            en += " Never sleep in a closed room with the angithi lit; put it out and take it outside before bed."
        else:
            hi += " टोपी, मोज़े पहनें और दो कंबल ओढ़कर सोएँ।"
            en += " Wear a cap and socks and sleep under two blankets."
    elif level == "MODERATE":
        hi = f"{name} जी, आज रात ठंड रहेगी, लगभग {t}°C।"
        en = f"{name_en} ji, it will be cold tonight, about {t}°C."
        if co:
            hi += " अंगीठी हो तो खिड़की थोड़ी खुली रखें और सोने से पहले बुझा दें।"
            en += " If you use the angithi, keep a window slightly open and put it out before sleeping."
        else:
            hi += " गरम कपड़े पहनकर सोइए।"
            en += " Sleep in warm clothes."
    else:
        hi = f"{name} जी, आज रात मौसम ठीक है, लगभग {t}°C। आराम से सोइए।"
        en = f"{name_en} ji, a mild night tonight, about {t}°C. Sleep well."

    family = {
        "SEVERE": f"Severe cold wave tonight ({t}°C). We will remind {name_en} at wake-up and alert you 30 minutes later if there is no check-in.",
        "HIGH": f"Cold wave tonight ({t}°C). We will remind {name_en} at wake-up and alert you 45 minutes later if needed.",
        "MODERATE": f"Cold night ({t}°C). Normal watch: a reminder 30 min after wake-up, an alert only after 90 min.",
        "LOW": f"Mild night ({t}°C). Nothing for you to do.",
    }[level]
    if co:
        family += f" {name_en} heats with fuel indoors, so tonight's message includes a ventilation warning."

    return {"message_hi": f"{hi} {MORNING_HI}", "message_en": f"{en} {MORNING_EN}", "family_note": family}


def bedtime(elder: dict) -> dict:
    name, name_en = _names(elder)
    return {
        "message_hi": f"{name} जी, सोने का समय हो गया। अंगीठी बुझाकर कमरे से बाहर रख दें और खिड़की थोड़ी खुली रखें।",
        "message_en": f"{name_en} ji, it's bedtime. Put the angithi out, take it outside, and leave a window slightly open.",
    }


def nudge(elder: dict) -> dict:
    name, name_en = _names(elder)
    return {
        "message_hi": f"सुप्रभात {name} जी! क्या आप ठीक हैं? कृपया 'मैं ठीक हूँ' दबाइए।",
        "message_en": f"Good morning {name_en} ji! Are you alright? Please press 'I'm fine'.",
    }


def family_alert(elder: dict, risk: dict, last_checkin: str | None, nudged_at: str | None) -> tuple[str, str]:
    _, name = _names(elder)
    subject = f"Sardi Saathi: {name} hasn't checked in this morning"
    body = (
        f"{name} has not pressed 'I'm fine' this morning.\n\n"
        f"Last night: {risk.get('label', {}).get('en', risk['level'])}, low of {risk['min_temp']}°C.\n"
        f"Last check-in: {pretty(last_checkin)}.\n"
        f"We reminded {name} at {pretty(nudged_at)} and got no answer.\n\n"
        f"Please call her now, or ask a neighbour to look in."
    )
    if risk.get("co_warning"):
        body += f"\n\n{name} heats with fuel indoors. If no one answers, treat this as urgent."
    return subject, body


def all_clear(elder: dict, checkin_ts: str) -> tuple[str, str]:
    _, name = _names(elder)
    return (
        f"Sardi Saathi: {name} is fine",
        f"{name} checked in at {pretty(checkin_ts)}. All is well, no action needed.",
    )
