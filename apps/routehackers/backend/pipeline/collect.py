"""make collect: planner -> validator -> hotelier_agent for every hotel of the zone -> data/demo.sqlite.

Run from the repo root: .venv/Scripts/python -X utf8 backend/pipeline/collect.py
Needs data/raw/osm_zone.json, noise_points.json, gtfs_zone.json (see run_tools.py). With LLM_API_KEY,
LLM_BASE_URL and LLM_MODEL set, the planner and the answer parser use the LLM; without them - rules.
The database is rebuilt from scratch on every run; a short report goes to eval/collect-summary.md.
"""
import json
import logging
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.agents import hotelier_agent, planner  # noqa: E402
from backend.agents.llm_client import get_llm  # noqa: E402
from backend.core.db import init_db  # noqa: E402
from backend.core.loader import load_registry  # noqa: E402
from backend.pipeline.run_tools import contexts, env  # noqa: E402

log = logging.getLogger("collect")
ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "demo.sqlite"
REGION = {"berlin", "germany"}   # data/zone.yaml: Hackescher Markt, Berlin (R-13)


def main(db_path: Path = DB_PATH) -> None:
    reg = load_registry()
    e = env()
    if e.geo is None:
        raise SystemExit("data/raw/osm_zone.json missing: run backend/pipeline/extract_zone_osm.py")
    llm = get_llm()
    log.info("LLM: %s", "on" if llm else "off (no key) - registry order and rule-based parsing")
    zone = yaml.safe_load((ROOT / "data" / "zone.yaml").read_text(encoding="utf-8"))
    hotels = {h["hotel_id"]: h for h in json.loads((ROOT / "data" / "hotels_zone.json").read_text(encoding="utf-8"))["hotels"]}
    today = date.today().isoformat()
    trace = planner.Trace()
    all_values, all_questions, facade_rows = [], [], []
    for ctx in contexts():
        values = planner.collect_hotel(ctx, reg, e, REGION, trace, today, llm)
        values, questions = hotelier_agent.handle_hotel(ctx.hotel_id, reg, values, ctx.facades, trace, today, llm)
        all_values += values
        all_questions += questions
        for f in ctx.facades or []:
            d = f.to_dict()
            facade_rows.append((f.facade_id, ctx.hotel_id, d["geom_wkt"], round(f.azimuth_deg, 1), f.exposure,
                                f.nearest_road, f.nearest_road_class, f.nearest_road_dist_m))
    tmp = db_path.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    conn = init_db(tmp)
    with conn:
        conn.executemany("INSERT INTO hotels VALUES (?,?,?,?,?,?,?,?)", [
            (h["hotel_id"], h["name"], h["lat"], h["lon"], json.dumps({"tourism": h["type"]}), h["building_geom"],
             int(h["building_levels"]) if str(h.get("building_levels") or "").isdigit() else None,
             zone["source"]["extract_timestamp"]) for h in hotels.values()])
        conn.executemany("INSERT INTO facades VALUES (?,?,?,?,?,?,?,?)", facade_rows)
        conn.executemany(
            "INSERT INTO characteristic_values (hotel_id, key, scope_ref, value, status, method, source, evidence, "
            "confidence, confidence_basis, retrieved_at, valid_until, is_current) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(v.hotel_id, v.key, v.scope_ref, _js(v.value), v.status, v.method, _js(v.source), _js(v.evidence),
              v.confidence, v.confidence_basis, v.retrieved_at, v.valid_until, v.is_current) for v in all_values])
        conn.executemany(
            "INSERT INTO hotelier_questions (hotel_id, key, reason, question, asked_at, answer_text, answered_at) "
            "VALUES (?,?,?,?,?,?,?)",
            [(q["hotel_id"], q["key"], q["reason"], q["question"], q["asked_at"], q["answer_text"], q["answered_at"])
             for q in all_questions])
        conn.executemany(
            "INSERT INTO agent_trace (hotel_id, key, step, action, tool, input, output, decided, ts) VALUES (?,?,?,?,?,?,?,?,?)",
            [(r["hotel_id"], r["key"], r["step"], r["action"], r["tool"], r["input"], r["output"], r["decided"], r["ts"])
             for r in trace.rows])
    conn.execute("VACUUM")
    conn.close()
    db_path.unlink(missing_ok=True)
    tmp.rename(db_path)
    log.info("wrote %s: %d values, %d questions, %d trace rows", db_path, len(all_values), len(all_questions), len(trace.rows))
    write_summary(db_path, hotels, today)


def _js(x):
    return json.dumps(x, ensure_ascii=False, default=str)


def write_summary(db_path: Path, hotels: dict, today: str) -> None:
    import sqlite3
    conn = sqlite3.connect(db_path)
    key_ids = [c["hotel_id"] for c in yaml.safe_load((ROOT / "data" / "key_hotels.yaml").read_text(encoding="utf-8"))["candidates"]]
    st = conn.execute("SELECT key, status, COUNT(*) FROM characteristic_values WHERE is_current = 1 GROUP BY key, status").fetchall()
    by_key: dict = {}
    for k, s, n in st:
        by_key.setdefault(k, Counter())[s] = n
    asked = {r[0] for r in conn.execute("SELECT DISTINCT hotel_id FROM hotelier_questions")}
    answered = {r[0] for r in conn.execute("SELECT DISTINCT hotel_id FROM hotelier_questions WHERE answer_text IS NOT NULL")}
    closed_unknown = conn.execute("SELECT COUNT(DISTINCT hotel_id) FROM characteristic_values WHERE status = 'unknown' AND is_current = 0 "
                                  "AND json_extract(evidence, '$.closed_by') IS NOT NULL").fetchone()[0]
    conflicts = conn.execute(
        "SELECT hotel_id, key, scope_ref, method, value, json_extract(evidence, '$.hotelier.quote') FROM characteristic_values "
        "WHERE status = 'conflict' AND is_current = 1 ORDER BY hotel_id, scope_ref, method").fetchall()
    L = ["# Сборка demo.sqlite (`make collect`)", "",
         f"Сгенерировано `backend/pipeline/collect.py` {today}. Отелей: {len(hotels)}. Ответы отельеров — имитация "
         "(пишут Analyst и PM, D-14).", "",
         "## Статусы текущих значений", "", "| key | confirmed | inferred | conflict | unknown |", "|---|---|---|---|---|"]
    for k in sorted(by_key):
        c = by_key[k]
        L.append(f"| {k} | {c['confirmed']} | {c['inferred']} | {c['conflict']} | {c['unknown']} |")
    L += ["", "## Вопросы отельерам (R-15)", "",
          f"- Спросили {len(asked)} из {len(hotels)} отелей ({len(asked) / len(hotels):.0%}); ответ есть у {len(answered)} "
          f"(профили только у ключевой десятки).",
          f"- Ключевая десятка без вопроса: {', '.join(hotels[h]['name'] for h in key_ids if h not in asked) or 'нет'}.",
          f"- Отелей, где `unknown` закрыт ответом отельера: {closed_unknown}.", "",
          "### По характеристикам", "",
          "Высокая доля вопросов у характеристики без открытого источника — по замыслу: спросить отельера — "
          "единственный способ узнать значение. У характеристик с открытыми данными отельер только уточняет.", "",
          "| key | Отелей со значением из открытых данных | Спросили | Повод | Ответ есть |", "|---|---|---|---|---|"]
    for k in sorted(by_key):
        auto = conn.execute("SELECT COUNT(DISTINCT hotel_id) FROM characteristic_values WHERE key = ? AND is_current = 1 "
                            "AND status != 'unknown' AND method != 'hotelier'", (k,)).fetchone()[0]
        reasons = conn.execute("SELECT reason, COUNT(DISTINCT hotel_id) FROM hotelier_questions WHERE key = ? GROUP BY reason", (k,)).fetchall()
        n_asked = conn.execute("SELECT COUNT(DISTINCT hotel_id) FROM hotelier_questions WHERE key = ?", (k,)).fetchone()[0]
        n_ans = conn.execute("SELECT COUNT(DISTINCT hotel_id) FROM hotelier_questions WHERE key = ? AND answer_text IS NOT NULL", (k,)).fetchone()[0]
        L.append(f"| {k} | {auto} из {len(hotels)} | {n_asked} | {', '.join(f'{r} {n}' for r, n in reasons) or '—'} | {n_ans} |")
    L += ["",
          "## Конфликты (не усредняются, оба значения хранятся)", "",
          "| Отель | key | Сторона | Метод | Балл | Цитата отельера |", "|---|---|---|---|---|---|"]
    for h, k, ref, m, v, q in conflicts:
        L.append(f"| {hotels[h]['name']} | {k} | {(ref or '').split(':')[-1] or 'отель'} | {m} | {v} | {q or '—'} |")
    (ROOT / "eval" / "collect-summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    conn.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    main()
