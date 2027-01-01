/* NHL section: today, previews, game pages, teams, standings. Data: /data/nhl/ (site/scripts/build_live.py). */
import {
  $, $$, esc, ord, pc, pct1, f1, f2, sgn, plural, fmtDate, longDate, etTime, addDays, qs, mean, get, tryGet, logo, INK, MUT, HAIR, ACC, PAPER, mix,
  el, txt, responsive, svgIn, path, hoverable, arrow, spark, statCell, toc, seg, section, note, table, wpChart, stepAtGoals, lines, bump, scatter, strip, slope,
  mount, fail, bindSeg, dayStrip, scrollStripToEnd, empty, numGrid,
} from "./core.js";
import { renderGame } from "./nhl-game.js";
import { liveGame, scores } from "./nhl-live.js";
import { follow } from "./live-feed.js";
import { teamExtras, views as deep } from "./nhl-deep.js";

const S = "nhl";
let IX = null;
const ixGame = (id) => IX && Object.values(IX.games || {}).flat().find((g) => String(g.id) === String(id));
const lg = (t, cls) => logo(S, t, cls);
const place = (t) => (IX && IX.teams[t] && IX.teams[t].place) || t;
const nick = (t) => (IX && IX.teams[t] && (IX.teams[t].name || IX.teams[t].place)) || t;
const inkOf = (t, g) => (g && g.ink && g.ink[t]) || (IX && IX.teams[t] && IX.teams[t].ink) || INK;
const tn = (t, g, txt_) => `<b class="tn" style="color:${inkOf(t, g)}">${esc(txt_ ?? place(t))}</b>`;
const href = { game: (id) => `/nhl/games/?id=${id}`, preview: (id) => `/nhl/previews/?id=${id}`, team: (t) => `/nhl/teams/?t=${t}`, day: (d) => `/nhl/?d=${d}` };
const per = (m) => (m < 20 ? "1st" : m < 40 ? "2nd" : m < 60 ? "3rd" : "OT");
const clk = (m) => { const p = m >= 60 && m < 60.001 ? 2 : Math.min(3, Math.floor(m / 20)); const r = m - p * 20; const mm = Math.floor(r), ss = Math.round((r - mm) * 60); return `${p < 3 ? ["1st", "2nd", "3rd"][p] : "OT"} ${mm}:${String(ss === 60 ? 59 : ss).padStart(2, "0")}`; };
/** Whose lineup the pregame number used. A finished game is rebuilt the next day with the skaters and goalies who played. Before a game,
    from Jan 1 2027, the model takes out skaters newly listed out or suspended (`taken_out`, PR 416) or off the NHL roster (`off_roster`, PR 425);
    before that it used last game's skaters, unless the desk updated a team's for one game (`lineup_updated`). */
export const skatersNote = (P, name, final) => {
  if (final) { const q = P.posted_home, f = q >= 0.5 ? P.home : P.away;
    return `This page was rebuilt after the game with the skaters and goalies who played, so its win chance can differ from the one we posted that day${q != null ? `, which was ${name(f)} ${pc(Math.max(q, 1 - q))}` : ""}.`; }
  if (P.taken_out && P.date >= "2027-01-01") {
    const list = (o) => Object.entries(o || {}).filter(([, n]) => n.length).map(([t, n]) => `${n.join(", ")} (${name(t)})`).join("; ");
    const out = list(P.taken_out), off = list(P.off_roster);
    return `Skaters are taken from each team's last game, minus anyone since listed out, suspended or off the roster.${out ? ` Listed out or suspended: ${out}.` : ""}${off ? ` No longer on the roster: ${off}.` : ""}`;
  }
  const up = P.lineup_updated || [];
  return up.length ? `Skaters are taken from each team's last game, except for the ${up.map(name).join(" and ")}, updated for this game's lineup news.`
    : "Skaters are taken from each team's last game, so a player ruled out since then is still counted as playing.";
};
const STR = { "5v5": "5-on-5", PP: "power play", PK: "short-handed", EN: "empty net", EA: "extra attacker", "4v4": "4-on-4" };
const METRICS = [
  ["gf", "Goals for per game", f2], ["ga", "Goals against per game", f2], ["xg5", "5-on-5 xG share %", f1], ["cf5", "5-on-5 shot share %", f1],
  ["gf5", "5-on-5 goal share %", f1], ["xf", "xG created per game", f2], ["xa", "xG allowed per game", f2], ["sf", "Shots on goal per game", f1],
  ["sa", "Shots allowed per game", f1], ["pp", "Power play %", f1], ["pk", "Penalty kill %", f1], ["shp", "Shooting %", f1], ["svp", "Save %", f1],
  ["gsax", "Goals saved above expected", (v) => sgn(v, 1)], ["dtw", "Average deserve-to-win %", f1],
];
/** One value per game for the sparklines (same definition as the season number). */
const perGame = {
  gf: (g) => g.gf, ga: (g) => g.ga, xf: (g) => g.xf, xa: (g) => g.xa, sf: (g) => g.sf, sa: (g) => g.sa,
  xg5: (g) => (g.xf5 != null && g.xf5 + g.xa5 > 0 ? 100 * g.xf5 / (g.xf5 + g.xa5) : null), cf5: (g) => (g.cf5 != null ? 100 * g.cf5 / Math.max(1, g.cf5 + g.ca5) : null),
  gf5: (g) => (g.gf5 != null && g.gf5 + g.ga5 > 0 ? 100 * g.gf5 / (g.gf5 + g.ga5) : null), pp: (g) => (g.ppo ? 100 * g.ppg / g.ppo : null),
  pk: (g) => (g.pko ? 100 - 100 * g.ppga / g.pko : null), shp: (g) => (g.sf ? 100 * g.gf / g.sf : null), svp: (g) => (g.sa ? 100 - 100 * g.ga / g.sa : null),
  gsax: (g) => (g.goalies ? g.goalies.reduce((s, q) => s + q[1], 0) : null), dtw: (g) => (g.dtw != null ? 100 * g.dtw : null),
};
const REF = { xg5: 50, cf5: 50, gf5: 50, dtw: 50, gsax: 0 };
const teamFile = (t) => get(S, `teams/${t}.json`);
const rolling = (arr, n) => arr.map((_, i) => { const w = arr.slice(Math.max(0, i - n + 1), i + 1).filter((x) => x != null); return w.length >= Math.min(n, 3) ? mean(w) : null; });

/* ================= TODAY ================= */
function card(g) {
  const ca = inkOf(g.away, g), ch = inkOf(g.home, g);
  if (!g.final) {
    const f = g.pick_home != null ? (g.pick_home >= 0.5 ? g.home : g.away) : null;
    return `<a class="card" href="${g.preview ? href.preview(g.id) : LIVE_ON && IX && g.date === IX.today ? href.game(g.id) : href.team(g.home)}"><div class="lg2"><span>${esc(etTime(g.start))}</span><span>${g.preview ? "PREVIEW" : "UPCOMING"}</span></div>
      <div class="tr">${lg(g.away)}${tn(g.away, g)}<span></span></div><div class="tr">${lg(g.home)}${tn(g.home, g)}<span></span></div>
      ${f ? `<p>Modeled winner: <b style="color:${inkOf(f, g)}">${esc(place(f))} ${pc(Math.max(g.pick_home, 1 - g.pick_home))}</b></p>` : ""}</a>`;
  }
  const hw = g.hs > g.as_;
  const dW = g.dtw_home != null ? (g.dtw_home >= 0.5 ? g.home : g.away) : null;
  const pW = g.pre_home != null ? (g.pre_home >= 0.5 ? g.home : g.away) : null;
  return `<a class="card" href="${g.recap ? href.game(g.id) : href.team(g.home)}"><div class="lg2"><span>${esc(etTime(g.start))}</span><span>FINAL${g.dec !== "REG" ? " / " + esc(g.dec) : ""}${g.recap ? "" : " · results only"}</span></div>
    <div class="tr${hw ? " lose" : ""}">${lg(g.away)}${tn(g.away, g)}<span class="sc">${g.as_}</span></div>
    <div class="tr${hw ? "" : " lose"}">${lg(g.home)}${tn(g.home, g)}<span class="sc">${g.hs}</span></div>
    <div class="meta">${g.xg && g.xg[g.away] != null ? `<span>xG <b>${f2(g.xg[g.away])}</b>-<b>${f2(g.xg[g.home])}</b></span>` : ""}
    ${dW ? `<span>Deserved: <b style="color:${inkOf(dW, g)}">${esc(place(dW))} ${pc(Math.max(g.dtw_home, 1 - g.dtw_home))}</b></span>` : ""}
    ${pW ? `<span>Pregame: <b style="color:${inkOf(pW, g)}">${esc(place(pW))} ${pc(Math.max(g.pre_home, 1 - g.pre_home))}</b></span>` : ""}</div>
    ${g.verdict ? `<p>${esc(g.verdict)}</p>` : ""}</a>`;
}
/* Live scores: the NHL's score feed, through our own relay (site/lib/live.js), which answers only signed-in visitors.
   LIVE_ON is the one switch for live numbers on the NHL pages. When a read fails, the page keeps the last scores it had, or
   those from the morning build, and says when that was. */
/* Live numbers show only at the private address (pages.dev, behind the site's lock) and on a developer's machine. The public address
   leaves them out until the NHL allows it or we license a feed; the relay refuses unsigned visitors there as well (site/lib/live.js). */
const LIVE_ON = /(^|\.)fineprintsports\.pages\.dev$|^localhost$|^127\.0\.0\.1$/.test(location.hostname);
let LIVE = null, liveAt = null, liveMiss = false;
const liveOf = (g) => (LIVE && !g.final ? LIVE.get(String(g.id)) : null);
const started = (L) => L && L.st.state !== "pre";
function liveCard(g, L) {
  const s = L.st, as = L.awayTeam && L.awayTeam.score, hs = L.homeTeam && L.homeTeam.score, off = s.state === "off";
  const lead = hs > as ? "home" : as > hs ? "away" : null, on = s.state === "live" || s.state === "shootout";
  return `<a class="card" href="${href.game(g.id)}"><div class="lg2"><span>${esc(etTime(g.start))}</span><span>${on ? "LIVE · " : ""}${esc(s.state === "final" ? s.text.toUpperCase() : s.text)}</span></div>
    <div class="tr${lead === "home" ? " lose" : ""}">${lg(g.away)}${tn(g.away, g)}<span class="sc">${off ? "" : as ?? ""}</span></div>
    <div class="tr${lead === "away" ? " lose" : ""}">${lg(g.home)}${tn(g.home, g)}<span class="sc">${off ? "" : hs ?? ""}</span></div>
    <div class="meta">${!off && L.awayTeam && L.awayTeam.sog != null ? `<span>Shots <b>${L.awayTeam.sog}</b>-<b>${L.homeTeam.sog}</b></span>` : ""}
    ${g.pick_home != null ? `<span>Pregame pick: <b style="color:${inkOf(g.pick_home >= 0.5 ? g.home : g.away, g)}">${esc(place(g.pick_home >= 0.5 ? g.home : g.away))} ${pc(Math.max(g.pick_home, 1 - g.pick_home))}</b></span>` : ""}</div>
    ${off ? "" : `<p>${s.state === "final" ? "Final numbers, shot by shot" : "Follow it shot by shot"}</p>`}</a>`;
}
const cardNow = (g) => { const L = liveOf(g); return started(L) ? liveCard(g, L) : card(g); };
const asOf = (iso) => new Date(iso).toLocaleString("en-US", { weekday: "short", hour: "numeric", minute: "2-digit", timeZone: "America/New_York" }) + " ET";

async function today() {
  IX = await get(S, "index.json");
  const days = IX.days;
  let d = qs("d"); if (!days.includes(d)) d = days.includes(IX.today) ? IX.today : days[days.length - 1];
  const st = { sort: "time" };
  const noteText = () => (LIVE ? `Live scores from the NHL, as of ${asOf(liveAt)}${liveMiss ? ". The last read failed, so these may be behind" : ". They refresh every minute while games are on"}.`
    : IX.built ? `Scores as of the last site build, ${asOf(IX.built)}.${liveMiss ? " Live scores aren't loading right now." : ""}` : "Scores as of the last site build.");
  const draw = () => {
    const gs = [...(IX.games[d] || [])];
    const up = (g) => (g.final ? (g.hs > g.as_ ? 1 - g.pre_home : g.pre_home) : -1);
    const close = (g) => (g.final && g.dtw_home != null ? Math.abs(g.dtw_home - 0.5) : 9);
    if (st.sort === "upset") gs.sort((a, b) => up(b) - up(a)); else if (st.sort === "close") gs.sort((a, b) => close(a) - close(b));
    const fin = gs.filter((g) => g.final), ups = gs.filter((g) => !g.final);
    const big = fin.filter((g) => g.pre_home != null).sort((a, b) => up(b) - up(a))[0];
    const recent = days.slice(-21);
    mount(`<p class="kick">NHL · ${d === IX.today ? "Today" : "Scores"}</p><h1>${esc(longDate(d))}</h1>
      ${ups.length ? `<p class="dek">${plural(ups.length, "game")} ${d === IX.today ? "tonight" : "listed"}. Each preview has the modeled winner, every simulated final, both goalies and where each team ranks.</p>` : ""}
      ${big && up(big) >= 0.55 ? `<p class="dek">Biggest surprise: ${tn(big.hs > big.as_ ? big.home : big.away, big)} won after a ${pc(up(big) === 1 - big.pre_home ? big.pre_home : 1 - big.pre_home)} pregame chance.</p>` : ""}
      ${dayStrip(recent, d, href.day, (x) => `${(IX.games[x] || []).length} games`)}
      <div class="ctl">${seg("sort", [["time", "By start"], ["upset", "Biggest upsets"], ["close", "Closest on merit"]], st.sort, "Order")}
        <label class="pick">Any date <input type="date" id="dpick" min="${days[0]}" max="${days[days.length - 1]}" value="${d}"></label></div>
      ${d === IX.today && gs.length ? `<p class="sub" id="liveNote">${esc(noteText())}</p>` : ""}
      <div class="cards" id="daycards">${gs.map((g) => `<div class="cardbox" data-g="${g.id}">${cardNow(g)}</div>`).join("") || empty("No NHL games this day.")}</div>
      ${note("Deserved: each team's chance to win if every unblocked shot were replayed with league-average finishing and goaltending. Pregame: the house model's win chance that morning. Full game pages exist for the most recent two weeks; earlier dates show results and the season numbers.")}`);
    scrollStripToEnd();
    bindSeg("sort", (v) => { st.sort = v; draw(); });
    $("#dpick").addEventListener("change", (e) => { if (days.includes(e.target.value)) location.href = href.day(e.target.value); });
  };
  draw();
  const open = () => (IX.games[d] || []).filter((g) => !g.final);
  if (!LIVE_ON || d !== IX.today || !open().length) return;
  let miss = 0;
  follow(async () => {
    const first = Math.min(...open().map((g) => Date.parse(g.start))) - Date.now();
    if (first > 15 * 60e3) return Math.min(first - 10 * 60e3, 30 * 60e3);      // nothing to read until puck drop is near
    try { const r = await scores(d); LIVE = r.games; liveAt = r.at; miss = 0; } catch (e) { console.warn("live scores not read:", e.message); miss += 1; }
    liveMiss = miss > 0;
    open().forEach((g) => { const old = document.querySelector(`#daycards [data-g="${g.id}"]`), next = cardNow(g); if (old && old._html !== next) { old.innerHTML = next; old._html = next; } });
    $("#liveNote").textContent = noteText();
    if (miss) return Math.min(60e3 * 2 ** (miss - 1), 600e3);
    return open().some((g) => { const L = liveOf(g); return !L || !["final", "off"].includes(L.st.state); }) ? 60e3 : 0;
  });
}

/* ================= PREVIEWS ================= */
async function previews() {
  IX = await get(S, "index.json");
  const id = qs("id");
  if (id) return previewPage(id);
  const withP = IX.days.filter((d) => (IX.games[d] || []).some((g) => g.preview)).reverse();
  mount(`<p class="kick">NHL · Previews</p><h1>Game previews</h1><p class="dek">Built each morning from games played before that day: the modeled winner, the full grid of simulated finals, goalies, matchups by league rank and the little things.</p>
    ${withP.map((d) => `<section class="blk"><div class="bh"><h2>${esc(longDate(d))}</h2><p>${d === IX.today ? "Today" : "As of that morning"}</p></div><div class="cards">${IX.games[d].filter((g) => g.preview).map(card).join("")}</div></section>`).join("") || empty("No previews built yet.")}`);
}

async function previewPage(id, { inLive = false } = {}) {
  const P = await get(S, `previews/${id}.json`);
  const G = (!IX || ixGame(id)?.recap) ? await tryGet(S, `games/${id}.json`) : null;
  const a = P.away, h = P.home, A = P.teams[a], H = P.teams[h], ca = P.ink[a], ch = P.ink[h];
  const [TA, TH] = await Promise.all([teamFile(a), teamFile(h)]);
  const cut = (T) => T.games.filter((g) => g.date < P.date);
  const ga = cut(TA), gh = cut(TH);
  const fav = P.sim.home_win >= 0.5 ? h : a, favP = Math.max(P.sim.home_win, 1 - P.sim.home_win);
  const top = [...P.grid].sort((x, y) => y[2] - x[2])[0];
  const one = P.grid.reduce((s, [hg, ag, p]) => s + (Math.abs(hg - ag) === 1 ? p : 0), 0);
  const nm = (t) => P.teams[t].name;
  const met = [["gf", "Goals for per game"], ["ga", "Goals against per game"], ["xg5", "5-on-5 xG share"], ["hq5", "5-on-5 high-quality shot share"], ["gf5", "5-on-5 goal share"], ["xf", "xG created per game"], ["xa", "xG allowed per game"], ["pp", "Power play %"], ["pk", "Penalty kill %"], ["gsax", "Goals saved above expected"]];
  const fmtM = (k, v) => (v == null ? "-" : k === "gsax" ? sgn(v, 1) : ["gf", "ga", "xf", "xa"].includes(k) ? f2(v) : f1(v));
  const sp = (gs, k, c) => (perGame[k] ? spark(gs.slice(-10).map(perGame[k]), c, { ref: REF[k] ?? null }) : "");
  const mrow = ([k, lab]) => {
    const x = A.metrics[k], y = H.metrics[k]; if (!x || !y) return "";
    const better = (x.rank < y.rank) ? a : y.rank < x.rank ? h : null;
    return `<tr><td class="l">${esc(lab)}</td>
      <td><b style="${better === a ? `color:${ca}` : ""}">${esc(fmtM(k, x.season))}</b> <span class="rk">${ord(x.rank)}</span></td><td class="l10">${esc(fmtM(k, x.last10))} ${arrow(x.trend)}</td><td>${sp(ga, k, ca)}</td>
      <td><b style="${better === h ? `color:${ch}` : ""}">${esc(fmtM(k, y.season))}</b> <span class="rk">${ord(y.rank)}</span></td><td class="l10">${esc(fmtM(k, y.last10))} ${arrow(y.trend)}</td><td>${sp(gh, k, ch)}</td></tr>`;
  };
  const gl = (t, g, c) => g ? `<div class="goalie"><div>${tn(t, P, g.name)}<br><span class="sub">${esc(nm(t))} · ${esc(g.status)}</span></div><div class="v" style="color:${c}">${sgn(g.gsax, 1)}</div>
    <p>Goals saved above expected this season, ${g.rank ? ord(g.rank) + " of " + g.of + " goalies" : "too few games to rank"}. Save percentage ${String((+g.sv).toFixed(3)).replace(/^0/, "")} in ${g.gp} games. Last 10 games: ${sgn(g.last10_gsax, 1)}.</p></div>` : "";
  const LT = Object.keys(A.little || {});
  const lt = LT.map((k) => `<tr><td class="l">${esc(A.little[k].label)}</td><td>${esc(A.little[k].disp)} <span class="rk">${ord(A.little[k].rank)}</span></td><td>${esc(H.little[k].disp)} <span class="rk">${ord(H.little[k].rank)}</span></td></tr>`).join("");
  const h2h = P.h2h.slice().reverse().slice(0, 8).map((g) => `<tr><td class="l">${esc(String(g.season).slice(0, 4))}-${esc(String(g.season).slice(6))}</td><td class="l">${esc(g.away)} at ${esc(g.home)}</td><td>${g.ag}-${g.hg}${g.decision !== "REG" ? " " + esc(g.decision) : ""}</td><td class="l"><b>${esc(g.winner)}</b></td></tr>`).join("");
  const form = (t) => t.recent.map((g) => `<span class="${g.result === "W" ? "W" : ""}" title="${esc(g.date)} ${g.home ? "vs" : "at"} ${esc(g.opp)} ${g.gf}-${g.ga}">${g.result}</span>`).join("");
  const sc = G ? G.score : null;
  // score grid: home goals down the side, away across; numbers in the winner's color, graded by how often (no fills)
  const M = {}; P.grid.forEach(([hg, ag, p]) => (M[hg + "-" + ag] = p));
  const mx = Math.max(...P.grid.map((g) => g[2]));
  const N = 7;
  const gridHTML = `<div class="scroll"><table class="numgrid sgrid"><caption class="sr-only">Share of 10,000 simulated games ending in each final score</caption><thead><tr><th class="l"><span style="color:${ch}">${esc(nm(h))}</span> \\ <span style="color:${ca}">${esc(nm(a))}</span></th>${Array.from({ length: N }, (_, i) => `<th style="color:${ca}">${i}</th>`).join("")}</tr></thead><tbody>
    ${Array.from({ length: N }, (_, hg) => `<tr><th style="color:${ch}">${hg}</th>${Array.from({ length: N }, (_, ag) => { const p = M[hg + "-" + ag] || 0; const c = hg > ag ? ch : ag > hg ? ca : MUT; const isTop = top[0] === hg && top[1] === ag, isAct = sc && sc[h] === hg && sc[a] === ag;
      return `<td><button type="button" class="gc${isTop ? " box" : ""}${isAct ? " act" : ""}" data-c="${hg}-${ag}" style="color:${p ? mix(c, 0.45 + 0.55 * Math.sqrt(p / mx)) : HAIR}" aria-label="${esc(nm(h))} ${hg}, ${esc(nm(a))} ${ag}: ${p ? (p * 100).toFixed(1) + "% of simulations" : "never"}">${p >= 0.0005 ? (p * 100).toFixed(1) : "·"}</button></td>`; }).join("")}</tr>`).join("")}</tbody></table></div>`;
  mount(`<p class="crumb"><a href="/nhl/previews/">Previews</a> · <a href="${href.day(P.date)}">${esc(longDate(P.date))}</a>${G ? ` · <a href="${href.game(id)}">Game page</a>` : ""}</p>
    ${LIVE_ON && !G && !inLive && IX && ixGame(id) ? `<p class="callout"><a href="${href.game(id)}">Follow this game live</a>, shot by shot, from the opening faceoff.</p>` : ""}
    <p class="kick">${G ? "Preview, from games before that day" : "Preview"} · ${esc(etTime(P.start_utc))} · ${esc(P.venue)}</p>
    <div class="score"><span>${lg(a, "lg big")}${tn(a, P, nm(a))}</span><span class="at">at</span><span>${lg(h, "lg big")}${tn(h, P, nm(h))}</span></div>
    <p class="lines">${esc(nm(a))} ${esc(A.record)}, ${A.pts} points, ${ord(A.div_rank)} in the ${esc(A.division)} · ${esc(nm(h))} ${esc(H.record)}, ${H.pts} points, ${ord(H.div_rank)} in the ${esc(H.division)}</p>
    <div class="picks"><div><span class="lab">Modeled winner</span><b style="color:${fav === h ? ch : ca}">${esc(nm(fav))} ${pc(favP)}</b><span>${esc(nm(fav === h ? a : h))} ${pc(1 - favP)}</span></div>
      <div><span class="lab">Most likely final</span><b style="color:${top[0] > top[1] ? ch : ca}">${esc(nm(a))} ${top[1]}, ${esc(nm(h))} ${top[0]}</b><span>${(top[2] * 100).toFixed(1)}% of 10,000 simulations</span></div>
      <div><span class="lab">Past regulation</span><b>${pc(P.sim.ot_share)}</b><span>Decided by one goal: ${pc(one)}</span></div></div>
    ${G ? `<p class="callout">Final: ${tn(sc[h] > sc[a] ? h : a, P, nm(sc[h] > sc[a] ? h : a))} ${Math.max(sc[h], sc[a])}-${Math.min(sc[h], sc[a])}${G.outcome !== "REG" ? " (" + esc(G.outcome) + ")" : ""}. The real final is ringed in red in the grid. <a href="${href.game(id)}">Open the game page</a></p>` : ""}
    ${toc([["p-grid", "Score grid"], ["p-match", "Matchup"], ["p-trend", "Season trends"], ["p-heat", "Where they shoot"], ["p-goal", "In goal"], ["p-little", "Little things"], ["p-form", "Form and history"]])}
    ${section("p-grid", "Every final score we simulated", "Share of 10,000 simulated games, in percent. Home goals down the side, away goals across. Boxed: most likely.",
      `<div class="two"><div>${gridHTML}</div><div><div class="readout" id="sread" aria-live="polite"></div>
        <dl class="kv"><dt>Average goals</dt><dd>${esc(nm(a))} ${f2(P.sim.mean_away)} · ${esc(nm(h))} ${f2(P.sim.mean_home)}</dd><dt>Goes to a shootout</dt><dd>${pc(P.sim.so_share)}</dd><dt>Total goals, on average</dt><dd>${f1(P.sim.exact_mean_total || P.sim.mean_total)}</dd></dl>
        ${note("The simulation draws each team's goals from its expected scoring rate (from 5-on-5 xG, special teams, goalies and home ice), adds overtime, shootouts and empty-net goals, and is tuned so the home win share matches the model's win chance. Method: NHL Models, Pregame win chance.")}</div></div>`)}
    ${section("p-match", "The matchup", `League rank out of 32 going in, the last 10 games, and the last 10 games one by one (newest on the right).`,
      `<div class="scroll"><table class="mt"><thead><tr><th class="l"></th><th colspan="3" style="color:${ca}">${esc(nm(a))}</th><th colspan="3" style="color:${ch}">${esc(nm(h))}</th></tr><tr><th class="l">Stat</th><th>Season</th><th>Last 10</th><th>Game by game</th><th>Season</th><th>Last 10</th><th>Game by game</th></tr></thead><tbody>${met.map(mrow).join("")}</tbody></table></div>`)}
    ${section("p-trend", "How their seasons have gone", "Rolling 10-game averages, every game this season before tonight.",
      `<div class="two"><div><h3>5-on-5 expected goal share</h3><div class="svgbox" id="tr-xg"></div></div><div><h3>Points, game by game</h3><div class="svgbox" id="tr-pts"></div></div></div>`)}
    ${section("p-heat", "Where they shoot from", `Season 5-on-5 expected goals per game from each area, against the league average. Darker = more than an average team.`,
      `<div class="two"><div><h3>${tn(a, P, nm(a))} shooting</h3><div class="svgbox" id="hm-a"></div></div><div><h3>${tn(h, P, nm(h))} allowing</h3><div class="svgbox" id="hm-h"></div></div>
       <div><h3>${tn(h, P, nm(h))} shooting</h3><div class="svgbox" id="hm-h2"></div></div><div><h3>${tn(a, P, nm(a))} allowing</h3><div class="svgbox" id="hm-a2"></div></div></div>`)}
    ${section("p-goal", "In goal", "The goalies our win chance uses", `<div class="two"><div>${gl(a, P.goalies[a], ca)}</div><div>${gl(h, P.goalies[h], ch)}</div></div>`)}
    ${section("p-little", "The little things", "Small number = league rank", `<div class="scroll"><table><thead><tr><th class="l">Stat</th><th style="color:${ca}">${esc(nm(a))}</th><th style="color:${ch}">${esc(nm(h))}</th></tr></thead><tbody>${lt}</tbody></table></div>`)}
    ${section("p-form", "Form and history", "", `<div class="two"><div><h3>Last five</h3><p class="tw">${tn(a, P, nm(a))} <span class="form">${form(A)}</span></p><p class="tw">${tn(h, P, nm(h))} <span class="form">${form(H)}</span></p></div>
      <div><h3>Recent meetings</h3><div class="scroll"><table><tbody>${h2h || '<tr><td class="l">No recent meetings</td></tr>'}</tbody></table></div></div></div>`)}
    ${note("Win chance: house pregame model v3 (5-on-5 xG, likely goalies, special teams, lineup, rest, home ice), using only games played before that day. " + skatersNote(P, nm, !!G) + " Method and validation: <a href=\"/nhl/models/\">NHL models</a>.")}`);
  const read = (k) => { const [hg, ag] = k.split("-").map(Number); const p = M[k] || 0; const w = hg > ag ? h : a;
    $("#sread").innerHTML = `<b style="color:${hg > ag ? ch : ca}">${esc(nm(a))} ${ag}, ${esc(nm(h))} ${hg}</b>${sc && sc[h] === hg && sc[a] === ag ? " · the real final" : ""}<br>${p ? `Came up in ${(p * 100).toFixed(1)}% of simulated games, about ${Math.round(p * 10000).toLocaleString()} of 10,000.` : "Never came up in the simulations."}${hg !== ag ? ` ${esc(nm(w))} by ${Math.abs(hg - ag)} in total: ${pc(P.grid.reduce((s, g) => s + ((g[0] - g[1]) === (hg - ag) ? g[2] : 0), 0))}.` : ""}`; };
  $$(".gc").forEach((b) => b.addEventListener("click", () => { $$(".gc.sel").forEach((x) => x.classList.remove("sel")); b.classList.add("sel"); read(b.dataset.c); }));
  read(sc ? `${sc[h]}-${sc[a]}` : `${top[0]}-${top[1]}`);
  const roll = (gs) => rolling(gs.map(perGame.xg5), 10).map((v, i) => [i + 1, v]);
  lines($("#tr-xg"), { series: [{ name: nm(a), color: ca, pts: roll(ga) }, { name: nm(h), color: ch, pts: roll(gh) }], ref: 50, yfmt: (v) => f1(v), label: "Rolling 10-game 5-on-5 xG share", xticks: [[1, "Game 1"]] });
  const cum = (gs) => { let s = 0; return gs.map((g, i) => [i + 1, (s += g.res === "W" ? 2 : g.res === "OTL" ? 1 : 0)]); };
  lines($("#tr-pts"), { series: [{ name: nm(a), color: ca, pts: cum(ga), step: true }, { name: nm(h), color: ch, pts: cum(gh), step: true }], yfmt: (v) => f1(v).replace(".0", ""), label: "Points by game played" });
  heat($("#hm-a"), TA.heat, "xf", ca, `${nm(a)} 5-on-5 shot heat`); heat($("#hm-h"), TH.heat, "xa", ch, `${nm(h)} allowed`);
  heat($("#hm-h2"), TH.heat, "xf", ch, `${nm(h)} 5-on-5 shot heat`); heat($("#hm-a2"), TA.heat, "xa", ca, `${nm(a)} allowed`);
}

/* ---------- rink drawings ---------- */
const RINK_H = (s) => 86 * s + 10;
function rinkHalf(svg, w, s, X, Y, part = "all") {
  const r = 28 * s, x0 = 1, x1 = w - 1, y0 = Y(-11), y1 = Y(75);
  const outline = `M${x0},${y1} L${x0},${y0 + r} A${r},${r} 0 0 1 ${x0 + r},${y0} L${x1 - r},${y0} A${r},${r} 0 0 1 ${x1},${y0 + r} L${x1},${y1}`;
  if (part !== "lines") el("path", { d: outline, fill: "#FBF8F2", stroke: "none" }, svg);
  if (part === "bg") return;
  el("path", { d: outline, fill: "none", stroke: INK, "stroke-width": 1.5 }, svg);
  el("line", { x1: 1, x2: w - 1, y1: Y(0), y2: Y(0), stroke: ACC, "stroke-width": 1.2 }, svg);
  el("line", { x1: 1, x2: w - 1, y1: Y(64), y2: Y(64), stroke: "#2170B4", "stroke-width": 3 }, svg);
  el("path", { d: `M${X(-6)},${Y(0)} A${6 * s},${6 * s} 0 0 0 ${X(6)},${Y(0)}`, fill: part === "lines" ? "none" : "#DCE9F5", stroke: ACC }, svg);
  el("rect", { x: X(-3), y: Y(-3.3), width: 6 * s, height: 3.3 * s, fill: "none", stroke: INK }, svg);
  [-22, 22].forEach((lat) => { el("circle", { cx: X(lat), cy: Y(20), r: 15 * s, fill: "none", stroke: "#C98F80" }, svg); el("circle", { cx: X(lat), cy: Y(20), r: 1.2 * s, fill: ACC }, svg); });
}
/** Season 5-on-5 xG by area against the league, lightly smoothed (each cell blended with its neighbors, weights 4-2-1). */
function heat(box, Hm, key, color, label) {
  if (!box || !Hm) return;
  const grid = Hm[key], L = Hm.league, nr = grid.length, nc = grid[0].length;
  const D = grid.map((row, i) => row.map((v, j) => v - L[i][j]));
  const S = D.map((row, i) => row.map((_, j) => { let t = 0, wt = 0; for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) { const ii = i + a, jj = j + b; if (ii < 0 || jj < 0 || ii >= nr || jj >= nc) continue; const k = (a === 0 ? 2 : 1) * (b === 0 ? 2 : 1); t += k * D[ii][jj]; wt += k; } return t / wt; }));
  const mx = Math.max(...S.flat().map(Math.abs), 0.005);
  responsive(box, (w) => {
    const s = w / 85, H = RINK_H(s);
    const svg = svgIn(box, w, H, label);
    const X = (lat) => w / 2 + lat * s, Y = (dep) => 4 + (dep + 11) * s;
    rinkHalf(svg, w, s, X, Y, "bg");
    S.forEach((row, i) => row.forEach((d, j) => {
      const dep0 = Hm.d0 + i * Hm.cell, lat0 = Hm.l0 + j * Hm.cell;
      if (dep0 > 66 || Math.abs(d) < mx * 0.12) return;
      const r = el("rect", { x: X(-(lat0 + Hm.cell)), y: Y(Math.max(dep0, -11)), width: Hm.cell * s, height: (Math.min(dep0 + Hm.cell, 75) - Math.max(dep0, -11)) * s, fill: d > 0 ? color : "#6F7C8C", opacity: Math.min(0.9, 0.15 + 0.75 * Math.abs(d) / mx) }, svg);
      hoverable(r, `${f2(grid[i][j])} xG per game from this area<br>League average ${f2(L[i][j])} (${sgn(grid[i][j] - L[i][j], 2)})`);
    }));
    rinkHalf(svg, w, s, X, Y, "lines");
    txt(svg, 8, H - 8, `Color: more than average · gray: less`, { "font-size": 11, fill: MUT });
  });
}

/* ================= GAME PAGES ================= */
async function games() {
  IX = await get(S, "index.json");
  const id = qs("id");
  if (id) return gamePage(+id);
  const t = qs("t");
  const ds = IX.days.filter((d) => (IX.games[d] || []).some((g) => g.recap)).reverse();
  mount(`<p class="kick">NHL · Games</p><h1>Game breakdowns</h1><p class="dek">Every game from the last two weeks, broken into its parts: how the win chance swung, expected goals as they piled up, where the shots came from, the goalies, the stars, faceoffs, penalties and what we said beforehand. Older results are on the <a href="/nhl/">day pages</a> and every team page.</p>
    <div class="ctl"><label class="pick">Team <select id="tpick"><option value="">All teams</option>${Object.keys(IX.teams).sort((x, y) => place(x).localeCompare(place(y))).map((k) => `<option value="${k}" ${k === t ? "selected" : ""}>${esc(place(k))}</option>`).join("")}</select></label></div>
    ${ds.map((d) => { const gs = IX.games[d].filter((g) => g.recap && (!t || g.home === t || g.away === t)); return gs.length ? `<section class="blk"><div class="bh"><h2>${esc(longDate(d))}</h2></div><div class="cards">${gs.map(card).join("")}</div></section>` : ""; }).join("") || empty("No game pages built yet.")}`);
  $("#tpick").addEventListener("change", (e) => { location.href = "/nhl/games/" + (e.target.value ? "?t=" + e.target.value : ""); });
}

async function gamePage(id) {
  const listed = ixGame(id), G = LIVE_ON && (qs("live") === "1" || (listed && !listed.recap)) ? null : await tryGet(S, `games/${id}.json`);
  if (!G && LIVE_ON) return liveGame(id, { place, nick, href, preview: (g) => previewPage(g, { inLive: true }), hasPreview: (g) => !!ixGame(g)?.preview });   // in progress, or not built yet
  if (!G) throw new Error(`No game page for ${id}`);
  const P = (!IX || ixGame(id)?.preview) ? await tryGet(S, `previews/${id}.json`) : null;
  if (G.v10) return renderGame(G, P, { lg, href, heat, teamFile, perGame, clk });   // the posted recap's layout, with deeper layers
  const h = G.home, a = G.away, ca = G.ink[a], ch = G.ink[h];
  const gc = (t) => G.ink[t];
  const gn = (t) => { const p = t === h ? G.home_place : G.away_place; return p === "New York" ? (t === h ? G.home_name : G.away_name) : p; };
  const A = G.auto || G.copy, verdict = G.auto_verdict || G.copy.verdict;
  const win = G.score[h] > G.score[a] ? h : a, lose = win === h ? a : h;
  const xg = (t) => G.shots[t].reduce((s, x) => s + x.xg, 0), xg5 = (t) => G.shots[t].filter((x) => x.st === "5v5").reduce((s, x) => s + x.xg, 0);
  const foT = G.fo_wins[a] + G.fo_wins[h], ozT = G.oz[a] + G.oz[h];
  const lab = ["1", "2", "3", "OT", "SO"];
  const ls = (t) => `<tr><td class="l tm"><span class="tw">${lg(t)}${tn(t, G, gn(t))}</span></td>${G.linescore[t].map((v) => `<td>${v}</td>`).join("")}<td><b>${G.score[t]}</b></td><td>${G.sog[t]}</td><td>${f2(xg(t))}</td><td>${f2(xg5(t))}</td><td>${G.ppg[t]}/${G.ppo[t]}</td><td>${pc(G.fo_wins[t] / foT)}</td><td>${pc(G.oz[t] / ozT)}</td></tr>`;
  const F = G.facts;
  const lpk = G.wp.filter((q) => q[0] > 0).reduce((b, q) => { const v = lose === h ? q[1] : 1 - q[1]; return v > b.v ? { v, t: q[0] } : b; }, { v: -1, t: 0 });
  const preW = G.pre_home >= 0.5 ? h : a, preP = Math.max(G.pre_home, 1 - G.pre_home);
  const dW = G.dtw_home >= 0.5 ? h : a, dP = Math.max(G.dtw_home, 1 - G.dtw_home);
  const moments = [...G.goals.map((g) => ({ m: g.m, k: "g", g })), ...G.big.map((b) => ({ m: b.m, k: "b", b }))].sort((x, y) => x.m - y.m);
  const mrow = (x) => x.k === "g"
    ? `<tr class="row" tabindex="0" data-mom="${x.m}"><td class="l">${esc(clk(x.m))}</td><td class="l">${tn(x.g.team, G, x.g.scorer)}${x.g.tag ? ` <span class="pill">${esc(x.g.tag)}</span>` : ""}<br><span class="sub">${[x.g.a1, x.g.a2].filter(Boolean).map(esc).join(", ") || "Unassisted"}${x.g.shot ? " · " + esc(x.g.shot) : ""}</span></td><td>${x.g.as_}-${x.g.hs}</td><td style="color:${x.g.wp >= 0.5 ? ch : ca}">${esc(gn(x.g.wp >= 0.5 ? h : a))} ${pc(Math.max(x.g.wp, 1 - x.g.wp))}</td></tr>`
    : `<tr class="row" tabindex="0" data-mom="${x.m}"><td class="l">${esc(clk(x.m))}</td><td class="l">${esc(x.b.text)}</td><td></td><td>${esc(gn(h))} ${pc(x.b.before)} to ${pc(x.b.after)}</td></tr>`;
  const sh = (t) => G.shots[t].length, slot = (t) => G.shots[t].filter((x) => x.z === "Inner slot").length;
  const gsx = (t) => (G.goalies[t] || []).reduce((s, g) => s + g.gsax, 0);
  const x5a = xg5(a), x5h = xg5(h);
  const side = [["5-on-5 xG share", pc(x5a / (x5a + x5h || 1)), pc(x5h / (x5a + x5h || 1)), x5a > x5h ? a : h], ["Expected goals, all", f2(xg(a)), f2(xg(h)), xg(a) > xg(h) ? a : h], ["Unblocked shots", sh(a), sh(h), sh(a) > sh(h) ? a : h],
    ["Inner-slot shots", slot(a), slot(h), slot(a) > slot(h) ? a : slot(h) > slot(a) ? h : null], ["Offensive zone time", pc(G.oz[a] / ozT), pc(G.oz[h] / ozT), G.oz[a] > G.oz[h] ? a : h],
    ["Power play", `${G.ppg[a]} for ${G.ppo[a]}`, `${G.ppg[h]} for ${G.ppo[h]}`, G.ppg[a] > G.ppg[h] ? a : G.ppg[h] > G.ppg[a] ? h : null], ["Goalie, saved above expected", sgn(gsx(a), 2), sgn(gsx(h), 2), gsx(a) > gsx(h) ? a : h]];
  const per_ = ["1st", "2nd", "3rd", "OT"].filter((p) => p !== "OT" || G.end_m > 60);
  const xgp = (t) => per_.map((p) => G.shots[t].filter((x) => per(x.m) === p).reduce((s, x) => s + x.xg, 0));
  const zt = G.zones.map((z) => z[0]);
  const zrow = (t) => zt.map((z) => { const s = G.shots[t].filter((x) => x.z === z); return { z, n: s.length, g: s.filter((v) => v.g).length, x: s.reduce((q, v) => q + v.xg, 0) }; });
  const za = zrow(a), zh = zrow(h);
  const stars = G.stars.slice(0, 3).map((s, i) => `<div class="star"><span class="n" style="background:${gc(s.team)}">${i + 1}</span><div>${tn(s.team, G, s.name)}<p>${esc(s.note)}</p><p class="sub">${esc(s.more)}</p></div><span class="gs">${f2(s.gs)}</span></div>`).join("");
  const pick = P ? P.posted_home ?? P.sim.home_win : null, pickT = P ? (pick >= 0.5 ? h : a) : null, pickP = P ? Math.max(pick, 1 - pick) : null;
  const st = { str: "all", per: "all", zone: null, xg: "all" };
  mount(`<p class="crumb"><a href="/nhl/games/">Games</a> · <a href="${href.day(G.date)}">${esc(longDate(G.date))}</a>${P ? ` · <a href="${href.preview(id)}">Preview</a>` : ""} · <a href="${href.team(a)}">${esc(gn(a))}</a> · <a href="${href.team(h)}">${esc(gn(h))}</a></p>
    <p class="kick">Final${G.outcome !== "REG" ? " in " + (G.outcome === "OT" ? "overtime" : "a shootout") : ""} · ${esc(G.venue)}</p>
    <div class="score"><span>${lg(a, "lg big")}${tn(a, G, G.away_name + " " + G.score[a])}</span><span>${lg(h, "lg big")}${tn(h, G, G.home_name + " " + G.score[h])}</span></div>
    <p class="lines">${Object.entries(F.records_after).map(([k, v]) => `${esc(k)} ${esc(v)}`).join(" · ")}</p>
    ${toc([["s-box", "Box"], ["s-fp", "The Fine Print"], ["s-swing", "How it swung"], ["s-dtw", "Deserve to win"], ["s-tilt", "Tilting the ice"], ["s-zone", "Shot maps"], ["s-goal", "In goal"], ["s-stars", "Stars"], ["s-fo", "Faceoffs"], ["s-pen", "Penalties"], ["s-ctx", "In season context"], ["s-said", "What we said"]])}
    ${section("s-box", "The box", "Goals by period, shots, expected goals, special teams, faceoffs, zone time",
      `<div class="scroll"><table><thead><tr><th class="l"></th>${G.linescore[a].map((_, i) => `<th>${lab[i]}</th>`).join("")}<th>F</th><th>SOG</th><th>xG</th><th>xG 5v5</th><th>PP</th><th>FO%</th><th>OZ%</th></tr></thead><tbody>${ls(a)}${ls(h)}</tbody></table></div>`)}
    ${section("s-fp", "The Fine Print", esc(verdict || ""), `<p class="dek">${esc(A.fine_print || "")}</p><div class="figs">${(A.calls || []).map(([v, l]) => `<div><b>${esc(v)}</b><span>${esc(l)}</span></div>`).join("")}</div>
      ${G.posted && G.posted.text ? `<details class="more"><summary>What we posted</summary><div class="posted">${esc(G.posted.text)}</div><p class="note">The posted graphic used the production xG fit. This page refits the same model on games before the window, so a few numbers can differ by a hundredth or two.</p></details>` : ""}`)}
    ${section("s-swing", "How it swung", "Win chance through the game. Drag across the chart, use the arrow keys, or pick a moment below.",
      `<div class="figs"><div><b style="color:${gc(preW)}">${pc(preP)}</b><span>Pregame win chance for ${esc(gn(preW))}</span></div><div><b>${lpk.v >= 0 ? pc(lpk.v) : "-"}</b><span>Highest win chance for ${esc(gn(lose))} after puck drop, at ${esc(clk(lpk.t))}</span></div><div><b>${G.goals.length}</b><span>Goals; ${plural(G.pps.length, "power play")} shaded on the chart</span></div></div>
       <div class="readout" id="wpread" aria-live="polite"></div><div class="svgbox" id="wp"></div>
       <div class="scroll"><table><thead><tr><th class="l">Time</th><th class="l">Moment</th><th>Score</th><th>Win chance after</th></tr></thead><tbody>${moments.map(mrow).join("")}</tbody></table></div>`)}
    ${section("s-dtw", "Deserve to win", "Every unblocked shot replayed at league-average finishing and goaltending",
      `<div class="two"><div><div class="figs" style="margin-top:0"><div><b style="color:${gc(dW)}">${pc(dP)}</b><span>${esc(gn(dW))} wins the replay this often</span></div>${G.dtw_home_nofo != null ? `<div><b>${pc(Math.max(G.dtw_home_nofo, 1 - G.dtw_home_nofo))}</b><span>The same replay with faceoffs set to even</span></div>` : ""}</div>
         <p class="callout">${esc(A.vt || "")}</p></div>
       <div><div class="scroll"><table><thead><tr><th style="color:${ca}">${esc(gn(a))}</th><th style="text-align:center">The case</th><th style="color:${ch}">${esc(gn(h))}</th></tr></thead><tbody>${side.map(([l, va, vh, w]) => `<tr><td style="${w === a ? `color:${ca};font-weight:700` : ""}">${esc(va)}</td><td style="text-align:center">${l}</td><td style="${w === h ? `color:${ch};font-weight:700` : ""}">${esc(vh)}</td></tr>`).join("")}</tbody></table></div></div></div>`)}
    ${section("s-tilt", "Tilting the ice", "Running expected goals through the game. Dots are goals.",
      `<div class="ctl">${seg("xg", [["all", "All situations"], ["5v5", "5-on-5 only"]], "all", "Situation")}</div><div class="svgbox" id="xgc"></div>
       <div class="scroll"><table style="max-width:560px"><thead><tr><th class="l">xG by period</th>${per_.map((p) => `<th>${p}</th>`).join("")}<th>Total</th></tr></thead><tbody>${[a, h].map((t) => `<tr><td class="l">${tn(t, G, gn(t))}</td>${xgp(t).map((v) => `<td>${f2(v)}</td>`).join("")}<td><b>${f2(xg(t))}</b></td></tr>`).join("")}</tbody></table></div>`)}
    ${section("s-zone", "Where the shots came from", "Filter by strength, period or zone. Circle size = chance it goes in; ringed = goal.",
      `<div class="scroll"><table><thead><tr><th class="l"></th><th colspan="4" style="text-align:center;color:${ca}">${esc(gn(a))}</th><th colspan="4" style="text-align:center;color:${ch}">${esc(gn(h))}</th></tr><tr><th class="l">Zone (pick one to filter the maps)</th><th>Shots</th><th>Goals</th><th>xG</th><th>Per shot</th><th>Shots</th><th>Goals</th><th>xG</th><th>Per shot</th></tr></thead><tbody>${zt.map((z, i) => `<tr class="row" tabindex="0" data-zone="${esc(z)}"><td class="l"><b>${esc(z)}</b></td><td>${za[i].n}</td><td>${za[i].g}</td><td>${f2(za[i].x)}</td><td>${za[i].n ? f2(za[i].x / za[i].n) : "-"}</td><td>${zh[i].n}</td><td>${zh[i].g}</td><td>${f2(zh[i].x)}</td><td>${zh[i].n ? f2(zh[i].x / zh[i].n) : "-"}</td></tr>`).join("")}</tbody></table></div>
       <div class="ctl">${seg("str", [["all", "All"], ["5v5", "5-on-5"], ["PP", "Power play"], ["PK", "Short-handed"]], "all", "Strength")} ${seg("per", [["all", "Game"], ...per_.map((p) => [p, p])], "all", "Period")} <span id="zchip"></span></div>
       <div class="two"><div><h3>${tn(a, G, G.away_name)}</h3><div class="svgbox rink" data-t="${a}"></div><p class="sub" id="rk-${a}"></p></div><div><h3>${tn(h, G, G.home_name)}</h3><div class="svgbox rink" data-t="${h}"></div><p class="sub" id="rk-${h}"></p></div></div>`)}
    ${section("s-goal", "In goal", "Grey curve: every NHL start this season. Ticks: his starts. Bold line: this game.",
      `<div class="two">${[a, h].map((t) => `<div>${(G.goalies[t] || []).map((g, i) => `<div class="goalie"><div>${tn(t, G, g.name)}<br><span class="sub">${esc(gn(t))} · ${g.saves} saves on ${g.sa} · ${f2(g.xga)} expected goals against</span></div><div class="v" style="color:${gc(t)}">${sgn(g.gsax, 2)}</div>
        <p>Goals saved above expected.${g.pct != null ? ` Better than ${g.pct}% of NHL starts this season${g.own_pct != null ? `, and ${g.own_pct}% of his own ${g.season_starts || ""} starts` : ""}.` : ""}</p><div class="svgbox gstrip" data-t="${t}" data-i="${i}"></div></div>`).join("")}</div>`).join("")}</div>`)}
    ${section("s-stars", "Three stars", "By Game Score. Sort the full list by any column.", `<div class="two"><div>${stars}</div><div id="gstab"></div></div>`)}
    ${section("s-fo", "Faceoffs", "Pick a dot for that spot's draws and the chances that came off them.",
      `<div class="figs" style="margin-top:0"><div><b style="color:${gc(G.fo_wins[a] >= G.fo_wins[h] ? a : h)}">${G.fo_wins[a]}-${G.fo_wins[h]}</b><span>Draws won, ${esc(gn(a))} to ${esc(gn(h))}</span></div>
       ${G.dtw_home_nofo != null ? `<div><b>${sgn(Math.abs(100 * (G.dtw_home - G.dtw_home_nofo)), 1)}</b><span>Points of Deserve to Win that the faceoffs added for ${esc(gn(G.dtw_home >= G.dtw_home_nofo ? h : a))}</span></div>` : ""}
       <div><b>${f2(G.fo.reduce((s, d) => s + d.xg_away, 0))}-${f2(G.fo.reduce((s, d) => s + d.xg_home, 0))}</b><span>xG off won draws, ${esc(gn(a))} to ${esc(gn(h))}</span></div></div>
       <div class="readout" id="foread" aria-live="polite">Pick a faceoff dot.</div><div class="svgbox" id="forink"></div>`)}
    ${section("s-pen", "Penalties", plural(G.pens.length, "penalty", "penalties"), G.pens.length ? `<div class="scroll"><table><thead><tr><th class="l">Time</th><th class="l">Player</th><th class="l">Call</th><th class="l">Drawn by</th></tr></thead><tbody>${G.pens.map((p) => `<tr><td class="l">${esc(clk(p.m))}</td><td class="l">${tn(p.team, G, p.who || gn(p.team))}</td><td class="l">${esc(p.desc)}${p.dur ? ` (${p.dur} min)` : ""}</td><td class="l">${esc(p.drawn || "")}</td></tr>`).join("")}</tbody></table></div>` : "<p class=\"sub\">None.</p>")}
    ${section("s-ctx", "This game in each team's season", "Where tonight's 5-on-5 xG share and deserve-to-win sit among every game each team has played this season.", `<div class="two" id="ctx"></div>`)}
    ${section("s-said", "What we said before the game", P ? `<a href="${href.preview(id)}">Open the preview</a>` : "", pickT ? `<p class="said">${P.posted_home != null ? "Our pick was" : "The model had"} <b style="color:${gc(pickT)}">${esc(gn(pickT))} ${pc(pickP)}</b>. ${pickT === win ? `${esc(gn(win))} won, so the pick landed.` : `${esc(gn(win))} won. A ${pc(pickP)} pick should miss about ${Math.round(100 * (1 - pickP))} times in 100.`}</p>` : "<p class=\"sub\">No preview was built for this game.</p>")}
    ${note("Expected goals (xG): the chance an unblocked shot scores, from FP-xG v1 fit only on games before this two-week window. Deserve to win: each team's chance to win if every shot were replayed at league-average finishing and goaltending. Game Score: published weights. Methods: <a href=\"/nhl/models/\">NHL models</a>.")}`);
  // win chance
  const read = (s, t) => { const gs = G.goals.filter((g) => g.m <= t + 0.01); const last = gs[gs.length - 1]; const p = s[1]; const g = G.goals.find((q) => Math.abs(q.m - t) < 0.35), b = G.big.find((q) => Math.abs(q.m - t) < 0.35);
    if (G.outcome === "SO" && t >= G.end_m - 0.001) { $("#wpread").innerHTML = `<b>After the shootout</b> · ${esc(gn(a))} ${G.score[a]}, ${esc(gn(h))} ${G.score[h]}<br><span style="color:${gc(win)}">${esc(gn(win))} won</span>`; return; }
    $("#wpread").innerHTML = `<b>${clk(Math.min(t, G.end_m))}</b> · ${esc(gn(a))} ${last ? last.as_ : 0}, ${esc(gn(h))} ${last ? last.hs : 0}<br><span style="color:${p >= 0.5 ? ch : ca}">${esc(gn(p >= 0.5 ? h : a))} ${pc(Math.max(p, 1 - p))} to win</span>${g ? ` · Goal: <b style="color:${gc(g.team)}">${esc(g.scorer)}</b>` : b ? ` · ${esc(b.text)}` : ""}`; };
  const W = wpChart($("#wp"), { series: stepAtGoals(G.wp, G.goals), end: G.end_m, ticks: [[0, "1st", 20], [20, "2nd", 40], [40, "3rd", 60], [60, "OT", G.end_m]], home: gn(h), away: gn(a), ch, ca,
    shades: G.pps.map(([s, t, e]) => [s, e, gc(t)]), marks: G.goals.map((g, i) => ({ t: g.m, p: g.wp, n: i + 1, color: gc(g.team), label: `<b>${esc(clk(g.m))}</b> ${esc(g.scorer)}` })), read });
  read(G.wp[G.wp.length - 1], G.end_m);
  $$("[data-mom]").forEach((r) => { const go = () => { W.go(+r.dataset.mom + 0.02); $("#wp").scrollIntoView({ block: "nearest", behavior: "smooth" }); }; r.addEventListener("click", go); r.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); }); });
  // running xG
  const drawXG = () => {
    const only = st.xg === "5v5";
    const series = [a, h].map((t) => { let c = 0; const pts = [[0, 0]]; G.shots[t].filter((x) => !only || x.st === "5v5").forEach((x) => { c += x.xg; pts.push([x.m, c, x.g ? `<b>${esc(clk(x.m))}</b> goal, ${f2(x.xg)} xG` : null, null]); }); pts.push([G.end_m, c]); return { name: gn(t), color: gc(t), pts, step: true }; });
    [a, h].forEach((t) => { let c = 0; const gp = []; G.shots[t].filter((x) => !only || x.st === "5v5").forEach((x) => { c += x.xg; if (x.g) gp.push([x.m, c, `<b>${esc(clk(x.m))}</b> goal, ${f2(x.xg)} xG`]); }); if (gp.length) series.push({ name: "", color: gc(t), pts: gp, dots: true, r: 5, width: 0.01 }); });
    $("#xgc")._w = 0;
    lines($("#xgc"), { series, xmax: G.end_m, yfmt: f1, label: "Running expected goals", xticks: [[20, "2nd"], [40, "3rd"], ...(G.end_m > 60 ? [[60, "OT"]] : [])], ymin: 0 });
  };
  drawXG(); bindSeg("xg", (v) => { st.xg = v; $$("[data-xg]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.xg === v)); drawXG(); });
  // shot maps
  const drawRinks = () => {
    $$(".rink").forEach((box) => {
      const t = box.dataset.t, c = gc(t);
      const shots = G.shots[t].filter((x) => (st.str === "all" || x.st === st.str) && (st.per === "all" || per(x.m) === st.per) && (!st.zone || x.z === st.zone));
      $("#rk-" + t).textContent = `${plural(shots.length, "unblocked shot")} · ${f2(shots.reduce((s, x) => s + x.xg, 0))} xG · ${plural(shots.filter((x) => x.g).length, "goal")}`;
      box._w = 0;
      responsive(box, (w) => {
        const s = w / 85, H = RINK_H(s); const svg = svgIn(box, w, H, `${gn(t)} shot map`);
        const X = (lat) => w / 2 + lat * s, Y = (dep) => 4 + (dep + 11) * s;
        rinkHalf(svg, w, s, X, Y);
        shots.slice().sort((p, q) => q.xg - p.xg).forEach((x) => { const r = Math.max(2.2, Math.sqrt(x.xg) * 9 * s / 3.2);
          const cc = el("circle", { cx: X(-x.y), cy: Y(Math.min(x.x, 73)), r, fill: c, "fill-opacity": x.g ? 0.95 : 0.5, stroke: x.g ? INK : PAPER, "stroke-width": x.g ? 2.5 : 1 }, svg);
          hoverable(cc, `<b>${clk(x.m)}</b> · ${esc(STR[x.st] || x.st)} · ${esc(x.z || "")}<br>${f2(x.xg)} xG, ${Math.round(Math.hypot(x.x, x.y))} ft${x.g ? "<br><b>Goal</b>" : ""}`); });
      });
    });
    $("#zchip").innerHTML = st.zone ? `<button type="button" class="chip" id="zclear">${esc(st.zone)} only ✕</button>` : "";
    if (st.zone) $("#zclear").addEventListener("click", () => { st.zone = null; drawRinks(); });
  };
  drawRinks();
  bindSeg("str", (v) => { st.str = v; $$("[data-str]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.str === v)); drawRinks(); });
  bindSeg("per", (v) => { st.per = v; $$("[data-per]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.per === v)); drawRinks(); });
  $$("[data-zone]").forEach((r) => { const go = () => { st.zone = st.zone === r.dataset.zone ? null : r.dataset.zone; drawRinks(); }; r.addEventListener("click", go); r.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); }); });
  // goalies
  $$(".gstrip").forEach((box) => { const g = G.goalies[box.dataset.t][+box.dataset.i]; strip(box, { all: G.league_gsax, mine: g.mine || [], value: g.gsax, color: gc(box.dataset.t), lo: -4, hi: 4, fmt: (v) => sgn(v, 1), loLab: "−4 saved below", hiLab: "+4 above", label: `${g.name} against every NHL start` }); });
  // stars table
  table($("#gstab"), [
    { k: "name", label: "Player", cls: "l", fmt: (s) => `${tn(s.team, G, s.name)} <span class="sub">${esc(s.goalie ? "G" : s.pos || "")}</span>`, sort: (s) => s.name },
    { k: "gs", label: "Game Score", fmt: (s) => `<b>${f2(s.gs)}</b>` }, { k: "g", label: "G", fmt: (s) => (s.goalie ? "" : s.g) }, { k: "a", label: "A", fmt: (s) => (s.goalie ? "" : s.a) },
    { k: "sog", label: "SOG", fmt: (s) => (s.goalie ? "" : s.sog) }, { k: "ixg", label: "ixG", fmt: (s) => (s.goalie ? `${s.saves}/${s.sa} sv` : f2(s.ixg)) },
    { k: "toi", label: "TOI", fmt: (s) => esc(s.toi || ""), sort: (s) => (s.toi ? s.toi.split(":").reduce((m, v) => m * 60 + +v, 0) : 0) }, { k: "pm", label: "+/−", fmt: (s) => (s.goalie ? "" : (s.pm > 0 ? "+" : "") + s.pm) },
  ], G.stars, { sort: "gs", caption: "Every player's Game Score" });
  // faceoffs
  responsive($("#forink"), (w) => {
    const s = w / 204, H = 88 * s; const svg = svgIn($("#forink"), w, H, "Faceoff spots");
    const X = (x) => w / 2 + x * s, Y = (y) => H / 2 - y * s;
    el("rect", { x: X(-100), y: Y(42.5), width: 200 * s, height: 85 * s, rx: 28 * s, fill: "#FBF8F2", stroke: INK, "stroke-width": 1.5 }, svg);
    [[-89, ACC, 1], [89, ACC, 1], [-25, "#2170B4", 3], [25, "#2170B4", 3], [0, ACC, 2]].forEach(([x, c, sw]) => el("line", { x1: X(x), x2: X(x), y1: Y(42.5) + (Math.abs(x) > 80 ? 6 * s : 0), y2: Y(-42.5) - (Math.abs(x) > 80 ? 6 * s : 0), stroke: c, "stroke-width": sw }, svg));
    const mx = Math.max(...G.fo.map((d) => d.away + d.home), 1);
    G.fo.forEach((d) => { const lead = d.away > d.home ? a : d.home > d.away ? h : null; const r = Math.max(10, Math.sqrt((d.away + d.home) / mx) * 8 * s);
      const c = el("circle", { cx: X(d.x), cy: Y(d.y), r, fill: lead ? gc(lead) : "#8C8275", stroke: PAPER, "stroke-width": 2, tabindex: 0, role: "button", "aria-label": `Faceoff dot: ${gn(a)} won ${d.away}, ${gn(h)} won ${d.home}`, style: "cursor:pointer" }, svg);
      txt(svg, X(d.x), Y(d.y) + 4, `${d.away}-${d.home}`, { "text-anchor": "middle", "font-size": Math.max(10, Math.min(13, r * 0.7)), "font-weight": 700, fill: "#fff", "pointer-events": "none" });
      const pick = () => { $$("#forink circle").forEach((z) => { z.setAttribute("stroke", PAPER); z.setAttribute("stroke-width", 2); }); c.setAttribute("stroke", INK); c.setAttribute("stroke-width", 3);
        $("#foread").innerHTML = `<b>${d.x === 0 ? "Center ice" : (d.y > 0 ? "Upper " : "Lower ") + (Math.abs(d.x) > 50 ? "end-zone dot" : "neutral-zone dot")}</b><br><span style="color:${ca}">${esc(gn(a))} won ${d.away}</span>, <span style="color:${ch}">${esc(gn(h))} won ${d.home}</span>. xG in the moments after a won draw: ${esc(gn(a))} ${f2(d.xg_away)}, ${esc(gn(h))} ${f2(d.xg_home)}.`; };
      c.addEventListener("click", pick); c.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { pick(); e.preventDefault(); } }); });
  });
  // season context
  Promise.all([teamFile(a), teamFile(h)]).then(([TA, TH]) => {
    const box = $("#ctx");
    box.innerHTML = [[a, TA], [h, TH]].map(([t]) => `<div><h3>${tn(t, G, gn(t))}</h3><p class="sub">5-on-5 xG share, this game vs the season</p><div class="svgbox" id="cx-${t}"></div><p class="sub">Deserve to win, this game vs the season</p><div class="svgbox" id="cd-${t}"></div></div>`).join("");
    [[a, TA], [h, TH]].forEach(([t, T]) => {
      const me = T.games.find((g) => g.gid === id); const others = T.games.filter((g) => g.gid !== id);
      strip($("#cx-" + t), { all: others.map(perGame.xg5), mine: [], value: me ? perGame.xg5(me) : null, color: gc(t), lo: 15, hi: 85, fmt: (v) => f1(v) + "%", label: "xG share this game vs season" });
      strip($("#cd-" + t), { all: others.map(perGame.dtw), mine: [], value: me ? perGame.dtw(me) : null, color: gc(t), lo: 0, hi: 100, fmt: (v) => Math.round(v) + "%", label: "Deserve to win this game vs season" });
    });
  });
}

/* ================= TEAMS ================= */
async function teams() {
  IX = await get(S, "index.json");
  const t = qs("t");
  if (t) return teamPage(t);
  const SN = await get(S, "season.json");
  const divs = ["Atlantic", "Metropolitan", "Central", "Pacific"];
  mount(`<p class="kick">NHL · Teams</p><h1>Every team, season to date</h1><p class="dek">Each team page has every game this season, the numbers with league rank and last-10 trend, the points race, where they shoot from, their skaters and goalies, and how often the result matched the play.</p>
    ${divs.map((d) => `<section class="blk"><div class="bh"><h2>${d}</h2></div><div class="tgrid">${SN.table.filter((r) => r.division === d).sort((x, y) => y.pts - x.pts).map((r) => `<a href="${href.team(r.team)}">${lg(r.team)}<span><b style="color:${inkOf(r.team)}">${esc(r.place)}</b><small>${r.w}-${r.l}-${r.otl} · ${r.pts} pts · xG ${f1(r.metrics.xg5 && r.metrics.xg5.v)}% ${arrow(r.metrics.xg5 && r.metrics.xg5.trend)}</small></span></a>`).join("")}</div></section>`).join("")}`);
}

async function teamPage(t) {
  const [T, SN] = await Promise.all([teamFile(t), get(S, "season.json")]);
  const c = T.ink || inkOf(t);
  const row = SN.table.find((r) => r.team === t);
  const gs = T.games;
  const last = T.hist[T.hist.length - 1];
  const divRows = SN.table.filter((r) => r.division === T.division).sort((x, y) => y.pts - x.pts);
  const won = gs.filter((g) => g.res === "W"), stole = won.filter((g) => g.dtw != null && g.dtw < 0.5), robbed = gs.filter((g) => g.res !== "W" && g.dtw != null && g.dtw >= 0.5);
  const xw = gs.reduce((s, g) => s + (g.dtw ?? 0), 0);
  const X = await teamExtras(t, T, c, IX).catch((e) => { console.error(e); return { topToc: [], top: "", tocs: [], html: "", draw: () => {} }; });
  mount(`<p class="crumb"><a href="/nhl/teams/">Teams</a> · <a href="/nhl/standings/">Standings</a></p>
    <div class="teamhead">${lg(t, "lg huge")}<div><p class="kick">${esc(T.division)} Division</p><h1 style="color:${c}">${esc(T.place)}</h1>
      <p class="lines">${row.w}-${row.l}-${row.otl} · ${row.pts} points (${ord(last[4])} in the NHL) · 3-2-1: ${row.p321} (${ord(last[5])}) · last 10 ${esc(row.l10)} · streak ${esc(row.streak)}</p></div></div>
    <div class="figs"><div><b style="color:${c}">${f1(T.metrics.xg5.v)}%</b><span>5-on-5 expected goal share, ${ord(T.metrics.xg5.rank)} in the NHL</span></div>
      <div><b style="color:${c}">${sgn(T.metrics.gsax.v, 1)}</b><span>Goals saved above expected, ${ord(T.metrics.gsax.rank)}</span></div>
      <div><b style="color:${c}">${won.length} / ${f1(xw)}</b><span>Wins, and wins the play deserved (sum of deserve-to-win)</span></div>
      <div><b style="color:${c}">${stole.length} · ${robbed.length}</b><span>Wins it deserved to lose · losses it deserved to win</span></div></div>
    ${toc([["t-num", "The numbers"], ...X.topToc, ["t-race", "Points race"], ["t-rank", "Rank over time"], ["t-proc", "Process vs results"], ["t-luck", "Finishing and goaltending"], ["t-dtw", "Game by game"], ["t-heat", "Where they shoot"], ...(X.hasRoster ? [] : [["t-play", "Players"]]), ...X.tocs, ["t-log", "Game log"]])}
    ${section("t-num", "The numbers", "Season value, league rank out of 32, the last 10 games with the trend arrow (▲ better lately), and each of the last 10 games.", `<div id="mtab"></div>`)}
    ${X.top}
    ${section("t-race", "The points race", `Points after every game date, ${esc(T.division)} Division. Pick a team to bring it forward.`, `<div class="svgbox" id="race"></div>`)}
    ${section("t-rank", "League rank over the season", "Rank among all 32 teams by points after each date (ties broken by points percentage, then regulation wins). Pick any line.", `<div class="svgbox" id="bump"></div>`)}
    ${section("t-proc", "Process against results", "Rolling 10-game shares at 5-on-5. Expected goals describe the chances; goals are what went in. A gap that lasts usually closes.", `<div class="svgbox" id="proc"></div>`)}
    ${section("t-luck", "Finishing and goaltending", "Running totals over the season: goals scored minus expected goals (shooters), and expected goals against minus goals against (goalies). Above zero = better than the chances.", `<div class="svgbox" id="luck"></div>`)}
    ${section("t-dtw", "Did the result match the play?", "Deserve to win for every game: the chance to win with every shot replayed at average finishing and goaltending. Filled = won, open = lost.", `<div class="svgbox" id="dtw"></div><div class="two"><div><h3>Won while deserving to lose</h3><div id="stole"></div></div><div><h3>Lost while deserving to win</h3><div id="robbed"></div></div></div>`)}
    ${section("t-heat", "Where they shoot from, and where they allow", "Season 5-on-5 expected goals per game by area, compared with the league average.", `<div class="two"><div><h3>Shooting</h3><div class="svgbox" id="hx"></div></div><div><h3>Allowing</h3><div class="svgbox" id="ha"></div></div></div>`)}
    ${X.hasRoster ? "" : section("t-play", "Players", "Skaters by individual expected goals (all situations) and goalies by goals saved above expected, season to date.", `<div class="two"><div id="sk"></div><div id="gk"></div></div>`)}
    ${X.html}
    ${section("t-log", "Every game", "Sort any column. Game pages exist for the last two weeks.", `<div id="log"></div>`)}
    ${X.html ? "" : section("t-next", "Next up", "", `<div class="scroll"><table><tbody>${T.schedule.map((g) => `<tr><td class="l">${esc(fmtDate(g.date, { weekday: "short", month: "short", day: "numeric" }))}</td><td class="l">${g.home ? "vs" : "at"} ${lg(g.opp)} <a href="${href.team(g.opp)}">${esc(place(g.opp) || g.opp)}</a></td><td>${esc(etTime(g.start))}</td></tr>`).join("") || '<tr><td class="l">No games left.</td></tr>'}</tbody></table></div>`)}
    ${note("Expected goals: FP-xG v1. Deserve to win: exact replay of every unblocked, non-empty-net shot. Pregame: house walk-forward win chance (the recap model). Standings rebuilt from final scores. <a href=\"/nhl/models/\">NHL models</a>.")}`);
  // numbers table
  const rows = METRICS.map(([k, lab, fmt]) => ({ k, lab, fmt, m: T.metrics[k] })).filter((r) => r.m);
  table($("#mtab"), [
    { k: "lab", label: "Stat", cls: "l", fmt: (r) => esc(r.lab), sort: (r) => r.lab },
    { k: "v", label: "Season", fmt: (r) => `<b>${esc(r.fmt(r.m.v))}</b>`, sort: (r) => r.m.v },
    { k: "rank", label: "Rank", fmt: (r) => ord(r.m.rank), sort: (r) => -r.m.rank },
    { k: "l10", label: "Last 10", fmt: (r) => `${esc(r.fmt(r.m.l10))} ${arrow(r.m.trend)}`, sort: (r) => r.m.l10 },
    { k: "sp", label: "Game by game", nosort: true, fmt: (r) => (perGame[r.k] ? spark(gs.slice(-10).map(perGame[r.k]), c, { ref: REF[r.k] ?? null }) : "") },
  ], rows, { caption: "Season numbers" });
  // points race
  const div = divRows.map((r) => r.team);
  const pts = {};
  await Promise.all(div.map(async (k) => { const X = k === t ? T : await teamFile(k); pts[k] = X.hist.map(([d, gp, p]) => [Date.parse(d), p]); }));
  const d0 = Date.parse(T.hist[0][0]);
  const mk = (focus) => lines($("#race"), { series: div.map((k) => ({ name: place(k), color: k === focus ? inkOf(k) : HAIR, labelColor: k === focus ? inkOf(k) : MUT, pts: pts[k], width: k === focus ? 3.2 : 1.6, step: true })).sort((x, y) => (x.color === HAIR ? 0 : 1) - (y.color === HAIR ? 0 : 1)), xmin: d0, yfmt: (v) => Math.round(v), label: "Points by date", xticks: monthTicks(T.hist.map((x) => x[0])), endLabels: true });
  mk(t);
  // bump
  const allT = SN.table.map((r) => r.team);
  const series = {}, cols = {}, names = {};
  await Promise.all(allT.map(async (k) => { const X = k === t ? T : await teamFile(k); series[k] = thin(X.hist.map(([d, , , , r]) => [d, r]), 3); cols[k] = inkOf(k); names[k] = place(k); }));
  bump($("#bump"), { series, colors: cols, names, n: 32, xlabels: (d) => fmtDate(d), focus: [t], label: "League rank by points over the season" });
  // process vs results
  lines($("#proc"), { series: [{ name: "xG share", color: c, pts: rolling(gs.map(perGame.xg5), 10).map((v, i) => [i + 1, v]) }, { name: "Goal share", color: MUT, dash: "5 3", pts: rolling(gs.map(perGame.gf5), 10).map((v, i) => [i + 1, v]) }], ref: 50, ymin: 25, ymax: 75, yfmt: (v) => Math.round(v) + "%", label: "Rolling 10-game 5-on-5 xG share and goal share", xticks: [[1, "Game 1"], [Math.min(gs.length, 41), "Game " + Math.min(gs.length, 41)]] });
  // finishing and goaltending
  let sf = 0, sg = 0;
  const fin = gs.map((g, i) => [i + 1, (sf += g.xf != null ? g.gf - g.xf : 0)]), gk = gs.map((g, i) => [i + 1, (sg += g.goalies ? g.goalies.reduce((s, q) => s + q[1], 0) : 0)]);
  lines($("#luck"), { series: [{ name: "Shooters", color: c, pts: fin }, { name: "Goalies", color: MUT, pts: gk, dash: "5 3" }], ref: 0, yfmt: (v) => sgn(v, 0), label: "Goals above expected, running total" });
  // dtw game by game: line through the games, filled markers for wins
  lines($("#dtw"), { series: [{ name: "", color: c, width: 1.2, opacity: 0.5, pts: gs.map((g, i) => [i + 1, g.dtw != null ? 100 * g.dtw : null, `<b>${esc(fmtDate(g.date))} ${g.home ? "vs" : "at"} ${esc(g.opp)}</b><br>${g.gf}-${g.ga} ${g.res}${g.dec !== "REG" ? " (" + g.dec + ")" : ""}<br>Deserve to win ${pc(g.dtw)}`, g.res === "W" ? c : PAPER]), dots: true, r: 4.5 }], ref: 50, ymin: 0, ymax: 100, yfmt: (v) => Math.round(v) + "%", label: "Deserve to win by game", endLabels: false });
  $$("#dtw circle").forEach((x) => x.setAttribute("stroke", c));
  const gl = (arr) => (arr.length ? `<div class="scroll"><table><tbody>${arr.map((g) => `<tr><td class="l">${esc(fmtDate(g.date))}</td><td class="l">${g.home ? "vs" : "at"} ${esc(place(g.opp))}</td><td>${g.gf}-${g.ga}${g.dec !== "REG" ? " " + g.dec : ""}</td><td>${pc(g.dtw)}</td></tr>`).join("")}</tbody></table></div>` : `<p class="sub">None.</p>`);
  $("#stole").innerHTML = gl(stole); $("#robbed").innerHTML = gl(robbed);
  heat($("#hx"), T.heat, "xf", c, "Shooting heat map"); heat($("#ha"), T.heat, "xa", c, "Allowed heat map");
  await X.draw();
  if ($("#sk")) table($("#sk"), [{ k: "name", label: "Skater", cls: "l", fmt: (s) => `<b>${esc(s.name)}</b> <span class="sub">${esc(s.pos)}</span>`, sort: (s) => s.name }, { k: "g", label: "G" }, { k: "ixg", label: "ixG", fmt: (s) => f1(s.ixg) }, { k: "d", label: "G − ixG", fmt: (s) => sgn(s.g - s.ixg, 1), sort: (s) => s.g - s.ixg }, { k: "shots", label: "Shots" }], T.skaters, { sort: "ixg", caption: "Skaters" });
  if ($("#gk")) table($("#gk"), [{ k: "name", label: "Goalie", cls: "l", fmt: (s) => `<b>${esc(s.name)}</b>`, sort: (s) => s.name }, { k: "faced", label: "Unblocked shots" }, { k: "ga", label: "GA" }, { k: "xga", label: "xGA", fmt: (s) => f1(s.xga) }, { k: "gsax", label: "GSAx", fmt: (s) => `<b>${sgn(s.gsax, 1)}</b>` }], T.goalies, { sort: "faced", caption: "Goalies" });
  IX = IX || (await get(S, "index.json"));
  const recapIds = new Set(Object.values(IX.games).flat().filter((g) => g.recap).map((g) => g.id));
  table($("#log"), [
    { k: "date", label: "Date", cls: "l", fmt: (g) => (recapIds.has(g.gid) ? `<a href="${href.game(g.gid)}">${esc(fmtDate(g.date))}</a>` : esc(fmtDate(g.date))) },
    { k: "opp", label: "Opponent", cls: "l", fmt: (g) => `${g.home ? "vs" : "at"} ${esc(place(g.opp))}` },
    { k: "res", label: "Result", fmt: (g) => `<b>${g.res}</b> ${g.gf}-${g.ga}${g.dec !== "REG" ? " " + g.dec : ""}` },
    { k: "xf", label: "xG for", fmt: (g) => f2(g.xf) }, { k: "xa", label: "xG against", fmt: (g) => f2(g.xa) },
    { k: "x5", label: "5v5 xG%", fmt: (g) => f1(perGame.xg5(g)), sort: (g) => perGame.xg5(g) }, { k: "dtw", label: "Deserved", fmt: (g) => pc(g.dtw) }, { k: "pre", label: "Pregame", fmt: (g) => pc(g.pre) },
    { k: "gsax", label: "Goalie GSAx", fmt: (g) => sgn(perGame.gsax(g), 2), sort: (g) => perGame.gsax(g) },
  ], [...gs].reverse(), { caption: "Game log" });
}
function thin(pts, k) { return pts.filter((_, i) => i % k === 0 || i === pts.length - 1); }
function monthTicks(dates) { const out = []; let m = null; dates.forEach((d) => { const mm = d.slice(0, 7); if (mm !== m) { m = mm; out.push([Date.parse(d), fmtDate(d, { month: "short" })]); } }); return out; }

/* ================= STANDINGS ================= */
async function standings() {
  IX = await get(S, "index.json");
  const SN = await get(S, "season.json");
  const st = { mode: localStorage.getItem("fp-nhl-mode") || "pts", group: "div" };
  const key = () => (st.mode === "pts" ? "pts" : "p321");
  const order = (k) => (x, y) => y[k] - x[k] || y[k] / y.gp - x[k] / x.gp || y.rw - x.rw;   // the one order on this page: points, points percentage, regulation wins
  const sortT = (arr) => [...arr].sort(order(key()));
  const playoff = (conf, k) => {
    const T = SN.table.filter((r) => r.conference === conf);
    const divs = [...new Set(T.map((r) => r.division))];
    const top = divs.flatMap((d) => [...T.filter((r) => r.division === d)].sort(order(k)).slice(0, 3).map((r) => r.team));
    const wc = [...T.filter((r) => !top.includes(r.team))].sort(order(k)).slice(0, 2).map((r) => r.team);
    return new Set([...top, ...wc]);
  };
  const draw = () => {
    const groups = st.group === "div" ? ["Atlantic", "Metropolitan", "Central", "Pacific"].map((d) => [d, SN.table.filter((r) => r.division === d)]) : st.group === "conf" ? ["Eastern", "Western"].map((c) => [c + " Conference", SN.table.filter((r) => r.conference === c)]) : [["League", SN.table]];
    const inO = new Set([...playoff("Eastern", "pts"), ...playoff("Western", "pts")]), in3 = new Set([...playoff("Eastern", "p321"), ...playoff("Western", "p321")]);
    const flips = SN.table.filter((r) => inO.has(r.team) !== in3.has(r.team));
    mount(`<p class="kick">NHL · Standings</p><h1>Standings, official and 3-2-1</h1>
      <p class="dek">Official points (2 for any win, 1 for an overtime or shootout loss) next to 3-2-1 (3 for a regulation win, 2 for an overtime or shootout win, 1 for an overtime or shootout loss). Through ${esc(longDate(SN.through))}.</p>
      ${flips.length ? `<p class="callout">Under 3-2-1 the playoff field changes. In: ${flips.filter((r) => in3.has(r.team)).map((r) => tn(r.team)).join(", ")}. Out: ${flips.filter((r) => !in3.has(r.team)).map((r) => tn(r.team)).join(", ")}.</p>` : `<p class="callout">Under 3-2-1 the same 16 teams hold playoff spots today.</p>`}
      <div class="ctl">${seg("mode", [["pts", "Official"], ["p321", "3-2-1"]], st.mode, "Points system")} ${seg("group", [["div", "Division"], ["conf", "Conference"], ["lg", "League"]], st.group, "Group")}</div>
      ${groups.map(([name, rows]) => `<section class="blk"><div class="bh"><h2>${esc(name)}</h2></div><div class="stab" data-g="${esc(name)}"></div></section>`).join("")}
      ${note("Shaded rows: outside a playoff spot under the points system shown. Playoff spots: top three in each division plus two wild cards per conference, ties broken by points percentage, then regulation wins (a simplification of the NHL's full tiebreakers). Deserved wins: the sum of deserve-to-win over every game.")}
      ${section("s-move", "Who climbs and who slips under 3-2-1", "Conference rank by official points (left) and by 3-2-1 points (right). Moved teams are in color.", `<div class="two"><div><h3>Eastern</h3><div class="svgbox" id="slE"></div></div><div><h3>Western</h3><div class="svgbox" id="slW"></div></div></div>`)}
      ${section("s-luck", "Wins against the play", "Each team's wins and the wins its play deserved (sum of deserve-to-win). Above the line: winning more than the chances suggest.", `<div class="svgbox" id="luck"></div>`)}
      ${section("s-race", "The race by division", "Points after every date this season.", `<div class="two">${["Atlantic", "Metropolitan", "Central", "Pacific"].map((d) => `<div><h3>${d}</h3><div class="svgbox race" data-d="${d}"></div></div>`).join("")}</div>`)}
      ${section("s-up", "Biggest upsets this season", "Winners with the lowest pregame chance: the number on the preview page where there is one, and an earlier version of the house model for games before that.", `<div id="ups"></div>`)}`);
    groups.forEach(([name, rows]) => {
      const box = $(`.stab[data-g="${CSS.escape(name)}"]`);
      const set = st.mode === "pts" ? inO : in3;
      table(box, [
        { k: "team", label: "Team", cls: "l", fmt: (r) => `<span class="tw">${lg(r.team)}<a href="${href.team(r.team)}" style="color:${inkOf(r.team)};font-weight:700">${esc(r.place)}</a></span>`, sort: (r) => r.place },
        { k: "gp", label: "GP" }, { k: "rec", label: "W-L-OTL", fmt: (r) => `${r.w}-${r.l}-${r.otl}`, sort: (r) => r.w }, { k: "rw", label: "RW" },
        { k: "pts", label: "PTS", fmt: (r) => `<b>${r.pts}</b>` }, { k: "p321", label: "3-2-1", fmt: (r) => `<b>${r.p321}</b>` },
        { k: "pp", label: "P%", fmt: (r) => (r[key()] / (r.gp * (st.mode === "pts" ? 2 : 3))).toFixed(3).replace(/^0/, ""), sort: (r) => r[key()] / r.gp },
        { k: "diff", label: "Diff", fmt: (r) => sgn(r.gf - r.ga, 0), sort: (r) => r.gf - r.ga },
        { k: "xg", label: "xG share", fmt: (r) => statCell(r.metrics.xg5, f1), sort: (r) => r.metrics.xg5 && r.metrics.xg5.v },
        { k: "gsax", label: "GSAx", fmt: (r) => statCell(r.metrics.gsax, (v) => sgn(v, 1)), sort: (r) => r.metrics.gsax && r.metrics.gsax.v },
        { k: "xw", label: "Wins / deserved", fmt: (r) => `${r.w} / ${f1(r.xpts / 2)}`, sort: (r) => r.w - r.xpts / 2, title: "Actual wins and the sum of deserve-to-win" },
        { k: "l10", label: "L10", fmt: (r) => esc(r.l10), sort: (r) => +r.l10.split("-")[0] }, { k: "streak", label: "Strk" },
      ], sortT(rows), { sort: null, rowAttr: (r) => (set.has(r.team) ? "" : 'class="out"'), caption: name });
    });
    for (const [conf, id] of [["Eastern", "#slE"], ["Western", "#slW"]]) {
      const T = SN.table.filter((r) => r.conference === conf);
      const rO = [...T].sort(order("pts")).map((r) => r.team), r3 = [...T].sort(order("p321")).map((r) => r.team);
      slope($(id), { items: T.map((r) => ({ name: r.place, color: inkOf(r.team), a: rO.indexOf(r.team) + 1, b: r3.indexOf(r.team) + 1 })), aLab: "Official", bLab: "3-2-1", n: T.length, label: `${conf} rank, official vs 3-2-1` });
    }
    scatter($("#luck"), { pts: SN.table.map((r) => { const xw = r.xpts / 2; const d = r.w - xw; return { x: xw, y: r.w, team: r.team, color: inkOf(r.team), hl: Math.abs(d) >= 2.5, label: r.place, tip: `<b>${esc(r.place)}</b><br>${r.w} wins, ${f1(xw)} deserved (${sgn(d, 1)})` }; }), xlab: "Wins the play deserved →", ylab: "↑ Actual wins", sport: S, diag: true, label: "Actual wins against deserved wins" });
    $$(".race").forEach(async (box) => {
      const d = box.dataset.d; const rows = SN.table.filter((r) => r.division === d);
      const ser = await Promise.all(rows.map(async (r) => { const X = await teamFile(r.team); return { name: r.place, color: inkOf(r.team), pts: X.hist.map(([dd, , p, p3]) => [Date.parse(dd), st.mode === "pts" ? p : p3]), step: true, width: 2 }; }));
      lines(box, { series: ser, yfmt: (v) => Math.round(v), label: `${d} points race`, h: 260, xmin: ser[0].pts[0][0], xticks: monthTicks(SN.dates || []).filter((t) => t[0] > ser[0].pts[0][0]) });
    });
    table($("#ups"), [{ k: "date", label: "Date", cls: "l", fmt: (u) => esc(fmtDate(u.date)) }, { k: "g", label: "Game", cls: "l", fmt: (u) => `${esc(place(u.away))} ${u.as_}, ${esc(place(u.home))} ${u.hs}${u.dec !== "REG" ? " (" + u.dec + ")" : ""}`, nosort: true },
      { k: "winner_pre", label: "Winner's pregame chance", fmt: (u) => pc(u.winner_pre) }, { k: "dtw", label: "Winner deserved", fmt: (u) => pc(u.hs > u.as_ ? u.dtw_home : 1 - u.dtw_home), sort: (u) => (u.hs > u.as_ ? u.dtw_home : 1 - u.dtw_home) }],
      SN.upsets.slice(0, 15), { sort: "winner_pre", desc: false, caption: "Biggest upsets" });
    bindSeg("mode", (v) => { st.mode = v; localStorage.setItem("fp-nhl-mode", v); draw(); });
    bindSeg("group", (v) => { st.group = v; draw(); });
  };
  draw();
}

export const views = { today, previews, games, teams, standings, ...deep };
