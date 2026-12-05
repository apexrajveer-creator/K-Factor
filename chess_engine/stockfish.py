"""The only module that talks to the Stockfish process.

``StockfishEngine`` keeps one Stockfish running so repeated analyses do not
pay the start-up cost each time. A lock makes sure only one search runs at
a time, because the web server may receive several requests at once.
"""

from __future__ import annotations

import threading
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

    def search(self, board: chess.Board, depth: int, multipv: int) -> list[chess.engine.InfoDict]:
        """Search ``board`` to ``depth`` and return one info dict per candidate line.

        The search also stops after ``settings.max_seconds`` as a safety net;
        callers should read the depth actually reached from the result.
        """
        limit = chess.engine.Limit(depth=depth, time=self.settings.max_seconds)
        with self._lock:
            self.start()
            assert self._engine is not None
            try:
                return self._engine.analyse(board, limit, multipv=multipv)
            except chess.engine.EngineTerminatedError:
                # Stockfish crashed or was killed: restart once and retry.
                self._engine = None
                self.start()
                try:
                    return self._engine.analyse(board, limit, multipv=multipv)
                except chess.engine.EngineError as exc:
                    raise EngineError(f"Stockfish failed twice: {exc}") from exc
            except chess.engine.EngineError as exc:
                raise EngineError(f"Stockfish error: {exc}") from exc
