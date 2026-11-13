import pytest

from app.analysis.ranking import RankingConfig
from app.analysis.similarity import SimilarityIndex
from app.explain import SharedTechnique, SimilarEvidence, explain_similar
from app.service import AnalysisService


def test_contributions_split_the_similarity_and_favour_rare_techniques(store):
    index = SimilarityIndex(store)
    shares = dict(index.contributions({"T1": 1.0, "T3": 1.0}, "G1"))
    assert sum(shares.values()) == pytest.approx(1.0)
    # T1 is in two profiles, T3 in two as well, but G1 has T3 and T1 with the same weight:
    # equal frequency, equal share
    assert shares["T1"] == pytest.approx(shares["T3"])
    rare = dict(index.contributions({"T2": 1.0, "T1": 1.0}, "G1"))
    assert index.frequency("T1") == index.frequency("T2")  # both in two of four profiles
    assert rare["T1"] == pytest.approx(rare["T2"])


def test_a_rare_shared_technique_carries_more_of_the_similarity(store):
    index = SimilarityIndex(store)
    # G2 has T1 (in two profiles) and T4 (only in G2's): T4 is the distinctive one
    shares = dict(index.contributions({"T1": 1.0, "T4": 1.0}, "G2"))
    assert index.frequency("T4") < index.frequency("T1")
    assert shares["T4"] > shares["T1"]


def _explanations(store, observed):
    service = AnalysisService(store, [], [], [], config=RankingConfig(software_weight=0.25))
    return service.analyze(observed).pattern_explanations


def test_service_explains_every_similar_attacker(store):
    explanations = _explanations(store, {"T1": 1.0, "T4": 1.0})
    g2 = explanations["G2"]
    assert g2[0].startswith("Its profile has 2 of the 2 observed techniques")
    assert any(line.startswith("Share of the similarity: T4 (Four)") for line in g2)
    assert any(line == "Not in its profile: T4 (Four)." for line in explanations["G1"])


def test_a_match_through_the_parent_is_named_as_a_family_match(store):
    # G3 lists only T5; the observed T5.001 counts for it through its parent
    g3 = _explanations(store, {"T5.001": 1.0})["G3"]
    assert any(line.startswith("Matched within the technique family only") and "T5 (Five)" in line for line in g3)


def test_a_technique_known_only_through_software_is_named(store):
    # G3 knows T6 only through its software (weight 0.25)
    g3 = _explanations(store, {"T6": 1.0, "T5": 1.0})["G3"]
    assert any(line == "Only through the group's software, with a smaller weight: T6 (Six)." for line in g3)


def test_an_exact_sub_technique_match_is_no_family_match():
    evidence = SimilarEvidence(
        kind="Campaign",
        matched=1,
        observed=1,
        missing=[],
        shared=[SharedTechnique("T1566.001 (Spearphishing Attachment)", 1.0, 0.05, "own")],
    )
    lines = explain_similar(evidence)
    assert lines == [
        "Its profile has 1 of the 1 observed techniques (directly, through its software or within the "
        "same technique family).",
        "Share of the similarity: T1566.001 (Spearphishing Attachment) 100% (in the profile of 5% of known "
        "attackers).",
        "Rare shared techniques count more: they are distinctive of this campaign.",
    ]
