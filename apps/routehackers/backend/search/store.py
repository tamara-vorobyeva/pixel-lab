"""Reads `data/demo.sqlite` and `data/demo_prices.yaml` back into Python objects for the search module.
The storage schema (guide section 3) only has the raw columns; this is the inverse of
`backend/pipeline/collect.py`'s INSERTs."""
import json
import sqlite3
from pathlib import Path

import yaml

from ..agents.validator import CharacteristicValue

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "demo.sqlite"
PRICES_PATH = ROOT / "data" / "demo_prices.yaml"


def _row_to_value(row: sqlite3.Row) -> CharacteristicValue:
    return CharacteristicValue(
        hotel_id=row["hotel_id"], key=row["key"], scope_ref=row["scope_ref"],
        value=json.loads(row["value"]) if row["value"] is not None else None,
        status=row["status"], method=row["method"],
        source=json.loads(row["source"]) if row["source"] is not None else None,
        evidence=json.loads(row["evidence"]) if row["evidence"] is not None else {},
        confidence=row["confidence"], confidence_basis=row["confidence_basis"],
        retrieved_at=row["retrieved_at"], valid_until=row["valid_until"], is_current=row["is_current"])


def load_values(conn: sqlite3.Connection, current_only: bool = True) -> dict[str, list[CharacteristicValue]]:
    """{hotel_id: [CharacteristicValue, ...]}."""
    conn.row_factory = sqlite3.Row
    sql = "SELECT * FROM characteristic_values"
    if current_only:
        sql += " WHERE is_current = 1"
    out: dict[str, list[CharacteristicValue]] = {}
    for row in conn.execute(sql):
        out.setdefault(row["hotel_id"], []).append(_row_to_value(row))
    return out


def load_hotels(conn: sqlite3.Connection) -> dict[str, dict]:
    """{hotel_id: {name, lat, lon, type, building_levels}}."""
    conn.row_factory = sqlite3.Row
    out = {}
    for row in conn.execute("SELECT * FROM hotels"):
        tags = json.loads(row["osm_tags"]) if row["osm_tags"] else {}
        out[row["hotel_id"]] = {"name": row["name"], "lat": row["lat"], "lon": row["lon"],
                                "type": tags.get("tourism"), "building_levels": row["building_levels"]}
    return out


def load_questions(conn: sqlite3.Connection, hotel_id: str) -> list[dict]:
    """Hotelier questions of one hotel (D-29, read only): the question the agent asked and the simulated
    answer, if any. Answers are simulated (R-25, R-42): the UI marks them "имитация"."""
    rows = conn.execute(
        "SELECT key, reason, question, asked_at, answer_text, answered_at FROM hotelier_questions "
        "WHERE hotel_id = ? ORDER BY id", (hotel_id,)).fetchall()
    return [{"key": r[0], "reason": r[1], "question": r[2], "asked_at": r[3], "answer_text": r[4],
             "answered_at": r[5], "simulated": True} for r in rows]


def load_prices(path: Path = PRICES_PATH) -> dict[str, dict]:
    """{hotel_id: {type, price_from, price_to}}. A hotel without an entry has an unknown price (R-44):
    it is not excluded by the budget filter, only marked unknown."""
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    return doc.get("prices", {})


def open_db(path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn
