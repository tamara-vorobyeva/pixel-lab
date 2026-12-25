**English** · [Русский](README.ru.md)

# ✨ Sozvezdie - Agentic Hotel Search from Open Geodata

**Author:** Tamara Vorobyeva · [LinkedIn](https://www.linkedin.com/in/tamara-vorobyeva) · [GitHub](https://github.com/tamara-vorobyeva)

**My role:** Analyst and Product Owner, solo after the team disbanded; I owned the scope, the data model, the ranking logic, the evaluation and the delivery. AI (Claude Code) helped design the architecture and wrote the code under my supervision.

> Built for Ostrovok Hackathon 2026, track "One Step to the Ideal Hotel". Independent hackathon project, not an official Ostrovok product. Prices, availability and hotelier answers are simulated and marked "Demo data". No personal data in this repository.

> **Status (December 2026):** hackathon prototype, not a launched product; deployed on Fly.io; UI in Russian. The hackathon DeepSeek key is revoked, so the live prototype runs on rule-based parsing without an LLM. Code is not published here.

<p align="center">
  <img src="docs/screenshots/01-start.jpg" alt="Early UI prototype: start screen with text and voice input" width="30%">
  <img src="docs/screenshots/02-query-chips.png" alt="Free-text query split into criteria chips that the user can confirm or edit" width="30%">
  <img src="docs/screenshots/03-persona-sliders.png" alt="Early UI prototype: persona switch and budget and walking-distance sliders" width="30%">
</p>

## 🔗 Links

### Solution

- [Live prototype](https://sozvezdie-routehackers.fly.dev) (UI in Russian; the first response can take a few seconds)

### Case

- [Pitch deck](https://drive.google.com/file/d/1Bzn6f5GFx_IhLn-weyVJnfs7ZJWffR8z/view?usp=drive_link)

## 📌 Business Case Overview

- **Problem.** Travellers choose hotels by coarse filters and star ratings, while comfort depends on details such as night noise, a courtyard-facing room or transit nearby.
- **Why not the obvious solution.** An LLM guessing these details from reviews can invent facts the user cannot check.
- **This project.** The user describes what matters; the system finds a hotel in Berlin and shows what is confirmed, inferred or unknown.

## 🎯 Objectives

- Compute hotel characteristics from open data, not from text, and store each value with its source, method, confidence, date and expiry.
- Rank hotels by persona profile (Business, Family, Solo) and explain why a hotel fits and what the trade-off is.
- Meet the organizers' technical requirements: Docker, one-command start, no secrets in the repository.

## 🏗 Architecture

```mermaid
flowchart LR
  Q[User query: text or voice] --> P[Query parser: LLM with rule-based fallback]
  P --> C[Criteria and persona weights]
  D[Open data: OSM, Berlin noise maps 2022, VBB GTFS] --> R[Characteristics registry]
  H[Hotelier answers, simulated] --> R
  C --> A[Stage A: filter]
  R --> A
  A --> B[Stage B: weighted score]
  B --> S[Constellation: top 5 with explanations]
```

<p align="center">
  <img src="assets/ranking.svg" alt="Stage A filtering, Stage B persona-weighted scoring, result order and the top-5 Constellation shortlist" width="90%">
</p>

## 🧩 Components

| Component | Role | Model / tool |
|---|---|---|
| Query parser | Turns free text into registry criteria | DeepSeek via OpenAI-compatible API, with validation and rule-based fallback |
| Characteristics registry | Stores every value with source, method, confidence, date and expiry | Python, SQLite |
| Geodata pipeline | Computes night quiet, room exposure and nearby infrastructure | OpenStreetMap (Geofabrik Berlin), Berlin strategic noise maps 2022 (Umweltatlas, WFS), VBB GTFS |
| Ranking | Filter stage plus weighted score by persona | Python |
| Web frontend | Criteria chips, personas, hotel cards with evidence | Node 22 |

## 🔄 How It Works

1. The user types or says a request, for example "a quiet hotel near a park".
2. The parser maps it to registry criteria; the user confirms or edits each chip.
3. Stage A excludes a hotel only on a confirmed mismatch; missing data or conflicting sources move it to an "Unconfirmed" block.
4. Stage B scores each hotel as the sum of persona weight × normalized value × confidence; an unknown value gives 0.
5. The top 5 form the "Constellation" shortlist; each card shows every value with its source and confidence.

<p align="center">
  <img src="docs/screenshots/04-hotel-result.png" alt="Hotel result with each criterion, its value and its confidence level" width="45%">
  <img src="docs/screenshots/05-sources.png" alt="How the data was collected: sources, checks and validity dates per criterion" width="45%">
</p>

## 🧪 Evaluation & Quality

- **Accuracy (orientation only).** 94% agreement with 70 manual labels for 10 key hotels (66 of 70): `quiet_night` 96%, `room_exposure` 93%.
- **Coverage.** 100% of the 56 hotels in the zone for six characteristics; 96% of building sides for `room_exposure`.
- **Noise check.** 9 of 10 independent building sides matched the noise-map method.
- **LLM smoke test on the real provider.** 5 of 6 queries parsed by the LLM; a nonsense query went to the rules; responses in 1.0-2.4 s.

**Hotelier clarification rate.** The noise-risk threshold on street-facing sides is 55 dB. The agent drafted questions for 51 of 56 hotels (91%) and for 9 of 10 key hotels.

| Characteristic | Hotels questioned | Reasons |
|---|---|---|
| `quiet_night` | 51 / 56 | 10 conflict · 1 low confidence · 40 geodata risk |
| `room_exposure` | 51 / 56 | 41 geodata risk · 10 unknown |
| `soundproofing` | 51 / 56 | 51 unknown (no open data source) |
| Other 5 characteristics | 0 / 56 | - |

**Container footprint** (measured 27 October 2026, Docker Desktop on Windows, one `app` container; recommended 1 CPU core, 512 MB RAM):

| Metric | Value |
|---|---|
| RAM | about 76-78 MB idle and after 30 consecutive searches |
| CPU | about 0.2% idle; up to 39% briefly at start-up |
| Image size | 387 MB (3-stage build, no Node or dev tools at runtime, non-root user) |
| External services | none: embedded SQLite, `/health` healthcheck |

## 🔌 API

| Endpoint | Description |
|---|---|
| `GET /` | Web UI |
| `GET /health` | Healthcheck: `200 OK`, `{"status": "ok"}` |
| `POST /api/search` | Natural-language and structured search, persona, pagination |
| `GET /api/hotels/{hotel_id}/explain` | Why the hotel fits, trade-offs and evidence |
| `GET /api/hotels/{hotel_id}/questions` | Agent questions and simulated hotelier answers |
| `GET /api/hotels/{hotel_id}/report` | Short report on how the data was collected |
| `GET /api/hotels/{hotel_id}/trace` | Raw agent execution trace |

## 🚧 Limitations

- **Small label set.** 70 labels are an orientation, not a reliable estimate; a quarter come from one hotel and ambiguous sides were left unlabelled, so accuracy is likely overstated.
- **No independent noise source.** The OSM noise estimate is calibrated on the noise map; `soundproofing` is excluded from accuracy.
- **Transport noise only.** The noise map does not cover bars and nightlife.
- **Simulated commercial data.** No Ostrovok API was available: prices, availability and hotelier answers are mock data.

## 🧰 Tools & AI Stack

- **Implementation:** Python 3.12, SQLite, web frontend on Node 22.
- **Data:** OpenStreetMap, Berlin strategic noise maps 2022, VBB GTFS.
- **AI in the product:** DeepSeek API, used only to parse queries and hotelier answers.
- **Platform:** Docker / Docker Compose, Fly.io.

## 🧭 How the Work Went

- **Scope.** 1 km around S-Bahn Hackescher Markt in Berlin, 56 hotels, three personas.
- **Architecture choice.** A registry with provenance and a two-stage ranking; the LLM parses but never produces hotel facts.
- **Governed implementation.** After the team disbanded on 27 October 2026, I completed and submitted the project alone.
- **Verification.** Manual labels, quality metrics and an LLM smoke test before hand-over.

## 👩‍💼 What I Did Myself

- Defined the product idea and designed the characteristics registry with the open-data source for each characteristic.
- Decided to keep conflicting sources side by side and flag the hotel, not average the values.
- Designed the ranking: filter stage, persona weights, "why it fits" and "trade-off" explanations.
- Labelled 70 building sides by hand, defined the quality metrics and documented their limits.

## 🤖 What I Did With AI

- Claude Code helped design the architecture and wrote the pipeline, ranking, API and frontend code under my supervision.
- In the product, DeepSeek parses queries and hotelier answers; its output is validated, and rules take over on failure.

## 📐 Key Decisions & Trade-offs

- **Night quiet from geodata, not from reviews** - the value can be traced to a source; cost: it reflects transport noise, not nightlife.
- **Conflicting sources kept side by side** - the user sees the disagreement; cost: some hotels land in "Unconfirmed".
- **Exclude only on a confirmed mismatch** - missing data does not hide a good hotel; cost: a longer result list.
- **LLM only for parsing, with a rule-based fallback** - the model never invents hotel facts; cost: less flexible phrasing when the rules take over.

## ✅ Results

- A deployed, working service on Fly.io and a one-command Docker setup, delivered as a solo participant.
- Submitted solo; 497 teams registered in the track; the organizers published no leaderboard.

## 🔒 Code

Code is not published in this repository; available on request.

## 📜 Data Sources & Licenses

Hotel list, building outlines, roads and venues: [OpenStreetMap](https://www.openstreetmap.org/copyright) (© OpenStreetMap contributors, ODbL); derived data is distributed under ODbL.

## 📁 Repository Structure

- `README.md`, `README.ru.md` - this case study in English and Russian
- `assets/` - logo, title illustration and ranking diagram
- `docs/screenshots/` - screenshots of the prototype

---

*This README shows how one analyst scoped, evaluated and delivered an explainable hotel-search prototype at a hackathon, with AI as the implementation partner.*

**Contact:** [LinkedIn](https://www.linkedin.com/in/tamara-vorobyeva) · License: MIT
