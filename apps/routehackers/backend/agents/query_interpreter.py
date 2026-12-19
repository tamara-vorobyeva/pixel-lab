"""query_interpreter (guide section 9, CLAUDE.md section 6 `SearchCriterion`): free text -> criteria.

With an LLM key the model chooses characteristic keys **only from the list handed to it** (this
characteristic's `query_synonyms` and title are the only context) and never invents a field or a value
for a characteristic - the LLM here classifies words, it does not estimate hotel properties. Without a
key (or on a bad reply) - rules: `query_synonyms` from the registry, not hard-coded words (R-43). Dates,
guests and budget are parsed by rules in both modes (no registry entry for them - they are not
characteristics): this replaces `frontend/src/services/parsing/ruleParser.ts` and `speechDictionary.ts`
from commit ac39138, dropping the parts that do not apply here (city choice - the zone is fixed to Berlin;
Wi-Fi/pets/docs - excluded as duplicates of Ostrovok filters, CLAUDE.md section 3).

Importance (`CLAUDE.md` section 6): `required` for the hard base filters (accommodation type, budget) and
for a characteristic named with an emphasis word ("обязательно", "точно", "строго", "без"); `preferred`
for a characteristic just named; `default` for a base criterion (dates/guests) filled from the persona's
`defaults` because the user did not say one (ported from `withDefaults` in the prototype).

**Must not repeat `ML.txt`'s mistake** (guide section 9): the importance of a *wish* is never conflated
with the *value* of a characteristic - `higher_is_better` from `scoring` decides whether low is good, this
module never flips a sign itself.
"""
import logging
import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from ..core.loader import Registry

log = logging.getLogger(__name__)

Importance = str  # required | preferred | default


@dataclass
class SearchCriterion:
    """CLAUDE.md section 6. `key` is a characteristic key from the registry, or a base key:
    accommodation_type | budget | dates | guests."""
    key: str
    value: Any
    importance: Importance
    source_text: str | None = None


@dataclass
class InterpretResult:
    criteria: list[SearchCriterion]
    persona: str | None
    parser: str   # llm | rules


# ------------------------------------------------------------------ speech normalisation (subset of
# ------------------------------------------------------------------ frontend/speechDictionary.ts: only
# ------------------------------------------------------------------ what budget/date parsing below needs)

NUM_WORDS: list[tuple[str, int]] = [
    (r"одн[а-я]*", 1), (r"дв(?:а|ух)", 2), (r"тр(?:и|ех)", 3), (r"четыр[а-я]*", 4), (r"пят(?:и|ь)", 5),
    (r"шест(?:и|ь)", 6), (r"сем(?:и|ь)", 7), (r"восьм(?:и|ь)", 8), (r"девят(?:и|ь)", 9), (r"десят(?:и|ь)", 10),
    (r"одиннадцат[а-я]*", 11), (r"двенадцат[а-я]*", 12), (r"пятнадцат[а-я]*", 15),
    (r"двадцат(?:и|ь)", 20), (r"тридцат[а-я]*", 30),
]
_WORD_RULES = [
    (re.compile(r"(?<![а-я])(?:тыщ[а-я]*|тыс\.?)(?![а-я])"), "тысяч"),
    (re.compile(r"(?<![а-я])косар[а-я]*(?![а-я])"), "1 тысяч"),
    (re.compile(r"(?<![а-я])(?:рубл[а-я]*|руб\.?)(?![а-я])"), "руб"),
    (re.compile(r"(?<![а-я])(?:выхи|выходны[а-я]*|уикенд[а-я]*)(?![а-я])"), "выходные"),
    (re.compile(r"(?<![а-я])на\s+след[а-я]*\s+недел[а-я]*(?![а-я])"), "на следующей неделе"),
]
_PREFIX_RX = re.compile(
    r"(?<![а-я])(?:не\s+дороже|не\s+больше|не\s+более|в\s+пределах|бюджет)(?![а-я])")


def normalize_speech(raw: str) -> str:
    t = (raw or "").lower().replace("ё", "е")
    for word, n in NUM_WORDS:
        t = re.sub(rf"(?<![а-я]){word}(?![а-я])\s+(?=тыс)", f"{n} ", t)
    for rx, to in _WORD_RULES:
        t = rx.sub(to, t)
    return _PREFIX_RX.sub("до", t)


# ------------------------------------------------------------------ base criteria: budget, dates, guests

_BUDGET_FULL = re.compile(r"до\s*(\d[\d\s]{2,})\s*(?:₽|р\b|руб)")
# bare "до 12000" - natural in a short correction ("а теперь до 12000"); 4+ digits and not a distance/time
_BUDGET_BARE = re.compile(r"до\s*(\d{4,6})(?!\d)(?!\s*(?:м\b|метр|км|мин|шаг|минут))")
_BUDGET_SHORT = re.compile(r"до\s*(\d{1,3})\s*(?:тыс|т\.р|к\b)")


def _parse_budget(t: str) -> int | None:
    m = _BUDGET_FULL.search(t)
    if m:
        return int(m.group(1).replace(" ", ""))
    m = _BUDGET_SHORT.search(t)
    if m:
        return int(m.group(1)) * 1000
    m = _BUDGET_BARE.search(t)
    if m:
        return int(m.group(1))
    return None


def _add_days(d: date, n: int) -> date:
    return d + timedelta(days=n)


def next_week_range(now: date) -> tuple[date, int]:
    """Monday-Friday of next week (4 nights). Port of `nextWeekRange` (frontend/src/services/dates.ts).
    isoweekday is Mon=1..Sun=7; JS getDay() is Sun=0..Sat=6 - `% 7` converts to the JS convention the
    original formula used."""
    js_day = now.isoweekday() % 7
    to_mon = (8 - js_day) % 7 or 7
    return _add_days(now, to_mon), 4


def weekend_range(now: date) -> tuple[date, int]:
    """Nearest Saturday-Sunday (1 night). Port of `weekendRange`."""
    js_day = now.isoweekday() % 7
    to_sat = (6 - js_day + 7) % 7
    return _add_days(now, to_sat), 1


_DATES_BY_DEFAULT = {"nearest_weekend": weekend_range, "nearest_work_week": next_week_range}


def _parse_dates(t: str, now: date) -> tuple[date, int, str] | None:
    if re.search(r"следующ[а-я]* недел", t):
        frm, nights = next_week_range(now)
        return frm, nights, "на следующей неделе"
    if re.search(r"выходн", t):
        frm, nights = weekend_range(now)
        return frm, nights, "на выходные"
    return None


_GUEST_RX = re.compile(r"вдвоем|для двух|двое|на двоих|на двух")
_GUEST_NUM_RX = re.compile(r"(\d{1,2})\s*(?:человек|чел\b|гост|персон|взросл)")
_GUEST_WORDS = {"троих": 3, "трех": 3, "четверых": 4, "четырех": 4, "пятерых": 5, "пяти": 5}
_GUEST_WORD_RX = re.compile(r"(?:на|для)\s+(троих|трех|четверых|четырех|пятерых|пяти)\b")


def _parse_guests(t: str) -> int | None:
    m = _GUEST_NUM_RX.search(t)
    if m:
        return int(m.group(1))
    m = _GUEST_WORD_RX.search(t)
    if m:
        return _GUEST_WORDS[m.group(1)]
    return 2 if _GUEST_RX.search(t) else None


# ------------------------------------------------------------------ accommodation type (R-43/9: hard filter
# ------------------------------------------------------------------ if the user names it; also "не хостел")

ACCOMMODATION_SYNONYMS = {
    "hostel": ("хостел",), "guest_house": ("гостевой дом", "гест хаус", "гестхаус"),
    "apartment": ("апартамент",), "motel": ("мотел",), "hotel": ("отель", "гостиниц"),
}
_NEGATION_WINDOW = 15


def _parse_accommodation_type(t: str) -> tuple[list[str], str] | None:
    included, excluded, texts = [], [], []
    for acc_type, syns in ACCOMMODATION_SYNONYMS.items():
        for syn in syns:
            m = re.search(re.escape(syn), t)
            if not m:
                continue
            before = t[max(0, m.start() - _NEGATION_WINDOW):m.start()]
            snippet_start = before.rfind(" ", 0, max(0, len(before) - 3)) + 1 if before.strip() else 0
            texts.append((before[snippet_start:] + t[m.start():m.end()]).strip())
            if re.search(r"\b(?:не|без|кроме)\s+\w*\s*$", before) or re.search(r"\b(?:не|без|кроме)\s*$", before):
                excluded.append(acc_type)
            else:
                included.append(acc_type)
            break
    if included:
        return sorted(set(included)), "; ".join(texts)
    if excluded:
        return [{"exclude": sorted(set(excluded))}], "; ".join(texts)
    return None


# ------------------------------------------------------------------ persona (ported from `inferPersona`)

_PERSONA_RX = {
    "business": re.compile(r"командировк|конференц|бухгалтер|чек|документ|коллег"),
    # "мы" alone is not here on purpose: it can be colleagues or friends - the UI asks "Что за поездка?" instead (PM 28.10.2026).
    # Relatives are matched as "с <родственник>" (any ending): "с мамой", "с сестрой", "с тётей" (ё is normalized to е).
    "family": re.compile(
        r"с детьм|ребен|семь|\bдет(?:и|ей|ям|ях)\b|малыш"
        r"|\bс (?:родител\w*|мам(?:ой|ами)|пап(?:ой|ами)|сестр(?:ой|ами)|брат(?:ом|ьями)|бабушк(?:ой|ами)|дедушк(?:ой|ами)"
        r"|тет(?:ей|ями)|дяд(?:ей|ями)|племянни(?:цей|ком|ками)|сын(?:ом|овьями)|доч(?:кой|ерью|ками|ерями)|внук(?:ом|ами|ами)|жен(?:ой|ою)|муж(?:ем))\b"
    ),
    "solo": re.compile(r"хостел|дешев|эконом|недорого|бюджетн|соло"),
}


def infer_persona(text: str, criteria: list[SearchCriterion]) -> str | None:
    t = (text or "").lower().replace("ё", "е")
    if _PERSONA_RX["business"].search(t):
        return "business"
    if any(c.key == "kids_infra_nearby" for c in criteria) or _PERSONA_RX["family"].search(t):
        return "family"
    if _PERSONA_RX["solo"].search(t):
        return "solo"
    return None


# ------------------------------------------------------------------ emphasis -> required vs preferred

# PM list (27.10.2026). The emphasis counts only inside the clause of the synonym (before or after it);
# "не обязательно", "не нужно" stay preferred. When unsure -> preferred: a wrong "required" cuts hotels
# off in stage A, a wrong "preferred" is one click on the chip in the UI.
_EMPHASIS_RX = re.compile(
    r"\b(?:обязательно|точно|строго|непременно|никак не|без вариантов|нужно|нужен|нужна|нужны|"
    r"необходимо|необходим|необходима|необходимы|требуется|главное|главный|важно|важен|существенно|существенен|неотложно|неотложный|насущно|насущный|маст|must)\b")
_CLAUSE_SPLIT_RX = re.compile(r"[,.;:!?]|\s(?:и|а|но|или)\s")


def _clause_at(t: str, pos: int) -> str:
    start, end = 0, len(t)
    for m in _CLAUSE_SPLIT_RX.finditer(t):
        if m.end() <= pos:
            start = m.end()
        elif m.start() >= pos:
            end = m.start()
            break
    return t[start:end]


def _importance_near(t: str, start: int) -> str:
    clause = _clause_at(t, start)
    for m in _EMPHASIS_RX.finditer(clause):
        if not clause[max(0, m.start() - 3):m.start()] == "не ":
            return "required"
    return "preferred"


# ------------------------------------------------------------------ rule-based fallback

def interpret_rules(text: str, reg: Registry, now: date | None = None) -> InterpretResult:
    now = now or date.today()
    t = normalize_speech(text)
    out: list[SearchCriterion] = []

    acc = _parse_accommodation_type(t)
    if acc is not None:
        out.append(SearchCriterion("accommodation_type", acc[0], "required", acc[1]))

    budget = _parse_budget(t)
    if budget is not None:
        out.append(SearchCriterion("budget", budget, "required", t))

    dates = _parse_dates(t, now)
    if dates is not None:
        frm, nights, hint = dates
        out.append(SearchCriterion("dates", {"from": frm.isoformat(), "nights": nights}, "preferred", hint))

    guests = _parse_guests(t)
    if guests is not None:
        out.append(SearchCriterion("guests", guests, "preferred", t))

    for key, c in reg.characteristics.items():
        found, importance, mentions = None, "preferred", set()
        for syn in c.query_synonyms:
            # "!бар" - whole word only: short words would otherwise match inside others ("барьер").
            word = syn.startswith("!")
            pattern = re.escape(syn.lstrip("!").lower().replace("ё", "е"))
            for m in re.finditer((r"\b" + pattern + r"\b") if word else pattern, t):
                found = found or syn
                mentions.add(m.start())  # one place in the text counts once ("шаурм" and "шаурма" are one mention)
                # The same wish may be named twice ("рестораны ... нужны кафе", different synonyms of one criterion count too): any emphatic mention makes it required.
                if _importance_near(t, m.start()) == "required":
                    importance = "required"
        # Named twice or more ("рестораны, кафе") - the user keeps coming back to it: required even without an emphasis word.
        if len(mentions) >= 2:
            importance = "required"
        if found:
            out.append(SearchCriterion(key, True, importance, found))
    return InterpretResult(out, infer_persona(text, out), "rules")


# ------------------------------------------------------------------ LLM mode (tool-calling style: the model
# ------------------------------------------------------------------ only picks keys from the list handed to it)

_LLM_SYSTEM = (
    "Ты разбираешь запрос пользователя на критерии поиска отеля. Тебе дан список характеристик "
    "(key, title, синонимы). Выбери только те, что явно упомянуты в запросе. Для каждой верни key из "
    "списка (ничего, кроме этих key, и никаких значений характеристик - ты не оцениваешь отель), "
    "importance: \"required\" если сказано явно и строго (\"обязательно\", \"точно\", \"без вариантов\", "
    "\"нужно\", \"необходимо\", \"требуется\", \"главное\", \"главный\", \"важно\", \"важен\", \"существенно\", \"неотложно\", \"насущно\", \"must\"), а не \"не обязательно\"/\"не нужно\"; "
    "при сомнении \"preferred\"; source_text - фрагмент запроса. Также определи persona: "
    "\"business\"|\"family\"|\"solo\"|null и accommodation_type, если назван тип жилья "
    "(\"hostel\"|\"guest_house\"|\"apartment\"|\"motel\"|\"hotel\", список, или null). "
    "Верни JSON: {\"characteristics\": [{\"key\": str, \"importance\": str, \"source_text\": str}], "
    "\"persona\": str|null, \"accommodation_type\": [str]|null}."
)


def interpret_llm(text: str, reg: Registry, llm, now: date | None = None) -> InterpretResult | None:
    allowed = {k: {"title": c.title, "query_synonyms": [x.lstrip("!") for x in c.query_synonyms]} for k, c in reg.characteristics.items()}
    ans = llm.chat_json(_LLM_SYSTEM, f"Характеристики: {allowed}\n\nЗапрос: {text}")
    if not isinstance(ans, dict):
        return None
    out: list[SearchCriterion] = []
    for item in ans.get("characteristics") or []:
        if not isinstance(item, dict):
            continue
        key = item.get("key")
        if key not in reg.characteristics or key in {c.key for c in out}:
            continue  # the LLM may only use keys from the list it was given (guide section 9)
        importance = item.get("importance") if item.get("importance") in ("required", "preferred") else "preferred"
        out.append(SearchCriterion(key, True, importance, item.get("source_text")))
    acc = ans.get("accommodation_type")
    if isinstance(acc, list) and acc and all(a in ACCOMMODATION_SYNONYMS for a in acc):
        out.append(SearchCriterion("accommodation_type", sorted(set(acc)), "required", text))
    # budget, dates, guests have no free-form value space worth trusting an LLM with here - rules do it (R-43)
    rule_based = interpret_rules(text, reg, now)
    out += [c for c in rule_based.criteria if c.key in ("budget", "dates", "guests")]
    persona = ans.get("persona") if ans.get("persona") in ("business", "family", "solo") else None
    return InterpretResult(out, persona or infer_persona(text, out), "llm")


def interpret(text: str, reg: Registry, llm=None, now: date | None = None) -> InterpretResult:
    """[org, обяз. 5]: must work without an LLM key. A bad/empty LLM reply falls back to rules."""
    if llm is not None:
        res = interpret_llm(text, reg, llm, now)
        if res is not None and (res.criteria or res.persona):
            return res
        log.info("LLM reply unusable, falling back to rules")
    return interpret_rules(text, reg, now)


# ------------------------------------------------------------------ defaults (ported from `withDefaults`):
# ------------------------------------------------------------------ persona.defaults from the registry, not
# ------------------------------------------------------------------ hard-coded in this module

def apply_persona_defaults(criteria: list[SearchCriterion], persona_defaults: dict, now: date | None = None) -> list[SearchCriterion]:
    now = now or date.today()
    out = list(criteria)
    if not any(c.key == "dates" for c in out):
        fn = _DATES_BY_DEFAULT.get(persona_defaults.get("dates"))
        if fn is not None:
            frm, nights = fn(now)
            out.append(SearchCriterion("dates", {"from": frm.isoformat(), "nights": nights}, "default",
                                       f"умолчание персоны: {persona_defaults['dates']}"))
    if not any(c.key == "guests" for c in out) and "guests" in persona_defaults:
        out.append(SearchCriterion("guests", persona_defaults["guests"], "default", "умолчание персоны"))
    return out



# ------------------------------------------------------------------ correction mode ("поправка", guide 9a 3.1)

def merge_criteria(previous: list[SearchCriterion], new: list[SearchCriterion]) -> list[SearchCriterion]:
    """A new phrase changes only the criteria it names (PM 27.10.2026: one criterion can be changed
    without starting a new search). Same `key` -> the new criterion replaces the old one in place; a new
    key is appended; everything else stays as it was, including the importance the user set on a chip.
    Persona defaults are applied after the merge, so an earlier explicit criterion is never replaced by a
    default."""
    new_by_key = {c.key: c for c in new}
    out = [new_by_key.pop(c.key, c) for c in previous]
    out.extend(new_by_key.values())
    return out


def interpret_correction(text: str, previous: list[SearchCriterion], reg: Registry, llm=None,
                         now: date | None = None) -> InterpretResult:
    """Correction of an earlier query: parse the new phrase as usual, then `merge_criteria`. `persona` is
    the one named in the new phrase, or None (the caller keeps the current persona)."""
    res = interpret(text, reg, llm, now)
    return InterpretResult(merge_criteria(previous, res.criteria), res.persona, res.parser)


# ------------------------------------------------------------------ persona when nothing in the query names it (D-32)

DEFAULT_PERSONA = "solo"   # PM 27.10.2026 (R-58): the main demo scenario (R-12); the UI starts on it too


def resolve_persona(requested: str | None, inferred: str | None) -> tuple[str, str]:
    """(persona, where it came from). The persona the UI sends wins (the switch in the header, manual or
    current); then the one inferred from the query; then DEFAULT_PERSONA, so a short query like "тихий
    номер у метро" still gets ranked instead of failing. Source: "request" | "query" | "default"."""
    if requested:
        return requested, "request"
    if inferred:
        return inferred, "query"
    return DEFAULT_PERSONA, "default"
