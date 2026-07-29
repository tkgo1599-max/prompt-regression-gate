# prompt-regression-gate

**A CI gate that blocks LLM prompt and model changes which regress on a golden eval suite, scoring 1,000 cases in 2.2 seconds with zero API calls.**

![CI](https://github.com/tkgo1599-max/prompt-regression-gate/actions/workflows/ci.yml/badge.svg)
![coverage](https://img.shields.io/badge/coverage-96%25-brightgreen)
![gate speed](https://img.shields.io/badge/1000--case%20gate-2.2s%20offline-blue)
![license](https://img.shields.io/badge/license-MIT-lightgrey)

## What this solves

- Prompt edits ship silent quality regressions; the gate compares every change against a git-committed score baseline and fails the build with a per-case report.
- Hallucinations reach production unnoticed; a deterministic grounding check flags output tokens unsupported by the source context (in the demo, an invented plan name and region drop the grounding score from 0.75 to 0.47 on the affected case).
- LLM evals in CI are slow, flaky, and expensive; captured-response artifacts make the gate hermetic, measured at 446 to 536 cases per second with no API keys in CI.

## Why this exists

Teams that ship LLM features change prompts far more often than they change models, and every prompt edit is a deployment of untested behavior. A prompt tweak that improves one case quietly breaks three others, and nobody notices until users do. The teams this tool is modeled on run summarization and structured-extraction services where a dropped JSON field breaks downstream parsers immediately, so a regression that takes a day to notice costs an incident, a rollback, and an on-call engineer's evening.

pregate treats prompt quality like code correctness: define a golden suite of cases (source context, prompt, reference answer or JSON schema), capture model outputs as versioned artifacts, and let CI compare every candidate against the committed baseline. Three deterministic checks score each output: token-F1 similarity against a reference, a lexical grounding check that measures how much of the output is actually supported by the source context, and JSON Schema validation for structured outputs. Scores drop below tolerance, the build goes red with a named list of regressed cases.

The included demo reproduces a real regression pattern: a candidate prompt change (model-b responses) hallucinates entities in one summary, drops a required JSON field in one extraction, and emits prose instead of JSON in another. The gate catches all three, reporting schema validity down from 1.0 to 0.625 and grounding down from 0.823 to 0.799 suite-wide, and exits 1. All numbers in this README come from runs recorded in `benchmark/results/` or reproducible with two commands below.

## Architecture

```mermaid
flowchart LR
    subgraph inputs [Committed artifacts]
        S[evals/suite.yaml<br/>golden cases]
        R[evals/responses/*.json<br/>captured outputs]
        B[evals/baselines/main.json<br/>accepted scores]
    end
    subgraph engine [pregate engine]
        P[Provider<br/>offline or openai] --> E[Suite runner]
        C1[similarity<br/>token F1] --> E
        C2[grounding<br/>unsupported tokens] --> E
        C3[schema<br/>JSON Schema] --> E
    end
    S --> E
    R --> P
    E --> CMP[Baseline compare<br/>suite + per-case tolerance]
    B --> CMP
    CMP -->|pass| OK[exit 0]
    CMP -->|regression or provider error| FAIL[exit 1 + report]
```

Failures are handled at two boundaries: provider errors (missing capture, API failure) are recorded per case and force a gate failure rather than a partial pass, and a crash inside any single check is isolated to its case instead of killing the run.

## Tech stack

| Technology | Role in this project | Why chosen here |
|---|---|---|
| Python 3.10+ stdlib | CLI, HTTP client, logging | The gate must be trivially installable in any CI image; core has only two dependencies |
| PyYAML | suite and config parsing | Eval cases are hand-edited; YAML multiline strings keep contexts readable in review |
| jsonschema | structured-output validation | The same schema language teams already use for API contracts, reused for LLM output |
| pytest + pytest-cov | test suite, 96% measured coverage | Regression tests for the gate itself, including the crash-isolation bug fix |
| ruff | lint in CI | One fast tool for style and correctness classes of findings |
| GitHub Actions | CI | Runs lint, tests, and the gate itself on the demo suite on every push |

## Quickstart

Prerequisites: Python 3.10+, git.

```bash
git clone https://github.com/tkgo1599-max/prompt-regression-gate.git
cd prompt-regression-gate
pip install -e ".[dev]"
pytest                          # 59 tests
pregate -c pregate.yaml gate    # gate the current captures: PASS, exit 0
PREGATE_RESPONSES_PATH=evals/responses/model-b.json pregate -c pregate.yaml gate
# GATE: FAIL (7 regressions), exit 1: the seeded bad candidate is blocked
make demo                       # or run both gates in one step
```

To gate your own service: write `evals/suite.yaml` cases, capture your model's outputs to a responses JSON (`pregate run` against provider `openai` writes results you can freeze), run `pregate update-baseline` once on a good capture, and add `pregate gate` to CI. Every field in `pregate.yaml` can be overridden with `PREGATE_<FIELD>` environment variables.

## Performance under load

Methodology: `python benchmark/bench.py` generates synthetic suites of 100, 500, and 1,000 cases (alternating summarization and extraction), runs the engine 3 times per size with the offline provider, and records wall time plus per-case check latency. Run inside a Linux container on shared vCPUs; model inference time is excluded by design since CI runs offline. Raw output: `benchmark/results/results.json`.

```mermaid
xychart-beta
    title "Gate wall time vs suite size (offline provider, 3-run mean)"
    x-axis "suite size (cases)" [100, 500, 1000]
    y-axis "wall time (s)" 0 --> 2.5
    line [0.19, 1.01, 2.24]
```

| suite size | wall time (s) | cases/s | case p50 (ms) | case p95 (ms) | case p99 (ms) |
|---|---|---|---|---|---|
| 100 | 0.19 | 535.9 | 0.74 | 1.83 | 2.01 |
| 500 | 1.01 | 495.2 | 0.80 | 2.30 | 3.30 |
| 1000 | 2.24 | 446.2 | 0.82 | 3.02 | 4.40 |

Throughput degrades about 17% from 100 to 1,000 cases: per-case p50 stays essentially flat (0.74 to 0.82 ms) while p95 and p99 grow with suite size, so the wall-time curve bends slightly upward at the tail. At realistic golden-suite sizes (tens to low hundreds of cases) the gate is effectively free in CI.

## Architecture decisions

- [ADR-001: Baselines as JSON files in git, not a database](docs/adr/ADR-001-baselines-in-git.md)
- [ADR-002: Captured-response offline provider as the CI default](docs/adr/ADR-002-offline-provider-in-ci.md)

## Intentionally out of scope

Multi-sample scoring (running each case N times and gating on confidence intervals) is deliberately omitted. It only matters when captures are taken at temperature above 0 or when gating live API output; the trigger for adding it is the first team that needs to gate a sampling-enabled endpoint. Score-trend dashboards are also out: baselines in git answer "what changed and when" without a metrics service, and runs can be exported to a warehouse later without touching gate logic.

## Security and compliance

The API key for the openai provider is read from `OPENAI_API_KEY` at call time, never stored in config files, and never logged; the JSON logger has no code path that touches it. CI needs no secrets at all because gating is offline. Eval suites often contain real customer text: treat `evals/` with the same data classification as production logs, and keep repositories private where contexts are sensitive. Dependencies are two well-audited libraries; `pip install -e ".[dev]"` brings dev tools only outside production images.

## Failure modes

| Failure | Detection | Behavior | Recovery |
|---|---|---|---|
| Captured response missing for a case | OfflineProvider raises per case | Case marked errored; gate exits 1 (never a partial pass) | Re-capture responses for the current suite |
| Response file stores parsed JSON instead of raw text | Load-time validation names offending case ids | Gate exits 2 before running | Fix the capture pipeline to store raw strings |
| Malformed case (bad schema, missing field) | Suite validation or per-case crash isolation | Bad case errors; remaining cases still score; gate fails | Fix the case; the report names it |
| Live API rate limit or outage during capture | HTTP errors wrapped as ProviderError | Capture run fails; committed baseline untouched | Retry capture; CI gating is unaffected |
| Baseline file missing on a new branch | Explicit BaselineError | Configurable: fail (default) or pass vacuously for bootstrap | `pregate update-baseline` on a reviewed good run |

## Hardest problem solved

While probing edge cases after the core build, two inputs crashed the entire gate run with a raw traceback: a captured response stored as a JSON object instead of a string (a realistic capture-pipeline mistake), and a case whose schema was itself invalid. In CI this is the worst failure class for a gating tool, because the build fails with what looks like an infrastructure error, engineers retry it, lose trust, and eventually disable the gate.

The root cause was an error-handling boundary drawn in the wrong place: the suite runner caught `ProviderError` but nothing raised inside checks, so a `jsonschema.SchemaError` or a `TypeError` from a non-string output propagated straight up and destroyed the whole run's results. The fix (commit `34057a4`) moved the boundary to per-case: a crash inside any check records that case as errored and the run continues, while the gate still fails overall because errors are never a pass. The offline provider additionally validates at load time that every captured value is a raw string, naming the offending case ids. Both scenarios are locked in as regression tests (`test_check_crash_is_isolated_to_its_case`, `test_offline_rejects_non_string_responses`).

## Future work

- A `pregate capture` subcommand that runs the live provider over the suite and writes the responses artifact directly, closing the capture loop inside the tool.
- Semantic grounding (NLI or embedding entailment) as an optional check for teams that can afford a model call per case; the lexical check stays as the fast default.
- A GitHub Action that comments the regression report on the pull request instead of only failing the build.
- Scheduled re-capture workflow to detect provider-side drift between prompt changes.
- First metric to watch in production use: the false-block rate (gates that failed but were overridden by baseline updates within a day), which calibrates tolerances.
