/* NHL game page, recap v10 layout: the posted recap's panels as live sections, each opening into a deeper layer.
   Data: /data/nhl/games/<id>.json, field v10 (site/scripts/export/nhl_recap.py). Called from nhl.js gamePage. */
import {
  $, $$, esc, ord, pc, f1, f2, sgn, plural, longDate, INK, MUT, HAIR, PAPER, ACC, mix,
  el, txt, responsive, svgIn, path, hoverable, toc, seg, section, note, table, wpChart, lines, strip, mount, bindSeg, arrow, spark,
} from "./core.js";

const MINUS = "\u2212";
const ordN = (n) => (n == null ? "-" : n.toLocaleString("en-US") + ((n % 100 >= 11 && n % 100 <= 13) ? "th" : ({ 1: "st", 2: "nd", 3: "rd" })[n % 10] || "th"));
const sg = (x, d = 1) => (x == null ? "-" : Math.abs(x) < 0.5 * 10 ** -d ? (0).toFixed(d) : (x > 0 ? "+" : MINUS) + Math.abs(x).toFixed(d));
const sgp = (x) => (x == null ? "-" : Math.abs(x) < 0.0005 ? "0.0%" : (x > 0 ? "+" : MINUS) + Math.abs(100 * x).toFixed(1) + "%");
const mmss = (s) => { s = Math.round(s || 0); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
const sv3 = (s, n) => (n ? (s / n).toFixed(3).replace(/^0/, "") : "-");
const cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1).replace(/-/g, " ") : "");
const kindOf = (t) => ({ wrist: "Wrist/snap", snap: "Wrist/snap" })[t] || cap(t);
const HQ = 0.15;

/** Team-color chip: background mixed toward the paper, text in whichever of ink or paper reads better. */
export const rgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
const contrast = (a, b) => (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
export function tint(c, a) {
  const P = rgb(PAPER), m = rgb(c).map((v, i) => Math.round(v * a + P[i] * (1 - a)));
  const L = lum(m), fg = contrast(L, lum(rgb(PAPER))) > contrast(L, lum(rgb(INK))) ? PAPER : INK;
  return { bg: `rgb(${m.join(",")})`, fg };
}
const chip = (c, a, t, title = "") => { const k = tint(c, Math.max(0, Math.min(1, a))); return `<i class="rk2" style="background:${k.bg};color:${k.fg}"${title ? ` title="${esc(title)}"` : ""}>${t}</i>`; };

const ROW = {
  xg5: { label: "xG (5-on-5)", fmt: f2 }, xg: { label: "xG (all)", sup: 1, fmt: f2 }, oz: { label: "Off. zone time (est.)", fmt: (v) => (100 * v).toFixed(1) + "%" },
  lead: { label: "Time in the lead", fmt: mmss }, hq: { label: "High-quality chances", sup: 2, fmt: (v) => String(Math.round(v)), avgFmt: f1 },
  slot: { label: "Inner-slot shots", fmt: (v) => String(Math.round(v)), avgFmt: f1 }, ppg: { label: "Power-play goals", fmt: (v) => String(Math.round(v)), avgFmt: f2 },
  ppxg: { label: "Power-play xG", fmt: f2 }, foxg: { label: "xG off faceoffs", sup: 3, fmt: f2 }, fo: { label: "Faceoffs won", fmt: (v) => (100 * v).toFixed(1) + "%" },
  imp: { label: "Faceoff win impact", sup: 3, fmt: sgp },
};
const GROUPS = [["pct", ["xg5", "xg", "oz", "lead"], ""], ["avg", ["hq", "slot"], "Above or below an average NHL game"],
  ["share", ["ppg", "ppxg", "foxg"], "Share of that team's own goals or xG"], ["usual", ["fo", "imp"], "That team's season average"]];

/* ---------- the full sheet: away net on the left, home net on the right ---------- */
function rinkSheet(svg, w, k, uid) {
  const hh = 85 * k, cy = hh / 2, gl = 11 * k, bl = 75 * k, R = 28 * k;
  el("rect", { x: 1, y: 1, width: w - 2, height: hh - 2, rx: R, fill: "#FBF8F2" }, svg);
  const defs = el("defs", {}, svg);
  const cp = el("clipPath", { id: "ice" + uid }, defs); el("rect", { x: 1, y: 1, width: w - 2, height: hh - 2, rx: R }, cp);
  const f = el("filter", { id: "hb" + uid, x: "-20%", y: "-20%", width: "140%", height: "140%" }, defs); el("feGaussianBlur", { stdDeviation: 4.3 * k }, f);
  return { hh, cy, gl, bl, R };
}
function rinkLines(svg, w, k, g) {
  const { hh, cy, gl, bl } = g;
  const ln = (x, c, sw, d) => el("line", { x1: x, x2: x, y1: 1, y2: hh - 1, stroke: c, "stroke-width": sw, "stroke-dasharray": d || null }, svg);
  ln(w / 2, ACC, Math.max(2, 1.1 * k), `${3.4 * k} ${2 * k}`); ln(bl, "#5E8FCB", Math.max(2.5, 1.4 * k)); ln(w - bl, "#5E8FCB", Math.max(2.5, 1.4 * k));
  ln(gl, ACC, 1.2); ln(w - gl, ACC, 1.2);
  [[gl, 1], [w - gl, -1]].forEach(([ex, s]) => {
    el("path", { d: `M${ex},${cy - 6 * k} A${6 * k},${6 * k} 0 0 ${s > 0 ? 1 : 0} ${ex},${cy + 6 * k}`, fill: "#9CC3F5", "fill-opacity": 0.55, stroke: ACC, "stroke-width": 1.2 }, svg);
    el("rect", { x: ex - (s > 0 ? 3.6 * k : 0), y: cy - 3 * k, width: 3.6 * k, height: 6 * k, rx: 2, fill: PAPER, stroke: INK, "stroke-width": 1.6 }, svg);
    const sl = [[0, -9], [20, -11], [20, 11], [0, 9]].map(([d, l]) => [ex + s * d * k, cy + l * k]);
    el("polyline", { points: sl.map((p) => p.map((v) => v.toFixed(1)).join(",")).join(" "), fill: "none", stroke: INK, "stroke-width": 1.3, "stroke-dasharray": "5 4" }, svg);
    [-22, 22].forEach((q) => el("circle", { cx: ex + s * 20 * k, cy: cy + q * k, r: 15 * k, fill: "none", stroke: ACC, "stroke-opacity": 0.35, "stroke-width": 1.1 }, svg));
  });
  el("rect", { x: 1, y: 1, width: w - 2, height: hh - 2, rx: 28 * k, fill: "none", stroke: INK, "stroke-width": 2.5 }, svg);
}

export function renderGame(G, P, X) {
  const V = G.v10, h = G.home, a = G.away, ca = G.ink[a], ch = G.ink[h];
  const { lg, href, heat, teamFile, perGame, clk, STR } = X;
  const gc = (t) => G.ink[t];
  const nm = (t) => (t === h ? G.home_name : G.away_name);
  const tnm = (t, s) => `<b class="${s == null ? "tn" : "pn"}" style="color:${gc(t)}">${esc(s ?? nm(t))}</b>`;
  const win = G.score[h] > G.score[a] ? h : a, lose = win === h ? a : h, wh = win === h;
  const wv = (p) => (wh ? p : 1 - p);   // win chance from the winner's side
  const ot = G.end_m > 60, so = G.outcome === "SO";
  const S = V.shots.map((s) => (s.type === "nan" ? { ...s, type: "" } : s)), goals = G.goals;
  const shotsOf = (t) => S.filter((s) => s.team === t);
  const nonEN = (t) => shotsOf(t).filter((s) => s.st !== "EN");
  const xgT = (t) => nonEN(t).reduce((q, s) => q + s.xg, 0);
  const goalShot = goals.map((g) => S.filter((s) => s.g && s.team === g.team).sort((p, q) => Math.abs(p.m - g.m) - Math.abs(q.m - g.m))[0] || null);
  const perOf = (m) => (m < 20 ? 1 : m < 40 ? 2 : m < 60 ? 3 : 4);
  const PERS = [1, 2, 3, ...(ot ? [4] : [])], PLAB = { 1: "1st", 2: "2nd", 3: "3rd", 4: "OT" };
  const lsLab = ["1", "2", "3", "OT", "SO"];
  const lsIdx = G.linescore[a].map((_, i) => i).filter((i) => i < 3 || (i === 3 && ot) || (i === 4 && so));
  const rec = (t) => (V.story.records && V.story.records[t]) || "";
  const St = V.story;

  /* ---------- header ---------- */
  const teamHead = (t, tail) => `<div class="rc-tm">${lg(t, "lg big")}<div><div class="rc-nm" style="color:${gc(t)}">${esc(nm(t))} ${G.score[t]}${tail}</div><div class="rc-rec" style="color:${gc(t)}">${esc(rec(t))}</div></div></div>`;
  const ls = `<table class="rc-ls"><thead><tr><th></th>${lsIdx.map((i) => `<th>${lsLab[i]}</th>`).join("")}<th>F</th><th>Shots</th><th>xG</th></tr></thead><tbody>${[a, h].map((t) => `<tr><td class="l"><b style="color:${gc(t)}">${esc(t)}</b></td>${lsIdx.map((i) => `<td>${G.linescore[t][i]}</td>`).join("")}<td><b class="rc-f">${G.score[t]}</b></td><td>${G.sog[t]}</td><td>${f2(G.xg_posted && G.xg_posted[t] != null ? G.xg_posted[t] : xgT(t))}</td></tr>`).join("")}</tbody></table>`;

  /* ---------- how it swung ---------- */
  let ga = 0, gh = 0, prev = wv(V.swings.start);
  const swRows = goals.map((g, i) => {
    ga += g.team === a; gh += g.team === h; const p = wv(g.wp), d = Math.abs(p - prev); prev = p; const q = goalShot[i];
    const what = q ? `${q.type ? kindOf(q.type) + ", " : ""}${Math.round(q.d)} ft` : esc(kindOf(g.shot));
    return `<tr class="row" tabindex="0" data-mom="${g.m}"><td class="l">${esc(clk(g.m))}</td><td class="l"><span class="disc" style="background:${gc(g.team)}">${i + 1}</span> ${tnm(g.team, g.scorer)}${g.tag ? ` <span class="pill">${esc(g.tag)}</span>` : ""}<span class="mob sub"><br>${what}${q ? `, ${f2(q.xg)} xG` : ""}</span></td>
      <td class="l dsk">${what}</td><td class="dsk">${q ? f2(q.xg) : ""}</td><td><b>${ga}-${gh}</b></td><td style="color:${gc(win)}"><b>${pc(p)}</b></td><td><b style="color:${gc(g.team)}">${Math.round(d * 100) ? "+" + Math.round(d * 100) : "<1"}</b></td></tr>`;
  }).join("");
  const kept = goals.length <= 5 ? S.filter((s) => !s.g && s.st !== "EN").sort((p, q) => q.xg - p.xg).slice(0, 6 - goals.length) : [];
  const swingTable = `<div class="scroll"><table class="rc-t"><thead><tr><th class="l"></th><th class="l"></th><th class="l dsk">Shot</th><th class="dsk">xG</th><th>${esc(a)}-${esc(h)}</th><th style="color:${gc(win)}">${esc(nm(win))} win</th><th>Move</th></tr></thead><tbody>
    <tr><td class="l">Puck drop</td><td></td><td class="dsk"></td><td class="dsk"></td><td><b>0-0</b></td><td style="color:${gc(win)}"><b>${pc(wv(V.swings.start))}</b></td><td></td></tr>${swRows}
    ${so ? `<tr><td class="l">Shootout</td><td class="l">${tnm(win)}</td><td class="dsk"></td><td class="dsk"></td><td><b>${G.score[a]}-${G.score[h]}</b></td><td style="color:${gc(win)}"><b>100%</b></td><td></td></tr>` : ""}</tbody></table></div>
    ${kept.length ? `<h3 class="rc-mh">Best chances kept out</h3><div class="scroll"><table class="rc-t"><tbody>${kept.map((s) => `<tr><td class="l">${esc(clk(s.m))}</td><td class="l">${tnm(s.team, s.who)}<span class="mob sub"><br>${s.type ? kindOf(s.type) + ", " : ""}${Math.round(s.d)} ft</span></td><td class="l dsk">${s.type ? kindOf(s.type) + ", " : ""}${Math.round(s.d)} ft</td><td><b>${Math.round(100 * s.xg)}% to score</b></td></tr>`).join("")}</tbody></table></div>` : ""}`;
  // every swing: each event's jump plus the clock's drift between events; together they add up to the whole game
  const swAll = []; let pv = V.swings.start, pm = 0;
  const pushDrift = (m1, before) => { if (Math.round(100 * Math.abs(before - pv)) >= 1 && m1 - pm > 0.05) swAll.push({ m: pm, m1, k: "drift", before: pv, after: before }); };
  V.swings.events.forEach((e) => { pushDrift(e.m, e.before); swAll.push(e); pv = e.after; pm = e.m; });
  pushDrift(V.swings.end_m, V.swings.end);
  const evLabel = (e) => e.k === "goal" ? `Goal: ${tnm(e.team, e.who)}${e.tag ? ` (${esc(e.tag)})` : ""}, ${e.score[0]}-${e.score[1]}`
    : e.k === "pen" ? `Penalty: ${tnm(e.team, e.who)}, ${esc(e.desc)}${e.dur ? ` (${e.dur} min)` : ""}` : `The clock runs, ${esc(clk(e.m))} to ${esc(clk(e.m1))}`;

  /* ---------- deserve to win ---------- */
  const Dg = V.grid, R = 8, C = 7;
  const top = (p, n) => [...Array(n - 1)].map((_, i) => p[i] || 0).concat([p.slice(n - 1).reduce((s, v) => s + v, 0)]);
  const pa = top(Dg.away, R), ph = top(Dg.home, C);
  const J = pa.map((x) => ph.map((y) => x * y)), mx = Math.max(...J.flat());
  const dA = 1 - G.dtw_home, dTeam = dA >= 0.5 ? a : h, dP = Math.max(dA, 1 - dA);
  let best = [-1, 0, 0];
  for (let r = 0; r < R - 1; r++) for (let c = 0; c < C - 1; c++) if ((dTeam === a ? r > c : c > r) && J[r][c] > best[0]) best = [J[r][c], r, c];
  let fa = G.score[a], fh = G.score[h]; if (so) fa = fh = Math.min(fa, fh);
  const fr = Math.min(fa, R - 1), fc = Math.min(fh, C - 1);
  const gridHTML = `<div class="scroll"><table class="rc-grid"><caption class="sr-only">Chance of each final score when every shot is replayed</caption>
    <thead><tr><th></th><th></th><th colspan="${C}" style="color:${ch}">${esc(nm(h))} goals</th></tr><tr><th></th><th></th>${ph.map((_, c) => `<th style="color:${ch}">${c}${c === C - 1 ? "+" : ""}</th>`).join("")}</tr></thead>
    <tbody>${J.map((row, r) => `<tr>${r === 0 ? `<th rowspan="${R}" class="rc-vl" style="color:${ca}"><span>${esc(nm(a))} goals</span></th>` : ""}<th style="color:${ca}">${r}${r === R - 1 ? "+" : ""}</th>${row.map((v, c) => {
      const col = r > c ? ca : c > r ? ch : INK, isB = best[1] === r && best[2] === c, isF = fr === r && fc === c;
      return `<td><button type="button" class="gc2${isF ? " fin" : ""}" data-rc="${r}-${c}" style="color:${v >= 0.005 ? mix(col, 0.6 + 0.4 * v / mx) : MUT};${isB ? `background:${mix(dTeam === a ? ca : ch, 0.2)}` : ""}" aria-label="${esc(nm(a))} ${r}, ${esc(nm(h))} ${c}: ${(v * 100).toFixed(1)}%">${v >= 0.005 ? Math.round(v * 100) + "%" : "·"}</button></td>`; }).join("")}</tr>`).join("")}</tbody></table></div>`;
  // margin distribution and the replay's three parts
  const marg = {}; Dg.away.forEach((x, i) => Dg.home.forEach((y, j) => { marg[i - j] = (marg[i - j] || 0) + x * y; }));
  const pA = Object.entries(marg).filter(([k]) => +k > 0).reduce((s, [, v]) => s + v, 0), pT = marg[0] || 0, pH = 1 - pA - pT;

  /* ---------- the chances ---------- */
  const CH = V.chances, T = CH.teams;
  const teamGoals = (t) => goals.filter((g) => g.team === t).length;
  const vtxt = (k, t) => {
    const v = T[t][k].v;
    if (k === "ppg") return `${G.ppg[t]} for ${G.ppo[t]}`;
    if (k === "fo") return `${G.fo_wins[t]} (${Math.round(100 * v)}%)`;
    return ROW[k].fmt(v);
  };
  const chipFor = (g, k, t) => {
    const c = gc(t), m = T[t][k];
    if (g === "pct") return chip(c, 0.07 + 0.85 * m.pct ** 2.2, ord(Math.floor(m.pct * 100 + 1e-9)), `Better than ${Math.floor(m.pct * 100 + 1e-9)}% of ${CH.n.toLocaleString()} team games this season`);
    if (g === "avg") { const d = m.v - Math.round(CH.avg[k]), z = Math.max(-1, Math.min(1, (m.v - CH.avg[k]) / CH.sd[k] / 2)); return chip(c, 0.07 + 0.85 * Math.max(z, 0) ** 0.8, Math.abs(d) < 0.5 ? "0" : sg(d, 0), `An average NHL team game has ${Math.round(CH.avg[k])}`); }
    if (g === "share") { const of = k === "ppg" ? teamGoals(t) : T[t].xg.v; return of ? chip(c, 0.07 + 0.85 * Math.min(m.v / of, 1), Math.round(100 * m.v / of) + "%") : chip(c, 0.07, "\u2013"); }
    if (g === "usual") return chip(c, m.v > m.mean ? 0.38 : 0.07, k === "fo" ? Math.round(100 * m.mean) + "%" : sgp(m.mean), `${nm(t)} season average`);
    return "";
  };
  const chancesHTML = `<div class="rc-ch" aria-label="The chances, with ranks">
    <div class="rc-cr rc-hd"><span>Percentile</span><b style="color:${ca}">${esc(a)}</b><span></span><b style="color:${ch}">${esc(h)}</b><span>Percentile</span></div>
    ${GROUPS.map(([g, ks, title], n) => `${n ? `<div class="rc-gt">${esc(title)}</div>` : ""}<div class="rc-cg">${ks.map((k) => `<button type="button" class="rc-cr" data-row="${k}" aria-label="${esc(ROW[k].label)}: open the season trend">${chipFor(g, k, a)}<b>${vtxt(k, a)}</b><span>${esc(ROW[k].label)}${ROW[k].sup ? `<sup>${ROW[k].sup}</sup>` : ""}</span><b>${vtxt(k, h)}</b>${chipFor(g, k, h)}</button>`).join("")}</div>`).join("")}</div>
    <p class="rc-fn">Percentile: share of the ${CH.n.toLocaleString()} team games this season (both sides of every game through this one) with a lower number; 90th = better than 90% of games. Counts compare whole numbers with an average NHL game (7 against a typical 5 is +2).<br><sup>1</sup>No empty net. <sup>2</sup>15%+ to score. <sup>3</sup>Shots within 10 seconds by the team that won the draw; win impact is their effect on Deserve to win.</p>`;

  /* ---------- goaltenders ---------- */
  const GV = V.goalies, gcols = [a, h].flatMap((t) => (GV.teams[t] || []).map((q) => ({ t, q })));
  const gRows = [["Saves", ({ q }) => `${sv3(q.saves, q.sa)} (${q.saves} of ${q.sa})`], ["xGA", ({ q }) => f2(q.xga)], ["GSAE<sup>4</sup>", ({ t, q }) => `<b style="color:${gc(t)}">${sg(q.gsax)}</b>`],
    ["Rank (own starts)", ({ q }) => (q.own ? `${ordN(q.own[0])} of ${q.own[1].toLocaleString()}` : "\u2013")], ["Rank (leaguewide)", ({ q }) => (q.lg ? `${ordN(q.lg[0])} of ${q.lg[1].toLocaleString()}` : "\u2013")],
    ["High-quality saves", ({ q }) => (q.hq[1] ? `${q.hq[0]} of ${q.hq[1]}` : "\u2013")], ["Slot saves", ({ q }) => (q.slot[1] ? `${q.slot[0]} of ${q.slot[1]}` : "\u2013")],
    ["GSAE (season)", ({ q }) => (q.season.rank ? `${sg(q.season.gsax)} <span class="rk">(${ordN(q.season.rank)})</span>` : `${sg(q.season.gsax)} <span class="rk">(${plural(q.season.starts, "start")})</span>`)],
    ["GSAE (last 10 starts)", ({ q }) => (q.season.l10 != null ? `${sg(q.season.l10)} <span class="rk">(${ordN(q.season.l10_rank)})</span> ${arrow(q.season.l10 / 10 > (q.season.gsax / Math.max(q.season.starts, 1)) + 0.03 ? "up" : q.season.l10 / 10 < (q.season.gsax / Math.max(q.season.starts, 1)) - 0.03 ? "down" : "flat")}` : "\u2013")]];
  const goalieHTML = `<div class="scroll"><table class="rc-t rc-g"><thead><tr><th class="l"></th>${gcols.map(({ t, q }) => `<th><span class="gn">${lg(t, "lg tx")}<b style="color:${gc(t)}">${esc(q.name)}</b></span></th>`).join("")}</tr></thead>
    <tbody>${gRows.map(([l, f]) => `<tr><td class="l">${l}</td>${gcols.map((c) => `<td>${f(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
    <p class="rc-fn"><sup>4</sup>Goals saved above expected: the xG of the shots he faced minus the goals he allowed. Ranks: every start this season with 15+ unblocked shots faced; season rank among ${GV.n_ranked} goalies with 10+ such starts, last-10 rank among ${GV.n_l10}.</p>`;
  const dangerHTML = gcols.map(({ t, q }) => `<div><h3><span class="gn">${lg(t, "lg tx")}${tnm(t, q.name)}</span></h3><div class="scroll"><table class="rc-t"><thead><tr><th class="l">Shot danger</th><th>Tonight</th><th>Season (rank)</th><th>Last 10 starts</th><th>NHL</th></tr></thead><tbody>
    ${q.danger.map((d) => { const s = d.season[1] ? d.season[0] / d.season[1] : null, l = d.last10[1] ? d.last10[0] / d.last10[1] : null; const tr = s == null || l == null ? null : Math.abs(l - s) < 0.004 ? "flat" : l > s ? "up" : "down";
      return `<tr><td class="l"><b>${d.name}</b><br><span class="sub">${d.hi == null ? "15%+ to score" : `${Math.round(100 * d.lo)} to ${Math.round(100 * d.hi)}% to score`}</span></td><td>${d.tonight[1] ? `${d.tonight[0]} of ${d.tonight[1]}` : "\u2013"}</td>
        <td title="${d.season[0]} saves on ${d.season[1]} shots"><b>${sv3(d.season[0], d.season[1])}</b> <span class="rk">${d.rank ? `(${ordN(d.rank)} of ${d.of})` : ""}</span></td><td>${l == null ? "\u2013" : sv3(d.last10[0], d.last10[1])} ${arrow(tr)}</td><td>${d.league == null ? "-" : d.league.toFixed(3).replace(/^0/, "")}</td></tr>`; }).join("")}</tbody></table></div>
    ${(G.goalies[t] || []).filter((g) => g.pid === q.pid).map((g) => `<p class="sub">This start (bold line) against every NHL start this season (curve) and his own starts (ticks), goals saved above expected</p><div class="svgbox gstrip2" data-t="${t}" data-pid="${q.pid}"></div>`).join("")}</div>`).join("");

  /* ---------- three stars ---------- */
  const POS = { C: "center", L: "left wing", R: "right wing", D: "defense" };
  const starSvg = (n, c) => { const r = 21, p = [...Array(10)].map((_, k) => { const q = k % 2 ? (r - 0.5) * 0.5 : r - 0.5; return `${(r + q * Math.sin(Math.PI * k / 5)).toFixed(2)},${(r + 1 - q * Math.cos(Math.PI * k / 5)).toFixed(2)}`; }).join(" ");
    return `<svg class="rc-star" width="42" height="42" viewBox="0 0 42 42" aria-hidden="true"><polygon points="${p}" fill="${c}"/><text x="21" y="28" text-anchor="middle" font-size="15" font-weight="700" fill="${PAPER}">${n}</text></svg>`; };
  const starMore = (s) => (s.more || "").split(" · goal")[0].replace(/^(Center|Left wing|Right wing|Defense) · /, "").replace(" TOI", " played").split(" · ").filter((x) => !/^0 /.test(x) || /allowed/.test(x)).join(" · ");
  const starsHTML = G.stars.slice(0, 3).map((s, i) => `<div class="rc-s3">${starSvg(i + 1, gc(s.team))}<div>${tnm(s.team, s.name)}, ${s.goalie ? "goalie" : POS[s.pos] || ""}<br>${esc(s.note)}<br><span>${esc(starMore(s))}</span></div><b>${f2(s.gs)}</b></div>`).join("");

  /* ---------- page ---------- */
  const F = G.facts, pickT = P ? (P.sim.home_win >= 0.5 ? h : a) : null, pickP = P ? Math.max(P.sim.home_win, 1 - P.sim.home_win) : null;
  const preW = G.pre_home >= 0.5 ? h : a, preP = Math.max(G.pre_home, 1 - G.pre_home);
  const types = [...new Set(S.map((s) => s.type).filter(Boolean))].sort();
  mount(`<p class="crumb"><a href="/nhl/games/">Games</a> · <a href="${href.day(G.date)}">${esc(longDate(G.date))}</a>${P ? ` · <a href="${href.preview(G.game_id)}">Preview</a>` : ""} · <a href="${href.team(a)}">${esc(nm(a))}</a> · <a href="${href.team(h)}">${esc(nm(h))}</a></p>
    <p class="kick">Final${ot && !so ? " in overtime" : so ? " in a shootout" : ""} · ${esc(longDate(G.date))} · ${esc(G.venue)}</p>
    <div class="rc-top"><div class="rc-score">${teamHead(win, ",")}${teamHead(lose, ot || so ? ` <small>(${so ? "SO" : "OT"})</small>` : "")}</div>${ls}</div>
    <div class="rc-story">${lg(win, "lg rc-wl")}<div><h1>${esc(St.head || G.auto_verdict || "")}</h1><p>${esc(St.body || "")}</p></div></div>
    ${toc([["s-swing", "How it swung"], ["s-dtw", "Deserve to win"], ["s-rink", "Where they scored"], ["s-ch", "The chances"], ["s-seq", "Every shot"], ["s-stars", "Three stars"], ["s-goal", "Goaltenders"], ["s-fo", "Faceoffs"], ["s-pen", "Penalties"], ["s-ctx", "Season context"], ["s-said", "What we said"]])}
    ${section("s-swing", "How it swung", "Win chance through the game. Drag across the chart, use the arrow keys, or pick a goal.",
      `<div class="readout" id="wpread" aria-live="polite"></div><div class="svgbox" id="wp"></div>
       <p class="rc-leg"><span class="sw" style="background:${mix(INK, 0.08)}"></span> 2nd period${ot ? " and overtime" : ""} <span class="sw" style="background:${mix(ca, 0.25)}"></span> ${esc(nm(a))} power play <span class="sw" style="background:${mix(ch, 0.25)}"></span> ${esc(nm(h))} power play</p>
       <h3 class="rc-mh">Win chance after every goal</h3>${swingTable}
       <details class="more" data-deep="swing"><summary>Every swing, one at a time</summary>
         <p class="sub">Each goal and penalty with the win chance just before and just after, plus the drift as the clock runs between them (stretches that moved it less than a point are left out). From ${pc(wv(V.swings.start))} at puck drop to ${pc(wv(V.swings.end))} with the clock at zero. Change is in points for the ${esc(nm(win))}, colored by the team it helped. Sort by any column.</p>
         <div id="swall"></div>${note(`Win chance: the house in-game model (score, time left, skaters on the ice, empty nets and the pregame chance). <a href="/nhl/models/live-win-probability/">How it works</a>.`)}</details>`)}
    ${section("s-dtw", "Deserve to win", "Every shot replayed at its xG, no empty net; ties go to overtime",
      `<div class="two"><div><div class="rc-dw"><b style="color:${gc(dTeam)}">${pc(dP)}</b><span><b style="color:${gc(dTeam)}">${esc(nm(dTeam))}</b>, based on xG<br>Shaded = likeliest winning score · box = real final</span></div>${gridHTML}</div>
       <div><div class="readout" id="gread" aria-live="polite"></div>
         <dl class="kv"><dt>${esc(nm(a))} score more</dt><dd>${pc(pA)}</dd><dt>${esc(nm(h))} score more</dt><dd>${pc(pH)}</dd><dt>Level after the shots</dt><dd>${pc(pT)}, split ${pc(1 - Dg.ot_home)} to ${pc(Dg.ot_home)} by the league's overtime and shootout record for away and home teams</dd>
         ${G.dtw_home_nofo != null ? `<dt>With faceoffs set to even</dt><dd>${esc(nm(G.dtw_home_nofo >= 0.5 ? h : a))} ${pc(Math.max(G.dtw_home_nofo, 1 - G.dtw_home_nofo))}</dd>` : ""}</dl>
         <h3>Deserve to win as the shots came in</h3><div class="svgbox" id="dtwrun"></div><p class="sub">Chance for the ${esc(nm(dTeam))}, counting only the shots taken so far.</p></div></div>
       <details class="more" data-deep="dtw"><summary>How the replay works, and how it moved shot by shot</summary>
         <div class="two"><div><h3>Final margin in the replay</h3><div class="svgbox" id="dtwmarg"></div><p class="sub">Share of replays ending with each goal difference.</p></div>
         <div><h3>Each team's goals in the replay</h3><div class="svgbox" id="dtwgoals"></div><p class="sub">Chance of each goal total from that team's shots alone. Real totals: ${esc(nm(a))} ${G.score[a]}, ${esc(nm(h))} ${G.score[h]}.</p></div></div>
         <div class="math"><p>Each unblocked shot <i>i</i> goes in with probability <i>p<sub>i</sub></i> = its xG. A team's goals are a sum of independent coin flips with different odds (a Poisson binomial), worked out exactly by convolving one shot at a time: <i>f</i><sub>k+1</sub>(n) = (1 &minus; <i>p</i>)·<i>f</i><sub>k</sub>(n) + <i>p</i>·<i>f</i><sub>k</sub>(n &minus; 1).</p>
         <p>Deserve to win (${esc(nm(a))}) = P(${esc(a)} &gt; ${esc(h)}) + (1 &minus; <i>o</i>)·P(${esc(a)} = ${esc(h)}) = ${f1(100 * pA)}% + ${f1(100 * (1 - Dg.ot_home))}% × ${f1(100 * pT)}% = ${f1(100 * dA)}%, where <i>o</i> = ${f1(100 * Dg.ot_home)}% is the home team's share of overtime and shootout wins. ${S.filter((s) => s.st !== "EN").length} unblocked shots count here; empty-net shots stay out because no goalie faced them.</p>
         <p><a href="/nhl/models/deserve-to-win/">Deserve to win, the full method</a> · <a href="/nhl/models/expected-goals/">How each shot's xG is set</a></p></div></details>`)}
    ${section("s-rink", "Where they scored", "Shading = xG · number = goal · ring = high-quality chance kept out. Filter, then hover or tap any mark.",
      `<div class="ctl">${seg("rt", [["both", "Both teams"], [a, nm(a)], [h, nm(h)]], "both", "Team")} ${seg("rp", [["all", "Game"], ...PERS.map((p) => [p, PLAB[p]])], "all", "Period")}
        ${seg("rs", [["all", "All"], ["5v5", "5-on-5"], ["PP", "Power play"], ["PK", "Short-handed"], ["oth", "Other"]], "all", "Strength")}
        <label class="pick">Shot type <select id="rtype"><option value="">Any</option>${types.map((t) => `<option value="${esc(t)}">${esc(cap(t))}</option>`).join("")}</select></label>
        ${seg("rv", [["key", "Goals and big chances"], ["all", "Every shot"], ["goal", "Goals only"]], "key", "Show")}</div>
       <div class="svgbox rc-rink" id="rink"></div><p class="sub" id="rinkread"></p>
       <details class="more" data-deep="rink"><summary>xG by zone, and where each team shoots from all season</summary>
         <div id="zonetab"></div><p class="sub">Darker = more of that team's xG tonight. Inner slot: the dashed box, 20 feet out from the net.</p>
         <div class="two"><div><h3>${tnm(a)} season, 5-on-5</h3><div class="svgbox" id="hz-a"></div></div><div><h3>${tnm(h)} season, 5-on-5</h3><div class="svgbox" id="hz-h"></div></div></div>
         <p class="sub">Season 5-on-5 xG per game from each area, against the league average. Colored = more than an average team, gray = less.</p></details>`)}
    ${section("s-ch", "The chances", "90th = better than 90% of games. Pick a row to see that number across each team's season.", `<div class="rc-split"><div class="rc-chw">${chancesHTML}</div>
       <div class="rc-chside" aria-live="polite"><h3 id="chtitle"></h3><div id="chstat"></div><div class="svgbox" id="chline"></div><p class="sub">Thin line: every game. Bold: rolling 10-game average. Dashed: an average NHL team game this season. Dot: tonight.</p></div></div>
       <details class="more" data-deep="ch"><summary>Every row across the season at once: number, league rank, last 10</summary><div id="challrows"></div>
         ${note(`League rank: each team's season average among all ${CH.n_teams} teams (1st = highest). Last 10: the average of its last 10 games, with the arrow against its season average. <a href="/nhl/models/zone-time/">Zone time</a> · <a href="/nhl/models/faceoff-value/">Faceoff value</a> · <a href="/nhl/models/expected-goals/">xG</a>.`)}</details>`)}
    ${section("s-seq", "Every shot, in order", "G goal · ▲ high-quality chance · dot = any other try · shaded = power play · right: xG",
      `<div class="svgbox" id="seq"></div>
       <h3 class="rc-mh">Expected goals as they piled up</h3><div class="ctl">${seg("xg", [["all", "All situations"], ["5v5", "5-on-5 only"]], "all", "Situation")}</div><div class="svgbox" id="xgc"></div>
       <details class="more" data-deep="seq"><summary>Every shot as a table: sort and filter</summary>
         <div class="ctl">${seg("ft", [["both", "Both"], [a, a], [h, h]], "both", "Team")} ${seg("fp", [["all", "Game"], ...PERS.map((p) => [p, PLAB[p]])], "all", "Period")} ${seg("fr", [["all", "All"], ["g", "Goals"], ["hq", "High-quality"], ["sog", "On goal"]], "all", "Result")}</div>
         <div id="shtab"></div></details>`)}
    <div class="rc-pair">${section("s-stars", "Three stars", "By Game Score", `<div class="rc-stars">${starsHTML}</div>
       <details class="more" data-deep="stars"><summary>Every player's Game Score</summary><div id="gstab"></div>${note(`Game Score: goals, assists, shots, blocks, penalties, faceoffs and on-ice goals, with published weights. <a href="/nhl/models/game-score/">The weights</a>.`)}</details>`)}
    ${section("s-goal", "Goaltenders", `Season rank: ${GV.n_ranked} goalies, 10+ starts`, `${goalieHTML}
       <details class="more" data-deep="goal"><summary>Save percentage by shot danger, against the league</summary><div>${dangerHTML}</div>
       ${note(`Danger by the shot's xG. NHL average: every unblocked, non-empty-net shot this season. League rank among goalies with 10+ starts and 20+ such shots, higher save percentage first. <a href="/nhl/models/goalie-gsax/">Goals saved above expected</a>.`)}</details>`)}</div>
    ${section("s-fo", "Faceoffs", "Pick a dot for that spot's draws and the chances that came off them.",
      `<div class="figs rc-figs" style="margin-top:0"><div><b style="color:${gc(G.fo_wins[a] >= G.fo_wins[h] ? a : h)}">${G.fo_wins[a]}-${G.fo_wins[h]}</b><span>Draws won, ${esc(nm(a))} to ${esc(nm(h))}</span></div>
       <div><b>${f2(T[a].foxg.v)}-${f2(T[h].foxg.v)}</b><span>xG off won draws (within 10 seconds), ${esc(nm(a))} to ${esc(nm(h))}</span></div>
       <div><b style="color:${gc(T[a].imp.v >= 0 ? a : h)}">${sgp(Math.abs(T[a].imp.v)).replace("+", "")}</b><span>Deserve to win the faceoffs added for ${esc(nm(T[a].imp.v >= 0 ? a : h))}</span></div></div>
       <div class="readout" id="foread" aria-live="polite">Pick a faceoff dot.</div><div class="svgbox rc-cap" id="forink"></div>${note(`<a href="/nhl/models/faceoff-value/">Faceoff value, the method</a>.`)}`)}
    ${section("s-pen", "Penalties", plural(G.pens.length, "penalty", "penalties"), G.pens.length ? `<div class="scroll"><table><thead><tr><th class="l">Time</th><th class="l">Player</th><th class="l">Call</th><th class="l">Drawn by</th></tr></thead><tbody>${G.pens.map((p) => `<tr><td class="l">${esc(clk(p.m))}</td><td class="l">${tnm(p.team, p.who || nm(p.team))}</td><td class="l">${esc(p.desc)}${p.dur ? ` (${p.dur} min)` : ""}</td><td class="l">${esc(p.drawn || "")}</td></tr>`).join("")}</tbody></table></div>` : "<p class=\"sub\">None.</p>")}
    ${section("s-ctx", "This game in each team's season", "Where tonight's 5-on-5 xG share and Deserve to win sit among every game each team has played this season.", `<div class="two" id="ctx"></div>`)}
    ${section("s-said", "What we said before the game", P ? `<a href="${href.preview(G.game_id)}">Open the preview</a>` : "",
      `${pickT ? `<p class="said">Our pick was <b style="color:${gc(pickT)}">${esc(nm(pickT))} ${pc(pickP)}</b>. ${pickT === win ? `The ${esc(nm(win))} won, so the pick landed.` : `The ${esc(nm(win))} won. A ${pc(pickP)} pick should miss about ${Math.round(100 * (1 - pickP))} times in 100.`}</p>` : `<p class="said">The pregame model had <b style="color:${gc(preW)}">${esc(nm(preW))} ${pc(preP)}</b>.</p>`}
       ${G.posted && G.posted.text ? `<details class="more"><summary>What we posted</summary><div class="posted">${esc(G.posted.text)}</div></details>` : ""}`)}
    ${note(`<b>xG</b>: the goals an average team scores on those shots (FP-xG, fit only on games before this two-week window${G.matched_post ? "; the score line, Deserve to win, win chance after each goal, goalie GSAE and the story line are the numbers we posted, while the shot-level panels use this fit and can differ by a hundredth or two" : ", so a number can differ by a hundredth or two from the posted graphic"}). <b>Deserve to win</b>: every shot replayed at its xG, no empty net; ties go to overtime. <b>Inner slot</b>: the dashed box, 20 feet out from the net. Data: NHL play-by-play. Methods: <a href="/nhl/models/">NHL models</a>.`)}`);

  /* ---------- draw: win chance ---------- */
  const read = (s, t) => { const gs = goals.filter((g) => g.m <= t + 0.01); const last = gs[gs.length - 1]; const p = s[1]; const g = goals.find((q) => Math.abs(q.m - t) < 0.35);
    $("#wpread").innerHTML = `<b>${esc(clk(Math.min(t, G.end_m)))}</b> · ${esc(nm(a))} ${last ? last.as_ : 0}, ${esc(nm(h))} ${last ? last.hs : 0}<br><span style="color:${p >= 0.5 ? ch : ca}">${esc(nm(p >= 0.5 ? h : a))} ${pc(Math.max(p, 1 - p))} to win</span>${g ? ` · Goal: ${tnm(g.team, g.scorer)}` : ""}`; };
  const perShade = [[20, 40, INK], ...(ot ? [[60, G.end_m, INK]] : [])];
  const W = wpChart($("#wp"), { series: G.wp, end: G.end_m, ticks: [[0, "1st", 20], [20, "2nd", 40], [40, "3rd", 60], [60, "OT", G.end_m]], home: nm(h), away: nm(a), ch, ca,
    shades: [...perShade.map(([s, e, c]) => [s, e, mix(c, 0.45)]), ...G.pps.map(([s, t, e]) => [s, e, gc(t)])],
    marks: goals.map((g, i) => ({ t: g.m, p: g.wp, n: i + 1, color: gc(g.team), label: `<b>${esc(clk(g.m))}</b> ${esc(g.scorer)}` })), read });
  read(G.wp[G.wp.length - 1], G.end_m);
  $$("[data-mom]").forEach((r) => { const go = () => { W.go(+r.dataset.mom + 0.02); $("#wp").scrollIntoView({ block: "nearest", behavior: "smooth" }); }; r.addEventListener("click", go); r.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); }); });
  table($("#swall"), [
    { k: "m", label: "Time", cls: "l", fmt: (e) => esc(clk(e.m)), sort: (e) => -e.m },
    { k: "what", label: "What happened", cls: "l wrap", fmt: evLabel, nosort: true },
    { k: "before", label: `${nm(win)} before`, fmt: (e) => pc(wv(e.before)), sort: (e) => wv(e.before) },
    { k: "after", label: "After", fmt: (e) => pc(wv(e.after)), sort: (e) => wv(e.after) },
    { k: "chg", label: "Change", fmt: (e) => { const d = Math.round(100 * (wv(e.after) - wv(e.before))); return `<b style="color:${d > 0 ? gc(win) : d < 0 ? gc(lose) : MUT}">${d > 0 ? "+" : d < 0 ? MINUS : ""}${Math.abs(d)}</b>`; }, sort: (e) => Math.abs(e.after - e.before) },
  ], swAll, { caption: "Every win-chance swing", sticky: false });

  /* ---------- deserve to win ---------- */
  const gread = (r, c) => { const v = J[r][c]; const w_ = r > c ? a : c > r ? h : null;
    $("#gread").innerHTML = `<b>${esc(nm(a))} ${r}${r === R - 1 ? "+" : ""}, ${esc(nm(h))} ${c}${c === C - 1 ? "+" : ""}</b>${fr === r && fc === c ? " · the real final" : ""}${best[1] === r && best[2] === c ? ` · the likeliest ${esc(nm(dTeam))} win` : ""}<br>${(v * 100).toFixed(1)}% of replays${w_ ? `, a ${esc(nm(w_))} win by ${Math.abs(r - c)}` : ", level after the shots (overtime decides it)"}.`; };
  $$(".gc2").forEach((b) => b.addEventListener("click", () => { $$(".gc2.sel").forEach((x) => x.classList.remove("sel")); b.classList.add("sel"); const [r, c] = b.dataset.rc.split("-").map(Number); gread(r, c); }));
  gread(fr, fc);
  const lazy = (key, fn) => { const d = $(`details[data-deep="${key}"]`); if (!d) return; let done = false; d.addEventListener("toggle", () => { if (d.open && !done) { done = true; fn(); } }); };
  lines($("#dtwrun"), { series: [{ name: nm(dTeam), color: gc(dTeam), pts: [...Dg.run.map(([m, p]) => [m, 100 * (dTeam === h ? p : 1 - p)]), [G.end_m, 100 * (dTeam === h ? G.dtw_home : 1 - G.dtw_home)]], step: true, label: `${nm(dTeam)} ${pc(dP)}` }],
    xmax: G.end_m, ymin: 0, ymax: 100, ref: 50, h: 200, yticks: [0, 25, 50, 75, 100], yfmt: (v) => Math.round(v) + "%", label: "Deserve to win as the shots came in", xticks: [[20, "2nd"], [40, "3rd"], ...(ot ? [[60, "OT"]] : [])] });
  lazy("dtw", () => {
    const gl_ = (p, t) => p.slice(0, 9).map((v, i) => [i, 100 * v, `<b>${esc(nm(t))} ${i}</b>: ${(100 * v).toFixed(1)}%`]);
    lines($("#dtwgoals"), { series: [{ name: nm(a), color: ca, pts: gl_(Dg.away, a), dots: true, r: 4 }, { name: nm(h), color: ch, pts: gl_(Dg.home, h), dots: true, r: 4 }],
      xmin: 0, xmax: 8, ymin: 0, yfmt: (v) => Math.round(v) + "%", label: "Each team's goals in the replay", xticks: [0, 1, 2, 3, 4, 5, 6, 7, 8].map((k) => [k, `${k} goals`]).filter(([k]) => k % 2 === 0) });
    const ks = Object.keys(marg).map(Number).filter((k) => Math.abs(k) <= 6).sort((x, y) => x - y);
    lines($("#dtwmarg"), { series: [{ name: "", color: INK, pts: ks.map((k) => [k, 100 * marg[k], `<b>${k > 0 ? esc(nm(a)) + " by " + k : k < 0 ? esc(nm(h)) + " by " + -k : "Level"}</b>: ${(100 * marg[k]).toFixed(1)}%`, k > 0 ? ca : k < 0 ? ch : INK]), dots: true, r: 4.5 }],
      xmin: Math.min(...ks), xmax: Math.max(...ks), ymin: 0, yfmt: (v) => Math.round(v) + "%", endLabels: false, label: "Final margin in the replay",
      xticks: ks.map((k) => [k, k > 0 ? `${a} +${k}` : k < 0 ? `${h} +${-k}` : "Level"]).filter(([k]) => k % 2 === 0) });
  });

  /* ---------- rink ---------- */
  const rs = { t: "both", p: "all", s: "all", type: "", v: "key" };
  const gno = new Map(goalShot.map((q, i) => [q, i + 1]));
  const shotTip = (s) => `<b>${esc(clk(s.m))}</b> ${esc(s.who || s.team)}<br>${esc(cap(s.type) || "Shot")}, ${Math.round(s.d)} ft · ${esc(STR[s.st] || s.st)}${s.reb ? " · rebound" : ""}${s.rush ? " · rush" : ""}<br>${Math.round(100 * s.xg)}% to score${s.g ? " · <b>Goal</b>" : s.sog ? " · saved" : " · missed"}`;
  const drawRink = () => {
    const keep = S.filter((s) => (rs.t === "both" || s.team === rs.t) && (rs.p === "all" || perOf(s.m) === +rs.p) && (rs.s === "all" || (rs.s === "oth" ? !["5v5", "PP", "PK"].includes(s.st) : s.st === rs.s)) && (!rs.type || s.type === rs.type));
    const box = $("#rink"); box._w = 0;
    responsive(box, (w) => {
      const k = w / 200, svg = svgIn(box, w, 85 * k, "Shot map, both ends"); const uid = "r" + Math.round(w);
      const gm = rinkSheet(svg, w, k, uid);
      const pt = (s) => { const px = gm.gl + s.x * k, py = Math.max(5 * k, Math.min(80 * k, gm.cy + s.y * k)); return s.team === a ? [px, py] : [w - px, 85 * k - py]; };
      const hg = el("g", { "clip-path": `url(#ice${uid})` }, svg), blur = el("g", { filter: `url(#hb${uid})` }, hg);
      keep.filter((s) => s.st !== "EN").forEach((s) => { const [x, y] = pt(s); el("circle", { cx: x, cy: y, r: (2.6 + 8.6 * Math.sqrt(Math.min(1, s.xg))) * k, fill: gc(s.team), "fill-opacity": Math.min(0.95, 0.05 + 2.6 * s.xg) }, blur); });
      rinkLines(svg, w, k, gm);
      const marks = keep.filter((s) => s.g || (s.xg >= HQ && s.st !== "EN")).map((s) => [s.team, ...pt(s)]);
      [a, h].forEach((t) => { const lx = t === a ? gm.gl + 10 * k : w - gm.gl - 10 * k;
        const room = (y_) => Math.min(99, ...marks.filter((q) => q[0] === t).map((q) => Math.hypot((q[1] - lx) * 0.5, q[2] - y_)));
        const ly = [gm.cy + 11 * k + Math.max(11, 3.6 * k), gm.cy - 11 * k - 4].sort((p, q) => room(q - 4) - room(p - 4))[0];
        txt(svg, lx, ly, "Inner slot", { "text-anchor": "middle", "font-size": Math.max(9, Math.min(13, 3.2 * k)), "font-weight": 700, fill: INK, "paint-order": "stroke", stroke: "#FBF8F2", "stroke-width": 3 }); });
      if (rs.v === "all") keep.filter((s) => !s.g && s.xg < HQ).forEach((s) => { const [x, y] = pt(s); hoverable(el("circle", { cx: x, cy: y, r: Math.max(2.5, 1.1 * k), fill: gc(s.team), "fill-opacity": 0.6, stroke: "#FBF8F2", "stroke-width": 0.8 }, svg), shotTip(s)); });
      if (rs.v !== "goal") keep.filter((s) => !s.g && s.st !== "EN" && s.xg >= HQ).forEach((s) => { const [x, y] = pt(s); hoverable(el("circle", { cx: x, cy: y, r: (1.15 + 3.7 * s.xg) * k, fill: "transparent", stroke: gc(s.team), "stroke-width": Math.max(2, 0.75 * k) }, svg), shotTip(s)); });
      const pk = keep.filter((s) => s.g).map((s) => { const [x, y] = pt(s); return { s, x, y, X: x, Y: y }; }); const RR = Math.max(8, 3.7 * k);
      for (let it = 0; it < 120; it++) for (let i = 0; i < pk.length; i++) for (let j = i + 1; j < pk.length; j++) { const p = pk[i], q = pk[j]; let dx = q.X - p.X, dy = q.Y - p.Y, d = Math.hypot(dx, dy) || 0.01; if (d < 2 * RR + 3) { if (d < 0.5) { dx = 0; dy = 1; d = 1; } const mv = (2 * RR + 3 - d) / 2; p.X -= dx / d * mv; p.Y -= dy / d * mv; q.X += dx / d * mv; q.Y += dy / d * mv; } }
      pk.forEach(({ s, x, y, X, Y }) => { const c = gc(s.team), nx = s.team === a ? gm.gl : w - gm.gl;
        el("line", { x1: x, y1: y, x2: nx, y2: gm.cy + Math.max(-2.4 * k, Math.min(2.4 * k, (y - gm.cy) * 0.12)), stroke: c, "stroke-width": 2.2, "stroke-dasharray": "1 5", "stroke-linecap": "round" }, svg);
        if (Math.hypot(X - x, Y - y) > 3) el("line", { x1: x, y1: y, x2: X, y2: Y, stroke: c, "stroke-width": 1.8 }, svg); });
      pk.forEach(({ s, X, Y }) => { const g_ = el("g", {}, svg); el("circle", { cx: X, cy: Y, r: RR, fill: gc(s.team), stroke: "#FBF8F2", "stroke-width": 2.2 }, g_); txt(g_, X, Y + RR * 0.42, gno.get(s) ?? "G", { "text-anchor": "middle", "font-size": RR * 1.2, "font-weight": 700, fill: "#FBF8F2" }); hoverable(g_, shotTip(s)); });
      [[a, gm.bl - 3 * k, "end"], [h, w - gm.bl + 3 * k, "start"]].forEach(([t, x, an]) => { const fz = Math.max(11, Math.min(18, 4.2 * k)), wd = 0.55 * fz * (nm(t).length + 6), x0 = an === "end" ? x - wd : x;
        const hit = (y_) => pk.some((q) => q.X > x0 - RR && q.X < x0 + wd + RR && Math.abs(q.Y - (y_ - fz / 3)) < fz / 2 + RR);
        const yb = 85 * k - 4 * k, yt = 4 * k + fz; txt(svg, x, hit(yb) && !hit(yt) ? yt : yb, `${nm(t)} shots`, { "text-anchor": an, "font-size": fz, "font-weight": 700, fill: gc(t), "paint-order": "stroke", stroke: "#FBF8F2", "stroke-width": 4 }); });
    });
    $("#rinkread").innerHTML = [a, h].filter((t) => rs.t === "both" || rs.t === t).map((t) => { const q = keep.filter((s) => s.team === t); return `${tnm(t)}: ${plural(q.length, "unblocked shot")}, ${q.filter((s) => s.g).length} goals, ${f2(q.filter((s) => s.st !== "EN").reduce((x, s) => x + s.xg, 0))} xG, ${q.filter((s) => s.xg >= HQ && s.st !== "EN").length} high-quality`; }).join(" · ");
  };
  drawRink();
  ["rt", "rp", "rs", "rv"].forEach((n) => bindSeg(n, (v) => { rs[{ rt: "t", rp: "p", rs: "s", rv: "v" }[n]] = v; $$(`[data-${n}]`).forEach((b) => b.setAttribute("aria-pressed", b.dataset[n] === v)); drawRink(); }));
  $("#rtype").addEventListener("change", (e) => { rs.type = e.target.value; drawRink(); });
  lazy("rink", () => {
    const zs = ["Inner slot", "High slot", "Left circle", "Right circle", "Point"];
    const zr = (t) => zs.map((z) => { const q = nonEN(t).filter((s) => s.z === z); return { z, n: q.length, g: q.filter((s) => s.g).length, x: q.reduce((v, s) => v + s.xg, 0) }; });
    const za = zr(a), zh = zr(h), mxa = Math.max(...za.map((z) => z.x), 0.01), mxh = Math.max(...zh.map((z) => z.x), 0.01);
    const cell = (z, c, m) => { const k_ = tint(c, 0.08 + 0.8 * z.x / m); return `<td style="background:${k_.bg};color:${k_.fg}"><b>${f2(z.x)}</b></td>`; };
    $("#zonetab").innerHTML = `<div class="scroll"><table class="rc-t"><thead><tr><th class="l"></th><th colspan="4" style="text-align:center;color:${ca}">${esc(nm(a))}</th><th colspan="4" style="text-align:center;color:${ch}">${esc(nm(h))}</th></tr><tr><th class="l">Zone</th><th>Shots</th><th>Goals</th><th>xG</th><th>Per shot</th><th>Shots</th><th>Goals</th><th>xG</th><th>Per shot</th></tr></thead>
      <tbody>${zs.map((z, i) => `<tr><td class="l"><b>${z}</b></td><td>${za[i].n}</td><td>${za[i].g}</td>${cell(za[i], ca, mxa)}<td>${za[i].n ? f2(za[i].x / za[i].n) : "-"}</td><td>${zh[i].n}</td><td>${zh[i].g}</td>${cell(zh[i], ch, mxh)}<td>${zh[i].n ? f2(zh[i].x / zh[i].n) : "-"}</td></tr>`).join("")}</tbody></table></div>`;
    Promise.all([teamFile(a), teamFile(h)]).then(([TA, TH]) => { heat($("#hz-a"), TA.heat, "xf", ca, `${nm(a)} season shot heat`); heat($("#hz-h"), TH.heat, "xf", ch, `${nm(h)} season shot heat`); }).catch(() => {});
  });

  /* ---------- the chances: season trend for a row ---------- */
  const chDraw = (k) => {
    const fm = ROW[k].fmt, fa_ = ROW[k].avgFmt || fm;
    $("#chtitle").textContent = `${ROW[k].label}, game by game`;
    $$(".rc-cr[data-row]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.row === k)));
    $("#chstat").innerHTML = `<div class="scroll"><table class="rc-t"><thead><tr><th class="l"></th><th>Tonight</th><th>Season</th><th>League rank</th><th>Last 10</th></tr></thead><tbody>${[a, h].map((t) => { const m = T[t][k];
      return `<tr><td class="l">${tnm(t)}</td><td><b>${esc(fm(m.v))}</b></td><td><b>${esc(fa_(m.mean))}</b></td><td>${ordN(m.rank)} of ${CH.n_teams}</td><td>${m.l10 == null ? "-" : esc(fa_(m.l10))} ${arrow(m.trend)}</td></tr>`; }).join("")}
      <tr><td class="l">Average NHL team game</td><td></td><td><b>${esc(fa_(CH.avg[k]))}</b></td><td></td><td></td></tr></tbody></table></div>`;
    const ser = [a, h].flatMap((t) => { const s_ = T[t][k].series; const roll = s_.map((_, i) => (i >= 2 ? s_.slice(Math.max(0, i - 9), i + 1).reduce((x, y) => x + y, 0) / Math.min(10, i + 1) : null));
      return [{ name: "", color: gc(t), width: 1, opacity: 0.25, pts: s_.map((v, i) => [i + 1, v]) },
        { name: nm(t), color: gc(t), width: 2.8, pts: roll.map((v, i) => [i + 1, v]), label: `${nm(t)} ${fa_(roll[roll.length - 1])}` },
        { name: "", color: gc(t), pts: [[s_.length, s_[s_.length - 1], `<b>${esc(nm(t))} tonight</b>: ${esc(fm(s_[s_.length - 1]))}`]], dots: true, r: 5, width: 0.01 }]; });
    $("#chline")._w = 0;
    lines($("#chline"), { series: ser, ref: CH.avg[k], yfmt: (v) => fa_(v), label: `${ROW[k].label}, every game this season`, h: 230, xticks: [[1, "Game 1"], [10, "10"], [20, "20"], [30, "30"], [40, "40"], [50, "50"], [60, "60"], [70, "70"]] });
  };
  chDraw("xg5");
  $$(".rc-cr[data-row]").forEach((b) => b.addEventListener("click", () => { chDraw(b.dataset.row); if (innerWidth < 1000) $(".rc-chside").scrollIntoView({ block: "nearest", behavior: "smooth" }); }));
  lazy("ch", () => {
    const sp = (t, k) => spark(T[t][k].series.slice(-10), gc(t), { ref: CH.avg[k] });
    $("#challrows").innerHTML = `<div class="scroll"><table class="rc-t"><thead><tr><th class="l"></th><th colspan="4" style="text-align:center;color:${ca}">${esc(nm(a))}</th><th colspan="4" style="text-align:center;color:${ch}">${esc(nm(h))}</th><th></th></tr>
      <tr><th class="l">Row</th><th>Season</th><th>Rank</th><th>Last 10</th><th>Game by game</th><th>Season</th><th>Rank</th><th>Last 10</th><th>Game by game</th><th>NHL average</th></tr></thead><tbody>
      ${Object.keys(ROW).map((k) => { const fa_ = ROW[k].avgFmt || ROW[k].fmt; const c = (t) => { const m = T[t][k]; return `<td><b>${esc(fa_(m.mean))}</b></td><td>${ordN(m.rank)}</td><td>${m.l10 == null ? "-" : esc(fa_(m.l10))} ${arrow(m.trend)}</td><td>${sp(t, k)}</td>`; };
        return `<tr class="row" tabindex="0" data-pick="${k}"><td class="l">${esc(ROW[k].label)}</td>${c(a)}${c(h)}<td>${esc(fa_(CH.avg[k]))}</td></tr>`; }).join("")}</tbody></table></div>`;
    $$("[data-pick]").forEach((r) => { const go = () => { chDraw(r.dataset.pick); $("#s-ch").scrollIntoView({ block: "start", behavior: "smooth" }); }; r.addEventListener("click", go); r.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); }); });
  });

  /* ---------- every shot in order ---------- */
  responsive($("#seq"), (w) => {
    const lb = 42, rw = w < 560 ? 70 : 92, x1 = w - rw, lane = 22, pitch = 2 * lane + 18, H = PERS.length * pitch + 6;
    const svg = svgIn($("#seq"), w, H, "Every unblocked shot in order, by period");
    PERS.forEach((p, i) => {
      const t0 = (p - 1) * 20, len = 20, tEnd = p === 4 ? G.end_m : t0 + 20, y0 = 4 + i * pitch, X = (m) => lb + (x1 - lb) * Math.max(0, Math.min(1, (m - t0) / len));
      el("line", { x1: 0, x2: w, y1: y0 + pitch - 4, y2: y0 + pitch - 4, stroke: INK, "stroke-width": 1.2 }, svg);
      txt(svg, 0, y0 + lane + 5, PLAB[p], { "font-size": 14, "font-weight": 700, fill: INK });
      G.pps.forEach(([s, t, e]) => { const s0 = Math.max(s, t0), e0 = Math.min(e, t0 + len); if (e0 > s0) el("rect", { x: X(s0), width: Math.max(2, X(e0) - X(s0)), y: y0, height: 2 * lane, fill: mix(gc(t), 0.22) }, svg); });
      [a, h].forEach((t, j) => {
        const yy = y0 + lane * j + lane / 2;
        el("line", { x1: lb, x2: X(Math.max(tEnd, t0 + 5)), y1: y0 + lane, y2: y0 + lane, stroke: HAIR }, svg);
        S.filter((s) => s.team === t && perOf(s.m) === p).forEach((s) => {
          let n;
          if (s.g) n = txt(svg, X(s.m), yy + 6, "G", { "text-anchor": "middle", "font-size": 16, "font-weight": 700, fill: gc(t) });
          else if (s.xg >= HQ && s.st !== "EN") n = el("path", { d: `M${X(s.m)},${yy - 6} L${X(s.m) + 6},${yy + 5} L${X(s.m) - 6},${yy + 5} Z`, fill: gc(t) }, svg);
          else n = el("circle", { cx: X(s.m), cy: yy, r: 3, fill: gc(t), "fill-opacity": 0.75 }, svg);
          hoverable(n, shotTip(s));
        });
        const xp = S.filter((s) => s.team === t && perOf(s.m) === p && s.st !== "EN").reduce((q, s) => q + s.xg, 0);
        txt(svg, w, yy + 5, `${t} ${f2(xp)}`, { "text-anchor": "end", "font-size": 14, "font-weight": 700, fill: gc(t) });
      });
    });
  });
  const xs = { v: "all" };
  const drawXG = () => {
    const only = xs.v === "5v5";
    const series = [a, h].map((t) => { let c = 0; const pts = [[0, 0]]; shotsOf(t).filter((s) => (!only || s.st === "5v5") && s.st !== "EN").forEach((s) => { c += s.xg; pts.push([s.m, c]); }); pts.push([G.end_m, c]); return { name: nm(t), color: gc(t), pts, step: true }; });
    [a, h].forEach((t) => { let c = 0; const gp = []; shotsOf(t).filter((s) => (!only || s.st === "5v5") && s.st !== "EN").forEach((s) => { c += s.xg; if (s.g) gp.push([s.m, c, `<b>${esc(clk(s.m))}</b> ${esc(s.who)} scores, ${Math.round(100 * s.xg)}% chance`]); }); if (gp.length) series.push({ name: "", color: gc(t), pts: gp, dots: true, r: 5, width: 0.01 }); });
    $("#xgc")._w = 0;
    lines($("#xgc"), { series, xmax: G.end_m, yfmt: f1, label: "Running expected goals, no empty net", xticks: [[20, "2nd"], [40, "3rd"], ...(ot ? [[60, "OT"]] : [])], ymin: 0 });
  };
  drawXG(); bindSeg("xg", (v) => { xs.v = v; $$("[data-xg]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.xg === v)); drawXG(); });
  const run = {}; const cum = new Map(); S.forEach((s) => { if (s.st !== "EN") run[s.team] = (run[s.team] || 0) + s.xg; cum.set(s, run[s.team] || 0); });
  const fs = { t: "both", p: "all", r: "all" };
  const drawShots = () => {
    const rows = S.filter((s) => (fs.t === "both" || s.team === fs.t) && (fs.p === "all" || perOf(s.m) === +fs.p) && (fs.r === "all" || (fs.r === "g" ? s.g : fs.r === "hq" ? s.xg >= HQ && s.st !== "EN" : s.sog)));
    table($("#shtab"), [
      { k: "m", label: "Time", cls: "l", fmt: (s) => esc(clk(s.m)), sort: (s) => -s.m },
      { k: "who", label: "Shooter", cls: "l", fmt: (s) => tnm(s.team, s.who || s.team), sort: (s) => s.who },
      { k: "type", label: "Shot", cls: "l", fmt: (s) => esc(cap(s.type)) + (s.reb ? " <span class=\"sub\">rebound</span>" : "") + (s.rush ? " <span class=\"sub\">rush</span>" : "") },
      { k: "d", label: "Feet", fmt: (s) => Math.round(s.d) }, { k: "z", label: "Zone", cls: "l", fmt: (s) => esc(s.z || "") },
      { k: "st", label: "Strength", cls: "l", fmt: (s) => esc(STR[s.st] || s.st) },
      { k: "xg", label: "xG", fmt: (s) => `<b>${f2(s.xg)}</b>` },
      { k: "g", label: "Result", cls: "l", fmt: (s) => (s.g ? `<b style="color:${gc(s.team)}">Goal</b>` : s.sog ? "Saved" : "Missed"), sort: (s) => 2 * s.g + s.sog },
      { k: "cum", label: "Team xG so far", fmt: (s) => f2(cum.get(s)), sort: (s) => cum.get(s) },
    ], rows, { caption: "Every unblocked shot", sticky: false });
    $("#shtab .scroll").classList.add("tall");
  };
  lazy("seq", drawShots);
  [["ft", "t"], ["fp", "p"], ["fr", "r"]].forEach(([n, k]) => bindSeg(n, (v) => { fs[k] = v; $$(`[data-${n}]`).forEach((b) => b.setAttribute("aria-pressed", b.dataset[n] === v)); drawShots(); }));

  /* ---------- stars, goalies ---------- */
  lazy("stars", () => table($("#gstab"), [
    { k: "name", label: "Player", cls: "l", fmt: (s) => `${tnm(s.team, s.name)} <span class="sub">${esc(s.goalie ? "G" : s.pos || "")}</span>`, sort: (s) => s.name },
    { k: "gs", label: "Game Score", fmt: (s) => `<b>${f2(s.gs)}</b>` }, { k: "g", label: "G", fmt: (s) => (s.goalie ? "" : s.g) }, { k: "a", label: "A", fmt: (s) => (s.goalie ? "" : s.a) },
    { k: "sog", label: "SOG", fmt: (s) => (s.goalie ? "" : s.sog) }, { k: "ixg", label: "ixG", fmt: (s) => (s.goalie ? `${s.saves}/${s.sa} sv` : f2(s.ixg)) },
    { k: "toi", label: "TOI", fmt: (s) => esc(s.toi || ""), sort: (s) => (s.toi ? s.toi.split(":").reduce((m, v) => m * 60 + +v, 0) : 0) }, { k: "pm", label: "+/−", fmt: (s) => (s.goalie ? "" : (s.pm > 0 ? "+" : "") + s.pm) },
  ], G.stars, { sort: "gs", caption: "Every player's Game Score" }));
  lazy("goal", () => $$(".gstrip2").forEach((box) => { const g = (G.goalies[box.dataset.t] || []).find((q) => String(q.pid) === box.dataset.pid); if (g) strip(box, { all: G.league_gsax, mine: g.mine || [], value: g.gsax, color: gc(box.dataset.t), lo: -4, hi: 4, fmt: (v) => sg(v), loLab: `${MINUS}4 below`, hiLab: "+4 above", label: `${g.name} against every NHL start` }); }));

  /* ---------- faceoffs (dots), season context ---------- */
  responsive($("#forink"), (w) => {
    const s = w / 204, H = 88 * s; const svg = svgIn($("#forink"), w, H, "Faceoff spots");
    const X_ = (x) => w / 2 + x * s, Y_ = (y) => H / 2 - y * s;
    el("rect", { x: X_(-100), y: Y_(42.5), width: 200 * s, height: 85 * s, rx: 28 * s, fill: "#FBF8F2", stroke: INK, "stroke-width": 1.5 }, svg);
    [[-89, ACC, 1], [89, ACC, 1], [-25, "#2170B4", 3], [25, "#2170B4", 3], [0, ACC, 2]].forEach(([x, c, sw]) => el("line", { x1: X_(x), x2: X_(x), y1: Y_(42.5) + (Math.abs(x) > 80 ? 6 * s : 0), y2: Y_(-42.5) - (Math.abs(x) > 80 ? 6 * s : 0), stroke: c, "stroke-width": sw }, svg));
    const mxf = Math.max(...G.fo.map((d) => d.away + d.home), 1);
    G.fo.forEach((d) => { const lead = d.away > d.home ? a : d.home > d.away ? h : null; const r = Math.max(10, Math.sqrt((d.away + d.home) / mxf) * 8 * s);
      const c = el("circle", { cx: X_(d.x), cy: Y_(d.y), r, fill: lead ? gc(lead) : "#8C8275", stroke: PAPER, "stroke-width": 2, tabindex: 0, role: "button", "aria-label": `Faceoff dot: ${nm(a)} won ${d.away}, ${nm(h)} won ${d.home}`, style: "cursor:pointer" }, svg);
      txt(svg, X_(d.x), Y_(d.y) + 4, `${d.away}-${d.home}`, { "text-anchor": "middle", "font-size": Math.max(10, Math.min(13, r * 0.7)), "font-weight": 700, fill: "#fff", "pointer-events": "none" });
      const pick = () => { $$("#forink circle").forEach((z) => { z.setAttribute("stroke", PAPER); z.setAttribute("stroke-width", 2); }); c.setAttribute("stroke", INK); c.setAttribute("stroke-width", 3);
        $("#foread").innerHTML = `<b>${d.x === 0 ? "Center ice" : (d.y > 0 ? "Upper " : "Lower ") + (Math.abs(d.x) > 50 ? "end-zone dot" : "neutral-zone dot")}</b><br><span style="color:${ca}">${esc(nm(a))} won ${d.away}</span>, <span style="color:${ch}">${esc(nm(h))} won ${d.home}</span>. xG in the moments after a won draw: ${esc(nm(a))} ${f2(d.xg_away)}, ${esc(nm(h))} ${f2(d.xg_home)}.`; };
      c.addEventListener("click", pick); c.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { pick(); e.preventDefault(); } }); });
  });
  Promise.all([teamFile(a), teamFile(h)]).then(([TA, TH]) => {
    $("#ctx").innerHTML = [a, h].map((t) => `<div><h3>${tnm(t)}</h3><p class="sub">5-on-5 xG share, this game against the season</p><div class="svgbox" id="cx-${t}"></div><p class="sub">Deserve to win, this game against the season</p><div class="svgbox" id="cd-${t}"></div></div>`).join("");
    [[a, TA], [h, TH]].forEach(([t, Tm]) => {
      const me = Tm.games.find((g) => g.gid === G.game_id); const others = Tm.games.filter((g) => g.gid !== G.game_id);
      strip($("#cx-" + t), { all: others.map(perGame.xg5), value: me ? perGame.xg5(me) : null, color: gc(t), lo: 15, hi: 85, fmt: (v) => f1(v) + "%", label: "xG share this game against the season" });
      strip($("#cd-" + t), { all: others.map(perGame.dtw), value: me ? perGame.dtw(me) : null, color: gc(t), lo: 0, hi: 100, fmt: (v) => Math.round(v) + "%", label: "Deserve to win this game against the season" });
    });
  }).catch(() => { $("#ctx").innerHTML = "<p class=\"sub\">Season files not built.</p>"; });
}
