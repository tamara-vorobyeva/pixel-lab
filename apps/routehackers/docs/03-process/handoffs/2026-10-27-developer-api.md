# Handoff — Developer, 27.10.2026: backend/api по search-api-contract.md

## Сделано
- `GET /health` → 200 `{"status": "ok"}`.
- `POST /api/search`: три случая (только `text` / только `criteria` / `criteria` + `text` → `interpret_correction`), `resolve_persona`, `apply_persona_defaults`, `ranking.search` → `ranking.page` (`limit`/`offset`) → `ranking.relaxations` → `explain.explain`. Поля ответа — по разделу 2: `parser, persona, persona_source, criteria, confirmed, not_confirmed, found, excluded, total, relaxations`. `price_is_demo: true` у каждого отеля, `weights` и `resolved` не сериализуются. Коды: 400 (нет ни `text`, ни `criteria`), 422 (неизвестный `key`, неизвестная `persona`).
- `GET /api/hotels/{id}/explain?persona=…&criteria=<JSON>`, `/questions`, `/report`, `/trace`. Неизвестный отель: 404 у `explain` и `report`; пустой список у `questions` и `trace`.
- Старт: `load_registry()`, `open_db()`, `load_prices()`, `get_llm()`, плюс отели и значения читаются в память один раз. Ошибка реестра валит старт. В логе: `LLM: off (no key) — rules` либо `LLM: on (<model>)`; ключ не пишется.
- `frontend/dist` раздаётся на `/` (после всех API-маршрутов). Если папки нет — API стартует, в логе предупреждение. Путь можно переопределить `FRONTEND_DIST`.
- CORS включается только при `CORS_ALLOW_ORIGINS=http://localhost:5173,…`.
- `make api` — uvicorn на 8080.

## Файлы
`backend/api/main.py` (новый), `backend/tests/test_api.py` (новый, 8 тестов), `backend/requirements.txt`, `Makefile`.
`make test`: 134 passed.

## Версии зависимостей (Python 3.14.5 локально)
`fastapi==0.162.0`, `uvicorn==0.54.0`, `httpx==0.28.1`.

## Расхождения и решения, которые нужно подтвердить
1. **`httpx` — новая зависимость сверх разрешённых.** `fastapi.testclient.TestClient` без неё не работает (тест из задания). Добавлена в `requirements.txt` с пометкой нужна; **нужно согласие PM**. Starlette предупреждает, что `httpx` в `TestClient` устарел в пользу `httpx2` — не меняла, это вне согласованного.
2. **`parser` при правке только `criteria`** (текст не разбирается): в контракте значение не определено. Отдаю режим, в котором работает сервер (`llm` при наличии ключа, иначе `rules`).
3. **Персона в режиме поправки.** Контракт: «если в новой фразе названа другая — сервер вернёт её». Реализовано так: персона из новой фразы побеждает персону запроса (`persona_source: "query"`); иначе — персона запроса. В остальных случаях — `resolve_persona` без изменений (запрос → слова → «Соло»).
4. **`/explain` для отеля, не прошедшего этап A** по переданным `criteria`: объяснение всё равно строится (отсев не проверяется). Контракт этого не оговаривает.
5. Лишние поля в `HotelRank` JSON: `over_budget`, `budget` (раздел 2.1а контракта их требует, в примере раздела 2.2 они не показаны).
6. Точка запуска без Docker: `python -m uvicorn backend.api.main:app`. Эндпойнты объявлены `async def` намеренно: SQLite-соединение создаётся в потоке старта, из пула потоков им пользоваться нельзя.

## Открытые вопросы
- Согласовать `httpx` (п. 1).
- Dockerfile, `docker-compose.yml`, `.env.example`, README, `/health` в compose — не входили в задачу.

## Строки бэклога (TSV; ID присвоит PM)
Колонки: ID, Задача, Требование, Критерий, Приоритет, Роль, Статус, Оценка ч, Зависит от, Критпуть, Обновлено, Заметки
```
(новая)	Сделать backend/api по search-api-contract.md (search, explain, questions, report, trace, health)	сдача	К6, К3	Must	Developer	Готово		B-11	да	2026-10-27	test_api.py: 8 тестов, make test 134 passed; ждёт проверки QA
(новая)	Согласовать httpx в requirements (нужна для TestClient)	процесс	К6	Must	PM	Не начато			нет	2026-10-27	см. handoff, п. 1
(новая)	Dockerfile multi-stage + compose + .env.example (подключить backend/api и frontend/dist)	сдача	Допуск, К6	Must	Developer	Не начато			да	2026-10-27	следующий шаг после API
```
