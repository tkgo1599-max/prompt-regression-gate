"""Shared check interface."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass
class CheckResult:
    check: str
    score: float
    detail: str = ""


class Check(Protocol):
    name: str

    def run(self, output: str, case: dict) -> CheckResult:
        """Score one model output against one eval case."""
        ...
