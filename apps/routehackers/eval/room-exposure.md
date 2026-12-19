# Сторона здания: улица или двор (`room_exposure`, K28)

Сгенерировано `backend/pipeline/run_tools.py` 2026-10-26, инструмент `facade_exposure`. Данные: OSM (срез 2026-10-25T21:21:21Z), ODbL. Это расчёт по правилам, а не проверенная разметка: сверку с картой делает PM (стоп-точка сессии 3).

Правило (guide 7a, шаг 1): по нормали наружу от точек стороны (шаг `sample_step_m`) ищется первая улица (`highway` кроме `exclude_highway`, не в тоннеле; открытые пути `street_railways`), не закрытая зданием. ≤ 20 м — `street`; между 20 и 30 м — `unknown`. Улицы в 30 м нет: здание в 40 м — `courtyard` (двор), иначе `open_space` (открытая территория без улицы: пустырь, сквер, участок соседа). Стороны, примыкающие к соседнему зданию на ≥ 80% длины, — глухие стены, не фасады.

Карта: `eval/room-exposure-map.html` (открыть двойным щелчком, выбрать отель в списке) или `eval/room-exposure.geojson` на geojson.io. Красный — улица, синий — двор, зелёный — открытая территория, серый — неизвестно.

## Итог по зоне

- Отелей: 56; без контура здания (сторон нет, `unknown`): 2.
- Сторон-фасадов: 368 — street 129, courtyard 176, open_space 49, unknown 14.
- Отелей, где есть и улица, и двор: 46 из 54.

## Ключевая десятка

### Motel One Berlin-Hackescher Markt (`osm_way_23748095`)

Здание `osm_way_23748095`; фасадов 5, глухих стен 2, коротких сторон отброшено 5. Итог: street 3, courtyard 2, open_space 0, unknown 0.

| Сторона | Смотрит на (азимут) | Длина, м | Метка | Ближайшая улица по нормали | Класс | Расст., м | Лучи s/c/o/u (в соседа, за зданием) |
|---|---|---|---|---|---|---|---|
| f1 | 212° (ЮЗ) | 31.6 | **street** | Dircksenstraße | residential | 9.4 | 10/0/0/0 (0, 0) |
| f2 | 215° (ЮЗ) | 6.5 | **street** | Dircksenstraße | residential | 9.8 | 2/0/0/0 (0, 0) |
| f3 | 115° (ЮВ) | 31.1 | **street** | Rosa-Luxemburg-Straße | residential | 11.7 | 10/0/0/0 (0, 0) |
| f4 | 295° (СЗ) | 12.3 | **courtyard** | — | — | — | 0/4/0/0 (0, 4) |
| f5 | 33° (СВ) | 26.3 | **courtyard** | — | — | — | 0/8/0/0 (0, 8) |

### Pension Mädchenkammer (`osm_node_5011909322`)

Здание `osm_way_304954756`; фасадов 2, глухих стен 2, коротких сторон отброшено 0. Итог: street 1, courtyard 1, open_space 0, unknown 0.

| Сторона | Смотрит на (азимут) | Длина, м | Метка | Ближайшая улица по нормали | Класс | Расст., м | Лучи s/c/o/u (в соседа, за зданием) |
|---|---|---|---|---|---|---|---|
| f1 | 206° (ЮЗ) | 15.3 | **courtyard** | — | — | — | 0/4/0/0 (1, 4) |
| f2 | 27° (СВ) | 15.5 | **street** | Lottumstraße | residential | 8.6 | 5/0/0/0 (0, 0) |

### Generator Berlin Mitte (`osm_node_3780384061`)

Здание `osm_relation_1410828`; фасадов 9, глухих стен 3, коротких сторон отброшено 2. Итог: street 1, courtyard 8, open_space 0, unknown 0.

| Сторона | Смотрит на (азимут) | Длина, м | Метка | Ближайшая улица по нормали | Класс | Расст., м | Лучи s/c/o/u (в соседа, за зданием) |
|---|---|---|---|---|---|---|---|
| f1 | 183° (Ю) | 15.4 | **courtyard** | — | — | — | 0/5/0/0 (0, 5) |
| f2 | 275° (З) | 9.0 | **courtyard** | — | — | — | 0/3/0/0 (0, 3) |
| f3 | 184° (Ю) | 11.2 | **courtyard** | — | — | — | 0/1/0/0 (2, 1) |
| f4 | 22° (С) | 22.1 | **street** | osm_way_143891040 | railway=tram | 14.5 | 7/0/0/0 (0, 0) |
| f5 | 283° (З) | 43.9 | **courtyard** | — | — | — | 0/8/0/0 (6, 8) |
| f6 | 3° (С) | 14.3 | **courtyard** | — | — | — | 0/3/0/0 (1, 3) |
| f7 | 106° (В) | 10.2 | **courtyard** | — | — | — | 0/3/0/0 (0, 3) |
| f8 | 191° (Ю) | 9.2 | **courtyard** | — | — | — | 0/2/0/0 (1, 2) |
| f9 | 275° (З) | 10.2 | **courtyard** | — | — | — | 0/3/0/0 (0, 3) |

### Hotel MANI by AMANO (`osm_way_24531220`)

Здание `osm_way_24531220`; фасадов 5, глухих стен 1, коротких сторон отброшено 0. Итог: street 1, courtyard 4, open_space 0, unknown 0.

| Сторона | Смотрит на (азимут) | Длина, м | Метка | Ближайшая улица по нормали | Класс | Расст., м | Лучи s/c/o/u (в соседа, за зданием) |
|---|---|---|---|---|---|---|---|
| f1 | 356° (С) | 15.7 | **street** | Torstraße | secondary | 15.9 | 5/0/0/0 (0, 0) |
| f2 | 178° (Ю) | 11.7 | **courtyard** | — | — | — | 0/3/0/0 (0, 3) |
| f3 | 88° (В) | 9.6 | **courtyard** | — | — | — | 0/3/0/0 (0, 3) |
| f4 | 178° (Ю) | 4.1 | **courtyard** | — | — | — | 0/1/0/0 (0, 1) |
| f5 | 88° (В) | 15.7 | **courtyard** | — | — | — | 0/2/0/0 (3, 2) |

### Eurostars Berlin (`osm_node_1349696692`)

Здание `osm_way_48295493`; фасадов 5, глухих стен 1, коротких сторон отброшено 0. Итог: street 2, courtyard 1, open_space 1, unknown 1.

| Сторона | Смотрит на (азимут) | Длина, м | Метка | Ближайшая улица по нормали | Класс | Расст., м | Лучи s/c/o/u (в соседа, за зданием) |
|---|---|---|---|---|---|---|---|
| f1 | 265° (З) | 33.9 | **street** | Friedrichstraße | secondary | 7.4 | 11/0/0/0 (0, 0) |
| f2 | 175° (Ю) | 80.3 | **unknown** | osm_way_574155271 | building=viaduct | 13.2 | 10/4/0/12 (0, 4) |
| f3 | 246° (ЮЗ) | 7.9 | **open_space** | — | — | — | 0/0/2/0 (0, 0) |
| f4 | 69° (В) | 49.5 | **street** | Planckstraße | residential | 8.9 | 16/0/0/0 (0, 0) |
| f5 | 351° (С) | 90.6 | **courtyard** | — | — | — | 0/9/0/0 (21, 9) |

### Telegraphenamt (`osm_node_10264516383`)

Здание `osm_relation_1746783`; фасадов 28, глухих стен 0, коротких сторон отброшено 20. Итог: street 5, courtyard 15, open_space 6, unknown 2.

| Сторона | Смотрит на (азимут) | Длина, м | Метка | Ближайшая улица по нормали | Класс | Расст., м | Лучи s/c/o/u (в соседа, за зданием) |
|---|---|---|---|---|---|---|---|
| f1 | 289° (З) | 63.5 | **open_space** | — | — | — | 0/1/20/0 (0, 1) |
| f2 | 190° (Ю) | 60.4 | **street** | Ziegelstraße | living_street | 5.9 | 20/0/0/0 (0, 0) |
| f3 | 152° (ЮВ) | 7.5 | **street** | Ziegelstraße | living_street | 9.1 | 2/0/0/0 (0, 0) |
| f4 | 108° (В) | 24.8 | **street** | Monbijoustraße | residential | 8.8 | 8/0/0/0 (0, 0) |
| f5 | 23° (СВ) | 5.3 | **open_space** | — | — | — | 0/0/1/0 (0, 0) |
| f6 | 18° (С) | 7.4 | **open_space** | — | — | — | 0/0/2/0 (0, 0) |
| f7 | 110° (В) | 40.5 | **unknown** | Monbijoustraße | residential | 23.6 | 0/1/0/10 (2, 1) |
| f8 | 108° (В) | 17.6 | **unknown** | Monbijoustraße | residential | 24.6 | 0/0/0/5 (0, 0) |
| f9 | 198° (Ю) | 8.1 | **open_space** | — | — | — | 0/0/2/0 (0, 0) |
| f10 | 201° (Ю) | 7.3 | **open_space** | — | — | — | 0/0/2/0 (0, 0) |
| f11 | 108° (В) | 21.2 | **street** | Monbijoustraße | residential | 9.3 | 7/0/0/0 (0, 0) |
| f12 | 23° (СВ) | 65.0 | **street** | osm_way_1340133918 | railway=tram | 14.3 | 21/0/0/0 (0, 0) |
| f13 | 289° (З) | 50.6 | **courtyard** | — | — | — | 0/7/3/0 (6, 7) |
| f14 | 6° (С) | 4.4 | **courtyard** | — | — | — | 0/1/0/0 (0, 1) |
| f15 | 288° (З) | 5.2 | **courtyard** | — | — | — | 0/1/0/0 (0, 1) |
| f16 | 210° (ЮЗ) | 4.2 | **open_space** | — | — | — | 0/0/1/0 (0, 0) |
| f17 | 10° (С) | 20.0 | **courtyard** | — | — | — | 0/6/0/0 (0, 6) |
| f18 | 108° (В) | 22.1 | **courtyard** | — | — | — | 0/7/0/0 (0, 7) |
| f19 | 108° (В) | 7.6 | **courtyard** | — | — | — | 0/2/0/0 (0, 2) |
| f20 | 198° (Ю) | 19.7 | **courtyard** | — | — | — | 0/6/0/0 (0, 6) |
| f21 | 288° (З) | 30.4 | **courtyard** | — | — | — | 0/10/0/0 (0, 10) |
| f22 | 19° (С) | 19.8 | **courtyard** | — | — | — | 0/6/0/0 (0, 6) |
| f23 | 109° (В) | 17.9 | **courtyard** | — | — | — | 0/5/0/0 (0, 5) |
| f24 | 109° (В) | 8.9 | **courtyard** | — | — | — | 0/2/0/0 (0, 2) |
| f25 | 199° (Ю) | 19.7 | **courtyard** | — | — | — | 0/6/0/0 (0, 6) |
| f26 | 289° (З) | 8.9 | **courtyard** | — | — | — | 0/2/0/0 (0, 2) |
| f27 | 289° (З) | 6.4 | **courtyard** | — | — | — | 0/2/0/0 (0, 2) |
| f28 | 289° (З) | 6.7 | **courtyard** | — | — | — | 0/2/0/0 (0, 2) |

### Gästehaus der Humboldt-Universität zu Berlin (`osm_node_858215944`)

Здание `osm_way_327516758`; фасадов 7, глухих стен 1, коротких сторон отброшено 4. Итог: street 4, courtyard 3, open_space 0, unknown 0.

| Сторона | Смотрит на (азимут) | Длина, м | Метка | Ближайшая улица по нормали | Класс | Расст., м | Лучи s/c/o/u (в соседа, за зданием) |
|---|---|---|---|---|---|---|---|
| f1 | 294° (СЗ) | 18.3 | **courtyard** | — | — | — | 0/6/0/0 (0, 6) |
| f2 | 114° (ЮВ) | 18.5 | **street** | Tucholskystraße | tertiary | 9.0 | 6/0/0/0 (0, 0) |
| f3 | 114° (ЮВ) | 25.7 | **street** | Tucholskystraße | tertiary | 9.2 | 8/0/0/0 (0, 0) |
| f4 | 114° (ЮВ) | 13.9 | **street** | Tucholskystraße | tertiary | 10.1 | 4/0/0/0 (0, 0) |
| f5 | 24° (СВ) | 13.1 | **street** | Ziegelstraße | residential | 13.3 | 4/0/0/0 (0, 0) |
| f6 | 294° (СЗ) | 26.2 | **courtyard** | Ziegelstraße | residential | 28.8 | 0/7/0/1 (0, 7) |
| f7 | 294° (СЗ) | 13.6 | **courtyard** | — | — | — | 0/4/0/0 (0, 4) |

### Hotel Hackescher Markt (`osm_node_2776767374`)

Здание `osm_way_23838729`; фасадов 4, глухих стен 4, коротких сторон отброшено 0. Итог: street 1, courtyard 3, open_space 0, unknown 0.

| Сторона | Смотрит на (азимут) | Длина, м | Метка | Ближайшая улица по нормали | Класс | Расст., м | Лучи s/c/o/u (в соседа, за зданием) |
|---|---|---|---|---|---|---|---|
| f1 | 326° (СЗ) | 16.8 | **street** | osm_way_46140380 | railway=tram | 6.4 | 5/0/0/0 (0, 0) |
| f2 | 46° (СВ) | 5.2 | **courtyard** | — | — | — | 0/1/0/0 (0, 1) |
| f3 | 136° (ЮВ) | 6.6 | **courtyard** | — | — | — | 0/2/0/0 (0, 2) |
| f4 | 224° (ЮЗ) | 5.1 | **courtyard** | — | — | — | 0/1/0/0 (0, 1) |

### Schoenhouse by limehome (`osm_node_11690717085`)

Здание `osm_way_34424251`; фасадов 7, глухих стен 1, коротких сторон отброшено 2. Итог: street 1, courtyard 6, open_space 0, unknown 0.

| Сторона | Смотрит на (азимут) | Длина, м | Метка | Ближайшая улица по нормали | Класс | Расст., м | Лучи s/c/o/u (в соседа, за зданием) |
|---|---|---|---|---|---|---|---|
| f1 | 298° (СЗ) | 16.0 | **courtyard** | — | — | — | 0/2/0/0 (3, 2) |
| f2 | 206° (ЮЗ) | 5.0 | **courtyard** | — | — | — | 0/1/0/0 (0, 1) |
| f3 | 111° (В) | 9.2 | **courtyard** | — | — | — | 0/3/0/0 (0, 3) |
| f4 | 205° (ЮЗ) | 5.1 | **courtyard** | — | — | — | 0/1/0/0 (0, 1) |
| f5 | 296° (СЗ) | 22.6 | **courtyard** | — | — | — | 0/6/1/0 (0, 6) |
| f6 | 116° (ЮВ) | 28.0 | **street** | Schönhauser Allee | secondary | 12.9 | 9/0/0/0 (0, 0) |
| f7 | 26° (СВ) | 20.6 | **courtyard** | — | — | — | 0/2/0/0 (4, 2) |

### Meliá Berlin (`osm_node_66917107`)

Здание `osm_way_43173921`; фасадов 10, глухих стен 2, коротких сторон отброшено 0. Итог: street 4, courtyard 6, open_space 0, unknown 0.

| Сторона | Смотрит на (азимут) | Длина, м | Метка | Ближайшая улица по нормали | Класс | Расст., м | Лучи s/c/o/u (в соседа, за зданием) |
|---|---|---|---|---|---|---|---|
| f1 | 266° (З) | 82.9 | **street** | osm_way_165409971 | railway=tram | 8.4 | 27/0/0/0 (0, 0) |
| f2 | 85° (В) | 47.1 | **courtyard** | — | — | — | 0/13/2/0 (0, 13) |
| f3 | 356° (С) | 16.9 | **courtyard** | — | — | — | 0/5/0/0 (0, 5) |
| f4 | 86° (В) | 31.7 | **courtyard** | — | — | — | 0/10/0/0 (0, 10) |
| f5 | 178° (Ю) | 4.4 | **courtyard** | — | — | — | 0/1/0/0 (0, 1) |
| f6 | 266° (З) | 6.9 | **courtyard** | — | — | — | 0/2/0/0 (0, 2) |
| f7 | 176° (Ю) | 6.8 | **courtyard** | — | — | — | 0/2/0/0 (0, 2) |
| f8 | 340° (С) | 25.9 | **street** | Am Weidendamm | residential | 11.4 | 8/0/0/0 (0, 0) |
| f9 | 312° (СЗ) | 10.1 | **street** | Am Weidendamm | residential | 12.6 | 3/0/0/0 (0, 0) |
| f10 | 287° (З) | 6.1 | **street** | osm_way_1340133927 | railway=tram | 9.6 | 2/0/0/0 (0, 0) |

## Все отели

| hotel_id | Название | Фасадов | street | courtyard | open_space | unknown |
|---|---|---|---|---|---|---|
| osm_node_10171428170 | Apartment Rosenthal Residence | 4 | 2 | 2 | 0 | 0 |
| osm_node_10264516383 | Telegraphenamt | 28 | 5 | 15 | 6 | 2 |
| osm_node_1134199097 | Hotel 38 | 7 | 1 | 4 | 1 | 1 |
| osm_node_11690717085 | Schoenhouse by limehome | 7 | 1 | 6 | 0 | 0 |
| osm_node_1169468049 | H4 Hotel Berlin-Alexanderplatz | 4 | 4 | 0 | 0 | 0 |
| osm_node_11946096933 | MM:NT Berlin Lab | 12 | 6 | 4 | 2 | 0 |
| osm_node_12099738108 | Nook | 7 | 2 | 3 | 2 | 0 |
| osm_node_13130393601 | AMANO Home | 6 | 3 | 3 | 0 | 0 |
| osm_node_13287406324 | The Circus Apartments | 5 | 1 | 3 | 1 | 0 |
| osm_node_1349696692 | Eurostars Berlin | 5 | 2 | 1 | 1 | 1 |
| osm_node_1363463109 | H2 Hotel Berlin-Alexanderplatz | 4 | 4 | 0 | 0 | 0 |
| osm_node_1598987141 | Hotel de Rome | 2 | 1 | 1 | 0 | 0 |
| osm_node_1818907679 | Meininger Hotels | 2 | 1 | 1 | 0 | 0 |
| osm_node_1830209312 | Hotel Adelante | 4 | 1 | 2 | 1 | 0 |
| osm_node_1967971688 | limehome | 5 | 1 | 4 | 0 | 0 |
| osm_node_2199557560 | Calma Berlin Mitte | — | — | — | — | нет контура |
| osm_node_2772307534 | Flower's Boardinghause | 6 | 2 | 0 | 4 | 0 |
| osm_node_2776767374 | Hotel Hackescher Markt | 4 | 1 | 3 | 0 | 0 |
| osm_node_2796710200 | Adina Apartment Hotel Berlin Hackescher Markt | 12 | 6 | 4 | 2 | 0 |
| osm_node_3098126874 | The Circus Hostel | 9 | 4 | 4 | 0 | 1 |
| osm_node_314139811 | Heart of Gold Hostel Berlin | 8 | 2 | 6 | 0 | 0 |
| osm_node_330264477 | The Circus Hotel | 9 | 3 | 6 | 0 | 0 |
| osm_node_3655999636 | Nikolai Residence | 20 | 4 | 9 | 4 | 3 |
| osm_node_3780147516 | The Weinmeister | 4 | 1 | 2 | 1 | 0 |
| osm_node_3780384061 | Generator Berlin Mitte | 9 | 1 | 8 | 0 | 0 |
| osm_node_3780854972 | Hotel Dietrich-Bonhoeffer-Haus | 6 | 3 | 3 | 0 | 0 |
| osm_node_3937513964 | ibis Styles Berlin Mitte | 3 | 1 | 2 | 0 | 0 |
| osm_node_4166069492 | Sixties Apartments I | 2 | 2 | 0 | 0 | 0 |
| osm_node_4558291897 | Berlin Mitte Apartment | 3 | 1 | 1 | 1 | 0 |
| osm_node_5011909322 | Pension Mädchenkammer | 2 | 1 | 1 | 0 | 0 |
| osm_node_540901489 | easyHotel Berlin | 5 | 2 | 3 | 0 | 0 |
| osm_node_540914067 | Hotel Casa Camper Berlin | 2 | 2 | 0 | 0 | 0 |
| osm_node_5528648741 | frederics | 7 | 2 | 3 | 2 | 0 |
| osm_node_5656522306 | Lux 11 | 15 | 8 | 6 | 1 | 0 |
| osm_node_60240143 | Radisson Collection Hotel Berlin | — | — | — | — | нет контура |
| osm_node_66917101 | Hotel Neuer Fritz Berlin | 5 | 1 | 1 | 3 | 0 |
| osm_node_66917107 | Meliá Berlin | 10 | 4 | 6 | 0 | 0 |
| osm_node_66917193 | NH Collection | 1 | 1 | 0 | 0 | 0 |
| osm_node_691370720 | St Christopher's Inn Berlin - Alexanderplatz | 13 | 1 | 11 | 1 | 0 |
| osm_node_695646332 | Arcotel John F Berlin | 4 | 2 | 2 | 0 | 0 |
| osm_node_858215944 | Gästehaus der Humboldt-Universität zu Berlin | 7 | 4 | 3 | 0 | 0 |
| osm_node_863727000 | Panorama Apartment Berlin City Centre | 16 | 3 | 1 | 9 | 3 |
| osm_node_877334123 | Wunderflats | 8 | 1 | 6 | 1 | 0 |
| osm_node_9157063993 | St. Christopher's Inn | 3 | 1 | 1 | 1 | 0 |
| osm_node_963196967 | martas Hotel Berlin-Mitte | 9 | 3 | 6 | 0 | 0 |
| osm_way_105210648 | Hotel Amano | 6 | 3 | 2 | 1 | 0 |
| osm_way_126128623 | monbijou hotel | 8 | 3 | 5 | 0 | 0 |
| osm_way_194079585 | Capri by Fraser Hotel | 7 | 7 | 0 | 0 | 0 |
| osm_way_23723125 | Park Inn by Radisson Berlin-Alexanderplatz | 4 | 1 | 0 | 3 | 0 |
| osm_way_23748095 | Motel One Berlin-Hackescher Markt | 5 | 3 | 2 | 0 | 0 |
| osm_way_23853138 | Alexander Plaza | 9 | 3 | 6 | 0 | 0 |
| osm_way_24531220 | Hotel MANI by AMANO | 5 | 1 | 4 | 0 | 0 |
| osm_way_272748506 | Hotel ZOE | 3 | 1 | 2 | 0 | 0 |
| osm_way_305213424 | Numa | 6 | 2 | 2 | 0 | 2 |
| osm_way_39496774 | St Christopher's Berlin Alexanderplatz Hotel | 7 | 2 | 4 | 1 | 0 |
| osm_way_558863058 | Motel One Berlin-Alexanderplatz | 4 | 1 | 2 | 0 | 1 |
