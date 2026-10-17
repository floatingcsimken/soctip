"""Request and response models of the REST API (the contract with the frontend)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ObservedTechnique(BaseModel):
    technique_id: str
    confidence: float = Field(default=1.0, gt=0, le=1)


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


class ExplainedStepOut(BaseModel):
    technique_id: str
    name: str
    why: str


class RecommendedActionOut(BaseModel):
    mitigation_id: str
    name: str
    action: str


class ExplainResponse(BaseModel):
    summary: str
    next_steps: list[ExplainedStepOut]
    actions: list[RecommendedActionOut]
    caveats: str
    context: str  # exactly what the language model was given
    dropped_items: int  # answer items that referred to IDs outside the context


class TacticOut(BaseModel):
    id: str
    name: str
    order: int
