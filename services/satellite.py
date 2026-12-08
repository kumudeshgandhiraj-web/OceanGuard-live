"""Satellite gateway: builds a compact bulletin for a position.

Runs on the server (or a shore-side relay). Whatever carries the text to the
boat (satellite messaging service, SMS) is outside this module; it only
produces the bulletin string. Needs an authorized service for delivery.
"""
import time

from . import data, satcodec

_SEV_RANK = {"red": 0, "orange": 1, "yellow": 2, "green": 3}


def make_bulletin(lat, lon, now=None):
    now = int(now if now is not None else time.time())
    is_sample = False
    hazards, hazards_ok = [], True
    cond, pfz, pfz_ok = None, [], True

    try:
        r = data.hazards(lat, lon)
        is_sample |= r["is_sample"]
        ws = sorted(r["data"], key=lambda w: (_SEV_RANK.get(w["severity"], 0), w.get("distance_km", 0)))
        hazards = [{"label": w["type"], "severity": w["severity"], "lat": w["center"][0],
                    "lon": w["center"][1], "radius_km": w.get("radius_km") or 0} for w in ws]
    except Exception:
        hazards_ok = False

    try:
        r = data.conditions(lat, lon)
        is_sample |= r["is_sample"]
        c = r["data"]
        cond = {k: c.get(k) for k in ("wave_height_m", "wind_speed_kmph",
                                      "current_speed_ms", "sea_surface_temp_c")}
        if all(v is None for v in cond.values()):
            cond = None
    except Exception:
        cond = None

    try:
        r = data.pfz(lat, lon)
        is_sample |= r["is_sample"]
        if r["status"] != "ok":
            pfz_ok = False
        else:
            pfz = r["data"]
    except Exception:
        pfz_ok = False

    payload = satcodec.encode({
        "lat": lat, "lon": lon, "issued": now, "is_sample": is_sample,
        "hazards_ok": hazards_ok, "pfz_ok": pfz_ok,
        "hazards": hazards, "conditions": cond, "pfz": pfz,
    })
    return {
        "payload": payload,
        "length_chars": len(payload),
        "issued": now,
        "is_sample": is_sample,
        "truncated_hazards": max(0, len(hazards) - satcodec.MAX_HAZARDS),
    }
