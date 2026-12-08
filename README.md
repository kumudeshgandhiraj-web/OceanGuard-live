# OceanGuard

Ocean-safety information for fishermen. One mobile page that shows the boat's GPS position on a map with **live** cyclone alerts, sea state and wind for that position, and a compact bulletin format for low-signal links.

> **Not a certified maritime safety device.** It does not predict cyclones or guarantee any area is safe. Always follow official IMD and INCOIS warnings, and use authorized equipment for distress.

## What is live, and what is not

| Information | Source | Status |
| --- | --- | --- |
| Tropical cyclone alerts near the boat | [GDACS](https://www.gdacs.org/) (UN / European Commission), compiled from agency data | **Live.** Reference point and distance are approximate. |
| Wave height and period, swell, ocean current, sea temperature | [Open-Meteo Marine](https://open-meteo.com/en/docs/marine-weather-api) | **Live** model data. Less reliable near the coast. |
| Wind, gusts, next 24 h highest waves and gusts | Open-Meteo | **Live** model data. |
| IMD weather and cyclone warnings | India Meteorological Department | **Not connected** (no open API). The app says so. |
| INCOIS Potential Fishing Zones, ocean state warnings | INCOIS | **Not connected** (no open API). The app says so. |
| NCESS | NCESS | Not connected. |

The app tells the user which sources are missing. When a source fails it says "could not be checked, this does NOT mean it is safe". It never shows "safe". The "caution" notes on waves above 2.5 m or gusts above 50 km/h are model-forecast highlights, not official warnings; the thresholds are in `services/common.py` and should be reviewed with INCOIS or fishermen's cooperatives.

## Run

```bash
pip install -r requirements.txt
python app.py            # http://localhost:5000
```

GPS works on `localhost` or HTTPS only. For demos without internet, `USE_SAMPLE_DATA=1 python app.py` (everything is then labelled SAMPLE DATA).

## Tests

```bash
python tests/test_live.py       # adapters against canned responses, failure behaviour
python tests/test_satcodec.py   # compact bulletin codec, Python and JavaScript decoders
```

The tests use canned responses. **The live services were not called during development**, so before publishing, open the deployed app once with internet and a location inside Indian waters (for example 11.9, 80.2) and check that the cards fill in.

## Deploy

- **Render:** push to GitHub, create a Web Service from the repo (uses `render.yaml`, health check `/healthz`).
- **Heroku/Railway/Fly:** `Procfile` (gunicorn). **Docker:** `docker build -t oceanguard . && docker run -p 8080:8080 oceanguard`.
- This version needs a server. GitHub Pages cannot run it.

## Terms you must keep

- **Open-Meteo** free access is for **non-commercial** use and CC BY 4.0. Keep the attribution on the page, and do not add ads or subscriptions (or buy their commercial plan). Free limits are under 10,000 calls a day; the server caches results for 15 minutes per 11 km cell, so this is ample for a pilot.
- **GDACS** data should be credited to GDACS. Check their terms before heavy use.
- Map tiles use the public OpenStreetMap server, fine for a pilot. Use a tile provider for heavy traffic.

## Before telling fishermen to rely on it

1. Get authorized access to IMD and INCOIS data (or agree a partnership), then add adapters in `services/` and set their sources in `services/data.py`.
2. Field-test with experienced fishermen and institutions (Phase 5).
3. Add local languages.

## Layout

```
app.py                Flask app + JSON API (/api/hazards, /api/conditions, /api/pfz, /api/sat/bulletin)
services/data.py      chooses live or sample sources
services/gdacs.py     cyclone alerts          services/openmeteo.py   sea state and wind
services/sample.py    demo data               services/http.py        fetch + cache
services/satcodec.py  compact bulletin codec  services/satellite.py    bulletin gateway
static/, templates/   mobile web app, offline support (service worker), installable
docs/SATELLITE.md     satellite design notes
```
