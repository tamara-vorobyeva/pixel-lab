"""Labeling sheet for Analyst and PM (guide section 11, R-25): one row per building side of a key hotel and per
labelled characteristic, with what a person needs to find that side on a map and on street photos. Writes
`eval/labeling-sheet.csv`.

The sheet deliberately carries **no system output** (no exposure, noise score, nearest road, status): the
reference must be independent of what it checks. Only the side's geometry is given - its midpoint and the
direction it faces. The first six columns are the `eval/labels.csv` format (eval/labels-format.md); filled rows
are copied there, or the whole sheet is saved as labels.csv - rows with an empty `label` are ignored by metrics.

Run from the repo root: .venv/Scripts/python -X utf8 backend/pipeline/make_labeling_sheet.py
"""
import argparse
import csv
import sqlite3
import sys
from pathlib import Path

import yaml
from shapely import wkt

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.pipeline.metrics import LABEL_COLUMNS  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
KEYS = ["room_exposure", "quiet_night"]   # soundproofing is not labelled (R-25)
HELP_COLUMNS = ["hotel_name", "side_lat", "side_lon", "faces", "azimuth_deg", "osm_link", "mapillary_link",
                "streetview_link"]
COMPASS = ["С", "СВ", "В", "ЮВ", "Ю", "ЮЗ", "З", "СЗ"]


def compass(az: float) -> str:
    return COMPASS[int(((az % 360) + 22.5) // 45) % 8]


def links(lat: float, lon: float, az: float) -> tuple[str, str, str]:
    # Street View: stand in front of the side and look back at it, heading = azimuth + 180
    return (f"https://www.openstreetmap.org/?mlat={lat:.6f}&mlon={lon:.6f}#map=19/{lat:.6f}/{lon:.6f}",
            f"https://www.mapillary.com/app/?lat={lat:.6f}&lng={lon:.6f}&z=19",
            f"https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={lat:.6f},{lon:.6f}"
            f"&heading={(az + 180) % 360:.0f}")


def sheet_rows(db, key_hotels: list[dict]) -> list[dict]:
    rows = []
    for h in key_hotels:
        sides = db.execute("SELECT facade_id, geom, azimuth_deg FROM facades WHERE hotel_id = ?", (h["hotel_id"],))
        for fid, geom, az in sorted(sides, key=lambda r: int(r[0].rsplit(":f", 1)[1])):
            mid = wkt.loads(geom).interpolate(0.5, normalized=True)
            osm, mpl, sv = links(mid.y, mid.x, az)
            for k in KEYS:
                rows.append({"hotel_id": h["hotel_id"], "key": k, "scope_ref": fid, "label": "",
                             "source_of_truth": "", "labelled_by": "", "hotel_name": h.get("name", ""),
                             "side_lat": f"{mid.y:.6f}", "side_lon": f"{mid.x:.6f}",
                             "faces": compass(az), "azimuth_deg": f"{az:.0f}",
                             "osm_link": osm, "mapillary_link": mpl, "streetview_link": sv})
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "demo.sqlite"))
    ap.add_argument("--key-hotels", default=str(ROOT / "data" / "key_hotels.yaml"))
    ap.add_argument("--out", default=str(ROOT / "eval" / "labeling-sheet.csv"))
    a = ap.parse_args(argv)
    kh = yaml.safe_load(Path(a.key_hotels).read_text(encoding="utf-8"))["candidates"]
    db = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    rows = sheet_rows(db, kh)
    # utf-8-sig: opens with Cyrillic intact in Excel and Google Sheets
    with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LABEL_COLUMNS + HELP_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"labeling sheet -> {a.out} ({len(rows)} rows, {len(kh)} hotels)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
