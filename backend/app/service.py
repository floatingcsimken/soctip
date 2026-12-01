"""Application service: everything loaded once, analyses run in memory (ADR 0004)."""

from __future__ import annotations

from typing import Any

import logging
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, replace

from neo4j import Driver

from app.analysis.flows import Flow, load_flows
from app.analysis.mitigation import (
    ApplyStep,
    Mitigation,
    MitigationScore,
    apply_steps,
    load_mitigations,
    rank_mitigations,
)
from app.analysis.patterns import PatternStore, is_preparation_only, load_pattern_store
from app.analysis.ranking import Candidate, Ranker, RankingConfig
from app.analysis.sequence import SequenceModel
from app.analysis.similarity import Match
from app.config import settings
from app.explain import (
    MITIGATION_NAMED,
    CandidateEvidence,
    MitigationEvidence,
    explain_candidate,
    explain_mitigation,
)
from app.extraction.extractor import (
    ExtractedTechnique,
    ExtractionResult,
    Progress,
    TechniqueExtractor,
    no_progress,
)
from app.extraction.index import (
    TechniqueIndex,
    bundle_file,
    cache_file,
    load_technique_descriptions,
    procedure_examples,
    technique_of,
    technique_text,
)
from app.extraction.indicators import find_indicators
from app.extraction.tags import parse_tags
from app.ingest.attack_import import Source, attack_page, load_attack_bundle, usage_sources
from app.llm import LLMError, OllamaEmbeddingClient, Provider, chat_client
from app.model_catalog import LOCAL_MODEL, ExtractionUnavailableError, ModelCatalog
from app.startup import STARTUP

log = logging.getLogger(__name__)

TACTICS_QUERY = "MATCH (t:Tactic) RETURN t.id AS id, t.name AS name, t.order AS order ORDER BY order"


@dataclass(frozen=True)
class Tactic:
    id: str
    name: str
    order: int


@dataclass(frozen=True)
class AnalysisResult:
    next_steps: list[Candidate]
    missed_steps: list[Candidate]
    mitigations: list[MitigationScore]
    explanations: dict[str, list[str]] = field(default_factory=dict)  # candidate ID -> points
    mitigation_explanations: dict[str, list[str]] = field(default_factory=dict)  # mitigation ID -> points
    apply_steps: dict[str, list[ApplyStep]] = field(default_factory=dict)  # mitigation ID -> how to apply


class UnknownTechniquesError(ValueError):
    def __init__(self, technique_ids: Iterable[str]) -> None:
        self.technique_ids = sorted(technique_ids)
        super().__init__(f"unknown techniques: {', '.join(self.technique_ids)}")


# As many steps as the UI shows: every next step in its table, the probably missed
# ones in the graph. The mitigations are ranked over all candidates all the same.
NEXT_STEPS_SHOWN = 15
MISSED_STEPS_SHOWN = 5


class AnalysisService:
    def __init__(
        self,
        store: PatternStore,
        flows: Iterable[Flow],
        mitigations: Iterable[Mitigation],
        tactics: Iterable[Tactic],
        config: RankingConfig = RankingConfig(),
        models: ModelCatalog | None = None,
        descriptions: Mapping[str, str] | None = None,
        sources: Mapping[tuple[str, str], Source] | None = None,
    ) -> None:
        self.store = store
        # The chat models of the extraction; without one, only the analysis works
        self.models = models or ModelCatalog()
        self.mitigations = list(mitigations)
        self.tactics = list(tactics)
        self.ranker = Ranker(store, config, SequenceModel(flows, store.techniques))
        self.pattern_names = {p.id: p.name for p in store.patterns}
        # ATT&CK descriptions of the techniques, with paragraphs, for display
        self.descriptions = dict(descriptions or {})
        self._tactic_names = {t.order: t.name for t in self.tactics}
        # (pattern, technique) -> the report ATT&CK cites for that use
        self._sources = dict(sources or {})

    @classmethod
    def from_neo4j(cls, driver: Driver) -> AnalysisService:
        started = time.perf_counter()
        rows, _, _ = driver.execute_query(TACTICS_QUERY)
        store = load_pattern_store(driver)
        flows = load_flows(driver)
        mitigations = load_mitigations(driver)
        bundle = load_attack_bundle()
        log.info(
            "Loaded from Neo4j in %.1f s: %d patterns, %d techniques, %d incidents, %d mitigations, %d tactics",
            time.perf_counter() - started,
            len(store.patterns),
            len(store.techniques),
            len(flows),
            len(mitigations),
            len(rows),
        )
        return cls(
            store=store,
            flows=flows,
            mitigations=mitigations,
            tactics=[Tactic(r["id"], r["name"], r["order"]) for r in rows],
            models=ModelCatalog(build_extractor(driver, store, bundle=bundle, progress=STARTUP.embedded), settings.cloud_models),
            descriptions=load_technique_descriptions(driver, display=True),
            sources=usage_sources(bundle),
        )

    def source(self, pattern: str, technique: str) -> tuple[str, str]:
        """(URL, title) of the report that says the pattern used the technique; without
        one (e.g. a use through the pattern's software), its ATT&CK page and no title."""
        cited = self._sources.get((pattern, technique))
        return (cited.url, cited.title) if cited else (attack_page(pattern), "")

    def extract(
        self,
        text: str,
        tags: str = "",
        progress: Progress = no_progress,
        model: str = LOCAL_MODEL,
    ) -> ExtractionResult:
        """Techniques from the text (language model) and from the alert's ATT&CK tags.

        Tagged techniques come first with full confidence; without text no model runs."""
        started = time.perf_counter()
        alert = parse_tags(tags, self.store.techniques, [(t.id, t.name) for t in self.tactics])
        # The text itself is not logged (it may be confidential), only its size
        log.info(
            "Extraction requested: model %s, %d characters of text, %d technique tags, %d tactic tags, "
            "%d unknown tags",
            model,
            len(text.strip()),
            len(alert.techniques),
            len(alert.tactics),
            len(alert.unknown),
        )
        if alert.unknown:
            log.info("Unknown tags (not in the loaded ATT&CK release): %s", ", ".join(alert.unknown))
        tagged = [
            ExtractedTechnique(
                technique, self.store.techniques[technique].name, 1.0, "alert tag", "tag", "tag", tag, 1.0
            )
            for technique, tag in alert.techniques.items()
        ]
        if text.strip():
            extractor = self.models.extractor_for(model)
            try:
                result = extractor.extract(text, progress=progress, tactic_hints=alert.tactics)
            except LLMError as error:  # the search itself needs the embedding model
                raise ExtractionUnavailableError(str(error)) from error
        else:
            result = ExtractionResult(llm_used=None)
        log.info("Extraction finished in %.1f s", time.perf_counter() - started)
        return replace(
            result,
            techniques=tagged + [e for e in result.techniques if e.technique_id not in alert.techniques],
            suggestions=[e for e in result.suggestions if e.technique_id not in alert.techniques],
            unknown_tags=alert.unknown,
            indicators=find_indicators(text),
        )

    def analyze(self, observed: Mapping[str, float]) -> AnalysisResult:
        """Techniques of the attacker's own preparation (platform PRE only) are never
        suggested: they happen on no system of the analyst, who cannot observe or block
        them. The evaluation ranks with the Ranker directly, so its results keep them."""
        started = time.perf_counter()
        unknown = set(observed) - self.store.techniques.keys()
        if unknown:
            log.info("Analysis rejected, unknown techniques: %s", ", ".join(sorted(unknown)))
            raise UnknownTechniquesError(unknown)
        result = self.ranker.rank(observed)
        candidates = [
            c for c in result.candidates if not is_preparation_only(self.store.techniques[c.technique_id].platforms)
        ]
        next_steps = [c for c in candidates if c.phase == "next"][:NEXT_STEPS_SHOWN]
        missed_steps = [c for c in candidates if c.phase == "missed"][:MISSED_STEPS_SHOWN]
        log.info(
            "Analysis of %d observed techniques (%s) -> %d candidates, top: %s, in %.0f ms",
            len(observed),
            ", ".join(sorted(observed)),
            len(candidates),
            next_steps[0].technique_id if next_steps else "-",
            (time.perf_counter() - started) * 1000,
        )
        # Critical defence points: expected number of blocked steps over all candidates
        mitigations = rank_mitigations(candidates, self.mitigations)[:10]
        by_id = {c.technique_id: c for c in candidates}
        probability = {t: c.probability for t, c in by_id.items()}
        return AnalysisResult(
            next_steps=next_steps,
            missed_steps=missed_steps,
            mitigations=mitigations,
            explanations={
                c.technique_id: explain_candidate(c, self._evidence(c, observed, result.similar_patterns))
                for c in [*next_steps, *missed_steps]
            },
            mitigation_explanations={
                s.mitigation.id: explain_mitigation(
                    s.coverage,
                    MitigationEvidence(
                        blocked=[
                            (f"{t} {self.store.techniques[t].name}", probability[t], by_id[t].phase)
                            for t in s.covered_techniques
                        ],
                    ),
                )
                for s in mitigations
            },
            # The same most probable candidates the explanation names, with ATT&CK's guidance
            apply_steps={
                s.mitigation.id: apply_steps(s, by_id, MITIGATION_NAMED)
                for s in mitigations
            },
        )

    def _evidence(
        self, candidate: Candidate, observed: Mapping[str, float], neighbours: list[Match]
    ) -> CandidateEvidence:
        technique = candidate.technique_id
        profiles = self.ranker.index.profiles
        having = [m for m in neighbours if technique in profiles[m.pattern.id]]  # most similar first
        together = self.ranker.used_together(technique, observed)
        followed = None
        if self.ranker.sequence is not None:
            counts = [(o, *self.ranker.sequence.followed(o, technique)) for o in observed]
            # Most cases first: a share of 1 in 3 incidents says less than 5 in 13
            best = max(counts, key=lambda c: (c[1], c[1] / c[2] if c[2] else 0.0, c[0]), default=None)
            if best and best[1] > 0:
                followed = (self._label(best[0]), best[1], best[2])
        current = self.ranker.latest_tactic(observed)
        return CandidateEvidence(
            neighbours=len(having),
            k=len(neighbours),
            closest=(having[0].pattern.name, having[0].similarity) if having else None,
            together=(self._label(together[0]), together[1]) if together else None,
            followed=followed,
            tactics=[
                self._tactic_names[o]
                for o in self.store.techniques[technique].tactic_orders
                if o in self._tactic_names
            ],
            current_tactic=self._tactic_names.get(current) if current is not None else None,
        )

    def _label(self, technique: str) -> str:
        return f"{technique} ({self.store.techniques[technique].name})"


def build_extractor(
    driver: Driver,
    store: PatternStore,
    procedures_per_technique: int = settings.procedure_examples_per_technique,
    embedding_model: str = settings.embedding_model,
    chat_model: str = settings.chat_model,
    decompose: bool = settings.extraction_decompose,
    chat_provider: Provider = "ollama",
    bundle: dict[str, Any] | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> TechniqueExtractor | None:
    """Embed technique descriptions and procedure examples (cached); None if Ollama is down.

    The app always builds it with the local model: a cloud model is used only when the
    analyst picks it for an extraction (ADR 0006). chat_provider is for the evaluation."""
    started = time.perf_counter()
    descriptions = load_technique_descriptions(driver)
    names = {t: info.name for t, info in store.techniques.items()}
    documents = {t: technique_text(names[t], descriptions.get(t, "")) for t in names}
    if procedures_per_technique > 0:
        examples = procedure_examples(bundle or load_attack_bundle(), procedures_per_technique)
        documents.update({doc: text for doc, text in examples.items() if technique_of(doc) in names})
    log.info("Search index: %d documents, embedding model %s", len(documents), embedding_model)
    try:
        index = TechniqueIndex.build(
            documents,
            OllamaEmbeddingClient(model=embedding_model),
            cache_file(settings.embedding_cache_dir, embedding_model),
            model=embedding_model,
            bundle_path=bundle_file(settings.embedding_bundle_dir, embedding_model),
            progress=progress,
        )
    except LLMError as error:
        log.warning("Technique extraction disabled (the analysis still works): %s", error)
        return None
    chat = chat_client(chat_provider, chat_model)
    log.info(
        "Technique extraction ready in %.1f s: chat model %s via %s, decomposition %s",
        time.perf_counter() - started,
        chat_model,
        chat_provider,
        "on" if decompose else "off",
    )
    return TechniqueExtractor(index, chat, names, descriptions, decompose)
