import json

import yaml

from pregate.cli import EXIT_OK, EXIT_REGRESSION, EXIT_USAGE, main


def _write_config(tmp_path, suite_file, responses_file, **overrides):
    cfg = {
        "suite_path": str(suite_file),
        "responses_path": str(responses_file),
        "baseline_path": str(tmp_path / "baseline.json"),
        "results_dir": str(tmp_path / "results"),
        "provider": "offline",
    }
    cfg.update(overrides)
    p = tmp_path / "pregate.yaml"
    p.write_text(yaml.safe_dump(cfg))
    return p


def test_update_baseline_then_gate_passes(tmp_path, suite_file, responses_file):
    cfg = _write_config(tmp_path, suite_file, responses_file)
    assert main(["-c", str(cfg), "update-baseline"]) == EXIT_OK
    assert main(["-c", str(cfg), "gate"]) == EXIT_OK


def test_gate_fails_on_regression(tmp_path, suite_file, responses_file):
    cfg = _write_config(tmp_path, suite_file, responses_file)
    assert main(["-c", str(cfg), "update-baseline"]) == EXIT_OK
    degraded = json.loads(responses_file.read_text())
    degraded["s1"] = "Completely unrelated invented answer about dragons."
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(degraded))
    cfg2 = _write_config(tmp_path, suite_file, bad)
    assert main(["-c", str(cfg2), "gate"]) == EXIT_REGRESSION


def test_gate_missing_baseline_fails_by_default(tmp_path, suite_file, responses_file):
    cfg = _write_config(tmp_path, suite_file, responses_file)
    assert main(["-c", str(cfg), "gate"]) == EXIT_USAGE


def test_gate_missing_baseline_can_pass_vacuously(tmp_path, suite_file, responses_file):
    cfg = _write_config(
        tmp_path, suite_file, responses_file, fail_on_missing_baseline=False
    )
    assert main(["-c", str(cfg), "gate"]) == EXIT_OK


def test_run_writes_results_json(tmp_path, suite_file, responses_file):
    cfg = _write_config(tmp_path, suite_file, responses_file)
    out = tmp_path / "out.json"
    assert main(["-c", str(cfg), "run", "-o", str(out)]) == EXIT_OK
    data = json.loads(out.read_text())
    assert data["n_cases"] == 2


def test_bad_config_returns_usage_exit(tmp_path):
    p = tmp_path / "cfg.yaml"
    p.write_text(yaml.safe_dump({"provider": "banana"}))
    assert main(["-c", str(p), "gate"]) == EXIT_USAGE
