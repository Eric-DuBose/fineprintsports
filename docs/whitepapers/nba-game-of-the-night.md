# Game of the Night score

Model 21 in the registry. Code: `nba/tonight.py` (`gotn_score`, lines 275-300; `scenarios`, lines 78-88; the pick and the
`nba/data/gotn_<date>.json` file, lines 476-482), read by `nba/live.py` (`gotn`, line 90) and `nba/recap.py` (line 357).
Review: December 9, 2026. Review script: `nba/review/gotn_rarity_check.py`.

## Summary
Each morning the tonight card scores every game from 0 to 100 and names the highest one Game of the Night; that game's
recap later gets the "Game of the Night" kicker and is posted first. The score adds team quality (40 points), the projected
margin (30), seeding stakes (20) and win streaks (10). The arithmetic is correct and the reason printed on the card matches
the terms that produced the score. Rebuilt for every night of this season with three or more games (37 nights, 282 games),
the score had no measurable relation to how close the games finished (Spearman correlation with closeness 0.014, with
the shared rating since Dec 9) or to late drama (0.051). The pick finished within five points on 27.0% of nights against
24.5% for all games, a gap that 37
nights cannot separate from chance. The score is an editorial ranking of the best matchup on paper, and the card and
posts should describe it that way.

## What it feeds
The order and size of games on the tonight card (the pick is shown first and in full), the "Why it's the pick" line, the
`gotn_<date>.json` file, and through it the recap kicker and posting order in `nba/live.py`.

## Data
Standings and win streaks from finals before the date, the tonight card's prediction (model 14) for the projected margin,
each team's net-rating rank from `predict.profile`, and an exhaustive enumeration of tonight's results for the seeding
terms. The review rebuilds all of these as they were known each morning; injuries are left out of the projection, which
matches what was published (findings 3).

## The model
With $n$ teams, $r_A$ and $r_H$ the two teams' net-rating ranks counted from 0, $\hat m$ the projected margin, and
$\mathcal{S}^{\pm}_t$ the set of seeds team $t$ can hold after a win or a loss tonight:

$$Q = 40\left(1 - \frac{r_A + r_H}{2(n-1)}\right), \qquad C = 30\max\left(0, 1 - \frac{|\hat m|}{10}\right),$$

$$
\text{swing} = \sum_{t \in \{A,H\}} \left(\max \mathcal{S}^-_t - \min \mathcal{S}^+_t\right), \qquad
\text{lines} = \#\{(t, \ell) : \ell \in \{1, 6, 10\},\ \min \mathcal{S}^+_t \le \ell < \max \mathcal{S}^-_t\},
$$

$$S = \min(20,\ 1.5\min(\text{swing}, 6) + 4\,\text{lines}), \qquad F = \min(10,\ 5\cdot\#\{\text{teams on a win streak of 4+}\}),$$

and the score is $Q + C + S + F$. The seed sets come from playing out all $2^k$ win-loss combinations of tonight's $k$
games against the current standings.

### Why these choices
Viewers prefer games between good teams with an uncertain outcome; the outcome-uncertainty idea goes back to Rottenberg
(1956) and is a standard input in studies of sports attendance and television audiences. The weights are house judgment and
were not fitted to any outcome. Seeding lines at 1, 6 and 10 are where NBA standings change what a team plays for (top seed,
automatic playoff place, play-in).

## Assumptions
A projected close game is more likely to finish close; seeding movement and streaks make a game more interesting to a
casual fan; net-rating rank measures quality early in the season.

## Validation
Walk-forward from October 27 (`gotn_rarity_check.py`): each night's standings, ranks, prediction and scenarios use only
games before that date, and the production `gotn_score` ranks the night's games.

| Measure | Pick | All games | n |
|---|---|---|---|
| Mean final margin (points) | 12.65 | 12.28 | 37 picks, 282 games |
| Finished within 5 points | 27.0% | 24.5% | 37, 282 |
| Mean late-drama swing | 0.674 | 0.673 | 37, 282 |

| Rank correlation over all 282 games | Spearman | p |
|---|---|---|
| Score vs closeness of final (−\|margin\|) | 0.014 | 0.818 |
| Score vs late drama | 0.051 | 0.392 |
| Projected closeness vs actual closeness | 0.043 | 0.472 |

Rerun on December 9 after the card moved to the shared rating and priced injuries (model 14); before, the three
correlations were -0.002, 0.022 and 0.033, and the picks finished within 5 points 29.7% of the time.

The last row is the root cause: the projected margin carries almost no information about how close a game will finish.
The card's margin forecasts this season miss by 14.04 points root mean square (model 13 paper). Against an error that
size, a projected margin of a few points says little about the final margin, and the rank correlation shows it.

## Sanity checks
Every score lies between 0 and 100. The "why" text reads the same quantities as the score (for example "two top-5 teams by
net rating" requires both ranks under 5 with ranks counted from 0). The seeding scenarios are exhaustive, so a "seeding
lines in play" claim is true by construction. Ties go to the first game in the list, which is stable but arbitrary.

## Errors found in this review
- The projected margin used for closeness comes from the card's prediction, so it inherits the card's errors: injuries
  read as zero (findings 3), the back-to-back flag missing on most days (findings 9) and the early-season home-court
  problem (findings 15). Could change the pick. The back-to-back flag was fixed Dec 9; injuries by name and the
  home-court prior are held for Eric.
- On opening night, before any team has played, `predict.predict` raises a KeyError for the first game (checked in this
  review for October 21, Heat against Timberwolves), so no score can be computed from the card's prediction. If the margin
  were ever NaN instead, `max(0.0, 1 - nan/10)` returns 0 in Python and the closeness term would drop out without a
  warning. Could stop the card. Fixed Dec 9 for the prediction: with no games yet it uses last season's league pace and
  offense and puts a team without games at the league average, so every opening-night game gets a margin (0, a 50%
  chance) and a score; checked for October 20 and 21. The rest of the card on opening night (standings file, stat
  tables) was not tested. The home-court prior proposed in findings 15 is held for Eric.
- The pick is written to `nba/data/gotn_<date>.json` by team code, and `nba/recap.py:357-360` and `nba/live.py:90-95`
  each map codes with their own table; a team missing from either table would never match. No mismatch found this
  season. Cosmetic. Open.
- No other errors in the formula.

## Limitations
The score cannot predict an exciting finish, and the review found no evidence that it does. Net-rating rank is noisy in
October. The streak term rewards four-game streaks regardless of opponent. With 37 nights the comparison between the pick
and the field has wide uncertainty: a difference of a few percentage points in close finishes is not detectable.

## Improvements tested and proposed
- Tested: whether the projection identifies close finishes (Spearman 0.043, p 0.472 with the shared rating). It does not, so improving the margin
  model will not make the pick better at finding close games.
- Proposed: describe the pick on the card as the best matchup on paper and keep "projected toss-up" wording only when the
  projected margin is under 2 points; consider moving weight from closeness to quality and stakes, which are at least true
  descriptions of the game before tip-off. Any reweighting is an editorial choice for Eric.

## How to reproduce
```
python -I nba/review/fetch_history.py
python nba/review/gotn_rarity_check.py      # writes /tmp/nba-review/gotn_rarity_check.json; does not touch nba/data/
```

## References
Rottenberg, S. (1956). The baseball players' labor market. Journal of Political Economy, 64(3), 242-258.

## Version history
- 1.0 (Dec 2026): first version, written in the December 9 model review.
- 1.1 (Dec 9, 2026): error statuses updated after the back-to-back and opening-night fixes; the score is unchanged.
- 1.2 (Dec 9, 2026): the closeness term now reads the shared-rating margin with injuries (model 14 version 2.0). On Dec 8
  that moved the pick from Spurs-Grizzlies to Celtics-Hawks (projected 2 points against 4). Walk-forward tables rerun;
  the score's weights are unchanged.
