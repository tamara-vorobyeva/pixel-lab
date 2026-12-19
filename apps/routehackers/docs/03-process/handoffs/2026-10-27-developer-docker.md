# Handoff — Developer, 27.10.2026: Docker и запуск по условиям организатора

## Статус: файлы написаны, сборка в Docker НЕ проверена
На машине, где шла работа, Docker не установлен (`docker` не найден ни в bash, ни в PowerShell). Поэтому пункты проверки «docker compose up --build с нуля», время сборки, размер образа, `docker compose ps` (healthy), `id` в контейнере и `docker compose logs app` **не выполнены**. Это блокер приёмки: проверку нужно сделать на машине с Docker (PM или QA), команды — в конце.

Что проверено без Docker:
- Для каждой зависимости из `requirements.txt` есть колёса под cp312 и linux amd64 (`osmium`, `shapely`, `pyproj`, `PyYAML`; `pydantic`, `fastapi`, `uvicorn` — pure-python). Dockerfile ставит с `--only-binary=:all:`, компилятор в образе не нужен; glibc в `bookworm` (2.36) новее требуемого колёсами (2.28).
- API и тесты: `make test` — 134 passed (предыдущая сессия).
- `npm run build` во `frontend/` (то есть `tsc -b && vite build`) проходит на текущем рабочем дереве за 3,5 с; `package-lock.json` закоммичен.
- С собранным `frontend/dist` приложение отдаёт `/health` 200, `/` 200 (`text/html`), `POST /api/search` 200; в логе `LLM: off (no key) — rules`.

## Файлы
- `Dockerfile` — три стадии: `node:22.11.0-alpine3.20` (`npm ci` + `npm run build` → `frontend/dist`), `python:3.12.8-slim-bookworm` для зависимостей (`pip --prefix=/install`), рантайм `python:3.12.8-slim-bookworm`. В рантайме нет node, pip-кэша, pytest и httpx; пользователь `app` (uid 10001, без shell и home); `PYTHONUTF8=1`, `PYTHONUNBUFFERED=1`; `EXPOSE 8080`; `CMD uvicorn` без shell, логи в stdout. Копируются только `backend/`, `registry/`, `data/demo.sqlite`, `data/demo_prices.yaml`, `frontend/dist`.
- `docker-compose.yml` — сервис `app`, `8080:8080`, `env_file: .env`, `platform: linux/amd64`, `restart: unless-stopped`, healthcheck на `/health` через `python -c urllib` (curl в образе нет; `interval 10s`, `start_period 15s`). `depends_on` не нужен: других сервисов нет.
- `.env.example` — `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` пустые с комментарием «необязательно: без ключа работают правила»; `CORS_ALLOW_ORIGINS` пустая (только для разработки). Реальных секретов нет.
- `.dockerignore` — добавлены `.claude`, `frontend/dist`, `backend/tests`.
- `Makefile` — добавлены `up` (создаёт `.env`, если его нет, затем `docker compose up --build -d`), `down`, `logs`, `seed`. `seed` ничего не загружает: демо-данные уже в образе, сеть не нужна; цель печатает в контейнере число характеристик, отелей и цен. Цели ML engineer не менялись.

## Решения и отклонения от задания
1. Из рантайма исключены **`pytest` и `httpx`** (задание называло только pytest): `httpx` нужен лишь для `TestClient`. Фильтр — `grep -v` в Dockerfile; отдельный `requirements-dev.txt` не создавала, чтобы не менять структуру без согласования.
2. `platform: linux/amd64` задан всегда, а не только на Apple Silicon: так один compose-файл работает на любой машине. Чтобы на Apple Silicon не эмулировать самую долгую стадию, фронтенд собирается на платформе сборочной машины (`FROM --platform=$BUILDPLATFORM node…`): её результат — JS/CSS/HTML, от процессора не зависит. Эмулируется только стадия Python (распаковка готовых колёс). Если сборка на Mac всё равно дольше ~10 минут — крайняя мера: убрать `platform: linux/amd64` (колёса под arm64 у всех зависимостей есть, проверено `pip download`), решение PM.
3. `osmium` ставится в рантайм, как указано в задании, хотя API его не импортирует (он нужен только конвейеру `backend/pipeline`). Если убрать его из рантайма, образ станет меньше; решение за PM.
4. `.env` обязателен для `env_file`: без `cp .env.example .env` compose не запустится. Это соответствует шаблону организатора.

## Риски, которые снимет первая сборка
- Образ собирает то, что лежит в `frontend/src` на момент сборки; там незакоммиченная работа UI developer. Сейчас она компилируется, но на чистом клоне нужен её коммит. Я `frontend/src` не трогала.
- Файл `data/demo.sqlite` копируется владельцу `app`; если SQLite понадобится писать журнал рядом с файлом, а каталог принадлежит root, чтение всё равно работает (запись API не использует).

## Проверка на машине с Docker (для PM или QA)
```bash
cp .env.example .env
time docker compose up --build -d
docker compose ps                     # app: healthy
curl -s localhost:8080/health         # {"status":"ok"}
curl -s -o /dev/null -w "%{http_code}\n" localhost:8080/    # 200
curl -s -X POST localhost:8080/api/search -H 'Content-Type: application/json' -d '{"text":"тихий номер у метро"}' | head -c 300
docker compose exec app id            # uid=10001(app)
docker compose logs app               # LLM: off (no key) — rules
docker images sozvezdie-app           # размер
make seed
```

## Открытые вопросы
- Подтвердить, что `osmium` остаётся в рантайме (п. 3).
- README по шаблону организатора ещё не написан (в задачу не входил).

## Строки бэклога (TSV; ID присвоит PM)
Колонки: ID, Задача, Требование, Критерий, Приоритет, Роль, Статус, Оценка ч, Зависит от, Критпуть, Обновлено, Заметки
```
(новая)	Написать Dockerfile, docker-compose.yml, .env.example, цели Makefile (up/down/seed/logs)	сдача	Допуск, К6	Must	Developer	Готово		API	да	2026-10-27	файлы готовы; сборка не выполнялась — на машине нет Docker
(новая)	Проверить docker compose up --build с нуля: время сборки, размер образа, healthy, не root, логи	сдача	Допуск, К6	Must	QA	Не начато		Dockerfile	да	2026-10-27	команды в handoff 2026-10-27-developer-docker.md
(новая)	Написать README по шаблону организатора (быстрый старт, переменные, маршруты, ограничения R-30)	сдача	Допуск, К7	Must	Developer	Не начато		Dockerfile	да	2026-10-27	
```
