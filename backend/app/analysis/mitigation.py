"""Mitigation ranking: which defences block the most probable attacker steps.

    coverage(m) = sum of P(t) over all candidates t that m mitigates

i.e. the expected number of attacker steps a mitigation blocks. The mitigations with
the highest coverage are the critical defence points. All candidates count, in every
phase: cutting the sum at the top 20 next-phase candidates penalised broad mitigations
and made the recommendation worse than a static list (docs/experiments.md, experiment 10).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from neo4j import Driver

from app.analysis.ranking import Candidate

MITIGATIONS_QUERY = """
MATCH (m:Mitigation)-[r:MITIGATES]->(t:Technique)
RETURN m.id AS id, m.name AS name, m.description AS description,
       collect(DISTINCT t.id) AS techniques,
       collect({technique: t.id, guidance: r.description}) AS guidance
ORDER BY id
"""

@dataclass(frozen=True)
class Mitigation:
    id: str
    name: str
    description: str
    techniques: frozenset[str]
    # Technique ID -> ATT&CK's own text on how this mitigation applies to that technique
    guidance: Mapping[str, str] = field(default_factory=dict, compare=False, hash=False)


@dataclass(frozen=True)
class ApplyStep:
    """How to apply a mitigation against one covered candidate: ATT&CK's guidance for
    the pair, empty when ATT&CK gives none."""

    technique_id: str
    name: str
    guidance: str  # raw ATT&CK text, markup and citations included


@dataclass(frozen=True)
class MitigationScore:
    mitigation: Mitigation
    coverage: float
    covered_techniques: tuple[str, ...]  # most probable first


def load_mitigations(driver: Driver) -> list[Mitigation]:
    rows, _, _ = driver.execute_query(MITIGATIONS_QUERY)
    return [
        Mitigation(
            row["id"],
            row["name"],
            row["description"] or "",
            frozenset(row["techniques"]),
            {g["technique"]: g["guidance"] for g in row["guidance"] if g["guidance"]},
        )
        for row in rows
    ]


def apply_steps(
    score: MitigationScore,
    candidates: Mapping[str, Candidate],
    limit: int,
) -> list[ApplyStep]:
    """The most probable covered candidates with ATT&CK's guidance for each."""
    steps = []
    for technique in score.covered_techniques[:limit]:  # most probable first
        guidance = score.mitigation.guidance.get(technique, "")
        steps.append(ApplyStep(technique, candidates[technique].name, guidance))
    return steps


def rank_mitigations(
    candidates: Iterable[Candidate], mitigations: Iterable[Mitigation], top_n: int | None = None
) -> list[MitigationScore]:
    """Score mitigations against all candidates (or only the top_n most probable)."""
    # Always by probability: coverage is an expected count, independent of display order
    considered = sorted(candidates, key=lambda c: -c.probability)[:top_n]
    scores = []
    for mitigation in mitigations:
        covered = [c for c in considered if c.technique_id in mitigation.techniques]
        if covered:
            scores.append(
                MitigationScore(
                    mitigation=mitigation,
                    coverage=sum(c.probability for c in covered),
                    covered_techniques=tuple(c.technique_id for c in covered),
                )
            )
    scores.sort(key=lambda s: (-s.coverage, s.mitigation.id))
    return scores
