"""Registry loader checks (guide section 2): a valid fixture loads, each broken one fails with a clear error."""
import copy
import sqlite3
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.core.db import init_db  # noqa: E402
from backend.core.loader import RegistryError, load_registry  # noqa: E402

SOURCE = {"id": "osm", "name": "OSM", "provider_url": None, "access": "download_extract", "license": "ODbL-1.0",
          "cost": "free", "coverage": ["world"], "update_frequency": "n/a", "tool": None, "verified_on": "2026-10-25"}
GREEN = {
    "key": "green", "title": "Green", "description": "park", "scope": "hotel", "value_type": "number", "unit": "m",
    "methods": ["computed_geo"], "sources": ["osm"],
    "tools": {"computed_geo": {"tool": "osm_features_in_radius", "params": {"radius_m": 800}}},
    "depends_on": [],
    "scoring": {"higher_is_better": False, "good": 200, "bad": 800},
    "confidence_rules": {"computed_geo": [{"when": {"evidence_flag": "object_found"}, "value": 0.8, "basis": "found"},
                                          {"when": {}, "value": 0.5, "basis": "not found"}],
                         "min_completeness": 0.5},
    "conflict_tolerance": 0.3, "ttl_days": 365, "hotelier_question": None, "hotelier_role": "value",
    "query_synonyms": ["park"], "persona_relevance": {"family": "high"},
}
PERSONA = {"key": "solo", "title": "Solo", "weights": {"green": 0.6}, "demo_weights": {"price": 0.4}, "defaults": {}}


def build(tmp_path, char=None, source=None, persona=None):
    """Writes a registry from the valid fixtures with the given overrides applied; returns its root."""
    char = copy.deepcopy(GREEN) if char is None else char
    for sub, obj in (("characteristics", char), ("sources", source or SOURCE), ("personas", persona or PERSONA)):
        (tmp_path / sub).mkdir(exist_ok=True)
        (tmp_path / sub / f"{obj.get('id') or obj['key']}.yaml").write_text(
            yaml.safe_dump(obj, allow_unicode=True), encoding="utf-8")
    return tmp_path


def errors_of(root) -> str:
    with pytest.raises(RegistryError) as e:
        load_registry(root)
    return str(e.value)


def test_valid_registry_loads(tmp_path):
    reg = load_registry(build(tmp_path))
    assert set(reg.characteristics) == {"green"} and set(reg.personas) == {"solo"}
    assert "computed_geo" in reg.characteristics["green"].confidence_rules.by_method


def test_missing_source_fails(tmp_path):
    char = copy.deepcopy(GREEN)
    char["sources"] = ["osm", "nonexistent_source"]
    assert "nonexistent_source" in errors_of(build(tmp_path, char))


def test_persona_sum_not_one_fails(tmp_path):
    persona = {**PERSONA, "demo_weights": {"price": 0.3}}
    assert "sum to 1" in errors_of(build(tmp_path, persona=persona))


def test_number_good_bad_contradict_higher_is_better_fails(tmp_path):
    char = copy.deepcopy(GREEN)
    char["scoring"] = {"higher_is_better": False, "good": 800, "bad": 200}  # lower is better, but good > bad
    assert "higher_is_better=false requires good < bad" in errors_of(build(tmp_path, char))
    char["scoring"] = {"higher_is_better": True, "good": 200, "bad": 800}
    assert "higher_is_better=true requires good > bad" in errors_of(build(tmp_path, char))


def test_method_in_tools_but_not_in_methods_fails(tmp_path):
    char = copy.deepcopy(GREEN)
    char["tools"]["open_data"] = {"tool": "noise_map_at_facade", "params": {}}
    assert "not in methods" in errors_of(build(tmp_path, char))


def test_method_in_confidence_rules_but_not_in_methods_fails(tmp_path):
    char = copy.deepcopy(GREEN)
    char["confidence_rules"]["open_data"] = [{"when": {}, "value": 0.9, "basis": "x"}]
    assert "not in methods" in errors_of(build(tmp_path, char))


def test_method_without_tool_fails(tmp_path):
    char = copy.deepcopy(GREEN)
    char["methods"] = ["computed_geo", "open_data"]
    assert "no entry in tools" in errors_of(build(tmp_path, char))


def test_unknown_tool_and_depends_on_fail(tmp_path):
    char = copy.deepcopy(GREEN)
    char["tools"]["computed_geo"]["tool"] = "magic_tool"
    char["depends_on"] = ["ghost"]
    msg = errors_of(build(tmp_path, char))
    assert "magic_tool" in msg and "ghost" in msg


def test_bad_hotelier_role_fails(tmp_path):
    char = copy.deepcopy(GREEN)
    char["hotelier_role"] = "boss"
    assert "hotelier_role" in errors_of(build(tmp_path, char))


def test_unknown_when_key_and_missing_min_completeness_fail(tmp_path):
    char = copy.deepcopy(GREEN)
    char["confidence_rules"]["computed_geo"][0]["when"] = {"color": "red"}
    assert "color" in errors_of(build(tmp_path, char))
    char = copy.deepcopy(GREEN)
    del char["confidence_rules"]["min_completeness"]
    assert "min_completeness" in errors_of(build(tmp_path, char))


def test_enum_without_scores_and_persona_weight_on_null_scoring_fail(tmp_path):
    char = copy.deepcopy(GREEN)
    char.update(value_type="enum", scoring={"higher_is_better": True})
    assert "enum_scores" in errors_of(build(tmp_path, char))
    char = copy.deepcopy(GREEN)
    char["scoring"] = None
    assert "scoring is null" in errors_of(build(tmp_path, char))


def test_sqlite_schema_has_facades_and_checks():
    conn = init_db(":memory:")
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"hotels", "facades", "characteristic_values", "hotelier_questions", "agent_trace"} <= tables
    conn.execute("INSERT INTO hotels (hotel_id) VALUES ('h1')")
    conn.execute("INSERT INTO facades (facade_id, hotel_id, exposure) VALUES ('h1:f1', 'h1', 'street')")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO facades (facade_id, hotel_id, exposure) VALUES ('h1:f2', 'h1', 'roof')")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO characteristic_values (hotel_id, key, status) VALUES ('h1', 'k', 'maybe')")


def test_unknown_source_tool_fails_and_null_tool_passes(tmp_path):
    assert load_registry(build(tmp_path))  # SOURCE has tool: null
    assert "magic_reader" in errors_of(build(tmp_path, source={**SOURCE, "tool": "magic_reader"}))


def test_method_without_matching_source_fails(tmp_path):
    char = copy.deepcopy(GREEN)
    char["methods"] = ["computed_geo", "hotelier"]          # no source with access hotelier
    assert "method hotelier has no source" in errors_of(build(tmp_path, char))


def test_method_matching_two_sources_fails(tmp_path):
    root = build(tmp_path, source={**SOURCE, "tool": "osm_features_in_radius"})
    (root / "sources" / "osm2.yaml").write_text(yaml.safe_dump({**SOURCE, "id": "osm2", "tool": "osm_features_in_radius"}),
                                               encoding="utf-8")
    char = copy.deepcopy(GREEN)
    char["sources"] = ["osm", "osm2"]
    (root / "characteristics" / "green.yaml").write_text(yaml.safe_dump(char, allow_unicode=True), encoding="utf-8")
    assert "matches several sources" in errors_of(root)
