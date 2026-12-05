"""Command line: python -m chess_engine "<FEN>" [--depth 25] [--candidates 3]"""

import argparse
import sys

from . import ChessEngineError, DEFAULT_CANDIDATES, DEFAULT_DEPTH, analyse_position


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyse a chess position with Stockfish.")
    parser.add_argument("fen", help="position in FEN notation (wrap it in quotes)")
    parser.add_argument("--depth", type=int, default=DEFAULT_DEPTH)
    parser.add_argument("--candidates", type=int, default=DEFAULT_CANDIDATES)
    args = parser.parse_args()

    try:
        result = analyse_position(args.fen, depth=args.depth, num_candidates=args.candidates)
    except ChessEngineError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"{result.side_to_move.capitalize()} to move")
    if result.status != "ok":
        print(f"Game over: {result.status.replace('_', ' ')}")
        return 0
    print(f"{result.engine}, depth {result.depth_reached}, {result.elapsed_seconds:.1f}s\n")
    for c in result.candidates:
        print(f"{c.rank}. {c.san:<8} {c.score.text:>7}   {c.pv_text}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
