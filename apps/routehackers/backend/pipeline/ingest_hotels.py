"""Session 1: hotels of the Hackescher Markt zone from the Geofabrik Berlin extract.

Steps (CLAUDE.md section 3, guide section 4):
  1. download berlin-latest.osm.pbf into data/raw/ (not in git);
  2. take the station coordinates from the extract -> data/zone.yaml;
  3. select tourism=hotel|hostel|guest_house|motel|apartment in the circle, link to building outlines
     -> data/hotels_zone.json;
  4. write eval/osm-coverage.md and eval/key-hotel-candidates.md (all numbers computed here).

Run from the repo root: .venv/Scripts/python -X utf8 backend/pipeline/ingest_hotels.py
Re-runnable without manual steps. Needs backend/requirements.txt.
"""
import json
import logging
import math
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path

import osmium
import yaml
from pyproj import Transformer
from shapely import wkb
from shapely.geometry import Point
from shapely.ops import transform
from shapely.strtree import STRtree

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("ingest_hotels")

ROOT = Path(__file__).resolve().parents[2]
PBF = ROOT / "data" / "raw" / "berlin-latest.osm.pbf"
PBF_URL = "https://download.geofabrik.de/europe/germany/berlin-latest.osm.pbf"
NOISE_POINTS = ROOT / "data" / "raw" / "noise_points.json"
NOISE_WFS = "https://gdi.berlin.de/services/wfs/ua_stratlaerm_2022"

RADIUS_M = 1000
STATION_NAME = "Hackescher Markt"
HOTEL_TYPES = ("hotel", "hostel", "guest_house", "motel", "apartment")
FOOD_AMENITIES = ("cafe", "restaurant", "bar", "pub", "fast_food")
CAR_ROADS = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential",
             "living_street", "service", "pedestrian"}
MAJOR_ROADS = {"motorway", "trunk", "primary", "secondary", "tertiary"}
RAIL_KINDS = {"tram", "light_rail", "subway", "rail"}
GREEN_LEISURE = {"park", "playground"}
BUSINESS_AMENITY = {"coworking_space", "conference_centre"}

to_utm = Transformer.from_crs(4326, 25833, always_xy=True)
to_wgs = Transformer.from_crs(25833, 4326, always_xy=True)
wkbf = osmium.geom.WKBFactory()


def utm(geom):
    return transform(to_utm.transform, geom)


def ensure_pbf() -> None:
    if PBF.exists():
        log.info("using existing %s (%.1f MB)", PBF, PBF.stat().st_size / 1e6)
        return
    PBF.parent.mkdir(parents=True, exist_ok=True)
    log.info("downloading %s", PBF_URL)
    urllib.request.urlretrieve(PBF_URL, PBF)


def find_station() -> dict:
    found = []
    for o in osmium.FileProcessor(str(PBF), osmium.osm.NODE):
        t = o.tags
        if t.get("name") == STATION_NAME and t.get("public_transport") == "station" and t.get("station") == "light_rail":
            found.append({"node_id": o.id, "lat": o.location.lat, "lon": o.location.lon,
                          "version": o.version, "tags": {k.k: k.v for k in t}})
    if len(found) != 1:
        raise SystemExit(f"expected exactly one public_transport=station (station=light_rail) node named {STATION_NAME}, got {found}")
    return found[0]


def ref_in_box(refs, box) -> bool:
    for n in refs:
        if n.location.valid() and box[0] <= n.location.lon <= box[2] and box[1] <= n.location.lat <= box[3]:
            return True
    return False


def collect(center_lat: float, center_lon: float) -> dict:
    """One pass over the extract; keeps only objects near the zone (box of ~1.5 km)."""
    margin = 1500
    dlat = margin / 111320
    dlon = margin / (111320 * math.cos(math.radians(center_lat)))
    box = (center_lon - dlon, center_lat - dlat, center_lon + dlon, center_lat + dlat)
    out = {"hotels": [], "buildings": [], "roads": [], "rails": [], "pois": [], "green": [], "business": []}

    def inbox(lon, lat):
        return box[0] <= lon <= box[2] and box[1] <= lat <= box[3]

    for o in osmium.FileProcessor(str(PBF)).with_locations().with_areas():
        t = o.tags
        if o.is_node():
            if not o.location.valid() or not inbox(o.location.lon, o.location.lat):
                continue
            geom = Point(o.location.lon, o.location.lat)
            ident = f"osm_node_{o.id}"
        elif o.is_way():
            hw, rw = t.get("highway"), t.get("railway")
            if not (hw or rw in RAIL_KINDS) or not ref_in_box(o.nodes, box):
                continue
            geom = wkb.loads(wkbf.create_linestring(o), hex=True)
            rec = {"id": f"osm_way_{o.id}", "geom": geom, "tags": {k.k: k.v for k in t}}
            (out["roads"] if hw else out["rails"]).append(rec)
            continue
        elif o.is_area():
            if not any(k in t for k in ("tourism", "building", "amenity", "shop", "leisure", "office")):
                continue
            ring = next(iter(o.outer_rings()), None)
            if ring is None or not ref_in_box(ring, box):
                continue
            geom = wkb.loads(wkbf.create_multipolygon(o), hex=True)
            ident = f"osm_{'way' if o.from_way() else 'relation'}_{o.orig_id()}"
        else:
            continue
        rec = {"id": ident, "geom": geom, "tags": {k.k: k.v for k in t}, "area": o.is_area()}
        tg = rec["tags"]
        if tg.get("tourism") in HOTEL_TYPES:
            out["hotels"].append(rec)
        if tg.get("building") and rec["area"]:
            out["buildings"].append(rec)
        if tg.get("amenity") in FOOD_AMENITIES or tg.get("shop"):
            out["pois"].append(rec)
        if tg.get("leisure") in GREEN_LEISURE:
            out["green"].append(rec)
        if tg.get("office") or tg.get("amenity") in BUSINESS_AMENITY or tg.get("building") == "office":
            out["business"].append(rec)
    return out


def dist_to(items_utm, tree, geom_utm, max_d):
    """Indices of items within max_d metres of geom_utm."""
    return [i for i in tree.query(geom_utm.buffer(max_d)) if items_utm[i].distance(geom_utm) <= max_d]


def build_tree(recs):
    g = [utm(r["geom"]) for r in recs]
    return g, STRtree(g) if g else None


def pct(a, b):
    return f"{a} из {b} ({100 * a / b:.0f} %)" if b else "0 из 0 (нет данных)"


def fetch_noise_points(center_x, center_y):
    box = f"{center_x-1100},{center_y-1100},{center_x+1100},{center_y+1100},urn:ogc:def:crs:EPSG::25833"
    pts, start = [], 0
    while True:
        q = urllib.parse.urlencode({
            "service": "WFS", "version": "2.0.0", "request": "GetFeature",
            "typeNames": "ua_stratlaerm_2022:aa_fp_gesamt2022", "outputFormat": "application/json",
            "bbox": box, "count": 10000, "startIndex": start, "sortBy": "importid"})
        with urllib.request.urlopen(f"{NOISE_WFS}?{q}", timeout=120) as r:
            d = json.load(r)
        pts += [(f["geometry"]["coordinates"], f["properties"]) for f in d["features"]]
        log.info("noise points %d / %s", len(pts), d.get("numberMatched"))
        if len(pts) >= d["numberMatched"] or not d["features"]:
            return pts
        start = len(pts)


def main() -> None:
    ensure_pbf()
    reader = osmium.io.Reader(str(PBF), osmium.osm.osm_entity_bits.NOTHING)
    extract_ts = reader.header().get("osmosis_replication_timestamp")
    st = find_station()
    log.info("station %s", st)
    cx, cy = to_utm.transform(st["lon"], st["lat"])
    center = Point(cx, cy)

    zone = {
        "name": "Hackescher Markt, Berlin",
        "center_lat": st["lat"], "center_lon": st["lon"], "radius_m": RADIUS_M,
        "center_osm": f"osm_node_{st['node_id']}",
        "source": {"name": "OpenStreetMap via Geofabrik berlin-latest.osm.pbf", "url": PBF_URL,
                   "license": "ODbL", "extract_timestamp": extract_ts, "processed_on": date.today().isoformat()},
    }
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data" / "zone.yaml").write_text(yaml.safe_dump(zone, allow_unicode=True, sort_keys=False), encoding="utf-8")

    data = collect(st["lat"], st["lon"])
    log.info({k: len(v) for k, v in data.items()})

    b_utm, b_tree = build_tree(data["buildings"])
    r_all = [r for r in data["roads"]]
    rc_utm, rc_tree = build_tree(r_all)

    # hotels: representative point in the circle
    cands = []
    for h in data["hotels"]:
        gu = utm(h["geom"])
        pt = gu if gu.geom_type == "Point" else gu.representative_point()
        if pt.distance(center) <= RADIUS_M:
            cands.append((h, gu, pt))
    # a hotel point lying inside a hotel-tagged polygon is the same hotel
    polys = [(h, gu) for h, gu, _ in cands if h["area"]]
    hotels, dropped = [], 0
    for h, gu, pt in cands:
        if not h["area"] and any(p.covers(pt) for _, p in polys):
            dropped += 1
            continue
        hotels.append((h, gu, pt))

    rows = []
    for h, gu, pt in hotels:
        tg = h["tags"]
        bld, src = None, "none"
        if h["area"] and tg.get("building"):
            bld, src = h, "self"
        else:
            hit = [b_utm[i] for i in (b_tree.query(pt) if b_tree else []) if b_utm[i].covers(pt)]
            idx = [i for i in (b_tree.query(pt) if b_tree else []) if b_utm[i].covers(pt)]
            if idx:
                bld = data["buildings"][min(idx, key=lambda i: b_utm[i].area)]
                src = "containing_building"
        bu = utm(bld["geom"]) if bld else None
        levels_src, levels = None, None
        for label, obj in (("hotel", h), ("building", bld)):
            if obj and obj["tags"].get("building:levels"):
                levels_src, levels = label, obj["tags"]["building:levels"]
                break
        lon, lat = to_wgs.transform(pt.x, pt.y)  # always_xy: (lon, lat)
        rows.append({
            "hotel_id": h["id"], "name": tg.get("name"), "type": tg["tourism"],
            "lat": round(lat, 6), "lon": round(lon, 6), "distance_m": round(pt.distance(center)),
            "contour_source": src, "building_id": bld["id"] if bld else None,
            "building_geom": bld["geom"].wkt if bld else None,
            "building_levels": levels, "building_levels_source": levels_src,
            "_bu": bu, "_pt": pt, "_tags": tg,
        })

    # proxies for each hotel (reference geometry = building outline, else the point)
    poi_utm, poi_tree = build_tree(data["pois"])
    gr_utm, gr_tree = build_tree(data["green"])
    bz_utm, bz_tree = build_tree(data["business"])
    rl_utm, rl_tree = build_tree([r for r in data["rails"] if r["tags"].get("tunnel") not in ("yes", "building_passage")])
    rails_ok = [r for r in data["rails"] if r["tags"].get("tunnel") not in ("yes", "building_passage")]
    street_idx = [i for i, r in enumerate(r_all) if r["tags"]["highway"].replace("_link", "") in CAR_ROADS - {"service"}]
    street_geoms = [rc_utm[i] for i in street_idx]
    street_tree = STRtree(street_geoms)

    poi_seen, nearest_hw = {}, Counter()
    for r in rows:
        ref = r["_bu"] or r["_pt"]
        near = dist_to(poi_utm, poi_tree, ref, 100) if poi_tree else []
        r["poi_ids"] = [data["pois"][i]["id"] for i in near]
        for i in near:
            poi_seen[data["pois"][i]["id"]] = data["pois"][i]["tags"]
        # nearest highway of any kind within 50 m
        cand = [(rc_utm[i].distance(ref), i) for i in rc_tree.query(ref.buffer(50))] if rc_tree else []
        cand = [(d, i) for d, i in cand if d <= 50]
        if cand:
            d, i = min(cand)
            r["nearest_highway"] = r_all[i]["tags"]["highway"]
            r["nearest_highway_name"] = r_all[i]["tags"].get("name")
            r["nearest_highway_m"] = round(d)
        else:
            r["nearest_highway"] = None
        nearest_hw[r["nearest_highway"]] += 1
        # main street within 30 m
        major = [r_all[i]["tags"]["highway"].replace("_link", "") for i in rc_tree.query(ref.buffer(30))
                 if rc_utm[i].distance(ref) <= 30] if rc_tree else []
        r["major_road_30m"] = sorted({m for m in major if m in MAJOR_ROADS})
        r["rail_kinds_100m"] = sorted({rails_ok[i]["tags"]["railway"] for i in (rl_tree.query(ref.buffer(100)) if rl_tree else [])
                                       if rl_utm[i].distance(ref) <= 100})
        r["green_150m"] = sorted({data["green"][i]["tags"]["leisure"] for i in dist_to(gr_utm, gr_tree, ref, 150)}) if gr_tree else []
        r["business_200m"] = len(dist_to(bz_utm, bz_tree, ref, 200)) if bz_tree else 0
        r["food_100m"] = sum(1 for i in near if data["pois"][i]["tags"].get("amenity") in FOOD_AMENITIES)
        # street fraction of the outline (proxy for street/courtyard sides, to be checked in session 3)
        r["street_frac"] = None
        if r["_bu"] is not None:
            ring = r["_bu"].boundary if r["_bu"].geom_type == "Polygon" else r["_bu"].convex_hull.boundary
            n = max(int(ring.length // 5), 1)
            samples = [ring.interpolate(k * ring.length / n) for k in range(n)]
            hit = sum(1 for s in samples if any(street_geoms[j].distance(s) <= 25 for j in street_tree.query(s.buffer(25))))
            r["street_frac"] = round(hit / n, 2)
            r["outline_perimeter_m"] = round(ring.length)

    # noise points near outlines
    try:
        noise = fetch_noise_points(cx, cy)
        NOISE_POINTS.parent.mkdir(parents=True, exist_ok=True)
        NOISE_POINTS.write_text(json.dumps(noise), encoding="utf-8")
    except Exception as e:  # network optional for the rest of the report
        log.warning("noise points not fetched: %s", e)
        noise = None
    if noise:
        npts = [Point(c) for c, _ in noise]
        ntree = STRtree(npts)
        for r in rows:
            ref = r["_bu"] or r["_pt"]
            idx = [i for i in ntree.query(ref.buffer(30)) if npts[i].distance(ref) <= 30]
            vals = [noise[i][1].get("ges_n") for i in idx if noise[i][1].get("ges_n") is not None]
            r["noise_points_30m"] = len(idx)
            r["ges_n_max"] = max(vals) if vals else None
            r["ges_n_min"] = min(vals) if vals else None
            vs = [noise[i][1].get("str_n") for i in idx if noise[i][1].get("str_n") is not None]
            r["str_n_max"] = max(vs) if vs else None

    # ---- outputs
    out_rows = [{k: v for k, v in r.items() if not k.startswith("_") and k in (
        "hotel_id", "name", "type", "lat", "lon", "distance_m", "contour_source", "building_id",
        "building_geom", "building_levels", "building_levels_source")} for r in rows]
    out_rows.sort(key=lambda r: r["hotel_id"])
    (ROOT / "data" / "hotels_zone.json").write_text(
        json.dumps({"zone": "data/zone.yaml", "crs": "EPSG:4326", "hotels": out_rows}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    write_coverage(zone, rows, dropped, len(cands), poi_seen, nearest_hw, noise, data)
    write_candidates(rows, noise is not None)
    log.info("done: %d hotels", len(rows))


def write_coverage(zone, rows, dropped, n_cands, poi_seen, nearest_hw, noise, data):
    n = len(rows)
    with_c = [r for r in rows if r["building_geom"]]
    by_type = Counter(r["type"] for r in rows)
    by_type_c = Counter(r["type"] for r in with_c)
    srcs = Counter(r["contour_source"] for r in rows)
    lv = [r for r in with_c if r["building_levels"]]
    lv_all = [r for r in rows if r["building_levels"]]
    food = {k: v for k, v in poi_seen.items() if v.get("amenity") in FOOD_AMENITIES}
    shops = {k: v for k, v in poi_seen.items() if v.get("shop")}
    hotels_with_food = sum(1 for r in rows if r["food_100m"])
    hw_car = sum(c for k, c in nearest_hw.items() if k and k.replace("_link", "") in CAR_ROADS)
    hw_none = nearest_hw.get(None, 0)
    L = [
        "# Покрытие OSM: отели в круге 1 км вокруг Hackescher Markt",
        "",
        f"Сгенерировано `backend/pipeline/ingest_hotels.py` {date.today().isoformat()}. Все числа посчитаны скриптом по выгрузке "
        f"Geofabrik (срез OSM от {zone['source']['extract_timestamp']}), лицензия ODbL.",
        "",
        "## Зона",
        "",
        f"- Центр: узел `{zone['center_osm']}` (`public_transport=station`, `station=light_rail`, `railway=halt`, `name={STATION_NAME}`; тега `railway=station`, как в инструкции, у узла нет), {zone['center_lat']:.6f}, {zone['center_lon']:.6f}.",
        f"- Радиус: {RADIUS_M} м. Положение отеля — точка (для полигона — точка внутри полигона), расстояние считается в EPSG:25833.",
        "",
        "## Отели",
        "",
        f"- Всего в круге: **{n}**. Объектов `tourism=*` нужных типов до удаления дублей: {n_cands}; "
        f"узлов внутри полигона-отеля, учтённых как тот же отель: {dropped}.",
        "",
        "| Тип | Всего | С контуром здания |",
        "|---|---|---|",
        *[f"| {t} | {by_type[t]} | {by_type_c[t]} |" for t in HOTEL_TYPES],
        f"| **итого** | **{n}** | **{len(with_c)}** |",
        "",
        f"- Доля с контуром здания: **{pct(len(with_c), n)}**. Без контура нет сторон здания: `room_exposure` и `quiet_*` считаются только на уровне отеля.",
        f"- Источник контура: `self` (полигон отеля с `building=*`) — {srcs['self']}; `containing_building` (здание, содержащее точку) — {srcs['containing_building']}; "
        f"`none` — {srcs['none']}.",
        f"- `building:levels` (на отеле или на его здании): у отелей с контуром {pct(len(lv), len(with_c))}; у всех отелей {pct(len(lv_all), n)}.",
        "",
        "## Окружение в радиусе 100 м от отеля",
        "",
        "Объекты считаются по уникальным ID (один объект рядом с двумя отелями учтён один раз). Расстояние — до контура здания, а без контура — до точки.",
        "",
        f"- Еда и питьё (`amenity` = {', '.join(FOOD_AMENITIES)}): {len(food)} объектов, `opening_hours` указан у **{pct(sum(1 for v in food.values() if v.get('opening_hours')), len(food))}**.",
        f"- Магазины (`shop=*`): {len(shops)} объектов, `opening_hours` указан у **{pct(sum(1 for v in shops.values() if v.get('opening_hours')), len(shops))}**.",
        f"- Отелей, у которых в 100 м есть хотя бы одно заведение еды: {pct(hotels_with_food, n)}.",
        "",
        "## Дороги рядом с отелем",
        "",
        "Ближайший путь с тегом `highway` в пределах 50 м от контура (или точки). Класс «нужный» для разметки улица/двор: автомобильные классы "
        f"({', '.join(sorted(CAR_ROADS))}, включая `*_link`); пешеходные и велодорожки (`footway`, `cycleway`, `path`, `steps`) к ним не отнесены.",
        "",
        f"- Автомобильный класс: {pct(hw_car, n)}; нет пути `highway` в 50 м: {pct(hw_none, n)}.",
        "",
        "| Ближайший `highway` | Отелей |",
        "|---|---|",
        *[f"| {k or '— (нет в 50 м)'} | {c} |" for k, c in nearest_hw.most_common()],
        "",
    ]
    if noise is not None:
        have = [r for r in rows if r.get("noise_points_30m")]
        have_c = [r for r in with_c if r.get("noise_points_30m")]
        L += [
            "## Покрытие шумовой карты 2022 (точки `aa_fp_gesamt2022`, поле `ges_n`)",
            "",
            f"Загружено точек в квадрате 2,2 × 2,2 км вокруг центра: {len(noise)}. Точка считается относящейся к отелю, если она в пределах 30 м от контура.",
            "",
            f"- Отелей хотя бы с одной точкой: **{pct(len(have), n)}**; из отелей с контуром: **{pct(len(have_c), len(with_c))}**.",
            "- Расхождение шумовой карты и OSM на этом шаге **не оценивалось**: нужны стороны здания (сессия 3).",
            "",
        ]
    else:
        L += ["## Покрытие шумовой карты", "", "Не посчитано: точки WFS не загрузились (см. логи).", ""]
    (ROOT / "eval").mkdir(exist_ok=True)
    (ROOT / "eval" / "osm-coverage.md").write_text("\n".join(L), encoding="utf-8")


def write_candidates(rows, has_noise):
    L = [
        "# Признаки отелей для отбора ключевой десятки",
        "",
        f"Сгенерировано `ingest_hotels.py` {date.today().isoformat()}. Это **прокси-признаки** из OSM и шумовых точек, а не итоговые значения характеристик. "
        "`street_frac` — доля периметра контура в пределах 25 м от улицы (кроме `service`); сторон «улица/двор» пока нет (сессия 3).",
        "",
        "| hotel_id | Название | Тип | Контур | Этажей | street_frac | Магистраль ≤30 м | Рельсы ≤100 м | Зелень ≤150 м | Офисы ≤200 м | Еда ≤100 м | ges_n max/min | str_n max |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in sorted(rows, key=lambda r: r["hotel_id"]):
        L.append("| " + " | ".join(str(x) for x in [
            r["hotel_id"], r["name"] or "—", r["type"], "да" if r["building_geom"] else "нет",
            r["building_levels"] or "—", "—" if r["street_frac"] is None else r["street_frac"],
            ",".join(r["major_road_30m"]) or "—", ",".join(r["rail_kinds_100m"]) or "—",
            ",".join(r["green_150m"]) or "—", r["business_200m"], r["food_100m"],
            (f"{r.get('ges_n_max')}/{r.get('ges_n_min')}" if r.get("noise_points_30m") else "нет точек") if has_noise else "—",
            r.get("str_n_max") if r.get("str_n_max") is not None else "—"]) + " |")
    (ROOT / "eval" / "key-hotel-candidates.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
