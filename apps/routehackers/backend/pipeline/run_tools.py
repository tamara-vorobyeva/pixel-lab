"""Session 3: run the MVP tools over every hotel of the zone and write reports for the PM check.

- eval/room-exposure.md      - street/courtyard by building side (K28, guide 7a step 1), all hotels + key ten
- eval/room-exposure.geojson - the same sides as lines (EPSG:4326) to lay over a map (geojson.io, uMap, JOSM)
- eval/room-exposure-map.html - the same over OSM tiles (Leaflet), with a hotel picker; open in a browser
- eval/noise-compare.md      - noise map L_N vs the OSM proxy per side; the Meliá hypothesis (R-33)
- eval/tool-distributions.md - value distributions (P10/P90 for good/bad calibration, R-34)
Tool calls only; no CharacteristicValue rows (planner/validator are session 4).

Run from the repo root: .venv/Scripts/python -X utf8 backend/pipeline/run_tools.py
Needs data/raw/osm_zone.json, noise_points.json, gtfs_zone.json (extract_zone_osm.py, ingest_hotels.py,
extract_zone_gtfs.py).
"""
import json
import logging
import statistics
import sys
from datetime import date
from pathlib import Path

import yaml
from shapely import wkt
from shapely.geometry import Point

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.core.loader import load_registry  # noqa: E402
from backend.tools import TOOLS, HotelContext, ToolEnv  # noqa: E402
from backend.tools.geodata import load as load_geo, to_utm, utm  # noqa: E402
from backend.tools.gtfs import load_gtfs  # noqa: E402
from backend.tools.noise import load_noise  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("run_tools")
ROOT = Path(__file__).resolve().parents[2]


def contexts() -> list[HotelContext]:
    d = json.loads((ROOT / "data" / "hotels_zone.json").read_text(encoding="utf-8"))
    out = []
    for h in d["hotels"]:
        x, y = to_utm.transform(h["lon"], h["lat"])
        out.append(HotelContext(
            hotel_id=h["hotel_id"], point=Point(x, y),
            building=utm(wkt.loads(h["building_geom"])) if h["building_geom"] else None,
            building_id=h["building_id"], extra={"name": h["name"], "type": h["type"]}))
    return out


def env() -> ToolEnv:
    return ToolEnv(geo=load_geo(), noise=load_noise(), gtfs=load_gtfs())


def run(ctx: HotelContext, reg, e: ToolEnv) -> dict:
    """{characteristic_key: {method: ToolResult}} in depends_on order (room_exposure first)."""
    order = sorted(reg.characteristics.values(), key=lambda c: len(c.depends_on))
    out = {}
    for c in order:
        for m, spec in c.tools.items():
            out.setdefault(c.key, {})[m] = TOOLS[spec.tool](ctx, spec.params, e)
    return out


def pct(vals, p):
    vals = sorted(vals)
    if not vals:
        return None
    k = (len(vals) - 1) * p / 100
    lo, hi = int(k), min(int(k) + 1, len(vals) - 1)
    return round(vals[lo] + (vals[hi] - vals[lo]) * (k - lo), 2)


def main() -> None:
    reg = load_registry()
    e = env()
    if e.geo is None:
        raise SystemExit("data/raw/osm_zone.json missing: run backend/pipeline/extract_zone_osm.py")
    key = yaml.safe_load((ROOT / "data" / "key_hotels.yaml").read_text(encoding="utf-8"))
    key_ids = [c["hotel_id"] for c in key["candidates"]]
    ctxs = contexts()
    results = {}
    for ctx in ctxs:
        results[ctx.hotel_id] = (ctx, run(ctx, reg, e))
    log.info("ran tools for %d hotels", len(results))
    today = date.today().isoformat()
    write_exposure(results, key_ids, reg, today)
    write_noise(results, key_ids, reg, today)
    write_distributions(results, reg, today)
    snap = {hid: {k: {m: r.model_dump() for m, r in v.items()} for k, v in res.items()} for hid, (_, res) in results.items()}
    (ROOT / "data" / "raw" / "tool_results.json").write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")


def write_exposure(results, key_ids, reg, today):
    params = reg.characteristics["room_exposure"].tools["computed_geo"].params
    feats, rows = [], []
    tot = {"street": 0, "courtyard": 0, "open_space": 0, "unknown": 0}
    both = no_contour = 0
    for hid, (ctx, res) in results.items():
        r = res["room_exposure"]["computed_geo"]
        if r.value is None:
            no_contour += 1
            continue
        c = r.evidence["counts"]
        for k in tot:
            tot[k] += c[k]
        both += c["street"] > 0 and c["courtyard"] > 0
        for f in r.evidence["facades"]:
            feats.append({"type": "Feature", "geometry": None, "_wkt": f["geom_wkt"],
                          "properties": {"hotel_id": hid, "name": ctx.extra["name"], "key_ten": hid in key_ids, "facade_id": f["facade_id"],
                                         "exposure": f["exposure"], "azimuth_deg": f["azimuth_deg"],
                                         "length_m": f["length_m"], "nearest_road": f["nearest_road"],
                                         "nearest_road_class": f["nearest_road_class"],
                                         "nearest_road_dist_m": f["nearest_road_dist_m"],
                                         "stroke": {"street": "#d7301f", "courtyard": "#2b8cbe", "open_space": "#1a9850", "unknown": "#969696"}[f["exposure"]],
                                         "stroke-width": 4}})
        rows.append((hid, ctx, r))
    for f in feats:
        g = wkt.loads(f.pop("_wkt"))
        f["geometry"] = {"type": "LineString", "coordinates": [[round(x, 7), round(y, 7)] for x, y in g.coords]}
    gj = {"type": "FeatureCollection", "features": feats}
    (ROOT / "eval" / "room-exposure.geojson").write_text(json.dumps(gj, ensure_ascii=False), encoding="utf-8")
    (ROOT / "eval" / "room-exposure-map.html").write_text(
        MAP_HTML.replace("__DATA__", json.dumps(gj, ensure_ascii=False)), encoding="utf-8")
    n = len(results)
    L = [
        "# Сторона здания: улица или двор (`room_exposure`, K28)",
        "",
        f"Сгенерировано `backend/pipeline/run_tools.py` {today}, инструмент `facade_exposure`. Данные: OSM (срез "
        f"{next(iter(results.values()))[1]['room_exposure']['computed_geo'].source_version}), ODbL. "
        "Это расчёт по правилам, а не проверенная разметка: сверку с картой делает PM (стоп-точка сессии 3).",
        "",
        "Правило (guide 7a, шаг 1): по нормали наружу от точек стороны (шаг `sample_step_m`) ищется первая улица "
        "(`highway` кроме `exclude_highway`, не в тоннеле; открытые пути `street_railways`), не закрытая зданием. "
        f"≤ {params['street_max_m']} м — `street`; между {params['street_max_m']} и {params['courtyard_min_m']} м — `unknown`. "
        f"Улицы в {params['courtyard_min_m']} м нет: здание в {params['open_space_min_m']} м — `courtyard` (двор), "
        "иначе `open_space` (открытая территория без улицы: пустырь, сквер, участок соседа). "
        f"Стороны, примыкающие к соседнему зданию на ≥ {params['party_wall_min_share']:.0%} длины, — глухие стены, не фасады.",
        "",
        "Карта: `eval/room-exposure-map.html` (открыть двойным щелчком, выбрать отель в списке) или `eval/room-exposure.geojson` "
        "на geojson.io. Красный — улица, синий — двор, зелёный — открытая территория, серый — неизвестно.",
        "",
        "## Итог по зоне",
        "",
        f"- Отелей: {n}; без контура здания (сторон нет, `unknown`): {no_contour}.",
        f"- Сторон-фасадов: {sum(tot.values())} — street {tot['street']}, courtyard {tot['courtyard']}, "
        f"open_space {tot['open_space']}, unknown {tot['unknown']}.",
        f"- Отелей, где есть и улица, и двор: {both} из {n - no_contour}.",
        "",
        "## Ключевая десятка",
        "",
    ]
    for hid in key_ids:
        ctx, res = results[hid]
        r = res["room_exposure"]["computed_geo"]
        L.append(f"### {ctx.extra['name']} (`{hid}`)")
        L.append("")
        if r.value is None:
            L += [f"Нет значения: {r.evidence.get('reason')}.", ""]
            continue
        ev = r.evidence
        L.append(f"Здание `{ev['building_id']}`; фасадов {len(ev['facades'])}, глухих стен {ev['party_walls']}, "
                 f"коротких сторон отброшено {ev['sides_dropped_short']}. Итог: street {ev['counts']['street']}, "
                 f"courtyard {ev['counts']['courtyard']}, open_space {ev['counts']['open_space']}, unknown {ev['counts']['unknown']}.")
        L += ["", "| Сторона | Смотрит на (азимут) | Длина, м | Метка | Ближайшая улица по нормали | Класс | Расст., м | Лучи s/c/o/u (в соседа, за зданием) |",
              "|---|---|---|---|---|---|---|---|"]
        for f in ev["facades"]:
            ry = f["rays"]
            L.append(f"| {f['facade_id'].split(':')[1]} | {f['azimuth_deg']:.0f}° ({compass(f['azimuth_deg'])}) | {f['length_m']} | "
                     f"**{f['exposure']}** | {f['nearest_road'] or '—'} | {f['nearest_road_class'] or '—'} | "
                     f"{f['nearest_road_dist_m'] if f['nearest_road_dist_m'] is not None else '—'} | "
                     f"{ry['street']}/{ry['courtyard']}/{ry['open_space']}/{ry['unknown']} ({ry['inside_neighbour']}, {ry['blocked_by_building']}) |")
        L.append("")
    L += ["## Все отели", "", "| hotel_id | Название | Фасадов | street | courtyard | open_space | unknown |", "|---|---|---|---|---|---|---|"]
    for hid, (ctx, res) in sorted(results.items()):
        r = res["room_exposure"]["computed_geo"]
        if r.value is None:
            L.append(f"| {hid} | {ctx.extra['name']} | — | — | — | — | нет контура |")
        else:
            c = r.evidence["counts"]
            L.append(f"| {hid} | {ctx.extra['name']} | {len(r.value)} | {c['street']} | {c['courtyard']} | {c['open_space']} | {c['unknown']} |")
    (ROOT / "eval" / "room-exposure.md").write_text("\n".join(L) + "\n", encoding="utf-8")


MAP_HTML = """<!doctype html><html><head><meta charset="utf-8"><title>room_exposure check</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>html,body,#m{height:100%;margin:0}.lg{background:#fff;padding:6px 8px;font:13px sans-serif}select{max-width:220px}</style>
</head><body><div id="m"></div><script>
// room_exposure check against the map (PM stop point, session 3). Generated by backend/pipeline/run_tools.py.
// Red = street, blue = courtyard, green = open space, grey = unknown. Base map: (c) OpenStreetMap contributors (openstreetmap.de tiles).
const data = __DATA__;
const m = L.map('m');
// tile.openstreetmap.org refuses pages opened from disk (no Referer, tile usage policy); openstreetmap.de serves them
L.tileLayer('https://tile.openstreetmap.de/{z}/{x}/{y}.png', {maxZoom: 20, maxNativeZoom: 19,
  attribution: '&copy; OpenStreetMap contributors, tiles openstreetmap.de'}).addTo(m);
const layer = L.geoJSON(data, {style: f => ({color: f.properties.stroke, weight: 6, opacity: 0.9}),
  onEachFeature: (f, l) => { const p = f.properties; l.bindTooltip(`${p.name} ${p.facade_id.split(':')[1]}: ${p.exposure}` +
    (p.nearest_road ? ` (${p.nearest_road}, ${p.nearest_road_dist_m} m)` : ''), {sticky: true}); }}).addTo(m);
function go(id) {
  const s = id ? L.geoJSON({type: 'FeatureCollection', features: data.features.filter(f => f.properties.hotel_id === id)}) : layer;
  m.fitBounds(id ? s.getBounds().pad(1.5) : s.getBounds(), {maxZoom: 19});
}
const lg = L.control({position: 'topright'});
lg.onAdd = () => { const d = L.DomUtil.create('div', 'lg');
  d.innerHTML = '<b style="color:#d7301f">улица</b> · <b style="color:#2b8cbe">двор</b> · <b style="color:#1a9850">открытая территория</b> · <b style="color:#969696">неизвестно</b><br>' +
    '<select onchange="go(this.value)"><option value="">все отели</option></select>';
  const sel = d.querySelector('select');
  const hotels = [...new Map(data.features.map(f => [f.properties.hotel_id, f.properties]))].map(([id, p]) => [id, p.name || id, p.key_ten]);
  for (const [label, flag] of [['★ ключевая десятка', true], ['остальные отели зоны', false]]) {
    const g = document.createElement('optgroup'); g.label = label;
    hotels.filter(h => h[2] === flag).sort((a, b) => a[1].localeCompare(b[1])).forEach(([id, n]) => g.appendChild(new Option(n, id)));
    sel.appendChild(g);
  }
  L.DomEvent.disableClickPropagation(d); return d; };
lg.addTo(m);
go(new URLSearchParams(location.search).get('h'));
</script></body></html>"""


def compass(az):
    return ["С", "СВ", "В", "ЮВ", "Ю", "ЮЗ", "З", "СЗ"][int(((az + 22.5) % 360) // 45)]


def write_noise(results, key_ids, reg, today):
    qn = reg.characteristics["quiet_night"]
    tol = qn.conflict_tolerance
    L = [
        "# Тишина ночью: шумовая карта L_N против оценки по OSM (диагностика)",
        "",
        f"Сгенерировано `backend/pipeline/run_tools.py` {today}. `noise_map_at_facade` — точки фасадов карты 2022 "
        "(`ges_n`), `facade_noise` — модельная оценка по классам дорог, рельсам и ночным заведениям OSM (не замер). "
        f"Оба переведены в балл 0–1 (1 = тихо) одной шкалой. Расхождение > `conflict_tolerance` = {tol} помечено ⚠: "
        "это кандидат в `conflict` для validator (сессия 4), а не итоговый статус.",
        "",
    ]
    diffs, n_cmp, n_flag, hotels_flag = [], 0, 0, set()
    per_hotel = {}
    for hid, (ctx, res) in results.items():
        a, b = res["quiet_night"]["open_data"], res["quiet_night"]["computed_geo"]
        rows = []
        if a.value and b.value:
            for fid, sa in a.value.items():
                sb = b.value.get(fid)
                if sb is None:
                    continue
                d = round(abs(sa - sb), 3)
                diffs.append(d)
                n_cmp += 1
                flag = d > tol
                n_flag += flag
                if flag:
                    hotels_flag.add(hid)
                fa = a.evidence["facades"].get(fid, {}) if a.evidence.get("scope") == "facade" else a.evidence.get("hotel", {})
                fb = b.evidence["facades"].get(fid, {}) if b.evidence.get("scope") == "facade" else b.evidence.get("hotel", {})
                rows.append((fid, fa, fb, sa, sb, d, flag))
        per_hotel[hid] = (ctx, a, b, rows)
    L += [
        "## Итог по зоне",
        "",
        f"- Сторон, где есть оба значения: {n_cmp}; расхождение > {tol}: {n_flag} "
        f"(отелей: {len(hotels_flag)}). Медиана |разницы|: {statistics.median(diffs) if diffs else '—'}.",
        f"- Отелей без точек карты у фасадов: {sum(1 for _, a, _, _ in per_hotel.values() if a.value is None)}.",
        "",
        "## Ключевая десятка",
        "",
    ]
    for hid in key_ids:
        ctx, a, b, rows = per_hotel[hid]
        L += [f"### {ctx.extra['name']} (`{hid}`)", ""]
        if a.value is None:
            L += [f"Карта: нет значения ({a.evidence.get('reason')}).", ""]
        if not rows:
            continue
        L += ["| Сторона | Метка | Карта, дБ (точек) | Балл карты | OSM, дБ | Балл OSM | Разница | Главные источники OSM |",
              "|---|---|---|---|---|---|---|---|"]
        for fid, fa, fb, sa, sb, d, flag in rows:
            top = "; ".join(f"{s['source']} {s['name'] or ''} {s['dist_m']} м{' (за зданием)' if s['screened'] else ''}".strip()
                            for s in (fb.get("top_sources") or [])[:3])
            L.append(f"| {fid.split(':')[-1]} | {fa.get('exposure', '—')} | {fa.get('db')} ({fa.get('points')}) | {sa} | "
                     f"{fb.get('db_estimate')} | {sb} | {'⚠ ' if flag else ''}{d} | {top or '—'} |")
        L.append("")
    melia = per_hotel.get("osm_node_66917107")
    if melia:
        _, a, b, rows = melia
        flagged = [r for r in rows if r[6]]
        L += ["## Гипотеза R-33 (Meliá Berlin: расхождение карты и OSM)", "",
              (f"Подтверждается: {len(flagged)} из {len(rows)} сторон расходятся больше чем на {tol}." if flagged else
               f"Не подтверждается на этих параметрах: ни одна из {len(rows)} сторон не расходится больше чем на {tol}."),
              "Вывод зависит от параметров `facade_noise` (предложение ML engineer, ждёт PM).", ""]
    (ROOT / "eval" / "noise-compare.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def write_distributions(results, reg, today):
    L = ["# Распределения значений инструментов по зоне", "",
         f"Сгенерировано `backend/pipeline/run_tools.py` {today}. Для калибровки `good`/`bad` по P10/P90 зоны (R-34); "
         "пороги в YAML этим скриптом не меняются.", "",
         "| key | Метод | Отелей со значением | min | P10 | медиана | P90 | max | Текущие bad / good |", "|---|---|---|---|---|---|---|---|---|"]
    for k in ("transit_frequency", "food_nearby", "business_nearby", "green_nearby", "kids_infra_nearby"):
        c = reg.characteristics[k]
        for m in c.tools:
            vals = [res[k][m].value for _, res in results.values() if res[k][m].value is not None]
            L.append(f"| {k} | {m} | {len(vals)} | {min(vals) if vals else '—'} | {pct(vals, 10)} | {pct(vals, 50)} | "
                     f"{pct(vals, 90)} | {max(vals) if vals else '—'} | {c.scoring.bad} / {c.scoring.good} |")
    for m in ("open_data", "computed_geo"):
        vals = []
        for _, res in results.values():
            r = res["quiet_night"][m]
            if r.value:
                vals += list(r.value.values())
        L.append(f"| quiet_night (по сторонам) | {m} | {len(vals)} сторон | {min(vals) if vals else '—'} | {pct(vals, 10)} | "
                 f"{pct(vals, 50)} | {pct(vals, 90)} | {max(vals) if vals else '—'} | балл 0–1 |")
    fn = [res["food_nearby"]["computed_geo"] for _, res in results.values()]
    comp = [r.completeness for r in fn if r.value is not None]
    L += ["", f"`food_nearby`: доля мест с прочитанными `opening_hours` (completeness) — медиана {pct(comp, 50)}, "
          f"P10 {pct(comp, 10)}; правило 0,8 срабатывает при ≥ 0,7 у {sum(1 for c in comp if c >= 0.7)} из {len(comp)} отелей.", ""]
    (ROOT / "eval" / "tool-distributions.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
