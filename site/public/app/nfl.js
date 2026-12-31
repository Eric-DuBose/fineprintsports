/* NFL section: the week's schedule, full-page previews, game pages, teams, standings and odds. Data: /data/nfl/. */
import {
  $, $$, esc, ord, pc, f1, f2, sgn, half, lineTxt, plural, fmtDate, longDate, t12, qs, mean, get, tryGet, logo, INK, MUT, HAIR, ACC, PAPER, mix,
  el, txt, responsive, svgIn, path, hoverable, tip, untip, arrow, spark, statCell, toc, seg, section, note, table, wpChart, lines, bump, scatter, radar, strip,
  mount, bindSeg, empty,
} from "./core.js";
import { renderGame } from "./nfl-game.js";

const S = "nfl";
let IX = null, SN = null;
const lg = (t, cls) => logo(S, t, cls);
const nick = (t) => (IX && IX.teams[t] && IX.teams[t].name) || t;
const inkOf = (t, g) => (g && g.ink && g.ink[t]) || (g && g.colors && g.colors[t]) || (IX && IX.teams[t] && IX.teams[t].ink) || INK;
const tn = (t, g, s) => `<b class="tn" style="color:${inkOf(t, g)}">${esc(s ?? nick(t))}</b>`;
const href = { game: (id) => `/nfl/games/?id=${id}`, preview: (id) => `/nfl/previews/?id=${id}`, team: (t) => `/nfl/teams/?t=${t}`, week: (w) => `/nfl/?w=${w}` };
const favTxt = (fav, line) => (half(line) === 0 ? "Pick'em" : `${esc(nick(fav))} by ${lineTxt(line)}`);
/** Market spread is stored as the home team's expected margin. */
const mktTxt = (g, m) => (m == null ? "-" : half(m) === 0 ? "Pick'em" : `${esc(nick(m > 0 ? g.home : g.away))} by ${lineTxt(m)}`);
const LAST = 4, SPARK_N = 6;
const perGame = { pf: (g) => g.pf, pa: (g) => g.pa, o_epa: (g) => g.off, d_epa: (g) => g.deff, o_sr: (g) => (g.sr != null ? 100 * g.sr : null) };
const ACR = { qb: "QB", qbs: "QBs", td: "TD", tds: "TDs", epa: "EPA", wr1: "WR1", wr2: "WR2", wr: "WR", te: "TE", rb: "RB", rbs: "RBs", int: "INT", fg: "FG", nfl: "NFL", ot: "OT" };
let PROPER = {};   // lower-case word -> how it is written (team and player names), filled per game page
const WKT = [1, 4, 7, 10, 13, 16].map((w) => [w, "Wk " + w]);
const scase = (x) => { const t = String(x || "").toLowerCase(); const fix = (w) => { const m = w.match(/^(.*?)([’']s?)?$/); return ACR[w] || PROPER[w] || (m[2] && PROPER[m[1]] ? PROPER[m[1]] + m[2] : w); };
  const out = t.replace(/[a-z0-9][a-z0-9'’\-]*/g, fix).replace(/(\d)–(\d)/g, "$1-$2"); return out.charAt(0).toUpperCase() + out.slice(1); };
const ixGame = (id) => Object.values(IX.games || {}).flat().find((g) => g.id === id);
const loadBase = async () => { IX = IX || (await get(S, "index.json")); SN = SN || (await get(S, "season.json")); };
/* The model's record exactly as the Wednesday preview and The Scorecard print it (nfl/pick_record.posted_record). */
const recordLine = () => { const R = SN && SN.record; if (!R) return "";
  return `<p class="sub">The Math this season, through Week ${R.through}: <b>${esc(R.all.su)}</b> picking winners, <b>${esc(R.all.ats)}</b> against the spread. Week ${R.through}: ${esc(R.last.su)} and ${esc(R.last.ats)}.${R.backtest_weeks ? ` Weeks ${R.backtest_weeks[0]} to ${R.backtest_weeks[1]} are a backtest of the model as it stood at launch.` : ""}</p>`; };
const ledOf = (id) => (SN && SN.ledger || []).find((l) => l.gid === id);
/* Early weeks are a backtest: the launch model run on games already played. Those are never called picks we made. */
const replayed = (id) => (ledOf(id) || {}).source === "backtest";
const btWeeks = () => { const b = SN && SN.record && SN.record.backtest_weeks; return b ? `Weeks ${b[0]} to ${b[1]} are a backtest: the model as it stood at launch, run on games already played. Later picks were published before kickoff.` : "Picks are published before kickoff."; };
/* "New York Jets", never "New York Jets Jets": the location already carries the nickname where two teams share a city. */
const fullName = (loc, name) => (String(loc).endsWith(name) ? loc : `${loc} ${name}`);
const spTxt = (sp) => (sp ? `${esc(nick(sp[0]))} ${sp[1]}-${sp[3]}` : "");
const atsTxt = (v) => (v === "W" ? "covered" : v === "L" ? "missed" : v === "P" ? "push" : "");
const weekLabel = (w) => (w <= 18 ? `Week ${w}` : ["Wild Card", "Divisional", "Conference", "Super Bowl"][w - 19] || `Week ${w}`);

/* ================= TODAY: the week ================= */
function card(g) {
  const m = g.model || {};
  if (g.hs == null) {
    const p = m.p_home != null ? Math.max(m.p_home, 1 - m.p_home) : null;
    return `<a class="card" href="${g.preview ? href.preview(g.id) : href.team(g.home)}"><div class="lg2"><span>${esc(fmtDate(g.date, { weekday: "short", month: "short", day: "numeric" }))} · ${esc(t12(g.time))}</span><span>${g.preview ? "PREVIEW" : "UPCOMING"}</span></div>
      <div class="tr">${lg(g.away)}${tn(g.away, g)}<span></span></div><div class="tr">${lg(g.home)}${tn(g.home, g)}<span></span></div>
      ${m.fav ? `<p>Modeled winner: <b style="color:${inkOf(m.fav, g)}">${esc(nick(m.fav))} ${pc(p)}</b> · Fine Print line ${favTxt(m.fav, m.line)}${m.market != null ? ` · Market ${mktTxt(g, m.market)}` : ""}</p>` : ""}</a>`;
  }
  const hw = g.hs > g.as_, tie = g.hs === g.as_;
  const fav = (ledOf(g.id) || {}).pick || m.fav, right = fav && !tie ? (fav === (hw ? g.home : g.away)) : null;
  return `<a class="card" href="${g.recap ? href.game(g.id) : href.team(g.home)}"><div class="lg2"><span>${esc(fmtDate(g.date, { weekday: "short", month: "short", day: "numeric" }))}</span><span>FINAL${g.recap ? "" : " · results only"}</span></div>
    <div class="tr${hw && !tie ? " lose" : ""}">${lg(g.away)}${tn(g.away, g)}<span class="sc">${g.as_}</span></div>
    <div class="tr${hw || tie ? "" : " lose"}">${lg(g.home)}${tn(g.home, g)}<span class="sc">${g.hs}</span></div>
    <div class="meta">${fav ? `<span>${replayed(g.id) ? "Model, run afterward" : "Our pick"}: <b style="color:${inkOf(fav, g)}">${esc(nick(fav))}</b> ${right == null ? "(tie, not graded)" : right ? "(right)" : "(missed)"}</span>` : ""}
    ${g.dtw_win != null && !tie ? `<span>Winner deserved it: <b>${pc(g.dtw_win)}</b></span>` : ""}</div>${g.verdict ? `<p>${esc(g.verdict)}</p>` : ""}</a>`;
}
async function today() {
  await loadBase();
  let w = +qs("w"); if (!IX.games[w]) w = IX.next_week || IX.last_week;
  const gs = IX.games[w] || [];
  const byDay = {}; gs.forEach((g) => (byDay[g.date] = byDay[g.date] || []).push(g));
  const pickOf = (g) => (ledOf(g.id) || {}).pick || (g.model && g.model.fav);   // the pick as posted (ledger), as the Scorecard grades it
  const done = gs.filter((g) => g.hs != null && g.hs !== g.as_ && pickOf(g)), hit = done.filter((g) => pickOf(g) === (g.hs > g.as_ ? g.home : g.away));
  mount(`<p class="kick">NFL · ${w === IX.next_week ? "This week" : "Schedule"}</p><h1>${esc(weekLabel(w))}</h1>
    <p class="dek">${plural(gs.length, "game")}. ${done.length ? `${done.every((g) => replayed(g.id)) ? "The model, run on these games afterward" : "Our picks so far"}: ${hit.length} of ${done.length} right.` : ""} Previews have the modeled winner, the Fine Print line, every simulated final and the matchups by league rank.</p>${recordLine()}
    <nav class="daystrip" aria-label="Pick a week">${IX.weeks.map((k) => `<a href="${href.week(k)}" ${k === w ? 'aria-current="true"' : ""}><small>${k <= 18 ? "Week" : ""}</small><b>${k <= 18 ? k : esc(weekLabel(k))}</b><small>${(IX.games[k] || []).length} games</small></a>`).join("")}</nav>
    ${Object.keys(byDay).sort().map((d) => `<section class="blk"><div class="bh"><h2>${esc(longDate(d))}</h2></div><div class="cards">${byDay[d].sort((a, b) => a.time.localeCompare(b.time)).map(card).join("")}</div></section>`).join("") || empty("No games this week.")}
    ${note("Modeled winner and Fine Print line: house ratings and simulation. " + btWeeks() + " Market: the consensus closing spread, shown for comparison only. Deserved: how often the winner comes out ahead when the game's plays are dealt again (possessions through Week 15).")}`);
  const s = $(".daystrip [aria-current=true]"); if (s) s.scrollIntoView({ block: "nearest", inline: "center" });
}

/* ================= PREVIEWS ================= */
async function previews() {
  await loadBase();
  const id = qs("id");
  if (id) return previewPage(id);
  const ids = new Set(SN.previews);
  const ws = IX.weeks.filter((w) => (IX.games[w] || []).some((g) => ids.has(g.id) || g.preview));
  mount(`<p class="kick">NFL · Previews</p><h1>Game previews</h1><p class="dek">One page per game: our pick and line against the market and Eric's call, how each team got here, both offenses against both defenses by league rank, the full grid of 10,000 simulated finals, who is hot, what is on the line and who is hurt.</p>${recordLine()}
    ${ws.map((w) => `<section class="blk"><div class="bh"><h2>${esc(weekLabel(w))}</h2></div><div class="cards">${IX.games[w].filter((g) => ids.has(g.id) || g.preview).map((g) => card({ ...g, preview: true })).join("")}</div></section>`).join("") || empty("No previews yet this week.")}`);
}

async function previewPage(id) {
  const P = await get(S, `previews/${id}.json`);
  const a = P.away, h = P.home, ca = P.ink[a], ch = P.ink[h], nm = (t) => P.names[t];
  const R = P.records;
  const fav = P.model.fav, pf = fav === h ? P.model.p_home : 1 - P.model.p_home;
  const ML = SN.metric_labels;
  const mk = (k, v) => (v == null ? "-" : /epa/.test(k) ? sgn(v, 2) : ["o_sr", "d_sr", "o_third", "d_third", "o_rz", "d_rz", "o_expl", "d_expl", "o_sack", "d_sack"].includes(k) ? f1(100 * v) + "%" : k === "to" || k === "st" ? sgn(v, 1) : f1(v));
  const sp = (t, k) => perGame[k] ? spark(P.got_here[t].slice(-SPARK_N).map(perGame[k]), P.ink[t], { ref: /epa/.test(k) ? 0 : null }) : "";
  const pairs = [["Points", "pf", "pa"], ["EPA per play", "o_epa", "d_epa"], ["Passing", "o_pass_epa", "d_pass_epa"], ["Running", "o_rush_epa", "d_rush_epa"], ["Success rate", "o_sr", "d_sr"], ["Explosive plays", "o_expl", "d_expl"], ["Third downs", "o_third", "d_third"], ["Red zone", "o_rz", "d_rz"], ["Sacks", "o_sack", "d_sack"]];
  const matchRows = (off, def) => pairs.map(([lab, ok, dk]) => { const o = P.metrics[off][ok], d = P.metrics[def][dk]; if (!o || !d) return "";
    const edge = o.rank < d.rank ? off : d.rank < o.rank ? def : null;
    return `<tr><td class="l">${esc(lab)}</td><td><b style="${edge === off ? `color:${P.ink[off]}` : ""}">${esc(mk(ok, o.v))}</b> <span class="rk">${ord(o.rank)}</span></td><td class="l10">${esc(mk(ok, o.l4))} <span class="rk">${ord(o.rank4)}</span> ${arrow(o.trend)}</td><td>${sp(off, ok)}</td>
      <td><b style="${edge === def ? `color:${P.ink[def]}` : ""}">${esc(mk(dk, d.v))}</b> <span class="rk">${ord(d.rank)}</span></td><td class="l10">${esc(mk(dk, d.l4))} <span class="rk">${ord(d.rank4)}</span> ${arrow(d.trend)}</td><td>${sp(def, dk)}</td></tr>`; }).join("");
  const mtab = (off, def) => `<div class="scroll"><table class="mt"><thead><tr><th class="l"></th><th colspan="3" style="color:${P.ink[off]}">${esc(nm(off))} offense</th><th colspan="3" style="color:${P.ink[def]}">${esc(nm(def))} defense</th></tr><tr><th class="l">Stat</th><th>Season</th><th>Last ${LAST}</th><th>Last ${SPARK_N} games</th><th>Season</th><th>Last ${LAST}</th><th>Last ${SPARK_N} games</th></tr></thead><tbody>${matchRows(off, def)}</tbody></table></div>`;
  const G = P.sim, tot = G.grid.flat().reduce((s, x) => s + x, 0), mx = Math.max(...G.grid.flat());
  const mbLab = ([lo, hi]) => { const t = lo > 0 ? h : a; const [x, y] = lo > 0 ? [lo, hi] : [-hi, -lo]; return `${nm(t)} by ${y >= 99 ? x + "+" : x === y ? x : x + " to " + y}`; };
  const tbLab = ([lo, hi]) => (hi >= 200 ? `${lo}+` : lo === 0 ? `${hi} or fewer` : `${lo} to ${hi}`);
  const realM = P.final ? P.final[h] - P.final[a] : null;
  const gridHTML = `<div class="scroll"><table class="numgrid"><caption class="sr-only">10,000 simulated games by winning margin and total points</caption><thead><tr><th class="l">Margin \\ total points</th>${G.tb.map((b) => `<th>${esc(tbLab(b))}</th>`).join("")}<th>All</th></tr></thead><tbody>
    ${G.grid.map((row, i) => { const c = G.mb[i][0] > 0 ? ch : ca; const rs = row.reduce((s, x) => s + x, 0); return `<tr><th class="l" style="color:${c}">${esc(mbLab(G.mb[i]))}</th>${row.map((n, j) => `<td><button type="button" class="gc" data-i="${i}" data-j="${j}" style="color:${mix(c, 0.4 + 0.6 * Math.sqrt(n / mx))}" aria-label="${esc(mbLab(G.mb[i]))}, ${esc(tbLab(G.tb[j]))} total points: ${(100 * n / tot).toFixed(1)}%">${(100 * n / tot).toFixed(1)}</button></td>`).join("")}<td><b style="color:${c}">${pc(rs / tot)}</b></td></tr>`; }).join("")}
    <tr><th class="l">All margins</th>${G.tb.map((_, j) => `<td><b>${pc(G.grid.reduce((s, r) => s + r[j], 0) / tot)}</b></td>`).join("")}<td></td></tr></tbody></table></div>`;
  const hotRow = (t) => { const x = P.hot[t]; return ["off", "deff", "st"].map((k) => [k, x[k], x[k === "deff" ? "def4" : k + "4"]]).map(([k, s, l]) => `<td>${ord(s)} <span class="rk">→</span> <b>${ord(l)}</b> ${arrow(l < s - 2 ? "up" : l > s + 2 ? "down" : "flat")}</td>`).join(""); };
  const SW = { playoffs: "Make the playoffs", division: "Win the division", seed1: "Get the top seed", sb: "Win the Super Bowl" };
  const swRows = (t) => Object.entries(SW).map(([k, l]) => { const [wv, lv] = P.swing[t][k]; return `<tr><td class="l">${l}</td><td><b>${pc(wv)}</b></td><td>${pc(lv)}</td><td><b style="color:${P.ink[t]}">${sgn(100 * (wv - lv), 0)}</b></td></tr>`; }).join("");
  const inj = (t) => (P.injuries[t] || []).length ? `<div class="scroll"><table><thead><tr><th class="l">Player</th><th class="l">Status</th><th class="l">Injury</th><th>Snap share</th></tr></thead><tbody>${P.injuries[t].map((x) => `<tr><td class="l"><b>${esc(x.name)}</b> <span class="sub">${esc(x.pos)}</span></td><td class="l">${esc(x.status)}</td><td class="l">${esc(x.injury || "")}</td><td>${x.snaps != null ? pc(x.snaps) : "-"}</td></tr>`).join("")}</tbody></table></div>` : `<p class="sub">${P.injury_report === false ? "The final report isn't out yet." : "No one listed."}</p>`;
  const h2h = P.h2h.slice().reverse().map((g) => `<tr><td class="l">${g.season}, week ${g.week}</td><td class="l">${esc(g.away)} at ${esc(g.home)}</td><td><b>${esc(g.away)} ${g.as_}, ${esc(g.home)} ${g.hs}</b></td></tr>`).join("");
  const rec = (t) => `${R[t].w}-${R[t].l}${R[t].t ? "-" + R[t].t : ""}`;
  const G2 = ixGame(id)?.recap ? await tryGet(S, `games/${id}.json`) : null;
  mount(`<p class="crumb"><a href="/nfl/previews/">Previews</a> · <a href="${href.week(P.week)}">${esc(weekLabel(P.week))}</a>${G2 ? ` · <a href="${href.game(id)}">Game page</a>` : ""} · <a href="${href.team(a)}">${esc(nm(a))}</a> · <a href="${href.team(h)}">${esc(nm(h))}</a></p>
    <p class="kick">${esc(weekLabel(P.week))} · ${esc(longDate(P.day))} · ${esc(t12(P.time))}${P.network ? " · " + esc(P.network) : ""}</p>
    <div class="score"><span>${lg(a, "lg big")}${tn(a, P, nm(a))}</span><span class="at">at</span><span>${lg(h, "lg big")}${tn(h, P, nm(h))}</span></div>
    <p class="lines">${esc(nm(a))} ${rec(a)}, ${ord(R[a].divrank)} in the ${esc(R[a].div)}${R[a].seed ? `, ${ord(R[a].seed)} seed today` : ""} · ${esc(nm(h))} ${rec(h)}, ${ord(R[h].divrank)} in the ${esc(R[h].div)}${R[h].seed ? `, ${ord(R[h].seed)} seed today` : ""}</p>
    <div class="picks"><div><span class="lab">The Math</span><b style="color:${P.ink[fav]}">${esc(nm(fav))} ${pc(pf)}</b><span>Line ${favTxt(fav, P.model.line)} · total ${lineTxt(P.model.total)} · ${esc(nm(a))} ${P.model.pick[fav === a ? 0 : 1]}, ${esc(nm(h))} ${P.model.pick[fav === a ? 1 : 0]}</span></div>
      ${P.eric ? `<div><span class="lab">The Eric Equation</span><b style="color:${P.ink[P.eric.home > P.eric.away ? h : a]}">${esc(nm(P.eric.home > P.eric.away ? h : a))}</b><span>${esc(nm(a))} ${P.eric.away}, ${esc(nm(h))} ${P.eric.home}</span></div>` : ""}
      ${P.market ? `<div><span class="lab">The market</span><b>${mktTxt(P, P.market.spread)}</b><span>Total ${lineTxt(P.market.total)}${P.market.home_ml ? ` · moneyline ${esc(nm(h))} ${P.market.home_ml > 0 ? "+" : ""}${Math.round(P.market.home_ml)}, ${esc(nm(a))} ${P.market.away_ml > 0 ? "+" : ""}${Math.round(P.market.away_ml)}` : ""}</span></div>` : ""}</div>
    ${toc([["v-here", "How they got here"], ["v-ball", "Matchups"], ["v-map", "League map"], ["v-sim", "10,000 games"], ["v-hot", "Who's hot"], ["v-line", "On the line"], ["v-inj", "Injuries"], ["v-h2h", "History"]])}
    ${section("v-here", "How they got here", "Every game this season: the margin, then offense and defense EPA per play. Hover a point for the game.", `<div class="two"><div><h3>Margin each week</h3><div class="svgbox" id="gh-m"></div></div><div><h3>Offense EPA per play (rolling ${LAST} games)</h3><div class="svgbox" id="gh-o"></div></div></div><div class="two" id="gh-t"></div>`)}
    ${section("v-ball", "When each team has the ball", "League rank out of 32 this season, offense against the defense it faces. A bigger shape is better.",
      `<div class="two"><div><h3>${tn(a, P, nm(a))} with the ball</h3><div class="svgbox" id="rd-a"></div></div><div><h3>${tn(h, P, nm(h))} with the ball</h3><div class="svgbox" id="rd-h"></div></div></div>
       ${P.gaps.length ? `<h3>The biggest gaps</h3><ul class="gaps">${P.gaps.map((g) => `<li>${g.st ? "Special teams" : esc(g.label)}: ${tn(g.off, P, nm(g.off))} ${g.st ? "" : "offense "}${ord(g.off_rank)} against ${tn(g.deff, P, nm(g.deff))} ${g.st ? "" : "defense "}${ord(g.def_rank)}, a gap of ${g.gap} places</li>`).join("")}</ul>` : ""}
       <details class="more"><summary>Every stat, ${esc(nm(a))} offense against ${esc(nm(h))} defense</summary>${mtab(a, h)}</details><details class="more"><summary>Every stat, ${esc(nm(h))} offense against ${esc(nm(a))} defense</summary>${mtab(h, a)}</details>`)}
    ${section("v-map", "Where they sit in the league", "Points scored and allowed per game, all 32 teams. Up and to the right is better.", `<div class="svgbox" id="sc"></div>`)}
    ${section("v-sim", "10,000 simulated games", `Share of simulations by winning margin and total points, in percent. ${esc(nm(h))} win ${pc(G.home_win)}; one-score game ${pc(G.p_one_score)}; average total ${f1(G.mean_total)}.`,
      `<div class="two"><div>${gridHTML}<div class="readout" id="gread" aria-live="polite">Pick a cell.</div></div><div><h3>Most common finals</h3><div class="scroll"><table><tbody>${G.top.map(([s, n]) => { const [x, y] = s.split("-").map(Number); return `<tr><td class="l"><b style="color:${x > y ? ch : ca}">${esc(nm(h))} ${x}, ${esc(nm(a))} ${y}</b></td><td>${(100 * n / tot).toFixed(1)}%</td></tr>`; }).join("")}</tbody></table></div>
       ${note("Each simulated game is a real NFL final since 2000, drawn with weights that favor finals near our margin and total and tuned so the home win share and average total match our win chance and total. That keeps real football scores (3s and 7s) in the grid.")}</div></div>`)}
    ${section("v-hot", "Who's hot", `League rank of each unit, season to the last ${LAST} games.`, `<div class="scroll"><table><thead><tr><th class="l"></th><th>Offense</th><th>Defense</th><th>Special teams</th></tr></thead><tbody><tr><td class="l">${tn(a, P, nm(a))}</td>${hotRow(a)}</tr><tr><td class="l">${tn(h, P, nm(h))}</td>${hotRow(h)}</tr></tbody></table></div>${note("Special teams rank uses field goals made over expected by distance, a narrow proxy for the whole unit.")}`)}
    ${section("v-line", "What's on the line", "Season odds from 10,000 simulations of the rest of the schedule, with a win and with a loss in this game.", `<div class="two">${[a, h].map((t) => `<div><h3>${tn(t, P, nm(t))}</h3><div class="scroll"><table><thead><tr><th class="l"></th><th>With a win</th><th>With a loss</th><th>Swing</th></tr></thead><tbody>${swRows(t)}</tbody></table></div></div>`).join("")}</div>`)}
    ${section("v-inj", "Injuries", "Official report, with each player's share of his side's snaps this season.", `<div class="two">${[a, h].map((t) => `<div><h3>${tn(t, P, nm(t))}</h3>${inj(t)}</div>`).join("")}</div>`)}
    ${section("v-h2h", "Recent meetings", "", `<div class="scroll"><table style="max-width:520px"><tbody>${h2h || '<tr><td class="l">None in our data.</td></tr>'}</tbody></table></div>`)}
    ${note(`${((w) => (w.length ? `Weather: ${w.join(", ")}. ` : ""))([P.weather.roof && esc(P.weather.roof), P.weather.temp != null && `${P.weather.temp}°F`, P.weather.wind != null && `wind ${P.weather.wind} mph`].filter(Boolean))}EPA (expected points added) and win chance are house models on nflverse play-by-play. <a href="/nfl/models/">NFL models</a>.`)}`);
  // got here
  const pts = (t) => P.got_here[t].map((g) => [g.week, g.pf - g.pa, `<b>Week ${g.week} ${g.home ? "vs" : "at"} ${esc(g.opp)}</b><br>${g.pf}-${g.pa} · offense ${sgn(g.off, 2)}, defense ${sgn(g.deff, 2)} EPA/play`]);
  lines($("#gh-m"), { series: [{ name: nm(a), color: ca, pts: pts(a), dots: true }, { name: nm(h), color: ch, pts: pts(h), dots: true }], ref: 0, yfmt: (v) => sgn(v, 0), label: "Margin by week", xmin: 1, xticks: WKT });
  const roll = (t, k) => P.got_here[t].map((g, i, arr) => [g.week, mean(arr.slice(Math.max(0, i - LAST + 1), i + 1).map((x) => x[k]))]);
  lines($("#gh-o"), { series: [{ name: nm(a), color: ca, pts: roll(a, "off") }, { name: nm(h), color: ch, pts: roll(h, "off") }], ref: 0, yfmt: (v) => sgn(v, 2), label: "Rolling offense EPA per play", xmin: 1, xticks: WKT });
  $("#gh-t").innerHTML = [a, h].map((t) => `<div><h3>${tn(t, P, nm(t))}</h3><div class="scroll"><table><thead><tr><th class="l">Wk</th><th class="l">Opponent</th><th>Result</th><th>Off EPA</th><th>Def EPA</th><th>Deserved</th></tr></thead><tbody>${P.got_here[t].slice().reverse().map((g) => `<tr><td class="l">${g.week}</td><td class="l">${g.home ? "vs" : "at"} ${esc(g.opp)}</td><td><b>${g.pf > g.pa ? "W" : g.pf < g.pa ? "L" : "T"}</b> ${g.pf}-${g.pa}</td><td>${sgn(g.off, 2)}</td><td>${sgn(g.deff, 2)}</td><td>${pc(g.dtw)}</td></tr>`).join("")}</tbody></table></div></div>`).join("");
  // radars
  const rd = (box, side, off, def) => radar(box, { axes: P.radar[side].map((x) => x.label), series: [{ name: nm(off) + " offense", color: P.ink[off], ranks: P.radar[side].map((x) => x.off) }, { name: nm(def) + " defense", color: P.ink[def], ranks: P.radar[side].map((x) => x.deff) }], label: `${nm(off)} offense against ${nm(def)} defense, league ranks` });
  rd($("#rd-a"), "away_ball", a, h); rd($("#rd-h"), "home_ball", h, a);
  scatter($("#sc"), { pts: P.scatter.map((s) => ({ x: s.pf, y: s.pa, team: s.team, color: s.team === a ? ca : s.team === h ? ch : "#A99E8E", hl: s.team === a || s.team === h, label: s.team === a ? nm(a) : s.team === h ? nm(h) : "", tip: `<b>${esc(s.team)}</b><br>${f1(s.pf)} scored, ${f1(s.pa)} allowed per game` })), xlab: "Points scored per game →", ylab: "↑ Fewer points allowed", invertY: true, sport: S, label: "Points scored and allowed, every team" });
  $$(".gc").forEach((b) => b.addEventListener("click", () => { $$(".gc.sel").forEach((x) => x.classList.remove("sel")); b.classList.add("sel"); const i = +b.dataset.i, j = +b.dataset.j, n = G.grid[i][j];
    $("#gread").innerHTML = `<b>${esc(mbLab(G.mb[i]))}, ${esc(tbLab(G.tb[j]))} total points</b><br>${n.toLocaleString()} of ${tot.toLocaleString()} simulated games (${(100 * n / tot).toFixed(1)}%).`; }));
}

/* What the model had for a game already played. Weeks run afterward say so, and a tie grades nobody. */
function said(led, N, P, win) {
  if (!led) return "";
  const nn = (t) => N.names[t], bt = led.source === "backtest", g = ixGame(led.gid), tie = g && g.hs === g.as_;
  const lead = bt ? "This week is a backtest: the model as it stood at launch, run on this game after it was played. It had" : "Our pick was";
  const line = `with a Fine Print line of ${favTxt(led.pick, led.line)}${led.score_pick ? ` and a score pick of ${spTxt(led.score_pick)}${led.closing != null ? ` (closing line ${mktTxt(N, led.closing)})` : ""}` : led.market != null ? ` (market ${mktTxt(N, led.market)})` : ""}`;
  const res = tie ? "The game ended in a tie, so it isn't graded." : led.pick === win ? (bt ? "They won." : "The pick landed.") : `The ${esc(nn(win))} won${bt ? "" : ", so the pick missed"}.`;
  return `<p class="said">${lead} the <b style="color:${N.colors[led.pick]}">${esc(nn(led.pick))}</b>, ${line}. ${res}${led.ats ? ` Against the spread: ${atsTxt(led.ats)}.` : ""} ${P && P.eric ? `Eric had ${esc(nn(N.away))} ${P.eric.away}, ${esc(nn(N.home))} ${P.eric.home}.` : ""}</p>`;
}

/* ================= GAME PAGES ================= */
async function games() {
  await loadBase();
  const id = qs("id");
  if (id) return gamePage(id);
  const ws = IX.weeks.filter((w) => (IX.games[w] || []).some((g) => g.recap)).reverse();
  mount(`<p class="kick">NFL · Games</p><h1>Game breakdowns</h1><p class="dek">Every game with a full page: how the win chance moved on every play and drive, the knockout, how rare the result was, position matchups, every player's impact, the three phases and the verdict.</p>
    ${ws.map((w) => `<section class="blk"><div class="bh"><h2>${esc(weekLabel(w))}</h2></div><div class="cards">${IX.games[w].filter((g) => g.recap).map(card).join("")}</div></section>`).join("") || empty("No game pages built yet.")}`);
}

async function gamePage(id) {
  const N = await get(S, `games/${id}.json`);
  const h = N.home, a = N.away, nc = (t) => N.colors[t], nn = (t) => N.names[t], ca = nc(a), ch = nc(h), win = N.win, lose = N.lose;
  const st = { pl: "big", team: "all", grp: "all" };
  PROPER = {};
  const addP = (n) => String(n || "").split(/[\s.]+/).forEach((w) => { if (/^[A-Z]/.test(w) && w.length > 1) PROPER[w.toLowerCase()] = w; });
  Object.values(N.names || {}).forEach(addP); Object.values(N.places || {}).forEach(addP); (N.who || []).forEach((x) => addP(x.name));
  const hero = N.hero.map(([v, l, s, t]) => `<div><b style="color:${nc(t) || ACC}">${esc(v)}</b><span><b class="hl">${esc(scase(l))}</b><br>${esc(s)}</span></div>`).join("");
  const qsc = (t) => `<tr><td class="l tm"><span class="tw">${lg(t)}${tn(t, N, nn(t))}</span></td>${N.qsc[t].map((v) => `<td>${v}</td>`).join("")}<td><b>${N.score[t]}</b></td><td>${f1(N.xpts && N.xpts[t])}</td></tr>`;
  const P0 = ixGame(id)?.preview ? await tryGet(S, `previews/${id}.json`) : null;
  if (N.page) {   // the approved recap's layout, with deeper layers; if it cannot be drawn, the older page below still can
    try { return renderGame(N, P0, { id, lg, href, scase, favTxt, spTxt, atsTxt, mktTxt, weekLabel, led: ledOf(id), said, teamFile: (t) => tryGet(S, `teams/${t}.json`) }); }
    catch (e) { console.error("recap page", e); N.plays = N.page.plays.filter((p) => p.wp != null); }
  }
  const rows = N.rows.map(([pos, d]) => { const A = d[a], H = d[h]; const w = A && H ? (A[2] > H[2] ? a : h) : null; const cell = (x, t) => (x ? `<td class="l wrap">${tn(t, N, x[0])}<br><span class="sub">${esc(x[1])}</span></td><td style="${w === t ? `font-weight:700;color:${nc(t)}` : ""}">${sgn(x[2], 1)}</td>` : "<td></td><td></td>"); return `<tr><td class="l"><b>${esc(pos)}</b></td>${cell(A, a)}${cell(H, h)}</tr>`; }).join("");
  const phases = Object.entries(N.phases).map(([ph, Q]) => `<div><h3>${esc(scase(ph))} <span class="pill" style="border-color:${nc(Q.edge)};color:${nc(Q.edge)}">${esc(nn(Q.edge))}</span></h3><p>${esc(Q.text)}</p>
    ${[a, h].map((t) => { const T = Q.teams[t]; return `<div class="phrow"><div>${tn(t, N, nn(t))} <span class="rk">${ord(T.rank)} in the NFL</span><br>${T.stats.map((s) => `<span class="sub">${esc(s[0])}: <b>${esc(s[1])}</b></span>`).join("<br>")}</div><div>${spark(T.last10, nc(t), { w: 120, h: 36, ref: 0 })}</div></div>`; }).join("")}</div>`).join("");
  const pin = (v, c, sq) => (v == null ? "" : `<i class="${sq ? "sq" : ""}" style="left:${v}%;background:${c}"></i>`);
  const units = N.units.map((u) => `<tr><td colspan="4" class="l grp">${esc(scase(u.group))}</td></tr>` + u.mets.map((m) => { const fm = (v) => (/rate|Success/i.test(m.label) ? pc(v) : Math.abs(v) < 1 ? sgn(v, 2) : f1(v)); return `<tr><td class="l">${esc(m.label)}</td><td>${esc(fm(m[a][0]))} <span class="rk">${ord(Math.max(1, Math.round(m[a][1] * 100)))} pct</span></td><td>${esc(fm(m[h][0]))} <span class="rk">${ord(Math.max(1, Math.round(m[h][1] * 100)))} pct</span></td><td style="min-width:140px"><div class="pct">${pin(m[a][1] * 100, ca)}${pin(m[h][1] * 100, ch)}</div></td></tr>`; }).join("")).join("");
  const imp = (t) => (N.impact[t] || []).map((x) => `<tr><td class="l">${esc(x.name)} <span class="sub">${esc(x.pos)}</span></td><td>${sgn(x.epa, 1)}</td><td>${sgn(x.wpa * 100, 1)}</td></tr>`).join("");
  const potg = N.potg, bil = N.best_in_loss;
  const rare = N.rarity.map((r, i) => `<div><h3>${esc(scase(r.label))}</h3><div class="svgbox rare" data-i="${i}"></div><p>${esc(r.text)}</p><p class="sub">Out of ${r.n.toLocaleString()} games</p></div>`).join("");
  const grps = [...new Set(N.who.map((x) => x.grp))];
  const P = P0;
  const led = (SN && SN.ledger || []).find((l) => l.gid === id);
  const tt = scase(N.tp_title);
  mount(`<p class="crumb"><a href="/nfl/games/">Games</a> · <a href="${href.week(N.week)}">${esc(weekLabel(N.week))}</a>${P ? ` · <a href="${href.preview(id)}">Preview</a>` : ""} · <a href="${href.team(a)}">${esc(nn(a))}</a> · <a href="${href.team(h)}">${esc(nn(h))}</a></p>
    <p class="kick">Final · ${esc(N.cond)}</p>
    <div class="score"><span>${lg(win, "lg big")}${tn(win, N, nn(win) + " " + N.score[win])}</span><span>${lg(lose, "lg big")}${tn(lose, N, nn(lose) + " " + N.score[lose])}</span></div>
    <p class="lines">${esc(nn(h))} ${esc(N.records[h])} · ${esc(nn(a))} ${esc(N.records[a])} · ${esc(N.vline)}</p>
    ${toc([["n-box", "Box"], ["n-fp", "The Fine Print"], ["n-swing", "How it swung"], ["n-ko", tt], ["n-rare", "Rarity"], ["n-match", "Matchups"], ["n-who", "Who won it"], ["n-phase", "Three phases"], ["n-units", "Units"], ["n-verdict", "Verdict"], ["n-ctx", "In season context"], ["n-said", "What we said"]])}
    ${section("n-box", "The box", esc(scase(N.scorigami)), `<div class="scroll"><table style="max-width:560px"><thead><tr><th class="l"></th>${N.qsc[a].map((_, i) => `<th>${i < 4 ? "Q" + (i + 1) : "OT"}</th>`).join("")}<th>F</th><th title="Expected points from every possession">xPts</th></tr></thead><tbody>${qsc(a)}${qsc(h)}</tbody></table></div>`)}
    ${section("n-fp", "The Fine Print", esc(N.verdict || ""), `<p class="dek">${esc(N.deck || "")}</p><div class="figs">${hero}</div>${N.posted && N.posted.text ? `<details class="more"><summary>What we posted</summary><div class="posted">${esc(N.posted.text)}</div></details>` : ""}`)}
    ${section("n-swing", "How it swung", "Win chance after every play. Drag across the chart, use the arrow keys, or pick a play. Bars underneath are possessions; filled bars scored.",
      `<div class="figs" style="margin-top:0"><div><b style="color:${nc(win)}">${pc(N.pre_w)}</b><span>Win chance for the ${esc(nn(win))} at kickoff</span></div><div><b>${pc(N.min_w)}</b><span>Their lowest point of the game</span></div><div><b>${N.upset_rank && N.ng ? ord(N.upset_rank) : "-"}</b><span>As an upset, out of ${N.ng || ""} games this season (1st = biggest)</span></div></div>
       <div class="readout" id="nwpread" aria-live="polite"></div><div class="svgbox" id="nwp"></div>
       <div class="ctl">${seg("pl", [["big", "12 biggest swings"], ["score", "Scoring plays"], ["all", "Every play"]], "big", "Plays")}</div><div class="scroll tall" id="plays"></div>`)}
    ${section("n-ko", esc(tt), "", `<p class="dek">${esc(N.tp_cap)}</p><ol class="turn">${N.turning.map((t) => `<li><b>${esc(t[0])}</b> ${esc(t[1])}: the ${esc(nn(win))} went from ${pc(t[2])} to ${pc(t[2] + t[3])}</li>`).join("")}</ol>`)}
    ${section("n-rare", "Rarity meter", "Where this game sits among every NFL game since 2021. The red line is this game.", `<div class="three">${rare}</div>`)}
    ${section("n-match", "The matchups", "Position against position. EPA = points added over an average play.", `<div class="scroll"><table><thead><tr><th class="l"></th><th class="l" style="color:${ca}">${esc(nn(a))}</th><th>EPA</th><th class="l" style="color:${ch}">${esc(nn(h))}</th><th>EPA</th></tr></thead><tbody>${rows}</tbody></table></div>`)}
    ${section("n-who", "Who won it", "Every player who touched the game. Gray square: production percentile. Colored dot: win-impact percentile. Sort any column.",
      `<div class="ctl">${seg("wt", [["all", "Both"], [a, nn(a)], [h, nn(h)]], "all", "Team")} ${seg("wg", [["all", "All"], ...grps.map((g) => [g, g])], "all", "Position")}</div><div class="scroll tall" id="who"></div>`)}
    ${section("n-phase", "The three phases", "Who won each, the team's NFL rank and its last 10 games (newest on the right)", `<div class="three">${phases}</div>`)}
    ${section("n-units", "Unit by unit", "This game's number and where it ranks among all team games this season", `<div class="scroll"><table><thead><tr><th class="l"></th><th style="color:${ca}">${esc(nn(a))}</th><th style="color:${ch}">${esc(nn(h))}</th><th>Percentile</th></tr></thead><tbody>${units}</tbody></table></div>`)}
    ${section("n-verdict", "The verdict", esc(N.verdict || ""), `<div class="figs" style="margin-top:0"><div><b style="color:${nc(win)}">${pc(N.DW)}</b><span>Deserve to win for the ${esc(nn(win))}, all ${N.n_poss} possessions replayed</span></div>
      ${N.xpts && N.xpts[a] != null ? `<div><b>${f1(N.xpts[a])}-${f1(N.xpts[h])}</b><span>Expected points from those possessions, ${esc(nn(a))} to ${esc(nn(h))}</span></div>` : ""}
      <div><b class="tn" style="color:${nc(potg[1])}">${esc(potg[0])}</b><span>Player of the game, ${esc(potg[4])}: ${sgn(potg[3])} EPA, ${sgn(potg[2] * 100, 1)}% win added</span></div>
      ${bil ? `<div><b class="tn" style="color:${nc(bil[1])}">${esc(bil[0])}</b><span>Best in a loss: ${sgn(bil[3])} EPA, ${sgn(bil[2] * 100, 1)}% win added</span></div>` : ""}</div>
      <div class="two">${[a, h].map((t) => `<div><h3>${tn(t, N, nn(t) + ": most impact")}</h3><div class="scroll"><table><thead><tr><th class="l">Player</th><th>EPA</th><th>Win % added</th></tr></thead><tbody>${imp(t)}</tbody></table></div></div>`).join("")}</div>`)}
    ${section("n-ctx", "This game in each team's season", "Offense and defense EPA per play for every game this season. The big dot is this game.", `<div class="two"><div><h3>${tn(a, N, nn(a))}</h3><div class="svgbox" id="cx-a"></div></div><div><h3>${tn(h, N, nn(h))}</h3><div class="svgbox" id="cx-h"></div></div></div>`)}
    ${section("n-said", replayed(id) ? "What the model had" : "What we said before the game", P ? `<a href="${href.preview(id)}">Open the preview</a>` : "", said(led, N, P, win) || `<p class="sub">No pick on record for this game.</p>`)}
    ${note("EPA and win probability are house models on nflverse play-by-play. Deserve to win replays each possession from where it started. Percentiles compare with every team game this season. <a href=\"/nfl/models/\">NFL models</a>.")}`);
  // win chance through the game, with drives
  const PL = N.plays, end = Math.max(3600, PL[PL.length - 1].t);
  const wpA = (p) => { const v = p.wp + (p.wpa || 0); return p === PL[PL.length - 1] ? Math.max(0, Math.min(1, v)) : Math.max(0.001, Math.min(0.999, v)); };   // never 0 or 100% before the end
  const ser = PL.map((p) => [p.t, wpA(p), p]);
  const drivesBand = { draw: (svg, X, y0) => N.drives.forEach((d) => { const y = y0 + (d.team === a ? 0 : 16); const c = nc(d.team); const x = X(d.t0), ww = Math.max(2, X(d.t1) - X(d.t0) - 1); const scored = d.code === "TD" || d.code === "FG";
    const r = el("rect", { x, y, width: ww, height: 13, fill: scored ? c : "none", stroke: c, "stroke-width": 1.2, rx: 2 }, svg); hoverable(r, `<b>${esc(nn(d.team))}</b>: ${esc(d.res)}`);
    if (ww > 16 && d.code) txt(svg, x + ww / 2, y + 10, d.code, { "text-anchor": "middle", "font-size": 9.5, "font-weight": 700, fill: scored ? "#fff" : c, "pointer-events": "none" }); }) };
  const big = [...PL].sort((x, y) => Math.abs(y.wpa || 0) - Math.abs(x.wpa || 0)).slice(0, 5).sort((x, y) => x.t - y.t);
  const read = (s) => { const p = s[2] || PL[0]; const after = wpA(p); $("#nwpread").innerHTML = `<b>Q${p.q} ${esc(p.clock)}</b> · ${esc(nn(a))} ${p.as_}, ${esc(nn(h))} ${p.hs}${p.pos ? ` · ${esc(nn(p.pos) || p.pos)} ball` : ""}<br><span style="color:${after >= 0.5 ? ch : ca}">${esc(nn(after >= 0.5 ? h : a))} ${pc(Math.max(after, 1 - after))} to win</span>${p.wpa ? ` (${sgn(p.wpa * 100, 1)} for the ${esc(nn(h))})` : ""}<br><span class="sub">${esc(p.desc)}</span>`; };
  const W = wpChart($("#nwp"), { series: ser, end, ticks: [[0, "Q1", 900], [900, "Q2", 1800], [1800, "Q3", 2700], [2700, "Q4", 3600], [3600, "OT", end]], home: nn(h), away: nn(a), ch, ca, bands: [drivesBand, { draw: () => {} }],
    marks: big.map((p, i) => ({ t: p.t, p: wpA(p), n: i + 1, color: INK, label: `<b>Q${p.q} ${esc(p.clock)}</b><br>${esc(p.desc.slice(0, 140))}` })), read, label: "Win chance after every play" });
  read(ser[ser.length - 1]);
  const drawPlays = () => {
    const cut = [...PL].map((p) => Math.abs(p.wpa || 0)).sort((x, y) => y - x)[11] || 0; let prev = null;
    const ps = PL.filter((p) => { const sc = prev && (p.hs !== prev.hs || p.as_ !== prev.as_); prev = p; return st.pl === "all" || (st.pl === "big" && Math.abs(p.wpa || 0) >= Math.max(cut, 0.005)) || (st.pl === "score" && sc); });
    $("#plays").innerHTML = `<table><thead><tr><th class="l">Time</th><th class="l">Ball</th><th class="l">Play</th><th>Score</th><th>Swing for ${esc(nn(h))}</th></tr></thead><tbody>${ps.map((p) => `<tr class="row" tabindex="0" data-play="${p.t}"><td class="l">Q${p.q} ${esc(p.clock)}</td><td class="l">${p.pos ? tn(p.pos, N, p.pos) : ""}</td><td class="l wrap">${esc(p.desc)}</td><td>${p.as_}-${p.hs}</td><td style="color:${(p.wpa || 0) >= 0 ? ch : ca}">${p.wpa ? sgn(p.wpa * 100, 1) : ""}</td></tr>`).join("") || '<tr><td class="l" colspan="5">None</td></tr>'}</tbody></table>`;
    $$("[data-play]").forEach((r) => { const go = () => { W.go(+r.dataset.play); $("#nwp").scrollIntoView({ block: "nearest", behavior: "smooth" }); }; r.addEventListener("click", go); r.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); }); });
  };
  drawPlays(); bindSeg("pl", (v) => { st.pl = v; drawPlays(); });
  const drawWho = () => {
    const who = N.who.filter((x) => (st.team === "all" || x.team === st.team) && (st.grp === "all" || x.grp === st.grp));
    table($("#who"), [{ k: "name", label: "Player", cls: "l", fmt: (x) => `${tn(x.team, N, x.name)} <span class="sub">${esc(x.pos)}</span>`, sort: (x) => x.name },
      { k: "epa", label: "EPA", fmt: (x) => sgn(x.epa, 1) }, { k: "wpa", label: "Win % added", fmt: (x) => sgn(x.wpa * 100, 1) }, { k: "pct", label: "Production pct", fmt: (x) => (x.pct != null ? Math.round(x.pct) : "-") },
      { k: "wpct", label: "Impact pct", fmt: (x) => (x.wpct != null ? Math.round(x.wpct) : "-") }, { k: "bar", label: "0 to 100", nosort: true, fmt: (x) => `<div class="pct">${pin(x.pct, "#8C8275", 1)}${pin(x.wpct, nc(x.team))}</div>` }], who, { sort: "wpa", caption: "Every player" });
  };
  drawWho(); bindSeg("wt", (v) => { st.team = v; drawWho(); }); bindSeg("wg", (v) => { st.grp = v; drawWho(); });
  $$(".rare").forEach((box) => { const r = N.rarity[+box.dataset.i];
    responsive(box, (w) => { const H = 90, m = { l: 6, r: 6, t: 8, b: 20 }; const svg = svgIn(box, w, H, r.label);
      const n = r.hist.length, mx = Math.max(...r.hist); const X = (v) => m.l + (w - m.l - m.r) * (v - r.lo) / (r.hi - r.lo), Y = (c) => m.t + (H - m.t - m.b) * (1 - c / mx);
      const bw = (r.hi - r.lo) / n; let d = `M${X(r.lo)},${Y(0)}`; r.hist.forEach((c, i) => { const xm = X(r.lo + (i + 0.5) * bw); d += ` L${xm},${Y(c)}`; }); d += ` L${X(r.hi)},${Y(0)} Z`;
      el("path", { d, fill: "#E2DACB", stroke: "#A99E8E" }, svg);
      const v = Math.max(r.lo, Math.min(r.hi, r.value)); el("line", { x1: X(v), x2: X(v), y1: 2, y2: H - m.b, stroke: ACC, "stroke-width": 3 }, svg);
      txt(svg, X(r.lo), H - 4, (+r.lo).toFixed(0), { "font-size": 11 }); txt(svg, X(r.hi), H - 4, (+r.hi).toFixed(0), { "font-size": 11, "text-anchor": "end" });
      txt(svg, Math.max(30, Math.min(w - 30, X(v))), H - 4, (+r.value).toFixed(Math.abs(r.value) < 10 && r.value % 1 ? 1 : 0), { "font-size": 12, "font-weight": 700, fill: ACC, "text-anchor": "middle" }); }); });
  // context
  Promise.all([tryGet(S, `teams/${a}.json`), tryGet(S, `teams/${h}.json`)]).then(([TA, TH]) => {
    [[TA, "#cx-a", a], [TH, "#cx-h", h]].forEach(([T, sel, t]) => { if (!T) return;
      scatter($(sel), { pts: T.games.filter((g) => g.off != null).map((g) => ({ x: g.off, y: g.deff, team: t, color: g.gid === id ? nc(t) : mix(nc(t), 0.35), hl: false, tip: `<b>Week ${g.week} ${g.home ? "vs" : "at"} ${esc(g.opp)}</b><br>${g.pf}-${g.pa}<br>Offense ${sgn(g.off, 2)}, defense ${sgn(g.deff, 2)}` })), xlab: "Offense EPA per play →", ylab: "↑ Better defense (EPA allowed)", invertY: true, refX: 0, refY: 0, label: `${nn(t)} games this season` });
      const me = T.games.find((g) => g.gid === id); if (me) { const svg = $(sel + " svg"); /* enlarge this game's dot */ $$(sel + " circle").forEach((c) => { if (c.getAttribute("fill") === nc(t)) { c.setAttribute("r", 8); c.setAttribute("stroke", INK); c.setAttribute("stroke-width", 2); } }); }
    });
  });
}

/* ================= TEAMS ================= */
async function teams() {
  await loadBase();
  const t = qs("t");
  if (t) return teamPage(t);
  const W = await latestWeek();
  const divs = [...new Set(W.teams.map((r) => r.div))].sort();
  mount(`<p class="kick">NFL · Teams</p><h1>Every team, season to date</h1><p class="dek">Each team page has every game this season, the numbers with league rank and the last ${LAST} games, the power rating week by week, how often the result matched the play, the model's picks and the rest of the schedule with what each game is worth.</p>
    ${["AFC", "NFC"].map((c) => `<h2 class="conf">${c}</h2><div class="two">${divs.filter((d) => d.startsWith(c)).map((d) => `<section class="blk"><div class="bh"><h3>${esc(d)}</h3></div><div class="tgrid one">${W.teams.filter((r) => r.div === d).sort((x, y) => x.divrank - y.divrank).map((r) => `<a href="${href.team(r.team)}">${lg(r.team)}<span><b style="color:${inkOf(r.team)}">${esc(fullName(r.loc, r.name))}</b><small>${r.w}-${r.l}${r.t ? "-" + r.t : ""} · playoffs ${pc(r.odds.playoffs)} · rating ${ord(rankOf(r.team))}</small></span></a>`).join("")}</div></section>`).join("")}</div>`).join("")}`);
}
const rankOf = (t) => { const h = SN.rank_hist[t]; return h ? h[h.length - 1][2] : null; };
async function latestWeek() { const w = Math.max(...IX.odds_weeks.filter((k) => k <= (IX.next_week || 99))); return get(S, `weeks/${w}.json`); }

async function teamPage(t) {
  const T = await get(S, `teams/${t}.json`);
  const c = T.ink, gs = T.games, r = T.row, M = T.metrics, ML = T.metric_labels;
  const W = await latestWeek();
  const mk = (k, v) => (v == null ? "-" : /epa/.test(k) ? sgn(v, 3) : /_sr|third|_rz|expl|sack/.test(k) ? f1(100 * v) + "%" : k === "to" || k === "st" ? sgn(v, 2) : f1(v));
  const wl = (g) => (g.pf > g.pa ? "W" : g.pf < g.pa ? "L" : "T");
  const stole = gs.filter((g) => wl(g) === "W" && g.dtw != null && g.dtw < 0.5), robbed = gs.filter((g) => wl(g) === "L" && g.dtw != null && g.dtw >= 0.5);
  const dw = gs.reduce((s, g) => s + (g.dtw ?? 0), 0);
  const picks = gs.filter((g) => g.pick), graded = picks.filter((g) => wl(g) !== "T"), hits = graded.filter((g) => (g.pick === t) === (wl(g) === "W"));
  const futG = (W.games || []).filter((g) => g.home === t || g.away === t);
  mount(`<p class="crumb"><a href="/nfl/teams/">Teams</a> · <a href="/nfl/standings/">Standings</a></p>
    <div class="teamhead">${lg(t, "lg huge")}<div><p class="kick">${esc(T.div)}</p><h1 style="color:${c}">${esc(fullName(T.place, T.name))}</h1>
      <p class="lines">${r.w}-${r.l}${r.t ? "-" + r.t : ""} · ${ord(r.divrank)} in the ${esc(T.div)}${r.seed ? ` · ${ord(r.seed)} seed today` : ""} · points ${Math.round(r.pf)}-${Math.round(r.pa)} · streak ${esc(r.streak)}</p></div></div>
    <div class="figs"><div><b style="color:${c}">${pc(r.odds.playoffs)}</b><span>Make the playoffs</span></div><div><b style="color:${c}">${pc(r.odds.division)}</b><span>Win the division</span></div><div><b style="color:${c}">${pc(r.odds.sb)}</b><span>Win the Super Bowl</span></div>
      <div><b style="color:${c}">${ord(rankOf(t))}</b><span>House power rating (${sgn(SN.rating.now[t], 1)} points against an average team)</span></div><div><b style="color:${c}">${r.w} / ${f1(dw)}</b><span>Wins, and wins the play deserved</span></div></div>
    ${toc([["t-num", "The numbers"], ["t-rate", "Power rating"], ["t-epa", "Game by game"], ["t-dtw", "Results vs play"], ["t-picks", "The model's picks"], ["t-log", "Game log"], ["t-next", "Rest of the season"]])}
    ${section("t-num", "The numbers", `Season value and league rank, the last ${LAST} games with their rank and trend (▲ better lately), and the last ${SPARK_N} games one by one.`, `<div id="mtab"></div><p class="lines">Units by league rank, season then last ${LAST}: offense ${ord(T.units.off)} → ${ord(T.units.off4)}, defense ${ord(T.units.deff)} → ${ord(T.units.def4)}, special teams ${ord(T.units.st)} → ${ord(T.units.st4)}.</p>`)}
    ${section("t-rate", "Power rating, week by week", "Points better than an average team on a neutral field (left) and rank among all 32 (right). Pick lines on the rank chart to compare.", `<div class="two"><div class="svgbox" id="rate"></div><div class="svgbox" id="bump"></div></div>`)}
    ${section("t-epa", "Offense and defense, game by game", `EPA per play each game (dots) and the rolling ${LAST}-game average (line). For defense, lower is better.`, `<div class="two"><div><h3>Offense</h3><div class="svgbox" id="eo"></div></div><div><h3>Defense, EPA allowed</h3><div class="svgbox" id="ed"></div></div></div>`)}
    ${section("t-dtw", "Did the result match the play?", "Deserve to win for every game: the share of replays each team won. Filled = won.", `<div class="svgbox" id="dtw"></div><div class="two"><div><h3>Won while deserving to lose</h3>${glist(stole)}</div><div><h3>Lost while deserving to win</h3>${glist(robbed)}</div></div>
      <p class="lines">Wins expected from points scored and allowed: ${f1(r.xw)}. Actual wins: ${r.w} (${sgn(r.luck, 1)}).</p>`)}
    ${section("t-picks", "The model in their games", picks.length ? `${hits.length} of ${graded.length} right${graded.length < picks.length ? ", ties not graded" : ""}. ${btWeeks()}` : "", `<div id="pk"></div>`)}
    ${section("t-log", "Every game", "Sort any column.", `<div id="log"></div>`)}
    ${section("t-next", "Rest of the season", "Remaining games. For this week's game, the season odds with a win and with a loss.", `<div class="scroll"><table><tbody>${T.schedule.map((g) => { const f = futG.find((x) => x.game_id === g.gid); const sw = f && f.swing && f.swing[t]; return `<tr><td class="l">${esc(weekLabel(g.week))}</td><td class="l">${esc(fmtDate(g.date, { weekday: "short", month: "short", day: "numeric" }))}</td><td class="l">${g.home ? "vs" : "at"} ${lg(g.opp)} <a href="${href.team(g.opp)}">${esc(nick(g.opp))}</a></td><td>${f ? `Modeled winner <b style="color:${inkOf(f.fav)}">${esc(nick(f.fav))} ${pc(Math.max(f.p_home, 1 - f.p_home))}</b>` : ""}</td><td>${sw ? `Playoffs ${pc(sw.playoffs[0])} with a win, ${pc(sw.playoffs[1])} with a loss` : ""}</td></tr>`; }).join("") || '<tr><td class="l">Season complete.</td></tr>'}</tbody></table></div>`)}
    ${note("EPA, win probability and deserve-to-win are house models on nflverse play-by-play. Power rating: house ratings updated each week. Odds: 10,000 simulations of the remaining schedule. <a href=\"/nfl/models/\">NFL models</a>.")}`);
  const rows = Object.keys(ML).filter((k) => M[k]).map((k) => ({ k, lab: ML[k].label, m: M[k] }));
  table($("#mtab"), [{ k: "lab", label: "Stat", cls: "l", fmt: (x) => esc(x.lab), sort: (x) => x.lab },
    { k: "v", label: "Season", fmt: (x) => `<b>${esc(mk(x.k, x.m.v))}</b>`, sort: (x) => x.m.v }, { k: "rank", label: "Rank", fmt: (x) => ord(x.m.rank), sort: (x) => -x.m.rank },
    { k: "l4", label: `Last ${LAST}`, fmt: (x) => `${esc(mk(x.k, x.m.l4))} <span class="rk">${ord(x.m.rank4)}</span> ${arrow(x.m.trend)}`, sort: (x) => -x.m.rank4 },
    { k: "sp", label: `Last ${SPARK_N} games`, nosort: true, fmt: (x) => (perGame[x.k] ? spark(gs.slice(-SPARK_N).map(perGame[x.k]), c, { ref: /epa/.test(x.k) ? 0 : null }) : "") }], rows, { caption: "Season numbers" });
  lines($("#rate"), { series: [{ name: T.name, color: c, pts: T.rating.map(([w, v]) => [w, v]), dots: true }], ref: 0, yfmt: (v) => sgn(v, 0), label: "Power rating by week", xmin: 1, xticks: WKT });
  const names = Object.fromEntries(Object.keys(SN.teams).map((k) => [k, SN.teams[k].name])), cols = Object.fromEntries(Object.keys(SN.teams).map((k) => [k, SN.teams[k].ink]));
  bump($("#bump"), { series: Object.fromEntries(Object.entries(SN.rank_hist).map(([k, v]) => [k, v.map(([w, , rk]) => [String(w).padStart(2, "0"), rk])])), colors: cols, names, n: 32, xlabels: (x) => "Wk " + +x, focus: [t], label: "Power rating rank by week" });
  const ep = (k) => [{ name: "", color: mix(c, 0.45), pts: gs.map((g) => [g.week, g[k], `<b>Week ${g.week} ${g.home ? "vs" : "at"} ${esc(g.opp)}</b><br>${g.pf}-${g.pa} · ${sgn(g[k], 2)} EPA per play`]), dots: true, width: 0.01 },
    { name: `Last ${LAST}`, color: c, pts: gs.map((g, i) => [g.week, mean(gs.slice(Math.max(0, i - LAST + 1), i + 1).map((x) => x[k]))]) }];
  lines($("#eo"), { series: ep("off"), ref: 0, yfmt: (v) => sgn(v, 2), label: "Offense EPA per play by game", xmin: 1, xticks: WKT });
  lines($("#ed"), { series: ep("deff"), ref: 0, yfmt: (v) => sgn(v, 2), label: "Defense EPA allowed per play by game", xmin: 1, xticks: WKT });
  lines($("#dtw"), { series: [{ name: "", color: c, width: 1.2, opacity: 0.5, pts: gs.map((g) => [g.week, g.dtw != null ? 100 * g.dtw : null, `<b>Week ${g.week} ${g.home ? "vs" : "at"} ${esc(g.opp)}</b><br>${wl(g)} ${g.pf}-${g.pa}<br>Deserve to win ${pc(g.dtw)}`, wl(g) === "W" ? c : PAPER]), dots: true, r: 5 }], ref: 50, ymin: 0, ymax: 100, yfmt: (v) => Math.round(v) + "%", label: "Deserve to win by game", endLabels: false, xmin: 1, xticks: WKT });
  $$("#dtw circle").forEach((x) => x.setAttribute("stroke", c));
  const recaps = new Set(Object.values(IX.games).flat().filter((g) => g.recap).map((g) => g.id));
  table($("#pk"), [{ k: "week", label: "Wk", cls: "l" }, { k: "opp", label: "Game", cls: "l", fmt: (g) => `${g.home ? "vs" : "at"} ${esc(nick(g.opp))}` }, { k: "pick", label: "Model's pick", fmt: (g) => `<b style="color:${inkOf(g.pick)}">${esc(nick(g.pick))}</b>${replayed(g.gid) ? ' <span class="sub">backtest</span>' : ""}` },
    { k: "line", label: "Fine Print line", fmt: (g) => favTxt(g.pick, g.line), sort: (g) => Math.abs(g.line) }, { k: "market", label: "Market", fmt: (g) => mktTxt(g.home ? { home: t, away: g.opp } : { home: g.opp, away: t }, g.market), sort: (g) => g.market },
    { k: "res", label: "Result", fmt: (g) => `${wl(g)} ${g.pf}-${g.pa} ${wl(g) === "T" ? "(not graded)" : (g.pick === t) === (wl(g) === "W") ? "(right)" : "(missed)"}`, sort: (g) => g.pf - g.pa }, { k: "sp", label: "Score pick", fmt: (g) => spTxt(g.score_pick) || "\u2013" }, { k: "ats", label: "Spread", fmt: (g) => atsTxt(g.ats) || "\u2013" }], picks, { caption: "Picks" });
  table($("#log"), [{ k: "week", label: "Wk", cls: "l", fmt: (g) => (recaps.has(g.gid) ? `<a href="${href.game(g.gid)}">${g.week}</a>` : g.week) }, { k: "opp", label: "Opponent", cls: "l", fmt: (g) => `${g.home ? "vs" : "at"} ${esc(nick(g.opp))}` },
    { k: "res", label: "Result", fmt: (g) => `<b>${wl(g)}</b> ${g.pf}-${g.pa}`, sort: (g) => g.pf - g.pa }, { k: "off", label: "Off EPA", fmt: (g) => sgn(g.off, 2) }, { k: "deff", label: "Def EPA", fmt: (g) => sgn(g.deff, 2) },
    { k: "sr", label: "Success", fmt: (g) => pc(g.sr) }, { k: "dtw", label: "Deserved", fmt: (g) => pc(g.dtw) }, { k: "qb", label: "QB", cls: "l", fmt: (g) => esc(g.qb || "") }], [...gs].reverse(), { caption: "Game log" });
}
const glist = (arr) => (arr.length ? `<div class="scroll"><table><tbody>${arr.map((g) => `<tr><td class="l">Week ${g.week}</td><td class="l">${g.home ? "vs" : "at"} ${esc(nick(g.opp))}</td><td>${g.pf}-${g.pa}</td><td>${pc(g.dtw)}</td></tr>`).join("")}</tbody></table></div>` : `<p class="sub">None.</p>`);

/* ================= STANDINGS ================= */
async function standings() {
  await loadBase();
  const W = await latestWeek();
  const st = { view: "div" };
  const prevW = await tryGet(S, `weeks/${Math.min(...IX.odds_weeks)}.json`);
  const draw = () => {
    const divs = [...new Set(W.teams.map((r) => r.div))].sort();
    const seeds = (conf) => W.teams.filter((r) => r.conf === conf && r.seed).sort((x, y) => x.seed - y.seed);
    mount(`<p class="kick">NFL · Standings</p><h1>Standings and odds</h1><p class="dek">Through week ${W.through}. Odds come from 10,000 simulations of every remaining game with house ratings.</p>
      <div class="ctl">${seg("view", [["div", "Divisions"], ["pic", "Playoff picture"]], st.view, "View")}</div>
      ${st.view === "div" ? ["AFC", "NFC"].map((c) => `<h2 class="conf">${c}</h2>${divs.filter((d) => d.startsWith(c)).map((d) => `<section class="blk"><div class="bh"><h3>${esc(d)}</h3></div><div class="stab" data-d="${esc(d)}"></div></section>`).join("")}`).join("")
        : ["AFC", "NFC"].map((c) => `<section class="blk"><div class="bh"><h2>${c} playoff picture</h2><p>Seeds if the season ended today</p></div><div class="stab" data-c="${c}"></div></section>`).join("")}
      ${section("s-odds", "How the odds moved", `Playoff chances after every week. Teams that moved 10 points or more are in color.`, `<div class="two"><div><h3>AFC</h3><div class="svgbox" id="oA"></div></div><div><h3>NFC</h3><div class="svgbox" id="oN"></div></div></div>`)}
      ${section("s-luck", "Record against the points", "Wins against the wins expected from points scored and allowed. Above the line: winning more close games than the scoring suggests.", `<div class="svgbox" id="luck"></div>`)}
      ${section("s-rank", "Power rating rank, all season", "The top three after the latest week are in color. Pick any line, or tab to it and press Enter, to add a team.", `<div class="svgbox" id="bump"></div>`)}
      ${note("Odds and seeds come from <a href=\"/nfl/models/season-simulation/\">our season simulation</a>.")}`);
    const cols = [{ k: "team", label: "Team", cls: "l", fmt: (r) => `<span class="tw">${lg(r.team)}<a href="${href.team(r.team)}" style="color:${inkOf(r.team)};font-weight:700">${esc(r.name)}</a></span>`, sort: (r) => r.name },
      ...(st.view === "pic" ? [{ k: "seed", label: "Seed", fmt: (r) => `<b>${r.seed}</b>` }] : []),
      { k: "w", label: "W-L", fmt: (r) => `${r.w}-${r.l}${r.t ? "-" + r.t : ""}` }, { k: "pf", label: "PF", fmt: (r) => Math.round(r.pf) }, { k: "pa", label: "PA", fmt: (r) => Math.round(r.pa) }, { k: "diff", label: "Diff", fmt: (r) => sgn(r.diff, 0) },
      { k: "xw", label: "Exp. wins", fmt: (r) => f1(r.xw), title: "Wins expected from points scored and allowed" }, { k: "streak", label: "Strk" },
      { k: "proj", label: "Proj.", fmt: (r) => `${r.odds.proj_w}-${r.odds.proj_l}`, sort: (r) => r.odds.proj_mean, title: "Average simulated wins, rounded" },
      { k: "po", label: "Playoffs", fmt: (r) => `<b>${pc(r.odds.playoffs)}</b>`, sort: (r) => r.odds.playoffs }, { k: "dv", label: "Division", fmt: (r) => pc(r.odds.division), sort: (r) => r.odds.division },
      { k: "s1", label: "Top seed", fmt: (r) => pc(r.odds.seed1), sort: (r) => r.odds.seed1 }, { k: "cf", label: "Conference", fmt: (r) => pc(r.odds.conf), sort: (r) => r.odds.conf }, { k: "sb", label: "Super Bowl", fmt: (r) => pc(r.odds.sb), sort: (r) => r.odds.sb }];
    $$(".stab").forEach((box) => { const rows = box.dataset.d ? W.teams.filter((r) => r.div === box.dataset.d).sort((x, y) => x.divrank - y.divrank) : seeds(box.dataset.c).concat(W.teams.filter((r) => r.conf === box.dataset.c && !r.seed).sort((x, y) => y.odds.playoffs - x.odds.playoffs).slice(0, 4));
      table(box, cols, rows, { rowAttr: (r) => (st.view === "pic" && !r.seed ? 'class="out"' : ""), caption: box.dataset.d || box.dataset.c }); });
    // odds over weeks
    const OW = IX.odds_weeks.filter((k) => k <= (IX.next_week || 99));
    Promise.all(OW.map((w) => get(S, `weeks/${w}.json`))).then((WS) => {
      for (const [conf, sel] of [["AFC", "#oA"], ["NFC", "#oN"]]) {
        const tms = W.teams.filter((r) => r.conf === conf).map((r) => r.team);
        const ser = tms.map((k) => { const pts = WS.map((x) => { const r = x.teams.find((q) => q.team === k); return [x.through, r ? 100 * r.odds.playoffs : null]; }); const mv = Math.abs(pts[pts.length - 1][1] - pts[0][1]) >= 10; return { name: mv ? nick(k) : "", label: `${nick(k)} ${pc(pts[pts.length - 1][1] / 100)}`, color: mv ? inkOf(k) : HAIR, width: mv ? 2.6 : 1.2, pts, dots: mv }; }).sort((x, y) => (x.name ? 1 : 0) - (y.name ? 1 : 0));
        lines($(sel), { series: ser, ymin: 0, ymax: 100, yfmt: (v) => Math.round(v) + "%", label: `${conf} playoff odds by week`, xmin: WS[0].through, xmax: WS[WS.length - 1].through, xticks: WS.map((x) => [x.through, "Wk " + x.through]) });
      }
    });
    scatter($("#luck"), { pts: W.teams.map((r) => ({ x: r.xw, y: r.w + r.t / 2, team: r.team, color: inkOf(r.team), hl: Math.abs(r.luck) >= 1.5, label: r.name, tip: `<b>${esc(fullName(r.loc, r.name))}</b><br>${r.w} wins, ${f1(r.xw)} expected (${sgn(r.luck, 1)})` })), xlab: "Wins expected from points →", ylab: "↑ Actual wins", diag: true, sport: S, label: "Actual wins against expected wins" });
    bump($("#bump"), { series: Object.fromEntries(Object.entries(SN.rank_hist).map(([k, v]) => [k, v.map(([w, , rk]) => [String(w).padStart(2, "0"), rk])])), colors: Object.fromEntries(Object.keys(SN.teams).map((k) => [k, SN.teams[k].ink])), names: Object.fromEntries(Object.keys(SN.teams).map((k) => [k, SN.teams[k].name])), n: 32, top: 3, xlabels: (x) => "Wk " + +x, label: "Power rating rank by week" });
    bindSeg("view", (v) => { st.view = v; draw(); });
  };
  draw();
}

export const views = { today, previews, games, teams, standings };
