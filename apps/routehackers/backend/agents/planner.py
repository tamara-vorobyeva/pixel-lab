"""Planner (guide section 6): for each hotel x characteristic decide which sources and tools to use.

1. Characteristics run in `depends_on` order (room_exposure before quiet_night: it fills ctx.facades).
2. Sources of the characteristic are filtered by their SourceDefinition: `cost` must be `free`, `coverage`
   must include the hotel's region. A method whose source is dropped is skipped.
3. Methods run in the registry order. Every automatic method (computed_geo, open_data, text_extracted) is
   called: the first one with a value is the main value, the next ones are a cross-check for the validator
   (that is how a conflict between the noise map and OSM is found). `hotelier` is not a tool: it is left
   to hotelier_agent, which asks only when there is a reason (R-15).
4. Every decision goes to agent_trace.
With an LLM key the LLM may reorder or drop methods, but only methods of this characteristic from the
registry; anything else is ignored and the registry order is used. Without a key: registry order [org].
"""
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone

from ..core.loader import Registry
from ..core.loader import source_for_method as _source_for_method
from ..core.schemas import CharacteristicDefinition
from ..tools import TOOLS, HotelContext, ToolEnv
from . import validator

log = logging.getLogger(__name__)
AUTOMATIC = ("computed_geo", "open_data", "text_extracted")


@dataclass
class Trace:
    """Rows of the agent_trace table. step counts per (hotel, characteristic)."""
    rows: list = field(default_factory=list)
    _steps: dict = field(default_factory=dict)

    def add(self, hotel_id: str, key: str, action: str, tool: str | None = None, input=None, output=None,
            decided: str | None = None) -> None:
        n = self._steps[(hotel_id, key)] = self._steps.get((hotel_id, key), 0) + 1
        self.rows.append({"hotel_id": hotel_id, "key": key, "step": n, "action": action, "tool": tool,
                          "input": _js(input), "output": _js(output), "decided": decided,
                          "ts": datetime.now(timezone.utc).isoformat(timespec="seconds")})

    def bind(self, hotel_id: str):
        return lambda key, action, **kw: self.add(hotel_id, key, action, **kw)


def _js(x):
    return None if x is None else json.dumps(x, ensure_ascii=False, default=str)


def dependency_order(reg: Registry, keys: list[str] | None = None) -> list[str]:
    """Topological order by depends_on (stable: registry order otherwise)."""
    keys = keys or list(reg.characteristics)
    done, order = set(), []

    def visit(k, path):
        if k in done:
            return
        if k in path:
            raise ValueError(f"depends_on cycle: {' -> '.join(path + [k])}")
        for d in reg.characteristics[k].depends_on:
            visit(d, path + [k])
        done.add(k)
        order.append(k)

    for k in keys:
        visit(k, [])
    return order


def source_for_method(c: CharacteristicDefinition, method: str, reg: Registry) -> str | None:
    """Rule in core.loader.source_for_method; the loader already rejected ambiguous matches at startup."""
    return _source_for_method(c, method, reg.sources)


def usable_source(reg: Registry, source_id: str | None, region: set[str]) -> tuple[bool, str]:
    if source_id is None:
        return False, "no source in the registry for this method"
    s = reg.sources[source_id]
    if s.cost != "free":
        return False, f"source {source_id}: cost {s.cost}"
    if not ({"world"} | region) & set(s.coverage):
        return False, f"source {source_id}: coverage {s.coverage} does not include {sorted(region)}"
    return True, f"source {source_id}: free, coverage {s.coverage}"


def plan(c: CharacteristicDefinition, reg: Registry, region: set[str], trace, llm=None) -> list[tuple[str, str]]:
    """[(method, source_id)] to run, in order."""
    steps = []
    for m in c.methods:
        sid = source_for_method(c, m, reg)
        ok, why = usable_source(reg, sid, region)
        trace(c.key, "select_source", tool=c.tools[m].tool if m in c.tools else None,
              input={"method": m, "source": sid}, decided=("use: " if ok else "skip: ") + why)
        if ok:
            steps.append((m, sid))
    if llm is not None and len([s for s in steps if s[0] != "hotelier"]) > 1:
        steps = _llm_order(c, steps, trace, llm)
    return steps


def _llm_order(c, steps, trace, llm):
    allowed = {m: s for m, s in steps}
    desc = [{"method": m, "tool": c.tools[m].tool if m in c.tools else None, "source": s} for m, s in steps]
    ans = llm.chat_json(
        "You plan data collection for a hotel characteristic. Choose the order of methods from the given list "
        "only. You never produce values. Reply JSON: {\"order\": [method, ...], \"reason\": \"...\"}.",
        json.dumps({"characteristic": c.key, "description": c.description, "methods": desc}, ensure_ascii=False))
    order = (ans or {}).get("order")
    if not isinstance(order, list) or not order or any(m not in allowed for m in order) or len(set(order)) != len(order):
        trace(c.key, "plan_llm", output=ans, decided="LLM answer rejected (unknown or repeated methods) -> registry order")
        return steps
    # hotelier is not the LLM's call: it stays last and is decided by hotelier_agent
    new = [(m, allowed[m]) for m in order if m != "hotelier"] + [s for s in steps if s[0] == "hotelier"]
    trace(c.key, "plan_llm", output=ans, decided=f"LLM order {[m for m, _ in new]}")
    return new


def collect_hotel(ctx: HotelContext, reg: Registry, env: ToolEnv, region: set[str], trace: Trace,
                  today: str, llm=None, keys: list[str] | None = None) -> list[validator.CharacteristicValue]:
    t = trace.bind(ctx.hotel_id)
    values = []
    for key in dependency_order(reg, keys):
        c = reg.characteristics[key]
        if c.depends_on:
            t(key, "depends_on", input=c.depends_on, decided=f"after {', '.join(c.depends_on)}")
        results = {}
        for m, sid in plan(c, reg, region, t, llm):
            if m == "hotelier":
                t(key, "defer", decided="hotelier: hotelier_agent asks only on unknown / conflict / noise risk")
                continue
            if m not in AUTOMATIC:
                continue
            spec = c.tools[m]
            r = TOOLS[spec.tool](ctx, spec.params, env)
            out = {"value": _short(r.value), "completeness": r.completeness, "source_version": r.source_version}
            if r.value is None:
                out["reason"] = r.evidence.get("reason")
                t(key, "call_tool", tool=spec.tool, input={"method": m, "params": spec.params}, output=out,
                  decided="no data -> next method")
                continue
            if r.completeness < c.confidence_rules.min_completeness:
                t(key, "call_tool", tool=spec.tool, input={"method": m, "params": spec.params}, output=out,
                  decided=f"completeness {r.completeness} < min_completeness "
                          f"{c.confidence_rules.min_completeness} -> next method")
                continue
            first = not results
            results[m] = (r, spec.tool, spec.params, sid)
            t(key, "call_tool", tool=spec.tool, input={"method": m, "params": spec.params}, output=out,
              decided="main value" if first else "cross-check of the main value")
        scope_refs = [f.facade_id for f in ctx.facades] if (c.scope == "facade" and ctx.facades) else []
        vals = validator.build_values(c, ctx.hotel_id, results, reg.sources, scope_refs, today, t)
        st = {}
        for v in vals:
            st[v.status] = st.get(v.status, 0) + 1
        t(key, "result", output=st, decided=_summary(st))
        values += vals
    return values


def _summary(st: dict) -> str:
    return ", ".join(f"{k}: {n}" for k, n in sorted(st.items()))


def _short(v):
    if isinstance(v, dict) and len(v) > 12:
        return {"objects": len(v)}
    return v
