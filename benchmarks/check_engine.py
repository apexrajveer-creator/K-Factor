"""Check the engine layer against the brilliant-moves test set.

Usage:
    python -m benchmarks.check_engine --depth 18 --limit 40

For each position it reports whether Stockfish's top move (or one of its top
3) is the move actually played, and which symbol our rules give the played
move (ideally "!!" or "!"). This checks the engine settings and the symbol
rules; the coach is checked separately.
"""

from __future__ import annotations

import argparse
import collections
import json
import time

from chess_engine import StockfishEngine, analyse_move, analyse_position, judge_move, parse_fen

from .build_brilliant_set import DEFAULT_OUTPUT


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--depth", type=int, default=18)
    parser.add_argument("--limit", type=int, default=0, help="only the first N positions (0 = all)")
    args = parser.parse_args()

    data = json.loads(DEFAULT_OUTPUT.read_text(encoding="utf-8"))
    positions = data["positions"][: args.limit or None]
    top1 = top3 = 0
    symbols: collections.Counter[str] = collections.Counter()
    started = time.perf_counter()
    with StockfishEngine() as engine:
        for i, p in enumerate(positions, start=1):
            analysis = analyse_position(p["fen"], depth=args.depth, num_candidates=3, engine=engine)
            played = p["solution_uci"][0]
            ucis = [c.uci for c in analysis.candidates]
            top1 += ucis[:1] == [played]
            top3 += played in ucis
            move = next((c for c in analysis.candidates if c.uci == played), None)
            if move is None:
                move = analyse_move(p["fen"], played, depth=args.depth, engine=engine)
            best = analysis.candidates[0]
            second = analysis.candidates[1].score if len(analysis.candidates) > 1 and move.uci == best.uci else None
            j = judge_move(parse_fen(p["fen"]), move.score, best.score, line_uci=move.pv_uci,
                           second_best=second, is_best=move.uci == best.uci)
            symbols[j.symbol or "(none)"] += 1
            print(f"{i:3}/{len(positions)} {p['solution_san'][0]:8} engine {best.san:8} "
                  f"{j.symbol or '-':3} {j.label:45} {p['game'][:50]}")
    n = len(positions)
    print(f"\nTop move matches: {top1}/{n} ({100 * top1 / n:.0f}%), in top 3: {top3}/{n} ({100 * top3 / n:.0f}%)")
    print("Symbols given to the played move:", dict(symbols))
    print(f"Time: {time.perf_counter() - started:.0f}s at depth {args.depth}")


if __name__ == "__main__":
    main()
