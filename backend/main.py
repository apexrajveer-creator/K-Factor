"""Local web server for the Chess AI Coach prototype.

Run with:  python -m uvicorn backend.main:app --port 8000
Then open: http://localhost:8000
"""

from __future__ import annotations

import threading
from collections import OrderedDict
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import chess
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from chess_engine import (
    DEFAULT_CANDIDATES,
    DEFAULT_DEPTH,
    ChessEngineError,
    EngineError,
    EngineNotFoundError,
    PositionAnalysis,
    StockfishEngine,
    analyse_position,
    parse_fen,
)
from llm import LLMUnavailableError, stream_explanation

STATIC_DIR = Path(__file__).resolve().parent / "static"
CACHE_SIZE = 50

engine = StockfishEngine()
_cache: OrderedDict[tuple[str, int, int], PositionAnalysis] = OrderedDict()
_cache_lock = threading.Lock()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    engine.close()


app = FastAPI(title="Chess AI Coach", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class PositionRequest(BaseModel):
    fen: str
    move: str | None = None  # UCI, e.g. "e2e4" or "e7e8q"


class AnalyseRequest(BaseModel):
    fen: str
    depth: int = Field(DEFAULT_DEPTH, ge=1, le=40)
    candidates: int = Field(DEFAULT_CANDIDATES, ge=1, le=5)


def _http_error(exc: Exception) -> HTTPException:
    """Bad input → 400; engine problems → 503."""
    if isinstance(exc, (EngineNotFoundError, EngineError)):
        return HTTPException(status_code=503, detail=str(exc))
    return HTTPException(status_code=400, detail=str(exc))


def get_analysis(fen: str, depth: int, candidates: int) -> PositionAnalysis:
    """Analyse with Stockfish, reusing a recent result for the same request."""
    try:
        normalised = parse_fen(fen).fen()
    except ChessEngineError as exc:
        raise _http_error(exc) from exc
    key = (normalised, depth, candidates)
    with _cache_lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    try:
        result = analyse_position(normalised, depth=depth, num_candidates=candidates, engine=engine)
    except ChessEngineError as exc:
        raise _http_error(exc) from exc
    with _cache_lock:
        _cache[key] = result
        while len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
    return result


@app.get("/")
def index() -> FileResponse:
    # no-store: always serve the latest page while the prototype is changing
    return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-store"})


@app.post("/api/position")
def position(req: PositionRequest) -> dict[str, Any]:
    """Validate a position (optionally after playing one move) and list its legal moves."""
    try:
        board = parse_fen(req.fen)
    except ChessEngineError as exc:
        raise _http_error(exc) from exc

    last_move = None
    if req.move:
        try:
            move = chess.Move.from_uci(req.move)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Not a valid move: {req.move}") from exc
        if move not in board.legal_moves:
            raise HTTPException(status_code=400, detail=f"Illegal move: {req.move}")
        last_move = {"uci": move.uci(), "san": board.san(move)}
        board.push(move)

    outcome = board.outcome()
    return {
        "fen": board.fen(),
        "turn": "white" if board.turn == chess.WHITE else "black",
        "status": outcome.termination.name.lower() if outcome else "ok",
        "in_check": board.is_check(),
        "legal_moves": [{"uci": m.uci(), "san": board.san(m)} for m in board.legal_moves],
        "last_move": last_move,
    }


@app.post("/api/analyse")
def analyse(req: AnalyseRequest) -> dict[str, Any]:
    return get_analysis(req.fen, req.depth, req.candidates).to_dict()


@app.post("/api/explain")
def explain(req: AnalyseRequest) -> StreamingResponse:
    """Stream a coach explanation. Uses the cached engine analysis when available."""
    analysis = get_analysis(req.fen, req.depth, req.candidates)
    if analysis.status != "ok":
        raise HTTPException(status_code=400, detail=f"Game over ({analysis.status}); nothing to explain.")

    chunks = stream_explanation(analysis)
    try:
        first = next(chunks)  # fail fast with a proper error if Ollama is down
    except LLMUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except StopIteration:
        first = ""

    def body() -> Iterator[str]:
        yield first
        try:
            yield from chunks
        except LLMUnavailableError as exc:
            yield f"\n\n**Explanation stopped:** {exc}"

    return StreamingResponse(body(), media_type="text/plain; charset=utf-8")
