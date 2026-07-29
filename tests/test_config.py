import pytest
import yaml

from pregate.config import ConfigError, GateConfig, load_config


def test_defaults_when_no_file():
    cfg = load_config(None)
    assert cfg.provider == "offline"
    assert cfg.tolerance == 0.02


def test_yaml_values_loaded(tmp_path):
    p = tmp_path / "cfg.yaml"
    p.write_text(yaml.safe_dump({"tolerance": 0.05, "provider": "openai", "unknown_key": 1}))
    cfg = load_config(str(p))
    assert cfg.tolerance == 0.05
    assert cfg.provider == "openai"
    assert cfg.extra == {"unknown_key": 1}


def test_env_overrides_yaml(tmp_path, monkeypatch):
    p = tmp_path / "cfg.yaml"
    p.write_text(yaml.safe_dump({"tolerance": 0.05}))
    monkeypatch.setenv("PREGATE_TOLERANCE", "0.5")
    monkeypatch.setenv("PREGATE_FAIL_ON_MISSING_BASELINE", "false")
    cfg = load_config(str(p))
    assert cfg.tolerance == 0.5
    assert cfg.fail_on_missing_baseline is False


def test_missing_config_file_raises():
    with pytest.raises(ConfigError):
        load_config("missing.yaml")


def test_invalid_provider_rejected(tmp_path):
    cfg = GateConfig(provider="banana", suite_path=str(tmp_path))
    with pytest.raises(ConfigError):
        cfg.validate()


def test_negative_tolerance_rejected(tmp_path):
    cfg = GateConfig(tolerance=-1, suite_path=str(tmp_path))
    with pytest.raises(ConfigError):
        cfg.validate()
