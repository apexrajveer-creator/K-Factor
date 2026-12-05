"""Phase 2: Stockfish wrapper and position analysis."""

import chess
import pytest

from chess_engine import (
    EngineNotFoundError,
    EngineSettings,
    IllegalPositionError,
    InvalidFENError,
    Score,
    StockfishEngine,
    analyse_position,
    parse_fen,
)

START = chess.STARTING_FEN
AFTER_E4 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
WHITE_MATES_IN_1 = "6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1"   # Ra8#
BLACK_MATES_IN_1 = "r5k1/8/8/8/8/8/5PPP/6K1 b - - 0 1"   # ...Ra1#
FOOLS_MATE = "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3"
STALEMATE = "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1"
BARE_KINGS = "8/8/8/4k3/8/8/8/4K3 w - - 0 1"
ONE_LEGAL_MOVE = "7k/8/8/8/8/8/6q1/7K w - - 0 1"         # only Kxg2

FAST = 10  # shallow depth keeps the suite quick


# -- FEN validation (no engine needed) --------------------------------------
@pytest.mark.parametrize("fen", ["", "   ", "not a fen",
                                 "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP w KQkq - 0 1"])
def test_malformed_fen_rejected(fen: str) -> None:
    with pytest.raises(InvalidFENError):
        parse_fen(fen)


@pytest.mark.parametrize("fen, fragment", [
    ("8/8/8/4k3/8/8/8/8 w - - 0 1", "no king"),
    ("4k3/8/8/8/8/8/8/4R1K1 w - - 0 1", "not to move is in check"),
    ("4k3/8/8/8/8/8/8/P3K3 w - - 0 1", "1st or 8th rank"),
])
def test_illegal_position_rejected(fen: str, fragment: str) -> None:
    with pytest.raises(IllegalPositionError) as info:
        parse_fen(fen)
    assert fragment in str(info.value)


def test_valid_fen_black_to_move() -> None:
    assert parse_fen(AFTER_E4).turn == chess.BLACK


# -- Score -------------------------------------------------------------------
def test_score_text() -> None:
    assert Score(cp=35).text == "+0.35"
    assert Score(cp=-120).text == "-1.20"
    assert Score(cp=0).text == "+0.00"
    assert Score(mate=3).text == "#3"
    assert Score(mate=-2).text == "#-2"


def test_score_for_side_flips_for_black() -> None:
    assert Score(cp=50).for_side(chess.BLACK) == Score(cp=-50)
    assert Score(mate=2).for_side(chess.BLACK) == Score(mate=-2)
    assert Score(cp=50).for_side(chess.WHITE) == Score(cp=50)


# -- Game-over positions (no engine call) ------------------------------------
@pytest.mark.parametrize("fen, status", [
    (FOOLS_MATE, "checkmate"),
    (STALEMATE, "stalemate"),
    (BARE_KINGS, "insufficient_material"),
])
def test_game_over_returns_status_without_candidates(fen: str, status: str) -> None:
    result = analyse_position(fen, depth=FAST)
    assert result.status == status
    assert result.candidates == []


# -- Engine-backed -----------------------------------------------------------
def test_three_distinct_legal_candidates(engine: StockfishEngine) -> None:
    result = analyse_position(START, depth=FAST, engine=engine)
    assert result.status == "ok"
    assert len(result.candidates) == 3
    assert len({c.uci for c in result.candidates}) == 3
    assert [c.rank for c in result.candidates] == [1, 2, 3]
    assert result.depth_reached >= FAST
    assert result.engine and "Stockfish" in result.engine


def test_every_line_is_legal_and_san_matches_uci(engine: StockfishEngine) -> None:
    result = analyse_position(START, depth=FAST, engine=engine)
    for c in result.candidates:
        board = chess.Board(START)
        for uci, san in zip(c.pv_uci, c.pv_san, strict=True):
            move = chess.Move.from_uci(uci)
            assert move in board.legal_moves
            assert board.san(move) == san
            board.push(move)
        assert c.uci == c.pv_uci[0] and c.san == c.pv_san[0]


def test_candidates_ordered_best_first(engine: StockfishEngine) -> None:
    result = analyse_position(START, depth=FAST, engine=engine)
    cps = [c.score.cp for c in result.candidates]  # White to move: higher is better
    assert all(cp is not None for cp in cps)
    assert cps == sorted(cps, reverse=True)


def test_one_legal_move_gives_one_candidate(engine: StockfishEngine) -> None:
    result = analyse_position(ONE_LEGAL_MOVE, depth=FAST, engine=engine)
    assert [c.san for c in result.candidates] == ["Kxg2"]


def test_white_mate_in_one(engine: StockfishEngine) -> None:
    best = analyse_position(WHITE_MATES_IN_1, depth=FAST, engine=engine).candidates[0]
    assert best.san == "Ra8#"
    assert best.score == Score(mate=1)


def test_black_mate_is_negative_from_white_view(engine: StockfishEngine) -> None:
    best = analyse_position(BLACK_MATES_IN_1, depth=FAST, engine=engine).candidates[0]
    assert best.san == "Ra1#"
    assert best.score == Score(mate=-1)


def test_move_numbering(engine: StockfishEngine) -> None:
    white = analyse_position(START, depth=FAST, engine=engine).candidates[0]
    black = analyse_position(AFTER_E4, depth=FAST, engine=engine).candidates[0]
    assert white.pv_text.startswith("1. ")
    assert black.pv_text.startswith("1...") and not black.pv_text.startswith("1. ")


def test_result_is_json_ready(engine: StockfishEngine) -> None:
    data = analyse_position(START, depth=FAST, engine=engine).to_dict()
    assert data["candidates"][0]["score"]["text"]
    assert data["side_to_move"] == "white"


def test_missing_stockfish_gives_clear_error() -> None:
    for path in (None, "C:/definitely/not/stockfish.exe"):
        eng = StockfishEngine(EngineSettings(path=path, threads=1, hash_mb=16, max_seconds=5))
        with pytest.raises(EngineNotFoundError):
            eng.start()


@pytest.mark.slow
def test_full_depth_25(engine: StockfishEngine) -> None:
    fen = "r1bq1rk1/pp2bppp/2n1pn2/3p4/2PP4/2N2N2/PP2BPPP/R2QKB1R w KQ - 0 9"
    result = analyse_position(fen, depth=25, engine=engine)
    assert result.depth_reached >= 25
    assert len(result.candidates) == 3
    print(f"\ndepth 25 took {result.elapsed_seconds:.1f}s")


def test_iter_analyse_yields_partials_then_final(engine: StockfishEngine) -> None:
    from chess_engine import iter_analyse_position
    snaps = list(iter_analyse_position(START, depth=12, engine=engine))
    assert snaps[-1].final and not any(s.final for s in snaps[:-1])
    assert snaps[0].depth_reached >= 6
    for s in snaps:
        for c in s.candidates:
            assert chess.Board(c.pv_fens[-1]).is_valid()


def test_iter_analyse_stops_early(engine: StockfishEngine) -> None:
    import threading
    from chess_engine import iter_analyse_position
    stop = threading.Event()
    seen = []
    for snap in iter_analyse_position(START, depth=30, engine=engine, stop=stop):
        seen.append(snap)
        stop.set()
    assert seen and not seen[-1].final
    # the engine is free again afterwards
    assert analyse_position(START, depth=5, engine=engine).final
