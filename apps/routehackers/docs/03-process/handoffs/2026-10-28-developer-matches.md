# Handoff — Developer, 2026-10-28: список matches в объяснении

## Что изменено
- `backend/search/explain.py`, `explain()`: `matches` строится по правилу R-51 — значение `confirmed`/`inferred` и `normalized >= REQUIRED_PASS` (0,5). `conflict` и `unknown` в `matches` не попадают.
- Набор ключей — `column_keys()` (названные пользователем со `scoring`, затем персона с весом > 0), тот же, что у `coverage`/`columns`. Порядок строк — как в `column_keys` (названные первыми, затем по весу); раньше был чисто по весу.
- `tradeoffs`, `not_matching`, `coverage`, ранжирование, поля контракта — без изменений. Слабое значение вне `tradeoffs` не лежит ни в одном списке; пересечения `matches`/`tradeoffs` нет.
- `docs/02-architecture/search-api-contract.md`: описание `matches` приведено к R-51.
- `backend/tests/test_search.py`: `test_matches_follow_coverage_rule` (слабые не в matches, названный с весом 0 — в matches, conflict не в matches, число matches в наборе coverage = `coverage.matched`).

## pytest
160 passed.

## Не сделано
Коммит без пуша; деплой на fly — по команде PM (без него dev-фронтенд работает со старым сервером).
