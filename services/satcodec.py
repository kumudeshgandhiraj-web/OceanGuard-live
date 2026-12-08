"""Compact bulletin codec for low-bandwidth links (satellite messaging, SMS).

A bulletin carries the latest official warnings, sea conditions and PFZ
advisories for ONE position in ~60-90 bytes, so it fits a single short
satellite message or SMS. Format (all big-endian):

  0      version(4 bits) | type(4 bits)         (v1, type 1 = bulletin)
  1-4    issued, unix minutes (uint32)
  5-6    position lat  = (lat + 90)  * 100  (uint16)
  7-8    position lon  = (lon + 180) * 100  (uint16)
  9      flags: bit0 sample data, bit1 conditions present,
                bit2 hazard source reachable, bit3 PFZ source reachable
  10     n_hazards (high nibble) | n_pfz (low nibble)
  ...    hazards, 8 bytes each: type, severity, lat u16, lon u16, radius_km u16
  ...    conditions (5 bytes): wave dm u8, wind km/h u8, current cm/s u8, SST 0.1C i16
         (255 / -32768 mean "missing")
  ...    PFZ, 4 bytes each: lat u16, lon u16
  last   CRC-16/CCITT-FALSE over everything before it (uint16)

Text form: "OG1:" + base64url (no padding).

Important: flags bit2/bit3 distinguish "no warnings" from "could not check".
The decoder must never show "no warnings" when the source was unreachable.
The JavaScript decoder in static/satcodec.js must stay in sync with this file.
"""
import base64
import struct

VERSION = 1
TYPE_BULLETIN = 1
PREFIX = "OG1:"
MAX_HAZARDS = 4
MAX_PFZ = 3

HAZARD_NAMES = {1: "Cyclone", 2: "High wave", 3: "Strong wind", 15: "Other hazard"}
SEVERITY_NAMES = {0: "green", 1: "yellow", 2: "orange", 3: "red"}
_SEV_CODES = {v: k for k, v in SEVERITY_NAMES.items()}


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def hazard_code(label: str) -> int:
    s = (label or "").lower()
    if "cyclone" in s or "depression" in s or "storm" in s:
        return 1
    if "wave" in s or "swell" in s or "surge" in s:
        return 2
    if "wind" in s or "gale" in s:
        return 3
    return 15


def _clamp(v, lo, hi):
    return max(lo, min(hi, int(round(v))))


def _lat(v):
    return _clamp((v + 90) * 100, 0, 18000)


def _lon(v):
    return _clamp((v + 180) * 100, 0, 36000)


def encode(b: dict) -> str:
    """b: lat, lon, issued (unix seconds), is_sample, hazards_ok, pfz_ok,
    hazards [{type|label, severity, lat, lon, radius_km}], conditions|None,
    pfz [{lat, lon}]."""
    hazards = list(b.get("hazards") or [])[:MAX_HAZARDS]
    pfz = list(b.get("pfz") or [])[:MAX_PFZ]
    cond = b.get("conditions")
    flags = (
        (1 if b.get("is_sample") else 0)
        | (2 if cond else 0)
        | (4 if b.get("hazards_ok") else 0)
        | (8 if b.get("pfz_ok") else 0)
    )
    out = bytearray()
    out.append((VERSION << 4) | TYPE_BULLETIN)
    out += struct.pack(">I", int(b["issued"]) // 60)
    out += struct.pack(">HH", _lat(b["lat"]), _lon(b["lon"]))
    out.append(flags)
    out.append((len(hazards) << 4) | len(pfz))
    for h in hazards:
        code = h.get("type") if isinstance(h.get("type"), int) else hazard_code(h.get("label", ""))
        sev = _SEV_CODES.get(str(h.get("severity", "")).lower(), 3)
        out += struct.pack(">BBHHH", code, sev, _lat(h["lat"]), _lon(h["lon"]),
                           _clamp(h.get("radius_km", 0), 0, 65535))
    if cond:
        def u8(v, scale=1):
            return 255 if v is None else _clamp(v * scale, 0, 254)  # 255 = missing
        sst = cond.get("sea_surface_temp_c")
        out += struct.pack(
            ">BBBh",
            u8(cond.get("wave_height_m"), 10),
            u8(cond.get("wind_speed_kmph")),
            u8(cond.get("current_speed_ms"), 100),
            -32768 if sst is None else _clamp(sst * 10, -32767, 32767),  # -32768 = missing
        )
    for z in pfz:
        out += struct.pack(">HH", _lat(z["lat"]), _lon(z["lon"]))
    out += struct.pack(">H", crc16(bytes(out)))
    return PREFIX + base64.urlsafe_b64encode(bytes(out)).decode().rstrip("=")


def decode(text: str) -> dict:
    """Returns a dict with ok=True and fields, or ok=False and error."""
    try:
        text = text.strip()
        if not text.startswith(PREFIX):
            return {"ok": False, "error": "not a OceanGuard bulletin"}
        s = text[len(PREFIX):]
        raw = base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
        if len(raw) < 13:
            return {"ok": False, "error": "bulletin too short"}
        body, (crc,) = raw[:-2], struct.unpack(">H", raw[-2:])
        if crc16(body) != crc:
            return {"ok": False, "error": "bulletin damaged (checksum failed)"}
        if body[0] >> 4 != VERSION or body[0] & 0x0F != TYPE_BULLETIN:
            return {"ok": False, "error": "unsupported bulletin version"}
        (minutes,) = struct.unpack(">I", body[1:5])
        lat, lon = struct.unpack(">HH", body[5:9])
        flags, counts = body[9], body[10]
        n_h, n_p = counts >> 4, counts & 0x0F
        pos = 11
        hazards = []
        for _ in range(n_h):
            t, sev, la, lo, r = struct.unpack(">BBHHH", body[pos:pos + 8])
            pos += 8
            hazards.append({"type": t, "label": HAZARD_NAMES.get(t, "Other hazard"),
                            "severity": SEVERITY_NAMES.get(sev, "red"),
                            "lat": la / 100 - 90, "lon": lo / 100 - 180, "radius_km": r})
        cond = None
        if flags & 2:
            w, wi, cu, sst = struct.unpack(">BBBh", body[pos:pos + 5])
            pos += 5
            cond = {"wave_height_m": None if w == 255 else w / 10,
                    "wind_speed_kmph": None if wi == 255 else wi,
                    "current_speed_ms": None if cu == 255 else cu / 100,
                    "sea_surface_temp_c": None if sst == -32768 else sst / 10}
        pfz = []
        for _ in range(n_p):
            la, lo = struct.unpack(">HH", body[pos:pos + 4])
            pos += 4
            pfz.append({"lat": la / 100 - 90, "lon": lo / 100 - 180})
        if pos != len(body):
            return {"ok": False, "error": "bulletin length mismatch"}
        return {"ok": True, "issued": minutes * 60, "lat": lat / 100 - 90,
                "lon": lon / 100 - 180, "is_sample": bool(flags & 1),
                "hazards_ok": bool(flags & 4), "pfz_ok": bool(flags & 8),
                "hazards": hazards, "conditions": cond, "pfz": pfz}
    except Exception:
        return {"ok": False, "error": "could not read bulletin"}
