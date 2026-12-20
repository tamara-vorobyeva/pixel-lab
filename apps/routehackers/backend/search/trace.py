"""How the data of one hotel was collected (D-33, R-59): the agent's trace turned into a short report for
the "подробнее" link at the end of the criteria list, plus the raw trace for the demo/jury.

The report is built only from structured fields of `agent_trace` (action, tool, input, output), the
registry (titles, source names) and the stored `CharacteristicValue` rows - never from the English
`decided` strings and never by an LLM, so every sentence can be traced to a recorded step. A step the
module does not know how to word is skipped, not guessed."""
import json
import sqlite3
from collections import Counter

from ..agents.validator import CharacteristicValue
from ..core.loader import Registry
from .store import load_questions

METHOD_RU = {"open_data": "открытые данные", "computed_geo": "расчёт по геоданным",
             "hotelier": "ответ отельера", "text_extracted": "разбор текста"}
TOOL_RU = {"noise_map_at_facade": "шумовая карта Берлина", "facade_noise": "оценка шума по OpenStreetMap",
           "facade_exposure": "определение сторон здания (улица или двор)",
           "osm_features_in_radius": "поиск объектов вокруг отеля в OpenStreetMap",
           "gtfs_stop_frequency": "частота рейсов по расписанию VBB"}
REASON_RU = {"unknown": "значения нет", "conflict": "источники разошлись", "low_confidence": "низкая уверенность",
             "risk_check": "по данным рядом шумно"}


def _loads(s):
    try:
        return json.loads(s) if s else None
    except (TypeError, ValueError):
        return None


def load_trace(conn: sqlite3.Connection, hotel_id: str) -> list[dict]:
    """Raw trace of one hotel, read only, in recorded order: the proof that the agent chose its sources
    itself. `decided` is the agent's own (English) note and is passed through as written."""
    rows = conn.execute(
        "SELECT key, step, action, tool, input, output, decided, ts FROM agent_trace "
        "WHERE hotel_id = ? ORDER BY id", (hotel_id,)).fetchall()
    return [{"key": r[0], "step": r[1], "action": r[2], "tool": r[3], "input": _loads(r[4]),
             "output": _loads(r[5]), "decided": r[6], "ts": r[7]} for r in rows]


def _steps_for(reg: Registry, key: str, steps: list[dict]) -> list[str]:
    """Russian sentences for one characteristic, from the recorded steps."""
    out: list[str] = []
    agree = Counter()
    for s in steps:
        a, tool, inp, outp = s["action"], s["tool"], s["input"] or {}, s["output"]
        if a == "depends_on" and isinstance(inp, list):
            titles = [reg.characteristics[k].title for k in inp if k in reg.characteristics]
            if titles:
                out.append("Сначала посчитали: " + ", ".join(titles) + ".")
        elif a == "select_source" and "source" in inp:
            src = reg.sources.get(inp["source"])
            name = src.name if src else inp["source"]
            out.append(f"Выбрали источник «{name}» ({METHOD_RU.get(inp.get('method'), inp.get('method'))}).")
        elif a == "call_tool" and tool:
            role = "перекрёстная проверка" if "cross-check" in (s["decided"] or "") else "основное значение"
            out.append(f"Запросили: {TOOL_RU.get(tool, tool)} — {role}.")
        elif a == "validate":
            agree["agree"] += 1
        elif a == "conflict":
            agree["conflict"] += 1
        elif a == "result" and isinstance(outp, dict):
            label = {"confirmed": "подтверждено", "inferred": "выведено", "unknown": "неизвестно",
                     "conflict": "в конфликте"}
            parts = [f"{label[k]}: {v}" for k, v in outp.items() if k in label and v]
            if parts:
                out.append("Результат автоматического сбора (значений): " + ", ".join(parts) + ".")
        elif a == "hotelier_answer" and isinstance(outp, dict):
            if "quote" in outp:
                out.append("Ответ отельера сохранён как справка рядом со значениями, значения он не заменил.")
            else:
                out.append(f"Ответ отельера разложен по полям: {len(outp)} кат. номеров.")
    if agree["agree"] or agree["conflict"]:
        out.insert(next((i for i, t in enumerate(out) if t.startswith("Результат")), len(out)),
                   f"Две оценки сравнили по сторонам здания: сошлись {agree['agree']}, разошлись {agree['conflict']}"
                   + (" (значения не усредняли, спросили отельера)." if agree["conflict"] else "."))
    return out


def _hotelier_steps(steps: list[dict]) -> list[str]:
    out = []
    for s in steps:
        if s["action"] == "assess" and "no reason" in (s["decided"] or ""):
            out.append("Причин спрашивать отельера не нашлось: данных хватило.")
        elif s["action"] == "wait_answer" and "no profile" in (s["decided"] or ""):
            out.append("Ответа отельера нет: вопрос остаётся открытым.")
    return out


def build_report(reg: Registry, hotel_id: str, trace: list[dict], values: list[CharacteristicValue],
                 questions: list[dict]) -> dict:
    """Short report "как собирались данные" for one hotel (the "подробнее" link). Shape:
    {hotel_id, summary, characteristics[{key,title,steps[],sources[],retrieved_at,valid_until}], hotelier{...}}."""
    by_key: dict[str, list[dict]] = {}
    for s in trace:
        by_key.setdefault(s["key"], []).append(s)
    cur: dict[str, list[CharacteristicValue]] = {}
    for v in values:
        cur.setdefault(v.key, []).append(v)
    chars, all_sources = [], {}
    conflicts = 0
    for key, c in reg.characteristics.items():
        vs = cur.get(key, [])
        if not vs and key not in by_key:
            continue
        srcs = {}
        for v in vs:
            sid = (v.source or {}).get("id")
            if sid:
                srcs[sid] = {"id": sid, "name": (v.source or {}).get("name"), "url": (v.source or {}).get("url")}
        all_sources.update(srcs)
        conflicts += len({v.scope_ref for v in vs if v.status == "conflict"})
        chars.append({"key": key, "title": c.title, "steps": _steps_for(reg, key, by_key.get(key, [])),
                      "sources": list(srcs.values()),
                      "retrieved_at": max((v.retrieved_at for v in vs if v.retrieved_at), default=None),
                      "valid_until": min((v.valid_until for v in vs if v.valid_until), default=None)})
    answered = sum(1 for q in questions if q.get("answer_text"))
    asked = [{"key": q["key"], "reason": REASON_RU.get(q["reason"], q["reason"]), "question": q["question"],
              "answer_text": q["answer_text"], "simulated": True} for q in questions]
    summary = (f"Собрано характеристик: {len(chars)}; источников: {len(all_sources)}; "
               f"вопросов отельеру: {len(questions)} (с ответом: {answered}, имитация); "
               f"сторон с расхождением источников: {conflicts}.")
    return {"hotel_id": hotel_id, "summary": summary, "characteristics": chars,
            "hotelier": {"steps": _hotelier_steps(by_key.get("hotelier", [])), "questions": asked}}


def report_for_hotel(reg: Registry, conn: sqlite3.Connection, hotel_id: str,
                     values: list[CharacteristicValue]) -> dict:
    return build_report(reg, hotel_id, load_trace(conn, hotel_id), values, load_questions(conn, hotel_id))
