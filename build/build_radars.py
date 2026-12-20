#!/usr/bin/env python3
"""
Builds the TruckGPS offline radar file (fixed speed cameras on the phone).

Input  (work dir): <region>.camseq   osmium geojsonseq export of the nodes
                                      tagged highway=speed_camera
                   <region>.poly      Geofabrik boundary (for the coverage box)
Output (out dir):  radars-osm.json.gz
                   radar-manifest.json  (built_at, count, bytes, sha256, regions)

radars-osm.json (before gzip):
  {
    "built_at": "2026-12-02T03:00:00Z",
    "attribution": "...",
    "regions": [{"name": "spain", "box": [south, west, north, east], "count": 1234}, ...],
    "cams": [[id, lat, lon, maxspeed_kmh_or_0, direction_or_""], ...]
  }

The app reads radars from this file first and only asks the live
OpenStreetMap server for radars added since the last build.

Countries where TruckGPS never shows radars (warnings are illegal there)
are left out to keep the file small: see SKIP_REGIONS.

Usage: build_radars.py <work_dir> <out_dir>

Data (c) OpenStreetMap contributors, ODbL 1.0.
"""
import gzip
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_db import read_features, read_poly  # noqa: E402

# Radar warnings are illegal here; the app switches them off anyway.
SKIP_REGIONS = {"germany", "switzerland", "belgium"}


def kmh(value):
    if not value:
        return 0
    v = str(value).strip().lower()
    m = re.search(r"\d+", v)
    if not m:
        return 0
    n = int(m.group(0))
    if "mph" in v:
        n = round(n * 1.609)
    return n if 5 <= n <= 200 else 0


def main():
    if len(sys.argv) != 3:
        print("usage: build_radars.py <work_dir> <out_dir>")
        sys.exit(2)
    work_dir, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)

    cams = []
    regions = []
    seen = set()
    for name in sorted(os.listdir(work_dir)):
        if not name.endswith(".camseq"):
            continue
        region = name[: -len(".camseq")]
        if region in SKIP_REGIONS:
            print(f"{region}: skipped (radar warnings illegal)")
            continue
        count = 0
        for feature in read_features(os.path.join(work_dir, name)):
            geometry = feature.get("geometry") or {}
            if geometry.get("type") != "Point":
                continue
            props = feature.get("properties") or {}
            if props.get("highway") != "speed_camera":
                continue
            osm_id = int(props.get("@id") or 0)
            if osm_id in seen:
                continue
            seen.add(osm_id)
            lon, lat = geometry["coordinates"][0], geometry["coordinates"][1]
            direction = str(props.get("direction") or "")[:12]
            cams.append([osm_id, round(lat, 6), round(lon, 6), kmh(props.get("maxspeed")), direction])
            count += 1

        box = None
        poly = os.path.join(work_dir, region + ".poly")
        if os.path.exists(poly):
            points = [p for ring in read_poly(poly) for p in ring]
            if points:
                box = [
                    round(min(p[0] for p in points), 4),
                    round(min(p[1] for p in points), 4),
                    round(max(p[0] for p in points), 4),
                    round(max(p[1] for p in points), 4),
                ]
        regions.append({"name": region, "box": box, "count": count})
        print(f"{region}: {count} speed cameras")

    built_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {
        "built_at": built_at,
        "attribution": "Data (c) OpenStreetMap contributors, ODbL 1.0",
        "regions": regions,
        "cams": cams,
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    gz_path = os.path.join(out_dir, "radars-osm.json.gz")
    with gzip.open(gz_path, "wb", compresslevel=9) as handle:
        handle.write(raw)
    data = open(gz_path, "rb").read()
    manifest = {
        "built_at": built_at,
        "count": len(cams),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "regions": [r["name"] for r in regions],
    }
    with open(os.path.join(out_dir, "radar-manifest.json"), "w") as handle:
        json.dump(manifest, handle, indent=2)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
