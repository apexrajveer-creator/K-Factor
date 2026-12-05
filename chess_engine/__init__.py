"""Stockfish integration: FEN in, verified candidate moves out."""

from .analysis import (
    CandidateMove,
    PositionAnalysis,
    Score,
    analyse_move,
    analyse_position,
    iter_analyse_position,
    parse_fen,
    verdict,
)
from .config import DEFAULT_CANDIDATES, DEFAULT_DEPTH, EngineSettings, engine_settings
from .errors import (
    ChessEngineError,
    EngineError,
    EngineNotFoundError,
    IllegalPositionError,
    InvalidFENError,
)
from .judgement import Judgement, evaluation_symbol, is_sacrifice, judge_move, win_chance
from .threat import Threat, find_threat
from .stockfish import StockfishEngine

__all__ = [
    "CandidateMove", "PositionAnalysis", "Score", "analyse_move", "analyse_position",
    "iter_analyse_position", "parse_fen", "verdict",
    "DEFAULT_CANDIDATES", "DEFAULT_DEPTH", "EngineSettings", "engine_settings",
    "ChessEngineError", "EngineError", "EngineNotFoundError", "IllegalPositionError",
    "InvalidFENError", "Judgement", "Threat", "find_threat", "evaluation_symbol", "is_sacrifice", "judge_move", "win_chance",
    "StockfishEngine",
]
