"""Model providers: sources of LLM output for eval cases."""

from pregate.providers.base import ModelProvider, ProviderError
from pregate.providers.offline import OfflineProvider
from pregate.providers.openai_compat import OpenAICompatProvider

__all__ = ["ModelProvider", "ProviderError", "OfflineProvider", "OpenAICompatProvider"]


def build_provider(cfg) -> ModelProvider:
    """Construct the provider named in config."""
    if cfg.provider == "offline":
        return OfflineProvider(cfg.responses_path)
    if cfg.provider == "openai":
        return OpenAICompatProvider(model=cfg.openai_model, base_url=cfg.openai_base_url)
    raise ProviderError(f"unknown provider: {cfg.provider}")
