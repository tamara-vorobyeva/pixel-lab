"""Session 3: cut the VBB GTFS feed to the zone -> data/raw/gtfs_zone.json (input of gtfs_stop_frequency).

Keeps stops within the zone circle + the largest transit radius + margin, their departures, and the trips,
routes and calendars those departures need. Streams stop_times.txt (~300 MB) without unpacking.

Run from the repo root: .venv/Scripts/python -X utf8 backend/pipeline/extract_zone_gtfs.py
Downloads https://www.vbb.de/gtfs to data/raw/vbb.gtfs.zip if it is missing (not in git, D-11: licence tbc).
"""
import csv
import io
import json
import logging
import sys
import urllib.request
import zipfile
from datetime import date
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.tools.geodata import box_wgs, to_utm  # noqa: E402
from backend.tools.gtfs import GTFS_ZONE  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("extract_zone_gtfs")

ROOT = Path(__file__).resolve().parents[2]
ZIP = ROOT / "data" / "raw" / "vbb.gtfs.zip"
URL = "https://www.vbb.de/gtfs"
MARGIN_M = 1000 + 500 + 200  # zone radius + transit radius_m + margin


def rows(z: zipfile.ZipFile, name: str):
    with z.open(name) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""))


def secs(t: str) -> int:
    h, m, s = t.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


def main() -> None:
    if not ZIP.exists():
        log.info("downloading %s", URL)
        urllib.request.urlretrieve(URL, ZIP)
    zone = yaml.safe_load((ROOT / "data" / "zone.yaml").read_text(encoding="utf-8"))
    box = box_wgs(zone["center_lat"], zone["center_lon"], MARGIN_M)
    z = zipfile.ZipFile(ZIP)
    stops = []
    for r in rows(z, "stops.txt"):
        if r.get("location_type") not in ("", "0", None):
            continue
        lat, lon = float(r["stop_lat"]), float(r["stop_lon"])
        if box[0] <= lon <= box[2] and box[1] <= lat <= box[3]:
            x, y = to_utm.transform(lon, lat)
            stops.append({"id": r["stop_id"], "name": r["stop_name"], "parent": r.get("parent_station") or None,
                          "x": round(x, 1), "y": round(y, 1)})
    keep = {s["id"] for s in stops}
    log.info("stops in box: %d", len(stops))
    deps: dict[str, list] = {}
    n = 0
    for r in rows(z, "stop_times.txt"):
        n += 1
        if r["stop_id"] in keep and r.get("pickup_type", "0") in ("", "0") and r["departure_time"]:
            deps.setdefault(r["stop_id"], []).append([r["trip_id"], secs(r["departure_time"])])
    log.info("stop_times scanned: %d", n)
    trip_ids = {t for v in deps.values() for t, _ in v}
    trips = {r["trip_id"]: [r["service_id"], r["route_id"]] for r in rows(z, "trips.txt") if r["trip_id"] in trip_ids}
    route_ids = {v[1] for v in trips.values()}
    routes = {r["route_id"]: [int(r["route_type"]), r["route_short_name"]] for r in rows(z, "routes.txt")
              if r["route_id"] in route_ids}
    service_ids = {v[0] for v in trips.values()}
    cal, starts, ends = {}, [], []
    for r in rows(z, "calendar.txt"):
        starts.append(r["start_date"])
        ends.append(r["end_date"])
        if r["service_id"] in service_ids:
            cal[r["service_id"]] = [int(r[d]) for d in ("monday", "tuesday", "wednesday", "thursday", "friday",
                                                        "saturday", "sunday")] + [r["start_date"], r["end_date"]]
    exc: dict[str, dict] = {}
    for r in rows(z, "calendar_dates.txt"):
        if r["service_id"] in service_ids:
            exc.setdefault(r["service_id"], {})[r["date"]] = int(r["exception_type"])
    version = f"VBB GTFS {min(starts)}-{max(ends)} (downloaded {date.fromtimestamp(ZIP.stat().st_mtime).isoformat()})"
    out = {"version": version, "feed_start": min(starts), "feed_end": max(ends), "stops": stops, "departures": deps,
           "trips": trips, "routes": routes, "calendar": cal, "exceptions": exc,
           "license": "VBB GTFS, licence to be confirmed (D-11)"}
    GTFS_ZONE.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    log.info("wrote %s: %d stops, %d trips, %d routes, %.1f MB", GTFS_ZONE, len(stops), len(trips), len(routes),
             GTFS_ZONE.stat().st_size / 1e6)


if __name__ == "__main__":
    main()
