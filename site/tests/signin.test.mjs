// The phone sign-in for X: only Eric gets in, saving is proved first, and only the Fine Print account is ever saved.
import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import nacl from "tweetnacl";
import { blake2b } from "blakejs";
import { newState, goodState, REPO } from "../lib/signin.js";
import { onRequestGet as home } from "../functions/signin/x/index.js";
import { onRequestPost as start } from "../functions/signin/x/start.js";
import { onRequestGet as callback } from "../functions/signin/x/callback.js";

const SITE = "https://fineprintsports.pages.dev", TEAM = "team.cloudflareaccess.com";
const env = { ACCESS_TEAM: TEAM, ACCESS_AUD: "aud1", X_CLIENT_ID: "cid", X_CLIENT_SECRET: "csecret", GH_TOKEN: "ghtoken" };
const algo = { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]) };
const pair = await crypto.subtle.generateKey(algo, true, ["sign", "verify"]), other = await crypto.subtle.generateKey(algo, true, ["sign", "verify"]);
const jwk = { ...await crypto.subtle.exportKey("jwk", pair.publicKey), kid: "k1" };
const box = nacl.box.keyPair(), u = x => Buffer.from(x).toString("base64url");
const soon = () => Math.floor(Date.now() / 1000) + 600;

async function jwt(claims = {}, key = pair.privateKey) {
  const t = `${u(JSON.stringify({ alg: "RS256", kid: "k1" }))}.${u(JSON.stringify({ iss: `https://${TEAM}`, aud: ["aud1"], email: "e@example.com", exp: soon(), ...claims }))}`;
  return `${t}.${u(await crypto.subtle.sign("RSASSA-PKCS1-v1_5", key, Buffer.from(t)))}`;
}
const ask = async (path, token, more = {}) => new Request(SITE + path, { ...more, headers: { "Cf-Access-Jwt-Assertion": token ?? await jwt(), ...more.headers } });

function open(sealed) {
  const b = Buffer.from(sealed, "base64"), pk = b.subarray(0, 32);
  return Buffer.from(nacl.box.open(b.subarray(32), blake2b(Buffer.concat([pk, box.publicKey]), undefined, 24), pk, box.secretKey)).toString();
}

let calls, saved, username, githubOk;
beforeEach(() => { calls = []; saved = {}; username = "FinePrintSports"; githubOk = () => true; });
globalThis.fetch = async (url, o = {}) => {
  url = String(url); calls.push(url);
  if (url === `https://${TEAM}/cdn-cgi/access/certs`) return Response.json({ keys: [jwk] });
  if (url.endsWith("/oauth2/token")) return Response.json({ access_token: "at", refresh_token: "new-refresh" });
  if (url.endsWith("/users/me")) return Response.json({ data: { username } });
  if (url.startsWith(`https://api.github.com/repos/${REPO}/`)) {
    if (!githubOk(url)) return new Response("", { status: 403 });
    if (url.endsWith("/public-key")) return Response.json({ key: Buffer.from(box.publicKey).toString("base64"), key_id: "1" });
    saved[url.split(`${REPO}/`)[1]] = open(JSON.parse(o.body).encrypted_value);
    return new Response(null, { status: 204 });
  }
  throw new Error(`unexpected call to ${url}`);
};
const back = async (more = "&code=c") => callback({ env, request: await ask(`/signin/x/callback?state=${encodeURIComponent(await newState(env))}${more}`) });

test("strangers, forged passes and missing settings are turned away before anything happens", async () => {
  const bad = ["", "a.b.c", await jwt({}, other.privateKey), await jwt({ aud: ["other"] }), await jwt({ iss: "https://evil.example" }), await jwt({ exp: 1 }), await jwt({ email: "" })];
  for (const t of bad) {
    assert.equal((await home({ env, request: await ask("/signin/x", t) })).status, 403);
    assert.equal((await start({ env, request: await ask("/signin/x/start", t, { method: "POST", headers: { Origin: SITE } }) })).status, 403);
    assert.equal((await callback({ env, request: await ask("/signin/x/callback?code=c&state=s", t) })).status, 403);
  }
  assert.equal((await home({ env: { ...env, ACCESS_AUD: "" }, request: await ask("/signin/x") })).status, 403);
  assert.ok(calls.every(c => c.includes("/access/certs")));
});

test("Eric gets the page, and the button sends him to X after a test save", async () => {
  assert.equal((await home({ env, request: await ask("/signin/x") })).status, 200);
  const r = await start({ env, request: await ask("/signin/x/start", undefined, { method: "POST", headers: { Origin: SITE } }) });
  const to = new URL(r.headers.get("Location"));
  assert.equal(r.status, 303); assert.equal(to.origin, "https://x.com");
  assert.equal(to.searchParams.get("redirect_uri"), `${SITE}/signin/x/callback`);
  assert.deepEqual(Object.keys(saved), ["actions/secrets/X_SAVE_CHECK"]);
});

test("another website can't press the button", async () => {
  assert.equal((await start({ env, request: await ask("/signin/x/start", undefined, { method: "POST", headers: { Origin: "https://evil.example" } }) })).status, 403);
});

test("X is never contacted when a test save fails", async () => {
  githubOk = () => false;
  const r = await start({ env, request: await ask("/signin/x/start", undefined, { method: "POST", headers: { Origin: SITE } }) });
  assert.equal(r.status, 502); assert.ok(!r.headers.get("Location"));
});

test("a finished sign-in is saved in both places, and the page never shows it", async () => {
  const r = await back();
  assert.equal(r.status, 200);
  assert.deepEqual(saved, { "environments/social-post/secrets/X_REFRESH_TOKEN_FRESH": "new-refresh", "actions/secrets/X_REFRESH_TOKEN": "new-refresh" });
  assert.ok(!(await r.text()).includes("new-refresh"));
});

test("it still works before the token may write to the environment", async () => {
  githubOk = url => !url.includes("/environments/");
  assert.equal((await back()).status, 200);
  assert.deepEqual(saved, { "actions/secrets/X_REFRESH_TOKEN": "new-refresh" });
});

test("the wrong X account is never saved", async () => {
  username = "SomeoneElse";
  assert.equal((await back()).status, 400); assert.deepEqual(saved, {});
});

test("a cancelled, altered or old sign-in changes nothing", async () => {
  assert.equal((await back("&error=access_denied")).status, 400);
  assert.equal((await callback({ env, request: await ask("/signin/x/callback?code=c&state=1.a.b") })).status, 400);
  assert.equal(await goodState(env, await newState(env, Date.now() - 11 * 60000)), false);
  assert.deepEqual(saved, {}); assert.ok(!calls.some(c => c.includes("api.x.com")));
});
