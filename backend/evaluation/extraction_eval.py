"""Evaluation of technique extraction on analyst-written step descriptions.

Every Attack Flow action has a free-text description and the technique the analyst
assigned, which gives a labelled dataset for free.

    retrieval:  is the true technique among the search candidates? (no LLM, all cases)
    candidates: the same with the LLM's behaviour decomposition first (random sample)
    full:       the whole pipeline incl. the selection step (random sample; slow with the
                local model)

Since ADR 0006 the language of each text decides whether the model translates it; the
full stage reports which path every case took (column "translated").

Each description has exactly one label, although it may describe more behaviour, so
precision is a lower bound.

With --direct (full stage only, experiment F12) the model is asked for the IDs directly,
without decomposition and search (evaluation.direct_extraction).

Usage: python -m evaluation.extraction_eval --stage retrieval|candidates|full [--cases en|hu|hu-vague]
"""

from __future__ import annotations

import argparse
import json
import random
import re
import statistics
import time
from dataclasses import dataclass
from pathlib import Path

from app.analysis.patterns import load_pattern_store
from app.config import settings
from app.db import get_driver
from app.ingest.attack_flow_import import action_technique, bundle_resolver, properties_of, slug
from app.ingest.attack_import import load_attack_bundle
from app.llm import chat_client, unload_other_models
from app.service import build_extractor
from evaluation.direct_extraction import DirectExtractor, retired_technique_ids
from evaluation.flow_leakage import leaked_patterns
from evaluation.results_io import RESULTS_DIR, write_csv
HUNGARIAN_CASES = Path(__file__).parent / "data" / "extraction_hu.json"
MIN_DESCRIPTION_CHARS = 30
TECHNIQUE_ID = re.compile(r"\bT\d{4}(?:\.\d{3})?\b", re.IGNORECASE)


@dataclass(frozen=True)
class LabelledText:
    flow: str
    text: str
    technique_id: str


def load_cases(corpus_dir: Path, resolve) -> list[LabelledText]:
    """Action descriptions with their technique; technique IDs are removed from the text."""
    cases: dict[tuple[str, str], LabelledText] = {}
    for path in sorted(corpus_dir.glob("*.afb")):
        for obj in json.loads(path.read_text(encoding="utf-8"))["objects"]:
            if obj["id"] != "action":
                continue
            technique = resolve(action_technique(obj))
            text = TECHNIQUE_ID.sub("", properties_of(obj).get("description") or "")
            text = re.sub(r"\s+", " ", text).strip()
            if technique and len(text) >= MIN_DESCRIPTION_CHARS:
                cases.setdefault((text, technique), LabelledText(slug(path.stem), text, technique))
    return list(cases.values())


def load_hungarian_cases(
    path: Path, vague: bool, all_in_sample: bool = False
) -> tuple[list[LabelledText], list[LabelledText]]:
    """(all cases, LLM sample). Faithful: 60 cases, the sample is the English 30-case sample
    (paired comparison) or all 60; vague: the cases with an imprecise version, all in the sample."""
    entries = json.loads(path.read_text(encoding="utf-8"))["cases"]
    field = "text_hu_vague" if vague else "text_hu"
    cases = [LabelledText(e["flow"], e[field], e["technique_id"]) for e in entries if field in e]
    if vague or all_in_sample:
        return cases, cases
    sample = [c for c, e in zip(cases, entries, strict=True) if e["set"] == "sample"]
    return cases, sample


def family(technique: str) -> str:
    return technique.split(".")[0]


def rank_of(truth: str, ranked: list[str]) -> int | None:
    return ranked.index(truth) + 1 if truth in ranked else None


def retrieval_metrics(cases: list[LabelledText], search) -> dict[str, float]:
    """search(case) -> ranked (technique, score) candidates for the case's text."""
    hit1, hit5, hit15, family15 = [], [], [], []
    for case in cases:
        ranked = [t for t, _ in search(case)][:15]
        rank = rank_of(case.technique_id, ranked)
        hit1.append(rank == 1)
        hit5.append(rank is not None and rank <= 5)
        hit15.append(rank is not None)
        family15.append(family(case.technique_id) in {family(t) for t in ranked})
    return {
        "cases": len(cases),
        "hit@1": statistics.fmean(hit1),
        "hit@5": statistics.fmean(hit5),
        "recall@15": statistics.fmean(hit15),
        "family_recall@15": statistics.fmean(family15),
    }


def full_metrics(
    cases: list[LabelledText], extract, case_lines: list[str] | None = None
) -> dict[str, float]:
    """extract(case) -> ExtractionResult for the case's text.

    One line per case is printed and appended to case_lines, in the format
    evaluation.compare_runs reads for paired tests.
    """
    exact, family_hit, offered, selected_counts, precision, llm, seconds = [], [], [], [], [], [], []
    languages: list[str | None] = []  # the path each case took (ADR 0006): hu = translated
    for number, case in enumerate(cases, start=1):
        started = time.perf_counter()
        result = extract(case)
        seconds.append(time.perf_counter() - started)
        selected = [t.technique_id for t in result.techniques]
        shown = selected + [s.technique_id for s in result.suggestions]
        exact.append(case.technique_id in selected)
        family_hit.append(family(case.technique_id) in {family(t) for t in selected})
        offered.append(case.technique_id in shown)  # visible to the analyst, one click away
        selected_counts.append(len(selected))
        precision.append(selected.count(case.technique_id) / len(selected) if selected else 0.0)
        llm.append(result.llm_used)
        languages.append(result.language)
        line = (f"  [{number}/{len(cases)}] {seconds[-1]:5.0f}s  {'HIT ' if exact[-1] else '    '}"
                f"{case.technique_id:10} -> {', '.join(selected) or '-'}")
        print(line)
        if case_lines is not None:
            case_lines.append(line)
    # Not in the case lines: evaluation.compare_runs reads them up to the line end
    for language in sorted({lang for lang in languages if lang}):
        numbers = [str(n) for n, lang in enumerate(languages, start=1) if lang == language]
        path = "translated" if language == "hu" else "not translated"
        print(f"  language {language} ({path}): cases {', '.join(numbers)}")
    return {
        "cases": len(cases),
        "exact_hit": statistics.fmean(exact),
        "family_hit": statistics.fmean(family_hit),
        "offered_hit": statistics.fmean(offered),
        "mean_selected": statistics.fmean(selected_counts),
        "precision_lower_bound": statistics.fmean(precision),
        "llm_used": statistics.fmean(llm),
        # Share of the cases on the translating (Hungarian) path, ADR 0006
        "translated": statistics.fmean(lang == "hu" for lang in languages),
        # Median: one stalled request (e.g. the machine went to sleep) ruins the mean
        "median_seconds": statistics.median(seconds),
        "mean_seconds": statistics.fmean(seconds),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("retrieval", "candidates", "full"), default="retrieval")
    parser.add_argument("--sample", type=int, default=30, help="full stage: number of cases")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--tag", default="")
    parser.add_argument(
        "--procedures",
        type=int,
        default=settings.procedure_examples_per_technique,
        help="ATT&CK procedure examples per technique in the index",
    )
    parser.add_argument("--embedding-model", default=settings.embedding_model)
    parser.add_argument("--chat-model", default=settings.chat_model)
    parser.add_argument(
        "--chat-provider",
        choices=("ollama", "anthropic", "openrouter"),
        default="ollama",
        help="where the chat model runs (requirement B3); the search stays local",
    )
    parser.add_argument(
        "--no-decompose", action="store_true", help="skip the translate/split LLM step"
    )
    parser.add_argument(
        "--hu-all", action="store_true", help="hu: all 60 cases in the LLM sample instead of 30"
    )
    parser.add_argument(
        "--direct",
        action="store_true",
        help="full stage, F12: ask the model for the IDs directly, without decomposition and search",
    )
    parser.add_argument(
        "--cases",
        choices=("en", "hu", "hu-vague"),
        default="en",
        help="en: Attack Flow descriptions; hu / hu-vague: the Hungarian set (data/extraction_hu.json)",
    )
    args = parser.parse_args()
    if args.direct and args.stage != "full":
        parser.error("--direct needs --stage full")

    bundle = load_attack_bundle()
    if args.cases == "en":
        cases = load_cases(settings.attack_flow_dir, bundle_resolver(bundle))
        sample = random.Random(args.seed).sample(cases, min(args.sample, len(cases)))
    else:
        cases, sample = load_hungarian_cases(
            HUNGARIAN_CASES, vague=args.cases == "hu-vague", all_in_sample=args.hu_all
        )
    print(f"{len(cases)} cases, {len(sample)} in the LLM sample; embedding={args.embedding_model}, "
          f"chat={args.chat_provider}:{args.chat_model}, procedures={args.procedures}, "
          f"decompose={not args.no_decompose}, direct={args.direct}")

    local = {args.embedding_model} | ({args.chat_model} if args.chat_provider == "ollama" else set())
    freed = unload_other_models(local)
    if freed:
        print("unloaded from memory:", ", ".join(freed))

    if args.direct:
        run_direct(args, sample, bundle)
        return

    with get_driver() as driver:
        extractor = build_extractor(
            driver,
            load_pattern_store(driver),
            args.procedures,
            args.embedding_model,
            args.chat_model,
            decompose=not args.no_decompose,
            chat_provider=args.chat_provider,
        )
    if extractor is None:
        raise SystemExit("Ollama is not reachable")

    # Procedure examples written about the tested incident's own actor would leak the answer
    def excluded(case: LabelledText) -> tuple[str, ...]:
        return leaked_patterns(case.flow)

    def raw_search(case: LabelledText):
        return extractor.index.search(case.text, 15, excluded(case))

    metrics: dict[str, float] = {}
    if args.stage == "retrieval":
        metrics = retrieval_metrics(cases, raw_search)
    elif args.stage == "candidates":
        # Same sample as "full"; the raw-text search on it is the paired baseline
        metrics = {
            **{f"raw_{k}": v for k, v in retrieval_metrics(sample, raw_search).items()},
            **retrieval_metrics(sample, lambda case: extractor.candidates(case.text, excluded(case))[1]),
        }
    case_lines: list[str] = []
    if args.stage == "full":
        metrics = full_metrics(
            sample, lambda case: extractor.extract(case.text, excluded(case)), case_lines
        )
    finish(args, metrics, case_lines, extractor.chat)


def run_direct(args: argparse.Namespace, sample: list[LabelledText], bundle) -> None:
    """F12: the same cases and metrics, the IDs asked for directly (evaluation.direct_extraction)."""
    with get_driver() as driver:
        store = load_pattern_store(driver)
    chat = chat_client(args.chat_provider, args.chat_model)
    direct = DirectExtractor(
        chat,
        {t: info.name for t, info in store.techniques.items()},
        retired_technique_ids(bundle),
        settings.extraction_max_chars,
    )
    case_lines: list[str] = []
    metrics = full_metrics(sample, lambda case: direct.extract(case.text), case_lines)
    counts = direct.counts
    metrics |= {
        "named_ids": counts.named,
        "retired_ids": counts.retired,
        "nonexistent_ids": counts.nonexistent,
        "invalid_share": (counts.retired + counts.nonexistent) / counts.named if counts.named else 0.0,
        "cut_beyond_max": counts.cut,
        "failed_answers": counts.failed,
    }
    finish(args, metrics, case_lines, chat)


def finish(args: argparse.Namespace, metrics: dict[str, float], case_lines: list[str], chat) -> None:
    usage = getattr(chat, "usage", None)  # billed tokens of a cloud model
    if usage is not None:
        metrics |= {
            "requests": usage.requests,
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "reasoning_tokens": usage.reasoning_tokens,
        }
    summary = ", ".join(f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" for k, v in metrics.items())
    print(summary)
    suffix = f"_{args.tag}" if args.tag else ""
    if case_lines:
        # Per-case results for paired comparisons: python -m evaluation.compare_runs A B
        log = RESULTS_DIR / "logs" / f"extraction_{args.stage}{suffix}.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("\n".join([*case_lines, summary]) + "\n", encoding="utf-8", newline="\n")
        print(f"Per-case results written to {log}")
    output = RESULTS_DIR / f"extraction_{args.stage}{suffix}.csv"
    write_csv(output, [metrics])
    print(f"Results written to {output}")


if __name__ == "__main__":
    main()
