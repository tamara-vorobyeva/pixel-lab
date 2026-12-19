"""HTTP API (docs/02-architecture/search-api-contract.md) on the real registry and data/demo.sqlite."""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.api.main import app  # noqa: E402

TEXT = "Хочу тихий номер недалеко от метро, до 15000 руб, на выходные"


@pytest.fixture(scope="module")
def client():
    import os
    for v in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"):
        os.environ.pop(v, None)
    with TestClient(app) as c:   # runs the startup (registry, db, prices, llm)
        yield c


def _ids(body):
    return [h["hotel_id"] for h in body["confirmed"] + body["not_confirmed"]]


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_characteristics_list_matches_registry(client):
    from backend.core.loader import load_registry
    r = client.get("/api/characteristics")
    assert r.status_code == 200
    items = r.json()
    reg = load_registry()
    assert {i["key"] for i in items} == set(reg.characteristics)
    assert all({"key", "title"} <= set(i) and i["title"] for i in items)


def test_search_text_without_llm_key(client):
    r = client.post("/api/search", json={"text": TEXT})
    assert r.status_code == 200
    body = r.json()
    assert body["parser"] == "rules"
    assert body["persona"] == "solo" and body["persona_source"] in ("query", "default")
    keys = {c["key"] for c in body["criteria"]}
    assert {"quiet_night", "budget", "dates", "guests"} <= keys
    assert body["found"] > 0 and body["total"] == body["found"] + body["excluded"]
    hotels = body["confirmed"] + body["not_confirmed"]
    assert hotels and all(h["price_is_demo"] is True for h in hotels)
    assert all("weights" not in h and "resolved" not in h for h in hotels)
    assert {"matches", "tradeoffs", "not_matching", "coverage", "columns"} <= set(hotels[0]["explanation"])
    assert isinstance(body["relaxations"], list)


def test_search_criteria_only(client):
    criteria = [{"key": "quiet_night", "value": True, "importance": "required", "source_text": "тихий"}]
    r = client.post("/api/search", json={"criteria": criteria, "persona": "family"})
    assert r.status_code == 200
    body = r.json()
    assert body["persona"] == "family" and body["persona_source"] == "request"
    by_key = {c["key"]: c for c in body["criteria"]}
    assert by_key["quiet_night"]["importance"] == "required" and by_key["quiet_night"]["source_text"] == "тихий"


def test_correction_changes_only_budget(client):
    first = client.post("/api/search", json={"text": TEXT}).json()
    r = client.post("/api/search", json={"text": "а теперь до 12000", "criteria": first["criteria"]})
    assert r.status_code == 200
    new = {c["key"]: c for c in r.json()["criteria"]}
    old = {c["key"]: c for c in first["criteria"]}
    assert new["budget"]["value"] == 12000 and old["budget"]["value"] == 15000
    assert {k: v for k, v in new.items() if k != "budget"} == {k: v for k, v in old.items() if k != "budget"}


def test_limit_offset_do_not_overlap(client):
    head = client.post("/api/search", json={"text": TEXT, "limit": 5}).json()
    tail = client.post("/api/search", json={"text": TEXT, "offset": 5}).json()
    a, b = _ids(head), _ids(tail)
    assert len(a) == 5 and not set(a) & set(b)
    assert len(a) + len(b) == head["found"] == tail["found"]


def test_search_errors(client):
    assert client.post("/api/search", json={}).status_code == 400
    assert client.post("/api/search", json={"text": "  "}).status_code == 400
    bad = client.post("/api/search", json={"criteria": [{"key": "made_up", "value": True, "importance": "preferred"}]})
    assert bad.status_code == 422
    assert client.post("/api/search", json={"text": TEXT, "persona": "alien"}).status_code == 422


def test_unknown_hotel(client):
    assert client.get("/api/hotels/nope/explain", params={"persona": "solo"}).status_code == 404
    assert client.get("/api/hotels/nope/report").status_code == 404
    assert client.get("/api/hotels/nope/questions").json() == []
    assert client.get("/api/hotels/nope/trace").json() == []


def test_hotel_endpoints(client):
    hid = _ids(client.post("/api/search", json={"text": TEXT, "limit": 1}).json())[0]
    ex = client.get(f"/api/hotels/{hid}/explain", params={"persona": "solo"})
    assert ex.status_code == 200 and "columns" in ex.json()
    assert client.get(f"/api/hotels/{hid}/explain", params={"persona": "x"}).status_code == 422
    assert "summary" in client.get(f"/api/hotels/{hid}/report").json()
    assert isinstance(client.get(f"/api/hotels/{hid}/trace").json(), list)
    qs = client.get(f"/api/hotels/{hid}/questions").json()
    assert all(q["simulated"] is True for q in qs)
