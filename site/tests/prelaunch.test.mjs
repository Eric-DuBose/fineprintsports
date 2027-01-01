// What the Dec 30 review found before the site opened: things a built page must not carry. Runs on dist/ when there is one.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { test } from "node:test";
import { MODELS, PUBLIC } from "../src/data/models.mjs";

const SITE = path.resolve(import.meta.dirname, ".."), DIST = path.join(SITE, "dist");
const app = (f) => fs.readFileSync(path.join(SITE, "public/app", f), "utf8");
const pages = fs.existsSync(DIST) ? fs.readdirSync(DIST, { recursive: true }).filter((f) => f.endsWith(".html")).map((f) => [f, fs.readFileSync(path.join(DIST, f), "utf8")]) : [];

test("review papers get no page, every other model does", () => {
  for (const [s, list] of Object.entries(MODELS)) assert.deepEqual(PUBLIC[s].map((m) => m.slug), list.filter((m) => m.tier !== "review").map((m) => m.slug));
});
test("built pages: no link to the repo or its owner's name, no broken equation, no approval notes", { skip: !pages.length }, () => {
  for (const [f, html] of pages) for (const bad of [/dubose/i, /katex-error/, /waits for (Eric|your)/i, /claude\/[a-z]+-/, /held for Eric/i, /Model Reviewer/, /whitepapers\/review/, /Errors found in this review/, /prints the wrong sign/, /has a parsing error/, /is not the documented/, /that changes\s+published numbers today/]) assert.ok(!bad.test(html), `${f}: ${bad}`);
});
test("weeks the model was run on afterward are never called picks we made, and ties grade nobody", () => {
  const s = app("nfl.js"); assert.match(s, /source === "backtest"/); assert.match(s, /tie, not graded/); assert.match(s, /isn't graded/);
});
test("one order for ties in the NHL table", () => assert.ok(!/y\.rw - x\.rw\)/.test(app("nhl.js").replace(/const order = .*/, ""))));
test("a team whose season odds are held back shows none of them", () => {
  const s = app("nhl-deep.js"); assert.match(s, /export const HELD = /);
  assert.match(s, /const o = !HELD\[t\] && P && P\.odds\[t\]/); assert.match(s, /const ou = o && !HELD\[u\]/);
  assert.equal((s.match(/\.\.\.P\.teams\]/g) || []).length, 2);   // the league rank and the what-if game picker, which print no odds
});
test("a tying goal in the last seconds changes the win chance at once", async () => {
  const src = app("core.js"), fn = src.slice(src.indexOf("export function stepAtGoals"), src.indexOf("/** Lines over")).replace("export ", "");
  const step = new Function(fn + "return stepAtGoals")();
  const at = (S, t) => S.reduce((b, s) => (s[0] <= t ? s : b), S[0])[1];
  const S = step([[59.75, 0.995], [60, 0.527], [65, 0]], [{ m: 59.97, wp: 0.56 }]);
  assert.equal(at(S, 59.98), 0.56); assert.equal(at(S, 59.9), 0.995); assert.equal(at(S, 61), 0.527);
});
test("the preview says which lineup its number used", () => {
  const src = app("nhl.js"), i = src.indexOf("export const skatersNote"), fn = src.slice(i, src.indexOf("const STR", i)).replace("export ", "");
  const say = new Function("pc", fn + "return skatersNote")((v) => Math.round(100 * v) + "%"), name = () => "Lightning", old = "2026-12-31", now = "2027-01-01";
  assert.match(say({ date: old, lineup_updated: ["TBL"], taken_out: {} }, name), /except for the Lightning, updated/);
  assert.match(say({ date: old, taken_out: {} }, name), /still counted as playing/);
  assert.match(say({ date: now }, name), /still counted as playing/);   // built before the model change
  assert.match(say({ date: now, taken_out: {}, off_roster: {} }, name), /off the roster\.$/);
  assert.match(say({ date: now, taken_out: { TBL: ["A B", "C D"] } }, name), /Listed out or suspended: A B, C D \(Lightning\)\.$/);
  assert.match(say({ date: now, taken_out: {}, off_roster: { TBL: ["E F"] } }, name), /off the roster\. No longer on the roster: E F \(Lightning\)\.$/);
  assert.match(say({ date: now, taken_out: {} }, name, true), /who played/);   // finished games use the real lineups
  assert.match(say({ date: now, home: "VGK", away: "STL", posted_home: 0.5858 }, (t) => t, true), /We posted VGK at 59%\.$/);
  assert.match(say({ date: now, home: "CGY", away: "WPG", posted_home: 0.4976 }, (t) => t, true), /We posted WPG at 50%\.$/);
  assert.match(src, /skatersNote\(P, nm, !!G\)/);
});
test("a finished NHL game is graded only on a number we posted", () => {
  const src = app("nhl-game.js"), i = src.indexOf("export function saidBefore"), fn = src.slice(i, src.indexOf("const ROW", i)).replace("export ", "");
  const f = new Function("pc", "esc", fn + "return saidBefore")((v) => Math.round(100 * v) + "%", (x) => x);
  const say = (G, P, win) => f(G, P, win, (t) => `the ${t}`, () => "#000").replace(/<[^>]+>/g, "");
  const G = { home: "Flames", away: "Jets", pre_home: 0.4976, posted_home: 0.4976 }, P = { sim: { home_win: 0.5065 } };
  assert.equal(say(G, P, "Flames"), "We posted the Jets at 50%. The Flames won. A 50% pick loses about 50 times in 100.");
  assert.equal(say({ ...G, posted_home: 0.63 }, P, "Flames"), "We posted the Flames at 63%. The Flames won, so the pick landed. The win chance chart on this page starts from a different model number, the Jets at 50%.");
  assert.equal(say({ home: "Blue Jackets", away: "Capitals", pre_home: 0.485, posted_home: 0.4848 }, P, "Capitals"), "We posted the Capitals at 52%. The Capitals won, so the pick landed.");   // same number, rounded
  for (const q of [P, null]) assert.doesNotMatch(say({ ...G, posted_home: undefined }, q, "Flames"), /landed|loses/);
});
