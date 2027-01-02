# Data sources: what we use, what the terms allow, and what each one is for

Last reviewed Dec 12, 2026 (Rights and Compliance pass, thread "Improve model accuracy with new data sources").
Rule from Eric (Dec 10): free sources only. Every new source gets a terms check here before any code reads it, and a
backtest (log loss, Brier, paired 95% interval) before any model uses it in something we post.

**This repo is public.** Anything committed here is republished to the world. Sources whose terms bar republishing
their files (MoneyPuck, The Odds API, SportsGameOdds) are pulled into `data/external/` (gitignored) and kept as GitHub
Actions artifacts by `.github/workflows/data-pull.yml`, never committed.

## Already in use

| Source | Used for | License / terms | Credit line |
|---|---|---|---|
| NHL public API (api-web.nhle.com) | all NHL play-by-play, lineups, standings | no published license; public endpoints, light use | "Data: NHL" |
| NHL season totals and birth dates since 2005-06 (api-web.nhle.com club-stats and rosters, `nhl/contracts/seasons.csv.gz`) | how players decline and leave the league, for the re-sign model | NHL public API, as above; one pull, light use | "Data: NHL" |
| nflverse (nflverse-data releases, nfldata games.csv) | NFL play-by-play, team stats, schedule, closing spreads, totals and moneylines | CC-BY-4.0 | "Data: nflverse" |
| SportsDataverse / hoopR releases (ESPN box scores and play-by-play) | NBA history, ESPN's posted spread for the market benchmark | repo MIT; underlying data is ESPN's public feed | "Data: ESPN" |

## The ten sources in Rusty Bill's post (Dec 11), one by one

| # | Source | Free? | Terms, in short | Verdict |
|---|---|---|---|---|
| 1 | nflverse | yes | CC-BY-4.0: use freely with credit | **Already our NFL backbone.** Unused pieces worth testing in the monthly refinement: injuries, depth charts, snap counts, Next Gen Stats, FTN charting. |
| 2 | nflreadpy | yes | MIT-style package, same nflverse data | **Skip for now.** It is a loader for the files we already download directly; adding it buys nothing but a dependency. Revisit if we start pulling many nflverse tables. |
| 3 | MoneyPuck (moneypuck.com/data.htm) | yes | "free to use for non-commercial purposes"; credit MoneyPuck.com wherever their data is an input; scraping beyond the listed files is blocked | **Added to the pull (weekly, listed file only, not committed). Backtest only for now.** Using it in a posted number needs credit on the graphic, and once The Fine Print earns money (sponsors, paid Substack) it needs MoneyPuck's written OK. Decision for Eric. |
| 4 | SportsDataverse fastRhockey | yes | MIT package; NHL data comes from the NHL API we already use | **Skip.** Same NHL feed we already pull. The useful idea it points at, more seasons of history for xG training (pre-2021-22), we can get from the NHL API directly; on the refinement backlog. |
| 5 | Natural Stat Trick | site free to browse | no bulk download or published data license; CSV export is a supporter feature; no permission to scrape | **Skip.** No clean way to pull it under its terms, and its xG and scoring chances overlap MoneyPuck and our own xG. |
| 6 | hoopR (college) | yes | MIT package, ESPN data | **Ready if we open a college basketball desk.** We have no college model today. Decision for Eric. |
| 7 | SportsDataverse NCAA MBB | yes | as hoopR | Same as 6. |
| 8 | CollegeBasketballData | free tier (API key, monthly call limit shared with football) | terms page not reviewed yet (it did not load); check before any use | Same as 6; terms check first. |
| 9 | The Odds API | free plan 500 credits a month, current odds only (history is paid) | commercial use in our own site and app is allowed; do not resell or republish the data "as a standalone data product", including as downloadable files; attribution appreciated, not required | **Added to the pull (twice a day, about 150 credits a month), waiting on a free key.** It builds our own closing-line history, which we have none of for the NHL. Not committed (public repo). |
| 10 | SportsGameOdds | limited free tier (may require payment info even on free) | non-sublicensable licence for the subscription term; no data dumps or republishing; benchmarks of the service need written consent | **Skip.** The Odds API covers the same need with plainer terms and no card on file. |

## Rules that follow from this

- Graphics and captions that show a number built on MoneyPuck data say "Data: MoneyPuck.com". Odds-based numbers can
  say "Data: The Odds API" (not required, appreciated).
- Betting lines are a benchmark only (Eric, Dec 12): they never go inside a posted win chance.
- Never post raw betting prices as a feed or table dump. A model number informed by the market is fine.
- Every graphic that shows a betting line carries "Gamble responsibly. 21+." in its footer (Eric, Dec 22 2026): NFL game
  preview, weekly preview, Scorecard and recap, NBA tonight when it prints the ESPN line, and any new one (tests/test_betting_line_note.py). (The Odds API
  suggests 18+; US legal age is 21 in most states.)
- Re-check these terms in every monthly refinement (docs/models/REFINEMENT.md, step 2): free tiers change.

## NHL pregame news (added Dec 12, 2026; docs/whitepapers/review/nhl-injuries.md)

| Source | Used for | Terms, in short | Status |
|---|---|---|---|
| ESPN NHL injury report (site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries) | players listed out, on injured reserve or suspended, for tonight's projected lineup (nhl/game/news.py) | ESPN's public feed, no key; the NBA card has read the same feed for its sport since Dec 9. We commit only who is listed and the status (nhl/game/data/news/), never ESPN's file or comment text | **In use** from Jan 1 2027 (pregame v3.3): players listed out or suspended are taken out of the posted number (Eric, Dec 31 2026) |
| NHL rosters (api-web.nhle.com/v1/roster/{team}/current) | a skater off the roster is taken out of the posted number (v3.4); a player counts "back" (logged only) when he is on it again | NHL public API, as above | In use (same pull) |
| NHL game center boxscore starter flag; ESPN scoreboard probables | confirmed starting goalies | NHL public API; ESPN public feed | ESPN probables **on** from Dec 29 2026 (news.GOALIES_ESPN, pregame v3.2): the "nhl-news-sample" job showed every team listed by the evening before, marked expected, then confirmed. NHL boxscore flag stays off: it is empty until play starts |
| Daily Faceoff starting goalies | confirmed starting goalies | no terms of use page found on the site (Dec 12) | **Skip** until Rights and Compliance clears it |
| NHL shift charts (api.nhle.com/stats/rest/en/shiftcharts) | on-ice players for a skater defensive rating | NHL public API; not yet reviewed | Proposed for the Jan 2 refinement; terms check first |

## Live feeds, shadow week (added Dec 22, 2026; paper: live-game-results.md in project files)

Rights and Compliance verdict, research only (ESPN's own terms page not read). Nothing posts. The raw feed is not stored: artifacts on a public repo are downloadable by any signed-in GitHub user, so only our own measurements (status, clock, score, timing, field-layout hash) are kept.

| Source | Used for | Terms, in short | Status |
|---|---|---|---|
| ESPN site API scoreboard and summary (NBA, NFL, NHL) | measure in-game lag and field stability | undocumented, unlicensed; gray but low risk at one call per league every 2.5 min | **Shadow only, no posting.** Posting live numbers needs a licensed feed or ESPN's written OK. Credit "Data: ESPN" |
| NHL api-web.nhle.com score and gamecenter | same | NHL terms bar unauthorized scraping, unreasonable load and non-commercial-only use; API not mentioned | **Shadow only, no posting.** Posting live once we earn revenue needs NHL permission or a licensed provider. Credit "Data: NHL" |
| cdn.nba.com liveData | live NBA | nba.com terms of use section 9 bars a live or near-live account of games | **Off.** NBA live uses ESPN only |

## NHL contracts and the salary cap (added Dec 23, 2026; Webmaster, for the site's Cap page)

Ask: a Cap page with every team's contracts, a cap sheet, year-by-year space and a roster planner, from free data only.
Terms read on Dec 23, 2026. Nothing below is pulled or committed. The Cap page runs on a clearly labeled sample team
(invented names and numbers, built into `site/public/app/nhl-deep.js`) until Eric picks a source.

| Source | Free? | Terms, in short | Verdict |
|---|---|---|---|
| PuckPedia (puckpedia.com) | site free to browse; "Data API" with a free non-commercial Starter key; commercial use is a custom quote | Terms of Use bar robots, spiders and any automated or manual copying or scraping; use is personal and non-commercial; no reproducing, compiling into a database or republishing; quoting a single player or team is allowed only with credit and not in aggregate; links to the home page only | **No scrape.** The free API key is for non-commercial projects, and a public site with sponsor plans is a commercial product, so the honest path is PuckPedia's commercial licence (paid, needs Eric). |
| CapWages (capwages.com) | site free; API by key | "No Scraping" section bars bots, scrapers, headless browsers and building a dataset from their pages; API data stays theirs and cannot be reposted or redistributed, and no product that competes with CapWages | **No.** Even the API forbids reposting, which is exactly what a Cap page does. |
| Spotrac (spotrac.com) | site free; paid premium | Terms bar systematic extraction with data mining, robots or similar tools, republishing on the internet, putting the material in any database, and any revenue-generating use | **No.** |
| ehlersio/nhl-contracts (GitHub) | free download | data CC0 1.0 (public domain), code MIT. Built from club releases, NHL.com, ESPN, posts on public social feeds and Internet Archive copies of CapFriendly, which closed in July 2024. It states that nothing is read from puckpedia.com, capwages.com or spotrac.com | **Yes, for training the goalie price** (player, years, dollars and dates in `nhl/contracts/goalie_deals.csv`, Dec 27 2026) and for checking our own file. Since Dec 31 2026 also for the pay lines on the private player cards (`nhl/contracts/deals.py`, pulled nightly and never committed). Its CapFriendly rows are second-hand, so the Rights lead should look before any of them shows on the public site. |
| Contract terms in the news (NHL.com, team releases, ESPN, Daily Faceoff, theScore, CBS Sports, Bleacher Report, NBC Sports) | free to read | A deal's years and dollars are reported facts. We keep player, years, dollars and dates for 501 deals in `nhl/contracts/signings.csv` (and refused offers with links in `offers.csv`), collected Dec 25 and 26 2026 from several outlets' signing stories and cross-checked; no wording, grades or tables are copied | **Yes, on player cards made for Eric.** The Rights lead should look again before contract numbers go on the public site. Never fill gaps from PuckPedia, CapWages or Spotrac. |
| NHL.com and the NHL public API | free | Terms bar unauthorized scraping and commercial reuse (see the live feeds table above); the API has no contract or cap-hit endpoint anyway | **No contract data here.** Usable for the league-wide numbers the NHL announces in its own news releases (see next row). |
| NHL and NHLPA news releases (nhl.com/news) | free | facts, quoted with credit | **Use for the ceiling only.** 2026-27 Upper Limit $104.0M, Lower Limit $76.9M, Midpoint $90.4M (NHL release, May 6, 2026). These numbers are facts we can type in with a credit line; the Cap page's sample already uses $104.0M for 2026-27. Club and league releases also state individual contract terms when a deal is signed, but collecting them for 32 teams by hand is a full-time job and still not a complete book. |
| opensport/hockey.db (GitHub) | free | public domain | **No.** Historical schema and stats; no current contracts. |
| Kaggle and other community datasets | free | most are copied from the sites above, so their terms carry over no matter what licence the uploader picked | **No.** A licence on a copy does not clean the source. |

**Recommendation.** There is no free source whose terms allow automated use and republishing of NHL contracts. Two
honest options for Eric:

1. **License it.** Ask PuckPedia (or CapWages) for a quote on a commercial data licence that allows display on our
   site. This costs money and needs Eric's OK before any contact. The Cap page is built to swap in a real
   `cap.json` (schema below) with no page changes.
2. **Keep the page as a tool, not a database.** Leave the sample team, let readers type their own team's contracts into
   the planner, and show only the league numbers the NHL publishes (ceiling, floor). No contract data is stored.

Until one is chosen the page says "Sample data" at the top and every name and number on it is invented.

`cap.json` schema the page reads (`site/public/data/nhl/cap.json`, git-ignored like every data file):
`{seasons: ["2026-27", ...], ceiling: [104000000, ...], source: "credit line", teams: {TEAM: {name, contracts: [{name,
pos, age, hits: [cap hit per season, null after it ends], expiry: "UFA|RFA", clause: "No-move|No-trade|"}]}}}`.
Later seasons in the sample use $113.5M, the top of the NHL projection for 2027-28 as reported by theScore, held flat; it is a placeholder.

## Live numbers on the site (Dec 23, 2026; rebuilt Dec 29, 2026)

Browsers can't read the NHL's feed from our pages, because it sends no `Access-Control-Allow-Origin` header (checked from
GitHub Actions on Dec 23, 2026). So the page asks our own relay (`site/lib/live.js`, a Cloudflare Pages Function), and the
relay asks the NHL. Eric approved a private, NHL-only version on Dec 29, 2026.

| What the relay can fetch | Used for |
|---|---|
| `api-web.nhle.com/v1/score/{date}` | scores on the NHL Today page |
| `api-web.nhle.com/v1/gamecenter/{game id}/play-by-play` | the live game page |
| `www.nhl.com/scores/htmlreports/{season}/T{H or V}{game}.HTM` | ice time, for lines and pairs |

It runs only while a page is open, keeps each answer for 20 seconds so many readers share one call, stores nothing longer, and
answers only visitors Cloudflare Access has signed in, even if the site's lock comes off.

**Opening live numbers to the public is a separate decision for Eric.** The NHL's terms bar unauthorized automated use (live
feeds table above), so before the site is public or earns money, ask the NHL or move to a licensed feed.
