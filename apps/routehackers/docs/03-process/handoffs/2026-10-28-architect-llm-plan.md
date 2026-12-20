# План подключения LLM (DeepSeek) — архитектор — 28.10.2026

Статус: план, утверждён PM 28.10.2026. Деплой в план не входит.
Разрешение PM (28.10.2026): в чатах этого плана роли читают из `CLAUDE.md` только разделы 1, 2, 6 и свой раздел 7, а не разделы 1–6.

## 1. Статус на 28.10.2026 (проверено по коду)

- LLM в коде вызывается в трёх местах, но жюри видит только одно: `query_interpreter` в `POST /api/search`. `planner` и `hotelier_agent` обращаются к LLM только в офлайн-сборке `make collect`; результат уже лежит в `data/demo.sqlite`.
- В `.env` три переменные `LLM_*` пустые; `secrets.env.age` ещё не создан; `.gitignore` настроен верно (`.env`, `.env.*`, `!.env.example`).
- Тесты режима LLM есть, но только на заглушке (MockLLM).
- Бэклог `backlog-2026-10-26.xlsx` отстаёт от кода: B-10, B-11, B-13 значатся «Не начато», хотя код есть. B-35 (отозвать ключ NVIDIA из чата) — «Не начато».

Дефекты, которые нужно закрыть до сдачи:

| # | Где | Что | Последствие |
|---|---|---|---|
| 1 | `frontend/src/api/client.ts:4` и `backend/agents/llm_client.py` | Тайм-аут фронтенда 30 с равен тайм-ауту LLM на сервере (30 с) | Если LLM тормозит, фронтенд обрывает запрос раньше, чем сервер перейдёт на правила: пользователь видит ошибку |
| 2 | `backend/api/main.py`, `async def search` | Внутри асинхронного обработчика блокирующий `urllib` | Пока ждём LLM, сервер не обслуживает другие запросы, включая `/health` |
| 3 | `llm_client.py`, блок `except` | Ловится `URLError`, но не обрыв соединения (`RemoteDisconnected`, `IncompleteRead`) | Вероятно, сбой сети даёт 500 вместо отката на правила |
| 4 | `README.md:88` | «провайдер не выбран… не проверялся» | Организатор требует указать в README провайдера и модель |

B-54 (пересобрать `demo.sqlite` с LLM) — рекомендация: до сдачи не делать. Меняет данные и может сдвинуть метрики (R-60), долго на медленном компьютере, даёт только шаг `plan_llm` в трассе; онлайн-разбор запроса от него не зависит.

## 2. Последовательность и чекпойнты

```
CP0 PM: ключи DeepSeek → CP1 ML engineer: клиент + smoke → CP2 Developer: API, README → CP3 QA: матрица → CP4 PM: secrets.env.age
                         └─ параллельно Developer п. 1 (main.py) ─┘
```
Оценка: 2,5–3 часа последовательно (оценка, не факт).

Медленный компьютер:
- код проверяется через `make test` и `make llm-check`, без Docker;
- Docker собирается один раз, у QA;
- после смены `.env` образ не пересобирать: `docker compose up -d --force-recreate`;
- не запускать две сборки одновременно из разных чатов;
- `make collect` не запускать.

## 3. Модели Claude

| Чат | Модель | Почему |
|---|---|---|
| ML engineer | Sonnet 5.5 | Обработка ошибок, тесты, небольшой скрипт |
| Developer | Sonnet 5.5 | Перенос вызова в поток, README |
| QA | Sonnet 5.5 (повторные прогоны — Haiku 5.5) | Разбор логов требует суждения |
| UI developer | Открывать только при дефекте от QA; Sonnet 5.5 | Код фронтенда менять не планируется |
| Правки guide по handoff UI developer (`2026-10-28-ui-developer-guide-llm.md`) | Haiku 5.5, в конце или после сдачи | Только текст |
| Opus 5.5 | Только чат-координатор и случай, когда Sonnet дважды не справился | Самая дорогая модель |

Экономия токенов: в промпте — список файлов; логи — через `findstr`; просить дифф, а не файлы целиком.

## 4. Шаги

### Шаг 0 — PM, 15–20 мин

1. platform.deepseek.com: пополнить баланс на несколько долларов, создать два ключа — `dev` и `jury`.
2. Отозвать ключ NVIDIA (B-35).
3. CP0 — проверка в PowerShell (ключ не попадёт в чат и историю):
```powershell
$key = Read-Host "DeepSeek key"
$body = '{"model":"deepseek-flash","messages":[{"role":"user","content":"Return JSON {\"ok\": true}"}]}'
$sw = [Diagnostics.Stopwatch]::StartNew()
$r = Invoke-RestMethod -Uri "https://api.deepseek.com/chat/completions" -Method Post -Headers @{ Authorization = "Bearer $key" } -ContentType "application/json" -Body $body
$sw.Elapsed.TotalSeconds
$r.choices[0].message.content
```
CP0 пройден: пришёл `{"ok": true}`. Записать время. Больше 10 с — сообщить ML engineer. 404 или «model not found» — сверить имя модели в документации DeepSeek.

4. `.env` в VS Code (не в Блокноте — BOM):
```
LLM_BASE_URL=https://api.deepseek.com
LLM_API_KEY=<dev>
LLM_MODEL=deepseek-flash
```

### Шаг 1 — ML engineer (Sonnet 5.5)

```
Роль: ML engineer
Задача: подготовить LLM-клиент к реальному провайдеру DeepSeek (D-03, обяз. 5). Цейтнот: минимальное решение.

Контекст (проверено архитектором 28.10, docs/03-process/handoffs/2026-10-28-architect-llm-plan.md): онлайн LLM вызывает только query_interpreter через POST /api/search. planner и hotelier_agent используют LLM только в офлайн make collect — их не трогать, make collect не запускать, data/demo.sqlite не менять.
Читай только: backend/agents/llm_client.py, backend/agents/query_interpreter.py (строки 280–335), backend/tests/test_search.py (MockLLM и тесты llm), Makefile. Из CLAUDE.md — разделы 1, 2, 6 и свой раздел 7 (PM разрешил 28.10).
В .env уже стоит ключ DeepSeek (LLM_BASE_URL=https://api.deepseek.com, LLM_MODEL=deepseek-flash). Ключ не выводить и не писать в логи и файлы.

Сделать:
1. llm_client.py:
   - тайм-аут из env LLM_TIMEOUT_S, по умолчанию 12 с. Причина: фронтенд обрывает запрос через 30 с (frontend/src/api/client.ts:4), сейчас тайм-аут LLM тоже 30 с — сервер не успевает откатиться на правила;
   - ловить все сбои сети и протокола: OSError (включает URLError, ConnectionResetError, RemoteDisconnected), http.client.HTTPException (IncompleteRead), TimeoutError, KeyError, IndexError, TypeError, ValueError → None;
   - лог: модель, время ответа в мс, HTTP-код при ошибке.
2. backend/pipeline/llm_smoke.py + цель Makefile llm-check. Скрипт сам читает .env (простой разбор NAME=value, без новых зависимостей) и прогоняет 6 запросов через interpret() с LLM и без неё: «тихий отель рядом с кафе»; «обязательно рядом парк»; «едем с детьми, нужна площадка»; «командировка, рядом офисы и метро»; «ывапр»; «просто хороший отель». Печатает таблицу: запрос | parser | ключи LLM (importance) | ключи правил | мс. Пишет её в eval/llm-smoke.md.
3. Тесты: тайм-аут берётся из env; MockLLM, бросающий ConnectionResetError → None → разбор правилами.

Не делать: новые зависимости; правку _LLM_SYSTEM без доказанной проблемы из smoke; параметры thinking и response_format. Если smoke покажет > 10 с на запрос — остановись и пришли мне цифры.
Docker не собирать: медленный компьютер.

Готово, когда: make test зелёный; make llm-check с ключом: parser=llm минимум в 4 из 6, каждый ответ < 12 с, все ключи из реестра; без ключа (переменные пустые) — parser=rules во всех 6.
В конце — handoff по шаблону проекта; в «Решения» — фактическое время ответов и вывод по ним.
```
CP1 пройден: `make test` зелёный, `eval/llm-smoke.md` подтверждает условия. Не пройден — PM решает: LLM или сдача на правилах (обязательные задачи организатора это не затрагивает).

### Шаг 2 — Developer (Sonnet 5.5). Пункт 1 можно параллельно с шагом 1, остальное — после CP1

```
Роль: Developer
Задача: API и конфигурация для режима LLM (DeepSeek). Деплой не делаем.

Контекст: docs/03-process/handoffs/2026-10-28-architect-llm-plan.md.
Читай только: backend/api/main.py, backend/tests/test_api.py, .env.example, README.md (разделы «Зависимости и переменные окружения» и «Режим LLM»), eval/llm-smoke.md (после CP1). Из CLAUDE.md — разделы 1, 2, 6 и свой раздел 7 (PM разрешил 28.10).

Сделать:
1. backend/api/main.py: POST /api/search объявлен async def и синхронно вызывает qi.interpret / qi.interpret_correction. Внутри блокирующий urllib до LLM_TIMEOUT_S секунд — event loop стоит, /health и объяснения ждут. Вынести эти два вызова в поток (await asyncio.to_thread(...) или starlette.concurrency.run_in_threadpool), поведение не менять.
2. .env.example: пример для DeepSeek в комментарии (LLM_BASE_URL=https://api.deepseek.com, LLM_MODEL=deepseek-flash); новая переменная LLM_TIMEOUT_S= (по умолчанию 12); строка «Для жюри — отдельный ключ, передаётся организаторам в secrets.env.age».
3. README:
   - провайдер DeepSeek и модель (требование организатора);
   - LLM_TIMEOUT_S в таблице переменных;
   - абзац про secrets.env.age: в корне, зашифрован публичным ключом организатора (age), содержит ключ жюри, без него работает разбор правилами;
   - строку 88 («провайдер не выбран… не проверялся») заменить итогом из eval/llm-smoke.md; если файла ещё нет — оставь TODO и скажи мне;
   - фразу: «Gemini API недоступен в РФ; можно подставить любой OpenAI-совместимый провайдер».

Не делать: деплой, fly secrets, docker build (медленный компьютер, сборку один раз делает QA).
Готово, когда: make test зелёный; README и .env.example согласованы с llm_client.py.
В конце — handoff по шаблону проекта.
```
CP2 пройден: `make test` зелёный; в README провайдер, модель, `secrets.env.age`.

### Шаг 3 — QA (Sonnet 5.5)

```
Роль: QA
Задача: приёмка режима LLM (DeepSeek) и отката на правила. Код не правлю — только дефекты с шагами воспроизведения и ролью-владельцем.

Контекст: docs/03-process/handoffs/2026-10-28-architect-llm-plan.md.
Читай: README.md («Режим LLM», переменные), eval/llm-smoke.md; из CLAUDE.md — разделы 1, 2, 6 и свой раздел 7 (PM разрешил 28.10).
Docker собрать один раз на чистом клоне (медленный компьютер). Смена .env без пересборки: docker compose up -d --force-recreate.
Логи — только с фильтром: docker compose logs app | findstr "LLM".

Матрица (для каждого: строка в логе, поле parser в ответе /api/search, интерфейс без ошибки, время до выдачи):
1. Пустые LLM_* → «LLM: off», parser=rules.
2. Ключ DeepSeek → «LLM: on (deepseek-flash)», parser=llm; демо проходит целиком по таймерам.
3. Неверный ключ → parser=rules, в логе HTTP 401, интерфейс без ошибки.
4. Неверная модель → parser=rules, интерфейс без ошибки.
5. LLM_BASE_URL=https://example.invalid → parser=rules не позже LLM_TIMEOUT_S, интерфейс без ошибки.
6. Пока идёт запрос с LLM, во втором окне: curl.exe http://localhost:8080/health → ответ сразу.
7. Репозиторий: git ls-files .env пусто; .env без BOM (Format-Hex .env | Select-Object -First 1 — первые байты не EF BB BF).
8. После CP4 (шифрует PM): secrets.env.age в корне, не пустой, в редакторе не читается, есть в git.

Выход: таблица «проверка | результат | дефект | роль-владелец», список блокеров. В конце — handoff.
```
CP3 пройден: пункты 1–7 без блокеров. Дефект интерфейса — чат UI developer (Sonnet 5.5) со строкой дефекта из таблицы QA.

### Шаг 4 — PM, 10 мин

1. Создать в корне `.env.jury` — копию `.env` с ключом `jury` (в git не попадёт: `.env.*` в `.gitignore`).
2. Шифрование (новое окно терминала после установки):
```powershell
winget install FiloSottile.age
age --version
age -r age1932fu7f70rwyfhaxflyfszz4gf6avxwc95wc0yjwm6zns9tspycqpgdnc0 -o secrets.env.age .env.jury
git add secrets.env.age
git commit -m "Add encrypted secrets"
git push
```
Только `-o`: без `>`, `|` и `-a`. После правки `.env.jury` — зашифровать заново. Затем QA — пункт 8.
3. `CLAUDE.md`: R-65 (провайдер DeepSeek), закрыть D-03. Бэклог: B-16 и B-35 — «Готово», B-54 — Won't до сдачи.

## 5. Допущения и риски

- Доступность `deepseek-flash` с российских IP (жюри) не проверена — допущение, на котором держится выбор DeepSeek.
- Режим размышления `deepseek-flash` по умолчанию в документации не описан; задержку покажут CP0 и CP1.
- Оценки времени ориентировочные.
- Если CP1 не пройден, сдача на правилах допустима: организатор требует работу без ключа.
