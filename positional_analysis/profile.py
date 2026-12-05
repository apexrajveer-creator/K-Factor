"""Combine all features into one ``PositionProfile``.

These are mechanical facts about the board. None of them is a verdict:
whether an isolated pawn or an open file is good or bad depends on the
whole position, and that judgement is left to the engine and the coach.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

import chess

from .concepts import Concept, VOCABULARY, detect_concepts
from .king_safety import KingSafety, analyse_king
from .material import Material, analyse_material
from .pawn_structure import PawnStructure, analyse_pawns
from .piece_activity import Activity, Files, analyse_activity, analyse_files

NONE = "—"  # em dash shown for "nothing"


@dataclass(frozen=True)
class SideProfile:
    pawns: PawnStructure
    activity: Activity
    king: KingSafety


@dataclass(frozen=True)
class PositionProfile:
    white: SideProfile
    black: SideProfile
    files: Files
    material: Material
    concepts: list[Concept] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def rows(self) -> list[dict[str, str]]:
        """Table rows {group, label, white, black} shared by the web page and the prompt."""
        w, b = self.white, self.black

        def fmt(items: list[str] | str | int | None) -> str:
            if isinstance(items, list):
                return ", ".join(items) if items else NONE
            if items is None or items == "":
                return NONE
            return str(items)

        def row(group: str, label: str, white: Any, black: Any) -> dict[str, str]:
            return {"group": group, "label": label, "white": fmt(white), "black": fmt(black)}

        semi = lambda files: [f"{f}-file" for f in files]  # noqa: E731
        return [
            row("Material", "Points (Q9 R5 B3 N3 P1)", self.material.white_points, self.material.black_points),
            row("Pawns", "Isolated", w.pawns.isolated, b.pawns.isolated),
            row("Pawns", "Isolated queen's pawn", w.pawns.isolated_queen_pawn, b.pawns.isolated_queen_pawn),
            row("Pawns", "Doubled", w.pawns.doubled, b.pawns.doubled),
            row("Pawns", "Backward", w.pawns.backward, b.pawns.backward),
            row("Pawns", "Passed", w.pawns.passed, b.pawns.passed),
            row("Pawns", "Pawn islands", w.pawns.islands, b.pawns.islands),
            row("Pawns", "Queenside / kingside pawns",
                f"{w.pawns.queenside_pawns} / {w.pawns.kingside_pawns}",
                f"{b.pawns.queenside_pawns} / {b.pawns.kingside_pawns}"),
            row("Files", "Semi-open files (no own pawn)", semi(self.files.semi_open_white), semi(self.files.semi_open_black)),
            row("Files", "Rooks / queens on open or semi-open files",
                w.activity.heavy_pieces_on_files, b.activity.heavy_pieces_on_files),
            row("Pieces", "Outposts (pawn-protected, safe from enemy pawns)", w.activity.outposts, b.activity.outposts),
            row("Pieces", "Weak squares in own camp (c-f files)", w.activity.weak_squares, b.activity.weak_squares),
            row("Pieces", "Bishops", w.activity.bishops, b.activity.bishops),
            row("Pieces", "Restricted minor pieces", w.activity.restricted_minor_pieces, b.activity.restricted_minor_pieces),
            row("King", "King square", w.king.square, b.king.square),
            row("King", "King placement", w.king.placement, b.king.placement),
            row("King", "Castling rights", w.king.castling_rights, b.king.castling_rights),
            row("King", "Pawn shield", w.king.pawn_shield, b.king.pawn_shield),
            row("King", "Files near king without own pawn",
                semi(w.king.files_without_own_pawn), semi(b.king.files_without_own_pawn)),
            row("King", "Squares next to king attacked by opponent",
                w.king.attacked_squares_near_king, b.king.attacked_squares_near_king),
        ]

    def notes(self) -> list[str]:
        """Features that belong to the whole position rather than one side."""
        notes = list(self.material.imbalances)
        if self.files.open:
            notes.append("Open files: " + ", ".join(f"{f}-file" for f in self.files.open))
        return notes

    def to_display(self) -> dict[str, Any]:
        return {"rows": self.rows(), "notes": self.notes(), "concepts": [c.to_dict() for c in self.concepts]}

    def to_prompt_lines(self) -> list[str]:
        lines = [f"{r['group']} | {r['label']}: White {r['white']}; Black {r['black']}" for r in self.rows()]
        lines += [f"Note: {n}" for n in self.notes()]
        for c in self.concepts:
            lines.append(f"Concept: {c.text} - {VOCABULARY[c.term].definition}")
        return lines


def profile_position(board: chess.Board) -> PositionProfile:
    files = analyse_files(board)

    def side(color: chess.Color) -> SideProfile:
        return SideProfile(
            pawns=analyse_pawns(board, color),
            activity=analyse_activity(board, color, files),
            king=analyse_king(board, color),
        )

    return PositionProfile(white=side(chess.WHITE), black=side(chess.BLACK), files=files,
                           material=analyse_material(board), concepts=detect_concepts(board))
