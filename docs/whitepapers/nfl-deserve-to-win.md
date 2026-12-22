# NFL Deserve to Win: play replay

Version 3.0 (December 22, 2026). Registry entry 24. Code: `nfl/play_replay.py`, called from `nfl/recap.py`. League averages:
`nfl/data/play_replay.json`. Review script: `nfl/review/play_replay_review.py`, results in
`nfl/data/play_replay_validation.json`. The possession replay it replaced (v2) is described at the end.

## Summary

Deserve to Win deals each team's plays from the game again, 20,000 times, and counts how often each team comes out ahead.
Every play is worth its house expected points added (EPA). Before the deal, four kinds of luck are set to the league
average: who falls on a fumble, whether a field goal goes in, extra points and two-point tries, and kneel-downs are dropped.

The same play values add up to The Verdict and the modeled final on the recap. Version 2 used possessions for Deserve to Win
and plays for The Verdict, and on December 19 the two disagreed on one page: Bears 74% to deserve it, Bills better in the
units. With one set of values the boxes cannot name different teams, and `nfl/qc.py` holds a recap if they ever do.

## The model

For each play $i$ with the ball belonging to team $t_i$ (the receiving team on a kickoff), the value $v_i$ is

* its house EPA, for a normal run, pass or punt (interceptions and sacks included);
* on a fumbled run or pass, house EPA with the bounce evened out: $e_i + (\text{lost}_i - q) \times c$. The yards gained stay. $q$ is the
  share of fumbles lost ($0.437$, on sacks $0.514$) and $c$ the average price of losing one ($4.40$ points, on sacks $3.84$);
* on a field goal, $e_i - (\text{made}_i - \hat p_i) \times 4.381$, with $\hat p_i$ the house make chance from that distance. The
  slope is how many points of EPA a make is worth over a miss, by regression;
* on a kickoff, the expected points of the next snap for the receiving team (or $\pm 7$ when the kick is run in) minus the
  league-average kickoff, $\kappa = 1.335$;
* the team that has to kick off pays $\kappa$ on the play before: a touchdown is $7 - 1.335$, a field goal try pays
  $\hat p_i \kappa$, and a team that gives up a safety pays it too. A punt already pays for handing the ball over;
* nothing for tries after touchdowns and kneel-downs.

The edge is $m = \sum_{i: t_i = H} v_i - \sum_{i: t_i = A} v_i$. It splits exactly into home with the ball, away with the ball and
special teams (punts, kicks, field goals), which are the three numbers in The Verdict. A replay draws each team's plays
with replacement, as many as it ran, and takes the new edge $m^{(s)}$. Then $\mathrm{DTW}_H = \Pr(m^{(s)} > 0)$, ties split.

The replayed score uses the same draws around the points the game produced: total points plus the change that evening out luck
makes. The page rounds each replay to a score football produces (20 or more finals since 1999) for the grid; the modeled
final is the average replay rounded the same way, with the winner Deserve to Win favors.

With the luck adjustments switched off, these values add back up to the real margin: 222 of 224 games of 2026 land within 3 points,
the median is exact, and the rest is extra points, two-point tries and overtime kickoffs. The slope of the edge on the real margin is 0.99.

The averages are fixed for the season and tested in `tests/test_nfl_recap.py`. The fumble and field goal numbers come from
2019 to 2025 on the house EPA scale. The kickoff number comes from 2025 alone, because rule changes moved it from about 1.07
(2019 to 2023) to 1.25 in 2024 and 1.34 in 2025; 2026 so far is 1.30.

## Validation

`python nfl/review/play_replay_review.py PBP_DIR`, 2,176 decided games, 2019 to 2026. The averages are refit without the season
being tested, and the kickoff average is the season before it, as in production. The expected points model was fit on 2022 to 2025, so 2019 to 2021 and 2026 are the seasons it never saw.

Is the spread of the replays right? Split each game's possessions into odd and even ones. The gap between the two halves,
divided by the replay's standard deviation, should have a standard deviation of 1.00 and pass 1.645 in 10% of games.

| Season | Games | Spread (1.00 is right) | Past the 90% range (10% is right) | Winner under 50% | Brier vs. result | Corr. of edge and margin |
|---|---|---|---|---|---|---|
| 2019 | 266 | 0.89 | 6.7% | 10% | 0.100 | 0.97 |
| 2020 | 268 | 0.91 | 7.1% | 8% | 0.099 | 0.96 |
| 2021 | 284 | 0.94 | 6.3% | 10% | 0.095 | 0.97 |
| 2022 | 282 | 1.00 | 9.9% | 8% | 0.107 | 0.95 |
| 2023 | 285 | 0.88 | 6.7% | 9% | 0.104 | 0.96 |
| 2024 | 285 | 0.89 | 6.0% | 9% | 0.105 | 0.96 |
| 2025 | 284 | 0.88 | 5.3% | 14% | 0.114 | 0.96 |
| 2026 | 222 | 0.90 | 4.9% | 8% | 0.098 | 0.96 |

The replays move a little more than real games do, by about 10% (pooled spread 0.913, 95% interval 0.886 to 0.939), because good and bad plays within a drive partly offset
each other and a deal of single plays loses that. It pulls percentages a point or two toward 50%.

Does the deserved edge say something about the team? After 3 to 13 games, a team's average so far predicts its average margin
the rest of the season (each season predicted from the others; intervals from 4,000 resamples of team-seasons):

| Error, points a game | Play replay (v3) | Actual margin | Possession replay (v2) |
|---|---|---|---|
| 2021 to 2025 (1,760 cuts) | 6.468 | 6.495 | 6.613 |
| 2019 to 2026 (2,784 cuts) | 6.565 | 6.581 | |

New minus old: -0.146 points [-0.331, 0.033]. The new number was closer, but the 95% interval still reaches
just past zero, so this is a likely gain and not a proven one. New minus the score: -0.015 [-0.085, 0.055], a tie.

## What it is not

* It is not a forecast and not a calibrated chance of having won. Its inputs include the plays that decided the game, so teams
  above 50% win far more often than the number says: the logistic slope against results is 3.1 to 5.4 by season (intercepts within 0.2 of zero except 2019, +0.33, and 2021, −0.47; every interval holds 0), where a
  forecast would be 1. Read 60% as "wins 60 of 100 re-deals of these same plays", which is how the page words it.
* It follows the score more closely than v2 did. The winner is under 50% in 8% of 2026 games, against 17% before. Version 1.0
  was retired on December 8 for this property. We brought the approach back because v2 judged a possession only by where it
  ended up, gave a team no credit for finishing it, and predicted the rest of a season worse than the plain score did. Fumble
  bounces and kicking luck, which v1.0 kept, are now removed.

## Known weaknesses

* Interceptions stay at full value. Some of that is luck too.
* Plays are dealt independently, with no memory of score, clock or field position. A big play late in a blowout counts in full.
* Opponent strength is not included. The number describes this game only.
* The replayed total is an approximation used for the score grid. Across 2026 it averages 0.2 points below the real total.
* A number within about 1 point of 50% can depend on the draw (standard error 0.35 points at 20,000 replays). The seed is fixed.
* The edge prints to a tenth so that The Verdict's three numbers add up on the page. The replay's own standard deviation is about
  15.5 points, so a tenth is arithmetic, not precision.
* One 2026 game (Jets at Patriots, Week 6) has a penalty out of order in the play-by-play, a 2.6-point error in the edge.

## Numbers already posted

Every decided game through Week 15 of 2026 keeps the number it was posted with, or would have been posted with, from v2:
`nfl/data/deserve_posted_2026.json`, 224 games with two ties, used by the website. Eric's decision, December 22: recaps already posted stay as
they are. Version 3 starts with Week 16, and
each recap saves its number in its own post file (`deserve`), which the website reads, so a later stat correction does not move it unless someone
rebuilds that recap by hand.

## Version history

* 1.0 (December 2026): resampled play EPA (retired; it tracked the result too closely, AUC 0.953 on 2026).
* 2.0 (December 8, 2026): possession replay. 2.1 (December 9): full review.
* 3.0 (December 22, 2026): play replay with fumble, field goal and kickoff luck evened out; one set of values for Deserve to
  Win, the modeled final and The Verdict.

---

# Version 2.1, the possession replay (retired December 22, 2026)

Code: `nfl/dtw_model.py`, kept for the comparison above. Review script: `nfl/review/dtw_review.py`.

### Summary

Deserve to Win (DTW) asks how often each team would win if every possession kept the situation it reached and only
the finish were re-rolled. A drive-outcome model turns each possession's last snap into chances of a touchdown, a
field goal, nothing, a safety or a defensive touchdown; 20,000 replays draw every possession again and count wins.
The review reproduced the published validation exactly and found no coding error that changes a number. It also asked
the question the current gate does not: does "deserved" carry information the score lacks? Measured on 2,370
team-season cuts from 2020 to 2026, a team's season-to-date deserved margin predicts its rest-of-season margin slightly
worse than its actual margin does (out-of-sample RMSE 7.06 vs 6.97 points), and adds a little when used together with
it (6.94). DTW is a fair description of how a game's chances were split. It is not a better forecast than the score.

### What it feeds

The recap's Deserve to Win meter and verdict line, the hero callout "DESERVE-TO-WIN, {team} play this game out N
times in 100" (`recap.py` 902), and the facts file (`facts["dtw"]`) the story writer reads.

### Data

nflverse play-by-play 2016 to 2026: every snap with a down, the offense, nflverse's `fixed_drive` possession number and
`fixed_drive_result`. Drive results seen in 2016 to 2026: punt, touchdown, field goal, turnover, end of half,
turnover on downs, missed field goal, opponent touchdown, safety.

### The model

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

### Assumptions

* Possessions are independent. A replayed touchdown does not change the field position, clock or play-calling of
  what follows, and the number of possessions is held fixed.
* League-average finishing: the model does not know the kicker, the quarterback or the defense.
* The state at the last snap is taken as earned. Most of a drive's value is credited before its final play.

### Validation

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

### Sanity checks

* Possessions per game: 12 to 35, median 21; the QC gate holds a game with fewer than 12.
* $\mathrm{DTW}_H + \mathrm{DTW}_A = 1$ by construction, ties split.
* Monte Carlo error: with $S = 20{,}000$ the standard error is at most $\sqrt{0.25/S} = 0.35$ points. Across seeds 7,
  1, 2 and 3 on 60 games of 2026 the range was 0.5 points on average and 1.3 at most, so a printed whole percentage can
  move by one.
* The deserved margin's spread (sd 11.9 points) is smaller than the actual margin's (14.1), as a measure that removes
  finishing noise should be.

### Errors found in this review

| # | Severity | Where | What | Status |
|---|---|---|---|---|
| D1 | process | `nfl/validate.py` 50 to 56 | The DTW gate (AUC at least 0.85 against the result, favored team loses at most 25%) rewards agreement with the score. A model that copied the result would pass best. On the walk-forward, 2022 would fail the 25% rule (25.9%). | proposed: gate on predictive value instead |
| D2 | documentation | `site/src/content/methods/deserve-to-win.md` | The validation table under "Validation (NHL, 2026-27 ...)" holds the NFL 2025 and 2026 tables side by side (six numbers per row under four headers). | wording fix proposed |
| D3 | cosmetic | `dtw_model.py` 70 to 71 | `xpts` in the facts file counts possession points only (it leaves out $R$), so it does not add to the team's final score. The facts file does not label it that way. | documented |

No error was found in the replay itself: the class draw, the sign handling for safeties and defensive touchdowns,
and the residual points all check out on the reproduced numbers.

### Limitations

* The deserved margin is not a better predictor of a team's future than its actual margin.
* Independence of possessions ignores game state. A team that leads plays differently, and the replay keeps those
  possessions as they were.
* End-of-half possessions are judged on their last snap like any other, so a kneel-down counts as a possession with
  almost no value.

### Improvements

| Idea | Measured | Verdict |
|---|---|---|
| Replace the agreement gate with a predictive check (rest-of-season RMSE vs actual margin) | the current gate passes a model that loses to the score as a forecast | do it; one script |
| Publish a "true margin" that blends actual and deserved margin (0.31 and 0.28 weights) | RMSE 6.94 vs 6.97 | small gain; not worth a new public number |
| Add EPA margin to that blend | 6.91 | small gain |
| Raise $S$ or fix the seed for re-renders | seed range up to 1.3 points | fix the seed per game (already 7) and keep 20,000 |

### Reproduce

```
python nfl/review/common.py
python nfl/review/dtw_review.py        # writes /tmp/nfl-review/dtw_review.json, dtw_games.pkl, dtw_predict.pkl
```

### Version history

* 1.0 (December 2026): resampled play EPA (retired; it tracked the result too closely, AUC 0.953 on 2026).
* 2.0 (December 8, 2026): possession replay.
* 2.1 (December 9, 2026): full review; predictive test added; D1 to D3 logged.

### References

* Carl, S. and Baldwin, B. nflfastR (drive and play data), nflverse.
* Yurko, R., Ventura, S. and Horowitz, M. (2019). nflWAR: a reproducible method for offensive player evaluation in
  football. Journal of Quantitative Analysis in Sports 15(3), 163 to 183.
