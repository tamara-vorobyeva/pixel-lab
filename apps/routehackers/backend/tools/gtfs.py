"""gtfs_stop_frequency (K09): unique trips per hour departing from stops within `radius_m` (VBB GTFS).

Value (R-34): mean unique trips per hour at night `night_hours` on a weekday (a trip passing two nearby stops
counts once). Evidence: daytime `day_hours` on the same weekday, weekend night, split by mode, the stops.
Service days follow GTFS: a departure at 25:30 of Tuesday's service is Wednesday 01:30.
Reference dates are picked from the feed itself (first Wednesday / Sunday at least 7 days after the feed start),
so the result is reproducible for one feed version.

The zone cut of the feed is built by backend/pipeline/extract_zone_gtfs.py -> data/raw/gtfs_zone.json.
"""
import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from shapely.geometry import Point
from shapely.strtree import STRtree

from . import HotelContext, ToolEnv, ToolResult, no_data, tool

ROOT = Path(__file__).resolve().parents[2]
GTFS_ZONE = ROOT / "data" / "raw" / "gtfs_zone.json"


def mode_of(route_type: int) -> str:
    t = int(route_type)
    if t in (0, 900) or 900 <= t < 1000:
        return "tram"
    if t == 109:
        return "s_bahn"
    if t in (1, 400, 401, 402, 403, 404, 405):
        return "u_bahn"
    if t == 2 or 100 <= t < 200:
        return "rail"
    if t == 3 or 700 <= t < 800 or 200 <= t < 300:
        return "bus"
    if t == 4 or 1000 <= t < 1100 or t == 1200:
        return "ferry"
    return f"other_{t}"


@dataclass
class GtfsIndex:
    stops: list[dict]               # {id, name, parent, x, y}
    tree: STRtree
    departures: dict[str, list]     # stop_id -> [[trip_id, seconds], ...]
    trips: dict[str, list]          # trip_id -> [service_id, route_id]
    routes: dict[str, list]         # route_id -> [route_type, short_name]
    calendar: dict[str, list]       # service_id -> [mon..sun (7 ints), start, end]
    exceptions: dict[str, dict]     # service_id -> {yyyymmdd: 1 added | 2 removed}
    version: str
    feed_start: str
    feed_end: str

    def active(self, service_id: str, d: date) -> bool:
        ds = d.strftime("%Y%m%d")
        ex = self.exceptions.get(service_id, {}).get(ds)
        if ex is not None:
            return ex == 1
        c = self.calendar.get(service_id)
        return bool(c and c[7] <= ds <= c[8] and c[d.weekday()])

    def ref_date(self, weekday: int) -> date:
        d = date.fromisoformat(f"{self.feed_start[:4]}-{self.feed_start[4:6]}-{self.feed_start[6:]}") + timedelta(days=7)
        while d.weekday() != weekday:
            d += timedelta(days=1)
        return d


def load_gtfs(path: str | Path = GTFS_ZONE) -> GtfsIndex | None:
    path = Path(path)
    if not path.exists():
        return None
    d = json.loads(path.read_text(encoding="utf-8"))
    stops = d["stops"]
    return GtfsIndex(stops=stops, tree=STRtree([Point(s["x"], s["y"]) for s in stops]), departures=d["departures"],
                     trips=d["trips"], routes=d["routes"], calendar=d["calendar"], exceptions=d["exceptions"],
                     version=d["version"], feed_start=d["feed_start"], feed_end=d["feed_end"])


def _window(g: GtfsIndex, stop_ids: list[str], day: date, h0: int, h1: int) -> tuple[set, dict]:
    """Unique trips departing in [h0, h1) of calendar day `day` (incl. previous service day after 24:00)."""
    lo, hi = h0 * 3600, h1 * 3600
    prev = day - timedelta(days=1)
    trips, by_mode = set(), {}
    for sid in stop_ids:
        for trip_id, sec in g.departures.get(sid, []):
            if lo <= sec < hi:
                sday = day
            elif lo <= sec - 86400 < hi:
                sday = prev
            else:
                continue
            service_id, route_id = g.trips[trip_id]
            if trip_id in trips or not g.active(service_id, sday):
                continue
            trips.add(trip_id)
            m = mode_of(g.routes[route_id][0])
            by_mode[m] = by_mode.get(m, 0) + 1
    return trips, by_mode


def _per_hour(n: int, h0: int, h1: int) -> float:
    return round(n / (h1 - h0), 2)


@tool("gtfs_stop_frequency")
def gtfs_stop_frequency(ctx: HotelContext, params: dict, env: ToolEnv) -> ToolResult:
    g = env.gtfs
    if g is None:
        return no_data("no GTFS feed loaded")
    ref = ctx.building if ctx.building is not None else ctx.point
    if ref is None:
        return no_data("no hotel geometry")
    r = params["radius_m"]
    idx = [int(i) for i in g.tree.query(ref.buffer(r))]
    near = sorted(((Point(g.stops[i]["x"], g.stops[i]["y"]).distance(ref), g.stops[i]) for i in idx),
                  key=lambda x: x[0])
    near = [(d, s) for d, s in near if d <= r]
    stop_ids = [s["id"] for _, s in near]
    if params.get("weekday", "weekday") != "weekday":
        raise ValueError("only weekday: weekday is supported (R-34)")
    wd = g.ref_date(2)   # Wednesday: night Tue -> Wed
    we = g.ref_date(6)   # Sunday: night Sat -> Sun
    n0, n1 = params["night_hours"]
    d0, d1 = params["day_hours"]
    night, night_modes = _window(g, stop_ids, wd, n0, n1)
    day, day_modes = _window(g, stop_ids, wd, d0, d1)
    wnight, wnight_modes = _window(g, stop_ids, we, n0, n1)
    stations = {}
    for d, s in near:
        key = s.get("parent") or s["name"]  # VBB platforms often have no parent_station
        st = stations.setdefault(key, {"name": s["name"], "dist_m": round(d), "platforms": 0})
        st["platforms"] += 1
    ev = {
        "params": params, "feed": {"version": g.version, "start": g.feed_start, "end": g.feed_end},
        "reference_dates": {"weekday_night": wd.isoformat(), "weekend_night": we.isoformat()},
        "stops_in_radius": len(near), "stations": sorted(stations.values(), key=lambda s: s["dist_m"])[:15],
        "night_weekday_trips_per_h": _per_hour(len(night), n0, n1), "night_weekday_by_mode": night_modes,
        "day_weekday_trips_per_h": _per_hour(len(day), d0, d1), "day_weekday_by_mode": day_modes,
        "night_weekend_trips_per_h": _per_hour(len(wnight), n0, n1), "night_weekend_by_mode": wnight_modes,
        "object_found": bool(near),
    }
    return ToolResult(value=_per_hour(len(night), n0, n1), completeness=1.0, evidence=ev, source_version=g.version)
