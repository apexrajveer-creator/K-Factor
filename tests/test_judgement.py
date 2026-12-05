"""Move and position symbols follow fixed rules from engine numbers."""

import chess

from chess_engine import Score, evaluation_symbol, is_sacrifice, judge_move, win_chance

EQUAL = chess.Board()  # White to move


def test_win_chance_is_symmetric_and_bounded() -> None:
    assert win_chance(Score(cp=0), chess.WHITE) == 50
    assert round(win_chance(Score(cp=200), chess.WHITE) + win_chance(Score(cp=200), chess.BLACK)) == 100
    assert win_chance(Score(mate=3), chess.WHITE) == 100
    assert win_chance(Score(mate=3), chess.BLACK) == 0
    assert win_chance(Score(cp=5000), chess.WHITE) == win_chance(Score(cp=1000), chess.WHITE)  # capped


def test_thresholds() -> None:
    best = Score(cp=20)
    assert judge_move(EQUAL, Score(cp=10), best).symbol == ""
    assert judge_move(EQUAL, Score(cp=-60), best).symbol == ""  # 7% of win chance: below the 10% line
    assert judge_move(EQUAL, Score(cp=-100), best).symbol == "?!"
    assert judge_move(EQUAL, Score(cp=-250), best).symbol == "?"
    assert judge_move(EQUAL, Score(cp=-400), best).symbol == "??"
    assert judge_move(EQUAL, Score(mate=-2), best).label == "Blunder"


def test_same_loss_matters_less_when_already_winning() -> None:
    # Dropping 1.5 pawns at +8 keeps the game won; at 0.0 it is an inaccuracy.
    assert judge_move(EQUAL, Score(cp=650), Score(cp=800)).symbol == ""
    assert judge_move(EQUAL, Score(cp=-150), Score(cp=0)).symbol == "?!"
    assert judge_move(EQUAL, Score(cp=-300), Score(cp=0)).symbol in ("?", "??")


def test_only_move_and_brilliant() -> None:
    assert judge_move(EQUAL, Score(cp=50), Score(cp=50), second_best=Score(cp=-250), is_best=True).symbol == "!"
    assert judge_move(EQUAL, Score(cp=50), Score(cp=50), second_best=Score(cp=20), is_best=True).symbol == ""
    # White queen takes a defended pawn on f7 with mate to follow: a sacrifice that is the only move.
    board = chess.Board("r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4")
    assert judge_move(board, Score(mate=1), Score(mate=1), line_uci=["h5f7"],
                      second_best=Score(cp=-50), is_best=True).symbol == "!"  # mate in one: no material given


def test_sacrifice_detection() -> None:
    # 1. Rxd5?! exd5: rook for knight, not won back on the next move -> sacrifice (exchange).
    board = chess.Board("4k3/8/4p3/3n4/8/8/8/3RK3 w - - 0 1")
    assert is_sacrifice(board, ["d1d5", "e6d5", "e1e2"])
    # Normal trade: knight takes knight, pawn recaptures, nothing lost overall.
    trade = chess.Board("4k3/8/4p3/3n4/8/4N3/8/4K3 w - - 0 1")
    assert not is_sacrifice(trade, ["e3d5", "e6d5", "e1e2"])
    assert not is_sacrifice(board, ["d1d5"])  # too short to tell


def test_evaluation_symbols() -> None:
    assert evaluation_symbol(Score(cp=10)) == "="
    assert evaluation_symbol(Score(cp=50)) == "⩲"
    assert evaluation_symbol(Score(cp=-100)) == "∓"
    assert evaluation_symbol(Score(cp=400)) == "+−"
    assert evaluation_symbol(Score(mate=-2)) == "−+"
