"""opening_hours_at: is a place open at a given weekday and time, by the OSM `opening_hours` tag.

Called inside osm_features_in_radius through `params.open_at` (R-35), not a tool of its own.
No new dependency (D-15): a small parser for the common subset - `24/7`, rules `<days> <times>` separated by
`;`, day lists and ranges (`Mo-Fr`, `Sa,Su`), several time ranges, ranges past midnight (`18:00-02:00`,
`18:00-26:00`), `off`/`closed`, rules joined by ", " before a day. Public-holiday rules (`PH ...`) are skipped
(an ordinary week is assumed). Open end (`18:00+`) has no closing time -> unknown.
Anything else (months, weeks, `sunrise`, `+`, comments, ...) -> None = unknown, never "closed".
"""
import re

DAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
_DAY = r"(?:Mo|Tu|We|Th|Fr|Sa|Su)"
_DAYSPEC = rf"{_DAY}(?:\s*-\s*{_DAY})?(?:\s*,\s*{_DAY}(?:\s*-\s*{_DAY})?)*"
_TIME = r"\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}"
_RULE = re.compile(rf"^(?:(?P<days>{_DAYSPEC})\s+)?(?P<times>off|closed|{_TIME}(?:\s*,\s*{_TIME})*)$")
_QUERY = re.compile(rf"^(?P<day>{_DAY})\s+(?P<h>\d{{1,2}}):(?P<m>\d{{2}})$")


def _days(spec: str | None) -> list[int]:
    if not spec:
        return list(range(7))
    out = []
    for part in spec.replace(" ", "").split(","):
        if "-" in part:
            a, b = (DAYS.index(x) for x in part.split("-"))
            out += [(a + i) % 7 for i in range((b - a) % 7 + 1)]
        else:
            out.append(DAYS.index(part))
    return out


def _minutes(t: str) -> int:
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def parse(oh: str) -> list[list[tuple[int, int]]] | None:
    """Intervals [start, end) in minutes per weekday (end may exceed 1440 = spills into the next day)."""
    oh = oh.strip()
    if oh == "24/7":
        return [[(0, 1440)] for _ in range(7)]
    week: list[list[tuple[int, int]]] = [[] for _ in range(7)]
    seen_any = False
    # "Su-Th 11:00-24:00, Fr,Sa 11:00-02:00": ", " before a day starts a new rule ("Fr,Sa" has no space)
    rules = [r for part in oh.split(";") for r in re.split(rf",\s+(?={_DAY})", part)]
    for raw in rules:
        rule = raw.strip()
        if not rule:
            continue
        rule = re.sub(r"^PH\s*,\s*", "", rule)  # "PH,Mo-Su 12:00-22:00": holidays share the rule
        if rule.startswith("PH"):
            continue
        rule = re.sub(r",\s*PH\b", "", rule)
        m = _RULE.match(rule)
        if not m:
            return None
        days = _days(m.group("days"))
        times = m.group("times")
        ivs: list[tuple[int, int]] = []
        if times not in ("off", "closed"):
            for tr in times.split(","):
                a, b = (_minutes(x.strip()) for x in tr.split("-"))
                if b <= a:
                    b += 1440
                ivs.append((a, b))
        for d in days:
            week[d] = list(ivs)
        seen_any = True
    return week if seen_any else None


def opening_hours_at(oh: str | None, at: str) -> bool | None:
    """`at` like "Fri 23:00" or "Fr 23:00". True/False, or None when the tag is missing or not parsed."""
    if not oh:
        return None
    q = _QUERY.match(at.replace("Fri", "Fr").replace("Sat", "Sa").replace("Sun", "Su").replace("Mon", "Mo")
                     .replace("Tue", "Tu").replace("Wed", "We").replace("Thu", "Th"))
    if not q:
        raise ValueError(f"open_at must look like 'Fri 23:00', got {at!r}")
    day, minute = DAYS.index(q.group("day")), int(q.group("h")) * 60 + int(q.group("m"))
    week = parse(oh)
    if week is None:
        return None
    if any(a <= minute < b for a, b in week[day]):
        return True
    return any(a <= minute + 1440 < b for a, b in week[(day - 1) % 7])
