"""The only module that talks to the Stockfish process.

``StockfishEngine`` keeps one Stockfish running so repeated analyses do not
pay the start-up cost each time. A lock makes sure only one search runs at
a time, because the web server may receive several requests at once.
"""

from __future__ import annotations

import threading
from collections.abc import Iterator
from types import TracebackType

import chess
import chess.engine

from .config import EngineSettings, engine_settings
from .errors import EngineError, EngineNotFoundError


class StockfishEngine:
    """A long-lived Stockfish process. Use as a context manager or call close()."""

    def __init__(self, settings: EngineSettings | None = None) -> None:
        self.settings = settings or engine_settings()
        self._engine: chess.engine.SimpleEngine | None = None
        self._lock = threading.RLock()

    # -- lifecycle -----------------------------------------------------
    def start(self) -> None:
        """Start Stockfish if it is not already running."""
        with self._lock:
            if self._engine is not None:
                return
            path = self.settings.path
            if not path:
                raise EngineNotFoundError(
                    "Stockfish was not found. Set STOCKFISH_PATH in .env to the full "
                    "path of the Stockfish executable, or add it to PATH."
                )
            try:
                engine = chess.engine.SimpleEngine.popen_uci(path)
            except (OSError, chess.engine.EngineError) as exc:
                raise EngineNotFoundError(f"Could not start Stockfish at {path}: {exc}") from exc
            engine.configure({"Threads": self.settings.threads, "Hash": self.settings.hash_mb})
            self._engine = engine

    def close(self) -> None:
        """Stop Stockfish. Safe to call more than once."""
        with self._lock:
            if self._engine is not None:
                try:
                    self._engine.quit()
                except Exception:  # the process may already be gone
                    pass
                self._engine = None

    def __enter__(self) -> StockfishEngine:
        self.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    # -- queries -------------------------------------------------------
    @property
    def name(self) -> str:
        """The engine's own name, e.g. 'Stockfish 19'."""
        with self._lock:
            self.start()
            assert self._engine is not None
            return self._engine.id.get("name", "Unknown engine")

    def search(
        self,
        board: chess.Board,
        depth: int,
        multipv: int,
        root_moves: list[chess.Move] | None = None,
    ) -> list[chess.engine.InfoDict]:
        """Search ``board`` to ``depth`` and return one info dict per candidate line.

        ``root_moves`` limits the search to those first moves (used to analyse
        one particular move). The search also stops after ``settings.max_seconds``
        as a safety net; callers should read the depth actually reached from the result.
        """
        limit = chess.engine.Limit(depth=depth, time=self.settings.max_seconds)
        with self._lock:
            self.start()
            assert self._engine is not None
            try:
                return self._engine.analyse(board, limit, multipv=multipv, root_moves=root_moves)
            except chess.engine.EngineTerminatedError:
                # Stockfish crashed or was killed: restart once and retry.
                self._engine = None
                self.start()
                try:
                    return self._engine.analyse(board, limit, multipv=multipv, root_moves=root_moves)
                except chess.engine.EngineError as exc:
                    raise EngineError(f"Stockfish failed twice: {exc}") from exc
            except chess.engine.EngineError as exc:
                raise EngineError(f"Stockfish error: {exc}") from exc

    def iter_search(
        self,
        board: chess.Board,
        depth: int,
        multipv: int,
        stop: threading.Event | None = None,
    ) -> Iterator[tuple[list[chess.engine.InfoDict], bool]]:
        """Yield ``(lines, final)`` snapshots as the search deepens.

        A snapshot is yielded each time every candidate line has reached a new
        depth; the last one has ``final=True``. Setting ``stop`` ends the search
        early (no final snapshot is yielded then). The lock is held for the
        whole search, so consume this generator from a single thread.
        """
        limit = chess.engine.Limit(depth=depth, time=self.settings.max_seconds)
        with self._lock:
            self.start()
            assert self._engine is not None
            try:
                with self._engine.analysis(board, limit, multipv=multipv) as analysis:
                    last_depth = 0
                    for _ in analysis:
                        if stop is not None and stop.is_set():
                            return
                        lines = analysis.multipv
                        if len(lines) < multipv or any("pv" not in ln or "score" not in ln for ln in lines):
                            continue
                        current = min(int(ln.get("depth", 0)) for ln in lines)
                        if current > last_depth:
                            last_depth = current
                            yield [dict(ln) for ln in lines], False  # type: ignore[misc]
                    if stop is not None and stop.is_set():
                        return
                    yield [dict(ln) for ln in analysis.multipv], True  # type: ignore[misc]
            except chess.engine.EngineTerminatedError as exc:
                self._engine = None  # restart on next use
                raise EngineError(f"Stockfish stopped unexpectedly: {exc}") from exc
            except chess.engine.EngineError as exc:
                raise EngineError(f"Stockfish error: {exc}") from exc

    # -- playing ---------------------------------------------------------
    DEFAULT_ELO_RANGE = (1320, 3190)

    @property
    def elo_range(self) -> tuple[int, int]:
        """The rating range Stockfish's strength limit accepts."""
        with self._lock:
            self.start()
            assert self._engine is not None
            option = self._engine.options.get("UCI_Elo")
            if option is None or option.min is None or option.max is None:
                return self.DEFAULT_ELO_RANGE
            return int(option.min), int(option.max)

    def play(self, board: chess.Board, elo: int | None, seconds: float = 0.8) -> chess.Move:
        """Choose a move for ``board``, playing at roughly ``elo`` strength (None = full strength)."""
        limit = chess.engine.Limit(time=seconds)
        with self._lock:
            self.start()
            assert self._engine is not None
            options: dict[str, object] = {}
            if elo is not None:
                low, high = self.elo_range
                options = {"UCI_LimitStrength": True, "UCI_Elo": max(low, min(high, int(elo)))}
            try:
                result = self._engine.play(board, limit, options=options)
            except chess.engine.EngineTerminatedError as exc:
                self._engine = None
                raise EngineError(f"Stockfish stopped unexpectedly: {exc}") from exc
            except chess.engine.EngineError as exc:
                raise EngineError(f"Stockfish error: {exc}") from exc
        if result.move is None or result.move not in board.legal_moves:
            raise EngineError("Stockfish did not return a legal move.")
        return result.move
