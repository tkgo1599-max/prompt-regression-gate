"""Benchmark: gate wall time and per-case latency as the suite grows.

Generates synthetic suites of N summarization plus extraction cases with
matching offline responses, then times pregate's engine end to end. The
question this answers: does the gate stay fast enough to run on every
pull request as the golden suite grows?

Usage:
    python benchmark/bench.py [--sizes 100 500 1000] [--repeats 3]

Results are written to benchmark/results/results.json and printed as a
markdown table. All numbers are wall-clock measurements on the machine
running the script.
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import tempfile
import time
from pathlib import Path

import yaml

from pregate.engine import run_suite
from pregate.providers.offline import OfflineProvider

CONTEXT = (
    "Ticket {i}: API requests return 429 during the nightly sync between 2 and 3 AM "
    "UTC. The integration uses a single API key across {i} workers. Customer asks "
    "whether a higher rate limit tier exists."
)
REFERENCE = (
    "Nightly sync between 2 and 3 AM UTC hits 429 rate limits because {i} workers "
    "share one API key. Customer asks about a higher rate limit tier."
)
SCHEMA = {
    "type": "object",
    "required": ["ticket_id", "error_code"],
    "properties": {"ticket_id": {"type": "integer"}, "error_code": {"type": "integer"}},
}


def build_assets(n_cases: int, root: Path) -> tuple[str, str]:
    cases = []
    responses = {}
    for i in range(n_cases):
        if i % 2 == 0:
            cid = f"sum-{i}"
            cases.append(
                {
                    "id": cid,
                    "checks": ["similarity", "grounding"],
                    "context": CONTEXT.format(i=i),
                    "prompt": "Summarize the ticket.",
                    "reference": REFERENCE.format(i=i),
                }
            )
            responses[cid] = REFERENCE.format(i=i)
        else:
            cid = f"ext-{i}"
            cases.append(
                {
                    "id": cid,
                    "checks": ["schema", "grounding"],
                    "context": CONTEXT.format(i=i),
                    "prompt": "Extract ticket_id and error_code as JSON.",
                    "schema": SCHEMA,
                }
            )
            responses[cid] = json.dumps({"ticket_id": i, "error_code": 429})
    suite_path = root / f"suite_{n_cases}.yaml"
    responses_path = root / f"responses_{n_cases}.json"
    suite_path.write_text(yaml.safe_dump({"cases": cases}, sort_keys=False))
    responses_path.write_text(json.dumps(responses))
    return str(suite_path), str(responses_path)


def percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    k = (len(ordered) - 1) * pct / 100
    lower = int(k)
    upper = min(lower + 1, len(ordered) - 1)
    frac = k - lower
    return ordered[lower] * (1 - frac) + ordered[upper] * frac


def bench_size(n_cases: int, repeats: int, root: Path) -> dict:
    suite_path, responses_path = build_assets(n_cases, root)
    wall_times = []
    latencies: list[float] = []
    for _ in range(repeats):
        provider = OfflineProvider(responses_path)
        started = time.perf_counter()
        result = run_suite(suite_path, provider)
        wall_times.append(time.perf_counter() - started)
        latencies.extend(cr.latency_ms for cr in result.case_results)
    return {
        "suite_size": n_cases,
        "repeats": repeats,
        "wall_time_s_mean": round(statistics.fmean(wall_times), 4),
        "cases_per_second": round(n_cases / statistics.fmean(wall_times), 1),
        "case_latency_ms_p50": round(percentile(latencies, 50), 4),
        "case_latency_ms_p95": round(percentile(latencies, 95), 4),
        "case_latency_ms_p99": round(percentile(latencies, 99), 4),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=int, default=[100, 500, 1000])
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()

    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for size in args.sizes:
            rows.append(bench_size(size, args.repeats, Path(tmp)))
            print(f"done: {size} cases")

    payload = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "python": platform.python_version(),
        "machine": platform.machine(),
        "note": (
            "offline provider; measures check and engine overhead only, "
            "model inference time excluded by design"
        ),
        "rows": rows,
    }
    out = Path(__file__).parent / "results" / "results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n")

    print("\n| suite size | wall time (s) | cases/s | p50 (ms) | p95 (ms) | p99 (ms) |")
    print("|---|---|---|---|---|---|")
    for r in rows:
        print(
            f"| {r['suite_size']} | {r['wall_time_s_mean']} | {r['cases_per_second']} "
            f"| {r['case_latency_ms_p50']} | {r['case_latency_ms_p95']} "
            f"| {r['case_latency_ms_p99']} |"
        )
    print(f"\nresults written to {out}")


if __name__ == "__main__":
    main()
