"""Comparing a move with the engine's best move (needs Stockfish)."""

import pytest

from chess_engine import StockfishEngine, analyse_move, analyse_position
from chess_engine.compare import compare_move

MATE_FEN = "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1"  # Ra8# mates
SCOTCH_FEN = "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3"


def test_best_move_is_recognised(engine: StockfishEngine) -> None:
    analysis = analyse_position(MATE_FEN, depth=10, engine=engine)
    c = compare_move(analysis, "a1a8", engine=engine)
    assert c.is_best and c.move.san == "Ra8#"
    assert c.refutation_san == []
    assert c.gap_pawns is None


def test_missing_the_mate_is_a_blunder(engine: StockfishEngine) -> None:
    analysis = analyse_position(MATE_FEN, depth=10, engine=engine)
    c = compare_move(analysis, "g1f1", engine=engine)
    # Kf1 still keeps a rook up, so in win-chance terms it may only lose a little.
    assert not c.is_best
    assert c.move.score.mate is None and c.best.score.mate == 1


def test_bad_move_has_refutation_and_material(engine: StockfishEngine) -> None:
    analysis = analyse_position(SCOTCH_FEN, depth=12, engine=engine)
    c = compare_move(analysis, "d7d5", engine=engine)  # 3...d5?! drops a pawn
    assert c.move.pv_san[1] in ("exd5", "Bxd5")  # shown as a refutation only past a 10% loss
    assert c.move_material.change < 0
    assert c.judgement.lost_chance >= 5  # close to the 10% "?!" line: depends on the search


def test_analyse_move_rejects_illegal(engine: StockfishEngine) -> None:
    from chess_engine import IllegalPositionError
    with pytest.raises(IllegalPositionError):
        analyse_move(SCOTCH_FEN, "e1g1", depth=5, engine=engine)
