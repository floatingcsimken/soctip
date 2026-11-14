import json

from evaluation.extraction_eval import load_cases, rank_of, retrieval_metrics


def _action(technique, description):
    return {"id": "action", "instance": technique + description[:5],
            "properties": [["technique_id", technique], ["description", description]]}


def test_load_cases_strips_technique_ids_and_short_texts(tmp_path):
    objects = [
        _action("T1059.001", "The actor ran PowerShell (T1059.001) to download a payload."),
        _action("T1059.001", "The actor ran PowerShell (T1059.001) to download a payload."),  # duplicate
        _action("T1105", "Too short"),
        _action("T9999", "An unknown technique that cannot be resolved by the resolver."),
    ]
    (tmp_path / "Conti PWC.afb").write_text(json.dumps({"objects": objects}), encoding="utf-8")
    cases = load_cases(tmp_path, lambda t: t if t in {"T1059.001", "T1105"} else None)
    assert [(c.flow, c.technique_id, c.text) for c in cases] == [
        ("conti-pwc", "T1059.001", "The actor ran PowerShell () to download a payload.")
    ]


def test_hungarian_set_matches_english_sample():
    from evaluation.extraction_eval import HUNGARIAN_CASES, load_hungarian_cases

    cases, sample = load_hungarian_cases(HUNGARIAN_CASES, vague=False)
    assert len(cases) == 60 and len(sample) == 30
    vague, vague_sample = load_hungarian_cases(HUNGARIAN_CASES, vague=True)
    assert vague == vague_sample and 0 < len(vague) < 60
    assert all(c.text and c.technique_id.startswith("T") for c in cases + vague)


def test_full_metrics_writes_case_lines_readable_by_compare_runs(tmp_path):
    from evaluation.compare_runs import load_run
    from evaluation.extraction_eval import LabelledText, full_metrics
    from app.extraction.extractor import ExtractedTechnique, ExtractionResult

    def extract(case):
        picked = [ExtractedTechnique("T1059.001", "PowerShell", 0.9, "", "llm")] if "power" in case.text else []
        language = "hu" if "rdp" in case.text else "en"
        return ExtractionResult(picked, [], True, language=language)

    cases = [LabelledText("f", "powershell used", "T1059.001"), LabelledText("f", "rdp login", "T1021.001")]
    lines: list[str] = []
    metrics = full_metrics(cases, extract, lines)
    assert metrics["exact_hit"] == 0.5
    assert metrics["translated"] == 0.5  # which path each case took (ADR 0006)
    log = tmp_path / "run.log"
    log.write_text("\n".join(lines), encoding="utf-8")
    assert [c.hit() for c in load_run(str(log))] == [True, False]


def test_rank_of():
    assert rank_of("b", ["a", "b"]) == 2
    assert rank_of("x", ["a"]) is None


def test_retrieval_metrics_counts_exact_and_family_hits():
    from evaluation.extraction_eval import LabelledText

    cases = [LabelledText("f", "text one", "T1059.001"), LabelledText("f", "text two", "T1021.001")]
    results = {"text one": ["T1059.001", "T1105"], "text two": ["T1021.002", "T1105"]}
    metrics = retrieval_metrics(cases, lambda case: [(t, 0.5) for t in results[case.text]])
    assert metrics["hit@1"] == 0.5
    assert metrics["recall@15"] == 0.5
    assert metrics["family_recall@15"] == 1.0  # T1021.002 is in the family of T1021.001
