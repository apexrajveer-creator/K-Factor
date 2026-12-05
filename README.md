# Chess AI Coach

An AI chess coach that explains positions like a strong human coach, for players around 1800–2300.
See `GDD.md` for the full design and `docs/DECISIONS.md` for choices that refine it.

## What works now (prototype)

- Local web page: chessboard (click to move), FEN loading, undo, flip.
- Stockfish analysis: top 3 moves at depth 25 (~15–25 s), each with evaluation and line.
- Coach explanation from a local model (Ollama, `qwen2.5:7b-instruct`), streamed as it is written (~75 s).
  **Not fact-checked yet**: the 7B model still makes concrete chess errors (see DECISIONS.md).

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

## Layout

| Folder | Role |
|---|---|
| `chess_engine/` | Stockfish wrapper, FEN validation, verified candidate moves |
| `llm/` | Ollama client and prompt building (facts only) |
| `backend/` | FastAPI server and the static web page |
| `tests/` | pytest suite |
| `docs/` | decisions and phase plans |
