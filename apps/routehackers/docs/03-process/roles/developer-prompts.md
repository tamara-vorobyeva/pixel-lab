# Промпты для чатов Developer (27.10.2026)

Один чат — одна задача, по порядку: 1 → 2 → 3. Задача 4 — по остатку времени. Каждый промпт вставляется целиком: общая часть уже включена.

**Модель для каждого чата** (выбор — по скорости и расходу токенов при сроке до утра 29.10):

| Задача | Модель | Почему |
|---|---|---|
| 1 — API | Sonnet 5.5 | Проводка по готовому подробному контракту: много кода, мало архитектурных решений. Opus — только если Sonnet дважды разошёлся с контрактом |
| 2 — Docker | Sonnet 5.5 | Нужны итерации «собрал → ошибка → поправил»; Haiku хуже справляется с отладкой многоэтапной сборки |
| 3 — README | Sonnet 5.5 | Текст на русском со сверкой цифр по eval/ и data/; ошибка в фактах бьёт по К2 и К7 |
| 4 — Расширяемость | Haiku 5.5 | Один YAML по образцу соседних файлов и прогон готовых команд; если застрянет — Sonnet 5.5 |

Opus 5.5 и Fable 5.1 для задач Developer не нужны: решения уже приняты в контракте, дорогое рассуждение не окупается.

Решение PM 27.10.2026: разрешены `fastapi` и `uvicorn` с фиксированными версиями (предлагается записать в `CLAUDE.md` как R-63).

---

## Задача 1 — API (B-11, B-03: скелет backend и `/health`)

```
Роль: Developer.
Прочитай CLAUDE.md (разделы 1–8, 10) и docs/02-architecture/search-api-contract.md целиком — это твоё ТЗ.
Правила: делай только эту задачу. PM разрешил fastapi и uvicorn — добавь их в backend/requirements.txt
с фиксированными версиями (последние стабильные, совместимые с Python 3.12 и pydantic 2.14.1); других
новых зависимостей нет. Не трогай frontend/src — там незакоммиченная работа UI developer. Логику поиска
не переписывай: все функции уже есть в backend/search/* и backend/agents/query_interpreter.py, твоя
работа — проводка. Не выдумывай поля: только то, что в контракте. Если контракт расходится с кодом —
остановись и опиши расхождение. Логи через logging, не print.
Отвечай пользователю всегда на русском. Time matters: не трать время на то, чего можно избежать.

Задача: backend/api/ по search-api-contract.md.
1. backend/api/main.py — FastAPI-приложение. На старте один раз: load_registry(), open_db(),
   load_prices(), get_llm() (раздел 5, п. 2, 5, 6). Ошибка реестра валит старт.
2. GET /health → 200 {"status": "ok"} (CLAUDE.md, раздел 2).
3. POST /api/search — разделы 2, 2.1, 2.1а, 2.2: три случая (только text / только criteria /
   criteria + text → interpret_correction), resolve_persona, apply_persona_defaults, ranking.search,
   ranking.page (limit/offset), ranking.relaxations, explain.explain; поля parser, persona,
   persona_source, criteria, confirmed, not_confirmed, found, excluded, total, relaxations;
   price_is_demo: true у каждого отеля; weights и resolved не сериализовать. Коды 400/422.
4. GET /api/hotels/{hotel_id}/explain — раздел 3. GET /api/hotels/{hotel_id}/questions — 3а.
   GET /api/hotels/{hotel_id}/report и /trace — 3б.
5. Раздача frontend/dist статикой на / (если папки нет — API всё равно стартует, в лог предупреждение).
   CORS — только при переменной окружения для разработки (CLAUDE.md, раздел 8).
6. Режим LLM (раздел 5, п. 6): без трёх переменных LLM_* — правила, в логе «LLM: off (no key) — rules»;
   ключ в лог не пишется.
7. Make-цель запуска для разработки: make api (uvicorn на 8080).
Проверка: backend/tests/test_api.py через fastapi TestClient — /health; поиск текстом без ключа LLM
(parser == "rules"); поиск только criteria; поправка (criteria + text меняет только бюджет);
limit/offset без пересечений; 404 и пустые списки для неизвестного hotel_id; 422 на неизвестный key.
make test проходит целиком.
В конце: handoff в docs/03-process/handoffs/2026-10-27-developer-api.md (что сделано, файлы,
версии зависимостей, расхождения с контрактом, открытые вопросы) и строки бэклога в TSV.
Коммит — только свои файлы, после моего согласия.
```

---

## Задача 2 — Docker, Compose, `.env.example`, Makefile (B-13)

```
Роль: Developer.
Прочитай CLAUDE.md (разделы 2, 5, 8) и handoff docs/03-process/handoffs/2026-10-27-developer-api.md.
Правила: делай только эту задачу. Новых зависимостей нет (fastapi и uvicorn уже разрешены PM).
Не трогай frontend/src и логику backend. Версии образов фиксированные, не latest.
Отвечай пользователю всегда на русском. Time matters.

Задача: запуск по условиям организатора — git clone → cp .env.example .env → docker compose up --build
→ http://localhost:8080. Файлы Dockerfile и docker-compose.yml в корне сейчас пустые.
1. Dockerfile, multi-stage:
   - стадия node (точная версия): npm ci и npm run build в frontend/ → frontend/dist;
   - рантайм python:3.12-slim (точная версия): весь backend/requirements.txt кроме pytest
     (реестр импортирует backend/tools → shapely, pyproj, osmium), код backend/, registry/,
     data/demo.sqlite, data/demo_prices.yaml, frontend/dist; без node и dev-инструментов;
   - непривилегированный пользователь; PYTHONUTF8=1; порт 8080; логи в stdout;
   - в рантайме только POSIX sh, без bash.
2. docker-compose.yml: сервис app, ports 8080:8080, env_file .env, healthcheck на /health
   (без curl, если его нет в образе — python -c или wget из образа), restart. Если сборка на Apple
   Silicon — platform: linux/amd64 (раздел 2).
3. .env.example: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL пустые с комментарием «необязательно: без ключа
   работают правила»; остальные переменные приложения с умолчаниями. Реальных секретов нет.
4. .dockerignore: node_modules, data/raw, .env, eval/ и прочее, что не нужно в образе.
5. Makefile: дописать цели up, down, seed (seed — что делает и зачем; демо-данные уже в репо,
   поэтому seed не требует сети), logs. Цели ML engineer не менять.
Проверка: docker compose up --build с нуля; время сборки записать; /health → 200; / отдаёт фронтенд;
POST /api/search отвечает; docker compose ps показывает healthy; процесс не root (docker compose exec
app id); docker compose logs app читаемые. Размер образа записать.
В конце: handoff в docs/03-process/handoffs/2026-10-27-developer-docker.md и строки бэклога в TSV.
Коммит — только свои файлы, после моего согласия.
```

---

## Задача 3 — README по шаблону организатора (B-14, B-50, B-38, B-53)

```
Роль: Developer.
Прочитай CLAUDE.md (разделы 1–3, 8, 10), docs/00-organizer/ (шаблон README и технические требования),
handoff'ы docs/03-process/handoffs/2026-10-27-developer-*.md, eval/collect-summary.md, eval/metrics.md,
data/demo_prices.yaml (поле rule), docs/02-architecture/search-api-contract.md (раздел 5, п. 7).
Правила: только README.md в корне (и docs/README.md, если нужна строка оглавления). Цифры — только из
файлов eval/ и data/, не оценивать. Чего нет в источниках — «уточняется», не выдумывать.
Ссылку на видео оставить плейсхолдером «[ссылка будет добавлена]» — видео записывает PM.
Отвечай пользователю всегда на русском. Time matters.

Задача: README по шаблону организатора:
1. Описание, ссылка на видео, быстрый старт (ровно 4 команды из раздела 2), зависимости и переменные
   окружения с умолчаниями, сидирование, маршруты (/, /health, /api/*; тестовых учётных данных нет —
   так и написать).
2. «Режим LLM» (B-53): как включить, что делает LLM, чего не делает, откат на правила.
3. «Данные и их происхождение» (B-32, B-50): что собрано и откуда (OSM, шумовая карта Берлина, VBB GTFS),
   что имитация (ответы отельера), что демо (цены — правило из demo_prices.yaml, R-49), демо-сценарии
   (R-26, R-47); доля вопросов отельеру с разбивкой по характеристикам (R-38).
4. «Метрики» (R-60): 66 из 70, ориентир, не статистика.
5. «Ограничения» (B-14 заметки, R-30, R-62): замечание про цену из CLAUDE.md, раздел 3; относительные
   шкалы P10/P90; шум по OSM — модель; формулировка про ges_n из R-62; лицензия VBB GTFS уточняется.
6. «Данные и приватность» (B-38): что уходит во внешнюю LLM (только при заданном ключе); голос
   распознаёт браузер (Web Speech API); что хранится в браузере.
7. Атрибуция: © участники OpenStreetMap (ODbL), данные Берлина (dl-de-zero-2.0), VBB GTFS.
Проверка: каждая команда из README выполнена на чистом клоне в отдельной папке; все ссылки на файлы
существуют.
В конце: handoff в docs/03-process/handoffs/2026-10-27-developer-readme.md и строки бэклога в TSV.
Коммит — только свои файлы, после моего согласия.
```

---

## Задача 4 (по остатку времени) — демонстрация расширяемости (B-15)

```
Роль: Developer.
Прочитай CLAUDE.md (разделы 1, 6, 10) и docs/02-architecture/ml-engineer-guide.md (разделы 0, 2).
Правила: новая характеристика добавляется одним YAML без правки кода — если для этого нужна правка
кода, остановись и опиши, что мешает. Не меняй существующие YAML и данные в git.
Отвечай пользователю всегда на русском. Time matters.

Задача: показать обязательную задачу 4 организатора («новую характеристику можно добавить описанием»).
1. Новый файл registry/characteristics/<key>.yaml для характеристики, которую считает уже
   существующий инструмент osm_features_in_radius (например, аптека или супермаркет рядом;
   выбери то, что не дублирует фильтры Островка, CLAUDE.md, раздел 3). Значения — только из OSM.
2. Проверить: загрузчик реестра принимает файл; make collect (сырые данные лежат локально в data/raw)
   считает значение; поиск по синониму находит характеристику.
3. Записать шаги для видео в docs/01-product/demo-script.md (раздел «Расширяемость»), не трогая
   остальной текст. Решение, оставлять ли характеристику в данных к сдаче, — за PM.
В конце: handoff в docs/03-process/handoffs/2026-10-27-developer-extensibility.md.
```

---

**Не для чата (действия PM):** перенос в репозиторий организации (B-03), перевыпуск ключа NVIDIA до push (B-35), тег `submission` после приёмки QA (B-21).
