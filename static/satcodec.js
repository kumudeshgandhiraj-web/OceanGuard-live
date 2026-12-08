// Decoder for compact bulletins. Must stay in sync with services/satcodec.py.
(function (root) {
  "use strict";
  const PREFIX = "OG1:";
  const HAZ = { 1: "Cyclone", 2: "High wave", 3: "Strong wind", 15: "Other hazard" };
  const SEV = ["green", "yellow", "orange", "red"];

  function crc16(bytes, end) {
    let crc = 0xffff;
    for (let i = 0; i < end; i++) {
      crc ^= bytes[i] << 8;
      for (let j = 0; j < 8; j++) {
        crc = crc & 0x8000 ? ((crc << 1) ^ 0x1021) & 0xffff : (crc << 1) & 0xffff;
      }
    }
    return crc;
  }

  function decode(text) {
    try {
      text = String(text).trim();
      if (!text.startsWith(PREFIX)) return { ok: false, error: "Not a OceanGuard bulletin" };
      let s = text.slice(PREFIX.length).replace(/-/g, "+").replace(/_/g, "/");
      while (s.length % 4) s += "=";
      const bin = atob(s);
      const b = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) b[i] = bin.charCodeAt(i);
      if (b.length < 13) return { ok: false, error: "Bulletin too short" };
      const end = b.length - 2;
      const dv = new DataView(b.buffer);
      if (crc16(b, end) !== dv.getUint16(end)) return { ok: false, error: "Bulletin damaged (checksum failed)" };
      if (b[0] >> 4 !== 1 || (b[0] & 15) !== 1) return { ok: false, error: "Unsupported bulletin version" };
      const flags = b[9], nH = b[10] >> 4, nP = b[10] & 15;
      let pos = 11;
      const hazards = [];
      for (let i = 0; i < nH; i++) {
        hazards.push({
          type: b[pos], label: HAZ[b[pos]] || "Other hazard", severity: SEV[b[pos + 1]] || "red",
          lat: dv.getUint16(pos + 2) / 100 - 90, lon: dv.getUint16(pos + 4) / 100 - 180,
          radius_km: dv.getUint16(pos + 6),
        });
        pos += 8;
      }
      let conditions = null;
      if (flags & 2) {
        const sst = dv.getInt16(pos + 3);
        conditions = {
          wave_height_m: b[pos] === 255 ? null : b[pos] / 10,
          wind_speed_kmph: b[pos + 1] === 255 ? null : b[pos + 1],
          current_speed_ms: b[pos + 2] === 255 ? null : b[pos + 2] / 100,
          sea_surface_temp_c: sst === -32768 ? null : sst / 10,
        };
        pos += 5;
      }
      const pfz = [];
      for (let i = 0; i < nP; i++) {
        pfz.push({ lat: dv.getUint16(pos) / 100 - 90, lon: dv.getUint16(pos + 2) / 100 - 180 });
        pos += 4;
      }
      if (pos !== end) return { ok: false, error: "Bulletin length mismatch" };
      return {
        ok: true, issued: dv.getUint32(1) * 60, lat: dv.getUint16(5) / 100 - 90,
        lon: dv.getUint16(7) / 100 - 180, is_sample: !!(flags & 1),
        hazards_ok: !!(flags & 4), pfz_ok: !!(flags & 8), hazards, conditions, pfz,
      };
    } catch (e) {
      return { ok: false, error: "Could not read bulletin" };
    }
  }

  root.OGSat = { decode };
  if (typeof module !== "undefined") module.exports = { decode };
})(typeof window !== "undefined" ? window : globalThis);
