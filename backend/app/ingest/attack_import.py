"""Import MITRE ATT&CK Enterprise (STIX 2.1 bundle) into Neo4j.

Usage: python -m app.ingest.attack_import [--reset]
The release is pinned by settings.attack_version.
"""

from __future__ import annotations

import argparse
import json
import logging
import urllib.request
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from neo4j import Driver

from app.config import settings
from app.db import get_driver

log = logging.getLogger(__name__)

BATCH_SIZE = 1000

# STIX object type -> Neo4j node label
LABELS: dict[str, str] = {
    "x-mitre-tactic": "Tactic",
    "attack-pattern": "Technique",
    "intrusion-set": "Group",
    "campaign": "Campaign",
    "malware": "Software",
    "tool": "Software",
    "course-of-action": "Mitigation",
}

# STIX relationship type -> Neo4j relationship type
RELATIONSHIPS: dict[str, str] = {
    "uses": "USES",
    "mitigates": "MITIGATES",
    "subtechnique-of": "SUBTECHNIQUE_OF",
    "attributed-to": "ATTRIBUTED_TO",
}


# Relationship types whose own STIX description is kept: for MITIGATES it says how the
# mitigation applies to that one technique (the "how to apply" card of the UI)
DESCRIBED_RELATIONSHIPS = frozenset({"MITIGATES"})


@dataclass(frozen=True)
class Relationship:
    type: str
    source_label: str
    source_id: str
    target_label: str
    target_id: str
    description: str = ""


@dataclass
class ParsedAttack:
    nodes: dict[str, list[dict[str, Any]]] = field(default_factory=lambda: defaultdict(list))
    relationships: list[Relationship] = field(default_factory=list)


def is_active(obj: dict[str, Any]) -> bool:
    return not obj.get("revoked", False) and not obj.get("x_mitre_deprecated", False)


def attack_id_of(obj: dict[str, Any]) -> str | None:
    """Return the ATT&CK ID (e.g. T1558.003, G0016) of a STIX object."""
    for ref in obj.get("external_references", []):
        if ref.get("source_name") == "mitre-attack":
            return ref.get("external_id")
    return None


# The ATT&CK web pages of the objects a pattern can be, by the first letter of the ID
ATTACK_PAGES = {"G": "groups", "C": "campaigns", "S": "software"}


def attack_page(attack_id: str) -> str:
    """The ATT&CK web page of a group, campaign or software (e.g. G0016); "" for others."""
    kind = ATTACK_PAGES.get(attack_id[:1])
    return f"https://attack.mitre.org/{kind}/{attack_id}/" if kind else ""


@dataclass(frozen=True)
class Source:
    """A report ATT&CK cites, e.g. for "group X used technique T"."""

    title: str
    url: str


def usage_sources(bundle: dict[str, Any]) -> dict[tuple[str, str], Source]:
    """The report behind each "X used technique T" of ATT&CK, keyed by the ATT&CK IDs
    (X, T): the first source the relationship cites that has a URL. X is a group, a
    campaign or a software."""
    ids = {
        obj["id"]: attack_id
        for obj in bundle["objects"]
        if obj["type"] in {"intrusion-set", "campaign", "malware", "tool", "attack-pattern"}
        and is_active(obj)
        and (attack_id := attack_id_of(obj))
    }
    sources: dict[tuple[str, str], Source] = {}
    for obj in bundle["objects"]:
        if obj["type"] != "relationship" or obj.get("relationship_type") != "uses" or not is_active(obj):
            continue
        user, technique = ids.get(obj.get("source_ref", "")), ids.get(obj.get("target_ref", ""))
        if not user or not technique or not technique.startswith("T") or user.startswith("T"):
            continue
        cited = next((r for r in obj.get("external_references", []) if r.get("url")), None)
        if cited:
            sources.setdefault((user, technique), Source(cited.get("source_name", "") or cited["url"], cited["url"]))
    return sources


def _node_properties(obj: dict[str, Any], attack_id: str) -> dict[str, Any]:
    props: dict[str, Any] = {
        "id": attack_id,
        "stix_id": obj["id"],
        "name": obj.get("name", ""),
        "description": obj.get("description", ""),
    }
    stix_type = obj["type"]
    if stix_type == "x-mitre-tactic":
        props["shortname"] = obj["x_mitre_shortname"]
    elif stix_type == "attack-pattern":
        props["is_subtechnique"] = obj.get("x_mitre_is_subtechnique", False)
        props["platforms"] = obj.get("x_mitre_platforms", [])
    elif stix_type == "intrusion-set":
        props["aliases"] = obj.get("aliases", [])
    elif stix_type in ("malware", "tool"):
        props["type"] = stix_type
        props["platforms"] = obj.get("x_mitre_platforms", [])
    return props


def parse_bundle(bundle: dict[str, Any]) -> ParsedAttack:
    """Convert a STIX bundle into graph nodes and relationships.

    Revoked and deprecated objects are skipped, together with every
    relationship pointing to them.
    """
    objects = [obj for obj in bundle.get("objects", []) if is_active(obj)]
    parsed = ParsedAttack()
    stix_to_node: dict[str, tuple[str, str]] = {}  # STIX id -> (label, ATT&CK id)
    tactic_by_shortname: dict[str, str] = {}
    tactic_order: dict[str, int] = {}

    # First pass: nodes
    for obj in objects:
        if obj["type"] == "x-mitre-matrix":
            for index, tactic_ref in enumerate(obj.get("tactic_refs", [])):
                tactic_order[tactic_ref] = index
            continue
        label = LABELS.get(obj["type"])
        attack_id = attack_id_of(obj)
        if label is None or attack_id is None:
            continue
        props = _node_properties(obj, attack_id)
        parsed.nodes[label].append(props)
        stix_to_node[obj["id"]] = (label, attack_id)
        if label == "Tactic":
            tactic_by_shortname[props["shortname"]] = attack_id

    for tactic in parsed.nodes["Tactic"]:
        tactic["order"] = tactic_order.get(tactic["stix_id"])

    # Second pass: relationships
    for obj in objects:
        if obj["type"] == "attack-pattern" and obj["id"] in stix_to_node:
            _, technique_id = stix_to_node[obj["id"]]
            for phase in obj.get("kill_chain_phases", []):
                tactic_id = tactic_by_shortname.get(phase.get("phase_name", ""))
                if phase.get("kill_chain_name") == "mitre-attack" and tactic_id:
                    parsed.relationships.append(
                        Relationship("IN_TACTIC", "Technique", technique_id, "Tactic", tactic_id)
                    )
        elif obj["type"] == "relationship":
            rel_type = RELATIONSHIPS.get(obj.get("relationship_type", ""))
            source = stix_to_node.get(obj.get("source_ref", ""))
            target = stix_to_node.get(obj.get("target_ref", ""))
            if rel_type and source and target:
                description = obj.get("description", "") if rel_type in DESCRIBED_RELATIONSHIPS else ""
                parsed.relationships.append(Relationship(rel_type, *source, *target, description))

    return parsed


def _batches(rows: list[dict[str, Any]]) -> Iterator[list[dict[str, Any]]]:
    for start in range(0, len(rows), BATCH_SIZE):
        yield rows[start : start + BATCH_SIZE]


def load(driver: Driver, parsed: ParsedAttack, reset: bool = False) -> None:
    """Write parsed nodes and relationships to Neo4j (idempotent via MERGE)."""
    # Labels and relationship types come from the fixed mappings above,
    # so interpolating them into Cypher is safe.
    with driver.session() as session:
        if reset:
            session.run("MATCH (n) DETACH DELETE n").consume()

        for label in parsed.nodes:
            session.run(
                f"CREATE CONSTRAINT {label.lower()}_id IF NOT EXISTS "
                f"FOR (n:{label}) REQUIRE n.id IS UNIQUE"
            ).consume()

        for label, nodes in parsed.nodes.items():
            for batch in _batches(nodes):
                session.run(
                    f"UNWIND $rows AS row MERGE (n:{label} {{id: row.id}}) SET n += row",
                    rows=batch,
                ).consume()

        grouped: dict[tuple[str, str, str], list[dict[str, str]]] = defaultdict(list)
        for rel in parsed.relationships:
            grouped[(rel.type, rel.source_label, rel.target_label)].append(
                {"source": rel.source_id, "target": rel.target_id, "description": rel.description}
            )
        for (rel_type, source_label, target_label), rows in grouped.items():
            describe = " SET r.description = row.description" if rel_type in DESCRIBED_RELATIONSHIPS else ""
            for batch in _batches(rows):
                session.run(
                    f"UNWIND $rows AS row "
                    f"MATCH (s:{source_label} {{id: row.source}}) "
                    f"MATCH (t:{target_label} {{id: row.target}}) "
                    f"MERGE (s)-[r:{rel_type}]->(t){describe}",
                    rows=batch,
                ).consume()


def bundle_version(bundle: dict[str, Any]) -> str | None:
    """The ATT&CK release a bundle contains, from its x-mitre-collection object."""
    for obj in bundle.get("objects", []):
        if obj.get("type") == "x-mitre-collection":
            return obj.get("x_mitre_version")
    return None


def fetch_bundle(path: Path, url: str, expected_version: str | None = None) -> dict[str, Any]:
    """Load the STIX bundle from disk, downloading it first if missing.

    With expected_version, a bundle of any other ATT&CK release is rejected, so a
    stale or wrong file cannot silently change the results.
    """
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        log.info("Downloading %s", url)
        urllib.request.urlretrieve(url, path)
    with path.open(encoding="utf-8") as f:
        bundle = json.load(f)
    version = bundle_version(bundle)
    if expected_version is not None and version != expected_version:
        raise ValueError(f"{path} contains ATT&CK {version}, expected {expected_version}")
    return bundle


def load_attack_bundle() -> dict[str, Any]:
    """The pinned ATT&CK release (settings.attack_version)."""
    return fetch_bundle(settings.attack_bundle_path, settings.attack_stix_url, settings.attack_version)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset", action="store_true", help="delete all graph data first")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    log.info("MITRE ATT&CK Enterprise %s", settings.attack_version)
    parsed = parse_bundle(load_attack_bundle())
    for label, nodes in parsed.nodes.items():
        log.info("%-10s %5d nodes", label, len(nodes))
    log.info("%-10s %5d", "relations", len(parsed.relationships))

    with get_driver() as driver:
        load(driver, parsed, reset=args.reset)
    log.info("Import finished")


if __name__ == "__main__":
    main()
