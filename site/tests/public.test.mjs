// What the public address must leave out: live league numbers and the sample salary cap page.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const read = (f) => readFileSync(new URL(f, import.meta.url), "utf8");

test("live numbers show only at the private address", () => {
  const rule = read("../public/app/nhl.js").match(/const LIVE_ON = (\/.*\/)\.test\(location\.hostname\);/)[1];
  const on = (host) => new RegExp(rule.slice(1, -1)).test(host);
  for (const h of ["fineprintsports.pages.dev", "81b42423.fineprintsports.pages.dev", "localhost", "127.0.0.1"]) assert.ok(on(h), h);
  for (const h of ["www.fineprintsports.com", "fineprintsports.com", "fineprintsports.pages.dev.example.com", "notfineprintsports.pages.dev"]) assert.ok(!on(h), h);
});

test("the sample salary cap page is not built", () => {
  assert.doesNotMatch(read("../src/data/sports.ts"), /deep: \[[^\]]*"cap"/);
});

test("NBA previews read past meetings in the order the export writes them", () => {
  assert.match(read("../public/app/nba.js"), /h2h\.map\(\(\[d, home, away, hs, as\]\)/);
});
