# K-factor

A positional chess coach: an AI coach that explains positions like a strong human coach, for players around 1800–2300.
See `GDD.md` for the full design and `docs/DECISIONS.md` for choices that refine it.

## What works now (prototype)

- Apple-style local web page (light and dark): green chessboard with drag-and-drop or click-to-move,
  a promotion picker and sliding pieces, a toolbar, a large evaluation with a plain-words verdict, and
  Moves / Insights / Coach / Game tabs.
- Play against Stockfish at a chosen strength (1320–3190 Elo), with take-back, resign and a move list.
- Export the game as PGN (copy or download).
- Candidate moves stream in as Stockfish searches; tap one to step through its line on the board.
- Position profile (Phase 3): pawn structure, files, outposts, weak squares, bishops, king safety and
  material imbalances, detected mechanically and shown as facts, not verdicts.
- Stockfish analysis: top 3 moves at depth 25 (first moves in ~1 s, final in ~15–25 s).
- Coach explanation from a local model (Ollama, `qwen2.5:7b-instruct`), streamed as it is written (~75 s).
  **Not fact-checked yet**: the 7B model still makes concrete chess errors (see DECISIONS.md).
- Engine move symbols (!!, !, ?!, ?, ??) on candidates and position symbols (=, ⩲, ±, +−).
- Ask the coach "Why?" about a candidate, or "Why not…" about any move you play on the board,
  with follow-up questions.
- Coach levels (club / advanced / expert) and detected strategic concepts (Carlsbad, minority attack,
  hanging pawns, bad bishop, …) with definitions.
- Position assessment in the Insights tab: position type with reasons, static against dynamic features,
  the opponent's threat or plan (from a null-move engine search), direction of play and the principles to
  apply. The coach's explanation follows the same order.

## Setup (Windows)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # then set STOCKFISH_PATH if stockfish is not on PATH
```

Ollama must be running with the model pulled: `ollama pull qwen2.5:7b-instruct`.

## Run

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --port 8000
```

Open http://localhost:8000.

Command-line analysis without the web page:

```powershell
.\.venv\Scripts\python.exe -m chess_engine "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
```

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -m "not slow"   # quick
.\.venv\Scripts\python.exe -m pytest                 # includes a real depth-25 search
```

## Benchmark (famous moves)

Builds a test set from a PGN you own (facts only, saved in the gitignored `benchmarks/data/`),
then checks how often Stockfish finds the move:

```powershell
.\.venv\Scripts\python.exe -m benchmarks.build_brilliant_set "D:\path\to\course.pgn"
.\.venv\Scripts\python.exe -m benchmarks.check_engine --depth 18 --limit 40
```

## Layout

| Folder | Role |
|---|---|
| `chess_engine/` | Stockfish wrapper, FEN validation, verified candidate moves |
| `positional_analysis/` | Mechanical positional features (Phase 3) |
| `llm/` | Ollama client and prompt building (facts only) |
| `benchmarks/` | Test-set builder and engine check |
| `backend/` | FastAPI server and the static web page |
| `tests/` | pytest suite |
| `docs/` | decisions and phase plans |
