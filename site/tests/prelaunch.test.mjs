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
  for (const [f, html] of pages) for (const bad of [/dubose/i, /katex-error/, /waits for (Eric|your)/i, /claude\/[a-z]+-/, /held for Eric/i]) assert.ok(!bad.test(html), `${f}: ${bad}`);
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
