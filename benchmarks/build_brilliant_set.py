"""Build the "brilliant moves" test set from a puzzle PGN.

Usage:
    python -m benchmarks.build_brilliant_set "D:/path/to/course.pgn"

Every game that starts from a FEN becomes one test position: the FEN, the
solution moves (the game's main line) and the players/event named in the
header. Only these facts are kept. The PGN's commentary is copyrighted and
is never copied - the output file is also git-ignored for the same reason.
"""

from __future__ import annotations

import argparse
import io
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

import chess
import chess.pgn

DEFAULT_OUTPUT = Path(__file__).resolve().parent / "data" / "brilliant_moves.json"


@dataclass(frozen=True)
class TestPosition:
    id: str
    chapter: str        # e.g. "Terrific Tal"
    game: str           # e.g. "Napoleon Marache vs. Paul Morphy, New York, 1857"
    fen: str
    side_to_move: str
    solution_uci: list[str]
    solution_san: list[str]


def _clean(text: str) -> str:
    """Drop emoji and other symbols from a header, keep letters, digits and punctuation."""
    text = re.sub(r"[^\w\s.,'()&:/-]", "", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def read_positions(pgn_text: str) -> list[TestPosition]:
    """Extract every game that starts from a FEN and has at least one legal move."""
    stream = io.StringIO(pgn_text)
    positions: list[TestPosition] = []
    seen: set[str] = set()
    while True:
        game = chess.pgn.read_game(stream)
        if game is None:
            break
        fen = game.headers.get("FEN")
        if not fen or game.errors or game.headers.get("White", "").startswith("References"):
            continue  # no start position, unreadable, or a full reference game rather than a puzzle
        board = game.board()
        if board.status() != chess.STATUS_VALID:
            continue
        uci, san = [], []
        for move in game.mainline_moves():
            if move not in board.legal_moves:  # also rejects null moves ("--")
                break
            uci.append(move.uci())
            san.append(board.san(move))
            board.push(move)
        if not uci:
            continue
        chapter = _clean(game.headers.get("White", ""))
        title = _clean(game.headers.get("Black", ""))
        base = _slug(f"{chapter} {title}") or f"position-{len(positions) + 1}"
        ident, n = base, 2
        while ident in seen:
            ident, n = f"{base}-{n}", n + 1
        seen.add(ident)
        start = game.board()
        positions.append(TestPosition(
            id=ident,
            chapter=chapter,
            game=title,
            fen=start.fen(),
            side_to_move="white" if start.turn == chess.WHITE else "black",
            solution_uci=uci,
            solution_san=san,
        ))
    return positions


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pgn", type=Path, help="puzzle PGN file")
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    positions = read_positions(args.pgn.read_text(encoding="utf-8", errors="replace"))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    payload = {"source": args.pgn.name, "count": len(positions), "positions": [asdict(p) for p in positions]}
    args.output.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {len(positions)} positions to {args.output}")


if __name__ == "__main__":
    main()
