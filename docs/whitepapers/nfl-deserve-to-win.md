# NFL Deserve to Win: possession replay

Version 2.1 (review of December 9, 2026). Registry entry 24. Code: `nfl/dtw_model.py`, called from `nfl/recap.py`
(lines 691 to 694). Review script: `nfl/review/dtw_review.py`.

## Summary

Deserve to Win (DTW) asks how often each team would win if every possession kept the situation it reached and only
the finish were re-rolled. A drive-outcome model turns each possession's last snap into chances of a touchdown, a
field goal, nothing, a safety or a defensive touchdown; 20,000 replays draw every possession again and count wins.
The review reproduced the published validation exactly and found no coding error that changes a number. It also asked
the question the current gate does not: does "deserved" carry information the score lacks? Measured on 2,370
team-season cuts from 2020 to 2026, a team's season-to-date deserved margin predicts its rest-of-season margin slightly
worse than its actual margin does (out-of-sample RMSE 7.06 vs 6.97 points), and adds a little when used together with
it (6.94). DTW is a fair description of how a game's chances were split. It is not a better forecast than the score.

## What it feeds

The recap's Deserve to Win meter and verdict line, the hero callout "DESERVE-TO-WIN, {team} play this game out N
times in 100" (`recap.py` 902), and the facts file (`facts["dtw"]`) the story writer reads.

## Data

nflverse play-by-play 2016 to 2026: every snap with a down, the offense, nflverse's `fixed_drive` possession number and
`fixed_drive_result`. Drive results seen in 2016 to 2026: punt, touchdown, field goal, turnover, end of half,
turnover on downs, missed field goal, opponent touchdown, safety.

## The model

For a game with possessions $j = 1, \dots, J$, let $x_j$ be the pre-snap state of the possession's last real snap
(pass, run, punt, field goal, kneel or spike; plays wiped out by penalty do not count): yards to the end zone, down,
distance and its log, goal to go, half and game seconds left, score difference, both teams' timeouts and the half.
A multiclass gradient-boosted classifier (300 trees, 31 leaves, at least 200 drives per leaf) gives

$$\pi_j = \Pr(\text{TD}, \text{FG}, \text{nothing}, \text{safety}, \text{defensive TD} \mid x_j), \qquad v = (7, 3, 0, -2, -7),$$

with values from the offense's side. In replay $s$, each possession draws $O^{(s)}_j \sim \text{Categorical}(\pi_j)$
independently. With $T_j$ the offense of possession $j$,

$$H^{(s)} = \sum_{j: T_j = H} \max(v_{O_j^{(s)}}, 0) + \sum_{j: T_j = A} \max(-v_{O_j^{(s)}}, 0) + R_H,$$

and $A^{(s)}$ the same way. $R_H$ is the home team's points that no possession outcome explains (kick and punt return
touchdowns, missed extra points, two-point tries), kept as they happened:
$R_H = (\text{home final}) - \sum_j (\text{home points from the actual outcome of } j)$. Then

$$\mathrm{DTW}_H = \frac{1}{S}\sum_{s=1}^{S}\Big[\mathbf{1}\{H^{(s)} > A^{(s)}\} + \tfrac12\,\mathbf{1}\{H^{(s)} = A^{(s)}\}\Big], \qquad S = 20{,}000,$$

and the deserved margin used in this review is $\mathbb{E}[H - A] = \sum_j (\pm\,\pi_j \cdot \tilde v) + R_H - R_A$, computed exactly.

Why the last snap: it is where the offense took the possession. A drive stopped at the opponent's 8 gets most of a
touchdown's worth of chances whether it ended in a field goal, a fumble or a touchdown; a three-and-out gets almost
nothing. Why a classifier on five outcomes rather than expected points: the replay needs a distribution, not a mean,
because the win chance depends on how points are lumped. The approach is the NFL counterpart of shot-based replays in
hockey and soccer, where each chance is re-rolled from its expected value.

## Assumptions

* Possessions are independent. A replayed touchdown does not change the field position, clock or play-calling of
  what follows, and the number of possessions is held fixed.
* League-average finishing: the model does not know the kicker, the quarterback or the defense.
* The state at the last snap is taken as earned. Most of a drive's value is credited before its final play.

## Validation

Walk-forward (`python nfl/review/dtw_review.py`): each season 2020 to 2026 is scored by a model fit on 2016 through the
season before, replaying each decided game 5,000 times. The 2025 and 2026 rows reproduce `nfl/data/dtw_validation.json`
(2025: AUC 0.869, Brier 0.149, 284 games; 2026: AUC 0.898, Brier 0.126, 192 games).

| Season | Games | AUC vs result | Brier vs result | Team with DTW over 50% lost | Correlation of deserved and actual margin |
|---|---|---|---|---|---|
| 2020 | 268 | 0.884 | 0.138 | 18.3% | 0.79 |
| 2021 | 284 | 0.891 | 0.137 | 20.8% | 0.83 |
| 2022 | 282 | 0.850 | 0.159 | 25.9% | 0.75 |
| 2023 | 285 | 0.868 | 0.150 | 23.2% | 0.81 |
| 2024 | 285 | 0.852 | 0.156 | 21.8% | 0.79 |
| 2025 | 284 | 0.869 | 0.149 | 22.5% | 0.79 |
| 2026 | 192 | 0.898 | 0.126 | 16.1% | 0.85 |

Pooled over 1,880 decided games:

| Home DTW | Games | Mean DTW | Home won |
|---|---|---|---|
| under 20% | 443 | 0.078 | 0.106 |
| 20 to 35% | 219 | 0.277 | 0.315 |
| 35 to 50% | 201 | 0.419 | 0.413 |
| 50 to 65% | 187 | 0.573 | 0.513 |
| 65 to 80% | 226 | 0.729 | 0.730 |
| over 80% | 604 | 0.933 | 0.912 |

These tables say DTW agrees with results about as often as a share of replays should. They cannot say whether DTW is
right, because a measure that copied the score would do better on them.

### What "deserved" should predict

If DTW strips luck out of a result, a team's deserved margin so far should predict its future better than its actual
margin so far. For every team and every cut after 3 to 13 regular-season games (2,370 cuts), the rest-of-season mean
margin was regressed on season-to-date means; the regressions were fit on 2020 to 2023 and scored on 2024 to 2026.

| Predictor (season-to-date mean) | Correlation with rest-of-season margin, all cuts | Out-of-sample RMSE, 2024 to 2026 |
|---|---|---|
| Constant | | 8.00 |
| Actual margin | 0.490 | 6.97 |
| Deserved margin (DTW) | 0.476 | 7.06 |
| nflverse EPA margin | 0.493 | 6.95 |
| Actual + deserved | | 6.94 |
| Actual + EPA | | 6.93 |
| Actual + deserved + EPA | | 6.91 |
| Win share | | 6.91 |
| Deserved win share (mean DTW) | | 7.06 |

The same order holds for the next game's margin (correlations 0.252 actual, 0.247 deserved, 0.252 EPA) and by
number of games played. DTW alone does not beat the scoreboard as a forecast; combined with it, it lowers the RMSE by about 0.03 points. Turnover luck, which DTW forgives, seems to carry some real team quality.

## Sanity checks

* Possessions per game: 12 to 35, median 21; the QC gate holds a game with fewer than 12.
* $\mathrm{DTW}_H + \mathrm{DTW}_A = 1$ by construction, ties split.
* Monte Carlo error: with $S = 20{,}000$ the standard error is at most $\sqrt{0.25/S} = 0.35$ points. Across seeds 7,
  1, 2 and 3 on 60 games of 2026 the range was 0.5 points on average and 1.3 at most, so a printed whole percentage can
  move by one.
* The deserved margin's spread (sd 11.9 points) is smaller than the actual margin's (14.1), as a measure that removes
  finishing noise should be.

## Errors found in this review

| # | Severity | Where | What | Status |
|---|---|---|---|---|
| D1 | process | `nfl/validate.py` 50 to 56 | The DTW gate (AUC at least 0.85 against the result, favored team loses at most 25%) rewards agreement with the score. A model that copied the result would pass best. On the walk-forward, 2022 would fail the 25% rule (25.9%). | proposed: gate on predictive value instead |
| D2 | documentation | `site/src/content/methods/deserve-to-win.md` | The validation table under "Validation (NHL, 2026-27 ...)" holds the NFL 2025 and 2026 tables side by side (six numbers per row under four headers). | wording fix proposed |
| D3 | cosmetic | `dtw_model.py` 70 to 71 | `xpts` in the facts file counts possession points only (it leaves out $R$), so it does not add to the team's final score. The facts file does not label it that way. | documented |

No error was found in the replay itself: the class draw, the sign handling for safeties and defensive touchdowns,
and the residual points all check out on the reproduced numbers.

## Limitations

* The deserved margin is not a better predictor of a team's future than its actual margin.
* Independence of possessions ignores game state. A team that leads plays differently, and the replay keeps those
  possessions as they were.
* End-of-half possessions are judged on their last snap like any other, so a kneel-down counts as a possession with
  almost no value.

## Improvements

| Idea | Measured | Verdict |
|---|---|---|
| Replace the agreement gate with a predictive check (rest-of-season RMSE vs actual margin) | the current gate passes a model that loses to the score as a forecast | do it; one script |
| Publish a "true margin" that blends actual and deserved margin (0.31 and 0.28 weights) | RMSE 6.94 vs 6.97 | small gain; not worth a new public number |
| Add EPA margin to that blend | 6.91 | small gain |
| Raise $S$ or fix the seed for re-renders | seed range up to 1.3 points | fix the seed per game (already 7) and keep 20,000 |

## Reproduce

```
python nfl/review/common.py
python nfl/review/dtw_review.py        # writes /tmp/nfl-review/dtw_review.json, dtw_games.pkl, dtw_predict.pkl
```

## Version history

* 1.0 (December 2026): resampled play EPA (retired; it tracked the result too closely, AUC 0.953 on 2026).
* 2.0 (December 8, 2026): possession replay.
* 2.1 (December 9, 2026): full review; predictive test added; D1 to D3 logged.

## References

* Carl, S. and Baldwin, B. nflfastR (drive and play data), nflverse.
* Yurko, R., Ventura, S. and Horowitz, M. (2019). nflWAR: a reproducible method for offensive player evaluation in
  football. Journal of Quantitative Analysis in Sports 15(3), 163 to 183.
