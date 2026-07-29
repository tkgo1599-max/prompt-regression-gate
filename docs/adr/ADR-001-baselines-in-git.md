# ADR-001: Baselines as JSON files in git, not a database

## Context

The gate needs a durable record of "the scores we accept" to compare
candidate runs against. Options ranged from a metrics database to
experiment trackers to plain files. The deciding constraints: the
baseline must be reviewable in a pull request, must version together
with the suite that produced it, and must add zero infrastructure to CI.

## Options considered

1. PostgreSQL table of runs, keyed by commit SHA.
2. MLflow tracking server, one run per gate execution.
3. Plain JSON files committed to git next to the eval suite.

## Decision

Plain JSON files in git (option 3). This is the boring choice, and that
is the point. A score regression now shows up as a diff in the pull
request that caused it, reviewers approve baseline changes exactly the
way they approve code changes, and rollback is git revert. Postgres and
MLflow both add a stateful service to every CI run, a credential to
manage, and a second source of truth that can drift from the suite
version. Neither offers anything the gate needs: there is one baseline
per branch, written rarely, read once per run, a few kilobytes in size.

## Consequences

- Baseline updates are explicit commits, so history answers "when did we
  accept this drop and who approved it".
- No cross-branch aggregation or dashboards; if score trends over time
  are needed later, runs can be exported to a warehouse without changing
  the gate (see Intentionally out of scope in the README).
- Merge conflicts on the baseline file are possible when two PRs update
  it simultaneously; this is rare and the conflict is human-readable JSON.
