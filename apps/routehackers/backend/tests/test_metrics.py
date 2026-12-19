"""backend/pipeline/metrics.py on a tiny temporary database (not on data/demo.sqlite)."""
import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.pipeline import metrics  # noqa: E402

SCHEMA = """
CREATE TABLE hotels (hotel_id TEXT PRIMARY KEY, name TEXT);
CREATE TABLE characteristic_values (id INTEGER PRIMARY KEY, hotel_id TEXT, key TEXT, scope_ref TEXT, value TEXT,
  status TEXT, method TEXT, confidence REAL, is_current INTEGER DEFAULT 1);
CREATE TABLE hotelier_questions (id INTEGER PRIMARY KEY, hotel_id TEXT, key TEXT, reason TEXT, answer_text TEXT);
"""
KEY_YAML = "candidates:\n  - {hotel_id: h1}\n  - {hotel_id: h2}\n"


def cv(db, h, k, scope, value, status, method, conf=0.8, cur=1):
    db.execute("INSERT INTO characteristic_values (hotel_id,key,scope_ref,value,status,method,confidence,is_current)"
               " VALUES (?,?,?,?,?,?,?,?)", (h, k, scope, json.dumps(value), status, method, conf, cur))


@pytest.fixture
def env(tmp_path):
    p = tmp_path / "t.sqlite"
    db = sqlite3.connect(p)
    db.executescript(SCHEMA)
    for h in ("h1", "h2", "h3"):
        db.execute("INSERT INTO hotels VALUES (?, ?)", (h, h))
    # room_exposure: h1 two sides known, h2 one unknown, h3 none
    cv(db, "h1", "room_exposure", "h1:f1", "street", "confirmed", "computed_geo")
    cv(db, "h1", "room_exposure", "h1:f2", "courtyard", "confirmed", "computed_geo")
    cv(db, "h2", "room_exposure", "h2:f1", None, "unknown", None, None)
    cv(db, "h1", "room_exposure", "room_category:Loft", "courtyard", "confirmed", "hotelier")   # not a separate unit
    cv(db, "h1", "room_exposure", "h1:f2", "street", "confirmed", "computed_geo", cur=0)        # old value ignored
    # quiet_night: h1 f1 conflict (0.9 vs 0.2 -> worst 0.2), h1 f2 quiet
    cv(db, "h1", "quiet_night", "h1:f1", 0.9, "conflict", "open_data")
    cv(db, "h1", "quiet_night", "h1:f1", 0.2, "conflict", "computed_geo")
    cv(db, "h1", "quiet_night", "h1:f2", 0.8, "confirmed", "open_data")
    # soundproofing: only h1 answered
    cv(db, "h1", "soundproofing", None, True, "confirmed", "hotelier")
    cv(db, "h2", "soundproofing", None, None, "unknown", None, None)
    q = "INSERT INTO hotelier_questions (hotel_id,key,reason,answer_text) VALUES (?,?,?,?)"
    db.execute(q, ("h1", "quiet_night", "conflict", "тихо"))
    db.execute(q, ("h1", "soundproofing", "unknown", "есть"))
    db.execute(q, ("h2", "soundproofing", "unknown", None))
    db.commit()
    db.close()
    ky = tmp_path / "key.yaml"
    ky.write_text(KEY_YAML, encoding="utf-8")
    return tmp_path, p, ky


def run(env, labels_text=None):
    d, p, ky = env
    lp = d / "labels.csv"
    if labels_text is not None:
        lp.write_text(labels_text, encoding="utf-8")
    out = d / "metrics.md"
    assert metrics.main(["--db", str(p), "--labels", str(lp), "--key-hotels", str(ky), "--out", str(out)]) == 0
    return out.read_text(encoding="utf-8")


def test_coverage_units_and_hotels(env):
    d, p, ky = env
    db = sqlite3.connect(p)
    cov = metrics.coverage(db, ["room_exposure", "soundproofing", "quiet_night"], None, frozenset({"room_exposure", "quiet_night"}))
    assert cov["room_exposure"] == (2, 3, 1, 3)   # f1, f2 known; h2:f1 unknown; room category not a unit
    assert cov["soundproofing"] == (1, 2, 1, 3)
    assert cov["quiet_night"] == (2, 2, 1, 3)
    assert metrics.coverage(db, ["room_exposure"], {"h2"})["room_exposure"] == (0, 1, 0, 1)


def test_question_share(env):
    d, p, ky = env
    q = metrics.questions(sqlite3.connect(p), ["soundproofing", "quiet_night"], None)
    assert q["per"]["soundproofing"][:2] == (2, 1)
    assert q["total"] == (2, 1, 3, 2)


def test_no_labels_does_not_fail(env):
    text = run(env)
    assert "Разметки нет, точность не посчитана" in text
    assert "10 отелей — ориентир, не статистика" in text


def test_empty_labels_file(env):
    assert "Разметки нет, точность не посчитана" in run(env, "hotel_id,key,scope_ref,label,source_of_truth,labelled_by\n")


def test_missing_columns(env):
    assert "нет столбцов" in run(env, "hotel_id,key\nh1,quiet_night\n")


def test_accuracy_with_conflict_worst_value_and_skips(env):
    header = "hotel_id,key,scope_ref,label,source_of_truth,labelled_by\n"
    rows = (
        "h1,room_exposure,h1:f1,street,снимки улиц,analyst\n"      # hit
        "h1,room_exposure,h1:f2,street,снимки улиц,analyst\n"      # miss (system: courtyard)
        "h1,quiet_night,h1:f1,noisy,снимки улиц,pm\n"              # conflict -> worst 0.2 -> bad: hit
        "h1,quiet_night,h1:f2,noisy,снимки улиц,pm\n"              # system 0.8 -> good: miss
        "h2,room_exposure,h2:f1,street,снимки улиц,pm\n"           # system unknown
        "h1,soundproofing,,true,сайт,pm\n"                         # excluded (R-25)
        "h1,quiet_night,h1:f1,loud,снимки улиц,pm\n"               # not in vocabulary
        "h1,quiet_night,h1:f2,quiet,,pm\n"                         # no source of truth
        "h1,room_exposure,h1:f9,street,снимки,pm\n"                # no such unit
    )
    d, p, ky = env
    lp = d / "labels.csv"
    lp.write_text(header + rows, encoding="utf-8")
    from backend.core.loader import load_registry
    reg = load_registry()
    r_rows, errs = metrics.read_labels(lp)
    assert not errs
    acc = metrics.accuracy(sqlite3.connect(p), reg, r_rows)
    re_, qn = acc["per_key"]["room_exposure"], acc["per_key"]["quiet_night"]
    assert (re_["n"], re_["hit"], re_["abstain"]) == (3, 1, 1)
    assert (qn["n"], qn["hit"]) == (2, 1)
    assert len(acc["skipped"]) == 4
    # per method: open_data says good on f1 (0.9) while truth is noisy -> miss; computed_geo 0.2 -> hit
    assert acc["per_method"][("quiet_night", "computed_geo")][:2] == [1, 1]   # only f1 has this method
    assert acc["per_method"][("quiet_night", "open_data")][:2] == [2, 0]

    text = run(env, header + rows)
    assert "Разметки нет" not in text and "Расхождения с разметкой" in text


def test_blank_label_rows_are_ignored(env):
    header = "hotel_id,key,scope_ref,label,source_of_truth,labelled_by,hotel_name\n"
    text = run(env, header + "h1,room_exposure,h1:f1,,,,H1\nh1,quiet_night,h1:f1,,,,H1\n")
    assert "нет заполненных строк" in text
    text = run(env, header + "h1,room_exposure,h1:f1,,,,H1\nh1,room_exposure,h1:f2,courtyard,снимки улиц,pm,H1\n")
    assert "| room_exposure | 1 | 1 |" in text and "Пропущенные" not in text


def test_labeling_sheet_has_no_system_values(env, tmp_path):
    from backend.pipeline import make_labeling_sheet as mls
    d, p, ky = env
    db = sqlite3.connect(p)
    db.execute("CREATE TABLE facades (facade_id TEXT, hotel_id TEXT, geom TEXT, azimuth_deg REAL, exposure TEXT,"
               " nearest_road TEXT)")
    db.execute("INSERT INTO facades VALUES ('h1:f2','h1','LINESTRING (13.0 52.0, 13.002 52.0)',180,'street','X-Str')")
    db.execute("INSERT INTO facades VALUES ('h1:f10','h1','LINESTRING (13.0 52.0, 13.0 52.002)',90,'courtyard','Y')")
    db.commit()
    rows = mls.sheet_rows(db, [{"hotel_id": "h1", "name": "H1"}, {"hotel_id": "h2"}])
    assert [r["scope_ref"] for r in rows] == ["h1:f2", "h1:f2", "h1:f10", "h1:f10"]   # numeric order, 2 keys
    assert rows[0]["faces"] == "Ю" and rows[0]["side_lon"] == "13.001000"
    assert "heading=0" in rows[0]["streetview_link"]
    values = {v for r in rows for k, v in r.items() if not k.endswith("_link")}
    assert not values & {"street", "courtyard", "X-Str", "Y"}   # no exposure, no nearest road
    assert all(r["label"] == "" for r in rows)
