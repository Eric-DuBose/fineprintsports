// The phone's replays have to agree with the numbers the site publishes. Run after `npm run pack`: npm test
import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { brier, deserve, drawFrom, replayShots, rng, totals } from "../src/lib/replay.ts";
import * as play from "../src/lib/play.ts";
import { prepare, run } from "../../site/public/app/nhl-sim.js";
const load = createRequire(import.meta.url), data = (f) => load(`../src/data/${f}.json`);
const real = data("core").games?.length > 0, skip = real ? false : "no data packed";   // the public checks run on empty data
const near = (a, b, tol, msg) => assert.ok(Math.abs(a - b) <= tol, `${msg}: ${a.toFixed(4)} against ${b.toFixed(4)}`);

test("goal totals add to one and average the expected goals", () => {
  const x = [0.4, 0.1, 0.05, 0.22], p = totals(x);
  near(p.reduce((s, v) => s + v, 0), 1, 1e-9, "sum"); near(p.reduce((s, v, i) => s + v * i, 0), 0.77, 1e-9, "mean");
});
test("Brier scoring", () => { near(brier(0.8, true), 0.04, 1e-9, "win"); near(brier(0.8, false), 0.64, 1e-9, "loss"); });
test("the hockey replay settles at its exact number", () => {
  const home = [0.3, 0.2, 0.1, 0.08], away = [0.25, 0.05, 0.4], r = rng(7), shots = [...home.map((xg) => ({ xg, home: true })), ...away.map((xg) => ({ xg, home: false }))];
  let w = 0; const n = 40000; for (let i = 0; i < n; i++) if (replayShots(shots, 0.526, r).homeWon) w++;
  near(w / n, deserve(home, away, 0.526), 0.01, "win share");
});
test("every NHL game page: exact replay close to the published deserve to win", { skip }, () => {
  const G = Object.values(data("nhl_games")); let worst = 0;
  for (const g of G) {
    const xs = (t) => g.shots.filter((s) => s.team === t && s.st !== "EN").map((s) => s.xg);
    const d = Math.abs(deserve(xs(g.home), xs(g.away), g.grid.ot_home) - g.dtw_home); worst = Math.max(worst, d);
    assert.ok(d < 0.08, `${g.away} at ${g.home}: off by ${d.toFixed(3)}`);
  }
  console.log(`NHL replay: ${G.length} games, largest gap ${(100 * worst).toFixed(1)} points`);
});
test("every NFL game page: dealt margins agree with the published deserve to win", { skip }, (t) => {
  let worst = 0, n = 0;
  for (const g of Object.values(data("nfl_games"))) {
    const m = g.dtw.marg, tot = m.reduce((s, x) => s + x[1], 0), p = m.reduce((s, [k, v]) => s + (k > 0 ? v : k === 0 ? v / 2 : 0), 0) / tot, pub = g.win === g.home ? g.DW : 1 - g.DW, d = Math.abs(p - pub);
    n++; worst = Math.max(worst, d);
  }
  t.diagnostic(`${n} games, largest gap ${(100 * worst).toFixed(1)} points`);
  assert.ok(worst < 0.02);
});
test("previews: the score grid gives the published win chance", { skip }, () => {
  for (const v of Object.values(data("previews").nhl)) {
    const tot = v.grid.reduce((s, x) => s + x[2], 0);
    near(tot, 1, 0.015, "grid sum"); near(v.grid.reduce((s, [h, a, p]) => s + (h > a ? p : 0), 0) / tot, v.sim.home_win, 0.01, `${v.away} at ${v.home}`);
  }
});
test("drawFrom follows its weights", () => { const r = rng(3); let a = 0; for (let i = 0; i < 20000; i++) if (drawFrom([["a", 3], ["b", 1]], r) === "a") a++; near(a / 20000, 0.75, 0.012, "share"); });
test("season machine: same playoff odds as the published run", { skip }, () => {
  const P = data("season"), out = run(prepare(P), new Map(), { n: 3000, seed: 1000 });
  for (const t of P.teams) near(out[t].playoffs, P.odds[t].playoffs, 0.045, t);
});

// ---------- the Play tab
const night = (d, ids) => ({ d, g: [["AAA", "BBB"]], o: { AAA: 1, BBB: 2, CCC: 3, DDD: 4 }, p: ids.map((i) => [i, `P${i}`, "AAA", "BBB", 0, i % 3 ? "F" : "D", 10 - i / 10, i, 0]) });
test("fantasy: a used player is gone until Monday", () => {
  assert.equal(play.weekOf("2026-12-06"), "2026-11-30"); assert.equal(play.weekOf("2026-12-07"), "2026-12-07");
  const L = { "2026-12-01": [1, 2], "2026-12-06": [3], "2026-12-07": [4] };
  assert.deepEqual([...play.spent(L, "2026-12-06").keys()], [1, 2]); assert.equal(play.spent(L, "2026-12-07").size, 0);
});
test("fantasy: our picker fields four and two and never repeats inside a week", () => {
  const ids = Array.from({ length: 40 }, (_, i) => i + 1), N = ["2026-12-01", "2026-12-02", "2026-12-07"].map((d) => night(d, ids)), H = play.houseLineups(N);
  for (const n of N) assert.ok(play.full(n, H[n.d]));
  assert.equal(new Set([...H["2026-12-01"], ...H["2026-12-02"]]).size, 12); assert.deepEqual(H["2026-12-01"], H["2026-12-07"]);
});
test("fantasy: matchup reads from either end", () => { const n = night("2026-12-01", [1]); assert.deepEqual(["AAA", "BBB", "CCC", "DDD", "ZZZ"].map((t) => play.matchup(n, t)), ["easiest", "2nd easiest", "2nd toughest", "toughest", ""]); });
test("model builder: recovers the weights that made the games", () => {
  const r = rng(11), rows = Array.from({ length: 6000 }, () => { const a = (r() - 0.5) * 4, b = (r() - 0.5) * 4, c = (r() - 0.5) * 4, p = play.chance(0.2 + 0.6 * a + 0.3 * b); return [r() < p ? 1 : 0, Math.round(p * 1000), a * 100, b * 100, c * 100]; });
  const w = play.bestWeights(rows, [true, true, true]); assert.equal(w[0], 5); near(w[1], 2.5, 0.6, "second stat"); assert.ok(w[2] < 0.5);
  const f = play.calibrate(rows, w), g = play.grade(rows, w, f); near(f.a, 0.2, 0.08, "home ice"); near(g.miss, g.houseMiss, 0.002, "miss"); assert.equal(play.verdict(g), "close");
  const h = play.calibrate(rows, [0, 0, 0]); near(play.chance(h.a), rows.reduce((s, x) => s + x[0], 0) / rows.length, 1e-9, "home team only");
});
const PL = data("play"), hasPlay = PL.fantasy.nights.length > 0;
test("play data: full slates, and our model graded as published", { skip: hasPlay ? false : "no data packed" }, (t) => {
  for (const n of PL.fantasy.nights) { assert.ok(n.p.filter((p) => p[5] === "F").length >= 12 && n.p.every((p) => p[7] >= 0)); assert.ok(play.full(n, play.houseLineups(PL.fantasy.nights)[n.d])); }
  const M = PL.model, rows = M.practice.flatMap((s) => M.seasons[s]), w = play.bestWeights(rows, M.stats.map(() => true)), f = play.calibrate(rows, w), g = play.grade(M.seasons[M.exam], w, f);
  assert.ok(rows.every((r) => r.length === M.stats.length + 2 && r.every(Number.isFinite)));
  t.diagnostic(`exam season, all ten stats: miss ${g.miss.toFixed(4)}, ours ${g.houseMiss.toFixed(4)}`); assert.ok(g.miss < 0.25 && g.houseMiss < 0.25);
});
