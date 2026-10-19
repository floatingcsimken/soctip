"""Paired comparison of two technique-extraction runs (exact McNemar test).

A run is read from a per-case log written by extraction_eval (lines like
"[3/30]  60s  HIT T1070  -> T1070.004, T1036"). A log may hold several runs:
    path.log           the only (or first) run
    path.log#2         the second run (runs end with their "cases=..." summary line)
    path.log:name      the run under the header "=== name ==="
Both runs must cover the same cases in the same order (same sample).

Usage: python -m evaluation.compare_runs RUN_A RUN_B
"""

from __future__ import annotations

import argparse
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

CASE = re.compile(r"\[(\d+)/\d+\]\s+\d+s\s+(HIT )?\s*(\S+)\s+->\s+(.*)$")


@dataclass(frozen=True)
class Case:
    truth: str
    selected: tuple[str, ...]  # ordered by the model's confidence

    def hit(self, k: int | None = None) -> bool:
        return self.truth in (self.selected if k is None else self.selected[:k])


def parse_runs(text: str) -> tuple[list[list[Case]], dict[str, int]]:
    """All runs in a log, and for each "=== name ===" header the index of its run.

    A run ends at its "cases=..." summary line or at the next header.
    """
    runs: list[list[Case]] = [[]]
    names: dict[str, int] = {}
    for line in text.splitlines():
        if line.startswith("==="):
            if runs[-1]:
                runs.append([])
            else:  # a header without cases (e.g. another kind of run) owns nothing
                names = {n: i for n, i in names.items() if i != len(runs) - 1}
            names[line.strip("= ").strip()] = len(runs) - 1
        elif match := CASE.search(line):
            selected = match[4].strip()
            parts = () if selected == "-" else tuple(s.strip() for s in selected.split(","))
            runs[-1].append(Case(match[3], parts))
        elif line.startswith("cases=") and runs[-1]:
            runs.append([])
    return runs, names


def load_run(spec: str) -> list[Case]:
    """A run selected by "path.log", "path.log#N" or "path.log:name"."""
    path, name, number = spec, None, 1
    if "#" in spec:
        path, index = spec.rsplit("#", 1)
        number = int(index)
    elif ".log:" in spec:
        path, name = spec.split(".log:", 1)
        path += ".log"
    runs, names = parse_runs(Path(path).read_text(encoding="utf-8", errors="replace"))
    if name is not None:
        if name not in names or not runs[names[name]]:
            raise SystemExit(f"no run named {name!r} in {path}")
        return runs[names[name]]
    with_cases = [run for run in runs if run]
    if not 1 <= number <= len(with_cases):
        raise SystemExit(f"{path} has {len(with_cases)} run(s), asked for #{number}")
    return with_cases[number - 1]


def mcnemar(first: Sequence[bool], second: Sequence[bool]) -> tuple[int, int, float]:
    """(cases only the first got right, only the second, exact two-sided p-value)."""
    only_first = sum(1 for a, b in zip(first, second, strict=True) if a and not b)
    only_second = sum(1 for a, b in zip(first, second, strict=True) if b and not a)
    discordant = only_first + only_second
    if discordant == 0:
        return 0, 0, 1.0
    tail = sum(math.comb(discordant, k) for k in range(min(only_first, only_second) + 1))
    return only_first, only_second, min(1.0, 2 * tail / 2**discordant)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("first")
    parser.add_argument("second")
    args = parser.parse_args()

    a, b = load_run(args.first), load_run(args.second)
    if [c.truth for c in a] != [c.truth for c in b]:
        raise SystemExit("the two runs are not on the same cases")
    print(f"{len(a)} paired cases")
    for label, k in (("any selected technique correct", None), ("first choice correct", 1)):
        hits_a = [c.hit(k) for c in a]
        hits_b = [c.hit(k) for c in b]
        only_a, only_b, p = mcnemar(hits_a, hits_b)
        print(f"{label:31} {sum(hits_a):3} vs {sum(hits_b):3}   only first {only_a}, "
              f"only second {only_b}   p = {p:.4f}")
    for spec, run in ((args.first, a), (args.second, b)):
        print(f"mean selected {sum(len(c.selected) for c in run) / len(run):.2f}  ({spec})")


if __name__ == "__main__":
    main()
