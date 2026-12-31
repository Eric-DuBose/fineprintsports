// The beta section: not found without the site's sign-in, on any address.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { beta } from "../lib/beta.js";

const TEAM = "team.cloudflareaccess.com", env = { ACCESS_TEAM: TEAM, ACCESS_AUD: "aud1" };
const algo = { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]) };
const pair = await crypto.subtle.generateKey(algo, true, ["sign", "verify"]), jwk = { ...await crypto.subtle.exportKey("jwk", pair.publicKey), kid: "k1" };
const u = (x) => Buffer.from(x).toString("base64url");
async function pass(claims = {}) {
  const t = `${u(JSON.stringify({ alg: "RS256", kid: "k1" }))}.${u(JSON.stringify({ iss: `https://${TEAM}`, aud: ["aud1"], email: "e@example.com", exp: Math.floor(Date.now() / 1000) + 600, ...claims }))}`;
  return `${t}.${u(await crypto.subtle.sign("RSASSA-PKCS1-v1_5", pair.privateKey, Buffer.from(t)))}`;
}
globalThis.fetch = async () => Response.json({ keys: [jwk] });
const open = async (host, token, e = env) => {
  let served = false;
  const r = await beta({ env: e, request: new Request(`https://${host}/beta/`, { headers: token ? { "Cf-Access-Jwt-Assertion": token } : {} }), next: async () => { served = true; return new Response("ideas"); } });
  return { status: r.status, served, text: await r.text(), cache: r.headers.get("Cache-Control") };
};

test("no sign-in, a bad one or missing settings: not found, and the page is never read", async () => {
  for (const [h, t, e] of [["www.fineprintsports.com"], ["fineprintsports.pages.dev"], ["www.fineprintsports.com", "a.b.c"], ["www.fineprintsports.com", await pass({ exp: 1 })], ["fineprintsports.pages.dev", await pass(), {}]]) {
    const r = await open(h, t, e); assert.deepEqual([r.status, r.served, r.text], [404, false, "Not found"]);
  }
});
test("a signed-in visitor sees it, and no copy is kept", async () => {
  const r = await open("fineprintsports.pages.dev", await pass()); assert.deepEqual([r.status, r.text, r.cache], [200, "ideas", "private, no-store"]);
});
test("the work itself stays out of this public repo", () => {
  const d = readFileSync(new URL("../src/data/beta.ts", import.meta.url), "utf8");
  for (const [, url] of d.matchAll(/work: "([^"]+)"/g)) assert.match(url, /^https:\/\/claude\.ai\/artifact\//);
});
