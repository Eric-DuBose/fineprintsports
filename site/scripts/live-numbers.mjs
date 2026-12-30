// The live page's own numbers for a game, from saved feed files, for site/scripts/live_check.py. Same modules the page loads.
//   node site/scripts/live-numbers.mjs model.json pbp.json [home_ice_time.html away_ice_time.html]
import fs from "node:fs";
import { events, load, scored } from "../public/app/nhl-live-model.js";
import { build, totals, lines, shiftsFrom } from "../public/app/nhl-live-game.js";

const [model, pbp, home, away] = process.argv.slice(2), read = (f) => fs.readFileSync(f, "utf8");
const M = load(JSON.parse(read(model))), feed = JSON.parse(read(pbp)), G = build(feed, M);
const out = { status: G.st, score: G.score, official: G.official, teams: Object.fromEntries([G.away, G.home].map((t) => [t, totals(G, t)])), shots: G.shots.map((s) => [s.period, s.sec, s.team, s.xg]),
  inputs: scored(events(feed), M).map((s) => [s.idx, s.xg, s.f]) };
if (home && away) {
  const shifts = { [G.home]: shiftsFrom(read(home)), [G.away]: shiftsFrom(read(away)) }, L = lines(G, shifts);
  const slim = (u) => ({ names: u.players.map((p) => p.last), secs: u.secs, xgf: u.xgf, xga: u.xga, gf: u.gf, ga: u.ga });
  out.shifts = shifts; out.lines = Object.fromEntries(Object.entries(L).map(([t, v]) => [t, { secs: v.secs, forwards: v.forwards.map(slim), pairs: v.pairs.map(slim), skaters: v.skaters.map(slim) }]));
}
console.log(JSON.stringify(out));
