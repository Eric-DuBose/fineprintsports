import { SCOPES, challenge, newState, page, saveSecret, shut, verifier, visitor } from "../../../lib/signin.js";

export async function onRequestPost({ request, env }) {
  const url = new URL(request.url);
  if (!await visitor(request, env) || request.headers.get("Origin") !== url.origin) return shut();
  // Prove the new sign-in can be saved before asking X for one (Eric, Dec 22 2026).
  if (!await saveSecret(env, "X_SAVE_CHECK", new Date().toISOString()))
    return page("GitHub didn't accept a test save", "<p>Nothing was changed on X. The GitHub token has probably expired or lost its permission to save secrets. Tell Claude in the project and it will walk you through it.</p>", 502);
  const state = await newState(env);
  const to = "https://x.com/i/oauth2/authorize?" + new URLSearchParams({ response_type: "code", client_id: env.X_CLIENT_ID,
    redirect_uri: `${url.origin}/signin/x/callback`, scope: SCOPES, state, code_challenge: await challenge(await verifier(env, state)), code_challenge_method: "S256" });
  return new Response(null, { status: 303, headers: { Location: to, "Cache-Control": "no-store" } });
}
