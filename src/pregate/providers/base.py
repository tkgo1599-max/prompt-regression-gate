"""Provider protocol shared by all model backends."""

from __future__ import annotations

from typing import Protocol


class ProviderError(RuntimeError):
    """Raised when a provider cannot produce an output for a case."""


class ModelProvider(Protocol):
    """Anything that can turn a prompt into model output."""

    name: str

    def generate(self, case_id: str, prompt: str) -> str:
        """Return the model output for one eval case."""
        ...
