"""Prompt construction. Only verified facts go in; the model is told not to add any."""

from __future__ import annotations

import chess

from chess_engine import PositionAnalysis, Score

PIECE_ORDER = [chess.KING, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN]
PIECE_VALUES = {chess.QUEEN: 9, chess.ROOK: 5, chess.BISHOP: 3, chess.KNIGHT: 3, chess.PAWN: 1}
PROMPT_PV_PLIES = 10  # long engine lines confuse small models; give the first 10 half-moves

SYSTEM_PROMPT = """You are a strong chess coach explaining a position to a player rated 1800-2300.

You are given verified facts: the piece placement, material, and Stockfish's top candidate moves with
evaluations and principal variations. Your job is to explain them clearly. Follow these rules strictly:

1. Never invent moves, variations or evaluations. Only mention moves that appear in the supplied
   engine lines, written exactly as given (SAN).
2. Evaluations are in pawns from WHITE's point of view: positive favours White, negative favours Black.
   "#N" means White mates in N; "#-N" means Black mates in N. Never mix up the two sides.
3. Small differences (under about 0.30 between candidates) mean the moves are close in value;
   do not call such alternatives mistakes.
4. Only make claims about squares, pieces and pawns you can confirm from the piece list. If you are
   unsure about an idea, say so briefly or leave it out. Short and accurate beats long and speculative.
5. Do not copy whole engine lines. Quote at most the first few moves of a line when it helps.
6. Explain WHY moves work (plans, piece improvement, pawn breaks, threats) rather than restating them.
7. Write in Markdown with exactly these headings, in this order:
   ## Position overview
   ## Evaluation
   ## Candidate moves
   ## Best continuation
   ## Plans for both sides
   ## Key lesson
8. Total length 400-700 words."""


def _piece_list(board: chess.Board, color: chess.Color) -> str:
    parts: list[str] = []
    for piece_type in PIECE_ORDER:
        squares = [chess.square_name(sq) for sq in board.pieces(piece_type, color)]
        if not squares:
            continue
        if piece_type == chess.PAWN:
            parts.append("pawns " + " ".join(squares))
        else:
            letter = chess.piece_symbol(piece_type).upper()
            parts.extend(f"{letter}{sq}" for sq in squares)
    return ", ".join(parts)


def _material(board: chess.Board, color: chess.Color) -> int:
    return sum(len(board.pieces(pt, color)) * v for pt, v in PIECE_VALUES.items())


def verdict(score: Score) -> str:
    """Fixed wording for an evaluation, computed from the number alone (not by the model)."""
    if score.mate is not None:
        side = "White" if score.mate > 0 else "Black"
        return f"{side} has a forced mate in {abs(score.mate)}"
    cp = score.cp or 0
    side = "White" if cp > 0 else "Black"
    size = abs(cp)
    if size < 30:
        return "the position is roughly equal"
    if size < 70:
        return f"{side} is slightly better"
    if size < 150:
        return f"{side} is clearly better"
    return f"{side} is winning"


def material_line(board: chess.Board) -> str:
    white, black = _material(board, chess.WHITE), _material(board, chess.BLACK)
    if white == black:
        summary = "material is level"
    else:
        ahead = "White" if white > black else "Black"
        summary = f"{ahead} is ahead by {abs(white - black)} point(s) of material"
    return f"Material (Q=9, R=5, B=N=3, P=1 points): White {white}, Black {black}; {summary}"


def _short_line(board: chess.Board, pv_uci: list[str]) -> str:
    moves = [chess.Move.from_uci(u) for u in pv_uci[:PROMPT_PV_PLIES]]
    return board.variation_san(moves)


def _gap(best: Score, other: Score, color: chess.Color) -> str:
    """How much worse ``other`` is than ``best`` for the side to move, in pawns."""
    if best.cp is None or other.cp is None:
        return "n/a (mate scores)"
    gap = (best.for_side(color).cp or 0) - (other.for_side(color).cp or 0)
    return f"{gap / 100:.2f}"


def build_position_prompt(analysis: PositionAnalysis) -> str:
    """Assemble the user message describing one analysed position."""
    board = analysis.board
    mover = "White" if board.turn == chess.WHITE else "Black"

    lines = [
        f"FEN: {analysis.fen}",
        f"Side to move: {mover}" + (" (in check)" if board.is_check() else ""),
        f"Move number: {board.fullmove_number}",
        f"White pieces: {_piece_list(board, chess.WHITE)}",
        f"Black pieces: {_piece_list(board, chess.BLACK)}",
        material_line(board),
        "",
        f"Stockfish analysis ({analysis.engine}, depth {analysis.depth_reached}):",
        f"Verdict from the best move's evaluation: {verdict(analysis.candidates[0].score)}.",
    ]
    best = analysis.candidates[0].score
    for c in analysis.candidates:
        gap = "best move" if c.rank == 1 else f"{_gap(best, c.score, board.turn)} pawns worse than the best move for {mover}"
        lines.append(f"{c.rank}. {c.san}  eval {c.score.text}  ({gap})")
        lines.append(f"   line: {_short_line(board, c.pv_uci)}")
    lines += ["", f"Explain this position and the candidate moves for {mover}."]
    return "\n".join(lines)
