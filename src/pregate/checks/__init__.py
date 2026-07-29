"""Eval checks: each scores one model output between 0.0 and 1.0."""

from pregate.checks.base import Check, CheckResult
from pregate.checks.grounding import GroundingCheck
from pregate.checks.schema import SchemaCheck
from pregate.checks.similarity import SimilarityCheck

_REGISTRY = {
    "similarity": SimilarityCheck,
    "grounding": GroundingCheck,
    "schema": SchemaCheck,
}


def build_check(name: str) -> Check:
    if name not in _REGISTRY:
        raise ValueError(f"unknown check {name!r}, known: {sorted(_REGISTRY)}")
    return _REGISTRY[name]()


__all__ = ["Check", "CheckResult", "build_check"]
