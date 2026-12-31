// The live game page's numbers: the browser's xG against Python's, and the game cut at different moments.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { SOURCES } from "../lib/live.js";
import { events, load, scored } from "../public/app/nhl-live-model.js";
import { build, byPeriod, curve, past, pastCurve, status, totals } from "../public/app/nhl-live-game.js";
import { cut } from "../scripts/replay.mjs";

const F = JSON.parse(readFileSync(new URL("./fixtures/nhl-live.json", import.meta.url))), M = load(F.model);
const game = (id) => JSON.parse(readFileSync(new URL(`../../nhl/game/data/target/${id}_pbp.json`, import.meta.url)));
const at = (p, sec, as) => build(SOURCES.nhl.game.keep(cut(p, sec, as)), M);      // through the relay's trimming, as the page gets it

/** Stored rows back into the feed's shape. */
const feed = () => {
  const r = F.rows.map((v) => Object.fromEntries(F.cols.map((c, i) => [c, v[i]]))), n = (v) => (v == null ? undefined : +v);
  return { homeTeam: { id: +r[0].home_id }, awayTeam: { id: +r[0].away_id }, plays: r.map((e) => ({
    periodDescriptor: { number: +e.period, periodType: e.period_type }, timeInPeriod: `${Math.floor(e.sec / 60)}:${e.sec % 60}`, situationCode: e.situation ?? undefined, homeTeamDefendingSide: e.home_def_side ?? undefined, typeDescKey: e.type,
    details: { xCoord: n(e.x), yCoord: n(e.y), zoneCode: e.zone ?? undefined, shotType: e.shot_type ?? undefined, eventOwnerTeamId: n(e.team_id), shootingPlayerId: n(e.p1), reason: e.reason ?? undefined } })) };
};

test("every shot in the stored game gets Python's xG", () => {
  const got = scored(events(feed()), M);
  assert.deepEqual(got.map((s) => s.idx), F.want.map(([i]) => i));
  got.forEach((s, i) => assert.ok(Math.abs(s.xg - F.want[i][1]) < 1e-6, `shot ${s.idx}: ${s.xg} against ${F.want[i][1]}`));
  assert.ok(got.length > 50);
});

test("each state of a game is read from the feed", () => {
  const p = game(2026020611);      // went to a shootout
  const seen = Object.fromEntries([["pre", 0], ["live", 1500], ["break", 2400], ["shootout", 3900], ["over", 0], ["final", 0], ["postponed", 0], ["suspended", 900]].map(([as, s]) => [as, status(cut(p, s, as), events(cut(p, s, as)))]));
  assert.deepEqual(Object.values(seen).map((s) => s.state), ["pre", "live", "break", "shootout", "final", "final", "off", "off"]);
  assert.equal(seen.live.text, "15:00 left in the 2nd");
  assert.equal(seen.break.text, "End of the 2nd"); assert.equal(seen.break.now, 2400);
  assert.equal(seen.over.settled, false); assert.equal(seen.final.settled, true); assert.equal(seen.final.text, "Final (shootout)");
  assert.equal(status(cut(p, 3700)).text, "3:20 left in overtime");
});

test("a game cut at any moment adds up, and never counts what hasn't happened", () => {
  const p = game(2026020611), full = at(p, 0, "final");
  let was = 0;
  for (const sec of [0, 1, 700, 1200, 1201, 2399, 3599, 3650, 3900]) {
    const G = at(p, sec);
    for (const t of [G.home, G.away]) {
      const T = totals(G, t), P = byPeriod(G, t);
      assert.ok(Math.abs(T.xg - P.all.xg) < 1e-9); assert.ok(Math.abs(curve(G, t).at(-1)[1] - T.xg) < 1e-9);
      assert.equal(T.goals, G.score[t]); assert.ok(T.sog <= G.official[t]);
      const F2 = totals(full, t, sec); assert.ok(Math.abs(F2.xg - T.xg) < 1e-9 && F2.sog === T.sog && F2.blocks === T.blocks && F2.turnovers === T.turnovers, `${t} at ${sec}`);
    }
    assert.ok(G.shots.length >= was); was = G.shots.length;
  }
  assert.equal(full.shootout.length > 0, true);
});

test("the average of the last games is read at the same point in each", () => {
  const one = { home: true, shots: [[100, 1, 0.1, 1, 0, 0], [500, 0, 0.2, 1, 1, 0], [3500, 1, 0.9, 1, 1, 1]], blocks: [[50, 1]], turnovers: [[60, 0]] };
  const two = { home: false, shots: [[100, 1, 0.3, 1, 0, 0], [900, 0, 0.4, 0, 0, 0]], blocks: [], turnovers: [] };
  const us = past([one, two], "us", 600), them = past([one, two], "them", 600);
  assert.ok(Math.abs(us.xg - 0.05) < 1e-9); assert.ok(Math.abs(them.xg - 0.25) < 1e-9); assert.equal(us.sog, 0.5); assert.equal(them.goals, 0.5); assert.equal(us.blocks, 0.5);
  assert.equal(past([one], "us", 3600).sog, 1);      // the empty-net shot is left out, its goal counts
  assert.equal(past([one], "us", 3600).goals, 1);
  assert.ok(Math.abs(pastCurve([one, two], "us", 1000).at(-1)[1] - 0.25) < 1e-9);
});
