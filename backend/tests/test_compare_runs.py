import pytest

from evaluation.compare_runs import load_run, mcnemar

LOG = """\
=== explanation_compare ===
Incident 1: something without cases
=== run_a ===
  [1/3]    50s  HIT T1105      -> T1105, T1059
  [2/3]    50s      T1021.001  -> T1563.002
  [3/3]    50s      T1490      -> -
cases=3, exact_hit=0.333
=== run_b ===
  [1/3]    40s      T1105      -> T1059, T1105
  [2/3]    40s  HIT T1021.001  -> T1021.001
  [3/3]    40s  HIT T1490      -> T1490
cases=3, exact_hit=0.667
"""


def test_mcnemar_exact_p_value():
    # 7 discordant pairs, all in favour of the second run: p = 2 / 2^7
    assert mcnemar([False] * 7 + [True] * 3, [True] * 10) == (0, 7, pytest.approx(0.015625))
    assert mcnemar([True, False], [True, False]) == (0, 0, 1.0)


def test_runs_are_selected_by_name_and_by_number(tmp_path):
    path = tmp_path / "runs.log"
    path.write_text(LOG, encoding="utf-8")
    a, b = load_run(f"{path}:run_a"), load_run(f"{path}:run_b")
    assert [c.hit() for c in a] == [True, False, False]
    assert [c.hit(1) for c in b] == [False, True, True]  # T1105 only second in run_b
    assert a[2].selected == ()
    assert load_run(f"{path}#2") == b
    assert load_run(str(path)) == a
    with pytest.raises(SystemExit):
        load_run(f"{path}:explanation_compare")  # a header without cases owns nothing
