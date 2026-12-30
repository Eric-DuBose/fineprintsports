/* One-off test: do the league feeds answer from Cloudflare's network? Returns our own measurements only (status, time, size, game clock), never the feed. */
export async function onRequestGet({ request }) {
  if (request.headers.get("x-key") !== "__KEY__") return new Response("not found", { status: 404 });
  const d = new URL(request.url).searchParams.get("d");
  const nhl = "https://api-web.nhle.com/v1", ua = { "User-Agent": "Mozilla/5.0 fineprint-stats/0.1" }, out = { colo: request.cf && request.cf.colo, rows: [] };
  const hit = async (name, url, read) => {
    const t = Date.now();
    try {
      const r = await fetch(url, { headers: ua, cf: { cacheTtl: 0 } }), b = await r.text(); let note = null;
      try { note = read ? read(b) : null; } catch (e) { note = "unreadable: " + b.slice(0, 80); }
      out.rows.push({ name, status: r.status, ms: Date.now() - t, kb: Math.round(b.length / 1024), age: r.headers.get("age"), cc: r.headers.get("cache-control"), note });
      return b;
    } catch (e) { out.rows.push({ name, error: String(e), ms: Date.now() - t }); return ""; }
  };
  const s = await hit("NHL scores", `${nhl}/score/${d}`, (b) => JSON.parse(b).games.map((g) => g.gameState).join(","));
  let id = null; try { const g = JSON.parse(s).games; id = (g.find((x) => ["LIVE", "CRIT"].includes(x.gameState)) || g[0]).id; } catch (e) {}
  if (id) {
    const y = +String(id).slice(0, 4), rep = String(id).slice(4);
    await hit("NHL plays", `${nhl}/gamecenter/${id}/play-by-play`, (b) => { const p = JSON.parse(b); return `${id} period ${p.periodDescriptor && p.periodDescriptor.number} left ${p.clock && p.clock.timeRemaining} plays ${p.plays.length}`; });
    await hit("NHL ice time report", `https://www.nhl.com/scores/htmlreports/${y}${y + 1}/TH${rep}.HTM`, (b) => (b.match(/Shift/g) || []).length + " shift words");
  }
  for (const [n, p] of [["ESPN NBA", "basketball/nba"], ["ESPN NFL", "football/nfl"], ["ESPN NHL", "hockey/nhl"]])
    await hit(n, `https://site.api.espn.com/apis/site/v2/sports/${p}/scoreboard`, (b) => JSON.parse(b).events.length + " games");
  return Response.json(out, { headers: { "Cache-Control": "no-store" } });
}
