"""ATT&CK patterns that describe the same incident (or its attributed actor) as an
Attack Flow. They are removed from the pattern store while that flow is tested,
otherwise the model would already "know" the answer.

Built by hand from public attribution, because automatic matching is unreliable
here: technique overlap flags unrelated large profiles (APT41 contains 100% of the
SWIFT Heist techniques) and name matching misses MuddyWater / "Muddy Water".
Flows without a clear ATT&CK counterpart are listed in UNMATCHED with the reason.
"""

LEAKS: dict[str, tuple[tuple[str, ...], str]] = {
    "cobalt-kitty-campaign": (("G0050",), "Operation Cobalt Kitty was run by APT32 (OceanLotus)"),
    "conti-cisa-alert": (("G0102",), "Conti ransomware is operated by Wizard Spider"),
    "conti-pwc": (("G0102",), "Conti ransomware is operated by Wizard Spider"),
    "conti-ransomware": (("G0102",), "Conti ransomware is operated by Wizard Spider"),
    "fin13-case-1": (("G1016",), "FIN13 intrusion"),
    "fin13-case-2": (("G1016",), "FIN13 intrusion"),
    "ivanti-vulnerabilities": (("C0029",), "Ivanti Connect Secure exploitation = Cutting Edge"),
    "mitre-nerve": (("C0029",), "MITRE NERVE was breached via the Cutting Edge Ivanti zero-days"),
    "maastricht-university-ransomware": (("G0092",), "Attributed to TA505 (Clop ransomware)"),
    "muddy-water": (("G0069",), "MuddyWater"),
    "notpetya": (("G0034",), "NotPetya is attributed to Sandworm Team"),
    "oceanlotus": (("G0050",), "OceanLotus is an alias of APT32"),
    "revil": (("G0115",), "REvil is operated by GOLD SOUTHFIELD"),
    "solarwinds": (("C0024", "G0016"), "SolarWinds Compromise, attributed to APT29"),
    "sony-malware": (("G0032",), "Sony Pictures attack by Lazarus Group (Guardians of Peace)"),
    "swift-heist": (("G0082", "G0032"), "Bangladesh Bank SWIFT heist by APT38 / Lazarus Group"),
    "toolshell-vulnerability-in-sharepoint": (("C0058",), "SharePoint ToolShell Exploitation"),
    "turla-carbon-emulation-plan": (("G0010",), "Turla emulation plan"),
    "turla-snake-emulation-plan": (("G0010",), "Turla emulation plan"),
    "uber-breach": (("G1004",), "Uber breach by LAPSUS$"),
    "whispergate": (("G1003",), "WhisperGate is attributed to Ember Bear (DEV-0586)"),
}

UNMATCHED: dict[str, str] = {
    "black-basta-ransomware": "no ATT&CK group or campaign for Black Basta",
    "cisa-iranian-apt": "attributed only to 'Iranian government-sponsored actors'",
    "shamoon": "malware family used by several actors, no single attribution",
}


# Flows describing the same incident or actor. When one of them is tested, none
# of them may be used to train the sequence model.
RELATED_FLOWS: tuple[frozenset[str], ...] = (
    frozenset({"cisa-aa22-138b-vmware-workspace-alt", "cisa-aa22-138b-vmware-workspace-ta1",
               "cisa-aa22-138b-vmware-workspace-ta2"}),
    frozenset({"conti-cisa-alert", "conti-pwc", "conti-ransomware"}),
    frozenset({"fin13-case-1", "fin13-case-2"}),
    frozenset({"turla-carbon-emulation-plan", "turla-snake-emulation-plan"}),
    frozenset({"cobalt-kitty-campaign", "oceanlotus"}),  # both APT32
)


def leaked_patterns(flow_id: str) -> tuple[str, ...]:
    return LEAKS.get(flow_id, ((), ""))[0]


def related_flows(flow_id: str) -> frozenset[str]:
    """The flow itself and every flow describing the same incident or actor."""
    for group in RELATED_FLOWS:
        if flow_id in group:
            return group
    return frozenset({flow_id})


def flows_of_pattern(pattern_id: str) -> frozenset[str]:
    """Flows whose incident is described by the given ATT&CK pattern."""
    return frozenset(flow for flow, (patterns, _) in LEAKS.items() if pattern_id in patterns)
