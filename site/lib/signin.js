// Shared by the private X sign-in page (site/functions/signin/x/). Eric approved it Dec 27 2026 so that a broken X sign-in can be
// repaired from his phone. Nothing here runs unless Cloudflare Access has signed the visitor in, and that is checked here as well,
// so the page stays shut if the site's lock ever comes off.
import nacl from "tweetnacl";
import { blake2b } from "blakejs";

export const REPO = "Eric-DuBose/fineprintsports";
export const ACCOUNT = "FinePrintSports";
export const SCOPES = "tweet.read tweet.write users.read media.write offline.access";
const TEN_MINUTES = 600;
const enc = new TextEncoder();
const NEEDS = ["ACCESS_TEAM", "ACCESS_AUD", "X_CLIENT_ID", "X_CLIENT_SECRET", "GH_TOKEN"];

const b64url = bytes => btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const unb64 = text => Uint8Array.from(atob(text.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));
const readJson = text => JSON.parse(new TextDecoder().decode(unb64(text)));

export function page(title, body, status = 200) {
  return new Response(`<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>${title}</title><style>
body{margin:0;background:#F4EFE6;color:#1A1612;font:18px/1.5 system-ui,sans-serif}main{max-width:34rem;margin:auto;padding:40px 20px}
h1{font-size:30px;line-height:1.15;margin:0 0 16px}button{font:inherit;font-weight:700;min-height:52px;padding:12px 24px;border:0;border-radius:8px;background:#1A1612;color:#F4EFE6}
a{color:inherit}</style></head><body><main><h1>${title}</h1>${body}</main></body></html>`, { status, headers: {
    "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "Referrer-Policy": "same-origin", "X-Frame-Options": "DENY",
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self' https://x.com; frame-ancestors 'none'; base-uri 'none'" } });
}

// The visitor, as signed by Cloudflare Access, or null.
export async function visitor(request, env, now = Date.now()) {
  return NEEDS.some(k => !env[k]) ? null : signedIn(request, env, now);
}

// The same check for pages that don't touch X (site/lib/live.js): it needs only the site's lock, not the X settings.
export async function signedIn(request, env, now = Date.now()) {
  if (!env.ACCESS_TEAM || !env.ACCESS_AUD) return null;
  try {
    const [head, body, sig] = (request.headers.get("Cf-Access-Jwt-Assertion") || "").split(".");
    const { kid, alg } = readJson(head), claims = readJson(body), iss = `https://${env.ACCESS_TEAM}`;
    if (alg !== "RS256" || claims.iss !== iss || ![].concat(claims.aud).includes(env.ACCESS_AUD)) return null;
    if (!claims.email || !(claims.exp * 1000 > now) || claims.nbf * 1000 > now + 60000) return null;
    const { keys } = await (await fetch(`${iss}/cdn-cgi/access/certs`)).json();
    const jwk = keys.find(k => k.kid === kid);
    if (!jwk) return null;
    const algo = { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" };
    const key = await crypto.subtle.importKey("jwk", { kty: jwk.kty, n: jwk.n, e: jwk.e }, algo, false, ["verify"]);
    return await crypto.subtle.verify(algo, key, unb64(sig), enc.encode(`${head}.${body}`)) ? claims.email : null;
  } catch { return null; }
}

export const shut = () => page("This page is private", "<p>Sign in to the site first, then open this page again.</p>", 403);

async function mac(env, text) {
  const key = await crypto.subtle.importKey("raw", enc.encode(`x-signin:${env.X_CLIENT_SECRET}`), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return b64url(await crypto.subtle.sign("HMAC", key, enc.encode(text)));
}

// The state carries its own proof, so no cookie is needed when a phone hands the visitor to the X app and back.
export async function newState(env, now = Date.now()) {
  const base = `${Math.floor(now / 1000)}.${b64url(crypto.getRandomValues(new Uint8Array(16)))}`;
  return `${base}.${await mac(env, `state:${base}`)}`;
}

export async function goodState(env, state, now = Date.now()) {
  const [time, nonce, proof] = (state || "").split("."), age = now / 1000 - Number(time);
  return !!proof && age >= -5 && age < TEN_MINUTES && proof === await mac(env, `state:${time}.${nonce}`);
}

export const verifier = (env, state) => mac(env, `verifier:${state}`);
export const challenge = async v => b64url(await crypto.subtle.digest("SHA-256", enc.encode(v)));

// GitHub takes secrets only in libsodium's sealed box format: a throwaway key, and a nonce hashed from both public keys.
export function seal(text, publicKey) {
  const theirs = unb64(publicKey), mine = nacl.box.keyPair(), both = new Uint8Array(64);
  both.set(mine.publicKey); both.set(theirs, 32);
  const box = nacl.box(enc.encode(text), blake2b(both, undefined, 24), theirs, mine.secretKey), out = new Uint8Array(32 + box.length);
  out.set(mine.publicKey); out.set(box, 32);
  return btoa(String.fromCharCode(...out));
}

// Saves one GitHub secret, three tries. True when GitHub says it is stored.
export async function saveSecret(env, name, value, where = "actions/secrets") {
  const url = `https://api.github.com/repos/${REPO}/${where}`;
  const headers = { Authorization: `Bearer ${env.GH_TOKEN}`, Accept: "application/vnd.github+json", "User-Agent": "fineprint-signin" };
  for (let n = 0; n < 3; n++) {
    try {
      const k = await fetch(`${url}/public-key`, { headers });
      if (k.ok) {
        const { key, key_id } = await k.json();
        const r = await fetch(`${url}/${name}`, { method: "PUT", headers, body: JSON.stringify({ encrypted_value: seal(value, key), key_id }) });
        if (r.ok) return true;
      }
    } catch { /* try again */ }
  }
  return false;
}
