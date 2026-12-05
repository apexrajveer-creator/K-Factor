"""Compare one move with the engine's best move: the facts behind "Why this move?" and "Why not that move?".

Everything here comes from Stockfish or from replaying its lines; nothing is
interpreted. The coach turns these facts into words.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import chess

from .analysis import CandidateMove, PositionAnalysis, analyse_move
from .judgement import INACCURACY, Judgement, judge_move, material_balance
from .stockfish import StockfishEngine

MATERIAL_PLIES = 6  # how far along a line to follow material (three moves each)


@dataclass(frozen=True)
class LineMaterial:
    """Material balance (mover's points minus the opponent's) before a line and after its first few moves."""

    before: int
    after: int
    plies: int

    @property
    def change(self) -> int:
        return self.after - self.before

    def to_dict(self) -> dict[str, Any]:
        return {"before": self.before, "after": self.after, "plies": self.plies, "change": self.change}


@dataclass(frozen=True)
class MoveComparison:
    fen: str
    move: CandidateMove              # the move asked about
    best: CandidateMove              # the engine's best move
    candidates: list[CandidateMove]  # the engine's top moves, best first
    judgement: Judgement
    is_best: bool
    gap_pawns: float | None          # how much worse than the best move for the mover (None with mate scores)
    move_material: LineMaterial
    best_material: LineMaterial
    depth: int

    @property
    def board(self) -> chess.Board:
        return chess.Board(self.fen)

    @property
    def refutation_san(self) -> list[str]:
        """The opponent's best reply and how the line goes on - only when the move is an inaccuracy or worse."""
        if self.is_best or self.judgement.lost_chance < INACCURACY:
            return []
        return self.move.pv_san[1:7]

    def to_dict(self) -> dict[str, Any]:
        return {
            "fen": self.fen,
            "move": self.move.to_dict(),
            "best": self.best.to_dict(),
            "judgement": self.judgement.to_dict(),
            "is_best": self.is_best,
            "gap_pawns": self.gap_pawns,
            "refutation_san": self.refutation_san,
            "move_material": self.move_material.to_dict(),
            "best_material": self.best_material.to_dict(),
            "depth": self.depth,
        }


def line_material(board: chess.Board, line_uci: list[str], plies: int = MATERIAL_PLIES) -> LineMaterial:
    color = board.turn
    replay = board.copy(stack=False)
    played = 0
    for uci in line_uci[:plies]:
        replay.push(chess.Move.from_uci(uci))
        played += 1
    return LineMaterial(before=material_balance(board, color), after=material_balance(replay, color), plies=played)


def _gap(best: CandidateMove, move: CandidateMove, color: chess.Color) -> float | None:
    if best.score.cp is None or move.score.cp is None:
        return None
    return round(((best.score.for_side(color).cp or 0) - (move.score.for_side(color).cp or 0)) / 100, 2)


def compare_move(
    analysis: PositionAnalysis,
    move_uci: str,
    engine: StockfishEngine | None = None,
) -> MoveComparison:
    """Compare ``move_uci`` with the best move of a finished ``analysis``.

    If the move is one of the analysed candidates its line is reused;
    otherwise Stockfish analyses that move alone at the same depth.
    """
    if analysis.status != "ok" or not analysis.candidates:
        raise ValueError("Only positions with candidate moves can be compared.")
    board = analysis.board
    best = analysis.candidates[0]
    move = next((c for c in analysis.candidates if c.uci == move_uci), None)
    if move is None:
        move = analyse_move(analysis.fen, move_uci, depth=analysis.depth_reached, engine=engine)
    is_best = move.uci == best.uci
    second = analysis.candidates[1].score if is_best and len(analysis.candidates) > 1 else None
    judgement = judge_move(board, move.score, best.score, line_uci=move.pv_uci, second_best=second, is_best=is_best)
    return MoveComparison(
        fen=analysis.fen,
        move=move,
        best=best,
        candidates=list(analysis.candidates),
        judgement=judgement,
        is_best=is_best,
        gap_pawns=None if is_best else _gap(best, move, board.turn),
        move_material=line_material(board, move.pv_uci),
        best_material=line_material(board, best.pv_uci),
        depth=analysis.depth_reached,
    )
