"""Domain results -> response models; shared by the REST API and the MCP server so
both interfaces return exactly the same data."""

from __future__ import annotations

from collections.abc import Iterable

from app.analysis.patterns import TechniqueInfo
from app.analysis.ranking import Candidate
from app.api.schemas import (
    AnalyzeResponse,
    CandidateOut,
    ExplainedStepOut,
    ExplainResponse,
    ExtractedTechniqueOut,
    ExtractResponse,
    MitigationOut,
    PatternRef,
    RecommendedActionOut,
    SimilarPatternOut,
    TechniqueOut,
)
from app.explanation import Explanation
from app.extraction.extractor import ExtractedTechnique, ExtractionResult
from app.service import AnalysisResult, AnalysisService


def technique_out(info: TechniqueInfo) -> TechniqueOut:
    return TechniqueOut(
        id=info.id,
        name=info.name,
        parent=info.parent,
        tactic_orders=list(info.tactic_orders),
        platforms=list(info.platforms),
    )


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
                PatternRef(id=p, name=service.pattern_names.get(p, p)) for p in c.supporting_patterns
            ],
        )

    return AnalyzeResponse(
        observed=[technique_out(service.store.techniques[t]) for t in observed],
        similar_patterns=[
            SimilarPatternOut(
                id=m.pattern.id,
                name=m.pattern.name,
                kind=m.pattern.kind,
                similarity=m.similarity,
                shared_techniques=list(m.shared_techniques),
            )
            for m in result.similar_patterns
        ],
        next_steps=[candidate_out(c) for c in result.next_steps],
        missed_steps=[candidate_out(c) for c in result.missed_steps],
        mitigations=[
            MitigationOut(
                id=s.mitigation.id,
                name=s.mitigation.name,
                description=s.mitigation.description,
                coverage=s.coverage,
                covered_techniques=list(s.covered_techniques),
            )
            for s in result.mitigations
        ],
    )


def extract_response(result: ExtractionResult) -> ExtractResponse:
    def out(e: ExtractedTechnique) -> ExtractedTechniqueOut:
        return ExtractedTechniqueOut(
            technique_id=e.technique_id,
            name=e.name,
            confidence=e.confidence,
            reason=e.reason,
            source=e.source,
        )

    return ExtractResponse(
        techniques=[out(e) for e in result.techniques],
        suggestions=[out(e) for e in result.suggestions],
        llm_used=result.llm_used,
        behaviors=result.behaviors,
        translation=result.translation,
    )


def explain_response(result: Explanation) -> ExplainResponse:
    return ExplainResponse(
        summary=result.summary,
        next_steps=[
            ExplainedStepOut(technique_id=s.technique_id, name=s.name, why=s.why) for s in result.next_steps
        ],
        actions=[
            RecommendedActionOut(mitigation_id=a.mitigation_id, name=a.name, action=a.action)
            for a in result.actions
        ],
        caveats=result.caveats,
        context=result.context,
        dropped_items=result.dropped_items,
    )
