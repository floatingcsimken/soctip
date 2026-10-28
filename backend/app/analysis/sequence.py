"""Next-step model learned from real incident sequences (Attack Flow).

For an observed technique a it estimates how likely b happens *later* in the
same incident:

    P_after(b | a) = (incidents where b comes after a) / (incidents where something comes after a)

This is an inclusion probability like the ranking's P(t), so the two can be
blended. Exact technique pairs are sparse, so three levels are interpolated by
how much evidence each has:

    technique (T1059.001) -> family (T1059) -> tactic (Execution)
    weight of a level = n / (n + kappa),   n = incidents with a later step

and the rest of the mass falls through to the next level. On the family and
tactic levels the probability of the group is shared among its techniques by
their global frequency. Predictions of the observed techniques are averaged,
weighted by confidence. Order of the observations is not required.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field

from app.analysis.flows import Flow
from app.analysis.patterns import TechniqueInfo

KeysOf = Callable[[str], tuple]


@dataclass
class _Level:
    keys_of: KeysOf
    occurrences: Counter = field(default_factory=Counter)  # key -> incidents with a later step
    after: defaultdict = field(default_factory=lambda: defaultdict(Counter))  # key -> later keys
    members: defaultdict = field(default_factory=lambda: defaultdict(list))  # key -> techniques

    def count(self, flows: Iterable[Flow]) -> None:
        for flow in flows:
            first: dict = {}
            last: dict = {}
            for position, technique in enumerate(flow.steps):
                for key in self.keys_of(technique):
                    first.setdefault(key, position)
                    last[key] = position
            for key, position in first.items():
                later = {other for other, end in last.items() if end > position and other != key}
                if later:
                    self.occurrences[key] += 1
                    self.after[key].update(later)


class SequenceModel:
    def __init__(
        self, flows: Iterable[Flow], techniques: Mapping[str, TechniqueInfo], kappa: float = 1.0
    ) -> None:
        self.kappa = kappa
        flows = list(flows)

        def family(t: str) -> tuple:
            info = techniques.get(t)
            return ((info.parent or t),) if info else (t,)

        def tactics(t: str) -> tuple:
            info = techniques.get(t)
            return info.tactic_orders if info else ()

        self._levels = [_Level(lambda t: (t,)), _Level(family), _Level(tactics)]
        for level in self._levels:
            level.count(flows)
            for technique in techniques:
                for key in level.keys_of(technique):
                    level.members[key].append(technique)

    def predict(self, observed: Mapping[str, float], prior: Mapping[str, float]) -> dict[str, float]:
        """P_after(t) for every technique that can follow the observed ones."""
        total: defaultdict[str, float] = defaultdict(float)
        weight_sum = sum(observed.values())
        if weight_sum <= 0:
            return {}
        for technique, confidence in observed.items():
            for target, probability in self._after(technique, prior).items():
                total[target] += confidence * probability
        # A technique in several tactics can collect mass from each; keep it a probability
        return {t: min(1.0, p / weight_sum) for t, p in total.items()}

    def followed(self, before: str, technique: str) -> tuple[int, int]:
        """(incidents where technique came after before, incidents with any step after
        before): the exact-technique evidence, for explanations."""
        level = self._levels[0]
        return level.after.get(before, {}).get(technique, 0), level.occurrences.get(before, 0)

    def _after(self, technique: str, prior: Mapping[str, float]) -> dict[str, float]:
        result: defaultdict[str, float] = defaultdict(float)
        remaining = 1.0
        for depth, level in enumerate(self._levels):
            if remaining <= 0:
                break  # an earlier level was fully confident
            keys = level.keys_of(technique)
            evidence = sum(level.occurrences[k] for k in keys)
            if evidence == 0:
                continue
            weight = evidence / (evidence + self.kappa)
            later: Counter = Counter()
            for key in keys:
                later.update(level.after[key])
            for key, count in later.items():
                share = remaining * weight * count / evidence
                members = level.members[key] if depth else [key]
                mass = sum(prior.get(m, 0.0) for m in members) if depth else 1.0
                for member in members:
                    fraction = (prior.get(member, 0.0) / mass if mass > 0 else 0.0) if depth else 1.0
                    if fraction > 0:
                        result[member] += share * fraction
            remaining *= 1 - weight
        return result
