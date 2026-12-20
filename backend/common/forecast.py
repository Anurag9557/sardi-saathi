"""Tonight's forecast from Open-Meteo (free, no API key for non-commercial use).

"Tonight" means 18:00 today to 08:00 tomorrow, India time, which is the window
an elderly person actually sleeps through. That is more useful than the
calendar-day minimum.
"""

import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

from common.timeutil import IST, now_ist

OPEN_METEO = "https://api.open-meteo.com/v1/forecast"


def _synthetic(min_temp: float, reason: str) -> dict:
    """A forecast built from a chosen low, used for demos and when offline."""
    return {
        "min_temp": round(min_temp, 1),
        "feels_like_min": round(min_temp - 1.5, 1),
        "coldest_hour": "05:00",
        "wind_max_kmh": 6.0,
        "source": reason,
    }


def tonight(lat: float, lon: float, override_min_temp: float | None = None) -> dict:
    if override_min_temp is not None:
        return _synthetic(float(override_min_temp), "demo override")
    if os.environ.get("FORECAST_OFFLINE") == "1":
        return _synthetic(6.0, "offline sample")

    query = urllib.parse.urlencode(
        {
            "latitude": lat,
            "longitude": lon,
            "hourly": "temperature_2m,apparent_temperature,wind_speed_10m",
            "timezone": "Asia/Kolkata",
            "forecast_days": 2,
        }
    )
    with urllib.request.urlopen(f"{OPEN_METEO}?{query}", timeout=8) as resp:
        data = json.load(resp)

    hourly = data["hourly"]
    now = now_ist()
    start = now.replace(hour=18, minute=0, second=0, microsecond=0)
    if now.hour < 12:  # early morning: the night that is still going on
        start -= timedelta(days=1)
    end = start + timedelta(hours=14)

    rows = []
    for t, temp, feels, wind in zip(
        hourly["time"],
        hourly["temperature_2m"],
        hourly["apparent_temperature"],
        hourly["wind_speed_10m"],
    ):
        ts = datetime.fromisoformat(t).replace(tzinfo=IST)
        if start <= ts <= end and temp is not None:
            rows.append((ts, temp, feels, wind or 0))

    if not rows:
        raise ValueError("Open-Meteo returned no hours for tonight")

    coldest = min(rows, key=lambda r: r[1])
    return {
        "min_temp": round(coldest[1], 1),
        "feels_like_min": round(min(r[2] for r in rows if r[2] is not None), 1),
        "coldest_hour": coldest[0].strftime("%H:%M"),
        "wind_max_kmh": round(max(r[3] for r in rows), 1),
        "source": "open-meteo",
    }
