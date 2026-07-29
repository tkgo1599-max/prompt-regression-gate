#!/usr/bin/env bash
# Run the full demo: gate the good capture, then show the bad candidate being blocked.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== gate: current captures (model-a) =="
pregate -c pregate.yaml gate

echo
echo "== gate: candidate prompt change (model-b, seeded regressions) =="
if PREGATE_RESPONSES_PATH=evals/responses/model-b.json pregate -c pregate.yaml gate; then
    echo "unexpected: bad candidate passed" >&2
    exit 1
else
    echo
    echo "candidate blocked as expected (exit 1)"
fi
