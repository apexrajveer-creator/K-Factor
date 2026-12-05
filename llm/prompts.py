"""Prompt construction. Only verified facts go in; the model is told not to add any.

Two kinds of request:
- a full position explanation (fixed sections, 400-700 words), and
- an answer to "Why this move?" / "Why not that move?" (short, focused).

Both are written for one of three rating levels, which changes the language,
never the facts.
"""

from __future__ import annotations

from dataclasses import dataclass

import chess

from chess_engine import PositionAnalysis, Score, evaluation_symbol, verdict
from chess_engine.compare import LineMaterial, MoveComparison
from positional_analysis import GENERAL_TERMS, VOCABULARY, Assessment, profile_changes, profile_position

PIECE_ORDER = [chess.KING, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN]
PIECE_VALUES = {chess.QUEEN: 9, chess.ROOK: 5, chess.BISHOP: 3, chess.KNIGHT: 3, chess.PAWN: 1}
PROMPT_PV_PLIES = 10  # long engine lines confuse small models; give the first 10 half-moves


@dataclass(frozen=True)
class Level:
    label: str
    reader: str
    style: str


LEVELS: dict[str, Level] = {
    "club": Level(
        "Club", "a club player rated about 1200-1600",
        "Define each technical term in a few plain words the first time you use it. Focus on the one or two "
        "main ideas, concrete threats and simple plans. Quote only short lines.",
    ),
    "advanced": Level(
        "Advanced", "a tournament player rated about 1700-2000",
        "Use standard chess terminology. Briefly define only the less common terms (those in the detected "
        "concepts). Explain the plans behind the moves and how the pawn structure guides them.",
    ),
    "expert": Level(
        "Expert", "an expert or master rated 2100 or more",
        "Use precise technical vocabulary without defining it, and never explain basic principles (development, "
        "centre control, castling, piece value). Be dense and concrete: name the critical squares, the pawn breaks "
        "and piece manoeuvres the engine lines show, how one advantage is transformed into another, and exactly "
        "why the alternatives fall short, citing the evaluation gaps. Prefer specific claims backed by the lines "
        "over general advice.",
    ),
}
DEFAULT_LEVEL = "expert"

_ADVANCED_TERMS = ", ".join(t.name for k, t in VOCABULARY.items() if k not in GENERAL_TERMS)
_GENERAL_TERMS = ", ".join(VOCABULARY[k].name for k in GENERAL_TERMS)

FACT_RULES = f"""Follow these rules strictly:

1. Never invent moves, variations or evaluations. Only mention moves that appear in the supplied
   engine lines, written exactly as given (SAN).
2. Evaluations are in pawns from WHITE's point of view: positive favours White, negative favours Black.
   "#N" means White mates in N; "#-N" means Black mates in N. Never mix up the two sides.
3. Small differences (under about 0.30) mean the moves are close in value; do not call such
   alternatives mistakes. Move symbols (!!, !, ?!, ?, ??) and position symbols (=, ±, +−) were computed
   from the engine numbers; use them as given and never assign your own.
4. Only make claims about squares, pieces and pawns you can confirm from the piece list. If you are
   unsure about an idea, leave it out. Short and accurate beats long and speculative.
5. The positional features and concepts are facts, not verdicts: say why they matter in THIS position.
   Structural terms ({_ADVANCED_TERMS}) may only be used when they appear under "Concept:" in the facts.
   Idea terms ({_GENERAL_TERMS}) may be used whenever the engine lines show them.
   Check the king square and castling rights before discussing castling: castling rights "none" with the
   king on the kingside or queenside means that side has already castled.
6. Never place a piece on a square it is not on, and never move a piece from a square it is not on.
   Plans that need moves absent from the engine lines must be called long-term ideas.
7. Do not copy whole engine lines. Quote at most the first few moves of a line when it helps.
8. Explain WHY moves work (plans, piece improvement, pawn breaks, threats) rather than restating them.
9. When an "Assessment" section is given, think in its order: recognise the position type, weigh the static
   against the dynamic features, state the opponent's idea, apply the listed principles, then the direction of
   play. Use the position types, the opponent's idea and the direction exactly as given; do not invent others.
   Name which listed principle the best move follows, citing the engine line as the proof."""


def system_prompt(level: str = DEFAULT_LEVEL) -> str:
    """System prompt for a full position explanation."""
    lv = LEVELS.get(level, LEVELS[DEFAULT_LEVEL])
    return f"""You are a strong chess coach explaining a position to {lv.reader}.

You are given verified facts: the piece placement, material, mechanically detected positional features and
strategic concepts, an assessment (position type, static and dynamic features, the opponent's idea from an
engine search, principles and direction of play), and Stockfish's top candidate moves with evaluations, move
symbols and principal variations.

Style for this reader: {lv.style}

{FACT_RULES}
10. Write in Markdown with exactly these headings, in this order:
   ## Position type
   ## Evaluation: static and dynamic factors
   ## The opponent's idea
   ## Candidate moves
   ## Best continuation
   ## Direction of play
   ## Key lesson
11. Total length 450-750 words. Write nothing after "## Key lesson" and add no other headings.
12. Before saying a move does or does not defend something, check it against the piece list: a queen or rook
    defends along an empty file or rank, a bishop along an empty diagonal."""


def question_system_prompt(level: str = DEFAULT_LEVEL) -> str:
    """System prompt for answering "Why this move?" / "Why not that move?"."""
    lv = LEVELS.get(level, LEVELS[DEFAULT_LEVEL])
    return f"""You are a strong chess coach answering a question about one move, for {lv.reader}.

You are given verified facts: the position, Stockfish's top moves, and a comparison of the asked move with
the engine's best move - evaluations, the opponent's best reply, material along each line and what each
move changes in the position.

Style for this reader: {lv.style}

{FACT_RULES}
10. If the asked move is within 0.30 of the best move, say plainly that both are good and explain the
   difference in character, not a flaw. If it is worse, the opponent's best reply in the engine line is the
   concrete reason: explain what that reply exploits. If the asked move ignores the opponent's idea from the
   assessment, say so.
11. Write in Markdown with exactly these headings, in this order:
   ## Short answer
   ## The concrete reason
   ## What changes in the position
   ## Takeaway
12. Total length 150-350 words."""


SYSTEM_PROMPT = system_prompt("advanced")  # kept for callers that do not pick a level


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


def material_line(board: chess.Board) -> str:
    white, black = _material(board, chess.WHITE), _material(board, chess.BLACK)
    if white == black:
        summary = "material is level"
    else:
        ahead = "White" if white > black else "Black"
        summary = f"{ahead} is ahead by {abs(white - black)} point(s) of material"
    return f"Material (Q=9, R=5, B=N=3, P=1 points): White {white}, Black {black}; {summary}"


def _short_line(board: chess.Board, pv_uci: list[str], plies: int = PROMPT_PV_PLIES) -> str:
    moves = [chess.Move.from_uci(u) for u in pv_uci[:plies]]
    return board.variation_san(moves)


def _gap(best: Score, other: Score, color: chess.Color) -> str:
    """How much worse ``other`` is than ``best`` for the side to move, in pawns."""
    if best.cp is None or other.cp is None:
        return "n/a (mate scores)"
    gap = (best.for_side(color).cp or 0) - (other.for_side(color).cp or 0)
    return f"{gap / 100:.2f}"


def _position_facts(board: chess.Board, fen: str) -> list[str]:
    mover = "White" if board.turn == chess.WHITE else "Black"
    return [
        f"FEN: {fen}",
        f"Side to move: {mover}" + (" (in check)" if board.is_check() else ""),
        f"Move number: {board.fullmove_number}",
        f"White pieces: {_piece_list(board, chess.WHITE)}",
        f"Black pieces: {_piece_list(board, chess.BLACK)}",
        material_line(board),
        "",
        "Positional features and concepts (mechanical, not verdicts; '—' means none):",
        *profile_position(board).to_prompt_lines(),
    ]


def _candidate_lines(analysis: PositionAnalysis) -> list[str]:
    board = analysis.board
    mover = "White" if board.turn == chess.WHITE else "Black"
    data = analysis.to_dict()
    best = analysis.candidates[0].score
    lines = [
        f"Stockfish analysis ({analysis.engine}, depth {analysis.depth_reached}):",
        f"Verdict from the best move's evaluation: {verdict(best)} (symbol {evaluation_symbol(best)}).",
    ]
    for c, item in zip(analysis.candidates, data["candidates"]):
        gap = "best move" if c.rank == 1 else f"{_gap(best, c.score, board.turn)} pawns worse than the best move for {mover}"
        symbol = item["judgement"]["symbol"]
        mark = f" {symbol}" if symbol else ""
        lines.append(f"{c.rank}. {c.san}{mark}  eval {c.score.text}  ({gap}; {item['judgement']['label']})")
        lines.append(f"   line: {_short_line(board, c.pv_uci)}")
    return lines


def _assessment_lines(assessment: Assessment | None) -> list[str]:
    if assessment is None:
        return []
    return ["", "Assessment (rules over the board and engine numbers, not opinions):", *assessment.to_prompt_lines()]


def build_position_prompt(analysis: PositionAnalysis, assessment: Assessment | None = None) -> str:
    """Assemble the user message describing one analysed position."""
    board = analysis.board
    mover = "White" if board.turn == chess.WHITE else "Black"
    lines = _position_facts(board, analysis.fen) + _assessment_lines(assessment) + [""] + _candidate_lines(analysis)
    lines += ["", f"Explain this position and the candidate moves for {mover}."]
    return "\n".join(lines)


def _material_text(m: LineMaterial, mover: str) -> str:
    if m.change == 0:
        return f"material balance unchanged after {m.plies} half-moves"
    direction = "gains" if m.change > 0 else "loses"
    return f"{mover} {direction} {abs(m.change)} point(s) of material over the first {m.plies} half-moves"


def build_move_question_prompt(
    analysis: PositionAnalysis,
    comparison: MoveComparison,
    kind: str,
    question: str | None = None,
    assessment: Assessment | None = None,
) -> str:
    """Assemble the user message for "Why this move?" (``kind="why"``) or "Why not that move?" (``kind="why_not"``)."""
    board = analysis.board
    mover = "White" if board.turn == chess.WHITE else "Black"
    move, best, j = comparison.move, comparison.best, comparison.judgement
    lines = _position_facts(board, analysis.fen) + _assessment_lines(assessment) + [""] + _candidate_lines(analysis) + [""]

    if kind == "why_not":
        lines.append(f"QUESTION: Why not {move.san}? (the player considered {move.san} instead of the engine's choice)")
    else:
        lines.append(f"QUESTION: Why {move.san}? What does this move achieve, and why is it preferred to the alternatives?")

    mark = f" {j.symbol}" if j.symbol else ""
    if comparison.is_best:
        lines.append(f"Asked move: {move.san}{mark}, eval {move.score.text} - this is the engine's best move ({j.label}).")
    else:
        gap = "n/a (mate scores)" if comparison.gap_pawns is None else f"{comparison.gap_pawns:.2f}"
        lines.append(f"Asked move: {move.san}{mark}, eval {move.score.text} - {gap} pawns worse for {mover} than "
                     f"the best move {best.san} ({best.score.text}); judged: {j.label}.")
    lines.append(f"Engine line after {move.san}: {_short_line(board, move.pv_uci)}")
    if comparison.refutation_san:
        lines.append(f"Opponent's best reply to {move.san}: {comparison.refutation_san[0]}")
    lines.append(f"Material along that line: {_material_text(comparison.move_material, mover)}.")
    changes = profile_changes(board, chess.Move.from_uci(move.uci))
    lines.append(f"What {move.san} changes in the position: " + ("; ".join(changes) if changes else "no listed feature changes"))

    if not comparison.is_best:
        lines.append("")
        lines.append(f"Best move {best.san}, eval {best.score.text}. Line: {_short_line(board, best.pv_uci)}")
        lines.append(f"Material along that line: {_material_text(comparison.best_material, mover)}.")
        best_changes = profile_changes(board, chess.Move.from_uci(best.uci))
        lines.append(f"What {best.san} changes in the position: "
                     + ("; ".join(best_changes) if best_changes else "no listed feature changes"))

    if question:
        lines += ["", f"The player adds: \"{question.strip()[:400]}\" - answer it using only the facts above."]
    return "\n".join(lines)
