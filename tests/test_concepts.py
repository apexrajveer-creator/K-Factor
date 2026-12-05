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
