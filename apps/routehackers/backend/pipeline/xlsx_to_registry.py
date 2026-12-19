"""One-off conversion: criteria-catalog.xlsx -> registry/characteristics/*.yaml and registry/sources/*.yaml.

Guide section 2. Only the 8 MVP characteristics and the sources they use are written. After this run the
YAML files in git are the source of truth, not the xlsx. Re-running overwrites them.

What comes from the xlsx: key, title, description, scope, methods, ttl_days, hotelier_question,
query_synonyms, persona_relevance, source rows. What is entered by hand below (CONFIG) because the xlsx
holds it as free text or not at all: value_type, tools, confidence_rules, scoring, depends_on, hotelier_role.
Numbers in CONFIG come only from the guide / CLAUDE.md. `None` marks a number that is not in either
document: it is written as null with a comment and waits for a PM decision.

Run from the repo root: .venv/Scripts/python -X utf8 backend/pipeline/xlsx_to_registry.py
The xlsx is read with zipfile; PyYAML reads the personas (persona_relevance comes from their weights, R-35).
"""
import json
import logging
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
XLSX = ROOT / "docs" / "02-architecture" / "criteria-catalog.xlsx"
OUT = ROOT / "registry"
SHEET_CRITERIA, SHEET_SOURCES = "Критерии v2", "Источники"
M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

log = logging.getLogger("xlsx_to_registry")

ANY = {}  # empty `when`: always applies
MISSING = "# НЕТ В ИНСТРУКЦИИ: ждёт решения PM"

CONFIG = {
    "quiet_night": dict(
        value_type="score_0_1", unit=None,
        sources=["berlin_noise_2022", "osm_geofabrik", "hotelier"],
        tools={"open_data": ("noise_map_at_facade", {"layer": "L_N"}),
               "computed_geo": ("facade_noise", {})},  # веса и радиусы — по разметке (CLAUDE.md, раздел 6)
        depends_on=["room_exposure"],
        scoring=dict(higher_is_better=True, good=None, bad=None, enum_scores=None),  # score_0_1: границы не нужны
        confidence={
            "open_data": [(ANY, 0.85, "Официальная карта L_N у уличного фасада")],
            "computed_geo": [({"evidence_flag": "building_contour"}, 0.7, "Контур здания найден в OSM"),
                             (ANY, 0.5, "Контура здания нет, расчёт от точки")],
            "hotelier": [(ANY, 0.9, "Ответ отельера (имитация)")],
        },
        hotelier_role="evidence_only",
    ),
    "room_exposure": dict(
        value_type="enum", unit=None,
        sources=["osm_geofabrik", "hotelier"],
        tools={"computed_geo": ("facade_exposure", {"street_max_m": 20, "courtyard_min_m": 30, "min_edge_m": 3})},
        depends_on=[],
        scoring=None,  # в весах персон не участвует
        confidence={
            # без контура здания значение unknown: правила нет, метод считается неудавшимся
            "computed_geo": [({"evidence_flag": "building_contour"}, 0.7, "Контур здания найден в OSM")],
            "hotelier": [(ANY, 0.9, "Ответ отельера (имитация)")],
        },
        hotelier_role="value",
    ),
    "soundproofing": dict(
        value_type="bool", unit=None,
        sources=["hotelier"], tools={}, depends_on=[],
        scoring=None,
        confidence={"hotelier": [(ANY, 0.9, "Ответ отельера (имитация)")]},
        hotelier_role="value",
    ),
    # R-34 (guide 2a). good/bad of the counting characteristics are starting values: after session 3 they are
    # replaced by P10/P90 of the zone distribution (calibrate=True renders a reminder comment).
    "transit_frequency": dict(
        value_type="number", unit="trips/h", methods=["open_data"], calibrate=True,
        sources=["vbb_gtfs"],
        tools={"open_data": ("gtfs_stop_frequency", {"radius_m": 500, "night_hours": [0, 5], "weekday": "weekday"})},
        depends_on=[],
        scoring=dict(higher_is_better=True, good=12, bad=0, enum_scores=None),
        confidence={"open_data": [(ANY, 0.9, "Расписание VBB GTFS: рейсы в час у остановок в радиусе")]},
        hotelier_role="value", ttl_days=30,
    ),
    "food_nearby": dict(
        value_type="number", unit="places", calibrate=True,
        sources=["osm_geofabrik"],
        tools={"computed_geo": ("osm_features_in_radius",
                                {"tags": {"amenity": ["restaurant", "cafe", "fast_food"],
                                          "shop": ["supermarket", "convenience"]},
                                 "radius_m": 300, "open_at": "Fri 23:00"})},
        depends_on=[],
        scoring=dict(higher_is_better=True, good=10, bad=0, enum_scores=None),
        confidence={
            "computed_geo": [({"completeness_gte": 0.7}, 0.8, "Часы работы указаны у большинства мест рядом"),
                             ({}, 0.5, "Часы работы указаны не у всех мест: поздних может быть больше", "inferred")],
        },
        min_completeness=0.2,  # ниже порога правила 0,7, иначе правило 0,5 никогда не сработает
        hotelier_role="value",
    ),
    "kids_infra_nearby": dict(
        value_type="number", unit="categories", methods=["computed_geo"],
        sources=["osm_geofabrik"],
        tools={"computed_geo": ("osm_features_in_radius",
                                {"categories": [
                                    {"name": "playground", "tags": {"leisure": ["playground"]}, "radius_m": 300},
                                    {"name": "pharmacy", "tags": {"amenity": ["pharmacy"]}, "radius_m": 500},
                                    {"name": "hospital_or_clinic", "tags": {"amenity": ["hospital", "clinic"]},
                                     "radius_m": 1000}]})},
        depends_on=[],
        scoring=dict(higher_is_better=True, good=3, bad=0, enum_scores=None),  # закрытая шкала 0-3, без перцентилей
        confidence={"computed_geo": [(ANY, 0.7, "Объекты найдены в OSM")]},
        hotelier_role="value",
    ),
    "business_nearby": dict(
        value_type="number", unit="places", calibrate=True,
        sources=["osm_geofabrik"],
        tools={"computed_geo": ("osm_features_in_radius",
                                {"tags": {"office": ["*"], "building": ["office"], "amenity": ["coworking_space"]},
                                 "radius_m": 500, "skip_nodes_inside_matched_buildings": True})},
        depends_on=[],
        scoring=dict(higher_is_better=True, good=50, bad=5, enum_scores=None),
        confidence={"computed_geo": [(ANY, 0.7, "Офисы в OSM размечены неравномерно")]},
        hotelier_role="value",
    ),
    "green_nearby": dict(
        value_type="number", unit="m",
        sources=["osm_geofabrik"],
        tools={"computed_geo": ("osm_features_in_radius",
                                {"tags": {"leisure": ["park", "garden"], "landuse": ["forest"]},
                                 "min_area_m2": 2000, "radius_m": 800})},
        depends_on=[],
        scoring=dict(higher_is_better=False, good=200, bad=800, enum_scores=None),
        confidence={"computed_geo": [({"evidence_flag": "object_found"}, 0.8, "Парк найден в OSM в радиусе 800 м"),
                                     (ANY, 0.5, "Парка в OSM нет; отсутствие в OSM не доказывает отсутствие")]},
        hotelier_role="value",
    ),
}
MIN_COMPLETENESS = 0.5  # guide раздел 2 и CLAUDE.md раздел 6 (гипотеза, калибруется по разметке)
CONFLICT_TOLERANCE = 0.3  # CLAUDE.md раздел 6 (гипотеза)

SCOPES = {"отель": "hotel", "фасад": "facade", "номер": "room", "фасад/номер": "facade"}

# Source `tool` in the xlsx predates guide section 5; here it is the MVP tool that reads the source.
SOURCE_TOOL = {"osm_geofabrik": "osm_features_in_radius", "berlin_noise_2022": "noise_map_at_facade",
               "vbb_gtfs": "gtfs_stop_frequency", "hotelier": None}
ACCESS = {"download_extract": "download_extract", "WFS": "wfs", "download (.zip)": "download_extract",
          "hotelier": "hotelier"}
COVERAGE = {"world": ["world"], "Берлин": ["berlin"], "Берлин–Бранденбург": ["berlin", "brandenburg"], "—": ["world"]}
LICENSE = {"ODbL 1.0": "ODbL-1.0", "—": "не применимо",
           "CC BY 4.0 (по карточке Mobility Database)": "уточняется (D-11); CC BY 4.0 — по карточке Mobility Database"}


def j(x) -> str:
    return json.dumps(x, ensure_ascii=False)


def read_sheets(path: Path) -> dict[str, list[dict[str, str]]]:
    """Returns {sheet name: [row as {header: text}]}."""
    z = zipfile.ZipFile(path)
    shared = [''.join(t.text or '' for t in si.iter(M + 't'))
              for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(M + "si")]
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    out = {}
    for sh in ET.fromstring(z.read("xl/workbook.xml")).iter(M + "sheet"):
        target = rels[sh.get(R + "id")].lstrip("/")
        xml = ET.fromstring(z.read(target if target.startswith("xl/") else "xl/" + target))
        rows = []
        for row in xml.iter(M + "row"):
            cells = {}
            for c in row.findall(M + "c"):
                v = c.find(M + "v")
                if v is None:
                    continue
                cells[re.match(r"[A-Z]+", c.get("r")).group()] = shared[int(v.text)] if c.get("t") == "s" else v.text
            rows.append(cells)
        header = rows[0]
        out[sh.get("name")] = [{header[col]: val for col, val in r.items() if col in header} for r in rows[1:]]
    return out


def find_col(row: dict[str, str], prefix: str) -> str:
    for k in row:
        if k.startswith(prefix):
            return row[k].strip()
    raise KeyError(prefix)


def null_if_dash(s: str):
    return None if s in ("", "—", "-") else s


def persona_weights() -> dict[str, dict[str, float]]:
    """{persona: {characteristic: weight}} from registry/personas (the personas are written first)."""
    return {p.stem: yaml.safe_load(p.read_text(encoding="utf-8"))["weights"]
            for p in sorted((OUT / "personas").glob("*.yaml"))}


def relevance(key: str, weights: dict[str, dict[str, float]]) -> dict:
    """R-35: weight >= 0.25 -> high, > 0 -> medium, 0 -> low."""
    return {p: "high" if w.get(key, 0) >= 0.25 else "medium" if w.get(key, 0) > 0 else "low"
            for p, w in weights.items()}


def render_scoring(s: dict | None, value_type: str) -> str:
    if s is None:
        return "scoring: null"
    lines = ["scoring:", f"  higher_is_better: {j(s['higher_is_better'])}"]
    if value_type == "number":
        lines += [f"  good: {j(s['good'])}", f"  bad: {j(s['bad'])}"]
    if s.get("enum_scores"):
        lines.append(f"  enum_scores: {j(s['enum_scores'])}")
    return "\n".join(lines)


def render_characteristic(row: dict[str, str], cfg: dict, weights: dict) -> tuple[str, str]:
    key = find_col(row, "key")
    methods = cfg.get("methods") or [m.strip() for m in find_col(row, "Метод").split("→")]
    ttl = cfg.get("ttl_days", "unset")
    if ttl == "unset":
        m = re.search(r"TTL\s+(\d+)\s*дн", find_col(row, "Частота обновления"))
        ttl = int(m.group(1)) if m else None
    title = re.sub(r"^K\d+\s+", "", find_col(row, "Критерии"))
    scope = SCOPES[find_col(row, "Уровень")]
    synonyms = [s.strip() for s in find_col(row, "Слова пользователя").split(",")]
    question = null_if_dash(find_col(row, "Вопрос отельеру"))
    rel = relevance(key, weights)

    o = [f"key: {key}", f"title: {j(title)}", f"description: {j(find_col(row, 'Что именно измеряем'))}",
         f"scope: {scope}", f"value_type: {cfg['value_type']}", f"unit: {j(cfg['unit'])}",
         f"methods: {j(methods)}", f"sources: {j(cfg['sources'])}"]
    o.append("tools:" if cfg["tools"] else "tools: {}")
    for m, (tool, params) in cfg["tools"].items():
        o.append(f"  {m}: {{tool: {tool}, params: {j(params)}}}")
        for k, v in params.items():
            if v is None:
                o.append(f"  # params.{k} = null {MISSING}")
    o.append(f"depends_on: {j(cfg['depends_on'])}")
    scoring = render_scoring(cfg["scoring"], cfg["value_type"])
    o.append(scoring)
    if cfg.get("calibrate"):
        o.append("  # стартовые good/bad (R-34): после сессии 3 заменить на P10/P90 зоны, комментарий '# P10/P90 зоны, <дата>'")
    o.append(f"# из таблицы (как считать уверенность): {find_col(row, 'Как считать уверенность')}")
    o.append("confidence_rules:")
    for m, rules in cfg["confidence"].items():
        o.append(f"  {m}:")
        for when, value, basis, *status in rules:
            st = f", status: {status[0]}" if status else ""
            o.append(f"    - {{when: {j(when)}, value: {value}{st}, basis: {j(basis)}}}")
    if "hotelier" in methods and "hotelier" not in cfg["confidence"]:
        o.append(f"  # hotelier: нет правила {MISSING}")
    o.append(f"  min_completeness: {cfg.get('min_completeness', MIN_COMPLETENESS)}")
    o.append(f"conflict_tolerance: {CONFLICT_TOLERANCE}")
    o.append(f"ttl_days: {j(ttl)}" + (f"  {MISSING}" if ttl is None else ""))
    o.append(f"hotelier_question: {j(question)}")
    o.append(f"hotelier_role: {cfg['hotelier_role']}")
    o.append(f"query_synonyms: {j(synonyms)}")
    o.append(f"persona_relevance: {j(rel)}")
    return key, "\n".join(o) + "\n"


def render_source(row: dict[str, str]) -> tuple[str, str]:
    sid = find_col(row, "id")
    access_raw = find_col(row, "Тип доступа")
    access = next(v for k, v in ACCESS.items() if access_raw.startswith(k))
    lines = [f"id: {sid}", f"name: {j(find_col(row, 'Название'))}",
             f"provider_url: {j(null_if_dash(find_col(row, 'URL провайдера')))}",
             f"access: {access}", f"license: {j(LICENSE.get(find_col(row, 'Лицензия'), find_col(row, 'Лицензия')))}",
             f"cost: {find_col(row, 'Стоимость')}", f"coverage: {j(COVERAGE[find_col(row, 'Покрытие')])}",
             f"update_frequency: {j(find_col(row, 'Частота обновления'))}", f"tool: {j(SOURCE_TOOL[sid])}",
             f"verified_on: {j(find_col(row, 'Проверено'))}"]
    limits = find_col(row, "Ограничения")
    return sid, f"# Ограничения из таблицы: {limits}\n" + "\n".join(lines) + "\n"


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sheets = read_sheets(XLSX)
    by_key = {find_col(r, "key"): r for r in sheets[SHEET_CRITERIA] if any(k.startswith("key") and r[k] for k in r)}
    missing = set(CONFIG) - set(by_key)
    if missing:
        raise SystemExit(f"keys not in the xlsx: {sorted(missing)}")
    sources = {find_col(r, "id"): r for r in sheets[SHEET_SOURCES]}
    used = {s for cfg in CONFIG.values() for s in cfg["sources"]}
    if used - set(sources):
        raise SystemExit(f"sources not in the xlsx: {sorted(used - set(sources))}")

    weights = persona_weights()
    for sub in ("characteristics", "sources"):
        (OUT / sub).mkdir(parents=True, exist_ok=True)
    for key, cfg in CONFIG.items():
        _, text = render_characteristic(by_key[key], cfg, weights)
        (OUT / "characteristics" / f"{key}.yaml").write_text(text, encoding="utf-8", newline="\n")
        log.info("characteristics/%s.yaml", key)
    for sid in sorted(used):
        _, text = render_source(sources[sid])
        (OUT / "sources" / f"{sid}.yaml").write_text(text, encoding="utf-8", newline="\n")
        log.info("sources/%s.yaml", sid)


if __name__ == "__main__":
    main()
