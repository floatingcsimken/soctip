"""English explanations of the results, filled into fixed templates.

Deterministic: every sentence states a number the algorithm computed, so the
explanation cannot claim more than the evidence (ADR 0002). The only words of the
language model are its short selection reason, quoted and marked as the model's
(docs/experiments.md, F8: generated free-text explanations were not acceptable).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.analysis.ranking import Candidate
from app.extraction.extractor import ExtractedTechnique

MIN_SHARE = 0.005  # contributions below half a percent are not worth a mention


@dataclass(frozen=True)
class CandidateEvidence:
    """What the explanation of a ranked candidate refers to, collected by the service."""

    neighbours: int  # how many of the most similar known attackers have the technique
    k: int  # how many similar known attackers were considered
    closest: tuple[str, float] | None  # (name, similarity) of the most similar one of them
    together: tuple[str, int] | None  # (observed technique, patterns using both)
    followed: tuple[str, int, int] | None  # (observed technique, incidents with it later, of)
    tactics: Sequence[str]  # names of the candidate's tactics
    current_tactic: str | None  # name of the latest observed tactic


@dataclass(frozen=True)
class SharedTechnique:
    """One technique a similar known attacker shares with the incident."""

    label: str  # "T1558.003 (Kerberoasting)"
    share: float  # of the similarity
    frequency: float  # share of all known attackers with it: rare = distinctive
    # "own": in the attacker's profile; "software": only through its software (weight
    # 0.25); "family": only through the parent technique (sub-technique on one side)
    how: str


@dataclass(frozen=True)
class SimilarEvidence:
    """What the explanation of a similar known attacker refers to, collected by the service."""

    kind: str  # "Group" or "Campaign"
    matched: int  # observed techniques found in its profile (also via software or family)
    observed: int
    missing: Sequence[str]  # observed techniques it does not have, not even in the family
    shared: Sequence[SharedTechnique]  # largest share of the similarity first


TOP_SHARED = 3  # the techniques named as the main reasons
MIN_SHARED = 0.05  # a technique with less than 5% of the similarity is no main reason


def _percent(value: float) -> str:
    return f"{value:.0%}"


def _list(items: Sequence[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + f" and {items[-1]}"


def explain_candidate(candidate: Candidate, evidence: CandidateEvidence) -> list[str]:
    lift = (
        f", {candidate.lift:.1f} times its average frequency among known attackers"
        if candidate.lift > 0  # no known attacker has it: there is no average to compare to
        else ""
    )
    lines = [f"Probability {_percent(candidate.probability)}{lift}."]
    if evidence.current_tactic and evidence.tactics:
        tactics = _list(evidence.tactics)
        if candidate.phase == "next":
            lines.append(
                f"Listed as a next step: its tactic ({tactics}) is not earlier than the latest "
                f"observed tactic ({evidence.current_tactic})."
            )
        else:
            lines.append(
                f"Listed as probably missed: its tactic ({tactics}) comes before the latest "
                f"observed tactic ({evidence.current_tactic}), so it may have happened unnoticed."
            )

    shares = candidate.contributions
    if shares.similar > 0 and evidence.neighbours and evidence.closest:
        name, similarity = evidence.closest
        lines.append(
            f"{evidence.neighbours} of the {evidence.k} most similar known attackers use it "
            f"(directly or through their software); the closest of them is {name} "
            f"(similarity {_percent(similarity)})."
        )
    if shares.cooccurrence > 0 and evidence.together:
        technique, count = evidence.together
        attackers = "attacker" if count == 1 else "attackers"
        lines.append(f"{count} known {attackers} that used {technique} also used it.")
    if shares.sequence > 0:
        if evidence.followed and evidence.followed[1] > 0:
            technique, later, total = evidence.followed
            lines.append(
                f"In the Attack Flow incidents it came after {technique} in {later} of {total} cases."
            )
        else:
            lines.append(
                "In the Attack Flow incidents, steps of the same technique family or tactic as "
                "the observed ones were often followed by it."
            )

    total = shares.similar + shares.cooccurrence + shares.sequence
    if total > 0:
        parts = [
            f"{label} {_percent(value / total)}"
            for label, value in (
                ("similar attackers", shares.similar),
                ("co-occurrence", shares.cooccurrence),
                ("incident sequences", shares.sequence),
            )
            if value / total >= MIN_SHARE
        ]
        lines.append(f"Share of the probability: {', '.join(parts)}.")
    return lines


def explain_similar(evidence: SimilarEvidence) -> list[str]:
    """Why a known attacker counts as similar: which shared techniques make up the
    similarity, and how distinctive they are."""
    attacker = "group" if evidence.kind == "Group" else "campaign"
    lines = [
        f"Its profile has {evidence.matched} of the {evidence.observed} observed techniques "
        "(directly, through its software or within the same technique family)."
    ]
    if evidence.missing:
        lines.append(f"Not in its profile: {_list(evidence.missing)}.")
    main = [s for s in evidence.shared[:TOP_SHARED] if s.share >= MIN_SHARED] or list(evidence.shared[:1])
    if main:
        parts = [
            f"{s.label} {_percent(s.share)} (in the profile of {_percent(s.frequency)} of known attackers)"
            for s in main
        ]
        lines.append(f"Share of the similarity: {_list(parts)}.")
        if any(s.frequency < 0.1 for s in main):
            lines.append(f"Rare shared techniques count more: they are distinctive of this {attacker}.")
    software = [s.label for s in evidence.shared if s.how == "software"]
    if software:
        lines.append(
            f"Only through the {attacker}'s software, with a smaller weight: {_list(software)}."
        )
    family = [s.label for s in evidence.shared if s.how == "family"]
    if family:
        lines.append(
            "Matched within the technique family only (a sub-technique on one side, its parent on the "
            f"other), with half weight: {_list(family)}."
        )
    return lines


def explain_extracted(technique: ExtractedTechnique, chosen: bool, llm_used: bool | None) -> list[str]:
    """Why a technique was recognised (chosen) or suggested."""
    if technique.source == "tag":
        return [f'Taken directly from the alert tag "{technique.matched}"; no language model involved.']
    lines = []
    if technique.source == "llm":
        lines.append(
            f"Chosen by the language model from the closest search hits, with "
            f"{_percent(technique.confidence)} confidence."
        )
        if technique.reason:
            lines.append(f'The model\'s note: "{technique.reason}"')
    elif chosen and not llm_used:
        lines.append("The language model was not available: this is one of the closest search hits.")
    else:
        lines.append("A close search hit that the language model did not choose.")
    match = f"(similarity {technique.similarity:.2f})"
    if technique.match_kind == "action":
        lines.append(f'Best matching action: "{technique.matched}" {match}.')
    elif technique.match_kind == "translation":
        lines.append(f"Best match: the English translation of the text as a whole {match}.")
    else:
        lines.append(f"Best match: the text as a whole {match}.")
    return lines
