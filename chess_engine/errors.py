"""Error types raised by the chess engine package.

Callers (the web backend, the CLI) can catch ``ChessEngineError`` to handle
every problem in one place, or a specific subclass to react differently.
"""


class ChessEngineError(Exception):
    """Base class for all errors in this package."""


class InvalidFENError(ChessEngineError):
    """The FEN string is malformed (typo, missing field, bad characters)."""


class IllegalPositionError(ChessEngineError):
    """The FEN is well-formed but describes a position that cannot occur."""

    def __init__(self, problems: list[str]) -> None:
        self.problems = problems
        super().__init__("Illegal position: " + "; ".join(problems))


class EngineNotFoundError(ChessEngineError):
    """Stockfish could not be found or started."""


class EngineError(ChessEngineError):
    """Stockfish failed during a search or returned unusable output."""
