"""Tool unit tests on synthetic inputs: no input -> value=None, completeness=0; each rule of guide 5 / 2a."""
import sys
from datetime import date
from pathlib import Path

import pytest
from shapely.geometry import LineString, Point, box
from shapely.strtree import STRtree

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.core.loader import KNOWN_TOOLS, load_registry  # noqa: E402
from backend.tools import TOOLS, HotelContext, ToolEnv  # noqa: E402
from backend.tools.geodata import GeoData, Layer  # noqa: E402
from backend.tools.gtfs import GtfsIndex  # noqa: E402
from backend.tools.noise import NoisePoints, db_to_score  # noqa: E402
from backend.tools.opening_hours import opening_hours_at  # noqa: E402

REG = load_registry()


def params(key, method):
    return REG.characteristics[key].tools[method].params


def geo(buildings=(), highways=(), railways=(), features=()):
    mk = lambda rows: Layer([dict(r) for r in rows]).build()  # noqa: E731
    return GeoData(buildings=mk(buildings), highways=mk(highways), railways=mk(railways), features=mk(features),
                   source_version="test")


def item(id_, geom, area=False, **tags):
    return {"id": id_, "geom": geom, "area": area, "tags": tags}


# ---------------------------------------------------------------- registry

def test_tools_register_themselves_and_loader_uses_them():
    assert {"facade_exposure", "noise_map_at_facade", "facade_noise", "osm_features_in_radius",
            "gtfs_stop_frequency"} <= set(TOOLS)
    assert "sun_on_facade" not in TOOLS and "opening_hours_at" not in TOOLS  # Could; a function, not a tool (R-35)
    assert KNOWN_TOOLS == frozenset(TOOLS)


# ---------------------------------------------------------------- no input -> None, 0

@pytest.mark.parametrize("key,method", [
    ("room_exposure", "computed_geo"), ("quiet_night", "open_data"), ("quiet_night", "computed_geo"),
    ("food_nearby", "computed_geo"), ("green_nearby", "computed_geo"), ("kids_infra_nearby", "computed_geo"),
    ("business_nearby", "computed_geo"), ("transit_frequency", "open_data")])
def test_no_input_data_gives_none_and_zero(key, method):
    spec = REG.characteristics[key].tools[method]
    ctx = HotelContext(hotel_id="h", point=Point(0, 0), building=box(-10, -10, 10, 10), building_id="b")
    r = TOOLS[spec.tool](ctx, spec.params, ToolEnv())
    assert r.value is None and r.completeness == 0


def test_facade_exposure_without_outline_is_unknown():
    r = TOOLS["facade_exposure"](HotelContext(hotel_id="h", point=Point(0, 0)), params("room_exposure", "computed_geo"),
                                 ToolEnv(geo=geo()))
    assert r.value is None and r.completeness == 0 and r.evidence["building_contour"] is False


# ---------------------------------------------------------------- facade_exposure

def block_env():
    """A 20x20 m building: a street 8 m north of it, a neighbour glued on the east side, a yard to the south
    closed by a rear building 15 m away, open to the west for 40 m."""
    hotel = box(0, 0, 20, 20)
    return hotel, geo(
        buildings=[item("b", hotel, True, building="hotel"),
                   item("east", box(20, 0, 35, 20), True, building="yes"),
                   item("rear", box(-5, -25, 40, -15), True, building="yes"),
                   item("rear_road_bld", box(-5, -60, 40, -45), True, building="yes")],
        highways=[item("w1", LineString([(-50, 28), (80, 28)]), highway="secondary", name="Hauptstr"),
                  item("w2", LineString([(-50, -35), (80, -35)]), highway="residential", name="Hinterstr"),
                  item("w3", LineString([(-6, -10), (-6, 30)]), highway="footway")])


def test_facade_exposure_street_courtyard_party_wall():
    hotel, g = block_env()
    ctx = HotelContext(hotel_id="h", point=Point(10, 10), building=hotel, building_id="b")
    r = TOOLS["facade_exposure"](ctx, params("room_exposure", "computed_geo"), ToolEnv(geo=g))
    by_az = {round(f["azimuth_deg"]): f for f in r.evidence["facades"]}
    assert set(by_az) == {0, 180, 270}                 # east side is a party wall
    assert r.evidence["party_walls"] == 1
    assert by_az[0]["exposure"] == "street" and by_az[0]["nearest_road"] == "Hauptstr"
    assert by_az[180]["exposure"] == "courtyard"       # Hinterstr is hidden behind the rear building
    assert by_az[270]["exposure"] == "open_space"      # only a footway and open ground to the west
    assert r.completeness == 1 and r.evidence["has_street"] and r.evidence["has_courtyard"]
    assert len(ctx.facades) == 3


def test_facade_exposure_wide_courtyard_vs_open_ground():
    """No street within courtyard_min_m: a building within open_space_min_m makes a courtyard, none - open ground."""
    hotel = box(0, 0, 20, 20)
    p = params("room_exposure", "computed_geo")
    d = (p["courtyard_min_m"] + p["open_space_min_m"]) / 2   # beyond 30 m, within 40 m
    g = geo(buildings=[item("b", hotel, True, building="hotel"), item("wing", box(-10, 20 + d, 30, 30 + d), True, building="yes")])
    ctx = HotelContext(hotel_id="h", point=Point(10, 10), building=hotel, building_id="b")
    r = TOOLS["facade_exposure"](ctx, p, ToolEnv(geo=g))
    by_az = {round(f["azimuth_deg"]): f["exposure"] for f in r.evidence["facades"]}
    assert by_az[0] == "courtyard" and by_az[180] == "open_space"
    assert r.evidence["has_open_space"] and r.evidence["counts"]["open_space"] == 3


def test_facade_exposure_unknown_between_thresholds():
    hotel = box(0, 0, 20, 20)
    g = geo(buildings=[item("b", hotel, True, building="hotel")],
            highways=[item("w", LineString([(-50, 45), (80, 45)]), highway="tertiary")])  # 25 m north
    ctx = HotelContext(hotel_id="h", point=Point(10, 10), building=hotel, building_id="b")
    r = TOOLS["facade_exposure"](ctx, params("room_exposure", "computed_geo"), ToolEnv(geo=g))
    assert {f["exposure"] for f in r.evidence["facades"] if round(f["azimuth_deg"]) == 0} == {"unknown"}


# ---------------------------------------------------------------- noise tools

def test_db_to_score_scale():
    p = params("quiet_night", "open_data")
    assert db_to_score(p["quiet_db"] - 5, p) == 1 and db_to_score(p["loud_db"] + 5, p) == 0
    assert 0 < db_to_score((p["quiet_db"] + p["loud_db"]) / 2, p) < 1


def test_noise_map_assigns_points_to_nearest_facade():
    hotel, g = block_env()
    ctx = HotelContext(hotel_id="h", point=Point(10, 10), building=hotel, building_id="b")
    TOOLS["facade_exposure"](ctx, params("room_exposure", "computed_geo"), ToolEnv(geo=g))
    pts = [Point(5, 21), Point(15, 21), Point(10, -1), Point(100, 100)]
    props = [{"ges_n": 64.0}, {"ges_n": 62.0}, {"ges_n": 41.0}, {"ges_n": 70.0}]
    noise = NoisePoints(points=pts, props=props, tree=STRtree(pts), version="test")
    r = TOOLS["noise_map_at_facade"](ctx, params("quiet_night", "open_data"), ToolEnv(geo=g, noise=noise))
    f = {round(x.azimuth_deg): x.facade_id for x in ctx.facades}
    assert r.evidence["facades"][f[0]]["db"] == 63.0 and r.evidence["facades"][f[180]]["db"] == 41.0
    assert f[270] not in r.value and r.completeness == pytest.approx(2 / 3, abs=1e-3)
    assert r.value[f[0]] < r.value[f[180]]  # street side is louder -> lower score


def test_facade_noise_street_louder_than_screened_yard():
    hotel, g = block_env()
    ctx = HotelContext(hotel_id="h", point=Point(10, 10), building=hotel, building_id="b")
    TOOLS["facade_exposure"](ctx, params("room_exposure", "computed_geo"), ToolEnv(geo=g))
    r = TOOLS["facade_noise"](ctx, params("quiet_night", "computed_geo"), ToolEnv(geo=g))
    f = {round(x.azimuth_deg): x.facade_id for x in ctx.facades}
    north, south = r.evidence["facades"][f[0]], r.evidence["facades"][f[180]]
    assert north["db_estimate"] > south["db_estimate"]
    assert north["top_sources"][0]["source"] == "highway=secondary" and not north["top_sources"][0]["screened"]
    assert all(s["screened"] for s in south["top_sources"] if s["name"] == "Hinterstr")


def test_facade_noise_counts_open_or_unknown_venues_only():
    hotel = box(0, 0, 20, 20)
    g = geo(buildings=[item("b", hotel, True, building="hotel")],
            features=[item("club", Point(10, 40), amenity="nightclub", opening_hours="Fr,Sa 23:00-06:00"),
                      item("cafe_bar", Point(12, 40), amenity="bar", opening_hours="Mo-Su 10:00-20:00"),
                      item("pub", Point(8, 40), amenity="pub")])
    ctx = HotelContext(hotel_id="h", point=Point(10, 10), building=hotel, building_id="b")
    TOOLS["facade_exposure"](ctx, params("room_exposure", "computed_geo"), ToolEnv(geo=g))
    r = TOOLS["facade_noise"](ctx, params("quiet_night", "computed_geo"), ToolEnv(geo=g))
    assert r.evidence["venues"] == {"open": 1, "closed": 1, "hours_unknown": 1}


# ---------------------------------------------------------------- opening_hours_at

@pytest.mark.parametrize("oh,at,expected", [
    ("Mo-Fr 08:00-20:00; Sa 09:00-14:00", "Fri 23:00", False),
    ("Mo-Su 18:00-02:00", "Sat 01:00", True),       # past midnight, previous day
    ("Fr,Sa 20:00-26:00", "Sat 01:00", True),
    ("24/7", "Fri 23:00", True),
    ("Mo-Th 10:00-22:00; Fr-Sa 10:00-24:00", "Fri 23:00", True),
    ("Mo-Fr 08:00-12:00,13:00-18:00; PH off", "Fri 23:00", False),
    ("Mo-Su 10:00-23:00; Fr off", "Fri 22:00", False),  # later rule overrides
    ("sunrise-sunset", "Fri 23:00", None),          # not parsed -> unknown, never "closed"
    ("Mo-Sa 10:00+", "Fri 23:00", None),
    (None, "Fri 23:00", None),
])
def test_opening_hours_at(oh, at, expected):
    assert opening_hours_at(oh, at) is expected


# ---------------------------------------------------------------- osm_features_in_radius

def features_env():
    hotel = box(0, 0, 10, 10)
    return hotel, geo(
        buildings=[item("b", hotel, True, building="hotel"), item("ob", box(100, 0, 140, 40), True, building="office")],
        features=[
            item("cafe1", Point(50, 5), amenity="cafe", opening_hours="Mo-Su 08:00-24:00"),
            item("cafe2", Point(60, 5), amenity="cafe", opening_hours="Mo-Fr 08:00-18:00"),
            item("rest", Point(70, 5), amenity="restaurant"),
            item("spati", Point(5, 290), shop="convenience", opening_hours="24/7"),
            item("far", Point(500, 5), amenity="cafe", opening_hours="24/7"),
            item("off_in_bld", Point(120, 20), office="lawyer"),
            item("off_out", Point(200, 5), office="notary"),
            item("small_park", box(0, 30, 20, 50), True, leisure="park"),
            item("park", box(0, 400, 100, 500), True, leisure="park"),
            item("play", Point(5, 150), leisure="playground"),
        ])


def ctx_of(hotel):
    return HotelContext(hotel_id="h", point=hotel.centroid, building=hotel, building_id="b")


def test_food_counts_open_places_and_completeness():
    hotel, g = features_env()
    r = TOOLS["osm_features_in_radius"](ctx_of(hotel), params("food_nearby", "computed_geo"), ToolEnv(geo=g))
    assert r.value == 2                        # cafe1 (till 24:00) and the 24/7 Späti; "far" is outside 300 m
    assert r.evidence["total_in_radius"] == 4
    assert r.completeness == 0.75              # rest has no opening_hours


def test_green_nearest_with_min_area_and_censoring():
    hotel, g = features_env()
    p = params("green_nearby", "computed_geo")
    r = TOOLS["osm_features_in_radius"](ctx_of(hotel), p, ToolEnv(geo=g))
    assert r.value == 390.0 and r.evidence["object_found"]   # small park (400 m2) is below min_area_m2
    r = TOOLS["osm_features_in_radius"](ctx_of(hotel), {**p, "radius_m": 200}, ToolEnv(geo=g))
    assert r.value == 200.0 and r.evidence["censored"] and not r.evidence["object_found"]


def test_kids_categories_each_in_own_radius():
    hotel, g = features_env()
    r = TOOLS["osm_features_in_radius"](ctx_of(hotel), params("kids_infra_nearby", "computed_geo"), ToolEnv(geo=g))
    assert r.value == 1 and r.evidence["categories"]["playground"]["found"]
    assert not r.evidence["categories"]["pharmacy"]["found"]


def test_business_does_not_count_office_inside_office_building():
    hotel, g = features_env()
    r = TOOLS["osm_features_in_radius"](ctx_of(hotel), params("business_nearby", "computed_geo"), ToolEnv(geo=g))
    assert r.value == 2 and r.evidence["nodes_inside_matched_areas_skipped"] == 1   # office building + notary


# ---------------------------------------------------------------- gtfs_stop_frequency

def test_gtfs_counts_unique_trips_and_service_day_after_midnight():
    stops = [{"id": "s1", "name": "A", "parent": "P", "x": 0, "y": 50}, {"id": "s2", "name": "A", "parent": "P", "x": 0, "y": 80},
             {"id": "far", "name": "Z", "parent": None, "x": 0, "y": 5000}]
    deps = {"s1": [["t1", 1 * 3600], ["t2", 25 * 3600 + 1800], ["t3", 9 * 3600], ["wkend", 2 * 3600]],
            "s2": [["t1", 1 * 3600 + 60]],                 # same trip at the next stop: counted once
            "far": [["t4", 2 * 3600]]}
    trips = {"t1": ["wk", "r1"], "t2": ["wk", "r2"], "t3": ["wk", "r1"], "t4": ["wk", "r1"], "wkend": ["we", "r2"]}
    cal = {"wk": [1, 1, 1, 1, 1, 0, 0, "20261001", "20261231"], "we": [0, 0, 0, 0, 0, 1, 1, "20261001", "20261231"]}
    g = GtfsIndex(stops=stops, tree=STRtree([Point(s["x"], s["y"]) for s in stops]), departures=deps, trips=trips,
                  routes={"r1": [900, "M1"], "r2": [700, "N2"]}, calendar=cal, exceptions={}, version="test",
                  feed_start="20261001", feed_end="20261231")
    assert g.ref_date(2) == date(2026, 10, 14)
    ctx = HotelContext(hotel_id="h", point=Point(0, 0))
    r = TOOLS["gtfs_stop_frequency"](ctx, params("transit_frequency", "open_data"), ToolEnv(gtfs=g))
    # night 0-5 on Wednesday: t1 (Wed 01:00) + t2 (Tue service 25:30 = Wed 01:30) = 2 trips / 5 h
    assert r.value == 0.4
    assert r.evidence["night_weekday_by_mode"] == {"tram": 1, "bus": 1}
    assert r.evidence["day_weekday_trips_per_h"] == round(1 / 12, 2)
    assert r.evidence["night_weekend_trips_per_h"] == 0.2      # "wkend" on Sunday 02:00
    assert r.evidence["stops_in_radius"] == 2 and r.completeness == 1
