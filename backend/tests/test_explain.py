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


def test_candidate_explanation_is_one_paragraph_with_every_piece_of_evidence():
    assert explain_candidate(_candidate(), EVIDENCE) == (
        "Estimated probability 40%, 2.5× its usual frequency among known attackers. "
        "The largest part (50%) comes from similar known attackers: 6 of the 40 most similar use it "
        "(closest: APT29). "
        "Co-occurrence adds 25%: 12 known attackers that used T1 (One) also used it. "
        "Real incident sequences add 25%: it followed T1 (One) in 4 of 9 Attack Flow incidents. "
        "Shown as a next step: its tactic (Lateral Movement) does not come before the latest "
        "observed one (Credential Access)."
    )


def test_sources_are_ordered_by_share_and_unused_ones_left_out():
    text = explain_candidate(_candidate(contributions=Contributions(0.1, 0.0, 0.3)), EVIDENCE)
    assert text.index("Attack Flow") < text.index("most similar")  # sequences first: 75%
    assert "The largest part (75%) comes from real incident sequences" in text
    assert "also used it" not in text


def test_a_single_source_and_a_missed_step():
    text = explain_candidate(_candidate("missed", 0.0, Contributions(similar=0.4)), EVIDENCE)
    assert text.startswith("Estimated probability 40%. It comes from similar known attackers:")  # no average
    assert "Marked as probably missed" in text
    assert "Attack Flow" not in text


def test_evidence_from_a_coarser_level_or_the_average():
    evidence = CandidateEvidence(0, 40, None, None, None, [], None)
    text = explain_candidate(_candidate(contributions=Contributions(0.1, 0.0, 0.4)), evidence)
    assert "same technique family or tactic" in text
    assert "none of the 40 most similar use it" in text
    assert "next step" not in text  # no observed tactic to compare to


def _blocked(*probabilities: float) -> list[tuple[str, float]]:
    return [(f"T{i} Name{i}", p) for i, p in enumerate(probabilities, start=1)]


def test_mitigation_explanation_names_the_largest_parts_and_sums_up_the_rest():
    blocked = _blocked(0.6, 0.5, 0.4, 0.3, 0.2, 0.08, 0.02)
    evidence = MitigationEvidence(blocked, in_next=3, next_listed=15, in_missed=2, missed_listed=15)
    assert explain_mitigation(2.1, evidence) == (
        "Expected to block 2.1 of the likely steps: the sum of the probabilities of the 7 candidates it "
        "mitigates. The 5 most probable give 2.0 of this (95%): T1 Name1 (60%), T2 Name2 (50%), "
        "T3 Name3 (40%), T4 Name4 (30%) and T5 Name5 (20%). The other 2 add 0.1 together, none of them "
        "above 8%. 3 of them are among the 15 most probable next steps and 2 among the 15 most probable "
        "missed ones."
    )


def test_mitigation_explanation_of_a_few_candidates():
    one = MitigationEvidence(_blocked(0.4), in_next=1, next_listed=15, in_missed=0, missed_listed=15)
    assert explain_mitigation(0.4, one) == (
        "Expected to block 0.4 of the likely steps: the probability of the one candidate it mitigates, "
        "T1 Name1 (40%). 1 of them is among the 15 most probable next steps."
    )
    two = MitigationEvidence(_blocked(0.4, 0.1), in_next=0, next_listed=15, in_missed=1, missed_listed=4)
    text = explain_mitigation(0.5, two)
    assert "of the 2 candidates it mitigates, T1 Name1 (40%) and T2 Name2 (10%)." in text
    assert "most probable give" not in text  # nothing left to sum up
    assert text.endswith("1 of them is among the 4 most probable missed steps.")


def test_mitigation_explanation_of_many_negligible_candidates():
    blocked = _blocked(0.5, 0.4, 0.3, 0.2, 0.1, *([0.004] * 50))
    evidence = MitigationEvidence(blocked, in_next=0, next_listed=15, in_missed=0, missed_listed=15)
    text = explain_mitigation(1.7, evidence)
    assert "The other 50 add 0.2 together, each under 1%." in text
    assert text.endswith("None of them is among the listed next or probably missed steps.")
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
