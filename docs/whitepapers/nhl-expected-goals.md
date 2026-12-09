# FP-xG: expected goals for the NHL

Model 1 in the registry. Code: `nhl/game/xg.py` (features at lines 82-127, model at 129-145, report at 153-215).
Used through `nhl/game/gamedata.py:79-88` and `nhl/game/live.py:117`. Review: December 9, 2026.

## Summary
FP-xG gives each unblocked NHL shot a probability of becoming a goal, from where and how it was taken and what
happened just before. Scored on 2026-27 shots it never saw, it reaches an AUC of 0.788 and a log loss of 0.2247,
against 0.688 and 0.2537 for a distance-and-angle logistic regression, and its total (3,146 xG) is within 1% of the
3,118 goals. It is well calibrated by predicted probability, but it runs high on tips (goals over xG 0.82), wraparounds
(0.69), shots within 10 feet (0.91) and flagged rebounds (0.84) over 2024-25 to 2026-27, because the goal rates of
those tags have fallen season by season in the recorded data. The model the recaps actually use is not the documented
one: production trains on every season since 2021-22, which the window test below shows is the worst of four windows
on 2026-27 (log loss 0.2271 against 0.2247), and which changes the team with more xG in 22 of 495 games. At the team
level, a team's 5-on-5 xG share is far more stable than its goal share (split-half r 0.86 against 0.57), but it
predicts second-half goal share no better than first-half goal share does.

## What it feeds
Team xG on the recap and its shot map, Deserve to Win (model 4), goalie GSAx and percentiles (model 5), the faceoff
impact story (model 7), individual xG on the three-stars card (model 6), the pregame chance model (model 2, through
team xG shares) and the Game of the Night pick (model 11, through the pregame model).

## Data
NHL public play-by-play for 2021-22 to December 8, 2026 (607,852 unblocked shots in the review set; 2026-27 to date
41,307 shots and 3,118 goals). Unblocked attempts only (shots on goal, missed shots, goals); blocked shots are recorded
at the block, not the release. Shootouts are excluded. Shooter handedness comes from NHL player profiles.

## The model
Coordinates are flipped so the shooter attacks the net at $x = +89$. With depth $\delta = 89 - x$ and lateral position
$\lambda$ (from the shooter's view), distance and angle are

$$
d = \sqrt{\delta^2 + \lambda^2}, \qquad \theta = \arctan\!\left(\frac{|\lambda|}{\max(\delta, 0.1)}\right).
$$

The features (`xg.py:130-132`) are $d$, $\theta$, $\delta$, $\lambda$; skaters for each side and an empty-net flag (from
the situation code); the previous event's type, the seconds since it ($\Delta t$, capped at 120), the distance from it
and whether the shooting team owned it; a rebound flag (same team's attempt within 3 seconds); a rush flag
($\Delta t \le 4$ and the previous event's zone code is neutral or defensive); puck speed
$\text{dist}_{prev} / \max(\Delta t, 1)$; period; score difference from the shooter's side clipped to $\pm 3$;
handedness, a forehand-signed lateral position and an off-wing flag; and one indicator per shot type.

The classifier $f$ is a histogram gradient-boosted tree ensemble (scikit-learn `HistGradientBoostingClassifier`, which
follows the LightGBM design of Ke et al. 2017) minimizing log loss,

$$
\mathcal{L} = -\frac{1}{n}\sum_{i=1}^{n}\Big[y_i \log \hat p_i + (1 - y_i)\log(1 - \hat p_i)\Big] + \text{penalty},
$$

with learning rate 0.04, up to 800 trees with early stopping on a 10% hold-out (40 rounds), 31 leaves, at least 120
shots per leaf, $\ell_2 = 1$, random seed 7, and a monotone constraint that $\hat p$ does not increase with $d$ when the
other features are fixed (`xg.py:135-141`). Team xG is $\sum_i \hat p_i$ over the team's shots.

Gradient-boosted trees suit this problem: the effects of location, shot type and the previous event interact, the data
set is large, and boosting with log loss gives probabilities that are usually close to calibrated without a separate
step. The monotone constraint encodes the one shape the data should not overturn.

The documented training set is the three most recent completed seasons plus the current season to date
(`xg.py:129`, comment, and `xg.py:210`).

## Assumptions
- Every shot is taken by a league-average shooter against a league-average goalie. That is the point of xG; finishing
  and goaltending are measured against it.
- Recorded tags mean the same thing from season to season. They do not (drift section below).
- The previous event's zone code is from the shooting team's view. It is written from the previous event owner's view,
  so the rush flag is mislabeled whenever the previous event belonged to the opponent (errors section).
- Shot locations are recorded the same way in every arena. Rink recording bias exists in public NHL data; the site's
  methods page reports a rink adjustment that did not help out of sample, and this review did not retest it.

## Validation
`python nhl/review/xg_review.py` (output `/tmp/nhl-review/xg.md`) and `python nhl/review/xg_drift_review.py` (output
`/tmp/nhl-review/xg_drift.md`). 2024-25 onward is scored forward in time by a model trained on the three seasons before
it. 2021-22 to 2023-24 have fewer than three earlier seasons, so each is scored by the nearest three other seasons
(some of them later); those rows are out of sample but not forward in time.

### Accuracy against baselines

| Season | Scheme | Shots | Goals | xG | xG over goals | AUC | Log loss | Brier | Distance-angle AUC | Distance-angle log loss | Base-rate log loss |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2021-22 | nearest | 113,290 | 8,150 | 8,198 | 1.006 | 0.7519 | 0.2279 | 0.0614 | 0.6990 | 0.2425 | 0.2586 |
| 2022-23 | nearest | 114,088 | 8,248 | 8,465 | 1.026 | 0.7627 | 0.2261 | 0.0614 | 0.6948 | 0.2444 | 0.2595 |
| 2023-24 | nearest | 114,839 | 8,086 | 7,964 | 0.985 | 0.7862 | 0.2154 | 0.0587 | 0.7106 | 0.2377 | 0.2547 |
| 2024-25 | forward | 112,237 | 7,901 | 7,964 | 1.008 | 0.7800 | 0.2164 | 0.0587 | 0.7035 | 0.2392 | 0.2547 |
| 2025-26 | forward | 112,091 | 8,086 | 8,452 | 1.045 | 0.7838 | 0.2191 | 0.0597 | 0.6904 | 0.2457 | 0.2591 |
| 2026-27 | forward | 41,307 | 3,118 | 3,146 | 1.009 | 0.7876 | 0.2247 | 0.0618 | 0.6875 | 0.2537 | 0.2677 |

The 2025-26 model predicted 4.5% more goals than were scored; the other seasons are within 2.6%.

### Calibration by predicted probability (2024-25 to 2026-27)

| Predicted | Shots | Mean predicted | Goal rate |
|---|---|---|---|
| 0 to 2% | 71,509 | 0.010 | 0.010 |
| 2 to 5% | 64,920 | 0.033 | 0.034 |
| 5 to 10% | 63,233 | 0.072 | 0.072 |
| 10 to 15% | 32,651 | 0.122 | 0.119 |
| 15 to 20% | 16,406 | 0.173 | 0.164 |
| 20 to 30% | 11,315 | 0.236 | 0.228 |
| 30 to 50% | 3,873 | 0.374 | 0.363 |
| Over 50% | 1,728 | 0.671 | 0.665 |

### Calibration by slice (2024-25 to 2026-27)
Goals over xG, with the range a perfectly calibrated model would show 95% of the time (from the Poisson-binomial
variance of each slice). Slices outside their range are the model's systematic errors.

| Slice | Shots | Goals | xG | Goals over xG | 95% range |
|---|---|---|---|---|---|
| Within 10 feet | 37,271 | 5,097 | 5,632 | 0.905 | 0.977 to 1.023 |
| 10 to 20 feet | 43,561 | 4,815 | 4,883 | 0.986 | 0.975 to 1.025 |
| 20 to 30 feet | 40,875 | 3,772 | 3,705 | 1.018 | 0.970 to 1.030 |
| 30 to 40 feet | 47,227 | 2,821 | 2,727 | 1.034 | 0.964 to 1.036 |
| 40 to 60 feet | 63,658 | 1,737 | 1,666 | 1.043 | 0.954 to 1.046 |
| Over 60 feet | 33,043 | 863 | 949 | 0.910 | 0.949 to 1.051 |
| Tip-in | 24,655 | 1,765 | 2,153 | 0.820 | 0.961 to 1.039 |
| Wraparound | 1,779 | 79 | 114 | 0.694 | 0.828 to 1.172 |
| Snap | 62,118 | 5,277 | 5,406 | 0.976 | 0.976 to 1.024 |
| Wrist | 120,266 | 8,010 | 7,867 | 1.018 | 0.980 to 1.020 |
| Slap | 30,898 | 1,500 | 1,510 | 0.993 | 0.952 to 1.048 |
| Backhand | 19,040 | 1,656 | 1,687 | 0.982 | 0.957 to 1.043 |
| Rebound flag set | 27,248 | 2,821 | 3,377 | 0.835 | 0.970 to 1.030 |
| Rush flag set (as coded) | 23,590 | 1,286 | 1,778 | 0.723 | 0.958 to 1.042 |
| Even skaters | 214,422 | 13,232 | 13,548 | 0.977 | 0.984 to 1.016 |
| More skaters | 43,004 | 4,228 | 4,320 | 0.979 | 0.973 to 1.027 |
| Fewer skaters | 5,823 | 419 | 407 | 1.030 | 0.912 to 1.088 |
| Empty net | 2,312 | 1,211 | 1,262 | 0.959 | 0.966 to 1.034 |
| Penalty shot | 74 | 15 | 25 | 0.595 | 0.688 to 1.312 |

### Drift in the recorded data
The slices that miss are the ones whose recorded goal rate keeps falling. Out-of-sample, empty net excluded
(`xg_drift_review.py`):

| Season | Tip-in share | Tip-in goal rate | Rebound share | Rebound goal rate | Rush (coded) goal rate | Snap share |
|---|---|---|---|---|---|---|
| 2021-22 | 0.069 | 0.096 | 0.071 | 0.178 | 0.104 | 0.129 |
| 2022-23 | 0.085 | 0.088 | 0.088 | 0.137 | 0.088 | 0.154 |
| 2023-24 | 0.089 | 0.083 | 0.101 | 0.111 | 0.067 | 0.140 |
| 2024-25 | 0.088 | 0.078 | 0.101 | 0.104 | 0.046 | 0.207 |
| 2025-26 | 0.096 | 0.068 | 0.105 | 0.102 | 0.056 | 0.249 |
| 2026-27 | 0.101 | 0.065 | 0.105 | 0.104 | 0.053 | 0.272 |

More shots are being tagged as tips and as quick follow-ups, and the tagged shots go in less often. A model trained on
earlier seasons learns the older, higher rates. Rebound calibration has recovered this season (goals over xG 0.973 in
2026-27); tips have not (0.831).

### Team level (160 team-seasons, 2021-22 to 2025-26)
Out-of-sample xG. Split-half is odd against even games; prediction is games 1 to 41 against games 42 to 82.

| Scope | Measure | r | 95% interval |
|---|---|---|---|
| 5-on-5 | xG share, odd vs even | 0.858 | 0.811 to 0.896 |
| 5-on-5 | Goal share, odd vs even | 0.572 | 0.460 to 0.658 |
| 5-on-5 | Shot-attempt share, odd vs even | 0.869 | 0.823 to 0.902 |
| 5-on-5 | First-half xG share to second-half goal share | 0.606 | 0.505 to 0.692 |
| 5-on-5 | First-half goal share to second-half goal share | 0.607 | 0.510 to 0.693 |
| 5-on-5 | First-half attempt share to second-half goal share | 0.478 | 0.370 to 0.580 |
| All situations, no empty net | xG share, odd vs even | 0.869 | 0.824 to 0.906 |
| All situations, no empty net | Goal share, odd vs even | 0.704 | 0.619 to 0.768 |
| All situations, no empty net | First-half xG share to second-half goal share | 0.684 | 0.598 to 0.757 |
| All situations, no empty net | First-half goal share to second-half goal share | 0.726 | 0.648 to 0.789 |
| All situations, no empty net | First-half xG share to second-half points % | 0.635 | 0.534 to 0.721 |
| All situations, no empty net | First-half points % to second-half points % | 0.684 | 0.600 to 0.760 |

xG share beats shot-attempt share at predicting future goals (0.606 against 0.478 at 5-on-5), so the shot-quality
information is real. It does not beat goal share itself over a half season, and in all situations goal share is ahead
(0.726 against 0.684), most likely because finishing and goaltending persist within a season and xG leaves them out on
purpose.

### Stability
Four random seeds of the documented recipe, 2026-27: per-shot SD 0.0046 (mean xG per shot 0.076), per team-game SD
0.050 (largest 0.165), season log loss 0.2247 to 0.2252.

## Sanity checks
- Mean xG per shot falls from band to band out to 60 feet (5,632 xG on 37,271 shots within 10 feet, 1,666 on 63,658
  at 40 to 60 feet). Beyond 60 feet the band includes long empty-net attempts, which likely explains why it does not keep falling.
- Empty-net shots: 1,211 goals on 2,312 attempts and 1,262 xG over 2024-25 to 2026-27.

## Errors found in this review

| Error | Where | Severity | Status |
|---|---|---|---|
| Production trains on every season, not the documented three-season window. On 2026-27 the five-season window scores log loss 0.2271 against 0.2247; per team-game xG moves by 0.119 on average (largest 0.753) and the team with more xG flips in 22 of 495 games. | `gamedata.py:86`, `live.py:117` | wrong number published (team xG, shot maps, GSAx, Deserve to Win; the methods page describes a different model) | fixed Dec 9: `xg.window` is the one definition of the training window, used by `xg.py`, `gamedata.py` and `live.py` (three completed seasons before the game's season plus that season to date, the recapped games left out) |
| The rush flag reads the previous event's zone code from that event owner's view. 43,110 of 54,043 coded rushes follow an event in the shooter's offensive zone (an opponent's giveaway in its own end, for example), and 4,712 real rushes are missed. | `xg.py:109` | cosmetic for accuracy (fixing it changes log loss by +0.00002, interval -0.00011 to +0.00015); the methods page describes the flag wrongly | fixed Dec 9 in `xg.features` (the rule in `common.prev_zone_shooter_view`) and retrained: 2026-27 log loss 0.2248 (0.2247 before, on the same window), AUC 0.787 |
| The by-state table in `XG_REPORT.md` counts extra-attacker shots (goalie pulled) as power play. | `xg.py:172-173` | cosmetic | fixed Dec 9: `XG_REPORT.md` regenerated; power-play goals this season 664, matching the corrected tag count |

## Limitations
- Public play-by-play has no passes, screens, or goalie position, which tracking-based models use.
- Shooter and goalie talent are left out by design.
- Labeling drift (tips, rebounds, snap shots) means calibration on those tags will lag every season.
- Rink recording bias was not retested here.

## Improvements
Tested forward on 2025-26 and 2026-27 (153,398 shots), each model trained on the three prior seasons. Change in log
loss against the shipped recipe, times 1,000, with a 95% bootstrap interval by game (negative is better):

| Variant | AUC | Log loss | Change x1000 | 95% interval |
|---|---|---|---|---|
| v1 as shipped | 0.7849 | 0.2206 | 0 | |
| Rush flag fixed | 0.7847 | 0.2206 | +0.020 | -0.113 to +0.147 |
| Rush fixed, plus previous zone from the shooter's view | 0.7848 | 0.2206 | +0.042 | -0.084 to +0.176 |
| No score state | 0.7846 | 0.2207 | +0.103 | -0.015 to +0.219 |
| LightGBM, same features | 0.7856 | 0.2203 | -0.291 | -0.460 to -0.106 |

Training window, scored on 2026-27:

| Training seasons | xG | AUC | Log loss |
|---|---|---|---|
| 2 (2024-26) | 3,084 | 0.7862 | 0.2253 |
| 3 (2023-26), documented | 3,146 | 0.7876 | 0.2247 |
| 4 (2022-26) | 3,134 | 0.7831 | 0.2259 |
| All 5 prior (2021-26) | 3,145 | 0.7787 | 0.2271 |

A separate finishing adjustment (each shooter's prior goals over xG, shrunk toward 1 with $k$ expected goals of
league-average prior, applied as a log-odds offset clipped to a factor of 0.5 to 2) lowers log loss by 0.0002 to 0.0003
at $k$ = 25 to 50 in both seasons. That would make it a shooter-adjusted xG, which is a different measure from the one
the recaps describe, so it is listed for reference only.

Ranked by gain per hour:
1. Use the documented window in production (under an hour). Log loss 0.2247 instead of the five-season 0.2271 on
   2026-27, and the published method matches the running code.
2. LightGBM with the same features (about two hours with tests; LightGBM would become a production dependency). Log loss -0.00029, the only
   variant with an interval clear of zero; a small gain.
3. Fix the rush flag (30 minutes). No accuracy gain; it makes the feature mean what the methods page says.
4. Recalibrate tips and wraparounds, for example with season-weighted training or a per-type isotonic step (half a day,
   not tested).

## How to reproduce
```
python nhl/review/xg_review.py        # about 30 minutes single-threaded; /tmp/nhl-review/xg.md
python nhl/review/xg_drift_review.py  # /tmp/nhl-review/xg_drift.md
python nhl/review/labels_review.py    # rush flag counts, section D of /tmp/nhl-review/labels.md
```

## Version history
- 0.1 (Dec 7, 2026): one training season, no handedness.
- 1.0 (Dec 7, 2026): three-season window, handedness and off-wing, score state, period.
- Review (December 9, 2026): production window error, rush flag error, calibration drift, team-level tests, variants.
- 1.1 (2026-12-09): documented window in production, rush flag in the shooter's view, by-state table with effective skaters. Forward validation through Dec 8: 2024-25 0.2165, 2025-26 0.2191, 2026-27 0.2248 log loss.

## References
- Ke, G., Meng, Q., Finley, T., Wang, T., Chen, W., Ma, W., Ye, Q. and Liu, T.-Y. (2017). LightGBM: a highly
  efficient gradient boosting decision tree. *Advances in Neural Information Processing Systems* 30.
- Friedman, J. H. (2001). Greedy function approximation: a gradient boosting machine. *Annals of Statistics* 29(5),
  1189-1232.
- Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review* 78(1), 1-3.
