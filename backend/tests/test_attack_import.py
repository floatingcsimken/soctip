import json

import pytest

from app.ingest.attack_import import (
    Relationship,
    Source,
    attack_page,
    bundle_version,
    fetch_bundle,
    parse_bundle,
    usage_sources,
)


def _ext(attack_id: str) -> list[dict[str, str]]:
    return [{"source_name": "mitre-attack", "external_id": attack_id}]


def _rel(rel_type: str, source: str, target: str, **extra) -> dict:
    return {
        "type": "relationship",
        "id": f"relationship--{source}-{target}",
        "relationship_type": rel_type,
        "source_ref": source,
        "target_ref": target,
        **extra,
    }


BUNDLE = {
    "type": "bundle",
    "objects": [
        {
            "type": "x-mitre-matrix",
            "id": "x-mitre-matrix--1",
            "tactic_refs": ["x-mitre-tactic--disc", "x-mitre-tactic--cred"],
        },
        {
            "type": "x-mitre-tactic", "id": "x-mitre-tactic--cred", "name": "Credential Access",
            "x_mitre_shortname": "credential-access", "external_references": _ext("TA0006"),
        },
        {
            "type": "x-mitre-tactic", "id": "x-mitre-tactic--disc", "name": "Discovery",
            "x_mitre_shortname": "discovery", "external_references": _ext("TA0007"),
        },
        {
            "type": "attack-pattern", "id": "attack-pattern--steal", "name": "Steal or Forge Kerberos Tickets",
            "external_references": _ext("T1558"), "x_mitre_platforms": ["Windows"],
            "kill_chain_phases": [{"kill_chain_name": "mitre-attack", "phase_name": "credential-access"}],
        },
        {
            "type": "attack-pattern", "id": "attack-pattern--kerb", "name": "Kerberoasting",
            "external_references": _ext("T1558.003"), "x_mitre_is_subtechnique": True,
            "kill_chain_phases": [{"kill_chain_name": "mitre-attack", "phase_name": "credential-access"}],
        },
        {
            "type": "attack-pattern", "id": "attack-pattern--old", "name": "Old technique",
            "external_references": _ext("T9999"), "revoked": True,
        },
        {
            "type": "attack-pattern", "id": "attack-pattern--depr", "name": "Deprecated technique",
            "external_references": _ext("T9998"), "x_mitre_deprecated": True,
        },
        {
            "type": "intrusion-set", "id": "intrusion-set--apt", "name": "APT Test",
            "aliases": ["APT Test", "Testers"], "external_references": _ext("G0001"),
        },
        {"type": "campaign", "id": "campaign--c", "name": "Op Test", "external_references": _ext("C0001")},
        {"type": "tool", "id": "tool--rubeus", "name": "Rubeus", "external_references": _ext("S0001")},
        {"type": "course-of-action", "id": "course-of-action--pw", "name": "Password Policies",
         "external_references": _ext("M1027")},
        _rel("subtechnique-of", "attack-pattern--kerb", "attack-pattern--steal"),
        _rel("uses", "intrusion-set--apt", "attack-pattern--kerb", description="Procedure text, not kept."),
        _rel("uses", "intrusion-set--apt", "tool--rubeus"),
        _rel("uses", "campaign--c", "attack-pattern--kerb"),
        _rel("attributed-to", "campaign--c", "intrusion-set--apt"),
        _rel("mitigates", "course-of-action--pw", "attack-pattern--kerb", description="Use long passwords."),
        _rel("uses", "intrusion-set--apt", "attack-pattern--old"),  # target revoked
        _rel("uses", "campaign--c", "tool--rubeus", revoked=True),  # relationship revoked
        _rel("revoked-by", "attack-pattern--old", "attack-pattern--kerb"),  # unmapped type
    ],
}


def _ids(parsed, label: str) -> set[str]:
    return {node["id"] for node in parsed.nodes[label]}


def test_nodes_are_mapped_to_labels():
    parsed = parse_bundle(BUNDLE)
    assert _ids(parsed, "Tactic") == {"TA0006", "TA0007"}
    assert _ids(parsed, "Technique") == {"T1558", "T1558.003"}
    assert _ids(parsed, "Group") == {"G0001"}
    assert _ids(parsed, "Campaign") == {"C0001"}
    assert _ids(parsed, "Software") == {"S0001"}
    assert _ids(parsed, "Mitigation") == {"M1027"}


def test_revoked_and_deprecated_objects_are_skipped():
    parsed = parse_bundle(BUNDLE)
    assert "T9999" not in _ids(parsed, "Technique")
    assert "T9998" not in _ids(parsed, "Technique")


def test_node_properties():
    parsed = parse_bundle(BUNDLE)
    techniques = {t["id"]: t for t in parsed.nodes["Technique"]}
    assert techniques["T1558.003"]["is_subtechnique"] is True
    assert techniques["T1558"]["is_subtechnique"] is False
    assert techniques["T1558"]["platforms"] == ["Windows"]
    assert parsed.nodes["Group"][0]["aliases"] == ["APT Test", "Testers"]
    assert parsed.nodes["Software"][0]["type"] == "tool"


def test_tactic_order_follows_matrix():
    parsed = parse_bundle(BUNDLE)
    order = {t["id"]: t["order"] for t in parsed.nodes["Tactic"]}
    assert order == {"TA0007": 0, "TA0006": 1}


def test_relationships():
    parsed = parse_bundle(BUNDLE)
    assert set(parsed.relationships) == {
        Relationship("IN_TACTIC", "Technique", "T1558", "Tactic", "TA0006"),
        Relationship("IN_TACTIC", "Technique", "T1558.003", "Tactic", "TA0006"),
        Relationship("SUBTECHNIQUE_OF", "Technique", "T1558.003", "Technique", "T1558"),
        Relationship("USES", "Group", "G0001", "Technique", "T1558.003"),
        Relationship("USES", "Group", "G0001", "Software", "S0001"),
        Relationship("USES", "Campaign", "C0001", "Technique", "T1558.003"),
        Relationship("ATTRIBUTED_TO", "Campaign", "C0001", "Group", "G0001"),
        # Only the mitigation keeps its own text: how it applies to this technique
        Relationship("MITIGATES", "Mitigation", "M1027", "Technique", "T1558.003", "Use long passwords."),
    }


def test_bundle_version_comes_from_the_collection_object():
    bundle = {"objects": [{"type": "x-mitre-collection", "x_mitre_version": "20.0"}, *BUNDLE["objects"]]}
    assert bundle_version(bundle) == "20.0"
    assert bundle_version(BUNDLE) is None


def test_fetch_bundle_rejects_another_release(tmp_path):
    path = tmp_path / "bundle.json"
    path.write_text(json.dumps({"objects": [{"type": "x-mitre-collection", "x_mitre_version": "19.1"}]}))
    assert fetch_bundle(path, "unused-url")["objects"]  # no expectation: accepted
    with pytest.raises(ValueError, match="19.1"):
        fetch_bundle(path, "unused-url", expected_version="20.0")


def test_objects_with_missing_fields_are_imported_safely():
    # Real bundles are not uniform: an object may lack its ATT&CK ID, platforms or tactics,
    # name another kill chain, or a relationship may point to something that was skipped
    bundle = {
        "type": "bundle",
        "objects": [
            {"type": "x-mitre-tactic", "id": "x-mitre-tactic--x", "name": "Execution",
             "x_mitre_shortname": "execution", "external_references": _ext("TA0002")},
            {"type": "attack-pattern", "id": "attack-pattern--bare", "name": "Bare",
             "external_references": _ext("T1000")},
            {"type": "attack-pattern", "id": "attack-pattern--noid", "name": "No ATT&CK ID",
             "external_references": [{"source_name": "capec", "external_id": "CAPEC-1"}]},
            {"type": "attack-pattern", "id": "attack-pattern--other", "name": "Other chain",
             "external_references": _ext("T1001"),
             "kill_chain_phases": [{"kill_chain_name": "lockheed", "phase_name": "execution"}]},
            {"type": "intrusion-set", "id": "intrusion-set--g", "name": "G", "external_references": _ext("G0001")},
            _rel("uses", "intrusion-set--g", "attack-pattern--bare"),
            _rel("uses", "intrusion-set--g", "attack-pattern--noid"),
        ],
    }
    parsed = parse_bundle(bundle)
    techniques = {t["id"]: t for t in parsed.nodes["Technique"]}
    assert set(techniques) == {"T1000", "T1001"}  # without an ATT&CK ID: skipped
    assert techniques["T1000"]["platforms"] == [] and techniques["T1000"]["is_subtechnique"] is False
    # No tactic from another kill chain, and no relationship to the skipped object
    assert not any(r.type == "IN_TACTIC" for r in parsed.relationships)
    assert [(r.type, r.target_id) for r in parsed.relationships] == [("USES", "T1000")]


def test_usage_sources_take_the_first_cited_report_with_a_url():
    report = {"source_name": "Vendor Report", "url": "https://example.org/r"}
    bundle = {
        "objects": [
            *BUNDLE["objects"],
            _rel("uses", "tool--rubeus", "attack-pattern--kerb", external_references=[{"source_name": "No URL"}, report]),
            {**_rel("uses", "campaign--c", "attack-pattern--steal"), "external_references": [report], "revoked": True},
        ]
    }
    assert usage_sources(bundle) == {("S0001", "T1558.003"): Source("Vendor Report", "https://example.org/r")}


def test_attack_pages():
    assert attack_page("G0016") == "https://attack.mitre.org/groups/G0016/"
    assert attack_page("C0032") == "https://attack.mitre.org/campaigns/C0032/"
    assert attack_page("S0154") == "https://attack.mitre.org/software/S0154/"
    assert attack_page("flow-1") == ""
