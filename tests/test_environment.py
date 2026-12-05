"""Phase 1 checks: python-chess works and Python can talk to Stockfish."""

import chess
import chess.engine


def test_python_chess_parses_fen() -> None:
    board = chess.Board("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1")
    assert board.turn == chess.BLACK
    assert board.is_valid()


def test_stockfish_returns_a_legal_move(stockfish_path: str) -> None:
    board = chess.Board()
    with chess.engine.SimpleEngine.popen_uci(stockfish_path) as engine:
        info = engine.analyse(board, chess.engine.Limit(depth=10))
    assert "score" in info
    assert info["pv"][0] in board.legal_moves
