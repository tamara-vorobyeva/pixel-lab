"""Pydantic schemas for the registries (CLAUDE.md section 6). Cross-file checks live in loader.py."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Method = Literal["computed_geo", "open_data", "hotelier", "text_extracted"]
Scope = Literal["hotel", "room", "facade", "floor"]
ValueType = Literal["bool", "enum", "number", "score_0_1", "text"]
HotelierRole = Literal["value", "evidence_only", "duration"]
Persona = Literal["business", "family", "solo"]
Relevance = Literal["high", "medium", "low"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Scoring(Strict):
    """R-20: how a value becomes a 0-1 score. Which fields are required depends on value_type."""
    higher_is_better: bool = True
    good: float | None = None
    bad: float | None = None
    enum_scores: dict[str, float] | None = None


class ToolSpec(Strict):
    tool: str
    params: dict = Field(default_factory=dict)


class ConfidenceWhen(Strict):
    completeness_gte: float | None = Field(default=None, ge=0, le=1)
    evidence_flag: str | None = None


class ConfidenceRule(Strict):
    when: ConfidenceWhen
    value: float = Field(ge=0, le=1)
    basis: str
    status: Literal["inferred"] | None = None


class ConfidenceRules(Strict):
    """YAML shape: `<method>: [rule, ...]` for each method plus `min_completeness` (R-23)."""
    min_completeness: float = Field(ge=0, le=1)
    by_method: dict[str, list[ConfidenceRule]] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def _split(cls, data):
        if not isinstance(data, dict):
            return data
        if "by_method" in data:
            raise ValueError("by_method is internal; list methods directly under confidence_rules")
        data = dict(data)
        if "min_completeness" not in data:
            raise ValueError("min_completeness is required")
        return {"min_completeness": data.pop("min_completeness"), "by_method": data}


class CharacteristicDefinition(Strict):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    title: str
    description: str
    scope: Scope
    value_type: ValueType
    unit: str | None = None
    methods: list[Method] = Field(min_length=1)
    sources: list[str] = Field(min_length=1)
    tools: dict[str, ToolSpec] = Field(default_factory=dict)
    depends_on: list[str] = Field(default_factory=list)
    scoring: Scoring | None = None
    confidence_rules: ConfidenceRules
    conflict_tolerance: float = Field(default=0.3, ge=0, le=1)
    ttl_days: int = Field(gt=0)
    hotelier_question: str | None = None
    hotelier_role: HotelierRole = "value"
    query_synonyms: list[str] = Field(default_factory=list)
    persona_relevance: dict[Persona, Relevance] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check(self):
        methods = set(self.methods)
        for m in self.tools:
            if m not in methods:
                raise ValueError(f"tools has method {m!r} that is not in methods")
        for m in self.confidence_rules.by_method:
            if m not in methods:
                raise ValueError(f"confidence_rules has method {m!r} that is not in methods")
        for m in self.methods:
            if m != "hotelier" and m not in self.tools:
                raise ValueError(f"method {m!r} has no entry in tools")
            if m != "hotelier" and not self.confidence_rules.by_method.get(m):
                raise ValueError(f"method {m!r} has no confidence_rules")
        if "hotelier" in self.tools:
            raise ValueError("hotelier has no tool")
        if self.scoring is not None:
            self._check_scoring(self.scoring)
        return self

    def _check_scoring(self, s: Scoring):
        vt = self.value_type
        if vt == "number":
            if s.good is None or s.bad is None:
                raise ValueError("scoring: number requires good and bad")
            if s.higher_is_better and not s.good > s.bad:
                raise ValueError("scoring: higher_is_better=true requires good > bad")
            if not s.higher_is_better and not s.good < s.bad:
                raise ValueError("scoring: higher_is_better=false requires good < bad")
        elif vt == "enum":
            if not s.enum_scores:
                raise ValueError("scoring: enum requires enum_scores")
            if any(not 0 <= v <= 1 for v in s.enum_scores.values()):
                raise ValueError("scoring: enum_scores must be in 0..1")
        elif vt == "text":
            raise ValueError("scoring: text values are not scored; use scoring: null")


class SourceDefinition(Strict):
    id: str
    name: str
    provider_url: str | None = None
    access: Literal["api", "download_extract", "wfs", "portal_dataset", "hotelier"]
    license: str
    cost: Literal["free", "freemium", "paid"]
    coverage: list[str] = Field(min_length=1)
    update_frequency: str
    tool: str | None = None
    verified_on: str


class PersonaDefinition(Strict):
    key: str
    title: str
    weights: dict[str, float]
    demo_weights: dict[str, float] = Field(default_factory=dict)
    defaults: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def _sum(self):
        total = sum(self.weights.values()) + sum(self.demo_weights.values())
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"weights + demo_weights must sum to 1, got {total:.4f}")
        if any(v < 0 for v in [*self.weights.values(), *self.demo_weights.values()]):
            raise ValueError("weights must be non-negative")
        return self
