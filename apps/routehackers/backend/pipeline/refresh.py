"""make refresh (guide section 10, доп. 4 "актуализация"): recompute only the CharacteristicValue rows
whose `valid_until` has passed. Only the expired characteristic itself is replaced - `collect_hotel` may
recompute a dependency along the way (e.g. `room_exposure` while refreshing `quiet_night`, guide
section 6), but that recomputed row is discarded here, so a hotelier's confirmed answer for the
dependency is never silently overwritten by a fresh `computed_geo` guess.

Demo scenario (R-47): `make demo-expire` (`backend/pipeline/mark_demo_refresh.py`) pushes one key
hotel's current `transit_frequency` into the past and flags it `demo_scenario: true`; `make refresh`
then finds and recomputes it like any other expired value - no code path is specific to the demo row.

Run from the repo root: .venv/Scripts/python -X utf8 backend/pipeline/refresh.py
"""
import json
import logging
import sqlite3
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.agents import planner  # noqa: E402
from backend.agents.llm_client import get_llm  # noqa: E402
from backend.core.loader import load_registry  # noqa: E402
from backend.pipeline.collect import REGION  # noqa: E402
from backend.pipeline.run_tools import contexts, env  # noqa: E402
from backend.search.store import DB_PATH  # noqa: E402

log = logging.getLogger("refresh")
ROOT = Path(__file__).resolve().parents[2]


def expired_keys(conn: sqlite3.Connection, today: str) -> dict[str, set[str]]:
    """{hotel_id: {characteristic_key, ...}} with >= 1 current row past its `valid_until`."""
    rows = conn.execute(
        "SELECT DISTINCT hotel_id, key FROM characteristic_values "
        "WHERE is_current = 1 AND valid_until IS NOT NULL AND valid_until < ?", (today,)).fetchall()
    out: dict[str, set[str]] = {}
    for hotel_id, key in rows:
        out.setdefault(hotel_id, set()).add(key)
    return out


def _js(x):
    return None if x is None else json.dumps(x, ensure_ascii=False, default=str)


def refresh(db_path: Path = DB_PATH, today: str | None = None) -> list[dict]:
    today = today or date.today().isoformat()
    reg = load_registry()
    e = env()
    llm = get_llm()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    exp = expired_keys(conn, today)
    if not exp:
        log.info("nothing expired as of %s", today)
        conn.close()
        return []
    ctx_by_id = {c.hotel_id: c for c in contexts()}
    trace = planner.Trace()
    report: list[dict] = []
    with conn:
        for hotel_id, keys in exp.items():
            ctx = ctx_by_id.get(hotel_id)
            if ctx is None:
                log.warning("hotel %s is not in data/hotels_zone.json, skipped", hotel_id)
                continue
            for key in sorted(keys):
                new_values = [v for v in planner.collect_hotel(ctx, reg, e, REGION, trace, today, llm, keys=[key])
                             if v.key == key]   # discard recomputed depends_on rows: do not touch their data
                for v in new_values:
                    old_rows = conn.execute(
                        "SELECT id, evidence FROM characteristic_values WHERE hotel_id=? AND key=? "
                        "AND scope_ref IS ? AND is_current=1", (hotel_id, key, v.scope_ref)).fetchall()
                    demo = any(json.loads(r["evidence"] or "{}").get("demo_scenario") for r in old_rows)
                    for row in old_rows:
                        conn.execute("UPDATE characteristic_values SET is_current=0 WHERE id=?", (row["id"],))
                    conn.execute(
                        "INSERT INTO characteristic_values (hotel_id, key, scope_ref, value, status, method, "
                        "source, evidence, confidence, confidence_basis, retrieved_at, valid_until, is_current) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1)",
                        (v.hotel_id, v.key, v.scope_ref, _js(v.value), v.status, v.method, _js(v.source),
                         _js(v.evidence), v.confidence, v.confidence_basis, v.retrieved_at, v.valid_until))
                    report.append({"hotel_id": hotel_id, "key": key, "scope_ref": v.scope_ref,
                                  "old_rows": len(old_rows), "new_value": v.value,
                                  "new_valid_until": v.valid_until, "demo_scenario": demo})
        conn.executemany(
            "INSERT INTO agent_trace (hotel_id, key, step, action, tool, input, output, decided, ts) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            [(r["hotel_id"], r["key"], r["step"], r["action"], r["tool"], r["input"], r["output"], r["decided"], r["ts"])
             for r in trace.rows])
    conn.close()
    write_report(report, today)
    return report


def write_report(report: list[dict], today: str) -> None:
    L = ["# Актуализация (`make refresh`, guide section 10)", "",
        f"Запущено `backend/pipeline/refresh.py` {today}. Обновлено значений: {len(report)}. "
        "Перезапускаются только значения с истёкшим `valid_until`; зависимости (например, `room_exposure` "
        "для `quiet_night`), пересчитанные заодно, не перезаписываются.", "",
        "| Отель | key | Сторона/номер | Новое значение | Новый срок | Демо-сценарий (R-47) |",
        "|---|---|---|---|---|---|"]
    for r in report:
        L.append(f"| {r['hotel_id']} | {r['key']} | {(r['scope_ref'] or '').split(':')[-1] or 'отель'} | "
                 f"{r['new_value']} | {r['new_valid_until']} | {'да' if r['demo_scenario'] else ''} |")
    if not report:
        L.append("| — | — | — | — | — | — |")
    (ROOT / "eval" / "refresh-summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    rows = refresh()
    log.info("refreshed %d values", len(rows))
