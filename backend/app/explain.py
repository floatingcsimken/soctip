"""English explanations of the results, filled into fixed templates.

A ranked candidate and the recognised techniques get a few short points, a mitigation
a short paragraph.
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


# The covered steps named in the explanation of a mitigation
MITIGATION_NAMED = 3
# A mitigation is targeted if its few most probable covered steps give most of its score
TARGETED_TOP = 5
TARGETED_SHARE = 0.8


def _percent(value: float) -> str:
    return f"{value:.0%}"


def _list(items: Sequence[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + f" and {items[-1]}"


def explain_candidate(candidate: Candidate, evidence: CandidateEvidence) -> list[str]:
    """Short points for the analyst: where the step stands in the attack, what in this
    incident points to it (strongest evidence first), and how typical it is of this case.

    The probability itself is shown next to the explanation, so it is not repeated, and
    the inner workings of the score (its parts and their weights) are left out: the
    points state the evidence, not the arithmetic.
    """
    points = []
    stage = _stage_point(candidate, evidence)
    if stage:
        points.append(stage)

    shares = candidate.contributions
    total = shares.similar + shares.cooccurrence + shares.sequence
    sources = [
        (shares.similar, _similar_point(evidence)),
        (shares.cooccurrence, _together_point(evidence)),
        (shares.sequence, _sequence_point(evidence)),
    ]
    # Strongest evidence first; the stable sort keeps the order above for ties
    points.extend(
        point
        for _, point in sorted(
            ((value, point) for value, point in sources if total > 0 and value / total >= MIN_SHARE),
            key=lambda source: -source[0],
        )
    )

    typical = _specificity_point(candidate)
    if typical:
        points.append(typical)
    return points


# How specific a candidate is to this incident, by its lift. The same bands label the
# graph's details panel in the UI (frontend/src/format.ts, specificity): change them together.
HIGHLY_SPECIFIC = 2.0
SOMEWHAT_SPECIFIC = 1.25
GENERIC = 0.8


def _stage_point(candidate: Candidate, evidence: CandidateEvidence) -> str | None:
    if not (evidence.current_tactic and evidence.tactics):
        return None
    tactics = _list(evidence.tactics)
    if candidate.phase == "next":
        return (
            f"May still be ahead: it is a {tactics} step, at or after the latest observed "
            f"tactic ({evidence.current_tactic})."
        )
    return (
        f"May have happened unnoticed: it is a {tactics} step, before the latest observed "
        f"tactic ({evidence.current_tactic}). Worth checking the logs for it."
    )


def _specificity_point(candidate: Candidate) -> str | None:
    """How typical the step is of this incident, against its frequency among known attackers.

    Both numbers are written out instead of their ratio (the lift), so that the reader
    sees what is compared.
    """
    if candidate.lift <= 0:  # no known attacker has it: there is no average to compare to
        return None
    here = _percent(candidate.probability)
    usual = _percent(candidate.probability / candidate.lift)
    if candidate.lift >= HIGHLY_SPECIFIC:
        return f"Characteristic of this case: {here} here, against about {usual} among known attackers in general."
    if candidate.lift >= SOMEWHAT_SPECIFIC:
        return f"Somewhat characteristic of this case: {here} here, against about {usual} among known attackers in general."
    if candidate.lift >= GENERIC:
        return (
            f"A common step: about as frequent among known attackers in general ({usual}), "
            "so it says little about this attacker."
        )
    return f"Unusual for this case: {here} here, against about {usual} among known attackers in general."


def _similar_point(evidence: CandidateEvidence) -> str:
    if evidence.neighbours and evidence.closest:
        # "Use it" includes their software (weight 0.25), as in the profiles
        return (
            f"Similar attackers use it: {evidence.neighbours} of the {evidence.k} known attackers most "
            f"similar to this incident (closest: {evidence.closest[0]})."
        )
    # Only the smoothing towards the average frequency (beta) gives this part
    return f"None of the {evidence.k} most similar known attackers use it; it is ranked by how common it is in general."


def _together_point(evidence: CandidateEvidence) -> str:
    if evidence.together:
        technique, count = evidence.together
        return (
            f"Goes with what you observed: {count} known {'attacker' if count == 1 else 'attackers'} "
            f"that used {technique} also used it."
        )
    return "Goes with what you observed: known attackers often use it together with the observed techniques."


def _sequence_point(evidence: CandidateEvidence) -> str:
    if evidence.followed and evidence.followed[1] > 0:
        technique, later, total = evidence.followed
        return f"Seen in real incidents: it followed {technique} in {later} of {total} documented incidents (Attack Flow)."
    return (
        "Seen in real incidents: in documented incidents (Attack Flow), steps similar to the observed "
        "ones were often followed by it."
    )


def explain_mitigation(coverage: float, evidence: MitigationEvidence) -> str:
    """Why the mitigation is suggested for this incident, for the analyst: which likely
    steps of the attack it counters, whether they are still ahead (to prevent) or probably
    happened already (to check), and whether it is a targeted or a broad measure.

    The score itself (the sum of the covered probabilities) is not explained here: the
    UI shows it as the expected number of steps the mitigation stops.
    """
    blocked = evidence.blocked
    if not blocked:
        return ""
    single = len(blocked) == 1
    named = [f"{label} ({_percent(p)})" for label, p in blocked[:MITIGATION_NAMED]]
    top = sum(p for _, p in blocked[:TARGETED_TOP])
    targeted = coverage <= 0 or top / coverage >= TARGETED_SHARE

    if single:
        sentences = [f"It counters one likely step of this attack: {named[0]}."]
    elif targeted:
        more = len(blocked) - len(named)
        steps = f"{', '.join(named)} and {more} more" if more else _list(named)
        sentences = [f"It counters some of the most likely steps of this attack: {steps}."]
    else:
        sentences = [f"It counters {len(blocked)} possible steps of this attack, among them {_list(named)}."]

    def subject(count: int) -> str:
        return "It" if single else f"{count} of them"

    def pronoun(count: int) -> str:
        return "it" if count == 1 else "they"

    ahead = "is a likely next step" if evidence.in_next == 1 else "are likely next steps"
    if evidence.in_next and evidence.in_missed:
        sentences.append(
            f"{subject(evidence.in_next)} {ahead} it can still prevent, and {evidence.in_missed} probably "
            f"happened already: worth checking whether {pronoun(evidence.in_missed)} did."
        )
    elif evidence.in_next:
        sentences.append(f"{subject(evidence.in_next)} {ahead} it can still prevent.")
    elif evidence.in_missed:
        sentences.append(
            f"{subject(evidence.in_missed)} probably happened already: worth checking whether "
            f"{pronoun(evidence.in_missed)} did."
        )
    else:
        sentences.append(
            "It is not among the listed next or probably missed steps."
            if single
            else "None of them is among the listed next or probably missed steps."
        )

    if not single:
        if not targeted:
            sentences.append("A broad measure: it helps against many less likely steps at once rather than a few specific ones.")
        elif len(blocked) <= TARGETED_TOP:
            sentences.append("A targeted measure: all of its effect comes from these steps.")
        else:
            sentences.append("A targeted measure: almost all of its effect comes from these few steps.")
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
