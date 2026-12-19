"""Demo scenario for `make refresh` (R-47, guide section 10, доп. 4 "актуализация"): push one key
hotel's current `transit_frequency` value into the past and flag it `demo_scenario: true`, so that
`make refresh` has a real expired value to find and recompute - no code in refresh.py is specific to
this row, it just happens to already be overdue. Idempotent: run again after `make collect` has
rebuilt `demo.sqlite` from scratch; running it twice in a row picks nothing (already seeded).

Run from the repo root: .venv/Scripts/python -X utf8 backend/pipeline/mark_demo_refresh.py
"""
import json
import sqlite3
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.search.store import DB_PATH  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PAST_VALID_UNTIL = "2026-01-01"   # ttl_days for transit_frequency is 30 (guide section 2a): well past due


def main(db_path: Path = DB_PATH) -> None:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    already = conn.execute(
        "SELECT hotel_id FROM characteristic_values WHERE key='transit_frequency' AND is_current=1 "
        "AND json_extract(evidence, '$.demo_scenario') = 1").fetchone()
    if already:
        print(f"already seeded: {already['hotel_id']}")
        conn.close()
        return
    key_ids = [c["hotel_id"] for c in
              yaml.safe_load((ROOT / "data" / "key_hotels.yaml").read_text(encoding="utf-8"))["candidates"]]
    row, hid = None, None
    for hid in key_ids:
        row = conn.execute(
            "SELECT id, evidence FROM characteristic_values WHERE hotel_id=? AND key='transit_frequency' "
            "AND is_current=1", (hid,)).fetchone()
        if row:
            break
    if row is None:
        raise SystemExit("no key hotel has a current transit_frequency value - run `make collect` first")
    evidence = json.loads(row["evidence"] or "{}")
    evidence["demo_scenario"] = True
    with conn:
        conn.execute("UPDATE characteristic_values SET valid_until = ?, evidence = ? WHERE id = ?",
                    (PAST_VALID_UNTIL, json.dumps(evidence, ensure_ascii=False), row["id"]))
    conn.close()
    print(f"seeded demo expiry for {hid} (transit_frequency), valid_until={PAST_VALID_UNTIL}")


if __name__ == "__main__":
    main()
