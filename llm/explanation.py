"""Generate coach-style text for an analysed position or a question about one move."""

from __future__ import annotations

from collections.abc import Iterator

from chess_engine import PositionAnalysis
from chess_engine.compare import MoveComparison
from positional_analysis import Assessment

from .ollama_client import stream_chat
from .prompts import (
    DEFAULT_LEVEL,
    build_move_question_prompt,
    build_position_prompt,
    question_system_prompt,
    system_prompt,
)

# Low temperature keeps a small model closer to the supplied facts.
GENERATION_OPTIONS = {"temperature": 0.3, "num_ctx": 6144, "num_predict": 1300}
QUESTION_OPTIONS = {"temperature": 0.3, "num_ctx": 6144, "num_predict": 700}


def stream_explanation(
    analysis: PositionAnalysis,
    level: str = DEFAULT_LEVEL,
    assessment: Assessment | None = None,
) -> Iterator[str]:
    """Yield the explanation text as the model writes it."""
    if analysis.status != "ok" or not analysis.candidates:
        raise ValueError("Only positions with candidate moves can be explained.")
    yield from stream_chat(system_prompt(level), build_position_prompt(analysis, assessment), options=GENERATION_OPTIONS)


def stream_move_answer(
    analysis: PositionAnalysis,
    comparison: MoveComparison,
    kind: str,
    level: str = DEFAULT_LEVEL,
    question: str | None = None,
    assessment: Assessment | None = None,
) -> Iterator[str]:
    """Yield the answer to "Why this move?" / "Why not that move?"."""
    prompt = build_move_question_prompt(analysis, comparison, kind, question, assessment)
    yield from stream_chat(question_system_prompt(level), prompt, options=QUESTION_OPTIONS)
