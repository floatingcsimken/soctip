"""Similarity between an observed technique set and the known patterns."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from app.analysis.patterns import Pattern, PatternStore

Vector = dict[str, float]
Method = Literal["idf_cosine", "jaccard"]


@dataclass(frozen=True)
class Match:
    pattern: Pattern
    similarity: float
    shared_techniques: tuple[str, ...]


def expand_hierarchy(
    weights: Mapping[str, float], parents: Mapping[str, str | None], parent_weight: float
) -> Vector:
    """Let every sub-technique also count towards its parent with a reduced weight.

    T1558.003 observed -> T1558 gets parent_weight, so patterns listing only the
    parent or a sibling sub-technique still match.
    """
    expanded = dict(weights)
    if parent_weight <= 0:
        return expanded
    for technique, weight in weights.items():
        parent = parents.get(technique)
        if parent:
            expanded[parent] = max(expanded.get(parent, 0.0), weight * parent_weight)
    return expanded


def cosine(a: Mapping[str, float], b: Mapping[str, float]) -> float:
    dot = sum(weight * b[t] for t, weight in a.items() if t in b)
    if dot == 0:
        return 0.0
    norm_a = math.sqrt(sum(w * w for w in a.values()))
    norm_b = math.sqrt(sum(w * w for w in b.values()))
    return dot / (norm_a * norm_b)


def jaccard(a: set[str] | frozenset[str], b: set[str] | frozenset[str]) -> float:
    union = a | b
    return len(a & b) / len(union) if union else 0.0


class SimilarityIndex:
    """Precomputed pattern vectors for fast similarity queries.

    "idf_cosine": IDF-weighted cosine over hierarchy-expanded technique vectors
    (rare techniques are more distinctive). "jaccard": plain set overlap, baseline.
    """

    def __init__(
        self,
        store: PatternStore,
        method: Method = "idf_cosine",
        parent_weight: float = 0.5,
        software_weight: float = 0.0,
    ) -> None:
        self.store = store
        self.method = method
        self.parent_weight = parent_weight
        self._parents = {t: info.parent for t, info in store.techniques.items()}
        self.profiles = {p.id: p.profile(software_weight) for p in store.patterns}

        expanded = {pid: self.expand(profile) for pid, profile in self.profiles.items()}
        self._pattern_count = len(store.patterns)
        self._document_frequency = Counter(t for vector in expanded.values() for t in vector)
        self._vectors = {pid: self._weigh(vector) for pid, vector in expanded.items()}

    def idf(self, technique: str) -> float:
        df = self._document_frequency.get(technique, 0)
        return math.log((1 + self._pattern_count) / (1 + df)) + 1.0

    def expand(self, weights: Mapping[str, float]) -> Vector:
        return expand_hierarchy(weights, self._parents, self.parent_weight)

    def _weigh(self, vector: Mapping[str, float]) -> Vector:
        return {t: weight * self.idf(t) for t, weight in vector.items()}

    def vectorize(self, observed: Mapping[str, float]) -> Vector:
        return self._weigh(self.expand(observed))

    def frequency(self, technique: str) -> float:
        """Share of the patterns whose (expanded) profile has the technique."""
        return self._document_frequency.get(technique, 0) / (self._pattern_count or 1)

    def contributions(self, observed: Mapping[str, float], pattern_id: str) -> list[tuple[str, float]]:
        """How much each shared technique adds to the cosine similarity, as shares of it.

        The cosine is a sum over the shared techniques divided by the two vector lengths,
        so each term's share of the sum is its share of the similarity. IDF weighting
        makes a rare shared technique count far more than one almost everybody uses.
        """
        if self.method != "idf_cosine":
            return []
        query, vector = self.vectorize(observed), self._vectors[pattern_id]
        terms = {t: weight * vector[t] for t, weight in query.items() if t in vector}
        total = sum(terms.values())
        if total <= 0:
            return []
        return sorted(((t, term / total) for t, term in terms.items()), key=lambda item: (-item[1], item[0]))

    def similarities(self, observed: Mapping[str, float]) -> list[Match]:
        """All patterns with non-zero similarity, most similar first."""
        matches: list[Match] = []
        if self.method == "jaccard":
            observed_set = set(observed)
            for pattern in self.store.patterns:
                profile = self.profiles[pattern.id].keys()
                score = jaccard(observed_set, set(profile))
                shared = observed_set & profile
                if score > 0:
                    matches.append(Match(pattern, score, tuple(sorted(shared))))
        else:
            query = self.vectorize(observed)
            for pattern in self.store.patterns:
                vector = self._vectors[pattern.id]
                score = cosine(query, vector)
                if score > 0:
                    shared = query.keys() & vector.keys()
                    matches.append(Match(pattern, score, tuple(sorted(shared))))
        matches.sort(key=lambda m: (-m.similarity, m.pattern.id))
        return matches
