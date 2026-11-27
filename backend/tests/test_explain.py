from app.analysis.ranking import Candidate, Contributions
from app.explain import (
    CandidateEvidence,
    MitigationEvidence,
    explain_candidate,
    explain_extracted,
    explain_mitigation,
)
from app.extraction.extractor import ExtractedTechnique


def _candidate(phase="next", lift=2.5, contributions=Contributions(0.2, 0.1, 0.1)) -> Candidate:
    return Candidate("T3", "Three", 0.4, lift, 0.4, 0, phase, ("G1",), contributions)


EVIDENCE = CandidateEvidence(
    neighbours=6,
    k=40,
    closest=("APT29", 0.62),
    together=("T1 (One)", 12),
    followed=("T1 (One)", 4, 9),
    tactics=["Lateral Movement"],
    current_tactic="Credential Access",
)


def test_candidate_explanation_gives_the_analyst_points_with_every_piece_of_evidence():
    assert explain_candidate(_candidate(), EVIDENCE) == [
        "May still be ahead: it is a Lateral Movement step, at or after the latest observed tactic "
        "(Credential Access).",
        "Similar attackers use it: 6 of the 40 known attackers most similar to this incident (closest: APT29).",
        "Goes with what you observed: 12 known attackers that used T1 (One) also used it.",
        "Seen in real incidents: it followed T1 (One) in 4 of 9 documented incidents (Attack Flow).",
        "Characteristic of this case: 40% here, against about 16% among known attackers in general.",
    ]


def test_no_score_arithmetic_for_the_analyst():
    text = " ".join(explain_candidate(_candidate(lift=9.1), EVIDENCE))
    assert "comes from" not in text and "largest part" not in text  # no share of the score
    assert "×" not in text and "Estimated probability" not in text  # the UI shows the probability


def test_specificity_in_the_bands_of_the_ui():
    def last(lift):
        return explain_candidate(_candidate(lift=lift), EVIDENCE)[-1]

    assert last(2.0).startswith("Characteristic of this case: 40% here, against about 20%")
    assert last(1.99).startswith("Somewhat characteristic")
    assert last(1.25).startswith("Somewhat characteristic of this case: 40% here, against about 32%")
    assert last(1.24).startswith("A common step")
    assert last(0.8) == (
        "A common step: about as frequent among known attackers in general (50%), so it says little about this attacker."
    )
    assert last(0.79) == "Unusual for this case: 40% here, against about 51% among known attackers in general."


def test_evidence_is_ordered_by_strength_and_unused_sources_left_out():
    points = explain_candidate(_candidate(contributions=Contributions(0.1, 0.0, 0.3)), EVIDENCE)
    assert points[1].startswith("Seen in real incidents")  # sequences first: the largest share
    assert points[2].startswith("Similar attackers use it")
    assert not any("also used it" in p for p in points)


def test_a_missed_step_without_a_baseline():
    points = explain_candidate(_candidate("missed", 0.0, Contributions(similar=0.4)), EVIDENCE)
    assert points[0] == (
        "May have happened unnoticed: it is a Lateral Movement step, before the latest observed tactic "
        "(Credential Access). Worth checking the logs for it."
    )
    assert len(points) == 2  # no comparison without an average
    assert not any("Attack Flow" in p for p in points)


def test_evidence_from_a_coarser_level_or_the_average():
    evidence = CandidateEvidence(0, 40, None, None, None, [], None)
    points = explain_candidate(_candidate(contributions=Contributions(0.1, 0.0, 0.4)), evidence)
    assert "steps similar to the observed ones" in points[0]
    assert points[1].startswith("None of the 40 most similar known attackers use it")
    assert not any("ahead" in p for p in points)  # no observed tactic to compare to


def _blocked(*probabilities: float) -> list[tuple[str, float]]:
    return [(f"T{i} Name{i}", p) for i, p in enumerate(probabilities, start=1)]


def test_a_targeted_mitigation_names_the_steps_it_counters_and_when_they_matter():
    blocked = _blocked(0.6, 0.5, 0.4, 0.3, 0.2, 0.08, 0.02)
    evidence = MitigationEvidence(blocked, in_next=3, next_listed=15, in_missed=2, missed_listed=15)
    assert explain_mitigation(2.1, evidence) == (
        "It counters some of the most likely steps of this attack: T1 Name1 (60%), T2 Name2 (50%), "
        "T3 Name3 (40%) and 4 more. "
        "3 of them are likely next steps it can still prevent, and 2 probably happened already: "
        "worth checking whether they did. "
        "A targeted measure: almost all of its effect comes from these few steps."
    )
    assert "sum of the probabilities" not in explain_mitigation(2.1, evidence)  # no score arithmetic


def test_a_broad_mitigation():
    blocked = _blocked(0.2, 0.1, 0.1, 0.1, 0.1, *([0.05] * 20))  # the top 5 give 0.6 of 1.6
    evidence = MitigationEvidence(blocked, in_next=1, next_listed=15, in_missed=0, missed_listed=15)
    assert explain_mitigation(1.6, evidence) == (
        "It counters 25 possible steps of this attack, among them T1 Name1 (20%), T2 Name2 (10%) "
        "and T3 Name3 (10%). "
        "1 of them is a likely next step it can still prevent. "
        "A broad measure: it helps against many less likely steps at once rather than a few specific ones."
    )


def test_mitigation_explanation_of_a_few_steps():
    one = MitigationEvidence(_blocked(0.4), in_next=1, next_listed=15, in_missed=0, missed_listed=15)
    assert explain_mitigation(0.4, one) == (
        "It counters one likely step of this attack: T1 Name1 (40%). It is a likely next step it can still prevent."
    )
    two = MitigationEvidence(_blocked(0.4, 0.1), in_next=0, next_listed=15, in_missed=1, missed_listed=4)
    assert explain_mitigation(0.5, two) == (
        "It counters some of the most likely steps of this attack: T1 Name1 (40%) and T2 Name2 (10%). "
        "1 of them probably happened already: worth checking whether it did. "
        "A targeted measure: all of its effect comes from these steps."
    )
    none = MitigationEvidence(_blocked(0.4, 0.1), in_next=0, next_listed=15, in_missed=0, missed_listed=15)
    assert "None of them is among the listed next or probably missed steps." in explain_mitigation(0.5, none)
    assert explain_mitigation(0.0, MitigationEvidence([], 0, 15, 0, 15)) == ""


def test_extracted_explanations():
    tag = ExtractedTechnique("T1", "One", 1.0, "alert tag", "tag", "tag", "attack.t1", 1.0)
    assert "alert tag \"attack.t1\"" in explain_extracted(tag, True, None)[0]

    llm = ExtractedTechnique("T1", "One", 0.8, "SPN requests", "llm", "action", "Requested tickets", 0.71)
    assert explain_extracted(llm, True, True) == [
        "Chosen by the language model from the closest search hits, with 80% confidence.",
        'The model\'s note: "SPN requests"',
        'Best matching action: "Requested tickets" (similarity 0.71).',
    ]

    hit = ExtractedTechnique("T1", "One", 0.6, "closest", "search", "translation", "x", 0.6)
    assert explain_extracted(hit, True, False)[0].startswith("The language model was not available")
    assert explain_extracted(hit, False, True)[0].startswith("A close search hit")
    assert "English translation" in explain_extracted(hit, False, True)[1]
