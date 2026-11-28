import fia
from fia.llm import load_model_config


def test_package_imports():
    assert fia.__version__


def test_model_config_loads():
    cfg = load_model_config()
    assert cfg.base_url.startswith("http")
    assert cfg.model


def test_env_overrides_model_config(monkeypatch):
    monkeypatch.setenv("FIA_MODEL", "some-other-model")
    assert load_model_config().model == "some-other-model"
