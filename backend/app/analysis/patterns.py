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


@dataclass(frozen=True)
class TechniqueInfo:
    id: str
    name: str
    parent: str | None = None
    tactic_orders: tuple[int, ...] = ()
    platforms: tuple[str, ...] = ()


@dataclass(frozen=True)
class Pattern:
    """A known behaviour profile: the technique set of a group or campaign."""

    id: str
    name: str
    kind: str
    techniques: frozenset[str]


@dataclass(frozen=True)
class PatternStore:
    patterns: tuple[Pattern, ...]
    techniques: Mapping[str, TechniqueInfo]

    def without(self, pattern_id: str) -> PatternStore:
        """Return a copy without the given pattern (used for leave-one-out evaluation)."""
        return replace(self, patterns=tuple(p for p in self.patterns if p.id != pattern_id))


def load_pattern_store(
    driver: Driver, kinds: Iterable[str] = ("Group", "Campaign")
) -> PatternStore:
    technique_rows, _, _ = driver.execute_query(TECHNIQUES_QUERY)
    pattern_rows, _, _ = driver.execute_query(PATTERNS_QUERY, kinds=list(kinds))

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
    patterns = tuple(
        Pattern(row["id"], row["name"], row["kind"], frozenset(row["techniques"]))
        for row in pattern_rows
    )
    return PatternStore(patterns, techniques)
