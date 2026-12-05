"""Turn a FEN into a clean, verified ``PositionAnalysis``.

Everything returned here is either taken directly from Stockfish or
computed mechanically by python-chess. No interpretation happens here:
words like "better" or "winning" belong to later layers.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

import chess
import chess.engine

from .config import DEFAULT_CANDIDATES, DEFAULT_DEPTH
from .errors import EngineError, IllegalPositionError, InvalidFENError
from .stockfish import StockfishEngine

_STATUS_MESSAGES = {
    "NO_WHITE_KING": "White has no king",
    "NO_BLACK_KING": "Black has no king",
    "TOO_MANY_KINGS": "a side has more than one king",
    "TOO_MANY_WHITE_PAWNS": "White has more than 8 pawns",
    "TOO_MANY_BLACK_PAWNS": "Black has more than 8 pawns",
    "PAWNS_ON_BACKRANK": "there are pawns on the 1st or 8th rank",
    "TOO_MANY_WHITE_PIECES": "White has more than 16 pieces",
    "TOO_MANY_BLACK_PIECES": "Black has more than 16 pieces",
    "BAD_CASTLING_RIGHTS": "the castling rights do not match the king and rook positions",
    "INVALID_EP_SQUARE": "the en passant square is impossible",
    "OPPOSITE_CHECK": "the side that is not to move is in check",
    "EMPTY": "the board is empty",
    "RACE_CHECK": "both kings are in check",
    "RACE_OVER": "the race is over",
    "RACE_MATERIAL": "invalid race material",
    "TOO_MANY_CHECKERS": "the king is attacked by too many pieces at once",
    "IMPOSSIBLE_CHECK": "the check could not have arisen from a legal move",
}


@dataclass(frozen=True)
class Score:
    """An engine evaluation from White's point of view.

    Exactly one of ``cp`` (centipawns: 100 = one pawn) or ``mate`` is set.
    ``mate=3`` means White mates in 3; ``mate=-2`` means Black mates in 2.
    """

    cp: int | None = None
    mate: int | None = None

    @classmethod
    def from_pov(cls, pov: chess.engine.PovScore) -> Score:
        white = pov.white()
        if white.is_mate():
            return cls(mate=white.mate())
        return cls(cp=white.score())

    def for_side(self, color: chess.Color) -> Score:
        """The same score seen from ``color``'s point of view."""
        if color == chess.WHITE:
            return self
        return Score(
            cp=None if self.cp is None else -self.cp,
            mate=None if self.mate is None else -self.mate,
        )

    @property
    def text(self) -> str:
        """Short display form: '+0.35', '-1.20', '#3', '#-2'."""
        if self.mate is not None:
            return f"#{self.mate}"
        assert self.cp is not None
        return f"{self.cp / 100:+.2f}"

    def to_dict(self) -> dict[str, Any]:
        return {"cp": self.cp, "mate": self.mate, "text": self.text}


@dataclass(frozen=True)
class CandidateMove:
    """One candidate move with its engine line."""

    rank: int
    uci: str
    san: str
    score: Score
    pv_uci: list[str]
    pv_san: list[str]
    pv_text: str
    pv_fens: list[str] = field(default_factory=list)  # position after each move of the line

    def to_dict(self) -> dict[str, Any]:
        return {
            "rank": self.rank,
            "uci": self.uci,
            "san": self.san,
            "score": self.score.to_dict(),
            "pv_uci": self.pv_uci,
            "pv_san": self.pv_san,
            "pv_text": self.pv_text,
            "pv_fens": self.pv_fens,
        }


@dataclass(frozen=True)
class PositionAnalysis:
    """The full engine result for one position."""

    fen: str
    side_to_move: str
    status: str
    candidates: list[CandidateMove] = field(default_factory=list)
    depth_reached: int = 0
    engine: str | None = None
    elapsed_seconds: float = 0.0
    final: bool = True  # False for an in-progress snapshot from a streaming search

    @property
    def board(self) -> chess.Board:
        return chess.Board(self.fen)

    def to_dict(self) -> dict[str, Any]:
        from .judgement import evaluation_symbol, judge_move  # judgement imports this module

        board = self.board
        candidates = []
        for i, c in enumerate(self.candidates):
            item = c.to_dict()
            item["judgement"] = judge_move(
                board,
                c.score,
                self.candidates[0].score,
                line_uci=c.pv_uci,
                second_best=self.candidates[1].score if i == 0 and len(self.candidates) > 1 else None,
                is_best=i == 0,
            ).to_dict()
            candidates.append(item)
        best = self.candidates[0].score if self.candidates else None
        return {
            "fen": self.fen,
            "side_to_move": self.side_to_move,
            "status": self.status,
            "candidates": candidates,
            "depth_reached": self.depth_reached,
            "engine": self.engine,
            "elapsed_seconds": round(self.elapsed_seconds, 2),
            "final": self.final,
            "verdict": verdict(best) if best else None,
            "eval_symbol": evaluation_symbol(best) if best else None,
        }


def verdict(score: Score) -> str:
    """Fixed wording for an evaluation, computed from the number alone.

    Thresholds (pawns): under 0.30 equal, under 0.70 slightly better,
    under 1.50 clearly better, otherwise winning.
    """
    if score.mate is not None:
        side = "White" if score.mate > 0 else "Black"
        return f"{side} has a forced mate in {abs(score.mate)}"
    cp = score.cp or 0
    side = "White" if cp > 0 else "Black"
    size = abs(cp)
    if size < 30:
        return "the position is roughly equal"
    if size < 70:
        return f"{side} is slightly better"
    if size < 150:
        return f"{side} is clearly better"
    return f"{side} is winning"


def parse_fen(fen: str) -> chess.Board:
    """Parse and validate a FEN, raising a clear error if it is unusable."""
    if not isinstance(fen, str) or not fen.strip():
        raise InvalidFENError("The FEN is empty.")
    try:
        board = chess.Board(fen.strip())
    except ValueError as exc:
        raise InvalidFENError(f"Not a valid FEN: {exc}") from exc
    status = board.status()
    if status != chess.STATUS_VALID:
        problems = [
            _STATUS_MESSAGES.get(flag.name or "", (flag.name or "unknown").lower())
            for flag in chess.Status
            if flag and status & flag
        ]
        raise IllegalPositionError(problems)
    return board


def side_name(color: chess.Color) -> str:
    return "white" if color == chess.WHITE else "black"


def _build_candidate(board: chess.Board, info: chess.engine.InfoDict, rank: int) -> CandidateMove:
    """Check an engine line move by move and convert it to SAN."""
    pv = info.get("pv")
    score = info.get("score")
    if not pv or score is None:
        raise EngineError(f"Stockfish returned no line or score for candidate {rank}.")
    replay = board.copy(stack=False)
    pv_san: list[str] = []
    pv_fens: list[str] = []
    for move in pv:
        if move not in replay.legal_moves:
            raise EngineError(f"Stockfish line {rank} contains an illegal move: {move.uci()}")
        pv_san.append(replay.san(move))
        replay.push(move)
        pv_fens.append(replay.fen())
    return CandidateMove(
        rank=rank,
        uci=pv[0].uci(),
        san=pv_san[0],
        score=Score.from_pov(score),
        pv_uci=[m.uci() for m in pv],
        pv_san=pv_san,
        pv_text=board.variation_san(pv),
        pv_fens=pv_fens,
    )


def analyse_position(
    fen: str,
    depth: int = DEFAULT_DEPTH,
    num_candidates: int = DEFAULT_CANDIDATES,
    engine: StockfishEngine | None = None,
) -> PositionAnalysis:
    """Analyse a position and return its best ``num_candidates`` moves.

    Pass a running ``engine`` to reuse it; otherwise one is started and
    stopped for this call only.
    """
    if depth < 1:
        raise ValueError("depth must be at least 1")
    if num_candidates < 1:
        raise ValueError("num_candidates must be at least 1")

    board = parse_fen(fen)
    side = side_name(board.turn)

    outcome = board.outcome()
    if outcome is not None:
        return PositionAnalysis(fen=board.fen(), side_to_move=side, status=outcome.termination.name.lower())

    multipv = min(num_candidates, board.legal_moves.count())
    own_engine = engine is None
    active = engine or StockfishEngine()
    try:
        started = time.perf_counter()
        infos = active.search(board, depth, multipv)
        elapsed = time.perf_counter() - started
        engine_name = active.name
    finally:
        if own_engine:
            active.close()

    candidates = [_build_candidate(board, info, rank) for rank, info in enumerate(infos, start=1)]
    return PositionAnalysis(
        fen=board.fen(),
        side_to_move=side,
        status="ok",
        candidates=candidates,
        depth_reached=int(infos[0].get("depth", 0)),
        engine=engine_name,
        elapsed_seconds=elapsed,
    )


def analyse_move(
    fen: str,
    move_uci: str,
    depth: int = DEFAULT_DEPTH,
    engine: StockfishEngine | None = None,
) -> CandidateMove:
    """Analyse one particular move in a position: its evaluation and the engine's best line after it.

    The second move of the returned line is the opponent's best reply, which
    is the refutation when the move is bad.
    """
    board = parse_fen(fen)
    try:
        move = chess.Move.from_uci(move_uci)
    except ValueError as exc:
        raise InvalidFENError(f"Not a valid move: {move_uci}") from exc
    if move not in board.legal_moves:
        raise IllegalPositionError([f"{move_uci} is not a legal move here"])
    own_engine = engine is None
    active = engine or StockfishEngine()
    try:
        infos = active.search(board, depth, 1, root_moves=[move])
    finally:
        if own_engine:
            active.close()
    after = board.copy(stack=False)
    after.push(move)
    if after.is_checkmate():
        # Stockfish has nothing to search after a mating move; report the mate directly.
        mate = 1 if board.turn == chess.WHITE else -1
        return CandidateMove(rank=0, uci=move.uci(), san=board.san(move), score=Score(mate=mate),
                             pv_uci=[move.uci()], pv_san=[board.san(move)], pv_text=board.variation_san([move]),
                             pv_fens=[after.fen()])
    return _build_candidate(board, infos[0], rank=0)


def iter_analyse_position(
    fen: str,
    depth: int = DEFAULT_DEPTH,
    num_candidates: int = DEFAULT_CANDIDATES,
    engine: StockfishEngine | None = None,
    stop: threading.Event | None = None,
    min_depth: int = 6,
) -> Iterator[PositionAnalysis]:
    """Like ``analyse_position`` but yields improving snapshots as Stockfish searches.

    Snapshots below ``min_depth`` are skipped (they change too fast to read).
    The last item has ``final=True`` unless ``stop`` was set.
    """
    if depth < 1 or num_candidates < 1:
        raise ValueError("depth and num_candidates must be at least 1")
    board = parse_fen(fen)
    side = side_name(board.turn)
    outcome = board.outcome()
    if outcome is not None:
        yield PositionAnalysis(fen=board.fen(), side_to_move=side, status=outcome.termination.name.lower())
        return

    multipv = min(num_candidates, board.legal_moves.count())
    own_engine = engine is None
    active = engine or StockfishEngine()
    try:
        name = active.name
        started = time.perf_counter()
        for lines, final in active.iter_search(board, depth, multipv, stop):
            reached = min(int(ln.get("depth", 0)) for ln in lines)
            if not final and reached < min(min_depth, depth):
                continue
            yield PositionAnalysis(
                fen=board.fen(),
                side_to_move=side,
                status="ok",
                candidates=[_build_candidate(board, ln, rank) for rank, ln in enumerate(lines, start=1)],
                depth_reached=reached,
                engine=name,
                elapsed_seconds=time.perf_counter() - started,
                final=final,
            )
    finally:
        if own_engine:
            active.close()
