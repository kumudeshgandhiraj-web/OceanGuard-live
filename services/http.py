"""Small JSON fetcher with a short in-memory cache (keeps us far below
free-tier API limits when many users share one server)."""
import json
import threading
import time
import urllib.parse
import urllib.request

UA = "OceanGuard/1.0 (ocean safety information for fishermen; non-commercial)"
_cache = {}
_lock = threading.Lock()


def _open(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (fixed https hosts)
        return r.read(8_000_000)


def get_json(url, params=None, timeout=10, ttl=600):
    full = url + ("?" + urllib.parse.urlencode(params, safe=",;:") if params else "")
    now = time.time()
    with _lock:
        hit = _cache.get(full)
        if hit and now - hit[0] < ttl:
            return hit[1]
    data = json.loads(_open(full, timeout))  # raises on network/parse errors
    with _lock:
        _cache[full] = (now, data)
        if len(_cache) > 500:
            for k in sorted(_cache, key=lambda k: _cache[k][0])[:100]:
                _cache.pop(k, None)
    return data


def clear_cache():
    with _lock:
        _cache.clear()
