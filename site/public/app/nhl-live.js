/* An NHL game in progress (/nhl/games/?id=...): the approved in-progress card (asset G-109, nhl/lookin/story.py) as a page that reads
   itself again every 30 seconds, then the finished game page's deeper layers. Numbers: nhl-live-game.js. Reading: live-feed.js.
   Called from nhl.js when a game has no finished page yet, or with &live=1. */
import { $, $$, esc, f1, f2, plural, longDate, etTime, qs, get, tryGet, logo, INK, MUT, HAIR, el, txt, responsive, svgIn, untip, seg, section, note, table, toc, mount, bindSeg } from "./core.js";
import { load } from "./nhl-live-model.js";
import { build, byPeriod, curve, lines, past, pastCurve, shiftsFrom, status, totals } from "./nhl-live-game.js";
import { HQ, STR, cap, perName, runningXg, shotLanes, shotMap, shotTable, shotTip } from "./nhl-shots.js";
import { follow, read } from "./live-feed.js";

const S = "nhl", MINUS = "\u2212", SEC = 1000, MIN = 60 * SEC;
const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.round(s) % 60).padStart(2, "0")}`;
const signed = (v, d) => { const r = +v.toFixed(d); return r === 0 ? "even" : (r > 0 ? "+" : MINUS) + Math.abs(r).toFixed(d); };
const net = (v) => { const r = +v.toFixed(2); return (r > 0 ? "+" : r < 0 ? MINUS : "") + Math.abs(r).toFixed(2); };
const clockTime = (d) => d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", second: "2-digit", timeZone: "America/New_York" }) + " ET";
const at = (s) => `${perName(s.period)} ${mmss(s.sec ?? s.m * 60 - (s.period - 1) * 1200)}`;      // time played in the period

/** X: what nhl.js shares: { place, nick, href, preview(id) draws the preview page }. */
export async function liveGame(id, X) {
  const [file, INKS] = await Promise.all([get(S, "live/model.json"), get(S, "live/inks.json")]), model = load(file);
  const st = { t: qs("t"), vs: qs("vs") === "5" ? "5" : "1", per: "all", rt: "both", rp: "all", rs: "all", rv: "key", sit: "all", xg: "all", ft: "both", fr: "all", sk: "both", tables: { shots: {}, skaters: {} } };
  let G = null, L = null, mode = "", body = "", good = null, moved = null, fails = 0, iceAt = 0, extra = 0, past5 = {};

  const step = async () => {
    try {
      const r = await read(S, "game", { id });
      good = r.at;
      if (r.body !== body) { G = build(JSON.parse(r.body), model); body = r.body; moved = r.at; L = L && remakeLines(); await show(); }
      fails = 0;
    } catch (e) { console.warn("live read failed:", e.message); fails += 1; if (!G) return firstMiss(e); }
    standing();
    if (G && ["live", "break", "shootout", "final"].includes(G.st.state) && (Date.now() - iceAt > 55 * SEC || G.st.state === "final")) await ice();
    return wait();
  };

  /** Milliseconds to the next read, or 0 to stop. */
  const wait = () => {
    if (fails) return Math.min(30 * SEC * 2 ** (fails - 1), 4 * MIN);
    const s = G.st;
    if (s.state === "off") return 0;
    if (s.state === "pre") { const left = Date.parse(G.start) - Date.now(); return left > 15 * MIN ? Math.min(left - 10 * MIN, 30 * MIN) : MIN; }
    if (s.state === "break") return MIN;
    if (s.state === "final") return s.settled || (extra += 1) > 10 ? 0 : MIN;      // the league marks a game over, then final a few minutes later
    return 30 * SEC;
  };

  const firstMiss = (e) => {
    if (e.status === 400 || e.status === 404) { mount(`<p class="crumb"><a href="/nhl/">Today</a></p><h1>No such game</h1><p class="dek">The league has no game with this number. Every game is linked from its <a href="/nhl/">day page</a>.</p>`); return 0; }
    mount(`<p class="crumb"><a href="/nhl/">Today</a></p><h1>Live numbers aren't loading</h1><p class="dek">The league's feed didn't answer, or your sign-in to this site ran out. The page is trying again by itself. Reloading it will ask you to sign in if that's the cause.</p>`);
    mode = "";
    return Math.min(30 * SEC * 2 ** (fails - 1), 4 * MIN);
  };

  /* ---------- the ice time reports: a miss here never touches the rest of the page ---------- */
  let reports = null;
  const ice = async () => {
    iceAt = Date.now();
    try {
      const [h, a] = await Promise.all(["H", "V"].map((side) => read(S, "ice", { id, side })));
      reports = { [G.home]: shiftsFrom(h.body), [G.away]: shiftsFrom(a.body) };
      L = remakeLines(); drawLines(); drawSkaters();
    } catch (e) { console.warn("ice time not read:", e.message); }
  };
  const remakeLines = () => { try { return reports && lines(G, reports); } catch (e) { console.warn("lines failed:", e); return null; } };

  /* ---------- colors, names, the games to compare with ---------- */
  let ink = {};
  const gc = (t) => ink[t] || INK, nm = (t) => G.name[t];
  const tnm = (t, s) => `<b class="${s == null ? "tn" : "pn"}" style="color:${gc(t)}">${esc(s ?? nm(t))}</b>`;
  const placeOf = (t) => { const p = X.place(t); return p === "New York" ? X.nick(t) : p; };
  const before = (t) => ((past5[t] || {}).games || []).filter((g) => g.date < G.date);
  const compare = () => { const g = before(st.t); return st.vs === "1" ? g.slice(-1) : g; };
  const where = (g) => `${g.home ? "vs." : "at"} ${placeOf(g.opp)}`;
  const dayOf = (g) => { const days = Math.round((Date.parse(G.date) - Date.parse(g.date)) / 864e5), d = new Date(g.date + "T12:00:00Z"), o = { timeZone: "UTC" }; return days <= 6 ? d.toLocaleDateString("en-US", { ...o, weekday: "long" }) : d.toLocaleDateString("en-US", { ...o, month: "short", day: "numeric" }); };

  /* ---------- which page: before, during, or off ---------- */
  const show = async () => {
    const want = G.st.state === "pre" ? "pre" : G.st.state === "off" ? "off" : "on";
    if (!ink[G.home]) {
      const k = `${G.away}@${G.home}`, two = INKS.pairs[k] || [INKS.teams[G.away], INKS.teams[G.home]];
      ink = { [G.away]: two[0], [G.home]: two[1] };
      if (st.t !== G.away && st.t !== G.home) st.t = G.home;
    }
    if (want === "on" && mode !== "on") {
      const got = await Promise.all([G.away, G.home].map((t) => tryGet(S, `live/teams/${t}.json`)));
      past5 = { [G.away]: got[0], [G.home]: got[1] };
      skeleton();
    }
    if (want === "pre" && mode !== "pre") await beforeGame();
    if (want === "off") off();
    mode = want;
    if (want === "on") draw();
  };
  const crumb = () => `<p class="crumb"><a href="${X.href.day(G.date)}">${esc(longDate(G.date))}</a> · <a href="${X.href.team(G.away)}">${esc(nm(G.away))}</a> · <a href="${X.href.team(G.home)}">${esc(nm(G.home))}</a><span id="lvprev"></span></p>`;
  const beforeGame = async () => {
    const wake = `<p class="callout" id="lvnote">This game starts at ${esc(etTime(G.start))}. Leave the page open and it switches to live numbers when the puck drops.</p>`;
    if (X.hasPreview(id) && await X.preview(id).then(() => true, () => false)) { const c = $("#app .crumb"); if (c) c.insertAdjacentHTML("afterend", wake); return; }
    mount(`${crumb()}<p class="kick">Not started · ${esc(G.venue)}</p><h1>${esc(nm(G.away))} at ${esc(nm(G.home))}</h1>${wake}`);
  };
  const off = () => mount(`${crumb()}<p class="kick">${esc(G.st.text)} · ${esc(G.venue)}</p><h1>${esc(nm(G.away))} at ${esc(nm(G.home))}</h1>
    <p class="dek">${G.st.text === "Suspended" ? `The league stopped this game with the score ${esc(nm(G.away))} ${G.score[G.away]}, ${esc(nm(G.home))} ${G.score[G.home]}.` : `The league has ${G.st.text === "Cancelled" ? "cancelled" : "postponed"} this game.`}</p>`);

  /* ---------- the page, laid out once; draw() fills it on every read so open sections and sorting stay put ---------- */
  const skeleton = () => {
    const a = G.away, h = G.home, two = [[a, nm(a)], [h, nm(h)]];
    mount(`${crumb()}<p class="kick" id="lvkick"></p>
      <h1 class="lv-sb" id="lvscore"></h1><p class="lv-at" id="lvat" role="status"></p><p class="callout" id="lvwarn" hidden></p>
      <div class="ctl lv-ctl"><span>${seg("lt", two, st.t, "Whose side")}</span><span>${seg("lvs", [["1", "Last game"], ["5", "Last 5 games"]], st.vs, "Compare with")}</span></div>
      <div id="lvcard"></div>
      ${toc([["s-goals", "Goals"], ["s-per", "By period"], ["s-rink", "Shot map"], ["s-seq", "Every shot"], ["s-sk", "Skaters"], ["s-lines", "Lines"], ["s-gk", "Goalies"]])}
      ${section("s-goals", "Goals so far", "", `<div id="lvgoals"></div>`)}
      ${section("s-per", "Period by period", "Empty net left out", `<div class="ctl">${seg("lsit", [["all", "All situations"], ["5v5", "5-on-5 only"]], st.sit, "Situation")}</div><div id="lvper"></div><h3>5-on-5 next to the whole game</h3><div id="lvsit"></div>`)}
      ${section("s-rink", "Where the shots came from", "Shading = xG · number = goal · ring = high-quality chance kept out",
        `<div class="ctl" id="lvrinkctl"></div><div class="svgbox rc-rink" id="lvrink"></div><p class="sub" id="lvrinkread"></p>`)}
      ${section("s-seq", "Every shot, in order", "G goal · ▲ high-quality chance · dot = any other try · shaded = more skaters on the ice · right: xG",
        `<div class="svgbox" id="lvseq"></div><h3 class="rc-mh">Expected goals as they piled up</h3><div class="ctl">${seg("lxg", [["all", "All situations"], ["5v5", "5-on-5 only"]], st.xg, "Situation")}</div><div class="svgbox" id="lvxg"></div>
         <details class="more" id="lvshots"><summary>Every shot as a table: sort and filter</summary><div class="ctl">${seg("lft", [["both", "Both"], [a, a], [h, h]], st.ft, "Team")} ${seg("lfr", [["all", "All"], ["g", "Goals"], ["hq", "High-quality"], ["sog", "On goal"]], st.fr, "Result")}</div><div id="lvshtab"></div></details>`)}
      ${section("s-sk", "Skaters", "Sort by any column", `<div class="ctl">${seg("lsk", [["both", "Both teams"], ...two], st.sk, "Team")}</div><div id="lvsk"></div>`)}
      ${section("s-lines", "Lines and pairs", "5-on-5, 90 seconds or more together", `<div id="lvlines"><p class="sub">Waiting for the league's ice time report.</p></div>`)}
      ${section("s-gk", "Goalies", "Empty net left out", `<div id="lvgk"></div>`)}
      ${note(`<b>xG</b>, expected goals: each unblocked shot's chance of going in, by The Fine Print's own model. The same model scores the finished game. Shots into an empty net are left out of xG, shots on goal and shots per 60. The league corrects shots while a game is on, so the whole game is worked out again on every read and a number can go down. No win chance is shown: we have no tested model for a game in progress. Data: NHL. <a href="/nhl/models/expected-goals/">How xG works</a>.`)}`);
    $("#app").setAttribute("aria-live", "off");      // only the "as of" line speaks up, not the whole page every 30 seconds
    const keep = () => { const u = new URL(location.href); u.searchParams.set("t", st.t); u.searchParams.set("vs", st.vs); history.replaceState(null, "", u); };
    const on = (name, key, draws) => bindSeg(name, (v) => { st[key] = v; $$(`[data-${name}]`).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset[name] === v))); draws(); });
    on("lt", "t", () => { keep(); drawCard(); }); on("lvs", "vs", () => { keep(); drawCard(); });
    on("lsit", "sit", drawPeriods); on("lxg", "xg", drawXg); on("lft", "ft", drawTable); on("lfr", "fr", drawTable); on("lsk", "sk", drawSkaters);
    $("#lvshots").addEventListener("toggle", drawTable);
    rinkControls = 0;
    if (X.hasPreview(id)) $("#lvprev").innerHTML = ` · <a href="${X.href.preview(id)}">Preview</a>`;
  };

  const draw = () => { untip(); drawHead(); drawCard(); drawGoals(); drawPeriods(); drawRink(); drawSeq(); drawXg(); drawTable(); drawSkaters(); drawLines(); drawGoalies(); };

  const drawHead = () => {
    const side = (t, flip) => { const n = `<b style="color:${gc(t)}">${G.score[t]}</b>`, l = logo(S, t, "lg big"), who = `<span class="lv-nm" style="color:${gc(t)}">${esc(nm(t))}</span>`; return `<span class="lv-tm">${flip ? n + l + who : who + l + n}</span>`; };
    $("#lvscore").innerHTML = `${side(G.away)}<span class="lv-ck">${esc(G.st.text)}</span>${side(G.home, true)}`;
    $("#lvkick").textContent = `${G.st.state === "final" ? "Final, full breakdown to come" : G.st.state === "break" ? "Intermission" : "Live"} · ${G.venue}`;
    document.title = `${G.away} ${G.score[G.away]}, ${G.home} ${G.score[G.home]} · ${G.st.text} · The Fine Print`;
  };

  /** The "as of" line, and a plain warning when the numbers are old. */
  const standing = () => {
    if (mode !== "on") return;
    const s = G.st.state, next = { live: "Reads again every 30 seconds.", shootout: "Reads again every 30 seconds.", break: "Reads again every minute.", final: s === "final" && !G.st.settled ? "The league hasn't closed the game yet." : "Reading has stopped. The full breakdown is built the next morning." }[s];
    $("#lvat").innerHTML = `As of <b>${esc(clockTime(good || new Date()))}</b>, ${esc(G.st.text)}. ${next}`;
    const quiet = moved && s === "live" ? Math.floor((Date.now() - moved) / MIN) : 0, old = good && s !== "final" ? Math.floor((Date.now() - good) / MIN) : 0;
    const warn = fails ? `The league's feed isn't answering. These are the last good numbers, read at ${clockTime(good)}. The page keeps trying.`
      : old >= 3 ? `The league's copy of this game is ${old} minutes old.` : quiet >= 5 ? `Nothing new from the league in ${quiet} minutes. The game may be stopped, or its feed may be behind.` : "";
    $("#lvwarn").hidden = !warn; $("#lvwarn").textContent = warn;
  };

  /* ---------- the card: two charts, then the table ---------- */
  const drawCard = () => {
    const me = st.t, opp = G.other(me), games = compare(), n = games.length, now = G.st.now, upto = n > 1 ? Math.min(now, 3600) : now;
    const cm = gc(me), co = gc(opp), one = n === 1 ? games[0] : null;
    const ref = one ? `${dayOf(one)} ${where(one)}` : n ? `Last ${n} games, average` : "";
    const home = me === G.home, dash = (c, dots) => `<svg width="30" height="8" aria-hidden="true"><line x1="3" x2="28" y1="4" y2="4" stroke="${c}" stroke-width="${dots ? 3.5 : 4.5}"${dots ? ' stroke-dasharray="0.1 6" stroke-linecap="round"' : ""}/></svg>`;
    const a = totals(G, me), b = totals(G, opp), pa = n ? past(games, "us", now) : null, pb = n ? past(games, "them", now) : null;
    const when = G.st.state === "final" ? (n > 1 && now > 3600 ? "In regulation" : "Full game") : now % 1200 === 0 && now <= 3600 && now ? { 1200: "After one", 2400: "After two", 3600: "After three" }[now] : n > 1 && now > 3600 ? "In regulation" : "By this point";
    const old = (v, k) => (k === "xg" ? f2(v) : k === "sog60" ? v.toFixed(0) : n > 1 ? f1(v) : v.toFixed(0)), cur = (v, k) => (k === "xg" ? f2(v) : v.toFixed(0));
    const cells = (p, q, k, c, edge) => `${p ? `<td class="lv-o${edge}">${old(p[k], k)}</td>` : ""}<td class="lv-n${p ? "" : edge}" style="color:${c}">${cur(q[k], k)}</td>${p ? `<td class="lv-d">${signed(+cur(q[k], k) - +old(p[k], k), k === "xg" ? 2 : k === "sog60" || n < 2 ? 0 : 1)}</td>` : ""}`;
    const span = n ? 3 : 1, last = one ? dayOf(one).slice(0, dayOf(one).endsWith("day") ? 3 : undefined) : `Last ${n}`, heads = (edge) => `${n ? `<th class="${edge}">${esc(last)}</th>` : ""}<th class="lv-n${n ? "" : ` ${edge}`}">Tonight</th>${n ? "<th>Diff</th>" : ""}`;
    const every = [me, opp].map((t) => G.marks.filter((k) => k.team === t).length), nets = G.marks.some((k) => k.en), listed = [me, opp].map((t) => G.official[t]), behind = listed.some((v, i) => v != null && v !== every[i]);
    $("#lvcard").innerHTML = `<div class="lv-two"><div><h2 style="color:${cm}">${esc(nm(me))} chances (xGF)</h2><p class="sub">xG added up, shot by shot</p><div class="svgbox" id="lvf"></div></div>
      <div><h2 style="color:${co}">Chances against (xGA)</h2><p class="sub">xG added up, shot by shot</p><div class="svgbox" id="lva"></div></div></div>
      <p class="lv-key"><span>${dash(cm)}${dash(co)} Tonight ${home ? "vs." : "at"} ${esc(placeOf(opp))}</span>${n ? `<span>${dash(INK, true)} ${esc(ref)}</span>` : ""}</p>
      <table class="lv-t"><thead><tr><th class="l">${n ? esc(when) : ""}</th><th colspan="${span}" class="lv-h" style="color:${cm}">${esc(nm(me))}</th><th colspan="${span}" class="lv-h lv-e" style="color:${co}">${n ? "Opponents" : esc(nm(opp))}</th></tr>
        <tr><th></th>${heads("")}${heads("lv-e")}</tr></thead>
        <tbody>${[["goals", "Goals"], ["sog", "Shots on goal"], ["sog60", "Shots per 60"], ["blocks", "Blocks"], ["turnovers", "Turnovers"], ["xg", "Expected goals"]].map(([k, lab]) => `<tr><td class="l">${lab}</td>${cells(pa, a, k, cm, "")}${cells(pb, b, k, co, " lv-e")}</tr>`).join("")}</tbody></table>
      <p class="sub lv-f">${n > 1 ? `Compared with ${games.map((g) => `${esc(dayOf(g))} ${esc(where(g))} (${g.gf}-${g.ga})`).join(", ")}, at the same point in each game${now > 3600 ? ". The average stops at the end of regulation because not every game went on" : ""}. ` : one ? `${esc(dayOf(one))}'s game ended ${one.gf}-${one.ga}${one.end !== "REG" ? ` (${one.end})` : ""}. ` : "No earlier game on file to compare with. "}Turnovers are giveaways plus the other team's takeaways.${nets ? ` Shots into an empty net are left out; with them it's ${esc(nm(me))} ${every[0]}, ${esc(nm(opp))} ${every[1]}.` : ""}${behind ? ` The league's own total reads ${esc(nm(me))} ${listed[0] ?? 0}, ${esc(nm(opp))} ${listed[1] ?? 0}; it can lag its list of shots.` : ""}${G.st.type === "SO" ? " Shootout goals count in the score only." : ""}</p>`;
    const mine = curve(G, me), theirs = curve(G, opp), oldMine = n ? pastCurve(games, "us", upto) : [], oldTheirs = n ? pastCurve(games, "them", upto) : [];
    const top = Math.max(0.5, ...[mine, theirs, oldMine, oldTheirs].flat().map((p) => p[1])) * 1.06;
    [["#lvf", mine, oldMine, cm, `${nm(me)} running xG`], ["#lva", theirs, oldTheirs, co, `${nm(opp)} running xG`]].forEach(([box, now_, then, c, lab]) => climbChart($(box), { now: now_, then, color: c, top, last: G.st.now, label: `${lab}, tonight ${f2(now_[now_.length - 1][1])}${then.length ? `, ${ref} ${f2(then[then.length - 1][1])}` : ""}` }));
  };

  /* ---------- goals, periods, situations ---------- */
  const drawGoals = () => {
    let a = 0, h = 0; const sh = G.shootout;
    const rows = G.goals.map((g) => { a += g.team === G.away; h += g.team === G.home; const s = G.shots.find((q) => q.n === g.n);
      return `<tr><td class="l">${esc(s ? at(s) : perName(g.period))}</td><td class="l wrap"><span class="disc" style="background:${gc(g.team)}">${g.n}</span> ${tnm(g.team, g.who)}${g.helpers.length ? `<span class="sub"> from ${esc(g.helpers.join(" and "))}</span>` : ""}</td><td><b>${a}-${h}</b></td><td>${s ? (s.en ? "empty net" : f2(s.xg)) : ""}</td></tr>`; }).join("");
    $("#lvgoals").innerHTML = (G.goals.length ? `<div class="scroll"><table class="rc-t"><thead><tr><th class="l">Time played</th><th class="l">Scorer</th><th>${esc(G.away)}-${esc(G.home)}</th><th>xG</th></tr></thead><tbody>${rows}</tbody></table></div>` : `<p class="sub">No goals yet.</p>`)
      + (sh.length ? `<h3>Shootout</h3><p>${sh.map((x) => `${tnm(x.team, x.who || nm(x.team))} ${x.goal ? "scored" : "stopped"}`).join(", ")}.</p>` : "");
  };
  const drawPeriods = () => {
    const five = st.sit === "5v5", D = [G.away, G.home].map((t) => [t, byPeriod(G, t, five)]), per = D[0][1].each.map((_, i) => i);
    const row = (lab, f, cls = "") => `<tr${cls}><td class="l">${lab}</td>${D.map(([t, d], i) => { const v = f(d); return `<td class="${i ? "lv-e" : ""}">${v.goals}</td><td>${v.sog}</td><td>${v.hq}</td><td><b style="color:${gc(t)}">${f2(v.xg)}</b></td>`; }).join("")}</tr>`;
    const cols = (e) => `<th class="${e}">Goals</th><th>Shots</th><th title="15% or better to score">Big chances</th><th>xG</th>`;
    const head = `<thead><tr><th class="l"></th>${D.map(([t], i) => `<th colspan="4" class="lv-h${i ? " lv-e" : ""}" style="color:${gc(t)}">${esc(nm(t))}</th>`).join("")}</tr><tr><th class="l"></th>${cols("")}${cols("lv-e")}</tr></thead>`;
    $("#lvper").innerHTML = `<div class="scroll"><table class="rc-t lv-p">${head}<tbody>${per.map((i) => row(perName(i + 1), (d) => d.each[i])).join("")}${row("<b>Game</b>", (d) => d.all, ' class="lv-all"')}</tbody></table></div>`;
    const kinds = [["5-on-5", (s) => s.st === "5v5"], ["Power play", (s) => s.st === "PP"], ["Short-handed", (s) => s.st === "PK"], ["Other", (s) => s.st === "4v4" || s.st === "EA"], ["<b>Game</b>", (s) => s.st !== "EN"]];
    const cell = (t, f, e) => { const q = G.shots.filter((s) => s.team === t && f(s)), sum = (k) => q.reduce((v, s) => v + s[k], 0); return `<td class="${e}">${sum("g")}</td><td>${sum("sog")}</td><td><b style="color:${gc(t)}">${f2(sum("xg"))}</b></td>`; };
    const used = kinds.filter(([lab, f], i) => i === 0 || i === 4 || G.shots.some(f));
    $("#lvsit").innerHTML = `<div class="scroll"><table class="rc-t lv-p"><thead><tr><th class="l"></th><th colspan="3" class="lv-h" style="color:${gc(G.away)}">${esc(nm(G.away))}</th><th colspan="3" class="lv-h lv-e" style="color:${gc(G.home)}">${esc(nm(G.home))}</th></tr><tr><th class="l"></th><th>Goals</th><th>Shots</th><th>xG</th><th class="lv-e">Goals</th><th>Shots</th><th>xG</th></tr></thead><tbody>${used.map(([lab, f], i) => `<tr${i === used.length - 1 ? ' class="lv-all"' : ""}><td class="l">${lab}</td>${cell(G.away, f, "")}${cell(G.home, f, "lv-e")}</tr>`).join("")}</tbody></table></div>`;
  };

  /* ---------- shots ---------- */
  let rinkControls = 0;
  const shared = () => ({ a: G.away, h: G.home, gc, nm, clock: at, tip: shotTip(at) });
  const drawRink = () => {
    if (rinkControls !== G.periods) {      // a new period adds a button
      rinkControls = G.periods;
      const all = [["lrt", "rt", [["both", "Both teams"], [G.away, nm(G.away)], [G.home, nm(G.home)]], "Team"], ["lrp", "rp", [["all", "Game"], ...Array.from({ length: G.periods }, (_, i) => [String(i + 1), perName(i + 1)])], "Period"],
        ["lrs", "rs", [["all", "All"], ["5v5", "5-on-5"], ["PP", "Power play"], ["PK", "Short-handed"], ["oth", "Other"]], "Strength"], ["lrv", "rv", [["key", "Goals and big chances"], ["all", "Every shot"], ["goal", "Goals only"]], "Show"]];
      $("#lvrinkctl").innerHTML = all.map(([n, k, o, lab]) => seg(n, o, st[k], lab)).join(" ");
      all.forEach(([n, k]) => bindSeg(n, (v) => { st[k] = v; $$(`[data-${n}]`).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset[n] === v))); drawRink(); }));
    }
    const keep = G.shots.filter((s) => (st.rt === "both" || s.team === st.rt) && (st.rp === "all" || s.period === +st.rp) && (st.rs === "all" || (st.rs === "oth" ? !["5v5", "PP", "PK"].includes(s.st) : s.st === st.rs)));
    shotMap($("#lvrink"), keep, { ...shared(), show: st.rv, number: (s) => s.n ?? "G" });
    $("#lvrinkread").innerHTML = [G.away, G.home].filter((t) => st.rt === "both" || st.rt === t).map((t) => { const q = keep.filter((s) => s.team === t), e = q.filter((s) => !s.en); return `${tnm(t)}: ${plural(q.length, "unblocked shot")}, ${plural(q.filter((s) => s.g).length, "goal")}, ${f2(e.reduce((v, s) => v + s.xg, 0))} xG, ${e.filter((s) => s.xg >= HQ).length} high-quality`; }).join(" · ");
  };
  const drawSeq = () => shotLanes($("#lvseq"), G.shots, { ...shared(), periods: Array.from({ length: G.periods }, (_, i) => i + 1), pps: G.pps, end: G.st.now / 60 });
  const drawXg = () => runningXg($("#lvxg"), G.shots.filter((s) => st.xg === "all" || s.st === "5v5"), { ...shared(), end: Math.max(G.st.now / 60, 1) });
  const drawTable = () => {
    if (!$("#lvshots").open) return;
    const run = {}, cum = new Map(); G.shots.forEach((s) => { if (!s.en) run[s.team] = (run[s.team] || 0) + s.xg; cum.set(s, run[s.team] || 0); });
    const rows = G.shots.filter((s) => (st.ft === "both" || s.team === st.ft) && (st.fr === "all" || (st.fr === "g" ? s.g : st.fr === "hq" ? s.xg >= HQ && !s.en : s.sog)));
    keepScroll("#lvshtab", () => shotTable($("#lvshtab"), rows, { gc, cum, clock: at, state: st.tables.shots }));
  };
  const keepScroll = (box, f) => { const y = $(`${box} .scroll`)?.scrollTop || 0; f(); const s = $(`${box} .scroll`); if (s) s.scrollTop = y; };

  /* ---------- people ---------- */
  const drawSkaters = () => {
    if (mode !== "on" && !$("#lvsk")) return;
    const ice = new Map(L ? [G.away, G.home].flatMap((t) => L[t].skaters.map((u) => [u.players[0].id, u])) : []);
    const rows = G.skaters.filter((p) => (st.sk === "both" || p.team === st.sk) && (ice.has(p.id) || !L || p.sog || p.tries || p.blk)).map((p) => ({ ...p, u: ice.get(p.id) }));
    keepScroll("#lvsk", () => table($("#lvsk"), [
      { k: "name", label: "Skater", cls: "l", fmt: (p) => `${tnm(p.team, p.name)} <span class="sub">${esc(p.pos)}</span>`, sort: (p) => p.last },
      { k: "g", label: "G" }, { k: "as", label: "A" }, { k: "sog", label: "Shots" }, { k: "xg", label: "xG", fmt: (p) => `<b>${f2(p.xg)}</b>` }, { k: "xg5", label: "5-on-5 xG", fmt: (p) => f2(p.xg5) }, { k: "blk", label: "Blocks" },
      ...(L ? [{ k: "toi", label: "Ice time", fmt: (p) => (p.u ? mmss(p.u.total) : "-"), sort: (p) => (p.u ? p.u.total : 0) },
        { k: "net", label: "5-on-5 xG for and against, him on", fmt: (p) => (p.u ? `${f2(p.u.xgf)}-${f2(p.u.xga)}` : "-"), sort: (p) => (p.u ? p.u.xgf - p.u.xga : -9) }] : []),
    ], rows, { sort: "xg", caption: "Skaters", limit: 14, state: st.tables.skaters }));
  };
  const drawLines = () => {
    if (!L || !$("#lvlines")) return;
    const who = (u) => [...u.players].sort((x, y) => "LCRD".indexOf(x.pos) - "LCRD".indexOf(y.pos)).map((p) => esc(p.last)).join(", ");
    const row = (u, c) => `<tr><td class="l wrap"><b>${who(u)}</b></td><td>${mmss(u.secs)}</td><td>${f2(u.xgf)}</td><td>${f2(u.xga)}</td><td><b style="color:${u.xgf - u.xga > 0.005 ? c : INK}">${net(u.xgf - u.xga)}</b></td><td>${u.gf}-${u.ga}</td></tr>`;
    const block = (t) => { const { forwards, pairs } = L[t]; return `<div><h3>${tnm(t)}</h3>${forwards.length + pairs.length ? `<div class="scroll"><table class="rc-t lv-l"><thead><tr><th class="l"></th><th>Together</th><th>xG for</th><th>Against</th><th>Net</th><th>Goals</th></tr></thead><tbody>${forwards.map((u) => row(u, gc(t))).join("")}${pairs.length ? `<tr><td class="l grp" colspan="6">Defense</td></tr>${pairs.map((u) => row(u, gc(t))).join("")}` : ""}</tbody></table></div>` : `<p class="sub">No group has 90 seconds together yet.</p>`}</div>`; };
    $("#lvlines").innerHTML = `<div class="two">${block(G.away)}${block(G.home)}</div>${note("From the league's ice time report. A shift shows up only after it ends, so the group on the ice right now is always a little behind.")}`;
  };
  const drawGoalies = () => {
    $("#lvgk").innerHTML = G.goalies.length ? `<div class="scroll"><table class="rc-t"><thead><tr><th class="l">Goalie</th><th>Saves</th><th>xG faced</th><th>Goals</th><th title="xG faced minus goals allowed">Saved above expected</th><th>Big chances stopped</th></tr></thead><tbody>${G.goalies.map((q) => `<tr><td class="l">${tnm(q.team, q.name)}</td><td>${q.sa - q.ga} of ${q.sa}</td><td>${f2(q.xga)}</td><td>${q.ga}</td><td><b style="color:${gc(q.team)}">${net(q.xga - q.ga)}</b></td><td>${q.hq[1] ? `${q.hq[0]} of ${q.hq[1]}` : "none yet"}</td></tr>`).join("")}</tbody></table></div>` : `<p class="sub">No shots on goal yet.</p>`;
  };

  follow(step);
}

/** Running xG, tonight solid in the team's color and the comparison dotted black. Lines only: no goal or shot marks, no average. */
function climbChart(box, { now, then, color, top, last, label }) {
  box._w = 0;
  responsive(box, (w) => {
    const H = Math.round(Math.max(170, Math.min(260, w * 0.62))), m = { l: 30, r: 8, t: 8, b: 40 }, svg = svgIn(box, w, H, label);
    const per = Math.ceil(Math.max(last, 1) / 1200), span = per <= 3 ? per * 1200 : Math.max(3900, Math.ceil(last / 300) * 300);
    const x = (s) => m.l + (w - m.l - m.r) * s / span, y = (v) => m.t + (H - m.t - m.b) * (1 - v / top), tick = top <= 3 ? 0.5 : top <= 5 ? 1 : 2;
    for (let v = 0; v <= top; v += tick) { el("line", { x1: m.l, x2: x(span), y1: y(v), y2: y(v), stroke: v ? HAIR : INK, "stroke-width": v ? 1 : 1.5 }, svg); txt(svg, m.l - 5, y(v) + 4, f1(v), { "text-anchor": "end", "font-size": 13, fill: "#4A4239" }); }
    const every = span <= 1200 ? 5 : span <= 2400 ? 10 : 20;
    for (let k = 0; k <= span / 60; k += every) txt(svg, x(k * 60), H - 24, k, { "text-anchor": "middle", "font-size": 13, fill: "#4A4239" });
    txt(svg, (m.l + x(span)) / 2, H - 6, "Minutes played", { "text-anchor": "middle", "font-size": 13, fill: "#4A4239" });
    const stairs = (p) => p.map(([s, v], i) => (i ? `L${x(s).toFixed(1)},${y(p[i - 1][1]).toFixed(1)} L${x(s).toFixed(1)},${y(v).toFixed(1)}` : `M${x(s).toFixed(1)},${y(v).toFixed(1)}`)).join(" ");
    if (then.length) el("path", { d: stairs(then), fill: "none", stroke: INK, "stroke-width": 3, "stroke-dasharray": "0.1 6", "stroke-linecap": "round" }, svg);
    el("path", { d: stairs(now), fill: "none", stroke: color, "stroke-width": 4 }, svg);
  });
}

/** Today's scores from the relay, for the day page and a preview that is open when its game starts: a Map of id to game. */
export async function scores(date) {
  const r = await read(S, "score", { date });
  return { at: r.at, games: new Map((JSON.parse(r.body).games || []).map((g) => [String(g.id), { ...g, st: status(g) }])) };
}
