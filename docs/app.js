"use strict";

const el = (id) => document.getElementById(id);
const nf = new Intl.NumberFormat("en-US");
const dataset = "https://www.kaggle.com/datasets/kaggle/the-pokemon-company-ptcg-ai-battle-challenge-playground-episodes-2026-11-12";
const pageSize = 5;
const buckets = new Map();
let games = [];
let filtered = [];
let page = 0;
let current;
let scoreIndex = 0;
let moves = [];

function node(tag, text, className) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (className) n.className = className;
  return n;
}

function pct(wins, n) {
  return n ? (100 * wins / n).toFixed(1) + "%" : "—";
}

async function getJSON(path) {
  const result = await fetch(path);
  if (!result.ok) throw new Error("Could not read " + path);
  return result.json();
}

function showGroups(target, groups) {
  for (const group of groups) {
    const row = node("div", undefined, "group-row");
    const sample = nf.format(group.n);
    row.setAttribute("aria-label", group.label + ": " + group.wins + " wins in " + sample + " games");
    const track = node("div", undefined, "track");
    track.setAttribute("aria-hidden", "true");
    const bar = node("div", undefined, "bar");
    bar.style.width = group.n ? 100 * group.wins / group.n + "%" : "0%";
    track.append(bar);
    row.append(node("span", group.label), track, node("span", pct(group.wins, group.n), "pct"), node("span", "n = " + sample, "sample"));
    el(target).append(row);
  }
}

function renderResults(s) {
  el("rate").textContent = pct(s.wins, s.cohort);
  el("rate-caption").textContent = "The first player to trail by at least two Prizes won " + nf.format(s.wins) + " of " + nf.format(s.cohort) + " games.";
  showGroups("groups", s.groups);
  const energy = s.energy.slice().sort((a,b) => b.reserveEnergy - a.reserveEnergy);
  showGroups("energy", energy.map(g => ({...g, label: g.reserveEnergy ? "With Energy" : "Without Energy"})));
  el("scope").textContent = nf.format(s.games) + " completed games examined. Each qualifying game counts once.";
  el("method-text").textContent = "Within each decided game, follow the first player observed at least two Prizes behind. At that step, check whether any of their Benched Pokémon had Energy attached. Other differences between decks and board positions could help explain the gap in win rates. A best-of-three match can contribute more than one game.";
  const h = s.holdout;
  if (h && h.n && [h.baseline, h.model].every(Number.isFinite)) {
    const text = "On " + nf.format(h.n) + " qualifying games from later matches, the training comeback rate scored " +
      h.baseline.toFixed(4) + " on the Brier score. Accounting for the opponent’s remaining Prizes and Energy on the trailing player’s Bench scored " +
      h.model.toFixed(4) + ". Lower is better. These two details made little difference on the held-out matches.";
    el("validation").textContent = text;
  } else {
    el("validation").hidden = true;
  }
}

function key(g) { return g.episode + "-" + g.game; }
function playerName(p) { return p === 0 ? "Player A" : "Player B"; }

function applyFilters(preserveUrl = false) {
  const query = el("search").value.trim();
  const outcome = el("outcome").value;
  filtered = games.filter(g => String(g.episode).includes(query) &&
    (outcome === "all" || (outcome === "win") === g.won));
  page = 0;
  const previous = current;
  const params = new URLSearchParams(location.search);
  const deepLink = preserveUrl && filtered.find(g => String(g.episode) === params.get("episode") && String(g.game) === params.get("game"));
  const chosen = deepLink || (filtered.includes(previous) ? previous : filtered[0]);
  if (chosen) page = Math.floor(filtered.indexOf(chosen) / pageSize);
  el("match-count").textContent = nf.format(filtered.length) + (filtered.length === 1 ? " matching game" : " matching games");
  el("no-matches").hidden = Boolean(chosen);
  el("replay").hidden = !chosen;
  if (chosen !== previous) {
    selectGame(chosen, Boolean(deepLink) || !preserveUrl);
  } else {
    renderList();
  }
}

function renderList() {
  const buttons = filtered.slice(page * pageSize, (page + 1) * pageSize).map((g) => {
    const btn = node("button", undefined, "case-pick");
    btn.type = "button";
    if (current === g) btn.setAttribute("aria-current", "true");
    const label = node("span", "#" + g.episode);
    label.append(node("small", "Game " + g.game + " · " + playerName(g.player), "case-meta secondary"));
    btn.append(label, node("span", g.won ? "Win" : "Loss", "result-tag" + (g.won ? " win" : "")));
    btn.addEventListener("click", () => selectGame(g, true));
    return btn;
  });
  el("case-list").replaceChildren(...buttons);
  el("paging").hidden = filtered.length <= pageSize;
  el("prev-page").disabled = page === 0;
  el("next-page").disabled = (page + 1) * pageSize >= filtered.length;
}

function deficitIndex(g) {
  const byStep = g.timeline.findIndex(s => s.step === g.step);
  if (byStep >= 0) return byStep;
  const found = g.timeline.findIndex(s => s.turn >= g.turn && s.prizes[g.player] - s.prizes[1 - g.player] >= 2);
  return Math.max(found, 0);
}

function firstLeadIndex(g) {
  if (g.leadTurn == null) return -1;
  const byStep = g.timeline.findIndex(s => s.step === g.leadStep);
  if (byStep >= 0) return byStep;
  const deficit = deficitIndex(g);
  return g.timeline.findIndex((s, i) => i > deficit && s.prizes[g.player] < s.prizes[1 - g.player]);
}

function selectGame(g, linkIt) {
  current = g;
  renderList();
  if (linkIt) {
    const url = new URL(location.href);
    if (g) {
      url.searchParams.set("episode", g.episode);
      url.searchParams.set("game", g.game);
    } else {
      url.searchParams.delete("episode");
      url.searchParams.delete("game");
    }
    history.replaceState(null, "", url);
  }
  if (!g) return;
  el("replay").hidden = false;
  el("case-id").textContent = "Episode " + g.episode + " / Game " + g.game;
  el("case-title").textContent = playerName(g.player) + (g.won ? " came back to win" : " lost the game");
  el("case-caption").textContent = "First two-Prize deficit on turn " + g.turn +
    ". The largest recorded deficit was " + g.maxDeficit + (g.maxDeficit === 1 ? " Prize." : " Prizes.");
  el("source-replay").href = dataset + "?select=" + encodeURIComponent(g.episode + ".json");
  el("timeline").max = String(Math.max(0, g.timeline.length - 1));
  el("timeline").disabled = g.timeline.length < 2;
  el("jump-lead").hidden = firstLeadIndex(g) < 0;
  el("decisions").hidden = true;
  el("move-status").hidden = false;
  el("move-status").textContent = "Loading recorded decisions…";
  moves = [];
  setMoment(deficitIndex(g), false);
  loadMoves(g);
}

async function loadMoves(g) {
  const bucket = Number(g.episode) % 100;
  if (!buckets.has(bucket)) {
    buckets.set(bucket, getJSON("data/moves/" + bucket + ".json").catch(error => {
      buckets.delete(bucket);
      throw error;
    }));
  }
  try {
    const data = await buckets.get(bucket);
    if (current !== g) return;
    moves = (data[key(g)] || []).filter(d => Array.isArray(d.choices) && d.choices.length >= 2 &&
      Number.isInteger(d.chosen) && d.chosen >= 0 && d.chosen < d.choices.length);
    el("move-status").hidden = Boolean(moves.length);
    el("move-status").textContent = moves.length ? "" : "No featured decisions for this game.";
    el("decisions").hidden = !moves.length;
    if (moves.length) {
      el("decision").replaceChildren(...moves.map((d, i) => new Option(
        "Turn " + d.turn + " · Step " + d.step + " · " + playerName(d.actor), String(i))));
      chooseNearestMove();
    }
  } catch {
    if (current === g) el("move-status").textContent = "The recorded decisions could not be loaded. Select the game to try again.";
  }
}

function svgNode(tag, attrs) {
  const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  return n;
}

function paintPlot(g, selected) {
  const points = g.timeline;
  const w = Math.max(220, Math.floor(el("plot").clientWidth)), h = 136;
  const left = 18, right = w - 7, top = 11, bottom = h - 23;
  const first = points[0].step, last = points[points.length - 1].step;
  const x = step => left + (right - left) * (step - first) / Math.max(1, last - first);
  const y = prize => bottom - (bottom - top) * prize / 6;
  const svg = svgNode("svg", { viewBox: "0 0 " + w + " " + h, role: "img",
    "aria-label": "Prizes remaining across replay steps. Current score: Player A has " +
      selected.prizes[0] + ", Player B has " + selected.prizes[1] + "." });
  function addText(xPos,yPos,value,anchor="start") {
    const t = svgNode("text", {x:xPos,y:yPos,"text-anchor":anchor,fill:"#59675f","font-size":12});
    t.textContent = value;
    svg.append(t);
  }
  for (const n of [0,2,4,6]) {
    svg.append(svgNode("line", {x1:left,y1:y(n),x2:right,y2:y(n),stroke:"#dce3dd"}));
    addText(1,y(n)+4,n);
  }
  for (const p of [0,1]) {
    let d = "M" + x(points[0].step) + "," + y(points[0].prizes[p]);
    for (const state of points.slice(1)) d += " H" + x(state.step) + " V" + y(state.prizes[p]);
    const attrs = {d,fill:"none",stroke:p ? "#ae542b" : "#17523d","stroke-width":2.6,"stroke-linejoin":"round"};
    if (p) attrs["stroke-dasharray"] = "6 4";
    svg.append(svgNode("path",attrs));
  }
  const pos=x(selected.step);
  svg.append(svgNode("line",{x1:pos,x2:pos,y1:top-3,y2:bottom+3,stroke:"#37443c","stroke-width":1}));
  for (const p of [0,1]) svg.append(svgNode("circle",{cx:pos,cy:y(selected.prizes[p]),r:3.5,
    fill:p ? "#ae542b" : "#17523d",stroke:"#fff","stroke-width":1}));
  addText(left,h-3,"Step " + first);
  addText(right,h-3,"Step " + last,"end");
  el("plot").replaceChildren(svg);
}

function setMoment(i, followMove = true) {
  scoreIndex = Math.max(0,Math.min(i,current.timeline.length-1));
  const selected = current.timeline[scoreIndex];
  el("timeline").value = String(scoreIndex);
  el("timeline").setAttribute("aria-valuetext","Turn " + selected.turn + ", step " + selected.step);
  const items = selected.prizes.map((n,p) => {
    const item = node("span",undefined,"score-item");
    item.append(node("span",undefined,p ? "key other" : "key"), node("span",playerName(p) + ": " + n));
    return item;
  });
  el("score").replaceChildren(...items);
  el("moment").textContent = "Turn " + selected.turn + " · Step " + selected.step;
  paintPlot(current,selected);
  if (followMove && moves.length) chooseNearestMove();
}

function chooseNearestMove() {
  const step = current.timeline[scoreIndex].step;
  let nearest = 0;
  for (let i=1;i<moves.length;i++) {
    if (Math.abs(moves[i].step-step) < Math.abs(moves[nearest].step-step)) nearest = i;
  }
  el("decision").value = String(nearest);
  renderMove();
}

function renderMove() {
  const m = moves[Number(el("decision").value)];
  const board = node("div",undefined,"board");
  for (let p=0;p<2;p++) {
    const side = node("div");
    side.append(node("strong",playerName(p)),node("p","Active: " + (m.active[p] || "—")),
      node("p","Bench: " + (m.bench[p].join(", ") || "empty")));
    board.append(side);
  }
  const hand = node("div",undefined,"hand");
  hand.append(node("strong",playerName(m.actor) + "’s hand"),node("p",m.hand.join(", ") || "empty"));
  board.append(hand);
  el("decision-state").replaceChildren(board);
  const choices = m.choices.map((text,i) => {
    const label = node("label",undefined,"choice");
    const input = node("input");
    input.type = "radio"; input.name = "move"; input.value = String(i);
    input.addEventListener("change",() => {el("reveal").disabled = false; el("comparison").textContent = "";});
    label.append(input,node("span",text));
    return label;
  });
  el("choices").replaceChildren(...choices);
  el("reveal").disabled = true;
  el("comparison").textContent = "";
}

el("search").addEventListener("input",() => applyFilters());
el("outcome").addEventListener("change",() => applyFilters());
el("prev-page").addEventListener("click",() => {page--; renderList();});
el("next-page").addEventListener("click",() => {page++; renderList();});
el("timeline").addEventListener("input",() => setMoment(Number(el("timeline").value)));
el("jump-deficit").addEventListener("click",() => setMoment(deficitIndex(current)));
el("jump-lead").addEventListener("click",() => setMoment(firstLeadIndex(current)));
el("decision").addEventListener("change",() => {
  const step = moves[Number(el("decision").value)].step;
  let i = 0;
  while (i+1 < current.timeline.length && current.timeline[i+1].step <= step) i++;
  setMoment(i,false);
  renderMove();
});
el("reveal").addEventListener("click",() => {
  const selected = el("choices").querySelector("input:checked");
  if (!selected) return;
  const m = moves[Number(el("decision").value)];
  const matched = Number(selected.value) === m.chosen;
  el("comparison").textContent = (matched ? "You matched the agent. " : "You chose a different move. ") + "The agent chose “" + m.choices[m.chosen] + "”." + (m.after ? " " + m.after : "");
  el("reveal").disabled = true;
});
new ResizeObserver(() => {
  if (current && !el("replay").hidden) paintPlot(current,current.timeline[scoreIndex]);
}).observe(el("plot"));

Promise.all([getJSON("data/summary.json"),getJSON("data/cases.json")]).then(([summary,cases]) => {
  renderResults(summary);
  games = cases;
  el("case-total").textContent = nf.format(cases.length) + " indexed games";
  applyFilters(true);
}).catch(() => {
  el("error").hidden = false;
  el("error").textContent = "The analysis could not be loaded. Refresh to try again or open the code and results on GitHub.";
});
