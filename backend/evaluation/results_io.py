"""Writing evaluation results (shared by the evaluation scripts)."""

from __future__ import annotations

import csv
from collections.abc import Mapping, Sequence
from pathlib import Path

RESULTS_DIR = Path(__file__).parent / "results"


def write_csv(path: Path, rows: Sequence[Mapping[str, object]]) -> None:
    """One row per mapping; floats rounded to 4 decimals. Columns: union of all keys,
    in first-seen order."""
    fields = list(dict.fromkeys(key for row in rows for key in row))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")  # as in the repo
        writer.writeheader()
        writer.writerows(
            {key: round(value, 4) if isinstance(value, float) else value for key, value in row.items()}
            for row in rows
        )
