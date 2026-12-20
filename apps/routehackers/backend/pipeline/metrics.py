"""Quality metrics (CLAUDE.md section 7 ML engineer, guide section 11, доп. 5): coverage, share of hotelier
questions, accuracy against the manual labels. Writes `eval/metrics.md`.

Labels (`eval/labels.csv`) are kept by Analyst and PM, never by this script (R-25). Without the file the
accuracy section says so and the script still succeeds. Hotelier answers are never used as ground truth (R-25);
`soundproofing` is excluded from accuracy (no independent truth) and gets coverage and question share only.

Thresholds are read, not changed: `ranking.REQUIRED_PASS` (0.5, the "fits" line of R-51) turns a score into
good/bad for the labels; conflict -> the worst normalised value (R-45).

Run from the repo root: .venv/Scripts/python -X utf8 backend/pipeline/metrics.py [--db ..] [--labels ..] [--out ..]
"""
import argparse
import csv
import json
import sqlite3
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.agents.validator import normalize  # noqa: E402
from backend.core.loader import load_registry  # noqa: E402
from backend.search.ranking import REQUIRED_PASS  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
NO_ACCURACY = {"soundproofing"}   # R-25: no independent truth
LABEL_COLUMNS = ["hotel_id", "key", "scope_ref", "label", "source_of_truth", "labelled_by"]
GOOD, BAD = {"good", "quiet"}, {"bad", "noisy"}   # labels of scored (0-1 / number) characteristics


def pct(a: int, b: int) -> str:
    return f"{a} из {b} ({100 * a / b:.0f}%)" if b else "нет данных"


def base_scope(scope_ref: str | None) -> str | None:
    """Coverage unit: a building side stays a unit; hotel-level and room-category values are one hotel unit."""
    return scope_ref if scope_ref and ":f" in scope_ref and not scope_ref.startswith("room_category:") else None


def coverage(db, keys: list[str], hotels: set[str] | None, facade_keys: frozenset = frozenset()) -> dict:
    """{key: (known_units, units, hotels_with_value, hotels)} over current values."""
    units: dict = defaultdict(dict)   # key -> {(hotel, scope): known?}
    for hid, key, scope, status in db.execute(
            "SELECT hotel_id, key, scope_ref, status FROM characteristic_values WHERE is_current = 1"):
        if hotels is not None and hid not in hotels:
            continue
        if key in facade_keys and scope and scope.startswith("room_category:"):
            continue   # building sides are the units of a facade characteristic; a room answer adds no unit
        u = (hid, base_scope(scope))
        units[key][u] = units[key].get(u, False) or status != "unknown"
    n_hotels = len(hotels) if hotels is not None else db.execute("SELECT COUNT(*) FROM hotels").fetchone()[0]
    out = {}
    for k in keys:
        us = units[k]
        known_hotels = {h for (h, _), ok in us.items() if ok}
        out[k] = (sum(us.values()), len(us), len(known_hotels), n_hotels)
    return out


def questions(db, keys: list[str], hotels: set[str] | None) -> dict:
    rows = [r for r in db.execute("SELECT hotel_id, key, reason, answer_text IS NOT NULL FROM hotelier_questions")
            if hotels is None or r[0] in hotels]
    n_hotels = len(hotels) if hotels is not None else db.execute("SELECT COUNT(*) FROM hotels").fetchone()[0]
    per = {}
    for k in keys:
        rk = [r for r in rows if r[1] == k]
        reasons: dict = defaultdict(int)
        for r in rk:
            reasons[r[2]] += 1
        per[k] = (len({r[0] for r in rk}), len({r[0] for r in rk if r[3]}), dict(reasons))
    total = (len({r[0] for r in rows}), len({r[0] for r in rows if r[3]}), len(rows), sum(r[3] for r in rows))
    return {"per": per, "total": total, "n_hotels": n_hotels}


def read_labels(path: Path) -> tuple[list[dict], list[str]]:
    errors, rows = [], []
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in LABEL_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            return [], [f"в labels.csv нет столбцов: {', '.join(missing)}"]
        for i, r in enumerate(reader, start=2):
            r = {k: (v or "").strip() for k, v in r.items() if k}
            if not r.get("label"):
                continue   # not labelled yet (e.g. a row of eval/labeling-sheet.csv left blank)
            r["_line"] = i
            rows.append(r)
    return rows, errors


def system_values(db, hotel_id: str, key: str, scope: str | None) -> list[tuple]:
    """Current rows (method, status, value, confidence) for one unit."""
    q = "SELECT method, status, value, confidence FROM characteristic_values WHERE is_current = 1 AND hotel_id=? AND key=?"
    args = [hotel_id, key]
    q += " AND scope_ref IS NULL" if scope is None else " AND scope_ref=?"
    if scope is not None:
        args.append(scope)
    return [(m, s, json.loads(v) if v is not None else None, c) for m, s, v, c in db.execute(q, args)]


def predict(c, rows: list[tuple], method: str | None = None) -> tuple[str | None, str | None]:
    """(predicted label, why not) in the vocabulary of the labels. Conflict -> the worst value (R-45)."""
    if method:
        rows = [r for r in rows if r[0] == method]
    rows = [r for r in rows if r[1] != "unknown" and r[2] is not None]
    if not rows:
        return None, "unknown"
    if c.value_type in ("enum", "text"):
        return str(max(rows, key=lambda r: r[3] or 0)[2]), None
    if c.value_type == "bool":
        return str(bool(max(rows, key=lambda r: r[3] or 0)[2])).lower(), None
    norm = [normalize(c, r[2]) for r in rows]
    norm = [n for n in norm if n is not None]
    if not norm:
        return None, "no_scoring"
    return ("good" if min(norm) >= REQUIRED_PASS else "bad"), None


def canon_label(c, label: str) -> str | None:
    lab = label.strip().lower()
    if c.value_type in ("enum", "text"):
        return lab or None
    if c.value_type == "bool":
        return {"true": "true", "да": "true", "false": "false", "нет": "false"}.get(lab)
    return "good" if lab in GOOD else "bad" if lab in BAD else None


def accuracy(db, reg, labels: list[dict]) -> dict:
    res: dict = {"skipped": [], "per_key": {}, "per_method": defaultdict(lambda: [0, 0, 0])}
    for r in labels:
        k = r["key"]
        c = reg.characteristics.get(k)
        where = f"строка {r['_line']}"
        if c is None:
            res["skipped"].append(f"{where}: ключ «{k}» не найден в реестре")
            continue
        if k in NO_ACCURACY:
            res["skipped"].append(f"{where}: {k} в точность не входит (R-25)")
            continue
        truth = canon_label(c, r["label"])
        if truth is None:
            res["skipped"].append(f"{where}: метка «{r['label']}» не из словаря {k} (см. eval/labels-format.md)")
            continue
        if not r["source_of_truth"]:
            res["skipped"].append(f"{where}: не указан source_of_truth (R-25: эталон должен быть независим)")
            continue
        scope = r["scope_ref"] or None
        rows = system_values(db, r["hotel_id"], k, scope)
        if not rows:
            res["skipped"].append(f"{where}: в базе нет значения для {r['hotel_id']} / {k} / {scope or 'отель'}")
            continue
        pred, why = predict(c, rows)
        st = res["per_key"].setdefault(k, {"n": 0, "hit": 0, "abstain": 0, "miss": [], "labels": defaultdict(int)})
        st["n"] += 1
        st["labels"][truth] += 1
        if pred is None:
            st["abstain"] += 1
        elif pred == truth:
            st["hit"] += 1
        else:
            st["miss"].append(f"{r['hotel_id']} {scope or ''}: система «{pred}», разметка «{truth}»")
        if c.value_type == "score_0_1":
            for m in sorted({x[0] for x in rows if x[0]}):
                p, _ = predict(c, rows, m)
                a = res["per_method"][(k, m)]
                a[0] += 1
                if p is None:
                    a[2] += 1
                elif p == truth:
                    a[1] += 1
    return res


def render(db, reg, keys, zone_n, labels_path, labels_state, acc, hotel_ids_key, today) -> str:
    L = []
    w = L.append
    w("# Метрики качества (`make metrics`)\n")
    w(f"Сгенерировано `backend/pipeline/metrics.py` {today}. Отелей зоны: {zone_n}, ключевая десятка: {len(hotel_ids_key)}.\n")
    w("> **10 отелей — ориентир, не статистика.** Разметка (когда будет) покроет ключевую десятку: выводы по ней — "
      "предположения для PM, не статистически надёжные оценки. Пороги ниже не менялись.\n")

    w("## Покрытие\n")
    w("Доля значений не `unknown` среди текущих (`is_current = 1`). Единица — сторона здания × характеристика; "
      "у характеристик без сторон (оценки уровня отеля, `soundproofing`) единица — отель, ответы по категориям номеров "
      "сводятся к ней; у `room_exposure` и `quiet_night` ответы по категориям номеров единиц не добавляют (иначе покрытие завысилось бы). «Отелей» — отелей, у которых известно хотя бы одно значение.\n")
    fk = frozenset(k for k in keys if reg.characteristics[k].scope == "facade")
    cz, ck = coverage(db, keys, None, fk), coverage(db, keys, set(hotel_ids_key), fk)
    w("| key | вся зона: единицы | вся зона: отелей | ключевая десятка: единицы | ключевая десятка: отелей |")
    w("|---|---|---|---|---|")
    for k in keys:
        a, b = cz[k], ck[k]
        w(f"| {k} | {pct(a[0], a[1])} | {pct(a[2], a[3])} | {pct(b[0], b[1])} | {pct(b[2], b[3])} |")
    w("")

    w("## Доля вопросов отельеру\n")
    w("Доля отелей, которым агент задал вопрос по характеристике (R-15, порог риска 55 дБ — R-38); рядом доля вопросов "
      "с ответом (ответы — имитация, R-25). Ответы есть только у ключевой десятки, у остальных отелей профилей нет.\n")
    qz, qk = questions(db, keys, None), questions(db, keys, set(hotel_ids_key))
    w("| key | вся зона: спросили | вся зона: с ответом | ключевая десятка: спросили | ключевая десятка: с ответом | поводы (вся зона) |")
    w("|---|---|---|---|---|---|")
    for k in keys:
        a, b = qz["per"][k], qk["per"][k]
        reasons = ", ".join(f"{r} {n}" for r, n in sorted(a[2].items())) or "—"
        w(f"| {k} | {pct(a[0], zone_n)} | {pct(a[1], a[0]) if a[0] else '—'} | {pct(b[0], len(hotel_ids_key))} | "
          f"{pct(b[1], b[0]) if b[0] else '—'} | {reasons} |")
    t, tk = qz["total"], qk["total"]
    w("")
    w(f"Общая доля: спросили {pct(t[0], zone_n)}; закрыто ответом {pct(t[1], t[0]) if t[0] else '—'}; "
      f"вопросов всего {t[2]}, с ответом {t[3]}. Ключевая десятка: спросили {pct(tk[0], len(hotel_ids_key))}, "
      f"с ответом {pct(tk[1], tk[0]) if tk[0] else '—'}.\n")
    w("У `soundproofing` открытого источника нет: вопрос — единственный метод, высокая доля вопросов здесь по замыслу.\n")

    w("## Точность\n")
    w(f"Единица — сторона здания × характеристика; доля совпадений значения системы с ручной разметкой "
      f"(`eval/labels.csv`, формат — `eval/labels-format.md`). Для оценок 0–1 метка good/bad сравнивается с баллом при пороге "
      f"{REQUIRED_PASS} (линия «подходит» из R-51); при `conflict` берётся худшее значение (R-45). `soundproofing` не входит (R-25).\n")
    if labels_state == "missing":
        w("**Разметки нет, точность не посчитана.** Файл `eval/labels.csv` не найден: его ведут Analyst и PM (R-25), "
          "скрипт его не создаёт.\n")
    elif labels_state == "empty":
        w("**Разметки нет, точность не посчитана.** `eval/labels.csv` найден, но в нём нет заполненных строк.\n")
    elif labels_state.startswith("bad"):
        w(f"**Точность не посчитана:** {labels_state[4:]}\n")
    else:
        if acc["per_key"]:
            w("| key | размечено | совпало | точность | система «неизвестно» | распределение меток |")
            w("|---|---|---|---|---|---|")
            tn = th = 0
            for k, s in sorted(acc["per_key"].items()):
                tn, th = tn + s["n"], th + s["hit"]
                dist = ", ".join(f"{a} {n}" for a, n in sorted(s["labels"].items()))
                w(f"| {k} | {s['n']} | {s['hit']} | {pct(s['hit'], s['n'])} | {s['abstain']} | {dist} |")
            w(f"\nВсего: {pct(th, tn)}. «Неизвестно» считается несовпадением (строгая оценка); без них: "
              f"{pct(th, tn - sum(s['abstain'] for s in acc['per_key'].values()))}.\n")
            if acc["per_method"]:
                w("По методам (для оценок 0–1): какая из двух оценок ближе к разметке. Согласие методов не независимо — "
                  "OSM-оценка откалибрована по шумовой карте (R-40).\n")
                w("| key | метод | размечено | совпало | точность |")
                w("|---|---|---|---|---|")
                for (k, m), (n, h, ab) in sorted(acc["per_method"].items()):
                    w(f"| {k} | {m} | {n} | {h} | {pct(h, n - ab)} |")
                w("")
            misses = [(k, m) for k, s in sorted(acc["per_key"].items()) for m in s["miss"]]
            if misses:
                w("Расхождения с разметкой:\n")
                for k, m in misses:
                    w(f"- {k}: {m}")
                w("")
        else:
            w("Ни одна строка разметки не вошла в расчёт (см. пропущенные ниже).\n")
        if acc["skipped"]:
            w("Пропущенные строки разметки:\n")
            for s in acc["skipped"]:
                w(f"- {s}")
            w("")

    w("## Поправки к порогам (предложения для PM, решает PM)\n")
    if labels_state == "ok":
        w("Решение по порогам принимает PM по таблице точности и списку расхождений выше. Скрипт пороги не меняет: "
          "`confidence_rules`, `conflict_tolerance`, `min_completeness`, пороги статуса 0,5 и слов уверенности 0,4/0,7, `street_max_m`.\n")
    else:
        w("Без разметки пороги проверить нечем, поэтому поправки не предлагаются. Остаются в силе гипотезы R-23 и R-37. "
          "`soundproofing_reduction` проверить нечем в принципе, в README он указывается как гипотеза.\n")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "demo.sqlite"))
    ap.add_argument("--labels", default=str(ROOT / "eval" / "labels.csv"))
    ap.add_argument("--key-hotels", default=str(ROOT / "data" / "key_hotels.yaml"))
    ap.add_argument("--out", default=str(ROOT / "eval" / "metrics.md"))
    a = ap.parse_args(argv)

    reg = load_registry()
    keys = sorted(k for k, c in reg.characteristics.items())
    kh = yaml.safe_load(Path(a.key_hotels).read_text(encoding="utf-8"))
    key_ids = [h["hotel_id"] for h in kh["candidates"]]
    db = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    zone_n = db.execute("SELECT COUNT(*) FROM hotels").fetchone()[0]

    state, acc, lp = "missing", None, Path(a.labels)
    if lp.exists():
        rows, errs = read_labels(lp)
        if errs:
            state = "bad " + "; ".join(errs)
        elif not rows:
            state = "empty"
        else:
            state, acc = "ok", accuracy(db, reg, rows)
    text = render(db, reg, keys, zone_n, lp, state, acc, key_ids, date.today().isoformat())
    Path(a.out).write_text(text + "\n", encoding="utf-8")
    print(f"metrics -> {a.out} (labels: {state})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
