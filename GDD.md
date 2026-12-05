# CHESS AI COACH
## Product & Technical Design Document (GDD)

**Project:** Chess AI Coach
**Document version:** 1.0
**Status:** Initial development specification
**Target audience:** Advanced chess players, approximately 1800–2300 Elo
**Primary development tool:** Claude Code
**Primary language:** Python

---

# 1. PROJECT OVERVIEW

## 1.1 Vision

Build an AI-powered chess coach capable of explaining chess positions and games with the depth, precision, and contextual understanding of a strong human chess coach.

The application should go beyond identifying the best move. It should explain:

- Why a particular move is strong.
- What positional factors influence the decision.
- What each side is trying to achieve.
- Which candidate moves deserve consideration.
- Why apparently natural moves may be inaccurate.
- How plans evolve as the position changes.
- What long-term consequences follow from a decision.

The intended experience should resemble discussing a position with a strong positional chess player rather than receiving generic AI-generated commentary.

## 1.2 Core Problem

Existing chess analysis tools are excellent at calculating moves and identifying evaluations, but their explanations can be superficial.

A typical engine might say:

"White should play Re1 because it improves the rook."

The application should aim to explain:

"Re1 is useful because it prepares central expansion while maintaining pressure against the e-file. More importantly, it avoids committing the kingside pawns before Black has clarified the position. Black's most active counterplay comes from ...c5, so White should preserve the flexibility to respond to that break."

The second explanation is the standard this project aims to achieve.

## 1.3 Product Principles

1. Chess accuracy takes priority over eloquence.
2. Every explanation must be grounded in the actual position.
3. Engine calculations and strategic interpretation must remain separate.
4. Positional concepts must be evaluated contextually, not applied as rigid rules.
5. The system must explain the reasoning behind moves, not merely describe them.
6. Explanations should be appropriate for advanced players.
7. The application must acknowledge uncertainty rather than invent explanations.
8. Human chess knowledge should improve the system continuously.

---

# 2. TARGET USERS

## Primary audience

Players rated approximately 1800–2300 Elo.

These players generally understand basic chess principles and tactical patterns. They need explanations that go beyond introductory concepts.

They should be able to ask questions such as:

- Why is this apparently passive move the strongest?
- What is the strategic difference between these two candidate moves?
- Why should I avoid exchanging this bishop?
- Is this isolated pawn actually a weakness?
- What is the opponent threatening?
- What is the correct plan for each side?
- Why does the engine prefer this move despite its counterintuitive appearance?

## Secondary audience

- Chess coaches.
- Ambitious club players.
- Tournament players.
- Students studying positional chess.

---

# 3. CORE PRODUCT FEATURES

## 3.1 Position Coach

**Priority: MVP**

The user provides a chess position through:

- FEN input.
- A chessboard interface.
- Eventually, PGN navigation.

The application analyses the position and generates a detailed explanation.

Expected output:

1. Position overview.
2. Evaluation and whose position is preferable.
3. Important positional imbalances.
4. Tactical considerations.
5. Candidate moves.
6. Strategic explanation of each candidate.
7. Best continuation.
8. Plans for both sides.
9. Key lesson from the position.

The explanation must be specific to the position.

## 3.2 Candidate Move Analysis

**Priority: MVP**

The system must not simply provide the engine's first move. It should examine multiple candidate moves and explain their differences.

For each candidate:

- Engine evaluation.
- Principal variation.
- Strategic idea.
- Advantages.
- Drawbacks.
- Tactical consequences.
- Resulting positional changes.

The application should distinguish between best move, strong practical alternatives, inferior moves, and serious mistakes. It must not present every non-engine move as a blunder.

## 3.3 Positional Analysis

**Priority: MVP, developed incrementally**

The system should identify and interpret:

### Pawn structure
Isolated, doubled, backward, hanging and passed pawns; pawn majorities; pawn chains; pawn breaks; fixed pawn weaknesses; minority attacks.

### Piece activity
Good and bad bishops; knight outposts; misplaced pieces; open and semi-open files; rook activity; piece coordination; restricted pieces; space advantages.

### Strategic considerations
Weak squares; weak color complexes; king safety; prophylaxis; central control; initiative; exchanges; piece imbalances; long-term weaknesses; dynamic compensation.

Important: Detecting a positional feature does not automatically establish that it is good or bad. For example, an isolated queen's pawn may be a weakness in one position and a source of dynamic activity in another. The system must consider the complete position.

## 3.4 Game Coach

**Priority: Post-MVP**

The user uploads a PGN containing a complete game. The application should: parse the game; analyse important positions; identify critical decisions; detect changes in evaluation; identify missed opportunities; explain strategic mistakes; track how plans evolved; produce a structured game review.

It should not generate meaningless commentary for every move. It should focus on the important strategic and tactical moments.

## 3.5 Interactive Follow-up Questions

**Priority: Post-MVP**

Users should be able to ask questions about the explanation (e.g. "Why not exchange queens?", "What happens if Black plays ...c5?"). The system must preserve the position and analysis context throughout the conversation.

---

# 4. TECHNICAL ARCHITECTURE

The application should use multiple specialised components rather than expecting one language model to perform every task.

## 4.1 Stockfish Engine
**Responsibility:** Chess calculation — evaluation, best moves, multiple candidates (MultiPV), principal variations, tactical verification, depth info. Stockfish is the calculation engine, not the explanation engine. Use UCI through `python-chess`.

## 4.2 Positional Analysis Engine
**Responsibility:** Extract structured information from positions (pawn structures, piece placement, weak squares, open files, king safety, material imbalances, pawn breaks, piece activity). Returns structured information for the language model. Start with a small number of reliable features and expand through testing.

## 4.3 Chess Knowledge Base
**Responsibility:** Supply curated chess knowledge and examples: concept explanations, annotated positions and games, strategic principles, pawn structure examples, human-written insights, counterexamples to simplistic principles.

| Content | Format |
|---|---|
| Individual positions | FEN |
| Complete games | PGN |
| Structured annotations | JSON / JSONL |
| Chess concepts | Markdown |
| Searchable knowledge | PostgreSQL + pgvector |

Eventually use RAG. Human-written annotations must remain distinguishable from engine-generated information.

## 4.4 Language Model
**Responsibility:** Interpret evidence and communicate chess reasoning. Receives position info, engine evaluations, candidates, PVs, positional features, retrieved knowledge, and the user's question; produces a structured explanation. Must not invent evaluations, variations, or positional facts. Start with a hosted API; do not train a model from scratch.

## 4.5 Verification Layer
**Responsibility:** Prevent inaccurate explanations. Check: move legality; variations match engine output; evaluations represented correctly; positional claims supported; no contradiction with the position; no side-to-move confusion; no unsupported claims about threats or plans. Unverifiable claims are qualified or omitted.

---

# 5. PROPOSED TECHNOLOGY STACK

| Component | Technology |
|---|---|
| Programming language | Python |
| Chess library | python-chess |
| Chess engine | Stockfish |
| Backend | FastAPI |
| Database | PostgreSQL |
| Vector search | pgvector |
| LLM | Hosted model API |
| Embeddings | Suitable embedding model |
| Frontend | React / Next.js |
| Testing | pytest |
| Version control | Git |
| AI coding assistant | Claude Code |

The stack is a starting point, not a reason to add unnecessary complexity. Claude should recommend simpler alternatives when appropriate.

---

# 6. PROJECT STRUCTURE

Build this structure incrementally. Do not create empty modules for every future feature before they are needed.

```text
chess-ai-coach/
├── chess_engine/        (stockfish.py, analysis.py)
├── positional_analysis/ (pawn_structure.py, piece_activity.py, strategic_features.py)
├── chess_knowledge/     (concepts/, positions/, annotated_games/, datasets/)
├── llm/                 (prompts.py, explanation.py, verification.py)
├── backend/             (main.py)
├── tests/
├── docs/
├── .env, .gitignore, requirements.txt, README.md, CLAUDE.md, GDD.md
```

---

# 7. CHESS KNOWLEDGE AND ANNOTATION SYSTEM

## 7.1 Annotation Format (illustrative)

```json
{
  "id": "example_001",
  "category": "isolated_queen_pawn",
  "fen": "POSITION_FEN",
  "side_to_move": "white",
  "assessment": "Human assessment of the position",
  "positional_imbalances": [],
  "pawn_structure": [],
  "piece_activity": [],
  "plans_white": [],
  "plans_black": [],
  "opponent_threats": [],
  "candidate_moves": [],
  "best_move": {"move": "", "idea": "", "advantages": [], "drawbacks": [], "variations": []},
  "inferior_alternatives": [],
  "key_lesson": "",
  "annotation_source": "",
  "annotation_confidence": "high"
}
```

Claude should create and validate the actual schema before implementing ingestion.

## 7.2 Annotation Workflow

1. Save the FEN and source. 2. Analyse independently. 3. Identify imbalances. 4. Determine plans for both sides. 5. Identify candidate moves. 6. Analyse with Stockfish. 7. Compare engine and human assessment. 8. Write the explanation. 9. Record variations. 10. Save.

Goal: a small, excellent collection, not thousands of positions.

## 7.3 Initial Knowledge Categories

IQP positions; minority attacks; prophylaxis; good bishop vs good knight; positional exchange sacrifices; weak squares; pawn breaks; piece improvement; static vs dynamic advantages; strategic exchanges.

---

# 8. DEVELOPMENT ROADMAP

Development happens in stages; never build the whole application in one operation.

- **Phase 1 — Development environment.** Python, Git, Stockfish, VS Code, Claude Code, project dir, venv, dependencies. *Done when:* Python and Git work, Stockfish launches, Python talks to Stockfish, a basic test passes.
- **Phase 2 — Chess engine integration.** Stockfish wrapper; FEN input + validation; evaluations; multiple candidates; PVs; SAN/UCI; error handling. *Done when:* given a FEN, returns valid analysis with multiple candidates and variations.
- **Phase 3 — Positional feature extraction.** Pawn structure, open files, weak squares, piece activity, basic imbalances. *Done when:* returns a structured position profile (features do not by themselves determine the assessment).
- **Phase 4 — Knowledge base.** Schema, concept files, annotated positions, ingestion, retrieval, source info, human/engine separation. *Done when:* retrieves relevant concepts and positions for a supplied position.
- **Phase 5 — LLM integration.** Hosted API, secure credentials, prompts, grounded inputs, retrieval, structured explanations. *Done when:* a user gets a position-specific, grounded explanation.
- **Phase 6 — Verification & evaluation.** Validate moves/variations, consistency, benchmark, compare with human analysis, find hallucinations, improve. *Done when:* consistently accurate on a human-reviewed benchmark.
- **Phase 7 — User interface.** Board, FEN input, analysis, candidates, explanation panel, follow-ups. *Done when:* usable without a terminal.
- **Phase 8 — Game coach.** PGN upload, full-game analysis, critical moments, decision analysis, summary, training recommendations. *Done when:* produces a coherent strategic game report.

---

# 9. QUALITY AND EVALUATION

A fluent explanation is not necessarily a correct one. Build a benchmark of ~100–200 positions: quiet positional, tactical, pawn structures, prophylaxis, endgames, counterintuitive moves, multiple plausible candidates, near-equal evaluations, misleading static principles.

| Criterion | What to assess |
|---|---|
| Chess accuracy | Are the claims correct? |
| Strategic depth | Does it explain the underlying idea? |
| Specificity | Is it genuinely about this position? |
| Calculation | Are variations and tactical claims sound? |
| Candidate comparison | Does it explain meaningful alternatives? |
| Clarity | Can an advanced player follow the reasoning? |
| Practical usefulness | Does it teach something transferable? |

Human review by strong players and coaches is essential.

---

# 10. SECURITY, LICENSING AND DATA

- Never hardcode API keys; store secrets in environment variables.
- Never commit `.env`; keep it in `.gitignore`.
- No private API keys in frontend code.
- Avoid unnecessary collection of user data.
- Preserve source attribution; use appropriately licensed material; do not copy copyrighted book annotations without permission.
- Check Stockfish (GPLv3) licensing obligations before distributing with Stockfish.

---

# 11. CLAUDE CODE OPERATING RULES

## 11.1 General
Read GDD.md and CLAUDE.md; inspect code before editing; explain proposed implementation before substantial changes; work incrementally; preserve working functionality; avoid unnecessary dependencies; modular code with type hints and docstrings; write and run tests; report failures honestly; explain in beginner-friendly language; update docs when architecture changes.

## 11.2 Chess-specific
Never fabricate Stockfish evaluations or invent PVs; never call illegal moves legal; never confuse White's and Black's plans; never treat principles as absolute; separate engine evaluation from human interpretation; explain contextual relevance of features; preserve uncertainty; avoid generic explanations; prefer short and accurate over long and speculative.

## 11.3 Development
Never rewrite the project unnecessarily; never silently remove features; never ignore failing tests; never add a large dependency without explanation; no fine-tuning without an evaluation baseline; no frontend before the analysis pipeline is reliable; never assume the developer knows unfamiliar Python concepts.

---

# 12. PROJECT SUCCESS CRITERIA

1. Analyses arbitrary valid positions. 2. Generates multiple candidates. 3. Identifies relevant positional features. 4. Retrieves useful knowledge. 5. Explanations grounded in actual analysis. 6. Meaningful candidate comparison. 7. Plans for both sides. 8. Avoids generic/unsupported commentary. 9. Strong players find it useful. 10. Quality improves as the knowledge base grows.

The long-term objective is a genuinely useful chess learning tool, not another interface that simply wraps Stockfish and an LLM.

---

# 13. DEVELOPMENT PHILOSOPHY

**Human:** chess knowledge, strategic judgement, annotation, testing explanation quality, product decisions, final approval of chess behaviour.
**Claude Code:** architecture, implementation, engine integration, data processing, database, LLM integration, testing, debugging, documentation, frontend.

**Final principle: Build a reliable chess reasoning pipeline first. Build a polished application second.**
