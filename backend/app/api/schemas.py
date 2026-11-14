"""Request and response models of the REST API (the contract with the frontend)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ObservedTechnique(BaseModel):
    technique_id: str = Field(description="ATT&CK technique ID, e.g. T1558.003")
    confidence: float = Field(default=1.0, gt=0, le=1, description="How sure the observation is")


class AnalyzeRequest(BaseModel):
    observed: list[ObservedTechnique] = Field(min_length=1)
    platforms: list[str] = []  # ATT&CK platforms
    environment: list[str] = Field(default=[], max_length=50)  # catalog IDs (/api/environments)


class PatternRef(BaseModel):
    id: str
    name: str


class TechniqueOut(BaseModel):
    id: str
    name: str
    parent: str | None
    tactic_orders: list[int]
    platforms: list[str]
    description: str = ""  # the ATT&CK text, paragraphs separated by blank lines


class SimilarPatternOut(BaseModel):
    id: str
    name: str
    kind: str
    similarity: float
    shared_techniques: list[str]
    explanation: list[str]  # English sentences: why this known attacker counts as similar


class CandidateOut(BaseModel):
    technique_id: str
    name: str
    probability: float
    lift: float
    phase: str
    tactic_orders: list[int]
    supporting_patterns: list[PatternRef]
    description: str
    explanation: list[str]  # English sentences: why this probability and this phase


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
    text: str = Field(default="", max_length=20_000)
    # ATT&CK tags of the alert, e.g. "attack.t1059.001, attack.execution" (Sigma) or T1059.001
    tags: str = Field(default="", max_length=2_000)
    # The chat model for the text: "local" or a cloud model's ID from /api/models
    model: str = Field(default="local", max_length=200)
    # The analyst's environment, catalog IDs from /api/environments (optional)
    environment: list[str] = Field(default=[], max_length=50)

    @model_validator(mode="after")
    def text_or_tags(self) -> ExtractRequest:
        if not self.text.strip() and not self.tags.strip():
            raise ValueError("give a text, tags or both")
        return self


class ExtractedTechniqueOut(BaseModel):
    technique_id: str
    name: str
    confidence: float
    reason: str
    # "llm": chosen by the model; "search": closest description only; "tag": alert tag
    source: str
    explanation: list[str]  # English sentences: why it was recognised or suggested


class ExtractResponse(BaseModel):
    techniques: list[ExtractedTechniqueOut]
    suggestions: list[ExtractedTechniqueOut]
    llm_used: bool | None  # None: there was no text, only tags
    behaviors: list[str]  # English action sentences the search used
    translation: str  # Hungarian text only: English text is not translated
    language: Literal["hu", "en"] | None  # detected; decides the path; None: no text
    truncated: bool  # only the start of a long text was read
    tactic_tags: list[str]  # tactics named by the tags (a hint for the selection step)
    unknown_tags: list[str]  # tags that are no technique or tactic of the ATT&CK release


class ExtractEvent(BaseModel):
    """One line of /api/extract/stream: a started step, then the result or an error."""

    stage: Literal["decompose", "search", "select"] | None = None
    result: ExtractResponse | None = None
    error: str | None = None


class ModelOut(BaseModel):
    id: str  # "local" or "<provider>:<model>"
    label: str
    cloud: bool  # the incident text is sent to the provider
    available: bool
    reason: str  # why it is not available


class EnvironmentItemOut(BaseModel):
    id: str
    label: str
    group: str
    platforms: list[str]  # the ATT&CK platforms it stands for


class TacticOut(BaseModel):
    id: str
    name: str
    order: int
