"""Small board helpers shared by the feature extractors."""

from __future__ import annotations

import chess

COLOR_NAMES = {chess.WHITE: "White", chess.BLACK: "Black"}


def rel_rank(square: chess.Square, color: chess.Color) -> int:
    """Rank counted from ``color``'s own side: 0 = its back rank, 7 = the far rank."""
    rank = chess.square_rank(square)
    return rank if color == chess.WHITE else 7 - rank


def is_ahead(rank_a: int, rank_b: int, color: chess.Color) -> bool:
    """True if rank_a is further up the board than rank_b, from ``color``'s view."""
    return rank_a > rank_b if color == chess.WHITE else rank_a < rank_b


def pawn_squares(board: chess.Board, color: chess.Color) -> list[chess.Square]:
    return list(board.pieces(chess.PAWN, color))


def can_ever_be_attacked_by_pawn(board: chess.Board, square: chess.Square, by: chess.Color) -> bool:
    """Could a ``by`` pawn ever attack ``square`` by advancing?

    True if a ``by`` pawn stands on an adjacent file behind the square (from
    ``by``'s view). Blockades are ignored, so this errs towards "yes".
    """
    file, rank = chess.square_file(square), chess.square_rank(square)
    for pawn in board.pieces(chess.PAWN, by):
        if abs(chess.square_file(pawn) - file) == 1 and is_ahead(rank, chess.square_rank(pawn), by):
            return True
    return False


def names(squares: list[chess.Square]) -> list[str]:
    return [chess.square_name(sq) for sq in sorted(squares)]
