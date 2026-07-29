"""OpenAI-compatible chat completions provider.

Uses only the standard library so the core package stays dependency-light.
The API key is read from OPENAI_API_KEY at call time and never logged.
Any server that speaks the /chat/completions protocol works (OpenAI,
vLLM, LiteLLM proxies, local gateways).
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from pregate.providers.base import ProviderError

_TIMEOUT_SECONDS = 60


class OpenAICompatProvider:
    name = "openai"

    def __init__(self, model: str, base_url: str) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")

    def generate(self, case_id: str, prompt: str) -> str:
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise ProviderError("OPENAI_API_KEY is not set; required for provider 'openai'")
        body = json.dumps(
            {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=_TIMEOUT_SECONDS) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise ProviderError(f"provider HTTP {exc.code} for case {case_id!r}") from exc
        except urllib.error.URLError as exc:
            raise ProviderError(f"provider unreachable for case {case_id!r}: {exc.reason}") from exc
        try:
            return payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(f"malformed provider response for case {case_id!r}") from exc
