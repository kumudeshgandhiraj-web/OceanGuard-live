"""OceanGuard - Flask backend.

Live data: GDACS (cyclone alerts) and Open-Meteo (sea state, wind). INCOIS and IMD
are not connected (no open API); the app says so. Set USE_SAMPLE_DATA=1 for demos.

Serves the mobile-first web app and a small JSON API. Data adapters live in
services/. When a source fails the API returns 502 and the app says it could
not check; it never reports "safe". The app never predicts hazards itself.
"""
import logging
import os

from flask import Flask, jsonify, render_template, request, send_from_directory

from services import data
from services.satellite import make_bulletin

app = Flask(__name__)
log = logging.getLogger("oceanguard")


def _coords():
    try:
        lat = float(request.args["lat"])
        lon = float(request.args["lon"])
    except (KeyError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return lat, lon


def _serve(fn, coords):
    try:
        return jsonify(fn(*coords))
    except Exception:
        log.exception("data source failed")
        return jsonify(error="source unavailable"), 502


@app.after_request
def security_headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if request.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route("/healthz")
def healthz():
    return jsonify(status="ok")


@app.route("/sw.js")
def service_worker():
    # Served from the root so it can control the whole site.
    resp = send_from_directory(app.static_folder, "sw.js")
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/hazards")
def hazards():
    c = _coords()
    if not c:
        return jsonify(error="lat and lon are required"), 400
    return _serve(data.hazards, c)


@app.route("/api/conditions")
def conditions():
    c = _coords()
    if not c:
        return jsonify(error="lat and lon are required"), 400
    return _serve(data.conditions, c)


@app.route("/api/pfz")
def pfz():
    c = _coords()
    if not c:
        return jsonify(error="lat and lon are required"), 400
    return _serve(data.pfz, c)


@app.route("/api/sat/bulletin")
def sat_bulletin():
    """Compact text bulletin for satellite/SMS relay (see docs/SATELLITE.md)."""
    c = _coords()
    if not c:
        return jsonify(error="lat and lon are required"), 400
    return jsonify(make_bulletin(*c))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)),
            debug=os.environ.get("FLASK_DEBUG") == "1")
