"""Baseline persistence and regression comparison.

Baselines are plain JSON committed to git next to the suite. A pull
request that changes eval behavior therefore shows the score movement
in its diff, and reviewers approve regressions explicitly by approving
a baseline update.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from pregate.engine import RunResult


class BaselineError(ValueError):
    """Raised when the baseline file is missing or malformed."""


@dataclass
class Regression:
    scope: str  # "suite" or a case id
    check: str
    baseline: float
    current: float
    delta: float

    def describe(self) -> str:
        return (
            f"[{self.scope}] {self.check}: baseline {self.baseline:.4f} "
            f"-> current {self.current:.4f} (delta {self.delta:+.4f})"
        )


def save_baseline(result: RunResult, path: str) -> None:
    payload = {
        "suite": result.suite,
        "provider": result.provider,
        "mean_scores": result.mean_scores,
        "per_case": {
            cr.case_id: cr.scores for cr in result.case_results if cr.error is None
        },
    }
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def load_baseline(path: str) -> dict:
    p = Path(path)
    if not p.exists():
        raise BaselineError(f"baseline file not found: {path}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BaselineError(f"baseline file is not valid JSON: {exc}") from exc
    if "mean_scores" not in data:
        raise BaselineError("baseline file is missing 'mean_scores'")
    return data


def compare(
    result: RunResult,
    baseline: dict,
    tolerance: float,
    per_case_tolerance: float,
) -> list[Regression]:
    """Return every score drop that exceeds its tolerance.

    Suite-level means use `tolerance`; individual cases use the looser
    `per_case_tolerance` so a single noisy case does not block a merge
    while a broad drop does.
    """
    regressions: list[Regression] = []

    for check, base_score in baseline["mean_scores"].items():
        if check not in result.mean_scores:
            regressions.append(Regression("suite", check, base_score, 0.0, -base_score))
            continue
        current = result.mean_scores[check]
        delta = current - base_score
        if delta < -tolerance:
            regressions.append(Regression("suite", check, base_score, current, delta))

    per_case_baseline = baseline.get("per_case", {})
    current_by_case = {cr.case_id: cr.scores for cr in result.case_results}
    for case_id, base_scores in per_case_baseline.items():
        current_scores = current_by_case.get(case_id)
        if current_scores is None:
            continue  # case removed from suite; the baseline diff shows it
        for check, base_score in base_scores.items():
            if check not in current_scores:
                continue
            delta = current_scores[check] - base_score
            if delta < -per_case_tolerance:
                regressions.append(
                    Regression(case_id, check, base_score, current_scores[check], delta)
                )

    return regressions
