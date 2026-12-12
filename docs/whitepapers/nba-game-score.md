# Hollinger Game Score

Model 19 in the registry. Code: `nba/models.py` (`game_score`), used by `nba/recap.py` (player table, "The fine print"
note), `nba/standings.py` (`player_week`, the players of the night or week and their distribution strip) and
`nba/predict.py` (`player_values`, the injury cost). Review: December 9, 2026. Review scripts:
`nba/review/box_checks.py`, `gamescore_check.py`, `injury_check.py`.

## Summary
Game Score is John Hollinger's one-number summary of a box-score line. The house function matches the published formula
exactly on all 7,561 player lines this season, and the box scores it reads are internally consistent. As a measure it is
fairly stable (a player's average over his odd games correlates 0.823 with his average over his even games) and it
tracks the scoreboard better than points alone (single-game correlation with plus-minus 0.296 against 0.204). Its use
as a player's value in the injury cost holds up: on 2025-26, a missing regular's Game Score value moved his team's margin
by 0.232 points per unit, against the 0.22 the card assumes. No errors were found in the formula or its use.

## What it feeds
- Standings graphic: the best individual games of last night (the week on Sundays), ranked by Game Score, with a strip
  showing where each game sits in the season's distribution and notes for the season's top scoring game and triple-doubles.
- Recap: the "Game Score" comparison in "The fine print" note under the rotation table, and the facts file.
- Tonight card: each injured player's value (model 14). In version 3 (Dec 12, 2026, proposed) the value is Game Score
  per 48 minutes alone (`nba/availability.py`, `GS_COEF` 0.393 points per 48 per point of Game Score per 48); a half
  lineup plus-minus was tested and tied it on unseen games.

## Data
Player box scores (`nba/data/player_box.csv`, ESPN): minutes, points, field goals and free throws made and attempted,
offensive and defensive rebounds, assists, steals, blocks, fouls, turnovers. DNP lines are excluded.

## The model
$$\mathrm{GmSc} = PTS + 0.4\,FGM - 0.7\,FGA - 0.4\,(FTA - FTM) + 0.7\,ORB + 0.3\,DRB + STL + 0.7\,AST + 0.7\,BLK - 0.4\,PF - TOV .$$

### Why these choices
This is Hollinger's formula as listed in Basketball-Reference's glossary. It is on the same scale as points (this season's
median player game is 6.7, one in ten is above 18.6, and players with 20 or more minutes have a median of 10.9), so readers can follow it without a key. Its weights are
Hollinger's judgment, not a fit; we use it because it is widely known and simple to check, and we do not present it as a
measure of defense.

## Assumptions
Every box-score event has the same value in every game situation; defense shows up only through steals, blocks and
defensive rebounds.

## Validation
Formula: an independent implementation of the published formula gives the same value as `models.game_score` on all 7,561
player lines (largest difference 0.0). Worked example: 30 points on 11-20 shooting, 6-8 free throws, 2 offensive and 8
defensive rebounds, 2 steals, 5 assists, 1 block, 3 fouls and 3 turnovers gives 25.4 (`box_checks.py`).

Distribution this season: median 6.7, 90th percentile 18.6, 99th percentile 31.0, season high 55.2; the season's tenth-best
game is 40.4.

Stability and relevance (`gamescore_check.py`, 209 players with 10+ games and 20+ minutes a game): odd-game against
even-game average Game Score correlates 0.823 (points: 0.889). Across 7,557 player games, single-game Game Score correlates
0.296 with the player's plus-minus, points 0.204.

As a value for missing players (model 14 paper, `injury_check.py`), the card's formula
$\max(0, \overline{GS} - 5)\min(1, \overline{MIN}/32)$ moves the team's margin by 0.232 points per unit (standard error
0.031) on 1,128 games of 2025-26, and adding it improves the forecasts (Brier 0.2048 to 0.2000).

## Sanity checks
Points equal $2\,FGM + 3PM + FTM$ and rebounds equal offensive plus defensive on all 7,561 lines; player totals equal team
totals in all 684 team-games (`box_checks.py`). The triple-double note counts categories with 10 or more, as it should.

## Errors found in this review
None in the formula or its inputs.
- Cosmetic: the standings strip's x axis stops at 56 (`nba/standings.py` `gs_curve`), and the season high is already
  55.2; a bigger game would sit on the edge of the strip. Open.
- Cosmetic: the season-rank note and the percentile use every game on file, so rerunning an old graphic later compares it
  with games played after it. Open.

## Limitations
Game Score ignores defense beyond steals and blocks, ignores who the points came against, and gives an assist 0.7 points
whatever shot it set up. It is a summary of a box line and should be read that way.

## Improvements tested and proposed
None needed for the published uses. For the injury value, an on/off or lineup-based value from the play-by-play stints
(`models.stints`) could capture defense; not tested.

## How to reproduce
```
python nba/review/box_checks.py
python nba/review/gamescore_check.py
python -I nba/review/fetch_history.py && python nba/review/injury_check.py
```

## Version history
- 1.0 (Dec 2026): first version, written in the December 9 model review.
