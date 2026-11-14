"""Application service: everything loaded once, analyses run in memory (ADR 0004)."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace

from neo4j import Driver

from app.analysis.flows import Flow, load_flows
from app.analysis.mitigation import Mitigation, MitigationScore, load_mitigations, rank_mitigations
from app.analysis.patterns import PatternStore, TechniqueInfo, load_pattern_store
from app.analysis.ranking import Candidate, Ranker, RankingConfig
from app.analysis.sequence import SequenceModel
from app.analysis.similarity import Match
from app.config import CloudModel, settings
from app.environment import is_preparation_only
from app.environment import resolve as resolve_environment
from app.explain import (
    CandidateEvidence,
    SharedTechnique,
    SimilarEvidence,
    explain_candidate,
    explain_similar,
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
    cache_file,
    load_technique_descriptions,
    procedure_examples,
    technique_of,
    technique_text,
)
from app.extraction.tags import parse_tags
from app.ingest.attack_import import load_attack_bundle
from app.llm import ChatClient, LLMError, OllamaEmbeddingClient, Provider, chat_client

log = logging.getLogger(__name__)

TACTICS_QUERY = "MATCH (t:Tactic) RETURN t.id AS id, t.name AS name, t.order AS order ORDER BY order"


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
    explanations: dict[str, list[str]] = field(default_factory=dict)  # candidate ID -> sentences
    pattern_explanations: dict[str, list[str]] = field(default_factory=dict)  # pattern ID -> sentences


class UnknownTechniquesError(ValueError):
    def __init__(self, technique_ids: Iterable[str]) -> None:
        self.technique_ids = sorted(technique_ids)
        super().__init__(f"unknown techniques: {', '.join(self.technique_ids)}")


class ExtractionUnavailableError(RuntimeError):
    """Technique extraction needs the embedding model, which is not reachable."""


class UnknownModelError(ValueError):
    """The request names a chat model that is not offered."""


LOCAL_MODEL = "local"  # the model ID of the default, local chat model


@dataclass(frozen=True)
class ModelOption:
    """A chat model the analyst can choose for the extraction (ADR 0006)."""

    id: str  # "local", or "<provider>:<model>"
    label: str
    provider: Provider
    model: str
    cloud: bool  # the incident text leaves the machine
    available: bool
    reason: str = ""  # why it is not available


def _has_key(provider: Provider) -> bool:
    key = {"anthropic": settings.anthropic_api_key, "openrouter": settings.openrouter_api_key}.get(provider)
    return key is not None and bool(key.get_secret_value().strip())


class AnalysisService:
    def __init__(
        self,
        store: PatternStore,
        flows: Iterable[Flow],
        mitigations: Iterable[Mitigation],
        tactics: Iterable[Tactic],
        config: RankingConfig = RankingConfig(),
        extractor: TechniqueExtractor | None = None,
        descriptions: Mapping[str, str] | None = None,
        cloud_models: Sequence[CloudModel] = (),
        has_key: Callable[[Provider], bool] = _has_key,
        chat_factory: Callable[[Provider, str], ChatClient] = chat_client,
    ) -> None:
        self.store = store
        self._cloud_models = list(cloud_models)
        self._has_key, self._chat_factory = has_key, chat_factory
        self._chats: dict[str, ChatClient] = {}  # cloud clients, reused across requests
        self.mitigations = list(mitigations)
        self.tactics = list(tactics)
        self.ranker = Ranker(store, config, SequenceModel(flows, store.techniques))
        self.pattern_names = {p.id: p.name for p in store.patterns}
        self.extractor = extractor
        # ATT&CK descriptions of the techniques, with paragraphs, for display
        self.descriptions = dict(descriptions or {})
        self._tactic_names = {t.order: t.name for t in self.tactics}

    @classmethod
    def from_neo4j(cls, driver: Driver) -> AnalysisService:
        started = time.perf_counter()
        rows, _, _ = driver.execute_query(TACTICS_QUERY)
        store = load_pattern_store(driver)
        flows = load_flows(driver)
        mitigations = load_mitigations(driver)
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
            extractor=build_extractor(driver, store),
            descriptions=load_technique_descriptions(driver, display=True),
            cloud_models=settings.cloud_models,
        )

    def models(self) -> list[ModelOption]:
        """The local model first, then the cloud models; unusable ones say why."""
        no_index = "a technika-felismerés nem érhető el (fut az Ollama?)"
        options = [
            ModelOption(
                LOCAL_MODEL,
                f"Lokális ({settings.chat_model})",
                "ollama",
                settings.chat_model,
                cloud=False,
                available=self.extractor is not None,
                reason="" if self.extractor is not None else no_index,
            )
        ]
        for m in self._cloud_models:
            if self.extractor is None:
                reason = no_index
            elif not self._has_key(m.provider):
                reason = f"nincs API-kulcs ({m.provider.upper()}_API_KEY a .env-ben)"
            else:
                reason = ""
            options.append(
                ModelOption(f"{m.provider}:{m.model}", m.label, m.provider, m.model, True, not reason, reason)
            )
        return options

    def model_option(self, model_id: str) -> ModelOption:
        """The offered model with this ID; raises if it is unknown or unusable."""
        option = next((o for o in self.models() if o.id == model_id), None)
        if option is None:
            raise UnknownModelError(f"unknown model: {model_id}")
        if not option.available:
            raise ExtractionUnavailableError(f"{option.label}: {option.reason}")
        return option

    def _extractor_for(self, model_id: str) -> TechniqueExtractor:
        if self.extractor is None:
            raise ExtractionUnavailableError("the embedding model was not reachable at startup")
        option = self.model_option(model_id)
        if option.id == LOCAL_MODEL:
            return self.extractor
        if option.id not in self._chats:
            self._chats[option.id] = self._chat_factory(option.provider, option.model)
        return self.extractor.with_chat(self._chats[option.id])

    def extract(
        self,
        text: str,
        tags: str = "",
        progress: Progress = no_progress,
        model: str = LOCAL_MODEL,
        environment: Sequence[str] = (),
    ) -> ExtractionResult:
        """Techniques from the text (language model) and from the alert's ATT&CK tags.

        Tagged techniques come first with full confidence; without text no model runs.
        environment: catalog IDs (app.environment); its platforms filter the candidates."""
        started = time.perf_counter()
        env = resolve_environment(environment)
        alert = parse_tags(tags, self.store.techniques, [(t.id, t.name) for t in self.tactics])
        if env.platforms:
            log.info("Environment: %s -> platforms %s", ", ".join(environment), ", ".join(sorted(env.platforms)))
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
            extractor = self._extractor_for(model)
            allowed = (
                (lambda t: t in self.store.techniques and env.allows(self.store.techniques[t].platforms))
                if env.platforms
                else None
            )
            try:
                result = extractor.extract(
                    text,
                    progress=progress,
                    tactic_hints=alert.tactics,
                    allowed=allowed,
                    environment_hints=env.hints,
                )
            except LLMError as error:  # the search itself needs the embedding model
                raise ExtractionUnavailableError(str(error)) from error
        else:
            result = ExtractionResult(llm_used=None)
        log.info("Extraction finished in %.1f s", time.perf_counter() - started)
        return replace(
            result,
            techniques=tagged + [e for e in result.techniques if e.technique_id not in alert.techniques],
            suggestions=[e for e in result.suggestions if e.technique_id not in alert.techniques],
            tactic_tags=alert.tactics,
            unknown_tags=alert.unknown,
        )

    def analyze(
        self,
        observed: Mapping[str, float],
        platforms: Iterable[str] | None = None,
        top_n: int = 15,
        environment: Sequence[str] = (),
    ) -> AnalysisResult:
        """environment: catalog IDs (app.environment), adding their platforms to the filter.

        Techniques of the attacker's own preparation (platform PRE only) are never
        suggested: they happen on no system of the analyst, who cannot observe or block
        them. The evaluation ranks with the Ranker directly, so its results keep them."""
        started = time.perf_counter()
        unknown = set(observed) - self.store.techniques.keys()
        if unknown:
            log.info("Analysis rejected, unknown techniques: %s", ", ".join(sorted(unknown)))
            raise UnknownTechniquesError(unknown)
        platforms = sorted(set(platforms or []) | resolve_environment(environment).platforms)
        result = self.ranker.rank(observed, platforms or None)
        candidates = [
            c for c in result.candidates if not is_preparation_only(self.store.techniques[c.technique_id].platforms)
        ]
        next_steps = [c for c in candidates if c.phase == "next"][:top_n]
        missed_steps = [c for c in candidates if c.phase == "missed"][:top_n]
        log.info(
            "Analysis of %d observed techniques (%s), platforms: %s -> %d candidates, top: %s, in %.0f ms",
            len(observed),
            ", ".join(sorted(observed)),
            ", ".join(platforms) or "all",
            len(candidates),
            next_steps[0].technique_id if next_steps else "-",
            (time.perf_counter() - started) * 1000,
        )
        similar = result.similar_patterns[:10]
        return AnalysisResult(
            similar_patterns=similar,
            next_steps=next_steps,
            missed_steps=missed_steps,
            # Critical defence points: expected number of blocked steps over all candidates
            mitigations=rank_mitigations(candidates, self.mitigations)[:10],
            explanations={
                c.technique_id: explain_candidate(c, self._evidence(c, observed, result.similar_patterns))
                for c in [*next_steps, *missed_steps]
            },
            pattern_explanations={m.pattern.id: explain_similar(self._similar_evidence(m, observed)) for m in similar},
        )

    def _similar_evidence(self, match: Match, observed: Mapping[str, float]) -> SimilarEvidence:
        index = self.ranker.index
        profile = index.profiles[match.pattern.id]  # own techniques 1, through software 0.25
        reachable = index.expand(profile)  # plus the parents of its sub-techniques

        parents = {t: self.store.techniques[t].parent for t in observed if t in self.store.techniques}
        contributions = dict(index.contributions(observed, match.pattern.id))

        # An observed sub-technique also counts for its parent (half weight). If the
        # sub-technique itself is shared, the parent's term is part of that same match,
        # not a separate one: it is added to the sub-technique.
        merged: dict[str, float] = {}
        family: set[str] = set()
        for technique, share in contributions.items():
            children = [c for c, parent in parents.items() if parent == technique]
            exact = next((c for c in children if c in contributions), None)
            if technique not in observed and exact is not None:
                merged[exact] = merged.get(exact, 0.0) + share
                continue
            merged[technique] = merged.get(technique, 0.0) + share
            # Only the family matches: the observed sub-technique's parent, or an
            # observed parent of which the attacker lists only a sub-technique
            if technique not in observed or technique not in profile:
                family.add(technique)

        def how(technique: str) -> str:
            if technique in family:
                return "family"
            return "own" if profile[technique] >= 1 else "software"

        return SimilarEvidence(
            kind=match.pattern.kind,
            matched=sum(1 for t in observed if t in reachable or parents.get(t) in reachable),
            observed=len(observed),
            missing=[self._label(t) for t in sorted(observed) if t not in reachable and parents.get(t) not in reachable],
            shared=[
                SharedTechnique(self._label(t), share, index.frequency(t), how(t))
                for t, share in sorted(merged.items(), key=lambda item: (-item[1], item[0]))
            ],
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


def build_extractor(
    driver: Driver,
    store: PatternStore,
    procedures_per_technique: int = settings.procedure_examples_per_technique,
    embedding_model: str = settings.embedding_model,
    chat_model: str = settings.chat_model,
    decompose: bool = settings.extraction_decompose,
    chat_provider: Provider = "ollama",
) -> TechniqueExtractor | None:
    """Embed technique descriptions and procedure examples (cached); None if Ollama is down.

    The app always builds it with the local model: a cloud model is used only when the
    analyst picks it for an extraction (ADR 0006). chat_provider is for the evaluation."""
    started = time.perf_counter()
    descriptions = load_technique_descriptions(driver)
    names = {t: info.name for t, info in store.techniques.items()}
    documents = {t: technique_text(names[t], descriptions.get(t, "")) for t in names}
    if procedures_per_technique > 0:
        bundle = load_attack_bundle()
        examples = procedure_examples(bundle, procedures_per_technique)
        documents.update({doc: text for doc, text in examples.items() if technique_of(doc) in names})
    log.info("Search index: %d documents, embedding model %s", len(documents), embedding_model)
    try:
        index = TechniqueIndex.build(
            documents,
            OllamaEmbeddingClient(model=embedding_model),
            cache_file(settings.embedding_cache_dir, embedding_model),
            model=embedding_model,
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
