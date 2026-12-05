# Chess AI Coach — instructions for Claude

- Read `GDD.md` before architectural decisions; read `docs/DECISIONS.md` too — where they differ, DECISIONS.md wins.
- Current state: Phase 1–2 done; working web prototype with an unverified local-LLM explanation. Next: Phase 3 (positional features).
- Key choices: local single user; Position Coach first; Stockfish depth 25, MultiPV 3;
  local LLM via Ollama (6–8 GB VRAM); FastAPI + plain HTML page; knowledge base = annotated PGN files, one per pattern.
- Build incrementally. Do not create modules for future phases before they are needed.
- Never fabricate engine evaluations or variations; engine output and strategic interpretation stay separate.
- Secrets go in `.env` (never committed); `.env.example` documents the variables.
- Run `pytest` after changes and report failures honestly.
- The developer is learning Python: explain unfamiliar concepts in plain language.
