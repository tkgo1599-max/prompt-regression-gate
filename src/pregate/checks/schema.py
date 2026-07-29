"""Structured output check: is the output valid JSON matching the case schema?

Scoring is deliberately coarse: 1.0 for parseable JSON that validates,
0.5 for parseable JSON that fails schema validation, 0.0 for output that
is not JSON at all. The middle score exists so a model that still emits
JSON but drops a required field reads differently in a regression report
than a model that started emitting prose.
"""

from __future__ import annotations

import json

import jsonschema

from pregate.checks.base import CheckResult


class SchemaCheck:
    name = "schema"

    def run(self, output: str, case: dict) -> CheckResult:
        schema = case.get("schema")
        if schema is None:
            return CheckResult(self.name, 0.0, "case has no schema")
        try:
            parsed = json.loads(output)
        except json.JSONDecodeError as exc:
            return CheckResult(self.name, 0.0, f"output is not valid JSON: {exc.msg}")
        try:
            jsonschema.validate(parsed, schema)
        except jsonschema.ValidationError as exc:
            return CheckResult(self.name, 0.5, f"schema violation: {exc.message[:120]}")
        return CheckResult(self.name, 1.0)
