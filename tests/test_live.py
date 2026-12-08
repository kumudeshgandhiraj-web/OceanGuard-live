"""Tests for the live adapters using canned responses (no network).
Run: python tests/test_live.py   (or pytest tests)"""
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from services import common, gdacs, http, openmeteo, satcodec  # noqa: E402
from services import data as data_layer  # noqa: E402
from services.satellite import make_bulletin  # noqa: E402

NOW = datetime(2026, 12, 8, 4, 30, tzinfo=timezone.utc)
HOURS = [f"2026-12-08T{h:02d}:00" for h in range(24)] + [f"2026-12-09T{h:02d}:00" for h in range(24)]


def marine_ok():
    return {
        "current_units": {"ocean_current_velocity": "km/h", "wave_height": "m"},
        "current": {"time": "2026-12-08T04:00", "wave_height": 1.84, "wave_period": 7.2,
                    "swell_wave_height": 1.3, "ocean_current_velocity": 1.8,
                    "ocean_current_direction": 95, "sea_surface_temperature": 28.64},
        "hourly": {"time": HOURS, "wave_height": [1.0] * 10 + [3.1] + [1.0] * 37},
    }


def wind_ok():
    return {
        "current": {"time": "2026-12-08T04:00", "wind_speed_10m": 27.6, "wind_gusts_10m": 41.0,
                    "wind_direction_10m": 60},
        "hourly": {"time": HOURS, "wind_gusts_10m": [30.0] * 12 + [62.0] + [30.0] * 35},
    }


def fake(responses):
    """responses: substring of URL -> dict, or Exception"""
    def _open(url, timeout):
        import json
        for key, r in responses.items():
            if key in url:
                if isinstance(r, Exception):
                    raise r
                return json.dumps(r).encode()
        raise OSError("unexpected url " + url)
    http._open = _open
    http.clear_cache()


def test_conditions_parse_and_units():
    fake({"marine-api": marine_ok(), "api.open-meteo": wind_ok()})
    r = openmeteo.get_ocean_conditions(11.93, 79.83)
    d = r["data"]
    assert d["wave_height_m"] == 1.8 and d["sea_surface_temp_c"] == 28.6
    assert d["current_speed_ms"] == 0.5            # 1.8 km/h -> 0.5 m/s
    assert d["wind_speed_kmph"] == 28 and d["wind_gust_kmph"] == 41
    assert d["forecast_24h"]["max_wave_height_m"] == 3.1   # hour 10 is after 04:00
    assert d["forecast_24h"]["max_wind_gust_kmph"] == 62
    assert len(d["caution"]) == 2 and r["observed"] == "2026-12-08T04:00+00:00"
    assert not r["is_sample"]


def test_forecast_ignores_past_hours():
    m = marine_ok()
    m["hourly"]["wave_height"][2] = 9.9            # 02:00, already past at 04:00
    fake({"marine-api": m, "api.open-meteo": wind_ok()})
    assert openmeteo.get_ocean_conditions(11.9, 79.8)["data"]["forecast_24h"]["max_wave_height_m"] == 3.1


def test_unknown_current_unit_is_not_guessed():
    m = marine_ok()
    m["current_units"]["ocean_current_velocity"] = "furlongs/fortnight"
    fake({"marine-api": m, "api.open-meteo": wind_ok()})
    assert openmeteo.get_ocean_conditions(11.9, 79.8)["data"]["current_speed_ms"] is None


def test_land_has_no_sea_data_and_says_so():
    m = {"current_units": {}, "current": {"time": "2026-12-08T04:00", "wave_height": None,
         "sea_surface_temperature": None, "ocean_current_velocity": None}, "hourly": {"time": HOURS, "wave_height": [None] * 48}}
    fake({"marine-api": m, "api.open-meteo": wind_ok()})
    r = openmeteo.get_ocean_conditions(20.0, 78.0)
    assert r["data"]["wave_height_m"] is None
    assert any("No sea-state data" in n for n in r["notices"])


def test_partial_failure_is_reported():
    fake({"marine-api": OSError("down"), "api.open-meteo": wind_ok()})
    r = openmeteo.get_ocean_conditions(11.9, 79.8)
    assert r["data"]["wind_speed_kmph"] == 28 and r["data"]["wave_height_m"] is None
    assert any("could not be loaded" in n for n in r["notices"])


def test_total_failure_raises():
    fake({"marine-api": OSError("down"), "api.open-meteo": OSError("down")})
    try:
        openmeteo.get_ocean_conditions(11.9, 79.8)
        assert False, "should raise"
    except RuntimeError:
        pass


def feature(eid, name, lon, lat, level, current, todate="2026-12-10T00:00:00", etype="TC"):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": {"eventtype": etype, "eventid": eid, "eventname": name,
                           "alertlevel": level, "iscurrent": current, "fromdate": "2026-12-05T00:00:00",
                           "todate": todate, "severitydata": {"severitytext": "Tropical Storm (90 km/h)"},
                           "url": {"report": f"https://www.gdacs.org/report.aspx?eventid={eid}"}}}


def test_gdacs_filters_and_orders():
    gj = {"type": "FeatureCollection", "features": [
        feature(1, "NEAR-26", 82.0, 13.0, "Orange", "true"),           # ~230 km from Puducherry
        feature(2, "FAR-26", -84.0, 37.5, "Red", "true"),              # other side of the world
        feature(3, "OLD-26", 81.0, 12.0, "Red", "false", "2026-10-01T00:00:00"),
        feature(4, "FLOOD", 80.0, 12.0, "Red", "true", etype="FL"),
        feature(5, "CLOSE-26", 80.5, 12.0, "Green", "true"),
    ]}
    fake({"gdacs.org": gj})
    r = gdacs.get_cyclone_alerts(11.93, 79.83, now=NOW)
    names = [a["name"] for a in r["data"]]
    assert names == ["NEAR-26", "CLOSE-26"], names                     # orange before green; others excluded
    assert r["data"][0]["center"] == [13.0, 82.0]                       # [lat, lon] after swapping GeoJSON order
    assert r["data"][0]["report"].startswith("https://www.gdacs.org/")
    assert any("IMD" in n for n in r["notices"])


def test_gdacs_rejects_non_gdacs_report_links():
    f = feature(1, "X", 80.0, 12.0, "Red", "true")
    f["properties"]["url"]["report"] = "https://evil.example/phish"
    fake({"gdacs.org": {"features": [f]}})
    assert gdacs.get_cyclone_alerts(12, 80, now=NOW)["data"][0]["report"] is None


def test_gdacs_retries_without_filters():
    calls = []
    import json

    def _open(url, timeout):
        calls.append(url)
        if "eventlist=TC" in url:
            raise OSError("400")
        return json.dumps({"features": [feature(1, "N", 80.5, 12.0, "Red", "true")]}).encode()
    http._open = _open
    http.clear_cache()
    assert len(gdacs.get_cyclone_alerts(12, 80, now=NOW)["data"]) == 1 and len(calls) == 2


def test_pfz_not_connected_is_explicit():
    common.USE_SAMPLE_DATA = False
    r = data_layer.pfz(11.9, 79.8)
    assert r["status"] == "not_connected" and r["data"] == [] and not r["is_sample"]


def test_bulletin_live_marks_missing_sources():
    common.USE_SAMPLE_DATA = False
    fake({"gdacs.org": {"features": [feature(1, "NEAR-26", 82.0, 13.0, "Red", "true")]},
          "marine-api": marine_ok(), "api.open-meteo": wind_ok()})
    b = make_bulletin(11.93, 79.83, now=int(NOW.timestamp()))
    d = satcodec.decode(b["payload"])
    assert d["ok"] and not d["is_sample"] and d["hazards_ok"]
    assert d["hazards"][0]["severity"] == "red" and d["hazards"][0]["radius_km"] == 0
    assert d["conditions"]["wave_height_m"] == 1.8
    assert d["pfz_ok"] is False                         # PFZ not connected -> "could not check"


def test_bulletin_when_gdacs_down_is_not_clear():
    common.USE_SAMPLE_DATA = False
    fake({"gdacs.org": OSError("down"), "marine-api": marine_ok(), "api.open-meteo": wind_ok()})
    d = satcodec.decode(make_bulletin(11.93, 79.83)["payload"])
    assert d["ok"] and d["hazards_ok"] is False and d["hazards"] == []


def test_missing_values_survive_codec():
    base = {"lat": 11.9, "lon": 79.8, "issued": 1_800_000_000, "is_sample": False, "hazards_ok": True,
            "pfz_ok": False, "hazards": [], "pfz": [],
            "conditions": {"wave_height_m": None, "wind_speed_kmph": 28, "current_speed_ms": None,
                           "sea_surface_temp_c": None}}
    c = satcodec.decode(satcodec.encode(base))["conditions"]
    assert c == {"wave_height_m": None, "wind_speed_kmph": 28, "current_speed_ms": None,
                 "sea_surface_temp_c": None}


def test_api_returns_502_when_source_down_and_never_fakes():
    common.USE_SAMPLE_DATA = False
    fake({"gdacs.org": OSError("down"), "marine-api": OSError("down"), "api.open-meteo": OSError("down")})
    from app import app
    c = app.test_client()
    assert c.get("/api/hazards?lat=11.9&lon=79.8").status_code == 502
    assert c.get("/api/conditions?lat=11.9&lon=79.8").status_code == 502
    assert c.get("/api/pfz?lat=11.9&lon=79.8").status_code == 200   # explicit not_connected
    assert c.get("/api/hazards").status_code == 400


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
