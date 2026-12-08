"""Run: python -m pytest tests  (or: python tests/test_satcodec.py)"""
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from services import satcodec  # noqa: E402
from services.satellite import make_bulletin  # noqa: E402

BASE = {
    "lat": 11.93, "lon": 79.83, "issued": 1_800_000_000, "is_sample": True,
    "hazards_ok": True, "pfz_ok": True,
    "hazards": [
        {"label": "Cyclone warning", "severity": "red", "lat": 12.5, "lon": 81.0, "radius_km": 300},
        {"label": "High wave alert", "severity": "orange", "lat": 11.93, "lon": 79.83, "radius_km": 150},
    ],
    "conditions": {"wave_height_m": 1.8, "wind_speed_kmph": 28, "current_speed_ms": 0.4,
                   "sea_surface_temp_c": 28.6},
    "pfz": [{"lat": 12.10, "lon": 80.05}, {"lat": 11.70, "lon": 80.20}],
}


def test_roundtrip():
    d = satcodec.decode(satcodec.encode(BASE))
    assert d["ok"] and d["is_sample"] and d["hazards_ok"] and d["pfz_ok"]
    assert d["issued"] == 1_800_000_000 // 60 * 60
    assert abs(d["lat"] - 11.93) < 0.01 and abs(d["lon"] - 79.83) < 0.01
    assert [h["label"] for h in d["hazards"]] == ["Cyclone", "High wave"]
    assert d["hazards"][0]["severity"] == "red" and d["hazards"][0]["radius_km"] == 300
    assert d["conditions"]["wave_height_m"] == 1.8 and d["conditions"]["sea_surface_temp_c"] == 28.6
    assert len(d["pfz"]) == 2


def test_size_budget():
    big = dict(BASE, hazards=BASE["hazards"] * 3, pfz=BASE["pfz"] * 3)
    text = satcodec.encode(big)
    assert len(text) <= 100, len(text)  # fits one SMS / short satellite message


def test_unreachable_source_is_not_reported_as_clear():
    d = satcodec.decode(satcodec.encode(dict(BASE, hazards=[], hazards_ok=False)))
    assert d["ok"] and d["hazards"] == [] and d["hazards_ok"] is False


def test_corruption_detected():
    text = satcodec.encode(BASE)
    bad = text[:-3] + ("A" if text[-3] != "A" else "B") + text[-2:]
    assert not satcodec.decode(bad)["ok"]
    assert not satcodec.decode("hello")["ok"]
    assert not satcodec.decode("OG1:")["ok"]
    assert not satcodec.decode("OG1:!!!!")["ok"]


def test_gateway_marks_sample():
    from services import common
    common.USE_SAMPLE_DATA = True
    b = make_bulletin(11.9, 79.8, now=1_800_000_000)
    d = satcodec.decode(b["payload"])
    assert d["ok"] and d["is_sample"] and b["length_chars"] <= 100


def test_javascript_decoder_matches():
    if not shutil.which("node"):
        return
    texts = [satcodec.encode(BASE), satcodec.encode(dict(BASE, hazards=[], hazards_ok=False, conditions=None))]
    js = os.path.join(os.path.dirname(__file__), "..", "static", "satcodec.js")
    script = ("const {decode}=require(process.argv[1]);"
              "console.log(JSON.stringify(JSON.parse(process.argv[2]).map(decode)))")
    out = subprocess.run(["node", "-e", script, js, json.dumps(texts)],
                         capture_output=True, text=True, check=True).stdout
    for text, jsd in zip(texts, json.loads(out)):
        py = satcodec.decode(text)
        assert jsd["ok"] and jsd["issued"] == py["issued"]
        assert jsd["is_sample"] == py["is_sample"] and jsd["hazards_ok"] == py["hazards_ok"]
        assert [h["label"] for h in jsd["hazards"]] == [h["label"] for h in py["hazards"]]
        assert (jsd["conditions"] or {}) == (py["conditions"] or {})
        assert len(jsd["pfz"]) == len(py["pfz"])
    assert json.loads(out)[0]["ok"] and not json.loads(subprocess.run(
        ["node", "-e", script, js, json.dumps(["OG1:AAAA"])],
        capture_output=True, text=True, check=True).stdout)[0]["ok"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
