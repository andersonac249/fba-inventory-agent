"""Connection to the model server that runs the agent (OpenAI-format chat API)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import yaml

DEFAULT_CONFIG = Path(__file__).resolve().parents[2] / "config" / "model.yaml"


@dataclass(frozen=True)
class ModelConfig:
    base_url: str
    model: str
    api_key: str = "not-needed"
    temperature: float = 0.2
    max_tokens: int = 4096
    timeout_seconds: float = 600


def load_model_config(path: Path | str = DEFAULT_CONFIG) -> ModelConfig:
    """Read config/model.yaml; FIA_BASE_URL and FIA_MODEL override the file."""
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    raw["base_url"] = os.environ.get("FIA_BASE_URL", raw["base_url"])
    raw["model"] = os.environ.get("FIA_MODEL", raw["model"])
    return ModelConfig(**raw)


def make_client(cfg: ModelConfig):
    """An OpenAI-format client pointed at the configured server."""
    from openai import OpenAI

    return OpenAI(base_url=cfg.base_url, api_key=cfg.api_key, timeout=cfg.timeout_seconds)
