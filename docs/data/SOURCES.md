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
| ESPN NHL injury report (site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries) | players listed out, on injured reserve or suspended, for tonight's projected lineup (nhl/game/news.py) | ESPN's public feed, no key; the NBA card has read the same feed for its sport since Dec 9. We commit only who is listed and the status (nhl/game/data/news/), never ESPN's file or comment text | **In use, shadow only**: the news-aware win chance is logged, not posted, until Eric decides. Credit "Data: ESPN" if it is ever posted |
| NHL rosters (api-web.nhle.com/v1/roster/{team}/current) | a player counts "back" only when he is on the NHL roster again | NHL public API, as above | In use (same pull) |
| NHL game center boxscore starter flag; ESPN scoreboard probables | confirmed starting goalies | NHL public API; ESPN public feed | **Off** (news.GOALIES_NHL, GOALIES_ESPN) until the model-review "nhl-news-sample" job shows the format before puck drop |
| Daily Faceoff starting goalies | confirmed starting goalies | no terms of use page found on the site (Dec 12) | **Skip** until Rights and Compliance clears it |
| NHL shift charts (api.nhle.com/stats/rest/en/shiftcharts) | on-ice players for a skater defensive rating | NHL public API; not yet reviewed | Proposed for the Jan 2 refinement; terms check first |

## Live feeds, shadow week (added Dec 22, 2026; paper: live-game-results.md in project files)

Rights and Compliance verdict, research only (ESPN's own terms page not read). Nothing posts. The raw feed is not stored: artifacts on a public repo are downloadable by any signed-in GitHub user, so only our own measurements (status, clock, score, timing, field-layout hash) are kept.

| Source | Used for | Terms, in short | Status |
|---|---|---|---|
| ESPN site API scoreboard and summary (NBA, NFL, NHL) | measure in-game lag and field stability | undocumented, unlicensed; gray but low risk at one call per league every 2.5 min | **Shadow only, no posting.** Posting live numbers needs a licensed feed or ESPN's written OK. Credit "Data: ESPN" |
| NHL api-web.nhle.com score and gamecenter | same | NHL terms bar unauthorized scraping, unreasonable load and non-commercial-only use; API not mentioned | **Shadow only, no posting.** Posting live once we earn revenue needs NHL permission or a licensed provider. Credit "Data: NHL" |
| cdn.nba.com liveData | live NBA | nba.com terms of use section 9 bars a live or near-live account of games | **Off.** NBA live uses ESPN only |
