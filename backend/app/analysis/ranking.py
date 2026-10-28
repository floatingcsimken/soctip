"""Probabilistic ranking of unobserved techniques (ADR 0002).

Two models estimate P(t), the probability that the incident also involves t.

kNN ("which known attackers look like this one?"):

    P(t) = (sum_{P in kNN} sim(O, P) * w_P(t) + beta * prior(t)) / (sum_{P in kNN} sim(O, P) + beta)

i.e. the similarity-weighted share of the k most similar patterns that contain t,
smoothed towards the global frequency prior(t) when the evidence is weak.
w_P(t) is 1 for the pattern's own techniques and software_weight for techniques
known only through its software (0 otherwise).

Co-occurrence ("who did a, also did t?"), every observed technique a votes:

    P(t | a) = (sum_P w_P(a) * w_P(t) + beta_c * prior(t)) / (sum_P w_P(a) + beta_c)
    P(t)     = sum_a v_a * P(t | a) / sum_a v_a,     v_a = confidence(a) * idf(a)

so rare, distinctive observations get a larger say. The hybrid model averages
the two: P(t) = alpha * P_knn(t) + (1 - alpha) * P_cooccurrence(t).

Optionally, a sequence model learned from real incidents (app.analysis.sequence)
is blended in: P(t) = (1 - gamma) * P(t) + gamma * P_after(t).

Candidates are ordered by a score that prefers techniques close to the attacker's
current kill-chain position, without changing the displayed probability:

    score(t) = P(t) * exp(-proximity_decay * d(t))

where d(t) is the distance between t's tactics and the latest observed tactic.

    lift(t) = P(t) / prior(t)

tells how many times more likely t is in this incident than on average, which
separates distinctive predictions from techniques that almost everyone uses.

Each candidate also carries how much of P(t) came from which model (Contributions),
the basis of its explanation (app.explain).
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Literal

from app.analysis.patterns import PatternStore, TechniqueInfo
from app.analysis.sequence import SequenceModel
from app.analysis.similarity import Match, Method, SimilarityIndex

Phase = Literal["next", "missed"]
Model = Literal["knn", "cooccurrence", "hybrid"]

MAX_SUPPORTING_PATTERNS = 10

# technique -> (probability, supporting pattern IDs, strongest first)
Scores = dict[str, tuple[float, list[str]]]


@dataclass(frozen=True)
class RankingConfig:
    # Best on the realistic "what comes next" scenario (docs/experiments.md, experiment 5)
    model: Model = "hybrid"
    k: int = 40  # best in the parameter sweep (evaluation/results/sweep_*.csv)
    beta: float = 1.0
    parent_weight: float = 0.5
    software_weight: float = 0.25  # docs/experiments.md, experiment 4
    method: Method = "idf_cosine"
    cooccurrence_beta: float = 0.0  # tuned on seeds 0-2 (results/ranking_*_tuning.csv)
    hybrid_alpha: float = 0.5
    proximity_decay: float = 0.0  # 0 = ignore kill-chain distance
    # gamma; only used when a SequenceModel is passed to the Ranker
    # (docs/experiments.md, experiment 8)
    sequence_weight: float = 0.5


@dataclass(frozen=True)
class Contributions:
    """The terms of P(t) by model; together they give the probability."""

    similar: float = 0.0  # kNN: the most similar known attackers
    cooccurrence: float = 0.0  # attackers who used the observed techniques
    sequence: float = 0.0  # what followed the observed techniques in real incidents


@dataclass(frozen=True)
class Candidate:
    technique_id: str
    name: str
    probability: float
    lift: float
    score: float  # ordering key: probability weighted by kill-chain proximity
    tactic_distance: int
    # "next": same or later tactic than the latest observed one;
    # "missed": earlier tactic, likely happened but was not observed
    phase: Phase
    supporting_patterns: tuple[str, ...]
    contributions: Contributions = Contributions()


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
    def __init__(
        self,
        store: PatternStore,
        config: RankingConfig = RankingConfig(),
        sequence: SequenceModel | None = None,
    ) -> None:
        self.store = store
        self.config = config
        self.sequence = sequence
        self.index = SimilarityIndex(
            store, config.method, config.parent_weight, config.software_weight
        )
        weights: Counter[str] = Counter()
        containing: defaultdict[str, list[str]] = defaultdict(list)
        for pattern_id, profile in self.index.profiles.items():
            weights.update(profile)
            for technique in profile:
                containing[technique].append(pattern_id)
        pattern_count = len(store.patterns) or 1
        self.prior = {t: weights.get(t, 0.0) / pattern_count for t in store.techniques}
        self._containing = dict(containing)  # technique -> patterns whose profile has it

    def rank(
        self, observed: Mapping[str, float], platforms: Iterable[str] | None = None
    ) -> RankingResult:
        """Rank techniques given observed technique IDs mapped to confidence in (0, 1].

        If platforms are given, candidates that run on none of them are dropped
        (techniques without platform data are kept).
        """
        for technique, confidence in observed.items():
            if not 0 < confidence <= 1:
                raise ValueError(f"confidence of {technique} must be in (0, 1], got {confidence}")

        neighbours = self.index.similarities(observed)[: self.config.k]
        model = self.config.model
        knn = self._knn_scores(neighbours) if model != "cooccurrence" else {}
        cooccurrence = self._cooccurrence_scores(observed) if model != "knn" else {}
        if model == "knn":
            scores = knn
        elif model == "cooccurrence":
            scores = cooccurrence
        else:
            scores = _blend(knn, cooccurrence, self.config.hybrid_alpha)
        # Weights of the terms, for the contributions only: P(t) itself is computed as
        # before, so the evaluated rankings stay bit for bit the same
        alpha = self.config.hybrid_alpha if knn and cooccurrence else float(bool(knn))
        gamma = self.config.sequence_weight
        after: dict[str, float] = {}
        if self.sequence is not None and gamma > 0 and scores:
            after = self.sequence.predict(observed, self.prior)
            scores = {
                t: ((1 - gamma) * p + gamma * after.get(t, 0.0), support)
                for t, (p, support) in scores.items()
            }
        else:
            gamma = 0.0

        def contributions(t: str) -> Contributions:
            return Contributions(
                similar=(1 - gamma) * alpha * knn[t][0] if t in knn else 0.0,
                cooccurrence=(1 - gamma) * (1 - alpha) * cooccurrence[t][0] if t in cooccurrence else 0.0,
                sequence=gamma * after.get(t, 0.0),
            )

        excluded = set(observed) | {
            self.store.techniques[t].parent for t in observed if t in self.store.techniques
        }
        current_tactic = self.latest_tactic(observed)
        allowed_platforms = set(platforms) if platforms else None

        candidates = []
        for technique, (probability, support) in scores.items():
            if technique in excluded or probability <= 0:
                continue
            info = self.store.techniques[technique]
            if allowed_platforms and info.platforms and allowed_platforms.isdisjoint(info.platforms):
                continue
            prior = self.prior[technique]
            distance = _tactic_distance(info, current_tactic)
            candidates.append(
                Candidate(
                    technique_id=technique,
                    name=info.name,
                    probability=probability,
                    lift=probability / prior if prior > 0 else 0.0,
                    score=probability * math.exp(-self.config.proximity_decay * distance),
                    tactic_distance=distance,
                    phase=_phase(info, current_tactic),
                    supporting_patterns=tuple(support[:MAX_SUPPORTING_PATTERNS]),
                    contributions=contributions(technique),
                )
            )
        # Ordering by lift was evaluated and rejected: it amplifies noise from
        # rare techniques (docs/experiments.md, experiment 3)
        candidates.sort(key=lambda c: (-c.score, c.technique_id))
        return RankingResult(neighbours, candidates)

    def used_together(self, technique: str, observed: Iterable[str]) -> tuple[str, int] | None:
        """The observed technique most patterns share with technique, and how many."""
        having = set(self._containing.get(technique, ()))
        counts = [(o, len(having & set(self._containing.get(o, ())))) for o in observed if o != technique]
        best = max(counts, key=lambda c: (c[1], c[0]), default=None)
        return best if best and best[1] > 0 else None

    def _knn_scores(self, neighbours: list[Match]) -> Scores:
        denominator = sum(m.similarity for m in neighbours) + self.config.beta
        if denominator <= 0:
            return {}
        profiles = self.index.profiles
        scores: Scores = {}
        for technique in self.store.techniques:
            support = [m for m in neighbours if technique in profiles[m.pattern.id]]
            score = sum(m.similarity * profiles[m.pattern.id][technique] for m in support)
            probability = (score + self.config.beta * self.prior[technique]) / denominator
            scores[technique] = (probability, [m.pattern.id for m in support])
        return scores

    def _cooccurrence_scores(self, observed: Mapping[str, float]) -> Scores:
        beta = self.config.cooccurrence_beta
        profiles = self.index.profiles
        numerators: defaultdict[str, float] = defaultdict(float)
        contributions: defaultdict[str, Counter[str]] = defaultdict(Counter)
        prior_mass = 0.0
        total_vote = 0.0

        # Sub-techniques also vote through their parent, as in the kNN similarity
        for voter, weight in self.index.expand(observed).items():
            containing = self._containing.get(voter, [])
            denominator = sum(profiles[pid][voter] for pid in containing) + beta
            if denominator <= 0:
                continue
            vote = weight * self.index.idf(voter)
            total_vote += vote
            scale = vote / denominator
            prior_mass += scale * beta
            for pid in containing:
                voter_weight = profiles[pid][voter]
                for technique, technique_weight in profiles[pid].items():
                    contribution = scale * voter_weight * technique_weight
                    numerators[technique] += contribution
                    contributions[technique][pid] += contribution

        if total_vote <= 0:
            return {}
        return {
            t: (
                (numerators.get(t, 0.0) + prior_mass * self.prior[t]) / total_vote,
                [pid for pid, _ in contributions[t].most_common()] if t in contributions else [],
            )
            for t in self.store.techniques
        }

    def latest_tactic(self, observed: Mapping[str, float]) -> int | None:
        orders = [
            max(self.store.techniques[t].tactic_orders)
            for t in observed
            if t in self.store.techniques and self.store.techniques[t].tactic_orders
        ]
        return max(orders, default=None)


def _blend(knn: Scores, cooccurrence: Scores, alpha: float) -> Scores:
    if not knn or not cooccurrence:
        return knn or cooccurrence
    return {
        t: (
            alpha * knn[t][0] + (1 - alpha) * cooccurrence[t][0],
            list(dict.fromkeys(knn[t][1] + cooccurrence[t][1])),
        )
        for t in knn
    }


def _tactic_distance(info: TechniqueInfo, current_tactic: int | None) -> int:
    """Kill-chain distance of the technique's closest tactic from the current one."""
    if current_tactic is None or not info.tactic_orders:
        return 0
    return min(abs(order - current_tactic) for order in info.tactic_orders)


def _phase(info: TechniqueInfo, current_tactic: int | None) -> Phase:
    if current_tactic is None or not info.tactic_orders:
        return "next"
    return "next" if max(info.tactic_orders) >= current_tactic else "missed"
