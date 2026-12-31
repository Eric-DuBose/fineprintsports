import { page, shut, visitor } from "../../../lib/signin.js";

export async function onRequestGet({ request, env }) {
  if (!await visitor(request, env)) return shut();
  return page("Fix the X sign-in", `<p>Use this when posts to X have stopped because the sign-in broke. If X is posting normally, you don't need it.</p>
<p>You'll go to X, sign in as Fine Print Sports and tap Authorize. The new sign-in is then saved for the next post.</p>
<form method="post" action="/signin/x/start"><button>Sign in to X</button></form>`);
}
