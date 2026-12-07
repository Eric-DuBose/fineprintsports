# NBA content spec: Tip Sheet, Fine Print recap, nightly Box Score Truth
*Draft for Eric's sign-off. Nothing here posts; schedules need Eric's OK.*

Every graphic: 1200x1500 at 2x, Press Box house style (DESIGN.md), The Fine Print masthead with the basketball
lens at the top, X and Bluesky handles at the top, page filled edge to edge, dark legible text, "Data: ESPN / NBA.com"
plus "Models: The Fine Print" in the footer. No league or team logos.

## 1. Tip Sheet (pregame, one graphic per slate, ~4:30 PM ET)
The NBA version of the NHL tonight preview. One row per game, most interesting game first.
| Column | What | Source |
|---|---|---|
| Matchup | Away @ Home, records, last-10 | box scores |
| Fine Print % | House pregame win probability for each side | `models.py` power rating + home court + rest |
| Edge | The one Four Factor where the gap between offense and opposing defense is biggest ("PHX offense: 3PT rate, 2nd; MEM defense allows 4th most") | Analyst |
| Stakes | Play-in line, seed gap, season series | standings |
| Watch | Watchability 0-100: how close (pregame %), how good (sum of ratings), how much is at stake | house |
Game of the Night gets a highlighted top row with one sentence of copy (Reporter).

## 2. Fine Print recap (postgame, one graphic per featured game)
Iterate on ONE game until Eric signs off (NBA desk rule), then decide how many games a night.
- **Kicker + headline**: the score, and the one-line story ("Won the glass, lost the game").
- **Win probability river**: house in-game WP across 48 minutes, biggest swing marked and labeled.
- **Fine Print Margin**: actual margin vs. the margin with normal 3PT and FT shooting.
  "Won by 9. Shot-luck margin: +2." That is the "deserved?" verdict.
- **Where it was won**: Four Factors converted to points, one bar each (shooting, turnovers, offensive boards, free throws).
- **Player of the game**: highest win probability added (WPA), with Game Score and line; runner-up from the other side.
- **The fine print**: 2-3 callouts from the Analyst: rarity ("3rd 20-point comeback this season"), run of the night (e.g. a 14-0 run),
  a milestone.

## 3. Box Score Truth (nightly slate, one graphic, ~1 AM or the next morning)
One row per game: final, a small WP sparkline, actual margin vs Fine Print Margin, and a flag when the
winner was outplayed on expected shooting ("LUCKY" / "ROBBED"). Cheapest format: one post a night covers every game,
like the NHL 3-2-1 recap.

## 4. NBA standings (separate thread)
Built in its own thread; no 3-2-1 equivalent. Our twist, if Eric wants one: a "Fine Print table" ranked by
garbage-time-filtered net rating next to the real standings, so readers see who is better or worse than their record.

## House models (Statistician, `nba/models.py`)
| Model | Method | Validation before going public |
|---|---|---|
| Possessions, Four Factors | Oliver's formulas from box totals; garbage time removed for ratings (CTG rule: 4th quarter, lead ≥ 25 under 12:00, ≥ 20 under 9:00, ≥ 10 under 3:00) | match ESPN/NBA team totals |
| Power rating | Ridge regression of per-100 margin on team offense/defense + home court, recency-weighted | out-of-sample margin error |
| Pregame % | Logistic on rating gap + home + rest (back-to-back) | Brier score and log-loss each week, printed in the footer |
| In-game WP | Logistic on score margin, time left, possession, pregame %; scale grows as time runs out | calibration plot by bucket |
| WPA | WP change credited to the shooter / turnover committer / rebounder on each play | sums to the final result |
| Fine Print Margin | Each 3PA worth league 3P% × 3, each FT worth the shooter's season FT%; 2s kept as is | — |
| Game Score | Hollinger's formula from the box score | matches Basketball-Reference |

## Cadence (proposal, needs Eric's OK)
- Draft-and-approve like NFL: drafts to `graphics/nba/<date>/`, Eric approves in the Claude chat before anything posts.
- Start with one Fine Print recap a night (Game of the Night) plus Box Score Truth; add Tip Sheet once the pregame model has two weeks of tracked accuracy.
- Tags: #FinePrintSports #NBA plus both teams' tags.
