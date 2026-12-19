"""Session 3: questions to the simulated hoteliers of the key ten -> docs/03-process/hotelier-questions.md.

Facts are quoted from tool results (data/raw/tool_results.json); no room categories or answers are invented:
the answers are written by Analyst and PM into data/hotelier_profiles/<hotel_id>.yaml (D-14, R-25).
Question text follows CLAUDE.md section 6: it names the open-data fact and asks about rooms, windows and
dates, not "is it really noisy". Only characteristics with a hotelier_question get questions.

Run from the repo root after run_tools.py: .venv/Scripts/python -X utf8 backend/pipeline/make_hotelier_questions.py
"""
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.core.loader import load_registry  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SIDES = ["северная", "северо-восточная", "восточная", "юго-восточная", "южная", "юго-западная", "западная", "северо-западная"]
ROAD = {"railway=tram": "трамвайные пути", "railway=light_rail": "пути S-Bahn", "railway=rail": "железная дорога"}


def side(az: float) -> str:
    return f"{SIDES[int(((az + 22.5) % 360) // 45)]} ({az:.0f}°)"


def road(f: dict) -> str:
    n, c = f["nearest_road"], f["nearest_road_class"]
    if n and not n.startswith("osm_way"):
        return n
    return ROAD.get(c, c or "улица")


def main() -> None:
    reg = load_registry()
    qs = {k: reg.characteristics[k].hotelier_question for k in ("room_exposure", "soundproofing", "quiet_night")}
    tol = reg.characteristics["quiet_night"].conflict_tolerance
    RISK_DB = reg.characteristics["quiet_night"].tools["open_data"].params["risk_street_db"]  # R-37
    s = json.loads((ROOT / "data" / "raw" / "tool_results.json").read_text(encoding="utf-8"))
    key = yaml.safe_load((ROOT / "data" / "key_hotels.yaml").read_text(encoding="utf-8"))["candidates"]
    L = [
        "# Вопросы имитированным отельерам: ключевая десятка",
        "",
        "Сгенерировано `backend/pipeline/make_hotelier_questions.py` 2026-10-26 по результатам инструментов (`data/raw/tool_results.json`). "
        "Ответы пишут Analyst и PM (D-14, R-25) в `data/hotelier_profiles/<hotel_id>.yaml` свободным текстом; "
        "ответ отельера не служит эталоном для метрик. Категории номеров в открытых данных нет, поэтому здесь они не названы: их придумывает "
        "тот, кто пишет ответ, и они должны быть правдоподобны для этого здания.",
        "",
        "## Три темы (из реестра, `hotelier_question`)",
        "",
        "| Тема | Характеристика | Что ответ даёт | Роль ответа |",
        "|---|---|---|---|",
        "| А. Категории номеров по сторонам | `room_exposure` | какие категории на улицу, какие во двор; пишется со `scope_ref = room_category:<имя>` | `value`: подтверждённый ответ становится основным значением |",
        "| Б. Шумоизоляция окон | `soundproofing` | есть ли, на каких этажах и в каких категориях | `value` |",
        "| В. Шум ночью по сторонам | `quiet_night` | уточнение к открытым данным: что слышно и когда | `evidence_only`: хранится как evidence, значение карты и OSM не заменяет |",
        "",
        "Формулировки реестра: А — «" + qs["room_exposure"] + "»; Б — «" + qs["soundproofing"] + "»; В — «" + qs["quiet_night"] + "». "
        "У остальных характеристик (`transit_frequency`, `food_nearby`, `kids_infra_nearby`, `business_nearby`, `green_nearby`) отельеру вопросов нет: "
        "они измеряются по открытым данным.",
        "",
        "## Когда система спрашивает (R-15)",
        "",
        f"Спрашивает, только если есть повод: уличная сторона с ночным уровнем ≥ {RISK_DB} дБ по любому источнику (порог `risk_street_db` в `quiet_night`, R-37); "
        f"расхождение карты и OSM больше `conflict_tolerance` ({tol}); сторона `unknown`; нет данных шумовой карты. Ответ на каждый вопрос — один раз на отель.",
        "",
        "## Сводка",
        "",
        "| Отель | Повод | Особые вопросы |",
        "|---|---|---|",
    ]
    body = []
    for c in key:
        h, name = c["hotel_id"], c["name"]
        r = s[h]
        fx = r["room_exposure"]["computed_geo"]["evidence"]["facades"]
        a, b = r["quiet_night"]["open_data"], r["quiet_night"]["computed_geo"]
        mapdb = {k: v.get("db") for k, v in (a["evidence"].get("facades") or {}).items()}
        osmdb = {k: v.get("db_estimate") for k, v in (b["evidence"].get("facades") or {}).items()}
        no_map = a["value"] is None
        loud, conflicts, unknown = [], [], []
        for f in fx:
            fid = f["facade_id"]
            m, o = mapdb.get(fid), osmdb.get(fid)
            src = f"карта {m:.0f} дБ, расчёт по OSM {o:.0f} дБ" if m is not None and o is not None else (
                f"карты нет, расчёт по OSM {o:.0f} дБ" if o is not None else "нет значения")
            if f["exposure"] == "street" and max(x for x in (m, o) if x is not None) >= RISK_DB:
                loud.append(f"{side(f['azimuth_deg'])}, {f['length_m']:.0f} м, {road(f)}: {src}")
            if a["value"] and b["value"] and fid in a["value"] and fid in b["value"] and abs(a["value"][fid] - b["value"][fid]) > tol:
                conflicts.append(f"{side(f['azimuth_deg'])}, {f['length_m']:.0f} м: {src}")
            if f["exposure"] == "unknown":
                unknown.append(f"{side(f['azimuth_deg'])}, {f['length_m']:.0f} м, до {road(f)} {f['nearest_road_dist_m']:.0f} м")
        n_open = sum(1 for f in fx if f["exposure"] == "open_space")
        triggers = (["шумная уличная сторона"] if loud else []) + (["конфликт карты и OSM"] if conflicts else []) + \
                   (["сторона unknown"] if unknown else []) + (["нет данных шумовой карты"] if no_map else [])
        special = []
        if conflicts:
            special.append("Г. Расхождение источников по сторонам из списка ниже")
        if unknown:
            special.append("Д. Неопределённые стороны")
        if no_map:
            special.append("Е. Нет шумовой карты")
        L.append(f"| {name} | {', '.join(triggers) or 'нет: система не спрашивает'} | {'; '.join(special) or '—'} |")
        body += [f"### {name} (`{h}`)", "", f"Назначение в десятке: {', '.join(c['closes']) or '—'}. Сторон-фасадов: {len(fx)}; на открытую территорию без улицы: {n_open}.", ""]
        if not triggers:
            body += ["Повода спрашивать нет: уличная сторона тихая по обоим источникам. Профиль нужен только если PM хочет показать «отельера не беспокоим» в демо (доля вопросов, доп. 5).", ""]
            continue
        body += ["| № | Тема | Вопрос отельеру | Факты, которые вопрос называет |", "|---|---|---|---|"]
        facts = "; ".join(loud) or "—"
        body.append(f"| 1 | А | Какие категории номеров выходят на улицу, какие во двор? | {facts} |")
        body.append("| 2 | Б | Есть ли шумоизоляция окон, на каких этажах и в каких категориях номеров? | — |")
        body.append(f"| 3 | В | По открытым данным ночью шумно со стороны: {facts if loud else 'см. ниже'}. В каких номерах это слышно, на каких этажах, и в какие часы? | {facts} |")
        if conflicts:
            body.append(f"| 4 | Г | Источники расходятся по сторонам: {'; '.join(conflicts)}. Какие категории номеров выходят на эти стороны, на каких этажах, что слышно из номеров ночью? | {'; '.join(conflicts)} |")
        if unknown:
            body.append(f"| 5 | Д | Сторона не определена по открытым данным: {'; '.join(unknown)}. Какие категории номеров на неё выходят и на каких этажах? | {'; '.join(unknown)} |")
        if no_map:
            body.append("| 6 | Е | Для этого здания в шумовой карте Берлина 2022 нет данных, шум оценён только по OSM. Подтвердите, какие номера выходят на шумные стороны, и есть ли в них шумоизоляция? | оценка только по OSM |")
        body.append("")
    (ROOT / "docs" / "03-process" / "hotelier-questions.md").write_text("\n".join(L + [""] + body), encoding="utf-8")
    print("written")


if __name__ == "__main__":
    main()
