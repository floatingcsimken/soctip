from app.ingest.attack_flow_import import (
    _slug,
    make_resolver,
    parse_flow,
    revoked_technique_map,
)


class FlowBuilder:
    """Builds a minimal Attack Flow Builder (.afb) document."""

    def __init__(self) -> None:
        self.objects: list[dict] = [
            {"id": "flow", "instance": "flow", "properties": [["name", "Test flow"], ["description", "desc"]]}
        ]
        self.layout: dict[str, list[int]] = {}
        self._anchors: dict[str, dict] = {}
        self._count = 0

    def _node(self, kind: str, y: int, properties: list) -> str:
        self._count += 1
        instance, anchor = f"{kind}-{self._count}", f"anchor-{self._count}"
        self.objects.append({"id": kind, "instance": instance, "properties": properties, "anchors": {"0": anchor}})
        self._anchors[instance] = {"id": "vertical_anchor", "instance": anchor, "latches": []}
        self.objects.append(self._anchors[instance])
        self.layout[instance] = [0, y]
        return instance

    def action(self, technique: str | None, y: int) -> str:
        return self._node("action", y, [["technique_id", technique]])

    def ttp_action(self, technique: str, y: int) -> str:
        """Newer file format: the technique is inside a "ttp" property."""
        return self._node("action", y, [["ttp", [["tactic", "TA0002"], ["technique", technique]]]])

    def operator(self, y: int) -> str:
        return self._node("AND_operator", y, [["operator", "AND"]])

    def link(self, source: str, target: str) -> None:
        self._count += 1
        source_latch, target_latch = f"latch-s{self._count}", f"latch-t{self._count}"
        self._anchors[source]["latches"].append(source_latch)
        self._anchors[target]["latches"].append(target_latch)
        self.objects += [
            {"id": "generic_latch", "instance": source_latch},
            {"id": "generic_latch", "instance": target_latch},
            {"id": "dynamic_line", "instance": f"line-{self._count}", "source": source_latch, "target": target_latch},
        ]

    def build(self) -> dict:
        return {"schema": "test", "objects": self.objects, "layout": self.layout}


ACTIVE = {"T1566.001", "T1204.002", "T1059.001", "T1105", "T1486"}
RESOLVE = make_resolver(ACTIVE, {"T1086": "T1059.001"})


def test_steps_follow_the_flow_and_transitions_pass_through_operators():
    flow = FlowBuilder()
    phishing = flow.action("T1566.001", y=0)
    user_exec = flow.action("T1204.002", y=10)
    operator = flow.operator(y=20)
    powershell = flow.action("T1059.001", y=30)
    flow.link(phishing, user_exec)
    flow.link(user_exec, operator)
    flow.link(operator, powershell)

    parsed = parse_flow(flow.build(), "test", RESOLVE)
    assert parsed.name == "Test flow"
    assert parsed.steps == ("T1566.001", "T1204.002", "T1059.001")
    assert parsed.transitions == {("T1566.001", "T1204.002"), ("T1204.002", "T1059.001")}


def test_newer_ttp_format_is_supported():
    flow = FlowBuilder()
    first = flow.ttp_action("T1105", y=0)
    second = flow.action("T1486", y=10)
    flow.link(first, second)
    assert parse_flow(flow.build(), "test", RESOLVE).steps == ("T1105", "T1486")


def test_order_follows_edges_not_layout():
    flow = FlowBuilder()
    later = flow.action("T1105", y=0)  # drawn higher, but happens second
    first = flow.action("T1059.001", y=50)
    flow.link(first, later)
    assert parse_flow(flow.build(), "test", RESOLVE).steps == ("T1059.001", "T1105")


def test_unmapped_action_is_passed_through():
    flow = FlowBuilder()
    start = flow.action("T1105", y=0)
    unknown = flow.action("T9999", y=10)
    end = flow.action("T1486", y=20)
    flow.link(start, unknown)
    flow.link(unknown, end)

    parsed = parse_flow(flow.build(), "test", RESOLVE)
    assert parsed.steps == ("T1105", "T1486")
    assert parsed.transitions == {("T1105", "T1486")}


def test_revoked_ids_are_resolved_and_self_loops_dropped():
    flow = FlowBuilder()
    old = flow.action("t1086 ", y=0)  # revoked PowerShell ID, odd formatting
    same = flow.action("T1059.001", y=10)
    flow.link(old, same)

    parsed = parse_flow(flow.build(), "test", RESOLVE)
    assert parsed.steps == ("T1059.001", "T1059.001")
    assert parsed.transitions == frozenset()


def test_cycle_does_not_break_ordering():
    flow = FlowBuilder()
    a = flow.action("T1105", y=0)
    b = flow.action("T1486", y=10)
    flow.link(a, b)
    flow.link(b, a)
    assert sorted(parse_flow(flow.build(), "test", RESOLVE).steps) == ["T1105", "T1486"]


def test_revoked_technique_map_follows_chains():
    def technique(stix_id, attack_id):
        return {
            "type": "attack-pattern",
            "id": stix_id,
            "external_references": [{"source_name": "mitre-attack", "external_id": attack_id}],
        }

    def revoked_by(source, target):
        return {"type": "relationship", "relationship_type": "revoked-by", "source_ref": source, "target_ref": target}

    bundle = {
        "objects": [
            technique("ap--a", "T1000"),
            technique("ap--b", "T2000"),
            technique("ap--c", "T3000"),
            revoked_by("ap--a", "ap--b"),
            revoked_by("ap--b", "ap--c"),
        ]
    }
    assert revoked_technique_map(bundle) == {"T1000": "T3000", "T2000": "T3000"}


def test_slug():
    assert _slug("CISA AA22-138B VMWare Workspace (Alt)") == "cisa-aa22-138b-vmware-workspace-alt"
