"""Material count and simple imbalances (bishop pair, exchange, extra piece, queen trades)."""

from __future__ import annotations

from dataclasses import dataclass

import chess

from .common import COLOR_NAMES

VALUES = {chess.QUEEN: 9, chess.ROOK: 5, chess.BISHOP: 3, chess.KNIGHT: 3, chess.PAWN: 1}
PLURAL = {chess.QUEEN: "queen", chess.ROOK: "rook", chess.BISHOP: "bishop", chess.KNIGHT: "knight", chess.PAWN: "pawn"}


@dataclass(frozen=True)
class Material:
    white_points: int
    black_points: int
    white_counts: dict[str, int]
    black_counts: dict[str, int]
    imbalances: list[str]


def _count(board: chess.Board, color: chess.Color, pt: chess.PieceType) -> int:
    return len(board.pieces(pt, color))


def _points(board: chess.Board, color: chess.Color) -> int:
    return sum(_count(board, color, pt) * v for pt, v in VALUES.items())


def _plural(n: int, pt: chess.PieceType) -> str:
    return f"{n} {PLURAL[pt]}{'s' if n != 1 else ''}"


def imbalances(board: chess.Board) -> list[str]:
    notes: list[str] = []
    c = {color: {pt: _count(board, color, pt) for pt in VALUES} for color in (chess.WHITE, chess.BLACK)}
    minors = {color: c[color][chess.BISHOP] + c[color][chess.KNIGHT] for color in c}

    for color in (chess.WHITE, chess.BLACK):
        other = not color
        me, them = COLOR_NAMES[color], COLOR_NAMES[other]
        if c[color][chess.BISHOP] >= 2 and c[other][chess.BISHOP] < 2:
            notes.append(f"{me} has the bishop pair")
        d_rook = c[color][chess.ROOK] - c[other][chess.ROOK]
        d_minor = minors[color] - minors[other]
        d_queen = c[color][chess.QUEEN] - c[other][chess.QUEEN]
        d_pawn = c[color][chess.PAWN] - c[other][chess.PAWN]
        if d_queen == 0 and d_rook == 1 and d_minor == -1:
            notes.append(f"{me} has the exchange (a rook against a minor piece)")
        if d_queen == 0 and d_rook == 0 and d_minor >= 1:
            extra = f"{me} has " + ("an extra minor piece" if d_minor == 1 else f"{d_minor} extra minor pieces")
            if d_pawn < 0:
                extra += f"; {them} has {_plural(-d_pawn, chess.PAWN)} for it"
            notes.append(extra)
        if d_queen >= 1:
            gains = [
                _plural(c[other][pt] - c[color][pt], pt)
                for pt in (chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN)
                if c[other][pt] > c[color][pt]
            ]
            notes.append(f"{me} has a queen against {them}'s " + (", ".join(gains) if gains else "nothing"))

    wb, bb = board.pieces(chess.BISHOP, chess.WHITE), board.pieces(chess.BISHOP, chess.BLACK)
    if len(wb) == 1 and len(bb) == 1:
        light = lambda s: bool(chess.BB_SQUARES[next(iter(s))] & chess.BB_LIGHT_SQUARES)  # noqa: E731
        if light(wb) != light(bb):
            notes.append("opposite-coloured bishops")
    return notes


def analyse_material(board: chess.Board) -> Material:
    def counts(color: chess.Color) -> dict[str, int]:
        return {chess.piece_symbol(pt).upper(): _count(board, color, pt) for pt in VALUES}

    return Material(
        white_points=_points(board, chess.WHITE),
        black_points=_points(board, chess.BLACK),
        white_counts=counts(chess.WHITE),
        black_counts=counts(chess.BLACK),
        imbalances=imbalances(board),
    )
