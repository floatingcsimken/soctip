from app.analysis.ranking import Candidate, Contributions
from app.explain import CandidateEvidence, explain_candidate, explain_extracted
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


def test_candidate_explanation_states_every_piece_of_evidence():
    lines = explain_candidate(_candidate(), EVIDENCE)
    assert lines == [
        "Probability 40%, 2.5 times its average frequency among known attackers.",
        "Listed as a next step: its tactic (Lateral Movement) is not earlier than the latest "
        "observed tactic (Credential Access).",
        "6 of the 40 most similar known attackers use it (directly or through their software); "
        "the closest of them is APT29 (similarity 62%).",
        "12 known attackers that used T1 (One) also used it.",
        "In the Attack Flow incidents it came after T1 (One) in 4 of 9 cases.",
        "Share of the probability: similar attackers 50%, co-occurrence 25%, incident sequences 25%.",
    ]


def test_models_without_contribution_are_not_mentioned():
    lines = explain_candidate(_candidate("missed", 0.0, Contributions(similar=0.4)), EVIDENCE)
    assert lines[0] == "Probability 40%."  # no average to compare to
    assert lines[1].startswith("Listed as probably missed")
    assert not any("also used it" in line or "Attack Flow" in line for line in lines)
    assert lines[-1] == "Share of the probability: similar attackers 100%."


def test_sequence_evidence_from_a_coarser_level():
    evidence = CandidateEvidence(0, 40, None, None, None, [], None)
    lines = explain_candidate(_candidate(contributions=Contributions(sequence=0.4)), evidence)
    assert "same technique family or tactic" in lines[1]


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
