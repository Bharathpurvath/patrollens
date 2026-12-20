"""Configuration loading for PatrolLens.

Everything tunable lives in backend/config/scoring.yaml so that the Cyber Crime
Wing can change weights and thresholds without touching code.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict

import yaml

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = Path(__file__).resolve().parent / "config" / "scoring.yaml"

# Data directory is configurable so the application can be pointed at a
# workstation folder that is backed up or access controlled.
DATA_DIR = Path(os.environ.get("PATROLLENS_DATA", BASE_DIR / "data"))
EVIDENCE_DIR = DATA_DIR / "evidence"
DOCS_DIR = DATA_DIR / "documents"
DB_PATH = DATA_DIR / "patrollens.db"

_DEFAULTS: Dict[str, Any] = {
    "app": {"name": "PatrolLens", "version": "0.1.0"},
    "enrichment": {
        "user_agent": "PatrolLens/0.1 (authorised cyber patrolling research tool)",
        "http_timeout_seconds": 10,
        "max_redirects": 5,
        "max_body_bytes": 600000,
        "screenshot_enabled": True,
        "rdap_enabled": True,
        "tls_enabled": True,
        "dns_enabled": True,
    },
    "llm": {
        "enabled": False,
        "provider": "ollama",
        "base_url": "http://127.0.0.1:11434",
        "model": "llama3.1:8b",
        "timeout_seconds": 45,
    },
    "risk": {
        "levels": {"low": 25, "medium": 50, "high": 75},
        "groups": {"domain": 1.0, "content": 1.0, "payment": 1.0, "intelligence": 1.0},
    },
}


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def load_config() -> Dict[str, Any]:
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, "r", encoding="utf-8") as handle:
            loaded = yaml.safe_load(handle) or {}
        return _deep_merge(_DEFAULTS, loaded)
    return _DEFAULTS


CONFIG = load_config()


def reload_config() -> Dict[str, Any]:
    global CONFIG
    CONFIG = load_config()
    return CONFIG


def ensure_dirs() -> None:
    for path in (DATA_DIR, EVIDENCE_DIR, DOCS_DIR):
        path.mkdir(parents=True, exist_ok=True)
