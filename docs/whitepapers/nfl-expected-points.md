# NFL expected points, EPA, field-goal make model and leverage index

Version 1.3 (review of December 9, 2026; fixes shipped the same day). Registry entry 22. Code: `nfl/models.py` (training), `nfl/refresh.py`
(scoring the season: `feats`, `epa_game`, `chrono`), `nfl/credit.py` (uses EP for counterfactuals). Review scripts:
`nfl/review/ep_review.py`, `nfl/review/ep_improve.py`.

## Summary

Expected points (EP) value a snap by the next score in the half; expected points added (EPA) is the change a play
causes. Every EPA number on our NFL recaps comes from our own EP model, a gradient-boosted classifier over seven
next-score outcomes fit on 2022 to 2025. On 2026, which it never saw, it matches the public nflverse model on
next-score log loss (1.2587 vs 1.2609) and is slightly behind on squared error (4.417 vs 4.402 points). The review
found two faults that can put a wrong player EPA on a recap. The model is not monotone in field position (every
test curve has at least one place where moving away from the end zone raises EP, by up to 0.69 points), and it puts
implausible probability on rare outcomes in small pockets of the state space (a 4th and 1 at the opponent's 24 is
given a 59% chance that the defense scores a safety next). A more heavily regularized version of the same model
removes the second fault, halves the first and improves every accuracy measure out of sample.

## What it feeds

* Recap player lines (EPA beside each passer, rusher, receiver and defender), offense and defense EPA per play, success
  rate, points from takeaways, field-goal points over expected, the Player of the Game score (through `credit.py`), and
  the expected-score feature of FP-WP.
* The leverage index is computed into the play table (`refresh.py` 90 to 92) but no graphic reads it.

## Data

nflverse play-by-play, 2022 to 2025 regular season and playoffs for training (165,790 snaps), 2026 through Week 13
for testing (28,186 snaps with nflverse's probabilities), 2016 to 2025 for walk-forward refits. A snap is any play with
a down and an offense whose type is pass, run, punt, field goal, no play (penalty), kneel or spike.

## The model

### Expected points

For a snap with state $\mathbf{s}$ (yards to the end zone $\ell$, down, distance $y$ and $\log(1+y)$, goal to go, seconds
left in the half, both teams' timeouts, second-half flag), let $Y$ be the next score in the half from the offense's side,
$Y \in \mathcal{Y} = \{7, 3, 2, 0, -2, -3, -7\}$ (0 when nobody scores again before the half ends). Then

$$\mathrm{EP}(\mathbf{s}) = \sum_{y \in \mathcal{Y}} y\,\Pr(Y = y \mid \mathbf{s}),$$

with the probabilities from a multiclass histogram gradient-boosting classifier (400 trees at most, learning rate 0.05,
31 leaves, at least 200 snaps per leaf, sklearn's default early stopping on a 10% split). Labels come from walking each
half backward from its end: a touchdown is 7 for the team that scored it, a made field goal 3 for the offense, a safety
2 for the defense.

Why: the next-score formulation goes back to Carter and Machol (1971), who estimated the value of first-and-10 by
field position from what happened next. Yurko, Ventura and Horowitz (2019) fit the same seven classes with multinomial
logistic regression; nflfastR (Baldwin) uses gradient boosting. A classifier keeps the full distribution, which the
counterfactuals in `credit.py` need.

### EPA

For snap $k$ by offense $T$ with next snap $k'$ in the same half,

$$\mathrm{EPA}_k = \begin{cases} \pm 7 - \mathrm{EP}_k & \text{touchdown (sign by the scoring team)} \\ 3 - \mathrm{EP}_k & \text{made field goal} \\ -2 - \mathrm{EP}_k & \text{safety} \\ 0 - \mathrm{EP}_k & \text{last snap of the half} \\ \pm\,\mathrm{EP}_{k'} - \mathrm{EP}_k & \text{otherwise (minus when the ball changes hands)} \end{cases}$$

Plays are put in game order (quarter, clock, then feed order) before EPA is computed, because the feed sometimes
logs a play late.

### Field-goal make probability

$$\Pr(\text{make} \mid x) = \sigma(\alpha + \beta_1 x + \beta_2 x^2),\quad \hat\alpha = 8.688,\ \hat\beta_1 = -0.2241,\ \hat\beta_2 = 0.001419,$$

for kick distance $x$ in yards, fit on every 2022 to 2025 attempt. It gives 96.2% at 30 yards, 86.8% at 41, 73.7% at 50,
67.4% at 54 and 58.7% at 60. Field-goal points over expected are $3(\text{made} - \hat p)$.

### Leverage index

$\mathrm{LI} = \widehat{\mathbb{E}}[\,|\mathrm{WPA}|\mid \mathbf{s}] / \overline{|\mathrm{WPA}|}$, a gradient-boosted
regression of nflverse's absolute WPA on the pre-snap state, divided by its training mean 0.02555 (Tango, Lichtman and
Dolphin 2007 define the baseball original). It uses nflverse win probability, not ours.

## Assumptions

* EP is the value of the situation for an average offense against an average defense, with no score, weather or roster.
* A touchdown is worth 7; extra points and two-point tries are not modeled.
* A safety is always charged to the offense of the play (see error E2).

## Validation

Out of sample only (`python nfl/review/ep_review.py`).

### Deployed model on 2026

| Model | Snaps | Log loss (7 classes) | RMSE vs next score | Mean EP | Mean next score |
|---|---|---|---|---|---|
| House EP (fit 2022 to 2025) | 28,186 | 1.2587 | 4.417 | 2.051 | 2.071 |
| nflverse probabilities | 28,186 | 1.2609 | 4.402 | 2.090 | 2.071 |
| Yard line (5-yard bins) and down only, cell means 2022 to 2025 | 28,186 | 1.4142 | 4.428 | 2.060 | 2.071 |

### Walk-forward refits (house specification trained on the four seasons before)

| Test season | Snaps | House log loss | nflverse log loss | House RMSE | nflverse RMSE |
|---|---|---|---|---|---|
| 2020 | 39,901 | 1.2841 | 1.2672 | 4.630 | 4.618 |
| 2021 | 41,900 | 1.2613 | 1.2526 | 4.611 | 4.604 |
| 2022 | 41,604 | 1.2835 | 1.2796 | 4.500 | 4.487 |
| 2023 | 41,925 | 1.2707 | 1.2706 | 4.488 | 4.472 |
| 2024 | 41,483 | 1.2892 | 1.2810 | 4.567 | 4.553 |
| 2025 | 40,778 | 1.2619 | 1.2602 | 4.432 | 4.421 |

nflverse is better in every refit season, by 0.0001 to 0.017 in log loss. We do not know which seasons nflfastR's
model was trained on, so for the earlier seasons the comparison may favor nflverse.

### Calibration on 2026 (mean realized next score by bin of predicted EP)

| Predicted EP | House snaps | House predicted | Realized | nflverse snaps | nflverse predicted | Realized |
|---|---|---|---|---|---|---|
| below −2 | 272 | −2.57 | −1.74 | 161 | −2.42 | −2.30 |
| −2 to −1 | 821 | −1.43 | −1.06 | 616 | −1.40 | −1.35 |
| −1 to 0 | 2,097 | −0.41 | −0.43 | 2,234 | −0.38 | −0.64 |
| 0 to 1 | 4,986 | 0.54 | 0.60 | 4,754 | 0.54 | 0.53 |
| 1 to 2 | 6,444 | 1.48 | 1.45 | 6,571 | 1.51 | 1.41 |
| 2 to 3 | 5,293 | 2.49 | 2.54 | 5,726 | 2.50 | 2.58 |
| 3 to 4 | 3,703 | 3.46 | 3.48 | 3,777 | 3.47 | 3.50 |
| 4 to 5 | 2,955 | 4.47 | 4.44 | 2,872 | 4.46 | 4.56 |
| above 5 | 1,615 | 5.61 | 5.49 | 1,475 | 5.60 | 5.54 |

Standard errors of the realized means are 0.06 to 0.07 in the middle bins and 0.3 in the lowest. The house model is
too pessimistic at the bottom: snaps it values below −2 points (backed up near its own goal line) realize −1.74.

nflverse's published `ep` column is not the expectation of its own published class probabilities on 2026 snaps (mean
absolute difference 0.49 points), so every comparison here uses the probabilities.

### EPA against nflverse, 2026

| Measure | Value |
|---|---|
| Pass and run plays | 23,561 |
| Correlation of play EPA | 0.955 |
| Mean EPA per play, house and nflverse | 0.002 and 0.011 |
| RMS difference per play | 0.48 points |
| Correlation of team-game EPA | 0.981 |
| Mean absolute team-game difference | 2.64 points |

### Field goals, 2026 (814 attempts, 85.0% made)

| Model (fit 2022 to 2025 unless noted) | Brier | Log loss |
|---|---|---|
| Deployed quadratic | 0.1126 | 0.3616 |
| Linear in distance | 0.1124 | 0.3620 |
| Quadratic on 2024 and 2025 only | 0.1125 | 0.3615 |
| League rate (constant) | 0.1274 | 0.4225 |

| Distance | Attempts | Predicted | Made |
|---|---|---|---|
| up to 30 | 173 | 0.977 | 0.988 |
| 31 to 40 | 215 | 0.922 | 0.940 |
| 41 to 50 | 242 | 0.806 | 0.802 |
| 51 to 55 | 111 | 0.691 | 0.712 |
| 56 to 60 | 63 | 0.624 | 0.714 |
| 61 to 70 | 9 | 0.548 | 0.111 |

Make rates by season have no trend to speak of (84.8% in 2016, 85.6% in 2025, 85.0% in 2026). Extra-point rates rose
from 93.0% to 94.4% (2020 to 2022) to 95.5% to 95.9% (2023 to 2026).

## Sanity checks

* Monotone in field position: on a grid of 84 curves (each down, distance 1, 5 and 10, seven clock and half
  settings, three timeouts each), EP rises by more than 0.05 points somewhere on all 84 curves (1,114 rising steps),
  by up to 0.69 points. With 25 seconds left in the first half and no timeouts, first and 10 is worth −0.12 at the own
  1, −0.08 at the own 10, +0.20 at the own 20 and +0.11 at the own 25.
* Rare outcomes: 50 of 28,186 snaps in 2026 get a house probability above 10% that the defense scores a safety next.
  The worst pocket found: fourth and 1 at the opponent's 24, 17:37 left in the first half, offense with three timeouts.
  The model gives 59% to a defensive safety and EP 0.04; the same snap with two timeouts is worth 3.08.
* Label order: putting 2022 to 2025 plays in game order before labeling changes 6 of 165,790 training labels.
* EPA telescopes inside a possession by construction; the scoring cases were checked on 2026.

## Errors found in this review

| # | Severity | Where | What | Status |
|---|---|---|---|---|
| E1 | could publish wrong | `models.py` 55 to 57 | EP is not monotone in field position and has rare-class spikes. Consecutive 2026 snaps in Chicago at Green Bay (Week 5) got house EPA −4.0 and +4.4 where nflverse has −0.8 and +1.4. The two QC holds of 2026 (Daniels, Williams) sit on such snaps. | held for Eric: retrain with candidate B (a settings change) |
| E2 | could publish wrong (rare) | `refresh.py` 62, `models.py` 37 and 73 | Both the labels and EPA treat every safety as scored by the defense of the play. On a punt the defense is the receiving team, and a muffed punt downed in its own end zone scores for the punting team. 12 punt-play safeties in 2016 to 2026, 5 of them scored by the punting team; on those the punter's side is charged −2 instead of credited +2. | fixed Dec 9 in `refresh.py` (season EPA), `models.py` (labels and EPA at the next retrain) and `credit.py`; the scoring team is read from `posteam_score_post`, now in `models_cols.py`. No 2026 punt has had a safety, so no 2026 EPA changes; the saved EP model is not retrained (that waits with E1) |
| E3 | could publish wrong (rare) | `models.py` 92, `refresh.py` 89 | The quadratic make curve flattens and turns up past 79 yards; at 61 to 70 yards it predicts 0.548 where 1 of 9 was made in 2026, so long misses are charged too much. | linear logit proposed: monotone, Brier 0.1124 vs 0.1126, predicts 0.442 at 61 to 70 yards (`nfl/review/fg_review.py`); it does not fix the long end, which has 10 attempts. Held for Eric |
| E4 | cosmetic | `credit.py` 98 | Extra-point rate 0.945 is below every season since 2023 (0.955 to 0.959). The kicker role is centered on its league mean, so totals are not biased, but the split between extra points and field goals is. | held for Eric (a setting) |
| E5 | cosmetic | `models.py` 21, 111 to 112 | Relative paths: the script only runs from inside `nfl/`. The docstring names a `.parquet` file it does not write. | fixed Dec 9 (paths from the file's folder; docstring names the `.pkl` files) |
| E6 | cosmetic | `models.py` 25 | Labels are built in feed order, not game order (6 labels of 165,790). | fixed Dec 9 in code (`refresh.chrono` before labeling); takes effect at the next retrain |
| E7 | cosmetic | `refresh.py` 90 to 92 | The leverage index uses nflverse WP, not FP-WP, and nothing reads it. | documented |

## Limitations

* No team strength, weather or score: the same down, distance and spot is worth the same for every team.
* Kickoffs, extra points and two-point tries are outside the model; a touchdown is a flat 7.
* nflverse's EP is slightly more accurate in five of six walk-forward seasons.

## Improvements

Trained on 2022 to 2025, tested on 2026 (`python nfl/review/ep_improve.py`). A is the deployed specification refit
here, so all three share the same data. The monotone grid here has 168 curves (one and three timeouts).

| Candidate | Log loss | RMSE | Rising steps over 0.05 (of 15,736) | Largest rise | 2026 snaps with defensive-safety chance over 10% outside own 20 | EPA correlation with nflverse | Plays off by 3+ points | Daniels (W9) house / nflverse | Williams (W12) house / nflverse |
|---|---|---|---|---|---|---|---|---|---|
| A deployed spec | 1.2590 | 4.4169 | 2,453 | 1.34 | 13 | 0.953 | 1 | −9.0 / −5.5 | 11.1 / 4.8 |
| B same model, l2 10, leaf 1,000, 200 trees, no early-stopping split | 1.2547 | 4.4132 | 1,370 | 0.37 | 0 | 0.968 | 0 | −7.1 / −5.5 | 11.3 / 4.8 |
| C monotone regression of the next-score value | n/a | 4.4129 | 105 | 0.60 | n/a | 0.963 | 3 | −4.9 / −5.5 | 9.5 / 4.8 |

B is better on every classifier measure and needs one line changed. C is close to monotone but gives up the class
probabilities that `credit.py` and FP-WP use. Recommended: ship B (it changes posted EPA, so it waits for Eric's OK),
then refit FP-WP on it (tested in the FP-WP paper). Other ideas, not tested: monotone smoothing of B along the yard
line; adding the score difference late in halves, where nflverse and we disagree most.

## Reproduce

```
python nfl/review/common.py
python nfl/review/ep_review.py      # validation, calibration, monotone grid, EPA and field-goal checks
python nfl/review/ep_improve.py     # candidates A, B, C
python nfl/review/fg_review.py      # field-goal make curve, quadratic vs linear
```

## Version history

* 1.0 (December 7, 2026): first version.
* 1.0.1 (December 8, 2026): EP feeds FP-WP and special-teams credit.
* 1.2 (December 9, 2026): full review; E1 to E7 logged; candidate B tested.
* 1.3 (December 9, 2026): E2, E5 and E6 fixed in code; E1, E3 and E4 held for Eric; no model retrained.

## References

* Carter, V. and Machol, R. E. (1971). Operations research on football. Operations Research 19(2), 541 to 544.
* Yurko, R., Ventura, S. and Horowitz, M. (2019). nflWAR: a reproducible method for offensive player evaluation in
  football. Journal of Quantitative Analysis in Sports 15(3), 163 to 183.
* Baldwin, B. (2021). nflfastR EP, WP, CP, xYAC and xPass models. Open Source Football.
* Carl, S. and Baldwin, B. nflfastR, nflverse.
* Tango, T. M., Lichtman, M. and Dolphin, A. (2007). The Book: Playing the Percentages in Baseball.
