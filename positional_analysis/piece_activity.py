"""Files, outposts, weak squares, bishops and restricted pieces."""

from __future__ import annotations

from dataclasses import dataclass

import chess

from .common import can_ever_be_attacked_by_pawn, rel_rank

START_SQUARES = {
    chess.WHITE: {chess.B1, chess.G1, chess.C1, chess.F1},
    chess.BLACK: {chess.B8, chess.G8, chess.C8, chess.F8},
}


@dataclass(frozen=True)
class Files:
    open: list[str]             # no pawns at all
    semi_open_white: list[str]  # no White pawn, at least one Black pawn
    semi_open_black: list[str]


@dataclass(frozen=True)
class Activity:
    heavy_pieces_on_files: list[str]  # e.g. "Rc1 (open c-file)"
    outposts: list[str]               # e.g. "d5", "e5 (Ne5)"
    weak_squares: list[str]
    bishops: list[str]                # e.g. "Bd3: light-squared, 2 of 6 own pawns on light squares"
    restricted_minor_pieces: list[str]


def analyse_files(board: chess.Board) -> Files:
    open_, semi_w, semi_b = [], [], []
    for f in range(8):
        mask = chess.BB_FILES[f]
        white = bool(board.pieces_mask(chess.PAWN, chess.WHITE) & mask)
        black = bool(board.pieces_mask(chess.PAWN, chess.BLACK) & mask)
        name = chess.FILE_NAMES[f]
        if not white and not black:
            open_.append(name)
        elif not white:
            semi_w.append(name)
        elif not black:
            semi_b.append(name)
    return Files(open_, semi_w, semi_b)


def _file_label(board: chess.Board, files: Files, file_index: int, color: chess.Color) -> str | None:
    name = chess.FILE_NAMES[file_index]
    if name in files.open:
        return f"open {name}-file"
    semi = files.semi_open_white if color == chess.WHITE else files.semi_open_black
    return f"semi-open {name}-file" if name in semi else None


def _piece_name(board: chess.Board, square: chess.Square) -> str:
    piece = board.piece_at(square)
    assert piece is not None
    return piece.symbol().upper() + chess.square_name(square)


def outposts(board: chess.Board, color: chess.Color) -> list[str]:
    """Squares on ranks 4-6 (from ``color``'s side) protected by an own pawn that no enemy pawn can ever attack."""
    result = []
    own_pawns = board.pieces(chess.PAWN, color)
    for sq in chess.SQUARES:
        if not 3 <= rel_rank(sq, color) <= 5:
            continue
        piece = board.piece_at(sq)
        if piece and piece.piece_type == chess.PAWN:
            continue
        if not board.attackers(color, sq) & own_pawns:
            continue
        if can_ever_be_attacked_by_pawn(board, sq, not color):
            continue
        name = chess.square_name(sq)
        if piece and piece.color == color and piece.piece_type in (chess.KNIGHT, chess.BISHOP):
            name += f" ({_piece_name(board, sq)})"
        result.append(name)
    return result


def weak_squares(board: chess.Board, color: chess.Color) -> list[str]:
    """Central squares (c-f files) on ``color``'s 3rd and 4th ranks that no own pawn can ever defend."""
    result = []
    for sq in chess.SQUARES:
        if not 2 <= chess.square_file(sq) <= 5 or not 2 <= rel_rank(sq, color) <= 3:
            continue
        piece = board.piece_at(sq)
        if piece and piece.piece_type == chess.PAWN and piece.color == color:
            continue
        if not can_ever_be_attacked_by_pawn(board, sq, color):
            result.append(chess.square_name(sq))
    return result


def bishops(board: chess.Board, color: chess.Color) -> list[str]:
    pawns = board.pieces(chess.PAWN, color)
    result = []
    for sq in board.pieces(chess.BISHOP, color):
        light = bool(chess.BB_SQUARES[sq] & chess.BB_LIGHT_SQUARES)
        mask = chess.BB_LIGHT_SQUARES if light else chess.BB_DARK_SQUARES
        same = len(pawns & chess.SquareSet(mask))
        shade = "light" if light else "dark"
        result.append(f"B{chess.square_name(sq)}: {shade}-squared, {same} of {len(pawns)} own pawns on {shade} squares")
    return result


def mobility(board: chess.Board, square: chess.Square) -> int:
    """Squares the piece attacks that are not occupied by its own side (pins ignored)."""
    piece = board.piece_at(square)
    assert piece is not None
    return len(board.attacks(square) & ~chess.SquareSet(board.occupied_co[piece.color]))


def analyse_activity(board: chess.Board, color: chess.Color, files: Files) -> Activity:
    heavy = []
    for piece_type in (chess.ROOK, chess.QUEEN):
        for sq in board.pieces(piece_type, color):
            label = _file_label(board, files, chess.square_file(sq), color)
            if label:
                heavy.append(f"{_piece_name(board, sq)} ({label})")
    restricted = [
        f"{_piece_name(board, sq)} ({mobility(board, sq)} squares)"
        for pt in (chess.KNIGHT, chess.BISHOP)
        for sq in board.pieces(pt, color)
        if sq not in START_SQUARES[color] and mobility(board, sq) <= 2
    ]
    return Activity(
        heavy_pieces_on_files=heavy,
        outposts=outposts(board, color),
        weak_squares=weak_squares(board, color),
        bishops=bishops(board, color),
        restricted_minor_pieces=restricted,
    )
