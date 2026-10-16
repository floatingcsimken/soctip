import pytest

from app.analysis.similarity import SimilarityIndex, cosine, expand_hierarchy, jaccard


def test_expand_hierarchy_adds_parent_with_reduced_weight():
    expanded = expand_hierarchy({"T5.001": 1.0}, {"T5.001": "T5"}, parent_weight=0.5)
    assert expanded == {"T5.001": 1.0, "T5": 0.5}


def test_expand_hierarchy_keeps_higher_existing_parent_weight():
    expanded = expand_hierarchy({"T5.001": 1.0, "T5": 1.0}, {"T5.001": "T5"}, parent_weight=0.5)
    assert expanded["T5"] == 1.0


def test_zero_parent_weight_disables_expansion():
    assert expand_hierarchy({"T5.001": 1.0}, {"T5.001": "T5"}, parent_weight=0.0) == {"T5.001": 1.0}


def test_cosine():
    assert cosine({"a": 1.0, "b": 2.0}, {"a": 1.0, "b": 2.0}) == pytest.approx(1.0)
    assert cosine({"a": 1.0}, {"b": 1.0}) == 0.0
    assert cosine({}, {"a": 1.0}) == 0.0


def test_jaccard():
    assert jaccard({"a", "b"}, {"b", "c"}) == pytest.approx(1 / 3)
    assert jaccard(set(), set()) == 0.0


def test_rare_techniques_have_higher_idf(store):
    index = SimilarityIndex(store)
    assert index.idf("T5") > index.idf("T1")  # T5: 1 pattern, T1: 2 patterns
    assert index.idf("unknown") >= index.idf("T5")


def test_similarities_sorted_and_explained(store):
    matches = SimilarityIndex(store).similarities({"T1": 1.0, "T2": 1.0})
    assert [m.pattern.id for m in matches][0] == "G1"
    assert [m.similarity for m in matches] == sorted((m.similarity for m in matches), reverse=True)
    assert matches[0].shared_techniques == ("T1", "T2")
    assert "G3" not in {m.pattern.id for m in matches}


def test_subtechnique_matches_parent_only_pattern(store):
    matches = SimilarityIndex(store).similarities({"T5.001": 1.0})
    assert [m.pattern.id for m in matches] == ["G3"]
    assert matches[0].shared_techniques == ("T5",)


def test_jaccard_baseline_ignores_hierarchy(store):
    assert SimilarityIndex(store, method="jaccard").similarities({"T5.001": 1.0}) == []


def test_lower_confidence_lowers_similarity(store):
    index = SimilarityIndex(store)
    sure = index.similarities({"T1": 1.0, "T4": 1.0})
    unsure = index.similarities({"T1": 1.0, "T4": 0.2})
    g2 = lambda matches: next(m.similarity for m in matches if m.pattern.id == "G2")
    assert g2(unsure) < g2(sure)


def test_software_techniques_only_match_when_enabled(store):
    assert "G3" not in {m.pattern.id for m in SimilarityIndex(store).similarities({"T6": 1.0})}
    enriched = SimilarityIndex(store, software_weight=0.5).similarities({"T6": 1.0})
    assert "G3" in {m.pattern.id for m in enriched}


def test_store_without_removes_pattern(store):
    assert "G1" not in {p.id for p in store.without("G1").patterns}
    assert len(store.without("G1").patterns) == len(store.patterns) - 1
