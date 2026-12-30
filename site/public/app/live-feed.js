/* Follows a game in progress through our own relay (site/lib/live.js). Any sport can use it: give it a way to read and a way to draw.
   It reads only while the page is on screen, keeps the last good numbers when a read fails, and stops when told the game is over. */

/** One read. Resolves to { body, at }: the text, and the moment the league's copy was read. */
export async function read(sport, kind, ask) {
  const r = await fetch(`/api/live/${sport}/${kind}?${new URLSearchParams(ask)}`, { cache: "no-store", redirect: "error", signal: AbortSignal.timeout(12000) });
  if (!r.ok) throw Object.assign(new Error(`live ${kind}: ${r.status}`), { status: r.status });
  return { body: await r.text(), at: new Date(r.headers.get("X-Read-At") || Date.now()) };
}

/** Calls step() now and again after the number of milliseconds it returns, for as long as it returns one. A hidden page waits;
    coming back to it reads at once if a read is due. Returns { now, stop }. */
export function follow(step) {
  let timer = null, due = 0, busy = false, done = false;
  const run = async () => {
    clearTimeout(timer); timer = null;
    if (busy || done) return;
    busy = true;
    let ms; try { ms = await step(); } finally { busy = false; }
    if (!(ms > 0)) return stop();
    due = Date.now() + ms; plan();
  };
  const plan = () => { clearTimeout(timer); timer = document.hidden || done ? null : setTimeout(run, Math.max(0, due - Date.now())); };
  const seen = () => (busy ? null : plan());
  const stop = () => { done = true; clearTimeout(timer); document.removeEventListener("visibilitychange", seen); };
  document.addEventListener("visibilitychange", seen);
  run();
  return { now: run, stop };
}
