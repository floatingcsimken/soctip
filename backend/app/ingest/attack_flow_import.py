"""Import the MITRE CTID Attack Flow corpus (real incidents as ordered steps) into Neo4j.

Each .afb file is an Attack Flow Builder diagram: "action" nodes carry an ATT&CK
technique, and lines connect nodes through anchors and latches:

    line.source/target -> latch -> anchor (anchor.latches) -> node (node.anchors)

Operators (AND/OR) and assets (files, processes, ...) sit between actions; a
transition a -> b exists when b is reachable from a through such nodes only.

Usage: python -m app.ingest.attack_flow_import   (run attack_import first)
"""

from __future__ import annotations

import json
import logging
import re
import urllib.request
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from neo4j import Driver

from app.config import settings
from app.db import get_driver
from app.ingest.attack_import import attack_id_of, load_attack_bundle, parse_bundle

log = logging.getLogger(__name__)

Resolver = Callable[[str], str | None]


@dataclass(frozen=True)
class ParsedFlow:
    id: str
    name: str
    description: str
    steps: tuple[str, ...]  # technique IDs in execution order (may repeat)
    transitions: frozenset[tuple[str, str]]  # distinct pairs a -> b with a != b


def revoked_technique_map(bundle: dict[str, Any]) -> dict[str, str]:
    """Map revoked technique IDs to their replacement, following revoked-by chains."""
    attack_ids = {
        obj["id"]: attack_id_of(obj) for obj in bundle["objects"] if obj["type"] == "attack-pattern"
    }
    revoked_by = {
        obj["source_ref"]: obj["target_ref"]
        for obj in bundle["objects"]
        if obj["type"] == "relationship" and obj.get("relationship_type") == "revoked-by"
    }
    mapping = {}
    for stix_id, attack_id in attack_ids.items():
        target, seen = stix_id, set()
        while target in revoked_by and target not in seen:
            seen.add(target)
            target = revoked_by[target]
        if target != stix_id and attack_id and attack_ids.get(target):
            mapping[attack_id] = attack_ids[target]
    return mapping


def make_resolver(active_ids: set[str], revoked: dict[str, str]) -> Resolver:
    def resolve(technique_id: str) -> str | None:
        technique_id = technique_id.strip().upper()
        technique_id = revoked.get(technique_id, technique_id)
        return technique_id if technique_id in active_ids else None

    return resolve


def bundle_resolver(bundle: dict[str, Any]) -> Resolver:
    """Resolver to the active techniques of an ATT&CK bundle, following revocations."""
    active_ids = {t["id"] for t in parse_bundle(bundle).nodes["Technique"]}
    return make_resolver(active_ids, revoked_technique_map(bundle))


def properties_of(obj: dict[str, Any]) -> dict[str, Any]:
    return dict(obj.get("properties", []))


def action_technique(action: dict[str, Any]) -> str:
    """Older files use "technique_id", newer ones a "ttp" list of [key, value] pairs."""
    props = properties_of(action)
    return props.get("technique_id") or dict(props.get("ttp") or []).get("technique") or ""


def _order(nodes: list[str], edges: dict[str, set[str]], position: dict[str, tuple]) -> list[str]:
    """Topological order of the action graph; ties (and cycles) are broken by layout."""
    indegree = {n: 0 for n in nodes}
    for n in nodes:
        for m in edges[n]:
            if m != n:
                indegree[m] += 1
    remaining, order = set(nodes), []
    while remaining:
        ready = [n for n in remaining if indegree[n] == 0]
        node = min(ready or remaining, key=lambda n: (indegree[n], position[n], n))
        remaining.remove(node)
        order.append(node)
        for m in edges[node]:
            if m in remaining and m != node:
                indegree[m] -= 1
    return order


def parse_flow(data: dict[str, Any], flow_id: str, resolve: Resolver) -> ParsedFlow:
    objects = data["objects"]
    by_instance = {obj["instance"]: obj for obj in objects}

    anchor_owner = {
        anchor: obj["instance"] for obj in objects for anchor in obj.get("anchors", {}).values()
    }
    latch_owner = {
        latch: anchor_owner.get(obj["instance"]) for obj in objects for latch in obj.get("latches", [])
    }
    edges: defaultdict[str, set[str]] = defaultdict(set)
    for obj in objects:
        if obj["id"] == "dynamic_line":
            source, target = latch_owner.get(obj.get("source")), latch_owner.get(obj.get("target"))
            if source and target:
                edges[source].add(target)

    # Unmapped actions (no or unknown technique) are treated as pass-through nodes
    technique: dict[str, str] = {}
    for obj in objects:
        if obj["id"] == "action":
            resolved = resolve(action_technique(obj))
            if resolved:
                technique[obj["instance"]] = resolved

    # Action-level graph: follow lines through non-action nodes
    action_edges: defaultdict[str, set[str]] = defaultdict(set)
    for start in technique:
        stack, seen = list(edges[start]), set()
        while stack:
            node = stack.pop()
            if node in seen:
                continue
            seen.add(node)
            if node in technique:
                action_edges[start].add(node)
            else:
                stack.extend(edges[node])

    layout = data.get("layout", {})
    position = {a: tuple(reversed(layout.get(a, (0, 0)))) for a in technique}  # (y, x)
    order = _order(list(technique), action_edges, position)

    meta = next((properties_of(o) for o in objects if o["id"] == "flow"), {})
    return ParsedFlow(
        id=flow_id,
        name=meta.get("name") or flow_id,
        description=meta.get("description") or "",
        steps=tuple(technique[a] for a in order),
        transitions=frozenset(
            (technique[a], technique[b])
            for a, targets in action_edges.items()
            for b in targets
            if technique[a] != technique[b]
        ),
    )


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def fetch_corpus(directory: Path, contents_api: str, ref: str) -> list[Path]:
    """Download the .afb files of the pinned corpus once; return the local paths."""
    if not any(directory.glob("*.afb")):
        directory.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(f"{contents_api}?ref={ref}") as response:
            listing = json.load(response)
        for entry in listing:
            name = Path(entry["name"]).name  # never trust remote paths
            if name.endswith(".afb"):
                log.info("Downloading %s", name)
                urllib.request.urlretrieve(entry["download_url"], directory / name)
    return sorted(directory.glob("*.afb"))


def load(driver: Driver, flows: list[ParsedFlow]) -> None:
    """Replace all flows and FOLLOWED_BY transitions in Neo4j."""
    transitions: defaultdict[tuple[str, str], list[str]] = defaultdict(list)
    for flow in flows:
        for pair in flow.transitions:
            transitions[pair].append(flow.id)

    with driver.session() as session:
        session.run("MATCH (f:Flow) DETACH DELETE f").consume()
        session.run("MATCH ()-[r:FOLLOWED_BY]->() DELETE r").consume()
        session.run(
            "CREATE CONSTRAINT flow_id IF NOT EXISTS FOR (f:Flow) REQUIRE f.id IS UNIQUE"
        ).consume()
        session.run(
            """
            UNWIND $flows AS flow
            CREATE (f:Flow {id: flow.id, name: flow.name, description: flow.description})
            WITH f, flow
            UNWIND range(0, size(flow.steps) - 1) AS position
            MATCH (t:Technique {id: flow.steps[position]})
            CREATE (f)-[:HAS_STEP {position: position}]->(t)
            """,
            flows=[
                {"id": f.id, "name": f.name, "description": f.description, "steps": list(f.steps)}
                for f in flows
            ],
        ).consume()
        session.run(
            """
            UNWIND $rows AS row
            MATCH (a:Technique {id: row.source})
            MATCH (b:Technique {id: row.target})
            CREATE (a)-[:FOLLOWED_BY {count: size(row.flows), flows: row.flows}]->(b)
            """,
            rows=[
                {"source": a, "target": b, "flows": sorted(ids)}
                for (a, b), ids in transitions.items()
            ],
        ).consume()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    resolve = bundle_resolver(load_attack_bundle())
    paths = fetch_corpus(
        settings.attack_flow_dir, settings.attack_flow_contents_api, settings.attack_flow_ref
    )
    flows = []
    for path in paths:
        flow = parse_flow(json.loads(path.read_text(encoding="utf-8")), slug(path.stem), resolve)
        if flow.steps:
            flows.append(flow)
        else:
            log.info("Skipping %s: no steps with a known technique", path.name)

    log.info(
        "%d flows, %d steps, %d transitions",
        len(flows),
        sum(len(f.steps) for f in flows),
        sum(len(f.transitions) for f in flows),
    )
    with get_driver() as driver:
        load(driver, flows)
    log.info("Import finished")


if __name__ == "__main__":
    main()
