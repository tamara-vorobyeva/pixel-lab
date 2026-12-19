"""Deterministic tools (guide section 5). Each tool registers itself with @tool; the registry loader
checks `tools.<method>.tool` and `SourceDefinition.tool` against TOOLS (R-35).

A tool never invents data: no input -> ToolResult(value=None, completeness=0).
All thresholds and weights come from `params` (registry YAML), not from constants in code.
"""
from dataclasses import dataclass, field
from typing import Any, Callable

from pydantic import BaseModel, Field

TOOLS: dict[str, Callable] = {}


def tool(name: str):
    def deco(fn):
        if name in TOOLS and TOOLS[name] is not fn:
            raise ValueError(f"tool {name!r} registered twice")
        TOOLS[name] = fn
        return fn
    return deco


class ToolResult(BaseModel):
    value: Any | None = None             # None = no data
    completeness: float = Field(default=0.0, ge=0, le=1)
    evidence: dict = Field(default_factory=dict)
    source_version: str | None = None    # extract / feed date


def no_data(reason: str, **evidence) -> ToolResult:
    return ToolResult(value=None, completeness=0.0, evidence={"reason": reason, **evidence})


@dataclass
class ToolEnv:
    """Input data shared by all hotels. A missing source is None and the tools that need it return no_data."""
    geo: Any | None = None      # geodata.GeoData
    noise: Any | None = None    # noise.NoisePoints
    gtfs: Any | None = None     # gtfs.GtfsIndex


@dataclass
class HotelContext:
    """What a tool knows about one hotel. Geometries are in EPSG:25833 (metres)."""
    hotel_id: str
    point: Any                     # shapely Point
    building: Any | None = None    # shapely (Multi)Polygon or None
    building_id: str | None = None
    facades: list | None = None    # list[Facade] from facade_exposure (depends_on: room_exposure)
    extra: dict = field(default_factory=dict)


def _register_all() -> None:
    from . import facades, gtfs, noise, osm_features  # noqa: F401  (imports register the tools)


_register_all()
