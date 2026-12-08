"""Sea state and wind from Open-Meteo (https://open-meteo.com).

Free for non-commercial use; data is CC BY 4.0, so the app must show
attribution and must stay free of ads and subscriptions. Values are MODEL
output, not observations, and are unreliable close to the coast.
"""
import math

from . import common
from .http import get_json

MARINE_URL = "https://marine-api.open-meteo.com/v1/marine"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
SOURCE = "Open-Meteo.com (model data)"

_MARINE_NOW = ("wave_height,wave_period,swell_wave_height,"
               "ocean_current_velocity,ocean_current_direction,sea_surface_temperature")
_UNIT_TO_MS = {"km/h": 1 / 3.6, "m/s": 1.0, "kn": 0.514444, "mp/h": 0.44704}


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def _round(v, n=1):
    return None if v is None else round(v, n)


def _to_ms(v, unit):
    v = _num(v)
    f = _UNIT_TO_MS.get(unit)
    return None if v is None or f is None else v * f


def _max_next_24h(block, key, now_str):
    """Max of an hourly series over the 24 hours starting at the current hour."""
    if not block or key not in block or "time" not in block:
        return None
    hour = (now_str or "")[:13]
    vals = [_num(v) for t, v in zip(block["time"], block[key]) if t[:13] >= hour][:24]
    vals = [v for v in vals if v is not None]
    return max(vals) if vals else None


def _utc(t):
    return t + "+00:00" if t and "+" not in t and not t.endswith("Z") else t


def get_ocean_conditions(lat, lon):
    la, lo = round(lat, 1), round(lon, 1)  # ~11 km cache cell
    marine = wind = None
    notices = []
    try:
        marine = get_json(MARINE_URL, {
            "latitude": la, "longitude": lo, "timezone": "UTC", "forecast_days": 2,
            "current": _MARINE_NOW, "hourly": "wave_height",
        }, ttl=900)
    except Exception:
        notices.append("Sea data (waves, currents, temperature) could not be loaded.")
    try:
        wind = get_json(FORECAST_URL, {
            "latitude": la, "longitude": lo, "timezone": "UTC", "forecast_days": 2,
            "wind_speed_unit": "kmh",
            "current": "wind_speed_10m,wind_gusts_10m,wind_direction_10m",
            "hourly": "wind_gusts_10m",
        }, ttl=900)
    except Exception:
        notices.append("Wind data could not be loaded.")
    if marine is None and wind is None:
        raise RuntimeError("Open-Meteo unreachable")

    mc = (marine or {}).get("current") or {}
    mu = (marine or {}).get("current_units") or {}
    wc = (wind or {}).get("current") or {}
    data = {
        "wave_height_m": _round(_num(mc.get("wave_height"))),
        "wave_period_s": _round(_num(mc.get("wave_period"))),
        "swell_height_m": _round(_num(mc.get("swell_wave_height"))),
        "current_speed_ms": _round(_to_ms(mc.get("ocean_current_velocity"),
                                          mu.get("ocean_current_velocity")), 2),
        "current_dir_deg": _round(_num(mc.get("ocean_current_direction")), 0),
        "sea_surface_temp_c": _round(_num(mc.get("sea_surface_temperature"))),
        "wind_speed_kmph": _round(_num(wc.get("wind_speed_10m")), 0),
        "wind_gust_kmph": _round(_num(wc.get("wind_gusts_10m")), 0),
        "wind_dir_deg": _round(_num(wc.get("wind_direction_10m")), 0),
    }
    f24 = {
        "max_wave_height_m": _round(_max_next_24h((marine or {}).get("hourly"), "wave_height",
                                                  mc.get("time"))),
        "max_wind_gust_kmph": _round(_max_next_24h((wind or {}).get("hourly"), "wind_gusts_10m",
                                                   wc.get("time")), 0),
    }
    data["forecast_24h"] = f24

    if marine is not None and all(data[k] is None for k in ("wave_height_m", "sea_surface_temp_c")):
        notices.append("No sea-state data for this position (too close to land or outside model "
                       "coverage).")

    caution = []
    w = max([v for v in (data["wave_height_m"], f24["max_wave_height_m"]) if v is not None], default=None)
    g = max([v for v in (data["wind_gust_kmph"], f24["max_wind_gust_kmph"]) if v is not None], default=None)
    if w is not None and w >= common.WAVE_CAUTION_M:
        caution.append(f"Model shows waves up to {w} m in the next 24 hours.")
    if g is not None and g >= common.GUST_CAUTION_KMPH:
        caution.append(f"Model shows wind gusts up to {int(g)} km/h in the next 24 hours.")
    data["caution"] = caution
    if caution:
        notices.append("Caution notes come from model forecasts, not an official warning. "
                       "Check IMD and INCOIS before going to sea.")

    observed = _utc(mc.get("time") or wc.get("time"))
    return common.envelope(SOURCE, data, observed=observed, notices=notices)
