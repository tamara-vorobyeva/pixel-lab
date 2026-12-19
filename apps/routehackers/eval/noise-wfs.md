# Шумовая карта Берлина 2022: проверка WFS

Сгенерировано `backend/pipeline/probe_noise_wfs.py` 2026-10-26. Цифры и имена взяты из ответов сервиса.

Сервис: `https://gdi.berlin.de/services/wfs/ua_stratlaerm_2022` (WFS 2.0.0). Все слои в EPSG:25833.

## Слои

| Имя | Название | CRS |
|---|---|---|
| `ua_stratlaerm_2022:da_autobahn2022` | Autobahn 2022 | urn:ogc:def:crs:EPSG::25833 |
| `ua_stratlaerm_2022:ad_bildungseinrichtung2022` | Bildungseinrichtungen 2022 | urn:ogc:def:crs:EPSG::25833 |
| `ua_stratlaerm_2022:db_bundesstrasse2022` | Bundesstraßen 2022 | urn:ogc:def:crs:EPSG::25833 |
| `ua_stratlaerm_2022:aa_fp_gesamt2022` | Fassadenpegel aller bewerteten Lärmquellen 2022 | urn:ogc:def:crs:EPSG::25833 |
| `ua_stratlaerm_2022:ae_kita2022` | Kindertagesstätten 2022 | urn:ogc:def:crs:EPSG::25833 |
| `ua_stratlaerm_2022:ac_krankenhaeuser2022` | Krankenhäuser 2022 | urn:ogc:def:crs:EPSG::25833 |
| `ua_stratlaerm_2022:df_laermschutzeinrichtung2022` | Lärmschutzeinrichtungen 2022 | urn:ogc:def:crs:EPSG::25833 |
| `ua_stratlaerm_2022:dd_s_und_fernbahn2022` | S- und Fernbahn 2022 | urn:ogc:def:crs:EPSG::25833 |
| `ua_stratlaerm_2022:dc_sonstigestr2022` | Sonstiges untersuchtes Straßennetz 2022 | urn:ogc:def:crs:EPSG::25833 |
| `ua_stratlaerm_2022:de_strassen_oberirdischeubahn2022` | Straßen- und oberirdische U-Bahn 2022 | urn:ogc:def:crs:EPSG::25833 |
| `ua_stratlaerm_2022:ab_wohngebaeude2022` | Wohngebäude 2022 | urn:ogc:def:crs:EPSG::25833 |

## `outputFormat` у GetFeature

`application/gml+xml; version=3.2`, `GML2`, `application/json`, `geopackage`, `geopkg`, `gml3`, `gml32`, `gpkg`, `json`, `text/xml; subtype=gml/2.1.2`, `text/xml; subtype=gml/3.1.1`, `text/xml; subtype=gml/3.2`

## Слой фасадных уровней `aa_fp_gesamt2022`

Геометрия: **точки** (не полосы и не растр), в EPSG:25833. Парсер GML не нужен: сервис отдаёт `application/json` (GeoJSON).

| Поле | Тип | Описание из схемы |
|---|---|---|
| `importid` | xsd:int | Schlüssel |
| `x` | xsd:double | X-Koordinate ETRS89 / UTM Zone 33N |
| `y` | xsd:double | Y-Koordinate ETRS89 / UTM Zone 33N |
| `str_den` | xsd:double | Lärmindex L_DEN (Tag/Abend/Nacht) des Straßenverkehrs in dB(A) |
| `str_n` | xsd:double | Lärmindex L_N (Nacht) des Straßenverkehrs in dB(A) |
| `sch_den` | xsd:double | Lärmindex L_DEN (Tag/Abend/Nacht) von Straßenbahn und oberird. U-Bahn in dB(A) |
| `sch_n` | xsd:double | Lärmindex L_N (Nacht) von Straßenbahn und oberird. U-Bahn in dB(A) |
| `flg_den` | xsd:double | Lärmindex L_DEN (Tag/Abend/Nacht) Flugverkehr Flughafen Berlin Brandenburg in dB(A) |
| `flg_n` | xsd:double | Lärmindex L_N (Nacht) Flugverkehr Flughafen Berlin Brandenburg in dB(A) |
| `ges_den` | xsd:double | Lärmindex L_DEN (Tag/Abend/Nacht) Gesamtlärm in dB(A) |
| `ges_n` | xsd:double | Lärmindex L_N (Nacht) Gesamtlärm in dB(A) |
| `geom` | gml:PointPropertyType | geom |
| `aa_fp_gesamt2022` | ua_stratlaerm_2022:aa_fp_gesamt2022Type |  |

Пробный запрос по bbox 300×300 м (`391000,5820000,391300,5820300,urn:ogc:def:crs:EPSG::25833`) вернул `numberMatched` = 213.

Первые точки пробного ответа:

```json
[
 {
  "importid": 1996044,
  "x": 391081.42,
  "y": 5820102.51,
  "str_den": 42.2,
  "str_n": 34.3,
  "sch_den": 40.8,
  "sch_n": 32.8,
  "flg_den": null,
  "flg_n": null,
  "ges_den": 59.1,
  "ges_n": 51.7,
  "xy": [
   391081.4218,
   5820102.513
  ]
 },
 {
  "importid": 1996045,
  "x": 391084.46,
  "y": 5820104.98,
  "str_den": 42.1,
  "str_n": 34.2,
  "sch_den": 40.9,
  "sch_n": 32.8,
  "flg_den": null,
  "flg_n": null,
  "ges_den": 59.3,
  "ges_n": 52,
  "xy": [
   391084.4555,
   5820104.9757
  ]
 }
]
```

## Выводы для инструментов

- `L_N` и `L_DEN` отдельными слоями не публикуются. Есть поля `*_n` и `*_den` в слое `aa_fp_gesamt2022` по источникам: `str_*` (дорожный транспорт), `sch_*` (трамвай и U-Bahn над землёй), `flg_*` (авиация), `ges_*` (все источники вместе).
- Поле `ges_n` соответствует `quiet_night` (`layer: L_N` в реестре надо заменить на `field: ges_n`; изменение контракта-примера — через PM).
- Точка фасада не привязана к ID здания в схеме: привязка к отелю — по расстоянию до контура здания (проверить в отчёте покрытия).
- Что слой покрывает только оценённые здания (есть отдельный слой «Wohngebäude»), в схеме не сказано: покрытие отелей надо измерить, а не предполагать.
