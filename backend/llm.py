"""Optional local model support.

The problem statement says local AI should be used for complaint analysis and
contextual classification. It also says the application should work on an
officer's own computer. Those two together mean the model has to be a local one,
reached over localhost, and the application has to keep working when it is not
there.

This module talks to Ollama (or anything that speaks the same API) at
127.0.0.1:11434. It is disabled by default. When it is disabled, unreachable or
returns something that is not usable JSON, it returns nothing and the
deterministic extractor carries the work. Nothing here is required for the
pipeline to run.
"""
from __future__ import annotations

import json
import re
from typing import Dict, List

import requests

from .config import CONFIG

PROMPT = """You are assisting a police cyber-patrolling analyst in Tamil Nadu.
Read the complaint text and list every online identifier it mentions.
Return ONLY a JSON array. Each item must have:
  "kind": one of url, domain, instagram, facebook, telegram, whatsapp, email, phone, upi, crypto, payment_link
  "value": the identifier exactly as written in the text
Do not invent identifiers. If there are none, return [].

Complaint text:
"""


def enabled() -> bool:
    return bool(CONFIG.get("llm", {}).get("enabled"))


def available() -> bool:
    if not enabled():
        return False
    settings = CONFIG["llm"]
    try:
        response = requests.get(settings["base_url"].rstrip("/") + "/api/tags",
                                timeout=3)
        return response.status_code == 200
    except Exception:
        return False


def status() -> Dict:
    settings = CONFIG.get("llm", {})
    return {
        "enabled": bool(settings.get("enabled")),
        "provider": settings.get("provider", "ollama"),
        "model": settings.get("model", ""),
        "base_url": settings.get("base_url", ""),
        "reachable": available(),
    }


def extract(text: str) -> List[Dict]:
    """Ask the local model for extra indicators. Returns [] on any failure."""
    if not available():
        return []
    settings = CONFIG["llm"]
    try:
        response = requests.post(
            settings["base_url"].rstrip("/") + "/api/generate",
            json={"model": settings["model"], "prompt": PROMPT + text, "stream": False,
                  "options": {"temperature": 0}},
            timeout=settings.get("timeout_seconds", 45),
        )
        if response.status_code != 200:
            return []
        raw = response.json().get("response", "")
        match = re.search(r"\[.*\]", raw, re.S)
        if not match:
            return []
        items = json.loads(match.group(0))
    except Exception:
        return []

    out: List[Dict] = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        kind = str(item.get("kind", "")).strip().lower()
        value = str(item.get("value", "")).strip()
        if not kind or not value:
            continue
        out.append({
            "kind": kind,
            "value": value,
            "normalized": value.lower(),
            "char_start": None,
            "char_end": None,
            "snippet": "Suggested by the local model - verify against the complaint text.",
            "confidence": 0.5,
            "extractor": "llm",
        })
    return out
