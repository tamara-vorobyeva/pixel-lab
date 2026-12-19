# Тишина ночью: шумовая карта L_N против оценки по OSM (диагностика)

Сгенерировано `backend/pipeline/run_tools.py` 2026-10-26. `noise_map_at_facade` — точки фасадов карты 2022 (`ges_n`), `facade_noise` — модельная оценка по классам дорог, рельсам и ночным заведениям OSM (не замер). Оба переведены в балл 0–1 (1 = тихо) одной шкалой. Расхождение > `conflict_tolerance` = 0.4 помечено ⚠: это кандидат в `conflict` для validator (сессия 4), а не итоговый статус.

## Итог по зоне

- Сторон, где есть оба значения: 226; расхождение > 0.4: 17 (отелей: 10). Медиана |разницы|: 0.128.
- Отелей без точек карты у фасадов: 11.

## Ключевая десятка

### Motel One Berlin-Hackescher Markt (`osm_way_23748095`)

| Сторона | Метка | Карта, дБ (точек) | Балл карты | OSM, дБ | Балл OSM | Разница | Главные источники OSM |
|---|---|---|---|---|---|---|---|
| f1 | street | 76.4 (1) | 0.0 | 68.1 | 0.0 | 0.0 | railway=light_rail Berliner Stadtbahn 20.0 м; railway=light_rail Berliner Stadtbahn 23.6 м; railway=rail Berliner Stadtbahn 28.1 м |
| f3 | street | 66.9 (1) | 0.0 | 65.8 | 0.0 | 0.0 | railway=light_rail Berliner Stadtbahn 36.7 м; railway=light_rail Berliner Stadtbahn 39.7 м; railway=light_rail Berliner Stadtbahn 40.3 м |
| f4 | courtyard | 51.9 (1) | 0.524 | 49.5 | 0.62 | 0.096 | railway=light_rail Berliner Stadtbahn 43.0 м (за зданием); railway=light_rail Berliner Stadtbahn 46.5 м (за зданием); railway=rail Berliner Stadtbahn 51.1 м (за зданием) |
| f5 | courtyard | 51.4 (1) | 0.544 | 47.3 | 0.708 | 0.164 | highway=primary Karl-Liebknecht-Straße 116.9 м (за зданием); highway=primary Karl-Liebknecht-Straße 124.3 м (за зданием); highway=primary Karl-Liebknecht-Straße 133.4 м (за зданием) |

### Pension Mädchenkammer (`osm_node_5011909322`)

| Сторона | Метка | Карта, дБ (точек) | Балл карты | OSM, дБ | Балл OSM | Разница | Главные источники OSM |
|---|---|---|---|---|---|---|---|
| f1 | courtyard | 38.5 (7) | 1.0 | 41.4 | 0.944 | 0.056 | highway=secondary Torstraße 128.2 м (за зданием); highway=secondary Torstraße 148.5 м (за зданием); highway=secondary Torstraße 147.7 м (за зданием) |
| f2 | street | 39.0 (6) | 1.0 | 49.4 | 0.624 | 0.376 | highway=residential Lottumstraße 8.2 м; highway=residential Christinenstraße 50.8 м; highway=residential Christinenstraße 50.8 м |

### Generator Berlin Mitte (`osm_node_3780384061`)

| Сторона | Метка | Карта, дБ (точек) | Балл карты | OSM, дБ | Балл OSM | Разница | Главные источники OSM |
|---|---|---|---|---|---|---|---|
| f1 | courtyard | 43.8 (4) | 0.848 | 36.1 | 1.0 | 0.152 | highway=tertiary Tucholskystraße 99.2 м (за зданием); highway=tertiary Tucholskystraße 102.6 м (за зданием); highway=residential Johannisstraße 49.9 м (за зданием) |
| f2 | courtyard | 44.4 (2) | 0.824 | 41.4 | 0.944 | 0.12 | railway=tram  59.6 м (за зданием); railway=tram  62.5 м (за зданием); highway=tertiary Oranienburger Straße 61.0 м (за зданием) |
| f3 | courtyard | 44.5 (3) | 0.82 | 37.5 | 1.0 | 0.18 | highway=tertiary Tucholskystraße 84.2 м (за зданием); highway=tertiary Tucholskystraße 86.8 м (за зданием); highway=tertiary Tucholskystraße 140.0 м (за зданием) |
| f4 | street | 58.0 (6) | 0.28 | 59.3 | 0.228 | 0.052 | railway=tram  14.2 м; railway=tram  16.9 м; highway=tertiary Oranienburger Straße 15.5 м |
| f5 | courtyard | 51.3 (11) | 0.548 | 43.0 | 0.88 | 0.332 | railway=tram  37.0 м (за зданием); railway=tram  39.8 м (за зданием); highway=tertiary Oranienburger Straße 38.4 м (за зданием) |
| f6 | courtyard | 41.4 (5) | 0.944 | 44.5 | 0.82 | 0.124 | railway=tram  41.9 м (за зданием); railway=tram  44.6 м (за зданием); highway=tertiary Oranienburger Straße 43.2 м (за зданием) |
| f7 | courtyard | 42.5 (3) | 0.9 | 44.2 | 0.832 | 0.068 | railway=tram  32.8 м (за зданием); railway=tram  35.5 м (за зданием); highway=tertiary Oranienburger Straße 34.1 м (за зданием) |
| f8 | courtyard | 43.0 (2) | 0.88 | 38.6 | 1.0 | 0.12 | highway=tertiary Tucholskystraße 99.1 м (за зданием); railway=tram  130.8 м (за зданием); highway=tertiary Tucholskystraße 113.1 м (за зданием) |
| f9 | courtyard | 42.3 (3) | 0.908 | 43.5 | 0.86 | 0.048 | railway=tram  32.4 м (за зданием); railway=tram  35.2 м (за зданием); highway=tertiary Oranienburger Straße 33.8 м (за зданием) |

### Hotel MANI by AMANO (`osm_way_24531220`)

| Сторона | Метка | Карта, дБ (точек) | Балл карты | OSM, дБ | Балл OSM | Разница | Главные источники OSM |
|---|---|---|---|---|---|---|---|
| f1 | street | 59.8 (1) | 0.208 | 63.8 | 0.048 | 0.16 | highway=secondary Torstraße 15.4 м; highway=secondary Torstraße 17.9 м; highway=secondary Torstraße 20.5 м |
| f2 | courtyard | 39.8 (1) | 1.0 | 39.3 | 1.0 | 0.0 | railway=tram  135.9 м (за зданием); railway=tram  136.3 м (за зданием); railway=tram  139.2 м (за зданием) |
| f3 | courtyard | 40.9 (1) | 0.964 | 48.4 | 0.664 | 0.3 | highway=secondary Torstraße 36.4 м (за зданием); highway=secondary Torstraße 36.8 м (за зданием); highway=secondary Torstraße 38.9 м (за зданием) |
| f4 | courtyard | 40.6 (1) | 0.976 | 39.9 | 1.0 | 0.024 | railway=tram  124.1 м (за зданием); railway=tram  127.5 м (за зданием); railway=tram  128.8 м (за зданием) |
| f5 | courtyard | 57 (1) | 0.32 | 49.6 | 0.616 | 0.296 | highway=secondary Torstraße 23.9 м (за зданием); highway=secondary Torstraße 23.9 м (за зданием); highway=secondary Torstraße 25.6 м (за зданием) |

### Eurostars Berlin (`osm_node_1349696692`)

Карта: нет значения (no noise map points at the facades or on their building line).

### Telegraphenamt (`osm_node_10264516383`)

| Сторона | Метка | Карта, дБ (точек) | Балл карты | OSM, дБ | Балл OSM | Разница | Главные источники OSM |
|---|---|---|---|---|---|---|---|
| f3 | street | 48.9 (1) | 0.644 | 49.8 | 0.608 | 0.036 | highway=residential Monbijoustraße 10.0 м; highway=residential Monbijoustraße 11.2 м; highway=living_street Ziegelstraße 7.9 м |

### Gästehaus der Humboldt-Universität zu Berlin (`osm_node_858215944`)

| Сторона | Метка | Карта, дБ (точек) | Балл карты | OSM, дБ | Балл OSM | Разница | Главные источники OSM |
|---|---|---|---|---|---|---|---|
| f1 | courtyard | 44.3 (5) | 0.828 | 32.6 | 1.0 | 0.172 | highway=residential Ziegelstraße 54.8 м (за зданием); highway=residential Ziegelstraße 57.5 м (за зданием); highway=residential Ziegelstraße 63.1 м (за зданием) |
| f2 | street | 59 (5) | 0.24 | 58.4 | 0.264 | 0.024 | highway=tertiary Tucholskystraße 9.0 м; highway=tertiary Tucholskystraße 15.0 м; highway=tertiary Ebertsbrücke 29.1 м |
| f3 | street | 57.8 (6) | 0.288 | 57.6 | 0.296 | 0.008 | highway=tertiary Tucholskystraße 9.3 м; highway=tertiary Tucholskystraße 35.3 м; highway=tertiary Tucholskystraße 36.6 м |
| f4 | street | 58 (3) | 0.28 | 58.0 | 0.28 | 0.0 | highway=tertiary Tucholskystraße 9.9 м; highway=tertiary Tucholskystraße 18.4 м; highway=tertiary Tucholskystraße 31.1 м |
| f5 | street | 57 (3) | 0.32 | 56.2 | 0.352 | 0.032 | highway=tertiary Tucholskystraße 16.5 м; highway=tertiary Tucholskystraße 18.2 м; highway=tertiary Tucholskystraße 27.2 м |
| f6 | courtyard | 44.6 (6) | 0.816 | 42.9 | 0.884 | 0.068 | highway=residential Ziegelstraße 22.8 м; highway=residential Ziegelstraße 40.5 м (за зданием); highway=residential Ziegelstraße 52.5 м (за зданием) |
| f7 | courtyard | 44.4 (3) | 0.824 | 33.7 | 1.0 | 0.176 | highway=residential Ziegelstraße 39.9 м (за зданием); highway=residential Ziegelstraße 46.1 м (за зданием); highway=residential Ziegelstraße 54.4 м (за зданием) |

### Hotel Hackescher Markt (`osm_node_2776767374`)

Карта: нет значения (no noise map points at the facades or on their building line).

### Schoenhouse by limehome (`osm_node_11690717085`)

| Сторона | Метка | Карта, дБ (точек) | Балл карты | OSM, дБ | Балл OSM | Разница | Главные источники OSM |
|---|---|---|---|---|---|---|---|
| f1 | courtyard | 39.5 (3) | 1.0 | 43.4 | 0.864 | 0.136 | highway=secondary Torstraße 89.7 м (за зданием); highway=secondary Torstraße 107.6 м (за зданием); highway=secondary Torstraße 112.0 м (за зданием) |
| f2 | courtyard | 40.3 (1) | 0.988 | 50.6 | 0.576 | ⚠ 0.412 | highway=secondary Schönhauser Allee 31.9 м (за зданием); highway=secondary Schönhauser Allee 34.5 м (за зданием); highway=secondary Schönhauser Allee 39.2 м (за зданием) |
| f3 | courtyard | 40.2 (3) | 0.992 | 51.0 | 0.56 | ⚠ 0.432 | highway=secondary Schönhauser Allee 29.4 м (за зданием); highway=secondary Schönhauser Allee 34.5 м (за зданием); highway=secondary Schönhauser Allee 34.6 м (за зданием) |
| f4 | courtyard | 40.8 (2) | 0.968 | 50.1 | 0.596 | 0.372 | highway=secondary Schönhauser Allee 27.6 м (за зданием); highway=secondary Schönhauser Allee 36.5 м (за зданием); highway=secondary Schönhauser Allee 43.4 м (за зданием) |
| f5 | courtyard | 40.3 (7) | 0.988 | 44.2 | 0.832 | 0.156 | highway=secondary Torstraße 79.7 м (за зданием); highway=secondary Torstraße 81.5 м (за зданием); highway=secondary Torstraße 97.0 м (за зданием) |
| f6 | street | 59.6 (8) | 0.216 | 64.8 | 0.008 | 0.208 | highway=secondary Schönhauser Allee 12.6 м; highway=secondary Schönhauser Allee 20.2 м; highway=secondary Schönhauser Allee 24.0 м |
| f7 | courtyard | 39.3 (3) | 1.0 | 47.8 | 0.688 | 0.312 | highway=secondary Schönhauser Allee 23.7 м (за зданием); highway=secondary Schönhauser Allee 24.4 м (за зданием); highway=secondary Schönhauser Allee 36.1 м (за зданием) |

### Meliá Berlin (`osm_node_66917107`)

Карта: нет значения (no noise map points at the facades or on their building line).

## Гипотеза R-33 (Meliá Berlin: расхождение карты и OSM)

Не подтверждается на этих параметрах: ни одна из 0 сторон не расходится больше чем на 0.4.
Вывод зависит от параметров `facade_noise` (предложение ML engineer, ждёт PM).

