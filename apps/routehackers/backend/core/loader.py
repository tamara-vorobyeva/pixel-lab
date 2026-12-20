"""Registry loader: reads registry/{characteristics,sources,personas}/*.yaml, validates by schema
and checks cross-references. Errors surface at startup, not at runtime (guide section 2).

Run from the repo root: .venv/Scripts/python -X utf8 -m backend.core.loader
"""
import logging
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from pydantic import ValidationError

from ..tools import TOOLS
from .schemas import CharacteristicDefinition, PersonaDefinition, SourceDefinition

log = logging.getLogger(__name__)

REGISTRY_DIR = Path(__file__).resolve().parents[2] / "registry"

# Tools register themselves with @tool in backend/tools (R-35); references are checked against that registry.
KNOWN_TOOLS = frozenset(TOOLS)


class RegistryError(Exception):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("registry is invalid:\n  - " + "\n  - ".join(errors))


@dataclass
class Registry:
    characteristics: dict[str, CharacteristicDefinition] = field(default_factory=dict)
    sources: dict[str, SourceDefinition] = field(default_factory=dict)
    personas: dict[str, PersonaDefinition] = field(default_factory=dict)


def _read(directory: Path, model, errors: list[str], failed: set[str]) -> dict:
    items: dict = {}
    for path in sorted(directory.glob("*.yaml")):
        try:
            obj = model.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        except (ValidationError, yaml.YAMLError) as e:
            errors.append(f"{path.name}: {e}")
            failed.add(path.stem)
            continue
        ident = getattr(obj, "id", None) or obj.key
        if ident != path.stem:
            errors.append(f"{path.name}: id/key {ident!r} must equal the file name")
        items[ident] = obj
    return items


def source_for_method(c: CharacteristicDefinition, method: str, sources: dict[str, SourceDefinition]) -> str | None:
    """Which source of `c.sources` a method reads (no explicit field in the contract):
    hotelier -> the source with access `hotelier`; otherwise the one source whose SourceDefinition.tool is the
    method's tool; otherwise the source at the same position as the method among non-hotelier sources.
    Raises ValueError when the match is ambiguous."""
    srcs = [s for s in c.sources if s in sources]
    if method == "hotelier":
        found = [s for s in srcs if sources[s].access == "hotelier"]
    else:
        spec = c.tools.get(method)
        found = [s for s in srcs if spec and sources[s].tool == spec.tool]
        if not found:
            auto_methods = [m for m in c.methods if m != "hotelier"]
            auto_sources = [s for s in srcs if sources[s].access != "hotelier"]
            i = auto_methods.index(method) if method in auto_methods else -1
            found = [auto_sources[i]] if 0 <= i < len(auto_sources) else []
    if len(found) > 1:
        raise ValueError(f"method {method} matches several sources {found}")
    return found[0] if found else None


def load_registry(root: Path = REGISTRY_DIR, known_tools: frozenset[str] = KNOWN_TOOLS) -> Registry:
    errors: list[str] = []
    failed: set[str] = set()  # files that did not parse: references to them are not reported again
    reg = Registry(
        characteristics=_read(root / "characteristics", CharacteristicDefinition, errors, failed),
        sources=_read(root / "sources", SourceDefinition, errors, failed),
        personas=_read(root / "personas", PersonaDefinition, errors, failed),
    )
    for c in reg.characteristics.values():
        for s in c.sources:
            if s not in reg.sources and s not in failed:
                errors.append(f"{c.key}: source {s!r} is not in registry/sources")
        for m, spec in c.tools.items():
            if spec.tool not in known_tools:
                errors.append(f"{c.key}: tool {spec.tool!r} (method {m}) is unknown")
        if not any(s in failed for s in c.sources):
            for m in c.methods:
                try:
                    if source_for_method(c, m, reg.sources) is None:
                        errors.append(f"{c.key}: method {m} has no source in `sources`")
                except ValueError as e:
                    errors.append(f"{c.key}: {e}")
        for d in c.depends_on:
            if d == c.key:
                errors.append(f"{c.key}: depends on itself")
            elif d not in reg.characteristics and d not in failed:
                errors.append(f"{c.key}: depends_on {d!r} does not exist")
    for src in reg.sources.values():
        if src.tool is not None and src.tool not in known_tools:
            errors.append(f"source {src.id}: tool {src.tool!r} is unknown")
    for p in reg.personas.values():
        for k in p.weights:
            c = reg.characteristics.get(k)
            if c is None and k in failed:
                continue
            if c is None:
                errors.append(f"persona {p.key}: characteristic {k!r} does not exist")
            elif c.scoring is None:
                errors.append(f"persona {p.key}: {k!r} has a weight but scoring is null")
    if errors:
        raise RegistryError(errors)
    log.info("registry loaded: %d characteristics, %d sources, %d personas",
             len(reg.characteristics), len(reg.sources), len(reg.personas))
    return reg


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    try:
        r = load_registry()
        print("OK:", sorted(r.characteristics), sorted(r.sources), sorted(r.personas))
    except RegistryError as e:
        print(e)
        raise SystemExit(1)
