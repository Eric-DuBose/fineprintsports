// The live relay: a page that is open during a game asks this for the league's current numbers, because the league's own servers
// don't let another site's page read them. It runs only when a page asks, so nothing runs when no page is open.
//
// It is not an open proxy. Each entry below is one exact league address with one checked value in it, and any other request is
// refused before anything is fetched. It also stays shut unless Cloudflare Access has signed the visitor in, even if the site's lock
// comes off: showing live league numbers to the public is Eric's decision (docs/data/SOURCES.md).
//
// Adding a league: add its entry, with a pattern for every value and a `keep` that sends the page only what it draws.
import { signedIn } from "./signin.js";

const KEEP_SECONDS = 20;      // the league's own copy changes about this often, and every viewer in that time shares one call
const pick = (o, keys) => { const r = {}; for (const k of keys) if (o && o[k] !== undefined) r[k] = o[k]; return r; };
const word = (o) => o && { default: o.default };
const team = (t = {}) => ({ ...pick(t, ["id", "abbrev", "score", "sog"]), commonName: word(t.commonName || t.name), placeName: word(t.placeName) });
const STATE = ["id", "season", "gameType", "gameDate", "startTimeUTC", "gameState", "gameScheduleState", "periodDescriptor", "clock", "gameOutcome"];

export const SOURCES = {
  nhl: {
    score: {
      ask: { date: /^20\d\d-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$/ },
      url: ({ date }) => `https://api-web.nhle.com/v1/score/${date}`,
      keep: (d) => ({ games: (d.games || []).map((g) => ({ ...pick(g, STATE), awayTeam: team(g.awayTeam), homeTeam: team(g.homeTeam) })) }),
    },
    game: {
      ask: { id: /^20\d\d0[123]\d{4}$/ },
      url: ({ id }) => `https://api-web.nhle.com/v1/gamecenter/${id}/play-by-play`,
      keep: (d) => ({
        ...pick(d, STATE), venue: word(d.venue), awayTeam: team(d.awayTeam), homeTeam: team(d.homeTeam),
        plays: (d.plays || []).map((p) => ({
          ...pick(p, ["timeInPeriod", "situationCode", "homeTeamDefendingSide", "typeDescKey"]), periodDescriptor: pick(p.periodDescriptor, ["number", "periodType"]),
          details: pick(p.details, ["xCoord", "yCoord", "zoneCode", "shotType", "eventOwnerTeamId", "shootingPlayerId", "scoringPlayerId", "winningPlayerId", "committedByPlayerId", "hittingPlayerId",
            "playerId", "assist1PlayerId", "assist2PlayerId", "losingPlayerId", "drawnByPlayerId", "hitteePlayerId", "blockingPlayerId", "goalieInNetId", "duration", "descKey", "reason"]),
        })),
        rosterSpots: (d.rosterSpots || []).map((r) => ({ ...pick(r, ["teamId", "playerId", "sweaterNumber", "positionCode"]), firstName: word(r.firstName), lastName: word(r.lastName) })),
      }),
    },
    ice: {      // the official time-on-ice report, an HTML page: passed on as plain text and read in the browser
      ask: { id: /^20\d\d0[123]\d{4}$/, side: /^[HV]$/ },
      url: ({ id, side }) => `https://www.nhl.com/scores/htmlreports/${id.slice(0, 4)}${+id.slice(0, 4) + 1}/T${side}${id.slice(4)}.HTM`,
    },
  },
};

const HEAD = { "X-Content-Type-Options": "nosniff", "X-Robots-Tag": "noindex", "Referrer-Policy": "same-origin" };
const no = (status, why) => Response.json({ error: why }, { status, headers: { ...HEAD, "Cache-Control": "no-store" } });

/** The checked address for a request, or null. Unknown, repeated or missing values are all refused. */
export function target(url, { sport, kind } = {}) {
  const src = Object.hasOwn(SOURCES, sport) && Object.hasOwn(SOURCES[sport], kind) && SOURCES[sport][kind];
  if (!src) return null;
  const q = [...new URL(url).searchParams], names = Object.keys(src.ask);
  if (q.length !== names.length || !names.every((n) => q.filter(([k, v]) => k === n && src.ask[n].test(v)).length === 1)) return null;
  return { src, url: src.url(Object.fromEntries(q)) };
}

export async function relay({ request, env, params, waitUntil }, now = Date.now()) {
  if (!await signedIn(request, env, now)) return no(403, "Sign in to the site first.");
  const t = target(request.url, params);
  if (!t) return no(400, "Not a game or a date this page can ask for.");
  const cache = globalThis.caches?.default, key = new Request(`${new URL(request.url).origin}/api/live/copy/${encodeURIComponent(t.url)}`);
  const kept = await cache?.match(key).catch(() => null);
  if (kept) return answer(kept.body, kept.headers, "shared");
  let up;
  try {
    up = await fetch(t.url, { headers: { "User-Agent": "Mozilla/5.0 (compatible; stats-page/1.0)" }, redirect: "manual", signal: AbortSignal.timeout(8000), cf: { cacheEverything: true, cacheTtlByStatus: { "200-299": KEEP_SECONDS, "300-599": -1 } } });
  } catch { return no(502, "The league's feed didn't answer."); }
  if (!up.ok) return no(up.status === 404 ? 404 : 502, `The league's feed answered ${up.status}.`);
  // when the league's copy was read: now, less the time Cloudflare has been holding it
  const read = new Date(now - 1000 * (Number(up.headers.get("Age")) || 0)).toISOString();
  let body;
  try { body = t.src.keep ? JSON.stringify(t.src.keep(await up.json())) : await up.text(); } catch { return no(502, "The league's feed sent something this page can't read."); }
  const headers = { "Content-Type": t.src.keep ? "application/json; charset=utf-8" : "text/plain; charset=utf-8", "X-Read-At": read };
  if (cache) waitUntil?.(cache.put(key, new Response(body, { headers: { ...headers, "Cache-Control": `public, max-age=${KEEP_SECONDS}` } })).catch(() => {}));
  return answer(body, new Headers(headers), "new");
}

const answer = (body, from, copy) => new Response(body, { headers: { ...HEAD, "Content-Type": from.get("Content-Type"), "X-Read-At": from.get("X-Read-At"), "X-Copy": copy, "Cache-Control": "private, no-store" } });
