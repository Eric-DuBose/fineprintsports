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
