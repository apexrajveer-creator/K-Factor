"""Generate a coach-style explanation for an analysed position."""

from __future__ import annotations

from collections.abc import Iterator

from chess_engine import PositionAnalysis

from .ollama_client import stream_chat
from .prompts import SYSTEM_PROMPT, build_position_prompt

# Low temperature keeps a small model closer to the supplied facts.
GENERATION_OPTIONS = {"temperature": 0.3, "num_ctx": 4096, "num_predict": 1200}


def stream_explanation(analysis: PositionAnalysis) -> Iterator[str]:
    """Yield the explanation text as the model writes it."""
    if analysis.status != "ok" or not analysis.candidates:
        raise ValueError("Only positions with candidate moves can be explained.")
    yield from stream_chat(SYSTEM_PROMPT, build_position_prompt(analysis), options=GENERATION_OPTIONS)
