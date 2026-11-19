"""Mitigation ranking: which defences block the most probable attacker steps.

    coverage(m) = sum of P(t) over all candidates t that m mitigates

i.e. the expected number of attacker steps a mitigation blocks. The mitigations with
the highest coverage are the critical defence points. All candidates count, in every
phase: cutting the sum at the top 20 next-phase candidates penalised broad mitigations
and made the recommendation worse than a static list (docs/experiments.md, experiment 10).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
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

CITATION = re.compile(r"\(Citation:\s*([^)]*)\)")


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
    """How to apply a mitigation against one covered candidate. Only ATT&CK data and
    the ranking: a field without data stays empty and is not shown."""

    technique_id: str
    name: str
    probability: float
    phase: str
    platforms: tuple[str, ...]
    guidance: str  # raw ATT&CK text, markup and citations included
    references: tuple[str, ...]  # the sources the guidance cites, in order


def citations(text: str) -> tuple[str, ...]:
    """The (Citation: ...) names of an ATT&CK text, each once, in order."""
    return tuple(dict.fromkeys(name.strip() for name in CITATION.findall(text or "") if name.strip()))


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
    platforms: Callable[[str], Sequence[str]],
    limit: int,
) -> list[ApplyStep]:
    """The most probable covered candidates with ATT&CK's guidance for each."""
    steps = []
    for technique in score.covered_techniques[:limit]:  # most probable first
        candidate = candidates[technique]
        guidance = score.mitigation.guidance.get(technique, "")
        steps.append(
            ApplyStep(
                technique_id=technique,
                name=candidate.name,
                probability=candidate.probability,
                phase=candidate.phase,
                platforms=tuple(platforms(technique)),
                guidance=guidance,
                references=citations(guidance),
            )
        )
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
