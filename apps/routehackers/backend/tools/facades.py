"""facade_exposure (K28, guide section 7a step 1): split the building outline into sides and label each
side `street`, `courtyard`, `open_space` or `unknown` by what lies in front of it along the outward normal.

Rules (all numbers from params):
- outline edges in EPSG:25833 are simplified (`simplify_m`), consecutive edges within `merge_angle_deg`
  form one side, sides shorter than `min_edge_m` are dropped;
- a side that touches another building along >= `party_wall_min_share` of its length is a party wall
  (no windows) and is not a facade;
- rays go out along the normal from points every `sample_step_m`; the first road (not in `exclude_highway`,
  not in a tunnel), street railway (`street_railways`) or rail viaduct (`street_buildings`) that is not hidden
  behind a building (`open_buildings` such as viaducts do not hide anything):
  <= `street_max_m` -> street; in (`street_max_m`, `courtyard_min_m`] -> unknown. No road within
  `courtyard_min_m`: a building within `open_space_min_m` closes the space -> courtyard, otherwise the side
  faces open ground without a street (vacant lot, square, a neighbour's grounds) -> open_space (PM 26.10.2026).
  A side gets the label of >= `majority_share` of its rays, otherwise unknown.
"""
import math
from dataclasses import asdict, dataclass

from shapely import set_precision
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import transform, unary_union

from . import HotelContext, ToolEnv, ToolResult, no_data, tool
from .geodata import to_wgs

EXPOSURES = ("street", "courtyard", "open_space", "unknown")


@dataclass
class Facade:
    facade_id: str
    geom: LineString            # EPSG:25833
    normal: tuple[float, float]  # unit outward normal
    azimuth_deg: float          # where the facade looks, 0 = grid north, clockwise
    length_m: float
    exposure: str = "unknown"   # street | courtyard | open_space | unknown
    nearest_road: str | None = None
    nearest_road_class: str | None = None
    nearest_road_dist_m: float | None = None
    rays: dict | None = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["geom_wkt"] = transform(to_wgs.transform, self.geom).wkt
        d["geom_wkt_utm"] = self.geom.wkt
        del d["geom"]
        d["normal"] = [round(c, 4) for c in self.normal]
        return d


def _polygons(geom) -> list[Polygon]:
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, MultiPolygon):
        return list(geom.geoms)
    return []


def _angle(dx: float, dy: float) -> float:
    return math.degrees(math.atan2(dy, dx))


def _adiff(a: float, b: float) -> float:
    d = abs(a - b) % 360
    return min(d, 360 - d)


def _sides(ring_coords: list, merge_angle: float) -> list[list]:
    """Groups consecutive edges of a closed ring into sides (lists of vertices)."""
    pts = ring_coords[:-1]
    n = len(pts)
    if n < 3:
        return []
    edges = []
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        if (x1 - x0) ** 2 + (y1 - y0) ** 2 > 0:
            edges.append(((x0, y0), (x1, y1), _angle(x1 - x0, y1 - y0)))
    # start at an edge that begins a new side, so that the wrap-around does not split a side in two
    start = next((i for i in range(len(edges)) if _adiff(edges[i][2], edges[i - 1][2]) > merge_angle), 0)
    edges = edges[start:] + edges[:start]
    groups: list[list] = []
    for a, b, ang in edges:
        if groups and _adiff(ang, groups[-1][0]) <= merge_angle:
            groups[-1][1].append(b)
        else:
            groups.append([ang, [a, b]])
    return [g[1] for g in groups]


def _first_hit(ray: LineString, start: Point, items: list[dict]) -> tuple[float, dict] | None:
    best = None
    for it in items:
        inter = ray.intersection(it["geom"])
        if inter.is_empty:
            continue
        d = start.distance(inter)
        if best is None or d < best[0]:
            best = (d, it)
    return best


def _is_street(it: dict, params: dict) -> bool:
    t = it["tags"]
    if t.get("tunnel") in ("yes", "building_passage") or t.get("covered") == "yes":
        return False
    hw = t.get("highway")
    if hw:
        return hw not in set(params["exclude_highway"]) and t.get("area") != "yes"
    return t.get("railway") in set(params.get("street_railways", []))


def split_facades(ctx: HotelContext, env: ToolEnv, params: dict) -> tuple[list[Facade], dict]:
    """Facade geometry without exposure labels. Returns (facades, stats)."""
    geo = env.geo
    own = ctx.building
    others = [it for _, it in geo.buildings.near(own, params["party_wall_tol_m"]) if it["id"] != ctx.building_id]
    # an outline drawn twice (building + relation) is not a neighbour
    others = [it for it in others
              if it["geom"].intersection(own).area <= 0.2 * min(it["geom"].area, own.area)]
    neigh = unary_union([it["geom"] for it in others]).buffer(params["party_wall_tol_m"]) if others else None
    facades, dropped_short, party = [], 0, 0
    k = 0
    for poly in _polygons(own):
        poly = orient(set_precision(poly.simplify(params["simplify_m"]), 0.01), 1.0)  # interior on the left
        for ring in [poly.exterior, *poly.interiors]:
            for verts in _sides(list(ring.coords), params["merge_angle_deg"]):
                line = LineString(verts)
                if line.length < params["min_edge_m"]:
                    dropped_short += 1
                    continue
                if neigh is not None and line.intersection(neigh).length >= params["party_wall_min_share"] * line.length:
                    party += 1
                    continue
                (x0, y0), (x1, y1) = verts[0], verts[-1]
                L = math.hypot(x1 - x0, y1 - y0) or line.length
                nx, ny = (y1 - y0) / L, -(x1 - x0) / L  # right-hand normal = outside
                k += 1
                facades.append(Facade(
                    facade_id=f"{ctx.hotel_id}:f{k}", geom=line, normal=(nx, ny),
                    azimuth_deg=round(math.degrees(math.atan2(nx, ny)) % 360, 1), length_m=round(line.length, 1)))
    return facades, {"sides_dropped_short": dropped_short, "party_walls": party, "neighbour_buildings": len(others)}


def label_facade(f: Facade, ctx: HotelContext, env: ToolEnv, params: dict) -> None:
    geo = env.geo
    reach = max(params["courtyard_min_m"], params["open_space_min_m"])
    step = params["sample_step_m"]
    n = max(1, int(f.length_m // step))
    labels = {e: 0 for e in EXPOSURES}
    blocked = skipped = 0
    best_road = None
    nx, ny = f.normal
    for i in range(n):
        p = f.geom.interpolate((i + 0.5) * f.length_m / n)
        start = Point(p.x + nx * 0.3, p.y + ny * 0.3)
        ray = LineString([start, (start.x + nx * reach, start.y + ny * reach)])
        b_all = geo.buildings.intersecting(ray)
        # a viaduct or bridge mapped as building=* is open structure: it does not close a yard, it carries traffic
        b = _first_hit(ray, start, [it for it in b_all if it["tags"].get("building") not in set(params["open_buildings"])])
        if b is not None and b[0] < 0.01:
            skipped += 1  # the ray starts inside an adjoining building: this part of the side has no window
            continue
        roads = [it for it in geo.highways.intersecting(ray) + geo.railways.intersecting(ray) if _is_street(it, params)]
        roads += [it for it in b_all if it["tags"].get("building") in set(params["street_buildings"])]
        r = _first_hit(ray, start, roads)
        if r is not None and ((b is not None and b[0] < r[0]) or r[0] > params["courtyard_min_m"]):
            r = None  # road hidden behind a building or farther than courtyard_min_m
        if b is not None and r is None:
            blocked += 1
        if r is None:
            closed = b is not None and b[0] <= params["open_space_min_m"]
            labels["courtyard" if closed else "open_space"] += 1
        elif r[0] <= params["street_max_m"]:
            labels["street"] += 1
        else:
            labels["unknown"] += 1
        if r is not None and (best_road is None or r[0] < best_road[0]):
            best_road = r
    counted = n - skipped
    top = max(labels, key=labels.get)
    f.exposure = top if counted and labels[top] >= params["majority_share"] * counted else "unknown"
    if best_road is not None:
        d, it = best_road
        f.nearest_road = it["tags"].get("name") or it["id"]
        t = it["tags"]
        f.nearest_road_class = t.get("highway") or (f"railway={t['railway']}" if t.get("railway") else f"building={t.get('building')}")
        f.nearest_road_dist_m = round(d + 0.3, 1)
    f.rays = {**labels, "total": n, "inside_neighbour": skipped, "blocked_by_building": blocked}


@tool("facade_exposure")
def facade_exposure(ctx: HotelContext, params: dict, env: ToolEnv) -> ToolResult:
    if env.geo is None:
        return no_data("no OSM data")
    if ctx.building is None:
        return no_data("no building outline", building_contour=False)
    if not env.geo.covers(ctx.building, max(params["courtyard_min_m"], params["open_space_min_m"])):
        return no_data("building outside the extracted OSM box")
    facades, stats = split_facades(ctx, env, params)
    if not facades:
        return no_data("no facades after splitting the outline", building_contour=True, **stats)
    for f in facades:
        label_facade(f, ctx, env, params)
    ctx.facades = facades
    counts = {e: sum(1 for f in facades if f.exposure == e) for e in EXPOSURES}
    return ToolResult(
        value={f.facade_id: f.exposure for f in facades},
        completeness=1.0,
        evidence={"building_contour": True, "building_id": ctx.building_id, "params": params, **stats,
                  "counts": counts, "has_street": counts["street"] > 0, "has_courtyard": counts["courtyard"] > 0,
                  "has_open_space": counts["open_space"] > 0,
                  "facades": [f.to_dict() for f in facades]},
        source_version=env.geo.source_version,
    )
