import { ACCOUNT, goodState, page, saveSecret, shut, verifier, visitor } from "../../../lib/signin.js";

const again = '<p><a href="/signin/x">Start again</a></p>';

export async function onRequestGet({ request, env }) {
  if (!await visitor(request, env)) return shut();
  const url = new URL(request.url), code = url.searchParams.get("code"), state = url.searchParams.get("state");
  if (!await goodState(env, state)) return page("That sign-in ran out of time", `<p>Nothing was changed.</p>${again}`, 400);
  if (!code) return page("X didn't finish the sign-in", `<p>You may have tapped Cancel. Nothing was changed.</p>${again}`, 400);

  const r = await fetch("https://api.x.com/2/oauth2/token", { method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded", Authorization: `Basic ${btoa(`${env.X_CLIENT_ID}:${env.X_CLIENT_SECRET}`)}` },
    body: new URLSearchParams({ grant_type: "authorization_code", code, redirect_uri: `${url.origin}/signin/x/callback`, code_verifier: await verifier(env, state) }) });
  const token = r.ok ? await r.json() : {};
  if (!token.refresh_token) return page("X turned down the sign-in", `<p>X allows 30 seconds to finish, so this can happen on a slow connection. Nothing was saved. X answered ${r.status}.</p>${again}`, 502);

  const me = await fetch("https://api.x.com/2/users/me", { headers: { Authorization: `Bearer ${token.access_token}` } });
  const name = me.ok ? (await me.json()).data?.username : "";
  if ((name || "").toLowerCase() !== ACCOUNT.toLowerCase())
    return page("That isn't the Fine Print account", `<p>Nothing was saved, so posts can't go to the wrong account. Switch X to Fine Print Sports, then try again.</p>${again}`, 400);

  // The environment copy is the one a waiting job reads first; the repository copy is the fallback (social/save_x_token.sh).
  const fresh = await saveSecret(env, "X_REFRESH_TOKEN_FRESH", token.refresh_token, "environments/social-post/secrets");
  if (!await saveSecret(env, "X_REFRESH_TOKEN", token.refresh_token) && !fresh)
    return page("Signed in, but not saved", `<p>GitHub didn't accept the save, so X posts are still stopped. Try once more. If it happens again, tell Claude in the project.</p>${again}`, 502);
  return page("X is signed in", "<p>The new sign-in is saved, and the next post will use it. Tell Claude in the project if a post was missed, so it can be sent.</p>");
}
