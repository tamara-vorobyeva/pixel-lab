"""Night noise by building side (K01).

noise_map_at_facade (open_data): facade points of the Berlin strategic noise map 2022
  (WFS `ua_stratlaerm_2022:aa_fp_gesamt2022`, fields per eval/noise-wfs.md). Points within `match_dist_m`
  of the outline go to the nearest facade; the facade level is `aggregate` (median | max | mean) of `field`.
facade_noise (computed_geo): a transparent proxy from OSM - each road / rail / night venue in front of the
  facade adds `level_db` at `ref_distance_m`, minus distance decay, minus `screened_attenuation_db` when a
  building is in the line of sight; sources add up energetically. It is a model estimate, not a measurement.

Both turn dB into score_0_1 the same way: 1 at <= quiet_db, 0 at >= loud_db (higher = quieter), so the
validator can compare them after normalisation (conflict_tolerance).
Value: {facade_id: score}; with no outline - {hotel_id: score} at the hotel point and evidence.scope = "hotel".
"""
import json
import logging
import math
import statistics
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import nearest_points
from shapely.strtree import STRtree

from . import HotelContext, ToolEnv, ToolResult, no_data, tool
from .opening_hours import opening_hours_at

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
NOISE_POINTS = ROOT / "data" / "raw" / "noise_points.json"
NOISE_WFS = "https://gdi.berlin.de/services/wfs/ua_stratlaerm_2022"
NOISE_LAYER = "ua_stratlaerm_2022:aa_fp_gesamt2022"


@dataclass
class NoisePoints:
    points: list          # shapely Points, EPSG:25833
    props: list[dict]
    tree: STRtree
    version: str

    def near(self, geom, dist: float) -> list[int]:
        return [int(i) for i in self.tree.query(geom.buffer(dist)) if self.points[int(i)].distance(geom) <= dist]


def load_noise(path: str | Path = NOISE_POINTS, version: str = "Strategische Lärmkarten Berlin 2022") -> NoisePoints | None:
    """Cached WFS answer: list of [[x, y], properties] (written by ingest_hotels.py / fetch_noise_points)."""
    path = Path(path)
    if not path.exists():
        return None
    rows = json.loads(path.read_text(encoding="utf-8"))
    pts = [Point(c) for c, _ in rows]
    return NoisePoints(points=pts, props=[p for _, p in rows], tree=STRtree(pts), version=version)


def fetch_noise_points(bbox_utm: tuple[float, float, float, float]) -> list:
    """All facade points in an EPSG:25833 box, paged (GeoJSON output, no GML parser needed)."""
    box = ",".join(f"{v:.0f}" for v in bbox_utm) + ",urn:ogc:def:crs:EPSG::25833"
    pts, start = [], 0
    while True:
        q = urllib.parse.urlencode({"service": "WFS", "version": "2.0.0", "request": "GetFeature",
                                    "typeNames": NOISE_LAYER, "outputFormat": "application/json", "bbox": box,
                                    "count": 10000, "startIndex": start, "sortBy": "importid"})
        with urllib.request.urlopen(f"{NOISE_WFS}?{q}", timeout=120) as r:
            d = json.load(r)
        pts += [(f["geometry"]["coordinates"], f["properties"]) for f in d["features"]]
        if len(pts) >= d["numberMatched"] or not d["features"]:
            return pts
        start = len(pts)


def db_to_score(db: float, params: dict) -> float:
    q, l = params["quiet_db"], params["loud_db"]
    return round(min(1.0, max(0.0, (l - db) / (l - q))), 3)


def _agg(vals: list[float], how: str) -> float:
    if how == "median":
        return statistics.median(vals)
    if how == "max":
        return max(vals)
    if how == "mean":
        return 10 * math.log10(sum(10 ** (v / 10) for v in vals) / len(vals))  # energetic mean
    raise ValueError(f"unknown aggregate {how!r}")


def _same_line_points(f, noise: NoisePoints, field: str, params: dict) -> list[float]:
    """Points within match_dist_m of the facade's line, beyond its ends by at most neighbour_along_m."""
    (x0, y0) = f.geom.coords[0]
    nx, ny = f.normal
    tx, ty = -ny, nx
    L, A, m = f.length_m, params["neighbour_along_m"], params["match_dist_m"]
    out = []
    for i in noise.near(f.geom, A + m):
        p = noise.points[i]
        s = (p.x - x0) * tx + (p.y - y0) * ty
        o = (p.x - x0) * nx + (p.y - y0) * ny
        if abs(o) <= m and (-A <= s < 0 or L < s <= L + A) and noise.props[i].get(field) is not None:
            out.append(noise.props[i][field])
    return out


@tool("noise_map_at_facade")
def noise_map_at_facade(ctx: HotelContext, params: dict, env: ToolEnv) -> ToolResult:
    if env.noise is None:
        return no_data("no noise map points loaded")
    field = params["field"]
    if ctx.facades:
        near = env.noise.near(ctx.building, params["match_dist_m"])
        by_facade: dict[str, list[float]] = {}
        for i in near:
            p = env.noise.points[i]
            f = min(ctx.facades, key=lambda f: f.geom.distance(p))
            if f.geom.distance(p) <= params["match_dist_m"] and env.noise.props[i].get(field) is not None:
                by_facade.setdefault(f.facade_id, []).append(env.noise.props[i][field])
        value, per = {}, {}
        for f in ctx.facades:
            vals, origin = by_facade.get(f.facade_id), "own"
            if not vals and f.exposure in params["neighbour_for"]:
                # the map rates residential buildings; a hotel often has no points of its own. Take the
                # points of the neighbours on the same building line (same street front), marked as such.
                vals, origin = _same_line_points(f, env.noise, field, params), "neighbour_same_line"
            if not vals:
                per[f.facade_id] = {"points": 0, "exposure": f.exposure}
                continue
            db = round(_agg(vals, params["aggregate"]), 1)
            value[f.facade_id] = db_to_score(db, params)
            per[f.facade_id] = {"points": len(vals), "db": db, "db_min": min(vals), "db_max": max(vals),
                                "exposure": f.exposure, "points_from": origin,
                                "own_facade_points": origin == "own"}  # per-side flag for confidence_rules
        if not value:
            return no_data("no noise map points at the facades or on their building line",
                           building_contour=True, points_near_outline=len(near))
        completeness = len(value) / len(ctx.facades)
        ev = {"building_contour": True, "scope": "facade", "facades": per,
              "own_facade_points": all(p.get("points_from") == "own" for p in per.values() if p["points"])}
    else:
        if ctx.point is None:
            return no_data("no hotel geometry")
        near = env.noise.near(ctx.point, params["point_radius_m"])
        vals = [env.noise.props[i][field] for i in near if env.noise.props[i].get(field) is not None]
        if not vals:
            return no_data("no noise map points near the hotel point", building_contour=False)
        db = round(_agg(vals, params["aggregate"]), 1)
        value = {ctx.hotel_id: db_to_score(db, params)}
        completeness = 1.0
        ev = {"building_contour": False, "scope": "hotel", "hotel": {"points": len(vals), "db": db,
                                                                       "db_min": min(vals), "db_max": max(vals)}}
    ev.update(params=params, field=field, layer=NOISE_LAYER, unit="dB(A)")
    return ToolResult(value=value, completeness=round(completeness, 3), evidence=ev, source_version=env.noise.version)


# ---------------------------------------------------------------- facade_noise (OSM proxy)

def _front(f, depth: float) -> Polygon:
    """Half-plane in front of the facade, clipped to a box (width = facade + 2 * depth)."""
    (x0, y0), (x1, y1) = f.geom.coords[0], f.geom.coords[-1]
    nx, ny = f.normal
    tx, ty = -ny, nx  # along the facade
    ext = depth
    a = (x0 - tx * ext, y0 - ty * ext) if (x1 - x0) * tx + (y1 - y0) * ty >= 0 else (x0 + tx * ext, y0 + ty * ext)
    b = (x1 + tx * ext, y1 + ty * ext) if (x1 - x0) * tx + (y1 - y0) * ty >= 0 else (x1 - tx * ext, y1 - ty * ext)
    return Polygon([a, b, (b[0] + nx * depth, b[1] + ny * depth), (a[0] + nx * depth, a[1] + ny * depth)])


def _sources(env: ToolEnv, params: dict) -> list[tuple[str, dict, float, float]]:
    """(kind, item, level_db at ref distance, decay per decade) for every OSM noise source."""
    out = []
    roads = params["road_levels_db"]
    for it in env.geo.highways.items:
        t = it["tags"]
        hw = (t.get("highway") or "").replace("_link", "")
        if hw in roads and t.get("tunnel") not in ("yes", "building_passage"):
            out.append((f"highway={hw}", it, roads[hw], params["line_decay_db_per_decade"]))
    rails = params["rail_levels_db"]
    for it in env.geo.railways.items:
        t = it["tags"]
        if t.get("railway") in rails and t.get("tunnel") not in ("yes", "building_passage"):
            out.append((f"railway={t['railway']}", it, rails[t["railway"]], params["line_decay_db_per_decade"]))
    return out


def _venues(env: ToolEnv, ref, params: dict) -> tuple[list, dict]:
    venues = params.get("venue_levels_db") or {}
    out, stats = [], {"open": 0, "closed": 0, "hours_unknown": 0}
    if not venues:
        return out, stats
    for d, it in env.geo.features.near(ref, params["radius_m"]):
        a = it["tags"].get("amenity")
        if a not in venues:
            continue
        state = opening_hours_at(it["tags"].get("opening_hours"), params["venue_open_at"])
        if state is False:
            stats["closed"] += 1
            continue
        if state is None:
            stats["hours_unknown"] += 1
            if params["venue_hours_unknown"] == "skip":
                continue
        else:
            stats["open"] += 1
        out.append((f"amenity={a}" + ("" if state else " (hours unknown)"), it, venues[a],
                    params["point_decay_db_per_decade"]))
    return out, stats


def _blocked(env: ToolEnv, a: Point, b: Point, open_buildings: set) -> bool:
    seg = LineString([a, b])
    for it in env.geo.buildings.intersecting(seg):
        if it["tags"].get("building") in open_buildings:
            continue
        if seg.intersection(it["geom"]).length > 0.5:
            return True
    return False


def _level_at(receiver: Point, region, sources, env: ToolEnv, params: dict, check_los: bool):
    contrib = []
    for kind, it, lvl, decay in sources:
        g = it["geom"] if region is None else it["geom"].intersection(region)
        if g.is_empty:
            continue
        p = nearest_points(receiver, g)[1]
        d = receiver.distance(p)
        if d > params["radius_m"]:
            continue
        L = lvl - decay * math.log10(max(d, params["min_distance_m"]) / params["ref_distance_m"])
        screened = check_los and _blocked(env, receiver, p, set(params["open_buildings"]))
        if screened:
            L -= params["screened_attenuation_db"]
        contrib.append({"source": kind, "id": it["id"], "name": it["tags"].get("name"), "dist_m": round(d, 1),
                        "screened": screened, "db": round(L, 1)})
    if not contrib:
        return None, []
    total = 10 * math.log10(sum(10 ** (c["db"] / 10) for c in contrib))
    contrib.sort(key=lambda c: -c["db"])
    return round(total, 1), contrib[:8]


@tool("facade_noise")
def facade_noise(ctx: HotelContext, params: dict, env: ToolEnv) -> ToolResult:
    if env.geo is None:
        return no_data("no OSM data")
    if ctx.point is None and ctx.building is None:
        return no_data("no hotel geometry")
    ref = ctx.building if ctx.building is not None else ctx.point
    if not env.geo.covers(ref, params["radius_m"]):
        return no_data("hotel radius leaves the extracted OSM box")
    line_sources = _sources(env, params)
    near_ids = {it["id"] for _, it in env.geo.highways.near(ref, params["radius_m"])} | \
               {it["id"] for _, it in env.geo.railways.near(ref, params["radius_m"])}
    line_sources = [s for s in line_sources if s[1]["id"] in near_ids]
    venues, vstats = _venues(env, ref, params)
    sources = line_sources + venues
    value, per = {}, {}
    if ctx.facades:
        for f in ctx.facades:
            mid = f.geom.interpolate(0.5, normalized=True)
            rec = Point(mid.x + f.normal[0] * 0.5, mid.y + f.normal[1] * 0.5)
            db, top = _level_at(rec, _front(f, params["radius_m"]), sources, env, params, check_los=True)
            if db is None:
                db = params["background_db"]
            value[f.facade_id] = db_to_score(db, params)
            per[f.facade_id] = {"db_estimate": db, "exposure": f.exposure, "top_sources": top}
        ev = {"building_contour": True, "scope": "facade", "facades": per}
    else:
        db, top = _level_at(ctx.point, None, sources, env, params, check_los=False)
        if db is None:
            db = params["background_db"]
        value[ctx.hotel_id] = db_to_score(db, params)
        ev = {"building_contour": False, "scope": "hotel", "hotel": {"db_estimate": db, "top_sources": top}}
    ev.update(params=params, venues=vstats, unit="dB(A), model estimate from OSM",
              note="not a measurement: road class, distance and screening only")
    return ToolResult(value=value, completeness=1.0, evidence=ev, source_version=env.geo.source_version)
