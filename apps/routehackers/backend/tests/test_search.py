"""query_interpreter (guide section 9, R-43) and search/ranking/explain (CLAUDE.md sections 3 and 6)."""
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.agents import query_interpreter as qi  # noqa: E402
from backend.agents.validator import CharacteristicValue  # noqa: E402
from backend.core.loader import load_registry  # noqa: E402
from backend.search import explain, ranking  # noqa: E402

MONDAY = date(2026, 10, 26)
HID = "osm_way_1"


@pytest.fixture(scope="module")
def reg():
    return load_registry()


class MockLLM:
    def __init__(self, reply):
        self.reply = reply

    def chat_json(self, system, user):
        return self.reply


# ------------------------------------------------------------------ query_interpreter: rules


def test_budget_and_accommodation_type(reg):
    r = qi.interpret_rules("хочу хостел, не дороже 12 тыс", reg, MONDAY)
    by_key = {c.key: c for c in r.criteria}
    assert by_key["accommodation_type"].value == ["hostel"] and by_key["accommodation_type"].importance == "required"
    assert by_key["budget"].value == 12000 and by_key["budget"].importance == "required"


def test_negated_accommodation_type():
    reg = load_registry()
    r = qi.interpret_rules("не хостел, апартаменты", reg, MONDAY)
    acc = next(c for c in r.criteria if c.key == "accommodation_type")
    assert acc.value == ["apartment"]   # a positive mention wins over the negated one


def test_dates_weekend_and_next_week(reg):
    r = qi.interpret_rules("на выходные", reg, MONDAY)
    d = next(c for c in r.criteria if c.key == "dates")
    assert d.value == {"from": "2026-10-31", "nights": 1}   # Monday 26th -> Saturday 31st
    r2 = qi.interpret_rules("на следующей неделе", reg, MONDAY)
    d2 = next(c for c in r2.criteria if c.key == "dates")
    assert d2.value == {"from": "2026-11-02", "nights": 4}   # next Monday, Mon-Fri


def test_characteristic_synonyms_and_emphasis(reg):
    r = qi.interpret_rules("тихий номер, обязательно рядом с метро", reg, MONDAY)
    by_key = {c.key: c for c in r.criteria}
    assert by_key["quiet_night"].importance == "preferred"
    assert by_key["transit_frequency"].importance == "required"   # "обязательно" within the emphasis window


@pytest.mark.parametrize("text, key, expected", [
    ("командировка, нужен офис рядом и тишина", "business_nearby", "required"),
    ("командировка, нужен офис рядом и тишина", "quiet_night", "preferred"),   # "и" ends the clause
    ("обязательно хостел, тихий", "quiet_night", "preferred"),                # no spill to the next clause
    ("тишина - это главное", "quiet_night", "required"),                         # emphasis after the synonym
    ("необходимы тишина и парк", "quiet_night", "required"),
    ("тишина must", "quiet_night", "required"),
    ("тишина существенно", "quiet_night", "required"),
    ("насущный парк", "green_nearby", "required"),
    ("рестораны, нужны кафе", "food_nearby", "required"),                      # two synonyms, one is emphatic
    ("рестораны, кафе", "food_nearby", "required"),                            # named twice, no emphasis word
    ("рестораны", "food_nearby", "preferred"),
    ("шаурма", "food_nearby", "preferred"),                                      # two synonyms on one word = one mention
    ("тишина не обязательно", "quiet_night", "preferred"),                     # negated emphasis
    ("не нужно метро, просто тихо", "transit_frequency", "preferred"),
    ("достаточно тихий", "quiet_night", "preferred"),                          # "точно" inside a word
])
def test_emphasis_clause_level(reg, text, key, expected):
    by_key = {c.key: c for c in qi.interpret_rules(text, reg, MONDAY).criteria}
    assert by_key[key].importance == expected


def test_persona_inference(reg):
    assert qi.interpret_rules("с детьми, площадка рядом", reg, MONDAY).persona == "family"
    assert qi.interpret_rules("командировка, нужен чек", reg, MONDAY).persona == "business"
    assert qi.interpret_rules("бюджетный хостел для себя", reg, MONDAY).persona == "solo"


@pytest.mark.parametrize("text", [
    "мы с детьми на выходные", "едем с родителями", "с мамой", "с папой", "с сестрой", "с братом",
    "с бабушкой", "с племянницей", "с тётей", "с сыном", "с дочкой", "с дочерью",
])
def test_persona_family_by_relatives(reg, text):
    assert qi.interpret_rules(text + ", тихо", reg, MONDAY).persona == "family"


@pytest.mark.parametrize("text", ["мы вдвоём, тихо", "с папкой и с папками", "с женщинами", "с мамонтами"])
def test_persona_not_guessed_from_neutral_words(reg, text):
    # "мы" alone can be colleagues or friends: no persona, the UI asks "Что за поездка?"
    assert qi.interpret_rules(text, reg, MONDAY).persona is None


def test_persona_defaults_fill_missing_dates_and_guests(reg):
    r = qi.interpret_rules("тихий номер", reg, MONDAY)
    out = qi.apply_persona_defaults(r.criteria, reg.personas["family"].defaults, MONDAY)
    dates = next(c for c in out if c.key == "dates")
    guests = next(c for c in out if c.key == "guests")
    assert dates.importance == guests.importance == "default"
    assert guests.value == 3   # registry/personas/family.yaml


def test_no_llm_key_still_works(reg):
    """[org]: the system must work without an LLM key."""
    r = qi.interpret("тихо, с детьми", reg, llm=None, now=MONDAY)
    assert r.parser == "rules" and r.persona == "family"


# ------------------------------------------------------------------ query_interpreter: LLM mode


def test_llm_mode_only_accepts_registry_keys(reg):
    reply = {"characteristics": [{"key": "quiet_night", "importance": "required", "source_text": "тихо"},
                                 {"key": "made_up_key", "importance": "preferred", "source_text": "x"}],
            "persona": "solo", "accommodation_type": None}
    r = qi.interpret("тихо", reg, llm=MockLLM(reply), now=MONDAY)
    assert r.parser == "llm" and [c.key for c in r.criteria if c.importance != "default"] == ["quiet_night"]
    assert r.persona == "solo"


def test_llm_bad_reply_falls_back_to_rules(reg):
    r = qi.interpret("тихий номер", reg, llm=MockLLM(None), now=MONDAY)
    assert r.parser == "rules"


# ------------------------------------------------------------------ ranking: resolve + conflict (R-45)


def _v(key, scope_ref, value, status, confidence=None, method="computed_geo"):
    return CharacteristicValue(hotel_id=HID, key=key, scope_ref=scope_ref, value=value, status=status,
                              method=method, source={"id": "x", "name": "X"}, confidence=confidence,
                              retrieved_at="2026-10-26", valid_until="2027-01-01")


def test_conflict_takes_worst_value_and_lowest_confidence(reg):
    c = reg.characteristics["quiet_night"]   # score_0_1, higher_is_better
    rows = [_v("quiet_night", "f1", 0.9, "conflict", 0.85, "open_data"),
           _v("quiet_night", "f1", 0.3, "conflict", 0.5, "computed_geo")]
    resolved = ranking.resolve_characteristic(c, rows)
    assert len(resolved) == 1 and resolved[0].status == "conflict"
    assert resolved[0].normalized == 0.3 and resolved[0].confidence == 0.5   # worst value, lowest confidence - not averaged


def test_best_of_picks_best_room(reg):
    c = reg.characteristics["quiet_night"]
    rows = [_v("quiet_night", "f1", 0.2, "confirmed", 0.7), _v("quiet_night", "f2", 0.9, "confirmed", 0.85)]
    resolved = ranking.resolve_characteristic(c, rows)
    best = ranking.best_of(resolved)
    assert best.scope_ref == "f2"   # the quieter side wins ("the best matching room")


def test_unknown_contributes_nothing(reg):
    c = reg.characteristics["green_nearby"]
    resolved = ranking.resolve_characteristic(c, [_v("green_nearby", None, None, "unknown", None)])
    best = ranking.best_of(resolved)
    assert best.status == "unknown" and best.contribution == 0.0


# ------------------------------------------------------------------ ranking: stage A (R-28, R-44)


def _hotel(acc_type="hotel"):
    return {"name": "Test Hotel", "type": acc_type, "lat": 0, "lon": 0}


def test_required_unknown_or_conflict_does_not_exclude(reg):
    """CLAUDE.md section 3: unknown/conflict in a required characteristic -> "не подтверждено", not excluded."""
    crit = [qi.SearchCriterion("quiet_night", True, "required", "тихо")]
    resolved = {"quiet_night": ranking.Resolved("quiet_night", None, "unknown", None, None, [])}
    a = ranking.stage_a(_hotel(), resolved, crit, None, reg)
    assert a.passed and a.not_confirmed == ["quiet_night"]
    resolved["quiet_night"] = ranking.Resolved("quiet_night", None, "conflict", 0.2, 0.5, [])
    a2 = ranking.stage_a(_hotel(), resolved, crit, None, reg)
    assert a2.passed and a2.not_confirmed == ["quiet_night"]


def test_required_confirmed_mismatch_excludes(reg):
    crit = [qi.SearchCriterion("quiet_night", True, "required", "тихо")]
    resolved = {"quiet_night": ranking.Resolved("quiet_night", None, "confirmed", 0.1, 0.8, [])}
    a = ranking.stage_a(_hotel(), resolved, crit, None, reg)
    assert not a.passed and "подтверждённое несоответствие" in a.reason


def test_unknown_price_is_not_excluded_by_budget(reg):
    """R-44: a hotel without a price row is not dropped by the budget filter, only marked unknown."""
    crit = [qi.SearchCriterion("budget", 10000, "required", "до 10000")]
    a = ranking.stage_a(_hotel(), {}, crit, None, reg)
    assert a.passed and not a.price_known
    a2 = ranking.stage_a(_hotel(), {}, crit, {"price_from": 15000, "price_to": 18000}, reg)
    assert not a2.passed


def test_preferred_budget_keeps_hotel_below_those_within_budget(reg):
    """PM 27.10.2026: budget switched to "preferred" on the chip - over-budget hotels are not dropped,
    they go after every hotel within budget, whatever their score, with the price as a tradeoff."""
    hotels = {"cheap": _hotel(), "dear": _hotel()}
    rows = {"cheap": [_v("quiet_night", "f1", 0.2, "confirmed", 0.8, "open_data")],
            "dear": [_v("quiet_night", "f1", 0.95, "confirmed", 0.8, "open_data")]}
    prices = {"cheap": {"price_from": 9000, "price_to": 11700}, "dear": {"price_from": 15000, "price_to": 19500}}
    strict = ranking.search(reg, [qi.SearchCriterion("budget", 10000, "required", "до 10000")],
                            "solo", hotels, rows, prices)
    assert [r.hotel_id for r in strict.confirmed] == ["cheap"] and strict.excluded == 1
    soft = ranking.search(reg, [qi.SearchCriterion("budget", 10000, "preferred", "до 10000")],
                          "solo", hotels, rows, prices)
    assert [r.hotel_id for r in soft.confirmed] == ["cheap", "dear"] and soft.excluded == 0
    dear = soft.confirmed[1]
    assert dear.over_budget and dear.budget == 10000 and dear.price_from == 15000   # R-67: shown next to the price
    ex = explain.explain(reg, dear)
    assert all(t.key != "budget" for t in ex.tradeoffs)   # R-67: not a tradeoff line, slots stay with characteristics
    assert len(ex.tradeoffs) <= 2


@pytest.mark.parametrize("text", ["хочу, чтобы было тихо", "нешумная улица", "нешумно ночью",
                                  "спокойно спать", "спокойная улица"])
def test_quiet_synonyms(reg, text):
    assert "quiet_night" in {c.key for c in qi.interpret_rules(text, reg, MONDAY).criteria}


def test_accommodation_type_filter(reg):
    crit = [qi.SearchCriterion("accommodation_type", ["hostel"], "required", "хостел")]
    assert not ranking.stage_a(_hotel("hotel"), {}, crit, None, reg).passed
    assert ranking.stage_a(_hotel("hostel"), {}, crit, None, reg).passed
    crit_excl = [qi.SearchCriterion("accommodation_type", [{"exclude": ["hostel"]}], "required", "не хостел")]
    assert ranking.stage_a(_hotel("hotel"), {}, crit_excl, None, reg).passed


def test_scoring_null_characteristic_is_never_excluded(reg):
    """room_exposure: scoring is null (CLAUDE.md section 3 - it only feeds quiet_night), so a required
    mention of it must not hard-filter anything."""
    crit = [qi.SearchCriterion("room_exposure", True, "required", "во двор")]
    a = ranking.stage_a(_hotel(), {}, crit, None, reg)
    assert a.passed and a.not_confirmed == []


# ------------------------------------------------------------------ search end to end + explanation


def test_search_ranks_by_persona_and_explains(reg):
    hotels = {HID: _hotel("hotel")}
    rows = [_v("quiet_night", "f1", 0.9, "confirmed", 0.8, "open_data"),
           _v("transit_frequency", None, 60.0, "confirmed", 0.9, "open_data"),
           _v("food_nearby", None, 2.0, "inferred", 0.5, "computed_geo"),
           _v("green_nearby", None, None, "unknown")]
    result = ranking.search(reg, [], "solo", hotels, {HID: rows}, {})
    assert len(result.confirmed) == 1 and result.confirmed[0].hotel_id == HID
    ex = explain.explain(reg, result.confirmed[0])
    assert any(m.key == "quiet_night" for m in ex.matches)
    assert all(m.ref for m in ex.matches)
    ref = next(m.ref[0] for m in ex.matches if m.key == "quiet_night")
    assert ref["method"] == "open_data" and ref["confidence_word"] == "высокая" and "valid_until" in ref   # D-28   # CLAUDE.md section 9: Explanation points at a CharacteristicValue
    assert not any(m.key == "green_nearby" for m in ex.matches)   # unknown is not shown as a match


def test_coverage_n_of_m(reg):
    """D-27: M = characteristics the user named; unknown/conflict counted apart, not as a mismatch."""
    hotels = {HID: _hotel("hotel")}
    rows = [_v("quiet_night", "f1", 0.9, "confirmed", 0.8, "open_data"),
           _v("transit_frequency", None, 10.0, "confirmed", 0.9, "open_data"),   # below P10 -> not matched
           _v("green_nearby", None, None, "unknown")]
    crit = [qi.SearchCriterion("quiet_night", True, "preferred", "тихий"),
            qi.SearchCriterion("transit_frequency", True, "preferred", "метро"),
            qi.SearchCriterion("green_nearby", True, "preferred", "парк"),
            qi.SearchCriterion("room_exposure", True, "preferred", "во двор"),   # scoring null -> not counted
            qi.SearchCriterion("budget", 20000, "required", "до 20000")]
    rank = ranking.search(reg, crit, "solo", hotels, {HID: rows}, {}).confirmed[0]   # all preferred
    cov = explain.explain(reg, rank, crit).coverage
    assert cov == {"matched": 1, "unconfirmed": 1, "total": 3, "basis": "query"}
    rank2 = ranking.search(reg, [], "solo", hotels, {HID: rows}, {}).confirmed[0]
    cov2 = explain.explain(reg, rank2, []).coverage
    assert cov2["basis"] == "persona" and cov2["total"] == 5


def test_matches_follow_coverage_rule(reg):
    """R-51: matches = confirmed/inferred with normalised >= REQUIRED_PASS, over the coverage key set."""
    hotels = {HID: _hotel("hotel")}
    rows = [_v("quiet_night", "f1", 0.9, "conflict", 0.85, "open_data"),
           _v("quiet_night", "f1", 0.3, "conflict", 0.5, "computed_geo"),
           _v("transit_frequency", None, 10.0, "confirmed", 0.9, "open_data"),    # weak
           _v("food_nearby", None, 2.0, "confirmed", 0.9, "open_data"),           # weak
           _v("green_nearby", None, 900.0, "confirmed", 0.9, "open_data"),        # weak, third
           _v("kids_infra_nearby", None, 3.0, "confirmed", 0.9, "computed_geo")]
    crit = [qi.SearchCriterion("kids_infra_nearby", True, "preferred", "площадка")]   # named, solo weight 0
    rank = ranking.search(reg, crit, "solo", hotels, {HID: rows}, {}).confirmed[0]
    ex = explain.explain(reg, rank, crit)
    keys = {m.key for m in ex.matches}
    assert "kids_infra_nearby" in keys                      # named, weight 0, strong
    assert "quiet_night" not in keys                         # conflict is never a match
    assert not (keys & {"transit_frequency", "food_nearby", "green_nearby"})   # weak, even outside tradeoffs
    assert len(ex.tradeoffs) <= 2
    in_cov = set(explain.column_keys(reg, rank.weights, crit))
    assert len(keys & in_cov) == ex.coverage["matched"]


def test_load_questions_read_only():
    """D-29: the API reads a hotel's questions and (simulated) answers from demo.sqlite."""
    from backend.search import store
    conn = store.open_db()
    hid = conn.execute("SELECT hotel_id FROM hotelier_questions LIMIT 1").fetchone()[0]
    qs = store.load_questions(conn, hid)
    assert qs and all(q["question"] and q["simulated"] for q in qs)
    assert store.load_questions(conn, "no_such_hotel") == []


def test_correction_changes_only_the_named_criterion(reg):
    """PM 27.10.2026: "до 12000" after a full query replaces the budget; the rest stays, including the
    importance toggled by the user."""
    first = qi.interpret_rules("тихий номер возле метро, до 15000 руб, на выходные, обязательно хостел",
                               reg, MONDAY).criteria
    first = [qi.SearchCriterion(c.key, c.value, "required", c.source_text) if c.key == "quiet_night" else c
             for c in first]   # the user switched "тихий" to required on the chip
    res = qi.interpret_correction("а теперь до 12000", first, reg, now=MONDAY)
    by_key = {c.key: c for c in res.criteria}
    assert by_key["budget"].value == 12000 and by_key["budget"].importance == "required"
    assert [c.key for c in res.criteria] == [c.key for c in first]   # same order, nothing added or lost
    assert by_key["quiet_night"].importance == "required"            # untouched
    assert by_key["accommodation_type"].value == ["hostel"]


def test_correction_adds_new_and_ignores_empty(reg):
    first = qi.interpret_rules("тихий номер", reg, MONDAY).criteria
    added = qi.interpret_correction("и рядом парк", first, reg, now=MONDAY).criteria
    assert {c.key for c in added} == {"quiet_night", "green_nearby"}
    same = qi.interpret_correction("что-нибудь", first, reg, now=MONDAY).criteria
    assert same == first


def test_correction_does_not_let_defaults_override_explicit(reg):
    first = qi.interpret_rules("на двоих, на выходные", reg, MONDAY).criteria
    merged = qi.merge_criteria(first, [])
    withdef = qi.apply_persona_defaults(merged, {"dates": "nearest_work_week", "guests": 1}, MONDAY)
    by_key = {c.key: c for c in withdef}
    assert by_key["guests"].value == 2 and by_key["guests"].importance != "default"


@pytest.mark.parametrize("text, budget", [("а теперь до 12000", 12000), ("до 9 тысяч", 9000),
                                          ("в пределах 8000", 8000), ("до 500 метров от метро", None),
                                          ("до 10 минут пешком", None)])
def test_bare_budget_in_short_correction(reg, text, budget):
    by_key = {c.key: c for c in qi.interpret_rules(text, reg, MONDAY).criteria}
    assert (by_key["budget"].value if "budget" in by_key else None) == budget


def test_relaxations_count_per_hard_criterion(reg):
    """D-31: for each hard criterion - how many hotels if only it is relaxed."""
    hotels = {"a": _hotel("hostel"), "b": _hotel("hotel"), "c": _hotel("hotel")}
    rows = {"a": [_v("quiet_night", "f1", 0.9, "confirmed", 0.8, "open_data")],
            "b": [_v("quiet_night", "f1", 0.1, "confirmed", 0.8, "open_data")],
            "c": [_v("quiet_night", "f1", 0.9, "confirmed", 0.8, "open_data")]}
    prices = {"a": {"price_from": 4000}, "b": {"price_from": 9000}, "c": {"price_from": 15000}}
    crit = [qi.SearchCriterion("accommodation_type", ["hotel"], "required", "отель"),
            qi.SearchCriterion("budget", 10000, "required", "до 10000"),
            qi.SearchCriterion("quiet_night", True, "required", "тихий"),
            qi.SearchCriterion("transit_frequency", True, "preferred", "метро")]   # preferred: not listed
    rel = {r.key: r for r in ranking.relaxations(reg, crit, "solo", hotels, rows, prices)}
    assert set(rel) == {"accommodation_type", "budget", "quiet_night"}
    assert all(r.found_now == 0 for r in rel.values())        # b is loud, c is too dear
    assert rel["budget"].found_if_relaxed == 1 and rel["budget"].action == "make_preferred"   # c
    assert rel["quiet_night"].found_if_relaxed == 1           # b
    assert rel["accommodation_type"].found_if_relaxed == 1 and rel["accommodation_type"].action == "remove"   # a


def test_page_limit_offset(reg):
    """limit/offset: one ordered list (confirmed, then not confirmed), sliced; pages never overlap."""
    hotels = {f"h{i}": _hotel() for i in range(8)}
    rows = {f"h{i}": [_v("quiet_night", "f1", 0.1 * i, "confirmed", 0.8, "open_data")] for i in range(6)}
    rows.update({"h6": [_v("quiet_night", "f1", None, "unknown")], "h7": []})
    crit = [qi.SearchCriterion("quiet_night", True, "required", "тихий")]
    result = ranking.search(reg, crit, "solo", hotels, rows, {})
    full = [r.hotel_id for r in ranking.page(result)]
    first = [r.hotel_id for r in ranking.page(result, limit=5)]
    rest = [r.hotel_id for r in ranking.page(result, offset=5)]
    assert first + rest == full and len(first) == len(set(first) - set(rest)) == min(5, len(full))
    assert full[-2:] and all(not r.confirmed for r in ranking.page(result, offset=len(result.confirmed)))
    assert ranking.page(result, limit=5, offset=100) == []



def test_columns_line_up_across_hotels(reg):
    """R-57: desktop side-by-side view - same keys in the same order for every hotel, unknown included."""
    hotels = {"a": _hotel(), "b": _hotel()}
    rows = {"a": [_v("quiet_night", "f1", 0.9, "confirmed", 0.8, "open_data"),
                  _v("transit_frequency", None, 60.0, "confirmed", 0.9, "open_data")],
            "b": [_v("food_nearby", None, 12.0, "inferred", 0.5, "computed_geo")]}
    crit = [qi.SearchCriterion("green_nearby", True, "preferred", "парк")]
    result = ranking.search(reg, crit, "solo", hotels, rows, {})
    cols = {r.hotel_id: explain.explain(reg, r, crit).columns for r in result.confirmed + result.not_confirmed}
    keys = [[c["key"] for c in v] for v in cols.values()]
    assert keys[0] == keys[1] and keys[0][0] == "green_nearby"           # named first, then persona order
    assert set(keys[0]) == {"green_nearby", "quiet_night", "transit_frequency", "food_nearby", "soundproofing"}
    b = {c["key"]: c for c in cols["b"]}
    assert b["quiet_night"]["status"] == "unknown" and b["quiet_night"]["value_text"] == "неизвестно"
    assert b["food_nearby"]["status"] == "inferred" and b["food_nearby"]["ref"]


def test_resolve_persona_default_is_solo(reg):
    """D-32/R-58: UI choice wins, then the query, then "solo" - never an error."""
    assert qi.resolve_persona("family", "business") == ("family", "request")
    assert qi.resolve_persona(None, "business") == ("business", "query")
    inferred = qi.interpret_rules("тихий номер у метро", reg, MONDAY).persona
    assert inferred is None and qi.resolve_persona(None, inferred) == ("solo", "default")
    assert qi.DEFAULT_PERSONA in reg.personas


def test_report_from_real_trace(reg):
    """D-33/R-59: the "подробнее" report is built from the recorded trace, in Russian, with sources."""
    from backend.search import store, trace
    conn = store.open_db()
    hid = "osm_node_11690717085"   # Schoenhouse: map and OSM disagree on two sides
    rep = trace.report_for_hotel(reg, conn, hid, store.load_values(conn)[hid])
    by_key = {c["key"]: c for c in rep["characteristics"]}
    quiet = by_key["quiet_night"]
    assert any("шумовая карта Берлина — основное значение" in s for s in quiet["steps"])
    assert any("перекрёстная проверка" in s for s in quiet["steps"])
    assert any("разошлись 2" in s for s in quiet["steps"])
    assert {s["id"] for s in quiet["sources"]} >= {"berlin_noise_2022", "osm_geofabrik"}
    assert quiet["retrieved_at"] and quiet["valid_until"]
    assert rep["hotelier"]["questions"] and all(q["simulated"] for q in rep["hotelier"]["questions"])
    assert "сторон с расхождением источников: 2" in rep["summary"]
    assert all(isinstance(s, str) and not s.startswith("use:") for c in rep["characteristics"] for s in c["steps"])
    raw = trace.load_trace(conn, hid)
    assert raw and {"key", "step", "action", "decided"} <= set(raw[0])
    assert trace.load_trace(conn, "no_such_hotel") == []


# ------------------------------------------------------------------ LLM client: timeout and network failures

def test_llm_timeout_from_env(monkeypatch):
    from backend.agents import llm_client
    for k, v in (("LLM_API_KEY", "k"), ("LLM_BASE_URL", "http://x"), ("LLM_MODEL", "m")):
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("LLM_TIMEOUT_S", raising=False)
    assert llm_client.get_llm().timeout_s == 12
    monkeypatch.setenv("LLM_TIMEOUT_S", "5")
    assert llm_client.get_llm().timeout_s == 5


def test_llm_connection_reset_falls_back_to_rules(reg, monkeypatch):
    import urllib.request
    from backend.agents import llm_client

    def boom(*a, **k):
        raise ConnectionResetError("reset")

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    client = llm_client.LLMClient("http://x", "k", "m")
    assert client.chat_json("s", "u") is None
    r = qi.interpret("тихий номер", reg, llm=client, now=MONDAY)
    assert r.parser == "rules"
