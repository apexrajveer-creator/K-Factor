"""King safety: pawn shield, open lines near the king, attacked squares, castling rights."""

from __future__ import annotations

from dataclasses import dataclass

import chess

from .common import is_ahead, names, rel_rank


@dataclass(frozen=True)
class KingSafety:
    square: str
    placement: str                  # "kingside", "queenside", "centre", plus "(advanced)" off the back two ranks
    castling_rights: str
    pawn_shield: list[str]          # own pawns 1-2 ranks in front, on the king's and adjacent files
    files_without_own_pawn: list[str]  # king's and adjacent files with no own pawn at all
    attacked_squares_near_king: int
    in_check: bool


def castling_rights(board: chess.Board, color: chess.Color) -> str:
    k = board.has_kingside_castling_rights(color)
    q = board.has_queenside_castling_rights(color)
    if k and q:
        return "kingside and queenside"
    if k:
        return "kingside only"
    if q:
        return "queenside only"
    return "none"


def placement(king: chess.Square, color: chess.Color) -> str:
    file = chess.square_file(king)
    wing = "kingside" if file >= 5 else "queenside" if file <= 2 else "centre"
    return wing if rel_rank(king, color) <= 1 else f"{wing} (advanced)"


def analyse_king(board: chess.Board, color: chess.Color) -> KingSafety:
    king = board.king(color)
    assert king is not None, "validated positions always have both kings"
    kf, kr = chess.square_file(king), chess.square_rank(king)
    files = [f for f in (kf - 1, kf, kf + 1) if 0 <= f <= 7]

    shield, no_pawn_files = [], []
    own_pawns = board.pieces(chess.PAWN, color)
    for f in files:
        on_file = [p for p in own_pawns if chess.square_file(p) == f]
        if not on_file:
            no_pawn_files.append(chess.FILE_NAMES[f])
        for p in on_file:
            pr = chess.square_rank(p)
            if is_ahead(pr, kr, color) and abs(pr - kr) <= 2:
                shield.append(p)

    attacked = sum(1 for sq in chess.SquareSet(chess.BB_KING_ATTACKS[king]) if board.is_attacked_by(not color, sq))
    return KingSafety(
        square=chess.square_name(king),
        placement=placement(king, color),
        castling_rights=castling_rights(board, color),
        pawn_shield=names(shield),
        files_without_own_pawn=no_pawn_files,
        attacked_squares_near_king=attacked,
        in_check=board.turn == color and board.is_check(),
    )
