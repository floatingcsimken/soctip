"""In-memory pattern store loaded from Neo4j (ADR 0004)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace

from neo4j import Driver

TECHNIQUES_QUERY = """
MATCH (t:Technique)
OPTIONAL MATCH (t)-[:SUBTECHNIQUE_OF]->(parent:Technique)
OPTIONAL MATCH (t)-[:IN_TACTIC]->(tactic:Tactic)
RETURN t.id AS id, t.name AS name, parent.id AS parent,
       collect(DISTINCT tactic.order) AS tactic_orders, t.platforms AS platforms
"""

PATTERNS_QUERY = """
MATCH (p)-[:USES]->(t:Technique)
WHERE labels(p)[0] IN $kinds
RETURN p.id AS id, p.name AS name, labels(p)[0] AS kind,
       collect(DISTINCT t.id) AS techniques
ORDER BY id
"""

SOFTWARE_TECHNIQUES_QUERY = """
MATCH (p)-[:USES]->(:Software)-[:USES]->(t:Technique)
WHERE labels(p)[0] IN $kinds
RETURN p.id AS id, collect(DISTINCT t.id) AS techniques
"""


@dataclass(frozen=True)
class TechniqueInfo:
    id: str
    name: str
    parent: str | None = None
    tactic_orders: tuple[int, ...] = ()
    platforms: tuple[str, ...] = ()


# The attacker's own preparation (reconnaissance, resources): on no system of the
# analyst's, who cannot observe it, so its techniques are never suggested (service.py)
PREPARATION = "PRE"


def is_preparation_only(technique_platforms: Iterable[str]) -> bool:
    platforms = set(technique_platforms)
    return bool(platforms) and platforms <= {PREPARATION}


@dataclass(frozen=True)
class Pattern:
    """A known behaviour profile: the technique set of a group or campaign."""

    id: str
    name: str
    kind: str
    techniques: frozenset[str]  # directly attributed; ground truth in the evaluation
    software_techniques: frozenset[str] = frozenset()  # only via used software

    def profile(self, software_weight: float = 0.0) -> dict[str, float]:
        """Technique weights of the pattern, optionally enriched through its software.

        Group profiles in ATT&CK only contain publicly reported behaviour; the
        software a group uses fills in likely but unreported techniques.
        """
        weights = (
            {t: software_weight for t in self.software_techniques} if software_weight > 0 else {}
        )
        weights.update({t: 1.0 for t in self.techniques})
        return weights


@dataclass(frozen=True)
class PatternStore:
    patterns: tuple[Pattern, ...]
    techniques: Mapping[str, TechniqueInfo]

    def without(self, *pattern_ids: str) -> PatternStore:
        """Return a copy without the given patterns (used for leave-one-out evaluation)."""
        return replace(self, patterns=tuple(p for p in self.patterns if p.id not in pattern_ids))


def load_pattern_store(
    driver: Driver, kinds: Iterable[str] = ("Group", "Campaign")
) -> PatternStore:
    technique_rows, _, _ = driver.execute_query(TECHNIQUES_QUERY)
    pattern_rows, _, _ = driver.execute_query(PATTERNS_QUERY, kinds=list(kinds))
    software_rows, _, _ = driver.execute_query(SOFTWARE_TECHNIQUES_QUERY, kinds=list(kinds))
    via_software = {row["id"]: frozenset(row["techniques"]) for row in software_rows}

    techniques = {
        row["id"]: TechniqueInfo(
            id=row["id"],
            name=row["name"],
            parent=row["parent"],
            tactic_orders=tuple(sorted(row["tactic_orders"])),
            platforms=tuple(row["platforms"] or ()),
        )
        for row in technique_rows
    }
    patterns = []
    for row in pattern_rows:
        own = frozenset(row["techniques"])
        software = via_software.get(row["id"], frozenset()) - own
        patterns.append(Pattern(row["id"], row["name"], row["kind"], own, software))
    return PatternStore(tuple(patterns), techniques)
