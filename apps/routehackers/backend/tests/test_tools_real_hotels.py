"""Tools on three hotels of the key ten, checked by hand against the OSM map on 2026-10-26
(eval/room-exposure-map.html). Fixtures: backend/tests/fixtures/<hotel_id>.json, cut by
backend/pipeline/make_test_fixtures.py (OSM © OpenStreetMap contributors, ODbL; noise map dl-de-zero-2.0).

Hand check:
- Motel One Berlin-Hackescher Markt: corner building; SW sides on Dircksenstraße and the SE side on
  Rosa-Luxemburg-Straße are street sides; NW and NE sides face the inside of the block.
- Hotel MANI by AMANO: N side on Torstraße is the only street side; E and S sides face the yard; W is a party wall.
- Generator Berlin Mitte: N side on Oranienburger Straße (tram) is a street side; the wings behind face yards.
"""
import json
import sys
from pathlib import Path

import pytest
from shapely import wkt
from shapely.strtree import STRtree

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.core.loader import load_registry  # noqa: E402
from backend.tools import TOOLS, HotelContext, ToolEnv  # noqa: E402
from backend.tools.geodata import GeoData, _layer  # noqa: E402
from backend.tools.noise import NoisePoints  # noqa: E402

FIX = Path(__file__).with_name("fixtures")
REG = load_registry()


def load(hotel_id):
    d = json.loads((FIX / f"{hotel_id}.json").read_text(encoding="utf-8"))
    geo = GeoData(buildings=_layer(d["buildings"]), highways=_layer(d["highways"]), railways=_layer(d["railways"]),
                  features=_layer(d["features"]), source_version=d["source_version"], bbox_utm=tuple(d["bbox_utm"]))
    pts = [wkt.loads(f"POINT ({c[0]} {c[1]})") for c, _ in d["noise_points"]]
    noise = NoisePoints(points=pts, props=[p for _, p in d["noise_points"]], tree=STRtree(pts), version="test")
    h = d["hotel"]
    ctx = HotelContext(hotel_id=h["hotel_id"], point=wkt.loads(h["point_wkt"]), building=wkt.loads(h["building_wkt"]),
                       building_id=h["building_id"])
    return ctx, ToolEnv(geo=geo, noise=noise)


def spec(key, method):
    s = REG.characteristics[key].tools[method]
    return TOOLS[s.tool], s.params


def exposures(hotel_id):
    ctx, env = load(hotel_id)
    fn, p = spec("room_exposure", "computed_geo")
    r = fn(ctx, p, env)
    return ctx, env, r, [(f["azimuth_deg"], f["exposure"], f["nearest_road"]) for f in r.evidence["facades"]]


def facing(rows, lo, hi):
    return [r for r in rows if lo <= r[0] < hi]


def test_motel_one_corner_building():
    _, _, r, rows = exposures("osm_way_23748095")
    assert r.completeness == 1 and r.evidence["building_contour"]
    sw, se = facing(rows, 190, 240), facing(rows, 95, 135)
    assert sw and all(e == "street" and road == "Dircksenstraße" for _, e, road in sw)
    assert se and all(e == "street" and road == "Rosa-Luxemburg-Straße" for _, e, road in se)
    inner = facing(rows, 270, 360) + facing(rows, 0, 60)
    assert inner and all(e == "courtyard" for _, e, _ in inner)


def test_mani_one_street_side_rest_yard():
    _, _, r, rows = exposures("osm_way_24531220")
    street = [x for x in rows if x[1] == "street"]
    assert len(street) == 1 and street[0][2] == "Torstraße" and (street[0][0] > 330 or street[0][0] < 30)
    assert all(e == "courtyard" for _, e, _ in facing(rows, 60, 200))
    assert r.evidence["party_walls"] >= 1


def test_generator_street_front_and_yard_wings():
    _, _, r, rows = exposures("osm_node_3780384061")
    street = [x for x in rows if x[1] == "street"]
    assert len(street) == 1 and 0 <= street[0][0] < 45                # N side, Oranienburger Straße (tram)
    assert r.evidence["has_courtyard"] and r.evidence["counts"]["courtyard"] >= 5


@pytest.mark.parametrize("hotel_id", ["osm_way_23748095", "osm_way_24531220", "osm_node_3780384061"])
def test_street_sides_louder_than_yard_sides_in_both_noise_sources(hotel_id):
    ctx, env, _, _ = exposures(hotel_id)
    for method in ("open_data", "computed_geo"):
        fn, p = spec("quiet_night", method)
        r = fn(ctx, p, env)
        assert r.value, method
        street = [r.value[f.facade_id] for f in ctx.facades if f.exposure == "street" and f.facade_id in r.value]
        yard = [r.value[f.facade_id] for f in ctx.facades if f.exposure == "courtyard" and f.facade_id in r.value]
        assert street and yard
        assert max(street) < min(yard), (method, street, yard)       # score: higher = quieter
        assert all(0 <= v <= 1 for v in r.value.values())


def test_schoenhouse_demo_conflict_stays_a_conflict():
    """Demo conflict (PM 26.10.2026): courtyard sides f2 and f3 of Schoenhouse by limehome, noise map ~40 dB vs OSM
    estimate ~51 dB, difference 0.41 and 0.43 at conflict_tolerance 0.4. The margin is small: if a change of
    facade_noise parameters (or of the tolerance) removes it, this test fails - then use the R-26 fallback
    (a scripted hotelier answer with demo_scenario: true) or restore the parameters; do not tune them to keep the demo."""
    ctx, env, _, _ = exposures("osm_node_11690717085")
    tol = REG.characteristics["quiet_night"].conflict_tolerance
    fn_a, p_a = spec("quiet_night", "open_data")
    fn_b, p_b = spec("quiet_night", "computed_geo")
    a, b = fn_a(ctx, p_a, env), fn_b(ctx, p_b, env)
    sides = {round(f.azimuth_deg): f for f in ctx.facades}
    found = []
    for az in (206, 111):
        f = next(f for k, f in sides.items() if abs(k - az) <= 5)
        assert f.exposure == "courtyard"
        assert a.evidence["facades"][f.facade_id]["points_from"] == "own"   # own noise-map points, not a neighbour's
        diff = abs(a.value[f.facade_id] - b.value[f.facade_id])
        assert a.value[f.facade_id] > b.value[f.facade_id]                  # map quieter than the OSM estimate
        assert diff > tol, (f.facade_id, round(diff, 3), tol)
        found.append(f.facade_id)
    assert len(found) == 2
