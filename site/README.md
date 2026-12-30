# fineprintsports.com

The Fine Print's website. Astro, fully static: every page is built from this repo, so the site is always
exactly what the desks have published. **Not deployed yet**, and the domain isn't pointed anywhere.
Owners: Webmaster (`.claude/agents/webmaster.md`) and Web Designer (`.claude/agents/web-designer.md`).

## How content gets on the site (no extra step for the desks)
| Desk output (already committed by the daily runs) | Where it shows up |
|---|---|
| `graphics/standings/nhl_321_<date>.png` + `graphics/captions/<date>.json` | Home lead, `/nhl/`, `/g/nhl-standings-<date>/` |
| `graphics/tonight/tonight_<date>.png` | `/nhl/`, `/g/nhl-tonight-<date>/` |
| `graphics/nfl/<date>/<game_id>.json` + PNG | `/nfl/`, `/g/nfl-<game-id>/` |
| `graphics/posted/*.json` (written by `social/post.py`) | Turns a graphic on, and adds the "on X / on Bluesky" links |
| `site/src/content/posts/*.md` | `/posts/<file-name>/` (written stories, optional video) |

A graphic appears only once it has been posted. Drafts (for example NFL recaps waiting for approval) never
reach the public build. The caption's first sentence becomes the headline and the rest the summary; alt text
comes from the same caption file.

`scripts/sync.mjs` does all of that before each build and writes web-sized images (WebP 1200 px and 560 px
thumbnails, plus the original PNG for "Full size").

## Run it
```
cd site
npm install
npm run dev                                              # http://localhost:4321, drafts shown
PREVIEW_DRAFTS=1 PREVIEW_SLOTS=1 npm run build && npm run preview   # preview incl. drafts + ad slots
npm run build && npm run check                           # the public build + broken-link check
```

## Common changes
- **Open a new sport desk:** set its `status` to `"live"` in `src/data/sports.ts`, and teach `scripts/sync.mjs`
  where its graphics live.
- **Write a story:** add `src/content/posts/<slug>.md` with `title`, `dek`, `date`, `sport`, optional `graphic`
  (a feed id) and `video` (YouTube link). `draft: true` keeps it off the public site.
- **Handles, email, credits, newsletter, ads:** `src/data/site.ts`. Newsletter and ads stay off until Eric
  approves a provider; set `newsletter.action` or `ads.enabled` then.
- **Logo:** the lens marks in `public/brand/` are exported from `brand.py`. After a logo change, run
  `python3 site/scripts/brand_svgs.py`.

## Built in
Sport hubs with filters, a page per graphic (share to X / Bluesky, copy link, full-size download, tap to zoom,
newer/older), archive, stories with video embeds, RSS (`/rss.xml`), sitemap, Open Graph cards that show the
graphic itself when a link is shared, alt text everywhere, phone-first layout, fixed-size ad/sponsor slots.

## Going live (needs Eric's approval first)
Any static host works. The likely pick is Cloudflare Pages or Netlify (free tier, build from this repo on every
push to main, so a new graphic is live a minute after the desk commits it). Steps when approved: connect the
host to the repo with build command `cd site && npm ci && npm run build` and output `site/dist`, then point
fineprintsports.com's DNS at it. `.github/workflows/site.yml` already builds and link-checks every change.

## Sport sections (Dec 2026)
Every live sport has the same sections, built from house data each morning:

| URL | What it shows |
|---|---|
| `/<sport>/` | Today (NFL: this week): every game with the modeled winner, results and links |
| `/<sport>/previews/` | One page per upcoming game (`?id=`): picks, matchups by league rank, the score grid, injuries |
| `/<sport>/games/` | Day or week list; one page per final (`?id=`): win-chance chart, shots or plays, players, rarity |
| `/<sport>/teams/` | Every team (`?t=`): season numbers with rank and recent trend, rating over time, game log, schedule |
| `/<sport>/standings/` | Standings with projections or odds, the race, record against the play, rank over time |
| `/<sport>/models/` | That sport's model documentation (see below) |
| `/<sport>/graphics/` | The posted graphics feed (what the home page and archive used before) |

The Astro pages (`src/pages/[sport]/`, layout `src/layouts/Sport.astro`) are shells: each renders `<div id="app">` and
loads `public/app/main.js`, which imports `public/app/<sport>.js` and draws the view from JSON in
`public/data/<sport>/`. Shared charts and helpers are in `public/app/core.js` (win-chance chart, lines, rank bumps,
scatter, radar, distribution strips, sortable tables, sparklines); styles in `src/styles/app.css`. No chart library
and no CDN: everything ships from this repo. Charts follow the house rules (no bar, pie, ring or donut charts; one
font; stats carry the number, the league rank and the recent trend).

**Data.** `scripts/build_live.py` writes `public/data/` and `public/logos/` (both git-ignored, never committed):

| Sport | Season to date | Game pages | Previews |
|---|---|---|---|
| NHL | teams, standings (official and 3-2-1), days | last 14 days (`--days`) | each morning of the last 7 days plus today (`--preview-days`) |
| NFL | teams, ranks, standings and odds by week | every week with results (`--nfl-weeks N` keeps the last N) | every game of the next week |
| NBA | teams, standings with the season simulation | every final (`--nba-days N` keeps the last N days) | tonight |

Exporters: `site/prototype/export_*.py` (game pages and previews) and `site/scripts/export/<sport>_season.py`
(season files), all reading only what the desks already commit. Outside data such as MoneyPuck or the Odds API is
never read or written here.

**NFL game pages** are the approved recap graphic, panel by panel, with a deeper layer behind each one.
`site/scripts/export/nfl_recap.py` reads the finished recap out of `nfl/recap.py` and adds the page's data (`page` in each game
file); `public/app/nfl-game.js` draws it. Posted games keep their posted numbers. Games through Week 15 show the possession
replay they were posted with, later games the play replay. A game the exporter cannot reshape keeps the older layout.

**Live NHL games.** `/nhl/games/?id=` follows a game while it is on and becomes the finished page after the next morning's build.
Nothing runs unless a page is open. The parts:

| File | Job |
|---|---|
| `lib/live.js`, `functions/api/live/` | the relay: three exact NHL addresses, signed-in visitors only, 20-second copies |
| `public/app/live-feed.js` | reads on a timer, waits while the page is hidden, stops after the final; works for any sport |
| `public/app/nhl-live-model.js` | `nhl/game/xg.py` in the browser; `tests/test_nhl_live_parity.py` holds every shot to Python's number |
| `public/app/nhl-live-game.js` | the game's state, totals, periods, skaters, goalies and lines from the feed |
| `public/app/nhl-live.js` | the page |
| `scripts/export/nhl_live.py` | the morning's model, each team's last five games and the color pairs |

See it without the NHL: `npm run build`, then `node scripts/replay.mjs`, which replays a saved game at any second and in any state
(the options are at the top of the file). Check it after a night of games: run the workflow "Live page check". `&live=1` on a
finished game's address shows the live page's version of it. `LIVE_ON` in `public/app/nhl.js` turns all of it off. To add a
league, give `lib/live.js` its addresses and write that league's page; what we learn is in `docs/site/LIVE-TAKEAWAYS.md`.

**Models.** `src/data/models.mjs` lists every model per sport in four tiers (core models, game details, standings,
reviews) with the paper it renders from `docs/whitepapers/` and where it appears on the site. Each sport's overview
(how the numbers fit together, notation, how we test) is `src/content/model-guides/<sport>.md`. A model page shows the
short version (`src/content/methods/`) and then the full paper. Old `/methods/<id>/` links redirect to the new pages.

**Daily build.** `.github/workflows/site-live.yml` runs `build_live.py`, builds the site and deploys to Cloudflare
Pages project `fineprintsports` only when the `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` secrets exist and
`SITE_DEPLOY` is on. The Pages address stays behind Cloudflare Access (Eric's email only) until Eric says go; DNS for
fineprintsports.com is the last step. `/live/` now only redirects old links to the sport sections.

## Fixing the X sign-in from a phone (`/signin/x`)
A private page for the day X posting stops because the sign-in broke. It does what `social/x_auth.py` does on Eric's Mac, which
still works as the second way. Code: `functions/signin/x/` and `lib/signin.js`. Tests: `npm test`.

- Only someone Cloudflare Access has let in can use it. The page checks that pass itself, so it stays shut if the site's lock comes off.
- It proves GitHub will accept a save before it sends anyone to X, and it saves only the Fine Print account's sign-in.
- `site-live.yml` copies its settings from the GitHub secrets to Cloudflare on every deploy, so a changed key needs no extra step.
- The X app needs this callback address: `https://fineprintsports.pages.dev/signin/x/callback`. Change it when the site moves to its own domain.
- X charges about a cent for the account check at the end.
