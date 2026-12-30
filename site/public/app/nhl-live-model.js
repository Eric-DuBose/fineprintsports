/* The house xG model (FP-xG) in the browser: the NHL's play-by-play in, one row per unblocked shot out, scored.
   A line-by-line port of nhl/game/fetch_pbp.rows and nhl/game/xg.features, plus the walk through the fitted trees that
   site/scripts/export/nhl_live.py writes to /data/nhl/live/model.json. No page code here, so Node can run it: the tests in
   site/tests/live.test.mjs and tests/test_nhl_live_parity.py hold every shot to Python's number. Change xg.py and this together. */

const SHOTS = new Set(["shot-on-goal", "missed-shot", "goal"]);
const SHOT_TYPES = ["wrist", "snap", "slap", "backhand", "tip-in", "deflected", "wrap-around", "poke", "bat", "between-legs", "cradle"];
const PREV = ["faceoff", "shot-on-goal", "missed-shot", "blocked-shot", "goal", "hit", "giveaway", "takeaway", "other"];
const FLIP = { O: "D", D: "O", N: "N" };
const NONE = NaN;                                                    // a missing number, as pandas has it
const num = (v) => (v === "" || v == null || isNaN(v) ? NONE : +v);
const text = (v) => (v == null ? "" : String(v));
const clip = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);         // a missing value stays missing

/** fetch_pbp.rows: the feed's plays as flat events, in the feed's own order. */
export function events(pbp) {
  const home = pbp.homeTeam.id;
  return (pbp.plays || []).map((p, idx) => {
    const d = p.details || {}, [mm, ss] = (p.timeInPeriod || "0:0").split(":"), period = p.periodDescriptor.number, sec = +mm * 60 + +ss;
    return {
      idx, period, periodType: text(p.periodDescriptor.periodType), sec, at: (period - 1) * 1200 + sec, situation: text(p.situationCode),
      side: text(p.homeTeamDefendingSide), type: text(p.typeDescKey), x: num(d.xCoord), y: num(d.yCoord), zone: text(d.zoneCode), shotType: text(d.shotType),
      team: num(d.eventOwnerTeamId), home: d.eventOwnerTeamId === home,
      p1: d.shootingPlayerId || d.scoringPlayerId || d.winningPlayerId || d.committedByPlayerId || d.hittingPlayerId || d.playerId || null,
      p2: d.assist1PlayerId || d.losingPlayerId || d.drawnByPlayerId || d.hitteePlayerId || d.blockingPlayerId || null,
      p3: d.assist2PlayerId || null, goalie: d.goalieInNetId || null, minutes: num(d.duration), call: text(d.descKey), reason: text(d.reason),
    };
  });
}

/** "1551" to skaters and goalies: away goalie, away skaters, home skaters, home goalie. Null when the feed leaves it out. */
export function strength(situation, home) {
  if (situation === "" || isNaN(situation)) return null;
  const s = String(parseInt(situation, 10)).padStart(4, "0"), [ag, as, hs, hg] = [...s.slice(0, 4)].map(Number);
  return home ? { own: hs, opp: as, emptyNet: ag === 0, ownPulled: hg === 0 } : { own: as, opp: hs, emptyNet: hg === 0, ownPulled: ag === 0 };
}

const median = (a) => { const s = [...a].sort((p, q) => p - q), n = s.length; return n ? (s[(n - 1) >> 1] + s[n >> 1]) / 2 : NONE; };

/** xg.features: every unblocked shot outside the shootout that has a spot on the ice, with the model's inputs under `f`. */
export function shots(evs, { hands, hypot }) {
  let hg = 0, ag = 0;
  const all = evs.map((e, i) => {
    const row = { ...e, own: e.home ? hg : ag, opp: e.home ? ag : hg, prev: i ? evs[i - 1] : null };      // the score before this event
    if (e.type === "goal" && e.periodType !== "SO") { if (e.home) hg += 1; else ag += 1; }
    return row;
  }).filter((e) => SHOTS.has(e.type) && e.periodType !== "SO" && !isNaN(e.x));
  // which way the home team shoots: the feed says, else the middle of that period's shots does
  const xs = {};
  all.forEach((e) => (xs[e.period] = xs[e.period] || []).push(e.home ? e.x : -e.x));
  const mid = Object.fromEntries(Object.entries(xs).map(([p, v]) => [p, median(v)]));
  const out = [];
  for (const e of all) {
    const homeRight = e.side === "left" ? true : e.side === "right" ? false : mid[e.period] > 0;
    const sign = e.home === homeRight ? 1 : -1, s = strength(e.situation, e.home);
    if (!s) continue;
    const depth = (89 * sign - e.x) * sign, lat = e.y * sign, q = e.prev;
    const gap = q ? e.at - q.at : NONE, dt = isNaN(gap) ? 120 : clip(gap, 0, 120), same = q && q.team === e.team ? 1 : 0;
    const far = q ? hypot(e.x - q.x, e.y - q.y) : NONE, prevDist = isNaN(far) ? 100 : far, was = q ? q.type : "";
    const realBlock = was === "blocked-shot" && q.reason !== "teammate-blocked";
    const seenByShooter = q ? (realBlock ? q.team !== e.team : q.team === e.team) : false;      // whose view the zone letter is written from
    const zone = q ? (seenByShooter ? q.zone : FLIP[q.zone]) : "";
    const hand = hands.get(e.p1) || "", side = hand === "L" ? lat : hand === "R" ? -lat : 0, before = PREV.includes(was) ? was : "other";
    const f = {
      dist: hypot(depth, lat), angle: Math.atan2(Math.abs(lat), depth < 0.1 ? 0.1 : depth) * (180 / Math.PI), depth, lat, own_sk: s.own, opp_sk: s.opp,
      empty_net: +s.emptyNet, dt, prev_same: same, prev_dist: prevDist, rebound: +(dt <= 3 && ["shot-on-goal", "missed-shot", "blocked-shot"].includes(was) && same === 1),
      rush: +(dt <= 4 && (zone === "N" || zone === "D")), speed: prevDist / Math.max(dt, 1), period: e.period, score_diff: clip(e.own - e.opp, -3, 3),
      side, off_wing: +(side < -3), hand_L: +(hand === "L"),
    };
    for (const t of SHOT_TYPES) f["st_" + t] = +(e.shotType === t);
    for (const t of PREV) f["pv_" + t] = +(before === t);
    out.push({ ...e, prev: undefined, f, s, goal: +(e.type === "goal"), sog: e.type !== "missed-shot", emptyNet: s.emptyNet });
  }
  return out;
}

/** The model file, ready to run: score(row) is the chance the shot goes in. */
export function load(file) {
  const hands = new Map([...file.hands.L.map((p) => [p, "L"]), ...file.hands.R.map((p) => [p, "R"])]);
  const { trees, features, base } = file, angle = features.indexOf("angle");
  // Browsers and numpy can differ in the last digit of an angle, so one that sits on a threshold still goes left.
  const cuts = file.cuts.map((c, i) => (i === angle ? c.map((v) => v * (1 + 1e-9)) : c));
  // Same for a few distances, which the export lists with numpy's digits.
  const odd = new Map(file.lengths.map(([a, b, v]) => [a * 1000 + b, v]));
  const hypot = (a, b) => { const p = Math.abs(a), q = Math.abs(b); return odd.get(p > q ? p * 1000 + q : q * 1000 + p) ?? Math.sqrt(a * a + b * b); };
  const score = (f) => {
    const x = features.map((k) => f[k]);
    let sum = base;
    for (const t of trees) {
      let i = 0;
      while (t[i] >= 0) { const v = x[t[i]]; i = (isNaN(v) ? t[i + 2] === 1 : v <= cuts[t[i]][t[i + 1]]) ? i + 4 : t[i + 3]; }
      sum += t[i + 1];
    }
    return 1 / (1 + Math.exp(-sum));
  };
  return { hands, hypot, score, about: { made: file.made, through: file.through, shots: file.shots } };
}

/** Every unblocked shot of a game with its xG. */
export const scored = (evs, model) => shots(evs, model).map((r) => ({ ...r, xg: model.score(r.f) }));
