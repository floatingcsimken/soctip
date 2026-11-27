"""Concrete values of the incident (IP addresses, domains, hashes, files, accounts) from its text.

Plain regular expressions, no language model: the values are shown back to the analyst
next to the steps and mitigations they matter for, exactly as written (a defanged
"1.2.3[.]4" stays defanged, so it is not clickable by accident). Spans already taken by
a longer kind (a URL, a path) are not matched again by a shorter one (its domain, its
file name).
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from typing import Literal

IndicatorKind = Literal["url", "email", "ip", "hash", "path", "account", "file", "domain", "host"]

MAX_PER_KIND = 10

DOT = r"(?:\.|\[\.\]|\(\.\))"  # "." or its defanged forms
FILE_EXTENSIONS = (
    "exe dll sys ps1 psm1 bat cmd vbs vbe js jse wsf hta lnk scr msi jar py sh elf bin "
    "doc docx docm xls xlsx xlsm ppt pptx pdf rtf one iso img zip rar 7z gz tar tmp dat log "
    "txt csv json xml html htm ini cfg conf yml yaml"
).split()
# Domains of internal networks: a host of the organisation, not an external domain
INTERNAL_SUFFIXES = ("local", "lan", "internal", "corp", "intra", "home", "localdomain")

PATTERNS: list[tuple[IndicatorKind, re.Pattern[str]]] = [
    ("url", re.compile(r"\b(?:hxxps?|https?|ftp)(?::|\[:\])//[^\s<>\"']+", re.IGNORECASE)),
    ("email", re.compile(rf"\b[\w.+-]+(?:@|\[@\]|\[at\])[\w-]+(?:{DOT}[\w-]+)+", re.IGNORECASE)),
    ("ip", re.compile(rf"(?<![\w.])(?:\d{{1,3}}{DOT}){{3}}\d{{1,3}}(?!\w|\.\d)")),
    ("ip", re.compile(r"(?<![\w:])(?:[0-9a-f]{0,4}:){2,7}[0-9a-f]{0,4}(?![\w:])", re.IGNORECASE)),
    ("hash", re.compile(r"\b(?:[0-9a-f]{64}|[0-9a-f]{40}|[0-9a-f]{32})\b", re.IGNORECASE)),
    ("path", re.compile(r"\b[a-z]:\\[^\s<>\"'|,;]+", re.IGNORECASE)),
    ("path", re.compile(r"(?<![\w/.])/(?:[\w.-]+/)+[\w.-]+")),
    ("account", re.compile(r"\b[a-z0-9][a-z0-9.-]+\\[a-z0-9._$-]+", re.IGNORECASE)),
    ("file", re.compile(rf"\b[\w-]+(?:\.[\w-]+)*\.(?:{'|'.join(FILE_EXTENSIONS)})\b", re.IGNORECASE)),
    ("domain", re.compile(rf"\b(?:[a-z0-9-]+{DOT})+[a-z]{{2,24}}\b", re.IGNORECASE)),
]


@dataclass(frozen=True)
class Indicator:
    kind: IndicatorKind
    value: str


def find_indicators(text: str) -> list[Indicator]:
    """The concrete values in the text, in order of appearance within each kind, each once."""
    taken: list[tuple[int, int]] = []
    found: list[tuple[int, Indicator]] = []
    for kind, pattern in PATTERNS:
        for match in pattern.finditer(text):
            start, end = match.span()
            if any(start < e and s < end for s, e in taken):
                continue
            value = match.group().rstrip(".,;:)]}")
            indicator = _classify(kind, value)
            if indicator is None:
                continue
            taken.append((start, end))
            found.append((start, indicator))

    result: list[Indicator] = []
    counts: dict[str, int] = {}
    for _, indicator in sorted(found, key=lambda f: f[0]):
        if indicator in result or counts.get(indicator.kind, 0) >= MAX_PER_KIND:
            continue
        counts[indicator.kind] = counts.get(indicator.kind, 0) + 1
        result.append(indicator)
    return result


def _refang(value: str) -> str:
    return re.sub(r"\[\.\]|\(\.\)", ".", value).replace("[:]", ":")


def _classify(kind: IndicatorKind, value: str) -> Indicator | None:
    """The indicator, or None when the match is no real value of its kind."""
    if kind == "ip":
        try:
            ipaddress.ip_address(_refang(value))
        except ValueError:
            return None  # 999.1.1.1, or a time like 10:20:30
    elif kind == "domain":
        plain = _refang(value).lower()
        if plain.rsplit(".", 1)[-1] in FILE_EXTENSIONS:
            return None
        if plain.rsplit(".", 1)[-1] in INTERNAL_SUFFIXES:
            return Indicator("host", value)
    elif kind == "hash" and value.isdigit():
        return None  # a long number, not a hash
    return Indicator(kind, value)
