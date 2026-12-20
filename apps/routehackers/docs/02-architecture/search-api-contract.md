# Контракт API поиска (`/api/search`, `/api/hotels/{id}/explain`)

Версия 26.10.2026. Автор: Developer (сессия «спецификация API поиска»). Статус: **предложение — ждёт подтверждения PM** по открытым вопросам в конце документа; сам контракт (формы JSON) можно начинать реализовывать.

Назначение: описать, как `backend/search/*` (сделано сессией ML engineer 26.10.2026) ложится на HTTP API, чтобы Developer сделал эндпойнты в `backend/api/` (сейчас пустая папка), а UI developer перевёл фронтенд-прототип (`apps/app-hackathon-ai-voice`, физически удалён, код — в git-истории, коммит `ac39138`) на реальные данные. Не описывает `/health` (раздел 2 `CLAUDE.md`) и не меняет контракты раздела 6 `CLAUDE.md` — это проекция существующих контрактов на HTTP, а не новый контракт данных.

Источники: `CLAUDE.md` разделы 1, 3, 6, 7; `docs/02-architecture/ml-engineer-guide.md` разделы 9, 9а; код `backend/agents/query_interpreter.py`, `backend/search/ranking.py`, `backend/search/explain.py`, `backend/search/store.py`, `backend/agents/validator.py`; тесты `backend/tests/test_search.py`; демо-отчёт `eval/search-demo.md`; старый фронтенд `git show ac39138:frontend/src/domain/types.ts`, `.../HotelCard/EvidenceRow.tsx`.

---

## 1. Что меняется относительно старого фронтенда

Старый прототип (`ac39138`) работал на 48 вымышленных отелях с закрытым списком из 11 критериев (`CriterionKind`) и собственными типами `Evidence`/`Provenance`/`ConflictInfo`. Новый backend даёт открытый реестр характеристик и контракты `CLAUDE.md` раздела 6. Таблица — что из старых типов (`frontend/src/domain/types.ts`) остаётся, что переименовано, что убрано.

| Старый тип (прототип) | Новый эквивалент | Что изменилось |
|---|---|---|
| `Criterion.kind` — закрытый enum из 11 значений (`city, dates, guests, area, quiet, budget, docs, wifi, breakfast, kids, pets`) | `SearchCriterion.key` — ключ характеристики из `registry/characteristics/*.yaml` (8 в MVP: `quiet_night, room_exposure, soundproofing, transit_frequency, food_nearby, kids_infra_nearby, business_nearby, green_nearby`) или базовый (`accommodation_type, budget, dates, guests`) | закрытый enum заменён открытым реестром (обяз. 4 организатора). `city` убран — зона фиксирована (Берлин, круг 1 км). `docs`, `wifi`, `breakfast`, `pets` исключены как дубли фильтров Островка (`CLAUDE.md` R-11). `area` («макс. минут пешком») — аналога в MVP нет, в разделе «Open Issues» ниже |
| `Criterion.importance: 'must' \| 'wish' \| 'assumed'` | `SearchCriterion.importance: 'required' \| 'preferred' \| 'default'` | переименование 1:1: `must→required`, `wish→preferred`, `assumed→default` |
| `Criterion.value` / `nights` / `hint` / `heard` | `SearchCriterion.value` (структурированный: `dates.value = {from, nights}`), `source_text` | `heard` → `source_text`. `nights` ушёл внутрь `value` у `dates`. `hint` (пояснение к умолчанию) поглощён `source_text` default-критерия, например `"умолчание персоны: nearest_weekend"` |
| `Evidence.level: 'fact' \| 'inferred' \| 'unknown' \| 'conflict'` | `ExplanationLine.status: 'confirmed' \| 'inferred' \| 'unknown' \| 'conflict'` | переименование 1:1: `fact→confirmed` |
| `Evidence.ok` (булев «подходит критерию») | нет прямого поля | `Explanation.coverage` («подходит по N из M», D-27, R-51) |
| `Evidence.provenance: {label, method, date, validUntil, confidence, basis, demo}` | текст `ExplanationLine.text` (уже готовая русская фраза со словом уверенности и именем источника) + `ExplanationLine.ref[]` (`{hotel_id, key, scope_ref, source, retrieved_at}`) | провенанс не отдаётся отдельным структурированным объектом — он вплетён в готовый текст. `ref` даёт `source` (id источника) и `retrieved_at`, но не `method`, не `valid_until`, не слово уверенности отдельным полем. Если UI developer хочет показывать это в попапе отдельными строками (как в старом `EvidenceDetails`), а не парсить готовый текст — нужно решение PM, расширять `ref` или нет (D-28) |
| `Evidence.conflict: ConflictInfo` (`calc`/`hotelier`/`question`/`answer`/`result`) | `status='conflict'`, `text` содержит оба значения методов (`"источники расходятся (open_data: …; computed_geo: …)"`) | вопрос-ответ отельера не приходит отдельным объектом в `Explanation`. Таблица `hotelier_questions` есть в БД (`ml-engineer-guide.md` раздел 3), но в API сейчас не читается — см. D-29 |
| `Clarification` (до 3 уточнений: `budget` / `purpose` / `priority`, с вариантами) | нет аналога | режим уточнения не реализован; ближайшее по смыслу — режим «поправка» из раздела 9а guide, тоже не реализован (D-30) |
| `Hotel.stars/rating/reviews/wifi/docs/breakfast/kids/pets/gym/desk/vibe/adultsOnly` | нет | поля демо-прототипа на вымышленных отелях; у реальных отелей из OSM их нет и не будет. `kids` заменяется характеристикой `kids_infra_nearby` (окружение, не факт отеля) |
| `Hotel.priceFrom/priceTo` | `HotelRank.price_from/price_to/price_known` | 1:1 плюс явный флаг «цена неизвестна» (R-44); цена — демо-данные (`CLAUDE.md` раздел 3, R-05) |
| `Relaxation` («сколько найдётся при ослаблении критерия») | нет, только общий `SearchResult.excluded: int` | не реализовано (раздел 9а guide, п. 1.3) — см. D-31 |
| `SearchResponse.strictCount` («сколько прошло жёсткие отборы») | `SearchResult.excluded` («сколько **отсеяно** на этапе A») | **смена знака**: `strictCount` считал прошедших, `excluded` считает отсеянных. UI developer должен пересчитать (`всего − excluded`), а не подставлять `excluded` туда, где было `strictCount` |
| `RankedHotel.facts[]` (ровно 3 персональных факта) | `Explanation.matches[]` без ограничения числа | ограничение «3 факта на карточку» — решение UI, не контракта; `matches` отдаёт строки по правилу R-51 (`confirmed`/`inferred`, нормированный балл ≥ 0,5, набор ключей как у `coverage`/`columns`; `conflict` и `unknown` — не в `matches`), UI сам выбирает, сколько показать на лицевой стороне |

---

## 2. `POST /api/search`

### Запрос

```json
{
  "text": "Хочу тихий номер недалеко от метро, до 15000 руб, на выходные, обязательно хостел",
  "persona": null,
  "now": null,
  "limit": 5,
  "offset": 0
}
```

- `limit`, `offset` [R-56] — какую часть упорядоченного списка вернуть (`ranking.page`). Список один: сначала все «Подтверждено», затем все «Не подтверждено», порядок как в разделе 2.2. `limit` — сколько отелей вернуть (по умолчанию `null` — все), `offset` — сколько пропустить от начала (по умолчанию 0). Сценарий интерфейса: «Созвездие» — `limit: 5, offset: 0`; кнопка «Просмотреть другие отели, подходящие под ваш запрос» — `offset: 5` без `limit` (все остальные). Тот же запрос с теми же `criteria` всегда даёт тот же порядок, поэтому страницы не пересекаются. Избранное и сравнение хранятся на стороне UI по `hotel_id`.
- `text` — свободный текст (голос или ввод); обязателен, если `criteria` не передан.
- `criteria` — текущий список критериев (форма — раздел 2.1). Один из трёх случаев [D-30, R-54]:
  1. только `criteria` — правка плашки (важность, значение): сервер берёт список как есть, текст не разбирается;
  2. `criteria` + `text` — **поправка**: сервер разбирает `text` и вызывает `query_interpreter.interpret_correction(text, criteria, reg)`. Названный в новой фразе критерий заменяет старый с тем же `key` на том же месте, новый ключ добавляется, остальные критерии (и важность, выставленная пользователем) не меняются. Новая фраза без критериев ничего не меняет. Примеры: «а теперь до 12000» меняет только бюджет, «и рядом парк» добавляет `green_nearby`, «на двоих» меняет гостей. Персона берётся из `persona` запроса; если в новой фразе названа другая — сервер вернёт её в ответе;
  3. только `text` — новый поиск.
  Во всех случаях ответ тот же (раздел «Ответ»), `criteria` в нём — итоговый список. UI не начинает поиск заново: он показывает тот же экран с обновлёнными плашками и выдачей. Не реализовано: удаление критерия фразой («метро неважно») и относительные правки («подешевле») — для них нужно число от PM; удалить критерий можно крестиком на плашке (случай 1).
- `persona` — `"business" | "family" | "solo" | null` [D-32, R-58]. Выбирается по `query_interpreter.resolve_persona`: персона из запроса UI (переключатель в шапке) важнее всего; если `null` — персона, определённая по словам запроса; если и её нет — `"solo"` (`DEFAULT_PERSONA`). Ошибки нет. Ответ содержит `persona` и `persona_source`: `request | query | default`, чтобы UI показал «Ищем для: Соло» и дал переключить. Умолчание в интерфейсе — тоже «Соло» (UI developer меняет `initialState.persona` с `business` на `solo`).
- `now` — ISO-дата, только для тестов/демо (фиксирует «сегодня» для разбора дат); в проде не передаётся, берётся серверное время.

### 2.1. Форма `SearchCriterion` в JSON

Прямое отражение dataclass `backend/agents/query_interpreter.py:SearchCriterion`:

```json
{ "key": "quiet_night", "value": true, "importance": "preferred", "source_text": "тихий" }
```

```json
{ "key": "accommodation_type", "value": ["hostel"], "importance": "required", "source_text": "обязательно хостел" }
```

```json
{ "key": "accommodation_type", "value": [{"exclude": ["hostel"]}], "importance": "required", "source_text": "не хостел" }
```

```json
{ "key": "budget", "value": 15000, "importance": "required", "source_text": "до 15000 руб" }
```

```json
{ "key": "dates", "value": {"from": "2026-10-31", "nights": 1}, "importance": "preferred", "source_text": "на выходные" }
```

```json
{ "key": "guests", "value": 2, "importance": "default", "source_text": "умолчание персоны" }
```

`key` — характеристика из реестра (8 в MVP) или одна из `accommodation_type | budget | dates | guests`. У характеристик реестра `value` сейчас всегда `true` (упоминание в речи; разбор по значению, например «тихий ТОЧНО ночью, не днём», не реализован — `query_interpreter.py` комментирует это явно).

### Ответ

```json
{
  "parser": "rules",
  "persona": "solo",
  "persona_source": "query",
  "criteria": [
    {"key": "accommodation_type", "value": ["hostel"], "importance": "required", "source_text": "обязательно хостел"},
    {"key": "budget", "value": 15000, "importance": "required", "source_text": "до 15000 руб"},
    {"key": "dates", "value": {"from": "2026-10-31", "nights": 1}, "importance": "preferred", "source_text": "на выходные"},
    {"key": "quiet_night", "value": true, "importance": "preferred", "source_text": "тихий"},
    {"key": "transit_frequency", "value": true, "importance": "preferred", "source_text": "метро"},
    {"key": "guests", "value": 1, "importance": "default", "source_text": "умолчание персоны: nearest_weekend"}
  ],
  "confirmed": [ /* HotelRank[], раздел 2.2 */ ],
  "not_confirmed": [ /* HotelRank[], та же форма, confirmed=false */ ],
  "found": 40,
  "excluded": 0,
  "total": 56,
  "relaxations": [
    {"key": "budget", "found_now": 3, "found_if_relaxed": 12, "action": "make_preferred"}
  ]
}
```

- `parser`: `"llm" | "rules"` — какой режим сработал (`InterpretResult.parser`); показывать в демо для К1 (агентность), не обязательно пользователю.
- `criteria`: разобранные критерии **включая** умолчания персоны (`apply_persona_defaults`), чтобы UI мог отрисовать все плашки, не вызывая разбор дважды.
- `confirmed` / `not_confirmed`: отели **только запрошенной страницы** (`limit`/`offset`), разложенные по группам; `found` — сколько отелей прошло отбор всего (`len(confirmed) + len(not_confirmed)` без страницы), чтобы UI знал, есть ли «другие отели» (`found > offset + limit`). См. 2.2. Порядок — как отдаёт `ranking.search` (по убыванию `score`, при равенстве — дешевле выше).
- `excluded`: сколько отелей отсеяно на этапе A (`SearchResult.excluded`) — **не** число прошедших (см. таблицу раздела 1).
- `total`: `len(confirmed) + len(not_confirmed) + excluded` — считается в API-слое, в `SearchResult` сейчас нет; добавить при сборке ответа, не в `ranking.py` (там нет доступа к общему числу отелей зоны без лишнего параметра).
- `relaxations` [D-31, R-55]: для каждого жёсткого критерия (обязательная характеристика, обязательный бюджет, тип размещения) — сколько отелей покажет поиск, если ослабить **только его**: `ranking.relaxations()`. `action`: `make_preferred` — тот же клик по плашке (R-50); `remove` — у типа размещения важности нет, его можно только убрать. UI показывает подсказку у плашки: «без этого условия найдётся 12». Желательные критерии в список не входят. Стоимость — один дополнительный поиск на жёсткий критерий, на 56 отелях это миллисекунды.

### 2.1а. Переключатель «обязательно / желательно» на плашке [решение PM, 27.10.2026]

Каждая характеристика, которую разобрал `query_interpreter`, **обязательно появляется на плашке** с текущей важностью, и пользователь меняет её **одним кликом**: `required` ↔ `preferred`.

- Без LLM важность задаётся словами-усилителями: обязательно, точно, строго, непременно, никак не, без вариантов, нужно, нужен, нужна, нужны, необходимо, необходим(а, ы), требуется, главное, маст, must. Усилитель действует только в своей части фразы: части разделяются знаками препинания и союзами «и», «а», «но», «или», а слово может стоять до синонима или после него. «Не обязательно» и «не нужно» усилителем не считаются. При сомнении ставится `preferred`. Ошибка в сторону `required` отсекает отели на этапе A, поэтому переключатель на плашке и есть способ её исправить.
- Как работает клик: UI меняет `importance` у этого критерия и повторно вызывает `POST /api/search` с полем `criteria` (весь текущий список, текст повторно не разбирается). Сервер берёт критерии как есть.
- Различие видно не только по цвету (правила UI в CLAUDE.md, раздел 7): у обязательного критерия есть иконка или подпись «обязательно».
- Переключатель есть у характеристик реестра и у `budget` [R-50]. Бюджет, разобранный из текста или голоса (голос сначала распознаётся в текст, разбор один), по умолчанию `required`.
  - `required`: отель дороже бюджета отсекается на этапе A (как раньше).
  - `preferred`: переключение на плашке считается явным согласием пользователя (CLAUDE.md, раздел 3: «без явного согласия не продвигаем»). Отели дороже бюджета не отсекаются, но идут **после всех отелей в бюджете**, независимо от балла. У каждого такого отеля в `HotelRank` есть `over_budget: true` и `budget`, а пометку «Дороже бюджета на X ₽ (Демо-данные)» интерфейс строит по `over_budget`, `budget` и `price_from` у цены; в `tradeoffs` строки бюджета нет (R-67), оба места заняты характеристиками.
  - Отель без цены в обоих режимах не отсекается (R-44).
- `accommodation_type` всегда жёсткий: на его плашке меняется значение, а не важность. У `dates` и `guests` переключателя нет: они на отбор не влияют.
- Подпись к `required`: «отсекает отели только при подтверждённом несоответствии; если данных нет — отель в блоке „Не подтверждено“» (R-28).

### 2.2. Форма одного элемента `confirmed`/`not_confirmed` (`HotelRank` + `Explanation`)

```json
{
  "hotel_id": "osm_node_11690717085",
  "name": "Schoenhouse Avenue by Limehome",
  "accommodation_type": "hotel",
  "score": 0.4925,
  "confirmed": true,
  "not_confirmed_keys": [],
  "price_from": 11000,
  "price_to": 14300,
  "price_known": true,
  "price_is_demo": true,
  "explanation": {
    "matches": [
      {
        "key": "quiet_night",
        "status": "confirmed",
        "text": "Тишина ночью: 1.0 (уверенность высокая, источник: Стратегические шумовые карты Берлина 2022 (Umweltatlas)); по стороне «сторона здания (двор)» — другие номера могут отличаться",
        "ref": [{"hotel_id": "osm_node_11690717085", "key": "quiet_night", "scope_ref": "osm_node_11690717085:f2", "source": "berlin_noise_2022", "retrieved_at": "2026-10-26"}]
      },
      {
        "key": "transit_frequency",
        "status": "confirmed",
        "text": "Транспорт ночью и частота рейсов: 26.8 trips/h (уверенность высокая, источник: VBB GTFS (Берлин–Бранденбург))",
        "ref": [{"hotel_id": "osm_node_11690717085", "key": "transit_frequency", "scope_ref": null, "source": "vbb_gtfs", "retrieved_at": "2026-10-26"}]
      }
    ],
    "tradeoffs": [
      {
        "key": "food_nearby",
        "status": "inferred",
        "text": "Еда и быт рядом: 7 places (уверенность средняя, источник: OpenStreetMap: выгрузка Geofabrik «Berlin») — слабая сторона",
        "ref": [{"hotel_id": "osm_node_11690717085", "key": "food_nearby", "scope_ref": null, "source": "osm_geofabrik", "retrieved_at": "2026-10-26", "method": "computed_geo", "valid_until": "2027-04-24", "confidence_word": "средняя", "confidence_basis": "..."}]
      }
    ],
    "not_matching": [],
    "coverage": {"matched": 3, "unconfirmed": 1, "total": 4, "basis": "query"},
    "columns": [
      {"key": "quiet_night", "title": "Тишина ночью", "status": "confirmed", "value_text": "1.0", "confidence_word": "высокая", "source": "Стратегические шумовые карты Берлина 2022 (Umweltatlas)", "scope": "южная сторона (двор)", "ref": [ /* как в matches */ ]},
      {"key": "food_nearby", "title": "Еда и быт рядом", "status": "unknown", "value_text": "неизвестно", "confidence_word": null, "source": null, "scope": null, "ref": []}
    ]
  }
}
```

- `hotel_id`, `name`, `accommodation_type`, `score`, `confirmed`, `not_confirmed_keys`, `price_from`, `price_to`, `price_known` — прямые поля `ranking.HotelRank`.
- `price_is_demo: true` — **всегда**, у всех отелей, без исключений (`CLAUDE.md` раздел 3: цены демонстрационные). Поле не существует в `HotelRank`, добавляется в API-слое как константа, а не как расчёт.
- `explanation` — результат `explain.explain(reg, rank, criteria)` сериализованный 1:1 (`matches`, `tradeoffs`, `not_matching` — списки `ExplanationLine`; `coverage` — счётчик «N из M»).
- `ref` каждой строки [D-28, R-52]: `hotel_id`, `key`, `scope_ref`, `source`, `retrieved_at`, `method`, `valid_until`, `confidence_word` (слово считает API, числа нет), `confidence_basis`.
- `explanation.columns` [R-57]: десктоп-вид «Созвездия» и избранного колонками. У всех отелей одного запроса одинаковый набор и порядок строк: сначала характеристики, названные пользователем, потом характеристики персоны по весу. Неизвестное значение тоже есть — `status: "unknown"`, `value_text: "неизвестно"` (маркер ○), поэтому строки выравниваются. Конфликт — `value_text` с обоими значениями. Отметки «лучший в строке» нет: это отдельный экран сравнения, бэклог B-52 (Could). Избранное: UI вызывает `GET /api/hotels/{id}/explain` с теми же `criteria` и `persona` для каждого сохранённого `hotel_id` — порядок строк совпадёт.
- `explanation.coverage` [D-27, R-51]: `{matched, unconfirmed, total, basis}`. `total` — характеристики, названные пользователем (только с `scoring`, без `room_exposure`, бюджета, дат и гостей); если пользователь ничего не назвал — характеристики персоны с весом > 0, `basis: "persona"`. `matched` — значение `confirmed`/`inferred` с нормированным баллом ≥ 0,5. `unconfirmed` — `unknown` или `conflict`: это не несоответствие, UI показывает отдельно («3 из 4, ещё 1 не подтверждено»). Остальное — подтверждённое несоответствие.
- `not_confirmed_keys` / `explanation.not_matching` — для блока «Не подтверждено» (R-28): `confirmed=false`, элемент идёт в список `not_confirmed`, и его `not_matching` называет характеристики и действие «спросить отель». API ничего не придумывает сверх текста, который уже формирует `explain.py`; «действие» — не интерактивная кнопка с реальным запросом к отельеру (это бы требовало `hotelier_questions`, см. D-29), а статичный текст.
- `weights` и `resolved` (внутренние поля `HotelRank`) **не сериализуются**: `resolved` содержит внутренние объекты `Resolved`/`CharacteristicValue`, которые уже выражены через `explanation`; отдавать их напрямую — дублирование и утечка внутренней формы. «Подходит по N из M» отдаётся полем `explanation.coverage` (D-27). Если нужны raw-данные для сравнения (доп. 2, пока не в объёме), это отдельное решение, не сериализация `resolved` целиком.

### Коды ошибок

- `400` — нет ни `text`, ни `criteria`. Неопределённая персона ошибкой не является: берётся «Соло» (R-58).
- `422` — `criteria[].key` не входит в реестр и не является базовым (`accommodation_type|budget|dates|guests`); `persona` не из `{business,family,solo}`.
- Без ключа LLM (`LLM_API_KEY` не задан) — **не ошибка**: `query_interpreter.interpret` работает на правилах, `parser` в ответе будет `"rules"` (`CLAUDE.md`, обяз. 5: система обязана работать без ключа).

---

## 3. `GET /api/hotels/{hotel_id}/explain`

Нужен, чтобы UI мог перестроить объяснение одного отеля без полного поиска — например, при переключении персоны на уже открытой карточке, или (в будущем, вне текущего объёма) для сравнения двух отелей (доп. 2, `CLAUDE.md` D-05 всё ещё открыт).

```
GET /api/hotels/osm_node_11690717085/explain?persona=family
```

Ответ — ровно форма `explanation` из раздела 2.2, без обёртки `HotelRank` (её можно получить отдельным легковесным эндпойнтом `GET /api/hotels/{hotel_id}`, если понадобится — вне текущего объёма, т.к. в коде сессии нет сериализации одного отеля без полного поиска).

- `persona` — обязательный query-параметр (`business|family|solo`); характеристика без веса персоны (`weight=0`), которую пользователь не назвал, не попадёт в `matches`/`tradeoffs`; названная пользователем попадёт в `matches`, если значение ≥ 0,5 (R-51, `explain.column_keys`).
- `criteria` (опционально) — список критериев пользователя в том же JSON, что и в `POST /api/search`, чтобы `not_matching` отражал именно обязательные критерии текущего запроса, а не был всегда пустым (сигнатура `explain(reg, rank, criteria=None, ...)` принимает их, но в коде текущей сессии `criteria` не используется внутри функции — см. `backend/search/explain.py`, параметр принят, но не влияет на вывод; `not_matching` строится из `rank.not_confirmed_keys`, который считается в `ranking.stage_a` до вызова `explain`). Поэтому для `/explain` в обход полного `/search` Developer обязан самостоятельно вызвать `ranking.stage_a` (или получить уже посчитанный `HotelRank` из кэша последнего поиска), а не ожидать, что `explain()` сам пересчитает `not_matching` по переданным `criteria`.
- `404` — хотя бы отель не найден в `data/demo.sqlite`.

---

### 3а. `GET /api/hotels/{hotel_id}/questions` [D-29, R-53]

Только чтение. Возвращает `store.load_questions(conn, hotel_id)`: список `{key, reason, question, asked_at, answer_text, answered_at, simulated}`. `reason` — `unknown | conflict | low_confidence | risk_check`. `answer_text` может быть `null`, если отельер не ответил. Ответы имитированного отельера (R-25, R-42): `simulated` всегда `true`, UI подписывает «ответ имитирован». Отправка ответов и кабинет отельера в этот эндпойнт не входят. Для блока «Не подтверждено» UI показывает вопросы и ответы по ключам из `explanation.not_matching`; неизвестный `hotel_id` — пустой список.

### 3б. `GET /api/hotels/{hotel_id}/report` и `GET /api/hotels/{hotel_id}/trace` [D-33, R-59]

Только чтение. Обе функции — в `backend/search/trace.py`.

- **`/report`** — короткий отчёт «как собирались данные» для ссылки «подробнее» в конце списка критериев: `trace.report_for_hotel(reg, conn, hotel_id, values)`. Формат: `{hotel_id, summary, characteristics[], hotelier}`.
  - `summary` — одна строка: сколько характеристик собрано, из скольких источников, сколько вопросов задано отельеру (и сколько с ответом, имитация), на скольких сторонах источники разошлись.
  - `characteristics[]` — на каждую характеристику: `key`, `title`, `steps[]` (готовые русские предложения: «Выбрали источник «…» (открытые данные)», «Запросили: шумовая карта Берлина — основное значение», «Запросили: оценка шума по OpenStreetMap — перекрёстная проверка», «Две оценки сравнили по сторонам здания: сошлись 5, разошлись 2 (значения не усредняли, спросили отельера)», «Ответ отельера сохранён как справка…»), `sources[]` (`id`, `name`, `url`), `retrieved_at`, `valid_until`.
  - `hotelier` — `steps[]` (например, «Причин спрашивать отельера не нашлось») и `questions[]` (вопрос, причина словами, ответ, `simulated: true`).
  - Предложения собираются по записанным шагам и реестру, не LLM и не переводом английских заметок агента. Шаг, который модуль не умеет описать, пропускается, а не додумывается.
- **`/trace`** — сырая трасса агента: `trace.load_trace(conn, hotel_id)`, список `{key, step, action, tool, input, output, decided, ts}` в порядке записи. Для демо и жюри (К1: «агент сам выбирает источники»), а не для обычного пользователя. `decided` — собственная английская пометка агента, передаётся как есть. Неизвестный `hotel_id` — пустой список.
- Клик по критерию в интерфейсе (источники данных) использует `ref` из `explanation` (раздел 2.2, R-52) и отдельного запроса не требует.

### 3в. `GET /api/characteristics`

Только чтение. Список `[{key, title}]` по реестру `registry/characteristics/*.yaml` в порядке загрузки. Больше полей нет: веса, `scoring` и методы наружу не отдаются. Нужен UI, чтобы брать названия характеристик из реестра, а не из своей копии (обяз. 4: новая характеристика = новый YAML, без правки фронтенда). Если запрос не удался, UI показывает ключ вместо названия.

## 4. Что из раздела 9а guide уже закрыто кодом сессии, а что остаётся в бэклоге

| Пункт раздела 9а | Статус |
|---|---|
| 1.1 Уверенность словом, не числом; `confidence_basis`; evidence | ✅ закрыто: `validator.confidence_word`, текст в `ExplanationLine.text`, `ref` |
| 1.2 Трасса шагов planner, пригодная для показа | ✅ `/report` и `/trace` (R-59); раньше: ⛔ не закрыто API: таблица `agent_trace` есть в БД (`ml-engineer-guide.md` раздел 3), но ни один модуль `backend/search/*` её не читает. Нужен отдельный эндпойнт — D-33 |
| 1.3 «Сколько найдётся» при ослаблении критерия | ✅ `ranking.relaxations`, поле `relaxations` (R-55) |
| 1.4 «Подходит по N из M критериев» | ✅ `Explanation.coverage` (R-51) |
| 3.1 Режим «поправка» (новая фраза заменяет критерий с тем же `key`) | ✅ `query_interpreter.interpret_correction` / `merge_criteria` (R-54); удаление и «подешевле» — нет |
| 3.2 `source_text` у каждого критерия | ✅ закрыто: поле есть у `SearchCriterion` |
| 3.3 Конкретное место в фразе не теряется | частично: `source_text` сохраняет фрагмент речи целиком, но конкретное место («рядом с Музейным островом») не становится отдельным структурированным критерием — такой характеристики нет в реестре MVP; если это нужно пользователю показать явно, нужна новая характеристика, не правка API |
| 3.4 Голос и текст одним конвейером | ✅ по конструкции: `interpret()` не различает источник текста — это ответственность UI (Web Speech API → строка → тот же `/api/search`) |
| 4.4 Меньше пяти отелей после этапа A | ✅ по конструкции: `search()` возвращает сколько есть, API ничего не достраивает и не обязан гарантировать минимум 5 — это ограничение демо-сценария (ключевая десятка + вся зона из 56 отелей), не контракта |
| Счётчики для UI (`excluded`, `total`) | ✅ закрыто в этом контракте (раздел 2) |

---

## 5. Минимальный план эндпойнтов для Developer

1. `backend/api/main.py` — FastAPI-приложение; CORS только для разработки (`CLAUDE.md` раздел 8, `ml-engineer-guide.md` раздел 14); раздача собранного `frontend/dist` статикой на `/` в проде (раздел 5 `CLAUDE.md` — один контейнер на 8080).
2. `backend/api/deps.py` — загрузка `Registry` (`backend/core/loader.load_registry()`), открытие `data/demo.sqlite` (`backend/search/store.open_db`), чтение `data/demo_prices.yaml` (`store.load_prices`) один раз при старте (данные небольшие, в памяти), а не на каждый запрос.
3. `backend/api/search.py`:
   - `POST /api/search` — если пришли `criteria` и `text`, вместо `interpret` вызывается `interpret_correction` (раздел 2); иначе вызывает `query_interpreter.interpret` → `query_interpreter.apply_persona_defaults` → `ranking.search` → `ranking.relaxations` → `explain.explain` для каждого элемента `confirmed`+`not_confirmed` → сериализация по разделу 2.
   - `GET /api/hotels/{hotel_id}/questions` — раздел 3а, одна строка: `store.load_questions`.
   - `GET /api/hotels/{hotel_id}/report` и `/trace` — раздел 3б: `trace.report_for_hotel` и `trace.load_trace`.
   - `GET /api/hotels/{hotel_id}/explain` — раздел 3; требует либо повторного прогона `stage_a`+`stage_b` для одного отеля, либо (эффективнее) кэша последнего `/api/search` по `session`/`request_id` — решение Developer, не часть контракта.
4. Сериализация dataclass → JSON: `SearchCriterion`, `HotelRank`, `Explanation`, `ExplanationLine` — простые `@dataclass`, подходит `dataclasses.asdict` с точечными правками (`price_is_demo`, исключение `weights`/`resolved` из `HotelRank`, разворот `explanation` вместо `resolved`). Pydantic-обёртки для ответа (не для внутренних модулей — там дань `CLAUDE.md` разделу 6 уже есть в `core/schemas.py`) — на решение Developer.
5. Ошибки реестра загрузки (`backend/core/loader.py` падает на невалидном YAML) — должны валить старт контейнера, а не всплывать как 500 на первый запрос: загрузка реестра — часть startup, не часть запроса.
6. **Режим LLM [B-11, решение PM 27.10.2026].** На старте вызвать `backend.agents.llm_client.get_llm()` один раз и хранить результат рядом с реестром. Передавать его в `query_interpreter.interpret(..., llm=...)` и `interpret_correction(..., llm=...)`. Без трёх переменных `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` `get_llm()` возвращает `None` — работают правила, это не ошибка. В лог на старте одна строка: `LLM: on (<model>)` или `LLM: off (no key) — rules`. Ключ в лог не пишется.
7. **Переключатель видно [B-53].** Поле `parser` (`llm` | `rules`) уже есть в ответе `POST /api/search`; UI показывает его подписью рядом с плашками: «Разбор запроса: правила» / «Разбор запроса: LLM». В `.env.example` три переменные пустые с комментарием «необязательно: без ключа работают правила». В README — раздел «Режим LLM»: как включить, что делает LLM (выбирает характеристики из реестра, порядок инструментов, разбор ответа отельера), чего не делает (не придумывает значения характеристик), откат на правила при любой ошибке.

---

## 6. Открытые вопросы для PM

Открытых вопросов нет. Закрыты решениями PM 27.10.2026: D-27 (R-51), D-28 (R-52), D-29 (R-53), D-30 (R-54), D-31 (R-55), D-32 (R-58), D-33 (R-59); попутно D-05 и D-19 (R-57).

---

## Handoff

**Сделано:** документ-спецификация `docs/02-architecture/search-api-contract.md` — контракт `POST /api/search` и `GET /api/hotels/{hotel_id}/explain`, сверка `SearchCriterion`/`Explanation` со старыми типами прототипа (`ac39138:frontend/src/domain/types.ts`), таблица «закрыто / в бэклоге» по разделу 9а guide, минимальный план эндпойнтов для `backend/api/` (сейчас пустая папка).

**Файл:** [docs/02-architecture/search-api-contract.md](../../docs/02-architecture/search-api-contract.md)

**Открытые вопросы для PM:** нет, D-27…D-33 закрыты (раздел 6).

**Не сделано (вне объёма роли Developer в этой сессии):** сам код эндпойнтов в `backend/api/` — это следующая сессия Developer, уже по этому контракту.
