"""Hotelier agent (guide sections 7a step 3 and 8, CLAUDE.md section 6).

When to ask (R-15): only with a reason - a street side at or above `risk_street_db` (quiet_night,
R-37), a conflict, an `unknown` building side or no value at all, or low confidence (<= 0.5) of a
characteristic that has the `hotelier` method. Then ONE combined question goes out: room categories by
side (room_exposure), window soundproofing (soundproofing), what is heard at night (quiet_night). Each
part is a row of hotelier_questions with its own reason; the hotelier answers once, in free text.

Answers come only from data/hotelier_profiles/<hotel_id>.yaml written by Analyst and PM (D-14) and approved
by PM (`approved_by_pm: true`); the LLM never writes them. Parsing: LLM -> JSON by registry fields, every
quote must be a verbatim part of the answer; without a key or on a bad reply - rules (keywords).

What the answer does depends on `hotelier_role` (R-29, R-36):
- value (room_exposure, soundproofing): the answer becomes the main value (method hotelier), the computed
  value stays as evidence; a closed `unknown` row is kept with is_current = 0;
- evidence_only (quiet_night): the quote is attached to the values as evidence; a conflict keeps its status
  and both values, nothing is averaged.
"""
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from ..core.loader import Registry
from . import validator
from .validator import CharacteristicValue

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
PROFILES_DIR = ROOT / "data" / "hotelier_profiles"
ASKED_KEYS = ("room_exposure", "soundproofing", "quiet_night")
EXPOSURES = ("street", "courtyard", "open_space")
EXPOSURE_RU = {"courtyard": "двор", "open_space": "открытая территория без улицы", "unknown": "не определена"}
COMPASS = ["северная", "северо-восточная", "восточная", "юго-восточная", "южная", "юго-западная", "западная", "северо-западная"]
RAIL = {"railway=tram": "трамвайные пути", "railway=light_rail": "пути S-Bahn", "railway=rail": "железная дорога",
        "building=viaduct": "виадук S-Bahn"}


# ------------------------------------------------------------------ when to ask


@dataclass
class Need:
    reasons: dict = field(default_factory=dict)   # key -> reason (unknown | conflict | low_confidence | risk_check)
    facts: dict = field(default_factory=dict)     # key -> list of facts (Russian), quoted in the question
    suppressed_risk: bool = False   # R-38/B-49: a loud street side did not trigger risk_check (soundproofing answer still valid)


def facade_db(values: list[CharacteristicValue]) -> dict:
    """{facade_id: {"map": dB, "osm": dB, "exposure": ...}} from quiet_night rows and their cross-checks."""
    out: dict = {}
    for v in values:
        if v.key != "quiet_night" or not v.scope_ref:
            continue
        objs = [(v.method, v.evidence.get("object"))] + [(x["method"], x.get("object")) for x in v.evidence.get("cross_check", [])]
        for m, o in objs:
            if not o:
                continue
            d = out.setdefault(v.scope_ref, {"exposure": o.get("exposure")})
            if m == "open_data" and o.get("db") is not None:
                d["map"] = o["db"]
            if m == "computed_geo" and o.get("db_estimate") is not None:
                d["osm"] = o["db_estimate"]
    return out


def side_name(f) -> str:
    az = f.azimuth_deg
    if f.exposure != "street":
        return f"{COMPASS[int(((az + 22.5) % 360) // 45)]} сторона ({EXPOSURE_RU.get(f.exposure, f.exposure)})"
    road = f.nearest_road if f.nearest_road and not str(f.nearest_road).startswith("osm_") else RAIL.get(f.nearest_road_class or "", "улица")
    return f"{COMPASS[int(((az + 22.5) % 360) // 45)]} сторона ({road})"


def _soundproofing_answered(values: list[CharacteristicValue], today: str | None) -> bool:
    """R-38/B-49: a current `hotelier` soundproofing answer that has not expired - while it holds, the
    noise risk question is not asked again."""
    return any(v.key == "soundproofing" and v.method == "hotelier" and v.status != "unknown" and v.is_current
              and (not today or not v.valid_until or v.valid_until >= today) for v in values)


def assess(reg: Registry, values: list[CharacteristicValue], facades: list | None, today: str | None = None) -> Need:
    need = Need()
    qn = reg.characteristics["quiet_night"]
    risk_db = qn.tools["open_data"].params["risk_street_db"]
    fmap = {f.facade_id: f for f in facades or []}
    dbs = facade_db(values)
    # quiet_night: conflict > risk_check > low_confidence
    conflicts = sorted({v.scope_ref for v in values if v.key == "quiet_night" and v.status == "conflict"}, key=str)
    loud = []
    for fid, d in dbs.items():
        f = fmap.get(fid)
        levels = [x for x in (d.get("map"), d.get("osm")) if x is not None]
        if f is not None and f.exposure == "street" and levels and max(levels) >= risk_db:
            loud.append((fid, d))
    sp_answered = _soundproofing_answered(values, today)
    ask_risk = bool(loud) and not conflicts and not sp_answered
    need.suppressed_risk = bool(loud) and not conflicts and sp_answered
    low = [v for v in values if v.key in ASKED_KEYS and v.status != "unknown" and v.method != "hotelier"
           and v.confidence is not None and v.confidence <= validator.STATUS_THRESHOLD]
    qfacts = []
    if loud and (ask_risk or conflicts):
        for fid, d in loud:
            qfacts.append(f"со стороны «{side_name(fmap[fid])}» ночью шумно: " + _levels(d))
    for fid in conflicts:
        d = dbs.get(fid, {})
        where = side_name(fmap[fid]) if fid in fmap else "здание целиком"
        qfacts.append(f"для стороны «{where}» источники расходятся: " + _levels(d))
    if conflicts:
        need.reasons["quiet_night"] = "conflict"
    elif ask_risk:
        need.reasons["quiet_night"] = "risk_check"
    elif any(v.key == "quiet_night" for v in low):
        need.reasons["quiet_night"] = "low_confidence"
        qfacts.append("шум у здания оценён только приблизительно (расчёт по OSM без контура здания)")
    if qfacts:
        need.facts["quiet_night"] = qfacts
    # room_exposure: an undecided side or no outline at all
    re_unknown = [v for v in values if v.key == "room_exposure" and v.status == "unknown"]
    if re_unknown:
        need.reasons["room_exposure"] = "unknown"
        need.facts["room_exposure"] = [
            (f"сторона «{side_name(fmap[v.scope_ref])}» по открытым данным не определена" if v.scope_ref in fmap
             else "контура здания в OpenStreetMap нет, стороны здания не определены") for v in re_unknown]
    if need.reasons:
        # the combined question (guide 7a step 3): ask the other parts too
        need.reasons.setdefault("room_exposure", "risk_check")
        sp = [v for v in values if v.key == "soundproofing"]
        if all(v.status == "unknown" for v in sp):
            need.reasons["soundproofing"] = "unknown"
    return need


def _levels(d: dict) -> str:
    parts = []
    if d.get("map") is not None:
        parts.append(f"шумовая карта Берлина 2022 — {d['map']:.0f} дБ(A) ночью")
    if d.get("osm") is not None:
        parts.append(f"оценка по OpenStreetMap — {d['osm']:.0f} дБ(A)")
    return "; ".join(parts) or "значения нет"


def question_text(reg: Registry, key: str, need: Need) -> str:
    """Names the open-data fact and asks about rooms, windows and dates, not "is it really noisy" (section 6)."""
    base = reg.characteristics[key].hotelier_question or ""
    facts = need.facts.get(key)
    if key == "quiet_night" and facts:
        return ("По открытым данным " + "; ".join(facts) + ". В каких номерах это слышно, на каких этажах и в какие часы? "
                + base)
    if facts:
        return "; ".join(f[0].upper() + f[1:] for f in facts) + ". " + base
    return base


# ------------------------------------------------------------------ profiles


def load_profile(hotel_id: str, directory: Path = PROFILES_DIR) -> dict | None:
    p = directory / f"{hotel_id}.yaml"
    if not p.exists():
        return None
    return yaml.safe_load(p.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ parsing (rules)


@dataclass
class Parsed:
    categories: dict = field(default_factory=dict)   # name -> {"exposure", "quote"}
    soundproofing: list = field(default_factory=list)  # {"target": "all"|"category"|"side", "name", "side", "value", "quote"}
    noise_quotes: list = field(default_factory=list)
    parser: str = "rules"


SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")
CLAUSE_SPLIT = re.compile(r",\s*|;\s*|\s+—\s+")
QUOTED = re.compile(r"«([^»]+)»")
MESTN = re.compile(r"\b(\w*местн\w*)(\s+дорм\w*)?", re.I)
SIDE_RX = {
    "courtyard": re.compile(r"двор|\bв сад\b", re.I),
    "open_space": re.compile(r"\bпарк(а|у|ом|е)?\b", re.I),
    "street": re.compile(r"улиц|\bалле|allee|straße|strasse|platz\b|damm\b|ufer\b|трамвайн\w*\s+пут|виадук", re.I),
}
ALL_ROOMS = re.compile(r"\bвсе\b|\bвсех\b", re.I)
SOUND_SENT = re.compile(r"шумоизоляц|стеклопакет|остеклен", re.I)
NEG = re.compile(r"\bнет\b|\bбез\b|обычн|\bстар(ые|ых|ое)\b", re.I)
POS = re.compile(r"\bесть\b|шумоизоляцией|стеклопакет|тройн|остеклен", re.I)
NOISE_SENT = re.compile(r"слышн|шум(?!оизол)|тих|спокойн|трамва|поезд|машин|музык", re.I)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _name_rx(name: str) -> re.Pattern:
    words = name.split()
    return re.compile(r"\s+".join(re.escape(w[:max(4, len(w) - 2)]) + r"\w*" for w in words), re.I)


def _mestn_name(word: str, dorm: str | None) -> str:
    w = word.lower()
    stem = w[:w.index("местн") + 5]
    return (stem + "ые" + (" дормы" if dorm else "")).capitalize()


def _mentions(clause: str, declared: list[str]) -> list[str]:
    """Category names mentioned in a clause: declared «names» (quoted, or unquoted with the same initial case)
    and room types "...местные" (одноместные, четырёхместные дормы)."""
    found, spans = [], []

    def free(a, b):
        return all(b <= x or a >= y for x, y in spans)

    for name in sorted(declared, key=len, reverse=True):
        for m in _name_rx(name).finditer(clause):
            quoted = m.start() > 0 and clause[m.start() - 1] == "«"
            same_case = clause[m.start()].isupper() == name[0].isupper()
            if (quoted or same_case) and free(m.start(), m.end()):
                spans.append((m.start(), m.end()))
                if name not in found:
                    found.append(name)
    for m in MESTN.finditer(clause):
        if not free(m.start(), m.end()):
            continue
        stem = m.group(1).lower()[:m.group(1).lower().index("местн") + 5]
        name = next((d for d in declared if d.lower().startswith(stem)), None) or _mestn_name(m.group(1), m.group(2))
        spans.append((m.start(), m.end()))
        if name not in found:
            found.append(name)
    return found


def _side(clause: str) -> str | None:
    for exp in ("courtyard", "open_space", "street"):
        if SIDE_RX[exp].search(clause):
            return exp
    return None


def parse_rules(answer: str) -> Parsed:
    text = _norm(answer)
    declared = []
    for n in QUOTED.findall(text):
        n = n.strip()
        # «Стандарт» ... в «Стандарте»: the first (usually nominative) form names the category
        if not any(_name_rx(d).fullmatch(n) or _name_rx(n).fullmatch(d) for d in declared):
            declared.append(n)
    out = Parsed()
    for sent in SENT_SPLIT.split(text):
        clauses = CLAUSE_SPLIT.split(sent)
        # room categories by side
        current: list[str] = []
        for cl in clauses:
            cats = _mentions(cl, declared)
            if cats:
                current = cats
            side = _side(cl)
            if side is None:
                continue
            targets = current or (["все номера"] if ALL_ROOMS.search(cl) else [])
            for name in targets:
                out.categories.setdefault(name, {"exposure": side, "quote": sent})
        # soundproofing
        if SOUND_SENT.search(sent):
            target = None
            for cl in clauses:
                cats = _mentions(cl, declared)
                side = _side(cl)
                if cats:
                    target = ("category", cats)
                elif side and (NEG.search(cl) or POS.search(cl)):
                    target = ("side", side)
                pol = False if NEG.search(cl) else (True if POS.search(cl) else None)
                if pol is None:
                    continue
                kind, what = target or ("all", None)
                if kind == "category":
                    for name in what:
                        _add_sp(out, {"target": "category", "name": name, "value": pol, "quote": sent})
                elif kind == "side":
                    _add_sp(out, {"target": "side", "side": what, "value": pol, "quote": sent})
                else:
                    _add_sp(out, {"target": "all", "value": pol, "quote": sent})
        if NOISE_SENT.search(sent):
            out.noise_quotes.append(sent)
    return out


def _add_sp(out: Parsed, item: dict) -> None:
    ident = (item["target"], item.get("name"), item.get("side"))
    if all((x["target"], x.get("name"), x.get("side")) != ident for x in out.soundproofing):
        out.soundproofing.append(item)


# ------------------------------------------------------------------ parsing (LLM, validated)


LLM_SYSTEM = (
    "Ты раскладываешь свободный ответ отельера по полям. Ничего не додумывай: только то, что прямо сказано. "
    "Каждое поле quote — дословный фрагмент ответа. Верни JSON: {\"categories\": [{\"name\": str, \"exposure\": "
    "\"street\"|\"courtyard\"|\"open_space\", \"quote\": str}], \"soundproofing\": [{\"target\": \"all\"|\"category\"|\"side\", "
    "\"name\": str|null, \"side\": \"street\"|\"courtyard\"|\"open_space\"|null, \"value\": true|false, \"quote\": str}], "
    "\"noise_quotes\": [str]}. Если номера не делятся на категории, а все выходят на одну сторону, name = \"все номера\".")


def parse_llm(answer: str, llm) -> Parsed | None:
    obj = llm.chat_json(LLM_SYSTEM, answer)
    if not obj:
        return None
    text = _norm(answer)

    def ok_quote(q):
        return isinstance(q, str) and q.strip() and _norm(q) in text

    out = Parsed(parser="llm")
    try:
        for c in obj.get("categories") or []:
            if ok_quote(c.get("quote")) and c.get("exposure") in EXPOSURES and isinstance(c.get("name"), str):
                out.categories.setdefault(c["name"].strip(), {"exposure": c["exposure"], "quote": _norm(c["quote"])})
        for s in obj.get("soundproofing") or []:
            if not (ok_quote(s.get("quote")) and isinstance(s.get("value"), bool) and s.get("target") in ("all", "category", "side")):
                continue
            if s["target"] == "category" and not isinstance(s.get("name"), str):
                continue
            if s["target"] == "side" and s.get("side") not in EXPOSURES:
                continue
            _add_sp(out, {k: s.get(k) for k in ("target", "name", "side", "value")} | {"quote": _norm(s["quote"])})
        out.noise_quotes = [_norm(q) for q in obj.get("noise_quotes") or [] if ok_quote(q)]
    except (AttributeError, TypeError):
        return None
    if not out.categories and not out.soundproofing and not out.noise_quotes:
        return None
    return out


def parse_answer(answer: str, llm=None) -> Parsed:
    if llm is not None:
        p = parse_llm(answer, llm)
        if p is not None:
            return p
    return parse_rules(answer)


# ------------------------------------------------------------------ applying the answer


def handle_hotel(hotel_id: str, reg: Registry, values: list[CharacteristicValue], facades: list | None,
                 trace, today: str, llm=None, profiles_dir: Path = PROFILES_DIR) -> tuple[list, list]:
    """-> (values with the hotelier's answer applied, question rows)."""
    t = trace.bind(hotel_id)
    need = assess(reg, values, facades, today)
    if need.suppressed_risk:
        t("hotelier", "assess", decided="noise risk not asked: soundproofing answer still valid (R-38, B-49)")
    if not need.reasons:
        t("hotelier", "assess", decided="no reason to ask (no noise risk, conflict, unknown side or low confidence) - R-15")
        return values, []
    questions = [{"hotel_id": hotel_id, "key": k, "reason": r, "question": question_text(reg, k, need),
                  "asked_at": today, "answer_text": None, "answered_at": None} for k, r in need.reasons.items()]
    t("hotelier", "ask", input={k: r for k, r in need.reasons.items()},
      output=[q["question"] for q in questions], decided="one combined question (guide 7a step 3)")
    prof = load_profile(hotel_id, profiles_dir)
    if prof is None:
        t("hotelier", "wait_answer", decided="no profile in data/hotelier_profiles: question stays open")
        return values, questions
    if not prof.get("approved_by_pm"):
        t("hotelier", "wait_answer", decided="profile not approved by PM (D-14): answer not used")
        return values, questions
    answer = _norm(prof.get("answer_text"))
    for q in questions:
        q["answer_text"], q["answered_at"] = answer, str(prof.get("written_on") or today)
    parsed = parse_answer(answer, llm)
    t("hotelier", "parse_answer", tool=parsed.parser, output={
        "categories": parsed.categories, "soundproofing": parsed.soundproofing, "noise_quotes": parsed.noise_quotes},
      decided=f"parsed by {parsed.parser}")
    meta = {"profile": f"data/hotelier_profiles/{hotel_id}.yaml", "demo_scenario": bool(prof.get("demo_scenario")),
            "simulated": True, "parser": parsed.parser}
    values = _apply_room_exposure(reg, hotel_id, values, parsed, meta, t, today)
    values = _apply_soundproofing(reg, hotel_id, values, parsed, facades, meta, t, today)
    values = _apply_quiet_night(hotel_id, values, parsed, meta, t)
    return values, questions


def _hotelier_value(reg, key, hotel_id, ref, value, quote, meta, today, extra=None):
    c = reg.characteristics[key]
    rule = validator.match_rule(c, "hotelier", 1.0, {})
    src = reg.sources.get("hotelier")
    return CharacteristicValue(
        hotel_id=hotel_id, key=key, scope_ref=ref, value=value,
        status=validator.status_for(rule.value, rule.status), method="hotelier",
        source={"id": "hotelier", "name": "Отельер (имитация)", "version": today,
                "url": None} if src else None,
        evidence={"quote": quote, **meta, **(extra or {})},
        confidence=rule.value, confidence_basis=rule.basis,
        retrieved_at=today, valid_until=validator.valid_until(today, c.ttl_days))


def _apply_room_exposure(reg, hotel_id, values, parsed, meta, t, today):
    if not parsed.categories:
        t("room_exposure", "hotelier_answer", decided="answer names no room categories by side: values unchanged")
        return values
    computed = {v.scope_ref: v.value for v in values if v.key == "room_exposure" and v.method == "computed_geo" and v.is_current}
    have = set(computed.values())
    new = []
    for name, d in parsed.categories.items():
        extra = {"computed_sides": sorted(have)}
        if computed and d["exposure"] not in have:
            # hotelier_role = value: the confirmed answer is the main value, the calculation stays as evidence
            extra["disagrees_with_computed"] = f"по расчёту у здания нет стороны {d['exposure']}"
            t("room_exposure", "conflict", decided=f"{name}: hotelier says {d['exposure']}, computed sides {sorted(have)} "
                                                   "-> hotelier_role=value: answer is the main value, calculation kept")
        new.append(_hotelier_value(reg, "room_exposure", hotel_id, f"room_category:{name}", d["exposure"], d["quote"],
                                   meta, today, extra))
    t("room_exposure", "hotelier_answer", output={n: d["exposure"] for n, d in parsed.categories.items()},
      decided=f"{len(new)} room categories written (method hotelier)")
    return values + new


def _apply_soundproofing(reg, hotel_id, values, parsed, facades, meta, t, today):
    if not parsed.soundproofing:
        t("soundproofing", "hotelier_answer", decided="answer says nothing about windows: stays unknown")
        return values
    cats = {v.scope_ref.split(":", 1)[1]: v.value for v in values
            if v.key == "room_exposure" and v.method == "hotelier" and v.scope_ref}
    new = []
    for s in parsed.soundproofing:
        if s["target"] == "all":
            refs = [None]
        elif s["target"] == "category":
            refs = [f"room_category:{s['name']}"]
        else:
            refs = [f"room_category:{n}" for n, e in cats.items() if e == s["side"]] or \
                   [f.facade_id for f in facades or [] if f.exposure == s["side"]] or [None]
        for ref in refs:
            if any(v.scope_ref == ref for v in new):
                continue
            new.append(_hotelier_value(reg, "soundproofing", hotel_id, ref, s["value"], s["quote"], meta, today,
                                       {"applies_to": s["target"] if s["target"] != "side" else f"side:{s['side']}"}))
    for v in values:
        if v.key == "soundproofing" and v.status == "unknown" and v.is_current:
            v.is_current = 0
            v.evidence["closed_by"] = "hotelier answer"
    t("soundproofing", "hotelier_answer", output={str(v.scope_ref): v.value for v in new},
      decided="unknown closed by the hotelier's answer (R-36); old unknown row kept with is_current = 0")
    return values + new


def _apply_quiet_night(hotel_id, values, parsed, meta, t):
    qn = [v for v in values if v.key == "quiet_night" and v.is_current and v.status != "unknown"]
    quote = " ".join(parsed.noise_quotes) or None
    for v in qn:
        v.evidence["hotelier"] = {"quote": quote, **meta, "role": "evidence_only"}
    n_conf = sum(1 for v in qn if v.status == "conflict")
    t("quiet_night", "hotelier_answer", output={"quote": quote},
      decided="hotelier_role=evidence_only: quote attached as evidence, values not replaced"
              + (f"; {n_conf} conflict rows keep status conflict and both values (R-36)" if n_conf else ""))
    return values
