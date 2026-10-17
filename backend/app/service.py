"""Application service: everything loaded once, analyses run in memory (ADR 0004)."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from neo4j import Driver

from app.analysis.flows import Flow, load_flows
from app.config import settings
from app.explanation import Explainer, Explanation, build_context
from app.extraction.extractor import ExtractionResult, TechniqueExtractor
from app.extraction.index import (
    TechniqueIndex,
    cache_file,
    load_technique_descriptions,
    procedure_examples,
    technique_of,
    technique_text,
)
from app.ingest.attack_import import fetch_bundle
from app.llm import LLMError, OllamaChatClient, OllamaEmbeddingClient
from app.analysis.mitigation import Mitigation, MitigationScore, load_mitigations, rank_mitigations
from app.analysis.patterns import PatternStore, TechniqueInfo, load_pattern_store
from app.analysis.ranking import Candidate, Ranker, RankingConfig
from app.analysis.sequence import SequenceModel
from app.analysis.similarity import Match

log = logging.getLogger(__name__)

TACTICS_QUERY ="MATCH (t:Tactic) RETURN t.id AS id, t.name AS name, t.order AS order ORDER BY order"


@dataclass(frozen=True)
class Tactic:
    id: str
    name: str
    order: int


@dataclass(frozen=True)
class AnalysisResult:
    similar_patterns: list[Match]
    next_steps: list[Candidate]
    missed_steps: list[Candidate]
    mitigations: list[MitigationScore]


class UnknownTechniquesError(ValueError):
    def __init__(self, technique_ids: Iterable[str]) -> None:
        self.technique_ids = sorted(technique_ids)
        super().__init__(f"unknown techniques: {', '.join(self.technique_ids)}")


class ExtractionUnavailableError(RuntimeError):
    """Technique extraction needs the embedding model, which is not reachable."""


class ExplanationUnavailableError(RuntimeError):
    """The language model needed for the explanation is not reachable."""


class AnalysisService:
    def __init__(
        self,
        store: PatternStore,
        flows: Iterable[Flow],
        mitigations: Iterable[Mitigation],
        tactics: Iterable[Tactic],
        config: RankingConfig = RankingConfig(),
        extractor: TechniqueExtractor | None = None,
        explainer: Explainer | None = None,
    ) -> None:
        self.store = store
        self.mitigations = list(mitigations)
        self.tactics = list(tactics)
        self.ranker = Ranker(store, config, SequenceModel(flows, store.techniques))
        self.pattern_names = {p.id: p.name for p in store.patterns}
        self.extractor = extractor
        self.explainer = explainer

    @classmethod
    def from_neo4j(cls, driver: Driver) -> AnalysisService:
        rows, _, _ = driver.execute_query(TACTICS_QUERY)
        store = load_pattern_store(driver)
        return cls(
            store=store,
            flows=load_flows(driver),
            mitigations=load_mitigations(driver),
            tactics=[Tactic(r["id"], r["name"], r["order"]) for r in rows],
            extractor=_build_extractor(driver, store),
            explainer=Explainer(OllamaChatClient()),
        )

    def explain(
        self, observed: Mapping[str, float], platforms: Iterable[str] | None = None
    ) -> Explanation:
        """Analyse, then let the LLM explain only the retrieved subgraph (F7)."""
        if self.explainer is None:
            raise ExplanationUnavailableError("no language model configured")
        result = self.analyze(observed, platforms)
        context = build_context(
            observed,
            result,
            self.store.techniques,
            {t.order: t.name for t in self.tactics},
            self.pattern_names,
        )
        try:
            return self.explainer.explain(context)
        except LLMError as error:
            raise ExplanationUnavailableError(str(error)) from error

    def extract(self, text: str) -> ExtractionResult:
        if self.extractor is None:
            raise ExtractionUnavailableError("the embedding model was not reachable at startup")
        try:
            return self.extractor.extract(text)
        except LLMError as error:  # the search itself needs the embedding model
            raise ExtractionUnavailableError(str(error)) from error

    def analyze(
        self,
        observed: Mapping[str, float],
        platforms: Iterable[str] | None = None,
        top_n: int = 15,
    ) -> AnalysisResult:
        unknown = set(observed) - self.store.techniques.keys()
        if unknown:
            raise UnknownTechniquesError(unknown)
        result = self.ranker.rank(observed, platforms)
        return AnalysisResult(
            similar_patterns=result.similar_patterns[:10],
            next_steps=result.next_steps[:top_n],
            missed_steps=result.missed_steps[:top_n],
            # Critical defence points: expected number of blocked steps over all candidates
            mitigations=rank_mitigations(result.candidates, self.mitigations)[:10],
        )

    def search_techniques(self, query: str, limit: int = 20) -> list[TechniqueInfo]:
        """Techniques whose ID starts with, or whose name contains, the query."""
        query = query.strip().lower()
        matches = [
            info
            for info in self.store.techniques.values()
            if info.id.lower().startswith(query) or query in info.name.lower()
        ]
        # Exact ID first, then parent techniques before their sub-techniques
        matches.sort(key=lambda info: (info.id.lower() != query, info.id))
        return matches[:limit]

    def platforms(self) -> list[str]:
        return sorted({p for info in self.store.techniques.values() for p in info.platforms})


def _build_extractor(
    driver: Driver,
    store: PatternStore,
    procedures_per_technique: int = settings.procedure_examples_per_technique,
    embedding_model: str = settings.embedding_model,
    chat_model: str = settings.chat_model,
    decompose: bool = settings.extraction_decompose,
) -> TechniqueExtractor | None:
    """Embed technique descriptions and procedure examples (cached); None if Ollama is down."""
    descriptions = load_technique_descriptions(driver)
    names = {t: info.name for t, info in store.techniques.items()}
    documents = {t: technique_text(names[t], descriptions.get(t, "")) for t in names}
    if procedures_per_technique > 0:
        bundle = fetch_bundle(settings.data_dir / "enterprise-attack.json", settings.attack_stix_url)
        examples = procedure_examples(bundle, procedures_per_technique)
        documents.update({doc: text for doc, text in examples.items() if technique_of(doc) in names})
    try:
        index = TechniqueIndex.build(
            documents,
            OllamaEmbeddingClient(model=embedding_model),
            cache_file(settings.embedding_cache_dir, embedding_model),
            model=embedding_model,
        )
    except LLMError as error:
        log.warning("Technique extraction disabled: %s", error)
        return None
    return TechniqueExtractor(index, OllamaChatClient(model=chat_model), names, descriptions, decompose)
