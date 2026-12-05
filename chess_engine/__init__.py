"""Stockfish integration: FEN in, verified candidate moves out."""

from .analysis import CandidateMove, PositionAnalysis, Score, analyse_position, parse_fen
from .config import DEFAULT_CANDIDATES, DEFAULT_DEPTH, EngineSettings, engine_settings
from .errors import (
    ChessEngineError,
    EngineError,
    EngineNotFoundError,
    IllegalPositionError,
    InvalidFENError,
)
from .stockfish import StockfishEngine

__all__ = [
    "CandidateMove", "PositionAnalysis", "Score", "analyse_position", "parse_fen",
    "DEFAULT_CANDIDATES", "DEFAULT_DEPTH", "EngineSettings", "engine_settings",
    "ChessEngineError", "EngineError", "EngineNotFoundError", "IllegalPositionError",
    "InvalidFENError", "StockfishEngine",
]
