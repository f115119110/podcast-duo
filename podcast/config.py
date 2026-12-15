"""Settings read from environment variables (or a .env file)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

OUTPUT_DIR = ROOT / "outputs"


def _first(*names: str, default: str = "") -> str:
    """Return the first environment variable in `names` that is not empty."""
    for name in names:
        value = os.getenv(name, "").strip()
        if value:
            return value
    return default


@dataclass(frozen=True)
class ServiceConfig:
    base_url: str
    api_key: str
    model: str

    @property
    def ready(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)


def llm_config() -> ServiceConfig:
    return ServiceConfig(
        base_url=_first("LLM_BASE_URL", "NKUST_API_URL"),
        api_key=_first("LLM_API_KEY", "NKUST_API_KEY"),
        model=_first("LLM_MODEL", "NKUST_LLM_MODEL", default="Furen-large"),
    )


def asr_config() -> ServiceConfig:
    return ServiceConfig(
        base_url=_first("ASR_BASE_URL", "NKUST_API_URL"),
        api_key=_first("ASR_API_KEY", "NKUST_API_KEY"),
        model=_first("ASR_MODEL", "NKUST_ASR_MODEL", default="Asr"),
    )
