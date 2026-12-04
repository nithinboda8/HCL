"""Paths and YAML config loading."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
DB_PATH = Path(os.environ.get("VERIDESK_DB", DATA_DIR / "veridesk.db"))

GROQ_MODEL = os.environ.get("VERIDESK_MODEL", "openai/gpt-oss-120b")


@lru_cache(maxsize=None)
def load(name: str) -> dict:
    with open(CONFIG_DIR / f"{name}.yaml", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def offline() -> bool:
    """True when the LLM must not be called (tests, no key, or forced)."""
    return os.environ.get("VERIDESK_OFFLINE") == "1" or not os.environ.get("GROQ_API_KEY")
