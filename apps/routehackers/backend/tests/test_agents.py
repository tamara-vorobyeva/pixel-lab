"""Planner, validator and hotelier agent (guide sections 6-8) on the real registry with stub tools and a mock LLM."""
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.agents import hotelier_agent, planner, validator  # noqa: E402
from backend.agents.validator import CharacteristicValue  # noqa: E402
from backend.core.loader import load_registry  # noqa: E402
from backend.tools import TOOLS, HotelContext, ToolResult  # noqa: E402
from backend.tools.facades import Facade  # noqa: E402

TODAY = "2026-10-26"
HID = "osm_way_1"


@pytest.fixture(scope="module")
def reg():
    return load_registry()


class MockLLM:
    def __init__(self, reply):
        self.reply = reply

    def chat_json(self, system, user):
        return self.reply


def facade(fid, exposure, road=None):
    from shapely.geometry import LineString
    return Facade(facade_id=f"{HID}:{fid}", geom=LineString([(0, 0), (10, 0)]), normal=(0, 1), azimuth_deg=0,
                  length_m=10, exposure=exposure, nearest_road=road)


def stub_tools(monkeypatch, map_scores, osm_scores, facades, map_flags=None):
    """room_exposure -> facades; quiet_night: map and OSM scores per side (None = no value)."""
    def exposure(ctx, params, env):
        ctx.facades = facades
        return ToolResult(value={f.facade_id: f.exposure for f in facades}, completeness=1.0,
                          evidence={"building_contour": True, "facades": [{"facade_id": f.facade_id, "exposure": f.exposure} for f in facades]},
                          source_version="osm-test")

    def noise_map(ctx, params, env):
        val = {f"{HID}:{k}": v for k, v in map_scores.items() if v is not None}
        per = {f"{HID}:{k}": {"db": 40 + (1 - v) * 25, "exposure": "x", "own_facade_points": (map_flags or {}).get(k, True)}
               for k, v in map_scores.items() if v is not None}
        if not val:
            return ToolResult(value=None, completeness=0.0, evidence={"reason": "no points"})
        return ToolResult(value=val, completeness=len(val) / len(facades), evidence={"scope": "facade", "facades": per,
                          "building_contour": True}, source_version="map-test")

    def noise_osm(ctx, params, env):
        val = {f"{HID}:{k}": v for k, v in osm_scores.items()}
        per = {f"{HID}:{k}": {"db_estimate": 40 + (1 - v) * 25, "exposure": "x"} for k, v in osm_scores.items()}
        return ToolResult(value=val, completeness=1.0, evidence={"scope": "facade", "facades": per, "building_contour": True},
                          source_version="osm-test")

    def const(value):
        return lambda ctx, params, env: ToolResult(value=value, completeness=1.0, evidence={"object_found": True},
                                                   source_version="t")

    monkeypatch.setitem(TOOLS, "facade_exposure", exposure)
    monkeypatch.setitem(TOOLS, "noise_map_at_facade", noise_map)
    monkeypatch.setitem(TOOLS, "facade_noise", noise_osm)
    monkeypatch.setitem(TOOLS, "osm_features_in_radius", const(10))
    monkeypatch.setitem(TOOLS, "gtfs_stop_frequency", const(50.0))


def run(reg, llm=None):
    ctx = HotelContext(hotel_id=HID, point=None)
    trace = planner.Trace()
    vals = planner.collect_hotel(ctx, reg, None, {"berlin"}, trace, TODAY, llm)
    return ctx, vals, trace


# ------------------------------------------------------------------ planner


def test_dependency_order_puts_room_exposure_first(reg):
    order = planner.dependency_order(reg)
    assert order.index("room_exposure") < order.index("quiet_night")


def test_source_filter_drops_paid_and_uncovered(reg):
    ok, _ = planner.usable_source(reg, "berlin_noise_2022", {"berlin"})
    assert ok
    ok, why = planner.usable_source(reg, "berlin_noise_2022", {"kaliningrad"})
    assert not ok and "coverage" in why
    paid = reg.sources["osm_geofabrik"].model_copy(update={"cost": "paid"})
    reg2 = type(reg)(characteristics=reg.characteristics, sources={**reg.sources, "osm_geofabrik": paid}, personas=reg.personas)
    ok, why = planner.usable_source(reg2, "osm_geofabrik", {"berlin"})
    assert not ok and "paid" in why


def test_source_for_method(reg):
    qn = reg.characteristics["quiet_night"]
    assert planner.source_for_method(qn, "open_data", reg) == "berlin_noise_2022"
    assert planner.source_for_method(qn, "computed_geo", reg) == "osm_geofabrik"
    assert planner.source_for_method(qn, "hotelier", reg) == "hotelier"


def test_outside_berlin_noise_map_is_skipped(reg, monkeypatch):
    f = [facade("f1", "street")]
    stub_tools(monkeypatch, {"f1": 0.2}, {"f1": 0.25}, f)
    ctx = HotelContext(hotel_id=HID, point=None)
    trace = planner.Trace()
    vals = planner.collect_hotel(ctx, reg, None, {"kaliningrad"}, trace, TODAY, keys=["quiet_night"])
    qn = [v for v in vals if v.key == "quiet_night"]
    assert {v.method for v in qn} == {"computed_geo"}
    assert any(r["action"] == "select_source" and r["decided"].startswith("skip") for r in trace.rows)


def test_llm_order_only_from_registry(reg):
    qn = reg.characteristics["quiet_night"]
    trace = planner.Trace()
    t = trace.bind(HID)
    steps = planner.plan(qn, reg, {"berlin"}, t, MockLLM({"order": ["computed_geo", "open_data"]}))
    assert [m for m, _ in steps] == ["computed_geo", "open_data", "hotelier"]
    steps = planner.plan(qn, reg, {"berlin"}, t, MockLLM({"order": ["guess_value", "open_data"]}))
    assert [m for m, _ in steps] == ["open_data", "computed_geo", "hotelier"]
    steps = planner.plan(qn, reg, {"berlin"}, t, MockLLM(None))
    assert [m for m, _ in steps] == ["open_data", "computed_geo", "hotelier"]


# ------------------------------------------------------------------ validator


def test_conflict_keeps_both_values_and_agreement_is_cross_check(reg, monkeypatch):
    f = [facade("f1", "street"), facade("f2", "courtyard"), facade("f3", "courtyard")]
    # f1 agree, f2 differ by 0.5 > 0.4, f3 no map value -> OSM is the main value
    stub_tools(monkeypatch, {"f1": 0.3, "f2": 0.95, "f3": None}, {"f1": 0.35, "f2": 0.45, "f3": 0.8}, f)
    ctx, vals, trace = run(reg)
    qn = [v for v in vals if v.key == "quiet_night"]
    f1 = [v for v in qn if v.scope_ref.endswith("f1")]
    assert len(f1) == 1 and f1[0].method == "open_data" and f1[0].status == "confirmed"
    assert f1[0].evidence["cross_check"][0]["method"] == "computed_geo"
    f2 = [v for v in qn if v.scope_ref.endswith("f2")]
    assert {v.status for v in f2} == {"conflict"} and {v.value for v in f2} == {0.95, 0.45}
    f3 = [v for v in qn if v.scope_ref.endswith("f3")]
    assert len(f3) == 1 and f3[0].method == "computed_geo" and f3[0].confidence == 0.7
    assert any(r["action"] == "conflict" for r in trace.rows)


def test_rule_per_side_neighbour_points_inferred(reg, monkeypatch):
    f = [facade("f1", "street")]
    stub_tools(monkeypatch, {"f1": 0.3}, {"f1": 0.3}, f, map_flags={"f1": False})
    _, vals, _ = run(reg)
    v = next(v for v in vals if v.key == "quiet_night")
    assert v.confidence == 0.6 and v.status == "inferred"


def test_unknown_when_no_value_and_soundproofing_unknown(reg, monkeypatch):
    f = [facade("f1", "unknown")]
    stub_tools(monkeypatch, {"f1": None}, {"f1": 0.9}, f)
    _, vals, _ = run(reg)
    re_ = [v for v in vals if v.key == "room_exposure"]
    assert re_[0].status == "unknown" and re_[0].value is None
    sp = [v for v in vals if v.key == "soundproofing"]
    assert len(sp) == 1 and sp[0].status == "unknown"


def test_words_status_and_normalize(reg):
    assert validator.confidence_word(0.39) == "низкая"
    assert validator.confidence_word(0.7) == "средняя"
    assert validator.confidence_word(0.71) == "высокая"
    assert validator.status_for(0.5, None) == "inferred"
    assert validator.status_for(0.51, None) == "confirmed"
    assert validator.status_for(0.9, "inferred") == "inferred"
    green = reg.characteristics["green_nearby"]       # lower is better, good 200, bad 800
    assert validator.normalize(green, 200) == 1.0 and validator.normalize(green, 1000) == 0.0
    assert validator.valid_until("2026-10-26", 30) == "2026-11-25"


# ------------------------------------------------------------------ hotelier agent

ANSWER = ("Категорий две: «Комфорт» и «Комфорт плюс». «Комфорт» выходит на улицу, на Dircksenstraße. "
          "«Комфорт плюс» окнами во двор, там спокойно. Окна в «Комфорте» с шумоизоляцией, а в «Комфорт плюс» "
          "окна старые, без неё. Ночью с улицы слышны машины.")


def test_parse_rules():
    p = hotelier_agent.parse_rules(ANSWER)
    assert {k: v["exposure"] for k, v in p.categories.items()} == {"Комфорт": "street", "Комфорт плюс": "courtyard"}
    sp = {s["name"]: s["value"] for s in p.soundproofing}
    assert sp == {"Комфорт": True, "Комфорт плюс": False}
    assert any("машины" in q for q in p.noise_quotes)


def test_parse_rules_all_rooms_and_room_types():
    p = hotelier_agent.parse_rules("Всего шесть номеров, и все они выходят во двор. Шумоизоляции в окнах нет.")
    assert p.categories["все номера"]["exposure"] == "courtyard"
    assert p.soundproofing == [{"target": "all", "value": False, "quote": "Шумоизоляции в окнах нет."}]
    p = hotelier_agent.parse_rules("Номера: «Одноместный» и «Двухместный». Двухместные выходят на Torstraße, одноместные во двор.")
    assert {k: v["exposure"] for k, v in p.categories.items()} == {"Двухместный": "street", "Одноместный": "courtyard"}


def test_parse_llm_rejects_invented_quotes():
    reply = {"categories": [{"name": "Комфорт", "exposure": "street", "quote": "«Комфорт» выходит на улицу"},
                            {"name": "Люкс", "exposure": "courtyard", "quote": "Люкс с видом во двор"}],
             "soundproofing": [{"target": "all", "value": True, "quote": "везде тройные окна"}],
             "noise_quotes": ["Ночью с улицы слышны машины."]}
    p = hotelier_agent.parse_answer(ANSWER, MockLLM(reply))
    assert p.parser == "llm" and list(p.categories) == ["Комфорт"] and p.soundproofing == []
    # nothing valid -> rules
    assert hotelier_agent.parse_answer(ANSWER, MockLLM({"categories": []})).parser == "rules"


def _values_for_conflict(reg, monkeypatch):
    f = [facade("f1", "street", "Dircksenstraße"), facade("f2", "courtyard")]
    stub_tools(monkeypatch, {"f1": 0.2, "f2": 0.95}, {"f1": 0.25, "f2": 0.45}, f)
    return run(reg)


def test_hotelier_closes_unknown_and_keeps_conflict(reg, monkeypatch, tmp_path):
    ctx, vals, trace = _values_for_conflict(reg, monkeypatch)
    (tmp_path / f"{HID}.yaml").write_text(yaml.safe_dump(
        {"hotel_id": HID, "approved_by_pm": True, "demo_scenario": False, "written_on": TODAY, "answer_text": ANSWER},
        allow_unicode=True), encoding="utf-8")
    vals, qs = hotelier_agent.handle_hotel(HID, reg, vals, ctx.facades, trace, TODAY, None, tmp_path)
    assert {q["key"]: q["reason"] for q in qs} == {"quiet_night": "conflict", "room_exposure": "risk_check", "soundproofing": "unknown"}
    assert "Dircksenstraße" in next(q["question"] for q in qs if q["key"] == "quiet_night")
    assert all(q["answer_text"] for q in qs)
    # conflict (evidence_only): still conflict, both values, quote attached
    f2 = [v for v in vals if v.key == "quiet_night" and v.scope_ref.endswith("f2")]
    assert {v.status for v in f2} == {"conflict"} and len(f2) == 2
    assert all("машины" in v.evidence["hotelier"]["quote"] for v in f2)
    # unknown soundproofing closed by the answer (value role)
    sp = [v for v in vals if v.key == "soundproofing"]
    assert [v.is_current for v in sp if v.status == "unknown"] == [0]
    assert {v.scope_ref: v.value for v in sp if v.method == "hotelier"} == {
        "room_category:Комфорт": True, "room_category:Комфорт плюс": False}
    re_h = {v.scope_ref: v.value for v in vals if v.key == "room_exposure" and v.method == "hotelier"}
    assert re_h == {"room_category:Комфорт": "street", "room_category:Комфорт плюс": "courtyard"}


def test_no_question_without_reason(reg, monkeypatch):
    f = [facade("f1", "street", "Lottumstraße"), facade("f2", "courtyard")]
    stub_tools(monkeypatch, {"f1": 0.9, "f2": 0.95}, {"f1": 0.85, "f2": 0.9}, f)   # quiet street: < 55 dB
    ctx, vals, trace = run(reg)
    vals2, qs = hotelier_agent.handle_hotel(HID, reg, vals, ctx.facades, trace, TODAY)
    assert qs == [] and vals2 == vals


def test_noise_risk_not_asked_while_soundproofing_answer_valid(reg, monkeypatch):
    # loud street side, no conflict (map and OSM agree): would normally trigger risk_check (guide 7a step 3)
    f = [facade("f1", "street", "Torstraße")]
    stub_tools(monkeypatch, {"f1": 0.2}, {"f1": 0.22}, f)
    ctx, vals, trace = run(reg)
    answered = CharacteristicValue(hotel_id=HID, key="soundproofing", scope_ref=None, value=True,
                                   status="confirmed", method="hotelier", source={"id": "hotelier"},
                                   confidence=0.9, retrieved_at="2026-09-01", valid_until="2027-03-01")
    need_plain = hotelier_agent.assess(reg, vals, ctx.facades, TODAY)
    assert need_plain.reasons.get("quiet_night") == "risk_check"   # sanity: without the answer it would ask
    need = hotelier_agent.assess(reg, vals + [answered], ctx.facades, TODAY)
    assert "quiet_night" not in need.reasons and need.suppressed_risk
    vals2, qs = hotelier_agent.handle_hotel(HID, reg, vals + [answered], ctx.facades, trace, TODAY)
    assert qs == []   # no new question at all: room_exposure/soundproofing have no other reason to ask
    # once the answer expires, the risk question comes back (R-38: "пока ответ ... действителен")
    expired = CharacteristicValue(**{**answered.__dict__, "valid_until": "2026-01-01"})
    need_expired = hotelier_agent.assess(reg, vals + [expired], ctx.facades, TODAY)
    assert need_expired.reasons.get("quiet_night") == "risk_check" and not need_expired.suppressed_risk


def test_unapproved_profile_is_not_used(reg, monkeypatch, tmp_path):
    ctx, vals, trace = _values_for_conflict(reg, monkeypatch)
    (tmp_path / f"{HID}.yaml").write_text(yaml.safe_dump({"approved_by_pm": False, "answer_text": ANSWER}, allow_unicode=True),
                                          encoding="utf-8")
    vals2, qs = hotelier_agent.handle_hotel(HID, reg, vals, ctx.facades, trace, TODAY, None, tmp_path)
    assert qs and all(q["answer_text"] is None for q in qs)
    assert not any(v.method == "hotelier" for v in vals2)
