"""Web API tests (engine-backed endpoints use a shallow depth)."""

import pytest
from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)
START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def test_index_served() -> None:
    r = client.get("/")
    assert r.status_code == 200 and "K-factor" in r.text


def test_position_lists_legal_moves() -> None:
    data = client.post("/api/position", json={"fen": START}).json()
    assert data["turn"] == "white" and len(data["legal_moves"]) == 20
    labels = [row["label"] for row in data["profile"]["rows"]]
    assert "Castling rights" in labels and "Passed" in labels


def test_position_plays_move() -> None:
    data = client.post("/api/position", json={"fen": START, "move": "e2e4"}).json()
    assert data["turn"] == "black"
    assert data["last_move"] == {"uci": "e2e4", "san": "e4"}


def test_illegal_move_rejected() -> None:
    r = client.post("/api/position", json={"fen": START, "move": "e2e5"})
    assert r.status_code == 400 and "Illegal move" in r.json()["detail"]


def test_bad_fen_rejected() -> None:
    r = client.post("/api/analyse", json={"fen": "nonsense", "depth": 5})
    assert r.status_code == 400


def test_analyse(stockfish_path: str) -> None:
    data = client.post("/api/analyse", json={"fen": START, "depth": 8}).json()
    assert len(data["candidates"]) == 3


def test_analyse_stream_improves_then_finishes(stockfish_path: str) -> None:
    import json
    fen = "r1bq1rk1/pp2bppp/2n1pn2/8/3P4/2NB1N2/PP3PPP/R1BQ1RK1 w - - 0 10"
    with client.stream("POST", "/api/analyse/stream", json={"fen": fen, "depth": 12}) as r:
        assert r.status_code == 200
        snapshots = [json.loads(line) for line in r.iter_lines() if line]
    assert len(snapshots) >= 2
    assert all("error" not in s for s in snapshots)
    assert [s["final"] for s in snapshots][-1] is True
    assert not any(s["final"] for s in snapshots[:-1])
    depths = [s["depth_reached"] for s in snapshots]
    assert depths == sorted(depths) and depths[-1] >= 12
    final = snapshots[-1]
    assert final["verdict"] and len(final["candidates"]) == 3
    c = final["candidates"][0]
    assert len(c["pv_fens"]) == len(c["pv_uci"])


def test_analyse_stream_rejects_bad_fen() -> None:
    assert client.post("/api/analyse/stream", json={"fen": "nonsense"}).status_code == 400


def test_analyse_stream_game_over() -> None:
    import json
    mate = "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3"
    lines = [json.loads(x) for x in client.post("/api/analyse/stream", json={"fen": mate}).text.splitlines() if x]
    assert len(lines) == 1 and lines[0]["status"] == "checkmate" and lines[0]["final"] is True


def test_bot_info_and_move(stockfish_path: str) -> None:
    info = client.get("/api/bot/info").json()
    assert info["elo_min"] < 1800 < info["elo_max"]
    data = client.post("/api/bot/move", json={"fen": START, "elo": 1500, "seconds": 0.2}).json()
    assert data["turn"] == "black"
    assert data["last_move"]["uci"][:2] in {sq + r for sq in "abcdefgh" for r in "12"}


def test_bot_move_full_strength_and_out_of_range_elo(stockfish_path: str) -> None:
    mate_in_1 = "6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1"
    data = client.post("/api/bot/move", json={"fen": mate_in_1, "elo": None, "seconds": 0.3}).json()
    assert data["last_move"]["san"] == "Ra8#" and data["status"] == "checkmate" and data["result"] == "1-0"
    # ratings outside Stockfish's range are clamped, not rejected
    assert client.post("/api/bot/move", json={"fen": START, "elo": 600, "seconds": 0.1}).status_code == 200


def test_bot_move_refuses_finished_game() -> None:
    mate = "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3"
    assert client.post("/api/bot/move", json={"fen": mate}).status_code == 400


def test_pgn_from_start() -> None:
    pgn = client.post("/api/pgn", json={"start_fen": START, "moves": ["e2e4", "e7e5", "g1f3"],
                                        "white": "You", "black": "Stockfish (1800)"}).json()["pgn"]
    assert '[White "You"]' in pgn and '[Black "Stockfish (1800)"]' in pgn
    assert '[Result "*"]' in pgn and "SetUp" not in pgn
    assert "1. e4 e5 2. Nf3 *" in pgn


def test_pgn_custom_start_result_and_override() -> None:
    fen = "6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1"
    pgn = client.post("/api/pgn", json={"start_fen": fen, "moves": ["a1a8"]}).json()["pgn"]
    assert '[SetUp "1"]' in pgn and f'[FEN "{fen}"]' in pgn and "1. Ra8# 1-0" in pgn
    resigned = client.post("/api/pgn", json={"start_fen": START, "moves": ["e2e4"], "result": "0-1"}).json()["pgn"]
    assert '[Result "0-1"]' in resigned


def test_pgn_rejects_illegal_move() -> None:
    assert client.post("/api/pgn", json={"start_fen": START, "moves": ["e2e5"]}).status_code == 400


def test_vocabulary_lists_terms() -> None:
    data = client.get("/api/vocabulary").json()
    assert data["minority_attack"]["name"] == "minority attack"
    assert data["outpost"]["definition"]


def test_explain_rejects_unknown_level() -> None:
    res = client.post("/api/explain", json={"fen": START, "level": "grandmaster"})
    assert res.status_code == 422


def test_move_compare(stockfish_path: str) -> None:
    fen = "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3"
    data = client.post("/api/move/compare", json={"fen": fen, "move": "d7d5", "depth": 10}).json()
    assert data["move"]["san"] == "d5"
    assert not data["is_best"] and data["judgement"]["lost_chance"] >= 5  # near the 10% "?!" line, so no exact symbol
    assert data["move"]["pv_san"][1] in ("exd5", "Bxd5")  # the reply; shown as a refutation only past 10%
    assert isinstance(data["move_changes"], list) and isinstance(data["best_changes"], list)


def test_move_compare_rejects_illegal_move(stockfish_path: str) -> None:
    res = client.post("/api/move/compare", json={"fen": START, "move": "e2e5", "depth": 5})
    assert res.status_code == 400


def test_analysis_has_symbols(stockfish_path: str) -> None:
    data = client.post("/api/analyse", json={"fen": "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1", "depth": 8}).json()
    assert data["eval_symbol"] == "+\u2212"
    # Other moves keep a rook up too, so Ra8# is not necessarily an "only move" (!).
    assert "symbol" in data["candidates"][0]["judgement"]


def test_assessment_endpoint(stockfish_path: str) -> None:
    fen = "r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3"
    data = client.post("/api/assessment", json={"fen": fen, "depth": 10}).json()
    assert data["threat"]["san"] == "Qxf7#" and data["threat"]["kind"] == "mate threat"
    assert any(t["key"] == "defensive" and t["side"] == "Black" for t in data["types"])
    assert data["principles"] and data["direction"] in ("ahead", "behind", "equal")


def test_vocabulary_has_kinds() -> None:
    data = client.get("/api/vocabulary").json()
    assert data["development_lead"]["kind"] == "dynamic" and data["prophylaxis"]["kind"] == "idea"
