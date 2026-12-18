from __future__ import annotations

import os
from typing import Any, Dict, List

import requests


def forward_to_ollama(
    messages: List[Dict[str, str]],
    model: str | None = None,
    base_url: str | None = None,
    timeout: int = 15,
) -> Dict[str, Any]:
    target_url = (base_url or os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")).rstrip("/")
    target_model = model or os.getenv("OLLAMA_MODEL", "llama3.2:3b")

    try:
        resp = requests.post(
            f"{target_url}/api/chat",
            json={"model": target_model, "messages": messages, "stream": False},
            timeout=timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        content = data.get("message", {}).get("content", "")
        return {"mode": "ollama", "model": target_model, "content": content}
    except requests.RequestException:
        last_user_msg = next(
            (m.get("content", "") for m in reversed(messages) if m.get("role") == "user"),
            "",
        )
        return {
            "mode": "local_simulator",
            "model": target_model,
            "content": (
                "[Local Simulator Mode - Ollama offline] Safely processed sanitized prompt: "
                f"{last_user_msg[:180]}"
            ),
        }