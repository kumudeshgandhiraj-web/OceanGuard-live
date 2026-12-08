"""Shared helpers for data adapters."""
import math
import os
from datetime import datetime, timezone

# Live data is the default. Set USE_SAMPLE_DATA=1 only for demos and development.
USE_SAMPLE_DATA = os.environ.get("USE_SAMPLE_DATA", "0") == "1"

# Caution thresholds for the forecast highlight. These are NOT official
# warning levels. Review them with INCOIS / fishermen's cooperatives.
WAVE_CAUTION_M = float(os.environ.get("WAVE_CAUTION_M", "2.5"))
GUST_CAUTION_KMPH = float(os.environ.get("GUST_CAUTION_KMPH", "50"))
CYCLONE_RADIUS_KM = float(os.environ.get("CYCLONE_RADIUS_KM", "1500"))


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def distance_km(lat1, lon1, lat2, lon2):
    """Great-circle distance (haversine)."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def envelope(source, data, sample=False, status="ok", notices=None, observed=None):
    """Every response states its source, when it was checked, the time of the
    data itself, whether it is sample data, and what is NOT covered."""
    return {
        "source": source,
        "updated": now_iso(),
        "observed": observed,
        "is_sample": sample,
        "status": status,  # ok | not_connected
        "notices": notices or [],
        "data": data,
    }
