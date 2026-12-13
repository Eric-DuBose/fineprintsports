# NBA desk — runbook

Not live yet: nothing here posts or runs on a schedule. Draft-and-approve until Eric says otherwise.

## Standings summary (`nba/standings.py`)
Standard NBA standings, no points system. Two conference panels: seed, W-L, PCT, GB, last 10, streak,
NET (points per game minus points allowed) and ±xW (record minus Pythagorean expected wins, exponent 14).
Solid rule under seed 6 (playoff position), dashed rule under seed 10 (play-in position), shaded 11–15.
A season meter and stage label scale the framing with the calendar (Eric's rule: positioning, not verdicts, early on).

```
python3 nba/standings.py --csv nba/data/standings_<D-1>.csv --through <D-1>   # snapshot
python3 nba/standings.py --live                                               # ESPN JSON; untested from the cloud sandbox
```
Writes `out/nba_standings_<D>.png` (2400x3000) and a JSON of the computed table.

Snapshot CSV columns: `team,name,conf,w,l,home,away,div_rec,conf_rec,ppg,opp_ppg,streak,l10`, in the
source's conference order (ESPN/NBA.com list exact ties already broken by NBA tiebreakers; the script keeps that order).

Checks before sharing: league W == L (the script asserts it), W-L matches a second source
(Basketball-Reference), and the streaks agree with the last night's scores.

## Game recap (`nba/recap.py`, prototype; house models in `nba/models.py`)

1. **Data.** GitHub Actions > "NBA data" > Run workflow. `nba/refresh_games.py` pulls every final (box score + play-by-play) from ESPN's public API
   (cdn.nba.com refuses GitHub's runners), runs `nba/parse.py`, and commits the season tables in `nba/data/`
   to the branch it ran on. Pull that branch before rendering.
2. **Validate.** `python nba/models.py` must print "every box score matches its final", then the walk-forward
   pregame accuracy, in-game calibration and the current power ratings.
3. **Copy.** Write `nba/stories/<game_id>.json` (kicker, deck, verdict, post) from `nba/raw/facts/<game_id>.json`.
   Neutral voice, real numbers, no puns. Same rules as the NFL runbook.
4. **Render.** `python nba/recap.py <game_id>` writes `graphics/nba/<date>/NBA Recap AWAY at HOME.png`.
   "overlap px" must be ≤ −4 (negative = space above the footer). Open the PNG and check it.
5. **Approve.** Send to Eric in the Claude chat. Nothing posts until Eric approves a schedule.

Needs: Python 3 with pandas and numpy, Node with Playwright (for the screenshot), fonts Lora and Inter.
See `CONTENT.md` for the formats and `RESEARCH.md` for why.

## Postgame auto-posting (`nba/live.py`, workflow "NBA live recaps")
Approved by Eric on Dec 7 2026: every NBA game's recap posts to X and Bluesky after it ends.
- Every 10 minutes, 2 PM to 3 AM ET, the workflow finds finals (ESPN scoreboard) that tipped off 2h08m to 7h ago
  and have no caption in `graphics/nba/<date>/<id>.json`, adds them to the season tables for that run only,
  renders `nba/recap.py`, has Claude write `nba/stories/<id>.json` (kicker, deck, post; `nba/write_story.py`,
  needs the ANTHROPIC_API_KEY secret, else automatic copy), re-renders and checks it.
- Checks before a post: graphic exists, fits the page, caption fits X, final score in the caption. A failed check
  writes `status: "held: ..."` and nothing posts; fix it and set the status to "auto" to release it.
- One post per run, Game of the Night first within a day. `graphics/posted/nba-<id>.json` stops double posts.
  Posting follows the repo variable POST_MODE (shared with NHL and NFL).
- Game of the Night: `nba/tonight.py` writes `nba/data/gotn_<date>.json` each morning; that recap gets the label
  and its post leads with "Game of the Night".
- Post text: "<Winner> <pts>, <Loser> <pts>", the hook, "The Fine Print ⬇️", then
  #FinePrintSports #NBA plus each team's official slogan hashtag from `nba/ref/hashtags.json` (update it when a team
  changes its tag; a missing team falls back to its nickname). No @mentions: X's automation rules ban automated mentions of
  accounts that haven't opted in.
- Hand-written `nba/stories/<id>.json` always wins over Claude's copy.

## NBA Schedule card (`nba/tonight.py`, model in `nba/predict.py`)
Games sit at the top under a one-line header (title "NBA Schedule", date in the masthead). Featured games get the full card: modeled winner and
projected score as one plain line, notes (season series, streaks, seeding), and seven stat rows with the season number, league rank and last-10
number with a trend arrow. How many are featured follows the NHL card's volume rule: 4 or fewer games all full, 5-7 three, 8-11 two, 12+ one.
Featured = Game of the Night, then the highest-scoring matchups. Everything else is a compact row: both teams' season value, last-10 value and
arrow for net rating, offense, defense and shot quality (real values, no ranks). Checked at 4, 6, 8, 12 and 14 games. No charts, one font (Inter).

Game of the Night is modeled (`gotn_score`): team quality by net-rating rank (40), closeness by projected margin (30), seeding stakes (20),
win streaks (10). The card prints the reason. `nba/data/gotn_<date>.json` still feeds the recap.

`python3 nba/predict.py` runs the walk-forward test (Dec 8 2026, 248 games): winner 65.7%, margin RMSE 13.7, log loss 0.627 (coin flip 0.693),
total-points MAE 14.7 vs 15.1 for the league average. The shot-quality blend (30%) cut margin error about 1%; shot-quality *form* on top of
the ratings did not help out of sample, so it is shown, not added. Injuries use ESPN's report fetched when the card renders
(`nba/data/injuries_<date>.json`); the cost per player is a heuristic (Game Score over replacement), untested for lack of history.
Refit the 30% and the shrink constants as the season grows.

One number per game (`nba/one_number.py`, run by "NBA daily" after the card renders): the season sim's chance for
tonight's games must equal the card's. A slate game missing from `nba/data/schedule.csv` is only a warning. A real
mismatch re-runs the standings once; if it still fails (or the check crashes), the tonight card is held: it is moved to
`graphics/nba/held/nba_tonight_<date>.png`, the standings and the day's data still commit, and the run ends red. To
release it after a look, move the PNG back to `graphics/nba/tonight/` and run "Post NBA daily graphics" (nba-tonight)
by hand. Test the paths with `python nba/review/workflow_replay.py` (nothing in the checkout is written).

## Standings PROJ (season simulation)
`nba/standings.py` calls `nba/season_sim.py`, which needs `nba/data/schedule.csv` (remaining games). The "NBA daily" and
"NBA data" workflows write it with `python nba/schedule.py`. If the standings CSV is newer than the schedule, the sim
stops with "out of step": rerun `python nba/schedule.py --from <today>`. Check the model: `python nba/season_sim.py --validate`.
Each new season: replace `nba/ref/prior_2025_26.csv` with last season's Basketball-Reference NRtg/A and update `PRIOR_CSV`.
