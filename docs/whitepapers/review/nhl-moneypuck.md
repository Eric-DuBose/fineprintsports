# MoneyPuck xG in the NHL pregame win chance (Dec 12, 2026)

**Result: no change to v3.** MoneyPuck's expected goals do not predict NHL winners better than the house xG that v3
already uses. Swapping our 5v5 rating for theirs is clearly worse; adding theirs on top adds nothing.

Script: `nhl/review/moneypuck_review.py`, run by `.github/workflows/model-review.yml` (Actions run 48910235144; the
cloud sandbox can't reach moneypuck.com). Same harness as the v3 review: walk-forward, refit before every game date on
all earlier dates, inputs from earlier dates only, each season's L2 strength picked on the season before. 6,913
finished games, 2021-22 to Dec 10, 2026; every finished game matched a MoneyPuck row. Data: MoneyPuck.com.

## Log loss by season

| Model | 2021-22 | 2022-23 | 2023-24 | 2024-25 | 2025-26 | 2026-27 | Test (25-26 + 26-27) | All | Brier all |
|---|---|---|---|---|---|---|---|---|---|
| v3 as shipped | 0.6517 | 0.6535 | 0.6543 | 0.6603 | 0.6822 | 0.6515 | 0.6736 | 0.6599 | 0.2338 |
| v3, house xG swapped for MoneyPuck 5v5 | 0.6501 | 0.6561 | 0.6554 | 0.6612 | 0.6850 | 0.6548 | 0.6766 | 0.6613 | 0.2344 |
| v3 + MoneyPuck 5v5 | 0.6508 | 0.6552 | 0.6551 | 0.6603 | 0.6820 | 0.6524 | 0.6737 | 0.6603 | 0.2339 |
| v3 + MoneyPuck all situations | 0.6526 | 0.6532 | 0.6550 | 0.6604 | 0.6822 | 0.6523 | 0.6739 | 0.6602 | 0.2340 |
| v3, house and MoneyPuck xG averaged | 0.6506 | 0.6548 | 0.6548 | 0.6606 | 0.6833 | 0.6545 | 0.6753 | 0.6606 | 0.2341 |
| v3, house xG with a MoneyPuck 2020-21 prior | 0.6513 | 0.6533 | 0.6543 | 0.6603 | 0.6821 | 0.6516 | 0.6736 | 0.6598 | 0.2337 |

## Paired gain against v3 as shipped

Thousandths of log loss, new minus old (negative = better), 95% bootstrap over games.

| Model | 2026-27 | 2025-26 | Test pooled | All seasons | Passes the acceptance rule |
|---|---|---|---|---|---|
| swap to MoneyPuck 5v5 | +3.30 [-0.93, +7.38] | +2.89 [+0.56, +5.36] | +3.00 [+1.03, +5.01] | +1.39 [+0.48, +2.28] | no (significantly worse) |
| add MoneyPuck 5v5 | +0.90 [-0.81, +2.72] | -0.17 [-0.63, +0.27] | +0.13 [-0.48, +0.71] | +0.38 [-0.31, +1.04] | no |
| add MoneyPuck all situations | +0.78 [-1.45, +3.07] | +0.08 [-0.12, +0.28] | +0.28 [-0.34, +0.91] | +0.33 [-0.48, +1.10] | no |
| average house and MoneyPuck | +3.02 [-0.46, +6.40] | +1.18 [-0.03, +2.44] | +1.70 [+0.48, +2.96] | +0.67 [+0.15, +1.16] | no (significantly worse) |
| MoneyPuck 2020-21 as 2021-22's prior | +0.03 [-0.01, +0.06] | -0.06 [-0.11, -0.02] | -0.04 [-0.07, -0.00] | -0.11 [-0.25, +0.04] | technically yes, but see below |

## Reading it

- Our xG is trained on the same NHL feed and then tuned for this exact use (5v5 share, shrunk toward last season).
  MoneyPuck's flurry and score-and-venue adjustments make a better descriptive stat but not a better predictor here.
- The 2020-21 prior only touches the first weeks of 2021-22, so it changes later seasons only through the refits. The
  pooled gain is 0.04 thousandths of log loss, about one game's worth of noise over 3,100 games. Not worth putting a
  MoneyPuck credit and its non-commercial terms on every NHL graphic. Not shipped.
- MoneyPuck stays in the weekly pull as an outside benchmark for the monthly refinement (non-commercial, not posted).

## What this points to instead

The house NHL model is roughly level with MoneyPuck's published pregame accuracy (~0.658 for 2024-25 vs v3 0.6603).
The bigger known gap in every sport is the betting market (NBA Brier 0.1942 vs 0.2034; NFL closing moneyline 0.2118 vs
0.2259, and the best blend weight on the closing spread is 1.0). The odds pull (pull/odds.py) starts the NHL line
history we need to measure that gap for hockey.
