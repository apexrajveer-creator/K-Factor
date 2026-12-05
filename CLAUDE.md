# K-factor (Chess AI Coach) — instructions for Claude

- Read `GDD.md` before architectural decisions; read `docs/DECISIONS.md` too — where they differ, DECISIONS.md wins.
- Current state: Phases 1–3 done; Apple-style (Liquid Glass) web prototype with streamed engine results, drag-and-drop, play vs Stockfish and PGN export; engine move symbols, Why/Why-not questions, coach levels and concept detectors; position assessment (type, static/dynamic, opponent's idea via null-move search, principles, direction) feeding the prompts; famous-moves benchmark in `benchmarks/`. Local-LLM answers are still not fact-checked. Next: Phase 4 (PGN knowledge base) or Phase 6 (claim checking).
- Key choices: local single user; Position Coach first; Stockfish depth 25, MultiPV 3;
  local LLM via Ollama (6–8 GB VRAM); FastAPI + plain HTML page (Apple style, green board); knowledge base = annotated PGN files, one per pattern.
- Build incrementally. Do not create modules for future phases before they are needed.
- Never fabricate engine evaluations or variations; engine output and strategic interpretation stay separate.
- Secrets go in `.env` (never committed); `.env.example` documents the variables.
- Run `pytest` after changes and report failures honestly.
- The developer is learning Python: explain unfamiliar concepts in plain language.
