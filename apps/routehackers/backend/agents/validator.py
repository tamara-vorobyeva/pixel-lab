"""Validator (guide section 7, CLAUDE.md section 6): tool results -> CharacteristicValue rows.

- confidence: the first matching rule of `confidence_rules.<method>` (R-23); below `min_completeness` or no
  matching rule -> the method failed for this object;
- status: confirmed if confidence > STATUS_THRESHOLD and the rule does not force `inferred`; unknown = no value;
- conflict: values of different methods for the same scope_ref, normalised by `scoring`, differ by more than
  `conflict_tolerance` (bool/enum: differ) -> both rows get status `conflict`, both are kept, nothing is averaged;
- valid_until = retrieved_at + ttl_days.
"""
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from typing import Any

from ..core.schemas import CharacteristicDefinition
from ..tools import ToolResult

STATUS_THRESHOLD = 0.5                    # R-23, hypothesis
WORD_LOW, WORD_HIGH = 0.4, 0.7            # R-23, hypothesis: < 0.4 low, 0.4..0.7 medium, > 0.7 high
MISSING = (None, "unknown")               # facade_exposure labels a side it cannot decide "unknown": no value


@dataclass
class CharacteristicValue:
    hotel_id: str
    key: str
    scope_ref: str | None
    value: Any
    status: str
    method: str | None
    source: dict | None
    evidence: dict = field(default_factory=dict)
    confidence: float | None = None
    confidence_basis: str | None = None
    retrieved_at: str | None = None
    valid_until: str | None = None
    is_current: int = 1

    def as_row(self) -> dict:
        return asdict(self)


def confidence_word(conf: float | None) -> str | None:
    """Word for the UI; the API computes it, the number is not shown to the user."""
    if conf is None:
        return None
    return "низкая" if conf < WORD_LOW else ("средняя" if conf <= WORD_HIGH else "высокая")


def valid_until(retrieved_at: str, ttl_days: int) -> str:
    return (date.fromisoformat(retrieved_at) + timedelta(days=ttl_days)).isoformat()


def match_rule(c: CharacteristicDefinition, method: str, completeness: float, evidence: dict,
               scope_evidence: dict | None = None):
    """First rule of the method whose `when` holds -> ConfidenceRule, else None. A flag is looked up in the
    evidence of the object (side of the building) first, then in the tool's evidence."""
    if completeness < c.confidence_rules.min_completeness:
        return None
    for rule in c.confidence_rules.by_method.get(method, []):
        w = rule.when
        if w.completeness_gte is not None and completeness < w.completeness_gte:
            continue
        if w.evidence_flag is not None:
            flag = (scope_evidence or {}).get(w.evidence_flag, evidence.get(w.evidence_flag))
            if flag is not True:
                continue
        return rule
    return None


def status_for(confidence: float, forced: str | None) -> str:
    if forced == "inferred" or confidence <= STATUS_THRESHOLD:
        return "inferred"
    return "confirmed"


def normalize(c: CharacteristicDefinition, value) -> float | None:
    """0-1 score by `scoring` (R-20); None when the characteristic is not scored."""
    s = c.scoring
    if s is None or value in MISSING:
        return None
    vt = c.value_type
    if vt == "bool":
        return float(bool(value) == s.higher_is_better)
    if vt == "score_0_1":
        return float(value) if s.higher_is_better else 1 - float(value)
    if vt == "number":
        return min(1.0, max(0.0, (float(value) - s.bad) / (s.good - s.bad)))
    if vt == "enum":
        return s.enum_scores.get(str(value))
    return None


def compatible(c: CharacteristicDefinition, a, b) -> tuple[bool, float | None]:
    """(compatible, |difference| of normalised values or None)."""
    if c.value_type in ("bool", "enum"):
        return a == b, None
    if c.value_type == "text":
        return True, None
    na, nb = normalize(c, a), normalize(c, b)
    if na is None or nb is None:
        return True, None
    d = round(abs(na - nb), 3)
    return d <= c.conflict_tolerance, d


def split_by_scope(c: CharacteristicDefinition, r: ToolResult, hotel_id: str) -> dict:
    """ToolResult -> {scope_ref: (value, scope_evidence)}. Building-side tools return {facade_id: value};
    without an outline they return {hotel_id: value} with evidence.scope = "hotel" -> scope_ref None."""
    if r.value is None:
        return {}
    if c.scope == "facade" and isinstance(r.value, dict):
        per = r.evidence.get("facades")
        if isinstance(per, list):                 # facade_exposure: list of facade dicts
            per = {f["facade_id"]: f for f in per}
        per = per or {}
        if r.evidence.get("scope") == "hotel" or set(r.value) == {hotel_id}:
            return {None: (next(iter(r.value.values())), r.evidence.get("hotel"))}
        return {fid: (v, _slim(per.get(fid))) for fid, v in r.value.items()}
    return {None: (r.value, None)}


def _slim(d: dict | None) -> dict | None:
    if d is None:
        return None
    return {k: v for k, v in d.items() if k not in ("geom_wkt_utm",)}


def tool_evidence(r: ToolResult, tool_name: str, params: dict, scope_evidence: dict | None) -> dict:
    """Evidence of one row: tool, params, the object's own evidence, and the tool's summary without the
    per-side lists of other sides."""
    summary = {k: v for k, v in r.evidence.items() if k not in ("facades", "params", "hotel")}
    ev = {"tool": tool_name, "params": params, "completeness": r.completeness, "tool_summary": summary}
    if scope_evidence is not None:
        ev["object"] = scope_evidence
    return ev


def build_values(c: CharacteristicDefinition, hotel_id: str, results: dict, sources: dict, scope_refs: list,
                 today: str, trace) -> list[CharacteristicValue]:
    """results: {method: (ToolResult, tool_name, params, source_id)} in planner order. sources: {id: SourceDefinition}.
    scope_refs: objects that must get a row even without a value (all sides of the building), may be empty."""
    split = {m: split_by_scope(c, r, hotel_id) for m, (r, *_rest) in results.items()}
    refs = list(scope_refs)
    for per in split.values():
        refs += [s for s in per if s not in refs]
    if not refs:
        refs = [None]
    out: list[CharacteristicValue] = []
    for ref in refs:
        cands, failed = [], []
        for m, (r, tool_name, params, src_id) in results.items():
            got = split[m].get(ref)
            if got is None or got[0] in MISSING:
                failed.append({"method": m, "reason": "no value for this object"})
                continue
            value, sev = got
            rule = match_rule(c, m, r.completeness, r.evidence, sev)
            if rule is None:
                failed.append({"method": m, "reason": "below min_completeness or no confidence rule matched"})
                trace(c.key, "validate", decided=f"{m} for {ref or 'hotel'}: no confidence rule -> method failed")
                continue
            sd = sources.get(src_id)
            cands.append(CharacteristicValue(
                hotel_id=hotel_id, key=c.key, scope_ref=ref, value=value,
                status=status_for(rule.value, rule.status), method=m,
                source={"id": src_id, "name": sd.name if sd else src_id, "version": r.source_version,
                        "url": sd.provider_url if sd else None},
                evidence=tool_evidence(r, tool_name, params, sev),
                confidence=rule.value, confidence_basis=rule.basis,
                retrieved_at=today, valid_until=valid_until(today, c.ttl_days)))
        if not cands:
            out.append(unknown_value(c, hotel_id, ref, today, failed))
            continue
        primary, others = cands[0], cands[1:]
        clash = []
        for o in others:
            ok, d = compatible(c, primary.value, o.value)
            if ok:
                primary.evidence.setdefault("cross_check", []).append(
                    {"method": o.method, "source": o.source["id"], "value": o.value, "confidence": o.confidence,
                     "difference": d, "object": o.evidence.get("object")})
                trace(c.key, "validate", decided=f"{ref or 'hotel'}: {primary.method} and {o.method} agree "
                                                 f"(difference {d}, tolerance {c.conflict_tolerance})")
            else:
                clash.append((o, d))
        if clash:
            group = [primary] + [o for o, _ in clash]
            for v in group:
                v.status = "conflict"
                v.evidence["conflict"] = {
                    "tolerance": c.conflict_tolerance,
                    "values": [{"method": g.method, "source": g.source["id"], "value": g.value,
                                "normalized": normalize(c, g.value)} for g in group],
                    "difference": clash[0][1], "rule": "not averaged; both values kept (CLAUDE.md section 6)"}
            trace(c.key, "conflict", decided=f"{ref or 'hotel'}: " + "; ".join(
                f"{primary.method}={primary.value} vs {o.method}={o.value}, difference {d} > {c.conflict_tolerance}"
                for o, d in clash) + " -> status conflict, both kept, hotelier question")
            out += group
        else:
            out.append(primary)
    return out


def unknown_value(c: CharacteristicDefinition, hotel_id: str, ref: str | None, today: str,
                  failed: list | None = None) -> CharacteristicValue:
    return CharacteristicValue(hotel_id=hotel_id, key=c.key, scope_ref=ref, value=None, status="unknown",
                               method=None, source=None, evidence={"failed_methods": failed or []},
                               retrieved_at=today, valid_until=None)
