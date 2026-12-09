# FP-xG v1: validation

Unblocked shots from 2021-22 through 2026-27 (season to date): 607,852 shots, 43,589 goals.
Every number below is out of sample and forward in time: each season is scored by a model trained only on the 3 seasons before it.

| Season tested | Shots | AUC | Log loss | Brier | xG | Goals |
|---|---|---|---|---|---|---|
| 2024-25 | 112,237 | 0.780 | 0.2165 | 0.0587 | 7960 | 7901 |
| 2025-26 | 112,091 | 0.784 | 0.2191 | 0.0597 | 8456 | 8086 |
| 2026-27 | 41,307 | 0.787 | 0.2248 | 0.0618 | 3143 | 3118 |

Same 2026-27 shots, distance-and-angle logistic baseline: AUC 0.688, log loss 0.2537. FP-xG v1: AUC 0.787, log loss 0.2248. FP-xG v0 (Dec 7 AM, one training season, no handedness): AUC 0.782, log loss 0.2262.
Team xG vs team goals this season, correlation: 0.76.

## Calibration (shots we call X% go in about X% of the time)

| Predicted range | Shots | Predicted | Actual |
|---|---|---|---|
| (0.0, 0.02] | 10,530 | 0.009 | 0.009 |
| (0.02, 0.05] | 10,605 | 0.033 | 0.034 |
| (0.05, 0.1] | 9,548 | 0.073 | 0.072 |
| (0.1, 0.15] | 4,907 | 0.122 | 0.123 |
| (0.15, 0.2] | 2,827 | 0.173 | 0.166 |
| (0.2, 0.3] | 1,863 | 0.235 | 0.224 |
| (0.3, 0.5] | 718 | 0.377 | 0.390 |
| (0.5, 1.0] | 309 | 0.648 | 0.660 |

## By game state (this season)

| State | Shots | xG | Goals |
|---|---|---|---|
| Empty net | 387 | 188 | 179 |
| Even strength | 33,820 | 2240 | 2208 |
| Power play | 6,154 | 648 | 664 |
| Shorthanded | 946 | 67 | 67 |

## What the model leans on (permutation importance, log-loss increase when a feature is shuffled)

| Feature | Importance |
|---|---|
| dist | 0.0426 |
| empty_net | 0.0205 |
| dt | 0.0154 |
| side | 0.0106 |
| angle | 0.0069 |
| speed | 0.0031 |
| st_snap | 0.0028 |
| st_tip-in | 0.0024 |
| depth | 0.0021 |
| pv_faceoff | 0.0019 |

## Tested and not adopted (2026-27 test, same shots)

| Variant | AUC | Log loss |
|---|---|---|
| **v1 as shipped (2023-26 training)** | **0.787** | **0.2244** |
| All seasons 2021-26 | 0.777 | 0.2272 |
| All seasons, recency-weighted (0.6 per year) | 0.782 | 0.2258 |
| Rink-adjusted distance (quantile matching) | 0.785 | 0.2249 |
| Without handedness | 0.782 | 0.2258 |
| Wrist and snap merged into one type | 0.783 | 0.2255 |

Older seasons hurt because scorers' shot-type tagging drifted (snap shots went from 13% of unblocked shots in 2021-22 to 27% in 2026-27), so v1 trains on a rolling three-season window.

Features: distance (monotone), angle, depth and lateral position, shot type, skaters each side, empty net, previous event (type, seconds since, distance, same team), rebound, rush, puck speed between events, period, score state, shooter handedness and off-wing.
Not yet: shooter talent, pre-shot passes (not in public data), goalie screens. Data: NHL.
