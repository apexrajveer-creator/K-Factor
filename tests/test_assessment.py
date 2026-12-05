"""Position types, principles, direction of play and the opponent's idea."""

import chess

from chess_engine import CandidateMove, PositionAnalysis, Score, StockfishEngine, find_threat
from chess_engine.threat import null_move_board
from llm.prompts import build_position_prompt
from positional_analysis import assess_position, game_phase, profile_position


def _analysis(fen: str, *lines: tuple[str, Score]) -> PositionAnalysis:
    """A hand-made engine result: each line is (space-separated UCI moves, score)."""
    board = chess.Board(fen)
    cands = []
    for rank, (moves, score) in enumerate(lines, start=1):
        uci = moves.split()
        san = []
        replay = board.copy()
        for u in uci:
            m = chess.Move.from_uci(u)
            san.append(replay.san(m))
            replay.push(m)
        cands.append(CandidateMove(rank, uci[0], san[0], score, uci, san, " ".join(san)))
    return PositionAnalysis(board.fen(), "white" if board.turn else "black", "ok", cands, 12, "test", 0.1)


def _assess(analysis: PositionAnalysis):
    return assess_position(analysis, profile_position(analysis.board))


def test_game_phase() -> None:
    assert game_phase(chess.Board()) == "opening"
    assert game_phase(chess.Board("8/5k2/8/P7/8/5K2/5P2/8 w - - 0 1")) == "endgame"
    assert game_phase(chess.Board("r1bq1rk1/pp2bppp/2p2n2/3p4/1P1P4/2NBPN2/P4PPP/R2Q1RK1 w - - 0 11")) == "middlegame"


def test_quiet_position_is_positional_with_strategic_rules() -> None:
    fen = "r1bq1rk1/pp2bppp/2p2n2/3p4/3P4/2NBPN2/PP3PPP/R2Q1RK1 w - - 0 10"
    a = _analysis(fen, ("a2a3 a7a6", Score(cp=25)), ("a1b1 a7a6", Score(cp=20)))
    s = _assess(a)
    assert [t.key for t in s.types] == ["positional"]
    assert s.principles_key == "strategic" and s.direction == "equal"
    assert any("Carlsbad" in x for x in s.static)


def test_worse_side_defends_and_gets_defence_principles() -> None:
    fen = "6k1/5ppp/8/8/8/8/5PPP/R5K1 b - - 0 1"  # Black to move, a rook down
    a = _analysis(fen, ("g8f8 a1a8", Score(cp=600)))
    s = _assess(a)
    defensive = [t for t in s.types if t.key == "defensive"]
    assert defensive and defensive[0].side == "Black"
    assert s.principles_key == "defence" and s.direction == "behind"


def test_only_move_is_critical() -> None:
    fen = "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1"
    a = _analysis(fen, ("a1a8", Score(mate=1)), ("g1f1", Score(cp=-50)))
    critical = [t for t in _assess(a).types if t.key == "critical"]
    assert critical and "only move" in critical[0].reason


def test_forcing_main_line_is_complex() -> None:
    fen = "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"
    a = _analysis(fen, ("h5f7 e8e7 f7e6", Score(cp=40)))  # capture with check, then another check
    assert "complex" in [t.key for t in _assess(a).types]


def test_pawn_endgame_principles() -> None:
    a = _analysis("8/5k2/8/P7/8/5K2/5P2/8 w - - 0 1", ("a5a6", Score(cp=900)))
    s = _assess(a)
    assert s.types[0].label == "Pawn endgame" and s.principles_key == "pawn_endgame"


def test_prompt_contains_assessment() -> None:
    fen = "r1bq1rk1/pp2bppp/2p2n2/3p4/3P4/2NBPN2/PP3PPP/R2Q1RK1 w - - 0 10"
    a = _analysis(fen, ("a2a3 a7a6", Score(cp=25)))
    prompt = build_position_prompt(a, _assess(a))
    assert "Position type: Positional (strategic) position" in prompt
    assert "Principles to apply - Strategic position" in prompt
    assert "Direction of play for the side to move" in prompt


def test_null_move_board() -> None:
    board = chess.Board()
    passed = null_move_board(board)
    assert passed is not None and passed.turn == chess.BLACK and not passed.move_stack
    assert null_move_board(chess.Board("4k3/8/8/8/8/8/8/4K2r w - - 0 1")) is None  # in check: cannot pass


def test_threat_finds_scholars_mate(engine: StockfishEngine) -> None:
    fen = "r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3"
    t = find_threat(fen, Score(cp=-30), engine, depth=10)
    assert t is not None and t.move.san == "Qxf7#" and t.kind == "mate threat" and t.by == "White"
    assert t.serious and t.to_dict()["line_san"][0] == "Qxf7#"
