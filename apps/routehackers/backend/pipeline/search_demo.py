"""Session 5 check (guide section 15): "демо-сцена «Соло против Семьи» на одном отеле даёт разный ранг
с объяснением; запрос без ключа LLM работает." Runs query_interpreter and search/explain against the
real `data/demo.sqlite` (no LLM key - rules only, since the system must work without one [org]) and
writes `eval/search-demo.md` so the PM/QA can check the scene without running code.

Run from the repo root: .venv/Scripts/python -X utf8 backend/pipeline/search_demo.py
"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.agents import query_interpreter as qi  # noqa: E402
from backend.core.loader import load_registry  # noqa: E402
from backend.search import explain, ranking, store  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
QUERIES = [
    "Хочу тихий номер недалеко от метро, до 15000 руб, на выходные, обязательно хостел",
    "Командировка, нужен офис рядом и тишина",
    "Едем с детьми, важна площадка и спокойный сон",
    "Что-нибудь",   # нетипичный/пустой запрос: нет критериев, нет персоны (R-43 должен не падать)
]
COMPARE_HOTEL = "osm_node_11690717085"   # Schoenhouse by limehome: конфликт шумовой карты и OSM (R-37)


def fmt_criteria(res):
    if not res.criteria:
        return "критериев нет (нетипичный запрос — не упала разборка, персона и даты остались по умолчанию)"
    return "; ".join(f"{c.key}={c.value!r} ({c.importance}, «{c.source_text}»)" for c in res.criteria)


def rank_of(result, hotel_id):
    for bucket, label in ((result.confirmed, "подтверждено"), (result.not_confirmed, "не подтверждено")):
        for i, r in enumerate(bucket):
            if r.hotel_id == hotel_id:
                return r, i + 1, label
    return None, None, None


def main():
    reg = load_registry()
    conn = store.open_db()
    hotels = store.load_hotels(conn)
    values = store.load_values(conn)
    prices = store.load_prices()
    today = date.today()

    L = ["# Демо поиска (`backend/pipeline/search_demo.py`, guide раздел 15, сессия 5)", "",
        f"Сгенерировано {today.isoformat()} по `data/demo.sqlite` ({len(hotels)} отелей зоны). "
        "**Без ключа LLM** (`LLM_API_KEY` не задан в этом прогоне) — `query_interpreter` и `search` "
        "работают на правилах и реестре [орг: система обязана работать без ключа].", "",
        "## 1. Разбор запроса без LLM (R-43)", ""]
    for q in QUERIES:
        res = qi.interpret(q, reg, llm=None, now=today)
        L += [f"- «{q}»", f"  - критерии: {fmt_criteria(res)}", f"  - персона: {res.persona or '—'} (парсер: {res.parser})"]
    L.append("")

    L += ["## 2. Соло против Семьи на одном отеле", "",
         f"Отель `{COMPARE_HOTEL}` ({hotels.get(COMPARE_HOTEL, {}).get('name', '?')}) выбран не случайно: "
         "по нему есть конфликт шумовой карты и OSM (R-37, `eval/noise-compare.md`), и у него нет требований "
         "пользователя (критерии пустые) — разница в ранге и объяснении связана только с весами персоны "
         "(`registry/personas/*.yaml`), как и требует проверка сессии 5.", ""]
    for persona in ("solo", "family"):
        result = ranking.search(reg, [], persona, hotels, values, prices)
        rank, pos, bucket = rank_of(result, COMPARE_HOTEL)
        L += [f"### {reg.personas[persona].title}", "",
             f"Балл {rank.score} — место {pos} из {len(result.confirmed) + len(result.not_confirmed)} ({bucket}).", "",
             "Объяснение (соответствия по весу персоны, затем компромиссы):", ""]
        ex = explain.explain(reg, rank)
        for m in ex.matches:
            L.append(f"- ✅ {m.text}")
        for t in ex.tradeoffs:
            L.append(f"- ⚖️ {t.text}")
        if not ex.matches and not ex.tradeoffs:
            L.append("- (нет взвешенных характеристик с данными)")
        L.append("")

    L += ["## 3. Ранжирование по зоне (без ключа LLM, пустой запрос — только веса персоны)", ""]
    for persona in ("solo", "family", "business"):
        result = ranking.search(reg, [], persona, hotels, values, prices)
        top = result.confirmed[:3]
        L += [f"- **{reg.personas[persona].title}**: подтверждено {len(result.confirmed)}, "
             f"не подтверждено {len(result.not_confirmed)}, исключено на этапе A {result.excluded}. "
             f"Топ-3: " + "; ".join(f"{r.name} ({r.score})" for r in top)]
    L.append("")

    (ROOT / "eval" / "search-demo.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"wrote {ROOT / 'eval' / 'search-demo.md'}")


if __name__ == "__main__":
    main()
