# Признаки отелей для отбора ключевой десятки

Сгенерировано `ingest_hotels.py` 2026-10-26. Это **прокси-признаки** из OSM и шумовых точек, а не итоговые значения характеристик. `street_frac` — доля периметра контура в пределах 25 м от улицы (кроме `service`); сторон «улица/двор» пока нет (сессия 3).

| hotel_id | Название | Тип | Контур | Этажей | street_frac | Магистраль ≤30 м | Рельсы ≤100 м | Зелень ≤150 м | Офисы ≤200 м | Еда ≤100 м | ges_n max/min | str_n max |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| osm_node_10171428170 | Apartment Rosenthal Residence | hotel | да | 5 | 1.0 | tertiary | tram | — | 6 | 29 | 64.1/39.9 | 63.5 |
| osm_node_10264516383 | Telegraphenamt | hotel | да | 4 | 0.74 | tertiary | tram | park,playground | 13 | 14 | 64.5/45.8 | 55.7 |
| osm_node_1134199097 | Hotel 38 | hotel | да | 5 | 0.38 | tertiary | tram | playground | 12 | 15 | 58.3/35.9 | 55.4 |
| osm_node_11690717085 | [Schoenhouse Avenue by Limehome](https://www.google.de/travel/hotels/entity/CiQI6KGwyO2khdgqEO3gpOGWisDEoAEaDS9nLzExdzQ5MHBiOTQQAg?ap=MABaswEKBQivARAAIgNFVVIqFgoHCOMPEAYYChIHCOMPEAYYCxgBKABYAZIBAiABmgEyEglLYXJsc3J1aGUaJTB4NDc5NzA2NDhhMmUwNzgwOToweGI2ZmM1NTczNGNiN2VlN2aiARUKCC9tLzBxYjF6EglLYXJsc3J1aGWqARIKAgghEgIIFRICCA0SAggvGAGqAQYKAghiGACqAQoKAggUEgIIGxgBqgEKCgIIERICCDgYAbABAGgAmgEA&g2lb=4159845,4207876,4208993,4220293,4223281,4242898,4251619,4253023,4253230,4254308,4256748,4258168,4260007,4262509,4263347,4264354,4266711,4250437,4251519,4263910,4264165,4265427,4269057&hl=en&gl=de&un=1&ictx=1&tcfs=Ei8KCC9tLzBxYjF6EglLYXJsc3J1aGUaGAoKMjAxOS0wOS0wORIKMjAxOS0wOS0xMyIYCgoyMDE5LTA5LTA5EgoyMDE5LTA5LTEzUgA&sa=X&utm_campaign=sharing&utm_medium=link&utm_source=htls&ts=CAEaIgoCGgASHBIUCgcI6g8QBxgLEgcI6g8QBxgQGAUyAhAAOAEqBAoAGgA&ei=liIMapmxKfDQ8LAP16nxoQo&rp=OAHCAgIiAA&ei=53wMasPtA6bo8LAP_cjwoQU&ei=ugMNapWtG5a38LAPv-7ZgQg&ved=2ahUKEwiV8o6x0caUAxWWGxwAHT93NoAQv6wDKAB6BAgEEGk) | apartment | да | 5 | 0.56 | secondary | tram | park,playground | 21 | 11 | 60.7/36.7 | 60.6 |
| osm_node_1169468049 | H4 Hotel Berlin-Alexanderplatz | hotel | да | 9 | 1.0 | primary | tram | playground | 32 | 2 | 46.8/40.7 | 45.3 |
| osm_node_11946096933 | MM:NT Berlin Lab | hotel | да | 9 | 1.0 | tertiary | light_rail,rail,tram | park,playground | 44 | 11 | 70.5/49.9 | 62.6 |
| osm_node_12099738108 | Nook | hotel | да | 5 | 0.9 | tertiary | tram | park,playground | 33 | 28 | 60.8/43.9 | 57.6 |
| osm_node_13130393601 | AMANO Home | hotel | да | 7 | 1.0 | secondary,tertiary | tram | park,playground | 15 | 15 | 64.2/40.3 | 64 |
| osm_node_13287406324 | The Circus Apartments | apartment | да | 7 | 0.7 | — | — | playground | 5 | 2 | 45.9/36.3 | 43.1 |
| osm_node_1349696692 | Eurostars Berlin | hotel | да | 8 | 0.53 | secondary | light_rail,rail,tram | — | 43 | 24 | 73.7/63 | 38.9 |
| osm_node_1363463109 | H2 Hotel Berlin-Alexanderplatz | hotel | да | 9 | 1.0 | primary | tram | playground | 32 | 2 | 46.8/40.7 | 45.3 |
| osm_node_1598987141 | Hotel de Rome | hotel | да | 4 | 0.61 | — | — | park | 35 | 5 | 48/41 | 40 |
| osm_node_1818907679 | Meininger Hotels | hostel | да | 7 | 0.5 | tertiary | tram | playground | 12 | 18 | 61.2/41.8 | 60.4 |
| osm_node_1830209312 | Hotel Adelante | hotel | да | — | 1.0 | — | — | — | 15 | 8 | 61.7/39 | 61.7 |
| osm_node_1967971688 | limehome | apartment | да | 5 | 0.43 | — | — | park,playground | 17 | 4 | 45/35.9 | 44.4 |
| osm_node_2199557560 | Calma Berlin Mitte | hotel | нет | — | — | — | tram | playground | 16 | 12 | 51.8/40.7 | 47 |
| osm_node_2772307534 | Flower's Boardinghause | hotel | да | 5 | 1.0 | — | tram | park,playground | 8 | 10 | 50.7/39.2 | 50.4 |
| osm_node_2776767374 | Hotel Hackescher Markt | hotel | да | 5 | 0.0 | — | light_rail,rail,tram | park | 40 | 28 | 58.4/49.3 | 55.2 |
| osm_node_2796710200 | Adina Apartment Hotel Berlin Hackescher Markt | hotel | да | 9 | 1.0 | tertiary | light_rail,rail,tram | park,playground | 44 | 11 | 70.5/49.9 | 62.6 |
| osm_node_3098126874 | The Circus Hostel | hostel | да | 5 | 0.79 | secondary | tram | park,playground | 10 | 42 | 64.1/39.7 | 63.5 |
| osm_node_314139811 | Heart of Gold Hostel Berlin | hostel | да | 7 | 0.55 | tertiary | tram | playground | 17 | 19 | 58.5/41.2 | 56.4 |
| osm_node_330264477 | The Circus Hotel | hotel | да | 5 | 0.76 | secondary,tertiary | tram | — | 14 | 37 | 64.1/40.2 | 63.5 |
| osm_node_3655999636 | Nikolai Residence | hotel | да | 6 | 0.93 | secondary | — | park | 12 | 19 | 65/41.8 | 64.2 |
| osm_node_3780147516 | The Weinmeister | hotel | да | 7 | 0.92 | tertiary | tram | park,playground | 20 | 7 | 59.3/44.6 | 59.2 |
| osm_node_3780384061 | Generator Berlin Mitte | hostel | да | 8 | 0.3 | tertiary | tram | playground | 18 | 17 | 58.3/41.2 | 55.6 |
| osm_node_3780854972 | Hotel Dietrich-Bonhoeffer-Haus | hotel | да | 6 | 0.74 | — | — | park | 17 | 3 | 58.5/42.5 | 58.3 |
| osm_node_3937513964 | ibis Styles Berlin Mitte | hotel | да | 7 | 0.81 | secondary | tram | park,playground | 9 | 36 | 63.2/39.1 | 62.7 |
| osm_node_4166069492 | Sixties Apartments I | apartment | да | 5 | 1.0 | tertiary | tram | park,playground | 25 | 25 | 65.5/33.9 | 57.2 |
| osm_node_4558291897 | Berlin Mitte Apartment | guest_house | да | 3 | 1.0 | — | tram | park,playground | 14 | 3 | 54.3/40.4 | 52.4 |
| osm_node_5011909322 | Pension Mädchenkammer | hostel | да | 5 | 1.0 | — | — | park,playground | 7 | 4 | 39.8/36.8 | 37.5 |
| osm_node_540901489 | easyHotel Berlin | hotel | да | 5 | 1.0 | tertiary | tram | — | 7 | 23 | 64.2/39.9 | 63 |
| osm_node_540914067 | Hotel Casa Camper Berlin | hotel | да | 7 | 1.0 | tertiary | tram | park,playground | 19 | 5 | нет точек | — |
| osm_node_5528648741 | frederics | apartment | да | 5 | 0.9 | tertiary | tram | park,playground | 33 | 28 | 60.8/43.9 | 57.6 |
| osm_node_5656522306 | Lux 11 | hotel | да | 5 | 0.69 | tertiary | — | — | 15 | 21 | 66.7/43.1 | 66.5 |
| osm_node_60240143 | Radisson Collection Hotel Berlin | hotel | нет | — | — | — | — | park | 14 | 8 | нет точек | — |
| osm_node_66917101 | Hotel Neuer Fritz Berlin | hotel | да | 9 | 0.26 | secondary | tram | park | 30 | 9 | 62.3/42.7 | 57.8 |
| osm_node_66917107 | Meliá Berlin | hotel | да | 9 | 0.57 | secondary,tertiary | light_rail,rail,tram | park | 34 | 17 | 47.8/47.1 | 35.2 |
| osm_node_66917193 | NH Collection | hotel | да | — | 0.55 | secondary | light_rail,rail,tram | — | 46 | 17 | 75.9/52.5 | 60.8 |
| osm_node_691370720 | St Christopher's Inn Berlin - Alexanderplatz | hostel | да | 6 | 0.58 | tertiary | — | park,playground | 14 | 4 | 54.7/38.6 | 54.6 |
| osm_node_695646332 | Arcotel John F Berlin | hotel | да | 7 | 0.88 | tertiary | — | park | 26 | 6 | 60.4/40 | 60.4 |
| osm_node_858215944 | Gästehaus der Humboldt-Universität zu Berlin | guest_house | да | 5 | 0.69 | tertiary | — | park | 15 | 3 | 60.8/43.8 | 59 |
| osm_node_863727000 | Panorama Apartment Berlin City Centre | guest_house | да | 25 | 0.62 | tertiary | light_rail,rail,tram | park,playground | 18 | 5 | 71/48.1 | 54.2 |
| osm_node_877334123 | Wunderflats | hostel | да | 5 | 0.44 | — | tram | park,playground | 19 | 10 | 62.4/46.5 | 54.6 |
| osm_node_9157063993 | St. Christopher's Inn | hostel | да | 4 | 0.71 | — | — | park | 13 | 3 | 58.5/42.6 | 58.3 |
| osm_node_963196967 | martas Hotel Berlin-Mitte | hotel | да | 5 | 0.57 | — | — | playground | 12 | 11 | 47/39.7 | 46.1 |
| osm_way_105210648 | Hotel Amano | hotel | да | 5 | 0.96 | tertiary | tram | park,playground | 8 | 19 | 64.1/39.8 | 63 |
| osm_way_126128623 | monbijou hotel | hotel | да | 5 | 0.32 | tertiary | light_rail,rail,tram | park | 36 | 42 | 71.8/48.7 | 57.4 |
| osm_way_194079585 | Capri by Fraser Hotel | hotel | да | 7 | 1.0 | primary,tertiary | — | park,playground | 10 | 0 | нет точек | — |
| osm_way_23723125 | Park Inn by Radisson Berlin-Alexanderplatz | hotel | да | 3 | 0.45 | — | tram | — | 20 | 12 | нет точек | — |
| osm_way_23748095 | Motel One Berlin-Hackescher Markt | hotel | да | 7 | 0.8 | — | light_rail,rail,tram | — | 14 | 27 | 76.6/48.2 | 51.2 |
| osm_way_23853138 | Alexander Plaza | hotel | да | 5 | 0.88 | tertiary | tram | park,playground | 30 | 7 | 64.2/46.7 | 62.7 |
| osm_way_24531220 | Hotel MANI by AMANO | hotel | да | 7 | 0.4 | secondary | — | park | 10 | 15 | 60.5/39.3 | 60.4 |
| osm_way_272748506 | Hotel ZOE | hotel | да | 7 | 0.0 | — | light_rail,rail,tram | park | 38 | 32 | 60.9/52.4 | 46.3 |
| osm_way_305213424 | Numa | hotel | да | 7 | 0.95 | secondary | tram | park,playground | 16 | 17 | 63.3/39.7 | 63.1 |
| osm_way_39496774 | St Christopher's Berlin Alexanderplatz Hotel | hotel | да | 8 | 0.53 | — | tram | playground | 20 | 1 | нет точек | — |
| osm_way_558863058 | Motel One Berlin-Alexanderplatz | hotel | да | 18 | 0.47 | primary | light_rail,rail,tram | park,playground | 4 | 15 | 61/50.5 | 53.1 |
