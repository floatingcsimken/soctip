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


# The covered steps named in the explanation of a mitigation
MITIGATION_NAMED = 3
# A mitigation is targeted if its few most probable covered steps give most of its score
TARGETED_TOP = 5
TARGETED_SHARE = 0.8


def _percent(value: float) -> str:
    return f"{value:.0%}"


def _list(items: Sequence[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + f" and {items[-1]}"


def explain_candidate(candidate: Candidate, evidence: CandidateEvidence) -> str:
    """A short paragraph: the estimate, where it comes from (largest share first) and
    why the candidate counts as a next or a probably missed step."""
    sentences = [_estimate_sentence(candidate)]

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


# How specific a candidate is to this incident, by its lift. The same bands label the
# "Specific to this case" column of the UI (frontend/src/format.ts, specificity): change
# them together.
HIGHLY_SPECIFIC = 2.0
SOMEWHAT_SPECIFIC = 1.25
GENERIC = 0.8


def _estimate_sentence(candidate: Candidate) -> str:
    """The estimate compared with the technique's usual frequency among known attackers.

    Both numbers are written out instead of their ratio (the lift), so that the reader
    sees what is compared, and every band says the same thing: where the estimate stands
    relative to the usual frequency. The closing words are the UI's label for the band.
    """
    estimate = f"Estimated probability {_percent(candidate.probability)}"
    if candidate.lift <= 0:  # no known attacker has it: there is no average to compare to
        return f"{estimate}."
    usual = f"its usual frequency among known attackers (about {_percent(candidate.probability / candidate.lift)})"
    if candidate.lift >= HIGHLY_SPECIFIC:
        return f"{estimate}, far above {usual}: highly specific to this case."
    if candidate.lift >= SOMEWHAT_SPECIFIC:
        return f"{estimate}, above {usual}: somewhat specific to this case."
    if candidate.lift >= GENERIC:
        return f"{estimate}, close to {usual}: a generic step."
    return f"{estimate}, below {usual}: atypical for this case."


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
