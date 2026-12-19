"""HTTP API (docs/02-architecture/search-api-contract.md): wiring only - parsing, ranking and explanation
live in backend/agents/query_interpreter.py and backend/search/*. The registry, the database, the prices
and the LLM client are loaded once at startup (contract section 5); an invalid registry stops the start."""
import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..agents import query_interpreter as qi
from ..agents.llm_client import get_llm
from ..core.loader import load_registry
from ..search import explain as explain_mod
from ..search import ranking, store, trace

log = logging.getLogger("backend.api")

ROOT = Path(__file__).resolve().parents[2]
BASE_KEYS = {"accommodation_type", "budget", "dates", "guests"}
Persona = Literal["business", "family", "solo"]
Importance = Literal["required", "preferred", "default"]


class State:
    """Everything loaded at startup; filled by `lifespan`."""
    reg = None
    conn = None
    llm = None
    hotels: dict = {}
    values: dict = {}
    prices: dict = {}


state = State()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    state.reg = load_registry()          # RegistryError stops the start (contract section 5, item 5)
    state.conn = store.open_db()
    state.prices = store.load_prices()
    state.hotels = store.load_hotels(state.conn)
    state.values = store.load_values(state.conn)
    state.llm = get_llm()
    if state.llm is None:
        log.info("LLM: off (no key) — rules")
    else:
        log.info("LLM: on (%s)", os.environ.get("LLM_MODEL", "").strip())
    log.info("loaded: %d characteristics, %d hotels", len(state.reg.characteristics), len(state.hotels))
    dist = _dist_dir()
    if not dist.is_dir():
        log.warning("frontend build not found at %s: serving the API only", dist)
    yield
    state.conn.close()


app = FastAPI(title="СО!звездие API", lifespan=lifespan)

_origins = [o.strip() for o in os.environ.get("CORS_ALLOW_ORIGINS", "").split(",") if o.strip()]
if _origins:   # development only (CLAUDE.md section 8): off unless the variable is set
    app.add_middleware(CORSMiddleware, allow_origins=_origins, allow_methods=["*"], allow_headers=["*"])


# ------------------------------------------------------------------ request models

class CriterionIn(BaseModel):
    key: str
    value: Any = None
    importance: Importance = "preferred"
    source_text: str | None = None


class SearchRequest(BaseModel):
    text: str | None = None
    criteria: list[CriterionIn] | None = None
    persona: Persona | None = None
    now: date | None = None
    limit: int | None = Field(default=None, ge=0)
    offset: int = Field(default=0, ge=0)


def _to_criteria(items: list[CriterionIn]) -> list[qi.SearchCriterion]:
    unknown = [c.key for c in items if c.key not in BASE_KEYS and c.key not in state.reg.characteristics]
    if unknown:
        raise HTTPException(422, f"unknown criterion key: {', '.join(unknown)}")
    return [qi.SearchCriterion(c.key, c.value, c.importance, c.source_text) for c in items]


# ------------------------------------------------------------------ serialisation

def _rank_json(rank: ranking.HotelRank, criteria: list[qi.SearchCriterion]) -> dict:
    return {
        "hotel_id": rank.hotel_id, "name": rank.name, "accommodation_type": rank.accommodation_type,
        "score": rank.score, "confirmed": rank.confirmed, "not_confirmed_keys": rank.not_confirmed_keys,
        "price_from": rank.price_from, "price_to": rank.price_to, "price_known": rank.price_known,
        "price_is_demo": True, "over_budget": rank.over_budget, "budget": rank.budget,
        "explanation": asdict(explain_mod.explain(state.reg, rank, criteria)),
    }


def _criterion_json(c: qi.SearchCriterion) -> dict:
    return {"key": c.key, "value": c.value, "importance": c.importance, "source_text": c.source_text}


# ------------------------------------------------------------------ endpoints

@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/api/characteristics")
async def characteristics():
    """key -> title and one-sentence description from the registry, so the UI does not keep its own copy (obligatory task 4)."""
    return [{"key": c.key, "title": c.title, "description": c.description} for c in state.reg.characteristics.values()]


@app.post("/api/search")
async def search(req: SearchRequest):
    reg = state.reg
    text = (req.text or "").strip()
    if not text and not req.criteria:
        raise HTTPException(400, "either text or criteria is required")
    if req.criteria is not None:
        previous = _to_criteria(req.criteria)
    inferred = None
    if text and req.criteria:        # correction (R-54): the new phrase replaces criteria with the same key
        res = await asyncio.to_thread(qi.interpret_correction, text, previous, reg, state.llm, req.now)
        criteria, inferred, parser = res.criteria, res.persona, res.parser
        # a persona named in the new phrase is returned instead of the one from the request
        requested = None if inferred else req.persona
    elif text:                       # new search
        res = await asyncio.to_thread(qi.interpret, text, reg, state.llm, req.now)
        criteria, inferred, parser = res.criteria, res.persona, res.parser
        # words are the truth (PM 28.10.2026): a persona named in the phrase wins over the one picked in the header
        requested = None if inferred else req.persona
    else:                         # chip edit: criteria as they are, nothing is parsed
        criteria, parser, requested = previous, ("llm" if state.llm else "rules"), req.persona
    persona, persona_source = qi.resolve_persona(requested, inferred)
    criteria = qi.apply_persona_defaults(criteria, reg.personas[persona].defaults, req.now)

    result = ranking.search(reg, criteria, persona, state.hotels, state.values, state.prices)
    items = ranking.page(result, req.limit, req.offset)
    relax = ranking.relaxations(reg, criteria, persona, state.hotels, state.values, state.prices)
    found = len(result.confirmed) + len(result.not_confirmed)
    shown = [_rank_json(r, criteria) for r in items]
    return {
        "parser": parser, "persona": persona, "persona_source": persona_source,
        "criteria": [_criterion_json(c) for c in criteria],
        "confirmed": [h for h in shown if h["confirmed"]],
        "not_confirmed": [h for h in shown if not h["confirmed"]],
        "found": found, "excluded": result.excluded, "total": found + result.excluded,
        "relaxations": [asdict(r) for r in relax],
    }


def _hotel_or_404(hotel_id: str) -> dict:
    hotel = state.hotels.get(hotel_id)
    if hotel is None:
        raise HTTPException(404, f"hotel not found: {hotel_id}")
    return hotel


@app.get("/api/hotels/{hotel_id}/explain")
async def hotel_explain(hotel_id: str, persona: Persona, criteria: str | None = None):
    hotel = _hotel_or_404(hotel_id)
    crit: list[qi.SearchCriterion] = []
    if criteria:
        try:
            crit = _to_criteria([CriterionIn(**c) for c in json.loads(criteria)])
        except (ValueError, TypeError) as e:
            raise HTTPException(422, f"criteria must be a JSON list of criteria: {e}")
    reg = state.reg
    resolved = ranking.resolve_hotel(reg, state.values.get(hotel_id, []))
    price = state.prices.get(hotel_id)
    a = ranking.stage_a(hotel, resolved, crit, price, reg)
    budget = next((c.value for c in crit if c.key == "budget"), None)
    rank = ranking.stage_b(hotel_id, hotel, resolved, reg.personas[persona].weights, a, price, budget)
    return asdict(explain_mod.explain(reg, rank, crit))


@app.get("/api/hotels/{hotel_id}/questions")
async def hotel_questions(hotel_id: str):
    return store.load_questions(state.conn, hotel_id)


@app.get("/api/hotels/{hotel_id}/report")
async def hotel_report(hotel_id: str):
    _hotel_or_404(hotel_id)
    return trace.report_for_hotel(state.reg, state.conn, hotel_id, state.values.get(hotel_id, []))


@app.get("/api/hotels/{hotel_id}/trace")
async def hotel_trace(hotel_id: str):
    return trace.load_trace(state.conn, hotel_id)


# ------------------------------------------------------------------ frontend (last: it must not shadow the API)

def _dist_dir() -> Path:
    return Path(os.environ.get("FRONTEND_DIST") or ROOT / "frontend" / "dist")


if _dist_dir().is_dir():
    app.mount("/", StaticFiles(directory=_dist_dir(), html=True), name="frontend")
