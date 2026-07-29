import json

import pytest

from pregate.baseline import BaselineError, compare, load_baseline, save_baseline
from pregate.engine import CaseResult, RunResult


def _run(mean_scores, per_case):
    return RunResult(
        suite="s",
        provider="offline",
        n_cases=len(per_case),
        case_results=[
            CaseResult(cid, scores, {}, 1.0) for cid, scores in per_case.items()
        ],
        mean_scores=mean_scores,
    )


def _baseline(mean_scores, per_case):
    return {"mean_scores": mean_scores, "per_case": per_case}


def test_no_regression_within_tolerance():
    result = _run({"similarity": 0.85}, {"c1": {"similarity": 0.85}})
    baseline = _baseline({"similarity": 0.86}, {"c1": {"similarity": 0.86}})
    assert compare(result, baseline, tolerance=0.02, per_case_tolerance=0.10) == []


def test_suite_level_regression_detected():
    result = _run({"similarity": 0.80}, {})
    baseline = _baseline({"similarity": 0.86}, {})
    regs = compare(result, baseline, 0.02, 0.10)
    assert len(regs) == 1
    assert regs[0].scope == "suite"
    assert regs[0].delta == pytest.approx(-0.06)


def test_per_case_regression_detected():
    result = _run({"similarity": 0.86}, {"c1": {"similarity": 0.60}})
    baseline = _baseline({"similarity": 0.86}, {"c1": {"similarity": 0.90}})
    regs = compare(result, baseline, 0.02, 0.10)
    assert [r.scope for r in regs] == ["c1"]


def test_missing_check_is_full_regression():
    result = _run({}, {})
    baseline = _baseline({"schema": 1.0}, {})
    regs = compare(result, baseline, 0.02, 0.10)
    assert regs[0].current == 0.0
    assert regs[0].delta == -1.0


def test_removed_case_is_not_a_regression():
    result = _run({"similarity": 0.86}, {})
    baseline = _baseline({"similarity": 0.86}, {"gone": {"similarity": 0.9}})
    assert compare(result, baseline, 0.02, 0.10) == []


def test_save_and_load_roundtrip(tmp_path):
    result = _run({"similarity": 0.85}, {"c1": {"similarity": 0.85}})
    path = tmp_path / "baseline.json"
    save_baseline(result, str(path))
    loaded = load_baseline(str(path))
    assert loaded["mean_scores"] == {"similarity": 0.85}
    assert loaded["per_case"] == {"c1": {"similarity": 0.85}}


def test_load_missing_baseline_raises():
    with pytest.raises(BaselineError):
        load_baseline("does/not/exist.json")


def test_load_malformed_baseline_raises(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("not json")
    with pytest.raises(BaselineError):
        load_baseline(str(p))
    p.write_text(json.dumps({"no_mean_scores": True}))
    with pytest.raises(BaselineError):
        load_baseline(str(p))
