// The live relay: shut without the site's sign-in, only the exact league addresses, one league call for many viewers, no raw file passed on.
import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { relay, target, SOURCES } from "../lib/live.js";
import { visitor } from "../lib/signin.js";

const SITE = "https://fineprintsports.pages.dev", TEAM = "team.cloudflareaccess.com", env = { ACCESS_TEAM: TEAM, ACCESS_AUD: "aud1" };      // no X settings: the relay doesn't need them
const algo = { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]) };
const pair = await crypto.subtle.generateKey(algo, true, ["sign", "verify"]), other = await crypto.subtle.generateKey(algo, true, ["sign", "verify"]);
const jwk = { ...await crypto.subtle.exportKey("jwk", pair.publicKey), kid: "k1" }, u = (x) => Buffer.from(x).toString("base64url");
async function pass(claims = {}, key = pair.privateKey) {
  const t = `${u(JSON.stringify({ alg: "RS256", kid: "k1" }))}.${u(JSON.stringify({ iss: `https://${TEAM}`, aud: ["aud1"], email: "e@example.com", exp: Math.floor(Date.now() / 1000) + 600, ...claims }))}`;
  return `${t}.${u(await crypto.subtle.sign("RSASSA-PKCS1-v1_5", key, Buffer.from(t)))}`;
}

const play = { eventId: 7, typeDescKey: "goal", timeInPeriod: "01:00", timeRemaining: "19:00", situationCode: "1551", homeTeamDefendingSide: "left", periodDescriptor: { number: 1, periodType: "REG", maxRegulationPeriods: 3 },
  details: { xCoord: 0, yCoord: -4, scoringPlayerId: 9, eventOwnerTeamId: 14, highlightClip: 123, highlightClipSharingUrl: "https://nhl.com/video/1" } };
const feed = { id: 2026020628, gameState: "LIVE", clock: { timeRemaining: "19:00", secondsRemaining: 1140 }, tvBroadcasts: [{ network: "X" }], awayTeam: { id: 18, abbrev: "NSH", score: 0, sog: 0, logo: "https://assets.nhle.com/a.svg" },
  homeTeam: { id: 14, abbrev: "TBL", score: 1, sog: 1, commonName: { default: "Lightning", fr: "x" } }, plays: [play], rosterSpots: [{ playerId: 9, teamId: 14, sweaterNumber: 21, positionCode: "C", headshot: "https://x/y.png", firstName: { default: "Brayden" }, lastName: { default: "Point" } }] };

let league, sent;
beforeEach(() => { league = []; sent = () => Response.json(feed); globalThis.caches = undefined; });
globalThis.fetch = async (url, o = {}) => {
  url = String(url);
  if (url === `https://${TEAM}/cdn-cgi/access/certs`) return Response.json({ keys: [jwk] });
  league.push({ url, o }); return sent(url);
};
const ask = async (path, token, e = env) => {
  const [, , , sport, kind] = new URL(SITE + path).pathname.split("/"), later = [];
  const r = await relay({ env: e, params: { sport, kind }, waitUntil: (p) => later.push(p), request: new Request(SITE + path, { headers: { "Cf-Access-Jwt-Assertion": token ?? await pass() } }) });
  await Promise.all(later); return r;
};
const GAME = "/api/live/nhl/game?id=2026020628";

test("without the site's sign-in nothing is fetched", async () => {
  for (const t of ["", "a.b.c", await pass({}, other.privateKey), await pass({ aud: ["other"] }), await pass({ iss: "https://evil.example" }), await pass({ exp: 1 }), await pass({ email: "" })]) assert.equal((await ask(GAME, t)).status, 403);
  for (const e of [{}, { ACCESS_TEAM: TEAM }, { ACCESS_AUD: "aud1" }]) assert.equal((await ask(GAME, undefined, e)).status, 403);
  assert.deepEqual(league, []);
});

test("the X sign-in page still needs its own settings", async () => {
  const request = new Request(SITE, { headers: { "Cf-Access-Jwt-Assertion": await pass() } });
  assert.equal(await visitor(request, env), null);
  assert.equal(await visitor(request, { ...env, X_CLIENT_ID: "a", X_CLIENT_SECRET: "b", GH_TOKEN: "c" }), "e@example.com");
});

test("only a date, a game number and a side get through, each to one exact league address", async () => {
  const to = (kind, q, sport = "nhl") => target(`${SITE}/api/live/${sport}/${kind}?${q}`, { sport, kind })?.url ?? null;
  assert.equal(to("score", "date=2026-12-29"), "https://api-web.nhle.com/v1/score/2026-12-29");
  assert.equal(to("game", "id=2026020628"), "https://api-web.nhle.com/v1/gamecenter/2026020628/play-by-play");
  assert.equal(to("ice", "id=2026020628&side=H"), "https://www.nhl.com/scores/htmlreports/20262027/TH020628.HTM");
  for (const [k, q, s] of [["score", "date=now"], ["score", "date=2026-12-29/../../x"], ["score", "date=2026-13-01"], ["score", "date=2026-12-29%0a"], ["score", ""], ["game", "id=202602062"], ["game", "id=20260206280"], ["game", "id=2026020628&x=1"],
    ["game", "id=2026020628&id=2026020629"], ["game", "id=2026920628"], ["game", "url=https://evil.example"], ["ice", "id=2026020628"], ["ice", "id=2026020628&side=X"], ["ice", "id=2026020628&side=HH"], ["constructor", "id=1"], ["game", "id=2026020628", "nba"], ["game", "id=2026020628", "__proto__"]])
    assert.equal(to(k, q, s), null, `${k}?${q}`);
  assert.equal((await ask("/api/live/nhl/game?id=1")).status, 400);
  assert.deepEqual(league, []);
});

test("the page gets what it draws and nothing else", async () => {
  const r = await ask(GAME), d = await r.json(), text = JSON.stringify(d);
  assert.equal(r.status, 200); assert.equal(d.plays[0].details.xCoord, 0); assert.equal(d.homeTeam.commonName.default, "Lightning"); assert.equal(d.rosterSpots[0].lastName.default, "Point");
  assert.ok(!/https?:|tvBroadcasts|highlight|eventId/.test(text), text);
  assert.ok(Date.now() - Date.parse(r.headers.get("X-Read-At")) < 5000); assert.match(r.headers.get("Cache-Control"), /no-store/);
  const { url, o } = league[0]; assert.equal(url, SOURCES.nhl.game.url({ id: "2026020628" })); assert.deepEqual(Object.keys(o.headers), ["User-Agent"]); assert.equal(o.redirect, "manual");
});

test("the ice time report comes back as text, so its page can't run on our site", async () => {
  sent = () => new Response("<script>alert(1)</script>", { headers: { "Content-Type": "text/html" } });
  const r = await ask("/api/live/nhl/ice?id=2026020628&side=V");
  assert.match(r.headers.get("Content-Type"), /^text\/plain/); assert.equal(r.headers.get("X-Content-Type-Options"), "nosniff");
});

test("viewers in the same seconds share one league call, and strangers don't get the shared copy", async () => {
  const kept = new Map();
  globalThis.caches = { default: { match: async (k) => kept.get(k.url)?.clone(), put: async (k, r) => { kept.set(k.url, r); } } };
  const a = await ask(GAME), b = await ask(GAME);
  assert.equal(league.length, 1); assert.equal(b.headers.get("X-Copy"), "shared"); assert.equal(await a.text(), await b.text()); assert.equal(a.headers.get("X-Read-At"), b.headers.get("X-Read-At"));
  assert.equal((await ask(GAME, "a.b.c")).status, 403);
});

test("a league outage says so and is never kept", async () => {
  for (const [f, status] of [[() => new Response("", { status: 500 }), 502], [() => new Response("", { status: 404 }), 404], [() => new Response(null, { status: 302, headers: { Location: "https://evil.example" } }), 502], [() => new Response("<html>"), 502], [() => { throw new Error("down"); }, 502]]) {
    sent = f; const r = await ask(GAME); assert.equal(r.status, status); assert.equal(r.headers.get("Cache-Control"), "no-store");
  }
});
