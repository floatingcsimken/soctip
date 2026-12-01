"""Request and response models of the REST API (the contract with the frontend)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator


class HealthOut(BaseModel):
    """"ok" once the service is ready; while it loads, the stage and the index build's
    progress (the first build embeds every document, about an hour on a CPU)."""

    status: Literal["ok", "loading", "error"]
    stage: Literal["data", "index"] | None = None
    done: int | None = None
    total: int | None = None
    eta_seconds: float | None = None
    error: str | None = None


class ObservedTechnique(BaseModel):
    technique_id: str = Field(description="ATT&CK technique ID, e.g. T1558.003")
    confidence: float = Field(default=1.0, gt=0, le=1, description="How sure the observation is")


class AnalyzeRequest(BaseModel):
    observed: list[ObservedTechnique] = Field(min_length=1)


class PatternRef(BaseModel):
    id: str
    name: str
    url: str  # the report that says it used the technique, else its ATT&CK page ("" if none)
    source: str  # the title of that report ("" for the ATT&CK page)


class TechniqueOut(BaseModel):
    id: str
    name: str
    parent: str | None
    tactic_orders: list[int]
    platforms: list[str]
    description: str = ""  # the ATT&CK text, paragraphs separated by blank lines


class CandidateOut(BaseModel):
    technique_id: str
    name: str
    probability: float
    lift: float
    phase: str
    tactic_orders: list[int]
    supporting_patterns: list[PatternRef]
    description: str
    explanation: list[str]  # English points for the analyst: why this step, and why here


class ApplyStepOut(BaseModel):
    """How to apply a mitigation against one likely step; empty fields have no data."""

    technique_id: str
    name: str
    guidance: str  # ATT&CK's text for this mitigation and technique, markup removed


class MitigationOut(BaseModel):
    id: str
    name: str
    description: str
    coverage: float
    covered_techniques: list[str]  # most probable first
    explanation: list[str]  # English points for the analyst: why it is suggested here
    apply: list[ApplyStepOut]  # the most probable covered steps, how to apply it against each


class AnalyzeResponse(BaseModel):
    observed: list[TechniqueOut]  # the input techniques with their tactics (for the graph)
    next_steps: list[CandidateOut]
    missed_steps: list[CandidateOut]
    mitigations: list[MitigationOut]


class ExtractRequest(BaseModel):
    text: str = Field(default="", max_length=500)
    # ATT&CK tags of the alert, e.g. "attack.t1059.001, attack.execution" (Sigma) or T1059.001
    tags: str = Field(default="", max_length=2_000)
    # The chat model for the text: "local" or a cloud model's ID from /api/models
    model: str = Field(default="local", max_length=200)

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


class IndicatorOut(BaseModel):
    kind: Literal["url", "email", "ip", "hash", "path", "account", "file", "domain", "host"]
    value: str  # as written in the text (a defanged value stays defanged)


class ExtractResponse(BaseModel):
    techniques: list[ExtractedTechniqueOut]
    suggestions: list[ExtractedTechniqueOut]
    llm_used: bool | None  # None: there was no text, only tags
    behaviors: list[str]  # English action sentences the search used
    translation: str  # Hungarian text only: English text is not translated
    language: Literal["hu", "en"] | None  # detected; decides the path; None: no text
    truncated: bool  # only the start of a long text was read
    unknown_tags: list[str]  # tags that are no technique or tactic of the ATT&CK release
    indicators: list[IndicatorOut]  # concrete values of the text (IP, domain, hash, ...)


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


class TacticOut(BaseModel):
    id: str
    name: str
    order: int
