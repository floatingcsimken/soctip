"""Probabilistic ranking of unobserved techniques (ADR 0002).

    P(t) = (sum_{P in kNN} sim(O, P) * w_P(t) + beta * prior(t)) / (sum_{P in kNN} sim(O, P) + beta)

i.e. the similarity-weighted share of the k most similar patterns that contain t,
smoothed towards the global frequency prior(t) when the evidence is weak.
w_P(t) is 1 for the pattern's own techniques and software_weight for techniques
known only through its software (0 otherwise).

    lift(t) = P(t) / prior(t)

tells how many times more likely t is in this incident than on average, which
separates distinctive predictions from techniques that almost everyone uses.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

from app.analysis.patterns import PatternStore, TechniqueInfo
from app.analysis.similarity import Match, Method, SimilarityIndex

Phase = Literal["next", "missed"]


@dataclass(frozen=True)
class RankingConfig:
    k: int = 40  # best in the parameter sweep (evaluation/results/sweep_*.csv)
    beta: float = 1.0
    parent_weight: float = 0.5
    software_weight: float = 0.25  # docs/experiments.md, experiment 4
    method: Method = "idf_cosine"


@dataclass(frozen=True)
class Candidate:
    technique_id: str
    name: str
    probability: float
    lift: float
    # "next": same or later tactic than the latest observed one;
    # "missed": earlier tactic, likely happened but was not observed
    phase: Phase
    supporting_patterns: tuple[str, ...]


@dataclass(frozen=True)
class RankingResult:
    similar_patterns: list[Match]
    candidates: list[Candidate] = field(default_factory=list)  # most probable first

    @property
    def next_steps(self) -> list[Candidate]:
        return [c for c in self.candidates if c.phase == "next"]

    @property
    def missed_steps(self) -> list[Candidate]:
        return [c for c in self.candidates if c.phase == "missed"]


class Ranker:
    def __init__(self, store: PatternStore, config: RankingConfig = RankingConfig()) -> None:
        self.store = store
        self.config = config
        self.index = SimilarityIndex(
            store, config.method, config.parent_weight, config.software_weight
        )
        weights: Counter[str] = Counter()
        for profile in self.index.profiles.values():
            weights.update(profile)
        pattern_count = len(store.patterns) or 1
        self.prior = {t: weights.get(t, 0.0) / pattern_count for t in store.techniques}

    def rank(self, observed: Mapping[str, float]) -> RankingResult:
        """Rank techniques given observed technique IDs mapped to confidence in (0, 1]."""
        for technique, confidence in observed.items():
            if not 0 < confidence <= 1:
                raise ValueError(f"confidence of {technique} must be in (0, 1], got {confidence}")

        neighbours = self.index.similarities(observed)[: self.config.k]
        evidence = sum(m.similarity for m in neighbours)
        denominator = evidence + self.config.beta
        if denominator <= 0:
            return RankingResult(neighbours)

        excluded = set(observed) | {
            self.store.techniques[t].parent for t in observed if t in self.store.techniques
        }
        current_tactic = self._latest_tactic(observed)

        profiles = self.index.profiles
        candidates = []
        for technique, info in self.store.techniques.items():
            if technique in excluded:
                continue
            support =[m for m in neighbours if technique in profiles[m.pattern.id]]
            score = sum(m.similarity * profiles[m.pattern.id][technique] for m in support)
            prior = self.prior[technique]
            probability = (score + self.config.beta * prior) / denominator
            if probability > 0:
                candidates.append(
                    Candidate(
                        technique_id=technique,
                        name=info.name,
                        probability=probability,
                        lift=probability / prior if prior > 0 else 0.0,
                        phase=_phase(info, current_tactic),
                        supporting_patterns=tuple(m.pattern.id for m in support),
                    )
                )
        # Ordering by lift was evaluated and rejected: it amplifies noise from
        # rare techniques (docs/experiments.md, experiment 2)
        candidates.sort(key=lambda c: (-c.probability, c.technique_id))
        return RankingResult(neighbours, candidates)

    def _latest_tactic(self, observed: Mapping[str, float]) -> int | None:
        orders = [
            max(self.store.techniques[t].tactic_orders)
            for t in observed
            if t in self.store.techniques and self.store.techniques[t].tactic_orders
        ]
        return max(orders, default=None)


def _phase(info: TechniqueInfo, current_tactic: int | None) -> Phase:
    if current_tactic is None or not info.tactic_orders:
        return "next"
    return "next" if max(info.tactic_orders) >= current_tactic else "missed"
