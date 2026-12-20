"""Cut small fixtures for the real-hotel tests: OSM objects within FIXTURE_M of the building outline and the
noise map points at it -> backend/tests/fixtures/<hotel_id>.json (same format as data/raw/osm_zone.json).

Run from the repo root after extract_zone_osm.py: .venv/Scripts/python -X utf8 backend/pipeline/make_test_fixtures.py
OSM data © OpenStreetMap contributors, ODbL; noise points: Umweltatlas Berlin, dl-de-zero-2.0.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.pipeline.run_tools import contexts  # noqa: E402
from backend.tools.geodata import load  # noqa: E402
from backend.tools.noise import NOISE_POINTS  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "backend" / "tests" / "fixtures"
HOTELS = ["osm_way_23748095", "osm_way_24531220", "osm_node_3780384061", "osm_node_11690717085"]  # Motel One, MANI, Generator, Schoenhouse (demo conflict)
FIXTURE_M = 160  # > facade_noise radius_m (150), so covers() passes


def main() -> None:
    geo = load()
    noise = json.loads(NOISE_POINTS.read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    for ctx in contexts():
        if ctx.hotel_id not in HOTELS:
            continue
        ref = ctx.building
        area = ref.buffer(FIXTURE_M)
        out = {"source_version": geo.source_version, "crs": "EPSG:25833", "license": "© OpenStreetMap contributors, ODbL",
               "bbox_utm": [round(v, 2) for v in area.bounds],
               "hotel": {"hotel_id": ctx.hotel_id, "name": ctx.extra["name"], "building_id": ctx.building_id,
                         "point_wkt": ctx.point.wkt, "building_wkt": ref.wkt}}
        for name in ("buildings", "highways", "railways", "features"):
            layer = getattr(geo, name)
            out[name] = [{"id": it["id"], "tags": it["tags"], "area": it["area"], "wkt": it["geom"].wkt}
                         for it in layer.intersecting(area)]
        out["noise_points"] = [[c, p] for c, p in noise if ref.distance(_pt(c)) <= 40]
        (OUT / f"{ctx.hotel_id}.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        print(ctx.hotel_id, {k: len(v) for k, v in out.items() if isinstance(v, list)})


def _pt(c):
    from shapely.geometry import Point
    return Point(c)


if __name__ == "__main__":
    main()
