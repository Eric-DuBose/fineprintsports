# NFL expected points, EPA, field-goal make model and leverage index

Version 1.4 (December 9, 2026: regularized EP and the flat-ended field-goal curve shipped). Registry entry 22. Code:
`nfl/models.py` (training), `nfl/refresh.py` (scoring the season: `feats`, `epa_game`, `chrono`), `nfl/credit.py` (uses
EP for counterfactuals). Review scripts: `nfl/review/ep_review.py`, `nfl/review/ep_improve.py`, `nfl/review/upgrades.py`.

## Summary

Expected points (EP) value a snap by the next score in the half; expected points added (EPA) is the change a play
causes. Every EPA number on our NFL recaps comes from our own EP model, a gradient-boosted classifier over seven
next-score outcomes fit on 2022 to 2025. The review found two faults in the first version that could put a wrong
player EPA on a recap: EP was not monotone in field position (rises of up to 0.69 points when moving away from the end
zone), and it put implausible probability on rare outcomes in small pockets (a 4th and 1 at the opponent's 24 got a
59% chance that the defense scores a safety next). On December 9 a more heavily regularized version of the same
model replaced it (candidate B). Refit on the four seasons before each test season, it has lower next-score log loss
than the old setting in all seven seasons from 2020 to 2026 (pooled paired difference −0.0046, 95% interval −0.0058 to
−0.0035). On 2026, which it never saw, it beats the public nflverse model on log loss (1.2547 vs 1.2609) and is
slightly behind on squared error (4.413 vs 4.402 points). No 2026 snap away from a team's own 20 now gets a defensive
safety chance above 10% (13 before), and the largest rise along a field-position curve is 0.35 points.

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

with the probabilities from a multiclass histogram gradient-boosting classifier minimizing multinomial log loss: 200
trees, learning rate 0.05, 31 leaves, at least 1,000 snaps per leaf, L2 penalty 10 on the leaf values, no early
stopping (all 165,790 training snaps are used). Labels come from walking each half backward from its end, with plays in
game order: a touchdown is 7 for the team that scored it, a made field goal 3 for the offense, a safety 2 for the team
that scored it (the defense, except on a punt muffed into the receiving team's end zone, which scores for the punting
team).

Until December 9 the classifier used 400 trees, at least 200 snaps per leaf, no penalty and sklearn's default early
stopping on a 10% split. Larger leaves and the penalty stop single trees from carving out pockets of a few hundred snaps
where a rare class (a safety, a defensive touchdown) happened by chance; that is where the spikes came from.

Why: the next-score formulation goes back to Carter and Machol (1971), who estimated the value of first-and-10 by
field position from what happened next. Yurko, Ventura and Horowitz (2019) fit the same seven classes with multinomial
logistic regression; nflfastR (Baldwin) uses gradient boosting. A classifier keeps the full distribution, which the
counterfactuals in `credit.py` need.

### EPA

For snap $k$ by offense $T$ with next snap $k'$ in the same half,

$$\mathrm{EPA}_k = \begin{cases} \pm 7 - \mathrm{EP}_k & \text{touchdown (sign by the scoring team)} \\ 3 - \mathrm{EP}_k & \text{made field goal} \\ \pm 2 - \mathrm{EP}_k & \text{safety (plus when the offense scored it)} \\ 0 - \mathrm{EP}_k & \text{last snap of the half} \\ \pm\,\mathrm{EP}_{k'} - \mathrm{EP}_k & \text{otherwise (minus when the ball changes hands)} \end{cases}$$

Plays are put in game order (quarter, clock, then feed order) before EPA is computed, because the feed sometimes
logs a play late.

### Field-goal make probability

$$\Pr(\text{make} \mid x) = \sigma(\alpha + \beta_1 \tilde x + \beta_2 \tilde x^2),\quad \tilde x = \min(x,\ x^\ast),\quad x^\ast = -\frac{\beta_1}{2\beta_2},$$

$$\hat\alpha = 8.688,\ \hat\beta_1 = -0.2241,\ \hat\beta_2 = 0.001419,\ x^\ast = 79.0,$$

for kick distance $x$ in yards, fit on every 2022 to 2025 attempt. The quadratic reaches its lowest point at $x^\ast$ and
would rise after it; holding it flat there (`fg_cap` in `house_models.pkl`, applied in `models.py` and `refresh.py`)
makes the make chance non-increasing in distance. No attempt on record is longer than $x^\ast$, so no prediction
changed. It gives 96.2% at 30 yards, 86.8% at 41, 73.7% at 50, 67.4% at 54, 58.7% at 60, 52.9% at 65 and 46.1% from 79
yards on. Field-goal points over expected are $3(\text{made} - \hat p)$.

### Leverage index

$\mathrm{LI} = \widehat{\mathbb{E}}[\,|\mathrm{WPA}|\mid \mathbf{s}] / \overline{|\mathrm{WPA}|}$, a gradient-boosted
regression of nflverse's absolute WPA on the pre-snap state, divided by its training mean 0.02555 (Tango, Lichtman and
Dolphin 2007 define the baseball original). It uses nflverse win probability, not ours.

## Assumptions

* EP is the value of the situation for an average offense against an average defense, with no score, weather or roster.
* A touchdown is worth 7; extra points and two-point tries are not modeled.
* A safety goes to the team that scored it, read from the offense's score before and after the play (E2, fixed).

## Validation

Out of sample only (`python nfl/review/ep_review.py`).

### Deployed model on 2026

| Model | Snaps | Log loss (7 classes) | RMSE vs next score | Mean EP | Mean next score |
|---|---|---|---|---|---|
| House EP (fit 2022 to 2025, since Dec 9) | 28,186 | 1.2547 | 4.413 | 2.049 | 2.071 |
| House EP before Dec 9 (same data) | 28,186 | 1.2587 | 4.417 | 2.051 | 2.071 |
| nflverse probabilities | 28,186 | 1.2609 | 4.402 | 2.090 | 2.071 |
| Yard line (5-yard bins) and down only, cell means 2022 to 2025 | 28,186 | 1.4142 | 4.428 | 2.060 | 2.071 |

### Walk-forward refits: the shipped setting against the old one

Each test season is scored by both settings, each refit on the four seasons before it with the same labels
(`python nfl/review/upgrades.py ep <season>`, then `ep-summary`). Differences are new minus old per snap, so a
negative number is a gain; the 95% intervals come from 2,000 bootstrap draws that resample whole games.

| Test season | Snaps | Old log loss | New log loss | Difference (95% interval) | Old RMSE | New RMSE | Squared-error difference (95% interval) |
|---|---|---|---|---|---|---|---|
| 2020 | 39,901 | 1.2787 | 1.2659 | −0.0128 (−0.0191 to −0.0081) | 4.627 | 4.621 | −0.058 (−0.084 to −0.032) |
| 2021 | 41,900 | 1.2624 | 1.2589 | −0.0035 (−0.0057 to −0.0015) | 4.612 | 4.610 | −0.022 (−0.046 to 0.004) |
| 2022 | 41,604 | 1.2836 | 1.2777 | −0.0059 (−0.0096 to −0.0029) | 4.500 | 4.500 | 0.005 (−0.019 to 0.028) |
| 2023 | 41,925 | 1.2692 | 1.2687 | −0.0006 (−0.0020 to 0.0008) | 4.487 | 4.486 | −0.004 (−0.028 to 0.019) |
| 2024 | 41,483 | 1.2835 | 1.2812 | −0.0024 (−0.0050 to −0.0003) | 4.561 | 4.561 | −0.003 (−0.031 to 0.024) |
| 2025 | 40,778 | 1.2613 | 1.2584 | −0.0029 (−0.0046 to −0.0013) | 4.431 | 4.428 | −0.024 (−0.048 to 0.000) |
| 2026 | 28,186 | 1.2590 | 1.2547 | −0.0043 (−0.0064 to −0.0024) | 4.417 | 4.413 | −0.033 (−0.068 to 0.003) |
| Pooled | 275,777 | | | −0.0046 (−0.0058 to −0.0035) | | | −0.019 (−0.028 to −0.009) |

The new setting has the lower log loss in every season and the pooled interval excludes a loss, which was the
condition for shipping it. Eric approved the change on December 9.

### Walk-forward refits against nflverse (shipped setting, `ep_review.py`)

| Test season | Snaps | House log loss | nflverse log loss | House RMSE | nflverse RMSE |
|---|---|---|---|---|---|
| 2020 | 39,901 | 1.2660 | 1.2672 | 4.622 | 4.618 |
| 2021 | 41,900 | 1.2589 | 1.2526 | 4.611 | 4.604 |
| 2022 | 41,604 | 1.2772 | 1.2796 | 4.501 | 4.487 |
| 2023 | 41,925 | 1.2679 | 1.2706 | 4.485 | 4.472 |
| 2024 | 41,483 | 1.2817 | 1.2810 | 4.562 | 4.553 |
| 2025 | 40,778 | 1.2587 | 1.2602 | 4.428 | 4.421 |

`ep_review.py` labels safeties the old way (always the defense), so its house numbers differ from the table above
in the fourth decimal. The house model now has the lower log loss in four of six seasons; nflverse has the lower RMSE
in all six. With the old setting nflverse won every season on both. We do not know which seasons nflfastR's model was
trained on, so for the earlier seasons the comparison may favor nflverse.

### Calibration on 2026 (mean realized next score by bin of predicted EP)

| Predicted EP | House snaps | House predicted | Realized | nflverse snaps | nflverse predicted | Realized |
|---|---|---|---|---|---|---|
| below −2 | 216 | −2.41 | −2.13 | 161 | −2.42 | −2.30 |
| −2 to −1 | 787 | −1.44 | −1.00 | 616 | −1.40 | −1.35 |
| −1 to 0 | 2,185 | −0.41 | −0.40 | 2,234 | −0.38 | −0.64 |
| 0 to 1 | 5,010 | 0.52 | 0.53 | 4,754 | 0.54 | 0.53 |
| 1 to 2 | 6,444 | 1.49 | 1.48 | 6,571 | 1.51 | 1.41 |
| 2 to 3 | 5,306 | 2.48 | 2.56 | 5,726 | 2.50 | 2.58 |
| 3 to 4 | 3,716 | 3.48 | 3.47 | 3,777 | 3.47 | 3.50 |
| 4 to 5 | 2,945 | 4.48 | 4.44 | 2,872 | 4.46 | 4.56 |
| above 5 | 1,577 | 5.60 | 5.55 | 1,475 | 5.60 | 5.54 |

House columns are the shipped model. Standard errors of the realized means are 0.06 to 0.07 in the middle bins and
0.34 in the lowest. The house model is still somewhat too pessimistic near its own goal line: snaps it values below
−1 realize about 0.3 to 0.4 points more (the old model was off by 0.8 in the lowest bin).

nflverse's published `ep` column is not the expectation of its own published class probabilities on 2026 snaps (mean
absolute difference 0.49 points), so every comparison here uses the probabilities.

### EPA against nflverse, 2026

| Measure | Value |
|---|---|
| Pass and run plays | 23,561 |
| Correlation of play EPA | 0.968 (0.955 before Dec 9) |
| Mean EPA per play, house and nflverse | 0.003 and 0.011 |
| RMS difference per play | 0.42 points (0.48) |
| Correlation of team-game EPA | 0.984 (0.981) |
| Mean absolute team-game difference | 2.51 points (2.64) |

### Field goals, 2026 (814 attempts, 85.0% made)

| Model (fit 2022 to 2025 unless noted) | Brier | Log loss |
|---|---|---|
| Deployed quadratic (flat past 79 yards since Dec 9; identical on every attempt) | 0.1126 | 0.3616 |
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

Walk-forward, 2016 to 2026 (each season fit on the four before it, 11,545 attempts, `upgrades.py fg`), against the
quadratic. Differences are per attempt, new minus old, with 95% intervals that resample games:

| Monotone candidate | Log loss difference (95% interval) | Brier difference | 60 yards and longer (113 attempts), log loss difference | Verdict |
|---|---|---|---|---|
| Quadratic held flat past its lowest point (shipped) | 0 (0 to 0) | 0 | 0 | ships: no attempt reached the lowest point (75 to 158 yards across the fits) |
| Linear in distance | +0.0008 (+0.0001 to +0.0015) | +0.0002 | −0.036 | loss: worse in 9 of 11 seasons |
| Linear with a steeper slope past 50 yards | +0.0005 (+0.0001 to +0.0009) | +0.0001 | −0.020 | loss |

The linear forms fit long kicks better but lose more than that between 40 and 60 yards, so the shipped change only
removes the turn-up; the long end stays too high (0.548 predicted, 1 of 9 made at 61 to 70 yards in 2026).

Make rates by season have no trend to speak of (84.8% in 2016, 85.6% in 2025, 85.0% in 2026). Extra-point rates rose
from 93.0% to 94.4% (2020 to 2022) to 95.5% to 95.9% (2023 to 2026).

## Sanity checks

* Monotone in field position: on a grid of 84 curves (each down, distance 1, 5 and 10, seven clock and half
  settings, three timeouts each), EP still rises by more than 0.05 points somewhere on all 84 curves, but at 698
  steps (1,114 before December 9) and by at most 0.35 points (0.69). The largest rises sit at the own 9 with a full
  half left. With 25 seconds left in the first half and no timeouts, first and 10 is worth 0.07 at the own 1, 0.09 at
  the own 10, 0.17 at the own 20 and 0.17 at the own 25 (before: −0.12, −0.08, +0.20, +0.11).
* Rare outcomes: 21 of 28,186 snaps in 2026 get a house probability above 10% that the defense scores a safety next
  (50 before), all inside the offense's own 20; the highest anywhere else is 5.4% (13 snaps were above 10% before).
  The worst pocket of the old model, fourth and 1 at the opponent's 24 with 17:37 left in the first half and three
  timeouts, had a 59% defensive-safety chance and EP 0.04; it now has 0.5% and EP 2.89 (3.03 with two timeouts).
* Label order: putting 2022 to 2025 plays in game order before labeling changes 6 of 165,790 training labels.
* EPA telescopes inside a possession by construction; the scoring cases were checked on 2026.

## Errors found in this review

| # | Severity | Where | What | Status |
|---|---|---|---|---|
| E1 | could publish wrong | `models.py` 55 to 57 | EP is not monotone in field position and has rare-class spikes. Consecutive 2026 snaps in Chicago at Green Bay (Week 5) got house EPA −4.0 and +4.4 where nflverse has −0.8 and +1.4. The two QC holds of 2026 (Daniels, Williams) sit on such snaps. | fixed Dec 9 with Eric's OK: candidate B retrained (`models.py`), FP-WP rebuilt on it, full sweep 191 of 192 (Daniels clears at −5.6 vs −5.5; Williams stays held, see the QC paper) |
| E2 | could publish wrong (rare) | `refresh.py` 62, `models.py` 37 and 73 | Both the labels and EPA treat every safety as scored by the defense of the play. On a punt the defense is the receiving team, and a muffed punt downed in its own end zone scores for the punting team. 12 punt-play safeties in 2016 to 2026, 5 of them scored by the punting team; on those the punter's side is charged −2 instead of credited +2. | fixed Dec 9 in `refresh.py` (season EPA), `models.py` (labels and EPA at the next retrain) and `credit.py`; the scoring team is read from `posteam_score_post`, now in `models_cols.py`. No 2026 punt has had a safety, so no 2026 EPA changes; the saved EP model is not retrained (that waits with E1) |
| E3 | could publish wrong (rare) | `models.py` 92, `refresh.py` 89 | The quadratic make curve flattens and turns up past 79 yards; at 61 to 70 yards it predicts 0.548 where 1 of 9 was made in 2026, so long misses are charged too much. | turn-up fixed Dec 9: the curve is held flat past its lowest point (`fg_cap`). The linear curve, which would also lower the long end, loses held-out log loss 2016 to 2026 and was not shipped, so the long end is still too high |
| E4 | cosmetic | `credit.py` 98 | Extra-point rate 0.945 is below every season since 2023 (0.955 to 0.959). The kicker role is centered on its league mean, so totals are not biased, but the split between extra points and field goals is. | held for Eric (a setting) |
| E5 | cosmetic | `models.py` 21, 111 to 112 | Relative paths: the script only runs from inside `nfl/`. The docstring names a `.parquet` file it does not write. | fixed Dec 9 (paths from the file's folder; docstring names the `.pkl` files) |
| E6 | cosmetic | `models.py` 25 | Labels are built in feed order, not game order (6 labels of 165,790). | fixed Dec 9 in code (`refresh.chrono` before labeling); takes effect at the next retrain |
| E7 | cosmetic | `refresh.py` 90 to 92 | The leverage index uses nflverse WP, not FP-WP, and nothing reads it. | documented |

## Limitations

* No team strength, weather or score: the same down, distance and spot is worth the same for every team.
* Kickoffs, extra points and two-point tries are outside the model; a touchdown is a flat 7.
* nflverse's EP has the lower squared error in every walk-forward season; ours has the lower log loss in four of six.
* EP still rises with distance from the end zone in places (at most 0.35 points).
* The field-goal curve overrates kicks of 60 yards and more.

## Improvements

Trained on 2022 to 2025, tested on 2026 (`python nfl/review/ep_improve.py`). A is the deployed specification refit
here, so all three share the same data. The monotone grid here has 168 curves (one and three timeouts).

| Candidate | Log loss | RMSE | Rising steps over 0.05 (of 15,736) | Largest rise | 2026 snaps with defensive-safety chance over 10% outside own 20 | EPA correlation with nflverse | Plays off by 3+ points | Daniels (W9) house / nflverse | Williams (W12) house / nflverse |
|---|---|---|---|---|---|---|---|---|---|
| A deployed spec | 1.2590 | 4.4169 | 2,453 | 1.34 | 13 | 0.953 | 1 | −9.0 / −5.5 | 11.1 / 4.8 |
| B same model, l2 10, leaf 1,000, 200 trees, no early-stopping split | 1.2547 | 4.4132 | 1,370 | 0.37 | 0 | 0.968 | 0 | −7.1 / −5.5 | 11.3 / 4.8 |
| C monotone regression of the next-score value | n/a | 4.4129 | 105 | 0.60 | n/a | 0.963 | 3 | −4.9 / −5.5 | 9.5 / 4.8 |

B is better on every classifier measure and needs one line changed. C is close to monotone but gives up the class
probabilities that `credit.py` and FP-WP use. B shipped on December 9 after the walk-forward test above; FP-WP was
refit on it (FP-WP paper). Other ideas, not tested: monotone smoothing of B along the yard line; adding the score
difference late in halves, where nflverse and we disagree most.

## Reproduce

```
python nfl/review/common.py
python nfl/review/ep_review.py      # validation, calibration, monotone grid, EPA and field-goal checks
python nfl/review/ep_improve.py     # candidates A, B, C
python nfl/review/fg_review.py      # field-goal make curve, quadratic vs linear
python nfl/review/upgrades.py ep 2026   # old vs shipped EP setting for one test season (loop 2020 to 2026), then:
python nfl/review/upgrades.py ep-summary
python nfl/review/upgrades.py fg        # monotone field-goal candidates, walk-forward 2016 to 2026
python nfl/models.py                    # retrain (writes data/house_models.pkl), then python nfl/validate.py --retrain
```

## Version history

* 1.0 (December 7, 2026): first version.
* 1.0.1 (December 8, 2026): EP feeds FP-WP and special-teams credit.
* 1.2 (December 9, 2026): full review; E1 to E7 logged; candidate B tested.
* 1.3 (December 9, 2026): E2, E5 and E6 fixed in code; E1, E3 and E4 held for Eric; no model retrained.
* 1.4 (December 9, 2026): with Eric's OK, EP retrained with candidate B (E1) and the field-goal curve held flat past its
  lowest point (E3); labels now in game order with safeties credited to the scoring team (E2, E6). Walk-forward paired
  tests added. E4 still held.

## References

* Carter, V. and Machol, R. E. (1971). Operations research on football. Operations Research 19(2), 541 to 544.
* Yurko, R., Ventura, S. and Horowitz, M. (2019). nflWAR: a reproducible method for offensive player evaluation in
  football. Journal of Quantitative Analysis in Sports 15(3), 163 to 183.
* Baldwin, B. (2021). nflfastR EP, WP, CP, xYAC and xPass models. Open Source Football.
* Carl, S. and Baldwin, B. nflfastR, nflverse.
* Tango, T. M., Lichtman, M. and Dolphin, A. (2007). The Book: Playing the Percentages in Baseball.
