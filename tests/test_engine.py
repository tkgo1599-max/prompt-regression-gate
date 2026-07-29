import pytest
import yaml

from pregate.engine import SuiteError, load_suite, run_suite
from pregate.providers.offline import OfflineProvider


def test_load_suite_happy_path(suite_file):
    cases = load_suite(str(suite_file))
    assert [c["id"] for c in cases] == ["s1", "e1"]


def test_load_suite_missing_file():
    with pytest.raises(SuiteError):
        load_suite("nope.yaml")


@pytest.mark.parametrize(
    "bad",
    [
        {"cases": []},
        {"notcases": 1},
        {"cases": [{"id": "a", "prompt": "p"}]},  # missing checks
        {"cases": [{"id": "a", "prompt": "p", "checks": []}]},  # empty checks
        {
            "cases": [
                {"id": "a", "prompt": "p", "checks": ["schema"]},
                {"id": "a", "prompt": "p", "checks": ["schema"]},
            ]
        },  # duplicate id
    ],
)
def test_load_suite_rejects_malformed(tmp_path, bad):
    p = tmp_path / "bad.yaml"
    p.write_text(yaml.safe_dump(bad))
    with pytest.raises(SuiteError):
        load_suite(str(p))


def test_run_suite_scores_cases(suite_file, responses_file):
    provider = OfflineProvider(str(responses_file))
    result = run_suite(str(suite_file), provider)
    assert result.n_cases == 2
    assert result.errors == 0
    assert result.mean_scores["similarity"] == 1.0
    assert result.mean_scores["schema"] == 1.0


def test_run_suite_counts_provider_errors(suite_file, tmp_path):
    p = tmp_path / "partial.json"
    p.write_text('{"s1": "A 502 error occurred on Tuesday in the EU region."}')
    provider = OfflineProvider(str(p))
    result = run_suite(str(suite_file), provider)
    assert result.errors == 1
    failed = [c for c in result.case_results if c.error]
    assert failed[0].case_id == "e1"


def test_check_crash_is_isolated_to_its_case(tmp_path):
    """Regression test: a malformed case schema must not kill the whole run."""
    import json

    suite = {
        "cases": [
            {
                "id": "bad",
                "checks": ["schema"],
                "context": "x",
                "prompt": "p",
                "schema": {"type": "not-a-real-type"},
            },
            {
                "id": "good",
                "checks": ["similarity"],
                "context": "x",
                "prompt": "p",
                "reference": "hello",
            },
        ]
    }
    sp = tmp_path / "suite.yaml"
    sp.write_text(yaml.safe_dump(suite))
    rp = tmp_path / "responses.json"
    rp.write_text(json.dumps({"bad": "{}", "good": "hello"}))
    result = run_suite(str(sp), OfflineProvider(str(rp)))
    assert result.errors == 1
    by_id = {c.case_id: c for c in result.case_results}
    assert "SchemaError" in by_id["bad"].error
    assert by_id["good"].error is None
    assert result.mean_scores["similarity"] == 1.0
