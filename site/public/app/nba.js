/* NBA section: tonight's slate, previews, game pages, teams, standings. Data: /data/nba/ (site/scripts/export/nba_season.py). */
import {
  $, $$, esc, ord, pc, f1, f2, f3, sgn, half, lineTxt, plural, fmtDate, longDate, qs, mean, get, tryGet, logo, INK, MUT, HAIR, ACC, PAPER, mix,
  el, txt, responsive, svgIn, path, hoverable, arrow, spark, statCell, toc, seg, section, note, table, wpChart, lines, bump, scatter,
  mount, bindSeg, dayStrip, scrollStripToEnd, empty,
} from "./core.js";

const S = "nba";
let IX = null;
const lg = (t, cls) => logo(S, t, cls);
const nick = (t) => (IX && IX.teams[t] && IX.teams[t].name) || t;
const place = (t) => (IX && IX.teams[t] && IX.teams[t].place) || t;
const inkOf = (t, g) => (g && g.ink && g.ink[t]) || (IX && IX.teams[t] && IX.teams[t].ink) || INK;
const tn = (t, g, s) => `<b class="tn" style="color:${inkOf(t, g)}">${esc(s ?? nick(t))}</b>`;
const href = { game: (id) => `/nba/games/?id=${id}`, preview: (id) => `/nba/previews/?id=${id}`, team: (t) => `/nba/teams/?t=${t}`, day: (d) => `/nba/?d=${d}` };
const tipTime = (s) => (s ? `${s} ${+String(s).split(":")[0] >= 11 && +String(s).split(":")[0] !== 12 ? "AM" : "PM"} ET` : "");
const etFromUTC = (s) => (s ? new Date(s + (s.endsWith("Z") ? "" : "Z")).toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", timeZone: "America/New_York" }) + " ET" : "");
const qLab = (el_) => (el_ < 48 ? `Q${Math.floor(el_ / 12) + 1}` : `OT${Math.floor((el_ - 48) / 5) + 1}`);
const clock = (el_) => { const q = el_ < 48 ? Math.floor(el_ / 12) : 4 + Math.floor((el_ - 48) / 5); const len = q < 4 ? 12 : 5; const start = q < 4 ? q * 12 : 48 + (q - 4) * 5; const left = len - (el_ - start); const m = Math.floor(left), s = Math.round((left - m) * 60); return `${qLab(el_)} ${m}:${String(s === 60 ? 59 : s).padStart(2, "0")}`; };
const MET = ["net", "ortg", "drtg", "efg", "tovr", "orbr", "ftr", "pace", "fpm"];
const fm = (k, v) => (v == null ? "-" : ["efg", "tovr", "orbr", "ftr"].includes(k) ? f1(100 * v) + "%" : k === "net" || k === "fpm" ? sgn(v, 1) : f1(v));
const perGame = { net: (g) => g.ortg - g.drtg, ortg: (g) => g.ortg, drtg: (g) => g.drtg, efg: (g) => g.efg, tovr: (g) => g.tovr, orbr: (g) => g.orbr, ftr: (g) => g.ftr, pace: (g) => g.poss, fpm: (g) => g.xm };
const REF = { net: 0, fpm: 0 };
const base = async () => { IX = IX || (await get(S, "index.json")); };

/* ================= TODAY ================= */
function card(g) {
  if (g.hs == null) {
    const fav = g.p_home >= 0.5 ? g.home : g.away;
    return `<a class="card" href="${href.preview(g.id)}"><div class="lg2"><span>${esc(tipTime(g.time))}${g.tv ? " · " + esc(g.tv) : ""}</span><span>${g.gotn ? "GAME OF THE NIGHT" : "PREVIEW"}</span></div>
      <div class="tr">${lg(g.away)}${tn(g.away, g)}<span></span></div><div class="tr">${lg(g.home)}${tn(g.home, g)}<span></span></div>
      <p>Modeled winner: <b style="color:${inkOf(fav, g)}">${esc(nick(fav))} ${pc(Math.max(g.p_home, 1 - g.p_home))}</b>${g.line ? ` · Market ${esc(g.line)}` : ""}</p></a>`;
  }
  const hw = g.hs > g.as_, w = hw ? g.home : g.away;
  return `<a class="card" href="${g.page ? href.game(g.id) : href.team(g.home)}"><div class="lg2"><span>${esc(etFromUTC(g.start))}</span><span>FINAL${g.ot ? " / " + (g.ot > 1 ? g.ot : "") + "OT" : ""}</span></div>
    <div class="tr${hw ? " lose" : ""}">${lg(g.away)}${tn(g.away, g)}<span class="sc">${g.as_}</span></div>
    <div class="tr${hw ? "" : " lose"}">${lg(g.home)}${tn(g.home, g)}<span class="sc">${g.hs}</span></div>
    <div class="meta">${g.pre_home != null ? `<span>Pregame: <b style="color:${inkOf(g.pre_home >= 0.5 ? g.home : g.away, g)}">${esc(nick(g.pre_home >= 0.5 ? g.home : g.away))} ${pc(Math.max(g.pre_home, 1 - g.pre_home))}</b></span>` : ""}
    ${g.low != null ? `<span>${esc(nick(w))} lowest: <b>${pc(g.low)}</b></span>` : ""}</div></a>`;
}
async function today() {
  await base();
  const days = IX.days; let d = qs("d"); if (!days.includes(d)) d = days.includes(IX.today) ? IX.today : days[days.length - 1];
  const gs = IX.games[d] || [], up = gs.filter((g) => g.hs == null), fin = gs.filter((g) => g.hs != null);
  const comeback = fin.filter((g) => g.low != null).sort((a, b) => a.low - b.low)[0];
  mount(`<p class="kick">NBA · ${d === IX.today ? "Tonight" : "Scores"}</p><h1>${esc(longDate(d))}</h1>
    <p class="dek">${up.length ? `${plural(up.length, "game")} on the slate. ` : ""}${comeback && comeback.low < 0.2 ? `Biggest comeback: ${tn(comeback.hs > comeback.as_ ? comeback.home : comeback.away, comeback)} won after falling to a ${pc(comeback.low)} chance.` : ""}</p>
    ${dayStrip(days.slice(-21), d, href.day, (x) => `${(IX.games[x] || []).length} games`)}
    <div class="ctl"><label class="pick">Any date <input type="date" id="dpick" min="${days[0]}" max="${days[days.length - 1]}" value="${d}"></label></div>
    <div class="cards">${[...up, ...fin].map(card).join("") || empty("No NBA games this day.")}</div>
    ${note("Pregame and modeled winner: house team ratings with rest, travel and the injury report. Lowest: the winner's lowest win chance during the game. Every game this season has a full page.")}`);
  scrollStripToEnd();
  $("#dpick").addEventListener("change", (e) => { if (days.includes(e.target.value)) location.href = href.day(e.target.value); });
}

/* ================= PREVIEWS ================= */
async function previews() {
  await base();
  const id = qs("id");
  if (id) return previewPage(id);
  const gs = (IX.games[IX.today] || []).filter((g) => g.hs == null);
  mount(`<p class="kick">NBA · Previews</p><h1>Tonight's previews</h1><p class="dek">The modeled winner and projected score, both teams' numbers with league rank and last-10 trend, rest, injuries and how each has played lately.</p>
    <div class="cards">${gs.map(card).join("") || empty("No previews today. Previews are built for the day's slate each morning.")}</div>`);
}
async function previewPage(id) {
  const P = await get(S, `previews/${id}.json`);
  const a = P.away, h = P.home, ca = P.ink[a], ch = P.ink[h], A = P.teams[a], H = P.teams[h];
  const [TA, TH] = await Promise.all([get(S, `teams/${a}.json`), get(S, `teams/${h}.json`)]);
  const fav = P.p_home >= 0.5 ? h : a, pf = Math.max(P.p_home, 1 - P.p_home);
  const SL = TA.stat_labels;
  const row = (k) => { const x = A.metrics[k], y = H.metrics[k]; if (!x || !y) return ""; const e = x.rank < y.rank ? a : y.rank < x.rank ? h : null;
    return `<tr><td class="l">${esc(SL[k].label)}</td><td><b style="${e === a ? `color:${ca}` : ""}">${esc(fm(k, x.v))}</b> <span class="rk">${ord(x.rank)}</span></td><td class="l10">${esc(fm(k, x.l10))} ${arrow(x.trend)}</td><td>${spark(A.last.map(perGame[k]), ca, { ref: REF[k] ?? null })}</td>
      <td><b style="${e === h ? `color:${ch}` : ""}">${esc(fm(k, y.v))}</b> <span class="rk">${ord(y.rank)}</span></td><td class="l10">${esc(fm(k, y.l10))} ${arrow(y.trend)}</td><td>${spark(H.last.map(perGame[k]), ch, { ref: REF[k] ?? null })}</td></tr>`; };
  const inj = (arr) => (arr.length ? `<ul class="plain">${arr.map(([n, s]) => `<li><b>${esc(n)}</b>, ${esc(s)}</li>`).join("")}</ul>` : `<p class="sub">No one listed.</p>`);
  const form = (T) => T.last.map((g) => `<span class="${g.res === "W" ? "W" : ""}" title="${esc(g.date)} ${g.home ? "vs" : "at"} ${esc(g.opp)} ${g.pf}-${g.pa}">${g.res}</span>`).join("");
  mount(`<p class="crumb"><a href="/nba/previews/">Previews</a> · <a href="${href.day(P.date)}">${esc(longDate(P.date))}</a> · <a href="${href.team(a)}">${esc(nick(a))}</a> · <a href="${href.team(h)}">${esc(nick(h))}</a></p>
    <p class="kick">${P.gotn ? "Game of the night · " : ""}${esc(tipTime(P.time))}${P.tv ? " · " + esc(P.tv) : ""}</p>
    <div class="score"><span>${lg(a, "lg big")}${tn(a, P)}</span><span class="at">at</span><span>${lg(h, "lg big")}${tn(h, P)}</span></div>
    <p class="lines">${esc(nick(a))} ${esc(A.record)} · ${esc(nick(h))} ${esc(H.record)}${P.b2b && P.b2b.length ? ` · Second night of a back-to-back: ${P.b2b.map((t) => esc(nick(t))).join(", ")}` : ""}</p>
    <div class="picks"><div><span class="lab">Modeled winner</span><b style="color:${P.ink[fav]}">${esc(nick(fav))} ${pc(pf)}</b><span>${esc(nick(fav === h ? a : h))} ${pc(1 - pf)}</span></div>
      <div><span class="lab">Projected score</span><b>${esc(nick(a))} ${P.score_away}, ${esc(nick(h))} ${P.score_home}</b><span>Fine Print line ${half(P.margin) === 0 ? "Pick'em" : `${esc(nick(P.margin > 0 ? h : a))} by ${lineTxt(P.margin)}`} · total ${lineTxt(P.total)}</span></div>
      ${P.line ? `<div><span class="lab">Market</span><b>${esc(P.line)}</b><span>For comparison only</span></div>` : ""}</div>
    ${toc([["b-match", "Matchup"], ["b-trend", "Season trends"], ["b-inj", "Injuries"], ["b-form", "Form"]])}
    ${section("b-match", "The matchup", "League rank out of 30, the last 10 games with trend, and those 10 games one by one.", `<div class="scroll"><table class="mt"><thead><tr><th class="l"></th><th colspan="3" style="color:${ca}">${esc(nick(a))}</th><th colspan="3" style="color:${ch}">${esc(nick(h))}</th></tr><tr><th class="l">Stat</th><th>Season</th><th>Last 10</th><th>Game by game</th><th>Season</th><th>Last 10</th><th>Game by game</th></tr></thead><tbody>${MET.map(row).join("")}</tbody></table></div>`)}
    ${section("b-trend", "How their seasons have gone", "Net rating, rolling 10 games, and the house rating (points better than average) after each date.", `<div class="two"><div><h3>Net rating, rolling 10 games</h3><div class="svgbox" id="tr-n"></div></div><div><h3>House rating</h3><div class="svgbox" id="tr-r"></div></div></div>`)}
    ${section("b-inj", "Injuries", "From the morning injury report", `<div class="two"><div><h3>${tn(a, P)}</h3>${inj(P.inj_away)}</div><div><h3>${tn(h, P)}</h3>${inj(P.inj_home)}</div></div>`)}
    ${section("b-form", "Last 10", "", `<p class="tw">${tn(a, P)} <span class="form">${form(A)}</span></p><p class="tw">${tn(h, P)} <span class="form">${form(H)}</span></p>${P.h2h && P.h2h.length ? `<h3>This season's meetings</h3><ul class="plain">${P.h2h.map(([d, home, away, hs, as]) => `<li>${esc(fmtDate(d))}: ${esc(away)} ${as}, ${esc(home)} ${hs}</li>`).join("")}</ul>` : ""}`)}
    ${note("House pregame model: team ratings from margin and shot quality, home court, rest and the injury report. Methods: <a href=\"/nba/models/\">NBA models</a>.")}`);
  const roll = (T) => T.games.map((g, i, arr) => [i + 1, arr.length && i >= 4 ? mean(arr.slice(Math.max(0, i - 9), i + 1).map(perGame.net)) : null]);
  lines($("#tr-n"), { series: [{ name: nick(a), color: ca, pts: roll(TA) }, { name: nick(h), color: ch, pts: roll(TH) }], ref: 0, yfmt: (v) => sgn(v, 0), label: "Rolling 10-game net rating" });
  lines($("#tr-r"), { series: [{ name: nick(a), color: ca, pts: TA.rating.map(([d, v]) => [Date.parse(d), v]) }, { name: nick(h), color: ch, pts: TH.rating.map(([d, v]) => [Date.parse(d), v]) }], xmin: Date.parse(TA.rating[0][0]), ref: 0, yfmt: (v) => sgn(v, 0), label: "House rating by date" });
}

/* ================= GAME PAGES ================= */
async function games() {
  await base();
  const id = qs("id");
  if (id) return gamePage(id);
  const days = IX.days.filter((d) => (IX.games[d] || []).some((g) => g.page)); let d = qs("d"); if (!days.includes(d)) d = days[days.length - 1];
  mount(`<p class="kick">NBA · Games</p><h1>Game breakdowns</h1><p class="dek">Every game this season has a page: how the win chance moved, where every shot came from against what it was worth, the runs, the four factors, the rotation and who swung it.</p>
    ${dayStrip(days.slice(-28), d, (x) => `/nba/games/?d=${x}`, (x) => `${(IX.games[x] || []).filter((g) => g.page).length} games`)}
    <div class="ctl"><label class="pick">Any date <input type="date" id="dpick" min="${days[0]}" max="${days[days.length - 1]}" value="${d}"></label></div>
    <section class="blk"><div class="bh"><h2>${esc(longDate(d))}</h2></div><div class="cards">${IX.games[d].filter((g) => g.page).map(card).join("")}</div></section>`);
  scrollStripToEnd();
  $("#dpick").addEventListener("change", (e) => { if (days.includes(e.target.value)) location.href = `/nba/games/?d=${e.target.value}`; });
}

const lastName = (n) => { const p = n.split(" "); while (p.length > 1 && /^(Jr\.?|Sr\.?|II|III|IV|V)$/.test(p[p.length - 1])) p.pop(); return p[p.length - 1]; };
function court(svg, w, s, X, Y) {
  const g = el("g", { fill: "none", stroke: "#8C8275", "stroke-width": 1.2 }, svg);
  el("rect", { x: X(0), y: Y(41.75), width: 50 * s, height: 47 * s, fill: "#FBF8F2", stroke: INK, "stroke-width": 1.5 }, g);
  el("rect", { x: X(17), y: Y(13.75), width: 16 * s, height: 19 * s }, g);
  el("circle", { cx: X(25), cy: Y(13.75), r: 6 * s }, g);
  el("circle", { cx: X(25), cy: Y(0), r: 0.75 * s, stroke: ACC }, g);
  el("line", { x1: X(22), x2: X(28), y1: Y(-1.25), y2: Y(-1.25), stroke: INK }, g);
  el("path", { d: `M${X(21)},${Y(0)} A${4 * s},${4 * s} 0 0 0 ${X(29)},${Y(0)}` }, g);
  const yc = Math.sqrt(23.75 ** 2 - 22 ** 2);
  el("path", { d: `M${X(3)},${Y(-5.25)} L${X(3)},${Y(yc)} A${23.75 * s},${23.75 * s} 0 0 0 ${X(47)},${Y(yc)} L${X(47)},${Y(-5.25)}` }, g);
  el("path", { d: `M${X(19)},${Y(41.75)} A${6 * s},${6 * s} 0 0 0 ${X(31)},${Y(41.75)}` }, g);
}
async function gamePage(id) {
  const G = await get(S, `games/${id}.json`);
  const h = G.home, a = G.away, ca = G.ink[a], ch = G.ink[h], nm = (t) => G.names[t].name;
  const win = G.score[h] > G.score[a] ? h : a, lose = win === h ? a : h;
  const sh = G.shots.map(([team, t, pts, made, xfg, x, y, dist, fam, per]) => ({ team, t, pts, made, xfg, x, y, dist, fam, per }));
  const fams = [...new Set(sh.map((s) => s.fam))];
  const pers = [...new Set(sh.map((s) => s.per))].sort();
  const st = { team: a, per: "all", view: "hex", fam: "all" };
  const box = G.box;
  const pname = Object.fromEntries(box.map((b) => [b.id, b.name]));
  const wl = G.wp, end = G.end;
  const lowW = Math.min(...wl.map((p) => (win === h ? p[1] : 1 - p[1])));
  const RL = G.rarity;
  const rar = [["Lowest win chance for the winner", pc(lowW), RL.p_low], ["Total swing in win chance", f1(RL.swing) + " games' worth", RL.p_swing], ["Win-chance swings, last 5 minutes", f1(RL.late) + " games' worth", RL.p_late], ["Biggest single play", pc(RL.big), RL.p_big]];
  const qrow = (t) => `<tr><td class="l tm"><span class="tw">${lg(t)}${tn(t, G)}</span></td>${G.lines[t].map((v) => `<td>${v}</td>`).join("")}<td><b>${G.score[t]}</b></td><td>${f1(G.xpts[t].xpts)}</td><td>${f1(100 * G.team[t].efg)}%</td><td>${Math.round(G.team[t].poss)}</td><td>${f1(G.team[t].ortg)}</td></tr>`;
  const FF = [["efg", "Shooting (eFG%)"], ["tovr", "Turnovers"], ["orbr", "Offensive rebounds"], ["ftr", "Free throws"]];
  const ff = FF.map(([k, l]) => { const v = G.ff[win][k]; return `<tr><td class="l">${l}</td><td>${fm(k, G.team[a][k])}</td><td>${fm(k, G.team[h][k])}</td><td style="color:${v >= 0 ? G.ink[win] : G.ink[lose]}"><b>${Math.round(Math.abs(v))}</b> to the ${esc(nm(v >= 0 ? win : lose))}</td></tr>`; }).join("");
  mount(`<p class="crumb"><a href="/nba/games/?d=${G.date}">Games</a> · <a href="${href.day(G.date)}">${esc(longDate(G.date))}</a> · <a href="${href.team(a)}">${esc(nm(a))}</a> · <a href="${href.team(h)}">${esc(nm(h))}</a></p>
    <p class="kick">Final${end > 48 ? " in overtime" : ""} · ${esc(longDate(G.date))}</p>
    <div class="score"><span>${lg(win, "lg big")}${tn(win, G, nm(win) + " " + G.score[win])}</span><span>${lg(lose, "lg big")}${tn(lose, G, nm(lose) + " " + G.score[lose])}</span></div>
    <p class="lines">${esc(nm(h))} ${esc(G.records[h])} · ${esc(nm(a))} ${esc(G.records[a])} · Pregame: ${esc(nm(G.pre.p_home >= 0.5 ? h : a))} ${pc(Math.max(G.pre.p_home, 1 - G.pre.p_home))}</p>
    ${toc([["g-box", "Box"], ["g-swing", "How it swung"], ["g-shots", "Shot chart"], ["g-seq", "Points vs expected"], ["g-runs", "Runs"], ["g-ff", "Four factors"], ["g-rot", "Rotation"], ["g-play", "Players"], ["g-rare", "How rare"]])}
    ${section("g-box", "The box", "Points by quarter, expected points from shot quality, shooting, possessions and offensive rating", `<div class="scroll"><table><thead><tr><th class="l"></th>${G.lines[a].map((_, i) => `<th>${i < 4 ? "Q" + (i + 1) : "OT" + (i - 3)}</th>`).join("")}<th>F</th><th title="Expected points from shot quality and free throws">xPts</th><th>eFG%</th><th>Poss</th><th>Pts/100</th></tr></thead><tbody>${qrow(a)}${qrow(h)}</tbody></table></div>`)}
    ${section("g-swing", "How it swung", "Win chance through the game. Drag across the chart or use the arrow keys. Numbered dots are the biggest plays.",
      `<div class="figs" style="margin-top:0"><div><b style="color:${G.ink[win]}">${pc(win === h ? G.pre.p_home : 1 - G.pre.p_home)}</b><span>Pregame chance for the ${esc(nm(win))}</span></div><div><b>${pc(lowW)}</b><span>Their lowest point</span></div><div><b>${G.runs[0] ? G.runs[0].pts + "-0" : "-"}</b><span>Biggest run${G.runs[0] ? `, ${esc(nm(G.runs[0].team))}` : ""}</span></div></div>
       <div class="readout" id="wpread" aria-live="polite"></div><div class="svgbox" id="wp"></div>
       <div class="scroll"><table><thead><tr><th class="l">Time</th><th class="l">Play</th><th>Score</th><th>Win chance swing</th></tr></thead><tbody>${G.moments.slice().sort((x, y) => x.el - y.el).map((m) => `<tr class="row" tabindex="0" data-el="${m.el}"><td class="l">${esc(clock(m.el))}</td><td class="l wrap">${tn(m.team, G, "")}${esc(m.text)}</td><td>${m.as_}-${m.hs}</td><td style="color:${m.d >= 0 ? ch : ca}">${esc(nm(m.d >= 0 ? h : a))} ${sgn(Math.abs(m.d) * 100, 0)}%</td></tr>`).join("")}</tbody></table></div>`)}
    ${section("g-shots", "Where the shots came from", "Hexagons: size is how many shots. Team color means more points per shot than those shots usually return, gray means fewer, and darker means a bigger gap. Switch to every shot to see makes and misses.",
      `<div class="ctl">${seg("team", [[a, nm(a)], [h, nm(h)]], a, "Team")} ${seg("per", [["all", "Game"], ...pers.map((p) => [String(p), p <= 4 ? "Q" + p : "OT"])], "all", "Period")} ${seg("view", [["hex", "Hot and cold"], ["dots", "Every shot"]], "hex", "View")}</div>
       <div class="two"><div><div class="svgbox" id="court"></div></div><div><div id="shotsum"></div><div id="famtab"></div></div></div>`)}
    ${section("g-seq", "Points against expected points", "Running points (solid) and expected points (dashed), ending on the possession replay total the recap prints. A gap means shooting ran hot or cold.", `<div class="svgbox" id="seq"></div>`)}
    ${section("g-runs", "The runs", "Scoring runs of 8 or more unanswered points", `<div class="scroll"><table><thead><tr><th class="l">Team</th><th>Run</th><th class="l">When</th><th>Score before</th><th>Score after</th></tr></thead><tbody>${G.runs.map((r) => `<tr class="row" tabindex="0" data-el="${r.el0}"><td class="l">${tn(r.team, G)}</td><td><b>${r.pts}-0</b></td><td class="l">${esc(clock(r.el0))} to ${esc(clock(r.el1))}</td><td>${r.as0}-${r.hs0}</td><td>${r.as1}-${r.hs1}</td></tr>`).join("")}</tbody></table></div>`)}
    ${section("g-ff", "The four factors", "Each team's number, and how many points of the final margin each factor explains (Dean Oliver's four factors).", `<div class="scroll"><table><thead><tr><th class="l"></th><th style="color:${ca}">${esc(nm(a))}</th><th style="color:${ch}">${esc(nm(h))}</th><th class="l">Points of the margin</th></tr></thead><tbody>${ff}</tbody></table></div>`)}
    ${section("g-rot", "The rotation", "Each line is a stint on the floor, colored by the score while he was out there. Hover for the stint.", `<div class="ctl">${seg("rot", [[a, nm(a)], [h, nm(h)]], win, "Team")}</div><div class="svgbox" id="rot"></div>`)}
    ${section("g-play", "Every player", "Game Score and win probability added. Sort any column.", `<div id="boxtab"></div>`)}
    ${section("g-rare", "How rare was it", `Each measure against all ${RL.n} games this season: the share of games that were at least this wild. A smaller share means a rarer game.`, `<div class="scroll"><table style="max-width:620px"><tbody>${rar.map(([l, v, p]) => `<tr><td class="l">${l}</td><td><b>${v}</b></td><td>${p != null ? `${pc(p)} of games` : ""}</td></tr>`).join("")}</tbody></table></div>`)}
    ${note("Win probability: house in-game model on ESPN play-by-play. Shot value: house expected field-goal model by distance, angle and shot type. Game Score: John Hollinger's formula. Methods: <a href=\"/nba/models/\">NBA models</a>.")}`);
  // WP
  const ser = wl.map(([t, p, hs, as_]) => [t, p, hs, as_]);
  const big = G.moments.slice().sort((x, y) => Math.abs(y.d) - Math.abs(x.d)).slice(0, 5);
  const ticks = [[0, "Q1", 12], [12, "Q2", 24], [24, "Q3", 36], [36, "Q4", 48]]; for (let o = 48; o < end; o += 5) ticks.push([o, "OT", o + 5]);
  const read = (s0, t) => { const s = [...s0]; if (t < end - 0.001) s[1] = Math.max(0.001, Math.min(0.999, s[1]));   // never 0 or 100% before the end
    $("#wpread").innerHTML = `<b>${esc(clock(Math.min(t, end - 0.001)))}</b> · ${esc(nm(a))} ${s[3]}, ${esc(nm(h))} ${s[2]}<br><span style="color:${s[1] >= 0.5 ? ch : ca}">${esc(nm(s[1] >= 0.5 ? h : a))} ${pc(Math.max(s[1], 1 - s[1]))} to win</span>`; };
  const W = wpChart($("#wp"), { series: ser, end, ticks, home: nm(h), away: nm(a), ch, ca, marks: big.map((m, i) => ({ t: m.el, p: m.after, n: i + 1, color: G.ink[m.team], label: `<b>${esc(clock(m.el))}</b> ${esc(m.text)}` })), read });
  read(ser[ser.length - 1], end);
  $$("[data-el]").forEach((r) => { const go = () => { W.go(+r.dataset.el); $("#wp").scrollIntoView({ block: "nearest", behavior: "smooth" }); }; r.addEventListener("click", go); r.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); }); });
  // shot chart
  const drawShots = () => {
    const S_ = sh.filter((s) => s.team === st.team && (st.per === "all" || String(s.per) === st.per));
    const c = G.ink[st.team];
    $("#court")._w = 0;
    responsive($("#court"), (w) => {
      const s = w / 52, H = 48 * s + 4; const svg = svgIn($("#court"), w, H, `${nm(st.team)} shot chart`);
      const X = (x) => s + x * s, Y = (y) => 2 + (41.75 - y) * s;
      court(svg, w, s, X, Y);
      const cid = "crt" + Math.random().toString(36).slice(2, 7); const cp = el("clipPath", { id: cid }, el("defs", {}, svg)); el("rect", { x: X(0), y: Y(41.75), width: 50 * s, height: 47 * s }, cp);
      const gg = el("g", { "clip-path": `url(#${cid})` }, svg);
      if (st.view === "dots") {
        S_.forEach((q) => { const d = el("circle", { cx: X(q.x), cy: Y(Math.min(q.y, 40)), r: Math.max(3, 1.1 * s), fill: q.made ? c : PAPER, stroke: c, "stroke-width": 1.6 }, gg);
          hoverable(d, `<b>${esc(clock(q.t))}</b> · ${q.made ? "Made" : "Missed"} ${q.pts === 3 ? "three" : "two"}<br>${esc(q.fam)}, ${Math.round(q.dist)} ft · usually goes in ${pc(q.xfg)}`); });
      } else {
        const R = 2.6, hw = Math.sqrt(3) * R, bins = {};
        S_.forEach((q) => { const yy = Math.min(q.y, 40); const row = Math.round(yy / (1.5 * R)); const col = Math.round((q.x - (row % 2 ? hw / 2 : 0)) / hw); const k = row + ":" + col; (bins[k] = bins[k] || { row, col, s: [] }).s.push(q); });
        const mx = Math.max(1, ...Object.values(bins).map((b) => b.s.length));
        Object.values(bins).forEach((b) => { const cx = b.col * hw + (b.row % 2 ? hw / 2 : 0), cy = b.row * 1.5 * R;
          const n = b.s.length, pts = b.s.reduce((z, q) => z + q.made * q.pts, 0), xp = b.s.reduce((z, q) => z + q.xfg * q.pts, 0), d = (pts - xp) / n;
          const r = R * s * (0.35 + 0.65 * Math.sqrt(n / mx));
          const hex = Array.from({ length: 6 }, (_, i) => { const an = Math.PI / 6 + i * Math.PI / 3; return [X(cx) + r * Math.cos(an), Y(cy) + r * Math.sin(an)]; });
          const col = d >= 0 ? mix(c, Math.min(1, 0.35 + d * 0.6)) : mix("#7A746C", Math.min(1, 0.35 - d * 0.6));
          const p = el("path", { d: path(hex) + "Z", fill: col, stroke: PAPER, "stroke-width": 1 }, gg);
          hoverable(p, `<b>${n} shot${n > 1 ? "s" : ""}</b> · ${b.s.filter((q) => q.made).length} made<br>${f2(pts / n)} points per shot, usually ${f2(xp / n)}`); });
      }
    });
    const made = S_.filter((q) => q.made), pts = made.reduce((z, q) => z + q.pts, 0), xp = S_.reduce((z, q) => z + q.xfg * q.pts, 0);
    $("#shotsum").innerHTML = `<div class="figs" style="margin-top:0"><div><b style="color:${c}">${made.length}/${S_.length}</b><span>Field goals</span></div><div><b style="color:${c}">${pts}</b><span>Points from shots, against ${f1(xp)} expected</span></div></div>`;
    const fr = fams.map((f) => { const z = S_.filter((q) => q.fam === f); return { f, n: z.length, m: z.filter((q) => q.made).length, x: z.reduce((s2, q) => s2 + q.xfg, 0) }; }).filter((r) => r.n);
    table($("#famtab"), [{ k: "f", label: "Shot type", cls: "l", fmt: (r) => esc(r.f.charAt(0).toUpperCase() + r.f.slice(1)) }, { k: "n", label: "Shots" }, { k: "m", label: "Made" }, { k: "pct", label: "FG%", fmt: (r) => pc(r.m / r.n), sort: (r) => r.m / r.n }, { k: "x", label: "Expected", fmt: (r) => pc(r.x / r.n), sort: (r) => r.x / r.n }], fr, { sort: "n", caption: "Shots by type" });
  };
  drawShots();
  bindSeg("team", (v) => { st.team = v; drawShots(); }); bindSeg("per", (v) => { st.per = v; drawShots(); }); bindSeg("view", (v) => { st.view = v; drawShots(); });
  // running points vs expected
  const run = (t) => { const ev = [...sh.filter((q) => q.team === t).map((q) => [q.t, q.made * q.pts, q.xfg * q.pts]), ...G.ft.filter((f) => f[0] === t).map((f) => [f[1], f[2], G.xpts[t].ft_x / Math.max(1, G.xpts[t].fta)])].sort((x, y) => x[0] - y[0]);
    let p = 0, x = 0; const P_ = [[0, 0]], X_ = [[0, 0]]; ev.forEach(([tt, pp, xx]) => { p += pp; x += xx; P_.push([tt, p]); X_.push([tt, x]); }); P_.push([end, p]); X_.push([end, x]);
    // the dashed line ends on the recap's expected points (possession replay); each shot keeps its share of the total
    const tot = G.xpts[t] && G.xpts[t].xpts, k = tot && x > 0 ? tot / x : 1; return [P_, X_.map(([tt, v]) => [tt, v * k])]; };
  const [pa, xa] = run(a), [ph, xh] = run(h);
  lines($("#seq"), { series: [{ name: nm(a), color: ca, pts: pa, step: true }, { name: nm(a) + " expected", label: `Expected ${Math.round(xa[xa.length - 1][1])}`, color: ca, pts: xa, dash: "5 4", width: 1.6 }, { name: nm(h), color: ch, pts: ph, step: true }, { name: nm(h) + " expected", label: `Expected ${Math.round(xh[xh.length - 1][1])}`, color: ch, pts: xh, dash: "5 4", width: 1.6 }],
    xmax: end, ymin: 0, yfmt: (v) => Math.round(v), label: "Running points and expected points", xticks: [[12, "Q2"], [24, "Q3"], [36, "Q4"], ...(end > 48 ? [[48, "OT"]] : [])] });
  // rotation
  const drawRot = (team) => {
    const B = box.filter((b) => b.team === team && b.min && +b.min > 0).sort((x, y) => (y.starter - x.starter) || (+y.min - +x.min));
    const ST = G.stints.filter((s) => s[0] === team);
    $("#rot")._w = 0;
    responsive($("#rot"), (w) => {
      const rowH = 22, m = { l: 130, r: 10, t: 10, b: 24 }, H = m.t + m.b + B.length * rowH;
      const svg = svgIn($("#rot"), w, H, `${nm(team)} rotation`);
      const X = (t) => m.l + (w - m.l - m.r) * t / end;
      [12, 24, 36, 48].forEach((q) => { if (q < end) el("line", { x1: X(q), x2: X(q), y1: m.t, y2: H - m.b, stroke: HAIR }, svg); });
      ["Q1", "Q2", "Q3", "Q4"].forEach((l, i) => txt(svg, X(i * 12 + 6), H - 6, l, { "text-anchor": "middle", "font-size": 11 }));
      B.forEach((b, i) => { const y = m.t + i * rowH + rowH / 2; txt(svg, m.l - 8, y + 4, `${lastName(b.name)} ${b.min}`, { "text-anchor": "end", "font-size": 12, fill: INK, "font-weight": b.starter ? 700 : 400 });
        el("line", { x1: m.l, x2: w - m.r, y1: y, y2: y, stroke: "#E6DECF" }, svg);
        ST.filter((s) => s[1] === b.id).forEach(([, , on, off, pf, pa_]) => { const d = pf - pa_; const ln = el("line", { x1: X(on), x2: Math.max(X(on) + 2, X(off)), y1: y, y2: y, stroke: d > 0 ? G.ink[team] : d < 0 ? "#8C8275" : HAIR, "stroke-width": 7, "stroke-linecap": "round", "stroke-linecap": "butt", opacity: d === 0 ? 0.8 : Math.min(1, 0.45 + Math.abs(d) / 12) }, svg);
          hoverable(ln, `<b>${esc(b.name)}</b><br>${esc(clock(on))} to ${esc(clock(Math.min(off, end - 0.001)))}<br>${pf}-${pa_} while on (${sgn(d, 0)})`); }); });
    });
  };
  drawRot(win); bindSeg("rot", drawRot);
  table($("#boxtab"), [{ k: "name", label: "Player", cls: "l", fmt: (b) => `${tn(b.team, G, b.name)} <span class="sub">${esc(b.pos || "")}${b.starter ? " · starter" : ""}</span>`, sort: (b) => b.name },
    { k: "min", label: "Min", sort: (b) => +b.min || 0 }, { k: "pts", label: "Pts", fmt: (b) => f0(b.pts) }, { k: "reb", label: "Reb", fmt: (b) => f0(b.reb) }, { k: "ast", label: "Ast", fmt: (b) => f0(b.ast) },
    { k: "fg", label: "FG", sort: (b) => +String(b.fg).split("-")[0] || 0 }, { k: "tp", label: "3PT", sort: (b) => +String(b.tp).split("-")[0] || 0 }, { k: "ft", label: "FT", sort: (b) => +String(b.ft).split("-")[0] || 0 },
    { k: "pm", label: "+/−", fmt: (b) => sgn(b.pm, 0) }, { k: "gs", label: "Game Score", fmt: (b) => `<b>${f1(b.gs)}</b>` }, { k: "wpa", label: "Win % added", fmt: (b) => sgn(100 * b.wpa, 1) }], box.filter((b) => b.min && +b.min > 0), { sort: "gs", caption: "Box score" });
}
const f0 = (x) => (x == null || isNaN(x) ? "-" : Math.round(x));

/* ================= TEAMS ================= */
async function teams() {
  await base();
  const t = qs("t");
  if (t) return teamPage(t);
  const SN = await get(S, "season.json");
  mount(`<p class="kick">NBA · Teams</p><h1>Every team, season to date</h1><p class="dek">Each team page has every game this season, the numbers with league rank and last-10 trend, the house rating over time, shot quality against results and the schedule ahead.</p>
    ${["East", "West"].map((c) => `<section class="blk"><div class="bh"><h2>${c}ern Conference</h2></div><div class="tgrid">${SN.table.filter((r) => r.conf === c).sort((x, y) => y.w - x.w).map((r) => `<a href="${href.team(r.team)}">${lg(r.team)}<span><b style="color:${inkOf(r.team)}">${esc(r.place)}</b><small>${r.w}-${r.l} · net ${sgn(r.net.v, 1)} ${arrow(r.net.trend)} · proj. ${r.proj[0]}-${r.proj[1]}</small></span></a>`).join("")}</div></section>`).join("")}`);
}
async function teamPage(t) {
  const [T, SN] = await Promise.all([get(S, `teams/${t}.json`), get(S, "season.json")]);
  const c = T.ink, gs = T.games, r = SN.table.find((x) => x.team === t), M = T.metrics, SL = T.stat_labels;
  const pageIds = new Set(Object.values(IX.games).flat().filter((g) => g.page).map((g) => g.id));
  mount(`<p class="crumb"><a href="/nba/teams/">Teams</a> · <a href="/nba/standings/">Standings</a></p>
    <div class="teamhead">${lg(t, "lg huge")}<div><p class="kick">${esc(T.conf)}ern Conference</p><h1 style="color:${c}">${esc(T.full)}</h1>
      <p class="lines">${r.w}-${r.l} · home ${esc(r.home)} · away ${esc(r.away)} · last 10 ${esc(r.l10)} · streak ${esc(r.streak)}</p></div></div>
    <div class="figs"><div><b style="color:${c}">${sgn(M.net.v, 1)}</b><span>Net rating, ${ord(M.net.rank)} in the NBA</span></div><div><b style="color:${c}">${r.proj[0]}-${r.proj[1]}</b><span>Projected record (80% range ${r.proj[2]} to ${r.proj[3]} wins)</span></div>
      <div><b style="color:${c}">${sgn(r.rating, 1)}</b><span>House rating: points better than an average team</span></div><div><b style="color:${c}">${sgn(M.fpm.v, 1)}</b><span>Shot quality margin per game, ${ord(M.fpm.rank)}</span></div></div>
    ${toc([["n-num", "The numbers"], ["n-rate", "Rating over time"], ["n-proc", "Shot quality vs results"], ["n-log", "Game log"], ["n-next", "Next up"]])}
    ${section("n-num", "The numbers", "Season value, league rank out of 30, the last 10 with trend, and those 10 games one by one.", `<div id="mtab"></div>`)}
    ${section("n-rate", "The house rating over the season", "Points better than an average team (left) and rank among all 30 (right). Pick lines to compare.", `<div class="two"><div class="svgbox" id="rate"></div><div class="svgbox" id="bump"></div></div>`)}
    ${section("n-proc", "Shot quality against results", "Rolling 10-game averages: the actual margin (solid) and the margin the shots and free throws deserved (dashed).", `<div class="svgbox" id="proc"></div>`)}
    ${section("n-log", "Every game", "Sort any column. Every game has a full page.", `<div id="log"></div>`)}
    ${section("n-next", "Next up", "", `<div class="scroll"><table><tbody>${T.schedule.map((g) => `<tr><td class="l">${esc(fmtDate(g.date, { weekday: "short", month: "short", day: "numeric" }))}</td><td class="l">${g.home ? "vs" : "at"} ${lg(g.opp)} <a href="${href.team(g.opp)}">${esc(place(g.opp))}</a></td></tr>`).join("") || '<tr><td class="l">No games left.</td></tr>'}</tbody></table></div>`)}
    ${note("Net rating: points scored minus allowed per 100 possessions. Shot quality margin: expected points from every shot and free throw, for minus against. Projection: house season simulation. <a href=\"/nba/models/\">NBA models</a>.")}`);
  table($("#mtab"), [{ k: "lab", label: "Stat", cls: "l", fmt: (x) => esc(SL[x.k].label), sort: (x) => SL[x.k].label }, { k: "v", label: "Season", fmt: (x) => `<b>${esc(fm(x.k, x.m.v))}</b>`, sort: (x) => x.m.v },
    { k: "rank", label: "Rank", fmt: (x) => ord(x.m.rank), sort: (x) => -x.m.rank }, { k: "l10", label: "Last 10", fmt: (x) => `${esc(fm(x.k, x.m.l10))} ${arrow(x.m.trend)}`, sort: (x) => x.m.l10 },
    { k: "sp", label: "Game by game", nosort: true, fmt: (x) => spark(gs.slice(-10).map(perGame[x.k]), c, { ref: REF[x.k] ?? null }) }], MET.filter((k) => M[k]).map((k) => ({ k, m: M[k] })), { caption: "Season numbers" });
  lines($("#rate"), { series: [{ name: T.name, color: c, pts: T.rating.map(([d, v]) => [Date.parse(d), v]) }], xmin: Date.parse(T.rating[0][0]), ref: 0, yfmt: (v) => sgn(v, 0), label: "House rating by date" });
  bump($("#bump"), { series: Object.fromEntries(Object.entries(SN.rating).map(([k, v]) => [k, v.map(([d, , rk]) => [d, rk])])), colors: Object.fromEntries(Object.keys(SN.rating).map((k) => [k, inkOf(k)])), names: Object.fromEntries(Object.keys(SN.rating).map((k) => [k, nick(k)])), n: 30, xlabels: (d) => fmtDate(d), focus: [t], label: "House rating rank by date" });
  const roll = (f) => gs.map((g, i) => [i + 1, i >= 4 ? mean(gs.slice(Math.max(0, i - 9), i + 1).map(f)) : null]);
  lines($("#proc"), { series: [{ name: "Actual", color: c, pts: roll((g) => g.pf - g.pa) }, { name: "Shots say", color: INK, dash: "5 3", pts: roll((g) => g.xm) }], ref: 0, yfmt: (v) => sgn(v, 0), label: "Rolling 10-game actual and expected margin" });
  table($("#log"), [{ k: "date", label: "Date", cls: "l", fmt: (g) => (pageIds.has(g.gid) ? `<a href="${href.game(g.gid)}">${esc(fmtDate(g.date))}</a>` : esc(fmtDate(g.date))) }, { k: "opp", label: "Opponent", cls: "l", fmt: (g) => `${g.home ? "vs" : "at"} ${esc(place(g.opp))}` },
    { k: "res", label: "Result", fmt: (g) => `<b>${g.res}</b> ${g.pf}-${g.pa}`, sort: (g) => g.pf - g.pa }, { k: "ortg", label: "Off", fmt: (g) => f1(g.ortg) }, { k: "drtg", label: "Def", fmt: (g) => f1(g.drtg) },
    { k: "efg", label: "eFG%", fmt: (g) => f1(100 * g.efg) }, { k: "xm", label: "Shot-quality margin", fmt: (g) => sgn(g.xm, 1) }, { k: "pre", label: "Pregame", fmt: (g) => pc(g.pre) }], [...gs].reverse(), { caption: "Game log" });
}

/* ================= STANDINGS ================= */
async function standings() {
  await base();
  const SN = await get(S, "season.json");
  mount(`<p class="kick">NBA · Standings</p><h1>Standings and projections</h1><p class="dek">Through ${esc(longDate(SN.through))}. Projections come from simulating the rest of the season with house ratings.</p>
    ${["East", "West"].map((c) => `<section class="blk"><div class="bh"><h2>${c}ern Conference</h2><p>Top six go straight to the playoffs; 7 through 10 play in.</p></div><div class="stab" data-c="${c}"></div></section>`).join("")}
    ${section("s-race", "The race", "Games above .500 after every date. Pick a conference.", `<div class="ctl">${seg("conf", [["East", "East"], ["West", "West"]], "East", "Conference")}</div><div class="svgbox" id="race"></div>`)}
    ${section("s-luck", "Record against the play", "Win percentage against net rating per 100 possessions. Teams far from the pack are labeled.", `<div class="svgbox" id="luck"></div>`)}
    ${section("s-rank", "House rating rank, all season", "Today's top three are in color. Pick any line, or tab to it and press Enter, to add a team.", `<div class="svgbox" id="bump"></div>`)}
    ${note("Seeding here sorts by win percentage only; the NBA's tiebreakers are not applied. Projected record: the average simulated win total, with the 80% range of wins, from the season simulation.")}`);
  $$(".stab").forEach((box) => { const rows = SN.table.filter((r) => r.conf === box.dataset.c).sort((x, y) => y.w / Math.max(1, y.w + y.l) - x.w / Math.max(1, x.w + x.l) || (y.w - y.l) - (x.w - x.l));
    rows.forEach((r, i) => (r._seed = i + 1));
    table(box, [{ k: "_seed", label: "#", cls: "l" }, { k: "team", label: "Team", cls: "l", fmt: (r) => `<span class="tw">${lg(r.team)}<a href="${href.team(r.team)}" style="color:${inkOf(r.team)};font-weight:700">${esc(r.place)}</a></span>`, sort: (r) => r.place },
      { k: "w", label: "W-L", fmt: (r) => `${r.w}-${r.l}` }, { k: "pct", label: "Pct", fmt: (r) => f3(r.w / Math.max(1, r.w + r.l)), sort: (r) => r.w / Math.max(1, r.w + r.l) }, { k: "home", label: "Home" }, { k: "away", label: "Away" },
      { k: "ppg", label: "PPG", fmt: (r) => f1(r.ppg) }, { k: "opp", label: "Opp", fmt: (r) => f1(r.opp) }, { k: "net", label: "Net rating, rank, last 10", fmt: (r) => statCell(r.net, (v) => sgn(v, 1)), sort: (r) => r.net.v },
      { k: "l10", label: "L10", sort: (r) => +r.l10.split("-")[0] }, { k: "streak", label: "Strk" }, { k: "proj", label: "Projected", fmt: (r) => `<b>${r.proj[0]}-${r.proj[1]}</b> <span class="sub">${r.proj[2]} to ${r.proj[3]}</span>`, sort: (r) => r.proj[0] }],
      rows, { rowAttr: (r) => (r._seed > 10 ? 'class="out"' : r._seed > 6 ? 'class="pi"' : ""), caption: box.dataset.c }); });
  const drawRace = (conf) => { const tms = SN.table.filter((r) => r.conf === conf); const top = new Set(tms.sort((x, y) => (y.w - y.l) - (x.w - x.l)).slice(0, 6).map((r) => r.team));
    $("#race")._w = 0;
    lines($("#race"), { series: tms.map((r) => ({ name: top.has(r.team) ? nick(r.team) : "", color: top.has(r.team) ? inkOf(r.team) : HAIR, width: top.has(r.team) ? 2.4 : 1.3, step: true, pts: (SN.race[r.team] || []).map(([d, w, l]) => [Date.parse(d), w - l]) })).sort((x, y) => (x.name ? 1 : 0) - (y.name ? 1 : 0)), xmin: Date.parse(SN.race[tms[0].team][0][0]), ref: 0, yfmt: (v) => sgn(v, 0), label: `${conf} games above .500 by date` }); };
  drawRace("East"); bindSeg("conf", drawRace);
  const pts = SN.table.map((r) => ({ x: r.net.v, y: r.w / Math.max(1, r.w + r.l), team: r.team, color: inkOf(r.team), tip: `<b>${esc(r.place)}</b><br>${r.w}-${r.l}, net ${sgn(r.net.v, 1)}` }));
  // label the teams whose record sits furthest from a simple fit
  const mx = mean(pts.map((p) => p.x)), my = mean(pts.map((p) => p.y)); const b = pts.reduce((s, p) => s + (p.x - mx) * (p.y - my), 0) / pts.reduce((s, p) => s + (p.x - mx) ** 2, 0);
  pts.map((p) => ({ p, d: Math.abs(p.y - (my + b * (p.x - mx))) })).sort((x, y) => y.d - x.d).slice(0, 5).forEach(({ p }) => { p.hl = true; p.label = place(p.team); });
  scatter($("#luck"), { pts, xlab: "Net rating per 100 possessions →", ylab: "↑ Win percentage", sport: S, refX: 0, refY: 0.5, yfmt: (v) => f3(v), label: "Win percentage against net rating" });
  bump($("#bump"), { series: Object.fromEntries(Object.entries(SN.rating).map(([k, v]) => [k, v.map(([d, , rk]) => [d, rk])])), colors: Object.fromEntries(Object.keys(SN.rating).map((k) => [k, inkOf(k)])), names: Object.fromEntries(Object.keys(SN.rating).map((k) => [k, nick(k)])), n: 30, top: 3, xlabels: (d) => fmtDate(d), label: "House rating rank by date" });
}

export const views = { today, previews, games, teams, standings };
