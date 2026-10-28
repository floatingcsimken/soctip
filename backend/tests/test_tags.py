from app.extraction.tags import parse_tags

TECHNIQUES = {"T1059", "T1059.001", "T1558.003"}
TACTICS = [("TA0002", "Execution"), ("TA0006", "Credential Access"), ("TA0011", "Command and Control")]


def test_sigma_tags_are_read_in_any_case_and_separator():
    tags = parse_tags(
        "attack.t1059.001, attack.execution\n- attack.credential_access;T1558.003 | attack.command-and-control",
        TECHNIQUES,
        TACTICS,
    )
    assert tags.techniques == {"T1059.001": "attack.t1059.001", "T1558.003": "T1558.003"}
    assert tags.tactics == ["Execution", "Credential Access", "Command and Control"]
    assert tags.unknown == []


def test_tactic_ids_and_duplicates():
    tags = parse_tags("TA0006 attack.ta0006 credential-access t1059 T1059", TECHNIQUES, TACTICS)
    assert tags.tactics == ["Credential Access"]
    assert tags.techniques == {"T1059": "t1059"}  # the first spelling is kept


def test_tags_outside_the_release_are_reported():
    # A revoked ID, a tactic of older releases, a group tag and free text
    tags = parse_tags("attack.t1086 attack.defense_evasion attack.g0016 powershell", TECHNIQUES, TACTICS)
    assert tags.techniques == {} and tags.tactics == []
    assert tags.unknown == ["attack.t1086", "attack.defense_evasion", "attack.g0016", "powershell"]


def test_empty_input():
    tags = parse_tags("  ,; ", TECHNIQUES, TACTICS)
    assert tags.techniques == {} and tags.tactics == [] and tags.unknown == []
