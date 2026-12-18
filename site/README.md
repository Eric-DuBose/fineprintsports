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

## /live/: interactive scores and stats (Dec 2026)
`site/public/live/index.html` is a single-page app (day view, NHL and NFL game recaps and previews, team and league
pages). Its data is built fresh every morning by `.github/workflows/site-live.yml`, which runs
`site/scripts/build_live.py` (last two weeks of games plus tonight's NHL previews), builds the site and deploys it to
Cloudflare Pages project `fineprintsports` when the `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` secrets exist.
`site/public/live/data/` and `logos/` are build output and are git-ignored. The Pages address stays behind Cloudflare
Access (Eric's email only) until Eric says go; DNS for fineprintsports.com is the last step.
