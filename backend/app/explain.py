"""English explanations of the results, filled into fixed templates.

A ranked candidate and a mitigation get a short paragraph, the recognised techniques
a few lines.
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
class MitigationEvidence:
    """What the explanation of a mitigation refers to, collected by the service."""

    blocked: Sequence[tuple[str, float]]  # (label, probability) of the covered candidates, most probable first
    in_next: int  # how many of them are among the listed next steps
    next_listed: int  # how many next steps are listed
    in_missed: int  # how many of them are among the listed probably missed steps
    missed_listed: int


# The covered candidates named one by one; the rest are summed up
MITIGATION_NAMED = 5


def _percent(value: float) -> str:
    return f"{value:.0%}"


def _list(items: Sequence[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + f" and {items[-1]}"


def explain_candidate(candidate: Candidate, evidence: CandidateEvidence) -> str:
    """A short paragraph: the estimate, where it comes from (largest share first) and
    why the candidate counts as a next or a probably missed step."""
    lift = (
        f", {candidate.lift:.1f}× its usual frequency among known attackers"
        if candidate.lift > 0  # no known attacker has it: there is no average to compare to
        else ""
    )
    sentences = [f"Estimated probability {_percent(candidate.probability)}{lift}."]

    shares = candidate.contributions
    total = shares.similar + shares.cooccurrence + shares.sequence
    sources = [
        (shares.similar, "similar known attackers", _similar_detail(evidence)),
        (shares.cooccurrence, "co-occurrence", _together_detail(evidence)),
        (shares.sequence, "real incident sequences", _sequence_detail(evidence)),
    ]
    # Largest share first; the stable sort keeps the order above for ties
    sources = sorted(
        ((value / total, name, detail) for value, name, detail in sources if total > 0 and value / total >= MIN_SHARE),
        key=lambda source: -source[0],
    )
    for index, (share, name, detail) in enumerate(sources):
        if len(sources) == 1:
            sentences.append(f"It comes from {name}: {detail}.")
        elif index == 0:
            sentences.append(f"The largest part ({_percent(share)}) comes from {name}: {detail}.")
        else:
            sentences.append(f"{name[0].upper()}{name[1:]} add{'' if name.endswith('s') else 's'} {_percent(share)}: {detail}.")

    if evidence.current_tactic and evidence.tactics:
        tactics = _list(evidence.tactics)
        if candidate.phase == "next":
            sentences.append(
                f"Shown as a next step: its tactic ({tactics}) does not come before the latest "
                f"observed one ({evidence.current_tactic})."
            )
        else:
            sentences.append(
                f"Marked as probably missed: its tactic ({tactics}) comes before the latest "
                f"observed one ({evidence.current_tactic}), so it may have happened unnoticed."
            )
    return " ".join(sentences)


def _similar_detail(evidence: CandidateEvidence) -> str:
    if evidence.neighbours and evidence.closest:
        # "Use it" includes their software (weight 0.25), as in the profiles
        return f"{evidence.neighbours} of the {evidence.k} most similar use it (closest: {evidence.closest[0]})"
    # Only the smoothing towards the average frequency (beta) gives this part
    return f"none of the {evidence.k} most similar use it, so this part is its general frequency"


def _together_detail(evidence: CandidateEvidence) -> str:
    if evidence.together:
        technique, count = evidence.together
        return f"{count} known {'attacker' if count == 1 else 'attackers'} that used {technique} also used it"
    return "known attackers often use it together with the observed techniques"


def _sequence_detail(evidence: CandidateEvidence) -> str:
    if evidence.followed and evidence.followed[1] > 0:
        technique, later, total = evidence.followed
        return f"it followed {technique} in {later} of {total} Attack Flow incidents"
    return (
        "in the Attack Flow incidents, steps of the same technique family or tactic as the "
        "observed ones were often followed by it"
    )


def explain_mitigation(coverage: float, evidence: MitigationEvidence) -> str:
    """A short paragraph: what the coverage adds up from (the most probable covered
    candidates by name, the rest summed up) and how it relates to the listed steps."""
    blocked = evidence.blocked
    if not blocked:
        return ""
    named = [f"{label} ({_percent(p)})" for label, p in blocked[:MITIGATION_NAMED]]
    expected = f"Expected to block {coverage:.1f} of the likely steps"
    if len(blocked) == 1:
        sentences = [f"{expected}: the probability of the one candidate it mitigates, {named[0]}."]
    elif len(blocked) <= MITIGATION_NAMED:
        sentences = [
            f"{expected}: the sum of the probabilities of the {len(blocked)} candidates it mitigates, "
            f"{_list(named)}."
        ]
    else:
        top = sum(p for _, p in blocked[:MITIGATION_NAMED])
        rest = blocked[MITIGATION_NAMED:]
        largest_rest = rest[0][1]  # most probable first
        bound = "each under 1%" if largest_rest < 0.01 else f"none of them above {_percent(largest_rest)}"
        sentences = [
            f"{expected}: the sum of the probabilities of the {len(blocked)} candidates it mitigates.",
            f"The {MITIGATION_NAMED} most probable give {top:.1f} of this "
            f"({_percent(top / coverage) if coverage > 0 else '0%'}): {_list(named)}.",
            f"The other {len(rest)} add {coverage - top:.1f} together, {bound}.",
        ]

    def among(count: int, listed: int, steps: str) -> str:
        return f"{count} of them {'is' if count == 1 else 'are'} among the {listed} most probable {steps}"

    if evidence.in_next and evidence.in_missed:
        sentences.append(
            f"{among(evidence.in_next, evidence.next_listed, 'next steps')} and {evidence.in_missed} "
            f"among the {evidence.missed_listed} most probable missed ones."
        )
    elif evidence.in_next:
        sentences.append(f"{among(evidence.in_next, evidence.next_listed, 'next steps')}.")
    elif evidence.in_missed:
        sentences.append(f"{among(evidence.in_missed, evidence.missed_listed, 'missed steps')}.")
    else:
        sentences.append("None of them is among the listed next or probably missed steps.")
    return " ".join(sentences)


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
