# ✨ SO!zvezdie (Constellation of Travel) — Explainable Agentic Hotel Search
<p align="center">
  <img src="./docs/06-img/logo.png" alt="Логотип Routehackers" width="200">
</p>

*Built solo by **Tamara Vorobieva** for Ostrovok Hackathon 2026 — Track: "One Step to the Ideal Hotel" (original hackathon team disbanded October 27, 2026).*

![Hotel at the center of a constellation: traveler priorities represented as connected stars](./docs/assets/stellar.png)

> *Every priority you have is a star. We connect them into a constellation to find a hotel where everything aligns.*

---

## 📌 Business Case Overview

Travelers routinely pick hotels using coarse filters and star ratings, missing the attributes that actually determine comfort — nighttime street noise, courtyard-facing rooms, soundproofing, or walkable transit frequency. Standard LLM wrappers try to fill those gaps by guessing from reviews, risking hallucinations and eroding trust.

**SO!zvezdie** (`«СО!звездие»`) is a prototype of an **evidence-backed agentic hotel-search system** for Ostrovok. A user types or speaks what matters to them in natural language; the system retrieves hotels in Berlin and transparently explains every recommendation — distinguishing what is **verified by data**, what is **inferred**, and what remains **unknown**.

> **Current Runtime Status:** The external LLM API key (DeepSeek `deepseek-flash`) used during the hackathon has been **disabled/revoked**. The project currently runs fully offline/locally in **deterministic rule-based mode** using the registry's `query_synonyms` parser and precomputed open-data records, with **zero external API calls**.

---

## 🏆 Hackathon Evaluation & Outcome

No public leaderboard was compiled for Ostrovok Hackathon 2026. Instead, submissions were evaluated in a multi-stage funnel:

| Stage | Scope / Outcome |
|---|---|
| Registered Teams | **1,218** total (**497** in the *"One Step to the Ideal Hotel"* track; **721** in Track 1) |
| Submitted Solutions | **~400** teams |
| Formal Technical Pre-Check | **303** passed (**110** in the hotel track; **193** in Track 1) |
| Stage 1 — Automated LLM Screening | **~200** projects eliminated |
| **Stage 2 — Manual Expert Review** | **115** total (**41** in the hotel track; **74** in Track 1) — **SO!zvezdie advanced to this stage** |

---

## 🎯 Project Objectives

- Build an end-to-end **agentic evidence-collection pipeline** that selects open-data sources and tools per attribute instead of letting an LLM fabricate property facts.
- Store **full provenance** for every attribute (source, method, confidence, timestamp, expiration date) and explicitly flag **conflicting sources** rather than averaging them away.
- Support **free-text and voice hotel discovery** mapped to structured registry criteria, personalized by traveler persona (**Business**, **Family**, **Solo**), with *"why it fits"* and *"what's the trade-off"* explanations.
- Ship a reproducible, lightweight, self-contained **multi-stage Docker deployment** requiring zero external databases or paid APIs to run.

---

## 🔗 Quick Links

- ▶ **Video Screencast (Demo):** [Watch on Google Drive](https://drive.google.com/file/d/1ufVL23vSxz71TG2PkGQWEVst9VyhiNQj/view?usp=drive_link)
- 📊 **Presentation / Pitch Deck:** [View Slides on Google Drive](https://drive.google.com/file/d/1Bzn6f5GFx_IhLn-weyVJnfs7ZJWffR8z/view?usp=drive_link)
- 🌐 **Live Prototype (Full Version, Fly.io):** [sozvezdie-routehackers.fly.dev](https://sozvezdie-routehackers.fly.dev) *(machine sleeps when idle; first response may take a few seconds)*
- 📖 **Project Documentation:** [docs/README.md](./docs/README.md)
- 🏁 **Original Hackathon Submission Repo:** [ostrovok-hackathon-2026/routehackers](https://github.com/ostrovok-hackathon-2026/routehackers)

---

## 🛠 Tech Stack

- **Backend & Agent Pipeline:** Python 3.12.8 (`backend/pipeline/`, `backend/agents/`, `backend/search/`), `pytest`, `ruff`
- **Frontend:** Node.js 22.11.0, TypeScript, Vite, Web Speech API (`ru-RU` browser voice input)
- **Data Storage:** SQLite (`data/demo.sqlite` bundled inside the image — no Postgres or Redis required), YAML registries & configs
- **LLM Integration (Optional / Currently Disabled):** OpenAI-compatible API — DeepSeek (`deepseek-flash`) with strict schema validation and rule-based fallback
- **Geospatial & Open Data:** OpenStreetMap (Geofabrik Berlin), Berlin Strategic Noise Maps 2022 (Umweltatlas WFS), VBB GTFS transit schedules
- **DevOps & Containerization:** 3-stage `Dockerfile` (non-root user `app`, `uid 10001`, no Node/dev tools in runtime), Docker Compose (`platform: linux/amd64`), `Makefile`, Fly.io

---

## 🔍 Architecture & Research Approach

**Geographic Scope:** A 1 km radius around Berlin's Hackescher Markt S-Bahn station (`data/zone.yaml`), covering **56 hotels** (`eval/collect-summary.md`).

### 1. Evidence-First Attribute Collection
The agent (`planner` → `validator` → `hotelier_agent`) reads attribute definitions from `registry/characteristics/` (`quiet_night`, `room_exposure`, `soundproofing`, `transit_frequency`, `food_nearby`, `kids_infra_nearby`, `business_nearby`, `green_nearby`) and selects tools per source from `registry/sources/`. Nighttime quietness is **computed from Berlin's official 2022 noise map (`ges_n`) and OpenStreetMap building geometry** — never guessed by an LLM.

### 2. Conflict Preservation (No Silent Averaging)
When sources disagree — for example, **Schoenhouse Avenue by Limehome** (facades `f2` and `f3`), where the official noise map scores ~0.99, the OSM estimate gives 0.56–0.58, and the simulated hotelier reports a quiet courtyard — both values and the reply are stored side by side, and the hotel is flagged **"sources conflict"** (`demo_scenario: false`, a real natural discrepancy in the data).

### 3. Simulated Hotelier Clarification Loop
When data is missing, low-confidence, risky, or conflicting, the agent drafts targeted clarification questions (inspectable via `/api/hotels/{id}/questions`). Manual team-written hotelier profiles exist for the 10 key hotels (`data/key_hotels.yaml`, marked `simulated: true` in API responses). For the remaining 46 properties, `soundproofing` stays explicitly marked **"unknown"**.

### 4. Two-Stage Explainable Ranking

![Stage A filtering, Stage B persona-weighted scoring, ordering, and top-5 Constellation selection](./docs/assets/ranking.svg)

- **Stage A (Filtering):** Hotels are excluded only on *confirmed* mismatch. Properties with missing data or conflicting sources are surfaced separately in an **"Unconfirmed"** section rather than silently dropped.
- **Stage B (Scoring):** `persona_weight × normalized_value × confidence` (unknown values contribute `0`). The top 5 hotels form the **"Constellation"** shortlist.
- Full spec: [ranking-slide.md](./docs/01-product/presentation/ranking-slide.md) and `backend/search/ranking.py`.

### 5. Freshness & Expiration Workflow
Every attribute carries an expiration timestamp. The pipeline supports targeted refresh via `make demo-expire` (sets `transit_frequency` as expired with `demo_scenario: true`) and `make refresh` (recomputes stale values from raw GTFS data).

---

## 🤖 LLM Mode vs. Current Rule-Based Mode

Because the hackathon API key has been disabled, the app runs out of the box on **rule-based parsing (`parser=rules`)**.

| Capability | With LLM Enabled (`LLM_*` set) | Current Default (API Key Disabled) |
|---|---|---|
| Natural-language intent extraction | Maps free text to registry attribute keys via LLM (`parser=llm`) | Maps text via registry `query_synonyms` rules (`parser=rules`) |
| Planner tool ordering | LLM assists ordering registry tools | Deterministic rule-based planner |
| Hotelier reply parsing | LLM extracts structured fields; quotes absent from source text are rejected | Precomputed profiles & deterministic rules |
| Attribute values, dates, guests, budget, prices | **Never** generated by LLM (strictly computed / rule-based) | Strictly computed / rule-based |
| External network calls | Sent to configured `LLM_BASE_URL` | **None (100% local)** |

- **Guardrails:** Any invalid LLM output, unknown tool, ungrounded quote, timeout (`LLM_TIMEOUT_S`, default `12s`), or missing key triggers automatic fallback to rules.
- **Historical Provider Smoke Test (`eval/llm-smoke.md`, `deepseek-flash`):** Across 6 test queries, `parser=llm` succeeded in **5/6** (a gibberish query fell back cleanly to rules), **0** out-of-registry keys were emitted, and latency ranged **1.0–2.4 s**.
- **Re-enabling LLM Locally:** Populate `LLM_BASE_URL` (any OpenAI-compatible endpoint, e.g., `https://api.deepseek.com`), `LLM_API_KEY`, and `LLM_MODEL` in `.env`, then restart with `docker compose up --build`. Startup logs print `LLM: on (<model>)` or `LLM: off (no key) — rules` without exposing the key.

---

## 💡 Key Metrics & Engineering Highlights

### Quality & Coverage (Indicative Evaluation)
Evaluated via `make metrics` (`eval/metrics.md`) against `eval/labels.csv`: **70 manual labels** (building facade × characteristic) across the 10 key hotels.

| Characteristic | Matched Labels | Accuracy | Zone Coverage (56 Hotels) |
|---|---|---|---|
| `quiet_night` | 25 / 26 | **96%** | 100% |
| `room_exposure` | 41 / 44 | **93%** | 96% of facades |
| `soundproofing` | *Excluded (no ground truth)* | — | 16% (9 / 56; hotelier reply only) |
| `transit_frequency`, `food_nearby`, `kids_infra_nearby`, `business_nearby`, `green_nearby` | — | — | 100% |
| **Total** | **66 / 70** | **94%** | — |

### Hotelier Clarification Trigger Rate
Noise risk threshold is set intentionally at **55 dB** on street-facing sides (`R-38`). The agent generated questions for **51 / 56 hotels (91%)** overall and **9 / 10** key hotels:

| Characteristic | Hotels Questioned | Reason Breakdown |
|---|---|---|
| `quiet_night` | 51 / 56 (91%) | 10 conflict · 1 low confidence · 40 geodata risk |
| `room_exposure` | 51 / 56 (91%) | 41 geodata risk · 10 unknown |
| `soundproofing` | 51 / 56 (91%) | 51 unknown (no open source exists) |
| All other 5 attributes | 0 / 56 | — |

### Container Footprint & Performance
Measured Oct 27, 2026 on Docker Desktop (Windows), single `app` container (recommended: 1 CPU core, 512 MB RAM):
- **RAM usage:** ~76–78 MB idle and after 30 consecutive searches
- **CPU usage:** ~0.2% idle (brief startup spike up to 39%)
- **Docker image size:** 387 MB (3-stage build, zero Node/dev dependencies in runtime, non-root `uid 10001`)
- **Zero external infra:** Embedded SQLite DB, `/health` healthcheck, POSIX-compatible runtime commands

---

## ⚠️ Data Transparency & Known Limitations

- **Indicative, not statistically conclusive metrics:** 70 manual labels across 10 hotels are too small for strong statistical claims (a quarter of labels come from one hotel, *Telegraphenamt*; `quiet_night` labels favor quiet courtyards; ambiguous facades were left unlabeled, so accuracy is likely overstated). For the primary noise map method on 10 independent facades, 9/10 matched.
- **Calibrated OSM noise model:** The OSM-based noise score is calibrated against the Berlin noise map rather than measured independently, so agreement between them is not independent confirmation. Eight `room_exposure` labels are partially circular (based on OSM).
- **Noise map scope:** `ges_n` captures overall 2022 nighttime noise (confirmed for road, tram, elevated metro, and airport; unconfirmed for rail). Bars, restaurants, and nightlife are not included.
- **Mocked commercial data:** No Ostrovok API was available. Prices (`data/demo_prices.yaml`: hostel 3,000–5,000 RUB, guesthouse 6,000–9,000 RUB, apartments 9,000–13,000 RUB, hotel 9,000–18,000 RUB per night; step 500 RUB; max = min × 1.3), availability (`frontend/src/services/demoAvailability.ts`: ~1 in 5 hotels booked in the first window, 10% discount on part of inventory for the next 2 weeks), payment flags, and placeholder photos are labeled **"Demo data"** and excluded from ranking weights (price acts only as a budget filter and tie-breaker).
- **Simulated hotelier replies:** Written manually by the team for 10/56 hotels (`simulated: true`); never used as ground truth for accuracy metrics. Soundproofing is binary (yes/no) without dB attenuation.
- **Relative scales & scope:** `transit_frequency`, `food_nearby`, and `business_nearby` use P10–P90 scaling within the 1 km Berlin zone (relative ranking, not absolute quality). Building sunset shading, district safety, and daytime metrics are out of scope.
- **Licensing check:** VBB GTFS license confirmation is pending (`D-11`; Mobility Database lists CC BY 4.0, unconfirmed on VBB's site).

---

## 🚀 Quick Start

Only **Docker** and **Docker Compose** are required. No LLM API key is needed.

```bash
git clone [https://github.com/](https://github.com/)<YOUR_GITHUB_USERNAME>/pixel-lab.git
cd pixel-lab/apps/routehackers
cp .env.example .env
docker compose up --build
```

Open **http://localhost:8080**. Handy `Makefile` shortcuts: `make up` (auto-creates `.env`), `make down`, `make logs`, `make seed` (verifies preloaded counts), `make test`, `make metrics`.

### Local Development Mode
`docker-compose.override.example.yml` mounts `backend/` and `registry/` for hot reload and caps log size (kept as `.example` so Compose doesn't alter default runs):

```bash
cp docker-compose.override.example.yml docker-compose.override.yml
docker compose up --build
```

### Environment Variables (`.env.example`)

| Variable | Default | Purpose |
|---|---|---|
| `LLM_BASE_URL` | empty | OpenAI-compatible API endpoint (e.g., `https://api.deepseek.com`) |
| `LLM_API_KEY` | empty | API key *(leave empty for rule-based mode)* |
| `LLM_MODEL` | empty | Model name (e.g., `deepseek-flash`) |
| `LLM_TIMEOUT_S` | `12` | Per-call LLM timeout in seconds before fallback to rules |
| `CORS_ALLOW_ORIGINS` | empty (off) | Comma-separated dev origins (e.g., `http://localhost:5173`) |
| `FRONTEND_DIST` | pre-set in image | Optional override path to built frontend bundle |

*All three `LLM_*` variables must be set together to enable LLM mode.*

### API Routes (No Authentication Required)

| Endpoint | Description |
|---|---|
| `GET /` | Web UI (built frontend) |
| `GET /health` | Healthcheck → `200 OK`, `{"status": "ok"}` |
| `POST /api/search` | Natural-language and/or structured search, persona, pagination (`limit`, `offset`) |
| `GET /api/hotels/{hotel_id}/explain` | Explanation of hotel fit, trade-offs, and evidence |
| `GET /api/hotels/{hotel_id}/questions` | Agent questions & simulated hotelier replies (read-only) |
| `GET /api/hotels/{hotel_id}/report` | Compact "how data was collected" report |
| `GET /api/hotels/{hotel_id}/trace` | Raw agent execution trace |

Full contract: `docs/02-architecture/search-api-contract.md`. Container logs go to stdout (`docker compose logs app`).

### Rebuilding Data from Raw Sources (Optional)
Precomputed data (`data/demo.sqlite`) is bundled for instant startup. Raw OSM/GTFS/noise dumps are excluded from git (`data/raw/`). To re-ingest from scratch (requires network + Python deps from `backend/requirements.txt`):

```bash
python -X utf8 backend/pipeline/ingest_hotels.py
python -X utf8 backend/pipeline/extract_zone_osm.py
python -X utf8 backend/pipeline/extract_zone_gtfs.py
make collect
```

Full guide: `docs/02-architecture/ml-engineer-guide.md` *(not re-run on a clean clone during README authoring)*.

---

## 📁 Repository Structure

```text
├── README.md                              # Project overview & documentation (this file)
├── backend/
│   ├── agents/llm_client.py               # Optional OpenAI-compatible LLM client + validation
│   ├── pipeline/                          # OSM, noise map, GTFS ingestion & collection scripts
│   ├── search/ranking.py                  # Stage A filtering & Stage B persona scoring
│   └── requirements.txt                   # Pinned Python dependencies
├── frontend/
│   ├── src/services/demoAvailability.ts   # Deterministic mock availability logic
│   └── package-lock.json                  # Pinned Node dependencies
├── registry/
│   ├── characteristics/                   # 8 attribute definitions & query synonyms
│   └── sources/                           # Data source metadata & provenance rules
├── data/
│   ├── demo.sqlite                        # Precomputed characteristics DB
│   ├── demo_prices.yaml                   # Mock pricing rules
│   ├── hotelier_profiles/                 # Simulated replies (10 key hotels)
│   ├── key_hotels.yaml                    # List of 10 key hotels
│   └── zone.yaml                          # Berlin 1 km search zone definition
├── eval/                                  # labels.csv, metrics.md, collect-summary.md, llm-smoke.md
├── docs/                                  # Architecture specs, API contract, presentation & assets
├── Dockerfile                             # 3-stage non-root build (Python 3.12.8 + Node 22.11.0)
├── docker-compose.yml                     # Single-service Compose setup (port 8080, linux/amd64)
├── docker-compose.override.example.yml    # Optional hot-reload dev override
├── Makefile                               # Developer & evaluation task shortcuts
├── ruff.toml                              # Python linter configuration
└── .env.example                           # Environment variable template (no real secrets)
```

---

## 📜 Data Sources, Licenses & Privacy

- **OpenStreetMap** (`© OpenStreetMap contributors`, Geofabrik Berlin extract) — [ODbL](https://www.openstreetmap.org/copyright). Derived datasets under `data/` are distributed under ODbL.
- **Berlin Strategic Noise Maps 2022** (Umweltatlas, Senatsverwaltung Berlin) — [dl-de-zero-2.0](https://www.govdata.de/dl-de/zero-2-0).
- **VBB GTFS** (Verkehrsverbund Berlin-Brandenburg) — [Datasets page](https://unternehmen.vbb.de/en/digital-services/datasets) *(license confirmation pending, `D-11`)*.
- **Demo/Simulated Content:** Prices, availability, payment flags, placeholder images, and hotelier replies are mocked/simulated and explicitly labeled in the UI and API.
- **Privacy:** In rule-based mode (default), no query data leaves the container. If LLM mode is enabled, query text, registry attribute keys, and hotelier reply text (during parsing) are sent to `LLM_BASE_URL`. Voice recognition uses the browser's Web Speech API (`ru-RU`) — audio never reaches the backend server. Only the query draft is stored in browser `localStorage`; there are no user accounts, and prototype `track()` analytics log only to the browser console.
