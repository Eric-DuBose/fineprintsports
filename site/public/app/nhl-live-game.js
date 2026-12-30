/* A game in progress, worked out from the NHL's feed: state and clock, every shot scored, team totals at any second, periods,
   skaters, goalies, and lines from the ice time reports. No page code (nhl-live.js draws it), so Node can run it in tests and in
   site/scripts/live-numbers.mjs. The whole game is worked out again on every read, because the NHL revises shots as it goes. */
import { events, scored } from "./nhl-live-model.js";

export const HQ = 0.15;                       // a high-quality chance, as on the finished game page
const REG = 1200;                             // seconds in a period
const NTH = ["1st", "2nd", "3rd"];
const sum = (a, f) => a.reduce((s, x) => s + f(x), 0);
const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`;
const word = (v) => (v && v.default) || "";

/** Where the game stands: pre, live, break, shootout, final or off (postponed and the like), plus the clock in words. */
export function status(p, evs = []) {
  const sched = p.gameScheduleState || "OK", pd = p.periodDescriptor || {}, clock = p.clock || {}, n = pd.number || 1;
  const played = evs.filter((e) => e.periodType !== "SO"), last = played.length ? Math.max(...played.map((e) => e.at)) : 0;
  if (["PPD", "CNCL", "SUSP"].includes(sched) || p.gameState === "PPD")
    return { state: "off", now: last, text: { CNCL: "Cancelled", SUSP: "Suspended" }[sched] || "Postponed" };
  const over = ["OVER", "FINAL", "OFF"].includes(p.gameState);
  if (!over && !["LIVE", "CRIT"].includes(p.gameState)) return { state: "pre", now: 0, text: "" };
  const type = (over && p.gameOutcome && p.gameOutcome.lastPeriodType) || pd.periodType || "REG", ot = type === "OT" ? (n > 4 ? `${n - 3}OT` : "OT") : "";
  if (over) return { state: "final", settled: p.gameState !== "OVER", now: last, period: n, type, text: `Final${type === "SO" ? " (shootout)" : type === "OT" ? ` (${ot})` : ""}` };
  if (type === "SO") return { state: "shootout", now: last, period: n, type, text: "Shootout" };
  const start = (n - 1) * REG, long = type === "OT" && p.gameType !== 3 ? 300 : REG;
  if (clock.inIntermission) return { state: "break", now: Math.max(last, start + long), period: n, type, text: `End of ${type === "OT" ? "overtime" : `the ${NTH[n - 1]}`}`, back: clock.secondsRemaining };
  // The clock runs down and can be a few seconds ahead of the last play written up.
  const left = Number.isFinite(clock.secondsRemaining) ? clock.secondsRemaining : null;
  const now = left == null ? Math.max(last, start) : Math.max(last, start + Math.max(0, long - left));
  const rest = left ?? Math.max(0, start + long - now);
  return { state: "live", now, period: n, type, text: `${mmss(rest)} left in ${type === "OT" ? "overtime" : `the ${NTH[n - 1]}`}` };
}

/** Strength from the shooter's side, named as on the finished game page (gamedata.build). */
export function label({ own, opp, emptyNet, ownPulled }) {
  const o = own - (ownPulled ? 1 : 0);
  return emptyNet ? "EN" : ownPulled && o === opp ? "EA" : own === 5 && opp === 5 ? "5v5" : o > opp ? "PP" : o < opp ? "PK" : "4v4";
}

/** recap.zone_of */
export function zoneOf(x, y) {
  if (y < 20 && Math.abs(x) < 9 + y * 0.1) return "Inner slot";
  if (y >= 20 && y < 38 && Math.abs(x) < 14) return "High slot";
  return y >= 38 ? "Point" : x < 0 ? "Left circle" : "Right circle";
}

/** Everything the page draws, from one play-by-play. */
export function build(pbp, model) {
  const evs = events(pbp), H = pbp.homeTeam, A = pbp.awayTeam, h = H.abbrev, a = A.abbrev, st = status(pbp, evs);
  const ab = (id) => (id === H.id ? h : id === A.id ? a : null), other = (t) => (t === h ? a : h);
  const who = new Map((pbp.rosterSpots || []).map((r) => [r.playerId, { id: r.playerId, name: `${word(r.firstName)} ${word(r.lastName)}`, last: word(r.lastName), first: word(r.firstName), pos: r.positionCode, no: r.sweaterNumber, team: ab(r.teamId) }]));
  const name = (id) => (who.get(id) || {}).name || "";
  const shots = scored(evs, model).map((s) => {
    const depth = s.f.depth, lat = s.f.lat, team = s.home ? h : a;
    return { at: s.at, m: s.at / 60, period: s.period, sec: s.sec, team, pid: s.p1, who: name(s.p1), type: s.shotType, d: Math.hypot(depth, lat), x: depth, y: lat, xg: s.xg, st: label(s.s),
      five: s.s.own === 5 && s.s.opp === 5 && !s.emptyNet, g: s.goal, sog: +s.sog, en: s.emptyNet, reb: s.f.rebound, rush: s.f.rush, z: zoneOf(lat, depth), goalie: s.goalie };
  });
  // shots on goal and goals come from every play, so one the scorer hasn't placed on the ice yet still counts
  const play = evs.filter((e) => e.periodType !== "SO"), marks = [], blocks = [], turnovers = [], assists = [];
  for (const e of play) {
    const t = ab(e.team);
    if (e.type === "shot-on-goal" || e.type === "goal") {
      const s = String(e.situation || "1551").padStart(4, "0");
      marks.push({ at: e.at, team: t, goal: +(e.type === "goal"), en: (e.home ? s[0] : s[3]) === "0", pid: e.p1, goalie: e.goalie, period: e.period });
      if (e.type === "goal") assists.push(...[e.p2, e.p3].filter(Boolean));
    } else if (e.type === "blocked-shot" && e.reason !== "teammate-blocked") blocks.push({ at: e.at, team: other(t), pid: e.p2, period: e.period });   // listed under the shooter's team
    else if (e.type === "giveaway") turnovers.push({ at: e.at, team: t });
    else if (e.type === "takeaway") turnovers.push({ at: e.at, team: other(t) });
  }
  const goalsOf = (t) => marks.filter((k) => k.team === t && k.goal).length;
  const score = { [a]: A.score ?? goalsOf(a), [h]: H.score ?? goalsOf(h) };
  const G = {
    id: pbp.id, date: pbp.gameDate, start: pbp.startTimeUTC, venue: word(pbp.venue), home: h, away: a, ids: { [H.id]: h, [A.id]: a }, st, score, official: { [a]: A.sog, [h]: H.sog },
    name: { [a]: word(A.commonName) || a, [h]: word(H.commonName) || h }, place: { [a]: word(A.placeName) || a, [h]: word(H.placeName) || h },
    shots, marks, blocks, turnovers, evs, who, other,
    shootout: evs.filter((e) => e.periodType === "SO" && ["goal", "shot-on-goal", "missed-shot"].includes(e.type)).map((e) => ({ team: ab(e.team), who: name(e.p1), goal: e.type === "goal" })),
    periods: Math.max(1, ...play.map((e) => e.period), st.type === "SO" ? 1 : st.period || 1),
  };
  const number = new Map(); let n = 0;
  G.goals = play.filter((e) => e.type === "goal").map((e) => { const g = { n: ++n, m: e.at / 60, period: e.period, team: ab(e.team), who: name(e.p1), helpers: [e.p2, e.p3].filter(Boolean).map((p) => (who.get(p) || {}).last || "") }; number.set(e.at + "-" + e.p1, n); return g; });
  shots.forEach((s) => { if (s.g) s.n = number.get(s.at + "-" + s.pid); });
  G.pps = advantages(play, a, h);
  G.skaters = skaters(G, assists);
  G.goalies = goalies(G);
  return G;
}

/** Stretches with more skaters for one side and both goalies in, [start minute, team, end minute], from the feed's own strength code. */
function advantages(play, a, h) {
  const out = [];
  for (let i = 1; i < play.length; i++) {
    const s = play[i].situation, from = play[i - 1].at, to = play[i].at;
    if (s.length !== 4 || s[0] === "0" || s[3] === "0" || s[1] === s[2] || to <= from) continue;
    const t = +s[1] > +s[2] ? a : h, last = out[out.length - 1];
    if (last && last[1] === t && Math.abs(last[2] - from / 60) < 1e-9) last[2] = to / 60; else out.push([from / 60, t, to / 60]);
  }
  return out;
}

/** One side's numbers up to a point in the game. Empty-net shots are left out of xG, shots on goal and the per-60 rate. */
export function totals(G, t, upto = Infinity) {
  const near = (q) => q.filter((e) => e.team === t && e.at <= upto), secs = Math.min(upto, G.st.now);
  const sog = near(G.marks).filter((k) => !k.en).length;
  return { goals: near(G.marks).filter((k) => k.goal).length, sog, sog60: secs ? sog * 3600 / secs : 0, blocks: near(G.blocks).length, turnovers: near(G.turnovers).length,
    xg: sum(near(G.shots).filter((s) => !s.en), (s) => s.xg) };
}

/** The same numbers from a team's past games (live/teams/<ABBR>.json) at the same point: one game as it was, more as an average.
    An average stops at regulation, since only some games went on. side: "us" or "them". */
export function past(games, side, upto) {
  const n = games.length, cap = n > 1 ? Math.min(upto, 3600) : upto, out = { goals: 0, sog: 0, blocks: 0, turnovers: 0, xg: 0 }; let secs = 0;
  for (const g of games) {
    const mine = +((side === "us") === g.home), near = (q) => q.filter((e) => e[1] === mine && e[0] <= cap);
    secs += Math.min(cap, g.secs);
    for (const [, , xg, sog, goal, en] of near(g.shots)) { out.goals += goal; if (!en) { out.sog += sog; out.xg += xg || 0; } }
    out.blocks += near(g.blocks).length; out.turnovers += near(g.turnovers).length;
  }
  for (const k in out) out[k] /= n || 1;
  return { ...out, sog60: secs ? out.sog * n * 3600 / secs : 0 };
}

/** Running xG as line points [[second, total]]: tonight, and the same for past games (added up and divided by how many). */
const climb = (q, end) => { let v = 0; const pts = [[0, 0]]; for (const [at, xg] of q) { v += xg; pts.push([at, v]); } if (end > (pts[pts.length - 1] || [0])[0]) pts.push([end, v]); return pts; };
export const curve = (G, t, five = false) => climb(G.shots.filter((s) => s.team === t && !s.en && (!five || s.st === "5v5")).map((s) => [s.at, s.xg]), G.st.now);
export function pastCurve(games, side, upto) {
  const cap = games.length > 1 ? Math.min(upto, 3600) : Math.min(upto, games[0].secs);
  return climb(games.flatMap((g) => g.shots.filter((s) => s[1] === +((side === "us") === g.home) && !s[5] && s[0] <= cap).map((s) => [s[0], (s[2] || 0) / games.length])).sort((p, q) => p[0] - q[0]), cap);
}

function skaters(G, assists) {
  const row = new Map([...G.who.values()].filter((p) => p.pos !== "G").map((p) => [p.id, { ...p, g: 0, as: 0, sog: 0, xg: 0, xg5: 0, tries: 0, blk: 0 }]));
  const add = (id, k, v = 1) => { const r = row.get(id); if (r) r[k] += v; };
  G.marks.forEach((k) => { add(k.pid, "sog"); if (k.goal) add(k.pid, "g"); });      // a skater keeps his empty-net shots and goals, as in the box score
  assists.forEach((p) => add(p, "as"));
  G.shots.filter((s) => !s.en).forEach((s) => { add(s.pid, "xg", s.xg); add(s.pid, "tries"); if (s.st === "5v5") add(s.pid, "xg5", s.xg); });
  G.blocks.forEach((b) => add(b.pid, "blk"));
  return [...row.values()];
}

/** Shots faced, saves, and goals saved above expected (the xG he faced minus the goals he let in), no empty net. */
function goalies(G) {
  const out = new Map(), at = (id) => { if (!out.has(id)) out.set(id, { ...(G.who.get(id) || { name: "", last: "", team: null }), id, sa: 0, ga: 0, xga: 0, hq: [0, 0] }); return out.get(id); };
  G.marks.filter((k) => !k.en && k.goalie).forEach((k) => { const q = at(k.goalie); q.sa += 1; q.ga += k.goal; });
  G.shots.filter((s) => !s.en && s.goalie).forEach((s) => { const q = at(s.goalie); q.xga += s.xg; if (s.xg >= HQ) { q.hq[1] += 1; q.hq[0] += 1 - s.g; } });
  return [...out.values()].filter((q) => q.team);
}

/** Period by period for one team, with a line for the whole game. five: 5-on-5 only. */
export function byPeriod(G, t, five = false) {
  const of = (p) => {
    const q = G.shots.filter((s) => s.team === t && !s.en && (p == null || s.period === p) && (!five || s.st === "5v5"));
    return { goals: sum(q, (s) => s.g), sog: sum(q, (s) => s.sog), tries: q.length, hq: q.filter((s) => s.xg >= HQ).length, xg: sum(q, (s) => s.xg) };
  };
  return { all: of(null), each: Array.from({ length: G.periods }, (_, i) => of(i + 1)) };
}

/* ---------- lines and pairs, from the NHL's time-on-ice reports (nhl/lookin/lookin.py, same steps) ---------- */
const unescapeHtml = (s) => s.replace(/&(#x[\da-f]+|#\d+|\w+);/gi, (m, c) => (c[0] === "#" ? String.fromCodePoint(c[1].toLowerCase() === "x" ? parseInt(c.slice(2), 16) : +c.slice(1)) : { nbsp: " ", amp: "&", lt: "<", gt: ">", quot: '"', apos: "'" }[c.toLowerCase()] ?? m));
/** lookin.toi_report: {sweater number: [[period, start, end], ...]} */
export function shiftsFrom(html) {
  const words = unescapeHtml(html.replace(/<[^>]+>/g, " ")).replace(/\s+/g, " "), secs = (t) => { const [m, s] = t.split(":"); return +m * 60 + +s; }, out = {};
  for (const part of words.split(/(?= \d+ [A-Z][^\d=/:]{2,40}? Shift # Per)/)) {
    const who = part.match(/^ ?(\d+) [A-Z][^\d=/:]{2,40}? Shift # Per/);
    if (!who) continue;
    const body = part.split("G=Goal P=Penalty").pop().split(" Per SHF AVG")[0];
    out[who[1]] = [...body.matchAll(/\d+ (\d|OT) (\d+:\d\d) \/ \d+:\d\d (\d+:\d\d) \/ \d+:\d\d \d\d:\d\d/g)].map((m) => [m[1] === "OT" ? 4 : +m[1], secs(m[2]), secs(m[3])]);
  }
  return out;
}

const TOGETHER = 90;      // seconds at 5-on-5 before a trio or a pair counts as a line
/** lookin.build: who was on for every second, then each team's lines, pairs and skaters at 5-on-5. reports: {ABBR: shiftsFrom(...)} */
export function lines(G, reports) {
  const { home: h, away: a, who } = G, teams = [a, h];
  const played = G.evs.filter((e) => e.periodType !== "SO"), endP = Math.max(...played.map((e) => e.period)), end = [endP, Math.max(...played.filter((e) => e.period === endP).map((e) => e.sec))];
  const on = {}, ids = {}, dressed = [...who.values()].filter((p) => p.pos !== "G");
  for (const t of teams) {
    ids[t] = dressed.filter((p) => p.team === t && (reports[t] || {})[p.no]?.length).map((p) => p.id);
    on[t] = new Map(ids[t].map((id) => {
      const set = new Set();
      for (const [per, s0, s1] of reports[t][who.get(id).no]) if (per <= end[0]) for (let s = s0 + 1; s <= Math.min(s1, REG); s++) { if (per === end[0] && s > end[1]) break; set.add(per * 10000 + s); }
      return [id, set];
    }));
  }
  const upon = {};      // second -> skaters on, by team
  for (const t of teams) for (const id of ids[t]) for (const k of on[t].get(id)) ((upon[k] = upon[k] || { [a]: [], [h]: [] })[t]).push(id);
  const five = new Set(Object.keys(upon).filter((k) => upon[k][a].length === 5 && upon[k][h].length === 5).map(Number));
  const shots = G.shots.filter((s) => s.five).map((s) => ({ k: s.period * 10000 + s.sec, ...s }));
  const group = (t, pids) => {
    const [first, ...rest] = pids, both = new Set([...on[t].get(first)].filter((k) => rest.every((p) => on[t].get(p).has(k))));
    const v = (own, f) => sum(shots.filter((s) => both.has(s.k) && (s.team === t) === own), f);
    return { players: pids.map((p) => who.get(p)), secs: [...both].filter((k) => five.has(k)).length, xgf: v(true, (s) => s.xg), xga: v(false, (s) => s.xg), gf: v(true, (s) => s.g), ga: v(false, (s) => s.g) };
  };
  const out = {};
  for (const t of teams) {
    const trio = new Map(), pair = new Map(), count = (m, q) => { const k = [...q].sort((x, y) => x - y).join(" "); m.set(k, (m.get(k) || 0) + 1); };
    for (const k of [...five].sort((x, y) => x - y)) {
      const f = upon[k][t].filter((p) => who.get(p).pos !== "D"), d = upon[k][t].filter((p) => who.get(p).pos === "D");
      if (f.length === 3) count(trio, f);
      if (d.length === 2) count(pair, d);
    }
    const pick = (m, n) => { const used = new Set(), got = []; for (const [k, secs] of [...m].sort((x, y) => y[1] - x[1])) { const q = k.split(" ").map(Number); if (secs >= TOGETHER && got.length < n && !q.some((p) => used.has(p))) { got.push(q); q.forEach((p) => used.add(p)); } } return got; };
    out[t] = { secs: five.size, forwards: pick(trio, 4).map((q) => group(t, q)), pairs: pick(pair, 3).map((q) => group(t, q)), skaters: ids[t].map((p) => ({ ...group(t, [p]), total: [...on[t].get(p)].length })) };
  }
  return out;
}
