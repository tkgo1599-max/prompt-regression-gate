"""Token-level F1 similarity against a reference answer.

The same measure used by SQuAD-style QA evals: precision and recall over
bag-of-token overlap after lowercasing and stripping punctuation. It is
cheap, deterministic, and sensitive to both missing and invented content,
which makes it a good first-line regression signal for summarization and
extraction prompts.
"""

from __future__ import annotations

import re

from pregate.checks.base import CheckResult

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def token_f1(output: str, reference: str) -> float:
    out_tokens = tokenize(output)
    ref_tokens = tokenize(reference)
    if not out_tokens and not ref_tokens:
        return 1.0
    if not out_tokens or not ref_tokens:
        return 0.0
    common: dict[str, int] = {}
    ref_counts: dict[str, int] = {}
    for t in ref_tokens:
        ref_counts[t] = ref_counts.get(t, 0) + 1
    overlap = 0
    out_counts: dict[str, int] = {}
    for t in out_tokens:
        out_counts[t] = out_counts.get(t, 0) + 1
    for t, c in out_counts.items():
        overlap += min(c, ref_counts.get(t, 0))
    if overlap == 0:
        return 0.0
    precision = overlap / len(out_tokens)
    recall = overlap / len(ref_tokens)
    return 2 * precision * recall / (precision + recall)


class SimilarityCheck:
    name = "similarity"

    def run(self, output: str, case: dict) -> CheckResult:
        reference = case.get("reference")
        if reference is None:
            return CheckResult(self.name, 0.0, "case has no reference answer")
        score = token_f1(output, reference)
        return CheckResult(self.name, round(score, 6))
