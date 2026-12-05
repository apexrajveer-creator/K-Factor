"""Strategic concepts and the vocabulary list.

Each detector looks for one well-known strategic pattern using fixed rules.
The coach may only use the advanced terms that a detector actually found, so
the language gets more expert without the model inventing structures that are
not on the board.
"""

from __future__ import annotations

from dataclasses import dataclass

import chess

from .common import COLOR_NAMES, rel_rank
from .pawn_structure import is_passed


@dataclass(frozen=True)
class Term:
    name: str
    definition: str


# Advanced terms first (found by the detectors below), then basic terms the
# profile already reports. Definitions are short and written for this app.
VOCABULARY: dict[str, Term] = {
    "hanging_pawns": Term("hanging pawns",
        "Two side-by-side pawns on the c- and d-files with no friendly pawns on the neighbouring files. "
        "They control key central squares and can advance, but they cannot be defended by other pawns."),
    "carlsbad": Term("Carlsbad structure",
        "The pawn structure with White's d4 pawn facing Black's c6 and d5 pawns after an exchange on d5 "
        "(or the mirror image). Typical plans: the minority attack on the queenside, or a central e4 break."),
    "minority_attack": Term("minority attack",
        "Advancing two pawns against three on one wing (usually b4-b5 against a7, b7, c6) to create a weak, "
        "backward or isolated pawn in the opponent's camp."),
    "pawn_majority": Term("pawn majority",
        "More pawns than the opponent on one wing. Advancing it can create a passed pawn, especially in the endgame."),
    "protected_passed_pawn": Term("protected passed pawn",
        "A passed pawn defended by another pawn. The opponent cannot win it with the king alone and must keep "
        "a piece watching it."),
    "space_advantage": Term("space advantage",
        "More squares controlled in the opponent's half of the board, mainly by advanced pawns. It gives the "
        "pieces more room to manoeuvre; the cramped side usually seeks exchanges or pawn breaks."),
    "weak_colour_complex": Term("weak colour complex",
        "A group of squares of one colour that the side can no longer control, because its bishop of that "
        "colour is gone and its pawns stand on the other colour. Enemy pieces can settle on those squares."),
    "bad_bishop": Term("bad bishop",
        "A bishop hemmed in by its own pawns fixed on squares of its colour. It defends those pawns but has "
        "little scope."),
    "good_knight_vs_bad_bishop": Term("good knight against bad bishop",
        "A minor-piece imbalance where a knight on strong squares faces a bishop restricted by its own pawns; "
        "a classic long-term advantage."),
    "opposite_side_castling": Term("opposite-side castling",
        "The kings are on different wings, so each side can storm the other king with pawns without "
        "weakening its own king. Speed and the initiative decide."),
    "open_file_control": Term("control of an open file",
        "Only one side has a rook or queen on a file with no pawns, so it can use the file to invade the "
        "seventh or eighth rank."),
    "isolated_queen_pawn": Term("isolated queen's pawn (IQP)",
        "A d-pawn with no friendly pawns on the c- or e-files. It gives space and active piece play, and the "
        "square in front of it is a natural blockade square for the opponent."),
    "outpost": Term("outpost",
        "A square in or near the opponent's half, defended by a pawn, that no enemy pawn can attack. Ideal for a knight."),
    "backward_pawn": Term("backward pawn",
        "A pawn whose neighbours have advanced past it, so it cannot be defended by pawns and the square in "
        "front of it is weak."),
    "passed_pawn": Term("passed pawn",
        "A pawn with no enemy pawns in front of it on its own or neighbouring files."),
    "bishop_pair": Term("bishop pair",
        "Having both bishops against bishop and knight or two knights; strongest in open positions."),
    "opposite_coloured_bishops": Term("opposite-coloured bishops",
        "Each side has one bishop and they move on different colours. Drawish in endgames, but in the "
        "middlegame they favour the attacker, since neither bishop can contest the other's squares."),
    # -- more detected features (from the owner's keyword list, checked mechanically) --
    "connected_passed_pawns": Term("connected passed pawns",
        "Two passed pawns on neighbouring files. They protect each other as they advance and are often "
        "stronger than a piece in the endgame."),
    "outside_passed_pawn": Term("outside passed pawn",
        "A passed pawn on a wing far from the other pawns. It drags the enemy king away, so the other side's "
        "pawns fall."),
    "locked_centre": Term("locked centre",
        "The d- and e-pawns are blocked head to head. Play moves to the wings, usually with pawn storms aimed "
        "where one's pawn chain points."),
    "open_centre": Term("open centre",
        "Few or no pawns on the d- and e-files. Piece activity, development and king safety matter most."),
    "development_lead": Term("lead in development",
        "More pieces developed and the king safer than the opponent's. A temporary advantage: it must be used "
        "quickly, usually by opening lines, before the opponent catches up."),
    "king_in_centre": Term("king in the centre",
        "A king still on its central files with open or half-open central lines in front of it, while the "
        "enemy queen is on the board."),
    "rook_on_seventh": Term("rook on the seventh rank",
        "A rook on the opponent's second rank, attacking pawns from the side and confining the enemy king."),
    "doubled_rooks": Term("doubled rooks",
        "Two rooks on the same open or half-open file, supporting each other to break through on it."),
    "fianchetto": Term("fianchettoed bishop",
        "A bishop developed on b2/g2 (b7/g7) behind a pawn moved one square, aiming down the long diagonal."),
    "knight_on_rim": Term("knight on the rim",
        "A knight on the a- or h-file, where it controls few squares; it often needs a route back to the centre."),
    "back_rank_weakness": Term("back-rank weakness",
        "A king on its back rank with no escape square, while the opponent still has a rook or queen: a check "
        "on the back rank may be mate."),
    "loose_piece": Term("loose piece",
        "A piece that no other piece defends. Loose pieces are the usual targets of forks and double attacks."),
    # -- idea terms: the coach may use these whenever the engine lines support them --
    "prophylaxis": Term("prophylaxis",
        "A move that prevents the opponent's plan before it starts, instead of pursuing your own."),
    "pawn_break": Term("pawn break",
        "A pawn advance that challenges an enemy pawn to open lines for the pieces."),
    "initiative": Term("initiative",
        "The ability to make threats that the opponent must answer, dictating the course of the game."),
    "zwischenzug": Term("zwischenzug",
        "An in-between move: instead of the expected recapture or reply, a stronger move (often a check or "
        "threat) is inserted first."),
    "worst_placed_piece": Term("worst-placed piece",
        "The piece doing least for its side. Improving it is often the best plan when nothing is urgent."),
    "two_weaknesses": Term("principle of two weaknesses",
        "One weakness can usually be defended; attacking a second one, far from the first, overstretches the defence."),
    "counterplay": Term("counterplay",
        "Active threats by the side under pressure that force the opponent to react instead of pressing on."),
    "compensation": Term("compensation",
        "Advantages such as activity, initiative or king attack that make up for missing material."),
    "static_advantage": Term("static advantage",
        "A lasting plus (better structure, weak enemy squares, a better minor piece) that does not need "
        "immediate action."),
    "dynamic_advantage": Term("dynamic advantage",
        "A temporary plus (development, initiative, active pieces, an exposed enemy king) that must be used "
        "before it disappears."),
    "blockade": Term("blockade",
        "Putting a piece, ideally a knight, on the square in front of an enemy passed or isolated pawn to stop it."),
    "overprotection": Term("overprotection",
        "Defending a key square or point more times than it is attacked, so the defending pieces stay free."),
    "simplification": Term("simplification",
        "Exchanging pieces to reach a position that is easier to play, usually when ahead."),
}

# Terms the coach may use freely because they describe ideas, not board structures.
GENERAL_TERMS = ["prophylaxis", "pawn_break", "initiative", "zwischenzug", "worst_placed_piece", "two_weaknesses",
                 "counterplay", "compensation", "static_advantage", "dynamic_advantage", "blockade",
                 "overprotection", "simplification"]

# Detected terms that describe temporary, activity-based features; the rest are long-term (static).
DYNAMIC_TERMS = {"opposite_side_castling", "open_file_control", "development_lead", "king_in_centre",
                 "rook_on_seventh", "doubled_rooks", "knight_on_rim", "back_rank_weakness", "loose_piece"}


def term_kind(key: str) -> str:
    """'idea' for free idea terms, 'dynamic' for temporary features, 'static' for lasting ones."""
    if key in GENERAL_TERMS:
        return "idea"
    return "dynamic" if key in DYNAMIC_TERMS else "static"


@dataclass(frozen=True)
class Concept:
    term: str          # key in VOCABULARY
    side: str | None   # "White", "Black" or None for the whole position
    detail: str

    @property
    def name(self) -> str:
        return VOCABULARY[self.term].name

    @property
    def text(self) -> str:
        who = f"{self.side}: " if self.side else ""
        return f"{who}{self.name} ({self.detail})" if self.detail else f"{who}{self.name}"

    @property
    def kind(self) -> str:
        return term_kind(self.term)

    def to_dict(self) -> dict[str, str | None]:
        return {"term": self.term, "name": self.name, "side": self.side, "detail": self.detail,
                "text": self.text, "definition": VOCABULARY[self.term].definition, "kind": self.kind}


def _pawn_on(board: chess.Board, color: chess.Color, file: int) -> list[chess.Square]:
    return [sq for sq in board.pieces(chess.PAWN, color) if chess.square_file(sq) == file]


def _files_with_pawns(board: chess.Board, color: chess.Color) -> set[int]:
    return {chess.square_file(sq) for sq in board.pieces(chess.PAWN, color)}


def hanging_pawns(board: chess.Board, color: chess.Color) -> list[Concept]:
    files = _files_with_pawns(board, color)
    if 1 in files or 4 in files:  # b- or e-pawn present: not hanging
        return []
    for c in _pawn_on(board, color, 2):
        for d in _pawn_on(board, color, 3):
            if chess.square_rank(c) == chess.square_rank(d) and 3 <= rel_rank(c, color) <= 4:
                return [Concept("hanging_pawns", COLOR_NAMES[color], f"{chess.square_name(c)}, {chess.square_name(d)}")]
    return []


def carlsbad(board: chess.Board) -> list[Concept]:
    """White d4 against Black c- and d5-pawns, White without a c-pawn and Black without an e-pawn (or the mirror)."""
    found = []
    for color, own_d, their_d in ((chess.WHITE, chess.D4, chess.D5), (chess.BLACK, chess.D5, chess.D4)):
        them = not color
        own_d_pawn = board.piece_at(own_d) == chess.Piece(chess.PAWN, color)
        their_d_pawn = board.piece_at(their_d) == chess.Piece(chess.PAWN, them)
        if not (own_d_pawn and their_d_pawn):
            continue
        if _pawn_on(board, color, 2) or _pawn_on(board, them, 4) or not _pawn_on(board, them, 2):
            continue
        attacker = COLOR_NAMES[color]
        found.append(Concept("carlsbad", None, f"{attacker} can play the minority attack with the a- and b-pawns"))
        own_queenside = len([sq for sq in board.pieces(chess.PAWN, color) if chess.square_file(sq) <= 1])
        their_queenside = len([sq for sq in board.pieces(chess.PAWN, them) if chess.square_file(sq) <= 2])
        if own_queenside == 2 and their_queenside == 3:
            b_pawns = _pawn_on(board, color, 1)
            if b_pawns and rel_rank(b_pawns[0], color) >= 3:
                found.append(Concept("minority_attack", attacker, f"b-pawn on {chess.square_name(b_pawns[0])}"))
    return found


def pawn_majorities(board: chess.Board) -> list[Concept]:
    found = []
    for wing, files in (("queenside", range(0, 4)), ("kingside", range(4, 8))):
        counts = {c: sum(len(_pawn_on(board, c, f)) for f in files) for c in (chess.WHITE, chess.BLACK)}
        for color in (chess.WHITE, chess.BLACK):
            if counts[color] > counts[not color]:
                found.append(Concept("pawn_majority", COLOR_NAMES[color], f"{wing}, {counts[color]} v {counts[not color]}"))
    return found


def protected_passed_pawns(board: chess.Board, color: chess.Color) -> list[Concept]:
    own = board.pieces(chess.PAWN, color)
    squares = [chess.square_name(sq) for sq in sorted(own)
               if is_passed(board, sq, color) and board.attackers(color, sq) & own]
    return [Concept("protected_passed_pawn", COLOR_NAMES[color], ", ".join(squares))] if squares else []


def space_count(board: chess.Board, color: chess.Color) -> int:
    """Squares in the opponent's half attacked by own pawns, plus own pawns that stand there."""
    attacked = chess.SquareSet()
    advanced = 0
    for sq in board.pieces(chess.PAWN, color):
        if rel_rank(sq, color) >= 4:
            advanced += 1
        attacked |= board.attacks(sq)
    in_their_half = [sq for sq in attacked if rel_rank(sq, color) >= 4]
    return len(in_their_half) + advanced


def space_advantage(board: chess.Board) -> list[Concept]:
    white, black = space_count(board, chess.WHITE), space_count(board, chess.BLACK)
    if abs(white - black) >= 4:
        side = chess.WHITE if white > black else chess.BLACK
        return [Concept("space_advantage", COLOR_NAMES[side], f"space count {max(white, black)} v {min(white, black)}")]
    return []


def _bishop_colours(board: chess.Board, color: chess.Color) -> set[str]:
    return {"light" if chess.BB_SQUARES[sq] & chess.BB_LIGHT_SQUARES else "dark" for sq in board.pieces(chess.BISHOP, color)}


def weak_colour_complex(board: chess.Board, color: chess.Color) -> list[Concept]:
    pawns = board.pieces(chess.PAWN, color)
    if len(pawns) < 4:
        return []
    own, theirs = _bishop_colours(board, color), _bishop_colours(board, not color)
    found = []
    for shade, other_mask in (("dark", chess.BB_LIGHT_SQUARES), ("light", chess.BB_DARK_SQUARES)):
        on_other = len(pawns & chess.SquareSet(other_mask))
        if shade not in own and shade in theirs and on_other * 3 >= len(pawns) * 2:
            found.append(Concept("weak_colour_complex", COLOR_NAMES[color],
                                 f"{shade} squares; {on_other} of {len(pawns)} pawns on {'light' if shade == 'dark' else 'dark'} squares"))
    return found


def _is_fixed(board: chess.Board, pawn: chess.Square, color: chess.Color) -> bool:
    """A pawn is fixed when an enemy pawn stands directly in front of it."""
    ahead = pawn + (8 if color == chess.WHITE else -8)
    return 0 <= ahead < 64 and board.piece_at(ahead) == chess.Piece(chess.PAWN, not color)


def bad_bishops(board: chess.Board, color: chess.Color) -> list[Concept]:
    """A bishop whose central pawns (c-f files) stand on its colour, at least one of them fixed and in front of it."""
    pawns = board.pieces(chess.PAWN, color)
    found = []
    for sq in board.pieces(chess.BISHOP, color):
        mask = chess.SquareSet(chess.BB_LIGHT_SQUARES if chess.BB_SQUARES[sq] & chess.BB_LIGHT_SQUARES else chess.BB_DARK_SQUARES)
        same = pawns & mask
        central = [p for p in same if 2 <= chess.square_file(p) <= 5]
        # Only pawns in front of the bishop hem it in; a bishop already outside its chain is active.
        fixed = [p for p in central if _is_fixed(board, p, color) and rel_rank(p, color) > rel_rank(sq, color)]
        if len(central) >= 2 and fixed and len(same) * 2 >= len(pawns):
            names = ", ".join(chess.square_name(p) for p in sorted(central))
            found.append(Concept("bad_bishop", COLOR_NAMES[color], f"B{chess.square_name(sq)} blocked by own pawns on {names}"))
    return found


def good_knight_vs_bad_bishop(board: chess.Board, bad: list[Concept]) -> list[Concept]:
    found = []
    for color in (chess.WHITE, chess.BLACK):
        them = not color
        knights_only = board.pieces(chess.KNIGHT, color) and not board.pieces(chess.BISHOP, color)
        bishop_only = len(board.pieces(chess.BISHOP, them)) == 1 and not board.pieces(chess.KNIGHT, them)
        if knights_only and bishop_only and any(c.side == COLOR_NAMES[them] for c in bad):
            found.append(Concept("good_knight_vs_bad_bishop", COLOR_NAMES[color], ""))
    return found


def opposite_side_castling(board: chess.Board) -> list[Concept]:
    def wing(color: chess.Color) -> str | None:
        king = board.king(color)
        if king is None or rel_rank(king, color) > 1:
            return None
        file = chess.square_file(king)
        return "queenside" if file <= 2 else "kingside" if file >= 5 else None

    white, black = wing(chess.WHITE), wing(chess.BLACK)
    if white and black and white != black:
        return [Concept("opposite_side_castling", None, f"White king {white}, Black king {black}")]
    return []


def open_file_control(board: chess.Board) -> list[Concept]:
    found = []
    for f in range(8):
        mask = chess.BB_FILES[f]
        if board.pieces_mask(chess.PAWN, chess.WHITE) & mask or board.pieces_mask(chess.PAWN, chess.BLACK) & mask:
            continue
        heavy = {c: (board.pieces_mask(chess.ROOK, c) | board.pieces_mask(chess.QUEEN, c)) & mask for c in (chess.WHITE, chess.BLACK)}
        for color in (chess.WHITE, chess.BLACK):
            if heavy[color] and not heavy[not color]:
                found.append(Concept("open_file_control", COLOR_NAMES[color], f"{chess.FILE_NAMES[f]}-file"))
    return found


def _passed(board: chess.Board, color: chess.Color) -> list[chess.Square]:
    return [sq for sq in board.pieces(chess.PAWN, color) if is_passed(board, sq, color)]


def passed_pawn_groups(board: chess.Board, color: chess.Color) -> list[Concept]:
    """Connected passed pawns (neighbouring files) and outside passed pawns (far from all enemy pawns)."""
    found = []
    passed = _passed(board, color)
    files = sorted({chess.square_file(sq) for sq in passed})
    pairs = [(a, b) for a, b in zip(files, files[1:]) if b == a + 1]
    if pairs:
        names_ = [chess.square_name(sq) for sq in sorted(passed) if any(chess.square_file(sq) in p for p in pairs)]
        found.append(Concept("connected_passed_pawns", COLOR_NAMES[color], ", ".join(names_)))
    enemy_files = _files_with_pawns(board, not color)
    if enemy_files:
        for sq in passed:
            f = chess.square_file(sq)
            if (f <= 1 or f >= 6) and min(abs(f - e) for e in enemy_files) >= 3:
                found.append(Concept("outside_passed_pawn", COLOR_NAMES[color], chess.square_name(sq)))
    return found


def centre_type(board: chess.Board) -> list[Concept]:
    """Locked centre (d- and e-pawns blocked head to head) or open centre (at most one pawn on the d- and e-files)."""
    central = [sq for sq in board.pieces(chess.PAWN, chess.WHITE) | board.pieces(chess.PAWN, chess.BLACK)
               if chess.square_file(sq) in (3, 4)]
    if len(central) <= 1:
        return [Concept("open_centre", None, "no pawns on the d- and e-files" if not central
                        else f"only one pawn on the d- and e-files ({chess.square_name(central[0])})")]
    rams = []
    for f in (3, 4):
        for sq in board.pieces(chess.PAWN, chess.WHITE):
            if chess.square_file(sq) == f and sq + 8 < 64 and board.piece_at(sq + 8) == chess.Piece(chess.PAWN, chess.BLACK):
                rams.append(f"{chess.square_name(sq)}/{chess.square_name(sq + 8)}")
    if len(rams) >= 2:
        return [Concept("locked_centre", None, ", ".join(rams))]
    return []


def _developed(board: chess.Board, color: chess.Color) -> int:
    """Minor pieces off their starting squares, plus one for a castled king."""
    home = {chess.WHITE: (chess.B1, chess.C1, chess.F1, chess.G1), chess.BLACK: (chess.B8, chess.C8, chess.F8, chess.G8)}[color]
    minors = board.pieces(chess.KNIGHT, color) | board.pieces(chess.BISHOP, color)
    developed = sum(1 for sq in minors if sq not in home)
    king = board.king(color)
    castled = king is not None and rel_rank(king, color) == 0 and chess.square_file(king) in (1, 2, 6, 7)
    return developed + (1 if castled else 0)


def development_lead(board: chess.Board) -> list[Concept]:
    """Only meaningful early in the game, with queens on: a difference of two or more developing steps."""
    if board.fullmove_number > 20 or not (board.pieces(chess.QUEEN, chess.WHITE) or board.pieces(chess.QUEEN, chess.BLACK)):
        return []
    w, b = _developed(board, chess.WHITE), _developed(board, chess.BLACK)
    if abs(w - b) >= 2:
        side = chess.WHITE if w > b else chess.BLACK
        return [Concept("development_lead", COLOR_NAMES[side], f"{max(w, b)} developing steps v {min(w, b)}")]
    return []


def king_in_centre(board: chess.Board, color: chess.Color) -> list[Concept]:
    """King on c-f files of its back two ranks, without castling rights or after move 12, enemy queen on,
    and the d- or e-file without an own pawn."""
    king = board.king(color)
    if king is None or not 2 <= chess.square_file(king) <= 5 or rel_rank(king, color) > 1:
        return []
    if not board.pieces(chess.QUEEN, not color):
        return []
    can_castle = board.has_castling_rights(color)
    if can_castle and board.fullmove_number <= 12:
        return []
    open_files = [chess.FILE_NAMES[f] for f in (3, 4) if not _pawn_on(board, color, f)]
    if not open_files:
        return []
    return [Concept("king_in_centre", COLOR_NAMES[color],
                    f"K{chess.square_name(king)}, no own pawn on the {' and '.join(f + '-file' for f in open_files)}")]


def rooks_on_seventh(board: chess.Board, color: chess.Color) -> list[Concept]:
    """Rook on the opponent's second rank, with enemy pawns there or the enemy king on its back rank."""
    found = []
    enemy_king = board.king(not color)
    for sq in board.pieces(chess.ROOK, color):
        if rel_rank(sq, color) != 6:
            continue
        rank = chess.square_rank(sq)
        pawns_there = [p for p in board.pieces(chess.PAWN, not color) if chess.square_rank(p) == rank]
        king_cut = enemy_king is not None and rel_rank(enemy_king, color) == 7
        if pawns_there or king_cut:
            found.append(Concept("rook_on_seventh", COLOR_NAMES[color], f"R{chess.square_name(sq)}"))
    return found


def doubled_rooks(board: chess.Board, color: chess.Color) -> list[Concept]:
    """Two rooks on the same file without an own pawn, nothing between them."""
    rooks = list(board.pieces(chess.ROOK, color))
    for i, a in enumerate(rooks):
        for b in rooks[i + 1:]:
            f = chess.square_file(a)
            if f != chess.square_file(b) or _pawn_on(board, color, f):
                continue
            between = chess.SquareSet(chess.between(a, b))
            if not any(board.piece_at(sq) for sq in between):
                return [Concept("doubled_rooks", COLOR_NAMES[color], f"{chess.FILE_NAMES[f]}-file")]
    return []


def fianchettos(board: chess.Board, color: chess.Color) -> list[Concept]:
    found = []
    for bishop_sq, pawn_sq in ((chess.B2, chess.B3), (chess.G2, chess.G3)):
        b, p = (bishop_sq, pawn_sq) if color == chess.WHITE else (chess.square_mirror(bishop_sq), chess.square_mirror(pawn_sq))
        if board.piece_at(b) == chess.Piece(chess.BISHOP, color) and board.piece_at(p) == chess.Piece(chess.PAWN, color):
            found.append(Concept("fianchetto", COLOR_NAMES[color], f"B{chess.square_name(b)}"))
    return found


def knights_on_rim(board: chess.Board, color: chess.Color) -> list[Concept]:
    squares = [chess.square_name(sq) for sq in sorted(board.pieces(chess.KNIGHT, color)) if chess.square_file(sq) in (0, 7)]
    return [Concept("knight_on_rim", COLOR_NAMES[color], ", ".join("N" + s for s in squares))] if squares else []


def back_rank_weakness(board: chess.Board, color: chess.Color) -> list[Concept]:
    """King on the back rank, every square on the rank in front of it blocked by own pieces, enemy rook or queen
    on the board, and no own rook or queen on the back rank to cover it. (Squares beside the king on the back
    rank do not help: a check along the rank reaches them too.)"""
    king = board.king(color)
    if king is None or rel_rank(king, color) != 0:
        return []
    them = not color
    if not (board.pieces(chess.ROOK, them) or board.pieces(chess.QUEEN, them)):
        return []
    forward = 8 if color == chess.WHITE else -8
    kf = chess.square_file(king)
    front = [king + forward + d for d in (-1, 0, 1) if 0 <= kf + d <= 7]
    if not all((pc := board.piece_at(sq)) is not None and pc.color == color for sq in front):
        return []
    back_rank = chess.SquareSet(chess.BB_RANK_1 if color == chess.WHITE else chess.BB_RANK_8)
    defenders = (board.pieces(chess.ROOK, color) | board.pieces(chess.QUEEN, color)) & back_rank
    if defenders:
        return []
    return [Concept("back_rank_weakness", COLOR_NAMES[color], f"K{chess.square_name(king)} has no escape square")]


def loose_pieces(board: chess.Board, color: chess.Color) -> list[Concept]:
    """Knights, bishops and rooks beyond their own second rank that no own piece defends.

    Pieces still at home are left out (rooks in the corners are undefended at the start, which says nothing).
    """
    loose = []
    for pt in (chess.KNIGHT, chess.BISHOP, chess.ROOK):
        for sq in board.pieces(pt, color):
            if rel_rank(sq, color) >= 2 and not board.attackers(color, sq):
                loose.append(chess.piece_symbol(pt).upper() + chess.square_name(sq))
    return [Concept("loose_piece", COLOR_NAMES[color], ", ".join(loose))] if loose else []


def detect_concepts(board: chess.Board) -> list[Concept]:
    """All strategic concepts found in ``board``, whole-position ones first."""
    found: list[Concept] = []
    found += carlsbad(board)
    found += centre_type(board)
    found += development_lead(board)
    found += opposite_side_castling(board)
    found += space_advantage(board)
    found += pawn_majorities(board)
    found += open_file_control(board)
    bad: list[Concept] = []
    for color in (chess.WHITE, chess.BLACK):
        found += hanging_pawns(board, color)
        found += protected_passed_pawns(board, color)
        found += passed_pawn_groups(board, color)
        found += weak_colour_complex(board, color)
        found += king_in_centre(board, color)
        found += back_rank_weakness(board, color)
        found += rooks_on_seventh(board, color)
        found += doubled_rooks(board, color)
        found += fianchettos(board, color)
        found += knights_on_rim(board, color)
        found += loose_pieces(board, color)
        bad += bad_bishops(board, color)
    found += bad
    found += good_knight_vs_bad_bishop(board, bad)
    return found
