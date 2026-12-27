/* NHL player page: the player card (nhl/players/card.py) drawn live, its panels in the card's order, each opening into a
   deeper layer. Data: /data/nhl/players/<id>.json (site/scripts/export/nhl_players.py, every number from card_facts.py).
   Called from nhl-deep.js playerPage, which falls back to a simple page when this player's file is missing. */
import {
  $, $$, esc, ord, f1, f2, sgn, plural, fmtDate, longDate, INK, MUT, HAIR, PAPER, UP, ACC, mix, el, txt, tip, untip, responsive, svgIn, path,
  toc, seg, section, note, table, lines, niceTicks, strip, bindSeg, spark, mount,
} from "./core.js";
import { tint, rgb } from "./nhl-game.js";

const MINUS = "\u2212", ICE = "#FBF8F2", SHOT = "#DCD3C3";
/** Same rounding as the card: an exact half goes to the even number. */
const whole = (v) => { if (v == null) return "\u2013"; const f = Math.floor(v), d = v - f; return String(Math.abs(d - 0.5) < 1e-9 ? (f % 2 ? f + 1 : f) : Math.round(v)); };
const share = (v) => (v == null ? "\u2013" : whole(100 * v) + "%");
const sg = (d) => (v) => { if (v == null) return "\u2013"; const a = Math.abs(v).toFixed(d); return +a === 0 ? a : (v > 0 ? "+" : MINUS) + a; };
const p3 = (v) => (v == null ? "\u2013" : v.toFixed(3).replace(/^0/, ""));
export const clock = (v) => {      // nearest second, a tie to the even one, as card.py rounds it
  if (v == null) return "\u2013";
  const q = v * 60; let n = Math.round(q); if (n - q === .5 && n % 2) n--;
  return `${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")}`;
};
const dec = (d) => (v) => (v == null ? "\u2013" : v.toFixed(d));
/** key: [name, table header, format, short name for axes] */
export const STAT = {
  g: ["Goals", "Goals", whole], a: ["Assists", "Assists", whole], p: ["Points", "Points", whole], ixg: ["Expected goals", "Expected<br>goals", dec(1)],
  fin: ["Goals above expected", "Goals above<br>expected", sg(1)], p60: ["Points per 60 minutes", "Points<br>per 60", dec(2)], toi: ["Ice time", "Ice time", clock],
  xga60: ["Expected goals against per 60", "Expected goals<br>against per 60", dec(2)], xgs: ["Share of expected goals", "Share of<br>expected goals", share],
  gsae: ["Goals saved above expected", "Goals saved<br>above exp.", sg(1)], svp: ["Save percentage", "Save %", p3], hqsv: ["Save % on the best chances", "Save % on<br>best chances", p3],
  strong: ["Starts better than expected", "Starts better<br>than expected", share], wins: ["Wins", "Wins", whole],
};
/** A running total counts starts; the season line prints their share. */
const runFmt = (k) => (k === "strong" ? whole : STAT[k][2]);
const LOW = new Set(["xga60", "pim", "gaa"]), TOTAL = new Set(["g", "a", "p", "ixg", "fin", "gsae"]);
/** The card's arrow: it points the way the number moved, green when that is good for him. */
export const moved = (k, t) => (t ? `<span class="ar ${t === "flat" ? "flat" : (t === "up") !== LOW.has(k) ? "up" : "down"}" title="Last 10 games: ${t === "flat" ? "about the same" : t === "up" ? "higher" : "lower"}">${t === "up" ? "▲" : t === "down" ? "▼" : "▬"}<span class="sr-only"> ${t === "flat" ? "about the same" : t === "up" ? "higher" : "lower"} lately</span></span>` : "");
const last = (n) => (n.includes(" ") ? n.slice(n.indexOf(" ") + 1) : n);
const AREAS = ["Left side", "Inner slot", "High slot", "Right side", "Point"], ZONES = ["Inner slot", "High slot", "Left side", "Right side", "Point"];
const TYPES = ["Wrist or snap", "Slap", "Backhand", "Tip", "Other"], HOW = ["5-on-5", "Power play", "Other"];
const POS = { C: "center", L: "left wing", R: "right wing", D: "defense", G: "goalie" };
const hex = (c) => "#" + c.map((v) => Math.round(v).toString(16).padStart(2, "0")).join("");
const blend = (a, b, t) => { const p = rgb(a), q = rgb(b); return hex(p.map((v, i) => v * (1 - t) + q[i] * t)); };

/* ---------- the attacking end, net at the top: the card's six-sided cells ---------- */
const CELL = 4.6, DY = CELL * Math.sqrt(0.75), at = (y, x) => `${(y + 0).toFixed(2)},${(x + 0).toFixed(2)}`;
function rink(box, spots, { c, c2, label, say, shotsToo = true }) {
  const big = Math.max(1, ...spots.map((s) => s[3])), low = blend(ICE, c2, 0.62), heat = (g) => (big === 1 ? low : blend(low, c, ((g - 1) / (big - 1)) ** 0.7));
  const have = new Map(spots.map((s) => [at(s[0], s[1]), s]));
  const W = 510, k = W / 85, H = Math.round(W * 0.733), top = 11 * k, X = (x) => W / 2 - x * k, Y = (y) => top + y * k, R = CELL * k / Math.sqrt(3);
  const svg = svgIn(box, W, H, label), id = "pc" + box.id;
  const wall = `M1.5,${H} V${26 * k} A${26 * k},${26 * k} 0 0 1 ${27.5 * k},1.5 H${W - 27.5 * k} A${26 * k},${26 * k} 0 0 1 ${W - 1.5},${26 * k} V${H}`;
  el("path", { d: wall + " Z" }, el("clipPath", { id }, el("defs", {}, svg)));
  const g = el("g", { "clip-path": `url(#${id})` }, svg); el("rect", { width: W, height: H, fill: ICE }, g);
  for (let r = -3; r < Math.floor((H - top) / k / DY) + 2; r++) for (let i = -10; i <= 10; i++) {
    const y = +(r * DY).toFixed(3), x = +((i + (Math.abs(r) % 2) / 2) * CELL).toFixed(3), s = have.get(at(y, x));
    const pts = [...Array(6)].map((_, j) => `${(X(x) + R * Math.sin(Math.PI / 3 * j)).toFixed(1)},${(Y(y) + R * Math.cos(Math.PI / 3 * j)).toFixed(1)}`).join(" ");
    const e = el("polygon", { points: pts, fill: s && s[3] ? heat(s[3]) : s && shotsToo ? SHOT : ICE, stroke: INK, "stroke-opacity": 0.17, "stroke-width": 0.8 }, g);
    if (s) e._s = s;
  }
  el("line", { x1: 0, x2: W, y1: top, y2: top, stroke: INK, "stroke-opacity": 0.55, "stroke-width": 1.6, "pointer-events": "none" }, g);
  [-22, 22].forEach((q) => el("circle", { cx: X(q), cy: Y(20), r: 15 * k, fill: "none", stroke: INK, "stroke-opacity": 0.3, "stroke-width": 1.3, "pointer-events": "none" }, g));
  el("rect", { x: X(3), y: top - 3.6 * k, width: 6 * k, height: 3.6 * k, rx: 3, fill: PAPER, stroke: INK, "stroke-width": 2 }, g);
  el("path", { d: wall, fill: "none", stroke: INK, "stroke-width": 2.5 }, svg);
  const over = (ev) => { const s = ev.target._s; s ? tip(ev, say(s)) : untip(); };
  svg.addEventListener("pointermove", over); svg.addEventListener("pointerdown", over); svg.addEventListener("pointerleave", untip);
  const sw = (f) => `<i style="background:${f}"></i>`;
  return spots.some((s) => s[3]) ? `${shotsToo ? `<span>${sw(ICE)}No shot</span><span>${sw(SHOT)}Shot</span>` : ""}<span>${sw(heat(1))}1 goal</span>${big > 1 ? `<span>${sw(heat((1 + big) / 2))}${sw(heat(big))}up to ${big}</span>` : ""}`
    : shotsToo ? `<span>${sw(ICE)}No shot</span><span>${sw(SHOT)}Shot</span><span>No goals here</span>` : "<span>None yet</span>";
}
/** One box: goals against an average shooter or goalie on the same shots, green when he beats it, paler when the gap is small. */
const box = (name, z, G) => { const d = z.goals - z.avg, a = Math.min(0.42, Math.abs(d) / Math.sqrt(Math.max(z.avg, 1)) * 0.15);
  return `<div style="background:${mix((d < 0) === G ? "#1E7A4C" : ACC, a)}" title="${plural(z.shots, "shot")}"><h4>${name}</h4><b>${z.goals}</b><span>avg ${whole(z.avg)}</span></div>`; };

export function renderPlayer({ F, p, R, PJ, lg, place, recap }) {
  const c = F.ink, c2 = F.ink2, G = F.goalie, gp = F.line.gp, ks = G ? ["gsae", "svp", "hqsv", "strong"] : ["g", "a", "p", "ixg", "p60", "xga60", "xgs"], main = G ? "gsae" : "p";
  const nm = last(F.name), S = F.stats, one = F.group === "defensemen" ? "defenseman" : F.group.slice(0, -1);
  const typ = F.typical, slot = typ && (G ? "No. 1 goalie" : typ.name), typLab = typ ? `Average ${slot}` : "";
  const behind = F.onice < F.through, oi = fmtDate(F.onice);
  const f10 = (k) => (k === "strong" ? `${F.l10.n_strong} of ${F.l10.starts}` : STAT[k][2](S[k].l10));
  const leadTxt = (k) => (F.lead[k].me ? "He leads" : `${STAT[k][2](F.lead[k].v)}<i>${esc(last(F.lead[k].name))}</i>`);
  const pickB = (k, inner) => `<button type="button" class="pc-pick" data-dig="${k}" aria-label="${esc(STAT[k][0])}: see it through the season">${inner}</button>`;

  /* ---------- the season, as the card prints it ---------- */
  const row = (lab, f, cls) => `<tr class="${cls}"><th scope="row">${lab}</th>${ks.map((k) => `<td data-k="${k}">${f(k)}</td>`).join("")}</tr>`;
  const own = F.own && `${F.own.n}-year average, first ${plural(gp, "game")}`;
  const core = `<div class="pc-wide"><table class="pc-core"><caption class="sr-only">This season against the league and himself</caption><thead>${G ? "" : `<tr class="over"><td></td><td colspan="5">With the puck</td><td colspan="2">Defense, five-on-five</td></tr>`}
      <tr><td class="gm">${plural(gp, "game")}</td>${ks.map((k) => `<th scope="col">${STAT[k][1]}</th>`).join("")}</tr></thead><tbody>
      ${row("This season", (k) => pickB(k, `<b style="color:${c}">${STAT[k][2](S[k].v)}</b>`), "v")}
      ${row(`Rank of ${F.pool}`, (k) => (S[k].rank ? ord(S[k].rank) : "\u2013"), "r")}
      ${row("Last 10 games", (k) => `${f10(k)} ${moved(k, S[k].trend)}`, "r")}
      ${F.own ? row(own, (k) => STAT[k][2](F.own[k]), "y first") : ""}${typ ? row(typLab, (k) => STAT[k][2](typ[k]), `y${F.own ? "" : " first"}`) : ""}
      ${row("Leader", leadTxt, `y${F.own || typ ? "" : " first"}`)}</tbody></table></div>
    <div class="pc-narrow"><div class="pc-lh"><span>${plural(gp, "game")}</span><span>Season</span><span>Rank of ${F.pool}</span><span>Last 10</span></div>
      ${ks.map((k) => `${!G && k === "xga60" ? `<div class="pc-lg">Defense, five-on-five</div>` : ""}<button type="button" class="pc-lr" data-dig="${k}" aria-label="${esc(STAT[k][0])}: see it through the season"><span class="n">${STAT[k][1].replace("<br>", " ")}</span><b style="color:${c}">${STAT[k][2](S[k].v)}</b><span class="k">${S[k].rank ? ord(S[k].rank) : "\u2013"}</span><span class="t">${f10(k)} ${moved(k, S[k].trend)}</span>
        <span class="w">${[F.own && `his ${F.own.n}-yr avg ${STAT[k][2](F.own[k])}`, typ && `${G ? "No. 1 goalie" : typ.slot.toLowerCase()} avg ${STAT[k][2](typ[k])}`, F.lead[k].me ? "he leads" : `leader ${STAT[k][2](F.lead[k].v)} (${esc(last(F.lead[k].name))})`].filter(Boolean).join(" · ")}</span></button>`).join("")}</div>`;
  const under = [!S[main].rank && `Ranks start at ${PJ.min} games.`, !G && `Defense numbers count chances with him on the ice, teammates included${behind ? `, through ${oi}` : ""}.`, G && "Best chances: 15% or better to score."].filter(Boolean).join(" ");

  /* ---------- year by year ---------- */
  const yk = G ? ["gsae", "svp", "hqsv", "strong"] : ["g", "a", "p", "ixg", "fin", "p60", "toi"], Y = [...F.years].reverse();
  const chip = (r, n) => { if (!r) return `<span class="pc-chip"></span>`; const t = 1 - 2 * (r - 1) / Math.max(n - 1, 1), q = tint(t >= 0 ? c : c2, 0.05 + 0.87 * Math.abs(t) ** 1.5); return `<span class="pc-chip" style="background:${q.bg};color:${q.fg}" title="${ord(r)} of ${n}">${ord(r)}</span>`; };
  const yearT = (keys, extra) => `<div class="scroll"><table class="pc-y"><thead><tr><th class="l">Season</th><th>Games</th>${G ? "<th>Record</th>" : ""}${keys.map((k) => `<th>${STAT[k][1]}</th>`).join("")}${extra && G ? "<th>Shots faced<br>per 60</th>" : ""}</tr></thead><tbody>
    ${Y.map((s, i) => `<tr class="${i ? "" : "now"}"><td class="l tm">${s.season}</td><td>${s.gp}</td>${G ? `<td>${esc(s.record)}</td>` : ""}${keys.map((k) => `<td><span class="pc-v">${STAT[k][2](s[k])}</span>${chip(s.rank[k], s.of)}</td>`).join("")}${extra && G ? `<td>${f1(s.sa60)}</td>` : ""}</tr>`).join("")}</tbody></table></div>`;
  const sw = (col, a) => `<i style="background:${tint(col, a).bg}"></i>`;

  /* ---------- last 10 games ---------- */
  const ten = F.last.map((g) => { const w = g.us > g.them, head = `<div class="d">${esc(fmtDate(g.date))}</div>${lg(g.opp, "lg pc-lg10")}<div class="s"><b style="color:${w ? UP : ACC}">${w ? "W" : "L"}</b> ${g.us}-${g.them}${g.extra ? " " + g.extra : ""}</div>`;
    const m = G ? `<div class="m" style="color:${g.gsae > 0.05 ? UP : g.gsae < -0.05 ? ACC : INK}">${sg(1)(g.gsae)}</div><div class="n">${g.sa - g.ga} of ${g.sa}${g.relief ? " (relief)" : ""}</div>`
      : `<div class="m">${[[g.g, "G"], [g.a, "A"]].filter((x) => x[0]).map((x) => x.join("")).join(" ") || "\u2013"}</div><div class="n">${plural(g.sog, "shot")}</div>`;
    const lab = `${fmtDate(g.date)} ${g.home ? "against" : "at"} ${place(g.opp)}`;
    return recap.has(g.gid) ? `<a href="/nhl/games/?id=${g.gid}" aria-label="${esc(lab)}: game page">${head}${m}</a>` : `<div title="${esc(lab)}">${head}${m}</div>`; }).join("");

  /* ---------- page ---------- */
  const runK = Object.keys(F.runs), dig0 = main;
  const car = F.career && (G ? `Career: ${F.career.wins} wins in ${plural(F.career.gp, "game")}` : `Career: ${plural(F.career.g, "goal")}, ${F.career.p.toLocaleString("en-US")} ${F.career.p === 1 ? "point" : "points"} in ${F.career.gp.toLocaleString("en-US")} ${F.career.gp === 1 ? "game" : "games"}`);
  const goalNm = G ? "Goals against" : "Where he scores", setLate = F.setups && F.setups.through < F.through;
  const S3 = F.seasons.map((s, i) => [i, s]).filter(([i]) => F.shots.some((x) => x[1] === i));
  mount(`<p class="crumb"><a href="/nhl/players/">Players</a> · <a href="/nhl/teams/?t=${esc(F.team)}">${esc(F.full)}</a>${p.teams.length > 1 ? ` · also played for ${p.teams.filter((t) => t !== F.team).map((t) => esc(place(t))).join(", ")}` : ""}</p>
    <div class="teamhead pc-head">${lg(F.team, "lg huge")}<div><h1 style="color:${c}">${esc(F.name)}</h1>
      <p><b>${esc(F.full)}${F.number ? ` No. ${F.number}` : ""}, ${POS[F.pos] || esc(F.pos)}</b></p>${F.role ? `<p><b>${esc(F.role)}</b></p>` : ""}<p>${F.bio.map(esc).join(" · ")}</p>${car ? `<p>${car}${F.career.through < F.through ? ` <span class="sub">(through ${esc(fmtDate(F.career.through))})</span>` : ""}</p>` : ""}</div></div>
    <p class="pc-story">${esc(F.headline)}</p>
    ${toc([["pl-num", "This season"], ["pl-run", "The running total"], ["pl-rink", goalNm], ...(G ? [] : [["pl-set", "Where he sets up goals"]]), ["pl-years", "Year by year"], ["pl-ten", "Last 10 games"], ["pl-more", "More numbers"], ["pl-log", "Every game"]])}
    ${section("pl-num", "This season", `Games through ${esc(longDate(F.through))}. Pick a number to follow it through the season.`, `${core}<p class="rc-fn">${under}</p>
      <details class="more" id="dig"><summary>Any of these numbers through the season, and against every ${one}</summary>
        <div class="ctl"><label class="pick">Number <select id="digK">${F.stats && Object.keys(S).map((k) => `<option value="${k}" ${k === dig0 ? "selected" : ""}>${STAT[k][0]}</option>`).join("")}</select></label></div>
        <div class="two"><div><h3 id="digT"></h3><div class="readout" id="digR" aria-live="polite"></div><div class="svgbox" id="digL"></div></div><div><h3 id="digS"></h3><div class="svgbox" id="digD"></div><p class="sub" id="digN"></p><div id="digB"></div></div></div></details>`)}
    ${section("pl-run", "The running total", "Every season since 2021-22, game by game. Drag across the chart to compare them at the same point.", `<div class="ctl">${seg("run", runK.map((k) => [k, STAT[k][0]]), main, "Number")}</div><div class="readout" id="runR" aria-live="polite"></div><div class="svgbox" id="runC"></div>
      <details class="more"><summary>Every season side by side after the same number of games</summary><div class="ctl"><label class="pick">After game <input type="range" id="runN" min="1" max="${Math.max(gp, ...F.years.map((y) => y.gp))}" value="${gp}"> <b id="runNv">${gp}</b></label></div><div id="runT"></div></details>`)}
    ${section("pl-rink", goalNm, `Shots on goal and misses since ${esc(F.since)}. Blocked shots and empty nets are left out. Average is ${G ? "an average goalie facing" : "an average shooter taking"} the same shots.`, `<div class="ctl">${seg("rs", [["all", "All seasons"], ...S3], "all", "Season")} ${seg("rh", [["all", "All"], [0, HOW[0]], [1, HOW[1]], [2, HOW[2]]], "all", "Strength")}<label class="pick">Shot type <select id="rt"><option value="">Any</option>${TYPES.map((t, i) => `<option value="${i}">${t}</option>`).join("")}</select></label></div>
      <div class="pc-rk"><div><div class="svgbox" id="rk1"></div><div class="pc-key" id="rk1k"></div></div><div><p class="pc-sum" id="rkS" aria-live="polite"></p><h3>By area</h3><div class="pc-boxes" id="rkZ"></div><h3>By shot type</h3><div class="pc-boxes" id="rkT"></div><p class="pc-key"><span><i style="background:${mix("#1E7A4C", 0.4)}"></i>${G ? "Fewer goals than average" : "Above average"}</span><span><i style="background:${mix(ACC, 0.4)}"></i>${G ? "More" : "Below"}</span></p></div></div>
      <details class="more"><summary>Every goal ${G ? "he allowed" : "he scored"}, one at a time</summary><p class="sub">The same filters apply here.</p><div id="rkG"></div></details>`)}
    ${G ? "" : section("pl-set", "Where he sets up goals", `Goals where he had the first assist, since ${esc(F.since)}${setLate ? `, through ${esc(fmtDate(F.setups.through))}` : ""}. The mark is where the shot was taken. The league doesn't record where the pass came from.`, `<div class="pc-rk"><div><div class="svgbox" id="rk2"></div><div class="pc-key" id="rk2k"></div></div><div><p class="pc-sum">${plural(F.setups.goals, "goal")} set up</p><h3>By area</h3><div class="pc-boxes">${AREAS.map((n) => `<div><h4>${n}</h4><b>${F.setups.zones[n]}</b><span>${share(F.setups.zones[n] / Math.max(F.setups.goals, 1))}</span></div>`).join("")}</div>${F.setups.to.length ? `<h3>Who finished them most</h3><div class="pc-boxes n3">${F.setups.to.map((x) => `<div><h4>${esc(last(x.name))}</h4><b>${x.n}</b></div>`).join("")}</div>` : ""}</div></div>
      ${F.setups.goals ? `<details class="more"><summary>Every goal he set up, and everyone who finished one</summary><div class="pc-gw"><div id="stG"></div><div id="stW"></div></div></details>` : ""}`)}
    ${section("pl-years", "Year by year", `<span class="pc-key in">Rank among ${F.group}: <span>${sw(c, 0.92)}top</span><span>${sw(c, 0.05)}middle</span><span>${sw(c2, 0.92)}bottom</span></span>`, `${yearT(yk, true)}
      <details class="more" id="yrD"><summary>${G ? "How his rank has moved" : "How his rank has moved, and his defense numbers each year"}</summary><div class="ctl"><label class="pick">Rank in <select id="yrK">${Object.keys(S).map((k) => `<option value="${k}" ${k === main ? "selected" : ""}>${STAT[k][0].toLowerCase()}</option>`).join("")}</select></label></div><div class="svgbox" id="yrC"></div><p class="sub">First is at the top. A season is ranked from ${G ? 25 : 40} games (this one from ${PJ.min}); shorter ones leave a gap.</p>${G ? "" : `<h3>Defense, five-on-five</h3>${yearT(["xga60", "xgs"])}`}</details>`)}
    ${section("pl-ten", "Last 10 games", G ? "Goals saved above expected, then saves" : "Goals and assists, then shots on goal", `<div class="pc-ten">${ten}</div>
      <details class="more"><summary>His last 5, 10 and 20 games against the season</summary><div id="tenT"></div><p class="sub">Rank of the last 10: his last 10 games against the last 10 of all ${F.form_of} ranked ${F.group}.</p></details>`)}
    <div id="plRest"></div>
    ${note(`Data: NHL. Expected goals: <a href="/nhl/models/expected-goals/">how each shot is scored</a>, set so the league's expected goals equal its goals. <a href="/nhl/models/player-stats/">What every number here means</a>.${F.role_through && behind ? ` Line and pair from ice time through ${esc(fmtDate(F.role_through))}.` : ""}`)}`);

  /* ---------- deeper: one number through the season, and against the league ---------- */
  const PC = G ? PJ.gk_cols : PJ.sk_cols, ci = (k) => PC.indexOf(k), grp = (r) => (r[3] === "D" ? "defensemen" : r[3] === "G" ? "goalies" : "forwards");
  const pool = (G ? PJ.goalies : PJ.skaters).filter((r) => r[4] >= PJ.min && (G || grp(r) === F.group));
  const digBoxes = ["digL", "digD"];
  const fresh = (id) => { const o = $("#" + id), n = o.cloneNode(false); n._w = 0; o.replaceWith(n); return n; };   // a clean box, so old charts stop redrawing into it
  const drawDig = (k) => {
    if (!$("#dig").open) return;
    const [name, , fm] = STAT[k], tot = TOTAL.has(k), v = S[k].v, t10 = tot ? v / gp * 10 : v, ty = typ && typ[k] != null ? (tot ? typ[k] / gp * 10 : typ[k]) : null, L = F.form[k].map((y, i) => [i + 10, y]);
    $("#digT").textContent = `${name}, ${tot ? "each stretch of 10 games" : "over his last 10 games"}`;
    const say = (n) => { const q = L[n - 10]; $("#digR").innerHTML = q ? `<b>Games ${n - 9} to ${n}</b>: ${fm(q[1])}. Season: ${fm(v)}${tot ? ` in ${gp}, or ${k === "gsae" || k === "fin" ? sg(1)(t10) : dec(1)(t10)} every 10` : ""}.` : ""; };
    if (L.length > 1) {
      say(gp);
      lines(fresh("digL"), { series: [{ name: "Now", color: c, pts: L, width: 3, label: `Now ${fm(L[L.length - 1][1])}` }, { name: "Season", color: MUT, dash: "5 3", width: 1.6, pts: [[10, t10], [gp, t10]], label: "Season" }, ...(ty == null ? [] : [{ name: "Typ", color: INK, dash: "1 4", width: 2, pts: [[10, ty], [gp, ty]], label: G ? "No. 1 avg" : `${typ.slot} avg` }])],
        xmin: 10, xmax: gp, yfmt: (y) => (["p", "g", "a"].includes(k) && Math.abs(y - Math.round(y)) > 1e-6 ? y.toFixed(1) : fm(y)), xticks: niceTicks(10, gp, 4).filter((x) => x % 1 === 0).map((x) => [x, `Game ${x}`]), label: `${name} over each stretch of 10 games`, h: 250, hover: (x) => { const n = Math.max(10, Math.min(gp, Math.round(x))); say(n); return n; } });
    } else { fresh("digL").innerHTML = `<p class="sub">This chart needs more than 10 games.</p>`; $("#digR").innerHTML = `Season: ${fm(v)} in ${plural(gp, "game")}.`; }
    const vals = pool.map((r) => r[ci(k)]).filter((x) => x != null), lo = Math.min(...vals), hi = Math.max(...vals);
    $("#digS").textContent = `Against all ${vals.length} ranked ${F.group}`;
    strip(fresh("digD"), { all: vals, mine: typ && typ[k] != null ? [typ[k]] : [], value: v, color: c, lo: Math.min(lo, v ?? lo), hi: Math.max(hi, v ?? hi), fmt: fm, label: `${name}: ${nm} against every ranked ${one}` });
    $("#digN").textContent = `The curve is higher where more ${F.group} sit.${typ && typ[k] != null ? ` Small tick: ${typLab.toLowerCase().replace("no.", "No.")}, ${fm(typ[k])}.` : ""}${LOW.has(k) ? " Lower is better." : ""}`;
    const rk = ci("rk_" + k), srt = pool.filter((r) => r[rk]).sort((a, b) => a[rk] - b[rk]), me = srt.findIndex((r) => r[0] === F.id);
    const show = [...new Set([0, 1, 2, ...(me < 0 ? [3, 4] : [me - 2, me - 1, me, me + 1, me + 2])])].filter((i) => i >= 0 && i < srt.length).sort((a, b) => a - b); let prev = -1;
    $("#digB").innerHTML = `<div class="scroll"><table class="rc-t"><thead><tr><th class="l">Rank</th><th class="l">Player</th><th>Games</th><th>${esc(name)}</th></tr></thead><tbody>${show.map((i) => { const r = srt[i], gap = i - prev > 1 ? `<tr><td class="l" colspan="4"><span class="sub">${plural(i - prev - 1, "player")} between</span></td></tr>` : ""; prev = i;
      return `${gap}<tr class="${i === me ? "pc-me" : ""}"><td class="l">${ord(r[rk])}</td><td class="l">${lg(r[2], "lg tx")} ${i === me ? `<b style="color:${c}">${esc(r[1])}</b>` : `<a href="/nhl/players/?id=${r[0]}">${esc(r[1])}</a>`}</td><td>${r[4]}</td><td><b>${fm(r[ci(k)])}</b></td></tr>`; }).join("")}</tbody></table></div>`;
  };
  const dig = (k) => { $("#digK").value = k; $$(".pc-pick, .pc-lr").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.dig === k))); drawDig(k); };
  $$("[data-dig]").forEach((b) => b.addEventListener("click", () => { $("#dig").open = true; dig(b.dataset.dig); $("#dig").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" }); }));
  $("#digK").addEventListener("change", (e) => dig(e.target.value));
  $("#dig").addEventListener("toggle", () => drawDig($("#digK").value));

  /* ---------- the running total ---------- */
  const perG = (k) => (typ && typ[k] != null && (TOTAL.has(k)) ? typ[k] / gp : null);
  const drawRun = (k) => {
    const fm = runFmt(k), sgd = k === "gsae" || k === "fin", RR = F.years.map((y, i) => ({ s: y.season, y: F.runs[k][i] })), nowI = RR.length - 1, pace = perG(k);
    const end = (v) => (sgd ? sg(0)(v) : whole(v)), full = Math.max(G ? 20 : 84, ...RR.map((q) => q.y.length - 1)), n = G ? Math.ceil(full / 10) * 10 : full;
    const say = (x) => { const g = Math.max(1, Math.min(n, x)); $("#runR").innerHTML = `<b>After game ${g}</b>: ${RR.map((q, i) => (q.y[g] == null ? null : [i, `${i === nowI ? `<b style="color:${c}">` : "<span>"}${q.s} ${fm(q.y[g])}${i === nowI ? "</b>" : "</span>"}`])).filter(Boolean).reverse().map((q) => q[1]).join(" · ")}${pace == null ? "" : ` · ${esc(typLab.toLowerCase().replace("no.", "No."))} ${fm(pace * g)}`}`; };
    say(gp);
    responsive(fresh("runC"), (w) => {
      const bx = $("#runC"), H = w < 500 ? 300 : 360, m = { l: 40, r: w < 500 ? 122 : 134, t: 14, b: 28 }, svg = svgIn(bx, w, H, `${STAT[k][0]} by game, each season`);
      const all = [...RR.flatMap((q) => q.y), 0, ...(pace == null ? [] : [pace * n])], tk = niceTicks(Math.min(...all), Math.max(...all), 5), st = tk.length > 1 ? tk[1] - tk[0] : 1, lo = Math.floor(Math.min(...all) / st) * st, hi = Math.max(Math.ceil(Math.max(...all) / st) * st, lo + st);
      const X = (v) => m.l + (w - m.l - m.r) * v / n, Y = (v) => m.t + (H - m.t - m.b) * (hi - v) / (hi - lo);
      for (let v = lo; v <= hi + 1e-9; v += st) { const z = Math.abs(v) < 1e-9; el("line", { x1: m.l, x2: w - m.r, y1: Y(v), y2: Y(v), stroke: z ? INK : HAIR, "stroke-opacity": z ? 0.75 : 1 }, svg); txt(svg, m.l - 7, Y(v) + 4, st % 1 ? v.toFixed(1) : end(v), { "text-anchor": "end" }); }
      const sx = w < 500 ? 20 : 10; for (let g = sx; g <= n; g += sx) txt(svg, X(g), H - 8, g + sx > n ? `Game ${g}` : g, { "text-anchor": "middle" });
      const ends = RR.map((q, i) => ({ i, y: Y(q.y[q.y.length - 1]), t: `${q.s}: ${end(q.y[q.y.length - 1])}` })); if (pace != null) ends.push({ i: -1, y: Y(pace * n), t: `${G ? "No. 1" : typ.slot} avg: ${end(pace * n)}` });
      ends.sort((a, b) => a.y - b.y); for (let r = 0; r < 200; r++) { ends.forEach((e, i) => { if (i && e.y - ends[i - 1].y < 16) { const d = (16 - e.y + ends[i - 1].y) / 2; e.y += d; ends[i - 1].y -= d; } }); ends[0].y = Math.max(ends[0].y, m.t); ends[ends.length - 1].y = Math.min(ends[ends.length - 1].y, H - m.b); }
      if (pace != null) el("line", { x1: X(0), y1: Y(0), x2: X(n), y2: Y(pace * n), stroke: INK, "stroke-width": 2.6, "stroke-dasharray": "0.1 6", "stroke-linecap": "round" }, svg);
      RR.forEach((q, i) => { const now = i === nowI, prevS = i === nowI - 1; el("path", { d: path(q.y.map((v, g) => [X(g), Y(v)])), fill: "none", stroke: now ? c : INK, "stroke-width": now ? 4.5 : prevS ? 2.2 : 1.5, "stroke-opacity": now ? 1 : prevS ? 0.6 : 0.28, "stroke-linejoin": "round", "stroke-linecap": "round" }, svg); });
      const q = RR[nowI].y, gx = X(q.length - 1), gy = Y(q[q.length - 1]); el("circle", { cx: gx, cy: gy, r: 6.5, fill: c, stroke: PAPER, "stroke-width": 2 }, svg);
      ends.forEach((e) => { const src = e.i >= 0 ? RR[e.i].y : null, x0 = src ? X(src.length - 1) : X(n), y0 = src ? Y(src[src.length - 1]) : Y(pace * n); el("path", { d: `M${x0 + (e.i === nowI ? 8 : 3)},${y0} L${w - m.r + 8},${e.y}`, stroke: INK, "stroke-opacity": 0.25, "stroke-dasharray": "2 3", fill: "none" }, svg);
        txt(svg, w - m.r + 12, e.y + 4, e.t, { "font-size": w < 500 ? 12 : 13, "font-weight": e.i === nowI ? 800 : e.i === nowI - 1 || e.i < 0 ? 700 : 500, fill: e.i === nowI ? c : INK }); });
      const cur = el("line", { y1: m.t, y2: H - m.b, stroke: ACC, "stroke-width": 1.5, opacity: 0 }, svg), hit = el("rect", { x: m.l, y: 0, width: w - m.l - m.r, height: H - m.b, fill: "transparent", style: "touch-action:pan-y;cursor:crosshair" }, svg); let g0 = gp;
      const go = (g) => { g0 = Math.max(1, Math.min(n, g)); cur.setAttribute("x1", X(g0)); cur.setAttribute("x2", X(g0)); cur.setAttribute("opacity", 1); say(g0); }, mv = (ev) => { const r = svg.getBoundingClientRect(); go(Math.round(((ev.clientX - r.left) * w / r.width - m.l) / (w - m.l - m.r) * n)); };
      hit.addEventListener("pointermove", mv); hit.addEventListener("pointerdown", mv); svg.setAttribute("tabindex", "0"); svg.setAttribute("aria-description", "Left and right arrow keys step through the games.");
      svg.addEventListener("keydown", (e) => { if (e.key === "ArrowRight" || e.key === "ArrowLeft") { go(g0 + (e.key === "ArrowRight" ? 1 : -1)); e.preventDefault(); } });
    });
  };
  const drawAt = () => { const g = +$("#runN").value; $("#runNv").textContent = g;
    const cell = (k, i, now) => { const y = F.runs[k][i], v = y[Math.min(g, y.length - 1)]; return `<td>${g > y.length - 1 ? "\u2013" : now ? `<b style="color:${c}">${runFmt(k)(v)}</b>` : runFmt(k)(v)}</td>`; };
    $("#runT").innerHTML = `<div class="scroll"><table class="rc-t"><thead><tr><th class="l">Season</th><th>Games played</th>${runK.map((k) => `<th>${STAT[k][0]}</th>`).join("")}</tr></thead><tbody>${[...F.years.keys()].reverse().map((i) => `<tr><td class="l">${F.years[i].season}</td><td>${F.years[i].gp}</td>${runK.map((k) => cell(k, i, i === F.years.length - 1)).join("")}</tr>`).join("")}${typ ? `<tr><td class="l">${esc(typLab)}</td><td></td>${runK.map((k) => `<td>${perG(k) == null ? "" : runFmt(k)(perG(k) * g)}</td>`).join("")}</tr>` : ""}</tbody></table></div><p class="sub">A dash means that season had fewer games than this.</p>`; };
  drawRun(main); drawAt(); bindSeg("run", drawRun); $("#runN").addEventListener("input", drawAt);

  /* ---------- where he scores, or goals against ---------- */
  const st = { s: "all", h: "all", t: "" }, ss = (d) => F.seasons.findIndex((x) => { const y = +x.slice(0, 4); return d >= `${y}-09-01` && d < `${y + 1}-08-01`; });
  const goalT = (id, rows, { who: wl, empty: em }) => { const b = $(id); if (!b) return; if (!rows.length) { b.innerHTML = `<p class="sub">${em}</p>`; return; }
    table(b, [{ k: "d", label: "Date", cls: "l", fmt: (x) => { const t = fmtDate(x[0], { month: "short", day: "numeric", year: "numeric" }); return recap.has(x[1]) ? `<a href="/nhl/games/?id=${x[1]}">${t}</a>` : t; }, sort: (x) => x[0] + String(x[8]) + String(x[9]).padStart(4, "0") }, { k: "o", label: "Opponent", cls: "l", fmt: (x) => `${lg(x[2], "lg tx")} ${esc(place(x[2]))}`, sort: (x) => place(x[2]) },
      { k: "w", label: wl, cls: "l", fmt: (x) => esc(x[3]) || "\u2013", sort: (x) => last(x[3]) }, { k: "t", label: "Shot", cls: "l", fmt: (x) => TYPES[x[4]], sort: (x) => x[4] }, { k: "f", label: "Distance", fmt: (x) => `${x[5]} ft`, sort: (x) => x[5] }, { k: "x", label: "Chance to score", fmt: (x) => `${Math.max(1, Math.round(100 * x[6]))}%`, sort: (x) => x[6] }, { k: "h", label: "Strength", cls: "l", fmt: (x) => HOW[x[7]], sort: (x) => x[7] }],
    rows, { sort: "d", caption: "Goals", limit: 15 }); };
  const drawRink = () => {
    const hit = F.shots.filter((x) => (st.s === "all" || x[1] === +st.s) && (st.h === "all" || x[3] === +st.h) && (st.t === "" || x[2] === +st.t)), any = st.s === "all" && st.h === "all" && st.t === "";
    const m = new Map(); hit.forEach((x) => { const q = m.get(x[0]) || [...F.cells[x[0]], 0, 0, 0]; q[2]++; q[3] += x[5]; q[4] += x[6] / 1000; m.set(x[0], q); });
    const sum = (col, i) => hit.reduce((q, x) => (x[col] === i ? { shots: q.shots + 1, goals: q.goals + x[5], avg: q.avg + x[6] / 1000 } : q), { shots: 0, goals: 0, avg: 0 });
    $("#rk1k").innerHTML = rink($("#rk1"), [...m.values()], { c, c2, label: `${goalNm}: goals and shots by place`, say: (q) => `<b>${plural(q[3], "goal")}</b> on ${plural(q[2], "shot")}<br>Average: ${q[4].toFixed(1)}` });
    $("#rkZ").innerHTML = AREAS.map((n) => box(n, any ? F.zones[n] : sum(4, ZONES.indexOf(n)), G)).join("");
    $("#rkT").innerHTML = TYPES.map((n, i) => box(n, any ? F.types[i] : sum(2, i), G)).join("");
    const g = any ? ZONES.reduce((q, n) => q + F.zones[n].goals, 0) : hit.reduce((q, x) => q + x[5], 0), av = any ? ZONES.reduce((q, n) => q + F.zones[n].avg, 0) : hit.reduce((q, x) => q + x[6] / 1000, 0);
    $("#rkS").innerHTML = hit.length ? `<b>${plural(g, "goal")}</b> on ${hit.length.toLocaleString("en-US")} ${hit.length === 1 ? "shot" : "shots"}. Average: ${av.toFixed(1)}.` : "No shots with these filters.";
    goalT("#rkG", F.goals.filter((x) => (st.s === "all" || ss(x[0]) === +st.s) && (st.h === "all" || x[7] === +st.h) && (st.t === "" || x[4] === +st.t)), { who: G ? "Scorer" : "Goalie", empty: "No goals with these filters." });
  };
  drawRink(); bindSeg("rs", (v) => { st.s = v; drawRink(); }); bindSeg("rh", (v) => { st.h = v; drawRink(); }); $("#rt").addEventListener("change", (e) => { st.t = e.target.value; drawRink(); });
  if (!G) {
    $("#rk2k").innerHTML = rink($("#rk2"), F.setups.cells, { c, c2, shotsToo: false, label: "Goals he set up, by where the shot came from", say: (q) => `<b>${plural(q[3], "goal")}</b> set up from here` });
    goalT("#stG", F.setups.rows, { who: "Scorer", empty: "None yet." });
    if ($("#stW")) { const n = {}; F.setups.rows.forEach((x) => { n[x[3]] = (n[x[3]] || 0) + 1; }); table($("#stW"), [{ k: "w", label: "Finished by", cls: "l", fmt: (x) => esc(x[0]), sort: (x) => last(x[0]) }, { k: "n", label: "Goals", fmt: (x) => `<b>${x[1]}</b>`, sort: (x) => x[1] }, { k: "s", label: "Share", fmt: (x) => share(x[1] / F.setups.goals), sort: (x) => x[1] }], Object.entries(n), { sort: "n", caption: "Who finished them", limit: 15 }); }
  }

  /* ---------- rank by season, and form ---------- */
  const drawYr = () => { if (!$("#yrD").open) return; const k = $("#yrK").value, pts = F.years.map((y, i) => [i, y.rank[k] ? -y.rank[k] : null, `<b>${y.season}</b>: ${ord(y.rank[k])} of ${y.of}<br>${STAT[k][0]}: ${STAT[k][2](y[k])}`]), low = Math.max(0, ...F.years.map((y) => y.rank[k] || 0)), of = Math.max(2, Math.min(Math.max(...F.years.map((y) => y.of)), Math.max(12, Math.ceil(low * 1.3)))), b = fresh("yrC");
    if (pts.filter((q) => q[1]).length < 1) { b.innerHTML = `<p class="sub">No ranked season yet.</p>`; return; }
    lines(b, { series: [{ color: c, pts, width: 3, dots: true, r: 5 }], ymin: -of, ymax: -1, yticks: [-1, -Math.round(of / 4), -Math.round(of / 2), -Math.round(3 * of / 4), -of], yfmt: (v) => ord(-v), xmin: 0, xmax: Math.max(F.years.length - 1, 1), xticks: F.years.map((y, i) => [i, y.season.slice(2)]), endLabels: false, h: 240, label: `Rank in ${STAT[k][0].toLowerCase()} by season` }); };
  $("#yrK").addEventListener("change", drawYr); $("#yrD").addEventListener("toggle", drawYr);
  const spans = ["5", "10", "20"].filter((n) => F.spans[n]);
  $("#tenT").innerHTML = `<div class="scroll"><table class="rc-t"><thead><tr><th class="l">Number</th>${spans.map((n) => `<th>Last ${n}</th>`).join("")}<th>Season</th><th>Rank, last 10</th><th>Rank, season</th></tr></thead><tbody>${Object.keys(S).map((k) => `<tr><td class="l">${STAT[k][0]}</td>${spans.map((n) => `<td>${STAT[k][2](F.spans[n][k])}</td>`).join("")}<td><b>${STAT[k][2](S[k].v)}</b></td><td>${F.form_rank && F.form_rank[k] ? ord(F.form_rank[k]) : "\u2013"}</td><td>${S[k].rank ? ord(S[k].rank) : "\u2013"}</td></tr>`).join("")}</tbody></table></div>`;
}
