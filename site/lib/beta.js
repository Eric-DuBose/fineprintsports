// The beta section (/beta/) holds ideas that aren't released. It opens only for a visitor Cloudflare Access has signed in, checked here
// on every request, so it stays shut on any public address and if the site's lock ever comes off. Everyone else gets "not found".
// This repo is public: the page lists an idea and links to a private page for the work itself. Never commit the work here.
import { signedIn } from "./signin.js";

export async function beta({ request, env, next }, now = Date.now()) {
  if (!await signedIn(request, env, now)) return new Response("Not found", { status: 404, headers: { "Cache-Control": "no-store", "X-Robots-Tag": "noindex" } });
  const page = await next(), out = new Response(page.body, page);
  out.headers.set("Cache-Control", "private, no-store"); out.headers.set("X-Robots-Tag", "noindex");
  return out;
}
