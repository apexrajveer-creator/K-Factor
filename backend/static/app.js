"use strict";

const START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
// Filled glyphs for both colours (coloured by CSS); ︎ forces text, not emoji.
const GLYPH = { k: "♚", q: "♛", r: "♜", b: "♝", n: "♞", p: "♟︎" };
const FILES = "abcdefgh";

const state = {
  fen: START_FEN,
  turn: "white",
  status: "ok",
  inCheck: false,
  legal: [],          // [{uci, san}]
  history: [],        // previous FENs for undo
  lastMove: null,     // uci
  flipped: false,
  selected: null,     // square name
  pvSquares: [],      // squares highlighted while hovering a candidate
  analysis: null,
  busy: false,
};

const $ = (id) => document.getElementById(id);

// ---------------------------------------------------------------- helpers
async function api(path, body) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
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
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// Tiny Markdown renderer for the explanation (headings, lists, bold, italics, paragraphs).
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

// ---------------------------------------------------------------- board
function renderBoard() {
  const board = $("board");
  const pieces = parseBoard(state.fen);
  const targets = state.selected
    ? new Set(state.legal.filter((m) => m.uci.slice(0, 2) === state.selected).map((m) => m.uci.slice(2, 4)))
    : new Set();
  const last = state.lastMove ? [state.lastMove.slice(0, 2), state.lastMove.slice(2, 4)] : [];
  const kingInCheck = state.inCheck ? (state.turn === "white" ? "K" : "k") : null;

  board.innerHTML = "";
  for (let r = 0; r < 8; r++) {
    for (let f = 0; f < 8; f++) {
      const file = state.flipped ? 7 - f : f;
      const rank = state.flipped ? r + 1 : 8 - r;
      const sq = FILES[file] + rank;
      const el = document.createElement("div");
      el.className = "sq " + ((file + rank) % 2 === 1 ? "dark" : "light");  // a1 (0+1) is dark
      el.dataset.sq = sq;
      const piece = pieces[sq];
      if (last.includes(sq)) el.classList.add("last");
      if (state.pvSquares.includes(sq)) el.classList.add("pv");
      if (sq === state.selected) el.classList.add("selected");
      if (targets.has(sq)) el.classList.add("target");
      if (piece) el.classList.add("occupied");
      if (piece && piece === kingInCheck) el.classList.add("check");
      if (piece) {
        const p = document.createElement("span");
        p.className = "piece " + (piece === piece.toUpperCase() ? "w" : "b");
        p.textContent = GLYPH[piece.toLowerCase()];
        el.appendChild(p);
      }
      if (r === 7) el.insertAdjacentHTML("beforeend", `<span class="coord file">${FILES[file]}</span>`);
      if (f === 0) el.insertAdjacentHTML("beforeend", `<span class="coord rank">${rank}</span>`);
      board.appendChild(el);
    }
  }

  const statusText = {
    ok: `${state.turn === "white" ? "White" : "Black"} to move${state.inCheck ? " (check)" : ""}`,
    checkmate: `Checkmate. ${state.turn === "white" ? "Black" : "White"} wins.`,
    stalemate: "Stalemate.",
    insufficient_material: "Draw: insufficient material.",
  };
  $("board-status").textContent = statusText[state.status] || `Game over: ${state.status.replace(/_/g, " ")}`;
  $("fen-input").value = state.fen;
  $("btn-undo").disabled = state.history.length === 0;
}

async function setPosition(fen, move = null, pushHistory = true) {
  $("board-error").textContent = "";
  try {
    const res = await api("/api/position", { fen, move });
    const data = await res.json();
    if (pushHistory) state.history.push(state.fen);
    state.fen = data.fen;
    state.turn = data.turn;
    state.status = data.status;
    state.inCheck = data.in_check;
    state.legal = data.legal_moves;
    state.lastMove = data.last_move ? data.last_move.uci : null;
    state.selected = null;
    clearAnalysis();
    renderBoard();
  } catch (err) {
    $("board-error").textContent = err.message;
  }
}

function onSquareClick(sq) {
  if (state.selected) {
    const candidates = state.legal.filter((m) => m.uci.slice(0, 2) === state.selected && m.uci.slice(2, 4) === sq);
    if (candidates.length) {
      // Promotion: several moves share from/to; default to a queen.
      const move = candidates.find((m) => m.uci.length === 4 || m.uci.endsWith("q")) || candidates[0];
      setPosition(state.fen, move.uci);
      return;
    }
  }
  const hasMoves = state.legal.some((m) => m.uci.slice(0, 2) === sq);
  state.selected = hasMoves && sq !== state.selected ? sq : null;
  renderBoard();
}

// ---------------------------------------------------------------- analysis
function clearAnalysis() {
  state.analysis = null;
  state.pvSquares = [];
  $("candidates").innerHTML = "";
  $("engine-meta").textContent = "";
  $("engine-error").textContent = "";
  $("explanation").innerHTML = "";
  $("explain-error").textContent = "";
  $("btn-explain").disabled = true;
}

function setBusy(busy) {
  state.busy = busy;
  $("btn-analyse").disabled = busy;
  $("btn-explain").disabled = busy || !state.analysis;
}

async function analyse() {
  if (state.status !== "ok") {
    $("engine-error").textContent = "The game is over in this position; there is nothing to analyse.";
    return;
  }
  const fen = state.fen;
  const depth = Number($("depth").value);
  clearAnalysis();
  setBusy(true);
  const started = Date.now();
  const tick = setInterval(() => {
    $("engine-meta").textContent = `Stockfish is thinking (depth ${depth})... ${Math.round((Date.now() - started) / 1000)}s`;
  }, 250);
  try {
    const data = await (await api("/api/analyse", { fen, depth })).json();
    if (fen !== state.fen) return; // position changed meanwhile
    state.analysis = data;
    $("engine-meta").textContent = `${data.engine} · depth ${data.depth_reached} · ${data.elapsed_seconds}s`;
    renderCandidates(data);
  } catch (err) {
    $("engine-meta").textContent = "";
    $("engine-error").textContent = err.message;
  } finally {
    clearInterval(tick);
    setBusy(false);
  }
}

function renderCandidates(data) {
  const list = $("candidates");
  list.innerHTML = "";
  for (const c of data.candidates) {
    const li = document.createElement("li");
    const sign = c.score.mate !== null ? Math.sign(c.score.mate) : Math.sign(c.score.cp);
    li.innerHTML = `
      <span class="cand-move">${c.rank}. ${escapeHtml(c.san)}</span>
      <span class="cand-eval ${sign > 0 ? "pos" : sign < 0 ? "neg" : ""}">${escapeHtml(c.score.text)}</span>
      <span class="cand-line" title="${escapeHtml(c.pv_text)}">${escapeHtml(shortLine(c, data.fen))}</span>`;
    li.addEventListener("mouseenter", () => { state.pvSquares = [c.uci.slice(0, 2), c.uci.slice(2, 4)]; renderBoard(); });
    li.addEventListener("mouseleave", () => { state.pvSquares = []; renderBoard(); });
    list.appendChild(li);
  }
}

// First `plies` half-moves of a line with move numbers; the full line goes in the tooltip.
function shortLine(c, fen, plies = 12) {
  const fields = fen.split(" ");
  let num = Number(fields[5]);
  let whiteToMove = fields[1] === "w";
  const out = [];
  c.pv_san.slice(0, plies).forEach((san, i) => {
    if (whiteToMove) out.push(`${num}. ${san}`);
    else { out.push(i === 0 ? `${num}...${san}` : san); num += 1; }
    whiteToMove = !whiteToMove;
  });
  return out.join(" ") + (c.pv_san.length > plies ? " …" : "");
}

async function explain() {
  if (!state.analysis) return;
  const fen = state.fen;
  const depth = Number($("depth").value);
  const box = $("explanation");
  $("explain-error").textContent = "";
  box.innerHTML = '<p class="note">Starting the local model (the first run can take a minute)...</p>';
  setBusy(true);
  try {
    const res = await api("/api/explain", { fen, depth });
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let text = "";
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      if (fen !== state.fen) { reader.cancel(); return; }
      text += decoder.decode(value, { stream: true });
      box.innerHTML = renderMarkdown(text) + '<span class="cursor"></span>';
    }
    box.innerHTML = renderMarkdown(text);
  } catch (err) {
    box.innerHTML = "";
    $("explain-error").textContent = err.message;
  } finally {
    setBusy(false);
  }
}

// ---------------------------------------------------------------- wiring
$("board").addEventListener("click", (e) => {
  const sq = e.target.closest(".sq");
  if (sq && !state.busy) onSquareClick(sq.dataset.sq);
});
$("btn-start").addEventListener("click", () => setPosition(START_FEN));
$("btn-undo").addEventListener("click", () => {
  const prev = state.history.pop();
  if (prev) setPosition(prev, null, false);
});
$("btn-flip").addEventListener("click", () => { state.flipped = !state.flipped; renderBoard(); });
$("fen-form").addEventListener("submit", (e) => {
  e.preventDefault();
  setPosition($("fen-input").value.trim());
});
$("btn-analyse").addEventListener("click", analyse);
$("btn-explain").addEventListener("click", explain);

setPosition(START_FEN, null, false);
