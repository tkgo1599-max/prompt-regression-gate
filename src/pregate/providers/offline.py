"""Deterministic offline provider.

Reads pre-captured model outputs from a JSON file keyed by case id.
This keeps CI hermetic: no API keys, no network, no sampling variance.
Response files are captured once per model or prompt version with
`pregate capture` (or any script that records outputs) and committed
next to the suite, so a gate run compares two frozen artifacts.
"""

from __future__ import annotations

import json
from pathlib import Path

from pregate.providers.base import ProviderError


class OfflineProvider:
    name = "offline"

    def __init__(self, responses_path: str) -> None:
        p = Path(responses_path)
        if not p.exists():
            raise ProviderError(f"responses file not found: {responses_path}")
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ProviderError(f"responses file is not valid JSON: {exc}") from exc
        if not isinstance(data, dict):
            raise ProviderError("responses file root must be an object of case_id -> output")
        non_strings = sorted(k for k, v in data.items() if not isinstance(v, str))
        if non_strings:
            sample = ", ".join(non_strings[:5])
            raise ProviderError(
                f"responses must be strings (raw model output); non-string values for: {sample}. "
                "If your capture pipeline stored parsed JSON, re-capture the raw text."
            )
        self._responses: dict[str, str] = data
        self.source = str(p)

    def generate(self, case_id: str, prompt: str) -> str:
        if case_id not in self._responses:
            raise ProviderError(
                f"no captured response for case {case_id!r} in {self.source}; "
                "re-capture responses for the current suite"
            )
        return self._responses[case_id]
