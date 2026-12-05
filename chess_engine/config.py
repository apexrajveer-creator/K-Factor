"""Settings for the chess engine, read from environment variables / .env."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"

DEFAULT_DEPTH = 25
DEFAULT_CANDIDATES = 3


def load_env_file(path: Path = ENV_FILE) -> None:
    """Copy KEY=VALUE lines from a .env file into ``os.environ``.

    Values already set in the real environment win, so you can override
    the file temporarily from the terminal.
    """
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


def find_stockfish() -> str | None:
    """Return the Stockfish executable from STOCKFISH_PATH or PATH, or None."""
    env_path = os.environ.get("STOCKFISH_PATH", "").strip()
    if env_path:
        return env_path if os.path.isfile(env_path) else None
    return shutil.which("stockfish")


@dataclass(frozen=True)
class EngineSettings:
    """How Stockfish is started and limited."""

    path: str | None
    threads: int
    hash_mb: int
    max_seconds: float


def engine_settings() -> EngineSettings:
    """Build settings from the environment, with sensible defaults."""
    load_env_file()
    default_threads = max(1, (os.cpu_count() or 2) // 2)
    return EngineSettings(
        path=find_stockfish(),
        threads=int(os.environ.get("STOCKFISH_THREADS", default_threads)),
        hash_mb=int(os.environ.get("STOCKFISH_HASH_MB", 256)),
        max_seconds=float(os.environ.get("STOCKFISH_MAX_SECONDS", 120)),
    )
