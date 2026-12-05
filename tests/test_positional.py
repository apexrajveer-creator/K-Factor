"""Phase 3: mechanical positional features on hand-checked positions."""

import chess

from positional_analysis import profile_position
from positional_analysis.king_safety import analyse_king
from positional_analysis.material import imbalances
from positional_analysis.pawn_structure import analyse_pawns
from positional_analysis.piece_activity import analyse_activity, analyse_files

# Classic IQP middlegame: White d4 isolated, Black blockade square d5.
IQP = "r1bq1rk1/pp2bppp/2n1pn2/8/3P4/2NB1N2/PP3PPP/R1BQ1RK1 w - - 0 10"


def board(fen: str) -> chess.Board:
    return chess.Board(fen)


# -- pawns --------------------------------------------------------------------
def test_iqp_detected() -> None:
    white = analyse_pawns(board(IQP), chess.WHITE)
    assert white.isolated_queen_pawn == "d4"
    assert white.isolated == ["d4"]
    assert white.islands == 3
    black = analyse_pawns(board(IQP), chess.BLACK)
    assert black.isolated_queen_pawn is None and black.isolated == []
    assert black.islands == 2


def test_doubled_isolated_and_only_front_pawn_passed() -> None:
    p = analyse_pawns(board("4k3/8/8/8/8/2P5/2P5/4K3 w - - 0 1"), chess.WHITE)
    assert p.doubled == ["c2", "c3"]
    assert p.isolated == ["c2", "c3"]
    assert p.passed == ["c3"]


def test_passed_pawn_and_guarded_file() -> None:
    assert analyse_pawns(board("4k3/8/8/3P4/8/8/8/4K3 w - - 0 1"), chess.WHITE).passed == ["d5"]
    # a black pawn on e7 can capture on d6, so d5 is not passed
    assert analyse_pawns(board("4k3/4p3/8/3P4/8/8/8/4K3 w - - 0 1"), chess.WHITE).passed == []


def test_backward_pawn() -> None:
    # Black d6/e5 against White c4/e4: d6 cannot be supported and d5 is covered.
    b = board("4k3/8/3p4/4p3/2P1P3/8/8/4K3 w - - 0 1")
    black = analyse_pawns(b, chess.BLACK)
    assert black.backward == ["d6"]
    assert black.isolated == []


def test_majorities() -> None:
    p = analyse_pawns(board("4k3/pp6/8/8/8/8/PPP5/4K3 w - - 0 1"), chess.WHITE)
    assert (p.queenside_pawns, p.kingside_pawns) == (3, 0)


# -- files and pieces -----------------------------------------------------------
def test_files_in_iqp() -> None:
    f = analyse_files(board(IQP))
    assert f.open == ["c"]
    assert f.semi_open_white == ["e"]   # no White e-pawn, Black has e6
    assert f.semi_open_black == ["d"]


def test_black_outpost_on_d5_in_iqp() -> None:
    b = board(IQP)
    files = analyse_files(b)
    black = analyse_activity(b, chess.BLACK, files)
    assert "d5" in black.outposts
    white = analyse_activity(b, chess.WHITE, files)
    assert "d5" not in white.outposts


def test_outpost_reports_occupying_knight() -> None:
    b = board("4k3/8/2p5/3N4/4P3/8/8/4K3 w - - 0 1")  # Nd5 guarded by e4; c6 pawn hits d5 so NOT an outpost
    assert analyse_activity(b, chess.WHITE, analyse_files(b)).outposts == ["f5"]  # d5 excluded, f5 is one
    b = board("4k3/8/8/3N4/4P3/8/8/4K3 w - - 0 1")
    assert "d5 (Nd5)" in analyse_activity(b, chess.WHITE, analyse_files(b)).outposts


def test_rook_on_open_file() -> None:
    b = board("4k3/pp3ppp/8/8/8/8/PP3PPP/2R1K3 w - - 0 1")
    assert analyse_activity(b, chess.WHITE, analyse_files(b)).heavy_pieces_on_files == ["Rc1 (open c-file)"]


def test_bishop_pawn_colour_count() -> None:
    b = board("4k3/8/8/8/8/3B4/PP3PPP/4K3 w - - 0 1")  # d3 is light; a2 c... light: b... count
    text = analyse_activity(b, chess.WHITE, analyse_files(b)).bishops[0]
    light_pawns = sum(1 for sq in b.pieces(chess.PAWN, chess.WHITE) if chess.BB_SQUARES[sq] & chess.BB_LIGHT_SQUARES)
    assert text == f"Bd3: light-squared, {light_pawns} of 5 own pawns on light squares"


def test_restricted_knight_but_not_on_start_square() -> None:
    b = board("4k3/8/8/8/8/8/8/N3K2N w - - 0 1")  # Na1 is not a start square, Nh1 is not either
    restricted = analyse_activity(b, chess.WHITE, analyse_files(b)).restricted_minor_pieces
    assert restricted == ["Na1 (2 squares)", "Nh1 (2 squares)"]
    start = board(chess.STARTING_FEN)
    assert analyse_activity(start, chess.WHITE, analyse_files(start)).restricted_minor_pieces == []


# -- king -----------------------------------------------------------------------
def test_king_shield_and_missing_pawn() -> None:
    k = analyse_king(board("6k1/5ppp/8/8/8/8/5P1P/6K1 w - - 0 1"), chess.WHITE)
    assert k.square == "g1"
    assert k.pawn_shield == ["f2", "h2"]
    assert k.files_without_own_pawn == ["g"]
    assert k.castling_rights == "none"


def test_castling_rights_reported() -> None:
    k = analyse_king(board(chess.STARTING_FEN), chess.BLACK)
    assert k.castling_rights == "kingside and queenside"


def test_attacked_squares_near_king() -> None:
    k = analyse_king(board("6k1/8/8/8/8/8/8/R5K1 b - - 0 1"), chess.BLACK)  # Ra1 not near; 0
    assert k.attacked_squares_near_king == 0
    k = analyse_king(board("6k1/R7/8/8/8/8/8/6K1 b - - 0 1"), chess.BLACK)  # rook on 7th: f7 g7 h7
    assert k.attacked_squares_near_king == 3


# -- material -------------------------------------------------------------------
def test_material_imbalances() -> None:
    assert "White has the bishop pair" in imbalances(board("4k1n1/8/8/8/8/8/8/2B1KB2 w - - 0 1"))
    assert "White has the exchange (a rook against a minor piece)" in imbalances(
        board("4kb2/8/8/8/8/8/8/R3K3 w - - 0 1"))
    notes = imbalances(board("4k3/ppp5/8/8/8/8/8/2B1K3 w - - 0 1"))
    assert "White has an extra minor piece; Black has 3 pawns for it" in notes
    assert "opposite-coloured bishops" in imbalances(board("2b1k3/8/8/8/8/8/8/2B1K3 w - - 0 1"))
    assert "White has a queen against Black's 2 rooks" in imbalances(board("r3k2r/8/8/8/8/8/8/3QK3 w - - 0 1"))


# -- profile --------------------------------------------------------------------
def test_profile_rows_and_prompt_lines() -> None:
    p = profile_position(board(IQP))
    rows = {r["label"]: r for r in p.rows()}
    assert rows["Isolated queen's pawn"]["white"] == "d4"
    assert rows["Isolated queen's pawn"]["black"] == "—"
    assert rows["Points (Q9 R5 B3 N3 P1)"]["white"] == "37"
    assert "Open files: c-file" in p.notes()
    assert any(line.startswith("Pawns | Isolated queen's pawn: White d4") for line in p.to_prompt_lines())
    assert p.to_dict()["white"]["pawns"]["isolated_queen_pawn"] == "d4"


def test_king_placement() -> None:
    assert analyse_king(board(IQP), chess.WHITE).placement == "kingside"
    assert analyse_king(board(chess.STARTING_FEN), chess.BLACK).placement == "centre"
    assert analyse_king(board("8/8/8/8/2K5/8/8/4k3 w - - 0 1"), chess.WHITE).placement == "queenside (advanced)"
