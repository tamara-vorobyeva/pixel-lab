"""Session 3: cut the OSM objects the tools need out of the Geofabrik extract -> data/raw/osm_zone.json.

Box = zone circle (data/zone.yaml) + the largest tool radius in the registry + a margin, so that a hotel at the
edge of the circle still sees everything within its radius. Geometries are stored in EPSG:25833.

Run from the repo root: .venv/Scripts/python -X utf8 backend/pipeline/extract_zone_osm.py
Needs data/raw/berlin-latest.osm.pbf (backend/pipeline/ingest_hotels.py downloads it).
"""
import logging
import sys
from pathlib import Path

import osmium
import yaml
from shapely import wkb

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.tools.geodata import DEFAULT_PATH, FEATURE_KEYS, RAIL_KINDS, box_wgs, dump, to_utm, utm  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("extract_zone_osm")

ROOT = Path(__file__).resolve().parents[2]
PBF = ROOT / "data" / "raw" / "berlin-latest.osm.pbf"
MARGIN_M = 1000 + 1000 + 200  # zone radius + largest radius in registry (hospital_or_clinic 1000 m) + margin
BUILDING_TAGS = ("building", "building:levels", "name", "tourism", "amenity", "office")

wkbf = osmium.geom.WKBFactory()


def rnd(geom):
    from shapely import set_precision
    return set_precision(geom, 0.01)


def main() -> None:
    zone = yaml.safe_load((ROOT / "data" / "zone.yaml").read_text(encoding="utf-8"))
    box = box_wgs(zone["center_lat"], zone["center_lon"], MARGIN_M)
    x0, y0 = to_utm.transform(box[0], box[1])
    x1, y1 = to_utm.transform(box[2], box[3])
    inbox = lambda lon, lat: box[0] <= lon <= box[2] and box[1] <= lat <= box[3]  # noqa: E731

    def any_in_box(nodes):
        return any(n.location.valid() and inbox(n.location.lon, n.location.lat) for n in nodes)

    out = {"buildings": [], "highways": [], "railways": [], "features": []}
    for o in osmium.FileProcessor(str(PBF)).with_locations().with_areas():
        t = {k.k: k.v for k in o.tags}
        if not t:
            continue
        if o.is_node():
            if not (o.location.valid() and inbox(o.location.lon, o.location.lat)):
                continue
            if any(k in t for k in FEATURE_KEYS):
                g = utm(wkb.loads(wkbf.create_point(o), hex=True))
                out["features"].append({"id": f"osm_node_{o.id}", "tags": t, "area": False, "wkt": rnd(g).wkt})
        elif o.is_way():
            hw, rw = t.get("highway"), t.get("railway")
            if not (hw or rw in RAIL_KINDS) or not any_in_box(o.nodes):
                continue
            try:
                g = utm(wkb.loads(wkbf.create_linestring(o), hex=True))
            except Exception:  # broken way (missing nodes in the extract)
                continue
            rec = {"id": f"osm_way_{o.id}", "tags": t, "wkt": rnd(g).wkt}
            if hw:
                out["highways"].append(rec)
            if rw in RAIL_KINDS:
                out["railways"].append(rec)
        elif o.is_area():
            is_b = "building" in t
            is_f = any(k in t for k in FEATURE_KEYS)
            if not (is_b or is_f):
                continue
            ring = next(iter(o.outer_rings()), None)
            if ring is None or not any_in_box(ring):
                continue
            try:
                g = rnd(utm(wkb.loads(wkbf.create_multipolygon(o), hex=True)))
            except Exception:
                continue
            ident = f"osm_{'way' if o.from_way() else 'relation'}_{o.orig_id()}"
            if is_b:
                out["buildings"].append({"id": ident, "tags": {k: v for k, v in t.items() if k in BUILDING_TAGS},
                                         "area": True, "wkt": g.wkt})
            if is_f:
                out["features"].append({"id": ident, "tags": t, "area": True, "wkt": g.wkt})
    out["source_version"] = zone["source"]["extract_timestamp"]
    out["bbox_utm"] = [round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2)]
    out["crs"] = "EPSG:25833"
    out["license"] = "© OpenStreetMap contributors, ODbL"
    DEFAULT_PATH.parent.mkdir(parents=True, exist_ok=True)
    dump(out, DEFAULT_PATH)
    log.info("wrote %s: %s", DEFAULT_PATH, {k: len(v) for k, v in out.items() if isinstance(v, list)})


if __name__ == "__main__":
    main()
