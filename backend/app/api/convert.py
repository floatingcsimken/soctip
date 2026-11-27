"""Domain results -> response models of the REST API."""

from __future__ import annotations

from collections.abc import Iterable

from app.analysis.patterns import TechniqueInfo
from app.analysis.ranking import Candidate
from app.api.schemas import (
    AnalyzeResponse,
    ApplyStepOut,
    CandidateOut,
    ExtractedTechniqueOut,
    ExtractResponse,
    IndicatorOut,
    MitigationOut,
    ObservedTechnique,
    PatternRef,
    TechniqueOut,
)
from app.explain import explain_extracted
from app.extraction.extractor import ExtractedTechnique, ExtractionResult
from app.extraction.index import display_description
from app.service import AnalysisResult, AnalysisService


def observed_confidences(techniques: Iterable[ObservedTechnique]) -> dict[str, float]:
    """Request items -> {normalised technique ID: confidence}."""
    return {t.technique_id.strip().upper(): t.confidence for t in techniques}


def technique_out(info: TechniqueInfo, description: str = "") -> TechniqueOut:
    return TechniqueOut(
        id=info.id,
        name=info.name,
        parent=info.parent,
        tactic_orders=list(info.tactic_orders),
        platforms=list(info.platforms),
        description=description,
    )


def _source(service: AnalysisService, pattern: str, technique: str) -> dict[str, str]:
    url, title = service.source(pattern, technique)
    return {"url": url, "source": title}


def analysis_response(
    service: AnalysisService, observed: Iterable[str], result: AnalysisResult
) -> AnalyzeResponse:
    def candidate_out(c: Candidate) -> CandidateOut:
        return CandidateOut(
            technique_id=c.technique_id,
            name=c.name,
            probability=c.probability,
            lift=c.lift,
            phase=c.phase,
            tactic_orders=list(service.store.techniques[c.technique_id].tactic_orders),
            supporting_patterns=[
                PatternRef(id=p, name=service.pattern_names.get(p, p), **_source(service, p, c.technique_id))
                for p in c.supporting_patterns
            ],
            description=service.descriptions.get(c.technique_id, ""),
            explanation=result.explanations.get(c.technique_id, []),
        )

    return AnalyzeResponse(
        observed=[
            technique_out(service.store.techniques[t], service.descriptions.get(t, "")) for t in observed
        ],
        next_steps=[candidate_out(c) for c in result.next_steps],
        missed_steps=[candidate_out(c) for c in result.missed_steps],
        mitigations=[
            MitigationOut(
                id=s.mitigation.id,
                name=s.mitigation.name,
                description=display_description(s.mitigation.description),
                coverage=s.coverage,
                covered_techniques=list(s.covered_techniques),
                explanation=result.mitigation_explanations.get(s.mitigation.id, []),
                apply=[
                    ApplyStepOut(
                        technique_id=step.technique_id,
                        name=step.name,
                        probability=step.probability,
                        phase=step.phase,
                        platforms=list(step.platforms),
                        guidance=display_description(step.guidance),
                        references=list(step.references),
                    )
                    for step in result.apply_steps.get(s.mitigation.id, [])
                ],
            )
            for s in result.mitigations
        ],
    )


def extract_response(result: ExtractionResult) -> ExtractResponse:
    def out(e: ExtractedTechnique, chosen: bool) -> ExtractedTechniqueOut:
        return ExtractedTechniqueOut(
            technique_id=e.technique_id,
            name=e.name,
            confidence=e.confidence,
            reason=e.reason,
            source=e.source,
            explanation=explain_extracted(e, chosen, result.llm_used),
        )

    return ExtractResponse(
        techniques=[out(e, True) for e in result.techniques],
        suggestions=[out(e, False) for e in result.suggestions],
        llm_used=result.llm_used,
        behaviors=result.behaviors,
        translation=result.translation,
        language=result.language,
        truncated=result.truncated,
        tactic_tags=result.tactic_tags,
        unknown_tags=result.unknown_tags,
        indicators=[IndicatorOut(kind=i.kind, value=i.value) for i in result.indicators],
    )
