"""Local web server for K-factor, the chess coach prototype.

Run with:  python -m uvicorn backend.main:app --port 8000
Then open: http://localhost:8000
"""

from __future__ import annotations

import dataclasses
import datetime
import io
import json
import queue
import threading
from collections import OrderedDict
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

import chess
import chess.pgn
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
    engine_settings,
    find_threat,
    iter_analyse_position,
    parse_fen,
)
from chess_engine.compare import MoveComparison, compare_move
from llm import DEFAULT_LEVEL, LEVELS, LLMUnavailableError, stream_explanation, stream_move_answer
from positional_analysis import VOCABULARY, Assessment, assess_position, profile_changes, profile_position, term_kind

STATIC_DIR = Path(__file__).resolve().parent / "static"
CACHE_SIZE = 50

engine = StockfishEngine()
# A second Stockfish for playing games, so a game never waits for (or disturbs) an analysis.
bot_engine = StockfishEngine(dataclasses.replace(engine_settings(), threads=1, hash_mb=64))
_cache: OrderedDict[tuple[str, int, int], PositionAnalysis] = OrderedDict()
_cache_lock = threading.Lock()
_assessments: OrderedDict[tuple[str, int, int], Assessment] = OrderedDict()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    engine.close()
    bot_engine.close()


app = FastAPI(title="K-factor", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class PositionRequest(BaseModel):
    fen: str
    move: str | None = None  # UCI, e.g. "e2e4" or "e7e8q"


class BotMoveRequest(BaseModel):
    fen: str
    elo: int | None = Field(1800, ge=500, le=4000)
    seconds: float = Field(0.8, gt=0, le=10)


class PgnRequest(BaseModel):
    start_fen: str
    moves: list[str] = []          # UCI moves played from start_fen
    white: str = "?"
    black: str = "?"
    result: str | None = None      # override, e.g. after a resignation


Level = Literal["club", "advanced", "expert"]
assert set(Level.__args__) == set(LEVELS)  # type: ignore[attr-defined]


class AnalyseRequest(BaseModel):
    fen: str
    depth: int = Field(DEFAULT_DEPTH, ge=1, le=40)
    candidates: int = Field(DEFAULT_CANDIDATES, ge=1, le=5)
    level: Level = DEFAULT_LEVEL  # only used by /api/explain


class MoveQuestionRequest(BaseModel):
    fen: str
    move: str                                   # UCI of the move asked about
    kind: Literal["why", "why_not"] = "why_not"
    depth: int = Field(DEFAULT_DEPTH, ge=1, le=40)
    candidates: int = Field(DEFAULT_CANDIDATES, ge=1, le=5)
    level: Level = DEFAULT_LEVEL
    question: str | None = Field(None, max_length=400)  # optional free-text follow-up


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
    _remember(key, result)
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

    return position_payload(board, last_move)


def position_payload(board: chess.Board, last_move: dict[str, str] | None) -> dict[str, Any]:
    """Everything the page needs to draw a position."""
    outcome = board.outcome()
    return {
        "fen": board.fen(),
        "turn": "white" if board.turn == chess.WHITE else "black",
        "status": outcome.termination.name.lower() if outcome else "ok",
        "result": outcome.result() if outcome else "*",
        "in_check": board.is_check(),
        "legal_moves": [{"uci": m.uci(), "san": board.san(m)} for m in board.legal_moves],
        "last_move": last_move,
        "profile": profile_position(board).to_display(),
    }


@app.get("/api/bot/info")
def bot_info() -> dict[str, Any]:
    try:
        low, high = bot_engine.elo_range
    except ChessEngineError as exc:
        raise _http_error(exc) from exc
    return {"elo_min": low, "elo_max": high}


@app.post("/api/bot/move")
def bot_move(req: BotMoveRequest) -> dict[str, Any]:
    """Let Stockfish (strength-limited) play one move and return the new position."""
    try:
        board = parse_fen(req.fen)
        if board.outcome() is not None:
            raise HTTPException(status_code=400, detail="The game is already over.")
        move = bot_engine.play(board, req.elo, req.seconds)
    except ChessEngineError as exc:
        raise _http_error(exc) from exc
    last = {"uci": move.uci(), "san": board.san(move)}
    board.push(move)
    return position_payload(board, last)


@app.post("/api/pgn")
def export_pgn(req: PgnRequest) -> dict[str, str]:
    """Build a PGN for the moves played from ``start_fen``."""
    try:
        board = parse_fen(req.start_fen)
    except ChessEngineError as exc:
        raise _http_error(exc) from exc
    start = board.copy()
    for uci in req.moves:
        try:
            move = chess.Move.from_uci(uci)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Not a valid move: {uci}") from exc
        if move not in board.legal_moves:
            raise HTTPException(status_code=400, detail=f"Illegal move in game: {uci}")
        board.push(move)

    game = chess.pgn.Game.from_board(board)
    game.headers["Event"] = "K-factor game"
    game.headers["Site"] = "K-factor (local)"
    game.headers["Date"] = datetime.date.today().strftime("%Y.%m.%d")
    game.headers["Round"] = "-"
    game.headers["White"] = req.white
    game.headers["Black"] = req.black
    outcome = board.outcome()
    game.headers["Result"] = req.result or (outcome.result() if outcome else "*")
    if start.fen() != chess.STARTING_FEN:
        game.headers["SetUp"] = "1"
        game.headers["FEN"] = start.fen()
    out = io.StringIO()
    game.accept(chess.pgn.FileExporter(out))
    return {"pgn": out.getvalue().strip() + "\n"}


@app.post("/api/analyse")
def analyse(req: AnalyseRequest) -> dict[str, Any]:
    return get_analysis(req.fen, req.depth, req.candidates).to_dict()


def _remember(key: tuple[str, int, int], result: PositionAnalysis) -> None:
    with _cache_lock:
        _cache[key] = result
        while len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)


@app.post("/api/analyse/stream")
def analyse_stream(req: AnalyseRequest) -> StreamingResponse:
    """Stream improving engine snapshots as newline-delimited JSON; the last line has "final": true.

    Stockfish runs in its own thread and hands snapshots over through a queue,
    because the engine lock must be taken and released by the same thread.
    """
    try:
        normalised = parse_fen(req.fen).fen()
    except ChessEngineError as exc:
        raise _http_error(exc) from exc
    key = (normalised, req.depth, req.candidates)
    with _cache_lock:
        cached = _cache.get(key)
    if cached is not None:
        return StreamingResponse(iter([json.dumps(cached.to_dict()) + "\n"]), media_type="application/x-ndjson")

    updates: queue.Queue[tuple[str, Any]] = queue.Queue()
    stop = threading.Event()

    def produce() -> None:
        try:
            for snapshot in iter_analyse_position(normalised, req.depth, req.candidates, engine=engine, stop=stop):
                updates.put(("data", snapshot))
        except ChessEngineError as exc:
            updates.put(("error", str(exc)))
        except Exception as exc:  # report anything unexpected instead of hanging the page
            updates.put(("error", f"Unexpected error: {exc}"))
        finally:
            updates.put(("end", None))

    threading.Thread(target=produce, daemon=True).start()

    def body() -> Iterator[str]:
        try:
            while True:
                kind, item = updates.get()
                if kind == "end":
                    break
                if kind == "error":
                    yield json.dumps({"error": item}) + "\n"
                    continue
                if item.final:
                    _remember(key, item)
                yield json.dumps(item.to_dict()) + "\n"
        finally:
            stop.set()  # the page went away or the search ended: stop Stockfish

    return StreamingResponse(body(), media_type="application/x-ndjson")


def get_assessment(analysis: PositionAnalysis) -> Assessment:
    """Position type, static/dynamic features, the opponent's idea (null-move search) and principles; cached."""
    key = (analysis.fen, analysis.depth_reached, len(analysis.candidates))
    with _cache_lock:
        if key in _assessments:
            _assessments.move_to_end(key)
            return _assessments[key]
    try:
        threat = find_threat(analysis.fen, analysis.candidates[0].score, engine)
    except ChessEngineError as exc:
        raise _http_error(exc) from exc
    result = assess_position(analysis, profile_position(analysis.board), threat)
    with _cache_lock:
        _assessments[key] = result
        while len(_assessments) > CACHE_SIZE:
            _assessments.popitem(last=False)
    return result


def _playable_analysis(req: AnalyseRequest) -> PositionAnalysis:
    analysis = get_analysis(req.fen, req.depth, req.candidates)
    if analysis.status != "ok":
        raise HTTPException(status_code=400, detail=f"Game over ({analysis.status}); nothing to assess.")
    return analysis


@app.post("/api/assessment")
def assessment(req: AnalyseRequest) -> dict[str, Any]:
    """The thinking-order facts for a position: type, static/dynamic features, opponent's idea, principles, direction."""
    return get_assessment(_playable_analysis(req)).to_dict()


@app.post("/api/explain")
def explain(req: AnalyseRequest) -> StreamingResponse:
    """Stream a coach explanation. Uses the cached engine analysis when available."""
    analysis = _playable_analysis(req)
    return _stream_text(stream_explanation(analysis, req.level, get_assessment(analysis)))


def _compare(req: MoveQuestionRequest) -> tuple[PositionAnalysis, MoveComparison]:
    analysis = get_analysis(req.fen, req.depth, req.candidates)
    if analysis.status != "ok":
        raise HTTPException(status_code=400, detail=f"Game over ({analysis.status}); there are no moves to compare.")
    try:
        return analysis, compare_move(analysis, req.move, engine=engine)
    except ChessEngineError as exc:
        raise _http_error(exc) from exc


@app.post("/api/move/compare")
def move_compare(req: MoveQuestionRequest) -> dict[str, Any]:
    """Engine facts for "Why this move?" / "Why not that move?": evaluation, symbol, refutation, what changes."""
    analysis, comparison = _compare(req)
    board = analysis.board
    result = comparison.to_dict()
    result["move_changes"] = profile_changes(board, chess.Move.from_uci(comparison.move.uci))
    result["best_changes"] = [] if comparison.is_best else profile_changes(board, chess.Move.from_uci(comparison.best.uci))
    return result


@app.post("/api/move/explain")
def move_explain(req: MoveQuestionRequest) -> StreamingResponse:
    """Stream the coach's answer to "Why this move?" / "Why not that move?"."""
    analysis, comparison = _compare(req)
    return _stream_text(stream_move_answer(analysis, comparison, req.kind, req.level, req.question,
                                           get_assessment(analysis)))


@app.get("/api/vocabulary")
def vocabulary() -> dict[str, dict[str, str]]:
    """The strategic terms the coach may use, with short definitions (for highlighting in the page)."""
    return {key: {"name": term.name, "definition": term.definition, "kind": term_kind(key)}
            for key, term in VOCABULARY.items()}


def _stream_text(chunks: Iterator[str]) -> StreamingResponse:
    """Stream model text, failing fast with a proper error if the model is not reachable."""
    try:
        first = next(chunks)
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
