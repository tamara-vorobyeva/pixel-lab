# Handoff: ML engineer — LLM-клиент под DeepSeek (D-03, обяз. 5), 2026-10-28

## Что сделано
- `backend/agents/llm_client.py`:
  - тайм-аут из `LLM_TIMEOUT_S`, по умолчанию 12 с (фронтенд обрывает запрос через 30 с, `frontend/src/api/client.ts:4`); нечисловое значение → 12;
  - любые сбои сети и протокола (`OSError`, `http.client.HTTPException`, `TimeoutError`, `KeyError`, `IndexError`, `TypeError`, `ValueError`) → `None` → разбор правилами;
  - лог: модель, время ответа в мс, HTTP-код при ошибке (ключ и тело запроса не логируются).
- `backend/pipeline/llm_smoke.py` и цель `make llm-check` → `eval/llm-smoke.md`. Сам читает `.env`, новых зависимостей нет.
- Тесты в `backend/tests/test_search.py`: тайм-аут из env; `ConnectionResetError` → `None` → `parser=rules`. Весь набор: 159 проходят (`.venv`).
- Не менялись: `_LLM_SYSTEM`, planner, hotelier_agent, `data/demo.sqlite`; `make collect` не запускался; Docker не собирался.

## Результаты smoke (модель `deepseek-flash`)
parser=llm в 5 из 6; ключи вне реестра: нет.

| запрос | parser | мс |
|---|---|---|
| тихий отель рядом с кафе | llm | 2358 |
| обязательно рядом парк | llm | 1031 |
| едем с детьми, нужна площадка | llm | 1734 |
| командировка, рядом офисы и метро | llm | 1780 |
| ывапр | rules | 1032 |
| просто хороший отель | llm | 1577 |

Без ключа: parser=rules во всех 6 (проверено).

## Решения
- Фактическое время ответа DeepSeek — 1,0–2,4 с на запрос (максимум 2358 мс). Тайм-аут 12 с даёт запас больше чем в 5 раз; порог «> 10 с» не достигнут, остановки не было. Вывод: 12 с достаточно, откат на правила успевает до 30 с фронтенда.
- «ывапр»: LLM ничего не вернул, сработал откат на правила (1032 мс — время пустого ответа). Ожидаемо.
- Расхождение LLM и правил: «едем с детьми, нужна площадка» — LLM ставит `kids_infra_nearby` в `required`, правила в `preferred` (синоним ловил только «с детьми», «нужна» осталось в другой части фразы). PM решил: «нужна/нужно» = `required`. Правила приведены в соответствие: добавлен синоним «площадк» в `kids_infra_nearby.yaml`; `_LLM_SYSTEM` не менялся.
- «просто хороший отель» → `accommodation_type(required)` и в LLM, и в правилах: слово «отель» читается как тип размещения. Поведение прежнее, не от этой задачи.

## Для PM / Developer
- В `.env` ключ `LLM_API_KEY` был приписан к строке `LLM_BASE_URL` (потерян перевод строки); я разделил строки. Значение ключа нигде не выводилось и не записывалось. Нужно проверить `.env.example` и `docker-compose.yml`: добавить `LLM_TIMEOUT_S` (по умолчанию 12).
- `make` в оболочке Windows нет; цели запускаются напрямую: `python -X utf8 backend/pipeline/llm_smoke.py`. В conda-окружении `routehackers` нет `pytest` и `osmium`, тесты идут в `.venv`.

## Следующий шаг
PM решает по `required` у «нужна площадка»; Developer добавляет `LLM_TIMEOUT_S` в `.env.example`/compose.
