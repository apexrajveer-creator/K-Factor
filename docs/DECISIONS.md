# Design decisions

Decisions made with the developer that refine or override `GDD.md`. Newest first within each section.
Date of first round: 2026-12-05.

## Scope
- **Users:** single user (the developer), running locally. No accounts, auth or hosting.
- **First feature:** Position Coach (single FEN). Game Coach (PGN review) comes after.

## Engine
- **Stockfish depth 25** per analysis (fixed depth, not time). Expect roughly 10–40 s per position with MultiPV 3.
- **3 candidate moves** by default (MultiPV = 3).

## Language model
- **Local model via Ollama** (overrides GDD §4.4 "hosted API" for now).
- Hardware: NVIDIA GPU, 6–8 GB VRAM → models of roughly 7B–8B parameters (quantized).
- Consequence: a small model is weaker at chess reasoning, so the model gets only
  pre-computed facts (engine lines, extracted features, retrieved annotations) and the
  verification layer (GDD §4.5) matters more. Keep the model behind a small interface so it can be swapped later.

## Explanations
- **Fixed sections**, following GDD §3.1: overview, evaluation, imbalances, tactics,
  candidate moves, best continuation, plans for both sides, key lesson.
- **Medium length: ~400–700 words.**

## Interface
- **Early UI:** FastAPI serving one plain HTML page with a ready-made board widget. No React/Node build until later.

## Knowledge base
- **Annotated PGN files, one per pattern** (e.g. `chess_knowledge/patterns/iqp.pgn`), written by the developer.
  Replaces the JSON annotation format of GDD §7.1 as the primary authoring format.
- Each entry starts from its teaching position (`[SetUp "1"]`, `[FEN "..."]`) and carries custom header tags:
  `[Pattern "..."]` (from a fixed list), `[Theme "..."]`, `[Source "..."]`, `[Confidence "..."]`.
- Lookup: patterns detected in the user's position → entries with matching `Pattern` tag.
- Plain files only; no database until the collection or search needs outgrow them.

## Positional analysis — first patterns (Phase 3)
1. Pawn structure basics: isolated, doubled, backward, passed pawns; pawn majorities.
2. Isolated queen's pawn.
3. Open / semi-open files, knight outposts, weak squares.
4. King safety (pawn shield, open lines to the king) and material imbalances.

## Prototype website (2026-12-05)
- At the developer's request, a working web prototype was built ahead of GDD order (Phase 2 + a basic
  Phase 5 explanation + an early Phase 7 page), before Phases 3, 4 and 6.
- Phase 2 is complete as planned in `docs/PHASE2_PLAN.md`. Measured: depth 25, MultiPV 3 ≈ 17–23 s.
- The evaluation verdict in the prompt ("Black is clearly better") is computed from the number with fixed
  thresholds (<0.30 equal, <0.70 slightly, <1.50 clearly, else winning), not by the model.
- Engine lines are cut to 10 half-moves in the prompt and 12 on the page (full line on hover).
- **Known quality gap:** qwen2.5 7B gets the evaluation and side right but still invents piece moves and
  plans (e.g. moving the wrong bishop, castling a side that has already castled). Expected fixes, in order:
  Phase 3 positional facts in the prompt, Phase 6 claim checking, then possibly a larger model.
