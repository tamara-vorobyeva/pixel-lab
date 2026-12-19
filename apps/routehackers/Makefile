# Pipeline targets (ML engineer). Developer adds up/down/seed. Override the interpreter: make collect PY=python3
PY ?= python

.PHONY: up down seed logs api collect prices test demo-expire refresh search-demo metrics labeling-sheet llm-check

# real-LLM smoke: 6 queries through interpret() with and without the LLM -> eval/llm-smoke.md (reads .env)
llm-check:
	$(PY) -X utf8 backend/pipeline/llm_smoke.py

# demo prices by the PM rule (R-49) -> data/demo_prices.yaml
prices:
	$(PY) -X utf8 backend/pipeline/make_demo_prices.py

# planner -> validator -> hotelier_agent -> data/demo.sqlite (needs data/raw/*, see backend/pipeline/run_tools.py)
collect:
	$(PY) -X utf8 backend/pipeline/collect.py

# demo scenario for refresh (R-47): push one key hotel's transit_frequency into the past
demo-expire:
	$(PY) -X utf8 backend/pipeline/mark_demo_refresh.py

# actualisation (guide section 10, доп. 4): recompute values with an expired valid_until
refresh:
	$(PY) -X utf8 backend/pipeline/refresh.py

# search demo (guide section 15, сессия 5 check) -> eval/search-demo.md
search-demo:
	$(PY) -X utf8 backend/pipeline/search_demo.py

test:
	$(PY) -X utf8 -m pytest backend/tests -q

# quality metrics (guide section 11, доп. 5) -> eval/metrics.md; accuracy only if eval/labels.csv exists
metrics:
	$(PY) -X utf8 backend/pipeline/metrics.py

# labeling sheet for Analyst/PM (R-25): sides of the key hotels, map links, no system values -> eval/labeling-sheet.csv
labeling-sheet:
	$(PY) -X utf8 backend/pipeline/make_labeling_sheet.py

# API for development on 8080 (serves frontend/dist if built); CORS for a dev server: CORS_ALLOW_ORIGINS=http://localhost:5173
api:
	$(PY) -X utf8 -m uvicorn backend.api.main:app --host 0.0.0.0 --port 8080

# Docker (organizer's launch: cp .env.example .env && docker compose up --build -> http://localhost:8080)
up:
	@test -f .env || cp .env.example .env
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f app

# The demo data (data/demo.sqlite, data/demo_prices.yaml) is already in the repo and baked into the image, so no
# network is needed. This only checks the running container: loads the registry and the database, prints counts.
seed:
	docker compose exec app python -c "from backend.core.loader import load_registry; from backend.search import store; r=load_registry(); c=store.open_db(); print('characteristics', len(r.characteristics), 'hotels', len(store.load_hotels(c)), 'prices', len(store.load_prices()))"
