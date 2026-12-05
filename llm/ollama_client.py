"""Minimal client for a local Ollama server (standard library only)."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Iterator
from typing import Any

from chess_engine.config import load_env_file

DEFAULT_URL = "http://localhost:11434"
DEFAULT_MODEL = "qwen2.5:7b-instruct"


class LLMUnavailableError(RuntimeError):
    """Ollama is not running, the model is missing, or it returned an error."""


def ollama_settings() -> tuple[str, str]:
    """Return (server URL, model name) from the environment."""
    load_env_file()
    url = os.environ.get("OLLAMA_URL", DEFAULT_URL).rstrip("/")
    model = os.environ.get("OLLAMA_MODEL", DEFAULT_MODEL)
    return url, model


def stream_chat(system: str, user: str, *, options: dict[str, Any] | None = None,
                timeout: float = 600) -> Iterator[str]:
    """Send one chat request and yield the reply piece by piece as it is generated."""
    url, model = ollama_settings()
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "stream": True,
        "options": options or {},
    }
    request = urllib.request.Request(
        f"{url}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        response = urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise LLMUnavailableError(f"Ollama returned HTTP {exc.code}: {detail}") from exc
    except (urllib.error.URLError, OSError) as exc:
        raise LLMUnavailableError(
            f"Could not reach Ollama at {url}. Is the Ollama app running? ({exc})"
        ) from exc

    with response:
        for line in response:
            if not line.strip():
                continue
            data = json.loads(line)
            if "error" in data:
                raise LLMUnavailableError(f"Ollama error: {data['error']}")
            chunk = data.get("message", {}).get("content", "")
            if chunk:
                yield chunk
            if data.get("done"):
                break
