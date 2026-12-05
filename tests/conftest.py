"""Shared pytest fixtures."""

from collections.abc import Iterator

import pytest

from chess_engine import StockfishEngine
from chess_engine.config import find_stockfish, load_env_file

load_env_file()


@pytest.fixture
def stockfish_path() -> str:
    path = find_stockfish()
    if path is None:
        pytest.skip("Stockfish not found: set STOCKFISH_PATH or add it to PATH")
    return path


@pytest.fixture(scope="module")
def engine() -> Iterator[StockfishEngine]:
    """One Stockfish process shared by all tests in a module."""
    if find_stockfish() is None:
        pytest.skip("Stockfish not found: set STOCKFISH_PATH or add it to PATH")
    with StockfishEngine() as eng:
        yield eng
