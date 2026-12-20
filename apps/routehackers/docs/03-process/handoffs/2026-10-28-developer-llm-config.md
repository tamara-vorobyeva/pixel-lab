# Handoff: API и конфигурация режима LLM (DeepSeek)

Роль: Developer. Дата: 28.10.2026. Деплой, fly secrets и docker build не выполнялись.

## Сделано
1. `backend/api/main.py`: в `POST /api/search` вызовы `qi.interpret` и `qi.interpret_correction` вынесены в поток (`await asyncio.to_thread(...)`). Блокирующий вызов LLM (до `LLM_TIMEOUT_S`) больше не останавливает event loop; поведение не менялось.
2. `.env.example`: пример DeepSeek (`https://api.deepseek.com`, `deepseek-flash`), новая `LLM_TIMEOUT_S=12`, строка про отдельный ключ жюри в `secrets.env.age`.
3. `README.md`: `LLM_TIMEOUT_S` в таблице переменных; провайдер DeepSeek и модель; абзац про `secrets.env.age`; строка «провайдер не выбран» заменена итогом `eval/llm-smoke.md` (parser=llm в 5 из 6, ответ 1,0–2,4 с); фраза про недоступность Gemini API в РФ и возможность подставить другой OpenAI-совместимый провайдер.

## Проверка
`pytest backend/tests`: 159 passed (запуск через `.venv`; `make` в этом окружении отсутствует). Новых тестов на `to_thread` нет: поведение эндпоинта то же, существующие API-тесты проходят.

## Для PM
- Файла `secrets.env.age` в репозитории нет. В README он описан как лежащий в корне; создать его нужно по публичному ключу организатора. Пока файла нет, ссылка в README ведёт в пустоту.
- `docker-compose.yml` менять не пришлось: используется `env_file: .env`, `LLM_TIMEOUT_S` подхватывается автоматически.
- Прочие переменные не менялись; контракты раздела 6 не затронуты.

## Строки бэклога (TSV)
Не добавлялись: номера задач B-xx мне неизвестны.
