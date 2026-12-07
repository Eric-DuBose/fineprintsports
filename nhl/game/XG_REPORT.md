# FP-xG v1: validation

Unblocked shots from 2021-22 through 2026-27 (season to date): 606,646 shots, 43,487 goals.
Every number below is out of sample and forward in time: each season is scored by a model trained only on the 3 seasons before it.

| Season tested | Shots | AUC | Log loss | Brier | xG | Goals |
|---|---|---|---|---|---|---|
| 2024-25 | 112,237 | 0.780 | 0.2164 | 0.0587 | 7964 | 7901 |
| 2025-26 | 112,091 | 0.784 | 0.2191 | 0.0597 | 8452 | 8086 |
| 2026-27 | 40,101 | 0.787 | 0.2244 | 0.0617 | 3050 | 3016 |

Same 2026-27 shots, distance-and-angle logistic baseline: AUC 0.687, log loss 0.2532. FP-xG v1: AUC 0.787, log loss 0.2244. FP-xG v0 (Dec 7 AM, one training season, no handedness): AUC 0.782, log loss 0.2262.
Team xG vs team goals this season, correlation: 0.75.

## Calibration (shots we call X% go in about X% of the time)

| Predicted range | Shots | Predicted | Actual |
|---|---|---|---|
| (0.0, 0.02] | 10,481 | 0.009 | 0.009 |
| (0.02, 0.05] | 10,084 | 0.033 | 0.034 |
| (0.05, 0.1] | 9,218 | 0.072 | 0.072 |
| (0.1, 0.15] | 4,709 | 0.122 | 0.120 |
| (0.15, 0.2] | 2,766 | 0.173 | 0.174 |
| (0.2, 0.3] | 1,854 | 0.236 | 0.221 |
| (0.3, 0.5] | 682 | 0.380 | 0.381 |
| (0.5, 1.0] | 307 | 0.652 | 0.635 |

## By game state (this season)

| State | Shots | xG | Goals |
|---|---|---|---|
| Empty net | 382 | 187 | 175 |
| Even strength | 31,946 | 2100 | 2058 |
| Power play | 6,867 | 700 | 719 |
| Shorthanded | 906 | 65 | 64 |

## What the model leans on (permutation importance, log-loss increase when a feature is shuffled)

| Feature | Importance |
|---|---|
| dist | 0.0457 |
| empty_net | 0.0221 |
| dt | 0.0144 |
| side | 0.0112 |
| angle | 0.0069 |
| speed | 0.0034 |
| depth | 0.0029 |
| st_snap | 0.0029 |
| st_tip-in | 0.0023 |
| pv_faceoff | 0.0020 |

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
