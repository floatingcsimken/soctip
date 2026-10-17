"""Natural-language explanation of an analysis (F7, GraphRAG).

Retrieval is the deterministic ranking itself (ADR 0002): it selects the relevant
subgraph – observed techniques, likely next and missed steps with their evidence,
the most effective mitigations and similar known attackers. Only this context is
given to the LLM, which writes a short Hungarian summary and action list.

Grounding: the JSON schema only lets the model refer to technique and mitigation
IDs that are in the context, and the answer is validated against it again.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.analysis.patterns import TechniqueInfo
from app.llm import ChatClient

NEXT_STEPS = 5
MISSED_STEPS = 3
MITIGATIONS = 3
SIMILAR = 3
MITIGATION_DESCRIPTION_CHARS = 220

SYSTEM_PROMPT = (
    "You are a senior SOC analyst briefing a colleague about an ongoing incident. Use ONLY the "
    "facts in the context; do not add techniques, tools or numbers that are not there. The "
    "probabilities come from a statistical model: present them as estimates. Write in Hungarian, "
    "clearly and concisely. Refer to techniques and mitigations by the IDs given in the context."
)


@dataclass(frozen=True)
class ExplainedStep:
    technique_id: str
    name: str
    why: str


@dataclass(frozen=True)
class RecommendedAction:
    mitigation_id: str
    name: str
    action: str


@dataclass(frozen=True)
class Explanation:
    summary: str
    next_steps: list[ExplainedStep] = field(default_factory=list)
    actions: list[RecommendedAction] = field(default_factory=list)
    caveats: str = ""
    context: str = ""  # exactly what the model was given
    dropped_items: int = 0  # answer items referring to IDs outside the context


@dataclass(frozen=True)
class ExplanationContext:
    text: str
    technique_names: dict[str, str]  # next steps the model may explain
    mitigation_names: dict[str, str]


def build_context(
    observed: Mapping[str, float],
    result: Any,  # app.service.AnalysisResult (not imported: avoids a cycle)
    techniques: Mapping[str, TechniqueInfo],
    tactic_names: Mapping[int, str],
    pattern_names: Mapping[str, str],
) -> ExplanationContext:
    def tactics(technique: str) -> str:
        info = techniques.get(technique)
        return ", ".join(tactic_names.get(o, str(o)) for o in (info.tactic_orders if info else ()))

    lines = ["Observed techniques (confidence of the observation):"]
    for technique, confidence in observed.items():
        name = techniques[technique].name if technique in techniques else technique
        lines.append(f"- {technique} {name} [{tactics(technique)}], confidence {confidence:.0%}")

    next_steps = result.next_steps[:NEXT_STEPS]
    lines.append("\nLikely next steps (probability; times more likely than average; supported by):")
    for c in next_steps:
        support = ", ".join(pattern_names.get(p, p) for p in c.supporting_patterns[:3]) or "-"
        lines.append(
            f"- {c.technique_id} {c.name} [{tactics(c.technique_id)}]: {c.probability:.0%}; "
            f"{c.lift:.1f}x; {support}"
        )

    lines.append("\nProbably already happened but not observed:")
    for c in result.missed_steps[:MISSED_STEPS]:
        lines.append(f"- {c.technique_id} {c.name} [{tactics(c.technique_id)}]: {c.probability:.0%}")

    mitigations = result.mitigations[:MITIGATIONS]
    lines.append("\nMost effective mitigations (expected number of likely next steps blocked; blocks):")
    for s in mitigations:
        description = s.mitigation.description[:MITIGATION_DESCRIPTION_CHARS].strip()
        # covered_techniques is ordered by probability; the first few are the relevant ones
        lines.append(
            f"- {s.mitigation.id} {s.mitigation.name}: {s.coverage:.1f}; blocks e.g. "
            f"{', '.join(s.covered_techniques[:6])}. {description}"
        )

    lines.append("\nMost similar known attackers (similarity):")
    for m in result.similar_patterns[:SIMILAR]:
        lines.append(f"- {m.pattern.name} ({m.pattern.kind}): {m.similarity:.0%}")

    return ExplanationContext(
        text="\n".join(lines),
        technique_names={c.technique_id: c.name for c in next_steps},
        mitigation_names={s.mitigation.id: s.mitigation.name for s in mitigations},
    )


def _schema(context: ExplanationContext) -> dict[str, Any]:
    def id_field(ids: list[str]) -> dict[str, Any]:
        return {"type": "string", "enum": ids} if ids else {"type": "string"}

    return {
        "type": "object",
        "properties": {
            "summary": {"type": "string"},
            "next_steps": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "technique_id": id_field(sorted(context.technique_names)),
                        "why": {"type": "string"},
                    },
                    "required": ["technique_id", "why"],
                },
            },
            "actions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "mitigation_id": id_field(sorted(context.mitigation_names)),
                        "action": {"type": "string"},
                    },
                    "required": ["mitigation_id", "action"],
                },
            },
            "caveats": {"type": "string"},
        },
        "required": ["summary", "next_steps", "actions", "caveats"],
    }


class Explainer:
    def __init__(self, chat: ChatClient) -> None:
        self.chat = chat

    def explain(self, context: ExplanationContext) -> Explanation:
        prompt = (
            f"Context:\n{context.text}\n\n"
            "Write: (1) summary: 2-3 sentences on what is happening and how serious it looks; "
            "(2) next_steps: for each likely next step worth watching, one sentence on why; "
            "(3) actions: for each mitigation, one concrete action for the defenders; "
            "(4) caveats: one sentence on what is uncertain."
        )
        answer = self.chat.complete_json(SYSTEM_PROMPT, prompt, _schema(context))

        dropped = 0
        steps, seen_steps = [], set()
        for item in answer.get("next_steps", []):
            technique = str(item.get("technique_id", "")).strip().upper()
            if technique not in context.technique_names or technique in seen_steps:
                dropped += 1
                continue
            seen_steps.add(technique)
            steps.append(ExplainedStep(technique, context.technique_names[technique], str(item.get("why", ""))))

        actions, seen_actions = [], set()
        for item in answer.get("actions", []):
            mitigation = str(item.get("mitigation_id", "")).strip().upper()
            if mitigation not in context.mitigation_names or mitigation in seen_actions:
                dropped += 1
                continue
            seen_actions.add(mitigation)
            actions.append(
                RecommendedAction(mitigation, context.mitigation_names[mitigation], str(item.get("action", "")))
            )

        return Explanation(
            summary=str(answer.get("summary", "")).strip(),
            next_steps=steps,
            actions=actions,
            caveats=str(answer.get("caveats", "")).strip(),
            context=context.text,
            dropped_items=dropped,
        )
