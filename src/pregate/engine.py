"""Suite runner: loads eval cases, gets model output, applies checks."""

from __future__ import annotations

import statistics
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml

from pregate.checks import build_check
from pregate.logutil import get_logger
from pregate.providers import ModelProvider, ProviderError

log = get_logger("pregate.engine")


class SuiteError(ValueError):
    """Raised when the suite file is malformed."""


@dataclass
class CaseResult:
    case_id: str
    scores: dict[str, float]
    details: dict[str, str]
    latency_ms: float
    error: str | None = None


@dataclass
class RunResult:
    suite: str
    provider: str
    n_cases: int
    case_results: list[CaseResult]
    mean_scores: dict[str, float] = field(default_factory=dict)
    errors: int = 0

    def to_dict(self) -> dict:
        return {
            "suite": self.suite,
            "provider": self.provider,
            "n_cases": self.n_cases,
            "errors": self.errors,
            "mean_scores": self.mean_scores,
            "case_results": [asdict(c) for c in self.case_results],
        }


def load_suite(path: str) -> list[dict]:
    p = Path(path)
    if not p.exists():
        raise SuiteError(f"suite file not found: {path}")
    data = yaml.safe_load(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "cases" not in data:
        raise SuiteError("suite file must be a mapping with a 'cases' list")
    cases = data["cases"]
    if not isinstance(cases, list) or not cases:
        raise SuiteError("'cases' must be a non-empty list")
    seen: set[str] = set()
    for i, case in enumerate(cases):
        if not isinstance(case, dict):
            raise SuiteError(f"case {i} is not a mapping")
        for req in ("id", "prompt", "checks"):
            if req not in case:
                raise SuiteError(f"case {i} is missing required field {req!r}")
        if case["id"] in seen:
            raise SuiteError(f"duplicate case id {case['id']!r}")
        seen.add(case["id"])
        if not isinstance(case["checks"], list) or not case["checks"]:
            raise SuiteError(f"case {case['id']!r} has an empty checks list")
    return cases


def run_suite(suite_path: str, provider: ModelProvider) -> RunResult:
    cases = load_suite(suite_path)
    check_cache = {}
    case_results: list[CaseResult] = []
    errors = 0

    for case in cases:
        started = time.perf_counter()
        scores: dict[str, float] = {}
        details: dict[str, str] = {}
        error: str | None = None
        try:
            output = provider.generate(case["id"], case["prompt"])
            for check_name in case["checks"]:
                if check_name not in check_cache:
                    check_cache[check_name] = build_check(check_name)
                try:
                    result = check_cache[check_name].run(output, case)
                except Exception as exc:  # noqa: BLE001, isolate bad cases
                    error = f"check {check_name!r} raised {type(exc).__name__}: {exc}"
                    errors += 1
                    log.warning(
                        "check crashed",
                        extra={"ctx_case": case["id"], "ctx_error": error},
                    )
                    break
                scores[check_name] = result.score
                if result.detail:
                    details[check_name] = result.detail
        except ProviderError as exc:
            error = str(exc)
            errors += 1
            log.warning("provider error", extra={"ctx_case": case["id"], "ctx_error": error})
        latency_ms = (time.perf_counter() - started) * 1000
        case_results.append(
            CaseResult(case["id"], scores, details, round(latency_ms, 3), error)
        )

    by_check: dict[str, list[float]] = {}
    for cr in case_results:
        for name, score in cr.scores.items():
            by_check.setdefault(name, []).append(score)
    mean_scores = {
        name: round(statistics.fmean(values), 6) for name, values in sorted(by_check.items())
    }

    result = RunResult(
        suite=suite_path,
        provider=provider.name,
        n_cases=len(cases),
        case_results=case_results,
        mean_scores=mean_scores,
        errors=errors,
    )
    log.info(
        "suite complete",
        extra={
            "ctx_suite": suite_path,
            "ctx_n_cases": len(cases),
            "ctx_errors": errors,
            "ctx_mean_scores": mean_scores,
        },
    )
    return result
