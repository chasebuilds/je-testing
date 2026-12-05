"""Self-contained frosted-glass HTML report (no external URLs, light and dark)."""

from __future__ import annotations

import json
from pathlib import Path

from je_testing.engine import Results, entry_row

TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Journal Entry Testing</title>
<style>
:root {
  --wall: #cdb9a3; --wall-2: #e9ddcf; --wood: #6b4a33; --wood-2: #8a6447; --floor: #b89a80; --glow: #fff6e6; --leaf: #6f7f52; --sofa-1: #4a3a30; --sofa-2: #2c221c;
  --ink: #2a2019; --ink-2: rgba(42, 32, 25, .66); --ink-3: rgba(42, 32, 25, .42);
  --glass: rgba(255, 250, 244, .20); --glass-edge: rgba(255, 255, 255, .55); --card: rgba(255, 252, 248, .52); --card-hi: rgba(255, 255, 255, .78); --solidcard: rgba(255, 252, 248, .86);
  --shadow: rgba(70, 40, 20, .22);
  --me: #e2583a; --good: #1f9a72; --good-bg: rgba(31, 154, 114, .14); --bad: #c8452c; --bad-bg: rgba(226, 88, 58, .14); --warn: #a8670f; --warn-bg: rgba(200, 130, 20, .15);
  --solid: #2a2019; --solid-fg: #fbf5ee; --orb-hi: #fff; --orb-lo: #3f6532;
  --f-ui: "Onest", "Segoe UI", system-ui, -apple-system, "Helvetica Neue", Arial, sans-serif;
  --f-num: "Geist Mono", "Cascadia Mono", "SF Mono", Consolas, ui-monospace, monospace;
  --r-lg: 28px; --r-md: 18px; --r-pill: 999px;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --wall: #2a1f19; --wall-2: #3b2c22; --wood: #1d140e; --wood-2: #33241a; --floor: #241a14; --glow: #ffb867; --leaf: #2f3a24;
  --ink: #f6ece2; --ink-2: rgba(246, 236, 226, .68); --ink-3: rgba(246, 236, 226, .42);
  --glass: rgba(34, 24, 18, .32); --glass-edge: rgba(255, 255, 255, .14); --card: rgba(48, 36, 28, .55); --card-hi: rgba(70, 54, 42, .75); --solidcard: rgba(40, 30, 23, .9);
  --shadow: rgba(0, 0, 0, .45); --me: #ff7a55; --good: #4fd1a1; --good-bg: rgba(79, 209, 161, .14); --bad: #ff8a6a; --bad-bg: rgba(255, 122, 85, .16); --warn: #f0b45a; --warn-bg: rgba(240, 180, 90, .15);
  --solid: #f6ece2; --solid-fg: #2a2019; color-scheme: dark } }
:root[data-theme="dark"] {
  --wall: #2a1f19; --wall-2: #3b2c22; --wood: #1d140e; --wood-2: #33241a; --floor: #241a14; --glow: #ffb867; --leaf: #2f3a24;
  --ink: #f6ece2; --ink-2: rgba(246, 236, 226, .68); --ink-3: rgba(246, 236, 226, .42);
  --glass: rgba(34, 24, 18, .32); --glass-edge: rgba(255, 255, 255, .14); --card: rgba(48, 36, 28, .55); --card-hi: rgba(70, 54, 42, .75); --solidcard: rgba(40, 30, 23, .9);
  --shadow: rgba(0, 0, 0, .45); --me: #ff7a55; --good: #4fd1a1; --good-bg: rgba(79, 209, 161, .14); --bad: #ff8a6a; --bad-bg: rgba(255, 122, 85, .16); --warn: #f0b45a; --warn-bg: rgba(240, 180, 90, .15);
  --solid: #f6ece2; --solid-fg: #2a2019; color-scheme: dark }

* { box-sizing: border-box }
html, body { min-height: 100%; margin: 0 }
body { background: var(--wall); color: var(--ink); font-family: var(--f-ui); font-size: 14px; line-height: 1.5; -webkit-font-smoothing: antialiased }
.num { font-family: var(--f-num); font-variant-numeric: tabular-nums; letter-spacing: -.02em }

.room { position: fixed; inset: 0; z-index: 0; overflow: hidden;
  background: radial-gradient(60% 50% at 78% 18%, var(--glow), transparent 70%), linear-gradient(180deg, var(--wall-2) 0%, var(--wall) 62%, var(--floor) 62.2%, var(--floor) 100%) }
.room i { position: absolute; display: block }
.room .panel { left: 0; top: 0; width: 13%; height: 70%; background: repeating-linear-gradient(90deg, var(--wood) 0 18px, var(--wood-2) 18px 22px) }
.room .shelf { right: 6%; top: 8%; width: 30%; height: 46%; border-radius: 6px; background: linear-gradient(180deg, var(--wood-2), var(--wood)); box-shadow: inset 0 -14px 0 rgba(0,0,0,.18) }
/* Subject object: a framed Benford curve on the wall, nine bars shrinking from 1 to 9. */
.room .frame { right: 9%; top: 11%; width: 24%; height: 34%; border-radius: 4px; padding: 6% 5% 4%; display: flex; align-items: flex-end; gap: 4%;
  background: linear-gradient(160deg, var(--glow), var(--wall-2)); box-shadow: inset 0 0 0 6px var(--wood-2) }
.room .frame b { flex: 1; background: var(--me); opacity: .55; border-radius: 3px 3px 0 0 }
.room .sofa { left: -4%; bottom: 8%; width: 34%; height: 22%; border-radius: 40px 40px 12px 12px; background: linear-gradient(180deg, var(--sofa-1), var(--sofa-2)) }
.room .lamp { left: 26%; top: 18%; width: 160px; height: 160px; border-radius: 50%; background: radial-gradient(circle, var(--glow) 0%, transparent 65%) }
.room .plant { right: 2%; bottom: 14%; width: 120px; height: 240px; border-radius: 60px 60px 20px 20px; background: radial-gradient(ellipse at 50% 30%, var(--leaf), transparent 70%) }
.room .table { left: 40%; bottom: 4%; width: 26%; height: 9%; border-radius: 50%; background: radial-gradient(ellipse, var(--wood-2), var(--wood) 70%, transparent 72%) }

.glass { background: var(--glass); -webkit-backdrop-filter: blur(26px) saturate(150%); backdrop-filter: blur(26px) saturate(150%);
  border: 1px solid var(--glass-edge); box-shadow: inset 0 1px 0 var(--glass-edge), 0 24px 60px -20px var(--shadow) }
.card { background: var(--card); border: 1px solid var(--glass-edge); border-radius: var(--r-md); box-shadow: inset 0 1px 0 var(--glass-edge);
  transition: transform .25s cubic-bezier(.2,.8,.2,1), background .25s }
.card.lift:hover { transform: translateY(-4px); background: var(--card-hi) }
.card.solid-read { background: var(--solidcard) }

.app { position: relative; z-index: 1; max-width: 1180px; margin: 0 auto; display: flex; flex-direction: column; gap: 14px;
  padding-block: 18px 110px; padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)) }
.bar { display: flex; align-items: center; gap: 12px; padding: 7px 8px; border-radius: var(--r-pill) }
.who { display: flex; align-items: center; gap: 10px; font-weight: 600; font-size: 13px; white-space: nowrap }
.who b { width: 30px; height: 30px; border-radius: 50%; display: grid; place-items: center; background: var(--solid); color: var(--solid-fg); font-size: 11px; letter-spacing: .04em }
.mid { flex: 1; min-width: 0; display: flex; align-items: center; gap: 8px; max-width: 440px; margin: 0 auto; padding: 7px 14px; border-radius: var(--r-pill); background: var(--card); font-size: 13px; color: var(--ink-2); overflow: hidden; white-space: nowrap; text-overflow: ellipsis }
.mid .orb { flex: none; width: 14px; height: 14px; border-radius: 50%; background: radial-gradient(circle at 35% 35%, var(--orb-hi), var(--me) 55%, var(--orb-lo)) }
.chip { font: inherit; font-size: 12px; padding: 6px 12px; border-radius: var(--r-pill); background: var(--card); white-space: nowrap; color: var(--ink-2); border: 0 }
button.chip { cursor: pointer }

.stage { border-radius: var(--r-lg); padding: clamp(18px, 3vw, 30px); min-height: 60vh }
.head { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 12px; margin-bottom: 20px }
h1 { margin: 0; font-size: clamp(24px, 3.4vw, 32px); font-weight: 600; letter-spacing: -.025em; text-wrap: balance }
.sub { margin: 4px 0 0; color: var(--ink-2); max-width: 70ch }
.tag { font-family: var(--f-num); font-size: 11px; padding: 7px 12px; border-radius: var(--r-pill); background: var(--solid); color: var(--solid-fg); white-space: nowrap }
.view { animation: unfrost .45s cubic-bezier(.2,.8,.2,1) both; display: flex; flex-direction: column; gap: 14px }
@keyframes unfrost { from { filter: blur(14px); opacity: .25; transform: scale(.985) } to { filter: none; opacity: 1; transform: none } }

.tiles { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px }
.tile { padding: 16px 18px; display: flex; flex-direction: column; gap: 6px; min-width: 0 }
.tile .lbl { font-size: 12px; color: var(--ink-2); display: flex; align-items: center; gap: 6px }
.tile .big { font-size: 30px; font-weight: 500 }
.tile .big small { font-size: 16px; opacity: .5 }
.tile.solid { background: var(--solid); color: var(--solid-fg); border-color: transparent }
.tile.solid .lbl, .tile.solid .note { color: inherit; opacity: .75 }
.note { font-size: 12px; color: var(--ink-2) }
.pill { display: inline-flex; align-items: center; gap: 4px; font-size: 11px; font-weight: 600; padding: 2px 8px; border-radius: var(--r-pill); width: fit-content; white-space: nowrap }
.pill.good { background: var(--good-bg); color: var(--good) }
.pill.bad { background: var(--bad-bg); color: var(--bad) }
.pill.warn { background: var(--warn-bg); color: var(--warn) }
.pill.flat { background: var(--card); color: var(--ink-2) }

.grid2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr)); gap: 14px }
.panel-card { padding: 18px 20px; min-width: 0 }
.panel-card h2 { margin: 0 0 8px; font-size: 15px; font-weight: 600; display: flex; align-items: center; gap: 6px; flex-wrap: wrap }
.panel-card p { margin: 0 0 10px; max-width: 72ch }
.panel-card p:last-child { margin-bottom: 0 }
.row-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 8px; margin-bottom: 14px }
.row-head h2 { margin: 0 }
.legend { display: flex; gap: 14px; font-size: 12px; color: var(--ink-2); flex-wrap: wrap }
.legend span { display: inline-flex; align-items: center; gap: 6px }
.legend .sw { width: 14px; height: 8px; border-radius: 3px; background: var(--c) }
.legend .tk { width: 2px; height: 12px; border-radius: 1px; background: var(--ink) }

.fc { display: grid; grid-template-columns: minmax(120px, 230px) minmax(0, 1fr) auto; column-gap: 14px; row-gap: 4px; align-items: center }
.fc .row { display: contents }
.fc .name { font-size: 13px; padding: 4px 0; min-width: 0 }
.fc .name small { display: block; font-size: 11px; color: var(--ink-3) }
.fc .row:hover .name, .fc .row:focus-visible .name { color: var(--me) }
.fc .row:focus-visible { outline: none }
.ftrack { position: relative; height: 26px; border-radius: 6px }
.fc .row:hover .ftrack, .fc .row:focus-visible .ftrack { background: var(--card) }
.ftrack::before { content: ""; position: absolute; inset: 11px 0 auto; height: 4px; background: var(--ink-3); opacity: .25; border-radius: 4px }
.ftrack .fill { position: absolute; left: 0; top: 7px; height: 12px; border-radius: 0 4px 4px 0; background: var(--c) }
.ftrack .base { position: absolute; top: 2px; width: 3px; height: 22px; margin-left: -1.5px; border-radius: 2px; background: var(--ink); box-shadow: 0 0 0 2px var(--card-hi) }
.fc .val { font-size: 12px; white-space: nowrap; text-align: right }

/* 90-column first-two-digit chart: column = observed share, tick = Benford expectation */
.cols { display: grid; grid-template-columns: repeat(90, minmax(0, 1fr)); gap: 2px; height: 180px; align-items: end; padding-top: 8px }
.cols .c { position: relative; height: 100%; border-radius: 2px }
.cols .c:hover, .cols .c:focus-visible { background: var(--card) }
.cols .c i { position: absolute; left: 0; right: 0; bottom: 0; border-radius: 2px 2px 0 0; background: var(--c) }
.cols .c u { position: absolute; left: -1px; right: -1px; height: 2px; background: var(--ink); text-decoration: none }
.cols-axis { display: grid; grid-template-columns: repeat(9, 1fr); font-size: 10.5px; color: var(--ink-3); margin-top: 4px }

table { width: 100%; border-collapse: collapse; font-size: 13px }
th { text-align: left; font-weight: 500; color: var(--ink-2); font-size: 12px; padding: 0 10px 10px; white-space: nowrap }
td { padding: 9px 10px; border-top: 1px solid var(--glass-edge); vertical-align: top }
tbody tr:hover td { background: var(--card) }
td.n, th.n { text-align: right; white-space: nowrap }
.scroll { overflow-x: auto }
.scroll table { min-width: 560px }
.reasons { margin: 0; padding-left: 16px; font-size: 12.5px; color: var(--ink-2) }
.steps { margin: 0; padding-left: 20px; display: flex; flex-direction: column; gap: 8px; max-width: 74ch }
pre { margin: 0; font: 12px/1.55 var(--f-num); overflow-x: auto; white-space: pre }
.hint { font-size: 11.5px; color: var(--ink-3); margin-top: 12px }

[data-tip], [data-f] { cursor: help }
.i { flex: none; display: inline-grid; place-items: center; width: 15px; height: 15px; border-radius: 50%; font-size: 10px; font-weight: 700; line-height: 1;
  border: 1px solid currentColor; opacity: .7; font-family: var(--f-ui) }
.i:hover, .i:focus-visible { opacity: 1 }
.tip { position: fixed; z-index: 30; left: 0; top: 0; max-width: min(320px, calc(100vw - 24px)); padding: 11px 13px; border-radius: 14px;
  background: var(--solid); color: var(--solid-fg); font-size: 12.5px; line-height: 1.5; box-shadow: 0 14px 34px -10px var(--shadow);
  pointer-events: none; opacity: 0; transform: translateY(4px); transition: opacity .15s, transform .15s }
.tip.on { opacity: 1; transform: none }
.tip .t { display: block; font-weight: 600; margin-bottom: 3px }
.tip .r { display: flex; justify-content: space-between; gap: 14px }
.tip .v { font-family: var(--f-num); font-variant-numeric: tabular-nums }
.tip hr { border: 0; border-top: 1px solid currentColor; opacity: .2; margin: 7px 0 }

.dock { position: fixed; z-index: 5; left: 50%; transform: translateX(-50%); bottom: calc(16px + env(safe-area-inset-bottom, 0px));
  display: flex; gap: 4px; padding: 6px; border-radius: var(--r-pill); max-width: calc(100vw - 24px); overflow-x: auto }
.dock button { font: inherit; font-size: 13px; font-weight: 500; color: var(--ink-2); background: transparent; border: 0; padding: 9px 15px; border-radius: var(--r-pill); cursor: pointer; transition: background .2s, color .2s; white-space: nowrap }
.dock button:hover { color: var(--ink) }
.dock button[aria-current="page"] { background: var(--card-hi); color: var(--ink); box-shadow: 0 4px 14px -6px var(--shadow) }
button:focus-visible, [tabindex]:focus-visible { outline: 2px solid var(--me); outline-offset: 2px }

@media (prefers-reduced-motion: reduce) { .view { animation: none } .card, .tip { transition: none } }
@media (max-width: 860px) { .tiles { grid-template-columns: repeat(2, minmax(0, 1fr)) } .bar .chip.src { display: none } }
@media (max-width: 520px) {
  .who span { display: none }
  .fc { grid-template-columns: minmax(0, 1fr) auto }
  .fc .name { grid-column: 1 / -1; margin-top: 6px }
  .tile .big { font-size: 24px }
  .dock button { padding: 9px 11px; font-size: 12.5px }
}
</style>
</head>
<body>
<div class="room" aria-hidden="true"><i class="panel"></i><i class="shelf"></i><i class="frame"><b style="height:100%"></b><b style="height:58%"></b><b style="height:42%"></b><b style="height:32%"></b><b style="height:26%"></b><b style="height:22%"></b><b style="height:19%"></b><b style="height:17%"></b><b style="height:15%"></b></i><i class="lamp"></i><i class="sofa"></i><i class="plant"></i><i class="table"></i></div>

<div class="app">
  <header class="bar glass">
    <div class="who" data-tip="who" tabindex="0"><b>JE</b><span>Journal entry testing</span></div>
    <div class="mid"><span class="orb" aria-hidden="true"></span><span id="midline"></span></div>
    <span class="chip src num" id="period" data-tip="data" tabindex="0"></span>
    <button type="button" class="chip" id="theme" aria-label="Switch light or dark">Theme</button>
  </header>
  <main class="stage glass" id="stage"></main>
</div>

<nav class="dock glass" aria-label="Views">
  <button type="button" data-view="overview">Overview</button>
  <button type="button" data-view="tests">Tests</button>
  <button type="button" data-view="benford">Benford</button>
  <button type="button" data-view="sample">Sample</button>
  <button type="button" data-view="method">Method</button>
</nav>
<div class="tip" id="tip" role="tooltip"></div>

<script id="data" type="application/json">/*DATA*/</script>
<script>
const D = JSON.parse(document.getElementById("data").textContent);
const P = D.population;
const stage = document.getElementById("stage"), tip = document.getElementById("tip");
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const fmt = n => Number(n).toLocaleString("en-US", {minimumFractionDigits: 2, maximumFractionDigits: 2});
const pct = (x, d = 1) => (100 * x).toFixed(d) + "%";
const info = key => `<span class="i" data-tip="${key}" tabindex="0" aria-label="What does this mean?">?</span>`;

const TIPS = {
  who: `<span class="t">What this is</span>Rule-based journal entry tests for an audit. Each entry gets a score: the sum of the weights of the tests it hits.`,
  data: `<span class="t">Population</span>${P.entries.toLocaleString()} entries, ${P.lines.toLocaleString()} lines, effective dates ${esc(P.first_date)} to ${esc(P.last_date)}.`,
  score: `<span class="t">Risk score</span>Weighted sum of rule hits. Weights live in the config file, so the score is fully traceable to its reasons.`,
  mad: `<span class="t">MAD</span>Mean absolute deviation between observed and Benford proportions, averaged over all digit bins. Bands follow Nigrini.`,
  chi: `<span class="t">Chi-square</span>Sum of (observed - expected)^2 / expected over digit bins. With large N almost any real data set rejects, so read it next to MAD.`,
  z: `<span class="t">Spike</span>A digit bin with z above the configured limit and more entries than expected. Entries in spike bins are flagged by benford_spike.`,
  topn: `<span class="t">Sample selection</span>Top entries by score, then by amount. A starting point for targeted testing, not a statistical sample.`
};

function bars(rows, key, max) {
  return `<div class="fc">${rows.map((r, i) => `<div class="row" data-f="${key}:${i}" tabindex="0" aria-label="${esc(r.name)}">
    <div class="name">${esc(r.name)}<small>${esc(r.small)}</small></div>
    <div class="ftrack"><i class="fill" style="width:${Math.min(100, 100 * r.v / max)}%;--c:${r.c}"></i>${r.b == null ? "" : `<i class="base" style="left:${Math.min(100, 100 * r.b / max)}%"></i>`}</div>
    <div class="val num">${esc(r.label)}</div></div>`).join("")}</div>`;
}
const CHARTS = {};

function overview() {
  const tests = D.tests.slice().sort((a, b) => b.hits - a.hits);
  const maxHits = Math.max(1, ...tests.map(t => t.hits));
  CHARTS.t = tests.map(t => ({tip: `<span class="t">${esc(t.title)}</span>${esc(t.what)}<hr><div class="r"><span>Entries hit</span><span class="v">${t.hits}</span></div><div class="r"><span>Weight</span><span class="v">${t.weight}</span></div>`}));
  const top = D.entries[0];
  const b1 = D.benford["1"], b2 = D.benford["2"];
  const tone = c => c.startsWith("close") || c.startsWith("accept") ? "good" : c.startsWith("marg") ? "warn" : "bad";
  return `<div class="head"><div><h1>Which journal entries need a closer look?</h1>
    <p class="sub">${P.entries.toLocaleString()} entries ran through ${D.tests.length} tests. ${P.flagged_entries.toLocaleString()} hit at least one; the top ${D.top_n.length} by risk score are listed under Sample.</p></div>
    <span class="tag">je-testing ${esc(D.version)}</span></div>
  <div class="tiles">
    <div class="card lift tile"><span class="lbl">Entries tested</span><span class="big num">${P.entries.toLocaleString()}</span><span class="pill flat">${P.lines.toLocaleString()} lines</span></div>
    <div class="card lift tile solid"><span class="lbl">Flagged by any test</span><span class="big num">${P.flagged_entries.toLocaleString()}</span><span class="note">${pct(P.flagged_entries / Math.max(1, P.entries))} of entries</span></div>
    <div class="card lift tile"><span class="lbl">Highest score ${info("score")}</span><span class="big num">${top ? top.score : 0}</span><span class="pill bad">${top ? esc(top.entry_id) : "none"}</span></div>
    <div class="card lift tile"><span class="lbl">Benford 1-digit MAD ${info("mad")}</span><span class="big num">${b1.mad.toFixed(4)}</span><span class="pill ${tone(b1.conformity)}">${esc(b1.conformity)}</span></div>
  </div>
  <section class="card panel-card"><div class="row-head"><h2>Entries hit per test</h2>
    <div class="legend"><span><i class="sw" style="--c:var(--me)"></i>weight 3+</span><span><i class="sw" style="--c:var(--warn)"></i>weight 2</span><span><i class="sw" style="--c:var(--good)"></i>weight 1</span></div></div>
    ${bars(tests.map(t => ({name: t.title, small: t.id + ", weight " + t.weight, v: t.hits, label: String(t.hits), c: t.weight >= 3 ? "var(--me)" : t.weight >= 2 ? "var(--warn)" : "var(--good)"})), "t", maxHits)}
    <p class="hint">Hover or tap a row for what the test checks. Benford 2-digit: MAD ${b2.mad.toFixed(5)} (${esc(b2.conformity)}).</p></section>`;
}

function tests() {
  return `<div class="head"><div><h1>Tests and weights</h1><p class="sub">Every test is a plain rule. The score of an entry is the sum of the weights of the tests it hits; change weights in the TOML config.</p></div></div>
  <section class="card panel-card solid-read"><div class="scroll"><table><thead><tr><th>Test</th><th>What it checks</th><th class="n">Weight</th><th class="n">Entries hit</th></tr></thead>
  <tbody>${D.tests.map(t => `<tr><td><b>${esc(t.title)}</b><br><span class="note num">${esc(t.id)}</span></td><td>${esc(t.what)}</td><td class="n num">${t.weight}</td><td class="n num">${t.hits}</td></tr>`).join("")}</tbody></table></div></section>`;
}

function benford() {
  const b1 = D.benford["1"], b2 = D.benford["2"];
  const max1 = Math.max(...b1.rows.map(r => Math.max(r.observed, r.expected))) * 1.08;
  CHARTS.b = b1.rows.map(r => ({tip: `<span class="t">First digit ${r.digits}</span><div class="r"><span>Count</span><span class="v">${r.count}</span></div><div class="r"><span>Observed</span><span class="v">${pct(r.observed, 2)}</span></div><div class="r"><span>Benford</span><span class="v">${pct(r.expected, 2)}</span></div><div class="r"><span>z</span><span class="v">${r.z.toFixed(2)}</span></div>`}));
  const max2 = Math.max(...b2.rows.map(r => Math.max(r.observed, r.expected))) * 1.1;
  const spikes = new Set(b2.spikes);
  CHARTS.c = b2.rows.map(r => ({tip: `<span class="t">First two digits ${r.digits}</span><div class="r"><span>Count</span><span class="v">${r.count}</span></div><div class="r"><span>Observed</span><span class="v">${pct(r.observed, 2)}</span></div><div class="r"><span>Benford</span><span class="v">${pct(r.expected, 2)}</span></div><div class="r"><span>z</span><span class="v">${r.z.toFixed(2)}</span></div>${spikes.has(r.digits) ? "<hr>Spike: entries here are flagged." : ""}`}));
  return `<div class="head"><div><h1>Benford's law</h1><p class="sub">Leading digits of debit amounts of ${D.benford_min} or more. Bars are what the ledger shows; ticks are what Benford's law predicts.</p></div></div>
  <div class="tiles">
    <div class="card tile"><span class="lbl">1-digit chi-square ${info("chi")}</span><span class="big num">${b1.chi2.toFixed(1)}</span><span class="note num">df ${b1.df}, p ${b1.p_value.toPrecision(3)}</span></div>
    <div class="card tile"><span class="lbl">1-digit MAD ${info("mad")}</span><span class="big num">${b1.mad.toFixed(4)}</span><span class="note">${esc(b1.conformity)}</span></div>
    <div class="card tile"><span class="lbl">2-digit chi-square</span><span class="big num">${b2.chi2.toFixed(1)}</span><span class="note num">df ${b2.df}, p ${b2.p_value.toPrecision(3)}</span></div>
    <div class="card tile solid"><span class="lbl">2-digit MAD</span><span class="big num">${b2.mad.toFixed(5)}</span><span class="note">${esc(b2.conformity)}</span></div>
  </div>
  <div class="grid2">
  <section class="card panel-card"><div class="row-head"><h2>First digit, N=${b1.n.toLocaleString()}</h2><div class="legend"><span><i class="sw" style="--c:var(--good)"></i>observed</span><span><i class="tk"></i>Benford</span></div></div>
    ${bars(b1.rows.map(r => ({name: String(r.digits), small: r.count + " amounts", v: r.observed, b: r.expected, label: pct(r.observed) + " vs " + pct(r.expected), c: r.z > 3 ? "var(--me)" : "var(--good)"})), "b", max1)}</section>
  <section class="card panel-card"><div class="row-head"><h2>First two digits ${info("z")}</h2><div class="legend"><span><i class="sw" style="--c:var(--good)"></i>observed</span><span><i class="sw" style="--c:var(--me)"></i>spike</span><span><i class="tk"></i>Benford</span></div></div>
    <div class="cols">${b2.rows.map((r, i) => `<div class="c" data-f="c:${i}" tabindex="0" aria-label="${r.digits}"><i style="height:${100 * r.observed / max2}%;--c:${spikes.has(r.digits) ? "var(--me)" : "var(--good)"}"></i><u style="bottom:${100 * r.expected / max2}%"></u></div>`).join("")}</div>
    <div class="cols-axis num">${[10,20,30,40,50,60,70,80,90].map(t => `<span>${t}</span>`).join("")}</div>
    <p class="hint">Spike bins: ${b2.spikes.length ? b2.spikes.join(", ") : "none"}.</p></section>
  </div>`;
}

function sample() {
  const rows = D.entries.slice(0, D.top_n.length);
  return `<div class="head"><div><h1>Top ${rows.length} entries for testing ${info("topn")}</h1><p class="sub">Sorted by risk score, then amount. Each reason names the test and the fact that tripped it.</p></div></div>
  <section class="card panel-card solid-read"><div class="scroll"><table><thead><tr><th class="n">#</th><th>Entry</th><th class="n">Score</th><th>Posted</th><th>User</th><th class="n">Amount</th><th>Reasons</th></tr></thead>
  <tbody>${rows.map((e, i) => `<tr><td class="n num">${i + 1}</td><td class="num">${esc(e.entry_id)}<br><span class="note">${esc(e.source)}${e.vendor ? " / " + esc(e.vendor) : ""}</span></td><td class="n num">${e.score}</td><td class="num">${esc(e.posted_at)}</td><td>${esc(e.user)}</td><td class="n num">${fmt(e.amount)}</td><td><ul class="reasons">${e.reasons.map(r => `<li>${esc(r)}</li>`).join("")}</ul></td></tr>`).join("")}</tbody></table></div></section>`;
}

function method() {
  return `<div class="head"><div><h1>How it works</h1><p class="sub">Plain rules, a weighted score, and Benford statistics. Nothing here is a model; every flag can be traced to one line of config.</p></div></div>
  <div class="grid2">
    <section class="card panel-card solid-read"><h2>Score</h2><p>score(entry) = sum of weight(test) for every test the entry hits. Ties break on amount, then entry id.</p>
      <h2>Benford</h2><p>Expected share of leading digits d: log10(1 + 1/d). Chi-square = sum (O - E)^2 / E with 8 (one digit) or 89 (two digits) degrees of freedom. MAD = mean |observed share - expected share|. z uses a 1/(2N) continuity correction.</p></section>
    <section class="card panel-card"><h2>Limits</h2><ol class="steps">
      <li>Rules catch the patterns they were written for. They do not find a well-hidden fraud that looks normal.</li>
      <li>Rare-pair and seldom-used tests use this period as their own baseline unless a history file is given.</li>
      <li>Benford needs many amounts across several orders of magnitude; payroll or fixed fees will not fit it.</li>
      <li>Weights are judgement, not fitted. Change them to match your risk assessment.</li></ol></section>
  </div>`;
}

let tipFor = null;
function tipHTML(el) {
  if (el.dataset.tip) return TIPS[el.dataset.tip] || "";
  if (el.dataset.f) { const [k, i] = el.dataset.f.split(":"); return (CHARTS[k] && CHARTS[k][+i] || {}).tip || "" }
  return "";
}
function showTip(el) {
  const html = tipHTML(el);
  if (!html) return hideTip();
  tipFor = el; tip.innerHTML = html; tip.classList.add("on");
  const r = (el.classList.contains("row") ? el.querySelector(".ftrack") : el).getBoundingClientRect();
  const t = tip.getBoundingClientRect(), pad = 12;
  const left = Math.max(pad, Math.min(r.left + r.width / 2 - t.width / 2, innerWidth - t.width - pad));
  let top = r.top - t.height - 10;
  if (top < pad) top = Math.min(r.bottom + 10, innerHeight - t.height - pad);
  tip.style.left = left + "px"; tip.style.top = Math.max(pad, top) + "px";
}
function hideTip() { tipFor = null; tip.classList.remove("on") }
const SEL = "[data-tip],[data-f]";
document.addEventListener("pointerover", e => { if (e.pointerType !== "mouse") return; const el = e.target.closest(SEL); if (el && el !== tipFor) showTip(el); else if (!el && tipFor) hideTip() });
document.addEventListener("click", e => { const el = e.target.closest(SEL); if (el) { el === tipFor && e.pointerType !== "mouse" ? hideTip() : showTip(el) } else hideTip() });
document.addEventListener("focusin", e => { const el = e.target.closest(SEL); if (el && e.target === el) showTip(el) });
document.addEventListener("focusout", hideTip);
document.addEventListener("keydown", e => { if (e.key === "Escape") hideTip() });
addEventListener("scroll", hideTip, {passive: true});
addEventListener("resize", hideTip);

const root = document.documentElement;
const qs = new URLSearchParams(location.search).get("theme");
if (qs === "dark" || qs === "light") root.dataset.theme = qs;
document.getElementById("theme").addEventListener("click", () => {
  const dark = root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  root.dataset.theme = dark ? "light" : "dark";
});
document.getElementById("midline").textContent = `${P.flagged_entries} of ${P.entries} entries flagged, top ${D.top_n.length} selected`;
document.getElementById("period").textContent = `${P.first_date} to ${P.last_date}`;

const VIEWS = {overview, tests, benford, sample, method};
function show(name, keepHash) {
  hideTip();
  const cur = VIEWS[name] ? name : "overview";
  stage.innerHTML = `<div class="view">${VIEWS[cur]()}</div>`;
  document.querySelectorAll(".dock button").forEach(b => b.dataset.view === cur ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current"));
  if (!keepHash) { try { history.replaceState(null, "", "#" + cur) } catch (_) {} scrollTo({top: 0}) }
}
document.querySelectorAll(".dock button").forEach(b => b.addEventListener("click", () => show(b.dataset.view)));
addEventListener("hashchange", () => show(location.hash.slice(1), true));
show(location.hash.slice(1), true);
</script>
</body>
</html>
"""


def render_html(res: Results) -> str:
    data = res.to_dict()
    data["entries"] = [entry_row(s) for s in res.flagged[: max(res.cfg.general.top_n, 1)]]
    data["benford_min"] = res.cfg.benford.min_amount
    payload = json.dumps(data, default=str).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return TEMPLATE.replace("/*DATA*/", payload)


def write_html(res: Results, out: Path) -> Path:
    p = out / "report.html"
    p.write_text(render_html(res), encoding="utf-8")
    return p
