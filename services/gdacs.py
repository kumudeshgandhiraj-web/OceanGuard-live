"""Tropical cyclone alerts from GDACS (Global Disaster Alert and Coordination
System, UN / European Commission). GDACS compiles cyclone information from
national and regional agencies. It is NOT the India Meteorological Department,
and the point shown is a reference point for the event, not an exact position.
Always follow IMD cyclone warnings.
"""
from datetime import datetime, timedelta, timezone

from . import common
from .http import get_json

URL = "https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH"
SOURCE = "GDACS (UN/EC) - cyclone alerts compiled from agency data"
_RANK = {"red": 0, "orange": 1, "green": 2}


def _parse(ts):
    try:
        return datetime.fromisoformat(ts).replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _fetch(now):
    params = {
        "eventlist": "TC",
        "fromdate": (now - timedelta(days=10)).strftime("%Y-%m-%d"),
        "todate": now.strftime("%Y-%m-%d"),
        "alertlevel": "Green;Orange;Red",
    }
    try:
        return get_json(URL, params, timeout=15, ttl=600)
    except Exception:
        return get_json(URL, None, timeout=15, ttl=600)  # retry without filters


def _is_active(p, now):
    if str(p.get("iscurrent", "")).lower() == "true":
        return True
    end = _parse(p.get("todate"))
    return bool(end and timedelta(0) <= now - end < timedelta(hours=48))


def get_cyclone_alerts(lat, lon, now=None):
    now = now or datetime.now(timezone.utc)
    gj = _fetch(now)
    alerts = []
    for f in gj.get("features") or []:
        p = f.get("properties") or {}
        g = f.get("geometry") or {}
        if p.get("eventtype") != "TC" or g.get("type") != "Point" or not _is_active(p, now):
            continue
        try:
            clon, clat = float(g["coordinates"][0]), float(g["coordinates"][1])  # lon, lat
        except Exception:
            continue
        d = common.distance_km(lat, lon, clat, clon)
        if d > common.CYCLONE_RADIUS_KM:
            continue
        level = str(p.get("alertlevel", "")).lower()
        sev = (p.get("severitydata") or {}).get("severitytext") or ""
        report = (p.get("url") or {}).get("report") if isinstance(p.get("url"), dict) else None
        alerts.append({
            "id": str(p.get("eventid", "")),
            "type": "Tropical cyclone",
            "name": p.get("eventname") or p.get("name") or "Tropical cyclone",
            "severity": level if level in _RANK else "green",
            "message": f"GDACS alert level {p.get('alertlevel', '?')}. {sev}".strip(),
            "center": [clat, clon],
            "radius_km": None,
            "distance_km": round(d, 0),
            "from": p.get("fromdate"),
            "to": p.get("todate"),
            "report": report if isinstance(report, str) and report.startswith("https://www.gdacs.org/") else None,
        })
    alerts.sort(key=lambda a: (_RANK.get(a["severity"], 2), a["distance_km"]))
    notices = [
        "Shows major tropical cyclones from GDACS only. Local IMD warnings (high waves, "
        "strong winds, cyclone bulletins) are NOT connected yet. Check IMD and INCOIS.",
        "Cyclone distance is approximate (event reference point).",
    ]
    return common.envelope(SOURCE, alerts, notices=notices)
