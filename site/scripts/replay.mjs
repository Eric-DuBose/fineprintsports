/* Replay a finished game as if it were on right now, to look at and test the live game page without the NHL.

     node site/scripts/replay.mjs [PORT]        (after npm run build; needs a saved play-by-play in nhl/game/data/target/)
     /nhl/games/?id=2026020588&live=1&at=2250            37:30 played
     ...&at=2400&as=break     as = pre | live | break | shootout | over | final | postponed | suspended | cancelled | fail | stale
     ...&at=600&speed=60      the clock runs, a minute of hockey a second
     ...&ice=1                stand-in ice time reports with MADE-UP shifts, for checking the layout only

   It serves site/dist and answers /api/live/nhl/... in the relay's shape (the same slimming code), reading the settings from the
   address of the page that asks. cut() is also what the tests use. */
import { createReadStream, existsSync, readFileSync, statSync } from "node:fs";
import { createServer } from "node:http";
import { extname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { SOURCES } from "../lib/live.js";

const SITE = resolve(fileURLToPath(import.meta.url), "../.."), SAVED = join(SITE, "../nhl/game/data/target");
const secs = (t) => { const [m, s] = t.split(":"); return +m * 60 + +s; }, mmss = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
const placed = (p) => (p.periodDescriptor.number - 1) * 1200 + secs(p.timeInPeriod);

/** A finished game's play-by-play as the feed would have had it `at` seconds in. */
export function cut(full, at, as = "live") {
  const p = structuredClone(full), SO = (e) => e.periodDescriptor.periodType === "SO";
  if (as === "final") return p;
  if (as === "over") return { ...p, gameState: "OVER" };
  delete p.gameOutcome;
  if (["pre", "postponed", "cancelled"].includes(as)) {
    p.plays = []; delete p.awayTeam.score; delete p.homeTeam.score; delete p.awayTeam.sog; delete p.homeTeam.sog; delete p.clock; delete p.periodDescriptor;
    return { ...p, gameState: "FUT", gameScheduleState: { pre: "OK", postponed: "PPD", cancelled: "CNCL" }[as] };
  }
  p.plays = p.plays.filter((e) => e.typeDescKey !== "game-end" && (as === "shootout" || (!SO(e) && placed(e) <= at)));
  if (as === "shootout") { const so = p.plays.filter(SO); p.plays = p.plays.filter((e) => !SO(e)).concat(so.slice(0, Math.max(1, so.length - 2))); }   // part way through
  const n = as === "shootout" ? 5 : Math.max(1, Math.ceil(at / 1200)), long = n === 4 ? 300 : 1200;
  p.periodDescriptor = { number: n, periodType: as === "shootout" ? "SO" : n > 3 ? "OT" : "REG", maxRegulationPeriods: 3 };
  const left = as === "break" ? 900 : as === "shootout" ? 0 : Math.max(0, (n - 1) * 1200 + long - at);
  p.clock = { timeRemaining: mmss(left), secondsRemaining: left, running: as === "live", inIntermission: as === "break" };
  for (const t of [p.awayTeam, p.homeTeam]) {
    const mine = p.plays.filter((e) => !SO(e) && e.details?.eventOwnerTeamId === t.id);
    t.score = mine.filter((e) => e.typeDescKey === "goal").length; t.sog = mine.filter((e) => ["goal", "shot-on-goal"].includes(e.typeDescKey)).length;
  }
  return { ...p, gameState: at >= 3300 ? "CRIT" : "LIVE", gameScheduleState: as === "suspended" ? "SUSP" : "OK" };
}

/** Made-up shifts in the ice time report's shape: each trio and pair takes 45 seconds in turn. */
function standIn(p, home, at) {
  const id = (home ? p.homeTeam : p.awayTeam).id, men = p.rosterSpots.filter((r) => r.teamId === id), F = men.filter((r) => "LCR".includes(r.positionCode)), D = men.filter((r) => r.positionCode === "D");
  const one = (r, k, of) => { const rows = []; for (let s = k * 45; s < at; s += 45 * of) { const per = Math.floor(s / 1200), a = s - per * 1200, b = Math.min(a + 45, 1200, at - per * 1200); rows.push(`<td>${rows.length + 1}</td><td>${per > 2 ? "OT" : per + 1}</td><td>${mmss(a)} / ${mmss(1200 - a)}</td><td>${mmss(b)} / ${mmss(1200 - b)}</td><td>${mmss(b - a)}</td>`); }
    return `<td>${r.sweaterNumber} ${r.lastName.default.toUpperCase()}, ${r.firstName.default.toUpperCase()}</td><td>Shift #</td><td>Per</td>${rows.map((x) => `<tr>${x}</tr>`).join("")}<td>Per</td><td>SHF</td><td>AVG</td>`; };
  return `<table>${F.slice(0, 12).map((r, i) => one(r, i % 4, 4)).join("")}${D.slice(0, 6).map((r, i) => one(r, i % 3, 3)).join("")}</table>`;
}

const saved = (id) => JSON.parse(readFileSync(join(SAVED, `${id}_pbp.json`), "utf8"));
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".woff2": "font/woff2", ".xml": "application/xml" };

export function serve(port, root = join(SITE, "dist")) {
  const began = Date.now();
  return createServer((req, res) => {
    const url = new URL(req.url, "http://x"), page = new URL(req.headers.referer || "http://x"), ask = page.searchParams;
    const send = (code, body, type, more = {}) => { res.writeHead(code, { "content-type": type, "cache-control": "no-store", ...more }); res.end(body); };
    if (url.pathname.startsWith("/api/live/nhl/")) {
      const kind = url.pathname.split("/")[4], as = ask.get("as") || "live", speed = +(ask.get("speed") || 0), at = Math.min(3900, Math.round(+(ask.get("at") || 1500) + speed * (Date.now() - began) / 1000));
      if (as === "fail") return send(502, "no answer", "text/plain");
      const read = { "X-Read-At": new Date(Date.now() - (as === "stale" ? 11 * 60e3 : 6e3)).toISOString(), "X-Copy": "new" };
      try {
        if (kind === "score") {      // ?live=ID:SECONDS:AS,ID:SECONDS:AS on the day page
          const games = (ask.get("live") || "").split(",").filter(Boolean).map((x) => { const [id, sec, how] = x.split(":"); return cut(saved(id), +sec, how || "live"); });
          return send(200, JSON.stringify(SOURCES.nhl.score.keep({ games })), "application/json", read);
        }
        const id = url.searchParams.get("id"); if (!/^\d{10}$/.test(id)) return send(400, "no", "text/plain"); const full = saved(id);
        if (kind === "ice") return ask.get("ice") ? send(200, standIn(full, url.searchParams.get("side") === "H", at), "text/plain", read) : send(502, "no report", "text/plain");
        return send(200, JSON.stringify(SOURCES.nhl.game.keep(cut(full, at, as === "stale" ? "live" : as))), "application/json", read);
      } catch (e) { return send(404, String(e.message), "text/plain"); }
    }
    let f = join(root, decodeURIComponent(url.pathname)); if (!f.startsWith(root)) return send(403, "", "text/plain");
    if (existsSync(f) && statSync(f).isDirectory()) f = join(f, "index.html");
    if (!existsSync(f)) return send(404, "not found", "text/plain");
    res.writeHead(200, { "content-type": TYPES[extname(f)] || "application/octet-stream" }); createReadStream(f).pipe(res);
  }).listen(port, "127.0.0.1");
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) { const port = +(process.argv[2] || 8110); serve(port); console.log(`replaying on http://localhost:${port}/nhl/`); }
