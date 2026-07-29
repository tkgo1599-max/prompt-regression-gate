"""Configuration loading for pregate.

All runtime knobs live in a YAML file, and every field can be overridden
with a PREGATE_<FIELD> environment variable so CI systems can retarget
paths and providers without editing files.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, fields
from pathlib import Path

import yaml

_ENV_PREFIX = "PREGATE_"

VALID_PROVIDERS = {"offline", "openai"}


class ConfigError(ValueError):
    """Raised when a config file is missing, malformed, or invalid."""


@dataclass
class GateConfig:
    """Runtime configuration for a gate run."""

    suite_path: str = "evals/suite.yaml"
    baseline_path: str = "evals/baselines/main.json"
    provider: str = "offline"
    responses_path: str = "evals/responses/candidate.json"
    tolerance: float = 0.02
    per_case_tolerance: float = 0.10
    fail_on_missing_baseline: bool = True
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = "https://api.openai.com/v1"
    results_dir: str = "results"
    extra: dict = field(default_factory=dict)

    def validate(self) -> None:
        if self.provider not in VALID_PROVIDERS:
            raise ConfigError(
                f"provider must be one of {sorted(VALID_PROVIDERS)}, got {self.provider!r}"
            )
        if self.tolerance < 0 or self.per_case_tolerance < 0:
            raise ConfigError("tolerances must be non-negative")
        if not Path(self.suite_path).exists():
            raise ConfigError(f"suite file not found: {self.suite_path}")


def _coerce(raw: str, target_type: type):
    if target_type is bool:
        return raw.strip().lower() in {"1", "true", "yes", "on"}
    if target_type is float:
        return float(raw)
    if target_type is int:
        return int(raw)
    return raw


def load_config(path: str | None = None) -> GateConfig:
    """Load config from YAML, then apply PREGATE_* environment overrides."""
    data: dict = {}
    if path is not None:
        p = Path(path)
        if not p.exists():
            raise ConfigError(f"config file not found: {path}")
        try:
            loaded = yaml.safe_load(p.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            raise ConfigError(f"config file is not valid YAML: {exc}") from exc
        if loaded is None:
            loaded = {}
        if not isinstance(loaded, dict):
            raise ConfigError("config root must be a mapping")
        data = loaded

    known = {f.name for f in fields(GateConfig) if f.name != "extra"}
    kwargs = {}
    extra = {}
    for key, value in data.items():
        if key in known:
            kwargs[key] = value
        else:
            extra[key] = value

    cfg = GateConfig(**kwargs, extra=extra)

    type_map = {
        "tolerance": float,
        "per_case_tolerance": float,
        "fail_on_missing_baseline": bool,
    }
    for f in fields(GateConfig):
        if f.name == "extra":
            continue
        env_key = _ENV_PREFIX + f.name.upper()
        if env_key in os.environ:
            setattr(cfg, f.name, _coerce(os.environ[env_key], type_map.get(f.name, str)))

    return cfg
