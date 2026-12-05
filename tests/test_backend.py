"""Web API tests (engine-backed endpoints use a shallow depth)."""

import pytest
from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)
START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def test_index_served() -> None:
    r = client.get("/")
    assert r.status_code == 200 and "Chess AI Coach" in r.text


def test_position_lists_legal_moves() -> None:
    data = client.post("/api/position", json={"fen": START}).json()
    assert data["turn"] == "white" and len(data["legal_moves"]) == 20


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
