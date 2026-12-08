"""SAMPLE data for demos and development (USE_SAMPLE_DATA=1). Not real."""
from .common import distance_km, envelope

_WARN = [{
    "id": "sample-1", "type": "High wave alert", "severity": "orange",
    "message": "SAMPLE: High waves of 3-4 m expected. Avoid going to sea.",
    "center": [11.93, 79.83], "radius_km": 150,
}]
_PFZ = [
    {"name": "Sample PFZ A", "lat": 12.10, "lon": 80.05, "note": "SAMPLE advisory"},
    {"name": "Sample PFZ B", "lat": 11.70, "lon": 80.20, "note": "SAMPLE advisory"},
]


def hazards(lat, lon):
    out = []
    for w in _WARN:
        d = distance_km(lat, lon, *w["center"])
        if d <= w["radius_km"]:
            out.append({**w, "distance_km": round(d, 1)})
    return envelope("SAMPLE data", out, True)


def conditions(lat, lon):
    return envelope("SAMPLE data", {
        "wave_height_m": 1.8, "wave_period_s": 7.0, "swell_height_m": 1.2,
        "current_speed_ms": 0.4, "current_dir_deg": 90, "sea_surface_temp_c": 28.6,
        "wind_speed_kmph": 28, "wind_gust_kmph": 38, "wind_dir_deg": 60,
        "forecast_24h": {"max_wave_height_m": 2.2, "max_wind_gust_kmph": 45}, "caution": [],
    }, True)


def pfz(lat, lon):
    zones = []
    for z in _PFZ:
        d = distance_km(lat, lon, z["lat"], z["lon"])
        if d <= 300:
            zones.append({**z, "distance_km": round(d, 1)})
    zones.sort(key=lambda z: z["distance_km"])
    return envelope("SAMPLE data", zones, True)
