"""Probe the Berlin strategic noise map 2022 WFS and write eval/noise-wfs.md.

Stdlib only. Re-runnable: python -X utf8 backend/pipeline/probe_noise_wfs.py
"""
import json
import logging
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("probe_noise_wfs")

BASE = "https://gdi.berlin.de/services/wfs/ua_stratlaerm_2022"
FACADE_LAYER = "ua_stratlaerm_2022:aa_fp_gesamt2022"
NS = {
    "w": "http://www.opengis.net/wfs/2.0",
    "o": "http://www.opengis.net/ows/1.1",
    "x": "http://www.w3.org/2001/XMLSchema",
}
# Probe bbox in EPSG:25833 (metres), only to show the service answers; not the hotel zone.
PROBE_BBOX = "391000,5820000,391300,5820300,urn:ogc:def:crs:EPSG::25833"
OUT = Path(__file__).resolve().parents[2] / "eval" / "noise-wfs.md"


def get(params: dict) -> bytes:
    url = BASE + "?" + urllib.parse.urlencode({"service": "WFS", "version": "2.0.0", **params})
    log.info("GET %s", url)
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def main() -> None:
    caps = ET.fromstring(get({"request": "GetCapabilities"}))
    formats = []
    for op in caps.findall(".//o:OperationsMetadata/o:Operation", NS):
        if op.get("name") == "GetFeature":
            for p in op.findall("o:Parameter", NS):
                if p.get("name") == "outputFormat":
                    formats = [v.text for v in p.findall(".//o:Value", NS)]
    layers = []
    for f in caps.findall(".//w:FeatureTypeList/w:FeatureType", NS):
        t = lambda tag: (f.find(tag, NS).text if f.find(tag, NS) is not None else "")
        layers.append((t("w:Name"), t("w:Title"), t("w:DefaultCRS")))

    schema = ET.fromstring(get({"request": "DescribeFeatureType", "typeNames": FACADE_LAYER}))
    fields = []
    for e in schema.findall(".//x:element[@name]", NS):
        d = e.find("x:annotation/x:documentation", NS)
        if e.get("type"):
            fields.append((e.get("name"), e.get("type"), d.text if d is not None else ""))

    sample = json.loads(get({
        "request": "GetFeature", "typeNames": FACADE_LAYER,
        "outputFormat": "application/json", "count": "2", "bbox": PROBE_BBOX,
    }))

    lines = [
        "# Шумовая карта Берлина 2022: проверка WFS",
        "",
        f"Сгенерировано `backend/pipeline/probe_noise_wfs.py` {date.today().isoformat()}. Цифры и имена взяты из ответов сервиса.",
        "",
        f"Сервис: `{BASE}` (WFS 2.0.0). Все слои в EPSG:25833.",
        "",
        "## Слои",
        "",
        "| Имя | Название | CRS |",
        "|---|---|---|",
        *[f"| `{n}` | {t} | {c} |" for n, t, c in layers],
        "",
        "## `outputFormat` у GetFeature",
        "",
        ", ".join(f"`{x}`" for x in formats),
        "",
        "## Слой фасадных уровней `aa_fp_gesamt2022`",
        "",
        "Геометрия: **точки** (не полосы и не растр), в EPSG:25833. Парсер GML не нужен: сервис отдаёт `application/json` (GeoJSON).",
        "",
        "| Поле | Тип | Описание из схемы |",
        "|---|---|---|",
        *[f"| `{n}` | {t} | {d} |" for n, t, d in fields],
        "",
        f"Пробный запрос по bbox 300×300 м (`{PROBE_BBOX}`) вернул `numberMatched` = {sample.get('numberMatched')}.",
        "",
        "Первые точки пробного ответа:",
        "",
        "```json",
        json.dumps([f["properties"] | {"xy": f["geometry"]["coordinates"]} for f in sample["features"]],
                   ensure_ascii=False, indent=1),
        "```",
        "",
        "## Выводы для инструментов",
        "",
        "- `L_N` и `L_DEN` отдельными слоями не публикуются. Есть поля `*_n` и `*_den` в слое `aa_fp_gesamt2022` по источникам: `str_*` (дорожный транспорт), `sch_*` (трамвай и U-Bahn над землёй), `flg_*` (авиация), `ges_*` (все источники вместе).",
        "- Поле `ges_n` соответствует `quiet_night` (`layer: L_N` в реестре надо заменить на `field: ges_n`; изменение контракта-примера — через PM).",
        "- Точка фасада не привязана к ID здания в схеме: привязка к отелю — по расстоянию до контура здания (проверить в отчёте покрытия).",
        "- Что слой покрывает только оценённые здания (есть отдельный слой «Wohngebäude»), в схеме не сказано: покрытие отелей надо измерить, а не предполагать.",
        "",
    ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    log.info("wrote %s", OUT)


if __name__ == "__main__":
    main()
