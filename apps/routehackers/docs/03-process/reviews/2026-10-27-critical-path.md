# Ревизия критического пути — 27.10.2026

Источники: репозиторий на 27.10, `docs/03-process/backlog/backlog-2026-10-26.xlsx`, `CLAUDE.md` v0.4 (R-01…R-62), `docs/02-architecture/search-api-contract.md`. Внутренний срок — утро 29.10 (R-21), осталось ~1,5 рабочих дня.

## 1. Факты

| Область | Состояние |
|---|---|
| Ядро (агенты, инструменты, данные) | Готово. `planner`, `validator`, `hotelier_agent`, `query_interpreter`, `search/*` в коде; `data/demo.sqlite` (4,3 МБ, 56 отелей); метрики посчитаны (R-60) |
| Функции под контракт API | Все есть: `ranking.relaxations`/`page`, `explain.coverage`/`columns`, `store.load_questions`, `trace.report_for_hotel`/`load_trace`, `query_interpreter.interpret_correction`/`resolve_persona` |
| `backend/api/` | **Пусто** |
| `Dockerfile`, `docker-compose.yml` | **Пустые файлы (0 байт)** |
| `.env.example` | **Нет** |
| `requirements.txt` | Нет `fastapi`/`uvicorn` — новая зависимость, нужно согласие PM (раздел 8) |
| Frontend | Восстановлен, 26 файлов изменены и **не закоммичены** (идёт работа UI developer). Работает на демо-данных: `fetch` нигде нет. Точка подмены одна: `frontend/src/state/useConcierge.ts:20` (`DemoSearchProvider`) |
| Git | **`backend/`, `data/`, `registry/`, `eval/`, `LICENSE`, `.gitignore`, `.dockerignore` не в git вообще.** Репозиторий не в организации (B-03) |
| Бэклог | Устарел: B-07, B-08, B-09, B-10, B-24, B-45, B-46, B-51 по коду и R-50…R-60 сделаны, в таблице «Не начато» |
| Секреты | Поиск `nvapi-`/`sk-`/ключей в рабочей папке — ничего. B-35 (перевыпуск ключа NVIDIA) — всё равно сделать до push |

## 2. Критический путь (в порядке исполнения)

| # | Задача | Роль | Оценка | Блокер |
|---|---|---|---|---|
| 0 | **Закоммитить всё сейчас** (backend, data, registry, eval, служебные файлы; frontend — после согласования с UI developer) и запушить в репо организации (B-03, B-35) | PM | 15 мин | — |
| 1 | Согласовать `fastapi`, `uvicorn` с фиксированными версиями | PM | 5 мин | блокирует п. 2 |
| 2 | **B-11 API** по `search-api-contract.md`: `/api/search`, `/explain`, `/questions`, `/report`, `/trace`, `/health`; раздача `frontend/dist`. Только проводка — логика вся есть | Developer | 2–3 ч | п. 1 |
| 3 | **B-13 Docker**: multi-stage (node → python:3.12-slim), non-root, healthcheck, `8080:8080`, `.env.example`, `make up/down/seed` | Developer | 2 ч | п. 2 |
| 4 | **B-12 UI → API** (вместе с B-39 карточка конфликта Schoenhouse, R-58 персона «Соло», R-50 переключатель важности). Начать **сейчас, параллельно** с п. 2, по JSON из контракта | UI developer | 6 ч | — (до п. 2 — на моке) |
| 5 | **B-14 + B-50 + B-38 README** одним проходом | Developer | 1,5 ч | п. 3 |
| 6 | **B-17** приёмка на чистом клоне | QA | 2 ч | п. 3–5 |
| 7 | B-19 сценарий → **B-20** видео → **B-21** тег `submission` | Analyst, PM | 4 ч | п. 6 |

Узкое место — Developer (п. 2, 3, 5 ≈ 6 ч подряд) и UI developer (п. 4 ≈ 6 ч). Если оба стартуют сегодня, к вечеру 28.10 остаётся окно на QA и видео.

## 3. Технические замечания для Developer (чтобы не терять время)

- Загрузка реестра импортирует `backend/tools` → `shapely`, `pyproj`, `osmium`. В рантайм-образ ставить весь `backend/requirements.txt` (у всех есть manylinux-колёса); `pytest` можно вынести в dev.
- Локально Python 3.14, в образе — 3.12; запускать с `PYTHONUTF8=1` (Makefile везде использует `-X utf8`).
- Реестр и `demo.sqlite` грузить один раз на старте; ошибка реестра должна валить старт, а не первый запрос.
- `/explain` без кэша: прогнать `ranking.stage_a` + `stage_b` для одного отеля (контракт, раздел 3).
- Без `LLM_API_KEY` всё работает на правилах — LLM-провайдер (D-03) сдачу не блокирует; в `.env.example` ключ пустой.
- `frontend/src` не трогать — там незакоммиченная работа UI developer; Developer меняет только сборку.

## 3а. Режим LLM: правила по умолчанию, LLM по ключу (решение PM 27.10.2026, К1)

Переключатель уже есть в коде (`backend/agents/llm_client.get_llm()`): без `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` — правила, со всеми тремя — LLM в разборе запроса, в planner и в разборе ответа отельера; при любой ошибке LLM — откат на правила. Чего не хватает:

| # | Доработка | Роль | Оценка | Задача |
|---|---|---|---|---|
| 1 | API вызывает `get_llm()` на старте и передаёт в `interpret` / `interpret_correction`; строка `LLM: on/off` в логе | Developer | 15 мин | внутри B-11 |
| 2 | Режим видно: подпись `parser` в UI, три пустые переменные в `.env.example`, раздел «Режим LLM» в README | Developer + UI developer | 30 мин | B-53 |
| 3 | Один раз пересобрать `data/demo.sqlite` с ключом (`make collect`, сырые данные лежат локально в `data/raw`), чтобы в `/report` и `/trace` были шаги `plan_llm`; проверить, что тесты и метрики не изменились | ML engineer | 1 ч | B-54, после D-03 / B-16 |

Подробности для Developer — `docs/02-architecture/search-api-contract.md`, раздел 5, п. 6–7.

## 4. Предложения по срезам (решает PM)

- В Won't до сдачи: B-28 (кабинет отельера), B-29, B-36 (вторая геохарактеристика), B-44 (анимация шагов агента — заменяется ссылкой «подробнее» на `/report`), B-48.
- B-26 закрыт R-57 (колонки через `Explanation.columns`) — снять или перевести в B-52 (Could).
- B-41, B-42: брать только то, что входит в B-12 (переключатель важности R-50, подсказка `relaxations` R-55); остальное — Could.
- B-15 (расширяемость одним YAML) — Should после п. 6: дёшево, но новая характеристика требует `make collect` с сырыми данными, которых нет в git. Показать в видео локально.

## 5. Риски

| Риск | Влияние | Мера |
|---|---|---|
| Код ядра не в git | Потеря всего, допуск | п. 0 сегодня |
| Docker не собран к 28.10 | Допуск (решение не оценят) | п. 2–3 — первый приоритет Developer |
| UI не на API | К2, К3, К5: демо на вымышленных отелях | п. 4 параллельно, на моке |
| Нет согласия на fastapi | Блок п. 2 | п. 1 |
| Конфликт правок во `frontend/` | Потеря работы UI developer | Developer не трогает `frontend/src` |
