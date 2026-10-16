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
    similar_patterns: list[SimilarPatternOut]
    next_steps: list[CandidateOut]
    missed_steps: list[CandidateOut]
    mitigations: list[MitigationOut]


class TacticOut(BaseModel):
    id: str
    name: str
    order: int
