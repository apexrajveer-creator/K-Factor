"""The coach's thinking order, filled with facts: Recognise -> Evaluate -> Opponent -> Principles -> Direction.

Every label here comes from a fixed rule over the board, the engine numbers
and the null-move threat, and each one carries the reason it was given, so
the coach can say *why* a position is "defensive" or "critical" instead of
asserting it. The principle checklists are short reminders written for this
app; which one is shown depends on the position type.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import chess

from chess_engine import PositionAnalysis, Score, win_chance
from chess_engine.judgement import INACCURACY, ONLY_MOVE_GAP
from chess_engine.threat import Threat

from .common import COLOR_NAMES
from .concepts import Concept
from .profile import PositionProfile

NON_PAWN = {chess.QUEEN: 9, chess.ROOK: 5, chess.BISHOP: 3, chess.KNIGHT: 3}
CLEAR_EDGE_CP = 70      # "clearly better" in the verdict wording
DECIDED_CP = 300        # beyond this the game is usually decided; complexity matters less

PRINCIPLES: dict[str, tuple[str, list[str]]] = {
    "defence": ("Defending (in this order of search; urgent tactics always come first)", [
        "Counterattack: is there a threat more urgent than the opponent's?",
        "Exchange the opponent's most dangerous attacking pieces.",
        "Look for a perpetual check.",
        "Look for a fortress or a stalemate resource.",
        "Only then defend passively: bring pieces back and cover the weak points.",
    ]),
    "middlegame": ("Middlegame checklist", [
        "King safety of both sides: weakened squares, open files and diagonals towards each king.",
        "Sacrifices, tactical and positional.",
        "Loose or undefended pieces and pawns that can be attacked with gain of time.",
        "The centre: control it when attacking; strike at it when defending against a wing attack.",
        "Piece placement: bishops on open diagonals, knights on outposts, rooks on open files; trade bad pieces for good ones.",
        "Pawn structure: weaknesses, majorities and the available pawn breaks.",
        "Improve the worst-placed piece.",
        "Prophylaxis: what does the opponent want, and can it be prevented while improving?",
    ]),
    "strategic": ("Strategic position: four questions", [
        "Evaluate: which advantages are static (lasting) and which dynamic (temporary)? What should be kept, what changed?",
        "What is the opponent's plan, and what are the pros and cons of their best move?",
        "Consider every pawn move and pawn break, and who the resulting structure helps.",
        "Find the best square for each piece and a route to it.",
    ]),
    "minor_endgame": ("Minor-piece endgame", [
        "Plan the king's route and the squares it must reach.",
        "Create passed pawns far apart, so one defender cannot stop both.",
        "Consider giving a piece for several pawns if they become unstoppable.",
        "Aim for zugzwang: restrict the opponent until every move worsens their position.",
    ]),
    "pawn_endgame": ("Pawn endgame", [
        "Count the king routes: opposition, key squares and corresponding squares decide.",
        "Create a passed pawn far from the other pawns to drag the enemy king away.",
        "Count tempi exactly in pawn races (the rule of the square).",
        "Keep spare pawn moves for zugzwang.",
    ]),
    "endgame": ("Endgame", [
        "Activate the king.",
        "Create and push passed pawns; rooks belong behind passed pawns.",
        "Restrict the opponent's king and pieces; use prophylaxis.",
        "Attack a second weakness when one alone can be defended.",
    ]),
    "calculation": ("Complex position: calculation decides", [
        "General principles are not enough here: work through checks, captures and threats for both sides.",
        "Compare the positions at the end of each line, not the first move.",
    ]),
}


@dataclass(frozen=True)
class PositionType:
    key: str            # positional | attacking | defensive | endgame | complex | critical
    label: str
    side: str | None    # who it applies to, if one side
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {"key": self.key, "label": self.label, "side": self.side, "reason": self.reason}

    @property
    def text(self) -> str:
        who = f" for {self.side}" if self.side else ""
        return f"{self.label}{who} - {self.reason}"


@dataclass(frozen=True)
class Assessment:
    phase: str
    types: list[PositionType]
    direction: str                  # ahead | behind | equal (for the side to move)
    direction_text: str
    principles_key: str
    static: list[str] = field(default_factory=list)
    dynamic: list[str] = field(default_factory=list)
    threat: Threat | None = None

    @property
    def principles_title(self) -> str:
        return PRINCIPLES[self.principles_key][0]

    @property
    def principles(self) -> list[str]:
        return PRINCIPLES[self.principles_key][1]

    def to_dict(self) -> dict[str, Any]:
        return {
            "phase": self.phase,
            "types": [t.to_dict() for t in self.types],
            "direction": self.direction,
            "direction_text": self.direction_text,
            "principles_title": self.principles_title,
            "principles": self.principles,
            "static": self.static,
            "dynamic": self.dynamic,
            "threat": self.threat.to_dict() if self.threat else None,
        }

    def to_prompt_lines(self) -> list[str]:
        lines = [f"Phase: {self.phase}"]
        lines += [f"Position type: {t.text}" for t in self.types]
        lines.append("(Each feature names the side that HAS it. Bad bishop, loose piece, king in the centre, back-rank "
                     "weakness, backward and isolated pawns are weaknesses of that side; the others are assets.)")
        lines.append("Static (lasting) features: " + ("; ".join(self.static) if self.static else "none detected"))
        lines.append("Dynamic (temporary) features: " + ("; ".join(self.dynamic) if self.dynamic else "none detected"))
        if self.threat is None:
            lines.append("Opponent's idea: not computed (side to move is in check or no search was run).")
        else:
            t = self.threat
            line = " ".join(t.move.pv_san[:6])
            if t.kind == "plan":
                lines.append(f"Opponent's idea: no serious threat. If the side to move passed, {t.by}'s most useful move "
                             f"would be {t.move.san} (line: {line}; eval {t.move.score.text} instead of {t.current.text}).")
            else:
                lines.append(f"Opponent's idea: {t.by} threatens {t.move.san} ({t.kind}; line: {line}). If ignored, the "
                             f"eval would be {t.move.score.text} instead of {t.current.text}.")
        lines.append(f"Direction of play for the side to move: {self.direction_text}")
        lines.append(f"Principles to apply - {self.principles_title}:")
        lines += [f"  - {p}" for p in self.principles]
        return lines


def _non_pawn(board: chess.Board, color: chess.Color) -> int:
    return sum(len(board.pieces(pt, color)) * v for pt, v in NON_PAWN.items())


def game_phase(board: chess.Board) -> str:
    white, black = _non_pawn(board, chess.WHITE), _non_pawn(board, chess.BLACK)
    queens = board.pieces(chess.QUEEN, chess.WHITE) | board.pieces(chess.QUEEN, chess.BLACK)
    if (not queens and white <= 13 and black <= 13) or (white <= 12 and black <= 12):
        return "endgame"
    home = [chess.B1, chess.C1, chess.F1, chess.G1, chess.B8, chess.C8, chess.F8, chess.G8]
    undeveloped = sum(1 for sq in home if (p := board.piece_at(sq)) and p.piece_type in (chess.KNIGHT, chess.BISHOP))
    if board.fullmove_number <= 12 and undeveloped >= 4:
        return "opening"
    return "middlegame"


def _cp_for(score: Score, color: chess.Color) -> int:
    s = score.for_side(color)
    if s.mate is not None:
        return 10_000 if s.mate > 0 else -10_000
    return s.cp or 0


def _forcing_plies(board: chess.Board, line_uci: list[str], plies: int = 4) -> int:
    replay = board.copy(stack=False)
    count = 0
    for uci in line_uci[:plies]:
        move = chess.Move.from_uci(uci)
        if replay.is_capture(move) or replay.gives_check(move):
            count += 1
        replay.push(move)
    return count


def _king_exposed(profile: PositionProfile, color: chess.Color, concepts: list[Concept]) -> str | None:
    """A reason the king of ``color`` is a target, or None."""
    king = profile.white.king if color == chess.WHITE else profile.black.king
    name = COLOR_NAMES[color]
    if any(c.term == "king_in_centre" and c.side == name for c in concepts):
        return f"{name}'s king is still in the centre"
    if king.attacked_squares_near_king >= 3:
        return f"{king.attacked_squares_near_king} squares next to {name}'s king are attacked"
    if len(king.files_without_own_pawn) >= 2 and "advanced" not in king.placement:
        return f"{name}'s king has open files near it ({', '.join(king.files_without_own_pawn)})"
    return None


def assess_position(
    analysis: PositionAnalysis,
    profile: PositionProfile,
    threat: Threat | None = None,
) -> Assessment:
    """Classify the position and pick the principles, from the engine result, the profile and the threat."""
    board = analysis.board
    mover = board.turn
    opponent = not mover
    me, them = COLOR_NAMES[mover], COLOR_NAMES[opponent]
    best = analysis.candidates[0]
    cp = _cp_for(best.score, mover)
    concepts = profile.concepts
    phase = game_phase(board)
    types: list[PositionType] = []

    # 1. Recognise
    if phase == "endgame":
        white, black = _non_pawn(board, chess.WHITE), _non_pawn(board, chess.BLACK)
        heavy = any(board.pieces(pt, c) for pt in (chess.ROOK, chess.QUEEN) for c in (chess.WHITE, chess.BLACK))
        if white == black == 0:
            label, reason = "Pawn endgame", "only kings and pawns are left"
        elif not heavy:
            label, reason = "Minor-piece endgame", "only bishops and knights besides the pawns"
        else:
            label, reason = "Endgame", f"little material left ({white} v {black} points of pieces)"
        types.append(PositionType("endgame", label, None, reason))

    if threat is not None and threat.kind == "mate threat":
        types.append(PositionType("defensive", "Defensive position", me, f"{them} threatens mate with {threat.move.san}"))
    elif cp <= -CLEAR_EDGE_CP:
        types.append(PositionType("defensive", "Defensive position", me, f"the evaluation is {best.score.text} against {me}"))
    elif cp >= CLEAR_EDGE_CP:
        types.append(PositionType("defensive", "Defensive position", them, f"the evaluation is {best.score.text} against {them}"))

    if phase != "endgame":
        if any(c.term == "opposite_side_castling" for c in concepts):
            types.append(PositionType("attacking", "Attacking position", None,
                                      "opposite-side castling: both sides can storm the other king"))
        else:
            for attacker in (mover, opponent):
                reason = _king_exposed(profile, not attacker, concepts)
                has_queen = bool(board.pieces(chess.QUEEN, attacker))
                if reason and has_queen and _cp_for(best.score, attacker) >= -30:
                    types.append(PositionType("attacking", "Attacking position", COLOR_NAMES[attacker], reason))

    forcing = _forcing_plies(board, best.pv_uci)
    if forcing >= 2 and abs(cp) < DECIDED_CP:
        types.append(PositionType("complex", "Complex position", None,
                                  f"{forcing} of the first 4 half-moves of the main line are checks or captures"))

    if len(analysis.candidates) > 1:
        gap = win_chance(best.score, mover) - win_chance(analysis.candidates[1].score, mover)
        if gap >= INACCURACY:
            what = "only move" if gap >= ONLY_MOVE_GAP else "important decision"
            types.append(PositionType("critical", "Critical position", me,
                                      f"{what}: the next-best move {analysis.candidates[1].san} "
                                      f"lowers the winning chances by {gap:.0f}%"))

    if not any(t.key in ("attacking", "complex") for t in types) and phase != "endgame":
        reason = "no forcing play in the main line: long-term factors decide"
        if threat is not None and threat.serious and threat.kind != "mate threat":
            reason += f", once {threat.by}'s threat {threat.move.san} is dealt with"
        types.insert(0, PositionType("positional", "Positional (strategic) position", None, reason))

    # 2. Evaluate: static against dynamic
    static = [c.text for c in concepts if c.kind == "static"]
    dynamic = [c.text for c in concepts if c.kind == "dynamic"]
    for note in profile.material.imbalances:
        static.append(note)

    # 4. Principles for this type
    defending = any(t.key == "defensive" and t.side == me for t in types)
    keys = {t.key for t in types}
    if defending:
        principles = "defence"
    elif "endgame" in keys:
        label = next(t.label for t in types if t.key == "endgame")
        principles = {"Pawn endgame": "pawn_endgame", "Minor-piece endgame": "minor_endgame"}.get(label, "endgame")
    elif "complex" in keys:
        principles = "calculation"
    elif "positional" in keys:
        principles = "strategic"
    else:
        principles = "middlegame"

    # 5. Direction of play
    if cp >= CLEAR_EDGE_CP:
        direction = "ahead"
        text = (f"{me} is better ({best.score.text}): play safely, take away counterplay, and trade pieces "
                "when the advantage is lasting rather than temporary.")
    elif cp <= -CLEAR_EDGE_CP:
        direction = "behind"
        text = (f"{me} is worse ({best.score.text}): look for activity, counterplay and practical complications; "
                "avoid exchanges that let the opponent consolidate.")
    else:
        direction = "equal"
        text = (f"the position is balanced ({best.score.text}): look for favourable imbalances, improve the pieces "
                "and try to create weaknesses.")
    return Assessment(phase, types, direction, text, principles, static, dynamic, threat)

