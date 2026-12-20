"""Search ranking (CLAUDE.md section 3, guide section 9): stage A (hard filters) -> stage B (persona
weights). No characteristic key is known to this module except through `scoring`/`weights` from the
registry (R-20): a new characteristic needs no code change here.

Stage A: zone is fixed (one region, no filter needed), type of accommodation and a *required* budget are hard
filters; a *required* characteristic only excludes a hotel on a **confirmed mismatch** - `unknown` or
`conflict` never excludes (R-28), the hotel goes to the "not confirmed" bucket with action "ask the
hotel".

Stage B: `score = sum(weight * normalized_value * confidence)` over the persona's weighted
characteristics (guide section 14, ported from `ML.txt` with its two fixes: `unknown` contributes 0,
budget/type are not part of the sum). A `conflict` contributes its **worst** normalised value and
**lowest** confidence, never an average (R-45). A room/facade-scope characteristic contributes its
**best** scope_ref ("the best matching room") - the explanation module names which one.
"""
from dataclasses import dataclass, field

from ..agents.validator import CharacteristicValue, normalize
from ..core.loader import Registry
from ..core.schemas import CharacteristicDefinition
from ..agents.query_interpreter import SearchCriterion

REQUIRED_PASS = 0.5   # hypothesis, same family as validator.STATUS_THRESHOLD (CLAUDE.md section 6, R-23)


@dataclass
class Resolved:
    """The value used for one characteristic of one hotel, after the conflict rule (R-45) and the
    "best room" rule (CLAUDE.md section 3) have been applied."""
    key: str
    scope_ref: str | None
    status: str                      # confirmed | inferred | unknown | conflict
    normalized: float | None
    confidence: float | None
    rows: list[CharacteristicValue] = field(default_factory=list)   # 1, or 2 for a conflict

    @property
    def contribution(self) -> float:
        if self.normalized is None or self.confidence is None:
            return 0.0
        return self.normalized * self.confidence


def resolve_characteristic(c: CharacteristicDefinition, rows: list[CharacteristicValue]) -> list[Resolved]:
    """One CharacteristicValue list (one hotel, one key) -> one Resolved per scope_ref."""
    by_ref: dict[str | None, list[CharacteristicValue]] = {}
    for r in rows:
        by_ref.setdefault(r.scope_ref, []).append(r)
    out = []
    for ref, group in by_ref.items():
        if all(g.status == "unknown" for g in group):
            out.append(Resolved(c.key, ref, "unknown", None, None, group))
            continue
        conflict = [g for g in group if g.status == "conflict"]
        if conflict:
            # R-45: worst normalised value and lowest confidence, not averaged - may come from different rows
            norm = min((normalize(c, g.value) for g in conflict), default=None)
            conf = min((g.confidence for g in conflict if g.confidence is not None), default=None)
            out.append(Resolved(c.key, ref, "conflict", norm, conf, conflict))
            continue
        g = next(g for g in group if g.status != "unknown")
        out.append(Resolved(c.key, ref, g.status, normalize(c, g.value), g.confidence, [g]))
    return out


def best_of(resolved: list[Resolved]) -> Resolved | None:
    """"Best matching room/side" (CLAUDE.md section 3): max contribution; if every scope_ref is
    `unknown`, returns one `unknown` row so the characteristic still shows up as missing."""
    if not resolved:
        return None
    with_value = [r for r in resolved if r.normalized is not None]
    if not with_value:
        return resolved[0]
    return max(with_value, key=lambda r: r.contribution)


def resolve_hotel(reg: Registry, rows: list[CharacteristicValue]) -> dict[str, Resolved]:
    """{characteristic key: best Resolved} for one hotel, over every key that has any row."""
    by_key: dict[str, list[CharacteristicValue]] = {}
    for r in rows:
        by_key.setdefault(r.key, []).append(r)
    out = {}
    for key, krows in by_key.items():
        c = reg.characteristics.get(key)
        if c is None:
            continue
        best = best_of(resolve_characteristic(c, krows))
        if best is not None:
            out[key] = best
    return out


# ------------------------------------------------------------------ stage A


def _accommodation_ok(acc_type: str | None, value) -> bool:
    """`value` is either a list of allowed types, or `[{"exclude": [...]}]` for a negated mention
    ("не хостел") - `query_interpreter._parse_accommodation_type` always wraps it in a list."""
    if isinstance(value, list) and value and isinstance(value[0], dict) and "exclude" in value[0]:
        return acc_type not in value[0]["exclude"]
    return acc_type in value


@dataclass
class StageAResult:
    passed: bool
    reason: str | None = None            # why excluded, when passed is False
    not_confirmed: list[str] = field(default_factory=list)   # required keys that are unknown/conflict (R-28)
    price_known: bool = True
    over_budget: bool = False            # budget switched to "preferred" on the chip and price_from > budget


def stage_a(hotel: dict, resolved: dict[str, Resolved], criteria: list[SearchCriterion],
           price: dict | None, reg: Registry) -> StageAResult:
    for crit in criteria:
        if crit.key == "accommodation_type":
            if not _accommodation_ok(hotel.get("type"), crit.value):
                return StageAResult(False, f"тип размещения {hotel.get('type')!r} не подходит")
    budget_crit = next((c for c in criteria if c.key == "budget"), None)
    price_known = price is not None and price.get("price_from") is not None
    over_budget = budget_crit is not None and price_known and price["price_from"] > budget_crit.value
    if over_budget and budget_crit.importance == "required":
        return StageAResult(False, f"цена от {price['price_from']} выше бюджета {budget_crit.value}")
    # budget "preferred" (PM 27.10.2026, the user's explicit consent on the chip): not excluded, ranked
    # below every hotel within budget and explained as a tradeoff
    not_confirmed = []
    for crit in criteria:
        if crit.importance != "required" or crit.key not in reg.characteristics:
            continue
        c = reg.characteristics[crit.key]
        if c.scoring is None:
            continue   # e.g. room_exposure: not scored on its own (CLAUDE.md section 3), only feeds quiet_night
        r = resolved.get(crit.key)
        if r is None or r.status == "unknown":
            not_confirmed.append(crit.key)
            continue
        if r.status == "conflict":
            not_confirmed.append(crit.key)
            continue
        ok = (r.normalized is not None and r.normalized >= REQUIRED_PASS)
        if not ok and r.status == "confirmed":
            # R-28: "подтверждённое несоответствие" = a *confirmed* mismatch - the only thing that excludes
            return StageAResult(False, f"{c.title}: подтверждённое несоответствие (балл {r.normalized})")
        if not ok:
            # status == inferred and below REQUIRED_PASS: not "confirmed", so it does not exclude either -
            # same bucket as unknown/conflict, with the same "ask the hotel" action
            not_confirmed.append(crit.key)
    return StageAResult(True, None, not_confirmed, price_known, over_budget)


# ------------------------------------------------------------------ stage B


@dataclass
class HotelRank:
    hotel_id: str
    name: str
    accommodation_type: str | None
    score: float
    confirmed: bool                       # False -> "не подтверждено" bucket (R-28)
    not_confirmed_keys: list[str]
    price_from: int | None
    price_to: int | None
    price_known: bool
    resolved: dict[str, Resolved]
    weights: dict[str, float]
    over_budget: bool = False
    budget: int | None = None


def stage_b(hotel_id: str, hotel: dict, resolved: dict[str, Resolved], persona_weights: dict[str, float],
           stage_a_result: StageAResult, price: dict | None, budget: int | None = None) -> HotelRank:
    score = sum(w * resolved[k].contribution for k, w in persona_weights.items() if k in resolved)
    return HotelRank(
        hotel_id=hotel_id, name=hotel.get("name") or hotel_id, accommodation_type=hotel.get("type"),
        score=round(score, 4), confirmed=not stage_a_result.not_confirmed,
        not_confirmed_keys=stage_a_result.not_confirmed,
        price_from=(price or {}).get("price_from"), price_to=(price or {}).get("price_to"),
        price_known=stage_a_result.price_known, resolved=resolved, weights=persona_weights,
        over_budget=stage_a_result.over_budget, budget=budget)


@dataclass
class SearchResult:
    confirmed: list[HotelRank]
    not_confirmed: list[HotelRank]
    excluded: int   # hotels dropped by stage A (zone/type/budget/confirmed mismatch), for the UI counters (9a)


def search(reg: Registry, criteria: list[SearchCriterion], persona_key: str,
          hotels: dict[str, dict], values_by_hotel: dict[str, list[CharacteristicValue]],
          prices: dict[str, dict]) -> SearchResult:
    persona = reg.personas[persona_key]
    confirmed, not_confirmed, excluded = [], [], 0
    budget = next((c.value for c in criteria if c.key == "budget"), None)
    for hotel_id, hotel in hotels.items():
        rows = values_by_hotel.get(hotel_id, [])
        resolved = resolve_hotel(reg, rows)
        price = prices.get(hotel_id)
        a = stage_a(hotel, resolved, criteria, price, reg)
        if not a.passed:
            excluded += 1
            continue
        rank = stage_b(hotel_id, hotel, resolved, persona.weights, a, price, budget)
        (confirmed if rank.confirmed else not_confirmed).append(rank)
    order = lambda r: (r.over_budget, -r.score, r.price_from if r.price_known else float("inf"))  # noqa: E731
    confirmed.sort(key=order)
    not_confirmed.sort(key=order)
    return SearchResult(confirmed, not_confirmed, excluded)


# ------------------------------------------------------------------ "сколько найдётся при ослаблении" (D-31)

@dataclass
class Relaxation:
    key: str
    found_now: int          # hotels shown now (confirmed + not confirmed)
    found_if_relaxed: int   # hotels shown if only this criterion is relaxed
    action: str             # "make_preferred" (chip toggle) | "remove" (accommodation_type is always hard)


def relaxations(reg: Registry, criteria: list[SearchCriterion], persona_key: str,
                hotels: dict[str, dict], values_by_hotel: dict[str, list[CharacteristicValue]],
                prices: dict[str, dict]) -> list[Relaxation]:
    """D-31 (PM 27.10.2026): for every hard criterion, how many hotels the search would show if the user
    relaxed only that one - the hint next to the chip toggle ("без этого условия найдётся 12"). A
    required characteristic or budget becomes preferred (the same one-click toggle, R-50); the
    accommodation type has no "preferred" and is removed. One extra `search()` per hard criterion - cheap
    for one zone (56 hotels). Criteria that cannot exclude anything (scoring null) are skipped."""
    base = search(reg, criteria, persona_key, hotels, values_by_hotel, prices)
    found_now = len(base.confirmed) + len(base.not_confirmed)
    out = []
    for i, crit in enumerate(criteria):
        if crit.key == "accommodation_type":
            relaxed, action = criteria[:i] + criteria[i + 1:], "remove"
        elif crit.importance == "required" and (crit.key == "budget" or (
                crit.key in reg.characteristics and reg.characteristics[crit.key].scoring is not None)):
            relaxed = criteria[:i] + [SearchCriterion(crit.key, crit.value, "preferred", crit.source_text)] + criteria[i + 1:]
            action = "make_preferred"
        else:
            continue
        r = search(reg, relaxed, persona_key, hotels, values_by_hotel, prices)
        out.append(Relaxation(crit.key, found_now, len(r.confirmed) + len(r.not_confirmed), action))
    return out


def page(result: SearchResult, limit: int | None = None, offset: int = 0) -> list[HotelRank]:
    """`limit`/`offset` for the API (PM 27.10.2026): one ordered list - every "подтверждено" hotel, then
    every "не подтверждено" (R-28) - cut into a page. "Созвездие" is limit=5, offset=0; "другие отели"
    is offset=5 with no limit. The order never changes between pages: the same criteria give the same
    list, so a page is just a slice of it. Each item keeps `confirmed` to tell the two groups apart."""
    ordered = result.confirmed + result.not_confirmed
    offset = max(0, offset)
    return ordered[offset:] if limit is None else ordered[offset:offset + max(0, limit)]
