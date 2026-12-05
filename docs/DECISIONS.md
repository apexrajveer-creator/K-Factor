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

## Name and visual design (2026-12-05, superseded below)
- The app is called **K-factor**.
- Bauhaus visual style. Colour carries meaning: yellow triangle / red square / blue circle = candidates
  1 / 2 / 3 (list markers and board arrows); red = errors; black/white evaluation bar.
- Flat geometric pieces drawn in SVG, standard shapes (no movement-based abstract set for now).
- Font: Century Gothic (ships with Windows), falling back to Futura / Jost / system sans. No web fonts, works offline.
- Decoration stays in the masthead and panel headers; the board and text stay plain.

## Phase 3 — positional features (2026-12-05)
- Package `positional_analysis/`: pawn structure, files, outposts, weak squares, bishops, restricted minor
  pieces, king safety (incl. king placement and castling rights), material imbalances.
- Definitions are deliberately simple and documented in code, e.g. "can a pawn ever attack this square"
  ignores blockades; weak squares only cover c–f files on a side's 3rd/4th ranks; restricted = minor piece
  off its start square with ≤2 squares.
- One `PositionProfile.rows()` table feeds both the web page and the prompt, so the coach sees exactly
  what the user sees.
- Result: the coach now uses correct facts (semi-open files, IQP, king placement) but a 7B model still
  misapplies them (e.g. "Re1 controls the d-file", suggesting castling after castling). The next real
  gains need Phase 6 claim checking, a structured (JSON) output the checker can verify, or a larger model.

## Apple-style redesign (2026-12-05) — replaces the Bauhaus design
- Visual language: Apple's current "Liquid Glass" style. Glass (blur + translucency) only on floating
  controls (bottom toolbar, line-preview pill); text sits on solid surfaces for readability. Glass turns
  solid when the system asks for reduced transparency.
- Layout: board as the hero (rounded, shadowed) with a floating glass toolbar; evaluation as one large
  number + plain-words verdict; right-hand inspector with Moves | Insights | Coach tabs.
- Colour: neutral system greys, one blue accent, light and dark mode following the system setting.
  The board keeps a green theme (cream/green squares).
- Font: system font stack (San Francisco on Apple devices, Segoe UI Variable on Windows). No Apple
  logos, icons or fonts are bundled.
- Interaction: tap a candidate to expand its line; tap a move (or use ← →) to preview the position on the
  board; Esc / Done returns. Space = analyse, F = flip. Pieces slide when moved.
- Engine results stream (`POST /api/analyse/stream`, newline-delimited JSON): candidates appear from
  depth 6 and refine until the final snapshot. Stockfish runs in its own thread; leaving or changing the
  position stops the search.
- Pieces: the classic "cburnett" set by Colin M.L. Burnett (GPLv2+), downloaded unmodified from the
  Lichess project with the developer's approval; credit in `backend/static/pieces/cburnett/README.md`.
  GPL terms apply if the app is ever distributed (as they already do for Stockfish).

## Play and record games (2026-12-05)
- Board input: drag-and-drop or click-to-move; a promotion picker offers queen, knight, rook or bishop
  (no more automatic queen).
- The page keeps the game's move list from the starting position; Undo steps back one move.
- Export: the whole game as PGN (headers Event/Site/Date/White/Black/Result, plus SetUp/FEN when the
  game did not start from the normal position), with Copy and Download .pgn. Built by `POST /api/pgn`,
  which replays and checks every move.
- Play vs Stockfish (Game tab): choose White, Black or random, and a strength from 1320 to 3190 Elo
  (Stockfish's own `UCI_LimitStrength`/`UCI_Elo` limits, ~0.8 s per move). The bot uses a second,
  small Stockfish process (1 thread, 64 MB) so it never waits on the analysis engine. Take back
  removes your last move and the bot's reply; Resign records the result.

## Less generic coaching (2026-12-05)
Feedback from the owner (2200): the annotations were too generic. Changes:
- **Move symbols come from the engine, never from the model.** Loss is measured in win chance
  (Lichess formula, cp capped at ±1000, mate = 100/0): `??` loses ≥30 %, `?` ≥20 %, `?!` ≥10 %.
  `!` = best move whose nearest rival loses ≥20 %; `!!` = such a move that also sacrifices material
  (≥2 points down after the reply and still down a move later). Position symbols (=, ⩲/⩱, ±/∓, +−/−+)
  use the verdict thresholds 30/70/150 cp. Code: `chess_engine/judgement.py`.
  Because the scale is win chance, dropping 1.5 pawns at +8 is not marked, while the same loss at 0.00 is.
- **Why / Why not.** "Why?" on a candidate, or "Why not…" then a move on the board, compares that move
  with the best one (`chess_engine/compare.py`: eval gap, engine refutation, material over the next
  6 plies, profile changes) and the coach answers from those facts only. Follow-up questions reuse
  the comparison. Endpoints: `/api/move/compare`, `/api/move/explain`.
- **Coach levels:** club, advanced, expert (default expert, remembered in the browser). The level
  changes style and vocabulary only; the fact rules are identical.
- **Vocabulary and concept detectors** (`positional_analysis/concepts.py`): hanging pawns, Carlsbad
  structure and minority attack, pawn majorities, protected passed pawns, space advantage, weak colour
  complex, bad bishop, good knight vs bad bishop, opposite-side castling, open-file control. The model
  may use a structural term only when the detector reported it; idea terms (prophylaxis, pawn break,
  initiative, zwischenzug) are allowed freely. Terms are underlined in the answer with their definition.
- **Benchmark test set:** `benchmarks/build_brilliant_set.py` reads a course PGN the developer owns and
  keeps only facts (FEN, solution moves, game name) in `benchmarks/data/` (gitignored). The course's
  commentary is copyrighted and is never copied. `benchmarks/check_engine.py` measures how often
  Stockfish finds the famous move: depth 16 on 40 positions → top-1 75 %, top-3 82 %; symbols
  none 22, `!!` 7, `!` 7, `?!` 3, `?` 1. Many famous moves get no symbol because another move also wins.
- Known limit: the local 7B model still makes concrete errors in its answers (in testing it invented a
  capture and mixed up whose pawn was on c2). Remedy is Phase 6 claim checking or a stronger model.

## Thinking order and wider vocabulary (2026-12-06)
Source: the owner's "chess thinking methodology" and keyword list (Recognise → Evaluate → Opponent →
Principles → Calculate → Decide). Neither file is copied into the app: the principle checklists in
`positional_analysis/assessment.py` are short reminders written for K-factor.
- **Assessment** (`positional_analysis/assessment.py`, `POST /api/assessment`): every label comes from a fixed
  rule and carries its reason.
  - Phase: opening / middlegame / endgame (by material and development).
  - Position types (can overlap): positional, attacking (opposite-side castling or an exposed king), defensive
    (eval ≥ 0.70 against a side, or a mate threat), complex (≥ 2 checks/captures in the first 4 half-moves of
    the main line, eval under 3.00), critical (next-best move loses ≥ 10 % win chance; ≥ 20 % = only move),
    pawn / minor-piece / other endgame.
  - Static against dynamic: every detected concept is labelled lasting or temporary.
  - Direction of play from the eval for the side to move: ahead (play safely, trade when the edge is lasting),
    behind (seek counterplay and complications), equal (seek imbalances).
  - One principle checklist per type: defence, middlegame, strategic, pawn endgame, minor-piece endgame,
    endgame, or calculation for complex positions.
- **Opponent's idea** (`chess_engine/threat.py`): a null-move search (the side to move "passes", depth 16).
  Its best move is the opponent's threat; ignoring it costing ≥ 10 % win chance makes it a "threat",
  a mate makes it a "mate threat", otherwise it is the opponent's "plan". Skipped when in check.
- The explanation now has seven sections: Position type, Evaluation (static and dynamic), The opponent's
  idea, Candidate moves, Best continuation, Direction of play, Key lesson. Why/Why-not answers get the
  assessment too.
- The keyword list (~900 terms) is not pasted into prompts: unrestricted jargon would make a 7B model sound
  advanced while being wrong more often. 12 more detectors were added (connected and outside passed pawns,
  locked/open centre, development lead, king in the centre, rook on the 7th, doubled rooks, fianchetto,
  knight on the rim, back-rank weakness, loose pieces) and 9 more free idea terms (worst-placed piece, two
  weaknesses, counterplay, compensation, static/dynamic advantage, blockade, overprotection, simplification).
- Bad bishop now needs a fixed own pawn *in front of* the bishop: a bishop outside its chain is active.
- Tested on a Carlsbad position: the threat search found ...Bxb4 (−1.80 if ignored) and Stockfish's best move
  Qb3 meets it; the coach's answer followed the seven sections and named the threat, but still erred on
  details (called Black's loose Nc3 a White asset, claimed Qb1 and Rb1 leave b4 undefended). Prompt rules
  were added for both; the 7B limit remains.
