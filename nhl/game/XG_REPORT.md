# FP-xG v0: validation

Trained on 112,091 unblocked shots from 2025-26; tested on 40,098 from 2026-27 (season to date), which the model never saw.

| Metric | FP-xG v0 | Baseline (league shooting %) |
|---|---|---|
| AUC (ranking goals above non-goals) | 0.782 | 0.500 |
| Log loss (lower is better) | 0.2262 | 0.2670 |
| Total xG vs actual goals | 2937 vs 3016 | |
| Team xG vs team goals, correlation | 0.74 | |

Public models land around AUC 0.76-0.78 on unblocked shots; MoneyPuck's own CSVs can be scored on the same shots as a next step.

## Calibration (shots we call X% go in about X% of the time)

| Predicted range | Shots | Predicted | Actual |
|---|---|---|---|
| (0.0, 0.02] | 10,117 | 0.010 | 0.009 |
| (0.02, 0.05] | 10,095 | 0.033 | 0.034 |
| (0.05, 0.1] | 9,883 | 0.073 | 0.073 |
| (0.1, 0.15] | 5,181 | 0.124 | 0.127 |
| (0.15, 0.2] | 2,838 | 0.170 | 0.183 |
| (0.2, 0.3] | 1,207 | 0.237 | 0.245 |
| (0.3, 0.5] | 532 | 0.389 | 0.419 |
| (0.5, 1.0] | 245 | 0.653 | 0.661 |

Features: distance, angle, depth and lateral position, shot type, skaters each side, empty net, previous event (type, seconds since, distance, same team), rebound, rush, puck speed between events, period.
Not yet: shooter handedness (off-wing), rink scorekeeper bias, shooter talent. Data: NHL.
