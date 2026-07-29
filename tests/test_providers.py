import io
import json
import urllib.error

import pytest

from pregate.config import GateConfig
from pregate.providers import build_provider
from pregate.providers.base import ProviderError
from pregate.providers.offline import OfflineProvider
from pregate.providers.openai_compat import OpenAICompatProvider


def test_offline_missing_file_raises():
    with pytest.raises(ProviderError):
        OfflineProvider("nope.json")


def test_offline_invalid_json_raises(tmp_path):
    p = tmp_path / "r.json"
    p.write_text("not json")
    with pytest.raises(ProviderError):
        OfflineProvider(str(p))


def test_offline_non_object_root_raises(tmp_path):
    p = tmp_path / "r.json"
    p.write_text("[1, 2]")
    with pytest.raises(ProviderError):
        OfflineProvider(str(p))


def test_offline_missing_case_raises(tmp_path):
    p = tmp_path / "r.json"
    p.write_text('{"known": "output"}')
    provider = OfflineProvider(str(p))
    with pytest.raises(ProviderError, match="unknown-case"):
        provider.generate("unknown-case", "prompt")


def test_build_provider_selects_offline(tmp_path):
    p = tmp_path / "r.json"
    p.write_text("{}")
    cfg = GateConfig(provider="offline", responses_path=str(p))
    assert build_provider(cfg).name == "offline"


def test_build_provider_selects_openai():
    cfg = GateConfig(provider="openai")
    assert build_provider(cfg).name == "openai"


def test_openai_requires_api_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    provider = OpenAICompatProvider(model="m", base_url="https://example.invalid/v1")
    with pytest.raises(ProviderError, match="OPENAI_API_KEY"):
        provider.generate("c1", "prompt")


class _FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_openai_parses_completion(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    payload = {"choices": [{"message": {"content": "hello"}}]}

    def fake_urlopen(req, timeout):
        assert req.get_header("Authorization") == "Bearer test-key"
        return _FakeResponse(json.dumps(payload).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = OpenAICompatProvider(model="m", base_url="https://example.invalid/v1/")
    assert provider.generate("c1", "prompt") == "hello"


def test_openai_malformed_response_raises(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    def fake_urlopen(req, timeout):
        return _FakeResponse(b'{"unexpected": true}')

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = OpenAICompatProvider(model="m", base_url="https://example.invalid/v1")
    with pytest.raises(ProviderError, match="malformed"):
        provider.generate("c1", "prompt")


def test_openai_http_error_raises(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    def fake_urlopen(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 429, "rate limited", {}, None)

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = OpenAICompatProvider(model="m", base_url="https://example.invalid/v1")
    with pytest.raises(ProviderError, match="HTTP 429"):
        provider.generate("c1", "prompt")


def test_openai_network_error_raises(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    def fake_urlopen(req, timeout):
        raise urllib.error.URLError("dns failure")

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = OpenAICompatProvider(model="m", base_url="https://example.invalid/v1")
    with pytest.raises(ProviderError, match="unreachable"):
        provider.generate("c1", "prompt")


def test_offline_rejects_non_string_responses(tmp_path):
    """Regression test: parsed-JSON captures must fail fast at load time."""
    p = tmp_path / "r.json"
    p.write_text('{"c1": {"ticket_id": 1}, "c2": "fine"}')
    with pytest.raises(ProviderError, match="non-string values for: c1"):
        OfflineProvider(str(p))
