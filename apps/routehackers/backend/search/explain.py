"""Explanation (CLAUDE.md section 6 `Explanation`, doplnitelnaya задача 1): why a hotel matches, and
where it falls short. Every line points at the `CharacteristicValue` row(s) it is built from - source,
date, confidence, status - so the UI shows where the system "knows" something from (guide section 9:
"`Explanation` ссылается на конкретный `CharacteristicValue`"). For a room/facade-scope characteristic
the line names the room or side the score came from and warns that another room may differ (CLAUDE.md
section 3 / section 7, UI developer "готово, когда").
"""
from dataclasses import dataclass, field

from ..agents.validator import confidence_word
from ..core.loader import Registry
from .ranking import REQUIRED_PASS, HotelRank, Resolved

COMPASS = ["северная", "северо-восточная", "восточная", "юго-восточная",
          "южная", "юго-западная", "западная", "северо-западная"]
EXPOSURE_RU = {"courtyard": "двор", "open_space": "открытая территория без улицы"}


@dataclass
class ExplanationLine:
    key: str
    status: str
    text: str
    ref: list[dict] = field(default_factory=list)   # [{hotel_id, key, scope_ref, source, retrieved_at}, ...]


@dataclass
class Explanation:
    matches: list[ExplanationLine]
    tradeoffs: list[ExplanationLine]
    not_matching: list[ExplanationLine]
    coverage: dict = field(default_factory=dict)   # "N из M" (D-27): {matched, unconfirmed, total, basis}
    columns: list[dict] = field(default_factory=list)   # same keys, same order for every hotel (R-57)


def _ref(hotel_id: str, r: Resolved) -> list[dict]:
    # D-28 (PM 27.10.2026): method, valid_until and the confidence word travel with the reference, so the UI
    # shows provenance without a second request; the number itself stays hidden (R-23)
    return [{"hotel_id": hotel_id, "key": r.key, "scope_ref": row.scope_ref, "source": (row.source or {}).get("id"),
             "retrieved_at": row.retrieved_at, "method": row.method, "valid_until": row.valid_until,
             "confidence_word": confidence_word(row.confidence), "confidence_basis": row.confidence_basis}
            for row in r.rows]


def _scope_label(r: Resolved) -> str | None:
    """Human text for a facade or room scope_ref, from the slimmed `evidence.object` the validator
    attaches (CLAUDE.md section 6: `evidence`); None for a hotel-level value."""
    if r.scope_ref is None:
        return None
    if r.scope_ref.startswith("room_category:"):
        return f"номер «{r.scope_ref.split(':', 1)[1]}»"
    obj = next((row.evidence.get("object") for row in r.rows if row.evidence.get("object")), None)
    if not obj:
        return "сторона здания"
    az = obj.get("azimuth_deg")
    compass = COMPASS[int(((az + 22.5) % 360) // 45)] if az is not None else None
    exposure = obj.get("exposure")
    if exposure == "street" and obj.get("nearest_road"):
        place = str(obj["nearest_road"])
    else:
        place = EXPOSURE_RU.get(exposure)
    label = f"{compass} сторона" if compass else "сторона здания"
    return f"{label} ({place})" if place else label


def _value_text(row, c) -> str:
    if row.status == "unknown":
        return "неизвестно"
    v = row.value
    if c.value_type == "bool":
        return "есть" if v else "нет"
    if c.value_type in ("number", "score_0_1"):
        return f"{v}{' ' + c.unit if c.unit else ''}"
    return str(v)


def _line(hotel_id: str, c, r: Resolved, suffix: str = "") -> ExplanationLine:
    row = r.rows[0]
    word = confidence_word(r.confidence)
    scope = _scope_label(r)
    if r.status == "conflict":
        vals = "; ".join(f"{g.method}: {_value_text(g, c)}" for g in r.rows)
        body = f"{c.title}: источники расходятся ({vals})"
    else:
        body = f"{c.title}: {_value_text(row, c)} (уверенность {word}, источник: {(row.source or {}).get('name') or '—'})"
    if scope:
        body += f"; по стороне «{scope}» — другие номера могут отличаться"
    return ExplanationLine(c.key, r.status, body + suffix, _ref(hotel_id, r))


def explain(reg: Registry, rank: HotelRank, criteria=None, max_tradeoffs: int = 2) -> Explanation:
    matches, tradeoffs = [], []
    # R-51: a line is a match only when it counts in `coverage` - same key set, confirmed/inferred, >= REQUIRED_PASS
    for key in column_keys(reg, rank.weights, criteria):
        r = rank.resolved.get(key)
        if r is None or r.status not in ("confirmed", "inferred"):
            continue
        if r.normalized is None or r.normalized < REQUIRED_PASS:
            continue
        matches.append(_line(rank.hotel_id, reg.characteristics[key], r))
    # R-67: "дороже бюджета" is not a tradeoff line - the card shows it next to the price
    # (`over_budget`, `budget`, `price_from` of the rank), both slots go to the characteristics
    weak = sorted(((k, r) for k, r in rank.resolved.items() if k in rank.weights and rank.weights[k] > 0
                  and r.status != "unknown" and (r.normalized or 0) < 0.5),
                 key=lambda kr: kr[1].contribution)[:max_tradeoffs - len(tradeoffs)]
    for key, r in weak:
        tradeoffs.append(_line(rank.hotel_id, reg.characteristics[key], r, suffix=" — слабая сторона"))
    not_matching = []
    for key in rank.not_confirmed_keys:
        c = reg.characteristics[key]
        r = rank.resolved.get(key)
        if r is None:
            not_matching.append(ExplanationLine(key, "unknown", f"{c.title}: неизвестно — действие «спросить отель»", []))
        else:
            not_matching.append(ExplanationLine(
                key, r.status, f"{c.title}: не подтверждено ({r.status}) — действие «спросить отель»",
                _ref(rank.hotel_id, r)))
    return Explanation(matches, tradeoffs, not_matching, coverage(reg, rank, criteria),
                       columns(reg, rank, criteria))


def coverage(reg: Registry, rank: HotelRank, criteria=None) -> dict:
    """D-27 (PM 27.10.2026): "подходит по N из M". M = the characteristics the user named (scored ones,
    `scoring` not null); if none were named - the persona's characteristics with weight > 0. A key matches
    when its value is confirmed/inferred with normalised score >= REQUIRED_PASS; unknown and conflict are
    counted apart as "не подтверждено" - missing data is not a mismatch (CLAUDE.md section 3)."""
    named = [c.key for c in (criteria or []) if c.key in reg.characteristics
             and reg.characteristics[c.key].scoring is not None]
    keys = list(dict.fromkeys(named)) or [k for k, w in rank.weights.items() if w > 0]
    matched = unconfirmed = 0
    for key in keys:
        r = rank.resolved.get(key)
        if r is None or r.status in ("unknown", "conflict"):
            unconfirmed += 1
        elif r.normalized is not None and r.normalized >= REQUIRED_PASS:
            matched += 1
    return {"matched": matched, "unconfirmed": unconfirmed, "total": len(keys),
            "basis": "query" if named else "persona"}



def column_keys(reg: Registry, weights: dict[str, float], criteria=None) -> list[str]:
    """Row order of the desktop side-by-side view (R-57): characteristics the user named (scored ones),
    then the persona's characteristics by weight. It depends only on the query and the persona, never on
    the hotel, so the rows of every column line up."""
    named = [c.key for c in (criteria or []) if c.key in reg.characteristics
             and reg.characteristics[c.key].scoring is not None]
    by_weight = [k for k, w in sorted(weights.items(), key=lambda kv: -kv[1]) if w > 0]
    return list(dict.fromkeys(named + by_weight))


def columns(reg: Registry, rank: HotelRank, criteria=None) -> list[dict]:
    """One cell per key of `column_keys`, unknown included ("○ неизвестно"), so hotels can be shown side
    by side - "Созвездие" and favourites on desktop (R-57). No "best in row" mark: that is the separate
    comparison screen (backlog B-52, Could)."""
    out = []
    for key in column_keys(reg, rank.weights, criteria):
        c = reg.characteristics[key]
        r = rank.resolved.get(key)
        if r is None or r.status == "unknown":
            out.append({"key": key, "title": c.title, "status": "unknown", "value_text": "неизвестно",
                        "confidence_word": None, "source": None, "scope": None, "ref": []})
            continue
        row = r.rows[0]
        if r.status == "conflict":
            value_text = "источники расходятся: " + "; ".join(f"{g.method}: {_value_text(g, c)}" for g in r.rows)
        else:
            value_text = _value_text(row, c)
        out.append({"key": key, "title": c.title, "status": r.status, "value_text": value_text,
                    "confidence_word": confidence_word(r.confidence),
                    "source": (row.source or {}).get("name"), "scope": _scope_label(r),
                    "ref": _ref(rank.hotel_id, r)})
    return out
