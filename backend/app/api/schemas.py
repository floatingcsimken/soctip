"""Request and response models of the REST API (the contract with the frontend)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ObservedTechnique(BaseModel):
    technique_id: str = Field(description="ATT&CK technique ID, e.g. T1558.003")
    confidence: float = Field(default=1.0, gt=0, le=1, description="How sure the observation is")


class AnalyzeRequest(BaseModel):
    observed: list[ObservedTechnique] = Field(min_length=1)
    platforms: list[str] = []


class PatternRef(BaseModel):
    id: str
    name: str


class TechniqueOut(BaseModel):
    id: str
    name: str
    parent: str | None
    tactic_orders: list[int]
    platforms: list[str]


class SimilarPatternOut(BaseModel):
    id: str
    name: str
    kind: str
    similarity: float
    shared_techniques: list[str]


class CandidateOut(BaseModel):
    technique_id: str
    name: str
    probability: float
    lift: float
    phase: str
    tactic_orders: list[int]
    supporting_patterns: list[PatternRef]


class MitigationOut(BaseModel):
    id: str
    name: str
    description: str
    coverage: float
    covered_techniques: list[str]


class AnalyzeResponse(BaseModel):
    observed: list[TechniqueOut]  # the input techniques with their tactics (for the graph)
    similar_patterns: list[SimilarPatternOut]
    next_steps: list[CandidateOut]
    missed_steps: list[CandidateOut]
    mitigations: list[MitigationOut]


class ExtractRequest(BaseModel):
    text: str = Field(min_length=1, max_length=20_000)


class ExtractedTechniqueOut(BaseModel):
    technique_id: str
    name: str
    confidence: float
    reason: str
    source: str  # "llm": chosen by the model; "search": closest description only


class ExtractResponse(BaseModel):
    techniques: list[ExtractedTechniqueOut]
    suggestions: list[ExtractedTechniqueOut]
    llm_used: bool
    behaviors: list[str]  # English action sentences the search used
    translation: str


class ExtractEvent(BaseModel):
    """One line of /api/extract/stream: a started step, then the result or an error."""

    stage: Literal["decompose", "search", "select"] | None = None
    result: ExtractResponse | None = None
    error: str | None = None


class TacticOut(BaseModel):
    id: str
    name: str
    order: int
