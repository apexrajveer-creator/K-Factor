"use strict";

const START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
const FILES = "abcdefgh";
const NONE = "—";
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// ---------------------------------------------------------------- pieces
// cburnett set by Colin M.L. Burnett (GPLv2+), see /static/pieces/cburnett/README.md
const PIECE_DIR = "/static/pieces/cburnett";
const pieceSrc = (symbol) => `${PIECE_DIR}/${symbol === symbol.toUpperCase() ? "w" : "b"}${symbol.toUpperCase()}.svg`;
const pieceImg = (symbol) => `<img class="pc" src="${pieceSrc(symbol)}" alt="" draggable="false">`;
for (const s of "KQRBNPkqrbnp") { const img = new Image(); img.src = pieceSrc(s); }

// ---------------------------------------------------------------- state
const state = {
  // current position (from the server)
  fen: START_FEN, turn: "white", status: "ok", result: "*", inCheck: false, legal: [], profile: null,
  // game record: moves played from startFen; each {uci, san, before}
  startFen: START_FEN, moves: [],
  // board view
  flipped: false, selected: null,
  // engine analysis
  analysis: null, assessment: null, depth: 25, activeRank: null, hoverRank: null, previewPly: null,
  analysing: false, explaining: false, controller: null,
  // playing against Stockfish
  game: { active: false, over: false, player: "white", elo: 1800, resigned: null, thinking: false, id: 0 },
  colorChoice: "white",
  // coach
  level: localStorage.getItem("kfactor-level") || "expert",
  vocab: {},                 // term key -> {name, definition}
  askMode: false,            // next board move is a "Why not?" question instead of a move
  question: null,            // {kind, uci, san, controller}
  tab: "moves",
};
const $ = (id) => document.getElementById(id);

// ---------------------------------------------------------------- helpers
async function api(path, body, signal) {
  const res = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  });
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const data = await res.json();
      detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
    } catch { /* not JSON */ }
    throw new Error(detail);
  }
  return res;
}

function parseBoard(fen) {
  const map = {};
  fen.split(" ")[0].split("/").forEach((row, i) => {
    let file = 0;
    for (const ch of row) {
      if (/\d/.test(ch)) { file += Number(ch); continue; }
      map[FILES[file] + (8 - i)] = ch;
      file += 1;
    }
  });
  return map;
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
const capitalise = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const colourToMove = (fen) => (fen.split(" ")[1] === "w" ? "white" : "black");

function renderMarkdown(md) {
  const inline = (t) => escapeHtml(t)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*])\*([^*\s][^*]*?)\*/g, "$1<em>$2</em>");
  const out = [];
  let list = null;
  const closeList = () => { if (list) { out.push(`</${list}>`); list = null; } };
  for (const raw of md.split("\n")) {
    const line = raw.trimEnd();
    let m;
    if ((m = line.match(/^#{1,6}\s+(.*)/))) { closeList(); out.push(`<h3>${inline(m[1])}</h3>`); }
    else if ((m = line.match(/^\s*[-*]\s+(.*)/))) {
      if (list !== "ul") { closeList(); out.push("<ul>"); list = "ul"; }
      out.push(`<li>${inline(m[1])}</li>`);
    } else if ((m = line.match(/^\s*\d+\.\s+(.*)/))) {
      if (list !== "ol") { closeList(); out.push("<ol>"); list = "ol"; }
      out.push(`<li>${inline(m[1])}</li>`);
    } else if (line.trim() === "") { closeList(); }
    else { closeList(); out.push(`<p>${inline(line)}</p>`); }
  }
  closeList();
  return out.join("");
}

// Move labels with numbers, e.g. [{n:"10.", san:"Re1"}, {n:"", san:"b6"}, ...]
function numberedMoves(sans, fen) {
  const fields = fen.split(" ");
  let num = Number(fields[5]);
  let white = fields[1] === "w";
  return sans.map((san, i) => {
    let label;
    if (white) label = { n: `${num}.`, san };
    else { label = { n: i === 0 ? `${num}…` : "", san }; num += 1; }
    white = !white;
    return label;
  });
}

// ---------------------------------------------------------------- board drawing
const activeCandidate = () => state.analysis?.candidates.find((c) => c.rank === state.activeRank) || null;
const inPreview = () => state.previewPly !== null && activeCandidate() !== null;
const lastMoveUci = () => (state.moves.length ? state.moves[state.moves.length - 1].uci : null);

function displayed() {
  if (inPreview()) {
    const c = activeCandidate();
    return { fen: c.pv_fens[state.previewPly], lastMove: c.pv_uci[state.previewPly] };
  }
  return { fen: state.fen, lastMove: lastMoveUci() };
}

function squareXY(sq) {
  const file = FILES.indexOf(sq[0]);
  const rank = Number(sq[1]);
  return state.flipped ? [7 - file + 0.5, rank - 0.5] : [file + 0.5, 8 - rank + 0.5];
}

const targetsFrom = (from) => state.legal.filter((m) => m.uci.slice(0, 2) === from).map((m) => m.uci.slice(2, 4));

function renderBoard(animate = null) {
  const { fen, lastMove } = displayed();
  const preview = inPreview();
  const pieces = parseBoard(fen);
  const targets = !preview && state.selected ? new Set(targetsFrom(state.selected)) : new Set();
  const last = lastMove ? [lastMove.slice(0, 2), lastMove.slice(2, 4)] : [];
  const kingInCheck = !preview && state.inCheck ? (state.turn === "white" ? "K" : "k") : null;

  const cells = [];
  for (let r = 0; r < 8; r++) {
    for (let f = 0; f < 8; f++) {
      const file = state.flipped ? 7 - f : f;
      const rank = state.flipped ? r + 1 : 8 - r;
      const sq = FILES[file] + rank;
      const piece = pieces[sq];
      const cls = ["sq", (file + rank) % 2 === 1 ? "dark" : "light"];
      if (last.includes(sq)) cls.push("last");
      if (!preview && sq === state.selected) cls.push("selected");
      if (targets.has(sq)) cls.push("target");
      if (piece) cls.push("occupied");
      if (piece && piece === kingInCheck) cls.push("check");
      let html = piece ? pieceImg(piece) : "";
      if (r === 7) html += `<span class="coord coord-file">${FILES[file]}</span>`;
      if (f === 0) html += `<span class="coord coord-rank">${rank}</span>`;
      cells.push(`<div class="${cls.join(" ")}" data-sq="${sq}">${html}</div>`);
    }
  }
  const board = $("board");
  board.innerHTML = cells.join("");
  board.classList.toggle("preview", preview);
  if (animate) animatePiece(animate.slice(0, 2), animate.slice(2, 4));
  renderArrows();
  renderPreviewPill();
}

// Slide the moved piece from its old square (FLIP technique).
function animatePiece(from, to) {
  if (reduceMotion) return;
  const el = document.querySelector(`[data-sq="${to}"] .pc`);
  if (!el) return;
  const [x1, y1] = squareXY(from), [x2, y2] = squareXY(to);
  const size = $("board").getBoundingClientRect().width / 8;
  el.style.transition = "none";
  el.style.transform = `translate(${(x1 - x2) * size}px, ${(y1 - y2) * size}px)`;
  el.getBoundingClientRect();
  el.style.transition = "transform 220ms cubic-bezier(0.2, 0.9, 0.25, 1.05)";
  el.style.transform = "";
}

function renderArrows() {
  const svg = $("arrows");
  const cands = state.analysis && !inPreview() ? state.analysis.candidates : [];
  const focus = state.hoverRank ?? state.activeRank;
  const lines = cands.slice().reverse().map((c) => {
    const [x1, y1] = squareXY(c.uci.slice(0, 2));
    const [tx, ty] = squareXY(c.uci.slice(2, 4));
    const len = Math.hypot(tx - x1, ty - y1);
    const k = (len - 0.3) / len;
    const x2 = x1 + (tx - x1) * k, y2 = y1 + (ty - y1) * k;
    const base = [0.9, 0.5, 0.32][c.rank - 1] ?? 0.3;
    const op = focus === null ? base : focus === c.rank ? 0.95 : 0.1;
    return `<g opacity="${op}"><line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="var(--accent)" stroke-width="0.16" stroke-linecap="round" marker-end="url(#ah)"/></g>`;
  }).join("");
  svg.innerHTML = `<defs><marker id="ah" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="3.2" markerHeight="3.2" orient="auto">` +
    `<path d="M0 0 L10 5 L0 10 Z" fill="var(--accent)" stroke="none"/></marker></defs>${lines}`;
}

function renderPreviewPill() {
  const pill = $("preview-pill");
  if (!inPreview()) { pill.hidden = true; return; }
  const c = activeCandidate();
  const moves = numberedMoves(c.pv_san, state.analysis.fen).slice(0, state.previewPly + 1);
  const text = moves.slice(-4).map((m) => `${m.n}${m.n.endsWith(".") ? " " : ""}${m.san}`).join(" ");
  $("preview-text").textContent = `${moves.length > 4 ? "… " : ""}${text}`;
  pill.hidden = false;
}

function turnText() {
  const mover = state.turn === "white" ? "White" : "Black";
  return {
    ok: `${mover} to move${state.inCheck ? " · check" : ""}`,
    checkmate: `Checkmate · ${state.turn === "white" ? "Black" : "White"} wins`,
    stalemate: "Stalemate",
    insufficient_material: "Draw · insufficient material",
  }[state.status] || `Game over · ${state.status.replace(/_/g, " ")}`;
}

function renderEval() {
  const a = state.analysis;
  const num = $("eval-num"), cap = $("eval-caption"), prog = $("progress");
  if (!a || !a.candidates.length) {
    num.textContent = "–";
    num.style.fontSize = "";
    cap.textContent = turnText();
    prog.hidden = !state.analysing;
    if (state.analysing) $("progress-bar").style.width = "4%";
    return;
  }
  const s = a.candidates[0].score;
  num.textContent = s.mate !== null ? `${s.mate > 0 ? "White" : "Black"} mates in ${Math.abs(s.mate)}` : s.text;
  num.style.fontSize = s.mate !== null ? "28px" : "";
  if (a.final) {
    cap.innerHTML = `<span class="eval-symbol">${escapeHtml(a.eval_symbol || "")}</span>${escapeHtml(capitalise(a.verdict))} · depth ${a.depth_reached}`;
    prog.hidden = true;
  } else {
    cap.textContent = `Searching · depth ${a.depth_reached} of ${state.depth}`;
    prog.hidden = false;
    $("progress-bar").style.width = `${Math.min(100, (a.depth_reached / state.depth) * 100)}%`;
  }
}

// ---------------------------------------------------------------- position and moves
function applyPosition(data, animate = null) {
  stopAnalysis();
  Object.assign(state, {
    fen: data.fen, turn: data.turn, status: data.status, result: data.result, inCheck: data.in_check,
    legal: data.legal_moves, selected: null, profile: data.profile,
  });
  setAskMode(false);
  closeQuestion();
  clearAnalysis();
  renderBoard(animate);
  renderEval();
  renderInsights();
  renderGame();
}

// Load a position as a fresh start (FEN box, start button). Ends any game.
async function loadPosition(fen) {
  $("board-error").textContent = "";
  try {
    const data = await (await api("/api/position", { fen })).json();
    endGameSilently();
    state.startFen = data.fen;
    state.moves = [];
    applyPosition(data);
    return true;
  } catch (err) {
    $("board-error").textContent = err.message;
    return false;
  }
}

// Play one move on the board and record it.
async function playMove(uci, animate = true) {
  $("board-error").textContent = "";
  const before = state.fen;
  try {
    const data = await (await api("/api/position", { fen: before, move: uci })).json();
    state.moves.push({ uci: data.last_move.uci, san: data.last_move.san, before });
    applyPosition(data, animate ? uci : null);
    if (state.game.active && !state.game.over) afterPlayerMove();
  } catch (err) {
    $("board-error").textContent = err.message;
    renderBoard();
  }
}

// Go back to an earlier point in the game (keeps the moves before it).
async function rewindTo(index) {
  const target = state.moves[index];
  if (!target) return;
  const data = await (await api("/api/position", { fen: target.before })).json();
  state.moves = state.moves.slice(0, index);
  applyPosition(data);
}

async function undo() {
  if (!state.moves.length) return;
  if (state.game.active) { await takeBack(); return; }
  await rewindTo(state.moves.length - 1);
}

// ---------------------------------------------------------------- input: click, drag, promotion
function canMove() {
  if (inPreview() || state.status !== "ok") return false;
  if (state.askMode) return true;   // asking about a move never plays it, so any legal move may be asked about
  if (state.game.active) return !state.game.over && !state.game.thinking && state.turn === state.game.player;
  return true;
}
const movable = (sq) => canMove() && targetsFrom(sq).length > 0;

async function tryMove(from, to, dragged) {
  const options = state.legal.filter((m) => m.uci.slice(0, 2) === from && m.uci.slice(2, 4) === to);
  if (!options.length) return false;
  let uci = options[0].uci;
  if (options.length > 1) {                                   // pawn promotion: ask which piece
    const piece = await choosePromotion(to);
    if (!piece) { state.selected = null; renderBoard(); return false; }
    uci = from + to + piece;
  }
  state.selected = null;
  if (state.askMode) {              // "Why not my move?": ask instead of playing
    setAskMode(false);
    renderBoard();
    askAbout(uci, "why_not");
    return true;
  }
  await playMove(uci, !dragged);
  return true;
}

// Show four pieces in a column over the promotion square; resolves to q/n/r/b, or null if cancelled.
function choosePromotion(to) {
  return new Promise((resolve) => {
    const promo = $("promo");
    const white = state.turn === "white";
    const [x, y] = squareXY(to);
    const fromTop = y < 4;                       // target on the top edge: stack downwards
    const col = document.createElement("div");
    col.className = `promo-col glass${fromTop ? "" : " up"}`;
    col.style.left = `calc(var(--sq) * ${x - 0.5})`;
    col.style.top = fromTop ? `calc(var(--sq) * ${y - 0.5})` : `calc(var(--sq) * ${y - 3.5})`;
    for (const p of ["q", "n", "r", "b"]) {
      const symbol = white ? p.toUpperCase() : p;
      const b = document.createElement("button");
      b.type = "button";
      b.setAttribute("aria-label", { q: "Queen", n: "Knight", r: "Rook", b: "Bishop" }[p]);
      b.innerHTML = `<img src="${pieceSrc(symbol)}" alt="">`;
      b.addEventListener("click", (e) => { e.stopPropagation(); finish(p); });
      col.appendChild(b);
    }
    promo.innerHTML = "";
    promo.appendChild(col);
    promo.hidden = false;
    col.querySelector('[aria-label="Queen"]').focus();
    const onKey = (e) => { if (e.key === "Escape") { e.stopPropagation(); finish(null); } };
    const onBackdrop = (e) => { if (e.target === promo) finish(null); };
    function finish(choice) {
      promo.hidden = true;
      promo.innerHTML = "";
      document.removeEventListener("keydown", onKey, true);
      promo.removeEventListener("pointerdown", onBackdrop);
      resolve(choice);
    }
    document.addEventListener("keydown", onKey, true);
    promo.addEventListener("pointerdown", onBackdrop);
  });
}

// Pointer handling: a press either starts a drag or, if released in place, acts as a click.
let drag = null;
const squareAt = (x, y) => document.elementFromPoint(x, y)?.closest?.("#board .sq")?.dataset.sq ?? null;

$("board").addEventListener("pointerdown", (e) => {
  if (e.button !== 0) return;
  const sq = e.target.closest(".sq")?.dataset.sq;
  if (!sq || !canMove()) return;
  if (state.selected && targetsFrom(state.selected).includes(sq)) {   // click-to-move onto a target
    tryMove(state.selected, sq, false);
    return;
  }
  if (!movable(sq)) {
    if (state.selected) { state.selected = null; renderBoard(); }
    return;
  }
  const wasSelected = state.selected === sq;
  state.selected = sq;
  renderBoard();
  drag = { from: sq, startX: e.clientX, startY: e.clientY, moved: false, wasSelected, ghost: null, hover: null };
  $("board").setPointerCapture(e.pointerId);
  e.preventDefault();
});

$("board").addEventListener("pointermove", (e) => {
  if (!drag) return;
  if (!drag.moved && Math.hypot(e.clientX - drag.startX, e.clientY - drag.startY) < 5) return;
  if (!drag.moved) {
    drag.moved = true;
    const origin = document.querySelector(`[data-sq="${drag.from}"]`);
    const img = origin.querySelector(".pc");
    const size = origin.getBoundingClientRect().width * 0.92;
    drag.ghost = document.createElement("img");
    drag.ghost.src = img.src;
    drag.ghost.className = "drag-ghost";
    drag.ghost.style.width = drag.ghost.style.height = `${size}px`;
    document.body.appendChild(drag.ghost);
    origin.classList.add("drag-origin");
  }
  drag.ghost.style.left = `${e.clientX}px`;
  drag.ghost.style.top = `${e.clientY}px`;
  const over = squareAt(e.clientX, e.clientY);
  if (over !== drag.hover) {
    document.querySelector(".sq.drop-hover")?.classList.remove("drop-hover");
    if (over && targetsFrom(drag.from).includes(over)) document.querySelector(`[data-sq="${over}"]`).classList.add("drop-hover");
    drag.hover = over;
  }
});

function endDrag(e, cancelled) {
  if (!drag) return;
  const d = drag;
  drag = null;
  d.ghost?.remove();
  document.querySelector(".sq.drop-hover")?.classList.remove("drop-hover");
  document.querySelector(".sq.drag-origin")?.classList.remove("drag-origin");
  if (cancelled) { renderBoard(); return; }
  if (d.moved) {
    const to = squareAt(e.clientX, e.clientY);
    if (to && to !== d.from && targetsFrom(d.from).includes(to)) { tryMove(d.from, to, true); return; }
    renderBoard();                                           // dropped elsewhere: snap back, keep selection
    return;
  }
  if (d.wasSelected) { state.selected = null; renderBoard(); } // second click on the same piece deselects
}
$("board").addEventListener("pointerup", (e) => endDrag(e, false));
$("board").addEventListener("pointercancel", (e) => endDrag(e, true));

// ---------------------------------------------------------------- analysis (streamed)
function clearAnalysis() {
  Object.assign(state, { analysis: null, assessment: null, activeRank: null, hoverRank: null, previewPly: null });
  $("candidates").innerHTML = "";
  $("moves-empty").hidden = false;
  $("engine-meta").textContent = "";
  $("engine-error").textContent = "";
  updateAskRow();
  $("explanation").innerHTML = "";
  $("explain-error").textContent = "";
  $("coach-note").hidden = true;
  updateCoachState();
}

function stopAnalysis() {
  if (state.controller) state.controller.abort();
  state.controller = null;
  state.analysing = false;
  $("btn-analyse").disabled = false;
}

async function analyse() {
  if (state.status !== "ok") {
    $("engine-error").textContent = "The game is over in this position, so there is nothing to analyse.";
    selectTab("moves");
    return;
  }
  stopAnalysis();
  clearAnalysis();
  selectTab("moves");
  const controller = new AbortController();
  state.controller = controller;
  state.analysing = true;
  $("btn-analyse").disabled = true;
  $("moves-empty").hidden = true;
  renderEval();
  const fen = state.fen;
  try {
    const res = await api("/api/analyse/stream", { fen, depth: state.depth }, controller.signal);
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let nl;
      while ((nl = buffer.indexOf("\n")) >= 0) {
        const line = buffer.slice(0, nl).trim();
        buffer = buffer.slice(nl + 1);
        if (!line) continue;
        const msg = JSON.parse(line);
        if (msg.error) { $("engine-error").textContent = msg.error; continue; }
        if (fen !== state.fen) return;
        state.analysis = msg;
        renderCandidates();
        renderEval();
        renderArrows();
        if (msg.final) {
          $("engine-meta").textContent = `${msg.engine} · depth ${msg.depth_reached} · ${msg.elapsed_seconds}s`;
          loadAssessment(fen);
        }
      }
    }
  } catch (err) {
    if (err.name !== "AbortError") $("engine-error").textContent = err.message;
  } finally {
    if (state.controller === controller) {
      state.controller = null;
      state.analysing = false;
      $("btn-analyse").disabled = false;
      if (!state.analysis) $("moves-empty").hidden = false;
      renderEval();
      updateCoachState();
    }
  }
}

// Position type, static/dynamic features, the opponent's idea and the principles (one extra short search).
async function loadAssessment(fen) {
  try {
    const res = await api("/api/assessment", { fen, depth: state.depth });
    const data = await res.json();
    if (fen !== state.fen) return;
    state.assessment = data;
    renderInsights();
  } catch { /* the insights simply show without the assessment */ }
}

const NAG_CLASS = { "!!": "brilliant", "!": "only", "?!": "inaccuracy", "?": "mistake", "??": "blunder" };
function nagBadge(j) {
  if (!j || !j.symbol) return "";
  return `<span class="nag nag-${NAG_CLASS[j.symbol]}" title="${escapeHtml(j.label)}">${escapeHtml(j.symbol)}</span>`;
}

function renderCandidates() {
  const a = state.analysis;
  updateAskRow();
  $("candidates").innerHTML = a.candidates.map((c) => {
    const moves = numberedMoves(c.pv_san, a.fen);
    const previewText = moves.slice(0, 10).map((m) => `${m.n}${m.n.endsWith(".") ? " " : ""}${m.san}`).join(" ");
    const chips = moves.slice(0, 16).map((m, i) =>
      `<button class="chip${state.activeRank === c.rank && state.previewPly === i ? " on" : ""}" data-ply="${i}" type="button">` +
      `${m.n ? `<span class="n">${escapeHtml(m.n)}</span>` : ""}${escapeHtml(m.san)}</button>`).join("");
    const j = c.judgement || {};
    const why = a.final ? `<button class="why" type="button" data-why="${c.uci}" title="Ask the coach why ${escapeHtml(c.san)}">Why?</button>` : "";
    return `<li class="row r${c.rank}${state.activeRank === c.rank ? " active" : ""}" data-rank="${c.rank}">
      <div class="row-main${why ? " has-why" : ""}">
        <span class="rank">${c.rank}</span>
        <span class="san">${escapeHtml(c.san)}${nagBadge(j)}</span>
        ${why}
        <span class="score">${escapeHtml(c.score.text)}</span>
      </div>
      <div class="line-preview">${escapeHtml(previewText)}</div>
      <div class="chips">${chips}</div>
      <div class="hint">Tap a move to see the position. ← → to step, Esc to return.</div>
    </li>`;
  }).join("");
  $("moves-empty").hidden = true;
}

function setActive(rank) {
  state.activeRank = state.activeRank === rank ? null : rank;
  state.previewPly = null;
  renderCandidates();
  renderBoard();
}

function setPreview(ply, animateForward = false) {
  const c = activeCandidate();
  if (!c) return;
  const prev = state.previewPly;
  state.previewPly = ply === null || ply < 0 ? null : Math.min(ply, c.pv_fens.length - 1);
  const forward = animateForward && state.previewPly !== null && (prev === null ? state.previewPly === 0 : state.previewPly === prev + 1);
  renderCandidates();
  renderBoard(forward ? c.pv_uci[state.previewPly] : null);
}

// ---------------------------------------------------------------- insights
const INSIGHTS = [
  ["Isolated queen's pawn", "Isolated queen's pawn"],
  ["Passed", "Passed pawns"],
  ["Backward", "Backward pawns"],
  ["Doubled", "Doubled pawns"],
  ["Isolated", "Isolated pawns"],
  ["Outposts (pawn-protected, safe from enemy pawns)", "Outposts"],
  ["Weak squares in own camp (c-f files)", "Weak squares"],
  ["Rooks / queens on open or semi-open files", "Heavy pieces on open lines"],
  ["Restricted minor pieces", "Restricted pieces"],
  ["Files near king without own pawn", "Open lines near the king"],
];

function renderInsights() {
  const p = state.profile;
  const box = $("insights");
  if (!p) { box.innerHTML = ""; return; }
  const byLabel = Object.fromEntries(p.rows.map((r) => [r.label, r]));
  const cards = [];
  const s = state.assessment;
  if (s) cards.push(assessmentCard(s));
  const material = byLabel["Points (Q9 R5 B3 N3 P1)"];
  const glance = [...p.notes];
  if (material && material.white !== material.black) glance.unshift(`Material ${material.white} – ${material.black}`);
  if (glance.length) {
    cards.push(`<div class="card"><div class="card-title">At a glance</div><ul>${glance.map((n) => `<li>${escapeHtml(n)}</li>`).join("")}</ul></div>`);
  }
  if (p.concepts && p.concepts.length) {
    const items = p.concepts.map((c) =>
      `<div class="concept"><div>${escapeHtml(c.text)} <span class="kind kind-${c.kind}">${c.kind}</span></div><div class="concept-def">${escapeHtml(c.definition)}</div></div>`).join("");
    cards.push(`<div class="card"><div class="card-title">Strategic concepts</div>${items}</div>`);
  }
  for (const [label, title] of INSIGHTS) {
    const r = byLabel[label];
    if (!r || (r.white === NONE && r.black === NONE)) continue;
    cards.push(insightCard(title, r.white, r.black));
  }
  const attacked = byLabel["Squares next to king attacked by opponent"];
  if (attacked && (Number(attacked.white) >= 2 || Number(attacked.black) >= 2)) {
    cards.push(insightCard("Attacked squares next to the king", attacked.white, attacked.black));
  }
  box.innerHTML = cards.length ? cards.join("") : `<div class="card"><div class="card-title">Nothing stands out</div>No notable pawn weaknesses, outposts or open lines yet.</div>`;

  let group = null;
  $("profile-table").querySelector("tbody").innerHTML = p.rows.map((r) => {
    let head = "";
    if (r.group !== group) { group = r.group; head = `<tr class="group"><td colspan="3">${escapeHtml(group)}</td></tr>`; }
    const cell = (v) => `<td class="${v === NONE ? "none" : ""}">${escapeHtml(v)}</td>`;
    return `${head}<tr><td>${escapeHtml(r.label)}</td>${cell(r.white)}${cell(r.black)}</tr>`;
  }).join("");
}

function assessmentCard(s) {
  const types = s.types.map((t) =>
    `<li><span class="ptype ptype-${t.key}">${escapeHtml(t.label)}${t.side ? ` · ${escapeHtml(t.side)}` : ""}</span> <span class="concept-def">${escapeHtml(t.reason)}</span></li>`).join("");
  let idea = `<div class="concept-def">Not available (the side to move is in check).</div>`;
  if (s.threat) {
    const th = s.threat;
    const line = th.line_san.join(" ");
    idea = th.kind === "plan"
      ? `<div>No serious threat. ${escapeHtml(th.by)}'s most useful move would be <b>${escapeHtml(th.san)}</b>.</div>`
      : `<div><b>${escapeHtml(th.by)} threatens ${escapeHtml(th.san)}</b> (${escapeHtml(th.kind)}): ignoring it gives ${escapeHtml(th.score.text)} instead of ${escapeHtml(th.current.text)}.</div>`;
    idea += `<div class="concept-def">Line: ${escapeHtml(line)}</div>`;
  }
  const principles = s.principles.map((x) => `<li>${escapeHtml(x)}</li>`).join("");
  return `<div class="card assessment">
    <div class="card-title">Position type · ${escapeHtml(s.phase)}</div><ul class="ptypes">${types}</ul>
    <div class="card-title">The opponent's idea</div>${idea}
    <div class="card-title">Direction of play</div><div>${escapeHtml(s.direction_text.charAt(0).toUpperCase() + s.direction_text.slice(1))}</div>
    <details class="principles"><summary>${escapeHtml(s.principles_title)}</summary><ul>${principles}</ul></details>
  </div>`;
}

function insightCard(title, white, black) {
  const row = (side, v) => `<div class="card-row"><span class="side">${side}</span><span class="${v === NONE ? "none" : ""}">${escapeHtml(v)}</span></div>`;
  return `<div class="card"><div class="card-title">${escapeHtml(title)}</div>${row("White", white)}${row("Black", black)}</div>`;
}

// ---------------------------------------------------------------- coach
function updateCoachState() {
  const ready = !!(state.analysis && state.analysis.final && state.analysis.candidates.length);
  $("btn-explain").disabled = !ready || state.explaining;
  $("coach-empty").hidden = ready || $("explanation").innerHTML !== "" || state.question !== null;
}

// Underline the first use of each vocabulary term, with its definition on hover.
function highlightTerms(html) {
  const terms = Object.values(state.vocab)
    .map((t) => ({ ...t, base: t.name.replace(/\s*\(.*\)$/, "") }))   // "isolated queen's pawn (IQP)" -> "isolated queen's pawn"
    .sort((a, b) => b.base.length - a.base.length);
  const used = new Set();
  const inserted = [];   // finished <abbr> tags, kept out of the text until the end so later terms cannot match inside them
  return html.split(/(<[^>]+>)/).map((part) => {
    if (part.startsWith("<")) return part;
    for (const t of terms) {
      if (used.has(t.base)) continue;
      const re = new RegExp(`\\b(${t.base.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/'/g, "(?:'|&#39;|’)")}s?)\\b`, "i");
      if (re.test(part)) {
        used.add(t.base);
        part = part.replace(re, (match) => {
          inserted.push(`<abbr class="term" title="${escapeHtml(t.definition)}">${match}</abbr>`);
          return `\u0000${inserted.length - 1}\u0000`;
        });
      }
    }
    return part.replace(/\u0000(\d+)\u0000/g, (_, n) => inserted[Number(n)]);
  }).join("");
}

async function explain() {
  if (!state.analysis) return;
  const fen = state.fen;
  const box = $("explanation");
  $("explain-error").textContent = "";
  box.innerHTML = "";
  $("coach-empty").hidden = true;
  $("coach-loading").hidden = false;
  state.explaining = true;
  updateCoachState();
  try {
    const res = await api("/api/explain", { fen, depth: state.depth, level: state.level });
    const finished = await streamText(res, box, $("coach-loading"), () => fen !== state.fen);
    if (finished) $("coach-note").hidden = false;
  } catch (err) {
    box.innerHTML = "";
    $("explain-error").textContent = err.message;
  } finally {
    $("coach-loading").hidden = true;
    state.explaining = false;
    updateCoachState();
  }
}

// Show streamed model text in ``box``; returns false if ``stale()`` stopped it early.
async function streamText(res, box, loading, stale) {
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let text = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    if (stale()) { reader.cancel(); return false; }
    text += decoder.decode(value, { stream: true });
    loading.hidden = true;
    box.innerHTML = renderMarkdown(text) + '<span class="cursor"></span>';
  }
  box.innerHTML = highlightTerms(renderMarkdown(text));
  return true;
}

// ---------------------------------------------------------------- "Why this move?" / "Why not that move?"
function setAskMode(on) {
  state.askMode = on;
  $("btn-why-not").classList.toggle("on", on);
  $("ask-title").textContent = on ? "Play your move on the board" : "Had another move in mind?";
  $("ask-hint").textContent = on ? "The coach will compare it with the engine's best move. Esc cancels."
                                 : "Play it on the board and the coach explains how it compares.";
  $("ask-action").textContent = on ? "Cancel" : "Ask why not";
  updateAskRow();
  document.querySelector(".board-card").classList.toggle("asking", on);
}

// The "why not" row belongs to the candidate list: shown once the analysis is finished.
function updateAskRow() {
  const a = state.analysis;
  $("btn-why-not").hidden = !(state.askMode || (a && a.final && a.candidates.length));
}

function closeQuestion() {
  if (state.question?.controller) state.question.controller.abort();
  state.question = null;
  $("question").hidden = true;
  $("q-facts").innerHTML = "";
  $("q-answer").innerHTML = "";
  $("q-error").textContent = "";
  $("q-form").hidden = true;
  updateCoachState();
}

function moveLine(sans, fen) {
  return numberedMoves(sans, fen).slice(0, 8).map((m) => `${m.n}${m.n.endsWith(".") ? " " : ""}${m.san}`).join(" ");
}

function renderQuestionFacts(c) {
  const mover = state.turn === "white" ? "White" : "Black";
  const j = c.judgement;
  const fact = (label, value) => `<div class="fact"><span>${label}</span><span>${value}</span></div>`;
  const rows = [];
  rows.push(fact("Verdict", `${escapeHtml(c.move.san)}${nagBadge(j)} ${escapeHtml(j.label)}`));
  if (c.is_best) rows.push(fact("Evaluation", `${escapeHtml(c.move.score.text)} (engine's first choice)`));
  else {
    const gap = c.gap_pawns === null ? "" : `, ${c.gap_pawns.toFixed(2)} worse for ${mover}`;
    rows.push(fact("Evaluation", `${escapeHtml(c.move.score.text)} against ${escapeHtml(c.best.san)} ${escapeHtml(c.best.score.text)}${gap}`));
  }
  rows.push(fact("Line", `<span class="mono">${escapeHtml(moveLine(c.move.pv_san, c.fen))}</span>`));
  if (c.refutation_san.length) rows.push(fact("Refutation", `<span class="mono">${escapeHtml(c.refutation_san.slice(0, 4).join(" "))}</span>`));
  if (!c.is_best) rows.push(fact("Engine's move", `<span class="mono">${escapeHtml(moveLine(c.best.pv_san, c.fen))}</span>`));
  const mat = c.move_material;
  if (mat.change) rows.push(fact("Material", `${mover} ${mat.change > 0 ? "wins" : "loses"} ${Math.abs(mat.change)} point${Math.abs(mat.change) === 1 ? "" : "s"} within ${mat.plies} half-moves`));
  if (c.move_changes.length) rows.push(fact("Changes", `<ul>${c.move_changes.slice(0, 6).map((t) => `<li>${escapeHtml(t)}</li>`).join("")}</ul>`));
  return rows.join("");
}

async function askAbout(uci, kind, followUp = null) {
  const legal = state.legal.find((m) => m.uci === uci);
  if (!legal) return;
  if (state.question?.controller) state.question.controller.abort();
  const controller = new AbortController();
  const fen = state.fen;
  const sameMove = followUp && state.question && state.question.uci === uci;
  state.question = { kind, uci, san: legal.san, controller };
  selectTab("coach");
  $("question").hidden = false;
  $("q-title").textContent = kind === "why" ? `Why ${legal.san}?` : `Why not ${legal.san}?`;
  $("q-error").textContent = "";
  $("q-answer").innerHTML = "";
  $("q-form").hidden = true;
  if (!sameMove) $("q-facts").innerHTML = `<p class="ask-hint">Stockfish is checking ${escapeHtml(legal.san)}…</p>`;
  $("q-loading").hidden = false;
  updateCoachState();
  const body = { fen, move: uci, kind, depth: state.depth, level: state.level, question: followUp };
  const stale = () => state.question?.controller !== controller || fen !== state.fen;
  try {
    if (!sameMove) {
      const facts = await (await api("/api/move/compare", body, controller.signal)).json();
      if (stale()) return;
      $("q-facts").innerHTML = renderQuestionFacts(facts);
    }
    const res = await api("/api/move/explain", body, controller.signal);
    if (await streamText(res, $("q-answer"), $("q-loading"), stale)) {
      $("q-form").hidden = false;
      $("q-input").value = "";
    }
  } catch (err) {
    if (err.name !== "AbortError" && !stale()) {
      $("q-error").textContent = err.message;
      $("q-form").hidden = false;
    }
  } finally {
    if (!stale()) $("q-loading").hidden = true;
  }
}

// ---------------------------------------------------------------- playing against Stockfish
const botName = () => `Stockfish (Elo ${state.game.elo})`;

function gameResult() {
  if (state.game.resigned) return state.game.resigned === "white" ? "0-1" : "1-0";
  return state.result;
}

async function newGame() {
  const player = state.colorChoice === "random" ? (Math.random() < 0.5 ? "white" : "black") : state.colorChoice;
  const elo = Number($("elo").value);
  const ok = await loadPosition(START_FEN);
  if (!ok) return;
  state.game = { active: true, over: false, player, elo, resigned: null, thinking: false, id: state.game.id + 1 };
  state.flipped = player === "black";
  renderBoard();
  renderGame();
  if (player === "black") botMove();
}

function afterPlayerMove() {
  if (state.status !== "ok") { state.game.over = true; renderGame(); return; }
  botMove();
}

async function botMove() {
  const id = state.game.id;
  state.game.thinking = true;
  renderGame();
  const before = state.fen;
  try {
    const [res] = await Promise.all([
      api("/api/bot/move", { fen: before, elo: state.game.elo, seconds: 0.8 }).then((r) => r.json()),
      sleep(350),                                        // a short, natural pause even for instant moves
    ]);
    if (state.game.id !== id || state.fen !== before) return;  // the game changed meanwhile
    state.moves.push({ uci: res.last_move.uci, san: res.last_move.san, before });
    state.game.thinking = false;
    if (res.status !== "ok") state.game.over = true;
    applyPosition(res, res.last_move.uci);
  } catch (err) {
    if (state.game.id === id) {
      state.game.thinking = false;
      renderGame();
      $("play-text").textContent = `Stockfish could not move: ${err.message}`;
    }
  }
}

// Take back the player's last move (and the bot's reply), so it is the player's turn again.
async function takeBack() {
  const g = state.game;
  if (g.thinking || !state.moves.length) return;
  let index = state.moves.length - 1;
  while (index > 0 && colourToMove(state.moves[index].before) !== g.player) index -= 1;
  if (colourToMove(state.moves[index].before) !== g.player) return;   // only the bot's first move exists
  g.over = false;
  g.resigned = null;
  await rewindTo(index);
}

function resign() {
  if (!state.game.active || state.game.over) return;
  state.game.over = true;
  state.game.resigned = state.game.player;
  renderGame();
}

function endGameSilently() {
  state.game = { ...state.game, active: false, over: false, resigned: null, thinking: false, id: state.game.id + 1 };
}

function renderGame() {
  const g = state.game;
  $("play-setup").hidden = g.active && !g.over;
  $("play-status").hidden = !g.active;
  $("btn-new-game").textContent = g.active && g.over ? "Play again" : "Play vs Stockfish";
  if (g.active) {
    $("play-title").textContent = `You are ${capitalise(g.player)}`;
    $("play-elo").textContent = botName();
    let text;
    if (g.resigned) text = `You resigned · ${gameResult()}`;
    else if (g.over || state.status !== "ok") text = `${turnText()} · ${gameResult()}`;
    else if (g.thinking) text = "Stockfish is thinking…";
    else text = state.turn === g.player ? "Your move" : "Stockfish to move";
    $("play-text").textContent = text;
    $("btn-takeback").disabled = g.thinking || !state.moves.some((m) => colourToMove(m.before) === g.player);
    $("btn-resign").disabled = g.over;
  }
  renderMoveList();
  $("btn-undo").disabled = !state.moves.length || g.thinking;
}

function renderMoveList() {
  const list = $("move-list");
  $("moves-none").hidden = state.moves.length > 0;
  if (!state.moves.length) { list.innerHTML = ""; return; }
  const fields = state.startFen.split(" ");
  let num = Number(fields[5]);
  const last = state.moves.length - 1;
  const cell = (i) => (i === null ? `<span class="mv"></span>`
    : `<span class="mv${i === last ? " current" : ""}">${escapeHtml(state.moves[i].san)}</span>`);
  const rows = [];
  let i = 0;
  if (fields[1] === "b") {                       // game starts with Black to move
    rows.push(`<li><span class="mn">${num}.</span><span class="mv">…</span>${cell(0)}</li>`);
    i = 1; num += 1;
  }
  for (; i < state.moves.length; i += 2, num += 1) {
    rows.push(`<li><span class="mn">${num}.</span>${cell(i)}${cell(i + 1 < state.moves.length ? i + 1 : null)}</li>`);
  }
  const res = gameResult();
  if (res !== "*" && (state.game.over || state.status !== "ok")) rows.push(`<li><span class="result">${res}</span></li>`);
  list.innerHTML = rows.join("");
  list.lastElementChild?.scrollIntoView({ block: "nearest" });
}

// ---------------------------------------------------------------- PGN
async function openPgn() {
  const dialog = $("pgn-dialog");
  $("pgn-error").textContent = "";
  $("pgn-text").value = "";
  dialog.showModal();
  const g = state.game;
  const names = g.active ? (g.player === "white" ? ["You", botName()] : [botName(), "You"]) : ["?", "?"];
  try {
    const body = {
      start_fen: state.startFen, moves: state.moves.map((m) => m.uci),
      white: names[0], black: names[1], result: g.active && g.resigned ? gameResult() : null,
    };
    const { pgn } = await (await api("/api/pgn", body)).json();
    $("pgn-text").value = pgn;
  } catch (err) {
    $("pgn-error").textContent = err.message;
  }
}

function downloadPgn() {
  const text = $("pgn-text").value;
  if (!text) return;
  const url = URL.createObjectURL(new Blob([text], { type: "application/x-chess-pgn" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = `k-factor-${new Date().toISOString().slice(0, 10)}.pgn`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

// ---------------------------------------------------------------- tabs, dialogs, keys
function selectTab(tab) {
  state.tab = tab;
  document.querySelectorAll(".segmented [role=tab]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === tab)));
  for (const t of ["moves", "insights", "coach", "game"]) $(`pane-${t}`).hidden = t !== tab;
}

const fenDialog = $("fen-dialog");
function openFenDialog() {
  $("fen-input").value = state.fen;
  $("fen-error").textContent = "";
  fenDialog.showModal();
  $("fen-input").select();
}

$("btn-start").addEventListener("click", () => loadPosition(START_FEN));
$("btn-undo").addEventListener("click", undo);
$("btn-flip").addEventListener("click", () => { state.flipped = !state.flipped; renderBoard(); });
$("btn-fen").addEventListener("click", openFenDialog);
$("btn-pgn").addEventListener("click", openPgn);
$("btn-pgn-2").addEventListener("click", openPgn);
$("btn-analyse").addEventListener("click", analyse);
$("btn-explain").addEventListener("click", explain);
$("btn-preview-done").addEventListener("click", () => setPreview(null));
document.querySelectorAll(".segmented [role=tab]").forEach((b) => b.addEventListener("click", () => selectTab(b.dataset.tab)));
document.querySelectorAll("#pane-moves .mini-seg button").forEach((b) => b.addEventListener("click", () => {
  state.depth = Number(b.dataset.depth);
  document.querySelectorAll("#pane-moves .mini-seg button").forEach((x) => x.classList.toggle("on", x === b));
}));

$("candidates").addEventListener("click", (e) => {
  const why = e.target.closest(".why");
  if (why) { askAbout(why.dataset.why, "why"); return; }
  const chip = e.target.closest(".chip");
  const row = e.target.closest(".row");
  if (!row) return;
  const rank = Number(row.dataset.rank);
  if (chip) { state.activeRank = rank; setPreview(Number(chip.dataset.ply)); return; }
  setActive(rank);
});
$("candidates").addEventListener("mouseover", (e) => {
  const row = e.target.closest(".row");
  const rank = row ? Number(row.dataset.rank) : null;
  if (rank !== state.hoverRank) { state.hoverRank = rank; renderArrows(); }
});
$("candidates").addEventListener("mouseleave", () => { state.hoverRank = null; renderArrows(); });

// Coach: level, "Why not my move?", follow-up questions
function setLevel(level) {
  state.level = level;
  localStorage.setItem("kfactor-level", level);
  document.querySelectorAll("#level-seg button").forEach((x) => x.classList.toggle("on", x.dataset.level === level));
}
document.querySelectorAll("#level-seg button").forEach((b) => b.addEventListener("click", () => setLevel(b.dataset.level)));
setLevel(state.level);
$("btn-why-not").addEventListener("click", () => {
  if (!state.askMode && state.status !== "ok") { $("engine-error").textContent = "The game is over in this position."; return; }
  if (inPreview()) setPreview(null);
  setAskMode(!state.askMode);
  state.selected = null;
  renderBoard();
});
$("btn-q-close").addEventListener("click", closeQuestion);
$("q-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const text = $("q-input").value.trim();
  if (text && state.question) askAbout(state.question.uci, state.question.kind, text);
});

// Game tab
document.querySelectorAll("#color-seg button").forEach((b) => b.addEventListener("click", () => {
  state.colorChoice = b.dataset.color;
  document.querySelectorAll("#color-seg button").forEach((x) => x.classList.toggle("on", x === b));
}));
$("elo").addEventListener("input", () => { $("elo-label").textContent = $("elo").value; });
$("btn-new-game").addEventListener("click", newGame);
$("btn-takeback").addEventListener("click", takeBack);
$("btn-resign").addEventListener("click", resign);
$("btn-end-game").addEventListener("click", () => { endGameSilently(); renderGame(); });

// Dialogs
$("fen-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const ok = await loadPosition($("fen-input").value.trim());
  if (ok) fenDialog.close();
  else $("fen-error").textContent = $("board-error").textContent;
});
$("btn-fen-cancel").addEventListener("click", () => fenDialog.close());
$("btn-copy-fen").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText(state.fen); $("btn-copy-fen").textContent = "Copied"; }
  catch { $("fen-input").select(); }
  setTimeout(() => { $("btn-copy-fen").textContent = "Copy current"; }, 1500);
});
$("btn-pgn-copy").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("pgn-text").value); $("btn-pgn-copy").textContent = "Copied"; }
  catch { $("pgn-text").select(); }
  setTimeout(() => { $("btn-pgn-copy").textContent = "Copy"; }, 1500);
});
$("btn-pgn-download").addEventListener("click", downloadPgn);
$("btn-pgn-done").addEventListener("click", () => $("pgn-dialog").close());

document.addEventListener("keydown", (e) => {
  const typing = e.target instanceof Element && e.target.closest("input, textarea, select");
  if (fenDialog.open || $("pgn-dialog").open || !$("promo").hidden || typing || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === " ") { e.preventDefault(); if (!state.analysing) analyse(); }
  else if (e.key === "f" || e.key === "F") { state.flipped = !state.flipped; renderBoard(); }
  else if (e.key === "Escape" && state.askMode) { setAskMode(false); state.selected = null; renderBoard(); }
  else if (e.key === "Escape" && inPreview()) setPreview(null);
  else if (e.key === "ArrowRight" && activeCandidate()) { e.preventDefault(); setPreview(state.previewPly === null ? 0 : state.previewPly + 1, true); }
  else if (e.key === "ArrowLeft" && activeCandidate()) { e.preventDefault(); setPreview(state.previewPly === null ? null : state.previewPly - 1); }
});

// Start
(async () => {
  try {
    const info = await (await api("/api/bot/info")).json();
    const slider = $("elo");
    slider.min = info.elo_min;
    slider.max = info.elo_max;
    slider.value = Math.min(info.elo_max, Math.max(info.elo_min, 1800));
    $("elo-label").textContent = slider.value;
  } catch { /* keep the default range */ }
  try { state.vocab = await (await api("/api/vocabulary")).json(); } catch { /* terms just won't be underlined */ }
  await loadPosition(START_FEN);
})();
