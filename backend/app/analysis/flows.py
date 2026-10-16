"""Real incidents as ordered technique sequences (MITRE CTID Attack Flow)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from neo4j import Driver

FLOWS_QUERY = """
MATCH (f:Flow)-[s:HAS_STEP]->(t:Technique)
WITH f, s, t ORDER BY s.position
RETURN f.id AS id, f.name AS name, collect(t.id) AS steps
ORDER BY id
"""

TRANSITIONS_QUERY = """
MATCH (a:Technique)-[r:FOLLOWED_BY]->(b:Technique)
UNWIND r.flows AS flow
RETURN flow, collect([a.id, b.id]) AS transitions
"""


@dataclass(frozen=True)
class Flow:
    id: str
    name: str
    steps: tuple[str, ...]  # technique IDs in execution order (may repeat)
    transitions: frozenset[tuple[str, str]] = frozenset()


def load_flows(driver: Driver) -> list[Flow]:
    flow_rows, _, _ = driver.execute_query(FLOWS_QUERY)
    transition_rows, _, _ = driver.execute_query(TRANSITIONS_QUERY)
    transitions: defaultdict[str, set[tuple[str, str]]] = defaultdict(set)
    for row in transition_rows:
        transitions[row["flow"]].update((a, b) for a, b in row["transitions"])
    return [
        Flow(row["id"], row["name"], tuple(row["steps"]), frozenset(transitions[row["id"]]))
        for row in flow_rows
    ]
