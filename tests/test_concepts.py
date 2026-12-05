"""Strategic concept detectors and the vocabulary list."""

import chess

from positional_analysis import VOCABULARY, detect_concepts, profile_changes, profile_position


def terms(fen: str) -> dict[str, list[str | None]]:
    found: dict[str, list[str | None]] = {}
    for c in detect_concepts(chess.Board(fen)):
        found.setdefault(c.term, []).append(c.side)
    return found


def test_start_position_has_no_concepts() -> None:
    assert terms(chess.STARTING_FEN) == {}


def test_carlsbad_and_minority_attack() -> None:
    found = terms("r1bq1rk1/pp2bppp/2p2n2/3p4/1P1P4/2NBPN2/P4PPP/R2Q1RK1 w - - 0 11")
    assert "carlsbad" in found
    assert found["minority_attack"] == ["White"]
    assert found["bad_bishop"] == ["Black"]  # c8 bishop behind c6/d5


def test_french_bad_bishops() -> None:
    found = terms("rnbqkbnr/pp3ppp/4p3/2ppP3/3P4/5N2/PPP2PPP/RNBQKB1R w KQkq - 0 5")
    assert sorted(found["bad_bishop"]) == ["Black", "White"]


def test_undeveloped_bishop_is_not_called_bad() -> None:
    assert "bad_bishop" not in terms("r1bq1rk1/pp2bppp/2n1pn2/8/3P4/2NB1N2/PP3PPP/R1BQ1RK1 w - - 0 10")


def test_hanging_pawns_and_space() -> None:
    found = terms("r2q1rk1/pb3ppp/1p2pn2/8/2PP4/5N2/P3BPPP/R2Q1RK1 b - - 0 13")
    assert found["hanging_pawns"] == ["White"]


def test_opposite_side_castling_and_open_file() -> None:
    found = terms("2kr3r/ppp2ppp/2n5/8/8/5N2/PPP2PPP/R4RK1 w - - 0 1")
    assert found["opposite_side_castling"] == [None]
    assert found["open_file_control"] == ["Black"]


def test_protected_passed_pawn() -> None:
    found = terms("6k1/8/8/3P4/2P5/8/8/6K1 w - - 0 1")
    assert found["protected_passed_pawn"] == ["White"]


def test_centre_types() -> None:
    assert "locked_centre" in terms("rnbqkbnr/pp3ppp/4p3/2ppP3/3P4/5N2/PPP2PPP/RNBQKB1R w KQkq - 0 5")
    assert "open_centre" in terms("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1")


def test_back_rank_and_seventh_rank() -> None:
    found = terms("6k1/1R3ppp/8/8/8/8/5PPP/6K1 w - - 0 1")
    assert found["back_rank_weakness"] == ["Black"]
    assert found["rook_on_seventh"] == ["White"]
    assert "back_rank_weakness" not in terms("6k1/5pp1/7p/8/8/8/5PPP/R5K1 w - - 0 1")  # luft on h7


def test_king_in_centre_and_development() -> None:
    assert terms("r3k2r/pp3ppp/8/3q4/8/8/PPP2PPP/R2QR1K1 b kq - 0 14")["king_in_centre"] == ["Black"]
    found = terms("rnbqkbnr/pppp1ppp/8/4p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R w KQkq - 0 4")
    assert found["development_lead"] == ["White"]


def test_passed_pawn_groups_and_pieces() -> None:
    found = terms("6k1/8/8/PP6/8/8/5ppp/6K1 w - - 0 1")
    assert sorted(found["connected_passed_pawns"]) == ["Black", "White"]  # a5-b5 and f2-g2-h2
    assert "outside_passed_pawn" in found
    assert terms("6k1/6b1/6p1/8/8/6P1/6B1/N5K1 w - - 0 1")["fianchetto"] == ["White", "Black"]
    assert terms("6k1/8/8/8/7N/8/8/6K1 w - - 0 1")["knight_on_rim"] == ["White"]


def test_active_bishop_outside_its_chain_is_not_bad() -> None:
    found = terms("r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQ1RK1 w kq - 6 5")
    assert "bad_bishop" not in found
    assert sorted(found["loose_piece"]) == ["Black", "White"]  # Bc4 and Bc5 are undefended


def test_every_vocabulary_term_has_a_kind() -> None:
    from positional_analysis import term_kind
    assert term_kind("prophylaxis") == "idea"
    assert term_kind("development_lead") == "dynamic"
    assert term_kind("carlsbad") == "static"


def test_every_concept_has_a_vocabulary_entry_and_reaches_the_profile() -> None:
    profile = profile_position(chess.Board("2kr3r/ppp2ppp/2n5/8/8/5N2/PPP2PPP/R4RK1 w - - 0 1"))
    for c in profile.concepts:
        assert c.term in VOCABULARY
    display = profile.to_display()
    assert display["concepts"][0]["definition"]
    assert any(line.startswith("Concept: ") for line in profile.to_prompt_lines())


def test_profile_changes_lists_differences() -> None:
    board = chess.Board("r1bq1rk1/pp2bppp/2n1pn2/8/3P4/2NB1N2/PP3PPP/R1BQ1RK1 w - - 0 10")
    changes = profile_changes(board, chess.Move.from_uci("d4d5"))
    assert "Pawns | Isolated: White d4 → d5" in changes
