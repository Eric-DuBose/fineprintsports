/* NHL deep pages: playoff odds (with the what-if simulator and the rooting guide), players, Fine Print metrics, cap and
   contracts, plus the team-page sections that use them. Data: /data/nhl/{playoffs,schedule,players,metrics}.json and
   rosters/<TEAM>.json (site/scripts/export/nhl_deep.py). Same house rules as nhl.js: no bar, pie, ring or donut charts;
   win chances and odds as whole percents; every stat with its league rank and last-10 trend. */
import {
  $, $$, esc, ord, pc, f1, f2, f3, sgn, plural, fmtDate, longDate, qs, mean, get, tryGet, logo, INK, MUT, HAIR, PAPER, ACC, mix,
  hoverable, arrow, spark, statCell, toc, seg, section, note, table, lines, mount, bindSeg, empty, responsive, svgIn, el, txt,
} from "./core.js";
import { prepare, run, endingProbs, ENDINGS } from "./nhl-sim.js";

const S = "nhl";
let IX = null, SC = null;
const ix = async () => (IX = IX || (await get(S, "index.json")));
const place = (t) => (IX && IX.teams[t] && IX.teams[t].place) || t;
const inkOf = (t) => (SC && SC.ink && SC.ink[t]) || (IX && IX.teams[t] && IX.teams[t].ink) || INK;
const pair = (a, h) => (SC && SC.pairs && SC.pairs[`${a}@${h}`]) || [inkOf(a), inkOf(h)];
const lg = (t, cls) => logo(S, t, cls);
const tn = (t, color) => `<b class="tn" style="color:${color || inkOf(t)}">${esc(place(t))}</b>`;
const tlink = (t, color) => `<span class="tw">${lg(t)}<a href="/nhl/teams/?t=${esc(t)}" style="color:${color || inkOf(t)};font-weight:700">${esc(place(t))}</a></span>`;
const plink = (id, name) => `<a href="/nhl/players/?id=${id}">${esc(name)}</a>`;
const sig = (x) => 1 / (1 + Math.exp(-x));
/** Season odds: whole percents; 0 or all of 10,000 runs still reads "<1%" or ">99%" (a simulation does not prove anything). */
export const odd = (x) => (x == null || isNaN(x) ? "-" : x <= 0 ? "<1%" : x >= 1 ? ">99%" : pc(x));
const dpts = (a, b) => (a == null || b == null ? "" : Math.round(100 * a) - Math.round(100 * b));
const chg = (v) => (v === "" || v == null ? "" : v === 0 ? `<span class="ar flat">0</span>` : `<span class="ar ${v > 0 ? "up" : "down"}">${v > 0 ? "▲" : "▼"}${Math.abs(v)}</span>`);
const END_TXT = (a, h) => ({ HR: `${place(h)} in regulation`, HO: `${place(h)} in OT or a shootout`, AO: `${place(a)} in OT or a shootout`, AR: `${place(a)} in regulation` });
const heatCell = (x, color) => `<td class="hm" style="background:${x > 0.005 ? mix(color, Math.min(0.85, 0.12 + x * 1.4)) : "transparent"};color:${x > 0.42 ? "#fff" : INK}">${x >= 0.005 ? Math.round(100 * x) : ""}</td>`;
const schedule = async () => (SC = SC || (await tryGet(S, "schedule.json")));

/* ================= PLAYOFFS ================= */
/* Cup chances above 25% are past anything the season sim has been tested on (Model Reviewer, Dec 23 2026). */
const CUP_TESTED = 0.25;
const cupCaveat = (names) => `A Cup chance above 25% (${names}) is beyond anything this model has been tested on: in the backtest the top team never went past 25%. For scale, the team with the best regular-season record won the Cup 2 times in the 20 seasons from 2005-06 to 2024-25. <a href="/nhl/models/season-simulation/">How the simulation works</a>.`;
async function playoffs() {
  await ix(); await schedule();
  const P = await get(S, "playoffs.json");
  const H = P.history || [];
  const prev = (k) => (H.length > k ? H[H.length - 1 - k].odds : null);
  const y1 = prev(1), y7 = prev(Math.min(7, H.length - 1));
  const conf = Object.keys(P.conferences);
  const st = { group: "conf", team: qs("t") || localStorage.getItem("fp-nhl-team") || P.teams[0] };
  const lgRank = Object.fromEntries([...P.teams].sort((a, b) => P.odds[b].playoffs - P.odds[a].playoffs || P.odds[b].pts - P.odds[a].pts).map((t, i) => [t, i + 1]));
  const tbl = P.sim.table, TI = Object.fromEntries(P.teams.map((t, i) => [t, i]));
  const cur = (t, k) => tbl[k][TI[t]];
  const nextDay = P.rooting && P.rooting.day;
  mount(`<p class="kick">NHL · Playoff odds</p><h1>Playoff odds</h1>
    <p class="dek">The rest of the regular season and all four playoff rounds, played ${P.n.toLocaleString()} times from the house pregame model. As of the morning of ${esc(longDate(P.asof))}: every game before today is final.</p>
    <div class="figs"><div><b>${P.n.toLocaleString()}</b><span>Simulated seasons, same seed every day so a change is the games, not the dice</span></div>
      <div><b>${P.sim.games.length}</b><span>Regular-season games left, each with its own win chance</span></div>
      <div><b>${H.length}</b><span>Mornings in the trend lines, each rerun from only the games before it</span></div></div>
    ${toc([["p-odds", "The odds"], ["p-trend", "30-day trend"], ["p-seed", "Where they finish"], ["p-root", "Rooting guide"], ["p-what", "What if"], ["p-how", "How it works"]])}
    ${section("p-odds", "The odds", `Playoff chance with its league rank and the change in points since yesterday and since a week ago, then each later step. Projected points: the average finish with the middle 80% of runs.`, `<div class="ctl">${seg("group", [["conf", "Conference"], ["div", "Division"], ["lg", "League"]], st.group, "Group")}</div><div id="oddsT"></div>`)}
    ${section("p-trend", "The last 30 days", "Playoff chance each morning, by division. Each morning is a full rerun using only the games played before it.", `<div class="two">${Object.keys(P.divisions).map((d) => `<div><h3>${d}</h3><div class="svgbox ptr" data-d="${d}"></div></div>`).join("")}</div>`)}
    ${section("p-seed", "Where they finish", "Chance of each final place in the conference (1 to 16). Darker is likelier; numbers are percents, blank below one half of one percent.", `<div id="seeds"></div>`)}
    ${section("p-root", nextDay ? `Rooting guide: ${esc(longDate(nextDay))}` : "Rooting guide", "Pick a team. Every game on the next game day, ranked by how much its result moves that team's playoff chance. Each ending is fixed in turn while every other game keeps the same draws, so the gaps are that game alone.", `<div class="ctl"><label class="pick">Team <select id="rtTeam">${[...P.teams].sort((a, b) => place(a).localeCompare(place(b))).map((t) => `<option value="${t}" ${t === st.team ? "selected" : ""}>${esc(place(t))}</option>`).join("")}</select></label></div><div id="root"></div>`)}
    ${section("p-what", "What if", "Set any result and the season reruns in your browser (5,000 runs on the same draws for the model and for your picks, so only your picks differ). Leave a game on Model to let the model decide it.", `<div class="ctl"><label class="pick">Games of <select id="wfTeam"><option value="">every team</option>${[...P.teams].sort((a, b) => place(a).localeCompare(place(b))).map((t) => `<option value="${t}">${esc(place(t))}</option>`).join("")}</select></label><label class="pick">Through <select id="wfDays"><option value="7">the next 7 days</option><option value="14">the next 14 days</option><option value="31">the next month</option><option value="400">the rest of the season</option></select></label><button type="button" class="chip" id="wfReset">Clear my picks</button></div><div class="two"><div id="wfGames" class="scroll tall"></div><div><p class="readout" id="wfMsg">No picks yet. The table shows the model's run in your browser.</p><div id="wfOut"></div></div></div>`)}
    ${section("p-how", "How it works", "", `<div class="math"><p><b>Each game.</b> The pregame model's win chance for the home team, from the five inputs it uses for the tonight card (5-on-5 expected-goal share, the likely goalie, special teams, lineup and back-to-back), fit on every game before today. Home ice is worth ${f1(100 * (sig(P.sim.home) - 0.5))} points of win chance in an even matchup.</p>
      <p><b>Uncertainty.</b> Each run moves every team's rating by a random amount (standard deviation ${P.tau} in log odds), the same for all of its games in that run. Chosen on four past seasons: smaller made the ranges too narrow, larger made the odds worse.</p>
      <p><b>How it ends.</b> Overtime or a shootout in about ${Math.round(100 * sig(P.sim.ends.ot_a))}% of even games and fewer in mismatches; ${Math.round(100 * P.sim.ends.so)}% of those go to a shootout (it matters for the regulation-plus-overtime-wins tiebreaker).</p>
      <p><b>Standings.</b> Points, then regulation wins, regulation plus overtime wins, wins, head-to-head points, goal differential, then a coin flip. Top three in each division plus two wild cards per conference.</p>
      <p><b>Playoffs.</b> Best of seven, 2-2-1-1-1, home ice to the better regular season, each game from the two teams' strengths and the same run's shifts. Checked against the last four playoffs (60 series): these series chances beat a coin flip, and pulling them closer to 50% made them worse.</p>
      <p>Backtested on 2022-23 to 2025-26 from four dates each season. The math, the backtest and the review: <a href="/nhl/models/season-simulation/">Season simulation</a>.</p></div>`)}
    ${note(`Through ${esc(longDate(H.length ? H[H.length - 1].asof : P.asof))}. Model: <a href="/nhl/models/pregame-win-chance/">pregame win chance</a> and <a href="/nhl/models/season-simulation/">season simulation</a>. Schedule and results: NHL.`)}`);

  // odds table
  const drawOdds = () => {
    const groups = st.group === "lg" ? [["League", P.teams]] : st.group === "conf" ? conf.map((c) => [c + " Conference", P.teams.filter((t) => P.conferences[c].some((d) => P.divisions[d].includes(t)))]) : Object.entries(P.divisions).map(([d, ts]) => [d, ts]);
    $("#oddsT").innerHTML = groups.map(([g], i) => `<h3>${esc(g)}</h3><div data-og="${i}"></div>`).join("");
    groups.forEach(([g, ts], i) => {
      const rows = ts.map((t) => ({ t, o: P.odds[t], tr: H.map((h) => h.odds[t] && h.odds[t][0]) }));
      table($(`[data-og="${i}"]`), [
        { k: "t", label: "Team", cls: "l", fmt: (r) => tlink(r.t), sort: (r) => place(r.t) },
        { k: "now", label: "Now", fmt: (r) => `${cur(r.t, "pts")} <span class="sub">${cur(r.t, "gp")} GP</span>`, sort: (r) => cur(r.t, "pts") },
        { k: "pts", label: "Projected", fmt: (r) => `<b>${Math.round(r.o.pts)}</b> <span class="sub">${Math.round(r.o.p10)}-${Math.round(r.o.p90)}</span>`, sort: (r) => r.o.pts },
        { k: "po", label: "Playoffs", fmt: (r) => `<b>${odd(r.o.playoffs)}</b> <span class="rk">${ord(lgRank[r.t])}</span>`, sort: (r) => r.o.playoffs },
        { k: "d1", label: "1 day", fmt: (r) => chg(y1 && y1[r.t] ? dpts(r.o.playoffs, y1[r.t][0]) : ""), sort: (r) => (y1 && y1[r.t] ? r.o.playoffs - y1[r.t][0] : 0) },
        { k: "d7", label: "7 days", fmt: (r) => chg(y7 && y7[r.t] ? dpts(r.o.playoffs, y7[r.t][0]) : ""), sort: (r) => (y7 && y7[r.t] ? r.o.playoffs - y7[r.t][0] : 0) },
        { k: "sp", label: "30 days", nosort: true, fmt: (r) => spark(r.tr, inkOf(r.t), { lo: 0, hi: 1, ref: 0.5 }) },
        { k: "div", label: "Win division", fmt: (r) => odd(r.o.division), sort: (r) => r.o.division },
        { k: "pres", label: "Best record", fmt: (r) => odd(r.o.presidents), sort: (r) => r.o.presidents, title: "Presidents' Trophy" },
        { k: "r2", label: "2nd round", fmt: (r) => odd(r.o.r2), sort: (r) => r.o.r2 },
        { k: "r3", label: "Conf. final", fmt: (r) => odd(r.o.r3), sort: (r) => r.o.r3 },
        { k: "fin", label: "Cup final", fmt: (r) => odd(r.o.final), sort: (r) => r.o.final },
        { k: "cup", label: "Cup", fmt: (r) => `<b>${odd(r.o.cup)}</b>${r.o.cup > CUP_TESTED ? "<sup>*</sup>" : ""}`, sort: (r) => r.o.cup },
      ], rows, { sort: "po", caption: `${g} playoff odds` });
    });
    const hot = Object.entries(P.odds).filter(([, o]) => o.cup > CUP_TESTED).map(([t]) => t);
    if (hot.length) $("#oddsT").insertAdjacentHTML("beforeend", note("* " + cupCaveat(hot.map((t) => esc(t)).join(", "))));
  };
  drawOdds();
  bindSeg("group", (v) => { st.group = v; drawOdds(); });

  // trends
  $$(".ptr").forEach((box) => {
    const ts = P.divisions[box.dataset.d];
    lines(box, {
      series: ts.map((t) => ({ name: place(t), color: inkOf(t), pts: H.map((h, i) => [i, h.odds[t] ? 100 * h.odds[t][0] : null]), width: 2, label: `${box.clientWidth < 420 ? t : place(t)} ${odd(P.odds[t].playoffs)}` })),
      ymin: 0, ymax: 100, yticks: [0, 25, 50, 75, 100], yfmt: (v) => Math.round(v) + "%", h: 250, label: `${box.dataset.d} playoff chance by morning`,
      xticks: H.map((h, i) => [i, fmtDate(h.asof)]).filter((_, i) => i % 7 === 0 || i === H.length - 1),
    });
  });

  // seeds heat table per conference
  $("#seeds").innerHTML = conf.map((c) => {
    const ts = P.teams.filter((t) => P.conferences[c].some((d) => P.divisions[d].includes(t))).sort((a, b) => P.odds[b].pts - P.odds[a].pts);
    return `<h3>${esc(c)}</h3><div class="scroll"><table class="heat"><thead><tr><th class="l">Team</th>${[...Array(16).keys()].map((i) => `<th>${i + 1}</th>`).join("")}<th>Playoffs</th></tr></thead><tbody>${ts.map((t) => `<tr><td class="l tm">${tlink(t)}</td>${P.odds[t].confp.map((x) => heatCell(x, inkOf(t))).join("")}<td><b>${odd(P.odds[t].playoffs)}</b></td></tr>`).join("")}</tbody></table></div>`;
  }).join("") + note("Places 1 to 16 in the conference by points and tiebreakers. A division's top three take the first playoff spots even from a lower conference place, so a 9th-place finish can still make it.");

  // rooting guide
  const X = prepare(P);
  const drawRoot = () => {
    const t = st.team, R = P.rooting;
    if (!R || !R.games || !R.games.length) { $("#root").innerHTML = empty("No games left on the schedule."); return; }
    const base = R.base[t];
    const rows = R.games.map((g) => {
      const v = ENDINGS.map((o) => g.odds[o][t]);
      const swing = Math.max(...v) - Math.min(...v);
      const best = ENDINGS[v.indexOf(Math.max(...v))];
      return { g, v, swing, best };
    }).sort((a, b) => b.swing - a.swing);
    const mine = rows.find((r) => r.g.home === t || r.g.away === t);
    $("#root").innerHTML = `<p class="callout">${tn(t)}: ${odd(base)} to make the playoffs before the ${esc(fmtDate(R.day, { weekday: "long" }))} games.${mine ? "" : " Not playing that day."} <span id="rtBest"></span></p>
      <div class="scroll"><table><thead><tr><th class="l">Game</th><th class="l">Root for</th><th>Swing</th>${["Home in regulation", "Home in OT/SO", "Away in OT/SO", "Away in regulation"].map((x) => `<th>${x}</th>`).join("")}</tr></thead><tbody>
      ${rows.map(({ g, v, swing, best }) => {
        const [ca, ch] = pair(g.away, g.home), et = END_TXT(g.away, g.home);
        const fav = best.startsWith("H") ? g.home : g.away;
        return `<tr><td class="l wrap" style="min-width:190px">${lg(g.away)} <b style="color:${ca}">${esc(place(g.away))}</b> at ${lg(g.home)} <b style="color:${ch}">${esc(place(g.home))}</b><br><span class="sub">Model: ${esc(place(g.p >= 0.5 ? g.home : g.away))} ${pc(Math.max(g.p, 1 - g.p))}</span></td>
          <td class="l wrap" style="min-width:120px">${swing < 0.0015 ? `<span class="sub">Makes no difference</span>` : `<b style="color:${fav === g.home ? ch : ca}">${esc(et[best])}</b>`}</td><td><b>${(100 * swing).toFixed(1)}</b></td>
          ${ENDINGS.map((o, i) => `<td>${odd(v[i])} <span class="sub">${pc(g.probs[o])}</span></td>`).join("")}</tr>`;
      }).join("")}</tbody></table></div>
      ${note("Swing: the gap in points of playoff chance between the best and worst ending of that game for this team. Each cell: the team's playoff chance if the game ends that way, then how likely the model thinks that ending is. Ranked by swing.")}`;
    // the best night: every game goes this team's way (browser run on the same draws)
    setTimeout(() => {
      const forced = new Map(rows.filter((r) => r.swing >= 0.0015).map((r) => [X.gidIndex.get(r.g.gid), r.best]));
      if (!forced.size) return;
      const a = run(X, new Map(), { n: 3000 })[t].playoffs, b = run(X, forced, { n: 3000 })[t].playoffs;
      const sp = $("#rtBest"); if (sp) sp.innerHTML = `If every game that matters goes their way, that rises about <b>${Math.round(100 * (b - a))} points</b>.`;
    }, 30);
  };
  drawRoot();
  $("#rtTeam").addEventListener("change", (e) => { st.team = e.target.value; localStorage.setItem("fp-nhl-team", st.team); drawRoot(); });

  // what if
  const picks = new Map();
  const drawGames = () => {
    const tm = $("#wfTeam").value, days = +$("#wfDays").value;
    const d0 = P.sim.games.length ? P.sim.games[0][1] : P.asof;
    const lim = new Date(Date.parse(d0) + days * 864e5).toISOString().slice(0, 10);
    const gs = P.sim.games.filter(([gid, d, h, a]) => d < lim && (!tm || h === tm || a === tm));
    let lastD = null;
    $("#wfGames").innerHTML = gs.length ? `<table><tbody>${gs.map(([gid, d, h, a, p]) => {
      const [ca, ch] = pair(a, h), cur_ = picks.get(gid) || "";
      const pr = endingProbs(p, P.sim.ends);
      const hd = d !== lastD ? `<tr><td class="grp l" colspan="2">${esc(fmtDate(d, { weekday: "short", month: "short", day: "numeric" }))}</td></tr>` : ""; lastD = d;
      return `${hd}<tr><td class="l"><b style="color:${ca}">${esc(place(a))}</b> at <b style="color:${ch}">${esc(place(h))}</b><br><span class="sub">Model: ${esc(place(p >= 0.5 ? h : a))} ${pc(Math.max(p, 1 - p))}</span></td>
        <td class="l"><select data-g="${gid}" aria-label="${esc(place(a))} at ${esc(place(h))}"><option value="">Model</option>${ENDINGS.map((o, i) => `<option value="${o}" ${cur_ === o ? "selected" : ""}>${esc(END_TXT(a, h)[o])} (${pc(pr[i])})</option>`).join("")}</select></td></tr>`;
    }).join("")}</tbody></table>` : empty("No games in that window.");
    $$("#wfGames select").forEach((s) => s.addEventListener("change", () => { s.value ? picks.set(+s.dataset.g, s.value) : picks.delete(+s.dataset.g); rerun(); }));
  };
  let baseRun = null, timer = null;
  const rerun = () => {
    clearTimeout(timer);
    $("#wfMsg").textContent = "Running 5,000 seasons…";
    timer = setTimeout(() => {
      baseRun = baseRun || run(X, new Map(), { n: 5000 });
      const forced = new Map([...picks].map(([gid, o]) => [X.gidIndex.get(gid), o]));
      const mine = forced.size ? run(X, forced, { n: 5000 }) : baseRun;
      $("#wfMsg").innerHTML = forced.size ? `${plural(forced.size, "result")} set. Change: points of chance against the model's run on the same draws.` : "No picks yet. The table shows the model's run in your browser.";
      const tm = $("#wfTeam").value;
      const rows = P.teams.map((t) => ({ t, a: baseRun[t], b: mine[t] }));
      table($("#wfOut"), [
        { k: "t", label: "Team", cls: "l", fmt: (r) => tlink(r.t), sort: (r) => place(r.t) },
        { k: "po", label: "Playoffs", fmt: (r) => `<b>${odd(r.b.playoffs)}</b>`, sort: (r) => r.b.playoffs },
        { k: "ch", label: "Change", fmt: (r) => chg(dpts(r.b.playoffs, r.a.playoffs)), sort: (r) => Math.abs(r.b.playoffs - r.a.playoffs) },
        { k: "div", label: "Division", fmt: (r) => odd(r.b.division), sort: (r) => r.b.division },
        { k: "cup", label: "Cup", fmt: (r) => odd(r.b.cup), sort: (r) => r.b.cup },
        { k: "pts", label: "Points", fmt: (r) => `${Math.round(r.b.pts)} <span class="sub">${r.b.p10}-${r.b.p90}</span>`, sort: (r) => r.b.pts },
      ], tm ? [...rows.filter((r) => r.t === tm), ...rows.filter((r) => r.t !== tm)] : rows, { sort: forced.size ? "ch" : "po", caption: "Your scenario" });
    }, 40);
  };
  drawGames(); rerun();
  $("#wfTeam").addEventListener("change", () => { drawGames(); rerun(); });
  $("#wfDays").addEventListener("change", drawGames);
  $("#wfReset").addEventListener("click", () => { picks.clear(); drawGames(); rerun(); });
}

/* ================= PLAYERS ================= */
const SK_COLS = [["gp", "GP", 0], ["g", "G", 0], ["a", "A", 0], ["p", "P", 0], ["toi", "TOI", 1], ["sog", "Shots", 0], ["ixg", "ixG", 1], ["ixg5", "5v5 ixG", 1], ["gmx", "G − ixG", 1], ["gs", "GS/GP", 2], ["pts60", "P/60", 2], ["pm", "+/-", 0], ["blk", "Blocks", 0], ["hits", "Hits", 0], ["pim", "PIM", 0], ["fo", "FO%", 1]];
const GK_COLS = [["gp", "GP", 0], ["svp", "SV%", 3], ["gsax", "GSAx", 1], ["gaa", "GAA", 2], ["sa", "Shots faced", 0], ["gs", "GS/GP", 2]];
const fmtK = (k, d) => (v) => (v == null ? "-" : k === "svp" ? f3(v) : ["gmx", "gsax", "pm"].includes(k) ? sgn(v, d) : (+v).toFixed(d));

async function players() {
  await ix();
  const id = qs("id");
  if (id) return playerPage(+id);
  const PJ = await get(S, "players.json");
  const ci = (cols, k) => cols.indexOf(k);
  const st = { kind: qs("g") ? "g" : "s", team: qs("t") || "", pos: "all", min: 10, q: "" };
  const teams = Object.keys(IX.teams).sort((a, b) => place(a).localeCompare(place(b)));
  mount(`<p class="kick">NHL · Players</p><h1>Every player, season to date</h1>
    <p class="dek">${PJ.skaters.length} skaters and ${PJ.goalies.length} goalies. Each name opens a page with every game, the trends and how he ranks. Individual expected goals (ixG) are the chances of his own shots under FP-xG; Game Score is one number for a night's work.</p>
    <div class="ctl">${seg("kind", [["s", "Skaters"], ["g", "Goalies"]], st.kind, "Players")}
      <label class="pick">Team <select id="plT"><option value="">All</option>${teams.map((t) => `<option value="${t}" ${t === st.team ? "selected" : ""}>${esc(place(t))}</option>`).join("")}</select></label>
      <span id="plPos">${seg("pos", [["all", "All"], ["F", "Forwards"], ["D", "Defense"]], st.pos, "Position")}</span>
      <label class="pick">Min. games <input id="plMin" type="number" min="0" max="84" value="${st.min}" style="width:72px"></label>
      <label class="pick">Find <input id="plQ" type="search" placeholder="Name" style="width:160px"></label></div>
    <div id="plTab"></div>
    ${note(`Ranks: among skaters with ${PJ.sk_min}+ games and goalies with ${PJ.gk_min}+. Expected goals: <a href="/nhl/models/expected-goals/">FP-xG</a>. Game Score: <a href="/nhl/models/game-score/">the weights</a> (on-ice goals are plus-minus until we pull shift charts). Data: NHL play-by-play and box scores.`)}`);
  const draw = () => {
    $("#plPos").style.display = st.kind === "s" ? "" : "none";
    const C = st.kind === "s" ? PJ.sk_cols : PJ.gk_cols;
    let rows = (st.kind === "s" ? PJ.skaters : PJ.goalies).filter((r) => (!st.team || r[2] === st.team) && r[4] >= st.min && (!st.q || r[1].toLowerCase().includes(st.q)) && (st.kind === "g" || st.pos === "all" || (st.pos === "D" ? r[3] === "D" : r[3] !== "D")));
    const base = [{ k: "name", label: "Player", cls: "l", fmt: (r) => `${plink(r[0], r[1])} <span class="sub">${esc(r[3])}</span>`, sort: (r) => r[1] },
      { k: "team", label: "Team", cls: "l", fmt: (r) => `<span class="tw">${lg(r[2])}<span style="color:${inkOf(r[2])};font-weight:700">${esc(r[2])}</span></span>`, sort: (r) => r[2] }];
    const cols = st.kind === "s"
      ? [...base, ...[["gp", "GP"], ["g", "G"], ["a", "A"], ["p", "P"], ["toi", "TOI"], ["sog", "Shots"], ["ixg", "ixG"], ["gs", "GS/GP"], ["pm", "+/-"]].map(([k, l]) => ({ k, label: l, fmt: (r) => (r[ci(C, k)] == null ? "-" : k === "pm" ? sgn(r[ci(C, k)], 0) : k === "p" ? `<b>${r[ci(C, k)]}</b>` : k === "gs" ? f2(r[ci(C, k)]) : k === "ixg" || k === "toi" ? f1(r[ci(C, k)]) : esc(r[ci(C, k)])), sort: (r) => r[ci(C, k)] }))]
      : [...base, ...[["gp", "GP"], ["svp", "SV%"], ["gsax", "GSAx"], ["gaa", "GAA"], ["gs", "GS/GP"]].map(([k, l]) => ({ k, label: l, fmt: (r) => (r[ci(C, k)] == null ? "-" : k === "svp" ? f3(r[ci(C, k)]) : k === "gsax" ? `<b>${sgn(r[ci(C, k)], 1)}</b>` : k === "gaa" || k === "gs" ? f2(r[ci(C, k)]) : esc(r[ci(C, k)])), sort: (r) => (k === "gaa" ? -r[ci(C, k)] : r[ci(C, k)]) }))];
    table($("#plTab"), cols, rows, { sort: st.kind === "s" ? "p" : "gsax", caption: st.kind === "s" ? "Skaters" : "Goalies", limit: st.q || st.team ? null : 100 });
  };
  draw();
  bindSeg("kind", (v) => { st.kind = v; st.min = v === "g" ? 5 : 10; $("#plMin").value = st.min; draw(); });
  bindSeg("pos", (v) => { st.pos = v; draw(); });
  $("#plT").addEventListener("change", (e) => { st.team = e.target.value; draw(); });
  $("#plMin").addEventListener("input", (e) => { st.min = +e.target.value || 0; draw(); });
  $("#plQ").addEventListener("input", (e) => { st.q = e.target.value.trim().toLowerCase(); draw(); });
}

const rollN = (arr, n) => arr.map((_, i) => (i + 1 >= Math.min(n, 3) ? mean(arr.slice(Math.max(0, i - n + 1), i + 1)) : null));

async function playerPage(id) {
  const PJ = await get(S, "players.json");
  const row = PJ.skaters.find((r) => r[0] === id) || PJ.goalies.find((r) => r[0] === id);
  if (!row) { mount(empty("No player with that id this season. <a href=\"/nhl/players/\">Every player</a>.")); return; }
  const R = await get(S, `rosters/${row[2]}.json`);
  const p = R.players.find((x) => x.id === id);
  const c = inkOf(row[2]);
  const recap = new Set(Object.values(IX.games).flat().filter((g) => g.recap).map((g) => g.id));
  const L = p.log, K = p.goalie ? R.gk_cols : R.sk_cols, ix_ = (k) => K.indexOf(k);
  const col = (k) => L.map((x) => x[ix_(k)]);
  const cols = p.goalie ? GK_COLS : SK_COLS;
  const s = p.s;
  const head = p.goalie
    ? [["svp", "Save %", f3], ["gsax", "Goals saved above expected", (v) => sgn(v, 1)], ["gp", "Games", (v) => v], ["gs", "Game Score per game", f2]]
    : [["p", "Points", (v) => v], ["g", "Goals", (v) => v], ["ixg", "Individual xG", f1], ["gs", "Game Score per game", f2]];
  mount(`<p class="crumb"><a href="/nhl/players/">Players</a> · <a href="/nhl/teams/?t=${row[2]}">${esc(place(row[2]))}</a>${p.teams.length > 1 ? ` · also played for ${p.teams.filter((t) => t !== row[2]).map((t) => esc(place(t))).join(", ")}` : ""}</p>
    <div class="teamhead">${lg(row[2], "lg huge")}<div><p class="kick">${esc(place(row[2]))} · ${esc({ C: "Center", L: "Left wing", R: "Right wing", D: "Defense", G: "Goalie" }[p.pos] || p.pos)}</p><h1 style="color:${c}">${esc(p.name)}</h1>
      <p class="lines">${L.length} games this season${s.toi && !p.goalie ? ` · ${f1(s.toi.v)} minutes a night` : ""}</p></div></div>
    <div class="figs">${head.map(([k, lab, fm]) => `<div><b style="color:${c}">${esc(fm(s[k].v))}</b><span>${lab}, ${s[k].rank ? ord(s[k].rank) + " in the NHL" : "not ranked (too few games)"} ${arrow(s[k].trend)}</span></div>`).join("")}</div>
    ${toc([["pl-num", "The numbers"], ["pl-trend", "Trends"], ["pl-log", "Every game"]])}
    ${section("pl-num", "The numbers", `Season value, league rank, the last 10 games and the trend (▲ better lately). Ranked among ${p.goalie ? `goalies with ${PJ.gk_min}+ games` : `skaters with ${PJ.sk_min}+ games`}.`, `<div id="pnum"></div>`)}
    ${section("pl-trend", "Trends", p.goalie ? "Running goals saved above expected, and save percentage over his last 5 games." : "Running goals against running individual expected goals, then his Game Score and ice time averaged over each stretch of 10 games, against his season (dashed).", `<div class="three"><div><h3>${p.goalie ? "Goals saved above expected, running total" : "Goals and expected goals, running totals"}</h3><div class="svgbox" id="pt1"></div></div><div><h3>${p.goalie ? "Save % over the last 5" : "Game Score, average of the last 10"}</h3><div class="svgbox" id="pt2"></div></div>${p.goalie ? "" : `<div><h3>Minutes a night, average of the last 10</h3><div class="svgbox" id="pt3"></div></div>`}</div>`)}
    ${section("pl-log", "Every game", "Game pages exist for the last two weeks. Sort any column.", `<div id="plog"></div>`)}
    ${note("Data: NHL play-by-play and box scores. Expected goals: FP-xG. Game Score: published weights, plus-minus in place of on-ice goals.")}`);
  const statRows = cols.filter(([k]) => s[k] && k !== "gp").map(([k, lab, d]) => ({ k, lab: PJ.labels[k] || lab, m: s[k], fmt: fmtK(k, d) }));
  const perGame = p.goalie
    ? { svp: (x) => (x[ix_("sa")] ? 1 - x[ix_("ga")] / x[ix_("sa")] : null), gsax: (x) => x[ix_("gsax")], gaa: (x) => x[ix_("ga")] * 3600 / Math.max(1, x[ix_("toi")]), sa: (x) => x[ix_("sa")], gs: (x) => x[ix_("gs")] }
    : { g: (x) => x[ix_("g")], a: (x) => x[ix_("a1")] + x[ix_("a2")], p: (x) => x[ix_("g")] + x[ix_("a1")] + x[ix_("a2")], toi: (x) => x[ix_("toi")] / 60, sog: (x) => x[ix_("sog")], ixg: (x) => x[ix_("ixg")], gmx: (x) => x[ix_("g")] - x[ix_("ixg")], gs: (x) => x[ix_("gs")], pm: (x) => x[ix_("pm")], blk: (x) => x[ix_("blk")], hits: (x) => x[ix_("hits")], pim: (x) => x[ix_("pim")] };
  table($("#pnum"), [
    { k: "lab", label: "Stat", cls: "l", fmt: (r) => esc(r.lab), sort: (r) => r.lab },
    { k: "v", label: "Season", fmt: (r) => `<b>${esc(r.fmt(r.m.v))}</b>`, sort: (r) => r.m.v },
    { k: "rank", label: "Rank", fmt: (r) => (r.m.rank ? ord(r.m.rank) : "-"), sort: (r) => -(r.m.rank || 999) },
    { k: "l10", label: "Last 10", fmt: (r) => `${esc(r.fmt(r.m.l10))} ${arrow(r.m.trend)}`, sort: (r) => r.m.l10 },
    { k: "sp", label: "Each of the last 10", nosort: true, fmt: (r) => (perGame[r.k] ? spark(L.slice(-10).map(perGame[r.k]), c) : "") },
  ], statRows, { caption: "Season numbers" });
  const n = L.map((_, i) => i + 1);
  if (p.goalie) {
    let cg = 0;
    lines($("#pt1"), { series: [{ name: "GSAx", color: c, pts: L.map((x, i) => [i + 1, (cg += x[ix_("gsax")] || 0)]) }], ref: 0, yfmt: (v) => sgn(v, 0), label: "Running GSAx", xticks: [[1, "Game 1"], [L.length, `Game ${L.length}`]] });
    const sv = L.map((x) => [x[ix_("sa")], x[ix_("ga")]]);
    lines($("#pt2"), { series: [{ name: "SV%", color: c, pts: sv.map((_, i) => { const w = sv.slice(Math.max(0, i - 4), i + 1); const a = w.reduce((q, x) => q + x[0], 0), g = w.reduce((q, x) => q + x[1], 0); return [i + 1, i >= 2 && a ? 1 - g / a : null]; }) }], yfmt: f3, label: "Save % over the last 5", xticks: [[1, "Game 1"], [L.length, `Game ${L.length}`]] });
  } else {
    let cg = 0, cx = 0;
    lines($("#pt1"), { series: [{ name: "Goals", color: c, pts: L.map((x, i) => [i + 1, (cg += x[ix_("g")])]), step: true }, { name: "ixG", color: MUT, dash: "5 3", pts: L.map((x, i) => [i + 1, (cx += x[ix_("ixg")])]) }], yfmt: (v) => Math.round(v), label: "Running goals and ixG", xticks: [[1, "Game 1"], [L.length, `Game ${L.length}`]] });
    const gs = rollN(col("gs"), 10), toi = rollN(col("toi").map((v) => v / 60), 10);
    lines($("#pt2"), { series: [{ name: "Score", color: c, pts: gs.map((v, i) => [i + 1, v]) }], ref: s.gs.v, refLabel: "season", yfmt: f2, label: "Game Score, average of the last 10 games", xticks: [[1, "Game 1"], [L.length, `Game ${L.length}`]] });
    lines($("#pt3"), { series: [{ name: "Minutes", color: c, pts: toi.map((v, i) => [i + 1, v]) }], ref: s.toi.v, refLabel: "season", yfmt: f1, label: "Ice time, average of the last 10 games", xticks: [[1, "Game 1"], [L.length, `Game ${L.length}`]] });
  }
  const gl = [...L].reverse();
  const g0 = [{ k: "date", label: "Date", cls: "l", fmt: (x) => (recap.has(x[0]) ? `<a href="/nhl/games/?id=${x[0]}">${esc(fmtDate(x[1]))}</a>` : esc(fmtDate(x[1]))), sort: (x) => x[1] },
    { k: "opp", label: "Opponent", cls: "l", fmt: (x) => `${x[3] ? "vs" : "at"} ${esc(place(x[2]))}`, sort: (x) => x[2] }];
  const mk = (k, lab, fmt) => ({ k, label: lab, fmt: (x) => fmt(x[ix_(k)], x), sort: (x) => x[ix_(k)] });
  table($("#plog"), p.goalie
    ? [...g0, mk("toi", "TOI", (v) => `${Math.floor(v / 60)}:${String(v % 60).padStart(2, "0")}`), mk("sa", "Shots", (v) => v), mk("sv", "Saves", (v) => v), mk("ga", "GA", (v) => v), mk("gsax", "GSAx", (v) => `<b>${sgn(v, 2)}</b>`), mk("dec", "Dec.", (v) => esc(v)), mk("gs", "GS", f2)]
    : [...g0, mk("toi", "TOI", (v) => `${Math.floor(v / 60)}:${String(v % 60).padStart(2, "0")}`), mk("g", "G", (v) => v), mk("a1", "A", (v, x) => v + x[ix_("a2")]), mk("sog", "Shots", (v) => v), mk("ixg", "ixG", f2), mk("gs", "GS", (v) => `<b>${f2(v)}</b>`), mk("pm", "+/-", (v) => sgn(v, 0)), mk("blk", "Blk", (v) => v), mk("hits", "Hits", (v) => v), mk("fow", "FO", (v, x) => (v + x[ix_("fol")] ? `${v}-${x[ix_("fol")]}` : "-"))],
    gl, { caption: "Game log" });
}

/* ================= FINE PRINT METRICS ================= */
const MET_ANCHOR = { escapes: "escapes", holds: "lead-holds", answer: "answer-back", shdanger: "short-handed-danger", icing: "after-the-icing", push: "third-period-push" };
const metFmt = (M) => (v) => (v == null ? "-" : M.unit.startsWith("wins") ? sgn(v, 1) : (+v).toFixed(M.nd));
const metExtra = (M, x) => {
  const e = x.extra || {};
  return { escapes: `${e.won ?? 0} of ${e.n ?? 0} won, ${f1(e.exp)} expected`, holds: `${e.won ?? 0} of ${e.n ?? 0} held, ${f1(e.exp)} expected`, answer: `${e.n ?? 0} goals against, ${e.goals ?? 0} answered within 2:00`,
    shdanger: `${Math.round(e.minutes ?? 0)} min short-handed, ${e.ga ?? 0} goals against`, icing: `${e.n ?? 0} icings, ${e.ga ?? 0} goals against`, push: `${f1(e.xf)} xG for, ${f1(e.xa)} against` }[M.k];
};
const LONG = {
  escapes: "Every game, we find the first moment a team's live win chance falls to 25% or lower. If the chance is honest, a team should win from there about as often as that chance says. Escapes counts the wins a team actually took from those spots minus the wins the chances added up to. Above zero: more comebacks than the spots were worth.",
  holds: "Every game a team leads after two periods, the live model gives it a chance to win from the score alone. Lead Holds is the wins it actually took from those leads minus the sum of those chances. Above zero: it closes out more often than a typical team with the same leads.",
  answer: "For the two minutes after each goal a team concedes (ending early at the next goal or the end of the period, empty nets left out), its share of the expected goals. Fifty means the game stayed even; higher means it pushed back.",
  shdanger: "Expected goals allowed per 60 minutes while the team is short-handed with both goalies in. Time is estimated from the gaps between recorded events. Lower is better.",
  icing: "After an icing the team that iced it cannot change lines, and the faceoff is in its own end. This counts the expected goals it allows in the next 40 seconds (or until the next whistle), per 100 icings. Lower is better.",
  push: "The team's share of 5-on-5 expected goals in third periods while the score is within one goal: who drives play when a game is still there to win.",
};

async function metrics() {
  await ix(); await schedule();
  const M = await get(S, "metrics.json");
  const recap = new Set(Object.values(IX.games).flat().filter((g) => g.recap).map((g) => g.id));
  const gLink = (x) => `${recap.has(x.gid) ? `<a href="/nhl/games/?id=${x.gid}">${esc(fmtDate(x.date))}</a>` : esc(fmtDate(x.date))}`;
  mount(`<p class="kick">NHL · Fine Print metrics</p><h1>Fine Print metrics</h1>
    <p class="dek">Six team numbers built from our own win-probability and expected-goal models: comebacks against the odds, leads closed out, the push after conceding, danger allowed while short-handed and after an icing, and who drives a close third period. Each one lists all 32 teams with the league rank and the last 10 games.</p>
    ${toc(M.metrics.map((m) => [`m-${m.k}`, m.name]))}
    ${M.metrics.map((m) => section(`m-${m.k}`, esc(m.name), `${esc(m.short)} <a href="/nhl/models/fine-print-metrics/#${MET_ANCHOR[m.k]}">The math</a>.${m.split_half != null ? ` How much carries over so far: ${f2(m.split_half)} (odd games against even games across teams; 0 is noise, 1 fully repeatable).` : ""}`, `<p class="math">${esc(LONG[m.k])}</p><div id="mt-${m.k}"></div>${m.k === "escapes" ? `<h3>Longest odds overcome</h3><div id="nt-esc"></div>` : m.k === "holds" ? `<h3>Leads after two periods that got away</h3><div id="nt-blown"></div>` : ""}`)).join("")}
    ${note(`League check: teams won ${pc(M.league.escape_rate)} of games after falling to 25% or lower, against ${pc(M.league.escape_expected)} expected; leading after two, they won ${pc(M.league.hold_rate)} against ${pc(M.league.hold_expected)} expected. Through ${M.league.games} games. Models: <a href="/nhl/models/live-win-probability/">live win probability</a>, <a href="/nhl/models/expected-goals/">FP-xG</a>.`)}`);
  M.metrics.forEach((m) => {
    const fm = metFmt(m);
    table($(`#mt-${m.k}`), [
      { k: "rank", label: "Rank", fmt: (r) => r.x.rank, sort: (r) => -r.x.rank },
      { k: "t", label: "Team", cls: "l", fmt: (r) => tlink(r.t), sort: (r) => place(r.t) },
      { k: "v", label: m.unit, fmt: (r) => `<b>${esc(fm(r.x.v))}</b>`, sort: (r) => (m.hi ? r.x.v : -r.x.v) },
      { k: "l10", label: "Last 10", fmt: (r) => `${esc(fm(r.x.l10))} ${arrow(r.x.trend)}`, sort: (r) => (m.hi ? r.x.l10 : -r.x.l10) },
      { k: "sp", label: "Rolling 10 games", nosort: true, fmt: (r) => spark(r.x.roll, inkOf(r.t)) },
      { k: "e", label: "Behind it", cls: "l", nosort: true, fmt: (r) => `<span class="sub">${esc(metExtra(m, r.x))}</span>` },
    ], Object.entries(M.teams).filter(([, x]) => x[m.k]).map(([t, x]) => ({ t, x: x[m.k] })), { sort: "rank", caption: m.name });
  });
  const nt = (arr, lab) => (arr.length ? `<div class="scroll"><table><thead><tr><th class="l">Date</th><th class="l">Team</th><th class="l">Game</th><th>${lab}</th></tr></thead><tbody>${arr.map((x) => `<tr><td class="l">${gLink(x)}</td><td class="l">${tlink(x.team)}</td><td class="l">${x.home ? "vs" : "at"} ${esc(place(x.opp))}, ${x.gf}-${x.ga}${x.dec !== "REG" ? " " + esc(x.dec) : ""}</td><td><b>${pc(x.w)}</b></td></tr>`).join("")}</tbody></table></div>` : empty("None yet."));
  $("#nt-esc").innerHTML = nt(M.notable.escapes.slice(0, 10), "Win chance at the low point");
  $("#nt-blown").innerHTML = nt(M.notable.blown.slice(0, 10), "Win chance after two");
}

/* ================= CAP AND CONTRACTS ================= */
async function cap() {
  await ix();
  const C = await tryGet(S, "cap.json");
  const t = qs("t") || localStorage.getItem("fp-nhl-team") || "";
  const sample = !C || C.sample;
  const D = C || capSample();
  const teams = Object.keys(D.teams);
  const cur = teams.includes(t) ? t : teams[0];
  mount(`<p class="kick">NHL · Cap and contracts</p><h1>Cap and contracts</h1>
    ${sample ? `<p class="callout"><b>Sample data.</b> No real contract numbers are on this page yet. The layout, the cap sheet and the roster planner run on a small made-up roster so they can be reviewed; real contracts arrive once a data source is approved. Every name and number below is invented.</p>` : ""}
    <p class="dek">Every contract on a team's books: cap hit, years left and when each one ends, the space under the ceiling each season, and a planner to try re-signings, buyouts and new deals.</p>
    <div class="ctl"><label class="pick">Team <select id="capT">${teams.map((x) => `<option value="${x}" ${x === cur ? "selected" : ""}>${esc(D.teams[x].name || place(x))}</option>`).join("")}</select></label></div>
    ${toc([["c-sheet", "Cap sheet"], ["c-years", "Year by year"], ["c-plan", "Roster planner"], ["c-src", "Sources"]])}
    ${section("c-sheet", "Cap sheet", `Ceiling ${money(D.ceiling[0])} in ${D.seasons[0]}. Sorted by cap hit.`, `<div id="capSheet"></div>`)}
    ${section("c-years", "Year by year", "Committed cap and space under the ceiling for each season on the books. A contract ending is marked in its last season.", `<div id="capYears"></div><div class="svgbox" id="capLine"></div>`)}
    ${section("c-plan", "Roster planner", "Change a contract and see the space in every season. Try an extension, a buyout (two-thirds of what is left, one-third for a player under 26, spread over twice the years left) or a new signing.", `<div class="two"><div id="capPlan"></div><div id="capPlanOut"></div></div>`)}
    ${section("c-src", "Where the numbers will come from", "", `<p class="math">Contract data is not in the house data yet. The free sources we checked, their terms and the options are in the repo (docs/data/SOURCES.md). Nothing is pulled until Eric picks one.</p>`)}`);
  const draw = (tm) => {
    const T = D.teams[tm], yrs = D.seasons;
    const rows = T.contracts.map((x) => ({ ...x, left: x.hits.filter((h) => h != null).length }));
    table($("#capSheet"), [
      { k: "name", label: "Player", cls: "l", fmt: (r) => `<b>${esc(r.name)}</b> <span class="sub">${esc(r.pos)}, ${r.age}</span>`, sort: (r) => r.name },
      { k: "hit", label: "Cap hit", fmt: (r) => `<b>${money(r.hits[0])}</b>`, sort: (r) => r.hits[0] || 0 },
      { k: "pct", label: "Share of cap", fmt: (r) => (r.hits[0] ? (100 * r.hits[0] / D.ceiling[0]).toFixed(1) + "%" : "-"), sort: (r) => r.hits[0] || 0 },
      { k: "left", label: "Years left", fmt: (r) => r.left, sort: (r) => r.left },
      { k: "ends", label: "Ends", fmt: (r) => `${esc(yrs[r.left - 1] || "-")} <span class="sub">${esc(r.expiry)}</span>`, sort: (r) => r.left },
      { k: "cl", label: "Clause", fmt: (r) => esc(r.clause || ""), sort: (r) => r.clause || "" },
    ], rows, { sort: "hit", caption: "Cap sheet" });
    const yearsTable = (contracts) => yrs.map((y, i) => { const used = contracts.reduce((s, x) => s + (x.hits[i] || 0), 0); return { y, used, space: D.ceiling[i] - used, n: contracts.filter((x) => x.hits[i] != null).length, ending: contracts.filter((x) => x.hits[i] != null && x.hits[i + 1] == null).map((x) => x.name) }; });
    const yt = yearsTable(T.contracts);
    $("#capYears").innerHTML = `<div class="scroll"><table><thead><tr><th class="l">Season</th><th>Ceiling</th><th>Committed</th><th>Space</th><th>Players signed</th><th class="l">Contracts ending</th></tr></thead><tbody>${yt.map((r, i) => `<tr><td class="l">${esc(r.y)}</td><td>${money(D.ceiling[i])}</td><td>${money(r.used)}</td><td><b>${money(r.space)}</b></td><td>${r.n}</td><td class="l wrap">${esc(r.ending.join(", ") || "-")}</td></tr>`).join("")}</tbody></table></div>`;
    const c = inkOf(tm);
    lines($("#capLine"), { series: [{ name: "Signed", color: c, pts: yt.map((r, i) => [i, r.used / 1e6]) }, { name: "Ceiling", color: MUT, dash: "5 3", pts: yt.map((_, i) => [i, D.ceiling[i] / 1e6]) }], ymin: 0, yfmt: (v) => "$" + Math.round(v) + "M", xticks: yrs.map((y, i) => [i, y.slice(2)]), label: "Committed cap against the ceiling", h: 240 });
    // planner
    const plan = T.contracts.map((x) => ({ ...x, hits: [...x.hits] }));
    const drawPlan = () => {
      $("#capPlan").innerHTML = `<div class="scroll tall"><table><thead><tr><th class="l">Player</th><th>Now</th><th class="l">Change</th></tr></thead><tbody>${plan.map((x, i) => `<tr><td class="l"><b>${esc(x.name)}</b> <span class="sub">${esc(x.pos)}, ${x.age}</span></td><td>${money(x.hits[0])}</td><td class="l"><select data-i="${i}" aria-label="Change ${esc(x.name)}"><option value="">Keep</option><option value="buy">Buy out</option><option value="ext">Extend 3 years at +20%</option><option value="cut">Trade away (no cap kept)</option></select></td></tr>`).join("")}
        <tr><td class="l" colspan="3"><button type="button" class="chip" id="capAdd">Add a signing: 2 years at ${money(D.ceiling[0] * 0.03)}</button></td></tr></tbody></table></div>`;
      $$("#capPlan select").forEach((s) => s.addEventListener("change", () => {
        const i = +s.dataset.i, base = T.contracts[i], x = plan[i];
        const left = base.hits.filter((h) => h != null).length;
        if (s.value === "") x.hits = [...base.hits];
        else if (s.value === "cut") x.hits = base.hits.map(() => null);
        else if (s.value === "ext") { x.hits = [...base.hits]; for (let k = left; k < Math.min(yrs.length, left + 3); k++) x.hits[k] = Math.round(base.hits[left - 1] * 1.2); }
        else if (s.value === "buy") { const rem = base.hits.reduce((q, h) => q + (h || 0), 0); const share = base.age >= 26 ? 2 / 3 : 1 / 3; const per = rem * share / (2 * left); x.hits = yrs.map((_, k) => (k < 2 * left ? Math.round(per) : null)); }
        out();
      }));
      $("#capAdd").addEventListener("click", () => { plan.push({ name: `New signing ${plan.length - T.contracts.length + 1}`, pos: "F", age: 27, hits: yrs.map((_, k) => (k < 2 ? Math.round(D.ceiling[0] * 0.03) : null)), expiry: "UFA" }); drawPlan(); out(); });
    };
    const out = () => {
      const a = yearsTable(T.contracts), b = yearsTable(plan);
      $("#capPlanOut").innerHTML = `<div class="scroll"><table><thead><tr><th class="l">Season</th><th>Space now</th><th>Space with your changes</th><th>Change</th></tr></thead><tbody>${a.map((r, i) => `<tr><td class="l">${esc(r.y)}</td><td>${money(r.space)}</td><td><b>${money(b[i].space)}</b></td><td>${sgnMoney(b[i].space - r.space)}</td></tr>`).join("")}</tbody></table></div>${note("A buyout here uses the standard rule only (no signing bonuses, no performance bonuses). Real contracts can differ; the planner is a sketch.")}`;
    };
    drawPlan(); out();
  };
  draw(cur);
  $("#capT").addEventListener("change", (e) => { localStorage.setItem("fp-nhl-team", e.target.value); draw(e.target.value); });
}
const money = (v) => (v == null ? "-" : (v < 0 ? "−" : "") + "$" + (Math.abs(v) / 1e6).toFixed(2) + "M");
const sgnMoney = (v) => (Math.abs(v) < 1 ? "0" : (v > 0 ? "+" : "−") + "$" + (Math.abs(v) / 1e6).toFixed(2) + "M");
/** The placeholder roster: invented names and numbers, labeled as a sample on the page. */
function capSample() {
  const seasons = ["2026-27", "2027-28", "2028-29", "2029-30", "2030-31", "2031-32"];
  const ceiling = [104e6, 113.5e6, 113.5e6, 113.5e6, 113.5e6, 113.5e6];
  const mk = (name, pos, age, hit, years, expiry, clause = "") => ({ name, pos, age, hits: seasons.map((_, i) => (i < years ? hit : null)), expiry, clause });
  return { sample: true, seasons, ceiling, teams: { SAMPLE: { name: "Sample team (invented)", contracts: [
    mk("Player A", "C", 29, 11.5e6, 5, "UFA", "No-move"), mk("Player B", "D", 27, 8.25e6, 4, "UFA", "No-trade"), mk("Player C", "W", 24, 7.0e6, 6, "UFA"),
    mk("Player D", "G", 31, 5.5e6, 2, "UFA"), mk("Player E", "W", 26, 5.0e6, 3, "UFA"), mk("Player F", "D", 30, 4.6e6, 2, "UFA"), mk("Player G", "C", 23, 3.9e6, 3, "RFA"),
    mk("Player H", "D", 25, 3.2e6, 1, "RFA"), mk("Player I", "W", 28, 2.75e6, 2, "UFA"), mk("Player J", "W", 21, 0.95e6, 2, "RFA"), mk("Player K", "D", 22, 0.925e6, 1, "RFA"),
    mk("Player L", "C", 33, 1.5e6, 1, "UFA"), mk("Player M", "G", 26, 1.1e6, 2, "UFA"), mk("Player N", "W", 20, 0.95e6, 3, "RFA"),
  ] } } };
}

/* ================= TEAM PAGE SECTIONS ================= */
/** Extra sections for /nhl/teams/?t=: playoff odds, Fine Print metrics, roster, leaders, head to head, schedule with win chances. */
export async function teamExtras(t, T, c, IXr) {
  IX = IXr || IX; await schedule();
  const [P, M, R] = await Promise.all([tryGet(S, "playoffs.json"), tryGet(S, "metrics.json"), tryGet(S, `rosters/${t}.json`)]);
  const o = P && P.odds[t];
  const H = (P && P.history) || [];
  const sections = [], tocs = [], top = [], topToc = [];
  if (o) {
    topToc.push(["t-odds", "Playoff odds"]);
    const y1 = H.length > 1 ? H[H.length - 2].odds[t] : null, y7 = H.length > 7 ? H[H.length - 8].odds[t] : null;
    top.push(section("t-odds", "Playoff odds", `From ${P.n.toLocaleString()} simulated seasons as of ${esc(longDate(P.asof))}. <a href="/nhl/playoffs/?t=${t}">All 32 teams, the rooting guide and the what-if tool</a>.`,
      `<div class="figs"><div><b style="color:${c}">${odd(o.playoffs)}</b><span>Make the playoffs ${y1 ? chg(dpts(o.playoffs, y1[0])) + " since yesterday" : ""}${y7 ? `, ${chg(dpts(o.playoffs, y7[0]))} in a week` : ""}</span></div>
        <div><b style="color:${c}">${Math.round(o.pts)}</b><span>Projected points, middle 80% ${Math.round(o.p10)} to ${Math.round(o.p90)}</span></div>
        <div><b style="color:${c}">${odd(o.division)}</b><span>Win the division</span></div><div><b style="color:${c}">${odd(o.cup)}</b><span>Win the Stanley Cup</span></div></div>${o.cup > CUP_TESTED ? note(cupCaveat(esc(t))) : ""}
        <div class="two"><div><h3>The last 30 mornings</h3><div class="svgbox" id="tOddsTr"></div></div><div><h3>Round by round</h3><div class="scroll"><table><tbody>${[["Make the playoffs", o.playoffs], ["Reach the 2nd round", o.r2], ["Reach the conference final", o.r3], ["Reach the Cup final", o.final], ["Win the Cup", o.cup], ["Best record in the league", o.presidents]].map(([l, v]) => `<tr><td class="l">${l}</td><td><b>${odd(v)}</b></td></tr>`).join("")}</tbody></table></div>
        <h3>Final place in the conference</h3><div class="scroll"><table class="heat"><thead><tr>${o.confp.map((_, i) => `<th>${i + 1}</th>`).join("")}</tr></thead><tbody><tr>${o.confp.map((x) => heatCell(x, c)).join("")}</tr></tbody></table></div></div></div>`));
  }
  if (M && M.teams[t]) {
    topToc.push(["t-fp", "Fine Print metrics"]);
    top.push(section("t-fp", "Fine Print metrics", `Our own team numbers, with league rank and the last 10 games. <a href="/nhl/metrics/">Every team</a> · <a href="/nhl/models/fine-print-metrics/">the math</a>.`, `<div id="tFp"></div>`));
  }
  if (R && R.players.length) {
    tocs.push(["t-lead", "Leaders"], ["t-roster", "Roster"]);
    sections.push(section("t-lead", "Team leaders", "Season to date, with each player's league rank.", `<div class="figs" id="tLead"></div>`));
    sections.push(section("t-roster", "Roster and player stats", "Everyone who has played for the team this season, with league rank and the last-10 trend in every column. Sort any column; names open each player's page.", `<div class="ctl">${seg("rpos", [["all", "All skaters"], ["F", "Forwards"], ["D", "Defense"]], "all", "Position")}</div><div id="tRoster"></div><h3>Goalies</h3><div id="tGoal"></div>`));
  }
  tocs.push(["t-h2h", "Head to head"]);
  sections.push(section("t-h2h", "Head to head", "Pick any opponent: the season series, the model's chance if they met tonight, and the two teams side by side.", `<div class="ctl"><label class="pick">Opponent <select id="h2hO"></select></label></div><div id="h2h"></div>`));
  tocs.push(["t-sched", "Schedule"]);
  sections.push(section("t-sched", "Schedule and win chances", "Every game left with the pregame model's chance, as of this morning (lineups and goalies projected), then the last 10 results.", `<div class="two"><div><h3>Still to play</h3><div id="tSched"></div></div><div><h3>Last 10 results</h3><div id="tRecent"></div></div></div>`));
  const draw = async () => {
    if (o) lines($("#tOddsTr"), { series: [{ name: "Playoffs", color: c, pts: H.map((h, i) => [i, h.odds[t] ? 100 * h.odds[t][0] : null]) }, { name: "Division", color: MUT, dash: "5 3", pts: H.map((h, i) => [i, h.odds[t] ? 100 * h.odds[t][1] : null]) }], ymin: 0, ymax: 100, yticks: [0, 25, 50, 75, 100], yfmt: (v) => Math.round(v) + "%", h: 220, label: "Playoff and division chance by morning", xticks: H.map((h, i) => [i, fmtDate(h.asof)]).filter((_, i) => i % 7 === 0 || i === H.length - 1) });
    if (M && M.teams[t]) {
      table($("#tFp"), [
        { k: "n", label: "Metric", cls: "l wrap", fmt: (r) => `<a href="/nhl/metrics/#m-${r.m.k}"><b>${esc(r.m.name)}</b></a><br><span class="sub">${esc(r.m.short)}</span>`, sort: (r) => r.m.name },
        { k: "v", label: "Season", fmt: (r) => statCell(r.x, metFmt(r.m)), sort: (r) => r.x.rank },
        { k: "sp", label: "Rolling 10", nosort: true, fmt: (r) => spark(r.x.roll, c) },
        { k: "e", label: "Behind it", cls: "l wrap", nosort: true, fmt: (r) => `<span class="sub">${esc(metExtra(r.m, r.x))}</span>` },
      ], M.metrics.map((m) => ({ m, x: M.teams[t][m.k] })).filter((r) => r.x), { caption: "Fine Print metrics" });
    }
    if (R && R.players.length) {
      const sk = R.players.filter((p) => !p.goalie), gk = R.players.filter((p) => p.goalie);
      const best = (arr, k, hi = true) => [...arr].filter((p) => p.s[k] && p.s[k].v != null && p.s.gp.v >= 5).sort((a, b) => (hi ? b.s[k].v - a.s[k].v : a.s[k].v - b.s[k].v))[0];
      const L = [["p", "Points", (v) => v], ["g", "Goals", (v) => v], ["ixg", "Individual xG", f1], ["gs", "Game Score per game", f2], ["toi", "Ice time per game", (v) => f1(v) + " min"]].map(([k, lab, fm]) => [best(sk, k), k, lab, fm]);
      const bg = best(gk, "gsax");
      $("#tLead").innerHTML = [...L, ...(bg ? [[bg, "gsax", "Goals saved above expected", (v) => sgn(v, 1)]] : [])].filter((x) => x[0]).map(([p, k, lab, fm]) => `<div><b style="color:${c}">${esc(fm(p.s[k].v))}</b><span>${lab}: ${plink(p.id, p.name)}${p.s[k].rank ? `, ${ord(p.s[k].rank)} in the NHL` : ""} ${arrow(p.s[k].trend)}</span></div>`).join("");
      const drawR = (pos) => {
        const rows = sk.filter((p) => pos === "all" || (pos === "D" ? p.pos === "D" : p.pos !== "D"));
        table($("#tRoster"), [
          { k: "name", label: "Player", cls: "l", fmt: (p) => `${plink(p.id, p.name)} <span class="sub">${esc(p.pos)}</span>`, sort: (p) => p.name },
          { k: "gp", label: "GP", fmt: (p) => p.s.gp.v, sort: (p) => p.s.gp.v },
          ...[["g", "G", 0], ["a", "A", 0], ["p", "P", 0], ["toi", "TOI", 1], ["ixg", "ixG", 1], ["gs", "GS/GP", 2], ["pm", "+/-", 0]].map(([k, l, d]) => ({ k, label: l, fmt: (p) => statCell(p.s[k], fmtK(k, d)), sort: (p) => p.s[k] && p.s[k].v })),
        ], rows, { sort: "p", caption: "Skaters" });
      };
      drawR("all"); bindSeg("rpos", drawR);
      table($("#tGoal"), [
        { k: "name", label: "Goalie", cls: "l", fmt: (p) => plink(p.id, p.name), sort: (p) => p.name },
        ...GK_COLS.map(([k, l, d]) => ({ k, label: l, fmt: (p) => (k === "gp" ? p.s.gp.v : statCell(p.s[k], fmtK(k, d))), sort: (p) => p.s[k] && (k === "gaa" ? -p.s[k].v : p.s[k].v) })),
      ], gk, { sort: "gp", caption: "Goalies" });
    }
    // schedule
    const recap = new Set(Object.values(IX.games).flat().filter((g) => g.recap).map((g) => g.id));
    const left = SC ? SC.games.filter((g) => g[2] === t || g[3] === t) : T.schedule.map((g) => [g.gid, g.date, g.home ? t : g.opp, g.home ? g.opp : t, null]);
    $("#tSched").innerHTML = left.length ? `<div class="scroll tall"><table><thead><tr><th class="l">Date</th><th class="l">Opponent</th><th>Win chance</th></tr></thead><tbody>${left.map(([gid, d, h, a, p]) => { const me = h === t ? p : 1 - p, opp = h === t ? a : h; return `<tr><td class="l">${esc(fmtDate(d, { weekday: "short", month: "short", day: "numeric" }))}</td><td class="l">${h === t ? "vs" : "at"} ${lg(opp)} <a href="/nhl/teams/?t=${opp}">${esc(place(opp))}</a></td><td><b style="color:${me >= 0.5 ? c : INK}">${p == null ? "-" : pc(me)}</b></td></tr>`; }).join("")}</tbody></table></div>${SC ? note(`Expected wins in the ${left.length} games left: ${f1(left.reduce((s, g) => s + (g[2] === t ? g[4] : 1 - g[4]), 0))}.`) : ""}` : empty("No games left.");
    $("#tRecent").innerHTML = `<div class="scroll"><table><tbody>${T.games.slice(-10).reverse().map((g) => `<tr><td class="l">${recap.has(g.gid) ? `<a href="/nhl/games/?id=${g.gid}">${esc(fmtDate(g.date))}</a>` : esc(fmtDate(g.date))}</td><td class="l">${g.home ? "vs" : "at"} ${esc(place(g.opp))}</td><td><b>${g.res}</b> ${g.gf}-${g.ga}${g.dec !== "REG" ? " " + g.dec : ""}</td><td><span class="sub">Pregame</span> ${pc(g.pre)}</td></tr>`).join("")}</tbody></table></div>`;
    // head to head
    const others = Object.keys(IX.teams).filter((x) => x !== t).sort((a, b) => place(a).localeCompare(place(b)));
    const nextOpp = left.length ? (left[0][2] === t ? left[0][3] : left[0][2]) : others[0];
    $("#h2hO").innerHTML = others.map((x) => `<option value="${x}" ${x === (qs("vs") || nextOpp) ? "selected" : ""}>${esc(place(x))}</option>`).join("");
    const drawH = async (u) => {
      const U = await get(S, `teams/${u}.json`);
      const [cu, ct] = pair(u, t);
      const met = T.games.filter((g) => g.opp === u);
      const fut = left.filter((g) => g[2] === u || g[3] === u);
      const pHome = (h, a) => (SC ? sig(SC.home + (SC.strength[h] || 0) - (SC.strength[a] || 0)) : null);
      const rec = (arr) => `${arr.filter((g) => g.res === "W").length}-${arr.filter((g) => g.res === "L").length}-${arr.filter((g) => g.res === "OTL").length}`;
      const KEYS = [["xg5", "5-on-5 xG share %", f1], ["gf", "Goals for per game", f2], ["ga", "Goals against per game", f2], ["pp", "Power play %", f1], ["pk", "Penalty kill %", f1], ["gsax", "Goals saved above expected", (v) => sgn(v, 1)], ["dtw", "Average deserve-to-win %", f1], ["sf", "Shots per game", f1], ["sa", "Shots allowed per game", f1]];
      const pg = { xg5: (g) => (g.xf5 != null && g.xf5 + g.xa5 > 0 ? 100 * g.xf5 / (g.xf5 + g.xa5) : null), gf: (g) => g.gf, ga: (g) => g.ga, pp: (g) => (g.ppo ? 100 * g.ppg / g.ppo : null), pk: (g) => (g.pko ? 100 - 100 * g.ppga / g.pko : null), gsax: (g) => (g.goalies ? g.goalies.reduce((s, q) => s + q[1], 0) : null), dtw: (g) => (g.dtw != null ? 100 * g.dtw : null), sf: (g) => g.sf, sa: (g) => g.sa };
      const ou = P && P.odds[u];
      $("#h2h").innerHTML = `<div class="picks"><div><span class="lab">If they met tonight at ${esc(place(t))}</span><b style="color:${pHome(t, u) >= 0.5 ? ct : cu}">${esc(place(pHome(t, u) >= 0.5 ? t : u))} ${pc(Math.max(pHome(t, u), 1 - pHome(t, u)))}</b><span>Team strengths and home ice from the pregame model</span></div>
          <div><span class="lab">If they met tonight at ${esc(place(u))}</span><b style="color:${pHome(u, t) >= 0.5 ? cu : ct}">${esc(place(pHome(u, t) >= 0.5 ? u : t))} ${pc(Math.max(pHome(u, t), 1 - pHome(u, t)))}</b><span>Lineups and rest not included</span></div>
          <div><span class="lab">Season series</span><b>${esc(place(t))} ${rec(met)}</b><span>${plural(met.length, "game")} played, ${plural(fut.length, "game")} left</span></div>
          ${ou ? `<div><span class="lab">Playoff chance</span><b style="color:${ct}">${esc(place(t))} ${odd(o.playoffs)}</b><b style="color:${cu}">${esc(place(u))} ${odd(ou.playoffs)}</b></div>` : ""}</div>
        <h3>Side by side</h3><div class="scroll"><table><thead><tr><th class="l">Stat</th><th style="color:${ct}">${esc(T.place)}</th><th>Last 10</th><th style="color:${cu}">${esc(U.place)}</th><th>Last 10</th></tr></thead><tbody>${KEYS.map(([k, lab, fm]) => { const a = T.metrics[k], b = U.metrics[k]; if (!a || !b) return ""; const better = a.rank < b.rank; return `<tr><td class="l">${esc(lab)}</td><td>${statCell(a, fm)}</td><td>${spark(T.games.slice(-10).map(pg[k]), ct, { w: 70 })}</td><td>${statCell(b, fm)}</td><td>${spark(U.games.slice(-10).map(pg[k]), cu, { w: 70 })}</td></tr>`; }).join("")}
          ${M && M.teams[t] && M.teams[u] ? M.metrics.map((m) => `<tr><td class="l">${esc(m.name)}</td><td>${statCell(M.teams[t][m.k], metFmt(m))}</td><td>${spark(M.teams[t][m.k].roll.slice(-10), ct, { w: 70 })}</td><td>${statCell(M.teams[u][m.k], metFmt(m))}</td><td>${spark(M.teams[u][m.k].roll.slice(-10), cu, { w: 70 })}</td></tr>`).join("") : ""}</tbody></table></div>
          <div class="two"><div><h3>This season's meetings</h3>${met.length ? `<div class="scroll"><table><thead><tr><th class="l">Date</th><th class="l">Where</th><th>Result</th><th>xG</th><th>Deserved</th></tr></thead><tbody>${met.map((g) => `<tr><td class="l">${recap.has(g.gid) ? `<a href="/nhl/games/?id=${g.gid}">${esc(fmtDate(g.date))}</a>` : esc(fmtDate(g.date))}</td><td class="l">${g.home ? "home" : "away"}</td><td><b>${g.res}</b> ${g.gf}-${g.ga}${g.dec !== "REG" ? " " + g.dec : ""}</td><td>${f2(g.xf)}-${f2(g.xa)}</td><td>${pc(g.dtw)}</td></tr>`).join("")}</tbody></table></div>` : `<p class="sub">Not yet.</p>`}</div><div><h3>Still to come</h3>${fut.length ? `<div class="scroll"><table><tbody>${fut.map(([gid, d, h, a, p]) => `<tr><td class="l">${esc(fmtDate(d, { weekday: "short", month: "short", day: "numeric" }))}</td><td class="l">${h === t ? "home" : "away"}</td><td><span class="sub">Win chance</span> <b>${pc(h === t ? p : 1 - p)}</b></td></tr>`).join("")}</tbody></table></div>` : `<p class="sub">No more meetings this season.</p>`}</div></div>`;
    };
    drawH($("#h2hO").value);
    $("#h2hO").addEventListener("change", (e) => drawH(e.target.value));
  };
  return { topToc, top: top.join(""), tocs, html: sections.join(""), draw, hasRoster: !!(R && R.players.length) };
}

export const views = { playoffs, players, metrics, cap };
