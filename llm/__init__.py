"""Language-model layer: turns verified engine facts into a written explanation."""

from .explanation import stream_explanation
from .ollama_client import LLMUnavailableError

__all__ = ["stream_explanation", "LLMUnavailableError"]
