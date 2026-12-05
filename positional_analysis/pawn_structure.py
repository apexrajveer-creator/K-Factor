"""Pawn structure features: isolated, doubled, backward and passed pawns, islands, majorities."""

from __future__ import annotations

from dataclasses import dataclass

import chess

from .common import is_ahead, names, pawn_squares, rel_rank


@dataclass(frozen=True)
class PawnStructure:
    isolated: list[str]
    doubled: list[str]
    backward: list[str]
    passed: list[str]
    islands: int
    queenside_pawns: int  # files a-d
    kingside_pawns: int   # files e-h
    isolated_queen_pawn: str | None


def _files_with_pawns(pawns: list[chess.Square]) -> set[int]:
    return {chess.square_file(p) for p in pawns}


def is_isolated(square: chess.Square, own: list[chess.Square]) -> bool:
    file = chess.square_file(square)
    return not any(abs(chess.square_file(p) - file) == 1 for p in own)


def is_passed(board: chess.Board, square: chess.Square, color: chess.Color) -> bool:
    """No enemy pawn in front on this or an adjacent file, and no own pawn in front on this file."""
    file, rank = chess.square_file(square), chess.square_rank(square)
    for enemy in board.pieces(chess.PAWN, not color):
        if abs(chess.square_file(enemy) - file) <= 1 and is_ahead(chess.square_rank(enemy), rank, color):
            return False
    for own in board.pieces(chess.PAWN, color):
        if own != square and chess.square_file(own) == file and is_ahead(chess.square_rank(own), rank, color):
            return False
    return True


def is_backward(board: chess.Board, square: chess.Square, color: chess.Color, own: list[chess.Square]) -> bool:
    """Has neighbours, but none level with or behind it, and its advance square is covered by an enemy pawn."""
    if is_isolated(square, own) or rel_rank(square, color) >= 6:
        return False
    file, rank = chess.square_file(square), chess.square_rank(square)
    for p in own:
        if abs(chess.square_file(p) - file) == 1 and not is_ahead(chess.square_rank(p), rank, color):
            return False  # a neighbour can still support it
    stop = square + (8 if color == chess.WHITE else -8)
    enemy_pawns = board.pieces(chess.PAWN, not color)
    return bool(board.attackers(not color, stop) & enemy_pawns)


def count_islands(files: set[int]) -> int:
    islands, previous = 0, -2
    for f in sorted(files):
        if f != previous + 1:
            islands += 1
        previous = f
    return islands


def analyse_pawns(board: chess.Board, color: chess.Color) -> PawnStructure:
    own = pawn_squares(board, color)
    by_file: dict[int, list[chess.Square]] = {}
    for p in own:
        by_file.setdefault(chess.square_file(p), []).append(p)

    isolated = [p for p in own if is_isolated(p, own)]
    d_pawns = by_file.get(3, [])
    iqp = chess.square_name(d_pawns[0]) if len(d_pawns) == 1 and d_pawns[0] in isolated else None
    return PawnStructure(
        isolated=names(isolated),
        doubled=names([p for pawns in by_file.values() if len(pawns) > 1 for p in pawns]),
        backward=names([p for p in own if is_backward(board, p, color, own)]),
        passed=names([p for p in own if is_passed(board, p, color)]),
        islands=count_islands(_files_with_pawns(own)),
        queenside_pawns=sum(1 for p in own if chess.square_file(p) <= 3),
        kingside_pawns=sum(1 for p in own if chess.square_file(p) >= 4),
        isolated_queen_pawn=iqp,
    )
