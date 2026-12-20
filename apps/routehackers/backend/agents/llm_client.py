"""OpenAI-compatible chat client on the standard library (no new dependency).

Configured by LLM_BASE_URL, LLM_API_KEY, LLM_MODEL. Without a key `get_llm()` returns None and every agent
runs its rule-based path: the system must work without a key [org]. The LLM never returns characteristic
values: the planner uses it to order tools from the registry, the hotelier agent to split a free-text
answer into fields, and every output is validated before use (unknown tools, quotes that are not in the
answer are dropped).
"""
import http.client
import json
import logging
import os
import re
import time
import urllib.error
import urllib.request

log = logging.getLogger(__name__)


class LLMClient:
    def __init__(self, base_url: str, api_key: str, model: str, timeout_s: float = 12):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout_s = timeout_s

    def chat_json(self, system: str, user: str) -> dict | None:
        """One chat call that must return a JSON object. Any failure -> None (caller falls back to rules)."""
        body = {"model": self.model, "temperature": 0,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions", data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"})
        t0 = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                text = json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"]
        except (OSError, http.client.HTTPException, TimeoutError, KeyError, IndexError, TypeError, ValueError) as e:
            code = e.code if isinstance(e, urllib.error.HTTPError) else None
            log.warning("LLM call failed (model=%s, %d ms, http=%s), falling back to rules: %s",
                        self.model, (time.monotonic() - t0) * 1000, code, type(e).__name__)
            return None
        log.info("LLM call ok (model=%s, %d ms)", self.model, (time.monotonic() - t0) * 1000)
        return parse_json_object(text)


def parse_json_object(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
    except ValueError:
        return None
    return obj if isinstance(obj, dict) else None


def get_llm() -> LLMClient | None:
    # the provider is not chosen yet (D-03): no defaults, all three variables are required
    key, base, model = (os.environ.get(v, "").strip() for v in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"))
    if not (key and base and model):
        return None
    # the frontend aborts after 30 s (client.ts), so the server must fall back to rules well before that
    try:
        timeout = float(os.environ.get("LLM_TIMEOUT_S", "") or 12)
    except ValueError:
        timeout = 12.0
    return LLMClient(base, key, model, timeout)
