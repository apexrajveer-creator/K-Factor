"""What does the opponent want? Found with a "null move" search.

A null move means "pass": the side to move does nothing and the opponent
moves again. Stockfish's best move in that imaginary position is what the
opponent is threatening or planning. Comparing its evaluation with the real
evaluation tells how serious that threat is. This turns prophylaxis
("what is my opponent's idea?") into an engine fact instead of a guess.

Not possible when the side to move is in check (passing would leave the
king in check), so ``find_threat`` returns None then.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import chess

from .analysis import CandidateMove, Score, _build_candidate, parse_fen
from .judgement import win_chance
from .stockfish import StockfishEngine

THREAT_DEPTH = 16            # a shallower search is enough to see the idea and keeps it to a second or two
SERIOUS_THREAT_CHANCE = 10   # win-chance points the opponent gains if we ignore the idea (same as "?!")


@dataclass(frozen=True)
class Threat:
    """The opponent's best move if the side to move passed."""

    by: str                 # "White" or "Black": the opponent of the side to move
    move: CandidateMove     # the threat move, its score and line, played on the null-move board
    current: Score          # the real evaluation (best move for the side to move)
    lost_chance: float      # win-chance points the side to move would lose by ignoring it
    is_check: bool
    is_capture: bool

    @property
    def serious(self) -> bool:
        return self.lost_chance >= SERIOUS_THREAT_CHANCE

    @property
    def kind(self) -> str:
        if self.move.score.mate is not None and (self.move.score.mate > 0) == (self.by == "White"):
            return "mate threat"
        if self.serious:
            return "threat"
        return "plan"  # nothing urgent: the opponent's most useful improving move

    def to_dict(self) -> dict[str, Any]:
        return {
            "by": self.by,
            "kind": self.kind,
            "san": self.move.san,
            "uci": self.move.uci,
            "line_san": self.move.pv_san[:6],
            "score": self.move.score.to_dict(),
            "current": self.current.to_dict(),
            "lost_chance": round(self.lost_chance, 1),
            "serious": self.serious,
            "is_check": self.is_check,
            "is_capture": self.is_capture,
        }


def null_move_board(board: chess.Board) -> chess.Board | None:
    """The same position with the other side to move, or None if that is impossible."""
    if board.is_check():
        return None
    passed = board.copy(stack=False)
    passed.push(chess.Move.null())
    passed = chess.Board(passed.fen())  # drop the null move from the history: UCI engines cannot receive it
    if passed.is_game_over() or not passed.is_valid():
        return None
    return passed


def find_threat(
    fen: str,
    current: Score,
    engine: StockfishEngine,
    depth: int = THREAT_DEPTH,
) -> Threat | None:
    """The opponent's threat or plan in ``fen``; ``current`` is the real evaluation of the position."""
    board = parse_fen(fen)
    passed = null_move_board(board)
    if passed is None:
        return None
    infos = engine.search(passed, depth, 1)
    move = _build_candidate(passed, infos[0], rank=0)
    first = chess.Move.from_uci(move.uci)
    mover = board.turn
    lost = max(0.0, win_chance(current, mover) - win_chance(move.score, mover))
    return Threat(
        by="White" if passed.turn == chess.WHITE else "Black",
        move=move,
        current=current,
        lost_chance=lost,
        is_check=passed.gives_check(first),
        is_capture=passed.is_capture(first),
    )
