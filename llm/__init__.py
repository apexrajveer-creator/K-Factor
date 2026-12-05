"""Language-model layer: turns verified engine facts into a written explanation."""

from .explanation import stream_explanation, stream_move_answer
from .ollama_client import LLMUnavailableError
from .prompts import DEFAULT_LEVEL, LEVELS

__all__ = ["stream_explanation", "stream_move_answer", "LLMUnavailableError", "DEFAULT_LEVEL", "LEVELS"]
