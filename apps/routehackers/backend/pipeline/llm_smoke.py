"""Smoke test of the real LLM (D-03): 6 queries through interpret() with and without the LLM -> eval/llm-smoke.md.

Reads .env itself (NAME=value lines). Never prints the key.
"""
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

QUERIES = ["тихий отель рядом с кафе", "обязательно рядом парк", "едем с детьми, нужна площадка",
           "командировка, рядом офисы и метро", "ывапр", "просто хороший отель"]


def load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        os.environ.setdefault(name.strip(), value.strip().strip('"').strip("'"))


def keys(res, with_importance: bool) -> str:
    items = [c for c in res.criteria if c.importance != "default"]
    return ", ".join(f"{c.key}({c.importance})" if with_importance else c.key for c in items) or "-"


def main() -> None:
    load_env(ROOT / ".env")
    from backend.agents import query_interpreter as qi
    from backend.agents.llm_client import get_llm
    from backend.core.loader import load_registry
    reg, llm = load_registry(), get_llm()
    rows, llm_ok, bad_keys = [], 0, []
    for q in QUERIES:
        rules = qi.interpret(q, reg, None)
        t0 = time.monotonic()
        res = qi.interpret(q, reg, llm)
        ms = int((time.monotonic() - t0) * 1000)
        llm_ok += res.parser == "llm"
        bad_keys += [c.key for c in res.criteria if c.key not in reg.characteristics
                     and c.key not in ("budget", "dates", "guests", "accommodation_type", "zone")]
        rows.append(f"| {q} | {res.parser} | {keys(res, True)} | {keys(rules, False)} | {ms} |")
    head = (f"# LLM smoke\n\nмодель: {llm.model if llm else 'нет ключа (правила)'}; "
            f"parser=llm в {llm_ok} из {len(QUERIES)}; ключи вне реестра: {bad_keys or 'нет'}\n\n"
            "| запрос | parser | ключи LLM (importance) | ключи правил | мс |\n|---|---|---|---|---|\n")
    out = head + "\n".join(rows) + "\n"
    (ROOT / "eval").mkdir(exist_ok=True)
    (ROOT / "eval" / "llm-smoke.md").write_text(out, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
