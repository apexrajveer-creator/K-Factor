# Phase 2 plan — Chess engine integration

**Status:** proposed, awaiting developer approval.
**Goal (GDD §8):** given a FEN, return valid engine analysis with multiple candidate moves and their variations.
**Settings (DECISIONS.md):** depth 25, 3 candidate moves.

---

## 1. What gets built

```text
chess_engine/
├── __init__.py      exports the public functions and types below
├── config.py        reads settings from .env (Stockfish path, threads, memory)
├── errors.py        the error types callers can catch
├── stockfish.py     starts/stops Stockfish and runs a search (the only file that talks to the engine)
└── analysis.py      turns a FEN into a clean PositionAnalysis result
```

Plus a small command for trying it by hand:

```powershell
python -m chess_engine "r1bq1rk1/pp2bppp/2n1pn2/3p4/2PP4/2N2N2/PP2BPPP/R2QKB1R w KQ - 0 9"
```

No new dependencies: `python-chess` already handles UCI, FEN, SAN and legality.

## 2. The result the rest of the app will receive

```python
analyse_position(fen: str, depth: int = 25, num_candidates: int = 3) -> PositionAnalysis
```

**PositionAnalysis**
| Field | Example | Notes |
|---|---|---|
| `fen` | normalised FEN | |
| `side_to_move` | `"white"` | |
| `status` | `"ok"` / `"checkmate"` / `"stalemate"` / `"insufficient_material"` | game-over positions return no candidates instead of an error |
| `candidates` | list of `CandidateMove` | best first; fewer than 3 if fewer legal moves exist |
| `depth_reached` | `25` | what the engine actually reached, never assumed |
| `engine` | `"Stockfish 19"` | from the engine itself |
| `elapsed_seconds` | `18.4` | |

**CandidateMove**
| Field | Example |
|---|---|
| `rank` | `1` |
| `uci` / `san` | `"f1e1"` / `"Re1"` |
| `score` | `Score` (below) |
| `pv_uci` / `pv_san` | `["f1e1", "c7c5", ...]` / `["Re1", "c5", ...]` |
| `pv_text` | `"9.Re1 c5 10.dxc5 Bxc5"` (Black to move: `"9...c5 10.Re1 ..."`) |

**Score**
- Stored **from White's point of view** (the chess convention: + is good for White), with a helper for the side-to-move view.
- Either centipawns (`cp=35` → shown `+0.35`) or mate (`mate=3` → `#3`, `mate=-2` → `#-2`). Never both.
- Plain numbers only; the words ("slightly better", "winning") are left to later phases so engine facts and interpretation stay separate.

All results are plain dataclasses, so they convert directly to JSON for the web page and the LLM later.

## 3. Input checking and errors

| Situation | Behaviour |
|---|---|
| Malformed FEN (typo, wrong field count) | `InvalidFENError` with the reason |
| Well-formed but illegal position (no king, 9 pawns, side not to move is in check, pawns on 1st/8th rank) | `IllegalPositionError` listing the problems (from `board.status()`) |
| Checkmate / stalemate / insufficient material | normal result, `status` set, empty `candidates` |
| Only 1–2 legal moves | returns that many candidates |
| Stockfish not found | `EngineNotFoundError` explaining how to set `STOCKFISH_PATH` |
| Stockfish crashes or hangs | `EngineError`; a time cap (default 120 s) stops a runaway search, and `depth_reached` reports honestly if it stopped early |

Every move in every line is replayed on a board before being returned; an illegal move raises `EngineError` rather than being passed on.

## 4. Engine settings (`.env`, all optional)

| Variable | Default | Why |
|---|---|---|
| `STOCKFISH_PATH` | already set | |
| `STOCKFISH_THREADS` | half your CPU cores | speeds up depth 25 without freezing the laptop |
| `STOCKFISH_HASH_MB` | 256 | engine memory; more helps deep searches |
| `STOCKFISH_MAX_SECONDS` | 120 | safety cap |

## 5. Tests

Fast tests use depth ~10 so the suite stays quick; one test marked `slow` runs a real depth-25 search and records the time.

- FEN validation: malformed, illegal (each rule above), valid with Black to move.
- Game-over: a checkmate, a stalemate, a bare-kings position.
- Forced positions: exactly one legal move → one candidate.
- Mate scoring: a known mate-in-2 position reports `#2` with a mating line.
- Every returned PV is legal and its SAN matches its UCI.
- Move numbering in `pv_text` for both White and Black to move.
- Scores are White-POV regardless of side to move.
- Candidates are distinct and ordered best-first.
- Missing Stockfish path gives `EngineNotFoundError`.

## 6. Done when

- `pytest` passes (including the slow depth-25 test).
- The command above prints 3 candidate moves with evaluations and lines for any legal FEN you give it.
- You have tried it on a few of your own positions and the output matches what Stockfish shows elsewhere.

## 7. Not in Phase 2

Positional features (Phase 3), wording of evaluations, the web page (Phase 7 — though the result format is ready for it), PGN games, caching of results, the LLM.

## 8. Open choices (defaults chosen unless you say otherwise)

1. Scores from White's view (standard) — alternative: side to move.
2. Engine stays running between analyses while the app is open (faster) — alternative: start it fresh each time.
3. Time cap 120 s.
