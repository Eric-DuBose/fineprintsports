// The phone's replays have to agree with the numbers the site publishes. Run after `npm run pack`: npm test
import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { brier, deserve, drawFrom, replayShots, rng, totals } from "../src/lib/replay.ts";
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
