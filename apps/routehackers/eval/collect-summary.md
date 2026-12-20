# Сборка demo.sqlite (`make collect`)

Сгенерировано `backend/pipeline/collect.py` 2026-10-26. Отелей: 56. Ответы отельеров — имитация (пишут Analyst и PM, D-14).

## Статусы текущих значений

| key | confirmed | inferred | conflict | unknown |
|---|---|---|---|---|
| business_nearby | 56 | 0 | 0 | 0 |
| food_nearby | 17 | 39 | 0 | 0 |
| green_nearby | 56 | 0 | 0 | 0 |
| kids_infra_nearby | 56 | 0 | 0 | 0 |
| quiet_night | 349 | 4 | 34 | 0 |
| room_exposure | 377 | 0 | 0 | 16 |
| soundproofing | 12 | 0 | 0 | 47 |
| transit_frequency | 56 | 0 | 0 | 0 |

## Вопросы отельерам (R-15)

- Спросили 51 из 56 отелей (91%); ответ есть у 9 (профили только у ключевой десятки).
- Ключевая десятка без вопроса: Pension Mädchenkammer.
- Отелей, где `unknown` закрыт ответом отельера: 9.

### По характеристикам

Высокая доля вопросов у характеристики без открытого источника — по замыслу: спросить отельера — единственный способ узнать значение. У характеристик с открытыми данными отельер только уточняет.

| key | Отелей со значением из открытых данных | Спросили | Повод | Ответ есть |
|---|---|---|---|---|
| business_nearby | 56 из 56 | 0 | — | 0 |
| food_nearby | 56 из 56 | 0 | — | 0 |
| green_nearby | 56 из 56 | 0 | — | 0 |
| kids_infra_nearby | 56 из 56 | 0 | — | 0 |
| quiet_night | 56 из 56 | 51 | conflict 10, low_confidence 1, risk_check 40 | 9 |
| room_exposure | 54 из 56 | 51 | risk_check 41, unknown 10 | 9 |
| soundproofing | 0 из 56 | 51 | unknown 51 | 9 |
| transit_frequency | 56 из 56 | 0 | — | 0 |

## Конфликты (не усредняются, оба значения хранятся)

| Отель | key | Сторона | Метод | Балл | Цитата отельера |
|---|---|---|---|---|---|
| Schoenhouse by limehome | quiet_night | f2 | computed_geo | 0.576 | Во дворе ночью тихо, в «Апартаментах с балконом» не слышно ничего, даже на нижних этажах. |
| Schoenhouse by limehome | quiet_night | f2 | open_data | 0.988 | Во дворе ночью тихо, в «Апартаментах с балконом» не слышно ничего, даже на нижних этажах. |
| Schoenhouse by limehome | quiet_night | f3 | computed_geo | 0.56 | Во дворе ночью тихо, в «Апартаментах с балконом» не слышно ничего, даже на нижних этажах. |
| Schoenhouse by limehome | quiet_night | f3 | open_data | 0.992 | Во дворе ночью тихо, в «Апартаментах с балконом» не слышно ничего, даже на нижних этажах. |
| AMANO Home | quiet_night | f3 | computed_geo | 0.496 | — |
| AMANO Home | quiet_night | f3 | open_data | 0.964 | — |
| AMANO Home | quiet_night | f4 | computed_geo | 0.284 | — |
| AMANO Home | quiet_night | f4 | open_data | 0.704 | — |
| The Circus Apartments | quiet_night | f5 | computed_geo | 0.472 | — |
| The Circus Apartments | quiet_night | f5 | open_data | 0.916 | — |
| limehome | quiet_night | f1 | computed_geo | 0.444 | — |
| limehome | quiet_night | f1 | open_data | 0.924 | — |
| Calma Berlin Mitte | quiet_night | отель | computed_geo | 0.268 | — |
| Calma Berlin Mitte | quiet_night | отель | open_data | 0.94 | — |
| Flower's Boardinghause | quiet_night | f1 | computed_geo | 0.372 | — |
| Flower's Boardinghause | quiet_night | f1 | open_data | 0.92 | — |
| Flower's Boardinghause | quiet_night | f2 | computed_geo | 0.2 | — |
| Flower's Boardinghause | quiet_night | f2 | open_data | 0.608 | — |
| Nikolai Residence | quiet_night | f2 | computed_geo | 0.9 | — |
| Nikolai Residence | quiet_night | f2 | open_data | 0.488 | — |
| St Christopher's Inn Berlin - Alexanderplatz | quiet_night | f9 | computed_geo | 0.328 | — |
| St Christopher's Inn Berlin - Alexanderplatz | quiet_night | f9 | open_data | 0.74 | — |
| Panorama Apartment Berlin City Centre | quiet_night | f10 | computed_geo | 0.644 | — |
| Panorama Apartment Berlin City Centre | quiet_night | f10 | open_data | 0.0 | — |
| Panorama Apartment Berlin City Centre | quiet_night | f11 | computed_geo | 0.84 | — |
| Panorama Apartment Berlin City Centre | quiet_night | f11 | open_data | 0.068 | — |
| Panorama Apartment Berlin City Centre | quiet_night | f13 | computed_geo | 0.688 | — |
| Panorama Apartment Berlin City Centre | quiet_night | f13 | open_data | 0.0 | — |
| Numa | quiet_night | f1 | computed_geo | 0.32 | — |
| Numa | quiet_night | f1 | open_data | 0.876 | — |
| Numa | quiet_night | f2 | computed_geo | 0.028 | — |
| Numa | quiet_night | f2 | open_data | 0.56 | — |
| Numa | quiet_night | f6 | computed_geo | 0.544 | — |
| Numa | quiet_night | f6 | open_data | 0.976 | — |
