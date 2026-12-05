"""Move and position symbols (!!, !, ?!, ?, ??, ±, =, ...) computed from engine numbers only.

The coach never chooses these: they follow fixed rules so the same position
always gets the same symbol.

How a move is judged
--------------------
Evaluations are turned into a *winning chance* (0-100 %) with the formula
Lichess uses. Losing chances is what matters: dropping 0.5 pawns in an equal
position matters a lot, in a +8 position hardly at all.

    lost >= 30 %  ??  blunder
    lost >= 20 %  ?   mistake
    lost >= 10 %  ?!  inaccuracy

The best move gets "!" when it is the only good move (the second-best move
would lose at least 20 %), and "!!" when that only move is also a sacrifice.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import chess

from .analysis import Score

PIECE_POINTS = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}

BLUNDER, MISTAKE, INACCURACY = 30.0, 20.0, 10.0
ONLY_MOVE_GAP = 20.0
SACRIFICE_POINTS = 2  # an exchange (rook for minor piece) or more


@dataclass(frozen=True)
class Judgement:
    symbol: str          # "!!", "!", "", "?!", "?", "??"
    label: str           # "Brilliant", "Only move", "Best move", "Good move", "Inaccuracy", ...
    lost_chance: float   # winning chance lost compared with the best move, in % (0 for the best move)

    def to_dict(self) -> dict[str, Any]:
        return {"symbol": self.symbol, "label": self.label, "lost_chance": round(self.lost_chance, 1)}


def win_chance(score: Score, color: chess.Color) -> float:
    """Winning chance (0-100) for ``color``, from an engine score."""
    own = score.for_side(color)
    if own.mate is not None:
        return 100.0 if own.mate > 0 else 0.0
    cp = max(-1000, min(1000, own.cp or 0))
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


def material_balance(board: chess.Board, color: chess.Color) -> int:
    """Material points of ``color`` minus the opponent's."""
    total = 0
    for piece_type, points in PIECE_POINTS.items():
        total += points * (len(board.pieces(piece_type, color)) - len(board.pieces(piece_type, not color)))
    return total


def is_sacrifice(board: chess.Board, line_uci: list[str]) -> bool:
    """Does the first move of ``line_uci`` give up material that is not won straight back?

    Material is compared after the opponent's reply and again after our next
    move: down by an exchange or more both times means a sacrifice (a normal
    trade, where we recapture at once, does not count).
    """
    if len(line_uci) < 2:
        return False
    color = board.turn
    start = material_balance(board, color)
    replay = board.copy(stack=False)
    balances = []
    for uci in line_uci[:3]:
        move = chess.Move.from_uci(uci)
        if move not in replay.legal_moves:
            return False
        replay.push(move)
        balances.append(material_balance(replay, color))
    after_reply = balances[1]
    after_next = balances[2] if len(balances) > 2 else after_reply
    return start - after_reply >= SACRIFICE_POINTS and start - after_next >= SACRIFICE_POINTS


def judge_move(
    board: chess.Board,
    move_score: Score,
    best_score: Score,
    *,
    line_uci: list[str] | None = None,
    second_best: Score | None = None,
    is_best: bool = False,
) -> Judgement:
    """Judge one move played in ``board`` against the engine's best move.

    ``second_best`` (the next candidate's score) lets the best move earn "!"
    when nothing else comes close; ``line_uci`` (the move's engine line) is
    used to spot sacrifices for "!!".
    """
    color = board.turn
    best = win_chance(best_score, color)
    lost = max(0.0, best - win_chance(move_score, color))
    if lost >= BLUNDER:
        return Judgement("??", "Blunder", lost)
    if lost >= MISTAKE:
        return Judgement("?", "Mistake", lost)
    if lost >= INACCURACY:
        return Judgement("?!", "Inaccuracy", lost)
    if is_best and board.legal_moves.count() == 1:
        return Judgement("", "Only legal move", lost)
    if is_best and second_best is not None and best - win_chance(second_best, color) >= ONLY_MOVE_GAP:
        if line_uci and is_sacrifice(board, line_uci):
            return Judgement("!!", "Brilliant: an only move that sacrifices material", lost)
        return Judgement("!", "Only good move", lost)
    if is_best:
        return Judgement("", "Best move", lost)
    return Judgement("", "As good as the best move" if lost < 2 else "Good move", lost)


def evaluation_symbol(score: Score) -> str:
    """Standard position symbol from White's point of view (same thresholds as ``verdict``)."""
    if score.mate is not None:
        return "+−" if score.mate > 0 else "−+"
    cp = score.cp or 0
    size = abs(cp)
    if size < 30:
        return "="
    if size < 70:
        return "⩲" if cp > 0 else "⩱"   # ⩲ / ⩱
    if size < 150:
        return "±" if cp > 0 else "∓"   # ± / ∓
    return "+−" if cp > 0 else "−+"     # +− / −+
