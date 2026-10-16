from app.analysis.patterns import Pattern


PATTERN = Pattern("G", "G", "Group", frozenset({"T1", "T2"}), frozenset({"T3"}))


def test_profile_without_software_is_own_techniques():
    assert PATTERN.profile() == {"T1": 1.0, "T2": 1.0}


def test_profile_with_software_adds_weighted_techniques():
    assert PATTERN.profile(software_weight=0.5) == {"T1": 1.0, "T2": 1.0, "T3": 0.5}


def test_own_technique_weight_wins_over_software():
    pattern = Pattern("G", "G", "Group", frozenset({"T1"}), frozenset({"T1"}))
    assert pattern.profile(software_weight=0.5) == {"T1": 1.0}
