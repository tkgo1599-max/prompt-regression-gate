"""Grounding check: a lexical hallucination signal.

Scores the fraction of content words in the output that are supported by
the case's source context. Unsupported content words are the lexical
footprint of invented entities, dates, and numbers. This is intentionally
a cheap proxy, not an NLI model: it runs in microseconds per case, is
fully deterministic, and catches the common failure mode of extractive
and summarization prompts drifting into invention. Its known blind spot
(paraphrase counted as unsupported) is documented in the README.
"""

from __future__ import annotations

from pregate.checks.base import CheckResult
from pregate.checks.similarity import tokenize

_STOPWORDS = frozenset(
    """a an and are as at be by for from has have if in into is it its of on or that the
    their there this to was were will with not no than then so such own same too very can
    could should would may might must do does did done being been over under between about
    after before during each few more most other some any all both which who whom whose
    what when where why how these those they them he she his her him you your i we our us
    also just only but nor once here again further against because until while""".split()
)


def grounding_score(output: str, context: str) -> tuple[float, list[str]]:
    out_tokens = [t for t in tokenize(output) if t not in _STOPWORDS]
    if not out_tokens:
        return 1.0, []
    context_vocab = set(tokenize(context))
    unsupported = [t for t in out_tokens if t not in context_vocab]
    score = 1.0 - (len(unsupported) / len(out_tokens))
    return score, unsupported


class GroundingCheck:
    name = "grounding"

    def run(self, output: str, case: dict) -> CheckResult:
        context = case.get("context")
        if context is None:
            return CheckResult(self.name, 0.0, "case has no source context")
        score, unsupported = grounding_score(output, context)
        detail = ""
        if unsupported:
            sample = ", ".join(sorted(set(unsupported))[:8])
            detail = f"unsupported tokens: {sample}"
        return CheckResult(self.name, round(score, 6), detail)
