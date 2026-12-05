"""The brilliant-moves test set builder (uses a tiny made-up PGN, not the course)."""

import json

import chess
import pytest

from benchmarks.build_brilliant_set import DEFAULT_OUTPUT, read_positions

SAMPLE = """
[White "Introduction"]
[Black "Welcome"]
[Result "*"]

{ Some commentary that must not be copied. }
1. -- *

[White "Chapter One"]
[Black "\U0001F48E Player A vs. Player B, Somewhere, 1900"]
[Result "*"]
[FEN "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1"]
[SetUp "1"]

{ Long story about the game. }
1. Ra8# { Brilliant! } *

[White "References"]
[Black "1-0 Player A vs. Player B"]
[Result "*"]
[FEN "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1"]
[SetUp "1"]

1. Ra8# *
"""


def test_reads_only_puzzles_and_no_commentary() -> None:
    positions = read_positions(SAMPLE)
    assert len(positions) == 1
    p = positions[0]
    assert p.chapter == "Chapter One"
    assert p.game == "Player A vs. Player B, Somewhere, 1900"
    assert p.solution_san == ["Ra8#"]
    assert p.side_to_move == "white"
    assert "commentary" not in json.dumps(p.__dict__) and "Brilliant" not in json.dumps(p.__dict__)


@pytest.mark.skipif(not DEFAULT_OUTPUT.exists(), reason="test set not built on this machine")
def test_built_test_set_is_legal() -> None:
    data = json.loads(DEFAULT_OUTPUT.read_text(encoding="utf-8"))
    assert data["count"] == len(data["positions"]) > 0
    for p in data["positions"]:
        board = chess.Board(p["fen"])
        for uci in p["solution_uci"]:
            move = chess.Move.from_uci(uci)
            assert move in board.legal_moves, p["id"]
            board.push(move)
