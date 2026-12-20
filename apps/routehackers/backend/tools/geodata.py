"""OSM data of the zone for the tools: buildings, highways, railways and tagged features, in EPSG:25833.

Built once from the Geofabrik extract by backend/pipeline/extract_zone_osm.py into data/raw/osm_zone.json
(not in git); tests use small cut-outs of the same format in backend/tests/fixtures/.
"""
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from pyproj import Transformer
from shapely import wkt
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PATH = ROOT / "data" / "raw" / "osm_zone.json"

to_utm = Transformer.from_crs(4326, 25833, always_xy=True)
to_wgs = Transformer.from_crs(25833, 4326, always_xy=True)

# Keys whose nodes/areas are kept as "features" for osm_features_in_radius (any new characteristic
# that filters by one of these keys needs no code). Extending the list needs a re-extract, not new code.
FEATURE_KEYS = ("amenity", "shop", "leisure", "office", "landuse", "tourism", "natural", "healthcare",
                "public_transport", "craft", "sport", "historic", "emergency", "club")
RAIL_KINDS = ("rail", "light_rail", "subway", "tram", "narrow_gauge", "monorail")


def utm(geom: BaseGeometry) -> BaseGeometry:
    return transform(to_utm.transform, geom)


@dataclass
class Layer:
    items: list[dict] = field(default_factory=list)   # {"id", "tags", "geom" (shapely, UTM), "area": bool}
    tree: STRtree | None = None

    def build(self) -> "Layer":
        self.tree = STRtree([i["geom"] for i in self.items]) if self.items else None
        return self

    def near(self, geom: BaseGeometry, dist: float) -> list[tuple[float, dict]]:
        """(distance, item) for items within dist metres of geom, nearest first."""
        if self.tree is None:
            return []
        out = []
        for i in self.tree.query(geom.buffer(dist)):
            it = self.items[int(i)]
            d = it["geom"].distance(geom)
            if d <= dist:
                out.append((d, it))
        out.sort(key=lambda x: x[0])
        return out

    def intersecting(self, geom: BaseGeometry) -> list[dict]:
        if self.tree is None:
            return []
        return [self.items[int(i)] for i in self.tree.query(geom, predicate="intersects")]


@dataclass
class GeoData:
    buildings: Layer
    highways: Layer
    railways: Layer
    features: Layer
    source_version: str | None = None
    bbox_utm: tuple | None = None

    def covers(self, geom: BaseGeometry, margin: float = 0) -> bool:
        """True if geom (with margin) lies inside the extracted box: outside it the tools have no input."""
        if self.bbox_utm is None:
            return True
        x0, y0, x1, y1 = geom.bounds
        bx0, by0, bx1, by1 = self.bbox_utm
        return x0 - margin >= bx0 and y0 - margin >= by0 and x1 + margin <= bx1 and y1 + margin <= by1


def _layer(rows) -> Layer:
    return Layer([{"id": r["id"], "tags": r["tags"], "area": r.get("area", False), "geom": wkt.loads(r["wkt"])}
                  for r in rows]).build()


def load(path: str | Path = DEFAULT_PATH) -> GeoData | None:
    """None if the cache does not exist (tools then return value=None, completeness=0)."""
    path = Path(path)
    if not path.exists():
        return None
    d = json.loads(path.read_text(encoding="utf-8"))
    return GeoData(buildings=_layer(d["buildings"]), highways=_layer(d["highways"]),
                   railways=_layer(d["railways"]), features=_layer(d["features"]),
                   source_version=d.get("source_version"), bbox_utm=tuple(d["bbox_utm"]) if d.get("bbox_utm") else None)


def dump(data: dict, path: str | Path) -> None:
    Path(path).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def box_wgs(center_lat: float, center_lon: float, margin_m: float) -> tuple[float, float, float, float]:
    dlat = margin_m / 111320
    dlon = margin_m / (111320 * math.cos(math.radians(center_lat)))
    return center_lon - dlon, center_lat - dlat, center_lon + dlon, center_lat + dlat
