"""ATT&CK tags of alerts, read directly, without the language model.

SIEM and EDR detection rules usually carry ATT&CK tags: Sigma writes attack.t1059.001
and attack.execution, other tools T1059.001 or TA0002. A tagged technique is a fact
of the alert rather than a guess, so it is observed with full confidence; a tagged
tactic only tells the extraction which kind of step to look for.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable
from dataclasses import dataclass, field

# Any number of digits: whether the ID exists is checked against the loaded release
TECHNIQUE_TAG = re.compile(r"(?:attack\.)?(t\d+(?:\.\d+)?)", re.IGNORECASE)
TACTIC_ID_TAG = re.compile(r"(?:attack\.)?(ta\d+)", re.IGNORECASE)
SEPARATORS = re.compile(r"[\s,;|]+")
MAX_TAGS = 50


@dataclass(frozen=True)
class AlertTags:
    techniques: dict[str, str] = field(default_factory=dict)  # technique ID -> tag as written
    tactics: list[str] = field(default_factory=list)  # tactic names, in input order
    # Not a technique or tactic of the loaded ATT&CK release, e.g. an ID revoked
    # since, the old Defense Evasion tactic, or a group or software tag (attack.g0016)
    unknown: list[str] = field(default_factory=list)


def _key(name: str) -> str:
    """"Command and Control", "command-and-control" and "command_and_control" alike."""
    return re.sub(r"[^a-z]", "", name.lower())


def parse_tags(
    raw: str, techniques: Collection[str], tactics: Iterable[tuple[str, str]]
) -> AlertTags:
    """Tags separated by whitespace, commas, semicolons or |; tactics as (ID, name)."""
    by_id, by_name = {}, {}
    for tactic_id, name in tactics:
        by_id[tactic_id.upper()] = by_name[_key(name)] = name
    result = AlertTags()
    for tag in SEPARATORS.split(raw)[:MAX_TAGS]:
        tag = tag.strip("'\"-[]")
        if not tag:
            continue
        if match := TECHNIQUE_TAG.fullmatch(tag):
            technique = match.group(1).upper()
            if technique in techniques:
                result.techniques.setdefault(technique, tag)
                continue
        elif match := TACTIC_ID_TAG.fullmatch(tag):
            if tactic := by_id.get(match.group(1).upper()):
                if tactic not in result.tactics:
                    result.tactics.append(tactic)
                continue
        elif tactic := by_name.get(_key(tag.removeprefix("attack."))):
            if tactic not in result.tactics:
                result.tactics.append(tactic)
            continue
        if tag not in result.unknown:
            result.unknown.append(tag)
    return result
