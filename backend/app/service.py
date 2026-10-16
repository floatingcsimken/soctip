"""Application service: everything loaded once, analyses run in memory (ADR 0004)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from neo4j import Driver

from app.analysis.flows import Flow, load_flows
from app.analysis.mitigation import Mitigation, MitigationScore, load_mitigations, rank_mitigations
from app.analysis.patterns import PatternStore, TechniqueInfo, load_pattern_store
from app.analysis.ranking import Candidate, Ranker, RankingConfig
from app.analysis.sequence import SequenceModel
from app.analysis.similarity import Match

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


class UnknownTechniquesError(ValueError):
    def __init__(self, technique_ids: Iterable[str]) -> None:
        self.technique_ids = sorted(technique_ids)
        super().__init__(f"unknown techniques: {', '.join(self.technique_ids)}")


class AnalysisService:
    def __init__(
        self,
        store: PatternStore,
        flows: Iterable[Flow],
        mitigations: Iterable[Mitigation],
        tactics: Iterable[Tactic],
        config: RankingConfig = RankingConfig(),
    ) -> None:
        self.store = store
        self.mitigations = list(mitigations)
        self.tactics = list(tactics)
        self.ranker = Ranker(store, config, SequenceModel(flows, store.techniques))
        self.pattern_names = {p.id: p.name for p in store.patterns}

    @classmethod
    def from_neo4j(cls, driver: Driver) -> AnalysisService:
        rows, _, _ = driver.execute_query(TACTICS_QUERY)
        return cls(
            store=load_pattern_store(driver),
            flows=load_flows(driver),
            mitigations=load_mitigations(driver),
            tactics=[Tactic(r["id"], r["name"], r["order"]) for r in rows],
        )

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
        next_steps = result.next_steps
        return AnalysisResult(
            similar_patterns=result.similar_patterns[:10],
            next_steps=next_steps[:top_n],
            missed_steps=result.missed_steps[:top_n],
            # Critical defence points: what blocks the most likely *next* steps
            mitigations=rank_mitigations(next_steps, self.mitigations)[:10],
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
