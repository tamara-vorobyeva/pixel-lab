"""osm_features_in_radius (K07, K13, K14, K16): one parameterised tool for many characteristics (obligatory 4).

params:
  tags: {key: [values] | ["*"]}   objects matching any key/value pair
  radius_m                         search radius from the building outline (or the hotel point)
  value: count | nearest_m | categories_found   what becomes ToolResult.value (default count)
  min_area_m2                      only areas at least this large (nodes are skipped)
  open_at: "Fri 23:00"             count only places open at that time (opening_hours_at);
                                   completeness = share of places whose opening_hours could be read
  categories: [{name, tags, radius_m}]   value = number of categories found, each in its own radius
  skip_nodes_inside_matched_buildings     a matched node inside a matched area is not counted twice
  breakdown_by: [tag keys]         evidence: counts by tag value
  context: {name: {tags, radius_m}}       evidence only: nearest object and count, not part of the value
nearest_m with nothing in the radius -> value = radius_m with evidence.censored = true ("not closer than").
"""
from collections import Counter

from . import HotelContext, ToolEnv, ToolResult, no_data, tool
from .opening_hours import opening_hours_at

LIST_LIMIT = 30


def _match(tags: dict, spec: dict) -> bool:
    for k, vals in spec.items():
        v = tags.get(k)
        if v is not None and ("*" in vals or v in vals):
            return True
    return False


def find(env: ToolEnv, ref, spec: dict, radius: float, min_area: float | None = None) -> list[tuple[float, dict]]:
    layers = [env.geo.features] + ([env.geo.buildings] if "building" in spec else [])
    seen, out = set(), []
    for layer in layers:
        for d, it in layer.near(ref, radius):
            if it["id"] in seen or not _match(it["tags"], spec):
                continue
            if min_area is not None and (not it["area"] or it["geom"].area < min_area):
                continue
            seen.add(it["id"])
            out.append((d, it))
    out.sort(key=lambda x: x[0])
    return out


def _brief(d: float, it: dict, extra: dict | None = None) -> dict:
    t = it["tags"]
    kind = next((f"{k}={t[k]}" for k in ("amenity", "shop", "leisure", "office", "landuse", "building", "healthcare")
                 if k in t), None)
    return {"id": it["id"], "name": t.get("name"), "kind": kind, "dist_m": round(d, 1), **(extra or {})}


@tool("osm_features_in_radius")
def osm_features_in_radius(ctx: HotelContext, params: dict, env: ToolEnv) -> ToolResult:
    if env.geo is None:
        return no_data("no OSM data")
    ref = ctx.building if ctx.building is not None else ctx.point
    if ref is None:
        return no_data("no hotel geometry")
    max_r = max([params.get("radius_m", 0)] + [c["radius_m"] for c in params.get("categories", [])])
    if not env.geo.covers(ref, max_r):
        return no_data("hotel radius leaves the extracted OSM box", radius_m=max_r)
    ev: dict = {"params": params, "building_contour": ctx.building is not None}
    mode = params.get("value", "categories_found" if "categories" in params else "count")

    if mode == "categories_found":
        cats = {}
        for c in params["categories"]:
            hits = find(env, ref, c["tags"], c["radius_m"])
            cats[c["name"]] = {"found": bool(hits), "count": len(hits), "radius_m": c["radius_m"],
                               "nearest": _brief(*hits[0]) if hits else None}
        value = sum(1 for c in cats.values() if c["found"])
        ev.update(categories=cats, object_found=value > 0)
        return ToolResult(value=value, completeness=1.0, evidence=ev, source_version=env.geo.source_version)

    radius = params["radius_m"]
    hits = find(env, ref, params["tags"], radius, params.get("min_area_m2"))
    if params.get("skip_nodes_inside_matched_buildings"):
        areas = [it["geom"] for _, it in hits if it["area"]]
        before = len(hits)
        hits = [(d, it) for d, it in hits if it["area"] or not any(a.covers(it["geom"]) for a in areas)]
        ev["nodes_inside_matched_areas_skipped"] = before - len(hits)
    ev["total_in_radius"] = len(hits)
    completeness = 1.0

    if params.get("open_at"):
        at = params["open_at"]
        states = [(d, it, opening_hours_at(it["tags"].get("opening_hours"), at)) for d, it in hits]
        with_tag = sum(1 for _, it, _ in states if it["tags"].get("opening_hours"))
        parsed = [s for s in states if s[2] is not None]
        open_ = [s for s in states if s[2] is True]
        completeness = len(parsed) / len(states) if states else 1.0
        ev.update(open_at=at, with_opening_hours=with_tag, opening_hours_parsed=len(parsed),
                  opening_hours_unparsed=with_tag - len(parsed), open_count=len(open_),
                  open_places=[_brief(d, it) for d, it, _ in open_[:LIST_LIMIT]],
                  unknown_hours=[_brief(d, it) for d, it, s in states if s is None][:LIST_LIMIT])
        counted = [(d, it) for d, it, _ in open_]
    else:
        counted = hits

    if params.get("breakdown_by"):
        ev["breakdown"] = {k: dict(Counter(it["tags"][k] for _, it in counted if k in it["tags"]).most_common())
                           for k in params["breakdown_by"]}
    for name, c in (params.get("context") or {}).items():
        ch = find(env, ref, c["tags"], c["radius_m"])
        ev.setdefault("context", {})[name] = {"count": len(ch), "radius_m": c["radius_m"],
                                              "nearest": _brief(*ch[0]) if ch else None}
    ev["object_found"] = bool(counted)
    ev["nearest"] = _brief(*counted[0]) if counted else None
    ev["objects"] = [_brief(d, it) for d, it in counted[:LIST_LIMIT]]

    if mode == "count":
        value = len(counted)
    elif mode == "nearest_m":
        ev["censored"] = not counted
        value = round(counted[0][0], 1) if counted else float(radius)
    else:
        raise ValueError(f"unknown value mode {mode!r}")
    return ToolResult(value=value, completeness=round(completeness, 3), evidence=ev,
                      source_version=env.geo.source_version)
