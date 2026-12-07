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
